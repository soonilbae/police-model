# SPDX-License-Identifier: Apache-2.0
"""D2-0421: 비정본 문서의 질문 줄기 일치에도 원천 인용 판정(§17.7 갈래 2)을 적용한다.

가짜 대조 행만 쓴다(평가 글자 없음). 행 꼴은 test_cross_citation_coverage.match_row 와 같다:
[평가 문항 번호, 종류, 평가 좌표 a, b, 학습 단위 id, 단위 종류, 원천, 정본 여부, 보존 문서 여부, 칸, 학습 좌표 s, e, 길이, 정답 여부, 입력 번호, 구간 번호]."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pmodel_core import runner, spec
from pmodel_prep import cross as CX
from test_cross_citation_coverage import match_row

OVER = 10
SEG_LEN = 100  # 평가 줄기의 원래 글 길이(가짜)


def _row(ident: str, a: int, b: int, *, ei: int = 0, **kw: Any) -> list:
    r = match_row(ident, kind="stem", start=a, end=b, **kw)
    r[0] = ei
    return r


def run(
    tmp_path: Path,
    rows: list[list],
    *,
    sources: list[str] | None = None,
    seg_len: int | None = SEG_LEN,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """phase_eval 을 가짜 색인으로 돌려 (표시, 셈 st, 인용 줄기 셈) 을 돌려줌. seg_len None = 색인에 줄기 길이가 없는 옛 내부 행."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    n = max((r[0] for r in rows), default=0) + 1
    ix = SimpleNamespace(refs=[f"{i:012x}" for i in range(n)], sources=sources or ["evalsrc"] * n)
    if seg_len is not None:
        top = max((r[15] for r in rows if len(r) > 15 and r[15] is not None), default=0)
        ix.segs = [SimpleNamespace(nmap=SimpleNamespace(text="가" * seg_len))] * (top + 1)
    cp = SimpleNamespace(
        ix=ix,
        p=SimpleNamespace(eval_overlap=SimpleNamespace(citation_doc_count_over=OVER)),
        cleans=[SimpleNamespace(m={"content_id": "merkle:sha256:" + "0" * 64})],
        qas=[SimpleNamespace(m={"content_id": "merkle:sha256:" + "1" * 64})],
    )
    folder = tmp_path / "A"
    folder.mkdir()
    for r in rows:  # 평가 문항 번호 % 분할 수 → 그 분할 파일
        with open(folder / f"matches_{r[0] % CX.P_PART:03d}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
    res = CX.phase_eval(cp, tmp_path)
    marks: dict[str, Any] = {}
    for path in sorted((tmp_path / "E").glob("run_*.jsonl")):
        for row in map(json.loads, path.read_text().splitlines()):
            marks[row["id"]] = row["eval"]
    return marks, res["st"], res["citation_stem_by_eval_source"]


def test_short_quote_in_noncanonical_doc_is_counted_only(tmp_path: Path) -> None:
    """정본 문서가 통째 포함하는 짧은 인용 줄기 → 표시 없이 셈만(prep.eval_overlap_spans 의 citation 갈래)."""
    marks, st, cite = run(tmp_path, [_row("law", 10, 55, canonical=True), _row("manual", 10, 55)])
    assert marks == {}
    assert st["citation_under_80"] == 2
    assert cite == {"evalsrc": {"spans": 2, "eval_items": 1, "docs": 2, "docs_noncanonical": 1}}


@pytest.mark.parametrize(
    ("canon_end", "doc_end", "item"),
    [(None, 49, False), (None, 50, True), (20, 69, False), (20, 70, True)],
)
def test_outside_canonical_share_boundary_is_half(
    tmp_path: Path, canon_end: int | None, doc_end: int, item: bool
) -> None:
    """줄기의 절반 이상이 정본 밖이면(0.5 포함) 문서 열한 개가 같은 구간을 덮어도 item — 재게시 의심. 0.49 는 인용."""
    rows = [_row(f"doc-{i:02d}", 0, doc_end) for i in range(OVER + 1)]
    if canon_end is not None:
        rows.append(_row("law", 0, canon_end, canonical=True))
    marks, st, _ = run(tmp_path, rows)
    ids = [f"doc-{i:02d}" for i in range(OVER + 1)]
    if item:
        assert {marks[i]["kind"] for i in ids} == {"item"}
        assert st.get("citation_under_80", 0) + st.get("citation_80_plus", 0) == (
            0 if canon_end is None else 1  # 정본 문서 자체만 셈
        )
    else:
        assert marks == {}
        assert st["citation_under_80"] == len(rows)


@pytest.mark.parametrize(("n_docs", "citation"), [(OVER, False), (OVER + 1, True)])
def test_repeated_quote_threshold_for_documents(
    tmp_path: Path, n_docs: int, citation: bool
) -> None:
    """정본 포함이 아니어도 서로 다른 학습 문서가 문턱(citation_doc_count_over) 넘게 같은 구간을 덮으면 인용 — 정본 밖 비율(0.3)이 작을 때."""
    marks, st, _ = run(tmp_path, [_row(f"doc-{i:02d}", 10, 40) for i in range(n_docs)])
    if citation:
        assert marks == {}
        assert st["citation_under_80"] == n_docs
    else:
        assert {m["kind"] for m in marks.values()} == {"item"}


def test_reserved_documents_do_not_count_for_frequency(tmp_path: Path) -> None:
    rows = [_row(f"doc-{i:02d}", 10, 40) for i in range(OVER)] + [
        _row("reserved", 10, 40, reserved=True)
    ]
    marks, _, _ = run(tmp_path, rows)
    assert {m["kind"] for m in marks.values()} == {"item"}  # 보존 문서는 빈도에서 빠져 문서 10 개뿐


def test_canonical_document_itself_unchanged(tmp_path: Path) -> None:
    """D2-0370: 정본 문서 자체는 줄기가 다른 정본에 없어도 인용 셈만 — 보존 문서여도."""
    marks, st, cite = run(
        tmp_path,
        [
            _row("law", 0, 100, canonical=True),
            _row("law-reserved", 0, 100, canonical=True, reserved=True),
        ],
    )
    assert marks == {}
    assert st["citation_80_plus"] == 2
    assert cite["evalsrc"]["docs_noncanonical"] == 0


def test_qa_record_stem_rules_unchanged(tmp_path: Path) -> None:
    """QA 기록의 줄기는 정본 포함·문서 되풀이와 무관하게 item(정답이 같은 기록에 있으면 item_answer) — 기록은 「문서」 셈에 안 들어감."""
    rows = [_row("law", 0, 50, canonical=True), _row("qa-a", 0, 50, unit="record")]
    rows += [_row("qa-b", 0, 50, unit="record", answer=True)]
    rows += [_row(f"doc-{i:02d}", 0, 50) for i in range(OVER + 1)]
    marks, _, cite = run(tmp_path, rows)
    assert marks["qa-a"]["kind"] == "item" and marks["qa-b"]["kind"] == "item_answer"
    assert not any(k.startswith("doc-") for k in marks)
    assert cite["evalsrc"]["docs"] == 1 + OVER + 1


def test_canonical_of_another_segment_is_not_a_basis(tmp_path: Path) -> None:
    """정본 대조는 같은 평가 구간 안에서만(D2-0345) — 다른 구간의 같은 좌표 정본은 인용 근거가 아님."""
    marks, _, _ = run(
        tmp_path, [_row("law", 0, 30, canonical=True, segment=1), _row("manual", 0, 30, segment=2)]
    )
    assert marks["manual"]["kind"] == "item"


def test_pieces_of_one_document_are_unioned_not_summed(tmp_path: Path) -> None:
    """한 문서가 줄기를 여러 곳에서 일치해도 정본 밖 길이는 합집합으로 — [0,30)·[20,55) 합집합 55 − 정본 [0,10) = 45 → 0.45(합계로 세면 0.55 → item)."""
    rows = [_row("law", 0, 10, canonical=True), _row("copy", 0, 30), _row("copy", 20, 55)]
    rows += [
        _row(f"other-{i:02d}", 0, 100) for i in range(OVER)
    ]  # 두 구간 모두 문서 열한 개가 덮게
    marks, _, _ = run(tmp_path, rows)
    assert "copy" not in marks
    assert marks["other-00"]["kind"] == "item"  # 이 문서들은 자기 줄기 전체(정본 밖 0.9)


def test_legacy_rows_without_index_use_farthest_match_end(tmp_path: Path) -> None:
    """색인·구간 번호가 없는 옛 내부 행: 줄기 길이 = 가장 먼 일치 끝(60) — 정본 [0,20) 밖 40/60 = 0.67 → item."""
    rows = [_row("law", 0, 20, canonical=True, legacy=True), _row("copy", 0, 60, legacy=True)]
    marks, _, _ = run(tmp_path, rows, seg_len=None)
    assert marks["copy"]["kind"] == "item"


def test_citation_count_by_eval_source_across_partitions(tmp_path: Path) -> None:
    """「법조문 인용 문항」 셈: 평가 원천별 구간·문항·문서 수. 문서는 평가 문항 분할이 달라도 한 번만 센다(합집합)."""
    rows = [
        _row("law", 0, 50, canonical=True, ei=0),
        _row("manual", 0, 50, ei=0),
        _row("law", 0, 50, canonical=True, ei=1),
        _row("manual", 0, 50, ei=1),
        _row("law", 0, 50, canonical=True, ei=2),
        _row("manual", 0, 50, ei=2),
    ]
    marks, _, cite = run(tmp_path, rows, sources=["final2026", "final2026", "other"])
    assert marks == {}
    assert cite == {
        "final2026": {"spans": 4, "eval_items": 2, "docs": 2, "docs_noncanonical": 1},
        "other": {"spans": 2, "eval_items": 1, "docs": 2, "docs_noncanonical": 1},
    }


def test_pure_functions() -> None:
    f = CX.stem_doc_class
    base = {"citation_doc_count_over": 10}
    assert (
        f(contained_in_canonical=True, n_distinct_docs_covering=1, outside_share=0.0, **base)
        == "citation"
    )
    assert (
        f(contained_in_canonical=False, n_distinct_docs_covering=11, outside_share=0.2, **base)
        == "citation"
    )
    assert (
        f(contained_in_canonical=False, n_distinct_docs_covering=10, outside_share=0.2, **base)
        == "item"
    )
    assert (
        f(contained_in_canonical=True, n_distinct_docs_covering=50, outside_share=0.5, **base)
        == "item"
    )
    assert CX.stem_outside_share([(0, 60)], [(0, 20)], 100) == 0.4
    assert CX.stem_outside_share([(0, 30), (20, 55)], [(0, 10)], 100) == 0.45
    assert CX.stem_outside_share([(0, 10)], [(0, 100)], 100) == 0.0
    assert CX.stem_outside_share([(10, 20)], [], 0) == 10.0  # 길이 0 은 1 로 나눔


def test_negative_controls_old_behaviours_are_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조: 옛 동작으로 되돌린 사본이 위 시험에 걸린다 — ① 비정본 문서의 줄기는 언제나 item ② 정본 밖 비율을 안 봄 ③ 구간 합계(합집합 아님)."""
    orig_class, orig_share = CX.stem_doc_class, CX.stem_outside_share

    monkeypatch.setattr(CX, "stem_doc_class", lambda **_kw: "item")
    with pytest.raises((AssertionError, KeyError)):
        test_short_quote_in_noncanonical_doc_is_counted_only(tmp_path / "m1")

    monkeypatch.setattr(
        CX, "stem_doc_class", lambda **kw: orig_class(**{**kw, "outside_share": 0.0})
    )
    with pytest.raises((AssertionError, KeyError)):
        test_outside_canonical_share_boundary_is_half(tmp_path / "m2", None, 50, True)
    monkeypatch.setattr(CX, "stem_doc_class", orig_class)

    def summed(own: list[tuple[int, int]], canonical: list[tuple[int, int]], seg_len: int) -> float:
        return sum(orig_share([piece], canonical, seg_len) for piece in own)

    monkeypatch.setattr(CX, "stem_outside_share", summed)
    with pytest.raises((AssertionError, KeyError)):
        test_pieces_of_one_document_are_unioned_not_summed(tmp_path / "m3")


def test_negative_control_qa_stem_given_the_document_rule_is_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """음성 대조 ④: QA 기록의 줄기에도 문서 규칙(정본 포함 → 인용)을 적용한 사본(분기 한 줄을 끈 것)은 QA 기록 시험에 걸린다."""
    source = inspect.getsource(CX._e_task)
    needle = 'if kind == "stem" and r[5] != "doc":'
    assert needle in source
    scope = dict(CX.__dict__)
    exec(compile(source.replace(needle, "if False:"), "<qa-stem-mutant>", "exec"), scope)  # noqa: S102
    monkeypatch.setattr(CX, "_e_task", scope["_e_task"])
    with pytest.raises((AssertionError, KeyError)):
        test_qa_record_stem_rules_unchanged(tmp_path / "m4")


def test_compat_is_limited_to_clean_so_old_clean_marks_are_stale() -> None:
    """D2-0421·D2-0418·D2-0422: cross 의 표시 겹 바이트가 바뀐 판이라 cross 의 옛 산출(clean_marks)은 「끝남(호환)」이 아니고 낡음이다.
    clean 의 출력 규칙은 불변이라 clean 은 호환 — `[compat].commands = ["clean"]`. cross 를 목록에 넣으려면 cross 의 옛 산출이 없다는 근거와 함께."""
    decl = spec.load_tool(Path(__file__).resolve().parents[1] / "tool.toml")
    assert not decl.problems and decl.compatible_from == 2 and decl.compat_commands == ("clean",)

    def comp(cv: int, cmd: str) -> dict:
        return {
            "contract_version": cv,
            "tool_version": "0.1.0",
            "source_digest": f"d{cv}",
            "command": cmd,
            "params": {"a": 1},
        }

    assert runner._compat_why(decl, comp(2, "clean"), comp(2, "clean")), "clean 의 옛 산출은 호환"
    assert runner._compat_why(decl, comp(2, "cross"), comp(2, "cross")) is None, (
        "cross 의 옛 산출(옛 clean_marks)은 낡음"
    )
    assert runner._compat_why(decl, comp(2, "clean"), comp(2, "cross")) is None
