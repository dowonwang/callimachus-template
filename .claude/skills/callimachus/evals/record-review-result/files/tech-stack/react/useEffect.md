---
title: useEffect
aliases: [useEffect 훅]
categories: [tech-stack]
topic: react
tags: [hooks, side-effect]
versions: [react@19.2]
docs_checked: 2026-11-18
created: 2026-11-18
updated: 2026-11-18
status: learning
understanding: 3
review_count: 2
interval: 3
last_reviewed: 2026-11-22
next_review: 2026-11-25
last_score: 0.6
sources:
  - https://react.dev/reference/react/useEffect
quiz: "[[_quiz/tech-stack/react/useEffect.quiz]]"
---

# useEffect

> 렌더링 결과가 화면에 반영된 뒤, 컴포넌트를 외부 시스템과 동기화하는 React 훅.

## 핵심 개념
- 렌더는 순수해야 하므로 외부 시스템 연동은 커밋 이후로 미룬다
- 구성: setup 함수, 선택적 cleanup 함수, 의존성 배열
- 의존성 비교는 `Object.is`로 한다

## 동작 원리
1. 렌더 → 커밋 → 페인트 후 setup 실행
2. 의존성이 바뀌면 이전 값으로 cleanup → 새 값으로 setup
3. 언마운트 시 cleanup
4. StrictMode 개발 환경에서는 setup→cleanup→setup을 한 번 더 실행해 cleanup 누락을 드러낸다

## 주의점·흔한 실수
### 의존성 누락으로 오래된 값 읽기 (stale closure)

#### Bad
```jsx
useEffect(() => { const id = setInterval(() => setCount(count + 1), 1000); return () => clearInterval(id); }, []);
```

#### Good
```jsx
useEffect(() => { const id = setInterval(() => setCount(c => c + 1), 1000); return () => clearInterval(id); }, []);
```

setup 함수는 그 렌더의 `count`를 클로저로 붙잡는다. 빈 배열이면 최초 값에 고정된다.

## 연관 개념
- [[useLayoutEffect]] — 페인트 전에 동기 실행

## 버전 변경 이력
| 버전 | 변경 요약 | 반영일 |
|---|---|---|
| react@19.2 | 최초 작성 | 2026-11-18 |

## 참고
- [useEffect – React](https://react.dev/reference/react/useEffect)
