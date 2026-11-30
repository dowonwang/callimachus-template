# 분류 규칙

## 카테고리 9개

| 폴더 = `categories` 값 | 범위 | topic 예시 |
|---|---|---|
| `cs` | 자료구조, 알고리즘, 컴퓨터구조, 계산 이론 | `data-structure`, `algorithm`, `computer-architecture` |
| `network` | 프로토콜과 통신 동작 | `tcp-ip`, `http`, `dns`, `tls` |
| `os` | 운영체제가 관리하는 것 | `process`, `memory`, `file-system`, `concurrency` |
| `database` | DB 이론, SQL, 특정 DB 엔진 | `sql`, `transaction`, `index`, `postgresql`, `redis` |
| `security` | 공격·방어, 암호, 인증·인가 | `crypto`, `auth`, `web-security` |
| `language` | 언어 명세, 표준 라이브러리, 언어 런타임 동작 | `javascript`, `typescript`, `python`, `java` |
| `tech-stack` | 앱 코드에 들어가는 프레임워크·라이브러리·플랫폼 | `react`, `nextjs`, `spring-boot`, `nodejs` |
| `infra` | 배포·운영·클라우드·미들웨어 | `docker`, `kubernetes`, `aws`, `ci-cd`, `nginx`, `kafka` |
| `software-engineering` | 설계, 아키텍처, 테스트, 협업 도구 | `design-pattern`, `architecture`, `testing`, `git` |

## 주 카테고리 정하기

기준은 **"이 개념을 처음 배울 때 어떤 책을 펼치는가"**다. 주 카테고리가 파일 위치가 되고 `categories`의 첫 값이 된다. 다른 관점에서도 중요한 개념이면 보조 카테고리를 뒤에 붙인다. 보조 카테고리는 많아야 2개다. 전부 붙이면 인덱스가 의미를 잃는다.

헷갈리는 경계:

| 경계 | 규칙 | 예 |
|---|---|---|
| language ↔ tech-stack | 언어 자체(문법·표준 라이브러리·언어 런타임 동작)면 language, 그 위에 얹는 도구면 tech-stack | 클로저·이벤트 루프 → `language/javascript` / useEffect → `tech-stack/react` / Node.js 스트림 → `tech-stack/nodejs` |
| tech-stack ↔ infra | 앱 코드가 import하면 tech-stack, 앱 밖에서 돌리거나 배포하면 infra | Prisma → `tech-stack/prisma` (+database) / Nginx 리버스 프록시 → `infra/nginx` (+network) |
| network ↔ security | 프로토콜이 어떻게 동작하나면 network, 왜 안전한가·어떻게 공격받나면 security | TLS 핸드셰이크 → `network/tls` (+security) / CORS → `security/web-security` (+network) / XSS → `security/web-security` |
| cs ↔ os | 하드웨어·이론이면 cs, OS가 추상화·관리하는 것이면 os | CPU 캐시 → `cs/computer-architecture` / 가상 메모리 → `os/memory` (+cs) |
| database ↔ tech-stack | DB 엔진·쿼리·트랜잭션 이론이면 database, 앱 쪽 ORM·클라이언트면 tech-stack | 격리 수준 → `database/transaction` / JPA N+1 → `tech-stack/jpa` (+database) |
| security ↔ 기타 | 인증 방식 자체는 security, 특정 프레임워크의 인증 설정은 그 프레임워크 | JWT → `security/auth` / Spring Security 필터 체인 → `tech-stack/spring-security` (+security) |

정말 둘 중 하나로 정하기 어려우면 두 후보와 각각의 이유를 제시하고 사용자에게 고르게 한다. 그 외에는 직접 정하고 근거를 한 줄로 말한다.

## topic (소분류 폴더)

- 영문 소문자 kebab-case.
- 기술이면 그 기술의 정식 이름(`react`, `spring-boot`, `nextjs`), 이론이면 주제(`tcp-ip`, `transaction`, `sorting`)를 쓴다.
- 새로 만들기 전에 `ls <category>/`로 기존 topic을 보고 재사용한다. 비슷한 이름이 둘 생기면 분류가 흩어진다 (`js`와 `javascript`가 함께 있는 식).
- topic은 1단계만 쓴다. `tech-stack/react/hooks/useEffect.md`처럼 깊게 만들지 않는다. 묶음이 필요하면 태그를 쓴다.

## 파일명

- Windows에서 쓸 수 없는 문자(`< > : " \ | ? *`)는 넣지 않는다.
- 개념의 정식 영문 이름. 공백은 `-`로 바꾼다.
- 일반 개념은 소문자 kebab-case를 쓴다: `3-way-handshake.md`, `event-loop.md`, `isolation-level.md`
- 코드 식별자는 원래 표기를 쓴다: `useEffect.md`, `useState.md`. 점은 `-`로 바꾼다: `Promise.all` → `Promise-all.md`
- 약어는 대문자를 유지한다: `JWT.md`, `CORS.md`, `TLS-handshake.md`
- **볼트 전체에서 basename이 유일해야** 한다. Obsidian은 `[[이름]]`을 basename으로 찾기 때문이다. 겹치면 앞에 범위를 붙인다: `mysql-index.md`처럼.
- 한글 이름·검색어는 `title`과 `aliases`에 넣는다: `title: TLS 핸드셰이크`, `aliases: [TLS handshake, 티엘에스 핸드셰이크]`

## 재분류 체크리스트

1. `git mv <old>.md <new>.md`
2. `git mv _quiz/<old>.quiz.md _quiz/<new>.quiz.md` (없는 중간 폴더는 먼저 만든다)
3. 노트 속성: `categories`(첫 값=새 폴더), `topic`, `quiz: "[[_quiz/<new>.quiz]]"`
4. 퀴즈 속성: `note: "[[<new>]]"`
5. basename이 바뀌었으면: `grep -rl "\[\[<옛이름>" --include=*.md .`로 링크를 찾아 바꾸고, 옛 이름을 `aliases`에 추가
6. 비게 된 topic 폴더 삭제
7. `python3 scripts/check.py`
