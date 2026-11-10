# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, E501, RUF001, N806, N802, B007, E731 — 시험: 필요한 자리의 늦은 import·긴 줄·전각 글자 시험 입력
"""PR-14~54 의 점검 함수 모음 — 각 함수는 임시 폴더를 받아 「문제 목록」(비면 통과)을 돌려준다.

같은 함수를 ① 정상 제품에서 돌려 비어야 하고(양성) ② 변이 사본(prep_v2_te_lib.run_check_in)에서 돌려 비지 않아야 한다(음성 대조).
계약 문안의 기대값은 여기서 손으로 적는다 — 제품의 같은 함수를 부르지 않는다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import prep_v2_te_lib as L
from prep_v2_te_lib import ORACLE, Env, check

RULE_MASK = {"edition": "processed", "mask_tags": True}
RULE_COURT = {"edition": "processed", "mask_tags": True, "mask_style": "court"}


def load_vectors() -> dict[str, Any]:
    return json.loads((L.FIX / "surrogate_vectors.json").read_text(encoding="utf-8"))


# ───────────────────────── PR-42·PR-54 고정 벡터 ─────────────────────────


@check("vectors")
def vectors(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    runs = {False: env.build(RULE_MASK), True: env.build(RULE_COURT)}
    for c in load_vectors()["cases"]:
        run = runs[c.get("style") == "court"]
        o = env.proc(run, c["text"], c["doc_id"])
        if o.rec["text"] != c["expected"]:
            probs.append(f"{c['name']}: {o.rec['text']!r} ≠ 기대 {c['expected']!r}")
        if "values" in c:
            spans = sorted(o.attrs.get("surrogate", []))
            got = [o.rec["text"][s:e] for s, e, _ in spans]
            if got != c["values"]:
                probs.append(f"{c['name']}: 속성 구간의 글 {got} ≠ {c['values']}")
    return probs


# ───────────────────────── 공용 ─────────────────────────


def read_tsv_rows(path: Path) -> list[dict[str, str]]:
    """대응표 tsv — 주석(#)·빈 줄을 건너뛰고 첫 줄을 머리로(독립 구현)."""
    lines = [
        ln
        for ln in path.read_text(encoding="utf-8").split("\n")
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"), strict=False)) for ln in lines[1:]]


def cps(cell: str) -> str:
    return "".join(chr(int(t[2:], 16)) for t in cell.split())


# ───────────────────────── PR-14 NFC + 대응표 ─────────────────────────


@check("pr14")
def pr14(tmp: Path) -> list[str]:
    import unicodedata

    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    keep = "제1조 ① 항 ㄱ. 호 ㉠ 목 ⑴ ⒜ x²"
    got = env.proc(run, keep).rec["text"]
    if got != keep:
        probs.append(f"구조 기호가 바뀜: {got!r}")
    got = env.proc(run, "ＡＢＣ１２３ ｢인용｣ 가・나∙다").rec["text"]
    if got != "ABC123 「인용」 가·나·다":
        probs.append(f"전각·낫표·가운뎃점 변이: {got!r}")
    got = env.proc(run, "한 그리고 é").rec["text"]
    if got != "한 그리고 é" or not unicodedata.is_normalized("NFC", got):
        probs.append(f"NFC: {got!r}")
    # 대응표대로: char_map.tsv 의 전각·낫표·가운뎃점 줄은 모두 그 to 로
    rows = read_tsv_rows(env.tdir / "char_map.tsv")
    n = 0
    for r in rows:
        if r["class"] not in ("fullwidth", "bracket", "middle_dot"):
            continue
        n += 1
        frm, to = cps(r["from"]), cps(r["to"])
        got = env.proc(run, f"가{frm}나").rec["text"]
        want = unicodedata.normalize("NFC", f"가{to}나")
        if got != want:
            probs.append(f"{r['from']}: {got!r} ≠ 대응표 {want!r}")
    if n < 90:
        probs.append(f"전각·낫표·가운뎃점 줄이 {n} 개뿐 — 대응표를 못 읽었나")
    return probs


# ───────────────────────── PR-15 특수기호 ─────────────────────────


@check("pr15")
def pr15(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    kept = "①㉠⑴⒜「」○△㎞℃°²₂½∑₩ ^x `y` Å ‰"
    got = env.proc(run, kept).rec["text"]
    if got != kept:
        probs.append(f"남김 범주/대상 밖 글자가 바뀜: {got!r}")
    o = env.proc(run, "가 ■ 나 ● 다 ▶ 라 ※ 마 ™ 바 \U0001f600 사")
    if o.rec["text"] != "가 나 다 라 마 바 사":
        probs.append(f"지울 기호가 남음: {o.rec['text']!r}")
    if o.st["symbols_removed.total"] != 6:
        probs.append(f"symbols_removed 셈 {o.st['symbols_removed.total']} ≠ 6")
    fenced = "앞\n```\n■ 코드 ※\n```\n뒤"
    got = env.proc(run, fenced).rec["text"]
    if got != fenced:
        probs.append(f"코드 울타리 안이 바뀜: {got!r}")
    mrun = env.build({"edition": "processed", "math": "latex"})
    got = env.proc(mrun, "식 $■ x ※$ 끝").rec["text"]
    if got != "식 $■ x ※$ 끝":
        probs.append(f"수식 구간 안이 바뀜: {got!r}")
    return probs


# ───────────────────────── PR-16 자모 ─────────────────────────


@check("pr16")
def pr16(tmp: Path) -> list[str]:
    import unicodedata

    env = Env(tmp)
    on = env.build({"edition": "processed", "restore_jamo": True})
    off = env.build({"edition": "processed"})
    probs: list[str] = []
    o = env.proc(on, "ᄋ경로당 ᄀ. 수집ᆞ분석")  # 줄머리 ᄋ·ᆞ(아래아)
    if o.rec["text"] != "ㅇ경로당 ㄱ. 수집ㆍ분석":
        probs.append(f"결합 자모 되돌림: {o.rec['text']!r}")
    if o.rec["labels"]["exclude_reason"] is not None:
        probs.append("되돌려진 문서에 제외 표시")
    # 옛 한글 블록(초성+중성이 이어진 것 — NFC 로 못 합침)은 그대로, 문서는 jamo_unrestored
    old = "ᄔᅡ"
    o = env.proc(on, f"앞 {old} 뒤")
    if old not in o.rec["text"]:
        probs.append("옛 한글 음절 블록이 바뀜")
    if o.rec["labels"]["exclude_reason"] != "jamo_unrestored":
        probs.append(f"남은 결합 자모 문서의 제외 사유 {o.rec['labels']['exclude_reason']!r}")
    # 선언 없는 원천은 손대지 않음
    src = "ᄋ경로당"
    o = env.proc(off, src)
    if o.rec["text"] != src or o.rec["labels"]["exclude_reason"] is not None:
        probs.append(f"선언 없는 원천을 건드림: {o.rec['text']!r}")
    # jamo_restore.tsv = unicodedata 로 다시 만든 쌍(NFKC 의 호환 자모 역표)
    want = {}
    for cp in range(0x3130, 0x3190):  # 호환 자모 → NFKC 가 결합 자모 한 글자로 돌려주는 것의 역
        d = unicodedata.normalize("NFKC", chr(cp))
        if len(d) == 1 and (
            0x1100 <= ord(d) <= 0x11FF or 0xA960 <= ord(d) <= 0xA97F or 0xD7B0 <= ord(d) <= 0xD7FF
        ):
            want[d] = chr(cp)
    got = {cps(r["from"]): cps(r["to"]) for r in read_tsv_rows(env.tdir / "jamo_restore.tsv")}
    if got != want:
        probs.append(
            f"jamo_restore.tsv {len(got)}쌍 ≠ unicodedata {len(want)}쌍 (차 {sorted(set(got.items()) ^ set(want.items()))[:3]})"
        )
    if len(want) != 94:
        probs.append(f"이 파이썬의 역표가 94쌍이 아님: {len(want)}")
    return probs


# ───────────────────────── PR-17 태그 ─────────────────────────


@check("pr17")
def pr17(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build(
        {"edition": "processed", "mask_tags": True, "form_field_tags": ["date", "address"]}
    )
    plain = env.build({"edition": "processed"})
    probs: list[str] = []
    txt = "<Abstract> <Table 1> <K팝스타 3> <개정 2020.1.1> 끝"
    got = env.proc(run, txt).rec["text"]
    if got != txt:
        probs.append(f"태그가 아닌 꺾쇠 낱말이 바뀜: {got!r}")
    o = env.proc(run, "홍 <NAME> 님")
    if "<NAME>" in o.rec["text"] or not o.attrs.get("surrogate"):
        probs.append(f"<NAME> 이 태그로 지워졌거나 가상 값이 안 들어감: {o.rec['text']!r}")
    got = env.proc(run, "일자 <date> 장소 <address>").rec["text"]
    if got != "일자 <date> 장소 <address>":
        probs.append(f"양식 칸이 바뀜: {got!r}")
    got = env.proc(plain, "앞<address>뒤").rec["text"]
    if got != "앞\n뒤":
        probs.append(f"선언 없는 원천의 <address> 는 요소라 지워져야 함: {got!r}")
    got = env.proc(plain, '가<p>나</p>다<div class="x">라</div><li>마').rec["text"]
    if got != "가\n나\n다\n라\n- 마":
        probs.append(f"요소 처리(<p>·<div>→줄바꿈, <li>→'- '): {got!r}")
    # 판정 ⊆ ingest 셈 정규식(읽기만): 정제가 태그로 본 것은 ingest 의 넓은 html_tag 정규식에도 걸린다
    import re

    ingest_rx = re.compile(r"</?[A-Za-z][A-Za-z0-9:-]*(?:\s[^<>]*)?/?>")
    from pmodel_prep import hygiene as H

    for s in (
        "<p>",
        "</p>",
        '<div class="x">',
        "<br/>",
        "<li>",
        '<table border="1">',
        '<span style="a">',
    ):
        for a, b, g in H.find_tags(f"앞 {s} 뒤", run.cx):
            if not ingest_rx.fullmatch(g):
                probs.append(f"정제 태그 판정이 ingest 정규식 밖: {g!r}")
    return probs


# ───────────────────────── PR-18 엔터티 ─────────────────────────


@check("pr18")
def pr18(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    got = env.proc(run, "앞 &amp;lt;b&amp;gt;굵게&amp;lt;/b&amp;gt; 뒤").rec["text"]
    if got != "앞 굵게 뒤":
        probs.append(f"이중 이스케이프를 두 번 풀고 태그로 다시 판정해야 함: {got!r}")
    got = env.proc(run, "주석 &lt;!-- 끝").rec["text"]
    if got != "주석 <\\!-- 끝":
        probs.append(f"&lt;!-- → <\\!--: {got!r}")
    fenced = "앞\n```\n&lt;b&gt; &amp;\n```\n뒤"
    got = env.proc(run, fenced).rec["text"]
    if got != fenced:
        probs.append(f"코드 울타리 안 엔터티가 풀림: {got!r}")
    got = env.proc(run, "A &amp; B &#65;&#x42;").rec["text"]
    if got != "A & B AB":
        probs.append(f"이름·숫자 엔터티: {got!r}")
    return probs


# ───────────────────────── PR-19 제어·안 보이는 글자 ─────────────────────────


@check("pr19")
def pr19(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    got = env.proc(run, "그림\x001\x00대상").rec["text"]
    if got != "그림 1 대상":
        probs.append(f"NUL → 공백: {got!r}")
    got = env.proc(run, "가­나​다﻿라⁠마").rec["text"]
    if got != "가나다라마":
        probs.append(f"소프트 하이픈·폭 없는 글자: {got!r}")
    o = env.proc(run, "가�나�다")
    if o.rec["text"] != "가나다" or o.st["control.fffd"] != 2:
        probs.append(f"U+FFFD 지움·셈: {o.rec['text']!r} {o.st['control.fffd']}")
    got = env.proc(run, "가\x01나\x7f다\x85라").rec["text"]
    if got != "가나다라":
        probs.append(f"C0·C1 지움: {got!r}")
    return probs


# ───────────────────────── PR-20 PUA ─────────────────────────


@check("pr20")
def pr20(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    run = env.build({"edition": "processed", "pua_family": ["kci_quote", "latin_ligature"]})
    got = env.proc(run, "\U000f0854항공안전법\U000f0855에서").rec["text"]
    if got != "「항공안전법」에서":
        probs.append(f"kci_quote: {got!r}")
    got = env.proc(run, "signicant").rec["text"]
    if got != "significant":
        probs.append(f"latin_ligature U+E103 → fi: {got!r}")
    o = env.proc(run, "가나")
    if o.rec["text"] != "가나" or o.st["pua_removed.unmapped"] != 1:
        probs.append(
            f"표에 없는 PUA 코드는 지우고 셈: {o.rec['text']!r} {o.st['pua_removed.unmapped']}"
        )
    # confirmed = false 줄이 to 를 가지면 table_file_invalid
    env2 = Env(tmp / "bad")
    path = env2.tdir / "pua_kci_quote.tsv"
    path.write_text(
        path.read_text(encoding="utf-8")
        + "U+F0900\tU+0058\tunknown\tfalse\t시험 — 확인 안 된 줄이 to 를 가짐\n",
        encoding="utf-8",
    )
    f = env2.table_findings({"edition": "processed", "pua_family": ["kci_quote"]})
    if not any(x.error == "table_file_invalid" and "kci_quote" in x.message for x in f):
        probs.append(f"confirmed=false + to 를 거부하지 않음: {[x.error for x in f]}")
    return probs


# ───────────────────────── PR-21 공백 ─────────────────────────


@check("pr21")
def pr21(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    got = env.proc(run, "가  나   다").rec["text"]
    if got != "가 나 다":
        probs.append(f"줄 안 공백: {got!r}")
    lst = "- 항목\n  - 하위 항목\n    - 더 하위"
    got = env.proc(run, lst).rec["text"]
    if got != lst:
        probs.append(f"목록 들여쓰기가 줄어듦: {got!r}")
    fenced = "앞\n```\nx   =  1\n```\n뒤"
    got = env.proc(run, fenced).rec["text"]
    if got != fenced:
        probs.append(f"코드 울타리 안 공백이 줄어듦: {got!r}")
    got = env.proc(run, "가 나　다").rec["text"]
    if got != "가 나 다":
        probs.append(f"NBSP·U+3000: {got!r}")
    got = env.proc(run, "가\n\n\n\n나").rec["text"]
    if got != "가\n\n나":
        probs.append(f"빈 줄 셋 이상 → 하나: {got!r}")
    got = env.proc(run, "가 \n나").rec["text"]
    if got != "가\n나":
        probs.append(f"줄끝 공백: {got!r}")
    return probs


# ───────────────────────── PR-22 「다.」 뒤 공백 ─────────────────────────


@check("pr22")
def pr22(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    got = env.proc(run, "규정하고 있다.이 규정은 적용된다.").rec["text"]
    if got != "규정하고 있다. 이 규정은 적용된다.":
        probs.append(f"{got!r}")
    for keep in ("다. 법무부 소속", "가.나.다.라.마", "가.나.다."):
        got = env.proc(run, keep).rec["text"]
        if got != keep:
            probs.append(f"목록/줄머리 「다.」 를 건드림: {keep!r} → {got!r}")
    return probs


# ───────────────────────── PR-24 쪽 정보 ─────────────────────────


def md_pages() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pages = [
        {
            "text": "# 제1장 총칙\n\n머리말 반복 줄\n\n수사는 법에 따라 진행한다 다음 문장은 다음 쪽으로\n\n4",
            "label": "1",
        },
        {
            "text": "이어지는 낱말입니다.\n\n머리말 반복 줄\n\n문제 번호\n\n3\n\n다음 문항",
            "blocks": [
                ("text", True),
                ("text", False),
                ("text", False),
                ("text", False),
                ("text", False),
            ],
        },
        {"text": "- 7 -\n\n세 번째 쪽 문단입니다 충분한 길이로 적습니다."},
        {"text": "네 번째 쪽 문단입니다 충분한 길이로 적습니다.\n\n5 / 20"},
        {"text": "   "},
        {"text": "목차\n\n제1장 총칙 1\n\n제2장 수사 20", "blocks": [("toc", False)] * 3},
        {
            "text": "A\n\nB\n\nC\n\n" + "긴 본문 문단 " * 30,
            "blocks": [
                ("reference", False),
                ("reference", False),
                ("reference", False),
                ("text", False),
            ],
        },
        {"text": "짧음", "blocks": [("toc", False)]},  # blank > toc
        {
            "text": "차례 조항 하나\n\n참고 하나\n\n참고 둘",
            "blocks": [("toc", False), ("reference", False), ("reference", False)],
        },  # toc > references
    ]
    parts = [
        {"page": 1, "role": "header", "text": "머리말 반복 줄"},
        {"page": 1, "role": "footnote", "text": "각주 글"},
        {"page": 3, "role": "unplaced", "text": "방치된 블록"},
    ]
    return pages, parts


@check("pr24")
def pr24(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build(kind="md")
    pages, parts = md_pages()
    o = env.proc_md(run, W_md("x/a.pdf", pages, parts))
    t = o.rec["text"]
    probs: list[str] = []
    if "<!--" in t or "page:" in t:
        probs.append("쪽 표식이 남음")
    if "머리말 반복 줄" in t:
        probs.append("머리말(page_parts header)과 같은 줄이 남음 — 다른 쪽의 줄도 같음")
    if "각주 글" in t or "방치된 블록" in t:
        probs.append("각주/unplaced 글이 본문에 들어옴")
    lines = t.split("\n")
    for bad in ("4", "- 7 -", "5 / 20"):
        if bad in lines:
            probs.append(f"쪽 경계의 쪽 번호 줄 {bad!r} 이 남음")
    if "3" not in lines:
        probs.append("쪽 안쪽의 숫자 줄 「3」 이 지워짐(감사 CL17)")
    if "다음 쪽으로 이어지는 낱말입니다." not in t:
        probs.append("continues_prev 블록이 앞 블록과 공백 1칸으로 이어지지 않음")
    if o.st["joins.hangul_hangul"] != 1:
        probs.append(f"한글끼리 이음 셈 {o.st['joins.hangul_hangul']} ≠ 1")
    if o.st["parts_unused.footnote"] != 3 or o.st["parts_unused.unplaced"] != 5:
        probs.append(
            f"page_parts_unused_chars: footnote {o.st['parts_unused.footnote']} unplaced {o.st['parts_unused.unplaced']}"
        )
    roles = [s["page_role"] for s in o.rec["page_spans"]]
    want = ["body", "body", "body", "body", "blank", "toc", "references", "blank", "toc"]
    if roles != want:
        probs.append(f"쪽 역할 {roles} ≠ {want}")
    sp = o.rec["page_spans"]
    if (
        sp[0]["start"] != 0
        or any(a["end"] != b["start"] for a, b in zip(sp, sp[1:], strict=False))
        or sp[-1]["end"] != len(t)
    ):
        probs.append("page_spans 가 본문을 빈틈없이 덮지 않음")
    # cover: book 원천의 첫 쪽(label 없음·본문 400자 미만)에서만
    cover_doc = W_md(
        "x/book.pdf",
        [
            {"text": "표지 제목 저자 출판사 발행 연도"},
            {"text": "본문 첫 쪽 문단입니다 충분히 길게 적습니다."},
        ],
    )
    brun = env.build({"edition": "processed", "book": {"id_from": "file"}}, kind="md")
    r1 = [s["page_role"] for s in env.proc_md(brun, cover_doc).rec["page_spans"]]
    r2 = [s["page_role"] for s in env.proc_md(run, cover_doc).rec["page_spans"]]
    if r1 != ["cover", "body"] or r2 != ["body", "body"]:
        probs.append(f"cover 는 book 원천에서만: book {r1} · 아님 {r2}")
    return probs


def W_md(
    path: str, pages: list[dict[str, Any]], parts: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    import prep_v2_world as W

    return W.md_doc(path, pages, parts=parts)


# ───────────────────────── PR-25 HTML 표 ─────────────────────────


def _tbl(*rows: str) -> str:
    return "<table>" + "".join(f"<tr>{r}</tr>" for r in rows) + "</table>"


@check("pr25")
def pr25(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []

    def conv(html: str) -> Any:
        return env.proc(run, f"앞 문단\n\n{html}\n\n뒤 문단")

    # 병합 칸 → 값 되풀이
    o = conv(
        _tbl("<th>구분</th><th>내용</th>", '<td rowspan="2">가</td><td>하나</td>', "<td>둘</td>")
        + ""
    )
    want = "앞 문단\n\n| 구분 | 내용 |\n| --- | --- |\n| 가 | 하나 |\n| 가 | 둘 |\n\n뒤 문단"
    if o.rec["text"] != want:
        probs.append(f"rowspan 값 되풀이: {o.rec['text']!r}")
    o = conv(_tbl("<th>가</th><th>나</th>", '<td colspan="2">합계</td>'))
    if "| 합계 | 합계 |" not in o.rec["text"]:
        probs.append(f"colspan 값 되풀이: {o.rec['text']!r}")
    # 한 칸 표 → 문단
    o = conv(_tbl("<td>이 글만 있다</td>"))
    if (
        o.rec["text"] != "앞 문단\n\n이 글만 있다\n\n뒤 문단"
        or o.st["tables_outcome.single_cell_unwrapped"] != 1
    ):
        probs.append(f"한 칸 표: {o.rec['text']!r}")
    # 두 겹 중첩 → 바깥 칸 글(칸 사이 공백 1칸)
    inner = _tbl("<td>안1</td><td>안2</td>")
    o = conv(_tbl("<th>머리</th><th>값</th>", f"<td>왼쪽</td><td>앞 {inner} 뒤</td>"))
    if (
        "| 왼쪽 | 앞 안1 안2 뒤 |" not in o.rec["text"]
        or o.st["tables_outcome.nested_flattened"] != 1
        or o.attrs.get("table_excluded")
    ):
        probs.append(f"두 겹 중첩: {o.rec['text']!r}")
    # 세 겹 → table_excluded
    deep = _tbl(
        f"<td>{_tbl(f'<td>{_tbl("<td>맨 안</td><td>속</td>")}</td><td>옆</td>')}</td><td>밖</td>"
    )
    o = conv(deep)
    if not o.attrs.get("table_excluded") or o.st["tables_outcome.nested_excluded"] != 1:
        probs.append(f"세 겹 중첩이 table_excluded 가 아님: {o.attrs} {dict(o.st)}")
    # 서식표 — 칸 8개+ 이고 빈 칸이 과반 → form_table (표 구간만)
    o = conv(
        _tbl(
            "<th>항목</th><th>내용</th><th>비고</th>",
            *[f"<td>{x}</td><td></td><td></td>" for x in "가나다라"],
        )
    )
    spans = o.attrs.get("form_table", [])
    t = o.rec["text"]
    if (
        len(spans) != 1
        or not t[spans[0][0] : spans[0][1]].startswith("| 항목 |")
        or "뒤 문단" in t[spans[0][0] : spans[0][1]]
    ):
        probs.append(f"서식표 구간: {spans} {t!r}")
    if o.st["tables_outcome.form_table"] != 1:
        probs.append("form_table 셈")
    # 칸의 | → \| (엔터티 금지), 여러 줄 칸(<br>) → 구분 기호
    o = conv(_tbl("<th>식</th><th>메모</th>", "<td>a|b</td><td>첫줄<br>둘째줄</td>"))
    if "| a\\|b | 첫줄 / 둘째줄 |" not in o.rec["text"] or "&#124;" in o.rec["text"]:
        probs.append(f"칸 안 | 와 줄바꿈: {o.rec['text']!r}")
    # 출력의 HTML 표 태그 0, 게이트 마크업 0
    for html in (_tbl("<td>x</td><td>y</td>"), deep):
        o = conv(html)
        if any(
            tag in o.rec["text"] for tag in ("<table", "<tr", "<td", "<th", "</t")
        ) or o.gate.chars.get("markup"):
            probs.append(f"HTML 표 태그가 남음: {o.rec['text']!r}")
    return probs


# ───────────────────────── PR-26 괘선 표 ─────────────────────────


def _box_fixtures() -> tuple[str, str, str, str]:
    import prep_fixture as F

    mu = F.load_upstream_module()
    fine = mu.box_table(
        [[["위반행위"], ["과태료"]], [["신고 지연"], ["10만원"]], [["기록 누락"], ["20만원"]]],
        [6, 6],
    )
    return fine, mu.FINE_TABLE, mu.MERGED_TABLE, mu.SINGLE_LINE_TABLE


@check("pr26")
def pr26(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build()
    probs: list[str] = []
    fine, multi, merged, single = _box_fixtures()

    def conv(tbl: str, r=run) -> Any:
        return env.proc(r, f"앞 문단\n\n{tbl}\n\n뒤 문단")

    o = conv(fine)
    want = "앞 문단\n\n| 위반행위 | 과태료 |\n| --- | --- |\n| 신고 지연 | 10만원 |\n| 기록 누락 | 20만원 |\n\n뒤 문단"
    if o.rec["text"] != want or o.st["tables_outcome.box_gfm"] != 1:
        probs.append(f"표시 폭으로 맞는 표 → GFM: {o.rec['text']!r}")
    o = conv(multi)
    want = "앞 문단\n\n| 위반행위 | 과태료 |\n| --- | --- |\n| 신고 지연 | 10만원 |\n| 기록 누락 / (반복) | |\n\n뒤 문단"
    if (
        "| 기록 누락 / (반복) |" not in o.rec["text"]
        or "```" in o.rec["text"]
        or o.st["tables_outcome.box_gfm"] != 1
    ):
        probs.append(f"여러 줄 칸 → 구분 기호 GFM: {o.rec['text']!r}")
    o = conv(merged)
    want = "앞 문단\n\n구분 대상 기간\n정기 점검(전 시설) 매년\n수시 순찰차 매월\n\n뒤 문단"
    if o.rec["text"] != want or o.st["tables_outcome.box_flattened"] != 1:
        probs.append(
            f"조건에 안 맞는 표 → 괘선만 지우고 칸 글 줄로, 울타리 벗김: {o.rec['text']!r}"
        )
    kept = env.build(box_tables="keep")
    o = conv(single, kept)
    if f"앞 문단\n\n{single}\n\n뒤 문단" != o.rec["text"] or o.st["tables_outcome.box_kept"] != 1:
        probs.append("box_tables = keep 이면 그대로 둠")
    return probs


# ───────────────────────── PR-27 표 숫자 ─────────────────────────


@check("pr27")
def pr27(tmp: Path) -> list[str]:
    import prep_v2_world as W

    env = Env(tmp)
    tmin = W.cfg("table_rules")["digit_recall_min"]
    low, ok = round(tmin - 0.25, 3), round(tmin + 0.05, 3)
    html = "<table><tr><th>구분</th><th>수치</th></tr><tr><td>가</td><td>12,345</td></tr></table>"
    pages = [
        {"text": "첫 쪽은 표 없이 산문만 있는 쪽입니다."},
        {"text": f"표 앞 설명 문단입니다.\n\n{html}\n\n표 뒤 설명 문단입니다."},
        {"text": html},
        {"text": html},
        {"text": "다섯째 쪽은 산문이고 재현율이 좋은 쪽입니다."},
        {"text": html},
    ]
    tables = [
        {
            "n": i,
            "page": p,
            "start_char": 0,
            "end_char": 1,
            "rows": 2,
            "cols": 2,
            "cells": 4,
            "merged_cells": 0,
            "nested": 0,
        }
        for i, p in enumerate((2, 3, 4, 6), 1)
    ]
    rec = W.md_doc("x/t.pdf", pages, tables=tables)
    digits = {
        rec["id"]: [
            {"page": 1, "recall": low},
            {"page": 2, "recall": low},
            {"page": 3, "recall": ok},
            {"page": 4, "recall": None},
            {"page": 5, "recall": ok},
            {"page": 6, "recall": tmin},
        ]
    }
    run = env.build({"edition": "processed", "table_digit_check": True}, kind="md", digits=digits)
    o = env.proc_md(run, rec)
    t = o.rec["text"]
    sp = o.rec["page_spans"]
    probs: list[str] = []
    tl = o.attrs.get("table_digit_low", [])
    if len(tl) != 1:
        probs.append(
            f"table_digit_low 구간 {len(tl)} 개 ≠ 1(쪽 2 의 표만 — 쪽 3·6 은 기준 이상, 쪽 4 는 null)"
        )
    else:
        s, e, _w = tl[0]
        if (
            not t[s:e].startswith("| 구분 | 수치 |")
            or "설명" in t[s:e]
            or not (sp[1]["start"] <= s and e <= sp[1]["end"])
        ):
            probs.append(f"표 구간이 표만이 아님/쪽 2 밖: {t[s:e]!r}")
    pl = o.attrs.get("page_digit_low", [])
    if len(pl) != 1 or [pl[0][0], pl[0][1]] != [sp[0]["start"], sp[0]["end"]]:
        probs.append(f"표 없는 쪽 1 의 page_digit_low = 쪽 구간: {pl} vs {sp[0]}")
    if o.st["table_digit_pages.unknown"] != 1 or o.st["table_digit_pages.judged"] != 5:
        probs.append(
            f"null 은 셈만: unknown {o.st['table_digit_pages.unknown']} judged {o.st['table_digit_pages.judged']}"
        )
    if (
        o.st["table_digit_pages.table_digit_low"] != 1
        or o.st["table_digit_pages.page_digit_low"] != 1
    ):
        probs.append("table_digit_pages 셈")
    return probs


# ───────────────────────── PR-28 원천 규칙(줄 규칙·겹침 목록) ─────────────────────────


@check("pr28_lines")
def pr28_lines(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    stem = "2010나417"
    long_line = (
        f"이 줄은 사건 {stem} 을 언급하는 본문 문장이며 일부러 백스무 글자를 넘기도록 아주 길게 적어 둔 것이어서 머리 줄로 오인되면 안 됩니다 "
        + "가" * 40
    )
    assert len(long_line) > 120
    text = f"{stem} 판결\n\n본문 하나.\n\n{stem} 판결\n\n본문 둘.\n\n{long_line}\n\n{long_line}\n\n{stem} 판결\n\n본문 셋."
    hrun = env.build({"edition": "processed", "header_lines": {"field": "src.file_stem"}})
    o = env.proc(hrun, text, src={"file_stem": stem})
    want = f"{stem} 판결\n\n본문 하나.\n\n본문 둘.\n\n{long_line}\n\n{long_line}\n\n본문 셋."
    if o.rec["text"] != want:
        probs.append(f"header_lines: {o.rec['text']!r}")
    if o.st["removed_lines.header_lines"] != 2:
        probs.append(f"header_lines 지운 줄 셈 {o.st['removed_lines.header_lines']} ≠ 2")
    # 선언 없는 원천: 「Question 3.」·숫자 줄은 그대로 / 선언한 원천: 숫자만 있는 줄·- N - 줄만 지움
    body = "Question 3.\n\n12\n\n- 5 -\n\n7 / 20\n\n본문 문장입니다."
    plain = env.build({"edition": "processed"})
    got = env.proc(plain, body).rec["text"]
    if got != body:
        probs.append(f"page_number_lines 를 선언하지 않은 원천의 글이 바뀜: {got!r}")
    prun = env.build({"edition": "processed", "page_number_lines": True})
    o = env.proc(prun, body)
    if (
        o.rec["text"] != "Question 3.\n\n본문 문장입니다."
        or o.st["removed_lines.page_number_lines"] != 3
    ):
        probs.append(
            f"page_number_lines: {o.rec['text']!r} {o.st['removed_lines.page_number_lines']}"
        )
    return probs


@check("pr28_overlap")
def pr28_overlap(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    pol = env.write_overlap_list([("A.pdf", "2-3,5-5"), ("B.pdf", "1-1")])
    rule = {"edition": "processed", "page_overlap_list": pol}
    ov, f = env.load_overlap(rule)
    if f or ov != {"A.pdf": [(2, 3), (5, 5)], "B.pdf": [(1, 1)]}:
        probs.append(f"겹침 목록 읽기: {ov} {[x.message for x in f]}")
    run = env.build(rule, kind="md", overlap=ov)
    pages = [{"text": f"{i}쪽 본문 문단입니다 충분한 길이로 적어 둡니다."} for i in range(1, 7)]
    oa = env.proc_md(run, W_md("x/A.pdf", pages))
    ob = env.proc_md(run, W_md("x/B.pdf", pages))
    oc = env.proc_md(run, W_md("x/C.pdf", pages))
    got = [
        [
            s["page"]
            for s in o.rec["page_spans"]
            if any(s["start"] == a and s["end"] == b for a, b, _ in o.attrs.get("overlap_page", []))
        ]
        for o in (oa, ob, oc)
    ]
    if got != [[2, 3, 5], [1], []]:
        probs.append(f"overlap_page 가 걸린 쪽 {got} ≠ [[2, 3, 5], [1], []]")
    if (oa.st["overlap_pages"], ob.st["overlap_pages"], oc.st["overlap_pages"]) != (3, 1, 0):
        probs.append("prep.overlap_pages 셈이 목록 합과 다름")
    # 이름이 유일하지 않으면 table_file_invalid
    pol2 = env.write_overlap_list([("A.pdf", "1-2"), ("A.pdf", "3-4")], rel="tests/overlap2.tsv")
    _ov, f2 = env.load_overlap({"edition": "processed", "page_overlap_list": pol2})
    if not any(x.error == "table_file_invalid" for x in f2):
        probs.append("중복된 name 을 거부하지 않음")
    # 해시가 다르면 table_file_invalid
    bad = {**pol, "sha256": "sha256:" + "0" * 64}
    _ov, f3 = env.load_overlap({"edition": "processed", "page_overlap_list": bad})
    if not any(x.error == "table_file_invalid" for x in f3):
        probs.append("겹침 목록 해시 불일치를 거부하지 않음")
    return probs


# ───────────────────────── PR-34 수식 · PR-35 생각 구간 · PR-36 광고성 ─────────────────────────


@check("pr34")
def pr34(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    mrun = env.build({"edition": "processed", "math": "latex"})
    o = env.proc(mrun, "식 \\(x  ■ y\\) 과  \\[ a  +  b \\] 끝")
    want = "식 $x  ■ y$ 과 $$ a  +  b $$ 끝"
    if o.rec["text"] != want:
        probs.append(f"구분자 바꿈·구간 안 바이트 불변: {o.rec['text']!r} ≠ {want!r}")
    got = env.proc(mrun, "이미 $a  ■ b$ 와 $$c  d$$ 는 그대로").rec["text"]
    if got != "이미 $a  ■ b$ 와 $$c  d$$ 는 그대로":
        probs.append(f"이미 $ 인 수식이 바뀜: {got!r}")
    got = env.proc(mrun, "\x08egin{align}x\x0crac{1}{2}\x09ext{가}\x08ird").rec["text"]
    if got != "\\begin{align}x\\frac{1}{2}\\text{가}ird":
        probs.append(f"망가진 LaTeX 명령 복원: {got!r}")
    # math 가 없는 원천: 맨 $ 를 수식으로 보지 않음
    plain = env.build({"edition": "processed"})
    got = env.proc(plain, "가격은 $5  and  ■ $10 입니다").rec["text"]
    if got != "가격은 $5 and $10 입니다":
        probs.append(f"math 없는 원천의 $5 and $10: {got!r}")
    got = env.proc(plain, "\x08egin 끝").rec["text"]
    if got != "egin 끝":
        probs.append(f"math 없는 원천의 C0 복원: {got!r}")
    return probs


@check("pr35")
def pr35(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    run = env.build({"edition": "processed", "think_markers": ["<think>", "</think>"]})
    o = env.proc(run, "앞 <think>생각 하는 중</think> 뒤")
    sp = o.attrs.get("think", [])
    t = o.rec["text"]
    if t != "앞 생각 하는 중 뒤" or len(sp) != 1 or t[sp[0][0] : sp[0][1]] != "생각 하는 중":
        probs.append(f"표지 지움·think 구간 = 표지 사이: {t!r} {sp}")
    if o.st["think_spans.marked"] != 1 or o.st["think_spans.unclosed"] != 0:
        probs.append("think_spans 셈")
    o = env.proc(run, "앞 <think>닫힘이 없는 생각")
    sp = o.attrs.get("think", [])
    t = o.rec["text"]
    if (
        t != "앞 닫힘이 없는 생각"
        or len(sp) != 1
        or t[sp[0][0] : sp[0][1]] != "닫힘이 없는 생각"
        or o.st["think_spans.unclosed"] != 1
    ):
        probs.append(
            f"닫힘 없음은 문서 끝까지·unclosed 셈: {t!r} {sp} {o.st['think_spans.unclosed']}"
        )
    plain = env.build({"edition": "processed"})
    if env.proc(plain, "앞 <think>x</think> 뒤").attrs.get("think"):
        probs.append("선언 없는 원천에 think 구간이 생김")
    return probs


@check("pr36")
def pr36(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    keywords = ["무료상담", "최저가", "할인쿠폰", "당일배송"]
    for mark, strong in (
        (W.cfg("ad_marking")["keyword_hits_mark"], W.cfg("ad_marking")["keyword_hits_strong"]),
        (2, 3),
    ):
        env = Env(tmp / f"m{mark}")
        env.edit_table("ad_keywords.txt", "# 시험용\n" + "\n".join(keywords) + "\n")
        am = {**W.cfg("ad_marking"), "keyword_hits_mark": mark, "keyword_hits_strong": strong}
        run = env.build({"edition": "web", "ad": True}, ad_marking=am)
        none = env.build({"edition": "web"}, ad_marking=am)

        def doc(n: int) -> str:
            return "정상 본문 문장입니다. " + " ".join(keywords[i % 4] for i in range(n)) + " 끝."

        for hits, want in ((mark - 1, set()), (mark, {"ad"}), (strong, {"ad", "ad_strong"})):
            got = {k for k in ("ad", "ad_strong") if env.proc(run, doc(hits)).attrs.get(k)}
            if got != want:
                probs.append(f"문턱 {mark}/{strong}: 적중 {hits} → {got} ≠ {want}")
            if any(env.proc(none, doc(hits)).attrs.get(k) for k in ("ad", "ad_strong")):
                probs.append("ad 선언이 없는 원천에 표시가 붙음")
        o = env.proc(run, doc(strong))
        if o.st["ad_marked.ad"] != 1 or o.st["ad_marked.ad_strong"] != 1:
            probs.append("ad_marked 셈")
        full = env.proc(run, doc(mark)).attrs.get("ad")
        if not full or full != [[0, len(env.proc(run, doc(mark)).rec["text"]), 1.0]]:
            probs.append(f"문서 단위 표시는 문서 전체 구간 [0, 길이, 1.0]: {full}")
    return probs


# ───────────────────────── PR-42~48·54 가상 값 대체 ─────────────────────────

import re  # noqa: E402


def pattern_regex(pat: str, area_codes: list[str] | None = None) -> re.Pattern[str]:
    """설정의 꼴 문자열 → 정규식(계약 §17.3.4 의 자리 표시 뜻대로 — 독립 구현)."""
    out = ""
    i = 0
    while i < len(pat):
        if pat[i] != "{":
            out += re.escape(pat[i])
            i += 1
            continue
        j = pat.index("}", i)
        name = pat[i + 1 : j]
        i = j + 1
        if name[0] == "d" and name[1:].isdigit():
            out += rf"\d{{{name[1:]}}}"
        elif name[0] == "n" and name[1:].isdigit():
            n = int(name[1:])
            out += "[2-9]" + (rf"\d{{{n - 1}}}" if n > 1 else "")
        elif name[0] == "a" and name[1:].isdigit():
            out += rf"[a-z]{{{name[1:]}}}"
        elif name == "area":
            out += "(?:" + "|".join(re.escape(a) for a in (area_codes or [])) + ")"
        elif name == "birth":
            out += r"\d{6}"
        elif name == "sex":
            out += "[1-4]"
        elif name == "c":
            out += r"\d"
        else:
            raise AssertionError(name)
    return re.compile(out)


def _ms(env: Env) -> dict[str, Any]:
    return env.hygiene()["mask_surrogate"]


def _valid_date(yymmdd: str, sex: str, lo: str, hi: str) -> bool:
    import datetime as dt

    yy = int(yymmdd[:2])
    year = (1900 if sex in "12" else 2000) + yy
    try:
        d = dt.date(year, int(yymmdd[2:4]), int(yymmdd[4:6]))
    except ValueError:
        return False
    return dt.date.fromisoformat(lo) <= d <= dt.date.fromisoformat(hi)


@check("pr42_pr43")
def pr42_pr43(tmp: Path) -> list[str]:
    """같은 값 규칙·우선순위·결정성(단위): 고정 벡터는 'vectors' 점검이, 여기는 규칙 관계."""
    env = Env(tmp)
    probs: list[str] = []
    run = env.build(RULE_MASK)
    S = "synth"
    # 문서 id 를 오라클로 골라 이름 열쇠가 서로 다른 값을 내는 문서를 씀(같은 값 규칙이 「다름」을 보일 수 있게)
    doc = next(
        d
        for d in (f"p{i}" for i in range(200))
        if len(
            {
                ORACLE.name_value(S, d, k)
                for k in (
                    "NAME@고객님",
                    "NAME@상담사",
                    "NAME#5",
                    "NAME#4",
                    "NAME#1",
                    "NAME#2",
                    "NAME#3",
                    "NAME",
                )
            }
        )
        == 8
    )
    nm = lambda k: ORACLE.name_value(S, doc, k)  # noqa: E731
    txt = "<NAME> 고객님 <NAME> 고객님, 상담사 <NAME>, 그리고 <NAME> 와 <NAME>"
    # 순번: 이름 표지 전체에서 입력 위치 순으로 1 부터(호칭 있는 것 포함) — 3 번째(상담사), 4 번째, 5 번째
    want = f"{nm('NAME@고객님')} 고객님 {nm('NAME@고객님')} 고객님, 상담사 {nm('NAME@상담사')}, 그리고 {nm('NAME#4')} 와 {nm('NAME#5')}"
    o = env.proc(run, txt, doc)
    if o.rec["text"] != want:
        probs.append(f"title_key: {o.rec['text']!r} ≠ {want!r}")
    if env.proc(run, txt, doc).rec["text"] != o.rec["text"]:
        probs.append("같은 문서를 다시 돌린 결과가 다름")
    # 호칭 없는 둘은 서로 다름
    o2 = env.proc(run, "<NAME> 그리고 <NAME>", doc)
    a, b = o2.rec["text"].split(" 그리고 ")
    if a == b or a != nm("NAME#1") or b != nm("NAME#2"):
        probs.append(f"호칭 없는 둘: {o2.rec['text']!r}")
    # kind_per_doc: 한 문서의 이름이 한 값 · per_occurrence: 셋이 서로 다름
    kd = env.build(RULE_MASK, ms={"same_value": "kind_per_doc"})
    got = env.proc(kd, "<NAME> 가 <NAME> 나 <NAME>", doc).rec["text"]
    if got != f"{nm('NAME')} 가 {nm('NAME')} 나 {nm('NAME')}":
        probs.append(f"kind_per_doc: {got!r}")
    po = env.build(RULE_MASK, ms={"same_value": "per_occurrence"})
    got = env.proc(po, "<NAME> 고객님 가 <NAME> 고객님 나 <NAME>", doc).rec["text"]
    if got != f"{nm('NAME#1')} 고객님 가 {nm('NAME#2')} 고객님 나 {nm('NAME#3')}":
        probs.append(f"per_occurrence: {got!r}")
    # 날짜: 어느 same_value 에서든 기준일에서 등장 순서대로 앞 날짜보다 이르지 않음(같은 값 열쇠를 쓰지 않음) — 「<DATE> 위원회」처럼 호칭 낱말이 붙어도 같음
    ds = ORACLE.doc_dates(S, doc, 3)
    if not (ds[0] <= ds[1] <= ds[2]):
        probs.append("오라클 날짜가 거꾸로(시험 오류)")
    want_d = " / ".join(f"{d.month}월 {d.day}일" for d in ds)
    for tag, r in (("title_key", run), ("kind_per_doc", kd), ("per_occurrence", po)):
        got = env.proc(r, "<DATE> / <DATE> / <DATE>", doc).rec["text"]
        if got != want_d:
            probs.append(f"{tag} 날짜 {got!r} ≠ {want_d!r}")
    got = env.proc(run, "<DATE> 위원회 / <DATE> 위원 / <DATE> 씨", doc).rec["text"]
    want_t = f"{ds[0].month}월 {ds[0].day}일 위원회 / {ds[1].month}월 {ds[1].day}일 위원 / {ds[2].month}월 {ds[2].day}일 씨"
    if got != want_t:
        probs.append(f"호칭 낱말이 붙은 날짜: {got!r}")
    # 번호: 같은 문서의 같은 표지는 같은 번호, 다른 표지는 다른 번호
    got = (
        env.proc(run, "<MOBILE_NUMBER> <MOBILE_NUMBER> <PHONE_NUMBER> <FAX_NUMBER>", doc)
        .rec["text"]
        .split(" ")
    )
    if got[0] != got[1] or len({got[0], got[2], got[3]}) != 3:
        probs.append(f"번호 같은 값 규칙: {got}")
    # 다른 문서의 같은 표지는 (거의) 다름
    names = {env.proc(run, "<NAME>", f"q{i}").rec["text"] for i in range(30)}
    if len(names) < 8:
        probs.append(f"문서 씨앗이 이름에 안 닿음: 30 문서에 서로 다른 이름 {len(names)} 개")
    # 조사 충돌: 같은 열쇠(kind_per_doc)의 두 등장이 받침 있음·없음을 함께 요구하면 첫 등장 조건 + josa_mismatch 1
    o = env.proc(kd, "<NAME>이요 와 <NAME>가", doc)
    first = ORACLE.name_with_josa(S, doc, "NAME", "has")
    if o.rec["text"] != f"{first}이요 와 {first}가" or o.st["surrogate_places.josa_mismatch"] != 1:
        probs.append(
            f"조사 충돌(첫 등장 조건): {o.rec['text']!r} {o.st['surrogate_places.josa_mismatch']}"
        )
    o = env.proc(kd, "<NAME>이요 와 <NAME>은", doc)
    if o.rec["text"] != f"{first}이요 와 {first}은" or o.st["surrogate_places.josa_mismatch"] != 0:
        probs.append(
            f"조사 조건이 같은 두 등장: {o.rec['text']!r} {o.st['surrogate_places.josa_mismatch']}"
        )
    # 설정 seed 를 바꾸면 값이 바뀜 · 오라클의 seed 1 값과 같음
    s1 = env.build(RULE_MASK, ms={"seed": 1})
    got = env.proc(s1, "<MOBILE_NUMBER>").rec["text"]
    want1 = ORACLE.render(
        "010-{n4}-{d4}", ORACLE.Stream(S, "d1", "PHONE/mobile:MOBILE_NUMBER", seed=1)
    )
    base = env.proc(run, "<MOBILE_NUMBER>").rec["text"]
    if got != want1 or got == base:
        probs.append(f"seed 1: {got!r} (오라클 {want1!r}, seed 0 {base!r})")
    return probs


def _forms_probs(env: Env, label: str, n_docs: int = 200) -> list[str]:
    """PR-44 — 설정 patterns 에서 읽은 꼴(정규식으로 옮김)·자리 수·검증 가능한 값. 시험에 꼴을 다시 적지 않는다."""
    import datetime as dt

    ms = _ms(env)["synthetic"]
    run = env.build(RULE_MASK)
    area = ms["PHONE"]["landline"]["area_codes"]
    probs: list[str] = []

    def many(tag: str, text: str | None = None) -> list[str]:
        return [env.proc(run, text or f"<{tag}>", f"f{i}").rec["text"] for i in range(n_docs)]

    def fits(vals: list[str], pats: list[str], what: str) -> None:
        rxs = [pattern_regex(p, area) for p in pats]
        bad = [v for v in vals if not any(r.fullmatch(v) for r in rxs)]
        if bad:
            probs.append(f"[{label}] {what}: 꼴 밖 {bad[:2]} (설정 꼴 {pats})")
        if len(pats) > 1:
            used = {i for v in vals for i, r in enumerate(rxs) if r.fullmatch(v)}
            if len(used) < 2:
                probs.append(
                    f"[{label}] {what}: 설정 꼴 {len(pats)}개 중 {len(used)}개만 나옴({n_docs} 문서)"
                )

    fits(many("MOBILE_NUMBER"), ms["PHONE"]["mobile"]["patterns"], "휴대 전화")
    fits(many("FAX_NUMBER"), ms["PHONE"]["landline"]["patterns"], "유선·팩스")
    cards = many("CARD_NUMBER")
    fits(cards, ms["NUMBER"]["card"]["patterns"], "카드")
    fits(
        many("BANK_ACCOUNT"),
        ms["NUMBER"]["account"]["patterns"],
        "계좌(설정 꼴 중 하나와 자리 수·붙임표 위치가 같음)",
    )
    res = many("RESREG_NUMBER")
    fits(res, ms["NUMBER"]["resreg"]["patterns"], "주민번호류")
    lo, hi = ms["DATE"]["birth_range"]
    for v in res:
        d = v.replace("-", "")
        if not _valid_date(d[:6], d[6], lo, hi):
            probs.append(
                f"[{label}] 주민번호류 앞 여섯 자리가 달력에 없는 날/범위 밖/성별 숫자가 세기와 안 맞음: {v}"
            )
            break
    fits(many("BIRTH_NUMBER"), [ms["DATE"]["birth_format"]], "생년월일")
    fits(many("EMAIL_ADDRESS"), [ms["ADDRESS"]["email"]], "이메일")
    fits(many("PASSWORD"), ms["PASSWORD"]["patterns"], "비밀번호")
    # 비밀번호 자리 수: 표지 앞 창 안의 「세 자리」 → 3, 「12자리」는 2 로 잡지 않음(1~8 밖이면 쓰지 않음)
    three = [x.split()[-1] for x in many("PASSWORD", "비밀번호 세 자리 <PASSWORD>")]
    if not all(re.fullmatch(r"\d{3}", v) for v in three):
        probs.append(f"[{label}] 「세 자리」 문맥의 비밀번호가 3 자리가 아님: {three[:2]}")
    twelve = [x.split()[-1] for x in many("PASSWORD", "비밀번호 12자리 <PASSWORD>")]
    pats_pw = [pattern_regex(p) for p in ms["PASSWORD"]["patterns"]]
    if not all(any(r.fullmatch(v) for r in pats_pw) for v in twelve):
        probs.append(
            f"[{label}] 「12자리」 문맥은 설정 꼴로 가야 함(2자리로 읽지 않음): {twelve[:2]}"
        )
    # 금액: {won}원 → n_range 안 n_step 정수배 + 쉼표, {man}만 원 → 만 원의 정수배(n_step 과 무관)
    lo_n, hi_n = ms["CHARGE"]["n_range"]
    step = ms["CHARGE"]["n_step"]
    forms_seen = set()
    for v in many("CHARGE"):
        m1 = re.fullmatch(r"(\d{1,3}(?:,\d{3})*)원", v)
        m2 = re.fullmatch(r"(\d+)만 원", v)
        if m1:
            n = int(m1.group(1).replace(",", ""))
            forms_seen.add("won")
            if not (lo_n <= n <= hi_n and (n - lo_n) % step == 0) or (
                n >= 1000 and "," not in m1.group(1)
            ):
                probs.append(f"[{label}] {{won}} 꼴 금액이 범위·간격·쉼표 밖: {v}")
        elif m2:
            n = int(m2.group(1)) * 10000
            forms_seen.add("man")
            if not (lo_n <= n <= hi_n):
                probs.append(f"[{label}] {{man}} 꼴 금액이 n_range 밖: {v}")
        else:
            probs.append(f"[{label}] 금액 꼴 밖: {v}")
    if forms_seen != {"won", "man"}:
        probs.append(f"[{label}] 금액 꼴 {forms_seen} — 두 꼴이 모두 나와야 함")
    # n_range 에 만 원 배수가 없으면 {won} 꼴만
    envn = Env(tmp_sub(env, "nm"), frozen=env.frozen)
    runn = envn.build(RULE_MASK, ms={"synthetic": {"CHARGE": {"n_range": [1000, 9000]}}})
    vals = {envn.proc(runn, "<CHARGE>", f"f{i}").rec["text"] for i in range(60)}
    if any(not v.endswith("원") or "만 원" in v for v in vals):
        probs.append(
            f"[{label}] n_range 에 만 원 배수가 없는데 {{man}} 꼴이 나옴: {sorted(vals)[:3]}"
        )
    # 날짜 꼴 {month}월 {day}일 — 0 채우지 않음
    for i in range(50):
        v = env.proc(run, "<DATE>", f"f{i}").rec["text"]
        m = re.fullmatch(r"(\d{1,2})월 (\d{1,2})일", v)
        if (
            not m
            or m.group(1).startswith("0")
            or m.group(2).startswith("0")
            or not (1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31)
        ):
            probs.append(f"[{label}] 날짜 꼴: {v!r}")
            break
    # 기준일이 range 안, 간격이 step_days 안(도구 안의 날짜 값 — 시험 훅 surrogate.doc_dates)
    from pmodel_prep import surrogate as SG
    from pmodel_prep.params import MaskSurrogate

    cfg = MaskSurrogate.model_validate(_ms(env)).synthetic.DATE
    rlo, rhi = (dt.date.fromisoformat(x) for x in cfg.range)
    for i in range(100):
        ds = SG.doc_dates(cfg, 0, "synth", f"f{i}", 5)
        if not (rlo <= ds[0] <= rhi) or any(
            not (cfg.step_days[0] <= (b - a).days <= cfg.step_days[1])
            for a, b in zip(ds, ds[1:], strict=False)
        ):
            probs.append(f"[{label}] 기준일/간격이 설정 밖: {ds}")
            break
    # UNK 는 사라지고 공백 하나
    got = env.proc(run, "앞 <UNK> 뒤").rec["text"]
    if got != "앞 뒤":
        probs.append(f"[{label}] <UNK>: {got!r}")
    return probs


def tmp_sub(env: Env, name: str) -> Path:
    return env.root.parent / name


@check("pr44")
def pr44(tmp: Path) -> list[str]:
    probs = _forms_probs(Env(tmp / "frozen"), "고정 설정")
    probs += _forms_probs(Env(tmp / "repo", frozen=False), "저장소 설정")
    return probs


@check("pr44_templates")
def pr44_templates(tmp: Path) -> list[str]:
    """목록 밖 자리 표시·쓰는 자리 밖 표시 → precheck param_invalid."""
    from pmodel_prep import checks

    env = Env(tmp)
    probs: list[str] = []
    bad = {
        "{m} 월": {"synthetic": {"DATE": {"format": "{m}월 {day}일"}}},
        "{yy}": {"synthetic": {"DATE": {"birth_format": "{yy}{mm}{dd}"}}},
        "{n:,}": {"synthetic": {"CHARGE": {"forms": ["{n:,}원"]}}},
        "{won} 을 전화 꼴에": {"synthetic": {"PHONE": {"mobile": {"patterns": ["010-{won}"]}}}},
        "{q3}": {"synthetic": {"PASSWORD": {"patterns": ["{q3}"]}}},
    }
    for label, patch in bad.items():
        raw = env.raw(RULE_MASK, ms=patch)
        _p, f = checks.validate("clean", raw)
        if not any(x.error == "param_invalid" for x in f):
            probs.append(f"{label}: 거부하지 않음({[x.error for x in f]})")
    p, f = checks.validate("clean", env.raw(RULE_MASK))
    if f:
        probs.append(f"정상 꼴을 거부함: {[x.message for x in f]}")
    return probs


@check("pr45")
def pr45(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build(RULE_COURT)
    probs: list[str] = []
    surnames = [s for s, _w in ORACLE.SURNAMES]
    o = env.proc(
        run, "<NAME> 피고, <NAME> 피고, <MOBILE_NUMBER> <ADDRESS> <BIRTH_NUMBER> <CHARGE> <DATE>"
    )
    t = o.rec["text"]
    m = re.fullmatch(
        r"(.)○○ 피고, (.)○○ 피고, \(전화번호 생략\) \(주소 생략\) ○○년생 (.+) (\d+월 \d+일)", t
    )
    if not m or m.group(1) not in surnames:
        probs.append(f"법원식 꼴: {t!r}")
    if "○○" not in t:
        probs.append("○ 가 기호 규칙에서 지워짐")
    # 속성: 이름·전화·주소·생년월일은 court_masked, 날짜·금액은 surrogate
    cm = [o.rec["text"][s:e] for s, e, _ in sorted(o.attrs.get("court_masked", []))]
    sg = [o.rec["text"][s:e] for s, e, _ in sorted(o.attrs.get("surrogate", []))]
    if cm != [
        f"{m.group(1)}○○" if m else "",
        f"{m.group(2)}○○" if m else "",
        "(전화번호 생략)",
        "(주소 생략)",
        "○○년생",
    ]:
        probs.append(f"court_masked 구간: {cm}")
    if not (
        len(sg) == 2 and re.fullmatch(r"\d+월 \d+일", sg[1] if sg[1].endswith("일") else sg[0])
    ):
        probs.append(f"surrogate 구간(날짜·금액): {sg}")
    # 법원식은 가상 이름을 넣지 않음
    for nm in ORACLE.GIVENS:
        if nm in t:
            probs.append(f"법원식인데 가상 이름 {nm} 이 들어감")
    return probs


@check("pr46")
def pr46(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    plain = env.build({"edition": "processed"})
    keep = "<name> <Name> <NAME > <NAMES> 끝"
    o = env.proc(plain, keep)
    if o.rec["text"] != keep:
        probs.append(f"대문자 정확 일치가 아닌 표지가 바뀜: {o.rec['text']!r}")
    # 위생 3(엔터티)·6(전각 → ASCII) 뒤 정확 일치가 된 표지는 바뀜
    for src in ("&lt;NAME&gt;", "＜NAME＞"):
        got = env.proc(plain, f"앞 {src} 뒤").rec["text"]
        if (
            "NAME" in got
            or "<" in got
            or not env.proc(plain, f"앞 {src} 뒤").attrs.get("surrogate")
        ):
            probs.append(f"{src} 가 위생 뒤 정확 일치로 바뀌지 않음: {got!r}")
    # mask_tags 원천: 대응표에 없는 표지 → 게이트 mask
    mrun = env.build(RULE_MASK)
    o = env.proc(mrun, "앞 <FOO_NUMBER> 와 <FOO_NUMBER> 뒤 <NAME>")
    if not o.gate.chars.get("mask") or o.gate.items.get("mask") != 2:
        probs.append(
            f"대응표에 없는 표지가 게이트 mask 에 안 잡힘: {dict(o.gate.chars)} {dict(o.gate.items)}"
        )
    # mask_tags 선언이 없는 원천: <ABSTRACT> 는 그대로·셈만
    o = env.proc(plain, "<ABSTRACT> 본문")
    if (
        o.rec["text"] != "<ABSTRACT> 본문"
        or o.st["uppercase_angle.<ABSTRACT>"] != 1
        or o.gate.chars.get("mask")
    ):
        probs.append(f"선언 없는 원천의 <ABSTRACT>: {o.rec['text']!r} {dict(o.st)}")
    # 수식 구간 안의 표지는 바뀌지 않고 게이트도 통과
    xrun = env.build({"edition": "processed", "math": "latex", "mask_tags": True})
    o = env.proc(xrun, "식 $a <NAME> b$ 끝")
    if (
        o.rec["text"] != "식 $a <NAME> b$ 끝"
        or o.gate.chars.get("mask")
        or o.st["surrogate_places.skipped_protected"] != 1
    ):
        probs.append(
            f"수식 구간 안 표지: {o.rec['text']!r} gate {dict(o.gate.chars)} skipped {o.st['surrogate_places.skipped_protected']}"
        )
    return probs


@check("pr47")
def pr47(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    run = env.build(
        {"edition": "canonical", "form_field_tags": ["date", "telephone", "signature", "address"]}
    )
    form = "성명 <signature> 일자 <date> 전화 <telephone> 주소 <address> 끝"
    o = env.proc(run, form)
    if o.rec["text"] != form or o.attrs.get("surrogate") or o.gate.chars.get("markup"):
        probs.append(
            f"소문자 양식 칸이 바뀜/표시됨: {o.rec['text']!r} {o.attrs} {dict(o.gate.chars)}"
        )
    return probs


@check("pr48")
def pr48(tmp: Path) -> list[str]:
    env = Env(tmp)
    probs: list[str] = []
    run = env.build(RULE_MASK)
    # 받침이 맞는 후보에서만 — 고정 벡터(josa_has·josa_none·hanja_paren)는 'vectors' 가 봄. 여기서는 맞는 후보가 없는 목록
    envn = Env(tmp / "nojosa")
    envn.edit_table(
        "surrogate_names.tsv",
        "kind\tvalue\tweight\tbasis\nsurname\t김\t1\t시험\ngiven\t지후\t1\t시험\ngiven\t서아\t1\t시험\n",
    )
    rn = envn.build(RULE_MASK)
    o = envn.proc(rn, "<NAME>이요 맞습니다")
    if o.st["surrogate_places.josa_mismatch"] != 1 or not o.rec["text"].startswith(
        ("김지후이요", "김서아이요")
    ):
        probs.append(
            f"맞는 후보가 없을 때 josa_mismatch 1: {o.rec['text']!r} {o.st['surrogate_places.josa_mismatch']}"
        )
    # 바꾼 문서의 속성 구간 = 바꾼 자리 · 바꾸지 않은 문서는 {}
    o = env.proc(run, "앞 <NAME> 고객님")
    s, e, _ = o.attrs["surrogate"][0]
    if o.rec["text"][s:e] != o.rec["text"].split(" ")[1] or len(o.attrs["surrogate"]) != 1:
        probs.append(f"속성 구간: {o.attrs}")
    if env.proc(run, "표지가 없는 문서입니다").attrs != {}:
        probs.append("바꾸지 않은 문서의 속성이 {} 가 아님")
    # 가림 표지가 아주 짙은 문서도 제외 표시 없이 대체됨(밀도 상한 삭제 — D2-0327 ⑤)
    dense = " ".join(["<NAME>", "<MOBILE_NUMBER>", "<ADDRESS>", "<DATE>", "<CHARGE>"] * 8)
    o = env.proc(run, dense)
    if (
        o.rec["labels"]["exclude_reason"] is not None
        or "<" in o.rec["text"]
        or o.gate.chars.get("mask")
    ):
        probs.append(
            f"짙은 문서: exclude {o.rec['labels']['exclude_reason']!r} {o.rec['text'][:60]!r}"
        )
    return probs


@check("pr54")
def pr54(tmp: Path) -> list[str]:
    env = Env(tmp)
    run = env.build(RULE_MASK)
    probs: list[str] = []
    n = 1000
    cards, resregs, broken = [], [], 0
    for i in range(n):
        doc = f"doc{i}"
        o = env.proc(run, "<CARD_NUMBER> <RESREG_NUMBER>", doc)
        c, r = o.rec["text"].split(" ")
        cards.append(c)
        resregs.append(r)
        broken += o.st["surrogate_places.check_digit_broken"]
    ok_card = [c for c in cards if ORACLE.luhn_digit(c.replace("-", "")[:-1]) == int(c[-1])]
    ok_res = [r for r in resregs if ORACLE.resreg_digit(r.replace("-", "")[:12]) == int(r[-1])]
    if ok_card:
        probs.append(f"Luhn 검사를 통과하는 카드 번호 {len(ok_card)}/{n}: {ok_card[:2]}")
    if ok_res:
        probs.append(f"가중합 mod 11 검사를 통과하는 주민번호류 {len(ok_res)}/{n}: {ok_res[:2]}")
    if not all(re.fullmatch(r"[2-9]\d{3}-\d{4}-\d{4}-\d{4}", c) for c in cards) or not all(
        re.fullmatch(r"\d{6}-[1-4]\d{6}", r) for r in resregs
    ):
        probs.append("검증 숫자 자리 말고는 꼴 그대로여야 함")
    if broken != 2 * n:
        probs.append(f"check_digit_broken {broken} ≠ 틀리게 만든 자리 수 {2 * n}")
    # 계좌·전화·번호는 검증 숫자를 계산하지 않음(꼴만): check_digit_broken 0
    o = env.proc(run, "<BANK_ACCOUNT> <MOBILE_NUMBER> <NUMBER> <FAX_NUMBER>", "x1")
    if o.st["surrogate_places.check_digit_broken"] != 0:
        probs.append("계좌·전화·번호에 검증 숫자를 계산함")
    # 같은 문서 id·같은 설정으로 두 번 → 바이트 같음
    again = [
        env.proc(run, "<CARD_NUMBER> <RESREG_NUMBER>", f"doc{i}").rec["text"] for i in range(50)
    ]
    if again != [f"{cards[i]} {resregs[i]}" for i in range(50)]:
        probs.append("두 번 실행의 결과가 다름")
    return probs


# ───────────────────────── PR-42 종단: 재실행·샤드 크기·작업자 수 무관 ─────────────────────────


def _doc_lines(d: Path) -> list[str]:
    from pmodel_prep.shards import read_jsonl_zst

    out = []
    for sh in sorted((d / "documents").glob("shard_*.jsonl.zst")):
        out += [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in read_jsonl_zst(sh)]
    return sorted(out)


@check("pr42_e2e")
def pr42_e2e(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    docs = [
        W.text_doc(
            f"s:{i:02d}",
            "<NAME> 고객님 이 <MOBILE_NUMBER> 로 <DATE> 에 <CARD_NUMBER> 결제. 상담사 <NAME> 확인.",
        )
        for i in range(9)
    ]
    results = {}
    for tag, over in (
        ("a", {"shard_docs": 100, "num_workers": 1}),
        ("b", {"shard_docs": 2, "num_workers": 3}),
        ("c", {"shard_docs": 100, "num_workers": 1}),
    ):
        w = L.W2(tmp / tag)
        t = w.text("synth", docs)
        reg = w.registry([("text", t)], ["synth"])
        p = w.clean_params(RULE_MASK, text=t, registry=reg, **over)
        r = w.sample_then_full("clean", p, "synth-clean")
        if r.rc != 0:
            return [f"실행 실패({tag}): {r.err[-300:]} {(r.st or {}).get('message')}"]
        results[tag] = (
            _doc_lines(r.dir),
            json.loads((r.dir / "manifest.json").read_text())["content_id"],
        )
    if results["a"][0] != results["b"][0]:
        probs.append("샤드 크기·작업자 수를 바꾸자 문서 줄 바이트가 달라짐")
    if results["a"][1] != results["c"][1]:
        probs.append("같은 입력·같은 설정의 두 실행(다른 임시 루트)의 content_id 가 다름")
    names = {json.loads(x)["text"].split(" ")[0] for x in results["a"][0]}
    if len(names) < 2:
        probs.append("문서마다 같은 이름이 들어감")
    return probs


# ───────────────────────── 종단 시나리오 공용 ─────────────────────────


def run_clean(
    w: L.W2,
    rule: dict[str, Any],
    docs: list[dict[str, Any]],
    *,
    source: str = "synth",
    units: list[dict[str, Any]] | None = None,
    qa_recs: list[dict[str, Any]] | None = None,
    name: str | None = None,
    **over: Any,
) -> L.Res:
    t = w.text(source, docs)
    qa = w.qa(source, qa_recs) if qa_recs is not None else None
    arts = [("text", t)] + ([("qa", qa)] if qa is not None else [])
    reg = w.registry(arts, [source], units)
    p = w.clean_params(rule, text=t, qa=qa, registry=reg, **over)
    return w.sample_then_full("clean", p, name or f"{source}-clean")


def qa_rec(
    i: str,
    source: str,
    *,
    commentary: str | None = None,
    doc_id: str | None = None,
    question: str = "질문 문장입니다 하나 둘 셋",
) -> dict[str, Any]:
    r: dict[str, Any] = {
        "id": f"qa:{source}:{i}",
        "source": source,
        "prompt": {
            "question": question,
            "instruction": None,
            "options": [],
            "context_mode": "none",
        },
        "answer": {"text": "정답입니다 길이가 충분한 답"},
        "evidence": [],
        "metadata": {
            "origin_method": "human",
            "src": {"commentary": commentary} if commentary is not None else {},
        },
    }
    if doc_id:
        r["doc_ref"] = {"doc_id": doc_id}
    return r


# ───────────────────────── PR-28·32 regroup ─────────────────────────


@check("regroup")
def regroup(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []

    def d(
        i: int, no: int, birth: int, text: str, *, raw: str = "r1", subset: str = "unscramble"
    ) -> dict[str, Any]:
        return W.text_doc(
            f"b:{raw}:{i:03d}",
            text,
            "books",
            subset=subset,
            raw_file_id=raw,
            src={"kdc": "3", "birth_year": birth, "id": no},
        )

    docs = [
        d(1, 1, 1900, "첫째 문단 본문입니다 가나다."),
        d(2, 2, 1900, "둘째 문단 본문입니다 라마바."),
        d(3, 3, 1900, "셋째 문단 본문입니다 사아자."),
        d(
            4, 4, 1950, "다른 저자 정보의 이웃 문단입니다."
        ),  # 번호는 이어지나 key(birth_year) 가 다름 → 잇지 않음
        d(5, 6, 1950, "번호가 끊긴 문단입니다."),
        d(6, 7, 1950, "ignored", subset="other"),
    ]
    rule = {
        "edition": "processed",
        "regroup": {
            "subset": "unscramble",
            "key": ["raw_file_id", "src.kdc", "src.birth_year"],
            "order": "src.id",
            "min_run": 2,
        },
    }
    w = L.W2(tmp)
    r = run_clean(w, rule, docs, source="books")
    if r.rc != 0:
        return [f"실행 실패: {r.err[-300:]} {(r.st or {}).get('message')}"]
    out = L.read_docs(r.dir)
    ids = list(out)
    want_ids = [
        "b:r1:001",
        "b:r1:001#grp",
        "b:r1:002",
        "b:r1:003",
        "b:r1:004",
        "b:r1:005",
        "b:r1:006",
    ]
    if ids != want_ids:
        probs.append(f"id 순서(만든 문서가 제 자리): {ids}")
    ex = out.get("b:r1:001#grp")
    if ex:
        if ex["metadata"].get("grouped_from") != ["b:r1:001", "b:r1:002", "b:r1:003"]:
            probs.append(f"grouped_from: {ex['metadata'].get('grouped_from')}")
        want_text = "\n\n".join(x["text"] for x in docs[:3])
        if ex["text"] != want_text:
            probs.append(f"발췌 본문: {ex['text']!r}")
        if ex["labels"]["exclude_reason"] is not None:
            probs.append("발췌 문서에 제외 표시")
    for i in (1, 2, 3):
        if out[f"b:r1:00{i}"]["labels"]["exclude_reason"] != "regrouped":
            probs.append(f"원 문단 {i} 이 regrouped 가 아님")
    for i in (4, 5, 6):
        if out[f"b:r1:00{i}"]["labels"]["exclude_reason"] is not None:
            probs.append(
                f"이어지지 않은 문단 {i} 이 regrouped: 저자 정보가 다른 이웃/번호가 끊긴 문단을 잇지 않아야 함"
            )
    m = r.measures()
    if m["prep.regroup_excerpt_docs"] != 1 or m["prep.regroup_paragraphs"] != {
        "grouped": 3,
        "singles": 2,
    }:
        probs.append(
            f"regroup measure: {m['prep.regroup_excerpt_docs']} {m['prep.regroup_paragraphs']}"
        )
    fl = m["prep.flow_docs"]
    if (fl["in"], fl["created_regroup"], fl["out"]) != (6, 1, 7):
        probs.append(f"flow_docs: {fl}")
    return probs


# ───────────────────────── PR-29·31·52 해설 문서·보존 record 단위 ─────────────────────────


@check("commentary")
def commentary(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    w = L.W2(tmp)
    w.env.edit_table("context_dependent_phrases.txt", "# 시험용\n위 사안\n")
    S = "synth"
    docs = [
        W.text_doc(f"a:doc{i}", f"지문 문서 {i} 의 본문입니다 충분히 긴 문장.") for i in (1, 2, 3)
    ]
    qa = [
        qa_rec(
            "1", S, commentary="첫 줄은 문장 중간에서\n끊긴 줄입니다.\n1. 번호 항목입니다\n다음 줄."
        ),
        qa_rec("2", S, commentary="위 사안에서는 이렇게 판단한다."),
        qa_rec("3", S, commentary="해설 셋째 입니다.", doc_id="a:doc1"),
        qa_rec("4", S, commentary="해설 넷째 입니다.", doc_id="a:doc2"),
        qa_rec("5", S),
        qa_rec("6", S, commentary="   "),
    ]
    units = [
        W.unit("record", S, "qa:synth:3", policy="exclude_doc", reason="time_split"),
        W.unit("record", S, "qa:synth:4", policy="exclude_item", reason="item_sample"),
    ]
    rule = {
        "edition": "processed",
        "commentary_from_qa": {"field": "src.commentary"},
        "context_dependent": True,
    }
    r = run_clean(w, rule, docs, source=S, units=units, qa_recs=qa)
    if r.rc != 0:
        return [
            f"실행 실패: {r.err[-300:]} {(r.st or {}).get('message')} {[f['message'][:200] for f in r.failures()][:2]}"
        ]
    out = L.read_docs(r.dir)
    attrs = L.read_attrs(r.dir)
    if list(out) != [
        "a:doc1",
        "a:doc2",
        "a:doc3",
        "cmt:synth:1",
        "cmt:synth:2",
        "cmt:synth:3",
        "cmt:synth:4",
    ]:
        probs.append(f"해설 문서 id·순서: {list(out)}")
        return probs
    c1 = out["cmt:synth:1"]
    if c1["text"] != "첫 줄은 문장 중간에서 끊긴 줄입니다.\n1. 번호 항목입니다\n다음 줄.":
        probs.append(f"해설 줄바꿈 이음/번호 줄 유지: {c1['text']!r}")
    md = c1["metadata"]
    if (
        md.get("qa_ref") != "qa:synth:1"
        or md.get("doc_role") != "corpus"
        or md.get("origin_method") != "human"
        or md.get("render", {}).get("dialect") != "md-v1"
        or md["render"].get("renderer") != "prep.commentary"
    ):
        probs.append(f"해설 문서 metadata: {md}")
    cd = set(attrs.get("context_dependent", {}))
    if cd != {"cmt:synth:2"}:
        probs.append(f"context_dependent 표시 문서 {sorted(cd)} ≠ ['cmt:synth:2']")
    rd = set(attrs.get("reserved_doc", {}))
    ri = set(attrs.get("reserved_item", {}))
    if rd != {"cmt:synth:3", "cmt:synth:4", "a:doc1"}:
        probs.append(
            f"reserved_doc {sorted(rd)} — 기록 단위의 해설은 정책 무관 reserved_doc, 지문은 exclude_doc 정책대로(PR-29·31·52)"
        )
    if ri != {"a:doc2"}:
        probs.append(f"reserved_item {sorted(ri)} ≠ ['a:doc2'] (exclude_item 정책의 지문)")
    m = r.measures()
    if m["prep.registry_units"] != {"doc": 0, "item": 0, "record": 2}:
        probs.append(f"registry_units {m['prep.registry_units']}")
    fl = m["prep.flow_docs"]
    if (fl["in"], fl["created_commentary"], fl["out"]) != (3, 4, 7):
        probs.append(f"flow_docs {fl}")
    return probs


# ───────────────────────── PR-30 입력 수용 · PR-50 평가 목록 가르기(clean 쪽) ─────────────────────────


def _rights(**over: str) -> dict[str, str]:
    r = dict.fromkeys(L.W.mf.RIGHT_ACTIONS, "allow")
    r.update(over)
    return r


def _docs_for(prov: str = "human", n: int = 2) -> list[dict[str, Any]]:
    import prep_v2_world as W

    return [
        W.text_doc(
            f"s:{i}", f"입력 문서 {i} 의 본문입니다 충분히 긴 문장입니다.", origin_method=prov
        )
        for i in range(1, n + 1)
    ]


@check("pr30")
def pr30(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    rule = {"edition": "processed"}
    # 학습 금지(train deny) 입력
    w = L.W2(tmp / "deny")
    t = w.text(S, _docs_for(), rights=_rights(train="deny"))
    p = w.clean_params(rule, text=t, registry=w.registry([("text", t)], [S]))
    r = w.sample("clean", p, "deny-clean")
    if (
        r.rc != 2
        or (r.st or {}).get("error_type") != "rights_action_denied"
        or "rights.train_allowed" not in r.items()
    ):
        probs.append(f"train deny 입력: rc {r.rc} {(r.st or {}).get('error_type')} {r.items()}")
    # 출처 llm_assisted · unknown · 섞임 → 통과, manifest 출처 = 입력, 문서 metadata 그대로
    for prov, want in (("llm_assisted", "llm_assisted"), ("unknown", "unknown")):
        w = L.W2(tmp / prov)
        docs = _docs_for(prov)
        t = w.text(S, docs, provenance=prov)
        r = w.sample_then_full(
            "clean",
            w.clean_params(rule, text=t, registry=w.registry([("text", t)], [S])),
            "prov-clean",
        )
        if r.rc != 0:
            probs.append(f"출처 {prov} 입력이 거부됨: {(r.st or {}).get('error_type')} {r.items()}")
            continue
        m = json.loads((r.dir / "manifest.json").read_text())
        if m["provenance_class"] != want:
            probs.append(f"manifest 출처 {m['provenance_class']} ≠ {want}")
        out = L.read_docs(r.dir)
        if any(out[d["id"]]["metadata"] != d["metadata"] for d in docs):
            probs.append("문서 metadata 가 입력과 다름")
    w = L.W2(tmp / "mixed")
    docs = [
        W.text_doc("s:1", "첫째 문서 본문 문장입니다 길게.", origin_method="human"),
        W.text_doc("s:2", "둘째 문서 본문 문장입니다 길게.", origin_method="llm_assisted"),
    ]
    t = w.text(S, docs, provenance="mixed")
    r = w.sample_then_full(
        "clean", w.clean_params(rule, text=t, registry=w.registry([("text", t)], [S])), "mix-clean"
    )
    if (
        r.rc != 0
        or json.loads((r.dir / "manifest.json").read_text())["provenance_class"] != "mixed"
    ):
        probs.append(f"섞인 출처: rc {r.rc}")
    # 목록에 이 원천이 없으면 보존 0 으로 통과
    w = L.W2(tmp / "nosrc")
    t = w.text(S, _docs_for())
    reg = w.registry([("text", t)], ["other"])
    r = w.sample_then_full("clean", w.clean_params(rule, text=t, registry=reg), "nosrc-clean")
    if r.rc != 0 or r.measures()["prep.registry_has_source"] is not False:
        probs.append(f"목록에 없는 원천: rc {r.rc}")
    # 배선 판 registry → input_invalid
    w = L.W2(tmp / "wiring")
    t = w.text(S, _docs_for())
    reg = w.registry([("text", t)], [S], purpose="wiring")
    r = w.sample("clean", w.clean_params(rule, text=t, registry=reg), "wiring-clean")
    if (
        r.rc != 2
        or (r.st or {}).get("error_type") != "input_invalid"
        or "inputs.registry_study" not in r.items()
    ):
        probs.append(f"배선 판 registry: rc {r.rc} {r.items()}")
    # record 단위가 있는데 qa 없음 → input_missing + 고칠 자리(레시피 consumes 한 줄)
    w = L.W2(tmp / "noqa")
    t = w.text(S, _docs_for())
    qa = w.qa(S, [qa_rec("1", S)])
    reg = w.registry(
        [("text", t), ("qa", qa)], [S], [W.unit("record", S, "qa:synth:1", policy="exclude_doc")]
    )
    r = w.sample("clean", w.clean_params(rule, text=t, registry=reg), "noqa-clean")
    msg = " ".join(f["message"] for f in r.failures())
    if (
        r.rc != 2
        or (r.st or {}).get("error_type") != "input_missing"
        or "inputs.qa_needed" not in r.items()
        or "consumes" not in msg
        or "qa:" not in msg
    ):
        probs.append(f"record 단위인데 qa 없음: rc {r.rc} {r.items()} {msg[:120]!r}")
    # text·md 둘 다 / 둘 다 없음 → input_combo_invalid
    w = L.W2(tmp / "combo")
    t = w.text(S, _docs_for())
    m = w.md(S, [W.md_doc("x/a.pdf", [{"text": "쪽 하나의 본문 문장입니다 길게 적습니다."}])])
    reg = w.registry([("text", t), ("md", m)], [S])
    p = w.clean_params(rule, text=t, md=m, registry=reg)
    r = w.sample("clean", p, "both-clean")
    if r.rc != 2 or (r.st or {}).get("error_type") != "input_combo_invalid":
        probs.append(f"text·md 둘 다: rc {r.rc} {(r.st or {}).get('error_type')}")
    p2 = w.clean_params(rule, registry=reg)
    r = w.sample("clean", p2, "none-clean")
    if r.rc != 2 or (r.st or {}).get("error_type") not in ("input_combo_invalid", "input_missing"):
        probs.append(
            f"text·md 둘 다 없음: rc {r.rc} {(r.st or {}).get('error_type')} {(r.err or '')[-200:]}"
        )
    return probs


@check("pr_collect")
def pr_collect(tmp: Path) -> list[str]:
    """precheck 는 문제를 한 번에 모아 보고한다 — 권리·registry 판·원천 규칙이 한꺼번에 틀려도 한 번에 셋 다."""
    S = "synth"
    w = L.W2(tmp)
    t = w.text(S, _docs_for(), rights=_rights(train="deny"))
    reg = w.registry([("text", t)], [S], purpose="wiring")
    p = w.clean_params({}, text=t, registry=reg)  # 원천 규칙에 edition 없음
    r = w.sample("clean", p, "collect-clean")
    want = {"rights.train_allowed", "inputs.registry_study", "inputs.source_rule_declared"}
    if r.rc != 2 or not want <= r.items():
        return [
            f"한 번에 모아 보고하지 않음: rc {r.rc} items {sorted(r.items())} (기대 ⊇ {sorted(want)})"
        ]
    return []


@check("pr50_clean")
def pr50_clean(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    rule = {"edition": "processed"}
    # 평가 목록(purpose=study, counts 가 평가 사유만, inputs 가 모두 qa) → clean 은 input_invalid · 연구용(평가 사유 없음) → 통과 · 섞인 목록 → input_invalid
    cases = {
        "eval": ([W.unit("record", S, "qa:synth:1", reason="eval_source")], [("qa", None)], 2),
        "mixed": (
            [
                W.unit("record", S, "qa:synth:1", reason="eval_source"),
                W.unit("doc", S, "s:1", reason="time_split"),
            ],
            [("qa", None)],
            2,
        ),
        "study": ([W.unit("doc", S, "s:1", reason="time_split")], [("text", None)], 0),
    }
    for name, (units, arts, want_rc) in cases.items():
        w = L.W2(tmp / name)
        t = w.text(S, _docs_for())
        qa = w.qa(S, [qa_rec("1", S)])
        inputs = [("qa", qa)] if arts[0][0] == "qa" else [("text", t)]
        reg = w.registry(inputs, [S], units)
        r = w.sample_then_full("clean", w.clean_params(rule, text=t, registry=reg), f"{name}-clean")
        if name == "study":
            if r.rc != 0:
                probs.append(f"연구용 목록이 clean 에서 거부됨: {r.items()}")
        elif (
            r.rc != want_rc
            or (r.st or {}).get("error_type") != "input_invalid"
            or "inputs.registry_study" not in r.items()
        ):
            probs.append(f"{name} 목록이 clean 에서 input_invalid 가 아님: rc {r.rc} {r.items()}")
    return probs


# ───────────────────────── PR-27 꼬리: digits 짝 ─────────────────────────


@check("pr27_digits_inputs")
def pr27_digits_inputs(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    rule = {"edition": "processed", "table_digit_check": True}
    w = L.W2(tmp)
    m1 = w.md(S, [W.md_doc("x/a.pdf", [{"text": "쪽 하나의 본문 문장입니다 길게 적습니다."}])])
    m2 = W.md_art(
        w.out,
        "other-md",
        S,
        [W.md_doc("x/b.pdf", [{"text": "다른 판 md 의 본문 문장입니다 길게 적습니다."}])],
    )
    reg = w.registry([("md", m1)], [S])
    rec_id = "md:x/a.pdf"
    d_ok = w.digits(
        "a-digits",
        m1,
        [
            {
                "id": rec_id,
                "md_content_id": w.cid(m1),
                "pages": [
                    {"page": 1, "group": 1, "layer_digits": 40, "out_digits": 40, "recall": 1.0}
                ],
            }
        ],
    )
    d_bad = w.digits(
        "b-digits",
        m2,
        [
            {
                "id": "md:x/b.pdf",
                "md_content_id": w.cid(m2),
                "pages": [
                    {"page": 1, "group": 1, "layer_digits": 40, "out_digits": 40, "recall": 1.0}
                ],
            }
        ],
    )
    r = w.sample("clean", w.clean_params(rule, md=m1, registry=reg, digits=d_bad), "bad-digits")
    if (
        r.rc != 2
        or (r.st or {}).get("error_type") != "input_invalid"
        or "inputs.digits_match" not in r.items()
    ):
        probs.append(f"digits 의 md content_id 가 다름: rc {r.rc} {r.items()}")
    r = w.sample("clean", w.clean_params(rule, md=m1, registry=reg), "no-digits")
    if (
        r.rc != 2
        or (r.st or {}).get("error_type") != "input_missing"
        or "inputs.digits_needed" not in r.items()
    ):
        probs.append(f"table_digit_check 인데 digits 없음: rc {r.rc} {r.items()}")
    r = w.sample_then_full(
        "clean", w.clean_params(rule, md=m1, registry=reg, digits=d_ok), "ok-digits"
    )
    if r.rc != 0:
        probs.append(f"짝이 맞는 digits 가 거부됨: {r.items()} {(r.st or {}).get('message')}")
    return probs


# ───────────────────────── PR-51 문서 단위 권리 ─────────────────────────


@check("pr51")
def pr51(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    rule = {"edition": "processed", "doc_license": {"field": "src.data_ccl"}}
    allowed = ["CC BY", "CC BY-SA"]
    vals = {
        "d1": "CC BY-NC",
        "d2": "CC BY NC SA",
        "d3": None,
        "d4": "CC BY",
        "d5": "CC BY-SA",
        "d6": "CC BY SA",
    }
    docs = [
        W.text_doc(
            f"s:{k}",
            f"문서 {k} 의 본문입니다 충분히 긴 문장입니다.",
            src=({"data_ccl": v} if v is not None else {}),
        )
        for k, v in vals.items()
    ]
    w = L.W2(tmp / "a")
    r = run_clean(w, rule, docs, source=S, ccl_train_allowed=allowed)
    if r.rc != 0:
        return [f"실행 실패: {r.items()} {(r.st or {}).get('message', '')[:200]}"]
    out = L.read_docs(r.dir)
    want = {
        "s:d1": "license_not_allowed",
        "s:d2": "license_not_allowed",
        "s:d3": "license_not_allowed",
        "s:d4": None,
        "s:d5": None,
        "s:d6": "license_not_allowed",
    }
    got = {k: out[k]["labels"]["exclude_reason"] for k in want}
    if got != want:
        probs.append(f"문서 단위 권리 판정(글자 그대로 비교, 필드 없음 = 허용 밖): {got}")
    # 허용 값 하나가 한 번도 안 나오면 전체 실행에서 prep.license_values_seen 실패
    w2 = L.W2(tmp / "b")
    r2 = run_clean(w2, rule, docs, source=S, ccl_train_allowed=[*allowed, "CC BY-ND"])
    if r2.rc != 1 or "prep.license_values_seen" not in r2.items():
        probs.append(f"안 나온 허용 값을 잡지 못함: rc {r2.rc} {r2.items()}")
    # 다른 run 에 ccl_train_allowed 를 주면 / doc_license 인데 없으면 param_invalid
    w3 = L.W2(tmp / "c")
    t = w3.text(S, docs)
    reg = w3.registry([("text", t)], [S])
    r3 = w3.sample(
        "clean",
        w3.clean_params({"edition": "processed"}, text=t, registry=reg, ccl_train_allowed=allowed),
        "x-clean",
    )
    if (
        r3.rc != 2
        or (r3.st or {}).get("error_type") != "param_invalid"
        or "params.license_param" not in r3.items()
    ):
        probs.append(f"doc_license 없는 run 에 허용 목록: rc {r3.rc} {r3.items()}")
    r4 = w3.sample("clean", w3.clean_params(rule, text=t, registry=reg), "y-clean")
    if (
        r4.rc != 2
        or (r4.st or {}).get("error_type") != "param_invalid"
        or "params.license_param" not in r4.items()
    ):
        probs.append(f"doc_license 인데 허용 목록 없음: rc {r4.rc} {r4.items()}")
    return probs


# ───────────────────────── PR-53 오류 이름·장부 이름 ─────────────────────────


@check("pr53_names")
def pr53_names(tmp: Path) -> list[str]:
    import re as _re
    import tomllib

    probs: list[str] = []
    doc = (L.REPO / "docs/tools/prep.md").read_text(encoding="utf-8")
    sec = doc.split("### 17.14 precheck · postcheck · 오류", 1)[1].split(
        "**postcheck(`clean`)**", 1
    )[0]
    rows = [ln for ln in sec.split("\n") if ln.startswith("| `")]
    items, errs = {}, set()
    for ln in rows:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        names = _re.findall(r"`([a-z_]+\.[a-z_]+)`", cells[0])
        er = _re.findall(r"`([a-z_]+)`", cells[3]) if len(cells) > 3 else []
        if not er:
            continue  # 「(오류 아님)」
        if len(er) == len(names):
            for n, e in zip(names, er, strict=True):  # 한 줄에 항목 둘·오류 둘 = 차례로 짝
                items[n] = [e]
        else:
            for n in names:
                items[n] = er
        errs.update(er)
    toml = tomllib.loads((L.REPO / "tools/prep/tool.toml").read_text(encoding="utf-8"))
    decl_items = set(toml["precheck"]["items"])
    decl_errs = set(toml["errors"])
    not_err = {"output.by_key"}  # 계약 표의 「(오류 아님)」 줄
    if set(items) | not_err != decl_items:
        probs.append(
            f"precheck 항목 계약 {sorted(set(items) | not_err - decl_items)} 없음 / tool.toml 에만 {sorted(decl_items - set(items) - not_err)}"
        )
    if not errs <= decl_errs:
        probs.append(f"계약의 오류 이름이 tool.toml [errors] 에 없음: {sorted(errs - decl_errs)}")
    for n in (
        "table_file_invalid",
        "source_rule_invalid",
        "input_combo_invalid",
        "full_run_not_approved",
    ):
        if n not in decl_errs:
            probs.append(f"계약이 더한 오류 {n} 가 tool.toml 에 없음")
    # 코드가 내는 오류 이름 ⊆ tool.toml [errors]
    src = (L.live_src() / "pmodel_prep" / "checks.py").read_text(encoding="utf-8")
    used = set(_re.findall(r'Finding\(\s*"[a-z_.]+",\s*"([a-z_]+)"', src))
    if not used <= decl_errs:
        probs.append(f"checks.py 가 내는 오류 이름이 선언에 없음: {sorted(used - decl_errs)}")
    # precheck 항목마다 오류 이름 하나(표의 칸)
    multi = {k: v for k, v in items.items() if len(v) != 1}
    if multi:
        probs.append(f"항목마다 오류 이름이 하나여야 함: {multi}")
    # 코드가 한 항목에 계약과 다른 오류 이름을 내는 곳
    for it, er in re.findall(r'Finding\(\s*"([a-z_]+\.[a-z_]+)",\s*"([a-z_]+)"', src):
        if it in items and er not in items[it]:
            probs.append(f"{it}: 코드는 {er} 를 내지만 계약은 {items[it]}")
    return probs


@check("pr53_rules")
def pr53_rules(tmp: Path) -> list[str]:
    probs: list[str] = []
    S = "synth"
    cases = {
        "원천 규칙 없음": None,
        "edition 없음": {"math": "latex"},
        "모르는 규칙 이름": {"edition": "processed", "nonexistent_rule": True},
    }
    for label, rule in cases.items():
        w = L.W2(tmp / label.replace(" ", "_"))
        t = w.text(S, _docs_for())
        reg = w.registry([("text", t)], [S])
        p = w.clean_params({}, text=t, registry=reg)
        if rule is None:
            p["source_rule"] = None
        else:
            p["source_rule"] = rule
        r = w.sample("clean", p, "rule-clean")
        if (r.st or {}).get("error_type") != "source_rule_invalid":
            probs.append(
                f"{label}: error_type = {(r.st or {}).get('error_type')} rc {r.rc} {r.items()} {r.err[-160:]!r}"
            )
    # 장부 이름 그대로 → 뜻풀이에 단위 「문서」
    w = L.W2(tmp / "ledger")
    r = run_clean(w, {"edition": "processed"}, _docs_for(), source=S)
    if r.rc != 0:
        return [*probs, f"실행 실패 {r.items()}"]
    m = r.measures()
    meaning = json.loads((r.dir / "logs/measures_meaning.json").read_text(encoding="utf-8"))
    if "prep.ledger" not in m or "단위 = 문서" not in meaning["names"].get("prep.ledger", ""):
        probs.append(
            f"prep.ledger 이름/단위 문구: {'prep.ledger' in m} {meaning.get('prep.ledger', '')[:60]!r}"
        )
    return probs


# ───────────────────────── PR-41 대응표 지문·형식 ─────────────────────────


@check("pr41")
def pr41(tmp: Path) -> list[str]:
    probs: list[str] = []

    def expect(
        label: str,
        env: Env,
        rule: dict[str, Any] | None = None,
        *,
        want_in: tuple[str, ...] = (),
        **over: Any,
    ) -> None:
        f = env.table_findings(rule, **over)
        bad = [x for x in f if x.error == "table_file_invalid"]
        if not bad:
            probs.append(f"{label}: table_file_invalid 가 아님({[x.error for x in f]})")
            return
        if any(x.error != "table_file_invalid" for x in f):
            probs.append(f"{label}: 다른 오류가 섞임 {[x.error for x in f]}")
        msg = " ".join(x.message for x in bad)
        for need in want_in:
            if need not in msg:
                probs.append(f"{label}: 문구에 {need!r} 가 없음 — {msg[:160]!r}")

    base = Env(tmp / "base")
    if base.table_findings():
        probs.append(f"정상 표를 거부함: {[x.message[:100] for x in base.table_findings()]}")
    # 해시가 파일과 다름(파일을 고친 뒤 설정 해시를 안 고침)
    e = Env(tmp / "digest")
    params_tables = e.tables()
    (e.tdir / "char_map.tsv").write_text(
        (e.tdir / "char_map.tsv").read_text(encoding="utf-8") + "# 고침\n", encoding="utf-8"
    )
    e.tables = lambda: params_tables  # type: ignore[method-assign]
    expect("sha256 불일치", e, want_in=("char_map", "sha256", "clean.tables.char_map.sha256"))
    # sha256: null
    e = Env(tmp / "null")
    t = e.tables()
    t["html_elements"]["sha256"] = None
    e.tables = lambda: t  # type: ignore[method-assign]
    expect("sha256 null", e, want_in=("html_elements", "비어", "clean.tables.html_elements.sha256"))
    # 파일 없음
    e = Env(tmp / "missing")
    t = e.tables()
    (e.tdir / "latex_commands.txt").unlink()
    e.tables = lambda: t  # type: ignore[method-assign]
    expect("파일 없음", e, want_in=("latex_commands", "파일이 없음"))
    # 해시 꼴이 틀림
    e = Env(tmp / "shape")
    t = e.tables()
    t["ad_keywords"]["sha256"] = "sha256:XYZ"
    e.tables = lambda: t  # type: ignore[method-assign]
    expect("sha256 꼴", e, want_in=("ad_keywords",))
    # 형식: confirmed=false 줄이 to 를 가짐 · symbol_keep 에 대상 밖 범위 · mask_tag_map 의 모르는 꼴 · surrogate_names 의 weight 열 없음·0

    def edit(
        env: Env, name: str, extra: str = "", *, replace: tuple[str, str] | None = None
    ) -> None:
        p = env.tdir / name
        txt = p.read_text(encoding="utf-8")
        if replace:
            assert replace[0] in txt, (name, replace)
            txt = txt.replace(*replace)
        p.write_text(txt + extra, encoding="utf-8")

    e = Env(tmp / "pua")
    edit(e, "pua_kci_quote.tsv", "U+F0900\tU+0058\tunknown\tfalse\t시험\n")
    expect(
        "confirmed=false 에 to",
        e,
        {"edition": "processed", "pua_family": ["kci_quote"]},
        want_in=("kci_quote",),
    )
    e = Env(tmp / "keep")
    edit(e, "symbol_keep.tsv", "U+0041\tmath\t시험 — 대상 밖(영문자)\n")
    expect("symbol_keep 대상 밖 범위", e, want_in=("symbol_keep",))
    e = Env(tmp / "mapform")
    edit(e, "mask_tag_map.tsv", "WEIRD_NUMBER\tPHONE\tfax\t시험\n")
    expect("mask_tag_map 모르는 꼴", e, want_in=("mask_tag_map",))
    e = Env(tmp / "w0", frozen=True)
    e.edit_table(
        "surrogate_names.tsv",
        "kind\tvalue\tweight\tbasis\nsurname\t김\t0\t시험\ngiven\t민준\t1\t시험\n",
    )
    expect("weight 0", e, want_in=("surrogate_names",))
    e = Env(tmp / "wnone", frozen=True)
    e.edit_table(
        "surrogate_names.tsv", "kind\tvalue\tbasis\nsurname\t김\t시험\ngiven\t민준\t시험\n"
    )
    expect("weight 열 없음", e, want_in=("surrogate_names",))
    # 모든 문제를 한 번에 모아 보고(전수 조사)
    e = Env(tmp / "many")
    t = e.tables()
    t["html_elements"]["sha256"] = None
    (e.tdir / "latex_commands.txt").unlink()
    e.tables = lambda: t  # type: ignore[method-assign]
    f = [x for x in e.table_findings() if x.error == "table_file_invalid"]
    if len(f) < 2:
        probs.append(f"표 문제 둘을 한 번에 모아 보고하지 않음: {len(f)}")
    return probs


# ───────────────────────── PR-33 메모리: 입력 크기에 비례하지 않음 ─────────────────────────

MEMORY_FIXED_ALLOWANCE_MB = 8.0  # 입력 크기가 10배여도 최대 메모리 차이가 이 안(샤드 하나·작업 버퍼 몫)이어야 함 — 시험이 정한 기준(계약: 「고정 몫 안」)


@check("pr33")
def pr33(tmp: Path) -> list[str]:
    import prep_v2_world as W

    body = ("가나다라마바사 아자차카타파하 문장입니다. " * 200)[:4600]
    peaks = {}
    for n in (150, 1500):
        w = L.W2(tmp / f"n{n}")
        docs = [W.text_doc(f"m:{i:05d}", f"{i} 번 문서 " + body) for i in range(n)]
        t = w.text("synth", docs, shard=25)
        reg = w.registry([("text", t)], ["synth"])
        r = w.sample_then_full(
            "clean",
            w.clean_params({"edition": "processed"}, text=t, registry=reg, shard_docs=25),
            "m-clean",
            small_parent=True,
        )
        if r.rc != 0:
            return [f"실행 실패({n}): {r.items()} {(r.st or {}).get('message', '')[:160]}"]
        mm = r.measures()["prep.memory_mb"]
        peaks[n] = mm["peak"]
    diff = peaks[1500] - peaks[150]
    if diff > MEMORY_FIXED_ALLOWANCE_MB:
        return [
            f"문서 수 10배(150→1500)에 최대 메모리가 {diff:.1f} MB 늘음(허용 {MEMORY_FIXED_ALLOWANCE_MB} MB): {peaks}"
        ]
    return []


# ───────────────────────── cross 공용 ─────────────────────────

import hashlib as _hl  # noqa: E402
import unicodedata as _ud  # noqa: E402


def words(seed: str, n: int) -> list[str]:
    """겹치지 않는 가짜 낱말 n 개(해시로 만든 3음절 한글) — 서로 다른 문서가 우연히 20-그램을 공유하지 않게."""
    out = []
    i = 0
    while len(out) < n:
        h = _hl.sha256(f"{seed}/{i}".encode()).digest()
        w = "".join(chr(0xAC00 + (h[k] * 256 + h[k + 1]) % 11172) for k in range(0, 6, 2))
        if w not in out:
            out.append(w)
        i += 1
    return out


def norm_shingles(text: str, n: int = 20) -> set[str]:
    """계약 §17.6: 정규화(NFC·공백·문장부호 제거)한 글자 20-그램 집합(독립 구현)."""
    s = re.sub(r"[\W_]+", "", _ud.normalize("NFC", text))
    return {s[i : i + n] for i in range(max(len(s) - n + 1, 1))}


def jaccard(a: str, b: str) -> float:
    x, y = norm_shingles(a), norm_shingles(b)
    return len(x & y) / len(x | y)


def variant(ws: list[str], m: int, tag: str) -> str:
    """낱말 ws 를 다시 이어 쓰되 고르게 퍼진 m 곳의 낱말을 다른 낱말로 바꾼 글."""
    other = words(tag, m)
    idx = {(i * len(ws)) // m + len(ws) // (2 * m) for i in range(m)}
    it = iter(other)
    return " ".join(next(it) if i in idx else w for i, w in enumerate(ws)) + "."


def pick_variant(ws: list[str], lo: float, hi: float, tag: str) -> tuple[str, float]:
    base = " ".join(ws) + "."
    for m in range(1, 60):
        t = variant(ws, m, tag)
        j = jaccard(base, t)
        if lo <= j < hi:
            return t, j
    raise AssertionError((lo, hi))


def read_marks(r: L.Res) -> dict[str, dict[str, Any]]:
    return L.read_marks(r.dir)


# ───────────────────────── PR-37·60 정확·근접 중복 ─────────────────────────


def dup_world(w: L.W2, *, near_dup: dict[str, Any] | None = None) -> tuple[L.Res, dict[str, Any]]:
    import prep_v2_world as W

    S1, S2 = "canon", "proc"
    base_ws = words("base", 200)
    base = " ".join(base_ws) + "."
    hi_t, hi_j = pick_variant(base_ws, 0.86, 0.97, "hi")
    below = []
    for i in range(6):  # 문턱 바로 밑(0.70~0.795) 쌍 여러 개 — 후보로 잡혀도 검증에서 빠져야 함
        ws = words(f"below{i}", 200)
        t, j = pick_variant(ws, 0.70, 0.795, f"bx{i}")
        below.append((ws, t, j))
    canon = [
        W.text_doc("prec:1", base, S1),
        W.text_doc("prec:2", "보존 대상 판결 " + " ".join(words("res", 120)) + ".", S1),
    ]
    res_text = canon[1]["text"]
    for i, (ws, _t, _j) in enumerate(below):
        canon.append(W.text_doc(f"prec:b{i}", " ".join(ws) + ".", S1))
    proc = [
        W.text_doc(
            "judg:1", "  " + base.replace(" ", "  ", 3) + "\n", S2
        ),  # 서식만 다른 사본 → 정확 중복
        W.text_doc("judg:2", hi_t, S2),  # 근접 중복(J≥문턱)
        W.text_doc("judg:4", res_text, S2),  # 보존 문서 prec:2 의 사본
        W.text_doc("judg:5", "전혀 다른 고유한 문서 " + " ".join(words("uniq", 150)) + ".", S2),
    ]
    for i, (_ws, t, _j) in enumerate(below):
        proc.append(W.text_doc(f"judg:b{i}", t, S2))
    units = [W.unit("doc", S1, "prec:2", policy="exclude_doc", reason="time_split")]
    t1, t2 = w.text(S1, canon), w.text(S2, proc)
    reg = w.registry([("text", t1), ("text", t2)], [S1, S2], units)
    cleans = []
    for src, t, ed in ((S1, t1, "canonical"), (S2, t2, "processed")):
        r = w.sample_then_full(
            "clean", w.clean_params({"edition": ed}, text=t, registry=reg), f"{src}-clean", tag=src
        )
        if r.rc != 0:
            return r, {}
        cleans.append(r.dir)
    over = {"near_dup": near_dup} if near_dup else {}
    cp = w.cross_params(
        {S1: {"edition": "canonical"}, S2: {"edition": "processed"}},
        cleans=cleans,
        registry=reg,
        registry_eval=reg_eval_empty(w),
        eval_qa=[w._eq],
        **over,
    )  # type: ignore[attr-defined]
    rx = w.sample_then_full("cross", cp, "clean-marks")
    return rx, {"below_j": [j for _w, _t, j in below], "hi_j": hi_j}


def reg_eval_empty(w: L.W2) -> Path:
    """평가 문항이 하나뿐인 가짜 평가 목록(질문이 학습 글과 안 겹침) — 중복 시험에는 평가 쪽이 필요 없으나 cross 의 필수 입력."""
    S = "evalsrc"
    eq = w.qa(
        S,
        [
            eval_item(
                "1",
                "완전히 별개의 질문 줄기이며 어느 학습 글에도 나오지 않는 문장 "
                + " ".join(words("evx", 5)),
            )
        ],
        name="eval-qa-empty",
        rights=_rights(train="deny"),
    )
    w._eq = eq  # type: ignore[attr-defined]
    return w.registry(
        [("qa", eq)],
        [S],
        [L.W.unit("record", S, "qa:evalsrc:1", reason="eval_source")],
        name="reg-eval",
    )


def eval_item(
    i: str, stem: str, *, answer: str = "정답이 되는 충분히 긴 보기 글", passage: str | None = None
) -> dict[str, Any]:
    return {
        "id": f"qa:evalsrc:{i}",
        "source": "evalsrc",
        "prompt": {
            "question": stem,
            "instruction": None,
            "options": [{"text": answer, "src_pos": 0}, {"text": "오답 보기 글", "src_pos": 1}],
            "context_mode": "none",
        },
        "answer": {"text": None, "choice_index": 0},
        "evidence": ([{"text": passage}] if passage else []),
        "metadata": {},
    }


@check("cross_dup")
def cross_dup(tmp: Path) -> list[str]:
    w = L.W2(tmp)
    rx, info = dup_world(w)
    if rx.rc != 0:
        return [
            f"실행 실패: rc {rx.rc} {rx.items()} {(rx.st or {}).get('message', '')[:200]} {rx.err[-200:]}"
        ]
    mk = read_marks(rx)
    probs: list[str] = []
    # 정확 중복: 서식만 다른 사본 → 묶음, 대표 = 정본(판례)
    d = (mk.get("judg:1") or {}).get("dup") or {}
    if d.get("kind") != "exact" or d.get("rep_id") != "prec:1":
        probs.append(f"정확 중복: judg:1 → {d}")
    # 근접 중복: 대표 = 정본이 아닌 쪽끼리라면 편집 우선순위(dedup_priority)·길이·id — 여기는 prec:1 묶음에 judg:2 가 붙음(근접)
    d2 = (mk.get("judg:2") or {}).get("dup") or {}
    if (
        d2.get("kind") != "near"
        or d2.get("rep_id") != "prec:1"
        or not (d2.get("jaccard", 0) >= 0.8)
    ):
        probs.append(f"근접 중복(J={info['hi_j']:.2f}): judg:2 → {d2}")
    # 문턱 밑 쌍은 묶이지 않음
    for i in range(6):
        for doc in (f"prec:b{i}", f"judg:b{i}"):
            dd = (mk.get(doc) or {}).get("dup")
            if dd and dd.get("cluster") and dd.get("rep_id") != doc:
                probs.append(f"문턱 밑 쌍(J={info['below_j'][i]:.2f})이 묶임: {doc} → {dd}")
    m = rx.measures()
    pairs = m["prep.near_dup_pairs"]
    if not (pairs["candidate"] > pairs["verified"]):
        probs.append(
            f"후보였다가 검증에서 빠진 쌍이 없음(candidate {pairs['candidate']}, verified {pairs['verified']}) — 문턱 밑 쌍이 LSH 후보가 되지 않아 검증 단계를 시험하지 못함"
        )
    # 보존 문서: 대표가 되지 않고, 묶음의 학습 쪽 문서는 of_reserved
    d4 = (mk.get("judg:4") or {}).get("dup") or {}
    if d4.get("rep_id") != "judg:4" or d4.get("of_reserved") is not True:
        probs.append(f"보존 문서가 든 묶음: judg:4 → {d4}")
    r2 = (mk.get("prec:2") or {}).get("dup") or {}
    if r2.get("rep_id") == "prec:2":
        probs.append("보존 문서가 대표가 됨")
    if "judg:5" in mk and (mk["judg:5"].get("dup") or {}).get("cluster"):
        probs.append("고유한 문서가 묶임")
    return probs


# ───────────────────────── PR-38·39 평가 문항 겹침(가짜 문항만) ─────────────────────────


def _cfg_over() -> int:
    import prep_v2_world as W

    return int(W.cfg("eval_overlap")["citation_doc_count_over"])


def eval_world(
    w: L.W2, *, eval_overlap: dict[str, Any] | None = None, log_level: str | None = None
) -> tuple[L.Res, dict[str, Any]]:
    """가짜 평가 문항들과 그것을 담은 학습 글·학습 QA 를 지어 cross 를 돌린다. 평가 쪽 글은 모두 시험이 만든 가짜 낱말."""
    import prep_v2_world as W

    S1, S2, SQ = "canon", "proc", "pqa"
    wd = lambda tag, n: words(tag, n)  # noqa: E731
    info: dict[str, Any] = {}
    # 평가 문항
    s1 = " ".join(wd("e1", 8)) + "?"
    a1 = "".join(wd("a1", 3))
    e_b = "".join(wd("eb", 4))  # 정확히 12 글자(하한)
    w3 = wd("e3", 5)
    s3 = f"「{w3[0]}」·{w3[1]}, {w3[2]}…{w3[3]} {w3[4]}"
    s4 = "Quarterly Revenue Growth Analysis Report"
    c5 = " ".join(wd("c5", 7)) + "."
    p6 = " ".join(wd("p6", 8)) + "."
    p6long = " ".join(wd("p6long", 40)) + "."  # 비정본 고유 긴 지문: 길이만으로 인용 아님
    p7 = " ".join(wd("p7", 10)) + "."  # 정본 인용(짧은 갈래)
    p7b = " ".join(wd("p7b", 40)) + "."  # 정본 인용(80자 이상 갈래)
    over = _cfg_over()
    p8 = " ".join(wd("p8", 6)) + "."  # 학습 문서 over+1 개에 나옴
    p9 = " ".join(wd("p9", 6)) + "."  # 학습 문서 over 개에 나옴
    frame = "다음 중 옳은 것은"
    w11 = wd("s11", 3)
    s11 = " ".join(w11)
    evs = [
        eval_item("1", s1, answer=a1),
        eval_item("2", e_b),
        eval_item("3", s3),
        eval_item("4", s4),
        eval_item("5", c5),
        eval_item("6", "관련 없는 지문 문항 " + " ".join(wd("q6", 5)), passage=p6),
        eval_item("6long", "관련 없는 긴 지문 문항 " + " ".join(wd("q6long", 5)), passage=p6long),
        eval_item("7", "관련 없는 인용 문항 " + " ".join(wd("q7", 5)), passage=p7),
        eval_item("7b", "관련 없는 긴 인용 문항 " + " ".join(wd("q7b", 5)), passage=p7b),
        eval_item("8", "관련 없는 열한 문서 문항 " + " ".join(wd("q8", 5)), passage=p8),
        eval_item("9", "관련 없는 열 문서 문항 " + " ".join(wd("q9", 5)), passage=p9),
        eval_item("10", frame + " " + " ".join(wd("q10", 5))),
        eval_item("11", s11),
    ]
    info["items"] = {x["id"]: x for x in evs}
    info["texts"] = {
        "s1": s1,
        "a1": a1,
        "e_b": e_b,
        "s3": s3,
        "s4": s4,
        "c5": c5,
        "p6": p6,
        "p6long": p6long,
        "p7": p7,
        "p7b": p7b,
        "p8": p8,
        "p9": p9,
        "frame": frame,
        "s11": s11,
        "over": over,
    }
    # 학습 문서
    canon = [
        W.text_doc("prec:8", "판시 사항 " + p7 + " 다음 쪽 " + p7b + " 끝.", S1),
        W.text_doc("prec:9", "인용 문장 " + c5 + " 끝.", S1),
    ]
    proc = [
        W.text_doc("judg:p", "앞 설명 문장입니다 " + p6 + " 뒷 설명 문장입니다.", S2),
        W.text_doc("judg:stem", "비정본 인용 문장 " + c5 + " 끝.", S2),
        W.text_doc("judg:long", "비정본 긴 고유 지문 " + p6long + " 끝.", S2),
    ]
    for i in range(over + 1):
        proc.append(W.text_doc(f"judg:c{i:02d}", f"문서 {i} " + p8 + " 끝", S2))
    for i in range(over):
        proc.append(W.text_doc(f"judg:d{i:02d}", f"문서 {i} " + p9 + " 끝", S2))
    proc.append(W.text_doc("judg:z", "관련 없는 문서입니다 " + " ".join(wd("zz", 20)) + ".", S2))

    # 학습 QA
    def tq(i: str, question: str, answer: str = "무관한 답입니다 길게") -> dict[str, Any]:
        r = qa_rec(i, SQ, question=question)
        r["answer"] = {"text": answer}
        return r

    tqa = [
        tq("1", "접두사 문장 " + s1 + " 접미사 문장", answer="정답은 " + a1 + " 입니다"),
        tq("2", "시작 " + " ".join(wd("x2", 2)) + " " + e_b + " " + " ".join(wd("y2", 2))),
        tq("3", "시작 " + " ".join(wd("x3", 2)) + " " + e_b[:11] + "힣 " + " ".join(wd("y3", 2))),
        tq("4", f"{w3[0]} {w3[1]} {w3[2]} {w3[3]} {w3[4]} 에 관한 질문"),
        tq("5", "quarterly revenue growth analysis report 에 관한 질문"),
        tq("6", "문장 " + c5 + " 끝"),
        tq("7", frame + " " + " ".join(wd("t7", 5))),
        tq(
            "8", f"{w11[0]} {w11[1]} {w11[2]}를"
        ),  # 줄기에 조사만 붙음 — 가장 긴 일치는 하한(12)에 못 미치고 5-그램 Jaccard 가 문턱 이상
        tq("9", "전혀 관계 없는 질문 " + " ".join(wd("t9", 6))),
    ]
    t1 = w.text(S1, canon)
    t2 = w.text(S2, proc)
    qa_art = w.qa(SQ, tqa)
    eq = w.qa("evalsrc", evs, name="eval-qa", rights=_rights(train="deny"))
    reg = w.registry([("text", t1), ("text", t2), ("qa", qa_art)], [S1, S2, SQ], [])
    ereg = w.registry(
        [("qa", eq)],
        ["evalsrc"],
        [L.W.unit("record", "evalsrc", e["id"], reason="eval_source") for e in evs],
        name="reg-eval",
    )
    cleans = []
    for src, t, ed in ((S1, t1, "canonical"), (S2, t2, "processed")):
        r = w.sample_then_full(
            "clean", w.clean_params({"edition": ed}, text=t, registry=reg), f"{src}-clean", tag=src
        )
        if r.rc != 0:
            return r, info
        cleans.append(r.dir)
    rules = {
        S1: {"edition": "canonical"},
        S2: {"edition": "processed"},
        SQ: {"edition": "processed"},
    }
    kw: dict[str, Any] = {}
    if eval_overlap is not None:
        kw["eval_overlap"] = eval_overlap
    if log_level:
        kw["log_level"] = log_level
    cp = w.cross_params(
        rules, cleans=cleans, qa=[qa_art], registry=reg, registry_eval=ereg, eval_qa=[eq], **kw
    )
    info["eq"] = eq
    info["tqa"] = {x["id"]: x for x in tqa}
    info["docs"] = {d["id"]: d["text"] for d in canon + proc}
    return w.sample_then_full("cross", cp, "clean-marks"), info


def _nw(s: str) -> str:
    return re.sub(r"[\W_]+", "", _ud.normalize("NFC", s).lower())


def _all_text(*roots: Path, extra: tuple[str, ...] = ()) -> list[tuple[str, str]]:
    """산출 디렉터리·실행 자리의 모든 파일 글(.zst 는 풀어서) — (이름, 정규화 글)."""
    import io

    import zstandard

    out = []
    for root in roots:
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            data = p.read_bytes()
            if p.suffix == ".zst":
                data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
            out.append(
                (p.relative_to(root).as_posix(), _nw(data.decode("utf-8", errors="replace")))
            )
    for i, e in enumerate(extra):
        out.append((f"(프로세스 출력 {i})", _nw(e)))
    return out


def eval_windows(info: dict[str, Any]) -> list[str]:
    """평가 쪽 글(줄기·보기·지문)의 정규화 글을 겹치지 않는 20자 창으로 자름(계약 §17.7 ★ 4)."""
    wins = []
    for it in info["items"].values():
        segs = [
            it["prompt"]["question"],
            *[o["text"] for o in it["prompt"]["options"]],
            *[e["text"] for e in it["evidence"]],
        ]
        for sgm in segs:
            n = _nw(sgm)
            wins += [n[i : i + 20] for i in range(0, len(n) - 19, 20)]
    return wins


@check("cross_eval")
def cross_eval(tmp: Path) -> list[str]:
    import hashlib

    w = L.W2(tmp)
    rx, info = eval_world(w, log_level="debug")
    if rx.rc != 0:
        return [
            f"실행 실패: rc {rx.rc} {rx.items()} {(rx.st or {}).get('message', '')[:200]} {rx.err[-200:]}"
        ]
    mk = read_marks(rx)
    T = info["texts"]
    probs: list[str] = []

    def ev(doc: str) -> dict[str, Any] | None:
        return (mk.get(doc) or {}).get("eval")

    def ref(i: str) -> str:
        return hashlib.sha256(f"record:qa:evalsrc:{i}".encode()).hexdigest()[:12]

    want = {
        "qa:pqa:1": ("item_answer", ref("1")),  # 줄기 + 정답이 같은 기록에
        "qa:pqa:2": ("item", ref("2")),  # 하한(12자) 길이 일치 = 적중
        "qa:pqa:4": ("item", ref("3")),  # 문장부호만 다른 줄기 — 정규화 뒤 하한 이상
        "qa:pqa:5": ("item", ref("4")),  # 대소문자만 다른 영문 줄기
        "qa:pqa:6": ("item", ref("5")),  # 줄기에 정본 원천 인용이 있어도 item
        "qa:pqa:8": ("item", ref("11")),  # 조사만 붙인 짧은 줄기: Jaccard ≥ 문턱
    }
    for doc, (kind, r) in want.items():
        e = ev(doc)
        if not e or e.get("kind") != kind or r not in e.get("eval_refs", []):
            probs.append(f"{doc}: {e} ≠ {kind}/{r}")
    for doc in ("qa:pqa:3", "qa:pqa:7", "qa:pqa:9"):
        if ev(doc):
            probs.append(
                f"{doc}: 하한보다 한 글자 짧은 일치/질문 틀만 같은 기록에 표시가 붙음: {ev(doc)}"
            )
    # D2-0370: 정본 문서 자체의 줄기는 인용(표시 없음). D2-0421: 비정본 문서의 줄기도 정본 문서가 통째 포함한 구간이면 인용(표시 없음) —
    # 정본 밖 줄기의 item 유지·QA 기록 줄기 item 은 단위 시험(test_cross_stem_citation.py)과 위 qa:pqa:6(QA 는 인용 예외 없음)이 지킨다.
    # 문서에는 QA Jaccard fallback이 없어 줄기 규칙 변이를 확실히 검출한다.
    if ev("prec:9"):
        probs.append(f"정본 문서의 줄기 인용에 표시가 붙음: {ev('prec:9')}")
    if ev("judg:stem"):
        probs.append(f"정본이 통째 포함한 비정본 문서의 줄기 겹침에 표시가 붙음: {ev('judg:stem')}")
    # 줄기 좌표: 학습 질문의 원래 글에서 잘라 보면 평가 줄기(정규화 같음)
    q2 = info["tqa"]["qa:pqa:2"]["prompt"]["question"]
    for sp in ev("qa:pqa:2")["spans"] if ev("qa:pqa:2") else []:
        if _nw(q2[sp["start"] : sp["end"]]) != _nw(T["e_b"]) or sp["field"] != "prompt.question":
            probs.append(f"item 좌표가 원래 글과 어긋남: {sp} → {q2[sp['start'] : sp['end']]!r}")
    # 지문만 → passage, 학습 좌표 = 원래 글 좌표
    e = ev("judg:p")
    txt = info["docs"]["judg:p"]
    if (
        not e
        or e["kind"] != "passage"
        or not e["spans"]
        or _nw(txt[e["spans"][0]["start"] : e["spans"][0]["end"]]) != _nw(T["p6"])
    ):
        probs.append(f"지문만 겹침(passage·학습 좌표): {e}")
    # 긴 고유 비정본 지문도 길이만으로 citation으로 면제하지 않는다.
    if (ev("judg:long") or {}).get("kind") != "passage":
        probs.append(f"비정본 긴 고유 지문이 passage 아님: {ev('judg:long')}")
    # 학습 문서 over+1 개 → citation(표시 없음), over 개 → passage
    n_over = T["over"]
    if any(ev(f"judg:c{i:02d}") for i in range(n_over + 1)):
        probs.append(
            f"학습 문서 {n_over + 1} 개에 나오는 지문 구간에 표시가 붙음(citation 이어야 함)"
        )
    if not all((ev(f"judg:d{i:02d}") or {}).get("kind") == "passage" for i in range(n_over)):
        probs.append(f"학습 문서 {n_over} 개에 나오는 지문 구간이 passage 가 아님")
    # 정본 원천 인용(지문) → 표시 없이 셈
    if ev("prec:8"):
        probs.append(f"정본 원천 문서의 지문 인용에 표시가 붙음: {ev('prec:8')}")
    sp = rx.measures()["prep.eval_overlap_spans"]
    if (
        sp["citation_80_plus"] < 1
        or sp["citation_under_80"] < n_over + 2
        or sp["passage"] != n_over + 2
    ):
        probs.append(f"eval_overlap_spans {sp}")
    rec = rx.measures()["prep.eval_overlap_records"]
    if rec["item_answer"] != 1 or rec["item"] != 5:
        probs.append(f"eval_overlap_records {rec}")
    # 기출 글 0: 평가 쪽 글의 20자 창이 산출 디렉터리·실행 자리·프로세스 출력 어디에도 없음(debug 로그 포함)
    texts = _all_text(rx.dir, rx.run_dir, extra=(rx.err, rx.stdout))
    wins = eval_windows(info)
    assert len(wins) >= 10
    for name, t in texts:
        hit = [x for x in wins if x in t]
        if hit:
            probs.append(f"평가 쪽 글이 {name} 에 있음({len(hit)} 창)")
    return probs


@check("cross_eval_null")
def cross_eval_null(tmp: Path) -> list[str]:
    """stem_jaccard_min = null 이면 조사만 붙인 줄기는 재기만 하고 표시하지 않음(분포는 measure)."""
    import prep_v2_world as W

    w = L.W2(tmp)
    eo = {**W.cfg("eval_overlap"), "stem_jaccard_min": None}
    rx, _info = eval_world(w, eval_overlap=eo)
    if rx.rc != 0:
        return [f"실행 실패: {rx.items()} {(rx.st or {}).get('message', '')[:200]}"]
    probs = []
    if (read_marks(rx).get("qa:pqa:8") or {}).get("eval"):
        probs.append("stem_jaccard_min = null 인데 조사만 붙인 줄기에 표시가 붙음")
    dist = rx.measures().get("prep.eval_overlap_stem_jaccard")
    if not dist or "quartiles" not in dist:
        probs.append("null 일 때도 줄기 Jaccard 분포를 measure 에 남겨야 함")
    return probs


# ───────────────────────── PR-40·49·50·58 학습 QA 위생·라벨러 지시·평가 목록 가르기(cross) ─────────────────────────


def qa_world(
    w: L.W2, *, rules: dict[str, Any] | None = None, **cross_over: Any
) -> tuple[L.Res, dict[str, Any]]:
    import prep_v2_world as W

    S1 = "canon"
    ctx: dict[str, Any] = {}
    t1 = w.text(S1, [W.text_doc("prec:1", "정본 판결 문서 " + " ".join(words("qc", 40)) + ".", S1)])

    def rec(
        src: str,
        i: str,
        question: str,
        *,
        instruction: str | None = None,
        evidence: str | None = None,
    ) -> dict[str, Any]:
        r = qa_rec(i, src, question=question)
        r["prompt"]["instruction"] = instruction
        if evidence:
            r["evidence"] = [{"text": evidence}]
        return r

    q_dirty = "가�나 <div>x</div> ■ 다 <NAME> 라"
    civil = [
        rec("civil", "1", q_dirty, instruction="질의응답을 작성할 때 다음을 지키시오"),
        rec("civil", "2", "깨끗한 질문 문장입니다", evidence="```\n탭\t안 코드\n```"),
    ]
    crim = [rec("crim", "1", "깨끗한 질문 문장입니다 둘", instruction="세 어절 이상으로 답하시오")]
    mq = [rec("mq", "1", "식 $˜x$ 를 구하라 문장")]
    pq = [rec("pq", "1", "식 $˜x$ 를 구하라 문장")]
    arts = {
        "civil": w.qa("civil", civil),
        "crim": w.qa("crim", crim),
        "mq": w.qa("mq", mq),
        "pq": w.qa("pq", pq),
    }
    eq = w.qa(
        "evalsrc",
        [eval_item("1", "평가 줄기 " + " ".join(words("evq", 6)))],
        name="eval-qa",
        rights=_rights(train="deny"),
    )
    reg = w.registry([("text", t1), *[("qa", a) for a in arts.values()]], [S1, *arts], [])
    ereg = w.registry(
        [("qa", eq)],
        ["evalsrc"],
        [L.W.unit("record", "evalsrc", "qa:evalsrc:1", reason="eval_source")],
        name="reg-eval",
    )
    r1 = w.sample_then_full(
        "clean",
        w.clean_params({"edition": "canonical"}, text=t1, registry=reg),
        "canon-clean",
        tag="c",
    )
    if r1.rc != 0:
        return r1, ctx
    rules = rules or {
        S1: {"edition": "canonical"},
        "civil": {"edition": "processed", "labeler_instructions": "mark", "mask_tags": True},
        "crim": {"edition": "processed"},
        "mq": {"math": "latex"},
        "pq": {},
    }
    ctx.update(
        arts=arts, eq=eq, reg=reg, ereg=ereg, clean=r1.dir, rules=rules, q_dirty=q_dirty, t1=t1
    )
    cp = w.cross_params(
        rules,
        cleans=[r1.dir],
        qa=list(arts.values()),
        registry=reg,
        registry_eval=ereg,
        eval_qa=[eq],
        **cross_over,
    )
    ctx["cp"] = cp
    return w.sample_then_full("cross", cp, "clean-marks"), ctx


def _dir_hash(d: Path) -> str:
    h = _hl.sha256()
    for p in sorted(d.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(d).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


@check("cross_qa")
def cross_qa(tmp: Path) -> list[str]:
    w = L.W2(tmp)
    probs: list[str] = []
    rx, ctx = qa_world(w)
    if rx.rc != 0:
        return [f"실행 실패: rc {rx.rc} {rx.items()} {(rx.st or {}).get('message', '')[:300]}"]
    before = {k: _dir_hash(a) for k, a in ctx["arts"].items()}
    mk = read_marks(rx)
    c1 = mk.get("qa:civil:1") or {}
    if set(c1.get("flags", [])) != {"hygiene_fail", "mask_tag", "labeler_instruction"} or c1.get(
        "hygiene"
    ) != {"char": 1, "markup": 2, "symbol": 1}:
        probs.append(
            f"qa:civil:1 → {c1.get('flags')} {c1.get('hygiene')} (기대: 위생 실패 + 가림 표지 + 라벨러 지시, 칸별 {{char 1, markup 2, symbol 1}})"
        )
    if "qa:civil:2" in mk:
        probs.append(f"코드 울타리 안 탭/깨끗한 기록에 표시가 붙음: {mk['qa:civil:2']}")
    if "qa:crim:1" in mk:
        probs.append(f"선언 없는 원천(형사)의 「N어절 이상」 지시에 표시가 붙음: {mk['qa:crim:1']}")
    if "qa:mq:1" in mk:
        probs.append(f"math 원천의 수식 구간 안 ˜ 가 위생 실패로 잡힘: {mk['qa:mq:1']}")
    p1 = mk.get("qa:pq:1") or {}
    if p1.get("flags") != ["hygiene_fail"] or p1.get("hygiene") != {"symbol": 1}:
        probs.append(f"선언 없는 원천의 같은 글은 symbol 1 로 hygiene_fail 이어야 함: {p1}")
    m = rx.measures()
    qh = m["prep.qa_hygiene_records"]
    if (
        qh.get("hygiene_fail") != 2
        or qh.get("mask_tag") != 1
        or m["prep.labeler_instruction_records"] != 1
    ):
        probs.append(f"qa_hygiene_records {qh} · labeler {m['prep.labeler_instruction_records']}")
    head = json.loads((rx.dir / "marks.json").read_text(encoding="utf-8"))
    ins = {x["role"] for x in head["inputs"]}
    if not {"qa", "clean", "registry"} <= ins:
        probs.append(f"marks.json.inputs 에 입력이 다 적히지 않음: {ins}")
    qa_inputs = [x for x in head["inputs"] if x["role"] == "qa"]
    if len(qa_inputs) != 4:
        probs.append(f"표시 겹이 학습 쪽 qa 전부(4)를 덮지 않음: {len(qa_inputs)}")
    # qa 산출 바이트는 그대로(정제는 qa 를 쓰지 않음)
    after = {k: _dir_hash(a) for k, a in ctx["arts"].items()}
    if before != after:
        probs.append("cross 가 qa 산출물을 고침")
    return probs


@check("cross_inputs")
def cross_inputs(tmp: Path) -> list[str]:
    """PR-50(cross 쪽)·PR-58·PR-41(cross)·qa 학습 쪽 권리: cross 시작 전 검사."""
    probs: list[str] = []
    w = L.W2(tmp)
    rx, ctx = qa_world(w)
    if rx.rc != 0:
        return [f"실행 실패: {rx.items()}"]
    cp0, arts = ctx["cp"], ctx["arts"]

    def run(label: str, params: dict[str, Any], want_err: str, want_item: str) -> None:
        r = w.sample("cross", params, f"x-{label}")
        if (
            r.rc != 2
            or (want_err and (r.st or {}).get("error_type") != want_err)
            or want_item not in r.items()
        ):
            probs.append(
                f"{label}: rc {r.rc} {(r.st or {}).get('error_type')} {sorted(r.items())} (기대 {want_err}/{want_item})"
            )

    # 연구용 목록 자리에 평가 목록을 / 평가 목록 자리에 연구용 목록을
    run(
        "평가 목록이 registry 자리",
        {**cp0, "registry": w.put(ctx["ereg"], "art://pbench/e@a")},
        "input_invalid",
        "inputs.registry_study",
    )
    run(
        "연구용 목록이 registry_eval 자리",
        {**cp0, "registry_eval": w.put(ctx["reg"], "art://pbench/r@a")},
        "input_invalid",
        "inputs.eval_list",
    )
    # eval_qa 가 목록의 qa 와 다름
    run(
        "eval_qa 어긋남",
        {**cp0, "eval_qa": [w.put(arts["civil"], "art://ingest/c@a")]},
        "input_invalid",
        "inputs.eval_qa_matches_list",
    )
    # 평가 전용 qa(train deny)가 학습 쪽에 섞임
    run(
        "학습 쪽 qa 에 평가 전용 qa",
        {**cp0, "qa": [*cp0["qa"], w.put(ctx["eq"], "art://ingest/e@a")]},
        "",
        "inputs.qa_train_side",
    )
    # 학습 qa 원천의 항목이 source_rules 에 없음 → source_rule_invalid, 빈 {} 는 통과
    rules = {k: v for k, v in ctx["rules"].items() if k != "pq"}
    run(
        "qa 원천 항목 없음",
        {**cp0, "source_rules": rules},
        "source_rule_invalid",
        "inputs.source_rule_declared",
    )
    r_ok = w.sample("cross", cp0, "x-ok")
    if r_ok.rc != 0:
        probs.append(f"qa 원천의 빈 {{}} 항목(edition 없음)이 거부됨: {r_ok.items()}")
    # 대응표를 고친 뒤 해시를 안 고침 → cross 도 table_file_invalid
    p = w.env.tdir / "char_map.tsv"
    p.write_text(p.read_text(encoding="utf-8") + "# 고침\n", encoding="utf-8")
    run("대응표 해시 불일치(cross)", cp0, "table_file_invalid", "inputs.tables_digest")
    return probs


@check("cross_surrogate_compare")
def cross_surrogate_compare(tmp: Path) -> list[str]:
    """PR-48 끝: 같은 원문을 담은 두 원천 문서(가림 표지에 들어간 가상 이름만 다름)가 cross 에서 정확 중복으로 묶인다(비교 글은 바꾼 자리를 되돌림)."""
    import prep_v2_world as W

    w = L.W2(tmp)
    body = (
        "상담 내용 <NAME> 고객님이 <MOBILE_NUMBER> 로 연락하여 "
        + " ".join(words("cmp", 30))
        + " 를 문의함."
    )
    s1, s2 = "srca", "srcb"
    t1 = w.text(s1, [W.text_doc("a:1", body, s1)])
    t2 = w.text(s2, [W.text_doc("b:1", body, s2)])
    canon = w.text(
        "canon", [W.text_doc("prec:1", "정본 판결 " + " ".join(words("cp", 40)) + ".", "canon")]
    )
    eq = w.qa(
        "evalsrc",
        [eval_item("1", "평가 줄기 " + " ".join(words("evc", 6)))],
        name="eval-qa",
        rights=_rights(train="deny"),
    )
    reg = w.registry([("text", t1), ("text", t2), ("text", canon)], [s1, s2, "canon"], [])
    ereg = w.registry(
        [("qa", eq)],
        ["evalsrc"],
        [L.W.unit("record", "evalsrc", "qa:evalsrc:1", reason="eval_source")],
        name="reg-eval",
    )
    cleans = []
    for src, t, ed in ((s1, t1, "processed"), (s2, t2, "processed"), ("canon", canon, "canonical")):
        r = w.sample_then_full(
            "clean",
            w.clean_params({"edition": ed, "mask_tags": True}, text=t, registry=reg),
            f"{src}-clean",
            tag=src,
        )
        if r.rc != 0:
            return [f"clean 실패({src}): {r.items()} {(r.st or {}).get('message', '')[:200]}"]
        cleans.append(r.dir)
    out = [L.read_docs(d) for d in cleans]
    if out[0]["a:1"]["text"] == out[1]["b:1"]["text"]:
        return ["시험 전제 어긋남 — 두 원천의 가상 이름이 같아 비교 글 변환을 시험할 수 없음"]
    rules = {
        s1: {"edition": "processed", "mask_tags": True},
        s2: {"edition": "processed", "mask_tags": True},
        "canon": {"edition": "canonical", "mask_tags": True},
    }
    cp = w.cross_params(rules, cleans=cleans, registry=reg, registry_eval=ereg, eval_qa=[eq])
    rx = w.sample_then_full("cross", cp, "clean-marks")
    if rx.rc != 0:
        return [f"cross 실패: {rx.items()} {(rx.st or {}).get('message', '')[:200]}"]
    mk = read_marks(rx)
    d1, d2 = (mk.get("a:1") or {}).get("dup") or {}, (mk.get("b:1") or {}).get("dup") or {}
    if (
        d1.get("kind") != "exact"
        or d2.get("kind") != "exact"
        or d1.get("rep_id") != d2.get("rep_id")
        or d1.get("cluster") != d2.get("cluster")
    ):
        return [f"가상 값만 다른 두 사본이 정확 중복으로 묶이지 않음: {d1} {d2}"]
    return []


# ───────────────────────── PR-55 엔터티 그대로 둠 · PR-56 가림 표지 keep ─────────────────────────


@check("pr55")
def pr55(tmp: Path) -> list[str]:
    probs: list[str] = []
    env = Env(tmp / "ok")  # 고정 entity_keep = c, agr
    run = env.build()
    text = "옛 인쇄 &c; 와 &agr; 그리고 끝"
    o = env.proc(run, text)
    if (
        o.rec["text"] != text
        or o.gate.chars.get("markup")
        or o.st["entities_kept.c"] != 1
        or o.st["entities_kept.agr"] != 1
    ):
        probs.append(
            f"entity_keep 이름: {o.rec['text']!r} gate {dict(o.gate.chars)} kept {[(k, v) for k, v in o.st.items() if k.startswith('entities_kept')]}"
        )
    o = env.proc(run, "알 수 없는 &zzz; 꼴")
    if o.rec["text"] != "알 수 없는 &zzz; 꼴" or o.gate.chars.get("markup") != 1:
        probs.append(
            f"표에 없는 &zzz; 는 그대로 두되 게이트 markup 이 멈춰야 함: gate {dict(o.gate.chars)}"
        )
    fenced = "```\n&c; 코드 안\n```"
    if env.proc(run, fenced).st["entities_kept.c"]:
        probs.append("코드 울타리 안 엔터티를 셈")
    # 표 형식: HTML5 이름·숫자 엔터티 꼴·중복 → table_file_invalid
    for label, extra in (
        ("HTML5 이름 amp", "amp\t시험\n"),
        ("숫자 엔터티", "&#65;\t시험\n"),
        ("중복 줄", "c\t시험 중복\n"),
    ):
        e = Env(tmp / label.replace(" ", "_"))
        p = e.tdir / "entity_keep.tsv"
        p.write_text(p.read_text(encoding="utf-8") + extra, encoding="utf-8")
        f = [x for x in e.table_findings() if x.error == "table_file_invalid"]
        if not f or "entity_keep" not in " ".join(x.message for x in f):
            probs.append(f"entity_keep {label} 를 table_file_invalid 로 거부하지 않음")
    return probs


KEEP_ROWS = "IMF\tkeep\t\t시험 — 가림 표지가 아니라 원천 글\nOECD\tkeep\t\t시험 — 가림 표지가 아니라 원천 글\n"


@check("pr56")
def pr56(tmp: Path) -> list[str]:
    probs: list[str] = []
    env = Env(tmp / "a")
    p = env.tdir / "mask_tag_map.tsv"
    p.write_text(p.read_text(encoding="utf-8") + KEEP_ROWS, encoding="utf-8")
    run = env.build(RULE_MASK)
    text = "회원국 <OECD> 와 <IMF> 보고서 <NAME> 확인"
    o = env.proc(run, text)
    kept = o.rec["text"]
    if "<OECD>" not in kept or "<IMF>" not in kept or "<NAME>" in kept:
        probs.append(f"keep 표지는 꺾쇠까지 그대로, 가림 표지는 바뀜: {kept!r}")
    if len(o.attrs.get("surrogate", [])) != 1:
        probs.append(f"keep 표지에 surrogate 속성이 붙음/이름 표시 수: {o.attrs}")
    if (
        o.gate.chars.get("mask")
        or o.st["mask_tag_items.OECD"] != 1
        or o.st["mask_tag_items.IMF"] != 1
    ):
        probs.append(
            f"keep 표지: gate mask {dict(o.gate.chars)} items {[(k, v) for k, v in o.st.items() if k.startswith('mask_tag_items')]}"
        )
    o = env.proc(run, "알 수 없는 <FOO> 표지")
    if o.gate.chars.get("mask") != 1 or "<FOO>" not in o.rec["text"]:
        probs.append(f"표에 없는 <FOO> 는 멈춰야 함: gate {dict(o.gate.chars)}")
    # keep 줄에 form 을 적으면 table_file_invalid
    e2 = Env(tmp / "b")
    p2 = e2.tdir / "mask_tag_map.tsv"
    p2.write_text(
        p2.read_text(encoding="utf-8") + "BADKEEP\tkeep\tregion\t시험\n", encoding="utf-8"
    )
    f = [x for x in e2.table_findings() if x.error == "table_file_invalid"]
    if not f:
        probs.append("keep 줄에 form 을 적었는데 거부하지 않음")
    return probs


@check("pr56_cross")
def pr56_cross(tmp: Path) -> list[str]:
    import prep_v2_world as W

    w = L.W2(tmp)
    p = w.env.tdir / "mask_tag_map.tsv"
    p.write_text(p.read_text(encoding="utf-8") + KEEP_ROWS, encoding="utf-8")
    S1, SQ = "canon", "civil"
    t1 = w.text(S1, [W.text_doc("prec:1", "정본 판결 문서 " + " ".join(words("kc", 30)) + ".", S1)])
    r1 = qa_rec("1", SQ, question="회원국 <OECD> 보고서 질문 문장")
    r2 = qa_rec("2", SQ, question="회원국 <NAME> 보고서 질문 문장")
    qa = w.qa(SQ, [r1, r2])
    eq = w.qa(
        "evalsrc",
        [eval_item("1", "평가 줄기 " + " ".join(words("evk", 6)))],
        name="eval-qa",
        rights=_rights(train="deny"),
    )
    reg = w.registry([("text", t1), ("qa", qa)], [S1, SQ], [])
    ereg = w.registry(
        [("qa", eq)],
        ["evalsrc"],
        [L.W.unit("record", "evalsrc", "qa:evalsrc:1", reason="eval_source")],
        name="reg-eval",
    )
    r = w.sample_then_full(
        "clean",
        w.clean_params({"edition": "canonical"}, text=t1, registry=reg),
        "canon-clean",
        tag="c",
    )
    if r.rc != 0:
        return [f"clean 실패 {r.items()}"]
    rules = {S1: {"edition": "canonical"}, SQ: {"edition": "processed", "mask_tags": True}}
    cp = w.cross_params(
        rules, cleans=[r.dir], qa=[qa], registry=reg, registry_eval=ereg, eval_qa=[eq]
    )
    rx = w.sample_then_full("cross", cp, "clean-marks")
    if rx.rc != 0:
        return [f"cross 실패 {rx.items()}"]
    mk = read_marks(rx)
    probs = []
    if "qa:civil:1" in mk:
        probs.append(f"keep 표지가 든 기록에 표시가 붙음: {mk['qa:civil:1']}")
    if "mask_tag" not in (mk.get("qa:civil:2") or {}).get("flags", []):
        probs.append("가림 표지(<NAME>)가 든 기록에 mask_tag 가 없음")
    return probs


# ───────────────────────── PR-57 빈 본문은 내보내지 않음 ─────────────────────────


@check("pr57")
def pr57(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    empty_in = W.md_doc("x/empty.pdf", [])
    empty_in["md"] = ""
    empty_in["page_map"] = []
    empty_in["blocks"] = []
    empty_in["triage"] = {"flags": ["ocr_only"], "exclude_reason": "ocr_only"}
    empty_in["quality"] = {"body_chars": 0}
    tags_only = W.md_doc("x/tags.pdf", [{"text": "<br><br><p></p>"}])
    normal = W.md_doc("x/normal.pdf", [{"text": "정상 문서의 본문 문장입니다 충분히 깁니다."}])
    w = L.W2(tmp)
    m = w.md(S, [empty_in, tags_only, normal])
    reg = w.registry([("md", m)], [S])
    r = w.sample_then_full(
        "clean", w.clean_params({"edition": "processed"}, md=m, registry=reg), "md-clean"
    )
    if r.rc != 0:
        return [f"실행 실패: rc {r.rc} {r.items()} {(r.st or {}).get('message', '')[:240]}"]
    out = L.read_docs(r.dir)
    if list(out) != ["md:x/normal.pdf"] or not all(d["text"].strip() for d in out.values()):
        probs.append(f"출력 문서: {list(out)}")
    me = r.measures()
    led = me["prep.ledger"]
    if (led["in"], led["created"], led["out"]) != (3, 0, 1) or led["dropped"] != {
        "empty_input_body": 1,
        "empty_body_after_clean": 1,
        "hygiene_gate_failed": 0,
    }:
        probs.append(f"장부: {led}")
    if led["in"] + led["created"] != led["out"] + sum(led["dropped"].values()):
        probs.append("장부가 in + created = out + Σ dropped 를 만족하지 않음")
    fl = me["prep.flow_docs"]
    if fl["dropped"] != 2 or fl["out"] != 1:
        probs.append(f"flow_docs {fl}")
    lines = [
        json.loads(x)
        for x in (r.dir / "logs/dropped_docs.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    want = [
        {"id": "md:x/empty.pdf", "reason": "empty_input_body", "input_reason": "ocr_only"},
        {"id": "md:x/tags.pdf", "reason": "empty_body_after_clean", "input_reason": None},
    ]
    if lines != want:
        probs.append(f"logs/dropped_docs.jsonl: {lines}")
    return probs


# ───────────────────────── PR-60 MinHash 칸 수 = bands × rows ─────────────────────────


@check("pr60")
def pr60(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    nd = {**W.cfg("near_dup"), "bands": 25, "rows": 8}
    ids = []
    for tag in (
        "a",
        "b",
    ):  # 두 번(다른 임시 루트) 돌려 같은 산출 — 조각 수 < 칸 수인 짧은 글 쌍도 서명이 결정적
        w = L.W2(tmp / tag)
        rx, info = dup_world(w, near_dup=nd)
        if rx.rc != 0:
            return [f"실행 실패({tag}): {rx.items()} {(rx.st or {}).get('message', '')[:200]}"]
        ids.append(json.loads((rx.dir / "manifest.json").read_text())["content_id"])
        rules = json.loads((rx.dir / "marks.json").read_text(encoding="utf-8"))["rules"]["near_dup"]
        if tag == "a":
            if (
                rules.get("signature") != "oph-rot-1"
                or rules.get("slots") != 200
                or rules.get("shingle_hash") != "crc32"
            ):
                probs.append(f"규칙 기록(서명 방식·칸 수·조각 해시): {rules}")
            want_p = 1 - (1 - 0.8**8) ** 25
            if abs(rules.get("exact_threshold_candidate_prob", -1) - want_p) > 1e-3:
                probs.append(
                    f"문턱 쌍 후보 확률 {rules.get('exact_threshold_candidate_prob')} ≠ 1-(1-0.8^8)^25 = {want_p:.4f}"
                )
            mk = read_marks(rx)
            d2 = (mk.get("judg:2") or {}).get("dup") or {}
            if d2.get("kind") != "near" or d2.get("rep_id") != "prec:1":
                probs.append(
                    f"bands=25 rows=8 에서 근접 중복 쌍(J={info['hi_j']:.2f})이 후보로 잡히지 않음: {d2}"
                )
            pairs = rx.measures()["prep.near_dup_pairs"]
            if (
                pairs["candidate"] > 20
            ):  # 문서 14 개 → 가능한 쌍 91. 칸 수가 모자라 뒤쪽 밴드가 비면 모든 쌍이 후보가 됨
                probs.append(
                    f"후보 쌍이 너무 많음({pairs['candidate']}) — 뒤쪽 밴드가 빈 서명 칸을 공유하나"
                )
    if ids[0] != ids[1]:
        probs.append("같은 입력·설정 두 번의 content_id 가 다름(서명이 결정적이지 않음)")
    # 칸 수 인자 그대로 길이가 나옴(독립 점검: 조각이 칸보다 적은 짧은 글도 같은 길이·같은 값)
    from pmodel_prep import dedup as DD

    hs = {i * 2654435761 % (1 << 32) for i in range(1, 30)}
    for slots in (7, 160, 200, 256):
        s1, s2 = DD.oph_signature(hs, slots), DD.oph_signature(set(hs), slots)
        if s1 is None or len(s1) != slots or s1 != s2:
            probs.append(f"oph_signature(slots={slots}) 길이/결정성")
    return probs


@check("pr28_exclude")
def pr28_exclude(tmp: Path) -> list[str]:
    import prep_v2_world as W

    probs: list[str] = []
    S = "synth"
    docs = [
        W.md_doc("x/a.pdf", [{"text": "첫 문서의 본문 문장입니다 충분히 깁니다."}]),
        W.md_doc("x/b.pdf", [{"text": "둘째 문서의 본문 문장입니다 충분히 깁니다."}]),
    ]
    w = L.W2(tmp)
    m = w.md(S, docs)
    reg = w.registry([("md", m)], [S])
    rule = {
        "edition": "processed",
        "exclude_docs": [{"id": "md:x/a.pdf", "reason": "conversion_loss"}],
    }
    r = w.sample_then_full("clean", w.clean_params(rule, md=m, registry=reg), "ex-clean")
    if r.rc != 0:
        return [f"실행 실패: {r.items()}"]
    out = L.read_docs(r.dir)
    if (
        out["md:x/a.pdf"]["labels"]["exclude_reason"] != "conversion_loss"
        or "첫 문서" not in out["md:x/a.pdf"]["text"]
    ):
        probs.append("지정 제외 문서: 제외 사유 conversion_loss + 본문은 남아야 함")
    if out["md:x/b.pdf"]["labels"]["exclude_reason"] is not None:
        probs.append("지정하지 않은 문서에 제외 표시")
    bad = {
        "edition": "processed",
        "exclude_docs": [{"id": "md:x/zzz.pdf", "reason": "conversion_loss"}],
    }
    r2 = w.sample("clean", w.clean_params(bad, md=m, registry=reg), "ex-bad")
    if (
        r2.rc != 2
        or (r2.st or {}).get("error_type") != "source_rule_invalid"
        or "inputs.exclude_docs_present" not in r2.items()
    ):
        probs.append(f"없는 id: rc {r2.rc} {(r2.st or {}).get('error_type')} {r2.items()}")
    return probs


# ───────────────────────── 세종 단층 줄(D2-0331 ②, prep.md §17.3.4 「주소」) ─────────────────────────


@check("region_single")
def region_single(tmp: Path) -> list[str]:
    probs: list[str] = []
    env = Env(tmp / "a")
    env.edit_table(
        "surrogate_regions.tsv",
        "sido\tsigungu\tbasis\n서울특별시\t종로구\t시험\n세종특별자치시\t\t시험 — 시·군·구 없는 단층 시·도\n",
    )
    run = env.build(RULE_MASK)
    regions = [
        "서울특별시 종로구",
        "세종특별자치시",
    ]  # 표 줄 순서 그대로: 시·도 + 공백 + 시·군·구, 빈 칸 줄은 시·도 이름만(뒤 공백 없음)
    seen = set()
    for i in range(40):
        doc = f"r{i}"
        want = regions[ORACLE.Stream("synth", doc, "ADDRESS/region:ADDRESS").q() % len(regions)]
        got = env.proc(run, "앞 <ADDRESS>에서 뒤", doc).rec["text"]
        if (
            got != f"앞 {want}에서 뒤"
        ):  # 바로 뒤 글자가 붙어 있어야 뒤 공백이 없음이 보임(공백 정리가 겹친 공백을 지우므로)
            probs.append(f"{doc}: {got!r} ≠ {'앞 ' + want + '에서 뒤'!r}")
            break
        seen.add(want)
    if seen != set(regions):
        probs.append(f"40 문서에 두 줄이 모두 나오지 않음: {seen}")
    # 빈 칸 줄의 시·도에 다른 줄이 있으면 table_file_invalid
    for label, body in (
        (
            "세종에 다른 줄",
            "sido\tsigungu\tbasis\n세종특별자치시\t\t시험\n세종특별자치시\t가\t시험\n",
        ),
        (
            "빈 칸 줄 두 번",
            "sido\tsigungu\tbasis\n세종특별자치시\t\t시험\n세종특별자치시\t\t시험\n",
        ),
    ):
        e = Env(tmp / label.replace(" ", "_"))
        e.edit_table("surrogate_regions.tsv", body)
        f = [x for x in e.table_findings() if x.error == "table_file_invalid"]
        if not f or "surrogate_regions" not in " ".join(x.message for x in f):
            probs.append(f"{label}: table_file_invalid 로 거부하지 않음")
    # 저장소 표: 세종은 한 줄(빈 칸), 시·도 17, 기준일 표(2023-12-31)의 이름 — 줄 수 하한
    rows = read_tsv_rows(L.REPO / "recipes/police/clean_tables/surrogate_regions.tsv")
    sidos = {r["sido"] for r in rows}
    sj = [r for r in rows if r["sido"].startswith("세종")]
    if len(sidos) != 17 or len(sj) != 1 or sj[0]["sigungu"].strip():
        probs.append(f"저장소 표: 시·도 {len(sidos)}(기대 17), 세종 줄 {sj}")
    return probs
