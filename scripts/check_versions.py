"""노트의 기준 버전(versions)과 최신 안정 버전을 비교한다.

사용법:
  python3 scripts/check_versions.py            # 결과 출력
  python3 scripts/check_versions.py --notify   # 업데이트나 확인 실패가 있으면 텔레그램 발송
  python3 scripts/check_versions.py --notify --always   # 변경이 없어도 발송
  python3 scripts/check_versions.py --verify-sources    # version_sources.json의 모든 출처 조회 확인

major·minor가 올라간 것만 알린다 (patch 무시).
노트의 기준 버전이 LTS(장기 지원)이면 더 새로운 LTS가 나올 때만 알린다 (endoflife 출처에 LTS 정보가 있는 경우).
조회 출처는 scripts/version_sources.json에 등록한다. 등록되지 않은 이름은 추측해서 조회하지 않는다.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm  # noqa: E402
import notify  # noqa: E402
import vault  # noqa: E402

SOURCES = Path(__file__).resolve().parent / "version_sources.json"
STABLE = re.compile(r"^v?(\d+(?:\.\d+)*)(?:\.Final|\.RELEASE)?$")


def numbers(version):
    """안정 버전이면 숫자 튜플, 프리릴리스면 None"""
    m = STABLE.match(str(version).strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def fetch(url):
    headers = {"User-Agent": "callimachus-version-check"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        return r.read().decode("utf-8")


def is_lts(cycle, today):
    """endoflife의 lts 값은 true/false이거나 LTS가 되는 날짜다."""
    value = cycle.get("lts")
    if isinstance(value, str):
        return value <= today.isoformat()
    return value is True


def lts_only(cycles, base, today):
    """기준 버전이 속한 주기가 LTS면 LTS 주기만 남긴다. 아니면 그대로."""
    for c in cycles:
        cycle = numbers(c.get("cycle", ""))
        if cycle and base and base[:len(cycle)] == cycle and is_lts(c, today):
            return [x for x in cycles if is_lts(x, today)]
    return cycles


def candidates(source, base=None):
    kind, ident = source["type"], source["id"]
    if kind == "npm":
        tagged = json.loads(fetch(f"https://registry.npmjs.org/{ident}/latest"))["version"]
        if numbers(tagged):
            return [tagged]
        # latest 태그가 프리릴리스면 전체 목록에서 가장 높은 안정 버전을 고른다
        return list(json.loads(fetch(f"https://registry.npmjs.org/{ident}"))["versions"])
    if kind == "pypi":
        return [json.loads(fetch(f"https://pypi.org/pypi/{ident}/json"))["info"]["version"]]
    if kind == "endoflife":
        cycles = json.loads(fetch(f"https://endoflife.date/api/{ident}.json"))
        return [c.get("latest") for c in lts_only(cycles, base, vault.today())]
    if kind == "maven":
        group, artifact = ident.split(":")
        xml = fetch(f"https://repo1.maven.org/maven2/{group.replace('.', '/')}/{artifact}/maven-metadata.xml")
        return re.findall(r"<version>([^<]+)</version>", xml)
    raise ValueError(f"알 수 없는 출처 종류: {kind}")


def latest(source, base=None):
    found = [n for n in (numbers(v) for v in candidates(source, base) if v) if n]
    if not found:
        raise ValueError("안정 버전을 찾지 못함")
    return max(found)


def note_versions(root=vault.ROOT):
    """{(이름, 기준버전): [노트 경로]}"""
    result = {}
    for path in vault.iter_notes(root):
        values = fm.read(path).get("versions") or []
        if isinstance(values, str):
            values = [values]
        for value in values:
            name, _, version = str(value).partition("@")
            result.setdefault((name, version), []).append(vault.rel_noext(path, root) + ".md")
    return result


def run(root=vault.ROOT, sources=None):
    sources = sources if sources is not None else json.loads(SOURCES.read_text(encoding="utf-8"))
    updates, failures, cache = [], [], {}
    for (name, version), notes in sorted(note_versions(root).items()):
        base = numbers(version)
        if name not in sources:
            failures.append({"name": name, "reason": "출처 미등록", "notes": notes})
            continue
        if base is None:
            failures.append({"name": name, "reason": f"버전 형식 오류: {version!r}", "notes": notes})
            continue
        key = (name, base[:2])  # LTS 여부에 따라 비교 대상이 달라 버전별로 조회한다
        if key not in cache:
            try:
                cache[key] = latest(sources[name], base)
            except Exception as e:  # 한 출처가 실패해도 나머지는 확인한다
                cache[key] = f"조회 실패 ({type(e).__name__})"
        newest = cache[key]
        if isinstance(newest, str):
            failures.append({"name": name, "reason": newest, "notes": notes})
            continue
        depth = min(len(base), 2)  # 노트가 major만 적었으면 major만 비교
        if newest[:depth] > base[:depth]:
            updates.append({"name": name, "from": version, "to": ".".join(map(str, newest[:2])),
                            "major": newest[0] > base[0], "notes": notes})
    merged = {}
    for f in failures:  # 같은 이름·사유는 한 줄로 합친다
        item = merged.setdefault((f["name"], f["reason"]), {**f, "notes": []})
        item["notes"] += [n for n in f["notes"] if n not in item["notes"]]
    return updates, list(merged.values())


def render(updates, failures):
    if not updates and not failures:
        return "버전 점검: 업데이트할 노트가 없어요."
    blocks = [f"버전 점검 ({vault.today().isoformat()})"]
    for u in updates:
        kind = " [major]" if u["major"] else ""
        lines = [f"{u['name']} {u['from']} → {u['to']}{kind} / 영향 노트 {len(u['notes'])}개"]
        lines += [f"- {p}" for p in u["notes"][:5]]
        if len(u["notes"]) > 5:
            lines.append(f"- 외 {len(u['notes']) - 5}개")
        blocks.append("\n".join(lines))
    if failures:
        blocks.append("확인하지 못한 항목\n" + "\n".join(f"- {f['name']}: {f['reason']}" for f in failures))
    if updates:
        blocks.append('Claude Code에서 /callimachus 버전 업데이트 해줘')
    text = "\n\n".join(blocks)
    return text if len(text) <= notify.MAX_LEN else text[: notify.MAX_LEN - 1] + "…"


def verify_sources():
    bad = 0
    for name, source in json.loads(SOURCES.read_text(encoding="utf-8")).items():
        try:
            print(f"{name}: {'.'.join(map(str, latest(source)))}")
        except Exception as e:
            bad += 1
            print(f"{name}: 실패 {type(e).__name__} {e}")
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--always", action="store_true")
    ap.add_argument("--verify-sources", action="store_true")
    a = ap.parse_args()
    if a.verify_sources:
        verify_sources()
    updates, failures = run()
    text = render(updates, failures)
    print(text)
    if a.notify and (updates or failures or a.always):
        token = notify.credential("TELEGRAM_BOT_TOKEN", "봇 토큰 (화면에 보이지 않아요): ", True)
        chat_id = notify.credential("TELEGRAM_CHAT_ID", "chat_id: ", False)
        notify.send(token, chat_id, text)
        print("발송했어요.")


if __name__ == "__main__":
    main()
