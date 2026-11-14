# SPDX-License-Identifier: Apache-2.0
"""`test_plugin_reads_params`(엔진 설계 §E4.4 · 판 3 §E9.9 ⑤) — 플러그인이 `PluginCtx.params` 로 읽는 파라미터가 선언한 `reads_params`(또는 같은 열쇠 쪽 표지) 안에 있는지.

열쇠 정확성의 기계 확인이다: 선언하지 않은 칸을 읽는 플러그인은 그 칸을 바꿔도 열쇠가 안 바뀌어 낡은 캐시를 새 것으로 착각한다. 합성 묶음(`packkit`)을 가짜 엔진으로 돌려 확인하고,
**음성 대조**로 일부러 선언 없이 읽는 플러그인이 잡히는지, 선언하면 안 잡히는지를 본다."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import packkit
import test_packflow as TP
from conftest import run
from pmodel_gen import keys
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R
from pmodel_gen.testing import params_spy as S

#: 합성 묶음 파라미터의 열쇠 쪽(도구 KEY_SIDE 에 해당)
SIDE = {"n_candidates": "request", "min_len": "check", "fact_checks": "check"}


def _run_with_spy(tmp_path, reg: R.Registry, pack_yaml=None):
    rt, _eng, _ledger = TP.mkrt(
        tmp_path,
        [packkit.structured(text="무엇입니까?"), packkit.structured(answer="답")],
        pack_yaml=pack_yaml,
    )
    log: list = []
    resolved = reg.resolve(rt.pack)
    spied = S.spy_resolved(resolved, log, PF.PluginCtx)
    rt2 = dataclasses.replace(rt, plugins=spied)
    out = run(PF.run_pack_unit(rt2, TP.UNIT))
    return out, log, resolved


def test_synthetic_plugins_read_only_what_they_declare(tmp_path):
    out, log, resolved = _run_with_spy(tmp_path, TP.REG)
    assert out.status == "generated"
    assert S.violations(log, resolved, SIDE, keys.COMMON_KEY_SIDE, R.KEY_SIDE) == []


def test_undeclared_read_is_caught_and_declaring_it_clears(tmp_path):
    """음성 대조 — 요청 쪽 `context` 플러그인이 검사 쪽 칸 `min_len` 을 선언 없이 읽으면 위반, `reads_params=["min_len"]` 로 선언하면 통과."""

    def build(declare: bool) -> R.Registry:
        reg = R.Registry()
        for (kind, name), info in TP.REG._items.items():
            if (kind, name) == ("context", "t.context"):
                continue
            reg._items[(kind, name)] = info

        def context(ctx, cell, text):
            _ = ctx.params.min_len  # 선언 없이 읽음(검사 쪽 칸을 요청 쪽 플러그인이)
            return {"title": str(ctx.unit.meta.get("title", ""))}

        reg.register(
            "context", "t.context", version=1, reads_params=["min_len"] if declare else []
        )(context)
        return reg

    _out, log, resolved = _run_with_spy(tmp_path / "a", build(False))
    bad = S.violations(log, resolved, SIDE, keys.COMMON_KEY_SIDE, R.KEY_SIDE)
    assert len(bad) == 1 and "context:t.context" in bad[0] and "min_len" in bad[0], bad
    _out, log, resolved = _run_with_spy(tmp_path / "b", build(True))
    assert S.violations(log, resolved, SIDE, keys.COMMON_KEY_SIDE, R.KEY_SIDE) == []


def test_build_ctx_exposes_only_params():
    """단위를 짓는 자리의 `PluginCtx.for_build` — 파라미터만 읽을 수 있다(엔진 설계 §E5.1 〔판 3〕: `units` 도 첫 인자는 `PluginCtx`)."""
    p = SimpleNamespace(strata=None)
    ctx = PF.PluginCtx.for_build(p)
    assert ctx.params is p and ctx.shared is None and ctx.rt is None and ctx.unit is None
