# SPDX-License-Identifier: Apache-2.0
"""pdf2md 파일럿 — 사람이 볼 쪽 그림 렌더(docs/tools/pdf2md.md §5.6). 렌더는 사람 확인용이고 판정에 쓰지 않는다.

    uv run --offline --frozen python -I scripts/pilot/pdf2md_render_pages.py [--date YYYY-MM-DD] [--artifacts <md_docs 산출물 디렉터리> …]

대상: 매뉴얼 census verdict = garbled 전부·mixed 이고 빠진 쪽 > 2·빠진 쪽 비율 ≥ 0.5 전부(8편)·교재 「재난과경찰」의 그림 쪽, 그리고(--artifacts 를 주면)
파일럿 산출물에서 쪽이 빠진 문서. 파일마다 빠진 쪽을 사유 순(G → O → I → V)·쪽 번호 순으로 최대 3쪽 + 대조용 남은 쪽 1쪽
(교재는 그림 쪽 6쪽 + 1쪽). 자리: work/pdf2md-pilot/<날짜>/renders/<원천 키>/<파일 이름 줄기>__p<쪽 4자리>.png, 목록 renders/index.tsv
(source path page class reason png). pypdfium2 로 100 dpi, PNG 는 표준 라이브러리 zlib 로(그림 라이브러리 의존 없음).
census 쪽 분류는 census 의 쪽 지표(scan_raw.jsonl)에 census_rules 를 다시 적용해 얻는다 — 사람이 볼 쪽을 고르는 데만 씀(R1).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import struct
import sys
import unicodedata
import zlib
from pathlib import Path

import pypdfium2 as pdfium
import yaml
import zstandard
from pmodel_pdf2md import textlayer, triage
from pmodel_pdf2md.model import TriageConfig

DPI = 100
REASON_ORDER = {"G": 0, "O": 1, "I": 2, "V": 3, "E": 4}
CLASS_REASON = {
    "I": "scan_image",
    "O": "ocr_layer",
    "V": "vector_only",
    "G": "garbled",
    "E": "page_error",
}
REASON_CLASS = {v: k for k, v in CLASS_REASON.items()}
TEXTBOOK_FIGURE = "재난과경찰"
MAX_EXCLUDED, MAX_FIGURE = 3, 6


def png(width: int, height: int, stride: int, channels: int, buf: bytes) -> bytes:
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


def render(pdf: Path, page: int) -> bytes:
    doc = pdfium.PdfDocument(str(pdf))
    try:
        bm = doc[page - 1].render(scale=DPI / 72, rev_byteorder=True)
        return png(bm.width, bm.height, bm.stride, bm.n_channels, bytes(bm.buffer))
    finally:
        doc.close()


def triage_config(repo: Path) -> TriageConfig:
    """config convert.pdf_triage 의 문턱(도구와 같은 값 — 사람 값은 config 한 곳)."""
    conf = yaml.safe_load((repo / "recipes/police/config.yaml").read_text(encoding="utf-8"))
    t = conf["convert"]["pdf_triage"]
    return TriageConfig(
        page_min_chars=t["page_min_chars"],
        garbled_page_share=t["garbled_page_share"],
        garbled_file_share=t["garbled_file_share"],
        hangul_missing_char_ratio=t["hangul_missing_char_ratio"],
        invisible_ocr_layer=t["invisible_ocr_layer"],
        revive_prior_ocr_only=None,
        vector_path_segments=t["vector_path_segments"],
    )


def tool_classes(pdf: Path, script: str, cfg: TriageConfig) -> list[str]:
    """빠진 쪽의 출처 = 묶음 A 의 쪽 판정(계약 §5.6 — census 값을 옮기지 않음). 열지 못하는 파일은 []."""
    if textlayer.open_document(pdf).failure_code is not None:
        return []
    r = triage.classify(textlayer.read_pages(pdf, chars=False), cfg, script)
    return [r.page_classes[p] for p in sorted(r.page_classes)]


def scan_half_mixed(r: dict) -> bool:
    """「스캔 절반 이상 섞임」(계약 판 1.3 §5.6, D2-0183 ⑧) = mixed 이고 빠진 쪽 > 2 이며 빠진 쪽 / 쪽 수 ≥ 0.5
    (census §6 의 배타 구간 — 「제외 쪽 ≤ 2」 구간이 먼저). 빠진 쪽 = census pages_excluded."""
    if r.get("verdict") != "mixed" or not r.get("pages"):
        return False
    ex = len(r.get("pages_excluded") or [])
    return ex > 2 and ex / r["pages"] >= 0.5


CENSUS_REL = "work/research/2026-10-23_pdf_census/census_files.jsonl"


def census_targets(repo: Path) -> list[dict]:
    """대상 고르기만 census(계약 §5.6). census 결과가 없으면 SystemExit(안내) — FileNotFoundError 로 죽지 않음."""
    p = repo / CENSUS_REL
    if not p.is_file():
        raise SystemExit(
            f"census 결과가 있는 기계에서만 돕니다 — {CENSUS_REL} 가 없음(조사 산출물, git 제외). "
            "census 를 만든 기계에서 돌리거나 그 파일을 같은 자리에 두십시오."
        )
    t = []
    for line in p.open(encoding="utf-8"):
        r = json.loads(line)
        if r["source"] == "police_manual" and (r["verdict"] == "garbled" or scan_half_mixed(r)):
            t.append(
                {
                    "source": r["source"],
                    "path": r["path"],
                    "why": "census",
                    "script": r.get("script_mode", "ko"),
                }
            )
        elif r["source"] == "police_textbook" and Path(r["path"]).stem == TEXTBOOK_FIGURE:
            t.append(
                {
                    "source": r["source"],
                    "path": r["path"],
                    "why": "figure",
                    "script": r.get("script_mode", "ko"),
                }
            )
    return t


def artifact_targets(dirs: list[Path], sel: dict[str, str]) -> list[dict]:
    t = []
    for d in dirs:
        for shard in sorted((d / "documents").glob("shard_*.jsonl.zst")):
            text = (
                zstandard.ZstdDecompressor().stream_reader(shard.open("rb")).read().decode("utf-8")
            )
            for line in text.splitlines():
                rec = json.loads(line)
                ex = rec.get("pages_excluded") or []
                if not ex:
                    continue
                path = rec["source_id"][4:]
                kept = [p["page"] for p in rec.get("page_map") or []]
                t.append(
                    {
                        "source": sel.get(path, d.parent.name),
                        "path": path,
                        "why": "artifact",
                        "excluded": [(p["page"], p["reason"]) for p in ex],
                        "kept": kept,
                    }
                )
    return t


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="사람이 볼 쪽 그림(빠진 쪽 + 대조 쪽)을 100 dpi PNG 로 렌더합니다. 판정에 쓰지 않음."
    )
    ap.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[2]),
        help="저장소 뿌리(기본: 이 스크립트가 있는 저장소)",
    )
    ap.add_argument("--corpus-dir", default=None, help="원천 파일 뿌리(기본: <저장소>/corpus)")
    ap.add_argument(
        "--date",
        default=dt.date.today().isoformat(),
        help="결과 자리 work/pdf2md-pilot/<날짜>/renders/ 의 날짜(기본: 오늘)",
    )
    ap.add_argument(
        "--artifacts",
        nargs="*",
        default=[],
        help="파일럿 변환 산출물 디렉터리 — 쪽이 빠진 문서도 그림 대상에 넣음",
    )
    ap.add_argument(
        "--selection",
        default="recipes/police/pilots/pdf2md_pilot_2026-10.tsv",
        help="파일럿 선정 목록(원천·글자 판정 방식을 경로로 찾음)",
    )
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    corpus = Path(a.corpus_dir).resolve() if a.corpus_dir else repo / "corpus"
    sel: dict[str, str] = {}
    sel_script: dict[str, str] = {}
    sp = repo / a.selection
    if sp.exists():
        header = None
        for line in sp.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if header is None:
                header = cols
                continue
            d = dict(zip(header, cols, strict=False))
            sel[d["path"]] = d["source"]
            sel_script[d["path"]] = d.get("script") or "ko"
    targets = census_targets(repo) + artifact_targets([Path(x) for x in a.artifacts], sel)
    cfg = triage_config(repo)
    cls = {
        t["path"]: tool_classes(
            corpus / t["path"], t.get("script") or sel_script.get(t["path"], "ko"), cfg
        )
        for t in targets
    }
    out_dir = repo / "work/pdf2md-pilot" / a.date / "renders"
    rows = ["source\tpath\tpage\tclass\treason\tpng"]
    done: set[tuple[str, int]] = set()
    for t in targets:
        c = cls.get(t["path"], [])
        if t["why"] == "artifact":
            ex = sorted(
                t["excluded"],
                key=lambda x: (REASON_ORDER.get(REASON_CLASS.get(x[1], "E"), 9), x[0]),
            )
            pick = [(p, REASON_CLASS.get(r, "?"), r) for p, r in ex[:MAX_EXCLUDED]]
            kept = t["kept"][:1]
        else:
            n = MAX_FIGURE if t["why"] == "figure" else MAX_EXCLUDED
            want = ["I"] if t["why"] == "figure" else list(REASON_ORDER)
            ex = sorted(
                ((i + 1, k) for i, k in enumerate(c) if k in want),
                key=lambda x: (REASON_ORDER[x[1]], x[0]),
            )
            pick = [(p, k, CLASS_REASON[k]) for p, k in ex[:n]]
            kept = [i + 1 for i, k in enumerate(c) if k not in REASON_ORDER][:1]
        pick += [(p, c[p - 1] if p - 1 < len(c) else "?", "kept") for p in kept]
        for page, k, reason in pick:
            if (t["path"], page) in done:
                continue
            done.add((t["path"], page))
            stem = unicodedata.normalize("NFC", Path(t["path"]).stem)
            rel = Path(t["source"]) / f"{stem}__p{page:04d}.png"
            dest = out_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(render(corpus / t["path"], page))
            rows.append(f"{t['source']}\t{t['path']}\t{page}\t{k}\t{reason}\t{rel.as_posix()}")
    (out_dir / "index.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    sys.stdout.write(
        json.dumps(
            {
                "renders": len(rows) - 1,
                "files": len({r.split(chr(9))[1] for r in rows[1:]}),
                "index": str((out_dir / "index.tsv").relative_to(repo)),
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
