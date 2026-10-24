# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, PLW0603 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거, 대조용 스크립트 전역 교체
"""spine 음성 대조·재현성의 계약 시험화(test-engineer, ingest 회차 2 되돌림 3 — spine-builder 의 work/spine/negative_controls.py·
/tmp/spine_r2_snap/repro.py 를 옮김).

① 음성 대조: pmodel_core 소스를 **임시 사본**에서 한 곳씩 일부러 깨고, 그 결함을 맡은 시험이 실제로 돌아 실패하는지 본다
   (고른 시험이 0개면 「놓침」 — 이름이 틀린 대조가 통과로 보이지 않게). 소스 트리는 건드리지 않는다.
   깨뜨릴 문자열이 원본에서 사라지면(구현이 바뀜) 그 대조는 실패한다 — 대조표를 함께 고쳐야 한다는 신호.
② 재현성: 같은 산출물을 **다른 cwd·다른 argv·다른 출력 루트**로 두 번 만들면 content_id·derivation_key 가 같다
   (설계 §6.3 「실행 문맥은 정체성·캐시 키 밖」, D2-0059 ①).
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow  # 오래 걸림 — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다

TESTS = Path(__file__).resolve().parent
PKG = TESTS.parent
SRC = PKG / "src"

# (이름, 파일, 원본 문자열, 깨뜨린 문자열, pytest -k 식) — spine-builder 대조표(2026-10-16, 규칙 판 5) 그대로
MUTATIONS = [
    (
        "제외 목록에서 measures.json 빠짐",
        "manifest.py",
        "EXCLUDED_TOP_FILES = frozenset({MANIFEST_NAME, MEASURES_NAME})",
        "EXCLUDED_TOP_FILES = frozenset({MANIFEST_NAME})",
        "test_excluded_names_do_not_change_content_id",
    ),
    (
        "NFC 정규화 안 함",
        "manifest.py",
        'return unicodedata.normalize("NFC", s)',
        "return s",
        "test_nfc_paths",
    ),
    (
        "mtime 을 리프에 넣음",
        "manifest.py",
        '{"path": rel, "size": p.stat().st_size, "sha256"',
        '{"path": rel + str(int(p.stat().st_mtime)), "size": p.stat().st_size, "sha256"',
        "test_content_id_ignores_mtime_and_location",
    ),
    (
        "resolved_config.yaml 을 정체성에서 뺌",
        "manifest.py",
        "if (is_top and name in top_files) or name.endswith(suffixes):",
        'if (is_top and (name in top_files or name == "resolved_config.yaml")) or name.endswith(suffixes):',
        "test_resolved_config_is_part_of_identity",
    ),
    (
        "derivation_key 에서 seed 누락",
        "manifest.py",
        '        "seed": seed,\n',
        "",
        "test_derivation_key_changes_with_each_input",
    ),
    (
        "derivation_key 의 seed 에 기본값",
        "manifest.py",
        "    seed: int | None,\n) -> str:",
        "    seed: int | None = None,\n) -> str:",
        "test_derivation_key_requires_every_argument",
    ),
    (
        "commit 이 검사를 건너뜀",
        "manifest.py",
        "        problems = validate_manifest(doc, self.path)\n",
        "        problems = []\n",
        "test_writer_invalid_manifest_leaves_no_artifact",
    ),
    (
        "pmodel.toml 모르는 키 무시",
        "config.py",
        "    if unknown:\n        raise ConfigError(",
        "    if False:\n        raise ConfigError(",
        "test_unknown_key_rejected",
    ),
    (
        "pmodel.toml 상대경로를 cwd 기준으로",
        "config.py",
        "(p if p.is_absolute() else base / p)",
        "(p if p.is_absolute() else Path.cwd() / p)",
        "test_paths_relative_to_config_file_not_cwd",
    ),
    (
        "오프라인 env 를 강제 대신 setdefault",
        "config.py",
        "    out.update(OFFLINE_ENV)",
        "    [out.setdefault(k, v) for k, v in OFFLINE_ENV.items()]",
        "test_offline_env_forced_over_outer_values",
    ),
    (
        "types.toml is_a 순환 검사 제거",
        "spec.py",
        "                if cur == start:\n",
        "                if False:\n",
        "test_types_problems_caught_at_load",
    ),
    (
        "rights 를 옛 4개로 되돌림",
        "manifest.py",
        '"download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute",',
        '"train", "rag_index", "serve_output", "distribute",',
        "test_rights_accept_all_actions",
    ),
    (
        "모르는 행위를 받아들임",
        "manifest.py",
        "                if act not in RIGHT_ACTIONS:",
        "                if False:",
        "test_rights_accept_all_actions",
    ),
    (
        "판 번호를 남은 산출물 최댓값+1 로",
        "manifest.py",
        "    rows = read_versions(name_dir)\n    by_cid",
        "    rows = []\n    by_cid",
        "test_version_not_reused_after_deletion",
    ),
    (
        "판 번호 장부에 적지 않음",
        "manifest.py",
        "                _append_version(name_dir, version, cid)",
        "                pass",
        "test_version_not_reused_after_deletion",
    ),
    (
        "resolved_config 덮어쓰기 허용",
        "manifest.py",
        'with open(p, "x", encoding="utf-8") as f:',
        'with open(p, "w", encoding="utf-8") as f:',
        "test_resolved_config_write_once",
    ),
    (
        "commit 이 resolved_config 머리를 안 봄",
        "manifest.py",
        '        elif artifact_dir is not None and k == "resolved_config":',
        "        elif False:",
        "test_resolved_config_bad_or_old_rejected_at_commit",
    ),
    (
        "비밀 가리기 없음",
        "manifest.py",
        '        return f"{name}=***"',
        "        return arg",
        "test_run_context_shape_and_masking",
    ),
    # ── 규칙 판 5 ──
    (
        "판 번호를 6 으로 둠",
        "manifest.py",
        "MANIFEST_RULES_VERSION = 7",
        "MANIFEST_RULES_VERSION = 6",
        "test_rules_version_is_7 or test_resolved_config_header_is_three_fixed_lines",
    ),
    (
        "재실행 머리에 실행 문맥(cwd) 섞기",
        "manifest.py",
        "{body['command']}{_RERUN_SUFFIX}\\n\"\n        f\"{_TOOL_PREFIX}",
        "{body['command']}{_RERUN_SUFFIX} {os.getcwd()}\\n\"\n        f\"{_TOOL_PREFIX}",
        "test_rerun_header_is_pmodel_tool_form or test_resolved_config_header_is_three_fixed_lines",
    ),
    (
        "본문 command 문법 검사 없음",
        "manifest.py",
        'and not _COMMAND.match(body["command"]):',
        "and False:",
        "test_body_tool_command_grammar",
    ),
    (
        "paths origin 꼴 검사 없음",
        "manifest.py",
        '        check_path_origin(v["origin"])\n',
        "",
        "test_path_origin_bad",
    ),
    (
        "origin 머리 뒤 구분 안 봄(envX 통과)",
        "manifest.py",
        '(rest == "" or rest[0] in " (")',
        "True",
        "test_path_origin_bad",
    ),
    (
        "Settings 출처 검사 없음",
        "config.py",
        "            try:\n                check_path_origin(self.origins.get(key))",
        "            try:\n                pass",
        "test_settings_without_origins_rejected",
    ),
    (
        "은퇴 점검이 자식을 안 모음",
        "retire.py",
        "r.children += [",
        "r.children += [] and [",
        "test_retire_check_reports_children",
    ),
    (
        "은퇴 점검이 읽지 못한 manifest 를 조용히 건너뜀",
        "retire.py",
        "            r.unreadable.append(d)\n",
        "",
        "test_retire_check_unknown_target_and_unreadable_manifest",
    ),
    (
        "은퇴 점검이 대상 없음을 통과로",
        "retire.py",
        "return bool(self.targets) and not",
        "return not",
        "test_retire_check_unknown_target_and_unreadable_manifest",
    ),
    # ── 규칙 판 6(D2-0070) — 같은 실행의 parents 를 정체성에 ──
    (
        "본문 닫힌 키에서 parents_in_run 빠짐",
        "manifest.py",
        '    "parents_in_run",\n)',
        ")",
        "test_parents_in_run_required",
    ),
    (
        "parents_in_run 을 정체성(resolved_config 바이트)에서 뺌",
        "manifest.py",
        "return head + json.dumps(body, ensure_ascii=False",
        "return head + json.dumps({k: v for k, v in body.items() if k != 'parents_in_run'}, ensure_ascii=False",
        "test_same_content_different_parent_gives_different_content_id",
    ),
    (
        "계보 교차 검사 없음(판 5 의 결함)",
        "manifest.py",
        '                problems.extend(f"계보: {p}" for p in lineage_problems(m.get("parents"), body))\n',
        "",
        "test_lineage_parent_outside_identity_rejected or test_lineage_identity_parent_missing_from_manifest_rejected",
    ),
    (
        "art 참조를 정체성으로 안 셈",
        "manifest.py",
        '        if "ref" in node and is_content_id(node.get("content_id")):',
        "        if False:",
        "test_lineage_other_tool_parent_via_art_ref_accepted",
    ),
    (
        "parents 있는데 resolved_config null 허용",
        "manifest.py",
        'if "resolved_config" in m and m["resolved_config"] is None and',
        "if False and",
        "test_lineage_parents_with_null_resolved_config_rejected",
    ),
    (
        "derivation_key 가 parents + resolved_config 없음 허용",
        "manifest.py",
        "    if parents and resolved_config_sha256 is None:",
        "    if False:",
        "test_derivation_key_resolved_config_none_only_without_parents",
    ),
    (
        "parents_in_run 에 자기 역할 허용",
        "manifest.py",
        '                elif r == body.get("role"):',
        "                elif False:",
        "test_parents_in_run_shape",
    ),
    # ── ux 점검 m2·m3·m10(2026-10-16) — 각 돌연변이 = 고치기 전 동작 ──
    (
        "은퇴 점검이 status.json 이 가리키는 산출물을 표시 안 함",
        "retire.py",
        "            r.current[d] = cur[d.parts[-3:]]\n",
        "            pass\n",
        "test_in_use_target_stops_with_4_and_no_move_line",
    ),
    (
        "은퇴 통과 문구에 옮길 자리 없음",
        "retire.py",
        '            say(f"    mkdir -p {home} && mv {d} {home}/\\n")\n',
        "            pass\n",
        "test_pass_says_move_to_retired_then_already_retired",
    ),
    (
        "색인 이유: 은퇴를 가르지 않음",
        "keyindex.py",
        "    if why == _GONE:\n",
        "    if False:\n",
        "test_bykey_dangling_pointer_ignored",
    ),
    (
        "색인 이유: 훑기 적중을 옛 문구로",
        "keyindex.py",
        "                return child, FOUND_SCAN\n",
        '                return child, f"manifest 훑기({why})"\n',
        "test_bykey_index_deleted_regenerates_from_manifest",
    ),
    (
        "check_produced 에 다음 행동 없음",
        "spec.py",
        'TOOL_DEFECT = "도구 결함',
        'TOOL_DEFECT = "" and "',
        "test_check_produced_missing_listed_role_fails",
    ),
    (
        "모르는 어댑터에 등록된 이름 나열 안 함",
        "spec.py",
        "f\"(등록된 이름: {', '.join(known) or '없음'})\")",
        '"")',
        "test_unregistered_adapter_or_missing_param_raises",
    ),
    (
        "check_run_outputs 위치 기본값 「?」",
        "config.py",
        "recipe: str | Path, stage: str, run_id: str) -> list[str]:",
        'recipe: str | Path = "?", stage: str = "?", run_id: str = "?") -> list[str]:',
        "test_run_outputs_location_has_no_default",
    ),
    (
        "outputs 이름 꼴 안내 없음",
        "config.py",
        "    return f\"{src.replace('_', '-')}-{role}\" if",
        '    return "<산출물 이름>" if',
        "test_run_outputs_must_equal_produced_roles",
    ),
    (
        "pending_human_decision 없음에 다음 행동 없음",
        "config.py",
        "— 사람 결정: 권리를 사람이 확정했으면 false, 아니면 true, 근거는 basis 에 적는다",
        "",
        "test_source_entry_unknown_key_and_bad_values_caught_at_load",
    ),
    # ── 은퇴 점검 화면(ux-manager 재검 [7]) — 각 돌연변이 = 고치기 전 동작 ──
    (
        "산출물 디렉터리에서 루트를 안 풀고 pmodel.toml 요구",
        "retire.py",
        "    return cid, d.parents[2]\n",
        "    return cid, load_settings().output_dir\n",
        "test_retire_main_infers_root_from_artifact_dir_without_pmodel_toml",
    ),
    (
        "설정 오류를 traceback 으로",
        "retire.py",
        "        except ConfigError as e:\n",
        "        except ZeroDivisionError as e:\n",
        "test_retire_main_without_root_is_input_error",
    ),
    (
        "이미 은퇴한 판을 장부에서 안 찾음",
        "retire.py",
        "    if not r.targets:  # 디렉터리가 없으면",
        "    if False:  # 디렉터리가 없으면",
        "test_retire_already_retired_is_distinguished",
    ),
    (
        "은퇴된 판의 남은 자식을 3(할 일 없음)으로",
        "retire.py",
        "    if r.already_retired and not r.children and not r.unreadable:",
        "    if r.already_retired:",
        "test_retire_already_retired_with_child_is_blocked",
    ),
    # ── 은퇴 점검 끝 코드 3·4(ux 재점검 2026-10-16 밤) — 각 돌연변이 = 고치기 전 동작 ──
    (
        "지금 쓰는 산출물 검사 끔(주의만 내고 통과·옮기기 명령)",
        "retire.py",
        "    stop = r.target_in_use and not a.allow_current",
        "    stop = False",
        "test_in_use_target_stops_with_4_and_no_move_line",
    ),
    (
        "--allow-current 를 무시하고 늘 4",
        "retire.py",
        "    stop = r.target_in_use and not a.allow_current",
        "    stop = r.target_in_use",
        "test_in_use_target_stops_with_4_and_no_move_line",
    ),
    (
        "_retired 경로 검사 끔(_retired/_retired 로 옮기는 명령)",
        "retire.py",
        "    if gone is not None:\n",
        "    if False:\n",
        "test_retired_place_path_is_3_with_restore_line",
    ),
    (
        "epilog 끝 코드 표 없음",
        "retire.py",
        'epilog="끝 코드:\\n" + "\\n".join(f"  {c}  {t}" for c, t in EXIT_CODES))',
        "epilog=None)",
        "test_help_epilog_lists_exit_codes",
    ),
    (
        "origin_method 없음을 None 으로 노출",
        "config.py",
        'e["origin_method"] else "없음"',
        'e["origin_method"] else repr(e.get("origin_method"))',
        "test_source_entry_origin_model_typo_and_pairing_caught_at_load",
    ),
    # ── 규칙 판 7(생산자 계약 판 7, spine.md §4 R4~R9) — 각 돌연변이 = 고치기 전 동작 ──
    (
        "R4 행위 3개 빠짐",
        "manifest.py",
        '    "serve_passage", "cross_border_process", "release_weights",\n',
        "",
        "test_r4_ten_actions_in_order or test_r4_new_actions_accepted_in_manifest",
    ),
    (
        "R9 provenance 등급 옛 3값",
        "manifest.py",
        '    "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise", "mixed",\n',
        "",
        "test_r9_new_classes_accepted",
    ),
    (
        "R9 모르는 provenance_rule 받음",
        "spec.py",
        "        if rule not in PROVENANCE_RULES:",
        "        if False:",
        "test_r9_provenance_rule_unknown_rejected",
    ),
    (
        "R8 source_inventory 꼴 검사 없음",
        "manifest.py",
        '        probs.extend(_source_inventory_problems(body["source_inventory"]))\n',
        "        pass\n",
        "test_r8_source_inventory_shape_rejected",
    ),
    (
        "R7 표본 판정 늘 아님",
        "manifest.py",
        "    return any(params.get(k) is not None for k in SAMPLE_PARAM_KEYS)",
        "    return False",
        "test_r7_is_sample_artifact",
    ),
    (
        "R7 판정 못 함을 승격 허용으로",
        "config.py",
        '        return [f"승격 대상이 표본 산출물인지',
        '        return [] and [f"승격 대상이 표본 산출물인지',
        "test_r7_unreadable_resolved_config_is_not_silently_full",
    ),
    (
        "R7 외삽 배수 대조 없음",
        "config.py",
        "        elif f > factor * e:",
        "        elif False:",
        "test_r7_extrapolation_alerts",
    ),
    (
        "R5 review 필수 검사 없음",
        "config.py",
        "    elif om in REVIEW_REQUIRED_METHODS and _carries_review(decl, params, types):",
        "    elif False:",
        "test_r5_review_required_only_for_record_runs_with_model_origin",
    ),
    (
        "R5 문서만 내는 run 에도 review 요구",
        "config.py",
        "and _carries_review(decl, params, types):",
        "and True:",
        "test_r5_review_required_only_for_record_runs_with_model_origin",
    ),
    (
        "R5 배열 id 경로 허용",
        "config.py",
        '        elif "[" in f or "]" in f:',
        "        elif False:",
        "test_r5_id_field_names",
    ),
    (
        "R5 등록만·범위 밖 겹침 허용",
        "config.py",
        'elif both := sorted(set(ro) & set(e.get("out_of_scope_subsets") or [])):',
        "elif both := []:",
        "test_r5_register_only_overlap",
    ),
    (
        "R5 split 색인이 원천 밖이어도 통과",
        "config.py",
        "        if not any(home == d or home in d.parents for d in dirs):",
        "        if False:",
        "test_r5_split_index_path",
    ),
    (
        "R5 닫힌 목록 충돌을 조용히 고름",
        "spec.py",
        "        if len(set(found.values())) > 1:",
        "        if False:",
        "test_types_enum_lookup_refuses_conflict",
    ),
    (
        "R3 공백만 든 origin_model 통과",
        "config.py",
        'not e["origin_model"].strip()',
        'not e["origin_model"]',
        "test_r3_origin_model_blank_and_prohibited_pairing",
    ),
    (
        "R3 llm_prohibited 에 origin_model 거부(판 6 짝)",
        "config.py",
        'ORIGIN_MODEL_METHODS = ("llm_permitted", "llm_prohibited")',
        'ORIGIN_MODEL_METHODS = ("llm_permitted",)',
        "test_r3_origin_model_blank_and_prohibited_pairing",
    ),
    (
        "R6 등록만에 파라미터 안 넣음",
        "config.py",
        "return RunEnable(not probs, {REGISTER_ONLY_PARAM: True}",
        "return RunEnable(not probs, {}",
        "test_r6_register_only_injects_param",
    ),
    (
        "R6 레시피가 register_only 를 줘도 통과",
        "config.py",
        "    if REGISTER_ONLY_PARAM in set(given):",
        "    if False:",
        "test_r6_recipe_must_not_give_register_only",
    ),
    (
        "R6 도구에 register_only 없어도 통과",
        "config.py",
        "        if REGISTER_ONLY_PARAM not in decl.parameters:",
        "        if False:",
        "test_r6_register_only_needs_tool_param",
    ),
    (
        "R6 참 같은 값(1·'true')도 실행",
        "config.py",
        "    if value is True:",
        "    if value:",
        "test_r6_other_values_skip",
    ),
]


def _pytest_args() -> list[str]:
    args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if importlib.util.find_spec("pytest_socket") is not None:
        args.append("--disable-socket")
    return args


#: 사본에서 뺄 시험 — 이 파일 자신, 저장소를 읽는 test_repo_recipe.py·test_p0_acceptance_units.py(사본 위치에는 저장소가 없다. 대조 대상인
#: spine 코드 변형은 합성 입력 시험이 잡는다).
_COPY_IGNORE = shutil.ignore_patterns(
    "__pycache__", "test_negative_controls.py", "test_repo_recipe.py", "test_p0_acceptance_units.py"
)  # P0 수용 단위 시험은 저장소(stub·vendor)를 읽음 — 대조는 s2 하네스


@pytest.mark.parametrize("label, fname, old, new, sel", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_mutation_is_caught(tmp_path, label, fname, old, new, sel):
    work = tmp_path / "src"
    shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("__pycache__"))
    f = work / "pmodel_core" / fname
    s = f.read_text(encoding="utf-8")
    assert old in s, (
        f"대조 대상 문자열이 {fname} 에 없음 — 구현이 바뀜, 대조표를 고칠 것: {old[:60]!r}"
    )
    f.write_text(s.replace(old, new, 1), encoding="utf-8")
    tests = tmp_path / "tests"
    shutil.copytree(TESTS, tests, ignore=_COPY_IGNORE)
    env = {**os.environ, "PYTHONPATH": str(work)}
    r = subprocess.run(
        [*_pytest_args(), str(tests), "-k", sel],
        capture_output=True,
        text=True,
        env=env,
        cwd=tmp_path,
        timeout=300,
    )
    tail = "\n".join(
        ln
        for ln in r.stdout.splitlines()
        if ln.startswith(("FAILED", "E  ")) or " failed" in ln or " passed" in ln
    )
    print(f"음성 대조[{label}] → {sel}: 끝 코드 {r.returncode}\n{tail[:600]}")
    assert r.returncode == 1 and " failed" in r.stdout, (
        f"놓침: 「{label}」 을 깨뜨렸는데 {sel!r} 가 실패하지 않음(끝 코드 {r.returncode}, 5 = 고른 시험 0개)\n{r.stdout[-1500:]}"
    )


def test_copied_tests_pass_on_unmodified_copy(tmp_path):
    """대조의 바탕: 깨뜨리지 않은 사본에서는 같은 시험이 전부 통과(사본 방식 자체가 실패를 만들지 않음)."""
    work = tmp_path / "src"
    shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("__pycache__"))
    tests = tmp_path / "tests"
    shutil.copytree(TESTS, tests, ignore=_COPY_IGNORE)
    r = subprocess.run(
        [*_pytest_args(), str(tests)],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(work)},
        cwd=tmp_path,
        timeout=300,
    )
    assert r.returncode == 0, r.stdout[-1500:]


# ── ② 재현성: 다른 cwd·argv·출력 루트 ──────────────────────────────────────────

_REPRO = r"""
import json, sys, time
from pathlib import Path
from pmodel_core import manifest as M
out = Path(sys.argv[1])
body = {"tool": "demo", "tool_version": "0.1.0", "role": "out", "command": "build", "contract_version": 1,
        "parents_in_run": {}, "params": {"x": 1, "가": "나"}, "params_hash_excludes": []}
w = M.ArtifactWriter(out, tool="demo", name="demo-a")
(w.path / "data.txt").write_text("내용\n", encoding="utf-8")
M.write_resolved_config(w.path, body=body)
M.write_run_context(w.path, argv=sys.argv, recipe=None, origin={"x": "params_file"},
                    paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}}, re_run="python -m x " + " ".join(sys.argv[2:]),
                    started=str(time.time()))
rc = M.resolved_config_sha256(body=body)
key = M.derivation_key(parents=[], params_hash=M.params_hash(body["params"]), resolved_config_sha256=rc, tool="demo",
    tool_version="0.1.0", engine=None, engine_versions=None, contract_version=1, source_digest=None, image_digest=None,
    tokenizer_line=None, chat_line=None, seed=None)
d = w.commit({"contract_version": 1, "resumed_from": None, "derivation_key": key, "name": "demo-a", "type": "t",
    "provenance_class": "derived", "parents": [], "producer": {"tool": "demo", "tool_version": "0.1.0", "engine": None,
    "engine_versions": None, "image_digest": None, "git_sha": None}, "params_hash": M.params_hash(body["params"]),
    "resolved_config": M.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None, "rights": {}, "measures": None})
m = M.read_manifest(d)
print(json.dumps({"content_id": m["content_id"], "derivation_key": m["derivation_key"], "dir": str(d)}))
"""


def _repro_run(tmp_path, tag: str, extra: list[str]) -> dict:
    cwd = tmp_path / f"cwd_{tag}"
    cwd.mkdir()
    script = tmp_path / "repro.py"
    script.write_text(_REPRO, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(script), str(tmp_path / f"out_{tag}" / "output"), *extra],
        cwd=cwd,
        env={**os.environ, "PYTHONPATH": str(SRC)},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_repro_other_cwd_argv_root(tmp_path):
    a = _repro_run(tmp_path, "a", ["--first", "argv"])
    b = _repro_run(tmp_path, "b", ["--second", "다른", "argv", "--x=1"])
    assert a["dir"] != b["dir"]
    ra = json.loads((Path(a["dir"]) / "logs/run_context.json").read_text(encoding="utf-8"))
    rb = json.loads((Path(b["dir"]) / "logs/run_context.json").read_text(encoding="utf-8"))
    assert ra["argv"] != rb["argv"], (
        "(준비) 두 실행의 argv 가 같음 — 시험이 실행 문맥 차이를 만들지 못함"
    )
    assert (a["content_id"], a["derivation_key"]) == (b["content_id"], b["derivation_key"]), (a, b)


def test_negative_repro_detects_context_leak(tmp_path):
    """음성 대조: 실행 문맥(argv)을 본문에 넣은 스크립트로 두 번 → content_id 가 갈라짐을 같은 비교가 잡음."""
    global _REPRO
    saved = _REPRO
    try:
        _REPRO = saved.replace(
            '"params_hash_excludes": []}',
            '"params_hash_excludes": [], "params": {"argv": sys.argv[2:]}}',
        )
        a = _repro_run(tmp_path, "a", ["--first"])
        b = _repro_run(tmp_path, "b", ["--second"])
    finally:
        _REPRO = saved
    print("음성 대조(재현성):", a["content_id"][:30], b["content_id"][:30])
    assert a["content_id"] != b["content_id"]
