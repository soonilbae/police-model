# SPDX-License-Identifier: Apache-2.0
"""mix 판 11 — blend 닫힌 책 문답 `cb-1`(구현 회차 MX-cb, docs/tools/mix.md §38) 최소 자기 시험.

켬/끔 두 실행을 같은 입력으로 돌려 「고르기·양·꼴 몫·구간 경계는 그대로, 이음·EOS 만 다름」(§38.2 ⑤)을 보이고, 사후 검사
`mix.closed_book_recount` 가 일부러 망가뜨린 산출을 잡는지(음성 대조) 본다. 계약·골든 본 시험(MX-cb1~6)은 test-engineer 몫.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import blend_fixture as BF
import pytest
from pmodel_core import manifest as mf
from pmodel_mix import blendmix
from pmodel_mix.binidx import read_index
from pmodel_mix.shards import read_jsonl_zst, write_jsonl_zst

ON = {"cpt.closed_book_qa": True}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    return BF.World(tmp_path_factory.mktemp("cb"))


def _run(world: BF.World, tag: str, over: dict[str, Any] | None) -> Path:
    _v, p = world.with_budget(over)
    rc, st, err = BF.run_blend(world, world.root / f"run-{tag}", p, name=f"blend-{tag}")
    assert rc == 0, (st, err[-2000:])
    return world.out / st["binidx"]


@pytest.fixture(scope="module")
def off(world: BF.World) -> Path:
    return _run(world, "off", None)


@pytest.fixture(scope="module")
def on(world: BF.World) -> Path:
    return _run(world, "on", ON)


def _rows(d: Path) -> list[dict[str, Any]]:
    return list(read_jsonl_zst(d / "docs.jsonl.zst"))


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def test_on_off_selection_and_boundary_unchanged(off: Path, on: Path) -> None:
    a, b = _rows(off), _rows(on)
    assert all("closed_book" not in r for r in a)  # 끔 = 판 9 줄(칸 없음)
    assert all("closed_book" in r for r in b)
    src = [r for r in b if not r["closed_book"]]
    cb = [r for r in b if r["closed_book"]]
    assert cb, "문답 문서가 하나도 없음 — 시험 재료가 문답을 붙이지 않음"
    # 문서별 원문 등장 수 · 등장마다 구간(경계 자리) · 원문 토큰 합
    key = lambda r: (r["doc_id"], r["occurrence"])  # noqa: E731
    assert Counter(key(r) for r in a) == Counter(key(r) for r in src)
    assert {key(r): r["phase"] for r in a} == {key(r): r["phase"] for r in src}
    assert sum(r["text_tokens"] for r in a) == sum(r["text_tokens"] for r in src)
    # 등장마다 고른 문항 id(순서까지)와 문항 쓰임 다중집합
    assert {key(r): r["qa_ids"] for r in a if r["qa_ids"]} == {key(r): r["qa_ids"] for r in cb}
    assert Counter(q for r in a for q in r["qa_ids"]) == Counter(q for r in cb for q in r["qa_ids"])
    # 문답 문서는 자기 원문과 같은 구간 · 원문 줄 문답 0
    ph = {key(r): r["phase"] for r in src}
    assert all(r["phase"] == ph[key(r)] for r in cb)
    assert all(r["qa_tokens"] == 0 and not r["qa_ids"] for r in src)
    assert all(r["text_tokens"] == 0 for r in cb)
    # 차이는 extra_tokens 뿐
    m = _meas(on)["mix.closed_book"]
    tot = lambda d: _meas(d)["mix.tokens_total"]  # noqa: E731
    assert tot(on) - tot(off) == m["extra_tokens"]
    assert m["enabled"] and m["rule"] == "cb-1" and m["share_of_qa_tokens"] == 1.0
    assert m["qa_docs"] == len(cb) and m["docs"] == sum(1 for r in src if r["kind"] == "domain")
    assert _meas(off)["mix.closed_book"] == {"enabled": False}
    assert _meas(off)["mix.adequacy"]["qa"]["closed_book_share"] is None
    assert _meas(on)["mix.adequacy"]["qa"]["closed_book_share"] == 1.0
    # 측정 mix.domain_epochs·mix.qa_attach 는 고르기 결과라 같음
    for k in ("mix.domain_epochs", "mix.qa_attach"):
        assert _meas(on)[k] == _meas(off)[k], k
    bl_on = json.loads((on / "blend.json").read_text(encoding="utf-8"))
    bl_off = json.loads((off / "blend.json").read_text(encoding="utf-8"))
    assert bl_on.pop("closed_book") == {"rule": "cb-1", "order_rule": "sha256-doc-phase-after-1"}
    assert "closed_book" not in bl_off
    from pmodel_mix._vendor import manifest as M  # noqa: PLC0415

    rc_on = M.read_resolved_config(on / M.RESOLVED_CONFIG_NAME)["body"]
    rc_off = M.read_resolved_config(off / M.RESOLVED_CONFIG_NAME)["body"]
    assert rc_on["params"]["closed_book_qa"] is True
    assert "closed_book_qa" not in rc_off["params"]  # 끔 = params 본문에서 빠짐


def _docs_tokens(d: Path) -> dict[tuple[str, int], list[int]]:
    """줄 (데이터셋 순번, index) → 토큰열."""
    import numpy as np  # noqa: PLC0415

    out: dict[tuple[str, int], list[int]] = {}
    for ds in ("main", "anneal"):
        _p, idx = read_index(d / f"data/{ds}.idx")
        mm = np.fromfile(d / f"data/{ds}.bin", dtype="<i4")
        pos = 0
        for i, n in enumerate(idx["lengths"]):
            out[(ds, i)] = mm[pos : pos + n].tolist()
            pos += n
    return out


def test_qa_doc_tokens_are_prefix_items_eos(world: BF.World, on: Path) -> None:
    """문답 문서 = 접두 + 문항(앞 이음 「」)… + EOS — 원문 머리 토큰 줄이 없음."""
    bl = json.loads((on / "blend.json").read_text(encoding="utf-8"))
    pre, eos = bl["bos_prefix_ids"], bl["doc_sep_id"]
    toks = _docs_tokens(on)
    rows = _rows(on)
    src = {r["doc_id"]: (r["dataset"], r["index"]) for r in rows if not r["closed_book"]}
    n = 0
    for r in rows:
        if not r["closed_book"]:
            continue
        t = toks[(r["dataset"], r["index"])]
        assert t[: len(pre)] == pre and t[-1] == eos and len(t) == r["tokens"]
        assert r["tokens"] == len(pre) + 1 + r["qa_tokens"]
        s = toks[src[r["doc_id"]]][len(pre) : len(pre) + 16]
        body = t[len(pre) : -1]
        assert not any(body[i : i + len(s)] == s for i in range(len(body) - len(s) + 1))
        n += 1
    assert n > 0


def test_deterministic_and_resume(tmp_path: Path, on: Path) -> None:
    w = BF.World(tmp_path / "w")
    _v, p = w.with_budget(ON)
    rc, _st, _e = BF.run_blend(
        w, tmp_path / "crash", p, env={"PMODEL_MIX_BREAK": "crash_after_chunks:1"}
    )
    assert rc == 75
    rc, st, err = BF.run_blend(w, tmp_path / "resume", p)
    assert rc == 0, err[-1500:]
    m = mf.read_manifest(w.out / st["binidx"])
    assert m["resumed_from"] is not None
    assert m["content_id"] == mf.read_manifest(on)["content_id"]


def test_recheck_after_commit_passes(on: Path, off: Path) -> None:
    assert blendmix.postcheck(on) == []
    assert blendmix.postcheck(off) == []


# ───────────────────────────── 음성 대조 ─────────────────────────────


def _copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    dst.chmod(0o755)
    for x in dst.rglob("*"):
        x.chmod(0o755 if x.is_dir() else 0o644)
    return dst


def _names(probs: list[tuple[str, str]]) -> set[str]:
    return {n for n, _m in probs}


def test_recount_catches_qa_on_source_row(tmp_path: Path, on: Path) -> None:
    """원문 줄에 문답을 심음(문답 문서의 표지를 지움) → ① 실패."""
    d = _copy(on, tmp_path / "a")
    rows = _rows(d)
    r = next(r for r in rows if r["closed_book"])
    r["closed_book"] = False
    write_jsonl_zst(d / "docs.jsonl.zst", rows)
    probs = blendmix.postcheck(d, out=on.parents[2])
    msgs = [m for n, m in probs if n == "mix.closed_book_recount"]
    assert any("원문 문서인데 문답 토큰" in m for m in msgs), probs


def test_recount_catches_source_in_later_phase(tmp_path: Path, on: Path) -> None:
    """문답 문서의 자기 원문을 모두 뒤 구간으로 옮긴 표지 → ② 실패."""
    d = _copy(on, tmp_path / "b")
    rows = _rows(d)
    cb = next(r for r in rows if r["closed_book"] and r["phase"] == "main")
    for r in rows:
        if r["doc_id"] == cb["doc_id"] and not r["closed_book"]:
            r["phase"] = "anneal"
    write_jsonl_zst(d / "docs.jsonl.zst", rows)
    probs = blendmix.postcheck(d, out=on.parents[2])
    msgs = [m for n, m in probs if n == "mix.closed_book_recount"]
    assert any("같은 구간이나 앞 구간에 없는" in m for m in msgs), probs


def test_recount_catches_source_tokens_in_qa_doc(tmp_path: Path, on: Path) -> None:
    """문답 문서 bin 에 자기 원문 머리 토큰을 심음 → ③ 실패."""
    import numpy as np  # noqa: PLC0415

    d = _copy(on, tmp_path / "c")
    bl = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    pre = len(bl["bos_prefix_ids"])
    rows = _rows(d)
    src = {r["doc_id"]: r for r in rows if not r["closed_book"]}
    starts: dict[str, list[int]] = {}
    for ds in ("main", "anneal"):
        _p, idx = read_index(d / f"data/{ds}.idx")
        acc, st = 0, []
        for n in idx["lengths"]:
            st.append(acc)
            acc += n
        starts[ds] = st
    hit = None
    for r in rows:
        if not r["closed_book"]:
            continue
        s = src[r["doc_id"]]
        w = min(blendmix.CB_WINDOW, s["tokens"] - pre - 1)
        if r["tokens"] - pre - 1 >= w and s["dataset"] == r["dataset"]:
            hit = (r, s, w)
            break
    assert hit is not None
    r, s, w = hit
    p = d / f"data/{r['dataset']}.bin"
    mm = np.fromfile(p, dtype="<i4")
    a0, b0 = starts[s["dataset"]][s["index"]] + pre, starts[r["dataset"]][r["index"]] + pre
    mm[b0 : b0 + w] = mm[a0 : a0 + w]
    p.chmod(0o644)
    mm.tofile(p)
    probs = blendmix.postcheck(d, out=on.parents[2])
    msgs = [m for n, m in probs if n == "mix.closed_book_recount"]
    assert any("원문 머리 토큰 줄" in m for m in msgs), probs


def test_recount_catches_tampered_measure(on: Path, off: Path) -> None:
    m = _meas(on)
    m["mix.closed_book"]["qa_docs"] += 1
    assert "mix.closed_book_recount" in _names(blendmix.postcheck(on, measures=m))
    m2 = _meas(off)
    m2["mix.closed_book"] = {"enabled": True}
    assert "mix.closed_book_recount" in _names(blendmix.postcheck(off, measures=m2))
