"""여러 회사의 Agent 가 MCP 로 광장에 들어와 대화한다 (`gwangjang mcp`).

서버를 실제로 띄워 stdio 로 말한다. 외부 API 는 부르지 않는다.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from test_bus import repo  # noqa: F401
from test_git_ownership import env, gj, git  # noqa: F401
from llm_agora.src import agent_bootstrap, bus as busmod

mcp = pytest.importorskip("mcp")


def connect(env, cwd, name, mode="auto"):  # noqa: F811
    from mcp import Client, StdioServerParameters
    return Client(StdioServerParameters(
        command=sys.executable, args=["-m", "llm_agora.src.cli", "mcp", "--as", name],
        cwd=str(cwd), env=env), mode=mode)


async def use(client, tool, **args):
    r = await client.call_tool(tool, args)
    assert not r.is_error, r.content
    return json.loads(r.content[0].text)


def test_two_vendors_talk_over_mcp(env, repo):  # noqa: F811
    """최신 프로토콜 클라이언트와 옛 프로토콜(initialize) 클라이언트가 서로 대화한다."""
    async def run():
        async with connect(env, repo, "claude") as a, connect(env, repo, "codex", "legacy") as b:
            assert (await use(b, "join", description="API 테스트 작성"))["you_are"] == "codex"
            agents = {x["name"]: x for x in (await use(a, "list_agents"))["agents"]}
            assert agents["codex"]["online"] and agents["codex"]["description"] == "API 테스트 작성"
            waiting = asyncio.create_task(use(b, "read_inbox", wait_seconds=20))
            sent = await use(a, "send_message", to="codex", text="web/ 고쳐도 돼?")
            assert "note" not in sent
            got = (await waiting)["messages"]
            assert [(m["sender"], m["text"]) for m in got] == [("claude", "web/ 고쳐도 돼?")]
            assert (await use(b, "read_inbox"))["messages"] == []
            await use(b, "send_message", to="claude", text="응")
            assert [m["text"] for m in (await use(a, "read_inbox"))["messages"]] == ["응"]
            assert len((await use(a, "read_thread", thread="claude--codex"))["messages"]) == 2
            assert (await use(a, "read_rules"))["articles"]
    asyncio.run(run())
    assert git(env, repo, "status", "--porcelain").stdout.strip() == ""  # 대화는 git 밖


def test_same_name_sessions_get_distinct_names(env, repo):  # noqa: F811
    async def run():
        async with connect(env, repo, "claude"), connect(env, repo, "claude") as b:
            assert (await use(b, "list_agents"))["you_are"] == "claude-2"
    asyncio.run(run())


def test_worktrees_share_one_bus(env, repo, tmp_path):  # noqa: F811
    wt = tmp_path / "wt"
    git(env, repo, "worktree", "add", "-q", str(wt))
    assert busmod.bus_dir_for_root(wt) == busmod.bus_dir_for_root(repo)
    gj(env, wt, "msg", "send", "claude", "worktree 에서", "--as", "codex")
    assert "worktree 에서" in gj(env, repo, "msg", "inbox", "--as", "claude").stdout


def test_init_connects_every_vendor(env, repo):  # noqa: F811
    tracked = set(git(env, repo, "ls-files").stdout.split())
    assert set(agent_bootstrap.AGENT_CONFIGS) <= tracked
    assert '"codex"' in (repo / ".codex/config.toml").read_text()
    assert "MCP" in gj(env, repo, "agent-hook", "session-start").stdout


def test_refresh_keeps_user_servers_and_never_commits_their_keys(env, repo):  # noqa: F811
    ident = ("-c", "user.name=d", "-c", "user.email=d@example.com")
    git(env, repo, *ident, "rm", "-q", ".mcp.json", ".codex/config.toml")
    git(env, repo, *ident, "commit", "-q", "-m", "chore(repo): 제거\n\nGwangjang-Law: none")
    (repo / ".mcp.json").write_text('{"mcpServers": {"mine": {"env": {"KEY": "sk-secret"}}}}')
    p = gj(env, repo, "refresh")
    assert p.returncode == 0 and ".mcp.json" in p.stderr
    servers = json.loads((repo / ".mcp.json").read_text())["mcpServers"]
    assert set(servers) == {"mine", "gwangjang"}
    tracked = git(env, repo, "ls-files").stdout.split()
    assert ".codex/config.toml" in tracked and ".mcp.json" not in tracked
    assert "이미 최신" in gj(env, repo, "refresh").stdout


@pytest.mark.parametrize("before", ['mcp_servers = { a = { command = "x" } }\n', "broken = \n"])
def test_codex_config_is_left_alone_when_it_cannot_be_extended(tmp_path, before):
    f = tmp_path / "config.toml"
    f.write_text(before)
    assert not agent_bootstrap._upsert_codex_config(f) and f.read_text() == before


@pytest.fixture
def api():
    """키를 확인하는 서버. /moved 는 다른 주소로 redirect 한다."""
    seen: list = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            self.rfile.read(int(self.headers["Content-Length"]))
            seen.append((self.path, self.headers.get("Authorization")))
            data = json.dumps({"choices": [{"message": {"content": "안녕"}}]}).encode()
            self.send_response(302 if self.path.startswith("/moved") else 200)
            self.send_header("Location", "/stolen")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", seen
    srv.shutdown()


def test_api_key_comes_from_environment_and_redirects_are_refused(api, monkeypatch):
    base, seen = api
    peer = busmod.Peer(name="chatgpt", kind="openai", url=f"{base}/v1", model="m",
                       api_key_env="TEST_KEY")
    with pytest.raises(busmod.BusError, match="TEST_KEY"):
        busmod.call_openai_peer(peer, [])
    monkeypatch.setenv("TEST_KEY", "k1")
    assert busmod.call_openai_peer(peer, [])[0] == "안녕"
    assert seen == [("/v1/chat/completions", "Bearer k1")]
    with pytest.raises(busmod.BusError):
        busmod.call_openai_peer(peer.model_copy(update={"url": f"{base}/moved"}), [])
    assert all(path != "/stolen" for path, _ in seen)


def test_api_key_rules_on_registration():
    def add(url, key):
        return busmod.register_peer([], name="x", kind="openai", registered_by="wj", model="m",
                                    allowed_hosts=["api.example.com"], url=url, api_key_env=key)
    assert add("https://api.example.com/v1", "OPENAI_API_KEY").api_key_env == "OPENAI_API_KEY"
    with pytest.raises(busmod.BusError, match="https"):
        add("http://api.example.com/v1", "OPENAI_API_KEY")
    with pytest.raises(busmod.BusError, match="환경변수 이름"):
        add("https://api.example.com/v1", "sk-abc")
