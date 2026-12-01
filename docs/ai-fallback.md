# Gemini 우선, OpenAI 백업과 portal 도구 설명 절약

2026-12-01 Termius에서 읽기 전용 확인한 실제 구성:

| 서비스 | 서버 경로 | 컨테이너 | 실제 주 모델 |
|---|---|---|---|
| 반나절 여행 | `/home/koo/server/trip-rag` | `triprag-prod-api` | `gemini-3.5-flash-lite` |
| portal | `/home/koo/server/portal-portfolio/portal` | `demo-portal` | `gemini-3.1-flash-lite` |

같은 Ubuntu 서버이다. portal은 `PROVIDER=openai`이지만 `OPENAI_BASE_URL`의 호스트가
`generativelanguage.googleapis.com`인 Google 호환 API를 쓴다.
**기존 `OPENAI_API_KEY`는 Google 키이므로 교체하지 않는다.**

## 동작

- 주 모델 정상 응답이면 Gemini만 호출한다.
- 실제 HTTP 429에만 공식 OpenAI 백업을 사용한다. 400/401/403/5xx, 시간 초과를 무료 한도 소진으로 추측하지 않는다.
- 429 후 60초 동안 같은 주 모델 재호출을 쉬며, 이후 새 요청에서 Gemini를 다시 시도한다.
- portal의 한 질문 처리 중 백업으로 전환하면 해당 도구 루프가 끝날 때까지 백업을 유지한다.
  이미 실행한 조회/작업을 다시 실행하지 않고 기존 결과로 이어간다.
- 백업 모델은 `gpt-5.4-mini-2026-03-17`, 공식 API 주소 고정. 자동 재시도/리디렉션 없음.
- 두 앱과 여행 수집기는 같은 호스트 폴더의 SQLite 예산을 공유한다.
  `BEGIN IMMEDIATE`로 입력 예상 상한+출력 상한을 먼저 예약하고 실제 usage로 정산한다.
  타임아웃/usage 누락은 예약을 유지한다. DB 확인 실패 시 백업을 보내지 않는다.
- 백업 일일 기본 상한은 **두 앱 합계 200만 토큰**, UTC 자정(한국 오전 9시) 기준.
  250만 혜택에서 여유를 둔 앱 내부 상한이며, 다른 프로그램의 사용량은 이 DB에 잡히지 않는다.
- portal 백업은 `DEMO_MODE=1`에만 적용한다. 실제 직원 자료를 자동으로 데이터 공유 프로젝트에 보내지 않는다.
- 여행의 임베딩/벡터 차원/검색 공급자는 그대로이다. OpenAI 임베딩을 호출하지 않는다.

## 무료라는 표현의 범위

OpenAI API에는 무료 잔여분만 사용하도록 강제하는 요청 옵션이 없다.
이 예산 DB는 청구 시스템이 아니며, **$0 청구를 보증하지 않는다.**
다른 프로젝트/프로그램의 같은 모델 그룹 사용, 공유 설정 변경, 혜택 변경도 영향을 준다.
따라서 다른 OpenAI 호출도 같은 통제로 묶거나 별도로 사용량을 확인해야 한다.

계정의 양수 잔액, `portfolio` 프로젝트 입력/출력 공유, 해당 모델의 무료 혜택을 확인해야 한다.
공식 안내에는 tool use 제외가 있으므로 portal의 실제 도구 요청 무료 정산은 별도 확인이 필요하다.
이 작업에서는 실제 키로 새 요청을 보내지 않았으며, 무료 도구 정산을 확인했다고 주장하지 않는다.

- [공유 혜택과 처리 등급 확인](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai)
- [백업 모델 사양](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

## 서버 환경변수

### 나중에 키만 입력하기

두 앱은 공용 파일 `/home/koo/server/ai-fallback-budget/openai-api-key`도 읽는다.
Ubuntu Termius에서 다음 명령을 실행하고 숨김 입력창에 `portfolio` 프로젝트 키를 한 번 넣는다.
키는 Git/터미널 명령어 기록/화면에 출력되지 않고 소유자만 읽는 파일로 저장된다.

```bash
python3 /home/koo/server/portal-portfolio/tools/set_openai_fallback_key.py
```

컨테이너 안에서는 `/ai-fallback/openai-api-key`로 읽는다. 키 입력만으로 미검증 무료 조건을
확인 완료 처리하지 않는다. 입력 후 무료 정산 확인과 백업 활성화를 이어서 수행한다.
기존 환경변수 `OPENAI_FALLBACK_API_KEY`가 비어 있지 않으면 환경변수 값이 우선한다.

서버에서 각 `.env`를 편집한다. 키는 채팅/명령어 인수/공개 Git에 넣지 않는다.
같은 `portfolio` OpenAI 키를 **새 변수 `OPENAI_FALLBACK_API_KEY`**에 입력한다.
기존 Gemini 키, 모델명, Google 주소는 그대로 둔다.

```dotenv
OPENAI_FALLBACK_ENABLED=0
OPENAI_FALLBACK_ELIGIBLE_CONFIRMED=0
OPENAI_FALLBACK_API_KEY=
OPENAI_FALLBACK_DAILY_TOKENS=2000000
OPENAI_FALLBACK_TOOLS_VERIFIED=0
OPENAI_FALLBACK_BUDGET_DIR=/home/koo/server/ai-fallback-budget
```

무료 텍스트 요청 정산이 확인된 계정/키에 한해 `ENABLED=1`, `ELIGIBLE_CONFIRMED=1`로 켠다.
portal은 실제 도구 요청의 데이터 공유 인센티브 등급까지 확인한 후에만
`OPENAI_FALLBACK_TOOLS_VERIFIED=1`로 바꾼다. 확인 전에는 도구 요청 백업이 차단되는 것이 정상이다.
키를 새 프로젝트 것으로 바꿀 때도 재확인한다.

운영 compose가 `OPENAI_FALLBACK_BUDGET_DB=/ai-fallback/budget.sqlite3`를 주입한다.
**두 저장소의 `BUDGET_DIR`를 다르게 지정하거나 DB를 지워 한도를 초기화하지 않는다.**
한 앱이 낮은 일일 상한을 설정하면 그날 두 앱 모두 낮은 상한을 적용한다.
이미 사용한 날의 상한을 올리는 기능은 없다.

portal 추가 설정:

```dotenv
TOOL_CONTEXT_ENABLED=1
CHAT_MAX_MESSAGE_CHARS=4000
```

일반 질문은 관련 업무의 입력 형식만 전달한다. 목록 밖의 업무가 필요하면
`load_portal_tools`로 허용된 업무를 선택한 후 입력 형식을 받는다.
짧은 후속 질문은 최근 주제를 참고하고, 새 주제가 명확하면 이전 주제 도구를 붙이지 않는다.
첨부 파일 읽기와 실행 시 권한 검사는 유지한다. 전체 도구 방식 복원은 `TOOL_CONTEXT_ENABLED=0`.

**기존 데모 자체의 일/월 토큰 제한은 별도이다.** 현재 운영 값은 하루 15만/월 300만이다.
이는 Gemini와 GPT 합계와 제목 생성까지 센다. 백업을 켜도 자동으로 확대하지 않는다.
더 많은 체험을 허용하려면 `DEMO_TOKENS_PER_DAY`, `DEMO_TOKENS_PER_MONTH`를 따로 조정한다.
이 데모 제한은 한국 자정, 공유 혜택 예산은 한국 오전 9시에 초기화되므로 같은 카운터가 아니다.

## Git 반영 — 사용자 실행, 새 브랜치 없음

Mac, portal:

```bash
cd /Users/axteam/Documents/claude/portal-portfolio
git add portal/app/agent.py portal/app/main.py portal/app/tool_context.py portal/app/llm portal/docker-compose.yml portal/.env.example portal/static/chat.html portal/test_quota_routing.py portal/test_agent_routing.py portal/test_openai_budget.py portal/test_shared_key_input.py tools/set_openai_fallback_key.py docs/ai-fallback.md skills/trendkit-portal/SKILL.md README.md
git diff --cached --stat
git commit -m "Reduce portal tool context and add budgeted Gemini quota fallback"
git push origin main
```

Mac, 여행:

```bash
cd /Users/axteam/Documents/claude/trip-rag
git add ingest/bizrouter.py ingest/openai_fallback.py docker-compose.prod.yml .env.example eval/test_chat_quota.py eval/test_openai_fallback.py docs/ai-fallback.md skills/trendkit-trip/SKILL.md README.md
git diff --cached --stat
git commit -m "Add shared-budget OpenAI backup for Gemini quota errors"
git push origin main
```

portal의 기존 `portal-portfolio-main`은 Git 연결 없는 압축본이다.
위 `portal-portfolio`가 GitHub 원본에 연결된 main 작업 폴더이다. 스킬 변경도 위 커밋에 함께 포함된다.

## 서버 배포 — 사용자 실행

배포는 기본적으로 사용자가 수행한다. 사용자가 에이전트에게 직접 배포를 요청한 경우에는
그 요청 범위에서 main 반영·설정 준비·서비스 배포·상태 검증까지 진행한다.

먼저 두 서버 `.env`를 위 조건에 맞게 설정한다. 미확인 플래그는 0을 유지한다.
두 앱의 주 공급자는 계속 Gemini이다. 공용 디렉터리는 컨테이너 UID가 쓸 수 있어야 한다.

```bash
mkdir -p /home/koo/server/ai-fallback-budget
cd /home/koo/server/portal-portfolio
git status --short
git pull --ff-only origin main
cd portal
docker compose up -d --build portal
```

```bash
cd /home/koo/server/trip-rag
git status --short
git pull --ff-only origin main
docker compose -f docker-compose.prod.yml up -d --build api
```

`git status`에 기존 수정이 있으면 내용을 확인한 뒤 진행한다. 강제 초기화/덮어쓰기를 하지 않는다.
DB/다른 앱/터널을 내리는 `down`은 필요하지 않다.

키/원문 없이 백업 상태만 확인:

```bash
docker exec demo-portal python -m app.llm.openai_fallback
docker exec triprag-prod-api python -m ingest.openai_fallback
```

첫 실제 백업 전에는 예산 DB가 없어 `available:false`일 수 있다. CLI는 DB를 새로 만들지 않는다.
두 앱이 백업을 사용한 후에는 같은 UTC 날짜·사용량이 나와야 한다.
장애 로그는 `docker logs --tail 50 <컨테이너>` 정도로만 조회한다.

## 로컬 검증 (실제 AI 요청 없음)

portal 폴더에서:

```bash
uv run --python 3.11 python -m unittest test_quota_routing test_agent_routing test_openai_budget test_shared_key_input -v
```

여행 저장소에서:

```bash
uv run --python 3.11 --with-requirements requirements.txt python -m unittest eval.test_chat_quota eval.test_openai_fallback -v
```

동시 요청 예산, UTC 경계, 불명확한 실패 예약 유지, 권한 없는 도구 비노출,
일반/SSE 도구 실행, 공급자 경계의 Google 서명 제거, 429만 전환하는 동작을 검사한다.
예약 모듈과 예산 테스트는 두 저장소에 같은 내용으로 유지한다.
