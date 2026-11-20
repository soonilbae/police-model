# SPDX-License-Identifier: Apache-2.0
"""mix 판 8 — 구현 회차 M4(docs/tools/mix.md §26·§27·§27.10) + 회차 MX(casegen.md §8.1·§10.1) 최소 자기 시험.

계약·골든·음성 대조의 본 시험(MX-B1~B8 등)은 test-engineer 몫 — 여기는 구현자가 「돌고, 거부해야 할 때 거부하고, 고친 규칙이 실제로 갈린다」를
보이는 데까지. 음성 대조: `meta.qa` 없는 기록(판 7 규칙이면 안 걸림 → bm-1 이면 걸림)·재료 없는 기록 거부·첨부 그룹 가름(원소 둘 충돌 거부)·
예산 값이 있어도 멈추지 않음·하위 타입 허용(형제 타입은 그대로 거부)·평가 쪽 차단목록 짝 둘·문서 경계 변조·점검표 변조·표집.
"""

from __future__ import annotations

import copy
import json
import shutil
import tomllib
from pathlib import Path
from typing import Any

import blend_fixture as BF
import census_fixture as CF
import mix_fixture as X
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import blendmix, blockmat, norm, rules, sftmix, typechecks
from pmodel_mix.shards import iter_shards, read_jsonl_zst, write_sharded

# ───────────────────────────── 단위: bm-1 · is_a 사본 ─────────────────────────────


def test_is_a_copy_matches_types_toml() -> None:
    t = tomllib.loads(
        (X.REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text("utf-8")
    )["types"]
    assert {k: v["is_a"] for k, v in t.items() if "is_a" in v} == typechecks.IS_A
    assert typechecks.type_is_a("case_sft_jsonl", "synthetic_sft_jsonl")
    assert typechecks.type_is_a("synthetic_sft_jsonl", "synthetic_sft_jsonl")
    # 음성 대조: 형제(sft_jsonl)·위 타입(training_jsonl)은 하위가 아님
    assert not typechecks.type_is_a("sft_jsonl", "synthetic_sft_jsonl")
    assert not typechecks.type_is_a("training_jsonl", "synthetic_sft_jsonl")


def _old_keys(rec: dict[str, Any]) -> set[str]:
    """판 7 의 열쇠(meta.qa 만) — 음성 대조용 사본."""
    qa = rec["meta"].get("qa") or {}
    return set(
        norm.keys(
            str(qa.get("question") or ""), str(qa.get("answer") or ""), qa.get("title")
        ).values()
    )


def test_bm1_meta_qa_same_as_v7_and_messages_fallback() -> None:
    r = S.sft_record("law", 1)
    kind, keys, n = blockmat.material(r)
    assert kind == "meta_qa" and set(keys) == _old_keys(r) and n == 0
    # meta.qa 없음 → 사용자 발화마다 question, 뒤 assistant 가 있으면 question_answer
    r2 = copy.deepcopy(r)
    r2["meta"]["qa"] = None
    r2["messages"] = [
        {"role": "system", "content": "시스템"},
        {"role": "user", "content": "첫 질문"},
        {"role": "assistant", "content": "첫 답"},
        {"role": "user", "content": "둘째 질문"},
    ]
    kind, keys, n = blockmat.material(r2)
    want = [
        norm.keys("첫 질문", "")["question"],
        norm.keys("첫 질문", "첫 답")["question_answer"],
        norm.keys("둘째 질문", "")["question"],
    ]
    assert kind == "from_messages" and keys == want and n == 2
    assert norm.keys("시스템", "")["question"] not in keys  # system 은 재료 아님
    # 음성 대조: 판 7 규칙은 빈 질문 열쇠 하나뿐 — 발화 열쇠와 겹치지 않음
    assert not (_old_keys(r2) & set(keys))
    # 선호 쌍: prompt 마지막 사용자 발화의 정답 = chosen 의 첫 assistant
    pair = {
        "id": "p1",
        "prompt": [{"role": "user", "content": "쌍 질문"}],
        "chosen": [{"role": "assistant", "content": "고른 답"}],
        "rejected": [{"role": "assistant", "content": "버린 답"}],
        "meta": {"source": "x"},
    }
    kind, keys, n = blockmat.material(pair)
    assert kind == "from_messages" and norm.keys("쌍 질문", "고른 답")["question_answer"] in keys
    # 재료 없음 → None(빈 집합이 아님)
    r3 = copy.deepcopy(r2)
    r3["messages"] = [{"role": "user", "content": ""}, {"role": "assistant", "content": "답"}]
    assert blockmat.material(r3)[0] is None and blockmat.block_keys(r3) is None


# ───────────────────────────── sft: bm-1 · 재료 없음 · 하위 타입 · 경찰 덧붙임 ─────────────────────────────


def _no_qa(rec: dict[str, Any], q: str) -> dict[str, Any]:
    rec["meta"]["qa"] = None
    rec["messages"][0]["content"] = q
    return rec


def test_sft_meta_qa_less_record_blocked_by_user_turn(tmp_path: Path) -> None:
    """MX-B1 꼴 — meta.qa 없는 기록의 첫 사용자 발화가 차단 질문과 같으면 빠짐(판 7 규칙이면 남음 — 위 단위 시험의 음성 대조)."""
    q = "[law:077] 차단될 질문은 무엇인가?"
    extra = [_no_qa(S.sft_record("law", 377), q)]
    assert not (_old_keys(extra[0]) & {norm.keys(q, "")["question"]})  # 판 7 열쇠로는 안 걸림
    w = S.World(tmp_path, human_extra=extra)
    rc, st, err = S.run_sft(w, w.root / "run", w.params())
    assert rc == 0, err[-2000:]
    d = w.out / st["mixed"]
    assert "sft:law:0377" not in {r["id"].split("~")[0] for r in iter_shards(d / "records")}
    m = json.loads((d / "measures.json").read_text("utf-8"))
    assert m["mix.block_material"]["human[0]"]["from_messages"] == 1
    assert m["mix.block_material"]["human[0]"]["user_turns"] == 1
    assert m["mix.blocklist_dropped_by_input_source"]["law"]["blocklist"] >= 2
    assert sftmix.postcheck(d, out=w.out) == []


def test_sft_record_without_material_refused(tmp_path: Path) -> None:
    """MX-B4 꼴 — 사용자 발화 없는 기록 → input_invalid, 아무것도 쓰지 않음. sft 기록은 꼴 검사(messages.roles — 첫 발화 user)가 먼저
    잡으므로 여기서는 그 이름으로 막히고, 차단 재료 검사(inputs.block_material)는 셈 단위로 따로 본다(꼴 검사가 없는 입력의 방어선)."""
    r = S.sft_record("law", 378)
    r["meta"]["qa"] = None
    r["messages"] = [{"role": "assistant", "content": "답만"}]
    w = S.World(tmp_path, human_extra=[r])
    rc, st, _e = S.run_sft(w, w.root / "neg", w.params())
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert not any((w.out / "mix").glob("sft-mixed/*/manifest.json"))
    t = sftmix.BlockTally()
    assert sftmix.block_source(r, {"blocklist": set()}, set(), t, "human[0]") is None
    f = t.findings({"human[0]": "trainset-sft"})
    assert [x.item for x in f] == ["inputs.block_material"] and "sft:law:0378" in f[0].message


def _retype(w: S.World, type_: str, name: str) -> Path:
    """생성 쪽과 같은 레코드를 다른 타입으로 다시 commit(하위 타입 시험용)."""
    out = w.out
    return CF.commit_art(
        out,
        tool="casegen",
        name=name,
        type_=type_,
        parents=[
            {"role": "chunks", "content_id": mf.read_manifest(w.chunks)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(w.reg01)["content_id"]},
        ],
        write=lambda p: write_sharded(p / "records", sorted(w.gen_rows, key=lambda r: r["id"]), 40),
        params={
            "explanatory_max_share": 0.3,
            "refs": [X.ref(out, w.chunks, "c"), X.ref(out, w.reg01, "r")],
        },
    )


def test_sft_accepts_is_a_subtype_and_refuses_sibling(tmp_path: Path) -> None:
    w = S.World(tmp_path)
    case = _retype(w, "case_sft_jsonl", "casegen-sft")
    rc, st, err = S.run_sft(
        w, w.root / "sub", w.params(generated=[w.ref(case)]), precheck_only=True
    )
    assert rc == 0, (st, err[-1500:])
    # 음성 대조: 형제 타입(sft_jsonl)은 generated 자리에 그대로 거부
    sib = _retype(w, "sft_jsonl", "sibling-sft")
    rc, st, _e = S.run_sft(w, w.root / "sib", w.params(generated=[w.ref(sib)]), precheck_only=True)
    assert rc == 2 and st["error_type"] == "input_missing"


def test_sft_police_extra_list_counts_and_overlap_refused(tmp_path: Path) -> None:
    w = S.World(tmp_path)
    v = S.config_views()
    # 덧붙임 목록 실키가 없으면 빈 목록(기본) — 값을 넣으면 설정 대조에 걸리므로 설정 보기에도 같은 값
    S._set(v["cfg_sft"], "mix.police_share_extra_targets", ["criminal_statute_qa"])
    rc, st, _e = S.run_sft(
        w,
        w.root / "dup",
        w.params(v, police_share_extra=["criminal_statute_qa"]),
        precheck_only=True,
    )
    assert rc == 2 and "params.police_share_lists_disjoint" in [x["item"] for x in st["failures"]]
    p = sftmix.SftParams.model_validate(
        {**w.params(), "police_share_targets": ["a"], "police_share_extra": ["casegen"]}
    )
    assert sftmix.police_names(p) == {"a", "casegen"}


# ───────────────────────────── 평가 쪽 차단목록 짝(§26.3) ─────────────────────────────


def _ext_blocklist(
    out: Path, reg01: Path, name: str, measures: dict[str, Any], near: list[Path]
) -> Path:
    reg_cid = mf.read_manifest(reg01)["content_id"]
    derived = sorted(
        (
            {"key": k, "kind": kind, "item_id": "x1"}
            for kind, k in norm.keys("외부 벤치 질문", "답").items()
        ),
        key=lambda r: r["key"],
    )

    def write(p: Path) -> None:
        head = {
            "norm_version": norm.NORM_VERSION,
            "key_rule": "sha256(norm(question)) · sha256(norm(question) + ␞ + norm(answer))",
            "layers": {"ids": 0, "derived": len(derived)},
            "inputs": [{"role": "registry", "content_id": reg_cid}],
        }
        (p / "blocklist.json").write_text(
            json.dumps(head, ensure_ascii=False, sort_keys=True) + "\n"
        )
        write_sharded(p / "ids", [], 50_000, allow_empty=True)
        write_sharded(p / "derived", derived, 50_000, allow_empty=True)

    return CF.commit_art(
        out,
        tool="eval",
        name=name,
        type_="blocklist",
        parents=[
            {"role": "registry", "content_id": reg_cid},
            *(
                {"role": f"near_{i}", "content_id": mf.read_manifest(d)["content_id"]}
                for i, d in enumerate(near)
            ),
        ],
        write=write,
        params={
            "registry": X.ref(out, reg01, "r"),
            "near": [X.ref(out, d, "n") for d in near],
            "norm": norm.NORM_VERSION,
        },
        measures=measures,
        rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
    )


def test_ext_registry_and_near_covered(tmp_path: Path) -> None:
    w = S.World(tmp_path)
    reg01 = mf.read_manifest(w.reg01)["content_id"]
    ok_tb = _ext_blocklist(
        w.out, w.reg01, "blocklist-ext-v01", {"eval.trainblock": {"registry": reg01}}, []
    )
    rc, st, err = S.run_sft(
        w,
        w.root / "tb-ok",
        w.params(blocklist_add=[w.ref(w.blocklist_add), w.ref(ok_tb)]),
        precheck_only=True,
    )
    assert rc == 0, (st, err[-1500:])
    bad_tb = _ext_blocklist(
        w.out,
        w.reg01,
        "blocklist-ext-bad",
        {"eval.trainblock": {"registry": "merkle:sha256:" + "0" * 64}},
        [],
    )
    rc, st, _e = S.run_sft(
        w,
        w.root / "tb-bad",
        w.params(blocklist_add=[w.ref(w.blocklist_add), w.ref(bad_tb)]),
        precheck_only=True,
    )
    assert rc == 2 and "inputs.registry_v01_matches_ext" in [x["item"] for x in st["failures"]]
    # gennear: 사람 저작 입력만 대조한 근접 산출 → 생성 입력이 빠짐
    near = _ext_blocklist(w.out, w.reg01, "blocklist-near-v01", {"eval.gennear": {}}, [w.human])
    rc, st, _e = S.run_sft(
        w,
        w.root / "near",
        w.params(blocklist_add=[w.ref(w.blocklist_add), w.ref(near)]),
        precheck_only=True,
    )
    items = [x["item"] for x in st["failures"]]
    assert rc == 2 and items == ["inputs.near_covered"]
    assert "generated[0]" in st["failures"][0]["message"]
    near2 = _ext_blocklist(
        w.out, w.reg01, "blocklist-near-v02", {"eval.gennear": {}}, [w.human, w.generated]
    )
    rc, st, err = S.run_sft(
        w,
        w.root / "near2",
        w.params(blocklist_add=[w.ref(w.blocklist_add), w.ref(near2)]),
        precheck_only=True,
    )
    assert rc == 0, (st, err[-1500:])


# ───────────────────────────── blend: 예산 참고값 · 첨부 그룹 · 경계 · 점검표 · 표집 ─────────────────────────────


@pytest.fixture(scope="module")
def bw(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    w = BF.World(tmp_path_factory.mktemp("blend8"))
    docs = []
    for n in range(6):
        d = CF.make_doc("admrul", n)
        d["text"] = BF.PAD * (2 + n % 2) + f"행정규칙 {n}."
        if n >= 3:  # 첨부(hwp 를 바꾼 문서) — 원천이 적은 칸
            d["id"] = f"md:admrul:{n:04d}"
            d["metadata"]["extractor"] = {"tool": "hwp2md"}
        docs.append(d)
    w.admrul = CF.make_clean(w.out, "blend-admrul-clean", docs, w.reg0, per_shard=50)  # type: ignore[attr-defined]
    return w


def _bparams(w: BF.World, over: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
    v = BF.config_views(over)
    p = w.params(v, **kw)
    p["corpus"] = [*p["corpus"], w.ref(w.admrul)]  # type: ignore[attr-defined]
    return p


@pytest.fixture(scope="module")
def b8(bw: BF.World) -> Path:
    rc, st, err = BF.run_blend(bw, bw.root / "run-b8", _bparams(bw))
    assert rc == 0, (st, err[-2000:])
    return bw.out / st["binidx"]


def _m(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text("utf-8"))


def test_budget_null_runs_and_reference_is_not_a_gate(bw: BF.World, b8: Path) -> None:
    """예산 null 이 정상(D2-0562) — 그리고 작은 참고값을 줘도 거부 없이 점검표 배수 칸에만(판 7 은 share_unmet)."""
    m = _m(b8)
    a = m["mix.adequacy"]
    assert "budget" not in m["mix.shares"] and a["budget_reference"] is None
    assert a["required_tokens"]["total"] == m["mix.tokens_total"]
    assert a["device_time"] is None
    rc, st, err = BF.run_blend(
        bw, bw.root / "run-ref", _bparams(bw, {"cpt.budget_tokens": 1000}), name="blend-ref"
    )
    assert rc == 0, (st, err[-1500:])
    a2 = _m(bw.out / st["binidx"])["mix.adequacy"]
    assert a2["budget_reference"] == {"value": 1000, "ratio": a2["required_tokens"]["total"] / 1000}
    # 빈 채널(code)은 손실이 아니라 총량 축소로 표시 — 명목 0.25 · code 몫 0.125 → 빈 채널 뺀 명목 0.25×0.875 ÷ (1 − 0.25×0.125)
    fr = a["forgetting_risk"]
    assert fr["channels"]["code"]["empty"] is True and fr["channels"]["ko"]["empty"] is False
    assert abs(fr["replay_nominal_after_empty"] - 0.25 * 0.875 / (1 - 0.25 * 0.125)) < 1e-12
    # 반복 배수가 같은 그룹(법령·행정규칙 본문 — 둘 다 4회)은 이름이 모두 나옴(이름순 하나만 고르지 않음)
    mm = a["concentration"]["multiplier_max"]
    assert isinstance(mm["names"], list) and mm["names"] == sorted(mm["names"])
    # 재료 부족 판정: 조각 예산보다 길어 닿지 못하는 문항은 「남은 문항」으로 세지 않음
    for r in a["qa"]["by_source"].values():
        assert 0 <= r["pool_unreachable"] <= r["pool_items"]
        assert 0 <= r["short_chunk_occurrences"] <= r["chunk_occurrences"]
    # 법령 조각 일부에만 문답이 있음(fixture: 조각마다 셋이나 v0.1 제외 문서 등) — 붙일 문항이 없던 조각×등장이 있으면 재료 부족 원천
    want = sorted(
        s_
        for s_, r in a["qa"]["by_source"].items()
        if r["realized"] < r["nominal"] and r["short_chunk_occurrences"] > 0
    )
    assert a["qa"]["sources_below_nominal"] == want


def test_admrul_attachment_group_one_pass(bw: BF.World) -> None:
    """그룹 원소 가름(§27.4) — 반복 상한을 1 로 덮어 본 경우(옛 D2-0563 ①). 저장소 값 0(D2-0575 — 제외)은 test_mix_m5 가 봄."""
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    em = {**read_base_config(S.RECIPE)["cpt"]["epochs_max"], "admrul_attachment": 1}
    rc, st, err = BF.run_blend(
        bw, bw.root / "run-att1", _bparams(bw, {"cpt.epochs_max": em}), name="blend-att1"
    )
    assert rc == 0, (st, err[-2000:])
    b8 = bw.out / st["binidx"]
    rows = [r for r in read_jsonl_zst(b8 / "docs.jsonl.zst") if r["source"] == "admrul"]
    occ: dict[str, int] = {}
    grp: dict[str, str] = {}
    for r in rows:
        occ[r["doc_id"]] = occ.get(r["doc_id"], 0) + 1
        grp[r["doc_id"]] = r["group"]
    att = {d for d in occ if d.startswith("md:")}
    assert att and all(occ[d] == 1 and grp[d] == "admrul_attachment" for d in att)
    body = set(occ) - att  # 칸이 없는 본문 문서는 첨부로 세이지 않음
    assert body and all(occ[d] == 4 and grp[d] == "admrul" for d in body)
    a = _m(b8)["mix.adequacy"]
    srcs = {(r["group"], r["member"]) for r in a["sources"] if r["source"] == "admrul"}
    assert srcs == {("admrul", "admrul"), ("admrul_attachment", "metadata.extractor.tool=hwp2md")}
    assert a["repeats"]["groups"]["admrul_attachment"]["docs_at_cap"] == len(att)


def test_attachment_member_overlap_refused(bw: BF.World) -> None:
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    eg = copy.deepcopy(read_base_config(S.RECIPE)["cpt"]["epochs_group"])
    eg["kci"] = [
        *eg["kci"],
        {"source": "admrul", "field": "metadata.extractor.tool", "equals": "hwp2md"},
    ]
    rc, st, _e = BF.run_blend(bw, bw.root / "neg-two", _bparams(bw, {"cpt.epochs_group": eg}))
    assert (
        rc == 2
        and st["error_type"] == "source_unassigned"
        and "칸 원소 둘" in st["failures"][0]["message"]
    )
    eg2 = copy.deepcopy(read_base_config(S.RECIPE)["cpt"]["epochs_group"])
    eg2["admrul_attachment"] = [{"source": "admrul", "field": "metadata.extractor.tool", "nope": 1}]
    rc, st, _e = BF.run_blend(bw, bw.root / "neg-form", _bparams(bw, {"cpt.epochs_group": eg2}))
    assert rc == 2 and st["error_type"] == "param_invalid"


def test_doc_unit_and_doc_index_catches_split(b8: Path, tmp_path: Path) -> None:
    from pmodel_mix import binidx as B  # noqa: PLC0415

    assert json.loads((b8 / "blend.json").read_text("utf-8"))["doc_unit"] == "occurrence"
    d = tmp_path / "split"
    shutil.copytree(b8, d)
    ip = d / "data/main.idx"
    _pr, idx = B.read_index(ip)
    ln = list(idx["lengths"])
    ln[0:1] = [ln[0] - 3, 3]  # 문서(등장) 하나를 둘로 쪼갬
    ip.write_bytes(B.index_bytes(ln))
    probs = blendmix.postcheck(d)
    assert any(n == "binidx.doc_index" for n, _x in probs), probs
    assert blendmix.postcheck(b8) == []


def test_adequacy_recount_catches_tamper(b8: Path) -> None:
    m = _m(b8)
    m["mix.adequacy"]["required_tokens"]["total"] += 1
    assert any(n == "mix.adequacy_recount" for n, _x in blendmix.postcheck(b8, measures=m))
    m = _m(b8)
    m["mix.adequacy"]["sources"][0]["pass_tokens"] -= 1
    assert any(n == "mix.adequacy_recount" for n, _x in blendmix.postcheck(b8, measures=m))
    m = _m(b8)
    m["mix.shares"]["anneal_tokens"]["tolerance"] = 0.0
    assert any(n == "mix.shares_recount" for n, _x in blendmix.postcheck(b8, measures=m))


def test_doc_sample_share_one_is_no_sampling_and_half_samples_domain_only(
    bw: BF.World, b8: Path
) -> None:
    body = json.loads(json.dumps(mf.read_resolved_config(b8 / mf.RESOLVED_CONFIG_NAME)["body"]))
    assert "doc_sample_share" not in body["params"] and "doc_sample_seed" not in body["params"]
    rc, st, _e = BF.run_blend(
        bw, bw.root / "seed-only", _bparams(bw, doc_sample_seed="other-seed"), name="blend-seed"
    )
    assert (
        rc == 0
        and mf.read_manifest(bw.out / st["binidx"])["content_id"]
        == mf.read_manifest(b8)["content_id"]
    )
    rc, st, err = BF.run_blend(
        bw, bw.root / "half", _bparams(bw, doc_sample_share=0.7), name="blend-half"
    )
    assert rc == 0, (st, err[-1500:])
    h = bw.out / st["binidx"]
    m = _m(h)
    led = m["mix.blend_ledger"]
    assert led["docs"]["dropped"]["doc_sample"] > 0 and led["doc_sample"] == {
        "share": 0.7,
        "seed": "mix-sample-1",
    }
    assert "doc_not_sampled" in led["qa"]["dropped"]
    dom = {r["doc_id"] for r in read_jsonl_zst(h / "docs.jsonl.zst") if r["kind"] == "domain"}
    assert dom and all(not rules.doc_sampled_out(0.7, "mix-sample-1", i) for i in dom)
    rep_full = {r["doc_id"] for r in read_jsonl_zst(b8 / "docs.jsonl.zst") if r["kind"] == "replay"}
    rep_half = {r["doc_id"] for r in read_jsonl_zst(h / "docs.jsonl.zst") if r["kind"] == "replay"}
    assert rep_half <= rep_full and rep_half  # 되새김은 표집하지 않음 — 비율로 따라 줄어 앞에서부터
    assert m["mix.adequacy"]["doc_sample"] == {"share": 0.7, "seed": "mix-sample-1"}
    assert blendmix.postcheck(h) == []


def test_measure_sets_frozen_commands_untouched() -> None:
    from pmodel_mix import checks  # noqa: PLC0415

    new = {
        "mix.block_material",
        "mix.blocklist_dropped_by_input_source",
        "mix.adequacy",
        "mix.long_doc_tokens",
    }
    assert not (checks.CPT_MEASURES & new) and not (checks.COUNT_MEASURES & new)
    assert (
        checks.BM1_MEASURES <= checks.SFT_MEASURES and checks.BM1_MEASURES <= checks.BLEND_MEASURES
    )
