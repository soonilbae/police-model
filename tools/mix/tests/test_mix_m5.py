# SPDX-License-Identifier: Apache-2.0
"""mix 판 8 회차 M5(docs/tools/mix.md §23·§29 — 규칙 문답 rule_qa 연결 · 행정규칙 첨부 제외 D2-0575 · 꼴 몫 다시 채움 · 차단목록 부모 D2-0528 ②)
최소 자기 시험. 계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 「돌고, 거부해야 할 때 거부하고, 고친 규칙이 실제로 갈린다」까지.

음성 대조: 꼴 표지가 사본 표와 다른 레코드·표에 없는 꼴·근거 글 어긋남·조각 밖 붙임 자리·parent 조각이 chunks 에 없음·derived 를 blend 에 줌 →
거부 · 저장소 꼴 몫 상한에서 규칙 문답을 빼면 share_unmet · 꼴 몫·생성 몫을 넘긴 산출(변조)·첨부 문서가 든 산출(반복 0 설정)을 사후 검사가 잡음 ·
차단목록 부모가 다른 보존 판이면 거부.
"""

from __future__ import annotations

import ast
import copy
import json
import shutil
from pathlib import Path
from typing import Any

import blend_fixture as BF
import census_fixture as CF
import mix_fixture as X
import pytest
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import blendmix
from pmodel_mix.shards import read_jsonl_zst, write_jsonl_zst

# ───────────────────────────── 단위: 꼴 표 사본 · 렌더 ─────────────────────────────


def test_rule_form_table_matches_producer() -> None:
    """사본 표 = 생산자 trainset 의 CPT_FORMS_V1(TS-22 짝 — 생산자 모듈을 가져오지 않고 소스의 리터럴을 읽음)."""
    src = (X.REPO / "tools/trainset/src/pmodel_trainset/cptforms.py").read_text("utf-8")
    tree = ast.parse(src)
    lit = next(
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.AnnAssign)
        and isinstance(n.target, ast.Name)
        and n.target.id == "CPT_FORMS_V1"
    )
    assert ast.literal_eval(lit) == blendmix.CPT_FORMS_V1
    assert {k for k, v in blendmix.RULE_FORMS.items() if v["judged"]} == {
        "article_number",
        "holding_polarity",
        "value_choice",  # 4지 새 꼴(D2-0679 ① — trainset.md §19.15)
        "cited_article_choice",
        "charge_choice",
    }


def _rec(form: str, **qa: Any) -> dict[str, Any]:
    base = {
        "form": form,
        "question": "질문?",
        "answer": "답",
        "evidence": {"start": 0, "end": 4, "text": "근거 문장."},
    }
    base.update(qa)
    return {"qa": base}


def test_rule_render_options_truefalse_and_evidence() -> None:
    # 보기 꼴(렌더 판 2): 물음 다음 줄부터 보기, 답 = 「문자. 정답」, 근거 줄은 span_sentence 일 때만
    r = _rec("article_number", answer="제2조", options=["제1조", "제2조"], key="B")
    assert (
        blendmix._rule_text(r, "span_sentence")
        == "물음: 질문?\nA. 제1조\nB. 제2조\n답: B. 제2조\n근거: 근거 문장."
    )
    assert blendmix._rule_text(r, "span") == "물음: 질문?\nA. 제1조\nB. 제2조\n답: B. 제2조"
    # 진술 판 꼴은 답 꼴 설정과 무관하게 근거 줄을 늘 냄(GE200)
    tf = _rec("value_truefalse", answer="거짓")
    assert blendmix._rule_text(tf, "span").endswith("\n근거: 근거 문장.")
    # 답에 근거 글이 이미 들어 있으면 생략
    same = _rec("definition", answer="앞말 근거 문장 뒷말")
    assert "근거:" not in blendmix._rule_text(same, "span_sentence")


def test_rule_problem_flags_and_options() -> None:
    ok = {
        "qa": {
            "form": "value_cloze",
            "question": "q",
            "answer": "a",
            "evidence": {"start": 0, "end": 1, "text": "a"},
        },
        "flags": {"judged_task_like": False, "structural_2hop": False, "model_generated": False},
        "meta": {"fact_key": "d|a", "exposure_key": "d#"},
    }
    assert blendmix._rule_problem(ok) is None
    bad = copy.deepcopy(ok)
    bad["flags"]["judged_task_like"] = True
    assert "표지가 계약 표와 다름" in str(blendmix._rule_problem(bad))
    bad = copy.deepcopy(ok)
    bad["flags"]["judged_task_like"] = 0  # 불리언이 아닌 같은 값
    assert "표지" in str(blendmix._rule_problem(bad))
    bad = copy.deepcopy(ok)
    bad["qa"]["form"] = "situation_to_rule"
    assert "없는 꼴" in str(blendmix._rule_problem(bad))
    bad = copy.deepcopy(ok)
    bad["flags"]["model_generated"] = True
    assert "model_generated" in str(blendmix._rule_problem(bad))
    opt = copy.deepcopy(ok)
    opt["qa"].update(form="article_number", options=["x", "a"], key="A")
    opt["flags"]["judged_task_like"] = True
    assert "보기" in str(blendmix._rule_problem(opt))


# ───────────────────────────── e2e ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    return BF.World(tmp_path_factory.mktemp("blend-m5"))


def _fail(st: dict[str, Any] | None) -> tuple[str, list[str], str]:
    assert st is not None
    return (
        st.get("error_type"),
        [x["item"] for x in st.get("failures") or []],
        " | ".join(x["message"] for x in st.get("failures") or []),
    )


def _repo(key: str) -> Any:
    from pmodel_core.recipe import read_base_config  # noqa: PLC0415

    d: Any = read_base_config(S.RECIPE)
    for k in key.split("."):
        d = d[k]
    return d


def _rule_art(w: BF.World, name: str, mutate: Any) -> Path:
    rows = BF.rule_rows(w.per, w.texts)
    mutate(rows)
    rows.sort(key=lambda r: r["id"])
    return BF.make_rule_qa(w.out, w.domain, w.chunks, w.reg0, w.per, w.texts, rows=rows, name=name)


@pytest.mark.parametrize(
    ("tag", "mutate", "want"),
    [
        (
            "flags",
            lambda rows: rows[0]["flags"].update(
                judged_task_like=not rows[0]["flags"]["judged_task_like"]
            ),
            "표지가 계약 표와 다름",
        ),
        ("form", lambda rows: rows[0]["qa"].update(form="two_span_compare"), "없는 꼴"),
        (
            "evidence",
            lambda rows: rows[0]["qa"]["evidence"].update(
                text=rows[0]["qa"]["evidence"]["text"] + "X"
            ),
            "evidence_in_parent",
        ),
        ("at", lambda rows: rows[0]["attach"].update(at=0), "attach_lineage"),
    ],
)
def test_rule_qa_bad_records_refused(world: BF.World, tag: str, mutate: Any, want: str) -> None:
    art = _rule_art(world, f"blend-cptqa-bad-{tag}", mutate)
    rc, st, _e = BF.run_blend(
        world, world.root / f"neg-{tag}", world.params(rule_qa=[world.ref(art)]), name=f"neg-{tag}"
    )
    err, items, msg = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.boundary_recheck" in items, (
        err,
        items,
        msg,
    )
    assert want in msg, msg
    print(f"음성 대조[{tag}] →", msg[:200])  # noqa: T201


def test_rule_qa_chunks_must_be_inputs(world: BF.World) -> None:
    """parent 조각이 이 실행의 chunks 에 없으면 시작 전 거부(inputs.rule_qa_chunks_same — §23 ②)."""
    rc, st, _e = BF.run_blend(
        world, world.root / "neg-chunks", world.params(chunks=[], qa=[]), name="neg-chunks"
    )
    err, items, _m = _fail(st)
    assert rc == 2 and err in ("input_missing", "input_invalid")
    rows = BF.rule_rows(world.per, world.texts)
    other = CF.commit_art(  # 같은 레코드, parent 조각만 이 실행의 chunks 가 아닌 산출
        world.out,
        tool="trainset",
        name="blend-cptqa-otherchunks",
        type_="cpt_qa_jsonl",
        parents=[
            {"role": "clean", "content_id": mf.read_manifest(world.domain)["content_id"]},
            {"role": "chunks", "content_id": mf.read_manifest(world.reg01)["content_id"]},
            {"role": "registry", "content_id": mf.read_manifest(world.reg0)["content_id"]},
        ],
        write=lambda p: BF.write_sharded(p / "records", rows, 40),
        params={
            "refs": [
                X.ref(world.out, world.domain, "c"),
                X.ref(world.out, world.reg01, "k"),
                X.ref(world.out, world.reg0, "r"),
            ]
        },
    )
    rc, st, _e = BF.run_blend(
        world,
        world.root / "neg-chunks2",
        world.params(rule_qa=[world.ref(other)]),
        name="neg-chunks2",
    )
    err, items, msg = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.rule_qa_chunks_same" in items, (
        err,
        items,
        msg,
    )


def test_derived_refused_by_blend(world: BF.World) -> None:
    """blend 는 derive 동결 산출(derived)을 받지 않음(§23 ① — 동결 cpt 전용)."""
    p = world.params()
    p["derived"] = p["rule_qa"]
    rc, st, _e = BF.run_blend(world, world.root / "neg-derived", p, name="neg-derived")
    assert rc == 2 and st["error_type"] == "param_invalid"


@pytest.fixture(scope="module")
def repo_caps_run(world: BF.World) -> Path:
    v = BF.config_views({"cpt.qa_type_caps": _repo("cpt.qa_type_caps")})
    rc, st, err = BF.run_blend(
        world, world.root / "run-repo-caps", world.params(v), name="blend-repo-caps"
    )
    assert rc == 0, (st, err[-2000:])
    return world.out / st["binidx"]


def test_repo_caps_attach_with_rule_qa(repo_caps_run: Path) -> None:
    """저장소 꼴 몫 상한(한 꼴 ≤ 0.25 · 판정 과제 꼴 ≤ 0.15 · 모델 생성 ≤ 0.30)으로 규칙 문답이 있는 갈래에 문답이 붙음 —
    D2-0528 ① 의 경로(규칙 비판정 꼴)가 열림. 상한으로 뺀 쓰임의 자리를 상한 안에서만 다시 채움(§29)."""
    m = json.loads((repo_caps_run / "measures.json").read_text("utf-8"))
    sh = m["mix.shares"]
    caps = {k: s for k, s in sh.items() if k.startswith("qa_type.")}
    assert caps and all(s["ok"] for s in caps.values()), caps
    assert sh["qa_type.law.model_generated"]["realized"] <= 0.30 + 1e-9
    assert sh["qa_type.law.judged_task_like"]["realized"] <= 0.15 + 1e-9
    t = m["mix.qa_attach"]["total"]
    assert t["attached"] > 0 and t["dropped_by_cap"] > 0 and t["refilled_within_caps"] > 0, t
    assert m["mix.adequacy"]["qa"]["generated_share"] <= 0.30 + 1e-9
    q = list(read_jsonl_zst(repo_caps_run / "qa_items.jsonl.zst"))
    assert any(r["kind"] == "rule" for r in q) and any(r["kind"] == "gen" for r in q)
    assert (
        json.loads((repo_caps_run / "blend.json").read_text("utf-8"))["render"] == "cpt-qa-plain-2"
    )
    assert blendmix.postcheck(repo_caps_run) == []


@pytest.mark.parametrize("cat", ["model_generated", "judged_task_like"])
def test_tampered_caps_caught(repo_caps_run: Path, tmp_path: Path, cat: str) -> None:
    """음성 대조: 꼴 몫(생성 몫·판정 과제 꼴)을 넘긴 산출 — qa_items 의 꼴 표지를 고쳐 상한을 넘기면 사후 검사(mix.shares_recount)가 잡음."""
    d = tmp_path / cat
    shutil.copytree(repo_caps_run, d)
    rows = list(read_jsonl_zst(d / "qa_items.jsonl.zst"))
    for r in rows:
        if cat not in r["cats"]:
            r["cats"].append(cat)
    write_jsonl_zst(d / "qa_items.jsonl.zst", rows)
    probs = blendmix.postcheck(d, out=repo_caps_run.parents[2])
    assert any(n == "mix.shares_recount" and cat in m for n, m in probs), probs
    print(f"음성 대조[{cat} 넘김] →", [m for n, m in probs if n == "mix.shares_recount"][:2])  # noqa: T201


def test_truefalse_does_not_remove_generated_and_dup_rule_counted(world: BF.World) -> None:
    """같은 사실 열쇠 = 레코드 meta.fact_key 그대로 — 참거짓 꼴(열쇠 = 근거 글)은 생성 문답을 지우지 않고, 답이 같은 빈칸 꼴은 지움(꼴별 셈)."""

    def mutate(rows: list[dict[str, Any]]) -> None:
        for r in rows:
            did = r["meta"]["source_doc_id"]
            if r["qa"]["form"] == "value_cloze" and did == "law:0000":
                k = int(r["meta"]["unit_key"][1])
                r["qa"]["answer"] = f"{k}일 이내"  # 생성 문답(value_question 등)의 답과 같은 사실
                r["meta"]["fact_key"] = f"{did}|" + blendmix.N.norm(f"{k}일 이내")
            if r["qa"]["form"] == "value_truefalse" and did == "law:0001":
                assert r["meta"]["fact_key"] == f"{did}|" + blendmix.N.norm(
                    r["qa"]["evidence"]["text"]
                )

    art = _rule_art(world, "blend-cptqa-dup", mutate)
    rc, st, err = BF.run_blend(
        world, world.root / "run-dup", world.params(rule_qa=[world.ref(art)]), name="blend-dup"
    )
    assert rc == 0, (st, err[-1500:])
    m = json.loads((world.out / st["binidx"] / "measures.json").read_text("utf-8"))
    led = m["mix.blend_ledger"]["qa"]["dropped"]["dup_rule"]
    # law:0000 의 조각 셋 × 생성 꼴 셋 = 9 가 지워지고, 그 밖 문서(참거짓 열쇠뿐)는 지워지지 않음
    assert led == 9 and m["mix.qa_attach"]["dup_rule_by_form"] == {"value_cloze": 9}


# ───────────────────────────── 행정규칙 첨부 제외(D2-0575) ─────────────────────────────


@pytest.fixture(scope="module")
def aw(tmp_path_factory: pytest.TempPathFactory) -> BF.World:
    w = BF.World(tmp_path_factory.mktemp("blend-m5-att"))
    docs = []
    for n in range(6):
        d = CF.make_doc("admrul", n)
        d["text"] = BF.PAD * (2 + n % 2) + f"행정규칙 {n}."
        if n >= 3:
            d["id"] = f"md:admrul:{n:04d}"
            d["metadata"]["extractor"] = {"tool": "hwp2md"}
        docs.append(d)
    w.admrul = CF.make_clean(w.out, "blend-admrul-clean", docs, w.reg0, per_shard=50)  # type: ignore[attr-defined]
    # 첨부 문서에 이어진 규칙 문답 둘(붙을 조각은 없음 — 제외 사유가 먼저)
    rows = BF.rule_rows(w.per, w.texts)
    base = copy.deepcopy(rows[0])
    for i in range(2):
        r = copy.deepcopy(base)
        did = "md:admrul:0003"
        r["id"] = f"cpt:article_title:{did}::{i}-{i + 1}"
        r["meta"].update(
            source="admrul",
            source_doc_id=did,
            exposure_key=f"{did}#",
            fact_key=f"{did}|x{i}",
            unit_key=None,
        )
        r["attach"]["doc_id"] = did
        rows.append(r)
    rows.sort(key=lambda r: r["id"])
    w.rule_qa_att = BF.make_rule_qa(
        w.out, w.domain, w.chunks, w.reg0, w.per, w.texts, rows=rows, name="blend-cptqa-att"
    )  # type: ignore[attr-defined]
    return w


def _aparams(
    w: BF.World, over: dict[str, Any] | None = None, *, att_qa: bool = True
) -> dict[str, Any]:
    rq = w.rule_qa_att if att_qa else w.rule_qa  # type: ignore[attr-defined]
    p = w.params(BF.config_views(over), rule_qa=[w.ref(rq)])
    p["corpus"] = [*p["corpus"], w.ref(w.admrul)]  # type: ignore[attr-defined]
    return p


def test_attachment_excluded_with_repo_value(aw: BF.World) -> None:
    assert _repo("cpt.epochs_max.admrul_attachment") == 0  # D2-0575
    rc, st, err = BF.run_blend(aw, aw.root / "run-att0", _aparams(aw), name="blend-att0")
    assert rc == 0, (st, err[-2000:])
    d = aw.out / st["binidx"]
    rows = [r for r in read_jsonl_zst(d / "docs.jsonl.zst") if r["source"] == "admrul"]
    assert rows and not any(r["doc_id"].startswith("md:") for r in rows)
    assert all(r["group"] == "admrul" for r in rows)
    m = json.loads((d / "measures.json").read_text("utf-8"))
    led = m["mix.blend_ledger"]
    assert led["docs"]["dropped"]["excluded_group"] == 3
    assert led["qa"]["dropped"]["excluded_group"] == 2  # 첨부 문서의 문답도 함께 빠짐
    assert "admrul_attachment" not in m["mix.adequacy"]["repeats"]["groups"]
    assert blendmix.postcheck(d) == []


def test_attachment_leak_caught(aw: BF.World) -> None:
    """음성 대조: 첨부 문서가 든 산출(반복 1 로 만든 것)을 반복 0 설정으로 다시 검사하면 사후 검사(mix.epochs_recount)가 잡음."""
    em = {**_repo("cpt.epochs_max"), "admrul_attachment": 1}
    rc, st, err = BF.run_blend(
        aw,
        aw.root / "run-att1",
        _aparams(aw, {"cpt.epochs_max": em}, att_qa=False),
        name="blend-att1",
    )
    assert rc == 0, (st, err[-2000:])
    d = aw.out / st["binidx"]
    assert any(r["doc_id"].startswith("md:") for r in read_jsonl_zst(d / "docs.jsonl.zst"))
    raw = mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]["params"]
    raw = {**raw, "epochs_max": {**raw["epochs_max"], "admrul_attachment": 0}}
    probs = blendmix.postcheck(d, params_raw=raw)
    assert any(n == "mix.epochs_recount" for n, _m in probs), probs
    print("음성 대조[첨부 문서 섞임] →", [m for n, m in probs if n == "mix.epochs_recount"])  # noqa: T201


def test_negative_epochs_refused(aw: BF.World) -> None:
    em = {**_repo("cpt.epochs_max"), "admrul_attachment": -1}
    rc, st, _e = BF.run_blend(
        aw, aw.root / "neg-epochs", _aparams(aw, {"cpt.epochs_max": em}), name="neg-epochs"
    )
    assert rc == 2 and st["error_type"] == "param_invalid"


# ───────────────────────────── 차단목록 부모(D2-0528 ②) ─────────────────────────────


def test_blocklist_parent_v0_same_run_accepted_other_refused(world: BF.World) -> None:
    # 실산출과 같은 모양: 부모 = v0, blocklist.json.inputs = registry_v01 의 registry.json.inputs → 받음
    bl0 = X.make_blocklist(
        world.out,
        world.reg0,
        [],
        items=[("e1", "차단 질문", "차단 답")],
        name="blend-blocklist-on-v0",
    )
    rc, st, err = BF.run_blend(
        world,
        world.root / "run-bl0",
        world.params(blocklist=world.ref(bl0)),
        name="blend-bl0",
    )
    assert rc == 0, (st, err[-1500:])
    # 음성 대조: 다른 보존 판에 매단 차단목록 → 거부
    other = CF.make_registry(world.out, [("law", "law:0098")])
    blx = X.make_blocklist(
        world.out, other, [], items=[("e1", "차단 질문", "차단 답")], name="blend-blocklist-other"
    )
    rc, st, _e = BF.run_blend(
        world, world.root / "neg-blx", world.params(blocklist=world.ref(blx)), name="neg-blx"
    )
    err, items, msg = _fail(st)
    assert rc == 2 and err == "input_invalid" and "inputs.blocklist_parent" in items, (
        err,
        items,
        msg,
    )


# ───────────────────────────── 차단 남은 적중 measure(D2-0576 ① — types.toml binidx.exclusions_applied) ─────────────────────────────


def test_blocklist_residual_measure_and_recount(world: BF.World, repo_caps_run: Path, tmp_path: Path) -> None:
    """blend 가 mix.blocklist_residual(0)·mix.blocklist_dropped(= 장부 차단 탈락)를 냄 — cpt 가 binidx.exclusions_applied 로 읽는 칸.
    음성 대조 둘: ① measure 를 1 로 고침 ② 붙은 문항의 질문·정답을 담은 차단목록으로 다시 검사(남은 적중이 실제로 생김) → 사후 검사가 잡음."""
    m = json.loads((repo_caps_run / "measures.json").read_text("utf-8"))
    assert m["mix.blocklist_residual"] == 0
    assert m["mix.blocklist_dropped"] == m["mix.blend_ledger"]["qa"]["dropped"]["blocklist"]
    d = tmp_path / "resid"
    shutil.copytree(repo_caps_run, d)
    m2 = {**m, "mix.blocklist_residual": 1}
    probs = blendmix.postcheck(d, out=world.out, measures=m2)
    assert any(n == "binidx.exclusions_applied" for n, _m in probs), probs
    # ② 붙은 규칙 문항 하나의 질문·정답을 차단목록에 — 산출은 그대로라 남은 적중 1 이 다시 셈에서 나옴
    q = next(r for r in read_jsonl_zst(repo_caps_run / "qa_items.jsonl.zst") if r["kind"] == "rule")
    rec = next(r for r in BF.rule_rows(world.per, world.texts) if r["id"] == q["id"])
    bl = X.make_blocklist(
        world.out,
        world.reg01,
        [],
        items=[("leak", rec["meta"]["qa"]["question"], rec["meta"]["qa"]["answer"])],
        name="blend-blocklist-leak",
    )
    raw = mf.read_resolved_config(repo_caps_run / mf.RESOLVED_CONFIG_NAME)["body"]["params"]
    raw = {**raw, "blocklist": X.ref(world.out, bl, "b")}
    probs = blendmix.postcheck(repo_caps_run, out=world.out, params_raw=raw)
    hit = [m_ for n, m_ in probs if n == "binidx.exclusions_applied"]
    assert hit and "남은 적중 1" in hit[0], probs
    print("음성 대조[차단 남은 적중] →", hit)  # noqa: T201
