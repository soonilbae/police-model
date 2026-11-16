# SPDX-License-Identifier: Apache-2.0
"""판 1.1 이 types.toml 에 새로 둔 검사 이름의 구현(계약 §4.1 — 구현 회차 1 (가)).

옛 이름(layout·jsonl·record·text·messages.roles·split.no_registered_units·record.lineage 등)은 derive·pbench 의 공유 사본
`typechecks.py`(봉인 단계 도구 — 고치지 않음)가 맡고, 회차 2 에서 그 사본을 이 도구에 바이트 그대로 들인다.
여기 있는 것: task.enums · messages.prompt_roles · reward.fields · reward.gold_passes · reward.verifier_in_bundle ·
pair.roles · pair.distinct · pair.enums · split.no_registered_docs · split.no_registered_records · verifier.header · verifier.probes_all_pass.
닫힌 목록 값은 types.toml 의 [types.<T>.enums] 사본(도구는 실행 때 spine 의 타입 사전을 읽지 않음 — 단위 시험이 정본과 대조).
함수는 모두 「문제 문장 목록」을 돌려준다(빈 목록 = 통과). 레코드는 이미 읽은 dict 목록.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

#: [types.sft_jsonl.enums] 사본
SFT_ENUMS: Mapping[str, tuple[str, ...]] = {
    "family": ("norm", "case", "reading", "interpretation", "label", "calc"),
    "form": ("mcq", "open", "polarity", "span", "summary", "cloze", "set", "unanswerable", "date"),
    "context_mode": ("none", "unit", "doc", "embedded"),
}
#: [types.preference_jsonl.enums] 사본
PAIR_KINDS = ("abstain_preferred", "answer_preferred")
PROBE_KINDS = ("correct", "wrong", "boundary", "adversarial")
PROBE_MIN_PER_KIND = 10
ROLES = ("system", "user", "assistant")
_REF = re.compile(r"^[a-z][a-z0-9-]*-\d+$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_VF = re.compile(r"^vf-\d+$")
_WS = re.compile(r"\s+")
BUNDLE_KEYS = ("aliases", "probes", "tree_digest", "verifiers", "verify_version")
VERIFIER_KEYS = ("answer_format", "deps", "family", "ref", "sha256")


def _content_ok(m: Any) -> bool:
    return (
        isinstance(m, Mapping)
        and m.get("role") in ROLES
        and isinstance(m.get("content"), str)
        and bool(m["content"].strip())
    )


# ───────────────────────────── sft_jsonl ─────────────────────────────


def task_enums(rows: Iterable[Mapping[str, Any]], share_names: Sequence[str]) -> list[str]:
    """task.enums — family·form·context.mode 가 닫힌 목록 안, share_tags ⊆ 몫 이름 목록, evidence_span 이 assistant 글 안."""
    out: list[str] = []
    for r in rows:
        rid = r.get("id")
        meta = r.get("meta") or {}
        task = meta.get("task") or {}
        for k in ("family", "form"):
            if task.get(k) not in SFT_ENUMS[k]:
                out.append(f"{rid}: task.{k} = {task.get(k)!r} 가 닫힌 목록 밖")
        ctx = meta.get("context")
        if ctx is not None and (
            not isinstance(ctx, Mapping) or ctx.get("mode") not in SFT_ENUMS["context_mode"]
        ):
            out.append(f"{rid}: context.mode 가 닫힌 목록 밖")
        tags = task.get("share_tags")
        if not isinstance(tags, list) or set(tags) - set(share_names):
            out.append(f"{rid}: share_tags {tags!r} ⊄ 몫 이름 목록 {list(share_names)}")
        span = task.get("evidence_span")
        if span is not None:
            msgs = r.get("messages") or []
            last = msgs[-1].get("content", "") if msgs and isinstance(msgs[-1], Mapping) else ""
            if not (
                isinstance(span, list)
                and len(span) == 2
                and all(type(x) is int for x in span)
                and 0 <= span[0] < span[1] <= len(last)
            ):
                out.append(f"{rid}: evidence_span {span!r} 가 assistant 글({len(last)}자) 밖")
    return out


# ───────────────────────────── rl_tasks ─────────────────────────────


def prompt_roles(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """messages.prompt_roles — role ∈ {system, user, assistant}, system 은 맨 앞만, 마지막이 user, content 비지 않음."""
    out: list[str] = []
    for r in rows:
        msgs = r.get("messages")
        rid = r.get("id")
        if not isinstance(msgs, list) or not msgs:
            out.append(f"{rid}: messages 가 비지 않은 목록이 아님")
            continue
        if not all(_content_ok(m) for m in msgs):
            out.append(f"{rid}: role·content 꼴이 틀린 턴이 있음")
            continue
        if any(m["role"] == "system" for m in msgs[1:]):
            out.append(f"{rid}: system 턴이 맨 앞이 아닌 자리에 있음")
        if msgs[-1]["role"] != "user":
            out.append(f"{rid}: 마지막 턴이 user 가 아님")
    return out


def reward_fields(rows: Iterable[Mapping[str, Any]], alias_names: Sequence[str]) -> list[str]:
    """reward.fields — verifier_ref 꼴 「<이름>-<정수>」, sha 64 자리, family 가 별칭표 이름, expected 비지 않음."""
    out: list[str] = []
    for r in rows:
        rid = r.get("id")
        rw = (r.get("meta") or {}).get("reward")
        if not isinstance(rw, Mapping):
            out.append(f"{rid}: meta.reward 가 없음")
            continue
        if not isinstance(rw.get("verifier_ref"), str) or not _REF.match(rw["verifier_ref"]):
            out.append(f"{rid}: verifier_ref {rw.get('verifier_ref')!r} 꼴이 틀림")
        if not isinstance(rw.get("verifier_sha256"), str) or not _SHA.match(rw["verifier_sha256"]):
            out.append(f"{rid}: verifier_sha256 이 64 자리 sha 가 아님")
        if rw.get("family") not in alias_names:
            out.append(f"{rid}: reward.family {rw.get('family')!r} 가 별칭표 이름이 아님")
        if rw.get("expected") in (None, "", [], {}):
            out.append(f"{rid}: reward.expected 가 빔")
        if not isinstance(rw.get("args"), Mapping):
            out.append(f"{rid}: reward.args 가 객체가 아님")
    return out


def verifier_in_bundle(rows: Iterable[Mapping[str, Any]], bundle: Mapping[str, Any]) -> list[str]:
    """reward.verifier_in_bundle — (verifier_ref, verifier_sha256) 가 부모 검증기 묶음에 있음."""
    have = {(v.get("ref"), v.get("sha256")) for v in bundle.get("verifiers") or []}
    out = []
    for r in rows:
        rw = (r.get("meta") or {}).get("reward") or {}
        if (rw.get("verifier_ref"), rw.get("verifier_sha256")) not in have:
            out.append(f"{r.get('id')}: ({rw.get('verifier_ref')}, sha) 가 묶음에 없음")
    return out


def gold_passes(rows: Iterable[Mapping[str, Any]], registry: Mapping[str, Any]) -> list[str]:
    """reward.gold_passes — expected 를 그 검증기의 정답 꼴로 렌더한 글이 match = true."""
    out = []
    for r in rows:
        rw = (r.get("meta") or {}).get("reward") or {}
        info = registry.get(rw.get("verifier_ref"))
        if info is None or info.gold is None:
            out.append(f"{r.get('id')}: 검증기 {rw.get('verifier_ref')!r} 에 정답 렌더가 없음")
            continue
        args = rw.get("args") or {}
        try:
            res = info.fn(info.gold(rw.get("expected"), args), rw.get("expected"), args)
        except Exception as e:  # noqa: BLE001 — 검증기 예외는 그 레코드의 실패로
            out.append(f"{r.get('id')}: 정답 렌더 검증 중 예외 {type(e).__name__}: {e}")
            continue
        if not res.match:
            out.append(f"{r.get('id')}: 정답 렌더가 검증기 {rw.get('verifier_ref')} 에서 불일치")
    return out


# ───────────────────────────── preference_jsonl ─────────────────────────────


def pair_roles(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """pair.roles — prompt 는 마지막이 user, chosen·rejected 는 assistant 한 턴, content 비지 않음."""
    out = []
    for r in rows:
        rid = r.get("id")
        prompt = r.get("prompt")
        if not isinstance(prompt, list) or not prompt or not all(_content_ok(m) for m in prompt):
            out.append(f"{rid}: prompt 꼴이 틀림")
        elif prompt[-1]["role"] != "user":
            out.append(f"{rid}: prompt 마지막 턴이 user 가 아님")
        for k in ("chosen", "rejected"):
            v = r.get(k)
            if not (
                isinstance(v, list)
                and len(v) == 1
                and _content_ok(v[0])
                and v[0]["role"] == "assistant"
            ):
                out.append(f"{rid}: {k} 가 assistant 한 턴이 아님")
    return out


def _fold(s: str) -> str:
    return _WS.sub(" ", unicodedata.normalize("NFC", s)).strip()


def pair_distinct(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """pair.distinct — chosen 글 ≠ rejected 글(NFC·공백 접기 뒤)."""
    out = []
    for r in rows:
        try:
            a, b = r["chosen"][0]["content"], r["rejected"][0]["content"]
        except (KeyError, IndexError, TypeError):
            out.append(f"{r.get('id')}: chosen·rejected 를 읽지 못함")
            continue
        if _fold(a) == _fold(b):
            out.append(f"{r.get('id')}: chosen 과 rejected 글이 같음")
    return out


def pair_enums(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """pair.enums — meta.pair.kind ∈ 닫힌 목록, chosen_from·rejected_from 비지 않은 글."""
    out = []
    for r in rows:
        pair = (r.get("meta") or {}).get("pair") or {}
        if pair.get("kind") not in PAIR_KINDS:
            out.append(f"{r.get('id')}: pair.kind {pair.get('kind')!r} 가 닫힌 목록 밖")
        for k in ("chosen_from", "rejected_from"):
            if not isinstance(pair.get(k), str) or not pair[k]:
                out.append(f"{r.get('id')}: pair.{k} 가 빔")
    return out


# ───────────────────────────── 보존 대조(sft·rl·pref 공통 요구) ─────────────────────────────


def no_registered_docs(
    rows: Iterable[Mapping[str, Any]], units: Iterable[Mapping[str, Any]]
) -> list[str]:
    """split.no_registered_docs — 항목 열쇠가 빈(null·빈 글) 단위(정책 무관)·exclude_doc 단위의 doc_id 를 source_doc_id 로 가진 레코드가 없음."""
    docs = {
        u.get("doc_id")
        for u in units
        if not u.get("item_key") or u.get("train_policy") == "exclude_doc"
    }
    return [
        f"{r.get('id')}: source_doc_id {(r.get('meta') or {}).get('source_doc_id')!r} 가 문서째 보존 단위"
        for r in rows
        if (r.get("meta") or {}).get("source_doc_id") in docs
    ]


def no_registered_records(
    rows: Iterable[Mapping[str, Any]], units: Iterable[Mapping[str, Any]]
) -> list[str]:
    """split.no_registered_records — qa_ref.qa_id 가 kind = record 단위의 doc_id(= 기록 id)에 없음."""
    recs = {u.get("doc_id") for u in units if u.get("kind") == "record"}
    out = []
    for r in rows:
        ref = (r.get("meta") or {}).get("qa_ref")
        if isinstance(ref, Mapping) and ref.get("qa_id") in recs:
            out.append(f"{r.get('id')}: qa_ref.qa_id {ref.get('qa_id')!r} 가 기록 단위 보존")
    return out


# ───────────────────────────── verifier ─────────────────────────────


def verifier_header(doc: Any) -> list[str]:
    """verifier.header — verifiers.json 의 키·꼴(계약 §4.1)."""
    if not isinstance(doc, Mapping):
        return ["verifiers.json 이 객체가 아님"]
    out: list[str] = []
    if tuple(sorted(doc)) != BUNDLE_KEYS:
        out.append(f"최상위 키 {sorted(doc)} ≠ {list(BUNDLE_KEYS)}")
    if not isinstance(doc.get("verify_version"), str) or not _VF.match(doc["verify_version"]):
        out.append(f"verify_version {doc.get('verify_version')!r} 이 vf-<정수> 꼴이 아님")
    if not isinstance(doc.get("tree_digest"), str) or not _SHA.match(doc["tree_digest"]):
        out.append("tree_digest 가 64 자리 sha 가 아님")
    vs = doc.get("verifiers")
    if not isinstance(vs, list) or not vs:
        return [*out, "verifiers 가 비지 않은 목록이 아님"]
    refs: list[str] = []
    fams: dict[str, Any] = {}
    for i, v in enumerate(vs):
        if not isinstance(v, Mapping) or tuple(sorted(v)) != VERIFIER_KEYS:
            out.append(f"verifiers[{i}] 키가 {list(VERIFIER_KEYS)} 가 아님")
            continue
        if not isinstance(v["ref"], str) or not _REF.match(v["ref"]):
            out.append(f"verifiers[{i}].ref {v['ref']!r} 꼴이 틀림")
        if not isinstance(v["sha256"], str) or not _SHA.match(v["sha256"]):
            out.append(f"verifiers[{i}].sha256 이 64 자리 sha 가 아님")
        if not isinstance(v["deps"], list) or not all(isinstance(x, str) for x in v["deps"]):
            out.append(f"verifiers[{i}].deps 가 글 목록이 아님")
        if v["family"] is not None and not isinstance(v["family"], str):
            out.append(f"verifiers[{i}].family 가 글·null 이 아님")
        if not isinstance(v["answer_format"], str):
            out.append(f"verifiers[{i}].answer_format 이 글이 아님")
        refs.append(str(v["ref"]))
        fams[str(v["ref"])] = v["family"]
    if refs != sorted(refs) or len(set(refs)) != len(refs):
        out.append("verifiers 가 ref 오름차순·유일이 아님")
    al = doc.get("aliases")
    if not isinstance(al, Mapping):
        out.append("aliases 가 객체가 아님")
    else:
        for name, xs in al.items():
            if not isinstance(xs, list) or not xs:
                out.append(f"aliases[{name}] 가 비지 않은 목록이 아님")
                continue
            for x in xs:
                if x not in fams:
                    out.append(f"aliases[{name}] 의 {x!r} 가 verifiers 에 없음")
                elif fams[x] != name:
                    out.append(f"aliases[{name}] 의 {x!r} family = {fams[x]!r} 가 갈래 이름과 다름")
        for ref, fam in fams.items():
            if fam is not None and ref not in (al.get(fam) or []):
                out.append(f"{ref} 의 family {fam!r} 별칭표에 그 검증기가 없음")
    pr = doc.get("probes")
    if not isinstance(pr, Mapping) or set(pr) != set(refs):
        out.append("probes 의 키가 verifiers 의 ref 집합과 다름")
    else:
        for ref, p in pr.items():
            bk = p.get("by_kind") if isinstance(p, Mapping) else None
            if not isinstance(bk, Mapping) or tuple(sorted(bk)) != tuple(sorted(PROBE_KINDS)):
                out.append(f"probes[{ref}].by_kind 키가 {list(PROBE_KINDS)} 가 아님")
                continue
            ok = all(
                isinstance(c, Mapping)
                and type(c.get("n")) is int
                and type(c.get("pass")) is int
                and 0 <= c["pass"] <= c["n"]
                for c in bk.values()
            )
            if not ok or p.get("n") != sum(c["n"] for c in bk.values()):
                out.append(f"probes[{ref}] 의 n·pass 꼴이 틀리거나 갈래 합 ≠ n")
    return out


def probes_all_pass(doc: Mapping[str, Any]) -> list[str]:
    """verifier.probes_all_pass — 모든 검증기의 사전 검증 셋: 갈래마다 최소 개수 이상이고 통과율 = 1."""
    out = []
    for ref, p in sorted((doc.get("probes") or {}).items()):
        for k in PROBE_KINDS:
            c = ((p or {}).get("by_kind") or {}).get(k) or {}
            if not isinstance(c.get("n"), int) or c["n"] < PROBE_MIN_PER_KIND:
                out.append(f"{ref}.{k}: {c.get('n')} 개 < 최소 {PROBE_MIN_PER_KIND}")
            elif c.get("pass") != c["n"]:
                out.append(f"{ref}.{k}: 통과 {c.get('pass')}/{c['n']}")
    if not doc.get("probes"):
        out.append("probes 가 빔")
    return out


# ───────────────────────────── 구현 회차 2 — 레코드 칸·차단목록 대조 ─────────────────────────────

#: sft_jsonl·rl_tasks 의 meta 칸(types.toml record 꼴 — training_jsonl 의 META_KEYS 에 더해)
EXTRA_META = ("task", "qa_ref", "context", "exposure_key")


def extra_meta_problems(rows: Iterable[Mapping[str, Any]], *, rl: bool) -> list[str]:
    """record.required_fields 의 판 1.1 덧붙임 — meta.task·qa_ref·context·exposure_key(강화학습은 task.chance·reward 도)."""
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        rid = r.get("id")
        miss = [k for k in EXTRA_META if k not in meta]
        if rl and "reward" not in meta:
            miss.append("reward")
        if miss:
            out.append(f"{rid}: meta 에 {miss} 가 없음")
            continue
        task = meta["task"]
        if not isinstance(task, Mapping) or not {"family", "form", "share_tags"} <= set(task):
            out.append(f"{rid}: meta.task 에 family·form·share_tags 가 없음")
        elif rl and not isinstance(task.get("chance"), int | float):
            out.append(f"{rid}: meta.task.chance 가 수가 아님")
        if not isinstance(meta["exposure_key"], str) or not meta["exposure_key"]:
            out.append(f"{rid}: exposure_key 가 빔")
        ctx = meta["context"]
        if ctx is not None and (
            not isinstance(ctx, Mapping) or not {"doc_id", "mode", "chars"} <= set(ctx)
        ):
            out.append(f"{rid}: context 꼴이 {{doc_id, mode, chars}} 가 아님")
    return out


def no_blocklist_hit(
    rows: Iterable[Mapping[str, Any]],
    derived_keys: set[str],
    held_ids: Any,
    keys_of: Any,
) -> list[str]:
    """split.no_blocklist_hit — meta.qa 의 norm-1 열쇠가 차단목록 파생 층에 없음, (source_doc_id, unit_key) 가 id 층에 없음.
    held_ids = boundary.HeldView(차단목록 id 층), keys_of = (질문, 정답, 제목) → 열쇠 목록(nearhash.derived_keys)."""
    out = []
    for r in rows:
        meta = r.get("meta") or {}
        qa = meta.get("qa") or {}
        rid = r.get("id")
        keys = keys_of(str(qa.get("question", "")), str(qa.get("answer", "")), qa.get("title"))
        if any(k in derived_keys for k in keys):
            out.append(f"{rid}: meta.qa 의 norm-1 열쇠가 차단목록 파생 층에 있음")
        elif held_ids.unit_held(str(meta.get("source_doc_id")), meta.get("unit_key")):
            out.append(f"{rid}: (source_doc_id, unit_key) 가 차단목록 id 층에 있음")
    return out


def chance_below(
    rows: Iterable[Mapping[str, Any]], limit: float, by_task: Mapping[str, Any] | None
) -> list[str]:
    """trainset.chance_below — 모든 강화학습 과제의 task.chance < limit 이고 measure trainset.chance 의 그 과제 값과 같음."""
    out = []
    for r in rows:
        ch = ((r.get("meta") or {}).get("task") or {}).get("chance")
        t = r.get("task_name")
        if not isinstance(ch, int | float) or ch >= limit:
            out.append(f"{r.get('id')}: task.chance {ch!r} ≥ 문턱 {limit}")
        elif by_task is None or by_task.get(t) != ch:
            got = None if by_task is None else by_task.get(t)
            out.append(f"{r.get('id')}: task.chance {ch} ≠ measure trainset.chance[{t}] {got!r}")
    return out


def calc_prompt_unique(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """trainset.calc_prompt_unique — 규칙 계산 과제(deadline_calc)의 사용자 턴 글이 서로 다름(같은 프롬프트 0 쌍)."""
    seen: dict[str, str] = {}
    out = []
    for r in rows:
        if r.get("task_name") != "deadline_calc":
            continue
        u = str(((r.get("messages") or [{}])[0] or {}).get("content", ""))
        if u in seen:
            out.append(f"{r.get('id')}: 프롬프트가 {seen[u]} 와 같음")
        else:
            seen[u] = str(r.get("id"))
    return out
