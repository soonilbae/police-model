# SPDX-License-Identifier: Apache-2.0
"""mix 실규모 구조 회차(D2-0532 ③) — 「계획은 id·열쇠·토큰 수만, 쓰기·사후 검사는 입력을 다시 흘려 읽음」으로 바꾼 뒤에도 산출 바이트가
바뀌기 전 구현(기준 커밋 3287b92 의 tools/mix/src)과 같음을 박제한 골든.

골든 값은 같은 fixture 입력으로 **기준 소스**를 돌려 얻은 content_id(sft·blend)와 산출 파일 sha256(rl — 이 회차에 새 파라미터
`max_tasks_per_exposure_key` 가 resolved_config 본문에 들어가 content_id 는 바뀜, 레코드·노출 장부 바이트만 대조)이다.
샤드·조각 경계를 작게 한 전/후 대조(sft 샤드 7·바깥 정렬 판 5, blend 조각 3 문서, rl 샤드 5)는 개발 스크립트로 같음을 확인했다(회차 메모 mix.md §25).
fixture·tool_version·계약 판이 바뀌면 이 골든은 다시 떠야 한다(그때도 「전/후 같음」을 먼저 확인).
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import blend_fixture as BF
import pytest
import rl_fixture as R
import sft_fixture as S
from pmodel_mix import rlmix, sftmix


def _cid(d: Path) -> str:
    return json.loads((d / "manifest.json").read_text(encoding="utf-8"))["content_id"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_sft_bytes_unchanged(tmp_path: Path) -> None:
    w = S.World(tmp_path / "sft")
    rc, st, err = S.run_sft(w, w.root / "run", w.params())
    assert rc == 0, err
    assert (
        _cid(w.out / st["mixed"])
        == "merkle:sha256:67b7de4c5c7964e39dfd20dd742c8ce36634419d95b4c7baedf87c0e2043f7c6"
    )
    v = S.config_views({"mix.sft_total_records": 200})  # 반복 사본(~r1)이 섞여 바깥 정렬을 거침
    rc, st, err = S.run_sft(w, w.root / "run200", w.params(v), name="sft-two-hundred")
    assert rc == 0, err
    assert (
        _cid(w.out / st["mixed"])
        == "merkle:sha256:b4acdea73eeac959e3b12ad20843718045b4ab5d1852e9634e00abc8c90d79ab"
    )


def test_blend_bytes_unchanged(tmp_path: Path) -> None:
    w = BF.World(tmp_path / "blend")
    _v, p = w.with_budget()
    rc, st, err = BF.run_blend(w, w.root / "run", p)
    assert rc == 0, err
    assert (
        _cid(w.out / st["binidx"])
        == "merkle:sha256:59d4d0af77d831b0f2e4fae66f7ff07ed1a1fae1f0719d521a5fae48b167ba15"
    )


def test_rl_record_bytes_unchanged(tmp_path: Path) -> None:
    """외부 쌍 몫 0.5 — 옛 분모(외부 ÷ 전체)와 새 분모(외부 ÷ 규칙, D2-0532 ②) 모두 외부 4 개를 다 받는 값이라 레코드가 같아야 함."""
    w = R.RlWorld(tmp_path / "rl")
    v = R.config_views({"rl.external_preference.max_share": 0.5})
    rc, st, err = R.run_rl(w, w.root / "run", w.params(v))
    assert rc == 0, err
    t, p = w.out / st[rlmix.ROLE_TASKS], w.out / st[rlmix.ROLE_PAIRS]
    assert {
        "tasks_records": _sha(t / "records/shard_000000.jsonl.zst"),
        "tasks_exposure": _sha(t / "exposure.jsonl.zst"),
        "pairs_records": _sha(p / "records/shard_000000.jsonl.zst"),
        "pairs_exposure": _sha(p / "exposure.jsonl.zst"),
    } == {
        "tasks_records": "eb9c18963f809ee63b44fce35cb1cd80c833b9c26bacc7a5f7c93b1177d5b0e9",
        "tasks_exposure": "271311773f371bec93985c9877b6a8aed36ca08876bf0b971020b20b92ef35bb",
        "pairs_records": "922406ae455a3da8c5217c43d4e55c33cbe22e5159f20855bc97656b216461d3",
        "pairs_exposure": "6fc85d913263e24f5256c46adb84d10882dbb6641ae1500c5355752c7ff3dcd8",
    }


@pytest.mark.parametrize("run_rows", [1, 3, 1000])
def test_external_sort_matches_in_memory_sort(tmp_path: Path, run_rows: int) -> None:
    """sft 바깥 정렬 — 판 크기와 상관없이 id 정렬과 같은 순서·같은 내용(판을 디스크에 내렸다 합침). 음성 대조: 정렬 안 한 입력 순서와는 다름."""
    rows = [{"id": f"r{i:03d}" + ("~r1" if i % 3 == 0 else ""), "v": i} for i in range(50)]
    random.Random(7).shuffle(rows)
    s = sftmix._Sorter(tmp_path / "spool", run_rows)
    for o in rows:
        s.add(dict(o))
    got = list(s.result())
    assert got == sorted(rows, key=lambda o: o["id"])
    assert [o["id"] for o in rows] != [o["id"] for o in got]
