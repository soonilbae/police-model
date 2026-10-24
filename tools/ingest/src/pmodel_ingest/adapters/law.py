"""법령 어댑터 — 국가법령정보 Open API 법령 본문 JSON 한 건 → 문서들(docs/tools/ingest.md §4.2).

입력: `lawcorpus/data/raw/{법령ID}_{MST}.json` 의 파싱 결과(dict). 파일은 호출자가 읽는다.
(`laws.jsonl` 은 수집기가 만든 파생 평문이라 항·호·목 중첩이 사라졌다 — 쓰지 않는다, R1)

문서:
  law_main     `# <법령명_한글>` → 조문단위를 원천 순서대로. 전문(편·장·절)은 한 줄 문단, 조문은
               `## <조문 머리(원문)>` + 머리 뒤 본문 문단 + 항·호·목 중첩 목록. 조문참고자료는 metadata.amend_tags.
  law_addenda  `# <법령명_한글> 부칙` → 부칙단위마다 `## <부칙 머리>` + 내용 문단(부칙이 있을 때만)
  law_annex    별표단위마다 `# <법령명_한글>` → `## [<구분> <번호>(의<가지>)] <제목>` + 별표 본문
"""
from __future__ import annotations

import re
from typing import Any

from .boxtable import join_items, render_annex_body, render_body, render_item_ex
from .common import (
    DocCtx,
    DocOut,
    add_reference_field,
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

ADAPTER = "law"
# 조문 머리(원문): `제3조의2(제목)` · `제1조 (목적)` · `제7조`. 제목 안 괄호 한 겹까지.
ARTICLE_HEAD = re.compile(r"^(제\s*\d+\s*조(?:\s*의\s*\d+)?)(\s*\((?:[^()\n]|\([^()\n]*\))*\))?")


def num(v: Any) -> str:
    """`0000`·`00` 처럼 0 으로 채워 온 번호 → 정수 문자열, 0 이면 빈 문자열(v1 _xp_law_md)."""
    v = str(v or "").strip()
    if v.isdigit():
        return str(int(v)) if int(v) else ""
    return v


def annex_label(a: dict[str, Any], ctx: DocCtx | None = None) -> str:
    gu = head(nfc(a.get("별표구분"), ctx, count_source=False))
    no, gj = num(a.get("별표번호")), num(a.get("별표가지번호"))
    return "[" + (gu or "별표") + (f" {no}" if no else "") + (f"의{gj}" if gj else "") + "]"


def split_article_head(content: str, jo: dict[str, Any], ctx: DocCtx) -> tuple[str, str, bool]:
    """조문내용 첫머리의 조문 머리(원문)와 나머지, 그리고 나머지의 첫 줄이 머리와 같은 원천 줄인가(그 줄은 표 후보 아님).
    못 찾으면 필드로 짓고 fallback 을 센다."""
    m = ARTICLE_HEAD.match(content)
    if m:
        tail = content[m.end():]
        return head(m.group(0)), trim_blank(tail), bool(tail.split("\n", 1)[0].strip())
    ctx.stats["heading_fallback"] += 1
    n, br = (jo.get("조문번호") or "").strip(), (jo.get("조문가지번호") or "").strip()
    ttl = head(nfc(jo.get("조문제목"), ctx))
    label = f"제{n}조" + (f"의{br}" if br else "")
    hd = f"{label}{ttl}" if ttl.startswith("(") else (f"{label}({ttl})" if ttl else label)
    return hd, content, False


ADDENDA_HEAD = re.compile(r"^부칙[^<>\n]{0,80}?<[^<>\n]{1,60}>")


def split_addenda_head(t: str, unit_no: Any, unit_date: Any) -> tuple[str, str, bool]:
    """부칙 내용 → (머리, 나머지). 첫머리 `부칙 <제N호,날짜>`(앞에 `(법령명)` 이 끼기도 함) 원문을 머리로.

    행정규칙은 줄바꿈이 빠져 머리 뒤에 본문이 붙어 온다(`부칙 <제443호,2005. 1. 20.>이 규칙은…`) — 그래서
    줄이 아니라 머리 모양으로 자른다. 못 찾으면 필드로 `부칙 <제N호, 날짜>` 를 짓는다.
    셋째 값 = 나머지의 첫 줄이 머리와 같은 원천 줄인가(그 줄은 괘선 표 후보가 아님). 나머지는 앞뒤 빈 줄만 지운다.
    """
    lead = t.lstrip()
    m = ADDENDA_HEAD.match(lead)
    if m:
        tail = lead[m.end():]
        return head(m.group(0)), trim_blank(tail), bool(tail.split("\n", 1)[0].strip())
    first, _, rest = lead.partition("\n")
    if first.strip().startswith("부칙") and len(first) <= 120:
        return head(first), trim_blank(rest), False
    return head(f"부칙 <제{num(unit_no)}호, {unit_date or ''}>"), t, False


# amend_mode 기본값은 순수 함수 단독 호출(어댑터 시험)용이다. register 는 언제나 params.amend_tags 를 명시해 넘기고,
# 그 값이 없으면 precheck 가 param_not_applicable 로 막는다(config 추천값을 도구가 대신 고르지 않음).
def render(doc: dict[str, Any], *, amend_mode: str = "metadata", box_threshold: float = 0.9) -> list[DocOut]:
    """법령 JSON 한 건 → [law_main, law_addenda?, law_annex*]. `법령` 객체가 없으면 ValueError."""
    law = doc.get("법령") if isinstance(doc, dict) else None
    if not isinstance(law, dict) or not isinstance(law.get("기본정보"), dict):
        raise ValueError("법령.기본정보 가 없다")
    info = law["기본정보"]
    key = str(law.get("법령키") or "").strip()
    if not key:
        raise ValueError("법령키 가 없다")
    base_src = {**scalar_fields(info), "법령키": key}
    out: list[DocOut] = []

    # ── law_main ──
    ctx = DocCtx(amend_mode=amend_mode)
    title = head(nfc(info.get("법령명_한글") or info.get("법령명_한자"), ctx))
    blocks: list[str] = []
    n_articles = 0
    last_heading = title  # 「그 밖의 문단」 꼬리표 anchor = 바로 앞 가장 가까운 헤딩 글자(§4.1)
    for jo in as_list((law.get("조문") or {}).get("조문단위")):
        if not isinstance(jo, dict):
            ctx.stats["jo_not_dict"] += 1
            continue
        content = trim_blank("\n".join(clean(t, ctx) for t in texts(jo.get("조문내용"))))
        if (jo.get("조문여부") or "").strip() != "조문":
            if not content:
                continue
            if (jo.get("조문번호") or "").strip() == "0":  # 번호 없는 본문(v1 실측 30, ㉠ 30)
                ctx.stats["unnumbered_body"] += 1
                blocks.append(render_body(content, ctx, lambda t, a=last_heading: split_amend_tags(t, a, ctx, amend_mode)))
            else:  # 편·장·절 머리 줄 — anchor = 꼬리표를 뺀 그 줄 글자
                ctx.stats["section_lines"] += 1
                blocks.append(paragraphs(head(split_amend_self(content, ctx, amend_mode)), ctx))
            continue
        n_articles += 1
        hd, rest, same_line = split_article_head(content.lstrip(), jo, ctx)  # 첫 줄 = 머리 줄(표 후보 아님)
        label_m = ARTICLE_HEAD.match(hd)
        label = re.sub(r"\s+", "", label_m.group(1)) if label_m else hd
        hd = head(split_amend_tags(hd, label, ctx, amend_mode))  # 조 머리 줄 안의 꼬리표 → anchor = 조 번호
        last_heading = hd
        part = [f"## {hd}"]
        if rest:  # 조 본문 문단(괘선 표는 §4.1 — 0열 블록). 꼬리표 anchor = 조 번호
            body_md = render_body(rest, ctx, lambda t, a=label: split_amend_tags(t, a, ctx, amend_mode),
                                  first_text=same_line)
            if body_md:
                part.append(body_md)
        items: list[tuple[str, bool]] = []
        for h in as_list(jo.get("항")):
            if not isinstance(h, dict):
                ctx.stats["hang_not_dict"] += 1
                continue
            hno = head(nfc(h.get("항번호"), count_source=False))
            anchor_h = f"{label} {hno}".strip()
            hv = trim_blank("\n".join(clean(t, ctx) for t in texts(h.get("항내용"))))
            d_ho = 0
            it = render_item_ex(hv, 0, ctx, lambda t, a=anchor_h: split_amend_tags(t, a, ctx, amend_mode)) if hv else ("", False)
            if it[0]:
                items.append(it)
                d_ho = 1
            for ho in as_list(h.get("호")):
                if not isinstance(ho, dict):
                    ctx.stats["ho_not_dict"] += 1
                    continue
                hono = head(nfc(ho.get("호번호"), count_source=False))
                anchor_ho = f"{anchor_h} {hono}".strip()
                hov = trim_blank("\n".join(clean(t, ctx) for t in texts(ho.get("호내용"))))
                d_mok = d_ho
                it = (render_item_ex(hov, d_ho, ctx, lambda t, a=anchor_ho: split_amend_tags(t, a, ctx, amend_mode))
                      if hov else ("", False))
                if it[0]:
                    items.append(it)
                    d_mok = d_ho + 1
                for mo in as_list(ho.get("목")):
                    if not isinstance(mo, dict):
                        ctx.stats["mok_not_dict"] += 1
                        continue
                    mono = head(nfc(mo.get("목번호"), count_source=False))
                    mov = trim_blank("\n".join(clean(t, ctx) for t in texts(mo.get("목내용"))))
                    a_mok = f"{anchor_ho} {mono}".strip()
                    it = (render_item_ex(mov, d_mok, ctx, lambda t, a=a_mok: split_amend_tags(t, a, ctx, amend_mode))
                          if mov else ("", False))
                    if it[0]:
                        items.append(it)
        joined = join_items(items)
        if joined:
            part.append(joined)
        # 조문참고자료: 원래 별도 필드 — 본문에 넣지 않고 anchor 와 함께 metadata 로(§4.1)
        for t in texts(jo.get("조문참고자료")):
            t = head(nfc(t, ctx))
            if t:  # amend_tags 값과 무관하게 언제나 metadata(kind = reference_field), 본문에 넣지 않음
                add_reference_field(ctx, label, t)
        blocks.append(join_blocks(part))
    body = join_blocks(blocks)
    main = DocOut(
        id=f"law:{key}", doc_kind="law_main", text=join_blocks([f"# {title}", body]),
        src=norm_src(base_src, ctx), ctx=ctx, is_main=True, has_amend=True, body_text=body,
    )
    if not has_body(body):
        main.exclude_reason = "empty_body"
    main.ctx.stats["articles"] += n_articles
    out.append(main)

    # 읽었으나 어떤 문서에도 넣지 않는 텍스트 필드(measure unrendered_source_chars)
    for fld, sub in (("개정문", "개정문내용"), ("제개정이유", "제개정이유내용")):
        ctx.stats[f"unrendered:{fld}"] += sum(len(nfc(t)) for t in texts((law.get(fld) or {}).get(sub)))

    # ── law_addenda ──
    actx = DocCtx(amend_mode=amend_mode)
    ablocks: list[str] = []
    for u in as_list((law.get("부칙") or {}).get("부칙단위")):
        if not isinstance(u, dict):
            continue
        t = trim_blank("\n".join(clean(x, actx) for x in texts(u.get("부칙내용"))))
        if not t:
            actx.stats["addenda_empty"] += 1
            continue
        hd, rest, same_line = split_addenda_head(t, u.get("부칙공포번호"), u.get("부칙공포일자"))
        hd = head(split_amend_self(hd, actx, amend_mode))  # 조가 아닌 헤딩 — anchor = 꼬리표를 뺀 헤딩 글자
        # 부칙 문단 — anchor = 바로 앞 헤딩. 괘선 표는 §4.1(0열 블록)
        ablocks.append(join_blocks([f"## {hd}", render_body(
            rest, actx, lambda t, a=hd: split_amend_tags(t, a, actx, amend_mode), first_text=same_line)]))
    if ablocks:
        abody = join_blocks(ablocks)
        ad = DocOut(
            id=f"law:{key}:addenda", doc_kind="law_addenda", text=join_blocks([f"# {title} 부칙", abody]),
            src=norm_src(base_src, actx), ctx=actx, has_amend=True, body_text=abody,
        )
        if not has_body(abody):  # 부칙 머리만 있고 내용이 없음 — main 과 같은 규칙(헤딩을 뺀 본문이 빔)
            ad.exclude_reason = "empty_body"
        out.append(ad)

    # ── law_annex ──
    for a in as_list((law.get("별표") or {}).get("별표단위")):
        if not isinstance(a, dict):
            continue
        xctx = DocCtx(amend_mode=amend_mode)
        lab = annex_label(a, xctx)
        ttl = head(clean(a.get("별표제목"), xctx))
        heading = head(split_amend_self(" ".join(x for x in (lab, ttl) if x), xctx, amend_mode))
        raw = "\n".join(clean(t, xctx) for t in texts(a.get("별표내용")))
        xbody = render_annex_body(raw, xctx, box_threshold,
                                  amend=lambda t, h=heading, xctx=xctx: split_amend_tags(t, h, xctx, amend_mode))
        src = {**base_src, **{k: a.get(k) for k in ("별표키", "별표번호", "별표가지번호", "별표구분", "별표제목")}}
        gu = head(nfc(a.get("별표구분"), xctx, count_source=False)) or "별표"
        d = DocOut(
            id=f"law:{key}:annex:{gu}:{str(a.get('별표키') or '').strip()}", doc_kind="law_annex",
            text=join_blocks([f"# {title}", f"## {heading}", xbody]),
            src=norm_src(src, xctx), ctx=xctx, has_amend=True, body_text=xbody,
        )
        if not has_body(xbody):
            d.exclude_reason = "empty_body"
        out.append(d)
    return out
