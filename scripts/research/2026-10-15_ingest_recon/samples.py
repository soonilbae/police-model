"""표본 문서 원문 발췌(독립 검사). 실행: cd /tmp && python3 -I samples.py <text_artifact_dir> <mode> [id]"""
import sys, glob, io, json, re, os
import zstandard
art, mode = sys.argv[1], sys.argv[2]; want = sys.argv[3] if len(sys.argv) > 3 else None
for p in sorted(glob.glob(os.path.join(art, "documents", "*.zst"))):
    for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
        d = json.loads(ln); t = d["text"]
        hit = False
        if want: hit = d["id"] == want
        elif mode == "nested": hit = d["metadata"]["doc_kind"] == "law_main" and "\n    - " in t and len(t) < 6000
        elif mode == "gfm": hit = d["metadata"]["doc_kind"].endswith("annex") and "\n| --- |" in t.replace("|---|", "| --- |") and 1500 < len(t) < 4000 and "```" not in t
        elif mode == "fallback": hit = d["metadata"]["doc_kind"].endswith("annex") and "```text" in t and len(t) < 3000
        elif mode == "prec": hit = all(f"\n## {s}\n" in t for s in ("판시사항", "판결요지", "참조조문", "참조판례")) and len(t) < 5000 and d["metadata"]["src"]["데이터출처명"] == "대법원" and "형사" == d["metadata"]["src"]["사건종류명"]
        elif mode == "adm": hit = d["metadata"]["doc_kind"] == "admrul_main" and "\n- ①" in t and 2500 < len(t) < 5000 and d["id"] > "admrul:22"
        elif mode == "admex": hit = (d["metadata"]["triage"] or {}).get("exclude_reason") == sys.argv[4] if len(sys.argv) > 4 else False
        if hit:
            m = dict(d["metadata"]); m.pop("amend_tags", None)
            print("ID", d["id"], "RAW", m.get("raw_file_id"), "TRIAGE", m.get("triage"), "LEN", len(t))
            print(json.dumps(m.get("src"), ensure_ascii=False)[:400])
            print(t[:3500]); print("AMEND", json.dumps(d["metadata"].get("amend_tags", [])[:8], ensure_ascii=False)); sys.exit(0)
