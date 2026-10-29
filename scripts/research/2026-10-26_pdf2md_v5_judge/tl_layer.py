"""독립 텍스트층 읽기 판 2(data-engineer, 2026-10-26) — pypdfium2 만, 제품 코드(pmodel_pdf2md) import 없음.
판 1(2026-10-24 tl_layer.py)과 다른 점 한 가지: pdfium 이 줄끝 하이픈으로 표시한 글자(FPDFText_IsHyphen = 1 — 글자값은 U+0002)는
공백 글리프(가름)가 아니라 보이는 글자 '-' 이고, 그 바로 뒤에서 텍스트층 줄이 바뀐다(계약 판 2 §3.4.2 ②, D2-0223 ①).
판정자는 pdfium 의 표시이며 글자값이 아니다 — 표시 없는 U+0002 는 그대로 공백 글리프(raw 가름).
결과 dict 에 글자마다 "hyph" 칸(그 글자가 줄끝 하이픈 표시인가)을 더했다.

쪽마다 글자열을 원시 그대로 내고, 공백 아닌 보이는 글자 사이의 「가름」 종류를 붙인다.
  가름 종류(앞 글자와 다음 공백 아닌 글자 사이에 무엇이 있었나, 우선순위 순):
    line   — pdfium 이 만든 줄바꿈(\\n, IsGenerated=1) — 텍스트층 줄이 바뀜
    rawnl  — 원문에 든 줄바꿈 글자(\\r·\\n, IsGenerated=0) — 줄 번호는 안 바뀜
    raw    — 원문 공백 글자(공백·탭·U+0001~0003·U+FFFE·U+FFFF·그 밖 공백류, IsGenerated=0)
    gen    — pdfium 이 글자 간격으로 만든 공백만(IsGenerated=1, 원문 공백 글자 없음)
    none   — 아무것도 없음(바로 붙은 글자)
자르기 상자 밖 글자는 뺌(제품 §3.4.2 와 같은 조건 — 상자 중심), 보이지 않는 글자(렌더 모드 3·7)도 뺌.
"""
import ctypes, unicodedata
import pypdfium2 as pdfium
import pypdfium2.raw as R

SPACE_GLYPH = set("\x01\x02\x03￾￿")
HIDDEN = {3, 7}
SEP_RANK = {"line": 4, "rawnl": 3, "raw": 2, "gen": 1, "none": 0}


def _render_mode(tp, i, cache):
    ob = R.FPDFText_GetTextObject(tp, i)
    if not ob:
        return 0
    a = ctypes.cast(ob, ctypes.c_void_p).value
    if a not in cache:
        cache[a] = int(R.FPDFTextObj_GetTextRenderMode(ob))
    return cache[a]


def read_page(doc, page_no):
    """→ {"chars": [(ch, box(0~1, 위 원점), size)], "sep": [가름(i 와 i+1 사이)], "line": [줄 번호]} — 공백 아닌 보이는 글자만."""
    pg = doc[page_no - 1]
    try:
        l, b, r, t = pg.get_cropbox()
        W = (r - l) or 1.0
        H = (t - b) or 1.0
        tp = R.FPDFText_LoadPage(pg.raw)
        try:
            n = max(int(R.FPDFText_CountChars(tp)), 0)
            rect = R.FS_RECTF()
            modes = {}
            chars, seps, lines, sepch, hyph = [], [], [], [], []
            pend = "none"
            between = []
            line = 0
            i = 0
            while i < n:
                u = int(R.FPDFText_GetUnicode(tp, i))
                step = 1
                if 0xD800 <= u <= 0xDBFF and i + 1 < n:
                    lo = int(R.FPDFText_GetUnicode(tp, i + 1))
                    if 0xDC00 <= lo <= 0xDFFF:
                        u = 0x10000 + ((u - 0xD800) << 10) + (lo - 0xDC00)
                        step = 2
                ch = "�" if 0xD800 <= u <= 0xDFFF else chr(u)
                gen = R.FPDFText_IsGenerated(tp, i) == 1
                have = bool(R.FPDFText_GetLooseCharBox(tp, i, ctypes.byref(rect)))
                if not gen and have:
                    cx = (rect.left + rect.right) / 2
                    cy = (rect.bottom + rect.top) / 2
                    if not (l <= cx <= r and b <= cy <= t):
                        i += step
                        continue
                if gen:
                    between.append("g" + ("n" if ch == "\n" else "r" if ch == "\r" else "s" if ch == " " else "?"))
                    if ch == "\n":
                        line += 1
                        kind = "line"
                    elif ch == "\r":
                        kind = None
                    else:
                        kind = "gen"
                    if kind and SEP_RANK[kind] > SEP_RANK[pend]:
                        pend = kind
                    i += step
                    continue
                if _render_mode(tp, i, modes) in HIDDEN:
                    i += step
                    continue
                if R.FPDFText_IsHyphen(tp, i) == 1:
                    # 줄끝 하이픈 표시 글자 — 보이는 글자 '-' 로 읽고 그 뒤에서 줄을 바꾼다(판 2)
                    box = ((rect.left - l) / W, (t - rect.top) / H, (rect.right - l) / W, (t - rect.bottom) / H) if have else (0, 0, 0, 0)
                    size = float(R.FPDFText_GetFontSize(tp, i))
                    if chars:
                        seps.append(pend)
                        sepch.append(",".join(between))
                    chars.append(("-", box, size))
                    hyph.append(True)
                    lines.append(line)
                    line += 1
                    pend = "line"
                    between = []
                    i += step
                    continue
                if u == 0 or ((u < 0x20 and ch not in "\t\n\r") and ch not in SPACE_GLYPH) or 0x80 <= u <= 0x9F:
                    i += step  # 지워지는 제어 글자(NUL 등) — 가름이 아님
                    continue
                if ch in "\r\n":
                    kind = "rawnl"
                elif ch.isspace() or ch in SPACE_GLYPH:
                    kind = "raw"
                else:
                    kind = None
                if kind:
                    between.append("U+%04X" % u)
                    if SEP_RANK[kind] > SEP_RANK[pend]:
                        pend = kind
                    i += step
                    continue
                box = ((rect.left - l) / W, (t - rect.top) / H, (rect.right - l) / W, (t - rect.bottom) / H) if have else (0, 0, 0, 0)
                size = float(R.FPDFText_GetFontSize(tp, i))
                if chars:
                    seps.append(pend)
                    sepch.append(",".join(between))
                chars.append((unicodedata.normalize("NFC", ch), box, size))
                hyph.append(False)
                lines.append(line)
                pend = "none"
                between = []
                i += step
            return {"chars": chars, "sep": seps, "line": lines, "W": W, "H": H, "sepch": sepch, "hyph": hyph}
        finally:
            R.FPDFText_ClosePage(tp)
    finally:
        pg.close()


def open_doc(path):
    return pdfium.PdfDocument(str(path))
