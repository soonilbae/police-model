"""Q2-128 검수 준비 — 정식 등록 산출물(kci-raw)에서 convert = false 인 논문 중 무작위 200편 표.

모집단 = kci-raw 의 convert = false 행(verify_kci.py 가 쓴 kci_convert_false.jsonl). record_id 오름차순 정렬 뒤
random.Random(SEED).sample(…, 200) — 같은 산출물이면 언제나 같은 200편. 제목·학술지·초록 앞부분은 corpus.sqlite 에서
(immutable=1 읽기 전용). 사람 판정 칸은 비움(사람이 나중에 채움 — 관련/무관/모름).
쓰기: work/research/2026-10-27_h15_register_verify/q2128_sample200.csv(UTF-8 BOM — 엑셀에서 한글이 깨지지 않게),
      q2128_sample200_key.csv(검수 뒤 분석용 — 등급 이유·옛 본문 포함 등급, 검수자에게는 주지 않음)
사용: python3 -I sample_q2128.py
"""
from __future__ import annotations

import csv
import json
import random
import sqlite3
import sys
from pathlib import Path

import pyarrow.parquet as pq

REPO = Path("/DATA/police-model")
OUT = REPO / "work/research/2026-10-27_h15_register_verify"
DB = REPO / "corpus/policecorpus/data/corpus.sqlite"
BASE = REPO / "work/research/2026-10-27_h15_meta_tier/meta_tier_rows.parquet"
SEED = 20261027
N = 200
ABSTRACT_CHARS = 300


def main() -> int:
    pop = [json.loads(line) for line in (OUT / "kci_convert_false.jsonl").open(encoding="utf-8")]
    pop.sort(key=lambda d: d["record_id"])
    pick = random.Random(SEED).sample(pop, N)
    pick.sort(key=lambda d: d["record_id"])
    base = {d["id"]: d for d in pq.read_table(BASE, columns=["id", "why_meta", "dom_meta", "tier"]).to_pylist()}
    c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    rows, keys = [], []
    for i, d in enumerate(pick, 1):
        title, journal, year, lang, meta, jt = c.execute(
            "select title,journal,year,language,meta,journal_tier from records where id=?", (d["record_id"],)).fetchone()
        m = json.loads(meta) if meta else {}
        ab = (m.get("abstract") or m.get("abstract_en") or "").replace("\n", " ").strip()
        kw = m.get("keywords") or []
        b = base.get(d["record_id"], {})
        rows.append({
            "번호": i, "record_id": d["record_id"], "제목": title or "", "영문 제목": m.get("title_en") or "",
            "학술지": journal or "", "연도": year or "", "언어": lang or "",
            "핵심어": " ; ".join(kw) if isinstance(kw, list) else str(kw),
            "초록 앞부분": ab[:ABSTRACT_CHARS] + ("…" if len(ab) > ABSTRACT_CHARS else ""),
            "메타 등급": d["tier"], "메타 주 분야": b.get("dom_meta", ""),
            "파일 경로(corpus 기준)": d["path"],
            "사람 판정(관련/무관/모름)": "", "메모": "",
        })
        # 검수 뒤 분석용 — 본표에 두면 검수자의 판단을 끌 수 있어(눈가림) 따로 둠
        keys.append({"번호": i, "record_id": d["record_id"], "등급 이유": b.get("why_meta", ""),
                     "학술지 등급": jt or "", "2026-10-15 본문 포함 등급": b.get("tier", "")})
    c.close()
    path = OUT / "q2128_sample200.csv"
    for p, rs in ((path, rows), (OUT / "q2128_sample200_key.csv", keys)):
        with p.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0]))
            w.writeheader()
            w.writerows(rs)
    from collections import Counter
    print(f"모집단 {len(pop)} → 표본 {len(rows)} (씨앗 {SEED}) → {path}")
    print("표본 등급", dict(Counter(r["메타 등급"] for r in rows)), "모집단 등급", dict(Counter(d["tier"] for d in pop)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
