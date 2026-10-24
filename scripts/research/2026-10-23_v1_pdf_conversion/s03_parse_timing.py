"""v1 pdf_parse 파일별 진행 줄 `[i/N] 이름 · P쪽 · S초 [(지난 실행분)]` 을 모아 속도·재사용을 잰다 (읽기 전용)."""
import re, glob, os, json, sys, statistics as st
from collections import defaultdict
ROOT = "/DATA/artifacts/s01_acquire"
PAT = re.compile(r"\[(\d[\d,]*)/(\d[\d,]*)\] (.+?) · ([\d,]+)쪽 · ([\d,\.]+)초( \(지난 실행분\))?")
res = {}
for d in sorted(glob.glob(f"{ROOT}/*/run.log")):
    rid = d.split("/")[-2]
    fresh, cached = [], 0
    for ln in open(d, encoding="utf-8", errors="replace"):
        m = PAT.search(ln)
        if not m:
            continue
        if m.group(6):
            cached += 1
            continue
        fresh.append((m.group(3), int(m.group(4).replace(",", "")), float(m.group(5).replace(",", ""))))
    if fresh or cached:
        pages = sum(p for _, p, _ in fresh); secs = sum(s for _, _, s in fresh)
        spp = sorted(s / p for _, p, s in fresh if p)
        res[rid] = {"fresh_files": len(fresh), "cached_files": cached, "fresh_pages": pages,
                    "fresh_hours_wall_sum": round(secs / 3600, 2),
                    "sec_per_page_p50": round(spp[len(spp)//2], 2) if spp else None,
                    "sec_per_page_p95": round(spp[int(len(spp)*0.95)], 2) if spp else None,
                    "slowest": sorted(fresh, key=lambda x: -x[2])[:3]}
json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
