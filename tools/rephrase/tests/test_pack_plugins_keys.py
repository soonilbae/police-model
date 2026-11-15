# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 묶음(`pack/`)·플러그인 등록·열쇠 식 판 2(엔진 설계 §E4·§E5·§E7.3) — 묶음 선언 검사 · 점검표 ↔ 스키마 대조 · 요청 쪽 파라미터를 하나씩 바꾸면 `unit_key` 가 바뀌는지 ·
검사 쪽은 `checker_version` 만 바뀌는지 · 실행 쪽은 둘 다 그대로인지 · 요청 쪽/검사 쪽 모듈이 import 닫힘으로 갈렸는지(GE47)."""

from __future__ import annotations

import copy
import shutil
from types import SimpleNamespace

import pytest
import rephrase_testlib as T
import yaml
from pmodel_rephrase import packdata as PK
from pmodel_rephrase import params as P
from pmodel_rephrase import plugins as PL
from pmodel_rephrase import rpcheck as RC
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import rptypes as RT
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import GENCORE_VERSION
from pmodel_rephrase._vendor.pmodel_gen import keys as KEYS
from pmodel_rephrase._vendor.pmodel_gen import pack as EP
from pmodel_rephrase._vendor.pmodel_gen import registry as ER
from pmodel_rephrase._vendor.pmodel_gen.errors import GenError
from pmodel_rephrase.rpchk import Candidate, rank_scores, select_key, select_keys

REF = {"ref": "r", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}
BASE = T.params(REF, REF, REF, boundary_terms=["이상", "이하"])


def env_of(over: dict | None = None, **kw):
    raw = copy.deepcopy(BASE)
    raw.update(over or {})
    p = P.RephraseParams.model_validate(raw)
    return U.RunEnv(p, SimpleNamespace(served_model="served-a"), {}, {}, set(), 1000, **kw)


def keys_of(over=None):
    env = env_of(over)
    unit = SimpleNamespace(id="u1", sha256="sha-u1", assignment="explanatory/officer")
    return U.unit_key_fn(env, unit)(0, None), U.checker_version_of(env)


# ───────────────────────────── 묶음 선언 ─────────────────────────────


def test_pack_is_valid_and_declares_the_expected_generator():
    pk = PK.pack()
    assert (pk.id, pk.purpose, pk.decl["output"]) == (
        "cpt-rephrase",
        "cpt",
        {"type": "synthetic_text_jsonl", "role": "pieces"},
    )
    assert pk.decl["engine"]["min"] == "gc-5" and pk.decl["version"] == "2.14"
    assert set(pk.param_refs.values()) == {
        "n_candidates",
        "c2_retry",
        "judge_probes",
        "harness",
        "agent_max_model_calls",
    }, (
        "판 2.14: 판정 칸 도구 반복(loop.judge)이 없어 judge_max_model_calls 를 묶음이 가리키지 않음(D2-0486 ①)"
    )
    # 지금 두 단계가 쓰는 skill 이름이 그대로(폴더 이름 유지) — 갈래 6 × 문체 4 의 모든 조합에서 필수 skill 이 있다
    axes = [
        RQ.axes_for(st, sty)
        for st in RT.STRATA_ALL
        for sty in ("explanatory", "plain_language", "structured_summary", "quoted_explain")
    ]
    assert EP.check_compose(pk, "gen", axes) == [] and EP.check_compose(pk, "judge", axes) == []
    assert U.gen_skill_names("law", "quoted_explain") == [
        "rp-base",
        "rp-src-law",
        "rp-law-quoted-explain",
    ]
    assert U.judge_skill_names("kci") == ["rj-base", "rj-src-kci"] and U.judge_skill_names(
        "law"
    ) == ["rj-base", "rj-law-verbatim"]
    assert U.judge_skill_names("manual") == ["rj-base"]


def test_checklist_items_and_reasons_equal_the_judge_schema_enums():
    """점검표 파일과 판정 스키마 파일의 enum 이 갈리면 판정 요청과 점검기가 어긋난다 — 두 파일을 대조."""
    cl = PK.pack().checklist("checklists/judge.yaml")
    sch = PK.pack().schema("schemas/judge.schema.json").obj
    assert [i["id"] for i in cl["items"]] == sch["properties"]["checklist"]["items"]["properties"][
        "item"
    ]["enum"]
    assert cl["reasons"] == sch["properties"]["reasons"]["items"]["enum"]
    assert all(i["ask"].strip() and i["fail_if_false"] is True for i in cl["items"])
    assert list(sch["properties"]) == ["pairs", "checklist", "verdict", "reasons", "quotes"], (
        "속성 순서가 뜻을 가짐(문장 짝·점검표가 verdict 앞 — 판 2.14) — 파일이 정렬돼 있으면 안 됨"
    )
    assert [i["id"] for i in cl["items"]] == sch["properties"]["pairs"]["items"]["properties"][
        "items"
    ]["items"]["enum"], "문장 짝의 어긋난 항목 enum 도 점검표와 같음"
    assert list(PK.pack().schema("schemas/rephrase.schema.json").obj["properties"]) == ["text"]


def test_tool_definition_files_are_the_bytes_the_requests_carry():
    """LLM 도구 정의는 묶음 `tools/<이름>.json` 이 정본 — 코드의 ToolSpec 이 그대로 읽어 쓴다."""
    env = env_of()
    unit = SimpleNamespace(
        id="u", text="원문", doc_id="d", n=1, legal=True, style="explanatory", audience="officer"
    )
    tools = {t.name: t for t in [*RQ.gen_tools(env, unit), *RQ.judge_tools(env, unit)]}
    assert set(tools) == {
        "read_neighbor",
        "check_draft",
        "law_full_name",
        "read_source",
        "verify_quote",
    }
    for name, t in tools.items():
        d = PK.pack().tool_def(name)
        assert (t.name, t.description, t.parameters) == (
            d["name"],
            d["description"],
            d["parameters"],
        ), name


def test_checks_yaml_lists_exactly_the_c1_checks_with_their_current_ids():
    names = [c["name"] for c in PK.pack().checks()["checks"]]
    assert sorted(names) == sorted([*RC.PARENTS, "rp.eval_match", "rp.diversity"]), (
        "검사 id 는 지금 이름 그대로(엔진 설계 GE1)"
    )
    assert set(PK.pack().checks()["aliases"].values()) <= set(names)
    assert PK.pack().checks()["modes_from"] == {"fail": "fact_checks"}


def test_pack_no_param_values(tmp_path):
    """묶음에 사람이 정하는 숫자·불리언을 직접 적으면 선언 검사가 막는다(키 이름만 비교하던 구멍을 막음 — 엔진 설계 §E4.2 〔GE10〕)."""
    root = tmp_path / "pack"
    shutil.copytree(PK.PACK_DIR, root)
    y = (root / "pack.yaml").read_text(encoding="utf-8")
    for old, new in (
        ("n: {param: n_candidates}", "n: 3"),
        ("after_c2: {param: c2_retry}", "after_c2: true"),
        ("n: {param: judge_probes}", "n: 64"),
    ):
        (root / "pack.yaml").write_text(y.replace(old, new), encoding="utf-8")
        with pytest.raises(GenError) as ei:
            EP.load_pack(
                root, engine_version=GENCORE_VERSION, param_names=P.RephraseParams.model_fields
            )
        assert ei.value.error == "pack_invalid", old
    doc = yaml.safe_load(y)
    assert doc["flow"]["rewrite"]["after_c1"] == 1, (
        "결정(D2-0441 ④ 재시도 한 번)은 계약 상수라 숫자로 둠"
    )


# ───────────────────────────── 플러그인 ─────────────────────────────


def test_plugins_resolve_with_descriptors_and_expected_names():
    res = PL.REGISTRY.resolve(PK.pack())
    got = {k: [p.name for p in v] for k, v in res.plugins.items()}
    assert (
        got["units"] == ["rp.units"]
        and got["assign"] == ["rp.assign"]
        and got["select"] == ["rp.most_diverse"]
    )
    assert (
        got["feedback"] == ["rp.c1_feedback", "rp.c2_feedback"]
        and got["breaker"] == ["rp.break_fact"]
        and got["record"] == ["rp.cpt_piece"]
    )
    assert got["llm_tool"] == [
        "read_neighbor",
        "check_draft",
        "law_full_name",
        "read_source",
        "verify_quote",
    ]
    assert len(got["check"]) == 17 and res.verifiers == ()
    for p in [*res.request_side(), *res.check_side()]:
        assert len(p.descriptor()["closure_sha256"]) == 64
    assert {p.kind for p in res.request_side()} == {
        "units",
        "assign",
        "context",
        "feedback",
        "llm_tool",
    }
    assert {p.kind for p in res.check_side()} == {"check", "select", "breaker", "record"}
    with pytest.raises(GenError):
        PL.REGISTRY.get("check", "rp.nope")


def test_request_and_check_modules_are_split_by_import_closure():
    """GE47 — 검사 쪽 플러그인(select·breaker·record)의 닫힘에 요청 쪽 모듈(rpreq)이 없고, 요청 쪽의 닫힘에는 검사 코드(rpchk·rpcheck·factcheck 사본)가 있다(check_draft 가 검사 결과를 대화에 넣으므로 의도)."""
    reg = PL.REGISTRY
    chk = ER.closure_files(reg.get("select", "rp.most_diverse").module)
    assert "rpchk.py" in chk and "rpreq.py" not in chk and "plugins_request.py" not in chk
    for kind, name in (
        ("select", "rp.most_diverse"),
        ("breaker", "rp.break_fact"),
        ("record", "rp.cpt_piece"),
        ("check", "rp.numbers"),
    ):
        files = ER.closure_files(reg.get(kind, name).module)
        assert "rpreq.py" not in files, name
    req = ER.closure_files(reg.get("feedback", "rp.c1_feedback").module)
    assert {"rpreq.py", "rpchk.py", "rpcheck.py", "_vendor/pmodel_gen/factcheck.py"} <= set(req)
    assert "plugins_check.py" not in req
    # 같은 모듈에서 시작하는 두 플러그인은 같은 지문 — 판(version)과 따로 닫힘 sha 가 지문
    d1, d2 = (
        reg.get("feedback", "rp.c1_feedback").descriptor(),
        reg.get("feedback", "rp.c2_feedback").descriptor(),
    )
    assert d1["closure_sha256"] == d2["closure_sha256"] and d1 != d2


# ───────────────────────────── 열쇠 쪽 표지 · 열쇠 식 판 2 ─────────────────────────────

#: 요청 쪽 칸을 하나씩 바꾼 값 — 칸이 늘면 여기에도 더해야 시험이 통과한다(새 요청 쪽 칸을 빠뜨리지 않게)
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
    "styles": ["explanatory"],
    "styles_by_stratum": {"manual": ["plain_language"]},
    "audiences": ["officer"],
    "law_variant_kinds": ["quoted_explain"],  # 기본값과 같음 — 아래에서 따로 취급
    "speech_levels": {"officer": "handa"},
    "boundary_terms": ["이상"],
    "fact_checks": [
        "numbers"
    ],  # 검사 쪽 표지지만 요청 쪽 플러그인(rp.preserve_list·check_draft)이 읽음
    "judge_arm": {"mode": "single", "kind": "cost"},  # 판정 요청 짓는 법(갈래)
}
ALT_CHECK = {
    "c2_retry": True,
    "n_candidates": 2,
    "diversity_mode": "record",
    "diversity_floor": {"explanatory": 0.1},
    "jaccard_max": 0.9,
}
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
    "variants": 1,
    "min_chars": 50,
    # 생성 범위 고르기·부칙·보존 단위·동시 단위 수(엔진 gc-11 — D2-0498) — 어느 자리가 있나만 바꿈
    "part": {"of": 20, "take": [0]},
    "subsets": {"kci": {"of": 10, "take": [0]}},
    "police_ministries": ["경찰청"],
    "src_filters": {"precedent": {"사건종류명": ["형사"]}},
    "concurrency": 24,
    "exclude_addenda": True,
    "held_granularity": "item",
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
    "arms",
    "audits",
    "base",
    "judge_reuse",
    "judge_arms",
    "origin_units",
    "origin_texts",
}


def test_params_key_side_declared():
    """모든 파라미터 칸에 열쇠 쪽 표지가 있고(없으면 GenError), 도구 표에 남는 옛 칸이 없다."""
    fields = set(P.RephraseParams.model_fields)
    assert KEYS.undeclared_fields(fields, P.KEY_SIDE) == []
    assert set(P.KEY_SIDE) <= fields, "표에 있는데 모델에 없는 칸"
    assert all(v in KEYS.SIDES for v in P.KEY_SIDE.values())
    # 시험이 아는 칸 = 모델의 칸(역할·입력 산출 칸 제외) — 새 칸은 이 시험의 표에도 더해야 한다
    known = set(ALT_REQUEST) | set(ALT_CHECK) | set(ALT_RUN) | ROLE_OR_INPUT | SINGLE_CHOICE
    assert fields <= known, f"시험의 표에 없는 새 칸: {sorted(fields - known)}"


@pytest.mark.parametrize("field", sorted(set(ALT_REQUEST) - {"law_variant_kinds"}))
def test_request_side_param_moves_unit_key(field):
    k0, ck0 = keys_of()
    k1, ck1 = keys_of({field: ALT_REQUEST[field]})
    assert k1 != k0, f"요청 쪽 칸 {field} 를 바꿔도 unit_key 가 안 바뀜"


def test_law_variant_kinds_is_request_side_even_when_value_is_default_equal():
    assert KEYS.key_side_of("law_variant_kinds", P.KEY_SIDE) == "request"


@pytest.mark.parametrize("field", sorted(ALT_CHECK))
def test_check_side_param_moves_checker_version_but_not_unit_key(field):
    k0, ck0 = keys_of()
    k1, ck1 = keys_of({field: ALT_CHECK[field]})
    assert ck1 != ck0, f"검사 쪽 칸 {field} 를 바꿔도 checker_version 이 안 바뀜"
    assert k1 == k0, f"검사 쪽 칸 {field} 가 unit_key 를 흔들었음(GE38 분류 기준 위반)"


@pytest.mark.parametrize("field", sorted(ALT_RUN))
def test_run_side_param_moves_neither_key(field):
    k0, ck0 = keys_of()
    k1, ck1 = keys_of({field: ALT_RUN[field]})
    assert (k1, ck1) == (k0, ck0), f"실행 쪽 칸 {field} 가 열쇠를 바꿈"


def test_generator_and_judge_roles_and_served_model_are_in_the_unit_key():
    k0, _ = keys_of()
    env = env_of()
    env.ledger = SimpleNamespace(served_model="served-b")
    unit = SimpleNamespace(id="u1", sha256="sha-u1", assignment="explanatory/officer")
    assert U.unit_key_fn(env, unit)(0, None) != k0
    env2 = env_of()
    env2.judge_ledger = SimpleNamespace(served_model="served-j")
    env2.judge_spec = SimpleNamespace(repo=None, revision=None, request_fields=None)
    env2.judge_name = "judge-x"
    assert U.unit_key_fn(env2, unit)(0, None) != k0, "교차 판정이면 판정 모델이 열쇠에 듦"


def test_unit_key_carries_pack_plugins_and_engine_tree_and_checker_has_check_side_only():
    env = env_of()
    base = U.key_base(env)
    assert base["pack"] == PK.pack().identity() and base["gencore"]["version"] == GENCORE_VERSION
    assert base["harness"] == {"kind": "agent", "runner": "own", "version": "own-1"}
    assert {d["kind"] for d in base["plugins"]} == {
        "units",
        "assign",
        "context",
        "feedback",
        "llm_tool",
    }
    assert "c2_retry" not in base["params"] and "boundary_terms" in base["params"]
    assert base["params"]["fact_checks"], "요청 쪽 플러그인이 읽는 검사 쪽 칸은 요청 쪽에도 든다"
    ck = U.checker_version_of(env)
    assert ck.startswith("ck-") and len(ck) == 19


# ───────────────────────────── 후보 고르기 정렬 열쇠(GE32) ─────────────────────────────


def _cand(j, score, jac, n_failed=0):

    c1 = SimpleNamespace(failed=[{"check": "x"}] * n_failed)
    return Candidate(
        j,
        None,
        "t",
        c1,
        SimpleNamespace(score=score, jaccard=jac, as_dict=lambda: {"score": score, "jaccard": jac}),
    )


def test_select_plugin_gives_sort_key_tuples_rounded_to_six_places_and_none_jaccard_is_one():

    assert select_key(_cand(0, 0.1234567, None)) == (-0.123457, 1.0)
    assert select_key(_cand(1, 0.5, 0.12345678)) == (-0.5, 0.123457)
    scores = rank_scores([_cand(0, 0.3, 0.2), _cand(1, 0.3, None)])
    assert [s.key for s in scores] == [(-0.3, 0.2), (-0.3, 1.0)]
    assert scores[0].info == {
        "diversity": {"score": 0.3, "jaccard": 0.2}
    }  # 후보 장부에 다양성 측정이 실림
    # 엔진 순위 = (탈락 검사 수, 열쇠…, 후보 번호) — 옛 Candidate.rank 와 같은 순서
    cs = [
        _cand(0, 0.3, 0.2, n_failed=1),
        _cand(1, 0.2, 0.2),
        _cand(2, 0.2, 0.2),
        _cand(3, 0.9, None),
    ]
    got = sorted(cs, key=lambda c: (len(c.c1.failed), *select_key(c), c.j))
    assert [c.j for c in got] == [3, 1, 2, 0]
    assert [c.j for c in sorted(cs, key=lambda c: c.rank())] == [3, 1, 2, 0]
    assert PL.REGISTRY.get("select", "rp.most_diverse").fn is select_keys
