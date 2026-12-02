# Callimachus

공식문서 기반 개발 개념 노트를 분류해 쌓고, 반복 학습으로 복습하는 Obsidian 지식 창고 템플릿.

- 쓰기: Claude Code의 `/callimachus`로 한다. 작업이 끝나면 GitHub에 올라간다.
- 읽기: Obsidian. 받기(pull)만 한다.
- 복습: Claude가 노트를 기준으로 퀴즈를 내고 채점한다. 이해도에 따라 다음 복습일이 정해진다.
- 알림: 매일 복습 대상, 매주 버전 변경을 텔레그램으로 보낸다. 텔레그램에서 바로 풀 수도 있다.

설계와 규칙은 [DESIGN.md](DESIGN.md)에 있다.

- [시작하기](#시작하기)
- [태블릿·스마트폰](#태블릿스마트폰)
- [사용법](#사용법)
- [텔레그램](#텔레그램): 봇 만들기, 알림, 복습 봇, 도커, 나만 쓰기
- [템플릿 업데이트 받기](#템플릿-업데이트-받기)
- [스크립트](#스크립트)
- [확인한 환경](#확인한-환경)

## 시작하기

### 1. 준비

- GitHub 계정, Git, Python 3.9 이상, [Claude Code](https://code.claude.com/docs/en/setup)(구독 로그인), Obsidian
- GitHub 인증: 터미널에서 `git clone`과 `git push`가 되는 상태

### 2. 내 저장소 만들기

이 저장소의 **Use this template → Create a new repository**를 누르고 **Private**으로 만든다 ([GitHub 문서](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template)). 노트와 복습 기록이 올라가므로 공개 저장소로 만들지 않는다.

```bash
git clone <내 레포 주소> callimachus
```

시간대와 하루 복습 수는 `callimachus.json`에서 바꾼다.

### 3. 설치

스킬과 에이전트를 내 계정(`~/.claude/`)에 연결해 어느 폴더에서나 쓸 수 있게 한다.

macOS:

```bash
python3 callimachus/scripts/selftest.py
```

```bash
python3 callimachus/scripts/install.py
```

Windows (미검증, `python`이 안 되면 `py -3`):

```bash
python callimachus\scripts\selftest.py
```

```bash
python callimachus\scripts\install.py
```

`selftest.py`는 임시 폴더에서 검사하며 볼트와 설정을 건드리지 않는다. `install.py`는 바꾸기 전에 확인하려면 `--dry-run`, 되돌리려면 `--uninstall`을 붙인다. 볼트 폴더를 옮겼다면 기존 링크(`~/.claude/skills/callimachus`, `~/.claude/agents/callimachus-*.md`)를 지우고 다시 설치한다.

### 4. Obsidian

1. 받은 폴더를 보관함으로 연다.
2. 설정 → 커뮤니티 플러그인에서 제한 모드를 끄고 **Git**(만든 사람 Vinzent)을 설치해 켠다. 플러그인 파일은 템플릿에 없고 설정 파일만 들어 있다.
3. 설정이 **받기 전용**인지 확인한다: 시작할 때와 10분마다 pull, 자동 commit·push 없음, push 끔.
4. Git 플러그인의 Commit·Push 명령은 직접 실행하지 않고, Obsidian에서 노트를 고치지 않는다.

### 5. 첫 노트

Claude Code를 새로 시작해 아무 폴더에서나 입력한다.

```
/callimachus useEffect 정리해줘
```

## 태블릿·스마트폰

읽기 전용으로 쓴다. 모바일에서는 [GitSync](https://github.com/ViscousPot/GitSync) 앱으로 받아 Obsidian으로 본다.

1. 모바일용 토큰을 따로 만든다: [세분화 토큰](https://github.com/settings/personal-access-tokens/new), 대상은 내 지식 창고 레포만, 권한은 **Contents: Read-only**만.
2. GitSync에서 HTTP/S 방식과 토큰으로 인증하고, 문서 폴더 아래의 새 폴더에 clone한다.
3. Obsidian에서 그 폴더를 보관함으로 연다. 커뮤니티 플러그인은 켜지 않는다.
4. GitSync에서는 **Pull만** 실행한다. 자동 동기화와 접근성 권한은 켜지 않는다.

Android 스마트폰에서 확인한 방법이다. iOS·iPadOS는 미검증이며, Obsidian에서 빈 보관함을 만든 뒤 GitSync의 Direct clone으로 그 폴더에 받는 방법을 시도한다.

## 사용법

| 하고 싶은 일 | 입력 |
|---|---|
| 노트 작성 | `/callimachus useEffect 정리해줘` |
| 복습 | `/callimachus 오늘 복습하자` |
| 오답노트 | `/callimachus 오답노트 복습하자` |
| 버전 반영 | `/callimachus 버전 업데이트 해줘` |
| 재분류·점검 | `/callimachus CORS 노트를 security로 옮겨줘` |

- 여러 개념을 요청하면 만들 목록을 먼저 보여주고 확인받는다.
- 동기화가 충돌로 멈추면 겹친 파일을 확인한 뒤 어떻게 합칠지 정해 준다.
- 모델과 추론 수준은 `.claude/agents/`의 파일에서 바꾼다.

## 텔레그램

텔레그램 기능은 두 가지이며 따로 쓸 수 있다. 봇 만들기는 둘 다 필요하다.

| 기능 | 어디서 실행되나 | 설정 |
|---|---|---|
| [알림](#알림) | GitHub Actions (내 컴퓨터가 꺼져 있어도 된다) | 토큰을 GitHub Secrets에 등록 |
| [복습 봇](#복습-봇) | 내 컴퓨터 (도커 또는 직접 실행) | 토큰을 내 컴퓨터에 입력. GitHub Secrets는 쓰지 않는다 |

### 봇 만들기

1. 텔레그램의 BotFather에게 `/newbot`을 보내 봇을 만든다. 봇의 사용자 이름은 [만든 뒤에 바꿀 수 없으므로](https://core.telegram.org/bots/features#creating-a-new-bot) 무작위 글자를 넣는다 (`bot`으로 끝나야 한다). 무작위 글자는 `python3 -c "import secrets;print(secrets.token_hex(6))"`로 만들 수 있다.
2. 새 봇에게 아무 메시지나 보낸 뒤 chat_id를 확인한다. 토큰은 화면에 보이지 않게 입력받고 저장하지 않는다.

```bash
python3 scripts/telegram_chat_id.py
```

**토큰은 터미널, GitHub Secrets, 봇 설정 파일에만 입력한다.** 채팅이나 노트에 적지 않는다. 유출됐거나 잃어버렸으면 BotFather의 `/token`으로 새로 발급하고, 등록해 둔 곳(GitHub Secrets, 봇 설정 파일)을 모두 바꾼다.

### 알림

GitHub Actions가 예약 시각에 보낸다. 복습 봇을 쓰지 않아도 된다.

1. 내 GitHub 저장소의 Settings → Secrets and variables → Actions에 `TELEGRAM_BOT_TOKEN`과 `TELEGRAM_CHAT_ID`를 등록한다.
2. Actions 탭에서 "복습 알림"을 `test`를 켜고 실행해 메시지가 오는지 확인한다.

| 알림 | 기본 예약 시각 (KST) | 워크플로우 | 보낼 것이 없으면 |
|---|---|---|---|
| 복습 대상 | 매일 03:07 | `review-reminder.yml` | 보내지 않음 |
| 버전 변경 | 매주 월요일 09:00 | `version-check.yml` | 보내지 않음 |

**알림은 예약 시각보다 몇 시간 늦게 올 수 있다.** GitHub Actions의 실행 요청이 몰리면 예약 실행이 지연되고(특히 매시 정각), 부하가 아주 높으면 일부 실행이 누락될 수도 있다 ([GitHub 공식문서: schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)). 복습 알림은 지연을 감안해 이른 시각에 예약해 두었다.

- 시각은 워크플로우 파일의 `cron`(UTC)을 고쳐 바꾼다.
- 공개 저장소는 60일 동안 활동이 없으면 예약 실행이 자동으로 꺼진다.
- 알림을 쓰지 않으면 Actions 탭에서 두 워크플로우를 Disable한다. Secrets 없이 켜 두면 보낼 것이 있는 날마다 실패로 표시된다.

### 복습 봇

봇이 실행되는 동안 텔레그램에서 퀴즈를 풀 수 있다. 내 컴퓨터에서 실행하며 GitHub Actions와 Secrets는 쓰지 않는다. 토큰은 아래 실행 방법에서 따로 입력한다.

- 명령: `복습 시작`, `오답노트`, `상태`, `중단`. 입력창의 `/` 메뉴에서도 고를 수 있다.
- 객관식은 버튼, 주관식은 답장으로 푼다.
- 채점 결과를 확인하고 **"기록하기"를 눌러야** 노트에 반영되고 GitHub에 올라간다.
- Claude 호출은 구독 한도를 쓴다. 모델과 추론 수준은 `.claude/agents/callimachus-quiz.md`에서 바꾼다.
- **봇은 한 곳에서만** 실행한다.

실행 방법은 두 가지다.

| 방식 | 내 파일 접근 | 쓰는 경우 |
|---|---|---|
| 도커 (권장) | 내 컴퓨터의 폴더를 연결하지 않음 | 계속 켜 둘 때 |
| 직접 실행 | 내 계정 권한으로 접근 가능 | 잠깐 써 볼 때 |

### 도커로 실행

레포는 컨테이너가 GitHub에서 따로 받는다.

1. 컨테이너 전용 토큰을 만든다.
   - GitHub: [세분화 토큰](https://github.com/settings/personal-access-tokens/new). 대상은 내 지식 창고 레포만, 권한은 **Contents: Read and write**만.
   - Claude: 터미널에서 `claude setup-token` ([인증 문서](https://code.claude.com/docs/en/authentication)). 1년짜리이며 구독 한도를 쓴다.
   - 텔레그램: 봇 토큰과 chat_id.
2. 설정 파일을 만든다. `~/.config/callimachus/docker.env`에 본인만 읽을 수 있게 저장한다 (암호화하지 않는다).

```bash
python3 docker/setup.py
```

3. Docker를 실행한 뒤 빌드하고 시작한다.

```bash
docker compose -f docker/compose.yaml up -d --build
```

| 하고 싶은 일 | 명령 (`docker compose -f docker/compose.yaml` 뒤에) |
|---|---|
| 상태 확인 | `ps` |
| 로그 보기 | `logs --tail 30` |
| 코드 변경 반영 | `restart` (시작할 때 GitHub에서 받는다) |
| Claude Code·이미지 갱신 | `build --pull --no-cache` 다음 `up -d` |
| 끄기 | `down` |
| 컨테이너 데이터까지 삭제 | `down --volumes` |

- Docker가 실행 중일 때만 동작한다. 로그인할 때 Docker Desktop이 시작되도록 설정한다.
- **컨테이너는 잠자기를 막지 못한다.** 컴퓨터가 잠들면 멈춘다. 필요하면 시스템 설정에서 자동 잠자기를 끈다.
- 컨테이너는 관리자 권한 없이, 읽기 전용 파일시스템으로 실행하고 추가 권한을 모두 제거한다.
- **남는 위험:** 컨테이너가 침해되면 그 안의 토큰 세 개(GitHub, 텔레그램, Claude)가 노출될 수 있다. 네트워크는 제한하지 않는다. 의심되면 세 토큰을 모두 폐기하고 새로 만든다.
- 설정 파일의 값은 `docker inspect`로 볼 수 있다. 이 컴퓨터에서 Docker를 쓸 수 있는 사람에게는 보이는 것으로 생각한다.
- Claude Code 설치에서 서명 키 확인이 실패하면 [설치 문서](https://code.claude.com/docs/en/setup)에서 지문이 바뀌었는지 확인한 뒤 `docker/Dockerfile`을 고친다.

### 직접 실행

1. 터미널의 Claude Code 로그인을 확인한다: `claude auth status --text`. 만료됐으면 `claude auth login`.
2. 실행한다. 저장해 둔 값이 없으면 봇 토큰과 chat_id를 묻는다.

```bash
python3 scripts/bot.py
```

- 매번 입력하지 않으려면 `python3 scripts/bot.py --setup`으로 저장한다. 볼트 밖의 `~/.config/callimachus/bot_secrets.json`에 본인만 읽을 수 있게 저장하며 암호화하지 않는다. `--forget`으로 지운다.
- 같은 컴퓨터의 터미널 작업(동기화, 복습 기록)과는 잠금으로 겹치지 않게 한다. 커밋하지 않은 변경이 있는 노트는 기록하지 않는다. 노트를 작성·수정하는 중에는 그 노트의 복습을 기록하지 않는 것이 안전하다.
- 실행되는 동안 가만히 둬서 생기는 잠자기를 막는다 (macOS `caffeinate`, Windows [SetThreadExecutionState](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate)). 직접 잠자기를 선택하거나 덮개를 닫거나 종료하면 봇도 멈춘다.

### 오류 알림

봇이 꺼진 동안 보낸 메시지는 24시간 안에 다시 켜지면 처리된다. 다음은 텔레그램으로 알린다 (같은 문제는 하루 한 번).

- Claude 로그인 만료와 3일 이내 만료, 장기 토큰 만료 임박
- 같은 봇의 중복 실행, 예상하지 못한 오류, 비정상 종료 후 재시작

컴퓨터가 꺼져 있거나 인터넷이 끊기면 알릴 수 없다.

### 나만 쓰기

텔레그램 봇을 비공개로 만드는 설정은 없다. 사용자 이름을 아는 사람은 봇에게 말을 걸 수 있다. 대신 아래처럼 줄인다 ([Bot Features](https://core.telegram.org/bots/features), [Bot API](https://core.telegram.org/bots/api)).

- 설정한 chat_id의 개인 대화만 처리하고, 나머지에는 응답하지 않는다.
- `/` 메뉴를 내 대화에만 등록한다.
- 시작할 때 그룹 초대를 막고([setMySettings](https://core.telegram.org/bots/api#setmysettings)), 설명([setMyDescription](https://core.telegram.org/bots/api#setmydescription))과 짧은 소개([setMyShortDescription](https://core.telegram.org/bots/api#setmyshortdescription))를 비운다. 그룹 초대를 막지 못하면 로그에 알린다. 그때는 BotFather에서 `/setjoingroups` → `Disable`로 바꾼다.

## 템플릿 업데이트 받기

이 템플릿은 시작점만 제공한다. 이후 개선된 내용이 필요하면 git으로 직접 합친다.

```bash
git remote add template https://github.com/dowonwang/callimachus-template.git
```

```bash
git fetch template
```

```bash
git merge --allow-unrelated-histories template/main
```

- "Use this template"으로 만든 저장소는 템플릿과 이력이 이어져 있지 않아 처음 한 번은 `--allow-unrelated-histories`가 필요하다. 이때 템플릿이 바꾼 파일은 직접 고치지 않았어도 충돌로 표시될 수 있다. 다음부터는 `git merge template/main`만 쓴다.
- 합친 뒤 `python3 scripts/selftest.py`로 확인하고 올린다. 도커 봇을 쓰면 다시 시작한다.

## 스크립트

모두 Python 표준 라이브러리만 쓴다. 각 파일 맨 위에 사용법이 있다. `scripts/` 밖의 파일은 경로를 적었다. 표는 주로 부르는 곳 순서이며, 여러 곳에서 쓰면 괄호에 함께 적었다.

| 파일 | 하는 일 | 주로 부르는 곳 |
|---|---|---|
| `install.py` | 전역 스킬·에이전트 설치와 제거 | 직접 실행 |
| `selftest.py` | 임시 폴더에서 동작 검사 | 직접 실행 |
| `telegram_chat_id.py` | 내 chat_id 확인 | 직접 실행 |
| `bot.py` | 텔레그램에서 복습 진행 (명령, 버튼, 진행 상태) | 직접 실행 |
| `docker/setup.py` | 도커 봇의 설정 파일 만들기 | 직접 실행 |
| `docker/entrypoint.py` | 컨테이너에서 레포를 받아 봇 실행 | 도커 |
| `headless.py` | `claude -p`로 출제·채점 (스크립트 중 Claude 호출은 여기뿐이며 볼트는 읽기만) | 봇 |
| `quiz_log.py` | 채점 결과를 노트와 퀴즈 파일에 기록 | 봇 |
| `sync.py` | GitHub 받기, 지정한 파일만 점검 후 올리기 | 스킬 (봇) |
| `due.py` | 오늘 복습 대상과 오답 포인트가 있는 노트 추출 | 스킬 (봇, 알림) |
| `srs.py` | 이해도·복습 간격 계산과 기록 | 스킬 (봇) |
| `check.py` | 속성·위치·링크·섹션 점검 | 스킬 (동기화) |
| `notify.py` | 복습 대상을 텔레그램으로 발송 | GitHub Actions |
| `check_versions.py` | 노트의 기준 버전과 최신 버전 비교 (`version_sources.json`) | GitHub Actions (스킬) |
| `vault.py` | 볼트 위치, 설정, 노트·퀴즈 경로, 오늘 날짜 | 다른 스크립트 |
| `lock.py` | 봇과 터미널의 동시 쓰기 방지 | 다른 스크립트 |
| `bot_runtime.py` | 토큰 보관, 중복 실행·잠자기 방지 | 다른 스크립트 |
| `fm.py` | 노트 속성(frontmatter) 읽기·쓰기 | 다른 스크립트 |

## 확인한 환경

| 항목 | 확인함 | 미검증 |
|---|---|---|
| 컴퓨터 (쓰기·읽기) | macOS | Windows. Linux는 대상이 아님 |
| 모바일 (읽기) | Android 스마트폰 | iOS, iPadOS, Android 태블릿 |
| 텔레그램 봇 | macOS의 직접 실행과 도커 (arm64) | Windows, x64 |
