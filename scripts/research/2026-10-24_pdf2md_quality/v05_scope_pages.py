"""전체 변환 범위의 파일·쪽 수(읽기만). 학술 = census(2026-10-23, 원천 위치 전체) × 2026-10-15 선별 등급(kci_decisions),
행정규칙 PDF 첨부 = 2026-10-15 선별 admrul_file_decisions(census 에 없음), 매뉴얼·교재 = census.
범위(사람 결정 D2-0216 ②·D2-0219, config screening.academic): A·B 전부 + C 중 primary_domain = 사이버범죄·디지털수사.
남는 쪽 = census 판정으로 파일째 빠지지 않은 파일의 (쪽 − 뺀 쪽). 사용: v05_scope_pages.py --out <json>"""
import argparse, json
from collections import Counter
import pyarrow.parquet as pq

W = "/DATA/police-model/work/research"
CEN = f"{W}/2026-10-23_pdf_census/census_files.jsonl"
KCI = f"{W}/2026-10-15_doc_screen/kci/kci_decisions.parquet"
ADM = f"{W}/2026-10-15_doc_screen/admrul/admrul_file_decisions.parquet"
CYBER = "사이버범죄·디지털수사"
DROP = {"ocr_only", "garbled", "scan_only", "encrypted", "unopenable", "empty", "hangul_missing", "error"}

def agg(rows):
    c = Counter()
    for r in rows:
        c["files"] += 1; c["pages"] += r.get("pages") or 0; c["bytes"] += r.get("size") or 0
        v = r.get("verdict")
        if v in ("text", "mixed") or (v not in DROP and v is not None and v not in ("garbled",)):
            if v in ("text", "mixed"):
                c["files_engine"] += 1; c["pages_engine"] += (r.get("pages") or 0) - len(r.get("pages_excluded") or [])
        c["verdict:" + str(v)] += 1
    return dict(c)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args()
    cen = [json.loads(l) for l in open(CEN, encoding="utf-8")]
    dec = {r["id"]: r for r in pq.read_table(KCI, columns=["id", "tier", "decision", "reason", "primary_domain", "ft_status"]).to_pylist()}
    out = {"_note": "census verdict: text/mixed = 엔진에 감(남는 쪽만), 그 밖 = 쪽 판정에서 파일째 빠짐(엔진 안 씀)"}
    for src in ("kci", "doaj"):
        rows = [c for c in cen if c["source"] == src]
        for c in rows:
            d = dec.get(c["id"]) or {}
            c["_tier"], c["_dec"], c["_dom"] = d.get("tier"), d.get("decision"), d.get("primary_domain")
        ab = [c for c in rows if c["_tier"] in ("A", "B")]
        ab_noex = [c for c in ab if c["_dec"] != "EXCLUDE"]
        cy = [c for c in rows if c["_tier"] == "C" and c["_dom"] == CYBER]
        out[src] = {"located": agg(rows), "census_in_scope(옛 범위)": agg([c for c in rows if c["in_scope"]]),
                    "AB_all": agg(ab), "AB_without_EXCLUDE(언어·중복·짧음·글 없음 사유 뺌)": agg(ab_noex),
                    "C_cyber": agg(cy), "scope_upper(AB_all+C_cyber)": agg(ab + cy), "scope_lower(AB_noEXCLUDE+C_cyber)": agg(ab_noex + cy),
                    "tier_counts": dict(Counter(str(c["_tier"]) for c in rows)),
                    "AB_EXCLUDE_reasons": dict(Counter(str((dec.get(c["id"]) or {}).get("reason")) for c in ab if c["_dec"] == "EXCLUDE"))}
    for src in ("police_manual", "police_textbook", "police_investigation_textbook"):
        out[src] = {"located": agg([c for c in cen if c["source"] == src])}
    adm = pq.read_table(ADM, columns=["ext", "tier", "pages", "ok", "ocr_only", "usable", "has_twin", "hwp_twin_usable"]).to_pylist()
    pdf = [r for r in adm if (r["ext"] or "").lower() == "pdf" and r["tier"] in ("A", "B")]
    def aadm(rs):
        return {"files": len(rs), "pages": sum(r["pages"] or 0 for r in rs), "ocr_only": sum(bool(r["ocr_only"]) for r in rs),
                "files_engine(ocr_only 아님)": sum(1 for r in rs if not r["ocr_only"]), "pages_engine": sum(r["pages"] or 0 for r in rs if not r["ocr_only"])}
    out["admrul_pdf_AB"] = {"all(한글 쌍둥이 포함 — ingest 가 PDF 도 pdf2md 에 배정)": aadm(pdf),
                            "pdf_only_or_twin_unusable": aadm([r for r in pdf if not (r["has_twin"] and r["hwp_twin_usable"])]),
                            "by_tier": {t: aadm([r for r in pdf if r["tier"] == t]) for t in ("A", "B")}}
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
