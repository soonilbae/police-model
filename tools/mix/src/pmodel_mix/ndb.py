# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(G·NR·FN·NN)
"""다섯 평가 몫 근접 지문 차단 `ndb-1` · 학습 쪽 줄기·보기 꺼내기 `ndb-text-1`(docs/tools/mix.md §54 — 판 15, 구현 회차 MX-ndb).

1. **지문 목록**(eval `leakprint` 산출 — 타입 `eval_leak_fingerprints`, eval.md §48·§50·§52): `load_list` 가 시작 전 검사 둘을 셈 —
   `inputs.leak_list_parts`(몫 정확히 다섯 `LEAK_PARTS_V1` · 몫마다 items = expected = 줄 셈 · 몫 안 eval_ref 유일 · `list.json.rule = "leakprint-1b"` ·
   `list.json.near_dup` 다섯 칸 · 규칙 표(`rules`)가 이 사본의 정규화·조각·밴드 판과 같음) · `inputs.leak_list_no_text`(줄 키가 정확히 다섯 — 글 칸 없음).
   짧은 글 문턱은 목록 머리 `near_dup` 하나만 씀(설정 잎 `holdout.near_dup` 을 따로 읽지 않음 — §54.1).
2. **판정 `ndb-1`** = 봉인 도구 pbench `gen.near_human`(final_gen 의 근접 판정) **그대로** — `nearcopy/`(pbench 소스 사본, sha 대조).
   적중 = ⓐ 대조 글 변형(줄기 원글·틀 조각 뗀 줄기 × 정렬한 보기 붙인 꼴·보기 없는 꼴)의 완전 일치 열쇠가 목록에 있음, 또는
   ⓑ 목록 한 줄과 밴드 열쇠 일치 ≥ 3 이고 길이 비 ≥ 0.5 — 짧은 글(`near.skip_reason`)은 ⓑ 를 하지 않음. 판정은 `near_human` 의 참·거짓만 쓰고,
   measure 의 몫·꼴(exact·band) 가름은 같은 조건을 다시 센 `Judge.explain`(판정과 어긋나면 내부 오류 — 조용히 셈을 바꾸지 않음).
3. **`ndb-text-1`**(§54.1): ① 구조 칸이 있으면 그것 — `meta.qa.question`(blend 문답은 null 이면 `meta.qa.instruction`)과 보기 칸
   (`meta.qa.options[].text` — trainset 지시학습 기록 · 규칙 문답은 기록 `qa.options`) ② 없으면 사용자 턴마다 고정 지시 글(`NDB_INSTRUCTIONS_V1` —
   eval render-7 지시·답 꼴 지시 ans-inst-1 · trainset 답 꼴 꼬리 넷의 사본)·「질문:」 머리를 떼고, 보기 표지 줄(`NDB_OPTION_MARKS_V1`)을 보기로,
   나머지를 줄기로 ③ 보기가 없으면 줄기만. 기록에 대조할 글이 하나도 없으면 대조 불가(`unscannable`) — 호출자가 기록을 뺌(§54.2).
4. 받는 쪽 respgen `qverify` 가 꽂을 인터페이스: `NdbRule(lst).hit(question, options)` → (exact | band, 몫) | None · `ndb_rule(lst, text)` → (적중, 사유).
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

from .nearcopy import final as FN
from .nearcopy import gen as G
from .nearcopy import near as NR
from .nearcopy import norm as NN
from .shards import iter_shards

RULE = "ndb-1"
TEXT_RULE = "ndb-text-1"
MEASURE = "mix.near_block"
RESIDUAL_CHECK = "mix.near_block_residual"
LEAK_TYPE = "eval_leak_fingerprints"
#: 받는 지문 목록 판(list.json rule — eval.md §52 ② · D2-1063: 옛 「leakprint-1」 목록은 거부 — mix.md §54.2)
LEAK_LIST_RULE_V1 = "leakprint-1b"
#: 몫 이름과 기대 수(eval.md §48.1 계약 상수 LEAK_PARTS_V1 — 이름의 정본은 그 표)
LEAK_PARTS_V1: dict[str, int] = {
    "dev_299": 299,
    "frozen_dev_505": 505,
    "sealed_418": 418,
    "sealed_996": 996,
    "aux_1000": 1000,
}
LEAK_LINE_KEYS = ("part", "eval_ref", "len_norm", "exact_key", "bands")
NEAR_DUP_KEYS = (
    "exact_max_chars",
    "jaccard_from_chars",
    "jaccard",
    "short_min_words",
    "answer_token_vocab",
)
#: 목록 rules 가운데 이 사본의 판정에 쓰는 판(다르면 밴드 열쇠가 어긋나 적중이 조용히 0 — 시작 전 거부)
RULES_EXPECTED: dict[str, Any] = {
    "norm": NN.NORM_VERSION,
    "shingle": {"unit": "char", "n": NR.SHINGLE_N},
    "bands": NR.BANDS,
    "rows": NR.ROWS,
}

# ───────────────────────────── ndb-text-1 계약 상수 ─────────────────────────────

#: 사용자 턴에서 떼는 고정 지시 글(출처 상수 → 글 — 사본. 같은 글인지는 시험 tests/test_mix_ndb.py 가 출처 소스와 대조).
#: 줄 단위로 뗌(앞뒤 공백을 뗀 줄이 앞뒤 공백을 뗀 이 글과 같으면). eval render-7 의 사용자 턴 = GEN_INST_V1 + 「질문: …」 + 보기 줄 + ANS_INST_V1.
NDB_INSTRUCTIONS_V1: dict[str, str] = {
    "eval:genscore.GEN_INST_V1": "다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오.",
    "eval:genscore.ANS_INST_V1": "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오.",
    "trainset:doctasks.RL_TAIL": "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오.",
    "trainset:calctasks.RL_TAIL": "\n\n마지막 줄에 「답: YYYY-MM-DD」 꼴로 날짜를 적으십시오.",
    "trainset:qatasks.SET_RL_TAIL": "\n\n마지막 줄에 「답: <항목>, <항목>, …」 꼴로 적으십시오.",
    "trainset:qatasks.ISSUE_RL_TAIL": "\n\n마지막 줄에 「답: 판단: 긍정|부정 / 참조조문: <법령 이름 제N조>, …」 꼴로 적으십시오.",
    # 판 16 회차 MX-qg(mix.md §54.1 「계약 질문 — O/X 지시 글 상수」 (가) · D2-1105): respgen O/X 사용자 턴의 지시 줄(「질문: 」 머리 뒤 — split_turn 이 머리를 뗀 뒤에도 대조)
    "respgen:qvprompt.QV_OX_STEM_V1": "다음 진술이 옳으면 O, 틀리면 X 를 고르십시오.",
}
#: 위 표의 고정 기록(정규 JSON — 키 정렬·공백 없음 · UTF-8 의 sha256). 표만 고치고 기록을 안 고치면 시험이 잡음
NDB_INSTRUCTIONS_SHA256_V1 = "9cd505975cc7295970b5e562a3acb7dd0e5c6ab6bbdf1ac6832ec4fa3b27af3f"  # 판 16 MX-qg: QV_OX_STEM_V1 한 줄 더함(D2-1105)
#: 답 꼴 꼬리의 일반 꼴(위 표 밖의 같은 꼴 꼬리 — 「마지막 줄에 「답: …」 …」 한 줄)
_TAIL = re.compile(r"^마지막 줄에 「답:[^」]*」[^\n]*$")
#: 「질문:」 머리(render-7 · trainset 틀의 질문 줄)
QUESTION_HEAD = "질문:"
#: 보기 표지 줄(계약 상수 — §54.1 「A.」·「①」·「1)」·「(가)」): 로마 대문자 A–J·숫자 1–2 자리 + 「.」·「)」 + 공백 · 둥근 숫자 ①–⑳ · 괄호 가나다(가–하 열네 자)
NDB_OPTION_MARKS_V1 = r"^(?:(?:[A-J]|[0-9]{1,2})[.)][ \t]+|[①-⑳][ \t]*|\((?:가|나|다|라|마|바|사|아|자|차|카|타|파|하)\)[ \t]*)"
_OPT = re.compile(NDB_OPTION_MARKS_V1 + r"(?P<t>\S.*)$")


def instructions_sha256(table: Mapping[str, str] = NDB_INSTRUCTIONS_V1) -> str:
    return hashlib.sha256(
        json.dumps(dict(table), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


_INSTR_LINES = frozenset(v.strip() for v in NDB_INSTRUCTIONS_V1.values())


# ───────────────────────────── 지문 목록 ─────────────────────────────


@dataclass(frozen=True)
class NearDup:
    """짧은 글 문턱(list.json near_dup — 출처 = 색인을 지은 pbench 실행의 params.near_dup). `near.skip_reason`·`near_human` 이 읽는 꼴."""

    exact_max_chars: Any
    jaccard_from_chars: Any
    jaccard: Any
    short_min_words: Any
    answer_token_vocab: Any

    def missing(self) -> list[str]:
        return [k for k in NEAR_DUP_KEYS if getattr(self, k) is None]

    @classmethod
    def of(cls, d: Mapping[str, Any] | NearDup | None) -> NearDup:
        if isinstance(d, NearDup):
            return d
        d = d or {}
        return cls(**{k: d.get(k) for k in NEAR_DUP_KEYS})


@dataclass
class LeakList:
    content_id: str
    parts: dict[str, dict[str, Any]]
    rows: list[dict[str, Any]] = field(default_factory=list)
    rules: dict[str, Any] | None = None
    near_dup: NearDup | None = None


def _near_dup_problem(nd: Any) -> str | None:
    if not isinstance(nd, Mapping):
        return f"list.json near_dup 이 없음({type(nd).__name__})"
    if set(nd) != set(NEAR_DUP_KEYS):
        return f"list.json near_dup 칸 {sorted(nd)} ≠ {list(NEAR_DUP_KEYS)}"
    if any(nd[k] is None for k in NEAR_DUP_KEYS):
        return f"list.json near_dup 에 빈(null) 칸 {[k for k in NEAR_DUP_KEYS if nd[k] is None]}"
    ok = (
        type(nd["exact_max_chars"]) is int
        and type(nd["jaccard_from_chars"]) is int
        and type(nd["short_min_words"]) is int
        and isinstance(nd["jaccard"], (int, float))
        and not isinstance(nd["jaccard"], bool)
        and 0 < nd["jaccard"] <= 1
        and isinstance(nd["answer_token_vocab"], list)
        and all(isinstance(x, str) for x in nd["answer_token_vocab"])
    )
    return None if ok else "list.json near_dup 값의 꼴이 다름(정수·(0,1] 비율·글 목록)"


def _rules_problem(rules: Any) -> str | None:
    if not isinstance(rules, Mapping):
        return "list.json rules 가 없음"
    bad = {k: rules.get(k) for k, v in RULES_EXPECTED.items() if rules.get(k) != v}
    if bad:
        return f"list.json rules {bad} 가 이 도구 사본의 판 {RULES_EXPECTED} 과 다름(밴드 열쇠가 어긋나 적중이 조용히 0 이 됨)"
    tm = rules.get("tmpl")
    if tm is not None and not (isinstance(tm, Mapping) and tm.get("rule") == NR.TMPL_RULE):
        return f"list.json rules.tmpl.rule {tm.get('rule') if isinstance(tm, Mapping) else tm!r} ≠ {NR.TMPL_RULE!r}"
    return None


def load_list(d: Path, content_id: str) -> tuple[LeakList | None, list[tuple[str, str]]]:
    """지문 목록을 읽고 시작 전 검사 둘(inputs.leak_list_parts · inputs.leak_list_no_text)의 어긋남을 모두 모음 — (목록 | None, [(검사, 글)]).
    글에는 문항 글·eval_ref 를 싣지 않음(수·칸 이름만)."""
    f: list[tuple[str, str]] = []
    tail = " — eval leakprint 의 승인 판을 받아 같은 명령"
    try:
        doc = json.loads((Path(d) / "list.json").read_text(encoding="utf-8"))
        rows = list(iter_shards(Path(d) / "items"))
    except (OSError, ValueError) as e:
        return None, [("inputs.leak_list_parts", f"지문 목록을 읽지 못합니다: {e}{tail}")]
    if not isinstance(doc, Mapping):
        return None, [("inputs.leak_list_parts", f"list.json 이 객체가 아님{tail}")]
    rule = doc.get("rule")
    if rule != LEAK_LIST_RULE_V1:
        f.append(
            (
                "inputs.leak_list_parts",
                f"지문 목록 판 불일치: list.json rule = {rule!r} — 이 도구는 {LEAK_LIST_RULE_V1!r} 판만 받습니다"
                f"(열린 몫 식별식·대조 글이 바뀐 판 · eval.md §52 ②){tail}",
            )
        )
    if (why := _near_dup_problem(doc.get("near_dup"))) is not None:
        f.append(
            (
                "inputs.leak_list_parts",
                f"{why} — 짧은 글 문턱의 출처가 없어 판정할 수 없습니다(eval.md §50 ②){tail}",
            )
        )
    if (why := _rules_problem(doc.get("rules"))) is not None:
        f.append(("inputs.leak_list_parts", f"{why}{tail}"))
    parts = doc.get("parts") if isinstance(doc.get("parts"), Mapping) else {}
    if set(parts) != set(LEAK_PARTS_V1):
        f.append(
            (
                "inputs.leak_list_parts",
                f"지문 목록의 몫 {sorted(parts)} 이 다섯 몫 {sorted(LEAK_PARTS_V1)} 과 다릅니다{tail}",
            )
        )
    by_part: Counter[str] = Counter(str(r.get("part")) for r in rows)
    refs: dict[str, Counter[str]] = {}
    for r in rows:
        refs.setdefault(str(r.get("part")), Counter())[str(r.get("eval_ref"))] += 1
    for name, want in LEAK_PARTS_V1.items():
        p = parts.get(name) if isinstance(parts.get(name), Mapping) else {}
        items, exp = p.get("items"), p.get("expected")
        dup = sum(n - 1 for n in (refs.get(name) or Counter()).values() if n > 1)
        if items != want or exp != want or by_part.get(name, 0) != want or dup:
            f.append(
                (
                    "inputs.leak_list_parts",
                    f"몫 {name}: items {items} · expected {exp} · 줄 {by_part.get(name, 0)} · 중복 {dup} — 기대 {want}(LEAK_PARTS_V1). "
                    f"몫이 빠졌거나 수가 모자란 목록은 받지 않습니다{tail}",
                )
            )
    if extra := sorted(set(by_part) - set(LEAK_PARTS_V1)):
        f.append(
            ("inputs.leak_list_parts", f"지문 목록에 모르는 몫 {extra} 의 줄이 있습니다{tail}")
        )
    nbad = sum(1 for r in rows if not isinstance(r, Mapping) or set(r) != set(LEAK_LINE_KEYS))
    if nbad:
        f.append(
            (
                "inputs.leak_list_no_text",
                f"지문 목록 줄 {nbad} 의 키가 정확히 {list(LEAK_LINE_KEYS)} 이 아닙니다 — 글 칸이 섞인 목록은 받지 않습니다{tail}",
            )
        )
    else:
        shape = sum(
            1
            for r in rows
            if not (
                isinstance(r["exact_key"], str)
                and type(r["len_norm"]) is int
                and isinstance(r["bands"], list)
                and all(type(b) is int for b in r["bands"])
            )
        )
        if shape:
            f.append(
                (
                    "inputs.leak_list_no_text",
                    f"지문 목록 줄 {shape} 의 값 꼴이 다릅니다(exact_key 글 · len_norm 정수 · bands 정수 목록){tail}",
                )
            )
    if f:
        return None, f
    return LeakList(
        content_id,
        {k: dict(v) for k, v in parts.items()},
        rows,
        dict(doc["rules"]),
        NearDup.of(doc["near_dup"]),
    ), []


# ───────────────────────────── 판정 ndb-1 ─────────────────────────────


def _item(question: str, options: Sequence[str]) -> dict[str, Any]:
    """near_human 이 받는 문항 꼴 — 학습 쪽 글은 정답·제목을 쓰지 않음(사람 저작 차단목록 열쇠 human_keys 는 빈 집합)."""
    return {
        "prompt": {"question": question, "options": [{"text": o} for o in options]},
        "answer": {"text": ""},
    }


class Judge:
    """지문 목록 하나에 대한 판정기. `hit` = (꼴 exact | band, 맞은 몫들 — LEAK_PARTS_V1 순) 또는 None."""

    def __init__(self, rows: list[dict[str, Any]], rules: Any, near_dup: Any) -> None:
        self.idx = G.NearIdx(rows, rules if isinstance(rules, dict) else dict(rules or {}))
        self.nd = NearDup.of(near_dup)
        self.part = [str(r.get("part")) for r in rows]
        self.by_exact: dict[str, list[int]] = {}
        for i, r in enumerate(rows):
            self.by_exact.setdefault(str(r["exact_key"]), []).append(i)

    @classmethod
    def of(cls, lst: Any) -> Judge:
        return cls(list(lst.rows), lst.rules, lst.near_dup)

    def verdict(self, question: str, options: Sequence[str]) -> bool:
        """판정 — pbench gen.near_human(공용 사본) 그대로."""
        return bool(G.near_human(_item(question, options), self.idx, set(), self.nd))

    def explain(self, question: str, options: Sequence[str]) -> tuple[str, set[int]] | None:
        """near_human 과 같은 조건을 끝까지 셈(첫 적중에서 멈추지 않음) — 맞은 목록 줄 번호와 꼴(완전 일치가 하나라도 있으면 exact)."""
        it = _item(question, options)
        q_raw, opts_raw = question, list(options)
        exact: set[int] = set()
        for exam in (True, False):
            exact.update(self.by_exact.get(FN.compare_key(q_raw, opts_raw, exam=exam), ()))
        band: set[int] = set()
        nd = self.nd
        if not (
            nd is None
            or nd.missing()
            or not self.idx.has_bands
            or NR.skip_reason(q_raw, opts_raw, nd) is not None
        ):
            for text, L, bands in G.gen_variants(it, self.idx):  # noqa: N806 — 출처의 기호
                exact.update(self.by_exact.get(NR.exact_key(text), ()))
                hits: dict[int, int] = {}
                for b in bands or ():
                    for e in self.idx.by_band.get(b, ()):
                        hits[e] = hits.get(e, 0) + 1
                for e, n in hits.items():
                    le = self.idx.entries[e]["len_norm"]
                    if n >= NR.GEN_MIN_BAND_HITS and min(L, le) >= NR.GEN_LEN_RATIO * max(L, le, 1):
                        band.add(e)
        if exact:
            return "exact", exact | band
        if band:
            return "band", band
        return None

    def hit(self, question: str, options: Sequence[str]) -> tuple[str, list[str]] | None:
        v = self.verdict(question, options)
        ex = self.explain(question, options)
        if v != (ex is not None):
            raise RuntimeError(
                f"ndb-1 판정(near_human {v})과 셈(explain {ex is not None})이 어긋남 — 사본·셈 결함(시험 test_mix_ndb)"
            )
        if ex is None:
            return None
        parts = {self.part[e] for e in ex[1]}
        return ex[0], [
            p for p in (*LEAK_PARTS_V1, *sorted(parts - set(LEAK_PARTS_V1))) if p in parts
        ]


# ───────────────────────────── ndb-text-1 ─────────────────────────────


@dataclass(frozen=True)
class Text:
    question: str
    options: tuple[str, ...]
    struct: bool  # 구조 칸(meta.qa) 에서 — 거짓이면 사용자 턴 전체에서 지시를 떼어 지음
    norm_len: int  # 정규화 뒤 글자 수(줄기 + 보기 — 틀 조각 떼기 전)


def _nonempty(x: Any) -> str | None:
    return x if isinstance(x, str) and x.strip() else None


def _opts_of(xs: Any) -> tuple[str, ...]:
    out = []
    for o in xs if isinstance(xs, list) else ():
        t = o.get("text") if isinstance(o, Mapping) else o
        if isinstance(t, str) and t.strip():
            out.append(t)
    return tuple(out)


def _text(q: str, opts: Sequence[str], struct: bool) -> Text:
    return Text(q, tuple(opts), struct, len(NN.norm(q)) + sum(len(NN.norm(o)) for o in opts))


def split_turn(text: str) -> tuple[str, tuple[str, ...]]:
    """사용자 턴 하나 → (줄기, 보기들) — 고정 지시 줄·답 꼴 꼬리 줄을 떼고 「질문:」 머리를 떼고 보기 표지 줄을 보기로(ndb-text-1 ②③)."""
    stem: list[str] = []
    opts: list[str] = []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s or s in _INSTR_LINES or _TAIL.match(s):
            continue
        if s.startswith(QUESTION_HEAD):
            s = s[len(QUESTION_HEAD) :].strip()
            if not s or s in _INSTR_LINES:  # 「질문: <고정 지시>」 줄(respgen O/X — QV_OX_STEM_V1)
                continue
        if (m := _OPT.match(s)) is not None:
            opts.append(m.group("t").strip())
            continue
        stem.append(s)
    return "\n".join(stem), tuple(opts)


def user_turns(rec: Mapping[str, Any]) -> list[str]:
    """기록의 사용자 턴 글(비지 않은 것) — 지시학습·rl 과제 = messages, 선호 쌍 = prompt(bm-1 과 같은 자리)."""
    msgs = rec.get("messages") if isinstance(rec.get("messages"), list) else rec.get("prompt")
    out = []
    for m in msgs if isinstance(msgs, list) else ():
        if isinstance(m, Mapping) and m.get("role") == "user" and _nonempty(m.get("content")):
            out.append(str(m["content"]))
    return out


MODES = ("turns", "qa")


def qgen_options(rec: Mapping[str, Any]) -> tuple[str, ...] | None:
    """respgen qgen 계열 기록(meta.qgen 이 있음 — qgen_verified_jsonl · qgen_sft_jsonl)의 보기 구조 칸 `meta.gen.options[].text`
    (판 16 §54.1 「소비자 의무 — qgen 산출의 보기 복원」 · respgen.md §35.14 생산자 의무). qgen 기록이 아니면 None — 다른 기록의 꺼내기는 판 15 그대로.
    질문은 `meta.qa.question`(줄기 — 장면이 있으면 장면 + 질문 · O/X 는 지시 없는 진술 · 단답은 질문) 그대로라 보기만 여기서 복원."""
    meta = rec.get("meta") if isinstance(rec.get("meta"), Mapping) else {}
    if not isinstance(meta.get("qgen"), Mapping):
        return None
    g = meta.get("gen") if isinstance(meta.get("gen"), Mapping) else {}
    return _opts_of(g.get("options"))


def record_texts(rec: Mapping[str, Any], mode: str = "turns") -> list[Text]:
    """ndb-text-1 — 기록 하나의 대조 글들. mode turns = 지시학습·rl 기록(구조 칸 → 없으면 사용자 턴마다) · qa = blend 문답 기록
    (`meta.qa.question` → null 이면 `meta.qa.instruction` · 보기 = `meta.qa.options` → 없으면 규칙 문답 `qa.options`). 빈 목록 = 대조 불가."""
    meta = rec.get("meta") if isinstance(rec.get("meta"), Mapping) else {}
    qa = meta.get("qa") if isinstance(meta.get("qa"), Mapping) else {}
    qg_opts = qgen_options(rec)
    if mode == "qa":
        q = _nonempty(qa.get("question")) or _nonempty(qa.get("instruction"))
        if q is None:
            return []
        opts = _opts_of(qa.get("options"))
        if not opts and isinstance(rec.get("qa"), Mapping):
            opts = _opts_of(rec["qa"].get("options"))
        if not opts and qg_opts is not None:
            opts = qg_opts
        return [_text(q, opts, True)]
    q = _nonempty(qa.get("question"))
    if q is not None:
        opts = _opts_of(qa.get("options"))
        if not opts and qg_opts is not None:
            opts = qg_opts
        return [_text(q, opts, True)]
    out = []
    for t in user_turns(rec):
        stem, opts = split_turn(t)
        if stem or opts:
            out.append(_text(stem, opts, False))
    return out


# ───────────────────────────── 셈 · measure ─────────────────────────────


def _dist(xs: list[int]) -> dict[str, int | None]:
    """{p50(아래 중앙값), max} — 값이 없으면 null(0 이 아님)."""
    if not xs:
        return {"p50": None, "max": None}
    s = sorted(xs)
    return {"p50": s[(len(s) - 1) // 2], "max": s[-1]}


@dataclass
class Tally:
    """기록마다 scan → 처분(None = 통과 · "hit" · "unscannable"). measure mix.near_block 의 재료."""

    judge: Judge
    mode: str = "turns"
    checked_records: int = 0
    checked_texts: int = 0
    unscannable: int = 0
    exact: int = 0
    band: int = 0
    by_part: Counter = field(default_factory=Counter)
    by_source: Counter = field(default_factory=Counter)
    unscannable_by_source: Counter = field(default_factory=Counter)
    lens: list[int] = field(default_factory=list)
    hit_lens: list[int] = field(default_factory=list)
    nostruct_records: int = 0
    nostruct_lens: list[int] = field(default_factory=list)

    def scan(self, rec: Mapping[str, Any], source: str) -> str | None:
        self.checked_records += 1
        texts = record_texts(rec, self.mode)
        if not texts:
            self.unscannable += 1
            self.unscannable_by_source[source] += 1
            self.by_source[source] += 1
            return "unscannable"
        if any(not t.struct for t in texts):
            self.nostruct_records += 1
        kind: str | None = None
        parts: set[str] = set()
        for t in texts:
            self.checked_texts += 1
            self.lens.append(t.norm_len)
            if not t.struct:
                self.nostruct_lens.append(t.norm_len)
            h = self.judge.hit(t.question, t.options)
            if h is not None:
                self.hit_lens.append(t.norm_len)
                kind = "exact" if "exact" in (kind, h[0]) else h[0]
                parts.update(h[1])
        if kind is None:
            return None
        if kind == "exact":
            self.exact += 1
        else:
            self.band += 1
        for p in parts:
            self.by_part[p] += 1
        self.by_source[source] += 1
        return "hit"

    @property
    def hits(self) -> int:
        return self.exact + self.band

    def measure(self, lst: LeakList) -> dict[str, Any]:
        """mix.near_block(§54.4) — 문항 id·글·eval_ref 없음. by_source = 뺀 기록(적중 + 대조 불가)의 원천(meta.source)별 수."""
        return {
            "rule": RULE,
            "text_rule": TEXT_RULE,
            "list_content_id": lst.content_id,
            "parts": {k: int((lst.parts.get(k) or {}).get("items", 0)) for k in LEAK_PARTS_V1},
            "checked_records": self.checked_records,
            "checked_texts": self.checked_texts,
            "unscannable": self.unscannable,
            "hits": {
                "by_part": {k: int(self.by_part.get(k, 0)) for k in LEAK_PARTS_V1},
                "exact": self.exact,
                "band": self.band,
            },
            "dropped": self.hits + self.unscannable,
            "by_source": dict(sorted(self.by_source.items())),
            "unscannable_by_source": dict(sorted(self.unscannable_by_source.items())),
            "train_text_len": _dist(self.lens),
            "hit_train_text_len": _dist(self.hit_lens),
            "turn_scanned_no_struct": {
                "records": self.nostruct_records,
                "norm_len": _dist(self.nostruct_lens),
            },
        }


def residual(
    judge: Judge, recs: Iterable[Mapping[str, Any]], mode: str = "turns"
) -> tuple[int, int, int]:
    """사후 검사 mix.near_block_residual 의 다시 셈 — (본 기록, 적중 남음, 대조 불가 남음)."""
    n = hit = bad = 0
    for r in recs:
        n += 1
        texts = record_texts(r, mode)
        if not texts:
            bad += 1
        elif any(judge.hit(t.question, t.options) is not None for t in texts):
            hit += 1
    return n, hit, bad


def measure_problems(meas: Any, lst: LeakList, dropped_ledger: int | None = None) -> list[str]:
    """measure 칸의 닫힘 — 판 식별자·몫 수·dropped = 적중 + 대조 불가 · 몫별 적중 ≤ 적중 · (장부를 주면) dropped ≤ 장부 차단 탈락."""
    if not isinstance(meas, Mapping):
        return [f"measure {MEASURE} 가 없음"]
    out = []
    if meas.get("rule") != RULE or meas.get("text_rule") != TEXT_RULE:
        out.append(f"{MEASURE}.rule·text_rule = {meas.get('rule')}·{meas.get('text_rule')}")
    if meas.get("list_content_id") != lst.content_id:
        out.append(
            f"{MEASURE}.list_content_id {meas.get('list_content_id')} ≠ 받은 지문 목록 {lst.content_id}"
        )
    h = meas.get("hits") or {}
    tot = int(h.get("exact", 0)) + int(h.get("band", 0))
    if meas.get("dropped") != tot + int(meas.get("unscannable", 0)):
        out.append(
            f"{MEASURE}.dropped {meas.get('dropped')} ≠ 적중 {tot} + 대조 불가 {meas.get('unscannable')}"
        )
    if any(int(v) > tot for v in (h.get("by_part") or {}).values()):
        out.append(f"{MEASURE}.hits.by_part 의 값이 적중 수 {tot} 보다 큼")
    if sum((meas.get("by_source") or {}).values()) != meas.get("dropped"):
        out.append(f"{MEASURE}.by_source 합 ≠ dropped {meas.get('dropped')}")
    if dropped_ledger is not None and int(meas.get("dropped", 0)) > dropped_ledger:
        out.append(
            f"{MEASURE}.dropped {meas.get('dropped')} > 장부 차단 탈락 {dropped_ledger}(근접 차단은 사유 blocklist 로 셈)"
        )
    return out


def pairs_ordered_sha256(pairs: Iterable[tuple[str, str]]) -> str:
    """(출처, id) 쌍을 **학습 입력 순서 그대로** 「<from>:<id>」 로 적어 「\\n」 으로 이은 UTF-8 의 sha256 — 두 교사 갈래 비교·재사용의 근거
    (final_pairs_ordered_sha256 · allowed_pairs_ordered_sha256 — plan-reviewer 141636Z ①). 순서·출처가 다르면 다른 값. from ∈ {base, replay}."""
    return hashlib.sha256("\n".join(f"{fr}:{i}" for fr, i in pairs).encode("utf-8")).hexdigest()


def pairs_set_sha256(pairs: Iterable[tuple[str, str]]) -> str:
    """순서 무관 보조 — 「<from>:<id>」 를 정렬해 이은 sha256(allowed_ids_sha256)."""
    return pairs_ordered_sha256(sorted(pairs, key=lambda p: f"{p[0]}:{p[1]}"))


def ids_sha256(ids: Iterable[str]) -> str:
    """기록 id 정렬 목록의 sha256 — 「\\n」 으로 이은 UTF-8(final_ids_sha256 · allowed_ids_sha256 의 식, §54.3)."""
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


# ───────────────────────────── respgen qverify 인터페이스(§35.13 ③) ─────────────────────────────


class NdbRule:
    """respgen `qvleak.NdbRule` 자리에 꽂는 판정기 — `NdbRule(lst)`(lst 는 rows·rules·near_dup 칸을 가진 목록 — near_dup 은 dict 도 받음),
    `hit(question, options)` → (적중 꼴 exact | band, 첫 몫(LEAK_PARTS_V1 순)) 또는 None. `name` 은 산출 머리에 적는 규칙 이름."""

    name = RULE

    def __init__(self, lst: Any) -> None:
        self.lst = lst
        self.near_dup = dict(vars(NearDup.of(getattr(lst, "near_dup", None))))
        self.judge = Judge(list(lst.rows), lst.rules, NearDup.of(lst.near_dup))

    def hit(self, question: str, options: Sequence[str]) -> tuple[str, str] | None:
        h = self.judge.hit(question, options)
        return None if h is None else (h[0], h[1][0])


def ndb_rule(lst: Any, text: str) -> tuple[bool, str]:
    """사용자 턴 글 하나 → (적중, 사유) — ndb-text-1 ②③(구조 칸 없음)으로 줄기·보기를 꺼내 ndb-1 로 판정.
    사유 = 「exact:<몫,…>」·「band:<몫,…>」·「no_text」(대조할 글 없음 — 받는 쪽이 넣지 않음)·「miss」."""
    stem, opts = split_turn(text)
    if not stem and not opts:
        return True, "no_text"
    h = Judge(list(lst.rows), lst.rules, lst.near_dup).hit(stem, opts)
    return (False, "miss") if h is None else (True, f"{h[0]}:{','.join(h[1])}")
