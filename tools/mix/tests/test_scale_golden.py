# SPDX-License-Identifier: Apache-2.0
"""mix 실규모 구조 회차(D2-0532 ③) — 「계획은 id·열쇠·토큰 수만, 쓰기·사후 검사는 입력을 다시 흘려 읽음」으로 바꾼 뒤에도 산출 바이트가
바뀌기 전 구현(기준 커밋 3287b92 의 tools/mix/src)과 같음을 박제한 골든.

골든 값은 같은 fixture 입력으로 **기준 소스**를 돌려 얻은 content_id(sft·blend)와 산출 파일 sha256(rl — 이 회차에 새 파라미터
`max_tasks_per_exposure_key` 가 resolved_config 본문에 들어가 content_id 는 바뀜, 레코드·노출 장부 바이트만 대조)이다.
샤드·조각 경계를 작게 한 전/후 대조(sft 샤드 7·바깥 정렬 판 5, blend 조각 3 문서, rl 샤드 5)는 개발 스크립트로 같음을 확인했다(회차 메모 mix.md §25).
fixture·tool_version·계약 판이 바뀌면 이 골든은 다시 떠야 한다(그때도 「전/후 같음」을 먼저 확인).
판 8(M4 — mix.md §26·§27): 판이 올라 resolved_config(contract_version·sft 새 파라미터 police_share_extra·blend 본문)이 바뀌어 sft·blend 의
content_id 는 바뀜 → 골든을 **산출 파일 sha256** 으로 바꿈. 값은 판 7 기준 소스(HEAD 7eee2d8 의 tools/mix/src)와 이 판 소스를 같은 fixture 로
돌려 같음을 확인한 것(㉠ 2026-11-20 — meta.qa 가 있는 기록만 든 입력은 판 7 과 레코드·bin·idx·docs·qa_items·노출 장부 바이트 같음 — MX-B3).
blend.json 은 doc_unit 한 칸만 더해짐(그 칸을 뺀 나머지는 같음).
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
    d = w.out / st["mixed"]
    assert {
        "records": _sha(d / "records/shard_000000.jsonl.zst"),
        "exposure": _sha(d / "exposure.jsonl.zst"),
    } == {
        "records": "9c8b75138b8ab52555542a1095a7e46a0d5bce1f3bafcb9a97335021f168742b",
        "exposure": "5b7d9e1d4ff1e45730c70defe896d334231b5776910218847d54ba088b3de934",
    }
    v = S.config_views({"mix.sft_total_records": 200})  # 반복 사본(~r1)이 섞여 바깥 정렬을 거침
    rc, st, err = S.run_sft(w, w.root / "run200", w.params(v), name="sft-two-hundred")
    assert rc == 0, err
    d = w.out / st["mixed"]
    assert {
        "records": _sha(d / "records/shard_000000.jsonl.zst"),
        "exposure": _sha(d / "exposure.jsonl.zst"),
    } == {
        "records": "062f67acbc3001f575601b13f4562408b5ace1b3c7785168af1e3b9935321138",
        "exposure": "12d3205bcbe1443fbe3dfb9f4ca283e4065610757a4728c61e9b4da6ac487266",
    }


def test_blend_bytes_unchanged(tmp_path: Path) -> None:
    w = BF.World(tmp_path / "blend")
    _v, p = w.with_budget()
    rc, st, err = BF.run_blend(w, w.root / "run", p)
    assert rc == 0, err
    d = w.out / st["binidx"]
    got = {
        x.relative_to(d).as_posix(): _sha(x)
        for x in sorted(d.rglob("*"))
        if x.is_file() and (x.suffix in (".bin", ".idx") or x.name.endswith(".jsonl.zst"))
    }
    assert got == {
        "data/anneal.bin": "83435016fb3408c66533cfe90a320211bb2c133ac5ee77508b2e14052a0621ce",
        "data/anneal.idx": "55f7d8d3a8f29500bde0fec49e40ae40527cd2c385385b6210a69a99a406e5a7",
        "data/main.bin": "41d6761c5162e260ba8f603cdd923b916a2b1737ac8c6a45118478bb9571a5e4",
        "data/main.idx": "3aedf4615a37f03c241d61b1228791316a3fc4c20be5ea287a5dfdde6129ce1c",
        "docs.jsonl.zst": "50d23749f40408f652c93d6f3b7c3ae6050e3fcb1cf6fbcb355044fd8f9ba611",
        "exposure.jsonl.zst": "7559a46de313a75ce0d63d13645760a157081d4e3dd124b03c0964615f34acf3",
        "qa_items.jsonl.zst": "8b407bfe5170b811dc2a79ddd0dd7b7e1320e854a91c978504b84dd0f5d7f3ec",
    }
    bl = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    assert bl.pop("doc_unit") == "occurrence"
    assert (
        hashlib.sha256(json.dumps(bl, sort_keys=True).encode()).hexdigest()
        == "a78ab7ce1e57f98157779716502cd617bdf2febaa8a200f171e025e470aec0e1"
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
