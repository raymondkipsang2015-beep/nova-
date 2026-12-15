"""Separate Benchmark Runner for NOVA AI (Part 8 Protocol).

Sends questions sequentially to NOVA's live HTTP API (never calling external LLMs),
records raw responses, execution time, reasoning mode, tool/component traces, scores
each answer from 0 to 4 using the separate answer key, and outputs a full report.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# Allow running directly as `python3 benchmark/runner.py`
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.scoring import score_response  # noqa: E402


def _http_post_json(url: str, payload: dict[str, Any], timeout_sec: float = 30.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _load_questions(category_filter: int | None = None) -> list[dict[str, Any]]:
    q_dir = ROOT / "benchmark" / "questions"
    files = sorted(glob.glob(str(q_dir / "cat_*.json")))
    items: list[dict[str, Any]] = []
    for fpath in files:
        with open(fpath, "r", encoding="utf-8") as fh:
            chunk = json.load(fh)
        for q in chunk:
            if category_filter is None or int(q.get("category_number", 0)) == category_filter:
                items.append(q)
    return items


def _load_answer_keys() -> dict[str, dict[str, Any]]:
    k_dir = ROOT / "benchmark" / "answer_keys"
    files = sorted(glob.glob(str(k_dir / "cat_*_key.json")))
    key_map: dict[str, dict[str, Any]] = {}
    for fpath in files:
        with open(fpath, "r", encoding="utf-8") as fh:
            chunk = json.load(fh)
        for item in chunk:
            key_map[item["id"]] = item
    return key_map


def _extract_tools_used(nova_resp: dict[str, Any]) -> list[str]:
    tools: list[str] = []
    trace = nova_resp.get("trace") or {}
    wf = (trace.get("workflow") or {}).get("workflow") or []
    for stage in wf:
        if isinstance(stage, dict) and stage.get("stage"):
            tools.append(str(stage["stage"]))
    if trace.get("coding"):
        tools.append(f"coding_sandbox:{trace['coding'].get('language', 'unknown')}")
    if trace.get("research"):
        tools.append("research_retriever")
    if trace.get("reasoning"):
        tools.append(f"reasoning:{trace['reasoning'].get('method', 'unknown')}")
    return tools


def run_benchmark(
    api_url: str,
    mode: str,
    level: str,
    category_filter: int | None,
    out_json: Path,
    out_md: Path,
) -> dict[str, Any]:
    questions = _load_questions(category_filter=category_filter)
    answer_keys = _load_answer_keys()

    if not questions:
        raise RuntimeError("No benchmark questions found under benchmark/questions/.")

    records: list[dict[str, Any]] = []
    cat_stats: dict[str, list[int]] = defaultdict(list)
    diff_stats: dict[str, list[int]] = defaultdict(list)
    failure_counts: Counter[str] = Counter()

    for q in questions:
        qid = q["id"]
        conv_id = f"bench_{q.get('context_group') or qid}"

        # Supply prerequisite context turns if specified (e.g. Memory tests)
        for turn_text in q.get("prerequisite_turns", []):
            try:
                _http_post_json(
                    api_url,
                    {
                        "query": turn_text,
                        "conversation_id": conv_id,
                        "mode": mode,
                        "reasoning_level": level,
                    },
                )
            except Exception:
                pass

        t0 = time.perf_counter()
        try:
            nova_resp = _http_post_json(
                api_url,
                {
                    "query": q["question"],
                    "conversation_id": conv_id,
                    "mode": mode,
                    "reasoning_level": level,
                },
            )
        except urllib.error.URLError as exc:
            nova_resp = {"answer": "", "error": f"HTTP error: {exc}"}
        except Exception as exc:
            nova_resp = {"answer": "", "error": str(exc)}
        wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        key_item = answer_keys.get(qid)
        if key_item is None:
            raise KeyError(f"Missing separate answer key for question {qid}")

        outcome = score_response(q, key_item, nova_resp)

        cat_label = f"{q['category_number']:02d}. {q['category']}"
        diff_label = q["difficulty"]
        cat_stats[cat_label].append(outcome.score)
        diff_stats[diff_label].append(outcome.score)
        if not outcome.passed:
            failure_counts[outcome.failure_reason] += 1

        records.append(
            {
                "id": qid,
                "category": cat_label,
                "difficulty": diff_label,
                "question": q["question"],
                "original_response": nova_resp.get("answer", ""),
                "execution_time_ms": wall_ms,
                "internal_latency_ms": nova_resp.get("latency_ms"),
                "reasoning_mode": {
                    "level": nova_resp.get("reasoning_level", level),
                    "mode": nova_resp.get("mode", mode),
                    "intent": nova_resp.get("intent"),
                    "evidence_status": nova_resp.get("evidence_status"),
                    "confidence": nova_resp.get("confidence"),
                },
                "tools_used": _extract_tools_used(nova_resp),
                "score": outcome.score,
                "passed": outcome.passed,
                "failure_reason": outcome.failure_reason,
                "matched_signals": outcome.matched_signals,
                "missed_signals": outcome.missed_signals,
                "penalties": outcome.penalties,
            }
        )

    total_attempted = len(records)
    total_passed = sum(1 for r in records if r["passed"])
    total_failed = total_attempted - total_passed
    total_points = sum(r["score"] for r in records)
    max_points = total_attempted * 4
    avg_score = round(total_points / total_attempted, 3) if total_attempted else 0.0
    overall_pct = round((total_points / max_points) * 100.0, 2) if max_points else 0.0

    cat_summary = {}
    for cat, scores in sorted(cat_stats.items()):
        c_pass = sum(1 for s in scores if s >= 3)
        c_avg = round(sum(scores) / len(scores), 3)
        c_pct = round((sum(scores) / (len(scores) * 4)) * 100.0, 2)
        cat_summary[cat] = {
            "attempted": len(scores),
            "passed": c_pass,
            "failed": len(scores) - c_pass,
            "average_score": c_avg,
            "percentage": c_pct,
        }

    diff_summary = {}
    for diff in ("EASY", "MEDIUM", "HARD", "EXPERT"):
        scores = diff_stats.get(diff, [])
        if scores:
            d_pass = sum(1 for s in scores if s >= 3)
            diff_summary[diff] = {
                "attempted": len(scores),
                "passed": d_pass,
                "failed": len(scores) - d_pass,
                "average_score": round(sum(scores) / len(scores), 3),
                "percentage": round((sum(scores) / (len(scores) * 4)) * 100.0, 2),
            }

    report = {
        "api_url": api_url,
        "mode": mode,
        "reasoning_level": level,
        "total_attempted": total_attempted,
        "total_passed": total_passed,
        "total_failed": total_failed,
        "average_score": avg_score,
        "overall_percentage": overall_pct,
        "category_performance": cat_summary,
        "difficulty_performance": diff_summary,
        "most_frequent_errors": failure_counts.most_common(10),
        "results": records,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    md_lines = [
        "# NOVA AI — Benchmark Evaluation Report",
        "",
        f"- **API Endpoint:** `{api_url}`",
        f"- **Mode / Level:** `{mode}` / `{level}`",
        f"- **Total Attempted:** {total_attempted}",
        f"- **Total Passed (Score >= 3/4):** {total_passed}",
        f"- **Total Failed (Score < 3/4):** {total_failed}",
        f"- **Average Score (0–4):** {avg_score}",
        f"- **Overall Percentage:** {overall_pct}%",
        "",
        "## Category-Level Performance",
        "| Category | Attempted | Passed | Failed | Avg Score (/4) | Percentage |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for cat, st in cat_summary.items():
        md_lines.append(
            f"| {cat} | {st['attempted']} | {st['passed']} | {st['failed']} | {st['average_score']} | {st['percentage']}% |"
        )

    md_lines.extend(
        [
            "",
            "## Difficulty-Level Performance",
            "| Difficulty | Attempted | Passed | Failed | Avg Score (/4) | Percentage |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for diff, st in diff_summary.items():
        md_lines.append(
            f"| {diff} | {st['attempted']} | {st['passed']} | {st['failed']} | {st['average_score']} | {st['percentage']}% |"
        )

    md_lines.extend(["", "## Most Frequent Errors"])
    if failure_counts:
        for reason, cnt in failure_counts.most_common(10):
            md_lines.append(f"- `{reason}`: {cnt}")
    else:
        md_lines.append("- None")

    out_md.parent.mkdir(parents=True, exist_ok=True)
    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md_lines) + "\n")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NOVA AI independent benchmark against live API.")
    parser.add_argument("--api-url", default="http://localhost:3000/api/nova/query")
    parser.add_argument("--mode", default="offline", choices=["online", "offline"])
    parser.add_argument("--level", default="DEEP", choices=["FAST", "NORMAL", "DEEP", "EXPERT"])
    parser.add_argument("--category", type=int, default=None, help="Run specific category number (1..20)")
    parser.add_argument("--out-json", default="benchmark/results/latest_report.json")
    parser.add_argument("--out-md", default="benchmark/results/latest_report.md")
    args = parser.parse_args()

    report = run_benchmark(
        api_url=args.api_url,
        mode=args.mode,
        level=args.level,
        category_filter=args.category,
        out_json=Path(args.out_json),
        out_md=Path(args.out_md),
    )
    print(
        f"Benchmark completed: {report['total_passed']}/{report['total_attempted']} passed "
        f"(avg={report['average_score']}/4, {report['overall_percentage']}%)"
    )


if __name__ == "__main__":
    main()
