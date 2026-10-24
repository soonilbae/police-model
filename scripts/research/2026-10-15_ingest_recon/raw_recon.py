"""raw_files 산출 ↔ 원천 디스크·첨부 색인·기준선 대사(독립 검사).
실행: cd /tmp && python3 -I raw_recon.py <output/ingest 디렉터리> <corpus_dir> <baseline.json> <out.json>
"""
import sys, os, json, glob, io, unicodedata
from collections import Counter, defaultdict
import zstandard
ing, corpus, basep, out = sys.argv[1:5]
B = json.load(open(basep))
def rows(art):
    for p in sorted(glob.glob(os.path.join(art, "index", "*.jsonl.zst"))):
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")), encoding="utf-8"):
            yield json.loads(ln)
PICK = dict(x.split("=") for x in os.environ.get("INGEST_PICK", "").split(",") if x)  # 예: law-raw=70e142620dc2,...
def only(name):
    d = glob.glob(os.path.join(ing, name, PICK.get(name, "*"), "manifest.json")); assert len(d) == 1, d; return os.path.dirname(d[0])
R = {}
for src, pat in (("law", "lawcorpus/data/raw/*.json"), ("precedent", "lawcorpus/hf_joonhok/data/train-*.parquet"), ("admrul", "lawcorpus/admrul/raw/*.json")):
    art = only(f"{src}-raw"); rs = list(rows(art))
    disk = sorted(glob.glob(os.path.join(corpus, pat)))
    rec = [r for r in rs if r["origin"]["subtype"] == "record"]
    o = dict(artifact=os.path.basename(art), rows=len(rs), record_rows=len(rec), disk_files=len(disk),
             disk_bytes=sum(os.path.getsize(p) for p in disk), record_bytes=sum(r["size"] for r in rec),
             ids_unique=len({r["id"] for r in rs}) == len(rs), order_ok=all(rs[i]["id"] < rs[i+1]["id"] for i in range(len(rs)-1)),
             record_paths_eq_disk=sorted(os.path.relpath(p, corpus) for p in disk) == sorted(r["path"] for r in rec))
    if src == "precedent":
        o["sha_match_baseline"] = {os.path.basename(r["path"]): r["sha256"] == B["판례"]["file_sha256"][os.path.basename(r["path"])] for r in rec}
    if src == "admrul":
        att = [r for r in rs if r["origin"]["subtype"] != "record"]
        base = os.path.join(corpus, "lawcorpus/admrul")
        dfiles = []
        for root, _, fs in os.walk(os.path.join(base, "files")):
            for f in fs: dfiles.append(os.path.relpath(os.path.join(root, f), corpus))
        apaths = [r.get("path_on_disk") or r["path"] for r in att]
        o.update(attach_rows=len(att), attach_disk_files=len(dfiles), attach_disk_eq_rows=sorted(dfiles) == sorted(apaths),
                 attach_rows_not_on_disk=sorted(set(apaths) - set(dfiles))[:10], disk_not_in_rows=sorted(set(dfiles) - set(apaths))[:10],
                 attach_bytes=sum(r["size"] for r in att),
                 subtype=Counter(r["origin"]["subtype"] for r in att),
                 flags=Counter(f for r in att for f in r["triage"]["flags"]),
                 exclude=Counter(r["triage"]["exclude_reason"] for r in att if r["triage"]["exclude_reason"]),
                 magic=Counter(r["magic"] for r in att), fmt_magic=Counter(f'{r["format"]}|{r["magic"]}' for r in att))
        stub_b = set("lawcorpus/admrul/" + p for p in B["행정규칙_첨부"]["disk_js_alert_stub_files"])
        stub_o = {r["path"] for r in att if r["triage"]["exclude_reason"] == "response_stub"}
        o["stub_eq_baseline"] = stub_b == stub_o; o["stub_diff"] = sorted(stub_b ^ stub_o)
        junk_b = set("lawcorpus/admrul/" + p for p in B["행정규칙_첨부"]["disk_junk_files(Thumbs.db/desktop.ini/~$)"])
        junk_o = {r["path"] for r in att if r["triage"]["exclude_reason"] == "junk_file"}
        o["junk_baseline_minus_out"] = sorted(junk_b - junk_o); o["junk_out_minus_baseline"] = sorted(junk_o - junk_b)
        # dup
        g = Counter(r["triage"]["dup_group"] for r in rs if r["triage"]["dup_group"])
        o["dup_groups"] = sum(1 for v in g.values() if v >= 2); o["dup_rows"] = sum(v for v in g.values() if v >= 2); o["dup_singleton_groups"] = sum(1 for v in g.values() if v < 2)
        shac = Counter(r["sha256"] for r in att); o["sha_groups_ge2_mine"] = sum(1 for v in shac.values() if v >= 2); o["sha_extra_mine"] = sum(v - 1 for v in shac.values() if v >= 2)
        # canonical pairing
        byid = {r["id"]: r for r in rs}
        nc = [r for r in att if r["triage"]["canonical"] is False]
        o["noncanonical"] = len(nc); o["noncanonical_fmt"] = Counter(r["format"] for r in nc)
        o["noncanonical_target_fmt"] = Counter(byid[r["triage"]["canonical_of"]]["format"] if r["triage"]["canonical_of"] in byid else "MISSING" for r in nc)
        o["noncanonical_target_same_rule"] = sum(1 for r in nc if r["triage"]["canonical_of"] in byid and set(byid[r["triage"]["canonical_of"]]["attached_to"]) & set(r["attached_to"]))
        # unindexed / archive
        o["unindexed_rows"] = [r["path"] for r in att if "unindexed" in r["triage"]["flags"]]
        am = [r for r in att if "archive_member" in r["triage"]["flags"]]
        o["archive_members"] = len(am); o["archive_member_archives"] = len({r["origin"].get("archive") for r in am})
        for z in ("163856147", "141483249"):
            o[f"archive_{z}_members"] = sum(1 for r in am if f"/{z}/" in r["path"])
        o["attached_to_empty_non_unindexed"] = sum(1 for r in att if not r["attached_to"] and "unindexed" not in r["triage"]["flags"])
        # format_mismatch vs baseline
        fm = Counter(f'{r["format"]}|{r["magic"]}' for r in att if "format_mismatch" in r["triage"]["flags"])
        o["format_mismatch_by"] = fm
        # rules with attachments
        o["rules_with_attach_rows"] = len({a for r in att for a in r["attached_to"]})
        o["path_nfc_bad"] = sum(1 for r in rs if unicodedata.normalize("NFC", r["path"]) != r["path"])
        o["size_mismatch_sample"] = []
        for r in att[:: max(1, len(att)//2000)]:
            p = os.path.join(corpus, r.get("path_on_disk") or r["path"])
            if os.path.getsize(p) != r["size"]: o["size_mismatch_sample"].append(r["path"])
    R[src] = o
json.dump(R, open(out, "w"), ensure_ascii=False, indent=1, default=list)
print(json.dumps(R, ensure_ascii=False, default=list)[:6000])
