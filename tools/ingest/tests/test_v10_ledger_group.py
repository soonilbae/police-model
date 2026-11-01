# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문장, 제품 모듈 늦게 import, print 는 음성 대조 출력 증거
"""ingest 계약 판 10(ingest.md §15) 시험 ② — graded 묶음 키(T14)·장부 낸 레코드 한 뜻(T15)·외삽 식(T16) (test-engineer).

T14 §15.3·§5.2 표: graded 는 후보(응답) 본문이 묶음 키에 들어간다 — 질문·등급이 같고 응답이 다르면 다른 dup_group, 같은 응답이면 같은 dup_group
    (공백 정규화). choice 는 그대로(오답 보기만 다르면 같은 묶음). postcheck ingest.qa_triage_recheck 가 같은 규칙으로 다시 계산.
T15 §12.5: records_emitted = 그 산출물에 단위를 하나 이상 쓴 레코드 — 지문 없는 QA 원천(aya 꼴)의 text 장부는 emitted 0.
T16 §12.4: raw multiplier = 1 / byte_ratio(레코드 비 없음), qa·text multiplier = (1 / byte_ratio) × (records_in_sampled_files / max(records_read, 1)),
    peak_rss_mb = rss_base_mb + (표본 peak − 기저) × 배율. 기대값은 이 파일에서 입력 행·바이트 수로 독립 계산.
"""

from __future__ import annotations

import pytest
import v9_lib as V
import v10_lib as W

SQ, NM, AY, OA, DO = W.SQ, W.NM, W.AY, W.OA, "hf_dolly15k"


# ═══════════════════ T14 — graded 묶음 키 ═══════════════════
@pytest.fixture(scope="module")
def sq():
    return V.ok(W.run("square"), "SQuARe 같은 질문·다른 응답")


@pytest.fixture(scope="module")
def nm():
    return V.ok(W.run("nemotron"), "Nemotron 같은 질문·다른 응답")


def _sq_group(r) -> dict[str, str | None]:
    got = V.by_id(V.recs(r))
    return {
        n: got[f"qa:{SQ}:{f}:{pos}"]["triage"]["dup_group"] for n, (f, pos) in W.SQ_ROWS.items()
    }


def _nm_group(r) -> dict[str, str | None]:
    got = V.by_id(V.recs(r))
    by_src = {x["metadata"]["src_item_id"]: x for x in got.values()}
    return {n: by_src[i]["triage"]["dup_group"] for n, i in W.NM_ROWS.items()}


def test_t14_sq_inputs_are_graded_with_equal_question_and_grade(sq):
    """전제(헛통과 막음): r1·r2·r4·r5·r6 은 질문·등급이 같고 kind 가 graded 다 — 갈림의 이유가 응답 본문뿐."""
    got = V.by_id(V.recs(sq))
    base = None
    for n in ("r1", "r2", "r4", "r5", "r6"):
        f, pos = W.SQ_ROWS[n]
        rec = got[f"qa:{SQ}:{f}:{pos}"]
        assert rec["kind"] == "graded"
        sig = (rec["prompt"]["question"], rec["answer"]["grades"])
        base = base or sig
        assert sig == base, (n, sig, base)


def test_t14_sq_same_question_and_grade_different_response_are_different_groups(sq):
    g = _sq_group(sq)
    print("SQuARe dup_group →", {k: (v[-8:] if v else v) for k, v in g.items()})
    # 응답이 같은 것끼리만 묶임(r6 은 공백 두 칸만 달라 정규화하면 r1 과 같은 응답)
    assert g["r1"] is not None and g["r1"] == g["r4"] == g["r6"], g
    assert g["r2"] is not None and g["r2"] == g["r5"], g
    assert g["r1"] != g["r2"], (
        "질문·등급이 같고 응답이 다른데 한 묶음(옛 키 — 후보 본문이 키에 없음)"
    )
    assert g["r3"] is None, f"혼자인 기록은 dup_group = null(묶음 크기 ≥ 2 일 때만 값): {g['r3']}"


def test_t14_sq_group_count_measure_counts_two_groups(sq):
    """측정값 ingest.qa_dup_groups = 크기 ≥ 2 묶음 수 — 응답으로 갈려 둘(옛 키는 하나)."""
    assert V.measures(sq, "qa")["ingest.qa_dup_groups"] == 2


def test_t14_nemotron_same_prompt_and_label_different_response(nm):
    g = _nm_group(nm)
    print("Nemotron dup_group →", {k: (v[-8:] if v else v) for k, v in g.items()})
    assert g["n1"] is not None and g["n1"] == g["n4"], g
    assert g["n2"] is not None and g["n2"] == g["n5"], g
    assert g["n1"] != g["n2"], "질문·등급이 같고 응답이 다른데 한 묶음"
    assert g["n3"] is None
    assert V.measures(nm, "qa")["ingest.qa_dup_groups"] == 2


def test_t14_clean_outputs_pass_all_checks(sq, nm):
    for r in (sq, nm):
        assert not W.oracle_problems(r), W.oracle_problems(r)
        probs = {k: V.postcheck(k, a, r) for k, a in r.arts.items()}
        assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_t14_triage_recheck_recomputes_with_response_text(sq, tmp_path):
    """옛 키(후보 본문 없음)로 묶인 산출물을 흉내: r2·r5 의 dup_group 을 r1 의 것으로 → ingest.qa_triage_recheck 가 잡는다."""
    assert not V.postcheck("qa", sq.arts["qa"], sq), "짝 대조: 손대지 않은 산출물이 실패"
    g = _sq_group(sq)
    ids = {f"qa:{SQ}:{W.SQ_ROWS[n][0]}:{W.SQ_ROWS[n][1]}" for n in ("r2", "r5")}
    s = V.scratch(sq, tmp_path)

    def fn(rows):
        for x in rows:
            if x["id"] in ids:
                x["triage"]["dup_group"] = g["r1"]

    V.rewrite_shards(s["qa"], "records", fn)
    probs = V.postcheck("qa", s["qa"], sq, s)
    hit = W.hits(probs, "ingest.qa_triage_recheck")
    print("옛 묶음 키 흉내 →", hit[:1] or probs[:2])
    assert hit, f"qa_triage_recheck 가 잡지 못함 — {probs[:4]}"


def _rec(kind: str, q: str, *, options: list[str], answer: dict) -> dict:
    return {
        "kind": kind,
        "prompt": {
            "question": q,
            "instruction": None,
            "options": [{"text": o, "src_pos": i} for i, o in enumerate(options)],
        },
        "answer": answer,
        "doc_ref": None,
    }


def _graded(q: str, options: list[str], scores: list[int]) -> dict:
    return _rec(
        "graded",
        q,
        options=options,
        answer={
            "grades": [{"src_pos": i, "label": str(s), "score": s} for i, s in enumerate(scores)]
        },
    )


def _choice(q: str, options: list[str], idx: int) -> dict:
    return _rec("choice", q, options=options, answer={"choice_index": idx, "text": options[idx]})


def _key(rec: dict):
    from pmodel_ingest import qa

    return qa.dup_key(rec)


def test_t14_dup_key_graded_depends_on_candidate_text():
    q = "질문"
    a = _graded(q, ["응답 가"], [1])
    assert _key(a) == _key(_graded(q, ["응답 가"], [1])), "같은 응답인데 키가 다름"
    assert _key(a) != _key(_graded(q, ["응답 나"], [1])), (
        "응답이 달라도 같은 키(후보 본문이 키에 없음)"
    )
    assert _key(a) == _key(_graded(q, ["응답  가"], [1])), (
        "공백만 다른 응답이 다른 키(공백 정규화 규칙)"
    )
    assert _key(a) != _key(_graded(q, ["응답 가"], [0])), "등급이 달라도 같은 키"
    # 후보가 둘 이상이면 src_pos 순서의 본문 목록이 키 재료
    two = _graded(q, ["가", "나"], [1, 0])
    assert _key(two) != _key(_graded(q, ["가", "다"], [1, 0]))
    assert _key(two) == _key(_graded(q, ["가", "나"], [1, 0]))


def test_t14_dup_key_choice_unchanged_by_distractors():
    """choice 는 그대로 — 질문·정답·정답 위치가 같고 오답 보기만 다르면 같은 묶음(보존 누수 쪽으로 보수적, 결함 아님)."""
    q = "질문"
    base = _choice(q, ["정답", "오답 하나", "오답 둘"], 0)
    assert _key(base) == _key(_choice(q, ["정답", "다른 오답", "또 다른 오답"], 0)), (
        "오답 보기만 다른데 키가 갈림 — choice 키가 바뀜"
    )
    assert _key(base) != _key(_choice(q, ["다른 정답", "오답 하나", "오답 둘"], 0)), (
        "정답이 달라도 같은 키"
    )
    assert _key(base) != _key(_choice("다른 질문", ["정답", "오답 하나", "오답 둘"], 0))


# ═══════════════════ T15 — records_emitted 한 뜻 ═══════════════════
# 계약 확정 대기: qa 단계의 records_emitted 가 「문서만 내는 레코드도 낸 것」인지 「QA 기록을 낸 레코드만」인지는 계약 결정 전(구현은 앞쪽 뜻).
#   아래 qa 장부 단정은 모든 레코드가 QA 기록을 내는 fixture(aya·dolly·oasst2 꼴)라 두 뜻에서 같은 값이다 — 두 뜻이 갈리는 fixture 는 결정 뒤에 더한다.
def test_t15_aya_text_ledger_emits_zero_records_and_zero_documents():
    """지문 없는 QA 원천(aya 꼴): text 산출물은 문서를 하나도 내지 않으므로 records_emitted = 0 · units_emitted = {documents: 0}, 나머지는 without_output.
    qa 장부는 기록을 낸 레코드 수."""
    r = V.ok(W.run("aya"), "aya 거르지 않음")
    lt, lq, lr = W.led(r, "text"), W.led(r, "qa"), W.led(r, "raw")
    assert lt["records_read"] == 8
    assert lt["records_emitted"] == 0, f"문서를 내지 않았는데 emitted {lt['records_emitted']}: {lt}"
    assert lt["units_emitted"] == {"documents": 0}, lt
    assert lt["records_without_output"] == 8, lt
    assert lq["records_emitted"] == 8 and lq["units_emitted"] == {"qa_records": 8}, lq
    assert lq["records_without_output"] == 0
    # raw: 제외 칸 밖 레코드 전부(단위는 파일 행 — units_emitted = {})
    assert lr["records_emitted"] == lr["records_read"] - sum(lr["records_excluded"].values()) == 8
    assert lr["units_emitted"] == {}, lr
    for k, led in (("text", lt), ("qa", lq), ("raw", lr)):
        assert not W.ledger_problems(led), (k, W.ledger_problems(led))


def test_t15_aya_with_language_filter_text_ledger_splits_excluded_and_without_output():
    r = V.ok(W.run("aya", over={"languages_allowed": W.ALLOWED_AYA}), "aya 거름")
    lt = W.led(r, "text")
    assert (lt["records_read"], lt["records_emitted"], lt["records_without_output"]) == (8, 0, 5), (
        lt
    )
    assert lt["records_excluded"]["register_only_language"] == 3
    assert lt["units_emitted"] == {"documents": 0}


def test_t15_dolly_text_emitted_counts_records_with_context_and_qa_counts_records():
    """지문이 있는 QA 원천(dolly 꼴): text emitted = 문서를 낸 레코드(= 지문이 있는 행), qa emitted = 기록을 낸 레코드(전부 — 답이 빈 행도 제외 표시로 냄)."""
    r = V.ok(V.run(DO), "dolly 꼴")
    rows = V.MK.DOLLY_ROWS
    n_ctx = sum(1 for x in rows if x["context"])
    assert n_ctx == 3 and len(rows) == 6
    lt, lq = W.led(r, "text"), W.led(r, "qa")
    assert (lt["records_read"], lt["records_emitted"], lt["records_without_output"]) == (
        6,
        n_ctx,
        6 - n_ctx,
    ), lt
    assert lt["units_emitted"] == {"documents": len(V.docs(r))} and len(V.docs(r)) == n_ctx
    assert (lq["records_read"], lq["records_emitted"], lq["records_without_output"]) == (6, 6, 0), (
        lq
    )
    assert lq["units_emitted"] == {"qa_records": len(V.recs(r))}
    for led in (lt, lq):
        assert not W.ledger_problems(led)


def test_t15_emitted_equals_units_when_each_record_makes_one_unit():
    """한 뜻의 표지: 레코드 하나가 단위 하나만 내는 어댑터(oasst2·aya·dolly)에서는 어느 산출물이든 records_emitted = units_emitted 의 값."""
    for r, kinds in (
        (V.ok(W.run("oasst2")), ("qa",)),
        (V.ok(W.run("aya")), ("text", "qa")),
        (V.ok(V.run(DO)), ("text", "qa")),
    ):
        for k in kinds:
            led = W.led(r, k)
            (unit,) = led["units_emitted"].values()
            assert led["records_emitted"] == unit, (r.key, k, led)


# ═══════════════════ T16 — 외삽 식 ═══════════════════
APPROX = 0.1  # MB·초 값은 소수 첫째 자리 반올림 — 곱한 배율만큼 오차가 늘어남


def _sample_case(sample: dict):
    """(실행, 독립 기대 {byte_ratio, read, total}) — 입력 파일 바이트·행에서 계산."""
    r = V.ok(W.run("aya", sample=sample), f"aya 표본 {sample}")
    paths = [f"{W.AYA_PREFIX}/{n}" for n in W.AYA_LANG_FILES]
    read, total, chosen = V.sample_rows(W.AYA_LANG_FILES, W.AYA_PREFIX, sample)
    sizes = {p: V.file_sha(W.corpus("aya"), p)[1] for p in paths}
    ratio = sum(sizes[p] for p in chosen) / sum(sizes.values())
    return r, {"byte_ratio": ratio, "read": len(read), "total": total, "files": len(chosen)}


def _close(a: float, b: float, mult: float = 1.0) -> bool:
    return abs(a - b) <= APPROX * (1 + mult) + 1e-9


@pytest.fixture(scope="module")
def rows_case():
    return _sample_case({"files": 1, "rows_per_file": 2})


@pytest.fixture(scope="module")
def files_case():
    return _sample_case({"files": 1})


def test_t16_extrapolated_full_has_the_declared_keys_and_sample_records_read(rows_case):
    r, exp = rows_case
    for k in ("raw", "text", "qa"):
        m = V.measures(r, k)
        ex, smp = m["ingest.extrapolated_full"], m["ingest.sample"]
        # 판 12(§17.2, D2-0256): 메모리 칸이 사라져 시간 외삽 네 키만 · 판 15(§21.4): 행 단위 표본의 text·qa 는 읽기·짓기 두 몫(parse_seconds·build_seconds 가 더해짐)
        base = {"basis", "multiplier", "fixed_seconds", "wall_seconds"}
        assert set(ex) == (base | {"parse_seconds", "build_seconds"} if k != "raw" else base), (
            k,
            sorted(ex),
        )
        assert smp["records_read"] == exp["read"] == 2, (k, smp)
        assert smp["records_in_sampled_files"] == exp["total"] == 4, (k, smp)
        assert abs(smp["byte_ratio"] - exp["byte_ratio"]) < 1e-6, (
            k,
            smp["byte_ratio"],
            exp["byte_ratio"],
        )
    assert 0 < exp["byte_ratio"] < 1 and exp["total"] / exp["read"] != 1, (
        "전제: 바이트 비·레코드 비가 1 이 아니어야 식 구분이 선다"
    )


def test_t16_raw_multiplier_is_inverse_byte_ratio_only(rows_case):
    r, exp = rows_case
    m = V.measures(r, "raw")
    ex = m["ingest.extrapolated_full"]
    want = 1 / exp["byte_ratio"]
    old = want * (exp["total"] / max(exp["read"], 1))
    print(f"raw multiplier {ex['multiplier']} (기대 {want:.3f}, 옛 식 {old:.3f})")
    assert ex["multiplier"] == pytest.approx(want, rel=1e-3), "raw 배율 ≠ 1 / byte_ratio"
    assert ex["multiplier"] != pytest.approx(old, rel=1e-2), "raw 배율에 레코드 비가 곱해짐(옛 식)"
    assert ex["basis"] == "bytes_linear", ex["basis"]
    assert _close(ex["wall_seconds"], m["ingest.wall_seconds"] * want, want), (
        ex,
        m["ingest.wall_seconds"],
    )


@pytest.mark.parametrize("kind", ["text", "qa"])
def test_t16_text_qa_multiplier_has_the_row_length_correction(rows_case, kind):
    """판 15(§21.4): 행 단위 표본의 text·qa 는 두 몫 식 — multiplier 칸 = 짓기 몫 배율 = (1/byte_ratio) × (고른 파일 레코드 수 / 읽은 행 수). 판 11 의 행 바이트 비 q 는 대체됨."""
    r, exp = rows_case
    m = V.measures(r, kind)
    ex, smp = m["ingest.extrapolated_full"], m["ingest.sample"]
    want = (1 / exp["byte_ratio"]) * (smp["records_in_sampled_files"] / max(smp["records_read"], 1))
    assert ex["multiplier"] == pytest.approx(want, rel=1e-3), f"{kind}: {ex['multiplier']} ≠ {want}"
    assert ex["basis"] == "bytes_parse_rows_build"
    assert ex["parse_seconds"] + ex["build_seconds"] == pytest.approx(
        m["ingest.wall_seconds"] - ex["fixed_seconds"], abs=0.11
    )


@pytest.mark.parametrize("kind", ["text", "qa"])
def test_t16_files_only_sample_has_no_record_ratio(files_case, kind):
    """행 단위 표본이 아니면 뒤 비 = 1, basis = bytes_linear."""
    r, exp = files_case
    ex = V.measures(r, kind)["ingest.extrapolated_full"]
    assert ex["multiplier"] == pytest.approx(1 / exp["byte_ratio"], rel=1e-3)
    assert ex["basis"] == "bytes_linear"
    ex_raw = V.measures(r, "raw")["ingest.extrapolated_full"]
    assert ex_raw["multiplier"] == pytest.approx(1 / exp["byte_ratio"], rel=1e-3)


def test_t16_full_run_has_null_extrapolation_and_sample():
    r = V.ok(W.run("aya"))
    for k in ("raw", "text", "qa"):
        m = V.measures(r, k)
        assert m["ingest.extrapolated_full"] is None and m["ingest.sample"] is None, k


# ── 상수 대조: 작은 fixture 는 기저 = 표본 peak(Δ = 0)라 메모리 배율이 0 을 곱해 식을 구분하지 못한다 — 손으로 계산한 상수로 식을 고정 ──
# 표본: 파일 3개 중 1개(바이트 비 1/3), 고른 파일 12,000 행 중 6,000 읽음(레코드 비 2) → 시간 배율 raw = 3, text·qa = 6.
SAMPLE_ROWS = {
    "mode": "files",
    "value": 1,
    "files_located": 3,
    "files_sampled": 1,
    "bytes_located": 300,
    "bytes_sampled": 100,
    "byte_ratio": 1 / 3,
    "rows_per_file": 6000,
    "records_in_sampled_files": 12000,
    "records_unread": 6000,
    "records_read": 6000,
}
SAMPLE_FILES = {
    **SAMPLE_ROWS,
    "rows_per_file": None,
    "records_in_sampled_files": None,
    "records_unread": None,
}


def _ex(stage: str, sample=SAMPLE_ROWS, wall=10.0, **kw):
    from pmodel_ingest import ledger

    return ledger.extrapolate(sample, wall, stage=stage, **kw)


# (이름, 호출 인자, 기대 {multiplier, wall_seconds, basis}) — 기대값은 ledger.extrapolate 의 판 12 식(§12.4, 시간만)을 손으로 푼 것.
# 시간 배율 raw = 3, text·qa = 3 × (12000 / 6000) = 6(행 바이트 키가 없는 표본이라 레코드 비). 고정 몫은 배율을 타지 않는다.
CONSTANT_CASES = [
    ("raw", dict(stage="raw"), (3.0, 30.0, "bytes_linear")),
    ("qa", dict(stage="qa"), (6.0, 60.0, "bytes_parse_rows_build")),
    ("text", dict(stage="text"), (6.0, 60.0, "bytes_parse_rows_build")),
    (
        "qa 고정 몫 4 초",
        dict(stage="qa", fixed_seconds=4.0),
        (6.0, 4.0 + 6.0 * 6, "bytes_parse_rows_build"),
    ),  # 4 + (10 − 4) × 6
    ("qa 파일 단위 표본", dict(stage="qa", sample=SAMPLE_FILES), (3.0, 30.0, "bytes_linear")),
    ("raw 파일 단위 표본", dict(stage="raw", sample=SAMPLE_FILES), (3.0, 30.0, "bytes_linear")),
]


@pytest.mark.parametrize(("name", "kw", "want"), CONSTANT_CASES, ids=[c[0] for c in CONSTANT_CASES])
def test_t16_extrapolation_formula_against_hand_computed_constants(name, kw, want):
    got = _ex(**kw)
    base = {"basis", "multiplier", "fixed_seconds", "wall_seconds"}
    assert got is not None and set(got) == (
        base | {"parse_seconds", "build_seconds"}
        if got["basis"] == "bytes_parse_rows_build"
        else base
    ), got
    have = (got["multiplier"], got["wall_seconds"], got["basis"])
    print(f"외삽 상수 대조[{name}] → {have}")
    assert have[:2] == pytest.approx(want[:2], rel=1e-3) and have[2] == want[2], (
        f"{name}: {have} ≠ {want}"
    )


def test_t16_extrapolate_is_null_for_full_run():
    assert _ex("qa", sample=None) is None
