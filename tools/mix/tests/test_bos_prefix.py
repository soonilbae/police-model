# SPDX-License-Identifier: Apache-2.0
"""문서 머리 BOS 접두(판 5, docs/tools/mix.md §15, D2-0419) 시험 — 작은 가짜 입력·작은 토크나이저만(실모델·GPU 없음).

토크나이저 둘: ① BOS 를 후처리기로 붙이는 것(`CF.World(bos=True)` — 접두 `[<|bos|> id]`, Gemma 꼴) ② 안 붙이는 것(기본 — 접두 `[]`, Qwen 꼴).
정답은 두 겹: 토크나이저에서 직접 잰 접두와 문서별 토큰(`Tokenizer.encode`) · 판 4 코드(git ee240da)로 같은 합성 입력에 낸 산출 해시(골든 `fixtures/bos_prefix_golden.json`).
음성 대조: 접두를 뺀 사본·blend 접두를 지운 사본이 `binidx.bos_prefixed` 에 잡힘, census 의 접두 칸을 지운 사본이 `census.tokenizer_line` 에 잡힘.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from array import array
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
from pmodel_mix import binidx as B
from pmodel_mix import census, checks

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "fixtures" / "bos_prefix_golden.json"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _dump(obj: Any) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


@pytest.fixture(scope="module")
def gw(tmp_path_factory: pytest.TempPathFactory) -> CF.World:
    """BOS 를 붙이는 토크나이저 세계(접두 비지 않음)."""
    return CF.World(tmp_path_factory.mktemp("bos_world"), bos=True)


@pytest.fixture(scope="module")
def qw(tmp_path_factory: pytest.TempPathFactory) -> CF.World:
    """BOS 를 안 붙이는 토크나이저 세계(접두 `[]` — 판 4 와 같은 합성 입력·토크나이저)."""
    return CF.World(tmp_path_factory.mktemp("nobos_world"))


@pytest.fixture(scope="module")
def g_cpt(gw: CF.World) -> dict[str, Any]:
    rc, st, err = CF.run_cpt(gw, gw.root / "run-cpt")
    assert rc == 0, err
    d = gw.out / st["binidx"]
    return {
        "status": st,
        "dir": d,
        "blend": json.loads((d / "blend.json").read_text()),
        "measures": json.loads((d / "measures.json").read_text()),
    }


@pytest.fixture(scope="module")
def g_count(gw: CF.World) -> dict[str, Any]:
    rc, st, err = CF.run_count(
        gw.out, gw.root / "run-count", gw.params(num_workers=1), name="bos-count"
    )
    assert rc == 0, err
    return {"status": st, "dir": gw.out / st["census"], "census": CF.load_census(gw.out, st)}


def _prefix(w: CF.World) -> list[int]:
    return list(w.tokenizer().encode("", add_special_tokens=True).ids)


def test_fixture_tokenizers_differ_in_prefix(gw, qw):
    """시험 재료 확인 — BOS 후처리기가 있는 쪽만 접두가 비지 않음(본문 인코딩은 둘 다 접두 없음)."""
    p = _prefix(gw)
    assert len(p) == 1 and gw.tokenizer().token_to_id("<|bos|>") == p[0]
    assert _prefix(qw) == []
    assert gw.tokenizer().encode("경찰", add_special_tokens=False).ids[:1] != p


def test_prefix_inserted_once_at_every_document_head(gw, g_cpt):
    """모든 문서 = 접두 + 본문 + EOS, 접두는 문서마다 한 번(본문에 BOS id 가 또 나오지 않음). 본문 토큰 수는 `mix.retokenize`(표본 재계산)가 따로 대조."""
    pre = _prefix(gw)
    d, blend = g_cpt["dir"], g_cpt["blend"]
    assert blend["bos_prefix_ids"] == pre
    eos = blend["doc_sep_id"]
    n_docs = 0
    for ds in blend["datasets"]:
        _probs, idx = B.read_index(d / f"{ds['path']}.idx")
        raw = array("i")
        raw.frombytes((d / f"{ds['path']}.bin").read_bytes())
        for ptr, n in zip(idx["pointers"], idx["lengths"], strict=True):
            doc = list(raw[ptr // 4 : ptr // 4 + n])
            assert doc[: len(pre)] == pre and doc[-1] == eos
            assert doc.count(pre[0]) == 1  # 한 번만
            n_docs += 1
    assert n_docs == sum(ds["docs"] for ds in blend["datasets"]) > 0


def test_cpt_postcheck_counts_prefix_in_tokens(gw, g_cpt):
    """tokens = 본문 토큰 + 문서 수 × (접두 + EOS) — `mix.tokens_per_char` 는 본문만(= 접두·EOS 를 뺀 값)."""
    pre = _prefix(gw)
    m = g_cpt["measures"]
    for name, ds in m["mix.datasets"].items():
        if ds["chars"]:
            assert m["mix.tokens_per_char"][name] == round(
                (ds["tokens"] - ds["docs"] * (len(pre) + 1)) / ds["chars"], 4
            )
        else:
            assert m["mix.tokens_per_char"][name] is None


def test_census_tokens_equal_cpt_tokens_with_bos(gw, g_cpt, g_count):
    """census tokens_kept = tokens_text + docs_kept × (접두 + 1), cpt 의 mix.tokens_total·데이터셋별 토큰과 같음(census.json 에 접두 기록)."""
    pre = _prefix(gw)
    c = g_count["census"]
    assert c["tokenizer"]["bos_prefix_ids"] == pre
    t = c["totals"]
    assert t["tokens_kept"] == t["tokens_text"] + t["docs_kept"] * (len(pre) + 1)
    assert g_cpt["measures"]["mix.tokens_total"] == t["tokens_kept"]
    for name, ds in g_cpt["measures"]["mix.datasets"].items():
        assert ds["tokens"] == c["by_input"][name]["tokens_kept"]
    meas = json.loads((g_count["dir"] / "measures.json").read_text())
    assert meas["mix.tokens_total"] == t["tokens_kept"]


def test_empty_prefix_bytes_unchanged(qw):
    """접두가 빈 토크나이저의 산출은 판 4 코드(git ee240da)와 bin·idx·문서 목록·샤드 줄이 바이트 같고, blend.json·census.json 은 새 칸(`bos_prefix_ids: []`)만 다름."""
    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))
    rc, st, err = CF.run_cpt(qw, qw.root / "run-cpt")
    assert rc == 0, err
    d = qw.out / st["binidx"]
    got = {
        p.relative_to(d).as_posix(): _sha(p)
        for p in sorted(d.rglob("*"))
        if p.is_file() and (p.suffix in (".bin", ".idx") or p.name == "docs.jsonl.zst")
    }
    blend = json.loads((d / "blend.json").read_text())
    assert blend.pop("bos_prefix_ids") == []  # 새 칸은 적되 비어 있음
    got["blend.json"] = hashlib.sha256(_dump(blend)).hexdigest()
    assert got == gold["cpt_files"]
    assert (
        json.loads((d / "measures.json").read_text())["mix.tokens_total"]
        == gold["cpt_tokens_total"]
    )
    rc, st, err = CF.run_count(
        qw.out, qw.root / "run-count", qw.params(num_workers=1), name="nobos-count"
    )
    assert rc == 0, err
    c = qw.out / st["census"]
    cj = json.loads((c / "census.json").read_text())
    assert cj["tokenizer"].pop("bos_prefix_ids") == []
    got_c = {
        "census.json": hashlib.sha256(_dump(cj)).hexdigest(),
        "shards.jsonl.zst": _sha(c / "shards.jsonl.zst"),
    }
    assert got_c == gold["census_files"]


def _copy_binidx(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def test_binidx_bos_check_negative_control(gw, g_cpt):
    """접두를 뺀 사본(문서 첫 토큰을 바꿈)·blend 접두를 지운 사본이 `binidx.bos_prefixed` 에 잡힘. 손대지 않은 사본은 그 검사에 걸리지 않음."""
    base = g_cpt["dir"]

    def bos_probs(d: Path) -> list[str]:
        return [m for n, m in checks.postcheck(d, out=gw.out) if n == "binidx.bos_prefixed"]

    assert bos_probs(base) == []
    # ① 첫 데이터셋 첫 문서의 접두 토큰을 EOS 로 덮어씀(길이·idx 는 그대로 — 접두만 빠진 모양)
    d1 = _copy_binidx(base, gw.root / "neg1")
    first = g_cpt["blend"]["datasets"][0]
    bp = d1 / f"{first['path']}.bin"
    raw = bytearray(bp.read_bytes())
    raw[0:4] = array("i", [g_cpt["blend"]["doc_sep_id"]]).tobytes()
    bp.write_bytes(bytes(raw))
    got = bos_probs(d1)
    assert got and "시작하지 않는 문서 1" in got[0], got
    # ② blend 가 접두를 비었다고 적음(문서에는 접두가 있음) — 입력 tokenizer 에서 다시 얻은 접두와 다름
    d2 = _copy_binidx(base, gw.root / "neg2")
    blend = json.loads((d2 / "blend.json").read_text())
    blend["bos_prefix_ids"] = []
    (d2 / "blend.json").write_text(json.dumps(blend, indent=2, sort_keys=True) + "\n")
    got = bos_probs(d2)
    assert got and "입력 tokenizer 의 접두" in got[0], got
    # ③ 칸이 아예 없음(판 4 이전 모양) — 접두가 비지 않은 토크나이저에서는 같은 이유로 잡힘
    d3 = _copy_binidx(base, gw.root / "neg3")
    blend = json.loads((d3 / "blend.json").read_text())
    del blend["bos_prefix_ids"]
    (d3 / "blend.json").write_text(json.dumps(blend, indent=2, sort_keys=True) + "\n")
    got = bos_probs(d3)
    assert got and "칸 없음" in got[0], got


def test_retokenize_check_sees_missing_prefix(gw, g_cpt):
    """`mix.retokenize` 도 접두 포함 형태와 대조 — 접두를 뺀 사본은 이 검사에도 잡힘(독립 자)."""
    d = _copy_binidx(g_cpt["dir"], gw.root / "neg-retok")
    first = g_cpt["blend"]["datasets"][0]
    bp = d / f"{first['path']}.bin"
    raw = bytearray(bp.read_bytes())
    raw[0:4] = array("i", [0]).tobytes()
    bp.write_bytes(bytes(raw))
    names = {n for n, _m in checks.postcheck(d, out=gw.out)}
    assert "mix.retokenize" in names


def test_census_postcheck_negative_controls(gw, g_count):
    """census 의 접두 칸을 지우거나 tokens_kept 를 접두 없는 식으로 맞춘 사본이 잡힘."""
    base = g_count["dir"]
    assert census.postcheck(base, out=gw.out) == []
    # ① 접두 칸이 빈 목록으로 바뀜(입력 tokenizer 의 접두 [bos] 와 다름)
    d1 = gw.root / "neg-census1"
    shutil.copytree(base, d1)
    c = json.loads((d1 / "census.json").read_text())
    c["tokenizer"]["bos_prefix_ids"] = []
    (d1 / "census.json").write_text(_dump(c).decode())
    names = {n for n, _m in census.postcheck(d1, out=gw.out)}
    assert "census.tokenizer_line" in names
    # ② 접두를 세지 않은 판 4 식 tokens_kept(= tokens_text + docs_kept) — 닫힘 검사가 잡음
    d2 = gw.root / "neg-census2"
    shutil.copytree(base, d2)
    c = json.loads((d2 / "census.json").read_text())
    t = c["totals"]
    t["tokens_kept"] = t["tokens_text"] + t["docs_kept"]
    (d2 / "census.json").write_text(_dump(c).decode())
    probs = census.postcheck(d2, out=gw.out)
    assert any(n == "census.sums_closed" and "tokens_kept" in m for n, m in probs), probs


def test_old_census_without_prefix_field_reads_as_empty(qw):
    """판 4 의 census(접두 칸 없음)는 빈 접두로 읽어 접두가 빈 토크나이저에서는 통과."""
    rc, st, err = CF.run_count(
        qw.out, qw.root / "run-count-old", qw.params(num_workers=1), name="nobos-count-old"
    )
    assert rc == 0, err
    d = qw.root / "old-census"
    shutil.copytree(qw.out / st["census"], d)
    c = json.loads((d / "census.json").read_text())
    del c["tokenizer"]["bos_prefix_ids"]
    (d / "census.json").write_text(_dump(c).decode())
    names = {n for n, _m in census.postcheck(d, out=qw.out)}
    assert not names & {"census.tokenizer_line", "census.sums_closed", "mix.count_recount"}, names
