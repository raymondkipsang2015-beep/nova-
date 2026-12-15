"""JSON command bridge for invoking NOVA Core from Express/TypeScript."""

from __future__ import annotations

import json
import sys
import unittest
from io import StringIO

from nova_core.config import NovaConfig
from nova_core.engine import NovaEngine


def handle_command(payload: dict) -> dict:
    action = payload.get("action", "query")
    mode = payload.get("mode")
    level = payload.get("reasoning_level")
    db_path = payload.get("db_path")
    config = NovaConfig.from_env(db_path_override=db_path, mode_override=mode, level_override=level)
    engine = NovaEngine(config=config)
    try:
        if action == "query":
            resp = engine.process(
                user_query=str(payload.get("query", "")),
                conversation_id=payload.get("conversation_id"),
                mode_override=mode,
                level_override=level,
            )
            return {"ok": True, "result": resp.to_dict()}

        if action == "chat_completions":
            messages = payload.get("messages", [])
            user_msgs = [m for m in messages if m.get("role") == "user"]
            last_prompt = user_msgs[-1].get("content", "") if user_msgs else ""
            conv_id = payload.get("conversation_id") or "openai_compat_session"
            resp = engine.process(
                user_query=str(last_prompt),
                conversation_id=conv_id,
                mode_override=mode,
                level_override=level,
            )
            return {"ok": True, "result": resp.to_dict()}

        if action == "status":
            return {
                "ok": True,
                "result": {
                    "model": "nova-1",
                    "mode": engine.config.mode,
                    "reasoning_level": engine.config.reasoning_level.value,
                    "memory": engine.memory.get_stats(),
                    "providers": {
                        "wikipedia": {"configured": True, "active_when_online": True},
                        "searxng": {"configured": bool(engine.config.searxng_base_url)},
                        "google_cse": {"configured": bool(engine.config.google_cse_api_key and engine.config.google_cse_cx)},
                        "travelly": {"configured": engine.travelly.is_configured()},
                    },
                },
            }

        if action == "memory_snapshot":
            conv_id = payload.get("conversation_id")
            return {
                "ok": True,
                "result": {
                    "stats": engine.memory.get_stats(),
                    "facts": engine.memory.list_all_facts(limit=80),
                    "programming": engine.memory.list_programming_memory(limit=40),
                    "history": engine.memory.get_conversation_history(conv_id, limit=40) if conv_id else [],
                    "context": engine.memory.get_context(conv_id) if conv_id else None,
                    "self_improvement": engine.self_improvement.get_snapshot(),
                },
            }

        if action == "improvement_snapshot":
            return {"ok": True, "result": engine.self_improvement.get_snapshot()}

        if action == "submit_correction":
            res = engine.self_improvement.apply_verified_correction(
                query_text=str(payload.get("query_text", "")),
                correction_text=str(payload.get("correction_text", "")),
                subject=str(payload.get("subject", "")),
                predicate=str(payload.get("predicate", "")),
                obj=str(payload.get("object", "")),
                evaluation_id=payload.get("evaluation_id"),
            )
            return {"ok": True, "result": res}

        if action == "add_fact":
            fid, conflicts = engine.memory.add_fact(
                subject=str(payload.get("subject", "")),
                predicate=str(payload.get("predicate", "is_a")),
                obj=str(payload.get("object", "")),
                source_name=str(payload.get("source_name", "Workbench Entry")),
                source_url=str(payload.get("source_url", "")),
                source_tier=str(payload.get("source_tier", "user_input")),
                confidence=float(payload.get("confidence", 0.7)),
            )
            return {"ok": True, "result": {"id": fid, "contradictions": conflicts}}

        if action == "delete_fact":
            deleted = engine.memory.delete_fact(int(payload.get("fact_id", 0)))
            return {"ok": True, "result": {"deleted": deleted}}

        if action == "validate_code":
            res = engine.coding.validate_and_test(
                language=str(payload.get("language", "python")),
                code=str(payload.get("code", "")),
                task_summary="Workbench verification",
            )
            return {"ok": True, "result": res.to_dict()}

        if action == "run_tests":
            buf = StringIO()
            loader = unittest.TestLoader()
            suite = loader.discover("tests")
            runner = unittest.TextTestRunner(stream=buf, verbosity=2)
            res = runner.run(suite)
            return {
                "ok": True,
                "result": {
                    "passed": res.wasSuccessful(),
                    "tests_run": res.testsRun,
                    "failures": len(res.failures),
                    "errors": len(res.errors),
                    "output": buf.getvalue(),
                },
            }

        return {"ok": False, "error": f"Unknown action: {action}"}
    finally:
        engine.close()


def main() -> None:
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"ok": False, "error": "Empty JSON payload"}))
        return
    try:
        payload = json.loads(raw)
        out = handle_command(payload)
        print(json.dumps(out))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))


if __name__ == "__main__":
    main()
