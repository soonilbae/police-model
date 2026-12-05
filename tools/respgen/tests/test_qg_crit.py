# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E501, PLR2004, PLC0415, N806, SIM300 — 지어낸 글이 긴 줄 · 손으로 센 기대값 · 시험 안 지역 import · 계약 기호 S
"""R-qg-crit(respgen.md §35.27~§35.31 — 생성 판 2 qg-gen-2 · 검증 판 2 qv-2 · 판정 축 판 2 qg-insp-2) 구현자 최소 시험.
계약 오라클·음성 대조 확장은 test-engineer 몫.

- 판 1 바이트(CR1): 규칙 판 파라미터를 주지 않은 run 의 qgen·qverify·qanswer·inspect 두 명령 content_id = 직전 소스(git archive 6ad1ba5) 값 · 음성 대조.
- 판 2 qgen: plan-span-1 다섯 사유 · 자기 문서 이름 조각·참조조문 인정 · 이름 구간 가린 답 노출 · 출처 표지 경로별 권한 · 잘림 → 생각 끔 재시도(형식 실패와 겹쳐도) ·
  형식 실패만이면 생각 켬 재시도 · 깔때기·청크 처지 · 판 1 고정 튜플 불변.
- 판 2 qverify: 자리 고르기 qv-pick-2 · meta.gen.pick · coverage 판 2 칸 · 0건 청크 두 분모 · 규칙 판 짝 검사.
- 판 2 시트·반입: 쌍·청크(두 세션)·하위 코드 결측 · ⓚ2 사실 목록 sha 대조(재판독 표시) · 판정자에게 보일 원문 지문 대조.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
import qg_compat_golden as QCG
import qgen_fx as Q
import qverify_fx as V
import self_fx as SX
from pmodel_respgen import _frame as F
from pmodel_respgen import insp as I
from pmodel_respgen import insp2 as I2
from pmodel_respgen import insprun as R
from pmodel_respgen import qgcheck as QC
from pmodel_respgen import qgforms as G
from pmodel_respgen import qgkey as QK
from pmodel_respgen import qgplan as P
from pmodel_respgen import qvleak as LK
from pmodel_respgen import qvrun as QR
from pmodel_respgen._vendor import manifest as M

SRC = Path(__file__).resolve().parents[1] / "src"
#: 직전 소스(git archive 6ad1ba5 — R-qg-crit 직전 HEAD 의 tools/respgen/src)로 잰 판 1 경로 content_id(qg_compat_golden.py --insp).
#: qgen·qverify·qanswer 여섯 쌍은 R-qg-insp 직전 골든(test_qg_inspect.QG_GOLDEN — 4c5a698)과도 같음. 2026-12-05 직전·새 소스 두 번 재어 같음
GOLDEN_V1 = {
    "cpt": {"insp_sheet": "merkle:sha256:68651612ad9fff9272ec4771119568cae2c7c640db79c48a7d33e6d69b87b4f6",
            "inspection": "merkle:sha256:ae54ba96acd577ba8b91b63f7ff821a41ad58d8c309e2cfeb4bafb46802a667a",
            "qg_report": "merkle:sha256:36cde7f84ca5ecb5571b687aaa1b9a3242e372881d6f2f73c24e8bafdf3b06e9",
            "qgen": "merkle:sha256:d56c149877137f8b4da1151eabf87adbbec87366cbf4fe88b002f02474829c5f",
            "qv_report": "merkle:sha256:0f69f89da7c32e203130d78c5c2d928ae5bf957e078ffd7ea8250bf8c381531f",
            "qverify": "merkle:sha256:3dccb4a8a24fa41dbb51ed48b80c02e3c707d5b550ab48a87a14756721302770"},
    "sft": {"insp_sheet": "merkle:sha256:b94d64ed5b5f792606ccdc318afddd070f3b546fd0b72ec33372c511b7269d4b",
            "inspection": "merkle:sha256:aae87e363858c2200b905473c50635925e99c827ff68fb3678afaf2af981f118",
            "qa_report": "merkle:sha256:af02c3dfeadb54071bcedee6a92c1a9094d7c7750f929e229b20698899bb5b8b",
            "qanswer": "merkle:sha256:9f411dc8a7b5cdaa44596120e50f857e208ab7deada03c1f135ef33c85afdbb3",
            "qg_report": "merkle:sha256:9e8968289592dc4b74c1f6797f81e70926231df7a0b2ed5992160d2cd021e51e",
            "qgen": "merkle:sha256:c0b1632fd8922798c95be8c12d7f5bca6adab04f34c4dca5f1cf5478aa225887",
            "qv_report": "merkle:sha256:cf6f58e3ef20e6d16f29e5a4e32c8b3a3574e6767c1c7818afc600ee69c1d8b3",
            "qverify": "merkle:sha256:00d508dd87b6ae230130fad89943e2f8ea94e689255ae050c43e5af761e2a0c6"},
}  # fmt: skip
CH2 = f"{Q.DOC}#kfx000001-00002"
CH3 = f"{Q.DOC}#kfx000001-00003"


@pytest.fixture(autouse=True)
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")


# ───────────────────────────── 판 1 바이트(CR1) ─────────────────────────────


def test_v1_constants_unchanged() -> None:
    """판 1 상수 다섯(PLAN_REASONS·QG_CHECK_IDS·QG_DROP_REASONS_V1·QV_DROP_REASONS_V1·RULES) 그대로 — 판 2 는 *_V2_ADD·RULES_V2 로만."""
    assert len(P.PLAN_REASONS) == 7 and "plan_span_not_in_chunk" not in P.PLAN_REASONS
    assert "qg.source_attributed" not in QC.QG_CHECK_IDS and len(QC.QG_CHECK_IDS) == 21
    assert QC.QG_DROP_REASONS_V1[-1] == "answer_failed" and len(QC.QG_DROP_REASONS_V1) == 40
    assert QR.QV_DROP_REASONS_V1 == (*QC.QG_DROP_REASONS_V1, "used_in_sft")
    assert G.RULES == (
        "qg-plan-1",
        "qg-assign-1",
        "qg-gen-1",
        "qg-key-1",
        "qg-shuffle-1",
        "qg-check-1",
    )
    assert G.RULES_V2 == (
        "qg-plan-1",
        "qg-assign-1",
        "qg-gen-2",
        "qg-key-1",
        "qg-shuffle-1",
        "qg-check-2",
        "qg-think-2",
        "plan-span-1",
    )
    assert P.plan_reasons(False) == P.PLAN_REASONS and QC.check_ids(False) == QC.QG_CHECK_IDS


def test_v1_golden_same_as_head(tmp_path: Path) -> None:
    """[compat] 증거 ⑪ — 규칙 판 파라미터 없는 run 의 qgen·qverify·qanswer·시트·반입 content_id = 직전 소스 값."""
    assert QCG.golden_qg(SRC, tmp_path / "g", insp=True) == GOLDEN_V1


def test_v1_golden_negative_controls(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 ① 판 1 시트 지시서 한 줄 ② 판 1 후보 checks 칸 하나를 바꾸면 골든이 갈림(골든이 그 바이트를 실제로 잼)."""
    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "insp.py"
    t = f.read_text(encoding="utf-8")
    old = '"5. reason 은 한 문장'
    assert t.count(old) == 1
    f.write_text(t.replace(old, '"5. reason 은 짧은 한 문장'), encoding="utf-8")
    f = src / "pmodel_respgen" / "qgcheck.py"
    t = f.read_text(encoding="utf-8")
    old = '    "qg.scenario_decides",\n)\n#: 검사 id → 탈락 사유'
    assert t.count(old) == 1
    f.write_text(
        t.replace(
            old, '    "qg.scenario_decides",\n    "qg.extra_probe",\n)\n#: 검사 id → 탈락 사유'
        ),
        encoding="utf-8",
    )
    got = QCG.golden_qg(src, tmp_path / "g", insp=True)
    assert got["cpt"]["qgen"] != GOLDEN_V1["cpt"]["qgen"]
    assert got["cpt"]["insp_sheet"] != GOLDEN_V1["cpt"]["insp_sheet"]


def test_rule_params_absent_from_body() -> None:
    """규칙 판 파라미터를 주지 않으면 resolved params 본문에 칸이 없음(판 1 바이트) · 주면 있음."""
    from pmodel_respgen.params import InspectImportParams, body_params

    p = InspectImportParams.model_validate({"sheet": {"ref": "x", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"},
                                            "judgements": [{"path": "work/a.json", "sha256": "0" * 64}]})  # fmt: skip
    assert "axes_rule" not in body_params(p)
    p2 = p.model_copy(update={"axes_rule": "qg-insp-2"})
    assert body_params(p2)["axes_rule"] == "qg-insp-2" and p2.v2


# ───────────────────────────── 판 2 qgen(단위) ─────────────────────────────


def _chunk(text: str, *, src: dict[str, Any] | None = None, stratum: str = "kci") -> P.Chunk:
    row = Q.chunk_row(1, text, 0, stratum=stratum)
    if src is not None:
        row["metadata"]["src"] = src
    return P.make_chunk(row, None)


def _plan(ch: P.Chunk, facts: list[dict[str, Any]]) -> list[P.Fact]:
    return P.check_plan(ch, [], {"facts": facts}, 6, v2=True)


def test_plan_span_five_reasons_and_ok() -> None:
    text = "연구자는 신고 의무를 강화하여야 한다고 본다. 다만 경미한 경우에는 예외로 본다. 반복 구절 반복 구절."
    ch = _chunk(text)
    base = {
        "cand": None,
        "kind": "claim",
        "scope": "다만 경미한 경우에는",
        "modality": "",
        "k_point": "x",
        "a_point": "",
    }
    fs = _plan(ch, [
        {**base, "answer_quote": "신고 의무를 강화"},           # 통과(scope 는 다른 문장)
        {**base, "answer_quote": "없는 구절이다"},               # ⓐ 없음
        {**base, "answer_quote": "반복 구절"},                   # ⓐ 두 번
        {**base, "answer_quote": "연" },                         # ⓑ 길이 < 2
        {**base, "answer_quote": "예외로 본다. 반복"},           # ⓒ 문장 넘음(「다만」 문장은 앞 문장에 붙으므로 셋째 문장으로)
        {**base, "answer_quote": "경미한 경우에는"},             # ⓓ scope 와 겹침
        {**base, "answer_quote": "신고 의무를 강화"},           # ⓔ 같은 구간
    ])  # fmt: skip
    got = [(f.status, f.reason) for f in fs]
    assert got == [("kept", None), ("dropped", "plan_span_not_in_chunk"), ("dropped", "plan_span_not_unique"), ("dropped", "plan_span_too_long"),
                   ("dropped", "plan_span_cross_sentence"), ("dropped", "plan_span_in_scope"), ("dropped", "plan_duplicate_span")]  # fmt: skip
    f0 = fs[0]
    assert f0.plan_span and f0.row()["cand"] == {
        "n": None,
        "kind": "plan_span",
        "start": f0.cand.start,
        "end": f0.cand.end,
    }
    assert (
        text[f0.cand.start : f0.cand.end] == "신고 의무를 강화"
        and f0.row()["answer_quote"] == "신고 의무를 강화"
    )
    # plan_span → CPT span_q 만(값 바꿈 꼴 없음)
    assert QK.code_key("span_q", ch, f0, None) == ((f0.cand.start, f0.cand.end), None, [])  # type: ignore[arg-type]
    assert QK.code_key("tf_fix", ch, f0, None) is None  # type: ignore[arg-type]
    # 판 1 은 answer_quote 를 읽지 않고 claim 은 모르는 종류
    v1 = P.check_plan(ch, [], {"facts": [{**base, "answer_quote": "신고 의무를 강화"}]}, 6)
    assert v1[0].reason == "plan_kind_unknown" and not v1[0].answer_quote
    assert P.empty_reason_of({"facts": [], "empty_reason": "method"}) == "method"
    assert P.empty_reason_of({"facts": [], "empty_reason": "nope"}) is None


def _slot(ch: P.Chunk, kind: str, form: str = "span_q", ps: bool = True) -> QK.Slot:
    text = ch.text
    a = text.index("신고 기한")
    cand = P.CodeCand(0 if ps else 1, "plan_span" if ps else "definition", a, a + 5, 0, len(text))
    fact = P.Fact("f", ch.id, 0, kind, cand, "", None, "", "", "", (0, len(text)))
    return QK.Slot("cpt", form, ch, fact, "k", (a, a + 5), (0, len(text)))


def _gen(q: str) -> QC.Gen:
    raw = json.dumps({"question": q}, ensure_ascii=False)
    return QC.Gen(raw, None, False, 10, QC.parse_fields("question", raw))


def test_check2_names_answer_mask_and_source_attributed() -> None:
    src = {
        "법령명_한글": "가상경찰관운영규칙",
        "법원명": "대법원",
        "참조조문": "가상경찰관운영규칙 제9조",
    }
    ch = _chunk("신고 기한은 7일로 한다.", src=src)
    sl = _slot(ch, "holding")
    # 자기 문서 이름 조각(「운영규칙」)·참조조문(제9조) → 새 개체 아님 · 다른 문서 이름은 판 1 그대로 새 개체
    notes: dict[str, bool] = {}
    r = QC.run_checks(
        sl,
        _gen("대법원 판결에 따르면 운영규칙 제9조의 신고 기한은 며칠입니까?"),
        max_new=100,
        held=False,
        v2=True,
        notes=notes,
    )
    assert r["qg.no_new_entities"] == "pass" and notes == {"name_fragment": True, "article": True}
    assert (
        QC.run_checks(
            sl,
            _gen("대법원 판결에 따르면 운영규칙 제9조의 신고 기한은 며칠입니까?"),
            max_new=100,
            held=False,
        )["qg.no_new_entities"]
        == "fail"
    )
    r = QC.run_checks(
        sl,
        _gen("대법원 판결에 따르면 다른가상법의 신고 기한은 며칠입니까?"),
        max_new=100,
        held=False,
        v2=True,
    )
    assert r["qg.no_new_entities"] == "fail"
    # 출처 표지 — holding: 법원 이름 + 판결 표지
    assert r["qg.source_attributed"] == "pass"
    r = QC.run_checks(
        sl, _gen("가상경찰관운영규칙의 신고 기한은 며칠입니까?"), max_new=100, held=False, v2=True
    )
    assert r["qg.source_attributed"] == "fail"
    assert "qg.source_attributed" in QC.drops(
        r, mode="cpt", report_only=[], v2=True, plan_span=True
    )
    assert "qg.source_attributed" not in QC.drops(
        r, mode="cpt", report_only=[], v2=True, plan_span=False
    )
    assert QC.report_hits(r, [], v2=True, plan_span=False) == ["qg.source_attributed"]
    # claim — 출처 표지 닫힌 목록
    slc = _slot(ch, "claim")
    assert (
        QC.run_checks(
            slc,
            _gen("가상 신고에 관한 연구는 신고 기한을 며칠로 봅니까?"),
            max_new=100,
            held=False,
            v2=True,
        )["qg.source_attributed"]
        == "pass"
    )
    assert (
        QC.run_checks(
            slc,
            _gen("가상경찰관운영규칙에서 신고 기한은 며칠입니까?"),
            max_new=100,
            held=False,
            v2=True,
        )["qg.source_attributed"]
        == "fail"
    )
    # 판 1 checks 칸 집합에는 출처 표지가 없음
    assert "qg.source_attributed" not in QC.run_checks(
        sl, _gen("신고 기한은 며칠입니까?"), max_new=100, held=False
    )


def test_answer_inside_formal_name_masked() -> None:
    """정답이 정식 명칭 안에만 나오면 판 2 는 통과(판 1 은 실패) — 자리 고르기에서는 답 노출로 셈(qverify)."""
    src = {"행정규칙명": "경찰관 신고 기한 운영규칙"}
    ch = _chunk("신고 기한은 7일로 한다.", src=src)
    sl = _slot(ch, "definition", ps=False)
    q = "「경찰관 신고 기한 운영규칙」에서 정한 것은 무엇입니까?"
    assert (
        QC.run_checks(sl, _gen(q), max_new=100, held=False)["qg.answer_not_in_question"] == "fail"
    )
    notes: dict[str, bool] = {}
    assert (
        QC.run_checks(sl, _gen(q), max_new=100, held=False, v2=True, notes=notes)[
            "qg.answer_not_in_question"
        ]
        == "pass"
    )
    assert notes.get("answer_masked") is True
    assert QR.exposure_of({"form": "span_q", "answer": {"text": "신고 기한"}, "question": q}) == 1.0


def test_pick2_order_exposure_second() -> None:
    """qv-pick-2 — 정답 확정성 → 답 비노출 → id. 앵커가 보기·진술에 들어가는 꼴은 None(순위에 쓰지 않음)."""
    rec = {
        "form": "value_q",
        "answer": {"text": "30일 이내"},
        "question": "가상등록법상 30일 이내 기간은?",
    }
    assert QR.exposure_of(rec) == 1.0
    assert QR.exposure_of({**rec, "question": "가상등록법상 등록 기간은?"}) == 0.0
    assert QR.exposure_of({**rec, "form": "tf_fix"}) is None


# ───────────────────────────── 판 2 qgen·qverify(종단 — 가짜 엔진·끝점) ─────────────────────────────


def _rows() -> list[dict[str, Any]]:
    s2 = len(Q.CH1) + 1
    s3 = s2 + len(Q.CH2) + 1
    return [
        Q.chunk_row(1, Q.CH1, 0),
        Q.chunk_row(2, Q.CH2, s2),
        Q.chunk_row(3, Q.CH3, s3, stratum="kci"),
    ]


def _qgen_v2(tmp: Path, faults: dict[str, Any]) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    out = tmp / "out"
    out.mkdir(parents=True)
    qp = Q.world(out, mode="cpt", gen_rule="qg-gen-2", rows=_rows())
    qp["profile"]["forms"]["kci"] = ["span_q", "tf_fix", "reverse_q"]
    code, st, log = Q.run(qp, out, tmp / "qg", env=Q.faults(faults))
    assert code == 0, log[-3000:]
    return out, qp, Q.read(out, st) | {"status": st}


PLAN3 = {"facts": [{"cand": None, "answer_quote": "신청서를 내야 한다", "kind": "claim", "scope": "제2조에 따른 등록을 하려는 사람은",
                    "modality": "", "k_point": "신청 의무", "a_point": ""}]}  # fmt: skip


def test_qgen_v2_think_off_retry_plan_span_and_funnel(tmp_path: Path) -> None:
    """계획 잘림(형식 실패와 겹침) → 생각 끔 재시도 · 생성 형식 실패(잘림 아님) → 생각 켬 재시도 · plan_span 후보의 출처 표지 탈락 · 깔때기·청크 처지."""
    cand0 = f"gen:qg:cpt:span_q:{CH3}@51-61~0#1"
    faults = {
        f"plan:{CH2}#1": {"text": '{"facts": [', "truncated": True},
        f"plan:{CH3}#1": {"text": json.dumps(PLAN3, ensure_ascii=False)},
        cand0: "bad_json",
    }
    out, _qp, qg = _qgen_v2(tmp_path, faults)
    h = qg["header"]
    assert h["rule_versions"] == {r: r for r in G.RULES_V2}
    assert set(h["counts"]["facts_dropped"]) == set(P.PLAN_REASONS + P.PLAN_REASONS_V2_ADD)
    calls = {r["id"]: r for r in qg["calls"]}
    assert (
        calls[f"plan:{CH2}#2"]["think_mode"] == "off_retry"
        and calls[f"plan:{CH2}#2"]["think"] is None
    )
    assert (
        calls[cand0.replace("#1", "#2")]["think_mode"] == "on"
    )  # 형식 실패만 — 판 1 그대로 생각 켬
    assert all("think_mode" in r for r in qg["calls"])
    assert h["chunk_status"][CH2]["plan_think"] == "off_retry"
    fu = h["funnel"]
    assert fu["retry_think_off"] == {"plan": 1, "gen": 0, "json_ok_plan": 1, "json_ok_gen": 0}
    assert fu["facts"]["plan_span"]["ok"] == 1 and fu["facts"]["by_kind"]["claim"] == 1
    sp = [c for c in qg["cands"] if c["unit"]["chunk_id"] == CH3]
    assert sp and all(c["checks"]["qg.source_attributed"] in ("pass", "fail") for c in sp)
    assert (
        fu["source_attributed"]["plan_span"]["dropped"]
        == sum(1 for c in sp if c.get("reason") == "qg.source_attributed")
        >= 1
    )
    assert all(set(c["checks"]) == set(QC.check_ids(True)) for c in qg["cands"])
    assert all(
        c["gen"]["prompt"]["id"].startswith("QG_PROMPT_V2:")
        and c["gen"]["think"] in ("on", "off_retry")
        for c in qg["cands"]
    )
    # 다시 돌려도 같은 열쇠(캐시) — 사후 검사 qg.recheck 는 실행 안에서 통과(code 0)
    ms = json.loads((qg["dir"] / "measures.json").read_text())
    assert ms["respgen.qgen.counts"]["funnel"] == fu


def test_qgen_v2_gen_truncated_and_form_fail_overlap_think_off(tmp_path: Path) -> None:
    """생성 첫 호출이 잘림 + 형식 실패(잘린 JSON) → 재시도는 생각 끔(잘림 우선) · 보이는 JSON 상한 = think_max_new."""
    first = f"gen:qg:cpt:value_q:{Q.DOC}#kfx000001-00001@*~0#1"
    out, _qp, qg = _qgen_v2(tmp_path, {first: {"text": '{"question": "가상', "truncated": True}})
    offs = [r for r in qg["calls"] if r.get("think_mode") == "off_retry"]
    assert offs and all(r["kind"] == "gen" and r["attempt"] == 2 for r in offs)
    assert qg["header"]["funnel"]["retry_think_off"]["gen"] == len(offs)


def test_qverify_v2_pick_coverage_and_rule_pair(tmp_path: Path) -> None:
    out, qp, qg = _qgen_v2(tmp_path, {f"plan:{CH2}#1": {"text": '{"facts": [', "truncated": True}})
    vp = V.world(out, qp, qg, mode="cpt", verify_rule="qv-2")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, sv, log = V.run(vp, out, tmp_path / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]
    d = out / sv["qverify"]
    hdr = json.loads((d / "qverify.json").read_text())
    assert hdr["rule_versions"] == QR.RULE_VERSIONS_V2
    recs = list(F.iter_shards(d / "records"))
    assert all(r["meta"]["gen"]["pick"]["rule"] == "qv-pick-2" for r in recs)
    cov = json.loads((d / "measures.json").read_text())["respgen.qverify.coverage"]
    assert cov["rule"] == "qv-cov-2" and set(cov) >= {
        "facts_planned",
        "facts_touched",
        "touched_share",
        "forms_per_fact",
        "by_source",
        "accepted_from_think_off",
        "zero_chunks",
    }
    assert sum(v["facts_planned"] for v in cov["by_source"].values()) == cov["facts_planned"]
    assert cov["accepted_from_think_off"]["plan"] == sum(
        1 for r in recs if r["meta"]["gen"]["unit_id"] == CH2
    )
    z = cov["zero_chunks"]
    assert (
        z["main"]["denominator"] == 3
        and z["aux"]["denominator"]
        == json.loads((d / "measures.json").read_text())["respgen.qverify.yield"]["per_chunk"][
            "chunks"
        ]
    )
    # 규칙 판 짝 — 판 2 후보를 판 1 검증으로 걸면 시작 전 검사가 막음
    vp1 = V.world(out, qp, qg, mode="cpt")
    code, _st, _log = V.run(vp1, out, tmp_path / "qv1", extra=("--precheck-only",))
    pre = json.loads((tmp_path / "qv1" / "precheck.json").read_text())
    assert code != 0 and "inputs.cands_rule" in {x["item"] for x in pre["failures"]}


# ───────────────────────────── 판 2 시트·반입 ─────────────────────────────


def test_sheet_v2_chunk_leak_excluded() -> None:
    """판정자에게 보일 청크 원문이 지문에 걸리면(줄 하나라도) 그 청크를 쓰는 문항·청크 단위를 시트에서 뺌 — 원천별 수만(설계 리뷰 022354Z ②)."""
    chunks = {
        "ch1": "가상 근무 규정 본문이다.\n유출된 평가 문항 줄\n제3조 신고 기한은 7일로 한다.",
        "ch2": "가상 보존 규정이다. 보존 기간은 3년으로 한다.",
    }

    def cand(i: int, ch: str) -> dict[str, Any]:
        cid = f"qg:cpt:value_q:{ch}@{i}-{i + 1}~0"
        return {"id": cid, "mode": "cpt", "slot_id": cid[:-2], "form": "value_q", "key_kind": "code", "fact_id": f"{ch}#f{i:02d}",
                "unit": {"chunk_id": ch, "chunk_sha256": "0" * 64, "source": "law", "source_doc_id": "d1", "unit_key": "제3조"},
                "question": f"가상 규정 항목 {i} 의 기한은?", "answer": {"text": "7일", "start": 0, "end": 2, "sentence": {"text": "7일", "start": 0, "end": 2}},
                "evidence_attached": [], "tags": [], "checks": {}, "status": "candidate"}  # fmt: skip

    cs = [cand(i, "ch1") for i in range(3)] + [cand(10 + i, "ch2") for i in range(3)]
    recs = [{"id": c["id"], "messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}],
             "meta": {"qgen": {"verify": {"blind": [{"seed": 1, "answer": "7일", "match": True}], "axes": {}, "outcome": "pass"}}}} for c in cs]  # fmt: skip
    S = I.SheetInputs(mode="cpt", seed=1, accepted_share=0.2, dropped_share=0.1, min_per_stratum=5, repeat_share=0.3, strata_by="source",
                      records=recs, outcomes=[{"id": c["id"], "status": "pass", "tags": []} for c in cs], cands=cs, chunks=chunks, evidence={},
                      leak_hit=lambda q, _o: ("exact", "sealed_418") if "유출된 평가" in q else None,
                      compare_text=lambda q, o: (q, tuple(o)) if q.strip() else None)  # fmt: skip
    b = I2.build_sheet(
        S,
        {
            "ch1": {"status": "planned", "source": "law"},
            "ch2": {"status": "planned", "source": "law"},
        },
        {"ch1": "law", "ch2": "law"},
    )
    keys = b["key"]["items"]
    assert all(
        k.get("id", "").split("@")[0].endswith("ch2") or k["kind"] == "chunk"
        for k in keys
        if k["kind"] == "verify"
    )
    assert {k["id"] for k in keys if k["kind"] == "chunk"} == {"ch2"}
    assert b["sheet"]["not_sampled"]["chunk_leak"]["by_source"] == {
        "law": {"exact": 4}
    }  # 문항 셋 + 청크 층 하나
    assert all("유출된 평가" not in t for t in b["sessions"].values())
    assert b["sheet"]["rule"] == "qg-insp-2"


def test_sheet_import_v2_end_to_end(tmp_path: Path) -> None:
    """판 2 시트(쌍·청크 두 세션) → 가짜 판정(하위 코드 하나 빠짐 · ⓚ2 하나 sha 어긋남) → 반입 판 2 칸 · 사후 검사 · 규칙 짝."""
    out, qp, qg = _qgen_v2(
        tmp_path, {f"plan:{CH3}#1": {"text": json.dumps(PLAN3, ensure_ascii=False)}}
    )
    vp = V.world(out, qp, qg, mode="cpt", verify_rule="qv-2")
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, sv, log = V.run(vp, out, tmp_path / "qv", env=V.env(srv.port))
    assert code == 0, log[-3000:]

    def ref(rel: str) -> dict[str, str]:
        return {
            "ref": "x",
            "content_id": M.read_manifest(out / rel)["content_id"],
            "path": "<output>/" + rel,
        }

    sp = {"target": ref(sv["qverify"]), "verify_report": ref(sv["qv_report"]), "cands": vp["cands"], "chunks": vp["chunks"], "leak_list": vp["leak_list"],
          "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5, "repeat_share": 0.3, "strata_by": "source", "axes_rule": "qg-insp-2"}  # fmt: skip
    code, ss, log = SX.run("inspect-sheet", sp, out, tmp_path / "sh", env={LK.FAKE_NDB_ENV: "1"})
    assert code == 0, log[-3000:]
    sdir = out / ss["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    kinds = {s["kind"] for s in sh["sessions"]}
    assert {"verify", "pair", "chunk_facts", "chunk_map"} <= kinds
    assert all(s["facts_sessions"] for s in sh["sessions"] if s["kind"] == "chunk_map")
    k1 = [s for s in sh["sessions"] if s["kind"] == "chunk_facts"]
    k1_brief = (sdir / "sessions" / f"{k1[0]['session']}.md").read_text()
    assert "채택 문항" not in k1_brief  # ⓚ1 은 청크 글만
    inputs = {r["insp_id"]: r for r in F.iter_shards(sdir / "inputs")}
    run_dir = tmp_path / "imp"
    jdir = run_dir / "work" / "inspect"
    jdir.mkdir(parents=True)
    files: list[dict[str, str]] = []
    k1sha: dict[str, tuple[str, int]] = {}

    def write(sid: str, items: list[dict[str, Any]]) -> str:
        fp = jdir / f"{sid}.json"
        fp.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
        sha = hashlib.sha256(fp.read_bytes()).hexdigest()
        files.append({"path": fp.relative_to(run_dir).as_posix(), "sha256": sha})
        return sha

    first_item = next(i for s in sh["sessions"] if s["kind"] == "verify" for i in s["items"])
    for s in sh["sessions"]:
        k = s["kind"]
        if k == "chunk_map":
            continue
        items = []
        for i in s["items"]:
            inp = inputs[i]
            if k == "verify":
                ax = sh["axes"][k]
                rows = [{"axis": a, "label": "fail" if (a == "language" and i == first_item) else "pass", "quote": inp["evidence"][:12],
                         "reason": "서술어가 빠졌다" if (a == "language" and i == first_item) else "원문과 같다"} for a in ax["judged"] + ax["report_only"]]  # fmt: skip
                items.append(
                    {"insp_id": i, "session": s["session"], "read": s["read"], "axes": rows}
                )
            elif k == "pair":
                items.append({"insp_id": i, "session": s["session"], "read": "first", "class": "distinct_cue",
                              "quote_a": inp["a"]["rendered"][:8], "quote_b": inp["b"]["rendered"][:8], "reason": "다른 단서다"})  # fmt: skip
            else:
                ls = [x for x in inp["evidence"].split("\n") if len(x.strip()) > 10][:2]
                items.append(
                    {
                        "insp_id": i,
                        "session": s["session"],
                        "read": "first",
                        "facts": [
                            {"no": n, "quote": x[:15], "kind": "period"}
                            for n, x in enumerate(ls, 1)
                        ],
                    }
                )
        sha = write(s["session"], items)
        if k == "chunk_facts":
            for it in items:
                k1sha[it["insp_id"]] = (sha, len(it["facts"]))
    bad_chunk = sorted(k1sha)[0]
    for s in sh["sessions"]:
        if s["kind"] != "chunk_map":
            continue
        items = [{"insp_id": i, "session": s["session"], "read": "map",
                  "facts_file": {"path": "work/inspect/x/s.json", "sha256": "0" * 64 if i == bad_chunk else k1sha[i][0]}, "n_facts": k1sha[i][1],
                  "map": [{"item": n, "fact_no": 1 if k1sha[i][1] else "none"} for n in range(1, len(inputs[i]["items"]) + 1)]} for i in s["items"]]  # fmt: skip
        write(s["session"], items)
    ip = {"sheet": ref(ss["insp_sheet"]), "judgements": files, "axes_rule": "qg-insp-2"}
    code, si, log = SX.run("inspect-import", ip, out, run_dir)
    assert code == 0, log[-3000:]
    idir = out / si["inspection"]
    doc = json.loads((idir / "inspection.json").read_text())
    assert (
        doc["rule"] == "qg-insp-2" and doc["lang_codes"]["missing"] >= 1
    )  # 코드 없는 language fail = 형식 결측
    assert doc["map_reread"]["chunks"] == [bad_chunk]
    assert doc["pairs"]["dedup"]["distinct_cue"] + doc["pairs"]["same_fact"]["distinct_cue"] >= 1
    assert doc["coverage"]["all"]["chunks_missing"] >= 1 and doc["probes"] is None
    assert R.inspection_postcheck_dir(idir, out) == []
    # 판 1 반입으로 판 2 시트를 걸면 시작 전 검사가 막음
    ip1 = {"sheet": ip["sheet"], "judgements": files}
    code, _st, _log = SX.run("inspect-import", ip1, out, run_dir, extra=("--precheck-only",))
    pre = json.loads((run_dir / "precheck.json").read_text())
    assert code != 0 and "insp.rule_match" in {x["item"] for x in pre["failures"]}
