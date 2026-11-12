# SPDX-License-Identifier: Apache-2.0
"""chunk 단위 시험 공용 — 시험용 정제 문서 산출물(prep clean 꼴, spine 없이 도구 자기 vendor 로)·도구 하위 프로세스.

이 파일은 spine·다른 도구를 import 하지 않는다(시험이 도구 단독으로 돎)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from pmodel_chunk import _frame as F
from pmodel_chunk._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "chunk" / "src"
RIGHTS_ALL = {k: "allow" for k in M.RIGHT_ACTIONS}


def doc(
    doc_id: str,
    text: str,
    *,
    source: str = "precedent",
    kind: str = "precedent",
    src: dict[str, Any] | None = None,
    exclude: str | None = None,
    role: str | None = None,
    origin: str | None = None,
) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "doc_kind": kind,
        "render": {"dialect": "md-v1", "renderer": "test", "version": "1"},
        "src": src or {},
    }
    if role:
        meta["doc_role"] = role
    if origin:
        meta["origin_method"] = origin
    return {
        "id": doc_id,
        "text": text,
        "source": source,
        "metadata": meta,
        "attributes": {},
        "page_spans": [],
        "labels": {"exclude_reason": exclude},
    }


def make_clean(
    out: Path, name: str, docs: list[dict[str, Any]], *, rights: dict | None = None
) -> dict:
    """prep clean 꼴(판 1 — marks 없음) 산출물. 반환 = 참조 {ref, content_id, path}."""
    w = M.ArtifactWriter(out, tool="prep", name=name)
    F.write_sharded(w.path / "documents", sorted(docs, key=lambda r: r["id"]))
    body = {
        "tool": "prep",
        "tool_version": "0.0.0",
        "role": "clean",
        "command": "clean",
        "contract_version": 1,
        "params": {"fixture": name},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    key = M.derivation_key(
        parents=[],
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool="prep",
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    final = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "clean_text_jsonl",
            "provenance_class": "human",
            "parents": [],
            "producer": {
                "tool": "prep",
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights or RIGHTS_ALL,
            "measures": "measures.json",
        }
    )
    return ref_of(out, final)


def ref_of(out: Path, d: Path) -> dict[str, str]:
    m = json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://{m['producer']['tool']}/{m['name']}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + Path(d).relative_to(out).as_posix(),
    }


def latest(out: Path, tool: str, name: str) -> dict[str, str]:
    d = sorted(p.parent for p in (Path(out) / tool / name).glob("*/manifest.json"))[-1]
    return ref_of(out, d)


def run(
    command: str,
    params: dict,
    out: Path,
    run_dir: Path,
    *,
    outputs: dict | None = None,
    extra: list[str] = (),
    env: dict | None = None,
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"bundle_version": 1, "params": params, "outputs": outputs or {}}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    import os  # noqa: PLC0415

    e = {**os.environ, "PYTHONPATH": str(SRC), **(env or {})}
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_chunk",
            command,
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
        env=e,
    )
    sample = params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    return (
        p.returncode,
        (json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None),
        p.stdout + p.stderr,
    )


def rows_of(out: Path, ref: dict[str, str]) -> list[dict[str, Any]]:
    d = Path(out) / ref["path"][len("<output>/") :]
    return list(F.iter_shards(d / "documents"))
