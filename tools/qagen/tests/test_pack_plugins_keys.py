# SPDX-License-Identifier: Apache-2.0
"""CPT 문답 묶음(`pack/`)·플러그인 등록·검증기 등록·열쇠 식 판 2(엔진 설계 §E4·§E5·§E6·§E7.3) — 묶음 선언 검사 · 점검표 ↔ 스키마 대조 · 요청 쪽 파라미터를 하나씩 바꾸면 `unit_key` 가 바뀌는지 ·
검사 쪽은 `checker_version` 만 바뀌는지 · 실행 쪽은 둘 다 그대로인지 · 검증기(qa-roundtrip-1) 소스가 검사기 판에 드는지."""

from __future__ import annotations

import copy
import shutil
from types import SimpleNamespace

import pytest
import qagen_testlib as T
import yaml
from pmodel_qagen import packdata as PK
from pmodel_qagen import params as P
from pmodel_qagen import plugins as PL
from pmodel_qagen import units as U
from pmodel_qagen._vendor import pmodel_verify as V
from pmodel_qagen._vendor.pmodel_gen import GENCORE_VERSION
from pmodel_qagen._vendor.pmodel_gen import keys as KEYS
from pmodel_qagen._vendor.pmodel_gen import pack as EP
from pmodel_qagen._vendor.pmodel_gen import registry as ER
from pmodel_qagen._vendor.pmodel_gen.errors import GenError
from pmodel_qagen.qgchk import CHECK_ORDER

REF = {"ref": "r", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}
BASE = T.params(REF, REF, REF, boundary_terms=["이상", "이하"])


def env_of(over: dict | None = None):
    raw = copy.deepcopy(BASE)
    raw.update(over or {})
    p = P.QagenParams.model_validate(raw)
    return U.RunEnv(p, SimpleNamespace(served_model="served-a"), {}, {}, None, 1000)


def keys_of(over=None):
    env = env_of(over)
    su = SimpleNamespace(id="s1", chunk=SimpleNamespace(sha256="sha-c"), assignment="mcq4/x")
    return U.unit_key_fn(env, su)(0, None), U.checker_version_of(env)


# ───────────────────────────── 묶음 선언 ─────────────────────────────


def test_pack_is_valid_and_declares_the_expected_generator():
    pk = PK.pack()
    assert (pk.id, pk.purpose, pk.decl["output"]) == (
        "cpt-qa",
        "cpt",
        {"type": "synthetic_jsonl", "role": "items"},
    )
    assert pk.decl["version"] == "3.6" and pk.decl["engine"]["min"] == "gc-5"
    forms = {f["id"]: f for f in pk.forms()["forms"]}
    assert set(forms) == set(P.FORMS), "꼴 id 는 지금 qagen 꼴 이름 그대로"
    assert forms["truefalse"]["final_tool"] == "StatementOut" and all(
        f["final_tool"] == "QuestionOut" for k, f in forms.items() if k != "truefalse"
    )
    axes = [U.form_axes(st, f) for st in U.STRATA_ALL for f in P.FORMS]
    assert EP.check_compose(pk, "gen", axes) == [] and EP.check_compose(pk, "judge", axes) == []
    assert U.gen_skill_names("law", "mcq4") == ["qg-base", "qg-src-law", "qg-form-mcq4"]
    assert U.judge_skill_names("kci", "list_question") == [
        "qj-base",
        "qj-src-kci",
        "qj-form-list-question",
    ]
    assert U.judge_skill_names("kci") == ["qj-base", "qj-src-kci"], "꼴이 없으면 꼴 skill 은 건너뜀"
    # 왕복 칸 프롬프트 — 사용자·시스템 글이 묶음 파일
    assert U.prompt_template(U.PROMPT_RT_ID, "system.txt").strip() and "{ask}" in U.prompt_template(
        U.PROMPT_RT_ID
    )
    assert (U.PROMPT_GEN_ID, U.PROMPT_RT_ID, U.PROMPT_JUDGE_ID) == (
        "qg-7",
        "qx-7",
        "qj-8",
    )  # 판 3.5(묶음 3.6) — 판정 프롬프트에 대조 표


def test_checklist_items_and_reasons_equal_the_judge_schema_enums():
    cl = PK.pack().checklist("checklists/judge.yaml")
    sch = PK.pack().schema("schemas/judge.schema.json").obj
    assert (
        [i["id"] for i in cl["items"]]
        == sch["properties"]["checklist"]["items"]["properties"]["item"]["enum"]
        == list(U.QJ_CHECKLIST_V5)  # 판 3.5(묶음 3.6) — V4 + position_kept·false_value_false
    )
    assert cl["reasons"] == sch["properties"]["reasons"]["items"]["enum"] == list(U.QJ_REASONS_V3)
    assert U.QJ_CHECKLIST_V4[:-1] == U.QJ_CHECKLIST_V3 and "multiple_answers" not in U.QJ_REASONS_V3
    assert list(sch["properties"]) == [
        "pairs",
        "checklist",
        "ambiguous",
        "verdict",
        "reasons",
        "quotes",
    ], (  # 판 3.5 — 대조 표 짝(pairs)이 먼저
        "속성 순서가 뜻을 가짐 — 파일이 정렬돼 있으면 안 됨"
    )
    assert list(PK.pack().schema("schemas/question.schema.json").obj["properties"]) == ["question"]
    assert list(PK.pack().schema("schemas/statement.schema.json").obj["properties"]) == [
        "statement"
    ]
    assert all(i["ask"].strip() for i in cl["items"])


def test_tool_definition_files_are_the_bytes_the_requests_carry():
    env = env_of()
    su = SimpleNamespace(
        id="s",
        chunk=SimpleNamespace(text="원문", doc_id="d", n=1),
        legal=True,
        form="mcq4",
        stratum="law",
        sentence="문장",
        span="정답",
        slot=SimpleNamespace(),
        app=None,
    )
    tools = {t.name: t for t in [*U.gen_tools(env, su), *U.judge_tools(env, su, None)]}
    assert set(tools) == {
        "read_neighbor",
        "check_question",
        "law_full_name",
        "read_source",
        "verify_quote",
        "get_c1_results",
        "answer_span",
    }
    for name, t in tools.items():
        d = PK.pack().tool_def(name)
        assert (t.name, t.description, t.parameters) == (
            d["name"],
            d["description"],
            d["parameters"],
        ), name


def test_checks_yaml_lists_exactly_the_qg_check_ids():
    names = [c["name"] for c in PK.pack().checks()["checks"]]
    assert set(names) == {"c1.form_parse", *U.QG_IDS}, "검사 id 는 지금 이름 그대로(엔진 설계 GE1)"
    assert names == list(CHECK_ORDER), (
        "목록 순서 = 옛 결정 검사가 지적을 내던 순서(탈락 이유 순서가 옛 장부와 같도록)"
    )


def test_pack_no_param_values(tmp_path):
    root = tmp_path / "pack"
    shutil.copytree(PK.PACK_DIR, root)
    y = (root / "pack.yaml").read_text(encoding="utf-8")
    for old, new in (
        ("n: {param: judge_probes}", "n: 64"),
        ("on: {param: harness}", "on: true"),
        ("call_limit: {param: agent_max_model_calls}", "call_limit: 3"),
    ):
        (root / "pack.yaml").write_text(y.replace(old, new, 1), encoding="utf-8")
        with pytest.raises(GenError) as ei:
            EP.load_pack(
                root, engine_version=GENCORE_VERSION, param_names=P.QagenParams.model_fields
            )
        assert ei.value.error == "pack_invalid", old
    assert yaml.safe_load(y)["flow"]["rewrite"] == {"after_c1": 1}, (
        "판정 탈락 되돌림은 이 도구에 없음 — c2_retry 칸도 없음"
    )


# ───────────────────────────── 플러그인·검증기 ─────────────────────────────


def test_plugins_and_verifier_resolve_with_descriptors():
    res = PL.REGISTRY.resolve(PK.pack())
    got = {k: [p.name for p in v] for k, v in res.plugins.items()}
    assert (
        got["units"] == ["qg.units"]
        and got["span"] == ["qg.span"]
        and got["feedback"] == ["qg.feedback"]
    )
    assert (
        got["breaker"] == ["qg.break_candidate"]
        and got["record"] == ["qg.cpt_record"]
        and len(got["llm_tool"]) == 7
    )
    assert got["check"] == list(CHECK_ORDER)
    assert [v.name for v in res.verifiers] == ["qa-roundtrip-1"]
    vd = res.verifier_descriptors()
    assert vd == [{"name": "qa-roundtrip-1", "sha256": V.REGISTRY["qa-roundtrip-1"].source_sha256}]
    with pytest.raises(GenError):
        PL.REGISTRY.verifier("exact-9")


def test_request_and_check_modules_are_split_by_import_closure():
    """GE47 — 검사 쪽 플러그인(check·breaker·record)의 닫힘에 요청 쪽 모듈(qgreq)이 없고, 요청 쪽의 닫힘에는 검사 코드(qgchk·qakit)가 있다(check_question 이 검사 결과를 대화에 넣으므로 의도)."""
    reg = PL.REGISTRY
    for kind, name in (
        ("check", "qg.span_in_source"),
        ("check", "c1.form_parse"),
        ("breaker", "qg.break_candidate"),
        ("record", "qg.cpt_record"),
    ):
        files = ER.closure_files(reg.get(kind, name).module)
        assert "qgchk.py" in files and "qgtypes.py" in files, name
        assert "qgreq.py" not in files and "plugins_request.py" not in files, name
    req = ER.closure_files(reg.get("feedback", "qg.feedback").module)
    assert {"qgreq.py", "qgchk.py", "qgtypes.py", "qakit.py"} <= set(req)
    assert "plugins_check.py" not in req
    # 같은 모듈에서 시작하는 요청 쪽 플러그인은 같은 닫힘 지문
    assert (
        reg.get("llm_tool", "read_source").descriptor()["closure_sha256"]
        == reg.get("feedback", "qg.feedback").descriptor()["closure_sha256"]
    )


def test_roundtrip_rule_runs_through_the_registered_verifier_and_qakit_only_wraps_it():
    from pmodel_qagen import qakit as K  # noqa: PLC0415

    env = env_of()
    fn = env.verifier("qa-roundtrip-1")
    opts = [{"text": "6시간", "key": "①"}]
    assert fn("6시간으로 한다", "6시간", {"form": "value_question", "options": []}).match is True
    assert (
        fn("①", "6시간", {"form": "mcq4", "options": opts}).match is True
        and fn("②", "6시간", {"form": "mcq4", "options": opts}).match is False
    )
    assert K.roundtrip_match("mcq4", "①", "6시간", options=opts) is True  # 얇은 함수 — 같은 규칙
    assert not hasattr(K, "ROUNDTRIP_EXTRA_CHARS"), "규칙 정본은 한 곳(검증기 패키지)"


# ───────────────────────────── 열쇠 쪽 표지 · 열쇠 식 판 2 ─────────────────────────────

ALT_REQUEST = {
    "harness": "single_call",
    "agent_max_model_calls": 5,
    "judge_max_model_calls": 6,
    "judge_max_tokens": 4096,
    "self_check_tool": False,
    "sampling": {
        "fake-a": {
            "temperature": 0.1,
            "top_p": 0.8,
            "top_k": 20,
            "presence_penalty": 0.0,
            "max_tokens_ratio": 2.0,
        }
    },
    "seed": 8,
    "strata": {"law": ["a-source"]},
    "qa_rules": {"forbid_metadata_questions": False},
    "boundary_terms": ["이상"],
    "topic_name_hint": True,  # 판 3.5 — 주제 이름 안내 켬/끔(생성 칸 요청 바이트를 바꿈)
    "fact_checks": ["numbers"],  # 검사 쪽 표지지만 자기 점검 도구(check_question)가 읽음
    "judge_arm": {"mode": "single", "kind": "cost"},  # 판정 요청 짓는 법(갈래)
}
ALT_CHECK = {"bm25_k": 7}
ALT_RUN = {
    "scope": "pilot",
    "http_retries": 5,
    "abort_after_consecutive_failures": 3,
    "judge_probes": 1,
    "limit": 3,
    "engine": "fake",
    "log_level": "debug",
    "num_workers": 2,
    "training_licenses": ["apache-2.0"],
    "purpose": "cpt",
    "covered": [REF],
    "forms": {"law": ["truefalse"]},
    "open_slots": ["police_statute_qa"],
    "max_items_per_chunk": 3,
    "forms_per_span": 2,
    "exclude_addenda": False,  # 자리 유무만 바꿈(D2-0496)
    "min_chars": 50,
    # 생성 범위 고르기·동시 단위 수(엔진 gc-11 — D2-0498) — 어느 자리가 있나만 바꿈
    "part": {"of": 20, "take": [0]},
    "subsets": {"kci": {"of": 10, "take": [0]}},
    "police_ministries": ["경찰청"],
    "src_filters": {"precedent": {"사건종류명": ["형사"]}},
    "concurrency": 24,
    # 판정 방식 비교 명령 셋(엔진 설계 §E9.10) — 감사 폴더·채택 기준은 run 정체에만
    "rounds": ["audit9"],
    "audit_dir": "work/p3-baseline",
    "audit_pins": {"audit9": {}},
    "acceptance_drop_max_pp": 3.0,
    "defect_rise_max_pp": 5.0,
    "require_cost_reduction": True,
    "quality_cost_cap": 1.5,
    "defect_decide_on": "point_with_bounds",
    "new_pass_topup_max": 40,
    "quality_target": {
        "defect_max_pct": {"qagen": 5, "rephrase": 10},
        "sample_size": [100, 120],
        "c1_rejected_layer": [40, 60],
    },
}
#: 닫힌 목록에 값이 하나뿐인 칸 — 다른 값으로 열쇠가 움직이는지 볼 수 없다(반복 구현이 더 들어오면 ALT_REQUEST 로 옮김)
SINGLE_CHOICE = {"loop_runner"}
ROLE_OR_INPUT = {
    "model",
    "paired_models",
    "paired_model_specs",
    "chunks",
    "registry",
    "blocklist",
    "eval_index",
    "reuse",
    "audits",
    "base",
    "judge_reuse",
    "judge_arms",
    "origin_units",
    "origin_texts",
}


def test_params_key_side_declared():
    fields = set(P.QagenParams.model_fields)
    assert KEYS.undeclared_fields(fields, P.KEY_SIDE) == []
    assert set(P.KEY_SIDE) <= fields and all(v in KEYS.SIDES for v in P.KEY_SIDE.values())
    known = set(ALT_REQUEST) | set(ALT_CHECK) | set(ALT_RUN) | ROLE_OR_INPUT | SINGLE_CHOICE
    assert fields <= known, f"시험의 표에 없는 새 칸: {sorted(fields - known)}"


@pytest.mark.parametrize("field", sorted(ALT_REQUEST))
def test_request_side_param_moves_unit_key(field):
    k0, _ = keys_of()
    k1, _ = keys_of({field: ALT_REQUEST[field]})
    assert k1 != k0, f"요청 쪽 칸 {field} 를 바꿔도 unit_key 가 안 바뀜"


@pytest.mark.parametrize("field", sorted(ALT_CHECK))
def test_check_side_param_moves_checker_version_but_not_unit_key(field):
    k0, ck0 = keys_of()
    k1, ck1 = keys_of({field: ALT_CHECK[field]})
    assert ck1 != ck0 and k1 == k0


@pytest.mark.parametrize("field", sorted(ALT_RUN))
def test_run_side_param_moves_neither_key(field):
    k0, ck0 = keys_of()
    assert keys_of({field: ALT_RUN[field]}) == (k0, ck0), f"실행 쪽 칸 {field} 가 열쇠를 바꿈"


def test_unit_key_carries_pack_engine_tree_and_checker_carries_the_verifier_sources():
    env = env_of()
    base = U.key_base(env)
    assert base["pack"] == PK.pack().identity() and base["harness"] == {
        "kind": "agent",
        "runner": "own",
        "version": "own-1",
    }
    assert {d["kind"] for d in base["plugins"]} <= {
        "units",
        "span",
        "assign",
        "context",
        "feedback",
        "llm_tool",
    }
    assert U.checker_version_of(env).startswith("ck-")
    # 검증기 소스가 바뀌면 검사기 판이 바뀐다 — qa-roundtrip-1 의 sha 를 바꾼 대역으로
    env2 = env_of()
    res = env2.resolved()
    fake = SimpleNamespace(name="qa-roundtrip-1", source_sha256="0" * 64, fn=None)
    env2.plugins = type(res)(res.plugins, (fake,))
    assert U.checker_version_of(env2) != U.checker_version_of(env)
