# 텔레그램 복습 봇 컨테이너. 코드와 노트는 이미지에 넣지 않고, 시작할 때 GitHub에서 볼륨으로 받는다.
FROM python:3.12-slim

# Claude Code는 서명된 공식 apt 저장소에서 설치한다: https://code.claude.com/docs/en/setup
# 지문은 문서에 적힌 값이다. 받은 키의 지문이 이 하나뿐이어야 하며, 다르면 빌드가 실패한다.
# 실패하면 문서에서 값이 바뀌었는지 직접 확인한다 (내려받은 키에서 값을 읽어 넣으면 검증이 되지 않는다).
ARG CLAUDE_KEY_FINGERPRINT=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git gnupg \
 && install -d -m 0755 /etc/apt/keyrings \
 && curl -fsSL https://downloads.claude.ai/keys/claude-code.asc -o /etc/apt/keyrings/claude-code.asc \
 && test "$(gpg --show-keys --with-colons /etc/apt/keyrings/claude-code.asc | awk -F: '$1=="pub"{p=1} $1=="fpr" && p{print $10; p=0}')" = "$CLAUDE_KEY_FINGERPRINT" \
 && echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/stable stable main" > /etc/apt/sources.list.d/claude-code.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends claude-code \
 && apt-get purge -y --auto-remove curl gnupg \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --home-dir /data/home --no-create-home bot \
 && install -d -o bot -g bot /data

COPY --chmod=0755 entrypoint.py /usr/local/bin/entrypoint.py

ENV HOME=/data/home \
    CALLIMACHUS_DATA=/data \
    CALLIMACHUS_CONTAINER=1 \
    DISABLE_AUTOUPDATER=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER bot
WORKDIR /data
ENTRYPOINT ["python3", "/usr/local/bin/entrypoint.py"]
