"""mix §46.10·§48의 명령 경계와 원천 간 판결 확인을 합성 입력으로 검증한다."""

import json
import os
import shutil
import subprocess
import sys

import pytest
import rel_fixture as RF
from pmodel_mix import blendmix
from pmodel_mix.shards import read_jsonl_zst


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    # 순서대로 양쪽 확인, 사건번호만, 날짜만, 일련번호만, 날짜 충돌, 부분 교집합.
    cases = [
        ("2031도21·22(병합)", "2031도22", 20310101, "2031년 1월 1일"),
        ("2031도31", "2031도30,31", None, None),
        (None, None, 20310101, "2031/1/1"),
        (None, None, None, None),
        ("2031도51,52", "2031도52", 20310101, "2031/1/2"),
        ("2031도61,62", "2031도62,63", None, None),
    ]
    keepers, candidates = [], []
    for i, (left, right, day, other_day) in enumerate(cases):
        keepers.append((7000 + i, left, day, "합성법원", "형사", False))
        candidates.append((i, str(7000 + i), right, other_day, "합성법원", "형사", "시험"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(RF, "KEEPERS", keepers)
        patch.setattr(RF, "DELS", candidates)
        return RF.World(tmp_path_factory.mktemp("판결"))


def parameters(world):
    views = RF.rel_views(relevance=RF.RELEVANCE, xdup=RF.XDUP)
    return RF.rel_params(world, views)


def invoke(world, directory, params, command="blend-relevance"):
    request = directory / "params.json"
    request.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"binidx": "mx-rel2"},
                "stage": "blend_main",
                "run_id": "mx-rel2",
            }
        )
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_mix",
            command,
            "--params",
            str(request),
            "--out",
            str(world.out),
            "--run-dir",
            str(directory),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(RF.BF.X.MIX_SRC), os.environ.get("PYTHONPATH", "")]),
        },
    )
    for name in ("status.json", "precheck.json"):
        if (directory / name).exists():
            return result.returncode, json.loads((directory / name).read_bytes())
    pytest.fail(result.stderr)


@pytest.fixture(scope="module")
def product(world, tmp_path_factory):
    rc, status = invoke(world, tmp_path_factory.mktemp("실행"), parameters(world))
    assert rc == 0, status
    return world.out / status["binidx"]


def test_join_golden(product):
    report = json.loads((product / "measures.json").read_bytes())["mix.cross_dup"]
    assert report["case_rule"] == "case-set-1"
    source = report["sources"]["aihub_115"]
    assert source["confirmed"] == {
        "both": 1,
        "case_number_only": 1,
        "date_only": 1,
        "serial_only": 1,
    }
    assert source["case_set_inclusion"] == 2
    assert source["kept_mismatch"] == {"case_number": 1, "date": 1, "date_unread": 0}
    assert {
        r["doc_id"]
        for r in read_jsonl_zst(product / "docs.jsonl.zst")
        if r["source"] == "aihub_115"
    } == {"aihub_115:0004", "aihub_115:0005"}


def test_recount_same_total(world, product, tmp_path):
    assert blendmix.postcheck(product, out=world.out) == []
    altered = shutil.copytree(product, tmp_path / "사본")
    path = altered / "measures.json"
    measures = json.loads(path.read_bytes())
    counts = measures["mix.cross_dup"]["sources"]["aihub_115"]["confirmed"]
    counts["serial_only"] += 1
    counts["both"] -= 1
    path.write_text(json.dumps(measures))
    assert "mix.cross_dup_recount" in dict(blendmix.postcheck(altered, out=world.out))


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("epochs_max", "param_invalid"),
        ("epochs_group", "param_invalid"),
        ("relevance", "config_value_mismatch"),  # 조율자 2026-12-03: blend 에 relevance 를 주면 설정 읽기 검사(§46.10 ①)가 먼저 걸려 config_value_mismatch — 계약이 오류 종류를 안 정함, 설계자 확정 안건(D2-0966)
        ("missing_both", "param_invalid"),
        ("unknown_leaf", "config_key_unread"),
        ("doc_sample_share", "config_value_mismatch"),
    ],
)
def test_precheck(world, tmp_path, fault, code):
    params = parameters(world)
    if fault.startswith("epochs_"):
        params[fault] = {}
    elif fault in ("relevance", "missing_both"):
        del params["relevance"]
        if fault == "missing_both":
            del params["cfg_cpt"]["relevance_pilot"]["relevance"]
    elif fault == "unknown_leaf":
        params["cfg_cpt"]["relevance_pilot"][fault] = 0
    else:
        params[fault] = 0.75
    rc, status = invoke(world, tmp_path, params)
    assert rc != 0
    assert status["error_type"] == code
    assert "binidx" not in status


def test_disabled_recount(world, product, tmp_path, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(blendmix, "postcheck", lambda *args, **kwargs: [])
        with pytest.raises(AssertionError, match="mix.cross_dup_recount"):
            test_recount_same_total(world, product, tmp_path)


@pytest.mark.parametrize(
    "field",
    [
        "relevance",
        "cross_source_judgments",
        "anneal_qa_share",
        "qa_form_group_caps",
    ],
)
def test_blend_rejects_pilot_fields(world, tmp_path, field):
    params = world.params()
    params[field] = {
        "relevance": RF.RELEVANCE,
        "cross_source_judgments": RF.XDUP,
        "anneal_qa_share": 0.25,
        "qa_form_group_caps": RF.GROUPS,
    }[field]
    rc, status = invoke(world, tmp_path, params, command="blend")
    assert rc != 0
    assert status["error_type"] == "param_invalid"
    assert "blend-relevance" in json.dumps(status, ensure_ascii=False)


def test_blend_bytes_ignore_pilot(tmp_path):
    snapshots = []
    for index, share in enumerate((0.25, 0.75)):
        directory = tmp_path / str(index)
        directory.mkdir()
        world = RF.BF.World(directory / "재료")
        params = world.params()
        params["cfg_cpt"]["relevance_pilot"] = {"doc_sample_share": share}
        rc, status = invoke(world, directory, params, command="blend")
        assert rc == 0, status
        artifact = world.out / status["binidx"]
        names = {"blend.json", "docs.jsonl.zst", "resolved_config.yaml"}
        for suffix in ("bin", "idx"):
            paths = list(artifact.rglob(f"*.{suffix}"))
            assert paths
            names.update(str(path.relative_to(artifact)) for path in paths)
        snapshots.append({name: (artifact / name).read_bytes() for name in names})
    assert snapshots[0] == snapshots[1]
