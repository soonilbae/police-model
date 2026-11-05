# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, N806, T201 — isolated test child, lazy imports and metadata-only JSON
"""H23-R2 local-input regression runner: never print or persist source/output bodies."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import resource
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
TARGET_IDS = (
    "law:0036102022122733114:annex:별표:000100E",
    "law:0049362026042836282:annex:서식:001100F",
    "law:0058612025103103230:annex:별표:000100E",
    "law:0058612025103103230:annex:별표:000400E",
    "law:0068332026100201229:annex:서식:000100F",
    "law:0083232025123100599:annex:별표:001200E",
    "law:0097242026082401616:annex:서식:000200F",
    "law:0123282022120100359:annex:별표:000200E",
    "law:0058402021123103023:annex:서식:001500F",
)


def run(mode: str) -> dict:
    from pmodel_core import config, recipe, registry
    from pmodel_core import manifest as M
    from pmodel_prep import docclean as DC
    from pmodel_prep import hygiene as H
    from pmodel_prep import post
    from pmodel_prep import regmod as RM
    from pmodel_prep import textrules as T
    from pmodel_prep import typechecks as TC
    from pmodel_prep.clean import build_run
    from pmodel_prep.params import PrepParams
    from pmodel_prep.shards import iter_shards
    from pmodel_prep.tables import load_all

    resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
    bundle = recipe.load_bundle(config.load_settings(ROOT))
    plan = recipe.plan_stage(
        bundle, "clean", sample=None, limit=None, run_ids=["law"], accept_risk=None
    )[0]
    p = PrepParams.model_validate(plan.params)
    if mode == "legacy":
        # Observe the legacy gate counts in strict mode instead of D2-0372 per-document drops.
        p = p.model_copy(
            update={"hygiene": p.hygiene.model_copy(update={"gate_fail_drop_max_rate": None})}
        )
    active = [r for r in registry.aliases(ROOT / "output") if r["alias"] == "approved"]
    cid = next(
        (r["content_id"] for r in active if (r["tool"], r["name"]) == ("ingest", "law-text")),
        None,
    )
    if p.text is None or cid is None or cid != p.text.content_id:
        raise RuntimeError("R2_REAL_INPUT_ENV_missing_active_law_text")
    inp = ROOT / "output" / p.text.path.removeprefix("<output>/")
    if not (inp / "manifest.json").is_file():
        raise RuntimeError("R2_REAL_INPUT_ENV_missing_law_manifest")
    if M.read_manifest(inp)["content_id"] != cid:
        raise RuntimeError("R2_REAL_INPUT_ENV_manifest_identity")
    targets = set(TARGET_IDS)
    found = {r["id"]: r for r in iter_shards(inp / "documents") if r["id"] in targets}
    if set(found) != targets:
        raise RuntimeError("R2_REAL_INPUT_ENV_missing_required_ids")
    tables, failures = load_all(
        p.tables, ROOT, symbol_keep_categories=tuple(p.hygiene.symbol_keep_categories)
    )
    if failures:
        raise RuntimeError("R2_REAL_INPUT_ENV_tables_invalid")
    origin = M.read_manifest(inp)["provenance_class"]
    if p.registry is None:
        raise RuntimeError("R2_REAL_INPUT_ENV_missing_registry")
    registry_dir = ROOT / "output" / p.registry.path.removeprefix("<output>/")
    registry_active = next(
        (
            r["content_id"]
            for r in active
            if (r["tool"], r["name"]) == ("pbench", "id-registry-study-v0")
        ),
        None,
    )
    if registry_active != p.registry.content_id:
        raise RuntimeError("R2_REAL_INPUT_ENV_registry_not_active")
    registry_failures, head, units = TC.registry_problems(registry_dir)
    if (
        registry_failures
        or head is None
        or not RM.lineage_ok(ROOT / "output", head, cid, M.read_manifest(inp))
    ):
        raise RuntimeError("R2_REAL_INPUT_ENV_registry_invalid")
    legacy_sha = None
    if mode == "legacy":
        legacy_path = ROOT / "work/prep-v2/h23/r2/tests/legacy_wholeline_hygiene.py"
        if not legacy_path.is_file():
            raise RuntimeError("R2_REAL_INPUT_ENV_missing_frozen_legacy_code")
        legacy_sha = hashlib.sha256(legacy_path.read_bytes()).hexdigest()
        spec = importlib.util.spec_from_file_location("pmodel_prep._r2_legacy_guard", legacy_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("R2_REAL_INPUT_ENV_legacy_module")
        legacy = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = legacy
        spec.loader.exec_module(legacy)
        # D2-0371: docclean also asks for forced lines; the frozen legacy guard has none.
        _legacy_lines = legacy.normalize_reverted_lines
        legacy.normalize_reverted_lines = lambda buf, kind="normalize_reverted": (
            _legacy_lines(buf) if kind == "normalize_reverted" else 0
        )
        DC.H = legacy
        H = legacy
    elif mode != "current":
        raise ValueError("unsupported regression mode")
    # Protected bodies remain inside this bounded child; only overlap counts leave it.
    sys.path.insert(0, str(ROOT / "work/prep-v2/h20"))
    import h20lib as X

    run_a = build_run(
        p,
        tables,
        found[TARGET_IDS[0]]["source"],
        "text",
        RM.build(head, units, found[TARGET_IDS[0]]["source"]),
        md_origin=origin,
        digits=None,
        overlap={},
    )
    run_b = build_run(
        p,
        tables,
        found[TARGET_IDS[0]]["source"],
        "text",
        RM.build(head, units, found[TARGET_IDS[0]]["source"]),
        md_origin=origin,
        digits=None,
        overlap={},
    )
    records = []
    for rid in TARGET_IDS:
        raw = found[rid]
        before = hashlib.sha256(M.canonical_json(raw)).hexdigest()
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            out = DC.process(raw, run_a)
            again = DC.process(raw, run_b)
            if out.dropped or again.dropped:
                raise RuntimeError("required_real_document_was_dropped")
            rec = out.rec
            bag = TC.Bag()
            TC._doc_problems(
                bag,
                rec,
                clean=True,
                id_fields=None,
                cats=list(p.pii_mask or []),
                keep=list(p.pii_keep or []),
                ids=set(),
                prev=None,
                protect=[s for k in ("surrogate", "court_masked") for s in out.attrs.get(k, [])],
            )
            prefixed_attrs = {"pmodel__prep__" + k: v for k, v in out.attrs.items()}
            post._attr_rule(bag, rec, prefixed_attrs)
            post._compare(bag, again, rec, prefixed_attrs, run_b, SimpleNamespace(kind="doc"))
            gate = H.gate(
                rec["text"],
                run_a.cx,
                jamo_unrestored=bool((rec.get("labels") or {}).get("exclude_reason")),
            )
            fixed = H.rerun_idempotent(rec["text"], run_a.cx) == rec["text"]
            dialect_count = len(T.dialect_problems(rec["text"]))
            overlap = X.protected_overlap(rec["text"])
        unchanged = before == hashlib.sha256(M.canonical_json(raw)).hexdigest()
        issue_names = sorted({kind for kind, _message in bag.problems()})
        records.append(
            dict(
                document_id=rid,
                source_characters=len(raw["text"]),
                output_characters=len(rec["text"]),
                input_unchanged=unchanged,
                gate_chars=dict(out.gate.chars),
                gate_items=dict(out.gate.items),
                independent_gate_chars=dict(gate.chars),
                independent_gate_items=dict(gate.items),
                native_record_postcheck_issue_names=issue_names,
                native_record_postcheck_passed=not issue_names,
                dialect_problem_count=dialect_count,
                fixed_point=fixed,
                normalize_reverted_lines=out.st.get("normalize_reverted_lines", 0),
                protected_overlap_count=overlap,
                suppressed_stdout_characters=len(captured.getvalue()),
            )
        )
    return dict(
        mode=mode,
        environment="active approved ingest/law-text required; missing is failure, never skip",
        input_content_id=cid,
        approved_registry_content_id=p.registry.content_id,
        source_digest=M.tree_digest([ROOT / "tools/prep/src"], ROOT),
        legacy_code_sha256=legacy_sha,
        records=records,
        selected_documents=len(records),
        passed_documents=sum(
            r["input_unchanged"]
            and not sum(r["gate_chars"].values())
            and not sum(r["independent_gate_chars"].values())
            and r["native_record_postcheck_passed"]
            and not r["dialect_problem_count"]
            and r["fixed_point"]
            and not r["protected_overlap_count"]
            for r in records
        ),
        native_record_postcheck_scope="in-memory type/attribute/regeneration/gate/fixedpoint; full artifact postcheck belongs to whole check-only run",
        source_and_output_bodies_persisted=False,
    )


if __name__ == "__main__":
    try:
        result = run(sys.argv[1] if len(sys.argv) == 2 else "current")
    except Exception as error:
        print(
            json.dumps(
                dict(
                    ok=False,
                    error_type=type(error).__name__,
                    environment="R2 actual approved input regression; body details suppressed",
                )
            )
        )
        raise SystemExit(2) from None
    print(json.dumps(dict(ok=True, **result), ensure_ascii=False))
