"""pdf2md 원천 기준선 3단계: census(PyMuPDF) 대 pdfium 대조 + 파일럿 정답지.
실행: python3 -I s03_compare.py   (census_rules 를 경로로 읽음 — 판정 규칙·문턱은 census 와 같음)
판정 변형(pdfium 쪽 지표 → census_rules.page_class):
  pf      = 이 회차 본판: form 안 객체를 쪽 좌표로 옮긴 상자, 보이지 않음 = 렌더 모드 3+7, 내용 스트림 바이트 없음(cb=-1)
  pf_raw  = test-engineer 원형 그대로: 상자 안 옮김, 모드 3 만
  pf_seg  = pf + 글자 < 30 쪽에서 경로 조각 수 seg ≥ SEG_V 면 V(내용 스트림 바이트 대용 후보 — §3.2.2)
  pf_fffe = pf + U+FFFE 를 공백 글리프(c01)로 셈(pdfium 이 U+0001~0003 을 U+FFFE 로 냄)
  pf_fix  = pf_fffe + pf_seg — 이식 추천안(정답지 기준)
  pf_ctl  = pf_fix + C0 제어문자 \x04~\x1f 도 공백 글리프로 셈(시험안)
  pf_opq  = pf_fix + 묻힘은 투명도 없는 큰 그림만(bur_opq) — 시험안: 워터마크 1편은 고치나 census O 쪽 102 를 T 로 돌려 기각
  (2차 스캔부터 모든 변형의 글자는 자르기 상자 안만, 상자는 자르기 상자 원점 — s02 머리 주석. 1차 결과는 compare_summary_r1.json)
census 쪽 분류는 scan_raw.jsonl 의 쪽 지표를 같은 규칙으로 다시 계산(census_files 의 판정과 일치하는지 먼저 확인).
출력(work/…/): compare_files.jsonl, compare_summary.json, mismatch_files.tsv, pilot_truth.jsonl
pilot_truth.jsonl 한 줄 = 한 파일: pilot(파일럿 예측 층 — 경로 sha256 순 앞 N, KCI 는 전체·선별 범위 두 기준), expect(pdf2md 계약 §2.2.1·§3.2 대로
  file_class·exclude_reason·failure_code·pages_total·pages_kept·pages_excluded[{page,reason}]·사유별 수·남는 빈 쪽·남는 기호 글꼴 쪽·남는 쪽 중 띄어쓰기 의심 쪽(pdfium 글자 기준)),
  expect_if_prior_ocr_only_rule(옛 OCR 표지 — census prior_fix=ocr 인 KCI), expect_if_no_fffe_seg_fix(이식 보정 없을 때), census_expect(PyMuPDF 기준), engines_agree_file, pages_engine_disagree
"""
import json, os, collections, importlib.util, sys
CEN = "/DATA/police-model/work/research/2026-10-23_pdf_census"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
spec = importlib.util.spec_from_file_location("census_rules", "/DATA/police-model/scripts/research/2026-10-23_pdf_census/census_rules.py")
rules = importlib.util.module_from_spec(spec); spec.loader.exec_module(rules)
TH = rules.TH
SEG_V = int(os.environ.get("SEG_V", "15000"))   # 5k/10k/15k/25k 중 census 쪽 일치 최대(s03 실행 2026-10-23)
MAIN = "pf_fix"   # 정답지·층별 일치에 쓰는 변형
REASON = {"I": "scan_image", "O": "ocr_layer", "V": "vector_only", "G": "garbled", "E": "page_error"}

cen = {}
for l in open(os.path.join(CEN, "census_files.jsonl"), encoding="utf-8"):
    r = json.loads(l); cen[r["path"]] = r
sample = {json.loads(l)["path"]: json.loads(l) for l in open(os.path.join(OUT, "sample.jsonl"), encoding="utf-8")}
raw = {}
for l in open(os.path.join(CEN, "scan_raw.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    if r["path"] in sample: raw[r["path"]] = r
BY = {json.loads(l)["path"]: json.loads(l) for l in open(os.path.join(OUT, "bytes.jsonl"), encoding="utf-8")}
# 옛 OCR 표지(2026-10-15 선별) — s07 산출이 있으면 씀. 정답 = 그때 quality.parquet 의 qflags(scanned|garbled) — prior_fix 는
# INCLUDE-AFTER-FIX 에만 적혀 EXCLUDE 파일의 표지를 잃으므로 쓰지 않음(2026-10-23 조율자 확인 요청 ③ 으로 고침).
def _lj(name):
    f = os.path.join(OUT, name)
    return {json.loads(l)["path"]: json.loads(l) for l in open(f, encoding="utf-8")} if os.path.exists(f) else {}
LQ, LPM, LPF = _lj("legacy_qflags.jsonl"), _lj("legacy_pymupdf.jsonl"), _lj("legacy_pdfium.jsonl")
LEG_GARB, LEG_CPP, LEG_LOW = 0.03, 200, 0.5   # triage.py LEGACY_* 와 같은 값(그때 s1_scan/s3_quality)


def classify(rows, mode):
    cls = [rules.page_class(m, mode) for m in rows]
    st = rules.file_text_stats(rows, mode)
    v = rules.file_verdict(cls, TH, st)
    if v == "garbled" and rules.file_verdict(cls, TH) != "garbled":
        v = "hangul_missing"   # pdf2md §3.2.3 이름(census 의 garbled_kind=hangul_dropped)
    return cls, v, st


def pf_rows(p, variant):
    keys = list(p.keys()); n = len(p["c"])
    out = []
    for i in range(n):
        m = {k: p[k][i] for k in keys}
        m["cb"] = -1
        if variant in ("pf_fix", "pf_fffe", "pf_opq"):   # pdfium 은 U+0001~0003(공백 글리프)을 U+FFFE 로 냄 — census 의 c01 과 같은 것으로 셈
            m["c01"] += m["ufffe"]; m["oth"] -= m["ufffe"]
        if variant in ("pf_fffe", "pf_fix", "pf_opq"):
            pass
        if variant == "pf_ctl":   # 시험안: pdfium 의 C0 제어문자(\x04~\x1f)도 공백 글리프로(manual252 의 \x07 = 공백)
            m["c01"] += m["ufffe"] + m["ctl"]; m["oth"] -= m["ufffe"]; m["ctl"] = 0
        if variant == "pf_opq" and "bur_opq" in m:   # 투명도 있는 큰 그림(워터마크)은 글자를 묻지 않음
            m["bur"] = m["bur_opq"]
        if variant == "pf_raw":
            m["cov"], m["ima"], m["bur"], m["inv"] = m["cov_raw"], m["ima_raw"], m["bur_raw"], m["inv3"]
        out.append(m)
    return out


def verdict_from_cls_seg(rows, mode):
    cls, v, st = classify(rows, mode)
    cls2 = [("V" if c == "B" and m["c"] < TH["MIN_CHARS"] and m.get("seg", 0) >= SEG_V else c) for c, m in zip(cls, rows)]
    v2 = rules.file_verdict(cls2, TH, st)
    if v2 == "garbled" and rules.file_verdict(cls2, TH) != "garbled": v2 = "hangul_missing"
    return cls2, v2


res = []
for l in open(os.path.join(OUT, "pdfium_raw.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    c = cen[r["path"]]; mode = c["script_mode"]
    o = {"path": r["path"], "source": r["source"], "strata": sample[r["path"]]["strata"], "mode": mode,
         "census_status": c["status"], "census_pages": c.get("pages"), "census_verdict": c["verdict"],
         "pf_status": r["status"], "pf_pages": r.get("pages"), "pf_err": r.get("pdfium_err"), "pf_error": r.get("error"),
         "pf_secs": r.get("secs"), "pf_security_rev": r.get("security_rev"), "prior_fix": c.get("prior_fix"), "in_scope": c.get("in_scope")}
    cr = raw.get(r["path"])
    if cr and cr.get("status") == "ok":
        ccls, cv, _ = classify(rules.page_rows(cr["p"]), mode)
        o["census_cls"] = "".join(ccls); o["census_verdict_re"] = cv
        o["census_ej"] = [round(a / b, 2) if b >= 30 else None for a, b in zip(cr["p"]["ejl"], cr["p"]["ejn"])]
    if r["status"] == "ok" and r.get("pages"):
        for var in ("pf", "pf_raw", "pf_fffe"):
            cls, v, st = classify(pf_rows(r["p"], var), mode)
            o[var + "_cls"] = "".join(cls); o[var + "_verdict"] = v
            if var == "pf": o["pf_stats"] = {k: (round(x, 4) if isinstance(x, float) else x) for k, x in st.items()}
        cls2, v2 = verdict_from_cls_seg(pf_rows(r["p"], "pf"), mode)
        o["pf_seg_cls"] = "".join(cls2); o["pf_seg_verdict"] = v2
        for var in ("pf_fix", "pf_opq", "pf_ctl"):
            cls3, v3 = verdict_from_cls_seg(pf_rows(r["p"], var), mode)
            o[var + "_cls"] = "".join(cls3); o[var + "_verdict"] = v3
        p = r["p"]
        o["pf_ej"] = [round(a / b, 2) if b >= 30 else None for a, b in zip(p["ejl"], p["ejn"])]
        o["pf_col2"] = p["col2"]; o["pf_c"] = p["c"]; o["pf_seg"] = p["seg"]; o["pf_rot"] = p["rot"]
        o["pf_ufffe"] = sum(p["ufffe"]); o["pf_x02"] = sum(p["x02"]); o["pf_inv7"] = sum(p["inv7"])
        o["pf_page_err_msgs"] = r.get("page_err_msgs")
        k = min(400, len(p["c"])); ns = sum(p["c"][:k]); npg = max(len(p["c"]), 1)
        o["leg_pf"] = {"garb": round((sum(p["ffd"][:k]) + sum(p["pua"][:k]) + 5 * sum(p["cid"][:k])) / (ns + 1), 4),
                       "cpp": round(ns / npg, 1), "low_share": round(sum(1 for a, b in zip(p["c"][:k], p["ws"][:k]) if a + b < 200) / npg, 3)}
        if cr and cr.get("status") == "ok":
            o["census_c"] = cr["p"]["c"]
    res.append(o)

# census 재계산이 census_files 판정과 같은가(같아야 대조가 뜻이 있음)
recheck = collections.Counter()
for o in res:
    if "census_verdict_re" in o:
        cvr = "garbled" if o["census_verdict_re"] == "hangul_missing" else o["census_verdict_re"]
        recheck[cvr == o["census_verdict"]] += 1


def fmap(v):   # census 판정 → pdf2md 이름
    return v


def census_v(o):
    if o["census_status"] != "ok": return "broken"
    return o.get("census_verdict_re", o["census_verdict"])


def pf_v(o, var=MAIN):
    if o["pf_status"] != "ok" or not o.get("pf_pages"): return "broken"
    return o[var + "_verdict"]


GROUP = lambda o: "kci" if o["source"] == "kci" else ("manual" if o["source"] == "police_manual" else "textbook")
S = {"files": len(res), "census_recheck_same_verdict": dict(recheck), "seg_v": SEG_V}
for grp in ("kci", "manual", "textbook", "all"):
    R_ = [o for o in res if grp == "all" or GROUP(o) == grp]
    d = {"files": len(R_)}
    both = [o for o in R_ if o["census_pages"] is not None and o["pf_pages"] is not None]
    d["pagecount_compared"] = len(both); d["pagecount_equal"] = sum(o["census_pages"] == o["pf_pages"] for o in both)
    d["pagecount_open_differs"] = sum((o["census_pages"] is None) != (o["pf_pages"] is None) for o in R_)
    for var in ("pf", "pf_raw", "pf_seg", "pf_fffe", "pf_fix", "pf_opq", "pf_ctl"):
        fc = collections.Counter((census_v(o), pf_v(o, var)) for o in R_)
        pc = collections.Counter(); npg = 0
        for o in R_:
            a, b = o.get("census_cls"), o.get(var + "_cls")
            if a and b and len(a) == len(b):
                npg += len(a); pc.update(zip(a, b))
        d[var] = {"file_confusion": {f"{a}->{b}": n for (a, b), n in sorted(fc.items())},
                  "file_agree": sum(n for (a, b), n in fc.items() if a == b),
                  "pages": npg, "page_agree": sum(n for (a, b), n in pc.items() if a == b),
                  "page_confusion": {f"{a}->{b}": n for (a, b), n in sorted(pc.items())}}
    S[grp] = d

# 층별 파일 판정 일치(pf)
st_ag = collections.defaultdict(collections.Counter)
for o in res:
    for s in o["strata"]:
        st_ag[s][census_v(o) == pf_v(o)] += 1
S["by_stratum_file_agree_" + MAIN] = {s: {"agree": c[True], "differ": c[False]} for s, c in sorted(st_ag.items())}

# 2단 의심·띄어쓰기 의심
col = collections.Counter(); spc = collections.Counter(); ejd = []
for o in res:
    if "pf_col2" not in o: continue
    tc = [x for x in o["pf_col2"] if x >= 0]
    is2 = len(tc) >= 3 and sum(tc) / len(tc) >= 0.5
    col[(is2, census_v(o) == pf_v(o))] += 1
    a, b = o.get("census_ej"), o.get("pf_ej")
    if a and b and len(a) == len(b):
        for x, y in zip(a, b):
            if x is None or y is None: continue
            spc[(x > 4.5, y > 4.5)] += 1; ejd.append(y - x)
ejd.sort()
S["col2_files"] = {f"col2={a},agree={b}": n for (a, b), n in sorted(col.items())}
S["spacing_pages_census_vs_pf"] = {f"census>{4.5}={a},pf>{4.5}={b}": n for (a, b), n in sorted(spc.items())}
if ejd:
    S["eojeol_mean_diff_pf_minus_census"] = {"n": len(ejd), "p01": ejd[len(ejd) // 100], "p50": ejd[len(ejd) // 2], "p99": ejd[len(ejd) * 99 // 100]}

json.dump(S, open(os.path.join(OUT, "compare_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "compare_files.jsonl"), "w", encoding="utf-8") as f:
    for o in res: f.write(json.dumps(o, ensure_ascii=False) + "\n")
with open(os.path.join(OUT, "mismatch_files.tsv"), "w", encoding="utf-8") as f:
    f.write("path\tsource\tcensus_pages\tpf_pages\tcensus_verdict\tpf_verdict\tpages_differ\tdiffer_detail(쪽:census>pf)\n")
    for o in res:
        a, b = o.get("census_cls") or "", o.get(MAIN + "_cls") or ""
        diff = [f"{i+1}:{x}>{y}" for i, (x, y) in enumerate(zip(a, b)) if x != y]
        if census_v(o) != pf_v(o) or o["census_pages"] != o["pf_pages"] or diff:
            f.write(f"{o['path']}\t{o['source']}\t{o['census_pages']}\t{o['pf_pages']}\t{census_v(o)}\t{pf_v(o)}\t{len(diff)}\t{' '.join(diff[:30])}\n")

# ── 파일럿 정답지 ──
def expect(o, cls, v):
    """pdf2md 계약(docs/tools/pdf2md.md §2.2.1·§3.2) 대로 기대 레코드 값"""
    e = {"file_class": v, "exclude_reason": None, "failure_code": None, "pages_total": None, "pages_kept": None,
         "pages_excluded_by_reason": {}, "pages_excluded": [], "pages_blank_kept": 0}
    b = BY[o["path"]]
    if v == "broken":
        if b["size"] == 0: e.update(exclude_reason="conversion_error", failure_code="empty_file")
        elif not b["magic"]: e.update(exclude_reason="conversion_error", failure_code="not_pdf")
        elif b["encrypt_filter"] and b["encrypt_filter"] != ["Standard"]:
            e.update(exclude_reason="encrypted", failure_code="drm:" + b["encrypt_filter"][0])
        elif o["pf_status"] == "ok" and o["pf_pages"] == 0 or b["count0"]:
            e.update(exclude_reason="conversion_error", failure_code="zero_pages")
        else:
            e.update(exclude_reason="conversion_error", failure_code="open_failed")
        if o["pf_status"] == "ok": e["pages_total"] = o["pf_pages"]
        return e
    n = len(cls); e["pages_total"] = n
    ocr_only = v in ("scan_only", "garbled", "hangul_missing")
    ex = []
    for i, c in enumerate(cls):
        if c in REASON: ex.append({"page": i + 1, "reason": REASON[c]})
        elif ocr_only: ex.append({"page": i + 1, "reason": "ocr_only_file"})
    e["pages_excluded"] = ex
    e["pages_excluded_by_reason"] = dict(collections.Counter(x["reason"] for x in ex))
    e["pages_kept"] = n - len(ex)
    e["pages_blank_kept"] = 0 if ocr_only else cls.count("B")
    e["pages_pua_kept"] = 0 if ocr_only else cls.count("P")
    if ocr_only: e["exclude_reason"] = "ocr_only"
    elif v == "empty": e["exclude_reason"] = "near_empty"
    if not ocr_only and v != "empty" and "pf_ej" in o:
        kept = {i + 1 for i, c in enumerate(cls) if c not in REASON}
        e["pages_spacing_suspect"] = [i + 1 for i, x in enumerate(o["pf_ej"]) if x is not None and x > 4.5 and (i + 1) in kept]
    return e


with open(os.path.join(OUT, "pilot_truth.jsonl"), "w", encoding="utf-8") as f:
    for o in res:
        cls = list(o.get(MAIN + "_cls") or ""); v = pf_v(o)
        alt = {"file_class": pf_v(o, "pf"), "pages_excluded_by_reason": dict(collections.Counter(REASON[c] for c in (o.get("pf_cls") or "") if c in REASON))}
        e = expect(o, cls, v)
        cc = list(o.get("census_cls") or ""); cv = census_v(o)
        ec = expect(o, cc, cv) if cv != "broken" else expect(dict(o, pf_status="x"), [], "broken")
        pilot = [s for s in o["strata"] if s.startswith("pilot_")]
        # 판정이 엔진에 따라 갈리는 쪽(대조 때 '어긋나도 이상하지 않은' 쪽)
        unsure = [i + 1 for i, (x, y) in enumerate(zip(cc, cls)) if x != y] if len(cc) == len(cls) else None
        leg = None
        if o["source"] == "kci" and o["path"] in LQ:
            fl = set((LQ[o["path"]].get("qflags") or "").split("|"))
            old = bool(fl & {"scanned", "garbled"})
            pm = LPM.get(o["path"], {}); on_pm = bool(pm.get("scanned") or pm.get("garbled")) if pm else None
            lp = o.get("leg_pf") or {}
            # 독립 측정(s02 의 pdfium 글자 수)은 깨짐 비율·쪽당 글자·낮은 쪽 갈래만 잼(희귀 한글·낱자모·언어 미상 갈래는 못 잼)
            pf_flag_ind = bool(lp) and (lp["garb"] > LEG_GARB or lp["cpp"] < LEG_CPP or lp["low_share"] > LEG_LOW)
            px = LPF.get(o["path"], {}); pf_flag_impl = bool(px.get("scanned") or px.get("garbled")) if px else None
            split = None
            if old and on_pm is False: split = "title_branch"      # 그때 규칙의 제목·메타 언어 갈래 — pdf2md 입력에 제목이 없어 옮길 수 없음
            elif old and on_pm and pf_flag_impl is False and not pf_flag_ind: split = "engine"   # 같은 규칙인데 pdfium 글이 덜 깨짐(U+FFFD 적음) — 구현 결과와 독립 측정이 같은 말
            elif old and on_pm and pf_flag_impl is False and pf_flag_ind: split = "unresolved"
            leg = {"old_qflags": LQ[o["path"]].get("qflags"), "old_flag": old, "rule_on_pymupdf": on_pm,
                   "pdfium_garb": lp.get("garb"), "pdfium_cpp": lp.get("cpp"), "rule_on_pdfium_impl": pf_flag_impl, "split": split,
                   "expect_flag_pdf2md": bool(old and split is None)}
        legacy = bool(leg and leg["expect_flag_pdf2md"])
        rec = {"path": o["path"], "source": o["source"], "pilot": pilot, "strata": o["strata"], "script": o["mode"],
               "expect": e, "expect_if_prior_ocr_only_rule": ({"exclude_reason": "ocr_only", "flags": ["prior_ocr_only"]} if legacy and e["exclude_reason"] is None else None),
               "census_expect": {k: ec[k] for k in ("file_class", "exclude_reason", "pages_total", "pages_kept", "pages_excluded_by_reason")},
               "expect_if_no_fffe_seg_fix": alt,
               "legacy": leg,
               "engines_agree_file": v == cv, "pages_engine_disagree": unsure,
               "encrypted_standard_bytes": BY[o["path"]]["encrypt_filter"] == ["Standard"],   # ⚠ 바이트 grep — 묻힌 옛 트레일러 사전에 걸리는 거짓 양성 있음(57 중 38)
               "encrypted_standard_pdfium": (o.get("pf_security_rev") is not None and o["pf_security_rev"] >= 0),   # 열린 문서의 보안 처리기 판(≥0 = 암호) — 기대값은 이쪽
               "bytes": BY[o["path"]]["size"]}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print(json.dumps({k: S[k] for k in ("files", "census_recheck_same_verdict")}, ensure_ascii=False))
for g in ("kci", "manual", "textbook", "all"):
    d = S[g]
    print(g, "files", d["files"], "pagecount", d["pagecount_equal"], "/", d["pagecount_compared"], "open_differs", d["pagecount_open_differs"])
    for var in ("pf", "pf_raw", "pf_seg", "pf_fffe", "pf_fix", "pf_opq", "pf_ctl"):
        print("  ", var, "file_agree", d[var]["file_agree"], "/", d["files"], " page_agree", d[var]["page_agree"], "/", d[var]["pages"])
