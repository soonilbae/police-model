"""pdf2md 엔진 로그로 처리량 가르기(읽기만). 사용: v04_throughput.py --logs work/pdf2md/logs --out-dir <dir> --run 이름=시작,끝[,산출물] …
워커 로그(loguru 줄): window_plan(page_count) = 작업 시작, infer_performance(pages, cost) = 작업 끝, _create_model = 워커 준비.
VLM 로그: launcher 'Available routes' = 서버 준비, '[shutdown]' = 종료, loggers.py 10초 줄 = Running/Waiting·토큰/s.
run 시각은 HH:MM:SS(2026-10-24). 산출물을 주면 manifest 의 파일 이름·쪽과 작업을 page_count 로 맞춤(대략)."""
import argparse, json, re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DAY = "2026-10-24"
TS = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) \| \w+\s+\| ([\w.]+):(\w+):\d+ - (.*)$")
PLAN = re.compile(r"page_count=(\d+)")
PERF = re.compile(r"pages=(\d+), cost=([\d.]+)s")
VTS = re.compile(r"^\(APIServer pid=\d+\) \w+ 10-24 (\d\d:\d\d:\d\d) \[(\w+)\.py:\d+\] (.*)$")
VTHR = re.compile(r"Avg prompt throughput: ([\d.]+) tokens/s, Avg generation throughput: ([\d.]+) tokens/s, Running: (\d+) reqs, Waiting: (\d+) reqs")

def t(s):
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").timestamp() + (float("0." + s[20:]) if len(s) > 20 else 0)

def workers(logdir):
    tasks, ready = [], []
    for f in sorted(Path(logdir).glob("worker*.log")):
        cur = None
        for ln in f.read_text(encoding="utf-8", errors="replace").replace("\r", "\n").split("\n"):
            m = TS.match(ln)
            if not m or not m.group(1).startswith(DAY): continue
            ts, mod, fn, msg = t(m.group(1)), m.group(2), m.group(3), m.group(4)
            if fn == "_create_model": ready.append((ts, f.name))
            elif fn == "_log_processing_window_plan":
                cur = {"worker": f.name[:8], "start": ts, "pages": int(PLAN.search(msg).group(1))}
            elif fn == "_log_infer_performance" and cur:
                p = PERF.search(msg); cur.update(end=ts, pages_done=int(p.group(1)), cost=float(p.group(2))); tasks.append(cur); cur = None
    return tasks, ready

def vlm(logdir):
    out = {}
    for f in sorted(Path(logdir).glob("vlm-gpu*.log")):
        ev = {"ready": [], "shutdown": [], "thr": []}
        for ln in f.read_text(encoding="utf-8", errors="replace").split("\n"):
            m = VTS.match(ln)
            if not m: continue
            ts = t(f"{DAY} {m.group(1)}")
            if "Available routes" in m.group(3): ev["ready"].append(ts)
            elif "shutdown triggered" in m.group(3): ev["shutdown"].append(ts)
            else:
                v = VTHR.search(m.group(3))
                if v: ev["thr"].append((ts, float(v.group(1)), float(v.group(2)), int(v.group(3)), int(v.group(4))))
        out[f.name[:8]] = ev
    return out

def hms(x): return datetime.fromtimestamp(x).strftime("%H:%M:%S")

def conc(tasks, a, b, step=1.0):
    """[a,b) 의 초마다 바쁜 워커 수."""
    n = int((b - a) / step) + 1; c = [0] * n
    for k in tasks:
        for i in range(max(0, int((k["start"] - a) / step)), min(n, int((k["end"] - a) / step) + 1)): c[i] += 1
    return c

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--logs", required=True); ap.add_argument("--out-dir", required=True)
    ap.add_argument("--run", action="append", required=True); ap.add_argument("--workers", action="append", default=[])
    a = ap.parse_args(); T, R = workers(a.logs); V = vlm(a.logs); res = {}
    nw = dict(x.split("=") for x in a.workers)
    for spec in a.run:
        name, rng = spec.split("="); s, e = rng.split(",")[:2]; S, E = t(f"{DAY} {s}"), t(f"{DAY} {e}")
        tk = sorted([k for k in T if S <= k["start"] <= E], key=lambda k: k["start"])
        rd = sorted(x for x, _ in R if S <= x <= E)
        sv = {g: {"ready": [hms(x) for x in ev["ready"] if S <= x <= E], "shutdown": [hms(x) for x in ev["shutdown"] if S <= x <= E + 5],
                  "thr": [x for x in ev["thr"] if S <= x[0] <= E]} for g, ev in V.items()}
        if not tk: continue
        f0, f1 = tk[0]["start"], max(k["end"] for k in tk)
        pages = sum(k["pages_done"] for k in tk); busy = sum(k["end"] - k["start"] for k in tk)
        c = conc(tk, f0, f1); W = int(nw.get(name, max(c)))
        full = [i for i, x in enumerate(c) if x >= W]  # 워커가 모두 바쁜 초
        # 정상 상태 = 바쁜 워커 ≥ 전체의 90% 인 초들 — 그 동안 끝난 쪽 대신 「바쁜 워커-초당 쪽」×W 로 셈
        pps_task = pages / busy if busy else None
        idle = W * (f1 - f0) - busy
        # 큰 작업 꼬리: 마지막 작업이 끝나기 전 W 미만으로 바쁜 시간
        under = sum(1 for x in c if x < W); half = sum(1 for x in c if x <= W // 2)
        thr = [x for g in sv.values() for x in g["thr"]]
        res[name] = {
            "cmd": [s, e], "server_ready": {g: v["ready"] for g, v in sv.items()}, "server_shutdown": {g: v["shutdown"] for g, v in sv.items()},
            "first_worker_ready": hms(rd[0]) if rd else None, "first_task_start": hms(f0), "last_task_end": hms(f1),
            "tasks": len(tk), "pages": pages, "workers": W,
            "processing_span_s": round(f1 - f0, 1), "pages_per_s_span": round(pages / (f1 - f0), 3),
            "worker_busy_s": round(busy, 1), "pages_per_busy_worker_s": round(pps_task, 4) if pps_task else None,
            "ideal_pages_per_s(W×바쁜 워커당)": round(W * pps_task, 3) if pps_task else None,
            "idle_worker_s": round(idle, 1), "util": round(busy / (W * (f1 - f0)), 3),
            "seconds_all_busy": len(full), "seconds_below_W": under, "seconds_at_most_half": half,
            "concurrency_by_10s": [max(c[i:i + 10]) for i in range(0, len(c), 10)],
            "longest_tasks": [[k["worker"], k["pages_done"], round(k["end"] - k["start"], 1), hms(k["start"]), hms(k["end"])] for k in sorted(tk, key=lambda k: k["start"] - k["end"])[:5]],
            "vlm_running_max": max((x[3] for x in thr), default=None), "vlm_waiting_max": max((x[4] for x in thr), default=None),
            "vlm_10s_lines_running_0": sum(1 for x in thr if x[3] == 0), "vlm_10s_lines": len(thr),
            "phases": {"before_server_ready(쪽 판정·서버 기동)": None},
            "_tasks": [{**k, "start": round(k["start"] - f0, 2), "end": round(k["end"] - f0, 2)} for k in tk],
        }
        rr = [x for v in sv.values() for x in v["ready"]]
        if rr:
            r0 = t(f"{DAY} {min(rr)}"); r1 = t(f"{DAY} {max(rr)}"); sd = [x for v in sv.values() for x in v["shutdown"]]
            res[name]["phases"] = {"cmd_to_servers_ready_s": round(r1 - S, 1), "servers_ready_to_first_task_s": round(f0 - r1, 1),
                                   "processing_s": round(f1 - f0, 1), "last_task_to_cmd_end_s": round(E - f1, 1),
                                   "last_task_to_server_shutdown_s": round(t(f"{DAY} {max(sd)}") - f1, 1) if sd else None}
    od = Path(a.out_dir); od.mkdir(parents=True, exist_ok=True)
    (od / "throughput.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for k, v in res.items():
        print(k, json.dumps({x: y for x, y in v.items() if not x.startswith("_") and x != "concurrency_by_10s"}, ensure_ascii=False))
        print("   conc/10s", v["concurrency_by_10s"])
