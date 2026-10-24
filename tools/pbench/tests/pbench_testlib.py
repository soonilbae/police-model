# SPDX-License-Identifier: Apache-2.0
"""pbench 단위 시험 공용 — 합성 상류(tests/vslice/make_upstream.py)를 임시 루트에 만들고 도구를 하위 프로세스로 돌린다."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _mu():
    if "vslice_upstream" in sys.modules:
        return sys.modules["vslice_upstream"]
    spec = importlib.util.spec_from_file_location(
        "vslice_upstream", REPO / "tests/vslice/make_upstream.py"
    )
    mu = sys.modules["vslice_upstream"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mu)
    return mu


def ref(out: Path, tool: str, name: str) -> dict:
    d = sorted(p.parent for p in (Path(out) / tool / name).glob("*/manifest.json"))[-1]
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://{tool}/{name}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + d.relative_to(out).as_posix(),
    }


def run(
    tool: str,
    command: str,
    params: dict,
    out: Path,
    run_dir: Path,
    *,
    outputs: dict | None = None,
    extra: list[str] = (),
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"bundle_version": 1, "params": params, "outputs": outputs or {}}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            f"pmodel_{tool}",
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
    )
    sample = params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    return (
        p.returncode,
        (json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None),
        p.stdout + p.stderr,
    )


def ids_params(out: Path, **kw) -> dict:
    p = {
        "text": [ref(out, "ingest", f"{s}-text") for s in ("law", "precedent", "admrul")],
        "time_split_after": "2025-07",
        "item_sampling": {
            "per_statute": 1,
            "police_statute_max": 5,
            "police_ministries": ["경찰청"],
        },
        "source_doc_policy": "keep_in_cpt",
        "regroup_keys": ["doc_id", "case_key", "context_hash", "question_near_dup"],
    }
    p.update(kw)
    return p


@pytest.fixture(scope="session")
def upstream_root(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("vslice-up")
    _mu().build(root)
    return root


@pytest.fixture
def fresh(upstream_root, tmp_path) -> Path:
    """상류만 든 새 출력 루트(시험마다)."""
    dst = tmp_path / "root"
    shutil.copytree(upstream_root, dst)
    return dst / "output"


def make_upstream(root: Path, **kw):
    return _mu().build(root, **kw)


PII_MASK = [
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


def fake_clean(out: Path, source: str, *, rights: dict | None = None) -> dict:
    """prep clean 꼴의 시험용 정제 문서(마스킹·표 정규화 없이 라벨만 「미판정」) — prep 구현과 무관하게 하류를 시험하려고.

    parents = text(같은 원천 ingest 산출) + registry(지금 출력 루트의 id-registry-v0). 반환 = 참조."""
    from pmodel_core import manifest as mf  # noqa: PLC0415 — 시험에서만 spine API 로 씀
    from pmodel_pbench import _frame as F  # noqa: PLC0415
    from pmodel_pbench import typechecks as T  # noqa: PLC0415

    text = ref(out, "ingest", f"{source.replace('_', '-')}-text")
    reg = ref(out, "pbench", "id-registry-v0")
    tdir = Path(out) / text["path"][len("<output>/") :]
    tm = mf.read_manifest(tdir)
    rows, boxes = [], 0
    for r in F.iter_shards(tdir / "documents"):
        tri = r["metadata"].get("triage") or {}
        boxes += T.box_blocks(r["text"])
        rows.append(
            {
                **r,
                "attributes": {},
                "page_spans": [],
                "labels": {
                    "quality_bucket": "unjudged",
                    "relevance_tier": "U",
                    "exclude_reason": tri.get("exclude_reason"),
                    "pii": {"rules": "pii-1", "masked": {}},
                },
            }
        )
    w = mf.ArtifactWriter(out, tool="prep", name=f"{source.replace('_', '-')}-clean")
    F.write_sharded(w.path / "documents", rows)
    body = {
        "tool": "prep",
        "tool_version": "0.0.0",
        "role": "clean",
        "command": "clean",
        "contract_version": 1,
        "params": {"text": text, "registry": reg, "pii_mask": PII_MASK, "fixture": "fake_clean"},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text(
        json.dumps({"prep.box_tables": {"kept": {"irregular_columns": boxes}}}), encoding="utf-8"
    )
    parents = [
        {"role": "text", "content_id": text["content_id"]},
        {"role": "registry", "content_id": reg["content_id"]},
    ]
    key = mf.derivation_key(
        parents=parents,
        params_hash=mf.params_hash(body["params"]),
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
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
    w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": f"{source.replace('_', '-')}-clean",
            "type": "clean_text_jsonl",
            "provenance_class": "human",
            "parents": parents,
            "producer": {
                "tool": "prep",
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": mf.params_hash(body["params"]),
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights or tm["rights"],
            "measures": "measures.json",
        }
    )
    return ref(out, "prep", f"{source.replace('_', '-')}-clean")


def chain_to_candidates(out: Path, tmp: Path) -> list[dict]:
    """ids → fake clean(law·precedent) → derive bench 둘. 반환 = 후보 참조 목록."""
    rc, st, log = run("pbench", "ids", ids_params(out), out, tmp / "r-ids")
    assert rc == 0, log
    cands = []
    for s in ("law", "precedent"):
        clean = fake_clean(out, s)
        rc, st, log = run(
            "derive",
            "bench",
            {"clean": clean, "registry": ref(out, "pbench", "id-registry-v0")},
            out,
            tmp / f"r-bench-{s}",
        )
        assert rc == 0, log
        cands.append(ref(out, "derive", f"{s}-bench-candidates"))
    return cands
