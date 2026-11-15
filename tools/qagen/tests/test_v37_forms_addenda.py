# SPDX-License-Identifier: Apache-2.0
"""D2-0496 최소 자기 시험 — (가) 참거짓(truefalse) 꼴을 설정에서 뺌 (나) 법령·행정규칙 부칙 조각 제외(`exclude_addenda`, 기본 켜짐).
계약·골든·음성 대조의 넓은 시험은 test-engineer 몫 — 여기는 구현자가 동작을 고정하는 최소분."""

from __future__ import annotations

from pathlib import Path

import qagen_testlib as T
import yaml
from pmodel_qagen import params as P
from pmodel_qagen import units as U
from test_generate import (
    chunks_of_lines,
    go,
    measures,
    postcheck_all,
    slots_of,
)

LAW_SRC = {"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"}
VALUE_FORMS = {"law": ["value_question"], "admrule": ["value_question"]}


def _rows():
    kw = {"source": "law", "stratum": "law", "src": LAW_SRC}
    ad = {"source": "admrul", "stratum": "admrule"}
    return [
        T.chunk_row("law-main", 1, T.LAW_TEXT, kind="law", **kw),
        T.chunk_row("law-add", 1, T.LAW_TEXT, kind="law_addenda", **kw),  # 같은 글 — 표지만 부칙
        T.chunk_row("adm-main", 1, T.LAW_TEXT, kind="admrule", **ad),
        T.chunk_row("adm-add", 1, T.LAW_TEXT, kind="admrul_addenda", **ad),
        T.chunk_row("prec-1", 1, T.PREC_TEXT),
    ]


def _status(out):
    return {
        ln["unit_id"].split("#")[0]: (ln["status"], ln["reasons"]) for ln in chunks_of_lines(out)
    }


def test_exclude_addenda_defaults_on_and_is_a_run_side_param():
    assert P.QagenParams.model_fields["exclude_addenda"].default is True
    assert P.KEY_SIDE["exclude_addenda"] == "run"


def test_is_addenda_marks_only_the_two_addenda_doc_kinds():
    def mk(k):
        return {"metadata": {"doc_kind": k}}

    assert U.is_addenda(mk("law_addenda")) and U.is_addenda(mk("admrul_addenda"))
    # 음성 대조 — 별표·본칙·표지 없음은 부칙이 아님(별표는 이 결정 범위 밖)
    assert not any(
        U.is_addenda(r)
        for r in (mk("law"), mk("law_annex"), mk("admrul_annex"), mk("admrule"), {"metadata": {}})
    )


def test_addenda_chunks_are_skipped_and_main_text_stays(tmp_path):
    out, rc, _, log, _ = go(tmp_path, rows=_rows(), forms=VALUE_FORMS)
    assert rc == 0, log
    st = _status(out)
    assert st["law-add"] == ("skipped", ["addenda"])
    assert st["adm-add"] == ("skipped", ["addenda"])
    # 음성 대조 — 같은 글의 본칙은 그대로 자리가 됨(표지만 다름)
    assert st["law-main"][0] != "skipped" and st["adm-main"][0] != "skipped"
    owners = {s["chunk_id"].split("#")[0] for s in slots_of(out)}
    assert {"law-main", "adm-main"} <= owners and not {"law-add", "adm-add"} & owners
    ms = measures(out)
    assert ms["qagen.excluded_addenda"] == {
        "enabled": True,
        "chunks": 2,
        "by_stratum": {"admrule": 1, "law": 1},
        "present_in_input": 2,
    }
    assert ms["qagen.chunk_ledger"]["dropped"]["skipped_addenda"] == 2
    assert ms["qagen.status"]["skipped"]["addenda"] == 2
    assert postcheck_all(out) == ([], [])  # postcheck 가 같은 규칙으로 다시 셈


def test_exclude_addenda_off_keeps_addenda_and_still_counts_them(tmp_path):
    out, rc, _, log, _ = go(tmp_path, rows=_rows(), forms=VALUE_FORMS, exclude_addenda=False)
    assert rc == 0, log
    st = _status(out)
    assert st["law-add"][0] != "skipped" and st["adm-add"][0] != "skipped"
    owners = {s["chunk_id"].split("#")[0] for s in slots_of(out)}
    assert {"law-add", "adm-add"} <= owners
    # 끈 경우에도 입력의 부칙 수는 셈 — 「없음」(0) 과 「안 쟀음」을 가름
    assert measures(out)["qagen.excluded_addenda"] == {
        "enabled": False,
        "chunks": 0,
        "by_stratum": {},
        "present_in_input": 2,
    }
    assert postcheck_all(out) == ([], [])


def test_forms_without_truefalse_make_no_truefalse_slot(tmp_path):
    forms = {
        "law": ["value_question", "reverse_question", "application"],
        "admrule": ["value_question", "reverse_question", "application"],
        "precedent": ["span_question", "reverse_question", "application"],
    }
    out, rc, _, log, _ = go(tmp_path / "a", rows=_rows(), forms=forms, forms_per_span=2)
    assert rc == 0, log
    got = {s["form"] for s in slots_of(out)}
    assert got and "truefalse" not in got, got
    assert measures(out)["qagen.truth_balance"] == {"true": 0, "false": 0}
    # 음성 대조 — 판례 꼴에 truefalse 를 넣으면 그 꼴 자리가 생김(코드는 여전히 지원)
    out2, rc2, _, log2, _ = go(
        tmp_path / "b", rows=_rows(), forms={"precedent": ["truefalse"]}, forms_per_span=1
    )
    assert rc2 == 0, log2
    assert "truefalse" in {s["form"] for s in slots_of(out2)}


def test_config_has_no_truefalse_and_addenda_excluded():
    cfg = yaml.safe_load(
        (Path(__file__).resolve().parents[3] / "recipes/police/config/qagen.yaml").read_text()
    )["qagen"]
    assert cfg["exclude_addenda"] is True
    assert set(cfg["forms"]) == set(P.STRATA)
    for stratum, forms in cfg["forms"].items():
        assert forms and "truefalse" not in forms, stratum
        assert set(forms) <= set(P.FORMS)
