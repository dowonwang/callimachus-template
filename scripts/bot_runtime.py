"""봇을 계속 실행하는 데 필요한 것: 비밀 값 보관, 중복 실행 방지, 잠자기 방지.

비밀 값은 볼트 밖의 파일(~/.config/callimachus/bot_secrets.json, 본인만 읽기)에 둔다.
Windows에서는 파일 권한을 따로 바꾸지 않고 사용자 폴더의 기본 권한에 의존한다.
환경변수 CALLIMACHUS_BOT_SECRETS로 위치를 바꿀 수 있다.
"""
import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "callimachus"
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def secrets_path():
    return Path(os.environ.get("CALLIMACHUS_BOT_SECRETS") or CONFIG_DIR / "bot_secrets.json")


def load_secrets():
    path = secrets_path()
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_secrets(data):
    path = secrets_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with contextlib.suppress(FileNotFoundError):
        tmp.unlink()
    fd = os.open(str(tmp), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)  # 만들 때부터 본인만 읽기
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)
    return path


def single_instance(path=None):
    """이 컴퓨터에서 봇이 하나만 실행되게 한다. 이미 실행 중이면 None.

    돌려받은 파일 객체를 닫지 않고 들고 있어야 한다. 프로세스가 끝나면 운영체제가 잠금을 푼다.
    """
    path = Path(path or CONFIG_DIR / "bot.instance")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def keep_awake():
    """봇이 실행되는 동안 가만히 둬서 생기는 잠자기를 막는다. 직접 선택한 잠자기는 막지 못한다."""
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if os.name == "nt":
            import ctypes
            # 호출한 스레드가 살아 있는 동안 유지되므로 봇의 주 스레드에서 부른다
            return bool(ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED))
    except OSError:
        pass
    return False
