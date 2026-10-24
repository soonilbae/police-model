# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""입력 산출물 읽기 — raw_files 색인·text_jsonl 문서(zstd jsonl 샤드)와 raw_files 경계 검사(types.toml raw_files 의 checks ∪ requires).

도구는 types.toml 을 실행 중에 읽지 않으므로(설계 §2.3 규칙 1) 닫힌 목록은 여기 사본으로 둔다 — 값을 늘리면 그 생산자(ingest)의
contract_version 이 오르고 이 사본도 고친다(계약 시험이 types.toml 과 대조할 자리).
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ._vendor import manifest as M

INDEX_DIR = "index"
DOCS_DIR = "documents"
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")

# types.toml [types.raw_files.enums] 사본(ingest 계약 판 7)
RAW_FORMATS = frozenset(
    [
        "json",
        "jsonl",
        "parquet",
        "csv",
        "xml",
        "pdf",
        "hwp",
        "hwpx",
        "hwtx",
        "hml",
        "docx",
        "doc",
        "xlsx",
        "xls",
        "txt",
        "image",
        "other",
    ]
)
RAW_MAGIC = frozenset(
    ["pdf", "ole", "zip", "parquet", "html", "jpeg", "png", "gif", "bmp", "tiff", "text", "unknown"]
)
RAW_FLAGS = frozenset(
    [
        "format_mismatch",
        "response_stub",
        "junk_file",
        "unindexed",
        "archive_member",
        "noncanonical_twin",
        "encrypted",
        "parse_error",
        "noncurrent_version",
        "out_of_scope",
        "register_only",
    ]
)
RAW_EXCLUDE = frozenset(
    ["response_stub", "junk_file", "noncurrent_version", "out_of_scope", "register_only"]
)
RAW_ROUTE = frozenset(["hwp2md", "pdf2md"])
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def shard_files(d: Path) -> list[Path]:
    return sorted(p for p in d.iterdir() if p.is_file()) if d.is_dir() else []


def iter_jsonl_zst(path: Path) -> Iterator[tuple[int, Any]]:
    """(줄 번호, 객체). 깨진 UTF-8·JSON 은 ValueError — 조용히 삼키지 않음."""
    import zstandard  # noqa: PLC0415 — 없으면 precheck env.python_deps 가 알림(모듈을 불러올 때 죽지 않게)

    dctx = zstandard.ZstdDecompressor()
    with open(path, "rb") as fh, dctx.stream_reader(fh) as r:
        buf = b""
        n = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            buf += chunk
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                n += 1
                if ln:
                    yield n, json.loads(ln.decode("utf-8"))
        if buf:
            n += 1
            yield n, json.loads(buf.decode("utf-8"))


def write_jsonl_zst(path: Path, records: list[dict[str, Any]]) -> None:
    data = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for r in records
    )
    import zstandard  # noqa: PLC0415

    cctx = zstandard.ZstdCompressor(level=10, write_checksum=True, threads=0)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(cctx.compress(data.encode("utf-8")))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def layout_problems(d: Path, sub: str, *, allow_empty: bool) -> list[str]:
    sd = d / sub
    if not sd.is_dir():
        return [] if allow_empty else [f"{sub}/ 가 없다"]
    probs: list[str] = []
    idx = []
    for p in sd.iterdir():
        m = _SHARD.match(p.name)
        if not m or not p.is_file():
            probs.append(f"{sub}/{p.name}: 샤드 이름 규약(shard_NNNNNN.jsonl.zst) 밖")
        else:
            idx.append(int(m.group(1)))
    if sorted(idx) != list(range(len(idx))):
        probs.append(f"{sub}/ 샤드 번호가 000000 부터 연속이 아니다: {sorted(idx)[:5]}…")
    if not idx and not allow_empty:
        probs.append(f"{sub}/ 에 샤드가 없다")
    return probs


def read_records(d: Path, sub: str) -> tuple[list[dict[str, Any]], list[str]]:
    rows: list[dict[str, Any]] = []
    probs: list[str] = []
    for p in shard_files(d / sub):
        try:
            for n, obj in iter_jsonl_zst(p):
                if not isinstance(obj, dict):
                    probs.append(f"{sub}/{p.name}:{n}: JSON 객체가 아니다")
                else:
                    rows.append(obj)
        except Exception as e:  # noqa: BLE001 — 깨진 UTF-8·JSON·zstd(zstandard.ZstdError)·읽기 실패 = 그 샤드의 문제로 보고
            probs.append(f"{sub}/{p.name}: 읽지 못함 — {type(e).__name__}: {str(e)[:120]}")
    return rows, probs


def resolve_art(output_dir: Path, ref: dict[str, Any]) -> Path:
    """`<output>/<도구>/<이름>/<id 12자>` 자리표시를 이 기계 출력 루트로(spine.md §5.3 ⑤)."""
    parts = [x for x in str(ref.get("path", "")).split("/") if x]
    tail = parts[-3:] if len(parts) >= 3 else parts
    return output_dir.joinpath(*tail)


def _nfc(s: str) -> bool:
    return unicodedata.normalize("NFC", s) == s


def _rel_ok(p: Any) -> bool:
    if not isinstance(p, str) or not p or not _nfc(p) or "\\" in p or p.startswith("/"):
        return False
    return ".." not in p.split("/") and "" not in p.split("/")


def raw_entry_problems(r: dict[str, Any]) -> list[str]:
    """entry.required_fields·entry.path_relative_nfc·entry.enums(행 하나)."""
    probs: list[str] = []
    rid = r.get("id")
    for k, t in (
        ("id", str),
        ("path", str),
        ("format", str),
        ("magic", str),
        ("source", str),
        ("rights_ref", str),
        ("origin", dict),
        ("attached_to", list),
        ("triage", dict),
    ):
        if not isinstance(r.get(k), t):
            probs.append(f"{rid}: {k} 가 없거나 형이 틀림")
    if not isinstance(r.get("sha256"), str) or not _HEX64.match(r["sha256"]):
        probs.append(f"{rid}: sha256 형식")
    if type(r.get("size")) is not int or r["size"] < 0:
        probs.append(f"{rid}: size 형식")
    if probs:
        return probs
    if not _rel_ok(r["path"]) or ("path_on_disk" in r and not _rel_ok(r["path_on_disk"])):
        probs.append(f"{rid}: path 가 NFC·상대·'..' 없음 규칙 밖")
    t = r["triage"]
    if r["format"] not in RAW_FORMATS or r["magic"] not in RAW_MAGIC:
        probs.append(f"{rid}: format·magic 닫힌 목록 밖({r['format']}/{r['magic']})")
    if not isinstance(t.get("flags"), list) or any(
        f not in RAW_FLAGS for f in t.get("flags") or []
    ):
        probs.append(f"{rid}: triage.flags 닫힌 목록 밖")
    ex = t.get("exclude_reason")
    if ex is not None and (ex not in RAW_EXCLUDE or ex not in (t.get("flags") or [])):
        probs.append(f"{rid}: triage.exclude_reason {ex!r} — 닫힌 목록 밖이거나 flags 에 없음")
    if t.get("route") is not None and t.get("route") not in RAW_ROUTE:
        probs.append(f"{rid}: triage.route 닫힌 목록 밖")
    if not isinstance(t.get("canonical"), bool):
        probs.append(f"{rid}: triage.canonical 은 bool")
    return probs


def raw_boundary_problems(
    raw_dir: Path, rows: list[dict[str, Any]], corpus: Path | None
) -> list[str]:
    """types.toml raw_files 의 checks ∪ requires 전수(설계 §2.4 ② — 입력에 대해 다시)."""
    probs = layout_problems(raw_dir, INDEX_DIR, allow_empty=False)
    seen: set[str] = set()
    prev = ""
    by_id: dict[str, dict[str, Any]] = {}
    refs: set[str] = set()
    for r in rows:
        e = raw_entry_problems(r)
        probs += e
        if e:
            continue
        rid = r["id"]
        if rid in seen:
            probs.append(f"{rid}: id 중복(entry.id_unique)")
        seen.add(rid)
        if rid < prev:
            probs.append(f"{rid}: 줄 순서가 id 오름차순이 아님(entry.order_by_id)")
        prev = rid
        by_id[rid] = r
        refs.add(r["rights_ref"])
    if len(refs) > 1:
        probs.append(f"rights_ref 가 여럿이다(entry.single_rights_ref): {sorted(refs)[:5]}")
    try:
        body = M.read_resolved_config(raw_dir / M.RESOLVED_CONFIG_NAME)["body"]
        src = (body.get("params") or {}).get("source")
        if src is not None and refs and refs != {src}:
            probs.append(
                f"rights_ref {sorted(refs)} ≠ resolved_config source {src!r}(entry.single_rights_ref)"
            )
    except (OSError, M.ManifestError, ValueError) as e:
        probs.append(f"입력 resolved_config 를 읽지 못함: {e}")
    for rid, r in by_id.items():
        t = r["triage"]
        if t.get("canonical") is False:
            c = by_id.get(t.get("canonical_of") or "")
            if c is None or c["triage"].get("canonical") is not True:
                probs.append(
                    f"{rid}: canonical=false 인데 canonical_of 가 정본 행을 가리키지 않음(triage.canonical_pairing)"
                )
        if t.get("convert") is True and t.get("route") not in RAW_ROUTE:
            probs.append(f"{rid}: convert=true 인데 route 없음(triage.route_consistent)")
        if t.get("route") is None and t.get("convert") is True:
            probs.append(f"{rid}: route=null ⇒ convert≠true(triage.route_consistent)")
    if corpus is not None:
        miss = 0
        for rid, r in by_id.items():
            p = corpus / r.get("path_on_disk", r["path"])
            try:
                st = p.stat()
                if st.st_size != r["size"]:
                    miss += 1
                    if miss <= 5:
                        probs.append(
                            f"{rid}: 크기 다름 {st.st_size} ≠ {r['size']}(entry.files_exist_size_match)"
                        )
            except OSError:
                miss += 1
                if miss <= 5:
                    probs.append(f"{rid}: corpus_dir 아래에 없음(entry.files_exist_size_match)")
        if miss > 5:
            probs.append(f"… 파일 없음·크기 다름 모두 {miss} 행")
    return probs
