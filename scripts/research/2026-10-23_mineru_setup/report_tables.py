"""runs/*/summary.json·results.jsonl 을 모아 문서용 Markdown 표를 낸다.
  envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/report_tables.py
"""
import json
from collections import Counter
from pathlib import Path

RUNS = Path(__file__).resolve().parents[3] / "work" / "research" / "2026-10-23_mineru_setup" / "runs"


def gpu_desc(c):
    w = c.get("worker_gpu", "")
    if isinstance(w, list):
        cnt = Counter("CPU" if g == "" else f"GPU{g}" for g in w)
        return "+".join(f"{k}×{v}" for k, v in sorted(cnt.items()))
    return ("CPU" if w == "" else f"GPU{w}") + f"×{c.get('workers', 4)}"


rows = []
for s in sorted(RUNS.glob("*/summary.json")):
    d = json.loads(s.read_text())
    c = d["cfg"]
    p = d.get("peak", {})
    v = c.get("vlm") or {}
    st = d.get("logs", {}).get("stage_items_upper", {})
    rows.append([
        d["name"], c.get("tier", "flash"), gpu_desc(c), str(c.get("threads", 4)),
        (f"서버 GPU{v.get('gpu')} {v.get('util')}/seq{v.get('max_num_seqs')}" if v else ("워커 안" if c.get("vlm_inproc") else "—")),
        str(c.get("max_conc", 100) if c.get("tier") == "standard" else "—"),
        str(c.get("chunk", 0) or "—"), str(c.get("repeat", 1)),
        f"{d.get('pages_ok', 0)}/{d.get('pages_total')}",
        f"{d.get('pages_per_sec', 0):.2f}",
        str(p.get("rss_mib")), str(p.get("threads")), str(p.get("ours_gpu_mib")),
        "/".join(str(x) for x in p.get("gpu_used_mib", {}).values()),
        str(len(d.get("failed", []))), str(d.get("restarts", 0)),
        "예" if d.get("page_idx_ok") and d.get("pages_ok") else "—",
        f"{100 * (d.get('not_in_layer_ratio_overall') or 0):.2f}",
        str(st.get("OCR-rec Predict", 0)), str(d.get("logs", {}).get("normalization_dropped_blocks", 0)),
    ])
hdr = ["설정", "등급", "워커(소형 모델 장치×수)", "스레드", "VLM", "동시 요청", "쪽 묶음", "벌", "성공 쪽", "쪽/초",
       "최대 RSS MiB", "최대 스레드", "우리 GPU MiB", "카드별 최대 사용 MiB(0/1)", "실패", "재시작", "page_idx 일치",
       "텍스트층 밖 글자 %", "OCR 인식 조각(상한)", "정규화가 버린 블록"]
print("| " + " | ".join(hdr) + " |")
print("|" + "---|" * len(hdr))
for r in rows:
    print("| " + " | ".join(r) + " |")

# 등급별 블록 유형 비교(첫 벌, 같은 표본)
print()
for name in ("flash_w1_t1", "std_w1_smallcpu_u09"):
    f = RUNS / name / "results.jsonl"
    if not f.exists():
        continue
    tot = Counter()
    for line in f.read_text().splitlines():
        r = json.loads(line)
        tot.update(r.get("block_types", {}))
    print(name, dict(tot.most_common()))
