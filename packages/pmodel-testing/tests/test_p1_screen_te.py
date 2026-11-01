# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문장, 변이 사본 안에서 늦게 import
"""막힌 곳 고침 회차(spine.md §5.21 ①②③ — 시험 기준 UX1·UX2·UX3) 계약 시험(test-engineer).

UX1: 도구의 사전 점검이 실패하면 세 줄 화면에 도구가 낸 **메시지**가 나오고(항목 이름은 `--json` 에만).
UX2: 「다음 명령」이 권하는 표본 옵션은 그 도구 `[parameters]` 에 있는 것뿐(`--sample` 은 `sample` 이 있는 도구만, `rows:` 는 `rows_per_file` 을 받는 도구만, `--limit` 은 `limit` 이 있는 도구만).
UX3: 화면 한 줄은 가로 300자에서 잘리고 「… (전체는 `--json`)」 가 붙으며 `--json` 은 전체.
합성 도구(stub-a·stub-b)와 저장소 레시피의 `status --json` 으로 CLI 끝까지 본다. 기대값은 이 파일이 문안에서 따로 정한다.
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

import yaml
from pmodel_testing import smoke

ROOT = Path(__file__).resolve().parents[3]
CORE_SRC = ROOT / "packages" / "pmodel-core" / "src"
CUT = 300
MARK = "전체는 `--json`"


def mutated_core(tmp: Path, rel: str, old: str, new: str) -> str:
    dst = tmp / "core_src"
    shutil.copytree(CORE_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    f = dst / "pmodel_core" / rel
    t = f.read_text(encoding="utf-8")
    assert old in t, f"{rel} 의 해당 줄이 바뀜 — 변이를 새로 지어야 함: {old[:60]!r}"
    f.write_text(t.replace(old, new, 1), encoding="utf-8")
    return os.pathsep.join([str(dst), str(smoke.NETBLOCK)])


# ═══════════════════ UX1 — 사전 점검 실패의 사유가 화면에 ═══════════════════
def _precheck_failure(tmp_path, *, name="repo"):
    root = smoke.make_repo(tmp_path, name=name)
    shutil.rmtree(root / "corpus")  # 도구의 사전 점검 항목 inputs.globs_resolve 가 실패
    return root


def test_ux1_precheck_failure_shows_the_tools_message_on_screen_and_the_item_name_only_in_json(
    tmp_path,
):
    root = _precheck_failure(tmp_path)
    scr = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only")
    assert scr.rc == 2, str(scr)
    assert "에 맞는 파일이 없다" in scr.stdout, (
        "화면에 도구가 낸 사전 점검 메시지(어느 글로브에 파일이 없는지)가 없음:\n" + scr.stdout
    )
    assert "inputs.globs_resolve" not in scr.stdout, (
        "항목 이름은 --json 에만 — 화면에 내부 이름이 나옴"
    )
    assert "도구가 자세한 내용을 남기지 않음" not in scr.stdout, (
        "도구가 사유를 냈는데 화면은 「남기지 않음」이라고 함"
    )
    js = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only", "--json")
    assert js.rc == 2 and "inputs.globs_resolve" in json.dumps(js.doc, ensure_ascii=False), (
        "--json 에는 항목 이름이 있어야 함"
    )


def test_ux1_control_a_passing_precheck_shows_no_problem_block(tmp_path):
    root = smoke.make_repo(tmp_path)
    scr = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only")
    assert scr.rc == 0 and "[문제]" not in scr.stdout and "에 맞는 파일이 없다" not in scr.stdout, (
        str(scr)
    )


# ═══════════════════ UX2 — 다음 명령은 도구가 받는 표본 옵션만 ═══════════════════
def tool_params(tool_dir: Path) -> dict:
    return tomllib.loads((tool_dir / "tool.toml").read_text(encoding="utf-8")).get("parameters", {})


def stage_tools(recipe_yaml: Path) -> dict[str, str]:
    rec = yaml.safe_load(recipe_yaml.read_text(encoding="utf-8"))
    return {st: sd["tool"] for st, sd in rec["stages"].items()}


def sample_problems(text: str, stage_tool: dict[str, str], params_of) -> list[str]:
    """글 안의 모든 `pmodel run <단계> … --sample/--limit …` 명령이 그 단계 도구의 [parameters] 에 맞는지."""
    bad = []
    for m in re.finditer(r"pmodel run (\S+)([^\"\\\n]*)", text):
        stage, rest = m.group(1), m.group(2)
        tool = stage_tool.get(stage)
        if tool is None:
            continue
        params = params_of(tool)
        s = re.search(r"--sample (\S+)", rest)
        if s:
            if "sample" not in params:
                bad.append(f"{m.group(0).strip()} — {tool} 는 sample 파라미터가 없음")
            elif "rows:" in s.group(1) and "rows_per_file" not in json.dumps(
                params["sample"], ensure_ascii=False
            ):
                bad.append(f"{m.group(0).strip()} — {tool} 의 sample 은 rows 를 받지 않음")
        if re.search(r"--limit\b", rest) and "limit" not in params:
            bad.append(f"{m.group(0).strip()} — {tool} 는 limit 파라미터가 없음")
    return bad


def _stub_world(tmp_path, name="ux2", env=None):
    root = smoke.make_repo(tmp_path, name=name)
    assert smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env).rc == 0
    rec = stage_tools(smoke.recipe_dir(root) / "recipe.yaml")
    return root, rec, lambda t: tool_params(root / "tools" / t)


def test_ux2_stub_limit_only_tool_is_never_told_to_use_sample(tmp_path):
    root, rec, params_of = _stub_world(tmp_path)
    assert "sample" not in params_of("stub-b") and "limit" in params_of("stub-b")
    out = smoke.pmodel(root, "run", "evaluate", "--json")
    assert out.rc == 0
    cmds = re.findall(r"pmodel run [^\"\\\n]*", json.dumps(out.doc, ensure_ascii=False))
    assert any("--limit" in c for c in cmds), f"파일럿 안내가 안 나옴: {cmds}"
    assert not sample_problems(json.dumps(out.doc, ensure_ascii=False), rec, params_of), (
        sample_problems(json.dumps(out.doc, ensure_ascii=False), rec, params_of)
    )


def test_ux2_repository_recipe_status_and_next_suggest_only_declared_sample_options(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tools" / "ingest" / "tests"))
    import v17_lib as U

    tools = U.copy_tools(tmp_path / "tools")
    root = U.repo_copy(tmp_path, "r", tools)
    rec = stage_tools(root / "recipes" / "police" / "recipe.yaml")
    seen = 0
    for args in (
        ("status", "--json"),
        ("next", "--json"),
        ("show", "--approval-lines", "register", "--json"),
    ):
        p, doc = U.spine(root, *args)
        assert p.returncode in (0, 1), p.stdout[-400:]
        txt = json.dumps(doc, ensure_ascii=False)
        seen += len(re.findall(r"--sample|--limit", txt))
        bad = sample_problems(txt, rec, lambda t: tool_params(root / "tools" / t))
        assert not bad, bad[:3]
    assert seen >= 10, "표본 안내가 거의 안 나와 이 시험이 아무것도 보지 못함"


def test_ux2_negative_control_a_spine_that_always_says_sample_is_caught(tmp_path):
    """음성 대조: 파일럿 안내가 도구와 상관없이 `--sample` 만 쓰는 spine 사본은 limit 전용 도구에 `--sample` 을 권해 위 판정이 걸린다."""
    pp = mutated_core(
        tmp_path,
        "runner.py",
        'return {"sample": {"files": n}} if "sample" in bundle.tools[bundle.stage(stage)["tool"]].parameters else {"limit": n}',
        'return {"sample": {"files": n}}',
    )
    root = smoke.make_repo(tmp_path, name="neg")
    assert smoke.pmodel(root, "run", "make", "--run", "easy", "--json").rc == 0
    out = smoke.pmodel(root, "run", "evaluate", "--json", extra_env={"PYTHONPATH": pp})
    rec = stage_tools(smoke.recipe_dir(root) / "recipe.yaml")
    assert sample_problems(
        json.dumps(out.doc, ensure_ascii=False), rec, lambda t: tool_params(root / "tools" / t)
    ), "변이가 효과 없음 — 시험이 안내의 옵션을 보고 있지 않음"


def test_ux2_oracle_flags_rows_for_a_tool_that_does_not_take_rows():
    params = {"x": {"sample": {"type": "object", "doc": "files 만"}}}
    assert sample_problems("pmodel run s --run a --sample files:1,rows:5", {"s": "x"}, params.get)
    assert not sample_problems("pmodel run s --run a --sample files:1", {"s": "x"}, params.get)
    assert sample_problems("pmodel run s --limit 3", {"s": "x"}, params.get)


# ═══════════════════ UX3 — 화면 한 줄 300자 ═══════════════════
def screen_problems(screen: str, full_message: str) -> list[str]:
    bad = []
    head = full_message[:60]
    lines = [ln for ln in screen.splitlines() if head in ln]
    if not lines:
        return ["문제 메시지의 앞부분이 화면에 없음"]
    for ln in lines:
        if len(ln) > CUT + len(f"… ({MARK})") + 8:
            bad.append(f"화면 줄이 {len(ln)}자")
        if len(full_message) > CUT and MARK not in ln:
            bad.append("자른 줄에 「… (전체는 `--json`)」 표시가 없음")
    return bad


def test_ux3_long_screen_lines_are_cut_with_a_marker_and_json_keeps_the_full_text(tmp_path):
    root = _precheck_failure(
        tmp_path, name="d" * 200
    )  # 저장소 경로가 길어 사유·로그 경로 줄이 300자를 넘음
    scr = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only")
    js = smoke.pmodel(root, "run", "make", "--run", "easy", "--precheck-only", "--json")
    full = max((p.get("message", "") for p in js.doc["problems"]), key=len)
    assert len(full) > CUT, "시험 준비 오류 — 긴 메시지가 만들어지지 않음"
    assert not screen_problems(scr.stdout, full), screen_problems(scr.stdout, full)
    assert ("d" * 200) in json.dumps(js.doc, ensure_ascii=False), (
        "--json 은 전체(긴 경로가 그대로)여야 함"
    )
    over = [ln for ln in scr.stdout.splitlines() if len(ln) > CUT + 40]
    assert not over, f"화면에 300자를 크게 넘는 줄 {len(over)}개(최장 {max(map(len, over))}자)"


def test_ux3_status_screen_lines_stay_short_for_the_repository_recipe(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tools" / "ingest" / "tests"))
    import v17_lib as U

    tools = U.copy_tools(tmp_path / "tools")
    root = U.repo_copy(tmp_path, "r", tools)
    p, _ = U.spine(root, "status")
    assert p.returncode in (0, 1)
    over = [ln for ln in p.stdout.splitlines() if len(ln) > CUT + 40]
    assert not over, (
        f"status 화면에 300자를 크게 넘는 줄 {len(over)}개(최장 {max(map(len, over))}자)"
    )


def test_ux3_oracle_requires_the_marker_and_the_cut():
    long_msg = "가" * 400
    assert screen_problems("무엇이: " + long_msg, long_msg)  # 안 자름
    assert screen_problems("무엇이: " + long_msg[:300] + "…", long_msg)  # 표시 없음
    assert not screen_problems("무엇이: " + long_msg[:250] + f"… ({MARK})", long_msg)
    assert not screen_problems("무엇이: 짧은 글", "짧은 글")


# ═══════════════════ 막힌 곳 고침 (b) — spine 음성 대조 다섯의 종단 고정(계약 문안 §5.18.2·§5.20③·§5.21 기준) ═══════════════════
def _py(tmp_path, rel, old, new):
    return {"PYTHONPATH": mutated_core(tmp_path, rel, old, new)}


def test_chain_next_commands_use_each_consumers_own_sample_option_not_a_copy_of_the_producers(
    tmp_path,
):
    """표본 사슬: 앞 단계(stub-a: --sample)를 표본으로 돌린 뒤 소비 단계(stub-b: --limit 만 받음)의 「다음 명령」은 그 도구가 받는 옵션이어야 한다 — 앞 단계 옵션을 복사하지 않음."""
    root = smoke.make_repo(tmp_path, name="chain")
    assert (
        smoke.pmodel(root, "run", "make", "--run", "easy", "--sample", "files:2", "--json").rc == 0
    )
    rec = stage_tools(smoke.recipe_dir(root) / "recipe.yaml")
    params_of = lambda t: tool_params(root / "tools" / t)  # noqa: E731
    got = smoke.pmodel(root, "status", "--stage", "make", "--json")
    txt = json.dumps(got.doc, ensure_ascii=False)
    cons = re.findall(r"pmodel run (?:evaluate|serve)[^\"\\\n]*", txt)
    assert cons and all("--limit" in c and "--sample" not in c for c in cons), cons
    assert not sample_problems(txt, rec, params_of)
    # 음성 대조: 앞 단계의 낸 옵션을 그대로 소비 단계 명령에 복사하는 spine 사본
    env = _py(tmp_path, "runner.py", "{_opt_for(bundle, s, _kin(det, True)[-1].plan)}", "{opt}")
    bad = smoke.pmodel(root, "status", "--stage", "make", "--json", extra_env=env)
    assert sample_problems(json.dumps(bad.doc, ensure_ascii=False), rec, params_of), (
        "변이가 효과 없음 — 시험이 소비 단계 옵션을 보고 있지 않음"
    )


def _wire_pilot_count(root, n: int | None):
    rd = smoke.recipe_dir(root)
    s = (rd / "recipe.yaml").read_text(encoding="utf-8")
    anchor = "        params_from_config: {score: stub.score, score_ci: stub.score_ci, access_tier: stub.tiers.main}"
    assert anchor in s
    if n is not None:
        (rd / "recipe.yaml").write_text(
            s.replace(anchor, "        sample_from_config: stub.pilot_n\n" + anchor, 1),
            encoding="utf-8",
        )
        cfg = yaml.safe_load((rd / "config.yaml").read_text(encoding="utf-8"))
        cfg["stub"]["pilot_n"] = n
        (rd / "config.yaml").write_text(
            yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )


def _pilot_next(root, env=None) -> str:
    out = smoke.pmodel(root, "run", "make", "--run", "main", "--json", extra_env=env)
    assert out.rc == 0, str(out)
    (a,) = [x for x in out.doc["alerts"] if x["code"] == "pilot_missing"]
    return a["next"]


def test_pilot_sample_count_comes_from_the_recipes_config_wiring_and_defaults_to_one_without_it(
    tmp_path,
):
    wired = smoke.make_repo(tmp_path, name="wired")
    _wire_pilot_count(wired, 7)
    assert _pilot_next(wired) == "pmodel run make --run main --sample files:7", (
        "표본 수가 설정(sample_from_config)에서 오지 않음"
    )
    plain = smoke.make_repo(
        tmp_path, name="plain"
    )  # 레시피 배선을 지운(없는) 경우 — 짐작이 아니라 계약의 기본값 1
    assert _pilot_next(plain) == "pmodel run make --run main --sample files:1"
    # 음성 대조: sample_from_config 를 무시하는 spine 사본은 배선이 있어도 1
    env = _py(
        tmp_path, "recipe.py", "v = cfg_get(bundle.config, key, None) if key else None", "v = None"
    )
    assert _pilot_next(wired, env) == "pmodel run make --run main --sample files:1", (
        "변이가 효과 없음 — 시험이 배선된 표본 수를 보고 있지 않음"
    )


def _approval_world(tmp_path):
    sys.path.insert(0, str(ROOT / "tools" / "ingest" / "tests"))
    import ingest_golden_lib as G
    import v9_lib as V
    import v17_lib as U

    tools = U.copy_tools(tmp_path / "tools")
    root = U.repo_copy(tmp_path, "r", tools)
    V.MK.build(
        root / "corpus", "hf_dolly15k", locations=G.sources_toml()["hf_dolly15k"]["location"]
    )
    return root


def _spine(root, *args, pythonpath: str | None = None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    if pythonpath:
        env["PYTHONPATH"] = pythonpath
    return subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_approval_lines_do_not_guess_a_sample_size_and_point_at_the_recommended_table(tmp_path):
    root = _approval_world(tmp_path)
    lines = _spine(root, "show", "--approval-lines", "register").stdout.splitlines()
    assert len(lines) >= 25 and all("표본 없음" in ln for ln in lines)
    assert not any("files:1" in ln for ln in lines), (
        "표본 크기를 모르면서 files:1 로 짐작한 줄이 있음"
    )
    assert all("tools/ingest/README.md" in ln for ln in lines), (
        "권장 표본 꼴을 적은 자리(README 표)를 가리켜야 함"
    )
    assert "표본으로 먼저 돌리기" in (ROOT / "tools" / "ingest" / "README.md").read_text(
        encoding="utf-8"
    ), "가리킨 자리에 표본 표가 없음"
    # 음성 대조: 표본 수를 모르는 run 도 files:1 로 짐작하는 spine 사본
    guess = 'elif p.run_id not in {r["id"] for r in bundle.stage(stage)["runs"] if r.get("sample_from_config")}:'
    pp = mutated_core(tmp_path, "runner.py", guess, "elif False:")
    assert (
        "files:1" in _spine(root, "show", "--approval-lines", "register", pythonpath=pp).stdout
    ), "변이가 효과 없음 — 시험이 짐작 여부를 보고 있지 않음"


def _drop_approval_wiring(root):
    rp = root / "recipes" / "police" / "recipe.yaml"
    s = rp.read_text(encoding="utf-8")
    i = s.index("id: hf_dolly15k")
    j = s.index("full_run_approval: sources.full_run_approval.hf_dolly15k", i)
    rp.write_text(s[: s.rfind("\n", 0, j)] + s[s.index("\n", j) :], encoding="utf-8")


def test_human_class_tool_refusal_puts_the_approval_slot_first_and_does_not_repeat_the_command(
    tmp_path,
):
    """레시피에서 승인 배선을 지우면 spine 이 승인 대기를 미리 못 알아 도구를 띄우고, 도구가 「승인 값 비었음」(사람 몫)으로 거부한다.
    그 화면은 값을 적을 자리(config.local.yaml 의 설정 키)를 줄 맨 앞에 두고(300자 자르기에 안 잘림), 다음 명령으로 같은 명령을 되풀이하지 않고 승인 줄 초안을 가리킨다."""
    root = _approval_world(tmp_path)
    _drop_approval_wiring(root)
    p = _spine(root, "run", "register", "--run", "hf_dolly15k", "--json")
    doc = json.loads(p.stdout)
    assert p.returncode == 1 and doc["problems"][0]["code"] == "human_input_needed", p.stdout[-800:]
    msg = doc["problems"][0]["message"]
    assert (
        msg.startswith("hf_dolly15k: 승인 값은 config.local.yaml 의 ")
        and "full_run_approval" in msg.split(" — ")[0]
    ), msg[:200]
    assert (
        "pmodel show --approval-lines register" in doc["next"]
        and "pmodel run register --run hf_dolly15k" not in doc["next"]
    ), doc["next"]
    scr = _spine(root, "run", "register", "--run", "hf_dolly15k").stdout
    first = next(ln for ln in scr.splitlines() if "무엇이:" in ln)
    assert (
        "config.local.yaml 의 full_run_approval" in first and first.index("config.local.yaml") < 60
    ), "자리가 줄 앞에 없음(자르기에 잘릴 수 있음)"
    assert "pmodel run register --run hf_dolly15k" not in scr.split("다음 명령")[-1], (
        "같은 명령을 되풀이함"
    )
    # 음성 대조: 사람 몫 분기를 끈 spine 사본은 자리를 앞에 안 두고 같은 명령을 되풀이한다
    pp = mutated_core(tmp_path, "runner.py", 'human = cls == "human" and akey', "human = False")
    bad = json.loads(
        _spine(root, "run", "register", "--run", "hf_dolly15k", "--json", pythonpath=pp).stdout
    )
    assert (
        not bad["problems"][0]["message"].startswith("hf_dolly15k: 승인 값은 config.local.yaml")
        and "pmodel show --approval-lines register" not in bad["next"]
    ), "변이가 효과 없음"
