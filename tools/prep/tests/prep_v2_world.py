# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험: 필요한 자리의 늦은 import
"""prep 판 2 dev 시험 재료 — 합성 입력(text·md·qa·registry·digits)을 spine manifest API 로 짓고 도구를 하위 프로세스로 돌린다.

설정 값은 저장소의 `recipes/police/config/clean.yaml`(실제 대응표 파일·해시 포함)에서 읽는다 — 시험에 설정을 다시 적지 않음.
평가 쪽 fixture 는 가짜 문항만(실제 기출을 fixture 에 넣지 않음).
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml
from pmodel_core import manifest as mf
from pmodel_prep.shards import write_sharded

REPO = Path(__file__).resolve().parents[3]
PREP_SRC = REPO / "tools/prep/src"
CFG = yaml.safe_load((REPO / "recipes/police/config/clean.yaml").read_text(encoding="utf-8"))[
    "clean"
]
# 게이트 의미 시험은 엄격 모드(문서 하나라도 걸리면 실패)로 본다. 문서 단위로 빼는 모드(D2-0372)는
# test_normalize_forced_r4.py 가 값을 직접 넣어 따로 시험한다.
CFG["hygiene"]["gate_fail_drop_max_rate"] = None
CLEAN_KEYS = (
    "pii_mask", "pii_keep", "box_tables", "annex_train_keep", "near_empty_docs", "train_exclude_docs", "hygiene", "tables",
    "table_rules", "page_roles_mark", "near_empty_page_chars", "ad_marking", "formula_delimiters", "think_spans", "shard_docs",
)  # fmt: skip
CROSS_KEYS = (
    "hygiene",
    "tables",
    "formula_delimiters",
    "near_dup",
    "dedup_priority",
    "eval_overlap",
    "ad_marking",
    "shard_docs",
)


def cfg(key: str) -> Any:
    return copy.deepcopy(CFG[key])


def put(d: Path, ref_name: str, out: Path) -> dict[str, str]:
    m = mf.read_manifest(d)
    return {
        "ref": ref_name,
        "content_id": m["content_id"],
        "path": "<output>/" + Path(d).relative_to(out).as_posix(),
    }


def make_art(
    out: Path,
    tool: str,
    name: str,
    type_: str,
    *,
    fill: Any,
    params: dict[str, Any] | None = None,
    parents: list[dict[str, str]] | None = None,
    rights: dict[str, str] | None = None,
    provenance: str = "human",
    sample: bool = False,
) -> Path:
    """산출물 하나 — fill(w.path) 가 파일을 채움. params 는 resolved_config 본문에 들어감(원천 이름 `source` 등)."""
    parents = parents or []
    prm = dict(params or {})
    if sample:
        prm["limit"] = 1
    body = {
        "tool": tool, "tool_version": "0.0.1", "role": type_, "command": "fixture", "contract_version": 1,
        "params": prm, "params_hash_excludes": [], "parents_in_run": {},
    }  # fmt: skip
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    fill(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    key = mf.derivation_key(
        parents=parents, params_hash=mf.params_hash(prm), resolved_config_sha256=mf.resolved_config_sha256(body=body), tool=tool,
        tool_version="0.0.1", engine=None, engine_versions=None, contract_version=1, source_digest=None, image_digest=None,
        tokenizer_line=None, chat_line=None, seed=None,
    )  # fmt: skip
    final = w.commit(
        {
            "contract_version": 1, "resumed_from": None, "derivation_key": key, "name": name, "type": type_,
            "provenance_class": provenance, "parents": parents,
            "producer": {"tool": tool, "tool_version": "0.0.1", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
            "params_hash": mf.params_hash(prm), "resolved_config": mf.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None,
            "rights": rights or dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "measures": mf.MEASURES_NAME,
        }
    )  # fmt: skip
    return final


def text_art(out: Path, name: str, source: str, docs: list[dict[str, Any]], **kw: Any) -> Path:
    def fill(p: Path) -> None:
        write_sharded(p / "documents", sorted(docs, key=lambda r: r["id"]), 10000, allow_empty=True)

    return make_art(out, "ingest", name, "text_jsonl", fill=fill, params={"source": source}, **kw)


def md_art(out: Path, name: str, source: str, docs: list[dict[str, Any]], **kw: Any) -> Path:
    def fill(p: Path) -> None:
        write_sharded(p / "documents", sorted(docs, key=lambda r: r["id"]), 10000, allow_empty=True)

    return make_art(out, "pdf2md", name, "md_docs", fill=fill, params={"source": source}, **kw)


def qa_art(out: Path, name: str, source: str, recs: list[dict[str, Any]], **kw: Any) -> Path:
    def fill(p: Path) -> None:
        write_sharded(p / "records", sorted(recs, key=lambda r: r["id"]), 10000, allow_empty=True)

    return make_art(out, "ingest", name, "qa_jsonl", fill=fill, params={"source": source}, **kw)


def digits_art(out: Path, name: str, md_cid: str, rows: list[dict[str, Any]]) -> Path:
    def fill(p: Path) -> None:
        write_sharded(p / "documents", sorted(rows, key=lambda r: r["id"]), 10000, allow_empty=True)

    return make_art(
        out,
        "pdf2md",
        name,
        "page_digits_jsonl",
        fill=fill,
        params={"md": md_cid},
        provenance="derived",
    )


def registry_art(
    out: Path,
    name: str,
    units: list[dict[str, Any]],
    sources: list[str],
    inputs: list[dict[str, str]],
    *,
    purpose: str = "study",
) -> Path:
    rows = sorted(
        (
            {
                "unit_id": (
                    f"doc:{u['doc_id']}"
                    if u["kind"] == "doc"
                    else f"item:{u['doc_id']}#{u['item_key']}"
                    if u["kind"] == "item"
                    else f"record:{u['doc_id']}"
                ),
                **u,
            }
            for u in units
        ),
        key=lambda r: r["unit_id"],
    )
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    head = {
        "version": "v0",
        "purpose": purpose,
        "rules_version": 1,
        "seed": 0,
        "regroup_keys": ["doc_id"],
        "sources": sorted(sources),
        "inputs": inputs,
        "counts": counts,
    }

    def fill(p: Path) -> None:
        (p / "registry.json").write_text(
            json.dumps(head, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        write_sharded(p / "units", rows, 50000, allow_empty=True)

    return make_art(out, "pbench", name, "id_registry", fill=fill, params={}, provenance="derived")


def unit(
    kind: str,
    source: str,
    doc_id: str,
    *,
    item_key: str | None = None,
    reason: str = "time_split",
    policy: str = "exclude_doc",
) -> dict[str, Any]:
    uid = (
        f"doc:{doc_id}"
        if kind == "doc"
        else f"item:{doc_id}#{item_key}"
        if kind == "item"
        else f"record:{doc_id}"
    )
    return {
        "kind": kind,
        "source": source,
        "doc_id": doc_id,
        "item_key": item_key,
        "group_id": f"group:{uid}",
        "reason": reason,
        "train_policy": policy,
    }


def text_doc(doc_id: str, text: str, source: str = "synth", **meta: Any) -> dict[str, Any]:
    m = {"render": {"dialect": "raw", "renderer": "ingest.fixture", "version": "1"}, **meta}
    return {"id": doc_id, "text": text, "source": source, "metadata": m}


def clean_raw(source_rule: dict[str, Any], **over: Any) -> dict[str, Any]:
    p = {k: cfg(k) for k in CLEAN_KEYS}
    p["source_rule"] = source_rule
    p.update(over)
    return p


def cross_raw(source_rules: dict[str, Any], **over: Any) -> dict[str, Any]:
    p = {k: cfg(k) for k in CROSS_KEYS}
    p["source_rules"] = source_rules
    p["min_chars"] = 12
    p.update(over)
    return p


def run_prep(
    out: Path,
    run_dir: Path,
    command: str,
    params: dict[str, Any],
    *,
    name: str,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> tuple[int, dict[str, Any] | None, str]:
    """도구를 하위 프로세스로(spine 이 띄우는 꼴 그대로) → (끝 코드, status, stderr)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    role = "clean" if command == "clean" else "marks"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {role: name},
                "stage": command,
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {**os.environ, "PYTHONPATH": str(PREP_SRC), **(env or {})}
    argv = [
        sys.executable,
        "-m",
        "pmodel_prep",
        command,
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=REPO)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr


def final_dir(out: Path, st: dict[str, Any], role: str) -> Path:
    return out / st[role]


def md_doc(
    path: str,
    pages: list[dict[str, Any]],
    *,
    parts: list[dict[str, Any]] | None = None,
    page_basis: str = "pdf-physical",
    triage: dict[str, Any] | None = None,
    tables: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """md_docs 레코드 한 줄 — pages[i] = {text, label?, flags?, blocks?: [(kind, continues_prev)] (문단 `\\n\\n` 순서)}. 쪽 지도·블록 위치를 본문에서 계산."""
    md = ""
    page_map: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    for i, pg in enumerate(pages, 1):
        label = pg.get("label")
        marker = (
            f"<!-- page: {i} label={json.dumps(label, ensure_ascii=False)} -->\n"
            if label is not None
            else f"<!-- page: {i} -->\n"
        )
        md += marker
        start = len(md)
        paras = pg["text"].split("\n\n")
        kinds = pg.get("blocks") or [("text", False)] * len(paras)
        pos = start
        for para, (kind, cont) in zip(paras, kinds, strict=True):
            blocks.append(
                {
                    "page": i,
                    "kind": kind,
                    "start_char": pos,
                    "end_char": pos + len(para),
                    "continues_prev": bool(cont),
                    "source_bbox": [0, 0, 1, 1],
                }
            )
            pos += len(para) + 2
        md += pg["text"] + "\n\n"
        ent: dict[str, Any] = {"page": i, "label": label, "start_char": start, "end_char": len(md)}
        if pg.get("flags"):
            ent["flags"] = list(pg["flags"])
        page_map.append(ent)
    return {
        "id": "md:" + path, "source_id": "raw:" + path, "md": md, "page_basis": page_basis, "pages_total": len(pages), "page_map": page_map,
        "pages_excluded": [], "extractor": {"tool": "pdf2md", "engine": "mineru", "engine_version": "0"}, "quality": {"body_chars": len(md)},
        "triage": triage or {"flags": [], "exclude_reason": None}, "blocks": blocks, "page_parts": parts or [], "tables": tables or [], "figures": [],
    }  # fmt: skip


def mutant_src(tmp: Path, edits: dict[str, list[tuple[str, str]]], *, name: str = "mutant") -> Path:
    """`tools/prep/src` 를 tmp/<name>/tools/prep/src 로 복사하고 `edits = {pmodel_prep 안 파일: [(옛 글, 새 글)]}` 를 적용(음성 대조용 — 원본은 건드리지 않음).
    도구가 저장소 뿌리를 소스 위치에서 셈하므로(parents[4]) 같은 모양으로 놓고 `recipes`·`corpus` 를 심볼릭 링크로 이음."""
    import shutil

    root = tmp / name
    dst = root / "tools/prep/src"
    shutil.copytree(PREP_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("recipes", "corpus"):
        (root / d).symlink_to(REPO / d)
    for rel, pairs in edits.items():
        f = dst / "pmodel_prep" / rel
        text = f.read_text(encoding="utf-8")
        for old, new in pairs:
            assert text.count(old) == 1, f"{rel}: 깨뜨릴 자리가 {text.count(old)}번 — {old!r}"
            text = text.replace(old, new)
        f.write_text(text, encoding="utf-8")
    return dst
