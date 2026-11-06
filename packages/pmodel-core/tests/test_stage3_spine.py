# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험 안에서 늦게 import
"""단계 3 구현 1회차 spine 몫 단위 시험 — ⑫ each_model(설계 §5.0.5 ⑫·ckpt.md §13.1) · ⑬ 고정 게이트 목록과 같음 조건 하나(⑬) ·
명령별 network 선언(D2-0391 ④) · 새 타입 사전 항목(D2-0383 ②). 수용 시험(CK·VD)은 test-engineer. 합성 입력만 — 저장소 output 을 읽지 않음."""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pmodel_core import config, eachmodel, recipe, runner, spec
from pmodel_core import decisions as D
from pmodel_core import gates as G
from pmodel_core import sealed as S
from test_gates_impl import BASE, CFG, TOOLS, toml_of
from test_sealed_impl import SUITE

# ═══════════════════════════ ⑫ each_model — 펼치기(순수 함수) ═══════════════════════════

REG = {"qwen3.5-x": {"repo": "a/b"}, "m-two": {"repo": "c/d"}, "m-three": {"repo": "e/f"}}
CFG_M = {
    "base_model": {"primary": "m-two", "candidates": ["qwen3.5-x", "m-two"], "models": REG},
    "baseline": {"matrix": ["m-two", "m-three"]},
}


def _doc(*stages):
    return {"stages": dict(stages)}


def _fetch(**over):
    run = {
        "id": "c",
        "each_model": {"list": "base_model.candidates", "use": "candidate"},
        "enabled_by": "x.on",
        "outputs": {"receipt": "model-receipt"},
    }
    return ("fetch_models", {"tool": "ckpt", "command": "fetch", "runs": [{**run, **over}]})


def _imp(**over):
    run = {
        "id": "c",
        "each_model": {"list": "base_model.candidates", "use": "candidate"},
        "consumes": {"receipt": "art://ckpt/model-receipt@approved"},
        "outputs": {"checkpoint": "model-ckpt"},
    }
    return ("model_import", {"tool": "ckpt", "command": "import", "runs": [{**run, **over}]})


def _problems(doc, cfg=CFG_M):
    return [p.message for p in eachmodel.expand(doc, cfg, "recipe.yaml")[1]]


def test_no_each_model_returns_the_same_document():
    doc = _doc(("s", {"tool": "t", "command": "c", "runs": [{"id": "r", "outputs": {"a": "b"}}]}))
    out, probs = eachmodel.expand(doc, CFG_M, "w")
    assert (
        out is doc and probs == []
    )  # 기존 정적 run 은 한 글자도 안 바뀜 — run_key·base_key 불변의 근거


def test_expand_names_ids_outputs_and_marker():
    out, probs = eachmodel.expand(_doc(_fetch()), CFG_M, "w")
    runs = out["stages"]["fetch_models"]["runs"]
    assert probs == [] and [r["id"] for r in runs] == ["qwen3-5-x", "m-two"]  # 이름의 `.` → `-`
    assert [r["outputs"] for r in runs] == [
        {"receipt": "model-receipt.qwen3-5-x"},
        {"receipt": "model-receipt.m-two"},
    ]
    assert runs[0][eachmodel.MODEL] == {
        "name": "qwen3.5-x",
        "use": "candidate",
        "list": "base_model.candidates",
    }
    assert all("each_model" not in r and r["enabled_by"] == "x.on" for r in runs)


def test_expand_does_not_mutate_input_and_is_deterministic():
    doc = _doc(_fetch())
    before = copy.deepcopy(doc)
    a, b = eachmodel.expand(doc, CFG_M, "w"), eachmodel.expand(doc, CFG_M, "w")
    assert doc == before and a == b


def test_downstream_reads_same_name_variant():
    out, probs = eachmodel.expand(_doc(_fetch(), _imp()), CFG_M, "w")
    runs = out["stages"]["model_import"]["runs"]
    assert probs == [] and runs[0]["consumes"] == {
        "receipt": "art://ckpt/model-receipt.qwen3-5-x@approved"
    }
    assert runs[1]["consumes"] == {"receipt": "art://ckpt/model-receipt.m-two@approved"}


def test_params_from_art_ref_is_rewritten_inside_expression():
    imp = _imp(
        consumes={}, params_from_art={"tok": "${art:art://ckpt/model-receipt@approved,measures.n}"}
    )
    out, probs = eachmodel.expand(_doc(_fetch(), imp), CFG_M, "w")
    assert probs == [] and out["stages"]["model_import"]["runs"][1]["params_from_art"] == {
        "tok": "${art:art://ckpt/model-receipt.m-two@approved,measures.n}"
    }


def test_upstream_must_expand_the_same_name():
    up = _fetch(
        each_model={"list": "baseline.matrix", "use": "baseline"}
    )  # m-two·m-three — qwen3.5-x 는 없음
    assert any("qwen3-5-x" in m and "펼치지 않음" in m for m in _problems(_doc(up, _imp())))


def test_static_run_cannot_point_at_expanded_name_without_variant():
    st = (
        "report",
        {
            "tool": "t",
            "command": "c",
            "runs": [{"id": "r", "consumes": {"x": "art://ckpt/model-ckpt@approved"}}],
        },
    )
    assert any("갈래" in m and "model-ckpt" in m for m in _problems(_doc(_fetch(), _imp(), st)))
    ok = (
        "report",
        {
            "tool": "t",
            "command": "c",
            "runs": [{"id": "r", "consumes": {"x": "art://ckpt/model-ckpt.m-two@approved"}}],
        },
    )
    assert _problems(_doc(_fetch(), _imp(), ok)) == []


def test_unknown_registry_name_is_an_error_with_hint():
    cfg = {**CFG_M, "base_model": {**CFG_M["base_model"], "candidates": ["m-twp"]}}
    msgs = _problems(_doc(_fetch()), cfg)
    assert (
        len(msgs) == 1
        and "m-twp" in msgs[0]
        and "'m-two' 인가" in msgs[0]
        and "base_model.models" in msgs[0]
    )


def test_variant_collision_is_an_error():
    cfg = {"base_model": {"candidates": ["a.b", "a-b"], "models": {"a.b": {}, "a-b": {}}}}
    msgs = _problems(_doc(_fetch()), cfg)
    assert len(msgs) == 1 and "a.b" in msgs[0] and "a-b" in msgs[0] and "겹치지 않게" in msgs[0]


def test_bad_variant_chars_rejected():
    cfg = {"base_model": {"candidates": ["Bad_Name"], "models": {"Bad_Name": {}}}}
    assert any("규칙" in m and "Bad_Name" in m for m in _problems(_doc(_fetch()), cfg))


@pytest.mark.parametrize("value", [3, {"a": 1}, ["m-two", "m-two"], ["m-two", 5]])
def test_list_value_shape_rejected(value):
    cfg = {**CFG_M, "base_model": {**CFG_M["base_model"], "candidates": value}}
    assert any("등록부 이름의 목록" in m for m in _problems(_doc(_fetch()), cfg))


def test_list_key_missing_in_config_is_an_error_but_null_is_a_known_gap():
    assert any(
        "config.yaml 에 없는 키" in m
        for m in _problems(_doc(_fetch(each_model={"list": "base_model.nope", "use": "candidate"})))
    )
    cfg = {**CFG_M, "base_model": {**CFG_M["base_model"], "candidates": None}}
    out, probs = eachmodel.expand(_doc(_fetch()), cfg, "w")
    runs = out["stages"]["fetch_models"]["runs"]
    assert (
        probs == []
        and len(runs) == 1
        and runs[0]["id"] == "c"
        and "미정" in runs[0][eachmodel.EMPTY]
        and eachmodel.MODEL not in runs[0]
    )


def test_indirect_single_name_primary():
    out, probs = eachmodel.expand(
        _doc(_fetch(each_model={"list": "base_model.primary", "use": "primary"})), CFG_M, "w"
    )
    runs = out["stages"]["fetch_models"]["runs"]
    assert (
        probs == []
        and [r["id"] for r in runs] == ["m-two"]
        and runs[0][eachmodel.MODEL]["use"] == "primary"
    )
    cfg = {**CFG_M, "base_model": {**CFG_M["base_model"], "primary": None}}  # 미정 = 막지 않음
    out, probs = eachmodel.expand(
        _doc(_fetch(each_model={"list": "base_model.primary", "use": "primary"})), cfg, "w"
    )
    assert probs == [] and eachmodel.EMPTY in out["stages"]["fetch_models"]["runs"][0]


def test_same_name_in_two_lists_is_one_run_and_candidate_wins():
    a = _fetch(id="b", each_model={"list": "baseline.matrix", "use": "baseline"})
    st = _fetch()[1]
    st["runs"] = a[1]["runs"] + st["runs"]  # 기준점 먼저, 후보 나중
    out, probs = eachmodel.expand(_doc(("fetch_models", st)), CFG_M, "w")
    runs = out["stages"]["fetch_models"]["runs"]
    assert probs == [] and [r["id"] for r in runs] == ["m-two", "m-three", "qwen3-5-x"]
    assert [r[eachmodel.MODEL]["use"] for r in runs] == [
        "candidate",
        "baseline",
        "candidate",
    ]  # m-two 는 두 목록에 있음 → 후보가 이김


def test_same_name_with_different_wiring_is_an_error():
    st = _fetch()[1]
    st["runs"].append(
        {
            **st["runs"][0],
            "id": "b",
            "each_model": {"list": "baseline.matrix", "use": "baseline"},
            "enabled_by": "y.on",
        }
    )
    assert any("서로 다른 배선" in m for m in _problems(_doc(("fetch_models", st))))


@pytest.mark.parametrize(
    "e",
    [
        {"list": "base_model.candidates"},
        {"list": "base_model.candidates", "use": "x"},
        {"list": 3, "use": "candidate"},
        {"list": "a", "use": "candidate", "extra": 1},
        "base_model.candidates",
    ],
)
def test_each_model_shape_rejected(e):
    assert any("each_model 는 {list:" in m for m in _problems(_doc(_fetch(each_model=e))))


def test_internal_keys_and_params_from_config_model_rejected():
    assert any("내부 키" in m for m in _problems(_doc(_fetch(_model={"name": "x"}))))
    assert any(
        "내부 키" in m
        for m in _problems(
            _doc(("s", {"tool": "t", "command": "c", "runs": [{"id": "r", "_empty": "x"}]}))
        )
    )
    assert any(
        "params_from_config.model" in m
        for m in _problems(_doc(_fetch(params_from_config={"model": "a.b"})))
    )
    assert any(
        "갈래 없이" in m for m in _problems(_doc(_fetch(outputs={"receipt": "model-receipt.v1"})))
    )


def test_model_param_adds_name_use_and_origin_even_with_dots_in_name():
    mm = {"name": "qwen3.5-x", "use": "candidate", "list": "base_model.candidates"}
    val, src = eachmodel.model_param(
        CFG_M, {"base_model.models.qwen3.5-x.repo": "config_local"}, mm
    )
    assert val == {"repo": "a/b", "name": "qwen3.5-x", "use": "candidate"} and src == "config_local"
    assert CFG_M["base_model"]["models"]["qwen3.5-x"] == {"repo": "a/b"}  # 등록부 원본은 그대로
    assert eachmodel.model_param(CFG_M, {}, mm)[1] == "config"
    bad = {**CFG_M, "base_model": {**CFG_M["base_model"], "models": {"m": {"name": "x"}}}}
    with pytest.raises(ValueError, match="겹침"):
        eachmodel.model_param(bad, {}, {"name": "m", "use": "candidate"})


def test_model_origin_is_exact_not_prefix_when_names_nest():
    """감사 S4 — 이름 `m` 과 `m.one` 이 같이 있을 때 `m.one` 만 덮어도 `m` 의 출처는 그대로 config(문자열 접두 비교 금지)."""
    reg = {"m": {"repo": "a/b"}, "m.one": {"repo": "c/d"}}
    cfg = {"base_model": {"models": reg}}
    origin = {"base_model.models.m.repo": "config", "base_model.models.m.one.repo": "config_local"}
    assert eachmodel.model_param(cfg, origin, {"name": "m", "use": "candidate"})[1] == "config"
    assert (
        eachmodel.model_param(cfg, origin, {"name": "m.one", "use": "candidate"})[1]
        == "config_local"
    )


def test_leaf_values_carry_value_and_path_with_dotted_names():
    cfg = {"a": {"m.one": {"rev": "x", "n": [1, 2]}, "e": {}}, "b": 1}
    assert config.leaf_values(cfg, "") == {
        "a.m.one.rev": "x",
        "a.m.one.n": [1, 2],
        "a.e": {},
        "b": 1,
    }


# ═══════════════════════════ ⑫ 로더 종단(합성 저장소) ═══════════════════════════

smoke = pytest.importorskip("pmodel_testing.smoke")


def _repo(
    tmp_path: Path,
    *,
    fan: bool = True,
    models: dict | None = None,
    candidates=("m.one", "m-two"),
    name: str = "repo",
) -> Path:
    root = smoke.make_repo(tmp_path, name=name)
    rd = smoke.recipe_dir(root)
    t = root / "tools/stub-a/tool.toml"  # 이 tmp 사본에만: 도구가 `model` 파라미터를 받는다고 선언
    t.write_text(
        t.read_text(encoding="utf-8").replace(
            "limit = {",
            'model = { type = "object", required = false, doc = "등록부 항목" }\nlimit = {',
            1,
        ),
        encoding="utf-8",
    )
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    cfg["base_model"] = {
        "primary": "m.one",
        "candidates": list(candidates),
        "models": models
        or {
            "m.one": {"repo": "a/b", "revision": None, "kind": "base"},
            "m-two": {"repo": "c/d", "revision": None, "kind": "base"},
        },
    }
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    if fan:
        rec = yaml.safe_load((rd / "recipe.yaml").read_text(encoding="utf-8"))
        rec["stages"]["fan"] = {
            "tool": "stub-a",
            "command": "make",
            "runs": [
                {
                    "id": "m",
                    "each_model": {"list": "base_model.candidates", "use": "candidate"},
                    "enabled_by": "sources.use.tiny",
                    "source_entry": "tiny",
                    "params_from_config": {
                        "score": "stub.score",
                        "score_ci": "stub.score_ci",
                        "access_tier": "stub.tiers.easy",
                    },
                    "outputs": {"items": "items-model"},
                }
            ],
        }
        (rd / "recipe.yaml").write_text(
            yaml.safe_dump(rec, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    return root


def _bundle(root: Path):
    return recipe.load_bundle(config.load_settings(root))


def _plans(b, stage: str):
    return {
        p.run_id: p
        for p in recipe.plan_stage(
            b, stage, sample=None, limit=None, run_ids=None, accept_risk=None
        )
    }


def _static_keys(b) -> dict:
    return {
        (s, p.run_id): (p.run_key, p.base_key)
        for s in ("make",)
        for p in recipe.plan_stage(b, s, sample=None, limit=None, run_ids=None, accept_risk=None)
    }


def test_loader_expands_and_plan_carries_model_declaration(tmp_path):
    b = _bundle(_repo(tmp_path))
    assert [r["id"] for r in b.recipe["stages"]["fan"]["runs"]] == ["m-one", "m-two"]
    plans = _plans(b, "fan")
    p = plans["m-one"]
    assert p.outputs == {"items": "items-model.m-one"} and p.origin["model"] == "config"
    assert p.params["model"] == {
        "repo": "a/b",
        "revision": None,
        "kind": "base",
        "name": "m.one",
        "use": "candidate",
    }


def test_run_key_reflects_declaration_and_only_that_runs(tmp_path):
    a = _plans(_bundle(_repo(tmp_path, name="a")), "fan")
    models = {
        "m.one": {"repo": "a/b", "revision": "0" * 40, "kind": "base"},
        "m-two": {"repo": "c/d", "revision": None, "kind": "base"},
    }
    b = _plans(_bundle(_repo(tmp_path, name="b", models=models)), "fan")
    assert (
        a["m-one"].run_key != b["m-one"].run_key and a["m-one"].base_key != b["m-one"].base_key
    )  # 선언이 바뀐 run
    assert a["m-two"].run_key == b["m-two"].run_key  # 다른 모델의 run 은 그대로


def test_adding_a_candidate_leaves_existing_runs_alone(tmp_path):
    models = {
        "m.one": {"repo": "a/b", "revision": None, "kind": "base"},
        "m-two": {"repo": "c/d", "revision": None, "kind": "base"},
        "m-new": {"repo": "g/h", "revision": None, "kind": "base"},
    }
    a = _plans(_bundle(_repo(tmp_path, name="a")), "fan")
    b = _plans(
        _bundle(_repo(tmp_path, name="b", models=models, candidates=("m.one", "m-two", "m-new"))),
        "fan",
    )
    assert set(b) == {"m-one", "m-two", "m-new"} and all(
        a[k].run_key == b[k].run_key for k in a
    )  # 후보 하나 더해도 앞 후보는 다시 복사하지 않음(ckpt.md §13.1 버린 길)


def test_static_runs_keep_run_key_and_base_key(tmp_path):
    """each_model 단계가 레시피에 더해져도(그리고 등록부가 config 에 생겨도) 기존 정적 run 의 키는 그대로."""
    plain = smoke.make_repo(tmp_path, name="plain")
    with_fan = _repo(tmp_path, name="withfan")
    assert _static_keys(_bundle(plain)) == _static_keys(_bundle(with_fan)) and _static_keys(
        _bundle(plain)
    )


def test_loader_errors_are_load_time(tmp_path):
    with pytest.raises(recipe.RecipeError) as e:
        _bundle(_repo(tmp_path, name="x", candidates=("m.one", "nope")))
    assert e.value.problems[0].code == "recipe_invalid" and "nope" in e.value.problems[0].message
    root = _repo(tmp_path, name="y")
    t = root / "tools/stub-a/tool.toml"
    t.write_text(
        t.read_text(encoding="utf-8").replace(
            'model = { type = "object", required = false, doc = "등록부 항목" }\n', ""
        ),
        encoding="utf-8",
    )
    with pytest.raises(recipe.RecipeError, match="parameters"):
        recipe.plan_stage(
            _bundle(root), "fan", sample=None, limit=None, run_ids=None, accept_risk=None
        )


def test_empty_list_stage_is_skipped_not_blocked(tmp_path):
    b = _bundle(_repo(tmp_path, candidates=()))
    plans = recipe.plan_stage(b, "fan", sample=None, limit=None, run_ids=None, accept_risk=None)
    assert (
        len(plans) == 1
        and plans[0].skipped
        and "미정" in plans[0].skipped
        and plans[0].run_key == ""
    )


def test_config_local_changes_origin_of_model(tmp_path):
    root = _repo(tmp_path)
    (smoke.recipe_dir(root) / "config.local.yaml").write_text(
        "base_model:\n  models:\n    m-two:\n      revision: '" + "1" * 40 + "'\n", encoding="utf-8"
    )
    plans = _plans(_bundle(root), "fan")
    assert (
        plans["m-two"].origin["model"] == "config_local"
        and plans["m-one"].origin["model"] == "config"
    )
    assert plans["m-two"].params["model"]["revision"] == "1" * 40


def test_params_from_config_origin_is_exact_leaf_not_prefix(tmp_path):
    """감사 S4 — `stub.score` 의 출처는 점 든 형제 키 `stub.score.x`(표시 경로가 접두로 겹침)를 local 이 덮어도 config 그대로."""
    root = _repo(tmp_path)
    cfg_path = smoke.recipe_dir(root) / "config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg["stub"]["score.x"] = 1
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    plans = _plans(_bundle(root), "fan")
    assert plans["m-two"].origin["score"] == "config"
    (smoke.recipe_dir(root) / "config.local.yaml").write_text(
        "stub:\n  score.x: 2\n", encoding="utf-8"
    )
    plans = _plans(_bundle(root), "fan")
    assert plans["m-two"].origin["score"] == "config"  # 접두 비교였다면 config_local


def test_show_config_lists_local_override_of_registry_name_with_dot(tmp_path):
    """감사 S4 — 등록부 이름에 `.` 가 있어도(m.one) `pmodel show config` 가 config.local 로 덮은 잎을 값과 함께 보여 준다."""
    root = _repo(tmp_path)
    (smoke.recipe_dir(root) / "config.local.yaml").write_text(
        "base_model:\n  models:\n    m.one:\n      revision: '" + "2" * 40 + "'\n", encoding="utf-8"
    )
    r = smoke.pmodel(root, "show", "config", "--json")
    assert r.rc == 0, str(r)
    assert r.doc["result"]["config_local"] == {"base_model.models.m.one.revision": "2" * 40}


# ═══════════════════════════ 명령별 network ═══════════════════════════


def _tool(tmp_path: Path, extra: str, commands='["fetch", "import"]'):
    p = tmp_path / "tool.toml"
    p.write_text(f'[tool]\nname = "t"\ncommands = {commands}\n{extra}', encoding="utf-8")
    return spec.load_tool(p)


def test_network_declaration_parsed_and_default_closed(tmp_path):
    d = _tool(tmp_path, "\n[commands.fetch]\nnetwork = true\n[commands.import]\nnetwork = false\n")
    assert d.problems == () and d.network_commands == ("fetch",)
    assert (
        d.uses_network("fetch")
        and not d.uses_network("import")
        and not d.uses_network("gate")
        and not d.uses_network(None)
    )
    none = _tool(tmp_path, "")
    assert (
        none.network_commands == ()
        and not none.uses_network("fetch")
        and not none.uses_network("import")
    )  # 선언 없음 = 오프라인(열린 쪽이 기본이 아님)


@pytest.mark.parametrize(
    ("extra", "needle"),
    [
        ("\n[commands.nope]\nnetwork = true\n", "nope"),
        ("\n[commands.fetch]\nnetwork = 1\n", "true | false"),
        ('\n[commands.fetch]\nnetwork = "yes"\n', "true | false"),
        ("\n[commands.fetch]\nnetwork = true\nextra = 1\n", "하나만"),
        ("\n[commands.fetch]\n", "하나만"),
    ],
)
def test_network_declaration_shape_errors(tmp_path, extra, needle):
    d = _tool(tmp_path, extra)
    assert any(needle in m for m in d.problems) and d.network_commands == ()


def test_network_declaration_not_a_table(tmp_path):
    p = tmp_path / "tool.toml"
    p.write_text('commands = ["x"]\n[tool]\nname = "t"\ncommands = ["fetch"]\n', encoding="utf-8")
    assert any("[commands] 는" in m for m in spec.load_tool(p).problems)


def _env(
    stage: str,
    command: str,
    *,
    network_stages=("fetch_models",),
    declared=("fetch",),
    offline=True,
    tool_known=True,
):
    decl = SimpleNamespace(uses_network=lambda c: c in declared)
    b = SimpleNamespace(
        config={"compute": {"offline": offline, "network_stages": list(network_stages)}},
        tools={"ckpt": decl} if tool_known else {},
        root=Path("/r"),
        settings=SimpleNamespace(output_dir=Path("/o"), corpus_dir=Path("/c"), work_dir=Path("/w")),
    )
    return runner._env(b, SimpleNamespace(stage=stage, tool="ckpt", command=command), None)


def test_offline_env_dropped_only_for_declared_command_in_network_stage():
    off = {k for k in config.OFFLINE_ENV}
    assert not (off & set(_env("fetch_models", "fetch")))  # 단계 + 선언 → 네트워크 허용
    assert off <= set(_env("fetch_models", "import"))  # 같은 단계라도 선언 없는 명령은 오프라인
    assert off <= set(_env("model_import", "fetch"))  # 선언돼도 네트워크 단계가 아니면 오프라인
    assert off <= set(_env("fetch_models", "fetch", network_stages=()))
    assert off <= set(
        _env("fetch_models", "fetch", tool_known=False)
    )  # 레시피에 없는 도구(개발용 실행)는 오프라인
    assert not (
        off & set(_env("fetch_models", "fetch", offline=False))
    )  # compute.offline = false 면 주입 자체가 없음(지금 규칙 그대로)


# ═══════════════════════════ ⑬ 고정 게이트 목록 · 같음 조건 하나 ═══════════════════════════

TWO = {
    "pilot.acc": {**BASE, "stage": "pilot"},
    "pilot.lo": {
        **BASE,
        "stage": "pilot",
        "measure": "stub-a.lo",
        "op": "<=",
        "threshold_ref": "q.min",
    },
}
REC = {"stages": {"pilot": {"tool": "stub-a"}}}


def _gs(tmp_path: Path, gates: dict, name="g.toml") -> G.GateSet:
    p = tmp_path / name
    p.write_text(toml_of(gates), encoding="utf-8")
    return G.load_gates(p, config=CFG, recipe=REC, tools=TOOLS)


def _freeze(tmp_path: Path, rd: Path, *, one_decision: bool):
    """게이트 둘을 고정하고(결정 하나가 둘을 덮거나, 게이트마다 따로) → (고정한 GateSet, 사전 등록 번호 후보들)."""
    un = _gs(tmp_path, TWO, "un.toml")
    ver = {gid: G.current_version(g, CFG) for gid, g in un.gates.items()}
    if one_decision:
        ids = {
            D.record(
                rd,
                kind="gate_change",
                decision="고정",
                evidence="사전 등록",
                approved_by="p",
                refs={"gates": ver},
            ).id
        }
        fd = dict.fromkeys(ver, next(iter(ids)))
    else:
        fd = {
            gid: D.record(
                rd,
                kind="gate_change",
                decision=f"고정 {gid}",
                evidence="e",
                approved_by="p",
                refs={"gate_id": gid, "gate_version": v},
            ).id
            for gid, v in ver.items()
        }
    fz = _gs(
        tmp_path,
        {
            gid: {**s, "frozen": True, "frozen_version": ver[gid], "frozen_decision": fd[gid]}
            for gid, s in TWO.items()
        },
        "fz.toml",
    )
    return fz, fd


def _issue_kw(tmp_path: Path, rd: Path, fz: G.GateSet, pre: str):
    out, run_dir = tmp_path / "out", tmp_path / "out/_runs/pilot/gate"
    run_dir.mkdir(parents=True, exist_ok=True)
    op = D.record(
        rd,
        kind="open_sealed",
        decision="연다",
        evidence="e",
        approved_by="p",
        refs={
            "tier": "gate_once",
            "stage": "pilot",
            "eval_suites": [SUITE],
            "preregistration": pre,
        },
    )
    return out, {
        "tier": "gate_once",
        "suite_content_ids": [SUITE],
        "decision_id": op.id,
        "stage": "pilot",
        "run_key": "k1",
        "opens_sealed": "gate_once",
        "gates": fz,
        "config": CFG,
        "run_dir": run_dir,
    }


def test_gate_change_list_form_validated(tmp_path):
    ok = D.record(
        tmp_path,
        kind="gate_change",
        decision="d",
        evidence="e",
        approved_by="p",
        refs={"gates": {"a.x": "sha256:1", "a.y": "sha256:2"}},
    )
    assert D.load(tmp_path) == [ok]
    for refs in (
        {"gates": {}},
        {"gates": ["a.x"]},
        {"gates": {"a.x": 5}},
        {"gates": {"a.x": "v"}, "gate_id": "a.x"},
        {"gates": {"a.x": "v"}, "gate_version": "v"},
    ):
        with pytest.raises(D.DecisionError):
            D.record(
                tmp_path / "other",
                kind="gate_change",
                decision="d",
                evidence="e",
                approved_by="p",
                refs=refs,
            )
    with pytest.raises(D.DecisionError, match="gate_id"):
        D.record(
            tmp_path / "third",
            kind="gate_change",
            decision="d",
            evidence="e",
            approved_by="p",
            refs={"gate_version": "v"},
        )  # 옛 꼴은 그대로 엄격


def test_covers_both_forms():
    one = SimpleNamespace(kind="gate_change", refs={"gate_id": "a.x", "gate_version": "v1"})
    many = SimpleNamespace(kind="gate_change", refs={"gates": {"a.x": "v1", "a.y": "v2"}})
    assert (
        G.covers(one, "a.x", "v1")
        and not G.covers(one, "a.x", "v2")
        and not G.covers(one, "a.y", "v1")
    )
    assert (
        G.covers(many, "a.y", "v2")
        and not G.covers(many, "a.y", "v1")
        and not G.covers(many, "a.z", "v1")
    )
    assert not G.covers(SimpleNamespace(kind="approve", refs=many.refs), "a.y", "v2")


def test_two_frozen_gates_open_with_one_list_decision(tmp_path):
    rd = tmp_path / "recipe"
    fz, fd = _freeze(tmp_path, rd, one_decision=True)
    pre = fd["pilot.acc"]
    assert (
        G.frozen_problems(fz, config=CFG, decisions=D.load(rd)) == []
    )  # 목록 결정이 두 게이트를 모두 덮음
    fixed = G.opening_gates(fz, "pilot", CFG)
    assert [g.id for g in fixed] == ["pilot.acc", "pilot.lo"] and G.opening_ok(
        pre, fixed, D.load(rd), CFG
    )
    out, kw = _issue_kw(tmp_path, rd, fz, pre)
    assert S.issue(out, rd, **kw)  # 토큰이 나옴 — 전에는 게이트가 둘이면 어떤 번호로도 열 수 없었음


def test_two_frozen_gates_with_separate_decisions_cannot_open(tmp_path):
    """옛 결함의 재현: 게이트마다 따로 고정한 결정 둘 — 사전 등록 번호가 하나일 수 없으므로 어느 번호로도 열리지 않는다(둘 다 거부)."""
    rd = tmp_path / "recipe"
    fz, fd = _freeze(tmp_path, rd, one_decision=False)
    fixed = G.opening_gates(fz, "pilot", CFG)
    for pre in fd.values():
        assert not G.opening_ok(pre, fixed, D.load(rd), CFG)
        out, kw = _issue_kw(tmp_path, rd, fz, pre)
        with pytest.raises(S.SealedRefused) as e:
            S.issue(out, rd, **kw)
        assert [p.code for p in e.value.problems] == ["decision_invalid"]


def test_opening_ok_conditions():
    def mk(i, kind="gate_change", **refs):
        return SimpleNamespace(id=i, kind=kind, refs=refs)

    def g(gid, fd, fv="v"):
        return SimpleNamespace(id=gid, spec={"frozen_decision": fd, "frozen_version": fv})

    ds = [
        mk("R-1", gates={"a": "v", "b": "v"}),
        mk("R-2", gate_id="a", gate_version="v"),
        mk("R-3", "approve", content_id="c"),
    ]
    assert G.opening_ok("R-1", [g("a", "R-1"), g("b", "R-1")], ds, {})
    assert not G.opening_ok("R-1", [], ds, {})  # 고정 게이트 없음
    assert not G.opening_ok(None, [g("a", "R-1")], ds, {})  # 번호 없음
    assert not G.opening_ok("R-9", [g("a", "R-9")], ds, {})  # 장부에 없음
    assert not G.opening_ok("R-3", [g("a", "R-3")], ds, {})  # gate_change 가 아님
    assert not G.opening_ok("R-1", [g("a", "R-1"), g("b", "R-2")], ds, {})  # 게이트마다 번호가 다름
    assert not G.opening_ok(
        "R-1", [g("a", "R-1"), g("b", "R-1", "v9")], ds, {}
    )  # 결정이 그 판을 덮지 않음
    assert not G.opening_ok(
        "R-2", [g("a", "R-2"), g("b", "R-2")], ds, {}
    )  # 결정 하나가 게이트 하나만 덮음


def _bundle_for_decide(tmp_path: Path, fz: G.GateSet, rd: Path):
    return SimpleNamespace(
        gates=fz, config=CFG, recipe_dir=rd, settings=SimpleNamespace(output_dir=tmp_path / "out")
    )


def test_decide_and_issue_share_one_condition(tmp_path, monkeypatch):
    """같은 장부·같은 게이트에서 decide 가 받는 번호 = issue 가 여는 번호(전에는 decide 는 둘 중 아무 번호나 받음)."""
    rd = tmp_path / "recipe"
    fz, fd = _freeze(tmp_path, rd, one_decision=False)  # 따로 고정 — 어느 번호도 안 됨
    bundle = _bundle_for_decide(tmp_path, fz, rd)
    item = runner.DecideItem(
        "sealed-1",
        "sealed",
        "pilot",
        "gate",
        "봉인 시험을 열 결정 없음",
        ("open",),
        {"tier": "gate_once", "stage": "pilot", "eval_suites": [SUITE]},
    )
    monkeypatch.setattr(runner, "pending_decisions", lambda *_a, **_k: [item])
    kw = {"evidence": "e", "approved_by": "p"}
    for pre in fd.values():
        with pytest.raises(recipe.RecipeError) as e:
            runner.apply_decision(bundle, "sealed-1", "open", preregistration=pre, **kw)
        assert e.value.problems[0].code == "decision_invalid"
    assert not [d for d in D.load(rd) if d.kind == "open_sealed"]
    (tmp_path / "t2").mkdir()
    rd2 = tmp_path / "recipe2"
    fz2, fd2 = _freeze(
        tmp_path / "t2", rd2, one_decision=True
    )  # 결정 하나가 두 게이트를 덮음 — 이제 받음
    d = runner.apply_decision(
        _bundle_for_decide(tmp_path, fz2, rd2),
        "sealed-1",
        "open",
        preregistration=fd2["pilot.acc"],
        **kw,
    )
    assert d.kind == "open_sealed" and d.refs["preregistration"] == fd2["pilot.acc"]


def test_frozen_item_decision_covers_whole_stage_group(tmp_path, monkeypatch):
    """decide 가 고정 기준 변경을 받을 때: 같은 단계 고정 게이트가 여럿이면 결정 하나가 모두를 덮고(목록 꼴), 하나뿐이면 옛 꼴 그대로."""
    un = _gs(tmp_path, TWO, "un.toml")
    fz = _gs(
        tmp_path,
        {
            gid: {
                **s,
                "frozen": True,
                "frozen_version": "sha256:" + "0" * 64,
                "frozen_decision": "R-00000000",
            }
            for gid, s in TWO.items()
        },
        "fz.toml",
    )
    rd = tmp_path / "recipe"
    bundle = _bundle_for_decide(tmp_path, fz, rd)
    assert [g.id for g in runner._freeze_group(bundle, fz.gates["pilot.acc"])] == [
        "pilot.acc",
        "pilot.lo",
    ]
    item = runner.DecideItem(
        "frozen-1", "frozen", None, "pilot.acc", "고정 기준이 바뀜", ("accept_change",)
    )
    monkeypatch.setattr(runner, "pending_decisions", lambda *_a, **_k: [item])
    d = runner.apply_decision(bundle, "frozen-1", "accept_change", evidence="e", approved_by="p")
    assert d.kind == "gate_change" and d.refs == {
        "gates": {gid: G.current_version(g, CFG) for gid, g in un.gates.items()}
    }
    # 이 결정으로 gates.toml 을 고치면(두 게이트 모두 frozen_decision = 그 번호) 사전 등록 번호 하나로 열 수 있다
    fz2 = _gs(
        tmp_path,
        {
            gid: {
                **s,
                "frozen": True,
                "frozen_version": G.current_version(un.gates[gid], CFG),
                "frozen_decision": d.id,
            }
            for gid, s in TWO.items()
        },
        "fz2.toml",
    )
    assert G.opening_ok(d.id, G.opening_gates(fz2, "pilot", CFG), D.load(rd), CFG)
    # 하나뿐이면 옛 꼴
    one_toml = {
        "pilot.acc": {
            **TWO["pilot.acc"],
            "frozen": True,
            "frozen_version": "sha256:" + "0" * 64,
            "frozen_decision": "R-00000000",
        }
    }
    one = _gs(tmp_path, one_toml, "one.toml")
    rd1 = tmp_path / "r1"
    d1 = runner.apply_decision(
        _bundle_for_decide(tmp_path, one, rd1),
        "frozen-1",
        "accept_change",
        evidence="e",
        approved_by="p",
    )
    assert d1.refs == {
        "gate_id": "pilot.acc",
        "gate_version": G.current_version(one.gates["pilot.acc"], CFG),
    }


def test_freeze_group_skips_gates_that_already_have_a_decision(tmp_path):
    rd = tmp_path / "recipe"
    un = _gs(tmp_path, TWO, "un.toml")
    ver = {gid: G.current_version(g, CFG) for gid, g in un.gates.items()}
    done = D.record(
        rd,
        kind="gate_change",
        decision="d",
        evidence="e",
        approved_by="p",
        refs={"gate_id": "pilot.lo", "gate_version": ver["pilot.lo"]},
    )
    fz = _gs(
        tmp_path,
        {
            "pilot.acc": {
                **TWO["pilot.acc"],
                "frozen": True,
                "frozen_version": "sha256:" + "0" * 64,
                "frozen_decision": "R-00000000",
            },
            "pilot.lo": {
                **TWO["pilot.lo"],
                "frozen": True,
                "frozen_version": ver["pilot.lo"],
                "frozen_decision": done.id,
            },
        },
        "fz.toml",
    )
    assert [
        g.id
        for g in runner._freeze_group(_bundle_for_decide(tmp_path, fz, rd), fz.gates["pilot.acc"])
    ] == ["pilot.acc"]


def test_disabled_gate_is_not_counted_by_either_side(tmp_path):
    """decide 는 꺼진 게이트도 세고 issue 는 안 세던 어긋남 — 이제 둘 다 켜진 게이트만."""
    fz = _gs(
        tmp_path,
        {
            "pilot.acc": {
                **TWO["pilot.acc"],
                "frozen": True,
                "frozen_version": "v",
                "frozen_decision": "R-1",
            },
            "pilot.lo": {
                **TWO["pilot.lo"],
                "enabled_by": "q.off",
                "frozen": True,
                "frozen_version": "v",
                "frozen_decision": "R-2",
            },
        },
        "fz.toml",
    )
    assert [g.id for g in G.opening_gates(fz, "pilot", CFG)] == ["pilot.acc"]
    assert runner._frozen_decisions(SimpleNamespace(gates=fz, config=CFG), "pilot") == {"R-1"}


# ═══════════════════════════ 타입 사전 ═══════════════════════════


def test_new_types_loaded_with_checks_and_closed_lists():
    r = spec.default_registry()
    assert r.problems == ()
    for t in ("model_receipt", "model_gate", "oc_table", "preregistration", "outcome_record"):
        assert r.has(t) and r.get(t).checks and r.boundary_checks(t), t
    assert r.enum("gate_cell") == (
        "declaration",
        "import",
        "forward",
        "roundtrip",
        "equipment",
        "license",
    )
    assert r.enum("outcome") == ("stop", "worse", "go", "indeterminate")
    assert r.enum("declaration_thinking_off_method") == ("template_kwarg", "system_prompt", "none")
    assert r.enum("declaration_chat_template") == ("from_tokenizer", "none")
    assert r.enum("declaration_thinking_default") == ("on", "off", "none")


def test_existing_type_checks_unchanged_so_old_artifacts_stay_valid():
    """checkpoint_hf·checkpoint_native·tokenizer_line·chat_line 의 checks·requires 이름 집합이 바뀌지 않음 — 새 키는 선택(판 3 이전 산출물이 새 검사로 실패·낡음이 되지 않음)."""
    r = spec.default_registry()
    assert r.boundary_checks("checkpoint_hf") == [
        "checkpoint.files_present",
        "checkpoint.meta_shape",
        "checkpoint.tokenizer_line_matches",
    ]
    assert r.boundary_checks("checkpoint_native") == r.boundary_checks("checkpoint_hf")
    assert r.is_a("checkpoint_native", "checkpoint_hf")
    assert r.boundary_checks("tokenizer_line") == [
        "tokenizer.files_present",
        "tokenizer.audit_shape",
        "tokenizer.line_recomputes",
    ]
    assert r.boundary_checks("chat_line") == ["chat.files_present", "chat.line_recomputes"]


def test_chat_line_function_accepts_registry_derived_keys_and_separates_markers():
    """계산 함수는 키를 가리지 않으므로 값이 바뀌지 않는다 — 기존 enable_thinking 꼴과 새 꼴이 모두 계산되고, 키·값이 다르면 줄이 다르다."""
    from pmodel_core import lines as L

    a = L.chat_line(template="{{x}}", kwargs={"enable_thinking": False}, render_rules_version=1)
    b = L.chat_line(template="{{x}}", kwargs={"think": False}, render_rules_version=1)
    m1 = L.chat_line(
        template="{{x}}", kwargs={"system_marker": "/no_think"}, render_rules_version=1
    )
    m2 = L.chat_line(template="{{x}}", kwargs={"system_marker": "/off"}, render_rules_version=1)
    assert len({a, b, m1, m2}) == 4 and a == L.chat_line(
        template="{{x}}", kwargs={"enable_thinking": False}, render_rules_version=1
    )
