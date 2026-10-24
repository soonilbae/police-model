"""판례 어댑터 — HF 판례 parquet 한 행 → 문서 하나(docs/tools/ingest.md §4.3).

    # <사건명> [<사건번호>]          ← 사건명이 비면 `# [<사건번호>]`
    ## 판시사항 / ## 판결요지 / ## 참조조문 / ## 참조판례   (값 있는 것만, 이 순서)
    ## 전문
    ### <【 】 표제(공백 제거)>       ← 원천이 독립 줄로 준 【주 문】·【이 유】 등

메타(법원·선고일·사건종류)는 본문에 넣지 않고 metadata.src 에만. 내용이 빈 【 】 표제(비실명화로 이름이 지워진
【피 고 인】 등)는 싣지 않고 센다. 첫 표제 앞의 줄은 `## 전문` 바로 아래 문단으로. `[주 문]` 같은 옛 표기는 원문 그대로.

제외(삭제 아님): `empty_body` — 판시사항·판결요지·참조조문·참조판례가 모두 비고, 전문에서 【 】 표제 줄과 【연관판결】
아래 값 줄(`법원,사건번호,N심`)을 빼면 글자가 남지 않음(㉠ 2026-10-15 973건, 전부 근로복지공단산재판례). 원천은 정상
응답했고 본문만 없다 — 「원천이 오류를 돌려준」 response_stub 과 가른다(§5).
★ 「주문·이유 표제가 없으면 빈 본문」으로 판정하지 않는다 — 대법원 56건은 표제를 `[주 문]` 처럼 적어
  그 판정이면 본문 있는 판결을 버린다(국면 A 첫 판에서 6건을 그렇게 잘못 뺐다).
"""
from __future__ import annotations

import re
from typing import Any

from .common import DocCtx, DocOut, clean, head, join_blocks, nfc, norm_src, paragraphs

ADAPTER = "precedent"
SUMMARY_FIELDS = ("판시사항", "판결요지", "참조조문", "참조판례")
BODY_FIELDS = ("전문", "판시사항", "판결요지")  # metadata.src 에 넣지 않는 본문 필드(§2.2)
_HEADING = re.compile(r"^\s*【(\s*[^】\s][^】\n]{0,39})】\s*$")  # 이름 없는 【 】 은 표제가 아니라 본문 글자
# 「연관판결」 값 줄: `대구지방법원,2005구단17,1심` · `서울고등법원,2013재누254,102심-서울행정법원,…,1심`
RELATED_LINE = re.compile(r"^\s*(?:[^,\n]{1,40},[^,\n]{1,60},\s*\d+심\s*-?\s*)+$")


def split_sections(body: str) -> list[tuple[str | None, list[str]]]:
    """전문 → [(표제|None, 줄들)]. 표제는 원천의 독립 줄 `【…】` 만(줄 안에 섞인 【 는 본문)."""
    sections: list[tuple[str | None, list[str]]] = [(None, [])]
    for ln in body.split("\n"):
        m = _HEADING.match(ln)
        if m:
            sections.append((re.sub(r"\s+", "", m.group(1)), []))
        else:
            sections[-1][1].append(ln)
    return sections


def is_empty_body(row: dict[str, Any]) -> bool:
    """§5 empty_body(판례): 요약 네 필드가 모두 비고, 전문에서 【 】 표제 줄과 【연관판결】 값 줄을 빼면 글자가 없음."""
    if any((row.get(f) or "").strip() for f in SUMMARY_FIELDS):
        return False
    body = row.get("전문")
    if body is None:
        return True
    for name, lines in split_sections(str(body)):
        for ln in lines:
            if not ln.strip():
                continue
            if name == "연관판결" and RELATED_LINE.match(ln):
                continue
            return False
    return True


def render(row: dict[str, Any]) -> list[DocOut]:
    pid = row.get("판례정보일련번호")
    if pid is None:
        raise ValueError("판례정보일련번호 가 없다")
    ctx = DocCtx()
    name = head(nfc(row.get("사건명"), ctx))
    case_no = head(nfc(row.get("사건번호"), ctx))
    title = "# " + " ".join(x for x in (name, f"[{case_no}]" if case_no else "") if x)
    blocks: list[str] = []
    for f in SUMMARY_FIELDS:
        t = clean(row.get(f), ctx).strip()
        if t:
            blocks.append(join_blocks([f"## {f}", paragraphs(t, ctx)]))
    raw_body = row.get("전문")
    if raw_body is not None:
        secs: list[str] = []
        for sec, lines in split_sections(clean(raw_body, ctx)):
            p = paragraphs("\n".join(lines), ctx)
            if sec is None:
                if p:
                    ctx.stats["preamble_before_first_heading"] += 1
                    secs.append(p)
                continue
            if not p:
                ctx.stats["empty_section_heading"] += 1
                continue
            secs.append(join_blocks([f"### {sec}", p]))
        if secs:
            blocks.append(join_blocks(["## 전문", *secs]))
    body = join_blocks(blocks)
    src = norm_src({k: v for k, v in row.items() if k not in BODY_FIELDS}, ctx)
    d = DocOut(id=f"prec:{pid}", doc_kind="precedent", text=join_blocks([title, body]), src=src, ctx=ctx,
               is_main=True, body_text=body)
    if is_empty_body(row) or not body:
        d.exclude_reason = "empty_body"
        d.flags.append("empty_body")
    return [d]
