# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""S-census · S-legacy-census(slow, corpus 필요 — 없으면 이유를 적고 건너뜀): 실제 원천 PDF 에 도구의 쪽·파일 판정(dev 명령 `triage`)을
돌려 원천 기준선 정답지(`work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl` — 조율자 통지 2026-10-23, 읽기만)와 견준다.

정답지는 **도구를 검증하는 기준**이지 도구 입력이 아니다(R1). 표본 = 파일럿 표지가 붙은 파일 전부 + 나머지에서 경로 sha256 순 앞
`EXTRA` 개(결정적). 일치율 ≥ 98%(계약 §10), 어긋남은 전부 출력한다.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

import pdf2md_te_lib as L
import pytest

pytestmark = pytest.mark.slow

TRUTH = L.ROOT / "work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl"
CORPUS = L.ROOT / "corpus"
EXTRA = 326
DUMMY_RAW = {
    "ref": "art://ingest/x@v1",
    "content_id": "merkle:sha256:" + "0" * 64,
    "path": "<output>/ingest/x/000000000000",
}


def _truth():
    if not TRUTH.is_file():
        pytest.skip(f"정답지 없음: {TRUTH.relative_to(L.ROOT)} (원천 기준선 — git 밖)")
    rows = [json.loads(x) for x in TRUTH.read_text(encoding="utf-8").splitlines() if x.strip()]
    missing = [r["path"] for r in rows[:50] if not (CORPUS / r["path"]).is_file()]
    if missing:
        pytest.skip(f"corpus 가 이 기계에 없음(예 {missing[0]}) — corpus 가 있는 기계의 추가 시험")
    return rows


def _pick(rows):
    pil = [r for r in rows if r["pilot"]]
    rest = sorted(
        (r for r in rows if not r["pilot"]),
        key=lambda r: hashlib.sha256(r["path"].encode()).hexdigest(),
    )
    return pil + rest[:EXTRA]


def _triage(tmp_path, rows, **over):
    pf = tmp_path / "params.json"
    pf.write_text(json.dumps({"params": L.base_params(raw=DUMMY_RAW, **over)}), encoding="utf-8")
    out = {}
    for script in sorted({r["script"] for r in rows}):
        paths = [r["path"] for r in rows if r["script"] == script]
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_pdf2md",
                "triage",
                "--corpus-dir",
                str(CORPUS),
                "--params",
                str(pf),
                "--script",
                script,
                *paths,
            ],
            cwd=str(L.ROOT),
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(
                    [str(L.SRC), *filter(None, [os.environ.get("PYTHONPATH")])]
                ),
            },
            capture_output=True,
            text=True,
            timeout=3000,
            check=False,
        )
        assert r.returncode == 0, r.stderr[-3000:]
        for line in r.stdout.splitlines():
            if line.startswith("{"):
                o = json.loads(line)
                out[o["path"]] = o
    return out


def _outcome(o):
    return (
        o.get("file_class"),
        o.get("exclude_reason") if o.get("file_class") != "broken" else None,
        o.get("failure_code"),
    )


def test_census_file_verdicts_agree(tmp_path):
    rows = _pick(_truth())
    got = _triage(tmp_path, rows)
    bad, page_bad = [], []
    for r in rows:
        e, o = r["expect"], got.get(r["path"])
        if o is None:
            bad.append(f"{r['path']}: 출력 없음")
            continue
        want = (
            e["file_class"],
            e["exclude_reason"] if e["file_class"] != "broken" else None,
            e["failure_code"],
        )
        if _outcome(o) != want:
            bad.append(f"{r['path']}: {_outcome(o)} ≠ 정답 {want}")
        if "pages_excluded" in e and o.get("excluded") is not None and e["exclude_reason"] is None:
            ew = {str(x["page"]): x["reason"] for x in e["pages_excluded"]}
            if o["excluded"] != ew:
                page_bad.append(f"{r['path']}: 뺀 쪽 {len(o['excluded'])} ≠ 정답 {len(ew)}")
    share = 1 - len(bad) / len(rows)
    print(
        f"[S-census] 파일 {len(rows)} 일치 {share:.4f} · 어긋남 {len(bad)} · 쪽 목록 어긋남 {len(page_bad)}"
    )
    for x in bad + page_bad:
        print("   ", x)
    assert share >= 0.98, f"파일 판정 일치율 {share:.4f} < 0.98"


def test_legacy_rule_agrees_on_kci(tmp_path):
    """S-legacy-census: KCI 에 revive_prior_ocr_only = false → 도구의 옛 표지(prior_ocr_only) = 2026-10-15 선별의 그때 표지(정답지 legacy.old_flag)
    일치율 ≥ 98%. 분모 = legacy.split 이 없는 파일(옛 선별이 다른 이유로 뺀 파일 포함 — 기준선 판 2026-10-23 08:18).
    split = engine(PyMuPDF·pdfium 글이 달라 옮길 수 없는 차이)·title_branch(옮길 수 없는 제목 갈래)는 따로 세어 출력만(data-engineer 확인)."""
    rows = [r for r in _pick(_truth()) if r["source"] == "kci" and r.get("legacy") is not None]
    if not rows:
        pytest.skip("정답지에 legacy 필드가 없음(옛 기준선 판) — 다시 만든 정답지에서만")
    got = _triage(tmp_path, rows, revive_prior_ocr_only=False)
    bad, split = [], {}
    n = 0
    aux = {"excluded_eq_old": 0, "flag_missing_but_already_ocr_only": 0}  # 진단용(판정 아님)
    for r in rows:
        lg = r["legacy"]
        has = "prior_ocr_only" in (got.get(r["path"]) or {}).get("flags", [])
        if lg.get("split"):
            b = split.setdefault(
                lg["split"], {"files": 0, "tool_eq_old": 0, "tool_eq_expect_pdf2md": 0}
            )
            b["files"] += 1
            b["tool_eq_old"] += has == bool(lg.get("old_flag"))
            b["tool_eq_expect_pdf2md"] += has == bool(lg.get("expect_flag_pdf2md"))
            continue
        n += 1
        o = got.get(r["path"]) or {}
        excluded = o.get("exclude_reason") == "ocr_only"
        aux["excluded_eq_old"] += excluded == bool(lg.get("old_flag"))
        if has != bool(lg.get("old_flag")) and excluded and lg.get("old_flag"):
            aux["flag_missing_but_already_ocr_only"] += 1
        if has != bool(lg.get("old_flag")):
            bad.append(
                f"{r['path']}: prior_ocr_only {has} ≠ 그때 표지 {lg.get('old_flag')} ({lg.get('old_qflags')})"
            )
    share = 1 - len(bad) / max(1, n)
    print(
        f"[S-legacy-census] KCI 분모 {n}(split 제외) 일치 {share:.4f} · 어긋남 {len(bad)} · 따로 센 갈래 {split} · 진단 {aux}(파일째 빠짐 기준 일치 {aux['excluded_eq_old'] / max(1, n):.4f})"
    )
    for x in bad:
        print("   ", x)
    assert share >= 0.98
