"""이 컴퓨터에서 /callimachus를 어느 폴더에서나 쓸 수 있게 설치한다 (macOS, Windows).

사용법 (볼트를 clone한 뒤 그 안에서):
  python3 scripts/install.py             # 설치. 다시 실행해도 안전
  python3 scripts/install.py --dry-run   # 바꾸지 않고 할 일만 출력
  python3 scripts/install.py --uninstall # 이 스크립트가 만든 것만 제거

하는 일:
  1. ~/.claude/skills/callimachus  → 볼트의 스킬 폴더 링크
  2. ~/.claude/agents/callimachus-*.md → 볼트의 에이전트 파일 링크 (링크를 만들 수 없으면 복사)
  3. ~/.config/callimachus/config.json 에 볼트 위치 기록
CLAUDE_CONFIG_DIR이 설정돼 있으면 ~/.claude 대신 그 폴더를 쓴다.
직접 만든 파일이나 다른 곳을 가리키는 링크가 이미 있으면 덮어쓰지 않고 멈춘다.
"""
import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
SKILL_SOURCE = VAULT / ".claude" / "skills" / "callimachus"
AGENT_SOURCES = sorted((VAULT / ".claude" / "agents").glob("callimachus-*.md"))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def claude_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser()


def config_file():
    return Path.home() / ".config" / "callimachus" / "config.json"


def load_config():
    path = config_file()
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        sys.exit(f"설정 파일 형식이 잘못됐어요. 확인 후 다시 실행하세요: {path}")


def is_link(path):
    """심볼릭 링크 또는 Windows junction"""
    if path.is_symlink():
        return True
    try:
        attributes = getattr(os.lstat(path), "st_file_attributes", 0)  # Windows에만 있는 값
    except OSError:
        return False
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def points_to(path, source):
    def real(p):
        return os.path.normcase(os.path.realpath(p))  # Windows는 대소문자를 구분하지 않는다

    return is_link(path) and real(path) == real(source)


def remove_link(path):
    try:
        path.unlink()
    except OSError:  # Windows junction
        os.rmdir(path)


def make_link(source, target):
    """링크를 만들면 True. 만들 수 없는 환경이면 False."""
    try:
        os.symlink(source, target, target_is_directory=source.is_dir())
        return True
    except OSError:
        if os.name == "nt" and source.is_dir():  # junction은 관리자 권한 없이 만들 수 있다
            r = subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(source)], capture_output=True)
            return r.returncode == 0
        return False


def check_conflicts(skill_target, agent_targets, copies):
    """하나라도 덮어쓰면 안 되는 것이 있으면 아무것도 바꾸기 전에 멈춘다."""
    problems = []
    if (skill_target.exists() or skill_target.is_symlink()) and not points_to(skill_target, SKILL_SOURCE):
        problems.append(str(skill_target))
    for source, target in agent_targets:
        if not (target.exists() or target.is_symlink()) or points_to(target, source):
            continue
        ours = not is_link(target) and target.is_file() and (
            str(target) in copies or target.read_bytes() == source.read_bytes())
        if not ours:
            problems.append(str(target))
    if problems:
        sys.exit("이미 다른 내용이 있어 설치를 멈췄어요. 확인 후 옮기거나 지우고 다시 실행하세요:\n- "
                 + "\n- ".join(problems))


def targets():
    base = claude_dir()
    return base / "skills" / "callimachus", [(s, base / "agents" / s.name) for s in AGENT_SOURCES]


def install(dry):
    if not (SKILL_SOURCE / "SKILL.md").is_file() or not AGENT_SOURCES or not (VAULT / "callimachus.json").is_file():
        sys.exit(f"지식 창고의 파일이 갖춰져 있지 않아요: {VAULT}")
    if not shutil.which("git"):
        sys.exit("git이 필요해요. 설치한 뒤 다시 실행하세요.")
    config = load_config()
    copies = set(config.get("copied_agents", []))
    skill_target, agent_targets = targets()
    check_conflicts(skill_target, agent_targets, copies)
    say = (lambda m: print("[예정] " + m)) if dry else print

    if points_to(skill_target, SKILL_SOURCE):
        say(f"스킬 링크 이미 있음: {skill_target}")
    else:
        say(f"스킬 링크: {skill_target} → {SKILL_SOURCE}")
        if not dry:
            skill_target.parent.mkdir(parents=True, exist_ok=True)
            if not make_link(SKILL_SOURCE, skill_target):
                sys.exit("스킬 링크를 만들지 못했어요. Windows라면 개발자 모드를 켜고 다시 실행하세요.")

    new_copies = []
    for source, target in agent_targets:
        if points_to(target, source):
            say(f"에이전트 링크 이미 있음: {target.name}")
            continue
        say(f"에이전트: {target} → {source}")
        if dry:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():  # 위에서 우리 복사본으로 확인된 파일
            target.unlink()
        if not make_link(source, target):
            shutil.copyfile(source, target)
            new_copies.append(str(target))

    say(f"볼트 위치 기록: {config_file()}")
    if dry:
        return
    config.update({"vault": str(VAULT), "copied_agents": new_copies})
    config_file().parent.mkdir(parents=True, exist_ok=True)
    config_file().write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if new_copies:
        print("링크를 만들 수 없어 에이전트 파일을 복사했어요. 에이전트가 바뀌면 이 스크립트를 다시 실행하세요.")
    print("설치했어요. Claude Code를 새로 시작한 뒤 /callimachus로 호출하세요.")


def uninstall(dry):
    config = load_config()
    copies = set(config.get("copied_agents", []))
    skill_target, agent_targets = targets()
    for source, target in [(SKILL_SOURCE, skill_target)] + agent_targets:
        if points_to(target, source):
            print(("[예정] " if dry else "") + f"링크 제거: {target}")
            if not dry:
                remove_link(target)
        elif str(target) in copies and target.is_file() and not target.is_symlink():
            print(("[예정] " if dry else "") + f"복사본 제거: {target}")
            if not dry:
                target.unlink()
        elif target.exists() or target.is_symlink():
            print(f"이 스크립트가 만든 것이 아니라 남겨 둠: {target}")
    if config.get("vault") == str(VAULT):
        print(("[예정] " if dry else "") + f"설정 제거: {config_file()}")
        if not dry:
            config_file().unlink()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    (uninstall if a.uninstall else install)(a.dry_run)
