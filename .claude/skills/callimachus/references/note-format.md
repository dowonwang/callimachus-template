# 노트 형식

## 목차
1. 속성 (frontmatter)
2. 본문 섹션
3. 출처 규칙
4. 버전 표기
5. 완성 예시

---

## 1. 속성

새 노트는 아래 순서와 이름을 그대로 쓴다. 스크립트와 Bases 인덱스가 이 이름을 읽는다.

```yaml
---
title: useEffect                    # 사람이 읽는 이름 (한글 가능)
aliases: [useEffect 훅]             # 다른 이름·한글 검색어
categories: [tech-stack]            # 첫 값 = 주 카테고리 = 폴더. 보조는 최대 2개
topic: react                        # 소분류 폴더명
tags: [hooks, side-effect]          # 폴더와 무관한 키워드 (카테고리·topic 중복 X)
versions: [react@19.2]              # language·tech-stack·infra만. 이론 노트는 []
docs_checked: 2026-11-26            # 공식문서와 대조한 날. 미확인이면 비움
created: 2026-11-26
updated: 2026-11-26                 # 본문을 고칠 때마다 갱신
status: new                         # new | learning | mastered — srs.py가 관리
understanding: 0                    # 0=미평가, 1~5 — srs.py가 관리
review_count: 0                     # srs.py가 관리
interval: 0                         # srs.py가 관리
last_reviewed:                      # srs.py가 관리
next_review: 2026-11-27             # 새 노트는 생성일 + 1일
last_score:                         # srs.py가 관리
sources:                            # 실제로 연 자료 URL, 공식문서 먼저
  - https://react.dev/reference/react/useEffect
quiz: "[[_quiz/tech-stack/react/useEffect.quiz]]"
---
```

위 예시의 주석(`# ...`)은 설명용이다. 실제 노트에는 쓰지 않는다.

복습 관련 속성(`status`~`last_score`)은 새 노트일 때 위 초기값으로 두고, 그 뒤로는 손으로 고치지 않는다. 바꾸는 건 `scripts/srs.py`만 한다.

## 2. 본문 섹션

`_templates/note.md`가 기준이다. `##` 섹션은 아래 이름과 순서만 쓰고 새로 만들지 않는다. 더 나눌 내용은 해당 섹션 안에서 `###`로 나눈다. `주의점·흔한 실수` 안의 `###`는 모두 실수 항목이라 Bad/Good이 있어야 하므로 요약 항목을 두지 않는다. `scripts/check.py`가 이 형식을 검사한다.

```markdown
# <title>

> <한 줄 요약>

## 핵심 개념
## 동작 원리
## 예제
## 주의점·흔한 실수
## 연관 개념
## 버전 변경 이력      ← versions가 있는 노트만
## 참고
```

| 섹션 | 쓰는 법 | 필수 |
|---|---|---|
| 한 줄 요약 | H1 바로 아래 인용문 한 문장. 텔레그램 알림과 복습 목록에 그대로 나간다. "무엇을 / 왜" 중심으로 쓴다 | 필수 |
| 핵심 개념 | 정의, **존재 이유(해결하는 문제)**, 핵심 용어. 짧은 불릿 위주 | 필수 |
| 동작 원리 | 내부 동작을 순서대로. 흐름이 복잡하면 mermaid 다이어그램 | 필수 |
| 예제 | 공식문서 예제를 바탕으로 한 최소 실행 코드(언어 태그 필수). 코드가 없는 개념은 구체적인 시나리오로 대체하고, 그것도 의미 없으면 섹션을 뺀다 | 선택 |
| 주의점·흔한 실수 | 항목마다 `### 이름` 아래 `#### Bad`(잘못된 예) → `#### Good`(올바른 예) → 이유 한 줄. 코드가 없는 개념은 Bad/Good 시나리오로 쓴다 | 필수, 항목마다 예제 필수 |
| 연관 개념 | `- [[basename]] — 관계 한 줄`. 비교 대상, 선행 개념, 원인이 되는 개념 위주. 아직 없는 노트로 가는 링크도 괜찮다 (Obsidian에서 "작성 예정"으로 보인다) | 필수 |
| 버전 변경 이력 | `\| 버전 \| 변경 요약 \| 반영일 \|` 표. 처음 쓸 땐 `\| react@19.2 \| 최초 작성 \| 2026-11-26 \|` | versions 있을 때 필수 |
| 참고 | 실제로 연 공식문서를 `- [문서 제목](URL)`로 나열 | 필수 |

작성 원칙:
- 본문은 한국어로 쓴다. 기술 용어는 영어 원문을 쓴다 (예: "의존성 배열(dependency array)"처럼 처음 한 번 병기해도 좋다).
- 개념 하나에 집중한다. 하위 개념이 길어지면 별도 노트로 빼고 링크한다.
- 버전에 따라 동작이 다른 부분은 그 문장에 `(v18 이하: …)`처럼 적는다. 기준 버전 자체는 본문이 아니라 `versions` 속성에만 둔다.
- 퀴즈는 노트에 넣지 않는다 (`_quiz/`에 따로 있다).
- **문서에는 이모지를 쓰지 않는다.** 구분은 `Bad`/`Good` 같은 문구와 제목 구역으로 한다. 이모지는 검색·복사·텍스트 비교 때 잡음이 되고, 사용자가 문구 기반 정리를 원한다.

주의점 형식:

````markdown
### 파생 상태를 effect로 계산하기

#### Bad
```jsx
const [fullName, setFullName] = useState('');
useEffect(() => { setFullName(first + ' ' + last); }, [first, last]);
```

#### Good
```jsx
const fullName = first + ' ' + last;
```

렌더가 한 번 더 일어나고 상태가 잠깐 어긋난다. 렌더 중에 계산할 수 있는 값은 state로 두지 않는다.
````

## 3. 출처 규칙

**출처에서 확인하지 못한 내용은 절대 쓰지 않는다.** 노트의 모든 설명·예제·명령어는 이번에 실제로 열어 본 자료에 근거가 있어야 한다. "널리 알려진 내용"이라는 이유는 근거가 아니다. 근거를 못 찾으면 그 문장이나 예제를 빼고, 무엇을 뺐는지 사용자에게 알린다. 예제 코드는 출처의 예제를 바탕으로 하며, Bad/Good 예제도 출처가 설명하는 문제와 해법만 담는다.

개념, 설명, 예제는 **공식문서를 기준**으로 쓴다. 공식문서 기준 문장에는 인라인 출처를 달지 않는다. 대신 `참고` 섹션과 `sources`에 그 문서를 올린다. 독자는 "링크 없는 문장 = 공식문서 기준"으로 읽는다.

공식문서에 없는 내용(블로그, 발표, 이슈 스레드, Stack Overflow 등)을 쓰면 그 **문장 끝에** 출처를 단다.

```markdown
StrictMode의 이중 실행은 프로덕션 빌드에서는 일어나지 않는다. ([React GitHub 이슈 #24502](https://github.com/facebook/react/issues/24502))
```

카테고리별 "공식문서":

| 카테고리 | 공식으로 보는 자료 |
|---|---|
| tech-stack, language, infra, database | 각 기술의 공식 레퍼런스·가이드·릴리스 노트 (react.dev, docs.python.org, kubernetes.io, postgresql.org/docs …) |
| network | RFC(IETF), MDN Web Docs |
| security | OWASP, RFC, NIST |
| os | man page, 커널 문서(kernel.org), OS 벤더 공식 문서 |
| cs, software-engineering | 표준·원저자 자료: 표준 교재, 원 논문, GoF, 개념 제안자 본인의 글(예: martinfowler.com) |

- 온라인에서 확인할 수 없는 교재는 `CLRS 4판 6장`처럼 책 이름과 장으로 표기한다.
- **실제로 열어서 확인한 URL만** 쓴다. 기억에 의존해 URL을 지어내면 깨진 링크나 엉뚱한 출처가 남는다. 확인을 못 했으면 출처를 빼고 사용자에게 알린다.

## 4. 버전 표기

`versions` 항목 형식: `이름@major.minor`. 모두 소문자다.

- 이름: npm 패키지는 npm 이름(`react`, `next`, `typescript`), PyPI 패키지는 PyPI 이름(`django`, `fastapi`), 언어·런타임·플랫폼은 흔히 쓰는 slug(`python`, `nodejs`, `java`, `kubernetes`, `postgresql`, `spring-boot`, `docker`)를 쓴다.
- 버전: 공식문서가 현재 설명하는 안정 버전의 major.minor. patch는 생략한다. 주간 버전 점검은 minor 이상의 변경만 본다.
- 여러 기술이 얽힌 노트는 모두 적는다: `[next@16.0, react@19.2]`
- 이론 노트(cs, network, os 대부분, security 개념)는 `versions: []`.
- 이름은 `scripts/version_sources.json`에 등록된 것을 쓴다. 주간 버전 점검은 등록된 이름만 조회한다. 새 기술이면 출처(`npm`, `pypi`, `maven`은 `group:artifact`, `endoflife`)를 추가하고 `python3 scripts/check_versions.py --verify-sources`로 공식 패키지가 맞는지, 조회되는지 확인한다. 알맞은 출처가 없으면 등록하지 말고 사용자에게 알린다.

## 5. 완성 예시 (요약형)

````markdown
---
title: useEffect
aliases: [useEffect 훅, 이펙트 훅]
categories: [tech-stack]
topic: react
tags: [hooks, side-effect]
versions: [react@19.2]
docs_checked: 2026-11-26
created: 2026-11-26
updated: 2026-11-26
status: new
understanding: 0
review_count: 0
interval: 0
last_reviewed:
next_review: 2026-11-27
last_score:
sources:
  - https://react.dev/reference/react/useEffect
  - https://react.dev/learn/synchronizing-with-effects
quiz: "[[_quiz/tech-stack/react/useEffect.quiz]]"
---

# useEffect

> 렌더링 결과가 화면에 반영된 뒤, 컴포넌트를 외부 시스템과 동기화하는 React 훅.

## 핵심 개념
- React 컴포넌트는 렌더 중에 순수해야 한다. 네트워크·구독·DOM 조작 같은 외부 시스템 연동은 렌더 밖에서 해야 한다
- useEffect는 이런 작업을 커밋 이후로 미루는 탈출구다
- 구성: setup 함수, 선택적 cleanup 함수, 의존성 배열

## 동작 원리
1. 렌더 → 커밋(DOM 반영) → 페인트
2. 페인트 후 setup 실행
3. 의존성이 바뀌어 다시 렌더되면: 이전 값으로 cleanup → 새 값으로 setup
4. 언마운트 시 cleanup

## 예제
```jsx
useEffect(() => {
  const connection = createConnection(serverUrl, roomId);
  connection.connect();
  return () => connection.disconnect();
}, [serverUrl, roomId]);
```

## 주의점·흔한 실수
### 의존성 누락으로 오래된 값 읽기

#### Bad
…

#### Good
…

(이유)

## 연관 개념
- [[useLayoutEffect]] — 페인트 **전에** 동기 실행
- [[closure]] — 의존성 누락 시 오래된 값을 읽는 원인

## 버전 변경 이력
| 버전 | 변경 요약 | 반영일 |
|---|---|---|
| react@19.2 | 최초 작성 | 2026-11-26 |

## 참고
- [useEffect – React](https://react.dev/reference/react/useEffect)
- [Synchronizing with Effects – React](https://react.dev/learn/synchronizing-with-effects)
````
