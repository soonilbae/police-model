# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""EX2(계약 §22.32 · 사람 결정 D2-0723 · D2-0737) 구현자 최소 자기 시험 — 관문 셈 둘 · 판정 파일 꼴 · 규칙 몇 개(양성 + 음성 하나).
문장은 모두 지어낸 법령꼴(검수 시트 글 아님). 수용 시험(TS-EX2-1~9 — 규칙마다 양성·음성 대조·규칙 끄면 실패·골든)은 test-engineer 몫."""

from __future__ import annotations

import json

import pytest
from pmodel_trainset import examgate as G
from pmodel_trainset import examrules as X
from pmodel_trainset.params import ExamParams, ExamUpper
from pydantic import TypeAdapter, ValidationError


def _line(rid: str, judge: str, model: str, defects: str = "", solved: str = "A", **k: str) -> str:
    o = {
        "row_id": rid,
        "solved": solved,
        "verdict": "결함" if defects else "통과",
        "defects": defects,
        "basis": "근거" if defects else "",
        "judge": judge,
        "model": model,
        "judged_at": "2026-11-28T00:00:00+00:00",
        "prompt_sha256": "0" * 64,
    } | k
    return json.dumps(o, ensure_ascii=False)


def _sheet(n_by_kind: dict[str, int]) -> dict[str, dict[str, str]]:
    keyof = {}
    for kind, n in n_by_kind.items():
        for i in range(n):
            keyof[f"{kind}:{i}"] = {"row_id": f"{kind}:{i}", "kind": kind, "key": "A"}
    return keyof


def _rows(keyof: dict[str, dict[str, str]], bad: dict[str, str]) -> list[dict[str, str]]:
    """판정자 A 만 결함 코드를 적음(합집합 셈 확인) · B 는 모두 통과."""
    text = "\n".join(
        [_line(r, "A", "m1", bad.get(r, "")) for r in keyof] + [_line(r, "B", "m2") for r in keyof]
    )
    rows, probs = G.parse(text)
    assert not probs, probs[:2]
    return rows


def test_tally_easy_by_shape_and_answer_by_sheet() -> None:
    keyof = _sheet({"value": 80, "modal": 80, "agent": 50})
    bad = {f"value:{i}": "바" for i in range(8)} | {f"modal:{i}": "바" for i in range(9)}
    bad |= {
        "modal:70": "가",
        "agent:0": "나",
    }  # 정답 결함 2 — 시트 전체 210 행이면 상한 0.034 → 통과
    rows = _rows(keyof, bad)
    lim = G.limits_of(ExamUpper(answer=0.05, easy=0.20))
    ad, fa, info = G.tally(rows, keyof, ["value", "modal", "agent"], 80, lim, deferred=("agent",))
    assert ad == {"value"} and fa == {"modal"}  # 쉬움 8/80 통과 · 9/80 탈락(0.2002)
    assert info["by_kind"]["modal"]["failed_on"] == ["easy"]
    assert (
        info["by_kind"]["agent"]["deferred"] and "agent" not in ad | fa
    )  # 보류 = 채택도 탈락도 아님
    assert info["sheet_total"]["answer"] == 2 and info["by_kind"]["value"]["upper_answer"] < 0.05
    # 정답 결함을 꼴마다 세면 modal 은 1/80(상한 0.067) 로 정답에서도 탈락
    _ad, _fa, info2 = G.tally(rows, keyof, ["value", "modal"], 80, lim, answer_unit="shape")
    assert info2["by_kind"]["modal"]["failed_on"] == ["answer", "easy"]
    assert info2["by_kind"]["value"]["failed_on"] == []


def test_scalar_limit_reads_as_pair() -> None:
    keyof = _sheet({"value": 80})
    rows = _rows(keyof, {f"value:{i}": "바" for i in range(3)})
    a = G.tally(rows, keyof, ["value"], 80, G.limits_of(0.05), answer_unit="shape")
    b = G.tally(
        rows, keyof, ["value"], 80, G.limits_of({"answer": 0.05, "easy": 0.05}), answer_unit="shape"
    )
    assert a == b and a[1] == {"value"}
    ta = TypeAdapter(ExamParams.model_fields["review_max_upper"].annotation)
    with pytest.raises(ValidationError):
        ta.validate_python({"answer": 0.05})  # 열쇠 하나 빠짐 → param_invalid
    with pytest.raises(ValidationError):
        ta.validate_python({"answer": 0.05, "easy": 0.2, "other": 0.1})


def test_parse_defect_class_and_basis_rule() -> None:
    ok = _line("r1", "A", "m", "바", defect_class="쉬움결함")
    rows, probs = G.parse(ok)
    assert rows and not probs
    _r, probs = G.parse(_line("r1", "A", "m", "바", defect_class="정답결함"))
    assert probs and "defect_class" in probs[0]
    _r, probs = G.parse(_line("r1", "A", "m", "아"))
    assert probs  # 표 밖 코드
    # 근거 빈칸 — 통과 행은 허용, 결함 행은 필수(조율자 처분)
    assert not G.parse(_line("r1", "A", "m"))[1]
    assert G.parse(_line("r1", "A", "m", "가", basis=""))[1]
    assert X.EX_DEFECT_CLASS_V1["사"] == X.CLASS_ANSWER


def test_solve_mismatch_not_a_defect() -> None:
    keyof = _sheet({"value": 80})
    text = "\n".join(
        [_line(r, "A", "m1", solved="B") for r in keyof]
        + [_line(r, "B", "m2", solved="B") for r in keyof]
    )
    rows, _p = G.parse(text)
    ad, _fa, info = G.tally(rows, keyof, ["value"], 80, G.limits_of(0.05))
    assert ad == {"value"} and info["solve_mismatch"] == {"A": 80, "B": 80, "same_wrong": 80}


def _edit(st: str, frm: str, to: str, kind: str, nth: int = 0) -> tuple[X.Edit, X.Origin]:
    i = -1
    for _ in range(nth + 1):
        i = st.index(frm, i + 1)
    return X.Edit(kind, (i, i + len(frm)), frm, to), X.Origin("law:9", "제3조", 0, len(st))


def _ec(st: str) -> X.EditCtx:
    return X.EditCtx(text=st, scope=st, pool_set=frozenset(), pool_blob="")


@pytest.mark.parametrize(
    ("st", "frm", "to", "kind", "rule"),
    [
        (
            "위원은 3명 이상으로 구성하되 위원 중 5명 이상은 민간위원으로 한다.",
            "5명",
            "2명",
            "value",
            "V1",
        ),
        (
            "운반한 사람은 2년 이하의 징역에 처한다.",
            "2년 이하의 징역",
            "무기 또는 5년 이상의 징역",
            "penalty_swap",
            "P2",
        ),
        (
            "판사는 그 피의자를 수사하여 관할 기관에 송치하여야 한다.",
            "판사는",
            "검사는",
            "agent",
            "A1",
        ),
        ("그 서류는 심사 대상에서 제외하여야 한다.", "제외", "포함", "antonym", "T1"),
        (
            "어떠한 경우에도 그 정보를 외부에 제공하지 아니한다.",
            "하지 아니한다",
            "한다",
            "neg_drop",
            "N2",
        ),
    ],
)
def test_cohere_rule_positive(st: str, frm: str, to: str, kind: str, rule: str) -> None:
    e, o = _edit(st, frm, to, kind)
    assert X.cohere_rule(e, o, st, _ec(st)) == rule


def test_cohere_v1_negative_and_case_untouched() -> None:
    st = "그 죄를 범한 사람은 1년 이상 10년 이하의 징역에 처한다."
    e, o = _edit(st, "10년", "5년", "value")
    assert X.cohere_rule(e, o, st, _ec(st)) is None  # 순서 보존 — 지나감(TS-EX2-6 꼴)
    e2, _o = _edit(st, "10년", "6개월", "value")
    assert X.cohere_rule(e2, o, st, _ec(st)) == "V1"
    case = X.Origin("case:1", None, 0, len(st))  # 판례 문장은 이 판에서 보지 않음
    assert X.cohere_rule(e2, case, st, _ec(st)) is None


def test_i1_same_change_rejects_pos_combo() -> None:
    eds = [None] + [X.Edit("value", (0, 2), f"{i}일", "3개월") for i in (1, 2, 4)]
    assert X.item_cohere_reason("pos", eds) == "I1"
    assert X.item_cohere_reason("neg", eds) is None
    eds[3] = X.Edit("value", (0, 2), "4일", "6개월")
    assert X.item_cohere_reason("pos", eds) is None
