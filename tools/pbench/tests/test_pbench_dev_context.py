# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항·지문), 음성 대조 출력 증거
"""pbench `holdout_dev` 의 지문 접기(docs/tools/pbench.md §19.10) 시험 PB-92~.

지문이 qa 기록이 아니라 같은 반입의 text 산출물(doc_role = qa_context)에 있는 문항(prompt.context_mode ≠ none)은, `context` 입력으로 받은
문서를 doc_ref 로 찾아 prompt.question 앞에 `{지문}\\n\\n{질문}` 꼴로 접어 싣는다. 입력은 전부 합성 — 기출 문항·지문의 실제 글이 없다.
기대값은 이 파일이 **문안에서 따로** 셈한다(제품의 fold_context·context_problem·indep_context 를 부르지 않는다).
검증하는 것: 접은 글 정확히(앞뒤 공백 뗌·안쪽 보존·질문 불변) · 지문 입력이 없거나 문서가 없으면 input_invalid(음성 대조) ·
묶음·분할·gate id 목록·sha256 이 지문과 무관(지문 글을 바꿔도, 지문 입력 도입 전 코드와도 같음) · 지문 없는 입력의 산출 바이트 불변(골든) ·
정답 글이 지문에 든 문항은 배정 뒤에 싣지 않고 셈 · 접기 규칙이 틀리면 postcheck 가 잡음.
"""

from __future__ import annotations

import json
import subprocess
import unicodedata
from pathlib import Path

import pbench_testlib as P
import pytest
import test_pbench_dev_suite as DS
import test_pbench_v4_te as V
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[3]
# 지문 입력(`context`)이 생기기 전 holdout_dev 구현 — 지문 없는 입력의 산출 바이트 불변·gate 불변 대조의 기준 커밋
CTX_BASE_REV = "3b47177"
NEW_DEV_KEYS = (
    "context_attached",
    "context_missing",
    "context_docs",
    "context_dropped_answer_in_prompt",
)


# ═════════════════════════ 합성 입력 ═════════════════════════
def write_text(
    out: Path,
    name: str,
    docs: dict[str, str],
    *,
    rights: dict | None = None,
    source: str = "polqa_v1",
) -> dict:
    """text_jsonl 산출물 하나 — 문서마다 doc_role = qa_context(types.toml text_jsonl). 도구가 입력을 다시 검사하므로 모양은 types.toml 을 따른다."""
    rows = [
        {
            "id": did,
            "text": text,
            "source": source,
            "metadata": {
                "render": {"dialect": "raw", "renderer": "fixture", "version": "1"},
                "doc_role": "qa_context",
            },
        }
        for did, text in sorted(docs.items())
    ]
    w = mf.ArtifactWriter(out, tool="ingest", name=name)
    (w.path / "documents").mkdir()
    P._mu().write_jsonl_zst(w.path / "documents" / "shard_000000.jsonl.zst", rows)
    body = {
        "tool": "ingest",
        "tool_version": "0.0.0",
        "role": "text",
        "command": "register",
        "contract_version": 17,
        "params": {"source": source, "fixture": "test_pbench_dev_context", "rows": len(rows)},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=[],
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="ingest",
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=17,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    d = w.commit(
        {
            "contract_version": 17,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "text_jsonl",
            "provenance_class": "human",
            "parents": [],
            "producer": {
                "tool": "ingest",
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": ph,
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights or V.RIGHTS,
            "measures": "measures.json",
        }
    )
    return V.ref_of(out, d)


def num(rid: str) -> int:
    return int(rid.rsplit(":", 1)[1])


def embed(rows: list[dict], k: int, doc_id: str) -> None:
    """문항 번호 k 를 지문이 있는(embedded) 문항으로 — 지문 글은 text 산출물 쪽에(여기엔 doc_ref 만)."""
    r = next(x for x in rows if num(x["id"]) == k)
    r["prompt"]["context_mode"] = "embedded"
    r["doc_ref"] = {"doc_id": doc_id, "resolved": True, "src_key": "Context", "src_value": str(k)}
    r["metadata"]["origin_parts"]["context"] = "human"


class CtxWorld(DS.World):
    """기출 qa(지문 문서 text 산출물을 parent 로 가짐) + 2026 봉인 qa + 평가용 보존 목록."""

    def __init__(
        self,
        tmp: Path,
        rows: list[dict],
        docs: dict[str, str],
        *,
        split: tuple[set[str], set[str]] | None = None,
        rights: dict | None = None,
    ):
        self.tmp = Path(tmp)
        self.root = self.tmp / "output"
        self.root.mkdir(parents=True)
        self.source = "polqa_v1"
        self.rows = rows
        self.texts = [write_text(self.root, "polqa-v1-text", docs, rights=rights)]  # qa 의 parent
        if (
            split is not None
        ):  # context 입력은 문서를 나눈 text 산출물 여럿(qa 의 parent 는 하나 — 시험 도우미의 한계)
            self.ctx_texts = [
                write_text(
                    self.root, f"polqa-v1-text-{i}", {k: v for k, v in docs.items() if k in ids}
                )
                for i, ids in enumerate(split)
            ]
        else:
            self.ctx_texts = self.texts
        self.a = V.write_qa(
            self.root,
            self.source,
            rows,
            rights=V.EVAL_ONLY,
            text_cids=(self.texts[0]["content_id"],),
        )
        self.b = V.write_qa(
            self.root,
            DS.SEALED,
            DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"]),
            rights=V.EVAL_ONLY,
        )
        self.n = 0
        self.reg = self.registry([self.a, self.b])

    def params(self, **over) -> dict:
        p = super().params()
        p["context"] = list(self.ctx_texts)
        p.update(over)
        return {k: v for k, v in p.items() if v is not None}


def make_rows() -> tuple[list[dict], dict[str, str], dict]:
    """기출 100 문항(연도 40·30·20·10, 같은 줄기 쌍 (10+i, 60+i) 여덟) 가운데 gate·시험·풀 쪽마다 지문 문항을 두고,
    같은 줄기 쌍은 **서로 다른 지문**을 붙인다(접은 글로는 두 문항의 줄기가 달라지지만 묶음은 하나여야 함).
    반환 = (기록, 지문 문서 id → 글, 정보{side, leak, shared, ctx})."""
    pairs = tuple((10 + i, 60 + i) for i in range(8))  # 같은 줄기·보기, 연도가 다른 쌍 여덟
    rows = DS.exam_rows("polqa_v1", DS.PLAN, DS.SUBJECTS, same_stem=pairs)
    sp = DS.oracle_split(
        rows, 40, 30
    )  # 지문은 기록의 질문·보기를 바꾸지 않으므로 지문 이전 기록으로 셈해도 같음

    def pick(side: str, n: int, skip: set[int]) -> list[int]:
        ks = sorted(num(i) for i in sp[side])
        return [k for k in ks if k not in skip][:n]

    stem = {k for pr in pairs for k in pr}
    gate_k = pick("gate", 2, stem)
    main_k = pick("main", 4, stem)
    pool_k = pick("pool", 2, stem)
    leak_k = main_k[3]  # 정답 글이 지문에 든 문항(시험 쪽)
    ctx_k = [*sorted(stem), *gate_k, *main_k, *pool_k]
    docs: dict[str, str] = {}
    for k in ctx_k:
        did = f"qa-context:polqa_v1:{k}"
        docs[did] = (
            f"  \n가상지문 {k} 첫 줄\n\n가상지문 {k} 둘째 단락 | 칸 | 칸\n   \n"  # 앞뒤 공백·줄바꿈은 떼고 안쪽은 보존
        )
        embed(rows, k, did)
    # 시험 쪽 두 문항이 한 문서를 같이 씀(실제 기출처럼 한 지문에 여러 문항)
    shared = f"qa-context:polqa_v1:{main_k[0]}"
    embed(rows, main_k[1], shared)
    del docs[f"qa-context:polqa_v1:{main_k[1]}"]
    by = {num(r["id"]): r for r in rows}
    docs[f"qa-context:polqa_v1:{leak_k}"] = (
        f"가상지문 {leak_k} 에 정답 글 {by[leak_k]['answer']['text']} 이 그대로 들어 있음\n"
    )
    info = {
        "sp": sp,
        "gate_k": gate_k,
        "main_k": main_k,
        "pool_k": pool_k,
        "leak_k": leak_k,
        "ctx_k": ctx_k,
        "shared": shared,
    }
    return rows, docs, info


def expect_question(rec: dict, docs: dict[str, str]) -> str:
    """문안(§19.10)에서 따로 셈한 접은 글 — 지문 = NFC·앞뒤 공백 뗌, 한 줄 비우고 질문."""
    q = rec["prompt"]["question"]
    if rec["prompt"]["context_mode"] == "none":
        return q
    doc = unicodedata.normalize("NFC", docs[rec["doc_ref"]["doc_id"]]).strip()
    return doc + "\n\n" + q


@pytest.fixture(scope="module")
def ctx(tmp_path_factory):
    rows, docs, info = make_rows()
    w = CtxWorld(tmp_path_factory.mktemp("dev_ctx"), rows, docs)
    return w, w.run(), docs, info


# ═════════════════════════ PB-92 접은 글·measure ═════════════════════════
def test_pb92_context_is_folded_in_front_of_the_question_exactly(ctx):
    w, r, docs, info = ctx
    assert r.rc == 0, r.log[-900:]
    by = {x["id"]: x for x in w.rows}
    shipped = r.rows("suite_main") + r.rows("suite_pool")
    folded = 0
    for row in shipped:
        src = by[row["id"]]
        assert row["prompt"]["question"] == expect_question(src, docs), row["id"]
        assert [o["text"] for o in row["prompt"]["options"]] == [
            o["text"] for o in src["prompt"]["options"]
        ]  # 보기·정답은 그대로
        folded += src["prompt"]["context_mode"] != "none"
    assert folded >= 5  # 시험·풀 양쪽에 지문 문항이 실제로 실렸다
    # 앞뒤 공백은 뗐고 안쪽(문단 사이 빈 줄·표 칸)은 보존
    row = next(x for x in shipped if num(x["id"]) == info["main_k"][0])
    assert row["prompt"]["question"].startswith(f"가상지문 {info['main_k'][0]} 첫 줄\n\n가상지문")
    assert "| 칸 | 칸\n\n" in row["prompt"]["question"]
    # 한 문서를 같이 쓰는 두 문항은 같은 지문을 각자 앞에 접음
    a, b = (next(x for x in shipped if num(x["id"]) == k) for k in info["main_k"][:2])
    assert a["prompt"]["question"].split("\n\n")[:2] == b["prompt"]["question"].split("\n\n")[:2]


def test_pb92_measures_count_attached_and_missing(ctx):
    w, r, docs, info = ctx
    dev = r.measures()["pbench.dev"]
    n_ctx = len(info["ctx_k"])  # 공유 지문을 쓰는 문항도 한 문항으로 셈
    assert dev["context_items"] == n_ctx
    assert dev["context_attached"] == n_ctx and dev["context_missing"] == 0
    assert dev["context_docs"] == len(docs)
    assert dev["context_dropped_answer_in_prompt"] == 1
    for role in ("suite_main", "suite_pool"):  # 두 묶음 산출 모두 지문 입력이 parent·inputs 에 남음
        m = json.loads((r.dir(role) / "manifest.json").read_text(encoding="utf-8"))
        assert [p["content_id"] for p in m["parents"] if p["role"] == "context"] == [
            t["content_id"] for t in w.ctx_texts
        ]
    inputs = json.loads((r.dir("suite_main") / "suite.json").read_text(encoding="utf-8"))["inputs"]
    assert [i["content_id"] for i in inputs if i["role"] == "context"] == [
        t["content_id"] for t in w.ctx_texts
    ]


def test_pb92_answer_text_inside_the_context_is_withheld_after_assignment_and_counted(ctx):
    """접은 지문 안에 정답 글이 든 문항은 타입 검사(item.answer_not_in_prompt)가 거부할 모양 — 배정 **뒤에** 싣지 않고 센다."""
    w, r, docs, info = ctx
    leak_id = f"qa:polqa_v1:{info['leak_k']:04d}"
    assert leak_id in info["sp"]["main"]  # 지문이 없었다면 시험 쪽이었을 문항
    assert leak_id not in {x["id"] for x in r.rows("suite_main") + r.rows("suite_pool")}
    led = r.measures()["pbench.ledger"]
    assert led["dropped"]["context_answer_in_prompt"] == 1
    assert led["in"] == led["out"] + sum(led["dropped"].values())  # 장부가 닫힘
    # 배정(gate·시험·풀 문항 수)은 이 제외로 흔들리지 않는다 — 배정한 수는 그대로
    ex = r.measures()["pbench.dev"]["exam_split"]
    assert ex["tune"] == len(info["sp"]["main"]) and ex["pool"] == len(info["sp"]["pool"])


def test_pb92_non_context_rows_are_byte_identical_to_the_record_question(ctx):
    w, r, docs, info = ctx
    by = {x["id"]: x for x in w.rows}
    plain = [
        x for x in r.rows("suite_main") + r.rows("suite_pool") if by[x["id"]]["doc_ref"] is None
    ]
    assert len(plain) > 30
    assert all(x["prompt"]["question"] == by[x["id"]]["prompt"]["question"] for x in plain)


# ═════════════════════════ PB-93 배정은 지문과 무관 ═════════════════════════
def test_pb93_gate_ids_and_sha_do_not_depend_on_the_context(ctx, tmp_path):
    """gate id 목록·sha256 = 문안 오라클(지문 이전 기록)과 같고, 지문 글을 모두 바꾼 실행·묶음 합침 쌍(같은 줄기, 다른 지문)에도 같다."""
    w, r, docs, info = ctx
    want = DS.oracle_split(w.rows, 40, 30)
    ex = r.measures()["pbench.dev"]["exam_split"]
    assert ex["gate_ids"] == sorted(want["gate"]) and ex["gate_ids_sha256"] == DS.sha_ids(
        want["gate"]
    )
    # 같은 줄기 쌍 (10, 60) 은 지문이 서로 달라도 한 묶음 — 같은 쪽에 있다
    pair = {"qa:polqa_v1:0010", "qa:polqa_v1:0060"}
    assert pair <= want["gate"] or pair <= want["main"] or pair <= want["pool"]
    # 지문 글을 전부 바꿔도(길이도 다르게) 같은 목록·같은 해시 — 정답 글이 든 문서는 빼서 제외 문항도 같게
    other = {k: f"전혀 다른 가상지문 {i} " * (1 + i % 5) for i, k in enumerate(docs)}
    w2 = CtxWorld(tmp_path / "other", w.rows, other)
    r2 = w2.run()
    assert r2.rc == 0, r2.log[-900:]
    ex2 = r2.measures()["pbench.dev"]["exam_split"]
    assert ex2["gate_ids"] == ex["gate_ids"] and ex2["gate_ids_sha256"] == ex["gate_ids_sha256"]
    m = [
        json.loads((r_.dir("suite_main") / "suite.json").read_text(encoding="utf-8"))
        for r_ in (r, r2)
    ]
    assert m[0]["dev"]["gate_ids_sha256"] == m[1]["dev"]["gate_ids_sha256"]
    for role in ("suite_main", "suite_pool"):  # 시험·풀 문항 id 집합도 같음(제외 문항 하나만 다름)
        a, b = ({x["id"] for x in r_.rows(role)} for r_ in (r, r2))
        assert len(a ^ b) <= 1


def test_pb93_stem_key_and_components_ignore_the_folded_text():
    """줄기+보기 열쇠(_qkey)는 접기 전 기록에서 구한다 — 같은 줄기 + 다른 지문이어도 같은 묶음, 같은 지문 + 다른 줄기는 다른 묶음."""
    from types import SimpleNamespace

    from pmodel_pbench import devsuite as D

    rows = DS.exam_rows("polqa_v1", {"22": 4}, DS.SUBJECTS, same_stem=((1, 2),))
    embed(rows, 1, "d1")
    embed(rows, 2, "d2")
    embed(rows, 3, "d1")  # 3 은 1 과 같은 지문이지만 줄기가 다름
    p = SimpleNamespace(external_dev=SimpleNamespace(task_by="Subject"), exam_split=None)
    items, _d, _n = D.load_items([("e", rows)], p, {"d1": "가상지문 하나", "d2": "가상지문 둘"})
    comp = D.components(items)
    by = {it["id"]: it for it in items}
    assert (
        by["qa:polqa_v1:0001"]["prompt"]["question"] != by["qa:polqa_v1:0002"]["prompt"]["question"]
    )
    assert comp["qa:polqa_v1:0001"] == comp["qa:polqa_v1:0002"] != comp["qa:polqa_v1:0003"]
    assert by["qa:polqa_v1:0001"]["_qkey"] == by["qa:polqa_v1:0002"]["_qkey"]


def test_pb93_neg_stem_key_computed_after_the_fold_is_caught(tmp_path):
    """음성 대조: 줄기 열쇠를 접은 글에서 구하는 변이 → 같은 줄기·다른 지문 쌍이 갈라져 gate 가 문안 오라클과 달라진다."""
    rows, docs, _info = make_rows()
    src = V.mutated_src(
        tmp_path,
        [
            (
                "devsuite.py",
                'it["_ctx_folded"] = True',
                'it["_ctx_folded"] = True\n                it["_qkey"] = Q.question_key({**r, "prompt": {**r["prompt"], "question": it["prompt"]["question"]}})',
            )
        ],
    )
    w = CtxWorld(tmp_path / "w", rows, docs)
    r = w.run(src=src)
    want = DS.oracle_split(w.rows, 40, 30)
    got = set(r.measures()["pbench.dev"]["exam_split"]["gate_ids"]) if r.rc == 0 else None
    print(f"\n[음성 대조] 변이 소스 rc={r.rc} gate 가 문안 오라클과 같음={got == want['gate']}")
    # 변이가 먹히면 gate 가 문안 오라클과 달라지거나 postcheck 가 거부(rc ≠ 0) — 둘 다 아니면 이 시험이 변이를 못 잡는 것
    assert r.rc != 0 or got != want["gate"], (
        "줄기 열쇠를 접은 글에서 구해도 gate 가 같았다 — 이 시험이 변이를 못 잡는다"
    )


# ═════════════════════════ PB-94 지문을 못 얻으면 거부(음성 대조) ═════════════════════════
def test_pb94_context_input_missing_is_input_invalid_and_writes_nothing(ctx, tmp_path):
    w, r, docs, info = ctx
    w3 = CtxWorld(tmp_path / "noctx", w.rows, docs)
    run = w3.run(w3.params(context=None))
    assert run.rc != 0
    assert "input_invalid" in run.err() and "inputs.context_docs" in run.items_failed()
    assert not list(
        (w3.root / "pbench").glob("suite-tune-v0/*/manifest.json")
    )  # 산출 없음 — 조용히 지문 없이 싣지 않음
    assert "context" in run.log or "지문" in run.log


def test_pb94_a_missing_document_is_input_invalid(tmp_path):
    rows, docs, info = make_rows()
    w = CtxWorld(tmp_path / "gone", rows, docs)
    gone = f"qa-context:polqa_v1:{info['main_k'][0]}"
    partial = write_text(
        w.root, "polqa-v1-text-partial", {k: v for k, v in docs.items() if k != gone}
    )
    run = w.run(w.params(context=[partial]))  # 입력은 있으나 doc_ref 문서 하나가 없음
    assert run.rc != 0 and "input_invalid" in run.err()
    assert "inputs.context_docs" in run.items_failed()
    assert gone in run.log or "context 입력에 없음" in run.log
    assert not list((w.root / "pbench").glob("suite-tune-v0/*/manifest.json"))


def test_pb94_unit_context_problem_names_each_reason_without_text():
    from pmodel_pbench import devsuite as D

    base = {"id": "qa:x:1", "prompt": {"context_mode": "embedded"}}
    ok = {**base, "doc_ref": {"doc_id": "d", "resolved": True}}
    assert D.context_problem(ok, {"d": "글"}) is None
    assert "context 입력이 없음" in D.context_problem(ok, None)
    assert "풀리지 않" in D.context_problem({**base, "doc_ref": None}, {"d": "글"})
    assert "풀리지 않" in D.context_problem(
        {**base, "doc_ref": {"doc_id": None, "resolved": False}}, {}
    )
    assert "입력에 없음" in D.context_problem(ok, {"e": "글"})
    assert "비었음" in D.context_problem(ok, {"d": " \n "})
    assert not D.wants_context({"prompt": {"context_mode": "none"}})
    assert D.wants_context({"prompt": {"context_mode": "ref"}})


def test_pb94_unit_fold_rules():
    from pmodel_pbench import devsuite as D

    assert D.fold_context("  \n지문\n\n둘째 줄  \n", "질문?") == "지문\n\n둘째 줄\n\n질문?"
    assert D.fold_context("지문", "") == "지문"  # 질문이 비면 지문만
    nfd = unicodedata.normalize("NFD", "한글지문")
    assert D.fold_context(nfd, "질문") == unicodedata.normalize("NFC", "한글지문") + "\n\n질문"
    assert (
        D.fold_context("지문", " 앞공백 질문 ") == "지문\n\n 앞공백 질문 "
    )  # 질문은 한 글자도 안 바꿈


def test_pb94_two_context_inputs_give_the_same_folded_questions_and_ambiguity_is_refused(
    ctx, tmp_path
):
    w, r, docs, info = ctx
    ids = sorted(docs)
    w2 = CtxWorld(tmp_path / "two", w.rows, docs, split=(set(ids[::2]), set(ids[1::2])))
    r2 = w2.run()
    assert r2.rc == 0, r2.log[-900:]
    for role in ("suite_main", "suite_pool"):
        assert r2.rows(role) == r.rows(role)  # 여러 입력으로 나눠도 같은 접은 글
    # 같은 문서 id 가 두 입력에 서로 다른 글로 있으면 어느 것을 접을지 정할 수 없어 거부
    w3 = CtxWorld(tmp_path / "clash", w.rows, docs)
    clash = write_text(w3.root, "polqa-v1-text-clash", {ids[0]: docs[ids[0]] + "다른 글"})
    run = w3.run(w3.params(context=[*w3.ctx_texts, clash]))
    assert (
        run.rc != 0 and "input_invalid" in run.err() and "inputs.context_docs" in run.items_failed()
    )


def test_pb94_context_input_without_evaluate_right_is_refused(tmp_path):
    rows, docs, info = make_rows()
    w = CtxWorld(tmp_path / "rights", rows, docs, rights={**V.RIGHTS, "evaluate": "deny"})
    run = w.run()
    assert run.rc != 0 and "rights_action_denied" in run.err()


# ═════════════════════════ PB-95 postcheck 가 접기 규칙 오류를 잡음(음성 대조) ═════════════════════════
def test_pb95_neg_wrong_separator_is_caught_by_the_postcheck(tmp_path):
    rows, docs, _info = make_rows()
    w = CtxWorld(tmp_path / "w", rows, docs)
    src = V.mutated_src(
        tmp_path, [("devsuite.py", 'CONTEXT_SEP = "\\n\\n"', 'CONTEXT_SEP = "\\n"')]
    )
    run = w.run(src=src)
    print(f"\n[음성 대조 잡힘] 구분 줄 변이: rc={run.rc} 실패 항목={sorted(run.items_failed())}")
    assert run.rc != 0 and "pbench.context_attached_recheck" in run.items_failed()


def test_pb95_neg_leak_not_withheld_is_caught(tmp_path):
    """음성 대조: 정답 글이 든 문항을 거르지 않는 변이 → 타입 검사(item.answer_not_in_prompt)와 재검사가 잡는다."""
    rows, docs, _info = make_rows()
    w = CtxWorld(tmp_path / "w", rows, docs)
    src = V.mutated_src(
        tmp_path,
        [
            (
                "devsuite.py",
                'leaked = {it["id"] for it in kept if context_leak(it)}',
                "leaked = set()",
            )
        ],
    )
    run = w.run(src=src)
    print(
        f"\n[음성 대조 잡힘] 거르지 않는 변이: rc={run.rc} 실패 항목={sorted(run.items_failed())}"
    )
    assert (
        run.rc != 0
        and {"item.answer_not_in_prompt", "pbench.exam_split_recheck"} & run.items_failed()
    )


def test_pb95_neg_context_not_folded_is_caught(tmp_path):
    """음성 대조: 지문을 접지 않고 질문만 싣는 변이(옛 동작) → 접기 재검사가 잡는다."""
    rows, docs, _info = make_rows()
    w = CtxWorld(tmp_path / "w", rows, docs)
    src = V.mutated_src(
        tmp_path,
        [
            (
                "devsuite.py",
                'return f"{c}{CONTEXT_SEP}{question}" if question else c',
                "return question",
            )
        ],
    )
    run = w.run(src=src)
    print(f"\n[음성 대조 잡힘] 접지 않는 변이: rc={run.rc} 실패 항목={sorted(run.items_failed())}")
    assert run.rc != 0 and "pbench.context_attached_recheck" in run.items_failed()


def test_pb95_standalone_postcheck_passes_on_the_real_outputs(ctx):
    """단독 재검사(postcheck <산출물>)가 지문 입력까지 다시 읽어 통과시킨다."""
    from pmodel_pbench import checks as C

    w, r, docs, info = ctx
    for role in ("suite_main", "suite_pool", "blocklist"):
        found = C.postcheck(r.dir(role), out=w.root)
        assert not found, (role, [(x.item, x.message) for x in found])


def test_pb95_sample_run_with_context(tmp_path):
    rows, docs, _info = make_rows()
    w = CtxWorld(tmp_path / "w", rows, docs)
    run = w.run(w.params(limit=5))
    assert run.rc == 0, run.log[-900:]


# ═════════════════════════ PB-96 골든 — 지문 없는 입력의 산출은 바이트 불변 ═════════════════════════
def _old_src(tmp: Path) -> Path | None:
    dst = tmp / "base"
    dst.mkdir(parents=True)
    p = subprocess.run(
        f"git -C {REPO} archive {CTX_BASE_REV} tools/pbench/src | tar -x -C {dst}",
        shell=True,
        capture_output=True,
        text=True,
        check=False,
    )
    s = dst / "tools/pbench/src"
    return s if p.returncode == 0 and (s / "pmodel_pbench").is_dir() else None


def _files(d: Path) -> dict[str, bytes]:
    skip = ("manifest.json", "measures.json", "resolved_config.yaml")
    return {
        str(f.relative_to(d)): f.read_bytes()
        for f in sorted(d.rglob("*"))
        if f.is_file() and f.name not in skip and "logs" not in f.relative_to(d).parts
    }


def check_context_free_identity(tmp_path: Path, *, new_src: Path | None = None) -> None:
    """지문 없는 입력(DS 합성 기출 — context_mode 가 모두 none)의 holdout_dev 산출 셋이 지문 입력이 생기기 전 코드와
    content_id·params 해시·파일 바이트가 같고(measures.json 만 새 칸이 더해짐), gate id 목록·sha256 도 같다."""
    old = _old_src(tmp_path)
    if old is None:
        pytest.skip(f"기준 커밋 {CTX_BASE_REV} 의 pbench 를 꺼내지 못함(얕은 복제)")
    rows = DS.exam_rows(
        "polqa_v1", DS.PLAN, DS.SUBJECTS, same_group=((3, 4, 5),), same_stem=((10, 60),)
    )
    wo = DS.World(tmp_path / "old", rows)
    wn = DS.World(tmp_path / "new", rows)
    ro, rn = wo.run(src=old), wn.run(src=new_src)
    assert ro.rc == 0, ro.log[-600:]
    assert rn.rc == 0, rn.log[-600:]
    for role in ("suite_main", "suite_pool", "blocklist"):
        o, n = ro.dir(role), rn.dir(role)
        mo, mn = (json.loads((x / "manifest.json").read_text(encoding="utf-8")) for x in (o, n))
        # 판 6: contract_version(5 → 6)이 resolved_config 에 적혀 content_id 는 바뀜 — 내용 파일·params 해시가 같고 resolved_config 는 그 한 줄만 다름
        assert mo["params_hash"] == mn["params_hash"], f"{role}: params 해시가 달라짐"
        rc_o = (o / "resolved_config.yaml").read_text(encoding="utf-8")
        rc_n = (n / "resolved_config.yaml").read_text(encoding="utf-8")
        assert rc_o.replace('"contract_version": 5', '"contract_version": 6') == rc_n
        assert _files(o) == _files(n), f"{role}: 산출 파일 바이트가 달라짐"
        assert [p["role"] for p in mo["parents"]] == [p["role"] for p in mn["parents"]]
    xo, xn = ro.measures()["pbench.dev"], rn.measures()["pbench.dev"]
    assert {k: v for k, v in xn.items() if k not in NEW_DEV_KEYS} == xo
    assert xn["context_attached"] == 0 and xn["context_missing"] == 0
    assert xn["context_docs"] is None and xn["context_dropped_answer_in_prompt"] == 0
    assert xn["exam_split"]["gate_ids"] == xo["exam_split"]["gate_ids"]
    assert xn["exam_split"]["gate_ids_sha256"] == xo["exam_split"]["gate_ids_sha256"]
    # 장부는 새 제외 사유 하나(0)만 더함
    lo, ln = ro.measures()["pbench.ledger"], rn.measures()["pbench.ledger"]
    assert ln["dropped"].pop("context_answer_in_prompt") == 0
    assert ln == lo


def test_pb96_context_free_inputs_give_byte_identical_outputs_and_same_gate(tmp_path):
    check_context_free_identity(tmp_path)


def test_pb96_gate_equals_previous_code_when_the_same_items_get_a_context(tmp_path):
    """지문이 붙은 문항이 있는 입력: 지문 입력 도입 전 코드(지문 없이 질문만 싣던 때)와 gate id 목록·sha256·시험·풀 문항 id 가 같다
    (다른 것은 접은 글과 정답 글이 든 한 문항의 제외뿐)."""
    old = _old_src(tmp_path)
    if old is None:
        pytest.skip(f"기준 커밋 {CTX_BASE_REV} 의 pbench 를 꺼내지 못함(얕은 복제)")
    rows, docs, info = make_rows()
    wo = CtxWorld(tmp_path / "old", rows, docs)
    wn = CtxWorld(tmp_path / "new", rows, docs)
    ro = wo.run(wo.params(context=None), src=old)  # 옛 코드는 context 키를 모름(지문 없이 질문만)
    rn = wn.run()
    assert ro.rc == 0, ro.log[-600:]
    assert rn.rc == 0, rn.log[-600:]
    eo, en = (r.measures()["pbench.dev"]["exam_split"] for r in (ro, rn))
    assert eo["gate_ids"] == en["gate_ids"] and eo["gate_ids_sha256"] == en["gate_ids_sha256"]
    leak = f"qa:polqa_v1:{info['leak_k']:04d}"
    ids_o = {x["id"] for x in ro.rows("suite_main")}
    ids_n = {x["id"] for x in rn.rows("suite_main")}
    assert ids_o - ids_n == {leak} and ids_n <= ids_o
    assert {x["id"] for x in ro.rows("suite_pool")} == {x["id"] for x in rn.rows("suite_pool")}
    assert (
        ro.measures()["pbench.dev"]["context_items"] == rn.measures()["pbench.dev"]["context_items"]
    )


@pytest.mark.slow
def test_neg_pb96_a_changed_default_is_caught_by_the_byte_comparison(tmp_path):
    """음성 대조: 기본 입력의 산출을 바꾸는 변이(질문 앞에 접지 않았는데 공백을 붙임) → 바이트 대조가 잡는다."""
    src = V.mutated_src(
        tmp_path,
        [
            (
                "devsuite.py",
                'it["_year"] = exam_year(r)',
                'it["_year"] = exam_year(r)\n            it["prompt"]["question"] += " "',
            )
        ],
    )
    with pytest.raises(AssertionError) as e:
        check_context_free_identity(tmp_path / "id", new_src=src)
    print(f"\n[음성 대조 잡힘] {str(e.value).splitlines()[0][:200]}")


# ═════════════════════════ 선언 ═════════════════════════
def test_pb97_declarations_name_the_context_role_postcheck_and_precheck():
    import tomllib

    t = tomllib.loads((REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8"))
    c = next(x for x in t["consumes"] if x["role"] == "context")
    assert (
        c["type"] == "text_jsonl"
        and c["commands"] == ["holdout_dev", "final"]
        and c["many"] is True
    )
    assert "inputs.context_docs" in t["precheck"]["items"]
    for pr in t["produces"]:
        if pr["role"] in ("suite_main", "suite_pool"):
            assert "pbench.context_attached_recheck" in pr["postcheck"]
        if "holdout_dev" in pr["commands"]:
            assert any(p["role"] == "context" and p.get("optional") for p in pr["parents"]), pr[
                "role"
            ]
    assert "context" in t["parameters"]
    from pmodel_pbench import toolspec

    assert toolspec.compare() == [] and toolspec.copies_diff() == []
    # 지문 키가 기본값이면 params 해시에서 빠짐
    from pmodel_pbench.params import HoldoutDevParams, dump

    ref = {"ref": "art://x@v1", "content_id": "merkle:sha256:" + "0" * 64, "path": "<output>/x"}
    base = {
        "external": [ref],
        "registry": ref,
        "external_dev": {"task_by": "Subject"},
        "position": "balanced_cyclic",
    }
    assert "context" not in dump(HoldoutDevParams.model_validate(base))
    assert dump(HoldoutDevParams.model_validate({**base, "context": [ref]}))["context"] == [ref]
