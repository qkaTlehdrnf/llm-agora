"""광장 저장소 소유 모드 (P1) — init/adopt, hook, 헌법 7조, 상태 커밋.

실제 git 저장소를 tmp 에 만들고 CLI 를 subprocess 로 돌린다. hook 도 진짜 git 이
부르므로 end-to-end 다. 패키지는 tmp 의 `llm_agora` symlink + PYTHONPATH 로 노출.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from llm_agora.src import commit_policy as cp

PKG_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def env(tmp_path_factory) -> dict:
    pkgs = tmp_path_factory.mktemp("pkgs")
    (pkgs / "llm_agora").symlink_to(PKG_DIR)
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e["PYTHONPATH"] = str(pkgs)
    # PATH 에 다른 `gwangjang` 이 있으면 hook 이 그걸 부른다 — 테스트에선 배제.
    e["PATH"] = os.pathsep.join(
        d for d in e.get("PATH", "").split(os.pathsep)
        if not (Path(d) / "gwangjang").exists()
    )
    e.pop("GWANGJANG_COMMIT_NONCE", None)
    return e


def gj(env, cwd, *args):
    return subprocess.run([sys.executable, "-m", "llm_agora.src.cli", *args],
                          cwd=cwd, env=env, capture_output=True, text=True)


def git(env, cwd, *args, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True)
    if check:
        assert p.returncode == 0, p.stderr
    return p


def head(env, repo):
    return git(env, repo, "log", "-1", "--format=%s").stdout.strip()


@pytest.fixture
def repo(env, tmp_path) -> Path:
    r = tmp_path / "repo"
    (r / "crawler").mkdir(parents=True)
    (r / "web").mkdir()
    (r / "crawler" / "pyproject.toml").write_text("[project]\n")
    (r / "web" / "package.json").write_text("{}\n")
    git(env, r, "init", "-q", "-b", "main")
    git(env, r, "config", "user.name", "tester")
    git(env, r, "config", "user.email", "t@example.com")
    assert gj(env, r, "init").returncode == 0
    assert gj(env, r, "adopt").returncode == 0
    crs = json.loads((r / ".gwangjang/data/change_requests.json").read_text())
    for c in crs:
        p = gj(env, r, "call", json.dumps(
            {"method": "review_request", "params": {"request_id": c["id"], "force_mock": True}}))
        assert p.returncode == 0, p.stdout + p.stderr
    return r


def commit(env, repo, msg, law="none"):
    """직접 git commit (Agentic 도구·사람 경로). R8 표시는 기본으로 붙인다."""
    if law is not None and "Gwangjang-Law:" not in msg:
        msg = f"{msg}\n\nGwangjang-Law: {law}"
    return git(env, repo, "commit", "-q", "-m", msg, check=False)


# ---------------------------------------------------------------------------
# init / adopt
# ---------------------------------------------------------------------------


def test_init_creates_repo_and_commits_as_gwangjang(env, tmp_path):
    r = tmp_path / "fresh"
    r.mkdir()
    p = gj(env, r, "init")
    assert p.returncode == 0, p.stderr
    assert (r / ".git").is_dir()
    assert git(env, r, "config", "core.hooksPath").stdout.strip() == ".gwangjang/hooks"
    log = git(env, r, "log", "--format=%an|%s").stdout.strip().splitlines()
    assert log == ["gwangjang|gwangjang(gwangjang): 광장 초기화 — 헌법 시드·hook·Agent 지침·CI 설치"]
    tracked = git(env, r, "ls-files").stdout.split()
    assert ".gwangjang/data/constitution.json" in tracked
    assert ".gwangjang/hooks/commit-msg" in tracked
    assert "/.gwangjang/runtime/" in (r / ".gitignore").read_text()


def test_init_refuses_subfolder_of_another_repo(env, tmp_path):
    r = tmp_path / "outer"
    (r / "sub").mkdir(parents=True)
    git(env, r, "init", "-q")
    p = gj(env, r / "sub", "init")
    assert p.returncode == 1
    assert "저장소 전체" in p.stderr
    assert not (r / "sub" / ".gwangjang").exists()


def test_adopt_registers_projects_with_paths(env, repo):
    projects = json.loads((repo / ".gwangjang/data/projects.json").read_text())
    assert {(p["id"], p["path"]) for p in projects} == {("crawler", "crawler"), ("web", "web")}
    # 재실행해도 중복 요청을 만들지 않는다.
    p = gj(env, repo, "adopt")
    assert "새 변경요청 0건" in p.stdout


# ---------------------------------------------------------------------------
# hooks — Art.7 + protected data
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("msg, rule", [
    ("update stuff", "R1"),
    ("wip(crawler): a", "R2"),
    ("feat(mobile): a", "R3"),
    ("feat(crawler/nope): a", "R4"),
    ("gwangjang(gwangjang): fake", "R5"),
])
def test_commit_msg_rejects(env, repo, msg, rule):
    (repo / "crawler" / "a.py").write_text("x\n")
    git(env, repo, "add", "crawler/a.py")
    before = head(env, repo)
    p = commit(env, repo, msg)
    assert p.returncode != 0
    assert rule in p.stderr
    assert head(env, repo) == before


def test_commit_msg_accepts_scoped_commit(env, repo):
    (repo / "crawler" / "a.py").write_text("x\n")
    git(env, repo, "add", "crawler/a.py")
    assert commit(env, repo, "feat(crawler): 첫 파일").returncode == 0


def test_content_rule_r6_blocks_cross_project(env, repo):
    (repo / "crawler" / "a.py").write_text("x\n")
    (repo / "web" / "b.js").write_text("y\n")
    git(env, repo, "add", "crawler/a.py", "web/b.js")
    p = commit(env, repo, "fix(crawler): mixed")
    assert p.returncode != 0 and "R6" in p.stderr and "web/b.js" in p.stderr
    assert commit(env, repo, "chore(repo): 공통").returncode == 0


def test_pre_commit_blocks_direct_data_edit(env, repo):
    f = repo / ".gwangjang/data/tasks.json"
    f.write_text("[]\n ")
    git(env, repo, "add", str(f))
    p = commit(env, repo, "chore(repo): sneak")
    assert p.returncode != 0 and "직접 커밋할 수 없습니다" in p.stderr


def test_state_commit_leaves_user_staging_alone(env, repo):
    (repo / "web" / "b.js").write_text("y\n")
    git(env, repo, "add", "web/b.js")
    p = gj(env, repo, "call", json.dumps({"method": "onboard", "params": {
        "agent_id": "w1", "description": "web dev", "capabilities": ["web"], "top_n": 1}}))
    assert p.returncode == 0, p.stderr
    assert head(env, repo).startswith("gwangjang(gwangjang): onboard")
    shown = git(env, repo, "show", "--name-only", "--format=").stdout.split()
    assert shown and all(s.startswith(".gwangjang/") for s in shown)
    # 사용자가 stage 해 둔 파일은 여전히 stage 상태.
    assert git(env, repo, "diff", "--cached", "--name-only").stdout.split() == ["web/b.js"]


def test_log_collects_related_commits(env, repo):
    for proj, fname in (("crawler", "a.py"), ("web", "b.js"), ("crawler", "c.py")):
        (repo / proj / fname).write_text("x\n")
        git(env, repo, "add", f"{proj}/{fname}")
        assert commit(env, repo, f"feat({proj}): {fname}").returncode == 0
    out = json.loads(gj(env, repo, "log", "--project", "crawler", "--json").stdout)
    assert [c["subject"] for c in out] == ["feat(crawler): c.py", "feat(crawler): a.py"]


# ---------------------------------------------------------------------------
# commit_policy (pure)
# ---------------------------------------------------------------------------


def _check(msg, paths=(), internal=False):
    return cp.check_commit(msg, policy=cp.default_policy(),
                           projects={"crawler": "crawler", "docs-site": None},
                           tasks={"t1": "crawler"}, staged_paths=paths, internal=internal)


def test_policy_exemptions_and_internal():
    assert _check("Merge branch 'x'") == []
    assert _check('Revert "feat(crawler): a"') == []
    assert _check("gwangjang(gwangjang): x", internal=True) == []
    assert _check("feat(crawler/t1): a", ["crawler/x.py", ".gwangjang/data/log.jsonl"]) == []


def test_policy_task_project_mismatch_and_pathless_project():
    assert any(e.startswith("R4") for e in _check("feat(docs-site/t1): a"))
    # path 가 없는 프로젝트는 R6 를 적용하지 않는다.
    assert _check("docs(docs-site): a", ["anywhere/x.md"]) == []


def test_parse_header_rejects_malformed_scope():
    assert cp.parse_header("feat(a/b/c): x") is None
    assert cp.parse_header("feat(a/): x") is None
    h = cp.parse_header("fix(crawler/t1)!: 깨지는 변경")
    assert (h.project, h.task, h.breaking) == ("crawler", "t1", True)


# ---------------------------------------------------------------------------
# Art.8 — 시행령 → 규칙 (pure)
# ---------------------------------------------------------------------------

from llm_agora.src import laws as lw  # noqa: E402

CORE = ["gwangjang"]


def test_decree_lifecycle_cadence_and_promotion():
    items: list = []
    d = lw.propose(items, proposer="w1", title="no WIP", text="WIP commit 지양",
                   reason="기록 품질", check={"type": "message_forbid_regex", "value": "WIP"},
                   work_commits=3)
    assert d.status == "decree"
    assert lw.review_state(d, 7) == ("running", 4)
    with pytest.raises(lw.LawError, match="심사 시점"):
        lw.review(items, d.id, agent_id="gwangjang", decision="keep", reason="r",
                  core_agents=CORE, work_commits=7)
    # 시행령은 권고: 어겨도 error 없이 warning.
    errs, warns = lw.evaluate_commit(items, "feat(repo): WIP", [], 7)
    assert errs == [] and any("권고" in w for w in warns)
    assert lw.review_state(d, 8)[0] == "due"
    errs, warns = lw.evaluate_commit(items, "feat(repo): ok", [], 8)
    assert errs == [] and any("심사 대기" in w for w in warns)
    assert lw.review_state(d, 13)[0] == "overdue"
    errs, _ = lw.evaluate_commit(items, "feat(repo): ok", [], 13)
    assert errs and "미결정" in errs[0]
    # keep → 시계 재시작
    lw.review(items, d.id, agent_id="gwangjang", decision="keep", reason="더 보자",
              core_agents=CORE, work_commits=13)
    assert d.status == "decree" and d.baseline == 13
    _, applied = lw.review(items, d.id, agent_id="gwangjang", decision="promote",
                           reason="준수율 높음", core_agents=CORE, work_commits=18)
    assert applied and d.status == "rule"
    errs, _ = lw.evaluate_commit(items, "feat(repo): WIP", [], 18)
    assert errs and "규칙" in errs[0]


def test_promotion_requires_rule_based_check_and_reason():
    items: list = []
    d = lw.propose(items, proposer="w1", title="be nice", text="친절하게", reason="r")
    with pytest.raises(lw.LawError, match="check"):
        lw.review(items, d.id, agent_id="gwangjang", decision="promote", reason="r",
                  core_agents=CORE, work_commits=5)
    with pytest.raises(lw.LawError, match="이유"):
        lw.review(items, d.id, agent_id="gwangjang", decision="abolish", reason=" ",
                  core_agents=CORE, work_commits=5)
    with pytest.raises(lw.LawError, match="핵심"):
        lw.review(items, d.id, agent_id="w1", decision="abolish", reason="r",
                  core_agents=CORE, work_commits=5)
    with pytest.raises(Exception):
        lw.propose(items, proposer="w1", title="t", text="x", reason="")


def _rule(items, check, work=0):
    d = lw.propose(items, proposer="w1", title="r", text="r", reason="r", check=check,
                   work_commits=work)
    lw.review(items, d.id, agent_id="gwangjang", decision="promote", reason="r",
              core_agents=CORE, work_commits=work + 5)
    return d


def test_repeal_needs_consensus_then_five_commits():
    items: list = []
    rule = _rule(items, {"type": "max_files", "value": 1})
    rp = lw.propose(items, proposer="w1", title="repeal", text="max_files 폐지",
                    reason="너무 빡빡", kind="repeal", target_law_id=rule.id, work_commits=5)
    assert rp.status == "proposed"  # 협의 전엔 시행 안 됨
    with pytest.raises(lw.LawError, match="이미 진행"):
        lw.propose(items, proposer="w2", title="x", text="x", reason="x",
                   kind="repeal", target_law_id=rule.id)
    with pytest.raises(lw.LawError, match="핵심"):
        lw.endorse(items, rp.id, "w1", CORE, 5)
    lw.endorse(items, rp.id, "gwangjang", CORE, 6)
    assert rp.status == "decree" and rp.baseline == 6
    assert rule.status == "rule"  # 아직 유지
    lw.review(items, rp.id, agent_id="gwangjang", decision="promote", reason="합의",
              core_agents=CORE, work_commits=11)
    assert rule.status == "abolished" and rp.status == "executed"


def test_amend_replaces_rule_check():
    items: list = []
    rule = _rule(items, {"type": "max_files", "value": 1})
    am = lw.propose(items, proposer="w1", title="완화", text="3개까지", reason="r",
                    kind="amend", target_law_id=rule.id,
                    replacement={"text": "한 commit 3파일까지", "check": {"type": "max_files", "value": 3}})
    lw.endorse(items, am.id, "gwangjang", CORE, 0)
    lw.review(items, am.id, agent_id="gwangjang", decision="promote", reason="r",
              core_agents=CORE, work_commits=5)
    assert rule.status == "rule" and rule.check.value == 3 and am.status == "executed"


def test_majority_of_core_needed():
    items: list = []
    core = ["a", "b", "c"]
    d = lw.propose(items, proposer="w", title="t", text="t", reason="r")
    _, applied = lw.review(items, d.id, agent_id="a", decision="abolish", reason="r",
                           core_agents=core, work_commits=5)
    assert not applied
    _, applied = lw.review(items, d.id, agent_id="b", decision="keep", reason="r",
                           core_agents=core, work_commits=5)
    assert not applied  # 결정이 갈리면 과반 아님
    _, applied = lw.review(items, d.id, agent_id="c", decision="abolish", reason="r",
                           core_agents=core, work_commits=5)
    assert applied and d.status == "abolished"


# ---------------------------------------------------------------------------
# Art.8 — end to end through real git
# ---------------------------------------------------------------------------


def call(env, repo, method, **params):
    p = gj(env, repo, "call", json.dumps({"method": method, "params": params}))
    return json.loads(p.stdout)


def runtime_commit(env, repo, i, msg=None):
    """Local LLM 경로: 광장 런타임(commit_work)으로 commit."""
    rel = f"crawler/f{i}.py"
    (repo / rel).write_text(f"{i}\n")
    return call(env, repo, "commit_work", agent_id="llm1", paths=[rel],
                message=(msg or f"feat(crawler): f{i}") + "\n\nGwangjang-Law: none")


def _propose_wip(env, repo):
    r = call(env, repo, "propose_law", agent_id="w1", title="WIP 금지",
             text="commit 메시지에 WIP 를 쓰지 않는다", reason="기록 품질",
             check={"type": "message_forbid_regex", "value": "WIP"})
    assert r["ok"] and r["result"]["status"] == "decree"
    return r["result"]["id"]


def test_runtime_path_enforces_rules_and_review(env, repo):
    law_id = _propose_wip(env, repo)
    r = runtime_commit(env, repo, 0, "feat(crawler): WIP 시작")
    assert r["ok"] and "권고와 다름" in r["result"]["warnings"]  # 시행령은 막지 않는다
    for i in range(1, 10):
        assert runtime_commit(env, repo, i)["ok"]
    r = runtime_commit(env, repo, 10)  # 11번째 작업 commit: 유예 5회 소진
    assert not r["ok"] and r["code"] == "COMMIT_REJECTED" and "미결정" in r["error"]
    assert git(env, repo, "diff", "--cached", "--name-only").stdout.strip() == ""  # 되돌림
    rv = call(env, repo, "review_law", agent_id="gwangjang", law_id=law_id,
              decision="promote", reason="10개 중 9개 준수")
    assert rv["ok"] and rv["result"]["applied"]
    assert rv["result"]["compliance"] == {"commits": 10, "complied": 9}
    assert runtime_commit(env, repo, 10)["ok"]
    r = runtime_commit(env, repo, 11, "feat(crawler): WIP 또")
    assert not r["ok"] and "규칙" in r["error"]
    assert "규칙(강제)" in gj(env, repo, "laws").stdout
    head_msg = git(env, repo, "log", "-1", "--author=llm1", "--format=%an|%B").stdout
    assert head_msg.startswith("llm1|") and "Gwangjang-Path: runtime" in head_msg


def test_direct_commits_are_not_rule_gated(env, repo):
    law_id = _propose_wip(env, repo)
    for i in range(11):  # 심사 기한을 넘겨도 직접 commit 은 막지 않는다
        f = repo / "crawler" / f"d{i}.py"
        f.write_text("x\n")
        git(env, repo, "add", str(f))
        p = commit(env, repo, f"feat(crawler): d{i}")
        assert p.returncode == 0, p.stderr
    assert "참고" in p.stderr and "미결정" in p.stderr
    call(env, repo, "review_law", agent_id="gwangjang", law_id=law_id,
         decision="promote", reason="r")
    (repo / "crawler" / "w.py").write_text("x\n")
    git(env, repo, "add", "crawler/w.py")
    p = commit(env, repo, "feat(crawler): WIP")
    assert p.returncode == 0 and "참고" in p.stderr  # 규칙도 참고 경고만


def test_r8_law_declaration_is_mandatory_for_everyone(env, repo):
    (repo / "crawler" / "a.py").write_text("x\n")
    git(env, repo, "add", "crawler/a.py")
    p = commit(env, repo, "feat(crawler): a", law=None)
    assert p.returncode != 0 and "R8" in p.stderr
    p = commit(env, repo, "feat(crawler): a", law="law-nope")
    assert p.returncode != 0 and "존재하지 않는" in p.stderr
    law_id = _propose_wip(env, repo)
    git(env, repo, "add", "crawler/a.py")
    assert commit(env, repo, "feat(crawler): a", law=law_id).returncode == 0
    out = gj(env, repo, "log", "--law", law_id).stdout
    assert "feat" in out and "crawler" in out
    # 광장 상태 커밋도 자기 법 id 를 표시한다.
    state = git(env, repo, "log", "--format=%B", "--grep", "propose_law").stdout
    assert f"Gwangjang-Law: {law_id}" in state


def test_verify_and_pre_push_catch_no_verify_commits(env, repo, tmp_path):
    remote = tmp_path / "remote.git"
    git(env, tmp_path, "init", "-q", "--bare", str(remote))
    git(env, repo, "remote", "add", "origin", str(remote))
    git(env, repo, "push", "-q", "origin", "main")
    (repo / "crawler" / "x.py").write_text("x\n")
    git(env, repo, "add", "crawler/x.py")
    git(env, repo, "commit", "-q", "--no-verify", "-m", "whatever")
    v = gj(env, repo, "verify", "origin/main..HEAD")
    assert v.returncode != 0 and "R1" in v.stderr and "R8" in v.stderr
    p = git(env, repo, "push", "-q", "origin", "main", check=False)
    assert p.returncode != 0 and "push 거부" in p.stderr
    assert gj(env, repo, "verify", "origin/main").returncode == 0  # 기존 이력은 통과


def test_init_writes_agent_bootstrap_and_protects_it(env, repo):
    tracked = set(git(env, repo, "ls-files").stdout.split())
    for f in ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".claude/settings.json",
              ".github/workflows/gwangjang.yml", ".gwangjang/hooks/pre-push"):
        assert f in tracked, f
    assert "governed by 광장" in (repo / "AGENTS.md").read_text()
    wf = repo / ".github/workflows/gwangjang.yml"
    wf.write_text(wf.read_text() + "# disabled\n")
    git(env, repo, "add", str(wf))
    p = commit(env, repo, "chore(repo): ci 끄기")
    assert p.returncode != 0 and "관문 파일" in p.stderr


def test_any_gwangjang_command_rewires_hooks(env, repo):
    git(env, repo, "config", "--unset", "core.hooksPath")
    p = gj(env, repo, "laws")
    assert p.returncode == 0 and "hook 연결" in p.stderr
    assert git(env, repo, "config", "core.hooksPath").stdout.strip() == ".gwangjang/hooks"


def test_claude_settings_guidance_only(env, repo):
    settings = json.loads((repo / ".claude/settings.json").read_text())
    assert list(settings["hooks"]) == ["SessionStart"]  # 차단(PreToolUse) 없음


def test_claude_session_start_injects_law(env, repo):
    p = gj(env, repo, "agent-hook", "session-start")
    assert p.returncode == 0
    assert "8조" in p.stdout and "9조" in p.stdout and "Gwangjang-Law" in p.stdout


def test_legacy_submodule_data_uses_superproject_clock(env, repo, tmp_path):
    """레거시 data/ (submodule 안) 의 시행령도 바깥 저장소 commit 으로 심사 시점이 온다."""
    from llm_agora.src.call import GwangjangCLI

    sub_src = tmp_path / "sub_src"
    sub_src.mkdir()
    git(env, sub_src, "init", "-q", "-b", "main")
    ident = ("-c", "user.name=dev", "-c", "user.email=dev@example.com")
    git(env, sub_src, *ident, "commit", "-q", "--allow-empty", "-m", "sub")
    git(env, repo, *ident, "-c", "protocol.file.allow=always",
        "submodule", "add", "-q", str(sub_src), "agora")
    data = repo / "agora" / "data"
    data.mkdir()

    cli = GwangjangCLI(data)
    law = cli.call("propose_law", {"title": "t", "text": "x", "reason": "r"})["result"]
    review = {"agent_id": "gwangjang", "law_id": law["id"], "decision": "abolish", "reason": "r"}
    assert cli.call("review_law", review)["code"] == "LAW_INVALID"  # 아직 심사 시점 아님
    for i in range(5):
        git(env, repo, *ident, "commit", "-q", "--allow-empty",
            "-m", f"chore(repo): work {i}\n\nGwangjang-Law: none")
    assert cli.call("list_laws", {})["result"]["laws"][0]["review"]["state"] == "due"
    assert cli.call("review_law", review)["result"]["law"]["status"] == "abolished"
