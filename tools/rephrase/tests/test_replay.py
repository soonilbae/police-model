# SPDX-License-Identifier: Apache-2.0
"""장부 재생 엔진 `replay` 종단(엔진 설계 §E2.5·§E9.2 단계 1) — fake 로 만든 장부를 replay 로 다시 돌린다. 기준 장부(output/)가 없는 기계에서도 돈다.

확인: 보낸 호출 0 · 호출 기록·단위 장부 바이트가 같음 · 레코드는 gen.engine 칸만 다름 · reuse 없으면 시작 전 거절(replay.reuse_present) ·
요청이 달라지면 보내지 않고 replay_miss 로 멈춤(산출 없음) · env 로 엔진을 덮어쓰지 못함(GE37)."""

from __future__ import annotations

import json

import rephrase_testlib as T

OUTPUTS = {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"}
B_OUT = {"pieces": "rp-b", "units": "rp-b-units"}


def first_run(tmp_path, n=3):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, n)
    rc, _, log = T.run("generate", T.params(c, r, b), out, tmp_path / "r1", outputs=OUTPUTS)
    assert rc == 0, log
    return out, (c, r, b), T.art_dir(out, "rephrase", "rephrase-pilot-units")


def test_replay_reproduces_a_ledger_with_zero_sent_and_only_the_engine_field_differs(tmp_path):
    out, (c, r, b), ua = first_run(tmp_path)
    rc, _st, log = T.run(
        "generate",
        T.params(c, r, b, engine="replay", reuse=T.ref_of(out, ua)),
        out,
        tmp_path / "r2",
        outputs=B_OUT,
        knobs={"die_after_sent": 0},
    )
    assert rc == 0, log
    ub = T.art_dir(out, "rephrase", "rp-b-units")
    ms = json.loads((ub / "measures.json").read_text(encoding="utf-8"))["rephrase.calls"]
    assert ms["sent"] == 0 and ms["cached_reuse"] > 0
    for sub in ("calls", "units"):
        assert [p.read_bytes() for p in sorted((ua / sub).glob("*.zst"))] == [
            p.read_bytes() for p in sorted((ub / sub).glob("*.zst"))
        ], f"{sub} 바이트가 기준과 같다"
    uj_a = json.loads((ua / "units.json").read_text(encoding="utf-8"))
    uj_b = json.loads((ub / "units.json").read_text(encoding="utf-8"))
    assert uj_b["replayed_from"] == json.loads((ua / "manifest.json").read_text())["content_id"]
    assert uj_b["endpoint"] == uj_a["endpoint"], (
        "끝점 사실은 기준 장부 값 그대로(models_sha256 포함)"
    )
    pa = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    pb = T.rows(T.art_dir(out, "rephrase", "rp-b"), "documents")
    assert [x["metadata"]["gen"]["engine"]["name"] for x in pb] == ["replay"] * len(pb) and pb
    for x in (*pa, *pb):
        x["metadata"]["gen"].pop("engine")
    assert pa == pb, "레코드는 gen.engine 칸만 다르다"


def test_replay_without_reuse_is_a_precheck_failure(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    rc, st, log = T.run(
        "generate", T.params(c, r, b, engine="replay"), out, tmp_path / "r", outputs=OUTPUTS
    )
    assert rc == 2 and st["error_type"] == "replay_needs_reuse", log
    assert "replay.reuse_present" in json.dumps(st["failures"])
    assert not (out / "rephrase").exists()


def test_replay_miss_stops_without_sending_and_writes_nothing(tmp_path):
    out, (c, r, b), ua = first_run(tmp_path, n=2)
    rc, st, log = T.run(
        "generate",
        T.params(
            c, r, b, engine="replay", reuse=T.ref_of(out, ua), seed=99
        ),  # 시드가 바뀌어 요청 본문이 달라짐
        out,
        tmp_path / "r2",
        outputs=B_OUT,
        knobs={"die_after_sent": 0},
    )
    assert rc == 1 and st["error_type"] == "replay_miss", log
    assert "call_key=sha256:" in st["message"] and "차례=" in st["message"]
    assert not list((out / "rephrase").glob("rp-b*")), "산출 없음(manifest 를 쓰지 않음)"


def test_env_cannot_override_the_engine(tmp_path):
    """GE37 — 파라미터가 openai_http 인데 env 가 fake 라고 해도 fake 로 돌지 않는다(끝점 표가 없으니 시작 전 거절)."""
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, engine="openai_http"),
        out,
        tmp_path / "r",
        outputs=OUTPUTS,
        env={"PMODEL_REPHRASE_ENGINE": "fake"},
    )
    assert rc == 2 and "endpoint.declared" in json.dumps(st["failures"]), log
