"""볼트 공통 규칙: 설정, 노트 목록, 퀴즈 파일 경로, 오늘 날짜."""
import datetime as dt
import json
import os
import sys
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

ROOT = Path(os.environ.get("CALLIMACHUS_ROOT") or Path(__file__).resolve().parent.parent)
CATEGORIES = [
    "cs", "network", "os", "database", "security",
    "language", "tech-stack", "infra", "software-engineering",
]
QUIZ_DIR = "_quiz"
QUIZ_SUFFIX = ".quiz.md"
CONFIG_FILE = "callimachus.json"
DEFAULTS = {"timezone": "Asia/Seoul", "daily_limit": 5}
# Windows처럼 시간대 데이터가 없는 환경에서 쓸 고정 오프셋 (서머타임이 없는 지역만)
FIXED_OFFSETS = {"Asia/Seoul": 9, "Asia/Tokyo": 9, "UTC": 0}

# Windows 콘솔의 기본 인코딩에서는 일부 문자를 출력하지 못한다
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def load_config(root=ROOT):
    """볼트의 공유 설정(callimachus.json). 파일이나 항목이 없으면 기본값."""
    path = Path(root) / CONFIG_FILE
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {**DEFAULTS, **data}


def timezone(name):
    if ZoneInfo:
        try:
            return ZoneInfo(name)
        except KeyError:  # ZoneInfoNotFoundError
            pass
    if name in FIXED_OFFSETS:
        return dt.timezone(dt.timedelta(hours=FIXED_OFFSETS[name]))
    sys.exit(f"시간대 {name!r}를 불러올 수 없어요. `pip install tzdata`를 실행하거나 {CONFIG_FILE}의 timezone을 확인하세요.")


def note_path(value, root=ROOT):
    """명령에 받은 노트 경로를 볼트 안의 절대 경로로 바꾼다.

    상대 경로는 현재 폴더가 아니라 볼트 기준이다. 다른 프로젝트에서 실행해도 같은 파일을 가리켜야 한다.
    """
    root = Path(root).resolve()
    path = Path(value).expanduser()
    path = (path if path.is_absolute() else root / path).resolve()
    if root not in path.parents:
        sys.exit(f"볼트 밖의 경로예요: {path}")
    if not path.is_file():
        sys.exit(f"노트 파일이 없어요: {path}")
    return path


def today():
    override = os.environ.get("CALLIMACHUS_TODAY")
    if override:
        return dt.date.fromisoformat(override)
    return dt.datetime.now(timezone(load_config()["timezone"])).date()


def to_date(v):
    if isinstance(v, dt.date):
        return v
    if not v:
        return None
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def iter_notes(root=ROOT):
    """카테고리 폴더 안의 지식 노트(.md)만 돈다. _로 시작하는 폴더·숨김 폴더 제외."""
    for cat in CATEGORIES:
        base = Path(root) / cat
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            rel = p.relative_to(root)
            if any(part.startswith((".", "_")) for part in rel.parts):
                continue
            yield p


def rel_noext(path, root=ROOT):
    """tech-stack/react/useEffect.md -> tech-stack/react/useEffect"""
    return Path(path).resolve().relative_to(Path(root).resolve()).with_suffix("").as_posix()


def quiz_path_for(note_path, root=ROOT):
    return Path(root) / QUIZ_DIR / (rel_noext(note_path, root) + QUIZ_SUFFIX)


def note_path_for_quiz(quiz_path, root=ROOT):
    rel = Path(quiz_path).resolve().relative_to((Path(root) / QUIZ_DIR).resolve()).as_posix()
    return Path(root) / (rel[: -len(QUIZ_SUFFIX)] + ".md")
