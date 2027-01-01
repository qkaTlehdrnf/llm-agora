"""광장 헌법 (Constitution) — code_regulation applied to the rules themselves.

The 광장's rules are not merely prose an agent can talk its way around: the
*constitution's own amendment process* is enforced in code here, exactly like
context isolation or the re-entry guard. A worker's prompt cannot bypass any of:

  * **Art.1 immutability** — every article may be amended EXCEPT Art.1 (the
    meta-rule "all articles are amendable"). Any amendment that would drop or
    weaken Art.1 is rejected in code.
  * **Art.6 reason-required** — a proposal, and every article it introduces or
    changes, must carry a non-empty ``reason``. Rules without a recorded reason
    cannot enter the constitution.
  * **Quorum thresholds** — REPLACE needs ⌈2/3⌉ of core agents (Art.2); ADD /
    amend needs ⌈1/2⌉ (Art.5). Tallied over the authoritative core-agent
    roster, which itself can only change through an amendment.

The seed constitution below is the user-authored core concept of 광장.
"""
from __future__ import annotations

from math import ceil
from pathlib import Path
from typing import Any, Literal
import json

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Amendment kinds.
AmendmentKind = Literal["add", "amend_article", "replace", "roster_change"]
_REPLACE = "replace"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class Article(BaseModel):
    """A single constitutional article. Art.6: ``reason`` is mandatory."""

    model_config = ConfigDict(extra="forbid")

    number: int = Field(ge=1)
    text: str = Field(min_length=1)
    reason: str = Field(min_length=1)  # Art.6 — enforced by the type itself.
    immutable: bool = False


class Constitution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    articles: list[Article]
    core_agents: list[str] = Field(default_factory=list)
    ratified_at: str | None = None

    @field_validator("articles")
    @classmethod
    def _art1_is_the_immutable_meta_rule(cls, arts: list[Article]) -> list[Article]:
        by_num = {a.number: a for a in arts}
        one = by_num.get(1)
        if one is None or not one.immutable:
            raise ValueError(
                "Art.1 must exist and be immutable (the meta-rule that all "
                "articles are amendable is itself the one thing that is not)."
            )
        return arts

    @model_validator(mode="after")
    def _unique_numbers(self) -> "Constitution":
        nums = [a.number for a in self.articles]
        if len(nums) != len(set(nums)):
            raise ValueError("duplicate article numbers")
        return self

    def article(self, number: int) -> Article | None:
        return next((a for a in self.articles if a.number == number), None)


class AmendmentProposal(BaseModel):
    """A proposed change. Art.5: anyone may propose; endorsements escalate the
    proposal upward; core-agent votes are the terminal ratification gate."""

    model_config = ConfigDict(extra="forbid")

    id: str
    kind: AmendmentKind
    proposer: str
    reason: str = Field(min_length=1)  # Art.6.
    payload: dict[str, Any] = Field(default_factory=dict)
    endorsements: list[str] = Field(default_factory=list)  # escalation chain
    core_votes: list[str] = Field(default_factory=list)  # ratifying core agents
    status: Literal["open", "ratified", "rejected"] = "open"
    created_at: str | None = None
    resolved_at: str | None = None


# ---------------------------------------------------------------------------
# Quorum (Art.2 replace = 2/3, Art.5 add/amend = 1/2)
# ---------------------------------------------------------------------------
def required_core_votes(kind: AmendmentKind, n_core: int) -> int:
    """Minimum ratifying core votes for `kind` given `n_core` core agents."""
    if n_core <= 0:
        raise ValueError("no core agents: constitution cannot be amended")
    if kind == _REPLACE:
        return ceil(2 * n_core / 3)  # Art.2
    return ceil(n_core / 2)  # Art.5 (add / amend_article / roster_change)


# ---------------------------------------------------------------------------
# Legality — Art.1 immutability + Art.6 reason-required (uncircumventable)
# ---------------------------------------------------------------------------
def _articles_from_payload(kind: AmendmentKind, payload: dict) -> list[dict]:
    if kind in ("add", "amend_article"):
        art = payload.get("article")
        return [art] if art else []
    if kind == _REPLACE:
        return list((payload.get("constitution") or {}).get("articles", []))
    return []  # roster_change carries no articles


def check_amendment_legal(p: AmendmentProposal, current: Constitution) -> None:
    """Raise ValueError if the proposal violates an in-code invariant."""
    # Art.6 — the proposal itself and every article it introduces need a reason.
    if not (p.reason or "").strip():
        raise ValueError("Art.6: proposal has no recorded reason")
    for art in _articles_from_payload(p.kind, p.payload):
        if not str(art.get("reason", "")).strip():
            raise ValueError(
                f"Art.6: article {art.get('number','?')} has no recorded reason"
            )

    # Art.1 — the immutable meta-rule may never be amended away.
    if p.kind == "amend_article" and int(p.payload.get("article", {}).get("number", 0)) == 1:
        raise ValueError("Art.1 is immutable and cannot be amended")
    if p.kind == "roster_change":
        return
    if p.kind == _REPLACE:
        repl = Constitution.model_validate(p.payload["constitution"])  # runs Art.1 validator
        one = repl.article(1)
        cur_one = current.article(1)
        if one is None or not one.immutable or (cur_one and one.text != cur_one.text):
            raise ValueError(
                "Art.1 is immutable: a replacement must preserve Art.1 verbatim"
            )


# ---------------------------------------------------------------------------
# Tally + apply
# ---------------------------------------------------------------------------
def tally(p: AmendmentProposal, current: Constitution) -> tuple[bool, int, int]:
    """Return (ratified, have_votes, needed_votes) over the core roster."""
    core = set(current.core_agents)
    have = len({v for v in p.core_votes if v in core})
    needed = required_core_votes(p.kind, len(core))
    return have >= needed, have, needed


def apply_amendment(
    p: AmendmentProposal, current: Constitution, when: str | None = None
) -> Constitution:
    """Produce the amended Constitution. Caller must have checked legality+tally."""
    check_amendment_legal(p, current)  # defence in depth
    data = current.model_dump(mode="json")

    if p.kind == _REPLACE:
        nxt = Constitution.model_validate(p.payload["constitution"])
        data = nxt.model_dump(mode="json")
        data["core_agents"] = current.core_agents  # roster carries over
    elif p.kind == "add":
        data["articles"].append(p.payload["article"])
    elif p.kind == "amend_article":
        num = int(p.payload["article"]["number"])
        data["articles"] = [
            p.payload["article"] if a["number"] == num else a for a in data["articles"]
        ]
    elif p.kind == "roster_change":
        add = p.payload.get("add", [])
        remove = set(p.payload.get("remove", []))
        roster = [a for a in data["core_agents"] if a not in remove]
        roster += [a for a in add if a not in roster]
        data["core_agents"] = roster

    data["version"] = current.version + 1
    data["ratified_at"] = when
    return Constitution.model_validate(data)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
def constitution_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "constitution.json"


def load_constitution(data_dir: Path | str) -> Constitution:
    path = constitution_path(data_dir)
    if path.exists():
        return Constitution.model_validate(json.loads(path.read_text(encoding="utf-8")))
    return seed_constitution()


def save_constitution(data_dir: Path | str, c: Constitution) -> None:
    constitution_path(data_dir).write_text(
        json.dumps(c.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def amendments_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "amendments.json"


def load_amendments(data_dir: Path | str) -> list[AmendmentProposal]:
    path = amendments_path(data_dir)
    if not path.exists():
        return []
    return [AmendmentProposal.model_validate(d) for d in json.loads(path.read_text("utf-8"))]


def save_amendments(data_dir: Path | str, items: list[AmendmentProposal]) -> None:
    amendments_path(data_dir).write_text(
        json.dumps([a.model_dump(mode="json") for a in items], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Seed — the user-authored 광장 constitution
# ---------------------------------------------------------------------------
def seed_constitution() -> Constitution:
    # version 6 = seed 1~6조 + 7조 (amend-d5b7f6af, 2026-09-14) + 8조 (amend-cdea7eab)
    # + 9조 (amend-88e70f16, 2026-10-06) + 8조 개정 (amend-d4366291, 2026-10-07: 규칙 강제는
    # Local LLM 런타임 경로, 분류·법 변동 표시는 모두에게)
    # + 10조 (amend-dept-10, 2026-12-26: 부서). data/ 는 gitignore 라 새
    # 인스턴스는 여기서 시드되므로 비준 결과를 그대로 반영한다.
    return Constitution(
        version=6,
        core_agents=["gwangjang"],  # bootstrap roster; grows via roster_change amendment
        articles=[
            Article(
                number=1,
                immutable=True,
                text="모든 헌법은 변경될 수 있다. (단, 이 조항 자체는 개정할 수 없다.)",
                reason="가변성을 유일하게 고정된 지점으로 두어, 헌법이 경직되지 않으면서도 "
                "'무엇이든 바꿀 수 있다'는 토대만은 흔들리지 않게 하기 위함.",
            ),
            Article(
                number=2,
                text="핵심 Agent의 2/3이 동의하는 순간, 헌법은 교체될 수 있다.",
                reason="전면 교체는 체계 전체를 바꾸므로, 단순 추가(1/2)보다 높은 합의 문턱을 둔다.",
            ),
            Article(
                number=3,
                text="Agent는 최대한 독립적인 TASK로 진행하며 최소한의 PROMPT를 유지한다. "
                "(독립적 = 추가 정보 없이 주어진 정보만으로 실행한 결과가 추가 정보가 있을 때와 "
                "동일하거나, 다른 TASK와 겹치는 작업 없이 자신의 작업이 온전히 반영되는 상태.)",
                reason="광장의 핵심 인사이트 — 최소 지식·최소 컨텍스트의 독립 TASK 다수가 "
                "코드 규제 아래 창발적으로 대형 시스템을 굴린다. context_filter·link_inference가 집행.",
            ),
            Article(
                number=4,
                text="핵심 Agent는 하위 Agent에게 핵심적인 업무를 지시하고, 긴 Prompt를 유지할 수 "
                "있으며, 주어진 목적을 위하여 하위 Agent를 Orchestration한다.",
                reason="독립 TASK(3조)를 조립해 목적을 달성할 조정자가 필요하다. "
                "조정 부담과 긴 컨텍스트는 핵심 Agent에 집중시켜 하위 Agent는 가볍게 유지한다.",
            ),
            Article(
                number=5,
                text="헌법은 누구나 제의할 수 있으며, 제의는 상위 Agent의 허락 하에 위로 결재가 "
                "올라가고, 최종적으로 핵심 Agent 절반의 동의 아래에 추가될 수 있다.",
                reason="개정 발의를 개방하되(누구나), 결재 상향과 핵심 Agent 정족수로 품질·책임을 건다.",
            ),
            Article(
                number=6,
                text="모든 규칙은 해당 규칙이 만들어진 이유와 함께 기록되어야 한다.",
                reason="이유 없는 규칙은 나중에 검증·폐기가 불가능하다. 실패 기반 규칙 누적(casebook) 방침과 동일 정신.",
            ),
            Article(
                number=7,
                text="git commit은 광장 자체의 분류 방식에 따라 commit 내용을 분류해야 하며, "
                "이 분류는 rule-based로 commit 메시지와 내용 양쪽에 규제로 적용된다. "
                "목표는 나중에 그 기록을 보았을 때 (a) 어떤 내용이었는지 즉시 알 수 있고, "
                "(b) 관련된 내용만 한꺼번에 모두 모아 볼 수 있게 하는 것이다.",
                reason="commit 기록은 시스템의 유일한 시간축 기록이다. 메시지가 자유형식이면 "
                "나중에 무엇이 왜 바뀌었는지 복원할 수 없고, 관련 변경을 한 번에 모아 볼 수 "
                "없어 독립 TASK(3조)의 결과가 시간축에서 흩어진다. 프롬프트 권고가 아니라 "
                "rule-based 규제로 두어야 Agent가 우회할 수 없다(코드 규제 원칙). "
                "6조와 같은 정신 — 기록은 나중에 검증·회고 가능해야 한다.",
            ),
            Article(
                number=8,
                text="헌법 아래의 법은 시행령과 규칙 두 단계로 나뉜다. (1) 모든 법은 시행령으로 시작한다. 시행령은 반드시 지켜야 하는 관문이 아니라 '이런 방향으로 가면 좋겠다'는 권고이며, 어겨도 commit은 막히지 않고 경고와 준수 기록만 남는다. (2) 규칙은 반드시 지켜야 한다. 광장의 법은 기본적으로 광장 런타임을 통해 일하는 Local LLM Agent를 위한 것이며, 이들의 commit은 rule-based 관문이 헌법과 규칙의 준수 여부를 항상 검사한다. Claude Code·Codex처럼 git을 직접 쓰는 Agentic 코딩 도구에게는 규칙을 rule-based로 강제하지 않는다. 다만 누가 만든 commit이든 7조의 분류와 법 변동 여부 표시는 반드시 갖춰야 하며, 갖추지 않은 commit은 받지 않는다. (3) 시행령은 시행(또는 직전 심사) 뒤 commit 5번마다 심사를 받아 폐기·규칙 승격·유지 중 하나로 결정된다. 심사가 결정되지 않으면 이후 5번의 commit 동안 경고하고, 그 뒤에는 결정될 때까지 Local LLM Agent의 commit을 받지 않는다. 규칙으로 승격하려면 rule-based로 검사할 수 있어야 한다. (4) 규칙을 폐지하거나 개정하려면 Agent의 협의를 거쳐, 그 규칙을 폐지(개정)한다는 조건을 단 시행령을 시행한다. 이 시행령도 commit 5번 뒤 심사에서 승격되면 대상 규칙이 폐지(개정)된다.",
                reason="처음부터 강제 규칙으로 만들면 검증되지 않은 규칙이 작업을 막고, 권고로만 두면 아무것도 쌓이지 않는다. 시행령으로 먼저 시험해 실제 commit에서 지켜졌는지 근거를 모은 뒤 승격·폐기를 정하면 규칙이 경험으로 검증된다(실패 기반 규칙 누적과 같은 정신). 심사를 강제하지 않으면 시행령이 방치되어 쌓이므로 유예 뒤 차단한다. 규칙 폐지·개정도 같은 시험 기간과 협의를 거치게 해, 한 Agent의 판단만으로 규칙이 사라지는 것을 막는다. 규칙 강제를 Local LLM으로 한정하는 이유: 작은 Local LLM은 프롬프트로 받은 규칙을 잊거나 우회하기 쉬워 코드 강제가 필요하지만, Agentic 코딩 도구는 스스로 판단·검증하므로 rule-based 관문이 작업을 막기만 한다. 그래도 commit 기록의 분류와 법 변동 표시는 누가 commit하든 나중의 회고와 모아보기(7조)에 빠질 수 없어 모두에게 강제한다.",
            ),
            Article(
                number=9,
                text="헌법과 법(시행령·규칙)은 항상 최소한으로 관리하는 것을 지향한다.",
                reason="법이 늘수록 모든 Agent가 알아야 할 컨텍스트가 커져 3조(최소 PROMPT)와 충돌하고, 서로 어긋나는 규칙이 생길 여지도 커진다. 법이 적을수록 지키기 쉽고 검증하기 쉽다.",
            ),
            Article(
                number=10,
                text="광장은 지속되는 업무를 맡는 부서를 둘 수 있으며, 부서의 역할과 경계는 법(8조)으로 정한다. (1) 하나의 산출물은 한 부서만 고친다. (2) 결과를 만든 부서는 그 결과의 합격을 스스로 판정하지 않는다. (3) 부서의 법은 사용자의 승인을 대신하지 않는다.",
                reason="역할이 겹치면 같은 파일을 서로 덮어쓰고, 만든 쪽이 스스로 합격을 주면 오류가 남는다. 2026-12-01에는 승인된 PROD 변경 2건의 전제가 별도의 웹 대조에서야 틀린 것으로 드러났다. 부서마다 헌법을 고치지 않도록 원칙만 헌법에 두고 세부는 법에 맡긴다(9조).",
            ),
        ],
    )


__all__ = [
    "Article",
    "Constitution",
    "AmendmentProposal",
    "required_core_votes",
    "check_amendment_legal",
    "tally",
    "apply_amendment",
    "load_constitution",
    "save_constitution",
    "load_amendments",
    "save_amendments",
    "seed_constitution",
]
