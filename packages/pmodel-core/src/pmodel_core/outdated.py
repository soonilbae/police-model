# SPDX-License-Identifier: Apache-2.0
"""outdated 게이트 — 없어지거나 바뀐 키·값을 **스키마 검사보다 먼저** 이주 안내와 함께 거부(D2-0042, spine.md §5.2). 모르는 키
거부는 「오타」로만 보이고, 옛 값을 건너뛰면 원천이 소리 없이 빠진다. 규칙 = 레시피 `outdated.toml`(D2-0143) + 분야 중립 `RULES`."""
from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from .errors import ConfigError, Problem, ProblemsMixin

KINDS = ("removed", "renamed", "value_renamed")
CODE = "outdated_key"
RULES_FILE = "outdated.toml"


@dataclass(frozen=True)
class Rule:
    scope: str            # config | recipe | sources | gates | tool:<도구>
    path: str             # 점 경로(`*` = 한 층의 아무 키)
    kind: str
    new: str | None       # renamed = 새 경로, value_renamed = 새 값, removed = None
    old: Any              # value_renamed 만 — 옛 값
    since: str            # 근거 결정
    how: str              # 이주 안내 한 줄


#: spine 이 직접 갖는 규칙 — 분야 중립 키만(지금 없음). 레시피 규칙은 load_rules.
RULES: tuple[Rule, ...] = ()


class OutdatedKeyError(ProblemsMixin, ConfigError):
    """끝 코드 2 `outdated_key` — 스키마 검사보다 먼저."""


def load_rules(recipe_dir: Path) -> tuple[Rule, ...]:
    """레시피의 outdated.toml(없으면 빈 표) + spine RULES. 모양이 틀리면(모르는 키·kind·짝) 그 파일을 고치라고 멈춘다."""
    p = Path(recipe_dir) / RULES_FILE
    if not p.is_file():
        return RULES
    bad = lambda m: OutdatedKeyError(Problem("recipe_invalid", m, str(p), "같은 명령"))  # noqa: E731
    try:
        doc = tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise bad(f"읽지 못함 — {e}") from e
    names = [f.name for f in fields(Rule)]
    if set(doc) - {"schema_version", "rules"} or doc.get("schema_version") != 1 or not isinstance(doc.get("rules", []), list):
        raise bad("최상위는 schema_version = 1 과 [[rules]] 뿐")
    out = []
    for i, r in enumerate(doc.get("rules", [])):
        r = {**dict.fromkeys(("new", "old")), **(r if isinstance(r, dict) else {})}
        if set(r) != set(names) or r["kind"] not in KINDS or (r["kind"] == "value_renamed") != (r["old"] is not None) \
                or (r["kind"] == "removed") != (r["new"] is None) or not all(isinstance(r[k], str) and r[k] for k in ("scope", "path", "since", "how")):
            raise bad(f"rules[{i}]: 키 {', '.join(names)}, kind ∈ {{{', '.join(KINDS)}}}, old 는 value_renamed 만, new 는 removed 밖 (값 {r!r})")
        out.append(Rule(**r))
    return (*RULES, *out)


def _walk(doc: Any, parts: list[str], at: list[str]):
    if not parts:
        yield ".".join(at), doc
        return
    if not isinstance(doc, Mapping):
        return
    head, rest = parts[0], parts[1:]
    for k in (sorted(doc, key=str) if head == "*" else [head] if head in doc else []):
        yield from _walk(doc[k], rest, [*at, str(k)])


def check(doc: Mapping, *, scope: str, where: str, rules: tuple[Rule, ...]) -> list[Problem]:
    """`doc`(파일 하나를 읽은 값)에서 그 범위 규칙에 걸리는 키·값. 빈 목록 = 지금 판."""
    out: list[Problem] = []
    for r in rules:
        if r.scope != scope:
            continue
        for dotted, val in _walk(doc, r.path.split("."), []):
            if r.kind == "value_renamed":
                if val == r.old:
                    out.append(Problem(CODE, f"{dotted} 의 값 {r.old!r} 은 없어진 값 → {r.new!r} ({r.since})", where, r.how))
            elif r.kind == "renamed":
                out.append(Problem(CODE, f"{dotted} 는 이름이 바뀐 키 → {r.new} ({r.since})", where, r.how))
            else:
                out.append(Problem(CODE, f"{dotted} 는 없어진 키 ({r.since})", where, r.how))
    return out


def assert_current(doc: Mapping, *, scope: str, where: str, rules: tuple[Rule, ...]) -> None:
    if probs := check(doc, scope=scope, where=where, rules=rules):
        raise OutdatedKeyError(probs)
