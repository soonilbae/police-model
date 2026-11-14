# SPDX-License-Identifier: Apache-2.0
"""플러그인이 읽은 파라미터를 기록하는 시험 도구(엔진 설계 §E4.4 `test_plugin_reads_params`, 판 3 §E9.9 ⑤) — 개발·시험 전용(사본에 싣지 않음).

판 3 꼴에서 플러그인은 `PluginCtx.params`(와 `ctx.shared.p`)로 **모든** 파라미터를 읽을 수 있다. 그런데 열쇠(`unit_key`·`checker_version`)는 파라미터 칸의 열쇠 쪽 표지와 플러그인이 선언한
`reads_params` 만 보고 만들어지므로, 선언하지 않은 칸을 읽으면 그 칸을 바꿔도 열쇠가 안 바뀌어 **낡은 캐시를 새 것으로 착각**한다. 이 도구는 `Resolved` 의 모든 플러그인 함수를
「호출되는 동안 `ctx.params`(·`ctx.shared.p`)를 기록하는 가짜 객체로 바꿔 주는 래퍼」로 감싼 사본을 만들고, 기록에서 위반을 가려낸다.

두 면제(검토한 사실): **`feedback`** 플러그인은 재시도 요청 글(피드백)을 지으며 그 글의 sha256 이 시도 열쇠(`ukey(attempt, sha(fb))`)에 들어 있어 어느 칸을 읽어도 열쇠가 그 칸을 따라간다 ·
**`units`** 플러그인이 「실행 쪽」 칸(`limit`·`min_chars`…)을 읽는 것은 어느 단위가 있는지만 바꾸고 단위 하나의 요청 바이트는 안 바꾼다(여기에 `reads_params` 를 적으면 오히려 모든 열쇠가 흔들린다).

위반 = 플러그인 P 가 칸 X 를 읽었는데 ① X 가 P 의 `reads_params` 에 없고 ② X 의 열쇠 쪽 표지가 P 가 들어 있는 쪽(요청 쪽 플러그인 = request · 검사 쪽 = check)과 다르며(검사 쪽 플러그인이 request 칸을 읽는 것은 허용 —
그 칸은 이미 요청 열쇠에 들어 있다) ③ 칸 이름이 아니라 `model_dump` 처럼 전부를 읽는 길이 아니다.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from typing import Any

PluginInfo = Any
Resolved = Any

# 이 모듈은 **엔진 안 import 가 없다**(상대 import 없음) — 도구 시험이 파일 경로로 불러 쓸 수 있게(도구는 엔진 정본을 import 하지 않고 사본만 씀). 엔진 클래스(`PluginCtx`·`COMMON_KEY_SIDE`·`KEY_SIDE`)는
# 부르는 쪽이 자기 쪽(정본 또는 사본)의 것을 넘긴다.


class ParamsSpy:
    """진짜 파라미터를 감싸 읽힌 칸을 기록한다(플러그인이 호출되는 동안만)."""

    def __init__(
        self, params: Any, log: list[tuple[str, str, str]], stack: list[PluginInfo]
    ) -> None:
        object.__setattr__(self, "_params", params)
        object.__setattr__(self, "_log", log)
        object.__setattr__(self, "_stack", stack)

    def __getattr__(self, name: str) -> Any:
        if self._stack:
            top = self._stack[-1]
            self._log.append((top.kind, top.name, name))
        return getattr(self._params, name)


def spy_resolved(
    resolved: Resolved, log: list[tuple[str, str, str]], plugin_ctx_cls: type
) -> Resolved:
    """`resolved` 의 사본 — 모든 플러그인이 호출되는 동안 `ctx.params`·`ctx.shared.p` 가 `ParamsSpy` 로 보인다(진짜 값은 그 호출의 ctx 에서 가져옴). 읽힌 `(종류, 이름, 칸)` 이 `log` 에 쌓인다."""
    PluginCtx = plugin_ctx_cls  # noqa: N806 — 부르는 쪽 엔진(정본 또는 사본)의 클래스
    stack: list[PluginInfo] = []

    def wrap(info: PluginInfo) -> Callable[..., Any]:
        def call(ctx: Any, *a: Any, **k: Any) -> Any:
            if not isinstance(ctx, PluginCtx):
                return info.fn(ctx, *a, **k)
            spy = ParamsSpy(ctx.params, log, stack)
            if ctx.rt is not None:
                shared = ctx.rt.shared
                if shared is not None and dataclasses.is_dataclass(shared) and hasattr(shared, "p"):
                    shared = dataclasses.replace(shared, p=spy)
                ctx2 = dataclasses.replace(
                    ctx, rt=dataclasses.replace(ctx.rt, params=spy, shared=shared)
                )
            else:
                ctx2 = dataclasses.replace(ctx, build_params=spy)
            stack.append(info)
            try:
                return info.fn(ctx2, *a, **k)
            finally:
                stack.pop()

        return call

    new = {
        kind: tuple(dataclasses.replace(i, fn=wrap(i)) for i in infos)
        for kind, infos in resolved.plugins.items()
    }
    return dataclasses.replace(resolved, plugins=new)


def violations(
    log: list[tuple[str, str, str]],
    resolved: Resolved,
    key_side: Mapping[str, str],
    common_side: Mapping[str, str],
    kind_side: Mapping[str, str],
    *,
    ignore: frozenset[str] = frozenset(),
) -> list[str]:
    """기록에서 위반(위 설명)을 가려 사람이 읽을 문장 목록으로. `key_side` = 도구 `KEY_SIDE`, `common_side` = 엔진 `COMMON_KEY_SIDE`, `kind_side` = 엔진 `registry.KEY_SIDE`(플러그인 종류 → request|check). `ignore` = 칸이 아닌 읽기(예 `model_fields`)."""
    info_of = {(i.kind, i.name): i for ps in resolved.plugins.values() for i in ps}
    out: list[str] = []
    for kind, name, field in sorted(set(log)):
        if field in ignore:
            continue
        info = info_of[(kind, name)]
        if field in info.reads_params:
            continue
        own = kind_side[kind]
        side = key_side.get(field, common_side.get(field))
        if kind == "feedback" or (kind == "units" and side == "run"):
            continue  # 면제(아래 설명)
        if side == own or (own == "check" and side == "request"):
            continue
        out.append(
            f"플러그인 {kind}:{name} 이 파라미터 {field!r}(열쇠 쪽 {side}) 를 읽는데 reads_params 에 없음"
        )
    return out
