# SPDX-License-Identifier: Apache-2.0
"""examgen EJ1b(계약 docs/tools/examgen.md §20.9 ③④ · 장부 D2-0758) 구현자 최소 시험 —
③ calibrate 가 `limit` 을 받되 판정 범위를 줄이지 않음(표본 표지 + measure examgen.sample) ·
④ `calib.parse_answer` 통과 행 basis 빈칸 허용 · 결함 행 필수 · 저장소에 실린 실제 판정 파일 열 개가 parse 를 지나 정답지 204/375/143.
음성 대조·사본 동기(trainset examgate.parse) 시험은 test-engineer 몫."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import calib_testlib as CT
import eg_testlib as T
import yaml
from pmodel_examgen import calib as CB
from pmodel_examgen._vendor import manifest as VM
from pmodel_examgen.checks import postcheck

REPO = Path(__file__).resolve().parents[3]


def _arts(out: Path) -> list[Path]:
    return sorted(x.parent for x in (out / "examgen" / CB.OUT_NAME).glob("*/manifest.json"))


def _resolved_params(d: Path) -> dict:
    return VM.read_resolved_config(d / VM.RESOLVED_CONFIG_NAME)["body"]["params"]


def _is_sample(d: Path) -> bool:
    """spine 표본 판정 규칙(manifest.is_sample_artifact — 소비 도구가 input_is_sample 을 거는 근거)."""
    return VM.is_sample_artifact(json.loads((d / "manifest.json").read_text(encoding="utf-8")), d)


# ───────────────────────────── ③ limit 받기 · 범위 불변 ─────────────────────────────


def test_calibrate_limit_accepted_range_not_reduced(tmp_path):
    """§20.9 ③: --limit 표본 실행(100000·1)이 끝까지 돌고 판정 수·예측 바이트 = limit 없는 실행. 표본 표지는 resolved_config params.limit · measure examgen.sample."""
    out = tmp_path / "out"
    inp = CT.calib_inputs(out, tmp_path)
    knobs = {"judge": "code_sha50"}
    got = {}
    for lim in (None, 100000, 1):
        over = {} if lim is None else {"limit": lim}
        p = CT.calib_params(inp, **over)
        before = set(_arts(out))
        rc, _st, log = T.run("calibrate", p, out, tmp_path / f"run-{lim}", knobs=knobs)
        assert rc == 0, log[-3000:]
        new = sorted(set(_arts(out)) - before)
        assert len(new) == 1, (lim, new)  # limit 은 파생 열쇠(params)에 들어 다른 산출
        d = new[0]
        assert postcheck(d, out=out) == []
        ms = json.loads((d / "measures.json").read_text(encoding="utf-8"))
        rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
        got[lim] = (d, ms, rep)
        st_name = "status.json" if lim is None else "status.sample.json"
        assert (tmp_path / f"run-{lim}" / st_name).is_file()
    d0, ms0, rep0 = got[None]
    assert ms0["examgen.sample"] is None and "limit" not in _resolved_params(d0)
    assert not _is_sample(d0)
    for lim in (100000, 1):
        d, ms, rep = got[lim]
        cal, cal0 = rep["calibration"], rep0["calibration"]
        assert cal["false_options"] == cal0["false_options"] == 12
        assert cal["items"] == cal0["items"]
        assert (d / "predictions.jsonl").read_bytes() == (d0 / "predictions.jsonl").read_bytes()
        assert (d / "labels.jsonl").read_bytes() == (d0 / "labels.jsonl").read_bytes()
        assert ms["examgen.sample"] == {"limit": lim, "units_in": 12, "units_taken": 12}
        assert _resolved_params(d)["limit"] == lim and _is_sample(d)  # spine 표본 표지


def test_calibrate_precheck_limit_ok_other_generate_keys_rejected(tmp_path):
    out = tmp_path / "out"
    inp = CT.calib_inputs(out, tmp_path)
    rc, st, log = T.run(
        "calibrate",
        CT.calib_params(inp, limit=100000),
        out,
        tmp_path / "run1",
        extra=["--precheck-only"],
    )
    assert rc == 0, log[-2000:]
    rc, st, log = T.run(
        "calibrate",
        CT.calib_params(inp, limit=100000, anchor_quota={"형법": 1}),
        out,
        tmp_path / "run2",
        extra=["--precheck-only"],
    )
    got = log + json.dumps(st, ensure_ascii=False)
    assert rc == 2 and "params.not_accepted" in got and "anchor_quota" in got
    assert "limit 를 받지" not in got and "limit, " not in got


# ───────────────────────────── ④ 통과 행 basis 빈칸 ─────────────────────────────


def _rows(*vb: tuple[str, str, str]) -> str:
    """(verdict, defects, basis) → 판정 파일 글(지어낸 줄)."""
    out = []
    for i, (v, d, b) in enumerate(vb):
        txt = CT.answer_text({f"r{i}": (v, d)}, judge="B", model="m")
        o = json.loads(txt)
        o["basis"] = b
        out.append(json.dumps(o, ensure_ascii=False))
    return "\n".join(out) + "\n"


def test_parse_answer_pass_row_empty_basis_ok_defect_row_required():
    rows, probs = CB.parse_answer(
        _rows(("통과", "", ""), ("통과", "", "  "), ("결함", "바", "근거"))
    )
    assert not probs and len(rows) == 3
    _r, probs = CB.parse_answer(_rows(("통과", "", ""), ("결함", "바", "")))
    assert probs == ["2행: basis 가 비었음"]
    # 키는 닫힌 목록 그대로 — basis 키가 없으면 통과 행도 꼴 오류
    o = json.loads(CT.answer_text({"r0": ("통과", "")}, judge="B", model="m"))
    del o["basis"]
    _r, probs = CB.parse_answer(json.dumps(o, ensure_ascii=False) + "\n")
    assert probs and "키가" in probs[0]
    # judge·model 은 통과 행도 필수(그대로)
    o = json.loads(CT.answer_text({"r0": ("통과", "")}, judge="B", model="m"))
    o["model"] = ""
    _r, probs = CB.parse_answer(json.dumps(o, ensure_ascii=False) + "\n")
    assert probs == ["1행: model 가 비었음"]


def test_real_answer_files_parse_and_label_counts():
    """저장소에 실린 판정 파일 열 개(config examgen.judge_calibration.answer_sets — sha 대조 포함)가 parse 를 지나고
    정답지 = 양성 204 · 음성 375 · 제외 143(엇갈림 115 · 코드 밖 28)(계약 §20.3 ① ㉠). 행 집합은 판정자 A 파일의 row_id(시트 key 와 같음 — test_calibrate 실측 시험이 대조)."""
    cfg = yaml.safe_load((REPO / "recipes/police/config/examgen.yaml").read_text(encoding="utf-8"))
    sets = cfg["examgen"]["judge_calibration"]["answer_sets"]
    assert len(sets) == 5
    by: Counter[str] = Counter()
    empty_pass_basis = 0
    for name, files in sorted(sets.items()):
        a_path = REPO / files[0]["path"]
        ids = [
            json.loads(x)["row_id"] for x in a_path.read_text(encoding="utf-8").splitlines() if x
        ]
        for f in files:
            rows, probs = CB.parse_answer((REPO / f["path"]).read_text(encoding="utf-8"))
            assert not probs, (f["path"], probs[:3])
            empty_pass_basis += sum(
                1 for r in rows if r["verdict"] == "통과" and not r["basis"].strip()
            )
        ans, probs = CB.read_answer_set(name, ids, files, cwd=REPO)
        assert ans is not None and not probs, probs[:3]
        by.update(x["label"] for x in CB.derive_labels(name, ids, ans))
    assert by == {
        "positive": 204,
        "negative": 375,
        "excluded_disagree": 115,
        "excluded_non_false_codes": 28,
    }
    assert empty_pass_basis == 97  # 판정자 B 생성판 넷(계약 §20.8 ⑨ ㉡ — 이 시험이 셈)
