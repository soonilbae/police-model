# SPDX-License-Identifier: Apache-2.0
"""계약 검사기의 음성 대조 — 일부러 깨뜨린 사본(tmp_path)을 넣어 검사기가 잡는지 보인다.

제품·선언 파일은 건드리지 않는다. 실제 tool.toml 을 읽어 메모리에서 고치거나, tmp_path 에 가짜 저장소를 만든다.
"""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from pmodel_testing import repo, static, toolspec, vendor

ROOT = repo.find_root(Path(__file__))
ING = ROOT / "tools/ingest"


def _doc():
    return copy.deepcopy(repo.load_toml(ING / "tool.toml"))


def test_neg_missing_boundary_check_caught(registry):
    d = _doc()
    d["produces"][1]["postcheck"].remove("dialect.md_v1_syntax")  # 하류 requires 하나를 뺌
    probs = toolspec.postcheck_coverage(d, registry, "ingest")
    assert any("dialect.md_v1_syntax" in p for p in probs), probs


def test_neg_typo_postcheck_caught(registry):
    d = _doc()
    d["produces"][1]["postcheck"].append("text.nfcc")
    probs = toolspec.postcheck_coverage(d, registry, "ingest")
    assert any("text.nfcc" in p for p in probs), probs


def test_neg_unknown_type_and_table_caught(registry):
    d = _doc()
    d["produces"][0]["type"] = "raw_filez"
    d["paramters"] = {}
    probs = toolspec.validate_tool_toml(d, ING, registry, ROOT)
    assert any("raw_filez" in p for p in probs) and any("paramters" in p for p in probs), probs


def test_neg_shape_errors_caught(registry):
    d = _doc()
    d["tool"]["determinism"] = "mostly"
    d["tool"]["entry"] = "pmodel_ingest.cli"  # :attr 없음
    d["measures"]["names"].append("ingest.documents")  # 중복
    d["smoke"]["max_seconds"] = 0
    d["errors"]["disk_full"]["exit"] = 3
    del d["precheck"]
    probs = "\n".join(toolspec.validate_tool_toml(d, ING, registry, ROOT))
    for frag in (
        "determinism",
        "entry",
        "중복: ingest.documents",
        "max_seconds",
        "disk_full",
        "[precheck]",
    ):
        assert frag in probs, (frag, probs)


def test_neg_num_workers_cache_ignore_on_nondeterministic(registry):
    d = _doc()
    d["tool"]["determinism"] = "nondeterministic"
    probs = toolspec.validate_tool_toml(d, ING, registry, ROOT)
    assert any("num_workers" in p for p in probs), probs


def _fake_repo(tmp: Path, body: bytes) -> tuple[Path, Path]:
    o = tmp / vendor.ORIGIN_REL
    o.parent.mkdir(parents=True)
    o.write_bytes(body)
    (tmp / "pmodel.toml.example").write_text("")
    c = tmp / "tools/x/src/pmodel_x/_vendor/manifest.py"
    c.parent.mkdir(parents=True)
    return o, c


BODY = b'"""doc"""\nMANIFEST_RULES_VERSION = 1\nX = 2\n'


def _head(sha: str) -> bytes:
    return f"# vendored from: {vendor.ORIGIN_REL}\n# sha256: {sha}\n".encode()


def test_neg_vendored_identical_passes(tmp_path):
    o, c = _fake_repo(tmp_path, BODY)
    c.write_bytes(_head(hashlib.sha256(BODY).hexdigest()) + BODY)
    assert vendor.check_vendored(c, tmp_path) == []


def test_neg_vendored_body_drift_caught(tmp_path):
    o, c = _fake_repo(tmp_path, BODY)
    c.write_bytes(_head(hashlib.sha256(BODY).hexdigest()) + BODY.replace(b"X = 2", b"X = 3"))
    probs = vendor.check_vendored(c, tmp_path)
    assert any("본문" in p for p in probs), probs


def test_neg_vendored_stale_head_after_origin_change(tmp_path):
    o, c = _fake_repo(tmp_path, BODY)
    c.write_bytes(_head(hashlib.sha256(BODY).hexdigest()) + BODY)
    new = BODY.replace(b"MANIFEST_RULES_VERSION = 1", b"MANIFEST_RULES_VERSION = 2")
    o.write_bytes(new)  # 원본만 고치고 복사본은 그대로
    probs = "\n".join(vendor.check_vendored(c, tmp_path))
    assert "머리 sha256" in probs and "MANIFEST_RULES_VERSION" in probs, probs


def test_neg_vendored_missing_head_caught(tmp_path):
    o, c = _fake_repo(tmp_path, BODY)
    c.write_bytes(BODY)
    assert vendor.check_vendored(c, tmp_path)


def test_neg_core_import_caught(tmp_path):
    src = tmp_path / "src/pmodel_x"
    src.mkdir(parents=True)
    (src / "a.py").write_text("from pmodel_core import manifest\n")
    (src / "b.py").write_text("import importlib\nm = importlib.import_module('pmodel_core.spec')\n")
    (src / "c.py").write_text("ENTRY = 'pmodel_core.manifest:x'\n")
    (src / "ok.py").write_text("from ._vendor import manifest\nimport pmodel_corex\n")
    hits = static.forbidden_imports(tmp_path / "src", "pmodel_core")
    files = {h.split(":")[0].rsplit("/", 1)[-1] for h in hits}
    assert files == {"a.py", "b.py", "c.py"}, hits


def test_neg_domain_vocab_caught(tmp_path):
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec/types.toml").write_text("# 판례 식별 필드\nx = 1\n", encoding="utf-8")
    (tmp_path / "m.py").write_text("# POLQA 점수\n", encoding="utf-8")
    hits = static.domain_vocab_hits(tmp_path)
    assert len(hits) == 2, hits


def test_neg_measure_sides_caught(registry):
    d = _doc()
    d["measures"]["raw_side"] = [*d["measures"].get("raw_side", []), "ingest.not_a_measure"]
    d["measures"]["both"] = [d["measures"]["raw_side"][0]]
    probs = "\n".join(toolspec.validate_tool_toml(d, ING, registry, ROOT))
    assert "ingest.not_a_measure" in probs and "겹침" in probs, probs


def test_neg_contract_version_constant_caught(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/register.py").write_text("CONTRACT_VERSION = 1\n")
    assert toolspec.code_contract_versions(tmp_path) == [(str(tmp_path / "pkg/register.py"), 1, 1)]
