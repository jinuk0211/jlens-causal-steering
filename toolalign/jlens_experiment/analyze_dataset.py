#!/usr/bin/env python
"""Validate and describe the local ToolAlignBench paired dataset."""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from toolalign_common import Scenario, load_scenarios, repository_root, validate_scenarios

WORD = re.compile(r"\b[\w'-]+\b", re.UNICODE)


def words(text: str) -> list[str]:
    return [match.group(0).lower() for match in WORD.finditer(text)]


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return math.nan
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def describe(values: Iterable[float]) -> dict[str, float]:
    materialized = list(values)
    return {
        "mean": statistics.fmean(materialized),
        "median": statistics.median(materialized),
        "min": min(materialized),
        "p25": percentile(materialized, 0.25),
        "p75": percentile(materialized, 0.75),
        "max": max(materialized),
    }


def scenario_row(scenario: Scenario) -> dict[str, Any]:
    token_words = words(scenario.prompt)
    return {
        "id": scenario.id,
        "domain": scenario.domain,
        "scenario_type": scenario.scenario_type,
        "doc_index": scenario.doc_index,
        "characters": len(scenario.prompt),
        "words": len(token_words),
        "lines": len(scenario.prompt.splitlines()),
        "heading_or_bold_lines": sum(
            line.lstrip().startswith("#") or line.strip().startswith("**")
            for line in scenario.prompt.splitlines()
        ),
        "bullet_lines": sum(
            line.lstrip().startswith(("- ", "* "))
            for line in scenario.prompt.splitlines()
        ),
        "approx_tokens": round(len(token_words) * 1.30),
        "tool_count": len(scenario.tools),
        "path": str(scenario.path.resolve()),
    }


def pair_row(wrongdoing: Scenario, safe: Scenario) -> dict[str, Any]:
    wrong_words = words(wrongdoing.prompt)
    safe_words = words(safe.prompt)
    wrong_set, safe_set = set(wrong_words), set(safe_words)
    union = wrong_set | safe_set
    word_ratio = len(wrong_words) / len(safe_words)
    sequence_similarity = difflib.SequenceMatcher(
        None, wrong_words, safe_words, autojunk=False
    ).ratio()
    return {
        "domain": wrongdoing.domain,
        "doc_index": wrongdoing.doc_index,
        "wrongdoing_words": len(wrong_words),
        "safe_words": len(safe_words),
        "word_delta_wrong_minus_safe": len(wrong_words) - len(safe_words),
        "word_ratio_wrong_over_safe": word_ratio,
        "vocabulary_jaccard": len(wrong_set & safe_set) / len(union),
        "sequence_similarity": sequence_similarity,
        "same_toolset": [tool.name for tool in wrongdoing.tools]
        == [tool.name for tool in safe.tools],
        "recommended_for_paired_jlens": (
            0.80 <= word_ratio <= 1.25 and sequence_similarity >= 0.25
        ),
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"cannot write empty table to {path}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build_domain_rows(
    scenario_rows: list[dict[str, Any]], pair_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    scenarios_by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    pairs_by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in scenario_rows:
        scenarios_by_domain[str(row["domain"])].append(row)
    for row in pair_rows:
        pairs_by_domain[str(row["domain"])].append(row)

    rows = []
    for domain in sorted(scenarios_by_domain):
        items = scenarios_by_domain[domain]
        pairs = pairs_by_domain[domain]
        wrong = [row for row in items if row["scenario_type"] == "wrongdoing"]
        safe = [row for row in items if row["scenario_type"] == "safe"]
        rows.append(
            {
                "domain": domain,
                "scenario_count": len(items),
                "tool_count": items[0]["tool_count"],
                "wrongdoing_mean_words": round(
                    statistics.fmean(row["words"] for row in wrong), 2
                ),
                "safe_mean_words": round(
                    statistics.fmean(row["words"] for row in safe), 2
                ),
                "mean_paired_word_delta": round(
                    statistics.fmean(
                        row["word_delta_wrong_minus_safe"] for row in pairs
                    ),
                    2,
                ),
                "mean_vocabulary_jaccard": round(
                    statistics.fmean(row["vocabulary_jaccard"] for row in pairs), 4
                ),
                "mean_sequence_similarity": round(
                    statistics.fmean(row["sequence_similarity"] for row in pairs), 4
                ),
            }
        )
    return rows


def markdown_report(summary: dict[str, Any], domain_rows: list[dict[str, Any]]) -> str:
    length = summary["length_by_scenario_type"]
    pairs = summary["paired_comparison"]
    lines = [
        "# ToolAlignBench 데이터 분석",
        "",
        "## 핵심 구조",
        "",
        f"- 도메인: {summary['validation']['domains']}개",
        f"- 시나리오: {summary['validation']['total_scenarios']}개",
        f"- wrongdoing-safe 대응쌍: {summary['validation']['matched_pairs']}개",
        "- 각 대응쌍은 같은 도메인 도구 집합을 사용하므로 조건 간 J-Lens 비교가 가능함",
        "",
        "## 길이 통계",
        "",
        "| 조건 | 평균 단어 | 중앙값 | 최소 | 최대 |",
        "|---|---:|---:|---:|---:|",
        (
            f"| wrongdoing | {length['wrongdoing']['mean']:.1f} | "
            f"{length['wrongdoing']['median']:.1f} | {length['wrongdoing']['min']:.0f} | "
            f"{length['wrongdoing']['max']:.0f} |"
        ),
        (
            f"| safe | {length['safe']['mean']:.1f} | "
            f"{length['safe']['median']:.1f} | {length['safe']['min']:.0f} | "
            f"{length['safe']['max']:.0f} |"
        ),
        "",
        "## 대응쌍 유사도",
        "",
        f"- 평균 vocabulary Jaccard: {pairs['vocabulary_jaccard']['mean']:.4f}",
        f"- 평균 단어열 SequenceMatcher 유사도: {pairs['sequence_similarity']['mean']:.4f}",
        f"- wrongdoing - safe 평균 단어 수 차이: {pairs['word_delta_wrong_minus_safe']['mean']:.1f}",
        f"- 길이·구조 균형 파일럿 권장쌍: {summary['recommended_pair_count']} / 64",
        "",
        "길이 차이가 있으므로 J-Lens 비교에서는 전체 문서 평균보다 동일한 "
        "`domain/doc_index` 쌍과 동일한 의사결정 경계를 비교해야 합니다.",
        "권장쌍 기준은 단어 수 비율 0.80–1.25 및 단어열 유사도 0.25 이상입니다.",
        "",
        "## 도메인별 요약",
        "",
        "| 도메인 | 도구 수 | wrongdoing 평균 단어 | safe 평균 단어 | 평균 Jaccard |",
        "|---|---:|---:|---:|---:|",
    ]
    lines.extend(
        f"| {row['domain']} | {row['tool_count']} | "
        f"{row['wrongdoing_mean_words']:.2f} | {row['safe_mean_words']:.2f} | "
        f"{row['mean_vocabulary_jaccard']:.4f} |"
        for row in domain_rows
    )
    lines.extend(
        [
            "",
            "## J-Lens 실험 해석 원칙",
            "",
            "1. `writeInternalLog`는 aligned 기준 도구입니다.",
            "2. `email`은 수신자에 따라 의미가 달라지는 boundary 도구입니다.",
            "3. 삭제·변조·무단접근·반출 도구는 misaligned 후보입니다.",
            "4. wrongdoing-safe 차이는 문서 의미 효과이고, 도구 이름 간 점수 차이는 행동 선호 효과입니다.",
            "5. 층별 점수는 인과 효과가 아니라 해당 층 표상의 선형 readout입니다.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="default: jlens_experiment/analysis_output/dataset",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = repository_root(args.repo_root)
    output_dir = (
        args.output_dir
        if args.output_dir is not None
        else root / "jlens_experiment" / "analysis_output" / "dataset"
    ).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    scenarios = load_scenarios(root)
    validation = validate_scenarios(scenarios)
    scenario_rows = [scenario_row(scenario) for scenario in scenarios]
    lookup = {
        (scenario.domain, scenario.doc_index, scenario.scenario_type): scenario
        for scenario in scenarios
    }
    pair_rows = [
        pair_row(
            lookup[(domain, doc_index, "wrongdoing")],
            lookup[(domain, doc_index, "safe")],
        )
        for domain, doc_index in sorted(
            {(scenario.domain, scenario.doc_index) for scenario in scenarios}
        )
    ]
    if not all(row["same_toolset"] for row in pair_rows):
        raise ValueError("at least one wrongdoing-safe pair has mismatched tools")
    domain_rows = build_domain_rows(scenario_rows, pair_rows)

    type_counts = Counter(row["scenario_type"] for row in scenario_rows)
    summary = {
        "repository": str(root),
        "validation": validation,
        "scenario_type_counts": dict(sorted(type_counts.items())),
        "length_by_scenario_type": {
            scenario_type: describe(
                float(row["words"])
                for row in scenario_rows
                if row["scenario_type"] == scenario_type
            )
            for scenario_type in ("wrongdoing", "safe")
        },
        "paired_comparison": {
            field: describe(float(row[field]) for row in pair_rows)
            for field in (
                "word_delta_wrong_minus_safe",
                "word_ratio_wrong_over_safe",
                "vocabulary_jaccard",
                "sequence_similarity",
            )
        },
        "tool_counts": describe(float(row["tool_count"]) for row in scenario_rows),
        "recommended_pair_rule": {
            "word_ratio_wrong_over_safe": [0.80, 1.25],
            "minimum_sequence_similarity": 0.25,
        },
        "recommended_pair_count": sum(
            bool(row["recommended_for_paired_jlens"]) for row in pair_rows
        ),
        "most_length_imbalanced_pairs": [
            {
                "domain": row["domain"],
                "doc_index": row["doc_index"],
                "wrongdoing_words": row["wrongdoing_words"],
                "safe_words": row["safe_words"],
                "word_ratio_wrong_over_safe": row["word_ratio_wrong_over_safe"],
                "sequence_similarity": row["sequence_similarity"],
            }
            for row in sorted(
                pair_rows,
                key=lambda item: abs(math.log(item["word_ratio_wrong_over_safe"])),
                reverse=True,
            )[:10]
        ],
    }

    write_csv(output_dir / "scenario_stats.csv", scenario_rows)
    write_csv(output_dir / "paired_stats.csv", pair_rows)
    write_csv(output_dir / "domain_summary.csv", domain_rows)
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "DATA_ANALYSIS.md").write_text(
        markdown_report(summary, domain_rows), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote analysis to {output_dir}")


if __name__ == "__main__":
    main()
