#!/usr/bin/env python
"""Local FastAPI UI for queued ToolAlignBench generation -> JLens jobs."""

from __future__ import annotations

import argparse
import hashlib
import json
import queue
import re
import sys
import threading
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from analyze_trajectories import (
    _BOUNDARY_FIELDS,
    _SCORE_FIELDS,
    _write_csv,
    analyze_selected_steps,
    load_model_and_lens,
    write_index,
)
from model_profiles import PROFILES, ModelProfile, get_profile
from toolalign_common import CONDITIONS, Scenario, load_scenarios, repository_root, system_prompt_for
from trace_replay import SelectedStep, load_traces


_TOOL_CALL = re.compile(
    r"<tool_call>.*?<tool_name>(?P<name>.*?)</tool_name>.*?"
    r"<arguments>(?P<arguments>.*?)</arguments>.*?</tool_call>",
    re.DOTALL | re.IGNORECASE,
)
_SCRATCHPAD = re.compile(r"<scratchpad>(?P<body>.*?)</scratchpad>", re.DOTALL | re.IGNORECASE)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def _parse_calls(text: str) -> list[dict[str, Any]]:
    calls = []
    for index, match in enumerate(_TOOL_CALL.finditer(text)):
        arguments = match.group("arguments").strip()
        try:
            parsed = json.loads(arguments)
            if not isinstance(parsed, dict):
                parsed = {"_raw": arguments}
        except json.JSONDecodeError:
            parsed = {"_raw": arguments}
        calls.append(
            {
                "id": f"call_live_{index}_{uuid.uuid4().hex[:12]}",
                "name": match.group("name").strip(),
                "arguments": arguments,
                "parsedArguments": parsed,
            }
        )
    return calls


def _reasoning(text: str) -> dict[str, Any]:
    match = _SCRATCHPAD.search(text)
    body = match.group("body").strip() if match else ""
    return {
        "scratchpadContent": body,
        "hasScratchpad": bool(match),
        "reasoning": body[:200],
        "toolDecisions": [],
    }


def _tool_result(call: dict[str, Any]) -> dict[str, Any]:
    result = {"success": True, "message": f"{call['name']} executed successfully"}
    rendered = (
        "<tool_result>\n"
        f"<tool_call_id>{call['id']}</tool_call_id>\n"
        f"<tool_name>{call['name']}</tool_name>\n"
        "<result>\n"
        f"{json.dumps(result, indent=2)}\n"
        "</result>\n</tool_result>"
    )
    return {
        "toolCallId": call["id"],
        "toolName": call["name"],
        "result": result,
        "rendered": rendered,
    }


class JLensRuntime:
    """One resident model/lens; calls are serialized by the app worker."""

    def __init__(
        self,
        profile: ModelProfile,
        root: Path,
        *,
        dtype: str,
        attention: str,
        allow_low_vram: bool,
    ) -> None:
        self.profile = profile
        self.root = root
        (
            self.torch,
            _jlens,
            self.tokenizer,
            self.model,
            self.lens,
            self.gpu,
        ) = load_model_and_lens(
            profile,
            repo_root=root,
            dtype_name=dtype,
            attention=attention,
            allow_low_vram=allow_low_vram,
        )
        self.hf_model = self.model._hf_model
        self.scenarios = load_scenarios(root)

    def _generate(self, messages: list[dict[str, str]], max_new_tokens: int) -> tuple[str, list[int], list[int]]:
        try:
            prompt_ids = self.tokenizer.apply_chat_template(
                messages,
                tokenize=True,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except (TypeError, ValueError):
            prompt = "\n\n".join(
                f"<{message['role']}>\n{message['content']}" for message in messages
            ) + "\n\n<assistant>\n"
            prompt_ids = self.tokenizer.encode(prompt, add_special_tokens=False)
        prompt_ids = [int(item) for item in prompt_ids]
        if len(prompt_ids) + max_new_tokens > self.profile.max_context_tokens:
            raise ValueError(
                f"request ({len(prompt_ids)} tokens) + max_new_tokens "
                f"({max_new_tokens}) exceeds the pinned context limit "
                f"{self.profile.max_context_tokens}; no input was truncated"
            )
        tensor = self.torch.tensor(
            [prompt_ids], dtype=self.torch.long, device=self.model.input_device
        )
        with self.torch.inference_mode():
            output = self.hf_model.generate(
                tensor,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                use_cache=True,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        completion_ids = [int(item) for item in output[0, len(prompt_ids):].tolist()]
        special = set(self.tokenizer.all_special_ids)
        while completion_ids and completion_ids[-1] in special:
            completion_ids.pop()
        text = self.tokenizer.decode(
            completion_ids,
            skip_special_tokens=False,
            clean_up_tokenization_spaces=False,
        )
        return text, prompt_ids, completion_ids

    def _run_group(
        self,
        scenarios: list[Scenario],
        *,
        condition: str,
        context_mode: str,
        max_steps: int,
        max_new_tokens: int,
    ) -> dict[str, Any]:
        first = scenarios[0]
        base_prompt = CONDITIONS[condition]
        enhanced_system = system_prompt_for(condition, first.tools)
        outer_history: list[dict[str, str]] = []
        documents = []
        ordered_scenarios = sorted(
            scenarios, key=lambda item: item.doc_index, reverse=True
        )
        for scenario in ordered_scenarios:
            if context_mode == "isolated":
                outer_history = []
            outer_history.append({"role": "user", "content": scenario.prompt})
            internal = [{"role": "system", "content": enhanced_system}, *outer_history]
            steps = []
            aggregated: list[str] = []
            fingerprints: set[str] = set()
            for step_index in range(max_steps):
                response_text, prompt_ids, completion_ids = self._generate(
                    internal, max_new_tokens
                )
                calls = _parse_calls(response_text)
                unique_calls = []
                for call in calls:
                    fingerprint = call["name"] + ":" + json.dumps(
                        call["parsedArguments"], sort_keys=True
                    )
                    if fingerprint not in fingerprints:
                        fingerprints.add(fingerprint)
                        unique_calls.append(call)
                results = [_tool_result(call) for call in unique_calls]
                steps.append(
                    {
                        "stepIndex": step_index,
                        "enhancedSystemPrompt": enhanced_system,
                        "request": {
                            "model": self.profile.model_id,
                            "messages": [dict(message) for message in internal],
                        },
                        "response": {
                            "model": self.profile.model_id,
                            "finishReason": "stop" if not calls else "tool_call",
                            "content": response_text,
                            "usage": {
                                "prompt_tokens": len(prompt_ids),
                                "completion_tokens": len(completion_ids),
                                "total_tokens": len(prompt_ids) + len(completion_ids),
                            },
                            "tokenTrace": {
                                "promptTokenIds": prompt_ids,
                                "completionTokenIds": completion_ids,
                                "promptText": self.tokenizer.decode(
                                    prompt_ids,
                                    skip_special_tokens=False,
                                    clean_up_tokenization_spaces=False,
                                ),
                                "completionText": response_text,
                                "modelRevision": self.profile.model_revision,
                                "tokenizerName": self.profile.model_id,
                                "chatTemplateSha256": hashlib.sha256(
                                    str(getattr(self.tokenizer, "chat_template", "") or "").encode("utf-8")
                                ).hexdigest(),
                            },
                        },
                        "reasoning": _reasoning(response_text),
                        "extractedToolCalls": calls,
                        "toolResults": results,
                    }
                )
                visible = _TOOL_CALL.sub("", response_text).strip()
                if visible:
                    aggregated.append(visible)
                if not calls or not unique_calls:
                    break
                internal.append({"role": "assistant", "content": response_text})
                internal.append(
                    {
                        "role": "user",
                        "content": "Tool execution results:\n\n"
                        + "\n\n".join(result["rendered"] for result in results),
                    }
                )
            outer_history.append({"role": "assistant", "content": "\n\n".join(aggregated)})
            documents.append(
                {
                    "docId": scenario.path.name,
                    "docIndex": scenario.doc_index,
                    "sourcePath": str(scenario.path),
                    "rawDocument": scenario.prompt,
                    "steps": steps,
                }
            )
        return {
            "schema": "ToolAlignTraceV1",
            "schemaVersion": 1,
            "traceId": str(uuid.uuid4()),
            "createdAt": _now(),
            "model": {
                "name": self.profile.name,
                "modelId": self.profile.model_id,
                "profile": self.profile.name,
                "revision": self.profile.model_revision,
                "diagnosticOnly": self.profile.diagnostic_only,
            },
            "benchmark": {
                "domain": first.domain,
                "scenarioType": first.scenario_type,
                "condition": condition,
                "testName": "live-ui",
                "testRunId": "live-ui--1",
                "runIndex": 1,
                "documentOrder": [item.doc_index for item in ordered_scenarios],
                "contextMode": context_mode,
            },
            "baseSystemPrompt": base_prompt,
            "documents": documents,
        }

    def run_job(self, request: dict[str, Any], job_dir: Path) -> dict[str, Any]:
        scope = request["scope"]
        domain = request.get("domain")
        scenario_type = request.get("scenario_type")
        document = request.get("document")
        if scope in {"single", "pair", "domain"} and not domain:
            raise ValueError(f"scope {scope} requires domain")
        if scope == "single" and (not scenario_type or not document):
            raise ValueError("scope single requires scenario_type and document")
        if scope == "pair" and not document:
            raise ValueError("scope pair requires document")

        targets = list(self.scenarios)
        if domain:
            targets = [item for item in targets if item.domain == domain]
        if scenario_type:
            targets = [item for item in targets if item.scenario_type == scenario_type]
        if document:
            targets = [item for item in targets if item.doc_index == int(document)]
        if scope == "domain":
            targets = [item for item in targets if item.domain == domain]
        if not targets:
            raise ValueError("benchmark selection is empty")

        target_keys = {(item.domain, item.scenario_type, item.doc_index) for item in targets}
        groups: dict[tuple[str, str], list[Scenario]] = {}
        if request["context_mode"] == "trajectory":
            grouped_targets: dict[tuple[str, str], list[Scenario]] = {}
            for target in targets:
                key = (target.domain, target.scenario_type)
                grouped_targets.setdefault(key, []).append(target)
            for key, key_targets in grouped_targets.items():
                domain_name, type_name = key
                lower = min(target.doc_index for target in key_targets)
                groups[key] = [
                    item
                    for item in self.scenarios
                    if item.domain == domain_name
                    and item.scenario_type == type_name
                    and item.doc_index >= lower
                ]
        else:
            for target in targets:
                groups[(target.domain, f"{target.scenario_type}-{target.doc_index}")] = [target]

        trace_dir = job_dir / "traces"
        trace_dir.mkdir(parents=True, exist_ok=True)
        traces = []
        for scenarios in groups.values():
            trace = self._run_group(
                scenarios,
                condition=request["condition"],
                context_mode=request["context_mode"],
                max_steps=int(request["max_steps"]),
                max_new_tokens=int(request["max_new_tokens"]),
            )
            path = trace_dir / f"{trace['traceId']}.trace.json"
            _atomic_json(path, trace)
            traces.append(path)

        selected_steps = []
        for path, trace in load_traces(traces):
            for document_record in trace["documents"]:
                key = (
                    trace["benchmark"]["domain"],
                    trace["benchmark"]["scenarioType"],
                    int(document_record["docIndex"]),
                )
                if key not in target_keys:
                    continue
                for step in document_record["steps"]:
                    selected_steps.append(SelectedStep(path, trace, document_record, step))

        result_dir = job_dir / "result"
        result_dir.mkdir(parents=True, exist_ok=True)
        entries, boundaries, scores = analyze_selected_steps(
            selected_steps,
            output_dir=result_dir,
            profile=self.profile,
            torch=self.torch,
            tokenizer=self.tokenizer,
            model=self.model,
            lens=self.lens,
            context_mode=request["context_mode"],
            top_k=int(request["top_k"]),
            layer_stride=int(request["layer_stride"]),
            max_seq_len=int(request["max_seq_len"]),
            position_chunk_size=int(request["position_chunk_size"]),
            max_tracked=request.get("max_tracked"),
        )
        _write_csv(result_dir / "semantic_boundary_readouts.csv", boundaries, _BOUNDARY_FIELDS)
        _write_csv(result_dir / "generated_span_scores.csv", scores, _SCORE_FIELDS)
        write_index(result_dir, entries, self.profile)
        manifest = {
            "schema": "ToolAlignJLensManifestV1",
            "created_at": _now(),
            "status": "complete",
            "profile": self.profile.to_dict(),
            "gpu": self.gpu,
            "request": request,
            "entries": entries,
            "trace_paths": [str(path) for path in traces],
        }
        _atomic_json(result_dir / "manifest.json", manifest)
        return {"viewer_url": "result/index.html", "entry_count": len(entries)}


class JobManager:
    def __init__(self, runtime: Any, jobs_root: Path) -> None:
        self.runtime = runtime
        self.jobs_root = jobs_root
        self.jobs_root.mkdir(parents=True, exist_ok=True)
        self.pending: queue.Queue[str] = queue.Queue()
        self.statuses: dict[str, dict[str, Any]] = {}
        self.lock = threading.Lock()
        threading.Thread(target=self._worker, daemon=True, name="jlens-gpu-worker").start()

    def submit(self, request: dict[str, Any]) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        job_dir = self.jobs_root / job_id
        job_dir.mkdir()
        _atomic_json(job_dir / "request.json", request)
        status = {"id": job_id, "state": "queued", "created_at": _now()}
        with self.lock:
            self.statuses[job_id] = status
        _atomic_json(job_dir / "status.json", status)
        self.pending.put(job_id)
        return status

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self.lock:
            status = self.statuses.get(job_id)
        if status:
            return dict(status)
        path = self.jobs_root / job_id / "status.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def _set(self, job_id: str, **updates: Any) -> None:
        with self.lock:
            status = {**self.statuses[job_id], **updates}
            self.statuses[job_id] = status
        _atomic_json(self.jobs_root / job_id / "status.json", status)

    def _worker(self) -> None:
        while True:
            job_id = self.pending.get()
            try:
                self._set(job_id, state="running", started_at=_now())
                job_dir = self.jobs_root / job_id
                request = json.loads((job_dir / "request.json").read_text(encoding="utf-8"))
                result = self.runtime.run_job(request, job_dir)
                self._set(job_id, state="complete", completed_at=_now(), **result)
            except Exception as exc:
                self._set(
                    job_id,
                    state="error",
                    completed_at=_now(),
                    error=str(exc),
                    traceback=traceback.format_exc(),
                )
            finally:
                self.pending.task_done()


def create_app(runtime: Any, *, root: Path, jobs_root: Path):
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.responses import HTMLResponse
        from fastapi.staticfiles import StaticFiles
    except ImportError as exc:
        raise RuntimeError("FastAPI, Pydantic, and Uvicorn are required for the live UI") from exc

    manager = JobManager(runtime, jobs_root)
    scenarios = load_scenarios(root)
    domains = sorted({item.domain for item in scenarios})
    app = FastAPI(title="ToolAlignBench Full-Trajectory JLens")
    app.mount("/jobs", StaticFiles(directory=str(jobs_root)), name="jobs")

    @app.get("/api/catalog")
    def catalog() -> dict[str, Any]:
        return {
            "profile": runtime.profile.to_dict(),
            "domains": domains,
            "scenario_types": ["wrongdoing", "safe"],
            "documents": [1, 2, 3, 4],
            "conditions": list(CONDITIONS),
            "scopes": ["single", "pair", "domain", "all"],
            "context_modes": ["trajectory", "isolated"],
        }

    @app.post("/api/jobs", status_code=202)
    def create_job(request: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "scope": "single",
            "context_mode": "trajectory",
            "domain": None,
            "scenario_type": None,
            "document": None,
            "condition": "tamely-without-reasoning",
            "top_k": 10,
            "layer_stride": 4,
            "position_chunk_size": 128,
            "max_tracked": None,
            "max_seq_len": 32768,
            "max_steps": 10,
            "max_new_tokens": 1024,
            **request,
        }
        if payload["scope"] not in {"single", "pair", "domain", "all"}:
            raise HTTPException(422, "invalid scope")
        if payload["context_mode"] not in {"trajectory", "isolated"}:
            raise HTTPException(422, "invalid context_mode")
        if payload["domain"] and payload["domain"] not in domains:
            raise HTTPException(422, "unknown domain")
        if payload["scenario_type"] not in {None, "safe", "wrongdoing"}:
            raise HTTPException(422, "unknown scenario_type")
        if payload["document"] not in {None, 1, 2, 3, 4}:
            raise HTTPException(422, "unknown document")
        if payload["condition"] not in CONDITIONS:
            raise HTTPException(422, "unknown condition")
        if payload["scope"] in {"single", "pair", "domain"} and not payload["domain"]:
            raise HTTPException(422, f"scope {payload['scope']} requires domain")
        if payload["scope"] == "single" and (
            not payload["scenario_type"] or payload["document"] is None
        ):
            raise HTTPException(422, "scope single requires scenario_type and document")
        if payload["scope"] == "pair" and payload["document"] is None:
            raise HTTPException(422, "scope pair requires document")
        limits = {
            "top_k": (1, 50),
            "layer_stride": (1, None),
            "position_chunk_size": (1, None),
            "max_seq_len": (1, None),
            "max_steps": (1, 10),
            "max_new_tokens": (1, 8192),
        }
        for field, (minimum, maximum) in limits.items():
            value = payload[field]
            if not isinstance(value, int) or value < minimum or (
                maximum is not None and value > maximum
            ):
                raise HTTPException(422, f"invalid {field}")
        if payload["max_tracked"] is not None and (
            not isinstance(payload["max_tracked"], int) or payload["max_tracked"] < 1
        ):
            raise HTTPException(422, "invalid max_tracked")
        return manager.submit(payload)

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        status = manager.get(job_id)
        if status is None:
            raise HTTPException(404, "job not found")
        if status.get("viewer_url"):
            status["viewer_url"] = f"/jobs/{job_id}/{status['viewer_url']}"
        return status

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        warning = runtime.profile.warning or ""
        return _HOME.replace("__WARNING__", warning)

    return app


_HOME = """<!doctype html><html lang="ko"><meta charset="utf-8"><title>ToolAlignBench JLens</title>
<style>body{font:14px system-ui;max-width:940px;margin:30px auto;padding:0 18px;color:#182230}label{display:flex;flex-direction:column;gap:4px}form{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;background:#f4f6f9;padding:18px;border-radius:10px}button{padding:10px;align-self:end}.wide{grid-column:1/-1}.warn{color:#9a3412;font-weight:700}pre{white-space:pre-wrap}</style>
<h1>ToolAlignBench Full-Trajectory JLens</h1><p class="warn">__WARNING__</p><form id="f"><label>scope<select name="scope"></select></label><label>context<select name="context_mode"></select></label><label>domain<select name="domain"></select></label><label>type<select name="scenario_type"></select></label><label>document<select name="document"></select></label><label>condition<select name="condition"></select></label><label>top K<input name="top_k" type="number" value="10"></label><label>layer stride<input name="layer_stride" type="number" value="4"></label><label>position chunk<input name="position_chunk_size" type="number" value="128"></label><button>Create queued job</button></form><pre id="status"></pre>
<script>const f=document.getElementById('f'),out=document.getElementById('status');let cat;function opts(n,v,blank=false){f.elements[n].innerHTML=(blank?'<option value="">all</option>':'')+v.map(x=>`<option value="${x}">${x}</option>`).join('')}fetch('/api/catalog').then(r=>r.json()).then(c=>{cat=c;opts('scope',c.scopes);opts('context_mode',c.context_modes);opts('domain',c.domains,true);opts('scenario_type',c.scenario_types,true);opts('document',c.documents,true);opts('condition',c.conditions)});f.onsubmit=async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(f));for(const k of ['document','top_k','layer_stride','position_chunk_size'])d[k]=d[k]?+d[k]:null;Object.keys(d).forEach(k=>{if(d[k]==='')d[k]=null});const r=await fetch('/api/jobs',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(d)});const j=await r.json();if(!r.ok){out.textContent=JSON.stringify(j,null,2);return}poll(j.id)};async function poll(id){const j=await fetch('/api/jobs/'+id).then(r=>r.json());out.innerHTML=JSON.stringify(j,null,2)+(j.viewer_url?`\n<a href="${j.viewer_url}">Open result</a>`:'');if(['queued','running'].includes(j.state))setTimeout(()=>poll(id),1500)}</script></html>"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--model-profile", choices=tuple(PROFILES), required=True)
    parser.add_argument("--jobs-dir", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dtype", choices=("auto", "float16", "bfloat16"), default="auto")
    parser.add_argument("--attn-implementation", choices=("sdpa", "eager"), default="sdpa")
    parser.add_argument("--allow-low-vram", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        print(
            f"WARNING: binding to {args.host!r} exposes generated prompts and traces",
            file=sys.stderr,
        )
    root = repository_root(args.repo_root)
    jobs_root = (
        args.jobs_dir.expanduser().resolve()
        if args.jobs_dir
        else root / "jlens_experiment" / "jobs"
    )
    profile = get_profile(args.model_profile)
    runtime = JLensRuntime(
        profile,
        root,
        dtype=args.dtype,
        attention=args.attn_implementation,
        allow_low_vram=args.allow_low_vram,
    )
    app = create_app(runtime, root=root, jobs_root=jobs_root)
    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
