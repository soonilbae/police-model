# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(H·D·VN·V)
"""떼어 둔 몫 평가 묶음 `held_suite` 짓기 — 순수 함수(docs/tools/eval.md §21.3 · §20.3~20.4).

구현 회차 H1 의 과제 셋 — `case`(실제 사건 적용, 규칙 `rc-1`) · `law_basis`(법령 근거 찾기, `hs-law-1`) · `prec_articles`(판례 참조조문 — H2 에서 `hs-prec-2`) ·
H2 의 셋 — `issue`·`grounding`(`heldissue`)·`deadline`(`heldcalc`)은 짓기를 따로 두고 여기서 공용 표본·셈·경계 검사를 씀. 재료는 이미 학습에서 빠진 몫만(보존 목록 판 고정) — 새로 떼지 않는다.
판정자는 원천이 적어 둔 칸(형사 여부·정답·구간). 표본은 층 순서대로, 층 안은 sha256(`held:<과제>:<seed>:<문항 id>`) 오름차순.
원천 칸 읽기·법령 색인·노출 표시·구간·열쇠 함수는 trainset 의 기계 사본(`heldsrc`·`heldsrc_doc`)과 검증기 정본 사본(`_vendor/pmodel_verify`).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import grounding as G
from . import heldsrc as H
from . import heldsrc_doc as D
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import norms as VN
from ._vendor.pmodel_verify.exact import NORMS as EXACT_NORMS
from .runtime import Fail

TASKS_ALL = ("case", "law_basis", "issue", "grounding", "prec_articles", "deadline")
TASKS_IMPLEMENTED = TASKS_ALL
RULES_DIR = Path(__file__).resolve().parent / "rules"
RULE_FILES = {
    "case": "held_case.json",
    "law_basis": "held_law_basis.json",
    "prec_articles": "held_prec_articles.json",
    "issue": "held_issue.json",
    "grounding": "held_grounding.json",
    "deadline": "held_deadline.json",
}
#: 과제 → (필수 역할, 허용 역할) — precheck inputs.task_roles. 표 밖 역할이 오거나 필수가 없으면 input_invalid
TASK_ROLES: Mapping[str, tuple[frozenset[str], frozenset[str]]] = {
    "case": (frozenset({"registry", "case_qa"}), frozenset({"registry", "case_qa"})),
    "law_basis": (
        frozenset({"registry", "law_qa", "law_train", "statute"}),
        frozenset({"registry", "law_qa", "law_train", "statute"}),
    ),
    "prec_articles": (frozenset({"registry", "prec"}), frozenset({"registry", "prec"})),
    "issue": (
        frozenset({"registry", "issue_qa", "passage"}),
        frozenset({"registry", "issue_qa", "passage"}),
    ),
    "grounding": (
        frozenset({"registry", "issue_qa", "passage", "exclude_suite"}),
        frozenset({"registry", "issue_qa", "passage", "exclude_suite"}),
    ),
    "deadline": (
        frozenset({"statute", "calc_sft", "calc_rl", "calc_sheet"}),
        frozenset({"statute", "calc_sft", "calc_rl", "calc_sheet"}),
    ),
}
#: heldsuite 의 입력 역할(파라미터 이름 = 역할 이름) → 받는 타입
ROLE_TYPES = {
    "registry": "id_registry",
    "case_qa": "qa_jsonl",
    "law_qa": "qa_jsonl",
    "law_train": "sft_jsonl",
    "statute": "clean_text_jsonl",
    "prec": "clean_text_jsonl",
    "issue_qa": "qa_jsonl",
    "passage": "clean_text_jsonl",
    "exclude_suite": "held_suite",
    "calc_sft": "sft_jsonl",
    "calc_rl": "rl_tasks",
    "calc_sheet": "audit_sheet",
}
MANY_ROLES = ("law_qa", "law_train")
#: 재료 역할(글을 실음 — 권리를 싣고 내림) / 제어 역할(기록만)
CARRY_ROLES = ("case_qa", "law_qa", "statute", "prec", "issue_qa", "passage")
#: 표본을 고르는 과제(seed·size·strata 필수)와 그 층 이름(닫힌 목록 — 층 순서는 파라미터)
SAMPLED: Mapping[str, tuple[str, ...]] = {
    "law_basis": ("aihub_criminal", "aihub_admin"),
    "prec_articles": ("time_split", "other"),
    "issue": ("criminal", "other"),
    "grounding": ("criminal", "other"),
}
LINE_KEYS = (
    "id",
    "task",
    "group_id",
    "stratum",
    "reason",
    "prompt",
    "context",
    "expected",
    "gold",
    "verifier",
    "answer_in_prompt",
    "exposure",
    "block_view",
    "src",
)
HEADER_KEYS = (
    "task",
    "rule",
    "rule_sha256",
    "block_view_rule",
    "verifier",
    "seed",
    "size",
    "strata",
    "selected_ids_sha256",
    "inputs",
    "counts",
    "excluded",
    "chance",
)
COUNT_KEYS = ("eligible", "selected", "by_stratum", "scored")
EXPOSURES = ("held_out", "in_cpt", "unknown")
LAW_SUBSET = "law_qa"
P019 = "aihub_019"
PREC_SOURCE = "precedent"
LAW_SOURCE = "law"
YEAR = re.compile(r"\d{4}")


# ═══════════════════════════ 규칙 파일 ═══════════════════════════


@dataclass(frozen=True)
class Rule:
    task: str
    name: str
    sha256: str
    doc: Mapping[str, Any]

    def line_tasks(self) -> Mapping[str, Mapping[str, Any]]:
        return self.doc["line_tasks"]


def rule(task: str) -> Rule:
    raw = (RULES_DIR / RULE_FILES[task]).read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if doc.get("task") != task:
        raise ValueError(f"규칙 파일 {RULE_FILES[task]} 의 task {doc.get('task')!r} ≠ {task!r}")
    return Rule(task, str(doc["rule"]), hashlib.sha256(raw).hexdigest(), doc)


def known_verifier(ref: str) -> tuple[str, str] | None:
    """검증기 이름 → (판, 지문 sha256) — 검증기 정본 사본(`pmodel-verify`)과 eval 규칙 `gr-1`(근거 충실성). 모르면 None."""
    if ref == G.NAME:
        return G.VERSION, G.source_sha256()
    info = V.REGISTRY.get(ref)
    return None if info is None else (V.VERIFY_VERSION, info.source_sha256)


def verifier_of(ref: str, args: Mapping[str, Any]) -> dict[str, Any]:
    k = known_verifier(ref)
    if k is None:
        raise KeyError(ref)
    return {"ref": ref, "args": dict(args), "sha256": k[1]}


def header_verifier(r: Rule) -> dict[str, Any]:
    """묶음 머리의 검증기 {ref, version, sha256} — 과제의 줄 과제가 모두 같은 검증기(여섯 과제 모두)."""
    refs = sorted({str(t["verifier"]["ref"]) for t in r.line_tasks().values()})
    if len(refs) != 1:
        raise ValueError(f"과제 {r.task} 의 줄 과제가 검증기 {refs} 를 섞음")
    k = known_verifier(refs[0])
    if k is None:
        raise KeyError(refs[0])
    return {"ref": refs[0], "version": k[0], "sha256": k[1]}


# ═══════════════════════════ 공용 ═══════════════════════════


def order_key(task: str, seed: int, item_id: str) -> str:
    return hashlib.sha256(f"held:{task}:{seed}:{item_id}".encode()).hexdigest()


def ids_sha256(ids: Iterable[str]) -> str:
    """고른 id 목록(정렬, 줄바꿈 이음)의 sha256 — 분석 계획 고정 문서가 이 값을 적는다(eval.md §21.3.1)."""
    return hashlib.sha256("\n".join(sorted(set(ids))).encode("utf-8")).hexdigest()


def pick(
    task: str, seed: int, size: int, strata: Sequence[str], elig: Sequence[tuple[str, str]]
) -> list[str]:
    """적격 (id, 층) → 층 순서대로, 층 안은 sha256 순으로 앞에서부터 size 개. 적격 < size 면 held_short(조용히 적게 내지 않음)."""
    if not elig:
        raise Fail("held_empty", f"과제 {task}: 적격 문항이 0 입니다", item="held.select")
    if len(elig) < size:
        raise Fail(
            "held_short",
            f"과제 {task}: 적격 문항이 규모보다 적습니다({len(elig)}/{size}) — 층 순서·제외 사유 measure 를 보고 사람이 규모를 정합니다",
            item="held.select",
        )
    by: dict[str, list[str]] = {}
    for i, s in elig:
        by.setdefault(s, []).append(i)
    out: list[str] = []
    for s in strata:
        for i in sorted(by.get(s, ()), key=lambda x: (order_key(task, seed, x), x)):
            if len(out) >= size:
                return out
            out.append(i)
    return out


def issue_parts(expected: str) -> tuple[str, frozenset[str]]:
    """issue-1 기대 값 글 「판단: 긍정 / 참조조문: …」 → (극성, 참조조문 열쇠 집합)."""
    head, _, refs = str(expected).partition(" / 참조조문: ")
    return head.removeprefix("판단: ").strip(), frozenset(VN.item_keys(refs, "article"))


def item_set(expected: Sequence[str], verifier: Mapping[str, Any]) -> frozenset[str]:
    """정답 → 검증기가 대조하는 열쇠 집합(우연 수준·다시 셈의 재료). issue-1 은 참조조문 열쇠, gr-1 은 극성 하나."""
    args = verifier["args"]
    ref = verifier["ref"]
    if ref == "set-f1-1":
        return frozenset(VN.item_keys(list(expected), str(args["item"])))
    if ref == "issue-1":
        return issue_parts(str(expected[0]))[1]
    if ref == G.NAME:
        return frozenset({str(expected[0])})
    k = (
        EXACT_NORMS[str(args.get("norm"))](str(expected[0]))
        if args.get("norm") in EXACT_NORMS
        else None
    )
    return frozenset({k}) if k else frozenset()


def chance_of(lines: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """줄 과제마다 「가장 흔한 정답 집합을 늘 답함」의 기대 F1(분모 = 그 줄 과제의 채점 문항 — eval.md §20.6). 동률은 정렬 목록이 앞선 것.
    issue-1 은 계약 §21.3.2 ③ 「최빈 극성 × 최빈 집합 기대 F1」 — 최빈 극성의 몫 × 최빈 참조조문 집합의 기대 F1(set·count 는 참조조문 집합).
    gr-1 은 판단(극성) 정답률의 우연 = 최빈 극성의 몫, exact-1 은 최빈 정답의 몫."""
    out: dict[str, Any] = {}
    by: dict[str, list[frozenset[str]]] = {}
    pols: dict[str, Counter[str]] = {}
    for ln in lines:
        by.setdefault(ln["task"], []).append(item_set(ln["expected"], ln["verifier"]))
        if ln["verifier"]["ref"] == "issue-1":
            pols.setdefault(ln["task"], Counter())[issue_parts(str(ln["expected"][0]))[0]] += 1
    for t in sorted(by):
        sets = by[t]
        cnt = Counter(sets)
        mc = min(cnt, key=lambda s: (-cnt[s], sorted(s)))
        f1 = sum(VN.f1(set(mc), set(s)) for s in sets) / len(sets)
        if t in pols:
            f1 *= max(pols[t].values()) / len(sets)
        out[t] = {"set": sorted(mc), "count": cnt[mc], "n": len(sets), "f1": round(f1, 6)}
    return out


def line(
    *,
    id_: str,
    task: str,
    group_id: str,
    stratum: str,
    reason: str,
    text: str,
    expected: list[str],
    verifier: dict[str, Any],
    answer_in_prompt: bool,
    exposure: str,
    answer: str,
    src: dict[str, Any],
    context: str | None = None,
) -> dict[str, Any]:
    return {
        "id": id_,
        "task": task,
        "group_id": group_id,
        "stratum": stratum,
        "reason": reason,
        "prompt": {"text": text},
        "context": None if context is None else {"text": context},
        "expected": expected,
        "gold": {},
        "verifier": verifier,
        "answer_in_prompt": answer_in_prompt,
        "exposure": {"source_text": exposure},
        "block_view": {"question": text, "answer": answer},
        "src": src,
    }


@dataclass
class Built:
    """과제 하나의 짓기 결과 — 줄(정렬)·셈·measure 덧칸."""

    lines: list[dict[str, Any]]
    selected_ids: list[str]
    eligible: int
    by_stratum: dict[str, int]
    excluded: dict[str, int]
    extra: dict[str, Any] = field(default_factory=dict)


def sort_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(lines, key=lambda ln: (ln["id"], ln["task"]))


# ═══════════════════════════ case — 실제 사건 적용(rc-1) ═══════════════════════════


def case_answer_in_prompt(line_task: str, expected: Sequence[str], text: str) -> bool:
    """노출 표시(eval.md §20.4) — 죄명: 정답 열쇠 하나라도 key_norm(프롬프트) 안 · 조문: 정답 조 열쇠와 article_keys(프롬프트)가 겹침."""
    if line_task == "case_charges":
        return H.charge_in_prompt(list(expected), text)
    return bool(VN.item_keys(list(expected), "article") & set(VN.article_keys(text)))


def build_case(
    units: Sequence[Mapping[str, Any]], records: Mapping[str, Mapping[str, Any]], r: Rule
) -> Built:
    cf = r.doc["criminal_field"]
    lt = r.line_tasks()
    regs = sorted(
        (u for u in units if u.get("source") == P019 and u.get("kind") == "record"),
        key=lambda u: str(u["doc_id"]),
    )
    missing = [str(u["doc_id"]) for u in regs if str(u["doc_id"]) not in records]
    if missing:
        raise Fail(
            "held_input_mismatch",
            f"보존 목록의 019 기록 {len(missing)}개가 반입 기록에 없습니다(예: {missing[0]}) — 반입 판을 보존 목록을 지은 판으로 맞춥니다",
            item="inputs.registry_qa_lineage",
        )
    chosen = [
        u
        for u in regs
        if str(((records[str(u["doc_id"])].get("metadata") or {}).get("src") or {}).get(cf["key"]))
        == str(cf["value"])
    ]
    lines: list[dict[str, Any]] = []
    excluded: Counter[str] = Counter()
    for u in chosen:
        rec = records[str(u["doc_id"])]
        src = (rec.get("metadata") or {}).get("src") or {}
        facts = H._facts(src)  # noqa: SLF001 — trainset 사본 이름 그대로
        resolved = bool((rec.get("doc_ref") or {}).get("resolved"))
        yr = YEAR.search(str(src.get("judmnAdjuDe") or ""))
        sub = {
            "trailField": src.get("trailField"),
            "year": yr.group(0) if yr else None,
            "reason": u["reason"],
        }
        values = {
            "case_charges": H.charge_items(str(src.get("caseNm") or "")),
            "case_articles": [
                str(x).strip() for x in src.get("relateLaword") or [] if str(x).strip()
            ],
        }
        for t in sorted(lt):
            exp = values[t]
            why = None
            if not facts:
                why = "facts_missing"
            elif not exp:
                why = "charges_missing" if t == "case_charges" else "articles_missing"
            elif t == "case_articles" and not VN.item_keys(exp, "article"):
                why = "articles_unparsed"
            if why is not None:
                excluded[why] += 1
                continue
            v = lt[t]["verifier"]
            lines.append(
                line(
                    id_=str(rec["id"]),
                    task=t,
                    group_id=str(u["group_id"]),
                    stratum=str(u["reason"]),
                    reason=str(u["reason"]),
                    text=facts,
                    expected=exp,
                    verifier=verifier_of(v["ref"], v["args"]),
                    answer_in_prompt=case_answer_in_prompt(t, exp, facts),
                    exposure="held_out" if resolved else "unknown",
                    answer=", ".join(exp),
                    src=sub,
                )
            )
    if not chosen:
        raise Fail(
            "held_empty",
            "보존 목록에서 고른 형사 기록이 0 입니다 — 보존 목록 판과 원천 이름(aihub_019)을 확인합니다",
            item="held.select",
        )
    ids = [str(u["doc_id"]) for u in chosen]
    return Built(
        sort_lines(lines),
        ids,
        len(chosen),
        dict(sorted(Counter(str(u["reason"]) for u in chosen).items())),
        dict(sorted(excluded.items())),
        {"registry_records": len(regs)},
    )


# ═══════════════════════════ law_basis — 법령 근거 찾기(hs-law-1) ═══════════════════════════


def law_answer_in_prompt(question: str, law: str, key: str) -> bool:
    """질문에 정답 조 열쇠가 듦 — trainset T2 강화학습 거름(`qatasks._lawqa` 의 rl_answer_in_prompt 판정)과 같은 식."""
    expect = f"{law} {key}"
    in_q = set(VN.article_keys(question, inherit=H.vn_law(law)))
    return VN.article_norm(expect) in in_q or bool(
        re.search(rf"{re.escape(key)}(?!의\d)", H.compact(question))
    )


def law_docs(docs: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """법령 정제 문서 가운데 본문 문서(doc_kind = law_main)만 — trainset StatuteIndex 가 읽는 것과 같은 문서."""
    return [dict(d) for d in docs if ((d.get("metadata") or {}).get("doc_kind") == "law_main")]


def build_law(
    units: Sequence[Mapping[str, Any]],
    inputs: Sequence[tuple[str, Sequence[Mapping[str, Any]]]],
    statute: H.StatuteIndex,
    r: Rule,
    *,
    seed: int,
    size: int,
    strata: Sequence[str],
) -> Built:
    """inputs = [(원천 이름, 반입 기록들)] — 원천 이름이 층 이름."""
    held: dict[tuple[str, str], Mapping[str, Any]] = {
        (str(u["doc_id"]), str(u["item_key"])): u
        for u in units
        if u.get("kind") == "item" and u.get("source") == LAW_SOURCE
    }
    lt = r.line_tasks()["law_basis"]
    v = verifier_of(lt["verifier"]["ref"], lt["verifier"]["args"])
    excluded: Counter[str] = Counter()
    seen = Counter()
    cands: dict[str, dict[str, Any]] = {}
    elig: list[tuple[str, str]] = []
    for source, recs in inputs:
        for rec in recs:
            meta = rec.get("metadata") or {}
            if meta.get("subset") != LAW_SUBSET:
                continue
            seen[source] += 1
            src = meta.get("src") or {}
            q = str((rec.get("prompt") or {}).get("question") or "").strip()
            key = H.article_key(src.get("smClass"))
            st = statute.locate(str(src.get("title") or ""), key) if key else None
            why = None
            if (rec.get("triage") or {}).get("exclude_reason"):
                why = "source_excluded"
            elif not q:
                why = "prompt_missing"
            elif key is None:
                why = "article_unparsed"
            elif st is None:
                why = "article_unlocated"
            if why is not None:
                excluded[why] += 1
                continue
            assert st is not None and key is not None
            unit = held.get((st.doc_id, key))
            if unit is None:
                continue  # 보존 조가 아님 — 재료 밖(셈은 measure seen − 나머지)
            expect = f"{st.law} {key}"
            gk = VN.article_norm(expect)
            if gk is None:
                excluded["article_unparsed"] += 1
                continue
            if law_answer_in_prompt(q, st.law, key):
                excluded["answer_in_prompt"] += 1
                continue
            rid = str(rec["id"])
            cands[rid] = line(
                id_=rid,
                task="law_basis",
                group_id=f"law:{gk}",
                stratum=source,
                reason=str(unit["reason"]),
                text=q,
                expected=[expect],
                verifier=v,
                answer_in_prompt=False,
                exposure="in_cpt",
                answer=expect,
                src={"source": source, "unit_id": str(unit["unit_id"])},
            )
            elig.append((rid, source))
    ids = pick("law_basis", seed, size, strata, elig)
    lines = sort_lines([cands[i] for i in ids])
    return Built(
        lines,
        ids,
        len(elig),
        dict(sorted(Counter(cands[i]["stratum"] for i in ids).items())),
        dict(sorted(excluded.items())),
        {
            "law_qa_records": dict(sorted(seen.items())),
            "eligible_by_stratum": dict(sorted(Counter(s for _i, s in elig).items())),
            "held_articles": len(held),
        },
    )


# ═══════════════════════════ prec_articles — 판례 참조조문(hs-prec-1) ═══════════════════════════


def prec_answer_in_prompt(keys: Sequence[str], holding: str) -> bool:
    """판시사항에 정답 조가 듦 — ① article_keys(판시사항) 와 열쇠가 겹침 또는 ② 공백을 뺀 판시사항에 「<열쇠의 법령 이름><제N조>」가
    글자 그대로(뒤에 「의M」 없이). ② 가 필요한 까닭: 줄글에서 article_keys 는 조 앞 낱말을 통째로 법령 이름에 붙여(「위와같은기재는민사소송법|제402조의3」)
    ① 만으로는 노출을 놓침(건조 실행 data-engineer 점검 — 고른 500 가운데 240 이 정답 조를 글자 그대로 담고 있었음)."""
    if set(keys) & set(VN.article_keys(holding)):
        return True
    c = H.compact(holding)
    for k in keys:
        law, _, art = k.partition("|")
        if law and art and re.search(re.escape(law + art) + r"(?!의\d)", c):
            return True
    return False


def build_prec(
    units: Sequence[Mapping[str, Any]],
    docs: Mapping[str, Mapping[str, Any]],
    r: Rule,
    *,
    seed: int,
    size: int,
    strata: Sequence[str],
) -> Built:
    """docs = 보존 문서 id → 판례 정제 문서(보존 단위의 문서만)."""
    lt = r.line_tasks()["prec_articles"]
    v = verifier_of(lt["verifier"]["ref"], lt["verifier"]["args"])
    excluded: Counter[str] = Counter()
    cands: dict[str, dict[str, Any]] = {}
    elig: list[tuple[str, str]] = []
    roundtrip_bad = 0
    regs = sorted(
        (u for u in units if u.get("source") == PREC_SOURCE and u.get("kind") == "doc"),
        key=lambda u: str(u["doc_id"]),
    )
    for u in regs:
        did = str(u["doc_id"])
        doc = docs.get(did)
        if doc is None:
            excluded["doc_missing"] += 1
            continue
        text = str(doc.get("text") or "")
        holding = D.section(text, "판시사항")
        ref = D.section(text, "참조조문")
        if holding is None or ref is None:
            excluded["section_missing"] += 1
            continue
        keys, why = D.reference_keys(ref)
        if not keys:
            excluded["reference_missing"] += 1
            continue
        if why is not None:
            # 열쇠는 있으나 이름이 깨진 꼴(「구…(…개정되기 전의 것」 미완·「현행 제N조」·「및」·「또는」에서 잘린 이름 등) — trainset 이 강화학습 정답으로
            # 쓰지 않는 꼴과 같은 판정(`reference_keys` 사본의 보류 사유). 사람 결정 D2-0554 ④(선택 b) — 정답 F1 상한이 낮아지는 문항을 적격에서 뺌(규칙 hs-prec-2)
            excluded["reference_unparsed"] += 1
            continue
        if prec_answer_in_prompt(keys, holding):
            excluded["answer_in_prompt"] += 1
            continue
        stratum = "time_split" if u["reason"] == "time_split" else "other"
        exp = D.render_keys(keys)
        if item_set(exp, v) != frozenset(keys):
            roundtrip_bad += 1  # 렌더한 정답을 검증기가 같은 열쇠로 다시 읽지 못함(셈 — postcheck eval.held_gold_passes 가 줄마다 봄)
        cands[did] = line(
            id_=did,
            task="prec_articles",
            group_id=str(u["group_id"]),
            stratum=stratum,
            reason=str(u["reason"]),
            text=holding,
            expected=exp,
            verifier=v,
            answer_in_prompt=False,
            exposure="held_out" if u.get("train_policy") == "exclude_doc" else "in_cpt",
            answer=", ".join(exp),
            src={"reason": str(u["reason"])},
        )
        elig.append((did, stratum))
    ids = pick("prec_articles", seed, size, strata, elig)
    lines = sort_lines([cands[i] for i in ids])
    return Built(
        lines,
        ids,
        len(elig),
        dict(sorted(Counter(cands[i]["stratum"] for i in ids).items())),
        dict(sorted(excluded.items())),
        {
            "registry_docs": len(regs),
            "eligible_by_stratum": dict(sorted(Counter(s for _i, s in elig).items())),
            "expected_roundtrip_mismatch_eligible": roundtrip_bad,
        },
    )


# ═══════════════════════════ 머리·셈 ═══════════════════════════


def header_doc(
    task: str,
    r: Rule,
    b: Built,
    *,
    seed: int | None,
    size: int | None,
    strata: Sequence[str] | None,
    inputs: Sequence[Mapping[str, str]],
    lines: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """`held_suite.json` — 셈은 낸 줄(표본이면 앞 N)에서 다시 센 값. eligible·excluded 는 전체 재료에서."""
    sel_ids = sorted({str(ln["id"]) for ln in lines})
    scored = Counter(str(ln["task"]) for ln in lines)
    by_stratum = Counter()
    first: dict[str, str] = {}
    for ln in lines:
        first.setdefault(str(ln["id"]), str(ln["stratum"]))
    by_stratum.update(first.values())
    return {
        "task": task,
        "rule": r.name,
        "rule_sha256": r.sha256,
        "block_view_rule": str(r.doc["block_view_rule"]),
        "verifier": header_verifier(r),
        "seed": seed,
        "size": size,
        "strata": list(strata or []),
        "selected_ids_sha256": ids_sha256(sel_ids),
        "inputs": [dict(i) for i in inputs],
        "counts": {
            "eligible": b.eligible,
            "selected": len(sel_ids),
            "by_stratum": dict(sorted(by_stratum.items())),
            "scored": {t: scored.get(t, 0) for t in sorted(r.line_tasks())},
        },
        "excluded": dict(b.excluded),
        "chance": chance_of(lines),
    }


def measure_doc(
    header: Mapping[str, Any],
    lines: Sequence[Mapping[str, Any]],
    b: Built,
    *,
    limit: int | None,
) -> dict[str, Any]:
    """measure `eval.held_suite` — 머리 셈 + 노출·묶음·길이(판정 없음 — 표본 단계에서 사람이 봄)."""
    aip = Counter(str(ln["task"]) for ln in lines if ln["answer_in_prompt"])
    expo = Counter(str(ln["exposure"]["source_text"]) for ln in lines)
    groups = Counter()
    seen: set[str] = set()
    for ln in lines:
        if ln["id"] in seen:
            continue
        seen.add(str(ln["id"]))
        groups[str(ln["group_id"])] += 1
    plen = sorted(len(str(ln["prompt"]["text"])) for ln in lines)
    alen = max((len(str(ln["block_view"]["answer"])) for ln in lines), default=0)

    def q(p: float) -> int | None:
        return plen[min(len(plen) - 1, int(p * (len(plen) - 1)))] if plen else None

    c = header["counts"]
    return {
        "task": header["task"],
        "rule": header["rule"],
        "selected_ids_sha256": header["selected_ids_sha256"],
        "counts": {
            "eligible": c["eligible"],
            "selected": c["selected"],
            "scored": c["scored"],
            "unexposed": {
                t: n - aip.get(t, 0) for t, n in c["scored"].items()
            },  # 「노출 제외」 열의 n — case 만 0 이 아닐 수 있음(나머지는 고르기 전에 뺌)
            "answer_in_prompt": {t: aip.get(t, 0) for t in c["scored"]},
            "groups": len(groups),
            "group_max": max(groups.values(), default=0),
            "groups_multi": sum(1 for n in groups.values() if n > 1),
            "by_stratum": c["by_stratum"],
            "exposure": {e: expo.get(e, 0) for e in EXPOSURES},
        },
        "excluded": header["excluded"],
        "chance": header["chance"],
        "prompt_chars": {
            "min": q(0.0),
            "q1": q(0.25),
            "median": q(0.5),
            "q3": q(0.75),
            "max": q(1.0),
        },
        "answer_chars_max": alen,
        "detail": b.extra,
        "sample": {"limit": limit, "selected_full": len(b.selected_ids)}
        if limit is not None
        else None,
    }


# ═══════════════════════════ 경계 검사(생산자 postcheck · 소비자 precheck 공용) ═══════════════════════════


def line_problem(ln: Any, known: Mapping[str, Mapping[str, Any]]) -> str | None:
    """held.required_fields — 줄 키가 정확히 LINE_KEYS, 칸 형·닫힌 목록. known = 줄 과제 → 규칙의 줄 과제 표."""
    if not isinstance(ln, dict) or set(ln) != set(LINE_KEYS):
        return f"키가 {list(LINE_KEYS)} 와 다른 줄 {str(ln)[:80]}"
    for k in ("id", "task", "group_id", "stratum", "reason"):
        if not isinstance(ln[k], str) or not ln[k]:
            return f"{ln.get('id')!r} 의 {k} 가 비지 않은 문자열이 아님"
    if ln["task"] not in known:
        return f"{ln['id']} 의 task {ln['task']!r} 가 규칙의 줄 과제가 아님"
    if (
        not isinstance(ln["prompt"], dict)
        or set(ln["prompt"]) != {"text"}
        or not isinstance(ln["prompt"]["text"], str)
        or not ln["prompt"]["text"]
    ):
        return f"{ln['id']} 의 prompt 가 {{text}} 가 아님"
    if ln["context"] is not None and (
        not isinstance(ln["context"], dict) or set(ln["context"]) != {"text"}
    ):
        return f"{ln['id']} 의 context 가 null 도 {{text}} 도 아님"
    if (
        not isinstance(ln["expected"], list)
        or not ln["expected"]
        or not all(isinstance(x, str) and x for x in ln["expected"])
    ):
        return f"{ln['id']} 의 expected 가 비지 않은 문자열 목록이 아님"
    if not isinstance(ln["gold"], dict) or not isinstance(ln["src"], dict):
        return f"{ln['id']} 의 gold·src 가 객체가 아님"
    v = ln["verifier"]
    if not isinstance(v, dict) or set(v) != {"ref", "args", "sha256"}:
        return f"{ln['id']} 의 verifier 가 {{ref, args, sha256}} 가 아님"
    if not isinstance(ln["answer_in_prompt"], bool):
        return f"{ln['id']} 의 answer_in_prompt 가 bool 이 아님"
    ex = ln["exposure"]
    if not isinstance(ex, dict) or set(ex) != {"source_text"} or ex["source_text"] not in EXPOSURES:
        return f"{ln['id']} 의 exposure 가 {{source_text ∈ {EXPOSURES}}} 가 아님"
    bv = ln["block_view"]
    if (
        not isinstance(bv, dict)
        or set(bv) != {"question", "answer"}
        or not all(isinstance(bv[k], str) and bv[k] for k in bv)
    ):
        return f"{ln['id']} 의 block_view 가 비지 않은 {{question, answer}} 가 아님"
    return None


def header_problems(h: Any, lines: Sequence[Mapping[str, Any]], r: Rule | None) -> list[str]:
    """held.header — 키가 정확히 HEADER_KEYS, 셈 = 줄에서 다시 센 값, selected_ids_sha256 다시 셈."""
    if not isinstance(h, dict) or set(h) != set(HEADER_KEYS):
        return [
            f"held_suite.json 키가 {list(HEADER_KEYS)} 와 다름: {sorted(h) if isinstance(h, dict) else h!r}"
        ]
    probs = []
    c = h["counts"]
    if not isinstance(c, dict) or set(c) != set(COUNT_KEYS):
        return [f"counts 키가 {list(COUNT_KEYS)} 와 다름"]
    ids = sorted({str(ln["id"]) for ln in lines})
    if c["selected"] != len(ids):
        probs.append(f"counts.selected {c['selected']} ≠ 줄의 문항 id 수 {len(ids)}")
    sc = Counter(str(ln["task"]) for ln in lines)
    if not isinstance(c["scored"], dict) or {k: v for k, v in c["scored"].items() if v} != dict(sc):
        probs.append(f"counts.scored {c['scored']} ≠ 줄 과제별 줄 수 {dict(sc)}")
    first: dict[str, str] = {}
    for ln in lines:
        first.setdefault(str(ln["id"]), str(ln["stratum"]))
    if c["by_stratum"] != dict(sorted(Counter(first.values()).items())):
        probs.append("counts.by_stratum 이 줄에서 다시 센 것과 다름")
    if h["selected_ids_sha256"] != ids_sha256(ids):
        probs.append("selected_ids_sha256 이 줄의 문항 id 로 다시 셈한 값과 다름")
    if not isinstance(c["eligible"], int) or c["eligible"] < c["selected"]:
        probs.append(f"counts.eligible {c['eligible']} < selected {c['selected']}")
    if h["size"] is not None and c["selected"] > h["size"]:
        probs.append(f"counts.selected {c['selected']} > size {h['size']}")
    try:
        if h["chance"] != chance_of(lines):
            probs.append("chance 가 줄에서 다시 센 것과 다름")
    except (KeyError, TypeError, ValueError):
        probs.append("chance 를 다시 세지 못함(줄 꼴 이상)")
    if r is not None:
        if h["task"] != r.task or h["rule"] != r.name or h["rule_sha256"] != r.sha256:
            probs.append(
                f"규칙 {h['task']}·{h['rule']}·{str(h['rule_sha256'])[:12]} 가 이 도구의 규칙 파일({r.task}·{r.name}·{r.sha256[:12]})과 다름"
            )
        if h["block_view_rule"] != r.doc["block_view_rule"]:
            probs.append("block_view_rule 이 규칙 파일의 문자열과 다름")
    ins = h["inputs"]
    if not isinstance(ins, list) or any(
        not isinstance(i, dict) or set(i) != {"role", "content_id"} for i in ins
    ):
        probs.append("inputs 의 꼴이 [{role, content_id}] 가 아님")
    return probs


def verifier_known_problems(h: Mapping[str, Any], lines: Sequence[Mapping[str, Any]]) -> list[str]:
    """held.verifier_known — 묶음·줄의 검증기 판·sha256 이 이 도구(소비자 heldeval 과 같은 사본)가 아는 것."""
    probs = []
    hv = h.get("verifier") or {}
    info = known_verifier(str(hv.get("ref")))
    if info is None or hv.get("version") != info[0] or hv.get("sha256") != info[1]:
        probs.append(
            f"묶음 검증기 {hv.get('ref')}·{hv.get('version')}·{str(hv.get('sha256'))[:12]} 를 모름(이 도구: {V.VERIFY_VERSION}·{G.VERSION})"
        )
    for ln in lines:
        v = ln["verifier"]
        inf = known_verifier(str(v.get("ref")))
        if inf is None or v.get("sha256") != inf[1] or v.get("ref") != hv.get("ref"):
            probs.append(
                f"{ln['id']} 의 검증기 {v.get('ref')}·{str(v.get('sha256'))[:12]} 를 모르거나 머리와 다름"
            )
            break
    return probs


def ideal_answer(expected: Sequence[str]) -> str:
    """정답을 한 줄 답으로 — 「답: 」 + 항목(안의 줄바꿈·겹공백은 한 칸으로)을 「, 」로 이음. 원천 항목에 줄바꿈이 든 경우(019 참조조문 괄호 연혁 등)도 한 줄."""
    return "답: " + ", ".join(" ".join(str(x).split()) for x in expected)


def verifier_expected(ln: Mapping[str, Any]) -> Any:
    """검증기에 넘기는 기대 값 — set-f1-1 은 항목 목록, 정답이 하나인 검증기(exact-1·issue-1)는 그 글(목록의 repr 를 넘기지 않음)."""
    return ln["expected"] if ln["verifier"]["ref"] == "set-f1-1" else ln["expected"][0]


def gold_problems(lines: Sequence[Mapping[str, Any]]) -> list[str]:
    """eval.held_gold_passes — 정답을 한 줄 답(ideal_answer)으로 적어 그 검증기로 채점하면 만점(정답이 채점 가능한 꼴인지 — 줄마다).
    gr-1(근거 충실성)은 사람 근거를 정답 꼴(grounding.ideal_answer)로 적어 지문에 대어 판단·충실·적중·글자 F1 이 모두 만점."""
    bad = []
    for ln in lines:
        v = ln["verifier"]
        try:
            if v.get("ref") == G.NAME:
                ctx = str((ln.get("context") or {}).get("text") or "")
                ok = G.full_marks(G.score(G.ideal_answer(ln["gold"]), ctx, ln["gold"]))
            else:
                info = V.REGISTRY.get(str(v.get("ref")))
                ok = (
                    info is not None
                    and info.fn(
                        ideal_answer(ln["expected"]), verifier_expected(ln), v["args"]
                    ).match
                )
        except (ValueError, KeyError, TypeError, AttributeError):
            ok = False
        if not ok:
            bad.append(f"{ln['id']}·{ln['task']}")
    return (
        [f"정답 한 줄 답을 검증기가 만점으로 읽지 못하는 줄 {len(bad)}개(예: {bad[:3]})"]
        if bad
        else []
    )


def prompt_problems(h: Mapping[str, Any], lines: Sequence[Mapping[str, Any]]) -> list[str]:
    """held.prompt_no_expected — 노출 표시를 다시 셈: case 는 줄의 표시 = 다시 셈, 나머지(고르기 전에 빼는 과제)는 정답 열쇠가 프롬프트에 0."""
    probs = []
    task = h.get("task")
    for ln in lines:
        text = str(ln["prompt"]["text"])
        if task == "case":
            want = case_answer_in_prompt(str(ln["task"]), ln["expected"], text)
            if want != ln["answer_in_prompt"]:
                probs.append(
                    f"{ln['id']}·{ln['task']} 의 answer_in_prompt {ln['answer_in_prompt']} ≠ 다시 셈 {want}"
                )
                break
        elif task == "law_basis":
            exp = str(ln["expected"][0])
            m = re.fullmatch(r"(.+) (제\d+조(?:의\d+)?)", exp)
            if (
                ln["answer_in_prompt"]
                or m is None
                or law_answer_in_prompt(text, m.group(1), m.group(2))
            ):
                probs.append(
                    f"{ln['id']} 의 프롬프트에 정답 조 열쇠가 듦(또는 정답 꼴이 「<법령> 제N조」가 아님)"
                )
                break
        elif task == "prec_articles":
            keys = sorted(item_set(ln["expected"], ln["verifier"]))
            if ln["answer_in_prompt"] or prec_answer_in_prompt(keys, text):
                probs.append(f"{ln['id']} 의 판시사항에 정답 조 열쇠가 듦")
                break
        elif task == "issue":
            keys = sorted(item_set(ln["expected"], ln["verifier"]))
            ctx = str((ln.get("context") or {}).get("text") or "")
            want = prec_answer_in_prompt(keys, ctx) or prec_answer_in_prompt(keys, text)
            if want != ln["answer_in_prompt"]:
                probs.append(
                    f"{ln['id']} 의 answer_in_prompt {ln['answer_in_prompt']} ≠ 다시 셈 {want}(지문·질문에 정답 조)"
                )
                break
        elif task == "grounding":
            ctx = str((ln.get("context") or {}).get("text") or "")
            g = ln.get("gold") or {}
            spans = g.get("evidence_spans") or []
            evs = g.get("evidence") or []
            if (
                ln["answer_in_prompt"]
                or not spans
                or len(spans) != len(evs)
                or any(ctx[s:e] != ev for (s, e), ev in zip(spans, evs, strict=False))
                or str(ln["expected"][0]) != g.get("polarity")
            ):
                probs.append(
                    f"{ln['id']} 의 사람 근거 구간이 지문의 그 글과 다르거나 정답 극성과 gold 가 다름"
                )
                break
        elif task == "deadline":
            end = str(ln["expected"][0])
            if ln["answer_in_prompt"] or end in text or _kdate_iso(end) in text:
                probs.append(f"{ln['id']} 의 프롬프트에 정답 날짜가 듦")
                break
    return probs


def _kdate_iso(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{y}년 {m}월 {d}일"
