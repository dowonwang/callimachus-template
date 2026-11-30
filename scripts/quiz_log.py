"""채점 결과를 노트 속성과 퀴즈 파일에 기록한다 (텔레그램 봇용).

규칙은 .claude/skills/callimachus/references/review.md의 4~6절과 같다. 규칙을 바꾸면 양쪽을 함께 고친다.
결과 항목: {"no", "type": "choice"|"short", "correct": bool, "point", "gist", "reason",
           "misunderstood", "understanding", "section"}
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm  # noqa: E402
import srs  # noqa: E402
import vault  # noqa: E402

POINTS = "## 오답 포인트"
HISTORY = "## 회차 기록"
OPEN = "### 미해결"
DONE = "### 해결됨"
NEEDED = 2  # 서로 다른 회차에서 연속으로 맞혀야 하는 횟수
STATUS_RE = re.compile(r"오답 (\d+)회")
STREAK_RE = re.compile(r"연속 정답 (\d+)/")
FIRST_RE = re.compile(r"처음 (\d{4}-\d{2}-\d{2})")
TYPES = {"choice": "객관식", "short": "주관식"}


def clean(value):
    """모델이 쓴 문자열을 한 줄로 만든다. 제목이나 새 줄이 끼어들어 파일 구조가 깨지지 않게 한다."""
    return " ".join(str(value or "").split()).lstrip("#> ").strip()


def _blocks(lines):
    """'#### 이름' 단위 [(이름, [본문 줄])]"""
    out = []
    for line in lines:
        if line.startswith("#### "):
            out.append((line[5:].strip(), []))
        elif out and line.strip():
            out[-1][1].append(line.rstrip())
    return out


def _parse_points(lines):
    open_lines, done_lines, current = [], [], None
    for line in lines:
        if line.strip() == OPEN:
            current = open_lines
        elif line.strip() == DONE:
            current = done_lines
        elif current is not None:
            current.append(line)
    return dict(_blocks(open_lines)), dict(_blocks(done_lines))


def _meta(body):
    text = "\n".join(body)
    wrong, streak, first = STATUS_RE.search(text), STREAK_RE.search(text), FIRST_RE.search(text)
    return (int(wrong.group(1)) if wrong else 1, int(streak.group(1)) if streak else 0,
            first.group(1) if first else None)


def headings(note_text):
    return {m.group(1).strip() for m in re.finditer(r"^#{2,4}\s+(.+?)\s*$", note_text, re.M)}


def apply_points(open_points, done_points, results, today, note_rel, note_headings):
    """오답 포인트 상태를 이번 회차 결과로 바꾼다."""
    session = {}  # 이름 -> 이번 회차에서 그 포인트를 물은 결과들
    for r in results:
        name = clean(r.get("point"))
        if name:
            session.setdefault(name, []).append(r)
    for name, items in session.items():
        wrong = [r for r in items if not r["correct"]]
        if wrong:
            r = wrong[0]
            before = open_points.get(name) or done_points.pop(name, None)
            count, _, first = _meta(before) if before else (0, 0, None)
            section = clean(r.get("section"))
            link = f"[[{note_rel}#{section}]]" if section in note_headings else f"[[{note_rel}]]"
            open_points[name] = [
                f"- 오답 {count + 1}회 · 연속 정답 0/{NEEDED} · 처음 {first or today}",
                f"- 잘못 이해한 것: {clean(r.get('misunderstood')) or '모름'}",
                f"- 올바른 이해: {clean(r.get('understanding')) or clean(r.get('reason'))} → {link}",
            ]
        elif name in open_points:
            body = open_points[name]
            count, streak, first = _meta(body)
            if streak + 1 >= NEEDED:
                del open_points[name]
                done_points[name] = [f"- 해결 {today} · 오답 {count}회 · 처음 {first or today}"]
            else:
                status = f"- 오답 {count}회 · 연속 정답 {streak + 1}/{NEEDED} · 처음 {first or today}"
                open_points[name] = [status] + [l for l in body if not STATUS_RE.search(l)]
    return open_points, done_points


def history_entry(title, results):
    lines = [f"### {title}", ""]
    for label, wanted in (("정답", True), ("오답", False)):
        lines.append(f"#### {label}")
        rows = []
        for r in results:
            if bool(r["correct"]) != wanted:
                continue
            row = f"- Q{r['no']} ({TYPES.get(r['type'], r['type'])}) {clean(r.get('gist'))}"
            if not wanted and clean(r.get("reason")):
                row += f" — {clean(r.get('reason'))}"
            rows.append(row)
        lines += rows or ["- 없음"]
        lines.append("")
    return lines


def rewrite_body(body, open_points, done_points, entry):
    lines = body.splitlines()
    stripped = [l.strip() for l in lines]
    p = stripped.index(POINTS) if POINTS in stripped else None
    h = stripped.index(HISTORY) if HISTORY in stripped else None
    head = lines[: p if p is not None else (h if h is not None else len(lines))]
    history = lines[h + 1:] if h is not None else []
    while history and not history[0].strip():
        history.pop(0)

    out = head
    while out and not out[-1].strip():
        out.pop()
    out += ["", POINTS, ""]
    for title, points in ((OPEN, open_points), (DONE, done_points)):
        out += [title, ""]
        for name, block in points.items():
            out += [f"#### {name}", *block, ""]
    out += [HISTORY, "", *entry, *history]
    return "\n".join(out).rstrip() + "\n"


def quiz_points(quiz_path):
    """(미해결 이름 목록, 해결된 이름 목록)"""
    if not Path(quiz_path).exists():
        return [], []
    body = fm.split(Path(quiz_path).read_text(encoding="utf-8"))[1].splitlines()
    stripped = [l.strip() for l in body]
    end = stripped.index(HISTORY) if HISTORY in stripped else len(body)
    open_points, done_points = _parse_points(body[:end])
    return list(open_points), list(done_points)


def record(note_value, results, mode, root=vault.ROOT):
    """mode: 'review'는 일정까지 갱신, 'weak'은 오답 포인트만. 바꾼 내용을 돌려준다."""
    if not results:
        raise ValueError("기록할 결과가 없어요.")
    note = vault.note_path(note_value, root)
    rel = vault.rel_noext(note, root)
    quiz = vault.quiz_path_for(note, root)
    if quiz.exists():
        quiz_text = quiz.read_text(encoding="utf-8")
    else:
        quiz_text = (Path(root) / "_templates" / "quiz.md").read_text(encoding="utf-8")
        quiz_text = fm.update_text(quiz_text, {"note": f"[[{rel}]]"})

    today = vault.today()
    correct = sum(bool(r["correct"]) for r in results)
    score = round(correct / len(results), 2)
    props = fm.read(note)
    changes = None
    if mode == "review":
        changes = srs.compute(score, props.get("interval") or 0, props.get("review_count"), today)
        title = (f"{today.isoformat()} · {correct}/{len(results)} ({score}) · "
                 f"이해도 {props.get('understanding') or 0}→{changes['understanding']}")
    else:
        title = f"{today.isoformat()} · 오답노트 복습 · {correct}/{len(results)}"

    fm_text, body = fm.split(quiz_text)
    lines = body.splitlines()
    stripped = [l.strip() for l in lines]
    end = stripped.index(HISTORY) if HISTORY in stripped else len(lines)
    open_points, done_points = _parse_points(lines[:end])
    open_points, done_points = apply_points(open_points, done_points, results, today.isoformat(), rel,
                                            headings(note.read_text(encoding="utf-8")))
    new_body = rewrite_body(body, open_points, done_points, history_entry(title, results))
    new_text = f"---\n{fm_text}\n---\n\n{new_body.lstrip()}"

    quiz.parent.mkdir(parents=True, exist_ok=True)
    with quiz.open("w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    fm.update(quiz, {"weak_points": list(open_points), "weak_count": len(open_points)})
    if changes:
        fm.update(note, changes)
    return {
        "note": rel + ".md", "quiz": quiz.relative_to(root).as_posix(), "score": score,
        "correct": correct, "total": len(results), "weak_points": list(open_points),
        "before": props.get("understanding") or 0, "after": changes,
    }
