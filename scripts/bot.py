"""텔레그램에서 복습을 푸는 봇. 내 컴퓨터에서 실행해 두는 동안만 동작한다.

사용법:
  python3 scripts/bot.py            # 실행 (끝내려면 Ctrl+C)
  python3 scripts/bot.py --setup    # 봇 토큰과 chat_id를 이 컴퓨터에 저장 (매번 입력하지 않으려면)
  python3 scripts/bot.py --forget   # 저장한 값 삭제
  내 파일과 분리해 계속 실행하려면 docker/ 구성을 쓴다 (README)
비밀 값은 환경변수 TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID → 저장한 파일 → 터미널 입력 순으로 찾는다.
토큰은 화면에 보이지 않게 입력받고 로그에 남기지 않는다.

텔레그램 명령: 복습 시작(/review), 오답노트(/weak), 상태(/status), 중단(/stop)
허용한 chat_id의 개인 대화만 처리한다. 진행 상태는 볼트 밖의 파일에 저장해 다시 켜면 이어서 한다.
  기본 위치: ~/.config/callimachus/bot_state.json (환경변수 CALLIMACHUS_BOT_STATE로 변경)
"""
import argparse
import datetime as dt
import getpass
import hashlib
import json
import os
import secrets
import signal
import sys
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_runtime  # noqa: E402
import due  # noqa: E402
import fm  # noqa: E402
import headless  # noqa: E402
import lock  # noqa: E402
import notify  # noqa: E402
import quiz_log  # noqa: E402
import sync  # noqa: E402
import vault  # noqa: E402

EXPIRE_SECONDS = 24 * 60 * 60
CHUNK = 4000
POLL_SECONDS = 50
AUTH_CHECK_SECONDS = 60 * 60
EXPIRY_WARN_DAYS = 3
TOKEN_WARN_DAYS = 330  # claude setup-token의 장기 토큰은 1년
UNKNOWN = "모름"
COMMANDS = {
    "/review": "review", "복습 시작": "review", "복습시작": "review", "복습": "review",
    "/weak": "weak", "오답노트": "weak", "오답노트 복습": "weak",
    "/stop": "stop", "중단": "stop",
    "/status": "status", "상태": "status",
    "/start": "help", "/help": "help", "도움말": "help",
}
MENU = [("review", "오늘 복습 시작"), ("weak", "오답노트 복습"), ("status", "진행 상황"),
        ("stop", "진행 중인 복습 그만두기"), ("help", "명령 안내")]
HELP = ("복습 시작 (/review): 오늘 복습 대상 풀기\n오답노트 (/weak): 틀린 개념만 풀기\n"
        "상태 (/status): 진행 상황\n중단 (/stop): 진행 중인 복습 그만두기")


class Telegram:
    def __init__(self, token):
        self._base = f"https://api.telegram.org/bot{token}/"

    def call(self, method, params, timeout=20):
        req = urllib.request.Request(self._base + method, data=json.dumps(params).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        if not data.get("ok"):
            raise RuntimeError(f"텔레그램이 {method} 요청을 거절했어요.")
        return data["result"]


def split_text(text, size=CHUNK):
    parts = []
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        cut = cut if cut > 0 else size
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return parts + [text]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


class Bot:
    def __init__(self, api, chat_id, state_path, ai=headless, clock=time.time, root=vault.ROOT):
        self.api, self.chat_id, self.ai, self.clock, self.root = api, int(chat_id), ai, clock, Path(root)
        self.next_auth_check = 0
        self.state_path = Path(state_path)
        self.state = {"offset": None, "session": None}
        if self.state_path.exists():
            self.state.update(json.loads(self.state_path.read_text(encoding="utf-8")))

    # ---- 저장과 발송 ----
    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.state_path)

    @property
    def session(self):
        return self.state["session"]

    def say(self, text, buttons=None):
        """buttons: [[(글자, 종류, 값), ...], ...]"""
        parts = split_text(text)
        for i, part in enumerate(parts):
            params = {"chat_id": self.chat_id, "text": part}
            if buttons and i == len(parts) - 1:
                sid = self.session["id"] if self.session else "-"
                params["reply_markup"] = {"inline_keyboard": [
                    [{"text": label, "callback_data": f"{sid}|{kind}|{value}"} for label, kind, value in row]
                    for row in buttons]}
            self.api.call("sendMessage", params)

    # ---- 받은 업데이트 ----
    def handle(self, update):
        query = update.get("callback_query")
        message = query.get("message") if query else update.get("message")
        sender = (query or message or {}).get("from") or {}
        chat = (message or {}).get("chat") or {}
        if chat.get("id") != self.chat_id or chat.get("type") != "private" or sender.get("id") != self.chat_id:
            return  # 허용하지 않은 대화에는 아무 반응도 하지 않는다
        self.expire()
        if query:
            try:
                self.api.call("answerCallbackQuery", {"callback_query_id": query["id"]})
            except urllib.error.HTTPError:
                pass  # 오래된 버튼은 텔레그램이 응답을 받지 않는다
            self.on_button(str(query.get("data", "")))
        else:
            self.on_text(str(message.get("text", "")).strip())

    def expire(self):
        s = self.session
        if s and s["step"] not in ("unpushed", "recording") and self.clock() - s["updated"] > EXPIRE_SECONDS:
            self.state["session"] = None
            self.say("하루가 지난 복습은 기록하지 않고 정리했어요.")

    def touch(self, step):
        self.session["step"] = step
        self.session["updated"] = self.clock()

    def on_text(self, text):
        command = COMMANDS.get(text.lower())
        if command in ("review", "weak"):
            self.start(command)
        elif command == "stop":
            self.stop()
        elif command == "status":
            self.status()
        elif command == "help":
            self.say(HELP)
        elif self.session and self.session["step"] == "answering":
            q = self.current_question()
            if not text:
                self.say("글자로 답해 주세요.")
            elif q["type"] == "choice" and text != UNKNOWN:
                if text.isdigit() and 1 <= int(text) <= len(q["options"]):
                    self.answer(f"{int(text)}번")
                else:
                    self.say("객관식은 버튼이나 보기 번호로 답해 주세요.")
            else:
                self.answer(text)
        elif self.session and self.session["step"] == "objecting" and text:
            self.session["objections"].append(text)
            self.touch("grading")
        else:
            self.say(HELP)

    def on_button(self, data):
        sid, _, rest = data.partition("|")
        kind, _, value = rest.partition("|")
        s = self.session
        if not s or sid != s["id"]:
            return self.say("지난 버튼이에요. '상태'로 확인해 주세요.")
        step = s["step"]
        if kind == "ans" and step == "answering":
            qno, _, choice = value.partition(":")
            if qno == str(self.current_question()["no"]):
                self.answer(UNKNOWN if choice == "0" else f"{choice}번")
        elif kind == "record" and step == "confirm":
            self.record()
        elif kind == "object" and step == "confirm":
            self.touch("objecting")
            self.say("어느 문제가 왜 맞다고 생각하는지 보내 주세요.")
        elif kind == "skip" and step in ("confirm", "objecting"):
            self.next_note("기록하지 않았어요.")
        elif kind == "next" and step == "between":
            self.touch("generating")
        elif kind == "retry" and step == "failed":
            self.touch(s["retry"])
        elif kind == "push" and step == "unpushed":
            self.push()
        elif kind == "stop":
            self.stop()

    # ---- 진행 ----
    def start(self, mode):
        if self.session:
            self.say("진행 중인 복습이 있어요. 그만두려면 '중단'이라고 보내세요.")
            return self.prompt()
        try:
            sync.pull()
        except sync.SyncError as e:
            return self.say(f"최신 내용을 받지 못해 시작하지 않았어요.\n{e}")
        items = due.collect(self.root, weak_only=(mode == "weak"))
        total = len(items)
        limit = vault.load_config(self.root)["daily_limit"]
        if mode == "review" and limit > 0:
            items = items[:limit]
        if not items:
            return self.say("미해결 오답 포인트가 없어요." if mode == "weak" else "오늘 복습할 노트가 없어요.")
        self.state["session"] = {
            "id": secrets.token_hex(3), "mode": mode, "index": 0, "step": "generating", "updated": self.clock(),
            "queue": [{"path": it["path"], "title": it["title"]} for it in items],
        }
        lines = [f"{i}. {it['title']}" for i, it in enumerate(items, 1)]
        head = "오답노트 복습" if mode == "weak" else f"오늘 복습 {len(items)}개 (전체 대상 {total}개)"
        self.say(head + "\n" + "\n".join(lines))

    def note(self):
        return self.session["queue"][self.session["index"]]

    def quiz_path(self):
        return vault.quiz_path_for(self.root / self.note()["path"], self.root)

    def current_question(self):
        return self.session["questions"][len(self.session["answers"])]

    def answer(self, value):
        self.session["answers"].append(value)
        if len(self.session["answers"]) < len(self.session["questions"]):
            self.touch("answering")
            self.prompt()
        else:
            self.touch("grading")

    def advance(self):
        """사용자 입력 없이 진행할 일(출제, 채점)을 한다. 다시 켠 뒤에도 같은 함수로 이어 간다."""
        s = self.session
        if not s or s["step"] not in ("generating", "grading"):
            return
        step = s["step"]
        note = self.note()
        try:
            if step == "generating":
                self.say(f"'{note['title']}' 문제를 만들고 있어요.")
                open_points, _ = quiz_log.quiz_points(self.quiz_path())
                if s["mode"] == "weak" and not open_points:
                    return self.next_note(f"'{note['title']}'에는 남은 오답 포인트가 없어요.")
                s["questions"] = self.ai.generate(note["path"], s["mode"], open_points, root=self.root)
                s["answers"], s["objections"], s["results"] = [], [], None
                self.touch("answering")
            else:
                self.say("채점하고 있어요.")
                open_points, done_points = quiz_log.quiz_points(self.quiz_path())
                s["results"] = self.ai.grade(
                    note["path"], s["questions"], s["answers"], open_points + done_points,
                    objections=s["objections"], previous=s.get("results"), root=self.root)
                self.touch("confirm")
        except urllib.error.URLError:
            raise  # 텔레그램 연결 문제는 단계를 유지하고 다시 한다
        except Exception as e:
            s["retry"] = step
            self.touch("failed")
            reason = str(e) if isinstance(e, headless.HeadlessError) else f"처리 중 오류 ({type(e).__name__})"
            self.say(reason, [[("다시 시도", "retry", ""), ("중단", "stop", "")]])
            return
        self.save()
        self.prompt()

    def prompt(self):
        """지금 단계에서 사용자에게 필요한 메시지를 (다시) 보낸다."""
        s = self.session
        if not s:
            return
        step = s["step"]
        if step == "answering":
            q = self.current_question()
            head = f"[{s['index'] + 1}/{len(s['queue'])}] {self.note()['title']} — Q{q['no']}/{len(s['questions'])}"
            if q["type"] == "choice":
                body = "\n\n".join(f"{i}. {o}" for i, o in enumerate(q["options"], 1))  # 보기 사이에 빈 줄
                numbers = [(str(i), "ans", f"{q['no']}:{i}") for i in range(1, len(q["options"]) + 1)]
                self.say(f"{head}\n\n{q['text']}\n\n{body}", [numbers, [(UNKNOWN, "ans", f"{q['no']}:0")]])
            else:
                self.say(f"{head}\n\n{q['text']}\n\n답을 메시지로 보내 주세요.",
                         [[(UNKNOWN, "ans", f"{q['no']}:0")]])
        elif step == "confirm":
            self.say(self.result_text(), [[("기록하기", "record", ""), ("이의 있음", "object", "")],
                                          [("기록 안 함", "skip", "")]])
        elif step == "objecting":
            self.say("이의 내용을 메시지로 보내 주세요.", [[("기록 안 함", "skip", "")]])
        elif step == "between":
            self.say(f"다음: {self.note()['title']}", [[("다음 노트", "next", ""), ("그만", "stop", "")]])
        elif step == "failed":
            self.say("직전 작업이 실패했어요.", [[("다시 시도", "retry", ""), ("중단", "stop", "")]])
        elif step == "unpushed":
            self.say("기록은 컴퓨터에 있고 GitHub에는 아직 올라가지 않았어요.",
                     [[("다시 올리기", "push", ""), ("그만", "stop", "")]])

    def result_text(self):
        s = self.session
        results = s["results"]
        right = sum(r["correct"] for r in results)
        lines = [f"{self.note()['title']}: {right}/{len(results)} ({round(right / len(results), 2)})"]
        for r, answer in zip(results, s["answers"]):
            lines.append(f"\nQ{r['no']} {'정답' if r['correct'] else '오답'} (내 답: {answer})")
            if not r["correct"]:
                lines.append(r["explanation"])
        return "\n".join(lines)

    # ---- 기록 ----
    def files(self):
        return [self.note()["path"], self.quiz_path().relative_to(self.root).as_posix()]

    def record(self):
        try:
            with lock.vault_lock(self.root):  # 확인, 받기, 쓰기, 올리기를 한 덩어리로 한다
                self._record()
        except lock.LockBusy as e:
            self.say(str(e), [[("기록하기", "record", ""), ("기록 안 함", "skip", "")]])

    def _record(self):
        s = self.session
        try:
            files = self.files()
            if sync.git("status", "--porcelain", "--", *files, root=self.root).stdout.strip():
                return self.say("이 노트에 커밋하지 않은 변경이 있어 기록하지 않았어요. 컴퓨터에서 작업을 마친 뒤 "
                                "'상태'를 보내 다시 기록해 주세요.")
            sync.pull()
            s["before_digest"] = digest(self.quiz_path())
            self.touch("recording")
            self.save()
            done = quiz_log.record(self.note()["path"], s["results"], s["mode"], root=self.root)
        except (sync.SyncError, OSError, ValueError, SystemExit) as e:
            if s["step"] == "recording":
                return self.recover()
            return self.say(f"기록하지 못했어요.\n{e}")
        label = "review" if s["mode"] == "review" else "review(오답노트)"
        s["commit"] = f"{label}: {self.note()['title']} {done['correct']}/{done['total']}"
        s["files"] = self.files()
        lines = [f"기록했어요: {done['correct']}/{done['total']}"]
        if done["after"]:
            lines.append(f"이해도 {done['before']} → {done['after']['understanding']}, "
                         f"다음 복습 {done['after']['next_review']}")
        lines.append("미해결: " + (", ".join(done["weak_points"]) or "없음"))
        s["summary"] = "\n".join(lines)
        self.touch("unpushed")
        self.save()
        self.push()

    def push(self):
        s = self.session
        try:
            sync.push(s["commit"], s["files"])
        except sync.SyncError as e:
            return self.say(f"{s['summary']}\n\nGitHub에 올리지 못했어요.\n{e}",
                            [[("다시 올리기", "push", ""), ("그만", "stop", "")]])
        self.next_note(s["summary"] + "\nGitHub에 올렸어요.")

    def recover(self):
        """기록 도중 멈췄을 때: 파일이 바뀌었으면 올리기 단계로, 아니면 확인 단계로 돌아간다."""
        s = self.session
        if digest(self.quiz_path()) == s.get("before_digest"):
            self.touch("confirm")
            return self.say("기록하다가 멈췄고 파일은 바뀌지 않았어요. '상태'를 보내 다시 기록해 주세요.")
        files = self.files()
        self.state["session"] = None
        self.say("기록하다가 멈춰 파일이 일부만 바뀌었을 수 있어요. 컴퓨터에서 다음 파일을 확인해 주세요.\n"
                 + "\n".join(files))

    def next_note(self, message):
        s = self.session
        s["index"] += 1
        if s["index"] >= len(s["queue"]):
            self.state["session"] = None
            return self.say(message + "\n\n복습을 마쳤어요.")
        self.touch("between")
        self.say(message)
        self.prompt()

    def stop(self):
        s = self.session
        if not s:
            return self.say("진행 중인 복습이 없어요.")
        self.state["session"] = None
        if s["step"] == "unpushed":
            self.say("그만뒀어요. 마지막 기록은 컴퓨터에만 있고 GitHub에는 올라가지 않았어요.")
        else:
            self.say("그만뒀어요. 끝내지 않은 노트는 기록하지 않았어요.")

    def status(self):
        s = self.session
        if s:
            self.say(f"진행 중: {s['index'] + 1}/{len(s['queue'])} {self.note()['title']}")
            return self.prompt()
        items = due.collect(self.root)
        weak = due.collect(self.root, weak_only=True)
        self.say(f"진행 중인 복습이 없어요.\n복습 대상 {len(items)}개, 오답 포인트가 있는 노트 {len(weak)}개 "
                 "(마지막으로 받은 내용 기준)")

    # ---- 알림 ----
    def alert(self, key, text):
        """같은 문제는 하루에 한 번만 알린다."""
        today = dt.date.fromtimestamp(self.clock()).isoformat()
        sent = self.state.setdefault("alerts", {})
        if sent.get(key) == today:
            return
        self.say(text)
        sent[key] = today
        self.save()

    def check_auth(self):
        check = getattr(self.ai, "auth_status", None)
        if not check or self.clock() < self.next_auth_check:
            return
        self.next_auth_check = self.clock() + AUTH_CHECK_SECONDS
        status = check()
        if status is None:
            return
        if not status.get("loggedIn"):
            return self.alert("auth", "컴퓨터의 Claude 로그인이 만료돼 문제를 만들 수 없어요.\n"
                                      "터미널에서 claude auth login을 실행해 주세요.")
        now = dt.datetime.fromtimestamp(self.clock(), dt.timezone.utc)
        saved = bot_runtime.load_secrets()
        if saved.get("claude_token") or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):  # 장기 토큰
            created = vault.to_date(saved.get("claude_token_saved")
                                    or os.environ.get("CALLIMACHUS_CLAUDE_TOKEN_DATE"))
            if created and (now.date() - created).days >= TOKEN_WARN_DAYS:
                self.alert("token", "저장한 Claude 장기 토큰이 곧 만료돼요. claude setup-token으로 새로 만들고 "
                                    "봇의 --setup을 다시 실행해 주세요.")
            return
        try:
            ends = dt.datetime.fromisoformat(str(status.get("loginExpiresAt")).replace("Z", "+00:00"))
        except ValueError:
            return
        if (ends - now).total_seconds() < EXPIRY_WARN_DAYS * 86400:
            self.alert("expiry", f"컴퓨터의 Claude 로그인이 곧 만료돼요 ({ends.astimezone().date().isoformat()}). "
                                 "터미널에서 claude auth login을 실행해 주세요.")

    def report(self, error):
        """예상하지 못한 오류를 로그와 텔레그램에 남긴다. 토큰이 섞이지 않도록 종류와 위치만 적는다."""
        frames = traceback.extract_tb(error.__traceback__)
        where = f"{Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "위치 미상"
        summary = f"{type(error).__name__} ({where})"
        print(f"오류: {summary}", flush=True)
        try:
            self.alert(f"error:{summary}", f"봇에서 오류가 났어요: {summary}\n컴퓨터의 로그를 확인해 주세요.")
        except Exception as e:
            print(f"오류 알림 실패: {type(e).__name__}", flush=True)

    # ---- 실행 ----
    def lock_down(self):
        """남에게 보이는 부분을 줄인다: 그룹 초대를 막고 소개 글을 비운다. 실패해도 봇은 계속 동작한다."""
        for method, params in (("setMySettings", {"can_join_groups": False}),
                               ("setMyDescription", {"description": ""}),
                               ("setMyShortDescription", {"short_description": ""})):
            try:
                self.api.call(method, params)
            except urllib.error.HTTPError as e:
                if e.code not in (400, 404):  # 404: 이 요청을 아직 지원하지 않는 서버
                    raise
                print(f"봇 설정 {method} 실패 (HTTP {e.code})", flush=True)
        if self.api.call("getMe", {}).get("can_join_groups"):
            print("아직 그룹에 초대할 수 있어요. BotFather에서 /setjoingroups → Disable로 바꿔 주세요.", flush=True)

    def register_menu(self):
        """입력창의 / 메뉴에 명령을 등록한다. 내 대화에만 보이게 한다."""
        try:
            self.api.call("setMyCommands", {
                "commands": [{"command": c, "description": d} for c, d in MENU],
                "scope": {"type": "chat", "chat_id": self.chat_id}})
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            print("명령 메뉴를 등록하지 못했어요 (HTTP 400). 명령은 직접 입력해도 돼요.", flush=True)

    def resume(self):
        s = self.session
        if not s:
            return
        if s["step"] == "recording":
            self.recover()
        elif s["step"] not in ("generating", "grading"):
            self.say("봇을 다시 켰어요. 이어서 진행할게요.")
            self.prompt()
        self.save()

    def poll_once(self):
        if self.state["offset"] is None:  # 처음 실행: 쌓여 있던 메시지는 처리하지 않는다
            old = self.api.call("getUpdates", {"offset": -1, "timeout": 0})
            self.state["offset"] = old[-1]["update_id"] + 1 if old else 0
            self.save()
        updates = self.api.call("getUpdates", {
            "offset": self.state["offset"], "timeout": POLL_SECONDS,
            "allowed_updates": ["message", "callback_query"]}, timeout=POLL_SECONDS + 10)
        for update in updates:
            try:
                self.handle(update)
            except urllib.error.HTTPError as e:
                if e.code in (401, 404, 409, 429) or e.code >= 500:
                    raise
                print(f"텔레그램이 요청을 거절함: HTTP {e.code}", flush=True)
            except urllib.error.URLError:
                raise  # 연결 문제는 offset을 넘기지 않고 다시 받는다
            except Exception as e:
                print(f"처리 중 오류: {type(e).__name__}", flush=True)
                self.say(f"처리하지 못했어요 ({type(e).__name__}). '상태'로 확인해 주세요.")
            self.state["offset"] = update["update_id"] + 1
            self.save()
            self.advance()
            self.save()

    def start_up(self):
        self.lock_down()
        self.register_menu()
        if self.state.get("running"):
            self.say("봇이 정상적으로 끝나지 않아 다시 시작했어요.")
        self.state["running"] = True
        self.resume()
        self.save()

    def shut_down(self):
        self.state["running"] = False
        self.save()

    def run(self):
        started = False
        delay = 2
        while True:
            try:
                if not started:
                    self.start_up()
                    started = True
                self.check_auth()
                self.advance()
                self.save()
                self.poll_once()
                delay = 2
                continue
            except urllib.error.HTTPError as e:
                if e.code in (401, 404):
                    print("텔레그램이 토큰을 거절했어요. --setup으로 토큰을 다시 저장하세요.", flush=True)
                    return  # 다시 시작해도 같으므로 정상 종료한다
                print(f"텔레그램 오류 HTTP {e.code}", flush=True)
                if e.code == 409:
                    delay = 60
                    try:
                        self.alert("conflict", "같은 봇을 받는 다른 프로그램이 있어요. 봇은 한 곳에서만 실행해 주세요.")
                    except Exception:
                        pass
            except (urllib.error.URLError, OSError) as e:  # 토큰이 섞이지 않도록 종류만 출력
                print(f"연결 실패: {type(e).__name__}", flush=True)
            except Exception as e:
                self.report(e)
                delay = max(delay, 30)
            time.sleep(delay)
            delay = min(delay * 2, 60)


def setup():
    saved = bot_runtime.load_secrets()
    print("입력한 값은 이 컴퓨터의 본인 전용 파일에 저장해요. 그대로 두려면 Enter.")
    token = getpass.getpass("봇 토큰 (화면에 보이지 않아요): ").strip() or saved.get("telegram_token")
    chat_id = input("chat_id: ").strip() or saved.get("chat_id")
    if not token or not str(chat_id or "").lstrip("-").isdigit():
        sys.exit("봇 토큰과 숫자 chat_id가 필요해요. 저장하지 않았어요.")
    data = {**saved, "telegram_token": token, "chat_id": int(chat_id)}
    claude = getpass.getpass("Claude 장기 토큰 (선택, claude setup-token. 없으면 Enter): ").strip()
    if claude:
        data.update(claude_token=claude, claude_token_saved=dt.date.today().isoformat())
    print(f"저장했어요: {bot_runtime.save_secrets(data)}")


def credentials():
    saved = bot_runtime.load_secrets()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() or saved.get("telegram_token")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or saved.get("chat_id")
    if (not token or not chat_id) and not (sys.stdin and sys.stdin.isatty()):
        return None, None
    token = token or notify.credential("TELEGRAM_BOT_TOKEN", "봇 토큰 (화면에 보이지 않아요): ", True)
    chat_id = chat_id or notify.credential("TELEGRAM_CHAT_ID", "chat_id: ", False)
    return token, chat_id


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--setup", action="store_true")
    group.add_argument("--forget", action="store_true")
    a = ap.parse_args()
    if a.setup:
        return setup()
    if a.forget:
        path = bot_runtime.secrets_path()
        if path.exists():
            path.unlink()
        return print("저장한 값을 지웠어요.")
    token, chat_id = credentials()
    if not token:
        return print("저장한 토큰이 없어요. 터미널에서 python3 scripts/bot.py --setup을 먼저 실행하세요.")
    instance = bot_runtime.single_instance()
    if not instance:
        return print("이 컴퓨터에서 봇이 이미 실행 중이에요. 실행 중인 다른 터미널을 확인하세요.")
    awake = bot_runtime.keep_awake()
    if os.environ.get("CALLIMACHUS_CONTAINER"):
        # 컨테이너의 기본 시간대는 UTC다. 로그, 알림 날짜, 커밋 시각을 볼트의 시간대에 맞춘다
        os.environ["TZ"] = vault.load_config()["timezone"]
        time.tzset()
        sleep_note = "컨테이너에서는 처리하지 않음 (내 컴퓨터가 잠들면 멈춤)"
    else:
        sleep_note = "켜짐" if awake else "적용 못 함"
    state = os.environ.get("CALLIMACHUS_BOT_STATE") or bot_runtime.CONFIG_DIR / "bot_state.json"
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M} 봇을 시작했어요. 볼트: {vault.ROOT}\n"
          f"자동 잠자기 방지: {sleep_note}\n"
          "텔레그램에서 '복습 시작'을 보내세요. 끝내려면 Ctrl+C.", flush=True)

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)  # 컨테이너를 끄거나 로그아웃할 때
    bot = Bot(Telegram(token), chat_id, state)
    try:
        bot.run()
    except KeyboardInterrupt:
        print("\n봇을 끝냈어요.")
    bot.shut_down()


if __name__ == "__main__":
    main()
