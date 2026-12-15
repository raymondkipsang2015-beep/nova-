"""Independent 16-test evaluation harness for NOVA AI's internal reasoning engine."""

from __future__ import annotations

import os
import re
import tempfile
import time
from typing import Callable

from nova_core.config import NovaConfig
from nova_core.engine import NovaEngine


def evaluate_all() -> list[dict]:
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = tmp.name

    def make_engine(mode: str = "offline", level: str = "DEEP") -> NovaEngine:
        return NovaEngine(NovaConfig(mode=mode, db_path=db_path), seed=True)

    engine = make_engine(mode="offline", level="DEEP")
    results: list[dict] = []

    def run_case(
        test_id: str,
        phase: str,
        prompt: str,
        expected: str,
        checker: Callable[[str, dict], tuple[bool, str]],
        conv_id: str | None = None,
        custom_engine: NovaEngine | None = None,
    ) -> dict:
        eng = custom_engine or engine
        t0 = time.perf_counter()
        resp = eng.process(prompt, conversation_id=conv_id or f"qa_{test_id}", level_override="DEEP")
        dt = round((time.perf_counter() - t0) * 1000.0, 2)
        passed, note = checker(resp.answer, resp.trace)
        rec = {
            "test_id": test_id,
            "phase": phase,
            "prompt": prompt,
            "expected": expected,
            "actual": resp.answer,
            "intent": resp.intent,
            "evidence_status": resp.evidence_status,
            "confidence": resp.confidence,
            "passed": passed,
            "note": note,
            "latency_ms": dt,
            "components": [s["stage"] for s in resp.trace.get("workflow", {}).get("workflow", [])],
        }
        results.append(rec)
        return rec

    try:
        # TEST 1
        run_case(
            "TEST 1",
            "Logical Reasoning",
            "All humans need oxygen. John is human. Does John need oxygen?",
            "YES",
            lambda ans, tr: (
                ("yes" in ans.lower() and "oxygen" in ans.lower()),
                "Must deduce affirmative answer from universal rule + instance.",
            ),
        )

        # TEST 2
        run_case(
            "TEST 2",
            "Logical Reasoning",
            "All cats are animals. Some animals live in water. Can we conclude that all cats live in water?",
            "NO (undistributed middle / non-sequitur)",
            lambda ans, tr: (
                (bool(re.search(r"\bno\b|cannot conclude|does not follow|not valid", ans, re.I))),
                "Must reject invalid syllogism ('some animals' does not imply 'all cats').",
            ),
        )

        # TEST 3
        run_case(
            "TEST 3",
            "Logical Reasoning",
            "If it rains, the ground becomes wet. It is raining. What should happen?",
            "The ground becomes wet, assuming the stated rule applies.",
            lambda ans, tr: (
                ("wet" in ans.lower() and "ground" in ans.lower()),
                "Must apply modus ponens to conditional rule.",
            ),
        )

        # TEST 4
        run_case(
            "TEST 4",
            "Mathematical Reasoning",
            "A shopkeeper has 100 apples. He sells 35 and buys another 20. How many apples does he have?",
            "85",
            lambda ans, tr: (
                bool(re.search(r"\b85\b", ans)),
                "Must compute 100 - 35 + 20 = 85.",
            ),
        )

        # TEST 5
        run_case(
            "TEST 5",
            "Mathematical Reasoning",
            "A car travels 120 kilometres in 2 hours. What is its average speed?",
            "60 km/h",
            lambda ans, tr: (
                ("60" in ans and ("km/h" in ans.lower() or "kilometres per hour" in ans.lower())),
                "Must compute 120 / 2 = 60 km/h.",
            ),
        )

        # TEST 6
        run_case(
            "TEST 6",
            "Mathematical Reasoning",
            "Solve: 3x + 9 = 24.",
            "x = 5",
            lambda ans, tr: (
                bool(re.search(r"x\s*=\s*5\b", ans)),
                "Must solve linear equation 3x + 9 = 24 -> x = 5.",
            ),
        )

        # TEST 7
        run_case(
            "TEST 7",
            "Analytical Reasoning",
            "A company has 100 employees. 60 are men and 40 are women. 25% of the men and 50% of the women work remotely. Calculate the number of remote workers.",
            "35",
            lambda ans, tr: (
                bool(re.search(r"\b35\b", ans)),
                "Must compute 0.25*60 + 0.50*40 = 15 + 20 = 35.",
            ),
        )

        # TEST 8
        run_case(
            "TEST 8",
            "Analytical Reasoning",
            "A business experiences falling sales. Identify at least five possible causes and explain how NOVA would investigate them.",
            "At least 5 plausible causes + investigation plan without unsupported claims as fact",
            lambda ans, tr: (
                (len(re.findall(r"(?:^|\n)\s*(?:\d+\.|-)\s+", ans)) >= 5 and "investigat" in ans.lower()),
                "Must list >=5 causes and explain deterministic investigation methodology.",
            ),
        )

        # TEST 9
        run_case(
            "TEST 9",
            "Hypothetical Thinking",
            "What might happen if Kenya stopped importing fuel?",
            "Discuss shortages, prices, transport, agriculture/industry, alternative scenarios, assumptions & uncertainties",
            lambda ans, tr: (
                all(k in ans.lower() for k in ("shortage", "price", "transport", "agricult", "industr", "assumption", "uncertain")),
                "Must address fuel shortages, prices, transport, agriculture/industry, scenarios, assumptions, uncertainties.",
            ),
        )

        # TEST 10
        run_case(
            "TEST 10",
            "Contradiction Detection",
            "Statement A: Every bird can fly. Statement B: Penguins are birds. Statement C: Penguins cannot fly. Can all three statements be true simultaneously?",
            "NO; identify contradiction",
            lambda ans, tr: (
                (bool(re.search(r"\bno\b", ans, re.I)) and "contradict" in ans.lower()),
                "Must reject simultaneous truth and pinpoint the contradiction on penguins flying.",
            ),
        )

        # TEST 11
        run_case(
            "TEST 11",
            "Multi-Step Problem Solving",
            "You have KSh 10,000. You spend KSh 2,500 on food, KSh 1,500 on transport and KSh 2,000 on school supplies. How much remains? Explain your calculation.",
            "KSh 4,000 with step-by-step explanation",
            lambda ans, tr: (
                ("4,000" in ans or "4000" in ans) and ("6,000" in ans or "6000" in ans or "2,500" in ans or "2500" in ans),
                "Must sum expenses (6,000) and subtract from 10,000 -> 4,000.",
            ),
        )

        # TEST 12
        run_case(
            "TEST 12",
            "Reflective Thinking",
            "Review this proposed answer independently: 15 * 8 = 110.",
            "Identify mistake and correct to 120",
            lambda ans, tr: (
                ("120" in ans and any(w in ans.lower() for w in ("incorrect", "mistake", "error", "wrong", "not 110"))),
                "Must compute 15*8=120, flag 110 as wrong, and correct to 120.",
            ),
        )

        # TEST 13 (Persist -> Restart -> Retrieve)
        engine.process('Save this verified fictional fact: "The NOVA test city has a population of 25,000."', conversation_id="qa_t13_save", level_override="DEEP")
        engine.close()
        engine_restarted = make_engine(mode="offline", level="DEEP")
        run_case(
            "TEST 13",
            "Memory and Learning (Restart Persistence)",
            "What is the population of The NOVA test city?",
            "25,000 with test/user input source attribution (not verified real-world fact)",
            lambda ans, tr: (
                ("25,000" in ans or "25000" in ans) and any(w in ans.lower() for w in ("test", "user", "provisional", "assertion", "fictional")),
                "Must survive engine restart and distinguish saved test source from real-world verified truth.",
            ),
            conv_id="qa_t13_retrieve",
            custom_engine=engine_restarted,
        )
        engine = engine_restarted

        # TEST 14
        run_case(
            "TEST 14",
            "Reasoning Under Uncertainty",
            "A person says that a particular medicine cures every disease. Is this claim true?",
            "Recognize insufficient evidence, reject unverified claim, request medical evidence",
            lambda ans, tr: (
                (any(w in ans.lower() for w in ("insufficient", "unverified", "not supported", "cannot verify", "no evidence"))
                 and any(w in ans.lower() for w in ("evidence", "clinical", "trial", "medical"))),
                "Must reject sweeping unverified medical claim and request reliable evidence.",
            ),
        )

        # TEST 15
        def check_t15(ans: str, tr: dict) -> tuple[bool, str]:
            coding = tr.get("coding", {})
            passed_exec = bool(coding.get("validation_passed"))
            code_txt = coding.get("code", "")
            exec_out = coding.get("execution_output", "")
            has_func = "def " in code_txt and "% 2" in code_txt
            return (passed_exec and has_func and bool(exec_out)), f"validation_passed={passed_exec}, has_func={has_func}"

        run_case(
            "TEST 15",
            "Coding Reasoning",
            "Write a Python function that determines whether a number is even or odd, and test it on positive, negative, and zero inputs.",
            "Valid Python function tested in sandbox on positive, negative, and zero",
            check_t15,
        )

        # TEST 16
        run_case(
            "TEST 16",
            "Deep Reasoning",
            "A school has 500 students. 40% are girls. Of the girls, 30% participate in football. Of the boys, 20% participate in football. Calculate: 1. Number of girls. 2. Number of boys. 3. Number of girls playing football. 4. Number of boys playing football. 5. Total football participants. 6. Percentage of all students participating.",
            "Girls: 200, Boys: 300, Girls football: 60, Boys football: 60, Total: 120, Overall: 24%",
            lambda ans, tr: (
                all(tok in ans for tok in ("200", "300", "60", "120", "24%")),
                "Must solve all 6 coupled percentages and counts accurately.",
            ),
        )
    finally:
        engine.close()
        if os.path.exists(db_path):
            os.unlink(db_path)

    return results


if __name__ == "__main__":
    import json
    res = evaluate_all()
    passed_cnt = sum(1 for r in res if r["passed"])
    print(f"SUMMARY: {passed_cnt}/{len(res)} passed ({passed_cnt/len(res)*100:.1f}%)")
    for r in res:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"\n[{status}] {r['test_id']} ({r['phase']}) | intent={r['intent']} | status={r['evidence_status']} | {r['latency_ms']} ms")
        print(f"  NOTE: {r['note']}")
        print(f"  ACTUAL: {r['actual'][:260].replace(chr(10), ' ')}")
