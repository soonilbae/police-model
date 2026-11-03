# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""세로 한 줄 종단 시험 VL-01~12(docs/design/vertical-slice.md §A12) — test-engineer.

합성 상류(make_upstream) 위에서 열 단계를 도구 단독 실행(protocol 1)으로 차례로 돌림(vslice_lib.Chain).
GPU 단계(6 baseline·9 cpt·10 track)가 드는 것은 @pytest.mark.gpu, 나머지는 slow.
spine 의 레시피 경로(실제 `pmodel run --limit` — S1 표본 사슬·plan_stage 권리 차단·S1b·알림)는 test_vslice_spine_path.py.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import make_upstream as mu
import pytest
import vslice_lib as V
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[2]
DATA_TOOLS = ("pbench", "prep", "derive", "mix", "ckpt")


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("vl_up")))


def _gpu() -> None:
    if not V.gpu_ok():
        pytest.skip("GPU 없음(nightly 시험)")


def _type_of(out: Path, cid: str) -> str | None:
    from pmodel_core import registry

    d = registry.find_dir(out, cid)
    return V.manifest(d)["type"] if d else None


def _lineage(out: Path, d: Path) -> dict[str, list[str]]:
    """parents 를 역할 → [타입] 으로."""
    res: dict[str, list[str]] = {}
    for p in V.manifest(d)["parents"]:
        res.setdefault(p["role"], []).append(_type_of(out, p["content_id"]))
    return {k: sorted(v) for k, v in res.items()}


#: A0 표 — 산출물(단계·역할) → (타입, parents 역할 → 타입들)
A0 = {
    "ids": ("id_registry", {"text": ["text_jsonl"] * 4}),
    "clean": ("clean_text_jsonl", {"text": ["text_jsonl"], "registry": ["id_registry"]}),
    "bench": (
        "bench_candidates",
        {"clean": ["clean_text_jsonl"], "registry": ["id_registry"], "marks": ["clean_marks"]},
    ),
    "suite": ("eval_suite", {"candidates": ["bench_candidates"] * 2, "registry": ["id_registry"]}),
    "blocklist": (
        "blocklist",
        {"candidates": ["bench_candidates"] * 2, "registry": ["id_registry"]},
    ),
    "checkpoint": ("checkpoint_hf", {"tokenizer": ["tokenizer_line"]}),
    "tokenizer": ("tokenizer_line", {}),
    "train": (
        "training_jsonl",
        {"clean": ["clean_text_jsonl"], "registry": ["id_registry"], "marks": ["clean_marks"]},
    ),
    "binidx": (
        "binidx",
        {
            "corpus": ["clean_text_jsonl"] * 3,
            "derived": ["training_jsonl"] * 2,
            "registry": ["id_registry"],
            "blocklist": ["blocklist"],
            "tokenizer": ["tokenizer_line"],
            "marks": ["clean_marks"],
        },
    ),
    "final": ("checkpoint_native", {"train": ["binidx"], "init": ["checkpoint_hf"]}),
    "trace": ("train_trace", {"train": ["binidx"], "init": ["checkpoint_hf"]}),
    "baseline": ("eval_results", {"suite": ["eval_suite"], "model": ["checkpoint_hf"]}),
    "track": ("eval_results", {"suite": ["eval_suite"], "model_native": ["checkpoint_native"]}),
}


def _data_artifacts(ch) -> dict[str, list[Path]]:
    h = ch.holdout()
    return {
        "ids": [ch.ids()],
        "clean": [ch.clean(s) for s in ("law", "precedent", "admrul")],
        "bench": [ch.bench(s) for s in ("law", "precedent")],
        "suite": [h.need("suite_easy"), h.need("suite_main")],
        "blocklist": [h.need("blocklist")],
        "checkpoint": [ch.checkpoint()],
        "tokenizer": [ch.tokenizer()],
        "train": [ch.train(s) for s in ("law", "precedent")],
        "binidx": [ch.mix()],
    }


def _check_a0(ch, arts: dict[str, list[Path]]) -> list[str]:
    probs = []
    tools = {
        "ids": "pbench",
        "clean": "prep",
        "bench": "derive",
        "suite": "pbench",
        "blocklist": "pbench",
        "checkpoint": "ckpt",
        "tokenizer": "ckpt",
        "train": "derive",
        "binidx": "mix",
        "final": "cpt",
        "trace": "cpt",
        "baseline": "eval",
        "track": "eval",
    }
    for step, dirs in arts.items():
        ty, par = A0[step]
        for d in dirs:
            probs += [f"{step} {d.name}: verify_dir {p}" for p in mf.verify_dir(d)]
            if V.manifest(d)["type"] != ty:
                probs.append(f"{step}: type {V.manifest(d)['type']} ≠ {ty}")
            if _lineage(ch.out, d) != {k: sorted(v) for k, v in par.items()}:
                probs.append(f"{step}: parents {_lineage(ch.out, d)} ≠ A0 {par}")
            r = V.run_postcheck(tools[step], d, out=ch.out)
            if r.rc != 0:
                probs.append(f"{step}: 단독 postcheck 실패 rc={r.rc} {r.log[-300:]}")
    return probs


@pytest.mark.slow
def test_vl_01_data_chain_lineage(ch) -> None:
    """VL-01(데이터 단계 1·2·3·4·5·7·8): 모든 산출물이 manifest·postcheck 통과, parents 사슬이 A0 표(역할·타입)와 같음."""
    probs = _check_a0(ch, _data_artifacts(ch))
    assert probs == [], "\n".join(probs)


@pytest.mark.slow
def test_vl_01_negative_parent_role_removed(ch, tmp_path) -> None:
    """VL-01 음성 대조: clean 의 parent 역할 registry 를 지운 manifest → 하류(derive) precheck 가 거부."""
    clean = ch.clean("law")
    parents = [p for p in V.manifest(clean)["parents"] if p["role"] != "registry"]
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        clean,
        lambda p: None,
        name="law-clean-noreg-parent",
        fields={"parents": parents},
        out=ch.out,
    )
    r = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", clean=V.art(bad)),
        out=ch.out,
        outputs={"candidates": "vl01-neg"},
    )
    print("음성 대조(parent 역할 지움):", r.rc, r.failure_items())
    assert r.rc == 2 and not V.name_dirs(ch.out, "derive", "vl01-neg"), r.brief()


@pytest.mark.gpu
def test_vl_01_full_chain(ch) -> None:
    """VL-01(열 단계 전부): GPU 단계까지 A0 사슬."""
    _gpu()
    arts = _data_artifacts(ch)
    cp = ch.cpt_run()
    arts |= {
        "final": [cp.need("final")],
        "trace": [cp.need("trace")],
        "baseline": [ch.evaluate("baseline", t) for t in ("main", "easy")],
        "track": [ch.evaluate("track", t) for t in ("main", "easy")],
    }
    probs = _check_a0(ch, arts)
    assert probs == [], "\n".join(probs)


def _closure_problems(docs: dict[str, dict]) -> list[str]:
    """VL-02: 각 [[consumes]] 타입을 내는 [[produces]] 가 일곱 도구 + ingest 안에 있고(타입 그래프 폐포),
    생산자 postcheck ⊇ 그 타입 boundary_checks(소비 요구 포함)."""
    from pmodel_core import spec
    from pmodel_testing import toolspec

    reg = spec.load_types(V.TYPES)
    produced = {p["type"] for d in docs.values() for p in d.get("produces", [])}
    probs = []
    for name, d in docs.items():
        for c in d.get("consumes", []):
            if not any(reg.is_a(t, c["type"]) for t in produced):
                probs.append(f"{name}: consumes {c['type']} 를 내는 도구 없음")
        probs += [f"{name}: {p}" for p in toolspec.postcheck_coverage(d, reg, name)]
    return probs


def _tool_docs() -> dict[str, dict]:
    import tomllib

    out = {}
    for t in ("ingest", "pbench", "prep", "derive", "mix", "ckpt", "cpt", "eval"):
        p = REPO / "tools" / t / "tool.toml"
        if not p.is_file():
            pytest.fail(f"제품 없음 — tools/{t}/tool.toml(구현 전)", pytrace=False)
        with open(p, "rb") as f:
            out[t] = tomllib.load(f)
    return out


@pytest.mark.slow
def test_vl_02_type_graph_closure() -> None:
    """VL-02: 각 단계 consumes 타입 = 앞 단계 produces 타입(types.toml 이름 그대로), 모든 소비 요구 ⊆ 생산자 postcheck.
    음성 대조: 생산자 postcheck 에서 소비자 요구 하나를 뺀 tool.toml → 같은 검사(계약 시험 postcheck_coverage)가 잡음."""
    docs = _tool_docs()
    assert _closure_problems(docs) == []
    bad = copy.deepcopy(docs)
    prod = next(p for p in bad["pbench"]["produces"] if p["type"] == "id_registry")
    prod["postcheck"] = [x for x in prod["postcheck"] if x != "group.closed"]
    probs = _closure_problems(bad)
    print("음성 대조(요구 하나 뺌):", probs[:2])
    assert any("group.closed" in p for p in probs)


@pytest.mark.slow
def test_vl_03_registered_units_do_not_leak(ch, tmp_path) -> None:
    """VL-03: derive train 의 모든 레코드에 대해 (source_doc_id, unit_key) ∉ exclude_item 단위, source_doc_id ∉ exclude_doc 단위.
    음성 대조: 단위 하나를 지운 registry 사본으로 정제·파생한 train → 독립 대조가 누출을 잡고, 원래 registry 로 mix precheck 가 거부."""
    units = V.registry_units(ch.ids()).values()
    items = {(u["doc_id"], u["item_key"]) for u in units if u["train_policy"] == "exclude_item"}
    docs = {u["doc_id"] for u in units if u["train_policy"] == "exclude_doc"}
    for s in ("law", "precedent"):
        for r in V.rows(ch.train(s), "records"):
            m = r["meta"]
            assert (m["source_doc_id"], m["unit_key"]) not in items and m[
                "source_doc_id"
            ] not in docs, r["id"]
    victim = V.leak_victim(
        ch.up, ch.ids()
    )  # 다른 보존 항목의 오답 조가 아닌 것(지워도 ⑧ 로 빠지지 않게)

    def drop(p: Path) -> None:
        us = [u for u in V.rows(p, "units") if (u["doc_id"], u["item_key"]) != victim]
        V.write_rows(p, "units", us)
        rj = V.read_json(p / "registry.json")
        rj["counts"]["item_sample"] -= 1
        (p / "registry.json").write_text(
            json.dumps(rj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    reg2 = V.recommit(ch.ids(), drop, name="id-registry-vl03", out=ch.out)
    cl = V.run_tool(
        "prep",
        "clean",
        ch.clean_params("law", registry=V.art(reg2)),
        out=ch.out,
        outputs={"clean": "law-clean-vl03"},
    )
    tr = V.run_tool(
        "derive",
        "train",
        ch.derive_params("law", clean=V.art(cl.need("clean")), registry=V.art(reg2)),
        out=ch.out,
        outputs={"training": "law-train-vl03"},
    )
    leaked = [
        r["id"]
        for r in V.rows(tr.need("training"), "records")
        if (r["meta"]["source_doc_id"], r["meta"]["unit_key"]) in items
    ]
    assert leaked, "음성 대조 재료가 안 생김 — 지운 단위의 학습 레코드가 있어야 함"
    p = ch.mix_params(derived=[V.art(tr.need("training")), V.art(ch.train("precedent"))])
    r = V.run_tool("mix", "cpt", p, out=ch.out, outputs={"binidx": "vl03-binidx"})
    print("음성 대조 ①(지운 단위 누출):", leaked, "mix rc", r.rc, r.failure_items())
    assert (
        r.rc == 2
        and "inputs.registry_same" in r.failure_items()
        and not V.name_dirs(ch.out, "mix", "vl03-binidx")
    ), r.brief()


@pytest.mark.slow
def test_vl_03_negative_same_registry_tampered_training(ch, tmp_path) -> None:
    """VL-03 음성 대조 ②(D2-0189 ④): 같은 registry 로 만든 training 의 레코드 하나를 보존 단위 것으로 바꾼 변조 산출물 →
    derive postcheck 와 mix 입력 경계 검사가 각각 split.no_registered_units 로 거부."""
    ch.train("law")
    ch.mix_params()  # 상류 준비(holdout·ckpt) 를 원래 루트에서
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    victim = sorted(
        (u["doc_id"], u["item_key"])
        for u in V.registry_units(ch.ids()).values()
        if u["kind"] == "item"
    )[0]

    def tamper(p: Path) -> None:
        recs = V.rows(p, "records")
        r = recs[0]
        r["meta"]["source_doc_id"], r["meta"]["unit_key"] = victim
        r["meta"]["group_id"] = f"doc:{victim[0]}"
        r["id"] = f"{r['task_name']}:{victim[0]}:{victim[1]}"
        V.write_rows(p, "records", sorted(recs, key=lambda x: x["id"]))

    bad = V.recommit(ch.train("law"), tamper, name="law-train-tampered", out=ch.out)
    pc = V.run_postcheck("derive", bad, out=ch.out)
    p = ch.mix_params(derived=[V.art(bad), V.art(ch.train("precedent"))])
    r = V.run_tool("mix", "cpt", p, out=ch.out, outputs={"binidx": "vl03b-binidx"})
    print(
        "음성 대조 ②(같은 registry·변조 레코드): derive postcheck",
        pc.rc,
        pc.says("split.no_registered_units"),
        "mix",
        r.rc,
        r.says("split.no_registered_units"),
    )
    assert pc.rc != 0 and pc.says("split.no_registered_units"), pc.brief()
    assert r.rc == 2 and r.says("split.no_registered_units"), r.brief()


@pytest.mark.slow
def test_vl_04_no_eval_keys_in_cpt(ch) -> None:
    """VL-04: mix 가 넣은 학습 레코드를 blocklist 파생 층과 다시 대조(독립 norm-1)해 남은 적중 0, mix.blocklist_residual = 0."""
    b = ch.mix()
    keys = {x["key"] for x in V.rows(ch.holdout().need("blocklist"), "derived")}
    recs = {r["id"]: r for s in ("law", "precedent") for r in V.rows(ch.train(s), "records")}
    put = [d["doc_id"] for d in mu.read_jsonl_zst(b / "docs.jsonl.zst") if d["doc_id"] in recs]
    hits = [
        i
        for i in put
        if set(V.block_keys(recs[i]["meta"]["qa"]["question"], recs[i]["meta"]["qa"]["answer"]))
        & keys
    ]
    assert hits == [] and V.measures(b)["mix.blocklist_residual"] == 0, hits
    assert put, "학습 과제 레코드가 binidx 에 하나도 없음(평문화 갈래가 지나지 않음)"


@pytest.mark.slow
def test_vl_05_time_split_docs_not_in_cpt(ch, tmp_path) -> None:
    """VL-05: binidx 문서 ∩ exclude_doc = ∅, 항목만 보존된 법령 본문은 있음(keep_in_cpt). 음성 대조: mix 를 우회한 binidx → cpt precheck 거부."""
    b = ch.mix()
    ids = {d["doc_id"] for d in mu.read_jsonl_zst(b / "docs.jsonl.zst")}
    units = V.registry_units(ch.ids()).values()
    assert not ids & {u["doc_id"] for u in units if u["train_policy"] == "exclude_doc"}
    assert {u["doc_id"] for u in units if u["train_policy"] == "exclude_item"} <= ids

    def smuggle(p: Path) -> None:
        rows = mu.read_jsonl_zst(p / "docs.jsonl.zst")
        rows[0]["doc_id"] = "prec:990001"
        mu.write_jsonl_zst(p / "docs.jsonl.zst", rows)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(b, smuggle, name="vl05-binidx-smuggle", out=ch.out)
    V.require("cpt")
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(train=V.art(bad)),
        out=ch.out,
        outputs={"final": "vl05-f", "trace": "vl05-t"},
        precheck_only=True,
        env={"CUDA_VISIBLE_DEVICES": ""},
        run_id="vl05",
    )
    print("음성 대조(우회 binidx):", r.rc, r.says("binidx.exclusions_applied"))
    assert r.rc == 2 and r.says("binidx.exclusions_applied"), r.brief()


@pytest.mark.slow
def test_vl_06_rights_deny_blocks(ch, tmp_path) -> None:
    """VL-06: rights.train = deny 원천의 clean → mix rights.train_allowed 거부(끝 2, manifest 없음)·spine 권리 검사도 거부.
    evaluate = deny 후보 → pbench holdout 거부. 음성 대조: deny 를 allow 로 되돌리면 통과."""
    from pmodel_core import rights

    deny_clean = ch.clean("synth_denied")
    r = V.run_tool(
        "mix",
        "cpt",
        ch.mix_params(corpus=[V.art(ch.clean("law")), V.art(deny_clean)]),
        out=ch.out,
        outputs={"binidx": "vl06-deny"},
    )
    assert (
        r.rc == 2
        and "rights_action_denied" in r.failure_errors()
        and not V.name_dirs(ch.out, "mix", "vl06-deny")
    ), r.brief()
    assert rights.purpose_problems(
        V.manifest(deny_clean)["rights"], action="train", purpose="poc", where="vl06"
    )
    cand = ch.bench("law")
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        cand,
        lambda p: None,
        name="vl06-cand-deny",
        fields={"rights": {**V.manifest(cand)["rights"], "evaluate": "deny"}},
        out=ch.out,
    )
    h = V.run_tool(
        "pbench",
        "holdout",
        ch.holdout_params(candidates=[V.art(bad), V.art(ch.bench("precedent"))]),
        out=ch.out,
        outputs={"suite_easy": "vl06-e", "suite_main": "vl06-m", "blocklist": "vl06-b"},
        run_id="vl06",
    )
    assert h.rc == 2 and "rights_action_denied" in h.failure_errors(), h.brief()
    # 되돌림: 같은 원천을 allow 로 만든 상류 → 같은 명령 통과
    c2 = V.Chain(
        mu.build(tmp_path / "allow", denied_rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"))
    )
    ok = V.run_tool(
        "mix",
        "cpt",
        c2.mix_params(corpus=[V.art(c2.clean("law")), V.art(c2.clean("synth_denied"))]),
        out=c2.out,
        outputs={"binidx": "vl06-allow"},
    )
    print("음성 대조(allow 로 되돌림):", ok.rc)
    assert ok.rc == 0, ok.brief()


@pytest.mark.slow
def test_vl_07_data_tools_reproducible(ch, tmp_path) -> None:
    """VL-07(데이터 도구 다섯): 같은 입력 두 번 → content_id 같음 — 다른 출력 루트, 다른 명령 줄(cache_ignore 키 log_level 을 바꿈)."""
    c2 = V.Chain(mu.build(tmp_path / "twin"))
    c2.runs["ids"] = V.run_tool(
        "pbench",
        "ids",
        c2.ids_params(log_level="debug"),
        out=c2.out,
        outputs={"id_registry": V.NAMES["id_registry"]},
    )
    a, b = _data_artifacts(ch), _data_artifacts(c2)
    diff = [
        (k, i)
        for k in a
        for i, (x, y) in enumerate(zip(a[k], b[k], strict=True))
        if V.manifest(x)["content_id"] != V.manifest(y)["content_id"]
    ]
    assert diff == [], diff


@pytest.mark.gpu
def test_vl_07_gpu_tools_reproducible(ch, tmp_path) -> None:
    """VL-07(cpt·eval): 같은 기계·같은 이미지에서 두 번 → content_id 같음. 음성 대조는 CP-02·EV-05(PMODEL_*_BREAK=nondeterministic)."""
    _gpu()
    c2 = V.Chain(mu.build(tmp_path / "twin"))
    for role in ("final", "trace"):
        assert (
            V.manifest(ch.cpt_run().need(role))["content_id"]
            == V.manifest(c2.cpt_run().need(role))["content_id"]
        ), role
    for which in ("baseline", "track"):
        assert (
            V.manifest(ch.evaluate(which, "main"))["content_id"]
            == V.manifest(c2.evaluate(which, "main"))["content_id"]
        ), which


@pytest.mark.slow
def test_vl_08_sealed_not_opened(ch, tmp_path) -> None:
    """VL-08: 레시피 블록에 opens_sealed 없음, pbench tiers 에 gate_once → param_value_not_implemented,
    gate_once 묶음을 토큰 없이 eval → sealed_access_denied(끝 2, manifest 없음). 음성 대조는 EV-03(skip_access)."""
    block = (
        (REPO / "recipes" / "police" / "recipe.yaml")
        .read_text(encoding="utf-8")
        .split("세로 한 줄", 1)[1]
    )
    assert not re.search(r"^\s*#?\s*opens_sealed\s*:", block, re.M)
    r = V.run_tool(
        "pbench",
        "holdout",
        ch.holdout_params(tiers=["easy", "gate_once"]),
        out=ch.out,
        outputs={"suite_easy": "vl08-e", "suite_main": "vl08-m", "blocklist": "vl08-b"},
        run_id="vl08",
    )
    assert r.rc == 2 and "param_value_not_implemented" in r.failure_errors(), r.brief()
    V.require("eval")

    def seal(p: Path) -> None:
        (p / "access.json").write_text(json.dumps({"tier": "gate_once"}), encoding="utf-8")
        sj = V.read_json(p / "suite.json")
        sj["tier"] = "gate_once"
        (p / "suite.json").write_text(
            json.dumps(sj, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    sealed = V.recommit(ch.holdout().need("suite_main"), seal, name="vl08-gate-once", out=ch.out)
    e = V.run_tool(
        "eval",
        "evaluate",
        ch.eval_params("main", native=False, suite=V.art(sealed)),
        out=ch.out,
        outputs={"results": "vl08-sealed"},
        env={
            "PMODEL_EVAL_ENGINE": "fake"
        },  # 봉인 확인은 엔진과 무관 — 가짜 엔진으로 zstandard·GPU 없이
        python=V.PY_WS,
        run_id="vl08",
    )
    assert (
        e.rc == 2
        and "sealed_access_denied" in e.failure_errors()
        and not V.name_dirs(ch.out, "eval", "vl08-sealed")
    ), e.brief()


@pytest.mark.slow
def test_vl_09_sample_not_consumed_or_promoted(ch, tmp_path) -> None:
    """VL-09: --limit 로 만든 prep 산출물을 전체 derive 에 주면 input_is_sample, 승격은 거부. 음성 대조: 표본이 아닌 산출물은 통과."""
    from pmodel_core import registry

    r = V.run_tool(
        "prep",
        "clean",
        ch.clean_params("law", limit=1),
        out=ch.out,
        outputs={"clean": "law-clean-sample"},
        run_id="vl09",
    )
    sample = r.need("clean")
    d = V.run_tool(
        "derive",
        "bench",
        ch.derive_params("law", clean=V.art(sample)),
        out=ch.out,
        outputs={"candidates": "vl09-c"},
    )
    assert d.rc == 2 and "input_is_sample" in d.failure_errors(), d.brief()
    assert registry.promotion_problems(ch.out, artifact_dir=sample, alias="approved")
    assert not registry.promotion_problems(ch.out, artifact_dir=ch.clean("law"), alias="approved")
    ch.bench("law")  # 표본이 아닌 clean 으로는 같은 명령 통과


@pytest.mark.slow
def test_vl_10_sample_chain_tools(tmp_path) -> None:
    """VL-10(도구 몫): --limit 1 로 데이터 단계를 차례로 — 각 단계가 앞 단계의 표본 산출물을 받고, 보존 바닥 규칙으로 시점 분리·항목 표집 ≥ 1."""
    c = V.Chain(mu.build(tmp_path / "s"), limit=1)
    reasons = {u["reason"] for u in V.registry_units(c.ids()).values()}
    assert {"time_split", "item_sample"} <= reasons, reasons
    arts = _data_artifacts(c)
    for k, ds in arts.items():
        for d in ds:
            if k in ("checkpoint", "tokenizer"):
                continue  # ckpt 는 표본 뜻이 없음(공통 §A3) — 전체 산출물을 표본 사슬이 씀
            assert mf.is_sample_artifact(V.manifest(d), d), f"{k} {d} 가 표본 산출물이 아님"
    assert all(
        (r.run_dir / "status.sample.json").is_file()
        for key, r in c.runs.items()
        if not key.startswith("ckpt")
    )


# VL-10 의 spine 몫(실제 `pmodel run --limit` 경로·S1 끈 음성 대조)은 test_vslice_spine_path.py — 감사 R1 I3 되돌림.


@pytest.mark.slow
def test_vl_11_ledgers(ch, tmp_path) -> None:
    """VL-11: 단계마다 <도구>.ledger 보존식, 단계 사이 고리는 같은 단위끼리(D2-0194 ④) — prep out 문서 = pbench ids in 문서,
    derive bench out 문항 = holdout in, holdout 묶음 문항 = eval in(그 tier).
    음성 대조: 장부 칸 하나를 바꾼 measures → <도구>.ledger_closure 실패."""
    arts = _data_artifacts(ch)
    tools = {
        "ids": "pbench",
        "clean": "prep",
        "bench": "derive",
        "suite": "pbench",
        "train": "derive",
        "binidx": "mix",
    }
    for k, t in tools.items():
        for d in arts[k]:
            assert V.ledger_problems(V.measures(d), t) == [], (
                k,
                d.name,
                V.ledger_problems(V.measures(d), t),
            )
    n_bench = sum(V.measures(d)["derive.ledger"]["out"] for d in arts["bench"])
    assert V.measures(arts["suite"][1])["pbench.ledger"]["in"] == n_bench
    # prep out 문서 = pbench ids in 문서(같은 원천 — ids 의 입력 순서 law·precedent·admrul·synth_denied, D2-0194 ④)
    ids_in = V.measures(arts["ids"][0])["pbench.ledger"]["by_input"]
    for i, d in enumerate(arts["clean"]):
        assert V.measures(d)["prep.ledger"]["out"] == ids_in[f"text[{i}]"]["in"], (d.name, ids_in)
    # holdout 의 묶음별 문항 = eval in 문항(그 tier) — 가짜 엔진(CPU)으로
    V.require("eval", "ckpt")
    ch.checkpoint()
    fk = ch.fork(tmp_path / "fake")  # 시험 손잡이(가짜 엔진) 산출물은 별도 출력 루트에서만
    for tier in ("main", "easy"):
        r = V.run_tool(
            "eval",
            "evaluate",
            fk.eval_params(tier, native=False),
            out=fk.out,
            outputs={"results": f"vl11-{tier}"},
            env={"PMODEL_EVAL_ENGINE": "fake"},
            python=V.PY_WS,
            run_id=f"vl11-{tier}",
        )
        n_suite = len(V.suite_items(ch.holdout().need(f"suite_{tier}")))
        assert V.measures(r.need("results"))["eval.ledger"]["in"] == n_suite, tier

    def skew(p: Path) -> None:
        m = V.read_json(p / mf.MEASURES_NAME)
        m["prep.ledger"]["out"] -= 1
        (p / mf.MEASURES_NAME).write_text(
            json.dumps(m, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(ch.clean("law"), skew, name="vl11-skew", out=ch.out)
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(장부 칸 바꿈):", r.rc, r.says("prep.ledger_closure"))
    assert r.rc != 0 and r.says("prep.ledger_closure"), r.brief()


def pair_problems(a: Path, b: Path) -> list[str]:
    """VL-12 비교 도우미: 기준점·학습 뒤 결과를 짝지을 수 있나 — 같은 suite content_id·같은 문항 집합."""
    ba, bb = V.read_json(a / "bundle.json"), V.read_json(b / "bundle.json")
    probs = []
    if ba["eval_suite_content_id"] != bb["eval_suite_content_id"]:
        probs.append("다른 eval_suite 로 돈 결과")
    if {x["item_id"] for x in V.read_jsonl(a / "results.jsonl")} != {
        x["item_id"] for x in V.read_jsonl(b / "results.jsonl")
    }:
        probs.append("문항 집합이 다름")
    return probs


@pytest.mark.gpu
def test_vl_12_baseline_vs_track(ch) -> None:
    """VL-12: baseline 과 track 이 같은 suite·같은 문항 집합, model_content_id 가 각각 ckpt·cpt. 음성 대조: 다른 suite 짝은 거부."""
    _gpu()
    a, b = ch.evaluate("baseline", "main"), ch.evaluate("track", "main")
    assert pair_problems(a, b) == []
    assert (
        V.read_json(a / "bundle.json")["model_content_id"]
        == V.manifest(ch.checkpoint())["content_id"]
    )
    assert (
        V.read_json(b / "bundle.json")["model_content_id"]
        == V.manifest(ch.cpt_run().need("final"))["content_id"]
    )
    probs = pair_problems(a, ch.evaluate("track", "easy"))
    print("음성 대조(다른 suite 짝):", probs)
    assert probs


@pytest.mark.slow
def test_s6_test_knob_artifacts_refused(ch, tmp_path) -> None:
    """S6(D2-0189 ⑬): 시험 손잡이 env 가 켜진 실행의 산출물은 <도구>.test_knobs 표지가 붙고, spine 이 승격·하류 해석을 거부
    (input_is_test_artifact). 음성 대조: 같은 명령을 손잡이 없이 낸 산출물은 해석·승격 통과."""
    from pmodel_core import registry, resolver

    ch.clean("law")
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    r = V.run_tool(
        "prep",
        "clean",
        ch.clean_params("law"),
        out=ch.out,
        outputs={"clean": "law-clean-knob"},
        env={"PMODEL_PREP_BREAK": "crash_after_shards:999"},
        run_id="knob",
    )
    d = r.need("clean")
    assert V.measures(d)["prep.test_knobs"] == {"PMODEL_PREP_BREAK": "crash_after_shards:999"}, (
        V.measures(d).get("prep.test_knobs")
    )
    assert registry.promotion_problems(ch.out, artifact_dir=d, alias="approved")
    with pytest.raises(Exception) as ei:  # noqa: PT011 — 코드만 봄
        resolver.resolve(ch.out, V.art(d)["ref"], consumer_is_sample=False, accept_risk=None)
    codes = [p.code for p in getattr(ei.value, "problems", [])]
    assert "input_is_test_artifact" in codes, codes
    ok = ch.clean("law")
    assert V.measures(ok)["prep.test_knobs"] is None
    assert (
        resolver.resolve(
            ch.out, V.art(ok)["ref"], consumer_is_sample=False, accept_risk=None
        ).content_id
        == V.manifest(ok)["content_id"]
    )
    assert not registry.promotion_problems(ch.out, artifact_dir=ok, alias="approved")


#: 판 1 의 메모리 규칙(§A3 — pbench 둘 = holds_units, 나머지 = streaming)
MEMORY_RULE = {
    "pbench": "holds_units",
    "prep": "streaming",
    "derive": "streaming",
    "mix": "streaming",
    "cpt": "streaming",
    "eval": "streaming",
}


def extrapolation_problems(d: Path, tool: str, upstream: dict[str, float]) -> list[str]:
    """§A3 외삽 꼴 하나(D2-0194 ③): 꼴·시간만 선형·메모리 규칙·하류 비율 이어받기. upstream = 이 산출물의 표본 parent content_id → ratio."""
    m = V.measures(d)
    ef, smp = m.get(f"{tool}.extrapolated_full"), m.get(f"{tool}.sample") or {}
    if ef is None:
        return (
            []
            if smp.get("no_extrapolation")
            else [f"{d.name}: extrapolated_full null 인데 sample.no_extrapolation 사유 없음"]
        )
    probs = []
    keys = {"basis", "wall_seconds", "peak_rss_mb", "memory_rule", "base_rss_mb"}
    fixed_keys = {"fixed_seconds", "fixed_rss_mb"}  # 판 2(D2-0231) — 둘이 함께 오거나 함께 없음
    bas = ef.get("basis")
    if (
        not keys <= set(ef) <= keys | fixed_keys
        or len(set(ef) & fixed_keys) == 1
        or not isinstance(bas, dict)
        or set(bas) != {"by", "ratio", "inherited"}
    ):
        return [
            f"{d.name}: 꼴이 다름 {sorted(ef)} / basis {sorted(bas) if isinstance(bas, dict) else repr(bas)}"
        ]
    b, ratio = ef["basis"], ef["basis"]["ratio"]
    if ef["memory_rule"] != MEMORY_RULE[tool]:
        probs.append(f"{d.name}: memory_rule {ef['memory_rule']} ≠ {MEMORY_RULE[tool]}")
    sample_wall = m[f"{tool}.wall_seconds"]
    fixed = ef.get("fixed_seconds", 0.0)  # 판 1 산출물은 고정 몫 0 — 표본 × 비율
    want_wall = fixed + (sample_wall - fixed) * ratio
    if abs(ef["wall_seconds"] - want_wall) > max(0.05, 0.01 * ef["wall_seconds"]):
        probs.append(
            f"{d.name}: 시간 {ef['wall_seconds']} ≠ 고정 {fixed} + (표본 {sample_wall} − 고정) × {ratio}"
        )
    if ef["wall_seconds"] < sample_wall - 0.05:
        probs.append(
            f"{d.name}: 외삽 시간 {ef['wall_seconds']} 이 표본 측정값 {sample_wall} 보다 작음"
        )
    peak = m[f"{tool}.peak_rss_mb"]
    base = ef.get("fixed_rss_mb", ef["base_rss_mb"])
    want = peak if ef["memory_rule"] == "streaming" else base + (peak - base) * ratio
    if abs(ef["peak_rss_mb"] - want) > 1.0:
        probs.append(
            f"{d.name}: 메모리 {ef['peak_rss_mb']} ≠ 규칙 {ef['memory_rule']} 값 {want:.1f}(선형으로 키우지 않음)"
        )
    if b["inherited"]:
        if not upstream or abs(ratio - max(upstream.values())) > 1e-9:
            probs.append(
                f"{d.name}: inherited 인데 ratio {ratio} ≠ 상류 표본 비율 최댓값 {upstream}"
            )
    elif smp.get("units_taken") and abs(ratio - smp["units_in"] / smp["units_taken"]) > 1e-9:
        probs.append(
            f"{d.name}: ratio {ratio} ≠ units_in/units_taken {smp['units_in']}/{smp['units_taken']}"
        )
    return probs


@pytest.mark.slow
def test_a3_extrapolation_shape(tmp_path) -> None:
    """§A3(D2-0194 ③): --limit 1 사슬의 모든 표본 산출물이 외삽 꼴 하나를 따름 — 메모리는 선형으로 키우지 않고(streaming = 표본 peak),
    하류는 상류 표본 비율을 이어받음(inherited). 음성 대조: 메모리를 선형으로 키운 measures 는 이 검사가 잡음."""
    c = V.Chain(mu.build(tmp_path / "s"), limit=1)
    arts = _data_artifacts(c)
    tools = {
        "ids": "pbench",
        "clean": "prep",
        "bench": "derive",
        "suite": "pbench",
        "blocklist": "pbench",
        "train": "derive",
        "binidx": "mix",
    }
    ratios: dict[str, float] = {}
    probs = []
    order = ("ids", "clean", "bench", "suite", "blocklist", "train", "binidx")
    for k in order:
        for d in arts[k]:
            m = V.manifest(d)
            up = {
                p["content_id"]: ratios[p["content_id"]]
                for p in m["parents"]
                if p["content_id"] in ratios
            }
            probs += extrapolation_problems(d, tools[k], up)
            ef = V.measures(d).get(f"{tools[k]}.extrapolated_full")
            if ef and isinstance(ef.get("basis"), dict) and "ratio" in ef["basis"]:
                ratios[m["content_id"]] = ef["basis"]["ratio"]
    assert probs == [], "\n".join(probs)
    # 음성 대조: streaming 도구의 peak 를 선형으로 키운 measures
    d = arts["clean"][0]
    m = V.measures(d)
    ef = dict(m["prep.extrapolated_full"])
    ef["peak_rss_mb"] = m["prep.peak_rss_mb"] * max(ef["basis"]["ratio"], 2.0) + 10
    (tmp_path / "m").mkdir()
    fake = tmp_path / "m" / "x"
    import shutil

    shutil.copytree(d, fake)
    (fake / mf.MEASURES_NAME).write_text(
        json.dumps({**m, "prep.extrapolated_full": ef}), encoding="utf-8"
    )
    bad = extrapolation_problems(fake, "prep", {})
    print("음성 대조(메모리 선형):", bad)
    assert any("선형으로 키우지 않음" in x for x in bad)
