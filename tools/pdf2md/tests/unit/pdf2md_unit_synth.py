# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""단위 시험용 합성 쪽(PDF 없이 model.PageLayer 를 직접 짓는다)."""

from __future__ import annotations

from pmodel_pdf2md.model import EngineBlock, EnginePage, PageLayer

W, H = 600.0, 800.0


def layer(
    page: int,
    lines: list[tuple[str, float, float]],
    *,
    cw: float = 10.0,
    size: float = 10.0,
    hidden: set[int] | None = None,
) -> PageLayer:
    """lines = [(글, x pt, y pt)] — 글자마다 폭 cw, 줄 끝에 pdfium 이 만든 \\r\\n. hidden = 보이지 않는 줄 번호."""
    t, bx, sz, vis, gen, ln, ob = [], [], [], [], [], [], []
    for li, (txt, x, y) in enumerate(lines):
        cx = x
        for c in txt:
            t.append(c)
            bx.append((cx / W, y / H, (cx + cw * 0.9) / W, (y + size) / H))
            sz.append(size)
            vis.append(not (hidden and li in hidden))
            gen.append(False)
            ln.append(li)
            ob.append(0)
            cx += cw
        for c in "\r\n":
            t.append(c)
            bx.append((0.0, 0.0, 0.0, 0.0))
            sz.append(0.0)
            vis.append(True)
            gen.append(True)
            ln.append(li)
            ob.append(-1)
    return PageLayer(page, W, H, 0, "".join(t), bx, sz, vis, gen, [], ln, ob)


def block(t: str, bbox: tuple[float, float, float, float], content: str = "", **kw) -> EngineBlock:
    return EngineBlock(t, kw.pop("index", 0), bbox, content, **kw)


def epage(page: int, blocks: list[EngineBlock]) -> EnginePage:
    return EnginePage(page, W, H, blocks)
