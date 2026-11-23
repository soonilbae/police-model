# SPDX-License-Identifier: Apache-2.0
"""엔진이 고르는 실행 이미지 — `engine` 파라미터가 tool.toml `[engines.<값>].image` 를 가리키면 도구를 그 이미지의 인터프리터로 띄운다.

선언(spec.ToolDecl.image_for) · 실행기 고르기(executor.choose_for) · 실제 run(tiny 저장소) 세 겹. 항목마다 음성 대조를 짝으로.
"""

import os
import sys
from types import SimpleNamespace

import pytest
from pmodel_core import config as C
from pmodel_core import executor as E
from pmodel_core import recipe as R
from pmodel_core import spec

smoke = pytest.importorskip("pmodel_testing.smoke")

HEAD = '[tool]\nname = "t"\ncommands = ["go"]\nimage = "pmodel/train-hf"\n[run]\nprotocol = 1\n'
ENGINES = (
    '[engines.hf]\nimage = "pmodel/train-hf"\n[engines.vllm]\nimage = "pmodel/infer-vllm"\n'
    '[engines.own]\nimage = "pmodel/extract-gpu"\nenvironment = "envs/x"\n[engines.bare]\npins_from = ["a"]\n'
    '[parameters]\nengine = { type = "string", default = "hf" }\n'
)


def _decl(tmp_path, body=ENGINES) -> spec.ToolDecl:
    (p := tmp_path / "tool.toml").write_text(HEAD + body, encoding="utf-8")
    return spec.load_tool(p)


def _bundle(images=None, hosts=None, ext=None):
    s = SimpleNamespace(
        images=images or {}, hosts=hosts or {}, output_dir=None, corpus_dir=None, work_dir=None
    )
    return SimpleNamespace(settings=s, root=None, config={"compute": {"external_gpu": ext or {}}})


def _py(tmp_path, name):
    (p := tmp_path / name / "python").parent.mkdir()
    p.write_text("#!/bin/sh\n")
    p.chmod(0o755)
    return p


# ── 선언 ─────────────────────────────────────────────────────────────────────


def test_image_for_follows_engine_param_and_default(tmp_path):
    d = _decl(tmp_path)
    assert d.image_for({"engine": "vllm"}) == "pmodel/infer-vllm"
    assert d.image_for({"engine": "hf"}) == "pmodel/train-hf"
    assert d.image_for({}) == "pmodel/train-hf"  # 파라미터가 없으면 도구 기본값(hf)
    assert d.engine_default == "hf"


def test_image_for_uses_declared_default_engine(tmp_path):
    """레시피가 engine 을 안 주면 도구는 기본값으로 도는 것 — 그 기본 엔진이 이미지를 따로 골랐다면 그 이미지."""
    d = _decl(tmp_path, ENGINES.replace('default = "hf"', 'default = "vllm"'))
    assert d.image_for({}) == "pmodel/infer-vllm"
    assert d.image_for({"engine": "hf"}) == "pmodel/train-hf"


def test_image_for_falls_back_to_tool_image(tmp_path):
    d = _decl(tmp_path)
    assert d.image_for({"engine": "bare"}) == "pmodel/train-hf"  # 엔진 항목에 image 가 없음
    assert d.image_for({"engine": "unknown"}) == "pmodel/train-hf"
    assert d.image_for({"engine": ["vllm"]}) == "pmodel/train-hf"  # 문자열이 아니면 고르지 않음
    assert (
        _decl(tmp_path, "").image_for({"engine": "vllm"}) == "pmodel/train-hf"
    )  # [engines] 가 아예 없는 도구


def test_engine_with_own_environment_keeps_tool_image(tmp_path):
    """`environment` 가 있는 엔진은 도구 본체가 아니라 하위 프로세스가 그 환경에서 돈다 — 본체는 [tool].image 그대로."""
    d = _decl(tmp_path)
    assert "own" not in d.engine_images
    assert d.image_for({"engine": "own"}) == "pmodel/train-hf"


# ── 실행기 고르기 ──────────────────────────────────────────────────────────────


def test_choose_for_picks_interpreter_per_engine(tmp_path):
    d = _decl(tmp_path)
    hf, vl = _py(tmp_path, "hf"), _py(tmp_path, "vl")
    b = _bundle({"pmodel/train-hf": hf, "pmodel/infer-vllm": vl})
    assert E.choose_for(b, "s", d, {"engine": "vllm"}).interpreter() == str(vl)
    assert E.choose_for(b, "s", d, {"engine": "hf"}).interpreter() == str(hf)
    assert E.choose_for(b, "s", d, {}).interpreter() == str(hf)


def test_choose_for_engine_image_unregistered_is_clear_error(tmp_path):
    d = _decl(tmp_path)
    b = _bundle({"pmodel/train-hf": _py(tmp_path, "hf")})  # infer-vllm 없음
    with pytest.raises(E.ExecutorUnavailable) as e:
        E.choose_for(b, "s", d, {"engine": "vllm"})
    p = e.value.problems[0]
    assert (
        p.code == "executor_unavailable"
        and "pmodel/infer-vllm" in p.message
        and 'images."pmodel/infer-vllm"' in p.where
    )


def test_choose_for_tool_image_unregistered_still_uses_spine_interpreter(tmp_path):
    """엔진이 이미지를 따로 고르지 않은 도구는 옛 동작 그대로 — 등록이 없으면 spine 인터프리터."""
    d = _decl(tmp_path)
    assert E.choose_for(_bundle(), "s", d, {"engine": "hf"}).interpreter() == sys.executable


def test_choose_for_ssh_engine_image_missing_on_host(tmp_path):
    d = _decl(tmp_path)
    host = C.HostEntry(
        "g", "u@h", "/r", "/r/py", str(tmp_path), images={"pmodel/train-hf": "/r/hf/python"}
    )
    ext = {"enabled": True, "stages": ["s"], "executor": "ssh", "host": "g"}
    b = _bundle(hosts={"g": host}, ext=ext)
    assert E.choose_for(b, "s", d, {"engine": "hf"}).interpreter() == "/r/hf/python"
    with pytest.raises(E.ExecutorUnavailable, match="infer-vllm"):
        E.choose_for(b, "s", d, {"engine": "vllm"})


# ── 실제 run — 엔진 값이 고른 인터프리터로 도구가 뜬다 ─────────────────────────────────


def _engine_repo(tmp_path):
    """tiny 저장소의 stub-a 에 engine 파라미터와 [engines] 둘(a=도구 이미지, b=다른 이미지)을 더한다."""
    root = smoke.make_repo(tmp_path)
    t = root / "tools/stub-a/tool.toml"
    t.write_text(
        t.read_text().replace('name = "stub-a"', 'name = "stub-a"\nimage = "pmodel/stub-a"', 1)
        + '\n[engines.a]\nimage = "pmodel/stub-a"\n[engines.b]\nimage = "pmodel/stub-b"\n'
    )
    t.write_text(
        t.read_text().replace(
            "[parameters]\n",
            '[parameters]\nengine = { type = "string", required = false, default = "a", doc = "시험용 엔진" }\n',
            1,
        )
    )
    m = root / "tools/stub-a/src/pmodel_stub_a/params.py"
    m.write_text(
        m.read_text().replace(
            "    score: float = Field(", '    engine: str = "a"\n    score: float = Field(', 1
        )
    )
    rc = smoke.recipe_dir(root) / "config.yaml"
    rc.write_text(rc.read_text().replace("  score: 0.8\n", "  score: 0.8\n  engine: b\n", 1))
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(
        rp.read_text().replace(
            "params_from_config: {score: stub.score,",
            "params_from_config: {engine: stub.engine, score: stub.score,",
            1,
        )
    )
    return root


def _wrapper(root, rel, mark):
    (py := root / rel).parent.mkdir(parents=True)
    py.write_text(f'#!/bin/sh\necho "{mark}" >> "{root}/work/used"\nexec {sys.executable} "$@"\n')
    py.chmod(0o755)
    return py


@pytest.mark.slow
def test_run_uses_engine_image_interpreter(tmp_path):
    root = _engine_repo(tmp_path)
    with open(root / "pmodel.toml", "a") as f:
        f.write(
            '\n[images."pmodel/stub-a"]\npython = "envs/a/bin/python"\n'
        )  # 엔진 b 의 이미지(stub-b)는 아직 없음
    _wrapper(root, "envs/a/bin/python", "tool-image")
    # 음성: 엔진이 고른 이미지가 pmodel.toml 에 없으면 도구를 띄우지 않고 끝 3 — 도구 이미지로 조용히 돌지 않음
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert (r.rc, r.codes) == (3, ["executor_unavailable"]), r.stdout
    assert "pmodel/stub-b" in r.stdout and not (root / "work/used").exists()
    # 등록하면 그 인터프리터로
    with open(root / "pmodel.toml", "a") as f:
        f.write('[images."pmodel/stub-b"]\npython = "envs/b/bin/python"\n')
    _wrapper(root, "envs/b/bin/python", "engine-image")
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    assert r.rc == 0, r.stdout
    assert (root / "work/used").read_text().split() == ["engine-image"]
    assert os.access(root / "envs/b/bin/python", os.X_OK)


@pytest.mark.slow
def test_engine_image_not_in_run_key(tmp_path):
    """이미지 선택은 run_key 를 바꾸지 않는다 — 이미 끝난 산출이 낡지 않음. engine 값은 이미 params 로 키에 들어 있다."""
    base = _engine_repo(tmp_path / "x")
    plain = _engine_repo(tmp_path / "y")
    t = plain / "tools/stub-a/tool.toml"
    t.write_text(t.read_text().replace('image = "pmodel/stub-b"', 'image = "pmodel/stub-a"'))

    def keys(root):
        b = R.load_bundle(C.load_settings(root, env={}))
        return {
            p.run_id: p.run_key
            for p in R.plan_stage(
                b, "make", sample=None, limit=None, run_ids=None, accept_risk=None
            )
        }

    assert keys(base) == keys(plain)
