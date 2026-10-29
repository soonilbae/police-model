# SPDX-License-Identifier: Apache-2.0
"""prep 본문 규칙 단위 시험 — 괘선 표(box-1)·PII(pii-1)·표시 폭·방언 검사(docs/tools/prep.md §3.2·§3.3, PR-01·PR-02)."""

from __future__ import annotations

import prep_fixture as F
import pytest
from pmodel_prep import textrules as T
from pmodel_prep.rules import ANNEX_FORM_REASON, clean_doc

MULTI = F.load_upstream_module().FINE_TABLE  # 「기록 누락 / (반복)」 두 줄 칸 — multiline_cell
FINE = F.load_upstream_module().box_table(
    [[["위반행위"], ["과태료"]], [["신고 지연"], ["10만원"]], [["기록 누락"], ["20만원"]]], [6, 6]
)  # 칸마다 한 줄 — 표시 폭으로만 열이 맞는 한글 표
MERGED = F.load_upstream_module().MERGED_TABLE


def _table(rows: list[str]) -> str:
    return "```text\n" + "\n".join(rows) + "\n```"


def test_display_width_v1():
    assert T.display_col_v1("가") == 2
    assert T.display_col_v1("a") == 1
    assert T.display_col_v1("┃│─") == 6  # 괘선 글자는 east_asian_width A → 2칸
    assert T.display_col_v1("é") == 1  # 결합 글자 0
    assert T.display_col_v1("​") == 0
    assert T.display_col_v1("Ａ") == 2  # 전각 F


def test_pr01_fine_table_to_gfm_by_display_width():
    new, n, kept = T.normalize_boxes("앞 문단\n" + FINE + "\n뒤 문단", convert=True)
    assert n == 1 and sum(kept.values()) == 0
    assert (
        "| 위반행위 | 과태료 |\n| --- | --- |\n| 신고 지연 | 10만원 |\n| 기록 누락 | 20만원 |"
        in new
    )
    assert (
        "앞 문단\n\n| 위반행위" in new and "| 20만원 |\n\n뒤 문단" in new
    )  # 앞뒤 빈 줄(GFM 흡수 방지)
    assert T.dialect_problems(new) == []
    assert T.box_blocks(new) == []


def test_pr01b_multiline_cell_kept_bytes_unchanged():
    """D2-0189 ⑫: 칸 하나가 두 줄 이상이면 잇지 않고 원문 블록 그대로 + kept.multiline_cell."""
    text = "앞\n\n" + MULTI + "\n\n뒤"
    new, n, kept = T.normalize_boxes(text, convert=True)
    assert n == 0 and kept["multiline_cell"] == 1 and new == text


def test_pr01_merged_cell_kept_irregular():
    new, n, kept = T.normalize_boxes(MERGED, convert=True)
    assert n == 0 and kept["irregular_columns"] == 1 and new == MERGED


def test_pr01_negative_codepoint_columns_would_drop_korean_table(monkeypatch):
    """음성 대조: 열 위치를 코드포인트로 세면(시험 분기) 한글 칸 표가 irregular_columns 로 빠진다 — 시험이 그 차이를 잡음."""
    monkeypatch.setattr(T, "char_width_v1", lambda ch: 1)
    _new, n, kept = T.normalize_boxes(FINE, convert=True)
    assert n == 0 and kept["irregular_columns"] == 1


def test_keep_reasons_closed_list():
    single = _table(["┏━━━━━━┓", "┃설명 문장  ┃", "┗━━━━━━┛"])
    no_border = _table(["┃가  │나  ┃", "┃다  │라  ┃"])
    nested = _table(["┏━━━━━━━━┓", "┃┌──┐ │ x ┃", "┗━━━━━━━━┛"])
    stacked = _table(["┏━━┯━━┓", "┃가│나┃", "┗━━┷━━┛", "┏━━┯━━┓", "┃다│라┃", "┗━━┷━━┛"])
    vmerge = _table(["┏━━┯━━┓", "┃가│나┃", "┃  ├──┨", "┃  │다┃", "┗━━┷━━┛"])
    text = "\n\n".join([single, no_border, nested, stacked, vmerge])
    new, n, kept = T.normalize_boxes(text, convert=True)
    assert n == 0 and new == text
    assert kept == {
        "irregular_columns": 1,
        "single_column": 1,
        "no_row_border": 1,
        "nested_box": 2,
        "multiline_cell": 0,
        "config_keep": 0,
    }


def test_config_keep_judges_nothing_counts_all():
    text = FINE + "\n\n" + MERGED
    new, n, kept = T.normalize_boxes(text, convert=False)
    assert new == text and n == 0 and kept["config_keep"] == 2 and sum(kept.values()) == 2


def test_list_item_block_reindented_and_pipe_escaped():
    body = _table(["┏━━━┯━━━┓", "┃a|b   │c     ┃", "┠───┼───┨", "┃1     │2     ┃", "┗━━━┷━━━┛"])
    indented = "- 1. 항목\n" + "\n".join("    " + ln for ln in body.split("\n"))
    new, n, _ = T.normalize_boxes(indented, convert=True)
    assert n == 1
    assert "\n\n    | a\\|b | c |\n    | --- | --- |\n    | 1 | 2 |" in new
    assert T.dialect_problems(new) == []


def test_glyphs_preserved_in_gfm():
    new, _n, _ = T.normalize_boxes(FINE, convert=True)
    before = sum(1 for c in FINE if not c.isspace() and not T.is_box(c) and c != "`") - len("text")
    after = sum(1 for c in new if not c.isspace() and c not in "|-")
    assert before == after


PII_TEXT = (
    "원고(주민등록번호 991231-1000000, 연락처 010-0000-0000, 전자우편 tester99@example.invalid)는 "
    "가상치안질서법 제12조의2 제3항에 따른 기록에 의하면 2019구단99005 사건의 처분은 적법하다. "
    "외국인 900101-5123456, 사무실 (02) 123-4567, 계좌 110-123-456789, 날짜 2024-01-15, 면허 11-22-333333-44, "
    "여권 M12345678, 주소 서울특별시 종로구 세종대로 209."
)


def test_pr02_mask_and_protect():
    out, masked, prot = T.mask(PII_TEXT, F.CONFIG_PII, F.CONFIG_KEEP)
    for cat, n in {
        "resident_id": 1,
        "foreigner_id": 1,
        "phone": 2,
        "email": 1,
        "account": 1,
        "driver_license": 1,
        "passport": 1,
        "street_address": 1,
    }.items():
        assert masked[cat] == n, (cat, masked)
    assert masked["vehicle_plate"] == 0
    assert "2019구단99005" in out and "제12조의2 제3항" in out and "2024-01-15" in out
    assert "991231" not in out and "010-0000" not in out and "@" not in out
    assert prot["case_number"] == 1 and prot["statute_citation"] >= 1
    assert T.residual(out, F.CONFIG_PII, F.CONFIG_KEEP) == {}
    assert T.marker_counts(out) == {k: v for k, v in masked.items() if v}
    assert T.mask(PII_TEXT, F.CONFIG_PII, F.CONFIG_KEEP) == (out, masked, prot)  # 결정적


def test_pr02_negative_case_number_without_protection_is_eaten():
    """음성 대조: 사건번호 보호를 끄면(pii_keep 비움) 같은 글이 달라진다 — 보호가 실제로 일함을 보임."""
    t = "번호 2024-12-345 와 2019구단99005"
    kept, _m, _p = T.mask(t, F.CONFIG_PII, F.CONFIG_KEEP)
    assert "2019구단99005" in kept
    plain, _m2, prot = T.mask("제12조의2 제3항 02-123-4567", F.CONFIG_PII, [])
    assert prot == {"case_number": 0, "statute_citation": 0} and "[PII:phone]" in plain


def test_vehicle_plate_vs_case_number_precedence():
    """판 1 계약 문안: 보호 꼴이 먼저 — 「연도 2~4자리 + 한글 1~3자 + 숫자」 꼴의 차량 번호는 사건번호 꼴로 보호되어 가려지지 않음(계약 질문)."""
    out, masked, prot = T.mask("순찰차 99가9999", F.CONFIG_PII, F.CONFIG_KEEP)
    assert out == "순찰차 99가9999" and masked["vehicle_plate"] == 0 and prot["case_number"] == 1
    out2, masked2, _ = T.mask("순찰차 99가9999", F.CONFIG_PII, ["statute_citation"])
    assert masked2["vehicle_plate"] == 1 and out2 == "순찰차 [PII:vehicle_plate]"


@pytest.mark.parametrize("s", ["제14조의2", "2024년12월", "제3조 제2항"])
def test_case_number_not_statute_or_date(s):
    assert not [x for x in T.protected_spans(s, ["case_number"])]


def test_dialect_catches_broken_table():
    bad = "| a | b |\n| --- | --- |\n| 1 |\n"
    assert any(p.startswith("(c)") for p in T.dialect_problems(bad))
    assert T.dialect_problems("```text\n열린 채") == ["(b) 코드 울타리 짝이 맞지 않음"]


def _annex_rec(doc_kind: str, *, gu: str | None = None, triage: str | None = None) -> dict:
    src: dict = {}
    if gu is not None:
        src["별표구분"] = gu
    return {
        "id": "t:1",
        "text": "본문",
        "source": "law",
        "metadata": {
            "doc_kind": doc_kind,
            "src": src,
            "triage": {"exclude_reason": triage} if triage else {},
        },
    }


def _excl(rec: dict) -> str | None:
    out, _st = clean_doc(rec, pii_mask=[], pii_keep=[], box_convert=False)
    return out["labels"]["exclude_reason"]


def test_pr13_annex_form():
    """D2-0247: 별표만 학습, 서식은 annex_form, 부칙은 넣음. 상류 empty_body 가 앞선다."""
    assert _excl(_annex_rec("law_annex", gu="별표")) is None
    assert _excl(_annex_rec("admrul_annex", gu="별표")) is None
    assert _excl(_annex_rec("law_annex", gu="서식")) == ANNEX_FORM_REASON
    assert _excl(_annex_rec("law_annex", gu="별지")) == ANNEX_FORM_REASON
    assert _excl(_annex_rec("admrul_annex", gu="부록")) == ANNEX_FORM_REASON
    assert _excl(_annex_rec("law_annex", gu="도식")) == ANNEX_FORM_REASON
    assert _excl(_annex_rec("law_addenda")) is None
    assert _excl(_annex_rec("admrul_addenda")) is None
    assert _excl(_annex_rec("law_main")) is None
    assert _excl(_annex_rec("law_annex", gu="서식", triage="empty_body")) == "empty_body"
    assert _excl(_annex_rec("law_annex")) is None  # 별표구분 없음 → 별표로 침
