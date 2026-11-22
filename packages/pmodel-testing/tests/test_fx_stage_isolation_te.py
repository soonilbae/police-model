# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문장, 늦은 import
"""FX1~FX6 — 「뒷단계는 앞단계를 낡음으로 만들지 않는다」(사람 결정 D2-0293 ②) 고정 시험(test-engineer).

한 단계의 설정·도구 코드·선언(types.toml)이 바뀌어도 **그 단계보다 앞** 모든 run 의 정체(run_key·base_key·도구 source 지문·derivation_key)와 상태(끝남)는 그대로여야 한다.
시험은 현재 상태가 아니라 「흔들기 전후 차이」만 본다. 사본은 임시 폴더에서만 만들고 본 트리·output/ 은 읽기만 한다. 되먹임이 실제로 발견되면 시험은 실패로 두고 위치를 알린다.

앞·뒤 = 레시피의 consumes 로 이은 단계 그래프(후손 = 그 단계의 산출물을 직접·간접으로 소비하는 단계). 「뒷단계」 = 흔드는 단계와 그 후손, 나머지는 모두 변하면 안 됨.
FX1 뒷단계 설정 파일 값 · FX2 뒷 도구 tool.toml·src · FX3 types.toml 의 뒷단계 소비 요구 · FX4 앞 run 상태 「끝남」 유지(합성 stub) · FX5 되먹임 정적 검사(앞 run 이 뒷단계 소유 설정을 읽음) · FX6 도구 쓰기 자리·도구끼리 import.
음성 대조는 시험마다(앞단계 자신을 흔들면 키가 바뀐다 · 합성 레시피·합성 도구가 FX5·FX6 에 걸린다).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml
from pmodel_testing import smoke

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "ingest" / "tests"))
import ingest_golden_lib as G  # noqa: E402
import v16_data as D16  # noqa: E402
import v16_lib as X16  # noqa: E402
import v17_lib as U  # noqa: E402

# 설정 파일 소유 단계(ingest.md §22.1 표 — 어느 단계가 그 파일의 값을 정하는가). 공통 config.yaml 은 소유 단계 없음(누구나 읽음).
OWNER_STAGES = {
    "ingest.yaml": ["register"],
    "convert.yaml": ["convert", "convert_pdf", "pilot_pdf", "convert_digits"],
    "holdout.yaml": ["holdout_ids", "holdout"],
    "clean.yaml": ["clean", "clean_cross"],
    "mix.yaml": ["tiny_mix"],
    "cpt.yaml": ["tiny_cpt"],
    # fetch_models·model_import = baseline.matrix(기준점 목록)를 each_model 로 읽어 run 을 펼침(단계 3, D2-0395) — 이 파일의 값이 소유 단계
    "eval.yaml": ["tiny_baseline", "tiny_track", "fetch_models", "model_import"],
}
# 대상 쌍(앞 → 뒤)
LATER = {
    "ingest": ["pbench", "prep"],
    "pbench": ["prep", "derive", "mix"],
    "prep": ["derive"],
    "derive": ["mix"],
    "mix": ["cpt"],
    "ckpt": ["cpt", "eval"],
    "pdf2md": ["prep"],
    "hwp2md": ["prep"],
}
ART = re.compile(r"art://([^/]+)/([^@\"'\s]+)@")


# ═══════════════════ 단계 그래프(레시피에서 따로 계산) ═══════════════════
def stage_graph(recipe: dict) -> tuple[dict[str, str], dict[str, set[str]]]:
    """({단계: 도구}, {단계: 그 단계가 소비하는 산출물을 만드는 단계들})"""
    stages = recipe["stages"]
    producer: dict[tuple[str, str], set[str]] = {}
    for st, sd in stages.items():
        for r in sd.get("runs") or []:
            for name in (r.get("outputs") or {}).values():
                producer.setdefault((sd["tool"], str(name)), set()).add(st)
    deps: dict[str, set[str]] = {st: set() for st in stages}
    for st, sd in stages.items():
        for r in sd.get("runs") or []:
            for v in (r.get("consumes") or {}).values():
                for ref in v if isinstance(v, list) else [v]:
                    if m := ART.match(str(ref)):
                        deps[st] |= producer.get((m[1], m[2]), set()) - {st}
    return {st: sd["tool"] for st, sd in stages.items()}, deps


def descendants(stage: str, deps: dict[str, set[str]]) -> set[str]:
    out, todo = set(), [stage]
    while todo:
        cur = todo.pop()
        for st, ds in deps.items():
            if cur in ds and st not in out:
                out.add(st)
                todo.append(st)
    return out


def downstream_closure(stages: list[str], deps: dict[str, set[str]]) -> set[str]:
    out = set(stages)
    for s in stages:
        out |= descendants(s, deps)
    return out


# ═══════════════════ 정적 plan 덤프(하위 프로세스 — 본 spine 또는 변이 spine 사본) ═══════════════════
PLAN_SCRIPT = r"""
import json, sys
from pathlib import Path
from pmodel_core import config, recipe as R, resolver
root = Path(sys.argv[1])
b = R.load_bundle(config.load_settings(root))
out = {}
for st, sd in b.recipe["stages"].items():
    for r in sd.get("runs") or []:
        try:
            for p in R.plan_stage(b, st, sample=None, limit=None, run_ids=[r["id"]], accept_risk=None):
                out[f"{st}/{p.run_id}"] = [p.skipped, p.run_key, p.base_key]
        except (R.RecipeError, resolver.RefError) as e:
            out[f"{st}/{r['id']}"] = [x.code for x in e.problems]
print(json.dumps(out, ensure_ascii=False))
"""


def plan_dump(root: Path, core: str | None = None) -> dict[str, list]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    if core:
        env["PYTHONPATH"] = core
    p = subprocess.run(
        [sys.executable, "-c", PLAN_SCRIPT, str(root)],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert p.returncode == 0, p.stderr[-1500:]
    return json.loads(p.stdout)


def changed_stages(a: dict, b: dict) -> set[str]:
    return {k.split("/")[0] for k in set(a) | set(b) if a.get(k) != b.get(k)}


@pytest.fixture(scope="module")
def shared_tools(tmp_path_factory) -> Path:
    return U.copy_tools(tmp_path_factory.mktemp("fx_tools") / "tools")


@pytest.fixture(scope="module")
def repo(tmp_path_factory, shared_tools):
    return U.repo_copy(tmp_path_factory.mktemp("fx_repo"), "r", shared_tools)


@pytest.fixture(scope="module")
def graph(repo):
    return stage_graph(
        yaml.safe_load((repo / "recipes" / "police" / "recipe.yaml").read_text(encoding="utf-8"))
    )


@pytest.fixture(scope="module")
def model_lists(repo):
    return each_model_lists(
        yaml.safe_load((repo / "recipes" / "police" / "recipe.yaml").read_text(encoding="utf-8"))
    )


@pytest.fixture(scope="module")
def baseline(repo):
    return plan_dump(repo)


def each_model_lists(recipe: dict) -> frozenset[str]:
    """레시피의 each_model 이 가리키는 config 목록 경로(예: base_model.candidates). 값이 모델 등록부의 이름이라 임의 원소를 붙이면 로드가 거부한다."""
    return frozenset(
        r["each_model"]["list"]
        for sd in recipe["stages"].values()
        for r in sd.get("runs") or []
        if isinstance(r.get("each_model"), dict)
    )


def perturb(v, skip: frozenset[str] = frozenset(), _at: str = ""):
    """값의 꼴을 지키며 바꾼다(문자열 + 표지, 수 +1, 참거짓 뒤집기, 문자열 목록 + 원소, 매핑은 재귀).

    `skip` 의 경로(each_model 목록)는 건드리지 않는다 — 등록부에 없는 이름이 들어가면 시험이 의도한 「소유 단계 밖이 안 변함」이 아니라 로드 거부를 보게 된다.
    """
    if _at in skip:
        return v
    if isinstance(v, bool):
        return not v
    if isinstance(v, int):
        return v + 1
    if isinstance(v, float):
        return v + 0.5
    if isinstance(v, str):
        return v + "_fx"
    if isinstance(v, list):
        return [*v, "fx"] if v and all(isinstance(x, str) for x in v) else v
    if isinstance(v, dict):
        return {k: perturb(x, skip, f"{_at}.{k}" if _at else k) for k, x in v.items()}
    return v


def with_file(path: Path, new_text: str):
    """파일 내용을 바꿔 두고 돌려주는 컨텍스트(끝나면 원래대로)."""

    class _Ctx:
        def __enter__(self):
            self.orig = path.read_text(encoding="utf-8")
            path.write_text(new_text, encoding="utf-8")

        def __exit__(self, *a):
            path.write_text(self.orig, encoding="utf-8")

    return _Ctx()


# ═══════════════════ FX1 — 뒷단계 설정 파일 값 ═══════════════════
@pytest.mark.parametrize(
    "cfg_file", ["clean.yaml", "mix.yaml", "cpt.yaml", "holdout.yaml", "eval.yaml", "convert.yaml"]
)
def test_fx1_changing_a_later_stages_config_file_never_changes_any_run_outside_that_stage_and_its_descendants(
    repo, graph, baseline, model_lists, cfg_file
):
    stage_tool, deps = graph
    p = repo / "recipes" / "police" / "config" / cfg_file
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    with with_file(
        p, yaml.safe_dump(perturb(doc, model_lists), allow_unicode=True, sort_keys=False)
    ):
        after = plan_dump(repo)
    free = set(stage_tool) - downstream_closure(OWNER_STAGES[cfg_file], deps)
    moved = changed_stages(baseline, after) & free
    assert not moved, (
        f"{cfg_file} 의 값만 바꿨는데 소유 단계 밖(앞·무관) 단계 {sorted(moved)} 의 run_key/base_key 가 바뀜 — 앞단계가 뒷단계 설정을 읽는 되먹임. 위치는 FX5 가 run 단위로 알림"
    )


def test_fx1_control_eval_yaml_owner_stages_are_exactly_those_that_move_when_the_baseline_list_changes(
    repo, graph, baseline
):
    """음성 대조 ②(단계 3): baseline.matrix 에서 이름 하나를 빼면(등록부에 있는 이름만 남음) 그 목록을 each_model 로 읽는
    fetch_models·model_import 의 run 이 바뀐다 — OWNER_STAGES["eval.yaml"] 가 그 둘을 소유로 적은 근거. 소유 목록에서 빼면 이 시험이 실패한다."""
    stage_tool, deps = graph
    p = repo / "recipes" / "police" / "config" / "eval.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert len(doc["baseline"]["matrix"]) >= 2
    doc["baseline"]["matrix"] = doc["baseline"]["matrix"][:-1]
    with with_file(p, yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)):
        after = plan_dump(repo)
    moved = changed_stages(baseline, after)
    assert {"fetch_models", "model_import"} <= moved, (
        f"기준점 목록을 줄였는데 움직인 단계 {sorted(moved)}"
    )
    owned = downstream_closure(OWNER_STAGES["eval.yaml"], deps)
    assert moved <= owned, (
        f"소유 단계(와 후손) 밖에서 움직임: {sorted(moved - owned)} — OWNER_STAGES['eval.yaml'] 갱신 필요"
    )


def test_fx1_control_changing_the_earlier_stages_own_config_changes_its_keys(repo, graph, baseline):
    """음성 대조 ①: 앞단계(register) 자신의 설정(ingest.yaml)을 흔들면 그 단계 키가 바뀐다 — 덤프가 값을 보고 있다."""
    p = repo / "recipes" / "police" / "config" / "ingest.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    with with_file(p, yaml.safe_dump(perturb(doc), allow_unicode=True, sort_keys=False)):
        after = plan_dump(repo)
    assert "register" in changed_stages(baseline, after)


# ─── 합성 stub 저장소(make → evaluate): 뒷단계가 설정을 읽어도 앞단계는 안 변함 ───
def stub_world(tmp_path, name="stub"):
    root = smoke.make_repo(tmp_path, name=name)
    rd = smoke.recipe_dir(root)
    s = (rd / "recipe.yaml").read_text(encoding="utf-8")
    anchor = '      - id: easy\n        enabled_by: stub.enabled\n        consumes: {suite: "art://stub-a/items-easy@gate_passed"}'
    assert anchor in s
    (rd / "recipe.yaml").write_text(
        s.replace(anchor, anchor + "\n        params_from_config: {limit: stub.eval_n}", 1),
        encoding="utf-8",
    )
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    cfg["stub"]["eval_n"] = 5
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    assert smoke.pmodel(root, "run", "make", "--run", "easy", "--json").rc == 0
    return root


def test_fx1_stub_later_stage_config_changes_only_the_later_stage(tmp_path):
    root = stub_world(tmp_path)
    base = plan_dump(root)
    rd = smoke.recipe_dir(root)
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    cfg["stub"]["eval_n"] = 6
    with with_file(rd / "config.yaml", yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False)):
        after = plan_dump(root)
    assert changed_stages(base, after) == {"evaluate"}, changed_stages(base, after)
    assert {k: v for k, v in base.items() if k.startswith("make/")} == {
        k: v for k, v in after.items() if k.startswith("make/")
    }


# ═══════════════════ FX2 — 뒷 도구의 tool.toml·src ═══════════════════
def shake_tool(root: Path, tool: str) -> None:
    """도구 하나를 흔든다: tool.toml 의 contract_version +1, src 의 .py 하나 끝에 주석 한 줄."""
    tt = root / "tools" / tool / "tool.toml"
    s = tt.read_text(encoding="utf-8")
    new = re.sub(
        r"(?m)^(contract_version\s*=\s*)(\d+)", lambda m: f"{m[1]}{int(m[2]) + 1}", s, count=1
    )
    assert new != s, f"{tool}: contract_version 줄을 못 찾음"
    tt.write_text(new, encoding="utf-8")
    py = sorted(
        p
        for p in (root / "tools" / tool / "src").rglob("*.py")
        if "_vendor" not in p.parts and p.name != "__init__.py"
    )[0]
    py.write_text(
        py.read_text(encoding="utf-8") + "\n# fx: 소스 지문을 바꾸는 한 줄\n", encoding="utf-8"
    )


def src_digest(root: Path, tool: str) -> str:
    from pmodel_core import manifest as M

    return M.tree_digest([root / "tools" / tool / "src"], root)


def all_tools(root: Path) -> list[str]:
    return sorted(p.parent.name for p in (root / "tools").glob("*/tool.toml"))


@pytest.mark.parametrize("later", sorted({b for bs in LATER.values() for b in bs}))
def test_fx2_changing_a_later_tool_never_changes_earlier_tools_digest_or_plans(
    tmp_path, shared_tools, graph, baseline, later
):
    stage_tool, deps = graph
    root = U.repo_copy(tmp_path, "r", shared_tools)
    earlier = sorted(a for a, bs in LATER.items() if later in bs)
    before = {a: src_digest(root, a) for a in earlier}
    later_before = src_digest(root, later)
    shake_tool(root, later)
    assert src_digest(root, later) != later_before, (
        "흔들기가 효과 없음(뒤 도구 자신의 지문이 안 바뀜)"
    )
    assert {a: src_digest(root, a) for a in earlier} == before, (
        f"{later} 를 바꿨더니 앞 도구 {earlier} 의 source 지문이 바뀜(소스 범위가 겹침)"
    )
    after = plan_dump(root)
    free = set(stage_tool) - downstream_closure(
        [s for s, t in stage_tool.items() if t == later], deps
    )
    moved = changed_stages(baseline, after) & free
    assert not moved, f"{later} 도구만 바꿨는데 단계 {sorted(moved)} 의 run_key/base_key 가 바뀜"
    stages_of_earlier = {s for s, t in stage_tool.items() if t in earlier}
    assert not (changed_stages(baseline, after) & stages_of_earlier)


@pytest.mark.parametrize(
    ("tool", "stage"), [("ingest", "register"), ("pdf2md", "pilot_pdf")]
)  # D2-0459 ④: ckpt 의 입력 없는 단계 tiny_init 은퇴(건너뜀 = run_key 없음) — 다른 입력 없는 켜진 단계(pdf2md 표본)로
def test_fx2_control_changing_the_tool_itself_changes_its_digest_and_its_stage_keys(
    tmp_path, shared_tools, baseline, tool, stage
):
    """음성 대조 ①: 앞 도구 자신을 흔들면 source 지문과 그 단계 키가 바뀐다."""
    root = U.repo_copy(tmp_path, "r", shared_tools)
    d0 = src_digest(root, tool)
    shake_tool(root, tool)
    assert src_digest(root, tool) != d0
    assert stage in changed_stages(baseline, plan_dump(root))


def test_fx2_every_tools_source_range_is_its_own_tree_only():
    for t in all_tools(ROOT):
        inc = tomllib.loads((ROOT / "tools" / t / "tool.toml").read_text(encoding="utf-8"))[
            "source"
        ]["include"]
        # 소스 범위는 **자기 트리 안**이어야 한다(다른 도구·공용 변경이 이 도구의 지문을 바꾸지 않게). 코드 `src` 는 꼭 들고,
        # 생성 도구는 skill 폴더(`tools/<도구>/skills` — 생성 공통 §G6.5, 단계 2 에선 `pack`)를 더 든다.
        assert f"tools/{t}/src" in inc and all(
            i == f"tools/{t}/src" or i.startswith(f"tools/{t}/") and ".." not in i.split("/")
            for i in inc
        ), f"{t}: 소스 범위가 자기 트리 밖을 포함함 {inc} — 다른 도구 변경이 이 도구의 지문을 바꿈"


def test_fx2_ingest_golden_derivation_key_and_content_ids_survive_changes_in_every_other_tool(
    tmp_path, shared_tools
):
    def run(root: Path, tag: str):
        rd = root / "recipes" / "police"
        corpus = X16.put(tmp_path / f"corpus_{tag}", D16.build_civil(rd))
        out = tmp_path / f"out_{tag}"
        args = [
            "--recipe",
            str(rd),
            "--out",
            str(out),
            "--source",
            "aihub_civil",
            "--sample",
            "files:1",
        ]
        r = G.run_register(
            corpus,
            out,
            tmp_path / f"w_{tag}",
            recipe=rd,
            args=args,
            src=root / "tools" / "ingest" / "src",
        )
        assert r.returncode == 0, r.stdout[-800:]
        return U.ids_of(U.arts_of(out, "aihub_civil"))

    base = U.repo_copy(tmp_path, "base", shared_tools)
    shaken = U.repo_copy(tmp_path, "shaken", shared_tools)
    for t in all_tools(shaken):
        if t != "ingest":
            shake_tool(shaken, t)
    ids_base, ids_shaken = run(base, "b"), run(shaken, "s")
    assert ids_base == ids_shaken, (
        "다른 도구들만 바꿨는데 ingest 산출물의 content_id·derivation_key 가 달라짐"
    )
    own = U.repo_copy(tmp_path, "own", shared_tools)
    shake_tool(own, "ingest")
    ids_own = run(own, "o")
    assert {k: v[0] for k, v in ids_own.items()} == {k: v[0] for k, v in ids_base.items()}, (
        "내용(content_id)은 같아야 함"
    )
    assert {k: v[1] for k, v in ids_own.items()} != {k: v[1] for k, v in ids_base.items()}, (
        "음성 대조 — 자기 도구를 흔들었는데 derivation_key 가 안 바뀜"
    )


# ═══════════════════ FX3 — types.toml 의 뒷단계 소비 요구 ═══════════════════
def tool_types(tool: str) -> list[str]:
    t = tomllib.loads((ROOT / "tools" / tool / "tool.toml").read_text(encoding="utf-8"))
    return [p["type"] for p in t.get("produces", [])]


def shake_types(core: Path, types: list[str]) -> None:
    """types.toml 의 그 종류들에 새 requires 한 줄(없으면 requires 를 새로)·새 enum 한 줄을 더한다(더하기만)."""
    tp = core / "pmodel_core" / "spec" / "types.toml"
    s = tp.read_text(encoding="utf-8")
    for ty in types:
        m = re.search(rf"(?m)^\[types\.{re.escape(ty)}\][^\n]*\n", s)
        assert m, f"types.toml 에 {ty} 가 없음"
        end = re.search(r"(?m)^\[", s[m.end() :])
        block = s[m.end() : m.end() + end.start()] if end else s[m.end() :]
        if re.search(r"(?m)^requires = \[", block):
            # 여러 줄 꼴(`requires = [` 줄바꿈)·한 줄 꼴(`requires = []`·`requires = ["a"]  # …`) 모두 — 여는 괄호 바로 뒤에
            # 끼워 넣는다(TOML 배열은 끝 쉼표 허용). 한 줄 꼴에 둘째 `requires` 를 더하면 중복 키로 타입 사전 전체를 못 읽음(감사 TT5)
            s = (
                s[: m.end()]
                + re.sub(r"(?m)^requires = \[", 'requires = ["zz.fx_probe", ', block, count=1)
                + s[m.end() + len(block) :]
            )
        else:
            s = s[: m.end()] + 'requires = ["zz.fx_probe"]\n' + s[m.end() :]
        s = re.sub(
            rf"(?m)^(\[types\.{re.escape(ty)}\.enums\][^\n]*)\n",
            r'\1\nzz_fx_probe = ["fx"]\n',
            s,
            count=1,
        )
    assert "zz.fx_probe" in s
    tp.write_text(s, encoding="utf-8")


def core_copy(tmp: Path, name: str) -> Path:
    dst = tmp / name
    shutil.copytree(
        ROOT / "packages" / "pmodel-core" / "src", dst, ignore=shutil.ignore_patterns("__pycache__")
    )
    return dst


@pytest.mark.parametrize("earlier", sorted(LATER))
def test_fx3_later_stages_consumption_requirements_do_not_move_earlier_keys(
    tmp_path, repo, graph, baseline, earlier
):
    stage_tool, deps = graph
    later_types = sorted({ty for b in LATER[earlier] for ty in tool_types(b)})
    assert later_types, f"{LATER[earlier]} 가 만드는 종류가 없음"
    core = core_copy(tmp_path, "core")
    shake_types(core, later_types)
    after = plan_dump(repo, core=str(core))
    mine = {s for s, t in stage_tool.items() if t == earlier}
    assert not (changed_stages(baseline, after) & mine), (
        f"뒷 도구 {LATER[earlier]} 의 종류 {later_types} 의 types.toml 요구만 바꿨는데 {earlier} 단계 키가 바뀜"
    )


def test_fx3_control_the_harness_sees_a_core_change_that_is_part_of_the_key(
    tmp_path, repo, baseline
):
    """음성 대조: 키 구성요소(RUN_RULES_VERSION)를 바꾼 spine 사본은 같은 비교에서 모든 계획 선 run 의 키가 바뀐다."""
    core = core_copy(tmp_path, "core_rules")
    f = core / "pmodel_core" / "recipe.py"
    t = f.read_text(encoding="utf-8")
    assert "RUN_RULES_VERSION = 1" in t
    f.write_text(t.replace("RUN_RULES_VERSION = 1", "RUN_RULES_VERSION = 2", 1), encoding="utf-8")
    assert "register" in changed_stages(baseline, plan_dump(repo, core=str(core)))


def test_fx3_golden_ingest_content_ids_survive_the_types_change_through_the_spine(
    tmp_path, shared_tools
):
    def spine_run(root: Path, core: str | None):
        rd = root / "recipes" / "police"
        X16.put(root / "corpus", D16.build_civil(rd))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
        if core:
            env["PYTHONPATH"] = core
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_core.cli",
                "run",
                "register",
                "--run",
                "aihub_civil",
                "--sample",
                "files:1",
                "--json",
            ],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert p.returncode == 0, p.stdout[-800:]
        return {k: v[0] for k, v in U.ids_of(U.arts_of(root / "out", "aihub_civil")).items()}

    base = spine_run(U.repo_copy(tmp_path, "g0", shared_tools), None)
    core = core_copy(tmp_path, "core_g")
    shake_types(core, sorted({ty for b in LATER["ingest"] for ty in tool_types(b)}))
    assert spine_run(U.repo_copy(tmp_path, "g1", shared_tools), str(core)) == base


# ═══════════════════ FX4 — 앞 run 상태 「끝남」 유지(합성 stub) ═══════════════════
def make_states(root: Path, core: str | None = None) -> dict[str, str]:
    r = smoke.pmodel(
        root,
        "status",
        "--stage",
        "make",
        "--json",
        extra_env={"PYTHONPATH": os.pathsep.join([core, str(smoke.NETBLOCK)])} if core else None,
    )
    assert r.rc == 0, str(r)
    return {x["run_id"]: x["state"] for st in r.doc["result"]["stages"] for x in st["runs"]}


@pytest.fixture
def stub(tmp_path):
    root = smoke.make_repo(tmp_path, name="fx4")
    assert smoke.pmodel(root, "run", "make", "--json").rc == 0
    states = make_states(root)
    assert set(states.values()) == {"done"}, states
    return root


def test_fx4_later_tool_config_and_types_changes_leave_earlier_runs_finished(stub, tmp_path):
    root = stub
    shake_tool(root, "stub-b")  # 뒤 도구(evaluate)
    assert make_states(root) == {"easy": "done", "main": "done", "gate": "done", "final": "done"}, (
        "뒤 도구를 바꿨더니 앞 run 이 낡음"
    )
    rd = smoke.recipe_dir(root)
    cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
    cfg["gates_tiny"]["accuracy_advisory"] = 0.6  # 뒷단계(evaluate)의 게이트 기준
    (rd / "config.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    assert set(make_states(root).values()) == {"done"}, (
        "뒷단계 게이트 설정을 바꿨더니 앞 run 이 낡음"
    )
    core = core_copy(tmp_path, "core4")
    shake_types(core, ["smoke_results", "smoke_bundle"])
    assert set(make_states(root, str(core)).values()) == {"done"}, (
        "뒷단계 종류의 types.toml 요구를 바꿨더니 앞 run 이 낡음"
    )


def test_fx4_control_changing_the_earlier_tool_itself_makes_its_runs_stale(stub):
    """음성 대조 ①: 앞 도구(stub-a) 소스를 바꾸면 그 run 은 「끝남」이 아니게 된다 — 상태 판정이 지문을 보고 있다."""
    root = stub
    py = next((root / "tools" / "stub-a" / "src").rglob("cli.py"))
    py.write_text(py.read_text(encoding="utf-8") + "\n# fx\n", encoding="utf-8")
    assert "done" not in set(make_states(root).values()), make_states(root)


# ═══════════════════ FX5 — 되먹임 정적 검사 ═══════════════════
_MISSING = object()


def _walk(doc, parts):
    node = doc
    for part in parts:
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return _MISSING
    return node


def owner_file_of(cfg_key: str, recipe_dir: Path) -> str | None:
    """설정 점 경로의 **잎이 실제로 있는 파일**(공통 config.yaml = None). 매핑이 여러 파일에 걸쳐도(sources·convert·replay) 각 파일에서 경로를 끝까지 따라가 찾는다."""
    parts = cfg_key.split(".")
    for p in [recipe_dir / "config.yaml", *sorted((recipe_dir / "config").glob("*.yaml"))]:
        if _walk(yaml.safe_load(p.read_text(encoding="utf-8")) or {}, parts) is not _MISSING:
            return None if p.name == "config.yaml" else p.name
    return None


def feedback_problems(recipe_dir: Path) -> list[str]:
    recipe = yaml.safe_load((recipe_dir / "recipe.yaml").read_text(encoding="utf-8"))
    _tools, deps = stage_graph(recipe)
    bad = []
    for st, sd in recipe["stages"].items():
        for r in sd.get("runs") or []:
            for param, key in (r.get("params_from_config") or {}).items():
                f = owner_file_of(str(key), recipe_dir)
                owners = OWNER_STAGES.get(f or "", [])
                if f and st not in owners and any(o in descendants(st, deps) for o in owners):
                    bad.append(
                        f"{st}/{r['id']}: {param} ← {key} ({f} 는 뒷단계 {sorted(set(owners) & descendants(st, deps))} 소유)"
                    )
    return bad


def test_fx5_no_run_reads_a_config_file_owned_by_a_later_stage():
    probs = feedback_problems(U.REAL)
    assert not probs, (
        f"되먹임 {len(probs)}건(앞단계 run 이 뒷단계가 소유한 설정 파일을 읽음 — 그 설정이 바뀌면 앞단계 키가 바뀜):\n"
        + "\n".join(probs[:12])
    )


def test_fx5_negative_control_a_synthetic_recipe_with_a_late_key_in_an_early_run_is_caught(
    tmp_path,
):
    rd = tmp_path / "police"
    shutil.copytree(U.REAL, rd, ignore=shutil.ignore_patterns("config.local.yaml"))
    r = yaml.safe_load((rd / "recipe.yaml").read_text(encoding="utf-8"))
    r["stages"]["holdout_ids"]["runs"][0].setdefault("params_from_config", {})["probe"] = (
        "clean.pii_mask"  # pbench 앞 run 이 prep(clean.yaml, 후손 단계) 설정을 읽음
    )
    (rd / "recipe.yaml").write_text(
        yaml.safe_dump(r, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    probs = feedback_problems(rd)
    assert any(p.startswith("holdout_ids/") and "clean.pii_mask" in p for p in probs), probs
    # 대조군: 앞(소유 단계) 설정을 뒷단계가 읽는 것은 허용
    r2 = yaml.safe_load((U.REAL / "recipe.yaml").read_text(encoding="utf-8"))
    r2["stages"]["clean"]["runs"][0].setdefault("params_from_config", {})["probe"] = "qa.collect"
    (rd / "recipe.yaml").write_text(
        yaml.safe_dump(r2, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    assert not any("clean/" in p and "qa.collect" in p for p in feedback_problems(rd)), (
        "뒤가 앞 소유 설정을 읽는 것까지 막음"
    )


def move_leaf(recipe_dir: Path, key: str, to_file: str) -> None:
    """설정 잎 하나를 다른 config/*.yaml 로 옮긴다(키 경로 그대로) — 합성 사본 만들기용."""
    parts = key.split(".")
    files = sorted((recipe_dir / "config").glob("*.yaml"))
    src = next(
        p
        for p in files
        if _walk(yaml.safe_load(p.read_text(encoding="utf-8")) or {}, parts) is not _MISSING
    )
    sdoc = yaml.safe_load(src.read_text(encoding="utf-8"))
    node = sdoc
    for part in parts[:-1]:
        node = node[part]
    val = node.pop(parts[-1])
    src.write_text(yaml.safe_dump(sdoc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    dst = recipe_dir / "config" / to_file
    ddoc = yaml.safe_load(dst.read_text(encoding="utf-8"))
    node = ddoc
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = val
    dst.write_text(yaml.safe_dump(ddoc, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_fx5_owner_is_the_file_where_the_leaf_really_is_even_when_a_mapping_spans_files(tmp_path):
    rd = tmp_path / "police"
    shutil.copytree(U.REAL, rd, ignore=shutil.ignore_patterns("config.local.yaml"))
    assert owner_file_of("sources.use.hf_dolly15k", rd) is None  # 공통 파일
    assert (
        owner_file_of("sources.full_run_approval.hf_dolly15k", rd) == "ingest.yaml"
    )  # 같은 sources 매핑의 다른 파일 몫
    leaf = "convert.amend_tags"
    where = owner_file_of(leaf, rd)
    assert where is not None
    other = "clean.yaml" if where != "clean.yaml" else "mix.yaml"
    move_leaf(rd, leaf, other)
    assert owner_file_of(leaf, rd) == other, (
        "잎을 옮겼는데 주인 판정이 옛 파일(최상위 절·이름 순 첫 파일)을 따름"
    )


def test_fx5_negative_control_moving_a_feedback_leaf_back_to_a_later_stages_file_is_caught(
    tmp_path,
):
    """음성 대조: 되먹임 잎(register 가 읽는 `convert.amend_tags`·`replay.augmentation_types_allowed`)을 뒤 단계 소유 파일로 되돌린 사본은 FX5 에 걸린다."""
    rd = tmp_path / "police"
    shutil.copytree(U.REAL, rd, ignore=shutil.ignore_patterns("config.local.yaml"))
    for key, later_file in (
        ("convert.amend_tags", "convert.yaml"),
        ("replay.augmentation_types_allowed", "mix.yaml"),
    ):
        if owner_file_of(key, rd) != later_file:
            move_leaf(rd, key, later_file)
    probs = feedback_problems(rd)
    assert any("register/law" in p and "convert.amend_tags" in p for p in probs) and any(
        "replay.augmentation_types_allowed" in p for p in probs
    ), probs


# ═══════════════════ FX6 — 도구 쓰기 자리·도구끼리 import ═══════════════════
WRITE = re.compile(
    r"write_text|write_bytes|\.open\([^)]*[\"'][wax]|mkdir|shutil\.(copy|move|rmtree)|os\.(replace|rename|remove)|unlink|rmtree|json\.dump\(|\.touch\("
)


def write_import_problems(tools_dir: Path, stage_tool: dict[str, str]) -> list[str]:
    names = sorted(p.parent.name for p in tools_dir.glob("*/tool.toml"))
    bad = []
    for t in names:
        others = [o for o in names if o != t]
        other_stages = [s for s, tt in stage_tool.items() if tt != t]
        for f in sorted((tools_dir / t / "src").rglob("*.py")):
            text = f.read_text(encoding="utf-8")
            for o in others:
                if re.search(
                    rf"(?m)^\s*(from|import)\s+pmodel_{re.escape(o.replace('-', '_'))}\b", text
                ):
                    bad.append(f"{f.relative_to(tools_dir)}: 다른 도구 pmodel_{o} 를 import")
            for n, line in enumerate(text.splitlines(), 1):
                if not WRITE.search(line):
                    continue
                for o in others:
                    if re.search(rf"[\"'/]{re.escape(o)}[\"'/]", line) and re.search(
                        r"output|out_dir|out\b|_runs", line
                    ):
                        bad.append(
                            f"{f.relative_to(tools_dir)}:{n}: 다른 도구 {o} 의 출력 자리에 씀 — {line.strip()[:100]}"
                        )
                    if "_runs" in line:
                        for s in other_stages:
                            if re.search(rf"[\"'/]{re.escape(s)}[\"'/]", line):
                                bad.append(
                                    f"{f.relative_to(tools_dir)}:{n}: 다른 단계 {s} 의 실행 기록 자리에 씀 — {line.strip()[:100]}"
                                )
    return bad


def test_fx6_no_tool_writes_into_another_tools_output_or_runs_dir_and_none_imports_another():
    stage_tool, _ = stage_graph(
        yaml.safe_load((U.REAL / "recipe.yaml").read_text(encoding="utf-8"))
    )
    probs = write_import_problems(ROOT / "tools", stage_tool)
    assert not probs, "\n".join(probs[:12])


def test_fx6_negative_control_a_synthetic_tool_that_writes_into_another_tools_place_is_caught(
    tmp_path,
):
    for name in ("alpha", "beta"):
        (tmp_path / name / "src" / f"pmodel_{name}").mkdir(parents=True)
        (tmp_path / name / "tool.toml").write_text(f'[tool]\nname = "{name}"\n', encoding="utf-8")
    (tmp_path / "alpha" / "src" / "pmodel_alpha" / "w.py").write_text(
        'def f(output):\n    (output / "beta" / "x").write_text("1")\n', encoding="utf-8"
    )
    (tmp_path / "beta" / "src" / "pmodel_beta" / "r.py").write_text(
        "import pmodel_alpha\n", encoding="utf-8"
    )
    (tmp_path / "alpha" / "src" / "pmodel_alpha" / "w2.py").write_text(
        'def g(run):\n    (run / "_runs" / "stage_b" / "s.json").write_text("{}")\n',
        encoding="utf-8",
    )
    probs = write_import_problems(tmp_path, {"stage_a": "alpha", "stage_b": "beta"})
    assert (
        any("beta 의 출력 자리에 씀" in p for p in probs)
        and any("pmodel_alpha 를 import" in p for p in probs)
        and any("stage_b 의 실행 기록 자리" in p for p in probs)
    ), probs
    # 대조군: 자기 자리에 쓰는 도구는 안 걸림
    (tmp_path / "alpha" / "src" / "pmodel_alpha" / "w.py").write_text(
        'def f(output):\n    (output / "alpha" / "x").write_text("1")\n', encoding="utf-8"
    )
    (tmp_path / "alpha" / "src" / "pmodel_alpha" / "w2.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "beta" / "src" / "pmodel_beta" / "r.py").write_text("x = 1\n", encoding="utf-8")
    assert write_import_problems(tmp_path, {"stage_a": "alpha", "stage_b": "beta"}) == []
