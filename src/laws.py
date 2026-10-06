"""Art.8 — 법의 단계: 시행령(decree) → 규칙(rule), 5-commit 심사.

  * 모든 법은 시행령으로 시작한다. 시행령은 권고 — 어겨도 commit 은 막히지 않고
    경고만 나오며, 심사 때 준수율이 근거로 제시된다.
  * 규칙은 강제 — commit 관문(hook·CI)이 위반 commit 을 받지 않는다.
  * 시행령은 시행(또는 직전 심사) 뒤 작업 commit 5번마다 심사: 폐기(abolish) /
    규칙 승격(promote) / 유지(keep). 심사가 안 되면 다음 5번은 경고(유예), 그 뒤엔
    광장 커밋 외 commit 차단.
  * 규칙 폐지·개정은 핵심 Agent 협의(⌈1/2⌉)로 kind=repeal/amend 시행령을 시행하고,
    5 commit 뒤 심사에서 승격되면 대상 규칙이 폐지·개정된다.
  * 규칙으로 승격하려면 rule-based 로 검사할 수 있어야 한다 (check 필수).

"작업 commit" = HEAD 이력 중 광장(gwangjang) 명의가 아닌 commit. 광장 상태 커밋은
호출마다 생기므로 세지 않는다.

이 모듈은 git 을 모른다 — 작업 commit 수와 commit 내용은 호출자가 넘긴다.
"""

from __future__ import annotations

import fnmatch
import json
import re
import uuid
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

REVIEW_EVERY = 5   # 시행령 심사 주기 (작업 commit 수)
REVIEW_GRACE = 5   # 심사 미결정 시 경고만 하는 유예 commit 수

LawStatus = Literal["proposed", "decree", "rule", "abolished", "executed"]
LawKind = Literal["normal", "repeal", "amend"]
Decision = Literal["abolish", "promote", "keep"]
CheckType = Literal[
    "message_regex",          # commit 메시지가 이 정규식과 맞아야 한다
    "message_forbid_regex",   # commit 메시지에 이 정규식이 나오면 안 된다
    "path_forbid",            # 이 glob 에 맞는 파일을 바꾸면 안 된다
    "max_files",              # 한 commit 이 바꾸는 파일 수 상한 (.gwangjang/ 제외)
    "require_trailer",        # 이 키의 trailer (`Key: 값`) 가 있어야 한다
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Check(BaseModel):
    """rule-based 로 검사 가능한 조건 하나. 임의 코드 실행 없이 선언형만 허용."""

    model_config = ConfigDict(extra="forbid")

    type: CheckType
    value: str | int

    @model_validator(mode="after")
    def _valid_value(self) -> "Check":
        if self.type == "max_files":
            if not isinstance(self.value, int) or self.value < 1:
                raise ValueError("max_files: value 는 1 이상의 정수")
        elif not isinstance(self.value, str) or not self.value.strip():
            raise ValueError(f"{self.type}: value 는 비어 있지 않은 문자열")
        elif self.type in ("message_regex", "message_forbid_regex"):
            re.compile(self.value)
        return self


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: str
    decision: Decision
    votes: list[str]
    reason: str
    compliance: dict | None = None


class Law(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    reason: str = Field(min_length=1)        # 6조
    kind: LawKind = "normal"
    target_law_id: str | None = None         # repeal/amend 대상 규칙
    replacement: dict | None = None          # amend: {"text": ..., "check": {...}}
    check: Check | None = None
    status: LawStatus = "decree"
    proposer: str
    created_at: str = Field(default_factory=_now)
    enactment_votes: list[str] = Field(default_factory=list)
    baseline: int = 0                        # 시행/직전 심사 시점의 작업 commit 수
    pending_votes: dict[str, Decision] = Field(default_factory=dict)
    pending_reasons: dict[str, str] = Field(default_factory=dict)
    reviews: list[Review] = Field(default_factory=list)

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("6조: 법에는 이유가 있어야 한다")
        return v


class LawError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def laws_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "laws.json"


def load_laws(data_dir: Path | str) -> list[Law]:
    p = laws_path(data_dir)
    if not p.exists() or not p.read_text(encoding="utf-8").strip():
        return []
    return [Law.model_validate(d) for d in json.loads(p.read_text(encoding="utf-8"))]


def save_laws(data_dir: Path | str, laws: list[Law]) -> None:
    laws_path(data_dir).write_text(
        json.dumps([x.model_dump(mode="json") for x in laws], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _get(laws: list[Law], law_id: str) -> Law:
    for x in laws:
        if x.id == law_id:
            return x
    raise LawError(f"법을 찾을 수 없음: {law_id!r}")


# ---------------------------------------------------------------------------
# Enactment
# ---------------------------------------------------------------------------


def majority(n_core: int) -> int:
    if n_core <= 0:
        raise LawError("핵심 Agent 가 없어 협의할 수 없다")
    return ceil(n_core / 2)


def propose(laws: list[Law], *, proposer: str, title: str, text: str, reason: str,
            check: dict | None = None, kind: LawKind = "normal",
            target_law_id: str | None = None, replacement: dict | None = None,
            work_commits: int = 0, law_id: str | None = None) -> Law:
    """법 발의. normal 은 즉시 시행령으로 시행, repeal/amend 는 협의 대기(proposed)."""
    if kind in ("repeal", "amend"):
        if not target_law_id:
            raise LawError(f"{kind}: target_law_id 가 필요하다")
        target = _get(laws, target_law_id)
        if target.status != "rule":
            raise LawError(f"{kind}: 대상 {target_law_id!r} 는 규칙이 아니다 ({target.status})")
        if any(x.kind in ("repeal", "amend") and x.target_law_id == target_law_id
               and x.status in ("proposed", "decree") for x in laws):
            raise LawError(f"{target_law_id!r} 에 대한 폐지/개정 시행령이 이미 진행 중이다")
    if kind == "amend":
        if not replacement or "check" not in replacement:
            raise LawError("amend: replacement 에 새 check 가 필요하다 (규칙은 rule-based)")
        Check.model_validate(replacement["check"])
    law = Law(
        id=law_id or f"law-{uuid.uuid4().hex[:6]}",
        title=title, text=text, reason=reason, kind=kind,
        target_law_id=target_law_id, replacement=replacement,
        check=Check.model_validate(check) if check else None,
        status="decree" if kind == "normal" else "proposed",
        proposer=proposer, baseline=work_commits,
    )
    if any(x.id == law.id for x in laws):
        raise LawError(f"중복 id: {law.id!r}")
    laws.append(law)
    return law


def endorse(laws: list[Law], law_id: str, agent_id: str, core_agents: list[str],
            work_commits: int) -> Law:
    """repeal/amend 시행령의 협의(핵심 Agent 동의). 과반이면 시행."""
    law = _get(laws, law_id)
    if law.status != "proposed":
        raise LawError(f"{law_id!r} 는 협의 대기 상태가 아니다 ({law.status})")
    if agent_id not in core_agents:
        raise LawError(f"{agent_id!r} 는 핵심 Agent 가 아니다 — 협의에 참여할 수 없다")
    if agent_id not in law.enactment_votes:
        law.enactment_votes.append(agent_id)
    have = len(set(law.enactment_votes) & set(core_agents))
    if have >= majority(len(core_agents)):
        law.status = "decree"
        law.baseline = work_commits
    return law


# ---------------------------------------------------------------------------
# Review cadence
# ---------------------------------------------------------------------------


def review_state(law: Law, work_commits: int) -> tuple[str, int]:
    """Returns (state, elapsed). state ∈ {"n/a", "running", "due", "overdue"}."""
    if law.status != "decree":
        return "n/a", 0
    elapsed = work_commits - law.baseline
    if elapsed >= REVIEW_EVERY + REVIEW_GRACE:
        return "overdue", elapsed
    if elapsed >= REVIEW_EVERY:
        return "due", elapsed
    return "running", elapsed


def review(laws: list[Law], law_id: str, *, agent_id: str, decision: Decision,
           reason: str, core_agents: list[str], work_commits: int,
           compliance: dict | None = None) -> tuple[Law, bool]:
    """핵심 Agent 의 심사 표. 과반이 같은 결정이면 적용. Returns (law, applied)."""
    law = _get(laws, law_id)
    if agent_id not in core_agents:
        raise LawError(f"{agent_id!r} 는 핵심 Agent 가 아니다 — 심사할 수 없다")
    if not reason.strip():
        raise LawError("6조: 심사 결정에는 이유가 있어야 한다")
    state, elapsed = review_state(law, work_commits)
    if state not in ("due", "overdue"):
        raise LawError(
            f"{law_id!r} 는 아직 심사 시점이 아니다 (작업 commit {elapsed}/{REVIEW_EVERY})"
        )
    if decision == "promote":
        if law.kind == "normal" and law.check is None:
            raise LawError("규칙 승격은 rule-based 검사(check)가 있어야 한다 — keep 또는 abolish")
        if law.kind in ("repeal", "amend"):
            target = _get(laws, law.target_law_id or "")
            if target.status != "rule":
                raise LawError(f"대상 {target.id!r} 가 더 이상 규칙이 아니다 ({target.status})")

    law.pending_votes[agent_id] = decision
    law.pending_reasons[agent_id] = reason
    core = set(core_agents)
    votes = [a for a, d in law.pending_votes.items() if a in core and d == decision]
    if len(votes) < majority(len(core)):
        return law, False

    law.reviews.append(Review(at=_now(), decision=decision, votes=votes,
                              reason=" / ".join(law.pending_reasons[a] for a in votes),
                              compliance=compliance))
    law.pending_votes, law.pending_reasons = {}, {}
    if decision == "keep":
        law.baseline = work_commits
    elif decision == "abolish":
        law.status = "abolished"
    elif law.kind == "normal":
        law.status = "rule"
    else:
        target = _get(laws, law.target_law_id or "")
        if law.kind == "repeal":
            target.status = "abolished"
        else:
            rep = law.replacement or {}
            target.text = rep.get("text", target.text)
            target.check = Check.model_validate(rep["check"])
        law.status = "executed"
    return law, True


# ---------------------------------------------------------------------------
# Commit-time evaluation
# ---------------------------------------------------------------------------


def check_violation(check: Check, message: str, paths: list[str]) -> str | None:
    """조건을 어기면 이유 문자열, 지키면 None."""
    work_paths = [p for p in paths if not p.startswith(".gwangjang/")]
    v = check.value
    if check.type == "message_regex":
        if not re.search(str(v), message, re.MULTILINE):
            return f"메시지가 /{v}/ 와 맞지 않음"
    elif check.type == "message_forbid_regex":
        if re.search(str(v), message, re.MULTILINE):
            return f"메시지에 금지 패턴 /{v}/"
    elif check.type == "path_forbid":
        hit = [p for p in work_paths if fnmatch.fnmatch(p, str(v))]
        if hit:
            return f"금지 경로 {v} 변경: {', '.join(hit[:3])}"
    elif check.type == "max_files":
        if len(work_paths) > int(v):
            return f"파일 {len(work_paths)}개 변경 (상한 {v}개)"
    elif check.type == "require_trailer":
        if not re.search(rf"^{re.escape(str(v))}:\s*\S", message, re.MULTILINE):
            return f"trailer `{v}:` 없음"
    return None


def evaluate_commit(laws: list[Law], message: str, paths: list[str],
                    work_commits: int) -> tuple[list[str], list[str]]:
    """commit 하나에 대한 (errors, warnings). errors 가 있으면 관문이 막는다."""
    errors: list[str] = []
    warnings: list[str] = []
    for law in laws:
        if law.status == "rule" and law.check is not None:
            why = check_violation(law.check, message, paths)
            if why:
                errors.append(f"규칙 {law.id} ({law.title}) 위반 — {why}")
        elif law.status == "decree":
            if law.check is not None:
                why = check_violation(law.check, message, paths)
                if why:
                    warnings.append(f"시행령 {law.id} ({law.title}) 권고와 다름 — {why}")
            state, elapsed = review_state(law, work_commits)
            if state == "due":
                left = REVIEW_EVERY + REVIEW_GRACE - elapsed
                warnings.append(
                    f"시행령 {law.id} ({law.title}) 심사 대기 — 결정(폐기/승격/유지) 전까지 "
                    f"{left}번 더 commit 하면 차단됩니다. `gwangjang laws` 참고"
                )
            elif state == "overdue":
                errors.append(
                    f"시행령 {law.id} ({law.title}) 심사가 유예 {REVIEW_GRACE}회를 넘겨 "
                    "미결정 — 핵심 Agent 가 review_law 로 결정해야 commit 할 수 있습니다"
                )
    return errors, warnings


def compliance(law: Law, commits: list[tuple[str, list[str]]]) -> dict | None:
    """심사 근거: 최근 작업 commit 들(message, paths)에 대한 준수율."""
    if law.check is None:
        return None
    total = len(commits)
    ok = sum(1 for msg, paths in commits if check_violation(law.check, msg, paths) is None)
    return {"commits": total, "complied": ok}


__all__ = [
    "Check", "Law", "LawError", "REVIEW_EVERY", "REVIEW_GRACE",
    "check_violation", "compliance", "endorse", "evaluate_commit", "load_laws",
    "majority", "propose", "review", "review_state", "save_laws",
]
