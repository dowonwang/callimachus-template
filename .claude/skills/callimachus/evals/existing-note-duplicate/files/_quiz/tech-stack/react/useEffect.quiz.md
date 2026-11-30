---
note: "[[tech-stack/react/useEffect]]"
weak_points:
  - 클린업 실행 시점
  - stale closure
weak_count: 2
---

# useEffect — 퀴즈 기록

## 오답 포인트

### 미해결

#### 클린업 실행 시점
- 오답 1회 · 연속 정답 1/2 · 처음 2026-11-19
- 잘못 이해한 것: cleanup이 언마운트 때만 실행된다고 생각함
- 올바른 이해: 의존성이 바뀌어 effect가 다시 실행되기 직전에도 이전 값으로 실행된다 → [[tech-stack/react/useEffect#동작 원리]]

#### stale closure
- 오답 1회 · 연속 정답 0/2 · 처음 2026-11-22
- 잘못 이해한 것: 빈 의존성 배열이어도 effect 안에서 최신 state를 읽는다고 생각함
- 올바른 이해: setup 함수가 최초 렌더의 값을 클로저로 붙잡는다 → [[tech-stack/react/useEffect#주의점·흔한 실수]]

### 해결됨

## 회차 기록

### 2026-11-22 · 3/5 (0.6) · 이해도 2→3

#### 정답
- Q1 (객관식) cleanup이 실행되는 시점 고르기
- Q2 (객관식) 의존성 비교 방식
- Q4 (객관식) useEffect 실행 시점(페인트 전/후)

#### 오답
- Q3 (주관식) setInterval + 빈 배열에서 count가 안 오르는 이유 — 클로저 개념 없음
- Q5 (주관식) StrictMode에서 effect가 두 번 도는 이유 — 버그라고 답함

### 2026-11-19 · 2/5 (0.4) · 이해도 0→2

#### 정답
- Q1 (객관식) 의존성 배열 생략 시 동작
- Q3 (주관식) useEffect가 필요한 이유

#### 오답
- Q2 (객관식) cleanup 실행 시점 — 언마운트 때만이라고 답함
- Q4 (객관식) 의존성 비교 방식
- Q5 (주관식) 이벤트 핸들러와 effect의 차이
