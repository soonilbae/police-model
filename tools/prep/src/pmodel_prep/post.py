# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415 — 모듈 한 글자 별칭(M·A)
"""종료 검사(postcheck) — 통과해야만 manifest 를 쓴다(D2-0048). 타입 checks ∪ requires + 도구 고유 검사(docs/tools/prep.md §17.14).

clean: 출력 문서를 **입력에서 다시 정제**해 줄마다 대조한다(결정적이라 같아야 함 — 다른 점이 있으면 어느 검사 이름의 문제인지 가려 보고)
+ 출력 글에 게이트·고정점을 다시 돌림 + measure 를 같은 함수로 다시 만들어 대조. cross 는 `post_cross.py`.
"""

from __future__ import annotations

import os
import shutil
import time
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import TOOL, checks
from . import artifacts as A
from . import clean as CL
from . import docclean as DC
from . import hygiene as H
from . import measures as MS
from ._vendor import manifest as M
from .checks import _abs_problems as abs_problems
from .outread import iter_out
from .typechecks import Bag, Problems, text_family_problems


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    timing: dict[str, float] | None = None,
    body: Mapping[str, Any] | None = None,
    read_only_inputs: bool = False,
) -> Problems:
    """산출물 하나의 종료 검사 전수. commit 전(임시 디렉터리)에는 out·measures·params_raw·body 를 넘기고, 단독 재검사에서는
    산출물의 resolved_config·measures.json·manifest 를 읽는다(out = 산출물의 세 단계 위)."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: Problems = []
    try:
        b = (
            dict(body)
            if body is not None
            else M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        )
        rc = M.check_resolved_body(b)
        if b.get("tool") != TOOL:
            rc.append(f"본문 tool = {b.get('tool')}")
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    command = str(b.get("command"))
    if command == "cross":
        from . import post_cross

        return probs + post_cross.postcheck(
            d, out, b, measures=measures, params_raw=params_raw, timing=timing
        )
    return probs + _post_clean(
        d,
        out,
        b,
        measures=measures,
        params_raw=params_raw,
        timing=timing,
        read_only_inputs=read_only_inputs,
    )


def _expected_names(command: str, *, subset: bool = False) -> set[str]:
    base = MS.CLEAN_NAMES if command == "clean" else MS.CROSS_NAMES
    opt = MS.OPTIONAL_CLEAN_NAMES if command == "clean" and subset else ()
    return {MS.NS + n for n in (*base, *opt, *MS.COMMON_NAMES)}


def _post_clean(
    d: Path,
    out: Path,
    body: Mapping[str, Any],
    *,
    measures: Mapping[str, Any] | None,
    params_raw: Mapping[str, Any] | None,
    timing: dict[str, float] | None,
    read_only_inputs: bool = False,
) -> Problems:
    probs: Problems = []
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    want = _expected_names("clean", subset=raw.get("subset_keep_rate") is not None)
    if set(meas) != want:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ clean 이름: 빠짐 {sorted(want - set(meas))}, 남음 {sorted(set(meas) - want)}",
            )
        )
    if (d / M.MANIFEST_NAME).is_file():
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
    findings, ctx = checks.precheck(
        raw, out, command="clean", key_of=None, read_only_inputs=read_only_inputs
    )
    if findings or ctx.params is None:
        return [
            *probs,
            (
                "prep.docs_accounted",
                "입력을 다시 읽지 못해 대조할 수 없다: "
                + "; ".join(f"[{x.item}] {x.message}" for x in findings[:4]),
            ),
        ]
    p = ctx.params
    probs += text_family_problems(d, clean=True, id_fields=None, clean_params=raw, measures=meas)
    t_r3 = time.monotonic()
    prep = CL.prepare(ctx)
    if timing is not None:
        timing["r3_seconds"] = time.monotonic() - t_r3 + 0.0
    run = prep.run
    st_plan: Counter[str] = Counter()
    # 재묶음 원천만 씀 — 매번 처음부터 만들고(남은 것을 믿지 않음) 끝나면 지움
    spool_dir = out / "_partial" / f"_postcheck-regroup-{os.getpid()}"
    shutil.rmtree(spool_dir, ignore_errors=True)
    entries = CL.plan_entries(
        run,
        prep.body_dir,
        prep.qa_dirs,
        prep.sample,
        st_plan,
        subset=prep.subset,
        spool_dir=spool_dir,
    )
    bag = Bag()
    tot: Counter[str] = Counter()
    outs = iter_out(d)
    cur = next(outs, None)
    n_out = 0
    dropped: list[list[Any]] = []
    gate_total: Counter[str] = Counter()
    n_attr_bad = 0
    try:
        for e in entries:
            if cur is not None and cur[0]["id"] < e.out_id:
                bag.add(
                    "prep.docs_accounted",
                    f"출력에만 있는 문서(입력·만든 문서가 아님): {cur[0]['id']}",
                )
                cur = next(outs, None)
                while cur is not None and cur[0]["id"] < e.out_id:
                    cur = next(outs, None)
            res = e.produce(run)
            if res.dropped:
                dropped.append([e.out_id, res.dropped, res.input_reason])
                tot[f"dropped.{res.dropped}"] += 1
                if cur is not None and cur[0]["id"] == e.out_id:
                    bag.add(
                        "prep.docs_accounted",
                        f"내보내지 않을 빈 본문 문서({res.dropped})가 출력에 있음: {e.out_id}",
                    )
                    cur = next(outs, None)
                continue
            for k, v in res.st.items():
                tot[k] += v
            if cur is None or cur[0]["id"] != e.out_id:
                bag.add("prep.docs_accounted", f"입력·만든 문서가 출력에 없음: {e.out_id}")
                continue
            rec, attrs = cur
            cur = next(outs, None)
            n_out += 1
            _compare(bag, res, rec, attrs, run, e)
            # 출력 글 자체에 게이트·고정점(독립 검사)
            g = H.gate(
                rec["text"], run.cx, jamo_unrestored=rec["labels"].get("exclude_reason") is not None
            )
            for cls in H.GATE_CLASSES:
                gate_total[cls] += g.chars.get(cls, 0)
            if res.gate.chars.get("page"):
                bag.add(
                    "prep.hygiene_gate",
                    f"{rec['id']}: 쪽 정보 칸이 0 이 아님 {dict(res.gate.chars)}",
                )
            if sum(g.chars.values()):
                bag.add("prep.hygiene_gate", f"{rec['id']}: {dict(g.chars)} 예 {g.left[:1]}")
            if H.rerun_idempotent(rec["text"], run.cx) != rec["text"]:
                bag.add("prep.hygiene_idempotent", f"{rec['id']}: 위생을 다시 돌리면 바뀜")
            n_attr_bad += _attr_rule(bag, rec, attrs)
        while cur is not None:
            bag.add(
                "prep.docs_accounted", f"출력에만 있는 문서(입력·만든 문서가 아님): {cur[0]['id']}"
            )
            cur = next(outs, None)
    except CL.InputFailError as ex:
        bag.add("prep.docs_accounted", f"입력을 다시 읽다 멈춤: {ex}")
    finally:
        shutil.rmtree(spool_dir, ignore_errors=True)
    f_dropped = d / CL.DROPPED_DOCS_NAME
    want_rows = CL.dropped_rows([{"dropped": dropped}])
    if not f_dropped.is_file():
        bag.add(
            "prep.docs_accounted",
            f"{CL.DROPPED_DOCS_NAME} 가 없음(내보내지 않은 문서 {len(want_rows)} 개)",
        )
    elif f_dropped.read_text(encoding="utf-8") != CL.dropped_text(want_rows):
        bag.add(
            "prep.docs_accounted",
            f"{CL.DROPPED_DOCS_NAME} 가 입력에서 다시 유도한 목록과 다름(다시 유도 {len(want_rows)} 줄)",
        )
    probs += bag.problems()
    # measure 대조
    info = clean_info(ctx, run, st_plan)
    want_m = MS.clean_measures(tot, info)
    import json

    have = json.loads(json.dumps({k: v for k, v in meas.items() if k not in MS.NONDETERMINISTIC}))
    wantj = json.loads(json.dumps(want_m))
    wantj.pop(MS.NS + "memory_mb", None)
    for k in sorted(set(have) | set(wantj)):
        if k in (MS.NS + "largest_buffer_docs",) and have.get(k) == wantj.get(k):
            continue
        if have.get(k) != wantj.get(k):
            name = (
                "prep.ledger_closure"
                if k
                in (
                    MS.NS + "flow_docs",
                    MS.NS + "excluded_docs",
                    MS.NS + "ledger",
                    MS.NS + "subset",
                )
                else "prep.source_rules_recheck"
            )
            probs.append(
                (name, f"measure {k} {str(have.get(k))[:120]} ≠ 다시 셈 {str(wantj.get(k))[:120]}")
            )
    # 게이트 measure = 0
    for cls in H.GATE_CLASSES:
        if (meas.get(MS.NS + "gate_left_chars") or {}).get(cls) or (
            meas.get(MS.NS + "gate_left_items") or {}
        ).get(cls):
            probs.append(("prep.hygiene_gate", f"measure 의 게이트 남은 수가 0 이 아님: {cls}"))
    # 장부 닫힘
    led = meas.get(MS.NS + "ledger") or {}
    if isinstance(led, Mapping):
        if led.get("in", 0) + led.get("created", 0) != led.get("out", -1) + sum(
            (led.get("dropped") or {}).values()
        ):
            probs.append(("prep.ledger_closure", f"in + created ≠ out + Σ dropped: {led}"))
        if led.get("out") != n_out:
            probs.append(("prep.ledger_closure", f"장부 out {led.get('out')} ≠ 출력 문서 {n_out}"))
    # D2-0372: 게이트로 뺀 문서 비율 상한(입력 문서 대비) — 전체 실행만(표본은 위험 문서를 일부러 넣음)
    if (
        p.limit is None
        and isinstance(led, Mapping)
        and p.hygiene.gate_fail_drop_max_rate is not None
    ):
        n_gate = (led.get("dropped") or {}).get("hygiene_gate_failed", 0)
        # D2-0376: 작은 원천은 최소 문서 수까지 허용(상한 = max(비율 × 입력, 최소 수))
        cap = max(
            p.hygiene.gate_fail_drop_max_rate * max(led.get("in", 0), 1),
            p.gate_fail_drop_min_docs or 0,
        )
        if n_gate > cap:
            probs.append(
                (
                    "prep.hygiene_gate",
                    f"게이트로 뺀 문서 {n_gate} 가 상한 {p.hygiene.gate_fail_drop_max_rate} × 입력 {led.get('in')}"
                    f"(최소 {p.gate_fail_drop_min_docs or 0} 문서) 초과",
                )
            )
    if p.subset_keep_rate is not None:
        probs += _subset_problems(meas.get(MS.NS + "subset"), p, led)
    if (meas.get(MS.NS + "sample") is None) != (p.limit is None):
        probs.append(("prep.ledger_closure", "prep.sample 이 표본 실행 여부와 맞지 않음"))
    # 문서 단위 허용 목록 값이 한 번도 안 나오면(오타 한 글자로 원천 전체가 빠지는 일 막기) — 전체 실행만
    if p.limit is None and run.cx.rule.doc_license is not None and run.ccl:
        seen = set(meas.get(MS.NS + "license_docs") or {})
        for v in sorted(run.ccl):
            if v not in seen:
                probs.append(
                    (
                        "prep.license_values_seen",
                        f"허용 목록의 값 {v!r} 가 이 원천에서 한 번도 나오지 않음(오타로 원천 전체가 빠졌을 수 있음)",
                    )
                )
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("prep.no_absolute_paths", x) for x in abs_problems(d, roots)]
    return probs


def _subset_problems(sub: Any, p: Any, led: Any) -> Problems:
    """부분집합 장부 — 켠 실행에는 prep.subset 이 있고, 입력 문서 수(장부 in)와 맞아야 한다."""
    name = "prep.ledger_closure"
    if not isinstance(sub, Mapping):
        return [(name, "subset_keep_rate 를 켰는데 prep.subset 이 없거나 꼴이 틀림")]
    out: Problems = []
    keys = (
        "keep_rate",
        "docs_seen",
        "docs_kept",
        "units_seen",
        "units_kept",
        "registry_units_forced",
    )
    if set(sub) != set(keys):
        return [(name, f"prep.subset 키 {sorted(sub)} ≠ {sorted(keys)}")]
    if sub["keep_rate"] != p.subset_keep_rate:
        out.append(
            (name, f"prep.subset.keep_rate {sub['keep_rate']} ≠ 파라미터 {p.subset_keep_rate}")
        )
    if not (
        0 <= sub["docs_kept"] <= sub["docs_seen"] and 0 <= sub["units_kept"] <= sub["units_seen"]
    ):
        out.append((name, f"prep.subset 의 남긴 수가 본 수보다 큼: {dict(sub)}"))
    if sub["units_kept"] > sub["docs_kept"] or sub["units_seen"] > sub["docs_seen"]:
        out.append((name, f"prep.subset 의 단위 수가 문서 수보다 큼: {dict(sub)}"))
    if sub["registry_units_forced"] > sub["units_kept"]:
        out.append((name, f"prep.subset.registry_units_forced 가 남긴 단위 수보다 큼: {dict(sub)}"))
    if isinstance(led, Mapping):
        n_in = led.get("in")
        if p.limit is None and sub["docs_kept"] != n_in:
            out.append((name, f"prep.subset.docs_kept {sub['docs_kept']} ≠ 장부 in {n_in}"))
        elif p.limit is not None and not (isinstance(n_in, int) and n_in <= sub["docs_kept"]):
            out.append(
                (
                    name,
                    f"표본의 장부 in {n_in} 이 prep.subset.docs_kept {sub['docs_kept']} 보다 큼(표본은 부분집합 안에서만 고름)",
                )
            )
    return out


def clean_info(ctx: Any, run: DC.Run, st_plan: Counter[str]) -> dict[str, Any]:
    rule = ctx.params.source_rule
    names = [n for n in MS.RULE_NAMES if getattr(rule, n, None) not in (None, False, [])]
    am = ctx.params.ad_marking
    return {
        "in_docs": st_plan["in_docs"],
        "created_regroup": st_plan["created_regroup"],
        "created_commentary": st_plan["created_commentary"],
        "kind": ctx.kind,
        "rule_names": names,
        "pua_family": list(rule.pua_family or []),
        "registry_units": dict(
            ctx.marks.units if ctx.marks else {"doc": 0, "item": 0, "record": 0}
        ),
        "has_source": bool(ctx.marks.has_source) if ctx.marks else False,
        "pii_mask": list(ctx.params.pii_mask or []),
        "ad_status": am.status if am is not None else "provisional",
        "same_value": ctx.params.hygiene.mask_surrogate.same_value,
        "regroup": st_plan,
        "buffer_max": st_plan["buffer_max"],
        "subset": _subset_info(ctx.params.subset_keep_rate, st_plan),
    }


def _subset_info(rate: float | None, st: Counter[str]) -> dict[str, Any] | None:
    """prep.subset 의 값 — 부분집합을 안 켰으면 None(키를 만들지 않음). 셈은 plan_entries 가 입력을 흘리며 쌓음."""
    if rate is None:
        return None
    return {
        "keep_rate": rate,
        "docs_seen": st["subset.docs_seen"],
        "docs_kept": st["subset.docs_kept"],
        "units_seen": st["subset.units_seen"],
        "units_kept": st["subset.units_kept"],
        "registry_units_forced": st["subset.registry_units_forced"],
    }


_ATTR_WHOLE = (
    "reserved_doc",
    "reserved_item",
    "short_paragraph",
    "context_dependent",
    "ad",
    "ad_strong",
)


def _attr_rule(bag: Bag, rec: dict[str, Any], attrs: dict[str, Any]) -> int:
    n = 0
    n_text = len(rec["text"])
    for name, spans in attrs.items():
        short = name.replace("pmodel__prep__", "")
        if short not in DC.ATTR_NAMES or not name.startswith("pmodel__prep__"):
            bag.add("prep.attributes_rule", f"{rec['id']}: 속성 이름 {name} 가 닫힌 목록 밖")
            n += 1
        elif short in _ATTR_WHOLE and spans != [[0, n_text, 1.0]]:
            bag.add(
                "prep.attributes_rule",
                f"{rec['id']}: 문서 단위 표시 {name} 의 구간이 문서 전체가 아님",
            )
            n += 1
    return n


def _compare(
    bag: Bag, res: DC.DocOut, rec: dict[str, Any], attrs: dict[str, Any], run: DC.Run, e: CL.Entry
) -> None:
    """다시 정제한 줄과 출력 줄을 칸별로 대조해 어느 검사 이름의 문제인지 가려 적는다."""
    exp = res.rec
    rid = rec["id"]
    if rec.get("source") != exp.get("source"):
        bag.add("prep.metadata_rule", f"{rid}: source 가 다름")
    if M.canonical_json(rec.get("metadata")) != M.canonical_json(exp.get("metadata")):
        bag.add(
            "prep.metadata_unchanged"
            if run.kind == "text" and e.kind == "doc"
            else "prep.metadata_rule",
            f"{rid}: metadata 가 규칙과 다름",
        )
    if M.canonical_json(rec.get("labels")) != M.canonical_json(exp.get("labels")):
        lab, lx = rec.get("labels") or {}, exp.get("labels") or {}
        if lab.get("pii") != lx.get("pii"):
            bag.add(
                "prep.pii_recheck", f"{rid}: labels.pii {lab.get('pii')} ≠ 다시 셈 {lx.get('pii')}"
            )
        else:
            bag.add("prep.labels_rule", f"{rid}: labels {lab} ≠ 다시 유도 {lx}")
    if rec.get("page_spans") != exp.get("page_spans"):
        bag.add("prep.page_roles_rule", f"{rid}: page_spans 가 다시 셈과 다름")
    if rec.get("text") != exp.get("text"):
        kind = (
            "prep.pii_recheck"
            if (rec.get("labels") or {}).get("pii", {}).get("masked")
            else "prep.source_rules_recheck"
        )
        bag.add(kind, f"{rid}: 본문이 다시 정제한 결과와 다름")
    got = {k.replace("pmodel__prep__", ""): v for k, v in attrs.items()}
    want = {k: sorted(v) for k, v in res.attrs.items()}
    gotn = {k: sorted(v) for k, v in got.items()}
    if gotn != want:
        for k in sorted(set(gotn) | set(want)):
            if gotn.get(k) == want.get(k):
                continue
            if k in ("surrogate", "court_masked"):
                nm = "prep.surrogate_recheck"
            elif k in ("reserved_doc", "reserved_item"):
                nm = "prep.reserved_rule"
            elif k in ("table_digit_low", "page_digit_low"):
                nm = "prep.table_digit_rule"
            elif k in ("form_table", "table_excluded"):
                nm = "prep.tables_rule"
            else:
                nm = "prep.source_rules_recheck"
            bag.add(
                nm,
                f"{rid}: 속성 {k} 가 다시 셈과 다름(출력 {str(gotn.get(k))[:60]} · 다시 {str(want.get(k))[:60]})",
            )
