# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(P·CL·FF·QU·SC·TL·A·M·F); 명령 줄 출력
"""명령 `probe` — 학습 중 망각 문항(forgetting_probe) 미리 렌더·기준 점수(docs/tools/eval.md §30 · cpt.md §15.8 · §15.8a · 사람 결정 D2-0569 ⑦ · D2-0579 [4]).

    python -m pmodel_eval probe --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: model(checkpoint_hf — 학습의 init: 토크나이저·렌더 선언·기준 점수) · watch(일반 능력 감시 벤치 반입 qa_jsonl 여럿) · dev(개발 기출 열린 개발 묶음
eval_suite 여럿 — 선택) · qc(품질 확인 제외 목록 qc_exclusions 여럿 — 선택). 산출: forgetting_probe(probe.json + records/ 샤드).
기준 로그 확률은 evaluate 와 같은 엔진(hf — 단일 장·fp32·고정 배치 BATCH_V1)으로 init 을 잼. 줄 묶음(PROBE_CHUNK_V1 줄)마다
`<output>/_partial/<key>/probe/chunk_{k:06d}.jsonl` 에 원자적으로 쓰고, 다시 돌리면 다 쓴 묶음은 건너뜀(v1 16.6 GPU-h 사고) — commit 뒤 지움.
시험 손잡이 `PMODEL_EVAL_BREAK=probe_kill:<n>[,probe_chunk:<m>]` — n 번째 새 묶음을 쓴 직후 프로세스를 죽임(일부러 죽였다가 재개 시험).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import traceback
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, knobs
from . import forms as F
from . import formsflow as FF
from . import probe as P
from . import qcuse as QU
from . import suitecheck as SC
from . import tokline as TL
from ._vendor import access as A
from ._vendor import keyindex
from ._vendor import manifest as M
from .ckcheck import checkpoint_problems
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import EvalParams
from .runtime import (
    Fail,
    Finding,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    iter_jsonl_zst,
    machine_roots,
    peak_rss_mb,
    read_input,
    revoked_problems,
    rights_min,
    rights_of,
    run_context_paths,
    sample_problem,
    shard_files,
    write_json,
    write_json_atomic,
)

COMMAND = "probe"
ROLE = "probe"
TYPE = "forgetting_probe"
DEFAULT_NAME = "eval-probe"
MEASURE = "eval.probe"
MEASURES = (
    MEASURE,
    "eval.determinism",
    "eval.peak_gpu_mb",
    "eval.sample",
    "eval.test_knobs",
    "eval.wall_seconds",
    "eval.peak_rss_mb",
)
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid)
KEYS = ("model", "watch", "dev", "qc", "qc_seed", "engine", "ci_seed", "limit", "log_level")
ENGINE_DISTS = (
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "accelerate",
    "huggingface-hub",
)
#: 기준 점수 부분 산출 묶음(줄 수) — 이 수마다 디스크에 씀
PROBE_CHUNK_V1 = 2048
#: records 샤드 하나의 줄 수
LINES_PER_SHARD = 20000
PARTIAL_STAGE = "probe"
TOP = {"probe.json", "manifest.json", "measures.json", "resolved_config.yaml"}
MEMORY_SHARE = 0.9


@dataclass
class ProbePlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    model_dir: Path | None = None
    model_m: dict[str, Any] = field(default_factory=dict)
    tier: str | None = "main"  # genflow.lik_chat_findings 가 읽음(채팅 틀 렌더는 main 만)
    chat: Any = None  # chatlik.ChatLik — 채팅 틀 선언 체크포인트(render-3)
    render: str = "render-1"
    watch: list[tuple[str, Path, dict[str, Any], str, list[dict[str, Any]]]] = field(
        default_factory=list
    )  # (content_id, 폴더, manifest, 원천, 기록)
    dev: list[tuple[str, Path, dict[str, Any], list[dict[str, Any]]]] = field(default_factory=list)
    qc_lists: list[QU.QcList] = field(default_factory=list)
    qc_inputs: list[tuple[str, Path, dict[str, Any]]] = field(default_factory=list)
    built: P.Built | None = None
    lines: list[dict[str, Any]] = field(default_factory=list)  # ref_logprobs 없는 줄(id 순)
    dropped: Counter[str] = field(default_factory=Counter)
    questions_in: int = 0
    questions_taken: int = 0
    vocab_size: int = 0
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: dict[str, Any]) -> dict[str, Any]:
    out = {k: raw.get(k) for k in KEYS if k not in ("log_level",)}
    if out.get("qc") is None:
        out.pop("qc", None)
    if out.get("dev") is None:
        out.pop("dev", None)
    return out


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
    assert p.model is not None
    out = [{"role": "model", "content_id": p.model.content_id}]
    out += [{"role": "watch", "content_id": r.content_id} for r in p.watch or []]
    out += [{"role": "dev", "content_id": r.content_id} for r in p.dev or []]
    out += [{"role": "qc", "content_id": r.content_id} for r in p.qc or []]
    return out


def derivation_key(p: EvalParams, *, line: str | None, engine_versions: dict[str, str]) -> str:
    body = resolved_body(p)
    return M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=p.engine,
        engine_versions=dict(engine_versions),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([FF.SRC_DIR], FF.REPO_ROOT),
        image_digest=None,
        tokenizer_line=line,
        chat_line=None,
        seed=p.ci_seed,
    )


# ═══════════════════════════ 입력 읽기(precheck · 종료 검사 공용) ═══════════════════════════


def read_records(d: Path) -> list[dict[str, Any]]:
    files, probs = shard_files(d, "records")
    if probs:
        raise Fail("input_invalid", "; ".join(probs), item="inputs.boundary_recheck")
    out: list[dict[str, Any]] = []
    for f in files:
        out.extend(iter_jsonl_zst(f))
    out.sort(key=lambda r: str(r.get("id")))
    return out


def _decl(model_dir: Path) -> dict[str, Any]:
    try:
        d = json.loads((model_dir / "checkpoint.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    v = d.get("declaration")
    return v if isinstance(v, dict) else {}


def _vocab_size(model_dir: Path) -> int:
    from tokenizers import Tokenizer  # noqa: PLC0415 — 가벼운 의존(공통 §A8)

    return int(
        Tokenizer.from_file(str(model_dir / "tokenizer" / "tokenizer.json")).get_vocab_size(
            with_added_tokens=True
        )
    )


def qc_closure(lists: list[QU.QcList]):
    """제외 목록 → (후보 [{id, source}] → {item_id: 사유}) · 전수 정책 원천 · 단위 판정."""
    if not lists:
        return None, set(), {}

    def drop(items: list[dict[str, Any]]) -> dict[str, str]:
        return dict(QU.plan(lists, items).drops)

    checked = {
        s
        for ql in lists
        for s, v in (ql.header.get("sources") or {}).items()
        if str(v.get("policy")) == "checked_only"
    }
    units: dict[str, bool | None] = {}
    for ql in lists:
        for u, d in (ql.header.get("units") or {}).items():
            units[str(u)] = d.get("meets")
    return drop, checked, units


def assemble(plan: ProbePlan, p: EvalParams) -> None:
    """고르기 → 줄(토큰) — plan.built·plan.lines·plan.dropped. 렌더·토크나이저는 plan.chat·plan.model_dir 에서."""
    from .engines import hf  # noqa: PLC0415 — encoder·bos_prefix 는 tokenizers·파일만

    assert plan.model_dir is not None
    r = P.rule()
    drop, checked, units = qc_closure(plan.qc_lists)
    watch = {src: recs for _c, _d, _m, src, recs in plan.watch}
    dev: list[dict[str, Any]] = sorted(
        (it for _c, _d, _m, items in plan.dev for it in items), key=lambda x: str(x["id"])
    )
    try:
        b = P.build(
            watch,
            dev,
            r=r,
            qc_drop=drop,
            checked_sources=checked,
            qc_seed=p.qc_seed,
            qc_units=units,
        )
    except ValueError as e:
        raise Fail("param_invalid", str(e), item="probe.params_consistent") from e
    plan.built = b
    plan.dropped = Counter(b.dropped)
    enc = hf.encoder(plan.model_dir / "tokenizer" / "tokenizer.json")
    prefix = hf.bos_prefix(plan.model_dir)
    max_len = int(
        json.loads((plan.model_dir / "model" / "config.json").read_text(encoding="utf-8"))[
            "max_position_embeddings"
        ]
    )
    taken: Counter[str] = Counter()
    lines: list[dict[str, Any]] = []
    plan.questions_in = len(b.entries)
    for e in b.entries:  # (bench, item_id) 순 — limit = 벤치마다 앞 N 문항
        if p.limit is not None and taken[e.bench] >= p.limit:
            plan.dropped["beyond_limit"] += 1
            continue
        ls = P.lines_of(e, enc, prefix, plan.chat)
        if P.too_long(ls, max_len):
            plan.dropped["prompt_too_long"] += 1
            continue
        taken[e.bench] += 1
        lines += ls
    lines.sort(key=lambda x: x["id"])
    plan.lines = lines
    plan.questions_taken = sum(taken.values())
    for nm in list(b.benches):  # 길이·표본으로 문항이 다 빠진 벤치도 빠진 벤치로
        if nm not in b.excluded and taken.get(nm, 0) == 0:
            b.excluded[nm] = "no_items"


def read_inputs(plan: ProbePlan, p: EvalParams, root: Path, *, for_postcheck: bool = False) -> None:
    """model·watch·dev·qc 를 읽어 plan 에 채움(precheck 와 종료 검사의 다시 짓기가 같이 씀) — 실패는 plan.fail."""
    is_sample = p.limit is not None
    assert p.model is not None
    try:
        plan.model_dir, plan.model_m = read_input(root, "model", p.model, ("checkpoint_hf",))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return
    if not for_postcheck:
        try:
            why = sample_problem(plan.model_m, plan.model_dir, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = str(e)
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    r = P.rule()
    known = {str(s["source"]) for s in r.doc["watch"]}
    seen: dict[str, str] = {}
    for _role, cid, d, m in FF._read_art_list(
        plan, root, "watch", p.watch or [], ("qa_jsonl",), is_sample
    ):  # type: ignore[arg-type]  # noqa: SLF001
        try:
            recs = read_records(d)
        except Fail as e:
            plan.fail(
                "inputs.boundary_recheck", e.error_type, f"watch {m.get('name')}: {e.message}"
            )
            continue
        srcs = sorted({str(x.get("source")) for x in recs})
        if len(srcs) != 1:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"watch 입력 {m.get('name')} 의 원천이 하나가 아님({srcs[:4]}) — 원천마다 반입 하나",
            )
            continue
        src = srcs[0]
        if src not in known:
            plan.fail(
                "inputs.source_known",
                "input_invalid",
                f"watch 입력 {m.get('name')} 의 원천 {src} 가 망각 문항 규칙 {r.name} 에 없음(받는 원천: {sorted(known)})",
            )
            continue
        if src in seen:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"원천 {src} 의 반입이 둘({seen[src]} · {m.get('name')}) — 원천마다 하나",
            )
            continue
        seen[src] = str(m.get("name"))
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"watch 입력 {m.get('name')} 의 rights.evaluate = deny",
            )
        plan.watch.append((cid, d, m, src, recs))
    dev_ids: dict[str, str] = {}
    for _role, cid, d, m in FF._read_art_list(
        plan, root, "dev", p.dev or [], ("eval_suite",), is_sample
    ):  # type: ignore[arg-type]  # noqa: SLF001
        try:
            tier = A.read_tier(d)
        except A.AccessDenied as e:
            plan.fail("inputs.dev_open", "input_invalid", str(e))
            continue
        if tier in A.SEALED:
            plan.fail(
                "inputs.dev_open",
                "input_invalid",
                f"dev 입력 {m.get('name')} 은 봉인 tier({tier}) — 개발 기출 감시는 열린 개발 묶음만(최종 보존·보조는 학습 중에 열지 않음, eval.md §27.5)",
            )
            continue
        try:
            items, sp = SC.boundary_problems(d)
        except Fail as e:
            plan.fail("inputs.boundary_recheck", e.error_type, f"dev {m.get('name')}: {e.message}")
            continue
        if sp:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"dev {m.get('name')} 경계 검사 실패: " + "; ".join(sp[:5]),
            )
            continue
        dup = sorted(i["id"] for i in items if i["id"] in dev_ids)
        if dup:
            plan.fail(
                "inputs.dev_disjoint",
                "input_invalid",
                f"dev 묶음 둘에 같은 문항 {len(dup)}개(예: {dup[0]}) — 개발 묶음끼리 겹치지 않아야 함",
            )
        for i in items:
            dev_ids[i["id"]] = str(m.get("name"))
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"dev 입력 {m.get('name')} 의 rights.evaluate = deny",
            )
        plan.dev.append((cid, d, m, items))
    for i, ref in enumerate(p.qc or []):
        try:
            qd, qm = read_input(root, f"qc[{i}]", ref, ("qc_exclusions",))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
            continue
        ql, probs = QU.load(ref.content_id, qd)
        for item, msg in probs:
            plan.fail(item, "input_invalid", msg)
        if ql is not None:
            plan.qc_lists.append(ql)
            plan.qc_inputs.append((ref.content_id, qd, qm))


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> ProbePlan:
    from . import genflow  # noqa: PLC0415 — 채팅 틀 선언 읽기(render-3) 공용

    plan = ProbePlan()
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS and got.get(k) != dflt.get(k))
    miss = [k for k in ("model", "watch") if not getattr(p, k)]
    if bad or miss:
        plan.fail(
            "probe.params_consistent",
            "param_invalid",
            f"probe 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · 빠진 칸 {miss}(받는 칸: {list(KEYS)})",
        )
    if p.engine != "hf":
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"probe 의 기준 점수 엔진은 hf 만(evaluate 보기 문자 우도와 같은 계산) — engine = {p.engine}",
        )
    if plan.failures:
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    read_inputs(plan, p, root)
    if plan.model_dir is None:
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    cprobs = checkpoint_problems(plan.model_dir, manifest_line=plan.model_m.get("tokenizer_line"))
    if knobs.fake_engine():
        cprobs = [c for c in cprobs if "엔진이 없어" not in c]
    if cprobs:
        eng = [c for c in cprobs if "엔진이 없어" in c]
        plan.fail(
            "inputs.boundary_recheck",
            "engine_missing" if eng else "input_invalid",
            "model 경계 검사: " + "; ".join(cprobs[:5]),
        )
    # tokenizer.probes_match
    try:
        tp = TL.probes_match_problems(
            plan.model_dir / "tokenizer",
            json.loads((plan.model_dir / "tokenizer-audit.json").read_text(encoding="utf-8")),
        )
        if tp:
            plan.fail("tokenizer.probes_match", "input_invalid", "; ".join(tp))
    except ImportError as e:
        plan.fail("tokenizer.probes_match", "engine_missing", f"tokenizers 가 없음 — {e}")
    except (OSError, ValueError) as e:
        plan.fail("tokenizer.probes_match", "input_invalid", f"tokenizer-audit.json — {e}")
    # 렌더(체크포인트 선언) — from_tokenizer 면 render-3, 아니면 render-1
    genflow.lik_chat_findings(plan, p)  # type: ignore[arg-type]
    plan.render = "render-3" if plan.chat is not None else "render-1"
    if (
        plan.qc_lists and not plan.failures
    ):  # qc.related — 목록 원천이 후보와 하나도 안 겹치면 멈춤(엉뚱한 목록이 조용히 0 개를 빼지 않게)
        cands = [
            {"id": x["id"], "source": src} for _c, _d, _m, src, recs in plan.watch for x in recs
        ]
        cands += [
            {"id": x["id"], "source": str(x.get("source"))}
            for *_r, items in plan.dev
            for x in items
        ]
        for item, msg in QU.plan(plan.qc_lists, cands).problems:
            plan.fail(item, "input_invalid", msg)
    if not plan.failures:
        try:
            assemble(plan, p)
        except Fail as e:
            plan.fail(e.item, e.error_type, e.message)
        except (OSError, ValueError, KeyError) as e:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"줄 짓기 실패 — {type(e).__name__}: {e}",
            )
    if not plan.failures:
        fw = [ln for ln in plan.lines if ln["part"] == "forgetting_watch"]
        if not fw:
            plan.fail(
                "probe.parts_present",
                "input_invalid",
                "일반 능력 감시(forgetting_watch) 줄이 하나도 없습니다 — 경보 벤치 반입·제외 목록을 확인합니다",
            )
        if not any(
            (
                plan.built.benches[b]["in_alarm_avg"]
                and plan.built.benches[b]["part"] == "forgetting_watch"
                and b not in plan.built.excluded
            )
            for b in plan.built.benches
        ):  # type: ignore[union-attr]
            plan.fail(
                "probe.parts_present",
                "input_invalid",
                "경보 평균에 드는 벤치가 하나도 없습니다(법률 하위만 남음)",
            )
        try:
            plan.vocab_size = _vocab_size(plan.model_dir)
            vp = P.vocab_problems(plan.lines, plan.vocab_size)
            if vp:
                plan.fail("probe.tokenizer_line_matches", "input_invalid", vp[0])
        except (ImportError, OSError, ValueError) as e:
            plan.fail(
                "tokenizer.probes_match",
                "engine_missing",
                f"토크나이저 어휘 크기를 읽지 못함 — {e}",
            )
    # env.*
    if knobs.fake_engine():
        plan.engine_versions, eprobs = engine_status(("tokenizers",))
        plan.notes.append(
            "가짜 엔진(PMODEL_EVAL_ENGINE=fake) — GPU·메모리 검사는 하지 않음, 산출물은 시험 표지가 붙음"
        )
    else:
        plan.engine_versions, eprobs = engine_status(ENGINE_DISTS)
        if not eprobs:
            _gpu_findings(plan)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    assert p.model is not None
    rv = revoked_problems(
        root,
        [p.model.content_id]
        + [r.content_id for r in p.watch or []]
        + [r.content_id for r in p.dev or []]
        + [r.content_id for r in p.qc or []],
    )
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if plan.failures:
        return plan
    plan.key = derivation_key(
        p, line=plan.model_m.get("tokenizer_line"), engine_versions=plan.engine_versions
    )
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
                plan.notes.append(f"같은 derivation_key 의 망각 문항 완성본을 재사용({why})")
    return plan


def _gpu_findings(plan: ProbePlan) -> None:
    from .engines import hf  # noqa: PLC0415

    assert plan.model_dir is not None
    ok, n, gname = hf.gpu_status()
    if not ok or n < 1:
        plan.fail(
            "env.gpu",
            "gpu_unavailable",
            "torch.cuda 가 GPU 를 보지 못합니다(CUDA_VISIBLE_DEVICES·드라이버 확인)",
        )
        return
    plan.notes.append(f"GPU: {gname}")
    try:
        cfg = json.loads((plan.model_dir / "model" / "config.json").read_text(encoding="utf-8"))
        meta = json.loads((plan.model_dir / "checkpoint.json").read_text(encoding="utf-8"))
        longest = max((len(ln["prompt_ids"]) + 8 for ln in plan.lines), default=0)
        est = (
            int(meta.get("params") or 0) * 2
            + longest * hf.BATCH_V1 * int(cfg.get("vocab_size", 0)) * 4
        )
        cap = hf.device_memory_bytes()
        if est > MEMORY_SHARE * cap:
            plan.fail(
                "env.memory_estimate",
                "gpu_memory_insufficient",
                f"추론 메모리 추정 {est / 1e9:.2f} GB 가 GPU 한 장({cap / 1e9:.0f} GB)의 {int(MEMORY_SHARE * 100)}% 를 넘음",
            )
        plan.notes.append(f"추론 메모리 추정 {est / 1e9:.3f} GB(가장 긴 프롬프트 {longest} 토큰)")
    except (OSError, ValueError, KeyError) as e:
        plan.fail(
            "env.memory_estimate", "input_invalid", f"메모리 추정에 쓸 모델 파일을 읽지 못함 — {e}"
        )


# ═══════════════════════════ 기준 점수(부분 산출·재개) ═══════════════════════════


def _break_opts() -> dict[str, int]:
    out: dict[str, int] = {}
    for tok in knobs.brk().split(","):
        k, _, v = tok.partition(":")
        if k in ("probe_kill", "probe_chunk") and v.isdigit():
            out[k] = int(v)
    return out


def _load_chunk(path: Path, lines: list[dict[str, Any]]) -> list[list[float]] | None:
    try:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return None
    if [(r.get("id"), r.get("sha")) for r in rows] != [(ln["id"], P.line_sha(ln)) for ln in lines]:
        return None
    return [[float(x) for x in r["lp"]] for r in rows]


def _write_chunk(path: Path, lines: list[dict[str, Any]], lps: list[list[float]]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        "".join(
            json.dumps(
                {"id": ln["id"], "sha": P.line_sha(ln), "lp": lp}, sort_keys=True, allow_nan=False
            )
            + "\n"
            for ln, lp in zip(lines, lps, strict=True)
        ),
        encoding="utf-8",
    )
    os.replace(tmp, path)


def score_resumable(scorer: Any, lines: list[dict[str, Any]], partial: Path) -> dict[str, int]:
    """줄(id 순)을 PROBE_CHUNK_V1 줄씩 엔진에 넘겨 보기별 로그 확률 합을 ref_logprobs 에 채움 — 묶음마다 원자적 쓰기, 다 쓴 묶음은 건너뜀."""
    opts = _break_opts() if knobs.fake_engine() or knobs.brk() else {}
    chunk = opts.get("probe_chunk") or PROBE_CHUNK_V1
    kill = opts.get("probe_kill")
    partial.mkdir(parents=True, exist_ok=True)
    reused = written = n = 0
    for k, i in enumerate(range(0, len(lines), chunk)):
        n += 1
        part = lines[i : i + chunk]
        path = partial / f"chunk_{k:06d}.jsonl"
        got = _load_chunk(path, part)
        if got is None:
            reqs = [(ln["prompt_ids"], o) for ln in part for o in ln["option_ids"]]
            res = scorer.logprobs(reqs)
            got, pos = [], 0
            for ln in part:
                kk = len(ln["option_ids"])
                got.append([float(s) for s, _n, _g in res[pos : pos + kk]])
                pos += kk
            _write_chunk(path, part, got)
            written += 1
            if (
                kill is not None and written >= kill
            ):  # 시험 손잡이 — 일부러 죽임(SIGKILL 과 같은 꼴: 정리 없이 끝)
                os._exit(137)
        else:
            reused += 1
        for ln, lp in zip(part, got, strict=True):
            ln["ref_logprobs"] = lp
    return {"chunks": n, "reused": reused, "chunk_lines": chunk}


# ═══════════════════════════ 산출 ═══════════════════════════


def batch_doc() -> dict[str, Any]:
    from .engines import hf  # noqa: PLC0415

    return {
        "engine": "hf",
        "dtype": "float32",
        "device": "single",
        "rows_per_batch": hf.BATCH_V1,
        "chunk_lines": PROBE_CHUNK_V1,
        "order": "줄 id 순으로 chunk_lines 줄씩 한 묶음 → 묶음 안 요청(줄마다 보기 순) → 순전파 줄(한 토큰 이어쓰기는 같은 프롬프트끼리 한 줄) → (줄 길이, 첫 요청 번호) 순 → rows_per_batch 줄씩 오른쪽 채움",
        "single_token_merge": True,
    }


def probe_doc(plan: ProbePlan) -> dict[str, Any]:
    b = plan.built
    assert b is not None and plan.params is not None and plan.params.model is not None
    per = Counter(str(ln["bench"]) for ln in plan.lines)
    owner = {}
    for ql in plan.qc_lists:
        for s in ql.header.get("sources") or {}:
            owner[str(s)] = ql.content_id
    benches = []
    for nm in sorted(b.benches, key=lambda x: (P.PARTS.index(b.benches[x]["part"]), x)):
        if nm in b.excluded:
            continue
        d = b.benches[nm]
        src = d.get("source")
        if src is None:  # 개발 묶음 — 문항 원천의 목록
            srcs = sorted({str(it.get("source")) for *_r, items in plan.dev for it in items})
            qref = owner.get(srcs[0]) if len(srcs) == 1 else None
        else:
            qref = owner.get(str(src))
        benches.append(
            {
                "name": nm,
                "part": d["part"],
                "subset_rule": d["subset_rule"],
                "items": per.get(nm, 0),
                "in_alarm_avg": bool(d["in_alarm_avg"]),
                "qc_ref": qref,
            }
        )
    return {
        "benches": benches,
        "excluded_benches": [{"name": k, "reason": v} for k, v in sorted(b.excluded.items())],
        "tokenizer_line": plan.model_m.get("tokenizer_line"),
        "render": plan.render,
        "init": plan.params.model.content_id,
        "batch": batch_doc(),
        "items": len(plan.lines),
    }


def measure_of(
    plan: ProbePlan, doc: dict[str, Any], part_info: dict[str, int] | None
) -> dict[str, Any]:
    b = plan.built
    assert b is not None
    bench_map = {x["name"]: x for x in doc["benches"]}
    base = P.baseline(plan.lines, bench_map)
    parts: dict[str, Any] = {}
    for part in P.PARTS:
        bs = [x["name"] for x in doc["benches"] if x["part"] == part]
        parts[part] = {
            "benches": bs,
            "questions": sum(base["by_bench"].get(x, {}).get("questions", 0) for x in bs),
            "lines": sum(x["items"] for x in doc["benches"] if x["part"] == part),
        }
    r = P.rule()
    return {
        "rule": r.name,
        "rule_sha256": r.sha256,
        "render": plan.render,
        "parts": parts,
        "baseline": base,
        "ledger": {
            "unit": "문항",
            "in": b.candidates,
            "out": plan.questions_taken,
            "dropped": {k: int(plan.dropped.get(k, 0)) for k in P.DROP_REASONS},
        },
        "by_source": b.by_source,
        "qc": {
            "content_ids": [ql.content_id for ql in plan.qc_lists],
            "applied": bool(plan.qc_lists),
        },
        "partial": part_info,
    }


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def read_artifact(art: Path) -> tuple[Any, list[dict[str, Any]], list[str]]:
    probs: list[str] = []
    names = {p.name for p in art.iterdir() if p.is_file()}
    dirs = {p.name for p in art.iterdir() if p.is_dir()}
    if names - TOP or (dirs - {"records", M.LOGS_DIR}):
        probs.append(
            f"layout.records_shards: probe.json·records/ 밖의 파일·폴더 {sorted((names - TOP) | (dirs - {'records', M.LOGS_DIR}))}"
        )
    files, sp = shard_files(art, "records")
    probs += [f"layout.records_shards: {x}" for x in sp]
    lines: list[dict[str, Any]] = []
    try:
        for f in files:
            lines.extend(iter_jsonl_zst(f))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        probs.append(f"jsonl.parse_utf8: records — {e}")
    try:
        doc = json.loads((art / "probe.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        probs.append(f"probe.shape: probe.json 을 읽지 못함 — {e}")
        doc = None
    return doc, lines, probs


def tokenizer_line_problems(
    doc: Any,
    lines: list[dict[str, Any]],
    art_m: dict[str, Any] | None,
    model_dir: Path,
    model_m: dict[str, Any],
) -> list[str]:
    """probe.tokenizer_line_matches(소비자 requires — 받는 쪽이 init 토크나이저와 대조): probe.json.tokenizer_line = 산출 manifest
    tokenizer_line = 받는 체크포인트 manifest tokenizer_line, 모든 토큰 id < 그 토크나이저 어휘 크기. cpt 가 같은 대조를 함(C5)."""
    tag = "probe.tokenizer_line_matches"
    want = model_m.get("tokenizer_line")
    got = doc.get("tokenizer_line") if isinstance(doc, dict) else None
    probs = []
    if got != want or (art_m is not None and art_m.get("tokenizer_line") != want):
        probs.append(
            f"{tag}: 망각 문항의 토크나이저 계보 {str(got)[:20]}…(manifest {str((art_m or {}).get('tokenizer_line'))[:20]}…)가 "
            f"체크포인트 {str(want)[:20]}… 와 다름 — 다른 토크나이저로 렌더한 문항은 받지 않음"
        )
    if isinstance(doc, dict) and doc.get("init") != model_m.get("content_id"):
        probs.append(f"{tag}: probe.json.init 이 체크포인트 content_id 와 다름")
    try:
        probs += P.vocab_problems(lines, _vocab_size(model_dir))
    except (ImportError, OSError, ValueError) as e:
        probs.append(f"{tag}: 체크포인트 토크나이저 어휘 크기를 읽지 못함 — {e}")
    return probs


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    doc, lines, probs = read_artifact(art)
    probs += P.shape_problems(doc, lines)
    if probs:
        return probs + common_artifact_problems(art, MEASURES)
    try:
        art_m = M.read_manifest(art)
    except (M.ManifestError, ValueError):
        art_m = None
    try:
        p = EvalParams.model_validate(dict(params))
        plan = ProbePlan(params=p)
        read_inputs(plan, p, root, for_postcheck=True)
        if plan.failures or plan.model_dir is None:
            raise Fail(
                "input_invalid",
                "; ".join(f.message for f in plan.failures[:3]) or "model 없음",
                item="eval.probe_recompute",
            )
        from . import genflow  # noqa: PLC0415

        genflow.lik_chat_findings(plan, p)  # type: ignore[arg-type]
        plan.render = "render-3" if plan.chat is not None else "render-1"
        assemble(plan, p)
    except Fail as e:
        return probs + [
            f"eval.probe_recompute: 입력에서 다시 짓지 못함 — {e.error_type}: {e.message}"
        ]
    except Exception as e:  # noqa: BLE001 — 다시 짓기 실패도 검사 실패로
        return probs + [f"eval.probe_recompute: 입력에서 다시 짓지 못함 — {type(e).__name__}: {e}"]
    assert plan.model_dir is not None
    probs += tokenizer_line_problems(doc, lines, art_m, plan.model_dir, plan.model_m)
    # eval.probe_recompute — 줄(ref_logprobs 뺀 칸)·probe.json(batch 제외 없음)·measure 다시 셈
    strip = [{k: v for k, v in ln.items() if k != "ref_logprobs"} for ln in lines]
    want_lines = plan.lines
    if strip != want_lines:
        diff = next(
            (i for i, (a, b) in enumerate(zip(strip, want_lines, strict=False)) if a != b),
            min(len(strip), len(want_lines)),
        )
        probs.append(
            f"eval.probe_recompute: 입력에서 다시 지은 줄과 산출 줄이 다름(줄 수 {len(strip)} 대 {len(want_lines)}, 처음 다른 자리 {diff})"
        )
    else:
        for ln, w in zip(lines, want_lines, strict=True):
            w["ref_logprobs"] = ln["ref_logprobs"]
        want_doc = probe_doc(plan)
        if want_doc != doc:
            diff = sorted(k for k in set(want_doc) | set(doc) if want_doc.get(k) != doc.get(k))
            probs.append(f"eval.probe_recompute: probe.json 이 다시 지은 것과 다름 — 칸 {diff}")
        try:
            meas = (
                json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8")).get(MEASURE) or {}
            )
            want_m = measure_of(plan, want_doc, meas.get("partial"))
            if meas != want_m:
                diff = sorted(k for k in set(want_m) | set(meas) if want_m.get(k) != meas.get(k))
                probs.append(
                    f"eval.probe_recompute: measure {MEASURE} 가 다시 셈과 다름 — 칸 {diff}"
                )
        except (OSError, ValueError):
            pass
    # eval.probe_law_outside_avg — 원천 기록을 다시 읽어 법 경계를 따로 셈(배정 코드와 독립)
    recs = {str(x["id"]): x for _c, _d, _m, _s, rs in plan.watch for x in rs}
    probs += P.law_guard_problems(lines, {b["name"]: b for b in doc["benches"]}, recs, P.rule())
    probs += absolute_path_problems(art, machine_roots(root), check="eval.no_absolute_paths")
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
        and plan.model_dir is not None
        and p.model is not None
    )
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    from .engines import hf  # noqa: PLC0415

    if knobs.fake_engine():
        from .engines.fake import FakeScorer  # noqa: PLC0415 — 시험 손잡이로만 고르는 엔진

        scorer: Any = FakeScorer()
    else:
        scorer = hf.HFScorer(
            plan.model_dir / "model",
            seed=p.ci_seed,
            deterministic=knobs.brk() != "nondeterministic",
        )
    partial = Path(out) / "_partial" / plan.key.split(":", 1)[-1] / PARTIAL_STAGE
    part_info = score_resumable(scorer, plan.lines, partial)
    peak = scorer.peak_gpu_mb()
    det = scorer.determinism
    del scorer
    doc = probe_doc(plan)
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / "probe.json", doc)
    F.write_sharded(w.path / "records", plan.lines, LINES_PER_SHARD)
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: measure_of(plan, doc, part_info),
            "eval.determinism": det,
            "eval.peak_gpu_mb": peak,
            "eval.sample": {
                "limit": p.limit,
                "units_in": plan.questions_in,
                "units_taken": plan.questions_taken,
            }
            if p.limit is not None
            else None,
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
    rights = rights_min(
        rights_of(plan.model_m),
        *[rights_of(m) for _c, _d, m, _s, _r in plan.watch],
        *[rights_of(m) for _c, _d, m, _i in plan.dev],
    )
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
                "engine": p.engine,
                "engine_versions": plan.engine_versions,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": plan.model_m.get("tokenizer_line"),
            "chat_line": None,
            "rights": rights,
            "measures": M.MEASURES_NAME,
        }
    )
    shutil.rmtree(partial.parent, ignore_errors=True)
    if test_knobs is None:
        keyindex.record(out, plan.key, final)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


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
            print(
                f"{TOOL}: 시작 전 검사 통과(문항 {plan.questions_taken} · 줄 {len(plan.lines)}) — 같은 명령을 --precheck-only 없이 돌립니다"
            )
            return 0
        f0 = plan.failures[0]
        write_json_atomic(
            Path(a.run_dir) / "precheck.json",
            {
                "error_type": f0.error,
                "exit_code": exit_code(f0.error),
                "failures": [
                    {
                        "item": f.item,
                        "error": f.error,
                        "message": f.message,
                        "recovery": recovery(f.error),
                    }
                    for f in plan.failures
                ],
            },
        )
        return exit_code(f0.error)
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status = run_dir / ("status.sample.json" if raw.get("limit") is not None else "status.json")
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
