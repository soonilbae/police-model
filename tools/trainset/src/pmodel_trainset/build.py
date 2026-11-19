# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·B·V·QT·NH·VN)
"""`build` 의 몸 — 후보 → 경계·판정 → 채널(지시학습·강화학습·선호 쌍)별 레코드 · 장부 · measures(docs/tools/trainset.md §4·§5·§6.3·§7·§8.2).

순수 함수 `build(...)` — 같은 입력(학습 뷰 문서·원 정제 제외 표·경계 재료·QA 재료·파라미터)이면 같은 결과. 사후 검사 `trainset.rederive` 가 그대로 다시 부른다.
구현 회차 2: 문서 과제 T6·T7·T8(판례)·T9·T10 · 경계 B1~B7 · 강화학습 문턱(우연 정답률 < 0.25).
구현 회차 3: QA 과제 T1·T2(T2′)·T3·T11·T13 · 선호 쌍 T3′ · 답 없음 실행 몫(3u < a) · 근접 적중의 봉인 항목 주인 나눔(measure).
구현 회차 4: 019 T4·T5·T8 · 해석례 극성 T12 · 사람 검수 관문(검수 통과 전 그 과제 전체 보류 — review_pending·review_failed).
구현 회차 5: 규칙 계산 T14(calctasks — 규칙표·날짜 계산기·공휴일 표·코드 틀) · 규칙 단위 검수 관문(두 판정이 모두 「맞음」인 규칙만 — D2-0520 ①②).

장부 단위 = (과제, 채널) 마다 후보 하나. 채널 = sft(지시학습) · sft_mcq(T2′ 4지) · rl(강화학습) · pref(「답 없음」 쌍) · pref_answer(반대 쌍 재료 — 답 있는 스팬).
in = out + Σdropped 이 채널마다·전체 닫힌다.
"""

from __future__ import annotations

import hashlib
import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import calctasks as CT
from . import doctasks as D
from . import nearhash as NH
from . import precleak as PL
from . import qatasks as QT
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import norms as VN

#: 강화학습 우연 정답률 문턱(계약 §6.3 계약 상수 — 바꾸려면 계약 판)
CHANCE_MAX = 0.25
#: 열린 답(정확 일치) 과제의 우연 정답률(계약 §6.1 「열린 답이라 ≈ 0」)
CHANCE_OPEN = 0.0
#: 강화학습 채널에서만 빠지는 이름
RL_ONLY = D.RL_DROPS + QT.QA_RL_DROPS
#: 장부 dropped 의 이름(고정 순서 — 값 0 도 「재어 보니 0」으로 적음)
DROP_NAMES = (
    B.BOUNDARY_DROPS + D.JUDGE_DROPS + QT.QA_DROPS + RL_ONLY + QT.PAIR_DROPS + QT.REVIEW_DROPS
)
#: 판례 참조조문(T8)만 빠지는 이름 — 정답 조 하나라도 지문(판시사항)에 드러남(사람 결정 D2-0555 ③, 판정 = `precleak.prec_answer_in_prompt`).
#: 장부에는 판례 T8 이 돈 실행에서만 적음(다른 과제·원천은 이 판정을 하지 않음 — 「0」이 「재어 보니 0」이 아니라서, 그리고 다른 원천 산출이 그대로이게)
PREC_REF_DROPS = ("reference_in_holding",)
#: 판례 참조조문(T8) 레코드의 규칙 판(D2-0555 ③ — 이 과제만 올림. 나머지 과제는 `doctasks.RULE_VERSION`).
#: 1.2 = 노출 판정 규칙 판 `precleak.LEAK_RULE`(prec-leak-2 — 법령 이름 정규화 대조, 사람 결정 D2-0557 ①) + 정답 쪽 열쇠에 `ref_leak_keys` 를 합침
PREC_REF_RULE_VERSION = "trainset-1.2"
#: 참조조문 글 전체 일치의 뒤 경계 — 바로 뒤가 숫자·「의<숫자>」면 다른 조(「제4조」 ⊂ 「제4조의2」·「제4」 ⊂ 「제40」)
REF_TAIL = re.compile(r"의?\d")
#: 사람 검수 관문 상태 → 빠지는 이름(passed 는 빠지지 않음)
REVIEW_DROP_OF = {"pending": "review_pending", "failed": "review_failed"}
#: 답 없음 실행 몫(계약 §6.3)이 함께 보는 MRC 강화학습 과제
MRC_RL = ("mrc_span", "mrc_choice", "mrc_unanswerable")
PAIR = QT.PAIR_TASK
#: 표본 단위(공통 §A7 — derive tasks.SAMPLE_FIELDS 와 같은 표)
SAMPLE_FIELDS = {
    "law_main": "법령키", "law_addenda": "법령키", "law_annex": "법령키", "precedent": "판례정보일련번호",
    "admrul_main": "행정규칙일련번호", "admrul_addenda": "행정규칙일련번호", "admrul_annex": "행정규칙일련번호",
}  # fmt: skip


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


#: 규칙 계산 과제 표(계약 §5 T14) — 갈래 calc · 꼴 date · 강화학습 exact-1(norm date)
CALC_TASKS: Mapping[str, Mapping[str, Any]] = {
    CT.TASK: {
        "kind": "law_main",
        "family": "calc",
        "form": "date",
        "rl": {"ref": "exact-1", "args": {"norm": "date"}},
    }
}


def spec(task: str) -> Mapping[str, Any]:
    return D.TASKS.get(task) or CALC_TASKS.get(task) or QT.QA_TASKS[task]


def channels(task: str) -> tuple[str, ...]:
    if task in CALC_TASKS:
        return ("sft", "rl")
    if task in QT.CHANNELS:
        return QT.CHANNELS[task]
    return ("sft", "rl") if D.TASKS[task]["rl"] is not None else ("sft",)


def sample_docs(
    docs: list[dict[str, Any]], limit: int | None, input_is_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """derive tasks.sample_docs 와 같은 규칙 — 원천 단위(법령키·판례 일련번호) 해시 순 앞 N."""
    if limit is None:
        return docs, None

    def ukey(d: Mapping[str, Any]) -> str:
        meta = d.get("metadata") or {}
        f = SAMPLE_FIELDS.get(str(meta.get("doc_kind")))
        v = (meta.get("src") or {}).get(f) if f else None
        return str(v) if v not in (None, "") else str(d["id"])

    keys = sorted({ukey(d) for d in docs})
    if input_is_sample:
        return docs, {"limit": limit, "units_in": len(keys), "units_taken": len(keys)}
    take = set(sorted(keys, key=lambda k: sha("sample:" + k))[:limit])
    return [d for d in docs if ukey(d) in take], {
        "limit": limit,
        "units_in": len(keys),
        "units_taken": len(take),
    }


def sample_records(
    records: list[dict[str, Any]], limit: int | None, input_is_sample: bool
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """QA 원천의 표본 — 기록 id 해시 순 앞 N(공통 §A3 「원천 기록·문서 해시 순 앞 N」)."""
    if limit is None:
        return records, None
    if input_is_sample:
        return records, {"limit": limit, "units_in": len(records), "units_taken": len(records)}
    take = set(sorted((str(r["id"]) for r in records), key=lambda k: sha("sample:" + k))[:limit])
    got = [r for r in records if str(r["id"]) in take]
    return got, {"limit": limit, "units_in": len(records), "units_taken": len(got)}


@dataclass
class QaIn:
    """build 의 QA 재료 — 기록(원천 그대로)·표시 겹 조회·법령 색인·파라미터."""

    records: list[dict[str, Any]]
    mark_of: Callable[[str], Mapping[str, Any] | None]
    statute: QT.StatuteIndex | None
    opts: QT.Opts
    statute_excluded: Mapping[str, str | None] = field(default_factory=dict)
    #: 지문 문서 id → 그 문서의 표시(중복만 빠진 지문 판정 — D2-0505 ⑥). None 이면 중복 지문을 다시 쓰지 않음
    doc_mark_of: Callable[[str], Mapping[str, Any] | None] | None = None


@dataclass
class CalcIn:
    """build 의 규칙 계산 재료(T14) — 입력 법령 문서(학습 뷰)에서 찾은 규칙표 인용 법령 · 규칙당 후보 상한(config rule_calc.per_rule_max)."""

    law: CT.LawDocs
    per_rule_max: int


def review_status(review: Mapping[str, Any] | None, c: D.Cand) -> str:
    """관문 상태 — 과제 → 상태 글, 또는 과제 → {단위(T14 규칙 id): 상태}. 표에 없으면 pending."""
    st = (review or {}).get(c.task, "pending")
    if isinstance(st, Mapping):
        return str(st.get(c.review_unit or "", "pending"))
    return str(st)


@dataclass
class Built:
    sft: list[dict[str, Any]] = field(default_factory=list)
    rl: list[dict[str, Any]] = field(default_factory=list)
    pref: list[dict[str, Any]] = field(default_factory=list)
    ran: set[str] = field(default_factory=set)
    #: (과제, 채널) → 후보 수
    found: Counter[tuple[str, str]] = field(default_factory=Counter)
    #: (과제, 채널) → 이름 → 수
    dropped: dict[tuple[str, str], Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )
    near_how: Counter[str] = field(default_factory=Counter)
    #: 과제 → 근접 적중의 봉인 항목 주인(same_law·suspect_same_law·other_law·not_law_item) → 수
    near_owner: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    #: 과제 → 근접 적중이지만 걸린 봉인 항목의 법령이 후보 법령과 달라 완화해 둔(빼지 않은) 후보의 주인 나눔(other_law·not_law_item) → 수(D2-0505 ④ — T9 만)
    near_kept: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    #: 과제 → 지문 문서가 prep 의 중복 표시로만 학습 뷰에서 빠졌지만 다시 넣은 후보 수(D2-0505 ⑥ — MRC, D2-0520 ④ — 019 T5·T8. 끝까지 남은 것만)
    passage_dup_kept: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    #: MRC 밖에서 중복 지문을 다시 쓰는 과제(019 실행의 T5·T8 — D2-0520 ④). measure passage_dup_kept 의 키(0 도 「재어 보니 0」)
    dup_passage_tasks: set[str] = field(default_factory=set)
    #: 판례 참조조문(T8 — 문서 과제)이 이 실행에서 돌았나(장부의 `reference_in_holding` 칸을 이 실행에만 — D2-0555 ③)
    prec_ref_ran: bool = False
    #: 과제 → [지시학습 레코드 수, 지문에서 뺀 글자 수] — 정답이 든 구간(`## 참조조문`·`## 판결요지`)을 지문에서 뺀 몫(D2-0505 ⑤ — 115 만)
    sections_cut: dict[str, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))
    #: 과제 → B5(marked) 사유 → 수(QA: record:·passage:·span_cut, 문서 과제: doc_view_out)
    marked_why: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    #: 강화학습 과제 → 우연 정답률(돌았는데 강화학습 후보가 0 이면 None)
    chance_of: dict[str, float | None] = field(default_factory=dict)
    sample: dict[str, Any] | None = None
    #: QA 기록 셈(QA 입력이 없으면 None) — {in, to_tasks, outside_tasks{하위: 수}}
    qa_records: dict[str, Any] | None = None
    #: 답 없음 실행 몫 {u, a, u_cut}(MRC 강화학습이 돌았을 때)
    unanswerable_share: dict[str, Any] | None = None
    #: 규칙 계산 후보 전부(T14 measure — 관문 앞 기준)
    calc_found: list[D.Cand] = field(default_factory=list)


def is_prec_ref(c: D.Cand) -> bool:
    """판례 문서 과제의 참조조문(T8) 후보 — 019 의 같은 이름 과제(QA 기록 경로, `qa_id` 있음)는 아님."""
    return c.task == "reference_articles" and c.qa_id is None


def rule_version(c: D.Cand) -> str:
    return PREC_REF_RULE_VERSION if is_prec_ref(c) else D.RULE_VERSION


def prec_ref_exposed(c: D.Cand, holding: str | None) -> bool:
    """판례 참조조문(T8): 정답 조(참조조문 글의 `article-1` 열쇠 — 강화학습 보류 `reference_unparsed` 인 글도 읽힌 열쇠 전부) 가운데
    하나라도 판시사항에 드러나면 참(eval 떼어 둔 몫 판례 참조조문의 노출 판정과 같은 함수 — 계약 §5 T8, D2-0555 ③).
    더해 참조조문 글 전체가 판시사항에 그대로(`whole_in_holding`)여도 참: 괄호 연혁이 든 옛 이름은 `article_keys` 가 「제N호」를 떼어
    열쇠 이름이 판시사항 글과 어긋나고, 줄글은 앞 낱말이 이름에 붙어 ①② 가 놓침(건조 실행 실측 지시학습 118 — §18.12).
    판 1.2(사람 결정 D2-0557 ① — §18.13): 정답 열쇠에 참조조문 글을 정규화 규칙으로 읽은 열쇠(`ref_leak_keys` — 괄호 연혁이 깨뜨린 이름·「같은 법」·
    부칙 조)를 합치고, 판정 함수에 정규화 대조 ③(공백 없는 법령 이름 꼴 — `precleak` 머리말)이 더해짐."""
    if holding is None:
        return False
    keys, _why = D.reference_keys(c.answer)
    keys = sorted(set(keys) | set(PL.ref_leak_keys(c.answer)))
    return (bool(keys) and PL.prec_answer_in_prompt(keys, holding)) or whole_in_holding(
        c.answer, holding
    )


def whole_in_holding(answer: str, holding: str) -> bool:
    """정규화(norm-1 — §5.1 `answer_in_prompt` 와 같은 정규화)한 참조조문 글 전체가 정규화한 판시사항 안에 있고, 그 바로 뒤가
    숫자·「의<숫자>」가 아님(「가상법 제4조」 가 「가상법 제4조의2」 안에 든 것은 다른 조 — 정본 판정 ② 와 같은 경계)."""
    a, h = NH.norm(answer), NH.norm(holding)
    return bool(a) and any(not REF_TAIL.match(h, m.end()) for m in re.finditer(re.escape(a), h))


def _meta(c: D.Cand, task_extra: Mapping[str, Any]) -> dict[str, Any]:
    form = c.form or spec(c.task)["form"]
    qa: dict[str, Any] = {"question": c.question, "answer": c.answer}
    if c.title is not None and form == "mcq":
        qa["title"] = c.title
    if c.qa_options is not None:
        qa["options"] = c.qa_options
    task = {
        "family": spec(c.task)["family"],
        "form": form,
        "share_tags": list(c.share_tags),
        **task_extra,
    }
    return {
        "source": c.source,
        "source_doc_id": c.doc_id,
        "unit_key": c.unit_key,
        "group_id": c.group_id or f"doc:{c.doc_id}",
        "split": "train",
        "rule_version": rule_version(c),
        "qa": qa,
        "task": task,
        "qa_ref": {"qa_id": c.qa_id, "source": c.source} if c.qa_id is not None else None,
        "context": {"doc_id": c.doc_id, "mode": c.context_mode, "chars": c.context_chars},
        "exposure_key": f"qa:{c.qa_id}" if c.qa_id is not None else f"{c.doc_id}#{c.unit_key}",
    }


def sft_record(c: D.Cand) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if c.polarity is not None:
        extra["polarity"] = c.polarity
    if c.evidence_span is not None:
        extra["evidence_span"] = list(c.evidence_span)
    return {
        "id": c.rid,
        "task_name": c.task,
        "messages": [
            {"role": "user", "content": c.sft_user},
            {"role": "assistant", "content": c.sft_assistant},
        ],
        "meta": _meta(c, extra),
    }


def rl_ref_args(c: D.Cand) -> tuple[str, dict[str, Any]]:
    sp = spec(c.task)["rl"]
    return (c.rl_ref or sp["ref"]), dict(c.rl_args if c.rl_args is not None else sp["args"])


def rl_record(c: D.Cand, chance: float) -> dict[str, Any]:
    ref, args = rl_ref_args(c)
    info = V.REGISTRY[ref]
    meta = _meta(c, {"chance": chance})
    mode = c.rl_context_mode or c.context_mode
    meta["context"] = (
        {"doc_id": c.doc_id, "mode": "none", "chars": 0}
        if mode == "none"
        else {"doc_id": c.doc_id, "mode": mode, "chars": c.context_chars}
    )
    meta["reward"] = {
        "verifier_ref": info.ref,
        "verifier_sha256": info.source_sha256,
        "family": info.family,
        "expected": c.rl_expected,
        "args": args,
    }
    return {
        "id": c.rid,
        "task_name": c.task,
        "messages": [{"role": "user", "content": str(c.rl_user)}],
        "meta": meta,
    }


def pref_record(c: D.Cand, pair: Mapping[str, Any]) -> dict[str, Any]:
    """선호 쌍 한 줄 — prompt 는 T3 지시학습과 같은 사용자 턴, chosen·rejected 는 assistant 한 턴(계약 §5.10)."""
    return {
        "id": f"{PAIR}:{c.qa_id}",
        "task_name": PAIR,
        "prompt": [{"role": "user", "content": pair["prompt"]}],
        "chosen": [{"role": "assistant", "content": pair["chosen"]}],
        "rejected": [{"role": "assistant", "content": pair["rejected"]}],
        "meta": {
            "source": c.source,
            "source_doc_id": c.doc_id,
            "unit_key": c.unit_key,
            "group_id": c.group_id or f"doc:{c.doc_id}",
            "split": "train",
            "rule_version": D.RULE_VERSION,
            "pair": {
                "kind": pair["kind"],
                "chosen_from": pair["chosen_from"],
                "rejected_from": pair["rejected_from"],
            },
            "qa_ref": {"qa_id": c.qa_id, "source": c.source},
            "exposure_key": f"qa:{c.qa_id}",
            "qa": {"question": c.question, "answer": pair["chosen"]},
        },
    }


def set_chance(expected: list[list[str]], item: str = "article") -> float:
    """집합 과제의 우연 정답률 — 「가장 흔한 집합을 늘 답함」 전략의 기대 F1(계약 §6.3). 같은 수면 열쇠 글 순으로 앞. item = 검증기 인수(article·label·charge)."""
    if not expected:
        return 0.0
    keysets = [frozenset(VN.item_keys(e, item)) for e in expected]
    cnt = Counter(keysets)
    top = min(cnt, key=lambda s: (-cnt[s], sorted(s)))
    return round(sum(VN.f1(set(top), set(s)) for s in keysets) / len(keysets), 6)


#: 우연 정답률을 「최선 상수 집합」으로 재는 집합 항목 갈래(D2-0520 ④ — 주문 라벨). 죄명·조문은 「가장 흔한 집합」(계약 §6.3 첫 정의) 그대로
BEST_CONST_ITEMS = frozenset({"label"})


def best_set_chance(expected: list[list[str]], item: str = "label") -> float:
    """집합 과제의 「최선 상수 집합」 우연 정답률 — 늘 같은 열쇠 집합 S 를 답할 때 기대 F1 의 최대(D2-0520 ④).
    정확한 최대는 부분집합 전수(2^항목 수)라 ① 가장 흔한 집합 ② 빈 집합에서 시작해 기대 F1 을 가장 올리는 항목을 하나씩 더하는 탐욕 ③ 한 항목 더하기·빼기·바꾸기로 더 오르지
    않을 때까지 고침 — 셋 가운데 큰 값(참 최대의 아래 한계 — 문턱 판정은 이 값이 0.25 이상이면 빼므로 보수 쪽으로 틀리지 않음: 참 최대 ≥ 이 값). 같은 값이면 열쇠 글 순."""
    if not expected:
        return 0.0
    cnt = Counter(frozenset(VN.item_keys(e, item)) for e in expected)
    n = sum(cnt.values())
    vocab = sorted({k for s in cnt for k in s})

    def score(s: frozenset[str]) -> float:
        return sum(m * VN.f1(set(s), set(t)) for t, m in cnt.items()) / n

    best = frozenset(min(cnt, key=lambda s: (-cnt[s], sorted(s))))
    best_v = score(best)
    cur: frozenset[str] = frozenset()
    cur_v = 0.0
    while True:  # 탐욕 더하기(같은 값이면 열쇠 글 순으로 앞 — 엄격히 큰 것만 바꿈)
        pick: tuple[float, str] | None = None
        for k in vocab:
            if k not in cur:
                v = score(cur | {k})
                if pick is None or v > pick[0] + 1e-12:
                    pick = (v, k)
        if pick is None or pick[0] <= cur_v + 1e-12:
            break
        cur, cur_v = cur | {pick[1]}, pick[0]
    improved = True
    while improved:  # 한 항목 더하기·빼기·바꾸기
        improved = False
        moves = [cur | {k} for k in vocab if k not in cur] + [cur - {k} for k in sorted(cur)]
        moves += [(cur - {a}) | {b} for a in sorted(cur) for b in vocab if b not in cur]
        for m in moves:
            v = score(frozenset(m))
            if v > cur_v + 1e-12:
                cur, cur_v, improved = frozenset(m), v, True
                break
    if cur_v > best_v:
        best_v = cur_v
    return round(best_v, 6)


def issue_chance(expected: list[Mapping[str, Any]]) -> float:
    """T1 복합 보상(issue-1)의 우연 정답률 — 「가장 흔한 (판단, 참조조문 집합)을 늘 답함」의 기대 보상(판단이 틀리면 0, 맞으면 F1)."""
    if not expected:
        return 0.0
    pairs = [
        (str(e["polarity"]), frozenset(VN.item_keys(e["articles"], "article"))) for e in expected
    ]
    cnt = Counter(pairs)
    top = min(cnt, key=lambda p: (-cnt[p], p[0], sorted(p[1])))
    return round(
        sum(VN.f1(set(top[1]), set(s)) if pol == top[0] else 0.0 for pol, s in pairs) / len(pairs),
        6,
    )


def in_prompt(answer: str, prompt: str) -> bool:
    """정규화(norm-1)한 정답 글이 정규화한 프롬프트에 있나 — 빈 정답은 거짓."""
    a = NH.norm(answer)
    return bool(a) and a in NH.norm(prompt)


def rl_leak(c: D.Cand) -> bool:
    """강화학습 「정답이 프롬프트에 있나」(계약 §5.1·TS-13) — 지문 과제는 질문만 봄(지문 안 정답은 MRC 의 정상), 금지 글(T1 참조조문·근거 발췌)은 프롬프트 전체."""
    user = str(c.rl_user)
    if any(in_prompt(x, user) for x in c.rl_forbid):
        return True
    return in_prompt(D.answer_text(c.rl_expected), c.rl_check if c.rl_check is not None else user)


def candidates(
    docs: Iterable[Mapping[str, Any]], tasks: set[str], seed: int, bd: B.Boundary
) -> Iterable[tuple[D.Cand, set[str]]]:
    """(후보, 그 문서의 B1′ 조 열쇠) — 법령 문서는 보존 조(v0·v0.1)의 오답 보기를 다시 골라 둠."""
    for doc in docs:
        kind = (doc.get("metadata") or {}).get("doc_kind")
        if kind == "precedent":
            holding: str | None = None
            for c in D.precedent_cands(doc, tasks):
                if is_prec_ref(c) and c.reason is None:
                    if holding is None:
                        holding = D.section(str(doc.get("text") or ""), "판시사항")
                    if prec_ref_exposed(c, holding):
                        c.reason = PREC_REF_DROPS[0]
                yield c, set()
        elif kind == "law_main":
            did = str(doc["id"])
            held = bd.held.held_items_of(
                did
            )  # B1′ = 보존 목록(v0)의 조문 문항 — derive 평가 후보와 같은 목록
            wrong = D.held_wrong_of(did, str(doc.get("text") or ""), held) if held else set()
            for c in D.law_cands(doc, tasks, seed):
                yield c, wrong


def _qa_candidates(
    qa: QaIn, recs: list[dict[str, Any]], docs: list[dict[str, Any]], want: set[str], seed: int,
    bd: B.Boundary, o: Built,
) -> Iterable[tuple[D.Cand, set[str]]]:  # fmt: skip
    w = QT.QaWorld(
        docs={str(d["id"]): d for d in docs},
        statute=qa.statute,
        mark_of=qa.mark_of,
        doc_mark_of=qa.doc_mark_of,
        opts=qa.opts,
        seed=seed,
        want=want,
    )
    held_of: dict[str, set[str]] = defaultdict(set)
    for d, k in bd.held.items:
        held_of[d].add(k)
    wrong_memo: dict[str, set[str]] = {}

    def wrong_of(did: str) -> set[str]:
        if did not in wrong_memo:
            st = qa.statute.docs.get(did) if qa.statute else None
            h = held_of.get(did)
            wrong_memo[did] = (
                D.held_wrong_of(did, str(st.get("text") or ""), h)
                if (st is not None and h)
                else set()
            )
        return wrong_memo[did]

    for c in QT.qa_cands(recs, w):
        yield c, (wrong_of(c.doc_id) if c.unit_key else set())
    o.qa_records = {
        "in": len(recs),
        "to_tasks": len(recs) - sum(w.unused.values()),
        "outside_tasks": dict(sorted(w.unused.items())),
    }


def build(
    docs: list[dict[str, Any]],
    orig_excluded: Mapping[str, str | None],
    bd: B.Boundary,
    tasks: list[str],
    *,
    seed: int,
    limit: int | None,
    input_is_sample: bool,
    qa: QaIn | None = None,
    review: Mapping[str, Any] | None = None,
    calc: CalcIn | None = None,
) -> Built:
    """docs = 학습 뷰 문서(prepview train=True — 표시로 빠진 문서는 labels.exclude_reason 이 참). orig_excluded = 원 정제 산출의 제외 사유 표.
    qa = QA 재료(QA 과제가 있는 원천만). review = 사람 검수 관문이 걸린 과제 → 상태(passed·pending·failed — 계약 §5.9). 관문 과제가 표에 없으면 pending."""
    o = Built()
    want = set(tasks)
    doc_tasks = want & set(D.TASKS)
    calc_tasks = want & set(CALC_TASKS)
    qa_tasks = want - set(D.TASKS) - set(CALC_TASKS)
    if (
        qa is not None
        and "reference_articles" in want
        and any(r.get("source") == QT.P019 for r in qa.records[:1])
    ):
        qa_tasks.add(
            "reference_articles"
        )  # 019 참조조문(T8)은 QA 기록의 원천 칸 relateLaword 에서 — 문서 과제(판례)가 아님
    docs = sorted(docs, key=lambda d: d["id"])
    excl = dict(orig_excluded)
    view_out = {
        str(d["id"]) for d in docs if (d.get("labels") or {}).get("exclude_reason") is not None
    }
    if qa is not None:
        excl.update(qa.statute_excluded)
        if qa.statute is not None:
            view_out |= {
                did
                for did, d in qa.statute.docs.items()
                if (d.get("labels") or {}).get("exclude_reason") is not None
            }
    cands: list[Iterable[tuple[D.Cand, set[str]]]] = []
    if qa is not None and qa_tasks:
        recs, o.sample = sample_records(
            sorted(qa.records, key=lambda r: str(r["id"])), limit, input_is_sample
        )
        o.ran |= {t for t in QT.QA_TASKS if QT.requested(t) in qa_tasks}
        o.ran |= qa_tasks & {"reference_articles"}
        if any(r.get("source") == QT.P019 for r in qa.records[:1]):
            o.dup_passage_tasks |= qa_tasks & QT.DUP_PASSAGE_019
        cands.append(_qa_candidates(qa, recs, docs, qa_tasks, seed, bd, o))
        doc_list = docs
    else:
        doc_list, o.sample = sample_docs(docs, limit, input_is_sample)
    kinds = {str((d.get("metadata") or {}).get("doc_kind")) for d in doc_list}
    o.ran |= {t for t in doc_tasks if D.TASKS[t]["kind"] in kinds}
    o.prec_ref_ran = "reference_articles" in doc_tasks and "precedent" in kinds
    if doc_tasks:
        cands.insert(0, candidates(doc_list, doc_tasks, seed, bd))
    text_of = {str(d["id"]): str(d.get("text") or "") for d in docs}
    wrong_memo: dict[str, set[str]] = {}

    def wrong_of(did: str) -> set[str]:
        """B1′ — 그 법령 문서의 보존 조문 문항의 오답 보기 조(문서 과제와 같은 규칙)."""
        if did not in wrong_memo:
            held = bd.held.held_items_of(did)
            wrong_memo[did] = (
                D.held_wrong_of(did, text_of.get(did, ""), held)
                if held and did in text_of
                else set()
            )
        return wrong_memo[did]

    if calc_tasks and calc is not None:
        o.ran |= calc_tasks
        # 규칙이 단위라 표본 실행(limit)도 규칙표 전부(규칙 10~20 — 법령 문서 표집과 무관)
        cands.append((c, wrong_of(c.doc_id)) for c in CT.cands(calc.law, seed, calc.per_rule_max))
    rl_keep: dict[str, list[D.Cand]] = defaultdict(list)
    pool: list[D.Cand] = []
    abst: list[D.Cand] = []
    for c, wrong in (x for it in cands for x in it):
        chans = c.chans if c.chans is not None else channels(c.task)
        for ch in chans:
            o.found[(c.task, ch)] += 1
        if c.pool:
            o.found[(PAIR, "pref_answer")] += 1
        why: str | None
        if excl.get(c.doc_id) is not None:
            why = "excluded_upstream"
        else:
            why = bd.by_unit(c.doc_id, c.unit_key, wrong, c.qa_id, c.also_docs)
            for (
                d2,
                k2,
            ) in (
                c.also_units
            ):  # T14 — 계산 근거 조도(보존 조에 기대는 규칙 행은 과제를 내지 않음 — 계약 §5.8)
                why = why or bd.by_unit(d2, k2, wrong_of(d2))
                if why is None and excl.get(d2) is not None:
                    why = "excluded_upstream"
            for rid in (
                c.also_records
            ):  # T12 — 같은 문서를 가리키는 다른 기록이 보존이면 그 문서의 과제도(보수 쪽)
                why = why or bd.by_unit(c.doc_id, c.unit_key, wrong, rid, c.also_docs)
            why = why or c.reason
        if why is None:
            why, how, kept = bd.by_text(
                c.question, c.answer, c.title, c.options, task=c.task, owner_doc=c.doc_id
            )
            if how is not None:
                o.near_how[how] += 1
            if why == "eval_similar":
                o.near_owner[c.task][bd.near_owner_class(c.question, c.options, c.doc_id)] += 1
            if kept is not None:
                o.near_kept[c.task][kept] += 1
        if why is None and (c.marked or (c.doc_id in view_out and not c.passage_dup)):
            why = "marked"
            o.marked_why[c.task][c.marked or "doc_view_out"] += 1
        if why is None and any(d2 in view_out for d2, _k in c.also_units):
            why = "marked"
            o.marked_why[c.task]["basis_doc_view_out"] += 1
        if c.calc is not None:
            o.calc_found.append(c)
        if why is None and c.task in QT.REVIEW_TASKS:
            # 검수 관문(계약 §5.9 — D2-0520 ①② 에이전트 판정 파일 포함) — 다른 판정을 다 지난 후보에 마지막으로. 통과 전에는 그 과제(T14 는 그 규칙) 전체 보류
            why = REVIEW_DROP_OF.get(review_status(review, c))
        if why is None and c.passage_dup:
            o.passage_dup_kept[c.task] += 1
        if why is not None:
            for ch in chans:
                o.dropped[(c.task, ch)][why] += 1
            if c.pool:
                o.dropped[(PAIR, "pref_answer")][why] += 1
            continue
        if c.pool:
            pool.append(c)
        for ch in chans:
            if ch in ("sft", "sft_mcq"):
                o.sft.append(sft_record(c))
                if c.cut_chars:
                    o.sections_cut[c.task][0] += 1
                    o.sections_cut[c.task][1] += c.cut_chars
            elif ch == "pref":
                abst.append(c)
            elif c.rl_reason is not None:
                o.dropped[(c.task, "rl")][c.rl_reason] += 1
            elif rl_leak(c):
                o.dropped[(c.task, "rl")]["rl_answer_in_prompt"] += 1
            else:
                rl_keep[c.task].append(c)
    _unanswerable_share(o, rl_keep, seed)
    mrc_chance = (o.unanswerable_share or {}).get("chance", CHANCE_OPEN)
    for task in sorted(rl_keep):
        cs = rl_keep[task]
        ref = spec(task)["rl"]["ref"]
        if task in MRC_RL:
            chance = mrc_chance
        elif ref == "set-f1-1":
            item = str(rl_ref_args(cs[0])[1].get("item"))
            exp = [c.rl_expected for c in cs]
            # 주문 라벨(T4 — 닫힌 라벨 28 개): 「최선 상수 집합」(늘 같은 라벨 집합을 답할 때 기대 F1 의 최대) — 사람 결정 D2-0520 ④
            chance = (
                best_set_chance(exp, item) if item in BEST_CONST_ITEMS else set_chance(exp, item)
            )
        elif ref == "issue-1":
            chance = issue_chance([c.rl_expected for c in cs])
        else:
            chance = CHANCE_OPEN
        o.chance_of[task] = chance
        if chance >= CHANCE_MAX:
            o.dropped[(task, "rl")]["chance_too_high"] += len(cs)
            continue
        o.rl += [rl_record(c, chance) for c in cs]
    for t in o.ran:
        if "rl" in channels(t) and t not in o.chance_of:
            o.chance_of[t] = None
    _pairs(o, abst, pool, seed)
    o.sft.sort(key=lambda r: r["id"])
    o.rl.sort(key=lambda r: r["id"])
    o.pref.sort(key=lambda r: r["id"])
    return o


def _unanswerable_share(o: Built, rl_keep: dict[str, list[D.Cand]], seed: int) -> None:
    """답 없음 실행 몫(계약 §6.3 — GE153): 한 실행의 MRC 강화학습 과제 가운데 답 없음 u, 답 있는 스팬 a 에서 「늘 답 없음」의 기대 보상
    u / (u + a) 가 0.25 미만(3u < a)이 되게 답 없음 과제를 sha256 순으로 자름. 넘친 것은 강화학습에서만 unanswerable_over_share."""
    if not any(t in rl_keep for t in MRC_RL):
        return
    a = len(rl_keep.get("mrc_span", [])) + len(rl_keep.get("mrc_choice", []))
    us = sorted(rl_keep.get("mrc_unanswerable", []), key=lambda c: sha(f"unans:{seed}:{c.rid}"))
    umax = (a - 1) // 3 if a > 0 else 0
    keep, cut = us[:umax], us[umax:]
    if cut:
        o.dropped[("mrc_unanswerable", "rl")]["unanswerable_over_share"] += len(cut)
    if "mrc_unanswerable" in rl_keep:
        rl_keep["mrc_unanswerable"] = sorted(keep, key=lambda c: c.rid)
    u = len(keep)
    o.unanswerable_share = {
        "u": u,
        "a": a,
        "u_cut": len(cut),
        "chance": round(u / (u + a), 6) if (u + a) else CHANCE_OPEN,
    }


def _pairs(o: Built, abst: list[D.Cand], pool: list[D.Cand], seed: int) -> None:
    """선호 쌍(계약 §5.10): 「답 없음」 쌍(abstain_preferred)과 같은 수의 반대 쌍(answer_preferred — 답 있는 스팬에서 sha256 순)."""
    if PAIR not in o.ran:
        return
    n = min(len(abst), len(pool))
    ab = sorted(abst, key=lambda c: sha(f"pairbal:{seed}:{c.rid}"))
    if len(ab) > n:
        o.dropped[(PAIR, "pref")]["pair_unbalanced"] += len(ab) - n
    po = sorted(pool, key=lambda c: sha(f"pair:{seed}:{c.rid}"))
    if len(po) > n:
        o.dropped[(PAIR, "pref_answer")]["pair_not_selected"] += len(po) - n
    for c in ab[:n]:
        assert c.pair is not None
        o.pref.append(pref_record(c, c.pair))
    for c in po[:n]:
        o.pref.append(
            pref_record(
                c,
                {
                    "kind": "answer_preferred",
                    "prompt": c.sft_user,
                    "chosen": c.answer,
                    "rejected": QT.ABSTAIN,
                    "chosen_from": "answer.spans",
                    "rejected_from": "abstain-1",
                },
            )
        )


def _quantiles(xs: list[int]) -> dict[str, Any]:
    if not xs:
        return {"min": None, "p50": None, "max": None}
    return {"min": min(xs), "p50": statistics.median_low(xs), "max": max(xs)}


def _count(rows: list[dict[str, Any]], task: str) -> int:
    return sum(1 for r in rows if r["task_name"] == task)


def measures(o: Built, tasks: list[str], verifier_refs: Iterable[str]) -> dict[str, Any]:
    """build 의 measures(계약 §8.2) — 돌지 않은 과제는 키 없음, 해당 과제가 하나도 돌지 않은 칸은 null(재지 않음)."""
    order = [t for t in tasks if t in o.ran]
    order += sorted(t for t in o.ran if t not in order)  # 요청 이름과 다른 산출 이름(115 형사)
    ran = order
    names = DROP_NAMES + (PREC_REF_DROPS if o.prec_ref_ran else ())
    out_of = {"sft": o.sft, "sft_mcq": o.sft, "rl": o.rl, "pref": o.pref, "pref_answer": o.pref}
    by_input = {}
    for t in ran:
        for ch in channels(t):
            drop = o.dropped.get((t, ch), Counter())
            rows = out_of[ch]
            if ch == "sft":
                n_out = sum(1 for r in rows if r["task_name"] == t and not r["id"].endswith(":mcq"))
            elif ch == "sft_mcq":
                n_out = sum(1 for r in rows if r["task_name"] == t and r["id"].endswith(":mcq"))
            elif ch == "pref":
                n_out = sum(1 for r in rows if r["meta"]["pair"]["kind"] == "abstain_preferred")
            elif ch == "pref_answer":
                n_out = sum(1 for r in rows if r["meta"]["pair"]["kind"] == "answer_preferred")
            else:
                n_out = _count(rows, t)
            by_input[f"{t}.{ch}"] = {
                "in": int(o.found.get((t, ch), 0)),
                "out": n_out,
                "dropped": {
                    n: int(drop.get(n, 0))
                    for n in (names if t == "reference_articles" else DROP_NAMES)
                },
            }
    total_drop: Counter[str] = Counter()
    for v in by_input.values():
        total_drop.update(v["dropped"])
    ledger: dict[str, Any] = {
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total_drop.get(n, 0)) for n in names},
        "by_input": by_input,
    }
    if o.qa_records is not None:
        ledger["qa_records"] = o.qa_records
    items = {}
    for t in ran:
        chans = channels(t)
        held: dict[str, int] = {}
        for ch in chans:
            drop = o.dropped.get((t, ch), Counter())
            if ch == "sft":
                held |= {n: int(v) for n, v in sorted(drop.items()) if v}
            elif ch == "rl":
                held |= {f"rl:{n}": int(drop[n]) for n in RL_ONLY if drop.get(n)}
            else:
                held |= {f"{ch}:{n}": int(v) for n, v in sorted(drop.items()) if v}
        items[t] = {
            "candidates": max(int(o.found.get((t, ch), 0)) for ch in chans),
            "sft": _count(o.sft, t) if "sft" in chans else None,
            "rl": _count(o.rl, t) if "rl" in chans else None,
            "pref": _count(o.pref, t) if "pref" in chans else None,
            "held": held,
        }
        if "sft_mcq" in chans:
            items[t]["sft_mcq"] = sum(
                1 for r in o.sft if r["task_name"] == t and r["id"].endswith(":mcq")
            )
    pol_tasks = [t for t in ran if spec(t)["form"] == "polarity"]
    polarity = (
        {
            t: dict(
                sorted(
                    Counter(
                        r["meta"]["task"]["polarity"] for r in o.sft if r["task_name"] == t
                    ).items()
                )
            )
            for t in pol_tasks
        }
        if pol_tasks
        else None
    )
    pos: dict[str, Counter[str]] = defaultdict(Counter)
    for r in o.sft:
        if r["meta"]["task"]["form"] == "mcq":
            pos[r["task_name"]][r["messages"][-1]["content"][:1]] += 1
    mcq_ran = [t for t in ran if spec(t)["form"] == "mcq" or "sft_mcq" in channels(t)]
    answer_position = (
        {t: dict(sorted(pos.get(t, Counter()).items())) for t in mcq_ran} if mcq_ran else None
    )
    ctx: dict[str, list[int]] = defaultdict(list)
    for r in o.sft:
        c = r["meta"]["context"]
        ctx[c["mode"]].append(int(c["chars"]))
    boundary: dict[str, Any] = {name: 0 for name in B.BOUNDARY_OF.values()}
    by_task: dict[str, dict[str, int]] = {}
    for t in ran:
        drop = o.dropped.get((t, channels(t)[0]), Counter())
        by_task[t] = {n: int(drop.get(n, 0)) for n in B.BOUNDARY_OF}
        for n, code in B.BOUNDARY_OF.items():
            boundary[code] += int(drop.get(n, 0))
    boundary["excluded_upstream"] = sum(
        int(o.dropped.get((t, channels(t)[0]), Counter()).get("excluded_upstream", 0)) for t in ran
    )
    boundary["near_how"] = dict(sorted(o.near_how.items()))
    boundary["by_task"] = by_task
    # B5(marked) 의 사유 — 기록 표시·지문 문서를 학습 뷰가 뺀 사유·정답 구간 지워짐(후보 기준 — 채널 둘을 겹쳐 세지 않음)
    boundary["marked_why"] = {
        t: dict(sorted(o.marked_why[t].items())) for t in ran if o.marked_why.get(t)
    }
    # 근접 적중(B4)을 걸린 봉인 항목의 주인으로 나눔 — 사람 결정 D2-0501 ③(규칙은 그대로, 셈만). 과제마다 후보 기준(강화학습 채널과 겹쳐 세지 않음 — T2 는 서술형·4지 후보를 따로 셈)
    boundary["near_owner"] = {
        t: {
            k: int(o.near_owner.get(t, Counter()).get(k, 0))
            for k in ("same_law", "suspect_same_law", "other_law", "not_law_item")
        }
        for t in ran
    }
    # 근접 적중 완화(D2-0505 ④ — T9 만): 걸린 봉인 항목의 법령이 후보 법령과 달라 빼지 않은 후보의 주인 나눔(후보 기준)
    boundary["near_kept"] = {
        t: {k: int(o.near_kept.get(t, Counter()).get(k, 0)) for k in ("other_law", "not_law_item")}
        for t in ran
        if t in B.NEAR_RELAXED_TASKS
    }
    # 지문이 중복 표시로만 학습 뷰에서 빠졌지만 다시 넣은 MRC 후보 수(D2-0505 ⑥ — 끝까지 남은 것만)
    boundary["passage_dup_kept"] = {
        t: int(o.passage_dup_kept.get(t, 0))
        for t in ran
        if t in QT.DUP_PASSAGE_TASKS or t in o.dup_passage_tasks
    }
    # 지문 없는 꼴에서 정답이 질문(meta.qa.question — 보기 줄은 빼고: 4지 보기에는 정답이 늘 있음)에 든 수(계약 §5.1 — 셈만)
    aip = {
        t: sum(
            1
            for r in o.sft
            if r["task_name"] == t
            and r["meta"]["context"]["mode"] == "none"
            and in_prompt(r["meta"]["qa"]["answer"], r["meta"]["qa"]["question"])
        )
        for t in ran
        if "sft" in channels(t)
    }
    # T5 — 정답 죄명이 사실 글(지문 embedded)에 하나라도 그대로 있는 지시학습 수(계약 §5 T5 「SFT: 셈만」 — 강화학습은 rl_answer_in_prompt 로 뺌)
    for t in ran:
        if t == "charge_names":
            aip[t] = sum(
                1
                for r in o.sft
                if r["task_name"] == t
                and QT.charge_in_prompt(
                    QT.charge_items(r["meta"]["qa"]["answer"]), r["meta"]["qa"]["question"]
                )
            )
    ev_tasks = [t for t in ran if t in ("aihub_115_issue", "aihub_115_criminal_issue")]
    evidence = (
        {
            t: {
                "n": sum(
                    1
                    for r in o.sft
                    if r["task_name"] == t and r["meta"]["task"].get("evidence_span")
                ),
                "chars": sum(
                    r["meta"]["task"]["evidence_span"][1] - r["meta"]["task"]["evidence_span"][0]
                    for r in o.sft
                    if r["task_name"] == t and r["meta"]["task"].get("evidence_span")
                ),
                # 지문에서 정답 구간(참조조문·판결요지)을 뺀 몫 — 레코드 수·뺀 글자 합(D2-0505 ⑤)
                "sections_cut": {
                    "n": int(o.sections_cut[t][0]) if t in o.sections_cut else 0,
                    "chars": int(o.sections_cut[t][1]) if t in o.sections_cut else 0,
                },
            }
            for t in ev_tasks
        }
        if ev_tasks
        else None
    )
    pairs: dict[str, Any] | None = None
    if PAIR in ran:
        pc: dict[str, Counter[str]] = defaultdict(Counter)
        for r in o.pref:
            pc[r["meta"]["pair"]["kind"]][r["meta"]["source"]] += 1
        pairs = {
            k: dict(sorted(pc.get(k, Counter()).items()))
            for k in ("abstain_preferred", "answer_preferred")
        }
    vcount = Counter(r["meta"]["reward"]["verifier_ref"] for r in o.rl)
    rl_ran = [t for t in ran if "rl" in channels(t)]
    chance: dict[str, Any] | None = {t: o.chance_of.get(t) for t in rl_ran} if rl_ran else None
    if chance is not None and o.unanswerable_share is not None:
        chance["unanswerable_share"] = o.unanswerable_share
    return {
        "trainset.items": items,
        "trainset.ledger": ledger,
        "trainset.polarity": polarity,
        "trainset.chance": chance,
        "trainset.answer_position": answer_position,
        "trainset.share_tags": dict(
            sorted(
                Counter(n for r in o.sft + o.rl for n in r["meta"]["task"]["share_tags"]).items()
            )
        ),
        "trainset.context": {
            m: {"n": len(v), "chars": _quantiles(v)} for m, v in sorted(ctx.items())
        },
        "trainset.boundary": boundary,
        "trainset.verifiers": {ref: int(vcount.get(ref, 0)) for ref in sorted(set(verifier_refs))}
        if rl_ran
        else None,
        "trainset.evidence_chars": evidence,
        "trainset.answer_in_prompt": aip,
        "trainset.rule_calc": CT.measure(o.calc_found, o.sft) if CT.TASK in ran else None,
        "trainset.pairs": pairs,
        "trainset.review": None,  # 검수 관문(T12·T14 — 회차 4·5)
    }
