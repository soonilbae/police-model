# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, 단계 출력
"""재현성·캐시 키 포인터(test-engineer, 계약 판 5 — QA 어댑터의 세 산출물 raw·text·qa).

설계 §6.3·§7, spine.md 「캐시 키 포인터 `_index/by-key`」, ingest.md §2.2 「캐시는 산출물마다」:
  ① 같은 입력·소스로 두 번 → 둘째는 실행 없음(세 산출물 모두 재사용), content_id 같음
  ② 도구 소스 한 글자(주석) 변경 → 새 derivation_key → 첫 실행은 다시 만들고 **같은 content_id 의 자리에 정착**
     (manifest 의 derivation_key 는 처음 키 그대로), `_index/by-key/<새 키>` 포인터가 그 자리를 가리킴
  ③ 같은 바뀐 소스로 다시 → 포인터 적중(재생성 없음)
  ④ `_index` 를 지우고 바뀐 소스로 → 한 번 다시 만들고 포인터가 되살아남. 처음 소스로 → manifest 훑기로 적중(포인터 되살아남)
제품 소스 사본은 `<root>/tools/ingest/src` 모양이라 소스 digest 의 상대경로가 저장소와 같다(①에서 저장소 src 와 키가 같음을 확인).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest

KINDS = ("raw", "text", "qa")


def _idents(out: Path, a: str) -> dict[str, dict]:
    return {
        k: {f: G.manifest(d)[f] for f in ("content_id", "derivation_key")} | {"dir": d}
        for k, d in L.arts(out, a).items()
    }


def _pointers(out: Path) -> dict[str, dict]:
    d = out / "_index" / "by-key"
    return (
        {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.iterdir())}
        if d.is_dir()
        else {}
    )


def _run(a, corpus, out, src):
    r = L.run_qa(a, corpus, out, src=src)
    assert r.returncode == 0, f"종료코드 {r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    return L.status(out, a).get("cached")


@pytest.mark.parametrize("a", ["p115", "mrc016"])
def test_source_change_settles_and_pointer_hits(tmp_path, a):
    mk = L.te_module()
    corpus = mk.build(tmp_path / "corpus", "main")
    out = tmp_path / "out"
    src = L.copy_src(tmp_path / "R")
    all_hit = dict.fromkeys(KINDS, True)
    none_hit = dict.fromkeys(
        KINDS, False
    )  # status.json cached 는 역할마다 언제나 true/false(ingest 재생성 회차, 조율자 지시)

    # ① 처음 → 만듦, 같은 소스로 다시 → 실행 없음(저장소 원본 src 로 돌려도 같은 키 = 사본이 digest 상 같음)
    assert _run(a, corpus, out, src) == none_hit, "처음 실행인데 재사용"
    first = _idents(out, a)
    assert set(first) == set(KINDS)
    assert _run(a, corpus, out, src) == all_hit
    assert _run(a, corpus, out, L.src_base()) == all_hit, (
        "사본의 소스 digest 가 저장소와 다름(시험 하네스 문제)"
    )
    old_keys = {first[k]["derivation_key"] for k in KINDS}
    ptr1 = _pointers(out)
    assert {f"sha256:{n}" for n in ptr1} == old_keys

    # ② 주석 한 줄 → 새 키 → 다시 만들고 같은 자리에 정착
    f = src / "pmodel_ingest" / "qa.py"
    f.write_text(
        f.read_text(encoding="utf-8") + "\n# te: 소스 digest 만 바꾸는 주석\n", encoding="utf-8"
    )
    assert _run(a, corpus, out, src) == none_hit, (
        "소스가 바뀌었는데 재사용(소스 digest 가 키에 없음)"
    )
    second = _idents(out, a)
    for k in KINDS:
        assert second[k]["content_id"] == first[k]["content_id"], (
            f"{k}: 주석만 바꿨는데 내용이 달라짐"
        )
        assert (
            second[k]["dir"] == first[k]["dir"]
            and second[k]["derivation_key"] == first[k]["derivation_key"]
        ), f"{k}: 같은 내용인데 다른 자리 또는 manifest 키가 바뀜"
    ptr2 = _pointers(out)
    new = {n: p for n, p in ptr2.items() if f"sha256:{n}" not in old_keys}
    print("새 키 포인터:", {n[:12]: (p["path"], p["derivation_key"][:19]) for n, p in new.items()})
    assert len(new) == 3, f"새 키 포인터가 셋이 아님: {sorted(new)}"
    want_paths = {str(first[k]["dir"].relative_to(out)) for k in KINDS}
    assert {p["path"] for p in new.values()} == want_paths
    assert {p["content_id"] for p in new.values()} == {first[k]["content_id"] for k in KINDS}
    assert all(p["derivation_key"] == f"sha256:{n}" for n, p in new.items())

    # ③ 같은 바뀐 소스 → 포인터 적중(재생성 없음)
    assert _run(a, corpus, out, src) == all_hit, "포인터가 있는데 다시 만듦"

    # ④ _index 를 지움 → 바뀐 소스는 한 번 다시 만들고 포인터가 되살아남
    shutil.rmtree(out / "_index")
    assert _run(a, corpus, out, src) == none_hit, "_index 없이 manifest 에 없는 키를 적중시킴"
    assert set(new) <= set(_pointers(out)), "다시 만든 뒤 포인터가 되살아나지 않음"
    assert _run(a, corpus, out, src) == all_hit
    #    처음 소스(저장소 src)는 manifest 의 키라 훑기로 적중하고 포인터를 다시 적음
    shutil.rmtree(out / "_index")
    assert _run(a, corpus, out, L.src_base()) == all_hit, "manifest 훑기로 처음 키를 찾지 못함"
    assert {f"sha256:{n}" for n in _pointers(out)} == old_keys
    assert {k: v["content_id"] for k, v in _idents(out, a).items()} == {
        k: v["content_id"] for k, v in first.items()
    }


def test_two_roots_same_content(tmp_path):
    """다른 출력 루트·다른 corpus 위치에서 같은 내용 → 같은 content_id(실행 문맥은 정체성 밖, D2-0059 ①)."""
    mk = L.te_module()
    ids = []
    for i in (1, 2):
        corpus = mk.build(tmp_path / f"c{i}" / "deeper" / "corpus", "main")
        out = tmp_path / f"o{i}"
        r = L.run_qa("mrc016", corpus, out)
        assert r.returncode == 0, r.stdout[-800:]
        ids.append({k: G.manifest(d)["content_id"] for k, d in L.arts(out, "mrc016").items()})
    assert ids[0] == ids[1]
