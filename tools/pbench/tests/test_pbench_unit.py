# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""pbench 자기 시험(구현 손) — 합성 상류로 ids·holdout 단독 실행, 결정성, 표본 바닥, 사본·선언 대조.

계약 수용 시험(PB-01~15)·음성 대조의 정본은 test-engineer 의 tools/pbench/tests/test_*_te*.py 다. 여기는 구현이 선 것을 보이는 최소 몫.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pbench_testlib import REPO, chain_to_candidates, ids_params, ref, run
from pmodel_pbench import _frame as F
from pmodel_pbench import articles, holdout, norm, toolspec, units
from pmodel_pbench import typechecks as T

PB = REPO / "tools/pbench/src/pmodel_pbench"
DV = REPO / "tools/derive/src/pmodel_derive"


def _units(out: Path) -> dict[str, dict]:
    d = Path(out) / ref(out, "pbench", "id-registry-v0")["path"][len("<output>/") :]
    return {u["unit_id"]: u for u in F.iter_shards(d / "units")}


def _measures(out: Path, tool: str, name: str) -> dict:
    d = Path(out) / ref(out, tool, name)["path"][len("<output>/") :]
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["_frame.py", "typechecks.py", "articles.py"])
def test_shared_modules_identical(name):
    assert (PB / name).read_bytes() == (DV / name).read_bytes(), (
        f"{name} 의 pbench·derive 사본이 다르다"
    )


def test_boundary_names_match_types_toml():
    from pmodel_core import spec  # noqa: PLC0415

    reg = spec.default_registry()
    for ty, names in T.BOUNDARY.items():
        assert set(reg.boundary_checks(ty)) == set(names), ty


def test_enum_copies_match_types_toml():
    import tomllib  # noqa: PLC0415

    doc = tomllib.loads(
        (REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]
    assert tuple(doc["id_registry"]["enums"]["reason"]) == T.UNIT_REASONS
    assert tuple(doc["id_registry"]["enums"]["train_policy"]) == T.TRAIN_POLICIES
    assert tuple(doc["clean_text_jsonl"]["enums"]["relevance_tier"]) == T.RELEVANCE_TIERS
    assert tuple(doc["clean_text_jsonl"]["enums"]["quality_bucket"]) == T.QUALITY_BUCKETS
    assert tuple(doc["text_jsonl"]["enums"]["triage_flags"]) == T.TRIAGE_FLAGS
    assert tuple(doc["qa_jsonl"]["enums"]["kind"]) == T.QA_KINDS


def test_toolspec_parameters_and_copies():
    assert toolspec.compare() == []
    assert toolspec.copies_diff() == []


def test_unit_rules_fields_in_sources_toml():
    import tomllib  # noqa: PLC0415

    src = tomllib.loads((REPO / "recipes/police/sources.toml").read_text(encoding="utf-8"))
    have = {(f["doc_kind"], f["field"]) for k in ("law", "precedent") for f in src[k]["id_fields"]}
    assert set(units.UNIT_RULES.items()) <= have


def test_norm1():
    assert norm.norm("「가상 치안」법,  제3조?") == norm.norm("「가상치안」 법 제3조")
    assert norm.norm("ABC") == norm.norm("abc")
    assert norm.norm("가") == norm.norm("가")  # NFD 입력
    assert norm.key_question_answer("q", "a") != norm.key_question("q")


def test_dangi_and_ranges():
    assert units.convert_date(42901015) == (19571015, "dangi")
    assert units.convert_date(None) == (None, "undated")
    assert units.convert_date(18001010)[1] == "out_of_range"


def test_articles_judge_variants():
    text = "\n".join(
        [
            "# 법",
            "",
            "## 제1조(목적)",
            "",
            "가",
            "",
            "## 제2조 (갑)",
            "",
            "나",
            "",
            "## 제3조",
            "",
            "삭제 <2024>",
            "",
            "## 제4조의2(을)",
            "",
            "다",
            "",
            "## 제5조(병)",
            "",
            "## 제6조(정)",
            "",
            "라",
            "",
            "## 제7조(무)",
            "",
            "마",
        ]
    )
    got = {a.key: a.reason for a in articles.judge(text)}
    assert got == {
        "제1조": "generic_title",
        "제2조": None,
        "제3조": "no_title",
        "제4조의2": None,
        "제5조": "deleted",
        "제6조": None,
        "제7조": None,
    }


def test_ids_on_fixture(fresh, tmp_path):
    rc, st, log = run("pbench", "ids", ids_params(fresh), fresh, tmp_path / "r")
    assert rc == 0, log
    assert st["state"] == "completed" and st["id_registry"].startswith("pbench/id-registry-v0/")
    u = _units(fresh)
    assert {k for k, v in u.items() if v["reason"] == "time_split"} == {
        "doc:prec:990001",
        "doc:prec:990012",
    }
    assert u["doc:prec:990002"]["reason"] == "group_closure"  # 원심이 같은 법원
    assert "doc:prec:990003" not in u  # 같은 번호 다른 법원
    assert "doc:prec:990011" not in u  # 단기 연호 → 1957
    law1 = [k for k in u if k.startswith("item:law:9900012025010199001#")]
    law2 = [k for k in u if k.startswith("item:law:9900022025020199002#")]
    assert len(law1) == 5 and len(law2) == 1  # 경찰 소관 5, 아닌 법령 1
    assert not any(k.startswith("doc:law:") for k in u)  # 항목 보존이 문서로 번지지 않음
    m = _measures(fresh, "pbench", "id-registry-v0")
    assert m["pbench.dangi_converted"] == 1 and m["pbench.undated"] == 2
    assert F.ledger_closure_problems(m["pbench.ledger"]) == []


def test_ids_deterministic_and_seed(upstream_root, tmp_path):
    cids = []
    for i, seed in enumerate((0, 0, 7)):
        root = tmp_path / f"r{i}"
        shutil.copytree(upstream_root, root)
        out = root / "output"
        rc, _st, log = run("pbench", "ids", ids_params(out, seed=seed), out, tmp_path / f"run{i}")
        assert rc == 0, log
        cids.append(ref(out, "pbench", "id-registry-v0")["content_id"])
    assert cids[0] == cids[1]
    assert cids[0] != cids[2]


def test_ids_sample_floor(fresh, tmp_path):
    rc, st, log = run("pbench", "ids", ids_params(fresh, limit=1), fresh, tmp_path / "r")
    assert rc == 0, log
    m = _measures(fresh, "pbench", "id-registry-v0")
    by = m["pbench.units"]["by_reason"]
    assert (
        by["time_split"] >= 1
        and by["item_sample"] >= 1
        and m["pbench.police_stratum"]["items"] >= 1
    )
    assert m["pbench.sample"]["limit"] == 1 and m["pbench.extrapolated_full"] is not None


def test_ids_rejects_unimplemented_policy(fresh, tmp_path):
    rc, st, _ = run(
        "pbench",
        "ids",
        ids_params(fresh, source_doc_policy="remove_held_out"),
        fresh,
        tmp_path / "r",
    )
    assert rc == 2 and st["error_type"] == "param_value_not_implemented"
    assert not (fresh / "pbench").exists()


def test_holdout_on_fixture(fresh, tmp_path):
    cands = chain_to_candidates(fresh, tmp_path)
    p = {
        "candidates": cands,
        "registry": ref(fresh, "pbench", "id-registry-v0"),
        "position": "balanced_cyclic",
    }
    rc, st, log = run("pbench", "holdout", p, fresh, tmp_path / "r-ho")
    assert rc == 0, log
    suites = {}
    for t in ("easy", "main"):
        d = fresh / st[f"suite_{t}"]
        suites[t] = list(F.iter_shards(d / "items"))
        assert json.loads((d / "access.json").read_text())["tier"] == t
    ge = {r["group_id"] for r in suites["easy"]}
    gm = {r["group_id"] for r in suites["main"]}
    assert not ge & gm
    allrows = suites["easy"] + suites["main"]
    assert {r["exposure"]["source_text"] for r in allrows if r["task"] == "article_number"} == {
        "in_training"
    }
    assert {r["exposure"]["source_text"] for r in allrows if r["task"] == "holding_polarity"} == {
        "held_out"
    }
    bl = fresh / st["blocklist"]
    der = list(F.iter_shards(bl / "derived"))
    # 판 2 — 문항마다 question·question_answer 둘 + 제목이 있는 문항의 title_answer(같은 열쇠는 한 줄)
    title_keys = {
        norm.key_title_answer(r["title"], r["answer"]["text"]) for r in allrows if r.get("title")
    }
    assert len(der) == 2 * len(allrows) + len(title_keys)
    assert {r["key"] for r in der if r["kind"] == "title_answer"} == title_keys
    # 결정성: 같은 입력 두 번 → 같은 content_id(두 번째는 캐시 재사용)
    rc2, st2, _ = run("pbench", "holdout", p, fresh, tmp_path / "r-ho2")
    assert rc2 == 0 and st2["cached"] == {"suite_easy": True, "suite_main": True, "blocklist": True}
    assert {k: st2[k] for k in ("suite_easy", "suite_main", "blocklist")} == {
        k: st[k] for k in ("suite_easy", "suite_main", "blocklist")
    }


def test_holdout_rejects_sealed_tier(fresh, tmp_path):
    cands = chain_to_candidates(fresh, tmp_path)
    p = {
        "candidates": cands,
        "registry": ref(fresh, "pbench", "id-registry-v0"),
        "position": "balanced_cyclic",
        "tiers": ["gate_once"],
    }
    rc, st, _ = run("pbench", "holdout", p, fresh, tmp_path / "r")
    assert rc == 2 and st["error_type"] == "param_value_not_implemented"
    assert not list((fresh / "pbench").glob("suite-*"))


def test_place_keeps_relative_order():
    it = {
        "prompt": {
            "question": "q",
            "options": [{"text": "a", "key": 0}, {"text": "b", "key": 1}, {"text": "c", "key": 2}],
        },
        "answer": {"choice_index": 0, "text": "a"},
    }
    got = holdout.place(it, 2)
    assert [o["text"] for o in got["prompt"]["options"]] == ["b", "c", "a"] and got["answer"][
        "choice_index"
    ] == 2


def test_ledger_closure_negative():
    assert F.ledger_closure_problems({"in": 3, "out": 1, "dropped": {"x": 1}})  # 3 ≠ 1 + 1 을 잡음


def test_ids_rejects_overlapping_unit_keys(fresh, tmp_path):
    p = ids_params(fresh)
    p["text"] = [p["text"][0], p["text"][0]]  # 같은 원천을 두 번 — 단위 열쇠가 겹침
    rc, st, _ = run("pbench", "ids", p, fresh, tmp_path / "r")
    assert rc == 2 and {f["item"] for f in st["failures"]} >= {
        "inputs.unit_keys_disjoint",
        "inputs.one_source_each",
    }


def test_precheck_only_failure_writes_precheck_json(fresh, tmp_path):
    rc, st, _ = run(
        "pbench",
        "ids",
        ids_params(fresh, source_doc_policy="remove_held_out"),
        fresh,
        tmp_path / "r",
        extra=["--precheck-only"],
    )
    assert rc == 2 and st is None  # status.json 은 쓰지 않음
    doc = json.loads((tmp_path / "r" / "precheck.json").read_text(encoding="utf-8"))
    assert (
        doc["error_type"] == "param_value_not_implemented"
        and doc["exit_code"] == 2
        and doc["failures"]
    )


def test_sample_extrapolation_shape(fresh, tmp_path):
    rc, _st, log = run("pbench", "ids", ids_params(fresh, limit=1), fresh, tmp_path / "r")
    assert rc == 0, log
    m = _measures(fresh, "pbench", "id-registry-v0")
    ef, s = m["pbench.extrapolated_full"], m["pbench.sample"]
    assert ef["basis"] == {
        "by": "단위",
        "ratio": s["units_in"] / s["units_taken"],
        "inherited": False,
    }
    assert ef["memory_rule"] == "holds_units"
    ratio = ef["basis"]["ratio"]
    want_wall = ef["fixed_seconds"] + (m["pbench.wall_seconds"] - ef["fixed_seconds"]) * ratio
    want_rss = ef["fixed_rss_mb"] + (m["pbench.peak_rss_mb"] - ef["fixed_rss_mb"]) * ratio
    assert abs(ef["wall_seconds"] - want_wall) <= 0.01
    assert abs(ef["peak_rss_mb"] - max(m["pbench.peak_rss_mb"], want_rss)) <= 1.0


def test_fixed_share_is_not_multiplied():
    """판 2 PB-20 — 고정 100초에 표본 101초, 비율 1000 이면 전체는 1,100초. 표본 시간 전체에 비율을 곱하면 101,000."""
    out = F.sample_measures(
        prefix="pbench",
        sample={"units_in": 1000, "units_taken": 1},
        inputs=[],
        by="단위",
        memory_rule="holds_units",
        t0=0.0,
        fixed_seconds=100,
        fixed_rss_mb=500,
        now=101,
        rss_mb=501,
    )
    ef = out["pbench.extrapolated_full"]
    assert ef["wall_seconds"] == 1100
    assert ef["peak_rss_mb"] == 1500
    assert ef["basis"]["by"] == "단위"


def test_title_answer_key_ignores_statute_name():
    """판 2 PB-16·17 — 제목과 정답이 같으면 법령 이름이 달라도 열쇠가 같고, 질문 열쇠와는 갈린다."""
    a = "제18조"
    k1 = norm.key_title_answer("수사의 개시", a)
    k2 = norm.key_title_answer("수사의 개시", a)
    other = norm.key_title_answer("수사의 종결", a)
    q1 = norm.key_question("경찰수사규칙에서 수사의 개시를 정한 조문은 무엇입니까?")
    q2 = norm.key_question("해양경찰수사규칙에서 수사의 개시를 정한 조문은 무엇입니까?")
    assert k1 == k2 and k1 != other and q1 != q2
    assert k1 != norm.key_question_answer("수사의 개시", a)


def test_missing_title_adds_no_title_answer_row():
    rows, collisions, missing = holdout.derived_layer(
        [
            {
                "id": "a",
                "task": "statute",
                "prompt": {"question": "경찰수사규칙에서 수사의 개시를 정한 조문은?"},
                "answer": {"text": "제18조"},
                "title": "수사의 개시",
            },
            {
                "id": "b",
                "task": "statute",
                "prompt": {"question": "해양경찰수사규칙에서 수사의 개시를 정한 조문은?"},
                "answer": {"text": "제18조"},
                "title": "수사의 개시",
            },
            {
                "id": "c",
                "task": "other",
                "prompt": {"question": "제목 없는 문항"},
                "answer": {"text": "예"},
            },
        ]
    )
    kinds = [r["kind"] for r in rows]
    assert kinds.count("title_answer") == 1 and collisions == 1
    assert missing == {"other": 1}
