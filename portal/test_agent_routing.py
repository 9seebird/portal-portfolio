"""Both API paths: only requested schemas, discovery, and one real tool execution."""
import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from app import agent
from app.llm.base import Completion, ToolCall
from app.registry import User
from app.schemas import ok
from app.tool_context import LOADER
from app.llm import quota_failover


class AgentTests(unittest.TestCase):
    def run_case(self, stream, discovery):
        calls = [ToolCall("lookup", "get_ai_usage", {})]
        answers = [Completion(tool_calls=calls), Completion(text="이번 달 비용입니다.")]
        if discovery:
            answers.insert(0, Completion(tool_calls=[ToolCall("select", LOADER, {"names": ["get_ai_usage"]})]))
        snapshots = []
        provider = Mock()
        provider.name, provider.model = "test", "test-model"
        def complete(**kw):
            snapshots.append({s["name"] for s in kw["tools"]})
            return answers.pop(0)
        provider.complete.side_effect = complete
        provider.assistant_message.side_effect = lambda c: {"role": "assistant", "content": ""}
        provider.tool_result_messages.return_value = [{"role": "tool", "content": "조회 완료", "tool_call_id": "lookup"}]
        specs = [{"name": n, "description": n, "input_schema": {"type": "object"}}
                 for n in ("get_ai_usage", "search_assets")]
        with patch.object(agent.titles, "ensure_first"), patch.object(agent, "_save"), \
             patch.object(agent, "_with_files", side_effect=lambda msg, *a: msg), \
             patch.object(agent.memory, "load_history", return_value=[]), \
             patch.object(agent.memory, "notes_as_prompt", return_value=""), \
             patch.object(agent.memory, "log_request"), patch.object(agent.usage, "record"), \
             patch.object(agent.registry, "tool_specs", return_value=specs), \
             patch.object(agent.registry, "execute", return_value=ok("비용 확인")) as execute, \
             patch.object(agent.llm, "get_provider", return_value=provider):
            fn = agent.chat_stream if stream else agent.chat
            result = fn(User("demo", "체험"), "그 현황 보여줘" if discovery else "AI 비용 알려줘", "session")
            if stream:
                result = [e for e in result if e["type"] == "answer"][0]
            self.assertEqual(result["reply"], "이번 달 비용입니다.")
            execute.assert_called_once()
            self.assertEqual(execute.call_args.args[0], "get_ai_usage")
        self.assertNotIn("search_assets", snapshots[0])
        self.assertIn("get_ai_usage", snapshots[1] if discovery else snapshots[0])
        if discovery:
            self.assertNotIn("get_ai_usage", snapshots[0])

    def test_sync_clear_question(self):
        self.run_case(False, False)

    def test_stream_clear_question(self):
        self.run_case(True, False)

    def test_sync_discovery(self):
        self.run_case(False, True)

    def test_stream_discovery(self):
        self.run_case(True, True)

    def test_mid_tool_loop_switch_does_not_repeat_tool_and_strips_google_signature(self):
        quota_failover._cooldowns.clear()
        call = {"id": "lookup", "type": "function",
                "function": {"name": "get_ai_usage", "arguments": "{}"},
                "extra_content": {"google": {"thought_signature": "google-only"}}}
        first = Completion(tool_calls=[ToolCall("lookup", "get_ai_usage", {})],
                           raw_assistant={"role": "assistant", "content": None, "tool_calls": [call]})
        error = RuntimeError("quota")
        error.status_code = 429
        primary = Mock()
        primary.name, primary.model, primary.max_tokens = "gemini", "gemini-test", 1024
        primary.complete.side_effect = [first, error]
        primary._tools.side_effect = lambda tools: tools
        primary.tool_result_messages.return_value = [{"role": "tool", "content": "비용 100원", "tool_call_id": "lookup"}]
        wrapper = quota_failover.QuotaFailover(primary)
        response = {"choices": [{"message": {"role": "assistant", "content": "비용은 100원입니다."}}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 5}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "DEMO_MODE": "1", "OPENAI_FALLBACK_ENABLED": "1",
                "OPENAI_FALLBACK_ELIGIBLE_CONFIRMED": "1", "OPENAI_FALLBACK_TOOLS_VERIFIED": "1",
                "OPENAI_FALLBACK_API_KEY": "test-only", "OPENAI_FALLBACK_BUDGET_DB": str(Path(tmp)/"budget.db")}), \
             patch.object(agent.titles, "ensure_first"), patch.object(agent, "_save"), \
             patch.object(agent, "_with_files", side_effect=lambda msg, *a: msg), \
             patch.object(agent.memory, "notes_as_prompt", return_value=""), \
             patch.object(agent.memory, "log_request"), patch.object(agent.usage, "record"), \
             patch.object(agent.registry, "tool_specs", return_value=[{
                 "name": "get_ai_usage", "description": "비용 조회", "input_schema": {"type": "object"}}]), \
             patch.object(agent.registry, "execute", return_value=ok("비용 100원")) as execute, \
             patch.object(agent.llm, "get_provider", return_value=wrapper), \
             patch.object(quota_failover.backup, "_send", return_value=response) as send:
            result = agent.chat(User("demo", "체험"), "AI 비용 알려줘")
            self.assertEqual(result["reply"], "비용은 100원입니다.")
            execute.assert_called_once()
            send.assert_called_once()
            messages = send.call_args.args[0]["messages"]
            self.assertNotIn("extra_content", messages[2]["tool_calls"][0])
            self.assertEqual(messages[3]["tool_call_id"], "lookup")


if __name__ == "__main__":
    unittest.main()
