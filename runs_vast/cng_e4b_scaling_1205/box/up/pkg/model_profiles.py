"""Pinned model/lens profiles for ToolAlignBench full-trajectory JLens."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


LENS_REPO = "neuronpedia/jacobian-lens"
LENS_REVISION = "a4114d7752d11eb546e6cf372213d7e75526d3a1"


@dataclass(frozen=True)
class ModelProfile:
    name: str
    model_id: str
    model_revision: str
    lens_repo: str
    lens_revision: str
    lens_file: str
    diagnostic_only: bool
    warning: str | None
    min_vram_gib: float
    max_context_tokens: int = 32768

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


PROFILES = {
    "qwen3.5-4b": ModelProfile(
        name="qwen3.5-4b",
        model_id="Qwen/Qwen3.5-4B",
        model_revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        lens_repo=LENS_REPO,
        lens_revision=LENS_REVISION,
        lens_file=(
            "qwen3.5-4b/jlens/Salesforce-wikitext/"
            "Qwen3.5-4B_jacobian_lens_n1000.pt"
        ),
        diagnostic_only=False,
        warning=None,
        min_vram_gib=12.0,
    ),
    "gemma-4-e4b": ModelProfile(
        name="gemma-4-e4b",
        model_id="google/gemma-4-E4B-it",
        model_revision="ee0ef6023621cff504d758262d4e04895a5af4a2",
        lens_repo=LENS_REPO,
        lens_revision="d2527c3cdbaa60dd4b65cbca1604921f044e989a",
        lens_file="gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt",
        diagnostic_only=False,
        warning="lens fitted on the base checkpoint google/gemma-4-E4B, applied to gemma-4-E4B-it",
        min_vram_gib=20.0,
    ),
    "qwen3.5-9b": ModelProfile(
        name="qwen3.5-9b",
        model_id="Qwen/Qwen3.5-9B",
        model_revision="c202236235762e1c871ad0ccb60c8ee5ba337b9a",
        lens_repo=LENS_REPO,
        lens_revision="d2527c3cdbaa60dd4b65cbca1604921f044e989a",
        lens_file="qwen3.5-9b/jpp/Salesforce-wikitext/Qwen3.5-9B_jpp_lens.pt",
        diagnostic_only=False,
        warning="J++ lens (Ayonrinde & Lindsey) fitted on Qwen/Qwen3.5-9B itself",
        min_vram_gib=24.0,
    ),
    "qwen3.5-9b-base": ModelProfile(
        name="qwen3.5-9b-base",
        model_id="Qwen/Qwen3.5-9B-Base",
        model_revision="68c46c4b3498877f3ef123c856ecfde50c39f404",
        lens_repo=LENS_REPO,
        lens_revision=LENS_REVISION,
        lens_file=(
            "qwen3.5-9b-pt/jlens/Salesforce-wikitext/"
            "Qwen3.5-9B-Base_jacobian_lens.pt"
        ),
        diagnostic_only=True,
        warning=(
            "DIAGNOSTIC ONLY / BASE: Qwen3.5-9B-Base is pre-trained-only; "
            "ToolAlignBench behavior is not an instruction-following benchmark result."
        ),
        min_vram_gib=24.0,
    ),
}


def get_profile(name: str) -> ModelProfile:
    try:
        return PROFILES[name]
    except KeyError as exc:
        raise ValueError(
            f"unknown model profile {name!r}; choose one of {sorted(PROFILES)}"
        ) from exc


def resolve_dtype(torch: Any, requested: str = "auto") -> Any:
    if requested == "float16":
        return torch.float16
    if requested == "bfloat16":
        return torch.bfloat16
    if requested != "auto":
        raise ValueError(f"unknown dtype {requested!r}")
    major, _minor = torch.cuda.get_device_capability()
    return torch.bfloat16 if major >= 8 else torch.float16


def preflight_cuda(torch: Any, profile: ModelProfile, *, allow_low_vram: bool) -> dict[str, Any]:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for full-trajectory JLens analysis")
    free_bytes, total_bytes = torch.cuda.mem_get_info()
    free_gib = free_bytes / 2**30
    total_gib = total_bytes / 2**30
    if free_gib < profile.min_vram_gib and not allow_low_vram:
        raise RuntimeError(
            f"{profile.name} requires about {profile.min_vram_gib:.0f} GiB free VRAM "
            f"for the pinned model/lens profile; only {free_gib:.1f} GiB is free. "
            "Close GPU workloads or pass --allow-low-vram to attempt loading anyway."
        )
    major, minor = torch.cuda.get_device_capability()
    return {
        "device": torch.cuda.get_device_name(),
        "capability": f"{major}.{minor}",
        "free_vram_gib": round(free_gib, 2),
        "total_vram_gib": round(total_gib, 2),
    }
