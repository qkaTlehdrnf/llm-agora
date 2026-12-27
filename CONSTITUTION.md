# 광장 헌법 (Constitution)

> 광장의 규칙은 프롬프트로 설명되는 권고가 아니라 **코드가 강제하는 경계**다.
> 이 문서는 헌법의 정본(正本)이며, 기계가 읽는 형태는
> [`data/constitution.json`](./data/constitution.json), 집행 코드는
> [`src/constitution.py`](./src/constitution.py) 이다. 조문·개정 절차·정족수는
> 모두 코드에서 검증되며 하위 Agent의 프롬프트로 우회할 수 없다.

`version 6` · 핵심 Agent 로스터(seed): `["gwangjang"]`

| version | 개정 | 절차 |
|---|---|---|
| 1 | 시드(1~6조) | 저자 초안 |
| 2 | 7조 추가 (commit 기록 규제) | `amend-d5b7f6af` — 발의 `wj` → 핵심 `gwangjang` 비준(1/1), 2026-09-14 |
| 3 | 8조 추가 (법의 단계: 시행령 → 규칙, 5-commit 심사) | `amend-cdea7eab` — 발의 `wj` → 핵심 `gwangjang` 비준(1/1), 2026-10-06 |
| 4 | 9조 추가 (최소주의) | `amend-88e70f16` — 발의 `wj` → 핵심 `gwangjang` 비준(1/1), 2026-10-06 |
| 5 | 8조 개정 — 법은 기본적으로 Local LLM 용, 규칙 강제는 광장 런타임 경로만, 분류·법 변동 표시는 모두에게 | `amend-d4366291` — 발의 `wj` → 핵심 `gwangjang` 비준(1/1), 2026-10-07 |
| 6 | 10조 추가 (부서) | `amend-dept-10` — 발의 `claude-code` → 사용자(광장 저자) 승인 "10조 비준" → 핵심 `gwangjang` 비준(1/1), 2026-12-26 |

---

## 조문 (Articles)

각 조는 **만들어진 이유(reason)** 와 함께 기록된다 (6조의 자기적용).

### 1조 — 가변성 (불변 · IMMUTABLE)
> 모든 헌법은 변경될 수 있다. **단, 이 조항 자체는 개정할 수 없다.**

**이유**: 가변성을 유일하게 고정된 지점으로 두어, 헌법이 경직되지 않으면서도
"무엇이든 바꿀 수 있다"는 토대만은 흔들리지 않게 하기 위함. — 코드는 1조를
개정·삭제·약화하는 어떤 개정안도 거부한다(전면 교체 시에도 1조는 원문 보존 필수).

### 2조 — 전면 교체 정족수
> 핵심 Agent의 **2/3** 이 동의하는 순간, 헌법은 교체될 수 있다.

**이유**: 전면 교체는 체계 전체를 바꾸므로 단순 추가(1/2)보다 높은 합의 문턱을 둔다.

### 3조 — 독립 TASK · 최소 PROMPT
> Agent는 최대한 **독립적인 TASK** 로 진행하며 **최소한의 PROMPT** 를 유지한다.
> (독립적 = 추가 정보 없이 주어진 정보만으로 실행한 결과가 추가 정보가 있을 때와
> 동일하거나, 다른 TASK와 겹치는 작업 없이 자신의 작업이 온전히 반영되는 상태.)

**이유**: 광장의 핵심 인사이트 — 최소 지식·최소 컨텍스트의 독립 TASK 다수가
코드 규제 아래 창발적으로 대형 시스템을 굴린다. `context_filter`(need-to-know)와
`link_inference`(overlaps_with·blocks-DAG)가 이 조를 기계적으로 집행한다.

### 4조 — 핵심 Agent의 Orchestration
> 핵심 Agent는 하위 Agent에게 핵심적인 업무를 지시하고, 긴 Prompt를 유지할 수
> 있으며, 주어진 목적을 위하여 하위 Agent를 **Orchestration** 한다.

**이유**: 독립 TASK(3조)를 조립해 목적을 달성할 조정자가 필요하다. 조정 부담과
긴 컨텍스트는 핵심 Agent에 집중시켜 하위 Agent는 가볍게 유지한다.

### 5조 — 발의와 비준
> 헌법은 **누구나 제의** 할 수 있으며, 제의는 상위 Agent의 허락 하에 위로 결재가
> 올라가고, 최종적으로 핵심 Agent **절반(1/2)** 의 동의 아래에 추가될 수 있다.

**이유**: 개정 발의를 개방하되(누구나), 결재 상향과 핵심 Agent 정족수로 품질·책임을 건다.

### 6조 — 이유의 기록
> 모든 규칙은 해당 규칙이 만들어진 **이유와 함께 기록** 되어야 한다.

**이유**: 이유 없는 규칙은 나중에 검증·폐기가 불가능하다. 실패 기반 규칙 누적
(casebook) 방침과 동일 정신. — 코드는 이유 없는 조항/발의를 거부한다.

### 7조 — commit 기록의 규제
> git commit은 광장 **자체의 분류 방식** 에 따라 commit 내용을 분류해야 하며, 이
> 분류는 **rule-based** 로 commit 메시지와 내용 양쪽에 규제로 적용된다. 목표는
> 나중에 그 기록을 보았을 때 (a) **어떤 내용이었는지 즉시 알 수 있고**, (b) **관련된
> 내용만 한꺼번에 모두 모아 볼 수 있게** 하는 것이다.

**이유**: commit 기록은 시스템의 유일한 시간축 기록이다. 메시지가 자유형식이면
나중에 무엇이 왜 바뀌었는지 복원할 수 없고, 관련 변경을 한 번에 모아 볼 수 없어
독립 TASK(3조)의 결과가 시간축에서 흩어진다. 프롬프트 권고가 아니라 rule-based
규제로 두어야 Agent가 우회할 수 없다(코드 규제 원칙). 6조와 같은 정신 — 기록은
나중에 검증·회고 가능해야 한다.

**집행 (P1, `src/commit_policy.py` + `.gwangjang/hooks/commit-msg`)**: 첫 줄은
`<category>(<project>[/<task>]): <요약>`. 범주는 `config.json` 의 `commit_policy.categories`.
R1 형식 · R2 범주 · R3 등록 프로젝트(또는 `repo`) · R4 등록 태스크 · R5 `gwangjang`
범주/scope 는 광장 상태 커밋 전용 · **R6 내용 규제** — 프로젝트 scope 커밋은 그 프로젝트
`path` 밖 파일을 담을 수 없다 · R7 첫 줄 길이. (b) 모아보기 = `gwangjang log --project/--task/--category`.
로컬 hook 은 `--no-verify` 로 우회 가능하므로, 우회 불가 강제는 원격 branch protection 이 맡는다.

### 8조 — 법의 단계: 시행령과 규칙
> 헌법 아래의 법은 시행령과 규칙 두 단계로 나뉜다. (1) 모든 법은 시행령으로 시작한다. 시행령은 반드시 지켜야 하는 관문이 아니라 '이런 방향으로 가면 좋겠다'는 권고이며, 어겨도 commit은 막히지 않고 경고와 준수 기록만 남는다. (2) 규칙은 반드시 지켜야 한다. 광장의 법은 기본적으로 광장 런타임을 통해 일하는 Local LLM Agent를 위한 것이며, 이들의 commit은 rule-based 관문이 헌법과 규칙의 준수 여부를 항상 검사한다. Claude Code·Codex처럼 git을 직접 쓰는 Agentic 코딩 도구에게는 규칙을 rule-based로 강제하지 않는다. 다만 누가 만든 commit이든 7조의 분류와 법 변동 여부 표시는 반드시 갖춰야 하며, 갖추지 않은 commit은 받지 않는다. (3) 시행령은 시행(또는 직전 심사) 뒤 commit 5번마다 심사를 받아 폐기·규칙 승격·유지 중 하나로 결정된다. 심사가 결정되지 않으면 이후 5번의 commit 동안 경고하고, 그 뒤에는 결정될 때까지 Local LLM Agent의 commit을 받지 않는다. 규칙으로 승격하려면 rule-based로 검사할 수 있어야 한다. (4) 규칙을 폐지하거나 개정하려면 Agent의 협의를 거쳐, 그 규칙을 폐지(개정)한다는 조건을 단 시행령을 시행한다. 이 시행령도 commit 5번 뒤 심사에서 승격되면 대상 규칙이 폐지(개정)된다.

**이유**: 처음부터 강제 규칙으로 만들면 검증되지 않은 규칙이 작업을 막고, 권고로만 두면 아무것도 쌓이지 않는다. 시행령으로 먼저 시험해 실제 commit에서 지켜졌는지 근거를 모은 뒤 승격·폐기를 정하면 규칙이 경험으로 검증된다(실패 기반 규칙 누적과 같은 정신). 심사를 강제하지 않으면 시행령이 방치되어 쌓이므로 유예 뒤 차단한다. 규칙 폐지·개정도 같은 시험 기간과 협의를 거치게 해, 한 Agent의 판단만으로 규칙이 사라지는 것을 막는다. 규칙 강제를 Local LLM으로 한정하는 이유: 작은 Local LLM은 프롬프트로 받은 규칙을 잊거나 우회하기 쉬워 코드 강제가 필요하지만, Agentic 코딩 도구는 스스로 판단·검증하므로 rule-based 관문이 작업을 막기만 한다. 그래도 commit 기록의 분류와 법 변동 표시는 누가 commit하든 나중의 회고와 모아보기(7조)에 빠질 수 없어 모두에게 강제한다.

**집행 (`src/laws.py`, 데이터 `.gwangjang/data/laws.json`)**:

| 상태 | 뜻 | commit 관문 |
|---|---|---|
| `decree` 시행령 | 권고 | 어겨도 통과, 경고만. 심사 때 준수율(최근 commit 중 지킨 수)이 근거로 붙는다 |
| `rule` 규칙 | 강제 (**광장 런타임 경로 = Local LLM** 만) | 런타임 commit(`commit_work`)의 위반 거부. 직접 git commit(Claude Code·Codex·사람)에는 참고 경고만 |
| `proposed` | 규칙 폐지·개정 시행령의 협의 대기 | 핵심 Agent ⌈1/2⌉ 동의(`endorse_law`) 시 시행령으로 시행 |
| `abolished` / `executed` | 폐기됨 / 폐지·개정을 집행하고 소멸 | — |

- 시계 = **작업 commit**(광장 명의가 아닌 commit) 수. 시행·심사 시점을 `baseline` 으로 기록.
- **모두에게 강제**: 7조 분류(R1~R7) + **R8 법 변동 표시** — 모든 commit 마지막 줄에 `Gwangjang-Law: none` 또는 관련 법/개정 id. 법 파일이 바뀌었는데 `none` 이거나 없는 id 면 거부.
- 경과 5 → 심사 대기(경고) · 경과 10 → Local LLM(런타임) commit 차단. 결정은 핵심 Agent 과반(`review_law`: `abolish`/`promote`/`keep`, 이유 필수).
- 승격 조건: 선언형 `check`(`message_regex`·`message_forbid_regex`·`path_forbid`·`max_files`·`require_trailer`)가 있어야 한다 — 임의 코드 실행은 허용하지 않는다.
- 경로 판별: 광장 런타임(`gwangjang call commit_work`)은 1회용 runtime nonce 로 hook 이 확인하고, 원격(pre-push·CI)에서는 `Gwangjang-Path: runtime` trailer 로 판단한다.
- 분류·법 변동 표시를 어떤 Agent든 지키게 하는 장치: `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` 지침, Claude Code SessionStart 안내(차단 없음), git hook(아무 `gwangjang` 명령이 자동 연결), pre-push·CI. 자세한 층위는 `src/agent_bootstrap.py`.

### 9조 — 최소주의
> 헌법과 법(시행령·규칙)은 항상 최소한으로 관리하는 것을 지향한다.

**이유**: 법이 늘수록 모든 Agent가 알아야 할 컨텍스트가 커져 3조(최소 PROMPT)와 충돌하고, 서로 어긋나는 규칙이 생길 여지도 커진다. 법이 적을수록 지키기 쉽고 검증하기 쉽다.

**집행**: 코드로 강제하지 않는다(판단의 문제). 대신 8조 심사가 그 수단이다 — 근거(준수율)가
약한 시행령은 폐기하고, 같은 목적의 법은 새로 만들지 않고 개정한다.

### 10조 — 부서
> 광장은 지속되는 업무를 맡는 부서를 둘 수 있으며, 부서의 역할과 경계는 법(8조)으로 정한다. (1) 하나의 산출물은 한 부서만 고친다. (2) 결과를 만든 부서는 그 결과의 합격을 스스로 판정하지 않는다. (3) 부서의 법은 사용자의 승인을 대신하지 않는다.

**이유**: 역할이 겹치면 같은 파일을 서로 덮어쓰고, 만든 쪽이 스스로 합격을 주면 오류가 남는다. 2026-12-01에는 승인된 PROD 변경 2건의 전제가 별도의 웹 대조에서야 틀린 것으로 드러났다. 부서마다 헌법을 고치지 않도록 원칙만 헌법에 두고 세부는 법에 맡긴다(9조).

**집행**: 코드로 강제하지 않는다. 부서별 역할은 시행령(`law-dept-*`)이며 `list_laws` 로 읽는다.

---

## 개정 절차 (Amendment process)

1. **발의** — 누구나 `propose_amendment` (5조). 발의 단계에서 코드가 즉시 검증:
   - 1조를 건드리면 → `AMENDMENT_ILLEGAL` (불변).
   - 이유(reason)가 비면 → `AMENDMENT_ILLEGAL` (6조).
2. **결재 상향 / 표결** — `endorse_amendment`.
   - 비핵심 Agent = **결재 상향**(endorsement, 정족수엔 미포함).
   - 핵심 Agent = **비준표**(core vote).
3. **비준** — 핵심 Agent 정족수 충족 순간 자동 적용(`version`+1, `constitution.json` 교체).

| 개정 종류 | 정족수 | 근거 |
|---|---|---|
| `replace` (전면 교체) | 핵심 Agent **⌈2/3⌉** | 2조 |
| `add` (조항 추가) | 핵심 Agent **⌈1/2⌉** | 5조 |
| `amend_article` (조항 수정) | 핵심 Agent **⌈1/2⌉** | 5조 (1조 대상은 불가) |
| `roster_change` (핵심 Agent 로스터 변경) | 핵심 Agent **⌈1/2⌉** | 5조 |

> "핵심 Agent"는 `constitution.json`의 `core_agents` 로스터로 정의되며, 로스터
> 자체의 변경도 개정(`roster_change`)을 거쳐야 한다 — 무한 자기부여 방지.

---

## 조문 ↔ 집행 코드 대응 (Constitution ⇄ code)

헌법은 완전한 신규 규범이 아니라, 상당 부분 **기존 코드 장치에 헌법적 이름을 부여**한 것이다.

| 조 | 집행 코드 | 호출 메서드 | 검증 |
|---|---|---|---|
| 1조 (불변) | `constitution.py` `Constitution` 검증자 + `check_amendment_legal` | `propose_amendment` | 1조 개정 시도 차단 ✅ |
| 2조 (교체 2/3) | `required_core_votes("replace", n)` = ⌈2n/3⌉ | `endorse_amendment` | n=3→2표에서 비준 ✅ |
| 3조 (독립·최소) | `context_filter`(need-to-know) + `link_inference`(`overlaps_with`, blocks-DAG) | `get_context` | 격리·겹침·의존 사이클 집행 ✅ |
| 4조 (orchestration) | `_method_delegate` + `Router`(위임 순환 가드) | `delegate` | 비핵심 위임 차단 ✅ · 순환 가드는 Agent별 그래프라 A→B→A 미검출, CLI 1회성 프로세스에선 상태 소멸 ⚠️ (P4) |
| 5조 (발의·1/2) | `required_core_votes(add, n)` = ⌈n/2⌉ + endorsement/vote 분리 | `propose_amendment` / `endorse_amendment` | 누구나 발의·1/2 비준 ✅ |
| 6조 (이유 기록) | `Article.reason` 필수 필드 + `check_amendment_legal` + 로그 `rationale` | 전 메서드 | 이유 없는 조항 차단 ✅ |
| 7조 (commit 규제) | `commit_policy.check_commit` (R1~R7) + `check_law_declaration` (R8) + commit-msg/pre-commit hook + `gitops.commit_state` | `gwangjang log [--law]` | 메시지·내용 규제·법 변동 표시·모아보기 ✅ · pre-push·CI 재검증 ✅ |
| 8조 (시행령→규칙) | `laws.py` (`propose`/`endorse`/`review`/`evaluate_commit`) + 런타임 경로 `gitops.commit_work` + commit-msg·pre-push hook + `gwangjang verify` | `propose_law` / `endorse_law` / `review_law` / `list_laws` / `commit_work` | 권고·강제 구분, Local LLM 만 규칙 강제, 5-commit 심사, 유예 뒤 차단 ✅ |
| 9조 (최소주의) | — (8조 심사로 실현) | — | 코드 강제 없음 (의도) |
| 10조 (부서) | — (시행령 `law-dept-*`) | `list_laws` | 코드 강제 없음 (권고) |

> 참고 — 두 종류의 "cycle": 3조의 blocks-DAG 위상 사이클은 `validator.py`가,
> 4조 위임 체인의 호출 순환은 `router.py`가 각각 검출한다.
