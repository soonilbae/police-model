# SPDX-License-Identifier: Apache-2.0
"""권리 행위 검사(spine.md §5.8) — 규칙 판 7 의 행위 10개·값 격자를 `manifest` 에서 그대로 가져다 쓴다(새 목록 없음).

새로 더하는 것은 셋뿐: 빠진 행위를 deny 로 채우는 읽기·권리 상승 금지(D2-0039 — 산출물의 권리는 권리를 나르는 parent 들의
최솟값을 넘지 못함)·목적 검사(배포 목적이면 시험용 권리만 있는 입력을 막음 — 도구는 공용 설정을 읽지 않으므로 spine 몫).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from .errors import Problem
from .manifest import RIGHT_ACTIONS, RIGHT_LEVELS
from .spec import kn

DEPLOY = "deploy"


def _rank(level: str) -> int:
    return RIGHT_LEVELS.index(level)


def effective(r: Mapping[str, str] | None) -> dict[str, str]:
    """행위 10개 전부의 값 — 적히지 않은 행위 = deny. 모르는 행위·값은 거부(조용히 deny 로 바꾸지 않음)."""
    r = dict(r or {})
    bad = [f"{a}={v!r}" for a, v in r.items() if a not in RIGHT_ACTIONS or v not in RIGHT_LEVELS]
    if bad:
        raise ValueError(f"권리 모양이 틀림: {', '.join(bad)} (행위 {', '.join(RIGHT_ACTIONS)}; 값 {'/'.join(RIGHT_LEVELS)})")
    return {a: r.get(a, RIGHT_LEVELS[0]) for a in RIGHT_ACTIONS}


def meet(parents: Iterable[Mapping[str, str] | None]) -> dict[str, str]:
    """격자 최솟값. parent 가 없으면 격자의 꼭대기(상한 없음)."""
    out = dict.fromkeys(RIGHT_ACTIONS, RIGHT_LEVELS[-1])
    for p in parents:
        e = effective(p)
        out = {a: min(out[a], e[a], key=_rank) for a in RIGHT_ACTIONS}
    return out


def ceiling_problems(child: Mapping[str, str] | None, carrying_parents: list[Mapping[str, str] | None]) -> list[str]:
    """산출물 권리가 권리를 나르는 parent(`carries_rights = true`)들의 최솟값을 넘는 행위. 제어 parent 는 넣지 않는다(호출자 몫)."""
    if not carrying_parents:
        return []
    c, top = effective(child), meet(carrying_parents)
    return [f"rights.{a} = {c[a]} 가 상류 상한 {top[a]} 보다 높음 — 도구가 권리를 올림(도구 결함)"
            for a in RIGHT_ACTIONS if _rank(c[a]) > _rank(top[a])]


def purpose_problems(r: Mapping[str, str] | None, *, action: str | None, purpose: str, where: str, fix: str | None = None) -> list[Problem]:
    """목적 검사. action None = 원천 run(source_entry 가 옮긴 rights — 적힌 값만 봄), 아니면 `[[consumes]].action` 하나.

    배포 목적이면 시험용(poc_only) 권리를 막고, deny 는 목적과 무관하게 막는다(행위를 선언한 입력만).
    """
    nxt, fix = "같은 명령", fix or "config.local.yaml 의 project.purpose · sources.toml 의 그 원천"
    if action is None:
        poc = sorted(a for a, v in (r or {}).items() if v == RIGHT_LEVELS[1])
        if purpose == DEPLOY and poc:      # 「한국어(키)」 꼴(spine.md §5.11.6 ③)
            return [Problem("rights_purpose_blocked", f"{where}: 배포 목적(deploy)인데 {'·'.join(kn('rights_action', a) for a in poc)} 권리가 "
                            f"{kn('rights_level', RIGHT_LEVELS[1])}", fix, nxt)]
        return []
    if action not in RIGHT_ACTIONS:
        raise ValueError(f"모르는 행위 {action!r} (행위: {', '.join(RIGHT_ACTIONS)})")
    level = effective(r)[action]
    if level == RIGHT_LEVELS[0]:
        return [Problem("rights_purpose_blocked", f"{where}: 입력의 {kn('rights_action', action)} 권리가 {kn('rights_level', level)} — 이 쓰임에 쓸 수 없음",
                        fix, nxt)]
    if purpose == DEPLOY and level == RIGHT_LEVELS[1]:
        return [Problem("rights_purpose_blocked", f"{where}: 배포 목적(deploy)인데 입력의 {kn('rights_action', action)} 권리가 {kn('rights_level', level)}",
                        fix, nxt)]
    return []
