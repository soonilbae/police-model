# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415 — 모듈 한 글자 별칭
"""`cross` 종료 검사(docs/tools/prep.md §17.14) — clean_marks 의 checks + 도구 고유 검사. 평가 겹침·위생은 표본을 다시 유도해 대조한다(전수가 아님 —
표시 줄 앞쪽 K 개 + 표시 없는 단위 K 개). 평가 쪽 글은 메모리에만 있고 실패 메시지에도 글자를 싣지 않는다(파일 이름·창 수만)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import artifacts as A
from . import checks
from . import cross as CX
from . import dedup as DD
from . import evalmatch as EM
from . import measures as MS
from . import qahygiene as QH
from ._vendor import manifest as M
from .shards import iter_shards, read_jsonl_zst, shard_paths
from .typechecks import Bag, Problems
from .typechecks2 import marks_problems

SAMPLE_K = 200
NO_EVAL_WINDOW = 20


def postcheck(
    d: Path,
    out: Path,
    body: Mapping[str, Any],
    *,
    measures: Mapping[str, Any] | None,
    params_raw: Mapping[str, Any] | None,
    timing: dict[str, float] | None,
) -> Problems:
    from . import post  # noqa: PLC0415

    probs: Problems = []
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    want = {MS.NS + n for n in (*MS.CROSS_NAMES, *MS.COMMON_NAMES)}
    if set(meas) != want:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ cross 이름: 빠짐 {sorted(want - set(meas))}, 남음 {sorted(set(meas) - want)}",
            )
        )
    if (d / M.MANIFEST_NAME).is_file():
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
    probs += marks_problems(d)
    import time

    t_r3 = time.monotonic()
    findings, ctx = checks.precheck(raw, out, command="cross", key_of=None)
    if timing is not None:
        timing["r3_seconds"] = time.monotonic() - t_r3
    if findings or ctx.params is None:
        return [
            *probs,
            (
                "prep.marks_reference_inputs",
                "입력을 다시 읽지 못해 대조할 수 없다: "
                + "; ".join(f"[{x.item}] {x.message}" for x in findings[:4]),
            ),
        ]
    p = ctx.params
    cp = CX.prepare(ctx)
    bag = Bag()
    rows = _read_marks(d)
    # 표시 줄이 가리키는 단위가 입력에 있나
    ids_doc = {r["id"] for r in rows if r["unit"] == "doc"}
    ids_rec = {r["id"] for r in rows if r["unit"] == "record"}
    seen_d: set[str] = set()
    n_docs = n_recs = 0
    for a in cp.cleans:
        for r in iter_shards(a.dir / "documents"):
            n_docs += 1
            if r["id"] in ids_doc:
                seen_d.add(r["id"])
    seen_r: set[str] = set()
    for a in cp.qas:
        for r in iter_shards(a.dir / "records"):
            n_recs += 1
            if r["id"] in ids_rec:
                seen_r.add(r["id"])
    for x in sorted(ids_doc - seen_d)[:5]:
        bag.add("prep.marks_reference_inputs", f"표시 줄의 문서 {x} 가 입력에 없음")
    for x in sorted(ids_rec - seen_r)[:5]:
        bag.add("prep.marks_reference_inputs", f"표시 줄의 기록 {x} 가 입력에 없음")
    # 입력 목록(marks.inputs_cover): marks.json.inputs 에 이 run 이 받은 정제 산출·qa 가 모두 있음 — 소비자가 「검사했으나 표시 없음」과 「검사하지 않음」을 가르는 근거
    try:
        listed = {
            x.get("content_id")
            for x in json.loads((d / "marks.json").read_text(encoding="utf-8")).get("inputs") or []
        }
        for a in (*cp.cleans, *cp.qas):
            if a.m["content_id"] not in listed:
                bag.add(
                    "marks.inputs_cover",
                    f"marks.json.inputs 에 입력 {a.role} {a.m['content_id'][:30]}… 가 없음",
                )
    except (OSError, ValueError) as e:
        bag.add("marks.inputs_cover", f"marks.json 을 읽지 못함: {e}")
    # 묶음 규칙
    _cluster_rule(bag, rows, cp)
    # 근접 중복 다시 재기(표본)
    _near_verified(bag, rows, cp)
    # 평가 겹침·학습 QA 위생 표본 다시 유도
    _eval_rule(bag, rows, cp)
    _qa_rule(bag, rows, cp)
    # 장부
    led = meas.get(MS.NS + "ledger") or {}
    marked = len(rows)
    if isinstance(led, Mapping):
        if (
            led.get("in") != led.get("marked", -1) + led.get("unmarked", -2)
            or led.get("out") != led.get("in")
            or led.get("dropped") != {}
        ):
            bag.add(
                "prep.ledger_closure",
                f"장부가 in = marked + unmarked · out = in · dropped = {{}} 를 어김: {led}",
            )
        if led.get("marked") != marked:
            bag.add("prep.ledger_closure", f"장부 marked {led.get('marked')} ≠ 표시 줄 {marked}")
        if p.limit is None and led.get("in") != n_docs + n_recs:
            bag.add(
                "prep.ledger_closure",
                f"장부 in {led.get('in')} ≠ 입력 문서 + 기록 {n_docs + n_recs}",
            )
    if (meas.get(MS.NS + "sample") is None) != (p.limit is None):
        bag.add("prep.ledger_closure", "prep.sample 이 표본 실행 여부와 맞지 않음")
    probs += bag.problems()
    # 평가 쪽 글 0
    probs += _no_eval_text(d, cp)
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("prep.no_absolute_paths", x) for x in post.abs_problems(d, roots)]
    return probs


def _read_marks(d: Path) -> list[dict[str, Any]]:
    out = []
    for sp in shard_paths(d / "marks"):
        out.extend(read_jsonl_zst(sp))
    return out


def _cluster_rule(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> None:
    by_cluster: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r.get("dup"):
            by_cluster.setdefault(r["dup"]["cluster"], []).append(r)
    docs = cp.doc_units
    excl = cp.excl_doc_units
    for cid, rs in by_cluster.items():
        reps = {r["dup"]["rep_id"] for r in rs}
        ids = {r["id"] for r in rs}
        if len(reps) != 1:
            bag.add("prep.cluster_rule", f"{cid}: 묶음의 대표가 하나가 아님 {sorted(reps)[:3]}")
            continue
        rep = next(iter(reps))
        if rep not in ids:
            bag.add("prep.cluster_rule", f"{cid}: 대표 {rep} 가 묶음 표시 줄에 없음")
        if rep in docs and not all(i in docs for i in ids):
            bag.add(
                "prep.cluster_rule",
                f"{cid}: 보존 문서 {rep} 가 대표임(보존 문서는 대표가 되지 않음)",
            )
        want = any(i in excl for i in ids)
        for r in rs:
            exp = bool(want and r["id"] not in docs)
            if bool(r["dup"]["of_reserved"]) != exp:
                bag.add(
                    "prep.cluster_rule",
                    f"{r['id']}: of_reserved {r['dup']['of_reserved']} ≠ 유도 {exp}",
                )
            if r["dup"]["kind"] == "exact" and r["dup"]["jaccard"] != 1.0:
                bag.add("prep.cluster_rule", f"{r['id']}: 정확 중복인데 jaccard ≠ 1.0")
        # 대표 순서: 같은 edition 순위 안에서 정제 글이 긴 쪽 — 다시 재려면 글이 필요해 표본(대표가 보존 문서가 아닐 때)만
    _ = cp


def _near_verified(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> None:
    nd = cp.p.near_dup
    assert nd is not None
    near = [r for r in rows if r.get("dup") and r["dup"]["kind"] == "near"]
    for r in near:
        if r["dup"]["jaccard"] < nd.threshold:
            bag.add(
                "prep.near_dup_verified",
                f"{r['id']}: 적힌 Jaccard {r['dup']['jaccard']} < 문턱 {nd.threshold}",
            )
    pick = sorted(
        near, key=lambda r: hashlib.sha256((r["id"] + r["dup"]["rep_id"]).encode()).hexdigest()
    )[:20]
    if not pick:
        return
    wanted = {r["id"] for r in pick} | {r["dup"]["rep_id"] for r in pick}
    by_cluster: dict[str, set[str]] = {}
    for r in rows:
        if r.get("dup") and r["dup"]["kind"] in ("near", "exact"):
            by_cluster.setdefault(r["dup"]["cluster"], set()).add(r["id"])
    for r in pick:
        wanted |= by_cluster.get(r["dup"]["cluster"], set())
    texts: dict[str, frozenset[int]] = {}
    identities: dict[str, tuple[Any, ...]] = {}
    for a in cp.cleans:
        for rec, attrs in __import__("pmodel_prep.outread", fromlist=["iter_out"]).iter_out(a.dir):
            if rec["id"] in wanted:
                spans = [
                    x
                    for k in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                    for x in attrs.get(k, [])
                ]
                norm = DD.shingle_text(DD.compare_text(rec["text"], spans))
                texts[rec["id"]] = DD.shingle_set64(norm)
                identities[rec["id"]] = (
                    norm,
                    DD.legal_identity(rec["text"], rec.get("metadata") or {}),
                    rec["source"],
                )
    if nd.guard is not None:
        clusters = {r["dup"]["cluster"] for r in pick}
        for cluster in clusters:
            members = sorted(by_cluster[cluster] & identities.keys())
            # 정확 중복으로 접힌 구성원은 같은 정규화 본문일 때 별도 서지 추정을 하지 않는다.
            unique = list({identities[i][0]: identities[i] for i in members}.values())
            if len(unique) > nd.guard.component_max_docs or any(
                not DD.guard_pair(a[0], b[0], a[1], b[1], a[2], b[2], nd.guard)
                for n, a in enumerate(unique)
                for b in unique[n + 1 :]
            ):
                bag.add("prep.near_dup_verified", "근접 묶음의 전체 구성원 보강 조건 불일치")
    for r in pick:
        mine = texts.get(r["id"])
        if mine is None:
            continue
        others = [texts[i] for i in by_cluster[r["dup"]["cluster"]] if i != r["id"] and i in texts]
        best = max((DD.jaccard(mine, o) for o in others), default=0.0)
        if best + 1e-4 < r["dup"]["jaccard"]:
            bag.add(
                "prep.near_dup_verified",
                f"{r['id']}: 다시 잰 묶음 안 최대 Jaccard {best:.4f} < 적힌 {r['dup']['jaccard']}",
            )


def _eval_rule(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> None:
    ix = cp.ix
    marked = [r for r in rows if r.get("eval")]
    if ix is None:
        if marked:
            bag.add("prep.eval_overlap_rule", "평가 색인이 없는데 평가 표시가 있음")
        return
    refs = set(ix.refs)
    w = ix.w
    for r in marked:
        ev = r["eval"]
        if not set(ev["eval_refs"]) <= refs:
            bag.add("prep.eval_overlap_rule", f"{r['id']}: eval_refs 가 평가 목록 밖")
        if ev["kind"] not in ("item", "item_answer", "passage"):
            bag.add("prep.eval_overlap_rule", f"{r['id']}: eval.kind {ev['kind']!r}")
    pick = sorted(marked, key=lambda r: hashlib.sha256((r["id"] + r["unit"]).encode()).hexdigest())[
        :SAMPLE_K
    ]
    want_doc = {r["id"] for r in pick if r["unit"] == "doc"}
    want_rec = {r["id"] for r in pick if r["unit"] == "record"}
    by_id = {(r["id"], r["unit"]): r for r in pick}
    if want_doc:
        from .outread import iter_out

        for a in cp.cleans:
            for rec, attrs in iter_out(a.dir):
                if rec["id"] not in want_doc:
                    continue
                spans = [
                    x
                    for k in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                    for x in attrs.get(k, [])
                ]
                norm, nmap = EM.norm_with_map(DD.compare_text(rec["text"], spans))
                ms = EM.find_matches(ix, norm, nmap)
                if not ms:
                    bag.add(
                        "prep.eval_overlap_rule",
                        f"{rec['id']}: 표시가 있는데 다시 대조하면 일치가 없음",
                    )
                    continue
                if any(m.length < w for m in ms):
                    bag.add("prep.eval_overlap_rule", f"{rec['id']}: 하한 {w} 미만 일치")
                kinds = {m.kind for m in ms}
                k = by_id[(rec["id"], "doc")]["eval"]["kind"]
                if k in ("item", "item_answer") and "stem" not in kinds:
                    bag.add(
                        "prep.eval_overlap_rule",
                        f"{rec['id']}: item 표시인데 질문 줄기 일치가 없음",
                    )
    if want_rec:
        for a in cp.qas:
            for rec in iter_shards(a.dir / "records"):
                if rec["id"] not in want_rec:
                    continue
                any_match = False
                for _path, text in CX.qa_fields(rec):
                    norm, nmap = EM.norm_with_map(text)
                    if EM.find_matches(ix, norm, nmap):
                        any_match = True
                        break
                q = (rec.get("prompt") or {}).get("question")
                jac_hit = bool(
                    isinstance(q, str)
                    and EM.stem_jaccard(
                        ix, q, cp.p.eval_overlap.stem_jaccard_min if cp.p.eval_overlap else None
                    )[0]
                )
                if not (any_match or jac_hit):
                    bag.add(
                        "prep.eval_overlap_rule",
                        f"{rec['id']}: 표시가 있는데 다시 대조하면 일치가 없음",
                    )


def _qa_rule(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> None:
    """학습 QA 기록 표시를 같은 게이트 함수로 다시 유도해 같은지 — 표시 줄 앞쪽 K 개 + 표시 없는 기록 K 개."""
    marked = {r["id"]: r for r in rows if r["unit"] == "record"}
    selected = None
    if cp.p.limit is not None:
        from .cross_run import _sample_ids

        selected = _sample_ids(cp, cp.p.limit)[1]
        if selected is not None and set(marked) - selected:
            bag.add("prep.qa_hygiene_rule", "표본 선택 밖의 QA 기록에 표시가 있음")
    mask_tags = cp.ts.mask_marking
    n_un = 0
    n_m = 0
    for a in cp.qas:
        for rec in iter_shards(a.dir / "records"):
            if selected is not None and rec["id"] not in selected:
                continue
            is_m = rec["id"] in marked
            if is_m:
                if n_m >= SAMPLE_K:
                    continue
                n_m += 1
            else:
                if n_un >= SAMPLE_K:
                    continue
                n_un += 1
            src = str(rec.get("source") or "")
            cx = cp.gate_ctx(src)
            hy = QH.counts(rec, CX.qa_fields(rec), cx, getattr(cp.p, "qa_policy", None))
            mask = False
            for _p, text in CX.qa_fields(rec):
                mask = mask or any(
                    m.group(1) in mask_tags for m in re.finditer(r"<([A-Z][A-Z0-9_]*)>", text)
                )
            expected = set(QH.flags(hy, getattr(cp.p, "qa_policy", None)))
            fail = "hygiene_fail" in expected
            got = marked.get(rec["id"])
            gflags = set((got or {}).get("flags") or [])
            if (gflags & {"hygiene_fail", "hygiene_mark"}) != expected or (
                "mask_tag" in gflags
            ) != mask:
                bag.add(
                    "prep.qa_hygiene_rule",
                    f"{rec['id']}: 표시 flags {sorted(gflags)} ≠ 다시 유도(hygiene_fail={fail}, mask_tag={mask})",
                )
            elif expected and (got or {}).get("hygiene") != {
                k: v for k, v in sorted(hy.items()) if v
            }:
                bag.add("prep.qa_hygiene_rule", f"{rec['id']}: hygiene 칸별 수가 다시 유도와 다름")
    _ = hashlib


def _no_eval_text(d: Path, cp: CX.CrossPrep) -> Problems:
    """평가 쪽 정규화 글을 겹치지 않는 20자 창으로 잘라, 하나라도 산출 디렉터리의 어느 파일(같은 정규화 뒤)에 나오면 실패 — 파일 이름·창 수만."""
    ix = cp.ix
    if ix is None:
        return []
    windows: set[str] = set()
    for sg in ix.segs:
        n = sg.norm
        for i in range(0, len(n) - NO_EVAL_WINDOW + 1, NO_EVAL_WINDOW):
            windows.add(n[i : i + NO_EVAL_WINDOW])
    if not windows:
        return []
    bad: dict[str, int] = {}
    import io

    import zstandard

    for pth in sorted(
        x for x in d.rglob("*") if x.is_file()
    ):  # logs·measures·resolved_config 포함 — 디렉터리 안 모든 파일
        rel = pth.relative_to(d).as_posix()
        data = pth.read_bytes()
        if rel.endswith(".zst"):
            data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
        norm = EM.norm_win(data.decode("utf-8", errors="replace"))
        hit = sum(
            1
            for i in range(len(norm) - NO_EVAL_WINDOW + 1)
            if norm[i : i + NO_EVAL_WINDOW] in windows
        )
        if hit:
            bad[rel] = hit
    if bad:
        return [
            (
                "prep.no_eval_text",
                f"평가 쪽 글의 20자 창이 산출물 파일에 있음(글은 싣지 않음): {bad}",
            )
        ]
    return []


def unused() -> None:  # pragma: no cover
    _ = json
