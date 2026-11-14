# SPDX-License-Identifier: Apache-2.0
"""개발 명령 둘 — 검증기 패키지(`--package verify`) 동기화·판 기록, 묶음 뽑기(`pack extract`, 엔진 설계 §E7.2·§E9.4 〔GE26〕). 임시 저장소·합성 장부에서."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import zstandard
from pmodel_gen import devtools as D

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def mini(tmp_path):
    root = tmp_path / "repo"
    for pkg in D.PACKAGES.values():
        if (REPO / pkg.origin).is_dir():
            shutil.copytree(
                REPO / pkg.origin, root / pkg.origin, ignore=shutil.ignore_patterns("__pycache__")
            )
    (root / "pmodel.toml.example").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text("", encoding="utf-8")
    (root / "tools/x/src/pmodel_x/_vendor").mkdir(parents=True)
    return root


def test_verify_package_sync_check_release_and_names(mini):
    ch = D.sync(mini, "x", "verify")
    dst = D.vendor_dir(mini, "x", "verify")
    assert dst.name == "pmodel_verify" and "qa_roundtrip.py" in ch
    head = (dst / "qa_roundtrip.py").read_text(encoding="utf-8").splitlines()[:2]
    assert head[0] == "# vendored from: packages/pmodel-verify/src/pmodel_verify/qa_roundtrip.py"
    assert any("RELEASES.json 에 판" in p for p in D.check(mini, "x", "verify"))
    assert D.release(mini, "verify").startswith("vf-")
    assert D.check(mini, "x", "verify") == [] and D.sync(mini, "x", "verify") == []
    assert D.read_releases(mini, "verify") and not D.check_releases(
        D.read_releases(mini, "verify"), "verify"
    )
    # 판 이름 접두가 다르면 기록 꼴 위반 — 엔진 기록(gc-)에 vf- 행은 안 됨
    assert D.check_releases({"vf-1": "0" * 64}, "gen")
    assert D.tools_with_vendor(mini, "verify") == ["x"]


def _ledger(tmp_path):
    d = tmp_path / "ledger"
    (d / "calls").mkdir(parents=True)
    tool = {
        "name": "read_x",
        "description": "읽는다",
        "parameters": {"type": "object", "properties": {"a": {"type": "string"}}},
    }
    schema = {
        "type": "object",
        "properties": {"b": {"type": "string"}, "a": {"type": "string"}},
        "required": ["b"],
        "additionalProperties": False,
    }
    mk = lambda unit_id, tools, rf=None: {  # noqa: E731
        "unit_id": unit_id,
        "request": {"tools": tools, "response_format": rf, "messages": []},
    }
    final = {
        "type": "function",
        "function": {"name": "FinalOut", "description": "최종", "parameters": schema},
    }
    t = {"type": "function", "function": tool}
    lines = [
        mk(
            None, None, {"json_schema": {"name": "Ping", "schema": {"type": "object"}}}
        ),  # 끝점 0번 검사 — 묶음 자료가 아님
        mk("u1", [t, final]),
        mk("u2", [t, final]),
    ]
    raw = "\n".join(json.dumps(x, sort_keys=True) for x in lines).encode()
    (d / "calls" / "shard_000000.jsonl.zst").write_bytes(zstandard.ZstdCompressor().compress(raw))
    (d / "manifest.json").write_text(
        json.dumps({"content_id": "merkle:sha256:" + "ab" * 32}), encoding="utf-8"
    )
    return d, tool, schema


def test_pack_extract_writes_missing_files_and_only_compares_existing_ones(tmp_path):
    ledger, tool, schema = _ledger(tmp_path)
    pack = tmp_path / "pack"
    pack.mkdir()
    (pack / "pack.yaml").write_text("extracted_from: {}\nx: 1\n", encoding="utf-8")
    res = D.extract_pack(ledger, pack, "x", {"FinalOut": "final"})
    assert sorted(res["written"]) == ["schemas/final.schema.json", "tools/read_x.json"], (
        "끝점 0번 검사 호출(unit_id 없음)은 뽑지 않음"
    )
    assert res["calls"] == 2 and res["content_id"].startswith("merkle:sha256:abab")
    assert (
        json.loads((pack / "tools/read_x.json").read_text(encoding="utf-8"))["description"]
        == "읽는다"
    )
    assert "calls: 2" in (pack / "pack.yaml").read_text(encoding="utf-8").splitlines()[0], (
        "pack.yaml 의 extracted_from 줄을 함께 씀"
    )
    # 이미 있는 파일은 덮지 않는다(장부는 키를 정렬해 저장 — 속성 순서를 잃은 값으로 덮으면 안 됨) — 속성 순서를 지킨 파일을 두고 대조만
    ordered = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
    (pack / "schemas/final.schema.json").write_text(ordered, encoding="utf-8")
    res2 = D.extract_pack(ledger, pack, "x", {"FinalOut": "final"})
    assert res2["written"] == [] and "schemas/final.schema.json" in res2["same_as_ledger"]
    assert (pack / "schemas/final.schema.json").read_text(encoding="utf-8") == ordered
    # 값이 장부와 다르면 대조 결과에 드러남(덮지 않음)
    other = {**schema, "required": ["a"]}
    (pack / "schemas/final.schema.json").write_text(json.dumps(other), encoding="utf-8")
    assert (
        "schemas/final.schema.json"
        in D.extract_pack(ledger, pack, "x", {"FinalOut": "final"})["differs_from_ledger"]
    )
