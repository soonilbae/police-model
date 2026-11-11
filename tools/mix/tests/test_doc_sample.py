# SPDX-License-Identifier: Apache-2.0
"""문서 표집(`doc_sample_share`·`doc_sample_seed`, docs/tools/mix.md §16, D2-0425) 시험 — 작은 합성 입력·작은 토크나이저만.

정답은 두 겹: ① 표집 규칙을 테스트 안에서 `hashlib` 로 직접 다시 계산한 값(제품 함수 `rules.doc_sample_value` 를 거치지 않음)
② 표집 도입 전 코드(git bb4c16f)로 같은 합성 입력에 낸 산출 해시(골든 `fixtures/doc_sample_golden.json`).
음성 대조: 장부의 `doc_sample` 칸·blend 의 표집 칸을 지운 사본, 장부 수를 한 건 바꾼 사본, 다른 share 로 다시 재는 검사가 모두 잡힘.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
from pmodel_mix import checks, rules
from pmodel_mix._vendor import manifest as M
from pmodel_mix.cli import body_and_key
from pmodel_mix.params import MixParams
from pmodel_mix.shards import read_jsonl_zst
from pydantic import ValidationError

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "fixtures" / "doc_sample_golden.json"
TIMING = ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full")
SEED = "mix-sample-1"


def _val(seed: str, doc_id: str) -> float:
    """정답 — 규칙 문장 그대로: sha256(f"{seed}:{id}") 앞 8바이트(빅엔디언) ÷ 2^64."""
    return int.from_bytes(hashlib.sha256(f"{seed}:{doc_id}".encode()).digest()[:8], "big") / 2**64


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _cpt(w: CF.World, tag: str, **over: Any) -> Path:
    rc, st, err = CF.run_cpt(w, w.root / f"run-{tag}", name=f"ds-{tag}", **over)
    assert rc == 0, err
    return w.out / st["binidx"]


def _rows(d: Path) -> list[dict[str, Any]]:
    return list(read_jsonl_zst(d / "docs.jsonl.zst"))


def _ids(d: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for r in _rows(d):
        out.setdefault(r["dataset"], []).append(r["doc_id"])
    return out


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _blend(d: Path) -> dict[str, Any]:
    return json.loads((d / "blend.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def qw(tmp_path_factory: pytest.TempPathFactory) -> CF.World:
    return CF.World(tmp_path_factory.mktemp("ds_nobos"))


@pytest.fixture(scope="module")
def base(qw: CF.World) -> Path:
    return _cpt(qw, "base")


@pytest.fixture(scope="module")
def half(qw: CF.World, base: Path) -> Path:
    return _cpt(qw, "half", doc_sample_share=0.5)


# ───────────────────────────── 규칙(순수 함수) ─────────────────────────────


def test_rule_matches_independent_hash_and_boundary():
    for seed, i in (("mix-sample-1", "law:A001"), ("s", "판례:2020다1"), ("", "x")):
        assert rules.doc_sample_value(seed, i) == _val(seed, i)
        assert 0.0 <= rules.doc_sample_value(seed, i) < 1.0
    v = _val(SEED, "alpha:0001")
    assert not rules.doc_sampled_out(v + 1e-12, SEED, "alpha:0001")  # 값 < share 면 남김
    assert rules.doc_sampled_out(v, SEED, "alpha:0001")  # 값 == share 는 뺌(엄격한 <)
    assert rules.doc_sampled_out(v / 2, SEED, "alpha:0001")
    # share 1.0 은 어떤 문서도 안 뺌 — 값이 1.0 으로 반올림되는 경계(앞 8바이트가 전부 1)도 안전해야 함
    assert not any(rules.doc_sampled_out(1.0, SEED, f"d{i}") for i in range(2000))


def test_rule_share_is_close_to_target_and_seed_changes_set():
    ids = [f"doc:{i:06d}" for i in range(20000)]
    for share in (0.05, 0.3, 0.9):
        kept = [i for i in ids if not rules.doc_sampled_out(share, SEED, i)]
        assert abs(len(kept) / len(ids) - share) < 0.015
        assert kept == [i for i in ids if _val(SEED, i) < share]
    a = {i for i in ids if not rules.doc_sampled_out(0.3, "seed-a", i)}
    b = {i for i in ids if not rules.doc_sampled_out(0.3, "seed-b", i)}
    assert a != b and len(a & b) < len(a)
    # 같은 share 를 키우면 남는 집합은 포함 관계(작은 표집 ⊂ 큰 표집)
    small = {i for i in ids if not rules.doc_sampled_out(0.1, SEED, i)}
    big = {i for i in ids if not rules.doc_sampled_out(0.4, SEED, i)}
    assert small < big


# ───────────────────────────── 파라미터 ─────────────────────────────


def _params(qw: CF.World, **over: Any) -> dict[str, Any]:
    """cpt 파라미터 — 차단목록은 `CF.run_cpt` 가 만든 것(`base` 산출이 먼저 돌아 있어야 함)을 씀."""
    return qw.params(derived=[], blocklist=qw.ref(qw.blocklist, "b"), **over)


@pytest.mark.parametrize(
    "bad", [0, 0.0, -0.1, 1.0000001, 2, math.nan, math.inf, -math.inf, "abc", None]
)
def test_share_boundary_rejected(qw, base, bad):
    with pytest.raises(ValidationError):
        MixParams.model_validate(_params(qw, doc_sample_share=bad))


@pytest.mark.parametrize("ok", [1.0, 0.5, 1e-9, 1])
def test_share_boundary_accepted(qw, base, ok):
    assert MixParams.model_validate(_params(qw, doc_sample_share=ok)).doc_sample_share == ok


def test_seed_must_be_nonempty_string_and_unknown_key_rejected(qw, base):
    with pytest.raises(ValidationError):
        MixParams.model_validate(_params(qw, doc_sample_seed=""))
    with pytest.raises(ValidationError):
        MixParams.model_validate(_params(qw, doc_sample_seed=7))
    with pytest.raises(ValidationError):
        MixParams.model_validate(_params(qw, doc_sample_shares=0.5))
    p = MixParams.model_validate(_params(qw))
    assert p.doc_sample_share == 1.0 and p.doc_sample_seed == SEED


def test_precheck_rejects_bad_share_with_exit_2(qw):
    rc, _st, err = CF.run_cpt(qw, qw.root / "run-bad", name="ds-bad", doc_sample_share=0)
    assert rc == 2 and "doc_sample_share" in err


def test_params_identity_unchanged_at_share_1(qw, base):
    """share 1.0 이면 seed 가 무엇이든 params 본문·키가 표집 도입 전 꼴과 같음 — 본문에 두 키가 없음. 켜지면 둘 다 들어가 키가 갈림."""
    default = MixParams.model_validate(_params(qw))
    same = MixParams.model_validate(_params(qw, doc_sample_share=1.0, doc_sample_seed="other"))
    b0, k0 = body_and_key(default, "L")
    b1, k1 = body_and_key(same, "L")
    assert b0 == b1 and k0 == k1
    assert "doc_sample_share" not in b0["params"] and "doc_sample_seed" not in b0["params"]
    on = MixParams.model_validate(_params(qw, doc_sample_share=0.5))
    b2, k2 = body_and_key(on, "L")
    assert b2["params"]["doc_sample_share"] == 0.5 and b2["params"]["doc_sample_seed"] == SEED
    assert k2 != k0
    other_seed = MixParams.model_validate(_params(qw, doc_sample_share=0.5, doc_sample_seed="z"))
    assert body_and_key(other_seed, "L")[1] != k2  # seed 가 다르면 다른 산출물(캐시 키)


# ───────────────────────────── 기본값 바이트 불변 ─────────────────────────────


def test_default_output_bytes_equal_pre_sampling_golden(qw, base):
    """표집 도입 전 코드의 산출과 파일별 해시가 같음 — blend 에 표집 칸이 없고, 장부 dropped 가 옛 닫힌 목록 그대로."""
    gold = json.loads(GOLDEN.read_text(encoding="utf-8"))["files"]
    got = {
        p.relative_to(base).as_posix(): _sha(p)
        for p in sorted(base.rglob("*"))
        if p.is_file()
        and p.name not in ("measures.json", "manifest.json")
        and p.relative_to(base).as_posix()
        not in ("logs/run_context.json", "logs/measures_meaning.json")
    }
    m = _meas(base)
    for k in TIMING:
        m.pop(k)
    got["measures.json(timing 제외)"] = hashlib.sha256(
        (json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    ).hexdigest()
    got["manifest.params_hash"] = json.loads((base / "manifest.json").read_text())["params_hash"]
    assert got == gold
    assert "doc_sample" not in _blend(base) and "doc_sample" not in _meas(base)["mix.ledger"]
    assert set(_meas(base)["mix.ledger"]["dropped"]) == set(rules.DROP_REASONS)
    assert checks.postcheck(base) == []


def test_explicit_share_1_reuses_the_default_artifact(qw, base):
    """share=1.0 을 명시(seed 는 아무 값)해도 같은 산출물 — 같은 키라 새로 만들지 않고 재사용."""
    rc, st, err = CF.run_cpt(
        qw, qw.root / "run-one", name="ds-base", doc_sample_share=1.0, doc_sample_seed="whatever"
    )
    assert rc == 0, err
    assert st["cached"] == {"binidx": True} and qw.out / st["binidx"] == base


# ───────────────────────────── 표집한 산출 ─────────────────────────────


def test_sampled_docs_are_exactly_the_hash_rule_over_survivors(base, half):
    """남은 문서 = 제외 규칙을 통과한 문서(표집 안 한 산출) 중 독립 계산 값 < share 인 것, 순서·내용은 그대로."""
    b, h = _ids(base), _ids(half)
    assert set(b) == set(h)
    n_b = sum(map(len, b.values()))
    n_h = sum(map(len, h.values()))
    assert 0 < n_h < n_b
    for name in b:
        assert h[name] == [i for i in b[name] if _val(SEED, i) < 0.5]  # 부분 수열(순서 보존)
    # 남은 문서의 토큰 길이는 표집 안 한 산출의 같은 문서와 같음(문서 단위로 자를 뿐 본문은 안 바뀜)
    tok_b = {(r["dataset"], r["doc_id"]): r["tokens"] for r in _rows(base)}
    assert all(tok_b[(r["dataset"], r["doc_id"])] == r["tokens"] for r in _rows(half))
    assert checks.postcheck(half) == []


def test_ledger_identity_and_record(base, half):
    lb, lh = _meas(base)["mix.ledger"], _meas(half)["mix.ledger"]
    assert lh["doc_sample"] == {"share": 0.5, "seed": SEED}
    assert set(lh["dropped"]) == set(rules.DROP_REASONS) | {"doc_sample"}
    assert lh["in"] == lb["in"]  # 입력 문서 수는 같음
    assert lh["in"] == lh["out"] + sum(lh["dropped"].values())
    assert lh["dropped"]["doc_sample"] == lb["out"] - lh["out"] > 0
    for k in rules.DROP_REASONS:  # 제외가 먼저 — 표집이 다른 사유의 셈을 바꾸지 않음
        assert lh["dropped"][k] == lb["dropped"][k]
    for k, v in lh["by_input"].items():
        assert v["in"] == v["out"] + sum(v["dropped"].values()), k
        assert set(v["dropped"]) == set(rules.DROP_REASONS) | {"doc_sample"}
    assert (
        sum(v["dropped"]["doc_sample"] for v in lh["by_input"].values())
        == lh["dropped"]["doc_sample"]
    )
    assert _blend(half)["doc_sample"] == {"share": 0.5, "seed": SEED}
    assert lh["out"] == len(_rows(half))
    assert _meas(half)["mix.tokens_total"] < _meas(base)["mix.tokens_total"]


def test_excluded_docs_never_reach_the_sample_count(qw, base):
    """제외 규칙에 걸린 문서(보존 문서·제외 라벨·제외 원천)는 표집 값이 어떻든 doc_sample 로 세지 않고 원래 사유로만 셈."""
    tiny = _cpt(qw, "tiny", doc_sample_share=1e-9)  # 거의 모두 표집으로 빠짐
    lt, lb = _meas(tiny)["mix.ledger"], _meas(base)["mix.ledger"]
    assert lt["out"] == 0 and _rows(tiny) == []
    for k in rules.DROP_REASONS:
        assert lt["dropped"][k] == lb["dropped"][k]
    assert lt["dropped"]["doc_sample"] == lb["out"]
    assert lt["in"] == lt["out"] + sum(lt["dropped"].values())
    assert checks.postcheck(tiny) == []


def test_same_doc_set_across_tokenizers_workers_and_corpus_order(tmp_path, half):
    """같은 seed 면 토크나이저(BOS 접두가 다른 둘)·일꾼 수 설정·입력 순서와 무관하게 같은 문서 집합."""
    gw = CF.World(tmp_path / "bos", bos=True)
    g = _cpt(gw, "half-bos", doc_sample_share=0.5, num_workers=3)
    assert _ids(g) == _ids(half)  # 문서 id 도 순서도 같음
    assert _meas(g)["mix.tokens_total"] != _meas(half)["mix.tokens_total"]  # 토크나이저는 정말 다름
    assert _blend(g)["bos_prefix_ids"] and not _blend(half)["bos_prefix_ids"]
    names = tuple(reversed(list(gw.cleans)))
    r = _cpt(gw, "half-rev", doc_sample_share=0.5, names=names)
    assert {k: set(v) for k, v in _ids(r).items()} == {k: set(v) for k, v in _ids(g).items()}


def test_different_seed_gives_a_different_set(qw, half):
    other = _cpt(qw, "half-b", doc_sample_share=0.5, doc_sample_seed="mix-sample-2")
    assert _ids(other) != _ids(half)
    assert _blend(other)["doc_sample"]["seed"] == "mix-sample-2"
    assert checks.postcheck(other) == []


def test_sampling_is_deterministic_across_runs(tmp_path, half):
    """두 번 돌려(새 작업 공간) 산출 파일 해시가 같음."""
    w2 = CF.World(tmp_path / "again")
    d2 = _cpt(w2, "half", doc_sample_share=0.5)
    for rel in ("docs.jsonl.zst", "blend.json", "data/alpha-clean.bin", "data/beta-clean.bin"):
        assert _sha(d2 / rel) == _sha(half / rel), rel


# ───────────────────────────── 음성 대조 ─────────────────────────────


def _copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def test_postcheck_negative_controls(qw, half, tmp_path):
    out = qw.out
    assert checks.postcheck(half, out=out) == []

    def names(d: Path, **kw: Any) -> set[str]:
        return {n for n, _m in checks.postcheck(d, out=out, **kw)}

    meas = _meas(half)
    # ① 장부에서 doc_sample 칸을 지움(사유 목록·표집 기록 둘 다)
    m1 = copy.deepcopy(meas)
    del m1["mix.ledger"]["doc_sample"]
    assert "mix.ledger_closure" in names(half, measures=m1)
    m2 = copy.deepcopy(meas)
    for v in (m2["mix.ledger"], *m2["mix.ledger"]["by_input"].values()):
        del v["dropped"]["doc_sample"]
    assert "mix.ledger_closure" in names(half, measures=m2)
    # ② 표집으로 뺀 수를 한 건 바꿈 → 항등식(in = out + Σ dropped)이 깨짐
    m3 = copy.deepcopy(meas)
    m3["mix.ledger"]["dropped"]["doc_sample"] += 1
    assert "mix.ledger_closure" in names(half, measures=m3)
    # ③ blend 의 표집 기록을 지움·바꿈
    d4 = _copy(half, tmp_path / "neg4")
    b = _blend(d4)
    del b["doc_sample"]
    (d4 / "blend.json").write_text(
        json.dumps(b, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    assert "binidx.blend_json" in names(d4)
    # ④ 기록된 share 와 다른 share 로 재검사(0.9 로 거짓 주장) → 넣은 문서 목록이 규칙 재적용과 다름
    body_params = dict(M.read_resolved_config(half / M.RESOLVED_CONFIG_NAME)["body"]["params"])
    assert body_params["doc_sample_share"] == 0.5
    body_params["doc_sample_share"] = 0.9
    got = names(half, params_raw=body_params)
    assert {"binidx.docs_listed", "mix.ledger_closure", "binidx.blend_json"} <= got


def test_count_rejects_sampling_and_default_still_counts(qw):
    rc, st, err = CF.run_count(
        qw.out, qw.root / "run-cnt", qw.params(num_workers=1, doc_sample_share=0.5), name="ds-cnt"
    )
    assert rc == 2 and "doc_sample_share" in err and "cpt" in err
    rc, st, err = CF.run_count(
        qw.out, qw.root / "run-cnt1", qw.params(num_workers=1), name="ds-cnt1"
    )
    assert rc == 0, err


def test_derived_tasks_are_not_sampled(world):
    """학습 과제(derived) 입력은 표집하지 않음 — 정제 문서만 줄고, 과제 기록 수·장부 칸은 그대로."""
    rc, st, err = world.run(name="vslice-ds", run="ds-half", doc_sample_share=0.5)
    assert rc == 0, err
    half = world.out / st["binidx"]
    base = world.out / world.result[1]["binidx"]
    hb, hh = _ids(base), _ids(half)
    derived = [d["name"] for d in _blend(half)["datasets"] if d["parent_role"] == "derived"]
    assert derived
    for name in derived:
        assert hh[name] == hb[name]
    led = _meas(half)["mix.ledger"]
    assert all(
        v["dropped"]["doc_sample"] == 0
        for k, v in led["by_input"].items()
        if k.startswith("derived")
    )
    assert led["dropped"]["doc_sample"] > 0 and checks.postcheck(half, out=world.out) == []
