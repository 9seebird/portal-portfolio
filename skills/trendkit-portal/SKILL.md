---
name: trendkit-portal
description: portal-portfolio의 사내 포털 데모 도구 라우팅·Gemini 연결·OpenAI 백업을 개발하고 검증한다. 실제 직원 자료와 공개 데모의 사용 범위를 구분한다.
---

# TrendKit portal

- 원본 `9seebird/portal-portfolio`. 운영 compose는 `/home/koo/server/portal-portfolio/portal`, 컨테이너 `demo-portal`.
  Mac의 `portal-portfolio-main`은 Git 연결 없는 압축본이며, Git main 작업 폴더는 `portal-portfolio`이다.
- 2026-12-01 읽기 확인 시 `PROVIDER=openai`이지만 Google 호환 호스트와 Gemini 3.1 Flash-Lite를 썼다.
  `OPENAI_API_KEY`가 Gemini 키일 수 있다. 공식 OpenAI 백업에는 별도 `OPENAI_FALLBACK_API_KEY`를 쓴다.
- `portal/app/tool_context.py`는 질문별로 권한이 있는 도구 형식만 선택한다.
  간단한 후속 질문은 최근 주제를 참고하며, 새 주제는 과거 도구를 이어붙이지 않는다.
  모호한 요청은 축약 목록과 `load_portal_tools`로 도구를 추가한다. 권한 판정은 여전히 registry가 한다.
  일반 응답/SSE 두 경로, 첨부 파일, 모호한 표현, 권한 제한을 같이 검증한다.
- 공급자 전환과 합산 예산은 `docs/ai-fallback.md`를 읽는다. 공유 SQLite 모듈/테스트는
  trip-rag 대응 파일과 동일하게 유지한다. 한 질문의 도구 실행을 다시 시작하지 않는다.
- 무료 정산은 성공 응답/$0.00 반올림만으로 확정하지 않는다. 실제 처리 등급을 확인한다.
  도구 호출 무료 정산이 확인되지 않으면 `OPENAI_FALLBACK_TOOLS_VERIFIED=0`을 유지한다.
  무료 전용 API 옵션이나 잔액 차감 0 보장을 주장하지 않는다. 백업은 공개 데모에만 적용한다.
- 공개 AI 체험은 IP당 하루 기본 10회(`DEMO_CHAT_PER_IP_DAY`), 한국 자정 갱신이다.
  같은 공인 IP는 횟수를 공유한다. 앱 직접 열기는 이 질문 횟수와 별개다. 서버 .env의 기존 값도 같이 변경해야 적용된다.
- 기존 데모의 하루 15만/월 300만 토큰 제한은 공유 OpenAI 예산과 별개이며 자동 확대되지 않는다.
- 2026-12-01 운영 서버의 `autodeploy.timer`가 5분마다 이 저장소를 배포하며, User=koo이다.
  GitHub SSH 22번 접속은 시간 초과를 확인했다. GitHub의 검사 성공을 운영 배포 성공으로 표현하지 않는다.
  SSH job은 `DEPLOY_VIA_SSH=true`일 때만 실행한다. 타이머는 CI 결과를 기다리지 않으므로 로그·실행 결과·health를 따로 확인한다.
  확인 명령과 수동 배포/Git 명령은 `docs/demo-deployment.md`를 참고한다.
- 두 앱의 백업 키는 공용 파일 `/home/koo/server/ai-fallback-budget/openai-api-key`에 한 번 입력할 수 있다.
  `tools/set_openai_fallback_key.py`가 숨김 입력·0600 저장을 처리한다. 기존 Google 키와 혼동하지 않는다.
  키 입력 자체를 무료 정산 확인으로 취급하지 않는다.
- `portal/`에서 `uv run --python 3.11 python -m unittest test_quota_routing test_agent_routing test_openai_budget test_shared_key_input -v`로 네트워크 없는 검증을 한다.
- main 기반으로 작업한다. 서버 로그는 소량 조회한다. 기본 배포는 사용자에게 명령을 제공하되,
  사용자가 직접 배포를 요청하면 Git 반영·설정·해당 서비스 배포·상태 확인까지 수행한다.

- 2026-12-01 공용 키로 텍스트·사용자 정의 함수 호출·tool 결과 응답 3건/333토큰을 실제 검증했다.
  `portfolio` Analytics의 데이터 공유 인센티브 등급이 5건/83 → 8건/416토큰으로 증가해 API usage와 일치했다.
  검증 범위와 운영 활성화 값은 `docs/ai-fallback.md`에 있다. 이 키/모델/형식의 증거이지 모든 도구의 무료 보장이 아니다.
  새 키·프로젝트·모델로 바꾸면 검증 상태를 그대로 물려주지 않는다. 키 원문과 실제 직원 자료는 기록하지 않는다.
