# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, S101, E501 — 시험: 필요한 자리의 늦은 import·긴 줄
"""`subset_keep_rate`(D2-0380) — 큰 일반 원천 전체 실행의 결정적 부분집합.

합성 입력만. 순수 함수 단위(경계·보존 문서 힘 남김·옛 모양 유지)와 하위 프로세스 종단(결정성·묶음 통째·표본이 부분집합 안·장부·
승인 비교·postcheck 대조·cross 거부)을 본다. 기대 집합은 구현과 따로 `hashlib` 로 다시 셈한다(독립 자).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import prep_v2_world as W
import pytest
from pmodel_prep import checks, post
from pmodel_prep import clean as CL
from pmodel_prep import measures as MS
from pmodel_prep.cli import body_for
from pmodel_prep.params import PrepParams
from pmodel_prep.shards import read_jsonl_zst

N_PLAIN = 240
N_GROUPS = 40
GROUP_SIZE = 3


def rank(key: str) -> int:
    """구현의 `sample_rank` 와 따로 셈하는 독립 자 — sha256("sample:" + 열쇠) 을 256비트 정수로."""
    return int(hashlib.sha256(("sample:" + key).encode("utf-8")).hexdigest(), 16)


def kept_by(key: str, rate: float) -> bool:
    from fractions import Fraction

    return rank(key) < Fraction(rate) * 2**256


def _docs(d: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in sorted((d / "documents").glob("shard_*.jsonl.zst")):
        out += list(read_jsonl_zst(f))
    return out


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _doc_bytes(d: Path) -> list[bytes]:
    return [f.read_bytes() for f in sorted((d / "documents").glob("shard_*.jsonl.zst"))]


# ───────────────────────── 재료 ─────────────────────────


def plain_docs() -> list[dict[str, Any]]:
    return [
        W.text_doc(f"synth:{i:04d}", f"문서 {i} 번 본문입니다. 충분히 긴 글 {i * 7}.")
        for i in range(N_PLAIN)
    ]


def grouped_docs() -> list[dict[str, Any]]:
    """판례 모양 — 사건(단위) 40 개 × 문서 3 개. 단위 열쇠 = metadata.src.판례정보일련번호."""
    docs = []
    for g in range(N_GROUPS):
        for j in range(GROUP_SIZE):
            docs.append(
                W.text_doc(
                    f"prec:{g:03d}-{j}",
                    f"사건 {g} 의 {j} 번째 부분입니다. 충분히 긴 글 {g * 13 + j}.",
                    doc_kind="precedent",
                    src={"판례정보일련번호": 880000 + g},
                )
            )
    return docs


def _cid(d: Path) -> str:
    return W.mf.read_manifest(d)["content_id"]


def make_world(
    root: Path,
    docs: list[dict[str, Any]],
    *,
    source: str = "synth",
    reserved: list[str] | None = None,
) -> dict[str, Any]:
    out = root / "output"
    out.mkdir(parents=True)
    t = W.text_art(out, f"{source}-text", source, docs)
    inputs = [{"role": "text", "content_id": _cid(t)}]
    units = [W.unit("doc", source, d, policy="exclude_doc") for d in (reserved or [])]
    reg = W.registry_art(out, "reg-study", units, [source], inputs)
    return {"out": out, "text": t, "reg": reg, "root": root, "source": source}


def params_for(
    w: dict[str, Any], rule: dict[str, Any] | None = None, **over: Any
) -> dict[str, Any]:
    out = w["out"]
    return W.clean_raw(
        rule or {"edition": "processed"},
        text=W.put(w["text"], f"art://ingest/{w['source']}-text@approved", out),
        registry=W.put(w["reg"], "art://pbench/reg@approved", out),
        **over,
    )


def sample_run(w: dict[str, Any], params: dict[str, Any], limit: int, tag: str, name: str = "c"):
    sp = {**params, "limit": limit}
    return W.run_prep(w["out"], w["root"] / f"r_{tag}", "clean", sp, name=name)


def full_run(w: dict[str, Any], params: dict[str, Any], tag: str, name: str = "c"):
    """표본(전부 담는 limit) → 승인 값 → 전체. (전체 상태, 전체 산출 경로) — 승인 비교가 부분집합 값도 같다고 보게 같은 params 로."""
    out = w["out"]
    rc, st, err = sample_run(w, params, 10**6, tag + "_s", name)
    assert rc == 0, err
    fp = {**params, "limit": None, "full_run_approval": f"D2-0001@{(out / st['clean']).name}"}
    rc, st, err = W.run_prep(out, w["root"] / f"r_{tag}", "clean", fp, name=name)
    assert rc == 0, err
    return st, out / st["clean"]


# ───────────────────────── 단위 ─────────────────────────


def test_threshold_is_exact_and_rate_one_keeps_everything() -> None:
    assert CL.subset_threshold(1.0) == 2**256
    assert CL.subset_threshold(0.5) == 2**255
    assert CL.subset_threshold(0.25) == 2**254
    # 가장 큰 해시도 비율 1.0 에서는 남는다(정수 비교 — 부동소수 오차 없음)
    assert int("f" * 64, 16) < CL.subset_threshold(1.0)


def test_keep_uses_the_sample_hash_and_forced_keys() -> None:
    plan = CL.SubsetPlan(0.3, CL.subset_threshold(0.3))
    keys = [f"k{i}" for i in range(400)]
    assert [plan.keep(k) for k in keys] == [kept_by(k, 0.3) for k in keys]
    out = next(k for k in keys if not kept_by(k, 0.3))
    plan.forced.add(out)
    assert plan.keep(out)


def test_plan_subset_forces_units_of_registry_docs_and_skips_reading_when_unneeded() -> None:
    docs = [W.text_doc(f"s:{i}", "본문") for i in range(300)]
    off = next(d["id"] for d in docs if not kept_by(d["id"], 0.2))
    on = next(d["id"] for d in docs if kept_by(d["id"], 0.2))
    plan = CL.plan_subset(iter(docs), 0.2, {off, on}, kind="text")
    assert (
        plan.forced == {off, on} and plan.forced_extra == 1
    )  # 비율로 이미 남는 단위는 「더 남긴」 수에 안 셈
    assert plan.keep(off) and plan.keep(on)

    def boom():
        raise AssertionError("보존 문서가 없거나 비율 1.0 이면 입력을 읽지 않아야 함")
        yield  # pragma: no cover

    assert CL.plan_subset(boom(), 0.2, set(), kind="text").forced == set()
    assert CL.plan_subset(boom(), 1.0, {off}, kind="text").forced_extra == 0


def test_grouped_unit_keys_are_forced_as_a_whole() -> None:
    docs = grouped_docs()
    marked = {"prec:005-1"}
    plan = CL.plan_subset(iter(docs), 0.001, marked, kind="text")
    assert plan.forced == {"880005"}
    assert [plan.keep(CL.unit_key(d)[0]) for d in docs if d["id"].startswith("prec:005-")] == [
        True
    ] * 3


def test_subset_filter_is_passthrough_without_plan() -> None:
    docs = plain_docs()[:5]
    assert list(CL.subset_filter(iter(docs), None)) == docs


def test_params_default_none_keeps_old_identity_and_validates_range() -> None:
    raw = W.clean_raw({"edition": "processed"})
    p, f = checks.validate("clean", raw)
    assert p is not None and not f and p.subset_keep_rate is None
    assert (
        "subset_keep_rate" not in body_for(p, "clean")["params"]
    )  # 정체성(params 해시)이 옛 산출물과 같음
    for bad in (0, -0.1, 1.01, "abc"):
        pb, fb = checks.validate("clean", {**raw, "subset_keep_rate": bad})
        assert pb is None and fb and fb[0].item == "params.schema"
    ok, fo = checks.validate("clean", {**raw, "subset_keep_rate": 0.25})
    assert ok is not None and not fo
    assert body_for(ok, "clean")["params"]["subset_keep_rate"] == 0.25
    one, fo1 = checks.validate("clean", {**raw, "subset_keep_rate": 1.0})
    assert one is not None and not fo1


def test_cross_rejects_subset_keep_rate() -> None:
    raw = W.cross_raw({"synth": {"edition": "processed"}}, subset_keep_rate=0.5)
    _p, f = checks.validate("cross", raw)
    assert any(x.item == "params.schema" and "subset_keep_rate" in x.message for x in f)
    _p0, f0 = checks.validate("cross", W.cross_raw({"synth": {"edition": "processed"}}))
    assert not any("subset_keep_rate" in x.message for x in f0)


def test_names_and_measure_shape_are_optional_only_when_set() -> None:
    off = post._expected_names("clean")
    on = post._expected_names("clean", subset=True)
    assert on - off == {"prep.subset"} and "prep.subset" not in off
    assert "prep.subset" in MS.ALL_NAMES and "prep.subset" not in MS.NONDETERMINISTIC
    assert "subset" not in MS.CLEAN_NAMES and "subset" not in MS.COMMON_NAMES
    assert post._subset_info(None, Counter()) is None
    st = Counter({"subset.docs_seen": 9, "subset.docs_kept": 3})
    got = post._subset_info(0.5, st)
    assert got == {
        "keep_rate": 0.5, "docs_seen": 9, "docs_kept": 3, "units_seen": 0, "units_kept": 0, "registry_units_forced": 0,
    }  # fmt: skip


def _sub(**kw: Any) -> dict[str, Any]:
    base = {
        "keep_rate": 0.5,
        "docs_seen": 10,
        "docs_kept": 4,
        "units_seen": 10,
        "units_kept": 4,
        "registry_units_forced": 0,
    }
    return {**base, **kw}  # fmt: skip


def _p(rate: float | None = 0.5, limit: int | None = None) -> PrepParams:
    return PrepParams.model_validate({"subset_keep_rate": rate, "limit": limit})


def test_postcheck_subset_problems_negative_controls() -> None:
    led = {"in": 4}
    assert post._subset_problems(_sub(), _p(), led) == []
    assert post._subset_problems(None, _p(), led)  # 켰는데 키가 없음
    assert post._subset_problems(_sub(docs_kept=5), _p(), led)  # 장부 in 과 다름
    assert post._subset_problems(_sub(keep_rate=0.4), _p(), led)  # 파라미터와 다름
    assert post._subset_problems(_sub(docs_kept=11), _p(), {"in": 11})  # 남긴 수 > 본 수
    assert post._subset_problems(_sub(units_kept=5, docs_kept=4), _p(), led)  # 단위 > 문서
    assert post._subset_problems(_sub(registry_units_forced=5), _p(), led)
    assert post._subset_problems({"keep_rate": 0.5}, _p(), led)  # 키 모자람
    # 표본 실행: 장부 in 은 부분집합 안의 일부(≤ docs_kept)여야 함
    assert post._subset_problems(_sub(), _p(limit=3), {"in": 3}) == []
    assert post._subset_problems(_sub(), _p(limit=3), {"in": 5})


# ───────────────────────── 종단(하위 프로세스) ─────────────────────────


@pytest.fixture(scope="module")
def plain(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """일반 원천(문서 = 단위) 240 문서. 보존 문서 하나는 비율 0.3 으로는 빠지는 문서로 일부러 고른다."""
    docs = plain_docs()
    reserved = next(d["id"] for d in docs if not kept_by(d["id"], 0.3))
    root = tmp_path_factory.mktemp("subset_plain")
    w = make_world(root, docs, reserved=[reserved])
    base_p = params_for(w)
    st0, d0 = full_run(w, base_p, "base")
    return {
        "w": w,
        "docs": docs,
        "reserved": reserved,
        "base_params": base_p,
        "base": d0,
        "base_st": st0,
    }


def test_unset_run_has_old_measure_keys_and_params(plain: dict[str, Any]) -> None:
    d: Path = plain["base"]
    meas = _meas(d)
    assert set(meas) == post._expected_names("clean") and "prep.subset" not in meas
    body = W.mf.read_resolved_config(d / W.mf.RESOLVED_CONFIG_NAME)["body"]
    assert "subset_keep_rate" not in body["params"]
    assert len(_docs(d)) == N_PLAIN and meas["prep.sample"] is None
    assert post.postcheck(d) == []  # 옛 모양 산출물의 단독 재검사가 그대로 통과


def test_rate_keeps_that_fraction_and_matches_independent_hash(plain: dict[str, Any]) -> None:
    w = plain["w"]
    rate = 0.3
    st, d = full_run(w, params_for(w, subset_keep_rate=rate), "r30")
    ids = [r["id"] for r in _docs(d)]
    want = {x["id"] for x in plain["docs"] if kept_by(x["id"], rate)}
    assert plain["reserved"] not in want  # 시험 설계: 보존 문서는 비율로는 빠지는 문서
    assert set(ids) == want | {plain["reserved"]}  # 보존 문서는 힘으로 남음
    frac = len(want) / N_PLAIN
    assert 0.18 <= frac <= 0.42, frac
    meas = _meas(d)
    sub = meas["prep.subset"]
    assert sub == {
        "keep_rate": rate,
        "docs_seen": N_PLAIN,
        "docs_kept": len(ids),
        "units_seen": N_PLAIN,
        "units_kept": len(ids),
        "registry_units_forced": 1,
    }
    led = meas["prep.ledger"]
    assert led["in"] == sub["docs_kept"] == len(ids)  # 건너뛴 단위는 장부 in 에 안 듦
    assert led["in"] + led["created"] == led["out"] + sum(led["dropped"].values())
    assert meas["prep.flow_docs"]["in"] == led["in"]
    assert meas["prep.sample"] is None
    assert post.postcheck(d) == []  # 켠 산출물의 단독 재검사(다시 셈해 대조)
    # 보존 문서에는 보존 표시가 그대로 붙음
    assert meas["prep.reserved_docs"]["reserved_doc"] == 1


def test_two_runs_same_content_id_and_other_workers(plain: dict[str, Any], tmp_path: Path) -> None:
    """결정성: 같은 입력을 다른 출력 루트에서 다시(작업자 수도 다르게) 돌려도 같은 content_id·같은 문서 바이트."""
    w1 = plain["w"]
    _s1, d1 = full_run(w1, params_for(w1, subset_keep_rate=0.3), "det1")
    docs = plain["docs"]
    w2 = make_world(tmp_path / "again", docs, reserved=[plain["reserved"]])
    _s2, d2 = full_run(w2, params_for(w2, subset_keep_rate=0.3, num_workers=3), "det2")
    assert _cid(d1) == _cid(d2)
    assert _doc_bytes(d1) == _doc_bytes(d2)


def test_rate_one_equals_no_subset_except_the_measure(plain: dict[str, Any]) -> None:
    w = plain["w"]
    _st, d1 = full_run(w, params_for(w, subset_keep_rate=1.0), "r100")
    d0: Path = plain["base"]
    assert _doc_bytes(d1) == _doc_bytes(d0)
    m1, m0 = _meas(d1), _meas(d0)
    assert m1["prep.subset"] == {
        "keep_rate": 1.0, "docs_seen": N_PLAIN, "docs_kept": N_PLAIN, "units_seen": N_PLAIN,
        "units_kept": N_PLAIN, "registry_units_forced": 0,
    }  # fmt: skip
    drop = set(MS.NONDETERMINISTIC) | {"prep.subset"}
    assert {k: v for k, v in m1.items() if k not in drop} == {
        k: v for k, v in m0.items() if k not in drop
    }
    assert post.postcheck(d1) == []


def test_limit_sample_is_drawn_inside_the_subset(plain: dict[str, Any]) -> None:
    w = plain["w"]
    rate, limit = 0.3, 12
    rc, st, err = sample_run(w, params_for(w, subset_keep_rate=rate), limit, "lim")
    assert rc == 0, err
    d = w["out"] / st["clean"]
    ids = [r["id"] for r in _docs(d)]
    inside = sorted((x["id"] for x in plain["docs"] if kept_by(x["id"], rate)), key=rank)
    assert ids == sorted(inside[:limit])  # 부분집합 안에서 해시 순 앞 limit 개
    # 해시 순 앞 단위는 정의상 비율 아래라 limit ≤ 남긴 수면 부분집합 없는 표본과 같은 집합(표본 계획이 부분집합을 거쳐도 안 바뀜)
    rc2, st2, _ = sample_run(w, params_for(w), limit, "lim0", name="c0")
    assert rc2 == 0
    assert ids == [r["id"] for r in _docs(w["out"] / st2["clean"])]
    # limit 가 남긴 수보다 크면 부분집합 전부에서 멈춤(부분집합 밖 문서를 채우지 않음)
    rc3, st3, _ = sample_run(w, params_for(w, subset_keep_rate=rate), 10**6, "lim_big", name="c1")
    assert rc3 == 0
    big = {r["id"] for r in _docs(w["out"] / st3["clean"])}
    assert big == set(inside) | {plain["reserved"]}
    meas = _meas(d)
    sub = meas["prep.subset"]
    assert sub["docs_seen"] == N_PLAIN and sub["docs_kept"] == len(inside) + 1  # + 보존 문서 단위
    assert meas["prep.sample"]["limit"] == limit
    assert meas["prep.sample"]["units_in"] == sub["docs_kept"]  # 외삽 분모 = 부분집합 크기
    assert meas["prep.ledger"]["in"] == limit <= sub["docs_kept"]
    assert post.postcheck(d) == []


def test_full_run_approval_requires_same_subset_as_the_sample(plain: dict[str, Any]) -> None:
    w, out = plain["w"], plain["w"]["out"]
    rc, st, err = sample_run(w, params_for(w), 10**6, "ap0", name="c-ap")
    assert rc == 0, err
    fp = {
        **params_for(w, subset_keep_rate=0.3),
        "limit": None,
        "full_run_approval": f"D2-0001@{(out / st['clean']).name}",
    }
    rc, st2, _ = W.run_prep(out, w["root"] / "r_ap_bad", "clean", fp, name="c-ap")
    assert rc == 2 and st2["error_type"] == "full_run_not_approved"
    assert "subset_keep_rate" in st2["message"]


def test_cross_command_refuses_the_param_end_to_end(plain: dict[str, Any]) -> None:
    w = plain["w"]
    raw = W.cross_raw({"synth": {"edition": "processed"}}, subset_keep_rate=0.5)
    rc, st, _ = W.run_prep(w["out"], w["root"] / "r_cross", "cross", raw, name="m")
    assert rc == 2 and st is not None and st["error_type"] == "param_invalid"


def test_grouped_units_stay_whole_and_count_units(tmp_path: Path) -> None:
    docs = grouped_docs()
    w = make_world(tmp_path, docs, source="synthp")
    rate = 0.4
    _st, d = full_run(w, params_for(w, subset_keep_rate=rate), "grp")
    got = Counter(r["id"].split("-")[0] for r in _docs(d))
    want_units = {f"prec:{g:03d}" for g in range(N_GROUPS) if kept_by(str(880000 + g), rate)}
    assert 0 < len(want_units) < N_GROUPS
    assert set(got) == want_units
    assert set(got.values()) == {GROUP_SIZE}  # 단위는 통째로
    sub = _meas(d)["prep.subset"]
    assert sub["units_seen"] == N_GROUPS and sub["units_kept"] == len(want_units)
    assert (
        sub["docs_seen"] == N_GROUPS * GROUP_SIZE
        and sub["docs_kept"] == len(want_units) * GROUP_SIZE
    )
    assert _meas(d)["prep.ledger"]["in"] == sub["docs_kept"]
    assert post.postcheck(d) == []


def test_reserved_doc_forces_its_whole_grouped_unit(tmp_path: Path) -> None:
    docs = grouped_docs()
    rate = 0.4
    g = next(g for g in range(N_GROUPS) if not kept_by(str(880000 + g), rate))
    w = make_world(tmp_path, docs, source="synthp", reserved=[f"prec:{g:03d}-1"])
    _st, d = full_run(w, params_for(w, subset_keep_rate=rate), "grpf")
    got = Counter(r["id"].split("-")[0] for r in _docs(d))
    assert got[f"prec:{g:03d}"] == GROUP_SIZE  # 보존 문서 하나가 든 단위는 통째로 남음
    sub = _meas(d)["prep.subset"]
    assert sub["registry_units_forced"] == 1
    assert post.postcheck(d) == []


# ───────────────────────── 재묶음(regroup) 원천 — 책 하나가 통째로 ─────────────────────────

N_BOOKS = 36
BOOK_PARAS = 4
BOOK_RULE = {
    "edition": "processed",
    "regroup": {
        "subset": "unscramble",
        "key": ["raw_file_id", "src.kdc", "src.published_year", "src.birth_year", "src.jobs"],
        "order": "src.id",
        "min_run": 2,
    },
    "short_paragraph_chars": 20,
}


def book_key(b: int) -> str:
    """독립 자 — 구현과 따로 묶음 열쇠 문자열을 짠다(`regroup:` + 값 묶음의 정규 JSON)."""
    vals = [f"R{b:03d}", "001", 2000, 1950, ["작가"]]
    return "regroup:" + json.dumps(vals, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def book_docs() -> list[dict[str, Any]]:
    docs = []
    for b in range(N_BOOKS):
        for j in range(BOOK_PARAS):
            docs.append(
                W.text_doc(
                    f"b:unscramble:R{b:03d}:{j:02d}",
                    f"책 {b} 의 {j} 번째 문단입니다. 이어지는 글을 충분히 길게 씁니다.",
                    source="b",
                    raw_file_id=f"R{b:03d}",
                    src={
                        "subset": "unscramble",
                        "id": f"BOOK.{b * 100 + j}",
                        "kdc": "001",
                        "published_year": 2000,
                        "birth_year": 1950,
                        "jobs": ["작가"],
                    },
                )
            )
    for k in range(20):  # 재묶음 부분집합이 아닌 문서 — 자기 단위 열쇠
        docs.append(
            W.text_doc(f"b:other:{k:02d}", f"다른 문서 {k} 입니다. 충분히 긴 글 {k * 3}.", source="b",
                       src={"subset": "other"}, raw_file_id=f"R{k % N_BOOKS:03d}")
        )  # fmt: skip
    return docs


def _book_of(doc_id: str) -> str | None:
    return doc_id.split(":")[2] if doc_id.startswith("b:unscramble:") else None


@pytest.fixture(scope="module")
def books(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    docs = book_docs()
    rate = 0.4
    kept = {b for b in range(N_BOOKS) if kept_by(book_key(b), rate)}
    assert 0 < len(kept) < N_BOOKS
    root = tmp_path_factory.mktemp("subset_books")
    off = next(b for b in range(N_BOOKS) if b not in kept)
    w = make_world(root, docs, source="b", reserved=[f"b:unscramble:R{off:03d}:02"])
    return {"w": w, "docs": docs, "rate": rate, "kept": kept, "reserved_book": off}


def test_regroup_key_of_groups_the_book_and_leaves_others_alone() -> None:
    plan = CL.SubsetPlan(0.5, CL.subset_threshold(0.5), regroup=_rule_obj())
    docs = book_docs()
    keys = {d["id"]: plan.key_of(d) for d in docs}
    for b in range(N_BOOKS):
        ks = {keys[f"b:unscramble:R{b:03d}:{j:02d}"] for j in range(BOOK_PARAS)}
        assert ks == {(book_key(b), True)}
    assert keys["b:other:00"] == ("b:other:00", False)  # 재묶음 부분집합 밖: 문서 id 단위
    assert len({k for k, _ in keys.values()}) == N_BOOKS + 20
    # 재묶음 규칙이 없는 원천은 지금과 똑같이 문서 id
    plain = CL.SubsetPlan(0.5, CL.subset_threshold(0.5))
    assert plain.key_of(docs[0]) == (docs[0]["id"], False)
    # md 입력은 언제나 문서 id
    md = CL.SubsetPlan(0.5, CL.subset_threshold(0.5), kind="md", regroup=_rule_obj())
    assert md.key_of(docs[0]) == (docs[0]["id"], False)


def _rule_obj() -> Any:
    from pmodel_prep.params import RegroupRule

    return RegroupRule.model_validate(BOOK_RULE["regroup"])


def test_regroup_books_are_kept_or_skipped_whole(books: dict[str, Any]) -> None:
    w, rate, kept = books["w"], books["rate"], books["kept"]
    st, d = full_run(w, params_for(w, BOOK_RULE, subset_keep_rate=rate), "bk")
    rows = _docs(d)
    per_book: Counter[str] = Counter()
    for r in rows:
        b = _book_of(r["id"].split("#")[0])
        if b is not None:
            per_book[b] += 1
    forced = f"R{books['reserved_book']:03d}"
    want = {f"R{b:03d}" for b in kept} | {forced}  # 보존 문서가 든 책은 통째로 힘으로 남음
    assert set(per_book) == want
    assert set(per_book.values()) == {BOOK_PARAS + 1}  # 문단 전부 + 발췌 한 개(재묶음)
    meas = _meas(d)
    sub = meas["prep.subset"]
    assert sub["units_seen"] == N_BOOKS + 20 and sub["docs_seen"] == N_BOOKS * BOOK_PARAS + 20
    assert sub["registry_units_forced"] == 1
    n_other = sum(1 for r in rows if r["id"].startswith("b:other:"))
    assert sub["docs_kept"] == len(want) * BOOK_PARAS + n_other
    assert sub["units_kept"] == len(want) + n_other
    led = meas["prep.ledger"]
    assert led["in"] == sub["docs_kept"] and led["created"] == len(want)
    assert led["in"] + led["created"] == led["out"] + sum(led["dropped"].values())
    assert meas["prep.regroup_excerpt_docs"] == len(want)
    assert post.postcheck(d) == []


def test_regroup_subset_is_deterministic_across_roots(
    books: dict[str, Any], tmp_path: Path
) -> None:
    w1 = books["w"]
    _s, d1 = full_run(w1, params_for(w1, BOOK_RULE, subset_keep_rate=0.4, num_workers=2), "bd1")
    w2 = make_world(
        tmp_path / "again", books["docs"], source="b",
        reserved=[f"b:unscramble:R{books['reserved_book']:03d}:02"],
    )  # fmt: skip
    _s2, d2 = full_run(w2, params_for(w2, BOOK_RULE, subset_keep_rate=0.4), "bd2")
    assert _cid(d1) == _cid(d2) and _doc_bytes(d1) == _doc_bytes(d2)


def test_regroup_limit_sample_is_drawn_inside_the_subset(books: dict[str, Any]) -> None:
    """표본의 선택 열쇠(문단 단위)와 부분집합의 열쇠(책)가 달라도 표본은 남긴 책 안에서만 고른다."""
    w, rate, kept = books["w"], books["rate"], books["kept"]
    limit = 14
    rc, st, err = sample_run(w, params_for(w, BOOK_RULE, subset_keep_rate=rate), limit, "bl")
    assert rc == 0, err
    d = w["out"] / st["clean"]
    allowed = {f"R{b:03d}" for b in kept} | {f"R{books['reserved_book']:03d}"}
    got_books = {_book_of(r["id"].split("#")[0]) for r in _docs(d)} - {None}
    assert got_books and got_books <= allowed
    # 부분집합 없이 같은 limit 를 주면 남기지 않은 책의 문단이 섞임 — 이 시험이 헛돌지 않음을 보임
    rc0, st0, _ = sample_run(w, params_for(w, BOOK_RULE), limit, "bl0", name="c0")
    assert rc0 == 0
    books0 = {_book_of(r["id"].split("#")[0]) for r in _docs(w["out"] / st0["clean"])} - {None}
    assert books0 - allowed, (
        "부분집합 없는 표본이 이미 남긴 책 안이라 이 시험이 아무것도 못 가림 — limit 를 바꿀 것"
    )
    meas = _meas(d)
    assert meas["prep.ledger"]["in"] <= meas["prep.subset"]["docs_kept"]
    assert post.postcheck(d) == []
