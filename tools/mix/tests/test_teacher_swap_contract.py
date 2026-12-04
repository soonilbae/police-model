"""mix §50의 학생 대조와 §42.3의 산출 재검사를 합성 입력으로 확인한다."""

import hashlib
import json
import shutil
import subprocess

import pytest
import test_mix_ovl as fixture
from pmodel_mix import ovmix
from pmodel_mix.shards import iter_shards, write_sharded


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    return fixture.OvWorld(tmp_path_factory.mktemp("teacher-contract"))


def make_swap(world, mode, student, teacher, name):
    parents = [("student", student), ("mixed", world.picked)]
    if teacher is not None:
        parents.append(("model", teacher))
    measures = fixture.meas(world.swap)
    measures["respgen.selfrw.teacher"] = {
        "mode": mode,
        "name": "교사",
        "student": "학생",
        "samples": 1,
        "served": None,
    }
    return fixture.commit(
        world.w.out,
        tool="respgen",
        command="selfrw",
        type_="selfrw_jsonl",
        name=name,
        parents=parents,
        rows=list(iter_shards(world.swap / "records")),
        measures=measures,
    )


def run(world, swap, name, **kwargs):
    return fixture.run_cmd(
        world.w,
        world.w.root / "runs" / name,
        "sft-overlay",
        world.ov_params(swap=world.w.ref(swap)),
        name,
        **kwargs,
    )


@pytest.fixture(scope="module")
def ordinary(world):
    rc, status, err = run(world, world.swap, "ordinary")
    assert rc == 0, err
    return world.w.out / status["overlaid"]


@pytest.mark.parametrize("mode", ["local", "served"])
def test_teacher_records_and_exposure(world, ordinary, mode):
    teacher = world.model2 if mode == "local" else None
    swap = make_swap(world, mode, world.model, teacher, mode)
    rc, status, err = run(world, swap, "overlay-" + mode)
    assert rc == 0, (status, err)
    result = world.w.out / status["overlaid"]
    assert "teacher_model" not in fixture.meas(ordinary)["mix.overlay"]
    assert fixture.meas(result)["mix.overlay"]["teacher_model"] == {
        "mode": mode,
        "name": "교사",
        "student_name": "학생",
        "student_content_id": fixture.cid(world.model),
        "content_id": fixture.cid(teacher) if teacher else None,
    }

    def payload(root):
        shards = sorted((root / "records").glob("*.zst"))
        assert shards
        return {p.relative_to(root): p.read_bytes() for p in [*shards, root / "exposure.jsonl.zst"]}

    assert payload(result) == payload(ordinary)


def test_matching_teacher_cannot_hide_wrong_student(world):
    swap = make_swap(world, "local", world.model2, world.model, "wrong-student")
    rc, status, err = run(world, swap, "reject", precheck_only=True)
    assert rc == 2, err
    assert status["error_type"] == "input_invalid"
    failures = [f for f in status["failures"] if f["item"] == "inputs.rewriter_single"]
    assert failures
    message = json.dumps(failures, ensure_ascii=False)
    assert "swap(학생)" in message and "교사 응답 산출은 그 학생 모델로 대조" in message


def test_teacher_postcheck_reads_written_answer(world, tmp_path):
    swap = make_swap(world, "local", world.model, world.model2, "post-swap")
    rc, status, err = run(world, swap, "post-overlay")
    assert rc == 0, err
    result = shutil.copytree(world.w.out / status["overlaid"], tmp_path / "changed")
    assert not ovmix.postcheck(result, out=world.w.out)
    records = result / "records"
    rows = list(iter_shards(records))
    changed = next(r for r in rows if r["meta"].get("selfrw", {}).get("applied"))
    changed["messages"][-1]["content"] += " 변조"
    for shard in records.glob("*.zst"):
        shard.unlink()
    write_sharded(records, rows, 50_000)
    assert "mix.overlay_recount" in {n for n, _ in ovmix.postcheck(result, out=world.w.out)}


def test_studentless_golden(ordinary):
    """같은 합성 입력을 4ab049f로 실행해 얻은 기대값이다."""
    assert fixture.cid(ordinary) == (
        "merkle:sha256:46a3f95c89a50ab2c1aa7fcc8a34863ac26c1330ad182b34698e8ec02ea7da11"
    )
    expected = {
        "records/shard_000000.jsonl.zst": "22e0e9bc92cbae21cafe161c3a358407fa29fde2e21e69ce5bd835e5c182e8d4",
        "exposure.jsonl.zst": "e7f32f7e691468613d93c8282690320ab39310243cc403b0aaddf4faadfcee2f",
        "resolved_config.yaml": "ca6be7922f7b1e747757ae3661b9b8be91f96586f6bc98649c256bf0d8621506",
    }
    for name, digest in expected.items():
        assert hashlib.sha256((ordinary / name).read_bytes()).hexdigest() == digest
    measures = fixture.meas(ordinary)
    del measures["mix.wall_seconds"], measures["mix.peak_rss_mb"]
    # 판 15(mix.md §52.2 — 회차 MX-rsn, tool-builder 가 고침 · test-engineer 확인 요청): 풀이 몫 measure 가 더해짐(content_id 밖) — 빼면 4ab049f 값 그대로
    assert measures.pop("mix.overlay.rationale")["min_share"] is None
    encoded = json.dumps(measures, sort_keys=True).encode()
    assert (
        hashlib.sha256(encoded).hexdigest()
        == "4031e7525df15e4225ffecf3a579de301ab35cc054af692716f58c1e80e6dff6"
    )


def test_precheck_with_student_rule_disabled(world, monkeypatch):
    """같은 입력에서 학생 우선 규칙 하나만 끄면 시작 전에 거부한다."""
    swap = make_swap(world, "local", world.model, world.model2, "disable-rule")
    rc, _, err = run(world, swap, "rule-on", precheck_only=True)
    assert rc == 0, err
    original_run = subprocess.run
    bootstrap = """
import runpy
from pmodel_mix import ovmix
original = ovmix.swap_answer_model
def omit_student(manifest):
    parents = [p for p in manifest["parents"] if p["role"] != "student"]
    return original(dict(manifest, parents=parents))
ovmix.swap_answer_model = omit_student
runpy.run_module("pmodel_mix", run_name="__main__")
"""

    def run_without_rule(argv, **kwargs):
        assert argv[1:3] == ["-m", "pmodel_mix"]
        return original_run([argv[0], "-c", bootstrap, *argv[3:]], **kwargs)

    monkeypatch.setattr(subprocess, "run", run_without_rule)
    rc, status, err = run(world, swap, "rule-off", precheck_only=True)
    assert rc == 2, err
    assert status["error_type"] == "input_invalid"
    assert "inputs.rewriter_single" in fixture.items(status)
