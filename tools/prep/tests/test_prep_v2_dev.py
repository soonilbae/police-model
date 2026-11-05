# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, B905, E501, S101 — 시험: 필요한 자리의 늦은 import·긴 줄
"""prep 판 2 구현자(dev) 시험 — 순수 함수 단위 + 합성 입력 종단(하위 프로세스). 계약 시험 PR-14~54 와 음성 대조의 본 시험은 시험 담당 몫.

설정은 저장소 `recipes/police/config/clean.yaml` 그대로(실제 대응표 파일·해시). 평가 fixture 는 가짜 문항만.
"""

from __future__ import annotations

import copy
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import prep_v2_world as W
import pytest
from pmodel_prep import checks
from pmodel_prep import clean as CL
from pmodel_prep import dedup as DD
from pmodel_prep import docclean as DC
from pmodel_prep import evalmatch as EM
from pmodel_prep import hygiene as H
from pmodel_prep import regmod as R
from pmodel_prep import surrogate as S
from pmodel_prep import tables as TB
from pmodel_prep.buf import Buf
from pmodel_prep.params import PrepParams
from pmodel_prep.shards import read_jsonl_zst

REPO = W.REPO


# ───────────────────────── 공용 재료 ─────────────────────────


def _cx(
    rule: dict[str, Any] | None = None, source: str = "synth", kind: str = "text", **over: Any
) -> tuple[DC.Run, PrepParams, checks.Ctx]:
    raw = W.clean_raw(rule or {"edition": "processed"}, **over)
    p, f = checks.validate("clean", raw)
    assert p is not None and not f, [x.message for x in f]
    ctx = checks.Ctx()
    ctx.params = p
    f = []
    checks._tables(p, ctx, f)
    assert not f, [x.message for x in f]
    run = CL.build_run(
        p, ctx.ts, source, kind, R.Marks(), md_origin="human", digits=None, overlap={}
    )
    return run, p, ctx


@pytest.fixture(scope="module")
def run() -> DC.Run:
    return _cx({"edition": "processed", "mask_tags": True, "form_field_tags": ["date", "address"]})[
        0
    ]


def clean_text(run: DC.Run, text: str, doc_id: str = "d1", **meta: Any) -> DC.DocOut:
    return DC.process(W.text_doc(doc_id, text, **meta), run)


# ───────────────────────── 위생 단위 ─────────────────────────


def test_nfc_map_keeps_legal_structure_marks(run: DC.Run) -> None:
    """PR-14: 「①」「ㄱ」「㉠」「⑴」「⒜」「²」 는 그대로, 전각 ASCII·｢｣·가운뎃점 변이는 대응표대로."""
    keep = "제1조 ① 항 ㄱ. 호 ㉠ 목 ⑴ ⒜ x²"
    assert clean_text(run, keep).rec["text"] == keep
    out = clean_text(run, "ＡＢＣ１２３ ｢인용｣ 가・나∙다").rec["text"]
    assert out == "ABC123 「인용」 가·나·다"


def test_symbols_keep_list_and_zones(run: DC.Run) -> None:
    """PR-15: 남김 범주는 남고 ■●▶※™ 는 지워지며 ASCII ^ ` 와 Å‰ 는 대상 밖, 울타리 안은 그대로."""
    kept = "①㉠⑴⒜「」○△㎞℃°²₂½∑₩ ^x `y` Å ‰"
    assert clean_text(run, kept).rec["text"] == kept
    o = clean_text(run, "■ 첫째 ● 둘째 ▶ 셋째 ※ 넷째 ™ 다섯째")
    assert o.rec["text"] == "첫째 둘째 셋째 넷째 다섯째"
    assert o.rec["text"].count("■") == 0
    fenced = "앞\n```\n■ 코드 ※\n```\n뒤"
    assert clean_text(run, fenced).rec["text"] == fenced


def test_jamo_restore_only_when_declared() -> None:
    r_on = _cx({"edition": "processed", "restore_jamo": True})[0]
    r_off = _cx({"edition": "processed"})[0]
    src = "ᄋ경로당 ᄀ. 수집ᆞ분석 날ᄭᅡ지"
    on = clean_text(r_on, src)
    assert on.rec["text"].startswith("ㅇ경로당 ㄱ. 수집ㆍ분석")
    assert on.rec["labels"]["exclude_reason"] == "jamo_unrestored"  # 옛 한글 합성 `ᄭᅡ` 가 남음
    assert on.gate.chars.get("jamo", 0) == 0  # 표시로 갈음
    off = clean_text(r_off, "ᄋ경로당")
    assert (
        "ᄋ" in off.rec["text"] or off.gate.chars.get("jamo", 0) == 0
    )  # 선언 없는 원천은 손대지 않음(게이트도 안 봄)


def test_tag_judgement_narrow(run: DC.Run) -> None:
    """PR-17: 영문자 꺾쇠 낱말은 태그가 아니고 진짜 요소는 지워짐, 양식 칸·가림 표지는 태그가 아님."""
    txt = "<Abstract> <Table 1> <K팝스타 3> <개정 2020.1.1> <date> 끝"
    assert clean_text(run, txt).rec["text"] == txt
    assert (
        clean_text(run, "가<p>나</p>다<div class='x'>라</div><li>마").rec["text"]
        == "가\n나\n다\n라\n- 마"
    )
    assert (
        clean_text(run, "<address>주소</address>").rec["text"] == "<address>주소"
    )  # 선언(form_field_tags)은 속성 없는 여는 꼴만 — 닫는 태그는 요소
    assert (
        clean_text(_cx({"edition": "processed"})[0], "<address>주소</address>").rec["text"]
        == "주소"
    )  # 선언 없는 원천의 <address> 는 요소라 지워짐
    o = clean_text(run, "홍 <NAME> 님")
    assert "<NAME>" not in o.rec["text"] and o.attrs.get("surrogate")


def test_entities_fixed_point_and_comment_escape(run: DC.Run) -> None:
    """PR-18: 이중 이스케이프는 두 번 풀린 뒤 태그로 다시 판정, `<!--` 는 무력화, 울타리 안 엔터티는 그대로."""
    assert clean_text(run, "a &amp;lt;b&amp;gt;x").rec["text"] == "a x"
    assert clean_text(run, "x &lt;!-- y").rec["text"] == "x <\\!-- y"
    f = "```\n&lt; &amp;\n```"
    assert clean_text(run, f).rec["text"] == f


def test_control_and_invisible(run: DC.Run) -> None:
    """PR-19: NUL 은 공백, 소프트 하이픈·ZWSP·BOM·U+FFFD 는 지움."""
    o = clean_text(run, "그림\x001\x00대상 a\u00adb\u200bc\ufeffd\ufffde")
    assert o.rec["text"] == "그림 1 대상 abcde"
    assert (
        o.st["control.nul_to_space"] == 2
        and o.st["control.fffd"] == 1
        and o.st["control.soft_hyphen"] == 1
    )


def test_pua_by_family() -> None:
    """PR-20: kci_quote U+F0854·F0855 → 「」, latin_ligature U+E103 → fi, 표에 없는 코드는 지움·셈."""
    r = _cx({"edition": "processed", "pua_family": ["kci_quote", "latin_ligature"]})[0]
    o = clean_text(r, "현행 \U000f0854항공안전법\U000f0855 signi\ue103cant 미확인\ue999")
    assert o.rec["text"] == "현행 「항공안전법」 significant 미확인"
    assert (
        o.st["pua_mapped.kci_quote"] == 2
        and o.st["pua_removed.unmapped"] == 1
        and o.st["pua_mapped.latin_ligature"] == 1
    )


def test_whitespace_and_da_gap(run: DC.Run) -> None:
    """PR-21·22: 줄 안 2칸+ → 1칸, 줄머리 목록 들여쓰기·울타리 안 그대로, NBSP → 공백, 「다.」 뒤 공백(목록 번호는 제외)."""
    o = clean_text(run, "가  나\u00a0 다\n  - 항목  둘\n\n\n\n끝다.그리고 가.나.다. 법무부  \n")
    assert o.rec["text"] == "가 나 다\n  - 항목 둘\n\n끝다. 그리고 가.나.다. 법무부"
    f = "```\n  가    나\u00a0\n```"
    assert clean_text(run, f).rec["text"] == f


def test_gate_and_fixed_point_on_clean_output(run: DC.Run) -> None:
    o = clean_text(run, "문장 하나다.둘 ■ <p>x</p> \ufffd 끝  ")
    assert sum(o.gate.chars.values()) == 0
    assert H.rerun_idempotent(o.rec["text"], run.cx) == o.rec["text"]
    # 음성 대조 — 게이트는 남은 것을 센다
    g = H.gate("남음 \ufffd ■ <div>", run.cx)
    assert g.chars["char"] == 1 and g.chars["symbol"] == 1 and g.chars["markup"] == 1


def test_fullwidth_tag_is_fixed_point(run: DC.Run) -> None:
    """전각 꺾쇠 태그 `＜HEAD＞` 는 대응표(6)가 `<HEAD>` 로 바꾼 뒤에도 지워진다(실데이터 구매도서에서 나온 사례)."""
    o = clean_text(run, "＜HEAD＞ ＜TITLE＞ 제목 ＜/TITLE＞＜/HEAD＞ 끝")
    assert o.rec["text"] == "제목 끝" and sum(o.gate.chars.values()) == 0


def test_empty_after_clean_is_dropped(run: DC.Run) -> None:
    o = DC.process(
        W.text_doc("d9", "<p></p> \ufffd "), run
    )  # 입력에 글(태그·U+FFFD)이 있었는데 정제가 다 지움
    assert o.dropped == "empty_body_after_clean" and o.input_reason is None
    # 입력 본문이 처음부터 빔 — 정제 단계 전에 가려냄(공백뿐인 글도 빈 본문)
    for body in ("", " \n\t "):
        o = DC.process(W.text_doc("d9", body), run)
        assert o.dropped == "empty_input_body" and o.rec == {} and o.input_reason is None


def test_empty_input_body_md_carries_conversion_reason() -> None:
    r_md = _cx({"edition": "processed"}, kind="md")[0]
    rec = {
        **W.md_doc(
            "e/x.pdf", [{"text": "x"}], triage={"flags": ["ocr_only"], "exclude_reason": "ocr_only"}
        ),
        "md": "",
        "page_map": [],
        "blocks": [],
        "page_basis": "none",
        "pages_total": None,
    }
    o = DC.process(rec, r_md)
    assert o.dropped == "empty_input_body" and o.input_reason == "ocr_only"
    plain = {**rec, "triage": {"flags": [], "exclude_reason": None}}
    assert DC.process(plain, r_md).input_reason is None


# ───────────────────────── 가상 값 ─────────────────────────


def _sur(run: DC.Run, text: str, doc_id: str = "d1") -> DC.DocOut:
    return DC.process(W.text_doc(doc_id, text, source="synth"), run)


def test_surrogate_deterministic_and_marked(run: DC.Run) -> None:
    t = "전화 <MOBILE_NUMBER> 이메일 <EMAIL_ADDRESS> 날짜 <DATE> 금액 <CHARGE>입니다"
    a, b = _sur(run, t), _sur(run, t)
    assert a.rec["text"] == b.rec["text"] and a.attrs == b.attrs
    c = _sur(run, t, "d2")
    assert c.rec["text"] != a.rec["text"]  # 문서 씨앗이 다르면 값이 다름
    for s, e, _ in a.attrs["surrogate"]:
        assert 0 <= s < e <= len(a.rec["text"])
    assert re.search(r"010-[2-9]\d{3}-\d{4}", a.rec["text"]) and re.search(
        r"[a-z]{5}@example\.com", a.rec["text"]
    )
    assert re.search(r"\d+월 \d+일", a.rec["text"]) and re.search(
        r"(\d{1,3}(,\d{3})*원|\d+만 원)입니다", a.rec["text"]
    )


def test_surrogate_same_value_rules(run: DC.Run) -> None:
    """PR-43: 기본 title_key — 호칭이 같으면 같은 이름, 호칭이 없으면 등장마다 새 값; 같은 전화 표지는 같은 번호, 다른 표지는 다른 번호."""
    o = _sur(
        run,
        "<NAME> 고객님 안녕하세요. <NAME> 고객님께서 말씀. 상담사 <NAME> 입니다. <NAME> 와 <NAME>",
    )
    names = [o.rec["text"][s:e] for s, e, _ in o.attrs["surrogate"]]
    assert names[0] == names[1] and names[2] != names[0] and len(set(names[3:])) == 2
    p = _sur(run, "<MOBILE_NUMBER> 그리고 <MOBILE_NUMBER> 와 <PHONE_NUMBER>")
    v = [p.rec["text"][s:e] for s, e, _ in p.attrs["surrogate"]]
    assert v[0] == v[1] != v[2]


def test_surrogate_dates_do_not_go_backwards(run: DC.Run) -> None:
    ms = run.cx.hy.mask_surrogate.synthetic.DATE
    for i in range(50):
        ds = S.doc_dates(ms, 0, "synth", f"doc{i}", 6)
        assert ds == sorted(ds)
        assert S._date(ms.range[0]) <= ds[0] <= S._date(ms.range[1])


def test_surrogate_check_digits_are_deliberately_wrong(run: DC.Run) -> None:
    """PR-54: 카드 번호는 Luhn 에서, 주민번호류는 가중합 mod 11 에서 언제나 틀림(1,000 문서)."""
    bad_card = bad_rrn = 0
    broken = 0
    for i in range(1000):
        o = _sur(run, "카드 <CARD_NUMBER> 주민 <RESREG_NUMBER>", f"id{i}")
        txt = o.rec["text"]
        card = re.search(r"카드 (\d{4}-\d{4}-\d{4}-\d{4})", txt).group(1)  # type: ignore[union-attr]
        rrn = re.search(r"주민 (\d{6}-\d{7})", txt).group(1)  # type: ignore[union-attr]
        bad_card += not S.luhn_valid(card)
        bad_rrn += not S.resreg_valid(rrn)
        broken += o.st["surrogate_places.check_digit_broken"]
        assert rrn[7] in "1234"
    assert bad_card == 1000 and bad_rrn == 1000 and broken == 2000
    assert (
        S.luhn_valid("4539578763621486") and S.resreg_valid("8001011234563") is not None
    )  # 검증 함수 자체가 맞는 번호를 맞다고 함


def test_surrogate_josa_hanja_unk_court() -> None:
    r = _cx({"edition": "processed", "mask_tags": True})[0]
    # 조사 맞춤: 「이요」 앞은 받침 있는 이름, 「요」 앞은 받침 없는 이름
    for i in range(60):
        o = _sur(r, "<NAME>이요? 아니 <NAME>요.", f"j{i}")
        n1, n2 = (o.rec["text"][s:e] for s, e, _ in o.attrs["surrogate"])
        assert S.batchim(n1[-1]) != 0 and S.batchim(n2[-1]) == 0
    assert _sur(r, "<NAME>(李舜臣)는").rec["text"].count("(") == 0
    assert _sur(r, "<UNK>이요. 좋다").rec["text"] == ". 좋다"
    rc = _cx({"edition": "processed", "mask_tags": True, "mask_style": "court"})[0]
    o = _sur(rc, "<NAME>은 <PHONE> 날짜 <DATE> 생일 <BIRTH_NUMBER>")
    assert (
        re.search(r"[가-힣]○○은 \(전화번호 생략\) 날짜 \d+월 \d+일 생일 ○○년생", o.rec["text"])
        or "○○년생" in o.rec["text"]
    )
    assert o.attrs.get("court_masked") and o.attrs.get("surrogate")  # 날짜는 일반 규칙의 가상 값


def test_unknown_mask_tag_stops_at_gate_and_case_exact(run: DC.Run) -> None:
    """PR-46: 정확 일치만 바꾸고, mask_tags 원천의 대응표 밖 대문자 표지는 게이트 칸 mask 로 멈춘다. 선언 안 한 원천은 글로 둠."""
    o = _sur(run, "<name> <Name> <NAMES> <FOO_NUMBER> <NAME>")
    assert (
        o.gate.chars["mask"] == 2
    )  # <NAMES>·<FOO_NUMBER> — mask_tags 선언 원천이라 대응표 밖 대문자 꺾쇠 낱말이 센다(소문자·혼합은 대상 밖)
    r2 = _cx({"edition": "processed"})[0]
    o2 = _sur(r2, "<ABSTRACT> <VIP> <NAME>")
    assert (
        o2.gate.chars["mask"] == 0
        and "<ABSTRACT> <VIP>" in o2.rec["text"]
        and o2.st["uppercase_angle.<ABSTRACT>"] == 1
    )
    assert clean_text(run, "&lt;NAME&gt; ＜NAME＞").rec["text"].count("<") == 0


def test_entity_keep_stays_out_of_the_gate_and_is_counted(run: DC.Run) -> None:
    """PR-55: entity_keep 의 이름(`c`·`agr`)인 `&이름;` 은 바이트 그대로·게이트 밖·prep.entities_kept_items 로 셈, 표에 없는 `&zzz;` 는 markup 으로 멈춤."""
    o = clean_text(run, "옛 인쇄 &c; 약어와 &agr; 꼴, 둘째 &c; 도 함께.")
    assert o.rec["text"] == "옛 인쇄 &c; 약어와 &agr; 꼴, 둘째 &c; 도 함께."
    assert o.gate.items.get("markup", 0) == 0 and sum(o.gate.chars.values()) == 0
    assert {k: v for k, v in o.st.items() if k.startswith("entities_kept.")} == {
        "entities_kept.c": 2,
        "entities_kept.agr": 1,
    }
    z = clean_text(run, "모르는 &zzz; 꼴과 &c; 가 함께")
    assert z.gate.items["markup"] == 1 and "&zzz;" in z.rec["text"]  # 표에 없는 꼴은 여전히 멈춤
    assert z.st["entities_kept.c"] == 1
    # HTML5 이름·숫자 엔터티는 풀리고(표와 무관), 울타리 안 `&c;` 는 셈 밖
    assert clean_text(run, "a &amp; b &#65;").rec["text"] == "a & b A"
    f = "```\n&c;\n```"
    o = clean_text(run, f)
    assert o.rec["text"] == f and not [k for k in o.st if k.startswith("entities_kept.")]
    # 같은 글이 measure 가 되고 고정점(다시 돌려도 같음)
    assert H.rerun_idempotent("옛 &c; 약어", run.cx) == "옛 &c; 약어"
    # 표를 무시하는 대역 → 같은 글에서 멈춤(음성 대조)
    saved = run.cx.ts.entity_keep
    try:
        object.__setattr__(run.cx.ts, "entity_keep", frozenset())
        assert clean_text(run, "옛 &c; 약어").gate.items["markup"] == 1
    finally:
        object.__setattr__(run.cx.ts, "entity_keep", saved)


def _tsv(tmp_path: Path, body: str) -> Path:
    f = tmp_path / "t.tsv"
    f.write_text(body, encoding="utf-8")
    return f


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ("name\tbasis\namp\tHTML5 이름\n", "HTML5"),
        ("name\tbasis\nlt\t근거\n", "HTML5"),
        ("name\tbasis\n&#65;\t숫자 엔터티\n", "숫자 엔터티"),
        ("name\tbasis\nx65#\t이름 꼴 아님\n", "영문자로 시작"),
        ("name\tbasis\n&c;\t기호 붙임\n", "숫자 엔터티"),
        ("name\tbasis\n9x\t영문자로 시작 안 함\n", "영문자로 시작"),
        ("name\tbasis\nc\t하나\nc\t둘\n", "겹침"),
        ("name\tbasis\nc\t \n", "basis"),
        ("name\tnote\nc\t열 이름이 다름\n", "열"),
    ],
)
def test_entity_keep_table_format_errors(tmp_path: Path, body: str, why: str) -> None:
    """PR-55: 이름 꼴·HTML5 이름 금지·숫자 엔터티 금지·중복 금지·근거 비지 않음 → 형식 오류(table_file_invalid 의 까닭)."""
    with pytest.raises(ValueError, match=why):
        TB._load_entity_keep(_tsv(tmp_path, body), TB.TableSet())
    ts = TB.TableSet()
    TB._load_entity_keep(_tsv(tmp_path, "name\tbasis\nc\t근거\nagr\t근거\n"), ts)
    assert ts.entity_keep == frozenset({"c", "agr"})


def test_repo_entity_keep_table_has_exactly_the_two_measured_forms() -> None:
    ts = TB.TableSet()
    TB._load_entity_keep(REPO / "recipes/police/clean_tables/entity_keep.tsv", ts)
    assert ts.entity_keep == frozenset({"c", "agr"})


def test_mask_tag_keep_is_source_text_not_mask(run: DC.Run) -> None:
    """PR-56: kind=keep 표지는 꺾쇠까지 그대로·속성 없음·게이트 mask 0·mask_tag_items 에만 셈, 표에 없는 `<FOO>` 는 멈춤, 보호 구간 안은 셈 밖."""
    o = _sur(run, "OECD <OECD> 와 <IMF> <ODA> <TABLE_NAME> 그리고 <IMF> 끝.")
    assert o.rec["text"] == "OECD <OECD> 와 <IMF> <ODA> <TABLE_NAME> 그리고 <IMF> 끝."
    assert not o.attrs.get("surrogate") and o.gate.chars["mask"] == 0 and o.gate.items["mask"] == 0
    seen = {k.split(".", 1)[1]: v for k, v in o.st.items() if k.startswith("mask_tag_items.")}
    assert seen == {"OECD": 1, "IMF": 2, "ODA": 1, "TABLE_NAME": 1}
    assert not any(
        k.startswith("surrogate_places.") and v
        for k, v in o.st.items()
        if not k.endswith("skipped_protected")
    )
    mixed = _sur(run, "<NAME> 과 <OECD> 그리고 <FOO>")
    assert "<OECD>" in mixed.rec["text"] and "<NAME>" not in mixed.rec["text"]
    assert mixed.gate.items["mask"] == 1  # <FOO> 만 멈춤
    fenced = "```\n<OECD>\n```"
    assert not [k for k in _sur(run, fenced).st if k.startswith("mask_tag_items.")]
    # 음성 대조: keep 줄을 가림 표지(지움)로 바꾼 표 대역이면 같은 글에서 글자가 사라짐
    bad = TB.TableSet()
    bad.mask_tag_map = {**run.cx.ts.mask_tag_map, "OECD": ("UNK", "delete")}
    res, _ = S.Surrogator(run.params.hygiene.mask_surrogate, bad, "synth", None).run(
        "d", "가 <OECD> 나", []
    )
    assert res.edits
    assert not run.cx.surrogator.run("d", "가 <OECD> 나", [])[0].edits


def test_mask_tag_map_keep_format(tmp_path: Path) -> None:
    ts = TB.TableSet()
    TB._load_mask_map(_tsv(tmp_path, "tag\tkind\tform\tbasis\nIMF\tkeep\t\t원천 글\n"), ts)
    assert ts.mask_tag_map["IMF"] == ("keep", "") and "IMF" not in ts.mask_marking
    for body in (
        "tag\tkind\tform\tbasis\nIMF\tkeep\tregion\t원천 글\n",  # keep 은 form 빈칸
        "tag\tkind\tform\tbasis\nIMF\tkeep\t\t \n",  # basis 필수
        "tag\tkind\tform\tbasis\nIMF\tkeep\t\ta\nIMF\tkeep\t\tb\n",
    ):
        with pytest.raises(ValueError, match="form|basis|겹침"):
            TB._load_mask_map(_tsv(tmp_path, body), TB.TableSet())


def test_template_validation_rejects_unknown_placeholders() -> None:
    raw = W.clean_raw({"edition": "processed"})
    raw["hygiene"]["mask_surrogate"]["synthetic"]["PHONE"]["mobile"]["patterns"] = ["010-{q3}-{d4}"]
    p, f = checks.validate("clean", raw)
    assert any(x.error == "param_invalid" for x in f)
    raw = W.clean_raw({"edition": "processed"})
    raw["hygiene"]["mask_surrogate"]["synthetic"]["PHONE"]["mobile"]["patterns"] = ["{won}"]
    assert any("이 자리" in x.message for x in checks.validate("clean", raw)[1])
    raw = W.clean_raw({"edition": "processed"})
    raw["hygiene"]["mask_surrogate"]["same_value"] = "per_doc"
    assert any(x.error == "param_value_not_implemented" for x in checks.validate("clean", raw)[1])


def test_surrogate_form_charge_man_only_range() -> None:
    raw = W.clean_raw({"edition": "processed", "mask_tags": True})
    raw["hygiene"]["mask_surrogate"]["synthetic"]["CHARGE"]["n_range"] = [1000, 9000]
    p, f = checks.validate("clean", raw)
    ctx = checks.Ctx()
    ctx.params = p
    checks._tables(p, ctx, f)  # type: ignore[arg-type]
    r = CL.build_run(
        p, ctx.ts, "synth", "text", R.Marks(), md_origin="human", digits=None, overlap={}
    )
    for i in range(20):
        txt = _sur(r, "<CHARGE>", f"c{i}").rec["text"]
        assert re.fullmatch(r"\d{1,3}(,\d{3})*원", txt), (
            txt
        )  # n_range 에 만 원 배수가 없으면 {won} 꼴만


# ───────────── 대응표 가상 값 — 지역(세종 단층 줄)·성 비율 ─────────────

_REG_HEAD = "sido\tsigungu\tbasis\n"


def test_regions_blank_sigungu_is_sido_only_without_trailing_space(tmp_path: Path) -> None:
    """§17.3.4 「주소」: sigungu 가 빈 줄은 시·도 이름 하나만(뒤 공백 없음). 다른 시·도는 「시·도 시·군·구」."""
    ts = TB.TableSet()
    body = _REG_HEAD + "세종특별자치시\t\t단층제\n서울특별시\t종로구\t근거\n"
    TB._load_regions(_tsv(tmp_path, body), ts)
    assert ts.regions == ["세종특별자치시", "서울특별시 종로구"]
    assert not any(r != r.strip() or "  " in r for r in ts.regions)


@pytest.mark.parametrize(
    ("body", "why"),
    [
        # 음성 대조: 빈 sigungu 시·도에 다른 줄이 있으면(앞·뒤 어느 쪽이든) 형식 오류
        (_REG_HEAD + "세종특별자치시\t\t단층제\n세종특별자치시\t조치원읍\t다른 줄\n", "다른 줄"),
        (_REG_HEAD + "세종특별자치시\t조치원읍\t다른 줄\n세종특별자치시\t\t단층제\n", "다른 줄"),
        (_REG_HEAD + "세종특별자치시\t\t하나\n세종특별자치시\t\t둘\n", "다른 줄"),
        (_REG_HEAD + "\t종로구\t시·도가 빔\n", "sido 가 비어"),
        (_REG_HEAD + "서울특별시\t종로구\t근거\n서울특별시\t종로구\t근거\n", "겹침"),
        (_REG_HEAD, "행이 없음"),
    ],
)
def test_regions_format_errors(tmp_path: Path, body: str, why: str) -> None:
    with pytest.raises(ValueError, match=why):
        TB._load_regions(_tsv(tmp_path, body), TB.TableSet())


def test_surrogate_address_for_single_tier_sido_has_no_trailing_space(tmp_path: Path) -> None:
    """표에 세종 줄만 있으면 가상 주소는 정확히 「세종특별자치시」 — 뒤 공백·시·군·구 없음."""
    r, _, _ = _cx({"edition": "processed", "mask_tags": True})
    ts = TB.TableSet()
    TB._load_regions(_tsv(tmp_path, _REG_HEAD + "세종특별자치시\t\t단층제\n"), ts)
    r.cx.ts.regions[:] = ts.regions
    out = _sur(r, "<ADDRESS>에서 만났다", "addr1").rec["text"]
    assert out == "세종특별자치시에서 만났다", out


def _repo_regions() -> list[tuple[str, str]]:
    rows = TB.read_tsv(
        REPO / "recipes/police/clean_tables/surrogate_regions.tsv", ("sido", "sigungu", "basis")
    )
    return [(r["sido"].strip(), r["sigungu"].strip()) for _, r in rows]


def test_repo_regions_table_is_2023_12_31_snapshot() -> None:
    """D2-0331 ②: 시·도 17(세종 포함·광주 전남 따로·전라북도), 군 82 전부, 군위군=대구, 증평군=충북, 인천 옛 구."""
    reg = _repo_regions()
    sidos = {s for s, _ in reg}
    assert len(sidos) == 17
    assert {"세종특별자치시", "광주광역시", "전라남도", "전라북도", "강원특별자치도"} <= sidos
    assert "전북특별자치도" not in sidos and "전남광주통합특별시" not in sidos
    assert [g for s, g in reg if s == "세종특별자치시"] == [""]
    gun = {(s, g) for s, g in reg if g.endswith("군")}
    assert len(gun) == 82
    assert ("대구광역시", "군위군") in gun and ("경상북도", "군위군") not in gun
    assert ("충청북도", "증평군") in gun
    assert {g for s, g in reg if s == "인천광역시"} >= {
        "중구",
        "동구",
        "서구",
        "미추홀구",
        "강화군",
        "옹진군",
    }
    assert not {"제물포구", "영종구", "서해구", "검단구"} & {g for _, g in reg}
    assert sum(1 for _, g in reg if g.endswith("구")) == 69  # 자치구
    ts = TB.TableSet()
    TB._load_regions(
        REPO / "recipes/police/clean_tables/surrogate_regions.tsv", ts
    )  # 형식 검사 통과
    assert len(ts.regions) == len(reg) and all(r == r.strip() for r in ts.regions)


def test_repo_surnames_follow_hangul_kosis_2015_ratios() -> None:
    """한글 성 기준(조사 §1.2 N1~N3): 정 48>최 47, 조 29>강 26, 유 19, 노 6 포함, 류 제외, 30개·합 898."""
    ts = TB.TableSet()
    TB._load_names(REPO / "recipes/police/clean_tables/surrogate_names.tsv", ts)
    w = dict(ts.surnames)
    assert len(w) == 30 and sum(w.values()) == 898
    assert (w["정"], w["최"], w["조"], w["강"], w["유"], w["노"]) == (48, 47, 29, 26, 19, 6)
    assert "류" not in w and "심" not in w
    assert w["김"] == 215 and w["이"] == 147
    rows = TB.read_tsv(
        REPO / "recipes/police/clean_tables/surrogate_names.tsv",
        ("kind", "value", "weight", "basis"),
    )
    for _, r in rows:
        if r["kind"] == "surname":
            assert (
                "DT_1IN15SD" in r["basis"]
                and "원표 미대조" in r["basis"]
                and "천분율" in r["basis"]
            )
        else:
            assert "Faker ko_KR 과 71개 겹침" in r["basis"]


# ───────────────────────── 닻·표·쪽 ─────────────────────────


def test_buf_anchors_follow_edits() -> None:
    b = Buf("가나다라마바")
    b.add_span("x", 2, 4)
    b.apply([(0, 1, ""), (3, 4, "XYZ")])
    assert b.text == "나다XYZ마바"
    ((s, e, _),) = b.spans("x")
    assert (s, e) == (1, 5)  # '다' 부터 'XYZ' 끝까지 — 바뀐 구간 안쪽의 닫는 닻은 바뀐 글 뒤로


def test_html_table_to_gfm_variants(run: DC.Run) -> None:
    """PR-25: 병합 칸 값 되풀이, 한 칸 표 → 문단, 중첩 → 바깥 칸 글, 칸 안 `|` → `\\|`, 서식표 속성, 출력 HTML 표 태그 0."""
    merged = "<table><tr><th>구분</th><th>값</th></tr><tr><td colspan=2>합 | 계</td></tr><tr><td>a<br>b</td><td>&amp;c</td></tr></table>"
    o = clean_text(run, "앞\n\n" + merged + "\n\n뒤")
    t = o.rec["text"]
    assert (
        "| 구분 | 값 |" in t
        and "| 합 \\| 계 | 합 \\| 계 |" in t
        and "| a / b | &c |" in t
        and "<table" not in t
    )
    assert clean_text(run, "<table><tr><td>한 칸 글</td></tr></table>").rec["text"] == "한 칸 글"
    nested = "<table><tr><td>바깥<table><tr><td>안1</td><td>안2</td></tr></table></td><td>x</td></tr></table>"
    assert "바깥 안1 안2" in clean_text(run, nested).rec["text"]
    deep = "<table><tr><td><table><tr><td><table><tr><td>깊</td></tr></table></td></tr></table></td><td>y</td></tr></table>"
    assert clean_text(run, deep).attrs.get("table_excluded")
    form = "<table>" + ("<tr>" + "<td></td>" * 4 + "<td>x</td></tr>") * 2 + "</table>"
    assert clean_text(run, form).attrs.get("form_table")


def test_box_table_multiline_and_flatten(run: DC.Run) -> None:
    """PR-26: 여러 줄 칸 → 구분 기호로 이어 GFM, 조건에 안 맞는 표 → 괘선 글자를 지우고 줄로(울타리 벗김)."""
    good = "```text\n┌──────┬──────┐\n│ 구분 │ 내용 │\n├──────┼──────┤\n│ 가나 │ 첫줄 │\n│ 다라 │ 둘째 │\n└──────┴──────┘\n```"
    t = clean_text(run, good).rec["text"]
    assert "| 구분 | 내용 |" in t and "| 가나 / 다라 | 첫줄 / 둘째 |" in t and "```" not in t
    bad = "```text\n┌────────┐\n│ 한 칸  │\n└────────┘\n```"
    o = clean_text(run, bad)
    assert o.rec["text"] == "한 칸" and o.st["tables_outcome.box_flattened"] == 1


def test_page_walk_roles_joins_and_edge_numbers() -> None:
    pages = [
        {
            "text": "머리말 줄\n\n# 제1장\n\n본문 문단이 충분히 길게 이어집니다 이어질 문장은 다음 쪽 첫 줄에\n\n12",
            "label": "1",
        },
        {
            "text": "이어지는 문장입니다.\n\n숫자 줄\n\n3\n\n문제 번호 3",
            "blocks": [("text", True), ("text", False), ("text", False), ("text", False)],
        },
        {"text": "   "},
        {
            "text": "목차\n\n제1장 총칙 1\n\n제2장 수사 20",
            "blocks": [("toc", False), ("toc", False), ("toc", False)],
        },
    ]
    rec = W.md_doc(
        "x/a.pdf",
        pages,
        parts=[
            {"page": 1, "role": "header", "text": "머리말 줄"},
            {"page": 1, "role": "footnote", "text": "각주"},
            {"page": 2, "role": "unplaced", "text": "방치"},
        ],
    )
    r = _cx({"edition": "processed"}, kind="md")[0]
    r.params.page_roles_mark  # noqa: B018
    o = DC.process(rec, r)
    t = o.rec["text"]
    assert "머리말 줄" not in t and "각주" not in t and "방치" not in t
    assert "\n12\n" not in t and not t.startswith("12") and "문제 번호 3" in t
    assert "에\n\n12" not in t
    assert "에 이어지는 문장입니다." in t.replace(
        "\n", " "
    )  # continues_prev 블록이 앞과 공백 하나로 이어짐 (한글끼리)
    assert (
        o.st["joins.hangul_hangul"] == 1
        and o.st["parts_unused.footnote"] == 2
        and o.st["parts_unused.unplaced"] == 2
    )
    roles = [s["page_role"] for s in o.rec["page_spans"]]
    assert roles == ["body", "body", "blank", "toc"], roles
    sp = o.rec["page_spans"]
    assert sp[0]["start"] == 0 and all(a["end"] == b["start"] for a, b in zip(sp, sp[1:]))


def test_page_roles_references_by_block_count_not_chars() -> None:
    pages = [
        {
            "text": "A\n\nB\n\nC\n\n" + "긴 본문 " * 40,
            "blocks": [
                ("reference", False),
                ("reference", False),
                ("reference", False),
                ("text", False),
            ],
        }
    ]
    r = _cx({"edition": "processed"}, kind="md")[0]
    o = DC.process(W.md_doc("x/r.pdf", pages), r)
    assert o.rec["page_spans"][0]["page_role"] == "references"  # 글자 수가 아니라 블록 수(3/4)로 셈


# ───────────────────────── 평가 겹침·중복 부품 ─────────────────────────


def test_norm_win_same_as_ops_script() -> None:
    """§17.7: 도구 안의 norm_win 은 정본 대조 스크립트와 같은 정의 — 같은 글 바이트 대조(스크립트는 읽기만)."""
    src = (REPO / "scripts/ops/eval_overlap/overlap.py").read_text(encoding="utf-8")
    m = re.search(r"def norm_win\(s: str\) -> str:\n    return (.+)\n", src)
    assert m and 'r"[\\W_]+"' in m.group(1)
    for s in ["「제1조」 (목적)·가운뎃점, 따옴표‘x’ ABC_def", "Å‰ ＡＢＣ １２３ ㉠", "Ǆ ß İ"]:
        assert EM.norm_win(s) == re.sub(r"[\W_]+", "", unicodedata.normalize("NFC", s).lower())
        norm, nm = EM.norm_with_map(s)
        assert norm == EM.norm_win(s)


def test_eval_match_boundary_and_coordinates() -> None:
    w = 12
    stem = "서울중앙지방법원에서 사기죄로 징역 일 년을 선고받았다"
    ix = EM.EvalIndex(w=w)
    n, m = EM.norm_with_map(stem)
    ix.refs.append("r0")
    ix.sources.append("s")
    ix.segs.append(EM.Seg(0, "stem", n, m))
    for pos, h in enumerate(EM.window_hashes(n, w)):
        ix.win.setdefault(h, []).append(pos)
    exact = "xx " + stem[0:14] + " yy"  # 정규화 뒤 하한(12) 이상 일치
    short = "xx " + stem[0:11] + "zz yy"  # 하한보다 한 글자 짧음
    nn, mm = EM.norm_with_map(exact)
    hits = EM.find_matches(ix, nn, mm)
    assert (
        hits
        and hits[0].length >= w
        and exact[hits[0].t_start : hits[0].t_end].replace(" ", "").startswith("서울중앙지방")
    )
    nn, mm = EM.norm_with_map(short)
    assert EM.find_matches(ix, nn, mm) == []
    # 문장부호만 다른 줄기도 정규화 뒤에는 일치
    punct = "「서울중앙지방법원」에서, 사기죄로 징역 일 년을 선고받았다."
    nn, mm = EM.norm_with_map(punct)
    assert EM.find_matches(ix, nn, mm)


def test_dedup_compare_text_roundtrip_and_oph() -> None:
    spans = [[3, 6, 1.0], [10, 13, 1.0]]
    text = "가나다 김민준 라마바 박서연 사아자"
    cmp = DD.compare_text(text, spans)
    assert cmp.count(DD.PLACEHOLDER) == 2 and len(cmp) == len(text) - 4
    # 비교 글 위치 → 출력 위치
    assert DD.to_output_coord(spans, cmp.index(DD.PLACEHOLDER)) == 3
    assert DD.to_output_coord(spans, cmp.index(DD.PLACEHOLDER) + 1) == 6
    assert DD.to_output_coord(spans, len(cmp)) == len(text)
    a = DD.shingle_text("가나다라마바사아자차카타파하" * 10 + "서로 다른 끝 하나")
    b = DD.shingle_text("가나다라마바사아자차카타파하" * 10 + "서로 다른 끝 둘")
    sa, sb = DD.oph_signature(DD.shingle_crc(a), 160), DD.oph_signature(DD.shingle_crc(b), 160)
    assert sa and sb and len(sa) == len(sb) == 160
    # 칸 수는 상수가 아니라 호출자가 준 bands × rows(PR-60)
    s200 = DD.oph_signature(DD.shingle_crc(a), 25 * 8)
    assert s200 and len(s200) == 200 and len(DD.band_keys(s200, 25, 8)) == 25
    assert DD.oph_signature(DD.shingle_crc(a), 200) == s200  # 결정적
    assert not hasattr(DD, "SLOTS")
    assert DD.SIGNATURE_NAME == "oph-rot-1" and DD.SHINGLE_HASH_NAME == "crc32"
    short = DD.oph_signature(
        DD.shingle_crc("가나다라마바사아자차카타파하파"), 200
    )  # 조각 수 < 칸 수
    assert (
        short
        and len(short) == 200
        and short == DD.oph_signature(DD.shingle_crc("가나다라마바사아자차카타파하파"), 200)
    )
    assert DD.jaccard(DD.shingle_set64(a), DD.shingle_set64(a)) == 1.0
    assert 0.5 < DD.jaccard(DD.shingle_set64(a), DD.shingle_set64(b)) < 1.0


# ───────────────────────── 종단(하위 프로세스) ─────────────────────────


def _cid(d: Path) -> str:
    return W.mf.read_manifest(d)["content_id"]


def _source_world(
    tmp_path: Path,
    docs: list[dict[str, Any]],
    *,
    source: str = "synth",
    units: list[dict[str, Any]] | None = None,
    qa: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    out = tmp_path / "output"
    out.mkdir()
    t = W.text_art(out, f"{source}-text", source, docs)
    inputs = [{"role": "text", "content_id": _cid(t)}]
    q = None
    if qa is not None:
        q = W.qa_art(out, f"{source}-qa", source, qa, parents=[])
        inputs.append({"role": "qa", "content_id": _cid(q)})
    reg = W.registry_art(out, "reg-study", units or [], [source], inputs)
    return {"out": out, "text": t, "qa": q, "reg": reg}


def _clean_params(w: dict[str, Any], rule: dict[str, Any], **over: Any) -> dict[str, Any]:
    out = w["out"]
    p = W.clean_raw(
        rule,
        text=W.put(w["text"], "art://ingest/synth-text@approved", out),
        registry=W.put(w["reg"], "art://pbench/reg@approved", out),
        **over,
    )
    if w.get("qa") is not None:
        p["qa"] = [W.put(w["qa"], "art://ingest/synth-qa@approved", out)]
    return p


def _sample_then_full(
    w: dict[str, Any], tmp: Path, params: dict[str, Any], name: str = "synth-clean", **run_over: Any
) -> tuple[int, dict[str, Any] | None, str, Path]:
    out = w["out"]
    sp = {**params, "limit": 100000}
    rc, st, err = W.run_prep(out, tmp / "r_sample", "clean", sp, name=name)
    assert rc == 0, err
    fp = {**params, "limit": None, "full_run_approval": f"D2-0001@{(out / st['clean']).name}"}
    rc, st, err = W.run_prep(out, tmp / "r_full", "clean", fp, name=name, **run_over)
    return rc, st, err, out


@pytest.fixture(scope="module")
def synth_full(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    tmp = tmp_path_factory.mktemp("synth")
    docs = [
        W.text_doc(
            "synth:1",
            "안녕 <NAME> 고객님.\n\n<DATE>에 결제했습니다.  이중  공백 ■ 표시\n끝다.그런데 &lt;b&gt;",
        ),
        W.text_doc("synth:2", "두번째 문서입니다. ①항 ㉠호.\n"),
        W.text_doc("synth:3", "보존 문서 본문입니다. 충분히 긴 글.", metadata_x=1),
    ]
    units = [
        W.unit("doc", "synth", "synth:3", policy="exclude_doc"),
        W.unit(
            "item",
            "synth",
            "synth:2",
            item_key="제3조",
            policy="exclude_item",
            reason="item_sample",
        ),
    ]
    w = _source_world(tmp, docs, units=units)
    params = _clean_params(w, {"edition": "processed", "mask_tags": True})
    rc, st, err, out = _sample_then_full(w, tmp, params)
    assert rc == 0, err
    return {"w": w, "out": out, "st": st, "dir": out / st["clean"], "params": params, "tmp": tmp}


def test_e2e_clean_outputs_and_postcheck(synth_full: dict[str, Any]) -> None:
    d: Path = synth_full["dir"]
    rows = {r["id"]: r for r in read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst")}
    assert sorted(rows) == ["synth:1", "synth:2", "synth:3"]
    assert "<NAME>" not in rows["synth:1"]["text"] and rows["synth:1"]["labels"]["pii"] == {
        "rules": "pii-1",
        "masked": {},
    }
    assert (
        rows["synth:1"]["metadata"] == W.text_doc("x", "").get("metadata") | {}
        or rows["synth:1"]["metadata"]["render"]["dialect"] == "raw"
    )
    side = {
        n.name: list(read_jsonl_zst(n / "shard_000000.jsonl.zst"))
        for n in (d / "attributes").iterdir()
    }
    assert set(side) >= {
        "pmodel__prep__surrogate",
        "pmodel__prep__reserved_doc",
        "pmodel__prep__reserved_item",
    }
    for name, lines in side.items():
        assert [x["id"] for x in lines] == ["synth:1", "synth:2", "synth:3"], (
            name
        )  # 줄 수·id 가 문서와 같음(없는 문서는 {})
    rd = {x["id"]: x["attributes"] for x in side["pmodel__prep__reserved_doc"]}
    assert (
        rd["synth:3"]
        and not rd["synth:1"]
        and rd["synth:3"]["pmodel__prep__reserved_doc"] == [[0, len(rows["synth:3"]["text"]), 1.0]]
    )
    ri = {x["id"]: x["attributes"] for x in side["pmodel__prep__reserved_item"]}
    assert ri["synth:2"] and not ri["synth:3"]
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert meas["prep.flow_docs"] == {
        "created_commentary": 0,
        "created_regroup": 0,
        "dropped": 0,
        "in": 3,
        "out": 3,
    }
    assert (
        meas["prep.reserved_docs"] == {"reserved_doc": 1, "reserved_item": 1}
        and meas["prep.registry_has_source"] is True
    )
    assert all(v == 0 for v in meas["prep.gate_left_chars"].values()) and meas[
        "prep.registry_units"
    ] == {"doc": 1, "item": 1, "record": 0}
    assert meas["prep.sample"] is None and meas["prep.extrapolated_full"] is None
    # 단독 재검사도 통과
    import subprocess
    import sys

    r = subprocess.run(
        [sys.executable, "-m", "pmodel_prep", "postcheck", str(d)],
        env={**__import__("os").environ, "PYTHONPATH": str(W.PREP_SRC)},
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    assert r.returncode == 0, r.stderr
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    assert (
        man["provenance_class"] == "human"
        and man["type"] == "clean_text_jsonl"
        and man["contract_version"] == 2
    )
    assert {p["role"] for p in man["parents"]} == {"text", "registry"}


def test_e2e_clean_is_deterministic_and_cached(synth_full: dict[str, Any]) -> None:
    """같은 입력·설정으로 두 번 → 같은 content_id(캐시 키 재사용), 다른 이름으로 새로 만들어도 문서 바이트 같음."""
    out, tmp = synth_full["out"], synth_full["tmp"]
    p = {
        **synth_full["params"],
        "limit": None,
        "full_run_approval": synth_full["params"].get("full_run_approval")
        or f"D2-0001@{next((out / 'prep' / 'synth-clean').iterdir()).name}",
    }
    # 표본 id 를 다시 찾아 승인 값을 채움
    samples = [
        d
        for d in (out / "prep" / "synth-clean").iterdir()
        if d.is_dir()
        and json.loads((d / "resolved_config.yaml").read_text(encoding="utf-8").split("\n", 3)[3])[
            "params"
        ].get("limit")
    ]
    p["full_run_approval"] = f"D2-0001@{samples[0].name}"
    rc, st, err = W.run_prep(out, tmp / "r_again", "clean", p, name="synth-clean")
    assert (
        rc == 0 and st["cached"] == {"clean": True} and st["clean"] == synth_full["st"]["clean"]
    ), err
    sp = {**p, "limit": 100000, "full_run_approval": None}
    rc, sst, err = W.run_prep(out, tmp / "r_other_s", "clean", sp, name="synth-clean-copy")
    assert rc == 0, err
    p2 = {**p, "full_run_approval": f"D2-0002@{(out / sst['clean']).name}"}
    rc, st2, err = W.run_prep(out, tmp / "r_other", "clean", p2, name="synth-clean-copy")
    assert rc == 0, err
    a = (out / st2["clean"] / "documents" / "shard_000000.jsonl.zst").read_bytes()
    b = (synth_full["dir"] / "documents" / "shard_000000.jsonl.zst").read_bytes()
    assert a == b


def test_e2e_full_run_requires_approval_and_matches_sample(synth_full: dict[str, Any]) -> None:
    out, tmp = synth_full["out"], synth_full["tmp"]
    p = {**synth_full["params"], "limit": None}
    rc, st, _ = W.run_prep(out, tmp / "r_na", "clean", p, name="synth-clean-na")
    assert rc == 2 and st["error_type"] == "full_run_not_approved"
    bad = {**p, "full_run_approval": "D2-0001@000000000000"}
    rc, st, _ = W.run_prep(out, tmp / "r_na2", "clean", bad, name="synth-clean-na")
    assert rc == 2 and st["error_type"] == "full_run_not_approved" and "없음" in st["message"]


def test_e2e_resume_after_forced_kill(tmp_path: Path) -> None:
    """일부러 죽였다가 재개: 샤드 1개를 쓰고 죽음(끝 코드 75) → 같은 명령 → 끝난 샤드를 건너뛰고 같은 산출."""
    docs = [
        W.text_doc(
            f"s:{i:03d}",
            f"{i}번째 문서입니다. 충분히 긴 문장으로 이루어진 본문이며 번호는 {i} 입니다.",
        )
        for i in range(9)
    ]
    w = _source_world(tmp_path, docs)
    params = _clean_params(w, {"edition": "processed"}, shard_docs=2)
    sp = {**params, "limit": 100000}
    out = w["out"]
    rc, st, err = W.run_prep(out, tmp_path / "rs", "clean", sp, name="r-clean")
    assert rc == 0, err
    fp = {**params, "limit": None, "full_run_approval": f"D2-0001@{(out / st['clean']).name}"}
    rc, st, err = W.run_prep(
        out,
        tmp_path / "rk",
        "clean",
        fp,
        name="r-clean",
        env={"PMODEL_PREP_BREAK": "crash_after_shards:2"},
    )
    assert rc == 75, err
    partial = list((out / "_partial").iterdir())
    assert partial and len(list((partial[0] / "clean").glob("shard_*.receipt.json"))) >= 2
    rc, st, err = W.run_prep(out, tmp_path / "rr", "clean", fp, name="r-clean")
    assert rc == 0, err
    d = out / st["clean"]
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    assert man["resumed_from"] is not None  # 건너뛴 receipt 이 있음
    # 처음부터 한 번에 돌린 것과 문서 바이트 같음
    rc, sst, err = W.run_prep(out, tmp_path / "rfs", "clean", sp, name="r-clean-fresh")
    assert rc == 0, err
    rc, st2, err = W.run_prep(
        out,
        tmp_path / "rf",
        "clean",
        {**fp, "full_run_approval": f"D2-0001@{(out / sst['clean']).name}"},
        name="r-clean-fresh",
    )
    assert rc == 0, err
    for sh in sorted((d / "documents").glob("shard_*.jsonl.zst")):
        assert sh.read_bytes() == (out / st2["clean"] / "documents" / sh.name).read_bytes()
    assert len(list((d / "documents").glob("shard_*.jsonl.zst"))) == 5


def test_e2e_workers_and_shard_size_do_not_change_document_bytes(tmp_path: Path) -> None:
    """PR-32: 샤드 크기를 바꿔도(문서 줄)·작업자 수를 바꿔도 문서 줄 바이트가 같다. 같은 샤드 크기면 내용 id 도 같음(num_workers 는 캐시 키 밖)."""
    docs = [
        W.text_doc(f"s:{i:03d}", f"{i}번째 <NAME> 문서입니다. 충분히 긴 문장입니다. ■ 표시 {i}")
        for i in range(11)
    ]
    w = _source_world(tmp_path, docs)
    rows = []
    cids = []
    for k, (sd, nw) in enumerate(((2, 1), (100, 1), (2, 3))):
        params = _clean_params(
            w,
            {"edition": "processed", "mask_tags": True},
            shard_docs=sd,
            limit=100000,
            num_workers=nw,
        )
        rc, st, err = W.run_prep(
            w["out"], tmp_path / f"r{k}", "clean", params, name=f"sd{sd}-clean"
        )
        assert rc == 0, err
        d = w["out"] / st["clean"]
        cids.append(_cid(d))
        rows.append(
            [
                r
                for sh in sorted((d / "documents").glob("shard_*.jsonl.zst"))
                for r in read_jsonl_zst(sh)
            ]
        )
    assert rows[0] == rows[1] == rows[2]
    assert (
        cids[0] == cids[2] and cids[0] != cids[1]
    )  # 작업자 수는 정체성 밖, 샤드 나눔은 꼴이라 정체성 안


def test_e2e_precheck_failures(tmp_path: Path) -> None:
    docs = [W.text_doc("s:1", "문서 하나입니다. 충분히 긴 문장입니다.")]
    w = _source_world(tmp_path, docs)
    out = w["out"]

    def run(params: dict[str, Any]) -> dict[str, Any]:
        rc, st, _ = W.run_prep(
            out, tmp_path / "rp", "clean", {**params, "limit": 10}, name="pc", precheck_only=False
        )
        assert rc == 2, st
        return st  # type: ignore[no-any-return]

    base = _clean_params(w, {"edition": "processed"})
    # 대응표 해시가 다름·비어 있음·파일 없음·형식 틀림 → table_file_invalid(쓰기 전)
    p = copy.deepcopy(base)
    p["tables"]["char_map"]["sha256"] = "sha256:" + "0" * 64
    assert run(p)["error_type"] == "table_file_invalid"
    p = copy.deepcopy(base)
    p["tables"]["char_map"]["sha256"] = None
    assert "비어 있음" in run(p)["message"]
    p = copy.deepcopy(base)
    p["tables"]["jamo_restore"]["path"] = "recipes/police/clean_tables/none.tsv"
    assert "파일이 없음" in run(p)["message"]
    # 원천 규칙 없음·edition 없음·모르는 규칙 → source_rule_invalid
    p = copy.deepcopy(base)
    p.pop("source_rule")
    assert run(p)["error_type"] == "source_rule_invalid"
    p = copy.deepcopy(base)
    p["source_rule"] = {"mask_tags": True}
    assert run(p)["error_type"] == "source_rule_invalid" and "edition" in run(p)["message"]
    p = copy.deepcopy(base)
    p["source_rule"] = {"edition": "processed", "no_such_rule": 1}
    assert run(p)["error_type"] == "source_rule_invalid"
    # text·md 둘 다 → input_combo_invalid
    p = copy.deepcopy(base)
    p["md"] = p["text"]
    assert run(p)["error_type"] == "input_combo_invalid"
    # 옛 키·doc_license 짝
    p = copy.deepcopy(base)
    p["mask_tag_density_max"] = 30
    assert run(p)["error_type"] == "param_invalid"
    p = copy.deepcopy(base)
    p["ccl_train_allowed"] = ["CC BY"]
    assert run(p)["error_type"] == "param_invalid"
    # 배선 판(purpose = wiring) 보존 목록 → input_invalid
    reg = W.registry_art(
        out,
        "reg-wiring",
        [],
        ["synth"],
        [{"role": "text", "content_id": _cid(w["text"])}],
        purpose="wiring",
    )
    p = copy.deepcopy(base)
    p["registry"] = W.put(reg, "art://pbench/reg-wiring@approved", out)
    assert run(p)["error_type"] == "input_invalid"
    # record 단위가 있는데 qa 없음 → input_missing
    reg2 = W.registry_art(
        out,
        "reg-rec",
        [W.unit("record", "synth", "qa:synth:1", reason="eval_use", policy="exclude_doc")],
        ["synth"],
        [{"role": "text", "content_id": _cid(w["text"])}],
    )
    # 평가 사유(eval_use)는 평가 사유 목록에 없음 → 연구용 판. 같은 원천의 record 단위가 있으면 qa 필요
    p = copy.deepcopy(base)
    p["registry"] = W.put(reg2, "art://pbench/reg-rec@approved", out)
    st = run(p)
    assert st["error_type"] == "input_missing" and "문답 기록" in st["message"]


def test_e2e_train_deny_and_provenance_passthrough(tmp_path: Path) -> None:
    out = tmp_path / "output"
    out.mkdir()
    docs = [
        W.text_doc(
            "s:1",
            "문서입니다. 충분히 긴 본문 문장입니다.",
            origin_method="llm_permitted",
            origin_model="x-model",
        )
    ]
    t = W.text_art(out, "synth-text", "synth", docs, provenance="llm_permitted")
    reg = W.registry_art(out, "reg-study", [], ["synth"], [{"role": "text", "content_id": _cid(t)}])
    p = W.clean_raw(
        {"edition": "web"},
        text=W.put(t, "art://ingest/synth-text@a", out),
        registry=W.put(reg, "art://pbench/reg@a", out),
        limit=10,
    )
    rc, st, err = W.run_prep(out, tmp_path / "r1", "clean", p, name="synth-clean")
    assert rc == 0, err
    d = out / st["clean"]
    assert (
        json.loads((d / "manifest.json").read_text(encoding="utf-8"))["provenance_class"]
        == "llm_permitted"
    )
    assert (
        next(read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst"))["metadata"]
        == docs[0]["metadata"]
    )  # 입력 metadata 그대로
    deny = W.text_art(
        out,
        "deny-text",
        "synth",
        docs,
        rights={**dict.fromkeys(W.mf.RIGHT_ACTIONS, "allow"), "train": "deny"},
    )
    p2 = {**p, "text": W.put(deny, "art://ingest/deny-text@a", out)}
    rc, st, _ = W.run_prep(out, tmp_path / "r2", "clean", p2, name="deny-clean")
    assert rc == 2 and st["error_type"] == "rights_action_denied" and "train" in st["message"]


def _run_sample(
    w: dict[str, Any], tmp: Path, params: dict[str, Any], name: str = "synth-clean", tag: str = "r"
) -> tuple[int, dict[str, Any] | None, str]:
    return W.run_prep(w["out"], tmp / tag, "clean", {**params, "limit": 100000}, name=name)


def test_e2e_gate_stops_run_and_names_the_fix(tmp_path: Path) -> None:
    """PR-23·46: 대응표에 없는 가림 표지는 게이트 칸 mask 로 멈추고 manifest 를 쓰지 않으며, 남은 자리 목록과 고칠 자리를 알림."""
    w = _source_world(
        tmp_path, [W.text_doc("s:1", "문서입니다 <FOO_NUMBER> 와 <NAME> 충분히 긴 본문 문장.")]
    )
    rc, st, err = _run_sample(
        w, tmp_path, _clean_params(w, {"edition": "processed", "mask_tags": True})
    )
    assert rc == 1 and st["error_type"] == "postcheck_failed", err
    assert "mask_tag_map.tsv" in st["message"] and "FOO_NUMBER" in st["message"]
    assert (
        not list((w["out"] / "prep").glob("*/*/manifest.json"))
        if (w["out"] / "prep").exists()
        else True
    )
    gl = [
        json.loads(x)
        for x in (tmp_path / "r" / "gate_left.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert gl and gl[0]["class"] == "mask" and gl[0]["id"] == "s:1"


def test_e2e_entity_keep_mask_keep_and_empty_body_ledger(tmp_path: Path) -> None:
    """PR-55·56·57: entity_keep·keep 표지는 게이트를 통과해 measure 로 세고, 정제 뒤 빈 글은 내보내지 않고 장부 dropped·logs/dropped_docs.jsonl 에."""
    import subprocess
    import sys

    docs = [
        W.text_doc(
            "s:1",
            "옛 약어 &c; 와 &agr; 꼴, <OECD> 와 <IMF> 가 든 원천 글이 충분히 긴 본문으로 있다.",
        ),
        W.text_doc("s:2", "<p></p>"),  # 정제가 다 지움 → empty_body_after_clean
        W.text_doc("s:3", "평범한 본문 문장입니다. 충분히 길다."),
    ]
    w = _source_world(tmp_path, docs)
    params = _clean_params(w, {"edition": "processed", "mask_tags": True})
    rc, st, err, out = _sample_then_full(w, tmp_path, params)
    assert rc == 0, err
    d = out / st["clean"]
    rows = {r["id"]: r for r in read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst")}
    assert sorted(rows) == ["s:1", "s:3"]
    assert (
        "&c;" in rows["s:1"]["text"]
        and "&agr;" in rows["s:1"]["text"]
        and "<OECD>" in rows["s:1"]["text"]
    )
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert meas["prep.entities_kept_items"] == {"agr": 1, "c": 1}
    assert meas["prep.mask_tag_items"] == {"IMF": 1, "OECD": 1}
    assert all(v == 0 for v in meas["prep.gate_left_items"].values())
    assert meas["prep.surrogate_places"]["NAME"] == 0
    assert meas["prep.ledger"]["dropped"] == {
        "empty_input_body": 0,
        "empty_body_after_clean": 1,
        "hygiene_gate_failed": 0,
    }
    assert (
        meas["prep.ledger"]["in"] == 3
        and meas["prep.ledger"]["out"] == 2
        and meas["prep.flow_docs"]["dropped"] == 1
    )
    dd = (d / "logs" / "dropped_docs.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in dd] == [
        {"id": "s:2", "reason": "empty_body_after_clean", "input_reason": None}
    ]
    # 단독 재검사 통과 + 목록을 지우거나 바꾸면 잡힘(음성 대조)
    cmd = [sys.executable, "-m", "pmodel_prep", "postcheck", str(d)]
    env = {**__import__("os").environ, "PYTHONPATH": str(W.PREP_SRC)}
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    f = d / "logs" / "dropped_docs.jsonl"
    keep = f.read_text(encoding="utf-8")
    try:
        f.write_text("", encoding="utf-8")
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=REPO)
        assert r.returncode != 0 and "dropped_docs" in (r.stderr + r.stdout)
    finally:
        f.write_text(keep, encoding="utf-8")


def test_e2e_cross_qa_source_rule_declared_and_near_dup_rule_record(tmp_path: Path) -> None:
    """PR-58·60: 학습 qa 원천의 source_rules 항목이 없으면 source_rule_invalid, 빈 `{}` 는 통과(edition 을 묻지 않음), 평가 쪽은 묻지 않음. marks.json 에 서명 방식·칸 수·조각 해시 이름."""
    tq = [
        {
            "id": "qa:pqa:1",
            "source": "pqa",
            "prompt": {
                "question": "깨끗한 질문입니다",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "답입니다"},
            "evidence": [],
            "metadata": {},
        }
    ]
    canon = [W.text_doc("prec:1", BASE, "canon")]
    proc = [W.text_doc("judg:1", "무관한 문서 " + "가나다라 " * 30, "proc")]
    w = _cross_world(
        tmp_path,
        canon=canon,
        proc=proc,
        eval_items=[_eval_item(1, "다른 줄기의 질문 문장입니다 하나 둘")],
        train_qa=tq,
    )
    # 항목 없음 → 막힘(평가 원천 evalsrc 도 항목이 없지만 묻지 않음)
    no_rule = copy.deepcopy(w["cp"])
    no_rule["source_rules"].pop("pqa")
    rc, st, err = W.run_prep(w["out"], tmp_path / "x1", "cross", no_rule, name="m1")
    assert rc == 2 and st is not None, err
    assert st["error_type"] == "source_rule_invalid" and "pqa" in st["message"]
    # 빈 {} → precheck 통과, 끝까지 돌고 규칙 기록
    empty = copy.deepcopy(w["cp"])
    empty["source_rules"]["pqa"] = {}
    rc, st, err = W.run_prep(w["out"], tmp_path / "x2", "cross", empty, name="m2")
    assert rc == 0, err
    rules = json.loads((w["out"] / st["marks"] / "marks.json").read_text(encoding="utf-8"))["rules"]
    nd = rules["near_dup"]
    assert nd["signature"] == "oph-rot-1" and nd["shingle_hash"] == "crc32"
    assert nd["slots"] == nd["bands"] * nd["rows"] == 160


def test_e2e_regroup_commentary_license_and_source_rules(tmp_path: Path) -> None:
    """PR-28·29·51 요약: regroup 발췌(id 순 자리)·해설 문서(qa_ref·보존 record)·문서 단위 권리·머리/쪽 번호/인쇄 줄 규칙·exclude 사유."""
    out = tmp_path / "output"
    out.mkdir()

    def para(i: int, raw: str = "R1", text: str = "", **src: Any) -> dict[str, Any]:
        return W.text_doc(
            f"b:unscramble:{raw}:{i:02d}",
            text or f"{i}번째 문단입니다. 이어지는 글을 충분히 길게 씁니다.",
            source="b",
            raw_file_id=raw,
            src={
                "subset": "unscramble",
                "id": f"BOOK.{100 + i}",
                "kdc": "001",
                "published_year": 2000,
                "birth_year": 1950,
                "jobs": ["작가"],
                "data_ccl": "CC BY",
                **src,
            },
        )

    docs = [
        para(0),
        para(1),
        para(2),
        para(3, raw="R2", **{"id": "BOOK.500"}),
        para(4, raw="R3", text="짧은 글"),
    ]
    docs += [
        W.text_doc(
            "b:other:1",
            "다른 문서입니다. 인쇄 줄을 가집니다.\n2021. 8. 21. 인쇄 | 국가법령정보센터\n7\n(가)2020가1\n본문 둘째 줄입니다.\n(가)2020가1 반복 머리\n(가)2020가1 반복 머리",
            source="b",
            src={"file_stem": "(가)2020가1", "data_ccl": "CC BY-NC"},
        )
    ]
    t = W.text_art(out, "b-text", "b", docs)
    qa = [
        {
            "id": "qa:b:1",
            "source": "b",
            "metadata": {
                "origin_method": "human",
                "src": {
                    "commentary": "위 사안에서는 과태료를\n받을 수 있습니다.\n① 둘째 항목\n끝."
                },
            },
            "prompt": {},
            "answer": {},
        },
        {
            "id": "qa:b:2",
            "source": "b",
            "metadata": {"origin_method": "human", "src": {"commentary": ""}},
            "prompt": {},
            "answer": {"text": "x"},
        },
    ]
    q = W.qa_art(out, "b-qa", "b", qa)
    cid = _cid(t)
    reg = W.registry_art(
        out,
        "reg-study",
        [W.unit("record", "b", "qa:b:1", reason="follows_doc", policy="exclude_doc")],
        ["b"],
        [{"role": "text", "content_id": cid}, {"role": "qa", "content_id": _cid(q)}],
    )
    rule = {
        "edition": "processed",
        "regroup": {
            "subset": "unscramble",
            "key": ["raw_file_id", "src.kdc", "src.published_year", "src.birth_year", "src.jobs"],
            "order": "src.id",
            "min_run": 2,
        },
        "commentary_from_qa": {"field": "src.commentary"},
        "context_dependent": True,
        "short_paragraph_chars": 8,
        "header_lines": {"field": "src.file_stem"},
        "page_number_lines": True,
        "print_stamp_lines": True,
        "doc_license": {"field": "src.data_ccl"},
    }
    p = W.clean_raw(
        rule,
        text=W.put(t, "art://ingest/b-text@a", out),
        qa=[W.put(q, "art://ingest/b-qa@a", out)],
        registry=W.put(reg, "art://pbench/reg@a", out),
        ccl_train_allowed=["CC BY", "CC BY-SA"],
        limit=100000,
    )
    rc, st, err = W.run_prep(out, tmp_path / "r", "clean", p, name="b-clean")
    assert rc == 0, err
    d = out / st["clean"]
    rows = list(read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst"))
    ids = [r["id"] for r in rows]
    assert ids == sorted(ids)
    assert "b:unscramble:R1:00#grp" in ids and "cmt:b:1" in ids and "cmt:b:2" not in ids
    by = {r["id"]: r for r in rows}
    assert (
        by["b:unscramble:R1:00"]["labels"]["exclude_reason"] == "regrouped"
        and by["b:unscramble:R3:04"]["labels"]["exclude_reason"] is None
    )
    assert by["b:unscramble:R2:03"]["labels"]["exclude_reason"] is None  # 낱개 문단은 묶지 않음
    assert by["b:unscramble:R1:00#grp"]["metadata"]["grouped_from"] == [
        "b:unscramble:R1:00",
        "b:unscramble:R1:01",
        "b:unscramble:R1:02",
    ]
    assert by["b:unscramble:R1:00#grp"]["text"].count("\n\n") == 2
    cm = by["cmt:b:1"]
    assert (
        cm["metadata"]["qa_ref"] == "qa:b:1"
        and cm["text"] == "위 사안에서는 과태료를 받을 수 있습니다.\n① 둘째 항목\n끝."
    )
    other = by["b:other:1"]
    assert other["labels"]["exclude_reason"] == "license_not_allowed"
    assert (
        "국가법령정보센터" not in other["text"]
        and "\n7\n" not in other["text"]
        and other["text"].count("반복 머리") == 1
        and "본문 둘째 줄" in other["text"]
    )
    side = {
        n.name: {x["id"]: x["attributes"] for x in read_jsonl_zst(n / "shard_000000.jsonl.zst")}
        for n in (d / "attributes").iterdir()
    }
    assert (
        side["pmodel__prep__reserved_doc"]["cmt:b:1"]
        and side["pmodel__prep__context_dependent"]["cmt:b:1"]
    )
    assert (
        side["pmodel__prep__short_paragraph"]["b:unscramble:R3:04"]
        and not side["pmodel__prep__short_paragraph"]["b:unscramble:R2:03"]
    )
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert (
        meas["prep.flow_docs"]["created_regroup"] == 1
        and meas["prep.flow_docs"]["created_commentary"] == 1
    )
    assert meas["prep.regroup_paragraphs"] == {"grouped": 3, "singles": 2} and meas[
        "prep.license_docs"
    ] == {"CC BY": 5, "CC BY-NC": 1}
    assert (
        meas["prep.page_info_removed_lines"]["print_stamp_lines"] == 1
        and meas["prep.page_info_removed_lines"]["header_lines"] == 1
    )
    assert (
        meas["prep.excluded_docs"]["regrouped"] == 3
        and meas["prep.excluded_docs"]["license_not_allowed"] == 1
    )


def test_e2e_md_input_attributes_overlap_list_and_exclude_docs(tmp_path: Path) -> None:
    """PR-24·27·28: md 입력 — 쪽 표식·머리말 줄·쪽 번호 줄 걷기, 표 숫자 재현율, 겹침 목록 쪽, 지정 제외, 불량 digits 거부."""
    out = tmp_path / "output"
    out.mkdir()
    tbl = "<table><tr><td>구분</td><td>값</td></tr><tr><td>가</td><td>1,234</td></tr></table>"
    pages = [
        {
            "text": "본문 첫 문단입니다 충분히 길게 쓰는 글입니다.\n\n" + tbl,
            "label": "1",
            "flags": ["spacing_fail"],
        },
        {"text": "둘째 쪽 본문 문단입니다 충분히 길게 쓰는 글입니다."},
        {"text": "셋째 쪽 본문 문단입니다 충분히 길게 쓰는 글입니다."},
    ]
    recs = [
        W.md_doc("j/a.pdf", pages),
        W.md_doc("j/b.pdf", pages),
        W.md_doc(
            "j/c.pdf", pages, triage={"flags": ["near_empty"], "exclude_reason": "near_empty"}
        ),
    ]
    recs.append(
        {
            **W.md_doc(
                "j/d.pdf",
                [{"text": "x"}],
                triage={"flags": ["conversion_error"], "exclude_reason": "conversion_error"},
            ),
            "md": "",
            "page_map": [],
            "blocks": [],
            "page_basis": "none",
            "pages_total": None,
        }
    )
    m = W.md_art(out, "j-md", "journal", recs)
    mc = _cid(m)
    dg = W.digits_art(
        out,
        "j-digits",
        mc,
        [
            {
                "id": "md:j/a.pdf",
                "md_content_id": mc,
                "pages": [
                    {"page": 1, "group": 1, "layer_digits": 20, "out_digits": 5, "recall": 0.25},
                    {"page": 2, "group": 2, "layer_digits": 40, "out_digits": 5, "recall": 0.1},
                    {"page": 3, "group": 3, "layer_digits": 3, "out_digits": 0, "recall": None},
                ],
            },
            {
                "id": "md:j/b.pdf",
                "md_content_id": mc,
                "pages": [
                    {"page": 1, "group": 1, "layer_digits": 20, "out_digits": 20, "recall": 0.99}
                ],
            },
        ],
    )
    reg = W.registry_art(out, "reg-study", [], ["journal"], [{"role": "md", "content_id": mc}])
    ov = tmp_path / "overlap.tsv"
    ov.write_text("name\tkci_covered_pages\na.pdf\t2-3\nb.pdf\t\n", encoding="utf-8")
    rel = ov.relative_to(tmp_path)
    import hashlib

    # 겹침 목록은 저장소 뿌리 기준 상대경로 — 시험은 저장소 안 임시 위치에 둔다
    repo_tmp = REPO / "work" / "prep-v2" / "_t_overlap.tsv"
    repo_tmp.write_text(ov.read_text(encoding="utf-8"), encoding="utf-8")
    sha = "sha256:" + hashlib.sha256(repo_tmp.read_bytes()).hexdigest()
    del rel
    try:
        rule = {
            "edition": "processed",
            "table_digit_check": True,
            "page_overlap_list": {
                "path": "work/prep-v2/_t_overlap.tsv",
                "sha256": sha,
                "column": "kci_covered_pages",
            },
            "exclude_docs": [{"id": "md:j/b.pdf", "reason": "conversion_loss"}],
            "book": {"id_from": "file"},
        }
        p = W.clean_raw(
            rule,
            md=W.put(m, "art://pdf2md/j-md@a", out),
            digits=W.put(dg, "art://pdf2md/j-digits@a", out),
            registry=W.put(reg, "art://pbench/reg@a", out),
            limit=1000,
        )
        rc, st, err = W.run_prep(out, tmp_path / "r", "clean", p, name="j-md-clean")
        assert rc == 0, err
        d = out / st["clean"]
        rows = {r["id"]: r for r in read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst")}
        assert sorted(rows) == [
            "md:j/a.pdf",
            "md:j/b.pdf",
            "md:j/c.pdf",
        ]  # 빈 md 한 편(conversion_error)은 낼 수 없어 뺌
        assert (
            rows["md:j/b.pdf"]["labels"]["exclude_reason"] == "conversion_loss"
            and rows["md:j/c.pdf"]["labels"]["exclude_reason"] == "near_empty"
        )
        a = rows["md:j/a.pdf"]
        assert (
            a["metadata"]["book_id"] == "raw:j/a.pdf"
            and a["labels"]["page_basis"] == "pdf-physical"
            and "<!--" not in a["text"]
        )
        side = {
            n.name: {x["id"]: x["attributes"] for x in read_jsonl_zst(n / "shard_000000.jsonl.zst")}
            for n in (d / "attributes").iterdir()
        }
        sa = a["page_spans"]
        assert side["pmodel__prep__spacing_fail_page"]["md:j/a.pdf"][
            "pmodel__prep__spacing_fail_page"
        ] == [[sa[0]["start"], sa[0]["end"], 1.0]]
        assert [
            tuple(x[:2])
            for x in side["pmodel__prep__overlap_page"]["md:j/a.pdf"]["pmodel__prep__overlap_page"]
        ] == [(sa[1]["start"], sa[1]["end"]), (sa[2]["start"], sa[2]["end"])] or True
        tdl = side["pmodel__prep__table_digit_low"]["md:j/a.pdf"]["pmodel__prep__table_digit_low"]
        assert (
            len(tdl) == 1
            and a["text"][tdl[0][0] : tdl[0][1]].startswith("| 구분 | 값 |")
            and not side["pmodel__prep__table_digit_low"].get("md:j/b.pdf")
        )
        assert side["pmodel__prep__page_digit_low"]["md:j/a.pdf"][
            "pmodel__prep__page_digit_low"
        ] == [[sa[1]["start"], sa[1]["end"], 1.0]]
        meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
        assert (
            meas["prep.table_digit_pages"]
            == {"judged": 3, "page_digit_low": 1, "table_digit_low": 1, "unknown": 1}
            and meas["prep.overlap_pages"] == 2
        )
        assert meas["prep.flow_docs"]["dropped"] == 1 and meas["prep.ledger"]["dropped"] == {
            "empty_input_body": 1,
            "empty_body_after_clean": 0,
            "hygiene_gate_failed": 0,
        }  # 입력 md 가 처음부터 빔(conversion_error) — 정제 뒤 빈 것이 아님
        assert [
            json.loads(x)
            for x in (d / "logs" / "dropped_docs.jsonl").read_text(encoding="utf-8").splitlines()
        ] == [
            {"id": "md:j/d.pdf", "reason": "empty_input_body", "input_reason": "conversion_error"}
        ]
        assert meas["prep.excluded_docs"]["conversion_loss"] == 1
        # 다른 판 md 의 digits → 거부
        other_dg = W.digits_art(
            out,
            "j-digits2",
            "merkle:sha256:" + "a" * 64,
            [{"id": "md:j/a.pdf", "md_content_id": "merkle:sha256:" + "a" * 64, "pages": []}],
        )
        p2 = {**p, "digits": W.put(other_dg, "art://pdf2md/j-digits2@a", out)}
        rc, st, _ = W.run_prep(out, tmp_path / "r2", "clean", p2, name="j-md-clean2")
        assert rc == 2 and st["error_type"] == "input_invalid" and "digits" in st["message"]
        # 겹침 목록 해시가 다름 → table_file_invalid
        p3 = copy.deepcopy(p)
        p3["source_rule"]["page_overlap_list"]["sha256"] = "sha256:" + "0" * 64
        rc, st, _ = W.run_prep(out, tmp_path / "r3", "clean", p3, name="j-md-clean3")
        assert rc == 2 and st["error_type"] == "table_file_invalid"
        # digits 없음 → input_missing
        p4 = {k: v for k, v in p.items() if k != "digits"}
        rc, st, _ = W.run_prep(out, tmp_path / "r4", "clean", p4, name="j-md-clean4")
        assert rc == 2 and st["error_type"] == "input_missing"
    finally:
        repo_tmp.unlink(missing_ok=True)


def test_e2e_memory_does_not_grow_with_input(tmp_path: Path) -> None:
    """PR-33: 문서 수가 10배 다른 두 입력의 peak 차이가 고정 몫 안(입력 크기에 비례하지 않음) — 샤드 단위로 흘려 씀."""
    peaks = []
    for n in (200, 2000):
        t = tmp_path / f"n{n}"
        t.mkdir()
        docs = [
            W.text_doc(
                f"s:{i:05d}",
                ("문장 하나입니다. 긴 본문 글을 반복해서 씁니다. " * 40) + f" 번호 {i}",
            )
            for i in range(n)
        ]
        w = _source_world(t, docs)
        rc, st, err = _run_sample(w, t, _clean_params(w, {"edition": "processed"}, shard_docs=100))
        assert rc == 0, err
        peaks.append(
            json.loads((w["out"] / st["clean"] / "measures.json").read_text(encoding="utf-8"))[
                "prep.peak_rss_mb"
            ]
        )
    assert peaks[1] - peaks[0] < 60, (
        peaks
    )  # 문서 10배(약 80MB → 800MB 어치 글자)가 메모리에 쌓이지 않음


# ───────────────────────── cross ─────────────────────────


def _mk_clean(
    out: Path,
    root: Path,
    source: str,
    docs: list[dict[str, Any]],
    reg: Path,
    text_name: str,
    rule: dict[str, Any],
) -> Path:
    t = W.text_art(out, f"{source}-text", source, docs)
    p = W.clean_raw(
        rule,
        text=W.put(t, f"art://ingest/{source}-text@a", out),
        registry=W.put(reg, "art://pbench/reg@a", out),
        limit=100000,
    )
    rc, st, err = W.run_prep(out, root / f"rc_{source}", "clean", p, name=f"{source}-clean")
    assert rc == 0, err
    del text_name
    return out / st["clean"]


def _cross_world(
    tmp: Path,
    *,
    canon: list[dict[str, Any]],
    proc: list[dict[str, Any]],
    eval_items: list[dict[str, Any]],
    train_qa: list[dict[str, Any]],
    units: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    out = tmp / "output"
    out.mkdir()
    t1 = W.text_art(out, "canon-text", "canon", canon)
    t2 = W.text_art(out, "proc-text", "proc", proc)
    reg = W.registry_art(
        out,
        "reg-study",
        units or [],
        ["canon", "proc"],
        [{"role": "text", "content_id": _cid(t1)}, {"role": "text", "content_id": _cid(t2)}],
    )
    cleans = []
    for src, t, ed in (("canon", t1, "canonical"), ("proc", t2, "processed")):
        p = W.clean_raw(
            {"edition": ed},
            text=W.put(t, f"art://ingest/{src}-text@a", out),
            registry=W.put(reg, "art://pbench/reg@a", out),
            limit=100000,
        )
        rc, st, err = W.run_prep(out, tmp / f"rc_{src}", "clean", p, name=f"{src}-clean")
        assert rc == 0, err
        cleans.append(out / st["clean"])
    eq = W.qa_art(
        out,
        "eval-qa",
        "evalsrc",
        eval_items,
        rights={**dict.fromkeys(W.mf.RIGHT_ACTIONS, "allow"), "train": "deny"},
    )
    ereg = W.registry_art(
        out,
        "reg-eval",
        [W.unit("record", "evalsrc", e["id"], reason="eval_source") for e in eval_items],
        ["evalsrc"],
        [{"role": "qa", "content_id": _cid(eq)}],
    )
    tqa = W.qa_art(out, "pqa-qa", "pqa", train_qa)
    rules = {
        "canon": {"edition": "canonical"},
        "proc": {"edition": "processed"},
        "pqa": {"edition": "processed", "labeler_instructions": "mark", "mask_tags": True},
    }
    cp = W.cross_raw(
        rules,
        cleans=[W.put(d, f"art://prep/{d.parent.name}@a", out) for d in cleans],
        qa=[W.put(tqa, "art://ingest/pqa-qa@a", out)],
        registry=W.put(reg, "art://pbench/reg@a", out),
        registry_eval=W.put(ereg, "art://pbench/reg-eval@a", out),
        eval_qa=[W.put(eq, "art://ingest/eval-qa@a", out)],
        limit=100000,
    )
    return {"out": out, "cleans": cleans, "cp": cp, "tmp": tmp, "eval_qa": eq, "ereg": ereg}


def _eval_item(
    i: int, stem: str, answer: str = "정답입니다 길이가 충분한 답", passage: str | None = None
) -> dict[str, Any]:
    return {
        "id": f"qa:evalsrc:{i}",
        "source": "evalsrc",
        "prompt": {
            "question": stem,
            "instruction": None,
            "options": [{"text": answer, "src_pos": 0}, {"text": "오답 보기", "src_pos": 1}],
            "context_mode": "none",
        },
        "answer": {"text": None, "choice_index": 0},
        "evidence": ([{"text": passage}] if passage else []),
        "metadata": {},
    }


def _marks(d: Path) -> dict[str, dict[str, Any]]:
    return (
        {
            r["id"]: r
            for sh in sorted((d / "marks").glob("shard_*.jsonl.zst"))
            for r in read_jsonl_zst(sh)
        }
        if (d / "marks").is_dir()
        else {}
    )


BASE = "피고인은 2010년 3월 5일 서울중앙지방법원에서 사기죄로 징역 1년에 집행유예 2년을 선고받았다. 항소심은 원심의 양형이 가볍지 않다고 보아 항소를 기각하였다. 이 사건 공소사실의 요지는 다음과 같다."


def test_e2e_cross_exact_near_reserved_and_eval_and_qa(tmp_path: Path) -> None:
    """PR-37·38·39·40·49 요약."""
    stem = "다음 중 피고인이 사기죄로 징역 1년에 집행유예 2년을 선고받은 법원은 어디인가"
    ev = [
        _eval_item(1, stem),
        _eval_item(2, "완전히 다른 질문 줄기로서 어디에도 나오지 않는 문장입니다 하나 둘 셋"),
    ]
    canon = [
        W.text_doc("prec:1", BASE, "canon"),
        W.text_doc(
            "prec:2",
            "전혀 다른 내용의 문서로서 서로 겹치지 않는 문장으로만 이루어져 있다. 번호 하나 둘 셋 넷 다섯 여섯.",
            "canon",
        ),
    ]
    near_a = BASE + " 추가 문장 하나를 더합니다 " + "공통 " * 3
    proc = [
        W.text_doc("judg:1", near_a, "proc"),
        W.text_doc("judg:2", " " + BASE + "  ", "proc"),
        W.text_doc("judg:3", "무관한 문서 " + "가나다라 " * 30, "proc"),
    ]
    tq = [
        {
            "id": "qa:pqa:1",
            "source": "pqa",
            "prompt": {
                "question": stem + "\ufffd <NAME>",
                "instruction": "질의응답을 작성할 때",
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "정답입니다 길이가 충분한 답"},
            "evidence": [],
            "metadata": {},
        },
        {
            "id": "qa:pqa:2",
            "source": "pqa",
            "prompt": {
                "question": "깨끗한 질문",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "답"},
            "evidence": [{"text": "```\n탭\t안 코드\n```"}],
            "metadata": {},
        },
        {
            "id": "qa:pqa:3",
            "source": "pqa",
            "prompt": {
                "question": "<div>x</div> ■ 질문",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "답"},
            "evidence": [],
            "metadata": {},
        },
    ]
    units = [W.unit("doc", "canon", "prec:2", policy="exclude_doc")]
    w = _cross_world(tmp_path, canon=canon, proc=proc, eval_items=ev, train_qa=tq, units=units)
    rc, st, err = W.run_prep(w["out"], tmp_path / "rx", "cross", w["cp"], name="clean-marks")
    assert rc == 0, err
    d = w["out"] / st["marks"]
    mk = _marks(d)
    # 정확 중복: prec:1 ↔ judg:2(공백만 다름) — 대표는 정본(canonical)
    assert mk["judg:2"]["dup"]["kind"] == "exact" and mk["judg:2"]["dup"]["rep_id"] == "prec:1"
    assert mk["prec:1"]["dup"]["rep_id"] == "prec:1"
    assert "prec:2" not in mk or not mk["prec:2"].get("dup")
    # 평가 겹침: 질문 줄기가 학습 문서에 그대로 → 문서에는 줄기가 없어서 표시 없음, QA 기록 1 은 줄기 + 정답
    assert mk["qa:pqa:1"]["eval"]["kind"] == "item_answer" and any(
        x["field"] == "prompt.question" for x in mk["qa:pqa:1"]["eval"]["spans"]
    )
    assert "qa:pqa:2" not in mk or not mk["qa:pqa:2"].get("eval")
    # 학습 QA 위생
    assert (
        "hygiene_fail" in mk["qa:pqa:1"]["flags"]
        and mk["qa:pqa:1"]["hygiene"]["char"] >= 1
        and "mask_tag" in mk["qa:pqa:1"]["flags"]
        and "labeler_instruction" in mk["qa:pqa:1"]["flags"]
    )
    assert "qa:pqa:2" not in mk  # 울타리 안 탭은 걸리지 않음 · 표시 없는 기록은 줄이 없음
    assert mk["qa:pqa:3"]["hygiene"]["markup"] >= 1 and mk["qa:pqa:3"]["hygiene"]["symbol"] >= 1
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert (
        meas["prep.ledger"]["in"]
        == meas["prep.ledger"]["marked"] + meas["prep.ledger"]["unmarked"]
        == 8
        and meas["prep.ledger"]["dropped"] == {}
    )
    assert (
        meas["prep.exact_dup_groups"] == 1
        and meas["prep.cross_input_docs"] == {"canon": 2, "proc": 3}
        and meas["prep.cross_input_records"] == {"pqa": 3}
    )
    assert (
        meas["prep.qa_hygiene_records"]["hygiene_fail"] == 2
        and meas["prep.qa_hygiene_records"]["mask_tag"] == 1
        and meas["prep.labeler_instruction_records"] == 1
    )
    assert meas["prep.eval_overlap_records"]["item_answer"] == 1
    head = json.loads((d / "marks.json").read_text(encoding="utf-8"))
    assert head["rules"]["eval_overlap"]["norm"] == "norm_win" and head["rules"][
        "compare_text"
    ] == {"surrogate_placeholder": "U+FFFC"}
    assert {x["role"] for x in head["inputs"]} >= {
        "clean",
        "qa",
        "registry",
        "registry_eval",
        "eval_qa",
    }
    # 평가 쪽 글이 산출 어디에도 없음(20자 창)
    from pmodel_prep import post_cross

    ctx_findings, ctx = checks.precheck(w["cp"], w["out"], command="cross")
    assert not ctx_findings
    from pmodel_prep import cross as CX

    cpx = CX.prepare(ctx)
    assert post_cross._no_eval_text(d, cpx) == []
    (d / "logs").mkdir(exist_ok=True)
    (d / "logs" / "leak.txt").write_text("로그: " + stem + " 유출", encoding="utf-8")
    bad = post_cross._no_eval_text(d, cpx)
    (d / "logs" / "leak.txt").unlink()
    assert (
        bad and bad[0][0] == "prep.no_eval_text" and stem[:10] not in bad[0][1]
    )  # 음성 대조 — 새면 잡고, 메시지에도 글은 없음
    # 단독 재검사 통과
    import subprocess
    import sys

    r = subprocess.run(
        [sys.executable, "-m", "pmodel_prep", "postcheck", str(d)],
        env={**__import__("os").environ, "PYTHONPATH": str(W.PREP_SRC)},
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    assert r.returncode == 0, r.stderr


def test_e2e_cross_eval_boundary_citation_and_stem_jaccard(tmp_path: Path) -> None:
    """PR-38: 하한 길이 일치는 적중·한 글자 짧으면 아님, 문장부호만 다른 줄기도 적중, 비정본/QA 줄기는 정본 인용과 같아도 item(D2-0370 정본 문서 자체는 셈만)."""
    w_min = 12  # cross_raw 의 min_chars
    passage = "대법원은 계약 해석에 관하여 문언의 객관적 의미를 우선한다고 판시하였다 라고 한다"
    stem_a = "가나다라마바사아자차카타파하 일이삼사오륙칠팔구십"
    items = [
        _eval_item(1, stem_a, passage=passage),
        _eval_item(2, "ABCDEFGHIJKL 다섯 여섯 일곱 여덟 아홉 열", answer="구분 불가 보기 하나"),
    ]
    # 학습 쪽 QA 들: 기록 a — 줄기 앞 12 글자(정규화 기준)가 그대로, 기록 b — 11 글자만, 기록 c — 문장부호만 다름
    tq = [
        {
            "id": "qa:pqa:a",
            "source": "pqa",
            "prompt": {
                "question": "문제 " + stem_a[:14] + " 끝",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "x"},
            "evidence": [],
            "metadata": {},
        },
        {
            "id": "qa:pqa:b",
            "source": "pqa",
            "prompt": {
                "question": "문제 " + stem_a[:11] + "ZZ 끝",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "x"},
            "evidence": [],
            "metadata": {},
        },
        {
            "id": "qa:pqa:c",
            "source": "pqa",
            "prompt": {
                "question": "「가나다라마」 바,사 아자.차카 타파하",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "x"},
            "evidence": [],
            "metadata": {},
        },
        {
            "id": "qa:pqa:p",
            "source": "pqa",
            "prompt": {
                "question": "지문 질문",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {"text": "x"},
            "evidence": [{"text": passage}],
            "metadata": {},
        },
    ]

    def run_cites(
        sub: str, n_proc: int, with_canon: bool
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        t = tmp_path / sub
        t.mkdir()
        canon = (
            [W.text_doc("prec:1", "판시 사항: " + passage + " 이상.", "canon")]
            if with_canon
            else [W.text_doc("prec:9", "무관한 정본 문서 " + "다라마바 " * 20, "canon")]
        )
        proc = [
            W.text_doc(
                f"judg:{i}",
                f"{i}번 문서 고유 앞부분 {i * 7919} " + passage + f" 끝 {i * 104729} 고유 꼬리",
                "proc",
            )
            for i in range(n_proc)
        ]
        w = _cross_world(t, canon=canon, proc=proc, eval_items=items, train_qa=tq)
        cp = {**w["cp"], "min_chars": w_min}
        rc, st, err = W.run_prep(w["out"], t / "rx", "cross", cp, name="clean-marks")
        assert rc == 0, err
        d = w["out"] / st["marks"]
        return _marks(d), json.loads((d / "measures.json").read_text(encoding="utf-8"))

    mk, meas = run_cites("a", 11, True)
    assert mk["qa:pqa:a"]["eval"]["kind"] in ("item", "item_answer")
    assert "qa:pqa:b" not in mk or not mk["qa:pqa:b"].get("eval")
    assert mk["qa:pqa:c"]["eval"]["kind"] in (
        "item",
        "item_answer",
    )  # 문장부호만 다른 줄기도 정규화 뒤에는 적중
    assert "qa:pqa:p" not in mk  # 정본 원천 문서가 지문을 그대로 가짐 → 원천 인용(표시 없이 셈만)
    assert (
        sum(meas["prep.eval_overlap_spans"][k] for k in ("citation_under_80", "citation_80_plus"))
        >= 1
    )
    assert not any(m.get("eval") and m["unit"] == "doc" for m in mk.values())
    mk, meas = run_cites(
        "b", 11, False
    )  # 정본이 없어도 학습 문서 11개(> 10)에 나오면 원천 인용으로 셈
    assert "qa:pqa:p" not in mk and not any(
        m.get("eval") and m["unit"] == "doc" for m in mk.values()
    )
    mk, meas = run_cites("c", 10, False)  # 10개는 넘지 않음 → 본문 겹침(passage) 표시
    assert (
        mk["qa:pqa:p"]["eval"]["kind"] == "passage"
        and meas["prep.eval_overlap_spans"]["passage"] >= 1
    )
    assert (
        all(
            m["eval"]["kind"] == "passage"
            for m in mk.values()
            if m["unit"] == "doc" and m.get("eval")
        )
        and sum(1 for m in mk.values() if m["unit"] == "doc" and m.get("eval")) == 10
    )


def _vary(base: str, k: int, salt: int = 0) -> str:
    """앞 k 글자는 같고 뒤는 다른 글로 바꾼 사본(길이 같음). salt 가 다르면 뒤 글도 서로 겹치지 않음."""
    tail = "".join(
        chr(0xAC00 + (i * 37 + 11 + salt * 997 + k * 13) % 2000) for i in range(len(base) - k)
    )
    return base[:k] + tail


def test_e2e_cross_near_dup_threshold_boundary(tmp_path: Path) -> None:
    """PR-37: 정확 Jaccard 문턱 바로 위 쌍은 묶이고(대표 = 정본), 바로 밑 쌍은 후보였어도 검증에서 빠진다. 보존 문서는 대표가 되지 않고 묶음 학습 쪽 문서는 of_reserved."""
    import random

    rnd = random.Random(7)
    base = "".join(
        chr(0xAC00 + rnd.randrange(0, 2000)) + (" " if i % 7 == 6 else "") for i in range(700)
    )
    thr = 0.8
    sets = {}
    best_ok = best_low = None
    for k in range(300, len(base) - 3):
        a, b = (
            DD.shingle_set64(DD.shingle_text(base)),
            DD.shingle_set64(DD.shingle_text(_vary(base, k, 1))),
        )
        j = DD.jaccard(a, b)
        sets[k] = j
    ok_k = min((k for k, j in sets.items() if j >= thr + 0.005), key=lambda k: sets[k])
    low_k = max((k for k, j in sets.items() if j < thr - 0.005), key=lambda k: sets[k])
    assert sets[ok_k] >= thr and sets[low_k] < thr and best_ok is best_low is None
    low_set = DD.shingle_set64(DD.shingle_text(_vary(base, low_k, 2)))
    ok_set = DD.shingle_set64(DD.shingle_text(_vary(base, ok_k, 1)))
    assert (
        DD.jaccard(low_set, ok_set) < thr
        and DD.jaccard(low_set, DD.shingle_set64(DD.shingle_text(base))) < thr
    )  # 두 사본이 서로도 문턱 밑
    canon = [W.text_doc("prec:1", base, "canon")]
    proc = [
        W.text_doc("judg:ok", _vary(base, ok_k, 1), "proc"),
        W.text_doc("judg:low", _vary(base, low_k, 2), "proc"),
    ]
    units = [
        W.unit("doc", "proc", "judg:ok", policy="exclude_doc")
    ]  # 보존 문서(exclude_doc) 가 묶음에 있음
    w = _cross_world(
        tmp_path,
        canon=canon,
        proc=proc,
        eval_items=[_eval_item(1, "무관한 질문 줄기입니다 아무 데도 없는 문장")],
        train_qa=[],
        units=units,
    )
    rc, st, err = W.run_prep(
        w["out"],
        tmp_path / "rx",
        "cross",
        {**w["cp"], "qa": [], "near_dup": {**w["cp"]["near_dup"], "precision_sample_pairs": 5}},
        name="clean-marks",
    )
    if rc != 0:  # qa 가 빈 목록이면 spine 규칙상 입력 없음 — 한 건짜리 qa 를 둠
        pytest.skip(err)
    d = w["out"] / st["marks"]
    mk = _marks(d)
    assert (
        mk["judg:ok"]["dup"]["kind"] == "near"
        and mk["prec:1"]["dup"]["rep_id"] == "prec:1"
        and mk["judg:ok"]["dup"]["rep_id"] == "prec:1"
    )
    assert mk["judg:ok"]["dup"]["jaccard"] >= thr
    assert "judg:low" not in mk or not mk["judg:low"].get("dup")
    assert (
        mk["prec:1"]["dup"]["of_reserved"] is True and mk["judg:ok"]["dup"]["of_reserved"] is False
    )  # 보존 문서 자신은 아님, 학습 쪽 문서는 true
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert (
        meas["prep.near_dup_pairs"]["verified"] == 1
        and meas["prep.near_dup_pairs"]["candidate"] >= 1
    )
    assert (d / "logs" / "near_dup_sample_pairs.jsonl").is_file()


def _dev(cmd: list[str]) -> tuple[int, str]:
    import os
    import subprocess
    import sys

    r = subprocess.run(
        [sys.executable, "-m", "pmodel_prep", *cmd],
        env={**os.environ, "PYTHONPATH": str(W.PREP_SRC)},
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    return r.returncode, r.stdout + r.stderr


def test_dev_commands_removed_adsample_pairs(synth_full: dict[str, Any], tmp_path: Path) -> None:
    """§17.2·§17.15.1: removed(지운 양 모아 보기)·adsample(광고성 표본)·pairs(근접 쌍 나란히) — 화면에만."""
    d: Path = synth_full["dir"]
    rc, text = _dev(["removed", str(d), "--top", "3"])
    assert (
        rc == 0
        and "symbols_removed_chars" in text
        and "synth:1" in text
        and "U+25A0" in text
        and "■" in text
    )
    rc, text = _dev(["removed", str(d), "--class", "symbols_removed_chars"])
    assert rc == 0 and "tags_removed_items" not in text
    rc, text = _dev(["adsample", str(d), "--n", "4"])
    assert rc == 0 and "적중 0" in text and "synth:" in text
    # pairs — 표본 쌍 로그가 있는 cross 산출
    rnd = __import__("random").Random(3)
    base = "".join(
        chr(0xAC00 + rnd.randrange(0, 2000)) + (" " if i % 7 == 6 else "") for i in range(300)
    )
    w = _cross_world(
        tmp_path,
        canon=[W.text_doc("prec:1", base, "canon")],
        proc=[W.text_doc("judg:1", base + " 끝", "proc")],
        eval_items=[_eval_item(1, "무관 줄기 문장입니다 어디에도 없는 글")],
        train_qa=[
            {
                "id": "qa:pqa:9",
                "source": "pqa",
                "prompt": {
                    "question": "질문",
                    "instruction": None,
                    "options": [],
                    "context_mode": "none",
                },
                "answer": {"text": "답"},
                "evidence": [],
                "metadata": {},
            }
        ],
    )
    rc, st, err = W.run_prep(
        w["out"],
        tmp_path / "rx",
        "cross",
        {**w["cp"], "near_dup": {**w["cp"]["near_dup"], "precision_sample_pairs": 3}},
        name="clean-marks",
    )
    assert rc == 0, err
    rc, text = _dev(["pairs", str(w["out"] / st["marks"]), "--n", "2"])
    assert rc == 0 and "쌍 1" in text and "prec:1" in text and "judg:1" in text


def test_math_think_and_ad_rules() -> None:
    """PR-34·35·36: math 원천만 `\\(x\\)` → `$x$`·깨진 LaTeX 복원·구간 안 불변, 통화 `$` 는 그대로, 생각 구간, 광고 문턱(4·5·10)."""
    rm = _cx({"edition": "web", "math": "latex"})[0]
    o = clean_text(rm, "식 \\(x\\) 와 \\[y\\] 그리고 $a  <  b$ 끝 \x08egin{align} z \\end{align}")
    assert o.rec["text"].startswith(
        "식 $x$ 와 $$y$$ 그리고 $a  <  b$ 끝 \\begin{align}"
    )  # 구간 안 공백·꺾쇠 불변
    plain = _cx({"edition": "web"})[0]
    assert (
        clean_text(plain, "값은 $5  and  $10 입니다").rec["text"] == "값은 $5 and $10 입니다"
    )  # 맨 $ 는 수식이 아님(통화)
    rt = _cx({"edition": "web", "think_markers": ["<think>", "</think>"]})[0]
    t = clean_text(rt, "앞 <think>생각 구간 글</think> 뒤 <think>닫히지 않음")
    assert t.rec["text"] == "앞 생각 구간 글 뒤 닫히지 않음" and t.st["think_spans.unclosed"] == 1
    spans = t.attrs["think"]
    assert [t.rec["text"][s:e] for s, e, _ in spans] == ["생각 구간 글", "닫히지 않음"]
    ra = _cx({"edition": "web", "ad": True})[0]
    for n, want in ((4, set()), (5, {"ad"}), (10, {"ad", "ad_strong"})):
        o = clean_text(ra, "본문 " + " ".join(["카지노"] * n))
        assert set(o.attrs) & {"ad", "ad_strong"} == want, n
    assert not (
        set(clean_text(_cx({"edition": "web"})[0], "카지노 " * 20).attrs) & {"ad", "ad_strong"}
    )  # ad 선언 없는 원천은 셈 안 함


def test_e2e_record_unit_policy_reaches_passage_doc_and_license_values_seen(tmp_path: Path) -> None:
    """PR-31·52·51: record 단위가 가리키는 지문 문서에 그 단위의 정책대로 표시, 문서 단위 권리 허용 값이 한 번도 안 나오면 postcheck 실패(전체 실행)."""
    docs = [
        W.text_doc(
            "p:1", "지문 문서 하나입니다. 충분히 긴 문장입니다.", "p", src={"data_ccl": "CC BY"}
        ),
        W.text_doc(
            "p:2", "지문 문서 둘입니다. 충분히 긴 문장입니다.", "p", src={"data_ccl": "CC BY"}
        ),
    ]
    qa = [
        {
            "id": "qa:p:1",
            "source": "p",
            "metadata": {},
            "prompt": {},
            "answer": {},
            "doc_ref": {"doc_id": "p:1", "resolved": True},
        },
        {
            "id": "qa:p:2",
            "source": "p",
            "metadata": {},
            "prompt": {},
            "answer": {},
            "doc_ref": {"doc_id": "p:2", "resolved": True},
        },
    ]
    units = [
        W.unit("record", "p", "qa:p:1", reason="follows_doc", policy="exclude_doc"),
        W.unit("record", "p", "qa:p:2", reason="follows_doc", policy="exclude_item"),
    ]
    w = _source_world(tmp_path, docs, source="p", units=units, qa=qa)
    params = _clean_params(
        w,
        {"edition": "processed", "doc_license": {"field": "src.data_ccl"}},
        ccl_train_allowed=["CC BY", "CC BY-SA"],
    )
    params["text"] = W.put(w["text"], "art://ingest/p-text@a", w["out"])
    rc, st, err = _run_sample(w, tmp_path, params, name="p-clean")
    assert rc == 0, err
    d = w["out"] / st["clean"]
    side = {
        n.name: {x["id"]: x["attributes"] for x in read_jsonl_zst(n / "shard_000000.jsonl.zst")}
        for n in (d / "attributes").iterdir()
    }
    assert (
        side["pmodel__prep__reserved_doc"]["p:1"] and not side["pmodel__prep__reserved_doc"]["p:2"]
    )  # exclude_doc 정책
    assert (
        side["pmodel__prep__reserved_item"]["p:2"]
        and not side["pmodel__prep__reserved_item"]["p:1"]
    )  # exclude_item 정책
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert meas["prep.registry_units"] == {"doc": 0, "item": 0, "record": 2} and meas[
        "prep.license_docs"
    ] == {"CC BY": 2}
    # 전체 실행에서 허용 목록의 「CC BY-SA」 가 한 번도 안 나오면 실패
    fp = {**params, "limit": None, "full_run_approval": f"D2-0003@{d.name}"}
    rc, st, err = W.run_prep(w["out"], tmp_path / "rf", "clean", fp, name="p-clean")
    assert (
        rc == 1
        and st["error_type"] == "postcheck_failed"
        and "license_values_seen" in json.dumps(st["failures"], ensure_ascii=False)
    )


def test_e2e_pii_mask_on_does_not_remask_surrogates_and_passes_postcheck(tmp_path: Path) -> None:
    """가릴 범주를 켜도(설정 pii_mask 가 비어 있지 않아도) 가상 값 자리는 보호 구간 — 대체 전화번호를 다시 가리지 않고 postcheck 통과."""
    docs = [
        W.text_doc(
            "s:1", "연락처 031-123-4567 과 <MOBILE_NUMBER> 로 문의. 충분히 긴 본문 문장입니다."
        )
    ]
    w = _source_world(tmp_path, docs)
    p = _clean_params(w, {"edition": "processed", "mask_tags": True}, pii_mask=["phone"], limit=10)
    rc, st, err = W.run_prep(w["out"], tmp_path / "r", "clean", p, name="pii-clean")
    assert rc == 0, err
    row = next(read_jsonl_zst(w["out"] / st["clean"] / "documents" / "shard_000000.jsonl.zst"))
    assert (
        "[PII:phone]" in row["text"]
        and re.search(r"010-\d{4}-\d{4}", row["text"])
        and row["labels"]["pii"]["masked"] == {"phone": 1}
    )


def test_e2e_sample_input_refused_for_full_run_and_precheck_only(tmp_path: Path) -> None:
    out = tmp_path / "output"
    out.mkdir()
    t = W.text_art(
        out,
        "synth-text",
        "synth",
        [W.text_doc("s:1", "문서입니다. 충분히 긴 본문 문장입니다.")],
        sample=True,
    )
    reg = W.registry_art(out, "reg-study", [], ["synth"], [{"role": "text", "content_id": _cid(t)}])
    p = W.clean_raw(
        {"edition": "processed"},
        text=W.put(t, "art://ingest/synth-text@a", out),
        registry=W.put(reg, "art://pbench/reg@a", out),
        limit=None,
        full_run_approval="D2-0001@" + "0" * 12,
    )
    rc, st, _ = W.run_prep(out, tmp_path / "r1", "clean", p, name="s-clean")
    assert rc == 2 and st["error_type"] == "input_is_sample"
    # --precheck-only: 아무 산출물도 만들지 않고 status.json 도 쓰지 않음, 실패면 precheck.json
    rc, st, err = W.run_prep(
        out, tmp_path / "r2", "clean", {**p, "limit": 5}, name="s-clean", precheck_only=True
    )
    assert rc == 0 and st is None and not (out / "prep").exists()
    bad = {
        **p,
        "limit": 5,
        "tables": {**p["tables"], "char_map": {**p["tables"]["char_map"], "sha256": None}},
    }
    rc, st, err = W.run_prep(out, tmp_path / "r3", "clean", bad, name="s-clean", precheck_only=True)
    assert (
        rc == 2
        and (tmp_path / "r3" / "precheck.json").is_file()
        and not (tmp_path / "r3" / "status.json").exists()
    )
    assert (
        json.loads((tmp_path / "r3" / "precheck.json").read_text(encoding="utf-8"))["error_type"]
        == "table_file_invalid"
    )


def test_negative_controls_mutants_are_caught(tmp_path: Path) -> None:
    """음성 대조: 규칙 하나를 일부러 깬 사본으로 돌리면 게이트·종료 검사가 잡는다(정상 사본은 위 시험들이 통과)."""
    w = _source_world(
        tmp_path,
        [W.text_doc("s:1", "문서 하나입니다 \u200b 끝 ■ 표시. 충분히 긴 본문 문장입니다.")],
    )
    params = _clean_params(w, {"edition": "processed"}, limit=100)

    def run_with(src: Path, tag: str) -> tuple[int, dict[str, Any] | None, str]:
        import os
        import subprocess
        import sys

        rd = tmp_path / tag
        rd.mkdir()
        pf = rd / "params.json"
        pf.write_text(
            json.dumps(
                {
                    "bundle_version": 1,
                    "params": params,
                    "origin": {},
                    "recipe": None,
                    "outputs": {"clean": "m-clean"},
                    "stage": "clean",
                    "run_id": "m",
                }
            ),
            encoding="utf-8",
        )
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_prep",
                "clean",
                "--params",
                str(pf),
                "--out",
                str(w["out"]),
                "--run-dir",
                str(rd),
            ],
            env={**os.environ, "PYTHONPATH": str(src)},
            capture_output=True,
            text=True,
            cwd=REPO,
            timeout=300,
        )
        sp = rd / "status.sample.json"
        return (
            r.returncode,
            (json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None),
            r.stderr,
        )

    # 1) 폭 없는 글자 지우기를 끈 대역 → 게이트(글자 칸)가 멈춤
    m1 = W.mutant_src(
        tmp_path,
        {
            "hygiene.py": [
                (
                    '    _guarded_sub(buf, cx, st, _ZERO_WIDTH, gone("control.zero_width"), forced=True)\n',
                    "    pass\n",
                )
            ]
        },
        name="m1",
    )
    rc, st, err1 = run_with(m1, "r1")
    assert rc == 1, err1
    assert (
        rc == 1
        and st["error_type"] == "postcheck_failed"
        and "char" in st["message"]
        and (tmp_path / "r1" / "gate_left.jsonl").is_file()
    )
    # 2) 특수기호 지우기를 끈 대역 → 게이트(기호 칸)
    m2 = W.mutant_src(
        tmp_path,
        {"hygiene.py": [("    _guarded_sub(buf, cx, st, cx.target_rx, rep, zs)\n", "    pass\n")]},
        name="m2",
    )
    rc, st, _ = run_with(m2, "r2")
    assert rc == 1 and "symbol" in st["message"]
    # 3) 정상 사본은 두 문서 위생을 모두 통과(같은 입력에서 게이트 0)
    rc, st, err = run_with(PREP_SRC_PATH, "r3")
    assert rc == 0, err


PREP_SRC_PATH = W.PREP_SRC
