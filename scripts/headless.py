"""`claude -p`로 퀴즈를 출제하고 채점한다 (텔레그램 봇용).

호출마다 새 세션이다. 볼트는 읽기만 하며, 파일 기록은 quiz_log.py가 한다.
출제·채점 기준과 모델·추론 수준은 .claude/agents/callimachus-quiz.md를 그대로 쓴다.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_runtime  # noqa: E402
import fm  # noqa: E402
import vault  # noqa: E402

AGENT_FILE = ".claude/agents/callimachus-quiz.md"
TIMEOUT = 300
MAX_BUDGET_USD = "1"
# 자식 프로세스에 넘기지 않는 환경 변수: API 키가 있으면 구독 대신 그 키로 과금되고, 봇 토큰은 필요가 없다
DROP_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
            "GITHUB_TOKEN")


class HeadlessError(Exception):
    pass


def _obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_S = {"type": "string"}
_TYPE = {"type": "string", "enum": ["choice", "short"]}
QUIZ_SCHEMA = _obj({"questions": {"type": "array", "items": _obj({
    "type": _TYPE, "concept": _S, "weak_point": _S, "text": _S,
    "options": {"type": "array", "items": _S}})}})
GRADE_SCHEMA = _obj({"results": {"type": "array", "items": _obj({
    "no": {"type": "integer"}, "correct": {"type": "boolean"}, "point": _S, "gist": _S, "reason": _S,
    "explanation": _S, "misunderstood": _S, "understanding": _S, "section": _S})}})


def child_env():
    """claude에 넘길 환경. 저장해 둔 장기 토큰이 있으면 그것으로 로그인한다."""
    env = {k: v for k, v in os.environ.items() if k not in DROP_ENV}
    token = bot_runtime.load_secrets().get("claude_token")
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    return env


def auth_status():
    """`claude auth status`의 결과. 확인할 수 없으면 None."""
    claude = shutil.which("claude")
    if not claude:
        return None
    try:
        r = subprocess.run([claude, "auth", "status", "--json"], env=child_env(), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        data = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return data if isinstance(data, dict) and "loggedIn" in data else None


def call(prompt, schema, root=vault.ROOT):
    claude = shutil.which("claude")
    if not claude:
        raise HeadlessError("claude 명령을 찾지 못했어요.")
    text = (Path(root) / AGENT_FILE).read_text(encoding="utf-8")
    fm_text, system = fm.split(text)
    agent = fm.parse(fm_text or "")
    # --allowedTools를 주지 않는다: 작업 폴더와 볼트 밖의 파일 읽기는 dontAsk 모드에서 거부된다
    cmd = [claude, "-p", "--system-prompt", system, "--model", str(agent.get("model") or "sonnet"),
           "--effort", str(agent.get("effort") or "medium"), "--add-dir", str(root),
           "--tools", "Read,Glob,Grep", "--permission-mode", "dontAsk", "--strict-mcp-config",
           "--disable-slash-commands", "--no-session-persistence", "--output-format", "json",
           "--json-schema", json.dumps(schema), "--max-budget-usd", MAX_BUDGET_USD]
    env = child_env()
    with tempfile.TemporaryDirectory(prefix="callimachus-bot-") as cwd:
        try:
            r = subprocess.run(cmd, input=prompt, cwd=cwd, env=env, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            raise HeadlessError(f"Claude 응답이 {TIMEOUT}초 안에 오지 않았어요.")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise HeadlessError("Claude 실행 실패: " + (r.stderr or r.stdout).strip()[:300])
    if r.returncode != 0 or data.get("is_error") or not isinstance(data.get("structured_output"), dict):
        detail = str(data.get("result") or data.get("subtype") or "결과 없음")
        hint = ""
        if any(word in detail.lower() for word in ("authenticat", "login", "oauth")):
            hint = "\n컴퓨터의 터미널에서 claude auth login을 실행한 뒤 다시 시도해 주세요."
        raise HeadlessError("Claude가 결과를 만들지 못했어요: " + detail[:300] + hint)
    return data["structured_output"]


def generate(note, mode, open_points, root=vault.ROOT, run=call):
    """note: 볼트 기준 상대 경로. mode: 'review' | 'weak'"""
    if mode == "weak":
        task = ("오답노트 복습 출제. 아래 미해결 오답 포인트만 묻고, 포인트마다 1~2문제를 새로 낸다.\n"
                f"미해결 오답 포인트: {json.dumps(open_points, ensure_ascii=False)}")
    else:
        task = ("일반 복습 출제. review.md의 출제 규칙대로 객관식 3개와 주관식 2개를 낸다.\n"
                f"미해결 오답 포인트: {json.dumps(open_points, ensure_ascii=False)}")
    prompt = (f"볼트 절대 경로: {root}\n작업 종류: {task}\n대상 노트: {note}\n"
              "type은 객관식 choice, 주관식 short다. choice의 options에는 번호를 붙이지 않은 보기 4개를 담고, "
              "short의 options는 비운다. 미해결 오답 포인트를 다시 묻는 문제는 weak_point에 위 목록의 이름을 "
              "그대로 적고, 아니면 빈 문자열로 둔다. text에는 문제만 담고 정답이나 힌트를 쓰지 않는다.")
    questions = []
    for q in run(prompt, QUIZ_SCHEMA, root).get("questions", []):
        options = [str(o).strip() for o in q.get("options", [])] if q["type"] == "choice" else []
        if not str(q.get("text", "")).strip() or (q["type"] == "choice" and not 2 <= len(options) <= 6):
            raise HeadlessError("문제 형식이 올바르지 않아요.")
        weak = q.get("weak_point") if q.get("weak_point") in open_points else ""
        questions.append({"no": len(questions) + 1, "type": q["type"], "concept": str(q.get("concept", "")),
                          "weak_point": weak, "text": q["text"].strip(), "options": options})
    if not questions:
        raise HeadlessError("만들어진 문제가 없어요.")
    return questions


def describe(questions, answers):
    blocks = []
    for q, answer in zip(questions, answers):
        lines = [f"Q{q['no']} [{q['type']}] 개념 포인트: {q['concept']}"]
        if q["weak_point"]:
            lines.append(f"다시 묻는 미해결 포인트: {q['weak_point']}")
        lines.append(q["text"])
        lines += [f"{i}. {o}" for i, o in enumerate(q["options"], 1)]
        lines.append(f"사용자 답: {answer}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def grade(note, questions, answers, known_points, objections=(), previous=None, root=vault.ROOT, run=call):
    prompt = (
        f"볼트 절대 경로: {root}\n작업 종류: 채점\n대상 노트: {note}\n"
        f"퀴즈 파일에 이미 있는 오답 포인트 이름: {json.dumps(known_points, ensure_ascii=False)}\n"
        "문제마다 결과를 하나씩 담는다. point는 묻는 개념 포인트의 짧은 명사구이며, 위 목록에 같은 개념이 있으면 "
        "그 이름을 그대로 쓴다. gist와 reason은 나중에 보기 없이 읽는 기록이므로 보기 번호와 정답을 쓰지 않는다. "
        "gist는 문제 요지 한 줄,explanation은 사용자에게 보여줄 정답과 이유 한두 줄이다. "
        "틀린 문제는 reason(무엇이 빠졌거나 틀렸는지 짧게), misunderstood(사용자가 어떻게 잘못 알았는지), "
        "understanding(올바른 이해), section(근거가 있는 노트의 제목 문구, # 없이)을 채우고, "
        "맞힌 문제는 이 네 항목을 빈 문자열로 둔다.\n\n"
        + describe(questions, answers))
    if objections:
        before = [{"no": r["no"], "correct": r["correct"], "reason": r["reason"]} for r in previous or []]
        prompt += (f"\n\n이전 판정: {json.dumps(before, ensure_ascii=False)}\n사용자 이의: "
                   f"{json.dumps(list(objections), ensure_ascii=False)}\n"
                   "이의를 노트 본문과 대조해 다시 판정한다. 본문 근거가 없으면 판정을 바꾸지 않는다.")
    found = {r.get("no"): r for r in run(prompt, GRADE_SCHEMA, root).get("results", [])}
    if set(found) != {q["no"] for q in questions}:
        raise HeadlessError("채점 결과의 문제 번호가 출제한 문제와 달라요.")
    results = []
    for q, answer in zip(questions, answers):
        r = dict(found[q["no"]])
        r["type"] = q["type"]
        if answer == "모름":
            r["correct"] = False
        if q["weak_point"]:  # 다시 묻는 포인트의 이름은 모델의 표현에 맡기지 않는다
            r["point"] = q["weak_point"]
        elif not r.get("point"):
            r["point"] = q["concept"]
        results.append(r)
    return results
