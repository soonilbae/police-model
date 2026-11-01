# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""파일럿 보고 명령 `python -m pmodel_pdf2md report`(`pilot_report.py` — 계약 §5.5, 판 1.4; 옛 scripts/pilot/pdf2md_report.py 를 도구 안으로 옮김) — slow(실행 둘 + 보고).

- 띄어쓰기 실패·재추출·단 순서 의심 쪽 수를 **page_map[].flags** 에서 센다(사용자 점검이 찾은 「언제나 0」 버그의 회귀 시험) —
  보고 값 = 레코드에서 다시 센 값, 그리고 spacing_fail 은 0 이 아님(fixture 에 있음).
- 등급마다 두 번 실행의 결정성 비교(§5.2·§6.1): 엔진 캐시 끔 + 빈 출력 자리로 만든 **서로 다른 두 산출물**을 견줌. 같은 산출물을 두 번
  넣으면(재사용으로 「덮인」 비교) 결정적이라고 보고하지 않아야 함.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import Counter

import pdf2md_te_lib as L
import pytest

pytestmark = pytest.mark.slow

NAMES = ["spacing_fail", "spacing_mix", "two_column", "invisible_text"]
SEL_REL = "recipes/police/pilots/synth_pilot.tsv"


def _setup(tmp_path):
    repo, src = L.make_repo(tmp_path / "repo")
    (repo / "scripts").mkdir(exist_ok=True)
    shutil.copytree(
        L.ROOT / "scripts/pilot",
        repo / "scripts/pilot",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    if os.environ.get(
        "PDF2MD_TE_REPORT"
    ):  # 음성 대조: 깨뜨린 보고 모듈 사본(도구 소스 사본 안의 pilot_report.py 를 바꿈)
        shutil.copy2(os.environ["PDF2MD_TE_REPORT"], src / "pmodel_pdf2md/pilot_report.py")
    corpus = tmp_path / "corpus"
    ents = L.RAW.write_corpus(corpus, NAMES)
    sel = L.RAW.selection_tsv(list(ents.values()))
    (repo / SEL_REL).parent.mkdir(parents=True, exist_ok=True)
    (repo / SEL_REL).write_bytes(sel)
    p = L.base_params(**L.RAW.pilot_params(SEL_REL, sel), sample={"files": len(NAMES)})
    return repo, src, corpus, p


def _run(tmp_path, repo, src, corpus, p, tag):
    r = L.run_convert(
        tmp_path / tag,
        p,
        corpus=corpus,
        out=tmp_path / tag / "out",
        src=src,
        cwd=repo,
        extra_env={L.NO_CACHE_ENV: "1"},
        tag=tag,
    )
    assert r.rc == 0 and r.art is not None, r
    return r.art


def _report(repo, arts, out):
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys; sys.path.insert(0, sys.argv[1]); from pmodel_pdf2md.cli import main; sys.exit(main(sys.argv[2:]))",
            str(repo / "tools/pdf2md/src"),
            "report",
            "--repo",
            str(repo),
            "--artifacts",
            *map(str, arts),
            "--selection",
            SEL_REL,
            "--out-dir",
            str(out),
            "--date",
            "2026-10-23",
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((out / "report.json").read_text(encoding="utf-8"))


def test_report_counts_page_flags_and_determinism(tmp_path):
    repo, src, corpus, p = _setup(tmp_path)
    a = _run(tmp_path, repo, src, corpus, p, "a")
    b = _run(tmp_path, repo, src, corpus, p, "b")
    assert a != b
    rep = _report(repo, [a, b], tmp_path / "rep")
    flags = Counter(
        f for r in L.records(a).values() for it in r["page_map"] for f in it.get("flags") or []
    )
    assert flags["spacing_fail"] >= 1, flags
    run0 = rep["runs"][0]
    strata = run0["by_stratum"]
    for k in ("spacing_fail", "respaced", "column_order_suspect"):
        got = sum(b.get(k, 0) for b in strata.values())
        assert got == flags[k], (
            f"보고 층 표의 {k} 쪽 수 {got} ≠ 레코드 page_map flags 에서 센 {flags[k]}(「언제나 0」 회귀?)"
        )
    assert run0["respace"]["page_flags"] == {
        "respaced": flags["respaced"],
        "spacing_fail": flags["spacing_fail"],
    }, run0["respace"]
    assert run0["column_order"]["page_flags"] == flags["column_order_suspect"], run0["column_order"]
    det = rep["determinism"]
    assert len(det) == 1, det
    (d,) = det.values()
    assert d["same_content_id"] is True and d["docs_differ"] == 0, d
    md = (tmp_path / "rep/REPORT.md").read_text(encoding="utf-8")
    # 품질 4건 수락 셈 구역 + 독립 셈 보고서 위치(S3), 속도 줄의 엔진 캐시 적중 수(S2) — 캐시를 끈 실행이라 재사용 표시는 없음
    assert (
        "## 품질 4건 수락 셈" in md and "work/research/2026-10-26_pdf2md_v5_judge/REPORT.md" in md
    )
    assert "캐시 적중 0회" in md and "엔진 캐시 재사용" not in md, md[:1500]
    assert "## 결정성" in md and "### " in md  # 같은 입력 두 실행의 결정성 비교 구역


def test_report_does_not_claim_determinism_for_reused_artifact(tmp_path):
    """같은 산출물을 두 번 넣으면(by-key 재사용으로 둘째 실행이 첫째를 돌려준 꼴) 결정성 비교가 덮인 것 — 「같음」으로 보고하지 않음."""
    repo, src, corpus, p = _setup(tmp_path)
    a = _run(tmp_path, repo, src, corpus, p, "a")
    rep = _report(repo, [a, a], tmp_path / "rep")
    det = rep["determinism"]
    text = json.dumps(det, ensure_ascii=False) + " " + " ".join(rep.get("risks") or [])
    claims = [
        d
        for d in det.values()
        if d.get("same_content_id") is True and "비교 아님" not in str(d.get("note") or "")
    ]
    assert not claims or any(k in text for k in ("비교 아님", "같은 산출물", "재사용")), (
        f"같은 산출물 두 번을 결정적이라고 보고함: {det} / 위험 {rep.get('risks')}"
    )
