# SPDX-License-Identifier: Apache-2.0
"""respgen §31의 지역 문맥 상한을 합성 입력과 독립 기대값으로 검사한다."""

import hashlib
import json
import shutil
from pathlib import Path

import yaml

import pytest
import respgen_fx
import self_fx
from pmodel_respgen import checks

KEY = "engine_max_model_len"
WORLDS = {"selfrw": self_fx.srw_world, "selfgen": self_fx.sg_world, "rewrite": respgen_fx.world}


@pytest.mark.parametrize(
    ("command", "overrides", "expected"),
    [
        ("selfrw", {KEY: 5120}, None),
        ("selfrw", {KEY: 5119}, ("params.schema", "param_invalid")),
        ("selfgen", {KEY: 1025}, None),
        ("selfgen", {KEY: 1024}, ("params.schema", "param_invalid")),
        ("selfrw", {KEY: 5120, "engine": "openai_http"}, ("params.schema", "param_invalid")),
        ("selfrw", {KEY: 1, "seq_len": None}, ("params.values_present", "param_value_missing")),
        ("rewrite", {KEY: 8192}, ("params.command_fit",)),
    ],
)
def test_precheck_boundary(tmp_path, command, overrides, expected):
    out = tmp_path / "out"
    params = WORLDS[command](out)
    code, _, log = self_fx.run(
        command, params | overrides, out, tmp_path / "run", extra=("--precheck-only",)
    )
    assert code == (2 if expected else 0), log
    for token in expected or ():
        assert token in log, log
    if overrides.get("seq_len", 1) is None:
        assert "params.schema" not in log, log


def execute(root, command, overrides):
    out = root / "out"
    records = self_fx.many_mixed(3) if command == "selfrw" else self_fx.general_records(2)
    params = WORLDS[command](out, records=records)
    code, status, log = self_fx.run(
        command,
        params | overrides,
        out,
        root / "run",
        env=self_fx.faults_env(extra={"*max_model_len": 32768}) if overrides.get(KEY) else {},
    )
    assert code == 0, log
    report = "srw_report" if command == "selfrw" else "sg_report"
    return out / status[command], out / status[report]


@pytest.mark.parametrize("command", ["selfrw", "selfgen"])
def test_null_preserves_bytes(tmp_path, command):
    snapshots = []
    for name, overrides in [("생략", {}), ("명시", {KEY: None})]:
        records, report = execute(tmp_path / name, command, overrides)
        snapshots.append(
            (
                [
                    hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted((records / "records").glob("*.zst"))
                ],
                hashlib.sha256((report / "report.json").read_bytes()).hexdigest(),
                [
                    json.loads((a / "manifest.json").read_text())["content_id"]
                    for a in (records, report)
                ],
            )
        )
    assert snapshots[0][0]
    assert snapshots[0] == snapshots[1]
    assert snapshots[0][2] == GOLDEN[command]


# 51b9418에서 execute로 만든 기록과 보고의 내용 식별자.
GOLDEN = {
    "selfrw": [
        "merkle:sha256:4ae54735b5abf7cd4479b5ab53be94c881afd50f4d48bd2fdddaa695b2659514",
        "merkle:sha256:2e869f6faea5ec943a709982e5febd47f3b492ced7c82811bfd144d26dfc034d",
    ],
    "selfgen": [
        "merkle:sha256:84c57fed33ce10d654ea1b268a63498cacd08af4afa9e97250042e08792d6ee1",
        "merkle:sha256:7831b9accc5e3bacab88553140c6f065362b6bdd6b0a8ac9c9c0fcf85cdb9a8e",
    ],
}


def test_context_report_recount(tmp_path, monkeypatch):
    params = {"seq_len": 64, "max_new": 64}
    _, normal = execute(tmp_path / "기본", "selfrw", params)
    _, capped = execute(tmp_path / "제한", "selfrw", params | {KEY: 128})

    def counts(path):
        return json.loads((path / "report.json").read_text())["counts"]["kept_original"]

    assert counts(normal)["prompt_too_long"] == 0
    assert counts(capped)["prompt_too_long"] > 0
    out = tmp_path / "제한" / "out"
    assert checks.postcheck(capped, out) == []
    forged = tmp_path / "_tmp-forged"
    shutil.copytree(capped, forged)
    (forged / "manifest.json").unlink()
    path = forged / "report.json"
    data = json.loads(path.read_text())
    reasons = data["counts"]["kept_original"]
    reasons["empty"] = reasons["empty"] + reasons["prompt_too_long"]
    reasons["prompt_too_long"] = 0
    path.write_text(json.dumps(data))

    def require_recount():
        assert "report.ledger_matches_records" in {f.item for f in checks.postcheck(forged, out)}

    require_recount()
    real = checks.postcheck
    monkeypatch.setattr(
        checks,
        "postcheck",
        lambda *a: [f for f in real(*a) if f.item != "report.ledger_matches_records"],
    )
    with pytest.raises(AssertionError):
        require_recount()


def test_local_teacher_wiring():
    root = Path(__file__).resolve().parents[3] / "recipes/police"
    config = yaml.safe_load((root / "config/sft.yaml").read_text())
    # 2026-12-04 R-srjr 고침(이유): 잎 값은 RG-ctx 뒤 조율자 회차가 32768 → 16384(D2-0962 — KV 적재 실패) → 10240(D2-0964)으로 내림 —
    # 기계 값(사람 값 아님)이라 시험이 config 를 따름. 하한(seq_len 8192 + max_new 1024 = 9216 이상)은 시작 전 검사 ctx_findings 가 지킴
    assert config["sft"]["selfrw"]["teacher_max_model_len"] == 10240
    stages = yaml.safe_load((root / "recipe.yaml").read_text())["stages"]
    consumers = []
    for name, stage in stages.items():
        if stage.get("tool") != "respgen":
            continue
        for run in stage.get("runs", []):
            assert KEY not in run.get("params", {})
            mapping = run.get("params_from_config", {})
            if KEY in mapping:
                consumers.append((name, run["id"], mapping[KEY]))
    # 2026-12-04 R-srjr 고침(이유): 배선 회차 D2-0989 가 같은 잎을 읽는 run pick5_full31b(mode rejection_rewrite — 같은 31B 교사)를 더함(respgen.md §32.8)
    assert consumers == [
        ("respgen_selfrw_gemma", "pick5_rej31b", "sft.selfrw.teacher_max_model_len"),
        ("respgen_selfrw_gemma", "pick5_full31b", "sft.selfrw.teacher_max_model_len"),
        ("respgen_selfrw_gemma", "pick5_think31b", "sft.selfrw.teacher_max_model_len"),  # 2026-12-04 D2-1006 설계자 배선(교사 생각 켬)
        ("respgen_selfrw_gemma", "pick5_think31b_split", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-thsplit 의도된 배선(생각 켬 재비교)
        ("qgen_cpt_pilot", "pilot", "sft.selfrw.teacher_max_model_len"),  # 2026-12-04 D2-1092 의도된 배선(qgen 31B 생성기)
        ("qgen_cpt_confirm", "confirm", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-crit-wire 의도된 배선(확인 회차 31B 생성기)
        ("qgen_bench_serve", "s0_1", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s0_2", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s1_1", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s1_2", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s2a_1", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s2a_2", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s2_1", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_bench_serve", "s2_2", "sft.selfrw.teacher_max_model_len"),  # 2026-12-05 R-qg-serve 의도된 배선(서빙 벤치)
        ("qgen_cpt_qty", "qty", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 QG-wire3 의도된 배선(1:1 소표본 — 문맥 16,384 새 잎 · respgen.md §35.37 ③)
        ("qgen_bench_serve2", "q2", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1300 의도된 배선(2차 서빙 벤치 — 생산 잎 그대로 · 조율자 진단 단계)
        ("qgen_bench_serve2", "q3", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1300 의도된 배선(2차 서빙 벤치 — 생산 잎 그대로 · 조율자 진단 단계)
        ("qgen_bench_serve2", "q4", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1300 의도된 배선(2차 서빙 벤치 — 생산 잎 그대로 · 조율자 진단 단계)
        ("qgen_bench_serve2", "q5", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1300 의도된 배선(2차 서빙 벤치 — 생산 잎 그대로 · 조율자 진단 단계)
        ("qgen_mass_w1", "s000", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s001", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s002", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s003", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s004", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s005", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s006", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s007", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s008", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s009", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s010", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
        ("qgen_mass_w1", "s011", "qa.gen.qty.engine_max_model_len"),  # 2026-12-05 D2-1308 의도된 배선(파동 1 생산 샤드 — 확인한 생산 잎 그대로 · respgen.md §35.39)
    ]


def test_selfgen_prompt_budget(tmp_path):
    records, _ = execute(tmp_path / "기본", "selfgen", {})
    limited, _ = execute(tmp_path / "제한", "selfgen", {KEY: 1025})
    from pmodel_respgen import _frame

    assert list(_frame.iter_shards(records / "records"))
    assert list(_frame.iter_shards(limited / "records")) == []


def test_vllm_context_arguments():
    from pmodel_respgen.engines import vllm

    assert vllm.ctx_kwargs({}) == {}
    assert vllm.ctx_kwargs({"max_model_len": 32768}) == {"max_model_len": 32768}
