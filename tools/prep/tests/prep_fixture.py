# SPDX-License-Identifier: Apache-2.0
"""prep 시험 재료 — 합성 상류(tests/vslice/make_upstream.py)와 그 위에 손으로 짓는 id_registry(spine API 로 manifest).

registry 는 pbench ids 가 낼 꼴(types.toml id_registry, docs/tools/pbench.md §3.4)을 따른 시험용 사본이다 — 실물 연결은 한 줄 시험에서.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from pmodel_core import manifest as mf
from pmodel_prep.shards import write_sharded

REPO = Path(__file__).resolve().parents[3]
PREP_SRC = REPO / "tools/prep/src"


def load_upstream_module() -> Any:
    if "vslice_upstream" in sys.modules:
        return sys.modules["vslice_upstream"]
    spec = importlib.util.spec_from_file_location(
        "vslice_upstream", REPO / "tests/vslice/make_upstream.py"
    )
    mu = sys.modules["vslice_upstream"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mu)  # type: ignore[union-attr]
    return mu


#: 판 1 보존 단위 표본(시험용) — 판례 시점 분리 하나(문서째)·법령 조문 항목 하나
DEFAULT_UNITS = (
    {
        "kind": "doc",
        "source": "precedent",
        "doc_id": "prec:990001",
        "item_key": None,
        "group_id": "group:990001",
        "reason": "time_split",
        "train_policy": "exclude_doc",
    },
    {
        "kind": "item",
        "source": "law",
        "doc_id": "law:9900012025010199001",
        "item_key": "제3조",
        "group_id": "group:item:law:9900012025010199001#제3조",
        "reason": "item_sample",
        "train_policy": "exclude_item",
    },
)


def unit_id(u: dict[str, Any]) -> str:
    return f"doc:{u['doc_id']}" if u["kind"] == "doc" else f"item:{u['doc_id']}#{u['item_key']}"


def make_registry(
    output_dir: Path,
    texts: dict[str, tuple[Path, str]],
    *,
    units: tuple[dict[str, Any], ...] = DEFAULT_UNITS,
    sources: list[str] | None = None,
    name: str = "vslice-registry",
    limit: int | None = None,
) -> tuple[Path, str]:
    """id_registry 산출물 하나(tool = pbench — 시험용 사본). texts = {원천: (text 디렉터리, content_id)}."""
    rows = sorted(
        ({"unit_id": unit_id(u), **u} for u in units if u["source"] in texts),
        key=lambda r: r["unit_id"],
    )
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    parents = [{"role": "text", "content_id": cid} for _d, cid in texts.values()]
    head = {
        "version": "v0",
        "purpose": "study",
        "rules_version": 1,
        "seed": 0,
        "regroup_keys": ["doc_id", "case_key", "context_hash"],
        "sources": sorted(sources if sources is not None else texts),
        "inputs": parents,
        "counts": counts,
    }
    params = {
        "text": [
            {
                "ref": f"art://ingest/{s}-text@v1",
                "content_id": cid,
                "path": "<output>/" + d.relative_to(output_dir).as_posix(),
            }
            for s, (d, cid) in sorted(texts.items())
        ],
        "limit": limit,
        "seed": 0,
        "fixture": "tools/prep/tests",
    }
    body = {
        "tool": "pbench",
        "tool_version": "0.1.0",
        "role": "id_registry",
        "command": "ids",
        "contract_version": 1,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(output_dir, tool="pbench", name=name)
    (w.path / "registry.json").write_text(
        json.dumps(head, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    write_sharded(w.path / "units", rows, 50_000, allow_empty=True)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    key = mf.derivation_key(
        parents=parents,
        params_hash=mf.params_hash(params),
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="pbench",
        tool_version="0.1.0",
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
            "type": "id_registry",
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": "pbench",
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": mf.params_hash(params),
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
            "measures": mf.MEASURES_NAME,
        }
    )
    return final, mf.read_manifest(final)["content_id"]


def ref(output_dir: Path, d: Path, ref_name: str) -> dict[str, str]:
    return {
        "ref": ref_name,
        "content_id": mf.read_manifest(d)["content_id"],
        "path": "<output>/" + Path(d).relative_to(output_dir).as_posix(),
    }


CONFIG_PII = [
    "resident_id",
    "phone",
    "account",
    "passport",
    "driver_license",
    "foreigner_id",
    "email",
    "vehicle_plate",
    "street_address",
]
CONFIG_KEEP = ["case_number", "statute_citation"]


def clean_params(
    output_dir: Path, text_dir: Path, reg_dir: Path, source: str, **over: Any
) -> dict[str, Any]:
    # 판 2: 설정 값(위생·대응표·표 규칙 …)은 저장소 recipes/police/config/clean.yaml 그대로, 원천 규칙은 그 파일의 것(없으면 가공본)
    import prep_v2_world as W  # noqa: PLC0415

    rule = (W.CFG.get("source_rules") or {}).get(source) or {"edition": "processed"}
    p = {
        **{k: W.cfg(k) for k in W.CLEAN_KEYS if k not in ("pii_mask", "pii_keep", "box_tables")},
        "source_rule": rule,
        "text": ref(output_dir, text_dir, f"art://ingest/{source}-text@v1"),
        "registry": ref(output_dir, reg_dir, "art://pbench/vslice-registry@v1"),
        "pii_mask": CONFIG_PII,
        "pii_keep": CONFIG_KEEP,
        "box_tables": "normalize_to_gfm",
    }
    p.update(over)
    return p


def run_prep(
    output_dir: Path,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> tuple[int, dict[str, Any] | None, str]:
    """도구를 하위 프로세스로(spine 이 띄우는 꼴 그대로) → (끝 코드, status, stderr)."""
    import os  # noqa: PLC0415

    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"clean": name},
                "stage": "clean",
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
        "clean",
        "--params",
        str(pf),
        "--out",
        str(output_dir),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=300, cwd=REPO)
    sample = params.get("limit") is not None
    sp = run_dir / ("status.sample.json" if sample else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr


def make_empty_marks(output_dir: Path, cleans: list[Path]) -> Path:
    """Synthetic consumer fixture, not a clean_cross result or dedup oracle.

    Header covers the exact immutable fixture cleans. Tests needing actual cross
    decisions must construct marked rows or run cross instead.
    """
    refs = [ref(output_dir, d, "art://prep/fixture@v1") for d in cleans]
    parents = [{"role": "cleans", "content_id": r["content_id"]} for r in refs]
    params = {"cleans": refs, "fixture": "empty-consumer-marks"}
    body = {
        "tool": "prep",
        "tool_version": "0.1.0",
        "role": "marks",
        "command": "cross",
        "contract_version": 2,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    key = mf.derivation_key(
        parents=parents,
        params_hash=mf.params_hash(params),
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="prep",
        tool_version="0.1.0",
        engine=None,
        engine_versions=None,
        contract_version=2,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    w = mf.ArtifactWriter(output_dir, tool="prep", name="fixture-marks-" + key[-12:])
    (w.path / "marks.json").write_text(
        json.dumps(
            {
                "rules": {},
                "inputs": parents,
                "counts": {"marked_docs": 0, "marked_records": 0},
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    return w.commit(
        {
            "contract_version": 2,
            "resumed_from": None,
            "derivation_key": key,
            "name": "fixture-marks-" + key[-12:],
            "type": "clean_marks",
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": "prep",
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": mf.params_hash(params),
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
            "measures": mf.MEASURES_NAME,
        }
    )
