# SPDX-License-Identifier: Apache-2.0
"""감사 QW2 자기 시험(docs/tools/respgen.md §18) — 재작성 run 의 실행 열쇠에 등록부 통째·짝 표 통째·주 모델이 들지 않고
재작성 모델 항목 하나(`rewriter_entry`)와 그 이름(`rewriter` — 짝 표의 한 칸)만 든다.

열쇠 시험은 spine 의 `cfg_get`·`key_params`·`run_key` 로 실제 레시피 config 에서 제안 배선 줄(§18 ③)의 값을 풀어 셈한다
(레시피 줄은 다음 배선 회차가 바꿈 — 이 시험은 도구 파라미터 꼴이 그 줄로 좁은 열쇠를 낼 수 있음을 보임).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import respgen_fx as X
from pmodel_respgen.params import RespgenParams

pc_recipe = pytest.importorskip("pmodel_core.recipe")
pc_spec = pytest.importorskip("pmodel_core.spec")

ROOT = Path(__file__).resolve().parents[3]
REC = ROOT / "recipes" / "police"
#: 제안 배선(§18 ③) — 4B 재작성 run
WIRE = {
    "rewriter": "base_model.instruct_pairs.qwen3-4b-base",
    "rewriter_entry": "base_model.models.qwen3-4b-instruct",
    "prohibited_models": "qa.llm_generated_policy.prohibited_models",
    "form": "sft.response_form.form",
    "keep": "sft.response_form.keep",
    "batch": "sft.respgen.batch",
    "seed": "sft.respgen.seed",
}
ART = {
    "records": {"ref": "art://trainset/law-sft@approved", "content_id": "merkle:sha256:" + "1" * 64, "path": "<output>/r"},
    "model": {"ref": "art://ckpt/model-ckpt.qwen3-4b-instruct@gate_passed", "content_id": "merkle:sha256:" + "2" * 64, "path": "<output>/m"},
    "verifier": {"ref": "art://trainset/trainset-verifiers@approved", "content_id": "merkle:sha256:" + "3" * 64, "path": "<output>/v"},
}  # fmt: skip


@pytest.fixture(scope="module")
def base_cfg() -> dict:
    if not (REC / "config.yaml").is_file():
        pytest.skip("레시피 config 없음")
    return pc_recipe.read_base_config(REC)


@pytest.fixture(scope="module")
def decl():
    return pc_spec.load_tool(ROOT / "tools" / "respgen" / "tool.toml")


def _key(cfg: dict, decl) -> str:
    params = {**ART, **{k: pc_recipe.cfg_get(cfg, v) for k, v in WIRE.items()}}
    RespgenParams.model_validate(params)  # 실제 등록부 항목이 도구 스키마를 통과
    return pc_recipe.run_key({"params": pc_recipe.key_params(params, decl)})


def _mut(cfg: dict, f) -> dict:
    c = copy.deepcopy(cfg)
    f(c)
    return c


UNRELATED = {
    "다른 등록부 항목 칸": lambda c: c["base_model"]["models"]["qwen3-8b-base"].update(
        family="바뀜"
    ),
    "등록부 항목 더함": lambda c: c["base_model"]["models"].update(
        {"새-모델": {"repo": "x/y", "revision": "b" * 40}}
    ),
    "기반 짝 항목(4B 기반) 칸": lambda c: c["base_model"]["models"]["qwen3-4b-base"].update(
        params_b=4.1
    ),
    "주 모델 바꿈(이전 뒤 8B)": lambda c: c["base_model"].update(primary="qwen3-8b-base"),
    "배포 출발 적음": lambda c: c["base_model"].update(deploy_start="qwen3-8b-instruct"),
    "다른 짝 표 칸": lambda c: c["base_model"]["instruct_pairs"].update(
        {"qwen3-8b-base": "다른-지시"}
    ),
}
RELATED = {
    "짝 모델 판": lambda c: c["base_model"]["models"]["qwen3-4b-instruct"].update(
        revision="c" * 40
    ),
    "짝 모델 라이선스": lambda c: c["base_model"]["models"]["qwen3-4b-instruct"].update(
        license="바뀜"
    ),
    "짝 모델 생각 선언": lambda c: c["base_model"]["models"]["qwen3-4b-instruct"][
        "thinking"
    ].update(default="off"),
    "짝 표의 4B 칸": lambda c: c["base_model"]["instruct_pairs"].update(
        {"qwen3-4b-base": "qwen3-8b-instruct"}
    ),
}


@pytest.mark.parametrize("case", list(UNRELATED))
def test_unrelated_config_change_keeps_key(base_cfg, decl, case):
    assert _key(_mut(base_cfg, UNRELATED[case]), decl) == _key(base_cfg, decl)


@pytest.mark.parametrize("case", list(RELATED))
def test_rewriter_entry_change_moves_key(base_cfg, decl, case):
    assert _key(_mut(base_cfg, RELATED[case]), decl) != _key(base_cfg, decl)


def test_old_registry_params_rejected(tmp_path: Path) -> None:
    """옛 파라미터(models·pairs·primary·deploy_start)는 스키마 밖(extra 금지) — 배선이 옛 줄을 남기면 시작 전 param_invalid."""
    p = X.world(tmp_path / "out")
    for k, v in (("models", {}), ("pairs", {}), ("primary", "fx-base"), ("deploy_start", None)):
        with pytest.raises(ValueError, match=k):
            RespgenParams.model_validate({**p, k: v})


def test_entry_revision_mismatch_is_not_pair(tmp_path: Path) -> None:
    """받은 체크포인트와 항목의 판이 다르면 rewriter_not_pair(이름이 맞아도)."""
    p = X.world(tmp_path / "out")
    p["rewriter_entry"] = {**p["rewriter_entry"], "revision": "b" * 40}
    code, _st, log = X.run(p, tmp_path / "out", tmp_path / "run", extra=("--precheck-only",))
    assert code == 2 and "rewriter_not_pair" in log and "model.is_pair" in log, log
