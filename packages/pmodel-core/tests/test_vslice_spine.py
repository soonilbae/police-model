# SPDX-License-Identifier: Apache-2.0
"""세로 한 줄 spine 요구 S1~S4(docs/design/vertical-slice.md §A11) 구현자 쪽 단위 시험 — 항목마다 음성 대조를 짝으로.

S1 표본 사슬 · S2 한 역할에 참조 여럿(`[[consumes]].many`) · S3 이미지별 인터프리터 · S4 명령별 consumes·action.
수용 시험(VL-10 등)은 test-engineer 몫(tests/vslice). 여기는 tiny 저장소(pmodel_testing.smoke)와 선언 조각으로만 본다.
"""

import json
import os
import sys
from pathlib import Path

import pytest
from pmodel_core import config as C
from pmodel_core import executor as E
from pmodel_core import manifest as M
from pmodel_core import recipe as R
from pmodel_core import resolver as V
from pmodel_core import runner as RN
from pmodel_core import spec
from pmodel_core.errors import Problem

smoke = pytest.importorskip("pmodel_testing.smoke")

TOOL_HEAD = (
    '[tool]\nname = "t"\ncommands = ["ids", "holdout"]\nimage = "pmodel/x"\n[run]\nprotocol = 1\n'
)


def _tool(tmp_path, body: str) -> spec.ToolDecl:
    (p := tmp_path / "tool.toml").write_text(TOOL_HEAD + body, encoding="utf-8")
    return spec.load_tool(p)


# ── 선언(spec) — S2 many · S4 commands·action 표 ────────────────────────────────


def test_consume_decl_many_commands_action_table(tmp_path):
    d = _tool(
        tmp_path,
        '[[consumes]]\ntype = "x"\nrole = "text"\nmany = true\ncommands = ["ids"]\n'
        '[[consumes]]\ntype = "x"\nrole = "clean"\naction = { ids = "evaluate", holdout = "train" }\n',
    )
    assert d.problems == () and d.image == "pmodel/x"
    text, clean = d.consume_decls
    assert (
        text.many and text.commands == ("ids",) and text.takes("ids") and not text.takes("holdout")
    )
    assert (
        clean.takes("holdout")
        and clean.action_for("ids") == "evaluate"
        and clean.action_for("holdout") == "train"
    )


@pytest.mark.parametrize(
    ("body", "needle"),
    [
        ('[[consumes]]\ntype = "x"\nrole = "a"\ncommands = ["nope"]\n', "commands"),
        ('[[consumes]]\ntype = "x"\nrole = "a"\ncommands = []\n', "commands"),
        ('[[consumes]]\ntype = "x"\nrole = "a"\naction = { nope = "train" }\n', "action 표의 명령"),
        ('[[consumes]]\ntype = "x"\nrole = "a"\naction = { ids = "fly" }\n', "권리 행위"),
        ('[[consumes]]\ntype = "x"\nrole = "a"\nmany = "yes"\n', "many"),
        (
            '[[consumes]]\ntype = "x"\nrole = "a"\n[[consumes]]\ntype = "x"\nrole = "a"\ncommands = ["ids"]\n',
            "역할 중복",
        ),
    ],
)
def test_consume_decl_bad_shapes_are_load_problems(tmp_path, body, needle):
    """음성 대조 쪽: 틀린 선언은 로드 문제로 선다(조용히 「모든 명령」·「행위 없음」으로 바뀌지 않음)."""
    assert any(needle in x for x in _tool(tmp_path, body).problems)


def test_consume_problems_per_command_and_many(tmp_path):
    d = _tool(
        tmp_path,
        '[[consumes]]\ntype = "x"\nrole = "text"\nmany = true\ncommands = ["ids"]\n'
        '[[consumes]]\ntype = "x"\nrole = "cand"\nmany = true\ncommands = ["holdout"]\n'
        '[[consumes]]\ntype = "x"\nrole = "reg"\ncommands = ["holdout"]\n',
    )
    ok = R.consume_problems
    assert ok(d, "ids", {"text": ["art://a/b@v1", "art://a/c@v1"]}, "w") == []
    assert ok(d, "holdout", {"cand": ["art://a/b@v1"], "reg": "art://a/r@v1"}, "w") == []
    # 음성 대조: 명령 밖 역할 · many 에 문자열 · many 아닌 데 목록 · 빈 목록 · 같은 참조 두 번 · 그 명령의 필수 빠짐
    assert any(
        "받지 않음" in m
        for m in ok(d, "ids", {"text": ["art://a/b@v1"], "reg": "art://a/r@v1"}, "w")
    )
    assert any("참조 목록" in m for m in ok(d, "ids", {"text": "art://a/b@v1"}, "w"))
    assert any(
        "참조 하나" in m
        for m in ok(d, "holdout", {"cand": ["art://a/b@v1"], "reg": ["art://a/r@v1"]}, "w")
    )
    assert any("참조 목록" in m for m in ok(d, "ids", {"text": []}, "w"))
    assert any(
        "참조 목록" in m for m in ok(d, "ids", {"text": ["art://a/b@v1", "art://a/b@v1"]}, "w")
    )
    assert any("필수" in m for m in ok(d, "holdout", {"cand": ["art://a/b@v1"]}, "w"))


# ── S3 — pmodel.toml [images]·[hosts].images · 인터프리터 ──────────────────────


def test_images_settings_relative_to_pmodel_toml(tmp_path):
    (tmp_path / "pmodel.toml").write_text(
        '[images."pmodel/x"]\npython = "envs/x/bin/python"\n[images."pmodel/y"]\npython = "/opt/y/bin/python"\n'
        '[hosts.g]\nssh = "u@h"\nroot = "/r"\npython = "/r/py"\noutput_dir = "/o"\nimages = { "pmodel/x" = "/r/envs/x/bin/python" }\n'
    )
    s = C.load_settings(tmp_path, env={})
    assert s.images == {
        "pmodel/x": tmp_path / "envs/x/bin/python",
        "pmodel/y": Path("/opt/y/bin/python"),
    }
    assert s.hosts["g"].images == {"pmodel/x": "/r/envs/x/bin/python"}


@pytest.mark.parametrize(
    "text",
    [
        '[images."pmodel/x"]\npython = ""\n',
        '[images."pmodel/x"]\npython = "a"\nextra = 1\n',
        'images = { "pmodel/x" = "a" }\n',
        '[hosts.g]\nssh = "u@h"\nroot = "/r"\npython = "/r/py"\noutput_dir = "/o"\nimages = { "pmodel/x" = "rel/py" }\n',
    ],
)
def test_images_bad_shapes_rejected(tmp_path, text):
    (tmp_path / "pmodel.toml").write_text(text)
    with pytest.raises(C.ConfigError, match="images"):
        C.load_settings(tmp_path, env={})


def test_interpreter_missing_is_executor_unavailable(tmp_path):
    assert E.LocalExecutor().interpreter() == sys.executable
    with pytest.raises(E.ExecutorUnavailable) as e:
        E.LocalExecutor(str(tmp_path / "nope" / "python"), "w").interpreter()
    p = e.value.problems[0]
    assert (p.code, p.variant) == ("executor_unavailable", "interpreter")
    (f := tmp_path / "py").write_text("#!/bin/sh\n")
    with pytest.raises(E.ExecutorUnavailable):  # 있어도 실행할 수 없으면 같은 문제
        E.LocalExecutor(str(f)).interpreter()
    f.chmod(0o755)
    assert E.LocalExecutor(str(f)).interpreter() == str(f)


# ── tiny 저장소 — S1·S2·S3·S4 를 실제 계획·실행으로 ─────────────────────────────

MULTI_TOOL = """
[[consumes]]
type = "smoke_items"
role = "suite"
required = true
many = true
commands = ["evaluate"]
carries_rights = true
action = { evaluate = "{act}" }

[[consumes]]
type = "smoke_items"
role = "extra"
required = true
commands = ["serve"]
carries_rights = true
action = "serve_output"
"""
MULTI_STAGES = """
  multi:
    tool: stub-m
    command: evaluate
    runs:
      - id: both
        consumes: {suite: ["art://stub-a/items-easy@gate_passed", "art://stub-a/items-main@gate_passed"]}
        outputs: {results: results-multi}
"""


def _repo(tmp_path, *, act="evaluate", stages=MULTI_STAGES):
    root = smoke.make_repo(tmp_path)
    b = (root / "tools/stub-b/tool.toml").read_text()
    head, _, rest = b.partition("[[consumes]]")
    rest = rest[rest.index("[[produces]]") :]
    rest = rest.replace(
        'parents = [{ role = "suite", from = "suite", carries_rights = true }]\npostcheck = ["smoke.bundle',
        'parents = [{ role = "extra", from = "extra", carries_rights = true }]\npostcheck = ["smoke.bundle',
    )
    m = root / "tools/stub-m"
    m.mkdir()
    (m / "src").mkdir()
    (m / "tool.toml").write_text(
        head.replace('name = "stub-b"', 'name = "stub-m"').replace(
            "tools/stub-b/src", "tools/stub-m/src"
        )
        + MULTI_TOOL.replace("{act}", act)
        + rest
    )
    (rp := smoke.recipe_dir(root) / "recipe.yaml").write_text(rp.read_text() + stages)
    return root


def _bundle(root):
    return R.load_bundle(C.load_settings(root, env={}))


def _run(root, *args, **kw):
    r = smoke.pmodel(root, *args, "--json", **kw)
    assert r.doc is not None, str(r)
    return r


@pytest.mark.slow
def test_s2_many_and_s4_action_table(tmp_path):
    root = _repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy", "--run", "main").rc == 0
    (plan,) = R.plan_stage(
        _bundle(root), "multi", sample=None, limit=None, run_ids=None, accept_risk=None
    )
    refs = ["art://stub-a/items-easy@gate_passed", "art://stub-a/items-main@gate_passed"]
    assert [x["ref"] for x in plan.params["suite"]] == refs  # 목록 순서 = 레시피 순서
    assert all(set(x) == {"ref", "content_id", "path"} for x in plan.params["suite"])
    assert sorted(plan.inputs) == ["suite[0]", "suite[1]"] and plan.input_tiers == {
        "suite[0]": "easy",
        "suite[1]": "main",
    }
    assert plan.components["inputs"] == plan.inputs and plan.origin["suite"] == "art"
    # 음성 대조: 명령별 행위가 막힌 행위(rag_index — tiny 원천에 없음 = deny)면 원소마다 실행 전 거부
    bad = _repo(tmp_path / "deny", act="rag_index")
    assert _run(bad, "run", "make", "--run", "easy", "--run", "main").rc == 0
    with pytest.raises(R.RecipeError) as e:
        R.plan_stage(_bundle(bad), "multi", sample=None, limit=None, run_ids=None, accept_risk=None)
    assert [p.code for p in e.value.problems] == ["rights_purpose_blocked"] * 2
    assert "suite[0]" in e.value.problems[0].message and "suite[1]" in e.value.problems[1].message


@pytest.mark.slow
def test_s2_same_artifact_twice_refused(tmp_path):
    two = MULTI_STAGES.replace(
        '"art://stub-a/items-main@gate_passed"', '"art://stub-a/items-easy@v1"'
    )
    root = _repo(tmp_path, stages=two)
    assert _run(root, "run", "make", "--run", "easy").rc == 0
    with pytest.raises(R.RecipeError, match="같은 산출물"):
        R.plan_stage(
            _bundle(root), "multi", sample=None, limit=None, run_ids=None, accept_risk=None
        )


def test_s4_role_outside_command_is_load_error(tmp_path):
    """음성 대조: evaluate 단계가 serve 전용 입력을 주면 레시피 로드가 멈춤 · 주지 않으면(그 명령의 필수 아님) 로드됨."""
    root = _repo(tmp_path)
    _bundle(root)  # extra 없이 로드됨 — extra 는 serve 에서만 필수
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(
        rp.read_text().replace(
            '@gate_passed"]}', '@gate_passed"], extra: "art://stub-a/items-easy@gate_passed"}'
        )
    )
    with pytest.raises(R.RecipeError, match="받지 않음"):
        _bundle(root)


@pytest.mark.slow
def test_s1_sample_chain(tmp_path, monkeypatch):
    root = smoke.make_repo(tmp_path)
    r = _run(root, "run", "make", "--run", "easy", "--limit", "1")
    assert r.rc == 0, r.stdout
    up = smoke.read_json(root / "output/_runs/make/easy/status.sample.json")["items"]
    b = _bundle(root)
    (plan,) = R.plan_stage(b, "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None)
    assert plan.sample_inputs == {"suite": "/".join(Path(up).parts[-3:])}
    assert (
        plan.params["suite"]["ref"] == "art://stub-a/items-easy@gate_passed"
    )  # 레시피 글자 그대로
    # 음성 대조 ①: S1 을 끈 분기 → 둘째 단계가 ref_unresolved(승격된 판 없음)
    monkeypatch.setattr(R, "SAMPLE_CHAIN", False)
    with pytest.raises(V.RefError) as e:
        R.plan_stage(b, "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None)
    assert e.value.problems[0].code == "ref_unresolved"
    monkeypatch.setattr(R, "SAMPLE_CHAIN", True)
    # 음성 대조 ②: 전체 실행은 표본 판을 잡지 않음
    with pytest.raises(V.RefError, match="판정 기준을 통과해 승격된 판 없음"):
        R.plan_stage(b, "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None)
    # 끝까지: 같은 명령으로 표본 사슬 둘째 단계를 실제로 돌림 — plan.json·실행 결과·화면에 표시
    r = _run(root, "run", "evaluate", "--limit", "1")
    assert r.rc == 0, r.stdout
    assert r.doc["result"]["runs"][0]["sample_inputs"] == plan.sample_inputs
    scr = smoke.pmodel(
        root, "run", "evaluate", "--limit", "1"
    )  # 사람용 화면(다시 씀 갈래도 같은 표시)
    assert (
        scr.rc == 0
        and f"표본 입력: items-easy 의 표본 판({plan.sample_inputs['suite']})" in scr.stdout
    ), scr.stdout
    pj = json.loads((smoke.attempts(root, "evaluate", "easy")[-1] / "plan.json").read_text())
    assert pj["sample_inputs"] == plan.sample_inputs
    # 음성 대조 ③: 상류 설정을 바꾸면(같은 base_key 계열이 아님) 옛 표본 판을 잡지 않음
    (smoke.recipe_dir(root) / "config.local.yaml").write_text("stub:\n  score: 0.5\n")
    with pytest.raises(V.RefError) as e:
        R.plan_stage(
            _bundle(root), "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None
        )
    assert e.value.problems[0].code == "ref_unresolved"


@pytest.mark.slow
def test_s3_image_interpreter(tmp_path):
    root = smoke.make_repo(tmp_path)
    t = root / "tools/stub-a/tool.toml"
    t.write_text(
        t.read_text().replace('name = "stub-a"', 'name = "stub-a"\nimage = "pmodel/stub"', 1)
    )
    with open(root / "pmodel.toml", "a") as f:
        f.write('\n[images."pmodel/stub"]\npython = "envs/stub/bin/python"\n')
    # 음성 대조: 등록한 인터프리터가 없으면 실행 전 끝 3, attempt 를 만들지 않음
    r = _run(root, "run", "make", "--run", "easy")
    assert (r.rc, r.codes) == (3, ["executor_unavailable"]), r.stdout
    assert not (root / "output/_runs/make/easy").exists() or not smoke.attempts(
        root, "make", "easy"
    )
    # 있으면 그 인터프리터로 띄움(감싸개가 표시 파일을 남기고 spine 과 같은 파이썬으로 넘김)
    (py := root / "envs/stub/bin/python").parent.mkdir(parents=True)
    py.write_text(
        f'#!/bin/sh\necho "$@" > "{root}/work/used-image-python"\nexec {sys.executable} "$@"\n'
    )
    py.chmod(0o755)
    r = _run(root, "run", "make", "--run", "easy")
    assert r.rc == 0, r.stdout
    assert "pmodel_stub_a" in (root / "work/used-image-python").read_text()
    assert os.access(py, os.X_OK)


@pytest.mark.slow
def test_s1_s2_reproducible_two_roots(tmp_path):
    """재현성: 두 저장소(다른 출력 루트)에서 표본 사슬·여러 참조 계획을 두 번 — run_key·표본 산출물 content_id 가 같음."""
    keys, cids = [], []
    for name in ("a", "b"):
        root = _repo(tmp_path / name)
        assert _run(root, "run", "make", "--run", "easy", "--run", "main").rc == 0
        assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
        b = _bundle(root)
        multi = R.plan_stage(b, "multi", sample=None, limit=None, run_ids=None, accept_risk=None)[0]
        assert (
            multi.run_key
            == R.plan_stage(b, "multi", sample=None, limit=None, run_ids=None, accept_risk=None)[
                0
            ].run_key
        )
        assert _run(root, "run", "evaluate", "--limit", "1").rc == 0
        st = smoke.read_json(root / "output/_runs/evaluate/easy/status.sample.json")
        keys.append(
            (
                multi.run_key,
                R.plan_stage(b, "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None)[
                    0
                ].run_key,
            )
        )
        cids.append(smoke.manifest(root / "output" / st["results"])["content_id"])
    assert keys[0] == keys[1] and cids[0] == cids[1]


def test_ssh_image_interpreter_and_remote_check(tmp_path, monkeypatch):
    h = C.HostEntry(
        "g", "u@h", "/r", "/r/py", str(tmp_path), images={"pmodel/x": "/r/envs/x/bin/python"}
    )
    ex = E.SshExecutor(h, local_output=tmp_path, image="pmodel/x")
    assert ex.interpreter() == "/r/envs/x/bin/python"
    plain = E.SshExecutor(
        h, local_output=tmp_path, local_python=sys.executable, image="pmodel/other"
    )
    assert (
        plain.remote(plain.interpreter()) == "/r/py"
    )  # 이미지가 hosts.images 에 없으면 그 호스트의 python
    seen = []

    class R9:
        returncode = 9

    monkeypatch.setattr(ex, "_ssh", lambda dest, cmd: seen.append(cmd) or R9())
    with pytest.raises(
        E.ExecutorUnavailable
    ) as e:  # 음성 대조: 원격 인터프리터가 없으면 제출 전에 멈춤
        ex.probe(tmp_path)
    assert (
        e.value.problems[0].variant == "interpreter" and "test -x /r/envs/x/bin/python" in seen[0]
    )


# ── 되돌림 2회차(R4 spine 1~6) — S1b·S6·「표본 먼저」·표본 옵션 안내 ──────────────


def _no_sample_opts(root):
    """stub-m 에서 표본 옵션(limit)을 지움 — ckpt 처럼 표본을 받지 않는 도구."""
    t = root / "tools/stub-m/tool.toml"
    t.write_text(
        "\n".join(x for x in t.read_text().splitlines() if not x.startswith("limit =")) + "\n"
    )


def test_ref_only_keeps_ref_text():
    a = {"ref": "art://t/n@v1", "content_id": "c", "path": "p"}
    assert R._ref_only({"x": a, "y": [a, 3], "z": {"w": a}}) == {
        "x": "art://t/n@v1",
        "y": ["art://t/n@v1", 3],
        "z": {"w": "art://t/n@v1"},
    }


@pytest.mark.slow
def test_s1b_base_key_pairs_sample_and_full_and_pilot_alert(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy").rc == 0
    assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
    b = _bundle(root)
    full = R.plan_stage(b, "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None)[0]
    smp = R.plan_stage(b, "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None)[0]
    assert (
        full.inputs != smp.inputs and full.run_key != smp.run_key
    )  # 입력 판은 다름(표본 판 ↔ 전체 판)
    assert full.base_key == smp.base_key  # 「같은 명령·같은 설정」 짝(§A11 S1b)
    assert [a.code for a in RN.pilot_alerts(b, full)] == ["pilot_missing"]  # 표본 전
    assert _run(root, "run", "evaluate", "--limit", "1").rc == 0
    assert RN.pilot_alerts(b, full) == []  # 표본 사슬을 돈 뒤에는 「표본 먼저」를 내지 않음
    # 음성 대조: 참조 글자가 다르면(같은 명령·같은 설정이 아님) 짝이 아님 — ref 는 base_key 에 남음
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(rp.read_text().replace("items-easy@gate_passed", "items-easy@v1", 1))
    full2 = R.plan_stage(
        _bundle(root), "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None
    )[0]
    assert full2.inputs == full.inputs and full2.base_key != full.base_key


@pytest.mark.slow
def test_pilot_alert_skipped_for_tool_without_sample_options(tmp_path):
    root = _repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy", "--run", "main").rc == 0
    b = _bundle(root)
    plan = R.plan_stage(b, "multi", sample=None, limit=None, run_ids=None, accept_risk=None)[0]
    assert [a.code for a in RN.pilot_alerts(b, plan)] == [
        "pilot_missing"
    ]  # 대조: limit 를 받는 도구는 알림
    _no_sample_opts(root)
    b = _bundle(root)
    plan = R.plan_stage(b, "multi", sample=None, limit=None, run_ids=None, accept_risk=None)[0]
    assert RN.pilot_alerts(b, plan) == []


@pytest.mark.slow
def test_s6_test_knobs_refuse_promotion_and_resolution(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy").rc == 0
    assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
    full = root / "output" / smoke.read_json(root / "output/_runs/make/easy/status.json")["items"]
    sample = (
        root
        / "output"
        / smoke.read_json(root / "output/_runs/make/easy/status.sample.json")["items"]
    )
    b = _bundle(root)

    def knob(d, v):
        meas = json.loads((d / "measures.json").read_text())
        (d / "measures.json").write_text(json.dumps({**meas, "stub-a.test_knobs": v}))

    knob(full, None)  # 대조: null(꺼짐)이면 그대로 통과
    assert C.promotion_problems(full) == []
    R.plan_stage(b, "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None)
    knob(full, {"PMODEL_STUB_BREAK": "nondeterministic"})
    assert any("시험 손잡이" in x for x in C.promotion_problems(full))
    with pytest.raises(V.RefError) as e:
        R.plan_stage(b, "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None)
    assert e.value.problems[0].code == "input_is_test_artifact"
    # 표본 사슬로 푼 판도 같은 거부(② 승격 판으로 조용히 넘어가지 않음)
    knob(full, None)
    knob(sample, {"PMODEL_STUB_BREAK": "x"})
    with pytest.raises(V.RefError) as e:
        R.plan_stage(b, "evaluate", sample=None, limit=1, run_ids=None, accept_risk=None)
    assert e.value.problems[0].code == "input_is_test_artifact"


@pytest.mark.slow
def test_sample_option_guidance(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy", "--run", "main").rc == 0
    b = _bundle(root)
    with pytest.raises(R.RecipeError) as e:  # stub-b 는 --limit 만 받음
        R.plan_stage(b, "evaluate", sample={"files": 1}, limit=None, run_ids=None, accept_risk=None)
    p = e.value.problems[0]
    assert (p.code, p.variant, p.next) == (
        "sample_not_supported",
        "other",
        "pmodel run evaluate --limit 1",
    )
    assert "--limit <N>" in p.message
    r = _run(root, "run", "evaluate", "--sample", "files:1")
    assert r.rc == 2 and "pmodel run evaluate --limit 1" in r.doc["next"] + [
        x["next"] for x in r.doc["problems"]
    ]
    # 대조: 표본 옵션이 하나도 없는 도구는 갈래 없이 「옵션 없이 같은 명령」
    _no_sample_opts(root)
    with pytest.raises(R.RecipeError) as e:
        R.plan_stage(_bundle(root), "multi", sample=None, limit=1, run_ids=None, accept_risk=None)
    p = e.value.problems[0]
    assert (p.code, p.variant, p.next) == ("sample_not_supported", "", "옵션 없이 같은 명령")
    # input_is_sample: 공용 문구(manifest, 바꾸지 않음)의 `--sample` → 그 도구의 표본 옵션
    msg = M.input_is_sample_message("items-easy")

    def boom(*a, **k):
        raise V.RefError(
            Problem("input_is_sample", f"art://stub-a/items-easy@v1: {msg}", "d", "pmodel status")
        )

    monkeypatch.setattr(V, "resolve", boom)
    with pytest.raises(V.RefError) as e:
        R.plan_stage(
            _bundle(root), "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None
        )
    m = e.value.problems[0].message
    assert "`--limit <N>`" in m and "`--sample`" not in m and "`--sample`" in msg


# ── UX 점검 R1 [2]·[4]·[5] — 도구 오류 범주·다음 명령의 표본 옵션·표본 표지 ───────────

FAKE_TOOL = """#!/bin/sh
# 도구 대신: 사전 점검이면 precheck.json, 아니면 status.json 에 $FAKE_ERR 를 남기고 끝 코드 2(vertical-slice §A1)
sleep 0.3
rd=""; pre=0; prev=""
for x in "$@"; do [ "$prev" = "--run-dir" ] && rd="$x"; [ "$x" = "--precheck-only" ] && pre=1; prev="$x"; done
if [ $pre = 1 ]; then
  echo '{"error_type": "'$FAKE_ERR'", "exit_code": 2, "failures": [{"item": "env.engine_present", "error": "'$FAKE_ERR'"}]}' > "$rd/precheck.json"
else
  echo '{"state": "failed", "error_type": "'$FAKE_ERR'", "exit_code": 2}' > "$rd/status.json"
fi
exit 2
"""


def _fake_tool_repo(tmp_path):
    root = smoke.make_repo(tmp_path)
    t = root / "tools/stub-a/tool.toml"
    t.write_text(
        t.read_text()
        .replace('name = "stub-a"', 'name = "stub-a"\nimage = "pmodel/fake"', 1)
        .replace(
            "[errors]\n",
            '[errors]\nengine_missing = { class = "environment", exit = 2, recovery = "환경을 만듭니다. 그 뒤 같은 명령" }\n',
            1,
        )
    )
    (py := root / "envs/fake/python").parent.mkdir(parents=True)
    py.write_text(FAKE_TOOL)
    py.chmod(0o755)
    with open(root / "pmodel.toml", "a") as f:
        f.write('\n[images."pmodel/fake"]\npython = "envs/fake/python"\n')
    return root


def _status_reasons(root, stage):
    r = _run(root, "status", "--stage", stage)
    return " ".join(r.doc["result"]["stages"][0]["reasons"])


@pytest.mark.slow
def test_ux2_tool_error_class_reaches_exit_code_and_status(tmp_path):
    root = _fake_tool_repo(tmp_path)
    env = {"FAKE_ERR": "engine_missing"}
    r = _run(root, "run", "make", "--run", "easy", "--precheck-only", extra_env=env)
    assert (r.rc, r.codes) == (3, ["environment"]), r.stdout
    assert (
        "engine_missing" in r.doc["problems"][0]["message"]
    )  # §5.18.1: 무엇이 = 오류 이름 + 도구 message
    assert (
        "환경을 만듭니다. 그 뒤 같은 명령" in r.doc["problems"][0]["next"]
    )  # 다음에 무엇을 = recovery 전문(첫 문장만이 아님)
    assert "지난 시작 전 검사 실패 engine_missing: 환경을 만듭니다" in _status_reasons(root, "make")
    r = _run(
        root, "run", "make", "--run", "easy", extra_env=env
    )  # 전체 실행의 도구 실패는 끝 6 그대로(spine.md §5.11 · A01)
    assert (r.rc, r.codes) == (6, ["run_failed"]), r.stdout
    assert "engine_missing" in r.doc["problems"][0]["message"]
    assert "도구가 알린 실패 engine_missing: 환경을 만듭니다" in _status_reasons(root, "make")
    # 음성 대조: 환경 범주가 아닌 오류(config)는 사전 점검 끝 코드 2 그대로, 명령 줄 오류 문구가 아닌 갈래·다음 명령은 같은 줄
    r = _run(
        root,
        "run",
        "make",
        "--run",
        "easy",
        "--precheck-only",
        extra_env={"FAKE_ERR": "param_invalid"},
    )
    assert (r.rc, r.codes) == (2, ["input_invalid"]) and "param_invalid" in r.doc["problems"][0][
        "message"
    ], r.stdout
    scr = smoke.pmodel(
        root,
        "run",
        "make",
        "--run",
        "easy",
        "--precheck-only",
        extra_env={"FAKE_ERR": "param_invalid"},
    )
    assert (
        "명령 줄에 준 이름이나 값이 틀렸습니다" not in scr.stdout
        and "pmodel run --help" not in scr.stdout
    ), scr.stdout
    assert "pmodel run make --run easy --precheck-only" in scr.stdout, scr.stdout


@pytest.mark.slow
def test_ux4_precheck_next_keeps_sample_option_and_run(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = _run(root, "run", "make", "--run", "easy", "--limit", "1", "--precheck-only")
    assert r.rc == 0, r.stdout
    assert any(n.startswith("pmodel run make --run easy --limit 1  #") for n in r.doc["next"]), (
        r.doc["next"]
    )


@pytest.mark.slow
def test_ux5_sample_marker_in_show_and_status(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
    up = smoke.read_json(root / "output/_runs/make/easy/status.sample.json")["items"]
    path = "/".join(Path(up).parts[-3:])
    r = _run(root, "show", path)
    assert r.doc["result"]["sample"] is True
    assert "표본 — 표본 실행으로 만든 산출물" in smoke.pmodel(root, "show", path).stdout
    st = _run(root, "status", "--stage", "make").doc["result"]["stages"][0]
    assert f"easy: 표본 판 있음({path} --limit 1)" in st["reasons"]
    assert "pmodel run evaluate --limit 1" in st["next"]
    # 음성 대조: 전체 산출물에는 표지가 없음
    assert _run(root, "run", "make", "--run", "main").rc == 0
    full = smoke.read_json(root / "output/_runs/make/main/status.json")["items"]
    assert "sample" not in _run(root, "show", "/".join(Path(full).parts[-3:])).doc["result"]


# ── 계약 3회차(D2-0194) spine 몫 — S7 next --stage · limit 뜻 · 장부 단위 ──────────


@pytest.mark.slow
def test_s7_next_stage_full_and_sample_chain(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = _run(root, "next", "--stage", "evaluate")  # 전체: 입력이 없음 → 그 입력을 내는 단계
    assert (
        r.rc == 7
        and "pmodel run make" in r.doc["next"]
        and not any("--limit" in n for n in r.doc["next"])
    ), r.doc
    assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
    r = _run(
        root, "next", "--stage", "evaluate"
    )  # 표본 사슬: 같은 --limit 을 이어 붙임(터미널이 아니라 계획만)
    assert r.rc == 0 and r.doc["result"]["executed"] is False, r.doc
    assert {"pmodel next --stage evaluate --yes", "pmodel run evaluate --limit 1"} <= set(
        r.doc["next"]
    )
    r = _run(root, "next", "--stage", "evaluate", "--yes")
    assert r.rc == 0 and r.doc["result"]["executed"] is True, r.doc
    assert r.doc["result"]["run"]["runs"][0][
        "sample_inputs"
    ]  # 표본으로 돌았고 앞 단계의 표본 판을 입력으로
    r = _run(root, "next", "--stage", "evaluate")
    assert r.rc == 0 and r.doc["result"]["state"] == "done", r.doc
    # 음성 대조: 이 단계의 설정이 바뀌면(같은 base_key 가 아님) 표본 판이 있어도 끝남이 아님 · 없는 단계는 입력 오류
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(rp.read_text().replace("items-easy@gate_passed", "items-easy@v1", 1))
    assert _run(root, "next", "--stage", "evaluate").doc["result"]["state"] == "ready"
    assert _run(root, "next", "--stage", "nope").rc == 2


@pytest.mark.slow
def test_limit_doc_in_pilot_alert_and_ledger_unit_in_show(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy").rc == 0
    b = _bundle(root)
    full = R.plan_stage(b, "evaluate", sample=None, limit=None, run_ids=None, accept_risk=None)[0]
    (al,) = RN.pilot_alerts(b, full)
    assert al.code == "pilot_missing" and f"(--limit: {b.tools['stub-b'].limit_doc})" in al.message
    assert b.tools["stub-b"].limit_doc and b.tools["stub-a"].limit_doc
    d = root / "output" / smoke.read_json(root / "output/_runs/make/easy/status.json")["items"]
    path = "/".join(Path(d).parts[-3:])
    assert (
        "ledger_units" not in _run(root, "show", path).doc["result"]
    )  # 대조: 뜻 문구가 없으면 없음
    (d / "logs").mkdir(exist_ok=True)
    (d / "logs/measures_meaning.json").write_text(
        json.dumps(
            {"names": {"stub-a.ledger": "{in, out} — 손실 장부(단위 = 문서, in = out)"}},
            ensure_ascii=False,
        )
    )
    assert _run(root, "show", path).doc["result"]["ledger_units"] == {"stub-a.ledger": "문서"}
    assert "손실 장부 stub-a.ledger 의 단위: 문서" in smoke.pmodel(root, "show", path).stdout


@pytest.mark.slow
def test_s7_blocked_in_sample_chain_keeps_option(tmp_path):
    """표본 사슬 중 입력 하나가 표본도 승인도 없으면 그 입력을 내는 단계를 같은 --limit 으로 권함."""
    root = _repo(tmp_path)
    assert _run(root, "run", "make", "--run", "easy", "--limit", "1").rc == 0
    r = _run(root, "next", "--stage", "multi")
    assert r.rc == 7 and "pmodel run make --limit 1" in r.doc["next"], r.doc


def test_s1_prefer_full_for_approval_gated_sample(monkeypatch):
    """D2-0382: 전체 실행 승인을 받는 run 의 표본은 승격된 전체 판이 있으면 그것을, 없으면 표본 사슬."""
    full, smp = (type("A", (), {"path": Path(f"o/t/{n}/0")})() for n in ("full", "smp"))
    monkeypatch.setattr(R, "sample_upstream", lambda *a: smp)
    monkeypatch.setattr(V, "resolve", lambda *a, **k: full)
    b = type("B", (), {"settings": type("S", (), {"output_dir": Path(".")})})()
    args = (b, "art://t/x@gate_passed", "x", {}, (frozenset(), {}), {}, None)
    assert R._input(*args, True) is full
    assert R._input(*args) is smp  # 승인 없는 run 은 표본 사슬 그대로

    def none(*a, **k):
        raise V.RefError([Problem("ref_unresolved", "승격된 판 없음", "", "")])

    monkeypatch.setattr(V, "resolve", none)
    assert R._input(*args, True) is smp  # 승격 판이 없으면 표본 사슬로 물러남
