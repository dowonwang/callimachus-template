"""봇에게 메시지를 보낸 대화의 chat_id를 확인한다.

사용법: python3 scripts/telegram_chat_id.py
토큰은 화면에 표시되지 않게 입력받고, 어디에도 저장하지 않는다.
"""
import getpass
import json
import urllib.error
import urllib.request


def main():
    token = getpass.getpass("봇 토큰 붙여넣고 Enter (화면에 보이지 않아요): ").strip()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"요청 실패 (HTTP {e.code}). 토큰을 다시 확인하세요.")
    except Exception as e:  # 토큰이 오류 메시지에 섞이지 않도록 종류만 출력
        raise SystemExit(f"연결 실패: {type(e).__name__}")

    chats = {}
    for update in data.get("result", []):
        chat = (update.get("message") or {}).get("chat")
        if chat:
            chats[chat["id"]] = chat.get("first_name") or chat.get("title") or ""
    if not chats:
        raise SystemExit("받은 메시지가 없어요. 봇 대화창에서 아무 메시지나 보낸 뒤 다시 실행하세요.")
    for chat_id, name in chats.items():
        print(f"chat_id: {chat_id}  ({name})")


if __name__ == "__main__":
    main()
