"""오늘 복습할 노트를 텔레그램으로 보낸다.

사용법:
  python3 scripts/notify.py              # 복습 대상이 있으면 발송, 없으면 아무것도 보내지 않음
  python3 scripts/notify.py --dry-run    # 보내지 않고 메시지만 출력
  python3 scripts/notify.py --test       # 연결 확인용 메시지 발송

환경변수 TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID를 사용한다.
없으면 터미널에서 직접 입력받고(토큰은 화면에 보이지 않음) 어디에도 저장하지 않는다.
"""
import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import due  # noqa: E402
import vault  # noqa: E402

MAX_LEN = 4096  # 텔레그램 메시지 최대 길이


def build_message(items, total, today):
    head = f"오늘 복습 {len(items)}개 ({today.isoformat()})"
    if total > len(items):
        head += f" / 전체 대상 {total}개"
    blocks = [head]
    for i, it in enumerate(items, 1):
        state = "새 노트" if it["review_count"] == 0 else f"이해도 {it['understanding']}"
        if it["overdue_days"] > 0:
            state += f", {it['overdue_days']}일 연체"
        lines = [f"{i}. {it['title']} ({state})"]
        if it["summary"]:
            lines.append(f"   {it['summary']}")
        if it["weak_points"]:
            lines.append(f"   미해결: {', '.join(it['weak_points'])}")
        blocks.append("\n".join(lines))
    blocks.append("텔레그램에서 '복습 시작'이라고 보내세요.\n"
                  "봇이 답하지 않으면 컴퓨터에서 봇을 실행하거나, Claude Code에서 /callimachus 오늘 복습하자")
    text = "\n\n".join(blocks)
    return text if len(text) <= MAX_LEN else text[: MAX_LEN - 1] + "…"


def credential(name, prompt, secret):
    value = os.environ.get(name, "").strip()
    if not value and sys.stdin.isatty():
        value = (getpass.getpass(prompt) if secret else input(prompt)).strip()
    if not value:
        sys.exit(f"{name} 값이 없어요.")
    return value


def send(token, chat_id, text):
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=15) as r:
            ok = json.load(r).get("ok")
    except urllib.error.HTTPError as e:
        sys.exit(f"발송 실패 (HTTP {e.code}). 401/404는 토큰, 400은 chat_id를 확인하세요.")
    except Exception as e:  # 토큰이 오류 메시지에 섞이지 않도록 종류만 출력
        sys.exit(f"연결 실패: {type(e).__name__}")
    if not ok:
        sys.exit("발송 실패: 텔레그램이 요청을 거절했어요.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()

    if a.test:
        text = "Callimachus 연결 테스트 메시지예요."
    else:
        items = due.collect()
        if not items:
            print("오늘 복습할 노트가 없어 보내지 않았어요.")
            return
        limit = vault.load_config()["daily_limit"]
        picked = items[:limit] if limit > 0 else items
        text = build_message(picked, len(items), vault.today())

    if a.dry_run:
        print(text)
        return
    token = credential("TELEGRAM_BOT_TOKEN", "봇 토큰 (화면에 보이지 않아요): ", True)
    chat_id = credential("TELEGRAM_CHAT_ID", "chat_id: ", False)
    send(token, chat_id, text)
    print("발송했어요.")


if __name__ == "__main__":
    main()
