# SPDX-License-Identifier: Apache-2.0
"""mix 판 9 보강 회차 MX-ps(docs/tools/mix.md §33) — 구현자 최소 자기 시험.

① 경찰 출제 법령 가상 몫(사람 결정 D2-0628 ①): 목록 파일 경로·sha 를 받으면 법령 과제(source law · family norm 또는 calc — 조율자 선택
D2-0639 ①, §33.6) 가운데 법령ID 가 목록 안인 기록을 경찰 몫으로 셈 · 입력 기록 불변 · measure mix.police_statute(갈래별 by_family 포함) ·
시작 전 params.police_statute_list·params.share_tags_known
② 지시학습 입력끼리 조상 관계·같은 id 를 시작 전에 거부(inputs.ids_disjoint — D2-0631).
계약·골든·넓은 음성 대조는 test-engineer 몫 — 여기는 「돌고, 거부해야 할 때 거부한다」까지.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import census_fixture as CF
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import sftmix
from pmodel_mix.shards import iter_shards, write_sharded

LIST_PATH = "recipes/police/clean_tables/police_statute_ids.tsv"
TAG = sftmix.POLICE_STATUTE_TAG
IN_LIST, OUT_LIST = "000030", "999999"  # 목록 안(정보통신망법) · 목록 밖(없는 ID)
N_LAW = 12


def _sha() -> str:
    return "sha256:" + hashlib.sha256((S.REPO / LIST_PATH).read_bytes()).hexdigest()


def law_rows(tags: list[str] | None = None) -> list[dict[str, Any]]:
    """법령 조문 과제 12 — 짝수 번호는 목록 안 법령, 홀수는 목록 밖(source_doc_id = law:<ID 6 자리>…)."""
    rows = []
    for n in range(N_LAW):
        lid = IN_LIST if n % 2 == 0 else OUT_LIST
        rows.append(S.sft_record("law", 300 + n, doc=f"law:{lid}2023:{n:04d}", tags=tags))
    return rows


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> S.World:
    w = S.World(tmp_path_factory.mktemp("ps"))
    docs = [
        CF.make_doc("law", n, source_id=f"law:{IN_LIST if n % 2 == 0 else OUT_LIST}2023")
        for n in range(N_LAW)
    ]
    w.clean2 = CF.make_clean(w.out, "sft-clean-law", docs, w.reg0, per_shard=60)  # type: ignore[attr-defined]
    w.law = S.make_sft(w.out, "trainset-law-sft", law_rows(), w.clean2, w.reg0)  # type: ignore[attr-defined]
    return w


def ps_params(w: S.World, *, path: str | None = LIST_PATH, sha: str | None = None, extra: list[str] | None = None,
              human: list[Path] | None = None) -> dict[str, Any]:  # fmt: skip
    over: dict[str, Any] = {}
    if extra is not None:
        over["sft.mix.police_share_extra_targets"] = extra
    if path is not None:
        over["sft.mix.police_statute_ids_path"] = path
    if sha is not None:
        over["sft.mix.police_statute_ids_sha256"] = sha
    p = w.params(S.config_views(over))
    p["human"] = [w.ref(h) for h in (human or [w.human, w.law])]  # type: ignore[attr-defined]
    if extra is not None:
        p["police_share_extra"] = extra
    if path is not None:
        p["police_statute_ids_path"] = path
    if sha is not None:
        p["police_statute_ids_sha256"] = sha
    return p


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str], list[str]]:
    assert st is not None
    fs = st.get("failures") or []
    return st["error_type"], [x["item"] for x in fs], [x["message"] for x in fs]


def test_statute_list_parses_real_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(S.REPO)

    class P:
        police_statute_ids_path = LIST_PATH
        police_statute_ids_sha256 = _sha()

    ids, info, probs = sftmix.statute_list(P)
    assert probs == [] and ids is not None and len(ids) == 164 and info["ids"] == 164
    assert IN_LIST in ids and OUT_LIST not in ids
    meta = {"source": "law", "source_doc_id": f"law:{IN_LIST}2023", "task": {"family": "norm"}}
    assert sftmix.statute_hit(meta, ids)
    assert sftmix.statute_hit({**meta, "task": {"family": "calc"}}, ids)  # 기간 계산(§33.6)
    assert not sftmix.statute_hit({**meta, "task": {"family": "regulation"}}, ids)  # 생성 갈래 아님
    assert not sftmix.statute_hit({**meta, "task": {"family": "reading"}}, ids)
    assert not sftmix.statute_hit({**meta, "task": {}}, ids)  # 갈래 없음
    assert not sftmix.statute_hit(
        {**meta, "task": {"family": "calc"}, "source_doc_id": f"law:{OUT_LIST}2023"}, ids
    )  # 목록 밖 기간 계산
    assert not sftmix.statute_hit({**meta, "source": "admrul"}, ids)
    assert not sftmix.statute_hit({**meta, "source_doc_id": f"law:{OUT_LIST}2023"}, ids)


def test_statute_counts_as_police_and_records_unchanged(
    world: S.World, monkeypatch: pytest.MonkeyPatch
) -> None:
    rc0, st0, err0 = S.run_sft(world, world.root / "base", ps_params(world, path=None))
    assert rc0 == 0, err0
    m0 = _meas(world.out / st0["mixed"])
    assert m0["mix.police_statute"] == {
        "applied": False, "tag": TAG, "list": None, "input_records": None, "output_records": None, "by_input": {},
        "by_family": None,
    }  # fmt: skip
    rc, st, err = S.run_sft(world, world.root / "ps", ps_params(world, sha=_sha(), extra=[TAG]))
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    ms = m["mix.police_statute"]
    assert ms["applied"] and ms["list"] == {"path": LIST_PATH, "sha256": _sha(), "ids": 164}
    assert ms["input_records"] == N_LAW // 2 and ms["by_input"] == {
        "generated[0]": 0,
        "human[0]": 0,
        "human[1]": N_LAW // 2,
    }
    rows = list(iter_shards(d / "records"))
    hit = [r for r in rows if r["meta"]["source_doc_id"].startswith(f"law:{IN_LIST}")]
    miss = [r for r in rows if r["meta"]["source_doc_id"].startswith(f"law:{OUT_LIST}")]
    assert ms["output_records"] == len(hit) > 0
    assert ms["by_family"] == {
        "input": {"norm": N_LAW // 2, "calc": 0},
        "output": {"norm": len(hit), "calc": 0},
    }
    assert all(r["meta"]["mix"]["police"] for r in hit) and not any(
        r["meta"]["mix"]["police"] for r in miss
    )
    # 입력 기록 그대로(가상 몫 이름은 기록에 쓰지 않음 — trainset 불변)
    assert all(TAG not in (r["meta"]["task"].get("share_tags") or []) for r in rows)
    assert m["mix.shares"]["police"]["numerator"] >= m0["mix.shares"]["police"]["numerator"]
    # 실행 열쇠: 목록을 받지 않은 실행은 본문에 칸이 없음(판 9 본문과 같은 꼴)
    b0 = mf.read_resolved_config(world.out / st0["mixed"] / mf.RESOLVED_CONFIG_NAME)["body"][
        "params"
    ]
    assert "police_statute_ids_path" not in b0 and "police_statute_ids_sha256" not in b0
    monkeypatch.chdir(S.REPO)  # 목록 파일 = 저장소 뿌리(실행 위치) 기준
    assert sftmix.postcheck(d, out=world.out) == []


def test_postcheck_catches_measure_tamper(world: S.World, monkeypatch: pytest.MonkeyPatch) -> None:
    rc, st, err = S.run_sft(world, world.root / "ps2", ps_params(world, sha=_sha(), extra=[TAG]))
    assert rc == 0, err
    d = world.out / st["mixed"]
    m = _meas(d)
    m["mix.police_statute"]["output_records"] += 1
    monkeypatch.chdir(S.REPO)
    probs = sftmix.postcheck(d, out=world.out, measures=m)
    assert any(n == "mix.shares_recount" and "mix.police_statute" in msg for n, msg in probs), probs


@pytest.mark.parametrize(
    ("case", "kw", "item"),
    [
        ("sha_wrong", {"sha": "sha256:" + "0" * 64, "extra": [TAG]}, "params.police_statute_list"),
        ("sha_missing", {"extra": [TAG]}, "params.police_statute_list"),
        (
            "path_abs",
            {"path": "/etc/hosts", "sha": "0" * 64, "extra": [TAG]},
            "params.police_statute_list",
        ),
        ("tag_not_in_lists", {"extra": None}, "params.share_tags_known"),
        ("tag_without_list", {"path": None, "extra": [TAG]}, "params.share_tags_known"),
    ],
)
def test_statute_precheck_negative(
    world: S.World, case: str, kw: dict[str, Any], item: str
) -> None:
    kw = {"sha": _sha(), **kw} if case in ("tag_not_in_lists",) else kw
    rc, st, _err = S.run_sft(
        world, world.root / f"neg-{case}", ps_params(world, **kw), precheck_only=True
    )
    et, items, msgs = _fail(st)
    assert rc == 2 and et == "param_invalid" and item in items, (case, items, msgs)


def test_reserved_tag_in_input_rejected(world: S.World) -> None:
    bad = S.make_sft(
        world.out, "trainset-law-sft-tagged", law_rows(tags=[TAG]), world.clean2, world.reg0
    )  # type: ignore[attr-defined]
    p = ps_params(world, sha=_sha(), extra=[TAG], human=[world.human, bad])
    rc, st, _err = S.run_sft(world, world.root / "neg-reserved", p, precheck_only=True)
    et, items, msgs = _fail(st)
    assert rc == 2 and "params.share_tags_known" in items, (items, msgs)


def calc_rows() -> list[dict[str, Any]]:
    """기간 계산·다른 갈래 법령 기록 7 — 목록 안 기간 계산 3 · 목록 밖 기간 계산 2 · 목록 안 다른 갈래(regulation) 2.
    id 는 law_rows 와 겹치지 않게 400 번대, 원천 문서는 world 의 clean2 문서(짝수 = 목록 안)."""
    plan = [
        ("calc", 0),
        ("calc", 2),
        ("calc", 4),
        ("calc", 1),
        ("calc", 3),
        ("regulation", 6),
        ("regulation", 8),
    ]
    return [
        S.sft_record(
            "law", 400 + i, family=fam, form="date" if fam == "calc" else "open",
            doc=f"law:{IN_LIST if m % 2 == 0 else OUT_LIST}2023:{m:04d}",
        )
        for i, (fam, m) in enumerate(plan)
    ]  # fmt: skip


def test_statute_includes_calc_by_family(world: S.World, monkeypatch: pytest.MonkeyPatch) -> None:
    """§33.6 — 목록 안 기간 계산(calc)은 가상 몫, 목록 밖 기간 계산·다른 갈래는 아님. measure by_family 를 갈래별로 셈."""
    calc = S.make_sft(world.out, "trainset-law-calc-sft", calc_rows(), world.clean2, world.reg0)  # type: ignore[attr-defined]
    p = ps_params(world, sha=_sha(), extra=[TAG], human=[world.human, world.law, calc])  # type: ignore[attr-defined]
    rc, st, err = S.run_sft(world, world.root / "ps-calc", p)
    assert rc == 0, err
    d = world.out / st["mixed"]
    ms = _meas(d)["mix.police_statute"]
    assert ms["by_input"] == {
        "generated[0]": 0,
        "human[0]": 0,
        "human[1]": N_LAW // 2,
        "human[2]": 3,
    }
    assert ms["input_records"] == N_LAW // 2 + 3
    assert ms["by_family"]["input"] == {"norm": N_LAW // 2, "calc": 3}
    rows = [r for r in iter_shards(d / "records") if r["meta"]["source"] == "law"]

    def _in(r: dict[str, Any]) -> bool:
        return r["meta"]["source_doc_id"].startswith(f"law:{IN_LIST}")

    fam = lambda r: r["meta"]["task"]["family"]  # noqa: E731
    calc_in = [r for r in rows if fam(r) == "calc" and _in(r)]
    calc_out = [r for r in rows if fam(r) == "calc" and not _in(r)]
    other_in = [r for r in rows if fam(r) == "regulation" and _in(r)]
    norm_in = [r for r in rows if fam(r) == "norm" and _in(r)]
    assert calc_in and calc_out and other_in, "재료가 산출에 뽑혀야 판정을 볼 수 있음"
    assert all(r["meta"]["mix"]["police"] for r in calc_in + norm_in)
    assert not any(r["meta"]["mix"]["police"] for r in calc_out + other_in)
    assert ms["by_family"]["output"] == {"norm": len(norm_in), "calc": len(calc_in)}
    assert ms["output_records"] == len(norm_in) + len(calc_in)
    monkeypatch.chdir(S.REPO)
    assert sftmix.postcheck(d, out=world.out) == []
    # 음성 대조: 갈래별 산출 셈을 바꾸면 사후 재셈이 잡음
    m = _meas(d)
    m["mix.police_statute"]["by_family"]["output"]["calc"] += 1
    probs = sftmix.postcheck(d, out=world.out, measures=m)
    assert any(n == "mix.shares_recount" and "mix.police_statute" in msg for n, msg in probs), probs


# ───────────────────────────── ② 입력끼리 겹침(D2-0631) ─────────────────────────────


def test_same_ids_in_two_inputs_rejected(world: S.World) -> None:
    """지난 대량 산출과 같은 문항을 다시 낸 추가 산출을 함께 받는 꼴 — 같은 id 가 두 입력에(지금까지는 사후 record.id_unique 에서야 실패)."""
    dup = S.make_sft(world.out, "trainset-law-sft-again", law_rows()[:4], world.clean2, world.reg0)  # type: ignore[attr-defined]
    p = ps_params(world, path=None, human=[world.human, world.law, dup])  # type: ignore[attr-defined]
    rc, st, _err = S.run_sft(world, world.root / "neg-dup", p, precheck_only=True)
    et, items, msgs = _fail(st)
    assert rc == 2 and et == "input_invalid" and "inputs.ids_disjoint" in items, (items, msgs)
    assert any("4 건" in m for m in msgs), msgs


def test_ancestor_input_rejected(world: S.World) -> None:
    """한 입력이 다른 입력의 조상(부모·자식) — id 가 달라도 시작 전 거부."""
    law = world.law  # type: ignore[attr-defined]
    rows = [{**r, "id": r["id"].replace("sft:", "sft2:")} for r in law_rows()]
    child = CF.commit_art(
        world.out,
        tool="trainset",
        name="trainset-law-sft-child",
        type_="sft_jsonl",
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(world.clean2)["content_id"]},  # type: ignore[attr-defined]
            {"role": "registry", "content_id": mf.read_manifest(world.reg0)["content_id"]},
            {"role": "source", "content_id": mf.read_manifest(law)["content_id"]},
        ],
        write=lambda q: write_sharded(q / "records", sorted(rows, key=lambda r: r["id"]), 40),
        params={
            "share_tags_known": S.POLICE_TAGS,
            "refs": [
                S.X.ref(world.out, d, k)
                for d, k in ((world.clean2, "c"), (world.reg0, "r"), (law, "s"))
            ],  # type: ignore[attr-defined]
        },
    )
    p = ps_params(world, path=None, human=[world.human, law, child])
    rc, st, _err = S.run_sft(world, world.root / "neg-anc", p, precheck_only=True)
    et, items, msgs = _fail(st)
    assert rc == 2 and "inputs.ids_disjoint" in items and any("조상" in m for m in msgs), (
        items,
        msgs,
    )
