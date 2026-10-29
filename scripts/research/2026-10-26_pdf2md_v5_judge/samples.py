"""통과 행 눈 확인용 무작위 표본(고정 시드) — 텍스트층(가름 표기)과 md 를 나란히 낸다. 제품 코드 import 없음.
실행: python3 -I samples.py <out.md>
표기: 텍스트층 쪽은 가름을 ·(생성 공백) ⏎(줄 바뀜) _(원문 공백) ⌁(원문 줄바꿈 글자)로 보인다. md 쪽은 공백·줄바꿈 그대로(⏎ = 줄 바꿈, 「[le]」 = line_ends 표시).
"""
import collections, glob, json, os, random, re, sys, unicodedata

import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_layer as T

SEED = 20261028
BASE = "/DATA/police-model/"
ART = {"kci": BASE + "output/pdf2md/kci-md/b5563d4d8e9f", "manual": BASE + "output/pdf2md/police-manual-md/17de917da686",
       "textbook": BASE + "output/pdf2md/police-textbook-md/41428ae2ade8", "invest": BASE + "output/pdf2md/police-investigation-textbook-md/22b592fd6f36"}
AUX = BASE + "work/pdf2md-pilot/2026-10-26/aux/pdf2md/md/3f50f967b223"
MARK = re.compile(r'<!-- page: \d+(?: label="(?:[^"\\]|\\.)*")? -->\n?')
SYM = {"line": "⏎", "rawnl": "⌁", "raw": "_", "gen": "·", "none": ""}


def zread(d):
    out = []
    for sh in sorted(glob.glob(d + "/documents/*.zst")):
        raw = zstandard.ZstdDecompressor().stream_reader(open(sh, "rb")).read().decode("utf-8")
        out += [json.loads(l) for l in raw.splitlines() if l.strip()]
    return out


def tl_render(L, a, b):
    s = ""
    for i in range(a, b):
        s += L["chars"][i][0]
        if i < len(L["sep"]):
            s += SYM[L["sep"][i]]
    return s


def compact(s):
    return "".join(u for c in s for u in unicodedata.normalize("NFKC", c) if not u.isspace())


def page_text(r, page):
    """그 쪽 본문(블록 범위) 이어 붙인 글과, line_ends 오프셋 → 같은 글 안 위치."""
    segs = [(b["start_char"], b["end_char"]) for b in r["blocks"] if b["page"] == page]
    return segs


def show_pair(rng, r, sid, page, tag, width=46, want_hyphen=False):
    """한 쪽에서 무작위 자리를 골라 텍스트층·md 를 나란히."""
    doc = T.open_doc(BASE + "corpus/" + sid[4:])
    try:
        L = T.read_page(doc, page)
    finally:
        doc.close()
    chars = L["chars"]
    if len(chars) < 120:
        return None
    # md 쪽 쪽 본문(블록 합)
    md = r["md"]
    body = "".join(md[a:b] + "\n" for a, b in page_text(r, page))
    plain = MARK.sub("", body)
    cmp_md = compact(plain)
    cl = [compact(c[0]) for c in chars]
    pos, cum = [], 0
    for c in cl:
        pos.append(cum)
        cum += len(c)
    cmp_tl = "".join(cl)
    for _ in range(40):
        if want_hyphen:
            hs = [i for i, h in enumerate(L["hyph"]) if h and 6 <= i < len(chars) - 6]
            if not hs:
                return None
            i0 = rng.choice(hs) - width // 2
            i0 = max(0, i0)
        else:
            i0 = rng.randrange(0, max(1, len(chars) - width))
        i1 = min(len(chars), i0 + width)
        frag = "".join(cl[i0:i1])
        k = cmp_md.find(frag[: len(frag)])
        if k < 0:
            continue
        # md 원문 쪽에서 그 조각 범위(비공백 글자 위치 → 원문 위치)
        idx = [j for j, c in enumerate(plain) if not c.isspace()]
        # NFKC 로 늘어난 글자가 있으면 위치가 어긋나므로 길이가 같을 때만 쓴다
        if len(idx) != len(cmp_md):
            continue
        a = idx[k]
        b = idx[min(k + len(frag) - 1, len(idx) - 1)] + 1
        md_snip = plain[a:b].replace("\n", "⏎")
        return {"tag": tag, "doc": sid[4:].split("/")[-1], "page": page, "tl": tl_render(L, i0, i1), "md": md_snip,
                "hyph_in_tl": any(L["hyph"][i0:i1])}
    return None


def main(out):
    rng = random.Random(SEED)
    lines = [f"# 통과 행 무작위 표본(시드 {SEED}) — 눈으로 확인용 (data-engineer, 2026-10-26)\n",
             "텍스트층 표기: `·` 생성 공백 · `⏎` 줄 바뀜 · `_` 원문 공백 · `⌁` 원문 줄바꿈 글자 / md 표기: `⏎` 줄바꿈\n"]
    recs = {k: zread(d) for k, d in ART.items()}
    # ① 줄끝(하이픈 표시가 든 쪽, KCI)
    lines.append("\n## ① 줄끝 — 하이픈 표시가 든 자리 3건(KCI)\n")
    cand = []
    for r in recs["kci"]:
        if not r.get("md"):
            continue
        for p in r["page_map"]:
            cand.append((r, p["page"]))
    got = 0
    rng.shuffle(cand)
    for r, pg in cand:
        if got >= 3:
            break
        x = show_pair(rng, r, r["source_id"], pg, "줄끝", want_hyphen=True)
        if x and x["hyph_in_tl"]:
            lines.append(f"- {x['doc']} 쪽 {x['page']}\n  - 텍스트층: `{x['tl']}`\n  - md: `{x['md']}`\n")
            got += 1
    # ① 공백·반대방향 — 비대상 쪽 무작위 자리 3건씩(KCI·매뉴얼·교재)
    for src, nm in (("kci", "KCI"), ("manual", "경찰 매뉴얼"), ("textbook", "경찰학 교재")):
        lines.append(f"\n## ① 공백·반대방향 — {nm} 무작위 자리 3건(재추출 대상 아닌 쪽 포함, 대상이면 표시)\n")
        cand = [(r, p) for r in recs[src] if r.get("md") for p in r["page_map"]]
        rng.shuffle(cand)
        got = 0
        for r, p in cand:
            if got >= 3:
                break
            x = show_pair(rng, r, r["source_id"], p["page"], "공백")
            if x:
                tgt = "respaced" in p["flags"] or "spacing_fail" in p["flags"]
                lines.append(f"- {x['doc']} 쪽 {x['page']}{' (재추출 대상 쪽)' if tgt else ''}\n  - 텍스트층: `{x['tl']}`\n  - md: `{x['md']}`\n")
                got += 1
    # ⓐ 재추출 대상 쪽 무작위 — M1 효과(생성 공백이 공백이 되었나)
    lines.append("\n## ⓐ 재추출 대상 쪽(respaced) 무작위 자리 6건(KCI 3·매뉴얼 3)\n")
    for src, nm in (("kci", "KCI"), ("manual", "경찰 매뉴얼")):
        cand = [(r, p) for r in recs[src] if r.get("md") for p in r["page_map"] if "respaced" in p["flags"]]
        rng.shuffle(cand)
        got = 0
        for r, p in cand:
            if got >= 3:
                break
            x = show_pair(rng, r, r["source_id"], p["page"], "대상")
            if x:
                lines.append(f"- {nm} {x['doc']} 쪽 {x['page']} (respaced{', spacing_fail' if 'spacing_fail' in p['flags'] else ''})\n  - 텍스트층: `{x['tl']}`\n  - md: `{x['md']}`\n")
                got += 1
    # ② 옮긴 블록(표 파일에서 무작위 3건)
    lines.append("\n## ② R1 — 옮긴 블록 무작위 3건(KCI 1·매뉴얼 2) + 같은 글이 그 문서의 다른 쪽에도 쪽 부속으로 있는 쪽 수\n")
    W = BASE + "work/research/2026-10-26_pdf2md_v5_judge/"
    for fn, n in (("moved_kci.tsv", 1), ("moved_manual.tsv", 2)):
        rows = [l.rstrip("\n").split("\t") for l in open(W + fn, encoding="utf-8")][1:]
        rows = [x for x in rows if x[3] != "(구 본문에 없음)"]
        src = "kci" if "kci" in fn else "manual"
        for x in rng.sample(rows, n):
            rec = [r for r in recs[src] if r["source_id"].endswith(x[0])][0]
            norm = lambda s: re.sub(r"\d+", "#", "".join(s.split()))
            same = sorted({p["page"] for p in rec["page_parts"] if norm(p["text"]) == norm(x[5])})
            lines.append(f"- {x[0].split('/')[-1]} 쪽 {x[1]}: 역할 {x[2]} (구 본문 종류 {x[3]}, 높이 {x[4]}) `{x[5]}` — 같은 글(숫자 무시)이 쪽 부속인 쪽 {len(same)}개 {same[:8]}\n")
    # ③ 격리 해제 세 편
    lines.append("\n## ③ 격리 해제 3편 — 레코드 상태·쪽 부속·본문 머리\n")
    for src, key in (("kci", "10828343"), ("kci", "527460"), ("manual", "manual1132")):
        r = [x for x in recs[src] if key in x["source_id"]][0]
        pp1 = [(p["role"], p["text"][:36]) for p in r["page_parts"] if p["page"] == 1][:3]
        lines.append(f"- {key}: failure={r.get('failure')} · 쪽 {len(r['page_map'])}/{r['pages_total']} · 본문 {r['quality']['body_chars']}자 · 쪽 1 부속 {pp1}\n  - md 머리: `{MARK.sub('', r['md'])[:120].strip().replace(chr(10), '⏎')}`\n")
    # ④ 보조 표본 되살림
    lines.append("\n## ④ 보조 표본 — 표시(prior_ocr_only)된 변환 문서 3건: 본문 머리\n")
    ar = zread(AUX)
    flagged = [r for r in ar if "prior_ocr_only" in r["triage"]["flags"] and not r["triage"]["exclude_reason"]]
    for r in rng.sample(flagged, 3):  # 정답지 대조는 REPORT 표
        head = MARK.sub("", r["md"])[:160].replace("\n", "⏎")
        lines.append(f"- {r['source_id'][-18:]} · 파일 종류 {r['quality']['file_class']} · 본문 {r['quality']['body_chars']}자 · 남은 쪽 {len(r['page_map'])}/{r['pages_total']}\n  - md 머리: `{head}`\n")
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    print("ok", out)


if __name__ == "__main__":
    main(sys.argv[1])
