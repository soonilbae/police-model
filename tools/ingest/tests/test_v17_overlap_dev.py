# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""scripts/ops/eval_overlap(ingest.md §22.5)의 최소 자기 시험 — OV1(하한 44자 → 멈춤 없음·45자 → 멈춤, 하한을 config 에서 읽음)·OV2(출력에 글 없음·같은 입력 두 번 같은 바이트).
합성 평가 목록 + 합성 (나) 산출물만 — 실제 평가·학습 글을 쓰지 않는다. 본격 판은 test-engineer 몫."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

import pytest
import zstandard

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ops" / "eval_overlap" / "overlap.py"


def _hangul(rng: random.Random, n: int) -> str:
    return "".join(chr(rng.randrange(0xAC00, 0xAC00 + 2000)) for _ in range(n))


def _zwrite(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    path.write_bytes(zstandard.ZstdCompressor().compress(data))


def _build(tmp: Path, lcs_chars: int) -> dict[str, Path]:
    rng = random.Random(7)
    stem = _hangul(rng, 60)  # 정규화 180바이트 — 창 방식 대상
    out = tmp / "output"
    reg = tmp / "registry"
    reg.mkdir()
    (reg / "registry.json").write_text(
        json.dumps({"purpose": "study", "inputs": [{"role": "qa", "content_id": "c1"}]}),
        encoding="utf-8",
    )
    _zwrite(reg / "units" / "shard_000000.jsonl.zst", [{"doc_id": "qa:ev:1"}])
    ev = out / "ingest" / "ev-qa" / "abc123456789"
    _zwrite(
        ev / "records" / "shard_000000.jsonl.zst",
        [
            {
                "id": "qa:ev:1",
                "source": "polqa_v1_heldout",
                "prompt": {"question": stem, "instruction": None},
            },
            {
                "id": "qa:ev:2",
                "source": "polqa_v1_heldout",
                "prompt": {"question": _hangul(rng, 60), "instruction": None},
            },
        ],
    )  # 2번은 목록(units) 밖
    params = tmp / "params.json"
    params.write_text(
        json.dumps(
            {"params": {"qa": [{"content_id": "c1", "path": "<output>/ingest/ev-qa/abc123456789"}]}}
        ),
        encoding="utf-8",
    )
    doc = (
        _hangul(rng, 30) + stem[:lcs_chars] + _hangul(rng, 30)
    )  # 줄기의 앞 lcs_chars 글자가 그대로 들어 있는 글
    na = out / "ingest" / "na-text" / "def123456789"
    _zwrite(
        na / "documents" / "shard_000000.jsonl.zst",
        [{"id": "na:1", "text": doc}, {"id": "na:2", "text": _hangul(rng, 200)}],
    )
    st = out / "_runs" / "register" / "na_src"
    st.mkdir(parents=True)
    (st / "status.json").write_text(
        json.dumps({"state": "completed", "text": "ingest/na-text/def123456789"}), encoding="utf-8"
    )
    recipe = tmp / "recipe"
    (recipe / "config").mkdir(parents=True)
    (recipe / "config" / "holdout.yaml").write_text(
        "holdout:\n  eval_overlap_min_chars: 45\n", encoding="utf-8"
    )
    return {"registry": reg, "params": params, "output": out, "recipe": recipe}


def _run(tmp: Path, p: dict[str, Path], name: str, *extra: str):
    outd = tmp / name
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT),
            "--registry",
            str(p["registry"]),
            "--params",
            str(p["params"]),
            "--output-root",
            str(p["output"]),
            "--out",
            str(outd),
            "--sources",
            "na_src",
            "--recipe",
            str(p["recipe"]),
            "--workers",
            "2",
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=str(tmp),
    )
    return r, outd


@pytest.mark.parametrize(("lcs", "stops"), [(44, False), (45, True)])
def test_floor_decides_stop_and_is_read_from_config(tmp_path, lcs, stops):
    p = _build(tmp_path, lcs)
    r, outd = _run(tmp_path, p, "o")
    rep = json.loads((outd / "overlap_report.json").read_text(encoding="utf-8"))
    assert rep["min_chars"] == 45 and "config" in rep["min_chars_source"]
    assert rep["final_hit_items"] == 1 and rep["final_max_lcs"] == lcs, rep
    assert rep["stop"] is stops and r.returncode == (3 if stops else 0), r.stdout + r.stderr
    assert rep["final"][0]["class"] == ("template" if not stops else "long_quote")
    assert rep["eval_items"] == 1, "승인된 목록(units) 밖 문항은 읽지 않음"


def test_floor_override_and_config_change_move_the_threshold(tmp_path):
    p = _build(tmp_path, 44)
    (p["recipe"] / "config" / "holdout.yaml").write_text(
        "holdout:\n  eval_overlap_min_chars: 40\n", encoding="utf-8"
    )
    r, outd = _run(tmp_path, p, "o40")
    assert (
        r.returncode == 3
        and json.loads((outd / "overlap_report.json").read_text(encoding="utf-8"))["min_chars"]
        == 40
    )
    r, outd = _run(tmp_path, p, "o60", "--min-chars", "60")
    rep = json.loads((outd / "overlap_report.json").read_text(encoding="utf-8"))
    assert r.returncode == 0 and rep["min_chars"] == 60 and rep["min_chars_source"] == "--min-chars"


def test_output_has_no_question_or_corpus_text_and_is_deterministic(tmp_path):
    p = _build(tmp_path, 45)
    rng = random.Random(7)
    stem = _hangul(rng, 60)
    r1, o1 = _run(tmp_path, p, "a")
    r2, o2 = _run(tmp_path, p, "b")
    assert r1.returncode == r2.returncode == 3
    for name in ("overlap_report.json", "hits.jsonl", "REPORT.md"):
        b1, b2 = (o1 / name).read_bytes(), (o2 / name).read_bytes()
        assert b1 == b2, f"{name}: 같은 입력 두 번 같은 바이트"
        for chunk in (stem[:8], stem[20:28]):
            assert chunk.encode() not in b1, f"{name} 에 문항 글이 있음"
    assert stem[:8] not in r1.stdout + r1.stderr
