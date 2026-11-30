---
title: CORS
aliases: [교차 출처 리소스 공유, Cross-Origin Resource Sharing]
categories: [network]
topic: http
tags: [browser, header]
versions: []
docs_checked: 2026-11-20
created: 2026-11-20
updated: 2026-11-20
status: new
understanding: 0
review_count: 0
interval: 0
last_reviewed:
next_review: 2026-11-21
last_score:
sources:
  - https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS
quiz: "[[_quiz/network/http/CORS.quiz]]"
---

# CORS

> 브라우저의 동일 출처 정책(SOP)을 서버가 HTTP 헤더로 완화해, 다른 출처의 리소스 접근을 허용하는 메커니즘.

## 핵심 개념
- 브라우저는 기본적으로 다른 출처로의 스크립트 요청 응답을 읽지 못하게 막는다 (SOP)
- 서버가 `Access-Control-Allow-Origin` 등으로 허용 범위를 밝힌다

## 동작 원리
1. 단순 요청은 바로 보내고 응답 헤더로 허용 여부 판단
2. 그 외 요청은 `OPTIONS` [[preflight-request]]로 먼저 확인

## 주의점·흔한 실수
### 서버 간 요청에도 CORS가 적용된다고 생각하기

#### Bad
백엔드에서 외부 API 호출이 실패하자 CORS 헤더를 추가함

#### Good
CORS는 브라우저가 강제하는 정책이라 서버 간 요청과 무관하다 — 다른 원인을 찾는다

## 연관 개념
- [[preflight-request]] — 비단순 요청 전에 보내는 확인 요청

## 참고
- [Cross-Origin Resource Sharing (CORS) – MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
