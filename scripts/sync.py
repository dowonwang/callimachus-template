"""지식 창고를 GitHub와 동기화한다.

사용법:
  python3 scripts/sync.py pull
      작업을 시작하기 전에 최신 내용을 받는다.
  python3 scripts/sync.py push -m "커밋 메시지" <파일> [<파일> ...]
      지정한 파일만 점검 → commit → push 한다. 삭제·이동했으면 옛 경로도 함께 넘긴다.
      다른 기기가 먼저 올렸으면 받아서 다시 시도한다.

원칙:
  - 지정하지 않은 파일은 커밋하지 않고 그대로 둔다.
  - 충돌이 나면 되돌리고 멈춘다. 강제 push는 하지 않는다.
  - 종료 코드: 0 성공, 1 실패(이유를 출력).

환경변수 CALLIMACHUS_NO_SYNC=1 이면 아무것도 하지 않는다 (테스트용).
"""
import argparse
import contextlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import lock  # noqa: E402
import vault  # noqa: E402

TIMEOUT = 120
PUSH_ATTEMPTS = 3
REJECTED = ("[rejected]", "non-fast-forward", "fetch first", "cannot lock ref")


class SyncError(Exception):
    pass


def git(*args, check_result=True, root=vault.ROOT):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}  # 인증 입력 대기로 멈추지 않게
    cmd = ["git", "-C", str(root), "-c", "core.quotepath=false", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=TIMEOUT)
    except FileNotFoundError:
        raise SyncError("git이 설치돼 있지 않아요.")
    except subprocess.TimeoutExpired:
        raise SyncError(f"git {args[0]} 명령이 {TIMEOUT}초 안에 끝나지 않았어요.")
    if check_result and r.returncode != 0:
        raise SyncError(f"git {args[0]} 실패:\n{(r.stderr or r.stdout).strip()}")
    return r


def names(*args):
    # -z는 "--" 뒤에 두면 경로로 해석되므로 하위 명령 바로 뒤에 넣는다
    return {n for n in git(args[0], "-z", *args[1:]).stdout.split("\0") if n}


def ensure_ready():
    top = git("rev-parse", "--show-toplevel", check_result=False)
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != Path(vault.ROOT).resolve():
        raise SyncError(f"볼트가 git 레포가 아니에요: {vault.ROOT}")
    git_dir = Path(git("rev-parse", "--absolute-git-dir").stdout.strip())
    busy = [n for n in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD") if (git_dir / n).exists()]
    if busy or names("diff", "--name-only", "--diff-filter=U"):
        raise SyncError("끝나지 않은 병합·rebase나 충돌이 있어요. 먼저 해결해야 해요.")
    if git("symbolic-ref", "-q", "HEAD", check_result=False).returncode != 0:
        raise SyncError("브랜치가 아닌 상태(detached HEAD)예요.")
    if git("rev-parse", "--abbrev-ref", "@{u}", check_result=False).returncode != 0:
        raise SyncError("현재 브랜치에 연결된 원격 브랜치가 없어요.")


def integrate():
    """원격의 새 커밋을 받는다. 받은 커밋 수를 돌려준다."""
    git("fetch", "--quiet")
    behind, ahead = (int(x) for x in git("rev-list", "--left-right", "--count", "@{u}...HEAD").stdout.split())
    if not behind:
        return 0
    incoming = names("diff", "--name-only", "--no-renames", "HEAD...@{u}")
    dirty = names("diff", "--name-only", "--no-renames", "HEAD")
    overlap = sorted(incoming & dirty)
    if overlap:
        raise SyncError("커밋하지 않은 파일이 원격에서도 바뀌었어요. 덮어쓰지 않고 멈춥니다:\n- " + "\n- ".join(overlap))
    if not ahead:
        git("merge", "--ff-only", "--quiet", "@{u}")
        return behind
    r = git("rebase", "--autostash", "@{u}", check_result=False)
    if r.returncode != 0:
        conflicts = sorted(names("diff", "--name-only", "--diff-filter=U"))
        git("rebase", "--abort", check_result=False)
        detail = "\n- ".join(conflicts) if conflicts else (r.stderr or r.stdout).strip()
        raise SyncError("원격 내용과 충돌해서 되돌렸어요. 로컬 커밋은 그대로 남아 있어요:\n- " + detail)
    return behind


def relative(value):
    root = Path(vault.ROOT).resolve()
    path = Path(value).expanduser()
    path = Path(os.path.abspath(path if path.is_absolute() else root / path))
    path = path.parent.resolve() / path.name
    if root not in path.parents:
        raise SyncError(f"볼트 밖의 경로예요: {value}")
    if path.is_dir():
        raise SyncError(f"폴더가 아니라 파일을 지정하세요: {value}")
    rel = path.relative_to(root).as_posix()
    in_head = git("cat-file", "-e", f"HEAD:{rel}", check_result=False).returncode == 0  # git mv의 옛 경로
    if not path.exists() and not in_head and not git("ls-files", "--", rel).stdout:
        raise SyncError(f"없는 파일이에요: {value}")
    return rel


def verify(paths):
    """점검 문제 중 이번 파일에 관한 것이 있으면 멈추고, 나머지는 알려만 준다."""
    mine, others = [], []
    for item in check.run(vault.ROOT):
        involved = set()
        for p in item["path"].split(", "):
            involved |= {p, p + ".md"}
        (mine if involved & set(paths) else others).append(f"- {item['path']}: {item['issue']}")
    if others:
        print("참고: 이번 작업과 무관한 점검 문제\n" + "\n".join(others))
    if mine:
        raise SyncError("점검을 통과하지 못해 올리지 않았어요:\n" + "\n".join(mine))


@contextlib.contextmanager
def locked():
    try:
        with lock.vault_lock(vault.ROOT):
            yield
    except lock.LockBusy as e:
        raise SyncError(str(e))


def pull():
    with locked():
        _pull()


def push(message, files):
    with locked():
        _push(message, files)


def _pull():
    ensure_ready()
    count = integrate()
    print(f"최신 내용을 받았어요 (새 커밋 {count}개)." if count else "이미 최신이에요.")


def _push(message, files):
    ensure_ready()
    paths = [relative(f) for f in files]
    verify(paths)
    # 삭제가 이미 스테이징된 경로(git mv의 옛 경로)는 add 대상에서 뺀다
    addable = [p for p in paths if (Path(vault.ROOT) / p).exists() or git("ls-files", "--", p).stdout]
    if addable:
        git("add", "-A", "--", *addable)
    changed = names("diff", "--cached", "--name-only", "--no-renames", "--", *paths)
    if changed:
        git("commit", "--quiet", "-m", message, "--", *sorted(changed))
        print(f"커밋했어요 ({len(changed)}개 파일).")
    else:
        print("지정한 파일에 새 변경이 없어요.")
    for attempt in range(1, PUSH_ATTEMPTS + 1):
        if integrate():
            verify(paths)  # 다른 기기의 변경과 합친 결과를 다시 확인
        r = git("push", "--quiet", check_result=False)
        if r.returncode == 0:
            print("GitHub에 올렸어요.")
            return
        if attempt == PUSH_ATTEMPTS or not any(w in r.stderr for w in REJECTED):
            raise SyncError("push 실패 (커밋은 로컬에 남아 있어요):\n" + r.stderr.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pull")
    p = sub.add_parser("push")
    p.add_argument("-m", "--message", required=True)
    p.add_argument("files", nargs="+")
    a = ap.parse_args()
    if os.environ.get("CALLIMACHUS_NO_SYNC") == "1":
        print("CALLIMACHUS_NO_SYNC=1: 동기화를 건너뜁니다.")
        return
    try:
        if a.cmd == "pull":
            pull()
        else:
            push(a.message, a.files)
    except SyncError as e:
        sys.exit(f"동기화 중단: {e}")


if __name__ == "__main__":
    main()
