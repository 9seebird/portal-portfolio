"""Request-scoped Gemini -> official OpenAI transition, only on HTTP 429."""
import os
import threading

from . import openai_fallback as backup
from .base import Completion, Provider, ToolCall

_cooldowns = {}
_lock = threading.Lock()


class QuotaFailover(Provider):
    def __init__(self, primary):
        self.primary = primary
        self.switched = False
        with _lock:
            self.cooldown = _cooldowns.setdefault(primary.model, backup.Cooldown())

    @property
    def name(self):
        return "openai" if self.switched else self.primary.name

    @property
    def model(self):
        return backup.MODEL if self.switched else self.primary.model

    def for_request(self):
        return QuotaFailover(self.primary)

    def complete(self, system, messages, tools):
        if not self.switched and not self.cooldown.active():
            try:
                return self.primary.complete(system, messages, tools)
            except Exception as e:
                if getattr(e, "status_code", None) != 429:
                    raise
                self.cooldown.quota()
        # Pin the rest of this tool loop to one provider. Do not re-execute tools.
        if os.environ.get("DEMO_MODE", "0") != "1":
            raise backup.BackupUnavailable("이 서비스의 백업 AI 사용 조건을 확인해야 합니다.")
        data = backup.complete(
            [{"role": "system", "content": system}] + messages,
            tools=self.primary._tools(tools) if tools else None,
            max_tokens=self.primary.max_tokens,
        )
        msg = data["choices"][0]["message"]
        import json
        calls = []
        for c in msg.get("tool_calls") or []:
            args = json.loads(c["function"].get("arguments") or "{}")
            if not isinstance(args, dict):
                raise backup.BackupUnavailable("백업 AI의 업무 요청을 확인하지 못했습니다.")
            calls.append(ToolCall(c["id"], c["function"]["name"], args))
        self.switched = True
        u = data.get("usage") or {}
        return Completion(text=msg.get("content") or "", tool_calls=calls,
                          raw_assistant=backup.canonical_messages([{"role": "assistant", **msg}])[0],
                          finish_reason=data["choices"][0].get("finish_reason", ""),
                          tokens=(u.get("prompt_tokens", 0), u.get("completion_tokens", 0)))

    def assistant_message(self, c):
        return c.raw_assistant

    def tool_result_messages(self, results):
        return self.primary.tool_result_messages(results)
