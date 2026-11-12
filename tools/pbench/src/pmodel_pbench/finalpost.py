# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·H·D·N·Q·S·T·M)
"""`final`·`final_gen` 의 사후 검사(postcheck) — 산출물 하나씩(pbench.md §20.7, 봉인 승인의 기계 검사).

재셈(묶음·gate 배정·지문 접기·차단목록 열쇠·겹침 적중)은 산출 쪽 함수(final.build·gen.build)를 부르지 않고 입력에서 따로 구현한다(PB-69 — 자기 인증 금지).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import _frame as F
from . import devsuite as D
from . import final as FN
from . import finalchecks as FC
from . import gen as G
from . import holdout as H
from . import qaunits as Q
from . import study as S
from . import typechecks as T
from ._vendor import manifest as M
from .params import FinalGenParams, FinalParams

SUITE_ROLES = FC.SUITE_ROLES


def _named(probs: dict[str, list[str]]) -> list[F.Finding]:
    return [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in probs.items()]


def measure_names() -> list[str]:
    """final·final_gen 산출이 반드시 가져야 하는 measure 이름 — 해당 없는 칸은 null 로라도 있음(재지 않는 칸은 null, 0 아님)."""
    from .checks import MEASURE_DEV_ONLY, MEASURE_NAMES  # noqa: PLC0415 — 순환 import 를 피함

    return [n for n in MEASURE_NAMES if n not in MEASURE_DEV_ONLY]


def _unit_of(it: dict[str, Any], ctx: dict[str, Any]) -> str:
    """문항 → eval_ref 재료(재셈용 — 외부 문항이면 record:<id>, 후보면 문항 id)."""
    return f"record:{it['id']}" if it["id"] in ctx["ext_ids"] else it["id"]


def post_final(
    d: Path, out: Path, role: str, built: FN.FinalBuilt, p: FinalParams, ctx: dict[str, Any]
) -> list[F.Finding]:
    """final 의 산출물 하나(role)의 사후 검사."""
    d = Path(d)
    f: list[F.Finding] = []
    meas = F.read_json(d / M.MEASURES_NAME)
    all_items = [it for rows in built.suites.values() for it in rows]
    orig_q: dict[str, str] = ctx["orig_q"]
    if role == "id_registry":
        f += _named(T.check("id_registry", d, out=out))
        got = list(F.iter_shards(d / "units"))
        bad, _merged = S.prior_check(ctx["v0_units"], got)
        if bad:
            f.append(
                F.Finding(
                    "pbench.contains_prior",
                    "postcheck_failed",
                    f"v0 의 단위 {len(bad)} 개가 v0.1 에서 빠졌거나 사유·정책이 달라졌습니다 — {bad[:3]}",
                )
            )
        comp, dom = FC.indep_groups(ctx["v0_units"], ctx["eval_units"], ctx["ext_rows"], ctx["dom"])
        want = {u["unit_id"]: comp[f"v0|{u['group_id']}"] for u in ctx["v0_units"]}
        want |= {f"record:{rid}": c for rid, c in dom.items()}
        have = {u["unit_id"]: u["group_id"] for u in got}
        if have != want:
            f.append(
                F.Finding(
                    "pbench.groups_recheck",
                    "postcheck_failed",
                    f"입력에서 다시 이은 묶음·추가분이 산출과 다릅니다(단위 수 산출 {len(have)} · 재셈 {len(want)}, 묶음 id 다름 {sum(1 for k in set(have) & set(want) if have[k] != want[k])} 개)",
                )
            )
        v0_ids = {u["unit_id"] for u in ctx["v0_units"]}
        wrong = [
            u["unit_id"]
            for u in got
            if u["unit_id"] not in v0_ids
            and (u["reason"] != "group_closure" or u["kind"] != "record")
        ]
        if wrong:
            f.append(
                F.Finding(
                    "pbench.groups_recheck",
                    "postcheck_failed",
                    f"v0 에 없던 추가 단위의 사유가 group_closure·kind = record 가 아닙니다(예 {wrong[:3]})",
                )
            )
        v01 = meas.get("pbench.v01_added") or {}
        if v01.get("units") != len(got) - len(v0_ids):
            f.append(
                F.Finding(
                    "pbench.groups_recheck",
                    "postcheck_failed",
                    f"measure v01_added.units({v01.get('units')!r}) ≠ 다시 센 추가분 {len(got) - len(v0_ids)}",
                )
            )
    elif role in SUITE_ROLES:
        name = SUITE_ROLES[role]
        f += _named(T.check("eval_suite", d, out=out))
        rows = list(F.iter_shards(d / "items"))
        f += _post_suite(d, out, name, rows, built, p, ctx)
    elif role == "blocklist":
        f += _named(T.check("blocklist", d, out=out))
        f += FC.blocklist_covers(
            d, all_items, orig_q, ctx["other_derived"], [u["unit_id"] for u in built.units]
        )
        f += [
            F.Finding("pbench.no_eval_text", "postcheck_failed", m)
            for m in FC.no_eval_text_problems(d, FC.sealed_windows(all_items, orig_q))
        ]
    elif role in ("contam", "near_index"):
        f += FC.check_new_type("contam_report" if role == "contam" else "overlap_index", d)
        f += [
            F.Finding("pbench.no_eval_text", "postcheck_failed", m)
            for m in FC.no_eval_text_problems(d, FC.sealed_windows(all_items, orig_q))
        ]
        rows = list(F.iter_shards(d / "items"))
        want_refs = sorted(
            (FN.eval_ref(_unit_of(it, ctx)), n) for n, its in built.suites.items() for it in its
        )
        if sorted((r["eval_ref"], r["suite"]) for r in rows) != want_refs:
            f.append(
                F.Finding(
                    "pbench.contam_recheck",
                    "postcheck_failed",
                    f"{role} 줄의 (eval_ref, suite) 집합이 봉인·채점형 묶음 문항에서 다시 구한 것과 다릅니다({len(rows)} ≠ {len(want_refs)})",
                )
            )
        if role == "contam":
            f += _contam_recheck(d, rows, built, ctx)
        else:
            f += _near_recheck(rows, built, ctx)
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, measure_names())


def _near_recheck(
    rows: list[dict[str, Any]], built: FN.FinalBuilt, ctx: dict[str, Any]
) -> list[F.Finding]:
    """near_index 의 열쇠를 입력 글에서 다시 구해 대조(S1 = norm-1 정규화 해시)."""
    from . import norm as N  # noqa: PLC0415

    want: dict[tuple[str, str], str] = {}
    for n, its in built.suites.items():
        for it in its:
            q = ctx["orig_q"].get(it["id"], it["prompt"]["question"])
            opts = sorted(N.norm(o["text"]) for o in it["prompt"]["options"])
            if it["id"] in ctx["ext_ids"]:
                text = N.norm(q) + "\x1e" + "\x1f".join(opts)
            else:
                text = N.norm(q)
            import hashlib  # noqa: PLC0415

            want[(FN.eval_ref(_unit_of(it, ctx)), n)] = (
                "sha256:" + hashlib.sha256(text.encode()).hexdigest()
            )
    got = {(r["eval_ref"], r["suite"]): r["exact_key"] for r in rows}
    if got != want:
        return [
            F.Finding(
                "pbench.contam_recheck",
                "postcheck_failed",
                "near_index 의 exact_key 가 입력 글에서 다시 구한 열쇠와 다릅니다",
            )
        ]
    return []


def _contam_recheck(
    d: Path, rows: list[dict[str, Any]], built: FN.FinalBuilt, ctx: dict[str, Any]
) -> list[F.Finding]:
    f: list[F.Finding] = []
    by_ref = {(r["eval_ref"], r["suite"]): r for r in rows}
    marks: dict[str, Counter[str]] = ctx["marks"]
    n_hit: Counter[str] = Counter()
    for name, its in built.suites.items():
        for it in its:
            ref = FN.eval_ref(_unit_of(it, ctx))
            r = by_ref.get((ref, name))
            if r is None:
                continue
            if it["id"] in ctx["ext_ids"]:
                c = marks.get(ref, Counter())
                want = {k: int(c.get(k, 0)) for k in ("item", "item_answer", "passage")}
                got = {k: (r["train_hits"] or {}).get(k) for k in want}
                if got != want:
                    f.append(
                        F.Finding(
                            "pbench.contam_recheck",
                            "postcheck_failed",
                            f"{ref}: train_hits {got} ≠ marks 를 다시 모은 {want}",
                        )
                    )
                    break
                n_hit[name] += int(any(want.values()))
            elif r["train_hits"] is not None:
                f.append(
                    F.Finding(
                        "pbench.contam_recheck",
                        "postcheck_failed",
                        f"{ref}: 평가 목록 밖 문항의 train_hits 는 null(재지 않음)이어야 함",
                    )
                )
                break
    meas = F.read_json(d / M.MEASURES_NAME).get("pbench.contam") or {}
    if (meas.get("train_hit_items") or {}) != {n: int(n_hit.get(n, 0)) for n in FN.SUITE_NAMES}:
        f.append(
            F.Finding(
                "pbench.contam_recheck",
                "postcheck_failed",
                f"measure contam.train_hit_items({meas.get('train_hit_items')!r}) ≠ 다시 센 값 {dict(n_hit)}",
            )
        )
    return f


def giant(rows_by_suite: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    best: dict[str, Any] = {"max_share": None, "task": None, "n": None}
    for its in rows_by_suite.values():
        by_t: dict[str, Counter[str]] = defaultdict(Counter)
        for it in its:
            by_t[it["task"]][it["group_id"]] += 1
        for t, c in by_t.items():
            tot = sum(c.values())
            n = max(c.values())
            sh = round(n / tot, 6)
            if best["max_share"] is None or sh > best["max_share"]:
                best = {"max_share": sh, "task": t, "n": n}
    return best


def _balance(rows: list[dict[str, Any]], label: str) -> list[F.Finding]:
    f: list[F.Finding] = []
    by: dict[str, Counter[int]] = defaultdict(Counter)
    ks: dict[str, int] = {}
    for r in rows:
        by[r["task"]][r["answer"]["choice_index"]] += 1
        ks[r["task"]] = max(ks.get(r["task"], 0), len(r["prompt"]["options"]))
    for t, c in by.items():
        vals = [c.get(i, 0) for i in range(ks[t])]
        if max(vals) - min(vals) > 1:
            f.append(
                F.Finding(
                    "pbench.position_balance",
                    "postcheck_failed",
                    f"{label}/{t}: 정답 자리별 수 {vals} — 차 > 1",
                )
            )
    return f


def _post_suite(
    d: Path,
    out: Path,
    name: str,
    rows: list[dict[str, Any]],
    built: FN.FinalBuilt,
    p: FinalParams,
    ctx: dict[str, Any],
) -> list[F.Finding]:
    f: list[F.Finding] = []
    mine = {r["id"] for r in rows}
    sample = p.limit is not None
    notp = [r["id"] for r in rows if r.get("item_origin") not in ("human", "derived")]
    if notp:
        f.append(
            F.Finding(
                "suite.gate_human_authored_only",
                "postcheck_failed",
                f"봉인·채점형 묶음에 사람 저작이 아닌 문항 {len(notp)} 개(item_origin ≠ human·derived, 예 {notp[:3]}) — 생성 문항은 생성 갈래(final_gen)로만",
            )
        )
    others = {r["id"] for n, its in built.suites.items() if n != name for r in its}
    clash = mine & others
    if clash:
        f.append(
            F.Finding(
                "pbench.no_cross_tier_items",
                "postcheck_failed",
                f"문항 {len(clash)} 개가 둘 이상의 봉인·채점형 묶음에 있습니다(예 {sorted(clash)[:3]})",
            )
        )
    comp, _dom = FC.indep_groups(ctx["v0_units"], ctx["eval_units"], ctx["ext_rows"], ctx["dom"])
    evg = {u["doc_id"]: u["group_id"] for u in ctx["eval_units"] if u["kind"] == "record"}
    bad_g = []
    for r in rows:
        if r["id"] in ctx["ext_ids"]:
            want = comp.get(f"ev|{evg.get(r['id'])}")
        else:
            c = ctx["cands"].get(r["id"])
            want = comp.get(f"v0|{c['group_id']}") if c else None
        if r["group_id"] != want:
            bad_g.append(r["id"])
    if bad_g:
        f.append(
            F.Finding(
                "suite.group_matches_registry",
                "postcheck_failed",
                f"문항 {len(bad_g)} 개의 group_id 가 입력에서 다시 이은 묶음과 다릅니다(예 {bad_g[:3]})",
            )
        )
    if name == "scored":
        f += _balance(rows, name)
        bad_c = [
            r["id"]
            for r in rows
            if (ctx["cands"].get(r["id"]) or {}).get("answer", {}).get("text")
            != r["answer"]["text"]
        ]
        if bad_c:
            f.append(
                F.Finding(
                    "pbench.items_from_candidates",
                    "postcheck_failed",
                    f"{bad_c[:3]}: 후보에 없거나 정답이 다름",
                )
            )
        per_task = Counter(r["task"] for r in rows)
        avail = Counter(c["task"] for c in ctx["cands"].values())
        if not sample and any(n < p.scored_min_items and n < avail[t] for t, n in per_task.items()):
            f.append(
                F.Finding(
                    "pbench.final_split_recheck",
                    "postcheck_failed",
                    "과제당 문항 수가 scored_min_items 에 못 미치는데 후보가 남았습니다",
                )
            )
    else:
        f += _split_recheck(d, out, name, rows, p, ctx, sample)
    gi = giant(dict(built.suites))
    gm = F.read_json(d / M.MEASURES_NAME).get("pbench.giant_component") or {}
    if gm != {k: gi[k] for k in ("max_share", "task", "n")}:
        f.append(
            F.Finding(
                "pbench.giant_component",
                "postcheck_failed",
                f"measure giant_component {gm} ≠ 다시 센 {gi}",
            )
        )
    # 표본 실행은 성분 몫이 전체 분포가 아니므로 셈만 한다(경보는 전체 실행에서만 실패)
    if (
        p.giant_component_max_share is not None
        and not sample
        and (gi["max_share"] or 0) > p.giant_component_max_share
    ):
        f.append(
            F.Finding(
                "pbench.giant_component",
                "postcheck_failed",
                f"한 묶음이 과제 문항의 {gi['max_share']} 를 차지합니다(과제 {gi['task']}, {gi['n']} 문항) — 기준 몫 {p.giant_component_max_share} 초과. 한 묶음이 과제 문항의 기준 몫을 넘습니다 — 실측 표를 보고 경계값(holdout.near_dup) 또는 경보 값(holdout.giant_component_max_share)을 사람이 다시 정합니다",
            )
        )
    return f


def _split_recheck(
    d: Path,
    out: Path,
    name: str,
    rows: list[dict[str, Any]],
    p: FinalParams,
    ctx: dict[str, Any],
    sample: bool,
) -> list[F.Finding]:
    """pbench.final_split_recheck — 갈래 배정·gate 목록·지문 접기를 산출 함수(devsuite·final)를 부르지 않고 다시 셈(checks.indep_split·indep_context 사본 규칙)."""
    from .checks import indep_context, indep_split  # noqa: PLC0415 — 순환 import 를 피함

    f: list[F.Finding] = []
    finals = set(p.final_heldout_sources)
    items: list[dict[str, Any]] = []
    elig: dict[str, dict[str, Any]] = {}
    for r in ctx["ext_rows"]:
        it, _why = H.external_item(r)
        if it is None:
            continue
        elig[it["id"]] = {"source": it["source"], "answer": it["answer"], "prompt": it["prompt"]}
        if r.get("source") in finals:
            continue
        m = D._YEAR.search(str((r.get("metadata") or {}).get("subset") or ""))  # noqa: SLF001
        if m is None:
            continue
        items.append(
            {
                "id": it["id"],
                "source": it["source"],
                "group_id": it["group_id"],
                "_qkey": Q.question_key(r),
                "_year": 2000 + int(m.group(1)),
                "task": it["task"],
            }
        )
    gate = indep_split(items, p)["gate"] if items else set()
    ictx = indep_context(p, out, set(elig))
    leaked = {
        i
        for i, e in elig.items()
        if ictx["question"].get(i) != e["prompt"]["question"]
        and "".join(str(e["answer"]["text"]).split())
        and "".join(str(e["answer"]["text"]).split()) in "".join(str(ictx["question"][i]).split())
    }
    in_branch = (
        {i for i, e in elig.items() if e["source"] in finals} if name == "final_heldout" else gate
    )
    want = in_branch - leaked
    mine = {r["id"] for r in rows}
    extra, short = mine - want, want - mine
    if extra or (short and not sample):
        f.append(
            F.Finding(
                "pbench.final_split_recheck",
                "postcheck_failed",
                f"{name}: 입력에서 다시 셈한 문항 {len(want)} 개와 산출 {len(mine)} 개가 다릅니다(산출만 {sorted(extra)[:3]}, 셈만 {sorted(short)[:3]})",
            )
        )
    bad_q = [r["id"] for r in rows if r["prompt"]["question"] != ictx["question"].get(r["id"])]
    if bad_q:
        f.append(
            F.Finding(
                "pbench.final_split_recheck",
                "postcheck_failed",
                f"문항 {len(bad_q)} 개의 question 이 입력에서 다시 만든 것(지문 + 빈 줄 + 질문)과 다릅니다(예 {bad_q[:3]})",
            )
        )
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    if name == "final_aux":
        sha = D.ids_sha256(sorted(gate)) if gate else None
        if meas.get("pbench.final.gate_ids_sha256") != sha:
            f.append(
                F.Finding(
                    "pbench.final_split_recheck",
                    "postcheck_failed",
                    "measure gate_ids_sha256 이 다시 셈한 gate 목록의 sha256 과 다릅니다",
                )
            )
        if gate and not ctx["inputs_are_sample"] and sha != p.gate_ids_sha256:
            f.append(
                F.Finding(
                    "pbench.final_split_recheck",
                    "postcheck_failed",
                    "gate 목록 sha256 이 고정 기록과 다릅니다",
                )
            )
        sj = F.read_json(Path(d) / "suite.json")
        if (sj.get("final") or {}).get("gate_ids_sha256") != sha:
            f.append(
                F.Finding(
                    "pbench.final_split_recheck",
                    "postcheck_failed",
                    "suite.json 의 gate_ids_sha256 이 다시 셈한 값과 다릅니다",
                )
            )
    cl = (meas.get("pbench.final.context_answer_in_prompt") or {}).get(name)
    if not sample and cl != len(leaked & in_branch):
        f.append(
            F.Finding(
                "pbench.final_split_recheck",
                "postcheck_failed",
                f"measure context_answer_in_prompt.{name}({cl!r}) 이 다시 센 값 {len(leaked & in_branch)} 과 다릅니다",
            )
        )
    return f


def post_gen(
    d: Path, out: Path, role: str, built: G.GenBuilt, p: FinalGenParams, ctx: dict[str, Any]
) -> list[F.Finding]:
    d = Path(d)
    f: list[F.Finding] = []
    meas = F.read_json(d / M.MEASURES_NAME)
    if role == "suite_final_gen":
        f += _named(T.check("eval_suite", d, out=out))
        rows = list(F.iter_shards(d / "items"))
        bad = G.review_problems(rows)
        if bad:
            f.append(
                F.Finding(
                    "suite.gen_only_reviewed",
                    "postcheck_failed",
                    f"검수 통과한 생성 문항이 아닌 문항 {len(bad)} 개(예 {bad[:2]})",
                )
            )
        near_hit = [r["id"] for r in rows if G.near_human(r, ctx["near_keys"], ctx["human_keys"])]
        if near_hit:
            f.append(
                F.Finding(
                    "pbench.gen_not_near_human",
                    "postcheck_failed",
                    f"사람 저작 봉인 문항과 가까운(near_index·blocklist_human 열쇠와 일치) 생성 문항 {len(near_hit)} 개가 실렸습니다(예 {near_hit[:3]})",
                )
            )
        f += _balance(rows, "final_gen")
        tier = F.read_json(d / "access.json").get("tier")
        if tier != "final_heldout":
            f.append(
                F.Finding(
                    "pbench.final_split_recheck",
                    "postcheck_failed",
                    f"생성 묶음 tier 는 final_heldout 이어야 합니다(access tier {tier!r})",
                )
            )
        if any(r["id"] not in ctx["gen_ids"] for r in rows):
            f.append(
                F.Finding(
                    "pbench.items_from_candidates",
                    "postcheck_failed",
                    "입력 gen_items 에 없는 문항이 실렸습니다",
                )
            )
    else:
        f += _named(T.check("blocklist", d, out=out))
        f += FC.blocklist_covers(d, built.rows, {}, [], None)
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, measure_names())
