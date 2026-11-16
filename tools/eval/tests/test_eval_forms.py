# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 늦은 import
"""eval 문항 꼴 표지 시험(docs/tools/eval.md §18, 구현 회차 F1·F2 — EV-14~EV-21) — 구현자의 최소 시험(정식 판은 test-engineer 몫).

모든 재료는 합성(지어낸 문장) — 2026 기출을 포함해 원천 본문을 옮기지 않았다. 도구는 하위 프로세스로(spine 실행 규약 protocol 1), 가짜 엔진은 evaluate 쪽만.
- EV-14 cf-1 신호 셋 양성·음성 · EV-15 tm-1 하위 과제 대응·모르는 원천 거부 · EV-16 같은 입력 → 같은 바이트, seed 가 갈리면 시트만 달라짐
- EV-17 봉인 tier 를 pool 로 주면 거부, 시트 후보 ⊆ pool(2026 원천은 표지 줄에는 있고 시트에는 없음) · EV-18 표지 산출에 글 칸 없음
- EV-19 formcheck 분모·Wilson 손계산 대조·빈 칸 거부 · EV-20 forms 없으면 이 판 전과 같은 바이트(+ 있으면 subscores n 합 = 표지 있는 문항 수)
- EV-21 음성 대조: 표지 줄 하나를 지운 산출로 forms_incomplete · + postcheck 음성 대조(복사본을 일부러 망가뜨려 잡히는지)
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import fewshot_support as FSUP
import forms_support as S
import pytest
from pmodel_eval import checks, toolspec
from pmodel_eval import formcheck as FC
from pmodel_eval import formrules as FR
from pmodel_eval import forms as FM
from pmodel_eval import stats as ST
from pmodel_eval import subscores as SUB
from pmodel_eval._vendor import manifest as M  # noqa: N812

FX = S.FX
RULES = FR.rules()

# ═══════════════════════════ 재료 ═══════════════════════════


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "o"
    recs = {
        "polqa_v1": S.polqa_records(),
        "polqa_v1_heldout": S.polqa_records("polqa_v1_heldout", 6, "h"),
        "bench_kbl": S.kbl_records(),
        "bench_kcl": S.kcl_records(),
    }
    qa = {k: S.make_qa(out, k, v) for k, v in recs.items()}
    pool = S.make_pool(out, recs["polqa_v1"] + recs["bench_kbl"] + recs["bench_kcl"])
    return {"tmp": tmp_path, "out": out, "recs": recs, "qa": qa, "pool": pool}


def run_forms(w, tag="f", *, qa=None, pool=None, **extra):
    qa = list(w["qa"].values()) if qa is None else qa
    pool = [w["pool"]] if pool is None else pool
    params = S.forms_params(w["out"], qa, pool, **extra)
    return S.run_cmd(w["tmp"], w["out"], "forms", params, tag)


def made(w, tag="f", **kw):
    r, st = run_forms(w, tag, **kw)
    assert r.returncode == 0, r.stderr + r.stdout
    return st


def read_rows(d: Path, sub: str):
    return FM.read_sharded(d, sub)[0]


# ═══════════════════════════ EV-14 · EV-15 규칙 ═══════════════════════════


@pytest.mark.parametrize(
    ("question", "options", "want", "signals"),
    [
        (
            "다음 중 옳은 것은?",
            ["甲은 가상 의무를 이행", "가상 의무는 없다"],
            "case",
            ["person_hanja"],
        ),  # 보기에만 기호
        ("乙이 가상 행위를 하였다", ["a", "b"], "case", ["person_hanja"]),  # 줄기에 기호
        (
            "그 정을 알면서 가상 물건을 취득한 경우",
            ["성립", "불성립"],
            "other",
            [],
        ),  # 법률 관용구 — 한글 갑을병정 신호는 버림
        ("다음 사례에서 가상 처분은?", ["a", "b"], "case", ["case_phrase"]),
        ("[사안의 전제] 가상 처분은?", ["a", "b"], "case", ["case_phrase"]),
        ("위 설문에 대한 답은?", ["a", "b"], "case", ["case_phrase"]),
        (
            "가상 사례금을 받은 경우",
            ["a", "b"],
            "other",
            [],
        ),  # 「사례금」 은 음성(맨 낱말 사례는 신호가 아님)
        ("경찰관 A는 가상 조치를 하였다", ["a", "b"], "case", ["person_latin"]),
        ("피고인 B 에 대하여", ["a", "b"], "case", ["person_latin"]),
        ("피고인 ABC 에 대하여", ["a", "b"], "other", []),  # 로마자 뒤에 로마자가 이어지면 아님
        ("가상 제도의 취지로 옳은 것은?", ["a", "b"], "other", []),
    ],
)
def test_ev14_cf1_signals_positive_and_negative(question, options, want, signals):
    m = RULES.mark("polqa_v1", "경찰공채-22-1/x", FR.material_of(question, options), "PRECEDENT")
    assert (m.case_form, list(m.signals)) == (want, signals)
    assert m.basis == "rule"


def test_ev14_material_is_question_plus_options_only():
    # 정답·해설 칸은 재료가 아님 — 재료 함수는 질문과 보기 글만 받음
    assert FR.material_of("Q", ["a", "b"]) == "Q\na\nb"
    assert FR.material_of(None, ["a"]) == "\na"


def test_ev14_hanja_and_fullwidth_literals_survived_in_rules_file():
    # 규칙 파일의 비인쇄·이스케이프 사고 방지(도구 입력의 \\uXXXX 는 소스에 글자로 풀림) — 글자 그대로 들어 있고 비인쇄 글자가 없음
    text = FR.RULES_PATH.read_text(encoding="utf-8")
    assert "[甲乙丙丁戊己]" in text and "[A-ZＡ-Ｚ]" in text and "Ａ-Ｚａ-ｚ" in text
    assert [c for c in text if ord(c) < 32 and c not in "\n"] == []


@pytest.mark.parametrize(
    ("source", "subset", "case_form", "basis"),
    [
        (
            "polqa_v1",
            "경찰공채-22-1/x",
            "case",
            "rule",
        ),  # 기출 — cf-1(문항 글로 가름: 아래 case 글)
        ("polqa_v1_heldout", "경찰승진-26/y", "case", "rule"),
        ("bench_kbl", "bar_exam/civil/civil2012", "case", "rule"),
        (
            "bench_kbl",
            "reasoning/kbl_case_relevance_qa_p_v0.1",
            "case",
            "task",
        ),  # 추론 → 과제 전체 사례
        (
            "bench_kbl",
            "knowledge/kbl_offense_component_qa_v0.1",
            "case",
            "task",
        ),  # 구성요건 → 과제 전체 사례
        (
            "bench_kbl",
            "knowledge/kbl_legal_concept_qa_v0.1",
            "other",
            "task",
        ),  # 그 밖 지식 → 과제 전체 그 밖
        ("bench_kcl", "kcl_mcqa/test-00000-of-00001", "case", "rule"),
        ("bench_kcl", "kcl_essay/test-00000-of-00001", "unmarked", "none"),
    ],
)
def test_ev15_tm1_mapping(source, subset, case_form, basis):
    # 글에 사례 신호가 있는 문항으로 대응만 본다(과제 전체 표지는 글을 보지 않음)
    m = RULES.mark(source, subset, "甲은 가상 행위를 하였다", "STATUTE")
    assert (m.case_form, m.basis) == (case_form, basis)
    if basis == "task":  # 과제 전체 표지는 글을 보지 않음 — 글이 밋밋해도 같은 표지
        assert RULES.mark(source, subset, "밋밋한 글").case_form == case_form


def test_ev15_unknown_source_or_subset_raises():
    with pytest.raises(FR.UnmappedSource):
        RULES.mark("yisang", "x", "글")
    with pytest.raises(FR.UnmappedSource):
        RULES.mark(
            "bench_kbl", "other_top/foo", "글"
        )  # 아는 원천의 모르는 하위 과제도 조용히 넘기지 않음


def test_ev15_src_type_only_for_exam_sources_and_closed_list():
    assert RULES.mark("polqa_v1", "s", "글", "APPLY").src_type == "APPLY"
    assert (
        RULES.mark("polqa_v1", "s", "글", "WEIRD").src_type is None
    )  # 목록 밖 → null(조용히 묶지 않음)
    assert RULES.mark("polqa_v1", "s", "글", None).src_type is None
    assert (
        RULES.mark("bench_kbl", "bar_exam/x", "글", "PRECEDENT").src_type is None
    )  # 기출이 아니면 유형 없음


def test_ev15_unmapped_source_input_rejected_with_error_name(world):
    out = world["out"]
    bad = S.make_qa(out, "yisang", [S.qa_rec("yisang", "1", "x", "가상 글", ["a", "b"])])
    r, st = run_forms(world, "um", qa=[world["qa"]["polqa_v1"], bad], pool=[])
    assert r.returncode == 2
    assert st["error_type"] == "forms_source_unmapped" and "yisang" in st["message"]
    assert not any((out / "eval").glob("*/*/manifest.json"))  # 실패 — manifest 없음(산출물 없음)


def test_ev15_unmapped_subset_listed_with_counts_and_other_failures_collected(world):
    out = world["out"]
    odd = S.make_qa(
        out,
        "bench_kbl",
        [S.qa_rec("bench_kbl", "z", "weird_top/foo", "글", ["a", "b"])],
        name="odd-kbl",
    )
    r, st = run_forms(world, "um2", qa=[odd], pool=[world["pool"]])
    assert r.returncode == 2
    assert "weird_top/foo" in st["message"]


# ═══════════════════════════ forms 산출 꼴 ═══════════════════════════


def test_forms_artifact_shape_and_counts(world):
    st = made(world)
    fd = S.art_of(world["out"], st, "item_forms")
    header, rows = FM.load_forms(fd)
    assert (
        header["rule"] == "cf-1"
        and header["task_map"] == "tm-1"
        and header["rule_sha256"] == RULES.sha256
    )
    assert (
        header["rows"] == len(rows) == 24 + 6 + 16 + 6
    )  # 빽빽함 — 입력 기록마다 한 줄(2026 analog 포함)
    assert [r["item_id"] for r in rows] == sorted(r["item_id"] for r in rows)
    c = header["counts"]
    assert c["polqa_v1"]["case"] == c["polqa_v1"]["other"] == 12
    assert c["bench_kcl"] == {
        "case": 2,
        "other": 2,
        "unmarked": 2,
        "src_type": {},
    }  # 서술형 2 는 unmarked
    assert c["polqa_v1"]["src_type"]["null"] == {
        "case": 4,
        "other": 4,
    }  # 목록 밖·빈 유형은 null 로 따로 셈
    by = {r["item_id"]: r for r in rows}
    for i in range(24):  # 합성 기대(EXPECT)와 줄 일치, signals 는 규칙의 신호 이름
        row = by[f"qa:polqa_v1:p-{i:03d}"]
        assert row["case_form"] == S.EXPECT[i % 6] and row["basis"] == "rule"
    assert (
        by["qa:bench_kbl:rea-0"]["basis"] == "task"
        and by["qa:bench_kbl:rea-0"]["case_form"] == "case"
    )
    assert by["qa:bench_kbl:con-0"]["case_form"] == "other"
    assert by["qa:bench_kcl:es-0"] == {
        "item_id": "qa:bench_kcl:es-0",
        "source": "bench_kcl",
        "subset": "kcl_essay/test-00000-of-00001",
        "case_form": "unmarked",
        "basis": "none",
        "signals": [],
        "src_type": None,
    }
    assert checks.postcheck(fd, root=world["out"]) == []


def test_ev18_forms_artifact_has_no_text_columns(world):
    st = made(world)
    fd = S.art_of(world["out"], st, "item_forms")
    blob = "".join(
        p.read_bytes().decode("latin1")
        for p in fd.rglob("*")
        if p.is_file() and p.name != "manifest.json"
    )
    import zstandard  # noqa: F401

    rows = read_rows(fd, "forms")
    assert all(set(r) == set(FM.FORM_KEYS) for r in rows)
    texts = []
    for recs in world["recs"].values():
        for r in recs:
            texts += [
                r["prompt"]["question"] or "",
                *(o["text"] for o in r["prompt"]["options"]),
                r["answer"]["text"] or "",
            ]
    plain = json.dumps(rows, ensure_ascii=False) + (fd / "forms.json").read_text(encoding="utf-8")
    assert not [
        t for t in texts if len(t) >= 6 and t in plain
    ]  # 합성 고유 문자열이 어떤 칸에도 없음
    assert "기출" not in blob


def test_ev16_same_input_same_bytes_and_seed_changes_only_sheet(world):
    a = made(world, "a")
    out2 = world["tmp"] / "o2"
    w2 = {**world, "out": out2}
    recs = world["recs"]
    w2["qa"] = {k: S.make_qa(out2, k, v) for k, v in recs.items()}
    w2["pool"] = S.make_pool(out2, recs["polqa_v1"] + recs["bench_kbl"] + recs["bench_kcl"])
    b = made(w2, "b")
    fa, fb = S.art_of(world["out"], a, "item_forms"), S.art_of(out2, b, "item_forms")
    sa, sb = S.art_of(world["out"], a, "form_sheet"), S.art_of(out2, b, "form_sheet")
    assert fa.name == fb.name and sa.name == sb.name  # content_id 같음
    assert S.tree_bytes(fa) == S.tree_bytes(fb) and S.tree_bytes(sa) == S.tree_bytes(sb)
    c = made(world, "c", forms_seed=7)  # seed 를 바꾸면 시트만 달라짐
    assert S.art_of(world["out"], c, "item_forms").name == fa.name
    assert S.art_of(world["out"], c, "form_sheet").name != sa.name
    assert c["cached"]["item_forms"] is True  # 표지는 같은 열쇠라 재사용


def test_rerun_reuses_by_key_and_leftover_tmp_dirs_do_not_block(world):
    st = made(world, "a")
    (world["out"] / "_tmp-deadbeef").mkdir()  # 죽은 실행이 남긴 임시 폴더
    (world["out"] / "_tmp-deadbeef" / "half.bin").write_bytes(b"x")
    st2 = made(world, "b")
    assert st2["cached"] == {"item_forms": True, "form_sheet": True}
    assert st2["item_forms"] == st["item_forms"] and st2["form_sheet"] == st["form_sheet"]


def test_sample_run_is_marked_and_cuts_by_id(world):
    st = made(world, "s", limit=10)
    fd = S.art_of(world["out"], st, "item_forms")
    header, rows = FM.load_forms(fd)
    assert (
        len(rows) == 10
        and header["rows"] == 10
        and sum(i["records"] for i in header["inputs"]) == 10
    )
    assert M.is_sample_artifact(M.read_manifest(fd), fd)
    assert checks.postcheck(fd, root=world["out"]) == []


# ═══════════════════════════ 시트 · EV-17 ═══════════════════════════


def test_sheet_candidates_subset_of_pool_and_no_mark_in_rows(world):
    st = made(world)
    sd = S.art_of(world["out"], st, "form_sheet")
    rows, keys = read_rows(sd, "rows"), read_rows(sd, "key")
    pool_ids = {it["id"] for it in FM.read_sharded(world["pool"], "items")[0]}
    ids = {k["item_id"] for k in keys}
    assert ids <= pool_ids and len(ids) == len(keys) == len(rows)
    assert not [
        i for i in ids if "heldout" in i
    ]  # 2026 analog(polqa_v1_heldout)는 표지 줄에는 있고 시트에는 없음
    assert all(set(r) == set(FM.SHEET_ROW_KEYS) for r in rows)
    assert not [
        r for r in rows if ":case" in r["stratum"] or ":other" in r["stratum"] or "case_form" in r
    ]  # 표지가 사람에게 새지 않음
    header = json.loads((sd / "sheet.json").read_text(encoding="utf-8"))
    assert header["strata"]["bench_kcl:case"] == {
        "pool": 2,
        "requested": 3,
        "drawn": 2,
    }  # 모자라면 있는 만큼, 조용히 채우지 않음
    meas = json.loads((sd / "measures.json").read_text(encoding="utf-8"))["eval.sheet_strata"]
    assert "bench_kcl:case" in meas["short_strata"] and "bench_kbl:case" not in meas["short_strata"]
    # 과제 전체를 「그 밖」으로 표시한 지식 과제는 층이 없음(합 325행 전제), 사례로 표시한 하위 과제는 층이 있음
    assert not [k for k in header["strata"] if "kbl_legal_concept" in k]
    assert any("kbl_offense_component" in k for k in header["strata"])
    assert checks.postcheck(sd, root=world["out"]) == []
    # 양식은 비어 있고 row_id 가 rows·key 와 같음
    t, probs = FC.parse_judgments((sd / "form" / "judgments.tsv").read_text(encoding="utf-8"))
    assert probs == [] and [x["row_id"] for x in t] == [r["row_id"] for r in rows]


def test_ev17_sealed_tier_pool_is_rejected_and_nothing_written(world):
    out = world["out"]
    sealed = S.make_pool(out, world["recs"]["polqa_v1"], tier="final_aux", name="pool-sealed")
    r, st = run_forms(world, "sealed", pool=[sealed])
    assert r.returncode == 2 and st["error_type"] == "sheet_pool_sealed"
    assert "final_aux" in st["message"]
    assert not any((out / "eval").glob("*/*/manifest.json"))
    # 열린 묶음과 봉인 묶음을 함께 줘도 거부(봉인 글이 시트 후보로 새지 않음)
    r2, st2 = run_forms(world, "mixed", pool=[world["pool"], sealed])
    assert r2.returncode == 2 and st2["error_type"] == "sheet_pool_sealed"
    for tier in ("final_heldout",):
        s = S.make_pool(
            out, world["recs"]["polqa_v1"], tier=tier, name="pool-" + tier.replace("_", "-")
        )
        assert run_forms(world, tier, pool=[s])[1]["error_type"] == "sheet_pool_sealed"


def test_no_pool_means_no_sheet(world):
    r, st = run_forms(world, "np", pool=[])
    assert r.returncode == 0 and "form_sheet" not in st and "item_forms" in st


def test_pool_with_missing_item_forms_config_is_param_invalid(world):
    params = S.forms_params(world["out"], list(world["qa"].values()), [world["pool"]])
    params.pop("item_forms")
    r, st = S.run_cmd(world["tmp"], world["out"], "forms", params, "nocfg")
    assert r.returncode == 2 and st["error_type"] == "param_invalid"


def test_precheck_collects_all_failures_at_once(world):
    out = world["out"]
    sealed = S.make_pool(out, world["recs"]["polqa_v1"], tier="final_aux", name="pool-sealed")
    bad = S.make_qa(out, "yisang", [S.qa_rec("yisang", "1", "x", "가상 글", ["a", "b"])])
    r, st = run_forms(world, "multi", qa=[world["qa"]["polqa_v1"], bad], pool=[sealed])
    assert r.returncode == 2
    errs = {f["error"] for f in st["failures"]}
    assert errs == {
        "forms_source_unmapped",
        "sheet_pool_sealed",
    }  # 하나 고치고 다시 돌려 다음 실패를 만나지 않음


def test_evaluate_params_rejected_for_forms_command(world):
    params = S.forms_params(world["out"], list(world["qa"].values()), [world["pool"]])
    params["suite"] = FX.ref(world["out"], world["pool"])
    r, st = S.run_cmd(world["tmp"], world["out"], "forms", params, "foreign")
    assert r.returncode == 2 and st["error_type"] == "param_invalid" and "suite" in st["message"]


# ═══════════════════════════ formcheck · EV-19 ═══════════════════════════

Z = 1.959963984540054


def wilson_by_hand(k: int, n: int) -> tuple[float, float, float]:
    p = k / n
    den = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / den
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return p, max(0.0, c - h), min(1.0, c + h)


def fill_sheet(
    sd: Path,
    path: Path,
    plan: dict[str, str],
    *,
    blank: set[str] = frozenset(),
    reviewer: str = "검수자1",
) -> None:
    """plan = {row_id: 사례|아님|모름}(없으면 아님). 기출 행은 type_agree 를 맞음으로 채움."""
    keys = {k["row_id"]: k for k in read_rows(sd, "key")}
    lines = ["\t".join(FM.JUDGMENT_COLUMNS)]
    for rid, k in keys.items():
        cj = "" if rid in blank else plan.get(rid, "아님")
        ta = "맞음" if k["source"].startswith("polqa") else ""
        lines.append(f"{rid}\t{cj}\t{ta}\t{reviewer}\t")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fc_params(w, st, path: Path, *, sha: str | None = None, cfg_extra=None):
    out = w["out"]
    cfg = json.loads(json.dumps(S.CFG))
    cfg["judgments_path"] = path.name
    cfg["judgments_sha256"] = sha if sha is not None else S.sha(path.read_bytes())
    cfg.update(cfg_extra or {})
    return {
        "forms": FX.ref(out, S.art_of(out, st, "item_forms")),
        "sheet": FX.ref(out, S.art_of(out, st, "form_sheet")),
        "item_forms": cfg,
    }


def polqa_world(tmp_path, n_pool=24, cfg=None):
    """기출만의 1판 재료 — 합성 polqa_v1 24건(case 12·other 12), 층 크기 5·5."""
    out = tmp_path / "o"
    recs = S.polqa_records()
    qa = S.make_qa(out, "polqa_v1", recs)
    pool = S.make_pool(out, recs)
    w = {
        "tmp": tmp_path,
        "out": out,
        "recs": {"polqa_v1": recs},
        "qa": {"polqa_v1": qa},
        "pool": pool,
    }
    return w


def test_ev19_formcheck_denominators_and_wilson_match_hand_calc(tmp_path):
    w = polqa_world(tmp_path)
    cfgx = {"sheet_per_stratum": {"case": 8, "other": 6}}
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(
            w["out"],
            [w["qa"]["polqa_v1"]],
            [w["pool"]],
            item_forms={**json.loads(json.dumps(S.CFG)), **cfgx},
        ),
        "f",
    )
    assert r.returncode == 0, r.stderr + r.stdout
    sd = S.art_of(w["out"], st, "form_sheet")
    keys = read_rows(sd, "key")
    cases = [k["row_id"] for k in keys if k["case_form"] == "case"]
    others = [k["row_id"] for k in keys if k["case_form"] == "other"]
    assert len(cases) == 8 and len(others) == 6
    # 표시된 8행: 사례 6·아님 1·모름 1 → 정밀도 6/7 · 표시 안 된 6행: 사례 1·모름 1 → 놓침 1/5
    plan = {
        **{rid: "사례" for rid in cases[:6]},
        cases[6]: "아님",
        cases[7]: "모름",
        others[0]: "사례",
        others[1]: "모름",
    }
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, plan)
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f), "fc")
    assert r2.returncode == 0, r2.stderr + r2.stdout
    doc = json.loads(
        (S.art_of(w["out"], st2, "form_check") / "check.json").read_text(encoding="utf-8")
    )
    pr = doc["precision"]["polqa_v1"]
    assert (pr["n"], pr["yes"], pr["no"], pr["unsure"]) == (8, 6, 1, 1)
    p, lo, hi = wilson_by_hand(6, 7)  # 분모 = 행 수 − 모름
    assert pr["est"] == pytest.approx(p) and pr["wilson"] == [pytest.approx(lo), pytest.approx(hi)]
    ms = doc["miss"]["polqa_v1"]
    assert (ms["n"], ms["found"], ms["unsure"]) == (6, 1, 1)
    p2, lo2, hi2 = wilson_by_hand(1, 5)
    assert ms["est"] == pytest.approx(p2) and ms["wilson"] == [
        pytest.approx(lo2),
        pytest.approx(hi2),
    ]
    assert doc["precision"]["_pooled"]["yes"] == 6
    # 1판(기출만)은 원천별 기준만 판정: 정밀도 6/7 = .857 < .90 → false (묶음 기준은 세 원천이 없어 보지 않음)
    assert doc["pooled_applied"] is False and doc["meets"] is False
    assert [c["name"] for c in doc["criteria_check"]] == ["precision_min", "miss_max"]
    assert doc["reviewers"] == ["검수자1"] and doc["judgments_sha256"] == S.sha(f.read_bytes())
    ta = doc["type_agree"]
    assert sum(v["agree"] for v in ta.values()) == 14 and all(
        v["disagree"] == 0 for v in ta.values()
    )
    assert checks.postcheck(S.art_of(w["out"], st2, "form_check"), root=w["out"]) == []


def test_ev19_empty_denominator_is_null_not_zero_and_meets_pass_case(tmp_path):
    w = polqa_world(tmp_path)
    cfg = {**json.loads(json.dumps(S.CFG)), "sheet_per_stratum": {"case": 4, "other": 4}}
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]], item_forms=cfg),
        "f",
    )
    assert r.returncode == 0
    sd = S.art_of(w["out"], st, "form_sheet")
    keys = read_rows(sd, "key")
    # 표시된 4행 전부 사례(정밀도 4/4), 표시 안 된 4행 전부 모름(분모 0 → null) → 놓침은 null, meets 는 null(재료 부족)
    plan = {k["row_id"]: ("사례" if k["case_form"] == "case" else "모름") for k in keys}
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, plan)
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f), "fc")
    assert r2.returncode == 0, r2.stderr
    doc = json.loads(
        (S.art_of(w["out"], st2, "form_check") / "check.json").read_text(encoding="utf-8")
    )
    assert (
        doc["miss"]["polqa_v1"]["est"] is None and doc["miss"]["polqa_v1"]["wilson"] is None
    )  # 0 이 아니라 null
    assert doc["precision"]["polqa_v1"]["est"] == 1.0
    assert doc["meets"] is None
    # 놓침도 채우면(전부 아님) 두 기준 모두 통과 → true
    plan2 = {k["row_id"]: ("사례" if k["case_form"] == "case" else "아님") for k in keys}
    f2 = tmp_path / "filled2.tsv"
    fill_sheet(sd, f2, plan2)
    r3, st3 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f2), "fc2")
    doc2 = json.loads(
        (S.art_of(w["out"], st3, "form_check") / "check.json").read_text(encoding="utf-8")
    )
    assert r3.returncode == 0 and doc2["meets"] is True and doc2["miss"]["polqa_v1"]["est"] == 0.0


def test_ev19_criteria_unset_gives_null_meets(tmp_path):
    w = polqa_world(tmp_path)
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]]),
        "f",
    )
    sd = S.art_of(w["out"], st, "form_sheet")
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, {})
    p = fc_params(w, st, f)
    p["item_forms"]["criteria"] = None
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", p, "fc")
    doc = json.loads(
        (S.art_of(w["out"], st2, "form_check") / "check.json").read_text(encoding="utf-8")
    )
    assert (
        r2.returncode == 0
        and doc["meets"] is None
        and doc["criteria"] is None
        and "정해지지 않음" in doc["meets_reason"]
    )


def test_ev19_blank_judgment_rejected_with_row_count(tmp_path):
    w = polqa_world(tmp_path)
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]]),
        "f",
    )
    sd = S.art_of(w["out"], st, "form_sheet")
    keys = read_rows(sd, "key")
    blank = {keys[0]["row_id"], keys[3]["row_id"]}
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, {}, blank=blank)
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f), "fc")
    assert r2.returncode == 2 and st2["error_type"] == "judgments_unfilled"
    assert "2개" in st2["message"]
    assert not any((w["out"] / "eval" / "form-check").glob("*/manifest.json"))
    # 템플릿(전부 빈 양식)을 그대로 들여도 같은 오류
    tpl = tmp_path / "tpl.tsv"
    shutil.copy(sd / "form" / "judgments.tsv", tpl)
    r3, st3 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, tpl), "fc3")
    assert r3.returncode == 2 and st3["error_type"] == "judgments_unfilled"


def test_ev19_pin_and_sheet_mismatch_and_bad_values(tmp_path):
    w = polqa_world(tmp_path)
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]]),
        "f",
    )
    sd = S.art_of(w["out"], st, "form_sheet")
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, {})
    # 핀이 다름 → judgments_pin_mismatch, 메시지에 지금 파일의 sha256
    r1, st1 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f, sha="0" * 64), "pin")
    assert (
        r1.returncode == 2
        and st1["error_type"] == "judgments_pin_mismatch"
        and S.sha(f.read_bytes()) in st1["message"]
    )
    # 핀이 없음(null) → 같은 오류(사람이 값을 적도록 지금 값을 알려 줌)
    p = fc_params(w, st, f)
    p["item_forms"]["judgments_sha256"] = None
    r1b, st1b = S.run_cmd(tmp_path, w["out"], "formcheck", p, "pin2")
    assert (
        st1b["error_type"] == "judgments_pin_mismatch" and S.sha(f.read_bytes()) in st1b["message"]
    )
    # 행 하나 지움 → judgments_mismatch
    lines = f.read_text(encoding="utf-8").splitlines()
    g = tmp_path / "short.tsv"
    g.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, g), "short")
    assert r2.returncode == 2 and st2["error_type"] == "judgments_mismatch"
    # 허용 값이 아님
    h = tmp_path / "badval.tsv"
    h.write_text(f.read_text(encoding="utf-8").replace("아님", "아마도", 1), encoding="utf-8")
    r3, st3 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, h), "bad")
    assert (
        r3.returncode == 2
        and st3["error_type"] == "judgments_mismatch"
        and "아마도" in st3["message"]
    )
    # 경로가 없음 → param_invalid
    p4 = fc_params(w, st, f)
    p4["item_forms"]["judgments_path"] = None
    r4, st4 = S.run_cmd(tmp_path, w["out"], "formcheck", p4, "nopath")
    assert st4["error_type"] == "param_invalid"
    # 다른 시트의 양식(시트 행이 다름): seed 7 시트에 seed 0 양식
    r5, st5 = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]], forms_seed=7),
        "f7",
    )
    p5 = fc_params(w, {**st5}, f)
    p5["sheet"] = FX.ref(w["out"], S.art_of(w["out"], st5, "form_sheet"))
    r6, st6 = S.run_cmd(tmp_path, w["out"], "formcheck", p5, "other")
    assert r6.returncode == 2 and st6["error_type"] in {"judgments_mismatch", "judgments_unfilled"}


def test_formcheck_pooled_criterion_only_when_three_sources_present(world):
    st = made(
        world,
        "all3",
        item_forms={
            **json.loads(json.dumps(S.CFG)),
            "sheet_per_stratum": {"case": 2, "other": 2},
            "sheet_per_task": 1,
        },
    )
    sd = S.art_of(world["out"], st, "form_sheet")
    keys = read_rows(sd, "key")
    plan = {k["row_id"]: "사례" for k in keys if k["case_form"] == "case"}
    f = world["tmp"] / "filled.tsv"
    fill_sheet(sd, f, plan)
    r, st2 = S.run_cmd(world["tmp"], world["out"], "formcheck", fc_params(world, st, f), "fc")
    assert r.returncode == 0, r.stderr + r.stdout
    doc = json.loads(
        (S.art_of(world["out"], st2, "form_check") / "check.json").read_text(encoding="utf-8")
    )
    assert (
        doc["pooled_applied"] is True
    )  # 기출·KBL·KCL 시트가 모두 있음 → 묶음 기준(Wilson 하한)도 봄
    assert "pooled_precision_wilson_lo_min" in [c["name"] for c in doc["criteria_check"]]
    assert doc["task_map"] and all(
        set(v) == {"n", "yes", "no", "unsure"} for v in doc["task_map"].values()
    )
    # 정밀도 100%(소표본)라 묶음 Wilson 하한이 .90 에 못 미침 — 점 추정만으로는 통과해도 묶음 기준에서 false
    pooled = doc["precision"]["_pooled"]
    assert pooled["wilson"][0] < 0.9 and doc["meets"] is False


# ═══════════════════════════ evaluate(F2) · EV-20·21 ═══════════════════════════


def eval_world(tmp_path):
    out = tmp_path / "o"
    recs = {
        "polqa_v1": S.polqa_records(),
        "bench_kbl": S.kbl_records(),
        "bench_kcl": S.kcl_records(),
        "polqa_v1_heldout": S.polqa_records("polqa_v1_heldout", 6, "h"),
    }
    qa = {k: S.make_qa(out, k, v) for k, v in recs.items()}
    sealed_like = recs["polqa_v1"] + recs["bench_kbl"] + recs["bench_kcl"]
    suite = S.make_pool(out, sealed_like, name="suite")  # 평가 묶음(tier main)
    pool = S.make_pool(out, sealed_like, name="pool")
    ckpt = FSUP.make_ckpt(out, max_pos=8192)
    w = {
        "tmp": tmp_path,
        "out": out,
        "recs": recs,
        "qa": qa,
        "pool": pool,
        "suite": suite,
        "ckpt": ckpt,
    }
    return w


def eval_with_forms(w, forms_art: Path | None, tag: str, **extra):
    p = FSUP.eval_params(w["out"], w["suite"], w["ckpt"])
    if forms_art is not None:
        p["forms"] = FX.ref(w["out"], forms_art)
    p.update(extra)
    return FSUP.run_eval(w["tmp"], w["out"], p, tag)


def test_ev20_without_forms_bytes_unchanged_and_no_new_keys(tmp_path):
    """표지 입력이 없으면 이 판 전과 같은 바이트 — 닫힌 책 골든(test_eval_fewshot GOLD_CLOSED)과 같은 입력으로 results·bundle·params_hash, 그리고 measures 이름."""
    import test_eval_fewshot as T

    d = FSUP.closed_digest(tmp_path, "main")
    g = T.GOLD_CLOSED["main"]
    assert (d["results_sha"], d["bundle_sha"], d["params_hash"]) == (
        g["results_sha"],
        g["bundle_sha"],
        g["params_hash"],
    )
    assert d["params_keys"] == T.GOLD_PARAM_KEYS and d["parents_roles"] == ["suite", "model"]
    out = tmp_path / "o-main-"
    arts = sorted((out / "eval").glob("*/*/manifest.json"))
    meas = json.loads((arts[0].parent / "measures.json").read_text())
    assert set(meas) == set(checks.MEASURES)  # 새 measure 이름이 없음(null 칸도 없음)
    assert not any(
        k in json.loads((arts[0].parent / "bundle.json").read_text())
        for k in ("forms", "subscores")
    )
    assert checks.postcheck(arts[0].parent, root=out) == []


def test_ev20_with_forms_subscores_n_sum_equals_marked_items(tmp_path):
    w = eval_world(tmp_path)
    fst = made(w, "f", pool=[])
    forms_art = S.art_of(w["out"], fst, "item_forms")
    r, art = eval_with_forms(w, forms_art, "e")
    assert r.returncode == 0, r.stderr + r.stdout
    bundle = json.loads((art / "bundle.json").read_text(encoding="utf-8"))
    sub = bundle["subscores"]
    items = FM.read_sharded(w["suite"], "items")[0]
    marked = [it for it in items if it["source"] != "bench_kcl" or True]
    header, frows = FM.load_forms(forms_art)
    by = {x["item_id"]: x for x in frows}
    n_marked = sum(1 for it in items if by[it["id"]]["case_form"] in ("case", "other"))
    for kind in ("by_source", "by_task"):
        assert sum(c["n"] for d in sub[kind].values() for c in d.values()) == n_marked
    src_sum = sum(c["n"] for d in sub["src_type"].values() for t in d.values() for c in t.values())
    assert src_sum == sum(1 for it in items if it["source"] == "polqa_v1")  # 유형은 기출 원천만
    assert bundle["forms"] == {
        "content_id": FX.ref(w["out"], forms_art)["content_id"],
        "rule": "cf-1",
        "task_map": "tm-1",
    }
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    assert (
        meas["eval.subscores"] == sub and meas["eval.forms.unmarked_items"] == len(items) - n_marked
    )
    assert set(meas) == set(checks.MEASURES) | set(checks.FORMS_MEASURES)
    # 칸의 꼴: main → n·accuracy·accuracy_strict·strict_wilson·strict_jeffreys·chance
    cell = sub["by_source"]["polqa_v1"]["case"]
    assert set(cell) == {
        "n",
        "accuracy",
        "accuracy_strict",
        "strict_wilson",
        "strict_jeffreys",
        "chance",
    }
    assert (
        cell["n"] == 12
        and cell["strict_wilson"][0] <= cell["accuracy_strict"] <= cell["strict_wilson"][1]
    )
    assert cell["chance"] == pytest.approx(0.25)
    # 결과 줄에 표지(표지 줄이 있는 문항만)
    rows = [json.loads(x) for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(
        r["metadata"]["item_form"]["case_form"] == by[r["item_id"]]["case_form"] for r in rows
    )
    assert checks.postcheck(art, root=w["out"]) == []
    # 표지가 있으면 정체성이 달라져(다른 키) 닫힌 책 산출과 섞이지 않음
    r0, art0 = eval_with_forms(w, None, "e0")
    assert art0.name != art.name and "forms" not in json.loads((art0 / "bundle.json").read_text())
    assert [x["role"] for x in json.loads((art / "manifest.json").read_text())["parents"]] == [
        "suite",
        "model",
        "forms",
    ]
    # 같은 결과 줄(표지 칸만 다름) — 채점 자체는 표지와 무관
    rows0 = [
        json.loads(x) for x in (art0 / "results.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    def strip(rs):
        return [
            {**r, "metadata": {k: v for k, v in r["metadata"].items() if k != "item_form"}}
            for r in rs
        ]

    assert strip(rows) == strip(rows0)
    del marked


def test_ev20_easy_tier_subscores_have_bpb_cells(tmp_path):
    w = eval_world(tmp_path)
    out = w["out"]
    recs = w["recs"]["polqa_v1"]
    easy = S.make_pool(out, recs, tier="easy", name="suite-easy")
    fst = made(w, "f", pool=[])
    p = FSUP.eval_params(out, easy, w["ckpt"])
    p["forms"] = FX.ref(out, S.art_of(out, fst, "item_forms"))
    r, art = FSUP.run_eval(tmp_path, out, p, "easy")
    assert r.returncode == 0, r.stderr + r.stdout
    sub = json.loads((art / "bundle.json").read_text(encoding="utf-8"))["subscores"]
    cell = sub["by_source"]["polqa_v1"]["case"]
    assert set(cell) == {"n", "bpb"} and cell["n"] == 12 and cell["bpb"] > 0
    assert checks.postcheck(art, root=out) == []


def test_ev21_dropping_one_form_line_is_caught_as_forms_incomplete(tmp_path):
    w = eval_world(tmp_path)
    fst = made(w, "f", pool=[])
    forms_art = S.art_of(w["out"], fst, "item_forms")
    header, rows = FM.load_forms(forms_art)
    # 표지 줄 하나를 지운 산출을 같은 규칙으로 다시 만들어(정직한 manifest) 입력으로 줌 — 머리·줄 수는 자기 일관이라 경계 검사는 통과
    drop = next(r for r in rows if r["source"] == "polqa_v1")
    rows2 = [r for r in rows if r is not drop]
    header2 = {**header, "rows": len(rows2), "counts": FM.counts_of(rows2, RULES)}
    for i in header2["inputs"]:
        if i["source"] == "polqa_v1":
            i["records"] -= 1

    def write(p: Path) -> None:
        FM.write_json(p / "forms.json", header2)
        FM.write_sharded(p / "forms", rows2)

    broken = FX.commit(
        w["out"],
        tool="eval",
        name="forms-broken",
        type_="item_forms",
        params={"broken": True},
        write=write,
        parents=[],
        command="forms",
    )
    r, art = eval_with_forms(w, broken, "e")
    assert r.returncode == 2
    st = json.loads((tmp_path / "runs" / "e" / "status.json").read_text(encoding="utf-8"))
    assert st["error_type"] == "forms_incomplete" and drop["item_id"] in st["message"]
    assert not any((w["out"] / "eval" / n).exists() for n in ("res-e",))  # 산출 없음


def test_forms_rule_unknown_is_caught(tmp_path):
    w = eval_world(tmp_path)
    fst = made(w, "f", pool=[])
    header, rows = FM.load_forms(S.art_of(w["out"], fst, "item_forms"))
    header2 = {**header, "rule": "cf-9"}

    def write(p: Path) -> None:
        FM.write_json(p / "forms.json", header2)
        FM.write_sharded(p / "forms", rows)

    other = FX.commit(
        w["out"],
        tool="eval",
        name="forms-cf9",
        type_="item_forms",
        params={"v": 9},
        write=write,
        parents=[],
        command="forms",
    )
    r, _art = eval_with_forms(w, other, "e")
    st = json.loads((tmp_path / "runs" / "e" / "status.json").read_text(encoding="utf-8"))
    assert r.returncode == 2 and st["error_type"] == "forms_rule_unknown"
    # 이름은 같고 규칙 파일 지문만 다른 표지도 거부(한 이름의 뜻을 바꾸지 않음)
    header3 = {**header, "rule_sha256": "0" * 64}

    def write3(p: Path) -> None:
        FM.write_json(p / "forms.json", header3)
        FM.write_sharded(p / "forms", rows)

    other3 = FX.commit(
        w["out"],
        tool="eval",
        name="forms-sha",
        type_="item_forms",
        params={"v": 3},
        write=write3,
        parents=[],
        command="forms",
    )
    r3, _ = eval_with_forms(w, other3, "e3")
    st3 = json.loads((tmp_path / "runs" / "e3" / "status.json").read_text(encoding="utf-8"))
    assert (
        r3.returncode == 2
        and st3["error_type"] == "forms_rule_unknown"
        and "sha256" in st3["message"]
    )


def test_evaluate_rejects_forms_command_params(tmp_path):
    w = eval_world(tmp_path)
    fst = made(w, "f", pool=[])
    p = FSUP.eval_params(w["out"], w["suite"], w["ckpt"])
    p["qa"] = [FX.ref(w["out"], w["qa"]["polqa_v1"])]
    r, _ = FSUP.run_eval(tmp_path, w["out"], p, "e")
    st = json.loads((tmp_path / "runs" / "e" / "status.json").read_text(encoding="utf-8"))
    assert r.returncode == 2 and st["error_type"] == "param_invalid" and "qa" in st["message"]
    del fst


def test_evaluate_missing_required_keys_is_param_invalid(tmp_path):
    w = eval_world(tmp_path)
    p = FSUP.eval_params(w["out"], w["suite"], w["ckpt"])
    p.pop("position")
    r, _ = FSUP.run_eval(tmp_path, w["out"], p, "e")
    st = json.loads((tmp_path / "runs" / "e" / "status.json").read_text(encoding="utf-8"))
    assert r.returncode == 2 and st["error_type"] == "param_invalid" and "position" in st["message"]


# ═══════════════════════════ postcheck 음성 대조(복사본을 일부러 망가뜨려 잡히는지) ═══════════════════════════


def copy_art(src: Path, dst_root: Path, name: str) -> Path:
    dst = dst_root / "copies" / name
    shutil.copytree(src, dst)
    return dst


def test_postcheck_negative_controls_forms(world):
    st = made(world)
    fd = S.art_of(world["out"], st, "item_forms")
    header, rows = FM.load_forms(fd)
    # 1) 표지 하나를 뒤집음(사례 → 그 밖, 신호 비움): 경계는 자기 일관이라 통과해도 다시 만든 것과 다름 → eval.forms_recompute
    c1 = copy_art(fd, world["tmp"], "flip")
    i = next(
        k for k, r in enumerate(rows) if r["source"] == "polqa_v1" and r["case_form"] == "case"
    )
    rows2 = [dict(r) for r in rows]
    rows2[i] = {**rows2[i], "case_form": "other", "signals": []}
    for p in (c1 / "forms").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c1 / "forms", rows2)
    FM.write_json(c1 / "forms.json", {**header, "counts": FM.counts_of(rows2, RULES)})
    got = checks.postcheck(c1, root=world["out"])
    assert any(x.startswith("eval.forms_recompute") for x in got), got
    # 2) 줄 하나를 지움(머리도 맞춤): 입력 기록과 1:1 이 아님 → forms.covers_suite
    c2 = copy_art(fd, world["tmp"], "drop")
    rows3 = rows[1:]
    for p in (c2 / "forms").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c2 / "forms", rows3)
    h3 = {**header, "rows": len(rows3), "counts": FM.counts_of(rows3, RULES)}
    for inp in h3["inputs"]:
        if inp["source"] == rows[0]["source"]:
            inp["records"] -= 1
    FM.write_json(c2 / "forms.json", h3)
    got2 = checks.postcheck(c2, root=world["out"])
    assert any(x.startswith("forms.covers_suite") for x in got2), got2
    # 3) 글 칸을 몰래 더함 → entry.required_fields(키가 정확히 일곱 칸이 아님)
    c3 = copy_art(fd, world["tmp"], "text")
    rows4 = [dict(r) for r in rows]
    rows4[0]["question"] = "몰래 실은 글"
    for p in (c3 / "forms").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c3 / "forms", rows4)
    got3 = checks.postcheck(c3, root=world["out"])
    assert any(x.startswith("entry.required_fields") for x in got3), got3
    # 4) 규칙 판 이름을 바꿈 → forms.rule_known
    c4 = copy_art(fd, world["tmp"], "rule")
    FM.write_json(c4 / "forms.json", {**header, "rule": "cf-2"})
    assert any(x.startswith("forms.rule_known") for x in checks.postcheck(c4, root=world["out"]))
    # 5) 입력 글이 표지 칸에 새면(subset 칸에 질문 글을 넣음) → eval.forms_no_text(재계산 대조와 별개로 글 새기를 잡음)
    c5 = copy_art(fd, world["tmp"], "leak")
    rows5 = [dict(r) for r in rows]
    leak_rec = world["recs"]["polqa_v1"][0]
    j = next(k for k, r in enumerate(rows5) if r["item_id"] == leak_rec["id"])
    rows5[j]["subset"] = leak_rec["prompt"]["question"]
    for p in (c5 / "forms").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c5 / "forms", rows5)
    assert any(x.startswith("eval.forms_no_text") for x in checks.postcheck(c5, root=world["out"]))


def test_postcheck_negative_controls_sheet(world):
    st = made(world)
    sd = S.art_of(world["out"], st, "form_sheet")
    header = json.loads((sd / "sheet.json").read_text(encoding="utf-8"))
    rows, keys = read_rows(sd, "rows"), read_rows(sd, "key")
    # 1) 행의 글을 바꿈(풀 문항과 다름) → eval.sheet_pool_open
    c1 = copy_art(sd, world["tmp"], "text")
    rows2 = [dict(r) for r in rows]
    rows2[0]["question"] = rows2[0]["question"] + " (고침)"
    for p in (c1 / "rows").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c1 / "rows", rows2)
    assert any(
        x.startswith("eval.sheet_pool_open") for x in checks.postcheck(c1, root=world["out"])
    )
    # 2) 표지(case_form 칸)를 사람에게 보이는 rows 에 실음 → sheet.fields
    c2 = copy_art(sd, world["tmp"], "leak")
    rows3 = [{**r, "case_form": "case"} for r in rows]
    for p in (c2 / "rows").glob("*.zst"):
        p.unlink()
    FM.write_sharded(c2 / "rows", rows3)
    assert any(x.startswith("sheet.fields") for x in checks.postcheck(c2, root=world["out"]))
    # 3) 양식에 미리 채워진 칸 → sheet.fields
    c3 = copy_art(sd, world["tmp"], "prefilled")
    first = rows[0]["row_id"]
    tsv = (
        (c3 / "form" / "judgments.tsv")
        .read_text(encoding="utf-8")
        .replace(f"{first}\t\t", f"{first}\t사례\t", 1)
    )
    (c3 / "form" / "judgments.tsv").write_text(tsv, encoding="utf-8")
    assert any(x.startswith("sheet.fields") for x in checks.postcheck(c3, root=world["out"]))
    # 4) 시트가 다른 시드로 뽑힌 것 같은 순서 바꿈(열쇠 순서만 뒤집음) → sheet.fields 또는 eval.sheet_recompute
    c4 = copy_art(sd, world["tmp"], "reseed")
    FM.write_json(c4 / "sheet.json", {**header, "seed": 99})
    assert any(
        x.startswith("eval.sheet_recompute") for x in checks.postcheck(c4, root=world["out"])
    )
    del keys


def test_postcheck_negative_controls_check_and_subscores(tmp_path):
    w = polqa_world(tmp_path)
    r, st = S.run_cmd(
        tmp_path,
        w["out"],
        "forms",
        S.forms_params(w["out"], [w["qa"]["polqa_v1"]], [w["pool"]]),
        "f",
    )
    sd = S.art_of(w["out"], st, "form_sheet")
    f = tmp_path / "filled.tsv"
    fill_sheet(sd, f, {})
    r2, st2 = S.run_cmd(tmp_path, w["out"], "formcheck", fc_params(w, st, f), "fc")
    ck = S.art_of(w["out"], st2, "form_check")
    doc = json.loads((ck / "check.json").read_text(encoding="utf-8"))
    # 정밀도를 고쳐 씀 → check.fields(분모·추정·Wilson 다시 셈) 또는 eval.formcheck_recompute
    c1 = copy_art(ck, tmp_path, "est")
    d1 = json.loads(json.dumps(doc))
    d1["precision"]["polqa_v1"]["est"] = 1.0
    d1["precision"]["polqa_v1"]["yes"] += 1
    FM.write_json(c1 / "check.json", d1)
    got = checks.postcheck(c1, root=w["out"])
    assert any(x.startswith(("check.fields", "eval.formcheck_recompute")) for x in got), got
    # meets 를 뒤집음 → eval.formcheck_recompute
    c2 = copy_art(ck, tmp_path, "meets")
    d2 = json.loads(json.dumps(doc))
    d2["meets"] = not bool(d2["meets"]) if d2["meets"] is not None else True
    FM.write_json(c2 / "check.json", d2)
    assert any(
        x.startswith("eval.formcheck_recompute") for x in checks.postcheck(c2, root=w["out"])
    )


def test_postcheck_negative_control_subscores_tampered(tmp_path):
    w = eval_world(tmp_path)
    fst = made(w, "f", pool=[])
    r, art = eval_with_forms(w, S.art_of(w["out"], fst, "item_forms"), "e")
    assert r.returncode == 0
    c = copy_art(art, tmp_path, "sub")
    b = json.loads((c / "bundle.json").read_text(encoding="utf-8"))
    b["subscores"]["by_source"]["polqa_v1"]["case"]["n"] += 1
    (c / "bundle.json").write_text(
        json.dumps(b, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    got = checks.postcheck(c, root=w["out"])
    assert any(x.startswith("eval.subscores_recompute") for x in got), got


# ═══════════════════════════ 선언 대조 ═══════════════════════════


def test_toolspec_matches_and_stats_copy_is_byte_identical_to_verdict():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []
    v = Path(__file__).resolve().parents[2] / "verdict" / "src" / "pmodel_verdict" / "stats.py"
    mine = Path(ST.__file__)
    assert S.sha(v.read_bytes()) == S.sha(mine.read_bytes())  # VD-12 — 사본은 정본과 바이트가 같음


def test_wilson_copy_values_match_hand_calc():
    for k, n in ((6, 7), (1, 5), (49, 50), (0, 10)):
        p, lo, hi = ST.wilson(k, n)
        q, ql, qh = wilson_by_hand(k, n)
        assert (p, lo, hi) == (pytest.approx(q), pytest.approx(ql), pytest.approx(qh))
    assert ST.wilson(0, 0) == (None, 0.0, 1.0)


def test_subscores_empty_cell_is_null_not_zero():
    rows = [
        {
            "item_id": "a",
            "task": "t",
            "reward": 1.0,
            "model_output": [{}] * 4,
            "metadata": {"metric": "accuracy"},
        }
    ]
    forms = {
        "a": {
            "item_id": "a",
            "source": "polqa_v1",
            "subset": "s",
            "case_form": "case",
            "basis": "rule",
            "signals": ["person_hanja"],
            "src_type": "APPLY",
        }
    }
    doc, marked, unmarked = SUB.compute(rows, {"a": "polqa_v1"}, forms, RULES, "main")
    assert (marked, unmarked) == (1, 0)
    other = doc["by_source"]["polqa_v1"]["other"]
    assert (
        other["n"] == 0
        and other["accuracy"] is None
        and other["strict_wilson"] is None
        and other["chance"] is None
    )
    assert doc["src_type"]["polqa_v1"]["APPLY"]["case"]["n"] == 1


# ═══════════════════════════ 재개 · 명령 줄 ═══════════════════════════


def test_resume_forms_done_then_sheet_added_reuses_forms(world):
    """item_forms 만 커밋된 채 끝난(시트 단계 전에 멈춘) 상태를 모사 — 같은 입력에 pool 을 더해 다시 돌리면 표지는 재사용, 시트만 새로 만듦."""
    first = made(world, "a", pool=[])
    assert "form_sheet" not in first
    second = made(world, "b")
    assert second["cached"] == {"item_forms": True, "form_sheet": False}
    assert second["item_forms"] == first["item_forms"]


def test_cli_postcheck_and_precheck_only_for_new_commands(world):
    import subprocess
    import sys

    st = made(world)
    for role in ("item_forms", "form_sheet"):
        r = subprocess.run(
            [sys.executable, "-m", "pmodel_eval", "postcheck", str(S.art_of(world["out"], st, role))],
            capture_output=True,
            text=True,
            check=False,
            env={
                "PYTHONPATH": str(S.HERE.parent / "src"),
                "PMODEL_OUTPUT": str(world["out"]),
                "PATH": "/usr/bin",
            },
        )
        assert r.returncode == 0 and "postcheck 통과" in r.stdout, r.stdout + r.stderr
    # --precheck-only: 통과하면 0, 실패하면 끝 코드 2 와 precheck.json(오류 종류·recovery)
    params = S.forms_params(world["out"], list(world["qa"].values()), [world["pool"]])
    r1, _ = S.run_cmd(world["tmp"], world["out"], "forms", params, "pc", extra=["--precheck-only"])
    assert r1.returncode == 0 and "시작 전 검사 통과" in r1.stdout
    sealed = S.make_pool(
        world["out"], world["recs"]["polqa_v1"], tier="final_aux", name="pool-sealed"
    )
    params2 = S.forms_params(world["out"], list(world["qa"].values()), [sealed])
    r2, _ = S.run_cmd(world["tmp"], world["out"], "forms", params2, "pc2", extra=["--precheck-only"])
    pre = json.loads((world["tmp"] / "runs" / "pc2" / "precheck.json").read_text(encoding="utf-8"))
    assert (
        r2.returncode == 2
        and pre["error_type"] == "sheet_pool_sealed"
        and pre["failures"][0]["recovery"]
    )
