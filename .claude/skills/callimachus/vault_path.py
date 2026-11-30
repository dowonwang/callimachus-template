"""이 기기의 지식 창고(볼트) 위치를 찾는다.

사용법:
  python3 vault_path.py                  # 볼트의 절대 경로 출력
  python3 vault_path.py --set <볼트 경로>  # 이 기기의 설정 파일에 저장

찾는 순서: 환경변수 CALLIMACHUS_ROOT → ~/.config/callimachus/config.json → 이 파일이 들어 있는 레포.
어느 폴더에서 실행해도 같은 결과가 나온다.
"""
import argparse
import json
import os
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def config_file():
    return Path.home() / ".config" / "callimachus" / "config.json"


def is_vault(path):
    return (path / "callimachus.json").is_file() and (path / "scripts" / "vault.py").is_file()


def checked(path, source):
    path = Path(path).expanduser().resolve()
    if not is_vault(path):
        sys.exit(f"{source}의 경로가 지식 창고가 아니에요: {path}")
    return path


def find():
    env = os.environ.get("CALLIMACHUS_ROOT")
    if env:
        return checked(env, "환경변수 CALLIMACHUS_ROOT")
    cfg = config_file()
    if cfg.is_file():
        try:
            value = json.loads(cfg.read_text(encoding="utf-8"))["vault"]
        except (ValueError, KeyError, TypeError):
            sys.exit(f"설정 파일 형식이 잘못됐어요: {cfg}")
        return checked(value, str(cfg))  # 설정이 틀리면 다른 곳으로 넘어가지 않고 멈춘다
    # 링크로 연결된 스킬은 실제 위치를 따라가면 <볼트>/.claude/skills/callimachus 이다
    for parent in Path(__file__).resolve().parents:
        if is_vault(parent):
            return parent
    sys.exit(f"지식 창고를 찾지 못했어요. `python3 {Path(__file__).name} --set <볼트 경로>`로 설정하세요.")


def save(value):
    path = checked(value, "--set")
    cfg = config_file()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(cfg.read_text(encoding="utf-8")) if cfg.is_file() else {}
    except ValueError:
        data = {}
    data["vault"] = str(path)
    cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"저장했어요: {cfg}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", metavar="PATH")
    a = ap.parse_args()
    if a.set:
        save(a.set)
    else:
        print(find())
