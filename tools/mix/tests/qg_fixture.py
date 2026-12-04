# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(CF·NS·X)
"""mix 판 16(docs/tools/mix.md §55 — 회차 MX-qg) 시험 재료 — 교체 갈래(swap-plan·swap-apply·swap-exposure)와 qgen 담금질 수용.

**모든 글은 지어낸 것이다** — 어느 기출·벤치의 글도 옮기지 않았다(봉인·개발 기출 글은 읽지 않음 — D2-0691·0692).
산출 꼴은 생산자 계약(respgen.md §35.14 — qverify.json·qanswer.json 머리 · 기록 meta.gen·meta.qgen)과 sft.md §42.32(trained-ids — sft 구현 전이라
꼴만 맞춘 합성 산출)를 따른다. 기준 혼합은 mix sft-overlay 산출의 꼴(meta.mix · 되새김 meta.mix.replay · measure mix.near_block).

§55.2.1 걸어 보기의 축소판: 층 A = law|mcq4(기준 답 줄 20 · 후보 6) · 층 B = precedent|ox(기준 10 · 후보 3, 그중 하나는 지문 목록에 심어 빠짐) ·
층 law|short(기준 5 · 후보 0 — n_s 0) · 층 admrul|short(기준 0 · 후보 2 — n_s 0) · 자유 글 5 · 되새김 4. 몫 0.10 → n_A 2 · n_B 1.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import ndb_support as NS
from pmodel_core import manifest as mf
from pmodel_mix.shards import write_jsonl_zst, write_sharded

REPO = X.REPO
TOL = 0.05
SEED = 20261204
SHARE = 0.10
FILL = "가상 조문 해설 문장이 이어지는 지어낸 연습용 글 "
#: 보존 경계(§55.2 ⑤ boundary) 재료 — 차단목록 v0.1 은 content_id 만 대조(산출 실물 없음). 보존 목록 v0·v0.1 은 실물 산출(SwapWorld.reg0·reg01 —
#: 〔193042Z ③〕 계보가 기준 혼합의 모든 판을 덮는지 = v0.1 의 registry.json inputs·단위 ⊇ 를 읽어 증명)
BL01 = "merkle:sha256:" + "c" * 64
OTHER = "merkle:sha256:" + "d" * 64


def _unit(doc: str) -> dict[str, Any]:
    return {"unit_id": f"doc:{doc}", "kind": "doc", "source": "law", "doc_id": doc, "item_key": None,
            "group_id": f"group:{doc}", "reason": "time_split", "train_policy": "exclude_doc"}  # fmt: skip


def make_registry_v01(out: Path, reg0: Path, name: str, *, proven: bool = True) -> Path:
    """보존 목록 v0.1 — v0 단위 + 한 단위. proven 거짓 = registry.json inputs 에 v0 가 없음(합집합 적용 증명 없음 — 음성 대조)."""
    c0 = mf.read_manifest(reg0)["content_id"]
    rows = sorted([_unit("reg-doc-0"), _unit(f"reg-doc-{name}")], key=lambda r: r["unit_id"])

    def write(p: Path) -> None:
        head = {
            "version": "v0.1", "purpose": "study", "rules_version": 1, "seed": 0, "regroup_keys": ["doc_id"], "sources": ["alpha", "law"],
            "inputs": [{"role": "registry", "content_id": c0}] if proven else [], "counts": {"final_reserve": len(rows)},
        }  # fmt: skip
        (p / "registry.json").write_text(json.dumps(head, sort_keys=True) + "\n")
        write_sharded(p / "units", rows, 50_000, allow_empty=True)

    return CF.commit_art(out, tool="pbench", name=name, type_="id_registry", parents=[{"role": "registry", "content_id": c0}], write=write,
                         params={"registry": X.ref(out, reg0, "r")})  # fmt: skip


def aref(cid: str, name: str = "x") -> dict[str, str]:
    return {"ref": f"art://pbench/{name}@v1", "content_id": cid, "path": f"<output>/pbench/{name}/{cid[14:26]}"}
OX_STEM = "다음 진술이 옳으면 O, 틀리면 X 를 고르십시오."
ANS_INST = "\n\n마지막 줄에 「답: …」 꼴로 답을 적으십시오."  # 길이 맞춤용(토큰 수 수백 — 자리 숫자 차이가 몫 1% 안)


def commit(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    write: Any,
    command: str = "fixture",
    params: dict[str, Any] | None = None,
    measures: dict[str, Any] | None = None,
    parents: list[dict[str, str]] | None = None,
) -> Path:
    """시험용 산출물 하나 — 본문 command 를 고를 수 있는 CF.commit_art."""
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": type_,
        "command": command,
        "contract_version": 1,
        "params": {**(params or {}), "fixture": "tools/mix/tests/qg_fixture"},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(json.dumps(measures or {}, sort_keys=True) + "\n")
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=parents or [], params_hash=ph, resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=tool, tool_version="0.1.0", engine=None, engine_versions=None, contract_version=1,
        source_digest=None, image_digest=None, tokenizer_line=None, chat_line=None, seed=None,
    )  # fmt: skip
    return w.commit({
        "contract_version": 1, "resumed_from": None, "derivation_key": key, "name": name, "type": type_,
        "provenance_class": "derived", "parents": parents or [],
        "producer": {"tool": tool, "tool_version": "0.1.0", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
        "params_hash": ph, "resolved_config": mf.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None,
        "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "measures": mf.MEASURES_NAME,
    })  # fmt: skip


def _meta(src: str, did: str, rid: str, q: str, **extra: Any) -> dict[str, Any]:
    return {
        "source": src, "source_doc_id": did, "unit_key": rid, "group_id": f"doc:{did}", "split": "train",
        "rule_version": "fx-1", "qa": {"question": q}, "task": {"family": "fx"}, "exposure_key": f"{did}#{rid}", **extra,
    }  # fmt: skip


def _mix(*, replay: bool = False, bucket: str = "domain") -> dict[str, Any]:
    m = {"bucket": bucket, "police": bucket == "domain", "generated": False, "reading": False, "repeat": 0, "input": "human[0]"}
    if replay:
        m.update(bucket="general", police=False, replay=True, input="replay[0]")
    return m


def _answer(group: str, i: int) -> str:
    return {"mcq4": "ABCD"[i % 4], "ox": "OX"[i % 2], "short": f"{10 + i % 7}일"}[group]


def _user(tag: str, group: str, i: int) -> str:
    """사용자 턴 — 기준 기록과 qgen 후보가 같은 틀(보기 넷 = render-7 꼴 · O/X = 지시 줄 + 진술 · 단답 = 「질문:」 + 답 꼴 지시)."""
    if group == "mcq4":
        return f"다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오.\n질문: {stem_of(tag, i)}\n" + "\n".join(
            f"{'ABCD'[k]}. {o}" for k, o in enumerate(OPTS)
        ) + ANS_INST
    if group == "ox":
        return f"질문: {OX_STEM}\n{ox_stmt(i) if tag == '2' else base_stmt(i)}{ANS_INST}"
    return f"질문: {stem_of(tag, i)}{ANS_INST}"


def stem_of(tag: str, i: int) -> str:
    return f"문제 {tag}{i:03d}: 가상 사례의 기간을 묻는 지어낸 물음"


def base_stmt(i: int) -> str:
    return f"기준 가상 기록 {i:03d} 은 통지 기한을 열흘로 본다는 지어낸 진술을 담는다"


OPTS = ("가상 보기 하나", "가상 보기 둘", "가상 보기 셋", "가상 보기 넷")
BODY = 8  # 응답 본문 FILL 반복 — 토큰 대부분을 본문이 차지하게(사용자 턴 차이가 층 토큰 몫 1~2% 안)


def base_rows() -> list[dict[str, Any]]:
    """기준 혼합(대조군이 학습한 혼합 꼴) 기록 — id 순."""
    rows: list[dict[str, Any]] = []
    for src, group, n in (("law", "mcq4", 20), ("precedent", "ox", 10), ("law", "short", 5)):
        for i in range(n):
            rid = f"b:{src}:{group}:{i:03d}"
            rows.append({
                "id": rid, "task_name": f"fx.{group}",
                "messages": [{"role": "user", "content": _user("1", group, i)},
                             {"role": "assistant", "content": f"{FILL * BODY}풀이 {i:03d}.\n답: {_answer(group, i)}"}],
                "meta": {**_meta(src, f"{src}:{i:04d}", rid, stem_of("1", i)), "mix": _mix()},
            })  # fmt: skip
    for i in range(5):
        rid = f"b:law:free:{i:03d}"
        rows.append({
            "id": rid, "task_name": "fx.free",
            "messages": [{"role": "user", "content": f"가상 설명 요청 {i:03d}"}, {"role": "assistant", "content": f"{FILL}자유 글 {i:03d}"}],
            "meta": {**_meta("law", f"law:9{i:03d}", rid, f"가상 설명 요청 {i:03d}"), "mix": _mix()},
        })  # fmt: skip
    for i in range(4):
        rid = f"r:hf:{i:03d}"
        rows.append({
            "id": rid, "task_name": "selfgen",
            "messages": [{"role": "user", "content": f"가상 일상 질문 {i:03d}"}, {"role": "assistant", "content": f"가상 일상 답 {i:03d}\n답: 예"}],
            "meta": {**_meta("hf_oasst2", f"hf:{i}", rid, f"가상 일상 질문 {i:03d}"), "mix": _mix(replay=True)},
        })  # fmt: skip
    return sorted(rows, key=lambda r: r["id"])




def qg_rows(leak_cid: str, *, long_b: bool = False, tag: str = "2") -> list[dict[str, Any]]:
    """qgen SFT 응답 기록(respgen qanswer 꼴 — qgen_sft_jsonl). long_b = 층 B 후보의 응답을 길게(토큰 맞춤 실패)."""
    rows: list[dict[str, Any]] = []
    plan = (("law", "mcq4_v", "mcq4", 6), ("precedent", "ox_k", "ox", 3), ("admrul", "value_q", "short", 2))
    for src, form, group, n in plan:
        for i in range(n):
            rid = f"qg:sft:{form}:{src}-c{i:03d}@k~0"
            stem = ox_stmt(i) if group == "ox" else stem_of(tag, i)
            opts = [{"text": t, "from": "code"} for t in OPTS]
            user = _user(tag, group, i)
            body = FILL * (BODY * 3 if (long_b and group == "ox") else BODY)
            ans = _answer(group, i + 1)
            gen: dict[str, Any] = {
                "unit_id": f"{src}-c{i:03d}", "chunk_sha256": "0" * 64, "form": form, "fact_id": f"{src}-c{i:03d}#f01",
                "answer": {"span": ans, "start": 0, "end": 1, "sentence": "가상 근거 문장", "sentence_start": 0, "sentence_end": 7},
                "generator": {"name": "gemma-4-31b-it"},
            }  # fmt: skip
            if group == "mcq4":
                gen.update(options=opts, letter=ans)
            rows.append({
                "id": rid, "task_name": f"qgen.sft.{form}",
                "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": f"{body}해설 {i:03d}.\n답: {ans}"}],
                "meta": {
                    **_meta(src, f"{src}:{500 + i:04d}", rid, stem),
                    "task": {"family": "qgen", "form": form, "share_tags": [group], "chance": 0.25},
                    "gen": gen,
                    "qgen": {"mode": "sft", "slot_id": f"s{i}", "form": form, "key_kind": "code", "fact_id": gen["fact_id"],
                             "verify": {"outcome": "pass"}, "tags": [],
                             "answer": {"route": "teacher_correct" if i % 2 == 0 else "rewritten_with_answer"},
                             "leak_list_passthrough": {"input_list_content_id": leak_cid, "checked_here": False}},
                },
            })  # fmt: skip
    return sorted(rows, key=lambda r: r["id"])


#: O/X 후보 진술 — 서로 멀게 지음(숫자만 다른 글끼리는 근접 판정이 줄줄이 걸림 — 기억 project-mix-ndb)
OX_STMTS = (
    "가상 판례 첫째 사건에서 법원은 통지 기한을 열흘로 본 것으로 지어낸 진술이다",
    "지어낸 두 번째 사안에서 행정청이 청문을 생략해도 된다고 판단한 가상의 설명이다",
    "세 번째 허구 기록은 압수물 환부 청구가 언제든 가능하다는 주장을 그대로 담고 있다",
)


def ox_stmt(i: int) -> str:
    return OX_STMTS[i]


class SwapWorld:
    """§55.2.1 축소판 세계 — 출력 루트 하나에 토크나이저·지문 목록 둘(L1·L2)·기준 혼합·qgen 응답 산출."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.out = root / "out"
        self.out.mkdir(parents=True)
        self.snap = CF.tiny_tokenizer_dir(root / "snap")
        self.tok = X.make_tokenizer_line(self.out, self.snap, name="swap-tokenizer")
        # L1 = 기준 혼합을 검사한 목록 — 층 B 후보 하나(ox_stmt(1))를 심음. L2 = 다음 판(다른 경우 2)
        self.l1 = NS.commit_list(self.out, NS.rows_with({"dev_299": [NS.row("dev_299", 1, ox_stmt(1))]}), name="leak-l1")
        self.l2 = NS.commit_list(self.out, NS.rows_with({"aux_1000": [NS.row("aux_1000", 2, ox_stmt(1))]}), name="leak-l2")
        self.l1_cid = mf.read_manifest(self.l1)["content_id"]
        self.l2_cid = mf.read_manifest(self.l2)["content_id"]
        # 보존 목록 v0 · v0.1(⊇ v0 — inputs 에 v0) · 증명 없는 v0.1(inputs 비움 — 음성 대조)
        self.reg0 = CF.make_registry(self.out, [("law", "reg-doc-0")])
        self.reg01 = make_registry_v01(self.out, self.reg0, "id-registry-v01")
        self.reg01_unproven = make_registry_v01(self.out, self.reg0, "id-registry-v01-unproven", proven=False)
        self.reg0_cid, self.reg01_cid, self.reg01_unproven_cid = (
            mf.read_manifest(d)["content_id"] for d in (self.reg0, self.reg01, self.reg01_unproven)
        )
        self.base = self.make_base("base-mix", base_rows(), self.l1_cid)
        self.base_l2 = None
        self.gen = self.make_gen("qgen-sft-law-answered", qg_rows(self.l1_cid))
        self.gen_long = self.make_gen("qgen-sft-long-answered", qg_rows(self.l1_cid, long_b=True))
        self.gen_l2 = self.make_gen("qgen-sft-l2-answered", qg_rows(self.l2_cid))

    def ref(self, d: Path) -> dict[str, str]:
        return X.ref(self.out, d, "a")

    def make_base(self, name: str, rows: list[dict[str, Any]], list_cid: str | None, *, registry_v01: str | None = None) -> Path:
        meas = {"mix.near_block": {"rule": "ndb-1", "list_content_id": list_cid}} if list_cid else {}
        params = {"registry": aref(self.reg0_cid, "census-registry"), "registry_v01": aref(registry_v01 or self.reg01_cid, "id-registry-v01"),
                  "blocklist": aref(BL01, "blocklist-v01")}  # fmt: skip
        return commit(self.out, tool="mix", name=name, type_="mixed_training_jsonl", command="sft-overlay",
                      write=lambda p: write_sharded(p / "records", rows, 50_000), measures=meas, params=params)  # fmt: skip

    def make_gen(
        self,
        name: str,
        rows: list[dict[str, Any]],
        *,
        mode: str = "sft",
        registry: str | None = None,
        answer_registry: str | None = None,
        blocklist: str = BL01,
        parent: bool = True,
        parent_drop: tuple[str, ...] = (),
    ) -> Path:
        """qanswer 산출 꼴 + 부모 qverify 산출(본문 params registry·blocklist · 기록 id) — 보존 경계 계보 재료.
        registry = qverify 본문의 보존 목록(기본 v0.1) · answer_registry = qanswer 본문의 보존 목록(기본 registry 와 같음) ·
        parent 거짓 = 본문 items 없음(계보 누락) · parent_drop = 부모 qverify 에 없는 id(그 기록의 계보 누락)."""
        registry = registry or self.reg01_cid
        answer_registry = answer_registry or registry
        cid = rows[0]["meta"]["qgen"]["leak_list_passthrough"]["input_list_content_id"]
        prow = [{"id": r["id"]} for r in rows if r["id"] not in parent_drop]
        qv = commit(self.out, tool="respgen", name=f"{name}-verified", type_="qgen_verified_jsonl", command="qverify",
                    write=lambda p: write_sharded(p / "records", prow, 50_000),
                    params={"registry": aref(registry, "id-registry-v01"), "blocklist": aref(blocklist, "blocklist-v01")})  # fmt: skip
        gparams = {"registry": aref(answer_registry, "id-registry-v01")}
        if parent:
            gparams["items"] = {"ref": f"art://respgen/{name}-verified@v1", "content_id": mf.read_manifest(qv)["content_id"],
                                "path": "<output>/" + qv.relative_to(self.out).as_posix()}  # fmt: skip

        def write(p: Path) -> None:
            write_sharded(p / "records", rows, 50_000)
            head = {"command": "qanswer", "mode": mode, "leak_list_passthrough": {"input_list_content_id": cid, "checked_here": False}}
            (p / "qanswer.json").write_text(json.dumps(head, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

        return commit(self.out, tool="respgen", name=name, type_="qgen_sft_jsonl", command="qanswer", write=write, params=gparams)

    def plan_params(self, **over: Any) -> dict[str, Any]:
        p = {
            "base": self.ref(self.base), "gen_swap": [self.ref(self.gen)], "leak_list": self.ref(self.l1),
            "tokenizer": self.ref(self.tok), "gen_swap_share": SHARE, "gen_swap_token_tol": TOL, "gen_swap_seed": SEED,
        }  # fmt: skip
        p.update(over)
        return p

    # ── sft trained-ids(sft.md §42.32 꼴 — 합성) ──

    def trace(self, name: str, records_cid: str, *, lr: float = 1e-5) -> Path:
        params = {"records": {"ref": "art://mix/x@v1", "content_id": records_cid, "path": "<output>/mix/x/0"},
                  "init": {"ref": "art://ckpt/init@v1", "content_id": "merkle:sha256:" + "1" * 64, "path": "<output>/ckpt/init/0"},
                  "lr": lr, "epochs": 2}  # fmt: skip
        return commit(self.out, tool="sft", name=name, type_="sft_trace", command="train",
                      write=lambda p: (p / "trace.json").write_text("{}\n"), params=params)  # fmt: skip

    def trained(
        self,
        name: str,
        records_cid: str,
        rows: dict[str, tuple[int, int, int]],
        *,
        role: str | None = "final",
        counted: int = 24,
        rps: int = 4,
        epochs: int = 2,
        init: str = "merkle:sha256:" + "1" * 64,
        lr: float = 1e-5,
        parents: dict[str, str] | None = None,
    ) -> Path:
        """rows = {id: (tokens, loss_tokens, trained_times)} — trained = trained_times > 0."""
        tr = self.trace(f"{name}-trace", records_cid, lr=lr)
        tcid = mf.read_manifest(tr)["content_id"]
        trained = sorted(i for i, (_t, _l, n) in rows.items() if n > 0)
        doc = {
            "rule": "ids-1",
            "run": {"trace_content_id": tcid, "params_hash": "fx", "parents": {"records": records_cid, "init": init, **(parents or {})}, "producer": {"tool": "sft", "tool_version": "0.1.0"}, "command": "train-keep"},
            "checkpoint": None if role is None else {"content_id": "merkle:sha256:" + "2" * 64, "role": role, "step": counted},
            "steps": {"total": counted, "counted": counted, "records_per_step": rps, "epochs_counted": epochs},
            "records_content_id": records_cid, "init_content_id": init, "split_content_id": None,
            "counts": {"picked": len(rows), "val": 0, "eligible": len(rows), "too_long": 0, "trained": len(trained), "never_trained": len(rows) - len(trained), "val_scored": 0},
            "hashes": {}, "by_bucket": {},
        }  # fmt: skip

        def write(p: Path) -> None:
            (p / "ids.json").write_text(json.dumps(doc, sort_keys=True) + "\n", encoding="utf-8")
            (p / "lists").mkdir()
            (p / "lists" / "trained.json").write_text(json.dumps(trained) + "\n", encoding="utf-8")
            (p / "lists" / "eligible.json").write_text(json.dumps(sorted(rows)) + "\n", encoding="utf-8")
            write_jsonl_zst(p / "records.jsonl.zst", [
                {"id": i, "tokens": t, "loss_tokens": lt, "bucket": "domain", "trained_times": n, "epochs": [1, 2][:n]}
                for i, (t, lt, n) in sorted(rows.items())
            ])  # fmt: skip

        return commit(self.out, tool="sft", name=name, type_="sft_trained_ids", command="trained-ids", write=write)


def run_cmd(
    w: SwapWorld, command: str, params: dict[str, Any], name: str, *, env: dict[str, str] | None = None, tag: str | None = None
) -> tuple[int, dict[str, Any] | None, str]:
    """mix 교체 명령을 하위 프로세스로(spine 실행 규약 protocol 1)."""
    from pmodel_mix import swapmix  # noqa: PLC0415

    run_dir = w.root / "runs" / f"{command}-{tag or name}"
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"bundle_version": 1, "params": params, "origin": {}, "recipe": None,
                              "outputs": {swapmix.ROLE[command]: name}, "stage": "mix_swap", "run_id": name}, ensure_ascii=False),
                  encoding="utf-8")  # fmt: skip
    e = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (str(X.MIX_SRC), os.environ.get("PYTHONPATH")))), **(env or {})}
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_mix", command, "--params", str(pf), "--out", str(w.out), "--run-dir", str(run_dir)],
        env=e, capture_output=True, text=True, timeout=600, cwd=REPO,
    )  # fmt: skip
    st = None
    for nm in ("status.json", "precheck.json"):
        if (run_dir / nm).is_file():
            st = json.loads((run_dir / nm).read_text(encoding="utf-8"))
            break
    return r.returncode, st, r.stderr


# ───────────────────────────── 담금질 qgen 문답(qgen_verified_jsonl · mode cpt) ─────────────────────────────

#: 보기 넷 — 줄기보다 길게(질문만 대조하면 색인의 「줄기 + 정렬한 보기」와 길이 비가 0.5 에 못 미쳐 놓침 — §54.1 소비자 의무의 음성 대조 재료)
LONG_OPTS = (
    "처분 통지는 지어낸 규정에 따라 열흘 안에 서면으로 하여야 한다는 가상의 보기",
    "처분 통지는 가상의 예외 조항에 따라 구두로도 할 수 있다고 정한 지어낸 보기",
    "처분 통지 기한은 허구의 시행령이 정하는 날부터 스무날로 늘어난다는 보기",
    "처분 통지는 지어낸 관할 기관이 정한 서식으로만 할 수 있다는 가상의 보기",
)


def qgen_cpt_rows(per: dict[str, list[dict[str, Any]]], *, outcome: str = "pass") -> list[dict[str, Any]]:
    """blend fixture 의 조각마다 mcq4_v 하나(respgen qverify mode cpt 기록 꼴 — meta.qa.question = 줄기만 · 보기는 meta.gen.options).
    id 순 첫 기록(심을 문항)만 긴 보기(LONG_OPTS) — 나머지는 짧은 보기라 심은 문항과 길이 비가 갈려 근접 연쇄가 생기지 않음."""
    rows = []
    for did, cs in sorted(per.items()):
        for c in cs:
            k = c["metadata"]["chunk"]["n"]
            stem = f"{did} 제{k}조의 가상 통지 규정에 관한 지어낸 설명으로 옳은 것은 무엇인가"
            rid = f"qg:cpt:mcq4_v:{c['id']}@a~0"
            rows.append({
                "id": rid, "task_name": "qgen.cpt.mcq4_v",
                "messages": [{"role": "user", "content": stem}, {"role": "assistant", "content": ""}],
                "meta": {
                    "source": "law", "source_doc_id": did, "unit_key": f"{c['id']}~qg", "group_id": f"doc:{did}", "split": "train",
                    "rule_version": "qv-1", "qa": {"question": stem, "answer": ""},
                    "gen": {"unit_id": c["id"], "chunk_sha256": c["metadata"]["chunk"]["sha256"], "form": "mcq4_v", "fact_id": f"{c['id']}#f01",
                            "generator": {"name": "gemma-4-31b-it"}, "options": [], "letter": "B",
                            "answer": {"span": "", "start": 0, "end": 3, "sentence": f"제{k}조의 기간은 {k}일 이내로 한다.",
                                       "sentence_start": 0, "sentence_end": 9}},
                    "qgen": {"mode": "cpt", "slot_id": "s1", "key_kind": "code", "fact": {"kind": "period", "scope": None},
                             "verify": {"outcome": outcome, "rule_ref": "qv-1"}, "tags": [], "chance": 0.25},
                },
            })  # fmt: skip
    rows.sort(key=lambda r: r["id"])
    for j, r in enumerate(rows):
        opts = list(LONG_OPTS) if j == 0 else [f"{k + 1}{j:02d}일" for k in range(4)]
        stem = r["meta"]["qa"]["question"]
        ans = f"B. {opts[1]}"
        r["messages"] = [{"role": "user", "content": stem + "".join(f"\n{'ABCD'[i]}. {o}" for i, o in enumerate(opts))},
                         {"role": "assistant", "content": ans}]  # fmt: skip
        r["meta"]["qa"]["answer"] = ans
        r["meta"]["gen"]["options"] = [{"text": o, "from": "code"} for o in opts]
        r["meta"]["gen"]["answer"]["span"] = opts[1]
    return rows


def make_qgen_cpt(
    w: Any,
    leak_cid: str,
    *,
    name: str = "qgen-cpt-law",
    mode: str = "cpt",
    answer_form: str = "span_sentence",
    counts: bool = True,
    outcome: str = "pass",
    reference: bool = False,
) -> Path:
    """blend World(w.out·w.chunks·w.reg01·w.per)에 respgen qverify 산출 꼴(qgen_verified_jsonl) 하나."""
    rows = qgen_cpt_rows(w.per, outcome=outcome)
    head = {
        "command": "qverify", "mode": mode, "method": "blind2", "profile": {"answer_form": answer_form},
        "verifier": {"name": "gpt-oss-120b", "reference": reference}, "leak": {"list_content_id": leak_cid, "rule": "ndb-1", "checked_here": True},
    }  # fmt: skip

    def write(p: Path) -> None:
        write_sharded(p / "records", rows, 40)
        (p / "qverify.json").write_text(json.dumps(head, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    return commit(
        w.out, tool="respgen", name=name, type_="qgen_verified_jsonl", command="qverify", write=write,
        measures={"respgen.qverify.counts": {"in": len(rows), "pass": len(rows)}} if counts else {},
        params={"refs": [X.ref(w.out, w.chunks, "c"), X.ref(w.out, w.reg01, "r")], "variant": [mode, answer_form, counts, outcome, reference]},
        parents=[{"role": "chunks", "content_id": mf.read_manifest(w.chunks)["content_id"]},
                 {"role": "registry", "content_id": mf.read_manifest(w.reg01)["content_id"]}],
    )  # fmt: skip
