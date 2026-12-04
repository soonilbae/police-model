# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, E501 — 모듈 한 글자 별칭, assert, 긴 줄
"""selfrw 지문 목록 전달 기록 measure `respgen.selfrw.leak_list_passthrough`(respgen.md §34.12 ① — D2-1083) 최소 자기 시험.

① 모든 selfrw 갈래(모드 없음 · rejection · 지역 교사 rejection · 지역 교사 rejection_rewrite)의 골든 content_id 가 그대로이고(measures.json 은 content_id 밖)
   산출 둘(기록·보고)의 measures.json 에 칸이 있음 — 입력 혼합에 mix.near_block 이 없으면 null.
② 입력 혼합에 mix.near_block 이 있으면 그 list_content_id · 생각 켬 보고의 leak_list_passthrough 칸 = measure 사본.
③ 사후 검사: 새 산출(manifest 없음)에서 이름이 빠지면 artifact.measures_present · 값이 입력과 다르면 artifact.measures_present ·
   생각 켬 보고 칸 ≠ measure 면 report.shape · 끝난 산출(manifest 있음)에 이름이 없으면 [compat] 으로 통과.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import compat_golden as G
import self_fx as S
import test_srj as TS
import test_srjr as TJ
import test_srt as TT
import test_tch as TC
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrun as RUN
from pmodel_respgen._vendor import manifest as M

SRC = Path(__file__).resolve().parents[1] / "src"
NAME = RUN.LEAK_PASSTHROUGH_MEASURE
CID = "merkle:sha256:" + "5" * 64
NULL = {"input_list_content_id": None, "checked_here": False}


def _outputs(work: Path) -> list[tuple[str, Path]]:
    got = []
    for mf in sorted(work.rglob(M.MANIFEST_NAME)):
        t = json.loads(mf.read_text(encoding="utf-8"))["type"]
        if t in ("selfrw_jsonl", "selfrw_report"):
            got.append((t, mf.parent))
    return got


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))


def test_every_branch_measure_and_goldens_same(tmp_path: Path) -> None:
    """생각 끔 갈래 넷의 골든 content_id 그대로 + measure 칸(입력에 mix.near_block 없음 → null)."""
    runs = (
        ("modeless", G.golden_selfrw, "sample", TS.SRW_GOLDEN),
        ("rejection", G.golden_selfrj, "sample", TC.SRJ_GOLDEN),
        ("teacher_rejection", G.golden_selftch, "sample", TJ.TCH_GOLDEN),
        ("teacher_fill", G.golden_selffill, "sample", TT.FILL_GOLDEN),
    )
    for name, fn, case, gold in runs:
        work = tmp_path / name
        assert fn(SRC, work, cases=(case,)) == {case: gold[case]}, name
        outs = _outputs(work)
        assert sorted(t for t, _d in outs) == ["selfrw_jsonl", "selfrw_report"], (name, outs)
        for _t, d in outs:
            assert _meas(d)[NAME] == NULL, (name, d)


def _plant_near_block(out: Path, p: dict[str, Any], cid: str = CID) -> None:
    """입력 혼합 산출의 measures.json 에 mix.near_block 을 심음(measures 는 content_id 밖 — 입력 식별 그대로)."""
    d = out / str(p["mixed"]["path"]).removeprefix("<output>/")
    mp = d / M.MEASURES_NAME
    os.chmod(d, 0o755)
    if mp.exists():
        os.chmod(mp, 0o644)
    mp.write_text(
        json.dumps({"mix.near_block": {"rule": "ndb-1", "list_content_id": cid}}), encoding="utf-8"
    )


def _go(
    tmp: Path, name: str, p: dict[str, Any], out: Path, env: dict[str, str]
) -> tuple[Path, Path]:
    code, st, log = S.run("selfrw", p, out, tmp / name / "run", env=env)
    assert code == 0, log[-3000:]
    return out / st["selfrw"], out / st["srw_report"]


def _copy_unsealed(d: Path, dst: Path, *, keep_manifest: bool = False) -> Path:
    shutil.copytree(d, dst)
    for x in [dst, *dst.rglob("*")]:
        os.chmod(x, 0o755 if x.is_dir() else 0o644)
    if not keep_manifest:
        (dst / M.MANIFEST_NAME).unlink()
    return dst


def _set_measure(d: Path, value: Any, *, drop: bool = False) -> None:
    m = _meas(d)
    if drop:
        m.pop(NAME)
    else:
        m[NAME] = value
    (d / M.MEASURES_NAME).write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")


def test_near_block_value_and_postcheck(tmp_path: Path) -> None:
    out = tmp_path / "nb" / "out"
    p = S.srw_world(out)
    _plant_near_block(out, p)
    rec, rep = _go(tmp_path, "nb", p, out, {})
    want = {"input_list_content_id": CID, "checked_here": False}
    assert _meas(rec)[NAME] == want and _meas(rep)[NAME] == want
    assert "leak_list_passthrough" not in json.loads(
        (rep / "report.json").read_text(encoding="utf-8")
    )  # 생각 끔 보고엔 칸 없음
    assert SC.srw_records_postcheck(rec, out) == [] and SC.srw_report_postcheck(rep, out) == []
    # 음성 대조 ① 새 산출(manifest 없음)에서 이름이 빠짐 → artifact.measures_present
    d1 = _copy_unsealed(rec, tmp_path / "x1")
    _set_measure(d1, None, drop=True)
    assert "artifact.measures_present" in {x.item for x in SC.srw_records_postcheck(d1, out)}
    # ② 값이 입력 혼합 measure 와 다름 → artifact.measures_present
    d2 = _copy_unsealed(rec, tmp_path / "x2")
    _set_measure(d2, NULL)
    f2 = [x for x in SC.srw_records_postcheck(d2, out) if x.item == "artifact.measures_present"]
    assert f2 and "다시 지은 값" in f2[0].message
    # ③ 끝난 산출(manifest 있음)에 이름이 없음 → [compat] 통과(그 이름 전에 끝난 산출의 단독 재검사 불변)
    d3 = _copy_unsealed(rec, tmp_path / "x3", keep_manifest=True)
    _set_measure(d3, None, drop=True)
    assert SC.srw_records_postcheck(d3, out) == []
    r3 = _copy_unsealed(rep, tmp_path / "r3", keep_manifest=True)
    _set_measure(r3, None, drop=True)
    assert SC.srw_report_postcheck(r3, out) == []


def test_think_report_copy_equals_measure(tmp_path: Path) -> None:
    out = tmp_path / "th" / "out"
    p = TT.think_params(out)
    _plant_near_block(out, p)
    rec, rep = _go(tmp_path, "th", p, out, {S.FAULT_ENV: json.dumps(TT.KNOBS, ensure_ascii=False)})
    want = {"input_list_content_id": CID, "checked_here": False}
    doc = json.loads((rep / "report.json").read_text(encoding="utf-8"))
    assert doc["leak_list_passthrough"] == want == _meas(rep)[NAME] == _meas(rec)[NAME]
    # 음성 대조: 보고 산출의 measure 를 다른 값으로 → 보고 칸(사본)과 어긋나 report.shape
    d = _copy_unsealed(rep, tmp_path / "t1")
    _set_measure(d, NULL)
    items = {x.item for x in SC.srw_report_postcheck(d, out)}
    assert "report.shape" in items


def test_negative_control_measure_not_written(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 measure 기록 한 줄을 지우면 새 산출의 종료 검사 artifact.measures_present 가 멈춤(골든 run 이 실패)."""
    import pytest  # noqa: PLC0415

    src = tmp_path / "src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_respgen" / "selfrun.py"
    text = f.read_text(encoding="utf-8")
    old = "    meas = {**meas, LEAK_PASSTHROUGH_MEASURE: leak_passthrough(L)}\n"
    assert text.count(old) == 1
    f.write_text(text.replace(old, ""), encoding="utf-8")
    with pytest.raises(SystemExit, match="artifact.measures_present"):
        G.golden_selfrw(src, tmp_path / "g", cases=("sample",))
