"""③ 진단 — 격리된 문서(no_parts_in_body)에서 걸린 쪽 부속과 같은 글의 본문 블록, 그 엔진 블록 type·bbox·content.
실행: .venv/bin/python -I s02_parts_in_body.py → work/research/2026-10-24_pdf2md_quality/q3_parts_in_body.tsv + 표준 출력
입력: s01 재생(replay/*.jsonl.zst). 제품 함수를 부르지 않고 같은 판정(공백 뺀 글 일치)을 다시 셈 + 블록 짝(bbox)으로 엔진 블록을 찾음.
"""
import json, glob, os, re, html, collections
import zstandard
W = "/DATA/police-model/work/research/2026-10-24_pdf2md_quality"
FORBID = {"header", "footer", "page_number", "footnote", "margin_note"}
MARK = re.compile(r'<!-- page: \d+(?: label="(?:[^"\\]|\\.)*")? -->\n?')
def unr(s):
    s = MARK.sub("", s); s = re.sub(r"<!-- figure: \d+ -->", "", s); s = re.sub(r"</?(table|tr|td|th)(\s[^>]*)?>", " ", s)
    s = html.unescape(s); s = re.sub(r"^#+ ", "", s, flags=re.M); return s
rows = []
for f in sorted(glob.glob(f"{W}/replay/*.jsonl.zst")):
    for l in zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read().decode().splitlines():
        o = json.loads(l)
        if not o.get("replayed"): continue
        bad = (o.get("doc_check_all") or {}).get("pdf2md.no_parts_in_body")
        r = o["record_pre_check"]; md = r["md"]
        body = collections.defaultdict(list)
        for b in r["blocks"]:
            t = "".join(unr(md[b["start_char"]:b["end_char"]]).split())
            if t: body[b["page"]].append((t, b))
        ep = {p["page"]: p for p in o["engine_pages"]}
        for pp in r["page_parts"]:
            if pp["role"] not in FORBID: continue
            t = "".join(pp["text"].split())
            hits = [b for (tt, b) in body.get(pp["page"], []) if tt == t]
            if not hits: continue
            eb = ep.get(pp["page"], {}).get("blocks", [])
            # 엔진 블록 중 같은 글(공백 뺀 content)인 것 전부 — type·bbox
            same = [(x["index"], x["type"], [round(v, 3) for v in x["bbox"]], x["content"][:60]) for x in eb
                    if "".join((x["content"] or "").split()) == t or t in "".join((x["content"] or "").split())]
            for b in hits:
                rows.append({"path": o["path"], "page": pp["page"], "part_role": pp["role"], "text": pp["text"][:80],
                             "body_kind": b["kind"], "body_bbox": b["source_bbox"], "engine_blocks_same_text": same,
                             "artifact_failed": bool(o.get("artifact_failure"))})
with open(f"{W}/q3_parts_in_body.tsv", "w", encoding="utf-8") as fh:
    fh.write("path\tpage\tpart_role\ttext\tbody_kind\tbody_bbox\tengine_blocks_same_text\tartifact_failed\n")
    for x in rows:
        fh.write("\t".join(str(x[k]) for k in ["path","page","part_role","text","body_kind","body_bbox","engine_blocks_same_text","artifact_failed"]) + "\n")
for x in rows: print(x)
print(len(rows))
