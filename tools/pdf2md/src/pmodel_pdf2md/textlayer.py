# SPDX-License-Identifier: Apache-2.0
"""pypdfium2 로 PDF 를 열고 쪽마다 텍스트층 글자·쪽 객체 지표를 읽는다(docs/tools/pdf2md.md §2.2.1 ※ 순서 ②③④, §3.2.2).

- 배포 구현의 PDF 라이브러리는 pypdfium2 하나(D2-0024 ④·D2-0174 ⑤). 판은 엔진 환경 lock 과 같아야 함(envcheck).
- 쪽 객체 지표는 census 원형(`work/pdf2md-fixture-scout/measure_pdfium.py` — 합성 14종에서 census 분류와 0/14 어긋남)을
  옮기되, 형식 XObject 안 객체의 상자를 **양식 행렬로 쪽 좌표에 옮겨** 잰다(원형은 양식 좌표 그대로 썼음 — 양식 안에
  그림·글을 담는 PDF 에서 덮음·묻힘이 어긋남). 내용 스트림 바이트(census `cb`)는 pdfium 이 주지 않아 경로 조각 수(`seg`)로 대신.
- 이 모듈은 판정하지 않는다(판정은 triage). 신뢰하지 않는 파일을 연다 — 쪽 하나의 예외는 그 쪽 E 로 가두고 계속.
"""

from __future__ import annotations

import ctypes
from collections.abc import Iterable, Iterator
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as R  # noqa: N812 — pypdfium2 관례 이름

from .model import ByteVerdict, DocOpen, PageLayer
from .pdfbytes import precheck_bytes

GRID = 24  # 그림 덮음 격자(census s02 와 같음)
BIG_IMAGE_SHARE = 0.5  # 「큰 그림」 = 쪽 면적의 이 비율 이상(census s02 와 같음)
MAX_FORM_DEPTH = 15  # 형식 XObject 재귀 깊이(census 원형과 같음)
_HIDDEN_MODES = {3, 7}  # 렌더 모드 3 = 보이지 않음, 7 = 자르기 경로에만 더함(그리지 않음)

_ERR_NAMES = {
    getattr(R, "FPDF_ERR_SUCCESS", 0): "success",
    getattr(R, "FPDF_ERR_UNKNOWN", 1): "unknown",
    getattr(R, "FPDF_ERR_FILE", 2): "file",
    getattr(R, "FPDF_ERR_FORMAT", 3): "format",
    getattr(R, "FPDF_ERR_PASSWORD", 4): "password",
    getattr(R, "FPDF_ERR_SECURITY", 5): "security",
    getattr(R, "FPDF_ERR_PAGE", 6): "page",
}


# ───────────────────────────── 열기(순서 ②③④) ─────────────────────────────


def _open(path: str | Path) -> pdfium.PdfDocument:
    return pdfium.PdfDocument(str(path))


_SENTINEL = getattr(R, "FPDF_ERR_FILE", 2)
_SENTINEL_PATH = b"/nonexistent/pmodel-pdf2md-error-sentinel.pdf"


def _reset_last_error() -> None:
    """pdfium 의 마지막 오류 코드를 「파일 없음(2)」으로 맞춰 둠 — 열기 실패가 코드를 쓰지 않으면 앞 파일의 값이 남는데
    (합성 0쪽·쪽 수 음수 문서 ㉠), 그 값이 보안 방식(5)이면 DRM 으로 잘못 가르게 된다. 계약 판 1.2 의 「파일마다 새 상태에서
    열고 열기 직후에만 읽음」을 프로세스를 새로 띄우지 않고 지키는 법. 실제 파일은 있는 경로라 진짜 오류 2 와 섞이지 않음."""
    R.FPDF_LoadDocument(_SENTINEL_PATH, None)


def open_document(path: str | Path, verdict: ByteVerdict | None = None) -> DocOpen:
    """파일 단위 열기 판정(계약 판 1.2 §2.2.1 ※·§3.1). 순서: ① 바이트(verdict: 0 바이트·magic) ② 빈 사용자 암호로 열기 —
    오류 코드는 **그 열기 직후에만** 읽음 ③ 열렸으면 쪽 수를 직접 셈(0 → zero_pages), 보안 처리기 판 ≥ 0 이면 encrypted_standard
    ④ 못 열었으면: 오류 = 보안 방식(5) → 바이트의 /Encrypt 처리기 이름으로 `password`(/Standard)·`drm:<이름>`·`drm:unknown`,
    그 밖은 바이트 쪽 트리 `/Count 0` 이면 zero_pages, 아니면 open_failed(끝이 잘린 파일 = 오류 3).
    바이트 /Encrypt 는 판정 근거가 아니다(거짓 양성 — 원천 기준선 57편 중 38편). 오류 코드 값은 detail 에 적는다."""
    v = verdict if verdict is not None else precheck_bytes(path)
    if v.failure_code is not None:
        return DocOpen(
            pages_total=None, failure_code=v.failure_code, detail=v.detail, encrypted_standard=False
        )
    _reset_last_error()
    try:
        doc = _open(path)
    except pdfium.PdfiumError:
        code = int(R.FPDF_GetLastError())  # 열기 직후에만 읽음
        if (
            code == _SENTINEL
        ):  # 이번 열기가 오류 코드를 쓰지 않음(0쪽·쪽 트리 이상 — 「성공」 코드 실패)
            code = -1
        detail = f"pdfium 열기 오류 {code}({_ERR_NAMES.get(code, '안 씀')})"
        # 계약 판 1.2 는 「오류 5 → encrypted」만 적었으나 pdfium 은 사용자 암호가 필요한 표준 암호를 오류 4(password)로
        # 실패시킨다(합성 fixture encrypted_userpw ㉠) — 4·5 둘 다 암호 갈래로 봄(보고함).
        if code in (getattr(R, "FPDF_ERR_SECURITY", 5), getattr(R, "FPDF_ERR_PASSWORD", 4)):
            flt = v.encrypt_filter
            if flt == "Standard":
                fc = "password"
            elif flt in (None, "?"):
                fc = "drm:unknown"
            else:
                fc = "drm:" + flt
            return DocOpen(
                pages_total=None, failure_code=fc, detail=detail, encrypted_standard=False
            )
        if v.count_zero:  # 열지 못했으므로 쪽 수는 null(공용 규칙) — 사유만 바이트 쪽 트리로
            return DocOpen(
                pages_total=None, failure_code="zero_pages", detail=detail, encrypted_standard=False
            )
        return DocOpen(
            pages_total=None, failure_code="open_failed", detail=detail, encrypted_standard=False
        )
    try:
        n = len(doc)
        rev = int(R.FPDF_GetSecurityHandlerRevision(doc.raw))
    finally:
        doc.close()
    if n == 0:
        return DocOpen(
            pages_total=0,
            failure_code="zero_pages",
            detail="열렸으나 쪽 0",
            encrypted_standard=False,
        )
    return DocOpen(
        pages_total=n,
        failure_code=None,
        detail=(f"보안 처리기 판 {rev}" if rev >= 0 else None),
        encrypted_standard=rev >= 0,
    )


def inspect(path: str | Path) -> tuple[ByteVerdict, DocOpen]:
    """바이트 확인 + 열기 판정을 한 번에(편의)."""
    v = precheck_bytes(path)
    return v, open_document(path, v)


# ───────────────────────────── 좌표 ─────────────────────────────


def _mat_mul(m: tuple[float, ...], n: tuple[float, ...]) -> tuple[float, ...]:
    """PDF 행렬 [a b c d e f] 곱: 점을 m 으로 옮긴 뒤 n 으로(= m × n)."""
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = n
    return (
        a * a2 + b * c2,
        a * b2 + b * d2,
        c * a2 + d * c2,
        c * b2 + d * d2,
        e * a2 + f * c2 + e2,
        e * b2 + f * d2 + f2,
    )


def _apply(
    m: tuple[float, ...] | None, box: tuple[float, float, float, float]
) -> tuple[float, float, float, float]:
    if m is None:
        return box
    a, b, c, d, e, f = m
    x0, y0, x1, y1 = box
    xs, ys = [], []
    for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
        xs.append(a * x + c * y + e)
        ys.append(b * x + d * y + f)
    return (min(xs), min(ys), max(xs), max(ys))


class _Frame:
    """pdfium 쪽 좌표(pt, 원점 왼쪽 아래) → 표시 쪽 0~1(원점 왼쪽 위, /Rotate 반영)."""

    def __init__(self, page: pdfium.PdfPage):
        self.l, self.b, self.r, self.t = page.get_cropbox()
        self.rot = int(page.get_rotation() or 0) % 360
        self.w = max(self.r - self.l, 1e-9)
        self.h = max(self.t - self.b, 1e-9)

    def contains_center(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return self.l <= cx <= self.r and self.b <= cy <= self.t

    def display_size(self) -> tuple[float, float]:
        return (self.h, self.w) if self.rot in (90, 270) else (self.w, self.h)

    def norm(self, x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
        if self.rot == 90:
            pts = [((y - self.b) / self.h, (x - self.l) / self.w) for x, y in ((x0, y0), (x1, y1))]
        elif self.rot == 180:
            pts = [((self.r - x) / self.w, (y - self.b) / self.h) for x, y in ((x0, y0), (x1, y1))]
        elif self.rot == 270:
            pts = [((self.t - y) / self.h, (self.r - x) / self.w) for x, y in ((x0, y0), (x1, y1))]
        else:
            pts = [((x - self.l) / self.w, (self.t - y) / self.h) for x, y in ((x0, y0), (x1, y1))]
        (ax, ay), (bx, by) = pts
        return (
            round(min(ax, bx), 6),
            round(min(ay, by), 6),
            round(max(ax, bx), 6),
            round(max(ay, by), 6),
        )


# ───────────────────────────── 쪽 객체 ─────────────────────────────


def _addr(h: object) -> int:
    return ctypes.cast(h, ctypes.c_void_p).value or 0


def _walk(page: pdfium.PdfPage) -> Iterator[tuple[int, object, tuple[float, float, float, float]]]:
    """쪽 객체를 그리기 순서대로(형식 XObject 안까지 깊이 우선) — (종류, 핸들, 쪽 좌표 상자)."""

    def rec(parent: object, is_form: bool, mat: tuple[float, ...] | None, depth: int):
        count = R.FPDFFormObj_CountObjects(parent) if is_form else R.FPDFPage_CountObjects(parent)
        for i in range(max(count, 0)):
            ob = R.FPDFFormObj_GetObject(parent, i) if is_form else R.FPDFPage_GetObject(parent, i)
            if not ob:
                continue
            typ = R.FPDFPageObj_GetType(ob)
            fl, fb, fr, ft = ctypes.c_float(), ctypes.c_float(), ctypes.c_float(), ctypes.c_float()
            ok = R.FPDFPageObj_GetBounds(
                ob, ctypes.byref(fl), ctypes.byref(fb), ctypes.byref(fr), ctypes.byref(ft)
            )
            box = (
                _apply(mat, (fl.value, fb.value, fr.value, ft.value))
                if ok
                else (0.0, 0.0, 0.0, 0.0)
            )
            yield typ, ob, box
            if typ == R.FPDF_PAGEOBJ_FORM and depth < MAX_FORM_DEPTH:
                fm = R.FS_MATRIX()
                if R.FPDFPageObj_GetMatrix(ob, ctypes.byref(fm)):
                    own = (fm.a, fm.b, fm.c, fm.d, fm.e, fm.f)
                    sub = own if mat is None else _mat_mul(own, mat)
                else:
                    sub = mat
                yield from rec(ob, True, sub, depth + 1)

    yield from rec(page.raw, False, None, 0)


def _coverage(rects: list[tuple[float, float, float, float]], w: float, h: float) -> int:
    """census s02.coverage 그대로: 24×24 격자 칸 중심이 그림 상자에 든 칸의 %."""
    if w <= 0 or h <= 0 or not rects:
        return 0
    cells: set[tuple[int, int]] = set()
    for x0, y0, x1, y1 in rects:
        for i in range(GRID):
            cx = (i + 0.5) / GRID * w
            if not (x0 <= cx <= x1):
                continue
            for j in range(GRID):
                cy = (j + 0.5) / GRID * h
                if y0 <= cy <= y1:
                    cells.add((i, j))
        if len(cells) == GRID * GRID:
            break
    return round(100 * len(cells) / (GRID * GRID))


def _object_metrics(
    page: pdfium.PdfPage, frame: _Frame
) -> tuple[dict[str, float], dict[int, int], dict[int, int]]:
    """census 쪽 객체 지표 + (텍스트 객체 주소 → 그리기 순번, 텍스트 객체 주소 → 렌더 모드)."""
    w_disp, h_disp = page.get_size()
    area = w_disp * h_disp if w_disp > 0 and h_disp > 0 else 1.0
    imgs: list[tuple[float, float, float, float]] = []
    vis: list[tuple[int, tuple[float, float, float, float]]] = []
    bigs: list[tuple[int, tuple[float, float, float, float]]] = []
    inv = pth = seg = imk = 0
    ima = 0.0
    order: dict[int, int] = {}
    modes: dict[int, int] = {}
    for idx, (typ, ob, (bx0, by0, bx1, by1)) in enumerate(_walk(page)):
        # 그림·경로 상자는 자르기 상자 원점 기준(계약 판 1.2 §3.2.2)
        box = (bx0 - frame.l, by0 - frame.b, bx1 - frame.l, by1 - frame.b)
        if typ == R.FPDF_PAGEOBJ_IMAGE:
            imgs.append(box)
            md = R.FPDF_IMAGEOBJ_METADATA()
            if (
                R.FPDFImageObj_GetImageMetadata(ob, page.raw, ctypes.byref(md))
                and md.bits_per_pixel == 1
            ):
                imk += 1
            ima += (
                max(0.0, min(box[2], w_disp) - max(box[0], 0))
                * max(0.0, min(box[3], h_disp) - max(box[1], 0))
                / area
            )
            if (box[2] - box[0]) * (box[3] - box[1]) >= BIG_IMAGE_SHARE * area:
                bigs.append((idx, box))
        elif typ == R.FPDF_PAGEOBJ_TEXT:
            a = _addr(ob)
            order[a] = idx
            mode = int(R.FPDFTextObj_GetTextRenderMode(ob))
            modes[a] = mode
            if mode in _HIDDEN_MODES:
                inv += 1
            else:
                vis.append((idx, box))
        elif typ == R.FPDF_PAGEOBJ_PATH:
            pth += 1
            seg += max(int(R.FPDFPath_CountSegments(ob)), 0)
    cov = max(_coverage(imgs, w_disp, h_disp), _coverage(imgs, h_disp, w_disp)) if imgs else 0

    def buried(i: int, bx: tuple[float, float, float, float]) -> bool:
        cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        return any(j > i and g[0] <= cx <= g[2] and g[1] <= cy <= g[3] for j, g in bigs)

    m = {
        "cov": cov,
        "ima": round(min(ima, 10.0) * 100),
        "imk": imk,
        "pth": pth,
        "seg": seg,
        "vis": len(vis),
        "inv": inv,
        "bur": sum(1 for i, bx in vis if buried(i, bx)),
    }
    return m, order, modes


# ───────────────────────────── 글자 ─────────────────────────────


def _chars(
    page: pdfium.PdfPage,
    frame: _Frame,
    order: dict[int, int],
    modes: dict[int, int],
    want_boxes: bool,
) -> dict[str, list]:
    tp = R.FPDFText_LoadPage(page.raw)
    try:
        n = max(int(R.FPDFText_CountChars(tp)), 0)
        text: list[str] = []
        boxes: list[tuple[float, float, float, float]] = []
        sizes: list[float] = []
        visible: list[bool] = []
        generated: list[bool] = []
        hyphen: list[
            bool
        ] = []  # 글자마다 pdfium 줄끝 하이픈 표시(FPDFText_IsHyphen = 1) — 계약 판 2
        lines: list[int] = []
        objs: list[int] = []
        rect = R.FS_RECTF()
        line = 0
        _hyp_break = False  # 직전에 출력한 글자가 줄끝 하이픈 표시였나 — 뒤따르는 생성 \n 의 줄 번호 올림을 한 번만 하게 함
        i = 0
        while i < n:
            u = int(R.FPDFText_GetUnicode(tp, i))
            step = 1
            if (
                0xD800 <= u <= 0xDBFF and i + 1 < n
            ):  # 대리 쌍이 두 칸으로 오면 하나로 묶음(배열 길이는 칸 수대로)
                lo = int(R.FPDFText_GetUnicode(tp, i + 1))
                if 0xDC00 <= lo <= 0xDFFF:
                    u = 0x10000 + ((u - 0xD800) << 10) + (lo - 0xDC00)
                    step = 2
            # 계약 판 2 §3.4.2 ②: pdfium 줄끝 하이픈 표시(FPDFText_IsHyphen = 1)는 공백 글리프가 아니라 '-'.
            # 판정자는 표시이고 글자값(U+0002)이 아님 — 표시 없는 U+0002 는 그대로 공백 글리프(triage 정규화가 공백으로 바꿈).
            is_hyp = R.FPDFText_IsHyphen(tp, i) == 1
            ch = "-" if is_hyp else ("\ufffd" if 0xD800 <= u <= 0xDFFF else chr(u))
            gen = R.FPDFText_IsGenerated(tp, i) == 1
            have_box = bool(R.FPDFText_GetLooseCharBox(tp, i, ctypes.byref(rect)))
            if (
                not gen
                and have_box
                and not frame.contains_center(rect.left, rect.bottom, rect.right, rect.top)
            ):
                i += step  # 자르기 상자 밖 글자(인쇄 표식·잘려 나간 글자) — 표시 쪽에 없으므로 텍스트층에서 뺌
                continue
            ob = R.FPDFText_GetTextObject(tp, i)
            a = _addr(ob) if ob else 0
            text.append(ch)
            generated.append(gen)
            hyphen.append(is_hyp)
            visible.append(modes.get(a, 0) not in _HIDDEN_MODES)
            objs.append(order.get(a, -1))
            lines.append(line)
            if want_boxes:
                boxes.append(
                    frame.norm(rect.left, rect.bottom, rect.right, rect.top)
                    if have_box
                    else (0.0, 0.0, 0.0, 0.0)
                )
                sizes.append(0.0 if gen else round(float(R.FPDFText_GetFontSize(tp, i)), 3))
            # 줄 번호 올림: 줄끝 하이픈 뒤에서 올리고, 뒤따르는 생성 \n 은 한 번만(§3.4.2 ②, 계약 판 2).
            # 생성 공백(gen=True, ch≠'\n')은 _hyp_break 를 초기화하지 않음 — 하이픈과 생성 \n 사이에
            # pdfium 이 생성 공백을 끼워도 두 번 올라가지 않게 하기 위함.
            if is_hyp:
                line += 1
                _hyp_break = True
            elif gen and ch == "\n":
                if _hyp_break:
                    _hyp_break = False  # 이미 하이픈에서 올렸음 — 건너뜀
                else:
                    line += 1
            elif not gen:
                _hyp_break = (
                    False  # 비생성 글자가 나오면 플래그 초기화(생성 공백은 초기화하지 않음)
                )
            i += step
        return {
            "text": "".join(text),
            "boxes": boxes,
            "sizes": sizes,
            "visible": visible,
            "generated": generated,
            "hyphen": hyphen,
            "lines": lines,
            "objs": objs,
        }
    finally:
        R.FPDFText_ClosePage(tp)


_ZERO_METRICS = ("cov", "ima", "imk", "pth", "seg", "vis", "inv", "bur")


def _read_page(doc: pdfium.PdfDocument, page_no: int, want_boxes: bool) -> PageLayer:
    try:
        page = doc[page_no - 1]
    except (
        Exception
    ) as e:  # 쪽 불러오기 실패(「Failed to load page」) — 그 쪽만 E(계약 §2.2.1 쪽 사유 page_error)
        return PageLayer(
            page=page_no,
            width_pt=0.0,
            height_pt=0.0,
            rotation=0,
            error=type(e).__name__,
            metrics={k: 0 for k in _ZERO_METRICS},
        )
    try:
        try:
            frame = _Frame(page)
            w, h = frame.display_size()
        except Exception as e:  # 쪽 상자를 못 읽음 — 그 쪽 E
            return PageLayer(
                page=page_no,
                width_pt=0.0,
                height_pt=0.0,
                rotation=0,
                error=type(e).__name__,
                metrics={k: 0 for k in _ZERO_METRICS},
            )
        layer = PageLayer(
            page=page_no, width_pt=round(w, 3), height_pt=round(h, 3), rotation=frame.rot
        )
        try:
            metrics, order, modes = _object_metrics(page, frame)
            ch = _chars(page, frame, order, modes, want_boxes)
        except Exception as e:  # 신뢰하지 않는 파일 — 쪽 하나의 예외는 그 쪽 E 로 가둠
            layer.error = type(e).__name__
            layer.metrics = {k: 0 for k in _ZERO_METRICS}
            return layer
        layer.metrics = metrics
        layer.text = ch["text"]
        layer.visible, layer.generated, layer.hyphen, layer.lines, layer.objs = (
            ch["visible"],
            ch["generated"],
            ch["hyphen"],
            ch["lines"],
            ch["objs"],
        )
        if want_boxes:
            layer.boxes, layer.sizes = ch["boxes"], ch["sizes"]
        return layer
    finally:
        page.close()


def read_pages(
    path: str | Path, pages: Iterable[int] | None = None, *, chars: bool = True
) -> list[PageLayer]:
    """쪽마다 PageLayer(쪽 번호 1부터, pages = None 이면 전부). chars=False 면 글자 상자·크기를 재지 않음(쪽 판정만 할 때 —
    text·visible·generated·lines·objs·metrics 는 언제나 채움). 열지 못하는 파일은 pdfium.PdfiumError 를 그대로 올림
    (호출자는 먼저 open_document 로 가른다)."""
    doc = _open(path)
    try:
        n = len(doc)
        want = range(1, n + 1) if pages is None else sorted(set(pages))
        out = []
        for p in want:
            if not 1 <= p <= n:
                raise ValueError(f"쪽 번호 {p} 가 범위(1..{n}) 밖")
            out.append(_read_page(doc, p, chars))
        return out
    finally:
        doc.close()


def iter_pages(
    path: str | Path, pages: Iterable[int] | None = None, *, chars: bool = True
) -> Iterator[PageLayer]:
    """read_pages 의 한 쪽씩 판(큰 파일에서 글자 배열을 한꺼번에 들지 않게)."""
    doc = _open(path)
    try:
        n = len(doc)
        for p in range(1, n + 1) if pages is None else sorted(set(pages)):
            if not 1 <= p <= n:
                raise ValueError(f"쪽 번호 {p} 가 범위(1..{n}) 밖")
            yield _read_page(doc, p, chars)
    finally:
        doc.close()
