# SPDX-License-Identifier: Apache-2.0
"""mix `sft-overlay` — 교사 모드 swap 의 「입력 모델 하나」 대조(장부 D2-0978 · 구현 기록 mix.md §50). 구현자 최소 자기 시험.

① 지역 교사(부모 model = 교사 ≠ 되새김 모델, 부모 student = 되새김 모델) → 통과 · 기록 바이트 = 같은 줄의 학생 없는 swap 산출 ·
   measure mix.overlay.teacher_model(교사 판·학생 판·교사 measure 사본).
② 끝점 교사(부모 model 없음, student = 되새김 모델) → 통과 · teacher_model.content_id = null.
③ 음성 대조: 학생도 되새김 모델과 다르면 inputs.rewriter_single 로 거부.
④ 학생 없는 swap(지금 12B 갈래) — 고치기 전 코드(git archive FIX_BASE_REV)와 산출 content_id·measures·resolved_config 같음, teacher_model 칸 없음.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
import test_mix_ov2 as OV2
import test_mix_ovl as OVL
from pmodel_core import manifest as mf

#: 이 고침 앞 커밋(학생 없는 갈래 대조용 옛 코드)
FIX_BASE_REV = "4ab049f"

TEACHER_MEASURE = {
    "mode": "local",
    "name": "teacher-fx",
    "samples": 1,
    "served": None,
    "student": "model-fx",
}


@pytest.fixture(scope="module")
def ow(tmp_path_factory: pytest.TempPathFactory) -> OVL.OvWorld:
    return OVL.OvWorld(tmp_path_factory.mktemp("ovt"))


def _teacher_swap(
    ow: OVL.OvWorld, name: str, parents: list[tuple[str, Path]], teacher: dict[str, Any]
) -> Path:
    rows, _plan = OVL.selfrw_rows(ow.picked)
    return OVL.commit(
        ow.w.out, tool="respgen", command="selfrw", name=name, type_="selfrw_jsonl",
        parents=[("mixed", ow.picked), *parents], rows=rows,
        measures={"respgen.selfrw.counts": {"kept_original": {"answer_mismatch": 1}}, "respgen.selfrw.teacher": teacher},
    )  # fmt: skip


def _run(
    ow: OVL.OvWorld, tag: str, swap: Path, **kw: Any
) -> tuple[int, dict[str, Any] | None, str]:
    return OVL.run_cmd(
        ow.w, ow.w.root / "runs" / tag, "sft-overlay", ow.ov_params(swap=ow.w.ref(swap)), tag, **kw
    )


def test_local_teacher_passes_and_records_teacher(ow: OVL.OvWorld) -> None:
    sw = _teacher_swap(
        ow, "srw-teacher-local", [("model", ow.model2), ("student", ow.model)], TEACHER_MEASURE
    )
    rc, st, err = _run(ow, "ovt-local", sw)
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    rc, st0, err = _run(ow, "ovt-plain", ow.swap)
    assert rc == 0, err
    d0 = ow.w.out / st0["overlaid"]
    OV2._same_records(d, d0)  # 같은 줄 — 대조 방식만 다르고 산출 기록은 같음
    ov = OVL.meas(d)["mix.overlay"]
    assert ov["teacher_model"] == {
        "mode": "local",
        "name": "teacher-fx",
        "content_id": OVL.cid(ow.model2),
        "student_content_id": OVL.cid(ow.model),
        "student_name": "model-fx",
    }
    assert "teacher_model" not in OVL.meas(d0)["mix.overlay"]
    assert ov["swap"]["applied"] == OVL.meas(d0)["mix.overlay"]["swap"]["applied"]


def test_served_teacher_passes(ow: OVL.OvWorld) -> None:
    t = {**TEACHER_MEASURE, "mode": "served", "name": "served-fx"}
    sw = _teacher_swap(ow, "srw-teacher-served", [("student", ow.model)], t)
    rc, st, err = _run(ow, "ovt-served", sw)
    assert rc == 0, err
    ov = OVL.meas(ow.w.out / st["overlaid"])["mix.overlay"]
    assert ov["teacher_model"]["content_id"] is None
    assert ov["teacher_model"]["mode"] == "served"
    assert ov["teacher_model"]["student_content_id"] == OVL.cid(ow.model)


def test_teacher_student_mismatch_rejected(ow: OVL.OvWorld) -> None:
    """음성 대조 — 학생이 되새김 모델과 다르면 교사 모드여도 거부."""
    sw = _teacher_swap(
        ow, "srw-teacher-bad", [("model", ow.model), ("student", ow.model2)], TEACHER_MEASURE
    )
    rc, st, err = _run(ow, "ovt-bad", sw, precheck_only=True)
    assert rc == 2, err
    got = OVL.items(st)
    assert "inputs.rewriter_single" in got, (got, err)
    msg = next(x["message"] for x in st["failures"] if x["item"] == "inputs.rewriter_single")
    assert "swap(학생)" in msg
    print("음성 대조[교사 모드 · 학생 ≠ 되새김 모델] →", msg)  # noqa: T201


def _src_at(rev: str, tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(OVL.REPO), "archive", rev, "tools/mix/src", "tools/mix/tool.toml"],
            capture_output=True, check=True, timeout=120,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
    return tmp / "tools" / "mix" / "src"


def test_no_student_swap_same_as_before_fix(ow: OVL.OvWorld, tmp_path: Path) -> None:
    src = _src_at(FIX_BASE_REV, tmp_path)
    if src is None:
        pytest.skip(f"git archive {FIX_BASE_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("new", None), ("old", OV2._env(src))):
        rc, st, err = _run(ow, f"ovc-{tag}", ow.swap, env=env)
        assert rc == 0, err
        got[tag] = ow.w.out / st["overlaid"]
    a, b = got["old"], got["new"]
    OV2._same_records(a, b)
    assert OVL.cid(a) == OVL.cid(b)
    assert OV2._sha(a / mf.RESOLVED_CONFIG_NAME) == OV2._sha(b / mf.RESOLVED_CONFIG_NAME)
    mb = OV2._strip_time(OVL.meas(b))
    # 판 15(§52.2 — 회차 MX-rsn): 이 판 코드는 풀이 몫 measure 하나를 더 냄 — 그것을 빼면 옛 measures 그대로
    assert mb.pop("mix.overlay.rationale")["min_share"] is None
    assert OV2._strip_time(OVL.meas(a)) == mb
