# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, N812 — 길이 L(계약 문안의 기호), 모듈 한 글자 별칭(F·K)
"""`qverify` 의 누출·차단·용도 간 겹침(respgen.md §35.13 ①′·③ · mix.md §54 · eval.md §48 — 구현 회차 R-qg2).

1. **지문 목록**(eval `leakprint` 산출 `eval_leak_fingerprints` — 타입이 아직 타입 사전에 없음, EV-leak 회차): `load_leak_list` 가 시작 전 검사
   `inputs.leak_list_parts`(몫 정확히 다섯 `LEAK_PARTS_V1` · 몫마다 items = expected = 줄 셈 · 몫 안 eval_ref 유일) ·
   `inputs.leak_list_no_text`(줄 키가 정확히 다섯 — 글 칸 없음)를 셈(mix §54.2 와 같은 이름·글).
2. **판정 함수 `ndb-1`**(mix §54.1 — pbench `gen.near_human` 공용 사본): `_ndb/`(mix `ndb.py`·`shards.py`·`nearcopy/` 여섯의 바이트 사본 —
   고정 지문 `_ndb.COPY_FILES`, mix `ndb.py` sha256 3f403698…)의 `NdbRule` 을 `NDB_RULE`(`SharedNdb`)로 꽂음. 짧은 글 문턱 = 목록 `near_dup`
   다섯 칸(그대로 넘김) · 목록 `rules` 가 사본의 정규화·조각·밴드 판과 다르면 시작 전 검사 `inputs.leak_rule`(밴드가 조용히 0 이 되는 것을 막음).
   대조 글(`compare_text`): 후보의 구조 칸(질문 · 보기)을 공용 사본 `ndb-text-1` ① 로 — 4지 = 질문 + 보기 · O/X = 진술(렌더 지시 줄 없음) · 단답 = 질문
   (plan-reviewer 161126Z ⓐ — 거름·사후 검사·용도 간 겹침이 같은 꺼내기).
   시험 손잡이 `PMODEL_RESPGEN_FAKE_NDB=1` 은 완전 일치만 보는 가짜 규칙(`fake-ndb-0` — 산출 머리 leak.rule 에 그 이름이 남음)으로 바꿈(시험 전용).
3. **차단목록 파생 층**(pbench holdout `blocklist` — norm-1 열쇠): 질문 글·질문+정답 열쇠가 파생 층에 있으면 적중(qagen `eval_hit` 사본 규칙).
4. **용도 간 겹침 `qv-xmode-1`**: 질문 열쇠(지시 글·보기 표지를 뗀 질문 줄기의 norm-1) · 사실 열쇠(source_doc_id | norm-1(근거 문장)).
   질문 열쇠의 줄기 = 공용 사본 `ndb-text-1`(후보 = 구조 칸 질문 · 학습 기록 = `record_texts` — 옛 `QV_STEM_V1` 은 지움).
"""

from __future__ import annotations

import hashlib
import os
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from ._ndb import ndb as ND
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
    why = ND._near_dup_problem(nd)  # noqa: SLF001 — 공용 사본의 꼴 검사(mix inputs.leak_list_parts 와 같은 판단)
    if why is not None:
        f.append(F.Finding("inputs.leak_rule", "input_invalid",
                           f"지문 목록 list.json 의 near_dup(짧은 글 문턱 {list(NEAR_DUP_KEYS)})이 쓸 수 없는 꼴입니다({why}) — "
                           "판정 함수가 문턱을 받을 수 없어 시작하지 않습니다(eval.md §50 ②)"))  # fmt: skip
    if rule_factory() is NDB_RULE:
        why = ND._rules_problem(doc.get("rules") if isinstance(doc, Mapping) else None)  # noqa: SLF001
        if why is not None:
            f.append(F.Finding("inputs.leak_rule", "input_invalid",
                               f"지문 목록의 규칙 표가 이 도구의 ndb-1 사본과 맞지 않습니다: {why} — eval leakprint 의 승인 판을 받아 같은 명령"))  # fmt: skip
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
    """판정 함수의 꼴(공용 사본 `SharedNdb` · 시험 `FakeNdb` 의 바탕) — `hit(question, options)` → (적중 꼴 exact | band, 몫) 또는 None. `name` 은 산출 머리 leak.rule.
    짧은 글 문턱은 목록의 `near_dup`(list.json — eval §50 ②)을 `self.near_dup` 으로 받는다(설정 잎을 따로 읽지 않음)."""

    name = "ndb-1"

    def __init__(self, lst: LeakList) -> None:
        self.lst = lst
        self.near_dup: dict[str, Any] = dict(lst.near_dup or {})

    def hit(
        self, question: str, options: Sequence[str]
    ) -> tuple[str, str] | None:  # pragma: no cover — 바탕 꼴(구현은 SharedNdb·FakeNdb)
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


class SharedNdb(NdbRule):
    """공용 사본 `ndb-1`(`_ndb/ndb.py` — mix 와 같은 바이트) 꽂이: `hit` = 사본 `NdbRule.hit`(pbench near_human 판정 + 꼴·첫 몫).
    `near_dup` 은 사본이 받은 다섯 칸 그대로(`NearDup` — 목록 머리 값)."""

    name = ND.RULE

    def __init__(self, lst: LeakList) -> None:
        super().__init__(lst)
        self._rule = ND.NdbRule(lst)
        self.near_dup = dict(self._rule.near_dup)

    def hit(self, question: str, options: Sequence[str]) -> tuple[str, str] | None:
        return self._rule.hit(question, options)


#: 판정 함수 ndb-1 의 자리 — 공용 사본(mix MX-ndb 와 같은 바이트, `_ndb.COPY_FILES`)
NDB_RULE: Callable[[LeakList], NdbRule] = SharedNdb


def rule_factory() -> Callable[[LeakList], NdbRule] | None:
    """시험 손잡이 PMODEL_RESPGEN_FAKE_NDB=1 이면 가짜 규칙(fake-ndb-0 — 산출 머리 leak.rule 에 이름이 남음), 아니면 공용 사본 ndb-1."""
    if os.environ.get(FAKE_NDB_ENV) == "1":
        return FakeNdb
    return NDB_RULE


def rule_problem() -> str | None:
    # 사본이 꽂혀 있어 생기지 않음(자리를 비우면 시작하지 않게 남김)
    if rule_factory() is None:  # pragma: no cover
        return ("평가 몫 지문 판정 함수 ndb-1 의 공용 사본이 이 도구에 없습니다 — "
                "지문 검사 없이 만든 문항은 어느 학습 자료에도 들어가지 못하므로(§35.13 ③) 시작하지 않습니다")  # fmt: skip
    return None


def struct_view(question: str, options: Sequence[str]) -> dict[str, Any]:
    """후보의 구조 칸(질문 · 보기) → ndb-text-1 ① 이 읽는 꼴 {meta.qa{question, options[{text}]}}."""
    return {"meta": {"qa": {"question": question, "options": [{"text": str(o)} for o in options]}}}


def compare_text(question: str, options: Sequence[str]) -> tuple[str, tuple[str, ...]] | None:
    """§35.13 ③ 대조 글 — 공용 사본 ndb-text-1 ①(구조 칸)으로 (줄기, 보기) 또는 None(대조 불가 → unscannable).
    모든 용도·꼴이 같은 꺼내기: 4지 = 질문 + 보기(판정이 정렬) · O/X = 진술(렌더 지시 줄 없음) · O/X 짝 = 질문 줄 + 진술 둘 · 단답 = 질문.
    거름(Builder.filters) · 사후 검사(qgv.leak_zero 재계산) · 용도 간 겹침 질문 열쇠가 모두 이 함수(또는 같은 ndb-text-1)를 씀."""
    texts = ND.record_texts(struct_view(question, options), "turns")
    if not texts:
        return None
    t = texts[0]
    return t.question, t.options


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


def stem_key(question: str) -> str | None:
    """후보 구조 칸 질문 → 질문 열쇠(ndb-text-1 ① 꺼내기 — compare_text 와 같은 줄기)."""
    ct = compare_text(question, [])
    return question_key(ct[0]) if ct else None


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
    """학습 기록 하나 → (질문 열쇠, 사실 열쇠, qgen 계보인가). 질문 줄기 = 공용 사본 ndb-text-1(구조 칸 meta.qa.question → 없으면 사용자 턴에서
    지시 줄·답 꼴 꼬리·「질문:」 머리·보기 표지 줄을 뗀 줄기 — 여러 턴이면 마지막 턴)."""
    meta = r.get("meta") or {}
    texts = ND.record_texts(r, "turns")
    qk = question_key(texts[-1].question) if texts else None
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
