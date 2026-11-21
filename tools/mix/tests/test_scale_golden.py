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
판 8 회차 M5(mix.md §29 — §23 규칙 문답 rule_qa): fixture 의 규칙 문답이 derive training_jsonl(조 머리 잇기) → trainset cpt_qa_jsonl(attach 조각)로
바뀌어 blend 골든을 다시 뜸. 「생성 문답만 든 입력은 바뀌지 않음」은 기준 소스(e81969a 의 tools/mix/src)와 이 판 소스를 같은 fixture(규칙 문답 없음 —
꼴 몫 상한·구간 값은 기준 소스가 끝까지 가는 값으로 덮음)로 돌려 bin·idx·docs·qa_items·노출 장부·blend.json 바이트가 같음을 먼저 확인함
(㉠ 2026-11-20 work/m5/genonly_cmp.py — measures 는 장부 칸 rule_qa_doc_end 지움·mix.qa_attach 새 칸만 다름). blend.json.render 는 규칙 문항이
붙어 cpt-qa-plain-2.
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
    # 판 9(§31.2 — 회차 MX-rw): 경찰 하한의 분모가 도메인 몫 → 총 건수로 바뀜. 판 8 골든은 0.4 × 도메인 0.70 으로 떴으므로
    # 같은 하한 건수가 되는 전체 기준 0.28(= 0.4 × 0.70 — ⌈100 × 0.28⌉ = ⌈70 × 0.4⌉ = 28, 200 이면 56)로 두면 고른 레코드·노출 장부 바이트가 판 8 과 같아야 함
    w = S.World(tmp_path / "sft")
    eq = {"sft.mix.police_share_min": 0.28}
    rc, st, err = S.run_sft(w, w.root / "run", w.params(S.config_views(eq)))
    assert rc == 0, err
    d = w.out / st["mixed"]
    assert {
        "records": _sha(d / "records/shard_000000.jsonl.zst"),
        "exposure": _sha(d / "exposure.jsonl.zst"),
    } == {
        "records": "9c8b75138b8ab52555542a1095a7e46a0d5bce1f3bafcb9a97335021f168742b",
        "exposure": "5b7d9e1d4ff1e45730c70defe896d334231b5776910218847d54ba088b3de934",
    }
    v = S.config_views({**eq, "mix.sft_total_records": 200})  # 반복 사본(~r1)이 섞여 바깥 정렬을 거침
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
        "data/anneal.bin": "68e13edd658424cf3b58b45d3446f3fd69013c8b6652fc96b27ed3711047c96d",
        "data/anneal.idx": "4ed6f8e2640eb7184ed9f081096149d5ffd43ba0a9e9000acc08bba0ac97e111",
        "data/main.bin": "b6f6ed81b0ace1f6ec12b4ded6bffd81389bbb1f8c837bd23f5cd7a828e5f394",
        "data/main.idx": "b6db8205c6b94a684d034da61c7c6ee1a8aa1372a7448960c6af74a8be3af53e",
        "docs.jsonl.zst": "c3dd796e19b7bbc7472c2e899e81cc4f643ef87816021db17c5799e829d1b108",
        "exposure.jsonl.zst": "68b00e72917985fb5c8cc51d269729a1e2f226853ce83ba1592ffd65fb28523d",
        "qa_items.jsonl.zst": "0f2efc7bfffff6544f72c6b5269e8da1861af09aef14931d1a370f15e7d7d75c",
    }
    bl = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    assert bl.pop("doc_unit") == "occurrence"
    assert (
        hashlib.sha256(json.dumps(bl, sort_keys=True).encode()).hexdigest()
        == "12acaf04eb8444694ad749bf4b6f4b875457c4ff22a63dac487bb2997e5aafb8"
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
