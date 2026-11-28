# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(B·E·EP·X) · 한글 문장부호
"""`exam_gen` 의 몸 — 참 후보 풀 + 채택된 거짓 문장(examgen `exam_false_jsonl`) → 기출꼴 문항 `exam_gen_sft_jsonl`(docs/tools/trainset.md §22.22.2 · 계약 판 4).

문항 짓기·지름길·어휘 관문·근접 대조·검수 관문·부정 균형·양 상한은 `exam` 의 함수 그대로(`exam._Assembler`·`subject_select`·`balance_negation`·`text_boundary`) —
바뀌는 것은 거짓 공급 하나: 변형 꼴 표 대신 꼴 하나 `gen`(받은 거짓 문장 — 기계 재검사를 지난 것)만 쓴다. 규칙 변형과 한 문항 안에서 섞지 않는다.
순수 함수 `build(...)` — 같은 입력이면 같은 결과(사후 검사 `trainset.exam_gen_rederive`).
"""

from __future__ import annotations

import difflib
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import cptforms as CF
from . import doctasks as D
from . import exam as E
from . import exampool as EP
from . import examrules as X

TASK_NAME = "exam_statement_choice_gen"
GEN_FORM = "exam_gen"
#: 틀 판 — 법령·판례·교재·매뉴얼 근거 줄 · 생성 거짓 줄은 바꾼 곳을 어절째 보임(규칙 변형 줄은 ex-resp-1 과 바이트 같음)
RESP_VERSION = "ex-resp-2"
ID_PREFIX = "examgen"
KINDS = ("gen",)
#: 생산자(examgen) 바꿀 요점 종류 닫힌 목록 사본(examgen.md §4.1 EG_KINDS_V1)
EG_KINDS_V1: tuple[str, ...] = (
    "agent", "requirement", "effect", "term", "scope", "procedure", "concept", "modality",
)  # fmt: skip
#: 한 자리 차이(examgen.md §5 EG_SPAN_V1 사본) — 원문 쪽 바뀐 어절 ≤ 4 · 새 쪽 ≤ 6 · 바뀐 글자 ≤ 원문 글자의 40%
EG_SPAN_V1 = (4, 6)
EG_CHAR_SHARE = 0.40
#: examgen 「만들지 않음」 진술 글(examgen.md §16.2 ③)
ABSTAIN_TEXT = "만들지 않음"
#: 받은 거짓 문장의 쓰임 장부(고정 차례 — received = Σ 아래)
FALSE_USE: tuple[str, ...] = (
    "used", "limit_cut", "abstain", "not_in_pool", "anchor_mismatch", "not_single_site", "neg_added", "neg_only",
    "edit_true_elsewhere", "no_topic_group", "cue_reject", "item_cut", "review_pending", "review_failed", "not_vetted",
)  # fmt: skip
#: 참 보기 판정을 반드시 쓰는 원천(D2-0703 ① — examgen true_vet 을 켠 거짓 산출만 받음). 법령·판례는 거짓 산출에 judges.vet 이 있을 때만 씀
VET_REQUIRED = ("police_textbook", "police_manual")
#: 참 보기 판정 세 항목(examgen judges.vet.{assess, judge} 칸 이름)
VET_ITEMS = ("standalone", "current_fact", "intact")


def vet_passed(r: Mapping[str, Any]) -> bool | None:
    """examgen 거짓 레코드의 참 보기 판정 — None = 판정 없음(judges.vet = null) · True = 두 판정 모두 통과(눈 가린 Qwen outcome ok·세 항목 참 / 판정 칸 원문 점검 세 칸 참)."""
    v = (r.get("judges") or {}).get("vet")
    if v is None:
        return None
    if not isinstance(v, Mapping):
        return False
    a, j = v.get("assess") or {}, v.get("judge") or {}
    return bool(
        a.get("outcome") == "ok"
        and all(a.get(k) is True for k in VET_ITEMS)
        and all(j.get(k) is True for k in VET_ITEMS)
    )


def vetted_mode(src: str, false_rows: Sequence[Mapping[str, Any]]) -> bool:
    """참 보기 판정을 쓰는 실행인가 — 교재·매뉴얼이거나, 받은 거짓 레코드에 judges.vet 이 있음(법령·판례 선택 — examgen true_vet)."""
    return src in VET_REQUIRED or any(vet_passed(r) is not None for r in false_rows)


def vetted_keys(false_rows: Sequence[Mapping[str, Any]]) -> frozenset[str]:
    """두 판정을 통과한 원 문장 열쇠(anchor.key) — 참 보기 후보·거짓 보기 닻 모두 이 안이어야 함(표본 limit 과 무관하게 받은 레코드 전부에서)."""
    return frozenset(
        str((r.get("anchor") or {}).get("key")) for r in false_rows if vet_passed(r) is True
    )


#: 부정 걷기만 판정 — 부정 표지를 걷고 「없」→「있」으로 둔 두 덩이의 글자 거리가 이 값 이하
NEG_ONLY_DIST = 2
_NEG_STRIP = re.compile(r"지\s*(?:아니하|아니한|아니|않|못하|못한|못)|아니\s*하|아니|않|못\s+")


@dataclass(frozen=True)
class GenEdit(X.Edit):
    """생성 거짓 한 자리 바꿈 — at 은 문서 좌표(받은 레코드의 닻 기준 at 을 옮김)."""

    gen_kind: str = ""
    false_id: str = ""
    judges: Mapping[str, Any] = field(default_factory=dict, hash=False, compare=False)
    gen: Mapping[str, Any] = field(default_factory=dict, hash=False, compare=False)

    def as_json(self) -> dict[str, Any]:
        return {
            "kind": "gen",
            "gen_kind": self.gen_kind,
            "at": [self.at[0], self.at[1]],
            "from": self.frm,
            "to": self.to,
            "false_id": self.false_id,
            "judges": dict(self.judges),
        }


def _lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _strip_neg(s: str) -> str:
    return "".join(_NEG_STRIP.sub("", s).replace("없", "있").split())


def site_reason(anchor: str, statement: str, at: Sequence[int], frm: str, to: str) -> str | None:
    """egf.single_site 를 정제 원문으로 다시 셈(받은 산출을 믿지 않음 — §22.22.2 ③) — 버림 이름 또는 None.
    at = 닻 글 기준 [a, b). statement = 닻 글의 at 구간을 to 로 바꾼 글 · 어절 차이 덩이 하나(원문 ≤ 4 · 새 ≤ 6 어절) ·
    바뀐 글자 ≤ 40% · 부정 표지 셈이 늘지 않음 · 부정만 걷어 낸 꼴이 아님."""
    if not (
        len(at) == 2
        and all(type(x) is int for x in at)
        and 0 <= at[0] <= at[1] <= len(anchor)
        and anchor[at[0] : at[1]] == frm
        and anchor[: at[0]] + to + anchor[at[1] :] == statement
        and frm != to
    ):
        return "not_single_site"
    ow, nw = anchor.split(), statement.split()
    ops = [
        op
        for op in difflib.SequenceMatcher(None, ow, nw, autojunk=False).get_opcodes()
        if op[0] != "equal"
    ]
    if len(ops) != 1:
        return "not_single_site"
    _tag, i1, i2, j1, j2 = ops[0]
    if i2 - i1 > EG_SPAN_V1[0] or j2 - j1 > EG_SPAN_V1[1]:
        return "not_single_site"
    if max(len(frm), len(to)) > EG_CHAR_SHARE * len(anchor):
        return "not_single_site"
    if X.neg_count(statement) > X.neg_count(anchor):
        return "neg_added"
    if (
        X.neg_count(statement) < X.neg_count(anchor)
        and _lev(_strip_neg(" ".join(ow[i1:i2])), _strip_neg(" ".join(nw[j1:j2]))) <= NEG_ONLY_DIST
    ):
        return "neg_only"
    return None


def eojeol_span(text: str, a: int, b: int) -> tuple[int, int]:
    """[a, b) 를 어절 경계(공백)까지 넓힘 — 응답 줄에 「바꾼 곳」을 낱말째 보이려고(최소 구간은 낱말을 자름)."""
    while a > 0 and not text[a - 1].isspace():
        a -= 1
    while b < len(text) and not text[b].isspace():
        b += 1
    return a, b


def shown_from_to(doc: str, e: X.Edit, s: int, end: int) -> tuple[str, str]:
    """응답에 보일 (원문 어절, 바꾼 어절) — 바꾼 글 쪽 좌표는 같은 앞뒤 공통 글로 맞춤. 끝 마침표는 뗌."""
    a, b = eojeol_span(doc[s:end], e.at[0] - s, e.at[1] - s)
    orig = doc[s:end]
    new = orig[: e.at[0] - s] + e.to + orig[e.at[1] - s :]
    na, nb = a, b + (len(e.to) - (e.at[1] - e.at[0]))
    na, nb = eojeol_span(new, na, max(na, nb))
    return orig[a:b].rstrip("."), new[na:nb].rstrip(".")


# ───────────────────────────── 응답 · 레코드 ─────────────────────────────


def render_assistant(it: E.Item, doc_text: Mapping[str, str]) -> str:
    """결정적 풀이(틀 판 ex-resp-2): 참 줄·근거 줄 = ex-resp-1 함수 · 생성 거짓 줄 = 「원문은 「…」이다. 「<바꾼 어절>」이(가) 아니라 「<원문 어절>」이다.」(모든 갈래)."""
    lines = []
    for i, o in enumerate(it.options):
        lt = X.LETTERS[i]
        e = o.edit
        if e is None:
            lines.append(f"{lt}. 옳은 설명이다. {E._basis(o)}")  # noqa: SLF001 — 같은 근거 줄 함수
        elif e.kind == "gen":
            frm, to = shown_from_to(
                doc_text[o.sent.origin.doc_id], e, o.sent.origin.start, o.sent.origin.end
            )
            lines.append(
                f"{lt}. 틀린 설명이다. 원문은 「{o.sent.text}」이다. 「{to}」{CF.subj(to)} 아니라 「{frm}」이다. {E._basis(o)}"  # noqa: SLF001
            )
        else:  # 규칙 변형(생성 몫 문항에는 없음 — ex-resp-1 과 같은 줄)
            return E.render_assistant(it)
    head = "가장 적절하지 않은 것은" if it.stem_kind == "neg" else "가장 적절한 것은"
    lines.append(f"따라서 {head} {X.LETTERS[it.key]}이다.")
    lines.append(f"답: {X.LETTERS[it.key]}")
    return "\n".join(lines)


def rules_of(family: str) -> dict[str, str]:
    return {
        "true": EP.TB_VERSION if family == "text" else X.TRUE_VERSION,
        "item": X.GEN_ITEM_VERSION,
        "resp": RESP_VERSION,
        "pool": EP.POOL_VERSION,
    }


def record(it: E.Item, seed: int, doc_text: Mapping[str, str], subject: str) -> dict[str, Any]:
    k = it.options[it.key]
    o = k.sent.origin
    first = next(op.edit for op in it.options if op.edit is not None)
    g = dict(getattr(first, "gen", {}) or {})
    jd = dict((getattr(first, "judges", {}) or {}).get("judge") or {})
    q = E.qa_question(it, seed)
    return {
        "id": it.id,
        "task_name": TASK_NAME,
        "messages": [
            {"role": "user", "content": q + D.RL_TAIL},
            {"role": "assistant", "content": render_assistant(it, doc_text)},
        ],
        "meta": {
            "source": it.source,
            "source_doc_id": o.doc_id,
            "unit_key": o.unit_key,
            "group_id": f"doc:{o.doc_id}",
            "split": "train",
            "rule_version": X.GEN_ITEM_VERSION,
            "qa": {"question": q, "answer": k.text},
            "task": {"family": "exam", "form": "mcq", "share_tags": [X.SHARE_TAG]},
            "context": {"doc_id": None, "chunk_id": None, "mode": "none", "chars": 0},
            "exposure_key": f"{o.doc_id}#{o.unit_key or ''}",
            "gen": {
                "unit_id": g.get("unit_id"),
                "unit_key": g.get("unit_key"),
                "chunk_sha256": g.get("chunk_sha256"),
                "use": g.get("use"),
                "pack": g.get("pack"),
                "generator": g.get("generator"),
                "judge": {
                    "model": jd.get("model"),
                    "outcome": jd.get("outcome"),
                    "items": list(jd.get("reasons") or []),
                    "quotes": list(jd.get("quotes") or []),
                },
                "form": GEN_FORM,
                "stratum": it.source,
                "asker": None,
                "core": {"kind": "none", "spans": []},
                "evidence": [],
                "attempts": g.get("attempts"),
                "flags": list(g.get("flags") or []),
            },
            "exam": {
                "stem_kind": it.stem_kind,
                "topic_key": it.topic_key,
                "subject": subject,
                "key": X.LETTERS[it.key],
                "options": [
                    {
                        "letter": X.LETTERS[i],
                        "text": op.text,
                        "truth": op.truth,
                        "origin": {
                            "doc_id": op.sent.origin.doc_id,
                            "unit_key": op.sent.origin.unit_key,
                            "start": op.sent.origin.start,
                            "end": op.sent.origin.end,
                        },
                        "edit": op.edit.as_json() if op.edit is not None else None,
                    }
                    for i, op in enumerate(it.options)
                ],
                "rules": rules_of(it.family),
            },
        },
    }


# ───────────────────────────── build ─────────────────────────────


class _GenAssembler(E._Assembler):  # noqa: SLF001 — 같은 도구의 문항 짓기(규칙 한 벌)
    id_prefix = ID_PREFIX


@dataclass
class GenBuilt:
    o: E.ExamBuilt = field(default_factory=E.ExamBuilt)
    family: str = ""
    source: str = ""
    records: list[dict[str, Any]] = field(default_factory=list)
    false_use: Counter[str] = field(default_factory=Counter)
    received: int = 0
    dropped_false: list[dict[str, Any]] = field(default_factory=list)
    pool_missing: list[str] = field(default_factory=list)
    subject_of: dict[str, str] = field(default_factory=dict)
    topic_of: dict[str, str] = field(default_factory=dict)
    doc_text: dict[str, str] = field(default_factory=dict)
    gen_kinds: Counter[str] = field(default_factory=Counter)
    vetted: bool = False  # EG2b — 참 보기 판정을 쓰는 실행


def build(
    ein: E.ExamIn,
    bd: B.Boundary,
    review: E.Review,
    *,
    seed: int,
    limit: int | None,
    max_items: int | None,
    subjects: E.Subjects | None,
    in_force_on: str | None,
    pool_rows: Sequence[Mapping[str, Any]],
    false_rows: Sequence[Mapping[str, Any]],
) -> GenBuilt:
    gb = GenBuilt()
    src = E.source_of(ein.docs) or ""
    fam = EP.POOL_SOURCES.get(src)
    if fam is None:
        return gb
    gb.family, gb.source = fam, src
    # 참 후보 = 풀의 문장 집합 — 같은 재료 함수로 다시 지어 풀 열쇠로 거름(근거 표기 이름·조·대조 재료를 다시 얻음)
    m = EP.material(ein, bd, seed=seed, limit=None, input_is_sample=False, in_force_on=in_force_on)
    by_key = {c.origin.key: c for c in m.cands}
    pool_keys = [str(r["id"]) for r in pool_rows]
    gb.pool_missing = [k for k in pool_keys if k not in by_key]
    cands = [by_key[k] for k in pool_keys if k in by_key]
    # ★ EG2b(D2-0703 ①): 참 보기 판정 — 두 판정을 통과한 원 문장만 참 후보(교재·매뉴얼은 반드시, 법령·판례는 거짓 산출에 판정이 있을 때)
    vmode = vetted_mode(src, false_rows)
    vkeys = vetted_keys(false_rows) if vmode else frozenset()
    gb.vetted = vmode
    if vmode:
        n0 = len(cands)
        cands = [c for c in cands if c.origin.key in vkeys]
        gb.o.sent_dropped["no_vetted_record"] += n0 - len(cands)
    gb.doc_text = {did: ec.text for did, ec in m.ecs.items()}
    gb.subject_of = {c.origin.key: c.subject for c in cands}
    gb.topic_of = {c.origin.key: c.topic_key for c in cands}
    o = gb.o
    o.docs.update(m.o.docs)
    o.overruled = m.o.overruled
    # 받은 거짓 문장 — 표본 실행이면 sha256 순 앞 limit 만
    order = sorted(false_rows, key=lambda r: X.sha(f"eggen:{seed}:{r.get('id')}"))
    gb.received = len(order)
    if limit is not None:
        gb.false_use["limit_cut"] += max(0, len(order) - limit)
        order = order[:limit]
    in_pool = set(pool_keys)
    edits: dict[str, list[GenEdit]] = defaultdict(list)
    fate: dict[str, str] = {}

    def drop(r: Mapping[str, Any], why: str) -> None:
        gb.false_use[why] += 1
        fate[str(r.get("id"))] = why
        gb.dropped_false.append(
            {"false_id": r.get("id"), "anchor": (r.get("anchor") or {}).get("key"), "reason": why}
        )

    for r in order:
        ed0 = r.get("edit") or {}
        # ★ EG1 조율자(examgen.md §16.2 ③): 「만들지 않음」 레코드(진술 「만들지 않음」 · kind/gen_kind none)는 건너뜀
        if (
            ed0.get("gen_kind") == "none"
            or ed0.get("kind") == "none"
            or str(r.get("statement", "")).strip() == ABSTAIN_TEXT
        ):
            drop(r, "abstain")
            continue
        if vmode and vet_passed(r) is not True:
            drop(r, "not_vetted")  # 닻이 결함이면 거짓도 무의미(D2-0703 ①)
            continue
        an = r.get("anchor") or {}
        k = str(an.get("key"))
        c = by_key.get(k) if k in in_pool else None
        if c is None:
            drop(r, "not_in_pool")
            continue
        o_ = c.origin
        if (an.get("doc_id"), an.get("start"), an.get("end"), an.get("text")) != (
            o_.doc_id,
            o_.start,
            o_.end,
            c.text,
        ):
            drop(r, "anchor_mismatch")
            continue
        ed = r.get("edit") or {}
        at = ed.get("at") or []
        frm, to, st = str(ed.get("from", "")), str(ed.get("to", "")), str(r.get("statement", ""))
        why = (
            "not_single_site"
            if ed.get("kind") != "gen" or ed.get("gen_kind") not in EG_KINDS_V1
            else site_reason(c.text, st, at, frm, to)
        )
        if why is not None:
            drop(r, why)
            continue
        e = GenEdit(
            "gen", (o_.start + at[0], o_.start + at[1]), frm, to,
            gen_kind=str(ed["gen_kind"]), false_id=str(r["id"]), judges=dict(r.get("judges") or {}), gen=dict(r.get("gen") or {}),
        )  # fmt: skip
        why2 = X.common_reason(e, o_, m.ecs[c.ec_key].text, m.ecs[c.ec_key])
        if why2 is not None:  # neg_added · edit_true_elsewhere(바꾼 문장·절이 같은 범위 풀에 있음)
            drop(r, why2)
            continue
        edits[k].append(e)
        gb.gen_kinds[e.gen_kind] += 1
    sents: list[X.Sent] = []
    for c in cands:
        es = sorted(edits.get(c.origin.key, []), key=lambda e: e.false_id)
        sents.append(
            X.Sent(c.origin, c.text, fam, c.topic_key, c.topic_text, c.law, c.loc, list(es), {})
        )
    o.sent_found = len(sents)
    groups: dict[str, list[X.Sent]] = defaultdict(list)
    for s in sents:
        groups[s.topic_key].append(s)
    vc = Counter(w for s in sents for w in X.lex_words(s.text))
    vocab = frozenset(w for w, n in vc.items() if n >= X.LEX_MIN_DF)
    asm = _GenAssembler(src, seed, gb.doc_text, bd, o, vocab)
    pre: list[E.Item] = []
    for tk in sorted(groups):
        g = groups[tk]
        if len({s.origin.unit for s in g}) < 4:
            o.sent_dropped["group_too_small"] += len(g)
            for s in g:
                for e in s.edits:
                    gb.false_use["no_topic_group"] += 1
                    fate[getattr(e, "false_id", "")] = "no_topic_group"
            continue
        o.sent_usable += len(g)
        pre += asm.group(g)
    o.assembly["sentences_used"] = len(asm.use)
    subj = subjects or E.Subjects()
    o.pre_gate = sorted(E.subject_select(pre, subj, None, o), key=lambda it: it.id)
    kept: list[E.Item] = []
    gate_fate: dict[str, str] = {}
    for it in o.pre_gate:
        if set(it.kinds) <= review.adopted:
            kept.append(it)
        elif review.status == "pending" or not (set(it.kinds) & review.failed):
            o.item_dropped["review_pending"] += 1
            gate_fate[it.id] = "review_pending"
        else:
            o.item_dropped["review_failed"] += 1
            gate_fate[it.id] = "review_failed"
    kept = E.balance_negation(kept, seed, o)
    kept = E.subject_select(kept, subj, max_items, o)
    o.items = kept
    o.subjects = subj
    o.records = sorted(
        (
            record(
                it,
                seed,
                gb.doc_text,
                gb.subject_of.get(it.options[it.key].sent.origin.key, "그 밖"),
            )
            for it in kept
        ),
        key=lambda r: r["id"],
    )
    gb.records = o.records
    # 쓰임 장부 — 산출 문항에 든 거짓 → used · 관문에 걸린 문항 → review_* · 관문 앞 문항에 들었으나 균형·몫·상한으로 빠짐 → item_cut · 나머지 → cue_reject
    used = {
        getattr(op.edit, "false_id", "") for it in kept for op in it.options if op.edit is not None
    }
    in_pre: dict[str, str] = {}
    for it in o.pre_gate:
        for op in it.options:
            if op.edit is not None:
                in_pre[getattr(op.edit, "false_id", "")] = gate_fate.get(it.id, "item_cut")
    for es in edits.values():
        for e in es:
            fid = e.false_id
            if fid in fate:
                continue
            why3 = "used" if fid in used else in_pre.get(fid, "cue_reject")
            gb.false_use[why3] += 1
    return gb


def measures(gb: GenBuilt, review: E.Review) -> dict[str, Any]:
    """exam 의 measures 를 trainset.exam_gen.* 이름으로(같은 꼴) + false_use · subjects(과목 표)."""
    base = E.measures(gb.o, review, None)
    out: dict[str, Any] = {}
    for k, v in base.items():
        if k.startswith("trainset.exam."):
            out["trainset.exam_gen." + k[len("trainset.exam.") :]] = v
    recs = gb.records
    cnt = out["trainset.exam_gen.counts"]
    cnt["edit_kind"] = {
        "gen": sum(1 for r in recs for op in r["meta"]["exam"]["options"] if op["edit"] is not None)
    }
    cnt["gen_kind"] = {
        k: sum(
            1
            for r in recs
            for op in r["meta"]["exam"]["options"]
            if (op["edit"] or {}).get("gen_kind") == k
        )
        for k in EG_KINDS_V1
    }
    cnt["family"] = {gb.family or "-": len(recs)}
    led = out["trainset.exam_gen.ledger"]
    led["edits"] = {
        "gen": {
            "received": gb.received,
            "accepted": sum(gb.gen_kinds.values()),
            "by_gen_kind": dict(sorted(gb.gen_kinds.items())),
        }
    }
    led["pool_missing"] = len(gb.pool_missing)
    # EG2b: 참 보기 판정을 통과하지 못한 풀 문장 — 참 후보에 들기 전에 빠져 sent_found 밖이라 in 에 더해 닫음(판정을 쓰지 않는 실행은 칸 없음)
    # 이름 no_vetted_record = 「참 보기 판정을 통과한 거짓 레코드의 닻이 아님」 — 판정 탈락뿐 아니라 판정은 통과했으나 거짓이 채택되지 않은 닻·고르지 않은 닻도 듦(data-engineer EG2b)
    nv = int(gb.o.sent_dropped.get("no_vetted_record", 0))
    if gb.vetted:
        led["sentences"]["in"] += nv
        led["sentences"]["dropped"]["no_vetted_record"] = nv
    rv = out["trainset.exam_gen.review"]
    rv["pending"] = sorted(set(KINDS) - set(review.adopted) - set(review.failed))
    out["trainset.exam_gen.false_use"] = {"received": gb.received} | {
        n: int(gb.false_use.get(n, 0)) for n in FALSE_USE
    }
    subj = Counter(r["meta"]["exam"]["subject"] for r in recs)
    out["trainset.exam_gen.subjects"] = dict(out.get("trainset.exam_gen.subjects") or {}) | {
        "by_subject": {s: int(subj.get(s, 0)) for s in EP.EG_SUBJECTS_V1}
    }
    out["trainset.rule_version"] = rules_of(gb.family)
    out["trainset.ledger"] = base["trainset.ledger"]
    return out
