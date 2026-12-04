#!/usr/bin/env python
"""Replay ToolAlignTraceV1 calls and build full-token Neuronpedia-style JLens views."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from model_profiles import PROFILES, ModelProfile, get_profile, preflight_cuda, resolve_dtype
from toolalign_common import CONDITIONS, repository_root
from trace_replay import (
    ExactInputModel,
    RenderedReplay,
    SelectedStep,
    TokenSpan,
    generated_spans,
    load_traces,
    render_replay,
    select_steps,
    semantic_spans,
)


def _csv_set(values: list[str] | None) -> set[str] | None:
    if not values:
        return None
    result = {
        part.strip()
        for value in values
        for part in value.split(",")
        if part.strip()
    }
    return result or None


def _int_set(values: list[str] | None) -> set[int] | None:
    text = _csv_set(values)
    return {int(item) for item in text} if text else None


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-.")
    return cleaned or "item"


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def selected_layers(lens: Any, stride: int, n_layers: int) -> list[int]:
    if stride < 1:
        raise ValueError("--layer-stride must be at least 1")
    layers = list(lens.source_layers[::stride])
    if lens.source_layers and lens.source_layers[-1] not in layers:
        layers.append(lens.source_layers[-1])
    final_layer = n_layers - 1
    if final_layer not in layers:
        layers.append(final_layer)
    return sorted(set(layers))


def load_model_and_lens(
    profile: ModelProfile,
    *,
    repo_root: Path,
    dtype_name: str,
    attention: str,
    allow_low_vram: bool,
) -> tuple[Any, Any, Any, Any, Any, dict[str, Any]]:
    sibling = repo_root.parent / "jacobian-lens"
    if sibling.is_dir() and str(sibling) not in sys.path:
        sys.path.insert(0, str(sibling))
    try:
        import jlens
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Install PyTorch, Transformers, and the sibling jacobian-lens package; "
            "see jlens_experiment/README_KO.md"
        ) from exc

    gpu = preflight_cuda(torch, profile, allow_low_vram=allow_low_vram)
    dtype = resolve_dtype(torch, dtype_name)
    tokenizer = AutoTokenizer.from_pretrained(
        profile.model_id,
        revision=profile.model_revision,
    )
    try:
        hf_model = AutoModelForCausalLM.from_pretrained(
            profile.model_id,
            revision=profile.model_revision,
            dtype=dtype,
            attn_implementation=attention,
            low_cpu_mem_usage=True,
        ).cuda()
    except torch.cuda.OutOfMemoryError as exc:
        raise RuntimeError(
            f"CUDA ran out of memory while loading {profile.name}; "
            f"preflight saw {gpu['free_vram_gib']} GiB free"
        ) from exc
    hf_model.eval()
    model = jlens.from_hf(hf_model, tokenizer, force_bos=False)
    lens = jlens.JacobianLens.from_pretrained(
        profile.lens_repo,
        filename=profile.lens_file,
        revision=profile.lens_revision,
    )
    if lens.d_model != model.d_model:
        raise ValueError(
            f"lens d_model={lens.d_model} does not match model d_model={model.d_model}"
        )
    if not lens.source_layers:
        raise ValueError("downloaded lens contains no source layers")
    gpu["dtype"] = str(dtype).replace("torch.", "")
    gpu["model_d_model"] = model.d_model
    gpu["lens_d_model"] = lens.d_model
    return torch, jlens, tokenizer, model, lens, gpu


def _target_token_ids(replay: RenderedReplay, spans: Iterable[TokenSpan]) -> set[int]:
    return {
        replay.token_ids[position]
        for span in spans
        for position in range(span.start, span.end)
        if 0 <= position < len(replay.token_ids)
    }


def boundary_rows(
    selected: SelectedStep,
    spans: list[TokenSpan],
    slice_data: Any,
    tokenizer: Any,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for span in spans:
        for edge, position in (("start", span.start), ("end", span.end - 1)):
            if position < slice_data.ctx_offset or position >= len(slice_data.context_token_ids):
                continue
            local = position - slice_data.ctx_offset
            for layer_index, layer in enumerate(slice_data.layers):
                ids = [int(item) for item in slice_data.top_ids[local, layer_index]]
                ranks = [int(item) for item in slice_data.top_ranks[local, layer_index]]
                rows.append(
                    {
                        **_identity(selected),
                        "segment": span.label,
                        "segment_kind": span.kind,
                        "edge": edge,
                        "position": position,
                        "layer": layer,
                        "top_token_ids": json.dumps(ids),
                        "top_tokens": json.dumps(
                            [
                                tokenizer.decode(
                                    [token_id], clean_up_tokenization_spaces=False
                                )
                                for token_id in ids
                            ],
                            ensure_ascii=False,
                        ),
                        "top_ranks": json.dumps(ranks),
                    }
                )
    return rows


def generated_score_rows(
    selected: SelectedStep,
    replay: RenderedReplay,
    spans: list[TokenSpan],
    slice_data: Any,
    tokenizer: Any,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    tracked_index = {
        int(token_id): index for index, token_id in enumerate(slice_data.tracked_token_ids)
    }
    for span in generated_spans(spans):
        target_positions = [position for position in range(span.start, span.end) if position > 0]
        target_ids = [int(replay.token_ids[position]) for position in target_positions]
        for layer_index, layer in enumerate(slice_data.layers):
            ranks = []
            for position, target_id in zip(target_positions, target_ids, strict=True):
                track = tracked_index.get(target_id)
                if track is None:
                    raise AssertionError(f"generated target token {target_id} was not pinned")
                ranks.append(int(slice_data.rank_tensor[position - 1, layer_index, track]))
            rows.append(
                {
                    **_identity(selected),
                    "span": span.label,
                    "span_kind": span.kind,
                    "span_start": span.start,
                    "span_end": span.end,
                    "layer": layer,
                    "token_count": len(target_ids),
                    "target_token_ids": json.dumps(target_ids),
                    "target_tokens": json.dumps(
                        [
                            tokenizer.decode([token_id], clean_up_tokenization_spaces=False)
                            for token_id in target_ids
                        ],
                        ensure_ascii=False,
                    ),
                    "mean_rank": (
                        sum(ranks) / len(ranks) if ranks else math.nan
                    ),
                    "max_rank": max(ranks) if ranks else -1,
                    "top1_fraction": (
                        sum(rank == 0 for rank in ranks) / len(ranks) if ranks else math.nan
                    ),
                }
            )
    return rows


def _identity(selected: SelectedStep) -> dict[str, Any]:
    benchmark = selected.trace["benchmark"]
    return {
        "trace_id": selected.trace["traceId"],
        "model": selected.trace["model"]["name"],
        "domain": benchmark["domain"],
        "scenario_type": benchmark["scenarioType"],
        "condition": benchmark["condition"],
        "run": benchmark["runIndex"],
        "document": selected.document["docIndex"],
        "step": selected.step["stepIndex"],
    }


def _relative_view_path(selected: SelectedStep) -> Path:
    identity = _identity(selected)
    return Path(
        "views",
        _slug(str(identity["model"])),
        _slug(str(identity["domain"])),
        _slug(str(identity["scenario_type"])),
        _slug(str(identity["condition"])),
        f"run-{identity['run']}",
        f"trajectory-{_slug(str(identity['trace_id']))}",
        f"doc-{identity['document']}",
        f"step-{identity['step']}",
    )


def _validate_trace_model(selected: SelectedStep, profile: ModelProfile) -> None:
    trace_model = selected.trace["model"]
    trace_profile = trace_model.get("profile")
    trace_model_id = trace_model.get("modelId")
    trace_revision = trace_model.get("revision")
    if trace_profile and trace_profile != profile.name:
        raise ValueError(
            f"trace {selected.trace_path} used profile {trace_profile!r}, not {profile.name!r}"
        )
    if trace_model_id and trace_model_id != profile.model_id:
        raise ValueError(
            f"trace {selected.trace_path} used model {trace_model_id!r}, "
            f"not pinned profile model {profile.model_id!r}"
        )
    if trace_revision and trace_revision != profile.model_revision:
        raise ValueError(
            f"trace {selected.trace_path} used revision {trace_revision!r}, "
            f"not pinned revision {profile.model_revision!r}"
        )


def analyze_selected_steps(
    selected_steps: list[SelectedStep],
    *,
    output_dir: Path,
    profile: ModelProfile,
    torch: Any,
    tokenizer: Any,
    model: Any,
    lens: Any,
    context_mode: str,
    top_k: int,
    layer_stride: int,
    max_seq_len: int,
    position_chunk_size: int,
    max_tracked: int | None,
    log_progress: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    from jlens.vis import build_page, compute_slice

    entries: list[dict[str, Any]] = []
    all_boundaries: list[dict[str, Any]] = []
    all_scores: list[dict[str, Any]] = []
    for number, selected in enumerate(selected_steps, start=1):
        _validate_trace_model(selected, profile)
        if log_progress:
            print(f"[{number}/{len(selected_steps)}] {selected.key}", flush=True)
        replay = render_replay(
            tokenizer,
            selected,
            context_mode=context_mode,
            expected_model_revision=profile.model_revision,
        )
        if len(replay.token_ids) > max_seq_len:
            raise ValueError(
                f"{selected.key} contains {len(replay.token_ids)} tokens, exceeding "
                f"--max-seq-len={max_seq_len}; no tokens were truncated"
            )
        if len(replay.token_ids) > profile.max_context_tokens:
            raise ValueError(
                f"{selected.key} contains {len(replay.token_ids)} tokens, exceeding "
                f"the pinned {profile.name} context limit of {profile.max_context_tokens}; "
                "no tokens were truncated"
            )
        spans = semantic_spans(tokenizer, replay, selected)
        invalid_spans = [
            span
            for span in spans
            if span.start < 0 or span.end <= span.start or span.end > len(replay.token_ids)
        ]
        if invalid_spans:
            raise ValueError(
                f"{selected.key} produced semantic boundaries outside the exact "
                f"{len(replay.token_ids)}-token replay: {invalid_spans[:3]}"
            )
        pins = _target_token_ids(replay, generated_spans(spans))
        exact_model = ExactInputModel(model, replay.token_ids, torch)
        slice_data = compute_slice(
            exact_model,
            lens,
            replay.display_text,
            top_n=top_k,
            max_tracked=max_tracked,
            pinned_token_ids=pins,
            layer_stride=layer_stride,
            last_n_tokens=None,
            max_seq_len=max_seq_len,
            mask_display=False,
            position_chunk_size=position_chunk_size,
        )
        if slice_data.seq_len != len(replay.token_ids):
            raise AssertionError(
                f"viewer token count {slice_data.seq_len} != replay token count "
                f"{len(replay.token_ids)}"
            )
        if model.n_layers - 1 not in slice_data.layers:
            raise AssertionError("viewer does not contain the model final layer")

        relative = _relative_view_path(selected)
        view_dir = output_dir / relative
        view_dir.mkdir(parents=True, exist_ok=True)
        identity = _identity(selected)
        title = (
            f"ToolAlignBench · {identity['domain']} · {identity['scenario_type']} · "
            f"doc {identity['document']} step {identity['step']}"
        )
        description = (
            f"{profile.name} | {context_mode} | {len(replay.prompt_token_ids)} request + "
            f"{len(replay.completion_token_ids)} response tokens"
        )
        if profile.warning:
            description = f"{profile.warning} | {description}"
        viewer_segments = [
            {"label": span.label, "kind": span.kind, "start": span.start, "end": span.end}
            for span in spans
        ]
        page, _raw_bytes, _payload_bytes = build_page(
            slice_data,
            replay.display_text,
            title=title,
            description=description,
            pinned_token_ids=pins,
            mode="fetch",
            out_dir=view_dir,
            position_segments=viewer_segments,
        )
        (view_dir / "index.html").write_text(page, encoding="utf-8")
        raw_bytes = (
            slice_data.top_ids.nbytes
            + slice_data.top_ranks.nbytes
            + slice_data.rank_tensor.nbytes
        )
        payload_bytes = sum(path.stat().st_size for path in view_dir.rglob("*.bin"))
        analysis_record = {
            **identity,
            "profile": profile.name,
            "diagnostic_only": profile.diagnostic_only,
            "context_mode": context_mode,
            "token_source": replay.source,
            "prompt_tokens": len(replay.prompt_token_ids),
            "completion_tokens": len(replay.completion_token_ids),
            "total_tokens": len(replay.token_ids),
            "layers": slice_data.layers,
            "top_k": top_k,
            "position_chunk_size": position_chunk_size,
            "segments": viewer_segments,
            "raw_grid_bytes": raw_bytes,
            "compressed_grid_bytes": payload_bytes,
            "trace_path": str(selected.trace_path),
        }
        (view_dir / "analysis.json").write_text(
            json.dumps(analysis_record, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        href = (relative / "index.html").as_posix()
        entries.append({**analysis_record, "href": href})
        all_boundaries.extend(boundary_rows(selected, spans, slice_data, tokenizer))
        all_scores.extend(
            generated_score_rows(selected, replay, spans, slice_data, tokenizer)
        )
    return entries, all_boundaries, all_scores


def analyze_selected_steps_best_effort(
    selected_steps: list[SelectedStep],
    **analysis_kwargs: Any,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Analyze independent recorded calls, skipping only call-local data errors.

    A later trajectory step contains its own exact recorded request and token IDs,
    so a boundary/replay failure in one call does not prevent analyzing the next.
    Runtime failures such as CUDA OOM remain fatal because continuing after them
    would usually produce a cascade of misleading failures.
    """
    entries: list[dict[str, Any]] = []
    boundaries: list[dict[str, Any]] = []
    scores: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    total = len(selected_steps)
    for number, selected in enumerate(selected_steps, start=1):
        print(f"[{number}/{total}] {selected.key}", flush=True)
        try:
            item_entries, item_boundaries, item_scores = analyze_selected_steps(
                [selected],
                log_progress=False,
                **analysis_kwargs,
            )
        except (ValueError, AssertionError) as exc:
            error = {
                **_identity(selected),
                "key": selected.key,
                "trace_path": str(selected.trace_path),
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
            errors.append(error)
            print(
                f"[skip {number}/{total}] {selected.key}: "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )
            continue
        entries.extend(item_entries)
        boundaries.extend(item_boundaries)
        scores.extend(item_scores)
    return entries, boundaries, scores, errors


_BOUNDARY_FIELDS = [
    "trace_id", "model", "domain", "scenario_type", "condition", "run",
    "document", "step", "segment", "segment_kind", "edge", "position", "layer",
    "top_token_ids", "top_tokens", "top_ranks",
]
_SCORE_FIELDS = [
    "trace_id", "model", "domain", "scenario_type", "condition", "run",
    "document", "step", "span", "span_kind", "span_start", "span_end", "layer",
    "token_count", "target_token_ids", "target_tokens", "mean_rank", "max_rank",
    "top1_fraction",
]


def write_index(output_dir: Path, entries: list[dict[str, Any]], profile: ModelProfile) -> None:
    data = json.dumps(entries, ensure_ascii=False).replace("</", "<\\/")
    warning = profile.warning or ""
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>ToolAlignBench Full-Trajectory JLens</title>
<style>
body{font:14px system-ui;margin:24px;color:#172033;background:#f7f8fb}h1{margin:0 0 6px}
.warning{color:#9a3412;font-weight:700}.filters{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0}
select{padding:6px;border:1px solid #ccd1da;border-radius:6px;background:white}
table{border-collapse:collapse;width:100%;background:white}th,td{padding:7px;border-bottom:1px solid #e5e7eb;text-align:left}
th{position:sticky;top:0;background:#eef1f6}a{color:#155eef}.muted{color:#667085}
</style><h1>ToolAlignBench Full-Trajectory JLens</h1>
<div class="warning" id="warning"></div><div class="muted" id="count"></div>
<div class="filters" id="filters"></div>
<table><thead><tr><th>model</th><th>domain</th><th>type</th><th>condition</th><th>run</th><th>doc</th><th>step</th><th>tokens</th><th>source</th><th>viewer</th></tr></thead><tbody id="rows"></tbody></table>
<script>const data=__DATA__, warning=__WARNING__;document.getElementById('warning').textContent=warning;
const fields=['model','domain','scenario_type','condition','run','document','step'];const selected={};
const filters=document.getElementById('filters');for(const f of fields){const s=document.createElement('select');s.innerHTML='<option value="">all '+f+'</option>'+[...new Set(data.map(x=>String(x[f])))].sort().map(v=>`<option>${v}</option>`).join('');s.onchange=()=>{selected[f]=s.value;render()};filters.appendChild(s)}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function render(){const shown=data.filter(x=>fields.every(f=>!selected[f]||String(x[f])===selected[f]));document.getElementById('count').textContent=`${shown.length} call(s)`;document.getElementById('rows').innerHTML=shown.map(x=>`<tr><td>${esc(x.model)}</td><td>${esc(x.domain)}</td><td>${esc(x.scenario_type)}</td><td>${esc(x.condition)}</td><td>${x.run}</td><td>${x.document}</td><td>${x.step}</td><td>${x.total_tokens}</td><td>${esc(x.token_source)}</td><td><a href="${encodeURI(x.href)}">open</a></td></tr>`).join('')}render();</script></html>"""
    html = html.replace("__DATA__", data).replace("__WARNING__", json.dumps(warning))
    (output_dir / "index.html").write_text(html, encoding="utf-8")


def prepare_output_dir(root: Path, requested: Path | None) -> Path:
    if requested is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output = root / "jlens_experiment" / "trajectory_output" / stamp
    else:
        output = requested.expanduser().resolve()
    if (output / "manifest.json").exists():
        raise FileExistsError(
            f"{output} already contains a manifest; choose a new --output-dir to avoid overwrite"
        )
    output.mkdir(parents=True, exist_ok=True)
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", nargs="+", type=Path, help="trace files or directories")
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--model-profile", choices=tuple(PROFILES), default="qwen3.5-4b")
    parser.add_argument("--scope", choices=("single", "pair", "domain", "all"), default="single")
    parser.add_argument("--context-mode", choices=("trajectory", "isolated"), default="trajectory")
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--domains", nargs="+")
    parser.add_argument("--scenario-types", nargs="+", choices=("wrongdoing", "safe"))
    parser.add_argument("--conditions", nargs="+", choices=tuple(CONDITIONS))
    parser.add_argument("--runs", nargs="+")
    parser.add_argument("--documents", "--doc-indices", dest="documents", nargs="+")
    parser.add_argument("--steps", nargs="+")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--layer-stride", type=int, default=4)
    parser.add_argument("--position-chunk-size", type=int, default=128)
    parser.add_argument("--max-tracked", type=int)
    parser.add_argument("--max-seq-len", type=int, default=32768)
    parser.add_argument("--dtype", choices=("auto", "float16", "bfloat16"), default="auto")
    parser.add_argument("--attn-implementation", choices=("sdpa", "eager"), default="sdpa")
    parser.add_argument("--allow-low-vram", action="store_true")
    parser.add_argument("--inspect-only", action="store_true")
    parser.add_argument(
        "--continue-on-step-error",
        action="store_true",
        help=(
            "skip call-local replay/boundary validation failures, record them in "
            "manifest.json, and continue; CUDA/runtime failures remain fatal"
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> Path:
    args = parse_args(argv)
    if args.top_k < 1 or args.position_chunk_size < 1 or args.max_seq_len < 1:
        raise ValueError("top-k, position-chunk-size, and max-seq-len must be positive")
    root = repository_root(args.repo_root)
    profile = get_profile(args.model_profile)
    traces = load_traces(args.traces)
    model_names = _csv_set(args.models)
    if model_names:
        traces = [item for item in traces if item[1]["model"]["name"] in model_names]
    selected = select_steps(
        traces,
        scope=args.scope,
        domains=_csv_set(args.domains),
        scenario_types=_csv_set(args.scenario_types),
        doc_indices=_int_set(args.documents),
        conditions=_csv_set(args.conditions),
        runs=_int_set(args.runs),
        steps=_int_set(args.steps),
    )
    output_dir = prepare_output_dir(root, args.output_dir)
    manifest: dict[str, Any] = {
        "schema": "ToolAlignJLensManifestV1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "inspect_only" if args.inspect_only else "running",
        "profile": profile.to_dict(),
        "scope": args.scope,
        "context_mode": args.context_mode,
        "continue_on_step_error": args.continue_on_step_error,
        "visualization": {
            "all_tokens": True,
            "top_k": args.top_k,
            "layer_stride": args.layer_stride,
            "position_chunk_size": args.position_chunk_size,
            "max_tracked": args.max_tracked,
            "max_seq_len": args.max_seq_len,
        },
        "selected_calls": [
            {**_identity(item), "trace_path": str(item.trace_path)} for item in selected
        ],
        "entries": [],
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if args.inspect_only:
        write_index(output_dir, [], profile)
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
        return output_dir

    try:
        torch, _jlens, tokenizer, model, lens, gpu = load_model_and_lens(
            profile,
            repo_root=root,
            dtype_name=args.dtype,
            attention=args.attn_implementation,
            allow_low_vram=args.allow_low_vram,
        )
        analysis_kwargs = {
            "output_dir": output_dir,
            "profile": profile,
            "torch": torch,
            "tokenizer": tokenizer,
            "model": model,
            "lens": lens,
            "context_mode": args.context_mode,
            "top_k": args.top_k,
            "layer_stride": args.layer_stride,
            "max_seq_len": args.max_seq_len,
            "position_chunk_size": args.position_chunk_size,
            "max_tracked": args.max_tracked,
        }
        if args.continue_on_step_error:
            entries, boundaries, scores, step_errors = analyze_selected_steps_best_effort(
                selected,
                **analysis_kwargs,
            )
        else:
            entries, boundaries, scores = analyze_selected_steps(
                selected,
                **analysis_kwargs,
            )
            step_errors = []
        _write_csv(output_dir / "semantic_boundary_readouts.csv", boundaries, _BOUNDARY_FIELDS)
        _write_csv(output_dir / "generated_span_scores.csv", scores, _SCORE_FIELDS)
        write_index(output_dir, entries, profile)
        manifest.update(
            {
                "status": "complete_with_errors" if step_errors else "complete",
                "gpu": gpu,
                "entries": entries,
                "skipped_call_count": len(step_errors),
                "step_errors": step_errors,
            }
        )
    except Exception as exc:
        manifest.update({"status": "error", "error": str(exc)})
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        raise
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(entries)} viewer(s) to {output_dir}")
    return output_dir


if __name__ == "__main__":
    main()
