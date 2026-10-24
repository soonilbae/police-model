"""pmodel_ingest register 프로세스 나무의 RSS 합을 1초마다 재서 원천(--source)별 최댓값을 적는다(워커 포함 — /usr/bin/time 의
최대 RSS 는 가장 큰 프로세스 하나라 워커 합이 아님). 사용: python3 rss_sampler.py <출력.json> <초 상한>"""
import json, os, sys, time
from pathlib import Path

def procs():
    out = {}
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            st = (p / "stat").read_text().rsplit(")", 1)[1].split()
            ppid = int(st[1])
            rss = int((p / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
            cmd = (p / "cmdline").read_bytes().split(b"\0")
            out[int(p.name)] = (ppid, rss, [c.decode(errors="replace") for c in cmd], p)
        except (OSError, IndexError, ValueError):
            continue
    return out

res, path, limit, t0 = {}, Path(sys.argv[1]), float(sys.argv[2]), time.time()
while time.time() - t0 < limit:
    ps = procs()
    kids = {}
    for pid, (pp, _r, _c, _p) in ps.items():
        kids.setdefault(pp, []).append(pid)
    for pid, (_pp, _r, cmd, _p) in ps.items():
        if "pmodel_ingest" in cmd and "register" in cmd and "--source" in cmd and cmd[0].endswith("python") or (
                "pmodel_ingest" in cmd and "register" in cmd and "--source" in cmd and "python" in cmd[0]):
            src = cmd[cmd.index("--source") + 1]
            stack, tot, pss, n = [pid], 0, 0, 0
            while stack:
                x = stack.pop()
                if x in ps:
                    tot += ps[x][1]
                    try:
                        for ln in (ps[x][3] / "smaps_rollup").read_text().splitlines():
                            if ln.startswith("Pss:"):
                                pss += int(ln.split()[1]) * 1024
                    except OSError:
                        pass
                n += 1
                stack += kids.get(x, [])
            r = res.setdefault(src, {"max_rss_sum_bytes": 0, "max_pss_sum_bytes": 0, "max_procs": 0, "samples": 0})
            r["samples"] += 1
            r["max_rss_sum_bytes"] = max(r["max_rss_sum_bytes"], tot)
            r["max_pss_sum_bytes"] = max(r["max_pss_sum_bytes"], pss)
            r["max_procs"] = max(r["max_procs"], n)
    path.write_text(json.dumps(res, indent=1))
    time.sleep(1)
