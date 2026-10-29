# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""pdf2md 계약 판 2 시험 도우미(test-engineer — docs/tools/pdf2md.md §10 판 2 행).

판 2 fixture 는 `fixtures/make_pdfs.py` 의 작성기(Doc·글꼴·줄 그리기)를 그대로 쓰되 **이 파일에서** 만든다 — 판 1 의 FULL_SET·
EXPECT.json(빠른 묶음 공용 실행)을 바꾸지 않기 위함. 순수 파이썬·결정적(같은 실행이면 같은 바이트). 문장은 모두 지어냄.

가짜 엔진은 MinerU 의 버릇 가운데 ① 줄을 공백 하나로 이음 ② 사용자 정의 영역 → 「▣OCR▣」 둘만 흉내 낸다. 판 2 시험이 요구하는 엔진 출력
(줄끝 하이픈을 빼고 이어 붙임 · 줄 안 공백을 붙이거나 「0 . 1 8」로 띄움 · 띠 안 머리말을 본문 블록으로 냄 · 제목 type)은 가짜 엔진이 내지
않으므로, 판 1.6 의 방식대로 **엔진 결과 캐시를 바꿔 넣는다**(`run_tampered` — 첫 실행으로 캐시를 채우고 블록을 고친 뒤 빈 출력 자리로 다시 돌림).

줄끝 하이픈 표시: 생성기로 만든다 — pdfium(pypdfium2 5.14.0)은 Type3 글꼴로 그린 「condi-」⏎「tions」의 줄끝 `-` 에 `FPDFText_IsHyphen = 1` 을
붙이고 글자값을 U+0002 로 낸다(2026-10-26 탐침 ㉠, `probe_hyphen()` 이 같은 확인을 시험 안에서 다시 함). 실데이터(KCI 10872722)는 쓰지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pdf2md_te_lib as L

MK = L.MK
RAW = L.RAW
FS = MK.FS
SPACE_GLYPH = (
    MK.SPACE_GLYPH
)  # 작성기의 공백 글리프 자리표시(글리프 폭 0.25em·잉크 없음) — ToUnicode 값은 umap 으로 바꿈

# ── 지어낸 글(판 2) ─────────────────────────────────────────────────────────────────────────────────────

HY_A = ("합성 문단의 영어 낱말 condi-", "tions 는 줄끝에서 나뉜다.")
HY_B = ("두 번째 문단의 낱말 empathy-", "focused 도 줄끝에서 나뉜다.")
HY_U2 = [  # U+0002 공백 글리프로 낱말을 가른 쪽(하이픈 표시 없음 — census §5)
    "이 쪽은 낱말 사이를 제어 글자 공백 글리프로 가른다. 줄끝에는 하이픈이 없다.",
    "둘째 문단도 같은 글리프를 쓴다. 출력에서는 모두 공백이어야 한다.",
]
FILLER = "띄어쓰기없이붙여쓴합성문장으로쪽의글자수를채운다"  # 공백 없는 한 낱말(줄 안 공백 셈에 끼지 않음)
INL_PARTS = (
    ("비율은 측정값이", 0.3),
    ("0.18이다", 0.0),
)  # ⓐ 원문 공백 ⓑ 0.3em 위치 이동(pdfium 생성 공백) ⓒ 붙은 「0.18」
INL_ENGINE = "비율은 측정값이0 . 1 8이다"  # 가짜 엔진 흉내: ⓑ 는 붙이고, ⓐ 는 엔진이 이미 띄움(되살림에 안 셈 — M4), ⓒ 를 띄움
INL_EXPECT = "비율은 측정값이 0.18이다"
LS_WORDS = ("구 분", "항 목")  # 원문 공백으로 한 글자씩 벌린 조판
RSP_KEPT_PARTS = (("비율은 측정값이", 0.3), ("영점일팔이다", 0.0))  # 재추출 대상 쪽의 「남긴 블록」
RSP_KEPT_ENGINE = "비율은측정값이영 점일팔이"  # 붙임 + 가름 없는 자리에 공백 + 끝 글자 「다」를 빠뜨림(→ 「공백만 다름」 불통과 → 남긴 블록)
RSP_KEPT_EXPECT = "비율은 측정값이 영 점일팔이"  # 원문·생성 공백 자리는 공백(D2-0226 ①), 가름 없는 자리의 엔진 공백은 그대로(D2-0223 ②)
BAND_H = "학술지명 제3권 제1호"
BAND_H3 = "학술지명 제3권 제2호"  # 쪽 3 — 숫자만 다름
GUARD_T = "제2장 수사"
REP_H = "합성 표어 하나"


def adv(ch: str) -> float:
    return MK.adv(ch)


def put_chars(d: Any, x: float, y: float, parts: tuple[tuple[str, float], ...]) -> bytes:
    """조각마다 Tj 하나로 그리고 조각 뒤를 위치 이동만으로 띄움. parts = ((글, 뒤 위치 이동 em), …) — 글 안의 " " 는 원문 공백 글자
    (조각 안에 있어야 함 — 공백 글자를 따로 놓으면 pdfium 이 그것을 버리고 생성 공백을 냄 ㉠ 탐침)."""
    c = b""
    for text, gap in parts:
        c += b"BT /K1 %g Tf 1 0 0 1 %g %g Tm %s Tj ET\n" % (FS, round(x, 3), y, d.enc("K1", text))
        x += sum(adv(ch) for ch in text) * FS + gap * FS
    return c


def _exp(**kw: Any) -> dict:
    kw.setdefault("file_class", "text")
    return kw


# ── fixture ─────────────────────────────────────────────────────────────────────────────────────────


def fx_hyphen() -> tuple[bytes, dict]:
    """S-hyphen: 쪽 1 = 줄끝 하이픈으로 나눈 2줄 문단 둘(「condi-」/「tions」, 「empathy-」/「focused」), 쪽 2 = 낱말 사이 U+0002 공백 글리프."""
    d = MK.Doc("v2_hyphen")
    d.font_t3("K1", MK.allchars(*HY_A, *HY_B, *HY_U2, SPACE_GLYPH), umap={SPACE_GLYPH: "\x02"})
    c, y = b"", 780.0
    for para in (HY_A, HY_B):
        for ln in para:
            c += MK.line(d, 56, y, ln)
            y -= MK.LEAD
        y -= MK.PARA_GAP + 20
    d.page(c)
    c, y = b"", 780.0
    plines = []
    for p in HY_U2:
        ls = MK.wrap(p, 300)
        for ln in ls:
            c += MK.line(d, 56, y, ln.replace(" ", SPACE_GLYPH))
            y -= MK.LEAD
        plines.append(ls)
        y -= MK.PARA_GAP + 20
    d.page(c)
    return d.build(), _exp(u2_lines=plines)


def fx_inline() -> tuple[bytes, dict]:
    """S-inline: 띄어쓰기 정상 쪽(재추출 대상 아님) 한 줄에 ⓐ 원문 공백 ⓑ 0.3em 위치 이동 ⓒ 「0.18」. 아래에 공백 없는 채움 줄."""
    d = MK.Doc("v2_inline")
    d.font_t3("K1", MK.allchars(*(t for t, _ in INL_PARTS), FILLER))
    c = put_chars(d, 56, 780, INL_PARTS)
    c += MK.line(d, 56, 700, FILLER)
    d.page(c)
    return d.build(), _exp()


def fx_letterspaced() -> tuple[bytes, dict]:
    """S-letterspaced: 원문 공백으로 한 글자씩 벌린 「구 분」「항 목」(각각 다른 블록) + 공백 없는 채움 줄."""
    d = MK.Doc("v2_letterspaced")
    d.font_t3("K1", MK.allchars(*LS_WORDS, FILLER))
    c = MK.line(d, 56, 780, LS_WORDS[0]) + MK.line(d, 56, 740, LS_WORDS[1])
    c += MK.line(d, 56, 680, FILLER) + MK.line(
        d, 56, 640, FILLER
    )  # 쪽 글자 문턱(30) 넘김 — 못 넘으면 빈 쪽이라 엔진을 부르지 않음
    d.page(c)
    return d.build(), _exp()


def fx_inline_respace() -> tuple[bytes, dict]:
    """S-inline-respace: S-spacing 소실 쪽 꼴(낱말 간격 0.16em — pdfium 은 공백을 만들지 못하고 재추출 문턱 0.15em 은 넘음, 문단마다 블록)
    + 맨 아래 블록 하나(원문 공백 · 0.3em 이동(생성 공백) · 붙은 낱말) — 이 블록은 엔진이 글자 하나를 빠뜨려 「공백만 다름」 검사로 재추출하지 못하고 남김."""
    body = MK.SPACING_BODY
    d = MK.Doc("v2_inline_respace")
    d.font_t3("K1", MK.allchars(*body, *(t for t, _ in RSP_KEPT_PARTS)))
    c = MK.per_char(d, body, 0.16, width=MK.SPACING_W)
    c += put_chars(d, 56, 120, RSP_KEPT_PARTS)
    d.page(c)
    return d.build(), _exp(respaced_blocks=["".join(MK.wrap(p, MK.SPACING_W)) for p in body])


def fx_band() -> tuple[bytes, dict]:
    """S-band: 5쪽. 쪽 1·2·4·5 위 띠 머리말 BAND_H, 아래 띠 쪽 번호 「- 11 -」…(물리 쪽 − 값 = −10). 쪽 3 은 BAND_H3·「- 13 -」(엔진이 text 로 냄 —
    run_tampered 가 바꿈) + 본문 가운데 BAND_H 와 같은 글 한 줄(띠 밖 — 남아야 함)."""
    d = MK.Doc("v2_band")
    d.font_t3("K1", MK.allchars(BAND_H, BAND_H3, *MK.PARAS, "- 0123456789 -"))
    for k in range(1, 6):
        c = MK.line(d, 56, 815, BAND_H3 if k == 3 else BAND_H)
        c += MK.column(d, MK.PARAS[k - 1 : k + 1], 56, 740, 480)[0]
        if k == 3:
            c += MK.line(d, 56, 420, BAND_H)
        c += MK.line(d, 280, 18, f"- {10 + k} -")
        d.page(c)
    return d.build(), _exp()


def fx_band_guard() -> tuple[bytes, dict]:
    """S-band-guard: 쪽 1 위 띠 「제2장 수사」(엔진 paragraph_title 로 바꿈)·아래 띠 숫자만 「02」(엔진 text 로 바꿈), 쪽 2~4 머리말 「제2장 수사」·쪽 번호 「03」「04」「05」."""
    d = MK.Doc("v2_band_guard")
    d.font_t3("K1", MK.allchars(GUARD_T, *MK.PARAS, "0123456789"))
    for k in range(1, 5):
        c = MK.line(d, 56, 815, GUARD_T)
        c += MK.column(d, MK.PARAS[k - 1 : k + 1], 56, 740, 480)[0]
        c += MK.line(d, 290, 18, f"{k + 1:02d}")
        d.page(c)
    return d.build(), _exp()


def fx_band_guard_late() -> tuple[bytes, dict]:
    """§3.4.1 ④ 의 「처음 나오는 쪽 = 쪽 부속·본문 블록 통틀어」: 쪽 1·2 머리말 「제2장 수사」(엔진 header), 쪽 3 위 띠 같은 글을 엔진이 제목으로 냄 →
    그 글이 처음 나온 쪽은 1(부속)이므로 지킴 조건 밖 — 쪽 3 제목은 쪽 부속으로 옮겨져야 함."""
    d = MK.Doc("v2_band_guard_late")
    d.font_t3("K1", MK.allchars(GUARD_T, *MK.PARAS))
    for k in range(1, 4):
        c = MK.line(d, 56, 815, GUARD_T)
        c += MK.column(d, MK.PARAS[k - 1 : k + 1], 56, 740, 480)[0]
        d.page(c)
    return d.build(), _exp()


def fx_parts_repeat_twice() -> tuple[bytes, dict]:
    """S-parts-repeat ⓐ: 위 띠 머리말 REP_H + 본문 가운데 같은 글의 제목(그 쪽에 실제로 두 번 인쇄 — KCI 10828343 쪽 39 꼴)."""
    d = MK.Doc("v2_parts_repeat_twice")
    d.font_t3("K1", MK.allchars(REP_H, *MK.PARAS))
    c = MK.line(d, 56, 815, REP_H) + MK.line(d, 56, 600, REP_H)
    c += MK.column(d, MK.PARAS[:2], 56, 560, 480)[0]
    d.page(c)
    return d.build(), _exp()


def fx_parts_repeat_once() -> tuple[bytes, dict]:
    """S-parts-repeat ⓑ: 텍스트층에 한 번뿐인 머리말 REP_H + 본문."""
    d = MK.Doc("v2_parts_repeat_once")
    d.font_t3("K1", MK.allchars(REP_H, *MK.PARAS))
    c = MK.line(d, 56, 815, REP_H) + MK.column(d, MK.PARAS[:2], 56, 740, 480)[0]
    d.page(c)
    return d.build(), _exp()


FIXTURES: dict[str, Callable[[], tuple[bytes, dict]]] = {
    "v2_hyphen": fx_hyphen,
    "v2_inline": fx_inline,
    "v2_letterspaced": fx_letterspaced,
    "v2_inline_respace": fx_inline_respace,
    "v2_band": fx_band,
    "v2_band_guard": fx_band_guard,
    "v2_band_guard_late": fx_band_guard_late,
    "v2_parts_repeat_twice": fx_parts_repeat_twice,
    "v2_parts_repeat_once": fx_parts_repeat_once,
}


def build(names: list[str]) -> dict[str, tuple[bytes, dict]]:
    return {n: FIXTURES[n]() for n in names}


# ── 입력·실행 ─────────────────────────────────────────────────────────────────────────────────────────


def write_corpus(corpus: Path, names: list[str]) -> dict[str, dict]:
    """판 2 fixture 를 `<corpus>/synth/pdf/<이름>.pdf` 에 쓰고 make_raw 꼴 기대(rel·size·sha256·format·magic·name)를 돌려줌."""
    d = corpus / RAW.SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, (data, exp) in build(names).items():
        (d / f"{name}.pdf").write_bytes(data)
        e = dict(exp)
        e.update(
            name=name,
            file=f"{name}.pdf",
            rel=unicodedata.normalize("NFC", f"{RAW.SUBDIR}/{name}.pdf"),
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            format="pdf",
            magic="pdf",
        )
        out[name] = e
    return out


def make_input(base: Path, names: list[str], **row_over: Any) -> tuple[Path, Path, dict, dict]:
    corpus, out = base / "corpus", base / "out"
    ents = write_corpus(corpus, names)
    ref = RAW.write_raw_files(out, [RAW.raw_row(e, **row_over) for e in ents.values()])
    return corpus, out, ref, ents


def sample_params(ref: dict, n: int, **over: Any) -> dict:
    """표본 실행(승인 불요 — sample_cap 은 시험 공통 100) 파라미터."""
    return L.base_params(raw=ref, sample={"files": n}, **over)


def blocks_of(res: dict) -> list[tuple[int, dict]]:
    return [(pg["page"], b) for pg in res.get("pages") or [] for b in pg.get("blocks") or []]


def retype(res: dict, page: int, pred: Callable[[dict], bool], new_type: str) -> None:
    """엔진 결과 res 의 쪽 page 에서 pred 에 맞는 블록의 type 을 바꿈."""
    for pg, b in blocks_of(res):
        if pg == page and pred(b):
            b["type"] = new_type


def recontent(res: dict, old: str, new: str) -> None:
    """엔진 결과 res 의 모든 블록 content 에서 old → new."""
    for _, b in blocks_of(res):
        if old in (b.get("content") or ""):
            b["content"] = b["content"].replace(old, new)


def has_text(t: str) -> Callable[[dict], bool]:
    return lambda b: (b.get("content") or "").strip() == t


@dataclass
class V2Run:
    run: L.Run  # 엔진 결과를 바꿔 넣은 실행(tamper 가 없으면 첫 실행)
    fill: L.Run  # 첫 실행(가짜 엔진 출력 그대로)
    ents: dict

    def rec(self, name: str, *, fill: bool = False) -> dict:
        return rec_of(self.fill if fill else self.run, self.ents, name)

    def m(self, *, fill: bool = False) -> dict:
        r = self.fill if fill else self.run
        assert r.art is not None, f"산출물 없음:\n{r}"
        return L.measures(r.art)


def run_tampered(
    base: Path,
    names: list[str],
    tamper: Callable[[dict], None] | None,
    *,
    src: Path | None = None,
    extra_env: dict[str, str] | None = None,
    **over: Any,
) -> V2Run:
    """첫 실행(가짜 엔진)으로 엔진 결과 캐시를 채우고, tamper(엔진 결과 dict — 문서 하나) 로 고친 뒤 새 출력 자리로 다시 돌림(캐시 적중).
    tamper = None 이면 첫 실행만."""
    corpus, out, ref, ents = make_input(base, names)
    work = base / "work"
    p = sample_params(ref, len(names), **over)
    a = L.run_convert(
        base, p, corpus=corpus, out=out, work=work, src=src, extra_env=extra_env, tag="fill"
    )
    assert a.rc == 0 and a.art is not None, f"첫 실행 실패:\n{a}"
    if tamper is None:
        return V2Run(a, a, ents)

    def fn(res: dict) -> dict | None:
        before = json.dumps(res, sort_keys=True)
        tamper(res)
        return res if json.dumps(res, sort_keys=True) != before else None

    assert L.tamper_engine_cache(work, fn) >= 1, (
        "바꿀 엔진 결과 캐시가 없음(tamper 가 아무 블록도 바꾸지 않음)"
    )
    out2 = base / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(
        base, p, corpus=corpus, out=out2, work=work, src=src, extra_env=extra_env, tag="tampered"
    )
    if b.art is not None:
        hits = L.measures(b.art)["pdf2md.engine_runs"]["cache_hits"]
        assert hits >= 1, f"바꾼 캐시를 읽지 않음(cache_hits {hits})"
    return V2Run(b, a, ents)


def rec_of(run: L.Run, ents: dict, name: str) -> dict:
    assert run.art is not None, f"산출물 없음:\n{run}"
    return L.records(run.art)[f"raw:{ents[name]['rel']}"]


def body_of(rec: dict) -> str:
    """본문 글(쪽 표식 줄 뺌)."""
    return "\n".join(ln for ln in (rec["md"] or "").split("\n") if not ln.startswith("<!-- page:"))


def block_texts(rec: dict, page: int | None = None) -> list[str]:
    md = rec["md"]
    return [
        md[b["start_char"] : b["end_char"]]
        for b in rec["blocks"]
        if page is None or b["page"] == page
    ]


def parts_of(rec: dict, page: int | None = None) -> list[tuple[int, str, str]]:
    return [
        (p["page"], p["role"], p["text"])
        for p in rec.get("page_parts") or []
        if page is None or p["page"] == page
    ]


def ns(s: str) -> str:
    return "".join(ch for ch in s if not ch.isspace())


def not_isolated(rec: dict) -> None:
    assert rec["triage"]["exclude_reason"] is None, (
        f"격리됨: {rec['triage']['exclude_reason']} · {rec.get('failure')}"
    )


def probe_hyphen(data: bytes) -> list[tuple[int, int, int]]:
    """fixture 위생: pdfium 이 쪽마다 줄끝 하이픈 표시(FPDFText_IsHyphen)를 몇 개 붙였고 그 글자값이 U+0002 인 것이 몇 개인지.
    돌려줌: [(쪽, 표시 수, 표시 없는 U+0002 수)]."""
    import pypdfium2 as pdfium
    import pypdfium2.raw as R

    out = []
    doc = pdfium.PdfDocument(data)
    try:
        for k in range(len(doc)):
            tp = doc[k].get_textpage()
            n = R.FPDFText_CountChars(tp)
            hy = sum(1 for i in range(n) if R.FPDFText_IsHyphen(tp, i) == 1)
            u2 = sum(
                1
                for i in range(n)
                if R.FPDFText_GetUnicode(tp, i) == 2 and R.FPDFText_IsHyphen(tp, i) != 1
            )
            out.append((k + 1, hy, u2))
    finally:
        doc.close()
    return out


# ── 음성 대조(slow) ─────────────────────────────────────────────────────────────────────────────────

_SUMMARY = re.compile(r"^(FAILED|ERROR) |^E\s{2,}\S")


def summary(out: str, k: int = 6) -> list[str]:
    return [ln for ln in out.splitlines() if _SUMMARY.match(ln)][:k]


def sub_pytest(
    targets: list[str], env_over: dict[str, str], timeout: int = 900
) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **env_over}
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "not gpu and not network",
            *targets,
        ],
        cwd=str(L.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
