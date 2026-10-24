"""pdf2md 원천 기준선 1단계: 대조할 파일 고르기(층화). 실행: python3 -I s01_select.py
입력: census_files.jsonl(판정·쪽 수), near_threshold.tsv(문턱 근처).
출력: work/.../sample.jsonl — {path, source, strata[], census 요약}
층(KCI): 판정마다 + 띄어쓰기 소실 의심(어절 평균 > 4.5) + /Encrypt 사전(바이트, s00) + 끝 %%EOF 없음 + 옛 OCR 표지(prior_fix=ocr) + 문턱 근처 + 파일럿 예측(경로 sha256 순 앞 50 — 전체 KCI 기준과 선별 범위 기준 둘 다).
매뉴얼·교재·수사 교재 = 전량. 표본 순서 = sha256("stratum:"+path) — 결정적.
"""
import json, hashlib, unicodedata, collections, os
CEN = "/DATA/police-model/work/research/2026-10-23_pdf_census"
OUT = "/DATA/police-model/work/research/2026-10-23_pdf2md_baseline"
rows = [json.loads(l) for l in open(os.path.join(CEN, "census_files.jsonl"), encoding="utf-8")]
near = {}
for l in list(open(os.path.join(CEN, "near_threshold.tsv"), encoding="utf-8"))[1:]:
    k, s, p, d = l.rstrip("\n").split("\t")
    near.setdefault(p, []).append(k)

def h(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()
def pilot_key(p): return h(unicodedata.normalize("NFC", p))   # pdf2md §5.1: NFC 상대경로의 sha256 오름차순

pick = collections.OrderedDict()
def add(r, st):
    pick.setdefault(r["path"], {"r": r, "strata": []})["strata"].append(st)

kci = [r for r in rows if r["source"] == "kci"]
def take(name, cand, n=None):
    cand = sorted(cand, key=lambda r: h(name + ":" + r["path"]))
    for r in cand[: n if n else len(cand)]:
        add(r, name)
    return len(cand), min(len(cand), n or len(cand))

plan = []
sp = lambda r: (r.get("eojeol_mean") or 0) > 4.5
plan.append(("kci_broken", *take("kci_broken", [r for r in kci if r["verdict"] == "broken"])))
plan.append(("kci_garbled_hangul_dropped", *take("kci_garbled_hangul_dropped", [r for r in kci if r["verdict"] == "garbled" and r["garbled_kind"] == "hangul_dropped"])))
plan.append(("kci_garbled_pages", *take("kci_garbled_pages", [r for r in kci if r["verdict"] == "garbled" and r["garbled_kind"] != "hangul_dropped"])))
plan.append(("kci_mixed", *take("kci_mixed", [r for r in kci if r["verdict"] == "mixed"])))
plan.append(("kci_scan_only_in_scope", *take("kci_scan_only_in_scope", [r for r in kci if r["verdict"] == "scan_only" and r["in_scope"]])))
plan.append(("kci_scan_only", *take("kci_scan_only", [r for r in kci if r["verdict"] == "scan_only" and not r["in_scope"]], 300)))
plan.append(("kci_text_spacing_suspect", *take("kci_text_spacing_suspect", [r for r in kci if r["verdict"] == "text" and sp(r)], 250)))
BY = {json.loads(l)["path"]: json.loads(l) for l in open(os.path.join(OUT, "bytes.jsonl"), encoding="utf-8")}   # s00 산출(census 의 encrypted 는 빈 암호 인증 뒤 값이라 늘 False)
plan.append(("kci_encrypt_dict", *take("kci_encrypt_dict", [r for r in kci if BY[r["path"]]["encrypt"]])))
plan.append(("kci_no_eof", *take("kci_no_eof", [r for r in kci if not BY[r["path"]]["eof_tail"]])))
plan.append(("kci_text_prior_ocr", *take("kci_text_prior_ocr", [r for r in kci if r["verdict"] == "text" and r["prior_fix"] == "ocr"])))
plan.append(("kci_text_random", *take("kci_text_random", [r for r in kci if r["verdict"] == "text" and not sp(r)], 450)))
plan.append(("kci_near_threshold", *take("kci_near_threshold", [r for r in kci if r["path"] in near], 120)))
for nm, cand in (("pilot_kci_all", kci), ("pilot_kci_in_scope", [r for r in kci if r["in_scope"]])):
    c = sorted(cand, key=lambda r: pilot_key(r["path"]))[:50]
    for r in c: add(r, nm)
    plan.append((nm, len(cand), len(c)))
for src in ("police_manual", "police_textbook", "police_investigation_textbook"):
    c = [r for r in rows if r["source"] == src]
    for r in c: add(r, src + "_all")
    plan.append((src + "_all", len(c), len(c)))
    pn = {"police_manual": 20, "police_textbook": 1, "police_investigation_textbook": 1}[src]
    for r in sorted(c, key=lambda r: pilot_key(r["path"]))[:pn]:
        add(r, "pilot_" + src)
    plan.append(("pilot_" + src, len(c), pn))

# 실제 파일럿 선정 목록(recipes/police/pilots/pdf2md_pilot_2026-10.tsv — scripts/pilot/pdf2md_select.py 생성, 2026-10-23 추가)
PL = "/DATA/police-model/recipes/police/pilots/pdf2md_pilot_2026-10.tsv"
if os.path.exists(PL):
    lines = [l.rstrip("\n").split("\t") for l in open(PL, encoding="utf-8") if not l.startswith("#")]
    hdr = lines[0]; byp = {r["path"]: r for r in rows}
    n = 0
    for x in lines[1:]:
        d = dict(zip(hdr, x))
        add(byp[d["path"]], "pilot_list:" + d["source"] + ":" + d["stratum"]); n += 1
    plan.append(("pilot_list(tsv)", n, n))

with open(os.path.join(OUT, "sample.jsonl"), "w", encoding="utf-8") as f:
    for p, v in pick.items():
        r = v["r"]
        f.write(json.dumps({"path": p, "source": r["source"], "size": r["size"], "strata": v["strata"],
                            "census_verdict": r["verdict"], "census_pages": r.get("pages")}, ensure_ascii=False) + "\n")
json.dump({"plan": [{"stratum": a, "population": b, "taken": c} for a, b, c in plan],
           "files": len(pick), "by_source": collections.Counter(v["r"]["source"] for v in pick.values()),
           "kci_files": sum(1 for v in pick.values() if v["r"]["source"] == "kci"),
           "pages": sum(v["r"].get("pages") or 0 for v in pick.values())},
          open(os.path.join(OUT, "sample_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for a, b, c in plan: print(f"{a:34s} pop {b:6d} taken {c}")
print("files", len(pick), "pages", sum(v["r"].get("pages") or 0 for v in pick.values()))
