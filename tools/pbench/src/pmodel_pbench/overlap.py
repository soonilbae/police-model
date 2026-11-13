# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·H·N·Q·T·M)
"""`overlap` — 근접 중복 실측 표(docs/tools/pbench.md §20.1·§20.8, 사람 값 H-a·H-b 의 재료). 문항 글이 없는 표(overlap_profile)만 낸다.

사람 값(`holdout.near_dup`·`holdout.giant_component_max_share`)이 없어도 돈다 — 그래서 짧은 글 규칙은 쓰지 않고(`no_text` 만) 어절 수 분포를 표로 낸다.
틀 문구를 뗀 경우(`tmpl`)와 안 뗀 경우(`no_tmpl`)를 나란히 낸다(§20.3 ③ — 뗀 쪽이 성분을 더 키우면 보수 쪽).
후보 쌍은 `near.scan`, 경계값 칸의 성분·몫은 `near.cell_metrics` — `final` 이 부르는 **같은 함수**(PB-107).
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import _frame as F
from . import final as FN
from . import finalchecks as FC
from . import holdout as H
from . import near as NR
from . import norm as N
from . import qaunits as Q
from . import typechecks as T
from ._vendor import manifest as M
from .params import OverlapParams

ROLES = ("external", "qa_domain", "candidates", "registry", "registry_eval")
WORD_THRESHOLDS = (2, 3, 5, 10)
PROFILE_KEYS = ("rules", "inputs", "pairs", "grid", "template_affixes", "skipped", "counts")
VARIANTS = ("tmpl", "no_tmpl")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ═════════════════════════ 입력 · precheck ═════════════════════════
def load_inputs(
    p: OverlapParams, out: Path, f: list[F.Finding], *, sample: bool
) -> dict[str, list[F.Input]]:
    res: dict[str, list[F.Input]] = {r: [] for r in ROLES}
    for role in ROLES:
        v = getattr(p, role)
        refs = v if isinstance(v, list) else ([] if v is None else [v])
        for i, ref in enumerate(refs):
            name = f"{role}[{i}]" if isinstance(v, list) else role
            try:
                res[role].append(
                    F.load_input(
                        out,
                        name,
                        ref.model_dump(),
                        expect_type=FC._expect(role),  # noqa: SLF001
                        consumer_is_sample=sample,
                    )
                )
            except F.Fail as e:
                f.extend(e.findings)
    return res


def precheck_overlap(p: OverlapParams, out: Path, f: list[F.Finding]) -> list[F.Finding]:
    sample = p.limit is not None
    ins = load_inputs(p, out, f, sample=sample)
    if any(x.item == "inputs.manifest" for x in f):
        return f
    allin = [x for v in ins.values() for x in v]
    for inp in allin:
        f += T.findings(
            inp.manifest["type"],
            inp.dir,
            out=Path(out),
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    for role in ("external", "candidates"):
        for inp in ins[role]:
            why = F.rights_action_problem(inp, "evaluate")
            if why:
                f.append(F.Finding("rights.evaluate_allowed", "rights_action_denied", why))
                if role == "external":
                    f.append(F.Finding("inputs.external_kind", "rights_action_denied", why))
    reg, ev = ins["registry"][0], ins["registry_eval"][0]
    hdr = FC._read_hdr(reg)  # noqa: SLF001
    if hdr.get("version") != "v0" or hdr.get("purpose") != "study":
        f.append(
            F.Finding(
                "inputs.registry_version_v0",
                "input_invalid",
                f"registry 가 version = {hdr.get('version')!r}·purpose = {hdr.get('purpose')!r} 입니다 — 연구용 v0(id-registry-study-v0)만 받습니다",
            )
        )
    for c in ins["candidates"]:
        pc = {
            x["content_id"] for x in c.manifest.get("parents") or [] if x.get("role") == "registry"
        }
        if reg.content_id not in pc:
            f.append(
                F.Finding(
                    "inputs.candidates_registry_same",
                    "input_invalid",
                    f"채점형 후보 {c.role}({c.ref})가 다른 보존 목록으로 만들어졌습니다(후보의 registry {sorted(pc)} ≠ {reg.content_id}) — 채점형 후보를 연구용 보존 목록으로 다시 만듭니다(`pmodel run derive_bench_study`)",
                )
            )
    ev_rec = {u["doc_id"] for u in FC.read_rows(ev, "units") if u["kind"] == "record"}
    miss = [
        r.get("id")
        for e in ins["external"]
        for r in FC.read_rows(e, "records")
        if r.get("id") not in ev_rec
    ]
    if miss:
        f.append(
            F.Finding(
                "inputs.external_registered",
                "input_invalid",
                f"external 기록 {len(miss)} 개가 평가 목록 {ev.ref} 에 record 단위로 없습니다(예 {miss[:3]}) — 평가 목록을 이 입력으로 다시 만듭니다",
            )
        )
    for why in F.revoked_problems(Path(out), [x.content_id for x in allin]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════ 표본 ═════════════════════════
def _group_of(r: dict[str, Any]) -> str:
    return str(r.get("group_id") or r["id"])


def pick_groups(groups: Iterable[str], limit: int) -> set[str]:
    """공통 §A3 — 묶음(ingest group_id)을 sha256("sample:<묶음>") 순으로 앞 limit 개."""
    return set(sorted(set(groups), key=lambda g: (sha("sample:" + g), g))[:limit])


# ═════════════════════════ 만들기 ═════════════════════════
@dataclass
class OverlapBuilt:
    profile: dict[str, Any]
    measures: dict[str, Any]
    ledger: dict[str, Any]
    sample: dict[str, Any] | None
    fixed_at: float | None = None
    fixed_rss_mb: float | None = None


def _merge_pairs(
    by_variant: dict[str, dict[str, dict[str, dict[str, int]]]],
) -> dict[str, dict[str, dict[str, dict[str, int]]]]:
    """원천 쌍 → 길이 구간 → 유사도 띠 → {tmpl: 쌍 수, no_tmpl: 쌍 수} — 두 경우를 나란히."""
    out: dict[str, dict[str, dict[str, dict[str, int]]]] = {}
    for v in VARIANTS:
        for pair, bins in by_variant[v].items():
            for b, bands in bins.items():
                for band, n in bands.items():
                    slot = out.setdefault(pair, {}).setdefault(b, {}).setdefault(band, {})
                    slot[v] = n
    for bins in out.values():
        for bands in bins.values():
            for slot in bands.values():
                for v in VARIANTS:
                    slot.setdefault(v, 0)
    return {
        pr: {b: dict(sorted(bs.items())) for b, bs in sorted(t.items())}
        for pr, t in sorted(out.items())
    }


def build(
    *,
    ext: list[tuple[str, list[dict[str, Any]]]],
    cands: list[tuple[str, list[dict[str, Any]]]],
    v0_units: list[dict[str, Any]],
    eval_units: list[dict[str, Any]],
    dom_inputs: list[F.Input],
    passage: dict[str, list[str]] | None,
    p: OverlapParams,
    inputs_meta: list[dict[str, str]],
    inputs_are_sample: bool,
) -> OverlapBuilt:
    # ── 표본(§20.10 — 원천마다 묶음 해시 순 앞 N, 봉인 원천도 듦 — 산출에 글이 없으므로)
    sample = None
    keep_dom: set[str] | None = None
    if p.limit is not None and not inputs_are_sample:
        units_in = units_taken = 0
        new_ext: list[tuple[str, list[dict[str, Any]]]] = []
        new_cands: list[tuple[str, list[dict[str, Any]]]] = []
        for src_rows, dst in ((ext, new_ext), (cands, new_cands)):
            for role, rows in src_rows:
                keep = pick_groups((_group_of(r) for r in rows), p.limit)
                units_in += len({_group_of(r) for r in rows})
                units_taken += len(keep)
                dst.append((role, [r for r in rows if _group_of(r) in keep]))
        ext, cands = new_ext, new_cands
        if dom_inputs:
            gs = {_group_of(r) for inp in dom_inputs for r in F.iter_shards(inp.dir / "records")}
            keep_dom = pick_groups(gs, p.limit)
            units_in += len(gs)
            units_taken += len(keep_dom)
        sample = {"limit": p.limit, "units_in": units_in, "units_taken": units_taken}
    elif p.limit is not None:
        n = len({_group_of(r) for _role, rows in ext + cands for r in rows})
        sample = {"limit": p.limit, "units_in": n, "units_taken": n}

    def dom() -> Iterable[dict[str, Any]]:
        for inp in dom_inputs:
            for r in F.iter_shards(inp.dir / "records"):
                if keep_dom is None or _group_of(r) in keep_dom:
                    yield r

    # ── 평가 쪽 기록 · 기반 그래프(v0 묶음 ∪ 평가 목록 묶음 ∪ r2 ∪ 같은 지문 — final 의 그래프에서 근접 간선만 뺀 것)
    recs, ext_node, cand_node = FN.near_recs(ext, cands, eval_units)
    graph_recs = [
        (str(r["id"]), str(r.get("source")), Q.question_key(r)) for _role, rows in ext for r in rows
    ]
    wanted = {k for _rid, _src, k in graph_recs if k is not None}
    r2: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for d in dom():
        k = Q.question_key(d)
        if k is not None and k in wanted:
            r2[k].append((str(d["id"]), str(d.get("source"))))
    use_pass = passage is not None and "context_hash" in p.regroup_keys
    graph0, _evg = FN.build_graph(
        v0_units, eval_units, graph_recs, dict(r2), passage=passage if use_pass else None
    )
    v0_rec = {u["doc_id"]: u["group_id"] for u in v0_units if u["kind"] == "record"}
    item_nodes = FN.item_only_nodes(v0_units)
    task_by_ext: dict[str, str] = {}
    for _role, rows in ext:
        for r in rows:
            it, _why = H.external_item(r)
            if it is not None:
                task_by_ext[str(r["id"])] = f"{H.EXTERNAL_TASK_PREFIX}{r.get('source')}"
    task_of: dict[int, str] = {}
    for i, rc in enumerate(recs):
        if rc.side == "ext" and rc.rid in task_by_ext:
            task_of[i] = task_by_ext[rc.rid]
        elif rc.side == "cand":
            task_of[i] = rc.group[len("cand:") :]

    def node_name(n: NR.Node) -> str:
        return ext_node[n.rid] if n.side == "ext" else cand_node[n.rid]

    pairs_by: dict[str, Any] = {}
    grid: dict[str, dict[str, Any]] = {}
    affixes: dict[str, Any] = {}
    n_dom_read = 0
    for v in VARIANTS:
        sc = NR.scan(recs, dom if dom_inputs else None, tmpl=(v == "tmpl"), nd=None)
        n_dom_read = sc.n_dom
        pairs_by[v] = NR.pair_tables(sc)
        if v == "tmpl":
            affixes = NR.affix_report(sc.affixes, sc.affix_stats, sc.group_counts)
        for e, f_ in NR.grid_cells():
            ee, ed = NR.accepted(sc, e, f_, NR.GRID_JACCARD)
            cell = NR.cell_metrics(
                sc,
                ee,
                ed,
                node_name=node_name,
                dom_name=lambda rid: FN.dom_node(rid, v0_rec),
                base_comp=lambda n: graph0.comp_of.get(n, n),
                task_of=task_of,
                no_merge=item_nodes,
            )
            grid.setdefault(NR.cell_key(e, f_), {})[v] = cell
    # ── 짧은 글 규칙 재료 — 값(short_min_words·answer_token_vocab)이 사람 몫이라 어절 수 분포만(답 토큰 어휘 대조는 값이 있어야 해서 null)
    no_text: Counter[str] = Counter()
    words_lt: dict[int, Counter[str]] = {t: Counter() for t in WORD_THRESHOLDS}

    def note(g: str, rec: dict[str, Any], *, with_options: bool) -> bool:
        m = NR.material(rec, with_options=with_options)
        if m is None:
            no_text[g] += 1
            return False
        n = len(" ".join([m[0], *m[1]]).split())
        for t in WORD_THRESHOLDS:
            if n < t:
                words_lt[t][g] += 1
        return True

    ledger_in: dict[str, dict[str, Any]] = {}
    for role, rows in ext:
        used = sum(note(str(r.get("source")), r, with_options=True) for r in rows)
        ledger_in[role] = {"in": len(rows), "out": used, "dropped": {"no_text": len(rows) - used}}
    for role, rows in cands:
        used = sum(note(f"cand:{r.get('task')}", r, with_options=False) for r in rows)
        ledger_in[role] = {"in": len(rows), "out": used, "dropped": {"no_text": len(rows) - used}}
    for inp in dom_inputs:
        n_in = used = 0
        for r in F.iter_shards(inp.dir / "records"):
            if keep_dom is not None and _group_of(r) not in keep_dom:
                continue
            n_in += 1
            used += note(str(r.get("source")), r, with_options=True)
        ledger_in[inp.role] = {"in": n_in, "out": used, "dropped": {"no_text": n_in - used}}
    skipped = {
        "no_text": {g: int(n) for g, n in sorted(no_text.items())},
        "fewer_than_words": {
            str(t): {g: int(n) for g, n in sorted(c.items())} for t, c in words_lt.items()
        },
        "answer_token_only": None,  # 어휘(answer_token_vocab)가 사람 값이라 재지 않음(null — 0 아님)
    }
    tot_in = sum(v["in"] for v in ledger_in.values())
    tot_out = sum(v["out"] for v in ledger_in.values())
    ledger = {
        "in": tot_in,
        "out": tot_out,
        "dropped": {"no_text": tot_in - tot_out},
        "by_input": ledger_in,
    }
    profile = {
        "rules": {
            "version": NR.OVERLAP_RULES_VERSION,
            "tmpl": {
                "rule": NR.TMPL_RULE,
                "min_share": NR.TMPL_MIN_SHARE,
                "min_count": NR.TMPL_MIN_COUNT,
            },
            "norm": N.NORM_VERSION,
            "shingle": {"unit": "char", "n": NR.SHINGLE_N},
            "lsh": {
                "bands": NR.BANDS,
                "rows": NR.ROWS,
                "slots": NR.SLOTS,
                "hit_floor": NR.HIT_FLOOR,
            },
            "grid": {
                "id": NR.GRID_ID,
                "exact_max": list(NR.GRID_EXACT),
                "jaccard_from": list(NR.GRID_FROM),
                "jaccard": NR.GRID_JACCARD,
            },
            "variants": list(VARIANTS),
            "length_bins": [b for _lo, _hi, b in NR.LEN_BINS],
            "sim_bands": list(NR.SIM_BANDS),
        },
        "inputs": inputs_meta,
        "pairs": _merge_pairs(pairs_by),
        "grid": {k: grid[k] for k in sorted(grid, key=lambda c: tuple(map(int, c.split("/"))))},
        "template_affixes": affixes,
        "skipped": skipped,
        "counts": {
            "external_records": sum(len(rows) for _r, rows in ext),
            "candidate_records": sum(len(rows) for _r, rows in cands),
            "domain_records": n_dom_read if dom_inputs else 0,
            "eval_side_nodes": len(recs),
            "base_components": len(set(graph0.comp_of.values())),
        },
    }
    measures = {
        "pbench.overlap.pairs": profile["pairs"],
        "pbench.overlap.grid": profile["grid"],
        "pbench.overlap.template_affixes": affixes,
        "pbench.overlap_skipped_by_reason": skipped,
    }
    return OverlapBuilt(profile, measures, ledger, sample)


# ═════════════════════════ 사후 검사 ═════════════════════════
def check_profile(d: Path) -> dict[str, list[str]]:
    """types `overlap_profile`(v1-draft — §20.13 ①): layout·profile.fields·profile.no_text."""
    out: dict[str, list[str]] = defaultdict(list)
    d = Path(d)
    files = sorted(x.name for x in d.iterdir() if x.is_file() and x.name != M.MANIFEST_NAME)
    allowed = {"profile.json", M.RESOLVED_CONFIG_NAME, M.MEASURES_NAME, "run_context.json"}
    extra = [x for x in files if x not in allowed and not x.startswith(".")]
    if extra or not (d / "profile.json").is_file():
        out["layout.profile_files"].append(f"profile.json 하나만 있어야 함(파일 {files})")
    hp = d / "profile.json"
    if not hp.is_file():
        return {k: v for k, v in out.items() if v}
    try:
        h = F.read_json(hp)
    except ValueError:
        out["jsonl.parse_utf8"].append("profile.json 을 읽을 수 없음")
        return {k: v for k, v in out.items() if v}
    if not isinstance(h, dict) or set(PROFILE_KEYS) - set(h):
        out["profile.fields"].append(
            f"profile.json 의 키가 모자람: {sorted(set(PROFILE_KEYS) - set(h or {}))}"
        )
    else:
        if {"tmpl", "norm", "shingle", "grid"} - set(h["rules"] or {}):
            out["profile.fields"].append("rules 의 칸이 모자람(tmpl·norm·shingle·grid)")
        if not isinstance(h["pairs"], dict) or not isinstance(h["grid"], dict):
            out["profile.fields"].append("pairs·grid 가 객체가 아님")
        for cell, v in (h["grid"] or {}).items():
            if set(v) != set(VARIANTS):
                out["profile.fields"].append(f"grid[{cell}] 에 {list(VARIANTS)} 두 경우가 없음")
                break
    bad: list[str] = []

    def walk(x: Any, path: str) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if len(str(k)) > 80 or any(c in str(k) for c in "\n\t"):
                    bad.append(f"{path}: 키가 이름 꼴이 아님")
                walk(v, f"{path}/{str(k)[:24]}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
        elif (
            isinstance(x, str)
            and not path.startswith("/inputs")
            and (len(x) > 40 or any(c.isspace() for c in x))
        ):
            bad.append(f"{path}: 문자열 값이 이름·판 식별자 꼴이 아님")

    walk(h, "")
    if bad:
        out["profile.no_text"].append("; ".join(bad[:3]))
    return {k: v for k, v in out.items() if v}


def post_overlap(d: Path, out: Path, built: OverlapBuilt, ctx: dict[str, Any]) -> list[F.Finding]:
    d = Path(d)
    f = [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in check_profile(d).items()]
    meas = F.read_json(d / M.MEASURES_NAME)
    h = F.read_json(d / "profile.json")
    for name, key in (
        ("pbench.overlap.pairs", "pairs"),
        ("pbench.overlap.grid", "grid"),
        ("pbench.overlap.template_affixes", "template_affixes"),
        ("pbench.overlap_skipped_by_reason", "skipped"),
    ):
        if meas.get(name) != h.get(key):
            f.append(
                F.Finding(
                    "profile.fields",
                    "postcheck_failed",
                    f"measure {name} 가 profile.json 의 {key} 와 다릅니다",
                )
            )
    for x in F.ledger_closure_problems(meas.get("pbench.ledger")):
        f.append(F.Finding("pbench.ledger_closure", "postcheck_failed", x))
    windows = FC.sealed_windows(ctx["ext_items"], ctx["orig_q"])
    f += [
        F.Finding("pbench.no_eval_text", "postcheck_failed", m)
        for m in FC.no_eval_text_problems(d, windows)
    ]
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("pbench.no_absolute_paths", "postcheck_failed", x))
    from .finalpost import measure_names  # noqa: PLC0415

    return f + F.common_postcheck(d, measure_names())
