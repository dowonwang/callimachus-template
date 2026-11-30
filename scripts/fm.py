"""Obsidian 노트 frontmatter 읽기/쓰기 (표준 라이브러리만 사용).

이 볼트의 frontmatter는 평평한 key: value 구조라서 PyYAML 없이 처리한다.
Obsidian 속성 편집기가 쓰는 블록 리스트(`- item`)와 인라인 리스트(`[a, b]`)를 모두 읽는다.
"""
import json
import re
from pathlib import Path

FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(.*)$")
NEEDS_QUOTE = re.compile(r"""^[\s\-?:,\[\]{}#&*!|>'"%@`]|[:#]\s|\s$|^$""")


def split(text):
    """(frontmatter 문자열 or None, 본문) 반환"""
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def _scalar(raw):
    v = raw.strip()
    if v == "" or v in ("null", "~"):
        return None
    if v.startswith('"'):
        try:
            return json.loads(v)
        except ValueError:
            return v.strip('"')
    if v.startswith("'") and v.endswith("'") and len(v) >= 2:
        return v[1:-1].replace("''", "'")
    if " #" in v:  # 따옴표 없는 값 뒤 주석 제거
        v = v.split(" #", 1)[0].rstrip()
    if v.startswith("[") and v.endswith("]") and not v.startswith("[["):
        return _inline_list(v[1:-1])
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


def _inline_list(inner):
    items, buf, quote, depth = [], "", None, 0
    for ch in inner:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf += ch
        elif ch == "[":
            depth += 1
            buf += ch
        elif ch == "]":
            depth -= 1
            buf += ch
        elif ch == "," and depth == 0:
            items.append(buf)
            buf = ""
        else:
            buf += ch
    if buf.strip():
        items.append(buf)
    return [x for x in (_scalar(i) for i in items) if x is not None]


def _blocks(fm_text):
    """frontmatter를 [(key, [lines])] 블록 목록으로 나눈다. key가 None이면 주석/빈 줄."""
    blocks = []
    for line in fm_text.splitlines():
        m = KEY_RE.match(line)
        if m and not line.startswith((" ", "\t")):
            blocks.append([m.group(1), [line]])
        elif blocks:
            blocks[-1][1].append(line)
        else:
            blocks.append([None, [line]])
    return blocks


def parse(fm_text):
    data = {}
    for key, lines in _blocks(fm_text or ""):
        if key is None:
            continue
        first = KEY_RE.match(lines[0]).group(2)
        rest = [l for l in lines[1:] if l.strip() and not l.strip().startswith("#")]
        if first.strip() == "" and rest and all(l.lstrip().startswith("- ") or l.strip() == "-" for l in rest):
            data[key] = [x for x in (_scalar(l.lstrip()[1:]) for l in rest) if x is not None]
        else:
            data[key] = _scalar(first)
    return data


def read(path):
    text = Path(path).read_text(encoding="utf-8")
    fm, _ = split(text)
    return parse(fm) if fm is not None else {}


def _dump_scalar(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if NEEDS_QUOTE.search(s) or s.startswith("[[") or re.fullmatch(r"-?\d+(\.\d+)?|true|false|null", s):
        return json.dumps(s, ensure_ascii=False)
    return s


def dump_field(key, value):
    if isinstance(value, (list, tuple)):
        if not value:
            return [f"{key}: []"]
        return [f"{key}:"] + [f"  - {_dump_scalar(x)}" for x in value]
    s = _dump_scalar(value)
    return [f"{key}: {s}" if s != "" else f"{key}:"]


def update_text(text, changes):
    """changes의 키만 바꾸고 나머지 줄·순서는 그대로 둔다. 없는 키는 끝에 추가."""
    fm, body = split(text)
    if fm is None:
        lines = []
        for k, v in changes.items():
            lines += dump_field(k, v)
        return "---\n" + "\n".join(lines) + "\n---\n" + text
    blocks = _blocks(fm)
    seen = set()
    out = []
    for key, lines in blocks:
        if key in changes:
            out += dump_field(key, changes[key])
            seen.add(key)
        else:
            out += lines
    for k, v in changes.items():
        if k not in seen:
            out += dump_field(k, v)
    return "---\n" + "\n".join(out) + "\n---\n" + body


def update(path, changes):
    p = Path(path)
    text = update_text(p.read_text(encoding="utf-8"), changes)
    with p.open("w", encoding="utf-8", newline="\n") as f:  # Windows에서도 줄바꿈을 LF로 유지
        f.write(text)


def unlink(value):
    """'[[a/b|c]]' -> 'a/b'"""
    if not isinstance(value, str):
        return None
    m = re.fullmatch(r"\s*\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]\s*", value)
    return m.group(1).strip() if m else value.strip()


if __name__ == "__main__":
    import sys

    for f in sys.argv[1:]:
        print(f, json.dumps(read(f), ensure_ascii=False, indent=2, default=str))
