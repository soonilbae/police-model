# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803 — 모듈 한 글자 별칭(P·QP) · 축 표 A · 시트 재료 S
"""표본 에이전트 판정(inspector — 개발 단계 진단) 규칙 `qg-insp-1`(respgen.md §35.26 — 구현 회차 R-qg-insp).

입출력 없는 순수 함수만 둔다(명령 둘의 실행·검사는 `insprun.py`): 층 나눔·표본 뽑기(②) · 숨긴 번호·세션 배정(③) · 판정 시트 글(④ — 세션 지시서) ·
판정 파일 읽기·대조(⑤⑥) · 보고 지표(⑧). 같은 입력이면 같은 바이트(정렬·해시 순만 씀 — 실행 시각·난수 없음).

지위(§35.26 ①): 진단 전용 — 이 산출로 문항을 탈락·승인하지 않고 운영 경로는 읽지 않는다. 판정 품질 등급은 UNDECIDED.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from . import qgplan as P
from . import qvprompt as QP

RULE = "qg-insp-1"
#: 판정자 출력 JSON 스키마 파일(세션 지시서에 그대로 넣음 — §35.26 ⑤)
SCHEMA_FILE = Path(__file__).resolve().with_name("qg_inspect_schema_v1.json")

#: 축 닫힌 목록(§35.26 ⑤ 그대로 — 계약 상수). 보고만 축은 합격 판정에 넣지 않음
QG_INSPECT_AXES_V1: dict[str, tuple[str, ...]] = {
    "common": ("grounded", "scope_kept", "modality_kept", "answer_correct", "language"),
    "cpt": ("closed_book_named",),
    "sft_rl": ("exam_form", "distractor_valid", "answer_unique"),
    "sft": ("rationale_grounded",),
    "report_only": ("police_knowledge", "easy_risk"),
}
ALL_AXES = tuple(a for v in QG_INSPECT_AXES_V1.values() for a in v)
AXIS_TEXT_V1: dict[str, str] = {
    "grounded": "정답·근거가 판정용 근거 원문에서 도출되고, 원문 밖 사실에 기대지 않는다",
    "scope_kept": "원문보다 넓은 명제가 아니다 — 대상·절차·「~의 경우」·단서 같은 한정 문구를 보존한다",
    "modality_kept": "가능/의무/금지/재량(할 수 있다·하여야 한다·해서는 아니 된다)을 원문대로 보존한다",
    "answer_correct": "정답이 원문상 맞다 — 정답 키 오류·복수 정답·정답 없음은 fail",
    "language": "의미를 흐리는 어색함이 없다(사소한 문체는 pass — 의미를 흐릴 때만 fail)",
    "closed_book_named": "원문 없이도 질문이 무엇을 묻는지 이름으로 선다 — 「위 글」「이 조항」 같은 지시어에 기대지 않는다",
    "exam_form": "기출꼴 형식이다 — 질문·보기 꼴과 마지막 답 줄(「답: …」)이 바르다",
    "distractor_valid": "4지·O/X 의 오답이 원문상 틀리고 실무에서 헷갈릴 만하며, 정답 단서(길이·표현)가 없다 — 보기가 없는 꼴은 n_a",
    "answer_unique": "정답이 유일하다 — 오답마다 그것을 반박하는 근거가 원문에 있다 — 보기가 없는 꼴은 n_a",
    "rationale_grounded": "응답의 풀이 주장마다 원문과 맞는다 — 틀리거나 원문에 근거가 없는 주장이 하나라도 있으면 fail",
    "police_knowledge": "(보고만) 경찰 실무·법령 지식에 기대는 문항이다 — 일반 상식만으로 풀리면 fail",
    "easy_risk": "(보고만) 지나치게 쉽거나 추측으로 맞힐 위험이 없다 — 위험이 크면 fail",
}
LABELS_V1 = ("pass", "fail", "n_a", "undecided")
READS = ("first", "repeat")
MISSING_KINDS = ("undecided", "format", "quote_missing")
SESSION_MAX_V1 = 6  # 세션당 문항 상한(§35.26 ③)
REPEAT_MIN_V1 = 6  # 반복 판독 최소(§35.26 ③ — 30%(최소 6))
DROPPED_MIN_V1 = 1  # 탈락 사유마다 최소(§35.26 ②)
REASON_MAX_V1 = 200  # reason 글자 상한(§35.26 ⑤)
QUOTE_MIN_V1 = 2  # 인용 최소 글자(공백 접은 뒤 — 〔설계 범위〕 한 글자 맞추기를 막음)
SELF_AGREE_MIN_V1 = (
    0.80  # 사전 등록 해석 규칙(§35.26 ⑧) — 이보다 낮은 축의 검증자 대비 값은 「보고만」
)

#: 층 ⓑ 검증 탈락 사유의 가름(〔D2-1171 ② · 005443Z ①〕): 시트에 싣지 않음(수만 셈) · 뽑되 검증자 혼동행렬 밖(따로 보고)
VERIFY_NOT_SHOWN_V1 = ("blocklist", "unscannable")
VERIFY_NON_QUALITY_V1 = ("dedup", "used_in_sft")
#: 층 ⓒ 생성 단계 탈락 가운데 시트에 싣지 않는 사유(〔D2-1172〕 질문 글 없음 — 수만 셈)
GEN_NOT_SHOWN_V1 = ("qg.form_parse",)
#: 축별 대조(§35.26 ⑧ ⓑ) — inspector 축 ↔ gpt-oss 검사(값 pass = 검증자가 그 검사에서 문제없다고 봄)
AXIS_PAIRS_V1: dict[str, str] = {
    "scope_kept": "scope_narrow",
    "modality_kept": "modality_same",
    "answer_unique": "uniqueness",
    "grounded": "blind",
}
#: 꼴 묶음(mix gswap-group-1 과 같은 이름 — mcq4 | ox | short). gswap-group-1 은 답 줄 글로 가르나 CPT 문항은 답 줄이 없어 꼴 id 로 같은 이름에 대응(〔설계 범위〕)
GROUP_OF_FORM_V1: dict[str, str] = {
    "mcq4_v": "mcq4",
    "mcq4_p": "mcq4",
    "mcq4_a": "mcq4",
    "ox_k": "ox",
    "ox_a": "ox",
    "ox_pair": "ox",
    "tf_fix": "ox",
}
OPT4 = ("mcq4_v", "mcq4_p", "mcq4_a")
#: CPT 학습 글 렌더(mix blendmix._qa_text 의 span_sentence 꼴 사본 — 「물음: …\n답: …\n근거: …」 · mix 판 16 §55.1 보기 줄)
CPT_Q, CPT_A, CPT_E = "물음: ", "답: ", "근거: "
EVIDENCE_SEP = "\n\n[참조 조문 — 같은 문서]\n"  # qverify Builder 의 판정용 원문 이음(같은 글)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def canon(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def schema_text() -> str:
    return SCHEMA_FILE.read_text(encoding="utf-8")


def axes_for(mode: str, kind: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(판정 축, 보고만 축) — 용도·세션 갈래(verify = 풀이 없음 · rationale = SFT 응답 풀이)."""
    A = QG_INSPECT_AXES_V1
    judged = A["common"] + (A["cpt"] if mode == "cpt" else A["sft_rl"])
    if kind == "rationale":
        judged += A["sft"]
    return judged, A["report_only"]


def group_of(form: str) -> str:
    return GROUP_OF_FORM_V1.get(form, "short")


# ═════════════════════════════ 표본(§35.26 ②) ═════════════════════════════


def frac(x: float) -> Fraction:
    """몫을 십진 글로 읽은 분수(⌈0.2 × 15⌉ = 3 — 부동소수 0.2 × 15 = 3.0000000000000004 의 올림 4 를 막음)."""
    return Fraction(str(x))


def n_kept_layer(size: int, share: float, min_n: int) -> int:
    """층 ⓐ·ⓡ: 크기 ≤ min_n 이면 전수, 아니면 max(min_n, ⌈몫 × 크기⌉)."""
    if size <= min_n:
        return size
    return min(size, max(min_n, math.ceil(frac(share) * size)))


def n_dropped_layer(size: int, share: float, census: int) -> int:
    """층 ⓑ·ⓒ 사유마다: 크기 ≤ census(= min_per_stratum)면 전수, 아니면 max(1, ⌈몫 × 크기⌉)."""
    if size <= census:
        return size
    return min(size, max(DROPPED_MIN_V1, math.ceil(frac(share) * size)))


def draw(ids: Iterable[str], n: int, seed: int) -> list[str]:
    """층 안 sha256("insp:<seed>:<id>") 순(같으면 id 순) 앞 n."""
    return sorted(ids, key=lambda i: (sha(f"insp:{seed}:{i}"), i))[:n]


def n_repeat(total: int, share: float) -> int:
    if total <= 0:
        return 0
    return min(total, max(REPEAT_MIN_V1, math.ceil(frac(share) * total)))


def split_sessions(keys: Sequence[str], cap: int = SESSION_MAX_V1) -> list[list[str]]:
    """세션 수 = ⌈n ÷ cap⌉ · 크기 차 ≤ 1(앞 세션부터 하나씩 더) — 순서는 받은 그대로."""
    if not keys:
        return []
    k = math.ceil(len(keys) / cap)
    base, extra = divmod(len(keys), k)
    out, i = [], 0
    for j in range(k):
        m = base + (1 if j < extra else 0)
        out.append(list(keys[i : i + m]))
        i += m
    return out


# ═════════════════════════════ 렌더(§35.26 ④) ═════════════════════════════


def cpt_render(cand: Mapping[str, Any]) -> str:
    """CPT 학습 글 — mix `_qa_text`(span_sentence) 와 같은 꼴: 물음(+ 보기 줄) · 답 · 근거 문장(답에 이미 들어 있으면 생략)."""
    q = QP._q(cand)  # noqa: SLF001 — 같은 도구의 질문 꼴(qverify 기록 meta.qa.question 과 같음)
    opts = [str(o["text"]) for o in cand.get("options") or []]
    q += "".join(f"\n{chr(65 + i)}. {o}" for i, o in enumerate(opts))
    a = QP.cpt_answer(cand)
    s = f"{CPT_Q}{q}\n{CPT_A}{a}"
    sent = str(((cand.get("answer") or {}).get("sentence") or {}).get("text") or "")
    if sent and P.fold(sent) not in P.fold(a):
        s += f"\n{CPT_E}{sent}"
    return s


def answer_text(cand: Mapping[str, Any], mode: str) -> str:
    """정답 칸(§35.26 ④ — 4지는 글자와 보기 글)."""
    a = cand.get("answer") or {}
    form = str(cand.get("form"))
    if form in OPT4:
        lt = a.get("letter")
        opts = cand.get("options") or []
        txt = (
            opts[QP.LETTERS.index(lt)]["text"]
            if lt in QP.LETTERS and len(opts) == 4
            else a.get("text")
        )
        return f"{lt}. {txt}"
    if mode == "cpt":
        return QP.cpt_answer(cand)
    if form == "ox_pair":
        return ", ".join(str(a.get("letter") or ""))
    if form in ("ox_k", "ox_a"):
        return "O" if a.get("truth") else "X"
    return str(a.get("text") or "")


def evidence_of(cand: Mapping[str, Any], chunk_text: str, evidence: Mapping[str, str]) -> str:
    """판정용 근거 원문 = 청크 글 + 붙인 근거(qverify Builder 의 원문과 같은 이음)."""
    ev = "".join(
        EVIDENCE_SEP + evidence.get(str(x["doc_id"]), "")[int(x["start"]) : int(x["end"])]
        for x in cand.get("evidence_attached") or []
    )
    return chunk_text + ev


def shown_of(cand: Mapping[str, Any], mode: str, kind: str, chunk_text: str, evidence: Mapping[str, str],
             response: Mapping[str, Any] | None = None) -> dict[str, str]:  # fmt: skip
    """판정자에게 보이는 칸 넷(§35.26 ④ — mode·form 은 따로): rendered · answer · evidence. 생성 장부·검증 처분·꼬리표·사실 계획은 넣지 않음."""
    if mode == "cpt":
        rendered = cpt_render(cand)
    elif kind == "rationale":
        assert response is not None
        msgs = response["messages"]
        rendered = f"{msgs[0]['content']}\n\n{msgs[-1]['content']}"
    else:
        rendered = f"{QP.user_turn(cand)}\n\n{QP.answer_line(cand)}"
    return {
        "rendered": rendered,
        "answer": answer_text(cand, mode),
        "evidence": evidence_of(cand, chunk_text, evidence),
    }


# ═════════════════════════════ 검증자 표지(키 파일에만) ═════════════════════════════


def needs_uniq(form: str, mode: str) -> bool:
    """qverify Builder.needs_uniq 와 같은 규칙."""
    return form in OPT4 or (mode != "cpt" and form in ("ox_k", "ox_a", "ox_pair"))


def verifier_of_record(rec: Mapping[str, Any]) -> dict[str, Any]:
    """채택 기록의 gpt-oss 검사(값 pass = 문제없음 · fail · null = 그 검사 없음)."""
    v = ((rec.get("meta") or {}).get("qgen") or {}).get("verify") or {}
    bl = v.get("blind") or []
    ms = [b.get("match") for b in bl if b.get("match") is not None]
    u = v.get("uniqueness")
    ax = v.get("axes") or {}

    def tri(x: Any, good: bool) -> str | None:
        return None if x is None else ("pass" if bool(x) == good else "fail")

    return {
        "disposition": "accepted",
        "outcome": v.get("outcome"),
        "reason": None,
        "checks": {
            "blind": None if not ms else ("pass" if any(ms) else "fail"),
            "uniqueness": None
            if u is None
            else ("pass" if u.get("quotes_ok") and u.get("distinct") else "fail"),
            "scope_narrow": tri(ax.get("scope_narrow"), False),
            "modality_same": tri(ax.get("modality_same"), True),
        },
    }


def verifier_of_drop(reason: str, form: str, mode: str) -> dict[str, Any]:
    """검증 탈락(처분 줄 사유만 — 앞 단계는 지났고 그 사유의 검사가 fail, 그 뒤 검사는 돌지 않음 = null)."""
    c: dict[str, str | None] = dict.fromkeys(
        ("blind", "uniqueness", "scope_narrow", "modality_same")
    )
    if reason == "blind_mismatch":
        c["blind"] = "fail"
    else:
        c["blind"] = "pass"
        if needs_uniq(form, mode):
            c["uniqueness"] = "fail" if reason == "uniqueness_failed" else "pass"
        if reason == "scope_narrow":
            c["scope_narrow"] = "fail"
        if reason == "modality_changed":
            c["modality_same"] = "fail"
    return {"disposition": "dropped", "outcome": "dropped", "reason": reason, "checks": c}


# ═════════════════════════════ 시트 짓기(§35.26 ②③④⑦) ═════════════════════════════


@dataclass
class Pick:
    key: str  # "<kind>:<원 id>"
    id: str
    kind: str  # verify | rationale
    layer: str  # a 검증 통과 · b 검증 탈락 · c 생성 단계 탈락 · r SFT 응답(풀이)
    stratum: str
    confusion: bool
    verifier: dict[str, Any] | None
    route: str | None = None
    insp_id: str = ""


@dataclass
class SheetInputs:
    """inspect-sheet 의 모든 재료(읽기는 insprun) — 순수 함수 build_sheet 가 받음."""

    mode: str
    seed: int
    accepted_share: float
    dropped_share: float
    min_per_stratum: int
    repeat_share: float
    strata_by: str
    records: list[dict[str, Any]]  # target(qverify) 채택 기록
    outcomes: list[dict[str, Any]]  # report(qv_report) 처분 줄
    cands: list[dict[str, Any]]  # 후보 산출 줄 전부
    chunks: dict[str, str]  # 청크 id → 글
    evidence: dict[str, str]  # 근거 문서 id → 글
    answers: list[dict[str, Any]] | None = None  # SFT qanswer 기록(선택)
    leak_hit: Any = None  # (질문, 보기) → (꼴, 몫) | None — ndb-1(또는 시험 가짜)
    compare_text: Any = None  # (질문, 보기) → (줄기, 보기) | None(대조 불가)
    head: dict[str, Any] = field(default_factory=dict)  # 산출 머리에 옮겨 적을 입력 content_id 들
    focus: frozenset[str] | None = None  # §35.34 ⑨ VX-0 집중 목록 — 주면 층마다 그 id 전부(표집 수 대신) · None 이면 지금 그대로


def focus_draw(ids: Iterable[str], focus: frozenset[str], prefix: str, seed: int) -> list[str]:
    """집중 목록 모드의 층 추출 — 층 안에서 목록에 든 id 전부(순서는 표집과 같은 해시 순 — 세션 배정이 같은 규칙)."""
    return sorted((i for i in ids if i in focus), key=lambda i: (sha(f"{prefix}:{seed}:{i}"), i))


def _stratum_a(cand: Mapping[str, Any], strata_by: str, pre: str) -> str:
    src = str((cand.get("unit") or {}).get("source") or "_no_source")
    return f"{pre}|{src}" if strata_by == "source" else f"{pre}|{src}|{group_of(str(cand['form']))}"


def build_sheet(S: SheetInputs) -> dict[str, Any]:
    """→ {sheet(머리 — 원 id 없음), key(원 id ↔ 숨긴 번호 · 검증자 표지), inputs(숨긴 번호별 보이는 칸), sessions{이름: 지시서 글}}."""
    cand = {str(r["id"]): r for r in S.cands}
    recs = {str(r["id"]): r for r in S.records}
    strata: dict[str, dict[str, Any]] = {}
    not_shown: dict[str, Counter[str]] = {"b": Counter(), "c": Counter()}
    picks: list[Pick] = []

    def add_stratum(
        key: str, layer: str, ids: list[str], n: int, confusion: bool, **extra: Any
    ) -> list[str]:
        got = draw(ids, n, S.seed) if S.focus is None else focus_draw(ids, S.focus, "insp", S.seed)
        strata[key] = {
            "layer": layer,
            "population": len(ids),
            "drawn": len(got),
            "confusion": confusion,
            **extra,
        }
        return got

    def leak_excluded(c: Mapping[str, Any], layer: str) -> bool:
        """탈락 문항은 qverify 지문 거름을 지나지 않았음 — 시트에 싣기 전에 같은 ndb-1 로 대조(적중·대조 불가는 수만 셈)."""
        q = QP._q(c)  # noqa: SLF001
        opts = [str(o["text"]) for o in c.get("options") or []]
        ct = S.compare_text(q, opts) if S.compare_text is not None else (q, tuple(opts))
        if ct is None:
            not_shown[layer]["leak_unscannable"] += 1
            return True
        h = S.leak_hit(*ct) if S.leak_hit is not None else None
        if h is not None:
            not_shown[layer][f"leak_{h[0]}"] += 1
            return True
        return False

    # ⓐ 검증 통과(같은 qverify 실행의 pass·pass_split)
    by_a: dict[str, list[str]] = {}
    for rid in sorted(recs):
        by_a.setdefault(_stratum_a(cand[rid], S.strata_by, "a"), []).append(rid)
    for sk in sorted(by_a):
        ids = by_a[sk]
        for rid in add_stratum(
            sk, "a", ids, n_kept_layer(len(ids), S.accepted_share, S.min_per_stratum), True
        ):
            picks.append(
                Pick(f"verify:{rid}", rid, "verify", "a", sk, True, verifier_of_record(recs[rid]))
            )
    # ⓑ 검증 탈락(같은 실행의 dropped — 사유별)
    by_b: dict[str, list[str]] = {}
    verify_missing = 0
    for o in sorted(S.outcomes, key=lambda x: str(x["id"])):
        st = o.get("status")
        if st == "verify_missing":
            verify_missing += 1
            continue
        if st != "dropped":
            continue
        rs = str(o.get("reason"))
        if rs in VERIFY_NOT_SHOWN_V1:
            not_shown["b"][rs] += 1
            continue
        c = cand[str(o["id"])]
        if leak_excluded(c, "b"):
            continue
        by_b.setdefault(f"b|{rs}", []).append(str(o["id"]))
    for sk in sorted(by_b):
        ids = by_b[sk]
        rs = sk.split("|", 1)[1]
        conf = rs not in VERIFY_NON_QUALITY_V1
        n = n_dropped_layer(len(ids), S.dropped_share, S.min_per_stratum)
        for cid in add_stratum(sk, "b", ids, n, conf, reason=rs):
            c = cand[cid]
            picks.append(
                Pick(
                    f"verify:{cid}",
                    cid,
                    "verify",
                    "b",
                    sk,
                    conf,
                    verifier_of_drop(rs, str(c["form"]), S.mode),
                )
            )
    # ⓒ 생성 단계 탈락(후보 산출 dropped — qverify 가 받지 않은 문항 · 생성기 거름 지표)
    by_c: dict[str, list[str]] = {}
    for cid in sorted(cand):
        c = cand[cid]
        if c.get("status") != "dropped":
            continue
        rs = str(c.get("reason"))
        if rs in GEN_NOT_SHOWN_V1:
            not_shown["c"][rs] += 1
            continue
        if not str(c.get("question") or "").strip() or not (c.get("answer") or {}).get("sentence"):
            not_shown["c"]["no_text"] += 1
            continue
        if leak_excluded(c, "c"):
            continue
        by_c.setdefault(f"c|{rs}", []).append(cid)
    for sk in sorted(by_c):
        ids = by_c[sk]
        n = n_dropped_layer(len(ids), S.dropped_share, S.min_per_stratum)
        for cid in add_stratum(sk, "c", ids, n, False, reason=sk.split("|", 1)[1]):
            picks.append(Pick(f"verify:{cid}", cid, "verify", "c", sk, False, None))
    # ⓡ SFT 응답(qanswer 기록 — 풀이 세션, 검증자 혼동행렬 밖 · qanswer 품질)
    ans = {str(r["id"]): r for r in S.answers or []}
    by_r: dict[str, list[str]] = {}
    for aid in sorted(ans):
        by_r.setdefault(_stratum_a(cand[aid], S.strata_by, "r"), []).append(aid)
    for sk in sorted(by_r):
        ids = by_r[sk]
        for aid in add_stratum(
            sk, "r", ids, n_kept_layer(len(ids), S.accepted_share, S.min_per_stratum), False
        ):
            route = (((ans[aid].get("meta") or {}).get("qgen") or {}).get("answer") or {}).get(
                "route"
            )
            picks.append(
                Pick(f"rationale:{aid}", aid, "rationale", "r", sk, False, None, route=route)
            )
    # 숨긴 번호 — sha256("insp-id:<seed>:<열쇠>") 순(층·원 id 순서가 드러나지 않게)
    order = sorted(picks, key=lambda p: (sha(f"insp-id:{S.seed}:{p.key}"), p.key))
    width = max(3, len(str(len(order))))
    for i, p in enumerate(order, 1):
        p.insp_id = f"i{i:0{width}d}"
    # 반복 판독 — 전체 표본에서 sha256("insp-r:<seed>:<열쇠>") 순 앞 n
    rep_n = n_repeat(len(order), S.repeat_share)
    rep = {
        p.key for p in sorted(order, key=lambda p: (sha(f"insp-r:{S.seed}:{p.key}"), p.key))[:rep_n]
    }
    # 세션 — 갈래(verify → rationale)마다 첫 판독(숨긴 번호 순) 뒤 반복 판독(sha256("insp-rs:<seed>:<열쇠>") 순) — 반복 세션은 언제나 첫 판독과 다른 세션
    sessions: list[dict[str, Any]] = []
    for kind in ("verify", "rationale"):
        ks = [p for p in order if p.kind == kind]
        firsts = split_sessions([p.insp_id for p in ks])
        reps = split_sessions(
            [
                p.insp_id
                for p in sorted(
                    (p for p in ks if p.key in rep),
                    key=lambda p: (sha(f"insp-rs:{S.seed}:{p.key}"), p.key),
                )
            ]
        )
        for read, groups in (("first", firsts), ("repeat", reps)):
            for g in groups:
                sessions.append(
                    {"session": f"s{len(sessions) + 1:03d}", "kind": kind, "read": read, "items": g}
                )
    by_iid = {p.insp_id: p for p in order}
    inputs = []
    for p in order:
        c = cand[p.id]
        ch = S.chunks[str(c["unit"]["chunk_id"])]
        shown = shown_of(c, S.mode, p.kind, ch, S.evidence, ans.get(p.id))
        inputs.append(
            {"insp_id": p.insp_id, "kind": p.kind, "mode": S.mode, "form": str(c["form"]), **shown}
        )
    inp_by = {r["insp_id"]: r for r in inputs}
    briefs = {s["session"]: brief(s, [inp_by[i] for i in s["items"]], S.mode) for s in sessions}
    not_sampled = {
        "verify_missing": verify_missing,
        "verify_dropped": dict(sorted(not_shown["b"].items())),
        "gen_dropped": dict(sorted(not_shown["c"].items())),
    }
    reads = Counter(s["read"] for s in sessions for _ in s["items"])
    sheet = {
        "rule": RULE,
        "mode": S.mode,
        **S.head,
        "params": {"insp_seed": S.seed, "accepted_share": S.accepted_share, "dropped_share": S.dropped_share,
                   "min_per_stratum": S.min_per_stratum, "repeat_share": S.repeat_share, "strata_by": S.strata_by},
        "constants": constants(),
        "axes": {k: {"judged": list(axes_for(S.mode, k)[0]), "report_only": list(axes_for(S.mode, k)[1])}
                 for k in ("verify", "rationale") if any(p.kind == k for p in order)},
        "strata": {k: strata[k] for k in sorted(strata)},
        "not_sampled": not_sampled,
        "items": [{"insp_id": p.insp_id, "kind": p.kind, "stratum": p.stratum} for p in order],
        "sessions": sessions,
        "counts": {"sampled": len(order), "first_reads": reads["first"], "repeat_reads": reads["repeat"], "sessions": len(sessions),
                   "by_layer": {ly: sum(1 for p in order if p.layer == ly) for ly in ("a", "b", "c", "r")}},
        "schema_sha256": sha(schema_text()),
        "sessions_sha256": {k: sha(v) for k, v in sorted(briefs.items())},
    }  # fmt: skip
    key = {
        "rule": RULE,
        "items": [
            {"insp_id": p.insp_id, "id": p.id, "kind": p.kind, "layer": p.layer, "stratum": p.stratum, "confusion": p.confusion,
             "verifier": p.verifier, "route": p.route}
            for p in order
        ],
    }  # fmt: skip
    assert len(by_iid) == len(order)
    return {"sheet": sheet, "key": key, "inputs": inputs, "sessions": briefs}


def constants() -> dict[str, Any]:
    return {
        "QG_INSPECT_AXES_V1": {k: list(v) for k, v in QG_INSPECT_AXES_V1.items()},
        "labels": list(LABELS_V1),
        "session_max": SESSION_MAX_V1,
        "repeat_min": REPEAT_MIN_V1,
        "dropped_min": DROPPED_MIN_V1,
        "reason_max": REASON_MAX_V1,
        "quote_min": QUOTE_MIN_V1,
        "self_agree_min": SELF_AGREE_MIN_V1,
        "verify_not_shown": list(VERIFY_NOT_SHOWN_V1),
        "verify_non_quality": list(VERIFY_NON_QUALITY_V1),
        "gen_not_shown": list(GEN_NOT_SHOWN_V1),
        "axis_pairs": dict(AXIS_PAIRS_V1),
        "group_of_form": dict(GROUP_OF_FORM_V1),
    }


def _fenced(body: str, lang: str = "text") -> str:
    """물결 울타리 — 글 안의 가장 긴 물결 줄보다 길게(글이 울타리를 닫지 못하게)."""
    longest = cur = 0
    for ch in body:
        cur = cur + 1 if ch == "~" else 0
        longest = max(longest, cur)
    f = "~" * max(3, longest + 1)
    return f"{f}{lang}\n{body}\n{f}\n"


def _block(title: str, body: str, lang: str = "text") -> str:
    return f"#### {title}\n" + _fenced(body, lang)


def session_schema(session: str, read: str, axes: Sequence[str]) -> str:
    """세션 지시서에 넣는 스키마 — 계약 파일(qg_inspect_schema_v1.json)에서 축 enum 을 그 세션 갈래의 축으로 좁히고 session·read 를 고정한 사본."""
    sc = json.loads(schema_text())
    it = sc["properties"]["items"]["items"]
    it["properties"]["session"] = {"const": session}
    it["properties"]["read"] = {"const": read}
    it["properties"]["axes"]["items"]["properties"]["axis"]["enum"] = list(axes)
    return json.dumps(sc, ensure_ascii=False, indent=2)


def brief(s: Mapping[str, Any], items: Sequence[Mapping[str, Any]], mode: str) -> str:
    """세션 지시서(§35.26 ④ 입력 꼴 + ⑤ 출력 꼴 + 맹검 규칙) — 숨긴 번호·보이는 칸만. 원 id·검증 처분·꼬리표·생성 모델 이름은 넣지 않음."""
    judged, ro = axes_for(mode, str(s["kind"]))
    sess, read = s["session"], s["read"]
    lines = [
        f"# 문항 판정 세션 {sess} · 판독 {read}",
        "",
        f"이 세션은 학습용 문항 표본의 판정(개발 단계 진단)입니다. 아래 문항 {len(items)}개만 보고, 문항마다 「판정할 축」과 「보고만 축」 각각에 라벨 하나를 매깁니다.",
        "",
        "## 규칙",
        "1. 맹검 — 이 지시서 밖의 정보(다른 파일·다른 세션·저장소·웹)를 찾지 않습니다. 문항을 만든 과정이나 다른 판정은 주어지지 않으며 추측하지 않습니다.",
        "2. 「판정용 근거 원문」은 응시자(학습 모델)가 보지 못하는 글이며 판정의 유일한 근거입니다. 원문 문언을 신뢰하고, 현행 법령과 다를 것이라는 추정으로 판정하지 않습니다.",
        "3. 라벨: pass(이 축에서 문제 없음) · fail(문제 있음) · n_a(이 문항에 해당 없음) · undecided(판단할 근거를 댈 수 없음). 중간값을 만들지 않습니다.",
        f"4. pass·fail 에는 quote 가 필수입니다 — 이 문항의 「학습 글」·「정답」·「판정용 근거 원문」에서 글자 그대로(띄어쓰기 차이만 허용) 따온 {QUOTE_MIN_V1}자 이상 구절. "
        "인용할 구절을 댈 수 없으면 undecided 로 두고 reason 에 까닭을 적습니다. n_a·undecided 의 quote 는 빈 글이어도 됩니다.",
        f"5. reason 은 한 문장, {REASON_MAX_V1}자 이하입니다.",
        "6. 문항을 고쳐 쓰거나 정답을 새로 정하지 않습니다. 파일을 만들거나 고치지 않습니다.",
        f'7. 출력은 아래 스키마에 맞는 JSON 하나뿐입니다(앞뒤 설명 글 없이). 문항마다 insp_id 와 session = "{sess}" · read = "{read}" 를 적고, '
        "그 문항의 판정할 축과 보고만 축을 빠짐없이 한 번씩 적습니다.",
        "",
        "## 축 정의",
        *[f"- {a}: {AXIS_TEXT_V1[a]}" for a in (*judged, *ro)],
        "",
        "## 출력 스키마(JSON Schema)",
        _fenced(session_schema(sess, read, (*judged, *ro)), "json"),
        "## 출력 예(꼴만 — 값은 예시)",
        _fenced(
            canon(
                {
                    "items": [
                        {
                            "insp_id": "<숨긴 번호>",
                            "session": sess,
                            "read": read,
                            "axes": [
                                {
                                    "axis": judged[0],
                                    "label": "pass",
                                    "quote": "<원문 그대로의 구절>",
                                    "reason": "<한 문장>",
                                }
                            ],
                        }
                    ]
                }
            ),  # fmt: skip
            "json",
        ),
        "## 문항",
        "",
    ]
    for it in items:
        lines += [
            f"### 문항 {it['insp_id']}",
            f"- 용도: {it['mode']} · 꼴: {it['form']}",
            f"- 판정할 축: {', '.join(judged)}",
            f"- 보고만 축: {', '.join(ro)}",
            "",
            _block("학습 글", str(it["rendered"])),
            _block("정답", str(it["answer"])),
            _block("판정용 근거 원문 · 응시자는 보지 못함", str(it["evidence"])),
        ]
    return "\n".join(lines).rstrip("\n") + "\n"


# ═════════════════════════════ 판정 파일(§35.26 ⑤⑥) ═════════════════════════════


class JudgementError(Exception):
    """판정 파일을 받을 수 없음(시작 전 검사 — 거부). item = 검사 이름."""

    def __init__(self, item: str, message: str) -> None:
        super().__init__(message)
        self.item = item


def parse_file(text: str) -> dict[str, Any]:
    """판정 파일 글 → JSON. 글 전체가 코드 울타리 하나로 감싸였으면 벗김(〔설계 범위〕 — 바깥 꼴만 너그럽게, 안의 칸은 그대로 대조)."""
    t = text.strip()
    if t.startswith("```") and t.endswith("```") and t.count("```") == 2:
        t = t[3:-3]
        t = t.split("\n", 1)[1] if "\n" in t else ""
    try:
        doc = json.loads(t)
    except ValueError as e:
        raise JudgementError("insp.files_parse", f"JSON 으로 읽지 못합니다: {e}") from e
    if not isinstance(doc, Mapping) or not isinstance(doc.get("items"), list) or not doc["items"]:
        raise JudgementError(
            "insp.files_parse", '최상위가 {"items": [문항 …]}(비지 않음) 꼴이 아닙니다'
        )
    for i, it in enumerate(doc["items"]):
        if not isinstance(it, Mapping) or not all(
            isinstance(it.get(k), str) for k in ("insp_id", "session", "read")
        ):
            raise JudgementError(
                "insp.files_parse",
                f"items[{i}] 에 insp_id·session·read(글)가 없습니다 — 문항을 가릴 수 없음",
            )
    return dict(doc)


def file_session(doc: Mapping[str, Any]) -> tuple[str, str]:
    ss = {(str(it["session"]), str(it["read"])) for it in doc["items"]}
    if len(ss) != 1:
        raise JudgementError(
            "insp.ids_match", f"한 파일에 세션·판독이 여럿입니다 {sorted(ss)} — 세션마다 파일 하나"
        )
    return next(iter(ss))


def admit(files: Sequence[tuple[str, Mapping[str, Any]]], sheet: Mapping[str, Any]) -> list[str]:
    """시작 전 검사(§35.26 ⑥) — 거부 사유 목록(빈 목록 = 받음): 세션이 시트에 있고 판독이 같음 · 문항이 그 세션 배정 안(남음 거부) ·
    같은 (숨긴 번호, 판독) 두 번 없음 · 세션당 문항 ≤ 6 · 축 이름이 닫힌 목록(그 갈래의 판정·보고만 축) 안."""
    bad: list[str] = []
    sess = {s["session"]: s for s in sheet["sessions"]}
    seen_sess: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()
    kinds = {k: set(v["judged"]) | set(v["report_only"]) for k, v in sheet["axes"].items()}
    for name, doc in files:
        try:
            sid, read = file_session(doc)
        except JudgementError as e:
            bad.append(f"[{e.item}] {name}: {e}")
            continue
        s = sess.get(sid)
        if s is None or s["read"] != read:
            bad.append(f"[insp.ids_match] {name}: 세션 {sid}·판독 {read} 가 시트에 없습니다")
            continue
        if sid in seen_sess:
            bad.append(
                f"[insp.ids_match] {name}: 세션 {sid} 판정 파일이 둘입니다({seen_sess[sid]})"
            )
            continue
        seen_sess[sid] = name
        items = doc["items"]
        if len(items) > SESSION_MAX_V1:
            bad.append(
                f"[insp.session_size] {name}: 세션 {sid} 문항 {len(items)} > {SESSION_MAX_V1}"
            )
        extra = sorted({str(it["insp_id"]) for it in items} - set(s["items"]))
        if extra:
            bad.append(
                f"[insp.ids_match] {name}: 세션 {sid} 배정 밖 숨긴 번호 {extra[:5]}(남음 — 거부)"
            )
        for it in items:
            k = (str(it["insp_id"]), read)
            if k in seen:
                bad.append(
                    f"[insp.ids_match] {name}: 숨긴 번호 {k[0]}·판독 {read} 가 두 번 나옵니다"
                )
            seen.add(k)
            allowed = kinds.get(str(s["kind"]), set())
            for ax in it.get("axes") or []:
                a = ax.get("axis") if isinstance(ax, Mapping) else None
                if isinstance(a, str) and a not in allowed:
                    bad.append(
                        f"[insp.axes_closed] {name}: 문항 {k[0]} 의 축 {a!r} 가 닫힌 목록(이 세션 갈래 {sorted(allowed)}) 밖"
                    )
    return bad


def judge_item(
    it: Mapping[str, Any],
    judged: Sequence[str],
    report_only: Sequence[str],
    shown: Mapping[str, str],
) -> dict[str, Any]:
    """문항 하나의 판정 → {axes{축: {label | None, missing | None, quote_at | None}}, result ∈ pass | fail | undecided, reason{축: 글}}.
    결측(§35.26 ⑤): undecided · 형식 오류(라벨 밖 값·축 빠짐·축 두 번·quote/reason 꼴·reason 200자 초과) · 인용 불일치(pass·fail 인데 인용 없음 또는 입력에 그대로 없음)."""
    rows: dict[str, list[Mapping[str, Any]]] = {}
    for ax in it.get("axes") if isinstance(it.get("axes"), list) else []:
        if isinstance(ax, Mapping) and isinstance(ax.get("axis"), str):
            rows.setdefault(str(ax["axis"]), []).append(ax)
    out: dict[str, dict[str, Any]] = {}
    reasons: dict[str, str] = {}
    for a in (*judged, *report_only):
        got = rows.get(a) or []
        cell: dict[str, Any] = {"label": None, "missing": None, "quote_at": None}
        if len(got) != 1:
            cell["missing"] = "format"
            out[a] = cell
            continue
        r = got[0]
        lab, q, why = r.get("label"), r.get("quote"), r.get("reason")
        if (
            lab not in LABELS_V1
            or not isinstance(q, str)
            or not isinstance(why, str)
            or len(why) > REASON_MAX_V1
        ):
            cell["missing"] = "format"
        elif lab == "undecided":
            cell["missing"] = "undecided"
        elif lab in ("pass", "fail"):
            at = quote_at(q, shown)
            if at is None:
                cell["missing"] = "quote_missing"
            else:
                cell["label"], cell["quote_at"] = lab, at
        else:
            cell["label"] = lab
        if isinstance(why, str):
            reasons[a] = why
        out[a] = cell
    j = [out[a] for a in judged]
    if any(c["missing"] for c in j):
        result = "undecided"
    else:
        result = "fail" if any(c["label"] == "fail" for c in j) else "pass"
    return {"axes": out, "result": result, "reason": reasons}


def quote_at(q: str, shown: Mapping[str, str]) -> dict[str, Any] | None:
    """인용 위치(글 아님) — 학습 글 → 정답 → 판정용 근거 원문 순서로 접은 대조(qgplan.locate — 공백 차이만 허용). 2자 미만·없음 = None."""
    if len(P.fold(q)) < QUOTE_MIN_V1:
        return None
    for fld in ("rendered", "answer", "evidence"):
        loc = P.locate(str(shown[fld]), q)
        if loc is not None:
            return {"field": fld, "start": loc[0], "end": loc[1]}
    return None


# ═════════════════════════════ 지표(§35.26 ⑧) ═════════════════════════════


def _r(x: Fraction | float | None) -> float | None:
    return None if x is None else round(float(x), 6)


def _div(a: Fraction | int, b: Fraction | int) -> float | None:
    return None if not b else _r(Fraction(a) / Fraction(b))


def confusion(rows: Iterable[tuple[bool, bool, Fraction]]) -> dict[str, Any]:
    """2×2 — (inspector 결함 여부, 검증자 결함 판정 여부, 가중치). 결함 = 양성. 정밀도·재현율·κ·과잉 통과(검증자 통과 ∧ inspector 결함)·과잉 보류."""
    tp = fp = fn = tn = Fraction(0)
    n = 0
    for defect, flagged, w in rows:
        n += 1
        if defect and flagged:
            tp += w
        elif flagged:
            fp += w
        elif defect:
            fn += w
        else:
            tn += w
    tot = tp + fp + fn + tn
    kappa = None
    if tot:
        po = (tp + tn) / tot
        pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (tot * tot)
        kappa = None if pe == 1 else _r((po - pe) / (1 - pe))
    return {
        "n": n,
        "cells": {
            "defect_flagged": _r(tp),
            "ok_flagged": _r(fp),
            "defect_passed": _r(fn),
            "ok_passed": _r(tn),
        },
        "precision": _div(tp, tp + fp),
        "recall": _div(tp, tp + fn),
        "kappa": kappa,
        "agree": _div(tp + tn, tot),
        "over_pass": _r(fn),
        "over_pass_share": _div(fn, fn + tn),
        "over_hold": _r(fp),
        "over_hold_share": _div(fp, fp + tp),
    }


def metrics(
    sheet: Mapping[str, Any],
    key: Mapping[str, Any],
    reads: Mapping[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    """reads = {(숨긴 번호, 판독): judge_item 결과}. → inspection.json 의 셈 칸(counts · by_axis · overall · self_agreement · vs_verifier · gen_filter ·
    non_quality · qanswer_quality · axis_skew · interpretation). 첫 판독만 문항당 한 번(혼동행렬·축 셈) · 반복 판독은 자기 일치에만."""
    kitem = {k["insp_id"]: k for k in key["items"]}
    strata = sheet["strata"]
    expect = [(i, s["read"]) for s in sheet["sessions"] for i in s["items"]]
    judged_n = Counter(r for (_i, r) in expect if (_i, r) in reads)
    unrev = Counter(r for (i, r) in expect if (i, r) not in reads)
    miss = Counter(c["missing"] for v in reads.values() for c in v["axes"].values() if c["missing"])
    first = {i: reads[(i, "first")] for (i, r) in expect if r == "first" and (i, "first") in reads}
    by_axis: dict[str, dict[str, int]] = {}
    for v in first.values():
        for a, c in v["axes"].items():
            d = by_axis.setdefault(a, {"pass": 0, "fail": 0, "n_a": 0, "missing": 0})
            d["missing" if c["missing"] else c["label"]] += 1
    overall = Counter(v["result"] for v in first.values())

    def weight(iid: str) -> Fraction:
        st = strata[kitem[iid]["stratum"]]
        return Fraction(st["population"], st["drawn"])

    # ⓐ 자기 일치(반복 판독)
    pairs = [
        (i, first[i], reads[(i, "repeat")])
        for (i, r) in expect
        if r == "repeat" and i in first and (i, "repeat") in reads
    ]
    sa_axis: dict[str, dict[str, Any]] = {}
    for _i, a1, a2 in pairs:
        for a in a1["axes"]:
            c1, c2 = a1["axes"][a], a2["axes"].get(a) or {"missing": "format"}
            if c1["missing"] or c2["missing"]:
                continue
            d = sa_axis.setdefault(a, {"n": 0, "agree": 0})
            d["n"] += 1
            d["agree"] += int(c1["label"] == c2["label"])
    for d in sa_axis.values():
        d["share"] = _div(d["agree"], d["n"])
    vv = [
        (a1["result"], a2["result"])
        for _i, a1, a2 in pairs
        if a1["result"] != "undecided" and a2["result"] != "undecided"
    ]
    sa_overall = {
        "n": len(vv),
        "agree": sum(1 for x, y in vv if x == y),
        "share": _div(sum(1 for x, y in vv if x == y), len(vv)),
    }
    self_agreement = {
        "pairs": len(pairs),
        "by_axis": {a: sa_axis[a] for a in sorted(sa_axis)},
        "overall": sa_overall,
    }

    # ⓑ 검증자 대비 — 혼동행렬 모집단 = 층 ⓐ + 층 ⓑ 의 품질 판정 탈락(첫 판독만 · 미결 제외)
    conf_ids = sorted(i for i in first if kitem[i]["confusion"])
    decided = [i for i in conf_ids if first[i]["result"] in ("pass", "fail")]

    def rows(ids: Sequence[str], weighted: bool) -> list[tuple[bool, bool, Fraction]]:
        return [
            (
                first[i]["result"] == "fail",
                kitem[i]["verifier"]["disposition"] == "dropped",
                weight(i) if weighted else Fraction(1),
            )
            for i in ids
        ]

    by_pair: dict[str, Any] = {}
    for ia, va in AXIS_PAIRS_V1.items():
        ids = [i for i in conf_ids if (first[i]["axes"].get(ia) or {}).get("label") in ("pass", "fail")
               and (kitem[i]["verifier"]["checks"] or {}).get(va) in ("pass", "fail")]  # fmt: skip

        def prow(
            ids_: Sequence[str], weighted: bool, ia: str = ia, va: str = va
        ) -> list[tuple[bool, bool, Fraction]]:
            return [
                (
                    first[i]["axes"][ia]["label"] == "fail",
                    kitem[i]["verifier"]["checks"][va] == "fail",
                    weight(i) if weighted else Fraction(1),
                )
                for i in ids_
            ]

        by_pair[ia] = {
            "verifier_check": va,
            "weighted": confusion(prow(ids, True)),
            "sample": confusion(prow(ids, False)),
        }
    vs_verifier = {
        "population": {"items": len(conf_ids), "decided": len(decided), "undecided": len(conf_ids) - len(decided),
                       "unreviewed": sum(1 for k in kitem.values() if k["confusion"] and k["insp_id"] not in first)},
        "weighted": confusion(rows(decided, True)),
        "sample": confusion(rows(decided, False)),
        "by_axis": by_pair,
        "weight_rule": "첫 판독만 문항당 한 번 · 가중 = 그 추출 층의 모집단 수 ÷ 추출 수",
    }  # fmt: skip

    def layer_table(layer: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for sk, st in strata.items():
            if st["layer"] != layer:
                continue
            ids = [k["insp_id"] for k in kitem.values() if k["stratum"] == sk]
            got = [first[i]["result"] for i in ids if i in first]
            out[sk] = {"population": st["population"], "drawn": st["drawn"], "judged": len(got),
                       "pass": got.count("pass"), "fail": got.count("fail"), "undecided": got.count("undecided")}  # fmt: skip
        return out

    def pass_share(tab: Mapping[str, Mapping[str, int]]) -> dict[str, Any]:
        """잘못 버린 비율(탈락 가운데 inspector 합격) — 판정이 난 층만 · 층 모집단 수로 가중(§35.16 층 C 와 같은 셈)."""
        num = den = Fraction(0)
        sp = sn = 0
        for t in tab.values():
            d = t["pass"] + t["fail"]
            if not d:
                continue
            num += Fraction(t["pass"], d) * t["population"]
            den += t["population"]
            sp += t["pass"]
            sn += d
        return {"weighted": _div(num, den), "sample": _div(sp, sn), "scope_population": int(den)}

    gen_tab = layer_table("c")
    nq_tab = {k: v for k, v in layer_table("b").items() if not strata[k]["confusion"]}
    # ⓡ SFT 풀이 — rationale_grounded 를 경로별(§35.16 ⑦ 과 같은 분자 — qanswer 품질, 검증자 과잉 통과로 세지 않음)
    qa: dict[str, Any] = {}
    for i, v in sorted(first.items()):
        k = kitem[i]
        if k["kind"] != "rationale":
            continue
        c = v["axes"].get("rationale_grounded") or {}
        d = qa.setdefault(
            str(k["route"]),
            {"judged": 0, "fail": 0, "missing": 0, "w_fail": Fraction(0), "w_judged": Fraction(0)},
        )
        if c.get("missing"):
            d["missing"] += 1
            continue
        d["judged"] += 1
        d["w_judged"] += weight(i)
        if c.get("label") == "fail":
            d["fail"] += 1
            d["w_fail"] += weight(i)
    qanswer_quality = {
        r: {"judged": d["judged"], "fail": d["fail"], "missing": d["missing"], "fail_share": _div(d["fail"], d["judged"]),
            "fail_share_weighted": _div(d["w_fail"], d["w_judged"])}
        for r, d in sorted(qa.items())
    } or None  # fmt: skip
    skew = {
        a: {**d, "pass_share": _div(d["pass"], d["pass"] + d["fail"] + d["n_a"])}
        for a, d in sorted(by_axis.items())
    }
    # 사전 등록 해석 규칙(§35.26 ⑧ — 값 보기 전 고정)
    interp: dict[str, Any] = {}
    for ia in AXIS_PAIRS_V1:
        sa = (sa_axis.get(ia) or {}).get("share")
        op = by_pair[ia]["sample"]["over_pass"] or 0
        interp[ia] = {
            "self_agreement": sa,
            "use": "report_only" if (sa is None or sa < SELF_AGREE_MIN_V1) else "compare",
            "why": "자기 일치 미측정"
            if sa is None
            else (f"자기 일치 {sa} < {SELF_AGREE_MIN_V1}" if sa < SELF_AGREE_MIN_V1 else None),
            "cause_analysis": bool(op),
        }
    so = sa_overall["share"]
    interp["overall"] = {
        "self_agreement": so,
        "use": "report_only" if (so is None or so < SELF_AGREE_MIN_V1) else "compare",
        "why": "자기 일치 미측정"
        if so is None
        else (f"자기 일치 {so} < {SELF_AGREE_MIN_V1}" if so < SELF_AGREE_MIN_V1 else None),
        "cause_analysis": bool(vs_verifier["sample"]["over_pass"]),
        "rules": [
            f"자기 일치 < {SELF_AGREE_MIN_V1} 인 축은 그 축의 검증자 대비 값을 「보고만」으로(판정자 흔들림이 차이를 덮음)",
            "과잉 통과가 있는 축은 원인 분석 대상으로 기록 — inspector 결과로 산출을 덮어쓰지 않음",
            "같은 자료로 지침을 고친 개선은 같은 표본에서 재지 않음(다음 회차 새 표본)",
        ],
    }
    return {
        "counts": {
            "sampled": len(kitem),
            "reads_expected": {
                "first": sum(1 for _i, r in expect if r == "first"),
                "repeat": sum(1 for _i, r in expect if r == "repeat"),
            },
            "judged": {"first": judged_n["first"], "repeat": judged_n["repeat"]},
            "unreviewed": {"first": unrev["first"], "repeat": unrev["repeat"]},
            "missing": {k: miss[k] for k in MISSING_KINDS},
            "missing_unit": "축 칸(모든 판독)",
        },
        "by_axis": {a: by_axis[a] for a in sorted(by_axis)},
        "overall": {k: overall[k] for k in ("pass", "fail", "undecided")},
        "self_agreement": self_agreement,
        "vs_verifier": vs_verifier,
        "gen_filter": {"by_reason": gen_tab, "wrong_drop": pass_share(gen_tab)},
        "non_quality": {"by_reason": nq_tab, "pass": pass_share(nq_tab)},
        "qanswer_quality": qanswer_quality,
        "axis_skew": skew,
        "interpretation": interp,
    }
