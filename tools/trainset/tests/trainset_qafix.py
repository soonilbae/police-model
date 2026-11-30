# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""trainset 구현 회차 3 합성 fixture — 가상 QA 원천 다섯(115·형사·행정·행정문서 MRC·민사)과 그 정제 문서·반입 QA 기록·표시 겹.

실데이터를 쓰지 않는다(글은 모두 지어낸 가상 사건·가상 조문). 경계·판정마다 걸리는 기록을 하나씩 둔다:
- 115 `qa:x:1` — 보존 목록의 기록 단위(exclude_item) → held_out(TS-15 기록 단위)
- 115 `qa:aihub_115:D1` — exclude_doc 기록 단위 → 그 지문 문서(A13)를 가리키는 다른 기록 `D2` 까지 held_out
- 115 `qa:aihub_115:M1` — 표시 겹의 기록 평가 겹침(item) → marked
- 형사 법령 문답 — 보존 조(가상법 제5조) held_out · 그 오답 보기 distractor_of_held_out · v0.1 조(제9조) held_out_v01 · 조 문법 밖 · 법령 없음 · 질문에 정답 조
- MRC — 스팬 7·보기 2(하나는 정답이 지문 스팬이 아님)·답 없음 5(그럴듯한 스팬 없는 것 1) → 답 없음 몫 3u < a 로 자름 · 선호 쌍 같은 수
- 민사 — 판결 문답(인용 조 있음·없는 조 인용·「법조문 제시」 지시 유형) · 결정 문답(판결 밖 하위)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import trainset_testlib as L
from pmodel_trainset import doctasks as D
from pmodel_trainset import nearhash as NH

ORIGIN_PARTS = {
    "question": "human",
    "answer": "human",
    "context": "human",
    "reference": None,
    "summary": None,
}


def qa_rec(
    rid: str,
    source: str,
    kind: str,
    subset: str,
    *,
    question: str | None = None,
    instruction: str | None = None,
    options: list[str] | None = None,
    answer: dict[str, Any] | None = None,
    doc_id: str | None = None,
    context_mode: str = "ref",
    evidence: list[dict[str, Any]] | None = None,
    src: dict[str, Any] | None = None,
    origin: str = "human",
    review: tuple[str, str] = ("none", "unknown"),
) -> dict[str, Any]:
    ans = {
        "text": None, "label": None, "polarity": None, "choice_index": None, "spans": [], "plausible_spans": [],
        "labels": [], "triples": [], "ranking": [], "grades": [], "unanswerable": False, **(answer or {}),
    }  # fmt: skip
    return {
        "id": rid,
        "source": source,
        "kind": kind,
        "prompt": {
            "question": question,
            "instruction": instruction,
            "options": [{"text": t, "src_pos": i} for i, t in enumerate(options or [])],
            "context_mode": context_mode,
        },
        "answer": ans,
        "evidence": evidence or [],
        "doc_ref": None
        if context_mode == "none"
        else {"doc_id": doc_id, "src_key": "k", "src_value": "v", "resolved": doc_id is not None},
        "dialogue": None,
        "review": {"level": review[0], "by": review[1], "coverage": []},
        "group_id": f"g:{rid}",
        "metadata": {
            "subset": subset,
            "src": src or {},
            "src_split": "train",
            "src_item_id": rid,
            "origin_method": origin,
            "origin_model": None,
            "origin_parts": ORIGIN_PARTS,
            "third_party_excerpt": [],
            "raw_file_id": "raw:x",
            "raw_sha256": "0" * 64,
            "offset_method": None,
        },  # fmt: skip
        "triage": {"flags": [], "exclude_reason": None, "dup_group": None},
    }


def _doc(did: str, source: str, kind: str, text: str, role: str | None = None) -> dict[str, Any]:
    d = L._doc(did, source, kind, text, {})  # noqa: SLF001
    if role is not None:
        d["metadata"]["doc_role"] = role
    return d


def span(text: str, part: str) -> dict[str, Any]:
    k = text.index(part)
    return {"start": k, "end": k + len(part), "text": part}


# ───────────────────────────── 115 ─────────────────────────────


def p115() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs, recs = [], []
    for k in range(1, 16):
        t = (
            f"# 가상 사건 [A{k}]\n\n## 재결요지\n\n가상 사건 {k} 의 청구는 이유 없다.\n\n## 주문\n\n청구를 기각한다.\n\n## 판결요지\n\n가상 사건 {k} 의 처분은 가상법 제{k}조에 따라 적법하다.\n\n"
            f"## 참조조문\n\n가상법 제{k}조\n\n## 이유\n\n가상 사건 {k} 에서 관청의 처분이 적법한지 판단한 이유이다.\n\n"
            f"4. 관계법령\n\n가. 가상법 제{k}조\n\n5. 인정사실\n\n처분이 있었던 사실이 인정된다."
        )  # D2-0505 ⑤·D2-0510 ②: 재결요지·판결요지·참조조문 구간과 이유 안 관계법령 소절은 지시학습 지문에서 빠짐
        docs.append(_doc(f"aihub_115:adjud:A{k}", "aihub_115", "p115_adjudication", t))

    def rec(
        rid: str, k: int, cls: str, pol: str, refs: str, q: str | None = None
    ) -> dict[str, Any]:
        return qa_rec(
            rid, "aihub_115", "boolean", "issue_qa", question=q or f"가상 사건 {k} 에서 관청이 신고를 받지 않은 처분이 적법한지 여부",
            answer={"label": {"yes": "긍정", "no": "부정", "unknown": "불명"}[pol], "polarity": pol},
            doc_id=f"aihub_115:adjud:A{k}",
            evidence=[{"text": f"사건 {k} 요지", "start": None, "end": None, "src_field": "summ_contxt"},
                      {"text": f"사건 {k} 에서 신고 기한을 넘긴 사정이 인정된다", "start": None, "end": None, "src_field": "summ_pass"}],
            src={"class_name": cls, "reference_rules": refs},
        )  # fmt: skip

    for i in range(1, 7):
        recs.append(
            rec(
                f"qa:aihub_115:C{i}",
                i,
                "형사A(생활형)",
                "yes" if i % 2 else "no",
                f"가상법 제{i}조, 제{i + 1}조",
            )
        )
        recs.append(
            rec(
                f"qa:aihub_115:N{i}", i + 6, "행정", "no" if i % 3 else "yes", f"가상시설법 제{i}조"
            )
        )
    recs.append(rec("qa:aihub_115:U1", 13, "행정", "unknown", "가상법 제2조"))
    recs.append(rec("qa:aihub_115:R1", 14, "행정", "yes", "별표 1"))
    recs.append(rec("qa:aihub_115:D1", 13, "행정", "yes", "가상법 제3조"))
    recs.append(rec("qa:aihub_115:D2", 13, "행정", "no", "가상법 제4조"))
    recs.append(rec("qa:aihub_115:M1", 15, "행정", "yes", "가상법 제6조"))
    recs.append(rec("qa:x:1", 15, "행정", "no", "가상법 제7조"))
    recs.append(
        qa_rec("qa:aihub_115:QA_1", "aihub_115", "free", "other_qa", question="공직유관단체는 무엇입니까?",
               answer={"text": "가상 단체입니다."}, context_mode="none")
    )  # fmt: skip
    return docs, recs


# ───────────────────────────── 형사·행정 ─────────────────────────────

LAWQA_INSTR = "질의에 대한 응답은 5어절 이상의 서술형으로 생성하시오."


def lawqa(
    source: str, distractor_key: str, leak_key: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pre = source
    docs = [
        _doc(f"{pre}:law:000001", source, "law", "# 가상법\n\n## 제1조(목적)\n\n이 법은 가상 질서의 유지를 목적으로 한다."),
        _doc(f"{pre}:prec:P1", source, "precedent", "# 가상 판결\n\n## 주문\n\n피고인은 무죄.\n\n## 이유\n\n가상 판결의 이유이다."),
        _doc(f"{pre}:prec:P2", source, "precedent", "# 가상 판결 둘\n\n## 주문\n\n상고를 기각한다.\n\n## 이유\n\n둘째 판결의 이유이다."),
    ]  # fmt: skip
    ld = f"{pre}:law:000001"

    def law(
        rid: str, title: str, sm: str, q: str, a: str, ministry: str = "법무부"
    ) -> dict[str, Any]:
        return qa_rec(f"qa:{source}:{rid}", source, "free", "law_qa", question=q, instruction=LAWQA_INSTR,
                      answer={"text": a}, doc_id=ld, src={"title": title, "smClass": sm, "ministry": ministry})  # fmt: skip

    recs = [
        law("L01", "가상법", "제2조 ", "신고인은 언제까지 신고하여야 하나요?", "사유가 생긴 날부터 30일 이내에 신고하여야 합니다.", "경찰청,행정안전부"),
        law("L02", "가상법", "제6조", "기록 열람은 언제까지 하게 하여야 하나요?", "청구일부터 7일 이내에 열람하게 하여야 합니다.", "행정안전부"),
        law("L03", "가상 시설법", "제4조", "통보를 받은 관리자는 언제까지 시설을 개선하나요?", "90일 이내에 개선하여야 합니다.", "경찰청"),
        law("L04", "가상법", "제5조", "보호 조치는 얼마 동안 할 수 있나요?", "24시간을 넘지 않는 범위에서 할 수 있습니다."),
        law("L05", "가상법", distractor_key, "보존 조의 오답 보기가 된 조에 관한 질문입니까?", "그 조의 내용입니다."),
        law("L06", "가상법", "제9조", "실적 보고는 언제까지 하나요?", "매년 3월 31일까지 보고합니다."),
        law("L07", "가상법", "제3항", "조 문법 밖의 칸을 가진 질문입니까?", "그렇습니다."),
        law("L08", "없는법", "제1조", "없는 법령의 조문을 묻는 질문입니까?", "그렇습니다."),
        law("L09", "가상법", leak_key, f"가상법 {leak_key}에 따른 내용은 무엇인가요?", "그 조의 내용입니다."),
        qa_rec(f"qa:{source}:P01", source, "free", "prec_qa", question="가상 판결에서 피고인은 어떻게 되었나요?",
               instruction="질의에 대한 응답은 ‘주문’의 내용을 포함하여 서술형으로 생성하시오.", answer={"text": "피고인은 무죄가 선고되었습니다."},
               doc_id=f"{pre}:prec:P1"),
        qa_rec(f"qa:{source}:P02", source, "free", "prec_qa", question="지문을 찾지 못한 판결의 질문입니까?",
               instruction=LAWQA_INSTR, answer={"text": "그렇습니다."}, doc_id=None),
        qa_rec(f"qa:{source}:S01", source, "summary", "prec_sum", instruction="‘주문’의 내용을 포함하여 요약하시오.",
               answer={"text": "둘째 판결은 상고를 기각한 사건입니다."}, doc_id=f"{pre}:prec:P2"),
        qa_rec(f"qa:{source}:S02", source, "summary", "prec_sum", instruction="‘주문’의 내용을 포함하여 요약하시오.",
               answer={"text": "지문 없는 요약입니다."}, doc_id=None),
        qa_rec(f"qa:{source}:S03", source, "summary", "prec_sum", instruction="‘주문’의 내용을 포함하여 요약하시오.",
               answer={"text": "아주 긴 요약. " * 600}, doc_id=f"{pre}:prec:P2"),
    ]  # fmt: skip
    return docs, recs


# ───────────────────────────── 행정문서 MRC ─────────────────────────────


def mrc() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs, recs = [], []
    for k in range(1, 18):
        t = (f"가상 행정문서 {k} 호. 위원회는 위원장 포함 {k + 3}인으로 구성한다. 회의는 매월 {k}일에 시청 {k}층 회의실에서 연다. "
             f"담당 부서는 가상{k}과이며 문의는 가상{k}과로 한다.")  # fmt: skip
        docs.append(
            _doc(f"aihub_mrc016:D{k:02d}", "aihub_mrc016", "mrc_context", t, role="qa_context")
        )
    docs[16]["text"] = "가상 행정문서 17 호. 지원 대상은 다음과 같다.\n\n○ 가상 아동\n\n○ 가상 가족"
    text = {d["id"]: d["text"] for d in docs}

    def r(rid: str, kind: str, sub: str, k: int, q: str, **a: Any) -> dict[str, Any]:
        return qa_rec(f"qa:aihub_mrc016:{rid}", "aihub_mrc016", kind, sub, question=q, doc_id=f"aihub_mrc016:D{k:02d}",
                      context_mode="embedded", **a)  # fmt: skip

    span_q = {
        1: "가상 행정문서 1 호의 위원회는 몇 명으로 구성되나",  # 차단목록 파생 층(질문 + 정답)
        2: "두 번째 행정문서에서 위원회 정원은 어떻게 정해졌어",
        3: "셋째 공문이 정한 위원 수를 알려 줘",
        4: "넷째 문서에 적힌 위원회 구성 인원은 얼마지",
        5: "다섯째 공문의 위원회 정원은 몇이야",
        6: "여섯 번째 문서에 따르면 참여 인원 규모는",
        7: "가상 행정문서 7 호의 위원회는 몇 명으로 구성되나",  # 봉인 문항 근접 색인(같은 글)
    }
    for k in range(1, 8):
        t = text[f"aihub_mrc016:D{k:02d}"]
        part = f"위원장 포함 {k + 3}인"
        recs.append(
            r(
                f"S{k}",
                "span",
                "span_extraction",
                k,
                span_q[k],
                answer={"text": part, "spans": [span(t, part)]},
            )
        )
    recs.append(
        r(
            "B1",
            "boolean",
            "text_entailment",
            8,
            "가상 행정문서 8 호의 회의는 매월 8일에 열리나",
            answer={"label": "Yes", "polarity": "yes"},
        )
    )
    recs.append(
        r(
            "B2",
            "boolean",
            "text_entailment",
            9,
            "가상 행정문서 9 호의 회의는 매월 1일에 열리나",
            answer={"label": "No", "polarity": "no"},
        )
    )
    recs.append(
        r(
            "C1",
            "choice",
            "multiple_choice",
            10,
            "가상 행정문서 10 호의 담당 부서는 어디인가",
            options=["가상1과", "가상10과", "가상2과"],
            answer={"choice_index": 1, "text": "가상10과"},
        )
    )
    recs.append(
        r(
            "C2",
            "choice",
            "multiple_choice",
            11,
            "가상 행정문서 11 호의 회의 장소의 성격은 무엇인가",
            options=["야외", "실내 회의실", "온라인"],
            answer={"choice_index": 1, "text": "실내 회의실"},
        )
    )
    multi = (
        "○ 가상 아동\n\n○ 가상 가족"  # 여러 줄 스팬 — 강화학습 답 줄로 쓸 수 없음(multiline_span)
    )
    recs.append(
        r("S17", "span", "span_extraction", 17, "열일곱째 문서의 지원 대상은 누구누구인가",
          answer={"text": multi, "spans": [span(text["aihub_mrc016:D17"], multi)]})
    )  # fmt: skip
    for k in range(12, 17):
        t = text[f"aihub_mrc016:D{k:02d}"]
        pl = [span(t, f"가상{k}과")] if k != 16 else []
        recs.append(r(f"U{k}", "unanswerable", "unanswerable", k, f"가상 행정문서 {k} 호의 예산은 얼마인가",
                      answer={"unanswerable": True, "plausible_spans": pl}))  # fmt: skip
    return docs, recs


# ───────────────────────────── 민사 ─────────────────────────────


def civil() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    docs = [
        _doc(f"aihub_civil:J{k}", "aihub_civil", "civil_judgment", f"가상 민사 판결 {k}. 원고의 청구를 일부 인용한다. 이유는 가상법 제2조에 따른다.", role="qa_context")
        for k in range(1, 5)
    ]  # fmt: skip

    def r(rid: str, sub: str, k: int, q: str, a: str, case: str) -> dict[str, Any]:
        return qa_rec(f"qa:aihub_civil:{rid}", "aihub_civil", "free", sub, question=q, instruction="질의응답을 작성할 때, 예시를 들어 작성함",
                      answer={"text": a}, doc_id=f"aihub_civil:J{k}", context_mode="embedded",
                      src={"instruction_case": case}, origin="llm_permitted", review=("sampled", "expert"))  # fmt: skip

    recs = [
        r("J1", "judgment_qa", 1, "원고는 무엇을 청구할 수 있나요?", "가상법 제2조에 따라 신고 기한 안의 청구를 할 수 있습니다.", "기타 case"),
        r("J2", "judgment_qa", 2, "원고의 청구 근거는 무엇인가요?", "가상법 제99조에 따른 청구입니다.", "기타 case"),
        r("J3", "judgment_qa", 3, "관련 법조문은 무엇인가요?", "가상법 제2조입니다.", "법조문, 법조항 등 제시 case"),
        r("J4", "decision_qa", 4, "결정의 요지는 무엇인가요?", "청구를 기각합니다.", "기타 case"),
    ]  # fmt: skip
    return docs, recs


# ───────────────────────────── 세계 ─────────────────────────────


def qa_artifact(
    out: Path, source: str, recs: list[dict[str, Any]], clean_ref: dict[str, str]
) -> dict[str, str]:
    return L.write_artifact(
        out, tool="ingest", name=f"{source.replace('_', '-')}-qa", type_="qa_jsonl",
        shards={"records": sorted(recs, key=lambda r: r["id"])},
        params={"fixture": f"{source}-qa", "text": clean_ref},
        parents=[{"role": "text", "content_id": clean_ref["content_id"]}],
    )  # fmt: skip


def qa_marks(
    out: Path,
    cids: list[str],
    record_marks: list[tuple[str, str, str]],
    *,
    registry: dict[str, str] | None = None,
) -> dict[str, str]:
    """표시 겹 — record_marks = [(기록 id, 원천, 입력 content_id)] 마다 평가 겹침(item) 표시."""
    entries = [
        {"id": rid, "unit": "record", "source": src, "input": cid, "dup": None,
         "eval": {"kind": "item", "spans": [], "eval_refs": ["e-q"]}, "flags": [], "hygiene": None}
        for rid, src, cid in record_marks
    ]  # fmt: skip
    head = {
        "rules": {"fixture": True},
        "inputs": [{"content_id": c} for c in cids],
        "counts": {"marked_docs": 0, "marked_records": len(entries)},
    }
    return L.write_artifact(
        out, tool="prep", name="clean-marks", type_="clean_marks",
        shards={"marks": sorted(entries, key=lambda e: e["id"])}, jsons={"marks.json": head},
        params={"fixture": "clean-marks", "registry": registry} if registry is not None else None,
        parents=[{"role": "registry", "content_id": registry["content_id"]}] if registry is not None else None,
    )  # fmt: skip


def near_index_qa(out: Path) -> dict[str, str]:
    """봉인 문항 근접 색인 — 회차 2 의 둘 + MRC 스팬 S7 질문과 같은 글(질문만 꼴)."""
    rows = L.near_entries()
    q = NH.norm("가상 행정문서 7 호의 위원회는 몇 명으로 구성되나")
    rows.append(
        {
            "bands": NH.bands_of(q),
            "eval_ref": "e-s7",
            "exact_key": NH.exact_key(q),
            "len_norm": len(q),
            "suite": "x",
        }
    )
    head = {"counts": {"items": len(rows)}, "rules": {**NH.RULES, "tmpl": {"affixes": {}}}}
    return L.write_artifact(
        out, tool="pbench", name="near-index-v01", type_="overlap_index",
        shards={"items": rows}, jsons={"index.json": head},
    )  # fmt: skip


def free_key() -> str:
    """가상법의 적격 조 가운데 보존(제5조)·v0.1(제9조)·그 오답 보기·다른 기록(제2조·제6조)에 걸리지 않는 조 — 「질문에 정답 조」 기록용."""
    text = L.law_text(L.LAW1_ARTS)
    used = {"제2조", "제5조", "제6조", "제9조"} | D.held_wrong_of(
        "law:L1", text, {"제5조", "제9조"}
    )
    return next(k for k in D.articles.eligible_keys(text) if k not in used)


def distractor_of_held(seed: int = 0) -> str:
    """가상법(law:L1) 보존 조 제5조의 오답 보기 가운데 하나(B1′ — 씨앗 0)."""
    text = L.law_text(L.LAW1_ARTS)
    return sorted(D.held_wrong_of("law:L1", text, {"제5조"}))[0]


def make_qa_world(out: Path) -> dict[str, dict[str, Any]]:
    """출력 루트에 합성 상류(QA 원천 다섯)를 짓고 원천별 build 파라미터를 돌려줌."""
    reg = L.registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = L.registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    c_law = L.clean(out, "law", L.law_docs(), reg)
    worlds = {
        "aihub_115": p115(),
        "aihub_criminal": lawqa("aihub_criminal", distractor_of_held(), free_key()),
        "aihub_admin": lawqa("aihub_admin", distractor_of_held(), free_key()),
        "aihub_mrc016": mrc(),
        "aihub_civil": civil(),
    }
    cleans, qas = {}, {}
    for src, (docs, recs) in worlds.items():
        cleans[src] = L.clean(out, src.replace("_", "-"), docs, reg)
        qas[src] = qa_artifact(out, src, recs, cleans[src])
    mk = qa_marks(
        out,
        [
            c_law["content_id"],
            *(c["content_id"] for c in cleans.values()),
            *(q["content_id"] for q in qas.values()),
        ],
        [("qa:aihub_115:M1", "aihub_115", qas["aihub_115"]["content_id"])],
    )
    s1q = "가상 행정문서 1 호의 위원회는 몇 명으로 구성되나"
    bl = L.blocklist(
        out, "blocklist-v01",
        ids=[{"unit_id": "doc:prec:P4", "doc_id": "prec:P4", "item_key": None, "train_policy": "exclude_item"}],
        derived=[{"key": NH.key_question_answer(s1q, "위원장 포함 4인"), "kind": "question_answer", "item_id": "x"}],
    )  # fmt: skip
    common = {
        "marks": mk, "registry": reg, "registry_final": regf, "blocklist": bl,
        "near_index": near_index_qa(out), "verifiers": L.verifier_bundle(out),
    }  # fmt: skip
    known = ["criminal_statute_qa", "aihub_115_criminal_issue", "admin_statute_qa_police"]
    tasks = {
        "aihub_115": ["aihub_115_issue"],
        "aihub_criminal": ["criminal_statute_qa", "judgment_qa", "judgment_sum"],
        "aihub_admin": ["admin_statute_qa"],
        "aihub_mrc016": [
            "mrc_span",
            "mrc_boolean",
            "mrc_choice",
            "mrc_unanswerable",
            "mrc_unanswerable_pair",
        ],
        "aihub_civil": ["civil_judgment_qa"],
    }
    out_p = {}
    for src in worlds:
        refs = {**common, "clean": cleans[src], "qa": qas[src]}
        if src in ("aihub_criminal", "aihub_admin", "aihub_civil"):
            refs["statute"] = c_law
        out_p[src] = L.build_params(refs, tasks[src], share_tags_known=known)
    return out_p
