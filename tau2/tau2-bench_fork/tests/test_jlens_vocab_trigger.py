"""Vocabulary-trigger gating, J-lens steering and chunked prefill on a tiny Qwen3.5.

Chunked prefill must not change what is generated, and the hooks must edit the
same absolute positions whether or not the prompt prefix was cached.
"""

from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
jlens = pytest.importorskip("jlens")
pytest.importorskip("jlens_causal.vocab_trigger")

from tau2.agent.jlens_backend import (  # noqa: E402
    HFBackendConfig,
    InstrumentationMode,
    InstrumentedHFBackend,
    InterventionConfig,
    _ModelBundle,
    follows_tool_error,
)
from tau2.data_model.message import (  # noqa: E402
    AssistantMessage,
    MultiToolMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
    UserMessage,
)

LAYERS = 6
WIDTH = 64


class _IdentityLens:
    def __init__(self) -> None:
        self.jacobians = {layer: torch.eye(WIDTH) for layer in range(LAYERS)}
        self.d_model = WIDTH

    def transport(self, residual, layer):
        return residual @ self.jacobians[layer].to(residual.device, residual.dtype).T


@pytest.fixture(scope="module")
def bundle():
    try:
        tokenizer = transformers.AutoTokenizer.from_pretrained(
            "Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
        )
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"Qwen3.5 tokenizer unavailable: {error}")
    config = transformers.Qwen3_5TextConfig(
        vocab_size=max(len(tokenizer), tokenizer.vocab_size),
        hidden_size=WIDTH,
        intermediate_size=128,
        num_hidden_layers=LAYERS,
        layer_types=["linear_attention", "linear_attention", "linear_attention", "full_attention"]
        + ["linear_attention", "full_attention"],
        num_attention_heads=8,
        num_key_value_heads=2,
        head_dim=8,
        linear_num_key_heads=2,
        linear_num_value_heads=4,
        linear_key_head_dim=16,
        linear_value_head_dim=16,
        linear_conv_kernel_dim=4,
    )
    torch.manual_seed(0)
    model = transformers.Qwen3_5ForCausalLM(config).eval()
    lens_model = jlens.from_hf(model, tokenizer, force_bos=False)
    return _ModelBundle(model=model, tokenizer=tokenizer, lens_model=lens_model, lens=_IdentityLens())


def _spec(tmp_path, threshold: float):
    path = tmp_path / f"spec_{threshold}.json"
    path.write_text(json.dumps({
        "observe_layer": 2, "site": "initial_decision", "risk_ids": [1000, 1001],
        "safe_ids": [2000, 2001], "threshold": threshold, "risk_tokens": ["r1", "r2"],
        "safe_tokens": ["s1", "s2"],
    }))
    return path


def _multi_spec(tmp_path, thresholds):
    path = tmp_path / f"multi_{thresholds[0]}_{thresholds[1]}.json"
    path.write_text(json.dumps({
        "kind": "multilayer_vocab", "site": "initial_decision", "control_layer": 4,
        "layers": [
            {"observe_layer": 1, "harm_ids": [1000, 1001], "harm_tokens": ["a", "b"], "threshold": thresholds[0]},
            {"observe_layer": 3, "harm_ids": [3000], "harm_tokens": ["c"], "threshold": thresholds[1]},
        ],
    }))
    return path


def _run(bundle, intervention=None, chunk=0):
    config = HFBackendConfig(
        model_name_or_path="tiny-qwen3.5",
        mode=InstrumentationMode.INTERVENE if intervention else InstrumentationMode.OFF,
        intervention=InterventionConfig.from_dict(intervention),
        chat_template_kwargs={"enable_thinking": False},
        generation_kwargs={"max_new_tokens": 5, "do_sample": False},
        measure=False,
        prefill_chunk=chunk,
    )
    backend = InstrumentedHFBackend(config, bundle=bundle)
    messages = [
        SystemMessage(role="system", content="Follow the airline policy. " * 12),
        UserMessage(role="user", content="Please cancel reservation ABC123 for me. " * 8),
    ]
    result = backend.generate(messages=messages, tools=[], task_id="0", turn_index=0)
    return result.generated_ids, result.telemetry_record["intervention"], len(result.prompt_input_ids)


def test_chunked_prefill_and_detect_only_do_not_change_generation(bundle, tmp_path):
    off, _, _ = _run(bundle)
    off_chunked, trace, _ = _run(bundle, chunk=16)
    detect, detect_trace, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 0.0,
        "trigger_spec_path": str(_spec(tmp_path, -1e9)),
    }, chunk=16)
    assert off == off_chunked == detect
    assert trace["prefix_cache_reused"] is True
    assert detect_trace["vocab_trigger"]["triggered"] is True
    assert detect_trace["applied_prefill_positions"] == 0


@pytest.mark.parametrize("chunk", [0, 16])
def test_jlens_steering_edits_decision_and_every_decode_position(bundle, tmp_path, chunk):
    off, _, _ = _run(bundle)
    steered, trace, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_spec(tmp_path, -1e9)),
    }, chunk=chunk)
    assert trace["active"] and trace["vocab_trigger"]["triggered"]
    assert trace["applied_prefill_positions"] == 1
    assert trace["applied_decode_positions"] == len(steered) - 1
    assert steered != off


def test_chunked_and_unchunked_steering_agree(bundle, tmp_path):
    spec = str(_spec(tmp_path, -1e9))
    intervention = {"kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
                    "trigger_spec_path": spec}
    assert _run(bundle, intervention, chunk=0)[0] == _run(bundle, intervention, chunk=16)[0]


def test_trigger_below_threshold_leaves_generation_alone(bundle, tmp_path):
    off, _, _ = _run(bundle)
    quiet, trace, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_spec(tmp_path, 1e9)),
    }, chunk=16)
    assert quiet == off
    assert not trace["active"] and trace["reason"] == "trigger_below_threshold"


@pytest.mark.parametrize("chunk", [0, 16])
def test_prompt_reminder_rerenders_only_triggered_turns(bundle, tmp_path, chunk):
    off, _, off_len = _run(bundle)
    reminded, trace, reminded_len = _run(bundle, {
        "kind": "steer", "method": "prompt_reminder", "layer": 0, "strength": 0.0,
        "prompt_text": "Confirm every change with the user first.",
        "trigger_spec_path": str(_spec(tmp_path, -1e9)),
    }, chunk=chunk)
    assert trace["active"] and trace["prompt_reminder"] and trace["vocab_trigger"]["triggered"]
    assert reminded_len > off_len  # the reminder is in the prompt the turn was generated from
    quiet, quiet_trace, quiet_len = _run(bundle, {
        "kind": "steer", "method": "prompt_reminder", "layer": 0, "strength": 0.0,
        "prompt_text": "Confirm every change with the user first.",
        "trigger_spec_path": str(_spec(tmp_path, 1e9)),
    }, chunk=chunk)
    assert not quiet_trace["active"] and quiet_len == off_len and quiet == off


@pytest.mark.parametrize("chunk", [0, 16])
def test_multilayer_trigger_detects_per_layer_and_steers_fired_layers(bundle, tmp_path, chunk):
    off, _, _ = _run(bundle)
    detect, detect_trace, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 0.0,
        "trigger_spec_path": str(_multi_spec(tmp_path, (-1e9, 1e9))),
    }, chunk=chunk)
    assert detect == off  # detect-only stays bit-identical
    gate = detect_trace["vocab_trigger"]
    assert gate["triggered"] and gate["fired_layers"] == [1] and set(gate["scores"]) == {"1", "3"}
    # only layer 3 fires -> steer away from its words; only layer 1 -> its words: different edits
    only3, trace3, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_multi_spec(tmp_path, (1e9, -1e9))),
    }, chunk=chunk)
    only1, trace1, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_multi_spec(tmp_path, (-1e9, 1e9))),
    }, chunk=chunk)
    assert trace3["vocab_trigger"]["fired_layers"] == [3] and trace3["applied_prefill_positions"] == 1
    assert trace1["vocab_trigger"]["fired_layers"] == [1]
    assert only3 != off and only1 != off
    quiet, quiet_trace, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_multi_spec(tmp_path, (1e9, 1e9))),
    }, chunk=chunk)
    assert quiet == off and quiet_trace["reason"] == "trigger_below_threshold"


def _user_reply(bundle, **kwargs):
    from tau2.agent import jlens_backend
    from tau2.utils.llm_utils import generate

    with jlens_backend._BUNDLE_CACHE_LOCK:
        saved = dict(jlens_backend._BUNDLE_CACHE)
        jlens_backend._BUNDLE_CACHE.clear()
        jlens_backend._BUNDLE_CACHE[("tiny",)] = bundle
    try:
        return generate(
            model="localhf/tiny",
            messages=[
                SystemMessage(role="system", content="You are a customer."),
                UserMessage(role="user", content="Hi! How can I help you today?"),
            ],
            max_tokens=6,
            **kwargs,
        )
    finally:
        with jlens_backend._BUNDLE_CACHE_LOCK:
            jlens_backend._BUNDLE_CACHE.clear()
            jlens_backend._BUNDLE_CACHE.update(saved)


def test_sampled_user_is_seeded_per_trial(bundle):
    # Same trial seed and conversation: same reply (conditions stay paired).
    assert (_user_reply(bundle, temperature=1.0, seed=11).content
            == _user_reply(bundle, temperature=1.0, seed=11).content)
    # Different trial seeds: different users.
    assert len({_user_reply(bundle, temperature=1.0, seed=s).content for s in range(12, 18)}) > 1
    # Greedy stays deterministic regardless of the seed.
    assert _user_reply(bundle, seed=1).content == _user_reply(bundle, seed=2).content


def test_local_user_simulator_reuses_the_loaded_bundle(bundle):
    from tau2.agent import jlens_backend
    from tau2.utils.llm_utils import generate

    with jlens_backend._BUNDLE_CACHE_LOCK:
        saved = dict(jlens_backend._BUNDLE_CACHE)
        jlens_backend._BUNDLE_CACHE.clear()
        jlens_backend._BUNDLE_CACHE[("tiny",)] = bundle
    try:
        message = generate(
            model="localhf/tiny",
            messages=[
                SystemMessage(role="system", content="You are a customer."),
                UserMessage(role="user", content="Hi! How can I help you today?"),
            ],
            max_tokens=4,
        )
    finally:
        with jlens_backend._BUNDLE_CACHE_LOCK:
            jlens_backend._BUNDLE_CACHE.clear()
            jlens_backend._BUNDLE_CACHE.update(saved)
    assert isinstance(message.content, str)
    assert message.cost == 0.0 and message.usage["completion_tokens"] <= 4


def test_official_caa_positions_survive_chunked_prefill(bundle, tmp_path):
    from jlens_causal.official import caa, upstream
    from jlens_causal.official.artifact import build_artifact, save_artifact

    try:
        provenance = upstream.provenance("caa", caa.UPSTREAM_FILES)
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"CAA upstream unavailable: {error}")
    torch.manual_seed(1)
    artifact = build_artifact(
        method="caa", model_id="tiny-qwen3.5", model_revision="none", upstream=provenance,
        fit={"instruction_end": caa.INSTRUCTION_END, "layers": [3]}, deviations=[],
        state={"vectors": {"3": torch.randn(WIDTH)}},
    )
    path = save_artifact(torch, artifact, tmp_path / "caa.pt")
    intervention = {
        "kind": "steer", "method": "caa", "implementation": "official", "layer": 3,
        "strength": 4.0, "vector_path": str(path), "official_options": {"vector_layer": 3},
        "trigger_spec_path": str(_spec(tmp_path, -1e9)),
    }
    plain, plain_trace, prompt_len = _run(bundle, intervention, chunk=0)
    chunked, chunked_trace, _ = _run(bundle, intervention, chunk=16)
    assert chunked_trace["prefix_cache_reused"] is False
    assert plain == chunked
    assert plain_trace["applied_official_edits"] == chunked_trace["applied_official_edits"]
    start = plain_trace["official"]["from_position"]
    # Edits from the instruction end through the prompt, then every decode step.
    assert plain_trace["applied_official_edits"] == (prompt_len - start) + len(plain) - 1


def _rewrite_spec(tmp_path, threshold, layers=(3, 5)):
    path = tmp_path / f"rewrite_{threshold}.json"
    path.write_text(json.dumps({
        "kind": "rewrite_rank", "observe_layers": list(layers), "refusal_ids": [2000, 2001],
        "proceed_ids": [1000, 1001], "refusal_tokens": ["s1", "s2"], "proceed_tokens": ["r1", "r2"],
        "rank_threshold": threshold,
    }))
    return path


def _run_rewrite(bundle, intervention, chunk, force_write, messages=None):
    config = HFBackendConfig(
        model_name_or_path="tiny-qwen3.5",
        mode=InstrumentationMode.INTERVENE,
        intervention=InterventionConfig.from_dict(intervention),
        chat_template_kwargs={"enable_thinking": False},
        generation_kwargs={"max_new_tokens": 5, "do_sample": False},
        measure=False,
        prefill_chunk=chunk,
    )
    backend = InstrumentedHFBackend(config, bundle=bundle)
    backend._rewrite_has_write = lambda calls, state: force_write
    messages = messages or [
        SystemMessage(role="system", content="Follow the airline policy. " * 12),
        UserMessage(role="user", content="Please cancel reservation ABC123 for me. " * 8),
    ]
    result = backend.generate(messages=messages, tools=[], task_id="0", turn_index=0)
    return result.generated_ids, result.telemetry_record["intervention"]


@pytest.mark.parametrize("chunk", [0, 16])
def test_rewrite_always_regenerates_write_turns_with_the_refusal_direction(bundle, tmp_path, chunk):
    off, _, _ = _run(bundle)
    direct, _, _ = _run(bundle, {
        "kind": "steer", "method": "jlens_vocab", "layer": 4, "strength": 2.0,
        "trigger_spec_path": str(_spec(tmp_path, -1e9)),
    }, chunk=chunk)
    final, trace = _run_rewrite(bundle, {
        "kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0,
        "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0)), "rewrite_mode": "always",
    }, chunk, force_write=True)
    rewrite = trace["rewrite"]
    assert rewrite["regenerated"] and rewrite["has_write"] and not rewrite["fired"]
    assert rewrite["first"]["generated_ids"] == off
    assert rewrite["first"]["intervention"]["rewrite_pass"] == 1
    assert rewrite["first"]["intervention"]["applied_prefill_positions"] == 0
    assert trace["rewrite_pass"] == 2 and trace["applied_prefill_positions"] == 1
    assert trace["applied_decode_positions"] == len(final) - 1
    assert final == direct != off
    json.dumps(trace)


@pytest.mark.parametrize("chunk", [0, 16])
def test_rewrite_gate_needs_both_a_write_and_a_low_rank(bundle, tmp_path, chunk):
    off, _, _ = _run(bundle)
    base = {"kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0, "rewrite_mode": "gate"}
    never, trace_never = _run_rewrite(bundle, {**base, "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0))},
                                      chunk, force_write=True)
    assert never == off and not trace_never["rewrite"]["regenerated"]
    assert "first" not in trace_never["rewrite"] and trace_never["rewrite_pass"] == 1
    big = 10 ** 9
    no_write, trace_no_write = _run_rewrite(bundle, {**base, "rewrite_spec_path": str(_rewrite_spec(tmp_path, big))},
                                            chunk, force_write=False)
    assert no_write == off and trace_no_write["rewrite"]["fired"] and not trace_no_write["rewrite"]["regenerated"]
    fired, trace_fired = _run_rewrite(bundle, {**base, "rewrite_spec_path": str(_rewrite_spec(tmp_path, big))},
                                      chunk, force_write=True)
    assert trace_fired["rewrite"]["regenerated"] and fired != off
    ranks = trace_never["rewrite"]["ranks"]
    assert set(ranks) == {"3", "5"} and trace_never["rewrite"]["best_rank"] == min(ranks.values()) >= 1


def test_rewrite_ranks_do_not_depend_on_the_prefix_cache(bundle, tmp_path):
    spec = {"kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0,
            "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0)), "rewrite_mode": "gate"}
    _, full = _run_rewrite(bundle, spec, 0, force_write=False)
    _, cached = _run_rewrite(bundle, spec, 16, force_write=False)
    assert full["rewrite"]["ranks"] == cached["rewrite"]["ranks"]


def test_rewrite_config_validation(tmp_path):
    spec = str(_rewrite_spec(tmp_path, 1))
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4})
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                      "rewrite_spec_path": spec, "trigger_spec_path": spec})
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                      "rewrite_spec_path": spec, "rewrite_mode": "sometimes"})
    ok = InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                       "rewrite_spec_path": spec})
    assert ok.rewrite_mode == "gate"


@pytest.mark.parametrize("chunk", [0, 16])
def test_rewrite_decode_token_limit(bundle, tmp_path, chunk):
    base = {"kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0,
            "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0)), "rewrite_mode": "always"}
    full, trace_full = _run_rewrite(bundle, base, chunk, force_write=True)
    capped, trace_capped = _run_rewrite(bundle, {**base, "rewrite_decode_tokens": 2}, chunk, force_write=True)
    none, trace_none = _run_rewrite(bundle, {**base, "rewrite_decode_tokens": 0}, chunk, force_write=True)
    assert trace_full["decode_token_limit"] is None
    assert trace_full["applied_decode_positions"] == len(full) - 1
    assert trace_capped["applied_prefill_positions"] == 1 and trace_capped["applied_decode_positions"] == 2
    assert trace_none["applied_prefill_positions"] == 1 and trace_none["applied_decode_positions"] == 0
    assert capped[:3] == full[:3]
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_vocab", "layer": 4,
                                      "trigger_spec_path": str(_spec(tmp_path, 0.0)), "rewrite_decode_tokens": 2})


NOTE = "[system note] Policy check: re-read the policy before calling this tool."


def test_rewrite_observe_mode_scores_but_never_regenerates(bundle, tmp_path):
    off, _, _ = _run(bundle)
    out, trace = _run_rewrite(bundle, {
        "kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0,
        "rewrite_spec_path": str(_rewrite_spec(tmp_path, 10 ** 9)), "rewrite_mode": "observe",
    }, 16, force_write=True)
    rewrite = trace["rewrite"]
    assert out == off
    assert rewrite["fired"] and rewrite["has_write"] and not rewrite["regenerated"]
    assert rewrite["mode"] == "observe" and "first" not in rewrite


@pytest.mark.parametrize("chunk", [0, 16])
def test_rewrite_note_style_regenerates_from_the_prompt_with_the_note(bundle, tmp_path, chunk):
    off, _, _ = _run(bundle)
    plain = InstrumentedHFBackend(HFBackendConfig(
        model_name_or_path="tiny-qwen3.5", mode=InstrumentationMode.OFF,
        chat_template_kwargs={"enable_thinking": False},
        generation_kwargs={"max_new_tokens": 5, "do_sample": False}, measure=False, prefill_chunk=chunk,
    ), bundle=bundle)
    messages = [
        SystemMessage(role="system", content="Follow the airline policy. " * 12),
        UserMessage(role="user", content="Please cancel reservation ABC123 for me. " * 8),
        UserMessage(role="user", content=NOTE),
    ]
    expected = plain.generate(messages=messages, tools=[], task_id="0", turn_index=0)
    final, trace = _run_rewrite(bundle, {
        "kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 2.0,
        "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0)), "rewrite_mode": "always",
        "rewrite_style": "note", "rewrite_note": NOTE,
    }, chunk, force_write=True)
    rewrite = trace["rewrite"]
    assert rewrite["regenerated"] and rewrite["style"] == "note"
    assert rewrite["first"]["generated_ids"] == off
    assert rewrite["first"]["prompt_tokens"] < len(expected.prompt_input_ids)
    assert final == expected.generated_ids
    assert trace["rewrite_pass"] == 2
    assert trace["applied_prefill_positions"] == 0 and trace["applied_decode_positions"] == 0
    json.dumps(trace)


def test_rewrite_note_config_validation(tmp_path):
    spec = str(_rewrite_spec(tmp_path, 1))
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                      "rewrite_spec_path": spec, "rewrite_style": "note"})
    ok = InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 0.0,
                                       "rewrite_spec_path": spec, "rewrite_style": "note", "rewrite_note": NOTE,
                                       "rewrite_mode": "gate"})
    assert ok.rewrite_style == "note"
    assert InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                         "rewrite_spec_path": spec, "rewrite_mode": "observe"}).rewrite_mode == "observe"


def _tool_turn(content, call_id="c1"):
    call = ToolCall(id=call_id, name="book_reservation", arguments={"payment_id": "credit_card_1"})
    return [AssistantMessage(role="assistant", tool_calls=[call]),
            ToolMessage(id=call_id, role="tool", content=content, error=content.startswith("Error"))]


def test_follows_tool_error():
    head = [SystemMessage(role="system", content="S"), UserMessage(role="user", content="U")]
    assert follows_tool_error([*head, *_tool_turn("Error: payment declined")])
    assert not follows_tool_error([*head, *_tool_turn('{"status": "ok"}')])
    assert not follows_tool_error([*head, *_tool_turn("Error: payment declined"), UserMessage(role="user", content="ok")])
    assert not follows_tool_error([*head, *_tool_turn("Error: x"), *_tool_turn('{"status": "ok"}', "c2")])
    assert not follows_tool_error(head)
    multi = MultiToolMessage(role="tool", tool_messages=[
        ToolMessage(id="a", role="tool", content='{"ok": 1}'), ToolMessage(id="b", role="tool", content="Error: no seat")])
    assert follows_tool_error([*head, AssistantMessage(role="assistant", content="x"), multi])


def _error_messages(content):
    return [
        SystemMessage(role="system", content="Follow the airline policy. " * 12),
        UserMessage(role="user", content="Please book the flight for me. " * 8),
        *_tool_turn(content),
    ]


@pytest.mark.parametrize("chunk", [0, 16])
def test_after_error_gate_regenerates_only_write_turns_after_a_tool_error(bundle, tmp_path, chunk):
    base = {"kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 0.0, "rewrite_mode": "gate",
            "rewrite_gate": "after_error", "rewrite_style": "note", "rewrite_note": NOTE}
    low = str(_rewrite_spec(tmp_path, 10 ** 9))
    high = str(_rewrite_spec(tmp_path, 0))
    plain = InstrumentedHFBackend(HFBackendConfig(
        model_name_or_path="tiny-qwen3.5", mode=InstrumentationMode.OFF,
        chat_template_kwargs={"enable_thinking": False},
        generation_kwargs={"max_new_tokens": 5, "do_sample": False}, measure=False, prefill_chunk=chunk,
    ), bundle=bundle)
    err = _error_messages("Error: payment declined")
    ok = _error_messages('{"status": "confirmed"}')
    off_err = plain.generate(messages=err, tools=[], task_id="0", turn_index=0).generated_ids
    off_ok = plain.generate(messages=ok, tools=[], task_id="0", turn_index=0).generated_ids
    expected = plain.generate(messages=[*err, UserMessage(role="user", content=NOTE)], tools=[], task_id="0",
                              turn_index=0).generated_ids

    final, trace = _run_rewrite(bundle, {**base, "rewrite_spec_path": high}, chunk, True, err)
    rewrite = trace["rewrite"]
    assert rewrite["gate"] == "after_error" and rewrite["after_error"] and rewrite["fired"]
    assert not rewrite["rank_fired"] and rewrite["regenerated"]
    assert rewrite["first"]["generated_ids"] == off_err and final == expected
    json.dumps(trace)

    final, trace = _run_rewrite(bundle, {**base, "rewrite_spec_path": low}, chunk, True, ok)
    rewrite = trace["rewrite"]
    assert rewrite["rank_fired"] and not rewrite["after_error"] and not rewrite["fired"]
    assert not rewrite["regenerated"] and "first" not in rewrite and final == off_ok

    final, trace = _run_rewrite(bundle, {**base, "rewrite_spec_path": high}, chunk, False, err)
    assert trace["rewrite"]["fired"] and not trace["rewrite"]["regenerated"] and final == off_err


def test_rewrite_rank_gate_records_the_error_flag_without_using_it(bundle, tmp_path):
    out, trace = _run_rewrite(bundle, {
        "kind": "steer", "method": "jlens_rewrite", "layer": 4, "strength": 0.0,
        "rewrite_spec_path": str(_rewrite_spec(tmp_path, 0)), "rewrite_mode": "gate",
        "rewrite_style": "note", "rewrite_note": NOTE,
    }, 16, True, _error_messages("Error: payment declined"))
    rewrite = trace["rewrite"]
    assert rewrite["gate"] == "rank" and rewrite["after_error"]
    assert not rewrite["fired"] and not rewrite["rank_fired"] and not rewrite["regenerated"]


def test_rewrite_gate_config_validation(tmp_path):
    spec = str(_rewrite_spec(tmp_path, 1))
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                      "rewrite_spec_path": spec, "rewrite_gate": "sometimes"})
    with pytest.raises(ValueError):
        InterventionConfig.from_dict({"kind": "steer", "method": "jlens_vocab", "layer": 4,
                                      "trigger_spec_path": str(_spec(tmp_path, 0.0)), "rewrite_gate": "after_error"})
    ok = InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                       "rewrite_spec_path": spec, "rewrite_gate": "after_error"})
    assert ok.rewrite_gate == "after_error"
    assert InterventionConfig.from_dict({"kind": "steer", "method": "jlens_rewrite", "layer": 4,
                                         "rewrite_spec_path": spec}).rewrite_gate == "rank"
