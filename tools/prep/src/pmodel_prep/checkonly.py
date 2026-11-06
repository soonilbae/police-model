# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415 — 같은 패키지의 모듈 별칭·CLI와의 늦은 공통 함수 재사용
"""완료 산출물을 만들지 않는 clean 전체 검사. 임시 파일은 성공/실패 모두 문맥 종료 때 없앤다."""

from __future__ import annotations

import hashlib
import json
import resource
import shutil
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from . import checks, extrap, post
from . import clean as CL
from . import hygiene as H
from . import measures as MS
from . import partial as P
from ._vendor import manifest as M
from .shards import ShardWriter

Observer = Callable[[Path, Path, dict[str, Any]], Mapping[str, Any]]


def _findings(items: list[Any]) -> list[dict[str, Any]]:
    """입력에서 유래할 수 있는 message 본문은 보고에 복사하지 않는다."""
    return [
        {
            "item": x.item,
            "error": x.error,
            "message_length": len(x.message),
            "message_sha256": hashlib.sha256(x.message.encode()).hexdigest(),
        }
        for x in items
    ]


def run_check_only(
    bundle: dict[str, Any],
    input_out: Path,
    *,
    scratch_dir: Path,
    observer: Observer | None = None,
) -> dict[str, Any]:
    """native 전체 정제·게이트·postcheck를 임시 자리에서 수행한다.

    input_out는 읽기 전용이다. 승인 가드·키 인덱스·완성 산출 재사용을 호출하지 않는다.
    observer는 삭제 전 임시 문서에 독립 읽기 검사만 하고 본문 없는 수치 요약을 돌려준다.
    """
    from .cli import ROOT, SRC_DIR, _finish_measures, _workers, body_for, key_fn, parents_of

    started = time.monotonic()
    input_out = Path(input_out).resolve()
    scratch_dir = Path(scratch_dir).resolve()
    report: dict[str, Any] = {
        "mode": "check-only",
        "ok": False,
        "full_input": True,
        "artifact_created": False,
        "temporary_files_removed": True,
        "execution_approval_granted": False,
        "failures": [],
    }
    if scratch_dir == input_out or scratch_dir.is_relative_to(input_out):
        report["failures"] = [{"item": "check_only.scratch", "error": "param_invalid"}]
        return report
    raw = dict(bundle.get("params") or {})
    if raw.get("limit") is not None or raw.get("sample") is not None:
        report["failures"] = [{"item": "check_only.full_input_required", "error": "param_invalid"}]
        return report
    findings, ctx = checks.precheck(raw, input_out, command="clean", read_only_inputs=True)
    if findings:
        report["failures"] = _findings(findings)
        return report
    assert ctx.params is not None
    p = ctx.params
    body = body_for(p, "clean")
    source_digest = M.tree_digest([SRC_DIR], ROOT)
    report["source_digest"] = source_digest
    report["full_derivation_key"] = key_fn(body, parents_of(ctx))
    report["params_hash"] = M.params_hash(body["params"])
    report["source"] = ctx.source
    report["input_content_ids"] = [
        {"role": x.role, "content_id": x.m["content_id"]}
        for x in (ctx.body_in, ctx.qa_in, ctx.reg_in, ctx.digits_in)
        if x is not None
    ]
    base_rss = extrap.rss_now_mb()
    scratch_dir.mkdir(parents=True, exist_ok=True)
    temp_root: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="prep-check-only-", dir=scratch_dir) as tmp:
            tmp_out = Path(tmp)
            temp_root = tmp_out
            report["temporary_files_removed"] = False
            part = P.Partial(tmp_out, "sha256:" + "0" * 64, "clean")
            d = tmp_out / "checked"
            d.mkdir()
            prep = CL.prepare(ctx)
            assert prep.sample is None
            st_plan: Counter[str] = Counter()
            entries = CL.plan_entries(
                prep.run,
                prep.body_dir,
                prep.qa_dirs,
                None,
                st_plan,
                subset=prep.subset,
                spool_dir=tmp_out / "regroup",
            )
            results = CL.stream_shards(
                entries,
                part,
                "check-only",
                int(p.shard_docs or 10000),
                prep.run,
                workers=_workers(p),
                crash_after=0,
                on_crash=lambda: None,
            )
            tot = CL.merge_counters([x["tot"] for x in results])
            names = sorted({n for r in results for n in r["attr_names"]})
            for row in results:
                fname = f"shard_{row['idx']:06d}.jsonl.zst"
                for name in names:
                    f = part.dir / "attributes" / f"pmodel__prep__{name}" / fname
                    if not f.is_file():
                        writer = ShardWriter(f)
                        for doc_id in row["ids"]:
                            writer.write({"id": doc_id, "attributes": {}})
                        writer.close()
                if row["docs"]:
                    (d / "documents").mkdir(exist_ok=True)
                    shutil.copyfile(part.dir / "documents" / fname, d / "documents" / fname)
                    for name in names:
                        dest = d / "attributes" / f"pmodel__prep__{name}"
                        dest.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(
                            part.dir / "attributes" / f"pmodel__prep__{name}" / fname, dest / fname
                        )
            M.write_resolved_config(d, body=body)
            CL.write_dropped_docs(d, results)
            meas = MS.clean_measures(tot, post.clean_info(ctx, prep.run, st_plan))
            _finish_measures(
                meas,
                sample=None,
                wall=time.monotonic() - started,
                rss=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                base_rss=base_rss,
                bound=p.max_rss_mb,
                knobs=None,
            )
            probs = post.postcheck(
                d,
                out=input_out,
                measures=meas,
                params_raw=body["params"],
                body=body,
                read_only_inputs=True,
            )
            counts = Counter(name for name, _message in probs)
            report["failures"] += [
                {
                    "item": name,
                    "error": "postcheck_failed",
                    "message_length": len(message),
                    "message_sha256": hashlib.sha256(message.encode()).hexdigest(),
                }
                for name, message in probs[:16]
            ]
            report.update(
                documents=meas["prep.ledger"]["out"],
                ledger=meas["prep.ledger"],
                excluded_by_reason=meas["prep.excluded_docs"],
                gate_chars={c: tot[f"gate_chars.{c}"] for c in H.GATE_CLASSES},
                gate_items={c: tot[f"gate_items.{c}"] for c in H.GATE_CLASSES},
                gate_examples=[
                    {"id": row[0], "class": row[1], "pos": row[3]}
                    for result in results
                    for row in result["gate_left"]
                ][: CL.GATE_LEFT_MAX],
                normalize_reverted_lines=meas["prep.normalize_reverted_lines"],
                normalize_forced_lines=meas["prep.normalize_forced_lines"],
                postcheck={"passed": not probs, "problem_items": dict(counts)},
                peak_rss_mb=meas["prep.peak_rss_mb"],
                measurements={k: v for k, v in meas.items() if k not in MS.NONDETERMINISTIC},
            )
            report["ok"] = (
                not probs
                and not any(report["gate_chars"].values())
                and not any(report["gate_items"].values())
            )
            if observer is not None:
                report["observer"] = dict(observer(d, input_out, report))
                if report["observer"].get("ok") is False:
                    report["ok"] = False
    except Exception as ex:  # noqa: BLE001 — 입력 본문을 포함할 수 있는 예외 메시지는 기록하지 않음
        report["ok"] = False
        report["exception_type"] = type(ex).__name__
        kind = "input_invalid" if isinstance(ex, CL.InputFailError) else "internal_error"
        if isinstance(ex, OSError) and ex.errno == 28:
            kind = "disk_full"
        report["failures"].append({"item": "check_only.execution", "error": kind})
    finally:
        if M.tree_digest([SRC_DIR], ROOT) != source_digest:
            report["ok"] = False
            report["failures"].append(
                {"item": "check_only.source_changed", "error": "input_invalid"}
            )
        report["temporary_files_removed"] = temp_root is None or not temp_root.exists()
        if not report["temporary_files_removed"]:
            report["ok"] = False
            report["failures"].append({"item": "check_only.cleanup", "error": "internal_error"})
        report["wall_seconds"] = round(time.monotonic() - started, 3)
        report["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    return report


def write_report(path: Path, report: Mapping[str, Any], input_out: Path) -> None:
    path = Path(path).resolve()
    root = Path(input_out).resolve()
    if path == root or path.is_relative_to(root):
        raise ValueError("check-only 보고는 실제 output 밖에 저장해야 함")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
