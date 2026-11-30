"""컨테이너가 시작될 때: git 인증 설정 → 레포 받기 → 봇 실행.

GitHub 토큰은 파일에 쓰지 않는다. git이 물을 때 환경 변수에서 읽어 github.com에만 준다.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

REQUIRED = ("CALLIMACHUS_REPO", "GITHUB_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
            "CLAUDE_CODE_OAUTH_TOKEN", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL")
HELPER = ('!f() { test "$1" = get || return 0; echo username=x-access-token; '
          'echo "password=$GITHUB_TOKEN"; }; f')


def git(*args, check=True):
    return subprocess.run(["git", *args], check=check, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def prepare(data):
    """레포 복제본의 경로를 돌려준다."""
    missing = [name for name in REQUIRED if not os.environ.get(name, "").strip()]
    if missing:
        sys.exit("설정 값이 없어요: " + ", ".join(missing) + "\n내 컴퓨터에서 docker/setup.py를 다시 실행하세요.")
    Path(os.environ["HOME"]).mkdir(parents=True, exist_ok=True)
    git("config", "--global", "credential.https://github.com.helper", HELPER)
    git("config", "--global", "user.name", os.environ["GIT_AUTHOR_NAME"])
    git("config", "--global", "user.email", os.environ["GIT_AUTHOR_EMAIL"])

    vault = Path(data) / "vault"
    if not (vault / ".git").is_dir():
        if vault.exists():
            shutil.rmtree(vault)  # 받다가 멈춘 흔적
        print("레포를 받는 중이에요.", flush=True)
        git("clone", "--quiet", os.environ["CALLIMACHUS_REPO"], str(vault))
    else:
        # 이 볼륨은 봇 하나만 쓰므로 시작 시점에 남아 있는 잠금은 중단된 실행의 것이다
        lock = vault / ".git" / "callimachus.lock"
        if lock.exists():
            lock.unlink()
        if git("-C", str(vault), "pull", "--ff-only", "--quiet", check=False).returncode != 0:
            print("시작할 때 최신 내용을 받지 못했어요. 받아 둔 코드로 실행해요.", flush=True)
    return vault


def main():
    vault = prepare(os.environ.get("CALLIMACHUS_DATA", "/data"))
    os.execv(sys.executable, [sys.executable, str(vault / "scripts" / "bot.py")])


if __name__ == "__main__":
    main()
