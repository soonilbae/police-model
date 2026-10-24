# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""spine 종단(slow, 판 1.4): 실제 레시피(recipes/police)의 파일럿 단계 pilot_pdf(raw 없음 — source_entry + 선정 목록)가 spine 의 레시피 해석·
parent 계산을 통과하는가. 저장소를 임시 자리에 복사(도구 src·레시피·엔진 lock — 시험 폴더 제외)하고 pmodel.toml 을 그 자리 기준으로 둔다.

- `pmodel show pilot_pdf`: 네 run(kci·police_manual·police_textbook·police_investigation_textbook) 모두 실행 가능(막힘·설정 오류 없음).
- `pmodel run pilot_pdf --run kci --sample files:<config 수> --precheck-only`: spine 이 넘긴 파라미터에 raw 가 없고 source·pilot_selection·sample 이
  있으며, 도구 시작 전 검사에서 파라미터 꼴 오류(param_invalid·param_not_applicable)가 없음. 남는 문제는 사람·환경 상태(등급 미정·선정 목록
  sha256 미기재·이 임시 자리의 엔진 환경 없음)뿐 — 그 셋은 지금 판의 정상 상태라 기대 목록으로 둔다.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pdf2md_te_lib as L
import pytest

pytestmark = pytest.mark.slow

EXPECTED_STATE_PROBLEMS = {
    "tier_undecided",
    "pilot_selection_invalid",
    "engine_env_missing",
    "engine_version_mismatch",
    "engine_weights_mismatch",
    "engine_license_unknown",
    "engine_network_open",
    "gpu_unavailable",
    "full_run_not_approved",
} | (set() if (L.ROOT / "corpus").is_dir() else {"input_missing"})


def _repo(tmp_path):
    r = tmp_path / "repo"
    ign = shutil.ignore_patterns("tests", "__pycache__", "*.pyc")
    for t in sorted((L.ROOT / "tools").iterdir()):
        if t.is_dir():
            shutil.copytree(t, r / "tools" / t.name, ignore=ign)
    shutil.copytree(L.ROOT / "recipes", r / "recipes", ignore=ign)
    if os.environ.get("PDF2MD_TE_RECIPE"):  # 음성 대조: 깨뜨린 recipe.yaml 사본
        shutil.copy2(os.environ["PDF2MD_TE_RECIPE"], r / "recipes/police/recipe.yaml")
    shutil.copytree(L.ROOT / "containers", r / "containers", ignore=ign)
    for d in ("output", "work"):
        (r / d).mkdir()
    # corpus 는 실제 자리(읽기만 — 선정 목록 파일의 sha256·크기 대조). 없는 기계면 빈 자리(그때 input_missing 은 상태 문제)
    corpus = L.ROOT / "corpus" if (L.ROOT / "corpus").is_dir() else r / "corpus"
    corpus.mkdir(exist_ok=True)
    (r / "pmodel.toml").write_text(
        f'recipe = "police"\noutput_dir = "output"\ncorpus_dir = "{corpus}"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    return r


def _pmodel(root, *args):
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(root),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(L.NETBLOCK),
    }
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args, "--json"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    return r, json.loads(r.stdout)


def test_pilot_stage_resolves_through_spine(tmp_path):
    root = _repo(tmp_path)
    r, doc = _pmodel(root, "show", "pilot_pdf")
    assert doc["exit_code"] == 0, doc
    runs = {x["run_id"]: x["state"] for x in doc["result"]["runs"]}
    assert runs == dict.fromkeys(
        ["kci", "police_manual", "police_textbook", "police_investigation_textbook"], "ready"
    ), runs

    n = L.config_convert()["pdf_pilot"]["kci"]
    r, doc = _pmodel(
        root, "run", "pilot_pdf", "--run", "kci", "--sample", f"files:{n}", "--precheck-only"
    )
    codes = {p["code"] for p in doc.get("problems", [])}
    assert not codes & {
        "recipe_invalid",
        "config_invalid",
        "ref_invalid",
        "params_table_mismatch",
        "sample_not_supported",
    }, doc
    att = sorted((root / "output/_runs/pilot_pdf/kci").glob("attempt_*"))[-1]
    params = json.loads((att / "params.json").read_text(encoding="utf-8"))["params"]
    assert (
        params.get("raw") is None
        and params["source"] == "kci"
        and (params.get("pilot_selection") or {}).get("path")
        and params["sample"] == {"files": n}
    ), params
    log = (att / "stdout.log").read_text(encoding="utf-8")
    lines = [x for x in log.splitlines() if x.startswith("{")]
    tool_codes = {p["error"] for p in json.loads(lines[-1])["precheck"]} if lines else set()
    print(f"[spine pilot_pdf] spine 문제 {sorted(codes)} · 도구 시작 전 검사 {sorted(tool_codes)}")
    assert not tool_codes & {"param_invalid", "param_not_applicable", "pilot_requires_sample"}, (
        tool_codes
    )
    assert tool_codes <= EXPECTED_STATE_PROBLEMS, tool_codes - EXPECTED_STATE_PROBLEMS
