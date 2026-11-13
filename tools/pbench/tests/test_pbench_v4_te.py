# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench 계약 판 4(pbench.md §17, 연구용 보존 목록 v0, D2-0301) 독립 시험(test-engineer) — PB-40~PB-54(판 4 계약 확정 §17.11 ⑦ — PB-50~54) · PB-55~66(§17.12 ⑬ — 원천 사이 같은 사건·같은 지문 간선, 신뢰성 벤치 배선 — 파일 끝).

구현자의 시험(test_pbench_v4_dev.py)을 베끼지 않고 계약 문안에서 출발한다. 도구는 **하위 프로세스(검은 상자)** 로 돌리고,
기대값은 이 파일이 따로 계산한다(구현 함수 `study.cites`·`study.reserve`·`prior_check` 등을 부르지 않음).
입력은 전부 합성 — 2026 기출의 실제 글 없음(「가상…센티널」 문자열만).

음성 대조: 같은 검사 함수를 **도구 소스 사본에 변이를 심어** 다시 돌려 AssertionError 가 나야 한다(`neg_*` 시험, `-s` 로 실패 문구가 보임).
"""

from __future__ import annotations

import contextlib
import hashlib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import unicodedata
from collections import Counter
from pathlib import Path

import pbench_testlib as P
import pytest
import zstandard
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools/pbench/src"
ALL_KEYS = ["doc_id", "case_key", "context_hash", "question_near_dup"]
RIGHTS = dict.fromkeys(
    (
        "download",
        "store",
        "train",
        "evaluate",
        "rag_index",
        "serve_output",
        "serve_passage",
        "distribute",
        "release_weights",
        "cross_border_process",
    ),
    "allow",
)
EVAL_ONLY = {**RIGHTS, "train": "deny"}  # 학습 거부 · 평가 허용 = 평가 전용 원천
RAW_PATH = "lawcorpus/hf_joonhok/data/train-00000-of-00001.json"
APPEND = "\x00append"  # mutated_src 편집의 「옛 글」 자리에 쓰면 새 글을 파일 끝에 덧붙임
V6_NEW_MEASURES = {  # 판 6 이 더한 measure 칸(해당 없는 명령에서는 null) — 옛 명령의 옛 값은 그대로이고 이 이름만 늘 수 있음
    "pbench.final.suites",
    "pbench.final.gate_ids_sha256",
    "pbench.final.context_answer_in_prompt",
    "pbench.final.cross_tier_components",
    "pbench.final.origins",
    "pbench.v01_added",
    "pbench.giant_component",
    "pbench.contam",
    "pbench.gen",
    # 판 6 S2 — 같은 판 안에서 더한 칸(옛 명령에서는 null)
    "pbench.final.giant_max_share",
    "pbench.final.unhandled_train_hit_items",
    "pbench.final.near_dup",
    "pbench.overlap.pairs",
    "pbench.overlap.grid",
    "pbench.overlap.template_affixes",
    "pbench.overlap_skipped_by_reason",
}
NEW_REASONS = {"duty_precedent", "case_reserve", "doc_reserve", "eval_use", "follows_doc"}


# ═════════════════════════ 독립 읽기·실행 도우미 ═════════════════════════
def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def zlines(p: Path) -> list[dict]:
    raw = zstandard.ZstdDecompressor().stream_reader(p.open("rb")).read().decode("utf-8")
    return [json.loads(x) for x in raw.splitlines() if x.strip()]


def shard_rows(d: Path) -> list[dict]:
    return [r for f in sorted(d.glob("*.jsonl.zst")) for r in zlines(f)]


def is_sample(d: Path) -> bool:
    body = mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]
    return (body.get("params") or {}).get("limit") is not None


def artifact_dirs(out: Path, tool: str, name: str, *, full_only: bool = False) -> list[Path]:
    """manifest 가 있는 산출물(오래된 순). full_only = 표본(--limit) 산출물은 뺌 — 승인용 표본이 같은 이름 아래 남기 때문."""
    ds = sorted(
        (m.parent for m in (out / tool / name).glob("*/manifest.json")),
        key=lambda d: (d / "manifest.json").stat().st_mtime_ns,
    )
    return [d for d in ds if not is_sample(d)] if full_only else ds


def latest(out: Path, name: str) -> Path:
    """가장 나중의 전체 산출물(없으면 가장 나중의 표본 산출물) — 승인용 표본이 같은 이름 아래 있어도 전체를 고른다."""
    ds = artifact_dirs(out, "pbench", name, full_only=True) or artifact_dirs(out, "pbench", name)
    assert ds, f"산출물 없음: {name}"
    return ds[-1]


def units_of(d: Path) -> dict[str, dict]:
    return {u["unit_id"]: u for u in shard_rows(d / "units")}


def registry_of(d: Path) -> dict:
    return json.loads((d / "registry.json").read_text(encoding="utf-8"))


def measures_of(d: Path) -> dict:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def ref_of(out: Path, d: Path) -> dict:
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://{m['producer']['tool']}/{m['name']}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + d.relative_to(out).as_posix(),
    }


PILOT_LIMIT = 5
DECISION = "D2-9999"  # 승인 결정 번호 자리표시(시험용)


class PilotFailedError(RuntimeError):
    """승인용 표본이 돌지 않음 — AssertionError 가 아니라서 음성 대조(neg)가 「잡혔다」고 잘못 세지 않는다."""


def run_ids(
    out: Path,
    params: dict,
    run_dir: Path,
    *,
    name: str = "id-registry-study-v0",
    src: Path | None = None,
    approve: bool = True,
) -> tuple[int, dict | None, str]:
    """pbench ids 를 하위 프로세스로(src 를 주면 그 소스 사본이 먼저 import 됨).

    판 4 확정(§17.11 ⑥-5): 도메인 문답 입력이 있는 **전체** 실행은 같은 이름의 표본 산출물 id 12자로 승인이 있어야 돈다 —
    approve=True(기본)이면 먼저 **같은 소스**로 같은 입력·같은 이름의 표본(limit=PILOT_LIMIT)을 돌려 그 id 로 승인 값을 채운다
    (도구 코드가 다르면 승인이 거부되므로 변이 소스도 같은 소스로). 표본이 돌지 않으면 PilotFailedError(그 시험이 승인 없이
    거부 사유를 보려는 것이면 approve=False 로 직접 부름).
    """
    if (
        approve
        and params.get("qa_domain")
        and params.get("limit") is None
        and params.get("full_run_approval") is None
    ):
        prc, pst, plog = _run_ids_once(
            out, {**params, "limit": PILOT_LIMIT}, run_dir / "_pilot", name=name, src=src
        )
        if prc != 0 or not pst or not pst.get("id_registry"):
            raise PilotFailedError(f"승인용 표본이 돌지 않음(rc={prc}): {plog[-500:]}")
        params = {
            **params,
            "full_run_approval": f"{DECISION}@{Path(pst['id_registry']).name[:12]}",
        }
    return _run_ids_once(out, params, run_dir, name=name, src=src)


def _run_ids_once(
    out: Path,
    params: dict,
    run_dir: Path,
    *,
    name: str,
    src: Path | None,
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"bundle_version": 1, "params": params, "outputs": {"id_registry": name}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    env = dict(os.environ)
    if src is not None:
        env["PYTHONPATH"] = str(src) + os.pathsep + env.get("PYTHONPATH", "")
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_pbench",
            "ids",
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
        ],
        capture_output=True,
        text=True,
        cwd=REPO,
        env=env,
        check=False,
    )
    st = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    return (
        p.returncode,
        json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None,
        p.stdout + p.stderr,
    )


def mutated_src(tmp: Path, edits: list[tuple[str, str, str]]) -> Path:
    """tools/pbench/src 사본에 (파일, 옛 글, 새 글) 변이를 심는다. 옛 글이 없으면 시험 자체가 낡은 것이라 실패."""
    n = len(list(tmp.glob("mut_*")))
    dst = tmp / f"mut_{n}" / "src"
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, old, new in edits:
        f = dst / "pmodel_pbench" / rel
        t = f.read_text(encoding="utf-8")
        if old == APPEND:  # 모듈 끝에 덧붙임 — 함수 이름만 알면 되는 변이(내부 모양에 기대지 않음)
            f.write_text(t + "\n" + new + "\n", encoding="utf-8")
            continue
        assert old in t, (
            f"변이 자리({rel}) 가 없다 — 구현이 바뀌었으면 이 시험의 변이를 갱신: {old[:60]!r}"
        )
        f.write_text(t.replace(old, new, 1), encoding="utf-8")
    return dst


def neg(check, tmp: Path, edits: list[tuple[str, str, str]], *a, **kw) -> str:
    """같은 검사를 변이 소스로 돌리면 AssertionError 가 나야 한다. 반환 = 실패 문구(보고용)."""
    src = mutated_src(tmp, edits)
    with pytest.raises(AssertionError) as e:
        check(*a, src=src, **kw)
    msg = str(e.value).strip().splitlines()[0][:260] if str(e.value).strip() else "(빈 문구)"
    print(f"\n[음성 대조 잡힘] {check.__name__}: {msg}")
    return msg


# ═════════════════════════ 합성 입력 ═════════════════════════
def write_qa(
    out: Path,
    source: str,
    rows: list[dict],
    *,
    rights: dict | None = None,
    text_cids: tuple[str, ...] = (),
    name: str | None = None,
) -> dict:
    """qa_jsonl 산출물 하나(원천 하나). 도구가 입력을 다시 검사하므로 모양은 types.toml qa_jsonl 을 따른다."""
    name = name or f"{source.replace('_', '-')}-qa"
    rights = rights or RIGHTS
    rows = sorted(rows, key=lambda r: r["id"])
    w = mf.ArtifactWriter(out, tool="ingest", name=name)
    (w.path / "records").mkdir()
    P._mu().write_jsonl_zst(w.path / "records" / "shard_000000.jsonl.zst", rows)
    body = {
        "tool": "ingest",
        "tool_version": "0.0.0",
        "role": "qa",
        "command": "register",
        "contract_version": 17,
        "params": {"source": source, "fixture": "test_pbench_v4_te", "rows": len(rows)},
        "params_hash_excludes": [],
        "parents_in_run": {"text": text_cids[0]} if text_cids else {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    parents = [{"role": "text", "content_id": c} for c in text_cids]
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=parents,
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
            "type": "qa_jsonl",
            "provenance_class": "human",
            "parents": parents,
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
            "rights": rights,
            "measures": "measures.json",
        }
    )
    return ref_of(out, d)


def qrec(
    source: str,
    item: str,
    question: str | None = None,
    *,
    case: str | None = None,
    court: str = "대법원",
    group: str | None = None,
    doc_id: str | None = None,
    doc_key: str | None = None,
    split: str = "none",
    options: tuple[str, ...] = ("가상보기하나", "가상보기둘"),
) -> dict:
    """합성 문항(choice). case = metadata.src 사건 열쇠, doc_id = 해결된 지문 문서, doc_key = 해결 안 된 지문 문서 열쇠."""
    src: dict = {}
    if case is not None:
        src.update({"caseNo": case, "courtNm": court})
    dr, mode = None, "none"
    if doc_id is not None:
        dr = {
            "doc_id": doc_id,
            "resolved": True,
            "src_key": "판례정보일련번호",
            "src_value": doc_id.split(":", 1)[1],
        }
        mode = "ref"
    elif doc_key is not None:
        dr = {"doc_id": None, "resolved": False, "src_key": "doc_id", "src_value": doc_key}
        mode = "ref"
    q = question or f"가상기출문항센티널 {source} {item} 번 질문?"
    return {
        "answer": {
            "choice_index": 0,
            "grades": [],
            "label": None,
            "labels": [],
            "plausible_spans": [],
            "polarity": None,
            "ranking": [],
            "spans": [],
            "text": options[0],
            "triples": [],
            "unanswerable": False,
        },
        "dialogue": None,
        "doc_ref": dr,
        "evidence": [],
        "group_id": group or f"{source}:g:{item}",
        "id": f"qa:{source}:{item}",
        "kind": "choice",
        "metadata": {
            "offset_method": None,
            "origin_method": "human",
            "origin_model": None,
            "origin_parts": {
                "answer": "human",
                "context": None,
                "question": "human",
                "reference": None,
                "summary": None,
            },
            "raw_file_id": "raw:x/a.json",
            "raw_sha256": sha(f"raw:{source}"),
            "src": src,
            "src_item_id": item,
            "src_split": split,
            "subset": "a",
            "third_party_excerpt": [],
        },
        "prompt": {
            "context_mode": mode,
            "instruction": None,
            "options": [{"src_pos": i, "text": t} for i, t in enumerate(options)],
            "question": q,
        },
        "review": {"by": "unknown", "coverage": [], "level": "none"},
        "source": source,
        "triage": {"dup_group": None, "exclude_reason": None, "flags": []},
    }


def prec_world(tmp: Path, specs: list[dict]) -> Path:
    """판례 문서만 든 합성 상류(출력 루트 반환). specs: no·case·date·refs[·court·body]."""
    mu = P._mu()
    docs = []
    for s in specs:
        src = mu._prec_src(
            s["no"],
            court=s.get("court", "대법원"),
            case=s["case"],
            name="가상 사건",
            kind="형사",
            kind_code="400102",
            date=s["date"],
            refs=s.get("refs"),
        )
        # 본문이 문서마다 달라야 한다(같으면 상류가 dup_group 을 붙여 문서 전체가 한 묶음으로 이어짐)
        body = s.get("body", "가상 이유 문장이다.")
        if not s.get(
            "same_body"
        ):  # same_body = 본문 해시(dup_group)를 일부러 같게 — 제목 줄만 다름
            body += f" 고유 표지 {sha('body:' + str(s['no']))}"
        text = mu._prec_text(src, holding="가상 판시", reasons=[body])
        extra = (
            {"exclude_reason": "empty_body", "flags": ["empty_body"]} if s.get("exclude") else {}
        )
        docs.append(
            mu.Doc(f"prec:{s['no']}", text, "precedent", "precedent", src, RAW_PATH, **extra)
        )
    root = tmp / "pw"
    root.mkdir()
    saved = dict(mu.BUILDERS)
    mu.BUILDERS["precedent"] = lambda rng, docs=docs: docs
    try:
        mu.build(root, sources=("precedent",))
    finally:
        mu.BUILDERS.clear()
        mu.BUILDERS.update(saved)
    return root / "output"


def passage_specs(n: int = 40) -> list[dict]:
    """지문 문서로 쓸 오래된 판례(문서 단위 QA 의 doc_ref 가 가리킴)."""
    return [
        {"no": 900000 + i, "case": f"2018다9{i:05d}", "date": 20200101, "refs": "가상법 제9조"}
        for i in range(n)
    ]


def mk_out(tmp: Path, tag: str, extra: list[dict] | None = None) -> Path:
    d = tmp / tag
    d.mkdir(parents=True)
    return prec_world(d, passage_specs() + list(extra or []))


def base_params(**kw) -> dict:
    p = {
        "regroup_keys": ALL_KEYS,
        "time_split_after": "2025-07",
        "item_sampling": {
            "per_statute": 1,
            "police_statute_max": 5,
            "police_ministries": ["경찰청"],
        },
        "source_doc_policy": "keep_in_cpt",
    }
    p.update(kw)
    return p


def reserve_ids(units: dict[str, dict], source: str, *reasons: str) -> set[str]:
    """source 의 기록 단위 가운데 사유가 reasons 안인 것의 기록 id."""
    return {
        u["doc_id"]
        for u in units.values()
        if u["kind"] == "record" and u["source"] == source and u["reason"] in reasons
    }


# ═════════════════ PB-42·43·46 — 사건·문서 단위 보존 ═════════════════
def _sizes(n: int) -> list[int]:
    return [(1, 2, 3, 4, 2, 3, 1, 4, 2, 3)[i % 10] for i in range(n)]


def build_units_world(
    out: Path, kind: str, source: str, *, n: int = 16, flip: bool = False, split_of=None
):
    """단위 n 개(사건 또는 지문 문서), 단위마다 문항 1~4 개. flip = 단위 번호를 거꾸로 붙인 글 이름(입력 순서 독립성). 반환 = (qa 참조, {단위 이름: [기록 id]})."""
    rows, members = [], {}
    for c, size in enumerate(_sizes(n)):
        label = f"{(n - 1 - c) if flip else c:03d}"
        ukey = f"2024도{9000 + c}" if kind == "case" else f"prec:{900000 + c}"
        for j in range(size):
            item = f"{label}-{j}"
            sp = split_of(c, j) if split_of else "none"
            if kind == "case":
                r = qrec(source, item, case=ukey, group=f"{source}:case{c}", split=sp)
            else:
                r = qrec(source, item, doc_id=ukey, group=f"{source}:doc{c}", split=sp)
            rows.append(r)
            members.setdefault(ukey, []).append(r["id"])
    cids = (P.ref(out, "ingest", "precedent-text")["content_id"],) if kind == "doc" else ()
    return write_qa(
        out, source, rows, name=f"{source}-qa-{'f' if flip else 'n'}{len(rows)}", text_cids=cids
    ), members


def check_reserve(tmp: Path, kind: str, *, src: Path | None = None) -> None:
    """PB-42(case)·PB-43(doc): 같은 단위의 문항은 모두 같은 쪽 · 목표 문항 수에서 멈춤 · 결정적 · 시드·입력 순서."""
    reason = "case_reserve" if kind == "case" else "doc_reserve"
    out = mk_out(tmp, f"o_{kind}")
    qa, members = build_units_world(out, kind, "s1")
    target = 10
    sizes = {k: len(v) for k, v in members.items()}

    def go(seed, tag, qa_ref=qa, nm="id-registry-study-v0"):
        rc, _st, log = run_ids(
            out,
            base_params(qa_domain=[qa_ref], qa_reserve={"s1": {"target_items": target}}, seed=seed),
            tmp / f"run_{kind}_{tag}",
            name=nm,
            src=src,
        )
        assert rc == 0, log[-600:]
        d = latest(out, nm)
        return d, units_of(d)

    d0, u0 = go(0, "a")
    got = reserve_ids(u0, "s1", reason)
    assert got, "아무 기록도 보존되지 않았다"
    assert reserve_ids(u0, "s1", "case_reserve", "doc_reserve") == got, "다른 사유가 섞였다"
    picked_units = []
    for k, ids in members.items():
        flags = {i in got for i in ids}
        assert len(flags) == 1, (
            f"같은 {kind} 의 문항이 갈라졌다: {k} {sorted(i in got for i in ids)}"
        )
        if True in flags:
            picked_units.append(k)
    n = sum(sizes[k] for k in picked_units)
    assert n >= target, f"목표 {target} 에 못 닿음: {n}"
    assert any(n - sizes[k] < target for k in picked_units), (
        f"목표에서 멈추지 않았다(모든 단위가 빠져도 {target} 이상): {n}"
    )
    assert all(u["train_policy"] == "exclude_item" for u in u0.values() if u["kind"] == "record")
    assert all(
        u["source"] == "s1" and u["item_key"] is None for u in u0.values() if u["kind"] == "record"
    )
    # 결정적: 같은 입력·시드 → 같은 단위 바이트
    d0b, _ = go(0, "b", nm="id-registry-study-v0-again")
    assert {p.name: p.read_bytes() for p in (d0 / "units").glob("*")} == {
        p.name: p.read_bytes() for p in (d0b / "units").glob("*")
    }, "같은 입력인데 단위 바이트가 다르다(비결정)"
    # 시드가 손잡이: 다른 시드는 다른 단위 집합(이 입력에서 확인한 시드 쌍)
    _, u1 = go(1, "c", nm="id-registry-study-v0-seed1")
    other = reserve_ids(u1, "s1", reason)
    assert other != got, "시드를 바꿨는데 보존 단위가 같다(해시 순이 아님)"
    # 입력 순서·이름에 독립: 단위에 붙은 글 이름을 거꾸로 바꿔도 같은 사건·문서가 고른다
    qa_f, members_f = build_units_world(out, kind, "s1", flip=True)
    _, uf = go(0, "d", qa_ref=qa_f, nm="id-registry-study-v0-flip")
    got_f = reserve_ids(uf, "s1", reason)
    names = {i: k for k, ids in members_f.items() for i in ids}
    assert {names[i] for i in got_f} == set(picked_units), (
        "글 이름 순서에 따라 보존 단위가 달라졌다"
    )


def test_pb42_case_units_whole_and_stop_at_target(tmp_path):
    check_reserve(tmp_path, "case")


def test_pb43_doc_units_whole_and_stop_at_target(tmp_path):
    check_reserve(tmp_path, "doc")


def test_neg_pb42_case_split_across_sides(tmp_path):
    neg(
        check_reserve,
        tmp_path,
        [
            (
                "study.py",
                "            for r in members:\n                picked[r.id] = reason",
                "            for r in members[:1]:\n                picked[r.id] = reason",
            )
        ],
        tmp_path,
        "case",
    )


def test_neg_pb42_no_stop_at_target(tmp_path):
    neg(
        check_reserve,
        tmp_path,
        [
            (
                "study.py",
                "            if got >= target:\n                break",
                "            if False:\n                break",
            )
        ],
        tmp_path,
        "case",
    )


def test_neg_pb43_doc_units_in_plain_order_not_hash_order(tmp_path):
    neg(
        check_reserve,
        tmp_path,
        [("study.py", "for k in sorted(units, key=order):", "for k in sorted(units):")],
        tmp_path,
        "doc",
    )


def check_reserve_scope(tmp: Path, *, src: Path | None = None) -> None:
    """목록에 없는 원천·목표 0 은 보존 0(학습만) · 평가 전용 쓰임(eval_use_sources)은 기록 전부, 사유 eval_use."""
    out = mk_out(tmp, "o_scope")
    refs = []
    for s, kind in (("cq", "case"), ("zq", "case"), ("uq", "doc"), ("tb", "case")):
        ref, _ = build_units_world(out, kind, s, n=6)
        refs.append(ref)
    rc, _st, log = run_ids(
        out,
        base_params(
            qa_domain=refs,
            qa_reserve={"cq": {"target_items": 4}, "zq": {"target_items": 0}},
            eval_use_sources=["tb"],
        ),
        tmp / "run_scope",
        src=src,
    )
    assert rc == 0, log[-600:]
    u = units_of(latest(out, "id-registry-study-v0"))
    assert reserve_ids(u, "cq", "case_reserve"), "목표가 있는 원천이 보존 0"
    assert not reserve_ids(u, "zq", *NEW_REASONS), "목표 0 원천이 보존됨(학습만이어야 함)"
    assert not [x for x in u.values() if x["source"] == "uq"], "목록에 없는 원천이 보존됨"
    tb_all = sum(_sizes(6))
    tb = reserve_ids(u, "tb", "eval_use")
    assert len(tb) == tb_all, f"평가 전용 쓰임 원천은 기록 전부여야 함: {len(tb)}/{tb_all}"
    assert {x["train_policy"] for x in u.values() if x["source"] == "tb"} == {"exclude_item"}
    assert reserve_ids(u, "tb", "case_reserve", "doc_reserve") == set()


def test_pb42_scope_unlisted_zero_and_eval_use(tmp_path):
    check_reserve_scope(tmp_path)


def test_neg_pb42_scope_unlisted_source_reserved(tmp_path):
    neg(
        check_reserve_scope,
        tmp_path,
        [
            (
                "study.py",
                "elif targets.get(r.source, 0) > 0:",
                "elif targets.get(r.source, 3) > 0:",
            ),
            ("study.py", "target, got = targets[src], 0", "target, got = targets.get(src, 3), 0"),
        ],
        tmp_path,
    )


# ═════════════════ PB-46 — 원천 공식 split 은 읽지 않음 ═════════════════
def check_split_ignored(tmp: Path, *, src: Path | None = None) -> None:
    out = mk_out(tmp, "o_split")
    res = {}
    for tag, split_of in (
        ("train", lambda c, j: "train"),
        ("mixed", lambda c, j: ("train", "val", "test", "unknown", "none")[(c * 3 + j) % 5]),
    ):
        refs = []
        for s, kind in (("sc", "case"), ("sd", "doc")):
            rows = []
            for c, size in enumerate(_sizes(12)):
                ukey = f"2023다{7000 + c}" if kind == "case" else f"prec:{900000 + c}"
                for j in range(size):
                    kw = {"case": ukey} if kind == "case" else {"doc_id": ukey}
                    rows.append(
                        qrec(s, f"{c:03d}-{j}", group=f"{s}:u{c}", split=split_of(c, j), **kw)
                    )
            cids = (P.ref(out, "ingest", "precedent-text")["content_id"],) if kind == "doc" else ()
            refs.append(write_qa(out, s, rows, name=f"{s}-qa-{tag}", text_cids=cids))
        rc, _st, log = run_ids(
            out,
            base_params(
                qa_domain=refs,
                qa_reserve={"sc": {"target_items": 8}, "sd": {"target_items": 8}},
            ),
            tmp / f"run_split_{tag}",
            name=f"id-registry-split-{tag}",
            src=src,
        )
        assert rc == 0, log[-600:]
        d = latest(out, f"id-registry-split-{tag}")
        res[tag] = (
            {p.name: p.read_bytes() for p in (d / "units").glob("*")},
            units_of(d),
        )
    assert res["train"][1], "단위가 하나도 없다"
    assert res["train"][0] == res["mixed"][0], (
        "원천 split 값만 바꿨는데 단위 바이트가 달라졌다(원천 공식 split 을 읽음)"
    )


def test_pb46_source_split_does_not_change_units(tmp_path):
    check_split_ignored(tmp_path)


def test_neg_pb46_official_split_used_as_unit_key(tmp_path):
    neg(
        check_split_ignored,
        tmp_path,
        [
            (
                "study.py",
                'kind, key = "case", f"{court}|{raw}"',
                'kind, key = "case", f"{court}|{raw}|{meta.get(\'src_split\')}"',
            ),
            (
                "study.py",
                'kind, key = "doc", str(dr.get("src_value") or doc_id)',
                'kind, key = "doc", str(dr.get("src_value") or doc_id) + "|" + str(meta.get("src_split"))',
            ),
        ],
        tmp_path,
    )


# ═════════════════ PB-45 — 직무 조문 판례 ═════════════════
DUTY_ARTICLES = ["형사소송법 제200조의3", "형사소송법 제211조", "도로교통법 제44조"]
DUTY_MATCH = [  # (판례 번호, 참조조문 — 표기 그대로 인용)
    (710001, "형사소송법 제200조의3"),
    (710002, "교통사고처리특례법 제3조 제1항, 도로교통법 제44조 제1항"),
    (710003, "형사소송법 제211조"),
    (710004, "형사소송법 제200조의3 제1항, 형사소송법 제211조"),
    (710005, "도로교통법 제44조"),
    (710006, "형사소송법 제200조의3 제2항"),
    (710007, "형사소송법 제211조 제1항 제2호"),
    (710008, "민사소송법 제1조, 도로교통법 제44조"),
    (710009, "형사소송법 제211조"),
]
DUTY_DECOY = [  # 후보가 아니어야 함
    (720001, "민사소송법 제211조"),  # 조 번호만 같고 법 이름이 다름
    (720002, "형사소송법 제201조"),
    (720003, "도로교통법 제45조"),
    (720004, "도로교통법 제440조"),  # 제44조 뒤에 숫자가 이어짐 = 다른 조
    (720005, None),  # 칸이 비었음(하급심 다수)
    (720006, ""),
    (720007, "가상법 제1조"),
]


def duty_specs() -> list[dict]:
    specs = [{"no": n, "case": f"2019도{n}", "date": 20200301, "refs": r} for n, r in DUTY_MATCH]
    specs += [{"no": n, "case": f"2019도{n}", "date": 20200301, "refs": r} for n, r in DUTY_DECOY]
    specs.append(  # 본문(이유)에만 직무 조문이 나옴 — 참조조문 칸은 비어 있음
        {
            "no": 720008,
            "case": "2019도720008",
            "date": 20200301,
            "refs": None,
            "body": "이 사건에서 형사소송법 제200조의3 및 도로교통법 제44조가 적용된다.",
        }
    )
    return specs


def duty_expected(seed: int, max_n: int) -> list[str]:
    """계약 17.3 문안 그대로: 칸에 인용된 판례를 sha256("duty:<seed>:<판례일련번호>") 순 앞 max_n 개(문서 id 로)."""
    cand = [n for n, _ in DUTY_MATCH]
    cand.sort(key=lambda n: sha(f"duty:{seed}:{n}"))
    return [f"prec:{n}" for n in cand[:max_n]]


def check_duty(tmp: Path, *, src: Path | None = None) -> None:
    out = prec_world(tmp, duty_specs())
    dom = write_qa(out, "dq", [qrec("dq", "1"), qrec("dq", "2")])
    txt = P.ref(out, "ingest", "precedent-text")
    for seed, max_n in ((0, 4), (3, 6), (0, 20)):
        nm = f"id-registry-duty-{seed}-{max_n}"
        rc, _st, log = run_ids(
            out,
            base_params(
                text=[txt],
                qa_domain=[dom],
                duty_precedent_articles=DUTY_ARTICLES,
                duty_precedent_max=max_n,
                seed=seed,
            ),
            tmp / f"run_duty_{seed}_{max_n}",
            name=nm,
            src=src,
        )
        assert rc == 0, log[-600:]
        d = latest(out, nm)
        units = units_of(d)
        got = [u for u in units.values() if u["reason"] == "duty_precedent"]
        want = duty_expected(seed, max_n)
        assert sorted(u["doc_id"] for u in got) == sorted(want), (
            f"seed={seed} max={max_n}: 직무 판례 {sorted(u['doc_id'] for u in got)} != 기대 {sorted(want)}"
        )
        assert len(got) <= max_n, f"상한 {max_n} 초과: {len(got)}"
        for u in got:
            assert (u["kind"], u["source"], u["train_policy"]) == (
                "doc",
                "precedent",
                "exclude_item",
            ), u
            assert u["unit_id"] == f"doc:{u['doc_id']}"
        assert registry_of(d)["counts"]["duty_precedent"] == len(want)
        bad = {f"prec:{n}" for n, _ in DUTY_DECOY} | {"prec:720008"}
        assert not [u for u in units.values() if u["doc_id"] in bad], (
            "후보가 아닌 판례(법 이름 다름·다른 조·빈 칸·본문에만 나옴)가 단위가 됨"
        )


def test_pb45_duty_precedent_article_match_and_cap(tmp_path):
    check_duty(tmp_path)


def test_neg_pb45_cite_check_accepts_everything(tmp_path):
    neg(
        check_duty,
        tmp_path,
        [
            (
                "study.py",
                APPEND,
                "def cites(ref_text, articles, *a, **k):  # 변이: 무엇이든 걸림\n    return True",
            )
        ],
        tmp_path,
    )


def test_neg_pb45_blank_field_counts_as_candidate(tmp_path):
    neg(
        check_duty,
        tmp_path,
        [
            (
                "study.py",
                APPEND,
                "_orig_cites = cites\n"
                "def cites(ref_text, articles, *a, **k):  # 변이: 빈 칸을 후보로\n"
                "    return True if not ref_text else _orig_cites(ref_text, articles, *a, **k)",
            )
        ],
        tmp_path,
    )


def test_neg_pb45_cap_exceeded(tmp_path):
    neg(
        check_duty,
        tmp_path,
        [
            (
                "study.py",
                "return cand[: params.duty_precedent_max]",
                "return cand[: params.duty_precedent_max + 2]",
            )
        ],
        tmp_path,
    )


def test_neg_pb45_wrong_hash_order(tmp_path):
    neg(
        check_duty,
        tmp_path,
        [
            (
                "study.py",
                'key=lambda d: (sha(f"duty:{params.seed}:{d.unit_value}")',
                'key=lambda d: (sha(f"duty:{params.seed + 1}:{d.unit_value}")',
            )
        ],
        tmp_path,
    )


def test_pb45_duty_needs_the_source_field_not_the_body(tmp_path):
    """참조조문 칸이 비면(하급심 78%) 본문에 조문이 있어도 후보가 아니다 — 계약은 「원천 참조조문 필드」만 읽는다(17.3)."""
    specs = [
        {
            "no": 730001,
            "case": "2019도730001",
            "date": 20200301,
            "refs": None,
            "body": "형사소송법 제200조의3 적용.",
        },
        {
            "no": 730002,
            "case": "2019도730002",
            "date": 20200301,
            "refs": "",
            "body": "도로교통법 제44조 적용.",
        },
    ]
    out = prec_world(tmp_path, specs)
    dom = write_qa(out, "dq", [qrec("dq", "1")])
    rc, _st, log = run_ids(
        out,
        base_params(
            text=[P.ref(out, "ingest", "precedent-text")],
            qa_domain=[dom],
            duty_precedent_articles=DUTY_ARTICLES,
            duty_precedent_max=5,
        ),
        tmp_path / "run_blank",
    )
    assert rc == 0, log[-600:]
    d = latest(out, "id-registry-study-v0")
    assert not [u for u in units_of(d).values() if u["reason"] == "duty_precedent"]
    assert registry_of(d)["counts"]["duty_precedent"] == 0


# ═════════════════ PB-40 · PB-44 — 옛 배선 판 품음 · follows_doc ═════════════════
def _text_refs(out: Path) -> list[dict]:
    return [P.ref(out, "ingest", f"{s}-text") for s in ("law", "precedent", "admrul")]


def _precedent_docs(out: Path) -> dict[str, dict]:
    d = Path(out) / P.ref(out, "ingest", "precedent-text")["path"][len("<output>/") :]
    return {r["id"]: r for r in shard_rows(d / "documents")}


def make_follow_world(tmp: Path, fresh: Path, *, src: Path | None):
    """vslice 상류 + 배선 판 + 옛 판 단위를 가리키는 QA 원천 하나(fq). 반환 = (out, wiring_dir, 문항 id 표)."""
    out = fresh
    rc, _st, log = run_ids(
        out,
        P.ids_params(out),
        tmp / "run_wiring",
        name="id-registry-v0",
        src=src,
    )
    assert rc == 0, log[-600:]
    wd = latest(out, "id-registry-v0")
    wu = units_of(wd)
    assert registry_of(wd)["purpose"] == "wiring"
    held = sorted(
        u["doc_id"] for u in wu.values() if u["reason"] == "time_split" and u["kind"] == "doc"
    )
    assert len(held) >= 2, held
    a, b = held[0], held[1]
    assert wu[f"doc:{a}"]["group_id"] != wu[f"doc:{b}"]["group_id"]
    docs = _precedent_docs(out)
    free = sorted(i for i in docs if f"doc:{i}" not in wu)
    assert free, "옛 판 단위가 아닌 판례가 없다"
    bsrc = docs[b]["metadata"]["src"]
    text_cid = P.ref(out, "ingest", "precedent-text")["content_id"]
    rows = [
        qrec("fq", "f1", doc_id=a, group="fq:G1"),
        qrec("fq", "f2", doc_id=b, group="fq:G1"),  # 같은 묶음 → 옛 묶음 둘이 합쳐짐
        qrec(
            "fq", "f3", case=bsrc["사건번호"], court=bsrc["법원명"], group="fq:own"
        ),  # 사건 열쇠로 가리킴
        qrec("fq", "f4", doc_id=free[0], group="fq:decoy"),  # 보존되지 않은 문서를 가리킴
        qrec("fq", "f5", group="fq:plain"),  # 무관
    ]
    fq = write_qa(out, "fq", rows, text_cids=(text_cid,))
    return out, wd, {"a": a, "b": b, "free": free[0], "fq": fq}


def check_follows_and_contains(tmp: Path, fresh: Path, *, src: Path | None = None) -> None:
    out, wd, w = make_follow_world(tmp, fresh, src=src)
    wu = units_of(wd)
    params = base_params(
        text=_text_refs(out),
        qa_domain=[w["fq"]],
        registry_prior=P.ref(out, "pbench", "id-registry-v0"),
    )
    rc, st, log = run_ids(out, params, tmp / "run_study", src=src)
    assert rc == 0, (log[-700:], json.dumps((st or {}).get("failures"), ensure_ascii=False)[:600])
    d = latest(out, "id-registry-study-v0")
    reg, nu = registry_of(d), units_of(d)
    assert (reg["purpose"], reg["rules_version"]) == ("study", 2)
    assert registry_of(wd)["rules_version"] == 1
    # PB-40: 옛 단위마다 같은 id·사유·정책
    for uid, u in wu.items():
        assert uid in nu, f"옛 배선 판의 단위가 새 판에 없다: {uid}"
        assert (nu[uid]["reason"], nu[uid]["train_policy"]) == (u["reason"], u["train_policy"]), (
            f"옛 단위의 사유·정책이 바뀜: {uid} {u['reason']}/{u['train_policy']} -> "
            f"{nu[uid]['reason']}/{nu[uid]['train_policy']}"
        )
    # 묶음: 옛 두 묶음이 QA 간선으로 하나가 됨(보존 쪽이라 실패 아님) — 합쳐진 수 = 옛 묶음 수 − 새 묶음 수(옛 단위 기준)
    old_g = {u["group_id"] for u in wu.values()}
    new_g = {nu[uid]["group_id"] for uid in wu}
    merged = len(old_g) - len(new_g)
    assert merged == 1, f"합쳐진 묶음 수 기대 1: {merged}"
    assert measures_of(d)["pbench.prior_groups_merged"] == merged, (
        f"measure pbench.prior_groups_merged = {measures_of(d)['pbench.prior_groups_merged']!r}, 기대 {merged}"
    )
    # PB-44: 시점 분리 판례를 가리키는 QA(doc_ref·사건 열쇠) = 그 묶음에, 사유 follows_doc, 정책은 문서의 정책
    for item, doc in (("f1", w["a"]), ("f2", w["b"]), ("f3", w["b"])):
        r = nu.get(f"record:qa:fq:{item}")
        assert r is not None, f"시점 분리 판례를 가리키는 QA {item} 가 단위가 아니다"
        assert r["reason"] == "follows_doc", (item, r["reason"])
        assert r["group_id"] == nu[f"doc:{doc}"]["group_id"], f"{item} 가 가리킨 문서의 묶음에 없다"
        assert r["train_policy"] == nu[f"doc:{doc}"]["train_policy"] == "exclude_doc", item
    assert nu["record:qa:fq:f1"]["group_id"] == nu["record:qa:fq:f2"]["group_id"]
    assert "record:qa:fq:f4" not in nu, "보존되지 않은 문서를 가리키는 QA 가 단위가 됨"
    assert "record:qa:fq:f5" not in nu, "무관한 QA 가 단위가 됨"
    assert sum(1 for u in nu.values() if u["reason"] == "follows_doc") == 3


def test_pb40_pb44_contains_prior_and_follows_doc(tmp_path, fresh):
    check_follows_and_contains(tmp_path, fresh)


def test_neg_pb44_follow_edges_not_applied(tmp_path, fresh):
    neg(
        check_follows_and_contains,
        tmp_path,
        [("study.py", "            uf.union(t, node)", "            pass")],
        tmp_path,
        fresh,
    )


@pytest.mark.parametrize(
    "old, new",
    [
        ("                points_at[node].add(doc_idx[r.doc_id])", "                pass"),
        (
            "                points_at[node].update(by_case.get((r.case_court, n), ()))",
            "                pass",
        ),
    ],
    ids=["doc_ref_edge_off", "case_key_edge_off"],
)
def test_neg_pb44_single_edge_kind_not_applied(tmp_path, fresh, old, new):
    neg(check_follows_and_contains, tmp_path, [("study.py", old, new)], tmp_path, fresh)


def test_neg_pb44_follower_labelled_group_closure(tmp_path, fresh):
    neg(
        check_follows_and_contains,
        tmp_path,
        [
            (
                "study.py",
                "                    reason = REASON_FOLLOWS",
                '                    reason = "group_closure"',
            )
        ],
        tmp_path,
        fresh,
    )


# ── PB-40 음성: 옛 판 배정 누락·쪽 바뀜 ──
def _prior_diff(wu: dict, nu: dict) -> list[str]:
    """독립 계산: 옛 단위가 새 판에 같은 id·사유·정책으로 있는가."""
    bad = []
    for uid, u in wu.items():
        n = nu.get(uid)
        if n is None:
            bad.append(f"{uid}: 없음")
        elif (n["reason"], n["train_policy"]) != (u["reason"], u["train_policy"]):
            bad.append(
                f"{uid}: {u['reason']}/{u['train_policy']} -> {n['reason']}/{n['train_policy']}"
            )
    return bad


def check_prior_independent(tmp: Path, fresh: Path, *, src: Path | None = None) -> None:
    """contains 없이 새 판만 돌려 이 파일의 독립 비교가 누락·바뀜을 잡는지(품음 판정이 구현의 postcheck 에만 기대지 않음)."""
    out, wd, w = make_follow_world(tmp, fresh, src=None)  # 배선 판은 항상 정상 소스
    try:
        rc, _st, log = run_ids(
            out, base_params(text=_text_refs(out), qa_domain=[w["fq"]]), tmp / "run_s", src=src
        )
    except (
        PilotFailedError
    ) as e:  # 변이가 표본 단계에서 이미 도구 자신의 검사(postcheck)에 걸림 — 그것도 잡힌 것
        raise AssertionError(f"표본 실행이 이미 거부됨(도구 검사): {e}") from e
    assert rc == 0, log[-500:]
    bad = _prior_diff(units_of(wd), units_of(latest(out, "id-registry-study-v0")))
    assert not bad, "옛 판 품음 어긋남: " + "; ".join(bad)


def test_pb40_independent_prior_comparison_clean(tmp_path, fresh):
    check_prior_independent(tmp_path, fresh)


def test_neg_pb40_prior_unit_dropped(tmp_path, fresh):
    neg(
        check_prior_independent,
        tmp_path,
        [
            (
                "study.py",
                '    for u in old:\n        if u["unit_id"] in regroup_of:',
                '    for u in old[1:]:\n        if u["unit_id"] in regroup_of:',
            )
        ],
        tmp_path,
        fresh,
    )


def test_neg_pb40_prior_unit_side_flipped(tmp_path, fresh):
    neg(
        check_prior_independent,
        tmp_path,
        [
            (
                "study.py",
                "        final.append(u)",
                '        final.append({**u, "train_policy": "exclude_item" if u["train_policy"] == "exclude_doc" else "exclude_doc"})',
            )
        ],
        tmp_path,
        fresh,
    )


def _failures(st: dict | None) -> list[dict]:
    return list((st or {}).get("failures") or [])


@pytest.mark.parametrize(
    "edits",
    [
        [
            (
                "study.py",
                '    for u in old:\n        if u["unit_id"] in regroup_of:',
                '    for u in old[1:]:\n        if u["unit_id"] in regroup_of:',
            )
        ],
        [
            (
                "study.py",
                "        final.append(u)",
                '        final.append({**u, "reason": "follows_doc"})',
            )
        ],
    ],
    ids=["missing", "reason_changed"],
)
def test_pb40_contains_prior_postcheck_fails_and_leaves_no_manifest(tmp_path, fresh, edits):
    """배정 누락·사유 바뀜이 있는 소스로 contains 를 주고 돌리면 postcheck pbench.contains_prior 로 실패, manifest 없음."""
    out, _wd, w = make_follow_world(tmp_path, fresh, src=None)
    src = mutated_src(tmp_path, edits)
    params = base_params(
        text=_text_refs(out),
        qa_domain=[w["fq"]],
        registry_prior=P.ref(out, "pbench", "id-registry-v0"),
    )
    rc, st, log = run_ids(out, params, tmp_path / "run_bad", src=src)
    assert rc != 0, "옛 판을 빠뜨렸는데 통과함"
    assert any(f.get("item") == "pbench.contains_prior" for f in _failures(st)), (
        _failures(st),
        log[-400:],
    )
    assert not artifact_dirs(out, "pbench", "id-registry-study-v0", full_only=True), (
        "실패한 실행이 산출물(manifest)을 남김"
    )
    print("\n[PB-40 postcheck 실패]", [f.get("item") for f in _failures(st)])


def test_pb40_dropping_a_text_input_fails_contains_prior(tmp_path, fresh):
    """text 입력에서 판례를 빼면 옛 판의 시점 분리 판례 단위가 새 판에서 사라져 실패, 실패 목록에 빠진 id 가 모아 나옴."""
    out, wd, w = make_follow_world(tmp_path, fresh, src=None)
    law_adm = [P.ref(out, "ingest", "law-text"), P.ref(out, "ingest", "admrul-text")]
    params = base_params(
        text=law_adm, qa_domain=[w["fq"]], registry_prior=P.ref(out, "pbench", "id-registry-v0")
    )
    rc, st, log = run_ids(out, params, tmp_path / "run_drop")
    assert rc != 0, log[-300:]
    blob = json.dumps(_failures(st), ensure_ascii=False)
    assert "pbench.contains_prior" in blob
    missing = [
        uid for uid, u in units_of(wd).items() if u["kind"] == "doc" and u["source"] == "precedent"
    ]
    assert missing and all(uid.split(":", 1)[1] in blob for uid in missing), (
        "빠진 단위가 모두 보고되지 않음"
    )
    assert not artifact_dirs(out, "pbench", "id-registry-study-v0", full_only=True)


# ═════════════════ PB-41 — 평가 전용 원천은 qa_domain 이 아님 ═════════════════
def check_eval_only_refused(tmp: Path, *, src: Path | None = None) -> None:
    out = tmp / "o_ev" / "output"
    out.mkdir(parents=True)
    ok = write_qa(out, "okq", [qrec("okq", "1"), qrec("okq", "2")], rights=RIGHTS)
    ev1 = write_qa(out, "ev1", [qrec("ev1", "1")], rights=EVAL_ONLY)
    ev2 = write_qa(out, "ev2", [qrec("ev2", "1")], rights=EVAL_ONLY)
    # 대조: 학습 허용 원천만 → 통과
    rc, _st, log = run_ids(
        out, base_params(qa_domain=[ok]), tmp / "run_ok", name="id-registry-ev-ok", src=src
    )
    assert rc == 0, "학습 허용 원천이 거부됨: " + log[-400:]
    # 평가 전용 둘 + 정상 하나 → 거부, 평가 전용 둘 모두 한 번에 보고
    rc, st, log = run_ids(
        out,
        base_params(qa_domain=[ok, ev1, ev2]),
        tmp / "run_bad",
        name="id-registry-ev-bad",
        src=src,
        approve=False,  # 이 시험은 승인 앞의 거부 사유를 본다(표본도 같은 이유로 거부됨)
    )
    assert rc != 0, "평가 전용 원천이 qa_domain 으로 통과됨"
    fs = [f for f in _failures(st) if f.get("item") == "inputs.qa_domain_not_eval_only"]
    assert len(fs) == 2, f"평가 전용 입력 둘이 모아서 보고되지 않음: {_failures(st)}"
    assert {f.get("error") for f in fs} == {"input_invalid"}, fs
    assert not artifact_dirs(out, "pbench", "id-registry-ev-bad", full_only=True), (
        "거부된 실행이 산출물을 남김"
    )


def test_pb41_eval_only_source_refused_as_qa_domain(tmp_path):
    check_eval_only_refused(tmp_path)


def test_neg_pb41_rights_check_disabled(tmp_path):
    neg(
        check_eval_only_refused,
        tmp_path,
        [
            (
                "checks.py",
                'if rt["train"] == "deny" and rt["evaluate"] != "deny":',
                'if rt["train"] == "never-deny":',
            )
        ],
        tmp_path,
    )


def test_pb41_qa_and_qa_domain_not_together(tmp_path):
    """평가 목록의 qa 입력과 도메인 qa_domain 을 한 run 에서 함께 받지 않는다(17.2 「이 run 은 받지 않음」)."""
    out = tmp_path / "o_both" / "output"
    out.mkdir(parents=True)
    a = write_qa(out, "okq", [qrec("okq", "1")])
    e = write_qa(out, "evq", [qrec("evq", "1")], rights=EVAL_ONLY)
    rc, _st, log = run_ids(
        out,
        base_params(qa=[e], qa_domain=[a], final_heldout_sources=[]),
        tmp_path / "r",
        name="id-registry-both",
        approve=False,
    )
    assert rc != 0, log[-300:]


# ═════════════════ 17.2 — 평가 목록과 원천이 겹치지 않음(postcheck pbench.sources_disjoint_from) ═════════════════
def check_disjoint_from_eval(tmp: Path, *, src: Path | None = None) -> None:
    out = tmp / "o_dj" / "output"
    out.mkdir(parents=True)
    ev = write_qa(out, "evq", [qrec("evq", "1")], rights=EVAL_ONLY)
    rc, _st, log = run_ids(
        out,
        {"regroup_keys": ALL_KEYS, "final_heldout_sources": [], "qa": [ev]},
        tmp / "run_eval",
        name="id-registry-eval-v0",
    )
    assert rc == 0, log[-500:]
    evref = P.ref(out, "pbench", "id-registry-eval-v0")
    okq = write_qa(out, "okq", [qrec("okq", "1")])
    rc, _st, log = run_ids(
        out,
        base_params(qa_domain=[okq], registry_eval=evref),
        tmp / "run_dj_ok",
        name="id-registry-dj-ok",
        src=src,
    )
    assert rc == 0, "겹치지 않는데 거부됨: " + log[-400:]
    twin = write_qa(
        out, "evq", [qrec("evq", "2")], name="evq-qa-open"
    )  # 같은 원천 이름, 학습 허용 권리
    rc, st, log = run_ids(
        out,
        # 표본 실행으로 본다 — 겹치는 입력은 표본도 거부되어 승인용 표본이 없으니 전체 실행은 승인 단계에서 먼저 막힘(postcheck 는 표본에도 돈다)
        base_params(qa_domain=[twin], registry_eval=evref, limit=PILOT_LIMIT),
        tmp / "run_dj_bad",
        name="id-registry-dj-bad",
        src=src,
    )
    assert rc != 0, "평가 목록과 같은 원천이 겹쳤는데 통과함"
    assert any(f.get("item") == "pbench.sources_disjoint_from" for f in _failures(st)), (
        _failures(st),
        log[-300:],
    )
    assert not artifact_dirs(out, "pbench", "id-registry-dj-bad")


def test_pb41_study_sources_disjoint_from_eval_list(tmp_path):
    check_disjoint_from_eval(tmp_path)


def test_neg_pb41_overlap_check_disabled(tmp_path):
    neg(
        check_disjoint_from_eval,
        tmp_path,
        [("checks.py", "        if mine & other:", "        if False:")],
        tmp_path,
    )


# ═════════════════ PB-48 — 기록 글이 산출·로그에 없음 ═════════════════
SENTINELS = ("가상기출문항센티널", "가상보기하나", "가상보기둘", "가상본문센티널")


def _blob(paths: list[Path]) -> bytes:
    out = b""
    for root in paths:
        for f in [root] if root.is_file() else sorted(x for x in root.rglob("*") if x.is_file()):
            raw = f.read_bytes()
            out += raw
            if f.suffix == ".zst":
                with contextlib.suppress(zstandard.ZstdError):
                    out += zstandard.ZstdDecompressor().stream_reader(raw).read()
    return out


def check_no_record_text(tmp: Path, *, src: Path | None = None) -> None:
    specs = [
        {
            "no": 750000 + i,
            "case": f"2019도75{i:04d}",
            "date": 20200301,
            "refs": "형사소송법 제200조의3",
            "body": "가상본문센티널 이유.",
        }
        for i in range(6)
    ]
    out = prec_world(tmp, specs)
    rows = [qrec("tq", f"{i:03d}", case=f"2024도{8000 + i // 2}") for i in range(10)]
    dom = write_qa(out, "tq", rows)
    nm = "id-registry-study-v0"
    run_dir = tmp / "run_text"
    rc, st, log = run_ids(
        out,
        base_params(
            text=[P.ref(out, "ingest", "precedent-text")],
            qa_domain=[dom],
            qa_reserve={"tq": {"target_items": 4}},
            duty_precedent_articles=DUTY_ARTICLES,
            duty_precedent_max=3,
        ),
        run_dir,
        name=nm,
        src=src,
    )
    assert rc == 0, log[-600:]
    d = latest(out, nm)
    scanned = _blob([d, run_dir]) + log.encode() + json.dumps(st or {}, ensure_ascii=False).encode()
    for s in SENTINELS:
        assert s.encode() not in scanned, f"산출·로그에 기록 글이 들어감: {s!r}"
    assert len(scanned) > 500
    # 실패 경로: 모양이 틀린 문항(정답 글이 보기와 다름)이 있어도 실패 문구에 문항 글을 싣지 않음
    bad = qrec("bq", "1", question="가상기출문항센티널 깨진 문항?")
    bad["answer"]["text"] = "가상보기하나와다른답"
    badref = write_qa(out, "bq", [bad])
    rc, st, log = run_ids(
        out, base_params(qa_domain=[badref]), tmp / "run_failpath", name="id-registry-fail", src=src
    )
    fail_blob = (
        log
        + json.dumps(st or {}, ensure_ascii=False)
        + _blob([tmp / "run_failpath"]).decode("utf-8", "ignore")
    )
    for s in ("가상기출문항센티널", "가상보기하나와다른답"):
        assert s not in fail_blob, f"실패 문구·로그에 문항 글이 들어감: {s!r}"


def test_pb48_no_record_text_in_outputs_or_logs(tmp_path):
    check_no_record_text(tmp_path)


def test_neg_pb48_record_text_printed_to_log(tmp_path):
    neg(
        check_no_record_text,
        tmp_path,
        [
            (
                "study.py",
                '    meta = rec.get("metadata") or {}\n    src = meta.get("src") or {}\n    dr = ',
                '    meta = rec.get("metadata") or {}\n    print((rec.get("prompt") or {}).get("question"), file=__import__("sys").stderr)\n    src = meta.get("src") or {}\n    dr = ',
            )
        ],
        tmp_path,
    )


# ═════════════════ PB-49 — 표본 보존 바닥 ═════════════════
def _last_in_sample_order(base: int, k: int) -> list[int]:
    """표본 해시 순(sha256("sample:"+판례일련번호), 공통 §A3)에서 **맨 뒤** k 개 번호 — 표본의 앞 N 이 우연히 이 번호들이 되지 않게(바닥이 일을 해야 들어옴)."""
    return sorted(range(base, base + 400), key=lambda n: sha("sample:" + str(n)))[-k:]


def sample_world(tmp: Path) -> tuple[Path, dict]:
    specs = [
        {"no": n, "case": f"2019도{n}", "date": 20250901 + i, "refs": "가상법 제1조"}
        for i, n in enumerate(_last_in_sample_order(760000, 6))
    ]
    specs += [
        {"no": n, "case": f"2019도{n}", "date": 20200301, "refs": "형사소송법 제200조의3"}
        for n in _last_in_sample_order(761000, 8)
    ]
    specs += [
        {"no": 762000 + i, "case": f"2019도762{i:03d}", "date": 20200301, "refs": "가상법 제2조"}
        for i in range(24)
    ]
    out = mk_out(tmp, "o_sample", specs)
    refs = []
    for s, kind in (("cq", "case"), ("dq", "doc"), ("tb", "case")):
        ref, _ = build_units_world(out, kind, s, n=20)
        refs.append(ref)
    return out, {
        "text": [P.ref(out, "ingest", "precedent-text")],
        "qa_domain": refs,
        "qa_reserve": {"cq": {"target_items": 6}, "dq": {"target_items": 6}},
        "eval_use_sources": ["tb"],
        "duty_precedent_articles": DUTY_ARTICLES,
        "duty_precedent_max": 4,
    }


def check_sample_floor(
    tmp: Path, *, src: Path | None = None, limits: tuple[int, ...] = (1, 2, 3, 4)
) -> None:
    out, kw = sample_world(tmp)
    rc, _st, log = run_ids(
        out, base_params(**kw), tmp / "run_full", name="id-registry-sfull", src=src
    )
    assert rc == 0, log[-600:]
    full = Counter(u["reason"] for u in units_of(latest(out, "id-registry-sfull")).values())
    must = {"time_split", "duty_precedent", "case_reserve", "doc_reserve", "eval_use"}
    assert must <= set(full), f"전체 실행에 사유가 빠짐(시험 입력 문제): {dict(full)}"
    for (
        limit
    ) in limits:  # 해시 순 앞 N 이 우연히 직무·시점 분리 문서일 수 있으므로 N 을 달리해 본다
        nm = f"id-registry-ssmp{limit}"
        rc, _st, log = run_ids(
            out, base_params(limit=limit, **kw), tmp / f"run_sample{limit}", name=nm, src=src
        )
        assert rc == 0, log[-600:]
        smp = Counter(u["reason"] for u in units_of(latest(out, nm)).values())
        lost = must - set(smp)
        assert not lost, (
            f"표본(limit={limit})에서 보존 바닥이 빠졌다: {sorted(lost)} (표본 {dict(smp)})"
        )
        assert sum(smp.values()) < sum(full.values()), "표본이 전체만큼 크다 — limit 이 먹지 않음"


def test_pb49_sample_keeps_floor_for_every_rule(tmp_path):
    check_sample_floor(tmp_path)


def test_neg_pb49_duty_floor_removed(tmp_path):
    neg(
        check_sample_floor,
        tmp_path,
        [
            (
                "units.py",
                'for rule in ("time_split", "item_sample", "police", "duty"):',
                'for rule in ("time_split", "item_sample", "police"):',
            )
        ],
        tmp_path,
    )


def test_neg_pb49_time_split_floor_removed(tmp_path):
    neg(
        check_sample_floor,
        tmp_path,
        [
            (
                "units.py",
                'for rule in ("time_split", "item_sample", "police", "duty"):',
                'for rule in ("item_sample", "police", "duty"):',
            )
        ],
        tmp_path,
    )


# ═════════════════ PB-47 — 호환(판 3 → 4): 상태·바이트 ═════════════════
def _git_archive(dst: Path, rev: str) -> Path | None:
    dst.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(
        f"git -C {REPO} archive {rev} tools/pbench/src tools/pbench/tool.toml | tar -x -C {dst}",
        shell=True,
        capture_output=True,
        text=True,
        check=False,
    )
    return dst if p.returncode == 0 and (dst / "tools/pbench/src/pmodel_pbench").is_dir() else None


def _baseline_rev() -> str:
    """study.py 가 처음 커밋에 들어가기 직전(판 3)이 기준. 아직 안 들어갔으면 HEAD."""
    p = subprocess.run(
        [
            "git",
            "-C",
            str(REPO),
            "log",
            "--diff-filter=A",
            "--format=%H",
            "-n",
            "1",
            "--",
            "tools/pbench/src/pmodel_pbench/study.py",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    h = p.stdout.strip()
    return f"{h}^" if h else "HEAD"


def _tool_toml(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def test_pb47_compat_declaration_and_spine_state(tmp_path):
    from pmodel_core import runner, spec

    t = _tool_toml(REPO / "tools/pbench/tool.toml")
    cf, cv = t["compat"]["compatible_from"], t["tool"]["contract_version"]
    assert t["compat"] == {
        "compatible_from": 3,
        "commands": ["ids", "holdout", "holdout_dev"],
    }, "계약 17.6·20.12: compatible_from = 3, 판 6 부터 기존 세 명령만 호환 목록(D2-0422)"
    assert cv == 6, f"계약 판 6 인데 contract_version={cv}"
    base = _git_archive(tmp_path / "base", _baseline_rev())
    if base is None:
        pytest.skip("기준 커밋의 pbench 를 꺼내지 못함")
    bt = _tool_toml(base / "tools/pbench/tool.toml")
    assert cf >= bt["tool"]["contract_version"], (
        f"compatible_from={cf} 은 바이트 증거(기준 판 {bt['tool']['contract_version']})보다 낮을 수 없다"
    )
    decl = spec.load_tool(REPO / "tools/pbench/tool.toml")
    assert decl.compatible_from == 3
    comp = {
        "params_hash": "sha256:abc",
        "inputs": ["x"],
        "rights": {"train": "allow"},
        "command": "ids",
    }
    why = runner._compat_why(
        decl, {**comp, "contract_version": 3}, {**comp, "contract_version": cv}
    )
    assert why and why.startswith("끝남(호환"), why
    assert (
        runner._compat_why(decl, {**comp, "contract_version": 2}, {**comp, "contract_version": cv})
        is None
    ), "판 2 산출물이 호환으로 판정됨(증거 없음)"
    assert (
        runner._compat_why(
            decl,
            {**comp, "contract_version": 3},
            {**comp, "params_hash": "sha256:other", "contract_version": cv},
        )
        is None
    ), "params 가 다른데 호환으로 판정됨"


def _out_bytes(d: Path) -> dict:
    return {
        str(f.relative_to(d)): f.read_bytes()
        for f in sorted((d / "units").rglob("*"))
        if f.is_file()
    }


def check_compat_bytes(tmp: Path, fresh: Path, *, src: Path | None = None) -> dict:
    """text 만인 배선 run 과 qa 만인 평가 run 의 산출 단위·registry.json 바이트가 기준(판 3) 소스와 같고,
    예전 measure 값은 그대로(새 measure 이름만 늘 수 있음), params 해시도 같다."""
    base = _git_archive(tmp / "base", _baseline_rev())
    if base is None:
        pytest.skip("기준 커밋의 pbench 를 꺼내지 못함")
    base_src = base / "tools/pbench/src"
    sys.path.insert(0, str(REPO / "tools/ingest/tests"))
    from test_pbench_v3_te import ALL_KEYS as K3  # noqa: F401
    from test_pbench_v3_te import World, lrow

    outs = {}
    w = World(tmp)
    w.ingest("bench_kbl", {"a.json": ("json", [lrow(f"가상 질문 {i}?") for i in range(1, 5)])})
    w.ingest("bench_kcl", {"m.json": ("json", [lrow(f"가상 질문 둘 {i}?") for i in range(1, 4)])})
    for tag, pp in (("base", base_src), ("new", src)):
        o1 = tmp / f"w_{tag}" / "output"
        shutil.copytree(fresh, o1)
        rc, _st, log = run_ids(
            o1, P.ids_params(o1), tmp / f"rw_{tag}", name="id-registry-v0", src=pp
        )
        assert rc == 0, (tag, log[-500:])
        o2 = tmp / f"e_{tag}" / "output"
        shutil.copytree(w.out, o2)
        qas = [P.ref(o2, "ingest", n) for n in ("bench-kbl-qa", "bench-kcl-qa")]
        rc, _st, log = run_ids(
            o2,
            {"regroup_keys": ALL_KEYS, "final_heldout_sources": [], "qa": qas},
            tmp / f"re_{tag}",
            name="id-registry-eval-v0",
            src=pp,
        )
        assert rc == 0, (tag, log[-500:])
        for kind, o, nm in (("wiring", o1, "id-registry-v0"), ("eval", o2, "id-registry-eval-v0")):
            d = latest(o, nm)
            outs[(kind, tag)] = (
                _out_bytes(d),
                (d / "registry.json").read_bytes(),
                json.loads((d / "manifest.json").read_text(encoding="utf-8"))["params_hash"],
                measures_of(d),
            )
    for kind in ("wiring", "eval"):
        b, n = outs[(kind, "base")], outs[(kind, "new")]
        assert b[0] and b[0] == n[0], f"{kind}: 단위 샤드 바이트가 판 3 과 다르다"
        assert b[1] == n[1], f"{kind}: registry.json 바이트가 판 3 과 다르다"
        assert b[2] == n[2], (
            f"{kind}: params 해시가 판 3 과 다르다(새 키는 기본이면 해시에서 빠져야 함)"
        )
        for k, v in b[3].items():
            if k in ("pbench.peak_rss_mb", "pbench.wall_seconds"):  # 시간·메모리는 실행마다 다름
                continue
            assert n[3].get(k) == v, f"{kind}: 예전 measure {k} 값이 바뀜: {v!r} -> {n[3].get(k)!r}"
        added = set(n[3]) - set(b[3])
        assert added <= {"pbench.prior_groups_merged"} | V6_NEW_MEASURES, (
            f"{kind}: 계약 밖 새 measure: {sorted(added)}"
        )
    return outs


def test_pb47_existing_runs_byte_identical_to_version_3(tmp_path, fresh):
    check_compat_bytes(tmp_path, fresh)


def test_neg_pb47_wiring_output_changed(tmp_path, fresh):
    neg(
        check_compat_bytes,
        tmp_path,
        [
            (
                "units.py",
                '"rules_version": S.RULES_VERSION if has_dom else RULES_VERSION,',
                '"rules_version": S.RULES_VERSION,',
            )
        ],
        tmp_path,
        fresh,
    )


# ═══════════════════════════════════════════════════════════════════════════
# 판 4 계약 확정(§17.11, D2-0306~0308) — PB-50 ~ PB-54
# ═══════════════════════════════════════════════════════════════════════════
def _field(rec: dict, key: str):
    """count_where·count_except 키 꼴(계약 §17.11 ①): subset = metadata.subset, src.<필드> = metadata.src.<필드>. 없으면 None(= 어느 값에도 안 맞음)."""
    m = rec["metadata"]
    if key == "subset":
        return m.get("subset")
    assert key.startswith("src."), key
    return (m.get("src") or {}).get(key[4:])


def counted(rec: dict, where: dict | None, exc: dict | None) -> bool:
    """독립 셈(계약 문안): 제외 표시 없음 ∧ where 의 키마다 값이 목록에 있음 ∧ except 의 어느 키에도 맞지 않음. 키가 없으면 「맞지 않음」."""
    if rec["triage"]["exclude_reason"]:
        return False
    if any(_field(rec, k) not in vs for k, vs in (where or {}).items()):
        return False
    return not any(_field(rec, k) in vs for k, vs in (exc or {}).items())


def crec(
    source: str,
    item: str,
    *,
    case: str | None = None,
    court: str = "대법원",
    doc_id: str | None = None,
    group: str,
    subset: str = "issue_qa",
    src: dict | None = None,
    excluded: bool = False,
    fields: tuple[str, str] = ("courtNm", "caseNo"),
) -> dict:
    """셈 시험용 문항: qrec + metadata.subset·metadata.src 추가 칸·제외 표시·사건 열쇠 칸 이름(형사법 = courtName·caseNum)."""
    r = qrec(source, item, case=case, court=court, doc_id=doc_id, group=group)
    if case is not None and fields != ("courtNm", "caseNo"):
        s = r["metadata"]["src"]
        s.pop("caseNo")
        s.pop("courtNm")
        s[fields[0]], s[fields[1]] = court, case
    r["metadata"]["subset"] = subset
    r["metadata"]["src"].update(src or {})
    if excluded:
        r["triage"]["exclude_reason"] = "answer_missing"
        r["triage"]["flags"] = ["answer_missing"]
    return r


def verify_reserve(
    nu: dict[str, dict],
    members: dict[str, list[str]],
    recs: dict[str, dict],
    source: str,
    *,
    target: int,
    where: dict | None,
    exc: dict | None,
    reasons: tuple[str, ...] = ("case_reserve", "doc_reserve"),
    all_positive: bool = False,
) -> tuple[int, int]:
    """계약 §17.11 ① 의 고르기 규칙을 단위 장부(nu)에 대고 독립 검증. 반환 = (보존된 셈 대상 수, 전체 셈 대상 수)."""
    got = reserve_ids(nu, source, *reasons)
    cnt = {k: sum(counted(recs[i], where, exc) for i in ids) for k, ids in members.items()}
    picked = []
    for k, ids in members.items():
        flags = {i in got for i in ids}
        assert len(flags) == 1, (
            f"같은 단위의 기록이 갈라졌다(셈 밖 기록은 자기 단위를 따라야 함): {k}"
        )
        if True in flags:
            picked.append(k)
    assert got == {i for k in picked for i in members[k]}, "단위 밖 기록이 보존됨"
    assert picked, "아무 단위도 보존되지 않았다"
    zero = [k for k in picked if cnt[k] < 1]
    assert not zero, f"셈 대상이 없는 단위를 열었다: {zero[:3]}"
    assert all(
        u["train_policy"] == "exclude_item" and u["reason"] in reasons
        for u in nu.values()
        if u["kind"] == "record" and u["source"] == source
    )
    total = sum(cnt[k] for k in picked)
    if all_positive:
        assert set(picked) == {k for k, c in cnt.items() if c >= 1}, (
            "목표가 넉넉한데 셈이 1 이상인 단위가 다 열리지 않았다"
        )
    else:
        assert total >= target, f"셈 대상 합이 목표 {target} 에 못 닿음: {total}"
        assert any(total - cnt[k] < target for k in picked), (
            f"목표 {target} 에서 멈추지 않았다(어느 단위를 빼도 {target} 이상): {total}"
        )
    return total, sum(cnt.values())


# ═════════════════ PB-50 — 셈 조건(count_where·count_except) ═════════════════
C_WHERE = {
    "subset": ["issue_qa"],
    "src.docKind": ["판결"],
}  # docKind 칸은 일부 기록에만 있음(없으면 「맞지 않음」)
D_WHERE = {"subset": ["issue_qa"]}
JD = {"docKind": "판결"}
C_EXC = {"src.courtNm": ["국민권익위원회"], "src.flag": ["skip"]}
COUNT_TARGETS = {"c1": 14, "d1": 7, "r1": 4}


def count_world(tmp: Path):
    """사건 단위(c1)·문서 단위(d1)·기록 단위(r1) 원천 셋. 반환 = (출력 루트, qa 참조 셋, 원천별 (members, recs))."""
    out = mk_out(tmp, "o_cnt")
    world: dict[str, tuple[dict, dict]] = {}

    def reg(src, rows, key_of):
        members: dict[str, list[str]] = {}
        for r in rows:
            members.setdefault(key_of(r), []).append(r["id"])
        world[src] = (members, {r["id"]: r for r in rows})

    # c1: 사건 24 — 문항 모양 6 가지(사건번호 = 단위 열쇠)
    rows = []
    for i in range(24):
        ck, g, kind = f"2024도{5000 + i}", f"c1:case{i}", i % 6
        court = "국민권익위원회" if kind == 4 else "대법원"

        def one(j, i=i, ck=ck, court=court, g=g, **kw):
            return crec("c1", f"{i:03d}-{j}", case=ck, court=court, group=g, **kw)

        if kind == 0:  # 셈 2 + 셈 밖(요약) 3
            rows += [one(0, src=JD), one(1, src=JD)] + [
                one(j, subset="prec_sum") for j in (2, 3, 4)
            ]
        elif kind == 1:  # docKind 가 없는 기록(셈 밖) 1 + 셈 1 + 요약 3
            rows += [one(0, src=JD), one(1)] + [one(j, subset="prec_sum") for j in (2, 3, 4)]
        elif kind == 2:  # 셈 1 + except(flag) 1 + 요약 1
            rows += [
                one(0, src=JD),
                one(1, src={"flag": "skip", **JD}),
                one(2, subset="prec_sum"),
            ]
        elif kind == 3:  # 요약만 — 셈 0
            rows += [one(0, subset="prec_sum"), one(1, subset="prec_sum")]
        elif kind == 4:  # 국민권익위원회 — count_except(src.courtNm) 로 셈 0
            rows += [one(0, src=JD), one(1, src=JD)]
        else:  # 셈 1 + 제외 표시 1
            rows += [one(0, src=JD), one(1, excluded=True, src=JD)]
    reg("c1", rows, lambda r: (r["metadata"]["src"]["courtNm"], r["metadata"]["src"]["caseNo"]))
    qa_c = write_qa(out, "c1", rows)
    # d1: 지문 문서 16
    rows = []
    for i in range(16):
        did, g, kind = f"prec:{900000 + i}", f"d1:doc{i}", i % 4

        def dn(j, i=i, did=did, g=g, **kw):
            return crec("d1", f"{i:03d}-{j}", doc_id=did, group=g, **kw)

        if kind == 0:
            rows += [dn(0), dn(1), dn(2)]
        elif kind == 1:
            rows += [dn(0), dn(1, subset="prec_sum"), dn(2, subset="prec_sum")]
        elif kind == 2:
            rows += [dn(0, subset="prec_sum"), dn(1, subset="prec_sum")]
        else:
            rows += [dn(0), dn(1, excluded=True)]
    reg("d1", rows, lambda r: r["doc_ref"]["doc_id"])
    cid = P.ref(out, "ingest", "precedent-text")["content_id"]
    qa_d = write_qa(out, "d1", rows, text_cids=(cid,))
    # r1: 사건·문서 열쇠가 없는 기록 12 — 기록 하나가 단위
    rows = [
        crec("r1", f"{i:03d}", group=f"r1:g{i}", subset="x" if i % 2 == 0 else "y")
        for i in range(12)
    ]
    reg("r1", rows, lambda r: r["id"])
    qa_r = write_qa(out, "r1", rows)
    return out, (qa_c, qa_d, qa_r), world


def count_reserve(targets: dict[str, int]) -> dict:
    return {
        "c1": {"target_items": targets["c1"], "count_where": C_WHERE, "count_except": C_EXC},
        "d1": {"target_items": targets["d1"], "count_where": D_WHERE},
        "r1": {"target_items": targets["r1"], "count_where": {"subset": ["x"]}},
    }


def _count_rules(source: str) -> tuple[dict | None, dict | None]:
    return {
        "c1": (C_WHERE, C_EXC),
        "d1": (D_WHERE, None),
        "r1": ({"subset": ["x"]}, None),
    }[source]


def check_count(tmp: Path, *, src: Path | None = None) -> None:
    """PB-50: 셈 대상 아닌 기록은 단위를 열지 않되 고른 단위를 따라가고, 셈 합은 목표에서 멈추며, measure 칸이 독립 셈과 같다."""
    out, qas, world = count_world(tmp)
    for tag, targets, allpos in (
        ("t", COUNT_TARGETS, False),
        ("all", {"c1": 999, "d1": 999, "r1": 999}, True),
    ):
        rc, _st, log = run_ids(
            out,
            base_params(qa_domain=list(qas), qa_reserve=count_reserve(targets)),
            tmp / f"run_cnt_{tag}",
            name=f"id-registry-cnt-{tag}",
            src=src,
        )
        assert rc == 0, log[-700:]
        d = latest(out, f"id-registry-cnt-{tag}")
        nu = units_of(d)
        by_src = measures_of(d)["pbench.qa_units"]["by_source"]
        for s in ("c1", "d1", "r1"):
            members, recs = world[s]
            w, e = _count_rules(s)
            reserved, total = verify_reserve(
                nu, members, recs, s, target=targets[s], where=w, exc=e, all_positive=allpos
            )
            m = by_src[s]
            assert m.get("counted_records") == total, (
                f"{s} counted_records = {m.get('counted_records')!r}, 독립 셈 {total}"
            )
            assert m.get("counted_reserved") == reserved, (
                f"{s} counted_reserved = {m.get('counted_reserved')!r}, 독립 셈 {reserved}"
            )
            if tag == "t" and s == "r1":
                assert reserved == targets["r1"], "기록 단위는 목표에서 정확히 멈춰야 한다"
            if allpos:
                assert reserved == total, f"{s}: 목표가 넉넉하면 셈 대상 전부가 보존돼야 함"


def test_pb50_count_conditions_select_and_follow(tmp_path):
    check_count(tmp_path)


def check_count_typos(tmp: Path, *, src: Path | None = None) -> None:
    """PB-50: 어느 기록에도 맞지 않는 값은 실행 전에 input_invalid(원천·키·값) — 쓰기 전에, 산출물 없이. 맞는 값이면 통과(대조)."""
    out, qas, _world = count_world(tmp)
    ok = {"c1": {"target_items": 3, "count_where": C_WHERE, "count_except": C_EXC}}
    rc, _st, log = run_ids(
        out,
        base_params(qa_domain=[qas[0]], qa_reserve=ok),
        tmp / "run_ty_ok",
        name="id-registry-ty-ok",
        src=src,
    )
    assert rc == 0, "맞는 값인데 거부됨: " + log[-500:]
    for tag, rule, ghost in (
        ("where", {"count_where": {"subset": ["issue_qa", "유령값"]}}, "유령값"),
        ("except", {"count_where": C_WHERE, "count_except": {"src.flag": ["없는값"]}}, "없는값"),
        # 기록에 그 키가 아예 없어도(= 「맞지 않음」) 값이 어느 기록에도 맞지 않으면 오타
        ("nokey", {"count_where": {"src.region": ["서울"]}}, "서울"),
    ):
        nm = f"id-registry-ty-{tag}"
        rc, st, log = run_ids(
            out,
            # 표본 실행으로 본다 — 입력 검사는 표본에도 돌고, 승인 거부와 섞이지 않는다
            base_params(
                qa_domain=[qas[0]],
                qa_reserve={"c1": {"target_items": 3, **rule}},
                limit=PILOT_LIMIT,
            ),
            tmp / f"run_ty_{tag}",
            name=nm,
            src=src,
        )
        assert rc != 0, f"{tag}: 어느 기록에도 맞지 않는 값이 통과함"
        assert (st or {}).get("error_type") == "input_invalid", (
            tag,
            (st or {}).get("error_type"),
            _failures(st),
            log[-300:],
        )
        blob = json.dumps(st, ensure_ascii=False)
        assert ghost in blob and "c1" in blob, f"{tag}: 어느 원천·값인지 문구에 없음: {blob[:400]}"
        assert not artifact_dirs(out, "pbench", nm), f"{tag}: 거부된 실행이 산출물을 남김"


def test_pb50_count_condition_value_typo_is_input_invalid(tmp_path):
    check_count_typos(tmp_path)


def test_pb50_count_condition_key_shape_is_param_invalid(tmp_path):
    """키 꼴이 subset·src.<필드> 가 아니면 params.schema(param_invalid)."""
    out, qas, _ = count_world(tmp_path)
    for tag, rule in (
        ("meta", {"count_where": {"metadata.subset": ["issue_qa"]}}),
        ("bare", {"count_except": {"courtNm": ["대법원"]}}),
        ("scalar", {"count_where": {"subset": "issue_qa"}}),
    ):
        rc, st, log = run_ids(
            out,
            base_params(qa_domain=[qas[0]], qa_reserve={"c1": {"target_items": 3, **rule}}),
            tmp_path / f"run_ks_{tag}",
            name=f"id-registry-ks-{tag}",
            approve=False,
        )
        assert rc != 0, f"{tag}: 틀린 키 꼴이 통과함"
        assert (st or {}).get("error_type") == "param_invalid", (tag, st, log[-300:])
        assert any(f.get("item") == "params.schema" for f in _failures(st)), _failures(st)


COUNT_MUTANTS = {  # 이름: (파일, 옛 글 또는 APPEND, 새 글) — 셈·고르기의 결함 하나씩
    "count_everything": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: 모든 기록을 셈\n    return True",
    ),
    "where_ignored": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: count_where 무시\n"
        "    return not r.excluded and not any(r.vals.get(k) in vs for k, vs in rule[1].items())",
    ),
    "except_ignored": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: count_except 무시\n"
        "    return not r.excluded and all(r.vals.get(k) in vs for k, vs in rule[0].items())",
    ),
    "excluded_counted": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: 제외 표시 기록도 셈\n"
        "    return all(r.vals.get(k) in vs for k, vs in rule[0].items()) "
        "and not any(r.vals.get(k) in vs for k, vs in rule[1].items())",
    ),
    "missing_key_matches_where": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: where 키가 없으면 맞는 것으로\n"
        "    return not r.excluded and all(r.vals.get(k) is None or r.vals.get(k) in vs "
        "for k, vs in rule[0].items()) "
        "and not any(r.vals.get(k) in vs for k, vs in rule[1].items())",
    ),
    "missing_key_matches_except": (
        "study.py",
        APPEND,
        "def is_counted(r, rule):  # 변이: except 키가 없으면 맞는 것으로(제외)\n"
        "    return not r.excluded and all(r.vals.get(k) in vs for k, vs in rule[0].items()) "
        "and not any(r.vals.get(k) is None or r.vals.get(k) in vs for k, vs in rule[1].items())",
    ),
    "zero_count_units_opened": (
        "study.py",
        "            if n == 0:",
        "            if False:",
    ),
    "uncounted_do_not_follow": (
        "study.py",
        "            for r in members:\n                picked[r.id] = reason",
        "            for r in [x for x in members if is_counted(x, rule)]:\n                picked[r.id] = reason",
    ),
    "no_stop_at_target": ("study.py", "            if got >= target:", "            if False:"),
    "stop_counts_all_records": (
        "study.py",
        "            got += n",
        "            got += len(members)",
    ),
    "measure_counted_records_wrong": (
        "study.py",
        'd["counted_records"] += counted',
        'd["counted_records"] += 1',
    ),
    "measure_counted_reserved_wrong": (
        "study.py",
        'd["counted_reserved"] += counted',
        'd["counted_reserved"] += 1',
    ),
}


@pytest.mark.parametrize("name", list(COUNT_MUTANTS))
def test_neg_pb50_count_mutants(tmp_path, name):
    neg(check_count, tmp_path, [COUNT_MUTANTS[name]], tmp_path)


def test_neg_pb50_value_typo_check_disabled(tmp_path):
    neg(
        check_count_typos,
        tmp_path,
        [
            (
                "checks.py",
                "                        if v not in seen_vals.get((s_, key), set()):",
                "                        if False:",
            )
        ],
        tmp_path,
    )


# ═════════════════ PB-51 — 참조조문 읽는 법(§17.11 ② 규칙 1~4) ═════════════════
CITE_ARTICLES = [
    "형사소송법 제200조의3",
    "형사소송법 제212조",
    "도로교통법 제44조",
    "경찰관 직무집행법",
]
CITE_CASES: list[tuple[str, bool]] = [  # (참조조문 표기, 이 config 에 걸리는가) — 손으로 읽어 단 표
    # ── 걸림(양성) ──
    ("도로교통법 제44조", True),  # 대조군
    ("형사소송법 제211조, 제212조", True),  # 뒤 조가 앞 조각의 법령 이름을 이어받음
    (
        "형사소송법 제211조 제1항, 제2항, 제212조",
        True,
    ),  # 「제2항」은 앞 조의 하위 — 건너뛰고 이름은 그대로 이어받음
    ("[1] 민법 제766조 제1항 [2] 형사소송법 제200조의3 제2항", True),  # [n] 머리표는 구분자
    ("［1］ 형사소송법 제200조의3 ［2］ 민법 제1조", True),  # 전각 [n]
    ("가. 도로교통법 제44조 제1항 / 나. 민법 제1조", True),  # 「가.」 머리표 지움
    (
        "구 도로교통법(2018. 3. 27. 법률 제15530호로 개정되기 전의 것) 제44조 제1항",
        True,
    ),  # 「구」·괄호
    (
        "[1] 구 도로교통법(2018. 3. 27. 법률 제15530호로 개정되기 전의 것) 제44조 제1항 [2] 민법 제1조",
        True,
    ),
    ("형사소송법 제200조의 3", True),  # 「의」 뒤 공백
    ("민사소송법 제1조, 형사소송법 제199조, 같은 법 제212조", True),  # 같은 법 = 앞 이름
    ("도로교통법 제148조의2, 같은 법 제44조", True),
    (
        "형사소송법 제211조, [현행 형사소송법 제211조], 제212조",
        True,
    ),  # [현행 …] 꼬리표를 지워야 뒤 조가 이름을 이어받음
    ("경찰관 직무집행법 제3조 제1항", True),  # 법령 이름만 적은 항목 = 그 법 전 조문
    ("경찰관직무집행법 제1조", True),  # 이름은 공백을 지운 문자열로 대조
    ("형사소송법 제199조, 경찰관 직무집행법", True),  # 조 없는 조각 = 그 법 전 조문 인용
    ("민사소송법 제1조\n도로교통법 제44조", True),  # 줄바꿈으로 나눔
    ("민법 제1조; 도로교통법 제44조", True),
    ("민법 제1조 · 도로교통법 제44조", True),  # 앞뒤 공백 있는 가운뎃점
    ("민사소송법 제1조 / 도로교통법 제44조", True),
    # ── 안 걸림(음성) ──
    ("도로교통법 제44조의2 제1항", False),  # 의N 조는 다른 조
    ("도로교통법 제45조, 제44조의2", False),  # 이어받은 이름의 의N 조
    ("도로교통법 제440조", False),  # 제440조는 제44조가 아님
    ("도로교통법시행령 제44조", False),  # 이름이 다름
    ("경찰관 직무집행법 시행령 제3조", False),
    ("경찰관직무집행법시행규칙 제3조", False),
    ("민사소송법 제44조, 제212조", False),  # 이어받는 이름은 앞 조각(민사소송법)
    ("민사소송법 제1조(도로교통법 제44조 참조)", False),  # 괄호 안은 지움
    ("(도로교통법 제44조)", False),
    ("민사소송법 제1조 [현행 도로교통법 제44조 제1항]", False),  # [현행 …] 꼬리표는 지움
    ("도로교통법 제148조, 민사소송법 제1조, 같은 법 제44조", False),  # 같은 법 = 민사소송법
    ("같은 법 제44조", False),  # 이어받을 이름이 없음
    ("제44조", False),  # 이름 없음
    ("도로교통법", False),  # 조 없는 인용은 「이름 자체」라 이름만 적은 항목에만 걸림
    ("형사소송법 제211조", False),  # config 에 제211조 없음
    ("형사소송법 제200조의4", False),
    (
        "구 형사소송법(2007. 6. 1. 법률 제8496호로 개정되기 전의 것) 제200조의4 제1항",
        False,
    ),
    ("민법 제44조, 제1항, 제2호", False),  # 항·호는 앞 조의 하위 — 새 조가 아님
    ("", False),
]
CITE_NONE = None  # 칸 자체가 없음(하급심 다수)


def _cn_norm(n: str, off: frozenset = frozenset()) -> str:
    n = re.sub(r"\s+", "", n)
    if "header" not in off:
        n = re.sub(r"^(?:[가-힣]\.)+", "", n)
    if "gu" not in off:
        n = re.sub(r"^(구|舊)", "", n)
    return n


def _cn_set(ref, off: frozenset = frozenset()) -> set:
    """계약 §17.11 ② 규칙 1~4 를 그대로 옮긴 독립 읽기(off = 일부러 끈 규칙 — 음성 대조용)."""
    s = ref or ""
    if "tail" not in off:
        s = re.sub(r"\[현행[^\]]*\]", "", s)
    if "paren" not in off:
        for _ in range(4):
            s = re.sub(r"\([^()]*\)", "", s)
    if "bracket" not in off:
        s = re.sub(r"[\[［]\s*\d+\s*[\]］]", "/", s)
    out, cur = set(), None
    for part in re.split(r"[/,;\n]|\s·\s", s):
        p = part.strip()
        if not p:
            continue
        if "subpart" not in off and (
            re.match(r"^제\s*\d+\s*[항호목]", p) or re.match(r"^[가-힣]\s*목", p)
        ):
            continue
        m = re.match(r"^제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", p)
        if m:
            if cur and "inherit" not in off:
                out.add((cur, m.group(1) + ("의" + m.group(2) if m.group(2) else "")))
            continue
        m = re.match(r"^(.*?)\s*제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", p)
        if m:
            art = m.group(2) + ("의" + m.group(3) if m.group(3) else "")
            if (
                re.sub(r"\s", "", m.group(1)) in ("같은법", "동법", "같은법률")
                and "samelaw" not in off
            ):
                pass
            else:
                cur = _cn_norm(m.group(1), off)
            if cur:
                out.add((cur, art))
        else:
            if re.sub(r"\s", "", p) in ("같은법", "동법"):
                continue
            cur = _cn_norm(p, off)
            out.add((cur, None))
    return out


def _cn_hit(ref, articles, off: frozenset = frozenset()) -> bool:
    cited = _cn_set(ref, off)
    for a in articles:
        for name, art in _cn_set(a):
            if art is None:
                ok = any(
                    (n.startswith(name) if "name_exact" in off else n == name) for n, _ in cited
                )
            else:
                ok = any(
                    (n.startswith(name) if "name_exact" in off else n == name)
                    and (
                        x is not None and (x.startswith(art) if "digit_guard" in off else x == art)
                    )
                    for n, x in cited
                )
            if ok:
                return True
    return False


def test_pb51_oracle_selftest():
    """이 파일의 독립 읽기(규칙 1~4)가 손으로 읽은 표·계약 예와 같다 — 표를 틀리게 달았으면 여기서 먼저 걸린다."""
    for ref, want in CITE_CASES:
        assert _cn_hit(ref, CITE_ARTICLES) == want, (ref, want)
    assert not _cn_hit(CITE_NONE, CITE_ARTICLES)
    ex = {  # ref_parse.py 의 예 넷(work/holdout-study/de) — 손으로 읽은 값
        "[1] 민법 제766조 제1항 / [2] 민법 제766조 제1항, 형사소송법 제200조의3": {
            ("민법", "766"),
            ("형사소송법", "200의3"),
        },
        "구 형사소송법(2007. 6. 1. 법률 제8496호로 개정되기 전의 것) 제115조 제1항, "
        "제196조 제2항, 제200조의3, 제200조의4 제1항": {
            ("형사소송법", "115"),
            ("형사소송법", "196"),
            ("형사소송법", "200의3"),
            ("형사소송법", "200의4"),
        },
        "도로교통법 제44조 제1항, 제148조의2, 도로교통법시행령 제3조, 경찰관 직무집행법 제3조 제1항": {
            ("도로교통법", "44"),
            ("도로교통법", "148의2"),
            ("도로교통법시행령", "3"),
            ("경찰관직무집행법", "3"),
        },
        "형사소송법 제200조의 3, 같은 법 제211조": {
            ("형사소송법", "200의3"),
            ("형사소송법", "211"),
        },
    }
    for ref, want in ex.items():
        assert _cn_set(ref) == want, (ref, _cn_set(ref), want)


CITE_RULES_OFF = {  # 규칙 하나씩 끈 변이 — 표의 어느 줄이 그 규칙을 보는지
    "inherit": "뒤 조가 앞 법령 이름을 이어받음",
    "bracket": "[n] 머리표를 구분자로",
    "header": "「가.」 머리표 지움",
    "gu": "「구」 지움",
    "paren": "괄호 안 지움",
    "tail": "[현행 …] 꼬리표 지움",
    "samelaw": "「같은 법」 이어받음",
    "subpart": "제N항·호·목 건너뜀",
    "name_exact": "이름이 같아야 함(공백 뺀 문자열)",
    "digit_guard": "조 번호가 같아야 함(제44조 ≠ 제440조·제44조의2)",
}


def test_pb51_every_mutant_rule_is_seen_by_some_row():
    """변이(규칙 하나 끔)마다 표에 그 변이가 판정을 뒤집는 줄이 있다 — 표가 그 규칙을 시험함."""
    for rule in CITE_RULES_OFF:
        off = frozenset({rule})
        flipped = [r for r, want in CITE_CASES if _cn_hit(r, CITE_ARTICLES, off) != want]
        assert flipped, f"규칙 {rule} 을 꺼도 표의 어느 판정도 안 바뀐다 — 표가 이 규칙을 안 봄"


def _cn_mutant_source(off: set[str]) -> str:
    """파일 끝에 덧붙일 cites 대체본 — 이 파일의 독립 읽기를 규칙 off 로 돌림(함수 이름 cites 만 알면 됨)."""
    body = "\n".join(inspect.getsource(f) for f in (_cn_norm, _cn_set, _cn_hit))
    return (
        "import re\n"
        + body
        + f"\ndef cites(ref_text, articles, *a, **k):\n    return _cn_hit(ref_text, list(articles), frozenset({sorted(off)!r}))\n"
    )


def check_cites(tmp: Path, *, src: Path | None = None) -> None:
    """손으로 단 표대로 직무 판례 후보가 정해지고(두 시드·상한), 안 걸리는 판례는 단위가 아니다."""
    specs = [
        {"no": 750000 + i, "case": f"2019도{750000 + i}", "date": 20200301, "refs": ref}
        for i, (ref, _) in enumerate(CITE_CASES)
    ]
    specs.append({"no": 759999, "case": "2019도759999", "date": 20200301, "refs": CITE_NONE})
    want_hit = [750000 + i for i, (_, w) in enumerate(CITE_CASES) if w]
    assert len(want_hit) >= 15
    out = prec_world(tmp, specs)
    dom = write_qa(out, "dq", [qrec("dq", "1")])
    txt = P.ref(out, "ingest", "precedent-text")
    for seed, max_n in ((0, 99), (3, 7)):
        nm = f"id-registry-cite-{seed}-{max_n}"
        rc, _st, log = run_ids(
            out,
            base_params(
                text=[txt],
                qa_domain=[dom],
                duty_precedent_articles=CITE_ARTICLES,
                duty_precedent_max=max_n,
                seed=seed,
            ),
            tmp / f"run_cite_{seed}",
            name=nm,
            src=src,
        )
        assert rc == 0, log[-600:]
        got = {
            u["doc_id"]
            for u in units_of(latest(out, nm)).values()
            if u["reason"] == "duty_precedent"
        }
        pool = sorted(want_hit, key=lambda n: sha(f"duty:{seed}:{n}"))
        want = {f"prec:{n}" for n in pool[:max_n]}
        assert got == want, (
            f"seed={seed} max={max_n}: 빠진 {sorted(want - got)} · 잘못 든 {sorted(got - want)} "
            f"(잘못 든 표기: {[CITE_CASES[int(d.split(':')[1]) - 750000][0] for d in sorted(got - want) if int(d.split(':')[1]) - 750000 < len(CITE_CASES)][:3]})"
        )


def test_pb51_cite_rules_1_to_4(tmp_path):
    check_cites(tmp_path)


def test_pb51_harness_control_all_rules_on_override_passes(tmp_path):
    """대조군: 같은 덧붙임 방식으로 규칙을 전부 켠 대체본을 얹은 도구도 통과(음성 대조의 변이는 끈 규칙 하나 때문에만 다름)."""
    src = mutated_src(tmp_path, [("study.py", APPEND, _cn_mutant_source(set()))])
    check_cites(tmp_path, src=src)


@pytest.mark.parametrize("rule", list(CITE_RULES_OFF))
def test_neg_pb51_rule_switched_off(tmp_path, rule):
    neg(check_cites, tmp_path, [("study.py", APPEND, _cn_mutant_source({rule}))], tmp_path)


def test_neg_pb51_old_prefix_per_comma_fragment(tmp_path):
    """판 4 구현 전 읽기(쉼표 조각이 config 항목 글자로 시작하는가) — 이 표가 계약이 고치라던 결함을 잡는다."""
    old = (
        "def cites(ref_text, articles, *a, **k):\n"
        "    if not ref_text:\n        return False\n"
        "    parts = [''.join(x.split()) for x in str(ref_text).split(',') if x.strip()]\n"
        "    for art in articles:\n"
        "        n = ''.join(art.split())\n"
        "        for part in parts:\n"
        "            if part.startswith(n) and (not part[len(n):] or not part[len(n):][0].isdigit()):\n"
        "                return True\n"
        "    return False"
    )
    neg(check_cites, tmp_path, [("study.py", APPEND, old)], tmp_path)


# ═════════════════ PB-52 — qa_domain 없는 실행에 직무·보존 몫 설정 → param_invalid ═════════════════
STUDY_ONLY = {  # study 전용 파라미터 묶음(각각 단독으로도 거부) — 이름: 파라미터
    "qa_reserve": {"qa_reserve": {"dq": {"target_items": 1}}},
    "eval_use_sources": {"eval_use_sources": ["dq"]},
    "duty_articles_and_max": {"duty_precedent_articles": DUTY_ARTICLES, "duty_precedent_max": 3},
    "duty_max_alone": {"duty_precedent_max": 3},
}


def check_study_params_need_qa_domain(tmp: Path, *, src: Path | None = None) -> None:
    out = prec_world(tmp, duty_specs())
    txt = P.ref(out, "ingest", "precedent-text")
    dom = write_qa(out, "dq", [qrec("dq", "1"), qrec("dq", "2")])
    ev = write_qa(out, "evq", [qrec("evq", "1")], rights=EVAL_ONLY)
    # 대조군 1: 도메인 문답 입력이 있으면 같은 파라미터가 통과
    for tag, extra in STUDY_ONLY.items():
        if tag == "duty_max_alone":
            continue  # 상한만으로는 뜻이 없어 입력이 있어도 거부될 수 있는 쪽은 비교에서 뺌
        rc, _st, log = run_ids(
            out,
            base_params(text=[txt], qa_domain=[dom], **extra),
            tmp / f"run_52_ok_{tag}",
            name=f"id-registry-p52-ok-{tag.replace('_', '-')}",
            src=src,
        )
        assert rc == 0, f"{tag}: qa_domain 이 있는데 거부됨: {log[-400:]}"
    # 대조군 2: 설정이 없으면 text 만으로 통과
    rc, _st, log = run_ids(
        out, base_params(text=[txt]), tmp / "run_52_plain", name="id-registry-p52-plain", src=src
    )
    assert rc == 0, "설정 없는 text 전용 실행이 거부됨: " + log[-400:]
    # 본 시험: qa_domain 이 없는 두 갈래(text 전용 · qa 전용) × 설정 묶음마다 param_invalid
    for kind, base in (
        ("text", {"text": [txt]}),
        ("qa", {"qa": [ev], "final_heldout_sources": []}),
    ):
        for tag, extra in STUDY_ONLY.items():
            nm = f"id-registry-p52-{kind}-{tag.replace('_', '-')}"
            rc, st, log = run_ids(
                out,
                {**base_params(**base), **extra}
                if kind == "text"
                else {**base, **extra, "regroup_keys": ALL_KEYS},
                tmp / f"run_52_{kind}_{tag}",
                name=nm,
                src=src,
            )
            assert rc != 0, (
                f"{kind}/{tag}: qa_domain 없이 study 전용 파라미터가 통과함(조용히 무시)"
            )
            assert (st or {}).get("error_type") == "param_invalid", (
                kind,
                tag,
                (st or {}).get("error_type"),
                log[-300:],
            )
            fs = [f for f in _failures(st) if f.get("item") == "params.schema"]
            assert fs and any("qa_domain" in f.get("message", "") for f in fs), (
                f"{kind}/{tag}: 이유 문구에 qa_domain 이 없다: {fs}"
            )
            assert not artifact_dirs(out, "pbench", nm), (
                f"{kind}/{tag}: 거부된 실행이 산출물을 남김"
            )


def test_pb52_study_only_params_without_qa_domain_are_param_invalid(tmp_path):
    check_study_params_need_qa_domain(tmp_path)


def test_neg_pb52_text_input_lets_study_params_through(tmp_path):
    """판 4 구현 전 조건(「qa_domain·text 둘 다 없음」일 때만 거부)으로 돌려놓으면 text 전용 실행이 조용히 통과 — 시험이 잡는다."""
    neg(
        check_study_params_need_qa_domain,
        tmp_path,
        [("checks.py", ") and not p.qa_domain:", ") and not p.qa_domain and not p.text:")],
        tmp_path,
    )


def test_neg_pb52_check_removed_entirely(tmp_path):
    neg(
        check_study_params_need_qa_domain,
        tmp_path,
        [("checks.py", ") and not p.qa_domain:", ") and False:")],
        tmp_path,
    )


# ═════════════════ PB-53 — 전체 실행 승인(full_run_approval · full_run_not_approved) ═════════════════
def _rejected_approval(rc: int, st: dict | None, log: str, why: str) -> None:
    assert rc == 2, f"{why}: 거부되지 않음(rc={rc}) {log[-300:]}"
    fs = [f for f in _failures(st) if f.get("item") == "params.full_run_approved"]
    assert fs and all(f.get("error") == "full_run_not_approved" for f in fs), (why, _failures(st))
    assert (st or {}).get("error_type") == "full_run_not_approved", (
        why,
        (st or {}).get("error_type"),
    )


def _variant(tmp: Path, base: Path | None, tag: str) -> Path:
    """도구 소스 사본(base 또는 원본) + 동작에 영향 없는 주석 한 줄 — 소스 지문만 다르다."""
    n = len(list(tmp.glob("var_*")))
    dst = tmp / f"var_{n}_{tag}" / "src"
    shutil.copytree(base or SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    f = dst / "pmodel_pbench" / "study.py"
    f.write_text(
        f.read_text(encoding="utf-8") + f"\n# 변이 아님 — 지문만 다름 {tag}\n", encoding="utf-8"
    )
    return dst


def check_full_run_approval(tmp: Path, *, src: Path | None = None) -> None:
    out = prec_world(tmp, duty_specs())
    txt = P.ref(out, "ingest", "precedent-text")
    dom = write_qa(out, "dq", [qrec("dq", "1"), qrec("dq", "2"), qrec("dq", "3")])
    dom2 = write_qa(out, "dq", [qrec("dq", "1"), qrec("dq", "9")], name="dq-qa-other")
    ev = write_qa(out, "evq", [qrec("evq", "1")], rights=EVAL_ONLY)
    name = "id-registry-study-v0"

    def params_a(**kw):
        d = {
            "text": [txt],
            "qa_domain": [dom],
            "duty_precedent_articles": DUTY_ARTICLES,
            "duty_precedent_max": 4,
        }
        d.update(kw)
        return base_params(**d)

    def full(tag, params, nm=name):
        return run_ids(out, params, tmp / f"run_53_{tag}", name=nm, src=src, approve=False)

    def n_full(nm=name):
        return len(artifact_dirs(out, "pbench", nm, full_only=True))

    # 1) 승인 값 null → 거부, 산출물 없음
    rc, st, log = full("null", params_a())
    _rejected_approval(rc, st, log, "null")
    assert n_full() == 0
    # 2) 표본이 없는 12자 → 거부
    rc, st, log = full("nosample", params_a(full_run_approval=f"{DECISION}@0123456789ab"))
    _rejected_approval(rc, st, log, "표본 없음")
    # 3a) 같은 이름이 아닌 곳의 표본 → 거부(같은 이름 아래의 표본이어야). 같은 입력·코드의 표본은 id 가 같아서, 이름 아래 표본이 생기기 전에 본다
    rc, st2, log = run_ids(
        out,
        params_a(limit=PILOT_LIMIT),
        tmp / "run_53_pilot_other",
        name="id-registry-pilot-other",
        src=src,
        approve=False,
    )
    assert rc == 0, log[-300:]
    oid = Path(st2["id_registry"]).name
    rc, st, log = full("othername", params_a(full_run_approval=f"{DECISION}@{oid[:12]}"))
    _rejected_approval(rc, st, log, "다른 이름의 표본")
    # 3b) 표본은 승인 없이 통과(승인용 표본을 만드는 길) — 이후 승인에 씀
    rc, st, log = run_ids(
        out, params_a(limit=PILOT_LIMIT), tmp / "run_53_pilot", name=name, src=src, approve=False
    )
    assert rc == 0, "표본이 승인 없이 거부됨: " + log[-400:]
    sid = Path(st["id_registry"]).name
    assert is_sample(out / st["id_registry"]), "승인용 표본이 표본 산출물이 아님"
    ok_approval = f"{DECISION}@{sid[:12]}"
    # 5) 표본과 파라미터가 다르면(직무 상한) 거부
    rc, st, log = full("params", params_a(duty_precedent_max=3, full_run_approval=ok_approval))
    _rejected_approval(rc, st, log, "params 다름")
    # 6) 표본과 입력이 다르면(다른 qa 내용) 거부
    rc, st, log = full("input", params_a(qa_domain=[dom2], full_run_approval=ok_approval))
    _rejected_approval(rc, st, log, "입력 content_id 다름")
    # 7) 승인 값 꼴이 틀리면 거부(param_invalid 든 full_run_not_approved 든 — 실행은 안 돎)
    for bad in ("approved", "D2-9999@XYZ", f"D2-9999@{sid[:11]}", f"D2-99@{sid[:12]}"):
        rc, st, log = full("fmt", params_a(full_run_approval=bad))
        assert rc == 2 and (st or {}).get("error_type") in {
            "param_invalid",
            "full_run_not_approved",
        }, (bad, rc, (st or {}).get("error_type"))
    assert n_full() == 0, "거부된 실행 가운데 산출물을 남긴 것이 있다"
    # 8) 맞는 승인 → 통과, 승인 값은 산출물 정체 밖(cache_ignore)
    rc, st, log = full("ok", params_a(full_run_approval=ok_approval))
    assert rc == 0, "맞는 표본의 승인인데 거부됨: " + log[-500:]
    fd = latest(out, name)
    assert not is_sample(fd)
    body = mf.read_resolved_config(fd / mf.RESOLVED_CONFIG_NAME)["body"]
    assert "full_run_approval" not in (body.get("params") or {}) and "full_run_approval" in (
        body.get("params_hash_excludes") or []
    ), f"승인 값이 params 해시에 들어감: {body.get('params_hash_excludes')}"
    # 9) 표본이 아닌 산출물(방금의 전체 산출물 — 입력·파라미터는 같음) 로 승인 → 거부(표본 실행 산출물이 아님)
    rc, st, log = full("nonsample", params_a(full_run_approval=f"{DECISION}@{fd.name[:12]}"))
    _rejected_approval(rc, st, log, "표본이 아닌 산출물")
    # 10) v0·eval 갈래(qa_domain 없음)에는 안 걸림: text 전용 · 평가 목록(qa) 전체 실행이 승인 없이 통과
    rc, _st, log = full("v0", base_params(text=[txt]), nm="id-registry-p53-v0")
    assert rc == 0, "text 전용 전체 실행에 승인이 요구됨: " + log[-400:]
    rc, _st, log = full(
        "eval",
        {"qa": [ev], "final_heldout_sources": [], "regroup_keys": ALL_KEYS},
        nm="id-registry-p53-eval",
    )
    assert rc == 0, "평가 목록(qa) 전체 실행에 승인이 요구됨: " + log[-400:]


def test_pb53_full_run_approval_gate(tmp_path):
    check_full_run_approval(tmp_path)


APPROVAL_MUTANTS = {
    "gate_removed": (
        "checks.py",
        'command == "ids" and p.qa_domain and p.limit is None',
        'command == "ids" and False',
    ),
    "gate_also_on_text_and_qa_runs": (
        "checks.py",
        'command == "ids" and p.qa_domain and p.limit is None',
        'command == "ids" and p.limit is None',
    ),
    "any_approval_accepted": (
        "checks.py",
        "for m in approval_problems(p, Path(out), name)",
        "for m in []",
    ),
    "params_not_compared": ("checks.py", "a, b = ident(sp), ident(dump(p))", "a, b = {}, {}"),
    "inputs_not_compared": (
        "checks.py",
        'drop = {"limit", *CACHE_IGNORE}',
        'drop = {"limit", *CACHE_IGNORE, *_REF_PARAMS}',
    ),
    "non_sample_accepted": ("checks.py", 'if sp.get("limit") is None:', "if False:"),
    "name_ignored": (
        "checks.py",
        "d = Path(out) / TOOL / nm / id12",
        "d = next(iter(sorted((Path(out) / TOOL).glob(f'*/{id12}'))), Path(out) / TOOL / nm / id12)",
    ),
}


@pytest.mark.parametrize("name", list(APPROVAL_MUTANTS))
def test_neg_pb53_approval_mutants(tmp_path, name):
    neg(check_full_run_approval, tmp_path, [APPROVAL_MUTANTS[name]], tmp_path)


def check_approval_bound_to_tool_code(tmp: Path, *, src: Path | None = None) -> None:
    """표본을 만든 뒤 도구 코드가 바뀌면(소스 지문이 다르면) 같은 승인 값도 거부 — 같은 코드면 통과."""
    out = prec_world(tmp, duty_specs())
    txt = P.ref(out, "ingest", "precedent-text")
    dom = write_qa(out, "dq", [qrec("dq", "1"), qrec("dq", "2")])
    p = base_params(
        text=[txt],
        qa_domain=[dom],
        duty_precedent_articles=DUTY_ARTICLES,
        duty_precedent_max=4,
    )
    a, b = _variant(tmp, src, "a"), _variant(tmp, src, "b")
    rc, st, log = run_ids(
        out, {**p, "limit": PILOT_LIMIT}, tmp / "run_tc_pilot", src=a, approve=False
    )
    assert rc == 0, log[-400:]
    ap = f"{DECISION}@{Path(st['id_registry']).name[:12]}"
    rc, st, log = run_ids(
        out, {**p, "full_run_approval": ap}, tmp / "run_tc_b", src=b, approve=False
    )
    _rejected_approval(rc, st, log, "표본 뒤 도구 코드가 바뀜")
    rc, _st, log = run_ids(
        out, {**p, "full_run_approval": ap}, tmp / "run_tc_a", src=a, approve=False
    )
    assert rc == 0, "같은 코드인데 승인이 거부됨: " + log[-400:]


def test_pb53_approval_bound_to_tool_code(tmp_path):
    check_approval_bound_to_tool_code(tmp_path)


def test_neg_pb53_tool_code_not_compared(tmp_path):
    neg(
        check_approval_bound_to_tool_code,
        tmp_path,
        [("checks.py", 'if key != m.get("derivation_key"):', "if False:")],
        tmp_path,
    )


# ═════════════════ 형사법 사건 열쇠 칸(courtName·caseNum — §17.11 ④) ═════════════════
CRIM = ("courtName", "caseNum")


def check_criminal_case_key(tmp: Path, *, src: Path | None = None) -> None:
    """형사법 원천은 법원 = courtName, 사건번호 = caseNum. (a) 시점 분리 판례와 사건 열쇠로 이어지고 (b) 같은 사건의 문항이 한 단위로 보존되며
    (c) 둘 다 없고 precedId 뿐이면 단위만(판례 원문과는 잇지 않음)."""
    specs = [
        {
            "no": 760001,
            "case": "2025다76001",
            "date": 20250901,
            "refs": "가상법 제9조",
        },  # 시점 분리
        {
            "no": 760002,
            "case": "2025다76002",
            "date": 20250915,
            "refs": "가상법 제9조",
        },  # 시점 분리
        {
            "no": 760003,
            "case": "2019다76003",
            "date": 20200301,
            "refs": "가상법 제9조",
        },  # 보존 아님
    ]
    out = prec_world(tmp, specs)
    txt = P.ref(out, "ingest", "precedent-text")
    cid = txt["content_id"]
    # cq: 판례 원문과 잇기 — 법원·사건번호 칸 이름만 형사법 꼴
    follow = [
        crec("cq", "c1", case="2025다76001", group="cq:A", fields=CRIM),
        crec("cq", "c2", case="2025다76001", group="cq:A", fields=CRIM, subset="prec_sum"),
        crec("cq", "c3", case="2019다76003", group="cq:B", fields=CRIM),  # 보존 아닌 판례
        crec("cq", "c4", group="cq:C", src={"precedId": "760002"}),  # precedId 만 — 잇지 않음
        crec("cq", "c5", case="2025다76002", group="cq:D"),  # 대조: 옛 칸 이름(courtNm·caseNo)
    ]
    # cq2: 사건 단위로 통째 보존 — 형사법 꼴 사건 + precedId 단위
    rows, members, recs = [], {}, {}
    for i, size in enumerate((1, 2, 3, 4, 2, 3, 1, 4)):
        ck = f"2024도{7700 + i}"
        for j in range(size):
            r = crec("cq2", f"{i:03d}-{j}", case=ck, group=f"cq2:case{i}", fields=CRIM)
            rows.append(r)
            members.setdefault(("대법원", ck), []).append(r["id"])
    for i, size in enumerate((2, 3, 2, 1)):
        for j in range(size):
            r = crec("cq2", f"p{i:02d}-{j}", group=f"cq2:prec{i}", src={"precedId": f"P{i}"})
            rows.append(r)
            members.setdefault(("precedId", f"P{i}"), []).append(r["id"])
    recs = {r["id"]: r for r in rows}
    qa1 = write_qa(out, "cq", follow, text_cids=(cid,))
    qa2 = write_qa(out, "cq2", rows)
    target = 9
    rc, _st, log = run_ids(
        out,
        base_params(text=[txt], qa_domain=[qa1, qa2], qa_reserve={"cq2": {"target_items": target}}),
        tmp / "run_ck",
        name="id-registry-ck",
        src=src,
    )
    assert rc == 0, log[-700:]
    d = latest(out, "id-registry-ck")
    nu = units_of(d)
    # (a) 판례와 사건 열쇠로 이어짐 — 시점 분리 판례(76001·76002)의 묶음에 follows_doc
    for item, doc in (("c1", "prec:760001"), ("c2", "prec:760001"), ("c5", "prec:760002")):
        r = nu.get(f"record:qa:cq:{item}")
        assert r is not None, (
            f"{item}: 시점 분리 판례와 사건 열쇠로 이어지지 않음(형사법 칸 이름을 못 읽음)"
        )
        assert r["reason"] == "follows_doc", (item, r["reason"])
        assert r["group_id"] == nu[f"doc:{doc}"]["group_id"], f"{item}: 판례의 묶음에 없다"
        assert r["train_policy"] == nu[f"doc:{doc}"]["train_policy"] == "exclude_doc"
    assert "record:qa:cq:c3" not in nu, "보존되지 않은 판례를 가리키는 문항이 단위가 됨"
    assert "record:qa:cq:c4" not in nu, (
        "precedId 만 있는 문항이 판례 원문과 이어짐(단위만이어야 함)"
    )
    # (b)(c) cq2: 같은 사건·같은 precedId 의 문항은 모두 같은 쪽, 목표에서 멈춤
    got = reserve_ids(nu, "cq2", "case_reserve", "doc_reserve")
    picked = []
    for k, ids in members.items():
        flags = {i in got for i in ids}
        assert len(flags) == 1, f"같은 {k[0]} 단위의 문항이 갈라졌다: {k}"
        if True in flags:
            picked.append(k)
    n = sum(len(members[k]) for k in picked)
    assert n >= target and any(n - len(members[k]) < target for k in picked), (n, target)
    assert recs and got == {i for k in picked for i in members[k]}


def test_pb_criminal_case_key_court_name_case_num(tmp_path):
    check_criminal_case_key(tmp_path)


@pytest.mark.parametrize(
    "old, new",
    [
        ('COURT_FIELDS = ("courtNm", "courtName")', 'COURT_FIELDS = ("courtNm",)'),
        ('CASE_NO_FIELDS = ("caseNo", "caseNum")', 'CASE_NO_FIELDS = ("caseNo",)'),
    ],
    ids=["court_name_unread", "case_num_unread"],
)
def test_neg_pb_criminal_case_key_fields_unread(tmp_path, old, new):
    neg(check_criminal_case_key, tmp_path, [("study.py", old, new)], tmp_path)


# ═════════════════ 지문 해시(dup_group) 간선 — 제외 표시 문서는 간선을 만들지 않음(§17.11 ③-5) ═════════════════
EDGE_KEYS = {"doc_ref", "case_key", "dup_group", "group_id"}


def dup_edge_world(tmp: Path):
    """run 의 text(A) 와 QA 의 지문 문서(B) 가 서로 다른 산출물 — 본문 해시가 같은 문서 쌍으로만 이어진다. 반환 = (출력 루트, text 참조, 지문 문서 산출물 content_id)."""
    spec_a = [  # A: H1 시점 분리(해시 G1)·H2 같은 본문 / H3 시점 분리(해시 G2)·H4 같은 본문
        {
            "no": 770101,
            "case": "2025다77011",
            "date": 20250901,
            "same_body": True,
            "body": "동일 본문 하나.",
        },
        {
            "no": 770102,
            "case": "2020다77012",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 하나.",
        },
        {
            "no": 770103,
            "case": "2025다77013",
            "date": 20250901,
            "same_body": True,
            "body": "동일 본문 둘.",
        },
        {
            "no": 770104,
            "case": "2020다77014",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 둘.",
        },
    ]
    spec_b = [  # B(QA 의 지문 문서): X1·X2 본문 하나(제외 표시 없음) / X3·X4 본문 둘(제외 표시 empty_body) / X5 홀로
        {
            "no": 770201,
            "case": "2020다77021",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 하나.",
        },
        {
            "no": 770202,
            "case": "2020다77022",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 하나.",
        },
        {
            "no": 770203,
            "case": "2020다77023",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 둘.",
            "exclude": True,
        },
        {
            "no": 770204,
            "case": "2020다77024",
            "date": 20200301,
            "same_body": True,
            "body": "동일 본문 둘.",
            "exclude": True,
        },
        {"no": 770205, "case": "2020다77025", "date": 20200301, "refs": "가상법 제9조"},
    ]
    wa, wb = tmp / "wa", tmp / "wb"
    wa.mkdir()
    wb.mkdir()
    out = prec_world(wa, spec_a)
    outb = prec_world(wb, spec_b)
    txt_a = P.ref(out, "ingest", "precedent-text")
    txt_b = P.ref(outb, "ingest", "precedent-text")
    for src_d in sorted(
        outb.glob("*/*/*")
    ):  # B 의 산출물(조상 포함)을 A 의 출력 루트에 합침 — 이미 있는 id 는 그대로
        dst = out / src_d.relative_to(outb)
        if src_d.is_dir() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src_d, dst)
    assert txt_a["content_id"] != txt_b["content_id"]
    return out, txt_a, txt_b["content_id"]


def check_dup_edge_skips_excluded(tmp: Path, *, src: Path | None = None) -> None:
    out, txt, cid_b = dup_edge_world(tmp)

    def qa(rows, nm):
        return write_qa(out, "dq", rows, text_cids=(cid_b,), name=nm)

    r1 = qrec(
        "dq", "r1", doc_id="prec:770201", group="dq:g1"
    )  # 본문 해시가 A 의 시점 분리 판례와 같음, 제외 표시 없음
    r2 = qrec(
        "dq", "r2", doc_id="prec:770203", group="dq:g2"
    )  # 같은 꼴이지만 지문 문서가 제외 표시(empty_body)
    r3 = qrec("dq", "r3", doc_id="prec:770205", group="dq:g3")  # 해시 일치 없음
    runs = {}
    for tag, rows in (("one", [r1]), ("all", [r1, r2, r3])):
        rc, _st, log = run_ids(
            out,
            base_params(text=[txt], qa_domain=[qa(rows, f"dq-qa-{tag}")]),
            tmp / f"run_de_{tag}",
            name=f"id-registry-de-{tag}",
            src=src,
        )
        assert rc == 0, log[-600:]
        d = latest(out, f"id-registry-de-{tag}")
        runs[tag] = (units_of(d), measures_of(d)["pbench.qa_units"].get("qa_doc_edges"))
    nu, edges = runs["all"]
    u1 = nu.get("record:qa:dq:r1")
    assert u1 is not None, (
        "제외 표시 없는 지문 문서의 본문 해시 일치가 시점 분리 판례와 이어지지 않음(양성 대조)"
    )
    assert u1["reason"] == "follows_doc" and u1["train_policy"] == "exclude_doc", u1
    assert u1["group_id"] == nu["doc:prec:770101"]["group_id"], "r1 이 시점 분리 판례의 묶음에 없다"
    assert "record:qa:dq:r2" not in nu, (
        "제외 표시가 있는 지문 문서의 해시 간선이 만들어짐(빈·틀 본문의 거짓 양성)"
    )
    assert "record:qa:dq:r3" not in nu, "해시가 맞지 않는 문항이 단위가 됨"
    # 칸: 간선 열쇠별 수 — 네 열쇠 모두 있고, 제외 문서·해시 없는 문항은 dup_group 간선 수를 늘리지 않음
    for tag in ("one", "all"):
        e = runs[tag][1]
        assert isinstance(e, dict) and set(e) == EDGE_KEYS, (
            f"pbench.qa_units.qa_doc_edges 칸이 없거나 열쇠가 다르다: {e!r}"
        )
        assert all(isinstance(v, int) and v >= 0 for v in e.values()), e
    assert runs["one"][1]["dup_group"] >= 1, runs["one"][1]
    assert runs["all"][1]["dup_group"] == runs["one"][1]["dup_group"], (
        f"제외·무관 문항이 dup_group 간선 수를 늘렸다: {runs['one'][1]} -> {runs['all'][1]}"
    )


def test_pb_dup_group_edge_skips_excluded_documents(tmp_path):
    check_dup_edge_skips_excluded(tmp_path)


# 변이는 파일 끝 덧붙임(구현 내부 줄 글자에 기대지 않음 — 모듈 함수 `read_inputs` 의 겉만 감쌈, 지문 문서를 읽는 길은 `_frame` 도우미)
MUT_DUP_IGNORES_EXCLUSION = """
_x_orig_read_inputs = read_inputs
def read_inputs(inputs, out, dup_wanted, *a, **k):
    from . import _frame as _F
    per = _x_orig_read_inputs(inputs, out, dup_wanted, *a, **k)
    if dup_wanted is None:
        return per
    for inp, recs in zip(inputs, per):
        need = {r.doc_id for r in recs if r.doc_id}
        got = {}
        for p in inp.manifest.get("parents") or []:
            if p.get("role") != "text":
                continue
            d = _F.find_artifact(out, p["content_id"])
            if d is None:
                continue
            for doc in _F.iter_shards(d / "documents"):
                if doc["id"] in need:
                    g = ((doc.get("metadata") or {}).get("triage") or {}).get("dup_group")
                    if g:
                        got[doc["id"]] = g
        for r in recs:
            if r.doc_id in got:
                r.dup = got[r.doc_id]
    return per
"""
MUT_DUP_NEVER_READ = """
_x_orig_read_inputs = read_inputs
def read_inputs(*a, **k):
    per = _x_orig_read_inputs(*a, **k)
    for recs in per:
        for r in recs:
            r.dup = None
    return per
"""


def test_neg_pb_dup_group_edge_from_excluded_document(tmp_path):
    neg(
        check_dup_edge_skips_excluded,
        tmp_path,
        [("study.py", APPEND, MUT_DUP_IGNORES_EXCLUSION)],
        tmp_path,
    )


def test_neg_pb_dup_group_edge_never_made(tmp_path):
    neg(
        check_dup_edge_skips_excluded,
        tmp_path,
        [("study.py", APPEND, MUT_DUP_NEVER_READ)],
        tmp_path,
    )


def test_neg_pb_dup_group_edge_measure_missing(tmp_path):
    neg(
        check_dup_edge_skips_excluded,
        tmp_path,
        [("study.py", '"qa_doc_edges": dict(edges),', '"qa_doc_edges_x": dict(edges),')],
        tmp_path,
    )


# ═════════════════ PB-54 — 제어 입력 파라미터 이름 = 역할 이름 · 레시피 run study 의 spine 계획 ═════════════════
STUDY_REPO_PARAMS = {  # 레시피 run study 가 spine 을 거쳐 도구 params 로 넘기는 키 전부(역할 이름 + params_from_config 이름 + 표본·승인)
    "text",
    "qa_domain",
    "registry_prior",
    "registry_eval",
    "time_split_after",
    "item_sampling",
    "regroup_keys",
    "source_doc_policy",
    "qa_reserve",
    "duty_precedent_articles",
    "duty_precedent_max",
    "eval_use_sources",  # §17.12 ⑪ — config qa.trustbench_exception.sources(정본 한 곳)
    "full_run_approval",
}


def _tool_decl() -> dict:
    return _tool_toml(REPO / "tools/pbench/tool.toml")


def _study_run() -> dict:
    import yaml

    doc = yaml.safe_load((REPO / "recipes/police/recipe.yaml").read_text(encoding="utf-8"))
    return next(r for r in doc["stages"]["holdout_ids"]["runs"] if r["id"] == "study")


def test_pb54_tool_toml_declares_role_names_as_parameters():
    """spine 은 레시피 consumes 의 역할 이름을 그대로 파라미터 이름으로 넣는다 — 도구 [parameters] 에 그 이름이 있어야 하고 옛 이름은 없다."""
    decl = _tool_decl()
    params = set(decl["parameters"])
    roles = {c["role"] for c in decl["consumes"]}
    assert {"registry_prior", "registry_eval", "qa_domain"} <= roles
    assert {"registry_prior", "registry_eval", "qa_domain", "full_run_approval"} <= params, (
        f"[parameters] 에 없는 이름: {sorted({'registry_prior', 'registry_eval', 'qa_domain', 'full_run_approval'} - params)}"
    )
    assert not ({"contains", "disjoint_from"} & params), "옛 파라미터 이름이 남아 있다"


def test_pb54_recipe_study_run_names_all_exist_in_the_tool():
    """레시피 run study 의 consumes 키·params_from_config 키가 도구가 받는 이름(역할 + [parameters])이고, 참조하는 config 키가 실제로 있다."""
    import yaml

    decl = _tool_decl()
    params = set(decl["parameters"])
    roles = {c["role"] for c in decl["consumes"]}
    run = _study_run()
    cons = set(run["consumes"])
    assert cons <= roles, f"도구에 없는 역할: {sorted(cons - roles)}"
    assert cons <= params, (
        f"도구 [parameters] 에 없는 파라미터 이름(역할 이름 = 파라미터 이름): {sorted(cons - params)}"
    )
    pfc = set(run["params_from_config"])
    assert pfc <= params, f"도구 [parameters] 에 없는 파라미터: {sorted(pfc - params)}"
    assert cons | pfc <= STUDY_REPO_PARAMS, (
        f"예상 밖 이름: {sorted((cons | pfc) - STUDY_REPO_PARAMS)}"
    )
    cfg: dict = {}
    for f in [
        REPO / "recipes/police/config.yaml",
        *sorted((REPO / "recipes/police/config").glob("*.yaml")),
    ]:
        for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).items():
            cfg.setdefault(k, {}).update(v) if isinstance(v, dict) else cfg.__setitem__(k, v)
    for pname, dotted in list(run["params_from_config"].items()) + [
        ("sample_from_config", run["sample_from_config"])
    ]:
        node = cfg
        for part in dotted.split("."):
            assert isinstance(node, dict) and part in node, f"{pname}: config 키 {dotted} 가 없다"
            node = node[part]


def _plan_study(root: Path):
    """저장소 레시피 사본의 run study 계획 — 막힌 이유 [(코드, 문구)] (레시피 읽기·계획 어느 단계든)."""
    from pmodel_core import config as C
    from pmodel_core import recipe as R
    from pmodel_core import resolver

    try:
        b = R.load_bundle(C.load_settings(root))
        R.plan_stage(b, "holdout_ids", sample=None, limit=None, run_ids=["study"], accept_risk=None)
    except (R.RecipeError, resolver.RefError) as e:
        return [(x.code, x.message) for x in e.problems]
    return []  # 승인된 입력이 있어야 끝까지 가므로 빈 저장소에서는 항상 예외


def _repo_copy(tmp: Path, name: str) -> Path:
    root = tmp / name
    shutil.copytree(
        REPO / "recipes/police",
        root / "recipes/police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(
        REPO / "tools",
        root / "tools",
        ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc"),
    )
    (root / "pmodel.toml").write_text(
        'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "out"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    return root


def test_pb54_spine_plan_of_study_run_passes_recipe_checks(tmp_path):
    """저장소 레시피 사본(빈 출력 루트)에서 run study 계획 — 레시피·파라미터·역할 검사를 다 지나 첫 입력 해석(승인된 판 없음)에서 멈춘다.
    역할 이름·config 키·도구 선언이 어긋나면 그 앞에서 recipe_invalid 로 멈춘다."""
    probs = _plan_study(_repo_copy(tmp_path, "ok"))
    assert probs and {c for c, _ in probs} == {"ref_unresolved"}, (
        f"레시피 검사 단계에서 막힘: {probs[:3]}"
    )


def test_neg_pb54_spine_plan_rejects_old_role_names(tmp_path):
    """음성 대조: 레시피의 역할 이름을 옛 파라미터 이름(contains)으로 되돌리면 spine 계획이 recipe_invalid 로 멈춘다."""
    root = _repo_copy(tmp_path, "bad")
    f = root / "recipes/police/recipe.yaml"
    t = f.read_text(encoding="utf-8")
    old = '          registry_prior: "art://pbench/id-registry-v0@approved"'
    assert old in t
    f.write_text(t.replace(old, old.replace("registry_prior", "contains"), 1), encoding="utf-8")
    probs = _plan_study(root)
    assert probs and {c for c, _ in probs} == {"recipe_invalid"}, probs[:3]
    print("\n[음성 대조 잡힘] spine 계획:", probs[0][1][:160])


def check_old_param_names_refused(tmp: Path, *, src: Path | None = None) -> None:
    """새 이름(registry_prior·registry_eval)은 받고, 옛 이름(contains·disjoint_from)은 param_invalid."""
    out = prec_world(tmp, duty_specs())
    txt = P.ref(out, "ingest", "precedent-text")
    rc, _st, log = run_ids(
        out, base_params(text=[txt]), tmp / "run_pn_old", name="id-registry-v0", src=src
    )
    assert rc == 0, log[-400:]
    prior = P.ref(out, "pbench", "id-registry-v0")
    ev = write_qa(out, "evq", [qrec("evq", "1")], rights=EVAL_ONLY)
    rc, _st, log = run_ids(
        out,
        {"qa": [ev], "final_heldout_sources": [], "regroup_keys": ALL_KEYS},
        tmp / "run_pn_eval",
        name="id-registry-eval-v0",
        src=src,
    )
    assert rc == 0, log[-400:]
    evref = P.ref(out, "pbench", "id-registry-eval-v0")
    rc, _st, log = run_ids(
        out,
        base_params(text=[txt], registry_prior=prior, registry_eval=evref),
        tmp / "run_pn_new",
        name="id-registry-pn-new",
        src=src,
    )
    assert rc == 0, "새 이름(registry_prior·registry_eval)이 거부됨: " + log[-500:]
    for tag, extra in (("contains", {"contains": prior}), ("disjoint", {"disjoint_from": evref})):
        rc, st, log = run_ids(
            out,
            base_params(text=[txt], **extra),
            tmp / f"run_pn_{tag}",
            name=f"id-registry-pn-{tag}",
            src=src,
        )
        assert rc == 2 and (st or {}).get("error_type") == "param_invalid", (
            f"옛 이름 {tag} 가 거부되지 않음: rc={rc} {(st or {}).get('error_type')}"
        )


def test_pb54_old_parameter_names_refused_new_accepted(tmp_path):
    check_old_param_names_refused(tmp_path)


def test_neg_pb54_parameter_not_renamed(tmp_path):
    neg(
        check_old_param_names_refused,
        tmp_path,
        [("params.py", "    registry_prior: ArtRef | None =", "    contains: ArtRef | None =")],
        tmp_path,
    )


# ═══════════════════════════════════════════════════════════════════════════
# 판 4 §17.12 — 원천 사이 같은 사건·같은 지문 간선, 신뢰성 벤치 배선 — PB-55 ~ PB-66
#   계약 문안(pbench.md §17.12 ① ~ ⑪, ⑬)에서만 출발한다. 기대값은 아래 `o_*` 독립 읽기와 손으로 센 값이고 구현 함수는 부르지 않는다.
#   변이는 전부 「파일 끝 덧붙임」(구현 내부 줄 글자에 기대지 않음 — 모듈 함수 `build`·`read_inputs` 의 겉만 감싸고 기록 요약 칸
#   `case_nos`·`dup` 만 건드림). 변이 자리의 이름이 바뀌면 시험이 이름을 알리며 실패한다.
# ═══════════════════════════════════════════════════════════════════════════
LARGE = 1000  # 표본 크기 — 입력 전부가 표본에 듦(승인 없이 도는 표본 실행 — 보존 규칙은 전체 실행과 같음)
_CASE_NO = re.compile(
    r"\d{2,4}[가-힣]{1,5}\d{1,7}"
)  # 계약 §17.12 ②-2 「판 2 문서 쪽과 같은 정규식」


def _nfc_nospace(s: str | None) -> str:
    return "".join(unicodedata.normalize("NFC", s or "").split())


def o_link_court(s: str | None) -> str:
    """계약 §17.12 ②-1 의 독립 읽기 — NFC·공백 지움 → 약칭 넷 풀기 → 괄호 문자 지움 → 끝 「재판부」 지움. 빈 값 = 열쇠 없음."""
    c = _nfc_nospace(s)
    for a, b in (
        ("고법", "고등법원"),
        ("지법", "지방법원"),
        ("행법", "행정법원"),
        ("가법", "가정법원"),
    ):
        c = c.replace(a, b)
    return re.sub(r"재판부$", "", c.replace("(", "").replace(")", ""))


def o_link_nos(s: str | None) -> list[str]:
    """계약 §17.12 ②-2 — 공백 지운 뒤 사건번호 꼴을 전부(없으면 [])."""
    return _CASE_NO.findall(_nfc_nospace(s))


def o_link_keys(court: str | None, no: str | None) -> set[tuple[str, str]]:
    c = o_link_court(court)
    return {(c, n) for n in o_link_nos(no)} if c else set()


def o_unit_key(court: str | None, no: str) -> str:
    """단위 열쇠(1차 몫 해시 순의 재료 `<법원>|<사건번호 원문 정규화>`) — 법원은 NFC·공백 지움·고법·지법 풀기**만**(§17.12 ②, 약칭 행법·가법·괄호는 풀지 않음)."""
    c = _nfc_nospace(court).replace("고법", "고등법원").replace("지법", "지방법원")
    return f"{c}|{_nfc_nospace(no)}"


def o_case_order(seed: int, source: str, key: str) -> str:
    return sha(f"case:{seed}:{source}:{key}")


def lrec(
    source: str,
    item: str,
    *,
    court: str | None = "서울고등법원",
    case: str | None = None,
    fields: tuple[str, str] = ("courtNm", "caseNo"),
    excluded: bool = False,
    doc_id: str | None = None,
    src: dict | None = None,
    group: str | None = None,
) -> dict:
    """이음 시험용 문항 — crec 에 기록마다 제 묶음(원천 안 같은 group_id 로 이어지지 않게)을 붙임."""
    return crec(
        source,
        item,
        case=case,
        court=court or "",
        doc_id=doc_id,
        group=group or f"{source}:g:{item}",
        excluded=excluded,
        fields=fields,
        src=src,
    )


def rid(source: str, item: str) -> str:
    return f"record:qa:{source}:{item}"


def lk_run(
    out: Path,
    tmp: Path,
    tag: str,
    qas: list[dict],
    *,
    reserve: dict | None = None,
    src: Path | None = None,
    full: bool = False,
    **kw,
) -> tuple[int, dict | None, str, Path | None]:
    """도메인 문답만 입력으로 ids 를 돌림. full=False 이면 입력 전부가 표본에 드는 표본 실행(limit=LARGE), full=True 이면 승인(표본→전체)까지 거친 전체 실행.
    반환 = (rc, status, 로그, rc=0 일 때 산출물 디렉터리)."""
    p = base_params(qa_domain=qas, **kw)
    if reserve:
        p["qa_reserve"] = reserve
    if not full:
        p["limit"] = LARGE
    name = f"id-registry-lk-{tag}"
    rc, st, log = run_ids(out, p, tmp / f"run_lk_{tag}", name=name, src=src, approve=full)
    return rc, st, log, (latest(out, name) if rc == 0 else None)


def _plain_out(tmp: Path) -> Path:
    out = tmp / "o_lk" / "output"
    out.mkdir(parents=True)
    return out


# ── 변이(파일 끝 덧붙임) ──
MUT_EDGES_OFF = """
import dataclasses as _x_dc
_x_orig_build = build
def _x_strip(v):
    if isinstance(v, list) and v and all(isinstance(y, list) for y in v) and any(y and isinstance(y[0], DRec) for y in v):
        return [[_x_dc.replace(r, case_nos=(), dup=None) for r in y] for y in v]
    return v
def build(*a, **k):
    # 묶음을 짓는 쪽에서만 이음 열쇠를 지움 — 입력에서 읽은 기록(postcheck 가 보는 쪽)에는 열쇠가 그대로 있음
    return _x_orig_build(*[_x_strip(v) for v in a], **{kk: _x_strip(v) for kk, v in k.items()})
"""
MUT_CASE_EDGES_OFF = MUT_EDGES_OFF.replace("case_nos=(), dup=None", "case_nos=()")
MUT_HASH_EDGES_OFF = MUT_EDGES_OFF.replace("case_nos=(), dup=None", "dup=None")
MUT_DROP_PULLED_RECORD = """
_x_orig_build2 = build
def build(*a, **k):
    r = _x_orig_build2(*a, **k)
    pulled = sorted(u["unit_id"] for u in r.units if u["kind"] == "record" and u["reason"] == "group_closure")[:1]
    r.units = [u for u in r.units if u["unit_id"] not in pulled]
    return r
"""


def _qa_units_mut(body: str) -> str:
    return f"""
_x_orig_build3 = build
def build(*a, **k):
    r = _x_orig_build3(*a, **k)
    q = r.measures["pbench.qa_units"]
{body}
    return r
"""


def _failing(st: dict | None, item: str) -> list[dict]:
    return [f for f in _failures(st) if f.get("item") == item]


# ═════════════════ PB-55 — 원천 사이 같은 사건(16쌍 꼴) ═════════════════
A_COURT = "서울고등법원"


def world55(tmp: Path) -> tuple[Path, list[dict]]:
    """원천 A(019 꼴 courtNm·caseNo — 병합 사건번호)·원천 B(형사법 꼴 courtName·caseNum), 판례 원문 없음."""
    out = _plain_out(tmp)
    a = [
        lrec("lka", "a1", court=A_COURT, case="2019나1234,2019나5678(병합)"),
        lrec("lka", "a2", court=A_COURT, case="2019나1234,2019나5678(병합)"),
        lrec("lka", "a3", court="서울중앙지방법원", case="2019가합7001"),  # 대조: 이어지는 곳 없음
    ]
    b = [
        lrec("lkb", "b1", court=A_COURT, case="2019나5678", fields=CRIM),  # 병합의 둘째 번호만 겹침
        lrec("lkb", "b2", court=A_COURT, case="2019나1234", fields=CRIM),  # 첫째 번호만 겹침
        lrec("lkb", "b3", court=A_COURT, case="2019나8888", fields=CRIM),  # 번호가 다름
        lrec(
            "lkb", "b4", court="서울중앙지방법원", case="2019나5678", fields=CRIM
        ),  # 번호만 같고 법원이 다름
        lrec("lkb", "b5", court="", case="2019나5678", fields=CRIM),  # 법원이 비어 있음
    ]
    return out, [write_qa(out, "lka", a), write_qa(out, "lkb", b)]


def check_pb55(tmp: Path, *, src: Path | None = None, full: bool = False) -> None:
    out, qas = world55(tmp)
    rc, st, log, d = lk_run(
        out, tmp, "55", qas, reserve={"lka": {"target_items": 999}}, src=src, full=full
    )
    assert rc == 0, (
        f"실행 실패(이음 간선 빠짐이면 pbench.record_links_one_side): {_failures(st)} {log[-300:]}"
    )
    nu = units_of(d)
    ga = {nu[rid("lka", i)]["group_id"] for i in ("a1", "a2")}
    assert len(ga) == 1, "한 사건의 두 문항이 갈라졌다"
    for i in ("a1", "a2", "a3"):
        assert nu[rid("lka", i)]["reason"] == "case_reserve", i
    for i in ("b1", "b2"):
        u = nu.get(rid("lkb", i))
        assert u is not None, (
            f"{i}: 원천 사이 같은 사건(병합 번호 하나만 겹침)인데 보존되지 않음 — 학습으로 새는 쌍"
        )
        assert u["reason"] == "group_closure", (i, u["reason"])
        assert u["train_policy"] == "exclude_item" and u["source"] == "lkb", u
        assert u["group_id"] in ga, f"{i}: 같은 사건인데 같은 묶음이 아님"
    for i, why in (
        ("b3", "번호가 다른 기록"),
        ("b4", "번호만 같고 법원이 다른 기록"),
        ("b5", "법원이 빈 기록"),
    ):
        assert rid("lkb", i) not in nu, f"{i}: {why}이 보존됨(거짓 양성)"
    assert nu[rid("lka", "a3")]["group_id"] not in ga


def test_pb55_cross_source_same_case_closes_the_pair(tmp_path):
    check_pb55(tmp_path)


def test_pb55_cross_source_same_case_closes_the_pair_full_run(tmp_path):
    check_pb55(tmp_path, full=True)


def test_neg_pb55_edges_off_loses_the_pair(tmp_path):
    neg(check_pb55, tmp_path, [("study.py", APPEND, MUT_EDGES_OFF)], tmp_path)


def test_neg_pb55_case_edges_off_loses_the_pair(tmp_path):
    neg(check_pb55, tmp_path, [("study.py", APPEND, MUT_CASE_EDGES_OFF)], tmp_path)


def _no_text_leak(blob: str) -> None:
    assert "가상기출문항센티널" not in blob, "문항 글이 실패 문구에 있다"
    for n in ("2019나1234", "2019나5678", "2019나8888", "2019나7001"):
        assert n not in blob, f"사건번호 원문 {n} 이 실패 문구에 있다"
    assert not re.search(r"sha256:[0-9a-f]{16}|[0-9a-f]{40}", blob), "해시 값이 실패 문구에 있다"


def test_pb55_postcheck_catches_dropped_edges_and_leaves_no_manifest(tmp_path):
    """간선을 끈 빌드(묶음 짓는 쪽만) 의 산출은 pbench.record_links_one_side 로 실패 — pbench.groups_recheck(같은 코드로 다시 짓기)는 못 보는 빠짐."""
    out, qas = world55(tmp_path)
    src = mutated_src(tmp_path, [("study.py", APPEND, MUT_EDGES_OFF)])
    rc, st, log, _d = lk_run(
        out, tmp_path, "55m", qas, reserve={"lka": {"target_items": 999}}, src=src
    )
    assert rc != 0, "이음 간선이 빠진 산출이 통과함"
    fs = _failing(st, "pbench.record_links_one_side")
    assert fs and all(f.get("error") == "postcheck_failed" for f in fs), (_failures(st), log[-400:])
    assert not artifact_dirs(out, "pbench", "id-registry-lk-55m"), (
        "실패한 실행이 산출물(manifest)을 남김"
    )
    msg = json.dumps(fs, ensure_ascii=False)
    _no_text_leak(msg + log)
    assert "lka" in msg and "lkb" in msg, f"원천 쌍이 문구에 없다: {msg[:300]}"
    print("\n[PB-55 postcheck 실패]", fs[0].get("error"), msg[:200])


def test_neg_pb55_without_the_postcheck_the_broken_output_passes(tmp_path):
    """음성 대조(방어선 확인) — 간선을 끈 빌드 + 새 postcheck 를 끈 소스는 빠진 쌍을 그대로 통과시킨다.
    곧 위 시험(실패 확인)이 보는 것은 pbench.record_links_one_side 하나이고, pbench.groups_recheck 등 다른 검사는 이 빠짐을 못 잡는다."""
    src = mutated_src(
        tmp_path,
        [
            ("study.py", APPEND, MUT_EDGES_OFF),
            ("study.py", APPEND, "def link_split_problems(*a, **k):\n    return []\n"),
        ],
    )
    out, qas = world55(tmp_path)
    rc, st, log, d = lk_run(
        out, tmp_path, "55n", qas, reserve={"lka": {"target_items": 999}}, src=src
    )
    assert rc == 0 and d is not None, (
        f"새 postcheck 를 꺼도 실패한다 — 다른 검사가 막고 있음: {_failures(st)} {log[-200:]}"
    )
    assert rid("lkb", "b1") not in units_of(d), "간선을 껐는데 B 가 보존됨 — 변이가 작동하지 않았다"


# ═════════════════ PB-56 — 정규화 양성·음성 ═════════════════
def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


# (이름, A 법원, A 사건번호, B 법원, B 사건번호, 이어져야 함, A 칸 이름) — {n}·{m}·{k} 는 쌍마다 겹치지 않는 번호
PAIRS: list[tuple] = [
    ("공백 섞인 번호", "서울고등법원", "2019나{n}", "서울고등법원", "2019 나 {n}", True),
    ("법원 공백", "서울 고등 법원", "2019나{n}", "서울고등법원", "2019나{n}", True),
    ("행법 ↔ 행정법원", "서울행정법원", "2019구합{n}", "서울행법", "2019구합{n}", True),
    ("가법 ↔ 가정법원", "서울가정법원", "2019드합{n}", "서울가법", "2019드합{n}", True),
    ("고법 ↔ 고등법원", "서울고등법원", "2019나{n}", "서울고법", "2019나{n}", True),
    ("지법 ↔ 지방법원", "수원지방법원", "2019가합{n}", "수원지법", "2019가합{n}", True),
    (
        "원외재판부 괄호 ↔ 붙여씀",
        "부산고등법원(창원)",
        "2019나{n}",
        "부산고등법원창원",
        "2019나{n}",
        True,
    ),
    (
        "원외재판부 괄호 ↔ 재판부",
        "부산고등법원(창원)",
        "2019나{n}",
        "부산고등법원창원재판부",
        "2019나{n}",
        True,
    ),
    (
        "원외재판부 괄호재판부 ↔ 공백",
        "부산고등법원(창원)재판부",
        "2019나{n}",
        "부산고등법원 창원",
        "2019나{n}",
        True,
    ),
    (
        "병합 — 앞 번호만 겹침",
        "서울고등법원",
        "2019나{n},2019나{m}(병합)",
        "서울고등법원",
        "2019나{n}",
        True,
    ),
    (
        "병합 — 뒤 번호만 겹침",
        "서울고등법원",
        "2019나{n},2019나{m}(병합)",
        "서울고등법원",
        "2019나{m}",
        True,
    ),
    (
        "병합 둘 다 여럿 — 가운데 하나만 겹침",
        "서울고등법원",
        "2019나{n},2019나{m}",
        "서울고등법원",
        "2019나{m},2019나{k}",
        True,
    ),
    (
        "약칭과 병합이 함께",
        "서울행법",
        "2019구합{n},2019구합{m}",
        "서울행정법원",
        "2019구합{m}",
        True,
    ),
    (
        "같은 번호·다른 법원(대구·울산)",
        "대구지방법원",
        "2019가합{n}",
        "울산지방법원",
        "2019가합{n}",
        False,
    ),
    ("같은 번호·고법 ↔ 지법", "대구고법", "2019나{n}", "대구지법", "2019나{n}", False),
    ("B 법원이 빔", "서울고등법원", "2019나{n}", "", "2019나{n}", False),
    ("둘 다 법원이 빔", "", "2019나{n}", "", "2019나{n}", False),
    (
        "사건번호 꼴 없음(…호)",
        "국민권익위원회",
        "제2019-{n}호",
        "국민권익위원회",
        "제2019-{n}호",
        False,
    ),
    ("번호 앞부분만 같음", "서울고등법원", "2019나{n}", "서울고등법원", "2019나{n}5", False),
    ("사건 부호가 다름", "서울고등법원", "2019나{n}", "서울고등법원", "2019다{n}", False),
    ("번호가 다름", "서울고등법원", "2019나{n}", "서울고등법원", "2019나{m}", False),
]


def _pair_text(s: str, n: int, m: int, k: int) -> str:
    return s.replace("{n}", str(n)).replace("{m}", str(m)).replace("{k}", str(k))


def _pair_nums(i: int) -> tuple[int, int, int]:
    return 4000 + 3 * i, 4001 + 3 * i, 4002 + 3 * i


def test_pb56_oracle_selftest():
    """손으로 붙인 「이어져야 함」 표지가 이 파일의 독립 읽기(계약 §17.12 ②)와 같다 — 표 자체가 틀리지 않았음을 먼저 본다."""
    for i, (name, ca, na, cb, nb, linked) in enumerate(PAIRS):
        n, m, k = _pair_nums(i)
        ka = o_link_keys(ca, _pair_text(na, n, m, k))
        kb = o_link_keys(cb, _pair_text(nb, n, m, k))
        assert bool(ka & kb) is linked, (name, ka, kb)
    assert o_link_nos("2019나1234,2019나5678(병합)") == ["2019나1234", "2019나5678"]
    assert (
        o_link_court("부산고등법원(창원)재판부")
        == o_link_court("부산고등법원 창원")
        == "부산고등법원창원"
    )
    assert o_link_nos("제2019-4050호") == []


def check_pb56(tmp: Path, *, src: Path | None = None) -> None:
    out = _plain_out(tmp)
    ra, rb = [], []
    for i, (_name, ca, na, cb, nb, _linked) in enumerate(PAIRS):
        n, m, k = _pair_nums(i)
        fa = CRIM if i % 2 else ("courtNm", "caseNo")  # 칸 이름도 섞음(형사법 꼴 ↔ 019 꼴)
        ra.append(lrec("na", f"p{i:02d}a", court=ca, case=_pair_text(na, n, m, k), fields=fa))
        rb.append(lrec("nb", f"p{i:02d}b", court=cb, case=_pair_text(nb, n, m, k)))
    # precedId 만 있는 기록 — A 의 번호 문자열과 같은 값을 가졌어도 잇지 않음(칸 이름이 사건번호가 아님)
    ra.append(lrec("na", "pidA", court="서울고등법원", case="2019나9901"))
    rb.append(lrec("nb", "pidB", court=None, case=None, src={"precedId": "2019나9901"}))
    qas = [write_qa(out, "na", ra), write_qa(out, "nb", rb)]
    rc, st, log, d = lk_run(out, tmp, "56", qas, reserve={"na": {"target_items": 9999}}, src=src)
    assert rc == 0, f"{_failures(st)} {log[-300:]}"
    nu = units_of(d)
    assert all(rid("na", r["id"].split(":")[-1]) in nu for r in ra), "A 쪽(1차 몫 전부)이 빠짐"
    for i, (name, _ca, _na, _cb, _nb, linked) in enumerate(PAIRS):
        ua, ub = nu[rid("na", f"p{i:02d}a")], nu.get(rid("nb", f"p{i:02d}b"))
        if linked:
            assert ub is not None, f"이어져야 하는데 안 이어짐: {name}"
            assert ub["group_id"] == ua["group_id"] and ub["reason"] == "group_closure", (name, ub)
        else:
            assert ub is None, f"잇지 않아야 하는데 이어짐(거짓 양성): {name}"
    assert rid("nb", "pidB") not in nu, "precedId 만 있는 기록이 이어짐(단위만이어야 함)"


def test_pb56_normalization_positive_and_negative(tmp_path):
    check_pb56(tmp_path)


# 정규화 한 규칙씩 끈 변이 — 표의 어느 줄이 그 규칙을 보는지(각각 같은 시험이 잡아야 함). NFC 단계는 입력 경계 검사(text.nfc)가 NFC 아닌 글을 먼저
# 막아 입력으로는 닿지 않으므로(아래 test_pb56_nfd_input_is_refused_at_the_boundary) 변이로 만들지 않는다.
LINK_COURT_RULES_OFF = (
    "no_abbrev_haeng",
    "no_abbrev_ga",
    "no_paren_strip",
    "no_tail_strip",
    "no_nospace",
)


def _mut_link_court(off: str) -> str:
    """독립 읽기(o_link_court)와 같은 규칙에서 한 규칙만 뺀 이음 법원 함수를 모듈 끝에서 다시 정의(이름 = link_court)한다."""
    abbr = [("고법", "고등법원"), ("지법", "지방법원"), ("행법", "행정법원"), ("가법", "가정법원")]
    if off == "no_abbrev_haeng":
        abbr = [x for x in abbr if x[0] != "행법"]
    if off == "no_abbrev_ga":
        abbr = [x for x in abbr if x[0] != "가법"]
    paren = "c" if off == "no_paren_strip" else 'c.replace("(", "").replace(")", "")'
    tail = paren if off == "no_tail_strip" else f'_x_re.sub(r"재판부$", "", {paren})'
    nospace = "c = c" if off == "no_nospace" else 'c = "".join(c.split())'
    return (
        "import re as _x_re\nimport unicodedata as _x_ud\n"
        "def link_court(s):\n"
        "    c = _x_ud.normalize('NFC', s or '')\n"
        f"    {nospace}\n"
        f"    for a, b in {abbr!r}:\n        c = c.replace(a, b)\n"
        f"    return {tail}\n"
    )


def test_pb56_nfd_input_is_refused_at_the_boundary(tmp_path):
    """NFD 글이 입력에 오면 이음 정규화 앞에서 입력 경계 검사가 input_invalid 로 막는다 — 조용히 안 이어지는 길이 없음."""
    out = _plain_out(tmp_path)
    qa = write_qa(out, "nd", [lrec("nd", "x1", court=_nfd("서울고등법원"), case="2019나9777")])
    rc, st, _log, _d = lk_run(out, tmp_path, "56nfd", [qa])
    assert rc != 0 and (st or {}).get("error_type") == "input_invalid", (rc, st)


@pytest.mark.parametrize("rule", LINK_COURT_RULES_OFF)
def test_neg_pb56_one_rule_off(tmp_path, rule):
    neg(check_pb56, tmp_path, [("study.py", APPEND, _mut_link_court(rule))], tmp_path)


def test_neg_pb56_court_not_in_key(tmp_path):
    """법원을 열쇠에 두지 않고 번호만으로 이으면(실측 412 건 가운데 292 건이 다른 법원) 거짓 양성 — 같은 시험이 잡는다."""
    mut = (
        "def link_court(s):\n"
        "    return 'x' if (s or '').strip() or True else ''\n"  # 모든 법원을 같은 값으로 = 번호만으로 이음(빈 법원 규칙도 무시)
    )
    neg(check_pb56, tmp_path, [("study.py", APPEND, mut)], tmp_path)


def test_neg_pb56_empty_court_links(tmp_path):
    """법원이 비어도 이으면(빈 법원끼리·번호만) 거짓 양성 — 빈 값이 열쇠가 되는 변이."""
    mut = "_x_orig_lc = link_court\ndef link_court(s):\n    return _x_orig_lc(s) or 'x_empty'\n"
    neg(check_pb56, tmp_path, [("study.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-57 — 1차 몫 불변(간선은 고른 뒤 묶음 닫기에서만 작용) ═════════════════
# (법원, 사건번호) — 같은 이음 열쇠인데 단위 열쇠가 다른 쌍(약칭·괄호)과 홀로인 단위가 섞임. 단위마다 문항 둘.
PRIMARY_UNITS: list[tuple[str, str]] = [
    ("서울행법", "2019구합100"),
    ("서울행정법원", "2019구합100"),  # ↔ 위와 같은 이음 열쇠, 단위 열쇠는 다름
    ("서울가법", "2019드합200"),
    ("서울가정법원", "2019드합200"),  # 같은 이음 열쇠, 단위 열쇠는 다름
    ("부산고등법원(창원)", "2019나300"),
    ("부산고등법원창원재판부", "2019나300"),  # 같은 이음 열쇠, 단위 열쇠는 다름
    ("대구고법", "2019나400"),
    ("서울고등법원", "2019나401"),
    ("수원지법", "2019가합500"),
    ("대법원", "2019도600"),
    ("대법원", "2019도601"),
    ("서울 중앙 지방법원", "2019가단700"),
]
PRIMARY_TARGET = 7


def _primary_rows() -> list[dict]:
    rows = []
    for u, (court, no) in enumerate(PRIMARY_UNITS):
        for j in range(2):
            rows.append(lrec("pa", f"u{u:02d}-{j}", court=court, case=no))
    return rows


def o_primary(seed: int, source: str, rows: list[dict], target: int) -> list[str]:
    """계약 §17.11 ① 의 독립 계산 — 단위 열쇠의 sha256("case:<seed>:<원천>:<단위 열쇠>") 순으로 셈이 1 이상인 단위를 열고 셈 합이 목표에 닿으면 멈춤. 반환 = 연 단위의 기록 id."""
    units: dict[str, list[dict]] = {}
    for r in rows:
        s = r["metadata"]["src"]
        units.setdefault(o_unit_key(s["courtNm"], s["caseNo"]), []).append(r)
    got, picked = 0, []
    for k in sorted(units, key=lambda k: (o_case_order(seed, source, k), k)):
        if got >= target:
            break
        n = sum(not r["triage"]["exclude_reason"] for r in units[k])
        if n == 0:
            continue
        picked += [r["id"] for r in units[k]]
        got += n
    return picked


def o_closure(rows: list[dict], primary: set[str]) -> set[str]:
    """이음 열쇠(법원, 번호)로 이은 연결 성분 가운데 1차 몫 기록이 든 성분의 기록 전부."""
    parent = {r["id"]: r["id"] for r in rows}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    first: dict[tuple[str, str], str] = {}
    for r in rows:
        s = r["metadata"]["src"]
        for k in o_link_keys(s.get("courtNm"), s.get("caseNo")):
            if k in first:
                parent[find(first[k])] = find(r["id"])
            else:
                first[k] = r["id"]
    roots = {find(i) for i in primary}
    return {r["id"] for r in rows if find(r["id"]) in roots}


def _seeds_with_pulled() -> list[int]:
    rows = _primary_rows()
    ok = []
    for seed in range(40):
        p = set(o_primary(seed, "pa", rows, PRIMARY_TARGET))
        if o_closure(rows, p) - p:
            ok.append(seed)
        if len(ok) == 3:
            break
    return ok


def check_pb57(tmp: Path, *, src: Path | None = None) -> None:
    rows = _primary_rows()
    seeds = _seeds_with_pulled()
    assert len(seeds) == 3, "이 합성에서 끌려오는 기록이 생기는 시드를 찾지 못함"
    out = _plain_out(tmp)
    qa = write_qa(out, "pa", rows)
    no_case = [k for k in ALL_KEYS if k != "case_key"]
    for seed in seeds:
        exp_primary = set(o_primary(seed, "pa", rows, PRIMARY_TARGET))
        exp_all = o_closure(rows, exp_primary)
        res = {}
        for tag, keys in (("edge", ALL_KEYS), ("noedge", no_case)):
            rc, st, log, d = lk_run(
                out,
                tmp,
                f"57{tag}{seed}",
                [qa],
                reserve={"pa": {"target_items": PRIMARY_TARGET}},
                src=src,
                seed=seed,
                regroup_keys=keys,
            )
            assert rc == 0, (tag, seed, _failures(st), log[-300:])
            nu = units_of(d)
            prim = {
                u["doc_id"]
                for u in nu.values()
                if u["kind"] == "record" and u["reason"] in ("case_reserve", "doc_reserve")
            }
            allres = {u["doc_id"] for u in nu.values() if u["kind"] == "record"}
            m = measures_of(d)["pbench.qa_units"]["by_source"]["pa"]
            res[tag] = (prim, allres, m)
        for tag in ("edge", "noedge"):
            prim, allres, m = res[tag]
            assert prim == exp_primary, f"{tag} 시드 {seed}: 1차 몫이 해시 순 독립 계산과 다름"
            assert m["counted_primary"] == len(exp_primary), (tag, seed, m)
        assert res["edge"][0] == res["noedge"][0], "간선이 1차 몫 기록 집합을 바꿈"
        assert res["noedge"][1] == exp_primary, (
            f"시드 {seed}: 간선 없는 빌드가 1차 몫 밖 기록을 보존"
        )
        assert res["edge"][1] == exp_all, (
            f"시드 {seed}: 묶음 닫기 결과가 독립 연결 성분 계산과 다름"
            f" — 빠짐 {sorted(exp_all - res['edge'][1])[:3]} 넘침 {sorted(res['edge'][1] - exp_all)[:3]}"
        )
        pulled = res["edge"][1] - exp_primary
        assert pulled, "끌려온 기록이 없다 — 시험 입력이 간선을 쓰지 않음"
        nu = units_of(latest(out, f"id-registry-lk-57edge{seed}"))
        assert all(nu[f"record:{i}"]["reason"] == "group_closure" for i in pulled)
        assert (
            res["edge"][2]["counted_reserved"] == len(exp_all) >= res["edge"][2]["counted_primary"]
        )


def test_pb57_primary_share_unchanged_by_edges(tmp_path):
    check_pb57(tmp_path)


def test_neg_pb57_edges_off_closure_missing(tmp_path):
    neg(check_pb57, tmp_path, [("study.py", APPEND, MUT_CASE_EDGES_OFF)], tmp_path)


def test_neg_pb57_unit_key_uses_link_court(tmp_path):
    """약칭 풀기를 단위 열쇠에 넣은 변이(해시 순서가 바뀜) — 1차 몫이 독립 계산과 달라져 잡힌다."""
    mut = """
_x_orig_summarize = summarize
def summarize(rec, *a, **k):
    r = _x_orig_summarize(rec, *a, **k)
    if r.unit_kind == "case" and r.case_court:
        raw = r.unit_key.split("|", 1)[1]
        r.unit_key = f"{r.case_court}|{raw}"
    return r
"""
    neg(check_pb57, tmp_path, [("study.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-58 — 옛 판 불변(v0 text 전용·eval qa 전용) ═════════════════
def check_pb58(tmp: Path, fresh: Path, *, src: Path | None = None) -> None:
    """PB-47 의 바이트·params 해시·옛 measure 값 대조에 더해, 이름 있는 단언: eval 의 qa_units 는 옛 칸 집합 그대로(새 칸 없음)이고
    cross_source_edges 는 잰 값(정수)·keys_not_applied 는 옛 값, text 전용 v0 는 qa_units 가 없음."""
    outs = check_compat_bytes(tmp, fresh, src=src)
    base, new = outs[("eval", "base")][3], outs[("eval", "new")][3]
    qb, qn = base["pbench.qa_units"], new["pbench.qa_units"]
    assert set(qn) == set(qb), (
        f"eval 의 qa_units 칸이 바뀜: 새 {sorted(set(qn) - set(qb))} 빠짐 {sorted(set(qb) - set(qn))}"
    )
    assert (
        isinstance(qn["cross_source_edges"], int)
        and qn["cross_source_edges"] == qb["cross_source_edges"]
    ), "eval 의 cross_source_edges 는 잰 값(정수) 그대로여야 함 — null 이 되면 안 됨"
    assert qn["keys_not_applied"] == qb["keys_not_applied"], "eval 의 keys_not_applied 가 바뀜"
    assert not {
        "counted_primary",
        "cross_source_case_edges",
        "same_source_case_edges",
        "passage_record_edges",
    } & set(qn), "도메인 입력이 없는 run 에 새 칸"
    assert all("counted_primary" not in v for v in (qn.get("by_source") or {}).values())
    assert outs[("wiring", "new")][3].get("pbench.qa_units") == outs[("wiring", "base")][3].get(
        "pbench.qa_units"
    )


def test_pb58_old_runs_unchanged(tmp_path, fresh):
    check_pb58(tmp_path, fresh)


@pytest.mark.parametrize(
    "body",
    [
        'q["cross_source_case_edges"] = 0',
        'q["cross_source_edges"] = None',
        'q["counted_primary"] = 0',
    ],
    ids=["new_cell_in_eval", "eval_cross_edges_null", "other_new_cell"],
)
def test_neg_pb58_old_run_changed(tmp_path, fresh, body):
    mut = f"""
_x_orig_ub = build
def build(*a, **k):
    r = _x_orig_ub(*a, **k)
    q = r.measures.get("pbench.qa_units")
    if isinstance(q, dict):
{chr(10).join("        " + ln for ln in body.splitlines())}
    return r
"""
    neg(check_pb58, tmp_path, [("units.py", APPEND, mut)], tmp_path, fresh)


# ═════════════════ 지문 합성 상류(PB-59·60·61) ═════════════════
def multi_prec_world(tmp: Path, spec_lists: list[list[dict]]) -> tuple[Path, list[dict]]:
    """서로 다른 판례 문서 산출물 여럿(지문 문서의 부모 text) — 첫 산출물의 출력 루트에 나머지 산출물(조상 포함)을 합침. 반환 = (출력 루트, text 참조들)."""
    outs, refs = [], []
    for i, specs in enumerate(spec_lists):
        w = tmp / f"mpw{i}"
        w.mkdir()
        o = prec_world(w, specs)
        outs.append(o)
        refs.append(P.ref(o, "ingest", "precedent-text"))
    base = outs[0]
    for other in outs[1:]:
        for d in sorted(other.glob("*/*/*")):
            dst = base / d.relative_to(other)
            if d.is_dir() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(d, dst)
    assert len({r["content_id"] for r in refs}) == len(refs)
    return base, refs


def passage_world(tmp: Path) -> tuple[Path, list[dict], dict]:
    """지문 문서(판례 원문 모양) 다섯 — 산출물 둘(TA·TB)에 나눠 담음.
    TA: P1(본문 H1)·P2(본문 H2, 제외 표시) / TB: P3(본문 H1)·P4(본문 H2, 제외 표시)·P5(홀로). 각 산출물에 본문이 같은 쌍둥이(미참조)가 있어야 상류가 dup_group 을 붙인다.
    QA 원천 ps1 → r1:P1·r2:P2, ps2 → r3:P3·r4:P4·r5:P5. text 입력은 주지 않음(해시가 text 입력에 없어도 이어져야 함)."""

    def spec(no: int, body: str, *, exclude: bool = False, same: bool = True) -> dict:
        return {
            "no": no,
            "case": f"2020다{no - 700000}",
            "date": 20200301,
            "same_body": same,
            "body": body,
            "exclude": exclude,
        }

    out, (ta, tb) = multi_prec_world(
        tmp,
        [
            [  # 산출물 안에 같은 본문의 쌍둥이를 둠 — 상류가 dup_group 을 붙이는 것은 한 산출물 안에서 본문이 같은 문서뿐
                spec(780001, "동일 지문 하나."),
                spec(780006, "동일 지문 하나."),
                spec(780002, "동일 지문 둘.", exclude=True),
                spec(780007, "동일 지문 둘.", exclude=True),
            ],
            [
                spec(780003, "동일 지문 하나."),
                spec(780008, "동일 지문 하나."),
                spec(780004, "동일 지문 둘.", exclude=True),
                spec(780009, "동일 지문 둘.", exclude=True),
                spec(780005, "홀로 지문.", same=False),
            ],
        ],
    )
    ps1 = write_qa(
        out,
        "ps1",
        [
            qrec("ps1", "r1", doc_id="prec:780001", group="ps1:g1"),
            qrec("ps1", "r2", doc_id="prec:780002", group="ps1:g2"),
        ],
        text_cids=(ta["content_id"],),
    )
    ps2 = write_qa(
        out,
        "ps2",
        [
            qrec("ps2", "r3", doc_id="prec:780003", group="ps2:g3"),
            qrec("ps2", "r4", doc_id="prec:780004", group="ps2:g4"),
            qrec("ps2", "r5", doc_id="prec:780005", group="ps2:g5"),
        ],
        text_cids=(tb["content_id"],),
    )
    return out, [ps1, ps2], {"ta": ta, "tb": tb}


# ═════════════════ PB-61 — 같은 지문 간선(문항 ↔ 문항) · PB-60 의 지문 쪽 ═════════════════
def check_pb61(tmp: Path, *, src: Path | None = None) -> None:
    out, qas, _ = passage_world(tmp)
    rc, st, log, d = lk_run(out, tmp, "61", qas, reserve={"ps1": {"target_items": 999}}, src=src)
    assert rc == 0, f"{_failures(st)} {log[-300:]}"
    nu = units_of(d)
    for i in ("r1", "r2"):
        assert nu[rid("ps1", i)]["reason"] == "doc_reserve", i
    u3 = nu.get(rid("ps2", "r3"))
    assert u3 is not None, (
        "다른 원천·다른 문서 id 의 같은 지문 문항이 보존되지 않음(text 입력에 해시가 없어도 이어져야 함)"
    )
    assert u3["reason"] == "group_closure" and u3["train_policy"] == "exclude_item", u3
    assert u3["group_id"] == nu[rid("ps1", "r1")]["group_id"], "같은 지문인데 같은 묶음이 아님"
    assert rid("ps2", "r4") not in nu, (
        "제외 표시가 있는 지문 문서의 해시로 이어짐(빈·틀 본문의 거짓 양성)"
    )
    assert rid("ps2", "r5") not in nu, "지문이 홀로인 문항이 보존됨"
    assert nu[rid("ps1", "r2")]["group_id"] != u3["group_id"], "제외 지문 쪽 문항이 같은 묶음에 듦"
    q = measures_of(d)["pbench.qa_units"]
    assert q["keys_not_applied"] == ["question_near_dup"], q["keys_not_applied"]
    assert q["passage_record_edges"] == 1, (
        f"같은 지문 간선 1(제외 문서 쌍은 셈에 들지 않음): {q.get('passage_record_edges')!r}"
    )
    # 대조: context_hash 를 묶음 키에서 빼면 이어지지 않음(간선은 그 키를 쓸 때만) — 같은 입력
    rc, st, log, d2 = lk_run(
        out,
        tmp,
        "61off",
        qas,
        reserve={"ps1": {"target_items": 999}},
        src=src,
        regroup_keys=[k for k in ALL_KEYS if k != "context_hash"],
    )
    assert rc == 0, log[-300:]
    assert rid("ps2", "r3") not in units_of(d2), "context_hash 를 쓰지 않는데 지문 간선이 만들어짐"


def test_pb61_same_passage_edge_across_sources(tmp_path):
    check_pb61(tmp_path)


def test_neg_pb61_passage_edges_never_made(tmp_path):
    neg(check_pb61, tmp_path, [("study.py", APPEND, MUT_DUP_NEVER_READ)], tmp_path)


def test_neg_pb61_excluded_document_makes_an_edge(tmp_path):
    neg(check_pb61, tmp_path, [("study.py", APPEND, MUT_DUP_IGNORES_EXCLUSION)], tmp_path)


def test_neg_pb61_edge_dropped_in_build_only_is_a_postcheck_failure(tmp_path):
    """묶음 짓는 쪽만 지문 간선을 빼면 pbench.record_links_one_side 가 지문 해시 열쇠로 잡고, 문구에 해시 값이 없다."""
    out, qas, _ = passage_world(tmp_path)
    src = mutated_src(tmp_path, [("study.py", APPEND, MUT_HASH_EDGES_OFF)])
    rc, st, log, _d = lk_run(
        out, tmp_path, "61m", qas, reserve={"ps1": {"target_items": 999}}, src=src
    )
    assert rc != 0, "지문 간선이 빠진 산출이 통과함"
    fs = _failing(st, "pbench.record_links_one_side")
    assert fs, (_failures(st), log[-300:])
    msg = json.dumps(fs, ensure_ascii=False)
    assert not re.search(r"sha256:|[0-9a-f]{32}", msg), "해시 값이 실패 문구에 있다"
    assert "ps1" in msg and "ps2" in msg, msg[:300]
    assert not artifact_dirs(out, "pbench", "id-registry-lk-61m")


# ═════════════════ PB-60 — 제외 표시 ═════════════════
def check_pb60(tmp: Path, *, src: Path | None = None) -> None:
    out = _plain_out(tmp)
    xa = [
        lrec("xa", "x1", case="2019나7001", excluded=True),  # 제외 표시 — 그래도 사건 간선은 만듦
        lrec("xa", "x2", case="2019나7002"),  # 대조: 제외 표시 없음
        lrec("xa", "x3", case="2019나7003"),  # 이어지는 곳 없음
    ]
    xb = [
        lrec("xb", "y1", case="2019나7001"),
        lrec("xb", "y2", case="2019나7002", excluded=True),  # 1차 몫에 든 쪽이 제외 표시를 가져도
        lrec("xb", "y3", case="2019나7002"),  # (y2 의 단위가 셈 1 이상이어야 1차 몫이 연다)
    ]
    qas = [write_qa(out, "xa", xa), write_qa(out, "xb", xb)]
    rc, st, log, d = lk_run(out, tmp, "60", qas, reserve={"xb": {"target_items": 999}}, src=src)
    assert rc == 0, f"{_failures(st)} {log[-300:]}"
    nu = units_of(d)
    g = {i: nu[rid("xb", i)]["group_id"] for i in ("y1", "y2")}
    for i, partner in (("x1", "y1"), ("x2", "y2")):
        u = nu.get(rid("xa", i))
        assert u is not None, f"{i}: 사건 열쇠가 같은데 보존되지 않음(제외 표시 여부와 무관해야 함)"
        assert u["reason"] == "group_closure" and u["group_id"] == g[partner], (i, u)
    assert rid("xa", "x3") not in nu
    m = measures_of(d)["pbench.qa_units"]["by_source"]
    # 셈에는 들지 않음 — x1 은 제외 표시라 셈 대상이 아님(보존돼도 counted_reserved 에 안 오름)
    assert m["xa"]["records"] == 3 and m["xa"]["excluded"] == 1, m["xa"]
    assert m["xa"]["counted_records"] == 2 and m["xa"]["counted_reserved"] == 1, m["xa"]
    assert m["xb"]["counted_records"] == 2 and m["xb"]["counted_primary"] == 2, m["xb"]


def test_pb60_excluded_records_link_by_case_but_do_not_count(tmp_path):
    check_pb60(tmp_path)


def test_neg_pb60_excluded_records_skipped_for_edges(tmp_path):
    """제외 표시 기록을 사건 간선에서 빼는 변이 — 같은 시험이 잡는다."""
    mut = """
_x_orig_build4 = build
import dataclasses as _x_dc4
def build(*a, **k):
    def strip(v):
        if isinstance(v, list) and v and all(isinstance(y, list) for y in v) and any(y and isinstance(y[0], DRec) for y in v):
            return [[_x_dc4.replace(r, case_nos=()) if r.excluded else r for r in y] for y in v]
        return v
    return _x_orig_build4(*[strip(v) for v in a], **{kk: strip(v) for kk, v in k.items()})
"""
    neg(check_pb60, tmp_path, [("study.py", APPEND, mut)], tmp_path)


def test_neg_pb60_excluded_counted(tmp_path):
    mut = _qa_units_mut(
        '    for v in q["by_source"].values():\n        v["counted_reserved"] += v["excluded"]'
    )
    neg(check_pb60, tmp_path, [("study.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-59 — measure 값(손으로 센 값) ═════════════════
TG_TARGET = 6


def world59(tmp: Path) -> tuple[Path, list[dict], dict]:
    """한 입력 묶음에 열쇠 하나가 원천 셋(m1~m3)·같은 원천 두 단위(m4)·1차 몫 목표와 끌려온 기록(tg·th)·같은 지문 둘(passage_world).
    손으로 센 기대: cross_source_case_edges = (m1·m2·m3 한 열쇠 = 2) + (tg ↔ th 한 열쇠 = 1) = 3 · same_source_case_edges = 1(m4)
    · passage_record_edges = 1(제외 표시 지문 쌍은 셈에 들지 않음)."""
    out, pqas, _w = passage_world(tmp)
    k1 = "2020가합9001"
    m1 = [lrec("m1", "a", case=k1)]
    m2 = [lrec("m2", "a", case="2020 가합 9001")]  # 공백 섞인 같은 번호
    m3 = [lrec("m3", "a", case=k1)]
    m4 = [
        lrec("m4", "a", court="서울행법", case="2020구합9002"),
        lrec("m4", "b", court="서울행정법원", case="2020구합9002"),  # 같은 이음 열쇠 · 다른 단위
    ]
    tg_nos = [f"2020나{9100 + j}" for j in range(8)]
    tg = [lrec("tg", f"{j}-{x}", case=no) for j, no in enumerate(tg_nos) for x in (0, 1)]
    order = sorted(tg_nos, key=lambda n: (o_case_order(0, "tg", o_unit_key("서울고등법원", n)), n))
    victim = order[-1]  # 해시 순 맨 끝 = 1차 몫이 열지 않는 단위 — th 의 기록이 이 열쇠로 끌어옴
    th = [lrec("th", "a", case=victim)]
    qas = [
        write_qa(out, s, rows)
        for s, rows in (("m1", m1), ("m2", m2), ("m3", m3), ("m4", m4), ("tg", tg), ("th", th))
    ]
    reserve = {
        "m1": {"target_items": 999},
        "th": {"target_items": 999},
        "tg": {"target_items": TG_TARGET},
    }
    return out, [*qas, *pqas], {"reserve": reserve, "victim": victim, "tg_order": order}


def check_pb59(tmp: Path, *, src: Path | None = None) -> None:
    out, qas, w = world59(tmp)
    rc, st, log, d = lk_run(out, tmp, "59", qas, reserve=w["reserve"], src=src)
    assert rc == 0, f"{_failures(st)} {log[-400:]}"
    q = measures_of(d)["pbench.qa_units"]
    assert q["cross_source_case_edges"] == 3, (
        f"원천 사이 사건 간선 {q.get('cross_source_case_edges')!r} (손 셈 3)"
    )
    assert q["same_source_case_edges"] == 1, (
        f"같은 원천 안 사건 간선 {q.get('same_source_case_edges')!r} (손 셈 1)"
    )
    assert q["passage_record_edges"] == 1, (
        f"같은 지문 간선 {q.get('passage_record_edges')!r} (손 셈 1)"
    )
    assert "cross_source_edges" in q and q["cross_source_edges"] is None, (
        f"도메인 입력 run 의 cross_source_edges 는 null(재지 않음 — 0 이면 틀림): {q.get('cross_source_edges', '칸 없음')!r}"
    )
    nu = units_of(d)
    bs = q["by_source"]
    for s, v in bs.items():
        for k in ("counted_records", "counted_primary", "counted_reserved"):
            assert isinstance(v.get(k), int) and not isinstance(v.get(k), bool), (s, k, v)
        assert v["counted_primary"] <= v["counted_reserved"] <= v["counted_records"], (s, v)
    # 1차 몫: 목표에 닿고 마지막 단위를 빼면 목표 미만, 끌려온 단위는 counted_reserved 에만
    tg = bs["tg"]
    assert tg["counted_primary"] >= TG_TARGET, tg
    assert tg["counted_primary"] - 2 < TG_TARGET, (
        f"마지막으로 연 단위를 빼도 목표 이상 — 목표에서 멈추지 않음: {tg}"
    )
    assert tg["counted_primary"] == 6 and tg["counted_reserved"] == 8 > tg["counted_primary"], (
        f"끌려온 단위(2 문항)가 counted_reserved 에만 더해져야 함: {tg}"
    )
    victim_ids = {
        f"qa:tg:{j}-{x}"
        for j, no in enumerate([f"2020나{9100 + j}" for j in range(8)])
        if no == w["victim"]
        for x in (0, 1)
    }
    assert all(nu[f"record:{i}"]["reason"] == "group_closure" for i in victim_ids)
    assert bs["m1"]["counted_primary"] == 1 and bs["m1"]["counted_reserved"] == 1
    for s in ("m2", "m3"):  # m1 의 사건 열쇠로 끌려옴 — 1차 몫 0
        assert bs[s]["counted_primary"] == 0 and bs[s]["counted_reserved"] == 1, (s, bs[s])
    assert bs["m4"]["counted_primary"] == 0 and bs["m4"]["counted_reserved"] == 0, bs["m4"]
    assert (
        bs["ps1"]["counted_primary"] == 0 and bs["ps2"]["counted_reserved"] == 0
    )  # 목표 없음 = 0(잰 값)


def test_pb59_measures_hand_counted(tmp_path):
    check_pb59(tmp_path)


@pytest.mark.parametrize(
    "name, body",
    {
        "cross_edges_zero_not_null": ('q["cross_source_edges"] = 0'),
        "cross_case_edges_off_by_one": ('q["cross_source_case_edges"] += 1'),
        "same_source_edges_zero": ('q["same_source_case_edges"] = 0'),
        "passage_edges_zero": ('q["passage_record_edges"] = 0'),
        "primary_equals_reserved": (
            'for v in q["by_source"].values():\n    v["counted_primary"] = v["counted_reserved"]'
        ),
        "primary_cell_missing": ('for v in q["by_source"].values():\n    v.pop("counted_primary")'),
        "reserved_is_primary_only": (
            'for v in q["by_source"].values():\n    v["counted_reserved"] = v["counted_primary"]'
        ),
    }.items(),
)
def test_neg_pb59_measure_mutants(tmp_path, name, body):
    mut = _qa_units_mut("\n".join("    " + ln for ln in body.splitlines()))
    neg(check_pb59, tmp_path, [("study.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-62 — 결정성·입력 순서 독립 ═════════════════
def _vol(m: dict) -> dict:
    """시간·메모리가 든 measure(표본 환산 근거 포함)는 실행마다 달라서 뺌."""
    return {
        k: v
        for k, v in m.items()
        if k not in ("pbench.peak_rss_mb", "pbench.wall_seconds") and "extrapolated" not in k
    }


def check_pb62(tmp: Path, *, src: Path | None = None) -> None:
    out, qas, w = world59(tmp)
    runs = {}
    for tag, order in (("a", qas), ("b", qas), ("rev", list(reversed(qas)))):
        rc, st, log, d = lk_run(out, tmp, f"62{tag}", order, reserve=w["reserve"], src=src)
        assert rc == 0, (tag, _failures(st), log[-300:])
        runs[tag] = d
    ua = {p.name: p.read_bytes() for p in (runs["a"] / "units").glob("*")}
    ub = {p.name: p.read_bytes() for p in (runs["b"] / "units").glob("*")}
    assert ua and ua == ub, "같은 입력·같은 설정인데 단위 바이트가 다르다(비결정)"
    assert _vol(measures_of(runs["a"])) == _vol(measures_of(runs["b"])), (
        "두 번 실행의 measure 가 다르다"
    )
    assert (runs["a"] / "registry.json").read_bytes() == (runs["b"] / "registry.json").read_bytes()
    nu_a, nu_r = units_of(runs["a"]), units_of(runs["rev"])
    assert nu_a == nu_r, (
        "도메인 입력 순서를 바꿨더니 단위·묶음이 달라짐: "
        f"{sorted(k for k in set(nu_a) | set(nu_r) if nu_a.get(k) != nu_r.get(k))[:4]}"
    )


def test_pb62_deterministic_and_input_order_independent(tmp_path):
    check_pb62(tmp_path)


def test_neg_pb62_nondeterministic_group_ids(tmp_path):
    mut = """
_x_orig_b62 = build
def build(*a, **k):
    import os as _x_os, time as _x_t
    r = _x_orig_b62(*a, **k)
    tag = f"{_x_os.getpid()}{_x_t.time_ns()}"
    for u in r.units:
        u["group_id"] = u["group_id"] + tag
    return r
"""
    neg(check_pb62, tmp_path, [("study.py", APPEND, mut)], tmp_path)


def test_neg_pb62_group_ids_depend_on_input_order(tmp_path):
    mut = """
_x_orig_b62o = build
def build(per_input, sources, params, dom, *a, **k):
    r = _x_orig_b62o(per_input, sources, params, dom, *a, **k)
    first = dom[0][0].source if dom and dom[0] else ""
    for u in r.units:
        u["group_id"] = u["group_id"] + first
    return r
"""
    neg(check_pb62, tmp_path, [("study.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-63 — postcheck 음성 대조(끌려온 기록을 뺌) ═════════════════
def test_pb63_dropping_a_pulled_record_fails_record_links_one_side(tmp_path):
    out, qas = world55(tmp_path)
    src = mutated_src(tmp_path, [("study.py", APPEND, MUT_DROP_PULLED_RECORD)])
    rc, st, log, _d = lk_run(
        out, tmp_path, "63", qas, reserve={"lka": {"target_items": 999}}, src=src
    )
    assert rc != 0, "끌려온 기록 하나를 뺀 산출이 통과함"
    fs = _failing(st, "pbench.record_links_one_side")
    assert fs and all(f.get("error") == "postcheck_failed" for f in fs), (_failures(st), log[-400:])
    assert not artifact_dirs(out, "pbench", "id-registry-lk-63"), "실패한 실행이 산출물을 남김"
    msg = json.dumps(fs, ensure_ascii=False)
    _no_text_leak(msg + log)
    assert "lka" in msg and "lkb" in msg, msg[:300]
    print("\n[PB-63 postcheck 실패]", msg[:220])


# ═════════════════ PB-64 — precheck 목록 정합 ═════════════════
PRECHECK_NEW = (
    "inputs.qa_domain_not_eval_only",
    "inputs.qa_domain_sources_wired",
    "inputs.count_values_match",
    "params.full_run_approved",
)


def check_pb64(tmp: Path, *, src: Path | None = None, toml: Path | None = None) -> None:
    items = _tool_toml(toml or REPO / "tools/pbench/tool.toml")["precheck"]["items"]
    missing = [n for n in PRECHECK_NEW if n not in items]
    assert not missing, f"tool.toml [precheck].items 에 없는 항목: {missing}"
    pos = [items.index(n) for n in PRECHECK_NEW]
    assert pos == sorted(pos), (
        f"precheck 항목 순서가 계약 §17.12 ⑧ 과 다르다: {[items[i] for i in pos]}"
    )
    out = _plain_out(tmp)
    rows = [lrec("ty", f"t{i}", case=f"2019나{8100 + i}") for i in range(4)]
    qa = write_qa(out, "ty", rows)
    for tag, vals, ok in (("ok", ["issue_qa"], True), ("typo", ["issue_qa", "유령값"], False)):
        rc, st, log, _d = lk_run(
            out,
            tmp,
            f"64{tag}",
            [qa],
            reserve={"ty": {"target_items": 2, "count_where": {"subset": vals}}},
            src=src,
        )
        if ok:
            assert rc == 0, "맞는 값인데 거부됨: " + log[-300:]
            continue
        assert rc != 0 and (st or {}).get("error_type") == "input_invalid", (rc, _failures(st))
        fs = _failing(st, "inputs.count_values_match")
        assert fs and all(f.get("error") == "input_invalid" for f in fs), (
            f"실패 항목 이름이 inputs.count_values_match 가 아니다: {[f.get('item') for f in _failures(st)]}"
        )
        msg = json.dumps(fs, ensure_ascii=False)
        assert "유령값" in msg and "ty" in msg, msg[:300]
        assert not artifact_dirs(out, "pbench", "id-registry-lk-64typo")


def test_pb64_precheck_list_and_typo_name(tmp_path):
    check_pb64(tmp_path)


def test_neg_pb64_item_missing_from_toml(tmp_path):
    t = (REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8")
    t2 = re.sub(r'"inputs\.count_values_match",\s*', "", t, count=1)
    assert t2 != t
    bad = tmp_path / "bad_tool.toml"
    bad.write_text(t2, encoding="utf-8")
    with pytest.raises(AssertionError) as e:
        check_pb64(tmp_path, toml=bad)
    print("\n[음성 대조 잡힘] check_pb64:", str(e.value)[:160])


def test_neg_pb64_item_renamed_in_check(tmp_path):
    neg(
        check_pb64,
        tmp_path,
        [("checks.py", '"inputs.count_values_match"', '"inputs.count_vals"')],
        tmp_path,
    )


# ═════════════════ PB-65 — 신뢰성 벤치 배선(도구 쪽) ═════════════════
TB = "aihub_trustbench"


def check_pb65_tool(tmp: Path, *, src: Path | None = None) -> None:
    out = _plain_out(tmp)
    tb = [lrec(TB, f"t{i}", court=None, case=None) for i in range(5)]
    tb.append(
        lrec(TB, "tx", court=None, case=None, excluded=True)
    )  # 제외 표시 기록도 전부 사유 eval_use
    dq = [lrec("dq", f"d{i}", case=f"2019나{8200 + i}") for i in range(3)]
    q_tb, q_dq = write_qa(out, TB, tb), write_qa(out, "dq", dq)
    reserve = {"dq": {"target_items": 1}}
    rc, st, log, d = lk_run(
        out, tmp, "65", [q_tb, q_dq], reserve=reserve, src=src, eval_use_sources=[TB]
    )
    assert rc == 0, f"{_failures(st)} {log[-300:]}"
    nu = units_of(d)
    mine = [u for u in nu.values() if u["kind"] == "record" and u["source"] == TB]
    assert len(mine) == len(tb), f"신뢰성 벤치 기록 {len(tb)} 개 가운데 {len(mine)} 개만 단위가 됨"
    assert {(u["reason"], u["train_policy"]) for u in mine} == {("eval_use", "exclude_item")}, mine[
        :2
    ]
    assert not [u for u in nu.values() if u["source"] == "dq" and u["reason"] == "eval_use"]
    assert sum(u["source"] == "dq" for u in nu.values()) < len(dq), "다른 원천은 목표에서 멈춰야 함"
    m = measures_of(d)["pbench.qa_units"]["by_source"][TB]
    assert m["by_reason"] == {"eval_use": len(tb)} and m["counted_primary"] == 0, m
    # 대조: 배선(eval_use_sources)을 주지 않으면 그 원천은 어느 목록에도 들지 않음(감사 지적 — 빈틈)
    rc, st, log, d2 = lk_run(out, tmp, "65off", [q_tb, q_dq], reserve=reserve, src=src)
    assert rc == 0, log[-300:]
    assert not [u for u in units_of(d2).values() if u["source"] == TB], (
        "배선 없이도 신뢰성 벤치가 보존됨"
    )
    # 입력에서 빼면 inputs.qa_domain_sources_wired → input_missing
    rc, st, log, _d = lk_run(
        out, tmp, "65miss", [q_dq], reserve=reserve, src=src, eval_use_sources=[TB]
    )
    assert rc != 0 and (st or {}).get("error_type") == "input_missing", (rc, _failures(st))
    assert _failing(st, "inputs.qa_domain_sources_wired"), _failures(st)
    assert TB in json.dumps(_failing(st, "inputs.qa_domain_sources_wired"), ensure_ascii=False)
    assert not artifact_dirs(out, "pbench", "id-registry-lk-65miss")


def test_pb65_trustbench_wiring_tool_side(tmp_path):
    check_pb65_tool(tmp_path)


def test_neg_pb65_eval_use_not_applied(tmp_path):
    mut = """
_x_orig_reserve = reserve
def reserve(*a, **k):
    return {i: r for i, r in _x_orig_reserve(*a, **k).items() if r != "eval_use"}
"""
    neg(check_pb65_tool, tmp_path, [("study.py", APPEND, mut)], tmp_path)


def test_neg_pb65_wiring_check_removed(tmp_path):
    mut = """
_x_orig_precheck = precheck
def precheck(*a, **k):
    return [f for f in _x_orig_precheck(*a, **k) if f.item != "inputs.qa_domain_sources_wired"]
"""
    neg(check_pb65_tool, tmp_path, [("checks.py", APPEND, mut)], tmp_path)


# ═════════════════ PB-65·66 — 저장소 레시피의 spine 계획·승인 대기(저장소 사본에 승인된 입력을 합성으로 채워서) ═════════════════
EVAL_QA_NAMES = [
    "polqa-v1-qa",
    "polqa-v1-heldout-qa",
    "bench-kbl-qa",
    "bench-kcl-qa",
    "bench-kobbq-qa",
    "bench-kosimpleqa-qa",
    "bench-kmmlu-redux-qa",
    "bench-kmmlu-pro-qa",
    "bench-koifeval-qa",
]
DOMAIN_QA_NAMES = [
    "aihub-115-qa",
    "aihub-mrc016-qa",
    "aihub-019-qa",
    "aihub-criminal-qa",
    "aihub-trustbench-qa",
]


def _approve(out: Path, tool: str, name: str) -> None:
    """승인 별칭 사건을 장부에 직접 적음(합성 — pmodel decide 의 결정 장부 없이 해석기가 읽는 별칭 장부만)."""
    from pmodel_core import registry

    r = P.ref(out, tool, name)
    registry.append(
        out,
        "promotions",
        {
            "event": "promote",
            "tool": tool,
            "name": name,
            "content_id": r["content_id"],
            "alias": "approved",
            "scope": None,
            "outcome": None,
            "gate_eval_ids": [],
            "decision_id": "D2-9998",
            "actor": "decide",
        },
    )


@pytest.fixture(scope="module")
def spine_world(upstream_root, tmp_path_factory) -> dict[str, Path]:
    """저장소 레시피·도구(config.local.yaml 뺀 것) 사본 + 출력 루트에 레시피 run v0·eval·study 가 요구하는 승인된 입력 전부(합성)."""
    tmp = tmp_path_factory.mktemp("pb_spine")
    root = tmp / "repo_decl"
    shutil.copytree(
        REPO / "recipes/police",
        root / "recipes/police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(
        REPO / "tools",
        root / "tools",
        ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc"),
    )
    (root / "pmodel.toml").write_text(
        'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "out"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    out = root / "out"
    shutil.copytree(upstream_root / "output", out)
    for n in ("law-text", "precedent-text", "admrul-text"):
        _approve(out, "ingest", n)
    rc, _st, log = run_ids(out, P.ids_params(out), tmp / "r_v0", name="id-registry-v0")
    assert rc == 0, log[-300:]
    _approve(out, "pbench", "id-registry-v0")
    evs = []
    for n in EVAL_QA_NAMES:
        s = n.removesuffix("-qa").replace("-", "_")
        evs.append(write_qa(out, s, [qrec(s, "1")], rights=EVAL_ONLY, name=n))
        _approve(out, "ingest", n)
    rc, _st, log = run_ids(
        out,
        {"qa": evs, "final_heldout_sources": [], "regroup_keys": ALL_KEYS},
        tmp / "r_ev",
        name="id-registry-eval-v0",
    )
    assert rc == 0, log[-300:]
    _approve(out, "pbench", "id-registry-eval-v0")
    for n in DOMAIN_QA_NAMES:
        s = n.removesuffix("-qa").replace("-", "_")
        write_qa(out, s, [qrec(s, "1")], name=n)
        _approve(out, "ingest", n)
    undecl = tmp / "repo_undecl"
    shutil.copytree(root, undecl)
    f = undecl / "tools/pbench/tool.toml"
    t = f.read_text(encoding="utf-8")
    line = next(ln for ln in t.splitlines() if ln.startswith("approval_param"))
    f.write_text(t.replace(line, "", 1), encoding="utf-8")  # 선언 전 모양(그 한 줄만 없음)
    return {"decl": root, "undecl": undecl}


def _plans(root: Path):
    from pmodel_core import config as C
    from pmodel_core import recipe as R

    b = R.load_bundle(C.load_settings(root))
    plans = R.plan_stage(b, "holdout_ids", sample=None, limit=None, run_ids=None, accept_risk=None)
    return b, {p.run_id: p for p in plans}


def _cli_status(root: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    env["PMODEL_CONFIG"] = str(root / "pmodel.toml")
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", "status", "--stage", "holdout_ids", "--json"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    doc = json.loads(p.stdout)
    st = doc["result"]["stages"][0]
    return {
        "runs": {r["run_id"]: r for r in st["runs"]},
        "stage": st,
        "rc": p.returncode,
        "doc": doc,
    }


def check_pb65_plan(root: Path) -> None:
    _b, plans = _plans(root)
    s = plans["study"].params
    assert s.get("eval_use_sources") == [TB], (
        f"run study 가 신뢰성 벤치 원천을 eval_use_sources 로 받지 않음: {s.get('eval_use_sources')!r}"
    )
    assert len(s["qa_domain"]) == 5, f"qa_domain 입력 {len(s['qa_domain'])} (계약: 다섯)"
    assert any(
        "aihub-trustbench-qa" in x["ref"] or "aihub-trustbench" in x["path"] for x in s["qa_domain"]
    ), s["qa_domain"]
    for rid_ in ("v0", "eval"):
        assert (
            "eval_use_sources" not in plans[rid_].params and "qa_domain" not in plans[rid_].params
        ), f"{rid_}: 연구용 목록 배선이 배선 판·평가 판에 샘"


def test_pb65_repo_study_run_plan_carries_trustbench_wiring(spine_world):
    import yaml
    from pmodel_core import recipe as R

    root = spine_world["decl"]
    check_pb65_plan(root)
    cfg = R.read_base_config(root / "recipes/police")
    assert cfg["qa"]["trustbench_exception"]["sources"] == [TB], "정본 키의 대상 원천"
    assert "eval_use_sources" not in cfg["holdout"], (
        "같은 결정을 holdout 쪽에 다시 적었다(정본 한 곳이어야 함)"
    )
    run = next(
        r
        for r in yaml.safe_load((root / "recipes/police/recipe.yaml").read_text(encoding="utf-8"))[
            "stages"
        ]["holdout_ids"]["runs"]
        if r["id"] == "study"
    )
    assert run["params_from_config"]["eval_use_sources"] == "qa.trustbench_exception.sources"


def _edit_recipe(root: Path, tmp: Path, fn) -> Path:
    import yaml

    dst = tmp / "repo_edit"
    shutil.copytree(root, dst)
    f = dst / "recipes/police/recipe.yaml"
    doc = yaml.safe_load(f.read_text(encoding="utf-8"))
    run = next(r for r in doc["stages"]["holdout_ids"]["runs"] if r["id"] == "study")
    fn(run)
    f.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return dst


def test_neg_pb65_recipe_without_eval_use_sources(spine_world, tmp_path):
    dst = _edit_recipe(
        spine_world["decl"], tmp_path, lambda run: run["params_from_config"].pop("eval_use_sources")
    )
    with pytest.raises(AssertionError) as e:
        check_pb65_plan(dst)
    print("\n[음성 대조 잡힘] check_pb65_plan:", str(e.value)[:140])


def test_neg_pb65_recipe_without_trustbench_input(spine_world, tmp_path):
    dst = _edit_recipe(
        spine_world["decl"],
        tmp_path,
        lambda run: run["consumes"]["qa_domain"].remove(
            "art://ingest/aihub-trustbench-qa@approved"
        ),
    )
    with pytest.raises(AssertionError) as e:
        check_pb65_plan(dst)
    print("\n[음성 대조 잡힘] check_pb65_plan:", str(e.value)[:140])


# ═════════════════ PB-66 — 승인 대기 줄 ═════════════════
KEY66 = "holdout.study_full_run_approval"


def check_pb66_status(root: Path) -> None:
    from pmodel_core import runner

    st = _cli_status(root)
    r = st["runs"]["study"]
    assert r["state"] == "awaiting_approval", f"run study 가 승인 대기가 아님: {r}"
    assert KEY66 in json.dumps(r, ensure_ascii=False), f"고칠 설정 키가 줄에 없다: {r}"
    assert st["stage"]["state_ko"] == "사람 승인 대기", st["stage"]["state_ko"]
    b, _plans_ = _plans(root)
    lines = runner.approval_lines(b, "holdout_ids")
    assert [x["run_id"] for x in lines] == ["study"] and lines[0]["key"] == KEY66, lines
    assert all(st["runs"][i]["state"] != "awaiting_approval" for i in ("v0", "eval")), st["runs"]


def test_pb66_waiting_line_for_run_study(spine_world):
    check_pb66_status(spine_world["decl"])


def test_neg_pb66_without_declaration_no_waiting_line(spine_world):
    """선언 전 모양(approval_param 한 줄 없음)에서는 같은 시험이 실패 — 승인 값이 비어도 spine 이 전체 실행을 띄우려 한다."""
    with pytest.raises(AssertionError) as e:
        check_pb66_status(spine_world["undecl"])
    print("\n[음성 대조 잡힘] check_pb66_status:", str(e.value)[:140])


def test_pb66_runs_v0_and_eval_keep_run_key_and_state(spine_world):
    _b1, pa = _plans(spine_world["undecl"])
    _b2, pb = _plans(spine_world["decl"])
    sa, sb = _cli_status(spine_world["undecl"]), _cli_status(spine_world["decl"])
    for r in ("v0", "eval", "study"):
        assert pa[r].run_key == pb[r].run_key and pa[r].base_key == pb[r].base_key, (
            f"{r}: approval_param 선언 뒤 run_key 가 바뀜(선언은 실행 키에 들지 않아야 함)"
        )
    for r in ("v0", "eval"):
        assert sa["runs"][r]["state"] == sb["runs"][r]["state"] == "ready", (
            r,
            sa["runs"][r],
            sb["runs"][r],
        )
    assert (
        sa["runs"]["study"]["state"] == "ready"
        and sb["runs"]["study"]["state"] == "awaiting_approval"
    )


def test_neg_pb66_declaration_changes_run_key(spine_world, tmp_path):
    """음성 대조 — 승인 값 파라미터를 cache_ignore 밖으로 빼면(= 승인 값이 실행 키에 듦) spine 이 도구 선언을 recipe_invalid 로 막는다(승인 값이 run_key·본문에 들지 않게)."""
    dst = tmp_path / "repo_key"
    shutil.copytree(spine_world["decl"], dst)
    f = dst / "tools/pbench/tool.toml"
    t = f.read_text(encoding="utf-8")
    assert 'cache_ignore = ["log_level", "full_run_approval"]' in t
    f.write_text(
        t.replace(
            'cache_ignore = ["log_level", "full_run_approval"]', 'cache_ignore = ["log_level"]', 1
        ),
        encoding="utf-8",
    )
    try:
        _b, pb = _plans(dst)
    except Exception as e:  # [run].approval_param 은 cache_ignore 안에 있어야 읽힘 — 읽기 실패도 「선언이 실행 키 밖」을 지키지 못한 것
        print("\n[음성 대조 잡힘] 선언 검사:", str(e)[:120])
        return
    _b0, pa = _plans(spine_world["undecl"])
    assert pa["study"].run_key != pb["study"].run_key
    print("\n[음성 대조 잡힘] run_key 가 달라짐")


def check_pb66_old_sample(tmp: Path, *, src: Path | None = None) -> None:
    """도구 소스가 다른 옛 표본의 승인 값 → full_run_not_approved(「도구 소스가 다름」), 같은 소스 표본이면 통과."""
    out = _plain_out(tmp)
    qa = write_qa(out, "os", [lrec("os", f"o{i}", case=f"2019나{8300 + i}") for i in range(4)])
    p = base_params(qa_domain=[qa], qa_reserve={"os": {"target_items": 2}})
    old, cur = (
        _variant(tmp, src, "old"),
        _variant(tmp, src, "cur"),
    )  # 소스 지문만 다른 두 사본(옛 소스·지금 소스)
    rc, st, log = run_ids(
        out, {**p, "limit": PILOT_LIMIT}, tmp / "run_os_old", src=old, approve=False
    )
    assert rc == 0, log[-300:]
    ap_old = f"{DECISION}@{Path(st['id_registry']).name[:12]}"
    rc, st, log = run_ids(
        out, {**p, "full_run_approval": ap_old}, tmp / "run_os_full", src=cur, approve=False
    )
    _rejected_approval(rc, st, log, "도구 소스가 다른 옛 표본의 승인")
    msg = json.dumps(_failing(st, "params.full_run_approved"), ensure_ascii=False)
    assert "도구 소스" in msg, f"거부 사유에 「도구 소스」가 없다: {msg[:300]}"
    assert not artifact_dirs(out, "pbench", "id-registry-study-v0", full_only=True)
    # 같은 소스(표본을 만든 소스)로 돌리면 같은 승인 값이 통과 — 거부가 소스 차이 때문임을 보이는 짝
    rc, _st, log = run_ids(
        out, {**p, "full_run_approval": ap_old}, tmp / "run_os_ok", src=old, approve=False
    )
    assert rc == 0, "같은 소스의 표본 승인인데 거부됨: " + log[-400:]


def test_pb66_old_sample_approval_is_refused(tmp_path):
    check_pb66_old_sample(tmp_path)


def test_neg_pb66_tool_source_not_compared(tmp_path):
    mut = """
_x_orig_ap = approval_problems
def approval_problems(*a, **k):
    return [m for m in _x_orig_ap(*a, **k) if "도구 소스" not in m]
"""
    neg(check_pb66_old_sample, tmp_path, [("checks.py", APPEND, mut)], tmp_path)
