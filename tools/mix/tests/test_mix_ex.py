# SPDX-License-Identifier: Apache-2.0
"""mix 회차 EX3 + EG4(docs/tools/mix.md §40) — 구현자 최소 자기 시험.

EX3(기출꼴 규칙판 exam_sft_jsonl — human 역할): ① is_a 사본·답 줄 보증 타입 사본·덧붙임 몫 이름 대조 타입이 types.toml 과 같음
② 응답 꼴 검사 면제는 **타입 선언에만** 걸림(같은 기록을 sft_jsonl 로 넣으면 response_form_unmet) ③ 생산자 share_tags_known ↔ 덧붙임 목록
④ 경찰 몫 안에서 전부 먼저(D2-0695 [라]) · 다 못 넣으면 시작 전 거부 · measure mix.exam.
EG4(기출꼴 생성판 exam_gen_sft_jsonl — generated 역할): 문서 단위 계보 — gen.chunk_sha256 = 원문 문서 **학습 뷰** 글 sha256.
계약·골든·넓은 음성 대조는 test-engineer 몫 — 여기는 「돌고, 거부해야 할 때 거부한다」까지.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import prepview as VP
from pmodel_mix import sftmix, typechecks
from pmodel_mix.params import SftParams
from pmodel_mix.shards import iter_shards, write_sharded

TAG = "exam_style"
FORM = sftmix.RESPONSE_FORM_REWRITE
TYPES = S.REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
EG_DOCS = range(3, 9)  # law:0003..0008 — 보존(law:0099)·v0.1 단위(law:0001)와 겹치지 않게
CUT = (5, 15)  # law:0004 학습 뷰에서 빠지는 구간(figure_excluded 곁 속성)


def _types() -> dict[str, Any]:
    return tomllib.loads(TYPES.read_text("utf-8"))["types"]


def _requires(t: dict[str, Any], k: str) -> set[str]:
    out: set[str] = set()
    seen: set[str] = set()
    while k and k not in seen:
        seen.add(k)
        out |= set(t[k].get("requires") or [])
        k = t[k].get("is_a")
    return out


def exam_rows(n: int, *, start: int = 0) -> list[dict[str, Any]]:
    """규칙판 꼴(필요한 칸만) — 법령 원천 · 객관식 · 몫 이름 exam_style · 마지막 줄 「답: X」."""
    rows = []
    for i in range(start, start + n):
        r = S.sft_record(
            "law",
            700 + i,
            family="norm",
            form="mcq",
            tags=[TAG],
            doc=f"law:{i % 20:04d}" if i % 20 not in (1, 99) else "law:0002",
            q=f"[exam:{i:03d}] 다음 설명 중 옳지 않은 것은?\nA. 가\nB. 나\nC. 다\nD. 라",
            a=f"A. 옳은 설명이다.\nB. 옳은 설명이다.\nC. 틀린 설명이다 {i}.\nD. 옳은 설명이다.\n답: C",
        )
        r["id"] = f"exam:law:{i:04d}"
        r["task_name"] = "exam_statement_choice"
        rows.append(r)
    return sorted(rows, key=lambda r: r["id"])


def make_exam(w: S.World, name: str, rows: list[dict[str, Any]], *, type_: str = "exam_sft_jsonl",
              share: list[str] | None = None) -> Path:  # fmt: skip
    return CF.commit_art(
        w.out,
        tool="trainset",
        name=name,
        type_=type_,
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(w.clean)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(w.reg0)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={
            "share_tags_known": share if share is not None else [TAG],
            "seed": 0,
            "refs": [X.ref(w.out, w.clean, "c"), X.ref(w.out, w.reg0, "r")],
        },  # fmt: skip
    )


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    w = S.World(tmp_path_factory.mktemp("ex"))
    w.exam = make_exam(w, "trainset-exam-law", exam_rows(10))  # type: ignore[attr-defined]
    w.exam_big = make_exam(w, "trainset-exam-law-big", exam_rows(80, start=100))  # type: ignore[attr-defined]
    w.exam_as_sft = make_exam(w, "trainset-exam-as-sft", exam_rows(10), type_="sft_jsonl")  # type: ignore[attr-defined]
    # EG4 — 생성판: 정제(곁 속성으로 학습 뷰가 원문과 다른 문서 하나) + 표시 겹 + 기록
    docs = [CF.make_doc("law", n) for n in EG_DOCS]
    w.eg_clean = CF.make_clean(  # type: ignore[attr-defined]
        w.out, "eg-clean", docs, w.reg0, per_shard=60,
        sidecar={"pmodel__prep__figure_excluded": [("law:0004", [[CUT[0], CUT[1], 1]])]},
    )  # fmt: skip
    w.eg_marks = CF.make_marks(w.out, {"eg-clean": w.eg_clean}, [], name="eg-marks")  # type: ignore[attr-defined]
    return w


def _view_sha(w: S.World) -> dict[str, str]:
    cid = mf.read_manifest(w.eg_clean)["content_id"]  # type: ignore[attr-defined]
    marks = VP.Marks.read(w.eg_marks)  # type: ignore[attr-defined]
    return {
        r["id"]: hashlib.sha256(r["text"].encode()).hexdigest()
        for r in VP.documents(w.eg_clean, cid, marks, train=True)  # type: ignore[attr-defined]
    }


def eg_rows(w: S.World, *, raw_sha: bool = False) -> list[dict[str, Any]]:
    view = _view_sha(w)
    rows = []
    for i, n in enumerate(EG_DOCS):
        doc = f"law:{n:04d}"
        r = exam_rows(1, start=300 + i)[0]
        r["id"] = f"examgen:law:t:{i:04d}"
        r["task_name"] = "exam_statement_choice_gen"
        r["meta"]["source_doc_id"] = doc
        r["meta"]["task"]["family"] = "exam"
        sha = hashlib.sha256(CF.doc_text("law", n).encode()).hexdigest() if raw_sha else view[doc]
        r["meta"]["gen"] = {
            "unit_id": f"{doc}#0-12",
            "unit_key": None,
            "chunk_sha256": sha,
            "generator": {"name": "qwen3-5-122b-a10b", "family": "qwen"},
            "form": "exam_gen",
            "flags": [],
        }
        rows.append(r)
    return sorted(rows, key=lambda r: r["id"])


def make_eg(w: S.World, name: str, rows: list[dict[str, Any]]) -> Path:
    return CF.commit_art(
        w.out,
        tool="trainset",
        name=name,
        type_="exam_gen_sft_jsonl",
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(w.eg_clean)["content_id"]},  # type: ignore[attr-defined]
            {"role": "marks", "content_id": mf.read_manifest(w.eg_marks)["content_id"]},  # type: ignore[attr-defined]
            {"role": "registry", "content_id": mf.read_manifest(w.reg01)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", rows, 40),
        params={
            "share_tags_known": [TAG],
            "seed": 0,
            "refs": [
                X.ref(w.out, w.eg_clean, "c"),
                X.ref(w.out, w.eg_marks, "m"),
                X.ref(w.out, w.reg01, "r"),
            ],
        },  # type: ignore[attr-defined]  # fmt: skip
    )


def ex_params(w: S.World, *, human: list[Path], generated: list[Path] | None = None,
              extra: list[str] | None = None, **over: Any) -> dict[str, Any]:  # fmt: skip
    ex = [TAG] if extra is None else extra
    p = w.params(S.config_views({"sft.mix.police_share_extra_targets": ex}))
    p["human"] = [w.ref(h) for h in human]
    if generated is not None:
        p["generated"] = [w.ref(g) for g in generated]
    p.update(over)
    return p


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str], list[str]]:
    assert st is not None
    fs = st.get("failures") or []
    return st.get("error_type"), [x["item"] for x in fs], [x["message"] for x in fs]


# ───────────────────────────── 사본 대조 ─────────────────────────────


def test_type_copies_match_types_toml() -> None:
    t = _types()
    assert {k: v["is_a"] for k, v in t.items() if "is_a" in v} == typechecks.IS_A
    gold = sorted(k for k in t if "response.answer_line_gold" in _requires(t, k))
    assert sorted(typechecks.FORMED_TYPES_V1) == gold == ["exam_gen_sft_jsonl", "exam_sft_jsonl"]
    assert typechecks.type_is_a("exam_sft_jsonl", "sft_jsonl")
    assert typechecks.type_is_a("exam_gen_sft_jsonl", "synthetic_sft_jsonl")
    # 음성 대조: 형제·위 타입은 면제 타입이 아님
    assert not typechecks.type_in("sft_jsonl", typechecks.FORMED_TYPES_V1)
    assert not typechecks.type_in("sft_rewritten_jsonl", typechecks.FORMED_TYPES_V1)
    assert not typechecks.type_in("synthetic_sft_jsonl", typechecks.DOC_LINEAGE_TYPES_V1)
    assert sftmix.unit_doc("law:0004#0-12") == "law:0004"
    assert sftmix.unit_doc("prec:12#ab") == "prec:12#ab"  # 닻 꼴이 아니면 그대로(문서 id)
    assert not typechecks.type_in("case_sft_jsonl", typechecks.DOC_LINEAGE_TYPES_V1)


# ───────────────────────────── EX3 ─────────────────────────────


def test_response_form_exempt_by_type_only(world: S.World) -> None:
    rc, st, err = S.run_sft(world, world.root / "rf-exam",
                            ex_params(world, human=[world.exam], response_form=FORM), precheck_only=True)  # type: ignore[attr-defined]  # fmt: skip
    _e, items, msgs = _fail(st)
    assert "inputs.response_form" not in items, (items, msgs)
    # 음성 대조: 같은 기록을 sft_jsonl 로 넣으면 꼴 검사에 걸림(면제가 타입 선언에만 걸림 — TS-EX11)
    rc2, st2, _ = S.run_sft(world, world.root / "rf-sft",
                            ex_params(world, human=[world.exam_as_sft], response_form=FORM), precheck_only=True)  # type: ignore[attr-defined]  # fmt: skip
    _e2, items2, msgs2 = _fail(st2)
    assert rc2 == 2 and "inputs.response_form" in items2, (items2, msgs2)
    print(  # noqa: T201
        "음성 대조 — sft_jsonl 로 받은 같은 기록:",
        [m for i, m in zip(items2, msgs2, strict=True) if i == "inputs.response_form"],
    )  # noqa: T201


def test_exam_all_first_in_police_share(world: S.World) -> None:
    rc0, st0, err0 = S.run_sft(world, world.root / "ex-off", ex_params(world, human=[world.human]))
    assert rc0 == 0, err0
    m0 = _meas(world.out / st0["mixed"])
    assert (
        m0["mix.exam"]["applied"] is False and m0["mix.exam"]["input_records"] is None
    )  # 없음 ≠ 0
    rc, st, err = S.run_sft(
        world, world.root / "ex-on", ex_params(world, human=[world.human, world.exam])
    )  # type: ignore[attr-defined]
    assert rc == 0, err
    d = world.out / st["mixed"]
    me = _meas(d)["mix.exam"]
    rows = list(iter_shards(d / "records"))
    got = [r for r in rows if r["meta"]["mix"]["input"] == "human[1]"]
    assert me["applied"] and me["inputs"] == ["human[1]"]
    assert (
        me["input_records"]
        == me["eligible"]
        == me["output_unique"]
        == 10
        == len({r["id"] for r in got})
    )
    assert all(r["meta"]["mix"]["police"] for r in got)  # D2-0695 [가] — 덧붙임 몫 이름으로 경찰
    # [라] — 다른 경찰 몫이 그만큼 줄어듦(이 fixture 는 경찰 하한을 생성분이 채우던 자리)
    p_on = sum(1 for r in rows if r["meta"]["mix"]["police"])
    p_off = _meas(world.out / st0["mixed"])["mix.sft_composition"]["police"]["records"]
    print("경찰 기록 끔/켬:", p_off, p_on, "· mix.exam:", json.dumps(me, ensure_ascii=False))  # noqa: T201


def test_exam_first_plan_unit(world: S.World) -> None:
    """plan 직접 — 규칙판은 순서 열쇠가 늦어도 전부 · 표시를 끄면(음성 대조) 순서대로 일부만."""
    p = SftParams.model_validate(ex_params(world, human=[world.human]))

    def rec(i: int, *, exam: bool, order: str) -> sftmix.Rec:
        return sftmix.Rec(rid=f"r{i}", inp="human[0]", role="human", source="law", bucket="domain", police=True,
                          generated=False, reading=False, admin_reading=False, explanatory=False, safety=None,
                          order=order, exam=exam)  # fmt: skip

    recs = [rec(i, exam=True, order=f"f{i:03d}") for i in range(10)]
    recs += [rec(100 + i, exam=False, order=f"0{i:03d}") for i in range(30)]
    pl = sftmix.plan(recs, p, 20)
    picked = {r.rid for r, _k in pl.picks}
    assert {f"r{i}" for i in range(10)} <= picked
    for r in recs[:10]:
        r.exam = False
    pl2 = sftmix.plan(recs, p, 20)
    assert not {f"r{i}" for i in range(10)} & {r.rid for r, _k in pl2.picks}


def test_exam_not_all_fit_rejected(world: S.World) -> None:
    rc, st, err = S.run_sft(
        world, world.root / "ex-big", ex_params(world, human=[world.human, world.exam_big])
    )  # type: ignore[attr-defined]
    e, items, msgs = _fail(st)
    assert rc == 2 and e == "share_unmet" and "inputs.shares_feasible" in items, (items, msgs)
    assert any("기출꼴 규칙판" in m for m in msgs), msgs
    print("다 못 넣는 규칙판:", [m for m in msgs if "기출꼴" in m])  # noqa: T201


def test_producer_share_tags_against_extra_list(world: S.World) -> None:
    # 덧붙임 목록에 exam_style 이 없으면(생산자 기록 [exam_style] 과 다름) 시작 전 거부
    rc, st, _ = S.run_sft(world, world.root / "ex-pc", ex_params(world, human=[world.human, world.exam], extra=[]),  # type: ignore[attr-defined]
                          precheck_only=True)  # fmt: skip
    e, items, msgs = _fail(st)
    hit = [m for i, m in zip(items, msgs, strict=True) if i == "inputs.producer_config_same"]
    assert hit and "sft.mix.police_share_extra_targets" in hit[0], (items, msgs)
    # 기존 목록(police_share_targets)과 대조하지 않음 — 덧붙임 목록이 맞으면 producer_config 문제 없음
    rc2, st2, _ = S.run_sft(world, world.root / "ex-pc2", ex_params(world, human=[world.human, world.exam]),  # type: ignore[attr-defined]
                            precheck_only=True)  # fmt: skip
    _e2, items2, _m2 = _fail(st2) if st2 and st2.get("failures") else (None, [], [])
    assert "inputs.producer_config_same" not in items2


# ───────────────────────────── EG4 ─────────────────────────────


def test_doc_lineage_generated_exam(world: S.World) -> None:
    eg = make_eg(world, "trainset-exam-gen-law", eg_rows(world))
    rc, st, err = S.run_sft(world, world.root / "eg-on",
                            ex_params(world, human=[world.human], generated=[world.generated, eg]), precheck_only=True)  # fmt: skip
    _e, items, msgs = _fail(st) if st and st.get("failures") else (None, [], [])
    assert not [m for m in msgs if "gen.unit_lineage" in m or "record.lineage" in m], msgs
    # 음성 대조: 학습 뷰가 아니라 원문 그대로 글 sha 를 적으면(law:0004 만 다름) 문서 단위 계보에 걸림
    bad = make_eg(world, "trainset-exam-gen-law-raw", eg_rows(world, raw_sha=True))
    rc2, st2, _ = S.run_sft(world, world.root / "eg-raw",
                            ex_params(world, human=[world.human], generated=[world.generated, bad]), precheck_only=True)  # fmt: skip
    e2, items2, msgs2 = _fail(st2)
    lin = [m for m in msgs2 if "gen.unit_lineage" in m]
    assert rc2 == 2 and lin and "1 건" in lin[0] and "law:0004" in lin[0], msgs2
    print("음성 대조 — 원문 sha:", lin)  # noqa: T201
