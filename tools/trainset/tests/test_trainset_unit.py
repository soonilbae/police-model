# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭, 음성 대조 출력 증거
"""trainset 구현 회차 1 자기 시험(최소) — verifiers 명령·사후 검사·사본 동일성·생성물·새 검사 구현.

계약 수용 시험(TS-05·TS-11·TS-16 정식 판)·골든·음성 대조 묶음은 test-engineer 몫. 여기는 끝 조건을 스스로 확인하는 최소 묶음.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import pytest
from pmodel_trainset import bundle as B
from pmodel_trainset import checks as C
from pmodel_trainset import cli, toolspec
from pmodel_trainset import trainchecks as T
from pmodel_trainset._vendor import pmodel_verify as V

TOOL = Path(__file__).resolve().parents[1]
ROOT = TOOL.parents[1]
SRC = TOOL / "src" / "pmodel_trainset"


def _run(tmp: Path, name: str = "a", src: Path | None = None) -> tuple[int, Path, dict]:
    out, run = tmp / name / "out", tmp / name / "run"
    out.mkdir(parents=True)
    p = tmp / name / "p.json"
    p.write_text(json.dumps({"params": {}}), encoding="utf-8")
    env_src = str(src or TOOL / "src")
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys; sys.path.insert(0, {env_src!r}); "
            "from pmodel_trainset.cli import main; raise SystemExit(main())",
            "verifiers",
            "--params",
            str(p),
            "--out",
            str(out),
            "--run-dir",
            str(run),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=tmp,
    )
    st = json.loads((run / "status.json").read_text()) if (run / "status.json").is_file() else {}
    return r.returncode, out, st


@pytest.mark.parametrize(
    "rel",
    [
        "_frame.py",
        "prepview.py",
        "_vendor/manifest.py",
        "_vendor/keyindex.py",
        "_vendor/__init__.py",
    ],
)
def test_shared_modules_identical_with_derive(rel):
    assert (SRC / rel).read_bytes() == (ROOT / "tools/derive/src/pmodel_derive" / rel).read_bytes()


def test_toolspec_generated_and_copies_equal():
    assert toolspec.compare() == []
    assert toolspec.copies_diff() == []


def test_errors_seventeen():
    """판 1 의 16 + 판 2(cpt) 의 param_value_missing(꼴 목록이 비었음 — 계약 §19.9·§19.10) + 판 3(exam) 의 cue_imbalance(§22.11)."""
    errs = tomllib.loads((TOOL / "tool.toml").read_text(encoding="utf-8"))["errors"]
    assert len(errs) == 19  # TS-general 이 general_empty 를 더함
    assert {
        "source_not_allowed",
        "share_tag_unknown",
        "verifier_mismatch",
        "review_mismatch",
        "param_value_missing",
    } <= set(errs)


def test_enum_copies_match_types_toml():
    t = tomllib.loads(
        (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )
    assert {k: tuple(v) for k, v in t["types"]["sft_jsonl"]["enums"].items()} == dict(T.SFT_ENUMS)
    assert tuple(t["types"]["preference_jsonl"]["enums"]["pair_kind"]) == T.PAIR_KINDS


def test_verifiers_run_postcheck_determinism_and_cache(tmp_path):
    t0 = time.monotonic()
    rc, out, st = _run(tmp_path, "a")
    secs = time.monotonic() - t0
    assert rc == 0 and st["state"] == "completed", st
    d = out / st["bundle"]
    rc2, out2, st2 = _run(tmp_path, "b")
    m1 = json.loads((d / "manifest.json").read_text())
    m2 = json.loads((out2 / st2["bundle"] / "manifest.json").read_text())
    assert m1["content_id"] == m2["content_id"], "결정적 — 두 번 돌려 content_id 같음"
    assert C.postcheck(d, out=out) == []
    doc = json.loads((d / B.FILE).read_text())
    assert doc["verify_version"] == "vf-3"
    assert {v["ref"] for v in doc["verifiers"]} >= {
        "exact-1",
        "set-f1-1",
        "issue-1",
        "mrc-1",
        "mcq-1",
        "format-1",
        "qa-roundtrip-1",
        "qa-roundtrip-2",
    }
    print(f"verifiers 한 번 {secs:.2f}s")
    assert secs < 30, "smoke 예산(30초)"


def test_negative_control_vendored_byte_change_is_caught(tmp_path):
    """TS-11 음성 대조: 사본 한 바이트를 바꾸면 사후 검사(trainset.vendored_same)가 실패한다."""
    src = tmp_path / "src"
    shutil.copytree(TOOL / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_trainset/_vendor/pmodel_verify/norms.py"
    data = f.read_bytes()
    f.write_bytes(data.replace("답 없음".encode(), "답 없슴".encode(), 1))
    rc, _out, st = _run(tmp_path, "neg", src)
    print("사본 바이트 변경 →", rc, [x["item"] for x in st.get("failures", [])])
    assert rc != 0 and st["error_type"] == "postcheck_failed"
    assert any(x["item"] == "trainset.vendored_same" for x in st["failures"])


def test_negative_control_probe_tamper_is_caught(tmp_path):
    rc, out, st = _run(tmp_path, "a")
    d = out / st["bundle"]
    doc = json.loads((d / B.FILE).read_text())
    doc["probes"]["exact-1"]["by_kind"]["adversarial"]["pass"] -= 1
    found = T.probes_all_pass(doc)
    assert found, "통과율 1 미만을 잡아야 함"


@pytest.mark.parametrize("command", ["sheet"])
def test_unimplemented_commands_rejected_first(tmp_path, command):
    f = C.precheck(
        command, {"frame": "rule_table"}, tmp_path
    )  # 회차 5: rule_table 틀 구현 — 미구현이 아니라 입력 누락으로 거부
    assert f and not any(x.error == "param_value_not_implemented" for x in f)
    assert f[0].error == "param_invalid" and f[0].item == "params.schema"


def test_verifiers_rejects_other_command_keys(tmp_path):
    f = C.precheck("verifiers", {"tasks": ["mrc_span"]}, tmp_path)
    assert any(x.item == "params.schema" and "build" in x.message for x in f)


def test_new_record_checks_basic():
    rows = [
        {
            "id": "a",
            "messages": [{"role": "user", "content": "q"}],
            "meta": {
                "source_doc_id": "D1",
                "qa_ref": {"qa_id": "R1", "source": "s"},
                "reward": {
                    "verifier_ref": "exact-1",
                    "verifier_sha256": "0" * 64,
                    "family": "exact_match",
                    "expected": "형법 제250조",
                    "args": {"norm": "article"},
                },
            },
        },
    ]
    assert T.prompt_roles(rows) == []
    assert T.reward_fields(rows, ["exact_match", "set_f1"]) == []
    units = [
        {"doc_id": "D1", "item_key": "", "policy": "exclude_item", "kind": "doc"},
        {"doc_id": "R1", "item_key": "", "policy": "exclude_item", "kind": "record"},
    ]
    assert T.no_registered_docs(rows, units) and T.no_registered_records(rows, units)
    assert T.no_registered_docs(rows, units[1:]) == []
    assert T.gold_passes(rows, V.REGISTRY) == []
    bad = [
        dict(
            rows[0],
            messages=[{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}],
        )
    ]
    assert T.prompt_roles(bad)
    pair = {
        "id": "p",
        "prompt": [{"role": "user", "content": "q"}],
        "chosen": [{"role": "assistant", "content": "답 없음"}],
        "rejected": [{"role": "assistant", "content": "답  없음"}],
        "meta": {
            "pair": {
                "kind": "abstain_preferred",
                "chosen_from": "abstain-1",
                "rejected_from": "plausible_spans",
            }
        },
    }
    assert T.pair_roles([pair]) == [] and T.pair_enums([pair]) == []
    assert T.pair_distinct([pair]), "공백 접기 뒤 같으면 실패"


def test_cli_main_is_callable():
    assert callable(cli.main)
