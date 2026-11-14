# SPDX-License-Identifier: Apache-2.0
"""판정 변형 폴더 `judge_variants/<이름>/`(엔진 설계 §E9.10 (나) GE68) — 허용 파일 넷·선언과 폴더 1:1·요청/검사 지문 밖·variant_digest. 합성 묶음, 네트워크 없음."""

from __future__ import annotations

import json
from pathlib import Path

import packkit
import pytest
from pmodel_gen import GENCORE_VERSION
from pmodel_gen import pack as P
from pmodel_gen.errors import GenError

PARAMS = ("n_candidates", "min_len", "fact_checks", "harness", "agent_max_model_calls", "c2_retry")
DECL = (
    "judge_variants:\n"
    "  aligned: {prompt: judge_variants/aligned/prompt.md, schema: judge_variants/aligned/schema.json, "
    "checklist: judge_variants/aligned/checklist.md, context: judge_variants/aligned/context.yaml}\n"
)
CHECKLIST = "---\nid: v\nversion: 1\nreasons: [other]\nitems:\n  - {id: ok_all, ask: 다 맞음}\n---\n\n설명\n"


def load(root: Path) -> P.Pack:
    return P.load_pack(root, engine_version=GENCORE_VERSION, param_names=PARAMS)


def with_variant(root: Path, *, decl: str = DECL, extra: dict[str, str] | None = None) -> Path:
    packkit.write_pack(root, pack_yaml=packkit.PACK_YAML + decl)
    d = root / "judge_variants" / "aligned"
    d.mkdir(parents=True, exist_ok=True)
    (d / "prompt.md").write_text("원문 {source}\n후보 {candidate}\n짝 {pairs}\n", encoding="utf-8")
    (d / "schema.json").write_text(
        json.dumps(packkit.QUESTION_SCHEMA, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (d / "checklist.md").write_text(CHECKLIST, encoding="utf-8")
    (d / "context.yaml").write_text("plugins: [t.align]\nfinal_tool: JudgeOut\n", encoding="utf-8")
    for rel, body in (extra or {}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return root


def bad(root: Path, needle: str) -> None:
    with pytest.raises(GenError) as ei:
        load(root)
    assert ei.value.error == "pack_invalid", ei.value.message
    assert needle in ei.value.message, ei.value.message


def test_variant_folder_stays_out_of_request_and_check_digests(tmp_path):
    plain = load(packkit.write_pack(tmp_path / "plain"))
    pk = load(with_variant(tmp_path / "var"))
    assert (pk.request_digest, pk.check_digest) == (plain.request_digest, plain.check_digest)
    assert set(pk.variant_files["aligned"]) == {
        f"judge_variants/aligned/{f}" for f in P.VARIANT_FILES.values()
    }
    assert not any(k.startswith("judge_variants/") for k in pk.files)
    # 변형 파일만 바꾸면 variant_digest 만 움직이고 요청 지문은 그대로(묶음 판 올림 요구 없음 — GE68)
    d1 = pk.variant_digest("aligned", ["c1"])
    (tmp_path / "var" / "judge_variants" / "aligned" / "prompt.md").write_text(
        "바뀜 {source}", encoding="utf-8"
    )
    pk2 = load(tmp_path / "var")
    assert pk2.request_digest == pk.request_digest and pk2.variant_digest("aligned", ["c1"]) != d1
    assert pk.variant_digest("aligned", ["c2"]) != d1, "변형이 부르는 플러그인 닫힘 지문도 듦"
    assert pk.variant_checklist("aligned")["items"][0]["id"] == "ok_all"
    assert pk.variant_context("aligned")["plugins"] == ["t.align"]


def test_variant_folder_allowlist_and_one_to_one(tmp_path):
    bad(
        with_variant(tmp_path / "a", extra={"judge_variants/aligned/extra.txt": "x"}),
        "허용 밖 파일",
    )
    bad(with_variant(tmp_path / "b", extra={"judge_variants/other/prompt.md": "x"}), "허용 밖 파일")
    bad(
        with_variant(tmp_path / "c", extra={"judge_variants/aligned/sub/prompt.md": "x"}),
        "허용 밖 파일",
    )
    r = with_variant(tmp_path / "d")
    (r / "judge_variants" / "aligned" / "context.yaml").unlink()
    bad(r, "파일이 없음")
    bad(
        with_variant(
            tmp_path / "e",
            decl=DECL.replace("checklist: judge_variants/aligned/checklist.md, ", ""),
        ),
        "넷을 정확히",
    )
    bad(
        with_variant(tmp_path / "f", decl=DECL.replace("aligned/prompt.md", "aligned/p.md")),
        "여야 함",
    )


def test_unknown_variant_and_missing_front_matter(tmp_path):
    pk = load(with_variant(tmp_path / "v"))
    with pytest.raises(GenError):
        pk.variant("nope")
    (tmp_path / "v" / "judge_variants" / "aligned" / "checklist.md").write_text(
        "머리 없음\n", encoding="utf-8"
    )
    with pytest.raises(GenError):
        load(tmp_path / "v").variant_checklist("aligned")
