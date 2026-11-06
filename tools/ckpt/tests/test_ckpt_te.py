# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""ckpt 수용 시험 CK-01~05(docs/tools/ckpt.md §8) — test-engineer. 시험용 작은 토크나이저 tests/vslice/fixtures/tiny-tokenizer
(생성 스크립트 make_tokenizer.py)를 HF 캐시 꼴 임시 디렉터리에 두고 train-hf 인터프리터로 돌린다(CPU — GPU 를 쓰지 않음)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
pytestmark = pytest.mark.slow
OUTS = {"checkpoint": V.NAMES["checkpoint"], "tokenizer": V.NAMES["tokenizer"]}


def _run(
    root: Path, model: dict | None = None, *, outputs=None, run_id="te", python=None, files=None
):
    V.require("ckpt")
    out = root / "output"
    out.mkdir(parents=True, exist_ok=True)
    V.make_hf_cache(root, files)
    return V.run_tool(
        "ckpt",
        "import",
        {"model": model or json.loads(json.dumps(V.TINY_MODEL))},
        out=out,
        outputs=outputs or OUTS,
        run_id=run_id,
        python=python,
    )


@pytest.fixture(scope="module")
def first(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("ck"))


def test_ck_01_two_artifacts_and_line(first, tmp_path) -> None:
    """CK-01: 두 산출물, tokenizer_line 이 셋(manifest·audit·checkpoint.json)에서 같고 계약 식으로 다시 계산됨."""
    tok, ck = first.need("tokenizer"), first.need("checkpoint")
    audit = V.read_json(tok / "tokenizer-audit.json")
    cj = V.read_json(ck / "checkpoint.json")
    line = V.manifest(tok)["tokenizer_line"]
    assert line == audit["line"] == cj["tokenizer_line"] == V.manifest(ck)["tokenizer_line"]
    assert V.read_json(ck / "tokenizer-audit.json") == audit
    assert audit["semantics_sha256"] in V.semantics_candidates(
        tok / "tokenizer" / "tokenizer.json"
    ), "semantics_sha256 이 계약 식과 다름"
    assert V.tokenizer_line_recompute(audit) == line, (
        "line 이 계약 식(ckpt.md §3 ②)으로 다시 계산되지 않음"
    )
    assert audit["eos_id"] == 0 and audit["special_token_ids"] == {"<|endoftext|>": 0, "<|pad|>": 1}
    assert audit["vocab_size"] == 1024 and audit["source"]["revision"] == V.TOKENIZER_REV
    for f in ("tokenizer.json", "tokenizer_config.json", "LICENSE"):
        assert (
            V.file_sha(tok / "tokenizer" / f)
            == V.file_sha(V.TOKENIZER_FIXTURE / f)
            == audit["source"]["files"][f]
        ), f
    texts = [p["text"] for p in audit["probes"]]
    assert any(any("가" <= c <= "힣" for c in t) for t in texts) and any(
        ord(c) > 0xFFFF for t in texts for c in t
    )
    assert (
        cj["format"] == "hf"
        and cj["arch"] == "qwen3"
        and cj["model_family"] == "tiny-random"
        and cj["dtype"] == "bf16"
    )
    assert (
        cj["init"] == {"mode": "random", "seed": 0} and cj["step"] == 0 and cj["tokens_seen"] == 0
    )
    cfg = V.read_json(ck / "model" / "config.json")
    assert (
        cfg["vocab_size"] == 1024
        and cfg["hidden_size"] == 32
        and cfg["num_hidden_layers"] == 1
        and cfg["tie_word_embeddings"] is True
    )
    assert cfg["eos_token_id"] == 0
    for d in (tok, ck):
        m = V.manifest(d)
        assert (
            all(v == "allow" for v in m["rights"].values()) and m["provenance_class"] == "derived"
        )
        assert V.no_abs_paths(d) == [], V.no_abs_paths(d)
        assert V.run_postcheck("ckpt", d, out=first.out).rc == 0
    assert (
        V.parents_by_role(ck) == {"tokenizer": [V.manifest(tok)["content_id"]]}
        and V.manifest(tok)["parents"] == []
    )

    # 음성 대조: audit 의 line 을 바꾼 산출물 → tokenizer.line_recomputes
    def tamper(p: Path) -> None:
        a = V.read_json(p / "tokenizer-audit.json")
        a["line"] = "sha256:" + "0" * 64
        (p / "tokenizer-audit.json").write_text(
            json.dumps(a, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )

    bad = V.recommit(
        tok, tamper, out=tmp_path / "neg" / "output", name="tiny-tokenizer-badline"
    )  # 별도 출력 루트
    r = V.run_postcheck("ckpt", bad, out=tmp_path / "neg" / "output")
    print("음성 대조(audit line 바꿈):", r.rc, r.says("tokenizer.line_recomputes"))
    assert r.rc != 0 and r.says("tokenizer.line_recomputes"), r.brief()


def test_ck_02_deterministic_and_seed(first, tmp_path) -> None:
    """CK-02: 같은 등록부 두 번(다른 루트) → 두 산출물 content_id 같음, init_seed 를 바꾸면 checkpoint 만 달라짐."""
    again = _run(tmp_path / "again")
    for role in ("tokenizer", "checkpoint"):
        assert (
            V.manifest(again.need(role))["content_id"] == V.manifest(first.need(role))["content_id"]
        ), role
    m = json.loads(json.dumps(V.TINY_MODEL))
    m["init_seed"] = 1
    s1 = _run(tmp_path / "seed1", m)
    assert (
        V.manifest(s1.need("tokenizer"))["content_id"]
        == V.manifest(first.need("tokenizer"))["content_id"]
    )
    assert V.weights_sha(s1.need("checkpoint")) != V.weights_sha(first.need("checkpoint"))
    # D2-0189 ①: tokenizer 산출물의 resolved_config 본문 params 는 model.tokenizer 만, 머리 re-run 줄은 checkpoint 산출물로 안내
    tok = first.need("tokenizer")
    body = V.mf.read_resolved_config(tok / V.mf.RESOLVED_CONFIG_NAME)["body"]
    assert set(body["params"]) <= {"model", "log_level"} and set(body["params"]["model"]) == {
        "tokenizer"
    }, body["params"]
    ck_body = V.mf.read_resolved_config(first.need("checkpoint") / V.mf.RESOLVED_CONFIG_NAME)[
        "body"
    ]
    assert ck_body["params"]["model"]["init_seed"] == 0
    # 머리 re-run 줄은 manifest.py 가 본문에서 렌더(바이트 불변) — 「checkpoint 산출물로 다시」 안내는 실행 문맥(logs/run_context.json re_run)에
    rc = V.read_json(tok / "logs" / "run_context.json")["re_run"]
    print("tokenizer re_run:", rc)
    assert "checkpoint" in rc, rc


def test_ck_03_kind_and_revision(tmp_path) -> None:
    """CK-03(판 2·3 갱신): kind = base 는 구현됨 — 선언·영수증 없이 열면 model_declaration_missing, tokenizer.revision = null → param_invalid(둘 다 끝 코드 2, manifest 없음)."""
    m = json.loads(json.dumps(V.TINY_MODEL))
    m["kind"] = "base"
    r = _run(tmp_path / "base", m)
    assert r.rc == 2 and "model_declaration_missing" in r.failure_errors(), r.brief()
    m = json.loads(json.dumps(V.TINY_MODEL))
    m["tokenizer"]["revision"] = None
    r2 = _run(tmp_path / "norev", m)
    assert r2.rc == 2 and "param_invalid" in r2.failure_errors(), r2.brief()
    assert r.art_dir("checkpoint") is None and r2.art_dir("checkpoint") is None


def test_ck_04_files_missing_no_network(tmp_path) -> None:
    """CK-04: 캐시에 tokenizer.json 이 없음 → model_files_missing, 네트워크 접근 시도 없음(netblock 기록 0)."""
    root = tmp_path / "miss"
    r = _run(root, files=("tokenizer_config.json", "LICENSE"))
    assert r.rc == 2 and "model_files_missing" in r.failure_errors(), r.brief()
    log = root / "netblock.log"
    assert not log.exists() or log.read_text(encoding="utf-8").strip() == "", log.read_text(
        encoding="utf-8"
    )


def test_ck_05_workspace_import_and_engine_missing(tmp_path) -> None:
    """CK-05: workspace 환경(torch 없음)에서 cli·checks·params import 가 되고, 엔진 없이 실행 → engine_missing."""
    V.require("ckpt")
    env = {**os.environ, "PYTHONPATH": str(REPO / "tools" / "ckpt" / "src")}
    p = subprocess.run(
        [
            str(V.PY_WS),
            "-c",
            "import pmodel_ckpt.cli, pmodel_ckpt.checks, pmodel_ckpt.params, importlib.util, sys; "
            "sys.exit(0 if importlib.util.find_spec('torch') is None else 3)",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    r = _run(tmp_path / "ws", python=V.PY_WS)
    assert r.rc == 2 and "engine_missing" in r.failure_errors(), r.brief()
