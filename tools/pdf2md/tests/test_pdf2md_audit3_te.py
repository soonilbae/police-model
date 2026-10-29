# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""구현 감사 3회차가 찾은 시험 구멍(2026-10-23 조율자 배분): PD41 표 칸 엔티티 · PD43 html 없는 표 블록 · PD44 읽을 수 없는 파일 하나 ·
PD54 문자열 안 import · PD42 전체 실행에서 사용자 덮기 엔진 판 · PD46 승인 없는 표본 크기.

PD41·PD43 은 가짜 엔진이 표를 내지 않으므로 실제 합성 PDF 쪽의 텍스트층(묶음 A `textlayer.read_pages`)에 표 블록을 지은 엔진 쪽
(`EnginePage`)을 붙여 병합 → 렌더 → 문서 단위 검사(`checks.doc_check` — 실행이 문서마다 부르는 같은 함수)까지 한 줄로 돌린다.
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys

import pdf2md_te_lib as L
import pytest

if str(L.SRC) not in sys.path:
    sys.path.insert(0, str(L.SRC))

E = L.expect()


def _norm_box(box_pt, w=595.0, h=842.0):
    """pt(원점 왼쪽 아래) → 0~1(원점 왼쪽 위) — model.py 좌표 규약."""
    x0, y0, x1, y1 = box_pt
    return (x0 / w, (h - y1) / h, x1 / w, (h - y0) / h)


def _layer(tmp_path):
    from pmodel_pdf2md import textlayer

    L.MK.write(tmp_path)
    return textlayer.read_pages(tmp_path / E["table_amp"]["file"], [1])[0]


def _merge(layer, table_html):
    from pmodel_pdf2md import merge, quality
    from pmodel_pdf2md.model import EngineBlock, EnginePage

    e = E["table_amp"]
    blocks = [
        EngineBlock(type="text", index=0, bbox=_norm_box(e["body_box"]), content=e["body"]),
        EngineBlock(
            type="table", index=1, bbox=_norm_box(e["table_box"]), content="", html=table_html
        ),
    ]
    ep = EnginePage(1, layer.width_pt, layer.height_pt, blocks)
    return merge.merge_page(
        layer, ep, respace="auto", detect_len=4.5, min_words=30, eojeol_fn=quality.eojeol_len
    )


def _doc(po, layer):
    from pmodel_pdf2md import checks, render

    doc = render.render_doc([po], {})
    r = {
        "md": doc["md"],
        "page_map": doc["page_map"],
        "page_parts": doc.get("page_parts", []),
        "blocks": doc.get("blocks", []),
        "line_ends": doc.get("line_ends", []),
        "pages_total": 1,
        "pages_excluded": [],
    }
    return doc, {k: v for k, v in checks.doc_check(r, {1: layer}).items() if v}


def test_pd41_table_cell_entities_not_isolated(tmp_path):
    """표 칸 `R&D`·`Q&A`·`가<나`·`x"y` — 렌더는 엔티티로 바꾸고(`&amp;`…), 문서 단위 검사는 그것을 되돌려 세므로 격리되지 않음."""
    layer = _layer(tmp_path)
    html = "<table><tr><td>R&amp;D</td><td>Q&amp;A</td></tr><tr><td>가&lt;나</td><td>x&quot;y</td></tr></table>"
    po = _merge(layer, html)
    assert [b.kind for b in po.blocks] == ["text", "table"], [b.kind for b in po.blocks]
    doc, bad = _doc(po, layer)
    md = doc["md"]
    assert "R&amp;D" in md and "Q&amp;A" in md and "가&lt;나" in md, md
    assert not bad, f"표 칸 엔티티 문서가 문서 단위 검사에 걸림(격리됨): {bad}"


def test_pd43_table_block_without_html_chars_accounted(tmp_path):
    """html 이 없는 표 블록: 그 자리 텍스트층 글자가 조용히 사라지지 않고 손실(쪽 부속 unplaced 또는 손실 수)로 드러남."""
    layer = _layer(tmp_path)
    po = _merge(layer, None)
    cells = "".join(c for row in E["table_amp"]["cells"] for c in row)
    n = len(L.nonspace(cells))
    in_parts = sum(len(L.nonspace(p["text"])) for p in po.parts if p.get("role") == "unplaced")
    body_tbl = "".join(b.text for b in po.blocks if b.kind != "text")
    counted = {
        k: v
        for k, v in po.stats.items()
        if isinstance(v, int) and v >= n and re.search(r"unplaced|lost|stripped|table", k)
    }
    print(f"[PD43] 표 글자 {n} · 쪽 부속 unplaced {in_parts} · 손실 수 후보 {counted}")
    assert in_parts >= n or counted or L.nonspace(cells) in L.nonspace(body_tbl), (
        f"html 없는 표 블록의 글자 {n}개가 어디에도 드러나지 않음 — 부속 {in_parts}, 통계 {dict(po.stats)}"
    )


def test_pd44_unreadable_file_fails_only_that_record(tmp_path):
    """권한 000 파일 하나(크기·존재는 맞음 — 시작 전 검사 통과): 실행 전체가 멈추지 않고 그 레코드만 conversion_error(실패 레코드 모양)."""
    if os.geteuid() == 0:
        pytest.skip("root 로는 권한 000 파일도 읽힘")
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column", "invisible_text"])
    p = corpus / ents["two_column"]["rel"]
    p.chmod(0)
    try:
        run = L.run_convert(
            tmp_path, L.base_params(raw=ref, sample={"files": 2}), corpus=corpus, out=out
        )
    finally:
        p.chmod(0o644)
    assert run.rc == 0 and run.art is not None, run
    recs = L.records(run.art)
    r = recs[f"raw:{ents['two_column']['rel']}"]
    assert r["triage"]["exclude_reason"] == "conversion_error" and r.get("failure"), r["triage"]
    assert (
        r["md"] == ""
        and r["page_map"] == []
        and r["pages_excluded"] == []
        and r["pages_total"] is None
    )
    assert str(tmp_path) not in r["failure"]["detail"]
    assert recs[f"raw:{ents['invisible_text']['rel']}"]["triage"]["exclude_reason"] is None


ENGINE_TOPS = ("mineru", "docvortex", "vllm", "torch", "mineru_vl_utils", "transformers")
_STR_IMPORT = re.compile(r"(?m)^\s*(?:import|from)\s+(" + "|".join(ENGINE_TOPS) + r")\b")


def string_import_hits(root):
    hits = []
    for py in sorted(root.rglob("*.py")):
        if "__pycache__" in py.parts:
            continue
        rel = py.relative_to(root).as_posix()
        if rel == "engine/worker.py":
            continue
        for n in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if (
                isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and (m := _STR_IMPORT.search(n.value))
            ):
                hits.append(f"{rel}:{n.lineno}: 문자열 안 import {m.group(1)}")
    return hits


def test_pd54_engine_imports_in_strings_only_in_worker():
    """S-imports 확장: 문자열 안 파이썬 코드(엔진 파이썬에 -c 로 넘기는 탐침 등)의 엔진 꾸러미 import 도 engine/worker.py 에만."""
    hits = string_import_hits(L.SRC / "pmodel_pdf2md")
    assert not hits, "엔진 꾸러미 import 가 문자열로 engine/worker.py 밖에 있음:\n" + "\n".join(
        hits
    )


def test_pd54_negative_control(tmp_path):
    """음성 대조: worker.py 밖 파일의 문자열에 `import vllm` 줄을 넣으면 잡힘, worker.py 안이면 허용."""
    root = tmp_path / "pkg"
    (root / "engine").mkdir(parents=True)
    (root / "engine/worker.py").write_text('P = "import torch\\n"\n', encoding="utf-8")
    (root / "probe.py").write_text(
        'CODE = """\nimport json\n    import vllm\n"""\n', encoding="utf-8"
    )
    hits = string_import_hits(root)
    print("[음성 대조 PD54] →", hits)
    assert hits == ["probe.py:1: 문자열 안 import vllm"], hits


def _lock_versions():
    import tomllib

    lock = tomllib.loads((L.ROOT / "containers/extract-gpu/uv.lock").read_text(encoding="utf-8"))
    return {p["name"]: p.get("version") for p in lock.get("package", [])}


def _fake_py(d, version):
    """판 탐침 꼴 JSON — 함께 쓰는 꾸러미 판은 엔진 lock 그대로(설치 판 불일치가 다른 이유로 생기지 않게), mineru 만 version."""
    d.mkdir(parents=True, exist_ok=True)
    lv = _lock_versions()
    doc = {
        "python": "3.12.0",
        "versions": {
            "mineru": version,
            **{
                k: lv.get(k) for k in ("docvortex", "mineru-vl-utils", "vllm", "torch", "pypdfium2")
            },
        },
        "licenses": {},
    }
    p = d / "python"
    p.write_text(f"#!/bin/sh\necho '{json.dumps(doc)}'\n", encoding="utf-8")
    p.chmod(0o755)
    return p


def _run_origin(base, params, corpus, out, origin, extra_env):
    """spine 이 넘기는 bundle.origin(값의 설정 층 — config_local 등)을 붙여 도구를 부름."""
    run_dir = base / "o_dir"
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"params": params, "outputs": {"md": L.OUT_NAME}, "origin": origin, "recipe": None}
        ),
        encoding="utf-8",
    )
    import subprocess

    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [str(L.NETBLOCK), str(L.SRC), *filter(None, [os.environ.get("PYTHONPATH")])]
            ),
            "PMODEL_OUTPUT": str(out),
            "PMODEL_CORPUS": str(corpus),
            "PMODEL_WORK": str(base / "work"),
            **extra_env,
        }
    )
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_pdf2md",
            "convert",
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
            "--corpus-dir",
            str(corpus),
        ],
        cwd=str(L.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    sample = params.get("sample") is not None or params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    status = json.loads(st.read_text(encoding="utf-8")) if st.is_file() else {}
    codes = {status.get("error_type")} | {f.get("error") for f in status.get("failures") or []}
    msgs = " ".join(
        f.get("message", "")
        for f in status.get("failures") or []
        if f.get("error") == "engine_version_mismatch"
    )
    return r.returncode, codes, msgs


@pytest.mark.slow
def test_pd42_full_run_with_config_local_engine_version_rejected(tmp_path):
    """전체 실행(표본 아님)에서 엔진 판이 사용자 덮기(config.local — origin 층 config_local)에서 왔으면 engine_version_mismatch —
    사전 파일럿용 덮기로 전체 변환이 돌지 않게. 표본 실행에는 이 이유의 거부가 없음.
    설치 판 = 설정 판 = 엔진 lock 판(4.0.12)으로 두어 설치·잠금 대조에는 걸리지 않게 하고, 「층에서 덮음」 규칙만이 전체 실행을 거부하게 한다
    (음성 대조 PD42 — 그 규칙을 끄면 이 시험이 실패)."""
    ver = L.lock_mineru()
    corpus, out, ref, _ = L.make_input(tmp_path, ["two_column"])
    env = {L.ENGINE_PY_ENV: str(_fake_py(tmp_path / "env", ver))}
    p = L.base_params(
        raw=ref,
        engine="mineru",
        engine_version=ver,
        full_run_approval=f"{L.TEST_DECISION}@0123456789ab",
    )
    rc, codes, msgs = _run_origin(
        tmp_path / "f", p, corpus, out, {"engine_version": "config_local"}, env
    )
    assert rc == 2 and "engine_version_mismatch" in codes, (rc, codes)
    assert "config_local 층에서 덮음" in msgs, msgs  # 설치·잠금 대조가 아니라 층 규칙이 거부한 것
    rc2, codes2, msgs2 = _run_origin(
        tmp_path / "s",
        {**p, "full_run_approval": None, "sample": {"files": 1}},
        corpus,
        out,
        {"engine_version": "config_local"},
        env,
    )
    assert "engine_version_mismatch" not in codes2, (
        codes2,
        msgs2,
    )  # 표본 실행은 덮기 판으로 돎(사전 파일럿)
    print(
        f"[PD42] 전체 {sorted(c for c in codes if c)} · 표본 {sorted(c for c in codes2 if c)} · 메시지 {msgs[:200]}"
    )
