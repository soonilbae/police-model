# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, N812 — 길이 L(계약 문안의 기호), 모듈 한 글자 별칭(F·K)
"""`qverify` 의 누출·차단·용도 간 겹침(respgen.md §35.13 ①′·③ · mix.md §54 · eval.md §48 — 구현 회차 R-qg2).

1. **지문 목록**(eval `leakprint` 산출 `eval_leak_fingerprints` — 타입이 아직 타입 사전에 없음, EV-leak 회차): `load_leak_list` 가 시작 전 검사
   `inputs.leak_list_parts`(몫 정확히 다섯 `LEAK_PARTS_V1` · 몫마다 items = expected = 줄 셈 · 몫 안 eval_ref 유일) ·
   `inputs.leak_list_no_text`(줄 키가 정확히 다섯 — 글 칸 없음)를 셈(mix §54.2 와 같은 이름·글).
2. **판정 함수 `ndb-1`**(mix §54.1 — pbench `gen.near_human` 공용 사본): **원본(mix MX-ndb 사본)이 아직 없다** — 이 모듈은 인터페이스(`NdbRule`)만
   두고 기본값은 「없음」이라 시작 전 검사 `inputs.leak_rule` 이 시작을 막는다(조용히 0 적중을 내지 않음). 시험은 손잡이
   `PMODEL_RESPGEN_FAKE_NDB=1` 로 완전 일치만 보는 가짜 규칙(`fake-ndb-0` — 산출 머리 leak.rule 에 그 이름이 남음)을 씀.
   MX-ndb 가 공용 사본을 내면 `NDB_RULE` 자리에 그 사본(sha 대조 시험과 함께)을 꽂는다.
3. **차단목록 파생 층**(pbench holdout `blocklist` — norm-1 열쇠): 질문 글·질문+정답 열쇠가 파생 층에 있으면 적중(qagen `eval_hit` 사본 규칙).
4. **용도 간 겹침 `qv-xmode-1`**: 질문 열쇠(지시 글·보기 표지를 뗀 질문 줄기의 norm-1) · 사실 열쇠(source_doc_id | norm-1(근거 문장)).
   줄기 꺼내기는 mix `ndb-text-1` 과 같은 뜻이어야 하나 그 사본도 아직 없어 이 모듈의 `QV_STEM_V1` 로 둠(〔R-qg2 보고〕).
"""

from __future__ import annotations

import hashlib
import os
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from ._qagen import qakit as K

#: 몫 이름과 기대 수(eval.md §48.1 계약 상수 LEAK_PARTS_V1 — 이름의 정본은 그 표)
LEAK_PARTS_V1: dict[str, int] = {
    "dev_299": 299,
    "frozen_dev_505": 505,
    "sealed_418": 418,
    "sealed_996": 996,
    "aux_1000": 1000,
}
LEAK_LINE_KEYS = ("part", "eval_ref", "len_norm", "exact_key", "bands")
LEAK_TYPE = "eval_leak_fingerprints"
#: 받는 지문 목록 판(list.json rule — eval.md §48.1 · §52 ② D2-1063: 열린 몫 식별식·대조 글이 바뀐 판. 옛 "leakprint-1" 목록은 거부 — respgen §35.13 ③)
LEAK_LIST_RULE_V1 = "leakprint-1b"
#: list.json near_dup 다섯 칸(짧은 글 문턱 — 출처 = 그 near_index 를 지은 pbench 실행의 resolved params near_dup · eval.md §50 ② — 설정 잎을 따로 읽지 않음)
NEAR_DUP_KEYS = (
    "exact_max_chars",
    "jaccard_from_chars",
    "jaccard",
    "short_min_words",
    "answer_token_vocab",
)
FAKE_NDB_ENV = "PMODEL_RESPGEN_FAKE_NDB"
QV_STEM_V1 = "qv-stem-1"
XMODE_RULE = "qv-xmode-1"
BL_SEP = "␞"  # pbench norm.SEP(질문 ␞ 정답)


# ───────────────────────────── 지문 목록 ─────────────────────────────


@dataclass
class LeakList:
    content_id: str
    parts: dict[str, Any]
    rows: list[dict[str, Any]] = field(default_factory=list)
    rules: dict[str, Any] | None = None
    near_dup: dict[str, Any] | None = None  # 짧은 글 문턱 — NdbRule 이 받음(§35.13 ③ · eval §50 ②)


def load_leak_list(inp: F.Input) -> tuple[LeakList | None, list[F.Finding]]:
    """inputs.leak_list_parts · inputs.leak_list_no_text(mix §54.2 와 같은 이름) · inputs.leak_rule(목록 판 rule · 짧은 글 문턱 near_dup) — 실패를 모두 모음."""
    f: list[F.Finding] = []
    try:
        doc = F.read_json(inp.dir / "list.json")
        rows = list(F.iter_shards(inp.dir / "items"))
    except (OSError, ValueError) as e:
        return None, [
            F.Finding(
                "inputs.leak_list_parts",
                "input_invalid",
                f"지문 목록 {inp.name} 을 읽지 못합니다: {e}",
            )
        ]
    rule = doc.get("rule") if isinstance(doc, Mapping) else None
    if rule != LEAK_LIST_RULE_V1:
        f.append(F.Finding("inputs.leak_rule", "input_invalid",
                           f"지문 목록 판 불일치: list.json rule = {rule!r} — 이 도구는 {LEAK_LIST_RULE_V1!r} 판만 받습니다(열린 몫 식별식·대조 글이 바뀐 판 · eval.md §52 ②). "
                           "eval leakprint 를 지금 판으로 다시 지은 승인 산출을 leak_list 로 걸고 같은 명령"))  # fmt: skip
    nd = doc.get("near_dup") if isinstance(doc, Mapping) else None
    if (
        not isinstance(nd, Mapping)
        or set(nd) != set(NEAR_DUP_KEYS)
        or any(nd[k] is None for k in NEAR_DUP_KEYS)
    ):
        f.append(F.Finding("inputs.leak_rule", "input_invalid",
                           f"지문 목록 list.json 의 near_dup(짧은 글 문턱 {list(NEAR_DUP_KEYS)})이 없거나 칸이 다릅니다"
                           f"({sorted(nd) if isinstance(nd, Mapping) else type(nd).__name__}) — 판정 함수가 문턱을 받을 수 없어 시작하지 않습니다(eval.md §50 ②)"))  # fmt: skip
    parts = doc.get("parts") if isinstance(doc, Mapping) else None
    parts = parts if isinstance(parts, Mapping) else {}
    if set(parts) != set(LEAK_PARTS_V1):
        f.append(F.Finding("inputs.leak_list_parts", "input_invalid",
                           f"지문 목록의 몫 {sorted(parts)} 이 다섯 몫 {sorted(LEAK_PARTS_V1)} 과 다릅니다 — eval leakprint 의 승인 판을 받아 같은 명령"))  # fmt: skip
    by_part: Counter[str] = Counter(str(r.get("part")) for r in rows)
    refs: dict[str, Counter[str]] = {}
    for r in rows:
        refs.setdefault(str(r.get("part")), Counter())[str(r.get("eval_ref"))] += 1
    for name, want in LEAK_PARTS_V1.items():
        p = parts.get(name) if isinstance(parts.get(name), Mapping) else {}
        items, exp = p.get("items"), p.get("expected")
        dup = sum(n - 1 for n in (refs.get(name) or Counter()).values() if n > 1)
        if items != want or exp != want or by_part.get(name, 0) != want or dup:
            f.append(F.Finding("inputs.leak_list_parts", "input_invalid",
                               f"몫 {name}: items {items} · expected {exp} · 줄 {by_part.get(name, 0)} · 중복 {dup} — 기대 {want}(LEAK_PARTS_V1). "
                               "몫이 빠졌거나 수가 모자란 목록은 받지 않습니다 — eval leakprint 의 승인 판을 받아 같은 명령"))  # fmt: skip
    extra = sorted(set(by_part) - set(LEAK_PARTS_V1))
    if extra:
        f.append(
            F.Finding(
                "inputs.leak_list_parts",
                "input_invalid",
                f"지문 목록에 모르는 몫 {extra} 의 줄이 있습니다",
            )
        )
    bad = next((r for r in rows if set(r) != set(LEAK_LINE_KEYS)), None)
    if bad is not None:
        f.append(F.Finding("inputs.leak_list_no_text", "input_invalid",
                           f"지문 목록 줄의 키 {sorted(bad)} 가 정확히 {list(LEAK_LINE_KEYS)} 이 아닙니다 — 글 칸이 섞인 목록은 받지 않습니다"))  # fmt: skip
    if f:
        return None, f
    return LeakList(
        inp.content_id,
        {k: dict(v) for k, v in parts.items()},
        rows,
        doc.get("rules"),
        {k: nd[k] for k in NEAR_DUP_KEYS} if isinstance(nd, Mapping) else None,
    ), []


# ───────────────────────────── ndb-1 인터페이스 ─────────────────────────────


class NdbRule:
    """판정 함수 `ndb-1` 의 자리 — `hit(question, options)` → (적중 꼴 exact | band, 몫) 또는 None. `name` 은 산출 머리 leak.rule.
    짧은 글 문턱은 목록의 `near_dup`(list.json — eval §50 ②)을 `self.near_dup` 으로 받는다(설정 잎을 따로 읽지 않음)."""

    name = "ndb-1"

    def __init__(self, lst: LeakList) -> None:
        self.lst = lst
        self.near_dup: dict[str, Any] = dict(lst.near_dup or {})

    def hit(
        self, question: str, options: Sequence[str]
    ) -> tuple[str, str] | None:  # pragma: no cover — 공용 사본이 꽂힐 자리
        raise NotImplementedError


class FakeNdb(NdbRule):
    """시험 전용 — 완전 일치 열쇠만(정렬 보기를 붙인 꼴·질문만 꼴 둘). 밴드 판정 없음. 실데이터 run 에 쓰면 안 됨(손잡이로만 켬)."""

    name = "fake-ndb-0"

    def __init__(self, lst: LeakList) -> None:
        super().__init__(lst)
        self.exact = {str(r["exact_key"]): str(r["part"]) for r in lst.rows}

    @staticmethod
    def exact_key(text: str) -> str:
        return "sha256:" + hashlib.sha256(K.norm1(text).encode("utf-8")).hexdigest()

    @classmethod
    def variants(cls, question: str, options: Sequence[str]) -> list[str]:
        return [question + "\n" + "\n".join(sorted(options)) if options else question, question]

    def hit(self, question: str, options: Sequence[str]) -> tuple[str, str] | None:
        for v in self.variants(question, options):
            part = self.exact.get(self.exact_key(v))
            if part is not None:
                return "exact", part
        return None


#: 공용 사본(mix MX-ndb)이 꽂히는 자리 — None 이면 시작 전 검사 inputs.leak_rule 이 시작을 막음
NDB_RULE: Callable[[LeakList], NdbRule] | None = None


def rule_factory() -> Callable[[LeakList], NdbRule] | None:
    if NDB_RULE is not None:
        return NDB_RULE
    if os.environ.get(FAKE_NDB_ENV) == "1":
        return FakeNdb
    return None


def rule_problem() -> str | None:
    if rule_factory() is None:
        return ("평가 몫 지문 판정 함수 ndb-1 의 공용 사본이 이 도구에 아직 없습니다(mix MX-ndb 회차가 pbench gen.near_human 사본을 낸 뒤 이 도구에 같은 사본을 꽂음) — "
                "지문 검사 없이 만든 문항은 어느 학습 자료에도 들어가지 못하므로(§35.13 ③) 시작하지 않습니다")  # fmt: skip
    return None


# ───────────────────────────── 차단목록 파생 층 ─────────────────────────────


def blocklist_keys(inp: F.Input) -> set[str]:
    return {str(x["key"]) for x in F.iter_shards(inp.dir / "derived")}


def blocklist_hit(question: str, answer: str, keys: set[str]) -> str | None:
    """질문 글(줄·문장 조각 포함 — qagen eval_hit 사본 규칙) 또는 질문 ␞ 정답 열쇠가 파생 층에 있으면 그 열쇠."""
    if not keys:
        return None
    h = K.eval_hit(question, keys)
    if h:
        return h
    qa = (
        "sha256:"
        + hashlib.sha256((K.norm1(question) + BL_SEP + K.norm1(answer)).encode("utf-8")).hexdigest()
    )
    return qa if qa in keys else None


# ───────────────────────────── 용도 간 겹침 열쇠 ─────────────────────────────

#: 떼는 고정 지시 글(render-7 지시 · ans-inst-1 · O/X 줄 — 이 도구 렌더 사본 + trainset 꼬리 꼴)
_INSTRUCTIONS = (
    "다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오.",
    "마지막 줄에 「답: …」 꼴로 답을 적으십시오.",
    "다음 진술이 옳으면 O, 틀리면 X 를 고르십시오.",
    "다음 두 진술이 각각 옳으면 O, 틀리면 X 를 고르십시오.",
)
_OPTION_LINE = re.compile(r"^\s*(?:[A-E][.)]|[①-⑩]|\d{1,2}[.)]|\([가-하]\)|[가-하][.)])\s+")
_TAIL = re.compile(r"마지막 줄에 「답:[^」]*」[^\n]*$")


def stem_of_user(text: str) -> str:
    """사용자 턴 → 질문 줄기(QV_STEM_V1): 고정 지시 글·「질문:」 머리·보기 표지 줄·답 꼴 꼬리를 뗌."""
    lines = []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s or s in _INSTRUCTIONS or _TAIL.search(s) or _OPTION_LINE.match(s):
            continue
        if s.startswith("질문:"):
            s = s[len("질문:") :].strip()
            if not s or s in _INSTRUCTIONS:
                continue
        lines.append(s)
    return "\n".join(lines)


def question_key(stem: str) -> str | None:
    n = K.norm1(stem)
    return "sha256:" + hashlib.sha256(n.encode("utf-8")).hexdigest() if n else None


def fact_key(source_doc_id: str | None, sentence: str | None) -> str | None:
    if not source_doc_id or not sentence or not K.norm1(sentence):
        return None
    return (
        "sha256:"
        + hashlib.sha256((str(source_doc_id) + "|" + K.norm1(sentence)).encode("utf-8")).hexdigest()
    )


def record_keys(r: Mapping[str, Any]) -> tuple[str | None, str | None, bool]:
    """학습 기록 하나 → (질문 열쇠, 사실 열쇠, qgen 계보인가). 질문 = meta.qa.question(구조 칸) → 없으면 마지막 사용자 턴의 줄기."""
    meta = r.get("meta") or {}
    q = (meta.get("qa") or {}).get("question") if isinstance(meta.get("qa"), Mapping) else None
    if not isinstance(q, str) or not q.strip():
        users = [
            m.get("content")
            for m in r.get("messages") or []
            if isinstance(m, Mapping) and m.get("role") == "user"
        ]
        q = str(users[-1]) if users else ""
    qk = question_key(stem_of_user(q))
    gen = meta.get("gen") if isinstance(meta.get("gen"), Mapping) else {}
    ans = gen.get("answer") if isinstance(gen.get("answer"), Mapping) else {}
    sent = ans.get("sentence")
    if isinstance(sent, Mapping):
        sent = sent.get("text")
    fk = fact_key(meta.get("source_doc_id"), sent if isinstance(sent, str) else None)
    return qk, fk, isinstance(meta.get("qgen"), Mapping)


def iter_trained(start_mix: F.Input, trained_ids: Iterable[str]) -> Iterable[dict[str, Any]]:
    want = set(trained_ids)
    for r in F.iter_shards(Path(start_mix.dir) / "records"):
        if str(r.get("id")) in want:
            yield r
