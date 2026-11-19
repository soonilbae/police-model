# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(L·Q·X·NH)
"""trainset cpt 구현 회차 8 합성 fixture — 판례 꼴(§19.4 둘째 표)·구조 필드가 적은 원천 꼴(§19.4 셋째 표). 지어낸 글(실데이터 없음).

판례(원천 precedent, statute = 판 1 의 가상 법령 「가상법」(제1조~제11조)·「가상시설법」):
- R1 — 참조조문 「가상법 제4조」(statute 에 있음 — 참거짓을 지음) · 판결요지에 「다만,」 문장·정의 문장
- R2 — 참조조문 조 넷(「제N조」 넷) → 참조조문 꼴 없음(ref_count — TS-28)
- R3 — 「구 가상법(…) 제3조」 → 참조조문 꼴은 있고 참거짓은 없음(TS-28)
- R4 — 「가상없는법 제2조」(statute 에 없는 법령) → 참거짓 없음(tf_no_target — TS-28), 참조조문 꼴은 있음
- R5 — 판시사항 둘(극성 표지) · 판결요지 둘 — 판결요지 항목 k 의 단서는 판시사항 항목 k 로 물음
구조 적은 원천(원천 police_manual · 판결류 aihub_criminal):
- M1 — 규범 문장 수치(빈칸·참거짓) · 통계 문장(규범어 없음 — not_normative) · 표 칸 줄(table_line) · 따옴표 정의 · 앞말이 붙은 정의(no_term) ·
  약어 둘(한 문장) · 「다음과 같다」 목록 · 「다만,」 단서(앞 문장이 바탕 규정)
- J1 — 판결류: 금액·날짜 수치가 있는 규범 문장(수치 꼴을 내지 않음 — TS-29) · 정의 · 단서
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import trainset_cptfix as X
import trainset_qafix as Q
import trainset_testlib as L

R_ISSUE1 = "허가 없이 지정 구역에 들어간 사람을 곧바로 퇴거시킬 수 있는지 여부(적극)"


def _prec(k: str, name: str, holding: str, summary: str, refs: str) -> dict[str, Any]:
    t = f"# {name} [2020다{k[1:]}]\n\n" + L.prec_text(holding, summary, refs)
    return L._doc(  # noqa: SLF001
        f"prec:{k}",
        "precedent",
        "precedent",
        t,
        {"사건명": name, "참조조문": refs, "판례정보일련번호": k},
    )


def prec_docs() -> list[dict[str, Any]]:
    return [
        _prec(
            "R1",
            "가상구역퇴거처분취소",
            R_ISSUE1,
            "관리자는 허가 없이 들어간 사람을 퇴거시킬 수 있다. 다만, 긴급한 구조가 필요한 사람은 퇴거시키지 아니한다. "
            "지정 구역이란 관청이 출입을 제한하려고 고시한 장소를 말한다.",
            "가상법 제4조",
        ),
        _prec(
            "R2",
            "가상손해배상",
            "보관 중 훼손된 물건에 대하여 관청이 배상할 책임이 있는지 여부(적극)",
            "관청은 보관 중 훼손된 물건을 배상하여야 한다.",
            "가상법 제2조, 제3조, 제6조, 제7조",
        ),
        _prec(
            "R3",
            "가상보관료부과처분취소",
            "개정 전 법에 따라 보관료를 부과할 수 있는지 여부(소극)",
            "개정 전 법에는 보관료를 부과할 근거가 없다.",
            "구 가상법(2010. 1. 1. 법률 제1호로 개정되기 전의 것) 제3조",
        ),
        _prec(
            "R4",
            "가상등록취소",
            "등록을 취소하기 전에 청문을 거쳐야 하는지 여부(적극)",
            "등록을 취소하려면 미리 청문을 거쳐야 한다.",
            "가상없는법 제2조",
        ),
        _prec(
            "R5",
            "가상열람거부처분취소",
            "[1] 이해관계인이 기록의 열람을 청구할 수 있는지 여부(적극) [2] 열람 청구를 거부한 처분이 위법한지 여부(적극)",
            "[1] 이해관계인은 기록의 열람을 청구할 수 있다. 다만, 수사 중인 기록은 열람을 제한할 수 있다. "
            "[2] 정당한 사유 없이 열람을 거부한 처분은 위법하다. 다만, 개인정보가 담긴 부분은 가리고 열람하게 할 수 있다.",
            "가상법 제6조",
        ),
    ]


M1_TEXT = "\n".join(
    [
        "# 가상 현장수사 매뉴얼",
        "",
        "## 1. 증거물 감정",
        "",
        "현장 요원은 증거물을 채취한 날부터 7일 이내에 감정을 의뢰하여야 한다. 다만, 부패할 우려가 있는 증거물은 즉시 의뢰하여야 한다.",
        "",
        "가상시의 검거율은 2020년에 97% 이상으로 높아졌다.",
        "",
        "| 항목 | 기한 |",
        "| --- | --- |",
        "| 감정 회신 | 30일 이내에 회신하여야 한다. |",
        "",
        "“현장보존”이란 사건현장의 상태를 처음 그대로 유지하는 것을 말한다.",
        "",
        "이에 따라 정의하자면 강력범죄란 살인과 강도 등 중한 범죄를 말한다.",
        "",
        "채취한 시료는 유전자분석(DNA)과 지문자동검색(AFIS)에 함께 쓴다.",
        "",
        "현장에 들어가는 요원이 지켜야 할 사항은 다음과 같다.",
        "",
        "- 일회용 장갑을 낀다",
        "- 덧신을 신는다",
        "- 출입 기록을 남긴다",
        "",
    ]
)
J1_TEXT = "\n".join(
    [
        "# 결정례 9001",
        "",
        "## 전문",
        "",
        "기소유예처분취소",
        "",
        "(전원재판부 2020.9.1.",
        "",
        "2020헌마9001)",
        "",
        "피고인은 2020. 3. 1. 피해자에게 300만원 이상을 지급하여야 한다는 약정을 하였다.",
        "",
        "기망이란 상대방을 착오에 빠뜨리는 모든 행위를 말한다.",
        "",
        "피해자는 약정을 해제할 수 있다. 다만, 이미 받은 돈은 돌려주어야 한다.",
        "",
    ]
)


def doc_docs() -> list[dict[str, Any]]:
    m1 = L._doc("md:fixture/manual1.pdf", "police_manual", None, M1_TEXT, {})  # noqa: SLF001
    return [m1]


def judgment_docs() -> list[dict[str, Any]]:
    return [
        L._doc(
            "aihub_criminal:decision:9001",
            "aihub_criminal",
            "lawqa_decision",
            J1_TEXT,
            {"결정례일련번호": "9001"},
        )
    ]  # noqa: SLF001


PREC_FORMS = [
    "cited_article",
    "cited_article_truefalse",
    "case_name",
    "proviso",
    "definition",
    "holding_polarity",
]
DOC_FORMS = [
    "definition",
    "definition_reverse",
    "value_cloze",
    "value_truefalse",
    "proviso",
    "list_items",
    "gloss",
]


def make_world(out: Path, which: str) -> dict[str, Any]:
    """which = "precedent" | "manual" | "judgment" — cpt 파라미터·재료·문서."""
    reg = X.registry(out, "id-registry-study-v0", "v0", extra_v01=False)
    regf = X.registry(out, "id-registry-v01", "v0.1", extra_v01=True)
    docs = {"precedent": prec_docs, "manual": doc_docs, "judgment": judgment_docs}[which]()
    src = str(docs[0]["source"]).replace("_", "-")  # 산출물 이름 규칙([a-z0-9-])
    cl = L.clean(out, src, docs, reg)
    statute = L.clean(out, "law", L.law_docs(), reg) if which == "precedent" else None
    mk = Q.qa_marks(out, [cl["content_id"], *([statute["content_id"]] if statute else [])], [])
    bl = L.blocklist(out, "blocklist-v01", ids=[], derived=[])
    ch = X.chunks(out, cl, mk, docs, size=10_000, name=f"{src}-chunks")
    forms = {
        "precedent": PREC_FORMS,
        "manual": DOC_FORMS,
        "judgment": [f for f in DOC_FORMS if not f.startswith("value_")],
    }
    params = {"clean": cl, "chunks": ch, "marks": mk, "registry": reg, "registry_final": regf, "blocklist": bl,
              "near_index": L.near_index(out), "forms": forms[which], "near_dup": X.NEAR_DUP}  # fmt: skip
    if statute is not None:
        params["statute"] = statute
    return {"params": params, "docs": docs}
