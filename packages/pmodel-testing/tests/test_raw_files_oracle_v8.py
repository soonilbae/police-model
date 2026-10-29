# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — print 는 음성 대조 증거, 한글 문장
"""raw_files 오라클 — 생산자 ingest 계약 판 8 의 새 선택 키·닫힌 목록(test-engineer, H15 — docs/tools/ingest.md §13.5).

- origin.lang?(ISO 639-1 두 글자 소문자)·origin.record_id?(비지 않은 str) — **있을 때만** 값(키 없음 = 원천이 적지 않음, 통과).
  null·빈 글·꼴 밖은 entry.required_fields 위반. 「없음」과 null 을 가른다.
- triage.relevance_tier_meta ∈ types.toml enums.relevance_tier_meta(null 허용) — 밖이면 entry.enums 위반.
- 판 7 행(새 키 없음)은 그대로 통과(§13.5 판 이력 「판 7 산출물은 새 키가 없어도 검사 통과」).
"""

from __future__ import annotations

import copy
import hashlib
import json
import tomllib
from pathlib import Path

import pytest
import zstandard
from pmodel_testing import artifacts as A
from pmodel_testing import repo

REL = "src/a.pdf"
DATA = b"%PDF-1.4\n%synthetic\n"


def _types(root: Path) -> Path:
    return repo.types_toml(root)


def _row(**origin_extra) -> dict:
    return {
        "id": f"raw:{REL}",
        "path": REL,
        "size": len(DATA),
        "sha256": hashlib.sha256(DATA).hexdigest(),
        "format": "pdf",
        "magic": "pdf",
        "source": "synth",
        "rights_ref": "synth",
        "origin": {"dataset": "synth", "subtype": "record", "path": REL, **origin_extra},
        "attached_to": [],
        "triage": {
            "flags": [],
            "exclude_reason": None,
            "dup_group": None,
            "canonical": True,
            "canonical_of": None,
            "convert": True,
            "route": "pdf2md",
            "relevance_tier_meta": "A",
        },
    }


def _write(base: Path, row: dict) -> tuple[Path, Path]:
    corpus = base / "corpus"
    (corpus / REL).parent.mkdir(parents=True, exist_ok=True)
    (corpus / REL).write_bytes(DATA)
    art = base / "art"
    (art / "index").mkdir(parents=True)
    line = json.dumps(row, ensure_ascii=False, sort_keys=True).encode() + b"\n"
    (art / "index/shard_000000.jsonl.zst").write_bytes(zstandard.ZstdCompressor().compress(line))
    return art, corpus


def _fail(tmp_path: Path, root: Path, row: dict) -> dict[str, list[str]]:
    art, corpus = _write(tmp_path, row)
    return A.failures(A.check_raw_files(art, _types(root), corpus_dir=corpus, source_key="synth"))


def test_types_declares_v8_fields(root):
    """선언 쪽 전제: types.toml raw_files 에 origin 선택 키 둘과 enums.relevance_tier_meta = [A, B, C, X]."""
    with open(_types(root), "rb") as f:
        t = tomllib.load(f)["types"]["raw_files"]
    assert "lang?" in t["record"] and "record_id?" in t["record"], t["record"]
    assert t["enums"].get("relevance_tier_meta") == ["A", "B", "C", "X"], t["enums"].get(
        "relevance_tier_meta"
    )
    checks = " ".join(t["checks"])
    assert "entry.enums" in checks and "entry.required_fields" in checks


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"lang": "ko"},
        {"lang": "en", "record_id": "kci:oai:kci.go.kr:ARTI/401613"},
        {"record_id": "x"},
    ],
    ids=["판7_새키없음", "lang", "lang+record_id", "record_id"],
)
def test_v8_row_passes(tmp_path, root, extra):
    assert _fail(tmp_path, root, _row(**extra)) == {}


def test_tier_null_passes(tmp_path, root):
    row = _row()
    row["triage"]["relevance_tier_meta"] = None
    assert _fail(tmp_path, root, row) == {}


BAD_ORIGIN = [
    ({"lang": None}, "lang null(없음과 다름 — 키를 쓰지 말아야 함)"),
    ({"lang": ""}, "lang 빈 글"),
    ({"lang": "kor"}, "lang 세 글자"),
    ({"lang": "KO"}, "lang 대문자"),
    ({"lang": "한국어"}, "lang 원천 값 그대로"),
    ({"record_id": ""}, "record_id 빈 글"),
    ({"record_id": None}, "record_id null"),
    ({"record_id": 401613}, "record_id 정수"),
]


@pytest.mark.parametrize("extra,why", BAD_ORIGIN, ids=[w for _, w in BAD_ORIGIN])
def test_negative_origin_optional_keys(tmp_path, root, extra, why):
    """음성 대조: 선택 키의 꼴 위반은 entry.required_fields 로 잡힘."""
    f = _fail(tmp_path, root, _row(**extra))
    print(f"오라클 음성[{why}] →", f)
    assert set(f) == {"entry.required_fields"}, f
    assert next(iter(extra)) in f["entry.required_fields"][0]


@pytest.mark.parametrize("val", ["Z", "a", "", "AB"])
def test_negative_tier_outside_enum(tmp_path, root, val):
    """음성 대조: relevance_tier_meta 가 닫힌 목록 밖이면 entry.enums."""
    row = _row()
    row["triage"]["relevance_tier_meta"] = val
    f = _fail(tmp_path, root, row)
    print(f"오라클 음성[relevance_tier_meta={val!r}] →", f)
    assert set(f) == {"entry.enums"} and "relevance_tier_meta" in f["entry.enums"][0], f


def test_negative_enum_list_comes_from_types(tmp_path, root):
    """음성 대조: 오라클이 목록을 하드코딩하지 않음 — types.toml 에서 enums.relevance_tier_meta 를 지운 사본이면 'A' 도 밖."""
    text = _types(root).read_text(encoding="utf-8")
    cut = "\n".join(ln for ln in text.splitlines() if not ln.startswith("relevance_tier_meta ="))
    assert cut != text
    t2 = tmp_path / "types.toml"
    t2.write_text(cut, encoding="utf-8")
    art, corpus = _write(tmp_path / "w", copy.deepcopy(_row()))
    f = A.failures(A.check_raw_files(art, t2, corpus_dir=corpus, source_key="synth"))
    print("오라클 음성[types.toml 에 목록 없음] →", f)
    assert "entry.enums" in f, f
