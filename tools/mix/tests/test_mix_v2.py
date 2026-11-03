# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""mix 판 2 수용 시험 MX-07~MX-14(docs/tools/mix.md §13, D2-0230·D2-0231) — test-engineer.

계약 문안만 보고 쓴 시험이다: 열쇠는 `mix_v2_support` 의 독립 계산(제품 `norm` 을 쓰지 않음)으로 짓고, 결과는 산출물·measures 로 본다.
음성 대조는 임시 폴더의 도구 사본을 한 곳 깨뜨려 같은 시험이 잡는지 보는 것(원본 구현은 건드리지 않음) — `mutant_src` 참고.
느린 음성 대조(하위 프로세스 실행)는 `@pytest.mark.slow`.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import mix_fixture as X
import mix_v2_support as S
import pytest
from pmodel_mix import checks
from pmodel_mix import extrap as E  # noqa: N812
from pmodel_mix.shards import read_jsonl_zst

# ───────────────────────────── 재료 ─────────────────────────────


@pytest.fixture(scope="module")
def v2(world):
    """제목이 든 학습 기록(derive 판 2 꼴 + measures) · 제목 없는 판 1 꼴 · 제목 열쇠가 든 차단목록 둘."""
    out = world.out
    with_title = tuple(r for r, _ in S.RECORDS.values())
    no_title = tuple(json.loads(json.dumps(r)) for r in with_title)
    for r in no_title:
        r["meta"]["qa"].pop("title", None)
    train_t = X.make_training(
        out, world.clean["law"], world.reg, name="law-train-t", records=with_title
    )
    S.set_measures(
        train_t,
        {
            "derive.titles": {
                "article_number": {"policy": "required", "with_title": 4, "without_title": 0}
            }
        },
    )
    train_1 = X.make_training(
        out, world.clean["law"], world.reg, name="law-train-v1", records=no_title
    )
    bl = S.make_blocklist_v2(out, world.reg, world.units, S.eval_rows(), name="bl-title")
    bl_plain = S.make_blocklist_v2(
        out, world.reg, world.units, S.eval_rows(with_title=False), name="bl-plain"
    )

    class V2:
        pass

    v = V2()
    v.train_t, v.train_1, v.bl, v.bl_plain = train_t, train_1, bl, bl_plain
    return v


def _params(world, train: Path | None, block: Path, *, corpus=("law",), **over):
    p = world.params(corpus=corpus, derived=False, blocklist=X.ref(world.out, block, "b"), **over)
    if train is not None:
        p["derived"] = [X.ref(world.out, train, "d")]
    return p


def _run(world, name, train, block, *, src=S.MIX_SRC, delay_load=0.0, delay_retokenize=0.0, **over):
    return S.run_mix_with(
        world.out,
        world.root / "runs" / name,
        _params(world, train, block, **over),
        name=name,
        src=src,
        delay_load=delay_load,
        delay_retokenize=delay_retokenize,
    )


def _art(world, st) -> Path:
    return world.out / st["binidx"]


def _meas(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text())


def _doc_ids(d: Path) -> set[str]:
    return {r["doc_id"] for r in read_jsonl_zst(d / "docs.jsonl.zst")}


def _rid(key: str) -> str:
    return S.RECORDS[key][0]["id"]


def _ran_fresh(st) -> None:
    """음성 대조가 사본을 **실제로 돌렸는지** — 캐시 적중이면 사본 코드가 안 돎(조용한 헛시험 방지)."""
    assert st["cached"] == {"binidx": False}, f"캐시 적중 — 사본이 실행되지 않음: {st['cached']}"


# ───────────────────────────── MX-07 제목 열쇠 차단 ─────────────────────────────


def test_mx07_title_key_blocks_and_counts_by_kind(world, v2):
    rc, st, err = _run(world, "mx07", v2.train_t, v2.bl)
    assert rc == 0, err
    d = _art(world, st)
    ids, m = _doc_ids(d), _meas(d)
    for key, (_rec, want) in S.RECORDS.items():
        assert (_rid(key) in ids) == (want is None), (key, want)
    # 셈: 가장 먼저 걸린 열쇠 하나(question_answer → question → title_answer) — 합 = 차단 수
    assert m["mix.blocklist_dropped_by_kind"] == {
        "question_answer": 1,
        "question": 1,
        "title_answer": 1,
    }
    assert m["mix.blocklist_dropped"] == 3 and m["mix.ledger"]["dropped"]["blocklist"] == 3
    assert m["mix.blocklist_residual"] == 0
    assert checks.postcheck(d, out=world.out) == []


@pytest.fixture(scope="module")
def leaked(world, v2, tmp_path_factory):
    """음성 대조 재료: `title` 을 무시하는(판 1 꼴) 사본이 돌려 만든 산출물 — 제목으로만 걸리는 기록이 남아 있음."""
    src = S.mutant_src(
        tmp_path_factory.mktemp("mx07_mut"),
        {
            "rules.py": [
                (
                    'str(qa.get("answer") or ""), qa.get("title"))',
                    'str(qa.get("answer") or ""), None)',
                )
            ]
        },
    )
    rc, st, err = _run(world, "mx07-mut", v2.train_t, v2.bl, src=src)
    assert rc == 0, err
    _ran_fresh(st)
    return _art(world, st)


@pytest.mark.slow
def test_mx07_negative_title_ignored_leaks_record(leaked):
    """음성 대조: `title` 을 무시하는 사본 → 제목으로만 걸리는 기록이 남고 title_answer 칸이 0 — 위 양성 시험이 이 구현을 잡음."""
    m = _meas(leaked)
    print(
        "음성 대조(제목 무시): 남은 기록 =",
        _rid("ta_hit") in _doc_ids(leaked),
        m["mix.blocklist_dropped_by_kind"],
    )
    assert _rid("ta_hit") in _doc_ids(leaked)
    assert (
        m["mix.blocklist_dropped_by_kind"]["title_answer"] == 0 and m["mix.blocklist_dropped"] == 2
    )
    try:  # 진짜 postcheck 는 이 산출물을 통과시키지 않음(문제 보고든 예외든)
        passed = checks.postcheck(leaked, out=leaked.parents[2]) == []
    except Exception as e:  # noqa: BLE001 — 아래 시험이 「예외 대신 보고」를 따로 요구
        print("postcheck 가 예외로 멈춤:", repr(e))
        passed = False
    assert not passed


@pytest.mark.slow
def test_mx07_postcheck_reports_exclusions_applied_for_leaked_record(leaked):
    """계약 MX-07 음성 대조 문안: 남은 기록은 `binidx.exclusions_applied` 실패로 **보고**되어야 함(예외로 멈추면 보고가 사라짐)."""
    probs = checks.postcheck(leaked, out=leaked.parents[2])
    assert "binidx.exclusions_applied" in {n for n, _ in probs}, probs


# ───────────────────────────── MX-08 열쇠 같음(골든) ─────────────────────────────

_KEYS_CODE = """
import json, sys
from pmodel_mix import norm
cases = {cases}
print(json.dumps([norm.keys("질문입니다", a, t) for t, a in cases], ensure_ascii=False))
"""


def _mix_title_keys(src: Path, cases: list[tuple[str | None, str]]) -> list[dict[str, str]]:
    code = _KEYS_CODE.format(cases=repr(cases))
    return S.py_json(src, code)


def test_mx08_title_answer_key_matches_golden():
    cases = [(t, a) for t, a, _k in S.GOLDEN_TITLE_KEYS]
    got = _mix_title_keys(S.MIX_SRC, cases)
    for (t, a, want), keys in zip(S.GOLDEN_TITLE_KEYS, got, strict=True):
        assert keys["title_answer"] == want, (t, a)
        assert S.indie_keys("질문입니다", a, t)["title_answer"] == want  # 독립 식 = 골든
        assert set(keys) == {"question", "question_answer", "title_answer"}
        assert keys == S.indie_keys("질문입니다", a, t)  # 앞 두 열쇠도 같은 손과 같음
    # 질문 문장은 title_answer 에 들지 않음
    a1 = _mix_title_keys(S.MIX_SRC, [("정의", "제2조")])[0]
    a2 = S.py_json(
        S.MIX_SRC,
        "import json; from pmodel_mix import norm; "
        "print(json.dumps(norm.keys('전혀 다른 질문', '제2조', '정의'), ensure_ascii=False))",
    )
    assert a1["title_answer"] == a2["title_answer"] and a1["question"] != a2["question"]


def test_mx08_nfc_two_forms_same_key():
    nfc, nfd = S.NFD_PAIR
    assert nfc != nfd
    k = _mix_title_keys(S.MIX_SRC, [(nfc, "제5조"), (nfd, "제5조")])
    assert k[0]["title_answer"] == k[1]["title_answer"]


def test_mx08_matches_pbench_public_function_if_present():
    """pbench 쪽 공개 함수와 값 비교(독립 식과 별개로 한 번 더) — 주의: 이 시험은 pbench `key_title_answer` 를 파일 경로로 불러 씀(코드 import 금지의 예외 아님: 값 대조만)."""
    import importlib.util

    pb = S.REPO / "tools/pbench/src/pmodel_pbench/norm.py"
    if not pb.is_file():
        pytest.skip("pbench norm.py 없음")
    spec = importlib.util.spec_from_file_location("pbench_norm_for_mx08", pb)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    for t, a, want in S.GOLDEN_TITLE_KEYS:
        assert mod.key_title_answer(t, a) == want


@pytest.mark.slow
@pytest.mark.parametrize(
    "label, edit",
    [
        (
            "공백 지움 단계 뺌",
            [
                (
                    'if not c.isspace() and not unicodedata.category(c).startswith("P")',
                    'if not unicodedata.category(c).startswith("P")',
                )
            ],
        ),
        (
            "구두점 지움 단계 뺌",
            [
                (
                    'if not c.isspace() and not unicodedata.category(c).startswith("P")',
                    "if not c.isspace()",
                )
            ],
        ),
        (
            "갈래 표지 title_answer␞ 뺌",
            [
                (
                    '_h("title_answer" + SEP + norm(title) + SEP + norm(answer))',
                    "_h(norm(title) + SEP + norm(answer))",
                )
            ],
        ),
    ],
)
def test_mx08_negative_broken_copies_split_from_golden(tmp_path, label, edit):
    src = S.mutant_src(tmp_path, {"norm.py": edit})
    got = _mix_title_keys(src, [(t, a) for t, a, _k in S.GOLDEN_TITLE_KEYS])
    diff = [
        t
        for (t, _a, want), k in zip(S.GOLDEN_TITLE_KEYS, got, strict=True)
        if k["title_answer"] != want
    ]
    print(f"음성 대조({label}): 골든과 갈라진 묶음 {len(diff)}/{len(got)}")
    assert diff


# ───────────────────────────── MX-09 경계 kind ─────────────────────────────


def _bad_kind_blocklist(world, name):
    rows = [*S.eval_rows(), ("answer_only", S._h("아무 열쇠"), "bench:x")]
    return S.make_blocklist_v2(world.out, world.reg, world.units, rows, name=name)


def test_mx09_title_answer_kind_accepted_unknown_kind_rejected(world, v2):
    rc, st, err = _run(world, "mx09-ok", v2.train_t, v2.bl)  # title_answer 줄이 있어도 받음
    assert rc == 0, err
    bad = _bad_kind_blocklist(world, "bl-bad-kind")
    rc, st, _err = _run(world, "mx09-bad", v2.train_t, bad)
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert any("entry.required_fields" in f["message"] for f in st["failures"]), st["failures"]
    assert not list((world.out / "mix" / "mx09-bad").glob("*/manifest.json"))


@pytest.mark.slow
def test_mx09_negative_closed_list_check_removed_lets_unknown_kind_in(world, v2, tmp_path):
    src = S.mutant_src(
        tmp_path,
        {"typechecks.py": [('r["kind"] not in DERIVED_KINDS or not _DUP', "not _DUP")]},
    )
    bad = _bad_kind_blocklist(world, "bl-bad-kind-mut")
    rc, st, err = _run(world, "mx09-mut", v2.train_t, bad, src=src)
    print("음성 대조(닫힌 목록 검사 뺌): rc =", rc, "— 모르는 kind 줄이 통과")
    assert rc == 0, err  # 모르는 kind 가 통과 → 위 거부 시험이 이 구현을 잡음


# ───────────────────────────── MX-10 닫힌 목록 사본 ─────────────────────────────

_KINDS_CODE = (
    "import json; from pmodel_mix import typechecks as T; print(json.dumps(list(T.DERIVED_KINDS)))"
)


def _types_kinds() -> list[str]:
    d = tomllib.loads(S.TYPES_TOML.read_text(encoding="utf-8"))
    return d["types"]["blocklist"]["enums"]["derived_kind"]


def test_mx10_closed_list_copy_equals_types_toml():
    assert (
        S.py_json(S.MIX_SRC, _KINDS_CODE)
        == _types_kinds()
        == ["question", "question_answer", "title_answer"]
    )


@pytest.mark.slow
def test_mx10_negative_version1_list_is_caught(tmp_path):
    src = S.mutant_src(
        tmp_path,
        {
            "typechecks.py": [
                (
                    'DERIVED_KINDS = ("question", "question_answer", "title_answer")',
                    'DERIVED_KINDS = ("question", "question_answer")',
                )
            ]
        },
    )
    got = S.py_json(src, _KINDS_CODE)
    print("음성 대조(판 1 목록):", got, "≠ types", _types_kinds())
    assert got != _types_kinds()


# ───────────────────────────── MX-11 조용한 0 방지 ─────────────────────────────


def test_mx11_title_key_lines_but_train_has_no_derive_titles_rejected_before_run(world, v2):
    rc, st, _err = _run(world, "mx11-reject", v2.train_1, v2.bl)
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert "inputs.title_coverage" in {f["item"] for f in st["failures"]}, st["failures"]
    assert not list(
        (world.out / "mix" / "mx11-reject").glob("*/manifest.json")
    )  # 실행 시작 전 거부


def test_mx11_recovery_names_derive_rebuild(world, v2):
    """계약 문안: recovery 는 「학습 과제 산출물을 지금 derive 판으로 다시 만듭니다」 — 사용자가 무엇을 할지 읽히는가."""
    rc, st, _err = _run(world, "mx11-recovery", v2.train_1, v2.bl)
    assert rc == 2
    f = next(f for f in st["failures"] if f["item"] == "inputs.title_coverage")
    assert "derive" in f["recovery"] and "다시 만" in f["recovery"], f["recovery"]


def test_mx11_no_title_lines_checks_nothing_and_with_measures_passes(world, v2):
    rc, st, err = _run(world, "mx11-plain", v2.train_1, v2.bl_plain)  # 줄이 0 이면 판 1 처럼
    assert rc == 0, err
    cov = _meas(_art(world, st))["mix.title_coverage"]
    assert [v["with_title"] for v in cov.values()] == [0]
    rc, st, err = _run(world, "mx11-ok", v2.train_t, v2.bl)  # derive.titles 가 있으면 통과
    assert rc == 0, err
    cov = _meas(_art(world, st))["mix.title_coverage"]
    (only,) = cov.values()
    assert only == {"records": 5, "with_title": 4}  # 극성 기록 하나는 제목 없음


@pytest.mark.slow
def test_mx11_negative_check_removed_silently_passes_with_zero_titles(world, v2, tmp_path):
    src = S.mutant_src(
        tmp_path,
        {
            "checks.py": [
                (
                    'if any(r.get("kind") == "title_answer" for r in derived_rows):',
                    'if False and any(r.get("kind") == "title_answer" for r in derived_rows):',
                )
            ]
        },
    )
    rc, st, err = _run(world, "mx11-mut", v2.train_1, v2.bl, src=src)
    assert rc == 0, err
    _ran_fresh(st)
    m = _meas(_art(world, st))
    (cov,) = m["mix.title_coverage"].values()
    print("음성 대조(검사 뺌): 통과했고 with_title =", cov["with_title"], "— 조용한 누출")
    assert cov["with_title"] == 0 and m["mix.blocklist_dropped_by_kind"]["title_answer"] == 0


# ───────────────────────────── MX-12 제목 없는 기록 ─────────────────────────────


def test_mx12_missing_or_blank_title_makes_no_title_key():
    got = _mix_title_keys(S.MIX_SRC, [(None, "적극"), ("", "적극"), ("   \t", "적극")])
    assert all(set(k) == {"question", "question_answer"} for k in got)
    other = S.py_json(
        S.MIX_SRC,
        "import json; from pmodel_mix import norm; print(json.dumps(sorted(norm.keys('q','a', 7))))",
    )
    assert other == ["question", "question_answer"]  # 글이 아닌 title 도 열쇠 없음


def _poison_rows():
    empty_title_key = S._h("title_answer" + S.SEP + "" + S.SEP + S.indie_norm("적극"))
    return [*S.eval_rows(), ("title_answer", empty_title_key, "bench:poison")]


def test_mx12_record_without_title_not_caught_by_empty_title_key_but_still_by_mx02_keys(world, v2):
    poison = S.make_blocklist_v2(
        world.out, world.reg, world.units, _poison_rows(), name="bl-poison"
    )
    rc, st, err = _run(world, "mx12", v2.train_t, poison)
    assert rc == 0, err
    ids = _doc_ids(_art(world, st))
    assert _rid("no_title") in ids  # 빈 제목 열쇠가 극성 기록을 모으지 않음
    # 앞서 둘(MX-02)은 그대로 — 제목 없는 기록도 질문+정답이 차단목록에 있으면 빠짐, 오류 없음
    nt = S.RECORDS["no_title"][0]["meta"]["qa"]
    rows = [
        *S.eval_rows(),
        *[(k, v, "bench:nt") for k, v in S.indie_keys(nt["question"], "적극").items()],
    ]
    bl2 = S.make_blocklist_v2(world.out, world.reg, world.units, rows, name="bl-nt-own")
    rc, st, err = _run(world, "mx12-own", v2.train_t, bl2)
    assert rc == 0, err
    d = _art(world, st)
    assert _rid("no_title") not in _doc_ids(d)
    assert _meas(d)["mix.blocklist_dropped_by_kind"]["question_answer"] == 2  # qa_hit + no_title


@pytest.mark.slow
def test_mx12_negative_blank_title_treated_as_key_collects_polarity_records(world, v2, tmp_path):
    src = S.mutant_src(
        tmp_path,
        {
            "rules.py": [
                (
                    'str(qa.get("answer") or ""), qa.get("title"))',
                    'str(qa.get("answer") or ""), str(qa.get("title") or ""))',
                )
            ],
            "norm.py": [
                ("if isinstance(title, str) and title.strip():", "if isinstance(title, str):")
            ],
        },
    )
    poison = S.make_blocklist_v2(
        world.out, world.reg, world.units, _poison_rows(), name="bl-poison-mut"
    )
    rc, st, err = _run(world, "mx12-mut", v2.train_t, poison, src=src)
    assert rc == 0, err
    _ran_fresh(st)
    gone = _rid("no_title") not in _doc_ids(_art(world, st))
    print("음성 대조(빈 제목도 열쇠): 극성 기록이 잘못 걸려 빠짐 =", gone)
    assert gone


# ───────────────────────────── MX-13 고정 몫 외삽 ─────────────────────────────

SAMPLE_DELAY = 3.0  # 초 — 토크나이저 적재 대역의 지연. 고정 몫 ① 은 지연 없이도 2~3 초(precheck·파이썬 기동)라 기준 실행과의 차로 봄


def _full_run(world, v2, name, **kw):
    """표본(limit=3) 실행 — 입력이 표본이 아니라 스스로 고른 비율(> 1)."""
    rc, st, err = _run(world, name, v2.train_t, v2.bl, limit=3, **kw)
    assert rc == 0, err
    return st, _meas(_art(world, st))


@pytest.fixture(scope="module")
def base_fixed(world, v2):
    """지연 없는 기준 실행의 고정 몫(초) — 지연을 넣은 실행과의 차로 「그 구간이 고정에 들었나」를 봄."""
    _st, m = _full_run(world, v2, "mx13-base")
    assert _formula_problem(m) is None, _formula_problem(m)
    return m["mix.extrapolated_full"]["fixed_seconds"]


def _formula_problem(m: dict) -> str | None:
    """계약 공식 대조: wall = fixed + (표본 − fixed) × ratio, 어느 값도 표본보다 작지 않음, 새 키 둘."""
    ef, wall = m["mix.extrapolated_full"], m["mix.wall_seconds"]
    fs, ratio = ef.get("fixed_seconds"), ef["basis"]["ratio"]
    if fs is None or ef.get("fixed_rss_mb") is None:
        return "fixed_seconds·fixed_rss_mb 없음"
    if ratio <= 1:
        return f"시험 전제 어긋남 — ratio {ratio} ≤ 1"
    want = fs + (wall - fs) * ratio
    tol = 0.002 * (ratio + 1)  # 반올림(3자리) 여유
    if abs(ef["wall_seconds"] - want) > tol:
        return f"wall {ef['wall_seconds']} ≠ fixed + (표본 − fixed) × ratio = {want:.3f}"
    if ef["wall_seconds"] < wall or ef["peak_rss_mb"] < m["mix.peak_rss_mb"] - 0.06:
        return "외삽 값이 표본 측정값보다 작음"
    if ef["memory_rule"] != "holds_units" or ef["fixed_rss_mb"] <= 0:
        return "memory_rule·fixed_rss_mb"
    return None


def _grew(ef, base, delay) -> bool:
    """지연이 고정 몫에 들었나(기준 실행보다 지연의 80% 이상 늘었나)."""
    return ef["fixed_seconds"] - base >= 0.8 * delay


def test_mx13_fixed_share_formula_and_tokenizer_load_in_fixed(world, v2, base_fixed):
    st, m = _full_run(world, v2, "mx13-load", delay_load=SAMPLE_DELAY)
    assert _formula_problem(m) is None, _formula_problem(m)
    ef = m["mix.extrapolated_full"]
    assert _grew(ef, base_fixed, SAMPLE_DELAY), (
        ef["fixed_seconds"],
        base_fixed,
    )  # ① 토크나이저 적재가 고정 몫에 듦
    # 판 1 셈(표본 × ratio)보다 훨씬 작음
    assert ef["wall_seconds"] < ef["basis"]["ratio"] * m["mix.wall_seconds"] * 0.9


def test_mx13_postcheck_retokenize_is_second_fixed_share(world, v2, base_fixed):
    _st, m = _full_run(world, v2, "mx13-rt", delay_retokenize=SAMPLE_DELAY)
    assert _formula_problem(m) is None, _formula_problem(m)
    ef = m["mix.extrapolated_full"]
    assert _grew(ef, base_fixed, SAMPLE_DELAY), (
        ef["fixed_seconds"],
        base_fixed,
    )  # ② mix.retokenize 몫


@pytest.mark.slow
def test_mx13_negative_ratio_times_everything_is_caught(world, v2, tmp_path):
    """음성 대조: 고정 몫을 비율에 곱하는 판 1 셈 대역 → 공식 대조가 잡음."""
    src = S.mutant_src(
        tmp_path,
        {
            "extrap.py": [
                ("wall_full = max(wall, fs + (wall - fs) * ratio)", "wall_full = wall * ratio")
            ]
        },
    )
    rc, st, err = _run(
        world, "mx13-mut-ratio", v2.train_t, v2.bl, limit=3, src=src, delay_load=SAMPLE_DELAY
    )
    assert rc == 0, err
    _ran_fresh(st)
    prob = _formula_problem(_meas(_art(world, st)))
    print("음성 대조(고정 몫도 비율 곱):", prob)
    assert prob and "fixed + (표본 − fixed) × ratio" in prob


@pytest.mark.slow
@pytest.mark.parametrize(
    "tag, label, old, new, kw",
    [
        (
            "a",
            "① 구간 뺌",
            "fixed_seconds=fixed_a + timing.get(",
            "fixed_seconds=0.0 * fixed_a + timing.get(",
            {"delay_load": SAMPLE_DELAY},
        ),
        (
            "b",
            "② retokenize 뺌",
            'fixed_seconds=fixed_a + timing.get("retokenize_seconds", 0.0)',
            "fixed_seconds=fixed_a",
            {"delay_retokenize": SAMPLE_DELAY},
        ),
    ],
)
def test_mx13_negative_dropping_a_fixed_segment_is_caught(
    world, v2, tmp_path, base_fixed, tag, label, old, new, kw
):
    src = S.mutant_src(tmp_path, {"cli.py": [(old, new)]})
    rc, st, err = _run(world, f"mx13-mut-{tag}", v2.train_t, v2.bl, limit=3, src=src, **kw)
    assert rc == 0, err
    _ran_fresh(st)
    ef = _meas(_art(world, st))["mix.extrapolated_full"]
    print(
        f"음성 대조({label}): fixed_seconds =",
        ef["fixed_seconds"],
        "기준",
        base_fixed,
        "지연",
        SAMPLE_DELAY,
    )
    assert not _grew(ef, base_fixed, SAMPLE_DELAY)


def test_mx13_extrapolate_function_math_and_version1_call_unchanged():
    sample = {"units_in": 100, "units_taken": 1}
    s2 = dict(sample)
    got = E.extrapolate(
        s2,
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=4.0,
        fixed_rss_mb=300.0,
    )
    assert got["wall_seconds"] == pytest.approx(4.0 + 6.0 * 100) and got["peak_rss_mb"] >= 500.0
    assert got["fixed_seconds"] == 4.0 and got["fixed_rss_mb"] == 300.0
    assert got["wall_seconds"] >= 10.0
    # 고정 몫이 표본 시간보다 커도 표본보다 작게 나오지 않음
    big = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=50.0,
        fixed_rss_mb=300.0,
    )
    assert big["wall_seconds"] >= 10.0
    # 판 1 입력(고정 몫 없음)은 판 1 과 같은 값·같은 키
    v1 = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
    )
    assert v1 == {
        "basis": {"by": "문서", "ratio": 100.0, "inherited": False},
        "wall_seconds": 1000.0,
        "peak_rss_mb": 40100.0,
        "memory_rule": "holds_units",
        "base_rss_mb": 100.0,
    }
    # 공통 §A3: holds_units 는 fixed_rss + (표본 peak − fixed_rss) × ratio
    hu = E.extrapolate(
        dict(sample),
        by="문서",
        wall=10.0,
        peak=500.0,
        base=100.0,
        inputs_sample=False,
        upstream=None,
        fixed_seconds=4.0,
        fixed_rss_mb=300.0,
        memory_rule="holds_units",
    )
    assert hu["peak_rss_mb"] == pytest.approx(300.0 + 200.0 * 100)


def test_mx13_fixed_values_stay_out_of_identity(world, v2):
    """재기록 금지(공통 §A3): fixed_* 는 measures 안에만 — resolved_config·manifest 에 없음, 같은 입력 두 번 = 같은 content_id."""
    st, m = _full_run(world, v2, "mx13-id-a")
    d = _art(world, st)
    for rel in ("resolved_config.yaml", "manifest.json"):
        assert (
            "fixed_seconds" not in (d / rel).read_text()
            and "fixed_rss_mb" not in (d / rel).read_text()
        )
    assert m["mix.extrapolated_full"]["fixed_seconds"] is not None


# ───────────────────────────── MX-14 비율 단위 이어받기 ─────────────────────────────


def _sample_clean(world, source: str, name: str, ratio: float, by: str) -> Path:
    """표본 prep 산출물(실물 prep 을 limit=1 로) + 상류 외삽 measure 를 지정한 값으로 덮어씀(상류 단위 이름이 다를 때를 시험)."""
    rc, st, err = X.PF.run_prep(
        world.out,
        world.root / "runs" / f"prep-{name}",
        X.PF.clean_params(world.out, world.texts[source][0], world.reg, source, limit=1),
        name=name,
    )
    assert rc == 0, err
    d = world.out / st["clean"]
    m = json.loads((d / "measures.json").read_text())
    m["prep.extrapolated_full"] = {
        "basis": {"by": by, "ratio": ratio, "inherited": False},
        "wall_seconds": 1.0,
        "peak_rss_mb": 1.0,
        "memory_rule": "streaming",
        "base_rss_mb": 1.0,
    }
    S.set_measures(d, m)
    return d


@pytest.fixture(scope="module")
def sample_inputs(world):
    return {
        "law": _sample_clean(world, "law", "mx14-law-s", 7.5, "단위"),
        "precedent": _sample_clean(world, "precedent", "mx14-prec-s", 20.0, "행"),
    }


def _sample_params(world, v2, sample_inputs):
    p = _params(world, None, v2.bl_plain, corpus=("law", "precedent"), limit=50)
    p["corpus"] = [X.ref(world.out, sample_inputs[s], "c") for s in ("law", "precedent")]
    marks = X.PF.make_empty_marks(world.out, [*world.clean.values(), *sample_inputs.values()])
    p["marks"] = X.ref(world.out, marks, "marks")
    return p


def test_mx14_not_sample_input_by_document_and_own_ratio(world, v2):
    _st, m = _full_run(world, v2, "mx14-own")
    b = m["mix.extrapolated_full"]["basis"]
    assert b["by"] == "문서" and b["inherited"] is False
    s = m["mix.sample"]
    assert b["ratio"] == pytest.approx(s["units_in"] / s["units_taken"])


def _run_inherit(world, v2, sample_inputs, name, src=S.MIX_SRC):
    rc, st, err = S.run_mix_with(
        world.out,
        world.root / "runs" / name,
        _sample_params(world, v2, sample_inputs),
        name=name,
        src=src,
    )
    assert rc == 0, err
    return st, _meas(_art(world, st))


def test_mx14_sample_input_inherits_upstream_by_and_max_ratio(world, v2, sample_inputs):
    _st, m = _run_inherit(world, v2, sample_inputs, "mx14-inh")
    b = m["mix.extrapolated_full"]["basis"]
    assert b == {"by": "행", "ratio": 20.0, "inherited": True}  # 최대 비율을 낸 입력(판례)의 by


@pytest.mark.slow
def test_mx14_negative_always_document_is_caught(world, v2, sample_inputs, tmp_path):
    src = S.mutant_src(tmp_path, {"extrap.py": [("by = upstream_by or by", "by = by")]})
    st, m = _run_inherit(world, v2, sample_inputs, "mx14-mut", src=src)
    _ran_fresh(st)
    b = m["mix.extrapolated_full"]["basis"]
    print("음성 대조(by 를 늘 문서로):", b)
    assert b["by"] == "문서" and b["by"] != "행"  # 이어받기 시험(위)이 이 구현을 잡음
