---
title: Preflight request
aliases: [프리플라이트 요청]
categories: [network, security]
topic: http
tags: [browser]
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
  - https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request
quiz: "[[_quiz/network/http/preflight-request.quiz]]"
---

# Preflight request

> [[CORS]]에서 비단순 요청을 보내기 전에 브라우저가 OPTIONS로 서버 허용 여부를 먼저 묻는 요청.

## 핵심 개념
- `Access-Control-Request-Method`, `Access-Control-Request-Headers` 헤더를 담아 보낸다

## 동작 원리
1. 브라우저가 OPTIONS 요청 전송
2. 서버가 허용 헤더로 응답하면 본 요청 전송

## 주의점·흔한 실수
### OPTIONS 라우트를 막아 두기

#### Bad
인증 미들웨어가 OPTIONS까지 401로 막음

#### Good
OPTIONS는 인증 전에 허용 헤더로 응답

## 연관 개념
- [[CORS]] — 프리플라이트가 속한 메커니즘

## 참고
- [Preflight request – MDN](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request)
