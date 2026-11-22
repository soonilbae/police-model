# SPDX-License-Identifier: Apache-2.0
"""망각 감시 생성 채점 묶음 명령 watchsuite(eval.md §31 · 규칙 ws-1) — 구현자 최소 자기 시험(계약·골든·음성 대조의 정식 시험은 test-engineer 몫).

합성 재료만(probe_support + 이 파일의 지어낸 HAE-RAE 꼴 질문 — 실제 기출·벤치 글 없음), CPU 만.
음성 대조: 묶음에 법 과목 문항을 끼운 사본 · 질문 글을 바꾼 사본 · 장부를 고친 사본(종료 검사가 잡음) · 입력 둘 · 층화 원천에 씨앗 없음 · 모르는 원천.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402
import probe_support as PS  # noqa: E402
import qc_support as QS  # noqa: E402
from pmodel_eval import checks  # noqa: E402
from pmodel_eval import forms as F  # noqa: E402, N812
from pmodel_eval import suitecheck as SC  # noqa: E402, N812
from pmodel_eval import watchsuite as W  # noqa: E402, N812

FX, KF = PS.FX, PS.KF
L = "ABCDE"


def _hae_q(stem: str, opts: list[str]) -> str:
    """HAE-RAE 반입 질문 글의 꼴(질의 틀 — 「### 선택지:」 아래 보기 목록 · 「### 정답:」 + 보기 목록)을 흉내 낸 지어낸 글."""
    block = "\n".join(f"({L[j]}) {t}" for j, t in enumerate(opts))
    return f"다음 질문을 읽고 정답으로 가장 알맞은 것을 고르시요.\n    \n### 질문: \n{stem}\n\n### 선택지: \n{block}\n\n### 정답:\n{opts!r}"


def hae_records() -> list[dict]:
    out = []
    for i in range(4):  # 다듬기 성공
        opts = [f"가상 낱말 {i}-{j}" for j in range(5)]
        r = QS.rec(
            "bench_haerae",
            f"h{i}",
            "general_knowledge-0",
            _hae_q(f"가상 뜻 {i} 의 낱말은?", opts),
            opts,
            choice=i % 5,
        )
        out.append(r)
    opts = [f"가상 낱말 m-{j}" for j in range(5)]  # 보기 목록이 보기와 다름 → stem_unparsed
    out.append(
        QS.rec(
            "bench_haerae",
            "hm",
            "general_knowledge-0",
            _hae_q("가상 뜻 m?", ["다른 글"] * 5),
            opts,
            choice=1,
        )
    )
    opts = [
        "가상 낱말 d-0",
        "가상 낱말 d-1",
        "가상 낱말 d-0",
        "가상 낱말 d-3",
        "가상 낱말 d-4",
    ]  # 같은 보기 둘
    out.append(
        QS.rec(
            "bench_haerae", "hd", "general_knowledge-0", _hae_q("가상 뜻 d?", opts), opts, choice=1
        )
    )
    opts = [f"가상정답{j}" for j in range(5)]  # 정답 글이 질문 머리에 있음
    out.append(
        QS.rec(
            "bench_haerae",
            "ha",
            "general_knowledge-0",
            _hae_q("가상정답2 의 순화어는?", opts),
            opts,
            choice=2,
        )
    )
    out.append(
        QS.rec("bench_haerae", "hc", "csat_law-0", _hae_q("가상 수능?", opts), opts, choice=0)
    )  # 제외 하위
    for r in out:
        r["metadata"]["src"] = {}
    return out


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "out"
    sets = PS.bench_sets()
    sets["hae"] = hae_records()
    for r in sets["mmlu"]:  # 실제 MMLU-Pro 반입과 같은 출처 표시(모델이 늘린 오답 보기)
        r["metadata"]["origin_method"] = "llm_assisted"
    benches = {k: QS.qa(out, f"bench-{k}-qa", v, rights=PS.EVAL_ONLY) for k, v in sets.items()}
    return tmp_path, out, benches


def params(out, art, **extra):
    p = {"watch": [FX.ref(out, art)], "qc_seed": PS.SEED}
    p.update(extra)
    return p


def run_ws(tmp: Path, out: Path, p: dict, tag: str, precheck_only: bool = False):
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"watch_suite": f"ws-{tag}"},
        "params": p,
    }
    r = KF.run_tool("eval", "watchsuite", b, out, tmp / "runs" / tag, python=Path(sys.executable),
                    extra=["--precheck-only"] if precheck_only else None)  # fmt: skip
    art = None
    if r.returncode == 0 and not precheck_only:
        art = out / KF.status(tmp / "runs" / tag, sample=p.get("limit") is not None)["watch_suite"]
    return r, art


def _items(art):
    items, probs = SC.boundary_problems(art)
    assert not probs, probs
    return items


def test_four_sources_end_to_end(world):
    tmp, out, benches = world
    want = {
        "redux": ("kmmlu_redux", 6),
        "pro": ("kmmlu_pro_nonlaw", 4),
        "hae": ("haerae", 4),
        "mmlu": ("mmlu_pro_nonlaw", 4),
    }
    for k, (bench, n) in want.items():
        r, art = run_ws(tmp, out, params(out, benches[k]), k)
        assert r.returncode == 0, r.stderr
        items = _items(art)
        assert len(items) == n and {it["task"] for it in items} == {bench}
        suite = json.loads((art / "suite.json").read_text())
        assert (
            suite["tier"] == "main"
            and suite["watch"]["bench"] == bench
            and suite["seed"] == PS.SEED
        )
        assert json.loads((art / "access.json").read_text()) == {"tier": "main"}
        m = json.loads((art / "measures.json").read_text())["eval.watchsuite"]
        led = m["ledger"]
        assert led["in"] == led["out"] + sum(led["dropped"].values()) and led["out"] == n
        assert checks.postcheck(art) == []
        assert {it["item_origin"] for it in items} == ({"derived"} if k == "mmlu" else {"human"})
        man = json.loads((art / "manifest.json").read_text())
        assert man["type"] == "eval_suite" and man["rights"]["train"] == "deny"
    # KMMLU-Pro: 법 과목·자격 4종 → 평균 밖 벤치(other_bench), 4종 밖 법 과목 → unassigned
    m = json.loads(
        (out / KF.status(tmp / "runs" / "pro")["watch_suite"] / "measures.json").read_text()
    )["eval.watchsuite"]
    assert m["ledger"]["dropped"]["other_bench"] == 3 and m["ledger"]["dropped"]["unassigned"] == 2


def test_haerae_question_cut_and_type_drops(world):
    tmp, out, benches = world
    r, art = run_ws(tmp, out, params(out, benches["hae"]), "hae")
    assert r.returncode == 0, r.stderr
    items = _items(art)
    for it in items:
        q = it["prompt"]["question"]
        assert "### 선택지" not in q and "### 정답" not in q and q.endswith("의 낱말은?")
        assert all(o["text"] not in q for o in it["prompt"]["options"])
    d = json.loads((art / "measures.json").read_text())["eval.watchsuite"]
    assert d["question_cut"] == 4 and d["selected"] == 7
    assert {k: v for k, v in d["ledger"]["dropped"].items() if v} == {
        "stem_unparsed": 1, "duplicate_options": 1, "answer_in_question": 1, "unassigned": 1,
    }  # fmt: skip


def test_same_items_as_probe(world):
    """묶음 문항 = probe 의 같은 벤치 문항 − ws-1 사유(같은 집합에서 출발)."""
    tmp, out, benches = world
    model = GS.make_model(out, name="base", decl=GS.DECL_BASE)
    r, pa = PS.run_probe(tmp, out, PS.probe_params(out, model, benches), "p")
    assert r.returncode == 0, r.stderr
    from pmodel_eval import probeflow as PF  # noqa: PLC0415

    _doc, lines, probs = PF.read_artifact(pa)
    assert not probs
    for k in ("redux", "pro", "hae", "mmlu"):
        r, art = run_ws(tmp, out, params(out, benches[k]), f"s{k}")
        assert r.returncode == 0, r.stderr
        items = _items(art)
        bench = items[0]["task"]
        probe_ids = {ln["item_id"] for ln in lines if ln["bench"] == bench}
        m = json.loads((art / "measures.json").read_text())["eval.watchsuite"]
        got = {it["id"] for it in items}
        assert got <= probe_ids and m["selected"] == len(probe_ids)
        ws_drop = sum(
            m["ledger"]["dropped"][x]
            for x in (
                "origin_not_allowed",
                "stem_unparsed",
                "duplicate_options",
                "answer_in_question",
            )
        )
        assert len(probe_ids) - len(got) == ws_drop


def test_deterministic_two_roots(tmp_path):
    ids = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "out"
        art_in = QS.qa(out, "bench-mmlu-qa", PS.bench_sets()["mmlu"], rights=PS.EVAL_ONLY)
        r, art = run_ws(tmp_path / tag, out, params(out, art_in), "x")
        assert r.returncode == 0, r.stderr
        ids.append(json.loads((art / "manifest.json").read_text())["content_id"])
    assert ids[0] == ids[1]


def test_rerun_after_crash_leftover(tmp_path):
    """중간 상태 없음(한 번에 원자적 commit — 실데이터 가장 긴 원천 약 10초): 죽은 실행이 남긴 임시 폴더가 있어도 다시 돌리면 같은 content_id."""
    from pmodel_eval._vendor import manifest as M  # noqa: PLC0415

    ids = []
    for tag, crash in (("clean", False), ("crash", True)):
        out = tmp_path / tag / "out"
        art_in = QS.qa(out, "bench-redux-qa", PS.bench_sets()["redux"], rights=PS.EVAL_ONLY)
        if crash:  # 죽은 실행의 흔적 — 쓰다 만 임시 산출 폴더
            junk = out / "eval" / "ws-x" / f"{M.TMP_DIR_PREFIX}dead"
            (junk / "items").mkdir(parents=True)
            (junk / "suite.json").write_text("{")
        r, art = run_ws(tmp_path / tag, out, params(out, art_in), "x")
        assert r.returncode == 0, r.stderr
        ids.append(json.loads((art / "manifest.json").read_text())["content_id"])
    assert ids[0] == ids[1]


def test_evaluate_generation_consumes_suite(world):
    """하류가 실제로 풀림 — 이 묶음을 evaluate 생성 채점(render-7 · 가짜 생성 엔진)이 경계 검사 통과로 받음."""
    tmp, out, benches = world
    r, art = run_ws(tmp, out, params(out, benches["hae"]), "g")
    assert r.returncode == 0, r.stderr
    model = GS.make_model(out)
    r, res = GS.run_eval(tmp, out, GS.gen_params(out, art, model), "gen")
    assert r.returncode == 0, r.stderr
    m = json.loads((res / "measures.json").read_text())
    assert m["eval.n"] == 4 and set(m["eval.by_task"]) == {"haerae"}


def test_sample_limit(world):
    tmp, out, benches = world
    r, art = run_ws(tmp, out, params(out, benches["redux"], limit=2), "lim")
    assert r.returncode == 0, r.stderr
    assert len(_items(art)) == 2
    m = json.loads((art / "measures.json").read_text())
    assert m["eval.watchsuite"]["ledger"]["dropped"]["beyond_limit"] == 4
    assert m["eval.sample"] == {"limit": 2, "units_in": 6, "units_taken": 2}


@pytest.mark.parametrize(
    ("mut", "want"),
    [
        ("two_inputs", "watchsuite.params_consistent"),
        ("no_seed_mmlu", "watchsuite.params_consistent"),
        ("foreign_key", "watchsuite.params_consistent"),
    ],
)
def test_precheck_rejects(world, mut, want):
    tmp, out, benches = world
    if mut == "two_inputs":
        p = {
            "watch": [FX.ref(out, benches["redux"]), FX.ref(out, benches["pro"])],
            "qc_seed": PS.SEED,
        }
    elif mut == "no_seed_mmlu":
        p = {"watch": [FX.ref(out, benches["mmlu"])]}
    else:
        p = params(out, benches["redux"], row="x")
    r, _a = run_ws(tmp, out, p, mut, precheck_only=True)
    assert r.returncode == 2 and want in r.stderr


def test_unknown_source_rejected(world):
    tmp, out, _b = world
    art = QS.qa(out, "bench-fx-qa", QS.bench_records(), rights=PS.EVAL_ONLY)
    r, _a = run_ws(tmp, out, params(out, art), "unk", precheck_only=True)
    assert r.returncode == 2 and "inputs.source_known" in r.stderr


def _copy(art: Path, tmp: Path) -> Path:
    dst = art.parent / (art.name + "-mut")
    shutil.copytree(art, dst)
    (dst / "manifest.json").unlink()
    return dst


def _rewrite(dst: Path, items: list[dict]) -> None:
    for f in (dst / "items").iterdir():
        f.unlink()
    F.write_sharded(dst / "items", items, 20000)


def test_postcheck_negative_controls(world):
    tmp, out, benches = world
    r, art = run_ws(tmp, out, params(out, benches["pro"]), "neg")
    assert r.returncode == 0, r.stderr
    from pmodel_eval import watchflow as WF  # noqa: PLC0415
    from pmodel_eval._vendor import manifest as M  # noqa: PLC0415

    prm = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    items = _items(art)
    # ① 법 과목 문항을 끼움 → 다시 짓기 + 법 경계 둘 다
    law = next(r for r in PS.bench_sets()["pro"] if r["id"].endswith(":l0"))
    li, _ = W.item_of(law, "kmmlu_pro_nonlaw", None, W.rule())
    dst = _copy(art, tmp)
    _rewrite(dst, sorted([*items, li], key=lambda x: x["id"]))
    s = json.loads((dst / "suite.json").read_text())
    s["tasks"]["kmmlu_pro_nonlaw"]["n"] += 1
    (dst / "suite.json").write_text(json.dumps(s))
    got = WF.postcheck(dst, prm, out)
    assert any("eval.watchsuite_law_outside" in g for g in got) and any(
        "eval.watchsuite_recompute" in g for g in got
    )
    shutil.rmtree(dst)
    # ② 질문 글을 바꿈 → 다시 짓기
    dst = _copy(art, tmp)
    it2 = [dict(x) for x in items]
    it2[0] = {
        **it2[0],
        "prompt": {**it2[0]["prompt"], "question": it2[0]["prompt"]["question"] + " (고침)"},
    }
    _rewrite(dst, it2)
    assert any("eval.watchsuite_recompute" in g for g in WF.postcheck(dst, prm, out))
    shutil.rmtree(dst)
    # ③ 장부를 고침 → measure 다시 셈
    dst = _copy(art, tmp)
    m = json.loads((dst / "measures.json").read_text())
    m["eval.watchsuite"]["ledger"]["dropped"]["other_bench"] = 0
    (dst / "measures.json").write_text(json.dumps(m))
    assert any("measure eval.watchsuite" in g for g in WF.postcheck(dst, prm, out))
    shutil.rmtree(dst)
    # 되돌린 원본은 통과
    assert WF.postcheck(art, prm, out) == []


def test_origin_map_unit():
    r = W.rule()
    rec = PS.bench_sets()["redux"][0]
    assert W.item_of(rec, "kmmlu_redux", None, r)[0]["item_origin"] == "human"
    rec["metadata"]["origin_method"] = "llm_assisted"
    assert W.item_of(rec, "kmmlu_redux", None, r)[0]["item_origin"] == "derived"
    for bad in ("unknown", "llm_prohibited", "doc", None):
        rec["metadata"]["origin_method"] = bad
        assert W.item_of(rec, "kmmlu_redux", None, r) == (None, "origin_not_allowed")


def test_cut_question_unit():
    spec = {"marker": "### 선택지:", "verify": "options_listed"}
    opts = ["가상 하나", "가상 둘\n이어짐"]
    q = "머리 글\n### 선택지: \n(A) 가상 하나\n(B) 가상 둘\n이어짐\n\n### 정답:\n[...]"
    assert W.cut_question(q, opts, spec) == "머리 글"
    assert W.cut_question("머리\n### 선택지:\n(A) 다른\n(B) 가상 둘", opts, spec) is None
    assert W.cut_question(q + "\n### 선택지:\n(A) 가상 하나", opts, spec) is None  # 표지 둘
    assert W.cut_question("표지 없음", opts, spec) is None
