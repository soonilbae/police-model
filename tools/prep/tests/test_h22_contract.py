# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 독립 시험의 늦은 import와 음성 대조 증거 출력
"""H22 계약에서 먼저 설계한 독립 시험. 합성 본문만 고정한다."""

from __future__ import annotations

import copy
import hashlib

import prep_v2_world as W
import pytest
from pmodel_derive import prepview as DV
from pmodel_mix import prepview as MV
from pmodel_prep import checks
from pmodel_prep import docclean as DC
from pmodel_prep import pages as P
from pmodel_prep.params import PageJoin
from test_prep_v2_dev import _cx

OUTCOMES = {
    "html_gfm",
    "single_cell_unwrapped",
    "nested_flattened",
    "nested_excluded",
    "form_table",
    "box_gfm",
    "box_flattened",
    "box_kept",
}


def rules():
    return W.cfg("table_rules")


def run_with(policy=None):
    r = rules()
    if policy is not None:
        r["cpt_by_outcome"] = policy
    return _cx({"edition": "processed"}, table_rules=r)[0]


def cleaned(text, policy=None):
    return DC.process(W.text_doc("synthetic:h22", text), run_with(policy))


def excluded(out):
    return [(s[0], s[1]) for s in out.attrs.get("table_cpt_excluded", [])]


def test_table_policy_complete_and_result_only():
    p = rules()["cpt_by_outcome"]
    assert set(p) == OUTCOMES
    assert {k for k, v in p.items() if v == "keep"} == {"html_gfm", "box_gfm", "form_table"}
    assert set(p.values()) == {"keep", "exclude"}


@pytest.mark.parametrize("mutation", ["missing", "unknown", "bad_action"])
def test_table_invalid_policy_rejected_before_output(mutation):
    r = rules()
    p = r["cpt_by_outcome"]
    if mutation == "missing":
        p.pop("html_gfm")
    elif mutation == "unknown":
        p["fictional_source"] = "keep"
    else:
        p["html_gfm"] = "sometimes"
    params, failures = checks.validate(
        "clean", W.clean_raw({"edition": "processed"}, table_rules=r)
    )
    assert params is None and failures


def test_single_cell_retained_for_eval_but_excluded_from_train_and_coordinates():
    out = cleaned("Ａ 앞\n\n<table><tr><td>■ 가상 한칸</td></tr></table>\n\nＢ 뒤")
    text = out.rec["text"]
    assert "가상 한칸" in text and "앞" in text and "뒤" in text
    spans = excluded(out)
    assert spans and any("가상 한칸" in text[a:b] for a, b in spans)
    for view in (MV, DV):
        assert "table_cpt_excluded" in view.DROP_ATTRS
        train = view.cut_spans(text, spans)
        assert "가상 한칸" not in train and "앞" in train and "뒤" in train
    assert all(0 <= a < b <= len(text) for a, b in spans)


def test_gfm_and_form_grid_kept_but_failed_table_cut_only():
    good = "<table><tr><th>항목</th><th>수치</th></tr><tr><td>가상격자</td><td>7</td></tr></table>"
    bad = "<table><tr><td>가상실패칸</td></tr></table>"
    form = "<table>" + ("<tr>" + "<td></td>" * 4 + "<td>서식값</td></tr>") * 2 + "</table>"
    out = cleaned("■ 시작\n\n" + good + "\n\n" + bad + "\n\n" + form + "\n\n끝")
    text = out.rec["text"]
    train = MV.cut_spans(text, excluded(out))
    assert "| 항목 | 수치 |" in train and "가상격자" in train and "서식값" in train
    assert "가상실패칸" in text and "가상실패칸" not in train
    assert "시작" in train and "끝" in train


def test_single_cell_policy_can_be_explicitly_enabled():
    policy = copy.deepcopy(rules()["cpt_by_outcome"])
    policy["single_cell_unwrapped"] = "keep"
    out = cleaned("<table><tr><td>실험한칸</td></tr></table>", policy)
    assert "실험한칸" in out.rec["text"] and not excluded(out)


def test_absent_table_policy_retains_legacy_output():
    legacy_rules = rules()
    legacy_rules.pop("cpt_by_outcome")
    run = _cx({"edition": "processed"}, table_rules=legacy_rules)[0]
    out = DC.process(
        W.text_doc("synthetic:legacy", "<table><tr><td>기존한칸</td></tr></table>"), run
    )
    assert out.rec["text"] == "기존한칸"
    assert "table_cpt_excluded" not in out.attrs


def test_negative_wrong_table_policy_is_detected():
    policy = copy.deepcopy(rules()["cpt_by_outcome"])
    policy["single_cell_unwrapped"] = "keep"
    out = cleaned("<table><tr><td>가상손실</td></tr></table>", policy)
    with pytest.raises(AssertionError) as caught:
        assert excluded(out), "잘못된 keep 정책이 CPT 제외 기준을 위반함"
    print("negative_table_keep: AssertionError detected", type(caught.value).__name__)


def join_policy(path, body):
    path.write_bytes(body)
    p = W.cfg("page_join")
    p["dictionary"] = {"path": str(path), "sha256": "sha256:" + hashlib.sha256(body).hexdigest()}
    return PageJoin.model_validate(p)


def test_join_dictionary_hash_mismatch_and_missing_fail(tmp_path):
    from pmodel_prep import pagejoin as J

    pol = join_policy(tmp_path / "words.tsv", b"# total_tokens=100000\n")
    (tmp_path / "words.tsv").write_bytes(b"# total_tokens=100001\n")
    with pytest.raises(ValueError):
        J.load_dictionary(pol.dictionary, W.REPO)
    (tmp_path / "words.tsv").unlink()
    with pytest.raises((ValueError, OSError)):
        J.load_dictionary(pol.dictionary, W.REPO)


@pytest.mark.parametrize(
    "body",
    [
        "# total_tokens=100\n가나다\t7\n가나다\t7\n",
        "# total_tokens=100\n나다라\t7\n가나다\t7\n",
        "# total_tokens=100\n가나다\t-1\n",
        "# total_tokens=100\n가\t7\n",
        "# total_tokens=100\nlatin\t7\n",
        "가나다\t7\n",
    ],
)
def test_join_dictionary_malformed_rejected(tmp_path, body):
    from pmodel_prep import pagejoin as J

    p = join_policy(tmp_path / "bad.tsv", body.encode())
    with pytest.raises(ValueError):
        J.load_dictionary(p.dictionary, W.REPO)


def synthetic_dictionary(tmp_path):
    from pmodel_prep import pagejoin as J

    body = "# total_tokens=1000000\n가상\t1\n가상낱말\t100\n낱말\t1\n".encode()
    pol = join_policy(tmp_path / "words.tsv", body)
    return pol, J.load_dictionary(pol.dictionary, W.REPO)


def test_join_requires_both_frequency_and_logscore(tmp_path):
    from pmodel_prep import pagejoin as J

    p, d = synthetic_dictionary(tmp_path)
    assert d.should_join("가상", "낱말", p)
    assert not J.Dictionary({"가상낱말": 1}, 1000000).should_join("가상", "낱말", p)
    assert not J.Dictionary({"가상낱말": 100, "가상": 999999, "낱말": 999999}, 1000000).should_join(
        "가상", "낱말", p
    )
    assert not d.should_join("가상", "부재낱말", p)


@pytest.mark.parametrize(
    "continues,kind", [(True, "text"), (False, "text"), (True, "table"), (True, "figure")]
)
def test_only_continuous_text_boundary_joins(tmp_path, continues, kind):
    p, d = synthetic_dictionary(tmp_path)
    rec = W.md_doc(
        "h22/synthetic.pdf",
        [
            {"text": "보존 문장 가상", "blocks": [("text", False)]},
            {"text": "낱말 다음 문장", "blocks": [(kind, continues)]},
        ],
    )
    buf, _ = P.build(rec, book=False, near_empty=0, roles_mark=[], page_join=p, dictionary=d)
    if continues and kind == "text":
        assert "가상낱말" in buf.text
    else:
        assert "가상낱말" not in buf.text
    assert "보존 문장" in buf.text and "다음 문장" in buf.text


def test_legacy_join_keeps_space(tmp_path):
    rec = W.md_doc(
        "h22/legacy.pdf",
        [
            {"text": "가상"},
            {"text": "낱말", "blocks": [("text", True)]},
        ],
    )
    buf, _ = P.build(rec, book=False, near_empty=0, roles_mark=[])
    assert "가상 낱말" in buf.text and "가상낱말" not in buf.text


def test_negative_always_join_is_detected(tmp_path, monkeypatch):
    from pmodel_prep import pagejoin as J

    p, d = synthetic_dictionary(tmp_path)
    monkeypatch.setattr(J.Dictionary, "should_join", lambda *args: True)
    with pytest.raises(AssertionError) as caught:
        assert not d.should_join("가상", "부재낱말", p), "잘못된 항상붙임을 검출"
    print("negative_always_join: AssertionError detected", type(caught.value).__name__)


@pytest.mark.parametrize("view", [MV, DV])
@pytest.mark.parametrize("overlap", [False, True])
def test_real_consumer_union_and_evaluation_preservation(tmp_path, view, overlap):
    from pmodel_prep.shards import write_sharded

    rec = {
        "id": "synthetic:views",
        "source": "synth",
        "text": "시작가상제외끝",
        "attributes": {
            "pmodel__prep__form_table": [[2, 4, 1.0]],
            "pmodel__prep__table_cpt_excluded": [[2, 5, 1.0], [4, 6, 1.0]]
            if overlap
            else [[4, 6, 1.0]],
        },
    }
    art = W.make_art(
        tmp_path / "output",
        "prep",
        "views",
        "clean_text_jsonl",
        fill=lambda p: write_sharded(p / "documents", [rec], 100, allow_empty=True),
        params={"table_rules": rules()},
    )
    train = list(view.documents(art, "unused", None, train=True))[0]
    evaluation = list(view.documents(art, "unused", None, train=False))[0]
    assert train["text"] == ("시작끝" if overlap else "시작가상끝")
    assert evaluation["text"] == rec["text"]
    assert rec["text"] == "시작가상제외끝"
