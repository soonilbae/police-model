# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""세로 한 줄 spine 경로 시험 — 실제 `pmodel run <단계> [--limit N]`(감사 R1 I3 되돌림, D2-0189·0191).

VL-10(표본 사슬 S1·보존 바닥), VL-06 spine 몫(plan_stage — S2 원소별·S4 명령별 권리), S1b(파일럿 짝짓기), 「표본 먼저」 알림(I2).
하네스 = tests/vslice/vslice_spine.py(켜진 레시피 블록 + fixture 출력 루트 + 기계 설정 파일).
"""

from __future__ import annotations

import json

import make_upstream as mu
import pytest
import vslice_lib as V
import vslice_spine as VS
from pmodel_core import manifest as mf

pytestmark = pytest.mark.slow
DATA_STEPS = (
    ("holdout_ids", ()),
    ("clean", ()),
    ("derive_bench", ("law", "precedent")),
    ("holdout", ()),
    ("tiny_init", None),
    ("derive_train", ("law", "precedent")),
    ("tiny_mix", ()),
)


def _require() -> None:
    V.require("pbench", "prep", "derive", "mix", "ckpt")


@pytest.fixture(scope="module")
def rp(tmp_path_factory) -> VS.SpineRepo:
    """ingest text 승인(흉내) → 데이터 단계를 --limit 1 로 차례로(tiny_init 은 전체 + 승인). 중간에 S1 을 끈 계획을 한 번 기록.
    끝에 holdout_ids 전체 + 승인(S1b 시험 재료)."""
    from pmodel_core import recipe as RP

    _require()
    base = tmp_path_factory.mktemp("vl_spine")
    r = VS.make_spine_repo(mu.build(base / "up"), base / "repo")
    for a in r.up.arts.values():
        VS.approve(r, a["text"])
    r.log = {}
    for stage, runs in DATA_STEPS:
        argv = [stage] + (["--limit", "1"] if runs is not None else [])
        for x in runs or ():
            argv += ["--run", x]
        r.log[stage] = r.run(*argv)
        if (
            stage == "clean"
        ):  # 음성 대조 재료: S1 을 끈 spine 의 둘째 이후 단계 계획(아직 승인된 clean·registry 없음)
            b = r.bundle()
            RP.SAMPLE_CHAIN = False
            try:
                RP.plan_stage(
                    b, "derive_bench", sample=None, limit=1, run_ids=["law"], accept_risk=None
                )
                r.s1_off = ("planned", [])
            except Exception as e:  # noqa: BLE001
                r.s1_off = (
                    "refused",
                    [p.code for p in getattr(e, "problems", [])] or [type(e).__name__],
                )
            finally:
                RP.SAMPLE_CHAIN = True
        if stage == "tiny_init" and r.log[stage][0] == 0:
            for paths in _outputs(r.log[stage][1]).values():
                for p in paths:
                    VS.approve(r, r.out / p)
    r.log["holdout_ids_full"] = r.run("holdout_ids")
    if r.log["holdout_ids_full"][0] == 0:
        VS.approve(r, r.out / _outputs(r.log["holdout_ids_full"][1])["id_registry"][0])
    return r


def _outputs(doc) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for run in (doc or {}).get("result", {}).get("runs", []):
        for role, o in (run.get("outputs") or {}).items():
            out.setdefault(role, []).append(o["path"])
    return out


def test_vl_10_sample_chain_real_path(rp) -> None:
    """VL-10: --limit 로 데이터 단계를 차례로 내면 각 단계가 앞 단계의 표본 산출물을 입력으로 잡고(plan.json·--json 의 sample_inputs),
    산출물이 모두 표본 판이며(ckpt 제외 — 표본 뜻이 없음), 보존 바닥으로 시점 분리·항목 표집·묶음 닫기 단위가 각각 ≥ 1."""
    bad = {
        s: (rc, VS.json_text(doc)[:600] or log[-600:])
        for s, (rc, doc, log) in rp.log.items()
        if rc != 0
    }
    assert not bad, bad
    produced = {}
    for stage, _ in DATA_STEPS:
        produced |= {p: stage for paths in _outputs(rp.log[stage][1]).values() for p in paths}
    for stage, runs in DATA_STEPS[1:]:
        if runs is None:
            continue
        doc = rp.log[stage][1]
        for run in doc["result"]["runs"]:
            si = run.get("sample_inputs") or {}
            assert si, (stage, run["run_id"], "표본 입력 표시 없음")
            for role, path in si.items():
                assert path in produced and produced[path] != "tiny_init", (stage, role, path)
        for plan in rp.plans(stage):
            assert plan.get("sample_inputs"), (
                stage,
                plan.get("run_id"),
                "plan.json 에 sample_inputs 없음",
            )
    for stage, runs in DATA_STEPS:
        for paths in _outputs(rp.log[stage][1]).values():
            for p in paths:
                d = rp.out / p
                assert mf.is_sample_artifact(V.manifest(d), d) == (runs is not None), (stage, p)
    reg = rp.out / _outputs(rp.log["holdout_ids"][1])["id_registry"][0]
    reasons = {u["reason"] for u in V.registry_units(reg).values()}
    assert {"time_split", "item_sample", "group_closure"} <= reasons, reasons
    assert V.measures(reg)["pbench.sample"]["floor_added"] >= 1


def test_vl_10_negative_s1_off(rp) -> None:
    """VL-10 음성 대조: S1 을 끈 spine(SAMPLE_CHAIN = False)은 둘째 이후 단계(derive_bench)의 표본 상류를 못 풀어 ref_unresolved."""
    print("음성 대조(S1 끔):", rp.s1_off)
    assert rp.s1_off[0] == "refused" and "ref_unresolved" in rp.s1_off[1], rp.s1_off


def test_vl_06_spine_plan_blocks_denied(rp, tmp_path) -> None:
    """VL-06 spine 몫: 실행 전 계획(plan_stage)이 권리 deny 를 거부 — derive train(S4 명령별 action = train), derive bench(evaluate),
    mix 의 corpus 원소 하나(S2 원소별). 끝 코드 2, attempt·산출물 없음. 음성 대조: 같은 원천을 allow 로 만든 저장소에서는 계획 통과."""
    blocked = {}
    for argv in (
        ["derive_train", "--run", "denied", "--limit", "1"],
        ["derive_bench", "--run", "denied", "--limit", "1"],
        ["mix_denied", "--limit", "1"],
    ):
        rc, doc, log = rp.run(*argv)
        codes = [p.get("code") for p in (doc or {}).get("problems", [])]
        blocked[argv[0]] = (rc, codes)
        assert rc == 2 and "rights_purpose_blocked" in codes, (
            argv,
            rc,
            VS.json_text(doc)[:800] or log[-800:],
        )
    assert not list((rp.out / "_runs" / "mix_denied").glob("*/attempt_*")), (
        "실행 전에 막혀야 하는데 attempt 가 생김"
    )
    print("spine 권리 차단:", blocked)
    # 되돌림: allow 원천
    r2 = VS.make_spine_repo(
        mu.build(tmp_path / "up", denied_rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow")),
        tmp_path / "repo",
    )
    for a in r2.up.arts.values():
        VS.approve(r2, a["text"])
    for argv in (["holdout_ids", "--limit", "1"], ["clean", "--limit", "1"]):
        assert r2.run(*argv)[0] == 0
    rc, doc, log = r2.run("derive_train", "--run", "denied", "--limit", "1", "--precheck-only")
    print("음성 대조(allow 로 되돌림):", rc)
    assert rc == 0, VS.json_text(doc)[:800] or log[-800:]


def test_s1b_pilot_pairing(rp, tmp_path) -> None:
    """S1b: 표본 attempt 와 전체 run 의 짝짓기는 입력 content_id 를 보지 않음 — 표본을 돌린 clean 의 전체 계획(입력 = 승인된 전체 판)에
    pilot_missing 없음. 음성 대조: 표본 없이 처음 내는 전체 실행(새 저장소의 holdout_ids)에는 pilot_missing 알림."""
    assert rp.log["holdout_ids_full"][0] == 0, rp.log["holdout_ids_full"][2][-800:]
    rc, doc, log = rp.run("clean", "--run", "law", "--precheck-only")
    assert rc == 0, VS.json_text(doc)[:800] or log[-800:]
    assert "pilot_missing" not in VS.json_text(doc), json.dumps(
        (doc or {}).get("alerts"), ensure_ascii=False
    )
    r2 = VS.make_spine_repo(mu.build(tmp_path / "up"), tmp_path / "repo")
    for a in r2.up.arts.values():
        VS.approve(r2, a["text"])
    rc2, doc2, log2 = r2.run("holdout_ids", "--precheck-only")
    print(
        "음성 대조(표본 없이 전체):", rc2, [a.get("code") for a in (doc2 or {}).get("alerts", [])]
    )
    assert "pilot_missing" in VS.json_text(doc2), VS.json_text(doc2)[:800] or log2[-800:]


def test_sample_alert_not_for_ckpt(rp) -> None:
    """감사 I2: 표본 옵션이 없는 ckpt(tiny_init)에는 「표본 먼저」 알림·--limit 다음 명령을 내지 않음."""
    rc, doc, log = rp.log["tiny_init"]
    t = VS.json_text(doc)
    assert (
        rc == 0
        and "pilot_missing" not in t
        and "--limit" not in json.dumps((doc or {}).get("next"), ensure_ascii=False)
    ), t[:800]


def test_sample_not_supported_screen_names_limit(rp) -> None:
    """감사 I1·D2-0191 ①: --sample 을 받지 않는 도구에 --sample 을 주면 그 도구가 받는 표본 옵션(--limit)을 안내."""
    rc, doc, log = rp.run("derive_bench", "--run", "law", "--sample", "files:1")
    t = VS.json_text(doc) or log
    codes = [p.get("code") for p in (doc or {}).get("problems", [])]
    print("--sample 을 준 derive_bench:", rc, codes)
    assert rc == 2 and "sample_not_supported" in codes and "--limit" in t, t[:1200]


def test_show_sample_marker_and_ledger_unit(rp) -> None:
    """D2-0194(UX R1 [5])·§A4: `pmodel show` 이 표본 산출물에 표본 표지를, 장부 단위 줄을 보임. 음성 대조: 전체 산출물(holdout_ids)에는 표지 없음."""
    clean = _outputs(rp.log["clean"][1])["clean"][0]
    rc, doc, log = rp.cli("show", clean)
    assert rc == 0 and (doc or {}).get("result", {}).get("sample") is True, (
        VS.json_text(doc)[:600] or log[-600:]
    )
    t = rp.text("show", clean)
    assert "표본 — 표본 실행으로 만든 산출물" in t and "손실 장부 prep.ledger 의 단위" in t, t[
        -1500:
    ]
    full = _outputs(rp.log["holdout_ids_full"][1])["id_registry"][0]
    rc2, doc2, _ = rp.cli("show", full)
    assert rc2 == 0 and "sample" not in (doc2 or {}).get("result", {}), VS.json_text(doc2)[:600]


def test_s7_next_stage_keeps_limit(rp, tmp_path) -> None:
    """S7(D2-0195 ④): `pmodel next --stage <단계>` — 표본 사슬 중이면 같은 --limit 을 이어 붙인 다음 명령. 음성 대조: 표본을 돌린 적 없는
    새 저장소에서는 --limit 이 붙지 않음."""
    rc, doc, log = rp.cli("next", "--stage", "tiny_cpt")
    nxt = (doc or {}).get("next") or []
    print("next --stage tiny_cpt:", rc, nxt)
    assert any("--limit 1" in n for n in nxt), VS.json_text(doc)[:800] or log[-800:]
    r2 = VS.make_spine_repo(mu.build(tmp_path / "up"), tmp_path / "repo")
    for a in r2.up.arts.values():
        VS.approve(r2, a["text"])
    rc2, doc2, log2 = r2.cli("next", "--stage", "derive_bench")
    nxt2 = (doc2 or {}).get("next") or []
    print("음성 대조(표본 없음):", rc2, nxt2)
    assert nxt2 and not any("--limit" in n for n in nxt2), VS.json_text(doc2)[:800] or log2[-800:]


def test_precheck_json_and_environment_exit_codes(tmp_path) -> None:
    """D2-0194 ⑦·D2-0195 ①: 사전 점검(--precheck-only)이 도구 안에서 실패하면 <run_dir>/precheck.json = {error_type, exit_code, failures}
    를 남기고 spine 이 분류 — 환경 범주는 끝 코드 3. 같은 실패가 전체 실행에서 나면 끝 코드 6 유지. 사전 점검이 통과하면 precheck.json 없음.
    환경 실패는 train-hf 이미지 인터프리터를 torch 없는 workspace 인터프리터로 바꿔 일부러 냄(engine_missing)."""
    _require()
    r = VS.make_spine_repo(mu.build(tmp_path / "up"), tmp_path / "repo", hf_python=V.PY_WS)
    rc, doc, log = r.run("tiny_init", "--precheck-only")
    pj = r.out / "_runs" / "tiny_init" / "tiny" / "precheck.json"
    print("precheck-only 환경 실패:", rc, pj.is_file())
    assert rc == 3 and pj.is_file(), VS.json_text(doc)[:800] or log[-800:]
    pre = V.read_json(pj)
    assert (
        set(pre) >= {"error_type", "exit_code", "failures"}
        and pre["error_type"] == "engine_missing"
        and pre["exit_code"] == 2
    ), pre
    rc_full, doc_full, log_full = r.run("tiny_init")
    print("전체 실행 환경 실패:", rc_full)
    assert rc_full == 6, VS.json_text(doc_full)[:800] or log_full[-800:]
    # 음성 대조: 사전 점검이 통과하는 단계(holdout_ids)는 precheck.json 을 남기지 않음
    for a in r.up.arts.values():
        VS.approve(r, a["text"])
    rc_ok, _, log_ok = r.run("holdout_ids", "--precheck-only")
    assert rc_ok == 0 and not (r.out / "_runs" / "holdout_ids" / "v0" / "precheck.json").exists(), (
        log_ok[-600:]
    )
