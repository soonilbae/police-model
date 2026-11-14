# SPDX-License-Identifier: Apache-2.0
"""종료 검사 「평가 쪽 글 0」 — 표시 줄의 식별 칸(id 등)에 든 제목이 평가 창과 겹쳐도 실패가 아니고, 다른 칸·다른 파일은 그대로 잡는다(D2-0410)."""

from __future__ import annotations

import json
from pathlib import Path

import zstandard
from pmodel_prep import evalmatch as EM
from pmodel_prep import post_cross as PC

WIN = "가나다라마바사아자차카타파하거너더러머버서어"


def _shard(d: Path, rows: list[dict]) -> Path:
    p = d / "marks" / "shard_000000.jsonl.zst"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
    p.write_bytes(zstandard.ZstdCompressor().compress(body))
    return p


def _hits(p: Path) -> int:
    n = EM.norm_win(WIN)
    PC._PC["windows"] = {n[: PC.NO_EVAL_WINDOW]}
    try:
        return PC._noeval_task(str(p))["hit"]
    finally:
        PC._PC.pop("windows", None)


def test_title_in_id_is_not_a_leak(tmp_path: Path) -> None:
    p = _shard(tmp_path, [{"id": f"aihub_assembly:{WIN}", "source": "s", "dup": None, "flags": []}])
    assert _hits(p) == 0


def test_eval_text_in_other_field_is_caught(tmp_path: Path) -> None:
    p = _shard(tmp_path, [{"id": "x", "source": "s", "dup": None, "flags": [WIN]}])
    assert _hits(p) >= 1


def test_other_files_are_scanned_whole(tmp_path: Path) -> None:
    p = tmp_path / "logs" / "pairs.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"id": WIN}, ensure_ascii=False) + "\n", encoding="utf-8")
    assert _hits(p) >= 1
