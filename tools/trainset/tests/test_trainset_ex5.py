# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭 · 한글 문장부호
"""EX5-impl 자기 시험(계약 docs/tools/trainset.md §22.32.11 · 장부 D2-0791) — 구현자 최소 시험.

R2′: 본문 꼬리표 anchor 가 항·호여도 그 조의 시행일 재료(조 단위 — D2-0786 ① (b)) · 규칙 판 ex-item-8 · 풀 바이트 불변.
관문 결합 방식(사람 질문 ⑥ 대비): union(기본 — 옛 셈·info 바이트 그대로) · majority(판정자 ≥ 3) · all.
fixture 는 실데이터 꼴(의료법 제34조 — 꼬리표가 조 머리가 아니라 항에만, 조 머리는 [제목개정] 뿐)을 본뜬 합성 글."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import zstandard
from pmodel_trainset import examgate as G
from pmodel_trainset import examrules as X
from pmodel_trainset import params as P

# ── R2′ ──

#: 의료법 부칙 <제21238호,2025.12.23> 꼴 — 공포 후 1년 = 2026-12-24(기준일 2026-11-25 뒤)
_ADD = """## 부칙 <제21000호,2024.3.5>

제1조(시행일) 이 법은 공포한 날부터 시행한다.

## 부칙 <제21238호,2025.12.23>

제1조(시행일) 이 법은 공포 후 1년이 경과한 날부터 시행한다.

제2조(경과조치) 이 법 시행 당시 신고한 자는 제34조의8제2항의 개정규정에 따라 신고한 것으로 본다.

## 부칙 <제21300호,2026.1.6>

제1조(시행일) 이 법은 2026년 7월 1일부터 시행한다. 다만, 제62조의 개정규정은 2027년 3월 1일부터 시행한다.
"""

#: 의료법 제34조 꼴(항 ①~④ 에만 <개정> · 조 머리는 [제목개정]) + 이미 시행된 항 꼬리표 · 조 바로 아래 호 · 「제N조의M」 항 · 장 머리
_TAGS: list[dict[str, str]] = [
    {"kind": "inline_tag", "anchor": "제34조 ①", "tag": "<개정 2025.12.23>"},
    {"kind": "inline_tag", "anchor": "제34조 ②", "tag": "<개정 2008.2.29, 2010.1.18, 2025.12.23>"},
    {"kind": "inline_tag", "anchor": "제34조 ③", "tag": "<개정 2025.12.23>"},
    {"kind": "reference_field", "anchor": "제34조", "tag": "[제목개정 2025.12.23]"},
    {"kind": "inline_tag", "anchor": "제20조 ③", "tag": "<개정 2024.3.5>"},
    {"kind": "inline_tag", "anchor": "제30조 ① 6. 다.", "tag": "<신설 2024.3.5>"},
    {"kind": "inline_tag", "anchor": "제62조 1.", "tag": "<개정 2026.1.6>"},
    {"kind": "inline_tag", "anchor": "제63조 1.", "tag": "<개정 2026.1.6>"},
    {"kind": "inline_tag", "anchor": "제7조 <16>", "tag": "<신설 2025.12.23>"},
    {"kind": "inline_tag", "anchor": "제23조의2 ① 2.", "tag": "<개정 2025.12.23>"},
    {"kind": "inline_tag", "anchor": "제40조", "tag": "<개정 2024.3.5>"},
    {"kind": "inline_tag", "anchor": "제1장 총칙", "tag": "<개정 2025.12.23>"},
    {"kind": "reference_field", "anchor": "제45조", "tag": "[제목개정 2025.12.23]"},
]
_BASE = "20261125"


def _main(tags: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "id": "law:med",
        "source": "law",
        "text": "# 의료법",
        "metadata": {
            "doc_kind": "law_main",
            "src": {
                "법령ID": "001788",
                "법령명_한글": "의료법",
                "법령키": "K1788",
                "시행일자": "20261002",
            },
            "amend_tags": tags,
        },
    }


def _state(key: str, tags: list[dict[str, str]] = _TAGS, base: str = _BASE) -> tuple:
    refs = X.article_tags(_main(tags)["metadata"])
    return X.article_in_force(key, refs.get(key), X.addenda_blocks(_ADD), base)


def test_versions_ex5() -> None:
    assert (X.ITEM_VERSION, X.EDIT_VERSION, X.GEN_ITEM_VERSION) == (
        "ex-item-8",
        "ex-edit-8",
        "ex-item-5",
    )
    assert X.RULES["item"] == "ex-item-8"


@pytest.mark.parametrize(
    ("anchor", "key"),
    [
        ("제34조 ①", "제34조"),
        ("제34조 ② 3.", "제34조"),
        ("제10조 ① 6. 다.", "제10조"),
        ("제62조 1.", "제62조"),
        ("제2조 4. 라.", "제2조"),
        ("제7조 <16>", "제7조"),
        ("제23조의2 ① 2.", "제23조의2"),
        ("제270조의2 3.", "제270조의2"),  # 띄어쓰기를 지운 뒤 가르면 「제270조의23」(다른 조)
        ("제13조", "제13조"),
        ("제13조의2", "제13조의2"),
        ("제1장 총칙", "제1장총칙"),  # 장 머리 — 조 열쇠가 아님(옛 동작 그대로)
        ("", ""),
    ],
)
def test_r2p_anchor_article(anchor: str, key: str) -> None:
    assert X.anchor_article(anchor) == key


def test_r2p_paragraph_tags_like_medical_act() -> None:
    # 의료법 제34조 꼴 — 항에만 <개정 2025.12.23> · 부칙 공포 후 1년 = 2026-12-24 > 기준일 → 조째 시행 전(조 단위)
    assert _state("제34조") == ("not_in_force", "20261224", False)
    # 옛 판(ex-item-7 — anchor 가 조 열쇠 그대로인 것만)이었다면 [제목개정] 뿐이라 꼬리표 없음
    old = [t for t in _TAGS if t["anchor"].replace(" ", "") == "제34조"]
    assert X.tag_dates("".join(t["tag"] for t in old)) == []
    # 음성: 기준일이 시행일 뒤면 시행
    assert _state("제34조", base="20261224")[0] == "in_force"
    assert _state("제34조", base="20261223")[0] == "not_in_force"


def test_r2p_other_anchor_shapes() -> None:
    # 조 바로 아래 호(「제62조 1.」) — 단서 「제62조의 개정규정은 2027년 3월 1일」
    assert _state("제62조") == ("not_in_force", "20270301", False)
    # 같은 덩이의 단서에 없는 조(본문 2026-07-01 ≤ 기준일) — 호 꼬리표여도 시행(음성)
    assert _state("제63조") == ("in_force", "20260701", False)
    # 항 번호 꼬리표 「제7조 <16>」
    assert _state("제7조")[0] == "not_in_force"
    # 「제23조의2 ① 2.」는 제23조의2 의 것 — 제23조 는 꼬리표 없음
    assert _state("제23조의2")[0] == "not_in_force"
    assert _state("제23조")[0] == "undated"


def test_r2p_negative_controls() -> None:
    # 이미 시행된 개정(항 꼬리표 2024.3.5 → 부칙 공포한 날 시행) — 남음
    assert _state("제20조") == ("in_force", "20240305", False)
    assert _state("제30조") == ("in_force", "20240305", False)
    # 조 열쇠 그대로인 꼬리표(옛 동작)도 그대로
    assert _state("제40조") == ("in_force", "20240305", False)
    # [제목개정]만 있는 조는 꼬리표 없음(제목만 바뀐 것 — 조 본문 시행과 무관)
    assert _state("제45조")[0] == "undated"
    # 장 머리 꼬리표(「제1장 총칙」)는 어느 조의 것도 아님
    assert _state("제1조")[0] == "undated"
    # 꼬리표가 전혀 없는 조
    assert _state("제99조")[0] == "undated"


def test_r2p_law_in_force_end_to_end() -> None:
    add = {"id": "law:med:add", "source": "law", "text": _ADD,
           "metadata": {"doc_kind": "law_addenda", "src": {"법령키": "K1788", "시행일자": "20261002"}}}  # fmt: skip

    class _A:
        def __init__(self, key: str) -> None:
            self.key = key

    arts = [_A(k) for k in ("제20조", "제34조", "제34조의2", "제62조")]
    res = X.law_in_force(_main(_TAGS), add, arts, "2026-11-25")  # type: ignore[arg-type]
    assert {k: v[0] for k, v in res.items()} == {
        "제20조": "in_force",
        "제34조": "not_in_force",
        "제34조의2": "undated",  # 「제34조 ①」은 제34조의2 의 것이 아님
        "제62조": "not_in_force",
    }


# ── 관문 결합 방식 ──


def _enc(v: Any) -> bytes:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()


def _vote(rid: str, judge: str, code: str = "") -> dict[str, str]:
    return {
        "row_id": rid,
        "judge": judge,
        "model": "합성-" + judge,
        "solved": "A",
        "verdict": "결함" if code else "통과",
        "defects": code,
        "basis": "합성 근거" if code else "",
        "judged_at": "2026-01-01T00:00:00+00:00",
        "prompt_sha256": "0" * 64,
    }


def _shard(root: Path, name: str, recs: list[dict[str, Any]]) -> None:
    (root / name).mkdir(exist_ok=True)
    (root / name / "shard_000000.jsonl.zst").write_bytes(
        zstandard.compress(b"".join(_enc(r) + b"\n" for r in recs))
    )


#: 시트 100 행(꼴 value) · 판정자 셋의 정답 결함 표시:
#: 갑 단독 6 · 을 단독 2 · 병 단독 1 · 갑+을 1 · 갑+병 2 · 을+병 1 · 셋 모두 1 · 쉬움(바): 갑+을+병 3 · 갑 단독 4
_ANS = {"갑": 6, "을": 2, "병": 1, "갑을": 1, "갑병": 2, "을병": 1, "갑을병": 1}
_EASY = {"갑을병": 3, "갑": 4}


def _sheet(root: Path, judges: str) -> tuple[str, str, Any]:
    rids = ["row:" + hashlib.sha256(f"r{i}".encode()).hexdigest()[:20] for i in range(100)]
    marks: dict[str, dict[str, str]] = {r: {} for r in rids}
    i = 0
    for who, n in _ANS.items():
        for _ in range(n):
            for j in who:
                marks[rids[i]][j] = "나"
            i += 1
    for who, n in _EASY.items():
        for _ in range(n):
            for j in who:
                marks[rids[i]][j] = ",".join(x for x in (marks[rids[i]].get(j), "바") if x)
            i += 1
    rules = dict(X.RULES)
    _shard(
        root,
        "rows",
        [{"row_id": r, "question": "합성 발문", "options": list("가나다라")} for r in rids],
    )
    _shard(root, "key", [{"row_id": r, "item_id": f"it{n}", "kind": "value", "source": "law", "key": "A",
                          "rules": rules} for n, r in enumerate(rids)])  # fmt: skip
    (root / "sheet.json").write_bytes(_enc({"frame": "exam_item"}))
    votes = [_vote(r, j, marks[r].get(j, "")) for j in judges for r in rids]
    fp = root / f"filled-{judges}.jsonl"
    fp.write_bytes(b"".join(_enc(v) + b"\n" for v in votes))
    return (
        str(fp),
        hashlib.sha256(fp.read_bytes()).hexdigest(),
        G.F.Input("exam_review", "합성", "1" * 64, root, {}),
    )


def _gate(root: Path, judges: str, **kw: Any) -> tuple[Any, list[Any]]:
    path, sha, sheet = _sheet(root, judges)
    rv, bad, _k = G.gate(
        path, sha, sheet, "law", ["value"], 80, {"answer": 0.05, "easy": 0.20}, **kw
    )
    return rv, bad


def test_combine_constants_match_params() -> None:
    assert G.COMBINES == ("union", "majority", "all")
    assert G.COMBINE_DEFAULT == P.EXAM_REVIEW_COMBINE == "union"
    assert P.ExamParams.model_fields["review_combine"].default == "union"
    assert "review_combine" in P.COMMAND_KEYS["exam"]
    # exam 만(시트·풀·생성판 명령은 받지 않음)
    assert "review_combine" not in P.COMMAND_KEYS["exam_pool"]


def test_combine_three_judges(tmp_path: Path) -> None:
    got = {}
    for c in G.COMBINES:
        rv, bad = _gate(tmp_path, "갑을병", combine=c)
        assert bad == []
        got[c] = (
            rv.info["sheet_total"]["answer"],
            rv.info["sheet_total"]["easy"],
            rv.info.get("combine"),
        )
    # 정답 결함: union = 14 · 셋 중 둘 = 갑을1 + 갑병2 + 을병1 + 셋1 = 5 · 모두 = 1 / 쉬움: union 7 · 둘 3 · 모두 3
    assert got == {"union": (14, 7, None), "majority": (5, 3, "majority"), "all": (1, 3, "all")}
    rv, _ = _gate(tmp_path, "갑을병", combine="majority")
    assert rv.info["reviewers_required"] == 3


def test_combine_two_judges(tmp_path: Path) -> None:
    rv, bad = _gate(tmp_path, "갑을", combine="union")
    assert (
        bad == [] and rv.info["sheet_total"]["answer"] == 6 + 2 + 1 + 2 + 1 + 1
    )  # 갑·을이 낀 행(병 단독 1 뺌)
    rv, bad = _gate(tmp_path, "갑을", combine="all")
    assert bad == [] and rv.info["sheet_total"]["answer"] == 2  # 갑을 1 + 갑을병 1
    # majority 는 판정자 ≥ 3 — 모자라면 review_mismatch(param_invalid 아님 · 관문 꼴 거부)
    rv, bad = _gate(tmp_path, "갑을", combine="majority")
    assert [b.error for b in bad] == ["review_mismatch"]
    assert "3명" in bad[0].message and "2명" in bad[0].message
    assert rv.status == "pending"


def test_combine_default_is_union_bytes(tmp_path: Path) -> None:
    # 기본값(인자 없음) = union — info 바이트가 명시 union 과 같고 combine 칸이 없음(옛 산출과 같은 꼴)
    a, _ = _gate(tmp_path, "갑을병")
    b, _ = _gate(tmp_path, "갑을병", combine="union")
    ja = json.dumps(a.info, ensure_ascii=False, sort_keys=True, default=str)
    jb = json.dumps(b.info, ensure_ascii=False, sort_keys=True, default=str)
    assert ja == jb and "combine" not in a.info
    assert a.info["reviewers_required"] == G.EX_REVIEWERS_V1 == 2
    # 옛 row_classes(합집합)와 같은 결과
    rows = [
        json.loads(x)
        for x in Path(_sheet(tmp_path, "갑을병")[0]).read_text(encoding="utf-8").splitlines()
    ]
    ans, easy = G.row_classes(rows)
    old_ans: dict[str, bool] = {}
    for r in rows:
        cls = {X.EX_DEFECT_CLASS_V1.get(c) for c in G.codes_of(r["defects"])}
        old_ans[r["row_id"]] = old_ans.get(r["row_id"], False) or X.CLASS_ANSWER in cls
    assert ans == old_ans


def test_combine_failed_message_names_method(tmp_path: Path) -> None:
    # 판정자 셋 · 엄한 기준(0.01)으로 탈락시켜 회복 글을 봄 — union 은 옛 글(결합 방식 말 없음)
    path, sha, sheet = _sheet(tmp_path, "갑을병")
    for c, want in (("union", False), ("majority", True), ("all", True)):
        rv, bad, _k = G.gate(path, sha, sheet, "law", ["value"], 80, 0.01, combine=c)
        assert bad == [] and "value" in rv.failed
        why = rv.info["by_kind"]["value"]["why"]
        assert ("결함 = 판정자" in why) is want


def test_combined_rule() -> None:
    assert [G.combined(m, 3, "majority") for m in range(4)] == [False, False, True, True]
    assert [G.combined(m, 2, "all") for m in range(3)] == [False, False, True]
    assert [G.combined(m, 2, "union") for m in range(3)] == [False, True, True]
    assert G.combined(2, 4, "majority") is False  # 절반 넘게(4 명이면 3)
    with pytest.raises(ValueError):
        G.combined(1, 2, "any")


def test_params_reject_unknown_combine() -> None:
    from pydantic import ValidationError  # noqa: PLC0415

    fields = P.ExamParams.model_fields["review_combine"]
    assert fields.annotation == P.ReviewCombine
    with pytest.raises(ValidationError) as e:
        P.TrainsetParams.model_validate({"review_combine": "any"})
    assert ("review_combine",) in [tuple(x["loc"]) for x in e.value.errors()]
