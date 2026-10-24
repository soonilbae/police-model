# SPDX-License-Identifier: Apache-2.0
"""pdf2md 파일럿 보고(docs/tools/pdf2md.md §5.5) → work/pdf2md-pilot/<YYYY-MM-DD>/REPORT.md · report.json.

    uv run --offline --frozen python -I scripts/pilot/pdf2md_report.py --artifacts <md_docs 산출물 디렉터리> … [--date YYYY-MM-DD]

원천 × 등급(flash·standard) 표로, 산출물의 measures.json·레코드(documents/shard_*.jsonl.zst)·resolved_config.yaml 에서 센다
(손으로 세지 않음). 층은 선정 목록(recipes/police/pilots/pdf2md_pilot_2026-10.tsv)에서 경로로 찾는다. census 는 이 스크립트만 읽고
두 곳에만 쓴다 — 층 모집단 수(층 가중 외삽)와 「census 판정과 다른 파일」 목록. census 가 없으면 그 두 칸은 null(이유 적음).
값이 없으면 0 이 아니라 null(「재지 않음」). 판정하지 않는다 — 수치만(등급 결정은 사람).
같은 원천·등급 산출물이 둘이면 덮지 않고 결정성(content_id) 비교에 쓴다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import zstandard

MARKER = re.compile(r"<!-- page: (\d+)")
CENSUS_REL = "work/research/2026-10-23_pdf_census/census_files.jsonl"
PROBE_REL = "work/research/2026-10-23_v1_pdf_conversion/s07_kci_layout_probe.jsonl"
# §2.2.1 「census 이름 ↔ pdf2md 사유 대응」의 사람 이름
HUMAN = {
    "text": "정상",
    "mixed": "일부 쪽 뺌",
    "scan_only": "스캔본",
    "garbled": "글자 깨짐",
    "hangul_missing": "한글 빠짐",
    "prior_ocr_only": "이전 선별에서 뺀 스캔본",
    "image_only": "그림 파일",
    "empty": "빈 문서",
    "unopenable": "열리지 않음",
    "encrypted": "암호(열람 제한)",
    "engine_error": "변환 실패(엔진·검사)",
    "timeout": "시간 초과",
}
CENSUS_OK = {
    "text": {"text"},
    "mixed": {"mixed"},
    "scan_only": {"scan_only"},
    "garbled": {"garbled", "hangul_missing"},
    "empty": {"empty"},
    "broken": {"unopenable", "encrypted"},
}
# §2.2.1 쪽 사유 표의 뜻(사람에게 보이는 이름)
REASON_KO = {
    "scan_image": "스캔·그림 쪽(글자가 그림 속에 있음)",
    "ocr_layer": "스캔 위 투명 글자층 쪽",
    "vector_only": "글자가 윤곽선으로 된 쪽·도표",
    "garbled": "글자가 깨진 쪽",
    "page_error": "읽다가 오류가 난 쪽",
    "engine_failed": "변환 엔진이 처리하지 못한 쪽",
    "ocr_only_file": "파일째 빠진 파일의 나머지 쪽",
}
# census 판정 이름 → 사람 이름(§2.2.1 대응표)
CENSUS_KO = {
    "text": "정상",
    "mixed": "일부 쪽 뺌",
    "scan_only": "스캔본",
    "garbled": "글자 깨짐·한글 빠짐",
    "empty": "빈 문서",
    "broken": "열리지 않음",
}
SOURCE_KO = {
    "kci": "KCI 논문",
    "police_manual": "경찰 매뉴얼",
    "police_textbook": "경찰대학 교재",
    "police_investigation_textbook": "수사 교재",
}


def _select_module(repo: Path):
    spec = importlib.util.spec_from_file_location(
        "pdf2md_select", repo / "scripts/pilot/pdf2md_select.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_json_body(p: Path) -> dict:
    """resolved_config.yaml(머리 주석 + JSON 본문)."""
    return json.loads(
        "\n".join(ln for ln in p.read_text(encoding="utf-8").splitlines() if not ln.startswith("#"))
    )


def records(art: Path) -> list[dict]:
    out = []
    for shard in sorted((art / "documents").glob("shard_*.jsonl.zst")):
        with shard.open("rb") as fh:
            text = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(line) for line in text.splitlines() if line.strip()]
    return out


def selection(path: Path) -> dict[str, dict[str, str]]:
    sel: dict[str, dict[str, str]] = {}
    header: list[str] | None = None
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            cols = line.split("\t")
            if header is None:
                header = cols
                continue
            d = dict(zip(header, cols, strict=False))
            sel[d["path"]] = {
                "source": d["source"],
                "stratum": d["stratum"],
                "script": d.get("script", ""),
            }
    return sel


def outcome(rec: dict) -> str:
    tri = rec.get("triage") or {}
    ex = tri.get("exclude_reason")
    q = rec.get("quality") or {}
    code = ((rec.get("failure") or {}).get("code") or "").split(":", 1)[0]
    if ex is None:
        return "mixed" if rec.get("pages_excluded") else "text"
    if ex == "ocr_only":
        return q.get("file_class") or "scan_only"
    if ex == "near_empty":
        return "empty"
    if ex == "encrypted":
        return "encrypted"
    if ex == "conversion_timeout":
        return "timeout"
    return "engine_error" if code in ("engine_error", "doc_check") else "unopenable"


def _ratio(a: float | None, b: float | None) -> float | None:
    return None if a is None or not b else round(a / b, 4)


def hours(sec: float | None) -> str:
    if sec is None:
        return "null(재지 않음)"
    m = int(round(sec / 60))
    return (
        f"약 {m // 60}시간 {m % 60}분"
        if m >= 60
        else (f"약 {m}분" if m >= 1 else f"약 {sec:.0f}초")
    )


def page_flags(rec: dict) -> Counter:
    return Counter(f for it in rec.get("page_map") or [] for f in it.get("flags") or [])


def summarize(
    art: Path, sel: dict[str, dict[str, str]], census: dict[str, dict] | None
) -> dict[str, Any]:
    rc = read_json_body(art / "resolved_config.yaml")
    man = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    params = rc.get("params", {})
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    recs = records(art)
    paths = [r["source_id"][4:] for r in recs]
    srcs = Counter(sel.get(p, {}).get("source") or params.get("source") or "?" for p in paths)
    source = params.get("source") or (srcs.most_common(1)[0][0] if srcs else "?")
    outs = [outcome(r) for r in recs]
    n = len(recs)
    pages_total = sum(r.get("pages_total") or 0 for r in recs)
    pages_kept = sum(len(r.get("page_map") or []) for r in recs)
    pages_ex = Counter(x["reason"] for r in recs for x in r.get("pages_excluded") or [])
    flags = sum((page_flags(r) for r in recs), Counter())
    markers_ok = sum(
        1
        for r in recs
        if [int(m) for m in MARKER.findall(r.get("md") or "")]
        == [it["page"] for it in r.get("page_map") or []]
    )
    strata: dict[str, dict[str, Any]] = {}
    per_doc: dict[str, dict[str, Any]] = {}
    kinds = Counter()
    for r, p, o in zip(recs, paths, outs, strict=True):
        st = sel.get(p, {}).get("stratum", "?")
        q = r.get("quality") or {}
        f = page_flags(r)
        b = strata.setdefault(
            st,
            {
                "files": 0,
                "outcomes": Counter(),
                "pages_total": 0,
                "pages_excluded": 0,
                "respaced": 0,
                "spacing_fail": 0,
                "column_order_suspect": 0,
            },
        )
        b["files"] += 1
        b["outcomes"][o] += 1
        b["pages_total"] += r.get("pages_total") or 0
        b["pages_excluded"] += len(r.get("pages_excluded") or [])
        for k in ("respaced", "spacing_fail", "column_order_suspect"):
            b[k] += f.get(k, 0)
        bk = Counter(blk.get("kind") for blk in r.get("blocks") or [])
        kinds.update(bk)
        per_doc[p] = {
            "stratum": st,
            "outcome": o,
            "body_chars": q.get("body_chars"),
            "chars_stripped": q.get("chars_stripped"),
            "pages_total": r.get("pages_total") or 0,
            "pages_kept": len(r.get("page_map") or []),
            "pages_excluded": len(r.get("pages_excluded") or []),
            "kinds": bk,
            "blocks": len(r.get("blocks") or []),
            "content_sha256": q.get("content_sha256"),
            "id": r.get("id"),
            "record_sha256": hashlib.sha256(
                json.dumps(r, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest(),
        }
    for b in strata.values():
        b["converted"] = b["outcomes"].get("text", 0) + b["outcomes"].get("mixed", 0)
        b["success_rate"] = _ratio(b["converted"], b["files"])
        b["outcomes"] = {HUMAN.get(k, k): v for k, v in sorted(b["outcomes"].items())}
    triage_only = {s for (src, s) in SELECT.TRIAGE_ONLY_STRATA if src == source}
    main_docs = [d for d in per_doc.values() if d["stratum"] not in triage_only]
    conv_main = sum(1 for d in main_docs if d["outcome"] in ("text", "mixed"))
    cs = meas.get("pdf2md.chars_stripped") or {}
    denom = round(cs["total"] / cs["share"]) if cs.get("share") else None
    wall = meas.get("pdf2md.wall_seconds")
    ext = meas.get("pdf2md.extrapolated_full") or {}
    sample = meas.get("pdf2md.sample") or {}
    tc = meas.get("pdf2md.table_cells") or {}
    differs = []
    if census is not None:
        for p, d in per_doc.items():
            c = census.get(p)
            if c is None:
                continue
            ok = CENSUS_OK.get("broken" if c.get("status") != "ok" else c.get("verdict"), set())
            if d["outcome"] not in ok:
                differs.append(
                    {
                        "path": p,
                        "stratum": SELECT.STRATUM_KO.get(d["stratum"], d["stratum"]),
                        "census": CENSUS_KO.get(c.get("verdict"), c.get("verdict"))
                        if c.get("status") == "ok"
                        else CENSUS_KO["broken"],
                        "census_code": c.get("verdict")
                        if c.get("status") == "ok"
                        else f"broken:{c.get('status')}",
                        "pdf2md": HUMAN.get(d["outcome"], d["outcome"]),
                    }
                )
    return {
        "artifact": str(art),
        "content_id": man.get("content_id"),
        "derivation_key": man.get("derivation_key"),
        "source": source,
        "tier": params.get("tier"),
        "engine": params.get("engine"),
        "engine_versions": (meas.get("pdf2md.engine") or {}).get("versions"),
        "records": n,
        "outcomes": {HUMAN.get(k, k): v for k, v in sorted(Counter(outs).items())},
        "success": {
            "all": {
                "converted": outs.count("text") + outs.count("mixed"),
                "files": n,
                "rate": _ratio(outs.count("text") + outs.count("mixed"), n),
            },
            "excluding_triage_strata": {
                "converted": conv_main,
                "files": len(main_docs),
                "rate": _ratio(conv_main, len(main_docs)),
                "excluded_strata": sorted(SELECT.STRATUM_KO.get(s, s) for s in triage_only),
            },
        },
        "census_differs": differs if census is not None else None,
        "prior_ocr_flagged": {
            "files": sum(
                1 for r in recs if "prior_ocr_only" in ((r.get("triage") or {}).get("flags") or [])
            ),
            "excluded_by_it": outs.count("prior_ocr_only"),
            # 되살아난 파일(사람 결정 Q2-118 재료) = 2026-10-15 선별이 OCR 전용으로 뺐는데(census prior_fix = ocr)
            # 이번에는 변환되어 남는 파일. census 가 없으면 null
            "revived": None
            if census is None
            else sum(
                1
                for p, o in zip(paths, outs, strict=True)
                if (census.get(p) or {}).get("prior_fix") == "ocr" and o in ("text", "mixed")
            ),
            "prior_marked_in_sample": None
            if census is None
            else sum(1 for p in paths if (census.get(p) or {}).get("prior_fix") == "ocr"),
            "note": "옛 OCR 표지 규칙에 걸린 파일(flag) — 그중 새 규칙으로는 남았을 파일만 그 표지로 빠짐(D2-0190 ③). "
            "revived = 그때 OCR 전용으로 뺐는데 이번에 남는 파일(Q2-118)",
        },
        "pages": {
            "total": pages_total,
            "kept": pages_kept,
            "excluded": {
                k: {"meaning": REASON_KO.get(k, k), "pages": v, "share": _ratio(v, pages_total)}
                for k, v in sorted(pages_ex.items())
            },
        },
        "respace": {
            "measure": meas.get("pdf2md.respace"),
            "page_flags": {k: flags.get(k, 0) for k in ("respaced", "spacing_fail")},
            "spacing_lost_stratum": strata.get("spacing_lost"),
        },
        "column_order": {
            "measure": meas.get("pdf2md.column_order"),
            "page_flags": flags.get("column_order_suspect", 0),
            "two_column_stratum": strata.get("two_column"),
        },
        "by_stratum": {SELECT.STRATUM_KO.get(k, k): v for k, v in sorted(strata.items())},
        "markers_match_docs": {"ok": markers_ok, "docs": n, "share": _ratio(markers_ok, n)},
        "chars_stripped": {
            "total": cs.get("total"),
            "engine_nonspace_chars": denom,
            "share": cs.get("share"),
            "share_text_blocks": cs.get("share_text_blocks"),
            "by_kind_share": {
                k: _ratio(v, denom) for k, v in sorted((cs.get("by_kind") or {}).items())
            },
            "note": None
            if denom
            else "걷어낸 글자 0 이라 분모(엔진 출력 공백 아닌 글자)를 measure 에서 되살릴 수 없음",
        },
        "table_cells": {
            "tables": tc.get("tables"),
            "cells": tc.get("cells"),
            "empty_cells": tc.get("empty_cells"),
            "empty_share": _ratio(tc.get("empty_cells"), tc.get("cells")),
        }
        if tc
        else None,
        "parts": meas.get("pdf2md.parts"),
        "reference_blocks": kinds.get("reference", 0),
        "block_kinds": dict(kinds),
        "speed": {
            "pages_per_second": _ratio(pages_kept, wall),
            "wall_seconds": wall,
            "gpu_seconds": meas.get("pdf2md.gpu_seconds"),
            "peak_rss_mb": meas.get("pdf2md.peak_rss_mb"),
        },
        "extrapolated_full": {
            "measure": meas.get("pdf2md.extrapolated_full"),
            "wall_human": hours(ext.get("wall_seconds")),
            "located": {"files": sample.get("files_located"), "bytes": sample.get("bytes_located")}
            if sample
            else None,
        },
        "doc_check_failures": meas.get("pdf2md.doc_check_failures"),
        "engine_runs": meas.get("pdf2md.engine_runs"),
        "_per_doc": per_doc,
    }


def weighted(
    s: dict, pop: dict[tuple[str, str], int] | None, census_in_scope: int | None
) -> dict[str, Any]:
    """층 가중 보정(§5.5): 가중 = 층 모집단 수 / 층 표본 수. 쪽/초는 문서별 시간이 산출물에 없어 가중해도 비가중과 같음(null)."""
    docs = s["_per_doc"].values()
    rate = s["speed"]["pages_per_second"]

    def agg(wfun):
        tot = sum(wfun(d) * d["pages_total"] for d in docs)
        ex = sum(wfun(d) * d["pages_excluded"] for d in docs)
        kept = sum(wfun(d) * d["pages_kept"] for d in docs)
        st = [d for d in docs if d["chars_stripped"] is not None and d["body_chars"] is not None]
        sn = sum(wfun(d) * d["chars_stripped"] for d in st)
        sd = sum(wfun(d) * (d["chars_stripped"] + d["body_chars"]) for d in st)
        sec = kept / rate if rate else None
        return {
            "pages_excluded_share": _ratio(ex, tot),
            "chars_stripped_share_approx": _ratio(sn, sd),
            "pages_kept": round(kept, 1),
            "time_seconds": round(sec, 1) if sec is not None else None,
            "time_human": hours(sec),
        }

    out: dict[str, Any] = {
        "unweighted": agg(lambda d: 1.0),
        "pages_per_second": {
            "unweighted": rate,
            "weighted": None,
            "note": "산출물에 문서별 시간이 없어 층 가중 쪽/초를 따로 셀 수 없음",
        },
    }
    if pop is None:
        out["weighted"] = None
        out["note"] = f"census 가 없어 층 모집단을 셀 수 없음({CENSUS_REL})"
        return out
    nst = Counter(d["stratum"] for d in docs)
    w = {st: pop.get((s["source"], st), 0) / k for st, k in nst.items() if k}
    out["weights"] = {
        SELECT.STRATUM_KO.get(k, k): {
            "population": pop.get((s["source"], k), 0),
            "sample": nst[k],
            "weight": round(v, 2),
        }
        for k, v in sorted(w.items())
    }
    out["weighted"] = agg(lambda d: w.get(d["stratum"], 0.0))
    out["weighted"]["note"] = (
        "모집단 = §5.4 층 조건을 census(원천 위치 전체)에 적용한 수 — 어느 층에도 안 드는 파일은 빠짐"
        + (
            " · KCI 2단 층의 모집단은 s07 쪽 구조 탐침 표본(약 600편) 안에서만 세므로 작게 잡힘 — 나머지 2단 논문은 아래 층에 듦"
            if s["source"] == "kci"
            else ""
        )
    )
    n = len(s["_per_doc"])
    wall = s["speed"]["wall_seconds"]
    if s["source"] == "kci" and census_in_scope and wall:
        sec = wall / n * census_in_scope
        out["kci_in_scope_linear"] = {
            "files": census_in_scope,
            "time_seconds": round(sec, 1),
            "time_human": hours(sec),
            "note": "census 범위 안(관련성) KCI 수 × 표본 파일당 시간",
        }
    return out


def determinism(runs: list[dict]) -> dict[str, Any]:
    a, b = runs[0], runs[1]
    if Path(a["artifact"]).resolve() == Path(b["artifact"]).resolve():
        return {
            "runs": [a["content_id"], b["content_id"]],
            "same_artifact": True,
            "same_content_id": None,
            "same_derivation_key": None,
            "docs_differ": None,
            "block_count_abs_diff": None,
            "differ": [],
            "note": "비교 아님(같은 산출물을 두 번 넣음) — 두 번째 실행의 산출물을 따로 주십시오",
        }
    same = a["content_id"] == b["content_id"]
    diff_docs, block_diff = [], 0
    if not same:
        for p in sorted(set(a["_per_doc"]) | set(b["_per_doc"])):
            x, y = a["_per_doc"].get(p), b["_per_doc"].get(p)
            if x is None or y is None or x["record_sha256"] != y["record_sha256"]:
                d = abs((x or {}).get("blocks", 0) - (y or {}).get("blocks", 0))
                block_diff += d
                diff_docs.append(
                    {"path": p, "blocks": [(x or {}).get("blocks"), (y or {}).get("blocks")]}
                )
    return {
        "runs": [r["content_id"] for r in runs],
        "same_artifact": False,
        "same_content_id": same,
        "same_derivation_key": a["derivation_key"] == b["derivation_key"],
        "note": None
        if a["derivation_key"] == b["derivation_key"]
        else "두 실행의 derivation_key 가 다름(도구 판·파라미터·입력이 다름) — 결정성 비교가 아님",
        "docs_differ": len(diff_docs),
        "block_count_abs_diff": block_diff,
        "differ": diff_docs[:20],
    }


def tier_diff(a: dict, b: dict, top: int = 5) -> dict[str, Any]:
    rows = []
    for p in sorted(set(a["_per_doc"]) & set(b["_per_doc"])):
        x, y = a["_per_doc"][p]["body_chars"], b["_per_doc"][p]["body_chars"]
        if x is None or y is None:
            continue
        ka, kb = a["_per_doc"][p]["kinds"], b["_per_doc"][p]["kinds"]
        kd = {k: kb.get(k, 0) - ka.get(k, 0) for k in set(ka) | set(kb)}
        rows.append(
            {
                "path": p,
                "stratum": SELECT.STRATUM_KO.get(a["_per_doc"][p]["stratum"], "?"),
                "body_chars": [x, y],
                "diff": y - x,
                "kind_diff": {k: v for k, v in sorted(kd.items()) if v},
            }
        )
    rows.sort(key=lambda r: (-abs(r["diff"]), r["path"]))
    return {
        "docs": len(rows),
        "body_chars_sum": [
            sum(r["body_chars"][0] for r in rows),
            sum(r["body_chars"][1] for r in rows),
        ],
        "block_kinds": [a["block_kinds"], b["block_kinds"]],
        "top": rows[:top],
    }


def fmt(v: Any) -> str:
    return "null(재지 않음)" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))


def js(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def render_md(rep: dict) -> str:
    out = [
        f"# pdf2md 파일럿 보고 — {rep['date']}",
        "",
        "> scripts/pilot/pdf2md_report.py 가 산출물에서만 셈(손으로 세지 않음). 판정·등급 결정은 하지 않음 — 사람 몫.",
        "",
    ]
    for s in rep["runs"]:
        sx = s["success"]
        out += [
            f"## {SOURCE_KO.get(s['source'], s['source'])} × {s['tier']} (엔진 {s['engine']} "
            f"{fmt((s['engine_versions'] or {}).get('mineru') or (s['engine_versions'] or {}).get('fake'))})",
            "",
            f"- 산출물 `{s['artifact']}` · content_id `{s['content_id']}`",
            f"- 결과(사람 이름): {js(s['outcomes'])}",
            f"- 성공률: 전체 {sx['all']['converted']}/{sx['all']['files']} ({fmt(sx['all']['rate'])}) · "
            f"깨짐·스캔 층({', '.join(sx['excluding_triage_strata']['excluded_strata']) or '없음'}) 뺀 분모 "
            f"{sx['excluding_triage_strata']['converted']}/{sx['excluding_triage_strata']['files']} "
            f"({fmt(sx['excluding_triage_strata']['rate'])})",
            "- 층별:",
        ]
        out += [
            f"  - {k}: 파일 {v['files']} · 변환 {v['converted']} ({fmt(v['success_rate'])}) · 결과 {js(v['outcomes'])} · "
            f"뺀 쪽 {v['pages_excluded']}/{v['pages_total']} · 재추출 쪽 {v['respaced']} · 띄어쓰기 실패 쪽 {v['spacing_fail']} · "
            f"단 순서 의심 쪽 {v['column_order_suspect']}"
            for k, v in s["by_stratum"].items()
        ]
        po = s["prior_ocr_flagged"]
        out.append(
            f"- 이전 선별(2026-10-15) 스캔본 표지에 걸린 파일: {po['files']} · 그 표지 때문에 뺀 파일 {po['excluded_by_it']}"
            f" · 그때 뺐는데 이번에 되살아난 파일 {fmt(po['revived'])}"
            f"(표본 안 그때 표지 {fmt(po['prior_marked_in_sample'])})"
        )
        d = s["census_differs"]
        out.append(f"- census 판정과 다른 파일: {'null(census 없음)' if d is None else len(d)}")
        out += [
            f"  - `{x['path']}` ({x['stratum']}) census {x['census']} → {x['pdf2md']}"
            for x in (d or [])
        ]
        cs = s["chars_stripped"]
        out += [
            f"- 쪽: 전체 {s['pages']['total']} · 남김 {s['pages']['kept']} · 뺀 쪽 "
            + (
                ", ".join(
                    f"{v['meaning']} {v['pages']}쪽({fmt(v['share'])})"
                    for v in s["pages"]["excluded"].values()
                )
                or "없음"
            ),
            f"- 띄어쓰기: {js(s['respace']['measure'])} · 쪽 표시 {js(s['respace']['page_flags'])}",
            f"- 읽기 순서: {js(s['column_order']['measure'])} · 단 순서 의심 쪽 {s['column_order']['page_flags']}",
            f"- 쪽 표식 = 남은 쪽인 문서: {s['markers_match_docs']['ok']}/{s['markers_match_docs']['docs']} (0 이 아닌 차이는 도구 결함)",
            f"- 걷어낸 글자: {fmt(cs['total'])} / 엔진 출력 공백 아닌 글자 {fmt(cs['engine_nonspace_chars'])} = {fmt(cs['share'])}"
            f" · 본문 글 블록만 {fmt(cs['share_text_blocks'])} · 블록 종류별 비율 {js(cs['by_kind_share'])}"
            + (f" ({cs['note']})" if cs["note"] else ""),
            f"- 표 칸 빈 비율: {js(s['table_cells'])}",
            f"- 쪽 부속: {js(s['parts'])} · 참고문헌 블록 {s['reference_blocks']}",
            f"- 속도: {fmt(s['speed']['pages_per_second'])} 쪽/초 (실행 {fmt(s['speed']['wall_seconds'])} 초, GPU {fmt(s['speed']['gpu_seconds'])} 초)",
            f"- 전체 외삽(바이트 비례, 원천 위치 전체 {js(s['extrapolated_full']['located'])}): {s['extrapolated_full']['wall_human']}",
        ]
        w = s["weighting"]
        out.append(
            f"- 층 가중 외삽: 비가중 {js(w['unweighted'])} · 가중 {js(w.get('weighted'))}"
            + (f" · {w['note']}" if w.get("note") else "")
        )
        if w.get("kci_in_scope_linear"):
            out.append(
                f"  - KCI 범위 안 {w['kci_in_scope_linear']['files']}편 기준: {w['kci_in_scope_linear']['time_human']}"
            )
        out += [f"- 문서 단위 검사 실패: {js(s['doc_check_failures'])}", ""]
    for key, d in rep["determinism"].items():
        out += [
            f"## 결정성 — {key}",
            "",
            (
                f"- {d['note']}"
                if d.get("same_artifact")
                else f"- 같은 content_id: {d['same_content_id']} · 같은 derivation_key: {d['same_derivation_key']} · "
                f"레코드가 다른 문서 {d['docs_differ']} · 블록 수 차 합 {d['block_count_abs_diff']}"
                + (f" ({d['note']})" if d["note"] else "")
            ),
            "",
        ]
    for src, d in rep["tier_diff"].items():
        out += [
            f"## 두 등급 차이 — {SOURCE_KO.get(src, src)}",
            "",
            f"- 견준 문서 {d['docs']} · 본문 글자 합 flash {d['body_chars_sum'][0]} / standard {d['body_chars_sum'][1]}",
            "- 사람이 볼 문서(차이가 큰 순):",
        ]
        out += [
            f"  - `{r['path']}` ({r['stratum']}) 본문 {r['body_chars'][0]} → {r['body_chars'][1]} · 블록 차 {js(r['kind_diff'])}"
            for r in d["top"]
        ]
        out.append("")
    out += ["## 남은 위험", ""] + ([f"- {x}" for x in rep["risks"]] or ["- (없음)"]) + [""]
    return "\n".join(out)


SELECT: Any = None


def main(argv: list[str] | None = None) -> int:
    global SELECT
    ap = argparse.ArgumentParser(
        description="PDF 변환 파일럿 결과 보고서를 만듭니다(REPORT.md·report.json). 판정·등급 결정은 하지 않습니다 — 수치만."
    )
    ap.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[2]),
        help="저장소 뿌리(기본: 이 스크립트가 있는 저장소)",
    )
    ap.add_argument(
        "--artifacts",
        nargs="+",
        required=True,
        help="파일럿 변환 산출물 디렉터리(원천·등급마다, 결정성 비교용 두 번째 실행 포함). 예: output/pdf2md/<이름>/<12자>",
    )
    ap.add_argument(
        "--selection",
        default="recipes/police/pilots/pdf2md_pilot_2026-10.tsv",
        help="파일럿 선정 목록(층·글자 판정 방식을 경로로 찾음, 저장소 뿌리 기준)",
    )
    ap.add_argument(
        "--date",
        default=dt.date.today().isoformat(),
        help="보고서 날짜(기본: 오늘) — 결과 자리 work/pdf2md-pilot/<날짜>/",
    )
    ap.add_argument(
        "--out-dir", default=None, help="결과 자리를 직접 줌(기본: work/pdf2md-pilot/<날짜>/)"
    )
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    SELECT = _select_module(repo)
    sel = selection(repo / a.selection)
    census = pop = None
    in_scope = None
    if (repo / CENSUS_REL).is_file():
        rows = [json.loads(line) for line in (repo / CENSUS_REL).open(encoding="utf-8")]
        census = {r["path"]: r for r in rows}
        two = (
            SELECT.two_column_paths(repo / PROBE_REL, str(repo / "corpus") + "/")
            if (repo / PROBE_REL).is_file()
            else set()
        )
        pop = SELECT.population(rows, two)
        in_scope = sum(1 for r in rows if r["source"] == "kci" and r.get("in_scope"))
    runs = [summarize(Path(x).resolve(), sel, census) for x in a.artifacts]
    runs.sort(key=lambda s: (s["source"], s["tier"] or "", s["artifact"]))
    for s in runs:
        s["weighting"] = weighted(s, pop, in_scope)
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for s in runs:
        groups[(s["source"], s["tier"])].append(s)
    det = {
        f"{src} × {tier}": determinism(g)
        for (src, tier), g in sorted(groups.items())
        if len(g) >= 2
    }
    diffs = {}
    for src in sorted({s["source"] for s in runs}):
        if groups.get((src, "flash")) and groups.get((src, "standard")):
            diffs[src] = tier_diff(groups[(src, "flash")][0], groups[(src, "standard")][0])
    risks = []
    if "4.0.11" in {
        (s["engine_versions"] or {}).get("mineru") for s in runs if s["engine"] == "mineru"
    }:
        risks.append(
            "MinerU 4.0.11 로 돌렸음(사전 파일럿) — 4.0.12 로 같은 표본 재확인 필요(전체 변환 전, D2-0170·D2-0185 ①)"
        )
    for key, d in det.items():
        if d.get("same_artifact"):
            risks.append(
                f"{key}: 같은 산출물을 두 번 넣어 결정성을 견주지 못함 — 두 번째 실행의 산출물을 따로 주어야 함"
            )
    for (src, tier), g in sorted(groups.items()):
        if len(g) < 2:
            risks.append(
                f"{src} × {tier}: 실행이 하나라 결정성을 견주지 못함(§5.2 — 등급마다 두 번)"
            )
    rep = {
        "date": a.date,
        "runs": [{k: v for k, v in s.items() if k != "_per_doc"} for s in runs],
        "determinism": det,
        "tier_diff": diffs,
        "risks": risks,
    }
    out = Path(a.out_dir).resolve() if a.out_dir else repo / "work/pdf2md-pilot" / a.date
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1, sort_keys=True, default=dict) + "\n",
        encoding="utf-8",
    )
    (out / "REPORT.md").write_text(render_md(rep), encoding="utf-8")
    sys.stdout.write(
        js(
            {
                "out": str(out),
                "runs": len(runs),
                "determinism": sorted(det),
                "tier_diff": sorted(diffs),
            }
        )
        + "\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
