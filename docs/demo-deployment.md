# 공개 체험과 운영 배포

2026-12-01 확인: 포탈 AI 체험은 IP당 하루 10회, 한국 자정 갱신이다.
`portal/.env`의 `DEMO_CHAT_PER_IP_DAY=10`이 실제 설정이며 코드 기본값도 10이다.
횟수는 AI 질문 요청 시 차감되고, 같은 공인 IP는 공유한다. 앱 직접 열기는 질문 횟수에 포함되지 않는다.
기존 사용 기록은 지우지 않는다. 이미 10회 이상 사용했다면 다음 날 다시 열린다.
하루 전체 15만/월 전체 300만 토큰 한도는 유지한다.

## 배포 결과를 구분하기

- GitHub: 문법·정보 유출·백엔드 검사. SSH 배포는 저장소 변수 `DEPLOY_VIA_SSH=true`에서만 실행.
- 운영 서버: `autodeploy.timer`가 5분마다 `/home/koo/server/portal-portfolio/autodeploy.sh` 실행.
- 타이머는 GitHub 검사를 기다리지 않는다. GitHub 검사 성공만으로 운영 배포를 완료했다고 하지 않는다.
- 과거 GitHub 실행 46584796071은 코드 검사 성공, SSH 22번 시간 초과로 실패했다.
  이후 Termius 직접 배포는 성공했다. 메일 알림 자체를 끄거나 실패를 성공으로 위장하지 않는다.

서버에서 소량 조회:

```bash
systemctl show autodeploy.service -p Result -p ExecMainStatus
systemctl list-timers autodeploy.timer --no-pager
tail -40 /home/koo/server/portal-portfolio/autodeploy.log
docker exec demo-portal python -c 'import urllib.request; print(urllib.request.urlopen("http://localhost:8080/health",timeout=5).status)'
docker exec demo-portal python -c 'from app import demo; print(demo.CHAT_PER_IP_DAY)'
```

## Git과 수동 포탈 배포

코드·문서·스킬은 같은 저장소에 들어간다. main에서 검증 후 반영한다.

```bash
cd /Users/axteam/Documents/claude/portal-portfolio
git add portal/app/demo.py portal/.env.example .github/workflows/deploy.yml README.md deploy/github-actions/README.md deploy/systemd/README.md docs/작업순서.md docs/demo-deployment.md skills/trendkit-portal/SKILL.md
git commit -m "Limit demo chat to 10 and use the existing server deployment timer"
git push origin main
```

보통 타이머를 기다리면 된다. 포탈만 즉시 반영하려면 아래 명령을 사용한다.
서버 `portal/.env`의 `DEMO_CHAT_PER_IP_DAY=10`도 먼저 확인한다.
`.env`와 기존 AI 키를 출력하거나 전체 스택을 재시작할 필요는 없다.

```bash
cd /home/koo/server/portal-portfolio
flock .autodeploy.lock sh -c 'git pull --ff-only origin main && cd portal && docker compose up -d --build portal'
```
