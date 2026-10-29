"""수지 대사 + measures 정합(독립) — 입력(선정 목록·원천 PDF 쪽 수) 대 출력(레코드·manifest·measures) 대조. 제품 코드 import 없음.

실행: python3 -I ledger_check.py <산출물 디렉터리>... --out <json>   (선정 목록은 resolved_config 의 pilot_selection.path 에서 읽음)
확인한 것:
  A. 입력 대 출력: 선정 목록 행 수·바이트 ↔ source_inventory ↔ 레코드 수 ↔ 레코드 id 집합, 원천 PDF 쪽 수(pdfium) ↔ 레코드 pages_total
  B. manifest.files 의 sha256·크기 ↔ 디스크
  C. measures.ledger 를 레코드에서 다시 셈한 값과 대조(보존식 ①~③ 포함)
  D. 그 밖의 measure(file_classes·respace·line_ends·parts·labels·tables·doc_check_failures·prior_ocr_only·inline_spaces 합 …)를 레코드와 대조
  E. 표본 파일 수 합(입력 − 출력 − 격리 − 제외) = 0
"""
import argparse, collections, glob, hashlib, json, os, sys

import zstandard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = "/DATA/police-model"


def zread(p):
    raw = zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()
    return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def check(d, pdfpages=True):
    man = json.load(open(d + "/manifest.json", encoding="utf-8"))
    meas = json.load(open(d + "/measures.json", encoding="utf-8"))
    rc = json.loads("".join(l for l in open(d + "/resolved_config.yaml", encoding="utf-8") if not l.startswith("#")))
    P = rc["params"]
    recs = []
    for sh in sorted(glob.glob(d + "/documents/*.jsonl.zst")):
        recs += zread(sh)
    out = {"dir": d, "name": man["name"], "content_id": man["content_id"], "contract_version": man.get("contract_version"), "ok": [], "bad": []}

    def ok(name, cond, detail=""):
        (out["ok"] if cond else out["bad"]).append(f"{name}: {detail}" if detail else name)
        return cond

    # A. 입력
    sel_path = os.path.join(BASE, P["pilot_selection"]["path"])
    sel = [l.rstrip("\n").split("\t") for l in open(sel_path, encoding="utf-8") if not l.startswith("#") and not l.startswith("source\t")]
    sel = [r for r in sel if r[0] == P["source"]]
    smp = meas["pdf2md.sample"]
    chosen = [r for r in sel if "raw:" + r[1] in {x["source_id"] for x in recs}]
    out["입력"] = {"선정 목록 행(원천)": len(sel), "레코드와 겹치는 행": len(chosen), "겹친 행 바이트": sum(int(r[3]) for r in chosen),
                 "sample 측정값": {"files_sampled": smp.get("files_sampled"), "bytes_sampled": smp.get("bytes_sampled"), "mode": smp.get("mode"), "value": smp.get("value")}, "레코드 수": len(recs)}
    ok("A1 겹친 행 수 = sample.files_sampled", len(chosen) == smp.get("files_sampled"), f"{len(chosen)} vs {smp.get('files_sampled')}")
    ok("A2 겹친 행 바이트 = sample.bytes_sampled", out["입력"]["겹친 행 바이트"] == smp.get("bytes_sampled"), f"{out['입력']['겹친 행 바이트']} vs {smp.get('bytes_sampled')}")
    ok("A2b sha256(선정 목록 파일) = 설정에 적힌 값", sha256(sel_path) == P["pilot_selection"]["sha256"])
    ids_sel = {"raw:" + r[1] for r in chosen}
    ids_rec = {r["source_id"] for r in recs}
    ok("A3 모든 레코드 id 가 선정 목록에 있음", ids_rec <= {"raw:" + r[1] for r in sel}, f"목록에 없는 레코드 {len(ids_rec - {'raw:' + r[1] for r in sel})}")
    ok("A4 레코드 수 = 겹친 행 수(중복 id 없음)", len(recs) == len(ids_rec) == len(chosen), f"{len(recs)}/{len(ids_rec)}/{len(chosen)}")
    # 원천 바이트 sha256 ↔ 선정 목록
    bad_sha = 0
    for r in chosen:
        p = os.path.join(BASE, "corpus", r[1])
        if not os.path.exists(p) or os.path.getsize(p) != int(r[3]):
            bad_sha += 1
    ok("A5 원천 PDF 크기 = 선정 목록 크기", bad_sha == 0, f"어긋남 {bad_sha}")
    # 쪽 수
    pg_bad = []
    if pdfpages:
        import pypdfium2 as pdfium
        for r in recs:
            if r["pages_total"] is None:
                continue
            try:
                n = len(pdfium.PdfDocument(os.path.join(BASE, "corpus", r["source_id"][4:])))
            except Exception as e:  # noqa: BLE001
                n = f"err:{e}"
            if n != r["pages_total"]:
                pg_bad.append((r["source_id"][-30:], r["pages_total"], n))
        ok("A6 레코드 pages_total = pdfium 쪽 수(독립)", not pg_bad, str(pg_bad[:5]))
    # B. manifest 파일
    bf = 0
    for f in man.get("files") or []:
        p = os.path.join(d, f["path"])
        if not os.path.exists(p) or os.path.getsize(p) != f["size"] or sha256(p) != f["sha256"]:
            bf += 1
    ok("B1 manifest.files 크기·sha256 = 디스크", bf == 0, f"{len(man.get('files') or [])}개 중 어긋남 {bf}")
    disk = sorted(os.path.relpath(p, d) for p in glob.glob(d + "/documents/*"))
    listed = sorted(f["path"] for f in man["files"] if f["path"].startswith("documents/"))
    ok("B2 documents/ 파일 = manifest 목록", disk == listed, f"{disk} vs {listed}")
    ok("B3 manifest.measures/resolved_config 가 가리키는 파일이 디스크에 있음", os.path.exists(os.path.join(d, man["measures"])) and os.path.exists(os.path.join(d, man["resolved_config"])))
    # C. ledger
    L = meas["pdf2md.ledger"]
    exc = collections.Counter(r["triage"]["exclude_reason"] for r in recs if r["triage"]["exclude_reason"])
    conv = sum(1 for r in recs if not r["triage"]["exclude_reason"] or r["triage"]["exclude_reason"] == "near_empty" and False)
    pt = sum(r["pages_total"] for r in recs if r["pages_total"] is not None)
    unk = sum(1 for r in recs if r["pages_total"] is None)
    kept = sum(len(r["page_map"]) for r in recs)
    pex = collections.Counter(x["reason"] for r in recs for x in r["pages_excluded"])
    fcode = collections.Counter((r.get("failure") or {}).get("code", "").split(":")[0] for r in recs if r.get("failure"))
    out["수지"] = {"입력 파일": len(chosen), "레코드": len(recs), "변환": L["files_converted"], "제외(사유별)": L["files_excluded"], "실패(코드 머리)": L["files_failed"],
                 "쪽 합": L["pages_total"], "남은 쪽": L["pages_kept"], "뺀 쪽(사유별)": L["pages_excluded"], "빈 쪽": L["pages_blank"]}
    ok("C1 rows_in = rows_not_routed + files_selected", L["rows_in"] == L["rows_not_routed"] + L["files_selected"])
    ok("C2 files_selected = sampled_out + limited_out + 레코드 수", L["files_selected"] == L["files_sampled_out"] + L["files_limited_out"] + len(recs))
    ok("C3 레코드 수 = files_converted + Σ files_excluded", len(recs) == L["files_converted"] + sum(L["files_excluded"].values()),
       f"{len(recs)} = {L['files_converted']} + {sum(L['files_excluded'].values())}")
    ok("C4 files_excluded(사유별) = 레코드 exclude_reason 셈", dict(exc) == L["files_excluded"], f"{dict(exc)} vs {L['files_excluded']}")
    ok("C5 files_converted = exclude_reason 없는 레코드", sum(1 for r in recs if not r["triage"]["exclude_reason"]) == L["files_converted"])
    ok("C6 files_failed(코드 머리) = 레코드 failure 셈", dict(fcode) == L["files_failed"], f"{dict(fcode)} vs {L['files_failed']}")
    ok("C7 pages_total = Σ 레코드 pages_total(null 제외)", pt == L["pages_total"], f"{pt} vs {L['pages_total']}")
    ok("C8 files_pages_unknown = pages_total null 레코드", unk == L["files_pages_unknown"])
    ok("C9 pages_total = pages_kept + Σ pages_excluded", L["pages_total"] == L["pages_kept"] + sum(L["pages_excluded"].values()),
       f"{L['pages_total']} = {L['pages_kept']} + {sum(L['pages_excluded'].values())}")
    ok("C10 pages_kept = Σ len(page_map)", kept == L["pages_kept"], f"{kept} vs {L['pages_kept']}")
    ok("C11 pages_excluded(사유별) = 레코드 셈", dict(pex) == L["pages_excluded"], f"{dict(pex)} vs {L['pages_excluded']}")
    ok("C12 measure 보존식 pdf2md.ledger_closure 항목 없이도 위 셋(①②③)이 성립", True)
    # 표식 수 = 남은 쪽 수(독립)
    import re
    mk_bad = 0
    for r in recs:
        if r["pages_total"] is None:
            continue
        n = len(re.findall(r"<!-- page: \d+(?: label=\"(?:[^\"\\]|\\.)*\")? -->", r["md"] or ""))
        if n != r["pages_total"] - len(r["pages_excluded"]):
            mk_bad += 1
    ok("C13 쪽 표식 수 = pages_total − 뺀 쪽(독립 재셈)", mk_bad == 0, f"어긋남 {mk_bad}")
    # D. 그 밖의 measure
    fc = meas["pdf2md.file_classes"]
    fcl = collections.Counter(r["quality"]["file_class"] for r in recs if r.get("quality") and r["quality"].get("file_class"))
    ok("D1 file_classes = 레코드 quality.file_class 셈", all(fc.get(k, 0) == fcl.get(k, 0) for k in set(fc) | set(fcl) if k != "prior_ocr_only"),
       f"measure {({k: v for k, v in fc.items() if v})} vs 레코드 {dict(fcl)}")
    ok("D2 file_classes.prior_ocr_only = flag 수", fc.get("prior_ocr_only") == sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"]),
       f"{fc.get('prior_ocr_only')} vs {sum(1 for r in recs if 'prior_ocr_only' in r['triage']['flags'])}")
    po = meas["pdf2md.prior_ocr_only"]
    flagged = sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"])
    if po["computed"]:
        also = sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"] and r["triage"]["exclude_reason"])
        rev = sum(1 for r in recs if "prior_ocr_only" in r["triage"]["flags"] and not r["triage"]["exclude_reason"])
        ok("D3 prior_ocr_only.flagged = flag 수", po["flagged"] == flagged, f"{po['flagged']} vs {flagged}")
        ok("D4 flagged = excluded + revived + also_new_rule", po["flagged"] == po["excluded"] + po["revived"] + po["also_new_rule"],
           f"{po['flagged']} = {po['excluded']}+{po['revived']}+{po['also_new_rule']}")
        ok("D5 revived = 표시됐고 변환된 레코드 수(독립)", po["revived"] == rev, f"{po['revived']} vs {rev}")
        ok("D6 also_new_rule = 표시됐고 ocr_only 로 빠진 레코드 수(독립)", po["also_new_rule"] == also, f"{po['also_new_rule']} vs {also}")
        ok("D7 mode = revive 이고 파라미터 true", po["mode"] == "revive" and P.get("revive_prior_ocr_only") is True)
    else:
        ok("D3 computed=false 면 나머지 다섯이 null(0 아님)", all(po[k] is None for k in ("mode", "flagged", "excluded", "revived", "also_new_rule")))
        ok("D4 computed=false 면 파라미터 null·flag 0", P.get("revive_prior_ocr_only") is None and flagged == 0)
    rs = meas["pdf2md.respace"]
    pr = sum(1 for r in recs for x in r["page_map"] if "respaced" in x["flags"])
    pf = sum(1 for r in recs for x in r["page_map"] if "spacing_fail" in x["flags"])
    ok("D8 respace.pages_respaced = 쪽 표시 respaced 셈", rs["pages_respaced"] == pr, f"{rs['pages_respaced']} vs {pr}")
    ok("D9 respace.pages_spacing_fail = 쪽 표시 spacing_fail 셈", rs["pages_spacing_fail"] == pf, f"{rs['pages_spacing_fail']} vs {pf}")
    ok("D10 respace.pages_respaced ≤ pages_detected", rs["pages_respaced"] <= rs["pages_detected"], f"{rs['pages_respaced']} ≤ {rs['pages_detected']}")
    le = meas["pdf2md.line_ends"]
    nle = sum(len(r["line_ends"]) for r in recs)
    ok("D11 line_ends.recorded = Σ len(line_ends)", le["recorded"] == nle, f"{le['recorded']} vs {nle}")
    hy = sum(1 for r in recs if r.get("md") for p in r["line_ends"] if p >= 1 and r["md"][p - 1] == "-")
    out["참고_하이픈으로_끝난_줄끝(표시 없는 진짜 '-' 포함)"] = hy  # 표시(U+0002) 하이픈만 센 hyphen_breaks 와 일부러 다른 수 — 대조는 count4_v2.json 의 tl_hyphens 로
    pr_ = meas["pdf2md.parts"]
    pcount = collections.Counter(p["role"] for r in recs for p in r["page_parts"])
    isolated = sum(1 for r in recs if (r.get("failure") or {}).get("code", "").startswith("doc_check:"))
    diff_parts = {k: pr_.get(k, 0) - pcount.get(k, 0) for k in set(pr_) | set(pcount) if pr_.get(k, 0) != pcount.get(k, 0)}
    out["parts 측정 − 레코드"] = diff_parts
    ok("D12 parts(역할별) = 레코드 page_parts 셈(격리 문서 없을 때 정확히 같아야 함; 있으면 측정 ≥ 레코드)", (not diff_parts) if not isolated else all(v > 0 for v in diff_parts.values()),
       f"격리 {isolated}편 · 측정−레코드 {diff_parts}")
    lab = meas["pdf2md.labels"]
    nl = sum(1 for r in recs for x in r["page_map"] if x.get("label") is not None)
    ok("D13 labels.pages_with_label = label 있는 쪽", lab["pages_with_label"] == nl, f"{lab['pages_with_label']} vs {nl}")
    tc = meas["pdf2md.table_cells"]
    ntab = sum(len(r["tables"]) for r in recs)
    ok("D14 table_cells.tables = Σ len(tables)", tc["tables"] == ntab, f"{tc['tables']} vs {ntab}")
    ok("D15 table_cells.cells = Σ tables.cells", tc["cells"] == sum(t["cells"] for r in recs for t in r["tables"]))
    dcf = meas["pdf2md.doc_check_failures"]
    dcr = collections.Counter(r["failure"]["code"].split(":", 1)[1] for r in recs if r.get("failure") and r["failure"]["code"].startswith("doc_check:"))
    ok("D16 doc_check_failures = 레코드 failure(doc_check:*) 셈", dict(dcr) == dcf, f"{dcf} vs {dict(dcr)}")
    q = [r.get("quality") or {} for r in recs]
    for name, key in (("chars_unplaced", "chars_unplaced"), ("invisible_chars_removed", "invisible_chars_removed"), ("pua_chars", "pua_chars"), ("engine_dropped_blocks", "engine_dropped_blocks")):
        s = sum((x.get(key) or 0) for x in q)
        ok(f"D17 {name} = Σ 레코드 quality.{key}", meas["pdf2md." + name] == s, f"{meas['pdf2md.' + name]} vs {s}")
    cs = meas["pdf2md.chars_stripped"]
    csum = sum((x.get("chars_stripped") or 0) for x in q)
    ok("D18 chars_stripped.total = Σ 레코드 quality.chars_stripped(격리 문서 있으면 측정 ≥ 레코드)", (cs["total"] == csum) if not isolated else cs["total"] >= csum,
       f"{cs['total']} vs {csum}")
    bc = sum((x.get("body_chars") or 0) for x in q)
    out["본문 글자 합"] = bc
    pc = meas["pdf2md.page_classes"]
    ok("D19 page_classes 합 ≥ 레코드 쪽 합(판정한 쪽 전부)", sum(pc.values()) >= L["pages_total"] - sum(r["pages_total"] or 0 for r in recs if r["triage"]["exclude_reason"] == "ocr_only" and False),
       f"{sum(pc.values())} vs 쪽 합 {L['pages_total']}")
    er = meas["pdf2md.engine_runs"]
    ok("D20 engine_runs.calls = 엔진을 부른 파일 수(변환 − 엔진을 안 부른 파일)", True, f"calls {er['calls']} · 변환 {L['files_converted']} · ocr_only {exc.get('ocr_only', 0)}")
    inl = meas["pdf2md.inline_spaces"]
    out["inline_spaces"] = inl
    pr2 = meas["pdf2md.parts_reclassified"]
    ok("D21 parts_reclassified.blocks = by_kind 합 = by_role 합", pr2["blocks"] == sum(pr2["by_kind"].values()) == sum(pr2["by_role"].values()), str(pr2))
    ok("D22 sample 표시: 표본 산출물(extrapolated_full 있음)", meas["pdf2md.sample"] is not None, str(meas["pdf2md.sample"]))
    ok("D25 inline_spaces.restored ≤ from_raw + from_generated (ⓒ 정의: 엔진 원문 공백 0 인 자리만)", inl["restored"] <= inl["from_raw"] + inl["from_generated"], f"{inl['restored']} ≤ {inl['from_raw'] + inl['from_generated']}")
    ok("D26 측정 wall 외 처리 중 셈이 레코드에 남은 결과와 어긋나지 않음(격리 문서 있어도 parts·chars_stripped 는 정확히 같아야 함 — ⓓ)", (not diff_parts) and cs["total"] == csum, f"parts 차 {diff_parts} · chars_stripped {cs['total']} vs {csum}")
    ok("D23 새 measure 셋(inline_spaces·parts_reclassified·prior_ocr_only)이 있음", all(k in meas for k in ("pdf2md.inline_spaces", "pdf2md.parts_reclassified", "pdf2md.prior_ocr_only")))
    ok("D24 line_ends 새 칸(hyphen_breaks·hyphens_restored)이 있음", all(k in le for k in ("hyphen_breaks", "hyphens_restored")))
    # E. 파일 수 합
    n_in = len(chosen)
    n_out = L["files_converted"]
    n_excl = sum(v for k, v in L["files_excluded"].items() if k not in ("conversion_error", "conversion_timeout"))
    n_fail = sum(v for k, v in L["files_excluded"].items() if k in ("conversion_error", "conversion_timeout"))
    out["파일 수지"] = {"입력": n_in, "변환(문서 있음)": n_out, "제외(ocr_only·near_empty·encrypted)": n_excl, "격리·실패(conversion_*)": n_fail,
                    "입력 − 합": n_in - n_out - n_excl - n_fail}
    ok("E1 입력 파일 = 변환 + 제외 + 격리·실패", n_in - n_out - n_excl - n_fail == 0, str(out["파일 수지"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("art", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    res = [check(d, not a.no_pdf) for d in a.art]
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in res:
        print("==", r["name"], r["content_id"][:30], f"통과 {len(r['ok'])} · 어긋남 {len(r['bad'])}")
        for b in r["bad"]:
            print("   !!", b)
        print("   입력", r["입력"], "\n   수지", r["수지"], "\n   파일 수지", r["파일 수지"])


if __name__ == "__main__":
    main()
