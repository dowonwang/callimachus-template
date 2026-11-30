#!/usr/bin/env bash
# 볼트 뼈대(폴더·템플릿·인덱스·스크립트)만 현재 폴더에 만든 뒤, 이 케이스의 files/ 를 덮어쓴다.
# 실제 노트와 퀴즈 기록은 복사하지 않는다. 섞이면 테스트 결과가 볼트 상태에 따라 달라진다.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
vault="$(cd "$here/../../../../.." && pwd)"
mkdir -p cs network os database security language tech-stack infra software-engineering _inbox _quiz
rsync -a --exclude __pycache__ "$vault/_templates" "$vault/_index" "$vault/scripts" ./
cp "$vault/DESIGN.md" "$vault/.gitignore" "$vault/callimachus.json" ./
mkdir -p .obsidian
for f in app.json types.json templates.json; do cp "$vault/.obsidian/$f" .obsidian/; done
# 에이전트가 읽는 참고 문서와 정의 (evals는 제외)
mkdir -p .claude/skills
rsync -a --exclude evals --exclude __pycache__ "$vault/.claude/agents" ./.claude/
rsync -a --exclude evals --exclude __pycache__ "$vault/.claude/skills/callimachus" ./.claude/skills/
if [ -d "$here/files" ]; then cp -R "$here/files/." .; fi
