"""터미널 작업과 텔레그램 봇이 같은 볼트에 동시에 쓰지 않게 하는 잠금.

`with lock.vault_lock():` 안에서 파일을 쓰거나 git으로 동기화한다. 같은 프로세스 안에서는 겹쳐 써도 된다.
잠금 파일은 git에 올라가지 않는 위치(.git 폴더)에 두며, 컴퓨터마다 따로다. 다른 기기와의 겹침은 sync.py가 처리한다.
환경변수 CALLIMACHUS_LOCK_WAIT: 다른 작업이 끝나기를 기다리는 초 (기본 60).
"""
import contextlib
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vault  # noqa: E402

WAIT = 60
STALE = 15 * 60  # 이보다 오래된 잠금은 중단된 작업이 남긴 것으로 본다
_held = {}  # 잠금 파일 -> 이 프로세스에서 겹쳐 잡은 횟수


class LockBusy(Exception):
    pass


def path_for(root):
    git_dir = Path(root) / ".git"
    return git_dir / "callimachus.lock" if git_dir.is_dir() else Path(root) / ".callimachus.lock"


def _abandoned(path):
    try:
        age = time.time() - path.stat().st_mtime
        pid = int(path.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        pid, age = 0, 0
        with contextlib.suppress(OSError):
            age = time.time() - path.stat().st_mtime
    if age > STALE:
        return True
    if pid and os.name == "posix":  # Windows의 os.kill은 프로세스를 끝내므로 시간으로만 판단한다
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except OSError:
            pass
    return False


@contextlib.contextmanager
def vault_lock(root=vault.ROOT, wait=None):
    path = path_for(root)
    if _held.get(path):
        _held[path] += 1
        try:
            yield
        finally:
            _held[path] -= 1
        return
    if wait is None:
        wait = float(os.environ.get("CALLIMACHUS_LOCK_WAIT", WAIT))
    deadline = time.monotonic() + wait
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if _abandoned(path):
                with contextlib.suppress(OSError):
                    path.unlink()
                continue
            if time.monotonic() >= deadline:
                raise LockBusy("다른 작업(텔레그램 봇이나 터미널)이 볼트를 쓰는 중이에요. 잠시 후 다시 해 주세요.\n"
                               f"계속 이러면 실행 중인 작업이 없는지 확인한 뒤 잠금 파일을 지우세요: {path}")
            time.sleep(0.2)
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        _held[path] = 1
        yield
    finally:
        _held.pop(path, None)
        with contextlib.suppress(OSError):
            path.unlink()
