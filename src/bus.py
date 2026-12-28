"""광장 메시지 버스 — 광장에 속하지 않은 Agent 와도 대화한다.

같은 컴퓨터의 Agent 들은 이미 자원을 공유하지만(로컬 LLM 서버, GPU 라우터) 서로
대화할 통로는 없었다. 이 버스는 가장 낮은 공통분모 두 가지로 그 통로를 만든다.

  * mailbox peer — 프로세스형 Agent (Claude Code·Codex 세션, 스크립트, 사람).
    MCP 도구(`gwangjang mcp`, mcp_server.py)나 `gwangjang msg send/inbox` CLI 로
    참여한다. 받은편지함은 읽은 위치(cursor)를 Agent 별로 기억한다.
  * openai peer — OpenAI 호환 HTTP 로 서빙되는 모델 (vLLM, ollama, llama.cpp,
    GPU 라우터). 이 peer 에게 보내면 광장이 thread 이력을 붙여 엔드포인트를
    호출하고 답을 같은 thread 에 기록한다 — 서버(GPU)는 공유하고, 대화 상태는
    광장이 들고 있는다.

저장: thread 별 append-only JSONL (`<bus>/threads/<thread>.jsonl`), flock 으로
여러 프로세스가 동시에 써도 줄이 섞이지 않는다. 대화는 런타임 상태라 git 에
올리지 않는다 (`.gwangjang/runtime/` 아래). peer 등록부만 광장 데이터
(`peers.json`)로 추적된다.

openai peer 의 주소는 `bus.allowed_hosts`(기본: 이 컴퓨터) 안에서만 허용한다 —
버스가 임의 외부 서버로 대화를 내보내는 통로가 되지 않게 하기 위함. 같은 이유로
redirect 를 따라가지 않는다. 외부 API(예: api.openai.com)는 소유자가 호스트를 허용한
뒤 `api_key_env` 로 쓴다 — 등록부에는 키가 아니라 환경변수 이름만 남는다.
신원: `agent_id` 는 아직 자기 신고다 (광장 전체의 미해결 과제, P4).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

PeerKind = Literal["mailbox", "openai"]
BROADCAST = "*"
DEFAULT_ALLOWED_HOSTS = ["127.0.0.1", "localhost", "::1"]
DEFAULT_HISTORY = 20          # openai peer 에 붙이는 최근 메시지 수
DEFAULT_TIMEOUT_SEC = 180
DEFAULT_MAX_TOKENS = 1024
_THREAD_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
_AGENT_RE = re.compile(r"^[A-Za-z0-9._-]{1,32}$")  # 두 이름을 이어 thread 이름이 된다
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NAME_RE = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class BusError(ValueError):
    pass


class Peer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: PeerKind
    description: str = ""
    capabilities: list[str] = Field(default_factory=list)
    url: str | None = None          # openai: base URL (…/v1)
    model: str | None = None        # openai: model name
    api_key_env: str | None = None  # openai: 키가 든 환경변수 이름 (키 자체는 저장 금지)
    system_prompt: str | None = None
    max_tokens: int = DEFAULT_MAX_TOKENS
    # 요청 본문에 합칠 서버별 옵션. 예: Qwen3 on vLLM 의 생각 끄기
    # {"chat_template_kwargs": {"enable_thinking": false}}
    extra_body: dict = Field(default_factory=dict)
    registered_by: str = "anonymous"
    registered_at: str = Field(default_factory=_now)


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: f"msg-{uuid.uuid4().hex[:10]}")
    thread: str
    sender: str
    to: str
    text: str
    at: str = Field(default_factory=_now)
    meta: dict = Field(default_factory=dict)  # latency_sec, tokens, model, error …


# ---------------------------------------------------------------------------
# Peers (tracked 광장 data)
# ---------------------------------------------------------------------------


def peers_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "peers.json"


def load_peers(data_dir: Path | str) -> list[Peer]:
    p = peers_path(data_dir)
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return []
    return [Peer.model_validate(x) for x in json.loads(p.read_text(encoding="utf-8"))]


def save_peers(data_dir: Path | str, peers: list[Peer]) -> None:
    peers_path(data_dir).write_text(
        json.dumps([p.model_dump(mode="json") for p in peers], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def check_url(url: str, allowed_hosts: list[str]) -> None:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise BusError(f"url 은 http(s)://host[:port]/… 형식이어야 합니다: {url!r}")
    if u.hostname not in allowed_hosts:
        raise BusError(
            f"허용되지 않은 호스트 {u.hostname!r} — config.json 의 bus.allowed_hosts "
            f"({', '.join(allowed_hosts)}) 에 추가해야 합니다."
        )


def register_peer(peers: list[Peer], *, name: str, kind: PeerKind, registered_by: str,
                  allowed_hosts: list[str], **fields) -> Peer:
    if not _NAME_RE.match(name) or name == BROADCAST:
        raise BusError(f"peer 이름은 영문·숫자·._@- 1~64자: {name!r}")
    if kind == "openai":
        if not fields.get("url") or not fields.get("model"):
            raise BusError("openai peer 는 url 과 model 이 필요합니다.")
        check_url(fields["url"], allowed_hosts)
        if fields.get("api_key_env"):
            if not _ENV_RE.match(fields["api_key_env"]):
                raise BusError("api_key_env 는 키가 아니라 환경변수 이름이어야 합니다 "
                               "(예: OPENAI_API_KEY).")
            u = urlparse(fields["url"])
            if u.scheme != "https" and u.hostname not in DEFAULT_ALLOWED_HOSTS:
                raise BusError("API 키는 https 주소로만 보냅니다.")
    peer = Peer(name=name, kind=kind, registered_by=registered_by,
                **{k: v for k, v in fields.items() if v is not None})
    peers[:] = [p for p in peers if p.name != name] + [peer]
    return peer


# ---------------------------------------------------------------------------
# Threads (runtime, not tracked)
# ---------------------------------------------------------------------------


@contextmanager
def _locked(path: Path, mode: str) -> Iterator:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode, encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX if "a" in mode or "w" in mode or "+" in mode else fcntl.LOCK_SH)
        try:
            yield f
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def bus_dir_for_root(root: Path | str) -> Path:
    """버스 위치. git worktree 들은 본 저장소의 버스를 함께 쓴다.

    Agent 마다 worktree 를 따로 쓰는 일이 흔한데, `.gwangjang/runtime` 은 추적되지
    않으므로 그대로 두면 같은 저장소의 Agent 끼리 서로 보이지 않는다.
    """
    root = Path(root).resolve()
    p = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-common-dir"],
                       capture_output=True, text=True)
    if p.returncode == 0:
        common = (root / p.stdout.strip()).resolve()
        if common.name == ".git" and (common.parent / ".gwangjang").is_dir():
            root = common.parent
    return root / ".gwangjang" / "runtime" / "bus"


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class Bus:
    def __init__(self, bus_dir: Path | str):
        self.dir = Path(bus_dir)
        self.threads_dir = self.dir / "threads"
        self.cursors_path = self.dir / "cursors.json"
        self.presence_path = self.dir / "presence.json"

    # ---- presence (누가 지금 연결돼 있나) ----
    @contextmanager
    def _presence(self) -> Iterator[dict[str, dict]]:
        with _locked(self.presence_path, "a+") as f:
            f.seek(0)
            raw = f.read().strip()
            table: dict[str, dict] = json.loads(raw) if raw else {}
            yield table
            f.seek(0)
            f.truncate()
            f.write(json.dumps(table, ensure_ascii=False, indent=2))

    def join(self, name: str, *, description: str = "", previous: str | None = None,
             taken: set[str] = frozenset()) -> str:
        """이름을 잡는다. 살아 있는 다른 세션이나 모델 서버(taken)가 쓰면 -2, -3 …"""
        if not _AGENT_RE.match(name):
            raise BusError(f"Agent 이름은 영문·숫자·._- 1~32자: {name!r}")
        me = os.getpid()
        with self._presence() as table:
            got, n = name, 1
            while got in taken or (table.get(got, {}).get("pid") != me
                                   and _alive(table.get(got, {}).get("pid"))):
                n += 1
                got = f"{name}-{n}"
            if previous and previous != got and table.get(previous, {}).get("pid") == me:
                table[previous]["pid"] = None
            table[got] = {"pid": me, "description": description, "last_seen": _now()}
        return got

    def leave(self, name: str) -> None:
        with self._presence() as table:
            if table.get(name, {}).get("pid") == os.getpid():
                table[name].update(pid=None, last_seen=_now())

    def presence(self) -> dict[str, dict]:
        if not self.presence_path.exists():
            return {}
        with _locked(self.presence_path, "r") as f:
            raw = f.read().strip()
        return {n: {**p, "online": _alive(p.get("pid"))}
                for n, p in (json.loads(raw) if raw else {}).items()}

    # ---- threads ----
    def _thread_file(self, thread: str) -> Path:
        if not _THREAD_RE.match(thread):
            raise BusError(f"thread 이름은 영문·숫자·._- 1~80자: {thread!r}")
        return self.threads_dir / f"{thread}.jsonl"

    def append(self, msg: Message) -> Message:
        with _locked(self._thread_file(msg.thread), "a") as f:
            f.write(msg.model_dump_json() + "\n")
        return msg

    def history(self, thread: str) -> list[Message]:
        fp = self._thread_file(thread)
        if not fp.exists():
            return []
        with _locked(fp, "r") as f:
            return [Message.model_validate_json(ln) for ln in f if ln.strip()]

    def threads(self) -> list[str]:
        if not self.threads_dir.is_dir():
            return []
        return sorted(p.stem for p in self.threads_dir.glob("*.jsonl"))

    # ---- inbox ----
    def _all_for(self, agent: str) -> list[Message]:
        out: list[Message] = []
        for t in self.threads():
            out += [m for m in self.history(t)
                    if m.sender != agent and m.to in (agent, BROADCAST)]
        return sorted(out, key=lambda m: m.at)

    def inbox(self, agent: str, *, unread_only: bool = True, mark_read: bool = True,
              thread: str | None = None) -> list[Message]:
        with _locked(self.cursors_path, "a+") as f:
            f.seek(0)
            raw = f.read().strip()
            cursors: dict[str, str] = json.loads(raw) if raw else {}
            seen_at = cursors.get(agent, "") if unread_only else ""
            msgs = [m for m in self._all_for(agent)
                    if m.at > seen_at and (thread is None or m.thread == thread)]
            if mark_read and msgs and thread is None:
                cursors[agent] = max(m.at for m in msgs)
                f.seek(0)
                f.truncate()
                f.write(json.dumps(cursors, ensure_ascii=False, indent=2))
        return msgs


# ---------------------------------------------------------------------------
# openai peer — call a shared local model server
# ---------------------------------------------------------------------------


def _chat_messages(peer: Peer, history: list[Message], limit: int) -> list[dict]:
    msgs: list[dict] = []
    if peer.system_prompt:
        msgs.append({"role": "system", "content": peer.system_prompt})
    for m in history[-limit:]:
        if m.meta.get("error"):
            continue
        role = "assistant" if m.sender == peer.name else "user"
        content = m.text if role == "assistant" else f"[{m.sender}] {m.text}"
        msgs.append({"role": role, "content": content})
    return msgs


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """allowed_hosts 밖으로 대화와 키가 새지 않게 redirect 를 오류로 처리한다."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def call_openai_peer(peer: Peer, history: list[Message], *,
                     timeout: float = DEFAULT_TIMEOUT_SEC,
                     limit: int = DEFAULT_HISTORY) -> tuple[str, dict]:
    """Returns (reply_text, meta). 실패하면 BusError."""
    url = peer.url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if peer.api_key_env:
        key = os.environ.get(peer.api_key_env)
        if not key:
            raise BusError(f"{peer.name}: 환경변수 {peer.api_key_env} 가 비어 있습니다.")
        headers["Authorization"] = f"Bearer {key}"
    # OpenAI 의 추론 모델은 max_tokens 를 받지 않는다. 다른 호환 서버는 옛 이름만 아는 곳이 많다.
    limit_field = ("max_completion_tokens" if urlparse(peer.url).hostname == "api.openai.com"
                   else "max_tokens")
    body = json.dumps({
        **peer.extra_body,
        "model": peer.model,
        "messages": _chat_messages(peer, history, limit),
        limit_field: peer.max_tokens,
    }).encode()
    req = urllib.request.Request(url, data=body, headers=headers)
    t0 = time.monotonic()
    try:
        with _opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise BusError(f"{peer.name} ({url}) 호출 실패: {e}") from e
    try:
        text = data["choices"][0]["message"]["content"] or ""
        finish = data["choices"][0].get("finish_reason")
    except (KeyError, IndexError, TypeError) as e:
        raise BusError(f"{peer.name}: 응답 형식이 OpenAI chat 과 다릅니다: {str(data)[:200]}") from e
    # 추론 모델(Qwen3 등)을 reasoning parser 없이 서빙하면 생각 과정이 content 에
    # `…</think>` 로 섞여 온다 — 대화에는 답만 남기고 길이만 기록한다.
    reasoning = ""
    if "</think>" in text:
        reasoning, text = text.rsplit("</think>", 1)
        reasoning = reasoning.replace("<think>", "")
    text = text.strip()
    usage = data.get("usage") or {}
    meta = {"model": data.get("model", peer.model),
            "reasoning_chars": len(reasoning.strip()) or None,
            # max_tokens 에서 잘림 — 생각만 하다 끊긴 경우 답이 비거나 생각 과정뿐일 수 있다.
            "truncated": finish == "length",
            "latency_sec": round(time.monotonic() - t0, 3),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens")}
    return text, meta


__all__ = [
    "BROADCAST", "Bus", "BusError", "DEFAULT_ALLOWED_HOSTS", "Message", "Peer",
    "bus_dir_for_root",
    "call_openai_peer", "check_url", "load_peers", "register_peer", "save_peers",
]
