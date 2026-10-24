"""v1 s01_acquire 실행 기록(manifest.json·run.log)에서 PDF 변환 실패·중단을 뽑는다 (읽기 전용).
출력: 실행별 상태·실패 원문 첫 줄·분류 키워드, 그리고 run.log 의 PDF 관련 사건 줄 집계."""
import json, glob, re, sys, os
from collections import Counter, defaultdict
ROOT = "/DATA/artifacts/s01_acquire"
KEYS = {
    "mineru_timeout_internal": r"Timed out waiting for result",
    "our_timeout": r"mineru 시간초과",
    "mineru_fail": r"mineru 실패",
    "no_middle_json": r"middle\.json 을 내지 않았다",
    "page_needs_decision": r"page_needs_decision",
    "chunk_fail_isolate": r"조각 실패",
    "single_page_retry": r"홀로 실패",
    "quarantine_file": r"\[격리\]",
    "page_dropped": r"\[면 탈락\]",
    "excluded": r"\[제외\]",
    "cuda_oom": r"CUDA out of memory|OutOfMemoryError|OOM",
    "tensor_shape": r"expanded size of the tensor",
    "glibcxx": r"GLIBCXX|libstdc\+\+",
    "unclassified_halt": r"미분류 실패",
    "transient_retry": r"transient",
    "pinned_mismatch": r"파서 고정값과 다르다",
    "weights_missing": r"가중치 리비전을 찾지 못했다",
    "file_not_found": r"FileNotFoundError",
    "heartbeat_dead": r"죽은 것으로 본다",
    "chunked": r"나눠 부른다",
    "cache_resumed": r"지난 실행분|resumed_from_cache",
    "killed": r"Killed|SIGKILL|signal 9",
}
runs = []
ev_lines = Counter()
ev_runs = defaultdict(set)
examples = {}
for d in sorted(glob.glob(f"{ROOT}/*/")):
    rid = os.path.basename(d.rstrip("/"))
    man = {}
    try:
        man = json.load(open(d + "manifest.json"))
    except Exception:
        pass
    fail = (man.get("failure") or {})
    ftxt = (fail.get("text") or "") if isinstance(fail, dict) else str(fail)
    log = ""
    if os.path.exists(d + "run.log"):
        log = open(d + "run.log", encoding="utf-8", errors="replace").read()
    if "pdf_parse" not in log and "mineru" not in ftxt and "pdf_parse" not in json.dumps(man.get("notes") or "", ensure_ascii=False):
        continue
    hit = []
    for k, pat in KEYS.items():
        n_log = len(re.findall(pat, log))
        n_f = len(re.findall(pat, ftxt))
        if n_log or n_f:
            hit.append(k)
            ev_lines[k] += n_log
            ev_runs[k].add(rid)
            if k not in examples:
                src = log if n_log else ftxt
                m = re.search(pat, src)
                s = src.rfind("\n", 0, m.start()) + 1
                e = src.find("\n", m.end())
                examples[k] = f"{rid}/{'run.log' if n_log else 'manifest.json#failure'}: " + src[s:e if e > 0 else None][:260]
    first = ftxt.strip().splitlines()[0][:220] if ftxt.strip() else ""
    runs.append({"run": rid, "status": man.get("status"), "failure_class": fail.get("class") if isinstance(fail, dict) else None,
                 "failure_first_line": first, "events": hit})
out = {"runs": runs,
       "event_line_counts": dict(ev_lines),
       "event_run_counts": {k: len(v) for k, v in ev_runs.items()},
       "examples": examples}
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
