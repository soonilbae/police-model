# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0912, PLR0915 — 모듈 한 글자 별칭(F·M·K·R·I), 검사 이름마다 갈래가 많은 한 함수(검사 목록을 한눈에)
"""산출 기록 짓기와 종료 검사(postcheck) — docs/tools/respgen.md §9(types.toml sft_rewritten_jsonl·respgen_report).

종료 검사는 **입력 기록을 다시 읽어** 산출을 대조한다(제 산출이 맞다고 믿지 않음): 정답·사용자 턴·답 줄은 입력에서 새로 짓고,
저장한 응답은 같은 검증기로 다시 대조한다. 하류 요구(split.*·record.lineage)는 meta 불변 + id 부분집합 + 입력 산출물의 계보로 보인다
(그 검사들은 meta·id 의 함수라 입력에서 성립하면 부분집합에서도 성립 — 계약 §9 「새 요구 없음」).
"""

from __future__ import annotations

import copy
import json
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from . import _frame as F
from . import consts as K
from . import inputs as I
from . import rewrite as R
from ._vendor import manifest as M

ENUMS = {
    "family": ("norm", "case", "reading", "interpretation", "label", "calc"),
    "form": ("mcq", "open", "polarity", "span", "summary", "cloze", "set", "unanswerable", "date"),
    "context_mode": ("none", "unit", "doc", "embedded"),
}  # types.toml [types.sft_jsonl.enums] 사본(계약 시험이 대조)
META_KEYS = (
    "source",
    "source_doc_id",
    "unit_key",
    "group_id",
    "split",
    "rule_version",
    "qa",
    "task",
    "qa_ref",
    "context",
    "exposure_key",
    "rewrite",
)
REWRITE_KEYS = (
    "applied",
    "model",
    "prompt_ref",
    "user_rule_ref",
    "ans_tail_ref",
    "verifier",
    "original_sha256",
    "engine",
)
RECORD_CHECKS = (
    "layout.records_shards",
    "jsonl.parse_utf8",
    "record.required_fields",
    "record.id_unique",
    "record.order_by_id",
    "text.nfc",
    "messages.roles",
    "task.enums",
    "rewrite.ledger_balanced",
    "rewrite.ids_preserved",
    "rewrite.meta_unchanged",
    "rewrite.answer_line_last",
    "rewrite.reverified",
    "rewrite.user_turn_rule",
    "rewrite.passthrough_bytes",
    "messages.no_think",
    "split.no_registered_units",
    "record.lineage",
    "split.no_registered_docs",
    "split.no_registered_records",
    "split.no_blocklist_hit",
    "respgen.no_absolute_paths",
)
REPORT_CHECKS = ("report.shape", "report.ledger_matches_records", "respgen.no_absolute_paths")
#: 명령 rewrite 산출의 measures.json 이 꼭 가져야 하는 이름 — 판 2 의 열셋 그대로(판 3 이 더한 selfrw·selfgen 이름은 rewrite 에 없어도 됨:
#: 판 2 로 끝난 산출의 단독 재검사가 판 3 코드에서도 통과하게 — [compat] rewrite)
REWRITE_MEASURES = (
    "respgen.counts",
    "respgen.gold_unverifiable",
    "respgen.pass_rate",
    "respgen.low_pass_tasks",
    "respgen.len_tokens",
    "respgen.citation_unverified_rate",
    "respgen.gap",
    "respgen.think_leak",
    "respgen.engine",
    "respgen.sample",
    "respgen.extrapolated_full",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
)
REPORT_KEYS = (
    "source",
    "counts",
    "by_task",
    "gap",
    "citation_unverified_rate",
    "think_leak",
    "engine",
)


# ───────────────────────────── 기록 짓기 ─────────────────────────────


def passthrough(r: Mapping[str, Any]) -> dict[str, Any]:
    """대상 밖 — messages 그대로, meta 에 rewrite{applied: false} 만 더함."""
    out = copy.deepcopy(dict(r))
    out["meta"]["rewrite"] = {"applied": False}
    return out


def applied(
    r: Mapping[str, Any],
    g: R.Gold,
    text: str,
    *,
    model: Mapping[str, Any] | None,
    verifier: Mapping[str, str],
    engine: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """대상·통과 기록. model·engine 이 None 이면 원 응답 유지(rw-keep-1 — 모델이 쓰지 않음): prompt_ref = KEEP_ID, 두 칸 null."""
    keep = model is None
    out = copy.deepcopy(dict(r))
    out["messages"] = [{"role": "user", "content": g.user}, {"role": "assistant", "content": text}]
    out["meta"]["task"]["evidence_span"] = None
    out["meta"]["rewrite"] = {
        "applied": True,
        "model": None if model is None else dict(model),
        "prompt_ref": K.KEEP_ID if keep else K.PROMPT_ID,
        "user_rule_ref": K.USER_RULE_ID,
        "ans_tail_ref": f"{K.ANS_TAIL_ID}.{K.RW_SCOPE_V1[str(r['task_name'])]['tail']}",
        "verifier": dict(verifier),
        "original_sha256": R.sha(str(r["messages"][1]["content"])),
        "engine": None if engine is None else dict(engine),
    }
    return out


# ───────────────────────────── 공통 ─────────────────────────────


class Rep:
    def __init__(self, names: tuple[str, ...]) -> None:
        self.names = names
        self.msgs: dict[str, list[str]] = {}

    def add(self, item: str, msg: str) -> None:
        assert item in self.names, item
        lst = self.msgs.setdefault(item, [])
        if len(lst) < 5:
            lst.append(msg)
        elif len(lst) == 5:
            lst.append("…")

    def findings(self) -> list[F.Finding]:
        return [F.Finding(k, "postcheck_failed", "; ".join(v)) for k, v in self.msgs.items() if v]


def _out_of(d: Path) -> Path:
    return d.parent if d.name.startswith(M.TMP_DIR_PREFIX) else d.parents[2]


def _body(d: Path) -> dict[str, Any]:
    return M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]


def _strings(x: Any) -> Iterator[str]:
    if isinstance(x, str):
        yield x
    elif isinstance(x, Mapping):
        for k, v in x.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def _canon(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _meta_wo(meta: Mapping[str, Any], *, drop_span: bool) -> dict[str, Any]:
    m = copy.deepcopy(dict(meta))
    m.pop("rewrite", None)
    if drop_span and isinstance(m.get("task"), dict):
        m["task"].pop("evidence_span", None)
    return m


def _input_ctx(d: Path, out: Path) -> tuple[F.Input, set[str] | None, dict[str, Any]]:
    body = _body(d)
    params = body["params"]
    ref = params["records"]
    inp = F.load_input(out, "records", ref, expect_type="sft_jsonl", consumer_is_sample=True)
    is_sample_in = M.is_sample_artifact(inp.manifest, inp.dir)
    ids = I.selected_ids(inp, params.get("limit"), int(params.get("seed") or 0), is_sample_in)
    return inp, ids, params


def _lineage_findings(rep: Rep, out: Path, inp: F.Input) -> None:
    """하류 요구 다섯 — 입력 산출물이 그 요구를 지닌 타입(sft_jsonl)의 완성본이고, 계보에 보존 ID·문서 산출물이 있음."""
    bad = M.verify_dir(inp.dir)
    types = {
        t
        for _r, dd in F.parent_dirs(out, inp.manifest)
        if dd
        for t in [(M.read_manifest(dd) or {}).get("type")]
    }
    for name in (
        "split.no_registered_units",
        "split.no_registered_docs",
        "split.no_registered_records",
        "split.no_blocklist_hit",
        "record.lineage",
    ):
        if bad:
            rep.add(name, f"입력 기록 산출물이 manifest 와 다름: {bad[:2]}")
        if inp.manifest.get("type") != "sft_jsonl":
            rep.add(name, f"입력 타입 {inp.manifest.get('type')!r} ≠ sft_jsonl")
    if "id_registry" not in types:
        for name in (
            "split.no_registered_units",
            "split.no_registered_docs",
            "split.no_registered_records",
        ):
            rep.add(name, "입력 기록 산출물의 부모에 id_registry 가 없음(찾지 못함)")
    if "blocklist" not in types:
        rep.add("split.no_blocklist_hit", "입력 기록 산출물의 부모에 blocklist 가 없음(찾지 못함)")
    if not types & {"text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl"}:
        rep.add("record.lineage", "입력 기록 산출물의 부모에 문서 산출물(text_jsonl 계열)이 없음")


# ───────────────────────────── records 종료 검사 ─────────────────────────────


def records_postcheck(d: Path, out: Path | None, *, fresh: bool = False) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else _out_of(d)
    rep = Rep(RECORD_CHECKS)
    f = F.common_postcheck(d, REWRITE_MEASURES)
    # layout
    rdir = d / "records"
    shards = F.shard_paths(rdir)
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
    try:
        inp, ids, params = _input_ctx(d, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("rewrite.ids_preserved", f"입력 기록을 다시 읽지 못함: {e}")
        return f + rep.findings()
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    counts = meas.get("respgen.counts") or {}
    # 산출 읽기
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
    seen: set[str] = set()
    prev = None
    for r in outs:
        rid = r.get("id")
        if not (
            isinstance(rid, str) and rid and isinstance(r.get("task_name"), str) and r["task_name"]
        ):
            rep.add("record.required_fields", f"{rid!r}: id·task_name 이 비지 않은 글이 아님")
        if not isinstance(r.get("messages"), list) or not r["messages"]:
            rep.add("record.required_fields", f"{rid}: messages 가 비지 않은 목록이 아님")
        meta = r.get("meta")
        if not isinstance(meta, dict) or [k for k in META_KEYS if k not in meta]:
            rep.add(
                "record.required_fields",
                f"{rid}: meta 키가 빠짐 {[k for k in META_KEYS if not isinstance(meta, dict) or k not in meta]}",
            )
            continue
        rw = meta.get("rewrite") or {}
        if rw.get("applied") is True:
            miss = [k for k in REWRITE_KEYS if k not in rw]
            if miss or set(rw) - set(REWRITE_KEYS):
                rep.add(
                    "record.required_fields", f"{rid}: meta.rewrite 칸이 계약과 다름(빠짐 {miss})"
                )
        elif rw != {"applied": False}:
            rep.add(
                "record.required_fields",
                f"{rid}: 대상 밖 기록의 meta.rewrite 는 {{applied: false}} 하나여야 함",
            )
        if rid in seen:
            rep.add("record.id_unique", f"{rid}: id 중복")
        seen.add(rid)
        if prev is not None and isinstance(rid, str) and rid <= prev:
            rep.add("record.order_by_id", f"{rid} 가 앞 기록 {prev} 보다 작거나 같음")
        prev = rid if isinstance(rid, str) else prev
        for s in _strings(r):
            if unicodedata.normalize("NFC", s) != s:
                rep.add("text.nfc", f"{rid}: NFC 가 아닌 글")
                break
        msgs = r.get("messages") or []
        roles = [m.get("role") for m in msgs if isinstance(m, dict)]
        ok_roles = (
            len(roles) == len(msgs)
            and roles
            and roles[-1] == "assistant"
            and all(x in ("system", "user", "assistant") for x in roles)
            and "system" not in roles[1:]
            and all(
                a != b
                for a, b in zip(
                    [x for x in roles if x != "system"],
                    [x for x in roles if x != "system"][1:],
                    strict=False,
                )
            )
            and all(isinstance(m.get("content"), str) and m["content"].strip() for m in msgs)
        )
        if not ok_roles:
            rep.add(
                "messages.roles",
                f"{rid}: 턴 꼴이 user·assistant 번갈아·마지막 assistant·내용 있음이 아님({roles})",
            )
        task = meta.get("task") or {}
        ctx = meta.get("context") or {}
        if task.get("family") not in ENUMS["family"] or task.get("form") not in ENUMS["form"]:
            rep.add(
                "task.enums",
                f"{rid}: family·form 이 닫힌 목록 밖({task.get('family')}, {task.get('form')})",
            )
        if meta.get("context") is not None and ctx.get("mode") not in ENUMS["context_mode"]:
            rep.add("task.enums", f"{rid}: context.mode {ctx.get('mode')!r} 가 닫힌 목록 밖")
        span = task.get("evidence_span")
        if span is not None:
            asst = msgs[-1].get("content", "") if msgs else ""
            if not (
                isinstance(span, list) and len(span) == 2 and 0 <= span[0] <= span[1] <= len(asst)
            ):
                rep.add("task.enums", f"{rid}: evidence_span {span} 가 assistant 글 길이 안이 아님")
        for m in msgs:
            if (
                isinstance(m, dict)
                and isinstance(m.get("content"), str)
                and ("<think>" in m["content"] or "</think>" in m["content"])
            ):
                rep.add("messages.no_think", f"{rid}: 생각 구간 표지가 남음")
                break
    # 입력과 대조(입력 id 순으로 같이 걷기)
    by_id = {r.get("id"): r for r in outs if isinstance(r.get("id"), str)}
    ledger: Counter[tuple[str, str]] = Counter()
    n_in = 0
    input_ids: set[str] = set()
    share_tags: dict[str, Any] = {}
    for _k, r0 in I.iter_records(inp):
        if ids is not None and r0["id"] not in ids:
            continue
        n_in += 1
        rid = r0["id"]
        input_ids.add(rid)
        task = str(r0["task_name"])
        share_tags[rid] = r0["meta"]["task"].get("share_tags")
        r = by_id.get(rid)
        scope = R.in_scope_form(r0)
        if r is None:
            ledger[(task, "dropped" if scope else "missing")] += 1
            if not scope:
                rep.add(
                    "rewrite.ledger_balanced",
                    f"{rid}: 대상 밖 기록이 산출에 없음(대상 밖은 그대로 통과)",
                )
            continue
        rw = (r.get("meta") or {}).get("rewrite") or {}
        if rw.get("applied") is True:
            ledger[(task, "rewritten")] += 1
            if not scope:
                rep.add("rewrite.passthrough_bytes", f"{rid}: 대상 밖 꼴인데 다시 썼음")
                continue
            if (
                _meta_wo(r["meta"], drop_span=True) != _meta_wo(r0["meta"], drop_span=True)
                or r["meta"]["task"].get("evidence_span") is not None
            ):
                rep.add(
                    "rewrite.meta_unchanged",
                    f"{rid}: meta 가 rewrite·task.evidence_span 밖으로 입력과 다름(또는 evidence_span 이 null 아님)",
                )
            if r.get("task_name") != r0.get("task_name"):
                rep.add("rewrite.meta_unchanged", f"{rid}: task_name 이 입력과 다름")
            try:
                g = R.gold(r0)
            except (R.GoldError, R.MarkerError) as e:
                rep.add("rewrite.reverified", f"{rid}: 입력에서 정답을 다시 짓지 못함 — {e}")
                continue
            msgs = r.get("messages") or []
            if len(msgs) != 2:
                continue
            user, asst = msgs[0].get("content", ""), msgs[1].get("content", "")
            if user != g.user:
                rep.add("rewrite.user_turn_rule", f"{rid}: 새 사용자 턴이 rw-user-1 재계산과 다름")
            if asst.split("\n")[-1] != g.line:
                rep.add(
                    "rewrite.answer_line_last",
                    f"{rid}: 마지막 줄 {asst.splitlines()[-1:]!r} ≠ 정규 꼴 {g.line!r}",
                )
            if not R.verify(g, asst).match:
                rep.add(
                    "rewrite.reverified", f"{rid}: 저장한 응답이 검증기 {g.verifier} 에서 불일치"
                )
            # rw-evidence-1(D2-0654 ①) — 채택과 같은 함수로 저장한 응답을 다시 봄
            if task in K.EVIDENCE_RULE_TASKS and not R.evidence_supported(asst, str(g.expected)):
                rep.add(
                    "rewrite.reverified",
                    f"{rid}: 근거에 빈칸 표지가 남았거나 답 글이 없음({K.EVIDENCE_RULE_ID})",
                )
            # rw-keep-1(D2-0654 ③) — 원 응답 유지 과제는 모델 없이 마지막 줄만 맞춘 글과 바이트 같음, 다른 과제는 그 표지를 쓰지 않음
            is_keep = rw.get("prompt_ref") == K.KEEP_ID
            if task in K.KEEP_TASKS_V1:
                kv = R.keep(r0, g)
                if not is_keep or rw.get("model") is not None or rw.get("engine") is not None:
                    rep.add(
                        "rewrite.passthrough_bytes",
                        f"{rid}: 원 응답 유지 과제인데 meta.rewrite 가 {K.KEEP_ID}(model·engine null)가 아님",
                    )
                elif not kv.ok or asst != kv.text:
                    rep.add(
                        "rewrite.passthrough_bytes",
                        f"{rid}: 원 응답 유지 과제의 응답이 원 응답(마지막 줄만 정규 꼴)과 다름({K.KEEP_ID})",
                    )
            elif (
                is_keep
                or not isinstance(rw.get("model"), dict)
                or not isinstance(rw.get("engine"), dict)
            ):
                rep.add(
                    "rewrite.meta_unchanged",
                    f"{rid}: 재작성 기록의 meta.rewrite 에 model·engine 이 없거나 prompt_ref 가 {K.KEEP_ID}",
                )
            if rw.get("original_sha256") != R.sha(str(r0["messages"][1]["content"])):
                rep.add(
                    "rewrite.meta_unchanged", f"{rid}: rewrite.original_sha256 이 원 응답과 다름"
                )
        else:
            ledger[(task, "passed_through")] += 1
            if scope:
                rep.add(
                    "rewrite.passthrough_bytes",
                    f"{rid}: 대상 꼴인데 그대로 통과(대상은 다시 쓰거나 빼야 함)",
                )
            if _canon(r.get("messages")) != _canon(r0.get("messages")):
                rep.add(
                    "rewrite.passthrough_bytes", f"{rid}: 대상 밖 기록의 messages 가 입력과 다름"
                )
            if _meta_wo(r.get("meta") or {}, drop_span=False) != _meta_wo(
                r0["meta"], drop_span=False
            ):
                rep.add("rewrite.meta_unchanged", f"{rid}: 대상 밖 기록의 meta 가 입력과 다름")
    extra = sorted(set(by_id) - input_ids)
    if extra:
        rep.add(
            "rewrite.ids_preserved",
            f"입력(표본이면 고른 기록)에 없는 id {len(extra)}건: {extra[:3]}",
        )
    # 장부 — 입력 = 통과 + 대상 밖 + 대상 실패(과제별), measure 와 같음
    if counts:
        tot_drop = sum((counts.get("dropped") or {}).values())
        if (
            counts.get("in") != n_in
            or n_in != counts.get("rewritten", -1) + counts.get("passed_through", -1) + tot_drop
        ):
            rep.add(
                "rewrite.ledger_balanced",
                f"입력 {n_in} ≠ measure 장부 {counts.get('in')} = 통과 {counts.get('rewritten')} + 대상 밖 {counts.get('passed_through')} + 대상 실패 {tot_drop}",
            )
        if counts.get("rewritten") != sum(
            v for (t, k), v in ledger.items() if k == "rewritten"
        ) or counts.get("passed_through") != sum(
            v for (t, k), v in ledger.items() if k == "passed_through"
        ):
            rep.add("rewrite.ledger_balanced", "measure 의 통과·대상 밖 수가 산출 기록과 다름")
        for task, bt in (counts.get("by_task") or {}).items():
            got_rw, got_drop = ledger[(task, "rewritten")], ledger[(task, "dropped")]
            if (
                bt.get("rewritten") != got_rw
                or sum((bt.get("dropped") or {}).values()) != got_drop
                or bt.get("in_scope") != got_rw + got_drop
            ):
                rep.add(
                    "rewrite.ledger_balanced",
                    f"과제 {task}: measure {bt} ≠ 산출 통과 {got_rw} · 빠짐 {got_drop}",
                )
    else:
        rep.add("rewrite.ledger_balanced", "measures.json 에 respgen.counts 가 없음")
    for r in outs:
        rid = r.get("id")
        if (
            rid in share_tags
            and (r.get("meta") or {}).get("task", {}).get("share_tags") != share_tags[rid]
        ):
            rep.add("task.enums", f"{rid}: share_tags 가 입력과 다름")
    _lineage_findings(rep, out, inp)
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


# ───────────────────────────── report 종료 검사 ─────────────────────────────


def report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else _out_of(d)
    rep = Rep(REPORT_CHECKS)
    f = F.common_postcheck(d, REWRITE_MEASURES)
    try:
        doc = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"report.json 을 읽지 못함: {e}")
        return f + rep.findings()
    files = sorted(rel for rel, _p in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if files != ["dropped.jsonl.zst", "report.json"]:
        rep.add("report.shape", f"내용 파일이 report.json·dropped.jsonl.zst 가 아님: {files}")
    if not isinstance(doc, dict) or sorted(doc) != sorted(REPORT_KEYS):
        rep.add(
            "report.shape",
            f"report.json 키 {sorted(doc) if isinstance(doc, dict) else doc!r} ≠ {sorted(REPORT_KEYS)}",
        )
        return f + rep.findings()
    c = doc["counts"]
    if (
        not isinstance(c, dict)
        or sorted(c) != ["dropped", "in", "in_scope", "passed_through", "rewritten"]
        or sorted(c.get("dropped") or {}) != sorted(K.DROP_REASONS)
    ):
        rep.add("report.shape", f"counts 꼴이 계약과 다름: {c}")
    for t, bt in (doc["by_task"] or {}).items():
        if sorted(bt) != ["in_scope", "len_tokens", "pass_rate", "passed"]:
            rep.add("report.shape", f"by_task.{t} 칸이 계약과 다름: {sorted(bt)}")
    if not isinstance(doc["gap"], dict) or sorted(doc["gap"]) != ["nll_new", "nll_old", "sample_n"]:
        rep.add("report.shape", f"gap 꼴이 계약과 다름: {doc['gap']}")
    drops: list[dict[str, Any]] = []
    try:
        for _ln, line in F.read_lines(d / "dropped.jsonl.zst"):
            x = json.loads(line)
            if sorted(x) != ["id", "reason", "task_name"] or x["reason"] not in K.DROP_REASONS:
                rep.add(
                    "report.shape",
                    f"dropped 줄 꼴이 계약과 다름(글 칸 없음 · 사유 닫힌 목록): {sorted(x)}",
                )
            drops.append(x)
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"dropped.jsonl.zst 를 읽지 못함: {e}")
    # 장부 — 같은 실행의 records 산출과 입력
    try:
        body = _body(d)
        rcid = (body.get("parents_in_run") or {}).get("rewritten")
        rd = F.find_artifact(out, rcid) if rcid else None
        if rd is None:
            rep.add(
                "report.ledger_matches_records", f"같은 실행의 records 산출({rcid})을 찾지 못함"
            )
            return f + rep.findings()
        inp, ids, _params = _input_ctx(rd, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("report.ledger_matches_records", f"records 산출·입력을 읽지 못함: {e}")
        return f + rep.findings()
    out_ids: dict[str, bool] = {}
    for r in F.iter_shards(rd / "records"):
        out_ids[r["id"]] = bool(((r.get("meta") or {}).get("rewrite") or {}).get("applied"))
    in_ids = [r["id"] for _k, r in I.iter_records(inp) if ids is None or r["id"] in ids]
    drop_ids = [x["id"] for x in drops]
    if set(drop_ids) & set(out_ids):
        rep.add("report.ledger_matches_records", "빠진 기록 id 가 산출 기록에도 있음")
    if sorted(set(drop_ids) | set(out_ids)) != sorted(in_ids) or len(drop_ids) != len(
        set(drop_ids)
    ):
        rep.add(
            "report.ledger_matches_records",
            f"입력 {len(in_ids)} ≠ 산출 {len(out_ids)} + 빠짐 {len(drop_ids)}(id 집합 대조)",
        )
    want = {
        "in": len(in_ids),
        "rewritten": sum(out_ids.values()),
        "passed_through": sum(1 for v in out_ids.values() if not v),
        "in_scope": sum(out_ids.values()) + len(drop_ids),
        "dropped": {k: sum(1 for x in drops if x["reason"] == k) for k in K.DROP_REASONS},
    }
    if isinstance(c, dict) and c != want:
        rep.add("report.ledger_matches_records", f"counts {c} ≠ 다시 센 값 {want}")
    per_drop = Counter(x["task_name"] for x in drops)
    per_rw: Counter[str] = Counter()
    for r in F.iter_shards(rd / "records"):
        if ((r.get("meta") or {}).get("rewrite") or {}).get("applied"):
            per_rw[str(r["task_name"])] += 1
    for t, bt in (doc["by_task"] or {}).items():
        if bt.get("passed") != per_rw[t] or bt.get("in_scope") != per_rw[t] + per_drop[t]:
            rep.add(
                "report.ledger_matches_records",
                f"by_task.{t} {bt} ≠ 통과 {per_rw[t]} · 빠짐 {per_drop[t]}",
            )
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def standalone(d: Path, out: Path | None) -> list[F.Finding]:
    """개발 명령 postcheck — 산출물의 role 로 갈래(판 3 — selfrw·srw_report·selfgen·sg_report 는 selfchecks)."""
    role = _body(d).get("role")
    if role == "rewritten":
        return records_postcheck(d, out)
    if role == "report":
        return report_postcheck(d, out)
    from . import selfchecks as SC  # noqa: PLC0415 — 순환 import 피함(selfchecks 가 이 모듈의 공용 함수를 씀)

    if role == "qgen":  # 판 5 — types qgen_candidates(§35.14)
        from . import qgrun as QG  # noqa: PLC0415

        return QG.postcheck_dir(Path(d), out)
    if role in (
        "qverify",
        "qv_report",
        "qg_report",
    ):  # 판 5 R-qg2 — types qgen_verified_jsonl · qgen_report(§35.14)
        from . import qvrun as QVR  # noqa: PLC0415

        return (
            QVR.postcheck_dir(Path(d), out)
            if role == "qverify"
            else QVR.report_postcheck(Path(d), out)
        )
    if role in ("qanswer", "qa_report"):  # 판 5 R-qg3 — types qgen_sft_jsonl · qgen_report(§35.14)
        from . import qarun as QAR  # noqa: PLC0415

        return (
            QAR.postcheck_dir(Path(d), out)
            if role == "qanswer"
            else QAR.report_postcheck(Path(d), out)
        )
    if role == "qg_tally":  # §35.35 ⑥ 5(R-qg-mass-b) — types qgen_tally
        from . import qgtally as QGT  # noqa: PLC0415

        return QGT.postcheck_dir(Path(d), out)
    if role == "insp_tally":  # 판 3 §35.36 ⑧ 3(R-qv3) — types qgen_insp_tally
        from . import insptally as TALLY  # noqa: PLC0415

        return TALLY.postcheck_dir(Path(d), out)
    if role in ("insp_sheet", "inspection"):  # 판 5 §35.26(R-qg-insp) — types qgen_inspect_sheet · qgen_inspection
        from . import insprun as INSP  # noqa: PLC0415

        return (
            INSP.sheet_postcheck_dir(Path(d), out)
            if role == "insp_sheet"
            else INSP.inspection_postcheck_dir(Path(d), out)
        )

    if role in SC.ROLES:
        return SC.standalone(role, d, out)
    return [F.Finding("artifact.resolved_config", "postcheck_failed", f"모르는 산출 역할 {role!r}")]
