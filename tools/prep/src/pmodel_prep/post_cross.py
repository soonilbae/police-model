# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415 — 모듈 한 글자 별칭
"""`cross` 종료 검사(docs/tools/prep.md §17.14) — clean_marks 의 checks + 도구 고유 검사. 평가 겹침·위생은 표본을 다시 유도해 대조한다(전수가 아님 —
표시 줄 앞쪽 K 개 + 표시 없는 단위 K 개). 평가 쪽 글은 메모리에만 있고 실패 메시지에도 글자를 싣지 않는다(파일 이름·창 수만)."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import artifacts as A
from . import checks
from . import cross as CX
from . import cross_par as PAR
from . import dedup as DD
from . import evalmatch as EM
from . import measures as MS
from . import qahygiene as QH
from ._vendor import manifest as M
from .shards import read_jsonl_zst, shard_paths
from .typechecks import Bag, Problems
from .typechecks2 import marks_problems

SAMPLE_K = 200
NO_EVAL_WINDOW = 20

#: 입력을 다시 읽는 일꾼 수(0 = 자동). `run_cross` 가 자기 일꾼 수를 넣고, 단독 `postcheck` 는 자동(CPU 수와 32 중 작은 값).
WORKERS = 0
#: 진행 표시(`run_cross` 가 넣음 — 단독 실행은 조용히)
PROG: PAR.Progress | None = None
#: 일꾼이 fork 로 물려받는 읽기 전용 상태
_PC: dict[str, Any] = {}


def _ctl() -> PAR.Control:
    n = WORKERS if WORKERS > 0 else max(1, min(32, os.cpu_count() or 1))
    return PAR.Control(workers=n, prog=PROG or PAR.Progress.quiet())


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
    # 입력은 한 번만(일꾼이 샤드별로 나눠) 훑는다 — 표시 줄이 가리키는 단위가 입력에 있나 · 입력 수 · 근접·평가·QA 위생 표본 다시 유도에 쓸 글
    ids_doc = {r["id"] for r in rows if r["unit"] == "doc"}
    ids_rec = {r["id"] for r in rows if r["unit"] == "record"}
    near_plan = _near_plan(bag, rows, cp)
    eval_plan = _eval_plan(bag, rows, cp)
    qa_plan = _qa_plan(bag, rows, cp)
    _PC.update(cp=cp, ids_doc=ids_doc, ids_rec=ids_rec, near=near_plan, eval=eval_plan, qa=qa_plan)
    ctl = _ctl()
    try:
        with PAR.Workers(ctl) as pool:
            doc_shards = [
                (ci, sp)
                for ci, a in enumerate(cp.cleans)
                for sp in sorted((a.dir / "documents").glob("shard_*.jsonl.zst"))
            ]
            res_d = pool.map(
                _scan_docs_task,
                [(ci, sp.name) for ci, sp in doc_shards],
                label="종료 검사 — 입력 문서 훑기",
                weights=[float(sp.stat().st_size) for _ci, sp in doc_shards],
                unit="bytes",
            )
            qa_shards = [
                (qi, sp)
                for qi, a in enumerate(cp.qas)
                for sp in sorted((a.dir / "records").glob("shard_*.jsonl.zst"))
            ]
            res_q = pool.map(
                _scan_qa_task,
                [(qi, sp.name) for qi, sp in qa_shards],
                label="종료 검사 — 입력 QA 훑기",
                weights=[float(sp.stat().st_size) for _qi, sp in qa_shards],
                unit="bytes",
            )
    finally:
        _PC.clear()
    n_docs = sum(r["n"] for r in res_d)
    n_recs = sum(r["n"] for r in res_q)
    seen_d = {i for r in res_d for i in r["seen"]}
    seen_r = {i for r in res_q for i in r["seen"]}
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
    _near_check(bag, near_plan, cp, [x for r in res_d for x in r["near"]])
    # 평가 겹침·학습 QA 위생 표본 다시 유도
    _eval_check(
        bag,
        eval_plan,
        cp,
        [x for r in res_d for x in r["eval"]],
        [x for r in res_q for x in r["eval"]],
    )
    _qa_check(bag, qa_plan, [x for r in res_q for x in r["qa"]])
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


def _near_plan(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> dict[str, Any] | None:
    """근접 묶음 다시 재기 — 적힌 Jaccard 가 문턱 이상인지 보고, 다시 잴 표본(해시 순 앞 20 줄)과 그 묶음 구성원 id 를 정한다."""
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
        return None
    wanted = {r["id"] for r in pick} | {r["dup"]["rep_id"] for r in pick}
    by_cluster: dict[str, set[str]] = {}
    for r in rows:
        if r.get("dup") and r["dup"]["kind"] in ("near", "exact"):
            by_cluster.setdefault(r["dup"]["cluster"], set()).add(r["id"])
    for r in pick:
        wanted |= by_cluster.get(r["dup"]["cluster"], set())
    return {"pick": pick, "wanted": wanted, "by_cluster": by_cluster}


def _near_check(
    bag: Bag,
    plan: dict[str, Any] | None,
    cp: CX.CrossPrep,
    got: list[tuple[str, frozenset[int], tuple[Any, ...]]],
) -> None:
    """`got` = 입력을 훑은 일꾼이 모은 (id, 조각 집합, (정규화 글, 서지 정체성, 원천)) — 입력 순서."""
    if plan is None:
        return
    nd = cp.p.near_dup
    assert nd is not None
    pick, by_cluster = plan["pick"], plan["by_cluster"]
    texts: dict[str, frozenset[int]] = {i: t for i, t, _x in got}
    identities: dict[str, tuple[Any, ...]] = {i: x for i, _t, x in got}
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


def _eval_plan(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> dict[str, Any] | None:
    ix = cp.ix
    marked = [r for r in rows if r.get("eval")]
    if ix is None:
        if marked:
            bag.add("prep.eval_overlap_rule", "평가 색인이 없는데 평가 표시가 있음")
        return None
    refs = set(ix.refs)
    for r in marked:
        ev = r["eval"]
        if not set(ev["eval_refs"]) <= refs:
            bag.add("prep.eval_overlap_rule", f"{r['id']}: eval_refs 가 평가 목록 밖")
        if ev["kind"] not in ("item", "item_answer", "passage"):
            bag.add("prep.eval_overlap_rule", f"{r['id']}: eval.kind {ev['kind']!r}")
    pick = sorted(marked, key=lambda r: hashlib.sha256((r["id"] + r["unit"]).encode()).hexdigest())[
        :SAMPLE_K
    ]
    return {
        "want_doc": {r["id"] for r in pick if r["unit"] == "doc"},
        "want_rec": {r["id"] for r in pick if r["unit"] == "record"},
        "by_id": {(r["id"], r["unit"]): r for r in pick},
    }


def _eval_check(
    bag: Bag,
    plan: dict[str, Any] | None,
    cp: CX.CrossPrep,
    docs: list[tuple[str, bool, bool, list[str]]],
    recs: list[tuple[str, bool]],
) -> None:
    """`docs` = (id, 일치 있음, 하한 미만 일치 있음, 일치 종류들) · `recs` = (id, 다시 대조해 일치 있음) — 입력 순서."""
    if plan is None or cp.ix is None:
        return
    w = cp.ix.w
    for rid, found, short, kinds in docs:
        if not found:
            bag.add("prep.eval_overlap_rule", f"{rid}: 표시가 있는데 다시 대조하면 일치가 없음")
            continue
        if short:
            bag.add("prep.eval_overlap_rule", f"{rid}: 하한 {w} 미만 일치")
        k = plan["by_id"][(rid, "doc")]["eval"]["kind"]
        if k in ("item", "item_answer") and "stem" not in kinds:
            bag.add("prep.eval_overlap_rule", f"{rid}: item 표시인데 질문 줄기 일치가 없음")
    for rid, ok in recs:
        if not ok:
            bag.add("prep.eval_overlap_rule", f"{rid}: 표시가 있는데 다시 대조하면 일치가 없음")


def _qa_plan(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> dict[str, Any]:
    """학습 QA 기록 표시를 같은 게이트 함수로 다시 유도해 같은지 — 표시 줄 앞쪽 K 개 + 표시 없는 기록 K 개."""
    marked = {r["id"]: r for r in rows if r["unit"] == "record"}
    selected = None
    if cp.p.limit is not None:
        from .cross_run import _sample_ids

        selected = _sample_ids(cp, cp.p.limit, _ctl())[1]
        if selected is not None and set(marked) - selected:
            bag.add("prep.qa_hygiene_rule", "표본 선택 밖의 QA 기록에 표시가 있음")
    return {"marked": marked, "selected": selected}


def _qa_check(bag: Bag, plan: dict[str, Any], cands: list[tuple[Any, ...]]) -> None:
    """`cands` = 입력 순서의 (id, 표시 줄 있음, 다시 유도한 flags, 가림 표지, 칸별 수) — 각 샤드의 앞쪽 K 개씩; 전체 앞쪽 K 개는 여기서 고른다."""
    marked = plan["marked"]
    n_m = n_un = 0
    for rid, is_m, expected_l, mask, hy_nz in cands:
        if is_m:
            if n_m >= SAMPLE_K:
                continue
            n_m += 1
        else:
            if n_un >= SAMPLE_K:
                continue
            n_un += 1
        expected = set(expected_l)
        fail = "hygiene_fail" in expected
        got = marked.get(rid)
        gflags = set((got or {}).get("flags") or [])
        if (gflags & {"hygiene_fail", "hygiene_mark"}) != expected or (
            "mask_tag" in gflags
        ) != mask:
            bag.add(
                "prep.qa_hygiene_rule",
                f"{rid}: 표시 flags {sorted(gflags)} ≠ 다시 유도(hygiene_fail={fail}, mask_tag={mask})",
            )
        elif expected and (got or {}).get("hygiene") != hy_nz:
            bag.add("prep.qa_hygiene_rule", f"{rid}: hygiene 칸별 수가 다시 유도와 다름")


def _qa_rule(bag: Bag, rows: list[dict[str, Any]], cp: CX.CrossPrep) -> None:
    """QA 위생 표본 다시 유도 한 벌(계획 → 샤드 훑기 → 비교) — 한 프로세스에서. `postcheck` 본문은 같은 세 걸음을 일꾼에 나눠 돌린다."""
    plan = _qa_plan(bag, rows, cp)
    _PC.update(cp=cp, ids_rec=set(), eval=None, qa=plan)
    try:
        cands = [
            x
            for qi, a in enumerate(cp.qas)
            for sp in sorted((a.dir / "records").glob("shard_*.jsonl.zst"))
            for x in _scan_qa_task((qi, sp.name))["qa"]
        ]
    finally:
        _PC.clear()
    _qa_check(bag, plan, cands)


def _scan_docs_task(arg: tuple[int, str]) -> dict[str, Any]:
    """입력 문서 샤드 하나 — 줄 수 · 표시 줄이 가리키는 id · (근접·평가 표본으로 뽑힌 문서는) 다시 유도에 필요한 값."""
    ci, sn = arg
    cp: CX.CrossPrep = _PC["cp"]
    ids_doc: set[str] = _PC["ids_doc"]
    near = _PC["near"]
    ev = _PC["eval"]
    want_near: set[str] = near["wanted"] if near else set()
    want_eval: set[str] = ev["want_doc"] if ev else set()
    a = cp.cleans[ci]
    n = 0
    seen: list[str] = []
    hit = False
    for rec in PAR.iter_range(a.dir / "documents" / sn, 0, 1 << 62):
        n += 1
        i = rec["id"]
        if i in ids_doc:
            seen.append(i)
        if i in want_near or i in want_eval:
            hit = True
    near_out: list[tuple[str, frozenset[int], tuple[Any, ...]]] = []
    eval_out: list[tuple[str, bool, bool, list[str]]] = []
    if hit:
        for rec, attrs in CX._iter_out_range(a.dir, sn, 0, 1 << 62):
            i = rec["id"]
            if i not in want_near and i not in want_eval:
                continue
            spans = [
                x
                for k in ("pmodel__prep__surrogate", "pmodel__prep__court_masked")
                for x in attrs.get(k, [])
            ]
            if i in want_near:
                norm = DD.shingle_text(DD.compare_text(rec["text"], spans))
                near_out.append(
                    (
                        i,
                        DD.shingle_set64(norm),
                        (
                            norm,
                            DD.legal_identity(rec["text"], rec.get("metadata") or {}),
                            rec["source"],
                        ),
                    )
                )
            if i in want_eval:
                assert cp.ix is not None
                norm_e, nmap = EM.norm_with_map(DD.compare_text(rec["text"], spans))
                ms = EM.find_matches(cp.ix, norm_e, nmap)
                eval_out.append(
                    (i, bool(ms), any(m.length < cp.ix.w for m in ms), sorted({m.kind for m in ms}))
                )
    return {"n": n, "seen": seen, "near": near_out, "eval": eval_out}


def _scan_qa_task(arg: tuple[int, str]) -> dict[str, Any]:
    """입력 QA 샤드 하나 — 줄 수 · 표시 줄이 가리키는 id · 평가 표본 기록의 다시 대조 · 위생 표본 후보(샤드 앞쪽 K 개씩)."""
    qi, sn = arg
    cp: CX.CrossPrep = _PC["cp"]
    ids_rec: set[str] = _PC["ids_rec"]
    ev = _PC["eval"]
    plan = _PC["qa"]
    want_rec: set[str] = ev["want_rec"] if ev else set()
    marked: dict[str, Any] = plan["marked"]
    selected: set[str] | None = plan["selected"]
    a = cp.qas[qi]
    mask_tags = cp.ts.mask_marking
    policy = getattr(cp.p, "qa_policy", None)
    n = n_m = n_un = 0
    seen: list[str] = []
    ev_out: list[tuple[str, bool]] = []
    qa_out: list[tuple[Any, ...]] = []
    for rec in PAR.iter_range(a.dir / "records" / sn, 0, 1 << 62):
        n += 1
        rid = rec["id"]
        if rid in ids_rec:
            seen.append(rid)
        if rid in want_rec:
            assert cp.ix is not None
            any_match = False
            for _path, text in CX.qa_fields(rec):
                norm, nmap = EM.norm_with_map(text)
                if EM.find_matches(cp.ix, norm, nmap):
                    any_match = True
                    break
            q = (rec.get("prompt") or {}).get("question")
            jac_hit = bool(
                isinstance(q, str)
                and EM.stem_jaccard(
                    cp.ix, q, cp.p.eval_overlap.stem_jaccard_min if cp.p.eval_overlap else None
                )[0]
            )
            ev_out.append((rid, any_match or jac_hit))
        if selected is not None and rid not in selected:
            continue
        is_m = rid in marked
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
        hy = QH.counts(rec, CX.qa_fields(rec), cx, policy)
        mask = False
        for _p, text in CX.qa_fields(rec):
            mask = mask or any(
                m.group(1) in mask_tags for m in re.finditer(r"<([A-Z][A-Z0-9_]*)>", text)
            )
        qa_out.append(
            (
                rid,
                is_m,
                sorted(set(QH.flags(hy, policy))),
                mask,
                {k: v for k, v in sorted(hy.items()) if v},
            )
        )
    return {"n": n, "seen": seen, "eval": ev_out, "qa": qa_out}


MARK_IDENT_FIELDS = ("id", "input", "source", "unit")  # 표시 줄의 식별 칸 — 글이 아니라 문서 이름표


def _strip_ident(text: str) -> str:
    """표시 줄에서 식별 칸을 뺀 나머지만 — 문서 id 에 든 제목(예: 국회 회의록의 법안 이름)이 평가 지문과 20자 겹친다고 평가 글이 샌 것은 아님(D2-0410).
    그 밖의 칸(dup·eval·flags·hygiene 등)과 디렉터리의 다른 파일은 전부 그대로 대조."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            o = json.loads(line)
        except ValueError:
            out.append(line)
            continue
        if isinstance(o, dict):
            o = {k: v for k, v in o.items() if k not in MARK_IDENT_FIELDS}
        out.append(json.dumps(o, ensure_ascii=False, sort_keys=True))
    return "\n".join(out)


def _noeval_task(path_str: str) -> dict[str, Any]:
    """산출 파일 하나(압축이면 풀어서)에 평가 쪽 20자 창이 몇 번 나오는지 — 일꾼이 부르는 순수 함수."""
    import io

    import zstandard

    pth = Path(path_str)
    windows: set[str] = _PC["windows"]
    data = pth.read_bytes()
    if pth.name.endswith(".zst"):
        data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
    text = data.decode("utf-8", errors="replace")
    if pth.parent.name == "marks" and pth.name.startswith("shard_"):
        text = _strip_ident(text)
    norm = EM.norm_win(text)
    hit = sum(
        1 for i in range(len(norm) - NO_EVAL_WINDOW + 1) if norm[i : i + NO_EVAL_WINDOW] in windows
    )
    return {"hit": hit}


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
    files = sorted(
        x for x in d.rglob("*") if x.is_file()
    )  # logs·measures·resolved_config 포함 — 디렉터리 안 모든 파일
    _PC["windows"] = windows
    try:
        with PAR.Workers(_ctl()) as pool:
            res = pool.map(
                _noeval_task,
                [str(x) for x in files],
                label="종료 검사 — 평가 쪽 글 0 대조",
                weights=[float(x.stat().st_size) for x in files],
                unit="bytes",
            )
    finally:
        _PC.pop("windows", None)
    for pth, r in zip(files, res, strict=True):
        if r["hit"]:
            bad[pth.relative_to(d).as_posix()] = r["hit"]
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
