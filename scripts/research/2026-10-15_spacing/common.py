"""Shared helpers for the 2026-10-15 spacing benchmark (research only).

Porting target: pdf2md (geometric respacing), prep (model respacing, detector, offset map).
"""
import re
import unicodedata

import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)

HG = re.compile(r"[가-힣]+")
HG_CHAR = re.compile(r"[가-힣]")


# ----------------------------------------------------------------------------
# quality proxies
# ----------------------------------------------------------------------------
def toklen(t: str) -> float:
    """mean hangul-run length of whitespace tokens (same as doc_screen s3 'toklen' proxy):
    mean length of maximal hangul runs."""
    toks = HG.findall(t)
    return sum(map(len, toks)) / max(len(toks), 1)


def eojeol_len(t: str) -> float:
    """mean length (chars) of whitespace tokens that contain hangul."""
    toks = [w for w in t.split() if HG_CHAR.search(w)]
    return sum(map(len, toks)) / max(len(toks), 1)


def single_ratio(t: str) -> float:
    toks = [w for w in t.split() if HG_CHAR.search(w)]
    return sum(len(HG.sub("", w)) == 0 and len(w) == 1 for w in toks) / max(len(toks), 1)


def hg_single_ratio(t: str) -> float:
    """share of whitespace tokens that are exactly one hangul syllable."""
    toks = [w for w in t.split() if HG_CHAR.search(w)]
    return sum(len(w) == 1 for w in toks) / max(len(toks), 1)


# ----------------------------------------------------------------------------
# geometric extraction
# ----------------------------------------------------------------------------
def geom_page(page, ratio=0.15, keep_space_glyphs=True, mode="gap", rawdict=None):
    """Re-extract one page from rawdict, inserting ' ' where the horizontal gap between
    consecutive glyph boxes in a line exceeds ratio * font size.

    keep_space_glyphs=False drops existing ' ' glyphs (used to build a gold test from
    correctly-spaced PDFs: the gap that a space glyph occupied must be re-detected).
    mode='gap'   : gap = x0(cur) - x1(prev)
    mode='pitch' : additionally insert a space when the cur glyph jumps backwards
                   (x0(cur) < x0(prev) - size) -> treated as a segment break, not reordered.
    Returns text with the same block/line layout as page.get_text('text').
    """
    raw = rawdict if rawdict is not None else page.get_text("rawdict")
    out = []
    for b in raw["blocks"]:
        if b.get("type", 0) != 0:
            continue
        for l in b.get("lines", []):
            prev_x1 = None
            prev_x0 = None
            s = []
            for sp in l["spans"]:
                size = sp["size"] or 10.0
                for ch in sp["chars"]:
                    c = ch["c"]
                    if c == " " or c == " " or c == "　":
                        if keep_space_glyphs:
                            if s and s[-1] != " ":
                                s.append(" ")
                        # a dropped/kept space glyph still advances the pen
                        prev_x1 = ch["bbox"][2] if keep_space_glyphs else prev_x1
                        continue
                    x0, x1 = ch["bbox"][0], ch["bbox"][2]
                    if prev_x1 is not None and s and s[-1] != " ":
                        gap = x0 - prev_x1
                        if gap > ratio * size:
                            s.append(" ")
                        elif mode == "pitch" and prev_x0 is not None and x0 < prev_x0 - size:
                            s.append(" ")
                    s.append(c)
                    prev_x1, prev_x0 = x1, x0
            out.append("".join(s))
        out.append("")  # block separator, mimics get_text('text')
    return "\n".join(out)


def default_page(page):
    return page.get_text("text")


# ----------------------------------------------------------------------------
# boundary evaluation
# ----------------------------------------------------------------------------
def boundaries(text: str):
    """Return (chars, set_of_space_boundaries, set_of_newline_positions).
    chars: list of non-whitespace chars. boundary i means a space between chars[i-1] and chars[i].
    Newline boundaries are reported separately (excluded from scoring)."""
    chars = []
    sp = set()
    nl = set()
    pend = None
    for c in text:
        if c == "\n":
            pend = "n"
        elif c.isspace():
            if pend is None:
                pend = "s"
        else:
            if chars and pend == "s":
                sp.add(len(chars))
            elif chars and pend == "n":
                nl.add(len(chars))
            chars.append(c)
            pend = None
    return chars, sp, nl


def score(gold: str, pred: str):
    """space-boundary TP/FP/FN within lines + eojeol counts. Requires identical non-space chars."""
    gc, gs, gn = boundaries(gold)
    pc, ps, pn = boundaries(pred)
    if gc != pc:
        return None
    # score only positions not at gold newline
    ps = ps - gn
    gs = gs - gn
    tp = len(gs & ps)
    fp = len(ps - gs)
    fn = len(gs - ps)
    # eojeol accuracy: gold words (split by space or newline) whose both edges and interior match
    cuts_g = sorted(gs | gn | {0, len(gc)})
    allp = ps | gn
    ok = 0
    tot = 0
    for a, b in zip(cuts_g, cuts_g[1:]):
        tot += 1
        if (a == 0 or a in allp) and (b == len(gc) or b in allp) and not any(i in allp for i in range(a + 1, b)):
            ok += 1
    return dict(tp=tp, fp=fp, fn=fn, eo_ok=ok, eo_tot=tot, n=len(gc))


def strip_spaces(text: str, keep_prob=0.0, rng=None):
    """remove intra-line spaces; keep_prob>0 keeps each space with that probability (partial loss)."""
    out = []
    for line in text.split("\n"):
        if keep_prob <= 0:
            out.append(re.sub(r"[ \t 　]+", "", line))
        else:
            parts = re.split(r"[ \t 　]+", line)
            s = parts[0]
            for p in parts[1:]:
                s += (" " if rng.random() < keep_prob else "") + p
            out.append(s)
    return "\n".join(out)


def norm_line_spaces(text: str):
    """collapse runs of spaces, strip line ends (gold normalisation)."""
    lines = [re.sub(r"[ \t 　]+", " ", l).strip() for l in text.split("\n")]
    return "\n".join(lines)


def nfc(s):
    return unicodedata.normalize("NFC", s)


# ----------------------------------------------------------------------------
# protected-term pass (statute names etc.): force official internal spacing
# ----------------------------------------------------------------------------
class TermProtector:
    def __init__(self, terms, min_len=4):
        self.forms = {}
        for t in terms:
            k = t.replace(" ", "")
            if len(k) >= min_len and k not in self.forms:
                self.forms[k] = t
        self.first = {}
        for k in self.forms:
            self.first.setdefault(k[:2], []).append(k)
        for v in self.first.values():
            v.sort(key=len, reverse=True)

    def __call__(self, text):
        chars, sp, nl = boundaries(text)
        s = "".join(chars)
        n = len(s)
        newsp = set(sp)
        i = 0
        while i < n - 1:
            cands = self.first.get(s[i:i + 2])
            hit = None
            if cands and (i == 0 or i in sp or i in nl or not HG_CHAR.match(s[i - 1])):
                for k in cands:
                    if s.startswith(k, i) and not any(j in nl for j in range(i + 1, i + len(k))):
                        hit = k
                        break
            if hit:
                form = self.forms[hit]
                pos = i
                for w_i, w in enumerate(form.split(" ")):
                    if w_i:
                        newsp.add(pos)
                    for j in range(pos + 1, pos + len(w)):
                        newsp.discard(j)
                    pos += len(w)
                i += len(hit)
            else:
                i += 1
        return rebuild(text, chars, newsp, nl)


def rebuild(orig, chars, sp, nl):
    out = []
    for i, c in enumerate(chars):
        if i:
            if i in nl:
                out.append("\n")
            elif i in sp:
                out.append(" ")
        out.append(c)
    return "".join(out)
