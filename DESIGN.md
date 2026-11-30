# 설계

> 칼리마코스: 알렉산드리아 도서관의 목록(Pinakes)을 만든 사서. 이 볼트의 목표도 "분류가 먼저"다.

사용 방법은 [README.md](README.md)를 본다. 이 문서는 왜 이렇게 만들었는지, 바꿀 때 무엇을 함께 고쳐야 하는지 적는다.

## 전체 구조

```
callimachus/                  Obsidian 볼트 = GitHub private 레포
├── <category>/<topic>/<개념>.md          개념 1개 = 파일 1개
├── _quiz/<노트 경로>.quiz.md             노트별 퀴즈 기록·오답 포인트
├── _index/                               카테고리·복습 예정·오답노트 뷰 (Obsidian Bases)
├── _templates/                           노트·퀴즈 템플릿
├── _inbox/                               분류 보류
├── .claude/                              스킬과 서브에이전트
├── scripts/                              속성 처리, 복습 계산, 동기화, 알림, 봇
├── docker/                               봇을 컨테이너로 실행
└── .github/workflows/                    복습 알림, 버전 점검
```

## 원칙

| 항목 | 결정 |
|---|---|
| 쓰기 | Claude Code의 `/callimachus`(와 텔레그램 봇의 복습 기록)로만 한다. Obsidian은 읽기(pull) 전용 |
| 호출 | 스킬은 명시적으로 부를 때만 실행한다. 노트 작성·출제·기록은 서브에이전트가 맡아 다른 작업의 대화에 볼트 내용이 쌓이지 않게 한다 |
| 동기화 | 작업 전에 받고, 이번에 바꾼 파일만 점검 후 올린다. 충돌이면 멈추고 사람이 정한다 |
| 설정의 원본 | 시간대·하루 복습 수는 `callimachus.json`, 모델·추론 수준은 `.claude/agents/` |
| 경로·계정 | 코드에 고정하지 않는다 |

## 분류

| 폴더 (`categories` 값) | 범위 | 소분류 예시 |
|---|---|---|
| `cs` | 자료구조·알고리즘·컴퓨터구조·이론 | `data-structure/`, `algorithm/`, `computer-architecture/` |
| `network` | 네트워크 프로토콜·웹 통신 | `tcp-ip/`, `http/`, `dns/` |
| `os` | 운영체제 | `process/`, `memory/`, `file-system/` |
| `database` | DB 이론·SQL·NoSQL | `sql/`, `transaction/`, `index/`, `redis/` |
| `security` | 보안·암호화·인증 | `crypto/`, `auth/`, `web-security/` |
| `language` | 프로그래밍 언어 자체 | `javascript/`, `typescript/`, `python/`, `java/` |
| `tech-stack` | 프레임워크·라이브러리 | `react/`, `nextjs/`, `spring/` |
| `infra` | 배포·클라우드·DevOps | `docker/`, `kubernetes/`, `aws/`, `ci-cd/` |
| `software-engineering` | 설계·아키텍처·테스트·협업 | `design-pattern/`, `architecture/`, `testing/`, `git/` |

- 카테고리는 9개로 고정한다. 인덱스와 스크립트가 이 목록에 묶여 있다.
- 주 카테고리는 "이 개념을 처음 배울 때 펼칠 책"으로 정한다. 예: `useEffect` → `tech-stack/react/`, JS 클로저 → `language/javascript/`.
- 파일은 주 카테고리 폴더 한 곳에 두고 `categories` 속성에 전부 적는다. `_index/*.base`가 속성으로 모아 보여준다.
- 폴더명은 영문 소문자 kebab-case. 파일명은 개념 이름 그대로이며 공백 대신 `-`를 쓴다.
- 한 파일 = 한 개념. 길어지면 나눠서 `[[링크]]`로 잇는다.

## 노트

속성과 섹션의 정확한 형식은 `.claude/skills/callimachus/references/note-format.md`와 `_templates/note.md`가 원본이다.

- **기준 버전**은 본문에 고정해 쓰지 않고 `versions` 속성으로 관리한다. 주간 점검이 새 버전을 알린다.
- **출처:** 공식문서(분야에 따라 표준·원저자 자료)를 실제로 열어 확인한 내용만 쓴다. 공식문서에 없는 내용은 그 문장에 출처 링크를 단다.
- **주의점**은 `#### Bad` / `#### Good` 구역으로 잘못된 예와 올바른 예를 함께 적는다.
- 이모지를 쓰지 않는다. 구분은 문구와 제목으로 한다.
- 노트가 2개 이상 필요하면 `개념: 짧은 설명` 목록을 먼저 확인받고, 노트마다 서브에이전트 하나가 작성한다.

## 퀴즈와 오답노트

상세 규칙의 원본은 `.claude/skills/callimachus/references/review.md`다. 텔레그램 봇은 같은 규칙을 `scripts/quiz_log.py`로 구현하므로 규칙을 바꾸면 둘 다 고친다.

- 퀴즈는 노트와 분리해 `_quiz/`에 기록한다. 문제는 재사용하지 않고 현재 본문을 기준으로 새로 낸다.
- 부분 점수는 없다. 빠진 것이 있으면 오답이다.
- 오답은 문제가 아니라 **개념 포인트** 단위로 관리한다. 서로 다른 회차에서 2번 연속 맞히면 해결로 옮기고, 다시 틀리면 되돌린다.
- 일반 복습에도 미해결 포인트를 최소 1문제 넣는다.

## 이해도와 복습 간격

구현은 `scripts/srs.py`다.

| 정답률 | 이해도 | 다음 간격(일) |
|---|---|---|
| 40% 미만 | 1 | 1 (간격 초기화) |
| 40% 이상 | 2 | 1 (간격 초기화) |
| 60% 이상 | 3 | max(2, 현재 × 1.5) |
| 80% 이상 | 4 | max(3, 현재 × 2.5) |
| 95% 이상 | 5 | max(5, 현재 × 3.5) |

- 간격이 60일 이상이고 이해도가 4 이상이면 `status: mastered`.
- 복습 우선순위: 연체 일수 → 미해결 포인트 있음 → 낮은 이해도 → 오래된 노트. 하루 개수는 `daily_limit`.
- 버전 업데이트로 내용이 바뀐 노트는 다음 날 복습에 올린다.

## 버전 추적

1. GitHub Actions가 매주 `versions`의 패키지 최신 버전을 조회한다 (npm, PyPI, Maven Central, endoflife.date). patch는 무시한다. LTS 기준인 노트는 새 LTS만 알린다.
2. 알림을 받으면 `/callimachus 버전 업데이트 해줘`로 반영한다. 자동으로 고치지 않는다.
3. 바뀐 자리에 `> [!changed]` 콜아웃과 버전 변경 이력을 남긴다.

## 텔레그램 봇

- 로컬에서 상주하며 출제·채점만 `claude -p`로 하고, 호출마다 새 세션이다.
- Claude 호출에는 읽기 도구만 준다. 파일 기록과 일정 계산은 스크립트가 한다.
- 허용한 chat_id의 개인 대화만 처리한다. 기록은 사용자가 확인한 뒤에만 한다.
- 계속 실행할 때는 내 컴퓨터의 폴더를 연결하지 않는 컨테이너를 쓴다.
