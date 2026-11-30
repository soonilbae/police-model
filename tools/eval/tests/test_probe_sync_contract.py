# SPDX-License-Identifier: Apache-2.0
"""eval §34.5와 D2-0835의 호환 계약. 모든 입력은 합성한다."""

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
from pmodel_eval import checks, heldsrc_review
from pmodel_trainset import review

GOLD = {
    "base": {
        "resolved_config.yaml": "951c0baed350af46b392e5768ceab85f003ff392e5b0029756f856cf81f73f90",
        "probe.json": "22243faa915c7739fb3e042564097a46cc0fb80335d1a2c6c515875d33a5aa1a",
        "records/shard_000000.jsonl.zst": "d1540bd55ba97a68b39e61ef3c7f348eb6a790796b91a2c23a3d961bbbe88315",
        "eval.probe": "38cc0fbbb060db448ca6c7a9890c0dc7b7a9fda42a99ed4a27ddc0b8a28ca2b7",
        "content_id": "merkle:sha256:a01fd70c2036c926114f40715962d7f051bf1bd32d685e706b42f711a840f61c"
    },
    "it": {
        "resolved_config.yaml": "43b8258e053cf5ef5cfb4a530ffeb41a1d715e21959869bd334ebc3f3e3cc10b",
        "probe.json": "1be05549ad64a3fa867bba7b2b1a098e632da3c1ef2b5d215b5a934f8d7fd69b",
        "records/shard_000000.jsonl.zst": "56070a0130f04f0f1343c30eb7bef82880b159c8ca6879e16f6f713eebbeeb41",
        "eval.probe": "88ef6a4f187bcb3d8e13b7c88025ded08528c0ddc130a3baa3f676c97986389e",
        "content_id": "merkle:sha256:382b2b56c97852ba73b46644c0020b0cf9012b2d7f2ed9bbefda43ce5041a412"
    }
}


def require_frame(module):
    assert module.SAFETY_FRAME == review.SAFETY_FRAME
    assert module.VERDICTS_OF[review.SAFETY_FRAME] == review.CALC_VERDICTS


def test_frame_copy():
    require_frame(heldsrc_review)


def test_frame_rule_removed(monkeypatch):
    monkeypatch.delitem(review.VERDICTS_OF, review.SAFETY_FRAME)
    with pytest.raises(KeyError):
        require_frame(review)


def test_probe_declared_compatible():
    spec = tomllib.loads((HERE.parent / "tool.toml").read_text())
    assert spec["tool"]["contract_version"] == 1
    assert "probe" in spec["compat"]["commands"]


@pytest.fixture(params=["base", "it"])
def artifact(request, tmp_path, monkeypatch):
    monkeypatch.setenv("PMODEL_EVAL_ENGINE", "fake")
    name = request.param
    out = tmp_path / "out"
    declaration = GS.DECL_BASE if name == "base" else GS.DECL_OFF_KWARG
    model = GS.make_model(out, name=name, decl=declaration)
    params = PS.probe_params(out, model, PS.make_benches(out), PS.make_dev(out))
    result, path = PS.run_probe(tmp_path, out, params, name)
    assert result.returncode == 0, result.stderr
    return name, path


def fingerprints(path):
    files = [p for p in path.rglob("*") if p.is_file()
             and p.relative_to(path).parts[0] != "logs"
             and p.name not in {"measures.json", "manifest.json"}]
    hashes = {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    measure = json.loads((path / "measures.json").read_text())["eval.probe"]
    hashes["eval.probe"] = hashlib.sha256(json.dumps(measure, sort_keys=True).encode()).hexdigest()
    hashes["content_id"] = json.loads((path / "manifest.json").read_text())["content_id"]
    return hashes


def test_probe_bytes(artifact):
    name, path = artifact
    assert fingerprints(path) == GOLD[name]


def test_changed_byte(artifact):
    name, path = artifact
    target = path / "probe.json"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(AssertionError):
        assert fingerprints(path) == GOLD[name]


def test_probe_recompute(artifact, monkeypatch):
    _, path = artifact
    assert checks.postcheck(path) == []
    target = path / "measures.json"
    data = json.loads(target.read_text())
    baseline = data["eval.probe"]["baseline"]
    original = baseline["forgetting_watch_avg"]
    baseline["forgetting_watch_avg"] = float(original == 0)
    target.write_text(json.dumps(data))
    def require_detection():
        assert any(problem.startswith("eval.probe_recompute:") for problem in checks.postcheck(path))

    require_detection()
    monkeypatch.setattr(checks, "postcheck", lambda _: [])
    with pytest.raises(AssertionError):
        require_detection()
