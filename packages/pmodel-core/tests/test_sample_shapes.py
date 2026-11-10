# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험 안에서 늦게 import(수집이 구현 도중 상태에 깨지지 않게)
"""표본 실행 공통 규약(spine.md §5.4) 단위 시험 — 합성 입력만: --sample 꼴 다섯·잘못된 꼴, 한 줄 전달, 끝 화면 문구."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_core import cli, recipe, runner

OK = [
    ("files:3", {"files": 3}),
    ("fraction:0.25", {"fraction": 0.25}),
    ("fraction:1", {"fraction": 1.0}),  # 0 < p ≤ 1 — 1 은 허용
    ("rows:2000", {"rows_per_file": 2000}),
    ("files:1,rows:2000", {"files": 1, "rows_per_file": 2000}),
    ("fraction:0.5,rows:10", {"fraction": 0.5, "rows_per_file": 10}),
    (
        "rows:7,files:2",
        {"files": 2, "rows_per_file": 7},
    ),  # 입력 순서와 상관없이 files|fraction 먼저
]
BAD = [
    "files:0",
    "files:01",
    "files:+1",
    "files:1.5",
    "fraction:0",
    "fraction:1.01",
    "fraction:nan",
    "fraction:-0.1",
    "rows:0",
    "rows:x",
    "files:1,fraction:0.5",
    "files:1,files:2",
    "rows:1,rows:2",
    "files:1,",
    ",rows:1",
    "",
    "files",
    "bytes:3",
    "files:1,bytes:3",
    "files:1;rows:2",
]


@pytest.mark.parametrize(("raw", "want"), OK)
def test_sample_shapes_accepted(raw, want):
    got = cli._sample(raw)
    assert got == want and list(got) == [
        k for k in ("files", "fraction", "rows_per_file") if k in want
    ]


@pytest.mark.parametrize("raw", BAD)
def test_sample_shapes_rejected(raw):
    with pytest.raises(recipe.RecipeError) as e:
        cli._sample(raw)
    assert (
        e.value.problems[0].code == "input_invalid"
        and "files:1,rows:2000" in e.value.problems[0].message
    )


def test_sample_none_passes():
    assert cli._sample(None) is None


@pytest.mark.parametrize(
    ("raw", "line"),
    [
        (r, f" --sample {r}")
        for r in (
            "files:3",
            "fraction:0.25",
            "rows:2000",
            "files:1,rows:2000",
            "fraction:0.5,rows:10",
        )
    ],
)
def test_runner_emits_one_sample_flag(raw, line):
    assert (
        runner._sample_opt({"sample": cli._sample(raw)}) == line
    )  # 되돌려 쓴 줄이 처음 줄과 같음(왕복)
    assert runner._sample_opt({"sample": cli._sample(raw), "limit": 5}) == " --limit 5" + line
    assert runner._sample_opt({}) == "" and runner._sample_opt({"sample": None}) == ""


def _plan(params, tool="demo"):
    return SimpleNamespace(tool=tool, params=params)


def _outs(tmp_path: Path, measures: dict) -> dict:
    d = tmp_path / "out"
    d.mkdir()
    (d / runner.MEASURES_NAME).write_text(json.dumps(measures))
    return {"x": d}


M = {
    "demo.sample": {
        "files_sampled": 1,
        "files_located": 4,
        "records_read": 2000,
        "records_in_sampled_files": 15011,
    }
}


def _lines(plan, outs, tmp_path):
    rep = runner._sample_report(plan, outs, tmp_path / "run")
    return rep, cli._sample_report_lines(rep)


def test_end_screen_sample_rows(tmp_path):
    rep, ls = _lines(
        _plan({"sample": {"files": 1, "rows_per_file": 2000}}), _outs(tmp_path, M), tmp_path
    )
    assert rep["shape"] == "files:1,rows:2000" and len(ls) == 1
    assert ls[0] == (
        f"      표본 실행(files:1,rows:2000): 읽은 2000 / 전체 15011 행(고른 파일 1/4개) — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — {tmp_path / 'run' / 'status.sample.json'}"
    )


def test_end_screen_sample_files_when_no_total(tmp_path):
    m = {
        "demo.sample": {
            k: v for k, v in M["demo.sample"].items() if k != "records_in_sampled_files"
        }
    }
    _, ls = _lines(_plan({"sample": {"files": 1}}), _outs(tmp_path, m), tmp_path)
    assert len(ls) == 1 and "표본 실행(files:1): 파일 1/4개, 읽은 2000 행" in ls[0]


@pytest.mark.parametrize("drop", ["records_read", "files_sampled", "files_located"])
def test_end_screen_missing_key_gives_no_sentence(tmp_path, drop):
    m = {"demo.sample": {k: v for k, v in M["demo.sample"].items() if k != drop}}
    assert _lines(_plan({"sample": {"files": 1}}), _outs(tmp_path, m), tmp_path)[1] == []


def test_end_screen_register_only_and_full_run(tmp_path):
    o = _outs(tmp_path, {})
    (tmp_path / "b").mkdir()
    assert _lines(_plan({"register_only": True}), o, tmp_path)[1] == [
        "      등록만 — 문서·기록 0건(원본 목록에만 올림)"
    ]
    ls = _lines(
        _plan({"register_only": True, "sample": {"files": 1}}), _outs(tmp_path / "b", M), tmp_path
    )[1]
    assert [x.strip()[:2] for x in ls] == ["표본", "등록"]  # 줄 순서: 표본 → 등록만
    assert _lines(_plan({}), o, tmp_path) == ({}, [])  # 전체 실행·등록만 아님 → 아무 줄도 없음
    assert _lines(_plan({"register_only": False}), o, tmp_path)[1] == []


def test_end_screen_other_tool_name(tmp_path):  # 도구 이름에 묶이지 않음(공용 이름 규약)
    ls = _lines(
        _plan({"sample": {"rows_per_file": 5}}, tool="other"),
        _outs(tmp_path, {"other.sample": M["demo.sample"]}),
        tmp_path,
    )[1]
    assert len(ls) == 1 and "표본 실행(rows:5)" in ls[0]
    assert (
        _lines(
            _plan({"sample": {"rows_per_file": 5}}, tool="other"),
            _outs(tmp_path / "c", M) if (tmp_path / "c").mkdir() is None else None,
            tmp_path,
        )[1]
        == []
    )


def test_sample_option_guidance_text():
    from pmodel_core import spec

    rows = {"one_of": [{"files": "int"}, {"files": "int", "rows_per_file": "int"}]}
    assert spec._takes_rows(rows) and spec._takes_rows({"fields": {"rows_per_file": "int"}})
    assert (
        not spec._takes_rows({"one_of": [{"files": "int"}, {"fraction": "float"}]})
        and not spec._takes_rows(None)
        and not spec._takes_rows({})
    )
    d = lambda **kw: SimpleNamespace(parameters=("sample",), **kw)  # noqa: E731
    assert recipe.sample_option(d(sample_rows=True)) == "--sample files:<N>[,rows:<M>]"
    assert recipe.sample_option(d(sample_rows=False)) == "--sample files:<N>"
    assert (
        recipe.sample_option(SimpleNamespace(parameters=("limit", "sample"), sample_rows=True))
        == "--limit <N>"
    )  # 기존 우선순위 그대로


def test_source_passthrough_has_language_index():
    from pmodel_core import config

    assert (
        "language_index" in config.SOURCE_PASSTHROUGH
        and "language_index" in config.SOURCE_ENTRY_KEYS
    )


def test_end_screen_language_register_only(tmp_path):
    n = iter(range(99))

    def outs(**byrole):
        r, base = {}, tmp_path / f"o{next(n)}"
        for role, m in byrole.items():
            (base / role).mkdir(parents=True)
            (base / role / runner.MEASURES_NAME).write_text(json.dumps(m))
            r[role] = base / role
        return r

    k = "demo.records_language_register_only"
    line = "      언어 거름 — 허용 언어 밖이라 등록만: {}건(기록을 내지 않고 원본 목록에만)"
    # qa 값이 text 보다 앞서고, 전체 실행(표본 아님)에도 낸다. raw 의 0 은 안 본다
    assert _lines(_plan({}), outs(raw={k: 0}, text={k: 5}, qa={k: 7}), tmp_path)[1] == [
        line.format(7)
    ]
    assert _lines(_plan({}), outs(raw={k: 0}, text={k: 5}), tmp_path)[1] == [line.format(5)]
    assert _lines(_plan({}), outs(raw={k: 0}), tmp_path) == ({}, [])
    assert (
        _lines(_plan({}), outs(qa={k: None}), tmp_path)[1] == []
    )  # null(languages_allowed 없음) → 내지 않음
    assert _lines(_plan({}), outs(qa={k: 0}), tmp_path)[1] == [line.format(0)]  # 0 은 값이다


def test_end_screen_line_order_sample_register_language(tmp_path):
    (tmp_path / "q").mkdir()
    d = tmp_path / "q" / "qa"
    d.mkdir()
    (d / runner.MEASURES_NAME).write_text(
        json.dumps({**M, "demo.records_language_register_only": 3})
    )
    ls = _lines(_plan({"register_only": True, "sample": {"files": 1}}), {"qa": d}, tmp_path)[1]
    assert [x.strip()[:2] for x in ls] == ["표본", "등록", "언어"]


def test_approval_gap_does_not_advise_pmodel_run_for_tool_without_protocol(monkeypatch):
    plan = SimpleNamespace(
        tool="demo", skipped=False, params={"ap": None}, stage="s", run_id="r1", base_key="k"
    )
    runs = [{"id": "r1", "params_from_config": {"ap": "sources.full_run_approval.r1"}}]

    def bundle(proto):
        tool = SimpleNamespace(name="demo", approval_param="ap", run_protocol=proto)
        return SimpleNamespace(tools={"demo": tool}, stage=lambda _s: {"runs": runs})

    monkeypatch.setattr(runner, "pilot_cmd", lambda *_a: "pmodel run s --run r1 --sample files:1")
    det = SimpleNamespace(attempts=[])
    p, nxt = runner._gap(bundle(None), plan, det)
    assert (
        p.code == "human_input_needed"
        and nxt == ["docs/tools/demo.md 1절의 단독 명령 표"]
        and p.next == nxt[0]
    )
    assert not any(x.startswith("pmodel run") for x in nxt)
    p, nxt = runner._gap(bundle(1), plan, det)  # 규약이 있으면 지금처럼 표본 명령
    assert nxt == ["pmodel run s --run r1 --sample files:1"]


def test_source_passthrough_has_language_script_subsets():
    from pmodel_core import config

    assert (
        "language_script_subsets" in config.SOURCE_PASSTHROUGH
        and "language_script_subsets" in config.SOURCE_ENTRY_KEYS
    )


def test_extrapolation_compares_only_axes_with_a_key():
    from pmodel_core import config

    f = {"demo.wall_seconds": 100.0, "demo.peak_rss_mb": 9000.0}
    # 시간 축만 있는 외삽(메모리 외삽을 안 내는 도구): 메모리 줄은 「대조하지 못함」도 알림도 없음
    assert (
        config.extrapolation_alerts(
            "demo", {"demo.extrapolated_full": {"wall_seconds": 60.0}}, f, factor=2.0
        )
        == []
    )
    out = config.extrapolation_alerts(
        "demo", {"demo.extrapolated_full": {"wall_seconds": 10.0}}, f, factor=2.0
    )
    assert len(out) == 1 and out[0].startswith("알림: 전체 실행의 wall_seconds")
    # 키가 있는데 값이 null → 대조하지 못함(조용히 넘기지 않음)
    out = config.extrapolation_alerts(
        "demo",
        {"demo.extrapolated_full": {"wall_seconds": 60.0, "peak_rss_mb": None}},
        f,
        factor=2.0,
    )
    assert len(out) == 1 and out[0].startswith("대조하지 못함: peak_rss_mb")
    # 두 축 다 있고 둘 다 넘음
    assert (
        len(
            config.extrapolation_alerts(
                "demo",
                {"demo.extrapolated_full": {"wall_seconds": 1.0, "peak_rss_mb": 1.0}},
                f,
                factor=2.0,
            )
        )
        == 2
    )
    # 축 키가 하나도 없으면 조용히 통과하지 않고 한 줄
    out = config.extrapolation_alerts(
        "demo", {"demo.extrapolated_full": {"basis": "x"}}, f, factor=2.0
    )
    assert len(out) == 1 and out[0].startswith("대조하지 못함")


# ── [compat] compatible_from (ingest.md §20.3 1단계) ──────────────────────────────


def _decl(tmp_path, compat: str, cv: int = 3):
    from pmodel_core import spec

    (p := tmp_path / "tool.toml").write_text(
        f'[tool]\nname = "t"\ncommands = ["c"]\ncontract_version = {cv}\n{compat}', encoding="utf-8"
    )
    return spec.load_tool(p)


def test_compat_declaration(tmp_path):
    assert (
        _decl(tmp_path, "").compatible_from is None and not _decl(tmp_path, "").problems
    )  # 없으면 지금과 같음
    d = _decl(tmp_path, "[compat]\ncompatible_from = 2\n")
    assert d.compatible_from == 2 and not d.problems
    assert (
        _decl(tmp_path, "[compat]\ncompatible_from = 3\n").compatible_from == 3
    )  # 자기 판과 같음 = 호환 없음과 같은 뜻, 허용
    for bad in (
        "compatible_from = 4",
        "compatible_from = 0",
        'compatible_from = "2"',
        "compatible_from = 2.0",
        "compatible_from = true",
        "compatible_from = 2\nextra = 1",
        "",
    ):
        d = _decl(tmp_path, f"[compat]\n{bad}\n")
        assert d.compatible_from is None and any("[compat]" in x for x in d.problems), bad


def _comp(cv, **kw):
    return {
        "rules": 1,
        "stage": "s",
        "run_id": "r",
        "tool": "t",
        "tool_version": f"v{cv}",
        "contract_version": cv,
        "command": "c",
        "source_digest": f"d{cv}",
        "params": {"a": 1, "rights": {"x": "y"}},
        "inputs": {"i": "c1"},
        **kw,
    }


def _decl2(tmp_path, compat: str):
    from pmodel_core import spec

    (p := tmp_path / "tool.toml").write_text(
        f'[tool]\nname = "t"\ncommands = ["c", "d"]\ncontract_version = 3\n{compat}',
        encoding="utf-8",
    )
    return spec.load_tool(p)


def test_compat_commands_declaration(tmp_path):
    """D2-0422: `[compat].commands` — [tool].commands 안의 비지 않은 목록, 없으면 도구 전체(빈 튜플)."""
    assert _decl2(tmp_path, "[compat]\ncompatible_from = 2\n").compat_commands == ()
    d = _decl2(tmp_path, '[compat]\ncompatible_from = 2\ncommands = ["c"]\n')
    assert d.compatible_from == 2 and d.compat_commands == ("c",) and not d.problems
    for bad in (
        "commands = []",
        'commands = ["zzz"]',
        'commands = ["c", "c"]',
        'commands = "c"',
        "commands = [1]",
        'commands = ["c", "zzz"]',
    ):
        d = _decl2(tmp_path, f"[compat]\ncompatible_from = 2\n{bad}\n")
        assert d.compat_commands == () and d.compatible_from is None, bad
        assert any("[compat]" in x for x in d.problems), bad
    # commands 만 있고 compatible_from 이 없는 선언도 오류
    d = _decl2(tmp_path, '[compat]\ncommands = ["c"]\n')
    assert any("[compat]" in x for x in d.problems)


def test_compat_why_commands_limits_compat_to_listed_commands():
    d = SimpleNamespace(compatible_from=2, compat_commands=("c",))
    assert runner._compat_why(d, _comp(2), _comp(4)) is not None  # 명령 c 는 목록 안
    other = {"command": "d"}
    # 목록 밖 명령은 호환 아님
    assert runner._compat_why(d, _comp(2, **other), _comp(4, **other)) is None
    # 옛·새 명령이 다르면 어느 쪽이든 아님
    assert runner._compat_why(d, _comp(2), _comp(4, **other)) is None
    assert runner._compat_why(d, _comp(2, **other), _comp(4)) is None
    # 목록 없음(빈 튜플·속성 없음) = 기존 동작(도구 전체)
    for decl in (
        SimpleNamespace(compatible_from=2, compat_commands=()),
        SimpleNamespace(compatible_from=2),
    ):
        assert runner._compat_why(decl, _comp(2, **other), _comp(4, **other)) is not None


def test_compat_why():
    d = SimpleNamespace(compatible_from=2)
    why = runner._compat_why(d, _comp(2), _comp(4))
    assert why == "끝남(호환 — 계약 판 2 산출물, 지금 판 4 와 같은 출력 규칙)"
    assert runner._compat_why(d, _comp(4), _comp(4)) is not None  # 같은 판(코드만 다름도 호환)
    assert (
        runner._compat_why(d, _comp(1), _comp(4)) is None
    )  # 옛 판이 compatible_from 보다 낮음 = 출력 규칙이 다름
    assert (
        runner._compat_why(SimpleNamespace(compatible_from=None), _comp(2), _comp(4)) is None
    )  # [compat] 없는 도구는 지금처럼
    assert (
        runner._compat_why(d, _comp(5), _comp(4)) is None
    )  # 더 새 판의 산출물은 호환으로 보지 않음
    for key, val in (
        ("params", {"a": 2, "rights": {"x": "y"}}),
        ("inputs", {"i": "c2"}),
        ("command", "z"),
    ):
        assert runner._compat_why(d, _comp(2, **{key: val}), _comp(4)) is None, (
            key
        )  # params·inputs·rights 가 다르면 낡음
    assert runner._compat_why(d, _comp(2, params={"a": 1, "rights": {"x": "n"}}), _comp(4)) is None


def test_compat_why_ignores_sample_only_params_on_full_runs():
    """D2-0412: 표본 전용 파라미터 규칙(§5.18.6 E3) 이전의 전체 실행은 그 파라미터를 키 성분에 담고 있음 — 호환 비교에서는 빼고 봄."""
    d = SimpleNamespace(compatible_from=1, sample_only_params=("pilot",))
    old = _comp(1, params={"a": 1, "pilot": {"n": 3}, "rights": {"x": "y"}})
    assert runner._compat_why(d, old, _comp(1)) is not None
    assert (
        runner._compat_why(d, old, _comp(1, params={"a": 2, "rights": {"x": "y"}})) is None
    )  # 다른 params 는 그대로 낡음
    no_sop = SimpleNamespace(compatible_from=1)
    assert runner._compat_why(no_sop, old, _comp(1)) is None  # 선언이 없으면 빼지 않음
    smp = _comp(1, params={"a": 1, "pilot": {"n": 3}, "sample": {"files": 1}, "rights": {"x": "y"}})
    assert (
        runner._compat_why(
            d, smp, _comp(1, params={"a": 1, "sample": {"files": 1}, "rights": {"x": "y"}})
        )
        is None
    )  # 표본 실행은 빼지 않음


# ── record_exclusions (ingest.md §21 — 꼴만, 의미는 도구 precheck) ───────────────────

GOOD = [
    {"id": "a.csv:1", "reason": "answer_conflict", "decision": "D2-0274", "pair": "a.csv:2"},
    {"id": "a.csv:2", "reason": "duplicate_item", "decision": "D2-0274"},
]


def test_record_exclusions_shape():
    from pmodel_core import config

    assert (
        "record_exclusions" in config.SOURCE_PASSTHROUGH
        and "record_exclusions" in config.SOURCE_ENTRY_KEYS
    )
    f = config._record_exclusions_problems
    assert f("at", GOOD) == [] and f("at", []) == []
    bad = {
        "not a list": {"id": "x"},
        "str items": ["x"],
        "missing decision": [{"id": "x", "reason": "answer_conflict"}],
        "missing id": [{"reason": "answer_conflict", "decision": "d"}],
        "unknown key": [{**GOOD[0], "note": "z"}],
        "bad reason": [{**GOOD[0], "reason": "other"}],
        "reason not str": [{**GOOD[0], "reason": 3}],
        "empty id": [{**GOOD[0], "id": ""}],
        "id not str": [{**GOOD[0], "id": 7}],
        "decision not str": [{**GOOD[0], "decision": None}],
        "pair not str": [{**GOOD[0], "pair": 5}],
    }
    for name, val in bad.items():
        out = f("at", val)
        assert out and all(x.startswith("at: record_exclusions") for x in out), (name, out)
    assert f("at", [{**GOOD[0], "reason": "other"}, "x"]).__len__() == 2  # 원소마다 따로 알림


def test_record_exclusions_checked_on_source_entry(tmp_path):
    import test_rules7 as t7

    assert (
        t7._check(
            tmp_path,
            t7.REVIEW
            + 'record_exclusions = [{ id = "a:1", reason = "answer_conflict", decision = "D2-0274" }]\n',
        )
        == []
    )
    probs = t7._check(
        tmp_path,
        t7.REVIEW + 'record_exclusions = [{ id = "a:1", reason = "nope", decision = "D2-0274" }]\n',
    )
    assert any("record_exclusions[0].reason" in x for x in probs), probs


def test_model_undecided_reads_registry():
    """D2-0414: each_model run 의 등록부 항목 repo·revision 이 비면 「모델 미정」(status 가 승인 대기와 구분)."""
    runs = [{"id": "a", "_model": {"name": "m.a"}}, {"id": "b", "_model": {"name": "m-b"}}, {"id": "c"}, {"id": "t", "_model": {"name": "tiny"}}]
    models = {"m.a": {"repo": "x/y", "revision": "0" * 40}, "m-b": {"repo": None, "revision": None}, "tiny": {"kind": "random_init"}}
    b = SimpleNamespace(stage=lambda s: {"runs": runs}, config={"base_model": {"models": models}})
    assert runner._model_undecided(b, "s", "a") is None
    assert runner._model_undecided(b, "s", "b") == "base_model.models.m-b"
    assert runner._model_undecided(b, "s", "c") is None  # each_model 이 아닌 run
    assert runner._model_undecided(b, "s", "t") is None  # 무작위 초기화는 가중치가 없음
