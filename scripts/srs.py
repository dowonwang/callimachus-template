"""복습 결과를 노트 속성에 기록한다 (간격 반복 계산).

사용법:
  python3 scripts/srs.py record <노트.md> --score 0.8 [--weak "stale closure" --weak "..."]
      퀴즈 정답률(0~1)로 이해도·간격·다음 복습일을 계산해 노트에 쓰고,
      --weak가 주어지면(또는 --no-weak) 퀴즈 파일의 weak_points/weak_count도 갱신한다.
  python3 scripts/srs.py bump <노트.md>
      버전 업데이트 등으로 내용이 바뀐 노트의 next_review를 내일로 당긴다.
  python3 scripts/srs.py weak <노트.md> --weak "..." | --no-weak
      복습 일정은 그대로 두고 퀴즈 파일의 미해결 오답 포인트만 갱신한다 (오답노트 복습용).
  python3 scripts/srs.py preview --score 0.8 --interval 3
      파일을 건드리지 않고 계산 결과만 보여준다.

규칙 (DESIGN.md '이해도와 복습 간격'):
  정답률 <0.4→1, <0.6→2, <0.8→3, <0.95→4, 그 이상→5
  이해도 1~2 → 1일(리셋) / 3 → max(2, 간격×1.5) / 4 → max(3, 간격×2.5) / 5 → max(5, 간격×3.5)
  간격 ≥ 60 & 이해도 ≥ 4 → mastered
"""
import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm  # noqa: E402
import lock  # noqa: E402
import vault  # noqa: E402

RULES = {3: (2, 1.5), 4: (3, 2.5), 5: (5, 3.5)}
MASTERED_INTERVAL = 60


def understanding_from_score(score):
    if score < 0.4:
        return 1
    if score < 0.6:
        return 2
    if score < 0.8:
        return 3
    if score < 0.95:
        return 4
    return 5


def next_interval(understanding, current):
    if understanding <= 2:
        return 1
    minimum, mult = RULES[understanding]
    return max(minimum, math.floor((current or 0) * mult + 0.5))


def compute(score, current_interval, review_count, today):
    u = understanding_from_score(score)
    iv = next_interval(u, current_interval)
    return {
        "understanding": u,
        "last_score": round(score, 2),
        "review_count": (review_count or 0) + 1,
        "interval": iv,
        "last_reviewed": today.isoformat(),
        "next_review": (today + dt.timedelta(days=iv)).isoformat(),
        "status": "mastered" if iv >= MASTERED_INTERVAL and u >= 4 else "learning",
    }


def cmd_record(a):
    note = vault.note_path(a.note)
    if not 0 <= a.score <= 1:
        sys.exit("score는 0~1 사이 정답률이어야 합니다 (예: 5문제 중 4개 → 0.8)")
    props = fm.read(note)
    before = {k: props.get(k) for k in ("understanding", "interval", "next_review", "status", "review_count")}
    changes = compute(a.score, props.get("interval") or 0, props.get("review_count"), vault.today())
    fm.update(note, changes)
    result = {"note": str(note), "before": before, "after": changes}

    if a.weak is not None or a.no_weak:
        result["quiz"] = set_weak(note, [] if a.no_weak else a.weak)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


def set_weak(note, weak):
    quiz = vault.quiz_path_for(note)
    if not quiz.exists():
        return {"path": str(quiz), "error": "퀴즈 파일 없음 — 먼저 생성하세요"}
    fm.update(quiz, {"weak_points": weak, "weak_count": len(weak)})
    return {"path": str(quiz), "weak_points": weak}


def cmd_weak(a):
    if a.weak is None and not a.no_weak:
        sys.exit("--weak 또는 --no-weak 중 하나는 필요합니다")
    print(json.dumps(set_weak(vault.note_path(a.note), [] if a.no_weak else a.weak), ensure_ascii=False, indent=2))


def cmd_bump(a):
    note = vault.note_path(a.note)
    t = vault.today()
    tomorrow = (t + dt.timedelta(days=1)).isoformat()
    props = fm.read(note)
    changes = {"next_review": tomorrow, "updated": t.isoformat()}
    if props.get("status") == "mastered":
        changes["status"] = "learning"
    fm.update(note, changes)
    print(json.dumps({"note": str(note), "after": changes}, ensure_ascii=False, indent=2))


def cmd_preview(a):
    print(json.dumps(compute(a.score, a.interval, a.review_count, vault.today()), ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("note")
    r.add_argument("--score", type=float, required=True)
    r.add_argument("--weak", action="append", help="미해결 오답 포인트 (전체 목록, 여러 번 지정)")
    r.add_argument("--no-weak", action="store_true", help="미해결 오답 포인트 없음")
    r.set_defaults(fn=cmd_record)
    b = sub.add_parser("bump")
    b.add_argument("note")
    b.set_defaults(fn=cmd_bump)
    w = sub.add_parser("weak")
    w.add_argument("note")
    w.add_argument("--weak", action="append")
    w.add_argument("--no-weak", action="store_true")
    w.set_defaults(fn=cmd_weak)
    p = sub.add_parser("preview")
    p.add_argument("--score", type=float, required=True)
    p.add_argument("--interval", type=int, default=0)
    p.add_argument("--review-count", type=int, default=0)
    p.set_defaults(fn=cmd_preview)
    a = ap.parse_args()
    if a.cmd == "preview":
        return a.fn(a)
    try:
        with lock.vault_lock(vault.ROOT):
            a.fn(a)
    except lock.LockBusy as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
