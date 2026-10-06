"""Art.7 — rule-based commit classification (message + content).

헌법 7조: git commit 은 광장 자체의 분류 방식에 따라 rule-based 로 분류되고, 그
규제는 commit 메시지와 내용 양쪽에 적용된다. 목표는 (a) 기록만 보고 무슨 변경인지
즉시 알 수 있고, (b) 관련 변경만 한꺼번에 모아 볼 수 있게 하는 것.

Header grammar (one line):

    <category>(<scope>): <summary>
    scope := <project_id> | <project_id>/<task_id> | repo | gwangjang

Rules (each violation is one error string; empty list == accepted):
  R1 header matches the grammar
  R2 category is one of config.commit_policy.categories
  R3 scope project is registered (or the reserved `repo` / `gwangjang`)
  R4 scope task, if given, is registered under that project
  R5 category/scope `gwangjang` is reserved for 광장's own state commits
  R6 (content) a project-scoped commit only touches files under that
     project's `path` — mixed changes must be split or use scope `repo`
  R7 header length ≤ config.commit_policy.max_header_len
  R8 law-change declaration (헌법 8조): every commit carries
     `Gwangjang-Law: none` or the ids of the laws / amendments it relates to.
     A commit that actually changes law files must not declare `none`, and
     declared ids must exist.

These classification rules bind every commit, whoever makes it. 규칙(laws.py)
are different — they are enforced only on the 광장 runtime path (Local LLMs).

This module is pure (no git / filesystem calls) so the hooks and tests share it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

RESERVED_SCOPE_REPO = "repo"
RESERVED_GWANGJANG = "gwangjang"

DEFAULT_CATEGORIES: dict[str, str] = {
    "feat": "새 기능",
    "fix": "버그 수정",
    "refactor": "동작 변화 없는 구조 변경",
    "docs": "문서",
    "test": "테스트",
    "data": "데이터 산출물 생성·갱신",
    "chore": "빌드·설정·의존성",
    RESERVED_GWANGJANG: "광장 상태 변경 (광장 전용)",
}

DEFAULT_MAX_HEADER_LEN = 100

# git 이 자동 생성하는 메시지는 분류 대상이 아니다.
_EXEMPT_PREFIXES = ("Merge ", "Revert \"", "fixup! ", "squash! ", "amend! ")

LAW_TRAILER = "Gwangjang-Law"
LAW_NONE = "none"
LAW_FILES = (".gwangjang/data/laws.json", ".gwangjang/data/constitution.json",
             ".gwangjang/data/amendments.json")
_LAW_TRAILER_RE = re.compile(rf"^{LAW_TRAILER}:[ \t]*(?P<v>.*)$", re.MULTILINE)

_HEADER_RE = re.compile(
    r"^(?P<category>[a-z][a-z0-9-]*)\((?P<scope>[^()\s]+)\)(?P<breaking>!)?: (?P<summary>\S.*)$"
)


@dataclass(frozen=True)
class CommitHeader:
    category: str
    project: str
    task: str | None
    summary: str
    breaking: bool = False

    @property
    def scope(self) -> str:
        return f"{self.project}/{self.task}" if self.task else self.project


def default_policy() -> dict:
    return {
        "categories": dict(DEFAULT_CATEGORIES),
        "max_header_len": DEFAULT_MAX_HEADER_LEN,
    }


def first_line(message: str) -> str:
    """First non-comment, non-blank line (git strips `#` lines by default)."""
    for line in message.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    return ""


def is_exempt(message: str) -> bool:
    return first_line(message).startswith(_EXEMPT_PREFIXES)


def parse_header(line: str) -> CommitHeader | None:
    m = _HEADER_RE.match(line.strip())
    if not m:
        return None
    scope = m.group("scope")
    project, _, task = scope.partition("/")
    if not project or (scope.count("/") > 1) or (_ and not task):
        return None
    return CommitHeader(
        category=m.group("category"),
        project=project,
        task=task or None,
        summary=m.group("summary"),
        breaking=bool(m.group("breaking")),
    )


def declared_laws(message: str) -> list[str] | None:
    """`Gwangjang-Law:` 값. 없으면 None, `none` 이면 [], 아니면 id 목록."""
    body = "\n".join(ln for ln in message.splitlines() if not ln.lstrip().startswith("#"))
    m = _LAW_TRAILER_RE.findall(body)
    if not m:
        return None
    ids = [x.strip() for x in ",".join(m).split(",") if x.strip()]
    return [] if [i.lower() for i in ids] == [LAW_NONE] else ids


def check_law_declaration(message: str, *, known_ids: set[str],
                          staged_paths: Iterable[str]) -> list[str]:
    """R8 — 법 변동 여부 표시가 있고, 실제 변경과 맞는가."""
    ids = declared_laws(message)
    touches_law = any(p in LAW_FILES for p in staged_paths)
    if ids is None:
        return [
            f"R8 법 변동 표시 없음 — 마지막 줄에 `{LAW_TRAILER}: none` (법과 무관) 또는 "
            f"`{LAW_TRAILER}: <law-id 또는 amend-id>` 를 적으세요."
        ]
    errors: list[str] = []
    if touches_law and not ids:
        errors.append(f"R8 법 파일이 바뀌었는데 `{LAW_TRAILER}: none` 으로 표시됨.")
    unknown = [i for i in ids if i not in known_ids]
    if unknown:
        errors.append(f"R8 존재하지 않는 법/개정 id: {', '.join(unknown)}.")
    return errors


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/")
    if prefix in ("", "."):
        return True
    return path == prefix or path.startswith(prefix + "/")


def check_commit(
    message: str,
    *,
    policy: dict,
    projects: dict[str, str | None],
    tasks: dict[str, str],
    staged_paths: Iterable[str] = (),
    internal: bool = False,
) -> list[str]:
    """Validate one commit against Art.7.

    projects: {project_id: path-or-None}
    tasks:    {task_id: project_id}
    internal: True only when 광장 itself is committing (verified nonce).
    """
    if is_exempt(message):
        return []

    header_line = first_line(message)
    categories = policy.get("categories") or DEFAULT_CATEGORIES
    max_len = int(policy.get("max_header_len") or DEFAULT_MAX_HEADER_LEN)
    cat_list = ", ".join(sorted(categories))

    h = parse_header(header_line)
    if h is None:
        return [
            "R1 형식 위반 — 첫 줄은 `<category>(<project>[/<task>]): <요약>` 이어야 합니다. "
            f"받은 값: {header_line!r}. 범주: {cat_list}. "
            "프로젝트에 속하지 않는 변경은 scope `repo`."
        ]

    errors: list[str] = []
    if len(header_line) > max_len:
        errors.append(f"R7 첫 줄이 너무 깁니다 ({len(header_line)}자 > {max_len}자).")

    if h.category not in categories:
        errors.append(f"R2 알 수 없는 범주 {h.category!r}. 허용: {cat_list}.")

    uses_reserved = RESERVED_GWANGJANG in (h.category, h.project)
    if uses_reserved and not internal:
        errors.append(
            "R5 `gwangjang` 범주/scope 는 광장 상태 커밋 전용입니다. "
            "광장 데이터 변경은 `gwangjang call` 로 요청하세요."
        )

    if h.project not in (RESERVED_SCOPE_REPO, RESERVED_GWANGJANG) and h.project not in projects:
        known = ", ".join(sorted(projects)) or "(등록된 프로젝트 없음)"
        errors.append(
            f"R3 등록되지 않은 프로젝트 {h.project!r}. 등록: {known}. "
            "프로젝트 등록은 광장 변경요청(create_project)으로, 공통 변경은 scope `repo`."
        )

    if h.task is not None:
        owner = tasks.get(h.task)
        if owner is None:
            errors.append(f"R4 등록되지 않은 태스크 {h.task!r}.")
        elif owner != h.project:
            errors.append(
                f"R4 태스크 {h.task!r} 는 프로젝트 {owner!r} 소속입니다 "
                f"(scope 의 {h.project!r} 와 불일치)."
            )

    # R6 — content side: project-scoped commits stay inside the project path.
    proj_path = projects.get(h.project)
    if proj_path:
        outside = [
            p for p in staged_paths
            if not p.startswith(".gwangjang/") and not _under(p, proj_path)
        ]
        if outside:
            shown = ", ".join(outside[:5]) + (" …" if len(outside) > 5 else "")
            errors.append(
                f"R6 내용 위반 — scope {h.project!r} (경로 {proj_path}/) 밖의 파일이 "
                f"포함됐습니다: {shown}. 커밋을 나누거나 scope `repo` 를 쓰세요."
            )
    return errors


__all__ = [
    "CommitHeader",
    "DEFAULT_CATEGORIES",
    "RESERVED_GWANGJANG",
    "RESERVED_SCOPE_REPO",
    "check_commit",
    "default_policy",
    "LAW_TRAILER",
    "check_law_declaration",
    "declared_laws",
    "first_line",
    "is_exempt",
    "parse_header",
]
