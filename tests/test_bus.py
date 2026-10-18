"""메시지 버스 — 광장 밖 Agent(mailbox)·모델 서버(openai)와의 대화.

모델 서버는 가짜 OpenAI 호환 서버(스레드)로 대신한다 — 공유 GPU 를 쓰지 않는다.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from test_git_ownership import env, gj, git  # noqa: F401  (fixtures + helpers)


@pytest.fixture
def repo(env, tmp_path):  # noqa: F811
    r = tmp_path / "repo"
    r.mkdir()
    assert gj(env, r, "init").returncode == 0
    return r


@pytest.fixture
def fake_llm():
    """마지막 user 메시지를 되돌려 주는 OpenAI 호환 서버. 받은 요청을 기록한다."""
    seen: list[dict] = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(body)
            last = body["messages"][-1]["content"]
            out = {"model": body["model"],
                   "choices": [{"message": {"role": "assistant",
                                            "content": f"<think>생각 중</think>\n답: {last}"},
                                "finish_reason": "length" if "LONG" in last else "stop"}],
                   "usage": {"prompt_tokens": 11, "completion_tokens": 3}}
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1", seen
    srv.shutdown()


def msg(env, repo, *args):  # noqa: F811
    p = gj(env, repo, "msg", *args, "--json")
    return json.loads(p.stdout)


def test_mailbox_conversation_and_read_cursor(env, repo):  # noqa: F811
    r = msg(env, repo, "send", "codex-1", "파일 어디 있어?", "--as", "claude-a")
    assert r["ok"] and r["result"]["thread"] == "claude-a--codex-1"
    box = msg(env, repo, "inbox", "--as", "codex-1")["result"]["messages"]
    assert [m["text"] for m in box] == ["파일 어디 있어?"]
    assert msg(env, repo, "inbox", "--as", "codex-1")["result"]["messages"] == []  # 읽음 처리
    msg(env, repo, "send", "claude-a", "handoff/ 에 있어", "--as", "codex-1")
    box = msg(env, repo, "inbox", "--as", "claude-a")["result"]["messages"]
    assert [m["sender"] for m in box] == ["codex-1"]
    hist = msg(env, repo, "thread", "--thread", "claude-a--codex-1")["result"]["messages"]
    assert [m["sender"] for m in hist] == ["claude-a", "codex-1"]


def test_broadcast_reaches_everyone_but_sender(env, repo):  # noqa: F811
    msg(env, repo, "send", "*", "GPU 10분 비워 주세요", "--as", "wj", "--thread", "ops")
    assert len(msg(env, repo, "inbox", "--as", "llm1")["result"]["messages"]) == 1
    assert len(msg(env, repo, "inbox", "--as", "llm2")["result"]["messages"]) == 1
    assert msg(env, repo, "inbox", "--as", "wj")["result"]["messages"] == []


def test_openai_peer_replies_with_thread_history(env, repo, fake_llm):  # noqa: F811
    url, seen = fake_llm
    p = gj(env, repo, "peer", "add", "qwen", "--kind", "openai", "--url", url,
           "--model", "m1", "--system", "짧게 답하라", "--as", "wj")
    assert p.returncode == 0, p.stderr
    r1 = msg(env, repo, "send", "qwen", "첫 질문", "--as", "claude-a")
    assert r1["result"]["reply"]["text"] == "답: [claude-a] 첫 질문"  # 생각 과정 제거
    meta = r1["result"]["reply"]["meta"]
    assert meta["reasoning_chars"] == len("생각 중") and meta["completion_tokens"] == 3
    msg(env, repo, "send", "qwen", "두 번째", "--as", "claude-a")
    roles = [m["role"] for m in seen[-1]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    # 대화는 git 에 올라가지 않고, peer 등록만 광장 커밋으로 남는다.
    assert git(env, repo, "status", "--porcelain").stdout.strip() == ""
    log = git(env, repo, "log", "--format=%s").stdout
    assert "register_peer qwen" in log and "send_message" not in log


def test_peer_url_must_stay_on_this_machine(env, repo):  # noqa: F811
    p = gj(env, repo, "peer", "add", "far", "--kind", "openai",
           "--url", "http://8.8.8.8/v1", "--model", "x")
    assert p.returncode != 0 and "허용되지 않은 호스트" in p.stderr


def test_unavailable_peer_is_reported_and_skipped_in_history(env, repo, fake_llm):  # noqa: F811
    gj(env, repo, "peer", "add", "down", "--kind", "openai",
       "--url", "http://127.0.0.1:9/v1", "--model", "x")
    r = msg(env, repo, "send", "down", "hello", "--as", "a")
    assert not r["ok"] and r["code"] == "PEER_UNAVAILABLE"
    hist = msg(env, repo, "thread", "--thread", "a--down")["result"]["messages"]
    assert hist[-1]["meta"].get("error")


def test_concurrent_writers_do_not_corrupt_threads(env, repo):  # noqa: F811
    code = (
        "import sys; from llm_agora.src.call import GwangjangCLI\n"
        "c=GwangjangCLI(sys.argv[1])\n"
        "for i in range(25): c.call('send_message', {'agent_id': sys.argv[2], 'to': 'x', 'text': str(i), 'thread': 'load'})\n"
    )
    data = str(repo / ".gwangjang" / "data")
    procs = [subprocess.Popen([sys.executable, "-c", code, data, f"w{k}"], env=env)
             for k in range(4)]
    assert all(p.wait() == 0 for p in procs)
    lines = (repo / ".gwangjang/runtime/bus/threads/load.jsonl").read_text().splitlines()
    assert len(lines) == 100 and all(json.loads(ln)["thread"] == "load" for ln in lines)


def test_no_think_and_truncation_flag(env, repo, fake_llm):  # noqa: F811
    url, seen = fake_llm
    gj(env, repo, "peer", "add", "q", "--kind", "openai", "--url", url, "--model", "m",
       "--no-think")
    r = msg(env, repo, "send", "q", "LONG 질문", "--as", "a")
    assert seen[-1]["chat_template_kwargs"] == {"enable_thinking": False}
    assert r["result"]["reply"]["meta"]["truncated"] is True
