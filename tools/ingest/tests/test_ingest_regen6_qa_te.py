# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력 증거, 한글 문장부호
"""ingest 재생성 회차(계약 판 6) 독립 시험 ② — origin_model·문항 id 겹침 짝짓기·dialect (c)·[adapters] 대조 (test-engineer).

계약 정본: docs/tools/ingest.md §2.2(QA 기록 metadata.origin_model)·§2.3(파라미터 origin_model)·§3(id 겹침 :N)·§11.7.1,
types.toml qa_jsonl(qa_record.required_fields), tool.toml [adapters]·[parameters].

- origin_model: llm_permitted ⇔ 비지 않은 문자열, 그 밖은 null — 기록(제품 postcheck·오라클 교차 음성), precheck(QA 어댑터만,
  한 번에 모아), shim(sources.toml → 파라미터 → 기록) 전달, NFC.
- 결함 ① 재발 방지: 같은 문단 안 11번 겹침(두 자리 순번)·다른 파일의 같은 열쇠 — 기록이 자기 원천 문항과 짝지어지는지. 제품 음성
  (덮어쓰기·문자열 정렬)을 제품 postcheck(qa_offset_recheck)가 잡는지.
- dialect (c) 「표 바로 뒤 붙은 줄」: 계약 기대값 = 제품 checks.dialect_problems = 오라클 pmodel_testing.dialect, markdown-it 은 따로.
- [adapters] 대조: tool-builder 의 대조 시험이 어긋난 사본(선언·상수 양쪽)을 잡는지, 동작(precheck)과 파라미터 표가 선언과 맞는지.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import unicodedata
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import ingest_v3_lib as V
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import dialect as D
from pmodel_testing import qa_oracle as O

MK = L.te_module()
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
Q = MK.Q
NFD_MODEL = unicodedata.normalize("NFD", "가상모델-1")


def _ok(r, what=""):
    assert r.returncode == 0, (
        f"{what} 종료코드 {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-1500:]}"
    )


def _llm_params(adapter: str, model: str | None) -> dict:
    p = copy.deepcopy(MK.params(adapter))
    p["params"]["origin_method"] = "llm_permitted"
    if model is not None:
        p["params"]["origin_model"] = model
    return p


@pytest.fixture(scope="module")
def te(tmp_path_factory):
    base = tmp_path_factory.mktemp("regen6qa")
    corpus = MK.build(base / "corpus", "main")
    procs = {
        "unknown": L.run_qa("mrc016", corpus, base / "out_u"),
        "llm": L.run_qa("mrc016", corpus, base / "out_l", params=_llm_params("mrc016", NFD_MODEL)),
    }
    return {
        "base": base,
        "corpus": corpus,
        "out": {"unknown": base / "out_u", "llm": base / "out_l"},
        "procs": procs,
    }


def _arts(te, which):
    _ok(te["procs"][which], which)
    return L.arts(te["out"][which], "mrc016")


# ═══════════════════════ 1. origin_model ═══════════════════════
def origin_model_problems(recs: list[dict]) -> list[str]:
    """types.toml qa_record.required_fields 의 origin_model 조건을 이 시험이 따로 적은 것 — 키 없음은 null 과 다르다."""
    probs = []
    for r in recs:
        m = r["metadata"]
        if "origin_model" not in m:
            probs.append(f"{r['id']}: metadata.origin_model 키 없음")
            continue
        om = m["origin_model"]
        if m["origin_method"] == "llm_permitted":
            if not (isinstance(om, str) and om.strip()):
                probs.append(f"{r['id']}: llm_permitted 인데 origin_model={om!r}")
        elif om is not None:
            probs.append(f"{r['id']}: {m['origin_method']} 인데 origin_model={om!r}")
    return probs


def test_origin_model_null_when_not_llm_permitted(te):
    recs = A.read_records(_arts(te, "unknown")["qa"])
    assert recs and {r["metadata"]["origin_method"] for r in recs} == {"unknown"}
    assert not origin_model_problems(recs)
    assert {r["metadata"]["origin_model"] for r in recs} == {None}


def test_origin_model_llm_permitted_run(te):
    """llm_permitted + 생성 모델 이름(NFD 로 줌) → 모든 기록에 NFC 이름, 제품 실행·오라클 통과, 본문 params 에 실림."""
    ar = _arts(te, "llm")
    recs = A.read_records(ar["qa"])
    assert {(r["metadata"]["origin_method"], r["metadata"]["origin_model"]) for r in recs} == {
        ("llm_permitted", unicodedata.normalize("NFC", NFD_MODEL))
    }
    assert not origin_model_problems(recs)
    params = MK.params("mrc016")["params"]
    rep = A.failures(
        O.check_qa_jsonl(
            ar["qa"],
            TYPES,
            text_art=ar["text"],
            qa_id_fields=params["qa_id_fields"],
            source=params["source"],
        )
    )
    assert "qa_record.required_fields" not in rep, rep
    assert V.read_resolved(ar["qa"])[1]["params"].get("origin_model") is not None
    # 정체성: 생성 출처가 바뀌면 qa 는 새 산출물(같은 corpus 의 unknown 실행과 content_id 다름)
    assert (
        G.manifest(ar["qa"])["content_id"] != G.manifest(_arts(te, "unknown")["qa"])["content_id"]
    )


def _set(rid, **kw):
    def f(recs):
        next(r for r in recs if r["id"] == rid)["metadata"].update(kw)

    return f


def _drop_key(rid):
    def f(recs):
        next(r for r in recs if r["id"] == rid)["metadata"].pop("origin_model")

    return f


ORIGIN_CROSS = [
    (
        "llm_permitted 인데 null",
        "unknown",
        _set(Q + "Q601", origin_method="llm_permitted", origin_model=None),
    ),
    (
        "llm_permitted 인데 빈 문자열",
        "unknown",
        _set(Q + "Q601", origin_method="llm_permitted", origin_model=""),
    ),
    (
        "llm_permitted 인데 공백만",
        "unknown",
        _set(Q + "Q601", origin_method="llm_permitted", origin_model="  "),
    ),
    ("unknown 인데 값 있음", "unknown", _set(Q + "Q601", origin_model="가상모델-1")),
    (
        "human 인데 값 있음",
        "unknown",
        _set(Q + "Q601", origin_method="human", origin_model="가상모델-1"),
    ),
    ("llm_permitted 기록에서 이름을 null 로", "llm", _set(Q + "Q601", origin_model=None)),
    ("키 자체가 없음(판 5 모양)", "unknown", _drop_key(Q + "Q601")),
]


@pytest.mark.parametrize(
    ("name", "which", "mutate"), ORIGIN_CROSS, ids=[c[0] for c in ORIGIN_CROSS]
)
def test_origin_model_cross_negative(te, tmp_path, name, which, mutate):
    """제품 postcheck 와 오라클이 같은 이름(qa_record.required_fields)으로, 이 시험의 검사 함수도 함께."""
    ar = _arts(te, which)
    qa = tmp_path / "qa"
    shutil.copytree(ar["qa"], qa)
    recs = A.read_records(ar["qa"])
    mutate(recs)
    for f in (qa / "records").iterdir():
        f.unlink()
    G.write_zst_lines(qa / "records" / "shard_000000.jsonl.zst", recs)
    params = MK.params("mrc016")["params"]
    orc = A.failures(
        O.check_qa_jsonl(
            qa,
            TYPES,
            text_art=ar["text"],
            qa_id_fields=params["qa_id_fields"],
            source=params["source"],
        )
    )
    from pmodel_ingest import qachecks
    from pmodel_ingest.params import RegisterParams

    rp = RegisterParams.model_validate(V.read_resolved(ar["qa"])[1]["params"])
    prod = qachecks.postcheck_qa(
        qa,
        params=rp,
        corpus=te["corpus"],
        raw_dir=ar["raw"],
        text_dir=ar["text"],
        expected_params_hash=G.manifest(ar["qa"])["params_hash"],
    )
    mine = origin_model_problems(recs)
    print(
        f"교차 음성[{name}] 오라클 → {sorted(orc)} / 제품 → {sorted({p.split(':')[0] for p in prod})} / 이 시험 → {mine[:1]}"
    )
    assert mine
    assert "qa_record.required_fields" in orc, sorted(orc)
    assert any(p.startswith("qa_record.required_fields:") for p in prod), prod[:6]


def _precheck(tmp_path, raw: dict) -> list:
    from pmodel_ingest import checks

    _p, fail, _i = checks.precheck(
        raw,
        tmp_path,
        tmp_path / "out",
        create_output=False,
        source_review={"source": raw["source"], "pending_human_decision": False, "basis": None},
    )
    return fail


def _om_fail(fail) -> list[str]:
    return [
        f"{f.item}({f.error}): {f.message[:90]}"
        for f in fail
        if f.error in ("param_not_applicable", "param_invalid") and "origin_model" in f.message
    ]


PRECHECK_CASES = [  # (이름, 어댑터, 바꿀 값, 거부되어야 하나)
    ("law 에 origin_model(QA 어댑터만)", "law", {"origin_model": "가상모델-1"}, True),
    ("llm_permitted 인데 없음", "mrc016", {"origin_method": "llm_permitted"}, True),
    (
        "llm_permitted 인데 빈 문자열",
        "mrc016",
        {"origin_method": "llm_permitted", "origin_model": ""},
        True,
    ),
    (
        "llm_permitted 인데 공백만",
        "mrc016",
        {"origin_method": "llm_permitted", "origin_model": " \t"},
        True,
    ),
    ("unknown 인데 값", "mrc016", {"origin_model": "가상모델-1"}, True),
    (
        "llm_assisted 인데 값",
        "mrc016",
        {"origin_method": "llm_assisted", "origin_model": "가상모델-1"},
        True,
    ),
    ("p115 human 인데 값", "p115", {"origin_method": "human", "origin_model": "가상모델-1"}, True),
    (
        "llm_permitted + 이름",
        "mrc016",
        {"origin_method": "llm_permitted", "origin_model": "가상모델-1"},
        False,
    ),
    ("unknown + 명시적 null", "mrc016", {"origin_model": None}, False),
]


@pytest.mark.parametrize(
    ("name", "adapter", "kw", "rejected"), PRECHECK_CASES, ids=[c[0] for c in PRECHECK_CASES]
)
def test_origin_model_precheck(tmp_path, name, adapter, kw, rejected):
    raw = (
        G.params_for("law") if adapter == "law" else copy.deepcopy(MK.params(adapter)["params"])
    ) | kw
    got = _om_fail(_precheck(tmp_path, raw))
    print(f"precheck[{name}] →", got[:2])
    assert bool(got) == rejected, got


def test_origin_model_precheck_collects_all(tmp_path):
    """한 번에 모아: origin_model 위반과 다른 위반(qa_extract 빠짐·모르는 어댑터 아닌 다른 파라미터 위반)이 함께 보고된다."""
    raw = copy.deepcopy(MK.params("mrc016")["params"]) | {"origin_model": "가상모델-1"}
    raw.pop("qa_extract")
    fail = _precheck(tmp_path, raw)
    msgs = [f.message for f in fail]
    assert _om_fail(fail) and any("qa_extract" in m for m in msgs), msgs


def _shim_corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    loc = G.sources_toml()["aihub_mrc016"]["location"][0].rsplit("/", 1)[0]
    shutil.copytree(MK.build(tmp_path / "qa_src", "main") / MK.M016_DIR, corpus / loc)
    return corpus


def _set_origin(text: str, value: str) -> str:
    """sources.toml 의 [aihub_mrc016] 절 안 `origin_method = …` 한 줄을 바꾼다(절 머리 뒤에 주석이 붙어 있어 따로 찾음)."""
    head = re.search(r"^\[aihub_mrc016\][^\n]*\n", text, re.M)
    m = re.compile(r"^origin_method = [^\n]*$", re.M).search(text, head.end())
    nxt = re.compile(r"^\[", re.M).search(text, head.end())
    assert m and (nxt is None or m.start() < nxt.start()), (
        "[aihub_mrc016] origin_method 줄을 찾지 못함"
    )
    return text[: m.start()] + value + text[m.end() :]


def test_origin_model_shim_passthrough(tmp_path):
    """sources.toml 원천 항목 origin_method = llm_permitted·origin_model → shim(`register --recipe`) → 기록·run_context origin."""

    def edit(t):
        # 판 7(§12.3 review 「llm_permitted·llm_assisted QA 원천은 필수」, spine.md R5): review 를 함께 적음
        return _set_origin(
            t,
            'origin_method = "llm_permitted"\norigin_model = "가상모델-1"\n'
            'review = { level = "sampled", by = "expert", coverage = ["가상 검수"] }',
        )

    rec = V.copy_recipe(tmp_path / "recipe", sources_edit=edit)
    out = tmp_path / "out"
    r = G.run_register(
        _shim_corpus(tmp_path),
        out,
        tmp_path / "work",
        recipe=rec,
        extra=("--source", "aihub_mrc016"),
    )
    _ok(r, "shim")
    qa = G.one(G.find_artifacts(out), "aihub-mrc016-qa")
    assert {r["metadata"]["origin_model"] for r in A.read_records(qa)} == {"가상모델-1"}
    rc = V.read_run_context(qa)
    assert V.origin_of(rc, "origin_model") == "recipe", rc.get("origin")


def test_origin_model_shim_missing_rejected(tmp_path):
    """shim 음성: llm_permitted 인데 origin_model 이 없는 원천 항목 → precheck 종료코드 2, 산출물 없음."""
    # 판 7(§12.3·R5): review 없으면 그 거부가 먼저라 origin_model 검사를 보지 못함 — review 는 적어 두고 origin_model 만 뺌
    rec = V.copy_recipe(
        tmp_path / "recipe",
        sources_edit=lambda t: _set_origin(
            t,
            'origin_method = "llm_permitted"\nreview = { level = "sampled", by = "expert", coverage = ["가상 검수"] }',
        ),
    )
    out = tmp_path / "out"
    r = G.run_register(
        _shim_corpus(tmp_path),
        out,
        tmp_path / "work",
        recipe=rec,
        extra=("--source", "aihub_mrc016"),
    )
    msg = (r.stdout + r.stderr).replace(
        str(tmp_path), "<tmp>"
    )  # 시험 이름(origin_model)이 든 임시 경로가 단언을 헛통과시키지 않게
    print(
        "shim 음성[origin_model 없음] → 종료코드",
        r.returncode,
        next((ln.strip() for ln in msg.splitlines() if "origin_model" in ln), "")[:160],
    )
    assert r.returncode == 2 and "origin_model" in msg
    assert not G.find_artifacts(out)


# ═══════════════════════ 2. 결함 ① 재발 방지 — 문항 id 겹침의 원천 짝짓기 ═══════════════════════
def pairing_problems(qa: Path, text: Path) -> list[str]:
    """collide2 기대값(손 도출)과 기록 대조 — 기록마다 자기 원천 문항의 답·원천 오프셋·질문·split·문서."""
    e = MK.EXPECT_COLLIDE2
    recs = {r["id"]: r for r in A.read_records(qa)}
    docs = {d["id"]: d["text"] for d in A.read_documents(text)}
    probs = [f"기록 없음: {rid}" for rid in e["answers"] if rid not in recs]
    for rid, (word, off) in e["answers"].items():
        r = recs.get(rid)
        if r is None:
            continue
        sp = r["answer"]["spans"]
        doc = docs.get((r.get("doc_ref") or {}).get("doc_id"), "")
        if [s["text"] for s in sp] != [word] or doc[sp[0]["start"] : sp[0]["end"]] != word:
            probs.append(
                f"{rid}: 스팬 {[(s['start'], s['end'], s['text']) for s in sp]} ≠ 답 {word!r}"
            )
        if r["metadata"]["src"].get("answer_start") != off:
            probs.append(f"{rid}: 원천 오프셋 {r['metadata']['src'].get('answer_start')} ≠ {off}")
        if rid.startswith(MK.QK):
            n = 1 if rid == MK.QK else int(rid.rsplit(":", 1)[1])
            if r["prompt"]["question"] != f"{n}번째 낱말은?":
                probs.append(f"{rid}: 질문 {r['prompt']['question']!r}")
    for rid, sp in e["src_split"].items():
        if rid in recs and recs[rid]["metadata"]["src_split"] != sp:
            probs.append(f"{rid}: src_split {recs[rid]['metadata']['src_split']} ≠ {sp}")
    for rid, d in e["doc_of"].items():
        if rid in recs and recs[rid]["doc_ref"]["doc_id"] != d:
            probs.append(f"{rid}: 문서 {recs[rid]['doc_ref']['doc_id']} ≠ {d}")
    return probs


@pytest.fixture(scope="module")
def collide2(tmp_path_factory):
    base = tmp_path_factory.mktemp("collide2")
    corpus = MK.build(base / "corpus", "collide2")
    return {"corpus": corpus, "out": base / "out", "proc": L.run_qa("mrc016", corpus, base / "out")}


def test_collision_pairing_same_paragraph_and_cross_file(collide2):
    _ok(collide2["proc"], "collide2")
    ar = L.arts(collide2["out"], "mrc016")
    probs = pairing_problems(ar["qa"], ar["text"])
    assert not probs, probs
    mq, mt = G.measures(ar["qa"]), G.measures(ar["text"])
    assert mq["ingest.qa_id_collisions_resolved"] == MK.EXPECT_COLLIDE2["collisions"]
    assert mt["ingest.documents"] == MK.EXPECT_COLLIDE2["documents"]
    prod = L.product_postcheck_qa(
        ar["qa"],
        adapter="mrc016",
        corpus=collide2["corpus"],
        raw_dir=ar["raw"],
        text_dir=ar["text"],
    )
    assert prod == [], prod


def test_pairing_checker_catches_swapped_records(collide2, tmp_path):
    """검사 함수 대조군: :2 와 :11 의 스팬을 맞바꾼 기록 → 잡혀야 함."""
    ar = L.arts(collide2["out"], "mrc016")
    recs = A.read_records(ar["qa"])
    by = {r["id"]: r for r in recs}
    a, b = by[MK.QK + ":2"], by[MK.QK + ":11"]
    a["answer"]["spans"], b["answer"]["spans"] = b["answer"]["spans"], a["answer"]["spans"]
    qa = tmp_path / "qa"
    shutil.copytree(ar["qa"], qa)
    for f in (qa / "records").iterdir():
        f.unlink()
    G.write_zst_lines(qa / "records" / "shard_000000.jsonl.zst", recs)
    probs = pairing_problems(qa, ar["text"])
    print("짝짓기 검사 대조군 →", probs)
    assert len(probs) >= 2


PAIRING_MUTATIONS = [  # (이름, 옛 문자열, 새 문자열, collide(2개 겹침)도 잡혀야 하나)
    (
        "원천 문항을 덮어씀(옛 결함 ①)",
        '            out[r["id"]] = src\n',
        '            out[r["id"]] = cand[-1]\n',
        True,
    ),
    (
        "순번을 문자열로 정렬(:10 < :2)",
        'sorted(rs, key=lambda x: _ordinal(x["id"], base))',
        'sorted(rs, key=lambda x: x["id"])',
        False,
    ),
]


@pytest.mark.parametrize(
    ("name", "old", "new", "two_way_caught"),
    PAIRING_MUTATIONS,
    ids=[m[0] for m in PAIRING_MUTATIONS],
)
def test_negative_pairing_product(tmp_path, name, old, new, two_way_caught):
    """제품 음성: 제품 postcheck(ingest.qa_offset_recheck)의 짝짓기를 망가뜨린 사본 → collide2 실행이 postcheck 실패로 멈춤.
    문자열 정렬은 순번이 한 자리인 옛 collide fixture 로는 드러나지 않음(그래서 11번 겹침 축이 필요)."""
    src = V.mutated_src(tmp_path, "pmodel_ingest/qachecks.py", old, new)
    if src is None:
        pytest.skip(
            "대상 문자열이 qachecks._sources_by_record 에서 사라짐 — 음성 대조를 다시 지어야 함"
        )
    res = {}
    for variant in ("collide2", "collide"):
        corpus = MK.build(tmp_path / f"c_{variant}", variant)
        r = L.run_qa("mrc016", corpus, tmp_path / f"o_{variant}", src=src)
        res[variant] = (
            r.returncode,
            "qa_offset_recheck"
            in r.stdout
            + r.stderr
            + json.dumps(L.status(tmp_path / f"o_{variant}", "mrc016"), ensure_ascii=False),
        )
    print(f"제품 음성[{name}] → (종료코드, qa_offset_recheck 언급) {res}")
    assert res["collide2"][0] != 0 and res["collide2"][1]
    assert (res["collide"][0] != 0) == two_way_caught


# ═══════════════════════ 3. dialect (c) — 표 바로 뒤 붙은 줄 ═══════════════════════
T = "| a | b |\n|---|---|\n| 1 | 2 |"
TI = T.replace("\n", "\n  ")  # 목록 항목 안(내용 열 2)
DIALECT_C = [  # (이름, 문서 본문, 계약 기대(위반인가), markdown-it 이 그 줄을 표 행으로 흡수하나)
    ("붙은 문장", f"{T}\n붙은 문장", True, True),
    ("빈 줄 뒤 문장", f"{T}\n\n떨어진 문장", False, False),
    ("ATX 헤딩", f"{T}\n## 다음 절", False, False),
    ("인용", f"{T}\n> 인용", False, False),
    ("글머리 목록", f"{T}\n- 다음 항목", False, False),
    ("번호 목록 1.", f"{T}\n1. 다음 항목", False, False),
    ("번호 목록 2.", f"{T}\n2. 다음 항목", False, False),
    ("HTML 블록 div", f"{T}\n<div>상자</div>", False, False),
    ("HTML 주석", f"{T}\n<!-- 쪽 -->", False, False),
    ("울타리", f"{T}\n```text\n코드\n```", False, False),
    ("수평선", f"{T}\n***", False, False),
    ("목록 안 표 뒤 목록 밖 줄", f"- 항목\n\n  {TI}\n목록 밖 줄", False, False),
    ("목록 안 표 뒤 같은 들여쓰기", f"- 항목\n\n  {TI}\n  붙은 줄", True, True),
    ("목록 안 표 뒤 더 들여쓰기", f"- 항목\n\n  {TI}\n   더 들여쓴 줄", True, True),
    ("파이프 든 줄(앞 | 없음)", f"{T}\na | b", True, True),
    ("-x(목록 아님)", f"{T}\n-x 붙음", True, True),
    ("=== 줄", f"{T}\n===", True, True),
    ("꺾쇠 본문 <별표 1>", f"{T}\n<별표 1> 문장", True, True),
    ("인라인 태그로 시작", f"{T}\n<b>굵게</b> 문장", True, True),
    (
        "네 칸 들여쓴 줄",
        f"{T}\n    네 칸 들여쓴 줄",
        True,
        False,
    ),  # 계약 문구(덜 들여쓰지 않으면 위반)와 markdown-it(코드 블록) 이 갈림
]


def _product_c(text: str) -> bool:
    from pmodel_ingest import checks

    return any(p.startswith("(c) 표 바로 뒤") for p in checks.dialect_problems(text))


def _oracle_c(text: str) -> bool:
    return any(v.kind == "table_row_break" for v in D.check_md_v1(text))


@pytest.mark.parametrize(("name", "body", "want", "_md"), DIALECT_C, ids=[c[0] for c in DIALECT_C])
def test_dialect_c_glued_line_contract(name, body, want, _md):
    text = f"# 제목\n\n{body}"
    got = {"제품": _product_c(text), "오라클": _oracle_c(text)}
    assert got == {"제품": want, "오라클": want}, f"{name}: 계약 기대 {want}, {got}"


_MD_ABSORB = r"""
import json, sys
from markdown_it import MarkdownIt
md = MarkdownIt("commonmark").enable("table")
out = []
for t, line in json.load(sys.stdin):
    out.append(any(tk.type == "tr_open" and tk.map and tk.map[0] == line for tk in md.parse(t)))
json.dump(out, sys.stdout)
"""


def test_dialect_c_cases_match_markdown_it():
    """독립 파서(시스템 python3 의 markdown-it)로 「그 줄이 표 행으로 흡수되나」— 표 기대값(_md 칸)의 근거를 매번 다시 확인."""
    py = V.python_with_markdown_it()
    items = []
    for _n, body, _w, _md in DIALECT_C:
        text = f"# 제목\n\n{body}"
        lines = text.split("\n")
        tbl_end = max(i for i, ln in enumerate(lines) if ln.strip().startswith("|"))
        items.append((text, tbl_end + 1))
    r = (
        subprocess.run(
            [py, "-I", "-c", _MD_ABSORB],
            input=json.dumps(items, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if py
        else None
    )
    if r is None or r.returncode != 0:
        pytest.skip("markdown-it(CommonMark 파서)가 없는 기계")
    got = json.loads(r.stdout)
    bad = [(c[0], g, c[3]) for c, g in zip(DIALECT_C, got, strict=True) if g != c[3]]
    assert not bad, bad


def test_oracle_html_block_ends_table_negative(monkeypatch):
    """오라클 음성: HTML 블록 시작 판정(이번에 더함)을 끄면 `<div>` 뒤를 표 행 위반으로 잘못 셈 — 그 차이를 이 시험이 봄."""
    text = f"# 제목\n\n{T}\n<div>상자</div>"
    assert not _oracle_c(text)
    monkeypatch.setattr(D, "_HTML_BLOCK_START", re.compile(r"(?!)"))
    assert _oracle_c(text)


# ═══════════════════════ 4. [adapters] 대조(tool-builder 시험의 독립 음성) ═══════════════════════
DEV_TEST = G.TOOL / "tests" / "unit" / "test_dev_adapters_declared.py"


def _toml_list_edit(text: str, key: str, fn) -> str:
    m = re.search(rf"^{key} = (\[[^\]]*\])", text, re.M)
    assert m, key
    new = json.dumps(fn(json.loads(m.group(1))), ensure_ascii=False)
    return text[: m.start(1)] + new + text[m.end(1) :]


ADAPTER_MUTATIONS = [  # (이름, tool.toml 고침, params.py (옛, 새) 또는 None)
    (
        "선언 implemented 에서 mrc016 뺌",
        lambda t: _toml_list_edit(t, "implemented", lambda v: [x for x in v if x != "mrc016"]),
        None,
    ),
    (
        "선언 produces_qa 에서 p115 뺌",
        lambda t: _toml_list_edit(t, "produces_qa", lambda v: [x for x in v if x != "p115"]),
        None,
    ),
    ("선언 reserved 순서 바꿈", lambda t: _toml_list_edit(t, "reserved", lambda v: v[::-1]), None),
    # 판 7 회차 4b 에서 상수 줄이 바뀜(어댑터 다섯 더함) — 줄 전체 대신 튜플 머리·원소를 정규식으로 바꿈(같은 변조)
    (
        "상수 IMPLEMENTED_ADAPTERS 에 mrc151 더함",
        None,
        (r"^IMPLEMENTED_ADAPTERS = \(", 'IMPLEMENTED_ADAPTERS = ("mrc151", '),
    ),
    ("상수 PRODUCES_TEXT 에서 rag 뺌", None, (r'^(PRODUCES_TEXT = \([^)]*?)"rag", ', r"\1")),
]


def _run_dev_test(tmp: Path, toml_edit=None, src_edit=None) -> subprocess.CompletedProcess:
    """tool-builder 의 대조 시험을 사본 트리(<tmp>/tools/ingest/{tool.toml, src, tests/unit/…})에서 돌린다."""
    tool = tmp / "tools" / "ingest"
    (tool / "tests" / "unit").mkdir(parents=True)
    shutil.copy(DEV_TEST, tool / "tests" / "unit" / DEV_TEST.name)
    t = (G.TOOL / "tool.toml").read_text(encoding="utf-8")
    if toml_edit:
        t2 = toml_edit(t)
        assert t2 != t
        tomllib.loads(t2)
        t = t2
    (tool / "tool.toml").write_text(t, encoding="utf-8")
    shutil.copytree(G.TOOL / "src", tool / "src", ignore=shutil.ignore_patterns("__pycache__"))
    if src_edit:
        f = tool / "src" / "pmodel_ingest" / "params.py"
        s = f.read_text(encoding="utf-8")
        s2, n = re.subn(src_edit[0], src_edit[1], s, count=1, flags=re.M)
        assert n == 1 and s2 != s, "대상 문자열이 params.py 에서 사라짐"
        f.write_text(s2, encoding="utf-8")
    (tmp / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(tool / "src")}
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-c",
            str(tmp / "pytest.ini"),
            "--rootdir",
            str(tmp),
            str(tool / "tests" / "unit" / DEV_TEST.name),
        ],
        cwd=tmp,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.mark.slow  # 음성 대조(사본 트리에서 하위 pytest) — 전체 명령·CI 전체 잡에서 돈다
def test_dev_adapters_test_passes_on_unmodified_copy(tmp_path):
    r = _run_dev_test(tmp_path)
    assert r.returncode == 0, r.stdout[-1500:]


@pytest.mark.slow  # 음성 대조(사본 트리에서 하위 pytest)
@pytest.mark.parametrize(
    ("name", "toml_edit", "src_edit"), ADAPTER_MUTATIONS, ids=[m[0] for m in ADAPTER_MUTATIONS]
)
def test_dev_adapters_test_catches_drift(tmp_path, name, toml_edit, src_edit):
    r = _run_dev_test(tmp_path, toml_edit, src_edit)
    failed = re.findall(r"FAILED \S+::(\w+)", r.stdout)
    print(f"[adapters] 음성[{name}] → 종료코드 {r.returncode}, 실패 {failed}")
    assert r.returncode == 1 and failed, r.stdout[-1500:]


def _decl() -> dict:
    return tomllib.loads((G.TOOL / "tool.toml").read_text(encoding="utf-8"))


def test_adapter_precheck_behaviour_matches_declaration(tmp_path):
    """상수가 아니라 동작: [adapters].implemented 는 adapter_not_implemented 가 없고, reserved 는 있다."""
    ad = _decl()["adapters"]
    base = G.params_for("law")
    wrong = []
    for a in ad["implemented"] + ad["reserved"]:
        names = {f.error for f in _precheck(tmp_path, base | {"adapter": a})}
        if ("adapter_not_implemented" in names) != (a in ad["reserved"]):
            wrong.append((a, sorted(n for n in names if n)))
    assert not wrong, wrong


def test_parameter_adapter_lists_follow_declaration():
    """[parameters] 의 adapters 목록은 아는 어댑터만, QA 전용 파라미터(qa_extract·qa_id_fields·review·origin_parts·
    third_party_excerpt)는 produces_qa 와 같은 집합, origin_method·origin_model 은 어댑터 제한 없음(판 7 §12.2 「text 어댑터에서도
    origin_method·origin_model 파라미터를 받음 — param_not_applicable 를 풂」)."""
    d = _decl()
    ad, known = d["adapters"], set(d["adapters"]["implemented"]) | set(d["adapters"]["reserved"])
    lists = {
        k: v["adapters"]
        for k, v in d["parameters"].items()
        if isinstance(v, dict) and "adapters" in v
    }
    assert {k for k, v in lists.items() if not set(v) <= known} == set()
    qa_only = ("qa_extract", "qa_id_fields", "review", "origin_parts", "third_party_excerpt")
    assert {k: set(lists.get(k, ())) == set(ad["produces_qa"]) for k in qa_only} == dict.fromkeys(
        qa_only, True
    )
    assert {k: lists.get(k) for k in ("origin_method", "origin_model")} == {
        "origin_method": None,
        "origin_model": None,
    }
