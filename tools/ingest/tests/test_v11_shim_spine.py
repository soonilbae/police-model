# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 11 — T22 도구 단독 명령(shim)의 잠금 · T23 spine 이 승인 대기로 읽는 선언(ingest.md §16.2·§16.8).

T22: `python -m pmodel_ingest register --recipe <사본> --source hf_dolly15k` — 레시피 배선(config 의 값 null) → 거부; 작업 레시피 사본의 config.local.yaml 에 값 →
통과; `--precheck-only` 는 같은 항목을 알림. 기대는 §16.2 문안(배선이 풀려 있어야 함 — 레시피 13 run).
T23: tool.toml `[run].approval_param` 이 `load_tool` 을 통과하고, 레시피가 그 키를 실은 run(13원천)만 spine 이 `human_input_needed`(SC-07 꼴)로 세운다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import ingest_golden_lib as G
import ingest_v3_lib as V3
import pytest
import v9_lib as V
import v11_lib as X
import yaml
from pmodel_core.recipe import read_base_config

ROOT = G.ROOT
REC = ROOT / "recipes/police"
KEY = "hf_dolly15k"
APPROVAL_KEY = "full_run_approval"


def _recipe_runs() -> list[dict]:
    """ingest 단계(register)의 run 만 — hwp2md·pdf2md 단계의 run 은 같은 이름의 승인 파라미터를 따로 가진다."""
    rec = yaml.safe_load((REC / "recipe.yaml").read_text(encoding="utf-8"))
    stages = rec["stages"]
    items = stages.items() if isinstance(stages, dict) else [(st.get("id"), st) for st in stages]
    runs: list[dict] = []
    for _name, st in items:
        if st.get("tool") == "ingest":
            runs += st.get("runs", [])
    assert runs, "ingest 단계를 찾지 못함"
    return runs


def _sources() -> dict:
    return tomllib.loads((REC / "sources.toml").read_text(encoding="utf-8"))


# ═══════════════════ T22 — shim ═══════════════════
@pytest.fixture(scope="module")
def world(tmp_path_factory):
    base = tmp_path_factory.mktemp("t22")
    corpus = base / "corpus"
    V.MK.build(corpus, KEY, locations=G.sources_toml()[KEY]["location"])
    rec = V3.copy_recipe(base / "recipe")
    (rec / "config.local.yaml").write_text("", encoding="utf-8")
    return {"base": base, "corpus": corpus, "rec": rec, "out": base / "out"}


def _shim(w, *extra: str, out: Path | None = None):
    args = [
        "register",
        "--recipe",
        str(w["rec"]),
        "--corpus-dir",
        str(w["corpus"]),
        "--out",
        str(out or w["out"]),
        "--source",
        KEY,
        *extra,
    ]
    return G.run_cli(args, cwd=w["base"])


def _status_errors(out: Path) -> set[str]:
    return X.failure_errors(out, KEY)


def test_t22_shim_without_sample_and_with_null_config_is_refused(world):
    r = _shim(world)
    msg = r.stdout + r.stderr
    print("shim 전체(승인 null) →", r.returncode, _status_errors(world["out"]))
    assert r.returncode == 2, msg[-1200:]
    assert "full_run_not_approved" in _status_errors(world["out"])
    assert "Traceback" not in msg
    assert G.find_artifacts(world["out"]) == {}, "거부했는데 산출물이 생김"


def test_t22_shim_precheck_only_reports_the_same_item(world):
    r = _shim(world, "--precheck-only", out=world["base"] / "out_po")
    msg = r.stdout + r.stderr
    assert (
        r.returncode == 2 and "full_run_not_approved" in msg and "params.full_run_approved" in msg
    ), msg[-1500:]
    assert G.find_artifacts(world["base"] / "out_po") == {}


def test_t22_shim_sample_passes_then_config_local_value_unlocks_the_full_run(world):
    out = world["base"] / "out_ok"
    r = _shim(world, "--sample", "files:1,rows:2", out=out)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    rid = X.full_raw_id(out, KEY) or next(d.name for d in X.artifact_dirs(out, KEY))
    # 값이 없으면 같은 out 의 전체 실행도 거부(표본이 있어도 사람의 값이 필요)
    assert _shim(world, out=out).returncode == 2
    (world["rec"] / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    {KEY}: D2-0254@{rid}\n", encoding="utf-8"
    )
    po = _shim(world, "--precheck-only", out=out)
    assert po.returncode == 0, (po.stdout + po.stderr)[-1500:]
    full = _shim(world, out=out)
    assert full.returncode == 0, (full.stdout + full.stderr)[-1800:]
    assert X.full_raw_id(out, KEY), "전체 실행 산출물이 없음"
    # 배포 config.yaml 은 null 그대로(사본의 local 만 값을 가짐)
    cfg = read_base_config(
        world["rec"]
    )  # 설정을 나눈 뒤(config.yaml ⊕ config/*.yaml, ingest.md §22.1)에도 합친 값으로
    assert cfg["sources"]["full_run_approval"][KEY] is None


def test_t22_shim_wrong_value_in_config_local_is_refused(world):
    out = world["base"] / "out_wrong"
    (world["rec"] / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    {KEY}: D2-0254@000000000000\n", encoding="utf-8"
    )
    r = _shim(world, out=out)
    assert r.returncode == 2 and "full_run_not_approved" in _status_errors(out), (
        r.stdout + r.stderr
    )[-800:]
    (world["rec"] / "config.local.yaml").write_text("", encoding="utf-8")


# ── 선언 구조: 13 run 배선·배포 config null ──
def test_t22_recipe_wires_exactly_the_locked_adapters_runs():
    """잠금 어댑터의 정본은 tool.toml `[parameters].full_run_approval.adapters`(판 9 어댑터 여섯 + 판 14 의 json_records·register_files) — 그 어댑터를 쓰는 원천의 run 이 정확히 배선된다."""
    src = _sources()
    locked_adapters = set(
        tomllib.loads((G.TOOL / "tool.toml").read_text(encoding="utf-8"))["parameters"][
            "full_run_approval"
        ]["adapters"]
    )
    assert set(X.LOCKED_SOURCES) <= locked_adapters, "판 9 어댑터 여섯은 계속 잠김"
    runs = _recipe_runs()
    wired = {r["id"] for r in runs if APPROVAL_KEY in (r.get("params_from_config") or {})}
    want = {
        k for k, v in src.items() if isinstance(v, dict) and v.get("adapter") in locked_adapters
    }
    print("배선된 run:", len(wired), "잠금 어댑터 원천:", len(want))
    assert want and wired == want, f"빠짐 {sorted(want - wired)} · 넘침 {sorted(wired - want)}"
    assert {
        "hf_dolly15k",
        "hf_oasst2",
        "aihub_121_corpus",
        "aihub_books",
        "aihub_pes2o",
        "aihub_gutenberg",
    } <= wired
    assert not {"aihub_114", "aihub_rlhf"} & wired, (
        "register_files 는 raw 만 내는 값싼 등록이라 잠금 배선이 없다"
    )
    for r in runs:
        if r["id"] in wired:
            assert (
                r["params_from_config"][APPROVAL_KEY] == f"sources.full_run_approval.{r['id']}"
            ), r["id"]


def test_t22_deploy_config_has_a_null_approval_for_each_of_the_13():
    cfg = read_base_config(REC)
    ap = cfg["sources"]["full_run_approval"]
    want = {r["id"] for r in _recipe_runs() if APPROVAL_KEY in (r.get("params_from_config") or {})}
    assert set(ap) == want, sorted(set(ap) ^ want)
    assert all(v is None for v in ap.values()), {k: v for k, v in ap.items() if v is not None}


# ═══════════════════ T23 — spine ═══════════════════
def test_t23_tool_toml_loads_with_approval_param_inside_parameters_and_cache_ignore():
    from pmodel_core import spec

    decl = spec.load_tool(G.TOOL / "tool.toml")
    assert list(decl.problems) == [], decl.problems
    assert decl.approval_param == APPROVAL_KEY
    doc = tomllib.loads((G.TOOL / "tool.toml").read_text(encoding="utf-8"))
    assert APPROVAL_KEY in doc["parameters"] and APPROVAL_KEY in doc["tool"]["cache_ignore"]


@pytest.fixture(scope="module")
def spine_repo(tmp_path_factory) -> Path:
    """이 기계의 승인 값(recipes/police/config.local.yaml — 사람이 적은 값)에 시험이 기대지 않도록, 도구·레시피(config.local.yaml 뺀 것)를 임시 저장소 루트에 복사해 거기서 spine 을 돈다."""
    root = tmp_path_factory.mktemp("spine_repo")
    shutil.copytree(
        ROOT / "recipes/police",
        root / "recipes/police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(
        ROOT / "tools",
        root / "tools",
        ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc"),
    )
    (root / "pmodel.toml").write_text(
        'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "out"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    return root


def _pmodel(repo: Path, *args: str, timeout: int = 180, pythonpath: str | None = None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    env["PMODEL_CONFIG"] = str(repo / "pmodel.toml")
    if pythonpath:
        env["PYTHONPATH"] = os.pathsep.join(
            [pythonpath, *filter(None, [os.environ.get("PYTHONPATH")])]
        )
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args, "--json"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    try:
        doc = json.loads(p.stdout)
    except ValueError:
        doc = {}
    return p.returncode, doc, p.stdout + p.stderr


def _codes(doc: dict) -> list[str]:
    return [x.get("code") for x in doc.get("problems") or []]


def test_t23_spine_awaits_approval_for_wired_run_and_does_not_launch_the_tool(spine_repo):
    rc, doc, txt = _pmodel(spine_repo, "run", "register", "--run", KEY)
    print("spine 승인 대기 →", rc, _codes(doc))
    assert rc == 1 and _codes(doc)[:1] == ["human_input_needed"], txt[-1200:]
    assert "전체 실행 승인 값이 비었음" in json.dumps(doc, ensure_ascii=False)
    assert "sources.full_run_approval." + KEY in json.dumps(doc, ensure_ascii=False), (
        "고칠 자리(config 키)가 없음"
    )
    assert not (spine_repo / "out" / "ingest").exists(), "승인 대기인데 도구가 돌았음"


def test_t23_spine_does_not_block_old_run_or_precheck_only(spine_repo):
    """짝(음성 대조): 승인 파라미터를 싣지 않은 옛 run 은 해당 없음 · 사전 점검(--precheck-only)은 막지 않음."""
    for args in (
        ("run", "register", "--run", "law", "--precheck-only"),
        ("run", "register", "--run", KEY, "--precheck-only"),
    ):
        rc, doc, txt = _pmodel(spine_repo, *args)
        print(args[3], "→", rc, _codes(doc))
        assert "human_input_needed" not in _codes(doc), txt[-800:]
        assert "recipe_invalid" not in _codes(doc), txt[-800:]


def test_t23_negative_approval_gap_check_off_launches_the_tool_instead_of_waiting_for_approval(
    spine_repo, tmp_path
):
    """음성 대조: spine runner 의 「승인 값이 비었음 → 도구를 띄우지 않음」 검사를 끄면(소스 사본에 변이) 승인 대기(human_input_needed)가 사라지고 도구가 떠서 도구 쪽 거부가 난다.
    (판 17 로 ingest 에 실행 규약이 생겨 옛 「규약 없음 검사와의 순서」 변이는 관찰할 수 없게 됨 — 같은 보호를 직접 끄는 변이로 바꿈)"""
    core = ROOT / "packages/pmodel-core/src"
    mut = tmp_path / "core_src"
    shutil.copytree(core, mut, ignore=shutil.ignore_patterns("__pycache__"))
    f = mut / "pmodel_core" / "runner.py"
    t = f.read_text(encoding="utf-8")
    old = "        if gap and not precheck_only:      # 사람 승인 값이 비었음"
    assert old in t, "runner 의 승인 대기 검사가 바뀜 — 변이를 새로 지어야 함"
    f.write_text(
        t.replace(
            old, "        if False and gap and not precheck_only:      # 사람 승인 값이 비었음", 1
        ),
        encoding="utf-8",
    )
    rc, doc, txt = _pmodel(spine_repo, "run", "register", "--run", KEY, pythonpath=str(mut))
    print("승인 검사를 끈 spine →", rc, _codes(doc))
    assert "human_input_needed" not in _codes(doc) and rc != 0, (
        "승인 검사를 꺼도 승인 대기가 그대로 — 시험이 그 검사를 보고 있지 않음: " + txt[-600:]
    )


# ── 언어 물려받기 선언 구조(§16.4): 색인 원천 = hf_aya 의 파일, 허용 목록은 hf_aya 의 값 한 곳 ──
def test_t22_smoltalk_language_index_points_at_aya_files_and_shares_the_aya_list():
    import fnmatch

    src = _sources()
    li = src["hf_smoltalk2_qwen3"]["language_index"]
    assert len(li["paths"]) == len(li["sha256"]) >= 1
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in li["sha256"])
    globs = src["hf_aya"]["location"]
    for pth in li["paths"]:
        assert any(fnmatch.fnmatch(pth, g) for g in globs), (
            f"{pth} 가 hf_aya 의 location {globs} 밖"
        )
    assert li["key_column"] == "inputs" and li["language_column"] == "language_code"
    assert li["subsets"] == ["aya_dataset_Qwen3_32B_think"]
    run = next(r for r in _recipe_runs() if r["id"] == "hf_smoltalk2_qwen3")
    assert run["params_from_config"]["languages_allowed"] == "sources.languages_allowed.hf_aya", (
        "허용 목록은 hf_aya 의 값 한 곳"
    )
