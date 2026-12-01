"""Per-question tool descriptions, with explicit discovery for ambiguous requests.

Routing never grants access. Start from registry.tool_specs(user), and keep the
registry's execution-time permission checks. No additional AI classifier call.
"""
import re
import os

from . import registry
from .schemas import fail, ok

LOADER = "load_portal_tools"
ROUTES = {
    "get_ai_usage": ("ai 비용", "ai비용", "ai 사용", "ai사용", "토큰", "사용료", "사용량"),
    "upload_ai_report": ("리포트 올", "리포트 업로드", "사용량 엑셀"),
    "analyze_biz_plan": ("사업계획", "사업 계획", "예상손익", "예상 손익", "수익률"),
    "get_my_training": ("교육", "이수", "수료"),
    "get_training_status": ("교육", "이수", "수료"),
    "search_manual": ("매뉴얼", "설치", "사용법", "사용 방법"),
    "list_manuals": ("매뉴얼 목록", "매뉴얼 종류"),
    "search_app_rules": ("규칙", "정책", "규정"),
    "search_ai_ref": ("프롬프트", "ai 용어", "ai용어"),
    "get_checklist": ("체크리스트", "체크 리스트", "점검 목록"),
    "search_selfcheck": ("고장", "오류", "안돼", "안 돼", "자가진단", "자가 진단"),
    "get_asset_summary": ("자산 현황", "자산현황", "자산 총", "장비 현황"),
    "get_asset_breakdown": ("자산 종류", "종류별", "장비 종류"),
    "search_assets": ("자산", "노트북", "모니터", "컴퓨터", "장비", "시리얼"),
    "search_employees": ("직원", "담당자", "사원", "팀장", "팀원", "입사", "퇴사"),
    "get_employee_assets": ("보유", "지급", "사용 중인 장비", "쓰는 장비"),
    "get_expiring_licenses": ("라이선스", "라이센스", "만료"),
    "list_software_products": ("소프트웨어", "프로그램 목록"),
    "find_seat": ("자리", "좌석", "좌석번호"),
    "list_seats": ("자리", "좌석", "배치"),
    "find_network_info": ("ip", "내선", "전화번호", "네트워크"),
    "whoami": ("내 계정", "내 권한", "나 누구", "내 부서"),
    "get_server_time": ("몇 시", "몇시", "오늘 날짜", "오늘 며칠", "현재 시간"),
    "remember_preference": ("기억해", "기억 해", "기억해줘"),
    "list_preferences": ("기억한", "기억 목록", "기억하고"),
    "forget_preference": ("잊어", "기억 삭제", "기억 지워"),
}


def _matches(word, text):
    if word == "ip":
        return re.search(r"(?<![a-z])ip(?![a-z])", text) is not None
    return word in text


class ToolContext:
    def __init__(self, specs, message, history=(), has_files=False):
        self.available = {s["name"]: s for s in specs}
        self.selected = set()
        self.full = os.environ.get("TOOL_CONTEXT_ENABLED", "1") == "0"
        # Only consult the old topic when the current question has no clear topic.
        texts = [message] + [str(m.get("content", "")) for m in reversed(history)
                             if m.get("role") == "user"][:2]
        for text in texts:
            text = re.sub(r"\s+", " ", text.casefold())
            names = [name for name, words in ROUTES.items()
                     if name in self.available and any(_matches(w, text) for w in words)]
            if names:
                self.selected.update(names[:8])
                break
        if "find_app" in self.available:
            self.selected.add("find_app")
        if has_files and "read_attached_file" in self.available:
            self.selected.add("read_attached_file")

    @property
    def tools(self):
        result = [s for n, s in self.available.items() if self.full or n in self.selected]
        rest = [n for n in self.available if n not in self.selected] if not self.full else []
        if self.available and not self.full:
            def brief(n):
                label = registry.tool_label(n)
                return label if label != n else self.available[n]["description"].split('. ')[0][:70]
            catalog = "\n".join(f"{n}: {brief(n)}" for n in rest) or "추가할 업무가 없습니다. 현재 제공된 업무를 사용하세요."
            result.append({
                "name": LOADER,
                "description": ("현재 보이는 업무로 답할 수 없으면 먼저 관련 업무를 선택한다. "
                                "아래 목록에서 필요한 이름만 고르면 다음 요청부터 자세한 입력 형식이 제공된다. "
                                "그 뒤 해당 업무를 실제로 조회한다.\n" + catalog),
                "input_schema": {"type": "object", "properties": {
                    "names": {"type": "array", "items": {"type": "string", "enum": list(self.available)},
                              "minItems": 1, "maxItems": 6}}, "required": ["names"]},
            })
        return result

    def expand(self, params):
        names = params.get("names") if isinstance(params, dict) else None
        if (not isinstance(names, list) or not 1 <= len(names) <= 6
                or any(not isinstance(n, str) or n not in self.available for n in names)):
            return fail("선택 가능한 업무 이름을 1개에서 6개까지 지정해 주세요.")
        self.selected.update(names)
        return ok("관련 업무를 확인했습니다. 이제 해당 업무를 조회해 주세요.",
                  data={"선택한 업무": names})

    def execute(self, call, user):
        if call.name == LOADER:
            return self.expand(call.input)
        if not self.full and call.name not in self.selected:
            return fail("먼저 load_portal_tools로 해당 업무의 입력 형식을 확인해 주세요.")
        return registry.execute(call.name, call.input, user)


def label(name):
    return "관련 업무 확인" if name == LOADER else registry.tool_label(name)
