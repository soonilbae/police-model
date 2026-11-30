"""eval §34.5 탐침 호환 계약. 골든은 병합 전 합성 산출에서 측정한다."""

import hashlib
import json
import sys
import tomllib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS
import probe_support as PS
from pmodel_eval import checks


def test_probe_compat_declaration():
    spec = tomllib.loads((HERE.parent / "tool.toml").read_text())
    assert spec["tool"]["contract_version"] == spec["compat"]["compatible_from"] == 1
    assert {"evaluate", "forms", "formcheck", "watchsuite", "trainblock", "probe"} <= set(
        spec["compat"]["commands"]
    )


@pytest.fixture(params=["base", "chat"])
def artifact(tmp_path, request):
    mode = request.param
    out = tmp_path / "out"
    declaration = GS.DECL_BASE if mode == "base" else GS.DECL_OFF_KWARG
    model = GS.make_model(out, name=mode, decl=declaration)
    params = PS.probe_params(out, model, PS.make_benches(out), PS.make_dev(out))
    result, path = PS.run_probe(tmp_path, out, params, "contract")
    assert result.returncode == 0, result.stderr
    return mode, path


def fingerprint(path):
    manifest = json.loads((path / "manifest.json").read_bytes())
    measure = json.loads((path / "measures.json").read_bytes())["eval.probe"]
    files = {
        file.relative_to(path).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in path.rglob("*")
        if file.is_file() and file.relative_to(path).parts[0] not in {"manifest.json", "measures.json", "logs"}
    }
    record = [manifest["content_id"], files, measure]
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


GOLDEN = {"base": "c34baf9ccc26cb2a9112b46b7a997254db11d03e3c812d85fcf92ebea6f29cda", "chat": "7cd6a4f5cb479bcf6ed57c52f1b1da4ea377be7603261455b398431d051884aa"}


def test_probe_golden(artifact):
    mode, path = artifact
    assert fingerprint(path) == GOLDEN[mode]
    with (path / "probe.json").open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(AssertionError):
        assert fingerprint(path) == GOLDEN[mode]


def test_probe_postcheck(artifact, monkeypatch):
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    _, path = artifact
    assert checks.postcheck(path) == []
    measure_path = path / "measures.json"
    data = json.loads(measure_path.read_bytes())
    data["eval.probe"]["baseline"]["by_bench"]["haerae"]["questions"] += 1
    measure_path.write_text(json.dumps(data))
    def assert_recomputed():
        problems = checks.postcheck(path)
        assert any(problem.startswith("eval.probe_recompute:") for problem in problems), problems

    assert_recomputed()
    monkeypatch.setattr(checks, "postcheck", lambda path: [])
    with pytest.raises(AssertionError):
        assert_recomputed()
