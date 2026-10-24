# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201, E501 — 한글 문장은 의도, print 는 CLI 안내, 바이트 PDF 조각은 한 줄이 길다
"""pdf2md 합성 PDF fixture 생성기(test-engineer, 계약 판 1 — docs/tools/pdf2md.md §10).

순수 파이썬(표준 라이브러리만 — reportlab·pypdf 없음, §6.4), 압축 없음, 시각·난수 없음 → 같은 실행이면 같은 바이트.
원형 work/pdf2md-fixture-scout/(minipdf.py·make_fixtures.py)를 옮겼다. 문장은 모두 지어냈다(원천 문장 0).

    python3 -I make_pdfs.py --out <디렉터리>     # <이름>.pdf(·.png) 와 EXPECT.json 을 쓴다
    python3 -I make_pdfs.py --check             # 지금 출력의 sha256·기대값이 커밋된 EXPECT.json 과 같은지(다르면 끝 코드 1)
    python3 -I make_pdfs.py --write-expect      # 커밋할 EXPECT.json 을 다시 쓴다(생성기를 고친 사람이 차이를 보고 커밋)

한글은 PDF 안 Type3 글꼴(글리프 = 사각형 + ToUnicode)로 넣는다 — 이 기계에 한글 글꼴 파일이 없고, 비내장 Type0 를 글자마다
따로 놓으면 pdfium 이 한글을 버린다(사전 조사 ⑥ ㉠). Type3 글리프 상자는 가로 0.05~0.95em(글자 폭 1em) — 그래서
pdfium 글자 상자(FPDFText_GetCharBox) 사이 간격은 같은 낱말 안에서 0.1em, 낱말 사이에서 0.1em + 낱말 간격이다.

함정(사전 조사 ㉠, pypdfium2 5.14.0 / pdfium 156.0.8076 에서 잼):
- 렌더 모드(Tr)는 ET 뒤에도 남는다 → 숨김 글자는 q/Q 로 가둔다.
- pdfium 은 낱말 간격 ≥ 0.17em 이면 공백을 스스로 만들고 ≤ 0.16em 이면 만들지 못한다(공백 글리프 유무 무관).
- 0쪽 문서는 pdfium 이 「Data format error」로 열지 못하고, FPDF_GetLastError 에는 앞 파일의 값이 남는다(사유를 오류 코드로 적으면 순서 의존).
- 줄 단위로 두 단을 번갈아 그리면 pdfium 원문이 두 단을 섞는다(2단 순서 음성 재료).

EXPECT.json 의 기대값은 **입력(이 생성기의 배치)에서 손으로 도출**한 것이다 — 구현 출력을 옮긴 것이 아니다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import unicodedata
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECT_PATH = HERE / "EXPECT.json"
GENERATOR_VERSION = 1  # 출력 바이트를 바꾸면 올린다(EXPECT.json 에 적힘)

PAD = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")
PAGE_W, PAGE_H = 595, 842
FS = 10.0  # 글자 크기(pt). 한글 1em, 공백 0.25em, ASCII 0.5em
LEAD = 14.0  # 줄 간격
PARA_GAP = 10.0  # 문단 사이 덧 간격

# ── 지어낸 문장(시험용) ──────────────────────────────────────────────────────────────────────────────────────

PARAS = [
    "이 문서는 변환 도구를 시험하려고 만든 합성 자료이다. 글자와 쪽의 배치를 정해 두고 결과를 비교한다.",
    "첫째 단락은 왼쪽 단의 위에 놓인다. 문장은 짧고 낱말 사이에는 공백이 하나씩 있다.",
    "둘째 단락은 표본을 고르는 방법을 설명한다. 같은 입력을 두 번 넣으면 같은 결과가 나와야 한다.",
    "셋째 단락은 오른쪽 단으로 넘어가기 전의 마지막 문단이다. 읽는 순서가 바뀌면 시험이 실패한다.",
    "넷째 단락은 오른쪽 단의 첫 문단이다. 위치는 왼쪽 단보다 조금 아래에서 시작한다.",
    "다섯째 단락은 표와 그림이 없는 평범한 본문이다. 띄어쓰기와 줄바꿈 위치를 함께 기록한다.",
    "여섯째 단락은 쪽의 끝을 알린다. 마지막 줄 다음에는 쪽 번호만 남는다.",
]
TITLE = "합성 자료로 보는 변환 시험의 설계"
HEADER = "합성 학술지 제9권 제1호"
FOOTER = "시험용 꼬리말 문구"
CROSS_A = "이 문장은 쪽의 끝에서 시작하여 다음 쪽으로"  # 쪽 1 끝 — 쪽 2 첫 줄로 이어짐
CROSS_B = "넘어가는 문장이다. 이음은 다음 단계가 판단한다."
SHORT = [
    "짧은 쪽의 본문은 한 문단이다. 글자는 이백 자보다 적다.",
    "둘째 줄도 짧게 두어 옛 선별 규칙의 문턱 아래에 둔다.",
]
PUA_RUN = ""  # 사용자 정의 영역 글자 3개(기호 글꼴) — fake 엔진이 「▣OCR▣」(5자)로 바꿈
SPACE_GLYPH = "\x01"  # 공백 글리프(ToUnicode → U+0001) — census §5 의 공백 대용


def adv(ch: str) -> float:
    if ch in (" ", SPACE_GLYPH):
        return 0.25
    return 0.5 if ord(ch) < 128 else 1.0


def wrap(text: str, width_pt: float) -> list[str]:
    lines, cur, w = [], "", 0.0
    for word in text.split(" "):
        ww = sum(adv(c) for c in word) * FS
        add = (adv(" ") * FS if cur else 0) + ww
        if cur and w + add > width_pt:
            lines.append(cur)
            cur, w = word, ww
        else:
            cur = (cur + " " + word) if cur else word
            w += add
    if cur:
        lines.append(cur)
    return lines


def nonspace(s: str) -> str:
    return "".join(ch for ch in s if not ch.isspace())


# ── PDF 작성기(원형 minipdf) ─────────────────────────────────────────────────────────────────────────────────


def rc4(key: bytes, data: bytes) -> bytes:
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 255
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    i = j = 0
    for b in data:
        i = (i + 1) & 255
        j = (j + s[i]) & 255
        s[i], s[j] = s[j], s[i]
        out.append(b ^ s[(s[i] + s[j]) & 255])
    return bytes(out)


def _hex(b: bytes) -> bytes:
    return b"<" + b.hex().upper().encode() + b">"


def _utf16hex(s: str) -> bytes:
    return s.encode("utf-16-be").hex().upper().encode()


class Doc:
    def __init__(self, name: str) -> None:
        self.name = name
        self.objs: list = []
        self.pages: list = []
        self.pages_id = self._reserve()
        self.fonts: dict[str, int] = {}
        self.images: dict[str, int] = {}
        self.encrypt: tuple[bytes, bytes | None] | None = None
        self.file_id = hashlib.md5(("pmodel-fixture:" + name).encode()).digest()
        self._codes: dict[str, dict[str, int]] = {}
        self._cid: dict[str, object] = {}

    def _reserve(self) -> int:
        self.objs.append(None)
        return len(self.objs)

    def _set(self, oid: int, d: bytes, stream: bytes | None = None) -> None:
        self.objs[oid - 1] = (d, stream)

    def add(self, d: bytes, stream: bytes | None = None) -> int:
        oid = self._reserve()
        self._set(oid, d, stream)
        return oid

    # 글꼴 ------------------------------------------------------------------------------------------------
    def font_kr_type0(self, tag: str, cid_of) -> str:
        """비내장 CID 글꼴, ToUnicode 없음(깨짐 fixture). cid_of: 글자 → CID."""
        desc = self.add(
            b"<< /Type /FontDescriptor /FontName /PmodelFixtureKR /Flags 4 /FontBBox [0 -200 1000 900]"
            b" /ItalicAngle 0 /Ascent 880 /Descent -120 /CapHeight 700 /StemV 80 >>"
        )
        cid = self.add(
            b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /PmodelFixtureKR"
            b" /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >>"
            b" /FontDescriptor %d 0 R /DW 1000 /W [3 [250]] >>" % desc
        )
        self.fonts[tag] = self.add(
            b"<< /Type /Font /Subtype /Type0 /BaseFont /PmodelFixtureKR /Encoding /Identity-H"
            b" /DescendantFonts [%d 0 R] >>" % cid
        )
        self._cid[tag] = cid_of
        return tag

    def font_t3(
        self, tag: str, chars: str, tounicode: bool = True, umap: dict[str, str] | None = None
    ) -> str:
        """Type3 글꼴: 글리프 = 사각형(글꼴 파일·라이선스 불필요). 부호 1바이트(공백 32, 나머지 33.. 순번 — 223종까지).
        umap: ToUnicode 에 적을 값을 글자별로 바꿈(NFD·U+0001). tounicode=False 면 대응표 없음."""
        umap = umap or {}
        used = sorted(set(chars) - {" "})
        codes = {" ": 32} if " " in chars else {}
        k = 33
        for ch in used:
            codes[ch] = k
            k += 1
        assert k <= 256, (self.name, k)
        procs, wmap = {}, {}
        for ch, c in sorted(codes.items(), key=lambda x: x[1]):
            if ch in (" ", SPACE_GLYPH):
                w, body = 250, b"250 0 d0\n"
            elif ord(ch) < 128:
                w, body = 500, b"500 0 25 0 475 500 d1\n50 0 400 500 re f\n"
            else:
                w, body = 1000, b"1000 0 50 -50 950 800 d1\n100 0 800 750 re f\n"
            procs[c] = self.add(b"<< /Length %d >>" % len(body), body)
            wmap[c] = w
        first, last = min(codes.values()), max(codes.values())
        widths = b" ".join(b"%d" % wmap.get(c, 0) for c in range(first, last + 1))
        diff = b"[" + b" ".join(b"%d /g%d" % (c, c) for c in sorted(procs)) + b"]"
        cp = b" ".join(b"/g%d %d 0 R" % (c, o) for c, o in sorted(procs.items()))
        d = (
            b"<< /Type /Font /Subtype /Type3 /FontBBox [0 -120 1000 880] /FontMatrix [0.001 0 0 0.001 0 0]"
            b" /CharProcs << "
            + cp
            + b" >> /Encoding << /Type /Encoding /Differences "
            + diff
            + b" >>"
            b" /FirstChar %d /LastChar %d /Widths ["
            % (first, last)
            + widths
            + b"] /Resources << >>"
        )
        if tounicode:
            items = sorted(codes.items(), key=lambda x: x[1])
            lines = []
            for i in range(0, len(items), 100):
                blk = items[i : i + 100]
                lines.append(b"%d beginbfchar" % len(blk))
                for ch, c in blk:
                    lines.append(b"<%02X> <%s>" % (c, _utf16hex(umap.get(ch, ch))))
                lines.append(b"endbfchar")
            cmap = (
                b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
                b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
                b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
                b"1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
                + b"\n".join(lines)
                + b"\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
            )
            d += b" /ToUnicode %d 0 R" % self.add(b"<< /Length %d >>" % len(cmap), cmap)
        self.fonts[tag] = self.add(d + b" >>")
        self._codes[tag] = codes
        return tag

    def font_latin(self, tag: str = "H1") -> str:
        """표준 14 글꼴 Helvetica(WinAnsi, 비내장 — pdfium 이 대체 글꼴로 실제 글자 모양을 그림). 실엔진(VLM) 시험용 라틴 글."""
        self.fonts[tag] = self.add(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        )
        self._latin = getattr(self, "_latin", set()) | {tag}
        return tag

    def enc(self, tag: str, s: str) -> bytes:
        if tag in getattr(self, "_latin", set()):
            b = (
                s.encode("ascii")
                .replace(b"\\", b"\\\\")
                .replace(b"(", b"\\(")
                .replace(b")", b"\\)")
            )
            return b"(" + b + b")"
        if tag in self._cid:
            f = self._cid[tag]
            return b"<" + b"".join(b"%04X" % f(ch) for ch in s) + b">"
        codes = self._codes[tag]
        return b"<" + b"".join(b"%02X" % codes[ch] for ch in s) + b">"

    # 그림(압축 없는 8비트 회색, 작은 픽셀을 늘려 그림) ------------------------------------------------------------
    def image(self, tag: str = "Im1", w: int = 8, h: int = 8) -> str:
        if tag not in self.images:
            px = bytes(((x * 31 + y * 17) * 7) & 255 for y in range(h) for x in range(w))
            self.images[tag] = self.add(
                b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray"
                b" /BitsPerComponent 8 /Length %d >>" % (w, h, len(px)),
                px,
            )
        return tag

    def page(self, content: bytes, crop: tuple[int, int, int, int] | None = None) -> None:
        c = self.add(b"<< /Length %d >>" % len(content), content)
        self.pages.append((c, crop))

    def _resources(self) -> bytes:
        f = b" ".join(b"/%s %d 0 R" % (k.encode(), v) for k, v in sorted(self.fonts.items()))
        x = b" ".join(b"/%s %d 0 R" % (k.encode(), v) for k, v in sorted(self.images.items()))
        r = b"<< "
        if f:
            r += b"/Font << " + f + b" >> "
        if x:
            r += b"/XObject << " + x + b" >> "
        return r + b">>"

    # 암호 ------------------------------------------------------------------------------------------------
    def encrypt_rc4(self, user_pw: bytes = b"", owner_pw: bytes = b"owner", p: int = -3904) -> None:
        """표준 보안 처리기 V2 R3(RC4 128비트). 키·/ID 는 이름에서 유도(결정적)."""
        n = 16
        h = hashlib.md5(owner_pw[:32] + PAD[: 32 - len(owner_pw[:32])]).digest()
        for _ in range(50):
            h = hashlib.md5(h[:n]).digest()
        okey = h[:n]
        o = rc4(okey, user_pw[:32] + PAD[: 32 - len(user_pw[:32])])
        for i in range(1, 20):
            o = rc4(bytes(b ^ i for b in okey), o)
        h = hashlib.md5(
            user_pw[:32]
            + PAD[: 32 - len(user_pw[:32])]
            + o
            + (p & 0xFFFFFFFF).to_bytes(4, "little")
            + self.file_id
        ).digest()
        for _ in range(50):
            h = hashlib.md5(h[:n]).digest()
        key = h[:n]
        u = rc4(key, hashlib.md5(PAD + self.file_id).digest())
        for i in range(1, 20):
            u = rc4(bytes(b ^ i for b in key), u)
        u += bytes(16)
        self.encrypt = (
            (b"<< /Filter /Standard /V 2 /R 3 /Length 128 /P %d /O " % p)
            + _hex(o)
            + b" /U "
            + _hex(u)
            + b" >>",
            key,
        )

    def custom_handler(self, filt: bytes) -> None:
        """비표준 보안 처리기(DRM): 스트림은 임의 키로 RC4 — 처리기를 무시해도 평문이 나오지 않게."""
        key = hashlib.md5(b"drm:" + self.name.encode()).digest()
        self.encrypt = (b"<< /Filter " + filt + b" /V 2 /R 3 /Length 128 /P -3904 >>", key)

    def _enc_stream(self, oid: int, data: bytes) -> bytes:
        if not self.encrypt or self.encrypt[1] is None:
            return data
        key = self.encrypt[1]
        k = hashlib.md5(key + oid.to_bytes(3, "little") + b"\x00\x00").digest()[
            : min(len(key) + 5, 16)
        ]
        return rc4(k, data)

    def build(
        self, kids_override: tuple[bytes, int] | None = None, dead_section: bytes = b""
    ) -> bytes:
        """dead_section = 마지막 xref 앞에 끼우는, 어디서도 가리키지 않는 바이트(옛 개정판 꼬리 흉내)."""

        def crop_of(cb):
            return b"" if cb is None else b" /CropBox [%d %d %d %d]" % cb

        kids = b" ".join(
            b"%d 0 R"
            % self.add(
                b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d]%s /Contents %d 0 R /Resources %s >>"
                % (self.pages_id, PAGE_W, PAGE_H, crop_of(cb), c, self._resources())
            )
            for c, cb in self.pages
        )
        n = len(self.pages)
        if kids_override is not None:
            kids, n = kids_override
        self._set(self.pages_id, b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % n)
        cat = self.add(b"<< /Type /Catalog /Pages %d 0 R >>" % self.pages_id)
        enc = self.add(self.encrypt[0]) if self.encrypt else None
        out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offs = []
        for i, (d, s) in enumerate(self.objs, 1):
            offs.append(len(out))
            out += b"%d 0 obj\n" % i + d
            if s is not None:
                out += b"\nstream\n" + (self._enc_stream(i, s) if i != enc else s) + b"\nendstream"
            out += b"\nendobj\n"
        out += dead_section
        x = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(self.objs) + 1)
        for o in offs:
            out += b"%010d 00000 n \n" % o
        tr = b"<< /Size %d /Root %d 0 R /ID [%s %s]" % (
            len(self.objs) + 1,
            cat,
            _hex(self.file_id),
            _hex(self.file_id),
        )
        if enc:
            tr += b" /Encrypt %d 0 R" % enc
        out += b"trailer\n" + tr + b" >>\nstartxref\n%d\n%%%%EOF\n" % x
        return bytes(out)


# ── 쪽 그리기 도우미 ─────────────────────────────────────────────────────────────────────────────────────────

SCAN = b"q 595 0 0 842 0 0 cm /Im1 Do Q\n"  # 전면 그림


def line(d: Doc, x: float, y: float, s: str, font: str = "K1", mode: int | None = None) -> bytes:
    if mode is not None:  # 렌더 모드는 그래픽 상태라 ET 뒤에도 남는다 → q/Q 로 가둠
        return b"q BT /%s %g Tf %d Tr %g %g Td %s Tj ET Q\n" % (
            font.encode(),
            FS,
            mode,
            x,
            y,
            d.enc(font, s),
        )
    return b"BT /%s %g Tf %g %g Td %s Tj ET\n" % (font.encode(), FS, x, y, d.enc(font, s))


def column(
    d: Doc, paras: list[str], x: float, y0: float, width: float, font: str = "K1"
) -> tuple[bytes, list[list[str]], float]:
    """문단들을 줄로 감아 그림. 돌려줌: (내용, 문단별 줄 목록, 다음 y)."""
    out, y, plines = b"", y0, []
    for p in paras:
        ls = wrap(p, width)
        for ln in ls:
            out += line(d, x, y, ln, font)
            y -= LEAD
        plines.append(ls)
        y -= PARA_GAP
    return out, plines, y


def allchars(*ss: str) -> str:
    return "".join(ss) + " "


def per_char(
    d: Doc, paras: list[str], gap_em: float, y0: float = 780.0, width: float = 480.0
) -> bytes:
    """글자마다 따로 Tm 으로 놓고 공백 글리프를 넣지 않음 — 낱말 사이는 위치 이동(gap_em)만(띄어쓰기 소실 꼴)."""
    c, y = b"", y0
    for p in paras:
        for ln in wrap(p, width):
            x = 56.0
            for word in ln.split(" "):
                for ch in word:
                    c += b"BT /K1 %g Tf 1 0 0 1 %g %g Tm %s Tj ET\n" % (
                        FS,
                        round(x, 3),
                        y,
                        d.enc("K1", ch),
                    )
                    x += adv(ch) * FS
                x += gap_em * FS
            y -= LEAD
        y -= PARA_GAP
    return c


# ── fixture 들 — 각 함수는 (바이트, 기대) 를 돌려준다 ────────────────────────────────────────────────────────────


def _pages_exp(kept: dict[int, dict], excluded: dict[int, str]) -> dict:
    return {
        "kept": {str(k): v for k, v in sorted(kept.items())},
        "excluded": {str(k): v for k, v in sorted(excluded.items())},
    }


def fx_two_column() -> tuple[bytes, dict]:
    """S-2col: 2단 쪽 2개, 단마다 문단 셋, 오른쪽 단은 20pt 아래에서 시작(y 엇갈림 — (y, x) 재정렬이면 단이 섞임)."""
    d = Doc("two_column")
    d.font_t3("K1", allchars(*PARAS))
    kept = {}
    for k, order in enumerate((PARAS[:6], PARAS[1:7]), 1):
        left, _, _ = column(d, order[:3], 56, 780, 230)
        right, _, _ = column(d, order[3:6], 310, 760, 230)
        d.page(left + right)
        kept[k] = {"body": order, "column_switches": 1}
    return d.build(), {
        "page_classes": ["T", "T"],
        "file_class": "text",
        "pages": _pages_exp(kept, {}),
        "two_column": True,
    }


def fx_two_column_interleaved() -> tuple[bytes, dict]:
    """S-2col-interleaved: 내용 스트림을 줄마다 왼단·오른단 번갈아 씀(그리는 순서 ≠ 읽는 순서, 사전 조사 ④)."""
    d = Doc("two_column_interleaved")
    d.font_t3("K1", allchars(*PARAS))

    def lines_of(paras, x, y0):
        r, y = [], y0
        for p in paras:
            for ln in wrap(p, 230):
                r.append(line(d, x, y, ln))
                y -= LEAD
            y -= PARA_GAP
        return r

    left, right = lines_of(PARAS[:3], 56, 780), lines_of(PARAS[3:6], 310, 760)
    d.page(
        b"".join(a + b for a, b in zip(left, right, strict=False))
        + b"".join(left[len(right) :] + right[len(left) :])
    )
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "two_column": True,
        "pages": _pages_exp({1: {"body": PARAS[:6], "column_switches": 1}}, {}),
    }


# 띄어쓰기 쪽: 탐지 조건(한글 어절 ≥ 30 — 계약 §3.4.4, 어절은 pdfium 글자열의 공백·줄바꿈으로 가름)을 소실 쪽에서도 채우려고
# 줄을 30줄 넘게 둔다(소실 쪽은 줄 하나가 어절 하나로 보임).
SPACING_BODY = PARAS * 2
SPACING_W = 200.0
assert sum(len(wrap(p, SPACING_W)) for p in SPACING_BODY) >= 32


def fx_spacing_mix() -> tuple[bytes, dict]:
    """S-spacing: 쪽 1 = 낱말 간격 0.1em(pdfium 이 공백을 못 만듦 → 소실), 쪽 2 = 공백 글리프가 있는 정상 쪽, 쪽 3 = 간격 0.3em(pdfium 이 공백을 만듦 → 소실 아님),
    쪽 4 = 간격 0.16em(pdfium 은 못 만들고, 느슨한 상자로 재도 간격 1.6pt > 0.15em = 1.5pt — 상자 종류와 무관하게 재추출 가능).
    쪽 1 의 기대(respaced)는 계약 §10 문언 그대로 — 글자 상자를 「느슨한 상자(전진 폭)」로 재면 간격이 1.0pt 라 재추출할 수 없다(계약 확인 필요).
    글자 상자 사이 간격: 쪽 1 낱말 안 0.1em·낱말 사이 0.2em → GAP_RATIO 0.15em 기하 재추출이 낱말 사이에만 공백을 넣음."""
    body = SPACING_BODY
    d = Doc("spacing_mix")
    d.font_t3("K1", allchars(*body))
    d.page(per_char(d, body, 0.10, width=SPACING_W))
    d.page(column(d, body, 56, 780, SPACING_W)[0])
    d.page(per_char(d, body, 0.30, width=SPACING_W))
    d.page(per_char(d, body, 0.16, width=SPACING_W))
    w = " ".join(body).split()
    kept = {
        1: {"body": body, "flags": ["spacing_fail"], "words": w, "gap_em": 0.10},
        2: {"body": body, "flags": [], "words": w, "gap_em": None},
        3: {"body": body, "flags": [], "words": w, "gap_em": 0.30},
        4: {"body": body, "flags": ["respaced"], "words": w, "gap_em": 0.16},
    }
    return d.build(), {
        "page_classes": ["T", "T", "T", "T"],
        "file_class": "text",
        "pages": _pages_exp(kept, {}),
        "respace": {"pages_detected": [1, 4], "pages_respaced": [4], "pages_spacing_fail": [1]},
    }


def fx_spacing_fail() -> tuple[bytes, dict]:
    """S-spacing-fail: 낱말 간격 0 — 글자 상자 간격이 낱말 안팎 모두 0.1em(< 0.15em) 이라 기하 재추출로도 못 띄움."""
    body = SPACING_BODY
    d = Doc("spacing_fail")
    d.font_t3("K1", allchars(*body))
    d.page(per_char(d, body, 0.0, width=SPACING_W))
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "pages": _pages_exp({1: {"body": body, "flags": ["spacing_fail"]}}, {}),
        "respace": {"pages_detected": [1], "pages_respaced": [], "pages_spacing_fail": [1]},
    }


def fx_cid_broken() -> tuple[bytes, dict]:
    """S-cid: ToUnicode 없는 Type0 글꼴, CID = 글자 등장 순번 + 4(부분 글꼴 꼴) — pdfium 은 쓰레기 글자를 냄. 2쪽 모두 G."""
    text = PARAS[:5]
    chars = sorted(set(allchars(*text)) - {" "})
    idx = {ch: i + 4 for i, ch in enumerate(chars)}
    idx[" "] = 3
    d = Doc("cid_broken")
    d.font_kr_type0("K1", lambda ch: idx[ch])
    d.page(column(d, text, 56, 780, 480)[0])
    d.page(column(d, text[::-1], 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["G", "G"],
        "file_class": "garbled",
        "exclude_reason": "ocr_only",
        "flags_include": ["ocr_only"],
        "engine_called": False,
        "pages": _pages_exp({}, {1: "garbled", 2: "garbled"}),
    }


def fx_t3_no_tounicode() -> tuple[bytes, dict]:
    """S-cid 변형: Type3 글꼴에 ToUnicode 없음(글리프 이름 /gNN 은 표준 이름이 아님)."""
    d = Doc("t3_no_tounicode")
    d.font_t3("K1", allchars(*PARAS), tounicode=False)
    d.page(column(d, PARAS[:5], 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["G"],
        "file_class": "garbled",
        "exclude_reason": "ocr_only",
        "flags_include": ["ocr_only"],
        "engine_called": False,
        "pages": _pages_exp({}, {1: "garbled"}),
    }


def fx_space_glyph() -> tuple[bytes, dict]:
    """S-spaceglyph: 낱말 사이 글리프의 ToUnicode 가 U+0001(공백 대용 — census §5). 깨짐이 아니고(T) 출력에서 공백."""
    body = PARAS[:4]
    d = Doc("space_glyph")
    d.font_t3("K1", allchars(*body).replace(" ", "") + SPACE_GLYPH)
    c, y = b"", 780.0
    for p in body:
        for ln in wrap(p, 480):
            c += line(d, 56, y, ln.replace(" ", SPACE_GLYPH))
            y -= LEAD
        y -= PARA_GAP
    d.page(c)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "pages": _pages_exp({1: {"body": body, "words": " ".join(body).split()}}, {}),
    }


def fx_invisible_text() -> tuple[bytes, dict]:
    """S-invisible: 보이는 본문 + 렌더 모드 3 으로 공백 없이 숨긴 제목 사본(KCI 꼴, v1 G3)."""
    hidden = TITLE.replace(" ", "")
    d = Doc("invisible_text")
    d.font_t3("K1", allchars(TITLE, *PARAS))
    body, _, _ = column(d, PARAS[:4], 56, 770, 480)
    d.page(line(d, 56, 800, TITLE) + line(d, 56, 800, hidden, mode=3) + body)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "hidden": [hidden],
        "invisible_chars": len(hidden),
        "pages": _pages_exp({1: {"body": [TITLE, *PARAS[:4]]}}, {}),
    }


def fx_mixed_10p() -> tuple[bytes, dict]:
    """S-scan: 10쪽 중 3·6·10쪽이 그림만(스캔 쪽)."""
    d = Doc("mixed_10p")
    d.image()
    d.font_t3("K1", allchars(*PARAS))
    pat, kept, exc = [], {}, {}
    for k in range(1, 11):
        if k in (3, 6, 10):
            d.page(SCAN)
            pat.append("I")
            exc[k] = "scan_image"
        else:
            body = PARAS[k % 4 : k % 4 + 3]
            d.page(column(d, body, 56, 780, 480)[0])
            pat.append("T")
            kept[k] = {"body": body}
    return d.build(), {"page_classes": pat, "file_class": "mixed", "pages": _pages_exp(kept, exc)}


def fx_scan_only() -> tuple[bytes, dict]:
    """S-scanonly: 모든 쪽 그림만 → 파일째 ocr_only, 엔진 호출 0."""
    d = Doc("scan_only")
    d.image()
    for _ in range(3):
        d.page(SCAN)
    return d.build(), {
        "page_classes": ["I", "I", "I"],
        "file_class": "scan_only",
        "exclude_reason": "ocr_only",
        "flags_include": ["ocr_only"],
        "engine_called": False,
        "pages": _pages_exp({}, {1: "scan_image", 2: "scan_image", 3: "scan_image"}),
    }


def fx_ocr_layer() -> tuple[bytes, dict]:
    """S-ocrlayer: 쪽 1·2 = 전면 그림 + 그 위 렌더 모드 3 글자층(남이 만든 OCR 층), 쪽 3 = 보통 쪽 → O 2쪽만 빠짐(파일은 mixed)."""
    d = Doc("ocr_layer")
    d.image()
    d.font_t3("K1", allchars(*PARAS))
    for k in range(2):
        text = wrap(" ".join(PARAS[k : k + 3]), 480)
        d.page(
            SCAN + b"".join(line(d, 56, 780 - LEAD * i, ln, mode=3) for i, ln in enumerate(text))
        )
    d.page(column(d, PARAS[:4], 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["O", "O", "T"],
        "file_class": "mixed",
        "ocr_layer_pages": 2,
        "pages": _pages_exp({3: {"body": PARAS[:4]}}, {1: "ocr_layer", 2: "ocr_layer"}),
    }


def _text_doc(name: str, pages: int = 2) -> Doc:
    d = Doc(name)
    d.font_t3("K1", allchars(*PARAS))
    for k in range(pages):
        d.page(column(d, PARAS[k : k + 4], 56, 780, 480)[0])
    return d


def fx_encrypted_owneronly() -> tuple[bytes, dict]:
    """S-encrypt ①: 표준 RC4, 빈 사용자 암호(소유자 암호만) — 빈 암호로 열려 변환, quality.encrypted_standard = true."""
    d = _text_doc("encrypted_owneronly")
    d.encrypt_rc4(user_pw=b"", owner_pw=b"owner")
    return d.build(), {
        "page_classes": ["T", "T"],
        "file_class": "text",
        "encrypted_standard": True,
        "pages": _pages_exp({1: {"body": PARAS[0:4]}, 2: {"body": PARAS[1:5]}}, {}),
    }


def fx_encrypted_userpw() -> tuple[bytes, dict]:
    """S-encrypt ②: 표준 RC4, 빈 아닌 사용자 암호 → encrypted·password."""
    d = _text_doc("encrypted_userpw")
    d.encrypt_rc4(user_pw=b"secret", owner_pw=b"owner")
    return d.build(), {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "encrypted",
        "failure_code": "password",
        "engine_called": False,
        "pages_total": None,
    }


def fx_drm() -> tuple[bytes, dict]:
    """S-drm: /Encrypt /Filter /HLSW:TYP6(비표준 보안 처리기) → encrypted·drm:HLSW:TYP6, 엔진 호출 0."""
    d = _text_doc("drm")
    d.custom_handler(b"/HLSW:TYP6")
    return d.build(), {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "encrypted",
        "failure_code": "drm:HLSW:TYP6",
        "engine_called": False,
        "pages_total": None,
    }


def fx_zero_pages() -> tuple[bytes, dict]:
    """S-zeropages: 쪽 트리 /Count 0 — pdfium 이 「Data format error」로 열지 못함(사전 조사 ②) → 바이트에서 /Count 0 을 찾아 zero_pages."""
    return Doc("zero_pages").build(), {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "conversion_error",
        "failure_code": "zero_pages",
        "engine_called": False,
        "pages_total": None,
    }


def fx_truncated() -> tuple[bytes, dict]:
    """열기 실패: 3쪽 문서의 앞 1/3 만(xref·trailer 잘림, 쪽 트리는 /Count 3) → open_failed(/Count 0 아님)."""
    full = _text_doc("truncated", pages=3).build()
    return full[: len(full) // 3], {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "conversion_error",
        "failure_code": "open_failed",
        "engine_called": False,
        "pages_total": None,
    }


def fx_empty_file() -> tuple[bytes, dict]:
    return b"", {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "conversion_error",
        "failure_code": "empty_file",
        "engine_called": False,
        "pages_total": None,
    }


def fx_html_as_pdf() -> tuple[bytes, dict]:
    """magic 이 PDF 가 아님(상류가 놓친 응답 쪽) → not_pdf."""
    return (
        b"<!DOCTYPE html>\n<html><head><title>error</title></head><body>not found</body></html>\n",
        {
            "page_classes": None,
            "file_class": "broken",
            "exclude_reason": "conversion_error",
            "failure_code": "not_pdf",
            "engine_called": False,
            "pages_total": None,
            "magic": "html",
        },
    )


def fx_parts() -> tuple[bytes, dict]:
    """S-parts: 쪽마다 머리말(위 5% 띠)·꼬리말·쪽 번호 「- 217 -」(아래 5% 띠), 문장이 쪽 1 끝 → 쪽 2 첫 줄로 이어짐.
    인쇄 쪽 번호 217·218·219 = 물리 쪽 − 216(3쪽 모두 같은 차이 → label)."""
    d = Doc("parts")
    d.font_t3("K1", allchars(HEADER, FOOTER, CROSS_A, CROSS_B, *PARAS, "- 0123456789 -"))
    bodies = {1: [PARAS[0], CROSS_A], 2: [CROSS_B, PARAS[1]], 3: [PARAS[2], PARAS[3]]}
    for k in (1, 2, 3):
        c = line(d, 56, 815, HEADER)
        y = 760.0
        for p in bodies[k]:
            for ln in wrap(p, 480):
                c += line(d, 56, y, ln)
                y -= LEAD
            y -= PARA_GAP
        c += line(d, 56, 34, FOOTER) + line(d, 280, 18, f"- {216 + k} -")
        d.page(c)
    kept = {
        k: {
            "body": bodies[k],
            "label": str(216 + k),
            "header": HEADER,
            "footer": FOOTER,
            "page_number": f"- {216 + k} -",
        }
        for k in (1, 2, 3)
    }
    return d.build(), {
        "page_classes": ["T", "T", "T"],
        "file_class": "text",
        "pages": _pages_exp(kept, {}),
        "cross_page": {"from": 1, "to": 2, "text": CROSS_A + " " + CROSS_B},
    }


def fx_line_ends() -> tuple[bytes, dict]:
    """S-lineends: 여러 줄 문단 셋(줄은 낱말 경계에서 감김, 줄끝 공백 글리프 없음 — 단 둘째 문단 첫 줄만 줄끝에 공백 글리프를 둠).
    기대 줄끝: 블록 안 마지막 줄을 뺀 줄마다 하나. fake 엔진은 블록 안 줄을 공백 하나로 이음 → 도구가 그 공백을 지워야 함."""
    body = [PARAS[0] + " " + PARAS[5], PARAS[2] + " " + PARAS[4], PARAS[3]]
    d = Doc("line_ends")
    d.font_t3("K1", allchars(*body))
    c, y, plines = b"", 780.0, []
    for i, p in enumerate(body):
        ls = wrap(p, 300)
        for j, ln in enumerate(ls):
            s = ln + " " if (i == 1 and j == 0) else ln
            c += line(d, 56, y, s)
            y -= LEAD
        plines.append(ls)
        y -= PARA_GAP
    d.page(c)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "pages": _pages_exp(
            {1: {"body": body, "lines": plines, "trailing_space_line": [1, 0]}}, {}
        ),
    }


def fx_strip() -> tuple[bytes, dict]:
    """S-strip: 본문 가운데 사용자 정의 영역 글자 3개 — fake 엔진이 그 조각을 「▣OCR▣」(텍스트층에 없는 5자)로 바꿈 → 걷어냄 5."""
    first = PARAS[0].split(" ")
    p0 = " ".join(first[:3] + [PUA_RUN] + first[3:])
    body = [p0, *PARAS[1:4]]
    d = Doc("strip")
    d.font_t3("K1", allchars(*body))
    d.page(column(d, body, 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "chars_stripped": 5,
        "flags_include": ["text_stripped"],
        "pua": PUA_RUN,
        "pages": _pages_exp({1: {"body": [p.replace(PUA_RUN, "") for p in body]}}, {}),
    }


def fx_legacy() -> tuple[bytes, dict]:
    """S-legacy: 10쪽, 쪽마다 공백 아닌 글자 30~199(옛 선별 규칙 — 쪽당 < 200자인 쪽 ≥ 90% → 스캔으로 봄; 새 규칙 ≥ 30자 → T)."""
    d = Doc("legacy_short")
    d.font_t3("K1", allchars(*SHORT))
    for _ in range(10):
        d.page(column(d, SHORT, 56, 780, 480)[0])
    n = len(nonspace("".join(SHORT)))
    assert 30 <= n < 200, n
    kept = {k: {"body": SHORT} for k in range(1, 11)}
    return d.build(), {
        "page_classes": ["T"] * 10,
        "file_class": "text",
        "page_nonspace_chars": n,
        "pages": _pages_exp(kept, {}),
        "legacy": {
            "exclude_reason": "ocr_only",
            "flags_include": ["ocr_only", "prior_ocr_only"],
            "pages_excluded": {str(k): "ocr_only_file" for k in range(1, 11)},
        },
    }


def fx_long_text() -> tuple[bytes, dict]:
    """옛 선별 규칙에 걸리지 않는 대조(쪽마다 200자 넘음) — S-legacy 의 revive=false 실행에서도 변환."""
    d = Doc("long_text")
    d.font_t3("K1", allchars(*PARAS))
    for _ in range(2):
        d.page(column(d, PARAS[:6], 56, 780, 480)[0])
    assert len(nonspace("".join(PARAS[:6]))) >= 200
    return d.build(), {
        "page_classes": ["T", "T"],
        "file_class": "text",
        "pages": _pages_exp({1: {"body": PARAS[:6]}, 2: {"body": PARAS[:6]}}, {}),
    }


def _digits_text(k: int) -> list[str]:
    toks = []
    for i in range(70):
        v = (k * 997 + i * 131) % 10000
        toks.append(f"{v // 100}.{v % 100:02d}" if i % 3 else f"({v % 50 + 1970}),")
        if i % 7 == 0:
            toks.append("ab")
    return [" ".join(toks[j : j + 12]) for j in range(0, len(toks), 12)]


def fx_hangul_missing() -> tuple[bytes, dict]:
    """S-hangul: 한국어 방식 문서인데 한글 글리프가 빠지고 숫자·문장부호만 남음(쪽은 T — 숫자가 30% 넘어 「글자 빠짐」 쪽 규칙 밖).
    파일: 글자 ≥ 1000, 한글 < 5%, 글자 비율 < 0.75 → hangul_missing → ocr_only."""
    d = Doc("hangul_missing")
    texts = [_digits_text(k) for k in range(4)]
    d.font_t3("K1", allchars(*["".join(t) for t in texts]))
    total = 0
    for t in texts:
        d.page(column(d, t, 56, 780, 480)[0])
        s = nonspace("".join(t))
        total += len(s)
        assert sum(ch.isdigit() for ch in s) / len(s) >= 0.3, s
    assert total >= 1000, total
    return d.build(), {
        "page_classes": ["T"] * 4,
        "file_class": "hangul_missing",
        "exclude_reason": "ocr_only",
        "flags_include": ["ocr_only"],
        "engine_called": False,
        "pages": _pages_exp({}, {k: "ocr_only_file" for k in range(1, 5)}),
    }


def fx_nfd() -> tuple[bytes, dict]:
    """S-nfd: ToUnicode 가 한글 음절을 NFD(첫가끝 자모열)로 적음 → 출력은 NFC."""
    body = PARAS[:4]
    chars = allchars(*body)
    umap = {ch: unicodedata.normalize("NFD", ch) for ch in set(chars) if "가" <= ch <= "힣"}
    d = Doc("nfd")
    d.font_t3("K1", chars, umap=umap)
    d.page(column(d, body, 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "pages": _pages_exp({1: {"body": body}}, {}),
    }


def fx_long_40p() -> tuple[bytes, dict]:
    """S-engine-fault range: 40쪽(재시도는 30쪽 범위 — 1~30 · 31~40)."""
    d = Doc("long_40p")
    d.font_t3("K1", allchars(*PARAS))
    kept = {}
    for k in range(1, 41):
        body = [PARAS[k % 7], PARAS[(k + 3) % 7]]
        d.page(column(d, body, 56, 780, 480)[0])
        kept[k] = {"body": body}
    return d.build(), {
        "page_classes": ["T"] * 40,
        "file_class": "text",
        "pages": _pages_exp(kept, {}),
    }


def _png(w: int = 4, h: int = 4) -> bytes:
    def chunk(t: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + t
            + data
            + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + bytes((x * 60 + y * 30) & 255 for x in range(w)) for y in range(h))
    # zlib 판본 차이를 피하려고 무압축 deflate 블록을 손으로 씀(BTYPE=00)
    z = (
        b"\x78\x01"
        + b"\x01"
        + struct.pack("<HH", len(raw), len(raw) ^ 0xFFFF)
        + raw
        + struct.pack(">I", zlib.adler32(raw) & 0xFFFFFFFF)
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", z)
        + chunk(b"IEND", b"")
    )


def fx_image_png() -> tuple[bytes, dict]:
    """형식 image 행(PDF 아님) — 열지 않고 ocr_only(파일 판정 image_only), pages_total null·pages_excluded []."""
    return _png(), {
        "ext": "png",
        "format": "image",
        "magic": "png",
        "page_classes": None,
        "file_class": "image_only",
        "exclude_reason": "ocr_only",
        "flags_include": ["ocr_only"],
        "engine_called": False,
        "pages_total": None,
        "pages": _pages_exp({}, {}),
    }


def fx_crop_outside() -> tuple[bytes, dict]:
    """자르기 상자(CropBox) 밖 글자 쪽: 쪽 위 절반만 보이게 자르고, 아래 절반(자르기 상자 밖)에 글을 더 그림 — 그 글은 텍스트층에서 빠져야 함(판 1.2, 기준선)."""
    inside, outside = PARAS[:3], [PARAS[4], PARAS[5]]
    d = Doc("crop_outside")
    d.font_t3("K1", allchars(*inside, *outside))
    top, _, _ = column(d, inside, 56, 780, 480)
    low, _, _ = column(d, outside, 56, 300, 480)
    d.page(top + low, crop=(0, 421, PAGE_W, PAGE_H))
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "outside_crop": outside,
        "pages": _pages_exp({1: {"body": inside}}, {}),
    }


FFFE = "\ufffe"


def fx_fffe_glyph(name: str = "fffe_glyph", value: str = FFFE) -> tuple[bytes, dict]:
    """U+FFFE(판 1.2)·U+FFFF(판 1.3) 글리프 쪽: 몇 글자의 ToUnicode 가 비문자 — 정규화로 공백(깨짐 아님, T, 격리 안 됨).
    출력에는 그 글자가 없어야 함(pdf2md.no_control_chars)."""
    marks = "\u2460\u2461\u2462\u2463"  # 그릴 때만 쓰는 자리 글자 — ToUnicode 를 U+FFFE 로 적음
    first = PARAS[0].split(" ")
    body = [" ".join(first[:2] + [marks[:2]] + first[2:5] + [marks[2:]] + first[5:]), *PARAS[1:4]]
    d = Doc(name)
    d.font_t3("K1", allchars(*body), umap={ch: value for ch in marks})
    d.page(column(d, body, 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "fffe_glyphs": len(marks),
        "pages": _pages_exp(
            {1: {"body": [p.replace(marks[:2], "").replace(marks[2:], "") for p in body]}}, {}
        ),
    }


def fx_dead_encrypt() -> tuple[bytes, dict]:
    """옛 트레일러 /Encrypt 가 묻힌 비암호 PDF: 마지막 xref·trailer 는 암호가 없고, 그 앞에 어디서도 가리키지 않는 옛 개정판 꼬리
    (보안 처리기 사전 + /Encrypt 를 든 trailer)가 남아 있음. 바이트 grep 으로 판정하면 encrypted 로 잘못 나옴(음성 재료)."""
    d = _text_doc("dead_encrypt")
    dead = (
        b"9990 0 obj\n<< /Filter /HLSW:TYP6 /V 2 /R 3 /Length 128 /P -3904 >>\nendobj\n"
        b"xref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 9991 /Root 1 0 R /Encrypt 9990 0 R >>\nstartxref\n0\n%%EOF\n"
    )
    return d.build(dead_section=dead), {
        "page_classes": ["T", "T"],
        "file_class": "text",
        "encrypted_standard": False,
        "pages": _pages_exp({1: {"body": PARAS[0:4]}, 2: {"body": PARAS[1:5]}}, {}),
    }


def fx_count_negative() -> tuple[bytes, dict]:
    """쪽 트리 /Count -1(쪽 수 음수): pdfium 은 열지 못하면서 **오류 코드를 새로 쓰지 않는다**(㉠ 2026-10-23 — 앞 파일이 DRM 이면 5,
    암호면 4 가 남음). 계약 판 1.3 은 「쪽 수 음수 문서도 순서와 무관하게 같은 사유」만 정함 — 표의 문언(/Count 0)으로는 open_failed,
    쪽 0 꼴로 보면 zero_pages(둘 다 받음 — failure_code_alt). 오류 코드를 근거로 쓰면 순서에 따라 drm·password 로 바뀜."""
    return Doc("count_negative").build().replace(b"/Count 0", b"/Count -1"), {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "conversion_error",
        "failure_code": "open_failed",
        "failure_code_alt": ["zero_pages"],
        "engine_called": False,
        "pages_total": None,
    }


def fx_pages_missing() -> tuple[bytes, dict]:
    """모든 쪽 추출 예외: 쪽 트리는 /Count 1 인데 쪽 객체가 없음 — pdfium 은 문서를 열지만 쪽을 읽지 못함(쪽 판정 E) → 판 1.3 extract_failed."""
    return Doc("pages_missing").build(kids_override=(b"", 1)), {
        "page_classes": None,
        "file_class": "broken",
        "exclude_reason": "conversion_error",
        "failure_code": "extract_failed",
        "engine_called": False,
        "pages_total": None,
    }


ESCAPE_BODY = [
    "원천 글자에 처음부터 &lt;!-- 꼴과 &amp; 가 들어 있는 문단이다. 진짜 <!-- 주석 --> 꼴도 있다.",
    "# 줄머리 샵으로 시작하는 문단이다.",
    "\\# 줄머리 역슬래시 샵으로 시작하는 문단이다.",
    "``` 줄머리 백틱 셋으로 시작하는 문단이다.",
]


def fx_escape_lookalike() -> tuple[bytes, dict]:
    """판 1.3: 렌더 되돌림 표(§3.5.1)와 닮은 글이 원천에 처음부터 있는 문서 — `&lt;!--`·`&amp;`·줄머리 `#`·`\\#`·백틱 셋.
    렌더는 진짜 `<!--` 만 `&lt;!--` 로, 줄머리 `#`·백틱 셋은 역슬래시로 막는다. text_layer_only 되돌림이 원천 글을 렌더 결과로
    오인하면 doc_check 로 격리됨 — 격리되지 않아야 함."""
    d = Doc("escape_lookalike")
    d.font_t3("K1", allchars(*ESCAPE_BODY))
    d.page(column(d, ESCAPE_BODY, 56, 780, 480)[0])
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "escape": True,
        "pages": _pages_exp({1: {"body": ESCAPE_BODY}}, {}),
    }


TABLE = [["항목", "값", "비고"], ["첫째", "12", "합성"], ["둘째", "34", "자료"]]
FORMULA = "y = a x + b"


def fx_table_formula() -> tuple[bytes, dict]:
    """S-engine(실엔진) 재료: 문단 + 선으로 그린 3×3 표 + 별행 수식 꼴 한 줄 + 문단. fake 엔진 시험(FULL_SET)에는 넣지 않음 —
    표·수식 블록 판정은 실엔진 몫이라 정답 본문 순서를 단정하지 않고, 텍스트층에 없는 글자 없음·블록 type 만 본다."""
    cells = [c for row in TABLE for c in row]
    d = Doc("table_formula")
    d.font_t3("K1", allchars(PARAS[0], PARAS[1], FORMULA, *cells))
    c, _, y = column(d, [PARAS[0]], 56, 780, 480)
    top = y - 10
    x0, cw, rh = 100.0, 120.0, 24.0
    grid = b"0.5 w\n"
    for i in range(4):
        grid += b"%g %g m %g %g l S\n" % (x0, top - i * rh, x0 + 3 * cw, top - i * rh)
        grid += b"%g %g m %g %g l S\n" % (x0 + i * cw, top, x0 + i * cw, top - 3 * rh)
    for r, row in enumerate(TABLE):
        for k, t in enumerate(row):
            c += line(d, x0 + k * cw + 8, top - (r + 1) * rh + 8, t)
    y = top - 3 * rh - 30
    c += line(d, 250, y, FORMULA)
    body, _, _ = column(d, [PARAS[1]], 56, y - 30, 480)
    d.page(c + grid + body)
    allowed = [PARAS[0], *cells, FORMULA, PARAS[1]]
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "pages": _pages_exp({1: {"body": allowed}}, {}),
        "engine_only": True,
    }


LATIN = [
    "This synthetic document tests the conversion tool. Words and pages are placed by a generator so the result can be compared.",
    "The first paragraph sits at the top of the left column. Sentences are short and words are separated by single spaces.",
    "The second paragraph explains how samples are chosen. Running the same input twice must give the same output bytes.",
    "The third paragraph is the last one before the right column. If the reading order changes the test fails at once.",
    "The fourth paragraph opens the right column. It starts a little lower than the left column on purpose.",
    "The fifth paragraph is plain body text without tables or figures. Line breaks and spacing are recorded as well.",
]
LATIN_TABLE = [["Item", "Value", "Note"], ["first", "12", "synthetic"], ["second", "34", "sample"]]
LATIN_FORMULA = "y = a x + b"


def fx_latin_two_column() -> tuple[bytes, dict]:
    """S-engine(실엔진) 재료: 실제 글자 모양이 그려지는 라틴 2단 쪽 2개(Type3 사각형 글리프는 VLM 이 글로 보지 않음 — 2026-10-23 standard ㉠).
    쪽 2 에는 선으로 그린 3×3 표와 별행 수식 꼴 한 줄. fake 묶음에는 넣지 않음."""
    d = Doc("latin_two_column")
    d.font_latin("H1")
    left, _, _ = column(d, LATIN[:3], 56, 780, 230, font="H1")
    right, _, _ = column(d, LATIN[3:6], 310, 760, 230, font="H1")
    d.page(left + right)
    c, _, y = column(d, [LATIN[0]], 56, 780, 480, font="H1")
    top = y - 10
    x0, cw, rh = 100.0, 120.0, 24.0
    grid = b"0.5 w\n"
    for i in range(4):
        grid += b"%g %g m %g %g l S\n" % (x0, top - i * rh, x0 + 3 * cw, top - i * rh)
        grid += b"%g %g m %g %g l S\n" % (x0 + i * cw, top, x0 + i * cw, top - 3 * rh)
    for r, row in enumerate(LATIN_TABLE):
        for k, t in enumerate(row):
            c += line(d, x0 + k * cw + 8, top - (r + 1) * rh + 8, t, font="H1")
    y = top - 3 * rh - 30
    c += line(d, 250, y, LATIN_FORMULA, font="H1")
    body, _, _ = column(d, [LATIN[1]], 56, y - 30, 480, font="H1")
    d.page(c + grid + body)
    cells = [x for row in LATIN_TABLE for x in row]
    kept = {
        1: {"body": LATIN[:6], "column_switches": 1},
        2: {"body": [LATIN[0], *cells, LATIN_FORMULA, LATIN[1]]},
    }
    return d.build(), {
        "page_classes": ["T", "T"],
        "file_class": "text",
        "pages": _pages_exp(kept, {}),
        "engine_only": True,
        "script": "latin",
    }


AMP_CELLS = [["R&D", "Q&A"], ["가<나", 'x"y']]
AMP_BODY = "표 칸에 엔티티로 바뀌는 글자가 든 문서이다. 본문은 한글만 쓴다."


def fx_table_amp() -> tuple[bytes, dict]:
    """감사 PD41: 표 칸 글자 `&`·`<`·`"`(원천 R&D·Q&A) — 렌더가 엔티티로 바꾼 것을 text_layer_only 가 되돌려 세야 격리되지 않음.
    본문은 한글만(라틴 a·m·p·; 가 다른 곳에 없어야 되돌림 누락이 드러남). 가짜 엔진은 표를 내지 않으므로 시험이 표 블록을 직접 지음 —
    표 영역 = 아래 table_box(pt, 원점 왼쪽 아래), 본문 영역 = body_box."""
    cells = [c for row in AMP_CELLS for c in row]
    d = Doc("table_amp")
    d.font_t3("K1", allchars(AMP_BODY, *cells))
    c = line(d, 56, 780, AMP_BODY)
    x0, cw, rh, top = 100.0, 150.0, 30.0, 640.0
    for r, row in enumerate(AMP_CELLS):
        for k, t in enumerate(row):
            c += line(d, x0 + k * cw + 10, top - (r + 1) * rh + 10, t)
    d.page(c)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "engine_only": True,
        "table_box": [x0 - 5, top - 2 * rh - 5, x0 + 2 * cw + 5, top + 5],
        "body_box": [50, 770, 560, 795],
        "cells": AMP_CELLS,
        "body": AMP_BODY,
        "pages": _pages_exp({1: {"body": [AMP_BODY, *cells]}}, {}),
    }


LS_TITLE = "서   론"  # 글자 사이를 공백 글리프로 벌린 제목(KCI 꼴 「서 론」)
LS_TOC = [
    "제1장 총칙 ………………… 3",
    "  제1절 목적 …………… 12",
    "  제2절 정의 …………… 27",
]  # 목차(점 리더·줄머리 들여쓰기 공백)
LS_SPLIT = "종이류에 글자 번짐이 있다. 끝 문장이다."  # 앞 13자(「…있」)에서 줄이 끊김 — 낱말 가운데
LS_PARA = [
    "휘발성 폭발성이 강하고 유독성 성질이 강하고 종이류에 글자 번짐이 있다. 같은 문단의 둘째 문장은 줄을 넘어간다.",
    "유독성이 약하고 종이류에 글자 번짐이 없다. 이 문단도 여러 줄로 감기고 줄머리마다 공백 글리프가 하나씩 있다.",
]


def fx_line_spaces() -> tuple[bytes, dict]:
    """사전 파일럿 회귀(2026-10-23, 실데이터 70편이 pdf2md.line_end_spaces 로 막힘): ① 글자 사이를 벌린 제목 ② 점 리더·들여쓰기 공백이 든 목차
    ③ **줄머리에 공백 글리프가 있는** 여러 줄 문단(매뉴얼 꼴 — 다음 줄의 줄머리 공백이 앞 줄 끝 공백으로 잘못 붙던 자리) ④ 낱말 가운데서 끊긴 줄.
    기대: postcheck 통과, 엔진이 끼운 줄끝 공백은 지워짐(줄끝 공백은 그 줄 끝에 공백 글리프가 있을 때만)."""
    d = Doc("line_spaces")
    d.font_t3("K1", allchars(LS_TITLE, *LS_TOC, *LS_PARA, LS_SPLIT))
    c = line(d, 250, 800, LS_TITLE)
    y = 770.0
    for t in LS_TOC:
        c += line(d, 56, y, t)
        y -= LEAD
    y -= PARA_GAP + 10
    plines = []
    for p in LS_PARA:
        ls = wrap(p, 300)
        for ln in ls:
            c += line(d, 56, y, " " + ln)  # 줄머리 공백 글리프
            y -= LEAD
        plines.append(ls)
        y -= PARA_GAP
    # 낱말 가운데서 끊긴 두 줄(앞 줄 끝 공백 없음)
    c += line(d, 56, y, LS_SPLIT[:13]) + line(d, 56, y - LEAD, LS_SPLIT[13:])
    d.page(c)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "solo": True,
        "pages": _pages_exp(
            {1: {"body": [LS_TITLE, *LS_TOC, *LS_PARA, LS_SPLIT], "para_lines": plines}}, {}
        ),
    }


TML_CELLS = [
    ["확인에|필요한", "값"],
    ["둘째", "칸"],
]  # 「|」 = 칸 안 줄바꿈(텍스트층 줄 둘, 경계 공백 없음)
TML_BODY = "표 칸 안에서 줄이 바뀌는 문서이다. 본문은 한 줄이다."


def fx_table_multiline() -> tuple[bytes, dict]:
    """판 1.7: 표 칸 안 「확인에⏎필요한」(텍스트층 두 줄, 경계 공백 없음) — 칸 안도 줄끝 규칙(공백 없음·line_ends 기록). 가짜 엔진은 표를
    내지 않으므로 시험이 엔진 결과 캐시에 표 블록을 지어 넣음(table_box·body_box = pt, 원점 왼쪽 아래)."""
    flat = [c.replace("|", "") for row in TML_CELLS for c in row]
    d = Doc("table_multiline")
    d.font_t3("K1", allchars(TML_BODY, *flat))
    c = line(d, 56, 780, TML_BODY)
    x0, cw, rh, top = 100.0, 150.0, 40.0, 640.0
    for r, row in enumerate(TML_CELLS):
        for k, t in enumerate(row):
            parts = t.split("|")
            for j, seg in enumerate(parts):
                c += line(d, x0 + k * cw + 10, top - r * rh - 14 - j * 12, seg)
    d.page(c)
    return d.build(), {
        "page_classes": ["T"],
        "file_class": "text",
        "engine_only": True,
        "table_box": [x0 - 5, top - 2 * rh - 5, x0 + 2 * cw + 5, top + 5],
        "body_box": [50, 770, 560, 795],
        "cells": TML_CELLS,
        "body": TML_BODY,
        "pages": _pages_exp({1: {"body": [TML_BODY, *flat]}}, {}),
    }


FIXTURES = {
    "two_column": fx_two_column,
    "two_column_interleaved": fx_two_column_interleaved,
    "spacing_mix": fx_spacing_mix,
    "spacing_fail": fx_spacing_fail,
    "cid_broken": fx_cid_broken,
    "t3_no_tounicode": fx_t3_no_tounicode,
    "space_glyph": fx_space_glyph,
    "invisible_text": fx_invisible_text,
    "mixed_10p": fx_mixed_10p,
    "scan_only": fx_scan_only,
    "ocr_layer": fx_ocr_layer,
    "encrypted_owneronly": fx_encrypted_owneronly,
    "encrypted_userpw": fx_encrypted_userpw,
    "drm": fx_drm,
    "zero_pages": fx_zero_pages,
    "truncated": fx_truncated,
    "empty_file": fx_empty_file,
    "html_as_pdf": fx_html_as_pdf,
    "parts": fx_parts,
    "line_ends": fx_line_ends,
    "strip": fx_strip,
    "legacy_short": fx_legacy,
    "long_text": fx_long_text,
    "hangul_missing": fx_hangul_missing,
    "nfd": fx_nfd,
    "long_40p": fx_long_40p,
    "image_png": fx_image_png,
    "crop_outside": fx_crop_outside,
    "fffe_glyph": fx_fffe_glyph,
    "dead_encrypt": fx_dead_encrypt,
    "count_negative": fx_count_negative,
    "table_formula": fx_table_formula,
    "latin_two_column": fx_latin_two_column,
    "pages_missing": fx_pages_missing,
    "escape_lookalike": fx_escape_lookalike,
    "table_amp": fx_table_amp,
    "line_spaces": fx_line_spaces,
    "table_multiline": fx_table_multiline,
}


def build_all() -> dict[str, tuple[bytes, dict]]:
    out = {}
    for name, fn in FIXTURES.items():
        data, exp = fn()
        exp = dict(exp)
        exp.setdefault("format", "pdf")
        exp.setdefault(
            "magic",
            "pdf" if data.startswith(b"%PDF-") else ("unknown" if not data else exp.get("magic")),
        )
        exp.setdefault("exclude_reason", None)
        exp.setdefault("failure_code", None)
        exp.setdefault("engine_called", exp["exclude_reason"] is None)
        exp.setdefault("flags_include", [])
        if "pages_total" not in exp:
            exp["pages_total"] = len(exp["page_classes"]) if exp.get("page_classes") else None
        exp["file"] = f"{name}.{exp.pop('ext', 'pdf')}"
        exp["size"] = len(data)
        exp["sha256"] = hashlib.sha256(data).hexdigest()
        out[name] = (data, exp)
    return out


def expect_doc(built: dict[str, tuple[bytes, dict]]) -> dict:
    return {
        "generator_version": GENERATOR_VERSION,
        "fixtures": {k: v[1] for k, v in sorted(built.items())},
    }


def write(out_dir: Path, names: list[str] | None = None) -> dict:
    """fixture 를 out_dir 에 쓰고 기대 문서를 돌려줌(EXPECT.json 도 함께 씀)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    built = build_all()
    for name, (data, exp) in built.items():
        if names is None or name in names:
            (out_dir / exp["file"]).write_bytes(data)
    doc = expect_doc(built)
    (out_dir / "EXPECT.json").write_text(_dump(doc), encoding="utf-8")
    return doc


def _dump(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make_pdfs")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", action="store_true")
    g.add_argument("--write-expect", action="store_true")
    a = ap.parse_args(argv)
    if a.out:
        doc = write(a.out)
        print(f"fixture {len(doc['fixtures'])}개 → {a.out}")
        return 0
    now = _dump(expect_doc(build_all()))
    if a.write_expect:
        EXPECT_PATH.write_text(now, encoding="utf-8")
        print(f"EXPECT.json 다시 씀 → {EXPECT_PATH}")
        return 0
    old = EXPECT_PATH.read_text(encoding="utf-8") if EXPECT_PATH.exists() else ""
    if old != now:
        print(
            "생성기 출력이 커밋된 EXPECT.json 과 다르다 — 생성기를 고쳤으면 --write-expect 로 다시 쓰고 차이를 본 뒤 커밋",
            file=sys.stderr,
        )
        return 1
    print("EXPECT.json 과 같음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
