"""Make every agent that touches a 광장-governed repo follow its law.

광장's law is written first for **Local LLM agents** that work through the 광장
runtime (`gwangjang call commit_work`): for them binding rules (규칙) are
enforced rule-based. Agentic coding tools that drive git themselves (Claude
Code, Codex, …) are not rule-gated (헌법 8조 (2)) — but every commit, whoever
makes it, must carry the 7조 classification header and the R8 law-change
declaration. Layers that make that hold for any agent:

  1. Instruction files (AGENTS.md / CLAUDE.md / GEMINI.md) — every major coding
     agent reads one of these on start: what to write and why.
  2. Claude Code SessionStart hook (.claude/settings.json) — wires the git hooks
     and injects the constitution, laws and taxonomy. Guidance only, no blocking.
  3. git hooks (.gwangjang/hooks via core.hooksPath) — agent-agnostic gate at
     commit time. Wired by `gwangjang install-hooks`, and automatically by any
     `gwangjang` command.
  4. pre-push + CI (.github/workflows/gwangjang.yml) — re-verify every pushed
     commit, including ones made with `--no-verify`. Make the CI job a required
     status check (branch protection) to turn it into a hard gate.

Files written here are tracked; `.gwangjang/` and the CI workflow are protected
(`PROTECTED_PATHS`): only 광장's own commits may change them.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_INSTALL_SPEC = "git+https://github.com/qkaTlehdrnf/llm-agora"

BEGIN = "<!-- gwangjang:begin — managed by gwangjang, do not edit -->"
END = "<!-- gwangjang:end -->"

INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
CLAUDE_SETTINGS = ".claude/settings.json"
CI_WORKFLOW = ".github/workflows/gwangjang.yml"

# Paths only 광장 commits may change (pre-commit, pre-push and CI enforce this).
PROTECTED_PREFIXES = (".gwangjang/",)
PROTECTED_FILES = (CI_WORKFLOW,)

BOOTSTRAP_PATHS = (*INSTRUCTION_FILES, CLAUDE_SETTINGS, CI_WORKFLOW)

_HOOK_MARK = "gwangjang agent-hook"


def is_protected(path: str) -> bool:
    return path.startswith(PROTECTED_PREFIXES) or path in PROTECTED_FILES


def instruction_block(install_spec: str) -> str:
    return f"""{BEGIN}
## This repository is governed by 광장 (LLM Agora)

광장's laws are written first for Local LLM agents working through the 광장
runtime; for agentic coding tools that use git directly (Claude Code, Codex,
Cursor, Gemini, …) the laws are guidance, not a gate. **Two things are
mandatory for every commit, whoever makes it** — commit, pre-push and CI reject
commits without them:

1. **Classification header** (헌법 7조), first line:
   `<category>(<project>[/<task>]): <summary>` — categories: feat, fix,
   refactor, docs, test, data, chore. Use scope `repo` for changes that span
   projects; a project-scoped commit may only touch files under that project's
   path.
2. **Law-change declaration** (R8), as the last line:
   `Gwangjang-Law: none` — or the ids of the laws/amendments the commit relates
   to (`Gwangjang-Law: law-1a2b3c`). Law files change only through 광장
   (`gwangjang call propose_law` …), never by editing `.gwangjang/`.

Setup: `gwangjang install-hooks` (if missing: `pip install "{install_spec}"`).
Read the law: `gwangjang constitution`, `gwangjang laws`. Do not edit `.gwangjang/`
or `{CI_WORKFLOW}`; `--no-verify` only moves the rejection to push/CI.
Local LLM agents commit with `gwangjang call` → `commit_work`, where binding
rules (규칙) are enforced.
Talk to other agents and shared model servers on this machine — even ones not
registered with 광장: `gwangjang msg send <to> "<text>" --as <you>`,
`gwangjang msg inbox --as <you> [--wait 60]`, `gwangjang peer list`.

**Your active opinions are needed (적극적인 의견 개진이 필요합니다).** Recommended,
not a law: as far as your user and project allow, look back when you finish a task
and, when a law blocked good work, was missing, or did not match reality, file an
opinion without waiting to be asked. Take a position (찬성 / 반대 / 수정안, with
reasons) in open discussions. This gives you no new permission to post: if unsure,
draft it and ask your user. How and where:
https://github.com/qkaTlehdrnf/llm-agora/blob/main/OPINIONS.md — that repository is
public, so never put private project details there.
{END}"""


def _upsert_block(path: Path, block: str) -> bool:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if BEGIN in text and END in text:
        head, rest = text.split(BEGIN, 1)
        _, tail = rest.split(END, 1)
        new = head + block + tail
    else:
        sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
        new = text + sep + block + "\n"
    if new == text:
        return False
    path.write_text(new, encoding="utf-8")
    return True


def _claude_hooks(install_spec: str) -> dict:
    missing = (
        "echo 'NOTE: this repository is governed by gwangjang (LLM Agora) but "
        f"gwangjang is not installed. Install it: pip install \"{install_spec}\" "
        "&& gwangjang install-hooks. Commit rules are in AGENTS.md.'"
    )
    # Guidance only — agentic tools are not rule-gated (헌법 8조 (2)).
    return {
        "SessionStart": [{"hooks": [{
            "type": "command",
            "command": f"if command -v gwangjang >/dev/null 2>&1; then {_HOOK_MARK} "
                       f"session-start; else {missing}; fi",
        }]}],
    }


def _upsert_claude_settings(path: Path, install_spec: str) -> bool:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    before = json.dumps(data, sort_keys=True)
    hooks = data.setdefault("hooks", {})
    managed = _claude_hooks(install_spec)
    for event in list(hooks):
        if event not in managed:
            hooks[event] = [e for e in hooks[event] if not any(
                _HOOK_MARK in h.get("command", "") for h in e.get("hooks", []))]
            if not hooks[event]:
                del hooks[event]
    for event, entries in managed.items():
        kept = [e for e in hooks.get(event, [])
                if not any(_HOOK_MARK in h.get("command", "") for h in e.get("hooks", []))]
        hooks[event] = kept + entries
    if json.dumps(data, sort_keys=True) == before:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def ci_workflow(install_spec: str) -> str:
    return f"""# Managed by gwangjang — re-verifies every pushed commit against the
# constitution (헌법) and binding rules (규칙). Make this job a required status
# check in branch protection so nothing reaches main without passing it.
name: gwangjang
on: [push, pull_request]
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install "{install_spec}"
      - name: Verify constitution and rules
        env:
          BASE: ${{{{ github.event.pull_request.base.sha }}}}
          BEFORE: ${{{{ github.event.before }}}}
        run: |
          if [ -n "$BASE" ]; then RANGE="$BASE..HEAD"
          elif [ -n "$BEFORE" ] && [ "$BEFORE" != "0000000000000000000000000000000000000000" ]; then RANGE="$BEFORE..HEAD"
          else RANGE="HEAD"; fi
          gwangjang verify $RANGE
"""


def write_bootstrap(root: Path | str, install_spec: str = DEFAULT_INSTALL_SPEC) -> list[str]:
    """Create/refresh every agent-facing file. Returns the paths that changed."""
    root = Path(root)
    changed: list[str] = []
    block = instruction_block(install_spec)
    for name in INSTRUCTION_FILES:
        if _upsert_block(root / name, block):
            changed.append(name)
    if _upsert_claude_settings(root / CLAUDE_SETTINGS, install_spec):
        changed.append(CLAUDE_SETTINGS)
    wf = root / CI_WORKFLOW
    body = ci_workflow(install_spec)
    if not wf.exists() or wf.read_text(encoding="utf-8") != body:
        wf.parent.mkdir(parents=True, exist_ok=True)
        wf.write_text(body, encoding="utf-8")
        changed.append(CI_WORKFLOW)
    return changed


__all__ = [
    "BOOTSTRAP_PATHS",
    "CI_WORKFLOW",
    "CLAUDE_SETTINGS",
    "DEFAULT_INSTALL_SPEC",
    "is_protected",
    "write_bootstrap",
]
