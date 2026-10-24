"""넓은 기준선: ① 특수 칸 전수(HWP3·배포용·깨진 zip·.hwp 안 HML·확장자 뒤바뀜·hml) ② 일반 hwp5/hwpx 계통 표본(sha256 정렬 50번째마다).
파일마다 export-markdown·export-doclang(60초) → 임시 디렉터리에서 재고 지운다. 원문 쪽 정답은 truth_census."""
import json, os, re, shutil, subprocess, sys, tempfile, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T, s6_quality as Q
ROOT = "/DATA/police-model"; W = f"{ROOT}/work/research/2026-10-23_hwp2md"; RHWP = f"{ROOT}/work/tools/bin/rhwp"
TMP = f"{W}/_tmp_wide"

def run(args):
    t = time.monotonic()
    try:
        p = subprocess.run(args, capture_output=True, timeout=60); return p.returncode, time.monotonic() - t, p.stderr
    except subprocess.TimeoutExpired:
        return "timeout", time.monotonic() - t, b""

def one(c):
    src = f"{ROOT}/corpus/{c['path']}"
    d = tempfile.mkdtemp(dir=TMP)
    rec = dict(id=c["id"], set=c["set"], kind=c["truth"]["kind"], size=c["size"], truth_ns=c["truth"].get("text_nonspace"), truth_all=c["truth"].get("tables_all"),
               dist=c["truth"].get("distribution"))
    rc, dt, se = run([RHWP, "export-markdown", src, "-o", d + "/md"])
    rec.update(md_rc=rc, md_sec=round(dt, 4), md_err=se.decode("utf-8", "replace")[:160] if rc else "")
    if rc == 0 and os.path.isdir(d + "/md"):
        pages = [open(os.path.join(d, "md", f), encoding="utf-8", errors="replace").read() for f in sorted(os.listdir(d + "/md")) if f.endswith(".md")]
        mmd = "\n".join(Q.merge_span_global(pages)); raw = "\n".join(pages)
        rec.update(md_pages=len(pages), md_ns_raw=T.nonspace(Q.clean_md(raw)), md_ns=T.nonspace(Q.clean_md(mmd)), md_tables=T.md_tables(mmd), md_tables_raw=T.md_tables(raw))
    if rec["kind"] in ("hwp5", "hwpx"):
        rc2, dt2, se2 = run([RHWP, "export-doclang", src, "-o", d + "/d.xml", "--assets-dir", d + "/a"])
        rec.update(dl_rc=rc2, dl_sec=round(dt2, 4), dl_err=se2.decode("utf-8", "replace")[:160] if rc2 else "")
        if rc2 == 0 and os.path.exists(d + "/d.xml"):
            x = open(d + "/d.xml", encoding="utf-8", errors="replace").read()
            rec.update(dl_tables=len(re.findall(r"<table[\s>]", x)), dl_ns=T.nonspace(T._unesc(re.sub(r"<[^>]+>", " ", x))))
    shutil.rmtree(d, ignore_errors=True)
    return rec

if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    C = [json.loads(l) for l in open(f"{W}/truth_census.jsonl", encoding="utf-8")]
    paths = {json.loads(l)["id"]: json.loads(l)["path"] for l in open(f"{W}/cand_rows.jsonl", encoding="utf-8")}
    el = [c for c in C if c["canonical"] and not c["exclude_reason"]]
    jobs = []
    for c in el:
        k = c["truth"]["kind"]; s = None
        if k == "hwp3": s = "hwp3"
        elif k == "hml": s = "hml_in_hwp" if c["format"] == "hwp" else "hml"
        elif c["truth"].get("error"): s = "broken_zip"
        elif k == "hwp5" and c["truth"].get("distribution"): s = "distribution"
        elif k == "hwp5" and c["format"] == "hwpx": s = "hwpx_is_ole"
        elif k == "hwpx" and c["format"] == "hwp": s = "hwp_is_zip"
        if s: jobs.append(dict(c, set=s, path=paths[c["id"]]))
    main = sorted([c for c in el if c["truth"]["kind"] in ("hwp5", "hwpx") and c["format"] in ("hwp", "hwpx") and not c["truth"].get("distribution")
                   and not ((c["truth"]["kind"] == "hwp5") ^ (c["format"] == "hwp"))], key=lambda c: c["sha256"])
    for i, c in enumerate(main):
        if i % 50 == 0: jobs.append(dict(c, set="sys_" + c["truth"]["kind"], path=paths[c["id"]]))
    print("jobs", len(jobs), file=sys.stderr)
    jobs.sort(key=lambda c: -c["size"])
    with Pool(16) as p, open(f"{W}/wide.jsonl", "w", encoding="utf-8") as w:
        for i, rec in enumerate(p.imap_unordered(one, jobs, chunksize=1)):
            w.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if i % 500 == 0: print(i, file=sys.stderr, flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
