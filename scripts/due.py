"""오늘 복습할 노트를 우선순위대로 뽑는다.

사용법:
  python3 scripts/due.py [--limit N] [--json] [--weak-only]   # 기본 개수는 callimachus.json의 daily_limit

대상: next_review ≤ 오늘, 또는 next_review가 비어 있고 생성 후 1일이 지난 노트.
우선순위: 연체 일수 큰 순 → 미해결 오답 포인트 있는 노트 → 이해도 낮은 순 → 오래된 노트 순.
--weak-only: 날짜와 상관없이 미해결 오답 포인트가 있는 노트만 (오답노트 복습용).
날짜 기준은 callimachus.json의 timezone. 테스트할 땐 CALLIMACHUS_TODAY=2026-12-01 로 오늘을 바꿀 수 있다.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm  # noqa: E402
import vault  # noqa: E402


def summary_line(body):
    """H1 다음의 첫 인용문(> 한 줄 요약)"""
    for line in body.splitlines():
        s = line.strip()
        if s.startswith(">") and not s.startswith("> [!"):
            return s.lstrip("> ").strip()
    return ""


def collect(root=vault.ROOT, today=None, weak_only=False):
    today = today or vault.today()
    items = []
    for path in vault.iter_notes(root):
        text = path.read_text(encoding="utf-8")
        fm_text, body = fm.split(text)
        props = fm.parse(fm_text) if fm_text else {}
        nr = vault.to_date(props.get("next_review"))
        created = vault.to_date(props.get("created")) or today
        due_date = nr or (created + dt.timedelta(days=1))

        quiz = vault.quiz_path_for(path, root)
        weak = []
        if quiz.exists():
            weak = fm.read(quiz).get("weak_points") or []
            if isinstance(weak, str):
                weak = [weak]

        if weak_only:
            if not weak:
                continue
        elif due_date > today:
            continue

        items.append({
            "title": props.get("title") or path.stem,
            "path": vault.rel_noext(path, root) + ".md",
            "summary": summary_line(body),
            "categories": props.get("categories") or [],
            "understanding": props.get("understanding") or 0,
            "status": props.get("status") or "new",
            "review_count": props.get("review_count") or 0,
            "overdue_days": (today - due_date).days,
            "next_review": due_date.isoformat(),
            "weak_points": weak,
            "created": created.isoformat(),
        })
    items.sort(key=lambda x: (-x["overdue_days"], 0 if x["weak_points"] else 1, x["understanding"], x["created"]))
    return items


def render(items, total):
    if not items:
        return "오늘 복습할 노트가 없어요."
    lines = [f"오늘 복습 {len(items)}개" + (f" (전체 대상 {total}개)" if total > len(items) else "")]
    for i, it in enumerate(items, 1):
        tag = "새 노트" if it["review_count"] == 0 else f"이해도 {it['understanding']}"
        late = f" · {it['overdue_days']}일 연체" if it["overdue_days"] > 0 else ""
        lines.append(f"{i}. {it['title']} — {tag}{late}  ({it['path']})")
        if it["weak_points"]:
            lines.append(f"   미해결: {', '.join(it['weak_points'])}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=vault.load_config()["daily_limit"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--weak-only", action="store_true")
    a = ap.parse_args()
    items = collect(weak_only=a.weak_only)
    picked = items[: a.limit] if a.limit > 0 else items
    if a.json:
        print(json.dumps({"today": vault.today().isoformat(), "total": len(items), "items": picked},
                         ensure_ascii=False, indent=2))
    else:
        print(render(picked, len(items)))


if __name__ == "__main__":
    main()
