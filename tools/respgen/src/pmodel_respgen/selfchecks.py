# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, C901, PLR0911, PLR0912, PLR0915 — 모듈 한 글자 별칭, Loaded 를 L 로, 검사 이름마다 갈래가 많은 한 함수(검사 목록을 한눈에)
"""판 3 명령의 시작 전 검사(selfrw §22.5 · selfgen §21.7)와 종료 검사(types selfrw_jsonl·selfrw_report·general_selfgen_jsonl·selfgen_report).

종료 검사는 **입력 기록을 다시 읽어** 산출을 대조한다(제 산출이 맞다고 믿지 않음): 사용자 턴·meta·답 줄은 입력과 바이트로 대조하고,
장부(measures counts)는 산출 기록·보고 줄을 다시 세어 대조한다. 하류 요구(split.*·record.lineage)는 기록 id·사용자 턴·meta 불변 +
입력 산출물의 계보(보존 ID 목록·차단 목록·문서 산출물)로 보인다 — 응답 글이 바뀐 몫의 13 어절 겹침은 받는 쪽 mix sft-overlay 가 다시 셈(§22.6).
"""

from __future__ import annotations

import copy
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import checks as C
from . import consts as K
from . import inputs as I
from . import rewrite as R
from . import selfrules as SR
from . import selfrun as RUN
from . import typechecks as T
from ._vendor import manifest as M
from .params import COMMAND_FIELDS, MODELS, OUTDATED

ROLES = ("selfrw", "srw_report", "selfgen", "sg_report")
SRW_META_KEYS = (
    "applied",
    "model",
    "rule_ref",
    "prompt_ref",
    "facts_ref",
    "kind",
    "gen",
    "original_sha256",
    "engine",
)
SG_META_KEYS = (
    "model",
    "rule_ref",
    "turns_ref",
    "take_ref",
    "gen",
    "original_sha256",
    "truncated_turns",
    "engine",
)
SRW_RECORD_CHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles", "messages.no_think",
    "selfrw.ledger_balanced", "selfrw.ids_preserved", "selfrw.user_turn_unchanged", "selfrw.meta_unchanged",
    "selfrw.answer_line_kept", "selfrw.generator_single",
    "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit", "record.lineage",
    "respgen.no_absolute_paths",
)  # fmt: skip
SG_RECORD_CHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles", "task.enums", "general.no_think_tag", "general.safety_label", "general.lineage",
    "selfgen.ledger_balanced", "selfgen.ids_preserved", "selfgen.meta_unchanged", "selfgen.prompt_head", "selfgen.generator_single",
    "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit", "record.lineage",
    "respgen.no_absolute_paths",
)  # fmt: skip
REPORT_CHECKS = ("report.shape", "report.ledger_matches_records", "respgen.no_absolute_paths")
SRW_REPORT_KEYS = ("counts", "len_tokens", "hit_max_share", "facts", "citation_new_rate", "engine")
#: 모드 rejection 보고(판 4 보강 §26.5) — rewrite 꼴 + mode · rejection
SRJ_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "rejection")
SRJ_MEASURE_KEYS = ("targets", "accepted", "accept_share", "kept_original", "by_form", "by_source")
SG_REPORT_KEYS = ("source", "counts", "truncated_turns", "len_tokens", "hit_max_share", "engine")
#: types.toml [types.general_sft_jsonl.enums] 사본(상속 — task.enums)
GENERAL_ENUMS = {
    "family": ("general", "safety"),
    "form": ("open", "summary"),
    "context_mode": ("none", "embedded"),
}
TEXT_TYPES = frozenset({"text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl"})


# ═════════════════════════════ 시작 전 검사 ═════════════════════════════


def validate(command: str, raw: dict[str, Any]) -> tuple[Any | None, list[F.Finding]]:
    """params.outdated · params.command_fit(다른 명령 전용 파라미터) · params.schema."""
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    mine = COMMAND_FIELDS[command]
    others = sorted(
        k for k in set(raw) - mine if any(k in v for c, v in COMMAND_FIELDS.items() if c != command)
    )
    if others:
        f.append(F.Finding("params.command_fit", "param_invalid",
                           f"{command} 은 다른 명령 전용 파라미터 {others} 를 받지 않습니다(레시피 단계의 params_from_config 에서 뺍니다)"))  # fmt: skip
        raw = {k: v for k, v in raw.items() if k not in others}
    try:
        p = MODELS[command].model_validate(raw)
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            *f,
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            ),
        ]
    if (
        command == "selfrw" and p.rejection and raw.get("facts_keep_min") is not None
    ):  # 판 4 보강 §26.4
        f.append(F.Finding("params.schema", "param_invalid",
                           "mode = rejection 은 facts_keep_min 을 받지 않습니다 — 레시피 run 에서 그 줄을 뺍니다"))  # fmt: skip
    return p, f


def _missing(v: Any) -> bool:
    return v is None or v == "pending"


def srw_values(p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not p.rewriter:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "rewriter(재작성 모델 이름 — config base_model.instruct_pairs 의 주 모델 칸)가 비어 있어 재작성 모델을 정할 수 없습니다"))  # fmt: skip
    for k, where in (("max_new", "sft.selfrw.max_new"), ("facts_keep_min", "sft.selfrw.facts_keep_min"),
                     ("on_fail", "sft.selfrw.on_fail"), ("seq_len", "sft.training.seq_len")):  # fmt: skip
        if (
            k == "facts_keep_min" and p.rejection
        ):  # 판 4 보강 §26.4 — rejection 은 max_new·on_fail·seq_len 만
            continue
        if _missing(getattr(p, k)):
            f.append(
                F.Finding(
                    "params.values_present",
                    "param_value_missing",
                    f"config {where} 가 정해지지 않았습니다 — 사람 결정 Q2-247",
                )
            )
    return f


def sg_values(p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not p.generator:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "generator(생성 모델 이름 — config base_model.deploy_start, null 이면 짝 표의 주 모델 칸)가 비어 있어 생성 모델을 정할 수 없습니다"))  # fmt: skip
    if _missing(p.take):
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "config sft.selfrw.replay_take.<원천> 이 정해지지 않아 생성 수 K 를 정할 수 없습니다"))  # fmt: skip
    return f


def _common_inputs(L: RUN.SelfLoaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    cids = (
        [L.records.content_id, L.model.content_id]
        + ([L.verifier.content_id] if L.verifier else [])
        + [e.content_id for e in L.evidence]
    )
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(L.records, "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    return f


def srw_lookup_need(rows: Iterable[Mapping[str, Any]]) -> dict[str, set[str]]:
    need: dict[str, set[str]] = {}
    for r in rows:
        if (
            SR.split_kind(r) == "answer_line"
            and R.spec_of(r) is not None
            and R.evidence_kind(r) == "lookup"
        ):
            doc, uk = R.lookup_key(r)
            need.setdefault(doc, set()).add(uk)
    return need


def srw_precheck(p: Any, out: Path) -> list[F.Finding]:
    f = srw_values(p)
    if p.rejection and p.evidence is not None:  # 판 4 보강 §26.4
        f.append(F.Finding("inputs.types", "input_invalid",
                           "거부 표집은 근거를 모델에 주지 않습니다 — evidence 를 빼세요"))  # fmt: skip
    L, lf = RUN.load("selfrw", p, out)
    f += lf
    if L is None:
        return f
    rows = RUN.srw_selected(L)
    done = sum(1 for _k, r in I.iter_records(L.records) if "selfrw" in (r.get("meta") or {}))
    if done:
        f.append(F.Finding("inputs.mixed_not_selfrw", "input_invalid",
                           f"입력 {L.records.name} 은 이미 자기 재작성된 혼합입니다(meta.selfrw 가 있는 기록 {done}건) — 자기 재작성을 두 번 겹치지 않습니다"))  # fmt: skip
    f += _common_inputs(L, out)
    f += C.model_findings(L)  # type: ignore[arg-type] — 같은 칸(p.rewriter·rewriter_entry·prohibited_models·ckpt)
    used = {
        s["verifier"]
        for r in rows
        if SR.split_kind(r) == "answer_line" and (s := R.spec_of(r)) is not None
    }
    f += C.verifier_findings(L, used)  # type: ignore[arg-type]
    need = (
        {} if p.rejection else srw_lookup_need(rows)
    )  # 판 4 보강 §26.4 — rejection 은 evidence.covers 를 돌지 않음
    if need:
        n_units = sum(len(v) for v in need.values())
        if not L.evidence:
            f.append(F.Finding("evidence.covers", "input_invalid",
                               f"지문 없는 조문 과제 {n_units} 조의 근거(정제 문서 조 글)가 필요한데 evidence 입력이 없습니다"))  # fmt: skip
        else:
            got = I.article_texts(L, need)  # type: ignore[arg-type]
            miss = sorted((d, u) for d, us in need.items() for u in us if (d, u) not in got)
            if miss:
                f.append(F.Finding("evidence.covers", "input_invalid",
                                   f"근거 조 글을 evidence 에서 찾지 못한 조 {len(miss)}/{n_units}(앞 5: {miss[:5]})"))  # fmt: skip
    f += C.env_findings(L, out)  # type: ignore[arg-type]
    return f


def sg_precheck(p: Any, out: Path) -> list[F.Finding]:
    f = sg_values(p)
    L, lf = RUN.load("selfgen", p, out)
    f += lf
    if L is None:
        return f
    sources: Counter[str] = Counter()
    safety = no_head = 0
    for _k, r in I.iter_records(L.records):
        meta = r.get("meta") or {}
        sources[str(meta.get("source"))] += 1
        if (meta.get("task") or {}).get("family") != "general":
            safety += 1
        if SR.prompt_head(r) is None:
            no_head += 1
    if safety:
        f.append(F.Finding("inputs.selfgen_source", "input_invalid",
                           f"안전 기록 {safety} 건 — 안전 몫 자기 생성은 사람 결정(Q2-239) 전입니다. 레시피에서 이 원천의 selfgen 단계를 뺍니다"))  # fmt: skip
    if no_head:
        f.append(F.Finding("inputs.selfgen_source", "input_invalid",
                           f"첫 사용자 턴 뒤에 응답이 없는 기록 {no_head} 건 — general_sft_jsonl 의 messages.roles 를 어김(생산자 확인)"))  # fmt: skip
    if len(sources) != 1:
        f.append(F.Finding("inputs.single_source", "input_invalid",
                           f"records 의 기록이 한 원천이 아닙니다(meta.source {dict(sources)}) — 원천 하나에 run 하나(§21.4)"))  # fmt: skip
    f += _common_inputs(L, out)
    want = p.deploy_start or p.pair
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    e = p.generator_entry
    if p.generator and (
        p.generator != want or not (bool(repo) and e.repo == repo and e.revision == rev)
    ):
        f.append(F.Finding("model.is_c_start", "rewriter_not_pair",
                           f"생성 모델 {p.generator}(받은 체크포인트 repo {repo}, revision {rev} · 항목 repo {e.repo}, revision {e.revision})이 "
                           f"C 갈래 출발 모델 {want}(deploy_start {p.deploy_start!r} · 짝 {p.pair!r})이 아닙니다"))  # fmt: skip
    f += C.decl_findings(
        L.ckpt, e, [p.generator] if p.generator else [], p.prohibited_models, what="생성"
    )
    f += C.env_findings(L, out)  # type: ignore[arg-type]
    return f


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(command, raw)
    if p is None:
        return f
    f += srw_precheck(p, out) if command == "selfrw" else sg_precheck(p, out)
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════════ 종료 검사 공용 ═════════════════════════════


def _canon(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _meta_wo(meta: Mapping[str, Any], key: str, *, drop_span: bool) -> dict[str, Any]:
    m = copy.deepcopy(dict(meta))
    m.pop(key, None)
    if drop_span and isinstance(m.get("task"), dict) and "evidence_span" in m["task"]:
        m["task"]["evidence_span"] = None
    return m


def _read_out(rep: T.Rep, d: Path) -> list[dict[str, Any]]:
    shards = F.shard_paths(d / "records")
    want = [f"shard_{i:06d}.jsonl.zst" for i in range(len(shards))]
    if [p.name for p in shards] != want:
        rep.add(
            "layout.records_shards",
            f"샤드 이름이 0 부터 이어지지 않음: {[p.name for p in shards][:5]}",
        )
    others = [
        rel
        for rel, _p in M.content_files(d)
        if not rel.startswith("records/shard_") and rel != M.RESOLVED_CONFIG_NAME
    ]
    if others:
        rep.add("layout.records_shards", f"records 샤드 밖 내용 파일: {others[:5]}")
    outs: list[dict[str, Any]] = []
    for p in shards:
        try:
            for ln, line in F.read_lines(p):
                try:
                    outs.append(json.loads(line))
                except ValueError as e:
                    rep.add("jsonl.parse_utf8", f"{p.name}:{ln}: {e}")
        except UnicodeDecodeError as e:
            rep.add("jsonl.parse_utf8", f"{p.name}: {e}")
    return outs


def _basic(rep: T.Rep, outs: list[dict[str, Any]]) -> None:
    """record.required_fields(꼴) · record.id_unique · record.order_by_id · text.nfc · messages.roles."""
    seen: set[str] = set()
    prev = None
    for r in outs:
        rid = r.get("id")
        if not (
            isinstance(rid, str)
            and rid
            and isinstance(r.get("task_name"), str)
            and isinstance(r.get("meta"), dict)
        ):
            rep.add("record.required_fields", f"{rid!r}: id·task_name·meta 꼴이 아님")
        if rid in seen:
            rep.add("record.id_unique", f"{rid}: id 중복")
        seen.add(rid)
        if prev is not None and isinstance(rid, str) and rid <= prev:
            rep.add("record.order_by_id", f"{rid} 가 앞 기록 {prev} 보다 작거나 같음")
        prev = rid if isinstance(rid, str) else prev
        for s in T._strings(r):
            if unicodedata.normalize("NFC", s) != s:
                rep.add("text.nfc", f"{rid}: NFC 가 아닌 글")
                break
        msgs = r.get("messages") or []
        roles = [m.get("role") for m in msgs if isinstance(m, dict)]
        body = [x for x in roles if x != "system"]
        ok = (
            len(roles) == len(msgs) and bool(roles) and roles[-1] == "assistant"
            and all(x in ("system", "user", "assistant") for x in roles) and "system" not in roles[1:]
            and bool(body) and body[0] == "user" and all(a != b for a, b in zip(body, body[1:], strict=False))
            and all(isinstance(m.get("content"), str) and m["content"].strip() for m in msgs)
        )  # fmt: skip
        if not ok:
            rep.add(
                "messages.roles",
                f"{rid}: 턴 꼴이 user·assistant 번갈아·마지막 assistant·내용 있음이 아님({roles})",
            )


def _ancestor_types(out: Path, m: Mapping[str, Any], depth: int = 3) -> set[str]:
    """입력 산출물의 조상 타입(깊이 depth 까지) — 보존 ID 목록·차단 목록·문서 산출물이 계보에 있는지."""
    seen: set[str] = set()
    types: set[str] = set()
    frontier = [m]
    for _ in range(depth):
        nxt = []
        for mm in frontier:
            for _r, dd in F.parent_dirs(out, mm):
                if dd is None or str(dd) in seen:
                    continue
                seen.add(str(dd))
                pm = M.read_manifest(dd) or {}
                types.add(str(pm.get("type")))
                nxt.append(pm)
        frontier = nxt
    return types


def _lineage(rep: T.Rep, out: Path, inp: F.Input, want_type: str, *, need_text: bool) -> None:
    """하류 요구 다섯 — 입력이 그 타입의 완성본이고 계보에 보존 ID 목록·차단 목록(·문서 산출물)이 있음."""
    bad = M.verify_dir(inp.dir)
    names = (
        "split.no_registered_units",
        "split.no_registered_docs",
        "split.no_registered_records",
        "split.no_blocklist_hit",
        "record.lineage",
    )
    for n in names:
        if bad:
            rep.add(n, f"입력 기록 산출물이 manifest 와 다름: {bad[:2]}")
        if inp.manifest.get("type") != want_type:
            rep.add(n, f"입력 타입 {inp.manifest.get('type')!r} ≠ {want_type}")
    types = _ancestor_types(out, inp.manifest)
    if "id_registry" not in types:
        for n in names[:3]:
            rep.add(n, "입력 기록 산출물의 계보에 id_registry 가 없음(찾지 못함)")
    if "blocklist" not in types:
        rep.add("split.no_blocklist_hit", "입력 기록 산출물의 계보에 blocklist 가 없음(찾지 못함)")
    if need_text and not types & TEXT_TYPES:
        rep.add("record.lineage", "입력 기록 산출물의 계보에 문서 산출물(text_jsonl 계열)이 없음")


def _params(d: Path) -> dict[str, Any]:
    return T._body(d)["params"]


# ═════════════════════════════ selfrw 종료 검사 ═════════════════════════════


def _srw_input(d: Path, out: Path) -> tuple[F.Input, list[dict[str, Any]], dict[str, Any]]:
    params = _params(d)
    inp = F.load_input(
        out, "mixed", params["mixed"], expect_type="mixed_training_jsonl", consumer_is_sample=True
    )
    ids = I.selected_ids(
        inp,
        params.get("limit"),
        int(params.get("seed") or 0),
        M.is_sample_artifact(inp.manifest, inp.dir),
    )
    rows = [r for _k, r in I.iter_records(inp) if ids is None or r["id"] in ids]
    return inp, rows, params


def srw_records_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(SRW_RECORD_CHECKS)
    try:
        mode = _params(d).get("mode")
    except (OSError, KeyError, M.ManifestError):
        mode = None
    f = F.common_postcheck(d, RUN.SRJ_MEASURES if mode == "rejection" else RUN.SRW_MEASURES)
    outs = _read_out(rep, d)
    _basic(rep, outs)
    try:
        inp, rows, params = _srw_input(d, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("selfrw.ids_preserved", f"입력 기록을 다시 읽지 못함: {e}")
        return f + rep.findings()
    on_fail = params.get("on_fail")
    mode = params.get("mode")
    reasons = K.srw_reasons(mode)  # 모드별 사유 집합(§26.5)
    always_kept = K.SRJ_ALWAYS_KEPT if mode == "rejection" else ()
    rule_ref = K.SRJ_RULE_ID if mode == "rejection" else K.SRW_RULE_ID
    model_cid = (params.get("model") or {}).get("content_id")
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    counts = meas.get("respgen.selfrw.counts") or {}
    by_id = {r.get("id"): r for r in outs if isinstance(r.get("id"), str)}
    n_applied = n_kept = n_missing = 0
    kept_reasons: Counter[str] = Counter()
    cids: set[Any] = set()
    in_ids: set[str] = set()
    for r0 in rows:
        rid = r0["id"]
        in_ids.add(rid)
        r = by_id.get(rid)
        if r is None:
            n_missing += 1
            if on_fail != "drop":
                rep.add(
                    "selfrw.ids_preserved",
                    f"{rid}: 입력 기록이 산출에 없음(on_fail = {on_fail} 이면 입력 id 전부를 냄)",
                )
            continue
        meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
        sr = meta.get("selfrw")
        msgs, msgs0 = r.get("messages") or [], r0.get("messages") or []
        if not msgs or not msgs0 or _canon(msgs[0]) != _canon(msgs0[0]):
            rep.add("selfrw.user_turn_unchanged", f"{rid}: 사용자 턴이 입력과 바이트로 다름")
        if r.get("task_name") != r0.get("task_name"):
            rep.add("selfrw.meta_unchanged", f"{rid}: task_name 이 입력과 다름")
        if not isinstance(sr, dict):
            rep.add("record.required_fields", f"{rid}: meta.selfrw 가 없음")
            continue
        for m in msgs:
            if (
                isinstance(m, dict)
                and isinstance(m.get("content"), str)
                and ("<think>" in m["content"] or "</think>" in m["content"])
            ):
                rep.add("messages.no_think", f"{rid}: 생각 구간 표지가 남음")
                break
        if sr.get("applied") is True:
            n_applied += 1
            if sorted(sr) != sorted(SRW_META_KEYS) or sr.get("kind") not in K.SRW_KINDS:
                rep.add(
                    "record.required_fields", f"{rid}: meta.selfrw 칸이 계약과 다름({sorted(sr)})"
                )
            if sr.get("rule_ref") != rule_ref or (
                mode == "rejection" and sr.get("kind") != "answer_line"
            ):
                rep.add("record.required_fields",
                        f"{rid}: meta.selfrw.rule_ref {sr.get('rule_ref')!r}·kind {sr.get('kind')!r} 가 모드 {mode or 'rewrite'} 와 맞지 않음")  # fmt: skip
            if _meta_wo(meta, "selfrw", drop_span=True) != _meta_wo(
                r0.get("meta") or {}, "selfrw", drop_span=True
            ) or ((meta.get("task") or {}).get("evidence_span") is not None):
                rep.add(
                    "selfrw.meta_unchanged",
                    f"{rid}: meta 가 selfrw·task.evidence_span 밖으로 입력과 다름(또는 evidence_span 이 null 아님)",
                )
            if sr.get("original_sha256") != SR.sha(str(msgs0[-1].get("content") if msgs0 else "")):
                rep.add("selfrw.meta_unchanged", f"{rid}: selfrw.original_sha256 이 원 응답과 다름")
            if len(msgs) != 2:
                rep.add(
                    "selfrw.user_turn_unchanged",
                    f"{rid}: 적용 기록이 [user, assistant] 두 턴이 아님",
                )
                continue
            kind0 = SR.split_kind(r0)
            if sr.get("kind") != kind0:
                rep.add(
                    "selfrw.answer_line_kept",
                    f"{rid}: kind {sr.get('kind')} ≠ 입력에서 다시 가른 {kind0}",
                )
            elif kind0 == "answer_line":
                line0 = SR.last_line(str(msgs0[1]["content"]))
                new = str(msgs[1].get("content", ""))
                if line0 is None or new.split("\n")[-1] != line0[1]:
                    rep.add(
                        "selfrw.answer_line_kept",
                        f"{rid}: 새 응답의 마지막 줄이 입력 답 줄과 바이트로 다름",
                    )
            cids.add(
                ((sr.get("model") or {}) if isinstance(sr.get("model"), dict) else {}).get(
                    "content_id"
                )
            )
        elif sr.get("applied") is False:
            n_kept += 1
            if sorted(sr) != ["applied", "reason"] or sr.get("reason") not in reasons:
                rep.add(
                    "record.required_fields",
                    f"{rid}: 원 응답 유지 기록의 meta.selfrw 는 {{applied: false, reason}} 이어야 함",
                )
            kept_reasons[str(sr.get("reason"))] += 1
            if on_fail != "keep_original" and sr.get("reason") not in always_kept:
                rep.add(
                    "selfrw.ledger_balanced",
                    f"{rid}: on_fail = {on_fail} 인데 원 응답 유지 기록이 있음",
                )
            if _canon(msgs) != _canon(msgs0):
                rep.add(
                    "selfrw.user_turn_unchanged",
                    f"{rid}: 원 응답 유지 기록의 messages 가 입력과 다름",
                )
            if _meta_wo(meta, "selfrw", drop_span=False) != _meta_wo(
                r0.get("meta") or {}, "selfrw", drop_span=False
            ):
                rep.add("selfrw.meta_unchanged", f"{rid}: 원 응답 유지 기록의 meta 가 입력과 다름")
        else:
            rep.add("record.required_fields", f"{rid}: meta.selfrw.applied 가 참·거짓이 아님")
    extra = sorted(set(by_id) - in_ids)
    if extra:
        rep.add(
            "selfrw.ids_preserved",
            f"입력(표본이면 고른 기록)에 없는 id {len(extra)}건: {extra[:3]}",
        )
    if cids and cids != {model_cid}:
        rep.add(
            "selfrw.generator_single",
            f"적용 기록의 생성 모델 content_id {sorted(map(str, cids))[:3]} ≠ 부모 model {model_cid}",
        )
    if counts:
        kept_m = counts.get("kept_original") or {}
        drop_m = counts.get("dropped") or {}
        if sorted(kept_m) != sorted(reasons) or sorted(drop_m) != sorted(reasons):
            rep.add("selfrw.ledger_balanced",
                    f"measure 장부의 사유 칸이 모드 {mode or 'rewrite'} 의 사유 집합({len(reasons)}칸)과 다름")  # fmt: skip
        if (counts.get("in") != len(rows) or counts.get("applied") != n_applied or sum(kept_m.values()) != n_kept
                or sum(drop_m.values()) != n_missing or len(rows) != n_applied + n_kept + n_missing
                or any(kept_m.get(k, 0) != v for k, v in kept_reasons.items())):  # fmt: skip
            rep.add("selfrw.ledger_balanced",
                    f"입력 {len(rows)} · 적용 {n_applied} · 유지 {n_kept} · 뺌 {n_missing} ≠ measure 장부 {json.dumps({k: counts.get(k) for k in ('in', 'applied')})}")  # fmt: skip
    else:
        rep.add("selfrw.ledger_balanced", "measures.json 에 respgen.selfrw.counts 가 없음")
    _lineage(rep, out, inp, "mixed_training_jsonl", need_text=True)
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def srw_report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(REPORT_CHECKS)
    try:
        mode = _params(d).get("mode")
    except (OSError, KeyError, M.ManifestError):
        mode = None
    rej = mode == "rejection"
    reasons = K.srw_reasons(mode)  # 모드별 사유 집합(§26.5)
    f = F.common_postcheck(d, RUN.SRJ_MEASURES if rej else RUN.SRW_MEASURES)
    try:
        doc = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"report.json 을 읽지 못함: {e}")
        return f + rep.findings()
    files = sorted(rel for rel, _p in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if files != ["outcomes.jsonl.zst", "report.json"]:
        rep.add("report.shape", f"내용 파일이 report.json·outcomes.jsonl.zst 가 아님: {files}")
    keys = SRJ_REPORT_KEYS if rej else SRW_REPORT_KEYS
    if not isinstance(doc, dict) or sorted(doc) != sorted(keys):
        rep.add(
            "report.shape",
            f"report.json 키 {sorted(doc) if isinstance(doc, dict) else doc!r} ≠ {sorted(keys)}",
        )
        return f + rep.findings()
    fd = doc.get("facts")
    if rej:  # §26.5 — rejection 은 사실 검사 없음 {checked: 0, kept_share: null, no_keys: 0}
        if fd != {"checked": 0, "kept_share": None, "no_keys": 0}:
            rep.add(
                "report.shape",
                f"rejection 보고의 facts 가 {{checked: 0, kept_share: null, no_keys: 0}} 이 아님(§26.5): {fd!r}",
            )
        rj = doc.get("rejection")
        if doc.get("mode") != "rejection" or not isinstance(rj, dict) or sorted(rj) != sorted(SRJ_MEASURE_KEYS) \
                or sorted(rj.get("kept_original") or {}) != sorted(K.SRJ_TARGET_REASONS):  # fmt: skip
            rep.add("report.shape",
                    f"rejection 보고의 mode·rejection 칸이 계약 꼴(§26.5 {list(SRJ_MEASURE_KEYS)})이 아님: mode {doc.get('mode')!r}")  # fmt: skip
    elif (
        not isinstance(fd, dict)
        or sorted(fd) != ["checked", "kept_share", "no_keys"]
        or not isinstance(fd.get("kept_share"), dict)
        or sorted(fd["kept_share"]) != ["p10", "p50"]
    ):
        rep.add(
            "report.shape",
            f"report.json facts 꼴이 {{checked, kept_share{{p10, p50}}, no_keys}} 가 아님(판 4 §24.4): {fd!r}",
        )
    c0 = doc.get("counts") or {}
    for disp in ("kept_original", "dropped"):
        if sorted(c0.get(disp) or {}) != sorted(reasons):
            rep.add(
                "report.shape",
                f"counts.{disp} 의 사유 칸이 모드 {mode or 'rewrite'} 의 사유 집합(닫힌 목록 selfrw_drop_reason 의 {len(reasons)}칸 — 0 건도 칸)과 다름",
            )
    rows: list[dict[str, Any]] = []
    try:
        for _ln, line in F.read_lines(d / "outcomes.jsonl.zst"):
            x = json.loads(line)
            ok = set(x) in ({"id", "kind", "applied"}, {"id", "kind", "applied", "reason"}) and (
                x.get("applied") is True
                and "reason" not in x
                or x.get("applied") is False
                and x.get("reason") in reasons
            )
            if not ok or x.get("kind") not in (*K.SRW_KINDS, None):
                rep.add(
                    "report.shape",
                    f"outcomes 줄 꼴이 계약과 다름(글 칸 없음 · 사유 닫힌 목록): {sorted(x)}",
                )
            rows.append(x)
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"outcomes.jsonl.zst 를 읽지 못함: {e}")
    try:
        rcid = (T._body(d).get("parents_in_run") or {}).get("selfrw")
        rd = F.find_artifact(out, rcid) if rcid else None
        if rd is None:
            rep.add("report.ledger_matches_records", f"같은 실행의 기록 산출({rcid})을 찾지 못함")
            return f + rep.findings()
        _inp, in_rows, params = _srw_input(rd, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("report.ledger_matches_records", f"기록 산출·입력을 읽지 못함: {e}")
        return f + rep.findings()
    applied = {
        r["id"]
        for r in F.iter_shards(rd / "records")
        if ((r.get("meta") or {}).get("selfrw") or {}).get("applied") is True
    }
    ids = [x["id"] for x in rows]
    if sorted(ids) != sorted(r["id"] for r in in_rows) or len(ids) != len(set(ids)):
        rep.add(
            "report.ledger_matches_records",
            f"outcomes {len(ids)} 줄 ≠ 입력 {len(in_rows)} 기록(id 집합 대조)",
        )
    if {x["id"] for x in rows if x.get("applied") is True} != applied:
        rep.add("report.ledger_matches_records", "outcomes 의 적용 id ≠ 기록 산출의 적용 id")
    disp = "kept_original" if params.get("on_fail") == "keep_original" else "dropped"
    always_kept = K.SRJ_ALWAYS_KEPT if rej else ()
    want = {"in": len(rows), "applied": sum(1 for x in rows if x.get("applied") is True),
            "kept_original": dict.fromkeys(reasons, 0), "dropped": dict.fromkeys(reasons, 0)}  # fmt: skip
    for x in rows:
        if x.get("applied") is False and x.get("reason") in reasons:
            want["kept_original" if x["reason"] in always_kept else disp][x["reason"]] += 1
    c = doc.get("counts") or {}
    if {k: c.get(k) for k in want} != want:
        rep.add(
            "report.ledger_matches_records",
            f"counts { ({k: c.get(k) for k in want}) } ≠ 다시 센 값 {want}",
        )
    for kind in K.SRW_KINDS:
        bk = ((c.get("by_kind") or {}).get(kind)) or {}
        n = sum(1 for x in rows if x.get("kind") == kind)
        if bk.get("in") != n:
            rep.add(
                "report.ledger_matches_records", f"by_kind.{kind}.in {bk.get('in')} ≠ outcomes {n}"
            )
    if rej and isinstance(
        doc.get("rejection"), dict
    ):  # §26.5 — 대상 = 답 줄 기록 · 채택 = 그 가운데 적용
        rj = doc["rejection"]
        tg = [x for x in rows if x.get("kind") == "answer_line"]
        acc = sum(1 for x in tg if x.get("applied") is True)
        if rj.get("targets") != len(tg) or rj.get("accepted") != acc:
            rep.add("report.ledger_matches_records",
                    f"rejection targets·accepted {rj.get('targets')}·{rj.get('accepted')} ≠ outcomes 답 줄 기록 {len(tg)}·적용 {acc}")  # fmt: skip
        if any(x.get("applied") is True and x.get("kind") != "answer_line" for x in rows):
            rep.add("report.ledger_matches_records", "rejection 인데 답 줄 기록 밖 기록이 적용됨")
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


# ═════════════════════════════ selfgen 종료 검사 ═════════════════════════════


def _sg_input(d: Path, out: Path) -> tuple[F.Input, list[dict[str, Any]], int, dict[str, Any]]:
    params = _params(d)
    inp = F.load_input(
        out, "records", params["records"], expect_type="general_sft_jsonl", consumer_is_sample=True
    )
    all_rows = [r for _k, r in I.iter_records(inp)]
    order = sorted(all_rows, key=lambda r: SR.take_key(int(params.get("seed") or 0), r["id"]))
    take = params.get("take")
    sel = order[: int(take)] if isinstance(take, int) else order
    if params.get("limit") is not None and not M.is_sample_artifact(inp.manifest, inp.dir):
        sel = sel[: int(params["limit"])]
    ids = {r["id"] for r in sel}
    return inp, [r for r in all_rows if r["id"] in ids], len(all_rows), params


def sg_records_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(SG_RECORD_CHECKS)
    f = F.common_postcheck(d, RUN.SG_MEASURES)
    outs = _read_out(rep, d)
    _basic(rep, outs)
    try:
        inp, rows, n_in, params = _sg_input(d, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("selfgen.ids_preserved", f"입력 기록을 다시 읽지 못함: {e}")
        return f + rep.findings()
    model_cid = (params.get("model") or {}).get("content_id")
    by_in = {r["id"]: r for r in rows}
    cids: set[Any] = set()
    need_text = False
    for r in outs:
        rid = r.get("id")
        meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
        task = meta.get("task") or {}
        ctx = meta.get("context") or {}
        if (
            task.get("family") not in GENERAL_ENUMS["family"]
            or task.get("form") not in GENERAL_ENUMS["form"]
            or task.get("share_tags") != []
        ):
            rep.add(
                "task.enums",
                f"{rid}: family·form·share_tags 가 닫힌 목록 밖({task.get('family')}, {task.get('form')})",
            )
        if meta.get("context") is not None and ctx.get("mode") not in GENERAL_ENUMS["context_mode"]:
            rep.add("task.enums", f"{rid}: context.mode {ctx.get('mode')!r} 가 닫힌 목록 밖")
        if task.get("family") != "general" or task.get("safety") is not None:
            rep.add(
                "general.safety_label",
                f"{rid}: 자기 생성 기록은 family general · safety null 이어야 함(Q2-239 전)",
            )
        if ctx.get("doc_id"):
            need_text = True
        for m in r.get("messages") or []:
            if (
                isinstance(m, dict)
                and m.get("role") == "assistant"
                and ("<think>" in str(m.get("content")) or "</think>" in str(m.get("content")))
            ):
                rep.add("general.no_think_tag", f"{rid}: assistant 글에 생각 구간 표지가 남음")
        r0 = by_in.get(rid)
        if r0 is None:
            rep.add("selfgen.ids_preserved", f"{rid}: 고른 입력 기록(sg-take-1)에 없는 id")
            continue
        sg = meta.get("selfgen")
        if not isinstance(sg, dict) or sorted(sg) != sorted(SG_META_KEYS):
            rep.add("record.required_fields", f"{rid}: meta.selfgen 칸이 계약과 다름")
            continue
        if (
            _meta_wo(meta, "selfgen", drop_span=True)
            != _meta_wo(r0.get("meta") or {}, "selfgen", drop_span=True)
            or task.get("evidence_span") is not None
        ):
            rep.add(
                "selfgen.meta_unchanged",
                f"{rid}: meta 가 selfgen·task.evidence_span 밖으로 입력과 다름",
            )
        if r.get("task_name") != r0.get("task_name"):
            rep.add("selfgen.meta_unchanged", f"{rid}: task_name 이 입력과 다름")
        h = SR.prompt_head(r0)
        msgs = r.get("messages") or []
        if (
            h is None
            or _canon(msgs[:-1]) != _canon(h[0])
            or not msgs
            or msgs[-1].get("role") != "assistant"
        ):
            rep.add(
                "selfgen.prompt_head",
                f"{rid}: messages 가 입력의 (system?) + 첫 user + assistant 하나가 아님",
            )
        elif sg.get("original_sha256") != SR.sha(h[1]) or sg.get("truncated_turns") != h[2]:
            rep.add(
                "selfgen.meta_unchanged",
                f"{rid}: selfgen.original_sha256·truncated_turns 가 입력에서 다시 센 값과 다름",
            )
        cids.add(
            (sg.get("model") or {}).get("content_id") if isinstance(sg.get("model"), dict) else None
        )
    if cids and cids != {model_cid}:
        rep.add(
            "selfgen.generator_single",
            f"생성 모델 content_id {sorted(map(str, cids))[:3]} ≠ 부모 model {model_cid}",
        )
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    c = meas.get("respgen.selfgen.counts") or {}
    if not c:
        rep.add("selfgen.ledger_balanced", "measures.json 에 respgen.selfgen.counts 가 없음")
    elif (c.get("in") != n_in or c.get("taken") != len(rows) or c.get("generated") != len(outs)
          or len(rows) != len(outs) + sum((c.get("dropped") or {}).values())):  # fmt: skip
        rep.add(
            "selfgen.ledger_balanced",
            f"입력 {n_in} · 고름 {len(rows)} · 산출 {len(outs)} ≠ measure 장부 {c}",
        )
    # general.lineage — 생산자 검사(qa_ref·context.doc_id ∈ 부모)는 입력이 통과했고 meta 가 그대로(위 selfgen.meta_unchanged)
    if inp.manifest.get("type") != "general_sft_jsonl" or M.verify_dir(inp.dir):
        rep.add(
            "general.lineage",
            "입력이 general_sft_jsonl 완성본이 아님(general.lineage 를 이어받을 수 없음)",
        )
    _lineage(rep, out, inp, "general_sft_jsonl", need_text=need_text)
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def sg_report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(REPORT_CHECKS)
    f = F.common_postcheck(d, RUN.SG_MEASURES)
    try:
        doc = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"report.json 을 읽지 못함: {e}")
        return f + rep.findings()
    files = sorted(rel for rel, _p in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if files != ["dropped.jsonl.zst", "report.json"]:
        rep.add("report.shape", f"내용 파일이 report.json·dropped.jsonl.zst 가 아님: {files}")
    if not isinstance(doc, dict) or sorted(doc) != sorted(SG_REPORT_KEYS):
        rep.add(
            "report.shape",
            f"report.json 키 {sorted(doc) if isinstance(doc, dict) else doc!r} ≠ {sorted(SG_REPORT_KEYS)}",
        )
        return f + rep.findings()
    drops: list[dict[str, Any]] = []
    try:
        for _ln, line in F.read_lines(d / "dropped.jsonl.zst"):
            x = json.loads(line)
            if sorted(x) != ["id", "reason"] or x["reason"] not in K.SG_DROP_REASONS:
                rep.add(
                    "report.shape",
                    f"dropped 줄 꼴이 계약과 다름(글 칸 없음 · 사유 닫힌 목록): {sorted(x)}",
                )
            drops.append(x)
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"dropped.jsonl.zst 를 읽지 못함: {e}")
    try:
        rcid = (T._body(d).get("parents_in_run") or {}).get("selfgen")
        rd = F.find_artifact(out, rcid) if rcid else None
        if rd is None:
            rep.add("report.ledger_matches_records", f"같은 실행의 기록 산출({rcid})을 찾지 못함")
            return f + rep.findings()
        _inp, rows, n_in, _params = _sg_input(rd, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("report.ledger_matches_records", f"기록 산출·입력을 읽지 못함: {e}")
        return f + rep.findings()
    out_ids = [r["id"] for r in F.iter_shards(rd / "records")]
    drop_ids = [x["id"] for x in drops]
    if (
        set(drop_ids) & set(out_ids)
        or len(drop_ids) != len(set(drop_ids))
        or sorted(drop_ids + out_ids) != sorted(r["id"] for r in rows)
    ):
        rep.add(
            "report.ledger_matches_records",
            f"고름 {len(rows)} ≠ 산출 {len(out_ids)} + 빠짐 {len(drop_ids)}(id 집합 대조)",
        )
    want = {"in": n_in, "taken": len(rows), "generated": len(out_ids),
            "dropped": {k: sum(1 for x in drops if x["reason"] == k) for k in K.SG_DROP_REASONS}}  # fmt: skip
    if doc.get("counts") != want:
        rep.add("report.ledger_matches_records", f"counts {doc.get('counts')} ≠ 다시 센 값 {want}")
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def standalone(role: str, d: Path, out: Path | None) -> list[F.Finding]:
    return {"selfrw": srw_records_postcheck, "srw_report": srw_report_postcheck,
            "selfgen": sg_records_postcheck, "sg_report": sg_report_postcheck}[role](d, out)  # fmt: skip
