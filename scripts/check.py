"""볼트 정합성 점검. 문제가 있으면 목록을 출력하고 종료 코드 1.

사용법: python3 scripts/check.py [--json]

점검 항목:
  - 필수 속성 누락 / categories 값이 정해진 9개 밖
  - 파일 위치 ≠ categories[0]/topic/
  - 파일 이름(basename) 중복 → [[링크]]가 엉뚱한 노트로 연결될 수 있음
  - 노트의 짝 퀴즈 파일 없음 / quiz·note 링크 불일치 / 짝 없는 퀴즈 파일
  - versions 형식(name@버전) 오류
  - 본문 섹션이 템플릿과 다름, 주의점 항목의 Bad/Good 누락
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm  # noqa: E402
import vault  # noqa: E402

REQUIRED = ["title", "categories", "topic", "created", "updated", "status",
            "understanding", "review_count", "interval", "quiz"]
VERSION_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]*@\d+(\.\d+){0,2}$")


def link_matches(value, rel):
    """[[전체/경로]] 또는 [[basename]] 둘 다 허용. basename은 볼트에서 유일하므로 Obsidian이 같은 파일로 연결한다."""
    target = fm.unlink(value)
    return bool(target) and target in (rel, rel.rsplit("/", 1)[-1])


SECTIONS = ["핵심 개념", "동작 원리", "예제", "주의점·흔한 실수", "연관 개념", "버전 변경 이력", "참고"]
REQUIRED_SECTIONS = ["핵심 개념", "동작 원리", "주의점·흔한 실수", "연관 개념", "참고"]


def body_issues(body, has_versions):
    """_templates/note.md 형식 검사. 코드 블록 안의 # 줄은 제목으로 보지 않는다."""
    text = re.sub(r"^(`{3,}|~{3,}).*?^\1[ \t]*$", "```", body, flags=re.S | re.M)
    out = []
    found = [h.strip() for h in re.findall(r"^## (.+)$", text, re.M)]
    unknown = [h for h in found if h not in SECTIONS]
    if unknown:
        out.append(f"템플릿에 없는 섹션: {unknown}")
    known = [h for h in found if h in SECTIONS]
    if known != sorted(set(known), key=SECTIONS.index):
        out.append("섹션 순서가 템플릿과 다르거나 중복됨")
    need = REQUIRED_SECTIONS + (["버전 변경 이력"] if has_versions else [])
    missing = [h for h in need if h not in found]
    if missing:
        out.append(f"필수 섹션 없음: {missing}")
    sec = re.search(r"^## 주의점·흔한 실수[ \t]*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if sec:
        items = re.split(r"^### ", sec.group(1), flags=re.M)[1:]
        if not items:
            out.append("주의점에 ### 항목 없음")
        for item in items:
            if not all(re.search(rf"^#### {w}[ \t]*$", item, re.M) for w in ("Bad", "Good")):
                out.append(f"Bad/Good 구역 없음: {item.splitlines()[0]}")
    return out


BAD_NAME = re.compile(r'[<>:"\\|?*]')  # Windows에서 파일 이름에 쓸 수 없는 문자


def run(root=vault.ROOT):
    root = Path(root)
    issues = []
    names = defaultdict(list)

    def add(path, msg):
        issues.append({"path": Path(path).resolve().relative_to(root.resolve()).as_posix(), "issue": msg})

    note_quizzes = set()
    for p in vault.iter_notes(root):
        props = fm.read(p)
        rel = vault.rel_noext(p, root)
        names[p.stem.lower()].append(rel)
        if BAD_NAME.search(rel):
            add(p, "파일·폴더 이름에 Windows에서 쓸 수 없는 문자가 있음")
        for k in REQUIRED:
            if props.get(k) in (None, "", []) and k not in ("understanding", "review_count", "interval"):
                add(p, f"필수 속성 비어 있음: {k}")
        cats = props.get("categories") or []
        if isinstance(cats, str):
            cats = [cats]
        bad = [c for c in cats if c not in vault.CATEGORIES]
        if bad:
            add(p, f"정의되지 않은 카테고리: {bad}")
        if cats and props.get("topic"):
            expected = f"{cats[0]}/{props['topic']}"
            actual = Path(rel).parent.as_posix()
            if actual != expected:
                add(p, f"위치 불일치: {actual}/ 에 있지만 속성상 {expected}/")
        for v in props.get("versions") or []:
            if not VERSION_RE.match(str(v)):
                add(p, f"versions 형식 오류: {v!r} (예: react@19.2)")
        body = fm.split(p.read_text(encoding="utf-8"))[1]
        for msg in body_issues(body, bool(props.get("versions"))):
            add(p, msg)
        quiz = vault.quiz_path_for(p, root)
        note_quizzes.add(quiz.resolve())
        if not quiz.exists():
            add(p, f"퀴즈 파일 없음: {quiz.relative_to(root).as_posix()}")
        else:
            expected_link = vault.rel_noext(quiz, root)
            if not link_matches(props.get("quiz"), expected_link):
                add(p, f"quiz 링크 불일치: {props.get('quiz')!r} → [[{expected_link}]] 이어야 함")
            if not link_matches(fm.read(quiz).get("note"), rel):
                add(quiz, f"note 링크 불일치 → [[{rel}]] 이어야 함")

    qdir = root / vault.QUIZ_DIR
    if qdir.is_dir():
        for q in qdir.rglob("*.md"):
            if q.resolve() not in note_quizzes:
                add(q, "짝 노트가 없는 퀴즈 파일")

    for stem, paths in names.items():
        if len(paths) > 1:
            issues.append({"path": ", ".join(paths), "issue": "파일 이름 중복 — 하나를 구체적인 이름으로 바꾸세요"})
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    issues = run()
    if a.json:
        print(json.dumps(issues, ensure_ascii=False, indent=2))
    elif not issues:
        print("문제 없음")
    else:
        for it in issues:
            print(f"- {it['path']}: {it['issue']}")
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
