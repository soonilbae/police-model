# SPDX-License-Identifier: Apache-2.0
"""대량 생성 범위(엔진 gc-11 — 사람 결정 D2-0498) 최소 자기 시험 — 가짜 끝점(원격 0). 계약·음성 대조 보강은 test-engineer.

시범 몫(scope = all + part) 산출은 전체 run 산출의 부분집합이고, 전체 run 이 시범 장부를 reuse 로 읽으면 시범 자리는 캐시로 다시 나온다.
참거짓 균형처럼 실행 전체에 걸친 결정은 입력 전부로 지은 뒤 몫 안 조각만 남기므로(몫으로 거른 뒤가 아님) 시범 자리 = 전체 run 의 같은 자리다."""

from __future__ import annotations

from pathlib import Path

import qagen_testlib as T
import test_generate as TG
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import qgtypes as Q
from pmodel_qagen import units as U
from pmodel_qagen._vendor.pmodel_gen import factcheck as FC
from pmodel_qagen._vendor.pmodel_gen import selection as SEL

FORMS = {"law": ["value_question", "truefalse"], "manual": ["value_question", "truefalse"]}
LAW_SRC = {"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"}
REF = {"ref": "x", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}


def _rows() -> list[dict]:
    rs = []
    for i in range(10):
        rs.append(
            T.chunk_row(
                f"man-{i}",
                1,
                T.MANUAL_TEXT.replace("30일", f"{i + 31}일"),
                source="police_manual_md",
                stratum="manual",
                kind="manual",
            )
        )
        rs.append(
            T.chunk_row(
                f"law-{i}",
                1,
                T.LAW_TEXT.replace("6시간", f"{i + 7}시간"),
                source="law",
                stratum="law",
                kind="law",
                src={**LAW_SRC, "소관부처": "경찰청" if i % 3 else "법무부"},
            )
        )
    return rs


def _inputs(out: Path):
    rs = _rows()
    return rs, (
        T.make_chunks(out, "bulk-chunks", rs),
        T.make_registry(out, []),
        T.make_blocklist(out, []),
    )


def _by_id(d: Path, sub: str) -> dict:
    return {r["id"]: r for r in T.rows(d, sub)}


def _p(c, r, b, **over):
    return T.params(
        c,
        r,
        b,
        forms=FORMS,
        scope="all",
        training_licenses=["Apache-2.0"],
        police_ministries=["경찰청"],
        **over,
    )


def _model(**over) -> P.QagenParams:
    return P.QagenParams.model_validate(T.params(REF, REF, REF, forms=FORMS, scope="all", **over))


def test_truth_balance_is_decided_over_all_input_not_only_the_part():
    """참거짓 균형은 실행 전체 결정 — 몫 안 조각의 라벨은 전체 run 의 같은 자리와 같아야 함(음성 대조: 몫 안 조각만으로 계획하면 다름)."""
    cs = [U.make_chunk(r, None) for r in _rows()]
    pool = K.build_doc_pool(
        [(c.doc_id, c.text, c.stratum) for c in cs if c.stratum],
        boundary_terms=tuple(FC.DEFAULT_BOUNDARY_TERMS),
    )
    full, part = _model(), _model(part={"of": 3, "take": [1]})
    _t, plans_full, _s = U.plan_run(full, cs, set(), lambda c: {}, pool)
    taken, plans_part, sel = U.plan_run(part, cs, set(), lambda c: {}, pool)
    assert 0 < len(taken) < len(cs) and set(plans_part) == {c.id for c in taken}

    def tf(plans):
        return {
            su.id: (su.slot.truth, su.slot.swap_to)
            for pl in plans.values()
            for su in pl.slots
            if su.form == "truefalse"
        }

    full_tf, part_tf = tf(plans_full), tf(plans_part)
    assert part_tf, "참거짓 자리가 있어야 시험이 의미 있음"
    assert all(full_tf[k] == v for k, v in part_tf.items()), "시범 자리 = 전체 run 의 같은 자리"
    assert sel.kept == len(taken) and sel.n_input == len(cs)
    # 음성 대조 — 몫 안 조각만으로 계획하면(옛 방식) 참거짓 라벨이 일부 달라짐
    narrow = tf(Q.plan_slots(part, taken, set(), {}, pool))
    assert any(narrow[k] != v for k, v in part_tf.items()), "대조가 무뎌서 못 가림"


def test_pilot_part_is_subset_of_full_run_and_reused(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    rs, (ch, reg, blk) = _inputs(out)
    part = {"of": 3, "take": [1]}
    rc, _, log = T.run(
        "generate", _p(ch, reg, blk, part=part), out, tmp_path / "pilot", outputs=TG.OUTPUTS
    )
    assert rc == 0, log[-3000:]
    ua, pa = TG.units_dir(out), TG.items_dir(out)
    rc, _, log = T.run(
        "generate",
        _p(ch, reg, blk, reuse=T.ref_of(out, ua)),
        out,
        tmp_path / "full",
        outputs={"items": "qa-full", "units": "qa-full-units"},
    )
    assert rc == 0, log[-3000:]
    ub, pb = TG.units_dir(out, "qa-full-units"), TG.items_dir(out, "qa-full")

    want = {r["id"] for r in rs if SEL.in_part(SEL.HashPart(**part), r)}
    la, lb = _by_id(ua, "units"), _by_id(ub, "units")
    chunks_a = {k for k, v in la.items() if v["kind"] == "unit"}
    assert chunks_a == want and 0 < len(want) < len(rs)
    assert {k for k, v in lb.items() if v["kind"] == "unit"} == {r["id"] for r in rs}
    slots_a = {k for k, v in la.items() if v["kind"] == "slot"}
    assert slots_a, "시범에 자리가 있어야 함"

    # 요청 바이트: 시범 자리의 호출(망침 칸 제외)은 모두 전체 run 에 같은 열쇠로 있음
    def key(x):
        return (x["unit_id"], x["attempt"], x["cell"], x["turn"], x["call_key"])

    ca = [x for x in T.rows(ua, "calls") if x["cell"] != "probe"]
    assert ca and {key(x) for x in ca} <= {key(x) for x in T.rows(ub, "calls")}
    # 장부 줄: run 끝 중복 제거(qg.dedup — 같은 run 안 앞 자리와 같은 질문)만 run 전체에 걸친 판정이라 다를 수 있음(전체 run 의 판정이 정본)
    dd = {k for k in slots_a if la[k].get("dedup") or lb[k].get("dedup")}
    for k in slots_a - dd:
        assert lb[k] == la[k], f"{k}: 중복 제거와 무관한 자리 줄이 다름"
    touched = {k.split("@", 1)[0] for k in dd}
    for k in chunks_a - touched:
        assert lb[k] == la[k], f"{k}: 중복 제거와 무관한 조각 줄이 다름"
    skipped = {v["reasons"][0] for v in lb.values() if v.get("status") == "skipped"}
    assert "ministry" in skipped
    ra, rb = _by_id(pa, "records"), _by_id(pb, "records")
    assert TG.measures(out, "qa-full-units")["qagen.calls"]["cached_reuse"] > 0
    for k, rec in ra.items():
        if k in rb:
            assert rb[k] == rec
    sa = TG.measures(out)["qagen.selection"]
    assert sa["in_scope_chunks"] == len(want) and sa["out_of_part"] == len(rs) - len(want)
    assert sa["gated"].get("ministry", 0) == sum(
        1 for r in rs if r["id"] in want and r["metadata"]["src"].get("소관부처") == "법무부"
    )
    # 사후 검사(자기 + 하류 requires)가 두 산출 모두 통과 — 같은 함수로 몫 안 자리를 다시 짓는다
    assert TG.postcheck_all(out) == ([], [])
    assert TG.postcheck_all(out, "qa-full", "qa-full-units") == ([], [])


def test_without_selection_params_behaviour_is_unchanged(tmp_path):
    """몫·소관·원천 필드·동시 수를 안 주면 옛 동작 — 입력 전부가 장부에 오르고 selection 계수는 전부 안."""
    out = tmp_path / "out"
    out.mkdir()
    rs, (ch, reg, blk) = _inputs(out)
    rc, _, log = T.run(
        "generate", T.params(ch, reg, blk, forms=FORMS), out, tmp_path / "run", outputs=TG.OUTPUTS
    )
    assert rc == 0, log[-3000:]
    ms = TG.measures(out)["qagen.selection"]
    assert ms["in_scope_chunks"] == ms["input_chunks"] == len(rs)
    assert ms["part"] is None and ms["subsets"] is None and ms["gated"] == {}
    assert {ln["unit_id"] for ln in TG.chunks_of_lines(out)} == {r["id"] for r in rs}
