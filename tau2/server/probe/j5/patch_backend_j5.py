"""Backend patch (anchored): method "jlens_j5" (tau2.agent.j5) in tau2/agent/jlens_backend.py.
InterventionConfig.j5_spec_path + validation + from_dict; prefix reuse and an unsteered first pass; _j5_state / _j5_gate;
generate(): gate before the first pass, veto second pass on gated write turns (kept in the telemetry as intervention.j5).
Usage: python patch_backend_j5.py <jlens_backend.py>"""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()


def sub(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:90]!r}")
    text = text.replace(old, new)


sub("    rewrite_decode_tokens: Optional[int] = None\n",
    "    rewrite_decode_tokens: Optional[int] = None\n"
    "    # method \"jlens_j5\" (two-pass, tau2.agent.j5): refusal-mass gate at the decision point; on gated write turns the\n"
    "    # second pass teacher-forces the first pass up to its first \"<tool_call>\" and applies the J-Servo native-margin\n"
    "    # veto there (minimum edit, dose cap, abstain).  The first pass is kept in the telemetry record.\n"
    "    j5_spec_path: Optional[Path] = None\n")

sub('''        if self.method == "jlens_rewrite":
            if self.rewrite_spec_path is None:''', '''        if self.method == "jlens_j5":
            if self.j5_spec_path is None:
                raise ValueError("jlens_j5 needs j5_spec_path")
            if self.kind != "steer" or self.implementation != "reimplementation":
                raise ValueError("jlens_j5 supports kind='steer' only")
            if self.trigger_spec_path is not None or self.rewrite_spec_path is not None:
                raise ValueError("jlens_j5 has its own gate (j5_spec_path)")
            if any(
                value is not None
                for value in (
                    self.concept_token_id,
                    self.vector,
                    self.vector_path,
                    self.sadi_units,
                    self.iti_entries,
                    self.austeer_units,
                )
            ):
                raise ValueError("jlens_j5 derives its direction at each control site")
            return
        if self.j5_spec_path is not None:
            raise ValueError("j5_spec_path applies to jlens_j5 only")
        if self.method == "jlens_rewrite":
            if self.rewrite_spec_path is None:''')

sub('''        if copied.get("rewrite_spec_path") is not None:
            copied["rewrite_spec_path"] = Path(copied["rewrite_spec_path"])
''', '''        if copied.get("rewrite_spec_path") is not None:
            copied["rewrite_spec_path"] = Path(copied["rewrite_spec_path"])
        if copied.get("j5_spec_path") is not None:
            copied["j5_spec_path"] = Path(copied["j5_spec_path"])
''')

sub("        self._rewrite_direction: Any = None\n",
    "        self._rewrite_direction: Any = None\n"
    "        # jlens_j5: spec / readout head / token ids per spec path.\n"
    "        self._j5_states: dict[str, dict[str, Any]] = {}\n")

sub('and intervention.method in {"jlens_vocab", "prompt_reminder", "jlens_rewrite"}',
    'and intervention.method in {"jlens_vocab", "prompt_reminder", "jlens_rewrite", "jlens_j5"}')

sub('''        if intervention.method == "prompt_reminder":
            # The reminder was rendered into the prompt by generate(); no hooks.
            trace["prompt_reminder"] = True
            yield trace
            return
''', '''        if intervention.method == "prompt_reminder":
            # The reminder was rendered into the prompt by generate(); no hooks.
            trace["prompt_reminder"] = True
            yield trace
            return
        if intervention.method == "jlens_j5":
            # First pass unsteered (no hooks); the veto runs in generate() via tau2.agent.j5.
            trace["j5_pass"] = 1
            yield trace
            return
''')

sub("    def _rewrite_has_write(self, parsed_calls: Sequence[ParsedToolCall], state: dict[str, Any]) -> bool:\n",
    '''    def _j5_state(self, intervention: InterventionConfig) -> dict[str, Any]:
        """J5 spec, readout head, opener / EOS token ids (cached)."""
        key = str(intervention.j5_spec_path)
        cached = self._j5_states.get(key)
        if cached is not None:
            return cached
        from jlens_causal.vocab_trigger import ReadoutHead

        from tau2.agent import j5 as j5mod

        if self.bundle.lens is None:
            raise ValueError("jlens_j5 needs jlens_path (the Jacobian lens)")
        raw = Path(intervention.j5_spec_path).read_bytes()
        spec = j5mod.load_spec(intervention.j5_spec_path)
        n_layers = self.bundle.lens_model.n_layers
        layers = [int(layer) for layer in spec["gate_layers"]] + [int(spec["control_layer"])]
        if any(not 0 <= layer < n_layers for layer in layers):
            raise ValueError(f"J5 layers must lie in [0, {n_layers})")
        if int(spec["control_layer"]) not in self.bundle.lens.jacobians:
            raise ValueError(f"the lens has no Jacobian for layer {spec['control_layer']}")
        norm = _final_norm(self.bundle.model)
        head = ReadoutHead(
            norm_weight=norm.weight.detach().float(),
            eps=float(getattr(norm, "eps", getattr(norm, "variance_epsilon", 1e-6))),
            unembed=self.bundle.model.get_output_embeddings().weight.detach(),
        )
        tokenizer = self.bundle.tokenizer
        opener = tokenizer.convert_tokens_to_ids("<tool_call>")
        eos = {
            int(token)
            for token in tokenizer.convert_tokens_to_ids(["<|im_end|>", "<|endoftext|>"])
            if token is not None
        }
        if tokenizer.eos_token_id is not None:
            eos.add(int(tokenizer.eos_token_id))
        cached = {
            "spec": spec,
            "spec_sha": hashlib.sha256(raw).hexdigest()[:16],
            "head": head,
            "opener": int(opener),
            "eos": eos,
        }
        self._j5_states[key] = cached
        return cached

    def _j5_gate(
        self,
        intervention: InterventionConfig,
        prompt_ids: Sequence[int],
        prefix: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Refusal-mass gate of the decision point (one forward of the decision token on a copy
        of the prefix cache, stopped after the deepest gate layer)."""
        import copy

        import torch

        from tau2.agent import j5 as j5mod

        state = self._j5_state(intervention)
        layers = sorted(int(layer) for layer in state["spec"]["gate_layers"])
        blocks = self.bundle.lens_model.layers
        captured: dict[int, Any] = {}

        def hook_for(layer: int) -> Any:
            def hook(module: Any, args: Any, output: Any) -> None:  # noqa: ARG001
                hidden = output[0] if isinstance(output, tuple) else output
                captured[layer] = hidden[0, -1].detach()
                if layer == layers[-1]:
                    raise _StopForward

            return hook

        started = time.perf_counter()
        device = self.bundle.model.device
        handles = [blocks[layer].register_forward_hook(hook_for(layer)) for layer in layers]
        try:
            with torch.no_grad(), self._sdpa_kernel():
                if prefix is not None:
                    self.bundle.model(
                        input_ids=torch.tensor([[int(prompt_ids[-1])]], device=device),
                        past_key_values=copy.deepcopy(prefix["cache"]),
                        use_cache=True,
                    )
                else:
                    self.bundle.model(
                        input_ids=torch.tensor([list(prompt_ids)], device=device),
                        use_cache=False,
                    )
        except _StopForward:
            pass
        finally:
            for handle in handles:
                handle.remove()
        with torch.no_grad():
            out = j5mod.gate_score(captured, self.bundle.lens, state["head"], state["spec"])
        out["spec_sha"] = state["spec_sha"]
        out["gate_seconds"] = round(time.perf_counter() - started, 3)
        return out

    def _rewrite_has_write(self, parsed_calls: Sequence[ParsedToolCall], state: dict[str, Any]) -> bool:
''')

sub('''            if intervention.rewrite_gate == "after_error":
                rewrite["fired"] = rewrite["after_error"]
''', '''            if intervention.rewrite_gate == "after_error":
                rewrite["fired"] = rewrite["after_error"]
        j5: Optional[dict[str, Any]] = None
        if (
            self.config.controller is None
            and intervention is not None
            and intervention.method == "jlens_j5"
        ):
            j5 = self._j5_gate(intervention, prompt_ids, prefix)
''')

sub('''            intervention_trace["rewrite"] = rewrite
''', '''            intervention_trace["rewrite"] = rewrite
        if j5 is not None:
            from tau2.agent import j5 as j5mod

            state = self._j5_state(intervention)
            j5["has_write"] = any(j5mod.is_write(call.name) for call in parsed_calls)
            j5["first_tool_calls"] = [call.name for call in parsed_calls]
            j5["regenerated"] = False
            if j5["has_write"] and j5["fired"]:
                second = j5mod.veto_rewrite(
                    model=self.bundle.model,
                    block=self.bundle.lens_model.layers[int(state["spec"]["control_layer"])],
                    lens=self.bundle.lens,
                    head=state["head"],
                    spec=state["spec"],
                    prompt_ids=prompt_ids,
                    first_completion=completion,
                    opener_id=state["opener"],
                    eos_ids=state["eos"],
                    max_new_tokens=int(generation_kwargs.get("max_new_tokens", 256)),
                    chunk=chunk if chunk > 0 else 4096,
                    context=self._sdpa_kernel,
                )
                if second is None:
                    j5["reason"] = "no_tool_call_opener"
                else:
                    j5["rounds"] = second["rounds"]
                    j5["abstained"] = second["abstained"]
                    j5["edited"] = second["edited"]
                    j5["teacher_forced"] = second["teacher_forced"]
                    if second["completion"] is not None:
                        j5["first"] = {
                            "generated_ids": completion,
                            "generated_text": raw_text,
                            "tool_calls": [
                                {"name": call.name, "arguments": call.arguments}
                                for call in parsed_calls
                            ],
                            "seconds": round(duration, 3),
                        }
                        j5["regenerated"] = True
                        duration = time.perf_counter() - start
                        completion, raw_text, message, parsed_calls = parse_turn(
                            torch.tensor([[*prompt_ids, *second["completion"]]]), duration
                        )
                        j5["second_tool_calls"] = [call.name for call in parsed_calls]
                        j5["second_has_write"] = any(j5mod.is_write(call.name) for call in parsed_calls)
                        intervention_trace["j5_pass"] = 2
            intervention_trace["j5"] = j5
''')

path.write_text(text)
print("patched", path)
