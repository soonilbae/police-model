"""행정규칙 어댑터 — Open API 행정규칙 본문 JSON 한 건 → 문서들(docs/tools/ingest.md §4.4).

입력: `lawcorpus/admrul/raw/{행정규칙ID}_{일련번호}.json` 의 파싱 결과(dict).
첨부(HWP·PDF 등)는 여기서 다루지 않는다 — raw_files 에 등록만(register 의 일).

문서:
  admrul_main     `# <행정규칙명>` → 조문 문자열마다 `## <조문 머리(원문)>` + 첫 항 표지 앞 본문 + 항 목록(`- ① …`).
                  `제N장 …` 같은 구획 문자열은 한 줄 문단, 머리 없는 문자열(조문형식여부 = N 등)은 문단.
  admrul_addenda  `# <행정규칙명> 부칙` → 부칙내용마다 첫머리 `부칙 <…>` 원문을 `##` 으로, 나머지는 문단
  admrul_annex    법령 별표와 같음

법령과 다른 점(원천 모양, ㉠ 2026-10-15): 조문이 **조문마다 문자열 하나**이고 줄바꿈이 전부 빠졌다(367,885개 중 0).
  항 표지(①~⑳, U+2460–2473)는 고유 문자라 결정적으로 가른다. ㉠ 표지 앞 글자가 문장 끝이 아닌 자리(「…경우③ 제1항에」
  「…사항② 심의위원회는」)도 실제로 항의 시작이었다(호 끝에 마침표가 없는 원문). 호·목 표지(`1.`·`가.`)는 날짜·숫자와
  구별되지 않아 가르지 않는다(render_items_unsplit).
  본문 키는 두 모양: 최상위 `조문내용`(대부분) / `조문: {조문번호[], 조문내용[]}`(㉠ 160건).
"""
from __future__ import annotations

import itertools
import re
from typing import Any

from .boxtable import join_items, render_annex_body, render_body, render_item_ex
from .common import (
    DocCtx,
    DocOut,
    as_list,
    clean,
    has_body,
    head,
    join_blocks,
    nfc,
    norm_src,
    paragraphs,
    scalar_fields,
    split_amend_self,
    split_amend_tags,
    texts,
    trim_blank,
)
from .law import ARTICLE_HEAD, annex_label, split_addenda_head

ADAPTER = "admrul"
_SECTION = re.compile(r"^제\s*\d+\s*(?:편|장|절|관)(?:\s*의\s*\d+)?(?:\s|$)")
HANG_MARK = re.compile("[①-⑳]")
# 호·목 표지 후보: 숫자 또는 가~하 + 마침표 + (공백) + 글자. 날짜(2024.11.29.)는 앞뒤가 숫자라 걸리지 않게.
_ITEM_MARK = re.compile(r"(?:(?<![\d.])\d{1,2}\.(?!\d)\s?[가-힣「\"(]|(?<![가-힣])[가-하]\.\s?[가-힣「\"(])")
_FLSEQ = re.compile(r"flSeq=(\d+)")


def article_strings(svc: dict[str, Any]) -> tuple[list[str], str]:
    """본문 문자열 목록과 모양(`조문내용` / `조문.조문내용` / `absent`)."""
    if "조문내용" in svc:
        return texts(svc.get("조문내용")), "조문내용"
    jo = svc.get("조문")
    if isinstance(jo, dict):
        return texts(jo.get("조문내용")), "조문.조문내용"
    if isinstance(jo, list):
        return [t for x in jo if isinstance(x, dict) for t in texts(x.get("조문내용"))], "조문[].조문내용"
    return [], "absent"


def attachment_flseqs(svc: dict[str, Any]) -> list[str]:
    """규칙 본문이 가리키는 첨부의 flSeq(첨부파일 + 별표 서식 파일). 「첨부가 있나」의 판정자."""
    out: list[str] = []
    att = svc.get("첨부파일") or {}
    for link in as_list(att.get("첨부파일링크")) if isinstance(att, dict) else []:
        m = _FLSEQ.search(str(link or ""))
        if m:
            out.append(m.group(1))
    for b in as_list((svc.get("별표") or {}).get("별표단위")):
        if isinstance(b, dict):
            for k in ("별표서식파일링크", "별표서식PDF파일링크"):
                m = _FLSEQ.search(str(b.get(k) or ""))
                if m:
                    out.append(m.group(1))
    return out


def split_hang(body: str) -> tuple[str, list[str]]:
    """조문 본문 → (첫 항 표지 앞 문단, [항 문자열…]). 항 표지마다 자른다."""
    idx = [m.start() for m in HANG_MARK.finditer(body)]
    if not idx:
        return body, []
    lead = body[: idx[0]].strip()
    parts = [body[a:b].strip() for a, b in zip(idx, idx[1:] + [len(body)], strict=True)]
    return lead, [p for p in parts if p]


# amend_mode 기본값은 순수 함수 단독 호출(어댑터 시험)용이다. register 는 언제나 params.amend_tags 를 명시해 넘기고,
# 그 값이 없으면 precheck 가 param_not_applicable 로 막는다(config 추천값을 도구가 대신 고르지 않음).
def render(doc: dict[str, Any], *, amend_mode: str = "metadata", box_threshold: float = 0.9) -> list[DocOut]:
    svc = doc.get("AdmRulService") if isinstance(doc, dict) else None
    if not isinstance(svc, dict) or not isinstance(svc.get("행정규칙기본정보"), dict):
        raise ValueError("AdmRulService.행정규칙기본정보 가 없다")
    info = svc["행정규칙기본정보"]
    seq = str(info.get("행정규칙일련번호") or "").strip()
    if not seq:
        raise ValueError("행정규칙일련번호 가 없다")
    base_src = scalar_fields(info)
    current = str(info.get("현행여부") or "").strip() == "Y"
    merge = {"admrul_id": str(info.get("행정규칙ID") or "").strip(), "current": current}
    flags = [] if current else ["noncurrent_version"]
    out: list[DocOut] = []

    # ── admrul_main ──
    ctx = DocCtx(amend_mode=amend_mode)
    title = head(nfc(info.get("행정규칙명"), ctx))
    last_heading = title  # 「그 밖의 문단」 꼬리표 anchor = 바로 앞 가장 가까운 헤딩 글자(§4.1)
    arts, shape = article_strings(svc)
    ctx.stats[f"article_shape:{shape}"] += 1
    blocks: list[str] = []
    loose: list[str] = []  # 머리 없는 문자열이 이어지는 동안 모은 줄들 — 원소 하나 = 한 줄(괘선 표 구간을 묶기 위해, §4.1)

    def flush_loose() -> None:
        if loose:
            blocks.append(render_body("\n".join(loose), ctx,
                                      lambda t, a=last_heading: split_amend_tags(t, a, ctx, amend_mode)))
            loose.clear()

    for raw in arts:
        s0 = trim_blank(clean(raw, ctx))
        s = s0.strip()
        if not s:
            continue
        m = ARTICLE_HEAD.match(s)
        if m:
            flush_loose()
            label = re.sub(r"\s+", "", m.group(1))
            hd = head(split_amend_tags(head(m.group(0)), label, ctx, amend_mode))  # 조 머리 안 꼬리표 → 조 번호
            last_heading = hd
            tail = s[m.end():]
            rest = trim_blank(tail)
            lead, hangs = split_hang(rest)
            part = [f"## {hd}"]
            if lead:  # 조 본문 문단 → anchor 조 번호. 첫 줄은 머리와 같은 원천 줄이면 표 후보 아님
                body_md = render_body(lead, ctx, lambda t, a=label: split_amend_tags(t, a, ctx, amend_mode),
                                      first_text=bool(tail.split("\n", 1)[0].strip()))
                if body_md:
                    part.append(body_md)
            items = []
            for h in hangs:  # 항 → 조 번호 + 항 표지(`제3조 ①`)
                items.append(render_item_ex(h, 0, ctx, lambda t, a=f"{label} {h[0]}": split_amend_tags(t, a, ctx, amend_mode)))
            joined = join_items(items)
            if joined:
                part.append(joined)
            if _ITEM_MARK.search(rest):
                ctx.stats["items_unsplit"] += 1
            ctx.stats["articles"] += 1
            blocks.append(join_blocks(part))
        elif _SECTION.match(s) and len(s) <= 80:
            flush_loose()
            ctx.stats["section_lines"] += 1
            blocks.append(paragraphs(head(split_amend_self(s, ctx, amend_mode)), ctx))  # 편·장·절 줄
        else:
            ctx.stats["unstructured_strings"] += 1
            loose.append(s0)  # 줄머리 공백 보존(괘선 줄 판정·코드 블록 원문)
    flush_loose()
    body = join_blocks(blocks)
    main = DocOut(id=f"admrul:{seq}", doc_kind="admrul_main", text=join_blocks([f"# {title}", body]),
                  src=norm_src(base_src, ctx), ctx=ctx, is_main=True, has_amend=True, body_text=body,
                  flags=list(flags), merge=dict(merge))
    if not has_body(body):
        # 원천의 첨부 링크로 1차 판정. register 가 실제로 등록된 첨부(raw_files.attached_to)로 최종 판정한다
        # (링크는 있으나 내려받지 못한 첨부 → empty_body, postcheck triage_recheck 와 같은 자료)
        main.exclude_reason = "body_in_attachment" if attachment_flseqs(svc) else "empty_body"
    out.append(main)

    # 읽었으나 어떤 문서에도 넣지 않는 텍스트 필드(measure unrendered_source_chars)
    for fld, sub in (("개정문", "개정문내용"), ("제개정이유", "제개정이유내용")):
        node = svc.get(fld)
        ctx.stats[f"unrendered:{fld}"] += sum(len(nfc(t)) for t in texts(node.get(sub) if isinstance(node, dict) else None))

    # ── admrul_addenda: {부칙공포일자[], 부칙공포번호[], 부칙내용[]} 를 나란히 ──
    add = svc.get("부칙") if isinstance(svc.get("부칙"), dict) else {}
    actx = DocCtx(amend_mode=amend_mode)
    ablocks: list[str] = []
    # 세 배열 길이가 다르면 짧은 쪽에 맞춰 자르지 않는다(zip 은 조용히 버림) — 빈 값으로 채우고 센다
    _dates, _nos, _bodies = (as_list(add.get(k)) for k in ("부칙공포일자", "부칙공포번호", "부칙내용"))
    if not (len(_dates) == len(_nos) == len(_bodies)):
        actx.stats["addenda_array_length_mismatch"] += 1
    for d, n, c in itertools.zip_longest(_dates, _nos, _bodies):
        t = trim_blank("\n".join(clean(x, actx) for x in texts(c)))
        if not t:
            actx.stats["addenda_empty"] += 1
            continue
        hd, rest, same_line = split_addenda_head(t, n, d)
        hd = head(split_amend_self(hd, actx, amend_mode))
        ablocks.append(join_blocks([f"## {hd}", render_body(
            rest, actx, lambda t, a=hd: split_amend_tags(t, a, actx, amend_mode), first_text=same_line)]))
    if ablocks:
        abody = join_blocks(ablocks)
        ad = DocOut(id=f"admrul:{seq}:addenda", doc_kind="admrul_addenda",
                    text=join_blocks([f"# {title} 부칙", abody]), src=norm_src(base_src, actx), ctx=actx,
                    has_amend=True, body_text=abody, flags=list(flags), merge=dict(merge))
        if not has_body(abody):  # 부칙 머리만 있고 내용이 없음 — main 과 같은 규칙(헤딩을 뺀 본문이 빔)
            ad.exclude_reason = "body_in_attachment" if attachment_flseqs(svc) else "empty_body"
        out.append(ad)

    # ── admrul_annex ──
    for a in as_list((svc.get("별표") or {}).get("별표단위")):
        if not isinstance(a, dict):
            continue
        xctx = DocCtx(amend_mode=amend_mode)
        lab = annex_label(a, xctx)
        ttl = head(clean(a.get("별표제목"), xctx))
        heading = head(split_amend_self(" ".join(v for v in (lab, ttl) if v), xctx, amend_mode))
        raw = "\n".join(clean(t, xctx) for t in texts(a.get("별표내용")))
        xbody = render_annex_body(raw, xctx, box_threshold,
                                  amend=lambda t, h=heading, xctx=xctx: split_amend_tags(t, h, xctx, amend_mode))
        src = {**base_src, **{k: a.get(k) for k in ("별표키", "별표번호", "별표가지번호", "별표구분", "별표제목")}}
        gu = head(nfc(a.get("별표구분"), xctx, count_source=False)) or "별표"
        x = DocOut(id=f"admrul:{seq}:annex:{gu}:{str(a.get('별표키') or '').strip()}", doc_kind="admrul_annex",
                   text=join_blocks([f"# {title}", f"## {heading}", xbody]),
                   src=norm_src(src, xctx), ctx=xctx, has_amend=True, body_text=xbody, flags=list(flags),
                   merge=dict(merge))
        if not has_body(xbody):
            x.exclude_reason = "empty_body"
        out.append(x)
    return out
