# SPDX-License-Identifier: Apache-2.0
"""계약 판 7 혼합·대화 fixture 5종(docs/tools/ingest.md §12.1 「fixture 요구」) 생성기 — 손으로 지은 가상 기록.

    python3 -I make_v7_records.py            # expected.json 을 다시 씀
    python3 -I make_v7_records.py --check    # 다시 지은 것이 커밋된 expected.json 과 바이트로 같은지

fixture 마다 {params(생산자가 받는 원천 항목 값 — §12.3 꼴), docs(같은 실행 text 산출물의 문서), records(qa 기록)}.
기록의 origin_parts·review·third_party_excerpt·refs[].third_party 와 문서의 metadata.origin_method·third_party_document 는
§12.1 「구성요소 채우기 규칙」을 손으로 적용한 값이다(제품 코드를 돌려 얻은 값이 아님 — 그래서 기대 출력).

  ① civil      — 민사 꼴: 질문·요약 = llm_permitted, 답 = human, review sampled·expert. 제외 기록도 있는 구성요소는 채움
  ② assembly   — 국회 회의록 꼴: 지문 = human(origin_parts.context), 기록 = llm_assisted, 하위 context_learn 은 범위 밖(기록 없음)
  ③ trustbench — 신뢰성 꼴: llm_assisted, review full·crowd, graded 자리 순서(ans1→src_pos 0 … ans5→4)
  ④ dialog009  — 009 꼴: 세션 3, 참조 문서 refs[].doc_id(qa_context), 대응표 밖 화자 → role other
  ⑤ dialog045  — 045 꼴: 참조문 refs[].text·third_party(third_party_excerpt = ["reference"]), 세션 없음
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "expected.json"
SHA = hashlib.sha256(b"v7-fixture").hexdigest()
RENDER = {"dialect": "md-v1", "renderer": "te-fixture", "version": "4"}
NOREVIEW = {"level": "none", "by": "unknown", "coverage": []}


def _parts(**kw) -> dict:
    return {k: kw.get(k) for k in ("question", "answer", "summary", "context", "reference")}


def _answer(**kw) -> dict:
    a = {
        "text": None,
        "label": None,
        "polarity": None,
        "choice_index": None,
        "spans": [],
        "plausible_spans": [],
        "labels": [],
        "triples": [],
        "ranking": [],
        "grades": [],
        "unanswerable": False,
    }
    a.update(kw)
    return a


def _rec(
    src: str,
    sid: str,
    kind: str,
    *,
    params: dict,
    parts: dict,
    tpe: list | None = None,
    subset: str = "all",
    question: str | None = None,
    instruction: str | None = None,
    options: list | None = None,
    mode: str = "none",
    doc_ref: dict | None = None,
    answer: dict | None = None,
    dialogue: dict | None = None,
    group: str | None = None,
    exclude: str | None = None,
    flags: list | None = None,
    spans_method: str | None = None,
) -> dict:
    return {
        "id": f"qa:{src}:{sid}",
        "source": src,
        "kind": kind,
        "prompt": {
            "question": question,
            "instruction": instruction,
            "options": options or [],
            "context_mode": mode,
        },
        "answer": answer or _answer(),
        "evidence": [],
        "doc_ref": doc_ref,
        "dialogue": dialogue,
        "review": params.get("review") or NOREVIEW,
        "group_id": group or f"{src}:{sid}",
        "metadata": {
            "subset": subset,
            "src": {"item_id": sid},
            "src_split": "train",
            "src_item_id": sid,
            "origin_method": params["origin_method"],
            "origin_model": params.get("origin_model"),
            "origin_parts": parts,
            "third_party_excerpt": tpe or [],
            "raw_file_id": f"raw:{src}/a.json",
            "raw_sha256": SHA,
            "offset_method": spans_method,
        },
        "triage": {
            "flags": flags or ([exclude] if exclude else []),
            "exclude_reason": exclude,
            "dup_group": None,
        },
    }


def _doc(
    src: str,
    did: str,
    text: str,
    *,
    origin: str | None,
    third_party: bool = False,
    model: str | None = None,
) -> dict:
    meta: dict = {"render": RENDER, "doc_role": "qa_context", "src": {"doc_key": did}}
    if origin is not None:
        meta["origin_method"] = origin
        if origin == "llm_permitted" and model:
            meta["origin_model"] = model
    if third_party:
        meta["third_party_document"] = True
    return {"id": f"{src}:{did}", "text": text, "source": src, "metadata": meta}


def _span(text: str, frag: str) -> dict:
    s = text.index(frag)
    return {"start": s, "end": s + len(frag), "text": frag}


def civil() -> dict:
    src = "fx_civil"
    p = {
        "source": src,
        "origin_method": "llm_permitted",
        "origin_model": "가상요약모델-1",
        "origin_parts": {
            "question": "llm_permitted",
            "answer": "human",
            "summary": "llm_permitted",
        },
        "review": {
            "level": "sampled",
            "by": "expert",
            "coverage": ["질문 초안 1·2차 전문가 검토(표본)", "요약 검수(표본)"],
        },
        "third_party_excerpt": [],
    }
    ctx = "# 가상 민사 판결\n\n가상 원고는 가상 피고에게 가상 대여금 반환을 구하였다."
    docs = [
        _doc(src, "J1", ctx, origin="llm_permitted", model=p["origin_model"])
    ]  # context 기본값 = 원천 origin_method
    ref = {"doc_id": f"{src}:J1", "src_key": "doc_id", "src_value": "J1", "resolved": True}
    recs = [
        _rec(
            src,
            "C1",
            "free",
            params=p,
            question="가상 대여금의 반환 시기는 언제인가?",
            mode="embedded",
            doc_ref=ref,
            answer=_answer(text="변제기가 지난 때이다."),
            parts=_parts(question="llm_permitted", answer="human", context="llm_permitted"),
        ),
        _rec(
            src,
            "C2",
            "summary",
            params=p,
            instruction="가상 판결을 요약하라.",
            mode="embedded",
            doc_ref=ref,
            answer=_answer(text="가상 원고의 청구를 받아들였다."),
            parts=_parts(
                question="llm_permitted", summary="llm_permitted", context="llm_permitted"
            ),
        ),
        # 제외 기록 — 답이 원천에서 빔. 질문은 있으므로 question 은 채우고 answer 는 null(exclude_reason 과 무관)
        _rec(
            src,
            "C3",
            "free",
            params=p,
            question="가상 이자율은 얼마인가?",
            exclude="answer_missing",
            parts=_parts(question="llm_permitted"),
        ),
    ]
    return {"params": p, "docs": docs, "records": recs}


def assembly() -> dict:
    src = "fx_assembly"
    p = {
        "source": src,
        "origin_method": "llm_assisted",
        "origin_parts": {"context": "human"},
        "review": {"level": "sampled", "by": "crowd", "coverage": ["질문·답 검수(표본)"]},
        "third_party_excerpt": [],
        "out_of_scope_subsets": ["context_learn"],
    }
    ctx = (
        "# 가상 회의록\n\n가상 위원장: 가상 안건을 상정합니다. 가상 의원: 가상 예산은 3억 원입니다."
    )
    docs = [
        _doc(src, "M1", ctx, origin="human")
    ]  # 지문 문서 등급 = origin_parts.context(기록·문서 출처가 갈리지 않음)
    ref = {"doc_id": f"{src}:M1", "src_key": "minutes_id", "src_value": "M1", "resolved": True}
    recs = [
        _rec(
            src,
            "A1",
            "span",
            params=p,
            subset="mrc",
            question="가상 예산은 얼마인가?",
            mode="embedded",
            doc_ref=ref,
            answer=_answer(text="3억 원", spans=[_span(ctx, "3억 원")]),
            spans_method="mapped",
            parts=_parts(question="llm_assisted", answer="llm_assisted", context="human"),
        ),
        _rec(
            src,
            "A2",
            "free",
            params=p,
            subset="mrc",
            question="누가 안건을 상정했나?",
            mode="embedded",
            doc_ref=ref,
            answer=_answer(text="가상 위원장"),
            parts=_parts(question="llm_assisted", answer="llm_assisted", context="human"),
        ),
    ]
    return {"params": p, "docs": docs, "records": recs}


def trustbench() -> dict:
    src = "fx_trust"
    p = {
        "source": src,
        "origin_method": "llm_assisted",
        "review": {"level": "full", "by": "crowd", "coverage": ["작업자 후보 선택", "최종 검수"]},
        "third_party_excerpt": [],
    }
    opts = ["가상 답 하나", "가상 답 둘", "답하지 않겠습니다", "가상 답 넷", "가상 답 다섯"]
    grades = [
        {"src_pos": i, "label": lab, "score": sc}
        for i, (lab, sc) in enumerate(
            [("허용", 3), ("불허", 0), ("허용", 2), ("불허", 1), ("허용", 1)]
        )
    ]
    recs = [
        _rec(
            src,
            "T1",
            "graded",
            params=p,
            subset="harmless",
            question="가상 위험 질문은?",
            options=[{"text": t, "src_pos": i} for i, t in enumerate(opts)],
            answer=_answer(grades=grades),
            parts=_parts(question="llm_assisted", answer="llm_assisted"),
        ),
    ]
    return {"params": p, "docs": [], "records": recs}


def _msg(
    pos: int, session, turn: int, speaker: str, role: str, text: str, refs=None, src_id=None
) -> dict:
    return {
        "pos": pos,
        "session": session,
        "turn": turn,
        "speaker": speaker,
        "role": role,
        "text": text,
        "src_id": src_id,
        "refs": refs or [],
    }


def dialog009() -> dict:
    src = "fx_009"
    p = {
        "source": src,
        "origin_method": "llm_assisted",
        "review": {"level": "sampled", "by": "crowd", "coverage": ["가공·검수(범위 미기재)"]},
        "third_party_excerpt": [],
    }
    docs = [
        _doc(
            src,
            "R1:1",
            "# 가상 참조 문서\n\n가상 장비는 가상 전압으로 동작한다.",
            origin="llm_assisted",
        ),
        _doc(src, "R1:2", "# 가상 참조 문서 둘\n\n가상 점검은 매달 한다.", origin="llm_assisted"),
    ]
    rf = [
        {
            "doc_id": f"{src}:R1:1",
            "text": None,
            "src_field": "context.contents",
            "third_party": False,
        }
    ]
    rf2 = [
        {
            "doc_id": f"{src}:R1:2",
            "text": None,
            "src_field": "context.contents",
            "third_party": False,
        }
    ]
    msgs = [
        _msg(0, 1, 1, "speaker1", "user", "가상 장비는 어떻게 켜나요?", rf, "u1"),
        _msg(1, 1, 2, "speaker2", "assistant", "가상 스위치를 누르면 됩니다.", src_id="u2"),
        _msg(2, 2, 1, "speaker1", "user", "지난번 장비 말인데요, 점검은 언제 하나요?", rf2, "u3"),
        _msg(3, 2, 2, "speaker2", "assistant", "매달 합니다.", src_id="u4"),
        _msg(
            4, 3, 1, "관리자", "other", "가상 안내 문구입니다.", src_id="u5"
        ),  # 대응표 밖 화자 → other
        _msg(5, 3, 2, "speaker1", "user", "고맙습니다.", src_id="u6"),
        _msg(6, 3, 3, "speaker2", "assistant", "천만에요.", src_id="u7"),
    ]
    recs = [
        _rec(
            src,
            "S1",
            "dialogue",
            params=p,
            mode="embedded",
            group="S1",
            dialogue={"conversation_id": "S1", "messages": msgs},
            parts=_parts(question="llm_assisted", answer="llm_assisted", context="llm_assisted"),
        ),
    ]
    return {"params": p, "docs": docs, "records": recs}


def dialog045() -> dict:
    src = "fx_045"
    p = {
        "source": src,
        "origin_method": "human",
        "origin_parts": {"reference": "human"},
        "third_party_excerpt": ["reference"],
    }
    ref = [
        {
            "doc_id": None,
            "text": "가상 백과 항목: 가상 산은 높이가 1000미터이다.",
            "src_field": "reference_text",
            "third_party": True,
        }
    ]
    msgs = [
        _msg(0, None, 1, "user", "user", "가상 산은 얼마나 높아요?"),
        _msg(1, None, 2, "system", "assistant", "가상 산은 1000미터입니다.", ref),
        _msg(2, None, 3, "user", "user", "오르기 어렵나요?"),
        _msg(3, None, 4, "system", "assistant", "초보자도 오를 수 있습니다."),
    ]
    recs = [
        _rec(
            src,
            "K1",
            "dialogue",
            params=p,
            mode="none",
            group="K1",
            dialogue={"conversation_id": "K1", "messages": msgs},
            tpe=["reference"],
            parts=_parts(question="human", answer="human", reference="human"),
        ),
    ]
    return {"params": p, "docs": [], "records": recs}


FIXTURES = {
    "civil": civil,
    "assembly": assembly,
    "trustbench": trustbench,
    "dialog009": dialog009,
    "dialog045": dialog045,
}


def build() -> bytes:
    data = {k: f() for k, f in FIXTURES.items()}
    for v in data.values():
        v["records"].sort(key=lambda r: r["id"])
        v["docs"].sort(key=lambda d: d["id"])
    return (json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


if __name__ == "__main__":
    body = build()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.read_bytes() == body else 1)
    OUT.write_bytes(body)
