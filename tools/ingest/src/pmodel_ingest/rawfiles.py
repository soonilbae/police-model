"""raw_files 행 만들기 — 원천 파일·첨부의 해시·용기(magic)·triage 표시(docs/tools/ingest.md §2.2·§5).

★ 확장자로 형식을 판정하지 않는다(㉠ 기준선: 첨부 1,880개가 확장자 ≠ 실제 용기 — HWP3·OLE 인 .hwpx·zip 인 .hwp·
  HWPML·JS 경고 스텁·DRM). `format` 은 확장자 기준 닫힌 목록, `magic` 은 앞 바이트로 본 실제 용기이고, 어긋나면
  flag `format_mismatch`(정상 옛 HWP 도 걸리므로 exclude 아님).
★ 스텁은 크기가 아니라 내용으로(v1 inventory §7.4). ㉠ 크기 최빈값 32,768 B 군집 6,547개는 정상 OLE HWP 였고,
  151 B .hwp 15개는 `<script>alert("첨부파일이 없습니다.")` 응답이었다 → magic = html 이고 문서 형식이면 response_stub.
"""
from __future__ import annotations

import codecs
import hashlib
import os
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from typing import Any

#: types.toml [types.raw_files.enums].format_by_ext 의 사본(확장자는 소문자로 바꿔 비교, 없으면 other).
#: 개발 시험 test_dev_raw_enums_match_types 가 types.toml 과 같은지 본다.
FORMAT_BY_EXT = {
    "pdf": "pdf", "hwp": "hwp", "hwpx": "hwpx", "hwtx": "hwtx", "hml": "hml", "docx": "docx", "doc": "doc",
    "xlsx": "xlsx", "xls": "xls", "txt": "txt", "json": "json", "jsonl": "jsonl", "csv": "csv", "xml": "xml", "parquet": "parquet",
    "jpg": "image", "jpeg": "image", "png": "image", "gif": "image", "bmp": "image", "tif": "image", "tiff": "image",
}
#: types.toml expected_magic 의 사본 — format → 기대 용기. 없는 format(other)은 format_mismatch 를 보지 않는다.
EXPECTED_MAGIC: dict[str, frozenset[str] | None] = {
    "pdf": frozenset({"pdf"}), "hwp": frozenset({"ole"}), "doc": frozenset({"ole"}), "xls": frozenset({"ole"}),
    "hwpx": frozenset({"zip"}), "hwtx": frozenset({"zip"}), "docx": frozenset({"zip"}), "xlsx": frozenset({"zip"}),
    "parquet": frozenset({"parquet"}), "json": frozenset({"text"}), "jsonl": frozenset({"text"}),
    "csv": frozenset({"text"}), "xml": frozenset({"text"}), "txt": frozenset({"text"}), "hml": frozenset({"text"}),
    "image": frozenset({"jpeg", "png", "gif", "bmp", "tiff"}),
}
DOCUMENT_FORMATS = frozenset({"pdf", "hwp", "hwpx", "hwtx", "hml", "docx", "doc", "xlsx", "xls"})
JUNK_NAMES = frozenset({"thumbs.db", "desktop.ini", ".ds_store"})
#: Office·한글 편집기가 남기는 잠금 파일(`~$문서.hwp`) — 원문이 아니라 편집 중 부산물(data-engineer 결함 9)
JUNK_PREFIXES = ("~$",)


def is_junk(path: str) -> bool:
    """운영체제·오피스 부산물(닫힌 목록), 이름 비교는 대소문자 무시."""
    name = PurePosixPath(path).name.lower()
    return name in JUNK_NAMES or name.startswith(JUNK_PREFIXES)
HEAD_BYTES = 4096
_HTML_STARTS = (b"<!doctype html", b"<html", b"<script", b"<head", b"<body", b"<meta")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def format_of(path: str) -> str:
    ext = PurePosixPath(path).suffix.lower().lstrip(".")
    return FORMAT_BY_EXT.get(ext, "other")


def magic_of(head: bytes) -> str:
    """앞 바이트로 본 실제 용기(types.toml raw_files.enums.magic)."""
    if b"%PDF" in head[:1024]:
        return "pdf"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "ole"
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return "zip"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head.startswith(b"BM") and len(head) >= 14:
        return "bmp"
    if head.startswith(b"PAR1"):
        return "parquet"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    s = head.lstrip(b"\xef\xbb\xbf").lstrip()
    if s.lower().startswith(_HTML_STARTS):
        return "html"
    if head and b"\x00" not in head:
        # 머리 4KB 경계에서 멀티바이트가 잘릴 수 있다 — 증분 디코더(final=False)는 끝의 미완성 바이트를 기다린다
        for enc in ("utf-8", "cp949"):
            try:
                codecs.getincrementaldecoder(enc)().decode(head, final=False)
                return "text"
            except UnicodeDecodeError:
                continue
    return "unknown"


def hash_file(path: Path) -> tuple[int, str, str]:
    """(크기, sha256, magic) — 원천 바이트에서 직접 계산한다(색인에 적힌 값을 옮기지 않음)."""
    h = hashlib.sha256()
    size = 0
    head = b""
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            if size == 0:
                head = chunk[:HEAD_BYTES]
            size += len(chunk)
            h.update(chunk)
    return size, h.hexdigest(), magic_of(head)


def hash_file_lines(path: Path) -> tuple[int, str, str, int]:
    """(크기, sha256, magic, 비지 않은 줄 수) — jsonl 의 레코드 수를 해시를 재는 같은 걸음에서 셈(ingest.md §14.4). 줄 = b"\\n" 로 끝나는 바이트열,
    마지막 줄은 개행이 없어도 한 줄. 공백뿐인 줄은 레코드가 아님."""
    h = hashlib.sha256()
    size = 0
    head = b""
    lines = 0
    tail = b""   # 청크 경계에 걸친 마지막 미완성 줄
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            if size == 0:
                head = chunk[:HEAD_BYTES]
            size += len(chunk)
            h.update(chunk)
            parts = (tail + chunk).split(b"\n")
            tail = parts.pop()
            lines += sum(1 for ln in parts if ln.strip())
    if tail.strip():
        lines += 1
    return size, h.hexdigest(), magic_of(head), lines


def hash_many(paths: list[Path], threads: int) -> list[tuple[int, str, str]]:
    """여러 파일 해시(순서 보존). hashlib 은 GIL 을 놓으므로 스레드로 디스크를 채운다."""
    if threads <= 1:
        return [hash_file(p) for p in paths]
    with ThreadPoolExecutor(max_workers=threads) as ex:
        return list(ex.map(hash_file, paths))


def rel_nfc(p: Path, corpus: Path) -> str:
    return nfc(p.relative_to(corpus).as_posix())


def walk_files(d: Path) -> list[Path]:
    """디렉터리 아래 파일 전부(경로 정렬, 심볼릭 링크 따라가지 않음)."""
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(d, followlinks=False):
        dirnames.sort()
        for n in filenames:
            out.append(Path(dirpath) / n)
    out.sort(key=lambda p: nfc(p.as_posix()))
    return out


def base_entry(path_rel: str, source: str, subtype: str, size: int, sha: str, magic: str) -> dict[str, Any]:
    fmt = format_of(path_rel)
    flags: list[str] = []
    reason = None
    exp = EXPECTED_MAGIC.get(fmt)
    if exp is not None and magic not in exp:
        flags.append("format_mismatch")
    if magic == "html" and fmt in DOCUMENT_FORMATS:
        flags.append("response_stub")
        reason = "response_stub"
    if is_junk(path_rel):
        flags.append("junk_file")
        reason = reason or "junk_file"
    return {
        "id": f"raw:{path_rel}",
        "path": path_rel,
        "size": size,
        "sha256": sha,
        "format": fmt,
        "magic": magic,
        "source": source,
        "rights_ref": source,
        "origin": {"dataset": source, "subtype": subtype, "path": path_rel},
        "attached_to": [],
        "triage": {"flags": flags, "exclude_reason": reason, "dup_group": None, "canonical": True,
                   "canonical_of": None, "convert": None, "route": None, "relevance_tier_meta": None},
    }


def plan_attachments(index_rows: list[dict[str, Any]], corpus: Path, base: str, scan: str, only_rows: set[int] | None = None
                     ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """첨부 색인 → 등록할 파일 계획(해시 전). 반환: (계획 행들, 디스크에 없는 색인 행, 수지 재료).

    계획 행 = {path(rel corpus), subtype, index_row(번호), member?, archive?}. 규칙(§5 archive_member):
    색인 path 가 파일이면 그 파일, 디렉터리면(풀린 압축) 그 안의 파일 전부, 없고 확장자를 뗀 디렉터리가 있으면
    그 디렉터리를 풀린 압축으로 본다. 그 밖은 「디스크에 없는 행」.
    only_rows(표본 실행 — ingest.md §12.4 「고른 레코드가 가리키는 색인 행만」, 판 17): 주면 그 번호의 색인 행만 계획·수지에 넣는다.
    나머지 행도 파일을 「짝이 있음」으로 차지해(claimed) 색인 밖(unindexed) 판정에서는 빠진다 — 고르지 않은 행의 첨부가 색인 밖으로 잘못 세이지 않게. None = 전체(지금 동작, 바이트 불변).
    """
    base_dir = corpus / base
    scan_dir = corpus / scan
    plan: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    claimed: set[str] = set()
    claimed_sel: set[str] = set()   # 고른 행이 차지한 파일 — 표본이 아니면 claimed 와 같음
    paired_rows = 0
    for i, r in enumerate(index_rows):
        sel = only_rows is None or i in only_rows
        p = base_dir / r["path"]
        archive_dir = None
        if p.is_file():
            rel = rel_nfc(p, corpus)
            claimed.add(rel)
            if sel:
                plan.append({"path": rel, "disk": p.relative_to(corpus).as_posix(), "subtype": r.get("kind") or "attach",
                             "row": i})
                claimed_sel.add(rel)
                paired_rows += 1
            continue
        if p.is_dir():
            archive_dir = p
        elif p.with_suffix("").is_dir():
            archive_dir = p.with_suffix("")
        if archive_dir is None:
            if sel:
                missing.append({"flSeq": r.get("flSeq"), "path": r.get("path")})
            continue
        members = walk_files(archive_dir)
        if not members:
            if sel:
                missing.append({"flSeq": r.get("flSeq"), "path": r.get("path")})
            continue
        if sel:
            paired_rows += 1
        arch_name = nfc(str(r.get("filename") or r.get("name") or PurePosixPath(r["path"]).name))
        for m in members:
            rel = rel_nfc(m, corpus)
            claimed.add(rel)
            if sel:
                plan.append({"path": rel, "disk": m.relative_to(corpus).as_posix(), "subtype": r.get("kind") or "attach",
                             "row": i, "archive": arch_name, "member": nfc(m.relative_to(archive_dir).as_posix())})
                claimed_sel.add(rel)
    scan_files = walk_files(scan_dir) if scan_dir.is_dir() else []
    unindexed = [(rel_nfc(f, corpus), f.relative_to(corpus).as_posix()) for f in scan_files]
    unindexed = [(u, d) for u, d in unindexed if u not in claimed]
    scan_prefix = rel_nfc(scan_dir, corpus).rstrip("/") + "/"
    for u, d in unindexed:
        plan.append({"path": u, "disk": d, "subtype": "unindexed", "row": None})
    closure = {
        "index_rows": len(index_rows) if only_rows is None else len(only_rows),
        "paired_rows": paired_rows,
        "missing_rows": len(missing),
        "scan_files": len(claimed_in(claimed_sel, scan_prefix)) + len(unindexed),
        "paired_files_in_scan": len(claimed_in(claimed_sel, scan_prefix)),
        "unindexed": len(unindexed),
    }
    return plan, missing, closure


def claimed_in(claimed: set[str], prefix: str) -> list[str]:
    return [c for c in claimed if c.startswith(prefix)]


def finish_attachment_entries(entries: list[dict[str, Any]], plan: list[dict[str, Any]],
                              index_rows: list[dict[str, Any]]) -> dict[str, int]:
    """첨부 행에 attached_to·archive_member·unindexed·정본 짝을 채운다. 반환: 센 것."""
    st: Counter = Counter()
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for e, pl in zip(entries, plan, strict=True):
        if pl["row"] is None:
            e["triage"]["flags"].append("unindexed")
            continue
        r = index_rows[pl["row"]]
        e["attached_to"] = sorted({f"admrul:{str(x).split('_')[-1]}" for x in (r.get("rules") or [])})
        if "member" in pl:
            e["triage"]["flags"].append("archive_member")
            e["origin"]["archive"] = pl["archive"]
            e["origin"]["member"] = pl["member"]
            continue
        sha_idx = r.get("sha256")
        if sha_idx and sha_idx != e["sha256"]:
            st["sha256_mismatch"] += 1
        rules = tuple(sorted(r.get("rules") or []))
        kind = r.get("kind")
        if kind in ("annex", "annex_pdf"):
            key = ("annex", rules, nfc(str(r.get("label") or "")))
        else:
            stem = PurePosixPath(nfc(str(r.get("filename") or r.get("name") or ""))).stem
            key = ("attach", rules, stem)
        if key[2]:
            groups[key].append(e)
    for _key, rows in groups.items():
        hwps = sorted((x for x in rows if x["format"] in ("hwp", "hwpx") and not x["triage"]["exclude_reason"]),
                      key=lambda x: x["id"])
        pdfs = [x for x in rows if x["format"] == "pdf"]
        if not hwps or not pdfs:
            continue
        for pdf in pdfs:
            pdf["triage"]["canonical"] = False
            pdf["triage"]["canonical_of"] = hwps[0]["id"]
            pdf["triage"]["flags"].append("noncanonical_twin")
            st["noncanonical"] += 1
    return dict(st)


#: §13.2 경로 배정 표 — format → 변환 도구 이름(None = 배정 없음). hwtx·xls·doc 는 hwp2md 가 아직 지원하지 않아 null.
ROUTE_BY_FORMAT: dict[str, str | None] = {
    "pdf": "pdf2md", "image": "pdf2md",
    "hwp": "hwp2md", "hwpx": "hwp2md", "hml": "hwp2md", "docx": "hwp2md", "xlsx": "hwp2md",
    "hwtx": None, "xls": None, "doc": None,
}


def assign_route(entry: dict[str, Any]) -> None:
    """§13.2 by_canonical_format — entry.triage.route·convert 를 채운다. exclude_reason 이 있으면 convert=False.

    순수 함수처럼 동작하지만 entry 를 제자리에서 바꾼다(mutable dict — base_entry 와 같은 방식).
    format 이 ROUTE_BY_FORMAT 에 없으면 route = None(예: other, txt, json 등).
    """
    fmt = entry.get("format", "other")
    route = ROUTE_BY_FORMAT.get(fmt)
    triage = entry["triage"]
    triage["route"] = route
    triage["convert"] = (route is not None) and (triage.get("exclude_reason") is None)


def mark_dup_groups(entries: list[dict[str, Any]]) -> int:
    """바이트 sha256 이 같은 행 묶음(크기 ≥ 2)에 dup_group 을 단다. 대표는 고르지 않는다(§5). 반환: 묶음 수."""
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in entries:
        by[e["sha256"]].append(e)
    n = 0
    for sha, rows in by.items():
        if len(rows) >= 2:
            n += 1
            for e in rows:
                e["triage"]["dup_group"] = f"sha256:{sha}"
    return n
