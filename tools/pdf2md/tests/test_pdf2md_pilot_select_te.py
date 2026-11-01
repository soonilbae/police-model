# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""S-pilot-select(§5.4): 파일럿 선정 목록 생성기 `scripts/pilot/pdf2md_select.py` 를 작은 합성 census·s07 꼴로 돌린다.

- 층 몫(겹치는 파일은 위 층에만) · 층 안은 NFC 경로 sha256 오름차순 앞에서 · 같은 바이트는 첫 파일만 · 모자란 층은 「보통」에서 채우고 머리 주석
- 두 번 생성 = 같은 바이트. 합성 저장소 뿌리(--repo)에 config 사본과 합성 재료를 두므로 실제 census·corpus 를 읽지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pdf2md_te_lib as L

SCRIPT = Path(
    os.environ.get("PDF2MD_TE_SELECT") or L.ROOT / "scripts/pilot/pdf2md_select.py"
)  # 음성 대조가 사본을 가리킴
KCI = "policecorpus/data/pdf/kci/"
QUOTA_KCI = {
    "two_column": 10,
    "spacing_lost": 10,
    "space_glyph": 3,
    "garbled_edge": 7,
    "pua_loss": 3,
    "normal": 17,
}


def pkey(p):
    return hashlib.sha256(unicodedata.normalize("NFC", p).encode("utf-8")).hexdigest()


def _row(src, path, **kw):
    base = {
        "source": src,
        "path": path,
        "sha256": hashlib.sha256(path.encode()).hexdigest(),
        "size": 100,
        "in_scope": True,
        "status": "ok",
        "verdict": "text",
        "eojeol_mean": 3.0,
        "space_sub_u0001_3": 0,
        "junk_ratio": 0.0,
        "page_counts": {"T": 5},
        "pages_pua_loss": [],
        "script_mode": "ko",
    }
    base.update(kw)
    return base


def _materials(repo):
    rows, two = [], []
    for i in range(12):
        p = f"{KCI}tc{i:02d}.pdf"
        rows.append(
            _row("kci", p, eojeol_mean=6.0 if i < 3 else 3.0)
        )  # 앞 3개는 띄어쓰기 소실 층에도 듦 — 2단 층에만 가야 함
        two.append(p)
    rows += [_row("kci", f"{KCI}sp{i:02d}.pdf", eojeol_mean=5.2) for i in range(12)]
    rows += [
        _row("kci", f"{KCI}sg{i:02d}.pdf", space_sub_u0001_3=4) for i in range(1)
    ]  # 몫 3 중 1 → 2 모자람
    rows += [
        _row("kci", f"{KCI}ge{i:02d}.pdf", verdict="mixed", page_counts={"T": 4, "G": 1})
        for i in range(9)
    ]
    rows += [_row("kci", f"{KCI}pu{i:02d}.pdf", pages_pua_loss=[2]) for i in range(4)]
    rows += [
        _row("kci", f"{KCI}nm{i:02d}.pdf", script_mode="latin" if i % 5 == 0 else "ko")
        for i in range(30)
    ]
    dup_sha = rows[-1]["sha256"]
    rows += [
        _row("kci", f"{KCI}nm_dup{i:02d}.pdf", sha256=dup_sha) for i in range(30)
    ]  # 같은 바이트 30개 — 하나만 뽑혀야
    rows.append(_row("kci", f"{KCI}out.pdf", in_scope=False))
    man = "policecorpus/manual/m/"
    rows += [_row("police_manual", f"{man}g{i}.pdf", verdict="garbled") for i in range(6)]
    rows += [
        _row(
            "police_manual",
            f"{man}s{i}.pdf",
            verdict="mixed",
            scan_share=0.7,
            pages=6,
            pages_excluded=[1, 2, 3],
        )
        for i in range(6)
    ]
    rows += [
        _row(
            "police_manual",
            f"{man}x{i}.pdf",
            verdict="mixed",
            scan_share=0.5,
            pages=2,
            pages_excluded=[1],
        )
        for i in range(6)
    ]
    rows += [_row("police_manual", f"{man}n{i}.pdf") for i in range(12)]
    rows += [
        _row("police_textbook", "policecorpus/textbook/재난과경찰.pdf"),
        _row("police_textbook", "policecorpus/textbook/다른.pdf"),
    ]
    rows += [
        _row("police_investigation_textbook", f"policecorpus/textbook/수사{i}.pdf")
        for i in range(2)
    ]
    (repo / "work/research/2026-10-23_pdf_census").mkdir(parents=True)
    (repo / "work/research/2026-10-23_pdf_census/census_files.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    (repo / "work/research/2026-10-23_v1_pdf_conversion").mkdir(parents=True)
    corpus = str((repo / "corpus").resolve())
    (repo / "work/research/2026-10-23_v1_pdf_conversion/s07_kci_layout_probe.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    "path": f"{corpus}/{p}",
                    "pp": [{"chars": 50, "two_col": True}, {"chars": 40, "two_col": True}],
                }
            )
            + "\n"
            for p in two
        ),
        encoding="utf-8",
    )
    (repo / "recipes/police").mkdir(parents=True)
    shutil.copy2(L.ROOT / "recipes/police/config.yaml", repo / "recipes/police/config.yaml")
    shutil.copytree(
        L.ROOT / "recipes/police/config", repo / "recipes/police/config"
    )  # 설정을 나눈 뒤(ingest.md §22.1) convert 절은 config/convert.yaml
    return rows


def _run(repo, out):
    r = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--repo", str(repo), "--no-verify", "--out", out],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout), (repo / out).read_bytes()


def _tsv(data):
    lines = data.decode("utf-8").splitlines()
    head = [x for x in lines if x.startswith("#")]
    body = [x.split("\t") for x in lines if not x.startswith("#")]
    assert body[0] == ["source", "path", "sha256", "size", "stratum", "script"], body[
        0
    ]  # script 열: 판 1.3
    return head, [dict(zip(body[0], b, strict=True)) for b in body[1:]]


def test_pilot_select_strata_order_dedup_and_determinism(tmp_path):
    repo = tmp_path / "repo"
    rows = _materials(repo)
    info, a = _run(repo, "a.tsv")
    _, b = _run(repo, "b.tsv")
    assert a == b, "두 번 생성한 목록 바이트가 다름"
    assert info["sha256"] == hashlib.sha256(a).hexdigest()
    head, sel = _tsv(a)
    by = {}
    for r in sel:
        by.setdefault((r["source"], r["stratum"]), []).append(r["path"])
    # 2단 층: 2단 후보 12개 중 경로 sha256 순 앞 10개
    two = sorted((r["path"] for r in rows if r["path"].startswith(KCI + "tc")), key=pkey)[:10]
    assert by[("kci", "two_column")] == two
    # 2단에 뽑힌 파일은 소실 층에 다시 들지 않음
    assert not set(by[("kci", "spacing_lost")]) & set(two)
    assert len(by[("kci", "spacing_lost")]) == 10
    assert len(by[("kci", "space_glyph")]) == 1
    assert len(by[("kci", "normal")]) == QUOTA_KCI["normal"] + 2, (
        "모자란 2개를 보통 층에서 채워야 함"
    )
    assert any("space_glyph" in h and "모자" in h for h in head), head
    assert f"{KCI}out.pdf" not in {r["path"] for r in sel}, "범위 밖 KCI 가 뽑힘"
    shas = [r["sha256"] for r in sel]
    assert len(shas) == len(set(shas)), "같은 바이트 파일이 둘 뽑힘"
    assert sum(len(v) for k, v in by.items() if k[0] == "kci") == 50
    assert sum(len(v) for k, v in by.items() if k[0] == "police_manual") == 20
    # 판 1.4 매뉴얼 「스캔 절반 이상」 = mixed ∧ 빠진 쪽 > 2 ∧ 비율 ≥ 0.5 — 2쪽 중 1쪽만 빠진 파일(x*)은 그 층이 아님
    assert all("/s" in p for p in by[("police_manual", "scan_half")]), by[
        ("police_manual", "scan_half")
    ]
    assert len(by[("police_manual", "scan_half")]) == 4
    assert all("/x" in p or "/s" in p for p in by[("police_manual", "mixed")])
    assert any("/x" in p for p in by[("police_manual", "mixed")])
    assert by[("police_textbook", "figure_heavy")] == ["policecorpus/textbook/재난과경찰.pdf"]
    assert len(by[("police_investigation_textbook", "normal")]) == 1
    want_script = {r["path"]: r["script_mode"] for r in rows}
    assert all(r["script"] == want_script[r["path"]] for r in sel), (
        "script 열이 census script_mode 와 다름"
    )
    for (_, st), ps in by.items():
        if st != "normal":
            assert ps == sorted(ps, key=pkey), f"{st}: 층 안 순서가 경로 sha256 순이 아님"
