"""② 진단 — hf_rule 이 잡은 본문 띠 블록의 엔진 type(s01 재생의 엔진 블록과 bbox 로 짝) + 같은 글이 다른 쪽에서 받은 쪽 부속 역할.
실행: .venv/bin/python -I s04_band_engine_types.py → work/research/2026-10-24_pdf2md_quality/q2_band_engine_types.tsv + 표준 출력
"""
import collections, glob, json, os, sys
import zstandard
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import hf_rule as H  # noqa: E402
W = "/DATA/police-model/work/research/2026-10-24_pdf2md_quality"
rows = []; tot = collections.Counter()
for f in sorted(glob.glob(f"{W}/replay/*.jsonl.zst")):
    for l in zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read().decode().splitlines():
        o = json.loads(l)
        if not o.get("replayed") or o.get("artifact_failure"): continue
        r = o["record_pre_check"]
        ep = {p["page"]: {tuple(round(v, 3) for v in b["bbox"]): b["type"] for b in p["blocks"]} for p in o["engine_pages"]}
        roles = collections.defaultdict(collections.Counter)
        for p in r["page_parts"]:
            roles[H.norm(p["text"])][p["role"]] += 1
        for h in H.band_blocks(r):
            b = next(b for b in r["blocks"] if b["start_char"] == h["start_char"])
            et = ep.get(h["page"], {}).get(tuple(b["source_bbox"]), "?")
            el = dict(roles.get(H.norm(h["text"]), {}))
            rows.append([os.path.basename(f).split(".")[0], o["path"].split("/")[-1], h["page"], h["rule"], h["kind"], et, h["y"], h["text"], json.dumps(el, ensure_ascii=False)])
            tot[(os.path.basename(f).split(".")[0], et)] += 1
with open(f"{W}/q2_band_engine_types.tsv", "w", encoding="utf-8") as fh:
    fh.write("art\tfile\tpage\trule\tmd_kind\tengine_type\ty\ttext\tsame_text_parts_elsewhere\n")
    for x in rows: fh.write("\t".join(map(str, x)) + "\n")
for k, v in sorted(tot.items()): print(k, v)
