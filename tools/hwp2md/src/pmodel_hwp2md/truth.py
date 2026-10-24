# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: E701, E702, E741, SIM102, B007, N806, N802, C901 — data-engineer 원본(scripts/research/2026-10-23_hwp2md/truth.py)의 꼴을 그대로 옮김
"""원문 쪽 독립 자(docs/tools/hwp2md.md §4.4, D2-0173 ⑭) — 엔진과 무관하게 원문 글자(공백 뺀 수)·최상위 표 수를 셈.

이식 원본: scripts/research/2026-10-23_hwp2md/truth.py(data-engineer). 바꾼 점: 계측기를 **format 필드로만** 고름(sniff 를 버림 —
D2-0065: 변환기가 실제 용기를 알아내지 않음), 열지 못하면 None. 판정에 쓰지 않음(measure hwp2md.source_ratio 재료).
"""

import re
import struct
import zipfile
import zlib

ENDOFCHAIN = 0xFFFFFFFE
FREESECT = 0xFFFFFFFF


class CFB:
    def __init__(self, data: bytes):
        if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("not cfb")
        self.d = data
        self.ss = 1 << struct.unpack_from("<H", data, 30)[0]
        self.mss = 1 << struct.unpack_from("<H", data, 32)[0]
        nfat, dir_start, _, self.cutoff, mfat_start, nmfat, difat_start, ndifat = (
            struct.unpack_from("<IIIIIIII", data, 44)
        )
        difat = list(struct.unpack_from("<109I", data, 76))
        s = difat_start
        for _ in range(ndifat):
            if s in (ENDOFCHAIN, FREESECT):
                break
            off = self.off(s)
            vals = struct.unpack_from(f"<{self.ss // 4}I", data, off)
            difat += vals[:-1]
            s = vals[-1]
        fat = []
        for s in difat[:nfat]:
            if s in (ENDOFCHAIN, FREESECT):
                continue
            fat += struct.unpack_from(f"<{self.ss // 4}I", data, self.off(s))
        self.fat = fat
        dirb = self.chain(dir_start)
        self.entries = []
        for i in range(len(dirb) // 128):
            e = dirb[i * 128 : (i + 1) * 128]
            nl = struct.unpack_from("<H", e, 64)[0]
            name = e[: max(0, nl - 2)].decode("utf-16le", "replace")
            typ = e[66]
            left, right, child = struct.unpack_from("<III", e, 68)
            start, size = struct.unpack_from("<IQ", e, 116)
            if self.ss == 512:
                size &= 0xFFFFFFFF
            self.entries.append(
                dict(
                    name=name, type=typ, left=left, right=right, child=child, start=start, size=size
                )
            )
        root = self.entries[0]
        self.ministream = (
            self.chain(root["start"])[: root["size"]]
            if root["start"] not in (ENDOFCHAIN, FREESECT)
            else b""
        )
        self.minifat = []
        if nmfat:
            mf = self.chain(mfat_start)
            self.minifat = list(struct.unpack_from(f"<{len(mf) // 4}I", mf, 0))
        self.paths = {}
        self._walk(root["child"], "")

    def off(self, s):
        return (s + 1) * self.ss

    def chain(self, s):
        out = bytearray()
        seen = 0
        while s not in (ENDOFCHAIN, FREESECT) and s < len(self.fat) and seen < 1_000_000:
            o = self.off(s)
            out += self.d[o : o + self.ss]
            s = self.fat[s]
            seen += 1
        return bytes(out)

    def minichain(self, s):
        out = bytearray()
        seen = 0
        while s not in (ENDOFCHAIN, FREESECT) and s < len(self.minifat) and seen < 1_000_000:
            o = s * self.mss
            out += self.ministream[o : o + self.mss]
            s = self.minifat[s]
            seen += 1
        return bytes(out)

    def _walk(self, idx, prefix, depth=0):
        stack = [(idx, prefix)]
        while stack:
            i, pre = stack.pop()
            if i == FREESECT or i >= len(self.entries):
                continue
            e = self.entries[i]
            p = pre + e["name"]
            self.paths[p] = e
            stack.append((e["left"], pre))
            stack.append((e["right"], pre))
            if e["type"] == 1:
                stack.append((e["child"], p + "/"))

    def read(self, path):
        e = self.paths[path]
        if e["size"] < self.cutoff:
            return self.minichain(e["start"])[: e["size"]]
        return self.chain(e["start"])[: e["size"]]


CHAR_CTRL = {0, 10, 13, 24, 25, 26, 27, 28, 29, 30, 31}
TBL_ID = struct.unpack("<I", b" lbt")[0]  # MAKE_4CHID('t','b','l',' ')
FN_ID = struct.unpack("<I", b"  nf")[0]
EN_ID = struct.unpack("<I", b"  ne")[0]


def _records(buf):
    i, n = 0, len(buf)
    while i + 4 <= n:
        h = struct.unpack_from("<I", buf, i)[0]
        i += 4
        tag, lvl, size = h & 0x3FF, (h >> 10) & 0x3FF, (h >> 20) & 0xFFF
        if size == 0xFFF:
            if i + 4 > n:
                break
            size = struct.unpack_from("<I", buf, i)[0]
            i += 4
        yield tag, lvl, buf[i : i + size]
        i += size


def para_text(b):
    """HWP5 PARA_TEXT(UTF-16LE) → 글자. 2026-10-23 고침: 보조 평면 글자(서로게이트 쌍, 예 PUA-A U+F080F)를 한 글자로 합침
    (전에는 code unit 마다 chr() 해 짝 없는 서로게이트 둘로 셌음 — 원문 글자 수 과대)."""
    out = []
    units = []
    i = 0
    n = len(b) // 2

    def flush():
        if units:
            out.append(struct.pack(f"<{len(units)}H", *units).decode("utf-16-le", errors="replace"))
            units.clear()

    while i < n:
        c = struct.unpack_from("<H", b, i * 2)[0]
        if c < 32:
            flush()
            if c in CHAR_CTRL:
                if c in (10, 13):
                    out.append("\n")
                i += 1
            else:
                i += 8
            continue
        units.append(c)
        i += 1
    flush()
    return "".join(out)


def nonspace(s):
    return sum(1 for ch in s if not ch.isspace())


def pua(s):
    """사용자 정의 영역: BMP(U+E000–F8FF) + 보조 PUA-A·B(U+F0000–10FFFD). 2026-10-23 보조 평면 추가."""
    return sum(1 for ch in s if 0xE000 <= ord(ch) <= 0xF8FF or 0xF0000 <= ord(ch) <= 0x10FFFD)


def hwp5_truth(data: bytes):
    c = CFB(data)
    fh = c.read("FileHeader")
    ver = ".".join(str(x) for x in reversed(fh[32:36]))
    prop = struct.unpack_from("<I", fh, 36)[0]
    compressed, encrypted, distribution = bool(prop & 1), bool(prop & 2), bool(prop & 4)
    r = dict(
        kind="hwp5",
        version=ver,
        compressed=compressed,
        encrypted=encrypted,
        distribution=distribution,
    )
    secs = sorted(
        [p for p in c.paths if p.startswith("BodyText/Section")],
        key=lambda p: int(re.sub(r"\D", "", p) or 0),
    )
    r["sections"] = len(secs)
    if encrypted or distribution or not secs:
        r.update(tables_top=None, tables_all=None, text_nonspace=None, pua=None)
        return r
    tt = ta = fn = 0
    txt = []
    for p in secs:
        raw = c.read(p)
        buf = zlib.decompress(raw, -15) if compressed else raw
        for tag, lvl, body in _records(buf):
            if tag == 71 and len(body) >= 4 and struct.unpack_from("<I", body, 0)[0] == TBL_ID:
                ta += 1
                if lvl == 1:
                    tt += 1
            elif (
                tag == 71
                and len(body) >= 4
                and struct.unpack_from("<I", body, 0)[0] in (FN_ID, EN_ID)
            ):
                fn += 1
            elif tag == 67:
                txt.append(para_text(body))
    s = "".join(txt)
    r.update(tables_top=tt, tables_all=ta, notes=fn, text_nonspace=nonspace(s), pua=pua(s))
    return r


_T = re.compile(r"<hp:t(?:\s[^>]*)?>(.*?)</hp:t>", re.S)
_TAG = re.compile(r"<[^>]+>")


def _unesc(s):
    return (
        s.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
        .replace("&amp;", "&")
    )


def hwpx_truth(path):
    z = zipfile.ZipFile(path)
    names = sorted(
        [n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)],
        key=lambda n: int(re.sub(r"\D", "", n)),
    )
    r = dict(
        kind="hwpx",
        sections=len(names),
        encrypted="META-INF/manifest.xml" in z.namelist()
        and b"encryption" in z.read("META-INF/manifest.xml"),
    )
    ta = tt = 0
    ns = 0
    pu = 0
    fn = 0
    for n in names:
        x = z.read(n).decode("utf-8", "replace")
        fn += len(re.findall(r"<hp:(?:footNote|endNote)[\s>]", x))
        # 중첩 깊이: <hp:tbl 열림/닫힘 추적
        depth = 0
        for m in re.finditer(r"<hp:tbl[\s>]|</hp:tbl>", x):
            if m.group(0).startswith("</"):
                depth -= 1
            else:
                ta += 1
                if depth == 0:
                    tt += 1
                depth += 1
        for m in _T.finditer(x):
            s = _unesc(_TAG.sub("", m.group(1)))
            ns += nonspace(s)
            pu += pua(s)
    r.update(tables_top=tt, tables_all=ta, notes=fn, text_nonspace=ns, pua=pu)
    return r


def hml_truth(data: bytes):
    x = data.decode("utf-8", "replace")
    ta = len(re.findall(r"<TABLE[\s>]", x))
    depth = 0
    tt = 0
    for m in re.finditer(r"<TABLE[\s>]|</TABLE>", x):
        if m.group(0).startswith("</"):
            depth -= 1
        else:
            if depth == 0:
                tt += 1
            depth += 1
    body = x.split("<BODY", 1)[-1]
    s = "".join(_unesc(_TAG.sub("", m)) for m in re.findall(r"<CHAR[^>]*>(.*?)</CHAR>", body, re.S))
    return dict(kind="hml", tables_top=tt, tables_all=ta, text_nonspace=nonspace(s), pua=pua(s))


def docx_truth(path):
    z = zipfile.ZipFile(path)
    x = z.read("word/document.xml").decode("utf-8", "replace")
    depth = 0
    tt = ta = 0
    for m in re.finditer(r"<w:tbl>|</w:tbl>", x):
        if m.group(0).startswith("</"):
            depth -= 1
        else:
            ta += 1
            if depth == 0:
                tt += 1
            depth += 1
    s = "".join(_unesc(t) for t in re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", x, re.S))
    return dict(kind="docx", tables_top=tt, tables_all=ta, text_nonspace=nonspace(s), pua=pua(s))


def xlsx_truth(path):
    z = zipfile.ZipFile(path)
    sheets = [n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
    ss = (
        z.read("xl/sharedStrings.xml").decode("utf-8", "replace")
        if "xl/sharedStrings.xml" in z.namelist()
        else ""
    )
    s = "".join(_unesc(t) for t in re.findall(r"<t(?:\s[^>]*)?>(.*?)</t>", ss, re.S))
    cells = sum(len(re.findall(r"<c[\s>]", z.read(n).decode("utf-8", "replace"))) for n in sheets)
    return dict(
        kind="xlsx",
        tables_top=len(sheets),
        tables_all=len(sheets),
        text_nonspace=nonspace(s),
        pua=pua(s),
        cells=cells,
    )


def source_counts(path: str, fmt: str) -> tuple[int | None, int | None]:
    """(원문 글자 수, 원문 최상위 표 수) — 그 형식의 계측기가 열지 못하면 (None, None)."""
    try:
        if fmt == "hwp":
            with open(path, "rb") as fh:
                r = hwp5_truth(fh.read())
        elif fmt == "hwpx":
            r = hwpx_truth(path)
        elif fmt == "hml":
            with open(path, "rb") as fh:
                r = hml_truth(fh.read())
        elif fmt == "docx":
            r = docx_truth(path)
        elif fmt == "xlsx":
            r = xlsx_truth(path)
        else:
            return None, None
    except Exception:  # noqa: BLE001 — 계측기가 그 용기를 열지 못함 = 셀 수 없음(null)
        return None, None
    return r.get("text_nonspace"), r.get("tables_top")
