# SPDX-License-Identifier: Apache-2.0
"""A0 배선 준비(4B 배선 계획 A0-w · FW-gen 의 도구 쪽 — eval.md §31.6) — 레시피 run 이 config 잎에서 넣을 값이 도구 파라미터에 맞는지.

레시피 배선 자체(단계·config 실키)는 다음 회차(contract-designer). 여기서는 ① 지금 config 의 eval.validity 덩이가 validity 파라미터에 그대로 맞음
② 제안 잎(생성 채점 scoring·engine·thinking)을 spine 과 같은 YAML 읽기(safe_load)로 읽었을 때 evaluate 파라미터에 맞음 — 따옴표 없는 off 함정
③ tool.toml 선언(watchsuite 명령·역할·산출) ④ probe·watchsuite 가 같은 씨앗 칸(qc_seed)을 받음.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import probeflow as PF  # noqa: E402, N812
from pmodel_eval import validflow as VF  # noqa: E402, N812
from pmodel_eval import watchflow as WF  # noqa: E402, N812
from pmodel_eval.params import EvalParams, ValidityConfig  # noqa: E402
from pydantic import ValidationError  # noqa: E402

yaml = pytest.importorskip("yaml")


def test_config_validity_block_fits_params():
    cfg = yaml.safe_load((ROOT / "recipes/police/config/eval.yaml").read_text(encoding="utf-8"))
    v = ValidityConfig.model_validate(cfg["eval"]["validity"])
    assert v.denominator == "all_items"
    EvalParams.model_validate({"validity": cfg["eval"]["validity"]})


@pytest.mark.parametrize(
    ("leaf", "ok"),
    [
        ('scoring: [generate_parse]\nengine: vllm\nthinking: "off"', True),
        ("scoring: [generate_parse]\nengine: vllm\nthinking: null", True),
        ('scoring: [generate_parse]\nengine: vllm\nthinking: "on"', True),
        ("scoring: [generate_parse]\nengine: vllm\nthinking: off", False),  # YAML 1.1 → False
        ("scoring: generate_parse\nengine: vllm", False),  # 목록이 아님
    ],
)
def test_generation_leaves_as_spine_reads_them(leaf, ok):
    vals = yaml.safe_load(leaf)
    if ok:
        p = EvalParams.model_validate(vals)
        assert p.scoring == ["generate_parse"] and p.engine == "vllm"
    else:
        with pytest.raises(ValidationError) as e:
            EvalParams.model_validate(vals)
        if vals.get("thinking") is False:
            assert "따옴표" in str(e.value)


def test_tool_toml_declares_watchsuite():
    t = tomllib.loads((HERE.parent / "tool.toml").read_text(encoding="utf-8"))
    assert "watchsuite" in t["tool"]["commands"]
    roles = {(c["role"], c["type"]): c for c in t["consumes"]}
    assert "watchsuite" in roles[("watch", "qa_jsonl")]["commands"]
    assert "watchsuite" in roles[("qc", "qc_exclusions")]["commands"]
    prod = [p for p in t["produces"] if p["role"] == WF.ROLE]
    assert (
        len(prod) == 1 and prod[0]["type"] == "eval_suite" and prod[0]["commands"] == ["watchsuite"]
    )
    assert {"watchsuite.params_consistent", "watchsuite.items_present"} <= set(
        t["precheck"]["items"]
    )
    assert WF.MEASURE in t["measures"]["names"]
    # 산출 역할 이름이 어느 입력 역할과도 겹치지 않음(spec 이 산출 쪽을 먼저 읽는 함정 — pdf2md md_in 선례)
    assert WF.ROLE not in {c["role"] for c in t["consumes"]}


def test_command_keys_are_params():
    fields = set(EvalParams.model_fields)
    for keys in (WF.KEYS, PF.KEYS, VF.KEYS if hasattr(VF, "KEYS") else ()):
        assert set(keys) <= fields
    assert "qc_seed" in WF.KEYS and "qc_seed" in PF.KEYS  # 같은 씨앗 칸 — 같은 config 잎에서 받음
