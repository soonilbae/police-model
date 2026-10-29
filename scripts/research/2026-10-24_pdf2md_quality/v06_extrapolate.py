"""전체 변환 시간 외삽(읽기만) — 4.0.12 사전 파일럿 로그에서 잰 단계별 비용으로 도구의 실제 흐름을 흉내 냄.
도구 흐름(tools/pdf2md run.py — 읽어서 옮김): 행 id 순 32파일 청크마다 ① 쪽 판정(prepare, 본 프로세스 직렬)
→ ② 엔진(run_many — 워커 W 개 병렬, 청크가 다 끝나야 다음으로) → ③ 병합(finish, 직렬). 마지막에 ④ 사후 검사(postcheck — 텍스트층 다시 읽음, 직렬).
고정 비용 = 시작·시작 전 검사 + VLM 서버 기동 + 워커 준비 + 종료. 엔진 작업 시간 = a + b×쪽(파일럿 작업별 적합), 300쪽 넘는 파일은 50쪽씩.
사용: v06_extrapolate.py --scope work/.../scope_pages.json --out <json>   (원천 목록은 census·선별 파일에서 다시 읽음)"""
import argparse, heapq, json
import pyarrow.parquet as pq

W_ = "/DATA/police-model/work/research"
CEN = f"{W_}/2026-10-23_pdf_census/census_files.jsonl"
KCI = f"{W_}/2026-10-15_doc_screen/kci/kci_decisions.parquet"
ADM = f"{W_}/2026-10-15_doc_screen/admrul/admrul_file_decisions.parquet"
CYBER = "사이버범죄·디지털수사"
CHUNK, SPLIT_OVER, SPLIT = 32, 300, 50
# ㉠ 2026-10-24 4.0.12 파일럿 로그(v04_throughput.json)에서 잰 값
CFG = {
    "2gpu": {"W": 16, "fixed_s": 17 + 62 + 10.5 + 26, "gap": 0.7,
             "task": {"academic": (9.84, 0.309), "manual": (3.45, 0.481), "textbook": (3.45, 0.481), "admrul": (9.84, 0.309)}},
    "1gpu": {"W": 8, "fixed_s": 17 + 61 + 10 + 14, "gap": 0.25,
             "task": {"academic": (7.91, 0.333), "manual": (3.28, 0.457), "textbook": (3.28, 0.457), "admrul": (7.91, 0.333)}},
}
# 본 프로세스 직렬 비용(초/쪽): prepare(전체 쪽)·finish(남은 쪽)·postcheck(남은 쪽)
SER = {"academic": (0.031, 0.015, 0.061), "manual": (0.020, 0.008, 0.018), "textbook": (0.013, 0.024, 0.034), "admrul": (0.031, 0.015, 0.061)}

def files_census(src, pred):
    out = []
    for l in open(CEN, encoding="utf-8"):
        c = json.loads(l)
        if c["source"] == src and pred(c):
            eng = (c.get("pages") or 0) - len(c.get("pages_excluded") or []) if c.get("verdict") in ("text", "mixed") else 0
            out.append((c["path"], c.get("pages") or 0, eng))
    return sorted(out)

def sim(files, kind, g):
    c = CFG[g]; a, b = c["task"][kind]; p, f, q = SER[kind]; W = c["W"]
    tot = {"fixed": c["fixed_s"], "prepare": 0.0, "engine": 0.0, "finish": 0.0, "postcheck": 0.0, "engine_ideal": 0.0}
    for k in range(0, len(files), CHUNK):
        ch = files[k:k + CHUNK]
        tot["prepare"] += p * sum(x[1] for x in ch)
        tasks = []
        for _, _, e in ch:
            if e <= 0: continue
            if e > SPLIT_OVER: tasks += [min(SPLIT, e - i) for i in range(0, e, SPLIT)]
            else: tasks.append(e)
        free = [0.0] * W; heapq.heapify(free); end = 0.0
        for n in tasks:
            t0 = heapq.heappop(free); t1 = t0 + a + b * n; end = max(end, t1); heapq.heappush(free, t1 + c["gap"])
        tot["engine"] += end; tot["engine_ideal"] += sum(a + b * n for n in tasks) / W
        kept = sum(x[2] for x in ch)
        tot["finish"] += f * kept; tot["postcheck"] += q * kept
    tot["total"] = tot["fixed"] + tot["prepare"] + tot["engine"] + tot["finish"] + tot["postcheck"]
    tot["if_serial_overlapped(엔진만+고정)"] = tot["fixed"] + max(tot["engine"], tot["prepare"] + tot["finish"]) + tot["postcheck"] * 0
    return {k: round(v / 3600, 2) for k, v in tot.items()} | {"files": len(files), "pages": sum(x[1] for x in files), "engine_pages": sum(x[2] for x in files)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args()
    dec = {r["id"]: r for r in pq.read_table(KCI, columns=["id", "tier", "decision", "primary_domain"]).to_pylist()}
    def acad(lower):
        def f(c):
            d = dec.get(c["id"]) or {}
            if d.get("tier") == "C" and d.get("primary_domain") == CYBER: return True
            return d.get("tier") in ("A", "B") and (not lower or d.get("decision") != "EXCLUDE")
        return f
    adm = pq.read_table(ADM, columns=["unit_id", "ext", "tier", "pages", "ocr_only", "has_twin", "hwp_twin_usable"]).to_pylist()
    admf = lambda rs: sorted((str(r["unit_id"]), r["pages"] or 0, 0 if r["ocr_only"] else (r["pages"] or 0)) for r in rs)
    adm_ab = [r for r in adm if (r["ext"] or "").lower() == "pdf" and r["tier"] in ("A", "B")]
    sets = {
        "kci_upper": (files_census("kci", acad(False)), "academic"), "kci_lower": (files_census("kci", acad(True)), "academic"),
        "doaj_upper": (files_census("doaj", acad(False)), "academic"), "doaj_lower": (files_census("doaj", acad(True)), "academic"),
        "kci_census_in_scope_21783": (files_census("kci", lambda c: c["in_scope"]), "academic"),
        "kci_located_26751": (files_census("kci", lambda c: True), "academic"),
        "police_manual": (files_census("police_manual", lambda c: True), "manual"),
        "police_textbook": (files_census("police_textbook", lambda c: True), "textbook"),
        "police_investigation_textbook": (files_census("police_investigation_textbook", lambda c: True), "textbook"),
        "admrul_pdf_AB_all": (admf(adm_ab), "admrul"),
        "admrul_pdf_AB_no_usable_hwp_twin": (admf([r for r in adm_ab if not (r["has_twin"] and r["hwp_twin_usable"])]), "admrul"),
    }
    res = {"_params": {"CFG": CFG, "SER": SER, "CHUNK": CHUNK}}
    for name, (fs, kind) in sets.items():
        res[name] = {g: sim(fs, kind, g) for g in ("2gpu", "1gpu")}
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        if k.startswith("_"): continue
        for g, x in v.items():
            print(f"{k:38s} {g} files {x['files']:6d} pages {x['pages']:7d} eng {x['engine_pages']:7d} | total {x['total']:6.2f}h = fixed {x['fixed']:.2f} prep {x['prepare']:.2f} engine {x['engine']:.2f} (ideal {x['engine_ideal']:.2f}) finish {x['finish']:.2f} post {x['postcheck']:.2f}")
