"""회차 2 수지 대사(입력 레코드/바이트 → raw_files 행 → text 문서). 독립 검사, 제품 코드 import 없음.
실행: cd /tmp && python3 -I recon_r2.py --ids <6개> --out <recon.json>
      [--ing output/ingest] [--corpus corpus] [--baseline-r1 work/research/2026-10-15_ingest_baseline/baseline.json]

판정 하나: unexplained_decrease = 아래 「설명되지 않는 감소」의 합(0 이어야 통과).
  설명되지 않는 감소
    ① 디스크 원천 파일인데 raw_files 행이 없음(레코드 파일·행정규칙 첨부 파일)
    ② 첨부 색인(files.jsonl) 행인데 raw_files 에 그 파일(또는 풀린 압축 구성원)이 없고 measures attach_rows_missing_list 에도 없음
    ③ 원천 레코드가 내야 할 문서(main·부칙·별표 / 판례 1건)가 산출에 없음 — 단, 연혁 판 제외(아래)는 빼고
  설명된 감소(수만 적음)
    · 행정규칙 연혁 판(원천 현행여부 ≠ Y): history_versions = register_only 면 문서 0 이 정상.
      기준선(원천에서 직접 셈) 집합 = raw_files 행 exclude_reason noncurrent_version 집합 = measures records_history_excluded 여야 함
    · 문서 쪽 exclude_reason(empty_body·body_in_attachment)·raw 쪽 response_stub·junk_file 은 「표시」이지 감소가 아님(행·문서는 남음, 회차 1 분류)
  그 밖에 따로 적는 것(감소는 아니나 실패): measure_mismatch(measures.json ↔ 내 계산), leaks(연혁 판이 문서로 나옴·허용 밖 exclude_reason), surplus(기대보다 많은 문서)
"""
import sys, os, json, glob, argparse
from collections import Counter, defaultdict
from multiprocessing import Pool, set_start_method
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import baseline_r2 as B  # noqa: E402

KINDS = {"law": ("law_main", "law_addenda", "law_annex"), "admrul": ("admrul_main", "admrul_addenda", "admrul_annex"), "precedent": ("precedent",)}
RAW_EXCL_OK = {"response_stub", "junk_file", "noncurrent_version"}


def read_cfg(art):
    t = open(os.path.join(art, "resolved_config.yaml"), encoding="utf-8").read()
    body = "\n".join(l for l in t.split("\n") if not l.lstrip().startswith("#"))
    try:
        return json.loads(body)
    except Exception:  # noqa: BLE001
        import yaml  # 본문이 JSON 이 아니면(YAML) pyyaml 로
        return yaml.safe_load(body)


def doc_scan(path_src):
    path, src = path_src
    c = Counter(); hist_flag = 0; excl = Counter()
    for d in C.zst_lines(path):
        k = C.doc_key(src, d); kind = d["metadata"]["doc_kind"]
        c[(k, kind)] += 1
        tri = d["metadata"].get("triage") or {}
        if "noncurrent_version" in (tri.get("flags") or []): hist_flag += 1
        if tri.get("exclude_reason"): excl[f"{kind}|{tri['exclude_reason']}"] += 1
    return c, hist_flag, excl


def main():
    set_start_method("fork")
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ing", default="/DATA/police-model/output/ingest"); ap.add_argument("--corpus", default="/DATA/police-model/corpus")
    ap.add_argument("--baseline-r1", default="/DATA/police-model/work/research/2026-10-15_ingest_baseline/baseline.json")
    a = ap.parse_args(); ids = C.parse_ids(a.ids); corpus = a.corpus
    B1 = C.load(a.baseline_r1)
    pool = Pool(48)
    # 원천 레코드별 기대 문서 수(baseline_r2 의 같은 함수 — 원천 직접 실측)
    A = pool.map(B.adm_one, sorted(glob.glob(os.path.join(corpus, C.SRC_PAT["admrul"]))), chunksize=50)
    L = pool.map(B.law_one, sorted(glob.glob(os.path.join(corpus, C.SRC_PAT["law"]))), chunksize=20)
    exp = {"law": {}, "admrul": {}, "precedent": {}}; hist = set(); hist_files = set()
    for x in L:
        if x["state"] == "ok": exp["law"][str(x["key"])] = {"law_main": 1, "law_addenda": int(x["addenda"]), "law_annex": x["annex"]}
    for x in A:
        if x["state"] != "ok": continue
        exp["admrul"][x["seq"]] = {"admrul_main": 1, "admrul_addenda": int(x["addenda"]), "admrul_annex": x["annex"]}
        if x["cur"] != "Y": hist.add(x["seq"]); hist_files.add("lawcorpus/admrul/raw/" + x["name"])
    import pyarrow.parquet as pq
    for f in sorted(glob.glob(os.path.join(corpus, C.SRC_PAT["precedent"]))):
        for i in pq.read_table(f, columns=["판례정보일련번호"]).column(0).to_pylist(): exp["precedent"][str(i)] = {"precedent": 1}

    R = {"ids": ids, "sources": {}}; UNEXP = Counter(); EXPL = Counter(); MM = []; LEAK = []; SURPLUS = Counter()

    def mm(src, what, measure, mine):
        if measure != mine: MM.append(dict(source=src, what=what, measure=measure, mine=mine))

    for src in C.SOURCES:
        raw = C.art_dir(a.ing, f"{src}-raw", ids[f"{src}-raw"]); txt = C.art_dir(a.ing, f"{src}-text", ids[f"{src}-text"])
        rm, tm = C.measures(raw), C.measures(txt); cfg = read_cfg(txt); params = cfg.get("params", {})
        mode = params.get("history_versions"); o = dict(raw=os.path.basename(raw), text=os.path.basename(txt), history_versions=mode)
        rs = list(C.rows(raw, "index")); rec = [r for r in rs if r["origin"]["subtype"] == "record"]
        disk = sorted(glob.glob(os.path.join(corpus, C.SRC_PAT[src]))); disk_rel = {os.path.relpath(p, corpus) for p in disk}
        rec_paths = {r["path"] for r in rec}
        miss = sorted(disk_rel - rec_paths); extra = sorted(rec_paths - disk_rel)
        UNEXP[f"{src}:① 원천 레코드 파일 → raw 행 없음"] += len(miss)
        disk_bytes = sum(os.path.getsize(p) for p in disk)
        o["input"] = dict(disk_files=len(disk), disk_bytes=disk_bytes, record_rows=len(rec), record_row_bytes=sum(r["size"] for r in rec),
                          disk_not_in_rows=miss[:20], rows_not_on_disk=extra[:20])
        if extra: LEAK.append(dict(source=src, what="raw 레코드 행인데 디스크에 없음", n=len(extra), sample=extra[:5]))
        mm(src, "input_files(raw measures)", rm.get("input_files"), len(disk)); mm(src, "input_bytes(raw measures)", rm.get("input_bytes"), disk_bytes)
        mm(src, "raw_entries", rm.get("raw_entries"), len(rs)); mm(src, "raw_bytes", rm.get("raw_bytes"), sum(r["size"] for r in rs))
        # raw exclude_reason
        rex = Counter(r["triage"]["exclude_reason"] for r in rs if r["triage"]["exclude_reason"])
        o["raw_exclude_reason"] = dict(rex)
        mm(src, "raw_exclude_reason_counts", rm.get("raw_exclude_reason_counts"), dict(rex))
        bad = {k: v for k, v in rex.items() if k not in RAW_EXCL_OK}
        if bad: LEAK.append(dict(source=src, what="허용 밖 raw exclude_reason", n=sum(bad.values()), detail=bad))
        nc_rows = {r["path"] for r in rs if r["triage"]["exclude_reason"] == "noncurrent_version"}
        if src == "admrul":
            want = hist_files if mode == "register_only" else set()
            o["noncurrent_rows"] = len(nc_rows); o["noncurrent_baseline"] = len(want)
            o["noncurrent_rows_minus_baseline"] = sorted(nc_rows - want)[:20]; o["noncurrent_baseline_minus_rows"] = sorted(want - nc_rows)[:20]
            if nc_rows != want: LEAK.append(dict(source=src, what="noncurrent_version 행 집합 ≠ 원천 현행여부 N 집합", rows_minus_base=len(nc_rows - want), base_minus_rows=len(want - nc_rows)))
            mm(src, "records_history_excluded(text measures)", tm.get("records_history_excluded"), len(hist) if mode == "register_only" else 0)
            if mode != "register_only": LEAK.append(dict(source=src, what=f"history_versions = {mode!r}(D2-0058 ③ 은 register_only)"))
            # 첨부 수지
            att = [r for r in rs if r["origin"]["subtype"] != "record"]
            apaths = {r.get("path_on_disk") or r["path"] for r in att}
            dfiles = set()
            for root, _, fs in os.walk(os.path.join(corpus, "lawcorpus/admrul/files")):
                for f in fs: dfiles.add(os.path.relpath(os.path.join(root, f), corpus))
            amiss = sorted(dfiles - apaths)
            UNEXP["admrul:① 첨부 디스크 파일 → raw 행 없음"] += len(amiss)
            ixmiss = []; ix_explained_missing = 0; listed = set(map(str, rm.get("attach_rows_missing_list") or []))
            listed_txt = json.dumps(rm.get("attach_rows_missing_list") or [], ensure_ascii=False)
            dirs_with_members = defaultdict(int)
            for p in apaths: dirs_with_members[os.path.dirname(p)] += 1
            for ln in open(os.path.join(corpus, "lawcorpus/admrul/files.jsonl"), encoding="utf-8"):
                x = json.loads(ln); rel = "lawcorpus/admrul/" + x["path"]; full = os.path.join(corpus, rel)
                if rel in apaths: continue
                stem_dir = os.path.splitext(rel)[0]
                if dirs_with_members.get(rel) or dirs_with_members.get(stem_dir):
                    continue  # 풀린 압축: 구성원이 행으로 있음
                if x.get("flSeq") and (x["flSeq"] in listed_txt or x["path"] in listed_txt):
                    ix_explained_missing += 1; continue
                ixmiss.append(x["path"])
            # 풀린 압축의 구성원은 하위 디렉터리에 있을 수 있음 → 접두 검사로 한 번 더 걸러냄
            if ixmiss:
                pre = sorted(apaths)
                import bisect
                def has_prefix(pfx):
                    i = bisect.bisect_left(pre, pfx); return i < len(pre) and pre[i].startswith(pfx)
                ixmiss = [p for p in ixmiss if not (has_prefix("lawcorpus/admrul/" + os.path.splitext(p)[0] + "/") or has_prefix("lawcorpus/admrul/" + p + "/"))]
            UNEXP["admrul:② 첨부 색인 행 → raw 행·압축 구성원·missing 목록 어디에도 없음"] += len(ixmiss)
            EXPL["admrul:첨부 색인 행인데 디스크에 없음(measures attach_rows_missing_list)"] += ix_explained_missing
            o["attach"] = dict(rows=len(att), disk_files=len(dfiles), disk_not_in_rows=amiss[:20], index_rows_unaccounted=ixmiss[:20],
                               index_rows_missing_listed=ix_explained_missing, rows_not_on_disk=len(apaths - dfiles))
            stub_b = {"lawcorpus/admrul/" + p for p in B1["행정규칙_첨부"]["disk_js_alert_stub_files"]}
            stub_o = {r["path"] for r in att if r["triage"]["exclude_reason"] == "response_stub"}
            junk_b = {"lawcorpus/admrul/" + p for p in B1["행정규칙_첨부"]["disk_junk_files(Thumbs.db/desktop.ini/~$)"]}
            junk_o = {r["path"] for r in att if r["triage"]["exclude_reason"] == "junk_file"}
            o["attach"].update(stub_eq_baseline=stub_b == stub_o, junk_eq_baseline=junk_b == junk_o)
            if stub_b != stub_o: LEAK.append(dict(source=src, what="response_stub 집합 ≠ 회차 1 기준선", diff=sorted(stub_b ^ stub_o)[:10]))
            if junk_b != junk_o: LEAK.append(dict(source=src, what="junk_file 집합 ≠ 회차 1 기준선", diff=sorted(junk_b ^ junk_o)[:10]))
            # 연혁 판에 딸린 첨부(정보) — 문서 없는 main id 를 가리킴
            o["attach_rows_pointing_history"] = sum(1 for r in att if any(t.split(":", 1)[1] in hist for t in r["attached_to"]))
        else:
            if nc_rows: LEAK.append(dict(source=src, what="admrul 밖에 noncurrent_version 행", n=len(nc_rows)))
            mm(src, "records_history_excluded(text measures)", tm.get("records_history_excluded"), None)
        # ---------- 문서 ----------
        res = pool.map(doc_scan, [(p, src) for p in C.shards(txt, "documents")])
        got = Counter(); hflag = 0; dex = Counter()
        for c, h, e in res: got.update(c); hflag += h; dex.update(e)
        gk = defaultdict(dict)
        for (k, kind), n in got.items(): gk[k][kind] = n
        short = Counter(); short_sample = []; sur = Counter(); sur_sample = []; hist_docs_present = 0; hist_docs_absent = Counter()
        for k, e in exp[src].items():
            g = gk.get(k, {})
            is_hist = src == "admrul" and k in hist and mode == "register_only"
            for kind, n in e.items():
                have = g.get(kind, 0)
                if is_hist:
                    hist_docs_absent[kind] += n
                    if have: hist_docs_present += have
                    continue
                if have < n:
                    short[kind] += n - have
                    if len(short_sample) < 15: short_sample.append((k, kind, n, have))
                elif have > n:
                    sur[kind] += have - n
                    if len(sur_sample) < 15: sur_sample.append((k, kind, n, have))
        unknown_keys = sorted(set(gk) - set(exp[src]))
        for kind, n in short.items(): UNEXP[f"{src}:③ 문서 없음({kind})"] += n
        for kind, n in hist_docs_absent.items(): EXPL[f"{src}:연혁 판 제외 문서({kind})"] += n
        if src == "admrul" and mode == "register_only": EXPL["admrul:연혁 판 제외 레코드"] += len(hist)
        if hist_docs_present: LEAK.append(dict(source=src, what="연혁 판 레코드가 문서로 나옴", n=hist_docs_present))
        if mode == "register_only" and hflag: LEAK.append(dict(source=src, what="register_only 인데 문서에 noncurrent_version flag", n=hflag))
        if unknown_keys: LEAK.append(dict(source=src, what="원천에 없는 키의 문서", n=len(unknown_keys), sample=unknown_keys[:5]))
        for kind, n in sur.items(): SURPLUS[f"{src}:{kind}"] += n
        bykind = Counter()
        for (k, kind), n in got.items(): bykind[kind] += n
        o["docs"] = dict(by_kind=dict(bykind), total=sum(bykind.values()), expected={kind: sum(e.get(kind, 0) for e in exp[src].values()) for kind in KINDS[src]},
                         history_docs_absent=dict(hist_docs_absent), shortage=dict(short), shortage_sample=short_sample, surplus=dict(sur), surplus_sample=sur_sample,
                         noncurrent_flag_docs=hflag, exclude_by_kind=dict(dex))
        mm(src, "documents", tm.get("documents"), sum(bykind.values())); mm(src, "documents_by_kind", tm.get("documents_by_kind"), dict(bykind))
        ex2 = Counter()
        for k, v in dex.items(): ex2[k.split("|")[1]] += v
        mm(src, "exclude_reason_counts", tm.get("exclude_reason_counts"), dict(ex2))
        nrec = len(exp[src])
        mm(src, "records_read", tm.get("records_read"), nrec)
        # 레코드 ↔ 문서 닫힘(ingest.md: main + 파싱 실패 + 스텁 + 연혁 판 = 읽은 레코드)
        mains = bykind.get(KINDS[src][0], 0)
        clos = mains + (tm.get("records_parse_error") or 0) + (tm.get("records_history_excluded") or 0)
        o["record_document_closure"] = dict(main=mains, parse_error=tm.get("records_parse_error"), history_excluded=tm.get("records_history_excluded"), records_read=tm.get("records_read"),
                                            holds=clos == tm.get("records_read"))
        if clos != tm.get("records_read"): MM.append(dict(source=src, what="record_document_closure(스텁은 raw 쪽; 레코드 스텁 0 기준)", measure=tm.get("records_read"), mine=clos))
        R["sources"][src] = o
    R["unexplained_decrease"] = sum(UNEXP.values()); R["unexplained_by"] = {k: v for k, v in UNEXP.items()}
    R["explained"] = dict(EXPL); R["measure_mismatch"] = MM; R["leaks"] = LEAK; R["surplus"] = dict(SURPLUS)
    R["baseline_history_records"] = len(hist)
    json.dump(R, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)
    print("── 수지 대사 ──")
    for src, o in R["sources"].items():
        print(f"{src:9s} | 입력 {o['input']['disk_files']}파일 {o['input']['disk_bytes']}B | raw 레코드 행 {o['input']['record_rows']} | 문서 {o['docs']['total']} {o['docs']['by_kind']} | 기대 {o['docs']['expected']} | 연혁 제외 {o['docs']['history_docs_absent']}")
    print("설명된 감소:", json.dumps(R["explained"], ensure_ascii=False))
    print("설명되지 않는 감소 내역:", json.dumps({k: v for k, v in UNEXP.items() if v}, ensure_ascii=False))
    print("measure 불일치:", len(MM), json.dumps(MM, ensure_ascii=False)[:1500])
    print("새는 것/어긋남:", len(LEAK), json.dumps(LEAK, ensure_ascii=False)[:1500])
    print("기대보다 많은 문서:", json.dumps(R["surplus"], ensure_ascii=False))
    print(f"UNEXPLAINED_DECREASE={R['unexplained_decrease']}")


if __name__ == "__main__":
    main()
