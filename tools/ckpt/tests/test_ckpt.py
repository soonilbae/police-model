# SPDX-License-Identifier: Apache-2.0
"""ckpt 단위 시험(구현자 몫의 최소 시험 — 계약·골든·음성 대조 전수는 test-engineer 의 *_te 시험).

빠른 묶음: workspace 환경(torch 없음)에서 선언 사본·판 대조·시작 전 검사의 파라미터 갈래.
slow 묶음: train-hf 인터프리터 하위 프로세스로 시험용 작은 토크나이저(HF 캐시 꼴 임시 디렉터리) → 두 산출물·재현성·음성 대조.
"""

from __future__ import annotations

import json
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as FX  # noqa: E402
from pmodel_ckpt import checks, toolspec  # noqa: E402
from pmodel_ckpt.runtime import ENGINE_PINS  # noqa: E402

ROOT = FX.ROOT


def test_toolspec_and_copies_match_declaration():
    assert toolspec.compare() == []
    assert toolspec.copies_diff() == []


def test_engine_pins_match_image_lock():
    lock = tomllib.loads((ROOT / "containers/train-hf/uv.lock").read_text(encoding="utf-8"))
    got = {p["name"]: p["version"] for p in lock["package"]}
    assert {k: got.get(k) for k in ENGINE_PINS} == ENGINE_PINS
    assert got.get("zstandard") == "0.25.0"  # 산출물 샤드 읽기(공통 §A2)


def _raw(**kw):
    return FX.ckpt_bundle(**kw)["params"]


def test_precheck_base_without_declaration_lists_missing_items(tmp_path):
    """판 2·3: kind = base 는 구현됨 — 등록부 선언(repo·revision·chat_template·thinking·released·license)이 비면 빈 항목을 모두 알리고 거부."""
    plan = checks.precheck(_raw(kind="base"), tmp_path / "out")
    assert ("model.declared_for_use", "model_declaration_missing") in {
        (f.item, f.error) for f in plan.failures
    }
    assert ("params.implemented", "param_value_not_implemented") not in {
        (f.item, f.error) for f in plan.failures
    }


def test_precheck_unknown_arch_is_arch_not_supported(tmp_path):
    raw = _raw()
    raw["model"] = {**raw["model"], "arch": "nope"}
    plan = checks.precheck(raw, tmp_path / "out")
    assert ("params.implemented", "arch_not_supported") in {
        (f.item, f.error) for f in plan.failures
    }


def test_precheck_revision_null_is_param_invalid(tmp_path):
    plan = checks.precheck(_raw(revision=None), tmp_path / "out")
    msgs = [f for f in plan.failures if f.error == "param_invalid"]
    assert msgs and "revision" in msgs[0].message


def test_precheck_unknown_key_is_param_invalid(tmp_path):
    raw = _raw()
    raw["model"] = {**raw["model"], "extra_key": 1}
    plan = checks.precheck(raw, tmp_path / "out")
    assert plan.failures[0].error == "param_invalid"


def test_precheck_without_engine_is_engine_missing(tmp_path):
    """CK-05 의 한쪽 — workspace 환경(torch 없음)에서 실행하면 engine_missing(시작 전에)."""
    import importlib.util  # noqa: PLC0415

    if importlib.util.find_spec("torch") is not None:
        pytest.skip("torch 가 있는 환경")
    plan = checks.precheck(_raw(), tmp_path / "out")
    assert plan.failures[0].error == "engine_missing"


# ── slow: train-hf 하위 프로세스 ──────────────────────────────────────────

needs_train_hf = pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="train-hf 인터프리터 없음")


def _run(tmp: Path, tag: str, cache: Path, **kw):
    out = tmp / tag / "output"
    run = tmp / tag / "runs" / "import"
    out.mkdir(parents=True, exist_ok=True)
    r = FX.run_tool(
        "ckpt", "import", FX.ckpt_bundle(**kw), out, run, env={"HF_HUB_CACHE": str(cache)}
    )
    return r, out, run


def _cids(out: Path) -> dict[str, str]:
    return {
        m.parent.parent.name: json.loads(m.read_text())["content_id"]
        for m in out.glob("ckpt/*/*/manifest.json")
    }


@pytest.mark.slow
@needs_train_hf
def test_import_two_roots_same_content_and_seed_changes_checkpoint_only(tmp_path):
    cache = FX.make_fake_hf_cache(tmp_path / "hf")
    r1, out1, run1 = _run(tmp_path, "a", cache)
    assert r1.returncode == 0, r1.stderr
    st = FX.status(run1)
    assert st["state"] == "completed" and st["cached"] == {"tokenizer": False, "checkpoint": False}
    r2, out2, _ = _run(tmp_path, "b", cache)
    assert r2.returncode == 0, r2.stderr
    assert _cids(out1) == _cids(out2) and len(_cids(out1)) == 2
    r3, out3, _ = _run(tmp_path, "c", cache, seed=1)
    c1, c3 = _cids(out1), _cids(out3)
    assert c1["tiny-tok"] == c3["tiny-tok"] and c1["tiny-init"] != c3["tiny-init"]
    # 같은 루트 다시 → 재사용
    r4 = FX.run_tool(
        "ckpt",
        "import",
        FX.ckpt_bundle(),
        out1,
        tmp_path / "a" / "runs" / "again",
        env={"HF_HUB_CACHE": str(cache)},
    )
    assert r4.returncode == 0 and FX.status(tmp_path / "a" / "runs" / "again")["cached"] == {
        "tokenizer": True,
        "checkpoint": True,
    }
    # tokenizer_line 이 셋에서 같음(manifest·audit·checkpoint.json)
    ck = next(out1.glob("ckpt/tiny-init/*/"))
    m = json.loads((ck / "manifest.json").read_text())
    assert (
        m["tokenizer_line"]
        == json.loads((ck / "tokenizer-audit.json").read_text())["line"]
        == json.loads((ck / "checkpoint.json").read_text())["tokenizer_line"]
    )
    assert set(m["rights"].values()) == {"allow"} and len(m["rights"]) == 10


@pytest.mark.slow
@needs_train_hf
def test_import_missing_cache_file_is_model_files_missing(tmp_path):
    cache = FX.make_fake_hf_cache(tmp_path / "hf")
    next(cache.rglob("tokenizer_config.json")).unlink()
    r, _, run = _run(tmp_path, "a", cache)
    assert r.returncode == 2 and FX.status(run)["error_type"] == "model_files_missing"


@pytest.mark.slow
@needs_train_hf
def test_postcheck_negative_controls(tmp_path):
    cache = FX.make_fake_hf_cache(tmp_path / "hf")
    r, out, _ = _run(tmp_path, "a", cache)
    assert r.returncode == 0, r.stderr
    tok = next(out.glob("ckpt/tiny-tok/*/"))
    bad = tmp_path / "bad" / "ckpt" / "tiny-tok" / tok.name
    shutil.copytree(tok, bad)
    audit = json.loads((bad / "tokenizer-audit.json").read_text())
    audit["line"] = "sha256:" + "0" * 64
    (bad / "tokenizer-audit.json").write_text(json.dumps(audit))
    import subprocess  # noqa: PLC0415

    def postcheck(d: Path) -> str:
        p = subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_ckpt", "postcheck", str(d)],
            capture_output=True,
            text=True,
            env={"PYTHONPATH": str(ROOT / "tools/ckpt/src"), "PATH": "/usr/bin:/bin"},
            check=False,
        )
        return p.stdout

    assert "통과" in postcheck(tok)
    assert "tokenizer.line_recomputes" in postcheck(bad)
    (bad / "tokenizer-audit.json").write_text(
        json.dumps(
            {**audit, "line": json.loads((tok / "tokenizer-audit.json").read_text())["line"]}
        )
    )
    (bad / "tokenizer" / "LICENSE").unlink()
    assert "ckpt.license_present" in postcheck(bad)
