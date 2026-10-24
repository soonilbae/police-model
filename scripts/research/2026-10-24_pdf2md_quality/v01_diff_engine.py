"""pdf2md 두 산출물(같은 표본·같은 도구 코드, 엔진 판만 다름)의 문서별 차이 — 읽기만(제품 import 없음).
사용: v01_diff_engine.py --pair <옛> <새> [--pair …] --out-dir <dir>
문서마다: 결과(정상/일부 쪽 뺌/실패…)·남긴 쪽·블록 종류 수·쪽 부속 역할 수·걷어낸 글자·표 수·표 칸(빈 칸)·본문 글자 diff 비율·격리 사유.
본문 diff = md 를 줄로 맞춘 뒤 바뀐 줄 덩어리만 글자 단위로 다시 맞춤 → (안 맞은 글자 옛+새)/(옛 글자+새 글자)."""
import argparse, difflib, hashlib, html, io, json, re, sys
from collections import Counter
from pathlib import Path
import zstandard

HUMAN = {"text": "정상", "mixed": "일부 쪽 뺌", "engine_error": "변환 실패(엔진·검사)", "garbled": "글자 깨짐",
         "scan_only": "스캔본", "empty": "빈 문서", "encrypted": "암호", "timeout": "시간 초과", "unopenable": "열 수 없음"}
CELL = re.compile(r"<t([dh])\b[^>]*>(.*?)</t\1>", re.S)
TAG = re.compile(r"<[^>]+>")
MARK = re.compile(r"<!-- page: \d+ -->\n?")

def records(art):
    out = {}
    for sh in sorted((Path(art) / "documents").glob("shard_*.jsonl.zst")):
        with sh.open("rb") as fh:
            t = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        for ln in t.splitlines():
            if ln.strip():
                r = json.loads(ln); out[r["id"]] = r
    return out

def outcome(r):  # scripts/pilot/pdf2md_report.py outcome() 와 같은 규칙(사본)
    tri = r.get("triage") or {}; ex = tri.get("exclude_reason"); q = r.get("quality") or {}
    code = ((r.get("failure") or {}).get("code") or "").split(":", 1)[0]
    if ex is None: return "mixed" if r.get("pages_excluded") else "text"
    if ex == "ocr_only": return q.get("file_class") or "scan_only"
    if ex == "near_empty": return "empty"
    if ex == "encrypted": return "encrypted"
    if ex == "conversion_timeout": return "timeout"
    return "engine_error" if code in ("engine_error", "doc_check") else "unopenable"

def cells(md, tables):
    n = e = 0
    for t in tables:
        seg = md[t["start_char"]:t["end_char"]]
        for _, inner in CELL.findall(seg):
            n += 1; e += (html.unescape(TAG.sub("", inner)).strip() == "")
    return n, e

def feat(r):
    q = r.get("quality") or {}; md = r.get("md") or ""
    n, e = cells(md, r.get("tables") or [])
    return {"outcome": outcome(r), "pages_total": r.get("pages_total") or 0, "pages_kept": len(r.get("page_map") or []),
            "pages_excluded": Counter(x["reason"] for x in r.get("pages_excluded") or []),
            "blocks": len(r.get("blocks") or []), "kinds": Counter(b.get("kind") for b in r.get("blocks") or []),
            "parts": Counter(p.get("role") for p in r.get("page_parts") or []),
            "chars_stripped": q.get("chars_stripped") or 0, "body_chars": q.get("body_chars") or 0,
            "tables": len(r.get("tables") or []), "cells": n, "empty_cells": e, "cells_rec": sum(t.get("cells") or 0 for t in r.get("tables") or []),
            "failure": (r.get("failure") or {}).get("code"), "failure_detail": (r.get("failure") or {}).get("detail"),
            "flags": sorted((r.get("triage") or {}).get("flags") or []),
            "md_sha": hashlib.sha256(md.encode()).hexdigest()[:12], "md": MARK.sub("", md)}

def chardiff(a, b):
    if a == b: return 0, 0
    la, lb = a.split("\n"), b.split("\n")
    sm = difflib.SequenceMatcher(None, la, lb, autojunk=False)
    ua = ub = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal": continue
        A, B = "\n".join(la[i1:i2]), "\n".join(lb[j1:j2])
        if op == "replace" and len(A) * len(B) < 4e8:
            m = sum(x.size for x in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks())
        else:
            m = 0
        ua += len(A) - m; ub += len(B) - m
    return ua, ub

def kdiff(a, b):
    return {k: [a.get(k, 0), b.get(k, 0)] for k in sorted(set(a) | set(b)) if a.get(k, 0) != b.get(k, 0)}

def run(old, new):
    O, N = records(old), records(new); rows = []
    for i in sorted(set(O) | set(N)):
        if i not in O or i not in N:
            rows.append({"id": i, "only": "old" if i in O else "new"}); continue
        a, b = feat(O[i]), feat(N[i]); ua, ub = chardiff(a["md"], b["md"]); den = len(a["md"]) + len(b["md"])
        rows.append({"id": i, "outcome": [HUMAN.get(a["outcome"], a["outcome"]), HUMAN.get(b["outcome"], b["outcome"])],
                     "pages_kept": [a["pages_kept"], b["pages_kept"]], "pages_total": b["pages_total"],
                     "pages_excluded": kdiff(a["pages_excluded"], b["pages_excluded"]),
                     "blocks": [a["blocks"], b["blocks"]], "kinds": kdiff(a["kinds"], b["kinds"]), "parts": kdiff(a["parts"], b["parts"]),
                     "chars_stripped": [a["chars_stripped"], b["chars_stripped"]], "body_chars": [a["body_chars"], b["body_chars"]],
                     "tables": [a["tables"], b["tables"]], "cells": [a["cells"], b["cells"]], "empty_cells": [a["empty_cells"], b["empty_cells"]],
                     "cells_rec": [a["cells_rec"], b["cells_rec"]],
                     "failure": [a["failure"], b["failure"]], "failure_detail": [a["failure_detail"], b["failure_detail"]],
                     "flags": [a["flags"], b["flags"]], "md_same": a["md_sha"] == b["md_sha"],
                     "md_chars": [len(a["md"]), len(b["md"])], "diff_chars": [ua, ub], "diff_ratio": round((ua + ub) / den, 6) if den else 0.0,
                     "_kinds_ab": [a["kinds"], b["kinds"]], "_parts_ab": [a["parts"], b["parts"]]})
    return rows

def summ(rows):
    s = {"docs": len(rows), "md_identical": 0, "outcome_old": Counter(), "outcome_new": Counter(), "outcome_changed": 0}
    tot = Counter(); ko, kn, po, pn = Counter(), Counter(), Counter(), Counter()
    for r in rows:
        if "only" in r: s.setdefault("only", []).append(r); continue
        s["md_identical"] += r["md_same"]; s["outcome_old"][r["outcome"][0]] += 1; s["outcome_new"][r["outcome"][1]] += 1
        s["outcome_changed"] += r["outcome"][0] != r["outcome"][1]
        for k in ("pages_kept", "blocks", "chars_stripped", "body_chars", "tables", "cells", "empty_cells", "md_chars", "diff_chars"):
            tot[k + "_old"] += r[k][0]; tot[k + "_new"] += r[k][1]
        tot["pages_total"] += r["pages_total"]
        ko.update(r["_kinds_ab"][0]); kn.update(r["_kinds_ab"][1]); po.update(r["_parts_ab"][0]); pn.update(r["_parts_ab"][1])
    s.update(tot)
    s["diff_ratio_all"] = round((tot["diff_chars_old"] + tot["diff_chars_new"]) / max(1, tot["md_chars_old"] + tot["md_chars_new"]), 6)
    s["empty_share"] = [round(tot["empty_cells_old"] / max(1, tot["cells_old"]), 4), round(tot["empty_cells_new"] / max(1, tot["cells_new"]), 4)]
    s["kinds"] = kdiff(ko, kn); s["parts"] = kdiff(po, pn)
    s["docs_changed"] = sum(1 for r in rows if "only" not in r and not r["md_same"])
    s["diff_ratio_dist"] = sorted((r["diff_ratio"] for r in rows if "only" not in r), reverse=True)[:10]
    s["quarantined"] = [[r["id"], r["failure"]] for r in rows if "only" not in r and (r["failure"][0] or r["failure"][1])]
    for k in ("outcome_old", "outcome_new"): s[k] = dict(s[k])
    return s

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pair", nargs=2, action="append", required=True); ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(); od = Path(a.out_dir); od.mkdir(parents=True, exist_ok=True); allsum = {}
    with open(od / "diff_docs.jsonl", "w", encoding="utf-8") as f:
        for old, new in a.pair:
            name = json.loads((Path(new) / "manifest.json").read_text())["name"]
            rows = run(old, new); allsum[name] = {"old": old, "new": new, **summ(rows)}
            for r in rows:
                f.write(json.dumps({"source": name, **{k: v for k, v in r.items() if not k.startswith("_")}}, ensure_ascii=False) + "\n")
    (od / "diff_summary.json").write_text(json.dumps(allsum, ensure_ascii=False, indent=1))
    print(json.dumps(allsum, ensure_ascii=False, indent=1)[:6000])
