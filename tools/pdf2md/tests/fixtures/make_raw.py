# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201, PLC0415 — 한글 문장은 의도, print 는 CLI 안내, spine·zstandard 는 쓸 때 import
"""pdf2md 시험용 합성 입력(test-engineer, 계약 판 1 — docs/tools/pdf2md.md §2.1·§5.3·§10).

① 합성 corpus: make_pdfs.py 의 fixture 를 `<corpus>/synth/pdf/<파일>` 에 쓴다.
② 합성 raw_files 산출물(보통 방식 입력): ingest 가 낼 꼴 그대로(types.toml raw_files record) — 행마다 triage.convert·route 를
   정할 수 있다. manifest·resolved_config 는 spine(pmodel_core.manifest)으로 쓴다(시험 쪽 도구이므로 spine import 허용 —
   제품 도구 pdf2md 는 spine 을 import 하지 않음). `sample` 을 주면 표본 산출물이 된다(input_is_sample 시험).
③ 파일럿 방식 입력(§5.3): source_entry 꼴 파라미터 + 선정 목록 TSV(`source path sha256 size stratum`).

이 파일은 제품 코드를 import 하지 않는다. 시험이 `importlib` 로 읽는다.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = "synth"
SUBDIR = "synth/pdf"
RIGHTS_OK = {
    "download": "allow",
    "store": "allow",
    "train": "allow",
    "evaluate": "allow",
    "rag_index": "allow",
    "serve_output": "deny",
    "distribute": "deny",
    "serve_passage": "deny",
    "cross_border_process": "deny",
    "release_weights": "deny",
}


def load_make_pdfs():
    spec = importlib.util.spec_from_file_location("pdf2md_make_pdfs", HERE / "make_pdfs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _core():
    p = str(ROOT / "packages/pmodel-core/src")
    if p not in sys.path:
        sys.path.insert(0, p)
    from pmodel_core import manifest

    return manifest


def write_corpus(
    corpus: Path, names: list[str] | None = None, *, rename: dict[str, str] | None = None
) -> dict[str, dict]:
    """fixture 를 corpus 에 쓰고 {이름: 기대(+ rel 경로)} 를 돌려준다. rename = {fixture 이름: 디스크 파일 이름}(처리 순서 바꾸기·NFC 시험)."""
    mk = load_make_pdfs()
    built = mk.build_all()
    out: dict[str, dict] = {}
    rename = rename or {}
    d = corpus / SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    for name, (data, exp) in built.items():
        if names is not None and name not in names:
            continue
        fname = rename.get(name, exp["file"])
        (d / fname).write_bytes(data)
        e = dict(exp)
        e["rel"] = unicodedata.normalize("NFC", f"{SUBDIR}/{fname}")
        e["name"] = name
        out[name] = e
    return out


def raw_row(
    e: dict,
    *,
    convert: bool | None = True,
    route: str | None = "pdf2md",
    fmt: str | None = None,
    exclude_reason: str | None = None,
    lang: str | None = None,
    source: str = SOURCE,
) -> dict[str, Any]:
    rel = e["rel"]
    origin: dict[str, Any] = {"dataset": source, "subtype": "pdf", "path": rel}
    if lang is not None:
        origin["lang"] = lang
    return {
        "id": f"raw:{rel}",
        "path": rel,
        "size": e["size"],
        "sha256": e["sha256"],
        "format": fmt or e["format"],
        "magic": e["magic"],
        "source": source,
        "rights_ref": source,
        "origin": origin,
        "attached_to": [],
        "triage": {
            "flags": [exclude_reason] if exclude_reason else [],
            "exclude_reason": exclude_reason,
            "dup_group": None,
            "canonical": True,
            "canonical_of": None,
            "convert": convert,
            "route": route,
            "relevance_tier_meta": None,
        },
    }


def _zst(lines: list[bytes]) -> bytes:
    import zstandard

    return zstandard.ZstdCompressor(level=3).compress(b"".join(lines))


def write_raw_files(
    out: Path,
    rows: list[dict],
    *,
    name: str = "synth-raw",
    sample: dict | None = None,
    rights: dict | None = None,
    source: str = SOURCE,
) -> dict[str, str]:
    """합성 raw_files 산출물을 `<out>/ingest/<name>/<id12>/` 에 쓰고 pdf2md 파라미터 `raw` 꼴 {ref, content_id, path} 를 돌려준다."""
    m = _core()
    rows = sorted(rows, key=lambda r: r["id"])
    w = m.ArtifactWriter(out, tool="ingest", name=name)
    (w.path / "index").mkdir()
    lines = [
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        + b"\n"
        for r in rows
    ]
    (w.path / "index/shard_000000.jsonl.zst").write_bytes(_zst(lines))
    params = {"source": source, "adapter": "synth", "sample": sample, "limit": None}
    body = {
        "tool": "ingest",
        "tool_version": "0.1.0",
        "role": "raw",
        "command": "register",
        "contract_version": 7,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    m.write_resolved_config(w.path, body=body)
    (w.path / m.MEASURES_NAME).write_text(
        json.dumps({"ingest.rows": len(rows)}) + "\n", encoding="utf-8"
    )
    key = (
        "sha256:"
        + hashlib.sha256(
            json.dumps([name, [r["id"] for r in rows], sample], sort_keys=True).encode()
        ).hexdigest()
    )
    final = w.commit(
        {
            "contract_version": 7,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "raw_files",
            "provenance_class": "human",
            "parents": [],
            "producer": {
                "tool": "ingest",
                "tool_version": "0.1.0",
                "engine": "builtin",
                "engine_versions": {},
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": m.params_hash(params),
            "resolved_config": m.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(rights or RIGHTS_OK),
            "measures": m.MEASURES_NAME,
        }
    )
    man = m.read_manifest(final)
    rel = final.relative_to(out).as_posix()
    return {
        "ref": f"art://ingest/{name}@v{man['version']}",
        "content_id": man["content_id"],
        "path": f"<output>/{rel}",
    }


def selection_tsv(
    entries: list[dict],
    *,
    source: str = SOURCE,
    stratum: str = "synth",
    bad_sha: set[str] | None = None,
    scripts: dict[str, str] | None = None,
) -> bytes:
    """파일럿 선정 목록(§5.4 열 `source path sha256 size stratum script` — script 는 계약 판 1.3). bad_sha = sha256 을 일부러 틀릴
    fixture 이름, scripts = {fixture 이름: ko|latin|other}(없으면 fixture 기대의 script, 그것도 없으면 ko)."""
    bad_sha = bad_sha or set()
    scripts = scripts or {}
    buf = io.StringIO()
    buf.write("# 합성 파일럿 선정 목록(시험용)\n")
    buf.write("source\tpath\tsha256\tsize\tstratum\tscript\n")
    for e in sorted(entries, key=lambda x: x["rel"]):
        sha = e["sha256"]
        if e["name"] in bad_sha:
            sha = hashlib.sha256(b"wrong:" + sha.encode()).hexdigest()
        script = scripts.get(e["name"]) or e.get("script") or "ko"
        buf.write(f"{source}\t{e['rel']}\t{sha}\t{e['size']}\t{stratum}\t{script}\n")
    return buf.getvalue().encode("utf-8")


def pilot_params(
    sel_rel: str, sel_bytes: bytes, *, inputs: list[str] | None = None
) -> dict[str, Any]:
    """파일럿 방식 파라미터의 입력 부분(source_entry 꼴 + pilot_selection)."""
    return {
        "source": SOURCE,
        "adapter": "police_pdf",
        "inputs": inputs if inputs is not None else [f"{SUBDIR}/*.pdf"],
        "id_fields": [],
        "rights": dict(RIGHTS_OK),
        "pilot_selection": {"path": sel_rel, "sha256": hashlib.sha256(sel_bytes).hexdigest()},
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(prog="make_raw")
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    ents = write_corpus(a.corpus)
    ref = write_raw_files(a.out, [raw_row(e) for e in ents.values()])
    print(json.dumps(ref, ensure_ascii=False))
