# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품 모듈은 시험 안에서 늦게 import(없는 이름이 수집을 깨지 않게), print 는 음성 대조 증거
"""ingest 계약 판 7 독립 시험 ① — 선언·생성 출처·provenance·손실 장부·권리·등록만·첨부 색인(test-engineer, HANDOFF 4b).

정본: docs/tools/ingest.md §12.1·§12.2·§12.5·§12.7·§12.8 ③·§12.9·§12.10(raw origin.subtype record 예약), spine.md §4 R6.
기대값은 계약 문안·독립 오라클(pmodel_testing.origin_rules·qa_oracle)에서 만든다. 합성 원천 = make_synthetic_qa_te 의 016(8 파일).
표본 실행·캐시 키·split 색인은 test_ingest_v7_te_sample.py.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import tomllib
from collections import Counter
from pathlib import Path

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import contract_v7 as C
from pmodel_testing import origin_rules as R
from pmodel_testing import qa_oracle as O

_spec = importlib.util.spec_from_file_location(
    "v7lib", Path(__file__).parent / "fixtures" / "v7_te" / "v7lib.py"
)
V7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V7)
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
KINDS = ("raw", "text", "qa")


def _tool() -> dict:
    with open(G.TOOL / "tool.toml", "rb") as f:
        return tomllib.load(f)


# ═══════════════════ 1. 선언(§12.9 tool.toml) ═══════════════════
def test_tool_contract_version_7():
    """판 7 이후 판(판 8, D2-0236)도 판 7 의 선언을 그대로 지니므로 판 번호는 7 이상."""
    assert _tool()["tool"]["contract_version"] >= C.CONTRACT_VERSION_V7


def test_tool_parameters_v7():
    t = _tool()
    p = t["parameters"]
    probs = [f"[parameters] 에 {k} 없음" for k in C.TOOL_PARAMS_ADDED if k not in p]
    if tuple(p.get("rights", {}).get("keys") or ()) != C.RIGHT_ACTIONS_V7:
        probs.append(f"rights.keys {p.get('rights', {}).get('keys')}")
    if p.get("origin_method", {}).get("enum") != C.ORIGIN_METHOD_V7:
        probs.append(f"origin_method.enum {p.get('origin_method', {}).get('enum')}")
    if "register_only" in p and p["register_only"].get("default") is not False:
        probs.append("register_only 기본값이 false 가 아님")
    assert not probs, probs


def test_tool_postchecks_measures_errors_v7():
    t = _tool()
    probs = []
    by_role = {}
    for pr in t.get("produces", []):
        by_role[pr.get("role")] = pr
    for role, names in C.TOOL_POSTCHECKS_ADDED.items():
        have = set((by_role.get(role) or {}).get("postcheck", []))
        probs += [f"{role} postcheck 에 {n} 없음" for n in names if n not in have]
    for role in ("text", "qa"):
        if (by_role.get(role) or {}).get("provenance_rule") != "record_origin":
            probs.append(f"[[produces]] {role} provenance_rule ≠ record_origin")
    names = set(t["measures"]["names"])
    probs += [f"[measures] 에 {n} 없음" for n in C.TOOL_MEASURES_ADDED if n not in names]
    probs += [
        f"[errors] 에 {e} 없음"
        for e in (*C.TOOL_ERRORS_ADDED, *C.SPINE_ERRORS_ADDED)
        if e not in t["errors"]
    ]
    sc = t["errors"].get("split_index_changed", {})
    if sc and (sc.get("class"), sc.get("exit")) != ("data", 2):
        probs.append(f"split_index_changed class·exit {sc.get('class')}·{sc.get('exit')} ≠ data·2")
    ii = t["errors"].get("input_is_sample", {})
    if ii and (ii.get("class"), ii.get("exit")) != ("input", 2):
        probs.append(f"input_is_sample class·exit {ii.get('class')}·{ii.get('exit')} ≠ input·2")
    assert not probs, probs


# ═══════════════════ 2. 판 7 실행 — 생성 출처·provenance·장부(§12.1·§12.2·§12.5) ═══════════════════
@pytest.fixture(scope="module")
def v7(tmp_path_factory):
    base = tmp_path_factory.mktemp("v7te")
    corpus = V7.MK.build(base / "corpus", "main")
    over = {"review": V7.REVIEW, "third_party_excerpt": ["context"]}
    r = V7.run(corpus, base / "out", **over)
    return {"base": base, "corpus": corpus, "out": base / "out", "proc": r, "over": over}


def _arts(v7):
    V7.ok(v7["proc"], "판 7 실행")
    return V7.arts(v7["out"])


def test_v7_run_produces_three(v7):
    assert set(_arts(v7)) == set(KINDS)


def test_v7_records_pass_declared_oracle(v7):
    a = _arts(v7)
    p = V7.params()["params"]
    rep = A.failures(
        O.check_qa_jsonl(
            a["qa"], TYPES, text_art=a["text"], qa_id_fields=p["qa_id_fields"], source=p["source"]
        )
    )
    assert not rep, {k: v[:2] for k, v in rep.items()}
    assert "qa.origin_review_shape" in O.checks_for(O.load_spec(TYPES)), (
        "types.toml 이 판 7 검사를 선언하지 않음"
    )


def test_v7_origin_parts_rule(v7):
    """§12.1 채우기 규칙 — 파라미터(원천 항목 값)와 기록만으로 다시 셈. review 는 기록마다 원천 값 그대로."""
    a = _arts(v7)
    rp = V7.resolved(a["qa"])["params"]
    recs = A.read_records(a["qa"])
    docs = {d["id"]: d for d in A.read_documents(a["text"])}
    spec = O.load_spec(TYPES)
    probs = R.origin_parts_rule_problems(recs, rp, spec["kind_shape"], docs)
    assert recs and not probs, probs[:5]
    assert {json.dumps(r["review"], sort_keys=True) for r in recs} == {
        json.dumps(V7.REVIEW, sort_keys=True)
    }
    with_ctx = [r for r in recs if r["metadata"]["origin_parts"]["context"] is not None]
    assert with_ctx and all(r["metadata"]["third_party_excerpt"] == ["context"] for r in with_ctx)


def test_v7_review_default_when_absent(tmp_path, v7):
    """§12.3: review 가 없는 원천 → 기록마다 {level none, by unknown, coverage []}(가장 보수적)."""
    r = V7.run(v7["corpus"], tmp_path / "out")
    V7.ok(r, "review 없음")
    recs = A.read_records(V7.arts(tmp_path / "out")["qa"])
    assert recs and all(x["review"] == R.REVIEW_DEFAULT for x in recs), {
        json.dumps(x["review"]) for x in recs
    }
    assert all(x["metadata"]["third_party_excerpt"] == [] for x in recs)


def test_v7_docs_origin_and_third_party(v7):
    """§12.1 text_jsonl: 원천에 origin_method 가 있으면 모든 문서에, qa_context + third_party_excerpt∋context ⇒ third_party_document."""
    a = _arts(v7)
    docs = A.read_documents(a["text"])
    probs = R.doc_origin_problems(docs, V7.resolved(a["text"])["params"])
    assert docs and not probs, probs[:5]
    rep = A.failures(A.check_text_jsonl(a["text"], TYPES))
    assert not rep, rep


@pytest.mark.parametrize("kind", ["text", "qa"])
def test_v7_provenance_derived(v7, kind):
    """§12.2: manifest provenance_class = 제외되지 않은 기록·문서의 출처가 모두 같으면 그 값(합성 016 = human), raw = human."""
    a = _arts(v7)
    units = A.read_records(a["qa"]) if kind == "qa" else A.read_documents(a["text"])
    want = R.derive_provenance(units, default="human", qa=kind == "qa")
    assert G.manifest(a[kind])["provenance_class"] == want
    assert G.manifest(a["raw"])["provenance_class"] == "human"


def test_v7_provenance_llm_assisted(tmp_path, v7):
    """origin_method = llm_assisted 원천 → qa·text manifest 등급 llm_assisted(타입 기본값 human 이 아님 — record_origin)."""
    r = V7.run(v7["corpus"], tmp_path / "out", origin_method="llm_assisted", review=V7.REVIEW)
    V7.ok(r, "llm_assisted")
    a = V7.arts(tmp_path / "out")
    assert G.manifest(a["qa"])["provenance_class"] == "llm_assisted"
    assert G.manifest(a["text"])["provenance_class"] == "llm_assisted"
    assert {d["metadata"].get("origin_method") for d in A.read_documents(a["text"])} == {
        "llm_assisted"
    }


def test_v7_provenance_follows_context_part(tmp_path, v7):
    """origin_parts.context = human 이면 지문 문서 등급 human, 기록은 llm_assisted — 기록·문서 출처가 갈리지 않음(§12.1·§12.2)."""
    r = V7.run(
        v7["corpus"],
        tmp_path / "out",
        origin_method="llm_assisted",
        review=V7.REVIEW,
        origin_parts={"context": "human"},
    )
    V7.ok(r, "origin_parts.context")
    a = V7.arts(tmp_path / "out")
    assert G.manifest(a["text"])["provenance_class"] == "human"
    assert G.manifest(a["qa"])["provenance_class"] == "llm_assisted"
    recs = A.read_records(a["qa"])
    assert {x["metadata"]["origin_parts"]["context"] for x in recs if x["doc_ref"]} == {"human"}


def test_v7_measures_new(v7):
    """§12.1 끝·§12.4·§12.8 ③: 새 measures 의 값(전체 실행·대화 없음·register_only 아님)."""
    a = _arts(v7)
    probs = []
    for k in KINDS:
        m = V7.measures(a[k])
        for name in (
            "ingest.ledger",
            "ingest.sample",
            "ingest.extrapolated_full",
            "ingest.peak_rss_mb",
            "ingest.records_register_only_excluded",
        ):
            if name not in m:
                probs.append(f"{k}: {name} 없음")
        if m.get("ingest.sample") is not None or m.get("ingest.extrapolated_full") is not None:
            probs.append(f"{k}: 전체 실행인데 sample·extrapolated_full 이 null 이 아님")
        if m.get("ingest.records_register_only_excluded") is not None:
            probs.append(
                f"{k}: register_only 아님·하위 없음인데 records_register_only_excluded ≠ null"
            )
        pr = m.get("ingest.peak_rss_mb")
        if not (isinstance(pr, (int, float)) and not isinstance(pr, bool) and pr > 0):
            probs.append(f"{k}: peak_rss_mb = {pr!r}(언제나 값)")
    mq = V7.measures(a["qa"])
    recs = A.read_records(a["qa"])
    if mq.get("ingest.qa_by_origin") != dict(Counter(r["metadata"]["origin_method"] for r in recs)):
        probs.append(f"qa_by_origin {mq.get('ingest.qa_by_origin')}")
    if mq.get("ingest.qa_dialogue_messages") != {"p50": 0, "p90": 0, "max": 0}:
        probs.append(
            f"대화 없음인데 qa_dialogue_messages {mq.get('ingest.qa_dialogue_messages')}(세 값 0)"
        )
    for name in ("ingest.qa_messages_by_role", "ingest.qa_role_unmapped"):
        if mq.get(name) != {}:
            probs.append(f"대화 없음인데 {name} = {mq.get(name)!r}(빈 dict — null 아님)")
    assert not probs, probs


def test_v7_ledger_closure_oracle(v7):
    """§12.5 ①② 보존식(독립 오라클) + ③ 일부: files_registered = raw input_files, units_emitted = 실제로 쓴 수."""
    a = _arts(v7)
    probs = []
    for k in KINDS:
        led = V7.measures(a[k]).get("ingest.ledger")
        probs += [f"{k}: {p}" for p in R.ledger_problems(led)]
    if probs:
        pytest.fail(str(probs))
    mr = V7.measures(a["raw"])
    lr = mr["ingest.ledger"]
    n_files = len(V7.located(v7["corpus"]))
    if not (
        lr["files_located"] == lr["files_registered"] == mr["ingest.input_files"] == n_files
        and lr["files_sampled_out"] == 0
    ):
        probs.append(
            f"raw: located {lr['files_located']} registered {lr['files_registered']} input_files "
            f"{mr['ingest.input_files']} sampled_out {lr['files_sampled_out']} (찾은 파일 {n_files})"
        )
    # §12.5 ④ 「units_emitted = 실제로 쓴 문서·QA 기록 수」 — 구현이 고른 해석(회차 4b, progress.md 4b-1)을 고정: 산출물마다 자기가 쓴
    # 단위만 키로(raw 는 쓰는 단위가 없어 {}, text 는 documents 만, qa 는 qa_records 만). 「없음」을 0 으로 채우지 않음.
    lu = lr["units_emitted"]
    if lu != {}:
        probs.append(f"raw units_emitted {lu} ≠ {{}}")
    ld = V7.measures(a["text"])["ingest.ledger"]["units_emitted"]
    if ld != {"documents": len(A.read_documents(a["text"]))}:
        probs.append(f"text units_emitted {ld} ≠ 문서 {len(A.read_documents(a['text']))}")
    lq = V7.measures(a["qa"])["ingest.ledger"]["units_emitted"]
    if lq != {"qa_records": len(A.read_records(a["qa"]))}:
        probs.append(f"qa units_emitted {lq} ≠ 기록 {len(A.read_records(a['qa']))}")
    rr = mr.get("ingest.records_read")
    if rr is not None and lr["records_read"] != rr:
        probs.append(f"ledger.records_read {lr['records_read']} ≠ ingest.records_read {rr}")
    assert not probs, probs


def test_ledger_oracle_catches_broken_balance():
    """오라클 대조군: 보존식이 어긋난 장부·키 없는 장부·「없음」을 0 으로 세면 잡힘."""
    good = {
        "files_located": 8,
        "files_sampled_out": 0,
        "files_registered": 8,
        "files_excluded": {},
        "files_read": 8,
        "records_read": 10,
        "records_excluded": {"parse_error": 1},
        "records_emitted": 8,
        "records_without_output": 1,
        "units_emitted": {"documents": 5, "qa_records": 0},
    }
    assert R.ledger_problems(good) == []
    for name, bad in [
        ("① 파일 합", {**good, "files_registered": 7}),
        ("② 레코드 합", {**good, "records_emitted": 9}),
        ("키 없음", {k: v for k, v in good.items() if k != "records_without_output"}),
        ("null 칸", {**good, "files_read": None}),
        ("사유 밖", {**good, "records_excluded": {"dedup": 1, "parse_error": 0}}),
    ]:
        p = R.ledger_problems(bad)
        print(f"장부 오라클 대조[{name}] →", p[:1])
        assert p, name


def _scratch(v7, tmp_path) -> dict[str, Path]:
    a = _arts(v7)
    out = {}
    for k, d in a.items():
        out[k] = tmp_path / k
        shutil.copytree(d, out[k])
    return out


LEDGER_BREAKS = [
    (
        "records_emitted +1(② 깨짐)",
        "qa",
        lambda led: {**led, "records_emitted": led["records_emitted"] + 1},
    ),
    ("files_read −1(① 깨짐)", "raw", lambda led: {**led, "files_read": led["files_read"] - 1}),
    (
        "located·sampled_out 함께 +1(①② 유지, 전체 실행인데 표본 몫)",
        "text",
        lambda led: {
            **led,
            "files_located": led["files_located"] + 1,
            "files_sampled_out": led["files_sampled_out"] + 1,
        },
    ),
    (
        "units_emitted 거짓(①② 유지 — ③④)",
        "qa",
        lambda led: {
            **led,
            "units_emitted": {
                **led["units_emitted"],
                "qa_records": led["units_emitted"].get("qa_records", 0) + 1,
            },
        },
    ),
    (
        "records_without_output 를 excluded 로 옮김(③ 기존 measure 와 다름)",
        "text",
        lambda led: (
            {
                **led,
                "records_without_output": 0,
                "records_excluded": {
                    **led["records_excluded"],
                    "parse_error": led["records_excluded"].get("parse_error", 0)
                    + led["records_without_output"],
                },
            }
            if led["records_without_output"]
            else {**led, "records_read": led["records_read"] + 1, "records_without_output": 1}
        ),
    ),
]


@pytest.mark.parametrize(("name", "kind", "fn"), LEDGER_BREAKS, ids=[x[0] for x in LEDGER_BREAKS])
def test_product_ledger_closure_negative(v7, tmp_path, name, kind, fn):
    """§12.5: 장부를 일부러 어긋낸 산출물 → 제품 postcheck 의 ingest.ledger_closure 가 잡음(같은 이름)."""
    s = _scratch(v7, tmp_path)
    V7.set_measure(s[kind], "ingest.ledger", fn)
    probs = V7.postcheck(kind, s[kind], v7["corpus"], s)
    hit = [p for p in probs if p.startswith("ingest.ledger_closure")]
    print(f"장부 음성[{name}] → {hit[:1] or probs[:2]}")
    assert hit, f"{name}: ingest.ledger_closure 가 잡지 못함 — {probs[:4]}"


def test_product_postcheck_clean_on_v7_run(v7):
    """대조 기준: 손대지 않은 판 7 산출물은 제품 postcheck 세 가지 모두 통과(위 음성 대조가 무엇 때문에 걸렸는지의 기준)."""
    a = _arts(v7)
    probs = {k: V7.postcheck(k, a[k], v7["corpus"], a) for k in KINDS}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def _rewrite_records(qa: Path, fn) -> None:
    recs = A.read_records(qa)
    fn(recs)
    for f in (qa / "records").iterdir():
        f.unlink()
    G.write_zst_lines(qa / "records" / "shard_000000.jsonl.zst", recs)


ORIGIN_BREAKS = [
    (
        "answer 출처를 바꿈",
        lambda recs: recs[0]["metadata"]["origin_parts"].update(answer="llm_assisted"),
    ),
    (
        "있는 질문의 question 을 null",
        lambda recs: recs[0]["metadata"]["origin_parts"].update(question=None),
    ),
    (
        "third_party_excerpt 비움",
        lambda recs: [r["metadata"].update(third_party_excerpt=[]) for r in recs],
    ),
    (
        "review 를 원천 값과 다르게",
        lambda recs: recs[0].update(review={"level": "full", "by": "expert", "coverage": []}),
    ),
]


@pytest.mark.parametrize(("name", "fn"), ORIGIN_BREAKS, ids=[x[0] for x in ORIGIN_BREAKS])
def test_product_origin_parts_rule_negative(v7, tmp_path, name, fn):
    """§12.1: 채우기 규칙을 어긴 기록 → 제품 postcheck ingest.origin_parts_rule(그리고 독립 오라클)."""
    s = _scratch(v7, tmp_path)
    _rewrite_records(s["qa"], fn)
    probs = V7.postcheck("qa", s["qa"], v7["corpus"], s)
    mine = R.origin_parts_rule_problems(
        A.read_records(s["qa"]),
        V7.resolved(s["qa"])["params"],
        O.load_spec(TYPES)["kind_shape"],
        {d["id"]: d for d in A.read_documents(s["text"])},
    )
    hit = [p for p in probs if p.startswith("ingest.origin_parts_rule")]
    print(f"채우기 음성[{name}] 제품 → {hit[:1] or probs[:2]} / 오라클 → {mine[:1]}")
    assert mine, "오라클이 잡지 못함(시험이 틀림)"
    assert hit, f"{name}: ingest.origin_parts_rule 가 잡지 못함 — {probs[:4]}"


@pytest.mark.parametrize("kind", ["text", "qa"])
def test_product_provenance_derivation_negative(v7, tmp_path, kind):
    """§12.2: manifest provenance_class 를 유도값과 다르게(mixed) → ingest.provenance_derivation."""
    s = _scratch(v7, tmp_path)
    m = G.manifest(s[kind])
    m["provenance_class"] = "mixed"
    (s[kind] / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    probs = V7.postcheck(kind, s[kind], v7["corpus"], s)
    hit = [p for p in probs if p.startswith("ingest.provenance_derivation")]
    print(f"provenance 음성[{kind} mixed] → {hit[:1] or probs[:2]}")
    assert hit, probs[:4]


def test_product_doc_third_party_negative(v7, tmp_path):
    """문서의 third_party_document 를 지움 → 제품 text postcheck 가 잡음(§12.1 채우기 규칙 — 검사 이름은 계약이 정하지 않음)."""
    s = _scratch(v7, tmp_path)
    for sh in sorted((s["text"] / "documents").glob("shard_*.jsonl.zst")):
        rows = G.read_zst_rows(sh)
        for r in rows:
            r["metadata"].pop("third_party_document", None)
        G.write_zst_lines(sh, rows)
    probs = V7.postcheck("text", s["text"], v7["corpus"], s)
    print("third_party_document 음성 →", probs[:2])
    assert probs


# ═══════════════════ 3. 권리 10개(§12.7) ═══════════════════
def test_v7_manifest_rights_10(v7):
    """manifest rights 키 = 행위 10개, 적히지 않은 새 셋 = deny."""
    a = _arts(v7)
    for k in KINDS:
        rights = G.manifest(a[k])["rights"]
        assert tuple(sorted(rights)) == tuple(sorted(C.RIGHT_ACTIONS_V7)), (k, sorted(rights))
        assert all(
            rights[x] == "deny"
            for x in ("serve_passage", "cross_border_process", "release_weights")
        ), rights


def test_v7_manifest_rights_passes_given(tmp_path, v7):
    rights = {**V7.MK.RIGHTS, "serve_passage": "poc_only"}
    r = V7.run(v7["corpus"], tmp_path / "out", rights=rights)
    V7.ok(r, "serve_passage poc_only")
    assert G.manifest(V7.arts(tmp_path / "out")["raw"])["rights"]["serve_passage"] == "poc_only"


def test_v7_unknown_right_rejected(tmp_path, v7):
    """음성 대조: 행위 목록 밖 키(publish_weights — §12.7 이 기각한 초안 이름) → rights_unknown_action, 산출물 없음."""
    r = V7.run(v7["corpus"], tmp_path / "out", rights={**V7.MK.RIGHTS, "publish_weights": "deny"})
    msg = (r.stdout + r.stderr).replace(
        str(tmp_path), "<tmp>"
    )  # 시험 이름이 든 임시 경로가 단언을 헛통과시키지 않게
    print("권리 음성[publish_weights] → 종료코드", r.returncode)
    assert r.returncode == 2 and "rights_unknown_action" in msg, msg[-800:]
    assert not G.find_artifacts(tmp_path / "out")


# ═══════════════════ 4. 등록만(§12.8 ③, R6) ═══════════════════
@pytest.fixture(scope="module")
def regonly(tmp_path_factory, v7):
    base = tmp_path_factory.mktemp("v7regonly")
    r = V7.run(v7["corpus"], base / "out", register_only=True)
    return {"out": base / "out", "proc": r, "corpus": v7["corpus"]}


def test_register_only_all_files_registered_no_output(regonly):
    V7.ok(regonly["proc"], "register_only")
    a = V7.arts(regonly["out"])
    assert set(a) == set(KINDS), "정적 역할 집합(빈 text·qa 산출물)을 지켜야 함"
    rows = V7.raw_rows(a["raw"])
    want = {p for p, _ in V7.located(regonly["corpus"])}
    assert {r["path"] for r in rows} == want
    assert all(
        r["triage"]["exclude_reason"] == "register_only" and "register_only" in r["triage"]["flags"]
        for r in rows
    )
    assert A.read_documents(a["text"]) == [] and A.read_records(a["qa"]) == []


def test_register_only_ledger_and_measure(regonly, v7):
    """records_excluded.register_only = 그 파일들의 레코드 수(=전체 실행의 records_read), emitted 0, 측정값 null 아님."""
    V7.ok(regonly["proc"], "register_only")
    a = V7.arts(regonly["out"])
    full = V7.measures(_arts(v7)["raw"])
    for k in KINDS:
        m = V7.measures(a[k])
        led = m["ingest.ledger"]
        assert not R.ledger_problems(led), (k, R.ledger_problems(led))
        # 레코드는 지금 셈법대로 읽어 셈(§12.5 files_read 주석) — 전체 실행과 records_read 가 같고 하나도 내지 않음
        assert led["records_read"] == full["ingest.ledger"]["records_read"], (k, led)
        assert (
            led["records_emitted"] == 0 and (led["records_excluded"].get("register_only") or 0) > 0
        ), (k, led)
        assert (
            m["ingest.records_register_only_excluded"] == led["records_excluded"]["register_only"]
        ), (k, m)


def test_register_only_differs_from_full_identity(regonly, v7):
    V7.ok(regonly["proc"], "register_only")
    a, b = V7.arts(regonly["out"]), _arts(v7)
    assert G.manifest(a["raw"])["derivation_key"] != G.manifest(b["raw"])["derivation_key"]


def test_register_only_subsets(tmp_path, v7):
    """§12.8 ③ 하위: register_only_subsets = [tableqa] → 그 하위 기록 없음, 그 레코드 수가 register_only 칸에.
    [해석] 016 의 하위는 파일 단위(TL_tableqa.json)라 그 raw 행이 exclude_reason = register_only."""
    r = V7.run(v7["corpus"], tmp_path / "out", register_only_subsets=["tableqa"])
    V7.ok(r, "register_only_subsets")
    a = V7.arts(tmp_path / "out")
    recs = A.read_records(a["qa"])
    full_by_subset = V7.measures(_arts(v7)["qa"])["ingest.qa_by_subset"]
    assert recs and "tableqa" not in {x["metadata"]["subset"] for x in recs}
    m = V7.measures(a["qa"])
    assert (
        m["ingest.records_register_only_excluded"] is not None
        and m["ingest.records_register_only_excluded"] > 0
    ), m
    assert (
        m["ingest.ledger"]["records_excluded"].get("register_only")
        == m["ingest.records_register_only_excluded"]
    )
    assert full_by_subset.get("tableqa"), "fixture 에 tableqa 기록이 있어야 이 시험이 뜻이 있음"
    row = next(x for x in V7.raw_rows(a["raw"]) if x["path"].endswith("TL_tableqa.json"))
    assert row["triage"]["exclude_reason"] == "register_only", row["triage"]


def _shim_recipe(tmp_path: Path, config_local: str, sources_edit=None) -> tuple[Path, Path]:
    import ingest_v3_lib as V

    corpus = tmp_path / "corpus"
    loc = G.sources_toml()["aihub_mrc016"]["location"][0].rsplit("/", 1)[0]
    shutil.copytree(V7.MK.build(tmp_path / "qa_src", "main") / V7.DIR, corpus / loc)
    rec = V.copy_recipe(tmp_path / "recipe", sources_edit=sources_edit, config_local=config_local)
    return corpus, rec


def _shim(tmp_path, value: str, *, source: bool = True):
    corpus, rec = _shim_recipe(tmp_path, V7.use_only({"aihub_mrc016": value}))
    out = tmp_path / "out"
    extra = ("--source", "aihub_mrc016") if source else ()
    return G.run_register(corpus, out, tmp_path / "work", recipe=rec, extra=extra), out


def test_enabled_by_register_only_via_recipe(tmp_path):
    """R6: config 값 register_only → 실행하되 spine(여기서는 register shim)이 register_only = true 를 넣음 — --source 직접 지정도 넘지 않음."""
    r, out = _shim(tmp_path, "register_only")
    V7.ok(r, "shim register_only")
    a = G.find_artifacts(out)
    raw = G.one(a, "aihub-mrc016-raw")
    assert V7.resolved(raw)["params"].get("register_only") is True
    assert A.read_records(G.one(a, "aihub-mrc016-qa")) == []
    assert all(x["triage"]["exclude_reason"] == "register_only" for x in V7.raw_rows(raw))


@pytest.mark.parametrize("value", ["false", "cpt_subsample", "partial"])
def test_enabled_by_other_values_skip(tmp_path, value):
    """R6: true·register_only 밖의 값은 건너뜀(--source 없이 돌릴 때)."""
    r, out = _shim(tmp_path, value, source=False)
    V7.ok(r, f"shim {value}")
    assert not any(n.startswith("aihub-mrc016") for n in G.find_artifacts(out)), sorted(
        G.find_artifacts(out)
    )


def test_recipe_cannot_give_register_only(tmp_path):
    """§12.9 [precheck]·R6: 레시피가 register_only 를 직접 주면 거부(spine 만 넣음) — run 의 params_from_config 에 넣은 사본."""
    corpus, rec = _shim_recipe(tmp_path, V7.use_only({"aihub_mrc016": "true"}))
    y = (rec / "recipe.yaml").read_text(encoding="utf-8")
    anchor = "        source_entry: aihub_mrc016\n        params_from_config:\n"
    assert anchor in y, "recipe.yaml aihub_mrc016 run 모양이 바뀜 — 시험을 다시 맞춤"
    (rec / "recipe.yaml").write_text(
        y.replace(anchor, anchor + "          register_only: qa.collect\n"), encoding="utf-8"
    )
    r = G.run_register(
        corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "aihub_mrc016")
    )
    msg = (r.stdout + r.stderr).replace(
        str(tmp_path), "<tmp>"
    )  # 시험 이름이 든 임시 경로가 단언을 헛통과시키지 않게
    print(
        "레시피 음성[register_only 직접] → 종료코드",
        r.returncode,
        next((x for x in msg.splitlines() if "register_only" in x), "")[:160],
    )
    assert r.returncode == 2 and "register_only" in msg and "input_missing" not in msg, msg[
        -1000:
    ]  # 다른 이유의 헛통과 막음
    assert not G.find_artifacts(tmp_path / "out")


def test_register_only_subsets_overlap_rejected(tmp_path):
    """R5: register_only_subsets 와 out_of_scope_subsets 가 겹치면 거부(레시피 run 이 그 원천을 쓸 때)."""
    import re as _re

    def edit(t):
        head = _re.search(r"^\[aihub_mrc016\][^\n]*\n", t, _re.M)
        return (
            t[: head.end()]
            + 'register_only_subsets = ["tableqa"]\nout_of_scope_subsets = ["tableqa"]\n'
            + t[head.end() :]
        )

    corpus, rec = _shim_recipe(tmp_path, V7.use_only({"aihub_mrc016": "true"}), sources_edit=edit)
    r = G.run_register(
        corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "aihub_mrc016")
    )
    msg = (r.stdout + r.stderr).replace(
        str(tmp_path), "<tmp>"
    )  # 시험 이름이 든 임시 경로가 단언을 헛통과시키지 않게
    print(
        "R5 음성[하위 겹침] → 종료코드",
        r.returncode,
        next((x for x in msg.splitlines() if "register_only_subsets" in x), "")[:160],
    )
    assert r.returncode == 2 and "register_only_subsets" in msg and "input_missing" not in msg, msg[
        -1000:
    ]


def test_review_required_for_llm_qa_source(tmp_path):
    """R5: origin_method ∈ {llm_permitted, llm_assisted} 인 QA 원천을 run 이 쓰면 review 필수 — 없으면 거부."""
    import re as _re

    def edit(t):
        head = _re.search(r"^\[aihub_mrc016\][^\n]*\n", t, _re.M)
        m = _re.compile(r"^origin_method = [^\n]*$", _re.M).search(t, head.end())
        return t[: m.start()] + 'origin_method = "llm_assisted"' + t[m.end() :]

    corpus, rec = _shim_recipe(tmp_path, V7.use_only({"aihub_mrc016": "true"}), sources_edit=edit)
    r = G.run_register(
        corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "aihub_mrc016")
    )
    msg = (r.stdout + r.stderr).replace(
        str(tmp_path), "<tmp>"
    )  # 시험 이름이 든 임시 경로가 단언을 헛통과시키지 않게
    print(
        "R5 음성[llm_assisted 인데 review 없음] → 종료코드",
        r.returncode,
        next((x for x in msg.splitlines() if "review" in x), "")[:160],
    )
    assert r.returncode == 2 and "review" in msg and "input_missing" not in msg, msg[-1000:]


# ═══════════════════ 5. 첨부 색인 kind = record 거부(§12.10 4b — raw origin.subtype 예약) ═══════════════════
def test_attach_index_kind_record_rejected(tmp_path, synth_corpus):
    corpus = G.overlay_corpus(tmp_path / "corpus", synth_corpus)
    idx = corpus / "lawcorpus/admrul/files.jsonl"
    rows = [json.loads(x) for x in idx.read_text(encoding="utf-8").splitlines() if x.strip()]
    pa = {
        **G.params_for("admrul"),
        "history_versions": "register_only",
    }  # config sources.use.admrul_history_versions
    good = V7.precheck(pa, corpus, tmp_path / "out")
    rows[0]["kind"] = "record"
    idx.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    bad = V7.precheck(pa, corpus, tmp_path / "out")
    hit = [
        f
        for f in bad
        if f.error == "input_schema_mismatch"
        and "record" in f.message.replace(str(tmp_path), "<tmp>")
    ]
    print("첨부 색인 음성[kind=record] →", [(f.error, f.message[:100]) for f in hit[:1]])
    assert not good, [(f.error, f.message[:100]) for f in good]
    assert hit, [(f.error, f.message[:100]) for f in bad]
