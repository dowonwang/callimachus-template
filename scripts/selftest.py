"""스크립트가 이 운영체제에서 동작하는지 임시 폴더에서 검사한다.

사용법: python3 scripts/selftest.py   (Windows: python scripts\\selftest.py)
실제 볼트, 사용자 홈의 설정, GitHub는 건드리지 않고 네트워크도 쓰지 않는다.
종료 코드: 0 모두 통과, 1 실패 있음.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
SKELETON = ["scripts", "_templates", "_index", ".claude/skills/callimachus", ".claude/agents"]
SKELETON_FILES = ["callimachus.json", ".gitattributes", ".gitignore"]
CATEGORIES = ["cs", "network", "os", "database", "security", "language", "tech-stack", "infra",
              "software-engineering"]
NOTE = "tech-stack/react/useEffect.md"
QUIZ = "_quiz/tech-stack/react/useEffect.quiz.md"
NOTE_TEXT = """---
title: useEffect
categories: [tech-stack]
topic: react
versions: [react@19.3]
created: 2026-01-01
updated: 2026-01-01
status: new
understanding: 0
review_count: 0
interval: 0
next_review: 2026-01-02
quiz: "[[_quiz/tech-stack/react/useEffect.quiz]]"
---

# useEffect

> 외부 시스템과 동기화하는 훅 — 한글과 기호(→) 출력 확인.

## 핵심 개념

## 동작 원리

## 주의점·흔한 실수

### 예시

#### Bad

#### Good

## 연관 개념

## 버전 변경 이력

## 참고
"""
QUIZ_TEXT = '---\nnote: "[[tech-stack/react/useEffect]]"\nweak_points: []\nweak_count: 0\n---\n'

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        failures.append(name)
        if detail:
            print("     " + detail.strip().replace("\n", "\n     ")[:1500])


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def remove_tree(path):
    """Windows에서는 git이 만든 읽기 전용 파일을 쓰기 가능으로 바꿔야 지워진다."""
    def retry(func, target, _):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            print(f"     임시 파일을 지우지 못함: {target}")

    shutil.rmtree(path, onerror=retry)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    tmp = Path(tempfile.mkdtemp(prefix="callimachus-test-")).resolve()
    try:
        run_all(tmp)
    finally:
        remove_tree(tmp)
    print(f"\n실패 {len(failures)}건" if failures else "\n모두 통과")
    sys.exit(1 if failures else 0)


def run_all(tmp):
    home, seed, remote = tmp / "home", tmp / "seed", tmp / "remote.git"
    a, b, elsewhere = tmp / "vault a", tmp / "vault b", tmp / "other project"  # 공백 있는 경로
    for d in (home, seed, elsewhere):
        d.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("CALLIMACHUS_") and k != "CLAUDE_CONFIG_DIR"}
    env.update(HOME=str(home), USERPROFILE=str(home), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")

    def run(*cmd, cwd=elsewhere, extra=None):
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env={**env, **(extra or {})},
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return r.returncode, r.stdout + r.stderr

    def py(vault, script, *args, extra=None):
        return run(sys.executable, vault / "scripts" / script, *args, extra=extra)

    def git(repo, *args):
        code, out = run("git", "-C", repo, *args)
        if code:
            raise RuntimeError(f"git {args}: {out}")
        return out

    for d in SKELETON:
        shutil.copytree(SOURCE / d, seed / d, ignore=shutil.ignore_patterns("__pycache__", "evals"))
    for f in SKELETON_FILES:
        shutil.copy(SOURCE / f, seed / f)
    for c in CATEGORIES:
        write(seed / c / ".gitkeep", "")
    write(seed / NOTE, NOTE_TEXT)
    write(seed / QUIZ, QUIZ_TEXT)
    git(seed, "init", "-q")
    git(seed, "symbolic-ref", "HEAD", "refs/heads/main")
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "seed")
    run("git", "clone", "-q", "--bare", seed, remote)
    run("git", "clone", "-q", remote, a)
    run("git", "clone", "-q", remote, b)

    code, out = py(a, "check.py")
    check("점검", code == 0, out)
    code, out = py(a, "due.py", extra={"PYTHONIOENCODING": "cp949"})
    check("복습 대상 추출 (cp949 콘솔)", code == 0 and "useEffect" in out, out)
    code, out = run(sys.executable, "-c",
                    "import sys; sys.path.insert(0, sys.argv[1]); import vault; print(vault.today())", a / "scripts")
    check("설정한 시간대의 오늘 날짜", code == 0 and len(out.strip()) == 10, out)

    code, out = py(a, "srs.py", "record", NOTE, "--score", "0.8", "--weak", "클린업 시점",
                   extra={"CALLIMACHUS_TODAY": "2026-01-02"})
    check("복습 기록", code == 0 and "2026-01-05" in out, out)
    raw = (a / NOTE).read_bytes() + (a / QUIZ).read_bytes()
    check("줄바꿈 LF 유지", b"\r\n" not in raw)

    code, out = py(a, "sync.py", "push", "-m", "review: 한글 메시지", NOTE, QUIZ.replace("/", os.sep))
    check("동기화 push", code == 0, out)
    code, out = py(b, "sync.py", "pull")
    check("동기화 pull", code == 0 and "클린업 시점" in (b / QUIZ).read_text(encoding="utf-8"), out)

    held = a / ".git" / "callimachus.lock"
    write(held, str(os.getpid()))  # 살아 있는 다른 작업이 잠근 상태
    quick = {"CALLIMACHUS_LOCK_WAIT": "0.5"}
    code, out = py(a, "sync.py", "pull", extra=quick)
    code2, out2 = py(a, "srs.py", "record", NOTE, "--score", "1.0", extra=quick)
    check("다른 작업이 쓰는 중이면 기다렸다 중단", code == 1 and code2 == 1 and "쓰는 중" in out + out2, out + out2)
    os.utime(held, (0, 0))  # 중단된 작업이 남긴 오래된 잠금
    code, out = py(a, "sync.py", "pull", extra=quick)
    check("오래된 잠금은 치우고 진행", code == 0 and not held.exists(), out)

    for repo, text in ((a, "a"), (b, "b")):
        with (repo / NOTE).open("a", encoding="utf-8", newline="\n") as f:
            f.write(f"\n- {text}\n")
    py(a, "sync.py", "push", "-m", "a", NOTE)
    code, out = py(b, "sync.py", "push", "-m", "b", NOTE)
    status = git(b, "status", "--porcelain")
    check("충돌이면 중단하고 되돌림", code == 1 and "충돌" in out and not status.strip(), out + status)

    skill = home / ".claude" / "skills" / "callimachus"
    code, out = py(a, "install.py")
    check("설치", code == 0 and (skill / "SKILL.md").is_file(), out)
    code, out = py(a, "install.py")
    check("다시 설치", code == 0, out)
    code, out = run(sys.executable, skill / "vault_path.py")
    check("다른 폴더에서 볼트 찾기", code == 0 and Path(out.strip()) == a, out)
    agents = sorted(p.name for p in (home / ".claude" / "agents").glob("callimachus-*.md"))
    check("에이전트 파일 배치", len(agents) == 3, str(agents))
    config = json.loads((home / ".config" / "callimachus" / "config.json").read_text(encoding="utf-8"))
    copied = len(config.get("copied_agents", []))
    print(f"     (에이전트 {3 - copied}개 링크, {copied}개 복사)")
    code, out = py(a, "install.py", "--uninstall")
    left = list((home / ".claude" / "agents").glob("callimachus-*.md"))
    check("제거", code == 0 and not skill.exists() and not left and (a / ".claude" / "skills" / "callimachus" / "SKILL.md").is_file(), out)
    check("실행한 폴더에는 파일을 만들지 않음", not any(elsewhere.iterdir()))


if __name__ == "__main__":
    main()
