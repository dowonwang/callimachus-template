"""도커 봇에 줄 설정 파일을 만든다. 내 컴퓨터에서 실행한다.

사용법: python3 docker/setup.py
볼트 밖의 ~/.config/callimachus/docker.env에 본인만 읽을 수 있게 저장한다 (암호화하지 않는다).
토큰은 화면에 보이지 않게 입력받는다. 이미 저장한 값은 Enter로 그대로 둔다.
"""
import datetime as dt
import getpass
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bot_runtime  # noqa: E402

ENV_FILE = Path(os.environ.get("CALLIMACHUS_ENV_FILE") or bot_runtime.CONFIG_DIR / "docker.env")


def read_env(path):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and not name.startswith("#"):
                values[name] = value.strip("'")
    return values


def write_env(path, values):
    for name, value in values.items():
        if any(c in value for c in "'\r\n"):
            sys.exit(f"{name} 값에는 작은따옴표와 줄바꿈을 쓸 수 없어요.")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    fd = os.open(str(tmp), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        for name, value in values.items():
            f.write(f"{name}='{value}'\n")  # 작은따옴표: compose가 $를 바꾸지 않는다
    os.replace(tmp, path)


def from_git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip()


def ask(label, current, secret=False):
    if secret:
        hint = " [저장된 값 유지: Enter]" if current else ""
        value = getpass.getpass(f"{label}{hint}: ")
    else:
        value = input(f"{label}{f' [{current}]' if current else ''}: ")
    return value.strip() or current or ""


def main():
    old = read_env(ENV_FILE)
    saved = bot_runtime.load_secrets()
    remote = from_git("remote", "get-url", "origin")
    values = {
        "CALLIMACHUS_REPO": ask("레포 주소 (https)", old.get("CALLIMACHUS_REPO") or remote),
        "GIT_AUTHOR_NAME": ask("커밋 작성자 이름", old.get("GIT_AUTHOR_NAME") or from_git("config", "user.name")),
        "GIT_AUTHOR_EMAIL": ask("커밋 작성자 이메일", old.get("GIT_AUTHOR_EMAIL") or from_git("config", "user.email")),
        "GITHUB_TOKEN": ask("GitHub 토큰 (이 레포의 Contents 읽기·쓰기만)", old.get("GITHUB_TOKEN"), secret=True),
        "TELEGRAM_BOT_TOKEN": ask("텔레그램 봇 토큰", old.get("TELEGRAM_BOT_TOKEN") or saved.get("telegram_token"),
                                  secret=True),
        "TELEGRAM_CHAT_ID": ask("chat_id", old.get("TELEGRAM_CHAT_ID") or str(saved.get("chat_id") or "")),
    }
    claude = ask("Claude 장기 토큰 (claude setup-token)", old.get("CLAUDE_CODE_OAUTH_TOKEN"), secret=True)
    values["CLAUDE_CODE_OAUTH_TOKEN"] = claude
    changed = claude != old.get("CLAUDE_CODE_OAUTH_TOKEN")
    values["CALLIMACHUS_CLAUDE_TOKEN_DATE"] = (
        dt.date.today().isoformat() if changed else old.get("CALLIMACHUS_CLAUDE_TOKEN_DATE", ""))

    empty = [name for name, value in values.items() if not value]
    if empty:
        sys.exit("값이 비어 있어 저장하지 않았어요: " + ", ".join(empty))
    if not values["CALLIMACHUS_REPO"].startswith("https://github.com/"):
        sys.exit("레포 주소는 https://github.com/... 형식이어야 해요 (토큰은 이 주소에만 사용해요).")
    if "@" in values["CALLIMACHUS_REPO"]:
        sys.exit("레포 주소에 계정이나 토큰을 넣지 마세요.")
    if not values["TELEGRAM_CHAT_ID"].lstrip("-").isdigit():
        sys.exit("chat_id는 숫자여야 해요.")
    write_env(ENV_FILE, values)
    print(f"저장했어요: {ENV_FILE}\n시작: docker compose -f {ROOT / 'docker' / 'compose.yaml'} up -d --build")


if __name__ == "__main__":
    main()
