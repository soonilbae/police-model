# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험 안에서 늦게 import(수집이 구현 도중 상태에 깨지지 않게)
"""P1 마무리 묶음 spine 몫(spine.md §5.20) 단위 시험 — 설정 나누기 로더(CF1~CF3)·`--jobs`(JB1)·승인 줄(AL1)·「끝남」 run(RP2). 합성 입력만."""

import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pmodel_core import cli, config, executor, recipe, resolver, runner
from pmodel_core.errors import Problem

R = recipe

# ── combine_config(CF2) ─────────────────────────────────────────────────────────


def test_combine_config_disjoint_mapping_merges_and_origin_names_files():
    m, o, d = R.combine_config(
        [
            ("config.yaml", {"a": 1, "sources": {"use": {"x": True}}}),
            ("ingest.yaml", {"b": [1], "sources": {"langs": {"k": 1}}}),
        ]
    )
    assert d == [] and m == {"a": 1, "b": [1], "sources": {"use": {"x": True}, "langs": {"k": 1}}}
    assert o == {
        "a": "config:config.yaml",
        "sources.use.x": "config:config.yaml",
        "b": "config:ingest.yaml",
        "sources.langs.k": "config:ingest.yaml",
    }


@pytest.mark.parametrize(
    ("a", "b", "path"),
    [
        ({"k": 1}, {"k": 2}, "k"),  # 같은 잎
        ({"s": {"x": 1}}, {"s": {"x": 1}}, "s.x"),  # 값이 같아도 겹침
        ({"s": {"x": 1}}, {"s": 5}, "s"),  # 매핑 대 잎
        ({"s": 5}, {"s": {"x": 1}}, "s"),
        ({"s": {"x": {"y": 1}}}, {"s": {"x": {"y": 2}}}, "s.x.y"),  # 깊은 겹침
    ],
)
def test_combine_config_duplicates_rejected(a, b, path):
    _, _, d = R.combine_config([("one.yaml", a), ("two.yaml", b)])
    assert [x[0] for x in d] == [path] and d[0][1:] == ("one.yaml", "two.yaml")


def test_combine_config_does_not_alias_inputs():
    src = {"s": {"x": [1]}}
    m, _, _ = R.combine_config([("a.yaml", src)])
    m["s"]["x"].append(2)
    assert src == {"s": {"x": [1]}}


# ── 로더(load_bundle) — 합성 저장소 ──────────────────────────────────────────────

smoke = pytest.importorskip("pmodel_testing.smoke")


def _split(root: Path, sections: tuple[str, ...], also: dict | None = None) -> None:
    """tiny 레시피의 config.yaml 에서 최상위 절 몇 개를 config/split.yaml 로 옮긴다(값은 그대로)."""
    rd = smoke.recipe_dir(root)
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    moved = {k: cfg.pop(k) for k in sections}
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (rd / "config").mkdir(exist_ok=True)
    (rd / "config" / "split.yaml").write_text(
        yaml.safe_dump({**moved, **(also or {})}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def _bundle(root: Path):
    return R.load_bundle(config.load_settings(root))


def _dump(root: Path) -> dict:
    b = _bundle(root)
    out = {}
    for st, sd in b.recipe["stages"].items():
        for r in sd.get("runs") or []:
            try:
                for p in R.plan_stage(
                    b, st, sample=None, limit=None, run_ids=[r["id"]], accept_risk=None
                ):
                    out[f"{st}/{p.run_id}"] = (p.run_key, p.base_key, p.params, p.origin)
            except (
                recipe.RecipeError,
                resolver.RefError,
            ) as e:  # 막힌 run 도 같은 이유로 막혀야 함
                out[f"{st}/{r['id']}"] = str([x.code for x in e.problems])
    return out


def test_cf1_split_keeps_every_plan_byte_identical(tmp_path):
    a, b = smoke.make_repo(tmp_path, name="a"), smoke.make_repo(tmp_path, name="b")
    _split(b, ("stub", "gates_tiny"))
    da, db = _dump(a), _dump(b)
    assert da and da == db  # params·run_key·base_key·origin(config 로 그대로) 모두 같음
    assert any(
        isinstance(v, tuple) for v in da.values()
    )  # 계획이 선 run 이 실제로 있음(전부 막힌 비교가 아님)
    assert (
        _bundle(b).config_origin["stub.score"] == "config:split.yaml"
    )  # 파일 이름은 origin 표(logs 용)에만


def test_cf2_duplicate_key_across_files_rejected_with_both_files(tmp_path):
    root = smoke.make_repo(tmp_path)
    _split(root, ("stub",))
    assert _bundle(root)  # 겹침 없음 — 통과
    (smoke.recipe_dir(root) / "config" / "again.yaml").write_text(
        "stub:\n  score: 0.1\n", encoding="utf-8"
    )
    with pytest.raises(recipe.RecipeError) as e:
        _bundle(root)
    p = e.value.problems[0]
    assert (
        p.code == "config_duplicate_key"
        and "stub.score" in p.message
        and "split.yaml" in p.message
        and "again.yaml" in p.message
    )


def test_cf3_local_may_override_split_file_keys_and_rejects_unknown(tmp_path):
    root = smoke.make_repo(tmp_path)
    _split(root, ("stub",))
    local = smoke.recipe_dir(root) / "config.local.yaml"
    local.write_text("stub:\n  score: 0.5\n", encoding="utf-8")
    b = _bundle(root)
    assert b.config["stub"]["score"] == 0.5 and b.config_origin["stub.score"] == "config_local"
    local.write_text("stub:\n  nope: 1\n", encoding="utf-8")
    with pytest.raises(recipe.RecipeError) as e:
        _bundle(root)
    assert e.value.problems[0].code == "config_unknown_key"


def test_loader_ignores_yaml_outside_config_dir(tmp_path):
    root = smoke.make_repo(tmp_path)
    (smoke.recipe_dir(root) / "extra.yaml").write_text("stub:\n  score: 0.1\n", encoding="utf-8")
    (smoke.recipe_dir(root) / "config").mkdir()
    (smoke.recipe_dir(root) / "config" / "notes.txt").write_text(
        "stub:\n  score: 0.1\n", encoding="utf-8"
    )
    assert _bundle(root).config["stub"]["score"] == 0.8


def test_read_base_config_matches_loader(tmp_path):
    root = smoke.make_repo(tmp_path)
    _split(root, ("stub", "gates_tiny"))
    assert R.read_base_config(smoke.recipe_dir(root)) == _bundle(root).config


def _docs_per_file(rd: Path) -> dict[str, dict]:
    """config.yaml + config/*.yaml(이름 순) 파일마다의 문서 — 파일을 직접 읽는다(로더를 거치지 않음)."""
    out: dict[str, dict] = {}
    for p in [rd / "config.yaml", *sorted((rd / "config").glob("*.yaml"))]:
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        assert isinstance(doc, dict), f"{p.name}: 최상위가 매핑이 아님"
        out[p.name] = doc
    return out


def _leaf_paths(v, at: str):
    """매핑은 안으로 들어가고, 그 밖(스칼라·목록·빈 매핑)은 잎 — 로더(combine_config)의 겹침 기준과 같은 정의."""
    if isinstance(v, dict) and v:
        for k, x in v.items():
            yield from _leaf_paths(x, f"{at}.{k}" if at else str(k))
    else:
        yield at


def _overlaps(docs: dict[str, dict]) -> list[tuple[str, str, str]]:
    """두 파일이 같은 잎(또는 한쪽이 잎·다른 쪽이 매핑인 같은 자리)을 가지면 겹침. 최상위 키만 같은 것(절을 나눠 쓴 것)은 겹침이 아니다(CF2)."""
    seen: dict[str, str] = {}
    dups = []
    for name, doc in docs.items():
        for leaf in sorted(_leaf_paths(doc, "")):
            clash = next((w for q, w in seen.items() if q == leaf or q.startswith(leaf + ".") or leaf.startswith(q + ".")), None)
            if clash is not None and clash != name:
                dups.append((leaf, clash, name))
            else:
                seen.setdefault(leaf, name)
    return dups


def test_real_police_recipe_splits_into_disjoint_files():
    """저장소 레시피: 합친 설정의 최상위 키 = 파일별 최상위 키의 합집합(수 고정 없음)이고, 파일들이 같은 값을 두 번 갖지 않는다
    (겹침 = 같은 잎. 한 절을 여러 파일에 나눠 쓰는 것은 로더가 허용 — CF2). 값 동일성은 scripts 의 CF1 대조가 본다."""
    rd = Path(__file__).resolve().parents[3] / "recipes" / "police"
    if not (rd / "config").is_dir():
        pytest.skip("저장소 밖 사본")
    docs = _docs_per_file(rd)
    assert _overlaps(docs) == []
    union = set().union(*(set(d) for d in docs.values()))
    assert union, "설정 파일에서 최상위 키를 하나도 못 읽음"
    cfg = R.read_base_config(rd)
    assert set(cfg) == union
    assert {"sources", "convert", "compute", "stop_rule", "serve", "mix"} <= set(cfg)
    # sources 절도 같은 방식: 합친 값의 하위 키 = 파일들이 가진 sources 하위 키의 합집합(목록 고정 없음)
    assert set(cfg["sources"]) == set().union(*(set(d["sources"]) for d in docs.values() if "sources" in d))
    assert {"use", "languages_allowed", "full_run_approval", "kci_train"} <= set(cfg["sources"])
    assert cfg["compute"]["jobs_memory_floor_gb"] == 32


def test_overlap_check_catches_same_key_in_two_files(tmp_path):
    """음성 대조: 두 파일에 같은 키가 있으면 겹침 검사와 로더가 모두 잡는다. 최상위 키만 같고 안쪽이 다르면 겹침이 아니다."""
    rd = tmp_path / "rec"
    (rd / "config").mkdir(parents=True)
    (rd / "config.yaml").write_text("alpha: {x: 1}\nbeta: 2\n", encoding="utf-8")
    (rd / "config" / "one.yaml").write_text("alpha: {y: 2}\ngamma: 3\n", encoding="utf-8")  # alpha 절 나눠 씀 = 허용
    assert _overlaps(_docs_per_file(rd)) == []
    assert set(R.read_base_config(rd)) == {"alpha", "beta", "gamma"}
    (rd / "config" / "two.yaml").write_text("gamma: 4\n", encoding="utf-8")  # 일부러 같은 최상위 키·같은 잎
    assert _overlaps(_docs_per_file(rd)) == [("gamma", "one.yaml", "two.yaml")]
    with pytest.raises(Exception, match="gamma"):  # 로더도 거부
        R.read_base_config(rd)
    (rd / "config" / "two.yaml").write_text("alpha: {x: 9}\n", encoding="utf-8")  # 안쪽 잎이 겹침
    assert [d[0] for d in _overlaps(_docs_per_file(rd))] == ["alpha.x"]


# ── --jobs(JB1) ────────────────────────────────────────────────────────────────


def _stage_bundle(monkeypatch, plans, *, floor=32, run_ids=None):
    monkeypatch.setattr(runner.gates, "active_for", lambda *_a: [])
    monkeypatch.setattr(runner.gates, "frozen_problems", lambda *_a, **_k: [])
    monkeypatch.setattr(runner, "_plans", lambda *_a, **_k: plans)
    monkeypatch.setattr(runner, "JOBS_POLL_S", 0.01)
    monkeypatch.setattr(runner, "_decisions", lambda *_a: [])
    return SimpleNamespace(
        stage=lambda s: {"runs": [{"id": p.run_id} for p in plans]},
        gates=[],
        config={"compute": {"jobs_memory_floor_gb": floor}},
    )


def _plan(i, ex="local"):
    return SimpleNamespace(
        run_id=f"r{i}", skipped=None, alerts=[], executor=ex, run_key=f"k{i}", sealed_tier=None
    )


class _Probe:
    """가짜 _execute — 동시에 돈 run 수의 최댓값·시작 순서를 잰다. fail = 이 run 은 문제를 올림."""

    def __init__(self, fail=(), secs=0.15):
        self.lock, self.now, self.max, self.started, self.fail, self.secs = (
            threading.Lock(),
            0,
            0,
            [],
            set(fail),
            secs,
        )

    def __call__(self, bundle, plan, res, **_kw):
        with self.lock:
            self.now += 1
            self.max = max(self.max, self.now)
            self.started.append(plan.run_id)
        time.sleep(self.secs)
        res.runs.append({"run_id": plan.run_id, "state": "completed"})
        if plan.run_id in self.fail:
            res.problems.append(Problem("run_failed", f"{plan.run_id} 실패", "x", "y"))
        with self.lock:
            self.now -= 1


def test_jobs_runs_n_at_once_and_reports_in_plan_order(monkeypatch):
    plans = [_plan(i) for i in range(1, 5)]
    b, probe = _stage_bundle(monkeypatch, plans), _Probe()
    monkeypatch.setattr(runner, "_execute", probe)
    monkeypatch.setattr(runner, "_mem_available_gb", lambda: 999.0)
    res = runner.run_stage(b, "s", jobs=2)
    assert probe.max == 2 and sorted(probe.started) == ["r1", "r2", "r3", "r4"]
    assert [r["run_id"] for r in res.runs] == ["r1", "r2", "r3", "r4"] and not res.problems


def test_jobs_default_is_sequential_and_unchanged(monkeypatch):
    b, probe = _stage_bundle(monkeypatch, [_plan(i) for i in range(1, 4)]), _Probe(secs=0.02)
    monkeypatch.setattr(runner, "_execute", probe)
    res = runner.run_stage(b, "s")
    assert probe.max == 1 and probe.started == ["r1", "r2", "r3"] and len(res.runs) == 3


def test_jobs_waits_while_memory_below_floor(monkeypatch):
    b, probe = _stage_bundle(monkeypatch, [_plan(i) for i in range(1, 4)], floor=32), _Probe()
    monkeypatch.setattr(runner, "_execute", probe)
    monkeypatch.setattr(
        runner, "_mem_available_gb", lambda: 10.0
    )  # 하한(32) 아래 — 도는 run 이 있으면 다음을 띄우지 않음
    res = runner.run_stage(b, "s", jobs=3)
    assert (
        probe.max == 1 and len(res.runs) == 3
    )  # 첫 run 은 바로, 나머지는 앞이 끝나야 — 끝내 다 돎(교착 없음)


def test_jobs_memory_floor_comes_from_config(monkeypatch):
    b, probe = _stage_bundle(monkeypatch, [_plan(i) for i in range(1, 4)], floor=5), _Probe()
    monkeypatch.setattr(runner, "_execute", probe)
    monkeypatch.setattr(runner, "_mem_available_gb", lambda: 10.0)  # 하한 5 이상 → 동시
    runner.run_stage(b, "s", jobs=3)
    assert probe.max == 3


def test_jobs_failure_lets_running_finish_but_starts_no_new(monkeypatch):
    plans = [_plan(i) for i in range(1, 6)]
    b, probe = _stage_bundle(monkeypatch, plans), _Probe(fail={"r2"}, secs=0.2)
    monkeypatch.setattr(runner, "_execute", probe)
    monkeypatch.setattr(runner, "_mem_available_gb", lambda: 999.0)
    res = runner.run_stage(b, "s", jobs=2)
    assert probe.started == ["r1", "r2"] and [r["run_id"] for r in res.runs] == [
        "r1",
        "r2",
    ]  # 뜬 둘은 끝까지, r3~r5 는 안 띄움
    assert [p.code for p in res.problems] == ["run_failed"]


def test_jobs_refused_for_remote_executor(monkeypatch):
    b, probe = _stage_bundle(monkeypatch, [_plan(1), _plan(2, ex="ssh")]), _Probe()
    monkeypatch.setattr(runner, "_execute", probe)
    res = runner.run_stage(b, "s", jobs=2)
    assert [p.code for p in res.problems] == ["option_not_supported"] and probe.started == []
    assert runner.run_stage(b, "s").problems == []  # --jobs 없이는 그대로


def test_mem_available_reads_proc_meminfo_or_none(monkeypatch):
    assert runner._mem_available_gb() is None or runner._mem_available_gb() > 0
    monkeypatch.setattr(Path, "read_text", lambda *_a, **_k: (_ for _ in ()).throw(OSError("x")))
    assert runner._mem_available_gb() is None


def test_cli_jobs_must_be_positive():
    for bad in (0, -2):
        with pytest.raises(recipe.RecipeError) as e:
            cli._jobs(SimpleNamespace(jobs=bad, line=["run", "s", "--jobs", str(bad)]))
        assert e.value.problems[0].code == "input_invalid"
    assert (
        cli._jobs(SimpleNamespace(jobs=None, line=[])) == 1
        and cli._jobs(SimpleNamespace(jobs=3, line=[])) == 3
    )


# ── 승인 줄(AL1) ───────────────────────────────────────────────────────────────


def _al(monkeypatch, tmp_path, waiting, sample_dirs, gaps, measure=None, wired=()):
    plans = [SimpleNamespace(run_id=i, tool="demo") for i in waiting]
    monkeypatch.setattr(
        runner,
        "stage_status",
        lambda *_a: SimpleNamespace(
            runs=[{"run_id": i, "state": "awaiting_approval"} for i in waiting]
            + [{"run_id": "ok", "state": "done"}]
        ),
    )
    monkeypatch.setattr(
        runner, "plan_stage", lambda *_a, **k: [p for p in plans if p.run_id in k["run_ids"]]
    )
    monkeypatch.setattr(runner, "run_dir", lambda *_a: tmp_path)
    monkeypatch.setattr(executor.Executor, "detect", staticmethod(lambda _d: None))
    monkeypatch.setattr(runner, "_gap", lambda _b, p, _d: gaps[p.run_id])
    monkeypatch.setattr(runner, "completed_outputs", lambda _b, _s, rid, **_k: sample_dirs.get(rid))
    monkeypatch.setattr(
        runner, "_measures", lambda _d: {"demo.sample": measure} if measure is not None else {}
    )
    return runner.approval_lines(
        SimpleNamespace(
            stage=lambda _s: {
                "runs": [
                    {"id": i, **({"sample_from_config": "k"} if i in wired else {})}
                    for i in waiting
                ]
            }
        ),
        "register",
    )


def test_approval_lines_draft_per_waiting_run(monkeypatch, tmp_path):
    d = tmp_path / "demo" / "raw" / "abcdef123456"
    d.mkdir(parents=True)
    got = _al(
        monkeypatch,
        tmp_path,
        ["a", "b"],
        {"a": {"raw": d, "text": tmp_path / "t"}},
        {
            "a": (
                Problem("human_input_needed", "m", "sources.full_run_approval.a", "n"),
                ["pmodel show demo/raw/abcdef123456"],
            ),
            "b": (
                Problem("human_input_needed", "m", "sources.full_run_approval.b", "n"),
                ["pmodel run register --run b --sample files:1"],
            ),
        },
        measure={"files_sampled": 1, "files_located": 4, "records_unread": 10},
    )
    assert got == [
        {
            "run_id": "a",
            "key": "sources.full_run_approval.a",
            "next": "pmodel show demo/raw/abcdef123456",
            "sample": "abcdef123456",
            "not_basis": False,
        },
        {
            "run_id": "b",
            "key": "sources.full_run_approval.b",
            "next": "pmodel run register --run b --sample <권장 꼴 — tools/demo/README.md 의 표본 표 참조>",
        },
    ]
    lines = cli._show_lines(SimpleNamespace(target="register"), {"approval_lines": got})
    assert lines == [
        "sources.full_run_approval.a: D2-____@abcdef123456",
        "sources.full_run_approval.b: (표본 없음 — 먼저 pmodel run register --run b --sample <권장 꼴 — tools/demo/README.md 의 표본 표 참조>)",
    ]


@pytest.mark.parametrize(
    ("m", "not_basis"),
    [
        ({"files_sampled": 4, "files_located": 4, "records_unread": 0}, True),
        ({"files_sampled": 4, "files_located": 4, "records_unread": None}, True),
        ({"files_sampled": 4, "files_located": 4, "records_unread": 3}, False),
        ({"files_sampled": 3, "files_located": 4, "records_unread": 0}, False),
        ({}, False),
    ],
)
def test_approval_lines_flags_whole_sample_as_not_a_basis(monkeypatch, tmp_path, m, not_basis):
    d = tmp_path / "x" / "abcdef123456"
    d.mkdir(parents=True)
    got = _al(
        monkeypatch,
        tmp_path,
        ["a"],
        {"a": {"raw": d}},
        {"a": (Problem("human_input_needed", "m", "k", "n"), ["pmodel show x"])},
        measure=m,
    )
    assert got[0]["not_basis"] is not_basis
    lines = cli._show_lines(SimpleNamespace(target="register"), {"approval_lines": got})
    assert (len(lines) == 2 and "승인 근거 안 됨" in lines[1]) is not_basis


def test_approval_lines_empty_when_nothing_waits(monkeypatch, tmp_path):
    assert _al(monkeypatch, tmp_path, [], {}, {}) == []
    assert cli._show_lines(SimpleNamespace(target="register"), {"approval_lines": []}) == [
        "사람 승인을 기다리는 실행이 없습니다."
    ]


# ── 「끝남」 run 을 다시 띄우지 않음(RP2) ─────────────────────────────────────────


def test_already_done_standalone_and_compat(monkeypatch, tmp_path):
    tool = SimpleNamespace(compatible_from=2)
    b = SimpleNamespace(tools={"t": tool}, settings=SimpleNamespace(output_dir=tmp_path))
    plan = SimpleNamespace(
        tool="t",
        stage="s",
        run_id="r",
        run_key="new",
        components={"contract_version": 3, "tool_version": "z", "params": {"a": 1}},
    )
    outs = {"raw": tmp_path / "t" / "raw" / "abc"}
    monkeypatch.setattr(runner, "completed_outputs", lambda *_a, **_k: outs)
    monkeypatch.setattr(executor, "attempt_complete", lambda *_a, **_k: True)
    # 단독 실행 산출물 — attempt 가 하나도 없음
    assert runner._already_done(b, plan, []) == (
        "끝남(도구 단독 실행 — spine 실행 기록 없음)",
        outs,
    )
    monkeypatch.setattr(runner, "completed_outputs", lambda *_a, **_k: None)
    assert runner._already_done(b, plan, []) is None  # 산출물이 없으면 띄움
    monkeypatch.setattr(runner, "completed_outputs", lambda *_a, **_k: outs)
    # 호환 — 옛 판(2)의 완료 attempt, 입력·설정 같음
    old = SimpleNamespace(
        dir=tmp_path,
        plan={
            "run_key": "old",
            "components": {"contract_version": 2, "tool_version": "y", "params": {"a": 1}},
        },
    )
    got = runner._already_done(b, plan, [old])
    assert got is not None and got[0].startswith("끝남(호환 — 계약 판 2") and got[1] == outs
    old.plan["components"]["params"] = {"a": 2}
    assert runner._already_done(b, plan, [old]) is None  # 설정이 다르면 띄움
    old.plan = {"run_key": "new", "components": plan.components}
    assert (
        runner._already_done(b, plan, [old]) is None
    )  # 같은 run_key 는 이 길이 아님(지름길·재실행 규칙 그대로)
    monkeypatch.setattr(executor, "attempt_complete", lambda *_a, **_k: False)
    old.plan = {
        "run_key": "old",
        "components": {"contract_version": 2, "tool_version": "y", "params": {"a": 1}},
    }
    assert runner._already_done(b, plan, [old]) is None  # 완료 아닌 attempt 는 끝남이 아님


# ── 막힌 곳 고침(spine.md §5.21): UX1 사전 점검 사유·UX2 도구가 받는 표본 옵션·UX3 300자 ─────────────


def _fail(tmp_path, stdout: str, *, precheck=True, rec=None):
    log = tmp_path / "stdout.log"
    log.write_text(stdout, encoding="utf-8")
    decl = SimpleNamespace(
        errors={"input_missing": {"class": "input", "recovery": "입력 파일을 놓은 뒤 다시 냅니다."}}
    )
    res = runner.StageResult("s")
    runner._failure(
        SimpleNamespace(run_id="r1"),
        decl,
        {"rc": 2, "state": "finished"},
        rec,
        tmp_path,
        log,
        res,
        "pmodel run s --precheck-only",
        precheck,
    )
    return res


def test_ux1_precheck_failure_reads_last_json_on_tool_stdout(tmp_path):
    import json

    body = {
        "precheck": [{"item": "inputs.exist", "error": "input_missing", "message": "입력 X 없음"}]
    }
    for text in (
        json.dumps(body, ensure_ascii=False) + "\n",
        "진행률 10%\n"
        + json.dumps(body, ensure_ascii=False, indent=2)
        + "\n시작 전 검사 실패 1건\n",
        json.dumps({"precheck": []}) + "\n" + json.dumps(body, ensure_ascii=False) + "\n",
    ):  # 줄 하나·여러 줄 들여쓰기·마지막 것이 이김
        res = _fail(tmp_path, text)
        p = res.problems[0]
        assert (
            p.code == "input_invalid"
            and "r1: input_missing — 입력 X 없음" in p.message
            and p.next == "입력 파일을 놓은 뒤 다시 냅니다."
        )
        assert "inputs.exist" not in p.message  # 항목 이름은 화면 문구에 넣지 않음


def test_ux1_dict_form_and_item_name_only_in_json(tmp_path):
    import json

    text = (
        json.dumps(
            {
                "precheck": {
                    "inputs.globs_resolve": ["glob 'x' 에 맞는 파일이 없다"],
                    "rights.store_allowed": [],
                }
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    res = _fail(tmp_path, text)
    assert (
        len(res.problems) == 1
        and "r1: precheck — glob 'x' 에 맞는 파일이 없다" in res.problems[0].message
    )
    assert "inputs.globs_resolve" not in res.problems[0].message and set(
        res.problems[0].as_dict()
    ) == {"code", "message", "where", "next"}  # 문제 키는 그대로
    log = tmp_path / "stdout.log"
    items = runner._failure(
        SimpleNamespace(run_id="r1"),
        SimpleNamespace(errors={}),
        {"rc": 2, "state": "finished"},
        None,
        tmp_path,
        log,
        runner.StageResult("s"),
        "x",
        True,
    )
    assert items == [
        {"item": "inputs.globs_resolve", "message": "glob 'x' 에 맞는 파일이 없다"}
    ]  # run 행의 failures(--json 에만)


def test_ux1_without_any_json_keeps_the_no_detail_line_and_ignores_unrelated_json(tmp_path):
    for text in ("그냥 글\n", '{"other": 1}\n', "{깨진 json\n"):
        res = _fail(tmp_path, text)
        assert "도구가 자세한 내용을 남기지 않음" in res.problems[0].message
    # 사전 점검이 아닌 실패(본 실행)는 표준 출력을 읽지 않음 — 도구의 status.json 이 정본
    res = _fail(
        tmp_path,
        '{"precheck": [{"error": "input_missing", "message": "입력 X 없음"}]}\n',
        precheck=False,
        rec={"error_type": "input_missing"},
    )
    assert "입력 X 없음" not in res.problems[0].message


def _bundle_with(tools: dict[str, tuple[str, ...]], runs=("r1",)):
    return SimpleNamespace(
        tools={n: SimpleNamespace(parameters=p) for n, p in tools.items()},
        stage=lambda s: {"tool": s, "runs": [{"id": i} for i in runs]},
        config={},
    )


def test_ux2_next_command_uses_only_options_the_tool_accepts(monkeypatch):
    b = _bundle_with(
        {
            "takes_sample": ("sample",),
            "takes_limit": ("limit",),
            "takes_both": ("sample", "limit"),
            "takes_none": ("x",),
        }
    )
    monkeypatch.setattr(runner.rp, "sample_count", lambda *_a: 7)
    both = {"sample": {"files": 2}, "limit": 5}
    assert (
        runner._opt_for(b, "takes_sample", {"limit": 50}) == " --sample files:7"
    )  # limit 을 안 받는 도구에 --limit 을 권하지 않음 → 그 도구의 기본 표본 수
    assert runner._opt_for(b, "takes_limit", {"sample": {"files": 2}}) == " --limit 7"
    assert (
        runner._opt_for(b, "takes_sample", {"sample": {"files": 2, "rows_per_file": 9}})
        == " --sample files:2,rows:9"
    )  # 받으면 그대로
    assert runner._opt_for(b, "takes_both", both) == " --limit 5 --sample files:2"
    assert runner._opt_for(b, "takes_none", both) == ""  # 옵션이 없는 도구는 없음
    assert (
        runner._opt_for(b, "takes_sample", {}) == ""
        and runner._opt_for(b, "takes_sample", {"limit": None}) == ""
    )  # 표본을 안 냈으면 붙이지 않음


def test_ux3_screen_lines_are_clipped_to_300_but_json_is_whole(capsys):
    import argparse
    import json

    long_msg = "가" * 2000
    probs = [Problem("input_invalid", long_msg, "w", "pmodel status")]
    a = argparse.Namespace(json=False, cmd="status", line=["status"], precheck_only=False)
    cli._emit(a, None, probs, [], [])
    out = capsys.readouterr().out
    assert long_msg not in out and ("가" * 280 + " … (전체는 `--json`)") in out
    assert all(
        len(x) <= 300 + len(" … (전체는 `--json`)") + 12 for x in out.splitlines() if "가" in x
    )  # 줄 머리("  무엇이: ") 몫만 더 허용
    assert "pmodel status" in out  # 다음 명령 줄은 자르지 않음
    a.json = True
    cli._emit(a, None, probs, [], [])
    doc = json.loads(capsys.readouterr().out)
    assert doc["problems"][0]["message"] == long_msg  # --json 은 전체


# ── 막힌 곳 고침 (b) ───────────────────────────────────────────────────────────


def test_approval_lines_wired_sample_count_keeps_the_concrete_command(monkeypatch, tmp_path):
    got = _al(
        monkeypatch,
        tmp_path,
        ["b"],
        {},
        {
            "b": (
                Problem("human_input_needed", "m", "k", "n"),
                ["pmodel run register --run b --sample files:50"],
            )
        },
        wired=("b",),
    )
    assert (
        got[0]["next"] == "pmodel run register --run b --sample files:50"
    )  # 표본 수가 설정에서 오면 그대로(고른 목록 행 수 등)


def test_sample_chain_uses_each_consumers_own_sample_option(monkeypatch, tmp_path):
    """① 앞 단계가 --sample 로 낸 표본 뒤 「다음 명령」은 그 소비 단계 도구가 받는 옵션으로(pbench 꼴 = --limit)."""
    tools = {
        "prod": ("sample",),
        "limit_only": ("limit",),
        "sample_only": ("sample",),
        "none": ("x",),
    }
    stages = {
        s: {"tool": s, "runs": [{"id": "r1", "consumes": {"in": "art://prod/out@approved"}}]}
        for s in ("limit_only", "sample_only", "none")
    }
    b = SimpleNamespace(
        tools={n: SimpleNamespace(parameters=p) for n, p in tools.items()},
        recipe={"stages": stages},
        stage=lambda s: stages.get(s, {"tool": s, "runs": [{"id": "r1"}]}),
    )
    monkeypatch.setattr(
        runner,
        "completed_outputs",
        lambda *_a, **_k: {"out": tmp_path / "prod" / "out" / "abcdef123456"},
    )
    monkeypatch.setattr(runner.rp, "sample_count", lambda *_a: 3)
    plan = SimpleNamespace(stage="s0", run_id="r1", tool="prod", outputs={"out": "out"})
    det = SimpleNamespace(attempts=[SimpleNamespace(plan={"sample": {"files": 20}, "limit": None})])
    monkeypatch.setattr(runner, "_kin", lambda *_a: det.attempts)
    got = runner._sample_chain(b, plan, det, runner.StageResult("s0"))
    assert got == [
        "pmodel run limit_only --limit 3",
        "pmodel run sample_only --sample files:20",
        "pmodel run none",
    ]


def test_human_class_failure_puts_the_approval_slot_first_and_does_not_repeat_the_command(
    tmp_path, capsys
):
    log = tmp_path / "stdout.log"
    log.write_text("", encoding="utf-8")
    decl = SimpleNamespace(
        errors={"full_run_not_approved": {"class": "human", "recovery": "긴 회복 문구 " * 80}}
    )
    res = runner.StageResult("register")
    rec = {
        "error_type": "full_run_not_approved",
        "failures": [{"error": "full_run_not_approved", "message": "승인 값이 비었음"}],
    }
    runner._failure(
        SimpleNamespace(run_id="r1", stage="register"),
        decl,
        {"rc": 2, "state": "finished"},
        rec,
        tmp_path,
        log,
        res,
        "pmodel run register --run r1",
        False,
        akey="sources.full_run_approval.r1",
    )
    p = res.problems[0]
    assert p.code == "human_input_needed" and p.message.startswith(
        "r1: 승인 값은 config.local.yaml 의 sources.full_run_approval.r1 에 적습니다 — full_run_not_approved"
    )
    assert res.next == ["pmodel show --approval-lines register"]  # 같은 명령을 되풀이하지 않음
    # 사람 몫이 아닌 실패(입력 문제)는 기존대로 — 앞에 안 붙고 고친 뒤 같은 명령
    decl2 = SimpleNamespace(errors={"input_missing": {"class": "input", "recovery": "r"}})
    res2 = runner.StageResult("register")
    runner._failure(
        SimpleNamespace(run_id="r1", stage="register"),
        decl2,
        {"rc": 2, "state": "finished"},
        {"error_type": "input_missing", "failures": [{"error": "input_missing", "message": "m"}]},
        tmp_path,
        log,
        res2,
        "pmodel run register --run r1",
        False,
        akey="k",
    )
    assert res2.problems[0].message == "r1: input_missing — m" and res2.next == [
        "pmodel run register --run r1"
    ]
    # 그 자리는 300자 자르기에 안 잘림(줄 맨 앞)
    import argparse

    cli._emit(
        argparse.Namespace(json=False, cmd="status", line=["status"], precheck_only=False),
        None,
        res.problems,
        [],
        [],
    )
    assert (
        "config.local.yaml 의 sources.full_run_approval.r1" in capsys.readouterr().out
    )  # 긴 회복 문구가 잘려도 이 자리는 보임


def test_repository_recipe_wires_pilot_counts_from_config():
    """② 파일럿 표본 수는 레시피의 sample_from_config(설정 값)에서 — spine 에 원천 값을 박지 않음."""
    rd = Path(__file__).resolve().parents[3] / "recipes" / "police"
    if not (rd / "recipe.yaml").is_file():
        pytest.skip("저장소 밖 사본")
    rec = yaml.safe_load((rd / "recipe.yaml").read_text(encoding="utf-8"))["stages"]
    wired = {
        (st, r["id"]): r["sample_from_config"]
        for st, sd in rec.items()
        for r in sd.get("runs") or []
        if r.get("sample_from_config")
    }
    cfg = R.read_base_config(rd)
    assert (
        wired[("pilot_pdf", "kci")] == "convert.pdf_pilot.kci"
        and wired[("pilot_pdf", "police_manual")] == "convert.pdf_pilot.manual"
    )
    assert wired[("convert", "admrul")] == "convert.hwp_pilot.strata"
    assert all(R.cfg_get(cfg, k) for k in wired.values())
