# SPDX-License-Identifier: Apache-2.0
"""`python -m pmodel_pdf2md report` — pdf2md 파일럿 보고(docs/tools/pdf2md.md §5.5) → work/pdf2md-pilot/<YYYY-MM-DD>/REPORT.md · report.json.
(옛 scripts/pilot/pdf2md_report.py 를 도구 개발 명령으로 옮긴 것 — 산출물(output/)을 만들지 않고 work/ 에만 씀)

    python -m pmodel_pdf2md report --artifacts <md_docs 산출물 디렉터리> … [--date YYYY-MM-DD]

원천 × 등급(flash·standard) 표로, 산출물의 measures.json·레코드(documents/shard_*.jsonl.zst)·resolved_config.yaml 에서 센다
(손으로 세지 않음). 층은 선정 목록(recipes/police/pilots/pdf2md_pilot_2026-10.tsv)에서 경로로 찾는다. census 는 이 스크립트만 읽고
두 곳에만 쓴다 — 층 모집단 수(층 가중 외삽)와 「census 판정과 다른 파일」 목록. census 가 없으면 그 두 칸은 null(이유 적음).
값이 없으면 0 이 아니라 null(「재지 않음」). 판정하지 않는다 — 수치만(등급 결정은 사람).
같은 원천·등급·같은 입력 목록의 산출물이 둘이면 덮지 않고 결정성(content_id) 비교에 쓴다 — 보조 표본(옛 OCR 표지 확인용)은 본 표본과 입력이
달라 견주지 않는다. 보고서 머리에 「품질 4건 수락 셈」(measure 에서 센 값 — 합격·불합격 판정 없음)과 독립 셈 보고서 위치를 적는다.
엔진 결과 캐시를 재사용한 실행은 속도·일정이 GPU 실행 기준이 아니므로 그렇게 적는다. 경로는 저장소 뿌리 기준 상대 경로.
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
# 보조 표본(§5.4.1 5b — 옛 OCR 표지에 걸린 KCI 논문) 선정 목록의 층 이름 — 본 목록의 층(SELECT.STRATUM_KO)과 따로
AUX_STRATUM_KO = {"kci_prior_ocr_revivable": "옛 OCR 표지 확인용"}
# 사람에게 올리는 품질 4건 수락 셈의 독립 판정 보고서(data-engineer — 이 스크립트의 measure 셈과 따로 센 것)
JUDGE_REPORT_REL = "work/research/2026-10-26_pdf2md_v5_judge/REPORT.md"
CACHE_NOTE = "엔진 캐시 재사용 — 속도·일정은 GPU 실행 기준이 아님"
SOURCE_KO = {
    "kci": "KCI 논문",
    "police_manual": "경찰 매뉴얼",
    "police_textbook": "경찰대학 교재",
    "police_investigation_textbook": "수사 교재",
}


def rel_path(p: Path | str, repo: Path | None) -> str:
    """저장소 뿌리 기준 상대 경로(저장소 밖이면 그대로) — 보고서에 이 기계의 절대 경로를 적지 않음."""
    q = Path(p)
    if repo is not None:
        try:
            return q.resolve().relative_to(repo.resolve()).as_posix()
        except ValueError:
            pass
    return q.as_posix()


def stratum_ko(k: str) -> str:
    """층 이름(사람 이름) — 본 목록 → 보조 목록 → 선정 목록에 없음(옛 보고서의 「?」 대신)."""
    if k == "?":
        return "선정 목록에 없음"
    return SELECT.STRATUM_KO.get(k) or AUX_STRATUM_KO.get(k) or k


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
    art: Path,
    sel: dict[str, dict[str, str]],
    census: dict[str, dict] | None,
    repo: Path | None = None,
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
    aux = bool(strata) and set(strata) <= set(
        AUX_STRATUM_KO
    )  # 보조 표본 = 모든 문서가 보조 목록의 층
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
                        "stratum": stratum_ko(d["stratum"]),
                        "census": CENSUS_KO.get(c.get("verdict"), c.get("verdict"))
                        if c.get("status") == "ok"
                        else CENSUS_KO["broken"],
                        "census_code": c.get("verdict")
                        if c.get("status") == "ok"
                        else f"broken:{c.get('status')}",
                        "pdf2md": HUMAN.get(d["outcome"], d["outcome"]),
                    }
                )
    ps = params.get("pilot_selection") or {}
    er = meas.get("pdf2md.engine_runs") or {}
    return {
        "artifact": rel_path(art, repo),
        "_art_abs": str(art),
        "aux": aux,  # 보조 표본(옛 OCR 표지 확인용) — 본 표본과 입력이 달라 결정성·층 가중·일정 외삽에서 뺌
        # 같은 입력 목록·같은 표본 크기일 때만 결정성을 견줌(원천·등급이 같아도 입력이 다르면 비교가 아님)
        "input_signature": [ps.get("sha256"), params.get("sample"), params.get("limit")],
        "content_id": man.get("content_id"),
        "derivation_key": man.get("derivation_key"),
        "source": source,
        "tier": params.get("tier"),
        "engine": params.get("engine"),
        "engine_versions": (meas.get("pdf2md.engine") or {}).get("versions"),
        "contract_version": rc.get("contract_version"),  # 계약 판 번호(판 2 확인용)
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
                "excluded_strata": sorted(stratum_ko(s) for s in triage_only),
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
        "prior_ocr_v2": meas.get(
            "pdf2md.prior_ocr_only"
        ),  # 계약 판 2: {computed, mode, flagged, …} 또는 None(판 1)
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
        "by_stratum": {stratum_ko(k): v for k, v in sorted(strata.items())},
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
        "line_ends": meas.get(
            "pdf2md.line_ends"
        ),  # 계약 판 2: {recorded, engine_spaces_removed, hyphen_breaks, hyphens_restored}
        "inline_spaces": meas.get("pdf2md.inline_spaces"),  # 계약 판 2: 줄 안 공백 여섯 칸
        "parts_reclassified": meas.get(
            "pdf2md.parts_reclassified"
        ),  # 계약 판 2: 띠 안 본문 블록 바로잡기
        "reference_blocks": kinds.get("reference", 0),
        "block_kinds": dict(kinds),
        "speed": {
            "pages_per_second": _ratio(pages_kept, wall),
            "wall_seconds": wall,
            "gpu_seconds": meas.get("pdf2md.gpu_seconds"),
            "peak_rss_mb": meas.get(
                "pdf2md.peak_rss_mb"
            ),  # 본 프로세스 + 가장 큰 하위 프로세스 하나(엔진 메모리 빠짐, 일꾼 합이 아님)
            # 엔진 결과 캐시 적중 수/호출 수 — 적중이 있으면 이 속도·일정은 엔진(GPU) 시간이 빠진 값
            "engine_calls": er.get("calls"),
            "engine_cache_hits": er.get("cache_hits"),
            "cache_reused": bool(er.get("cache_hits")),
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
    if s.get("aux"):
        out["weighted"] = None
        out["note"] = (
            "보조 표본(옛 OCR 표지 확인용)이라 층 가중·일정 외삽을 하지 않음 — 본 표본의 대표값이 아님"
        )
        return out
    if pop is None:
        out["weighted"] = None
        out["note"] = f"census 가 없어 층 모집단을 셀 수 없음({CENSUS_REL})"
        return out
    nst = Counter(d["stratum"] for d in docs)
    w = {st: pop.get((s["source"], st), 0) / k for st, k in nst.items() if k}
    out["weights"] = {
        stratum_ko(k): {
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
    """같은 원천·같은 등급·같은 입력 목록(main 에서 묶음)의 두 실행을 견줌 — 서로 다른 입력(본 표본 ↔ 보조 표본)은 견주지 않음."""
    a, b = runs[0], runs[1]
    if Path(a["_art_abs"]).resolve() == Path(b["_art_abs"]).resolve():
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
                "stratum": stratum_ko(a["_per_doc"][p]["stratum"]),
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


def prior_ocr_summary(s: dict) -> str:
    """계약 판 2 prior_ocr_only measure 의 표시 — 셋을 가름: 판 1(measure 없음) · 셈 안 함 · 0(셈) · 값."""
    pov2 = s.get("prior_ocr_v2")
    if pov2 is None:
        return "이 판은 세지 않음"  # 판 1 산출물(measure 없음)
    if not pov2.get("computed"):
        return "셈 안 함"  # revive_prior_ocr_only = null
    if pov2.get("flagged") == 0:
        return "0(셈)"  # 셈했으나 걸린 파일 없음
    return (
        f"표지에 걸린 파일 {pov2['flagged']} · 그 표지로 뺀 파일 {pov2['excluded']} · "
        f"되살아난 파일 {pov2['revived']} · 새 규칙으로도 빠졌을 파일 {pov2['also_new_rule']} "
        f"(모드: {pov2['mode']})"
    )


def run_title(s: dict) -> str:
    ev = s["engine_versions"] or {}
    eng = f"엔진 {s['engine']} {fmt(ev.get('mineru') or ev.get('fake'))}"
    if s.get("aux"):
        return f"보조 표본 — 옛 OCR 표지 확인용 ({SOURCE_KO.get(s['source'], s['source'])} {s['records']}편 × {s['tier']}, {eng})"
    return f"{SOURCE_KO.get(s['source'], s['source'])} × {s['tier']} ({eng})"


def cache_line(s: dict) -> str | None:
    """엔진 결과 캐시를 재사용한 실행이면 속도·일정이 GPU 실행 기준이 아니라는 말(없으면 None) — 적중 수는 속도 줄에 따로 적음."""
    return CACHE_NOTE if s["speed"].get("cache_reused") else None


def acceptance_section(runs: list[dict]) -> list[str]:
    """「품질 4건 수락 셈」 — 계약 §10.1 의 네 건을 이 보고가 읽은 measure 로만 쉬운 말로 적음. 합격·불합격 판정은 하지 않음.
    보조 표본의 옛 OCR 표지 수는 보조 표본 구역 한 곳에만 적음(여기엔 적지 않음)."""
    out = [
        "## 품질 4건 수락 셈 (도구가 스스로 센 값 — 합격·불합격 판정은 하지 않음)",
        "",
        "- 이 값은 산출물의 measure 에서만 읽었음. **독립 셈**(제품 코드와 따로 원문 PDF 를 다시 센 것)은 "
        f"`{JUDGE_REPORT_REL}` 에 있고, 수락 판정은 두 쪽을 함께 보고 사람이 함 — 두 쪽이 다르면 독립 셈을 따를 것.",
        "- 「문서 단위 검사로 격리된 문서」가 0 이 아니면 도구 결함 신호임(정상 문서가 검사에 걸려 빠진 것).",
        "",
    ]
    main_runs = [s for s in runs if not s.get("aux")]
    for s in main_runs:
        le, inl = s.get("line_ends") or {}, s.get("inline_spaces") or {}
        pr = s.get("parts_reclassified") or {}
        dcf = s.get("doc_check_failures") or {}
        n_dc = sum(v for v in dcf.values() if isinstance(v, int))
        out.append(
            f"### {SOURCE_KO.get(s['source'], s['source'])} × {s['tier']} ({s['records']}편)"
        )
        if not le and not inl:
            out += [
                "- 이 판 산출물은 줄끝·줄 안 공백을 세지 않음(계약 판 1) — 수락 셈 대상이 아님",
                "",
            ]
            continue
        out += [
            f"- ① 줄끝 하이픈: 줄끝 {fmt(le.get('recorded'))}곳 기록 · 하이픈으로 끊긴 낱말 {fmt(le.get('hyphen_breaks'))}곳 · "
            f"엔진이 빼 버려 도구가 되살린 하이픈 {fmt(le.get('hyphens_restored'))}곳 · 줄끝에서 지운 엔진 공백 {fmt(le.get('engine_spaces_removed'))}곳",
            f"- ① 줄 안 공백(텍스트층 따름): 원문 공백 {fmt(inl.get('from_raw'))}곳 · pdfium 이 만든 공백 {fmt(inl.get('from_generated'))}곳을 공백으로 둠 "
            f"(그중 엔진이 붙여 놓은 것을 되살린 곳 {fmt(inl.get('restored'))}) · 엔진 공백을 지운 곳 {fmt(inl.get('engine_removed'))} · "
            f"짝이 이웃이 아니라 엔진 판단을 둔 곳 {fmt(inl.get('engine_judged'))} · 한 글자씩 벌린 조판 {fmt(inl.get('letterspaced'))}",
            f"- ② 머리말·꼬리말(띠 안 본문 블록): 쪽 부속으로 옮긴 블록 {fmt(pr.get('blocks'))}개({fmt(pr.get('docs'))}편) · "
            f"첫 제목이라 남긴 것 {fmt(pr.get('kept_first_heading'))}",
            f"- ③ 정상 문서가 검사에 걸려 격리된 문서: {n_dc}편" + (f" {js(dcf)}" if dcf else ""),
            f"- ④ 옛 OCR 표지(이전 선별에서 스캔본으로 뺀 표지): {prior_ocr_summary(s)}",
            "",
        ]
    aux_runs = [s for s in runs if s.get("aux")]
    if aux_runs:
        out += [
            "- 보조 표본(옛 OCR 표지 확인용)의 ④ 수치는 아래 「보조 표본」 구역 한 곳에만 적음.",
            "",
        ]
    return out


def render_md(rep: dict) -> str:
    out = [
        f"# pdf2md 파일럿 보고 — {rep['date']}",
        "",
        "> python -m pmodel_pdf2md report 가 산출물에서만 셈(손으로 세지 않음). 판정·등급 결정은 하지 않음 — 사람 몫.",
        "",
    ]
    reused = [s for s in rep["runs"] if s["speed"].get("cache_reused")]
    if reused:
        out += [
            f"> **주의 — {CACHE_NOTE}.** 엔진 결과 캐시를 재사용한 실행({', '.join(sorted({SOURCE_KO.get(s['source'], s['source']) for s in reused}))})은 "
            "병합·렌더(CPU)만 다시 돈 시간이라, 아래 속도·전체 일정 외삽을 전체 변환 시간으로 읽으면 안 됨. 전체 일정은 캐시 없이 돌려 잰 값으로 따로 확인해야 함.",
            "",
        ]
    out += acceptance_section(rep["runs"])
    for s in rep["runs"]:
        sx = s["success"]
        cv = s.get("contract_version")
        ex = sx["excluding_triage_strata"]
        out += [
            f"## {run_title(s)}",
            "",
            f"- 산출물 `{s['artifact']}` · content_id `{s['content_id']}`"
            + (f" · **계약 판 {cv}**" if cv is not None else ""),
            f"- 결과(사람 이름): {js(s['outcomes'])}",
            f"- 성공률: 전체 {sx['all']['converted']}/{sx['all']['files']} ({fmt(sx['all']['rate'])})"
            + (
                f" · 깨짐·스캔 층({', '.join(ex['excluded_strata'])}) 뺀 분모 {ex['converted']}/{ex['files']} ({fmt(ex['rate'])})"
                if ex["excluded_strata"]
                else ""
            ),
            "- 층별:",
        ]
        out += [
            f"  - {k}: 파일 {v['files']} · 변환 {v['converted']} ({fmt(v['success_rate'])}) · 결과 {js(v['outcomes'])} · "
            f"뺀 쪽 {v['pages_excluded']}/{v['pages_total']} · 재추출 쪽 {v['respaced']} · 띄어쓰기 실패 쪽 {v['spacing_fail']} · "
            f"단 순서 의심 쪽 {v['column_order_suspect']}"
            for k, v in s["by_stratum"].items()
        ]
        po = s["prior_ocr_flagged"]
        # 옛 OCR 표지 수는 이 한 줄에만 적음(같은 구역에 다른 방식의 셈을 나란히 두지 않음). 판 1 산출물(measure 없음)이고 census 가 있을 때만
        # 옛 정답지 기준 셈을 다음 줄에 덧붙임
        out.append(f"- 옛 OCR 표지(이전 선별 2026-10-15) — 판 2 계측: {prior_ocr_summary(s)}")
        if s.get("prior_ocr_v2") is None and po["revived"] is not None:
            out.append(
                f"  - 판 1 산출물이라 옛 정답지 기준 셈: 그때 뺐는데 이번에 되살아난 파일 {po['revived']}(표본 안 그때 표지 {po['prior_marked_in_sample']})"
            )
        d = s["census_differs"]
        out.append(f"- census 판정과 다른 파일: {'null(census 없음)' if d is None else len(d)}")
        out += [
            f"  - `{x['path']}` ({x['stratum']}) census {x['census']} → {x['pdf2md']}"
            for x in (d or [])
        ]
        cs = s["chars_stripped"]
        sp = s["speed"]
        cl = cache_line(s)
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
            f"- 속도: {fmt(sp['pages_per_second'])} 쪽/초 (실행 {fmt(sp['wall_seconds'])} 초, GPU {fmt(sp['gpu_seconds'])} 초)"
            f" · 엔진 호출 {fmt(sp['engine_calls'])}회 중 캐시 적중 {fmt(sp['engine_cache_hits'])}회"
            + (f" — **{cl}**" if cl else "")
            + f" · 최대 메모리(본 프로세스 + 가장 큰 하위 프로세스 하나 — 엔진 메모리 빠짐) {fmt(sp['peak_rss_mb'])} MB",
        ]
        if s.get("aux"):
            out.append(
                "- 전체 외삽·층 가중 외삽: 하지 않음(보조 표본은 스캔 쪽이 많아 대표값이 아님)"
            )
        else:
            out.append(
                f"- 전체 외삽(바이트 비례, 원천 위치 전체 {js(s['extrapolated_full']['located'])}): {s['extrapolated_full']['wall_human']}"
                + (f" — **{CACHE_NOTE}(참고 못 함)**" if cl else "")
            )
            w = s["weighting"]
            out.append(
                f"- 층 가중 외삽: 비가중 {js(w['unweighted'])} · 가중 {js(w.get('weighted'))}"
                + (f" · {w['note']}" if w.get("note") else "")
                + (f" — **{CACHE_NOTE}(참고 못 함)**" if cl else "")
            )
            if w.get("kci_in_scope_linear"):
                out.append(
                    f"  - KCI 범위 안 {w['kci_in_scope_linear']['files']}편 기준: {w['kci_in_scope_linear']['time_human']}"
                    + (f" — **{CACHE_NOTE}(참고 못 함)**" if cl else "")
                )
        out += [f"- 문서 단위 검사 실패: {js(s['doc_check_failures'])}", ""]
    out += ["## 결정성", ""]
    if not rep["determinism"]:
        out += [
            "- 이번 보고에는 같은 원천·같은 등급·같은 입력의 두 번째 실행이 없어 결정성을 견주지 않았음(하지 않은 일이지 같다는 뜻이 아님). "
            "본 표본과 보조 표본은 입력이 달라 서로 견주지 않음.",
            "",
        ]
    for key, d in rep["determinism"].items():
        out += [
            f"### {key}",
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


def compare_runs(runs: list[dict]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """결정성(같은 원천·같은 등급·같은 입력의 두 실행만) · 두 등급 차이 · 남은 위험 목록."""
    # 결정성 묶음 = 같은 원천 · 같은 등급 · 같은 입력(선정 목록·표본 크기) — 본 표본과 보조 표본은 서로 다른 묶음(견주지 않음)
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for s in runs:
        groups[(s["source"], s["tier"] or "", js([s["aux"], s["input_signature"]]))].append(s)

    def glabel(src: str, tier: str, g: list[dict]) -> str:
        return f"{src} × {tier}" + (" (보조 표본)" if g[0]["aux"] else "")

    det = {
        glabel(src, tier, g): determinism(g)
        for (src, tier, _sig), g in sorted(groups.items())
        if len(g) >= 2
    }
    diffs = {}
    for src in sorted({s["source"] for s in runs}):
        fl = [
            g
            for (s0, t0, _), g in groups.items()
            if s0 == src and t0 == "flash" and not g[0]["aux"]
        ]
        st = [
            g
            for (s0, t0, _), g in groups.items()
            if s0 == src and t0 == "standard" and not g[0]["aux"]
        ]
        if fl and st:
            diffs[src] = tier_diff(fl[0][0], st[0][0])
    risks = []
    if "4.0.11" in {
        (s["engine_versions"] or {}).get("mineru") for s in runs if s["engine"] == "mineru"
    }:
        risks.append(
            "MinerU 4.0.11 로 돌렸음(사전 파일럿) — 4.0.12 로 같은 표본 재확인 필요(전체 변환 전, D2-0170·D2-0185 ①)"
        )
    # 계약 판 섞임 경고
    cv_set = {s.get("contract_version") for s in runs if s.get("contract_version") is not None}
    if len(cv_set) > 1:
        risks.append(f"계약 판이 섞임: {sorted(cv_set)} — 같은 판끼리만 비교할 것")
    # 엔진 판 섞임 경고
    ev_set = {
        (s["engine_versions"] or {}).get("mineru") or (s["engine_versions"] or {}).get("fake")
        for s in runs
        if (s["engine_versions"] or {}).get("mineru") or (s["engine_versions"] or {}).get("fake")
    }
    if len(ev_set) > 1:
        risks.append(f"엔진 판이 섞임: {sorted(ev_set)} — 같은 판끼리만 비교할 것")
    for key, d in det.items():
        if d.get("same_artifact"):
            risks.append(
                f"{key}: 같은 산출물을 두 번 넣어 결정성을 견주지 못함 — 두 번째 실행의 산출물을 따로 주어야 함"
            )
    for (src, tier, _sig), g in sorted(groups.items()):
        if len(g) < 2 and not g[0]["aux"]:
            risks.append(
                f"{src} × {tier}: 같은 입력의 두 번째 실행이 없어 결정성을 견주지 않았음(§5.2 — 등급마다 두 번)"
            )
    cached = [s for s in runs if s["speed"].get("cache_reused")]
    if cached:
        risks.append(
            f"{CACHE_NOTE}: "
            + ", ".join(
                f"{SOURCE_KO.get(s['source'], s['source'])}{'(보조 표본)' if s['aux'] else ''} {s['speed']['engine_cache_hits']}/{s['speed']['engine_calls']}"
                for s in cached
            )
            + " — 전체 변환 일정은 캐시 없이 돌려 잰 값으로 따로 확인해야 함"
        )
    return det, diffs, risks


SELECT: Any = None


def main(argv: list[str] | None = None, *, repo_root: Path | None = None) -> int:
    global SELECT
    ap = argparse.ArgumentParser(
        prog="pmodel_pdf2md report",
        description="PDF 변환 파일럿 결과 보고서를 만듭니다(REPORT.md·report.json). 판정·등급 결정은 하지 않습니다 — 수치만.",
    )
    ap.add_argument(
        "--repo",
        default=str(repo_root or Path(__file__).resolve().parents[4]),
        help="저장소 뿌리(기본: 이 도구가 있는 저장소)",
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
    # 산출물마다 자기가 쓴 선정 목록(resolved_config 의 pilot_selection.path)의 층도 읽음 — 보조 표본의 층이 「?」로 안 나오게(경로는 목록마다 다름)
    for x in a.artifacts:
        try:
            ps = (read_json_body(Path(x) / "resolved_config.yaml").get("params") or {}).get(
                "pilot_selection"
            ) or {}
        except (OSError, ValueError):
            continue
        if ps.get("path"):
            for k, v in selection(repo / ps["path"]).items():
                sel.setdefault(k, v)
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
    runs = [summarize(Path(x).resolve(), sel, census, repo) for x in a.artifacts]
    runs.sort(key=lambda s: (s["source"], s["tier"] or "", s["aux"], s["artifact"]))
    for s in runs:
        s["weighting"] = weighted(s, pop, in_scope)
    det, diffs, risks = compare_runs(runs)
    rep = {
        "date": a.date,
        "judge_report": JUDGE_REPORT_REL,
        "runs": [{k: v for k, v in s.items() if k not in ("_per_doc", "_art_abs")} for s in runs],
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
