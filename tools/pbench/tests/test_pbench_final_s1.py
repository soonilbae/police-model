# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench `final`·`final_gen`(봉인 시험 묶음 0.1판 S1 — docs/tools/pbench.md §20, 사람 결정 D2-0446·D2-0449) 시험 PB-98~106.

입력은 전부 합성 — 기출·2026 기출의 실제 글이 없다(「보기A12」 같은 지어낸 문자열만). 기대값은 이 파일이 문안(§20.3·§19.4)에서 따로 셈한다
(`DS.oracle_split`·아래 `want_*` — 제품의 final·finalpost 함수를 부르지 않는다). 도구는 하위 프로세스(검은 상자)로 돌린다.
음성 대조는 도구 소스 사본에 변이를 심어 돌려 실패하는지 본다(`neg_*`, `-s` 로 잡힌 문구가 보임).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tomllib
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import pbench_testlib as P
import pytest
import test_pbench_dev_context as DC
import test_pbench_dev_suite as DS
import test_pbench_v4_te as V
import zstandard
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[3]
SUITES = ("suite_final_heldout", "suite_final_aux", "suite_scored")
ROLES = ("id_registry", *SUITES, "blocklist", "contam", "near_index")
#: 판 6 S2 — near_dup 값이 필수. 이 시험 세계(지어낸 짧은 문항)는 완전 일치 쪽만 쓰도록 두 끝값을 크게(S1 의 줄기+보기 열쇠 일치와 같은 간선) — 근접 중복 자체는 test_pbench_final_s2.py
NEAR_EXACT_ONLY = {
    "exact_max_chars": 400,
    "jaccard_from_chars": 500,
    "jaccard": 0.8,
    "short_min_words": 1,
    "answer_token_vocab": [],
}


# ═════════════════════════ 합성 입력 ═════════════════════════
def write_art(
    root: Path,
    tool: str,
    name: str,
    type_: str,
    write,
    *,
    parents: list[dict] | None = None,
    rights: dict | None = None,
    params: dict | None = None,
) -> dict:
    """산출물 하나(manifest 포함) — 하류가 입력으로 읽는 시험용 상류. write(디렉터리) 가 내용 파일을 씀."""
    w = mf.ArtifactWriter(root, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.0.0",
        "role": type_,
        "command": "fixture",
        "contract_version": 1,
        "params": params or {"fixture": "test_pbench_final_s1", "name": name},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    ph = mf.params_hash(body["params"])
    pars = parents or []
    key = mf.derivation_key(
        parents=pars,
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    d = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "human",
            "parents": pars,
            "producer": {
                "tool": tool,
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
    return V.ref_of(root, d)


def zwrite(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    P._mu().write_jsonl_zst(path, rows)


def write_registry(root: Path, name: str, units: list[dict], sources: list[str]) -> dict:
    units = sorted(units, key=lambda u: u["unit_id"])
    counts: dict[str, int] = {}
    for u in units:
        counts[u["reason"]] = counts.get(u["reason"], 0) + 1
    hdr = {
        "version": "v0",
        "purpose": "study",
        "rules_version": 2,
        "seed": 0,
        "regroup_keys": V.ALL_KEYS,
        "sources": sorted(sources),
        "inputs": [],
        "counts": counts,
    }

    def w(d: Path) -> None:
        zwrite(d / "units" / "shard_000000.jsonl.zst", units)
        (d / "registry.json").write_text(json.dumps(hdr, ensure_ascii=False), encoding="utf-8")

    return write_art(root, "pbench", name, "id_registry", w)


def squash(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFC", s) if not ch.isspace())


def sha12(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def rec_unit(rid: str, source: str, group: str, reason: str = "case_reserve") -> dict:
    return {
        "unit_id": f"record:{rid}",
        "kind": "record",
        "source": source,
        "doc_id": rid,
        "item_key": None,
        "group_id": group,
        "reason": reason,
        "train_policy": "exclude_item",
    }


def item_unit(doc: str, key: str) -> dict:
    return {
        "unit_id": f"item:{doc}#{key}",
        "kind": "item",
        "source": "law",
        "doc_id": doc,
        "item_key": key,
        "group_id": f"group:item:{doc}#{key}",
        "reason": "item_sample",
        "train_policy": "exclude_item",
    }


def cand_row(task: str, k: int, *, origin: str = "derived") -> dict:
    return {
        "id": f"{task}:statute:1:k{k}",
        "task": task,
        "item_origin": origin,
        "record_source": "human",
        "source": "law",
        "source_doc_id": "statute:1",
        "unit_key": f"k{k}",
        "group_id": f"group:item:statute:1#k{k}",
        "prompt": {
            "question": f"가상채점문항센티널 {task} {k} 번 질문?",
            "options": [{"text": f"{task}보기{k}{c}", "key": i} for i, c in enumerate("ABC")],
        },
        "answer": {"choice_index": 0, "text": f"{task}보기{k}A"},
        "scoring": "choice",
    }


class FW:
    """final 한 세계: DS.World(기출·2026·평가 목록) + 연구용 v0 + 학습 쪽 도메인 QA + 채점형 후보 + 표시 겹 + 개발 차단목록."""

    def __init__(
        self,
        base: DS.World,
        *,
        scored_origin: str = "derived",
        n_cand: int = 8,
        cross: bool = False,
    ):
        self.w = base
        root = base.root
        a = {r["id"]: r for r in base.rows}
        sealed = {r["id"]: r for r in DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"])}
        self.sealed_ids = sorted(sealed)
        # 학습 쪽 도메인 QA 넷 — 001·003 은 v0 의 같은 묶음, 002·004 는 v0 밖.
        gate = DS.oracle_split(base.rows, 40, 30)
        self.gate = gate["gate"]
        self.dev_id = sorted(gate["main"])[0]  # 개발 쪽 문항 하나(001 과 줄기+보기가 같음)
        self.gate_id = sorted(self.gate)[0]  # 봉인 gate 문항 하나(003 과 같음)
        self.sealed_link = self.sealed_ids[0]  # 2026 문항(002 와 같음)
        dom = []
        self.cross_id = self.sealed_ids[3]
        rows_ = [
            ("001", a[self.dev_id]),
            ("002", sealed[self.sealed_link]),
            ("003", a[self.gate_id]),
            ("004", None),
        ]
        if cross:  # 005 는 003 과 같은 v0 묶음이고 다른 2026 문항과 같음 → gate 문항과 2026 문항이 한 성분(서로 다른 봉인 묶음)
            rows_.append(("005", sealed[self.cross_id]))
        for k, ev in rows_:
            r = V.qrec("aihub_d", k, options=("도메인보기하나", "도메인보기둘"))
            if ev is not None:
                r["prompt"]["question"] = ev["prompt"]["question"]
                r["prompt"]["options"] = json.loads(json.dumps(ev["prompt"]["options"]))
                r["answer"]["text"] = ev["answer"]["text"]
            dom.append(r)
        self.dom_rows = dom
        self.dom = V.write_qa(root, "aihub_d", dom, rights=V.RIGHTS)
        units = [
            rec_unit("qa:aihub_d:001", "aihub_d", "group:qa:aihub_d:001"),
            rec_unit("qa:aihub_d:003", "aihub_d", "group:qa:aihub_d:001"),  # 001 과 한 묶음
        ]
        if cross:
            units.append(rec_unit("qa:aihub_d:005", "aihub_d", "group:qa:aihub_d:001"))
        units += [item_unit("statute:1", f"k{k}") for k in range(1, n_cand + 1)]
        units += [item_unit("statute:1", f"i{k}") for k in range(1, n_cand + 1)]
        self.v0_units = units
        self.v0 = write_registry(root, "id-registry-study-v0", units, ["aihub_d", "law"])
        cands = [cand_row("law_art", k, origin=scored_origin) for k in range(1, n_cand + 1)]
        cands += [
            {
                **cand_row("issue_pol", k),
                "unit_key": f"i{k}",
                "id": f"issue_pol:statute:1:i{k}",
                "group_id": f"group:item:statute:1#i{k}",
            }
            for k in range(1, n_cand + 1)
        ]
        self.cand_rows = cands

        def wc(d: Path) -> None:
            zwrite(d / "items" / "shard_000000.jsonl.zst", sorted(cands, key=lambda r: r["id"]))

        self.cands = write_art(
            root,
            "derive",
            "law-bench-candidates-study",
            "bench_candidates",
            wc,
            parents=[{"role": "registry", "content_id": self.v0["content_id"]}],
            params={"fixture": "test_pbench_final_s1", "registry": self.v0},
        )
        # 표시 겹 — 2026 문항 0002 에 학습 쪽 item 표시 하나
        self.marked = self.sealed_ids[1]
        mark = {
            "id": "qa:aihub_d:004",
            "unit": "record",
            "source": "aihub_d",
            "input": base.a["content_id"],
            "dup": None,
            "eval": {"kind": "item", "spans": [], "eval_refs": [sha12(f"record:{self.marked}")]},
            "flags": [],
            "hygiene": None,
        }

        def wm(d: Path) -> None:
            zwrite(d / "marks" / "shard_000000.jsonl.zst", [mark])
            (d / "marks.json").write_text(
                json.dumps(
                    {
                        "rules": {},
                        "inputs": [
                            {
                                "role": "registry_eval",
                                "content_id": base.reg["content_id"],
                                "source": None,
                            }
                        ],
                        "counts": {},
                    }
                ),
                encoding="utf-8",
            )

        self.marks = write_art(root, "prep", "marks-v0", "clean_marks", wm)
        self.other_q = "가상개발문항센티널 개발 하나 질문?"
        from pmodel_pbench import norm as N

        self.other_key = N.key_question(self.other_q)

        def wo(d: Path) -> None:
            zwrite(
                d / "ids" / "shard_000000.jsonl.zst",
                [
                    {
                        "unit_id": "record:" + self.dev_id,
                        "doc_id": self.dev_id,
                        "item_key": None,
                        "train_policy": "exclude_item",
                    }
                ],
            )
            zwrite(
                d / "derived" / "shard_000000.jsonl.zst",
                [{"key": self.other_key, "kind": "question", "item_id": "dev:1"}],
            )
            (d / "blocklist.json").write_text(
                json.dumps(
                    {
                        "norm_version": "norm-1",
                        "key_rule": "x",
                        "layers": {"ids": 1, "derived": 1},
                        "inputs": [],
                    }
                ),
                encoding="utf-8",
            )

        self.other = write_art(root, "pbench", "blocklist-tune-v0", "blocklist", wo)

    def params(self, **over) -> dict:
        p = {
            "external": [self.w.a, self.w.b],
            "candidates": [self.cands],
            "qa_domain": [self.dom],
            "registry": self.v0,
            "registry_eval": self.w.reg,
            "marks": self.marks,
            "blocklist_other": [self.other],
            "regroup_keys": V.ALL_KEYS,
            "exam_split": {"tune": 30, "gate": 40, "reserve": 6},
            "final_heldout_sources": [DS.SEALED],
            "gate_ids_sha256": DS.sha_ids(self.gate),
            "scored_tier": "final_aux",
            "scored_min_items": 5,
            "giant_component_max_share": 0.5,
            "near_dup": NEAR_EXACT_ONLY,
            "position": "balanced_cyclic",
        }
        p.update(over)
        return {k: v for k, v in p.items() if v is not None}

    def run(
        self,
        params: dict | None = None,
        *,
        src: Path | None = None,
        command: str = "final",
        outputs: dict | None = None,
    ):
        return self.w.run(
            params if params is not None else self.params(),
            src=src,
            outputs=outputs or {},
            command=command,
        )

    def full(self, params: dict | None = None, *, src: Path | None = None):
        """전체 실행 — 같은 소스로 표본을 먼저 돌려 그 id 로 승인 값을 채움(§20.10)."""
        p = params if params is not None else self.params()
        pil = self.run({**p, "limit": 2}, src=src)
        assert pil.rc == 0, pil.log[-600:]
        self.last_params = {
            **p,
            "full_run_approval": f"D2-9999@{Path(pil.st['id_registry']).name[:12]}",
        }
        return self.run(self.last_params, src=src)


def rows_of(d: Path, sub: str = "items") -> list[dict]:
    out: list[dict] = []
    for f in sorted((d / sub).glob("*.jsonl.zst")):
        raw = zstandard.ZstdDecompressor().stream_reader(f.open("rb")).read().decode("utf-8")
        out += [json.loads(x) for x in raw.splitlines() if x.strip()]
    return out


def mj(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fw(tmp_path_factory):
    rows = DS.exam_rows(
        "polqa_v1",
        DS.PLAN,
        DS.SUBJECTS,
        same_group=((3, 4, 5), (50, 51)),
        same_stem=((10, 60), (22, 85), (41, 95)),
    )
    world = FW(DS.World(tmp_path_factory.mktemp("final_basic"), rows))
    run = world.full()
    assert run.rc == 0, run.log[-1200:]
    return SimpleNamespace(w=world, run=run, rows=rows)


# ═════════════════════════ PB-100 gate 고정 · 봉인 묶음 셋 ═════════════════════════
def test_pb100_sets_gate_list_and_sealed_suites(fw):
    r, w = fw.run, fw.w
    heldout = rows_of(r.dir("suite_final_heldout"))
    aux = rows_of(r.dir("suite_final_aux"))
    assert [x["id"] for x in heldout] == w.sealed_ids and all(
        x["exposure"] == {"question": "blocked", "source_text": "external"} for x in heldout
    )
    assert {x["id"] for x in aux} == w.gate and len(aux) == 40, (
        "final_aux = 고정 gate 목록(문안 오라클) 전부"
    )
    assert mj(r.dir("suite_final_aux"))["pbench.final.gate_ids_sha256"] == DS.sha_ids(w.gate)
    sj = json.loads((r.dir("suite_final_aux") / "suite.json").read_text(encoding="utf-8"))
    assert (
        sj["tier"] == "final_aux"
        and sj["origins"]["generated"] == 0
        and sj["final"]["gate_ids_sha256"] == DS.sha_ids(w.gate)
    )
    assert (
        json.loads((r.dir("suite_final_heldout") / "access.json").read_text())["tier"]
        == "final_heldout"
    )
    scored = rows_of(r.dir("suite_scored"))
    per = {}
    for x in scored:
        per[x["task"]] = per.get(x["task"], 0) + 1
    assert per == {"law_art": 5, "issue_pol": 5}, "과제당 scored_min_items 에 닿을 때까지"
    assert all(x["item_origin"] in ("human", "derived") for x in heldout + aux + scored)
    # 기출은 원천 보기 순서 그대로, 채점형은 균형 배치
    src = {x["id"]: x for x in fw.rows}
    assert all(
        [o["text"] for o in x["prompt"]["options"]]
        == [o["text"] for o in src[x["id"]]["prompt"]["options"]]
        for x in aux
    )
    for t in per:
        pos = [0, 0, 0]
        for x in scored:
            if x["task"] == t:
                pos[x["answer"]["choice_index"]] += 1
        assert max(pos) - min(pos) <= 1


def test_pb100_merge_does_not_change_gate_and_dev_items_are_reported(fw):
    """001(v0 의 한 묶음)이 개발 문항 D 와, 003 이 gate 문항 G 와 줄기+보기가 같다 → D·G 는 한 성분. gate 는 그대로, D 는 dev_conflicts."""
    r, w = fw.run, fw.w
    cj = json.loads((r.dir("contam") / "contam.json").read_text(encoding="utf-8"))
    assert {x["item_id"] for x in cj["dev_conflicts"]} >= {w.dev_id}
    assert w.dev_id not in {x["id"] for x in rows_of(r.dir("suite_final_aux"))}
    aux = {x["id"]: x for x in rows_of(r.dir("suite_final_aux"))}
    held = {x["id"]: x for x in rows_of(r.dir("suite_final_heldout"))}
    assert aux[w.gate_id]["group_id"] != held[w.sealed_link]["group_id"], (
        "이 세계에서는 gate 문항과 2026 문항이 한 성분이 아님(아래 cross 시험이 한 성분인 경우)"
    )
    assert mj(r.dir("suite_final_aux"))["pbench.final.cross_tier_components"] == 0
    assert cj["kmmlu_hits"] is None, (
        "대조만 하는 원천(KMMLU-Redux 등)이 입력에 없음 — 재지 않은 칸은 null(0 아님)"
    )
    m = mj(r.dir("contam"))["pbench.contam"]
    assert m["dev_conflicts"] == len(cj["dev_conflicts"]) and m["kmmlu_hits"] is None


# ═════════════════════════ PB-101 v0.1 단조 ═════════════════════════
def test_pb101_v01_contains_v0_and_adds_group_closure_only(fw):
    r, w = fw.run, fw.w
    d = r.dir("id_registry")
    v01 = {u["unit_id"]: u for u in rows_of(d, "units")}
    for u in w.v0_units:
        n = v01[u["unit_id"]]
        assert (n["reason"], n["train_policy"], n["kind"], n["source"]) == (
            u["reason"],
            u["train_policy"],
            u["kind"],
            u["source"],
        )
    added = [u for k, u in v01.items() if k not in {x["unit_id"] for x in w.v0_units}]
    assert [u["unit_id"] for u in added] == ["record:qa:aihub_d:002"], (
        "2026 문항과 줄기+보기가 같은 학습 쪽 기록만 더해짐(004 는 아님)"
    )
    assert added[0]["reason"] == "group_closure" and added[0]["train_policy"] == "exclude_item"
    hdr = json.loads((d / "registry.json").read_text(encoding="utf-8"))
    assert hdr["version"] == "v0.1" and hdr["purpose"] == "study" and hdr["rules_version"] > 2
    # 001·003 의 묶음은 개발 문항 D·gate 문항 G 의 평가 묶음과 합쳐져 id 가 바뀜(두 단위는 같은 묶음)
    assert v01["record:qa:aihub_d:001"]["group_id"] == v01["record:qa:aihub_d:003"]["group_id"]
    m = mj(d)["pbench.v01_added"]
    assert (
        m["units"] == 1
        and m["by_reason"] == {"group_closure": 1}
        and m["near_dup_applied"] is True
        and m["policy_conflicts"] == 0
    )


def test_neg_pb101_v0_unit_missing_in_v01_is_caught(fw, tmp_path):
    src = V.mutated_src(
        tmp_path, [("final.py", "    units += added\n", "    units = units[1:] + added\n")]
    )
    run = fw.w.full(src=src) if False else fw.w.run(src=src, params={**fw.w.params(), "limit": 2})
    assert run.rc != 0 and "pbench.contains_prior" in run.items_failed(), run.log[-400:]
    print(f"\n[음성 대조 잡힘] contains_prior: {run.st['failures'][0]['message'][:160]}")


# ═════════════════════════ PB-102 사람 저작만 ═════════════════════════
def test_pb102_generated_item_in_candidates_fails_human_authored_only(tmp_path):
    rows = DS.exam_rows("polqa_v1", DS.PLAN, DS.SUBJECTS)
    world = FW(DS.World(tmp_path, rows), scored_origin="generated")
    run = world.run({**world.params(), "limit": 2})
    assert run.rc == 1 and "suite.gate_human_authored_only" in run.items_failed(), run.log[-500:]


# ═════════════════════════ PB-104 봉인 글 비노출 · PB-105 차단목록 ═════════════════════════
def test_pb104_no_sealed_text_in_registry_blocklist_contam_near_index(fw):
    r = fw.run
    needles = [
        "가상기출문항센티널 polqa_v1_heldout",
        "가상채점문항센티널",
        "보기A",
        "polqa_v1_heldout 0001 번",
    ]
    for role in ("id_registry", "blocklist", "contam", "near_index"):
        d = r.dir(role)
        blob = ""
        for f in sorted(d.rglob("*")):
            if f.is_file() and f.name != "manifest.json":
                blob += (
                    zstandard.ZstdDecompressor()
                    .stream_reader(f.open("rb"))
                    .read()
                    .decode("utf-8", "replace")
                    if f.suffix == ".zst"
                    else f.read_text(encoding="utf-8", errors="replace")
                )
        for n in needles:
            assert n not in blob, f"{role}: 봉인 글 조각이 산출에 있음 {n!r}"
    for x in rows_of(r.dir("near_index")):
        assert set(x) == {"eval_ref", "suite", "len_norm", "exact_key", "bands"}


def test_neg_pb104_text_in_near_index_is_caught(fw, tmp_path):
    src = V.mutated_src(
        tmp_path, [("final.py", '"bands": list(n.bands or []),', '"bands": [it["_orig_q"][:30]],')]
    )
    run = fw.w.run(src=src, params={**fw.w.params(), "limit": 2})
    assert run.rc != 0 and "pbench.no_eval_text" in run.items_failed(), run.log[-400:]
    print(f"\n[음성 대조 잡힘] no_eval_text: {run.st['failures'][0]['message'][:160]}")


def test_pb105_blocklist_merges_other_derived_lines_and_not_their_ids(fw):
    r, w = fw.run, fw.w
    d = r.dir("blocklist")
    der = {x["key"]: x for x in rows_of(d, "derived")}
    assert w.other_key in der and der[w.other_key]["item_id"] == "dev:1"
    ids = {x["unit_id"] for x in rows_of(d, "ids")}
    assert ids == {u["unit_id"] for u in rows_of(r.dir("id_registry"), "units")}, (
        "id 층 = v0.1 단위 전부"
    )
    assert "record:" + w.dev_id not in ids, "다른 차단목록의 id 층은 복사하지 않음"
    from pmodel_pbench import norm as N

    items = (
        rows_of(r.dir("suite_final_heldout"))
        + rows_of(r.dir("suite_final_aux"))
        + rows_of(r.dir("suite_scored"))
    )
    for it in items:  # 접기 전 원문 질문 열쇠가 모두 있음(문안 오라클)
        assert N.key_question(it["prompt"]["question"]) in der
    m = mj(d)["pbench.blocklist"]
    assert m["from_other"] == 1 and m["ids"] == len(ids) and m["derived"] == len(der)


def test_neg_pb105_other_derived_line_dropped_is_caught(fw, tmp_path):
    src = V.mutated_src(
        tmp_path,
        [
            (
                "final.py",
                "            merged[k] = dict(r)\n            from_other += 1\n",
                "            from_other += 1\n",
            )
        ],
    )
    run = fw.w.run(src=src, params={**fw.w.params(), "limit": 2})
    assert run.rc != 0 and "pbench.blocklist_covers" in run.items_failed(), run.log[-400:]
    print(f"\n[음성 대조 잡힘] blocklist_covers: {run.st['failures'][0]['message'][:160]}")


def test_contam_collects_marks_without_remeasuring(fw):
    r, w = fw.run, fw.w
    rows = {(x["eval_ref"], x["suite"]): x for x in rows_of(r.dir("contam"))}
    hit = rows[(sha12(f"record:{w.marked}"), "final_heldout")]
    assert hit["train_hits"] == {"item": 1, "item_answer": 0, "passage": 0, "citation": None}
    clean = rows[(sha12(f"record:{w.sealed_ids[2]}"), "final_heldout")]
    assert clean["train_hits"]["item"] == 0, "표시가 없는 평가 문항 = 검사했으나 0"
    scored = [x for x in rows.values() if x["suite"] == "scored"]
    assert scored and all(x["train_hits"] is None for x in scored), (
        "평가 목록 밖 문항은 재지 않음(null)"
    )
    assert mj(r.dir("contam"))["pbench.contam"]["train_hit_items"] == {
        "final_heldout": 1,
        "final_aux": 0,
        "scored": 0,
    }


# ═════════════════════════ 시작 전 검사 ═════════════════════════
def test_precheck_gate_list_must_match_the_fixed_record(fw):
    fx = fw.w
    run = fx.run(
        {**fx.params(gate_ids_sha256="0" * 64), "full_run_approval": "D2-9999@" + "0" * 12}
    )
    assert run.rc == 2 and "inputs.gate_ids_fixed" in run.items_failed(), run.log[-500:]


def test_precheck_full_run_needs_approval_and_values(fw):
    fx = fw.w
    run = fx.run(fx.params())
    assert run.rc == 2 and "full_run_not_approved" in run.err(), run.log[-400:]
    run = fx.run({**fx.params(giant_component_max_share=None), "limit": 2})
    assert run.rc == 0, "표본은 거대 성분 값 없이도 돔(셈만)"
    run = fx.run(
        {**fx.params(giant_component_max_share=None), "full_run_approval": "D2-9999@" + "0" * 12}
    )
    assert run.rc == 2 and "param_value_missing" in run.err(), run.log[-400:]
    # S2: near_dup 값은 표본·전체 모두 필요 — 통째로 null 이거나 한 칸이라도 null 이면 시작 전 거부
    for nd in (None, {**NEAR_EXACT_ONLY, "short_min_words": None}):
        run = fx.run({**fx.params(), "limit": 2, "near_dup": nd})
        assert run.rc == 2 and "param_value_missing" in run.err(), run.log[-400:]
        assert "params.near_dup_set" in run.items_failed()


def test_precheck_marks_must_come_from_the_same_eval_list(fw):
    fx = fw.w
    root = fx.w.root

    def wm(d: Path) -> None:
        zwrite(d / "marks" / "shard_000000.jsonl.zst", [])
        (d / "marks.json").write_text(
            json.dumps(
                {
                    "rules": {},
                    "inputs": [
                        {
                            "role": "registry_eval",
                            "content_id": "merkle:sha256:" + "1" * 64,
                            "source": None,
                        }
                    ],
                    "counts": {},
                }
            ),
            encoding="utf-8",
        )

    other = write_art(root, "prep", "marks-other", "clean_marks", wm)
    run = fx.run({**fx.params(marks=other), "limit": 2})
    assert run.rc == 2 and "inputs.marks_eval_list_same" in run.items_failed(), run.log[-400:]


def test_precheck_registry_must_be_v0_and_candidates_from_it(fw):
    fx = fw.w
    run = fx.run(
        {**fx.params(registry=fx.w.reg), "limit": 2}
    )  # 평가 목록(v0·study 이지만 후보의 registry 가 아님)
    assert run.rc == 2 and "inputs.candidates_registry_same" in run.items_failed(), run.log[-400:]


# ═════════════════════════ 표본 · 재실행 · 단독 재검사 ═════════════════════════
def test_sample_run_has_a_floor_per_branch_and_closed_ledger(fw):
    run = fw.w.run({**fw.w.params(), "limit": 1})
    assert run.rc == 0, run.log[-600:]
    for role in SUITES:
        assert rows_of(run.dir(role)), f"{role}: 표본에도 갈래마다 바닥 1 묶음"
    led = mj(run.dir("suite_final_aux"))["pbench.ledger"]
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    assert mj(run.dir("suite_final_aux"))["pbench.sample"]["limit"] == 1


def test_same_inputs_rerun_is_cached_and_standalone_postcheck_passes(fw):
    again = fw.w.run(fw.w.last_params)
    assert again.rc == 0 and all(again.st["cached"].values()), again.st
    assert {k: again.st[k] for k in ROLES} == {k: fw.run.st[k] for k in ROLES}, (
        "같은 입력·같은 코드 → 같은 산출물"
    )
    from pmodel_pbench import checks as C

    for role in ROLES:
        found = C.postcheck(fw.run.dir(role), out=fw.run.root)
        assert not found, (role, [(x.item, x.message[:120]) for x in found])


def test_two_independent_worlds_give_identical_content_ids(tmp_path):
    """결정적 도구 — 같은 입력을 따로 지은 두 출력 루트에서 일곱 산출물의 content_id 가 같다."""
    ids = []
    for tag in ("a", "b"):
        rows = DS.exam_rows(
            "polqa_v1", DS.PLAN, DS.SUBJECTS, same_group=((3, 4, 5),), same_stem=((10, 60),)
        )
        world = FW(DS.World(tmp_path / tag, rows))
        run = world.run({**world.params(), "limit": 3})
        assert run.rc == 0, run.log[-500:]
        ids.append(
            {r: json.loads((run.dir(r) / "manifest.json").read_text())["content_id"] for r in ROLES}
        )
    assert ids[0] == ids[1]


def test_pb100_gate_item_and_2026_item_in_one_component_gate_is_kept_and_counted(tmp_path):
    rows = DS.exam_rows(
        "polqa_v1",
        DS.PLAN,
        DS.SUBJECTS,
        same_group=((3, 4, 5), (50, 51)),
        same_stem=((10, 60), (22, 85), (41, 95)),
    )
    world = FW(DS.World(tmp_path, rows), cross=True)
    run = world.full()
    assert run.rc == 0, run.log[-600:]
    aux = {x["id"] for x in rows_of(run.dir("suite_final_aux"))}
    assert aux == world.gate, "gate 목록은 합쳐져도 줄지 않음(§20.3 ④)"
    assert mj(run.dir("suite_final_aux"))["pbench.final.cross_tier_components"] == 1
    cs = {(x["eval_ref"], x["suite"]): x["cross_tier"] for x in rows_of(run.dir("contam"))}
    assert (
        cs[(sha12(f"record:{world.gate_id}"), "final_aux")] is True
        and cs[(sha12(f"record:{world.cross_id}"), "final_heldout")] is True
    )
    assert cs[(sha12(f"record:{world.sealed_ids[2]}"), "final_heldout")] is False


def test_neg_pb100_reassigning_the_gate_is_caught_by_the_fixed_sha(fw, tmp_path):
    src = V.mutated_src(
        tmp_path,
        [
            (
                "final.py",
                "p.exam_split.gate, p.exam_split.tune, p.seed)",
                "p.exam_split.gate, p.exam_split.tune, p.seed + 1)",
            )
        ],
    )
    run = fw.w.run(src=src, params={**fw.w.params(), "limit": 2})
    assert run.rc == 2 and "inputs.gate_ids_fixed" in run.items_failed(), run.log[-400:]
    print(f"\n[음성 대조 잡힘] gate 고정 기록: {run.st['failures'][0]['message'][:140]}")


# ═════════════════════════ PB-106 지문 접기 ═════════════════════════
def test_pb106_context_is_folded_and_answer_leak_is_withheld_and_counted(tmp_path):
    rows, docs, info = DC.make_rows()
    gk = info["gate_k"][1]
    by = {DC.num(r["id"]): r for r in rows}
    docs[f"qa-context:polqa_v1:{gk}"] = (
        f"가상지문 {gk} 에 정답 글 {by[gk]['answer']['text']} 이 들어 있음\n"
    )
    base = DC.CtxWorld(tmp_path, rows, docs)
    world = FW(base)
    run = world.run({**world.params(), "context": list(base.ctx_texts), "limit": 100})
    assert run.rc == 0, run.log[-800:]
    aux = {x["id"]: x for x in rows_of(run.dir("suite_final_aux"))}
    ok = [k for k in info["gate_k"] if k != gk]
    for k in ok:
        rid = f"qa:polqa_v1:{k:04d}"
        assert aux[rid]["prompt"]["question"] == DC.expect_question(by[k], docs), (
            "접은 글 = {지문}\\n\\n{질문}(문안 오라클)"
        )
    assert f"qa:polqa_v1:{gk:04d}" not in aux, "정답 글이 지문에 든 문항은 싣지 않음"
    assert mj(run.dir("suite_final_aux"))["pbench.final.context_answer_in_prompt"] == {
        "final_heldout": 0,
        "final_aux": 1,
        "scored": 0,
    }
    noctx = world.run({**world.params(), "limit": 100})
    assert noctx.rc == 2 and "inputs.context_docs" in noctx.items_failed(), (
        "지문 입력이 없으면 지문 없이 싣지 않고 거부"
    )


# ═════════════════════════ PB-103 생성 갈래 ═════════════════════════
def gen_row(
    k: int,
    *,
    question: str | None = None,
    options: tuple[str, ...] | None = None,
    review: str | None = "passed",
    doc: str = "statute:1",
    key: str | None = "k1",
) -> dict:
    opts = options or (f"생성보기{k}A", f"생성보기{k}B", f"생성보기{k}C")
    r = {
        "id": f"gen_area:{doc}:g{k}",
        "task": "gen_area",
        "item_origin": "generated",
        "record_source": "synthetic",
        "source": "law",
        "source_doc_id": doc,
        "unit_key": key,
        "group_id": f"group:gen:{k}",
        "prompt": {
            "question": question or f"가상생성문항센티널 {k} 번 질문?",
            "options": [{"text": t, "key": i} for i, t in enumerate(opts)],
        },
        "answer": {"choice_index": 0, "text": opts[0]},
        "scoring": "choice",
    }
    if review is not None:
        r["gen"] = {
            "model": "m-1",
            "family": "f",
            "revision": "r1",
            "served_model": "m-1",
            "skills": [],
            "prompt_sha256": "0" * 64,
            "purpose": "bench",
            "area": "도메인",
            "review": {"status": review, "reviewers": ["a"], "sheet_content_id": "x"},
        }
    return r


def write_gen(root: Path, rows: list[dict], name: str = "gen-bench-v0") -> dict:
    def w(d: Path) -> None:
        zwrite(d / "items" / "shard_000000.jsonl.zst", sorted(rows, key=lambda r: r["id"]))

    return write_art(root, "synth", name, "bench_candidates", w)


def gen_params(fw_, gen: dict, **over) -> dict:
    r = fw_.run
    p = {
        "gen_items": [gen],
        "registry": V.ref_of(fw_.w.w.root, r.dir("id_registry")),
        "near_index": V.ref_of(fw_.w.w.root, r.dir("near_index")),
        "blocklist_human": V.ref_of(fw_.w.w.root, r.dir("blocklist")),
        "near_dup": NEAR_EXACT_ONLY,
        "position": "balanced_cyclic",
    }
    p.update(over)
    return p


def test_pb103_gen_branch_review_marker_near_human_and_no_id_layer(fw):
    root = fw.w.w.root
    sealed = {r["id"]: r for r in DS.exam_rows(DS.SEALED, {"26": 6}, ["헌법"])}[fw.w.sealed_ids[0]]
    near = gen_row(
        1,
        question=sealed["prompt"]["question"],
        options=tuple(o["text"] for o in sealed["prompt"]["options"]),
    )
    ok = [
        gen_row(2),
        gen_row(3, doc="not:in:registry", key=None),
        gen_row(4, doc="statute:1", key="k2"),
    ]
    gen = write_gen(root, [near, *ok])
    pil = fw.w.run({**gen_params(fw, gen), "limit": 2}, command="final_gen")
    assert pil.rc == 0, pil.log[-800:]
    run = fw.w.run(
        {
            **gen_params(fw, gen),
            "full_run_approval": f"D2-9999@{Path(pil.st['suite_final_gen']).name[:12]}",
        },
        command="final_gen",
    )
    assert run.rc == 0, run.log[-800:]
    suite = rows_of(run.dir("suite_final_gen"))
    assert {x["id"] for x in suite} == {x["id"] for x in ok}, (
        "사람 저작 봉인 문항의 정확 일치 변형은 싣지 않음 · 원문이 v0.1 문서가 아니어도 받음"
    )
    assert (
        json.loads((run.dir("suite_final_gen") / "access.json").read_text())["tier"]
        == "final_heldout"
    )
    m = mj(run.dir("suite_final_gen"))["pbench.gen"]
    assert (
        m["items"] == 3
        and m["dropped"]["near_human_sealed"] == 1
        and m["origins"]["by_model"] == {"m-1": 3}
    )
    bl = run.dir("blocklist")
    assert rows_of(bl, "ids") == [] and len(rows_of(bl, "derived")) == 3 * 2, (
        "파생 층만(문항마다 question·question_answer), id 층 0줄"
    )
    sj = json.loads((run.dir("suite_final_gen") / "suite.json").read_text(encoding="utf-8"))
    assert sj["origins"]["generated"] == 3 and sj["origins"]["human"] == 0
    from pmodel_pbench import checks as C

    for role in ("suite_final_gen", "blocklist"):
        assert not C.postcheck(run.dir(role), out=root)


def test_pb103_unreviewed_generated_item_rejects_the_whole_input(fw):
    root = fw.w.w.root
    gen = write_gen(
        root,
        [gen_row(5), gen_row(6, review=None), gen_row(7, review="pending")],
        name="gen-bench-unreviewed",
    )
    run = fw.w.run({**gen_params(fw, gen), "limit": 2}, command="final_gen")
    assert run.rc == 2 and "inputs.gen_reviewed" in run.items_failed(), run.log[-500:]
    assert "gen_area:statute:1:g6" in run.st["failures"][0]["message"] or "g6" in json.dumps(
        run.st["failures"], ensure_ascii=False
    )


def test_pb103_gen_prior_must_be_contained_and_registry_must_be_v01(fw):
    root = fw.w.w.root
    gen = write_gen(root, [gen_row(8)], name="gen-bench-v1")
    pil = fw.w.run({**gen_params(fw, gen), "limit": 2}, command="final_gen")
    assert pil.rc == 0, pil.log[-500:]
    prior = V.ref_of(root, pil.dir("blocklist"))
    # 옛 판 문항(g8)이 새 입력에 없으면 거부
    gen2 = write_gen(root, [gen_row(9)], name="gen-bench-v2")
    run = fw.w.run({**gen_params(fw, gen2, gen_prior=prior), "limit": 2}, command="final_gen")
    assert run.rc == 2 and "inputs.gen_prior_contained" in run.items_failed(), run.log[-500:]
    bad = fw.w.run({**gen_params(fw, gen, registry=fw.w.v0), "limit": 2}, command="final_gen")
    assert bad.rc == 2 and "inputs.registry_v01" in bad.items_failed(), bad.log[-500:]


def test_neg_pb103_units_registered_applied_to_generated_is_caught(fw, tmp_path):
    root = fw.w.w.root
    gen = write_gen(root, [gen_row(11, doc="not:in:registry", key=None)], name="gen-bench-neg")
    src = V.mutated_src(tmp_path, [("finalchecks.py", 'skip=("item.units_registered",),', "")])
    with pytest.raises(AssertionError):
        run = fw.w.run({**gen_params(fw, gen), "limit": 2}, command="final_gen", src=src)
        assert run.rc == 0, run.log[-200:]
    print("\n[음성 대조 잡힘] units_registered 를 생성에도 걸면 받아야 할 문항을 거부")


# ═════════════════════════ PB-98 [compat] ═════════════════════════
def test_pb98_declaration_compat_and_old_commands_stay_compatible():
    from pmodel_core import runner, spec

    t = tomllib.loads((REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8"))
    assert t["tool"]["contract_version"] == 6
    assert t["compat"] == {"compatible_from": 3, "commands": ["ids", "holdout", "holdout_dev"]}
    assert t["tool"]["commands"] == [
        "ids",
        "holdout",
        "holdout_dev",
        "final",
        "final_gen",
        "overlap",
    ]
    decl = spec.load_tool(REPO / "tools/pbench/tool.toml", strict=True)
    comp = {"params": {"x": 1}, "inputs": {}, "rights": {"train": "allow"}, "tool_version": "0.1.0"}
    for cmd in ("ids", "holdout", "holdout_dev"):
        why = runner._compat_why(
            decl,
            {**comp, "contract_version": 5, "command": cmd},
            {**comp, "contract_version": 6, "command": cmd},
        )
        assert why and why.startswith("끝남(호환"), (cmd, why)
    for cmd in ("final", "final_gen", "overlap"):
        assert (
            runner._compat_why(
                decl,
                {**comp, "contract_version": 5, "command": cmd},
                {**comp, "contract_version": 6, "command": cmd},
            )
            is None
        ), "새 명령은 옛 산출이 없어 호환 목록에 없음"
    assert decl.roles_for(
        {}, command="final"
    ) == [  # near_index(overlap_index) = D2-0452 배선으로 풂
        "id_registry",
        *SUITES,
        "contam",
        "near_index",
        "blocklist",
    ]


def _content(d: Path) -> dict[str, bytes]:
    skip = ("manifest.json", "measures.json", "resolved_config.yaml")
    return {
        str(f.relative_to(d)): f.read_bytes()
        for f in sorted(d.rglob("*"))
        if f.is_file() and f.name not in skip and "logs" not in f.relative_to(d).parts
    }


def _same_but_contract_version(old: Path, new: Path, what: str) -> None:
    mo, mn = (json.loads((x / "manifest.json").read_text(encoding="utf-8")) for x in (old, new))
    assert mo["params_hash"] == mn["params_hash"], f"{what}: params 해시가 달라짐"
    assert _content(old) == _content(new), f"{what}: 내용 파일 바이트가 달라짐"
    assert (mo["contract_version"], mn["contract_version"]) == (5, 6)
    ro = (old / "resolved_config.yaml").read_text(encoding="utf-8")
    rn = (new / "resolved_config.yaml").read_text(encoding="utf-8")
    assert ro.replace('"contract_version": 5', '"contract_version": 6') == rn, (
        f"{what}: resolved_config 가 contract_version 말고도 달라짐"
    )


def check_pb98(tmp_path: Path, new_src: Path | None = None) -> None:
    """판 5 소스(기준 커밋)와 지금 소스로 `ids`·`holdout` 을 돌려 내용 파일·params 해시가 같다(resolved_config 의 contract_version 한 줄만 5 → 6).
    holdout 은 **같은 입력(옛 사슬의 registry·후보)** 위에서 옛·새 소스를 따로 돌려 비교한다(contract_version 이 registry 의 content_id 를 바꾸므로 사슬을 따로 지으면 입력이 달라짐)."""
    import shutil

    base = tmp_path / "base"
    base.mkdir(parents=True)
    rev = os.environ.get("PBENCH_V5_REV", "0358a4a")
    p = subprocess.run(
        f"git -C {REPO} archive {rev} tools/pbench/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
        check=False,
    )
    if p.returncode != 0 or not (base / "tools/pbench/src/pmodel_pbench").is_dir():
        pytest.skip(f"기준 커밋 {rev} 의 pbench 를 꺼내지 못함")
    net = REPO / "packages/pmodel-testing/src/pmodel_testing/netblock"
    old_env = {
        "PYTHONPATH": os.pathsep.join(
            [
                str(base / "tools/pbench/src"),
                str(net),
                *filter(None, [os.environ.get("PYTHONPATH")]),
            ]
        )
    }
    sys.path.insert(0, str(REPO / "tests/vslice"))
    import vslice_lib as VL

    reg_names = {"id_registry": VL.NAMES["id_registry"]}
    got = {}
    net_env = (
        None
        if new_src is None
        else {
            "PYTHONPATH": os.pathsep.join(
                [str(new_src), str(net), *filter(None, [os.environ.get("PYTHONPATH")])]
            )
        }
    )
    for tag, env in (("old", old_env), ("new", net_env)):
        ch = VL.Chain(VL.mu.build(tmp_path / f"ids_{tag}"))
        r = VL.run_tool(
            "pbench", "ids", ch.ids_params(), out=ch.out, outputs=reg_names, run_id="ids", env=env
        )
        assert r.rc == 0, r.log[-500:]
        got[tag] = r.need("id_registry")
    _same_but_contract_version(got["old"], got["new"], "ids/id_registry")
    # holdout — 옛 소스로 만든 registry 위에서 같은 입력으로 옛·새 소스를 따로
    ch = VL.Chain(VL.mu.build(tmp_path / "ho_old"))
    r = VL.run_tool(
        "pbench", "ids", ch.ids_params(), out=ch.out, outputs=reg_names, run_id="ids", env=old_env
    )
    assert r.rc == 0, r.log[-500:]
    ch.runs["ids"] = r
    hp = ch.holdout_params()
    out_new = tmp_path / "ho_new_output"
    shutil.copytree(ch.out, out_new)
    names = {k: VL.NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")}
    ho_old = VL.run_tool(
        "pbench", "holdout", hp, out=ch.out, outputs=names, run_id="ho", env=old_env
    )
    ho_new = VL.run_tool(
        "pbench", "holdout", hp, out=out_new, outputs=names, run_id="ho", env=net_env
    )
    assert ho_old.rc == 0 and ho_new.rc == 0, (ho_old.log[-300:], ho_new.log[-300:])
    for role in names:
        _same_but_contract_version(ho_old.need(role), ho_new.need(role), f"holdout/{role}")
    # 옛 소스(판 5)가 만든 산출물을 지금 코드의 단독 재검사가 그대로 통과시킨다(판 6 measure 이름을 요구하지 않음)
    from pmodel_pbench import checks as C

    for d in (r.need("id_registry"), *(ho_old.need(k) for k in names)):
        found = C.postcheck(d, out=ch.out)
        assert not found, (d.name, [(x.item, x.message[:100]) for x in found])


@pytest.mark.slow
def test_pb98_old_commands_produce_the_same_content_bytes_as_the_previous_version(tmp_path):
    check_pb98(tmp_path)


@pytest.mark.slow
def test_neg_pb98_a_changed_old_command_rule_is_caught_by_the_byte_comparison(tmp_path):
    src = V.mutated_src(
        tmp_path,
        [
            (
                "holdout.py",
                'return "easy" if b < 256 * easy_share else "main"',
                'return "easy" if b < 256 * 0.1 else "main"',
            )
        ],
    )
    with pytest.raises(AssertionError) as e:
        check_pb98(tmp_path / "neg", src)
    print(f"\n[음성 대조 잡힘] check_pb98: {str(e.value).splitlines()[0][:200]}")


def test_old_artifacts_standalone_postcheck_does_not_demand_the_new_measure_names():
    from pmodel_pbench import checks as C

    new = {n for n, v in C.MEASURE_SINCE.items() if v == 6}
    assert len(new) == 16 and new <= set(
        C.MEASURE_NAMES
    )  # S1 9 + S2 7(near_dup·단일 수 둘·overlap 넷)
    assert not new & set(C.measure_names_for(5)), (
        "판 5 산출물의 단독 재검사는 판 6 칸을 요구하지 않음"
    )
    assert new <= set(C.measure_names_for(6))
