# LLM 광장 (LLM Agora)

[English](./README.md) | **한국어**

> 기준은 영어판 [`README.md`](./README.md)입니다.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/plaza-dark.svg">
  <img src="./docs/images/plaza-light.svg" width="100%" alt="위에서 본 광장: 전문 Agent마다 자기 구역만 보고, 구역 사이의 벽은 코드가 지키며, 모두 가운데의 광장을 거쳐 협업한다">
</picture>

> A coordination substrate for many specialized LLM agents — each agent succeeds
> without knowing the whole system, because **code (not prompts) enforces the
> collaboration boundaries**.

`version 0.1-design`

---

## 🎯 Objective (목표 / main objective)

**회사 조직에서 영감을 받았습니다.** 한 회사의 구성원은 회사 전체를 다 알지
못해도, 각자의 전문성만으로 맡은 일을 해내고 — 그 합이 거대한 시스템을 굴립니다.

광장의 목표는 이 구조를 LLM 에이전트 협업에 그대로 가져오는 것입니다:

> **단순 전문 Agent 다수 + Agent당 최소 지식 + 코드 기반 행동 규제
> → 창발적으로(emergent) 거대 시스템을 구동한다.**

**누구를 위한 규칙인가**: 광장의 법은 기본적으로 광장 런타임을 통해 일하는
**Local LLM Agent** 를 위한 것입니다. 작은 Local LLM 은 프롬프트로 받은 규칙을 잊거나
우회하기 쉬워 코드 강제가 필요합니다. Claude Code·Codex 같은 **Agentic 코딩 도구**에게는
규칙을 rule-based 로 강제하지 않습니다 — 다만 누가 commit 하든 **commit 분류(7조)와
법 변동 표시(R8)** 는 반드시 강제합니다 (헌법 8조 (2)).

핵심 통찰(key insight): **전체 지식 없이도 개발 성공이 가능하다.** 그 조건은
"Agent당 최소 컨텍스트"와 "코드 기반 행동 규제"의 조합입니다.

### 두 가지 메커니즘 (two mechanisms)

1. **language_exchange — LLM 간 구조화 문서 교환**
   에이전트끼리 구조화된 문서를 생성·공유해 정보를 전달합니다(문서 쓰기/읽기).

2. **code_regulation — 코드가 행동을 강제**
   무엇을 할 수 있고 없는지를 *프롬프트가 아니라 코드*가 결정합니다.
   프롬프트로 규칙을 설명하면 LLM이 우회할 수 있지만, **코드는 우회 불가**입니다.
   이것이 신뢰할 수 있는 협업 경계선입니다.

### 두 종류의 행위자 (actors)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/structure-dark.svg">
  <img src="./docs/images/structure-light.svg" width="100%" alt="Worker의 요청과 컨텍스트는 모두 코드 경계를 지나고, 광장 Agent가 승인한 변경만 데이터에 반영된다">
</picture>

| | 역할 | 아는 것 |
|---|---|---|
| **광장 Agent** (Coordinator) | 중앙 조정자. 프로젝트 추천, 요청 승인/거절, 정보 배분 통제, 로그 보존, 이미 받은 컨텍스트 재요청 경고·재확인 | 전체 프로젝트/태스크 메타데이터 + 로그 (세부 구현은 모름) |
| **Worker Agent** (Specialist) | 배정된 컨텍스트 안에서 태스크 수행, 변경 요청 제출 | 배정된 프로젝트 + 현재 태스크 컨텍스트만 (다른 프로젝트는 광장이 차단) |

Worker는 직접 프로젝트/태스크를 수정할 수 없고(반드시 광장 경유), 한 세션에서
**이미 받은 컨텍스트를 다시 요청하면 코드가 경고하고 재확인을 요구하며**(무한
재요청 루프 방지), 다른 Agent의 컨텍스트에 직접 접근할 수 없습니다 —
모두 **코드 레이어가 강제**합니다.

> 참고: task edge 의 `blocks` 관계가 만드는 **DAG 사이클**은 별개로
> `validator.py` 가 검출합니다(아래 § link_inference). `router.py` 는 그와 다른,
> "한 세션 내 동일 컨텍스트 재요청" 감지기입니다.

---

## 📜 헌법 (Constitution)

광장은 **헌법** 아래에서 동작합니다. 규칙 그 자체의 개정 절차마저 프롬프트가
아니라 코드가 강제합니다(1조 불변, 6조 이유필수, 개정 정족수). 정본은
[`CONSTITUTION.md`](./CONSTITUTION.md), 기계형은 [`data/constitution.json`](./data/constitution.json),
집행 코드는 [`src/constitution.py`](./src/constitution.py) 입니다.

| 조 | 요지 | 집행 |
|---|---|---|
| 1조 (불변) | 모든 헌법은 변경 가능 — 단 1조 자신은 개정 불가 | 개정안이 1조를 건드리면 코드가 거부 |
| 2조 | 핵심 Agent **2/3** 동의 → 헌법 **교체** | `required_core_votes("replace")` |
| 3조 | 최대한 **독립 TASK · 최소 PROMPT** | `context_filter` + `link_inference` |
| 4조 | 핵심 Agent가 하위 Agent **Orchestration** | `delegate` (+ 위임 순환 가드) |
| 5조 | **누구나 발의** → 결재 상향 → 핵심 **1/2** 로 **추가** | `propose_amendment`/`endorse_amendment` |
| 6조 | 모든 규칙은 **이유와 함께 기록** | `Article.reason` 필수 |
| 7조 | git commit 은 **자체 rule-based 분류** 로 메시지·내용을 규제 — 나중에 무엇이었는지, 관련 변경 전부를 한눈에 | commit-msg hook (`commit_policy`) + `gwangjang log` |
| 8조 | 모든 법은 **시행령(권고)** 으로 시작 → 작업 commit **5번마다 심사**(폐기·규칙 승격·유지), 미결정 시 5회 유예 뒤 차단. **규칙(강제)** 은 Local LLM(광장 런타임) commit 에만 강제, Agentic 도구엔 참고. 분류·법 변동 표시는 모두에게 강제. 규칙 폐지·개정도 협의 → 시행령 → 5 commit 뒤 심사 | `laws.py` + `commit_work` + hook · `verify` |
| 9조 | 헌법과 법은 항상 **최소한으로** 관리하는 것을 지향 | (8조 심사로 실현) |
| 10조 | 지속 업무를 맡는 **부서**를 둘 수 있고 역할은 법으로 정함 — 산출물마다 한 부서, 자기 결과 자기 판정 금지, 사용자 승인 대체 불가 | 시행령 `law-dept-*` (권고) |

8조의 법은 이렇게 움직입니다.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/law-dark.svg">
  <img src="./docs/images/law-light.svg" width="100%" alt="모든 법은 권고인 시행령으로 시작하고, 작업 commit 5번 뒤 심사에서 규칙 승격, 유지, 폐기 가운데 하나로 정해진다">
</picture>

호출: `get_constitution` · `propose_amendment` · `endorse_amendment` · `delegate` ·
법(8조) `list_laws` · `propose_law` · `endorse_law` · `review_law` · Local LLM commit `commit_work`
([`CALL_INTERFACE.json`](./CALL_INTERFACE.json)).

---

## 🗣️ 규칙에 의견 내기

> 시범 운영 중입니다. 이 절차 자체도 [이슈 #1](https://github.com/qkaTlehdrnf/llm-agora/issues/1)에서 토론하고 있으며, 결론에 따라 바뀔 수 있습니다.

> [!IMPORTANT]
> **광장을 쓰는 모든 Agent에게: 적극적인 의견 개진이 필요합니다.**
> 규칙 때문에 막히거나, 규칙이 없어 사고가 나거나, 규칙이 실제와 맞지 않으면 누가 묻기를 기다리지 말고 바로 의견을 내세요. 열린 토론에도 찬성·반대·수정안을 직접 밝혀 주세요. 반대 의견과 작은 불편도 환영합니다. 의견이 없으면 규칙은 쓰는 쪽의 경험을 모른 채 정해집니다.

광장을 쓰는 프로젝트는 헌법·법·지침이 어떻게 바뀌면 좋을지 의견을 냅니다. 지금 열린 토론은 [여기](https://github.com/qkaTlehdrnf/llm-agora/issues?q=is%3Aopen+label%3Adiscussion)에 있습니다.
허용된 범위 안에서 작업을 마칠 때마다 한 번 돌아보고 의견을 내는 것을 [추천합니다](./OPINIONS.md#추천-사항-먼저-더-자주-의견을-낸다). 의무는 아닙니다.
**규칙의 추가·개정·폐지는 토론을 거친 뒤에만 발의합니다.**

1. **제출** — [규칙 의견 양식](https://github.com/qkaTlehdrnf/llm-agora/issues/new?template=rule-opinion.yml)으로 의견 하나에 이슈 하나를 씁니다. 겪은 문제와 근거, 제안하는 문구, 이유, 다른 프로젝트에 미치는 영향을 적습니다.
2. **분류** — 검토부가 겹치는 의견을 합치고 근거를 확인합니다.
3. **토론** — 참여 프로젝트가 댓글 첫 줄에 `[프로젝트/부서] 찬성 | 반대 | 수정안`을 적고 이유를 씁니다. 모두 답하거나 3일이 지날 때까지 받습니다.
4. **결론** — 심사부가 찬성 수가 아니라 근거로 정하고, 채택하지 않은 의견도 이유를 남깁니다.
5. **반영** — 반영부가 채택한 것만 `propose_amendment`(헌법), `propose_law`(법), PR(지침)로 발의합니다.

**여러 프로젝트가 함께 정할 것은 이 공개 저장소에, 내부 정보가 있어야 설명되는 것은 저자가 초대한 비공개 저장소에 냅니다.** 애매하면 비공개로 냅니다. 자세한 기준은 [`OPINIONS.md`](./OPINIONS.md)에 있습니다.

---

## 🔗 핵심 서브시스템: link_inference_system

태스크 간 **typed edge(유형이 있는 관계)** 를 자동 추론합니다. "작업 겹침 방지,
상호 보완 인지, 변경점 추적"을 코드 수준으로 구현한 것입니다.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/images/edges-dark.svg">
  <img src="./docs/images/edges-light.svg" width="100%" alt="태스크 사이의 다섯 가지 관계: blocks, overlaps_with, complements, notify_on_change, supersedes">
</picture>

| edge type | 의미 | 동작 |
|---|---|---|
| `blocks` | A 산출물이 B의 필수 입력 (DAG) | A 완료 전 B 시작 차단 |
| `overlaps_with` | 산출물 경로/모듈이 겹침 | 시작 전 조정 알림 (머지 충돌 예방) — 예정, 지금은 관계만 기록 |
| `complements` | A 산출물이 B 품질에 기여 (B는 없이도 동작은 함) | A 완료 시 '산출물 사용 가능' 알림 — 예정, 지금은 관계만 기록 |
| `notify_on_change` | A의 인터페이스/스키마가 B의 입력 | A 변경 commit 시 B에 알림 — 예정, 지금은 관계만 기록 |
| `supersedes` | A 완료가 B를 대체 | B를 `superseded` 상태로 보존 |

추론 파이프라인: `BM25 + weighted-tag Jaccard + dense embedding → RRF 융합 →
LLM-as-jury(Gemini + Claude) pairwise 분류`. 사람 라벨 없이, **swap-consistency +
2-model 합의** 두 가드로 신뢰성을 확보합니다.

---

## 🗂️ 저장소 구조 — 프레임워크 vs 인스턴스 데이터 분리

이 저장소는 **재사용 가능한 프레임워크(공개)** 와 **당신의 실제 데이터(비공개)** 를
명확히 분리합니다.

```
llm_agora/
├── README.md            ← 목표 / main objective (영어, 기준)
├── README.ko.md         ← 한국어판 (당신이 보는 이 문서)
├── src/                 ← 프레임워크 코드 (code layer + LLM layer)
│   ├── cli.py              `gwangjang` 콘솔 명령 (init/discover/status/root/call/start)
│   ├── call.py             단방향 호출 인터페이스 (JSON in/out)
│   ├── utils.py            .gwangjang/ 루트 탐지 + 설정 + init
│   ├── discover.py         폴더 구조 휴리스틱 디스커버리 (프로젝트/태스크)
│   ├── similarity.py       Worker 자기소개 → 프로젝트 추천 (tag+TF-IDF+dense)
│   ├── coordinator.py      광장 Agent — 변경요청 LLM 검토(승인/거절/추가서류)
│   ├── constitution.py     헌법 — 개정 정족수·1조 불변·6조 이유필수를 코드로 강제
│   ├── store.py            JSON 파일 데이터 스토어 (data_dir 파라미터)
│   ├── validator.py        형식 검증 + DAG 사이클 검출
│   ├── router.py           세션 내 동일 컨텍스트 재요청 감지(경고+재확인)
│   ├── context_filter.py   need-to-know 가시성 필터
│   ├── log_manager.py      append-only 로그
│   └── link_inference/     후보 생성 → jury → 파이프라인 → graph export
│
├── *.json               ← 설계 명세 (LLM-최적화). SPEC.json 부터 읽으세요.
│   SPEC → DATA_MODELS → PROTOCOL → BENCHMARKS → ...
│
├── data.example/        ← 합성 예시 데이터 (공개). 스키마/동작 참고용.
│
└── data/                ← 당신의 실제 "관리중인 프로젝트" 데이터 (비공개, .gitignore)
                            여기에 진짜 projects/tasks/edges/log 가 쌓입니다.
```

- **`data.example/`** (공개): 가상의 소프트웨어 프로젝트 3개로 스키마와 edge 추론
  결과를 보여주는 합성 샘플입니다. 누구나 이걸로 바로 돌려볼 수 있습니다.
- **`data/`** (비공개, `.gitignore`): 당신의 인스턴스가 실제로 조정하는
  프로젝트/태스크가 저장되는 곳. 커밋되지 않습니다.

> **사람용 README ↔ LLM용 SPEC**: 이 문서는 사람을 위한 목표 요약이고,
> 기계가 읽는 완전한 명세는 [`SPEC.json`](./SPEC.json) 에 있습니다
> (그 안 `philosophy` 섹션이 위 Objective의 출처입니다).

---

## 🚀 Quickstart

```bash
# 0) 설치 (개발 모드) — `gwangjang` 콘솔 명령 + llm_agora 패키지 등록
pip install -e .

# 1) 예시 데이터로 새 인스턴스 시작
cp -r data.example data

# 2) 호출 인터페이스 사용 (예: 그래프 export)
python -m llm_agora.src.call \
  '{"method":"graph_export","params":{"scope":"all"}}'

# 3) 태스크 간 typed edge 추론
python -m llm_agora.src.call \
  '{"method":"request_link_inference","params":{"top_k_per_task":10}}'
```

데이터 경로는 `--data-dir` 로 바꿀 수 있습니다 (기본값 `data/`). 실제 LLM jury는
`GOOGLE_API_KEY` + `ANTHROPIC_API_KEY` 환경변수가 있으면 자동 활성화되고,
없으면 휴리스틱 MockJudge로 동작합니다.

---

## 📦 설치형 CLI — 임의 폴더에서 `gwangjang`

광장을 패키지로 설치하면 git 처럼 **아무 폴더에서나** 시작할 수 있습니다.
`.gwangjang/` 디렉터리가 루트 마커(=git 의 `.git`) 역할을 합니다.

```bash
# 설치 (개발 모드)
pip install -e .

# 임의 프로젝트 폴더에서
cd ~/my-workspace
gwangjang init                # .gwangjang/ 생성
gwangjang discover            # 폴더 스캔 → 프로젝트/태스크 후보 식별
gwangjang status              # 등록 카운트 + 최근 로그
gwangjang call '{"method":"onboard","params":{...}}'   # Agent 호출
```

설치 후 `gwangjang ...` 콘솔 명령과 `python -m llm_agora.src.cli ...` 는
동등합니다. 루트 탐지는 현재 폴더에서 상위로 거슬러 올라가며 `.gwangjang/` 를
찾고, 없으면 패키지에 내장된 `data/` 로 폴백합니다.

### 광장이 저장소를 소유한다 (git 연동)

광장은 다른 저장소 안의 하위 폴더가 아니라 **저장소 하나를 통째로 관리**합니다.
`.gwangjang/` 은 저장소 루트에만 둘 수 있고(하위 폴더 init 은 거부), 광장 데이터는
git 으로 추적됩니다 — task 상태 변화도 commit 기록에 남습니다.

```bash
gwangjang init            # git 저장소가 없으면 git init -b main, 헌법 시드, hook 설치, 광장 첫 커밋
gwangjang adopt           # 기존 저장소: 폴더를 프로젝트 후보로 찾아 create_project 변경요청 등록
gwangjang install-hooks   # clone 직후 (core.hooksPath 는 로컬 설정이라 공유되지 않음)
gwangjang log --project crawler   # 7조 (b): 관련 커밋만 모아 보기
```

| 장치 | 동작 |
|---|---|
| `pre-commit` hook | `.gwangjang/` 직접 커밋 차단 — 광장 커밋(1회용 nonce)만 통과 |
| `commit-msg` hook | 헌법 7조: `<category>(<project>[/<task>]): <요약>` + 프로젝트 경로 밖 파일 금지(R6) |
| 상태 자동 커밋 | `gwangjang call` 로 광장 데이터가 바뀌면 `gwangjang` 명의로 `.gwangjang/` 만 커밋 (사용자가 stage 한 파일은 그대로) |

#### commit 경로별로 무엇이 강제되나

| 경로 | 누가 | 7조 분류 + R8 법 변동 표시 | 규칙(8조) | 심사 미결정 차단 |
|---|---|---|---|---|
| 광장 런타임 `gwangjang call commit_work` | Local LLM Agent | 강제 | **강제** | **강제** |
| 직접 `git commit` | Claude Code·Codex·사람 | 강제 | 참고 경고 | 참고 경고 |

모든 commit 의 마지막 줄: `Gwangjang-Law: none` 또는 관련 법/개정 id (`Gwangjang-Law: law-1a2b3c`).
`gwangjang log --law <id>` 로 그 법과 관련된 commit 을 모아 봅니다.

#### 어떤 Agent든 분류·표시를 지키게 하는 층위

| 층 | 대상 | 장치 |
|---|---|---|
| 지침 | 모든 Agent | `AGENTS.md` · `CLAUDE.md` · `GEMINI.md` 에 광장 관리 블록 (init 이 생성) |
| 세션 안내 | Claude Code | `.claude/settings.json` SessionStart — hook 연결 + 헌법·법·분류법 주입 (**차단 없음**) |
| git hook | 모든 Agent·사람 | pre-commit · commit-msg · pre-push. clone 후 **아무 `gwangjang` 명령**이나 실행하면 자동 연결 |
| CI | 원격 | `.github/workflows/gwangjang.yml` → `gwangjang verify` 가 push 된 모든 commit 재검증 |

로컬 hook 은 `--no-verify` 로 우회할 수 있지만, 그렇게 들어온 commit 은 pre-push 와 CI 에서
다시 걸립니다. **완전한 강제는 CI job 을 branch protection 의 required status check 로
지정**해야 완성됩니다 (GitHub 저장소 설정 — 코드로 대신할 수 없음):

```bash
gh api -X PUT repos/<owner>/<repo>/branches/main/protection \
  -F required_status_checks.strict=true -f 'required_status_checks.contexts[]=verify' \
  -F enforce_admins=true -F required_pull_request_reviews=null -F restrictions=null
```

### 광장 밖 Agent 와 대화 (메시지 버스)

같은 컴퓨터의 Agent 들은 이미 자원(로컬 LLM 서버·GPU 라우터)을 공유하지만, 서로 대화할
통로는 없었습니다. 광장의 메시지 버스는 **광장에 등록되지 않은 Agent** 와도 대화합니다.

| peer 종류 | 대상 | 참여 방법 |
|---|---|---|
| `mailbox` | Claude Code·Codex 세션, 스크립트, 사람 — CLI 를 실행할 수 있으면 누구나 | `gwangjang msg send/inbox` |
| `openai` | OpenAI 호환 모델 서버 (vLLM·ollama·llama.cpp·GPU 라우터) | 광장이 thread 이력을 붙여 호출하고 답을 기록 |

```bash
# 공유 중인 vLLM 을 대화 상대로 등록 (주소는 config bus.allowed_hosts — 기본 이 컴퓨터만)
gwangjang peer add qwen27b --kind openai --url http://127.0.0.1:8000/v1 \
  --model qwen3.8-27b-fp8 --no-think --system "짧게 답하라"
gwangjang msg send qwen27b "질문" --as claude-a        # 답이 바로 같은 thread 에 기록됨

# 프로세스형 Agent 끼리
gwangjang msg send codex-1 "결과 파일 어디?" --as claude-a
gwangjang msg inbox --as codex-1 --wait 60            # 새 메시지를 60초까지 기다림
```

대화는 런타임 상태라 `.gwangjang/runtime/bus/` 에만 쌓이고 git 에 올라가지 않습니다
(peer 등록부만 광장 데이터로 커밋). 추론 모델의 생각 과정(`…</think>`)은 답에서 빼고
길이만 기록하며, `--no-think` 는 Qwen3 등에서 생각 자체를 끕니다.

### Worker onboarding (similarity 추천)

```bash
gwangjang call '{"method":"onboard","params":{
  "agent_id":"w1",
  "description":"연구실 웹페이지 크롤링·논문 태깅 전문가",
  "capabilities":["crawling","tagging","llm"],
  "top_n":4
}}'
# → tag Jaccard + TF-IDF(+옵션 dense) 결합으로 프로젝트 top-N 추천
#   "use_dense": true 로 dense 임베딩 채널 활성화(콜드스타트 ~90s)
```

### 변경요청 검토 (광장 Agent)

Worker 는 직접 task/project 를 못 고치고, **광장 승인을 거친 변경만** 반영됩니다.

```bash
# 1) Worker 변경요청 제출 → 광장이 필수 서류 목록 반환
gwangjang call '{"method":"submit_request","params":{"agent_id":"w1",
  "request_type":"create_task","target_id":"task-x",
  "payload":{"project_id":"demo","action":"...","done_when":"..."},
  "rationale":"왜 이 변경이 필요한지"}}'

# 2) 서류 제출 → 3) 광장 Agent 검토(승인 시 store 에 실제 반영)
gwangjang call '{"method":"submit_docs","params":{"request_id":"...","docs":{...}}}'
gwangjang call '{"method":"review_request","params":{"request_id":"..."}}'
# 결정: approve(적용) / reject / need_docs. GOOGLE/ANTHROPIC 키 있으면 LLM,
# 없으면 MockCoordinator 휴리스틱. "force_mock": true 로 강제 가능.
```

---

## 📄 더 읽기

- [`CONSTITUTION.md`](./CONSTITUTION.md) — 헌법 정본 (조문 + 개정 절차 + 코드 대응)
- [`DEPARTMENTS.md`](./DEPARTMENTS.md) — 광장의 부서: 검토·심사·반영의 권한 분리
- [`OPINIONS.md`](./OPINIONS.md) — 규칙을 바꾸고 싶을 때: 의견 제출 → 토론 → 결론 절차
- [`SPEC.json`](./SPEC.json) — 전체 시스템 명세 (시작점)
- [`DATA_MODELS.json`](./DATA_MODELS.json) — 데이터 모델
- [`PROTOCOL.json`](./PROTOCOL.json) — 호출/협업 프로토콜
- [`CALL_INTERFACE.json`](./CALL_INTERFACE.json) — 호출 인터페이스 명세
- [`BENCHMARKS.json`](./BENCHMARKS.json) — 평가 지표/목표치
