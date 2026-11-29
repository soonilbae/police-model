# SPDX-License-Identifier: Apache-2.0
"""examgen 판 3(EJ1 — docs/tools/examgen.md §20.1·§20.2) 구현자 최소 시험 — 결정 검사 셋 양성·통과 · codes AND(가짜 엔진) · 레코드 칸 불변 · 묶음 판.
지어낸 법령꼴 문장만(봉인 규칙 D2-0691). 음성 대조(규칙 끄면 실패 등)는 test-engineer 몫(TS-EJ1-1~8)."""

from __future__ import annotations

import json

import eg_testlib as T
import yaml
from pmodel_examgen import checks as CK
from pmodel_examgen import egchk as C
from pmodel_examgen import egrules as R
from pmodel_examgen import packdata as PK

A = "출석요구는 3일 이상 10일 이하의 기간을 정하여 서면으로 하여야 한다."


def test_number_order_catches_inverted_range_and_passes_valid():
    assert R.number_order(A, A.replace("10일 이하", "2일 이하")) is not None
    assert R.number_order(A, A.replace("10일 이하", "5일 이하")) is None
    # 기간 환산(년·개월 → 일): 「1년을 초과하는 … 2년 이하」의 2년 → 6개월 은 순서가 뒤집힘
    b = "징역 1년을 초과하는 경우에는 2년 이하의 범위에서 감경할 수 있다고 이 법은 정한다."
    assert R.number_order(b, b.replace("2년 이하", "6개월 이하")) is not None
    assert R.number_order(b, b.replace("2년 이하", "3년 이하")) is None


def test_repeat_word_catches_leftover_and_existing_word():
    a = "관할 경찰서장은 신고를 받으면 관할 경찰서장의 이름으로 그 사실을 공고하여야 한다."
    assert (
        R.repeat_word(a, a.replace("관할 경찰서장은", "관할 시·도경찰청장은", 1)) is not None
    )  # 원래 낱말이 남음
    b = "시·도경찰청장은 신고를 받으면 경찰서장에게 그 사실을 지체 없이 통보하여야 한다."
    assert (
        R.repeat_word(b, b.replace("시·도경찰청장은", "경찰서장은", 1)) is not None
    )  # 새 낱말이 이미 있음
    assert R.repeat_word(A, A.replace("서면으로", "구두로")) is None


def test_ref_only_catches_number_only_change():
    a = "관할 경찰서장은 제3조에 따른 신고를 받으면 지체 없이 처리하여야 한다."
    assert R.ref_only(a, a.replace("제3조", "제5조"))
    assert R.ref_only(a, a.replace("제3조", "제3조의2"))
    assert not R.ref_only(a, a.replace("지체 없이", "7일 이내에"))
    assert not R.ref_only(a, a)


def test_checks_yaml_has_new_checks_in_write_and_assess_steps():
    pk = PK.pack()
    got = {
        c["name"]: c["step"]
        for c in yaml.safe_load((PK.PACK_DIR / "checks.yaml").read_text(encoding="utf-8"))["checks"]
    }
    assert got["eg.repeat_word"] == got["eg.ref_only"] == got["eg.number_order"] == "write"
    assert got["eg.assess_codes"] == got["eg.easy_vote"] == "assess"
    assert set(got) <= set(C.CHECKS)
    assert (
        pk.version == "6"
    )  # 묶음 판 5 = 고침 2회차(계약 §20.11 ⑦ — 채택 규칙 판 2, 프롬프트 그대로) · 판 6 = EG-fix(§20.12 ④ 1 — checks.yaml 에 eg.no_delete 만)
    assert {c: str(pk.decl["prompts"][c]["id"]) for c in ("gen.write", "gen.assess", "judge")} == {
        "gen.write": "egw-2",
        "gen.assess": "ega-3",
        "judge": "egj-4",
    }


def test_assess_schema_required_set_unchanged_order_note_first():
    """§20.10 ④ⓒ·⑧ — assess 스키마는 속성 차례만 바뀜(근거 메모 먼저). 필수 칸 집합·codes 다섯 칸은 판 3(ega-2) 그대로."""
    sch = json.loads((PK.PACK_DIR / "schemas" / "assess.schema.json").read_text(encoding="utf-8"))
    assert set(sch["required"]) == {"label", "point", "made_true_by", "quote", "codes", "code_note"}
    assert list(sch["properties"]) == [
        "code_note",
        "codes",
        "label",
        "point",
        "made_true_by",
        "quote",
    ]
    assert sch["properties"]["codes"]["required"] == ["ga", "na", "ma", "ba", "sa"]
    assert sch["properties"]["label"]["enum"] == ["same", "false", "undecidable"]


def test_judge_checklist_ids_and_reasons_order_unchanged():
    """§20.10 ④ⓕ·⑧ — 점검표 판 3 은 ask 글만 바뀜. 항목 id·차례·이유 코드 차례·fail_if_false 는 판 2 그대로."""
    cl = yaml.safe_load((PK.PACK_DIR / "checklists" / "judge.yaml").read_text(encoding="utf-8"))
    assert cl["version"] == 3
    assert [i["id"] for i in cl["items"]] == [
        "is_false", "one_point", "not_true_elsewhere", "legal_point", "plausible",
        "self_contained", "no_inner_contradiction", "not_synonym_or_number", "not_broad_narrow",
        "anchor_current",
    ]  # fmt: skip
    assert cl["reasons"] == [
        "not_false", "multi_point", "true_elsewhere", "trivial_change", "implausible",
        "not_self_contained", "easy_contradiction", "trivial_or_synonym", "broad_narrow",
        "stale_anchor", "other",
    ]  # fmt: skip
    assert all(i["fail_if_false"] is True for i in cl["items"])


def test_codes_problem_shape():
    ok = {"codes": dict.fromkeys(C.CODE_KEYS, False)}
    assert C.codes_problem(ok) is None
    assert C.codes_problem({"codes": {**ok["codes"], "ba": True}}) is not None
    assert C.codes_problem({}) is not None  # 없음 = 통과가 아님
    assert C.codes_problem({"codes": {k: False for k in C.CODE_KEYS[:4]}}) is not None


def _gen(tmp_path, knobs):
    out = tmp_path / "out"
    pool, reg, blk = T.standard_inputs(out)
    rc, _st, log = T.run("generate", T.params(pool, reg, blk), out, tmp_path / "run", knobs=knobs)
    assert rc == 0, log[-3000:]
    d = T.art_dir(out, "examgen", "examgen-pilot")
    u = T.art_dir(out, "examgen", "examgen-pilot-units")
    return d, u


def test_judge_codes_reject_and_assess_codes_reject(tmp_path):
    """판 5(§20.11 ③) — codes 칸의 뜻: (나)(사) = 경성 탈락 · (바) = 쉬움 표 · (가)(마) = 기록만."""
    d0, u0 = _gen(tmp_path / "base", None)
    base = T.rows(d0, "records")
    assert base, "기본 손잡이에서 채택 0 — 시험 전제 깨짐"
    ms0 = json.loads((u0 / "measures.json").read_text(encoding="utf-8"))
    assert ms0["examgen.counts"]["codes"] == {**dict.fromkeys(C.CODE_KEYS, 0), "missing": 0}
    assert all(r["gen"]["flags"] == [] for r in base)
    # 판정 칸 verdict pass 인데 codes.na 참 → 경성 c2.eg_codes 로 탈락(채택 0)
    d1, u1 = _gen(tmp_path / "jna", {"judge": "code_na"})
    assert T.rows(d1, "records") == []
    lines = T.rows(u1, "units")
    assert any("c2.eg_codes" in (ln.get("c2") or {}).get("outcome", "") for ln in lines)
    ms1 = json.loads((u1 / "measures.json").read_text(encoding="utf-8"))
    assert (
        ms1["examgen.counts"]["codes"]["na"] > 0
        and ms1["examgen.counts"]["judge"]["fail"].get("c2.eg_codes", 0) > 0
    )
    # 판정 칸 codes.ba 만 참 → 쉬움 한 표: 채택 + 표지 easy_vote_1
    d1b, _u1b = _gen(tmp_path / "jba", {"judge": "code_ba"})
    recs = T.rows(d1b, "records")
    assert recs and all("easy_vote_1" in r["gen"]["flags"] for r in recs)
    # 눈 가린 판정 codes.na 참 → eg.assess_codes 로 탈락(둘째 호출·판정 칸 안 부름)
    d2, u2 = _gen(tmp_path / "ana", {"gen": "a:code_na"})
    assert T.rows(d2, "records") == []
    assert any("eg.assess_codes" in (ln.get("reasons") or []) for ln in T.rows(u2, "units"))
    # 눈 가린 판정 codes.ma 참 → 기록만(표지 assess_ma)
    d3, _u3 = _gen(tmp_path / "ama", {"gen": "a:code_ma"})
    recs3 = T.rows(d3, "records")
    assert recs3 and all("assess_ma" in r["gen"]["flags"] for r in recs3)
    # 눈 가린 판정 codes.ba 참(가짜 엔진은 두 호출 같은 답) → 두 표 eg.easy_vote 탈락 · 판정 칸 호출 0
    d4, u4 = _gen(tmp_path / "aba", {"gen": "a:code_ba"})
    assert T.rows(d4, "records") == []
    lines4 = T.rows(u4, "units")
    assert any("eg.easy_vote" in (ln.get("reasons") or []) for ln in lines4)
    assert not [c for c in T.rows(u4, "calls") if c["cell"] == "judge"]


def test_record_fields_unchanged(tmp_path):
    """레코드 칸 불변(계약 §20.2) — codes 는 호출 기록·measures 에만, exam_false_jsonl 레코드 키는 판 2 와 같음."""
    d, _u = _gen(tmp_path, None)
    for r in T.rows(d, "records"):
        assert set(r) == CK.REC_KEYS
        assert set(r["judges"]) == {"assess", "judge", "vet"}
        assert set(r["judges"]["assess"]) == {"model", "label", "point", "quote"}
        assert set(r["judges"]["judge"]) == {
            "model",
            "outcome",
            "label",
            "point",
            "reasons",
            "quotes",
        }
        assert "codes" not in json.dumps(r, ensure_ascii=False)
