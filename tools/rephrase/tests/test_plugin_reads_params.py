# SPDX-License-Identifier: Apache-2.0
"""`test_plugin_reads_params`(엔진 설계 §E4.4 · 판 3 §E9.9 ⑤) — 다르게쓰기 플러그인이 `PluginCtx.params`·`ctx.shared.p` 로 읽는 파라미터가 선언한 `reads_params`(또는 같은 열쇠 쪽 표지) 안에 있는지.

열쇠 정확성의 기계 확인이다: 선언하지 않은 칸을 읽는 플러그인은 그 칸을 바꿔도 열쇠가 안 바뀌어 낡은 캐시를 새 것으로 착각한다(`test_pack_plugins_keys` 는 칸을 바꿔 열쇠가 바뀌는지만 본다).
가짜 엔진으로 한 번 끝까지 돌리면서 모든 플러그인 호출을 감싸 읽힌 칸을 기록한다. 기록 도구(`pmodel_gen/testing/params_spy.py`)는 파일 경로로 불러 쓴다(도구는 엔진 정본을 import 하지 않음)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import rephrase_testlib as T
from pmodel_rephrase import cli
from pmodel_rephrase import params as P
from pmodel_rephrase._vendor.pmodel_gen import keys as KEYS
from pmodel_rephrase._vendor.pmodel_gen import packflow as PF
from pmodel_rephrase._vendor.pmodel_gen import registry as ER
from pmodel_rephrase.pluginreg import REGISTRY

SPY_PATH = (
    Path(__file__).resolve().parents[3] / "packages/pmodel-gen/src/pmodel_gen/testing/params_spy.py"
)


def _spy_module():
    if not SPY_PATH.is_file():
        pytest.skip("엔진 정본(packages/pmodel-gen)이 없는 기계 — 기록 도구를 못 불러옴")
    spec = importlib.util.spec_from_file_location("params_spy", SPY_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rephrase_plugins_read_only_declared_params(tmp_path, monkeypatch):
    spy = _spy_module()
    log: list = []
    seen: list = []
    orig = REGISTRY.resolve

    def resolve(pack):
        r = orig(pack)
        seen.append(r)
        return spy.spy_resolved(r, log, PF.PluginCtx)

    monkeypatch.setattr(REGISTRY, "resolve", resolve)
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 3)
    # 파라미터를 읽는 플러그인이 모두 도는 설정 — 검사 켬(유창성·조건·정도어·법률용어·다양성)·후보 2개·2차 판정 재시도
    p = T.params(
        c,
        r,
        b,
        fact_checks=[
            "numbers",
            "polarity",
            "fluency",
            "conditions",
            "hedges",
            "legal_terms",
            "diversity",
        ],
        n_candidates=2,
        c2_retry=True,
        speech_levels={"officer": "handa"},
    )
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": p, "outputs": {"pieces": "rp", "units": "rp-units"}}),
        encoding="utf-8",
    )
    rc = cli.main(
        ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
    )
    assert rc == 0
    assert log, "플러그인이 파라미터를 하나도 읽지 않음 — 기록 도구가 안 걸렸을 가능성"
    bad = spy.violations(log, seen[-1], P.KEY_SIDE, KEYS.COMMON_KEY_SIDE, ER.KEY_SIDE)
    assert bad == [], "\n".join(bad)
