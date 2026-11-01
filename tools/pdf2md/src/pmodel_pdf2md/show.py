# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 명령 줄 출력
"""`python -m pmodel_pdf2md show` — 문서 하나의 변환 본문과 원본 쪽 그림을 맞대어 봄(사람 확인용, 산출물 없음).

    python -m pmodel_pdf2md show --artifact <산출물 디렉터리 | 이름/id12> [--out <output_dir>] [--doc <문서 id 또는 부분>]
                                  [--pages 3,5] [--png-dir <그림 자리>] [--corpus-dir <corpus_dir>]

`--doc` 이 없으면 문서 목록(id·쪽 수·뺀 쪽·본문 글자 수)만. `--doc` 이 있으면 그 문서의 머리(쪽·뺀 쪽과 사유)와 Markdown 본문(쪽 표식 포함)을
표준 출력으로. `--png-dir` 를 주면 원본 PDF 의 쪽을 100 dpi PNG 로 그 자리에 씀 — 쪽은 `--pages`, 없으면 빠진 쪽(사유 순 G→O→I→V 최대 3쪽) + 대조용
남은 쪽 1쪽(옛 scripts/pilot/pdf2md_render_pages.py 의 문서별 고르기 규칙). 그림은 사람이 보는 용이고 판정에 쓰지 않는다.
산출물·output 아래에는 아무것도 쓰지 않는다(그림 자리가 output_dir 안이면 거부) — 끝 코드 0 성공, 2 입력 문제.
"""

from __future__ import annotations

import json
import os
import struct
import sys
import unicodedata
import zlib
from pathlib import Path
from typing import Any

DPI = 100
REASON_ORDER = {"garbled": 0, "ocr_layer": 1, "scan_image": 2, "vector_only": 3, "page_error": 4}
MAX_EXCLUDED = 3


def png(width: int, height: int, stride: int, channels: int, buf: bytes) -> bytes:
    """RGB·RGBA·회색 버퍼 → PNG(표준 라이브러리 zlib 만 — 그림 라이브러리 의존 없음)."""
    kind = {1: 0, 3: 2, 4: 6}[channels]
    raw = b"".join(b"\x00" + buf[y * stride : y * stride + width * channels] for y in range(height))

    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, kind, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def render_page(pdf: Path, page: int) -> bytes:
    import pypdfium2 as pdfium  # noqa: PLC0415 — 그림을 요청했을 때만

    doc = pdfium.PdfDocument(str(pdf))
    try:
        bm = doc[page - 1].render(scale=DPI / 72, rev_byteorder=True)
        return png(bm.width, bm.height, bm.stride, bm.n_channels, bytes(bm.buffer))
    finally:
        doc.close()


def records(art: Path) -> list[dict[str, Any]]:
    import zstandard  # noqa: PLC0415

    out: list[dict[str, Any]] = []
    for shard in sorted((art / "documents").glob("shard_*.jsonl.zst")):
        with shard.open("rb") as fh:
            text = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(line) for line in text.splitlines() if line.strip()]
    return out


def pick_pages(rec: dict[str, Any]) -> list[tuple[int, str]]:
    """사람이 볼 쪽 = 빠진 쪽(사유 순·쪽 번호 순 최대 3) + 남은 쪽 첫 쪽. [(쪽, 사유 또는 'kept')]"""
    ex = sorted(
        ((p["page"], p["reason"]) for p in rec.get("pages_excluded") or []),
        key=lambda x: (REASON_ORDER.get(x[1], 9), x[0]),
    )[:MAX_EXCLUDED]
    kept = [p["page"] for p in rec.get("page_map") or []][:1]
    return ex + [(k, "kept") for k in kept]


def resolve_artifact(spec: str, output_dir: Path) -> Path | None:
    p = Path(spec)
    if (p / "manifest.json").is_file():
        return p.resolve()
    q = output_dir / "pdf2md" / spec
    return q.resolve() if (q / "manifest.json").is_file() else None


def _inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _head(rec: dict[str, Any]) -> str:
    ex = (
        ", ".join(f"{p['page']}쪽({p['reason']})" for p in rec.get("pages_excluded") or [])
        or "없음"
    )
    return (
        f"문서 {rec['id']}\n  원본 {rec['source_id']} · 전체 {rec.get('pages_total')}쪽 · 뺀 쪽 {ex}"
        f" · 본문 {len(rec.get('md') or '')}자"
    )


def _corpus_dir(arg: str | None, repo_root: Path) -> tuple[Path, str]:
    """원천 루트와 그 출처 — --corpus-dir > env PMODEL_CORPUS > pmodel.toml(env PMODEL_CONFIG 또는 <저장소>/pmodel.toml)의 corpus_dir > <저장소>/corpus."""
    if arg:
        return Path(arg).resolve(), "--corpus-dir"
    if os.environ.get("PMODEL_CORPUS"):
        return Path(os.environ["PMODEL_CORPUS"]).resolve(), "환경 변수 PMODEL_CORPUS"
    cfg = Path(os.environ.get("PMODEL_CONFIG") or repo_root / "pmodel.toml")
    if cfg.is_file():
        import tomllib  # noqa: PLC0415

        try:
            v = tomllib.loads(cfg.read_text(encoding="utf-8")).get("corpus_dir")
        except (OSError, ValueError):
            v = None
        if isinstance(v, str) and v:
            return (cfg.parent / v).resolve(), f"{cfg} 의 corpus_dir"
    return (repo_root / "corpus").resolve(), "기본값 <저장소>/corpus"


def main(argv: list[str], *, repo_root: Path) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(
        prog="pmodel_pdf2md show",
        description="문서 하나의 변환 본문과 원본 쪽 그림을 맞대어 봅니다(사람 확인용 — 산출물을 만들지 않음).",
    )
    ap.add_argument(
        "--artifact",
        required=True,
        help="산출물 디렉터리, 또는 <이름>/<id 12자>(--out 아래 pdf2md/ 에서 찾음)",
    )
    ap.add_argument(
        "--out",
        help="출력 루트(output_dir). 없으면 env PMODEL_OUTPUT, 그것도 없으면 <저장소>/output",
    )
    ap.add_argument("--doc", help="문서 id(전체 또는 겹치지 않는 부분). 없으면 문서 목록만")
    ap.add_argument("--pages", help="그림으로 볼 쪽(쉼표, 1부터). 없으면 빠진 쪽 + 남은 쪽 1쪽")
    ap.add_argument(
        "--png-dir", help="쪽 그림(PNG)을 쓸 자리 — output_dir 안은 거부. 없으면 그림 없음"
    )
    ap.add_argument(
        "--corpus-dir",
        help="원천 루트(그림을 그릴 때만). 없으면 env PMODEL_CORPUS, pmodel.toml 의 corpus_dir, 그것도 없으면 <저장소>/corpus",
    )
    a = ap.parse_args(argv)
    out_dir = Path(a.out or os.environ.get("PMODEL_OUTPUT") or repo_root / "output").resolve()
    art = resolve_artifact(a.artifact, out_dir)
    if art is None:
        print(
            f"산출물을 찾지 못함 — {a.artifact} (manifest.json 이 있는 디렉터리여야 함)",
            file=sys.stderr,
        )
        return 2
    recs = records(art)
    if not a.doc:
        print(f"{art.name}: 문서 {len(recs)}건 (탭으로 나눔: id · 쪽 · 뺀 쪽 · 본문 글자)")
        for r in recs:
            print(
                f"{r['id']}\t{r.get('pages_total')}\t{len(r.get('pages_excluded') or [])}\t{len(r.get('md') or '')}"
            )
        return 0
    hit = [r for r in recs if r["id"] == a.doc] or [r for r in recs if a.doc in r["id"]]
    if len(hit) != 1:
        print(
            f"--doc {a.doc!r} 에 맞는 문서가 {len(hit)}건 — "
            + ("정확히 하나가 되게 더 길게 주십시오" if hit else "없음"),
            file=sys.stderr,
        )
        return 2
    rec = hit[0]
    png_dir = Path(a.png_dir).resolve() if a.png_dir else None
    if png_dir is not None and _inside(png_dir, out_dir):
        print(
            f"--png-dir 가 출력 루트({out_dir}) 안 — 산출물 옆에는 그림을 쓰지 않습니다. 작업 영역(work/) 같은 다른 자리를 주십시오",
            file=sys.stderr,
        )
        return 2
    print(_head(rec))
    if png_dir is not None:
        corpus, where = _corpus_dir(a.corpus_dir, repo_root)
        pdf = corpus / rec["source_id"].removeprefix("raw:")
        if not pdf.is_file():
            print(
                f"원본 PDF 를 찾지 못함 — {pdf}\n"
                f"  원천 루트로 쓴 곳: {where}. 다른 곳이면 `--corpus-dir <원천 루트>` 를 주거나 "
                "pmodel.toml 의 corpus_dir(환경 변수 PMODEL_CORPUS 가 우선)를 고치십시오",
                file=sys.stderr,
            )
            return 2
        want = (
            [(int(x), "chosen") for x in a.pages.split(",") if x.strip()]
            if a.pages
            else pick_pages(rec)
        )
        stem = unicodedata.normalize("NFC", pdf.stem)
        png_dir.mkdir(parents=True, exist_ok=True)
        for page, why in want:
            dest = png_dir / f"{stem}__p{page:04d}.png"
            dest.write_bytes(render_page(pdf, page))
            print(f"  쪽 그림 {page}쪽({why}) → {dest}")
    print()
    print(rec.get("md") or "")
    return 0
