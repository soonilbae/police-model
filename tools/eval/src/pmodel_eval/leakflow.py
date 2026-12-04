# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(LP·FF·SC·A·M·F); 명령 줄 출력
"""명령 `leakprint` — 다섯 평가 몫 지문 목록(eval_leak_fingerprints) 생산(docs/tools/eval.md §48·§50 · 규칙 leakprint-1b).

    python -m pmodel_eval leakprint --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: near_index(pbench overlap_index — 봉인 셋의 해시 색인, 제어 입력 · 봉인 묶음을 열지 않음) ·
      dev(열린 개발 묶음 eval_suite 둘 — suite-tune-v0(299)·suite-tune-pool-v0(505); 봉인 tier 를 주면 input_invalid).
      (역할 이름 `dev` — 계약 보완 §50 ①) ·
      qa(원 반입 qa_jsonl 여럿 — 두 묶음을 지은 pbench run 의 외부 반입: 접기 전 원 질문을 찾는 데만 씀 · 규칙 leakprint-1b §50.1 ·
      계보 검사 inputs.dev_qa_lineage = 각 dev 묶음 suite.json inputs 의 external content_id 집합과 같아야 함 · 제어 입력 — parents 밖, 실행 열쇠 안).
      몫 밖 반입 기록(묶음 문항 id 에 없는 것)은 id 만 보고 건너뜀 — 그 글은 메모리에도 남기지 않고 지문 계산·로그·오류 글에 닿지 않음.
산출: leak_list(타입 eval_leak_fingerprints — list.json · items/shard_{idx:06d}.jsonl.zst, 줄 = {part, eval_ref, len_norm, exact_key, bands[]} — 글 없음).
CPU 만 — 엔진 없음, 결정적(같은 입력이면 바이트 같음). 표본 실행 없음(목록의 완전성이 산출의 뜻 — limit 를 주면 param_invalid).
받는 쪽 = mix ndb-1(sft·sft-instruct-start·blend-relevance·rl·near-allow) · respgen qverify · rl(§3.1) — requires leak.parts_complete·leak.fields.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import forms as F
from . import formsflow as FF
from . import leakprint as LP
from . import suitecheck as SC
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .checks import OUTDATED
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import EvalParams
from .runtime import (
    ALL_ALLOW,
    Fail,
    Finding,
    common_artifact_problems,
    input_root,
    iter_jsonl_zst,
    peak_rss_mb,
    read_input,
    revoked_problems,
    rights_of,
    run_context_paths,
    shard_files,
    write_json,
    write_json_atomic,
)

COMMAND = "leakprint"
ROLE = "leak_list"
TYPE = "eval_leak_fingerprints"
DEFAULT_NAME = "eval-leak-fingerprints"
MEASURE = "eval.leakprint"
KEYS_MEASURE = "eval.leakprint_keys"
MEASURES = (MEASURE, KEYS_MEASURE, "eval.test_knobs", "eval.wall_seconds", "eval.peak_rss_mb")
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid — limit 도 받지 않음)
KEYS = ("near_index", "dev", "qa", "log_level")
ROWS_PER_SHARD = 50_000
TOP_FILES = {"list.json", "manifest.json", "measures.json", "resolved_config.yaml"}


@dataclass
class LeakPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    opens: list[LP.OpenInput] = field(default_factory=list)
    index_rows: list[dict[str, Any]] = field(default_factory=list)
    rules: dict[str, Any] | None = None
    near_dup: LP.NearDup | None = None
    near_dup_raw: dict[str, Any] | None = None
    #: dev 묶음 이름 → suite.json inputs 의 external content_id 집합(계보 검사 재료)
    dev_external: dict[str, set[str]] = field(default_factory=dict)
    near_cid: str | None = None
    built: LP.Built | None = None
    open_texts: set[str] = field(default_factory=set)
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: Mapping[str, Any]) -> dict[str, Any]:
    return {k: raw.get(k) for k in KEYS if k != "log_level"}


def resolved_body(p: EvalParams) -> dict[str, Any]:
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": COMMAND,
        "contract_version": CONTRACT_VERSION,
        "params": identity_params(p.model_dump(mode="json")),
        "params_hash_excludes": ["log_level"],
        "parents_in_run": {},
    }


def parents_of(p: EvalParams) -> list[dict[str, str]]:
    out = [{"role": "near_index", "content_id": p.near_index.content_id}] if p.near_index else []
    return out + [{"role": "dev", "content_id": r.content_id} for r in p.dev or []]


def derivation_key(p: EvalParams, *, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=FF.ENGINE,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([FF.SRC_DIR], FF.REPO_ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


# ═══════════════════════════ 입력 읽기(시작 전 · 종료 검사 공용) ═══════════════════════════


def _rows(d: Path, sub: str) -> Iterator[dict[str, Any]]:
    files, probs = shard_files(d, sub)
    if probs:
        raise Fail(
            "input_invalid",
            f"{d.name}: {sub} 샤드 — {'; '.join(probs[:3])}",
            item="inputs.manifest",
        )
    for f in files:
        yield from iter_jsonl_zst(f)


def _check_names(msgs: Sequence[str]) -> str:
    """경계 검사 메시지에서 검사 이름(콜론 앞)만 — 문항 글·id 를 오류 글에 싣지 않음(봉인·개발 기출 글 읽기 금지 D2-0691·0692)."""
    names = sorted({m.split(":", 1)[0].strip() for m in msgs})
    return ", ".join(names[:6])


def _texts(it: Mapping[str, Any]) -> Iterator[str]:
    p = it.get("prompt") or {}
    for v in (p.get("question"), p.get("instruction"), (it.get("answer") or {}).get("text")):
        if isinstance(v, str) and v.strip():
            yield v
    for o in p.get("options") or []:
        if isinstance(o, Mapping) and isinstance(o.get("text"), str) and o["text"].strip():
            yield o["text"]


def read_near_index(plan: LeakPlan, p: EvalParams, root: Path) -> None:
    ref = p.near_index
    assert ref is not None
    try:
        d, m = read_input(root, "near_index", ref, ("overlap_index",))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return
    plan.near_cid = ref.content_id
    if rights_of(m)["evaluate"] == "deny":
        plan.fail(
            "rights.evaluate_allowed",
            "rights_action_denied",
            "near_index 의 rights.evaluate = deny",
        )
    try:
        head = json.loads((d / "index.json").read_text(encoding="utf-8"))
        rows = list(_rows(d, "items"))
        rc = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)
    except Fail as e:
        plan.fail(e.item, e.error_type, f"near_index: {e.message}")
        return
    except (OSError, ValueError, UnicodeDecodeError, M.ManifestError) as e:
        plan.fail(
            "inputs.manifest", "input_invalid", f"near_index 를 읽지 못함 — {type(e).__name__}: {e}"
        )
        return
    rules = head.get("rules") if isinstance(head, Mapping) else None
    rp = LP.rules_problems(rules)
    if rp:
        plan.fail(
            "inputs.near_rules_known",
            "input_invalid",
            "near_index 규칙이 이 도구의 공용 사본 판과 다릅니다 — "
            + "; ".join(rp[:4])
            + "(pbench 근접 규칙 판이 바뀌었으면 eval 의 nearcopy 사본을 출처에서 다시 옮기는 회차가 먼저)",
        )
    else:
        plan.rules = dict(rules)  # type: ignore[arg-type]
    body = rc.get("body") if isinstance(rc, Mapping) else None
    nd, raw_nd, why = LP.near_dup_of(body.get("params") if isinstance(body, Mapping) else None)
    if nd is None:
        plan.fail("inputs.near_rules_known", "input_invalid", f"near_index — {why}")
    plan.near_dup, plan.near_dup_raw = nd, raw_nd
    bad = [
        r
        for r in rows
        if not isinstance(r, Mapping) or tuple(sorted(r)) != tuple(sorted(LP.INDEX_ROW_FIELDS))
    ]
    unknown = sorted(
        {str(r.get("suite")) for r in rows if isinstance(r, Mapping)} - set(LP.SEALED_PARTS)
    )
    if bad or unknown:
        plan.fail(
            "inputs.leak_parts",
            "input_invalid",
            f"near_index 줄 꼴이 {{{', '.join(LP.INDEX_ROW_FIELDS)}}} 가 아닌 줄 {len(bad)}개 · 모르는 suite {unknown[:4]}"
            f"(아는 suite: {', '.join(LP.SEALED_PARTS)})",
        )
        return
    plan.index_rows = rows


def read_dev(plan: LeakPlan, p: EvalParams, root: Path) -> None:
    got = FF._read_art_list(plan, root, "dev", p.dev or [], ("eval_suite",), False)  # type: ignore[arg-type]  # noqa: SLF001
    seen: dict[str, str] = {}
    for _role, cid, d, m in got:
        name = str(m.get("name"))
        try:
            tier = A.read_tier(d)
        except A.AccessDenied as e:
            plan.fail("inputs.dev_open", "input_invalid", str(e))
            continue
        if tier in A.SEALED:
            plan.fail(
                "inputs.dev_open",
                "input_invalid",
                f"dev 입력 {name} 은 봉인 tier({tier}) — 지문 목록의 열린 몫은 열린 개발 묶음만 받습니다(봉인 몫은 near_index 의 해시를 옮김 — 봉인 묶음을 열지 않음)",
            )
            continue
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"dev 입력 {name} 의 rights.evaluate = deny",
            )
        part = LP.OPEN_PARTS.get(name)
        if part is None or name in seen:
            plan.fail(
                "inputs.leak_parts",
                "input_invalid",
                f"dev 입력 `{name}` 이 열린 몫의 묶음이 아니거나 두 번 왔습니다 — 열린 몫 = "
                + ", ".join(f"{q.name} ← {s}" for s, q in LP.OPEN_PARTS.items()),
            )
            continue
        seen[name] = cid
        try:
            items, sp = SC.boundary_problems(d)
        except Fail as e:
            plan.fail(
                "inputs.boundary_recheck",
                e.error_type,
                f"dev {name}: 묶음을 읽지 못함({e.error_type})",
            )
            continue
        if sp:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"dev {name} 경계 검사 실패 {len(sp)}건 — 검사 {_check_names(sp)}(문항 글은 싣지 않음 — `pmodel show` 로 그 묶음 단계를 봅니다)",
            )
        for it in items:
            plan.open_texts.update(_texts(it))
        try:
            sj = json.loads((d / "suite.json").read_text(encoding="utf-8"))
            ins = sj.get("inputs") if isinstance(sj, Mapping) else None
            plan.dev_external[name] = {
                str(x.get("content_id"))
                for x in ins or []
                if isinstance(x, Mapping) and x.get("role") == "external"
            }
        except (OSError, ValueError, AttributeError) as e:
            plan.fail(
                "inputs.dev_qa_lineage",
                "input_invalid",
                f"dev {name}: suite.json 의 inputs 를 읽지 못함({type(e).__name__}) — 원 반입 계보를 확인할 수 없습니다",
            )
        plan.opens.append(LP.OpenInput(part, name, cid, items))
    missing = [s for s in LP.OPEN_PARTS if s not in seen]
    if missing:
        plan.fail(
            "inputs.leak_parts",
            "input_invalid",
            f"열린 몫 묶음이 빠졌습니다 — {missing}(dev 에 둘 다: "
            + ", ".join(f"{q.name} ← {s}" for s, q in LP.OPEN_PARTS.items())
            + ") — 일부 문항이 빠진 목록은 내지 않습니다",
        )
    plan.opens.sort(key=lambda o: o.part.name)


def _short(cid: str) -> str:
    return cid.rsplit(":", 1)[-1][:12]


def read_qa(plan: LeakPlan, p: EvalParams, root: Path) -> None:
    """원 반입(qa_jsonl) → 열린 몫 문항마다 접기 전 원 질문(규칙 leakprint-1b §50.1 ①~④). 먼저 계보 검사(inputs.dev_qa_lineage):
    받은 qa 의 content_id 집합 = 각 dev 묶음 suite.json inputs 의 external content_id 집합. 다르면 원 질문을 찾지 않음(다른 판 반입으로 찾지 않게).
    기록은 id 만 먼저 보고 묶음 문항 id 에 든 것의 질문만 담는다 — 몫 밖 기록의 글은 담지 않음(§50.1 시험 ⓑⓒ). 오류 글에는 수·content_id 꼬리만."""
    got = FF._read_art_list(plan, root, "qa", p.qa or [], ("qa_jsonl",), False)  # type: ignore[arg-type]  # noqa: SLF001
    have = {cid for _r, cid, _d, _m in got}
    want_ids = {o.part.name: {str(it.get("id")) for it in o.items} for o in plan.opens}
    bad = {n: s for n, s in sorted(plan.dev_external.items()) if s != have}
    if bad or len(got) != len(p.qa or []):
        if bad:
            plan.fail(
                "inputs.dev_qa_lineage",
                "input_invalid",
                "원 반입 qa 가 열린 묶음을 지은 반입과 다릅니다 — qa "
                + str(sorted(_short(c) for c in have))
                + " · "
                + " · ".join(
                    f"{n} 의 external {sorted(_short(c) for c in s)}" for n, s in bad.items()
                )
                + "(다른 판 반입으로 원 질문을 찾지 않음 — 묶음 suite.json 의 external 과 같은 판을 qa 로 줍니다)",
            )
        return
    need = set().union(*want_ids.values()) if want_ids else set()
    orig: dict[str, str] = {}
    clash = 0
    for _r, _cid, d, _m in got:
        for r in _rows(d, "records"):
            rid = r.get("id") if isinstance(r, Mapping) else None
            if not isinstance(rid, str) or rid not in need:
                continue  # 몫 밖 기록 — 글을 보지도 담지도 않음
            # pbench holdout.external_item 과 같은 식
            q0 = (r.get("prompt") or {}).get("question") or ""
            q0 = q0 if isinstance(q0, str) else ""
            if rid in orig and orig[rid] != q0:
                clash += 1
            orig.setdefault(rid, q0)
    if clash:
        plan.fail(
            "inputs.dev_qa_lineage",
            "input_invalid",
            f"원 반입에 같은 문항 id 가 다른 질문으로 {clash}번 나옵니다 — 원 질문을 하나로 정할 수 없음",
        )
    for o in plan.opens:
        o.orig_q = {i: orig[i] for i in want_ids[o.part.name] if i in orig}


def read_inputs(plan: LeakPlan, p: EvalParams, root: Path) -> None:
    read_near_index(plan, p, root)
    read_dev(plan, p, root)
    read_qa(plan, p, root)
    for o in plan.opens:  # 원 질문도 산출에 실리면 안 되는 글(eval.no_eval_text) — 묶음 문항 몫만
        plan.open_texts.update(q for q in (o.orig_q or {}).values() if q.strip())


def assemble(plan: LeakPlan) -> None:
    """줄 짓기 + 전수 집계 ③(시작 전) — 하나라도 어기면 input_invalid(산출 없음)."""
    if (
        plan.rules is None
        or plan.near_dup is None
        or plan.near_dup_raw is None
        or plan.near_cid is None
    ):
        return
    for o in plan.opens:
        if o.orig_q is None:
            continue
        _its, _folded, miss, odd = LP.unfolded_items(o)
        if miss:
            plan.fail(
                "inputs.dev_qa_lineage",
                "input_invalid",
                f"몫 {o.part.name} 원 반입에서 못 찾은 문항 {miss} — 일부 문항이 빠진 목록은 내지 않습니다",
            )
        if odd:
            plan.fail(
                "inputs.dev_qa_lineage",
                "input_invalid",
                f"몫 {o.part.name} 묶음 질문이 원 반입 질문과도, 그 질문에 지문을 접은 꼴과도 다른 문항 {odd}"
                " — 같은 판 반입인데 어긋나면 묶음을 지은 도구의 결함일 수 있어 멈춥니다",
            )
    b = LP.build(
        plan.opens, plan.index_rows, plan.rules, plan.near_dup, plan.near_cid, plan.near_dup_raw
    )
    for msg in LP.part_problems(b.by_part_in, b.rows):
        plan.fail("inputs.leak_parts", "input_invalid", msg)
    plan.built = b


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> LeakPlan:
    plan = LeakPlan()
    for k in sorted(set(raw) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS and got.get(k) != dflt.get(k))
    if bad or p.near_index is None or len(p.dev or []) != len(LP.OPEN_PARTS) or not p.qa:
        plan.fail(
            "leakprint.params_consistent",
            "param_invalid",
            f"leakprint 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · near_index {'있음' if p.near_index else '없음'} · "
            f"dev 입력 {len(p.dev or [])}개(열린 개발 묶음 정확히 {len(LP.OPEN_PARTS)}개) · "
            f"qa 입력 {len(p.qa or [])}개(열린 묶음을 지은 원 반입 — 1개 이상)(받는 칸: {list(KEYS)} — 표본 실행 limit 없음: 목록은 전수만)",
        )
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    read_inputs(plan, p, root)
    if (
        plan.rules is not None and plan.near_dup is not None
    ):  # 다른 입력 문제가 있어도 전수 집계는 함께 알림
        try:
            assemble(plan)
        except (OSError, ValueError, KeyError, TypeError) as e:
            plan.fail("inputs.leak_parts", "input_invalid", f"지문 짓기 실패 — {type(e).__name__}")
    plan.engine_versions = FF.zstd_versions()
    rv = revoked_problems(
        root, [x["content_id"] for x in parents_of(p)] + [r.content_id for r in p.qa or []]
    )
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.key = derivation_key(p, engine_versions=plan.engine_versions)
    if name:
        hit, why = keyindex.lookup(Path(out), plan.key, tool=TOOL, name=name)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hit = hit
                plan.notes.append(f"같은 derivation_key 의 지문 목록 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def type_problems(art: Path) -> tuple[list[str], dict[str, Any] | None, list[dict[str, Any]]]:
    """eval_leak_fingerprints 타입 checks(rules_same 제외 — 입력을 다시 읽어야 함) — (문제, list.json, 줄)."""
    probs: list[str] = []
    shards: list[str] = []
    for pth in sorted(art.rglob("*")):
        if pth.is_dir():
            continue
        parts = pth.relative_to(art).as_posix().split("/")
        if len(parts) == 1 and parts[0] in TOP_FILES or parts[0] == M.LOGS_DIR:
            continue
        if len(parts) == 2 and parts[0] == "items" and parts[1].startswith("shard_"):
            shards.append(parts[1])
            continue
        probs.append(f"layout.leak_shards: 모르는 파일 {'/'.join(parts)}")
    if sorted(shards) != [f"shard_{i:06d}.jsonl.zst" for i in range(len(shards))]:
        probs.append(
            f"layout.leak_shards: items 샤드가 shard_000000 부터 빈칸 없이가 아님({sorted(shards)[:3]})"
        )
    head: dict[str, Any] | None = None
    try:
        head = json.loads((art / "list.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        probs.append(f"layout.leak_shards: list.json 을 읽지 못함 — {e}")
    rows: list[dict[str, Any]] = []
    try:
        files, _sp = shard_files(art, "items")
        rows = [x for f in files for x in iter_jsonl_zst(f)]
    except (OSError, ValueError, UnicodeDecodeError) as e:
        probs.append(f"jsonl.parse_utf8: items — {e}")
    probs += LP.row_problems(rows)
    if head is not None:
        lp = LP.list_problems(head)
        probs += lp
        if not lp:
            probs += LP.complete_problems(head, rows)
    else:
        probs.append("leak.parts_complete: list.json 이 없음")
    probs += LP.order_problems(rows)
    return probs, head if isinstance(head, dict) else None, rows


def _all_strings(x: Any) -> Iterator[str]:
    if isinstance(x, str):
        yield x
    elif isinstance(x, Mapping):
        for v in x.values():
            yield from _all_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _all_strings(v)


def no_text_problems(
    art: Path, rows: Sequence[Any], texts: set[str], vocab: Sequence[str] | None
) -> list[str]:
    """eval.no_eval_text — 산출(줄·list.json 전부·measures)의 어느 문자열 값도 열린 묶음 문항의 질문·지시·보기·정답 글과 같지 않음. 글 길이만 알림.
    키 이름(도구가 정한 칸 이름)은 보지 않음. 예외는 **하나뿐**: list.json `near_dup.answer_token_vocab` 의 답 표지 값 목록이 입력 색인 run 의
    `params.near_dup.answer_token_vocab`(vocab)과 **값이 같을 때만** 그 목록을 뺌(「ㄱ」 같은 한 글자 답 표지가 짧은 보기 글과 같아 거짓 경보가 나므로 —
    plan-reviewer 131115Z 조건 2). 값이 다르거나 입력을 모르면 빼지 않음. rules·near_dup 의 다른 하위 칸은 모두 검사."""
    blobs: list[Any] = [list(rows)]
    for nm in ("list.json", M.MEASURES_NAME):
        try:
            doc = json.loads((art / nm).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if nm == "list.json" and isinstance(doc, dict):
            nd = doc.get("near_dup")
            if (
                vocab is not None
                and isinstance(nd, Mapping)
                and nd.get("answer_token_vocab") == list(vocab)
            ):
                doc = {
                    **doc,
                    "near_dup": {k: v for k, v in nd.items() if k != "answer_token_vocab"},
                }
        blobs.append(doc)
    hits = sorted({s for b in blobs for s in _all_strings(b) if s in texts})
    if hits:
        return [
            f"eval.no_eval_text: 산출에 입력 문항 글과 같은 문자열 {len(hits)}개(길이 {sorted(len(h) for h in hits)[:5]})"
        ]
    return []


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    """타입 checks(layout.leak_shards·jsonl.parse_utf8·leak.fields·leak.parts_complete·leak.rules_same·entry.order_by_key)
    + 도구 고유 둘(eval.leakprint_covers — 입력을 다시 읽어 같은 줄·머리·measure · 전수 집계 ③ 다시 · eval.no_eval_text) + 공통 셋."""
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    probs, head, rows = type_problems(art)
    try:
        p = EvalParams.model_validate(dict(params))
        plan = LeakPlan(params=p)
        if p.near_index is None:
            raise Fail("input_invalid", "near_index 칸이 없음", item="eval.leakprint_covers")
        read_inputs(plan, p, root)
        if plan.failures:
            raise Fail(
                "input_invalid",
                "; ".join(f"{f.item}: {f.error}" for f in plan.failures[:3]),
                item="eval.leakprint_covers",
            )
    except Fail as e:
        return [
            *probs,
            f"eval.leakprint_covers: 입력을 다시 읽지 못함 — {e.error_type}: {e.message}",
        ] + common_artifact_problems(art, MEASURES)
    except Exception as e:  # noqa: BLE001 — 다시 읽기 실패도 검사 실패로
        return [
            *probs,
            f"eval.leakprint_covers: 입력을 다시 읽지 못함 — {type(e).__name__}",
        ] + common_artifact_problems(art, MEASURES)
    assert (
        plan.rules is not None
        and plan.near_dup is not None
        and plan.near_dup_raw is not None
        and plan.near_cid is not None
    )
    if head is not None and LP.canonical(head.get("rules")) != LP.canonical(plan.rules):
        probs.append("leak.rules_same: list.json rules 가 near_index index.json rules 와 다름")
    want = LP.build(
        plan.opens, plan.index_rows, plan.rules, plan.near_dup, plan.near_cid, plan.near_dup_raw
    )
    probs += [f"eval.leakprint_covers: {m}" for m in LP.part_problems(want.by_part_in, rows)]
    if [LP.canonical(r) for r in rows] != [LP.canonical(r) for r in want.rows]:
        diff = sum(
            1 for a, b in zip(rows, want.rows, strict=False) if LP.canonical(a) != LP.canonical(b)
        )
        probs.append(
            f"eval.leakprint_covers: 입력에서 다시 지은 줄과 다름 — 다시 셈 {len(want.rows)} · 산출 {len(rows)} · 같은 자리 다른 줄 {diff}"
        )
    if head is not None and head != want.list_json:
        ks = sorted(
            k for k in set(head) | set(want.list_json) if head.get(k) != want.list_json.get(k)
        )
        probs.append(f"eval.leakprint_covers: list.json 이 다시 지은 것과 다름 — 칸 {ks}")
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
        for nm, w in (
            (MEASURE, LP.measure(want, plan.near_cid)),
            (KEYS_MEASURE, LP.keys_measure(want.rows, want.unfolded)),
        ):
            if meas.get(nm) != w:
                ks = sorted(
                    k
                    for k in set(w) | set(meas.get(nm) or {})
                    if w.get(k) != (meas.get(nm) or {}).get(k)
                )
                probs.append(f"eval.leakprint_covers: measure {nm} 가 다시 셈과 다름 — 칸 {ks}")
    except (OSError, ValueError) as e:
        probs.append(f"eval.leakprint_covers: measures.json 을 읽지 못함 — {e}")
    vocab = (plan.near_dup_raw or {}).get("answer_token_vocab")
    probs += no_text_problems(art, rows, plan.open_texts, vocab)
    return probs + common_artifact_problems(art, MEASURES)


# ═══════════════════════════ 실행 ═══════════════════════════


def run(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert (
        p is not None
        and plan.key is not None
        and plan.built is not None
        and plan.near_cid is not None
    )
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    b = plan.built
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / "list.json", b.list_json)
    F.write_sharded(w.path / "items", b.rows, ROWS_PER_SHARD)
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: LP.measure(b, plan.near_cid),
            KEYS_MEASURE: LP.keys_measure(b.rows, b.unfolded),
            "eval.test_knobs": test_knobs,
            "eval.wall_seconds": round(time.monotonic() - t0, 3),
            "eval.peak_rss_mb": peak_rss_mb(),
        },
    )
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={"log_level": p.log_level},
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = postcheck(w.path, body["params"] | {"log_level": p.log_level}, input_root(out))
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs[:8]), item=f"postcheck.{ROLE}")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": TYPE,
            "provenance_class": "derived",
            "parents": parents_of(p),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": FF.ENGINE,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(
                ALL_ALLOW
            ),  # 산출에 문항 글이 없음(해시·길이·밴드 열쇠만) — 입력 권리를 싣지 않음(parents 는 기록)
            "measures": M.MEASURES_NAME,
        }
    )
    if test_knobs is None:
        keyindex.record(out, plan.key, final)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


def _precheck_doc(plan: LeakPlan) -> dict[str, Any]:
    f0 = plan.failures[0]
    return {
        "error_type": f0.error,
        "exit_code": exit_code(f0.error),
        "failures": [
            {"item": f.item, "error": f.error, "message": f.message, "recovery": recovery(f.error)}
            for f in plan.failures
        ],
    }


def cmd_run(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = precheck(raw, out, name=(bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME)
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            n = len(plan.built.rows) if plan.built else 0
            print(
                f"{TOOL}: 시작 전 검사 통과(다섯 몫 지문 {n}줄) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
            return 0
        write_json_atomic(Path(a.run_dir) / "precheck.json", _precheck_doc(plan))
        return exit_code(plan.failures[0].error)
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / "status.json"
    try:
        res = run(bundle, out, argv, t0)
        write_json_atomic(
            status,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        print(f"{TOOL}: 끝 — {ROLE} {res[ROLE]}")
        return 0
    except FF.PrecheckFailed as e:
        write_json_atomic(status, FF._failure_doc(e.failures, t0))  # noqa: SLF001
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, FF._failure_doc([Finding(e.item, e.error_type, e.message)], t0))  # noqa: SLF001
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = FF._failure_doc(
            [Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0
        )  # noqa: SLF001
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
        traceback.print_exc()
        return 1
