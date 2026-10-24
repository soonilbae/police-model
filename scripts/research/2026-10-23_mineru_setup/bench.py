"""MinerU 설치 검증용 소표본 실측 — 설정 하나를 받아 워커 풀로 표본을 돌리고 쪽/초·메모리·실패·쪽 정보를 잰다.

반드시 네트워크 없는 이름공간에서 돈다(run_offline.sh 가 감쌈):
  scripts/research/2026-10-23_mineru_setup/run_offline.sh <설정 이름> '<설정 JSON>'
설정 JSON 키(모두 선택):
  tier            flash | standard                       (기본 flash)
  workers         워커 프로세스 수                        (기본 4)
  threads         워커당 torch/OMP/MKL 스레드 상한        (기본 4; -1 = 상한 없음)
  render_threads  MINERU_PDF_RENDER_THREADS              (기본 1)
  window          MINERU_PROCESSING_WINDOW_SIZE          (기본 64)
  worker_gpu      워커(소형 모델)용 CUDA_VISIBLE_DEVICES  ("" = CPU, 기본 ""; 목록이면 워커별 — 예 ["1","1",""])
  vlm             null | {"gpu": "0", "util": 0.09, "max_num_seqs": 64, "extra": [...]}  — vLLM 서버
  vlm_inproc      true 면 서버 없이 워커 안에서 vLLM(async engine)을 띄움
  max_conc        워커가 VLM 에 보내는 최대 동시 요청      (기본 100 = MinerU 기본)
  chunk           큰 PDF 를 이 쪽 수씩 나눠 별도 작업으로   (기본 0 = 안 나눔)
  samples         표본 목록 이름(samples.json 의 키)       (기본 "small")
  repeat          처리량 측정용으로 표본을 몇 벌 돌릴지     (기본 1)
산출: work/research/2026-10-23_mineru_setup/runs/<설정 이름>/{results.jsonl,summary.json,logs/,middle/}
"""

from __future__ import annotations

import json
import os
import re
import selectors
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PY = REPO / "envs" / "extract-gpu" / "bin" / "python"
KIT = REPO / "envs" / "extract-gpu" / "bin" / "mineru-kit"
WORK = REPO / "work" / "research" / "2026-10-23_mineru_setup"
WGPU: str | list = ""
VLM_PATH = REPO / "models" / "mineru" / "MinerU2.5-Pro-2605-1.2B"


def base_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "USER", "TERM")}
    for line in (REPO / "containers" / "extract-gpu" / "mineru.env").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            k, _, v = line.partition("=")
            env[k] = v.replace("${REPO}", str(REPO))
    # 저장소 밖에 캐시·임시 파일을 쓰지 않게
    for k, sub in (("TMPDIR", "tmp"), ("XDG_CACHE_HOME", "cache"), ("VLLM_CACHE_ROOT", "cache/vllm"),
                   ("TRITON_CACHE_DIR", "cache/triton"), ("TORCHINDUCTOR_CACHE_DIR", "cache/inductor"),
                   ("FLASHINFER_WORKSPACE_BASE", "cache/flashinfer"), ("CUDA_CACHE_PATH", "cache/nv")):
        p = REPO / "envs" / sub
        p.mkdir(parents=True, exist_ok=True)
        env[k] = str(p)
    env["PYTHONUNBUFFERED"] = "1"
    return env


def gpu_snapshot() -> dict:
    """pid → MiB, 그리고 카드별 사용량."""
    apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                          capture_output=True, text=True).stdout
    per_pid = {}
    for ln in apps.strip().splitlines():
        try:
            pid, mem = [x.strip() for x in ln.split(",")]
            per_pid[int(pid)] = per_pid.get(int(pid), 0) + int(mem)
        except ValueError:
            pass
    cards = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
    per_gpu = {}
    for ln in cards.strip().splitlines():
        i, used, total, util = [x.strip() for x in ln.split(",")]
        per_gpu[i] = {"used": int(used), "total": int(total), "util": int(util)}
    return {"pid": per_pid, "gpu": per_gpu}


class Sampler(threading.Thread):
    def __init__(self, roots: list[int]):
        super().__init__(daemon=True)
        self.roots = roots
        self.stop = threading.Event()
        self.peak = {"rss_mib": 0, "threads": 0, "ours_gpu_mib": 0, "gpu_used_mib": {}, "gpu_util_max": {}}
        self.cpu_series = []
        self.cache: dict[int, psutil.Process] = {}

    def procs(self):
        out = []
        for r in list(self.roots):
            try:
                p = psutil.Process(r)
                out.append(p)
                out.extend(p.children(recursive=True))
            except psutil.NoSuchProcess:
                pass
        # cpu_percent 는 같은 Process 객체로 두 번 불러야 값이 나온다
        keep = []
        for p in out:
            keep.append(self.cache.setdefault(p.pid, p))
        return keep

    def run(self):
        last_gpu = 0.0
        while not self.stop.is_set():
            ps = self.procs()
            rss = thr = 0
            cpu = 0.0
            for p in ps:
                try:
                    rss += p.memory_info().rss
                    thr += p.num_threads()
                    cpu += p.cpu_percent(None)
                except psutil.Error:
                    pass
            self.peak["rss_mib"] = max(self.peak["rss_mib"], rss // 2**20)
            self.peak["threads"] = max(self.peak["threads"], thr)
            self.cpu_series.append(cpu)
            if time.time() - last_gpu > 1.0:
                last_gpu = time.time()
                g = gpu_snapshot()
                pids = {p.pid for p in ps}
                ours = sum(m for pid, m in g["pid"].items() if pid in pids)
                self.peak["ours_gpu_mib"] = max(self.peak["ours_gpu_mib"], ours)
                for i, v in g["gpu"].items():
                    self.peak["gpu_used_mib"][i] = max(self.peak["gpu_used_mib"].get(i, 0), v["used"])
                    self.peak["gpu_util_max"][i] = max(self.peak["gpu_util_max"].get(i, 0), v["util"])
            time.sleep(0.5)


def wait_http(url: str, timeout: float, proc: subprocess.Popen) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def page_count(pdf: str) -> int:
    import pypdfium2 as pdfium

    d = pdfium.PdfDocument(pdf)
    n = len(d)
    d.close()
    return n


def build_tasks(cfg: dict, run_dir: Path) -> list[dict]:
    samples = json.loads((HERE / "samples.json").read_text())[cfg.get("samples", "small")]
    tasks = []
    for s in samples:
        pdf = str(REPO / s["path"])
        n = page_count(pdf)
        first, last = 1, min(n, s.get("max_pages") or n)
        chunk = cfg.get("chunk", 0) if (last - first + 1) > cfg.get("chunk", 0) > 0 else 0
        ranges = [(a, min(a + chunk - 1, last)) for a in range(first, last + 1, chunk)] if chunk else [(first, last)]
        for a, b in ranges:
            pr = "" if (a, b) == (1, n) else f"{a}-{b}"
            tid = f"{s['id']}" + (f"_p{a}-{b}" if pr else "")
            tasks.append({"id": tid, "src": s["id"], "kind": s["kind"], "pdf": pdf, "page_range": pr,
                          "pages": b - a + 1, "expected": list(range(a - 1, b)),
                          "out": str(run_dir / "middle" / f"{tid}.json")})
    rep = cfg.get("repeat", 1)  # 처리량 측정용: 같은 표본을 여러 벌(산출 파일은 벌마다 따로)
    if rep > 1:
        tasks = [dict(t, id=f"{t['id']}_r{k}", out=t["out"].replace(".json", f"_r{k}.json")) for k in range(rep) for t in tasks]
    return tasks


def worker_env(env: dict, i: int, wgpu) -> dict:
    """worker_gpu 가 목록이면 워커마다 장치를 따로 준다("" = CPU)."""
    if isinstance(wgpu, str):
        return env
    g = wgpu[i % len(wgpu)]
    e = dict(env, CUDA_VISIBLE_DEVICES=g)
    if g == "":
        e["MINERU_DEVICE_MODE"] = "cpu"
    else:
        e.pop("MINERU_DEVICE_MODE", None)
    return e


class Worker:
    def __init__(self, i: int, env: dict, log_dir: Path):
        self.i = i
        env = worker_env(env, i, WGPU)
        self.log = open(log_dir / f"worker{i}.log", "ab")
        self.p = subprocess.Popen([str(PY), "-I", str(HERE / "worker.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=self.log, env=env, cwd=str(WORK),
                                  start_new_session=True)
        self.task = None
        self.deadline = None
        self.buf = b""

    def kill(self):
        try:
            os.killpg(self.p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.log.close()


STAGE = re.compile(r"(OCR-det|OCR-rec Predict|MFR Predict|Layout Predict|VLM Predict|Table[A-Za-z -]*?|Seal[A-Za-z -]*?): +100%\|[^|]*\| *(\d+)/\d+")
DROPPED = re.compile(r"PDF text block normalization: page_idx=\d+, bbox_fallback=(\d+), dropped=(\d+)")


def parse_logs(log_dir: Path) -> dict:
    """워커 로그에서 모델 단계별 처리 건수(진행 막대 100% 줄의 합 — tqdm 이 한 막대를 두 번 찍을 수 있어 상한값)와
    MinerU 정규화가 말없이 버린 블록 수를 센다."""
    stages: dict[str, int] = {}
    dropped = fallback = 0
    for f in log_dir.glob("worker*.log"):
        text = f.read_text(errors="replace").replace("\r", "\n")
        for m in STAGE.finditer(text):
            stages[m.group(1)] = stages.get(m.group(1), 0) + int(m.group(2))
        for d in DROPPED.finditer(text):
            fallback += int(d.group(1))
            dropped += int(d.group(2))
    return {"stage_items_upper": stages, "normalization_dropped_blocks": dropped, "bbox_fallback": fallback}


def main() -> int:
    global WGPU
    name, cfg = sys.argv[1], json.loads(sys.argv[2])
    WGPU = cfg.get("worker_gpu", "")
    run_dir = WORK / "runs" / name
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    (run_dir / "middle").mkdir(parents=True, exist_ok=True)
    env = base_env()
    th = str(cfg.get("threads", 4))
    if th != "-1":  # -1 = 상한 없음(비교용: MinerU·torch 기본값 그대로)
        env.update({"OMP_NUM_THREADS": th, "MKL_NUM_THREADS": th, "OPENBLAS_NUM_THREADS": th, "RAYON_NUM_THREADS": th,
                    "BENCH_TORCH_THREADS": th, "MINERU_INTRA_OP_NUM_THREADS": th, "MINERU_INTER_OP_NUM_THREADS": "1"})
    env.update({
                "MINERU_PDF_RENDER_THREADS": str(cfg.get("render_threads", 1)),
                "MINERU_PROCESSING_WINDOW_SIZE": str(cfg.get("window", 64)),
                "BENCH_TIER": cfg.get("tier", "flash"), "BENCH_MAX_CONC": str(cfg.get("max_conc", 100))})
    wgpu = cfg.get("worker_gpu", "")
    env["CUDA_VISIBLE_DEVICES"] = wgpu if isinstance(wgpu, str) else ""
    if wgpu == "":
        env["MINERU_DEVICE_MODE"] = "cpu"
    if cfg.get("virtual_vram"):
        env["MINERU_VIRTUAL_VRAM_SIZE"] = str(cfg["virtual_vram"])
    tasks = build_tasks(cfg, run_dir)
    summary = {"name": name, "cfg": cfg, "pages_total": sum(t["pages"] for t in tasks), "tasks": len(tasks),
               "gpu_before": gpu_snapshot()["gpu"]}
    roots: list[int] = []
    sampler = Sampler(roots)
    sampler.start()
    server = None
    t_all = time.time()
    try:
        if cfg.get("vlm"):
            v = cfg["vlm"]
            senv = dict(env, CUDA_VISIBLE_DEVICES=str(v.get("gpu", "0")), OMP_NUM_THREADS="1")
            senv.pop("MINERU_DEVICE_MODE", None)
            args = [str(KIT), "vlm-server", "--engine", "vllm", "--model", str(VLM_PATH), "--host", "127.0.0.1",
                    "--port", "30000", "--gpu-memory-utilization", str(v.get("util", 0.09)),
                    "--max-num-seqs", str(v.get("max_num_seqs", 64)), "--served-model-name", "mineru-vlm",
                    *v.get("extra", [])]
            slog = open(run_dir / "logs" / "vlm_server.log", "ab")
            t0 = time.time()
            server = subprocess.Popen(args, stdout=slog, stderr=subprocess.STDOUT, env=senv, cwd=str(WORK),
                                      start_new_session=True)
            roots.append(server.pid)
            ok = wait_http("http://127.0.0.1:30000/v1/models", 900, server)
            summary["vlm_startup_sec"] = round(time.time() - t0, 1)
            summary["vlm_server_ok"] = ok
            summary["vlm_server_gpu_mib"] = sum(
                m for pid, m in gpu_snapshot()["pid"].items()
                if pid in {server.pid, *[c.pid for c in psutil.Process(server.pid).children(recursive=True)]})
            if not ok:
                raise RuntimeError("VLM server failed to start (see logs/vlm_server.log)")
            env["BENCH_SERVER_URL"] = "http://127.0.0.1:30000"
        elif cfg.get("vlm_inproc"):
            env["BENCH_SERVER_URL"] = ""
            env["CUDA_VISIBLE_DEVICES"] = str(cfg.get("vlm_inproc_gpu", "0"))
            env.pop("MINERU_DEVICE_MODE", None)
        nw = cfg.get("workers", 4)
        t0 = time.time()
        workers = [Worker(i, env, run_dir / "logs") for i in range(nw)]
        roots.extend(w.p.pid for w in workers)
        sel = selectors.DefaultSelector()
        idle = []

        def register(w):
            os.set_blocking(w.p.stdout.fileno(), False)
            sel.register(w.p.stdout, selectors.EVENT_READ, w)

        for w in workers:
            register(w)
        queue = sorted(tasks, key=lambda t: -t["pages"])  # 긴 작업 먼저(꼬리 줄이기)
        results, restarts, ready_t = [], 0, None
        first_ready = {}
        out_f = open(run_dir / "results.jsonl", "w")
        pending = len(queue)
        while pending:
            for key, _ in sel.select(timeout=1.0):
                w = key.data
                chunk = w.p.stdout.read() or b""
                if not chunk and w.p.poll() is not None:
                    sel.unregister(w.p.stdout)
                    if w.task:
                        r = {"task": w.task["id"], "ok": False, "error": f"worker died rc={w.p.returncode}",
                             "sec": round(time.time() - w.started, 2)}
                        r.update({k: w.task[k] for k in ("src", "kind", "pages", "page_range")})
                        results.append(r)
                        out_f.write(json.dumps(r, ensure_ascii=False) + "\n")
                        pending -= 1
                    w.task = None
                    nwk = Worker(w.i, env, run_dir / "logs")
                    restarts += 1
                    roots.append(nwk.p.pid)
                    workers[w.i] = nwk
                    register(nwk)
                    continue
                w.buf += chunk
                while b"\n" in w.buf:
                    line, w.buf = w.buf.split(b"\n", 1)
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if msg.get("ready"):
                        first_ready.setdefault(w.i, round(time.time() - t0, 1))
                        ready_t = ready_t or time.time()
                        idle.append(w)
                        continue
                    msg.update({k: w.task[k] for k in ("src", "kind", "pages", "page_range")})
                    msg["pages_per_sec"] = round(w.task["pages"] / msg["sec"], 3) if msg.get("sec") else None
                    results.append(msg)
                    out_f.write(json.dumps(msg, ensure_ascii=False) + "\n")
                    out_f.flush()
                    pending -= 1
                    w.task = None
                    idle.append(w)
            # 제한 시간 넘긴 작업 → 멈춤으로 기록, 워커 재시작
            now = time.time()
            for w in list(workers):
                if w.task and now > w.deadline:
                    r = {"task": w.task["id"], "ok": False, "error": "timeout(hang)", "sec": round(now - w.started, 1)}
                    r.update({k: w.task[k] for k in ("src", "kind", "pages", "page_range")})
                    results.append(r)
                    out_f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    pending -= 1
                    try:
                        sel.unregister(w.p.stdout)
                    except Exception:
                        pass
                    w.kill()
                    nwk = Worker(w.i, env, run_dir / "logs")
                    restarts += 1
                    roots.append(nwk.p.pid)
                    workers[w.i] = nwk
                    register(nwk)
                    idle = [x for x in idle if x is not w]
            while idle and queue:
                w = idle.pop(0)
                if w.p.poll() is not None:
                    continue
                t = queue.pop(0)
                w.task, w.started = t, time.time()
                w.deadline = w.started + min(3600, cfg.get("timeout_base", 60) + cfg.get("timeout_per_page", 2) * t["pages"]
                                             + (300 if not first_ready else 0))
                w.p.stdin.write((json.dumps(t, ensure_ascii=False) + "\n").encode())
                w.p.stdin.flush()
        t_end = time.time()
        out_f.close()
        ok = [r for r in results if r.get("ok")]
        pages_ok = sum(r["pages"] for r in ok)
        summary.update({
            "wall_sec_total": round(t_end - t_all, 1),
            "worker_startup_sec": first_ready,
            "wall_sec_parse": round(t_end - (ready_t or t0), 1),
            "pages_ok": pages_ok,
            "pages_per_sec": round(pages_ok / (t_end - (ready_t or t0)), 3),
            "failed": [{"task": r["task"], "error": r.get("error")} for r in results if not r.get("ok")],
            "restarts": restarts,
            "page_idx_ok": all(r.get("page_idx_ok") for r in ok),
            "bbox_ok_min": min((r.get("bbox_ok_ratio") or 0) for r in ok) if ok else None,
            "not_in_layer_ratio_overall": round(sum(r["not_in_layer_ratio"] * r["out_chars"] for r in ok if r.get("out_chars"))
                                                / max(1, sum(r["out_chars"] for r in ok)), 5),
            "by_kind": {k: {"pages": sum(r["pages"] for r in ok if r["kind"] == k),
                            "sec_sum": round(sum(r["sec"] for r in ok if r["kind"] == k), 1)}
                        for k in sorted({r["kind"] for r in ok})},
        })
        for w in workers:
            try:
                w.p.stdin.close()
            except Exception:
                pass
    finally:
        sampler.stop.set()
        time.sleep(0.6)
        summary["peak"] = sampler.peak
        cs = sampler.cpu_series
        summary["cpu_percent_mean"] = round(sum(cs) / len(cs), 1) if cs else None
        summary["cpu_percent_max"] = round(max(cs), 1) if cs else None
        for pid in roots:
            try:
                os.killpg(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        # 우리 프로세스가 GPU 를 다 놓을 때까지 기다린 뒤 「후」 상태를 잰다
        for _ in range(60):
            alive = [pid for pid in sampler.cache if psutil.pid_exists(pid)]
            if not alive:
                break
            time.sleep(0.5)
        time.sleep(2)
        summary["gpu_after"] = gpu_snapshot()["gpu"]
        summary["logs"] = parse_logs(run_dir / "logs")
        (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
        print(json.dumps({k: summary.get(k) for k in ("name", "pages_total", "pages_ok", "pages_per_sec", "wall_sec_parse",
                                                      "failed", "restarts", "page_idx_ok", "not_in_layer_ratio_overall",
                                                      "peak", "vlm_startup_sec", "vlm_server_gpu_mib",
                                                      "cpu_percent_mean", "logs")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
