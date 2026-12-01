import json
import os
import unittest
from unittest.mock import Mock, patch

from app import tool_context
from app.llm import quota_failover as q
from app.llm.base import Completion, ToolCall


def spec(name):
    return {"name": name, "description": name + "의 실제 입력 형식", "input_schema": {"type": "object"}}


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.specs = [spec(n) for n in ("find_app", "get_ai_usage", "search_assets",
                                       "find_seat", "read_attached_file", "search_manual")]

    def test_clear_question_excludes_unrelated_schemas(self):
        c = tool_context.ToolContext(self.specs, "이번 달 AI 비용 알려줘")
        names = {s["name"] for s in c.tools}
        self.assertIn("get_ai_usage", names)
        self.assertNotIn("search_assets", names)
        self.assertIn(tool_context.LOADER, names)

    def test_followup_keeps_topic_but_new_topic_replaces_it(self):
        h = [{"role": "user", "content": "이번 달 AI 비용 알려줘"}]
        self.assertIn("get_ai_usage", tool_context.ToolContext(self.specs, "지난달은?", h).selected)
        c = tool_context.ToolContext(self.specs, "내 자리 알려줘", h)
        self.assertIn("find_seat", c.selected)
        self.assertNotIn("get_ai_usage", c.selected)

    def test_discovery_preserves_authorization_boundary(self):
        c = tool_context.ToolContext(self.specs, "안녕하세요")
        self.assertIsNone(c.expand({"names": ["search_manual"]}).error)
        self.assertIn("search_manual", c.selected)
        self.assertIsNotNone(c.expand({"names": ["secret_admin_tool"]}).error)
        self.assertNotIn("secret_admin_tool", json.dumps(c.tools))
        with patch.object(tool_context.registry, "execute") as execute:
            c.execute(ToolCall("one", "search_assets", {}), object())
            execute.assert_not_called()

    def test_file_tool_available_without_guessing_topic(self):
        c = tool_context.ToolContext(self.specs, "이거 정리해줘", has_files=True)
        self.assertIn("read_attached_file", c.selected)


class FailoverTests(unittest.TestCase):
    def setUp(self):
        q._cooldowns.clear()
        self.primary = Mock(name="gemini")
        self.primary.name = "gemini"
        self.primary.model = "gemini-3.1-flash-lite"
        self.primary.max_tokens = 3000
        self.primary._tools.side_effect = lambda tools: tools
        self.response = {"choices": [{"message": {"role": "assistant", "content": "확인했습니다."},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 20, "completion_tokens": 5}}

    def test_healthy_primary_never_calls_backup(self):
        expected = Completion(text="Gemini 답변")
        self.primary.complete.return_value = expected
        with patch.object(q.backup, "complete") as backup:
            self.assertIs(q.QuotaFailover(self.primary).complete("", [], []), expected)
            backup.assert_not_called()

    def test_401_and_500_do_not_switch(self):
        for status in (401, 403, 500):
            e = RuntimeError("test")
            e.status_code = status
            self.primary.complete.side_effect = e
            with patch.object(q.backup, "complete") as backup:
                with self.assertRaises(RuntimeError):
                    q.QuotaFailover(self.primary).complete("", [], [])
                backup.assert_not_called()

    def test_429_switches_and_stays_on_backup_in_same_request(self):
        e = RuntimeError("quota")
        e.status_code = 429
        self.primary.complete.side_effect = e
        p = q.QuotaFailover(self.primary)
        with patch.dict(os.environ, {"DEMO_MODE": "1"}), patch.object(
                q.backup, "complete", return_value=self.response) as backup:
            p.complete("system", [], [])
            p.complete("system", [{"role": "user", "content": "follow up"}], [])
            self.assertEqual(backup.call_count, 2)
            self.assertEqual(self.primary.complete.call_count, 1)
            self.assertEqual(p.model, q.backup.MODEL)
            self.assertFalse(p.for_request().switched)

    def test_staff_data_does_not_automatically_enter_sharing_project(self):
        e = RuntimeError("quota")
        e.status_code = 429
        self.primary.complete.side_effect = e
        with patch.dict(os.environ, {"DEMO_MODE": "0"}), patch.object(q.backup, "complete") as backup:
            with self.assertRaises(q.backup.BackupUnavailable):
                q.QuotaFailover(self.primary).complete("", [], [])
            backup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
