"""제안 규칙(tool-builder 이식용 순수 함수) — 문서 단위의 질문 줄기 일치에도 원천 인용 판정을 적용.
현재(cross.py `_e_task`): 비정본 문서의 줄기 일치는 무조건 item. 제안: 문서 단위(QA 기록 아님)에서는 지문·정답 갈래와 같은 인용 판정을 먼저 본다.
값 후보(사람 변수): contained_min 은 §17.7 갈래 2 와 같은 「정본 일치 구간 하나가 평가 구간을 통째 포함」(1.0 — 완화하지 않음)."""
from __future__ import annotations

def stem_class_for_document(*, is_canonical_doc: bool, contained_in_canonical_doc: bool,
                            n_distinct_docs_covering: int, citation_doc_count_over: int,
                            stem_region_share_outside_canonical: float, outside_share_max: float = 0.5) -> str:
    """반환 'citation'(셈만) | 'item'(문서 제외 표시). 인자는 모두 한 (문서, 평가 줄기 구간) 쌍의 값.
    - 정본 문서 자체: 이미 D2-0370 으로 citation.
    - 줄기의 절반 이상이 정본 어디에도 없는 구간이면 인용으로 보지 않음(item 유지 — 문항 재게시 의심).
    - 그 밖에 정본 문서가 그 구간을 통째 포함하거나, 서로 다른 문서(보존 문서 제외) citation_doc_count_over 개 넘게가 덮으면 citation."""
    if is_canonical_doc:
        return "citation"
    if stem_region_share_outside_canonical >= outside_share_max:
        return "item"
    if contained_in_canonical_doc or n_distinct_docs_covering > citation_doc_count_over:
        return "citation"
    return "item"

if __name__ == "__main__":  # 자기 시험(가짜 값만)
    f = stem_class_for_document
    assert f(is_canonical_doc=True, contained_in_canonical_doc=False, n_distinct_docs_covering=0, citation_doc_count_over=10, stem_region_share_outside_canonical=1.0) == "citation"
    assert f(is_canonical_doc=False, contained_in_canonical_doc=True, n_distinct_docs_covering=1, citation_doc_count_over=10, stem_region_share_outside_canonical=0.0) == "citation"
    assert f(is_canonical_doc=False, contained_in_canonical_doc=False, n_distinct_docs_covering=11, citation_doc_count_over=10, stem_region_share_outside_canonical=0.2) == "citation"
    assert f(is_canonical_doc=False, contained_in_canonical_doc=False, n_distinct_docs_covering=3, citation_doc_count_over=10, stem_region_share_outside_canonical=0.2) == "item"
    assert f(is_canonical_doc=False, contained_in_canonical_doc=True, n_distinct_docs_covering=50, citation_doc_count_over=10, stem_region_share_outside_canonical=0.6) == "item"
    print("ok")
