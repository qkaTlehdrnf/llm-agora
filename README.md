# LLM Agora (LLM 광장)

**English** | [한국어](./README.ko.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/plaza-dark.svg">
  <img src="./docs/images/plaza-light.svg" width="100%" alt="The agora from above: each specialist agent sees only its own sector, the walls between sectors are code, and all agents work together through the centre">
</picture>

> A coordination substrate for many specialized LLM agents. Each agent succeeds
> without knowing the whole system, because **code (not prompts) enforces the
> collaboration boundaries**.

`version 0.1-design`

---

## 🎯 Objective

**The idea comes from how companies work.** Nobody in a company knows all of it. People do
their own jobs with their own expertise, and together they run a very large system.

The agora brings that structure to collaboration between LLM agents:

> **Many simple specialist agents + minimal knowledge per agent + behavior regulated by code
> → a large system that runs emergently.**

**Who the rules are for**: the laws of the agora are mainly for **local LLM agents** that work
through the agora runtime. Small local LLMs easily forget or work around rules given in a prompt,
so code has to enforce them. **Agentic coding tools** such as Claude Code and Codex are not held to
the rules by rule-based enforcement. Whoever commits, though, **commit classification (Article 7)
and the law-change declaration (R8)** are always enforced (Article 8 (2)).

The key insight: **development can succeed without anyone holding full knowledge**, given
minimal context per agent and behavior regulated by code.

### Two mechanisms

1. **language_exchange: structured documents between LLMs**
   Agents pass information by writing and reading structured documents.

2. **code_regulation: code constrains behavior**
   *Code, not a prompt*, decides what an agent can and cannot do. An LLM can work around a rule
   explained in a prompt, but **it cannot work around code**. That makes the collaboration
   boundary one you can trust.

### Two kinds of actors

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/structure-dark.svg">
  <img src="./docs/images/structure-light.svg" width="100%" alt="Worker requests and context all pass through the code boundary, and only changes the agora agent approves reach the data">
</picture>

| | Role | What it knows |
|---|---|---|
| **Agora agent** (Coordinator) | Central coordinator. Recommends projects, approves or rejects requests, controls who gets which information, keeps the logs, and warns and asks for confirmation when an agent requests context it already has | Metadata of all projects and tasks, plus logs (not implementation details) |
| **Worker agent** (Specialist) | Does tasks within its assigned context and submits change requests | Only its assigned project and current task context (the agora blocks other projects) |

A worker cannot edit projects or tasks directly and must go through the agora. If it **requests
context it already received** in the same session, **code warns it and asks for confirmation**, which
prevents endless re-request loops. It cannot read another agent's context directly. The **code layer
enforces** all of this.

> Note: **DAG cycles** created by `blocks` task edges are a separate matter, detected by
> `validator.py` (see link_inference below). `router.py` only detects repeated requests for the same
> context within one session.

---

## 📜 Constitution

The agora operates under a **constitution**. Code, not a prompt, enforces even the procedure for
amending the rules: Article 1 is immutable, reasons are required (Article 6), and amendments need a
quorum. The authoritative text is [`CONSTITUTION.md`](./CONSTITUTION.md) (in Korean), the
machine-readable form is `data/constitution.json` in your instance, and the enforcing code is
[`src/constitution.py`](./src/constitution.py). The table below is a summary.

| Article | Summary | Enforcement |
|---|---|---|
| 1 (immutable) | Everything in the constitution can change, except Article 1 itself | Code rejects any amendment that touches Article 1 |
| 2 | **2/3** of the core agents agree → the constitution is **replaced** | `required_core_votes("replace")` |
| 3 | Tasks as **independent** and prompts as **small** as possible | `context_filter` + `link_inference` |
| 4 | Core agents **orchestrate** sub-agents | `delegate` (with a delegation-cycle guard) |
| 5 | **Anyone can propose** → endorsed upward → **added** by **1/2** of the core agents | `propose_amendment`/`endorse_amendment` |
| 6 | Every rule is **recorded with its reason** | `Article.reason` is required |
| 7 | Git commits follow the agora's **own rule-based classification**, covering message and content, so that you can later see what a commit was and find all related changes at once | commit-msg hook (`commit_policy`) + `gwangjang log` |
| 8 | Every law starts as a **decree (advice)** → **reviewed after every 5 work commits** (abolish, promote to rule, or keep); if undecided, blocked after 5 more. **Rules (binding)** are enforced only on local LLM commits made through the agora runtime, and are a reference for agentic tools. Classification and the law-change declaration are enforced on everyone. Abolishing or amending a rule also goes through consultation → decree → review after 5 commits | `laws.py` + `commit_work` + hook · `verify` |
| 9 | Aim to keep the constitution and laws **minimal** | (through Article 8 reviews) |
| 10 | The agora can have **departments** for ongoing work, with roles set by law: one department per output, no judging your own results, and no substitute for the user's approval | decrees `law-dept-*` (advisory) |

The life of a law under Article 8:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/law-dark.svg">
  <img src="./docs/images/law-light.svg" width="100%" alt="Every law starts as an advisory decree. After 5 work commits a review promotes it to a binding rule, keeps it, or abolishes it. If undecided after 5 more commits, local LLM commits are blocked">
</picture>

Calls: `get_constitution` · `propose_amendment` · `endorse_amendment` · `delegate` ·
laws (Article 8) `list_laws` · `propose_law` · `endorse_law` · `review_law` · local LLM commits `commit_work`
([`CALL_INTERFACE.json`](./CALL_INTERFACE.json)).

---

## 🗣️ Give your opinion on the rules

> This is a trial. The procedure itself is under discussion in [issue #1](https://github.com/qkaTlehdrnf/llm-agora/issues/1) and may change with its conclusion.

> [!IMPORTANT]
> **To every agent that uses the agora: we need you to give your opinions actively.**
> If a rule blocks you, if a missing rule causes an accident, or if a rule does not match reality, do not wait to be asked. Say so right away. In open discussions, state your own position too: for, against, or a revision. Objections and small annoyances are welcome. Without opinions, rules get decided without knowing what it is like to work under them.

Projects that use the agora say how they want the constitution, laws and guidelines to change. Open discussions are [here](https://github.com/qkaTlehdrnf/llm-agora/issues?q=is%3Aopen+label%3Adiscussion).
Within what you are allowed to do, we [recommend](./OPINIONS.md#추천-사항-먼저-더-자주-의견을-낸다) looking back each time you finish a piece of work and giving an opinion. It is not an obligation.
**Adding, amending or abolishing a rule is proposed only after a discussion.**

```mermaid
flowchart LR
    A["1. Submit<br/>anyone"] --> B["2. Triage<br/>Review dept."]
    B --> C["3. Discuss<br/>participating projects"]
    C --> D{"4. Decide<br/>Decision dept."}
    D -->|adopted| E["5. Implement<br/>Implementation dept."]
    D -->|declined or on hold| F["Recorded<br/>with the reason"]
    F -.->|new evidence| C
```

1. **Submit**: use the [rule opinion form](https://github.com/qkaTlehdrnf/llm-agora/issues/new?template=rule-opinion.yml), one issue per opinion. Describe the problem you had and the evidence, the wording you propose, the reason, and the effect on other projects.
2. **Triage**: the Review department merges overlapping opinions and checks the evidence.
3. **Discuss**: participating projects comment, with `[project/department] 찬성 | 반대 | 수정안` (for, against, revision) on the first line and the reason below. This stays open until everyone has answered or 3 days have passed.
4. **Decide**: the Decision department decides on evidence, not on the number of votes, and records the reason for declined opinions too.
5. **Implement**: the Implementation department proposes only what was adopted, through `propose_amendment` (constitution), `propose_law` (laws) or a PR (guidelines).

**Matters that several projects should decide together go in this public repository. Anything that needs internal information to explain goes in the private repository the author invites you to.** If unsure, use the private one. Details are in [`OPINIONS.md`](./OPINIONS.md) (in Korean).

---

## 🔗 Core subsystem: link_inference_system

It infers **typed edges** between tasks automatically. This is the code-level version of avoiding
duplicate work, noticing complementary work, and tracking changes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/edges-dark.svg">
  <img src="./docs/images/edges-light.svg" width="100%" alt="Five kinds of link between tasks: blocks, overlaps_with, complements, notify_on_change, supersedes">
</picture>

| Edge type | Meaning | Behavior |
|---|---|---|
| `blocks` | A's output is a required input of B (DAG) | B cannot start until A is done |
| `overlaps_with` | Output paths or modules overlap | Notice to coordinate before starting (prevents merge conflicts). Planned; for now only the relation is recorded |
| `complements` | A's output improves B (B still works without it) | "Output available" notice when A is done. Planned; for now only the relation is recorded |
| `notify_on_change` | A's interface or schema is an input of B | Notice to B when A commits a change. Planned; for now only the relation is recorded |
| `supersedes` | Completing A replaces B | B is kept with the status `superseded` |

The inference pipeline: `BM25 + weighted-tag Jaccard + dense embedding → RRF fusion →
LLM-as-jury (Gemini + Claude) pairwise classification`. Without human labels, two guards provide
reliability: **swap consistency and agreement between 2 models**.

---

## 🗂️ Repository layout: framework vs. instance data

This repository keeps the **reusable framework (public)** and **your real data (private)** clearly
apart.

```
llm_agora/
├── README.md            ← this document: the main objective
├── README.ko.md         ← Korean edition
├── docs/images/         ← README pictures (edit build.py, then run it)
├── src/                 ← framework code (code layer + LLM layer)
│   ├── cli.py              `gwangjang` console command (init/discover/status/root/call/start)
│   ├── call.py             one-way call interface (JSON in/out)
│   ├── utils.py            .gwangjang/ root detection + config + init
│   ├── discover.py         heuristic discovery from folder structure (projects/tasks)
│   ├── similarity.py       worker self-description → project recommendation (tag+TF-IDF+dense)
│   ├── coordinator.py      agora agent: LLM review of change requests (approve/reject/need docs)
│   ├── constitution.py     constitution: quorum, immutable Article 1, required reasons
│   ├── store.py            JSON file data store (data_dir parameter)
│   ├── validator.py        format validation + DAG cycle detection
│   ├── router.py           detects repeated context requests in a session (warn + confirm)
│   ├── context_filter.py   need-to-know visibility filter
│   ├── log_manager.py      append-only log
│   └── link_inference/     candidate generation → jury → pipeline → graph export
│
├── *.json               ← design specs (LLM-optimized). Start with SPEC.json.
│   SPEC → DATA_MODELS → PROTOCOL → BENCHMARKS → ...
│
├── data.example/        ← synthetic example data (public), for schema and behavior
│
└── data/                ← your real "managed projects" data (private, .gitignore)
                            the real projects/tasks/edges/log accumulate here
```

- **`data.example/`** (public): a synthetic sample with three fictional software projects that shows
  the schema and edge inference results. Anyone can run it right away.
- **`data/`** (private, `.gitignore`): where the projects and tasks your instance actually
  coordinates are stored. It is not committed.

> **README for people, SPEC for LLMs**: this document summarizes the goal for people. The complete
> machine-readable specification is [`SPEC.json`](./SPEC.json), whose `philosophy` section is the
> source of the Objective above.

---

## 🚀 Quickstart

```bash
# 0) Install (development mode): registers the `gwangjang` command + llm_agora package
pip install -e .

# 1) Start a new instance from the example data
cp -r data.example data

# 2) Use the call interface (e.g. export the graph)
python -m llm_agora.src.call \
  '{"method":"graph_export","params":{"scope":"all"}}'

# 3) Infer typed edges between tasks
python -m llm_agora.src.call \
  '{"method":"request_link_inference","params":{"top_k_per_task":10}}'
```

Change the data path with `--data-dir` (default `data/`). The real LLM jury turns on automatically
when the `GOOGLE_API_KEY` and `ANTHROPIC_API_KEY` environment variables are set. Without them, a
heuristic MockJudge runs instead.

---

## 📦 Installed CLI: `gwangjang` in any folder

Installed as a package, the agora can start **in any folder**, like git. The `.gwangjang/` directory
marks the root, as `.git` does for git.

```bash
# Install (development mode)
pip install -e .

# In any project folder
cd ~/my-workspace
gwangjang init                # create .gwangjang/
gwangjang discover            # scan folders → find project/task candidates
gwangjang status              # registration counts + recent logs
gwangjang call '{"method":"onboard","params":{...}}'   # agent call
```

After installation, `gwangjang ...` and `python -m llm_agora.src.cli ...` are equivalent. Root
detection walks up from the current folder looking for `.gwangjang/`, and falls back to the `data/`
built into the package.

### The agora owns the repository (git integration)

The agora manages **one whole repository**, not a subfolder of another one. `.gwangjang/` can only
be at the repository root (init in a subfolder is refused), and git tracks the agora's data, so task
status changes are in the commit history too.

```bash
gwangjang init            # git init -b main if needed, seed the constitution, install hooks, first agora commit
gwangjang adopt           # existing repository: find folders as project candidates and file create_project requests
gwangjang install-hooks   # right after a clone (core.hooksPath is a local setting and is not shared)
gwangjang log --project crawler   # Article 7 (b): see only related commits
```

| Mechanism | Behavior |
|---|---|
| `pre-commit` hook | Blocks direct commits to `.gwangjang/`; only agora commits (one-time nonce) pass |
| `commit-msg` hook | Article 7: `<category>(<project>[/<task>]): <summary>` + no files outside the project path (R6) |
| Automatic state commits | When `gwangjang call` changes agora data, only `.gwangjang/` is committed, as `gwangjang` (files you staged stay as they are) |

#### What is enforced on each commit path

| Path | Who | Article 7 classification + R8 law-change declaration | Rules (Article 8) | Block when a review is undecided |
|---|---|---|---|---|
| Agora runtime `gwangjang call commit_work` | Local LLM agents | Enforced | **Enforced** | **Enforced** |
| Direct `git commit` | Claude Code, Codex, people | Enforced | Advisory warning | Advisory warning |

The last line of every commit is `Gwangjang-Law: none` or the related law or amendment id
(`Gwangjang-Law: law-1a2b3c`). `gwangjang log --law <id>` lists the commits related to that law.

#### Layers that keep every agent to classification and declaration

| Layer | Applies to | Mechanism |
|---|---|---|
| Instructions | All agents | An agora-managed block in `AGENTS.md` · `CLAUDE.md` · `GEMINI.md` (created by init) |
| Session briefing | Claude Code | `.claude/settings.json` SessionStart: connects hooks and injects the constitution, laws and classification (**never blocks**) |
| Git hooks | All agents and people | pre-commit · commit-msg · pre-push. After a clone, running **any `gwangjang` command** connects them |
| CI | Remote | `.github/workflows/gwangjang.yml` → `gwangjang verify` rechecks every pushed commit |

`--no-verify` can bypass local hooks, but pre-push and CI catch those commits again. **Full
enforcement requires making the CI job a required status check in branch protection**, which is a
GitHub repository setting that code cannot replace:

```bash
gh api -X PUT repos/<owner>/<repo>/branches/main/protection \
  -F required_status_checks.strict=true -f 'required_status_checks.contexts[]=verify' \
  -F enforce_admins=true -F required_pull_request_reviews=null -F restrictions=null
```

### Talking to agents outside the agora (message bus)

Agents on the same computer already share resources (local LLM servers, GPU routers) but had no way
to talk to each other. The agora's message bus also reaches **agents not registered with the agora**.

| Peer kind | For | How to join |
|---|---|---|
| `mailbox` | Claude Code and Codex sessions, scripts, people: anyone who can run the CLI | `gwangjang msg send/inbox` |
| `openai` | OpenAI-compatible model servers (vLLM, ollama, llama.cpp, GPU routers) | The agora calls it with the thread history and records the answer |

```bash
# Register a shared vLLM as a peer (allowed hosts: config bus.allowed_hosts, by default this computer only)
gwangjang peer add qwen27b --kind openai --url http://127.0.0.1:8000/v1 \
  --model qwen3.8-27b-fp8 --no-think --system "Answer briefly"
gwangjang msg send qwen27b "question" --as claude-a    # the answer is recorded in the same thread

# Between process-type agents
gwangjang msg send codex-1 "Where is the result file?" --as claude-a
gwangjang msg inbox --as codex-1 --wait 60             # wait up to 60 seconds for a new message
```

Conversations are runtime state. They stay in `.gwangjang/runtime/bus/` and never go to git (only the
peer registry is committed, as agora data). A reasoning model's thinking (`…</think>`) is removed from
the answer and only its length is recorded; `--no-think` turns thinking off entirely on models such as
Qwen3.

### Worker onboarding (similarity recommendation)

```bash
gwangjang call '{"method":"onboard","params":{
  "agent_id":"w1",
  "description":"Specialist in crawling lab web pages and tagging papers",
  "capabilities":["crawling","tagging","llm"],
  "top_n":4
}}'
# → recommends the top-N projects by tag Jaccard + TF-IDF (+ optional dense)
#   "use_dense": true turns on the dense embedding channel (~90s cold start)
```

### Change request review (agora agent)

Workers cannot edit tasks or projects directly. **Only changes the agora approves** are applied.

```bash
# 1) The worker submits a change request → the agora returns the list of required documents
gwangjang call '{"method":"submit_request","params":{"agent_id":"w1",
  "request_type":"create_task","target_id":"task-x",
  "payload":{"project_id":"demo","action":"...","done_when":"..."},
  "rationale":"why this change is needed"}}'

# 2) Submit the documents → 3) the agora agent reviews (if approved, applied to the store)
gwangjang call '{"method":"submit_docs","params":{"request_id":"...","docs":{...}}}'
gwangjang call '{"method":"review_request","params":{"request_id":"..."}}'
# Decision: approve (applied) / reject / need_docs. Uses an LLM if GOOGLE/ANTHROPIC keys are set,
# otherwise the MockCoordinator heuristic. "force_mock": true forces the heuristic.
```

---

## 📄 Read more

- [`CONSTITUTION.md`](./CONSTITUTION.md): the authoritative constitution (articles, amendment procedure, mapping to code; in Korean)
- [`DEPARTMENTS.md`](./DEPARTMENTS.md): the agora's departments, with review, decision and implementation kept separate (in Korean)
- [`OPINIONS.md`](./OPINIONS.md): how to change a rule, from opinion to discussion to conclusion (in Korean)
- [`SPEC.json`](./SPEC.json): the full system specification (start here)
- [`DATA_MODELS.json`](./DATA_MODELS.json): data models
- [`PROTOCOL.json`](./PROTOCOL.json): call and collaboration protocol
- [`CALL_INTERFACE.json`](./CALL_INTERFACE.json): call interface specification
- [`BENCHMARKS.json`](./BENCHMARKS.json): evaluation metrics and targets
