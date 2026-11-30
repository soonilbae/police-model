# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 늦은 import
"""eval heldsuite 시험(docs/tools/eval.md §21.3 — 구현 회차 H1: case·law_basis·prec_articles) — 구현자의 최소 시험(정식 판 EV-30~44 는 test-engineer 몫).

모든 재료는 합성(held_support — 지어낸 이름·문장). 도구는 하위 프로세스로(spine 실행 규약 protocol 1).
"""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import held_support as HSP
import pytest
from pmodel_eval import heldflow, heldsuite
from pmodel_eval import heldsrc as H

FX = HSP.FX
TOOLS = Path(__file__).resolve().parents[2]


# ═══════════════════════════ 재료 ═══════════════════════════


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "o"
    q019 = HSP.make_records(
        out,
        name="aihub-019-qa",
        records=[
            HSP.rec019("k01"),  # 형사·정답 노출 없음
            HSP.rec019("k02", facts=("병은 가짜죄를 저질렀다고 적혀 있다.",)),  # 죄명 노출
            HSP.rec019(
                "k03", refs=("가나법 제3조",), facts=("가나법 제3조를 어겼다.",)
            ),  # 조문 노출
            HSP.rec019("k04", facts=()),  # 사실 칸 없음 → 두 줄 과제 모두 facts_missing
            HSP.rec019("k05", refs=()),  # 조문 없음 → articles_missing
            HSP.rec019("k06", refs=("별표 1",)),  # 조 열쇠 0 → articles_unparsed
            HSP.rec019("k07", field="1"),  # 민사 — 고르지 않음
            HSP.rec019("k08", resolved=False),  # doc_ref 안 풀림 → unknown
            HSP.rec019("k99"),  # 보존 목록 밖
        ],
    )
    crim = HSP.make_records(
        out,
        name="aihub-criminal-qa",
        records=[
            HSP.lawqa("aihub_criminal", "c1", title="가나법", sm="제3조", q="신고는 누가 하나요?"),
            HSP.lawqa("aihub_criminal", "c2", title="가나법", sm="제3조 ", q="신고 의무가 있나요?"),
            HSP.lawqa(
                "aihub_criminal", "c3", title="가나법", sm="제3조", q="가나법 제3조의 신고는?"
            ),  # 노출 → 뺌
            HSP.lawqa(
                "aihub_criminal", "c4", title="가나법", sm="제1조", q="목적은?"
            ),  # 보존 조 아님
            HSP.lawqa(
                "aihub_criminal", "c5", title="없는법", sm="제3조", q="무엇?"
            ),  # article_unlocated
            HSP.lawqa(
                "aihub_criminal", "c6", title="가나법", sm="제삼조", q="무엇?"
            ),  # article_unparsed
            HSP.lawqa(
                "aihub_criminal",
                "c7",
                title="가나법",
                sm="제5조",
                q="허가는?",
                excluded="prompt_missing",
            ),  # source_excluded
            HSP.lawqa(
                "aihub_criminal",
                "c8",
                title="가나법",
                sm="제5조",
                q="허가는 누가?",
                subset="prec_qa",
            ),  # 하위 밖
        ],
    )
    admin = HSP.make_records(
        out,
        name="aihub-admin-qa",
        records=[
            HSP.lawqa("aihub_admin", "a1", title="다라법", sm="제7조", q="벌은 무엇인가요?"),
            HSP.lawqa("aihub_admin", "a2", title="다 라 법", sm="제7조", q="어떤 벌이 있나요?"),
        ],
    )
    law = HSP.make_docs(out, name="law-clean", docs=HSP.LAW_DOCS)
    prec = HSP.make_docs(
        out,
        name="precedent-clean",
        docs=[
            HSP.prec_doc(
                "prec:1", holding="계약의 효력 여부(소극)", ref="가나법 제3조, 다라법 제7조"
            ),
            HSP.prec_doc("prec:2", holding="가나법 제3조의 뜻", ref="가나법 제3조"),  # 노출 → 뺌
            HSP.prec_doc("prec:3", holding=None, ref="가나법 제5조"),  # section_missing
            HSP.prec_doc("prec:4", holding="별표의 뜻", ref="가나법 별표 2"),  # reference_missing
            HSP.prec_doc("prec:5", holding="허가의 요건", ref="가나법 제5조"),
            HSP.prec_doc("prec:6", holding="정의의 범위", ref="다라법 제2조"),
        ],
    )
    q019m = json.loads((q019 / "manifest.json").read_text())
    units = [
        *(
            HSP.unit("record", "aihub_019", f"qa:aihub_019:k0{i}", "case_reserve")
            for i in range(1, 9)
        ),
        HSP.unit("item", "law", "law:A1", "item_sample", item_key="제3조"),
        HSP.unit("item", "law", "law:B2", "item_sample", item_key="제7조"),
        HSP.unit("doc", "precedent", "prec:1", "time_split", policy="exclude_doc"),
        HSP.unit("doc", "precedent", "prec:2", "time_split", policy="exclude_doc"),
        HSP.unit("doc", "precedent", "prec:3", "time_split", policy="exclude_doc"),
        HSP.unit("doc", "precedent", "prec:4", "group_closure"),
        HSP.unit("doc", "precedent", "prec:5", "group_closure"),
        HSP.unit("doc", "precedent", "prec:6", "duty_precedent"),
        HSP.unit("doc", "precedent", "prec:missing", "group_closure"),
    ]
    reg = HSP.make_registry(out, units, parents=[q019m["content_id"]])
    regm = json.loads((reg / "manifest.json").read_text())
    tc = HSP.make_train(out, name="aihub-criminal-sft", qa=crim, registry_final=regm["content_id"])
    ta = HSP.make_train(out, name="aihub-admin-sft", qa=admin, registry_final=regm["content_id"])
    r = lambda a: FX.ref(out, a)  # noqa: E731
    return {
        "tmp": tmp_path,
        "out": out,
        "case": {"task": "case", "registry": r(reg), "case_qa": r(q019)},
        "law": {
            "task": "law_basis",
            "seed": 0,
            "size": 3,
            "strata": ["aihub_criminal", "aihub_admin"],
            "registry": r(reg),
            "law_qa": [r(crim), r(admin)],
            "law_train": [r(tc), r(ta)],
            "statute": r(law),
        },
        "prec": {
            "task": "prec_articles",
            "seed": 0,
            "size": 3,
            "strata": ["time_split", "other"],
            "registry": r(reg),
            "prec": r(prec),
        },
        "arts": {"q019": q019, "crim": crim, "admin": admin, "reg": reg, "law": law, "prec": prec},
    }


def ok(w, key, tag, **over):
    p = {**w[key], **over}
    res, st = HSP.run(w["tmp"], w["out"], p, tag)
    assert res.returncode == 0, res.stderr + res.stdout
    d = w["out"] / st["held_suite"]
    return d, *HSP.read_suite(d)


def fails(w, params, tag):
    res, st = HSP.run(w["tmp"], w["out"], params, tag)
    assert res.returncode != 0
    return st, res


# ═══════════════════════════ case ═══════════════════════════


def test_case_selects_criminal_registry_records_with_reasons_and_two_columns(world):
    d, h, lines = ok(world, "case", "c")
    ids = sorted({ln["id"] for ln in lines})
    assert "qa:aihub_019:k07" not in ids and "qa:aihub_019:k99" not in ids
    assert h["counts"]["eligible"] == 7  # k01~k06·k08 (민사 k07 제외)
    assert h["excluded"] == {"articles_missing": 1, "articles_unparsed": 1, "facts_missing": 2}
    assert h["counts"]["scored"] == {"case_articles": 4, "case_charges": 6}
    aip = {(ln["id"][-3:], ln["task"]): ln["answer_in_prompt"] for ln in lines}
    assert aip[("k02", "case_charges")] is True and aip[("k01", "case_charges")] is False
    assert aip[("k03", "case_articles")] is True and aip[("k01", "case_articles")] is False
    for ln in lines:
        assert "고유판단문자열ZQX" not in ln["prompt"]["text"]  # 사실 칸만
        assert ln["block_view"]["question"] == ln["prompt"]["text"]
    expo = {ln["id"][-3:]: ln["exposure"]["source_text"] for ln in lines}
    assert expo["k08"] == "unknown" and expo["k01"] == "held_out"
    assert h["seed"] is None and h["size"] is None and h["strata"] == []
    m = json.loads((d / "measures.json").read_text())["eval.held_suite"]
    assert m["counts"]["unexposed"] == {"case_articles": 3, "case_charges": 5}


def test_case_lineage_mismatch_is_rejected_and_nothing_written(world):
    other = HSP.make_records(world["out"], name="aihub-019-qa-other", records=[HSP.rec019("k01")])
    st, _ = fails(world, {**world["case"], "case_qa": FX.ref(world["out"], other)}, "lin")
    assert st["error_type"] == "held_input_mismatch"
    assert not (world["out"] / "eval").exists()


# ═══════════════════════════ law_basis ═══════════════════════════


def test_law_basis_selects_held_articles_only_and_excludes_exposed(world):
    _d, h, lines = ok(world, "law", "l")
    ids = sorted(ln["id"] for ln in lines)
    assert ids[1:] == [
        "qa:aihub_criminal:c1",
        "qa:aihub_criminal:c2",
    ]  # 앞 층(형사) 적격 둘을 모두 채운 뒤
    assert ids[0] in ("qa:aihub_admin:a1", "qa:aihub_admin:a2")  # 행정 층에서 sha256 순 하나
    assert h["excluded"] == {
        "answer_in_prompt": 1,
        "article_unlocated": 1,
        "article_unparsed": 1,
        "source_excluded": 1,
    }
    assert h["counts"]["eligible"] == 4  # c1·c2·a1·a2
    by = {ln["id"]: ln for ln in lines}
    assert by[ids[0]]["expected"] == [
        "다라법 제7조"
    ]  # 원천 칸 title 의 공백은 무시하고 찾음(a2 「다 라 법」)
    assert by["qa:aihub_criminal:c1"]["expected"] == ["가나법 제3조"]
    assert by["qa:aihub_criminal:c1"]["group_id"] == "law:가나법|제3조"
    assert by["qa:aihub_criminal:c1"]["exposure"]["source_text"] == "in_cpt"
    assert h["counts"]["by_stratum"] == {
        "aihub_admin": 1,
        "aihub_criminal": 2,
    }  # 앞 층(형사)부터 채움


def test_selection_hash_is_reproducible_and_seed_changes_order(world, tmp_path):
    _d, h1, _ = ok(world, "law", "s1")
    _d, h2, _ = ok(world, "law", "s2")
    assert h1["selected_ids_sha256"] == h2["selected_ids_sha256"]
    elig = [
        ("x1", "aihub_criminal"),
        ("x2", "aihub_criminal"),
        ("x3", "aihub_criminal"),
        ("x4", "aihub_admin"),
    ]
    a = heldsuite.pick("law_basis", 0, 2, ["aihub_criminal", "aihub_admin"], elig)
    picks = {
        tuple(heldsuite.pick("law_basis", s, 2, ["aihub_criminal", "aihub_admin"], elig))
        for s in range(8)
    }
    assert len(picks) > 1 and all(set(p) <= {"x1", "x2", "x3"} for p in picks)
    assert a == heldsuite.pick("law_basis", 0, 2, ["aihub_criminal", "aihub_admin"], elig)


def test_short_and_empty_are_refused(world):
    st, res = fails(world, {**world["law"], "size": 5}, "short")
    assert st["error_type"] == "held_short" and "4/5" in st["message"]
    assert res.returncode == 2
    with pytest.raises(heldsuite.Fail) as e:
        heldsuite.pick("law_basis", 0, 1, ["aihub_criminal"], [])
    assert e.value.error_type == "held_empty"


def test_law_train_pin_and_lineage_scope(world):
    w = world
    # 행정법 반입은 보존 목록 부모가 아님 — law_qa 로는 통과(위 시험), registry_final 이 다르면 거부
    bad = HSP.make_train(
        w["out"],
        name="aihub-admin-sft-x",
        qa=w["arts"]["admin"],
        registry_final="merkle:sha256:" + "0" * 64,
    )
    st, _ = fails(
        w, {**w["law"], "law_train": [w["law"]["law_train"][0], FX.ref(w["out"], bad)]}, "pin"
    )
    assert st["error_type"] == "held_input_mismatch" and "registry_final" in st["message"]
    nul = HSP.make_train(
        w["out"], name="aihub-admin-sft-n", qa=w["arts"]["admin"], registry_final=None
    )
    st, _ = fails(
        w, {**w["law"], "law_train": [w["law"]["law_train"][0], FX.ref(w["out"], nul)]}, "pin0"
    )
    assert st["error_type"] == "held_input_mismatch" and "null" in st["message"]
    st, _ = fails(w, {**w["law"], "law_train": [w["law"]["law_train"][0]]}, "pin1")
    assert st["error_type"] == "held_input_mismatch"


# ═══════════════════════════ prec_articles ═══════════════════════════


def test_prec_articles_sections_keys_and_strata(world):
    _d, h, lines = ok(world, "prec", "p")
    assert h["excluded"] == {
        "answer_in_prompt": 1,
        "doc_missing": 1,
        "reference_missing": 1,
        "section_missing": 1,
    }
    assert [ln["id"] for ln in lines] == ["prec:1", "prec:5", "prec:6"]
    by = {ln["id"]: ln for ln in lines}
    assert by["prec:1"]["expected"] == ["가나법 제3조", "다라법 제7조"]
    assert (
        by["prec:1"]["stratum"] == "time_split"
        and by["prec:1"]["exposure"]["source_text"] == "held_out"
    )
    assert (
        by["prec:5"]["stratum"] == "other" and by["prec:5"]["exposure"]["source_text"] == "in_cpt"
    )
    assert by["prec:1"]["prompt"]["text"] == "계약의 효력 여부(소극)"


# ═══════════════════════════ 역할 표 · 칸 ═══════════════════════════


def test_task_roles_extra_or_missing_is_input_invalid(world):
    w = world
    st, _ = fails(w, {**w["case"], "prec": w["prec"]["prec"]}, "extra")
    assert st["failures"][0]["item"] == "inputs.task_roles" and st["error_type"] == "input_invalid"
    p = dict(w["law"])
    p.pop("statute")
    st, _ = fails(w, p, "miss")
    assert st["failures"][0]["item"] == "inputs.task_roles"


def test_params_consistency(world):
    w = world
    st, _ = fails(w, {**w["case"], "seed": 0}, "cseed")
    assert st["error_type"] == "param_invalid"
    st, _ = fails(w, {**w["law"], "strata": ["aihub_criminal"]}, "strata")
    assert st["error_type"] == "param_invalid"
    st, _ = fails(w, {**w["law"], "bootstrap_n": 1000}, "foreign")
    assert st["error_type"] == "param_invalid"
    st, _ = fails(w, {"task": "issue", "registry": w["case"]["registry"]}, "noseed")
    assert (
        st["error_type"] == "param_invalid"
    )  # H2 부터 여섯 과제 모두 구현 — 표본 과제에 seed·size·strata 가 없으면 param_invalid


def test_sample_run_cuts_lines_but_selection_is_full(world):
    d, h, lines = ok(world, "law", "lim", limit=1)
    assert len({ln["id"] for ln in lines}) == 1 and h["counts"]["eligible"] == 4
    m = json.loads((d / "measures.json").read_text())["eval.held_suite"]
    assert m["sample"] == {"limit": 1, "selected_full": 3}


# ═══════════════════════════ postcheck 음성 대조 ═══════════════════════════


def _copy(d: Path, tmp: Path, name: str) -> Path:
    c = d.parent / f"{d.name}-{name}"
    shutil.copytree(d, c)
    return c


def _rewrite(c: Path, fn) -> None:
    from pmodel_eval import forms as FM

    lines = FM.read_sharded(c, "items")[0]
    for f in (c / "items").iterdir():
        f.unlink()
    FM.write_sharded(c / "items", fn(lines))


def test_postcheck_negative_controls(world):
    d, _h, _lines = ok(world, "prec", "pc")
    params = heldflow.identity_params(world["prec"])
    assert heldflow.postcheck(d, params, world["out"]) == []
    c1 = _copy(d, world["tmp"], "drop")
    _rewrite(c1, lambda ls: ls[1:])
    probs = heldflow.postcheck(c1, params, world["out"])
    assert any(p.startswith("held.header") for p in probs)
    c2 = _copy(d, world["tmp"], "leak")

    def leak(ls):
        ls[0]["prompt"]["text"] = "가나법 제3조, " + ls[0]["prompt"]["text"]
        return ls

    _rewrite(c2, leak)
    probs = heldflow.postcheck(c2, params, world["out"])
    assert any(p.startswith("held.prompt_no_expected") for p in probs), probs
    assert any(p.startswith("eval.held_recompute") for p in probs)
    c3 = _copy(d, world["tmp"], "vf")

    def vf(ls):
        ls[0]["verifier"]["sha256"] = "0" * 64
        return ls

    _rewrite(c3, vf)
    assert any(
        p.startswith("held.verifier_known") for p in heldflow.postcheck(c3, params, world["out"])
    )


def test_gold_passes_catches_unscorable_expected():
    ln = {
        "id": "x",
        "task": "t",
        "expected": ["별표 1"],
        "verifier": heldsuite.verifier_of("set-f1-1", {"item": "article"}),
    }
    assert heldsuite.gold_problems([ln])
    ln2 = {**ln, "expected": ["가나법 제3조\n(괄호 연혁)", "다라법 제7조"]}
    assert heldsuite.gold_problems([ln2]) == []  # 항목 안 줄바꿈은 한 줄 답으로 펴서 봄


# ═══════════════════════════ 기계 사본 ═══════════════════════════


def _segments(path: Path, names) -> dict[str, str]:
    src = path.read_text(encoding="utf-8")
    lines = src.split("\n")
    out = {}
    for node in ast.parse(src).body:
        nm = getattr(node, "name", None)
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            t = node.targets[0] if isinstance(node, ast.Assign) else node.target
            nm = getattr(t, "id", None)
        if nm in names:
            start = (
                node.decorator_list[0].lineno
                if getattr(node, "decorator_list", None)
                else node.lineno
            ) - 1
            out[nm] = "\n".join(lines[start : node.end_lineno])
    return out


@pytest.mark.parametrize(
    ("mine", "origin", "names"),
    [
        (
            "heldsrc.py",
            "qatasks.py",
            [
                "SMCLASS",
                "ITEM_SPLIT",
                "Statute",
                "compact",
                "vn_law",
                "StatuteIndex",
                "article_key",
                "_facts",
                "charge_items",
                "charge_in_prompt",
                "ISSUE_ANSWER",
                "ANSWER_SECTIONS",
                "REASON_SECTION",
                "LAW_SUBSECTION_KEY",
                "LAW_SUBSECTION_MAX",
                "_NUM_MARK",
                "_HAN_MARK",
                "_PAREN_ITEM",
                "_CITE",
                "_mark_class",
                "cut_answer_sections",
            ],
        ),
        (
            "calctasks.py",
            "calctasks.py",
            [
                "START_MIN",
                "START_MAX",
                "TEMPLATES",
                "WEEKDAY_TEMPLATES",
                "RL_TAIL",
                "CONTEXT_HEAD",
                "UNIT_KO",
                "josa",
                "cite_label",
                "LawDocs",
                "article_problems",
                "holiday_digest",
                "expected_of",
            ],
        ),
        (
            "heldsrc_review.py",
            "review.py",
            [
                "FRAME",
                "CALC_FRAME",
                "JUDGMENT_COLUMNS",
                "UNSURE",
                "VERDICTS",
                "CALC_OK",
                "CALC_VERDICTS",
                "SAFETY_FRAME",
                "VERDICTS_OF",
                "AGENT_KEYS",
                "ITEM",
                "_HEX64",
                "Gate",
                "parse_judgments",
                "parse_agent",
                "parse_any",
                "judges_info",
                "_read_form",
                "_coverage",
                "read_sheet",
                "calc_gate",
            ],
        ),
        (
            "heldsrc_doc.py",
            "doctasks.py",
            [
                "MARKS",
                "SECTION",
                "REF_ENUM",
                "LAW_NAME_OK",
                "LAW_NAME_END",
                "LAW_NAME_CUT",
                "section",
                "law_name",
                "reference_keys",
                "render_keys",
            ],
        ),
    ],
)
def test_trainset_copies_identical(mine, origin, names):
    ev = TOOLS / "eval" / "src" / "pmodel_eval" / mine
    ts = TOOLS / "trainset" / "src" / "pmodel_trainset" / origin
    a, b = _segments(ev, names), _segments(ts, names)
    assert set(a) == set(names) == set(b)
    assert {k: a[k] for k in names} == {k: b[k] for k in names}


@pytest.mark.parametrize("name", ["articles.py", "datecalc.py", "holidays.py", "rules_calc.py"])
def test_modules_byte_identical_with_trainset(name):
    """articles(조 판정)·기한 계산 규칙 부품 셋(규칙표·날짜 계산기·공휴일 표 — eval.md §21.3.2 ⑥)은 trainset 과 바이트 같은 사본."""
    ev = TOOLS / "eval" / "src" / "pmodel_eval" / name
    assert ev.read_bytes() == (TOOLS / "trainset" / "src" / "pmodel_trainset" / name).read_bytes()


def test_prec_answer_in_prompt_catches_prose_mentions():
    keys = ["가나법|제3조", "다라법|제7조"]
    assert heldsuite.prec_answer_in_prompt(keys, "위와 같은 기재는 가나법 제3조에 반하는지 여부")
    assert not heldsuite.prec_answer_in_prompt(
        keys, "위와 같은 기재는 가나법 제3조의2 에 반하는지 여부"
    )
    assert not heldsuite.prec_answer_in_prompt(keys, "계약의 효력 여부(소극)")


def test_law_answer_in_prompt_matches_trainset_rl_rule():
    assert heldsuite.law_answer_in_prompt("가나법 제3조의 신고는?", "가나법", "제3조")
    assert heldsuite.law_answer_in_prompt("제3조에 따르면?", "가나법", "제3조")
    assert not heldsuite.law_answer_in_prompt("제3조의2 에 따르면?", "가나법", "제3조")
    assert not heldsuite.law_answer_in_prompt("신고는 누가?", "가나법", "제3조")
    assert H.article_key("제5조의2 ") == "제5조의2"


# ═══════════════════════════ 다른 명령과의 칸 가름 ═══════════════════════════


def test_forms_and_evaluate_reject_heldsuite_keys(world):
    import forms_support as S

    p = S.forms_params(world["out"], [world["arts"]["q019"]], None, task="case")
    res, st = S.run_cmd(world["tmp"], world["out"], "forms", p, "ff")
    assert res.returncode == 2 and st["error_type"] == "param_invalid"
    from pmodel_eval import checks

    assert "task" in checks.HELD_ONLY_KEYS and set(checks.HELD_ONLY_KEYS) == set(heldflow.HELD_KEYS)
