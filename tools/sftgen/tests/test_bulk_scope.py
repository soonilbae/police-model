# SPDX-License-Identifier: Apache-2.0
"""대량 생성 범위(엔진 gc-11 — 사람 결정 D2-0498) 최소 자기 시험 — 가짜 끝점(원격 0). 계약·음성 대조 보강은 test-engineer.

시범 몫(scope = all + part) 산출은 전체 run 산출의 부분집합이고, 전체 run 이 시범 장부를 reuse 로 읽으면 시범 자리는 캐시로 다시 나온다.
설명형 몫 상한은 입력 전부의 계획에서 정하므로(몫으로 거른 뒤가 아님) 시범 자리 = 전체 run 의 같은 자리다."""

from __future__ import annotations

import json
from pathlib import Path

import sftgen_testlib as L
from pmodel_sftgen._vendor.pmodel_gen import selection as SEL


def _inputs(out: Path):
    rs = []
    for i in range(10):
        rs.append(
            L.chunk_row(
                f"md:man-{i}",
                1,
                L.MANUAL_TEXT.replace("7일", f"{i + 3}일"),
                source="police_manual",
                stratum=None,
            )
        )
        rs.append(
            L.chunk_row(
                f"law:{i}",
                1,
                L.LAW_TEXT.replace("24시간", f"{i + 12}시간"),
                source="law",
                stratum=None,
                src={
                    "법령명_한글": "경찰관 직무집행법",
                    "소관부처": "경찰청" if i % 3 else "법무부",
                },
            )
        )
    return rs, (
        L.make_chunks(out, "law-chunks", rs),
        L.make_registry(out, []),
        L.make_blocklist(out, []),
        L.make_near_index(out, []),
    )


def _slot_of(rec: dict) -> str:
    g = rec["meta"]["gen"]
    return f"{g['unit_id']}@{g['form']}@{str(rec['id']).rsplit('@', 1)[-1]}"


def _by_id(d: Path, sub: str) -> dict:
    return {r["id"]: r for r in L.rows(d, sub)}


def test_pilot_part_is_subset_of_full_run_and_reused(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    rs, (ch, reg, blk, near) = _inputs(out)
    part = {"of": 3, "take": [1]}
    common = {"scope": "all", "training_licenses": ["Apache-2.0"]}
    rc, _, log = L.run(
        "generate",
        L.params(ch, reg, blk, near, part=part, **common),
        out,
        tmp_path / "pilot",
        outputs={"items": "sg-pilot", "units": "sg-pilot-units"},
    )
    assert rc == 0, log[-3000:]
    ua, pa = L.art_dir(out, "sftgen", "sg-pilot-units"), L.art_dir(out, "sftgen", "sg-pilot")
    rc, _, log = L.run(
        "generate",
        L.params(ch, reg, blk, near, reuse=L.ref_of(out, ua), **common),
        out,
        tmp_path / "full",
        outputs={"items": "sg-full", "units": "sg-full-units"},
    )
    assert rc == 0, log[-3000:]
    ub, pb = L.art_dir(out, "sftgen", "sg-full-units"), L.art_dir(out, "sftgen", "sg-full")

    want = {r["id"] for r in rs if SEL.in_part(SEL.HashPart(**part), r)}
    la, lb = _by_id(ua, "units"), _by_id(ub, "units")
    chunks_a = {k for k, v in la.items() if v["kind"] == "unit"}
    assert chunks_a == want and 0 < len(want) < len(rs)
    assert {k for k, v in lb.items() if v["kind"] == "unit"} == {r["id"] for r in rs}
    slots_a = {k for k, v in la.items() if v["kind"] == "slot"}
    assert slots_a, "시범에 자리가 있어야 함"
    # 요청 바이트: 시범 자리의 호출(망침 칸 제외)은 모두 전체 run 에 같은 열쇠로 있음
    key = lambda x: (x["unit_id"], x["attempt"], x["cell"], x["turn"], x["call_key"])  # noqa: E731
    ca = [x for x in L.rows(ua, "calls") if x["cell"] != "probe"]
    assert ca and {key(x) for x in ca} <= {key(x) for x in L.rows(ub, "calls")}
    # 장부 줄: run 끝 중복 제거(sg.dedup — 같은 run 안에서 앞 자리와 같은 질문)만 run 전체에 걸친 판정이라 다를 수 있음.
    #   전체 run 의 판정이 정본(시범 산출은 학습 재료로 쓰지 않음 — 전체 run 이 캐시로 다시 냄). 그 밖의 차이는 0 이어야 함
    dd = {k for k in slots_a if la[k].get("dedup") or lb[k].get("dedup")}
    for k in slots_a - dd:
        assert lb[k] == la[k], f"{k}: 중복 제거와 무관한 자리 줄이 다름"
    touched = {k.split("@", 1)[0] for k in dd}
    for k in chunks_a - touched:
        assert lb[k] == la[k], f"{k}: 중복 제거와 무관한 조각 줄이 다름"
    skipped = {v["reasons"][0] for v in lb.values() if v.get("status") == "skipped"}
    assert "ministry" in skipped
    ra, rb = _by_id(pa, "records"), _by_id(pb, "records")
    kept = {k: rec for k, rec in ra.items() if not lb[_slot_of(rec)].get("dedup")}
    assert kept and set(kept) <= set(rb)
    for k, rec in kept.items():
        assert rb[k] == rec
    ms = json.loads((ub / "measures.json").read_text(encoding="utf-8"))
    assert ms["sftgen.calls"]["cached_reuse"] > 0
    sa = json.loads((ua / "measures.json").read_text(encoding="utf-8"))["sftgen.selection"]
    assert sa["in_scope_chunks"] == len(want) and sa["out_of_part"] == len(rs) - len(want)
    assert sa["gated"].get("ministry", 0) == sum(
        1 for r in rs if r["id"] in want and r["metadata"]["src"].get("소관부처") == "법무부"
    )
