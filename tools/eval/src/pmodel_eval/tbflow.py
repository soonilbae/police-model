# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한두 글자 별칭(TB·FF·N·M); 명령 줄 출력
"""명령 `trainblock` — 외부 벤치 차단 목록(blocklist — 파생 층만) 생산(docs/tools/eval.md §21.2.3 · §34 · 사람 결정 D2-0545 ① · D2-0546 · D2-0647 ⑦).

    python -m pmodel_eval trainblock --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]

입력: bench_qa(평가 전용 반입 qa_jsonl **하나 이상** — 반입마다 원천 하나) · suites(떼어 둔 몫 평가 묶음 held_suite 여럿 — 선택).
파라미터: limit(표본 — 반입마다 기록 id 순 앞 N, 묶음마다 문항 id 순 앞 N).
산출: blocklist(타입 blocklist — id 층 0 줄, 파생 층 = 질문·질문 + 정답 열쇠, 규칙 tb-1). 산출에 문항 글이 없어 권리를 내리지 않음(parents 는 기록만).
CPU 만 — 엔진 없음, 결정적(같은 입력이면 바이트 같음). 받는 쪽 = mix `blocklist_add`(파생 층만·norm-1 — mix 규칙 bm-1 로 학습 기록마다 대조).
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
from . import blocknorm as N
from . import forms as F
from . import formsflow as FF
from . import trainblock as TB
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
    revoked_problems,
    rights_of,
    run_context_paths,
    shard_files,
    write_json,
    write_json_atomic,
)

COMMAND = "trainblock"
ROLE = "blocklist"
TYPE = "blocklist"
DEFAULT_NAME = "blocklist-ext"
MEASURE = "eval.trainblock"
MEASURES = (MEASURE, "eval.sample", "eval.test_knobs", "eval.wall_seconds", "eval.peak_rss_mb")
#: 이 명령이 받는 칸(그 밖 칸이 기본값이 아니면 param_invalid)
KEYS = ("bench_qa", "suites", "limit", "log_level")
#: 파생 층 샤드 하나의 줄 수(pbench 차단 목록과 같은 값)
ROWS_PER_SHARD = 50_000
KNOWN_NORMS = (N.NORM_VERSION,)
TOP_FILES = {"blocklist.json", "manifest.json", "measures.json", "resolved_config.yaml"}
DERIVED_FIELDS = {"key", "kind", "item_id"}
DERIVED_KINDS = (
    "question",
    "question_answer",
    "title_answer",
)  # types.toml blocklist.enums.derived_kind 사본
HEADER_KEYS = {"norm_version", "key_rule", "layers", "inputs"}


@dataclass
class Bench:
    content_id: str
    dir: Path
    manifest: dict[str, Any]
    source: str
    records: list[dict[str, Any]]
    records_in: int


@dataclass
class Suite:
    content_id: str
    dir: Path
    manifest: dict[str, Any]
    task: str
    registry: str | None
    lines: list[dict[str, Any]]
    items_in: int


@dataclass
class TbPlan:
    params: EvalParams | None = None
    failures: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    benches: list[Bench] = field(default_factory=list)
    suites: list[Suite] = field(default_factory=list)
    registry: str | None = None
    built: TB.Built | None = None
    engine_versions: dict[str, str] = field(default_factory=dict)
    key: str | None = None
    hit: Path | None = None

    def fail(self, item: str, error: str, message: str) -> None:
        self.failures.append(Finding(item, error, message))


# ═══════════════════════════ 정체성 ═══════════════════════════


def identity_params(raw: Mapping[str, Any]) -> dict[str, Any]:
    out = {k: raw.get(k) for k in KEYS if k != "log_level"}
    if not out.get("suites"):
        out.pop("suites", None)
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
    out = [{"role": "bench_qa", "content_id": r.content_id} for r in p.bench_qa or []]
    out += [{"role": "suites", "content_id": r.content_id} for r in p.suites or []]
    return out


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


# ═══════════════════════════ 입력 읽기(precheck · 종료 검사 공용) ═══════════════════════════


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


def _limited(rows: list[dict[str, Any]], limit: int | None) -> list[dict[str, Any]]:
    """id 순 앞 N 개의 문항 id 에 드는 줄(묶음은 한 문항 여러 줄)."""
    if limit is None:
        return rows
    ids = sorted({str(r.get("id")) for r in rows})[:limit]
    keep = set(ids)
    return [r for r in rows if str(r.get("id")) in keep]


def read_inputs(plan: TbPlan, p: EvalParams, root: Path, *, for_postcheck: bool = False) -> None:
    """bench_qa·suites 를 읽어 plan 에 채움 — 실패는 plan.fail."""
    is_sample = p.limit is not None
    got = FF._read_art_list(plan, root, "bench_qa", p.bench_qa or [], ("qa_jsonl",), is_sample)  # type: ignore[arg-type]  # noqa: SLF001
    got_s = FF._read_art_list(plan, root, "suites", p.suites or [], ("held_suite",), is_sample)  # type: ignore[arg-type]  # noqa: SLF001
    if for_postcheck:  # 종료 검사는 표본 여부를 다시 막지 않음(같은 입력을 다시 읽을 뿐)
        plan.failures = [f for f in plan.failures if f.item != "inputs.not_sample"]
    seen_src: dict[str, str] = {}
    for _role, cid, d, m in got:
        name = str(m.get("name"))
        rt = rights_of(m)
        if rt["train"] != "deny" or rt["evaluate"] == "deny":
            plan.fail(
                "inputs.bench_eval_only",
                "input_invalid",
                f"학습에 쓰는 원천을 차단 입력에 넣었습니다 — bench_qa `{name}`(rights.train = {rt['train']}, evaluate = {rt['evaluate']}). "
                "평가 전용 반입 산출(sources.toml 권리 train = deny)만 넣습니다 — 학습 원천을 넣으면 그 원천의 학습 문답이 통째로 빠집니다",
            )
        if rt["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"bench_qa `{name}` 의 rights.evaluate = deny",
            )
        try:
            recs = list(_rows(d, "records"))
        except Fail as e:
            plan.fail(e.item, e.error_type, f"bench_qa {name}: {e.message}")
            continue
        srcs = sorted({str(x.get("source")) for x in recs})
        if len(srcs) != 1:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"bench_qa `{name}` 의 원천이 하나가 아닙니다({srcs[:4]}{' 기록 0' if not recs else ''}) — 반입 하나 = 원천 하나",
            )
            continue
        src = srcs[0]
        if src in seen_src:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"원천 {src} 가 bench_qa 에 두 번 있습니다(`{seen_src[src]}` · `{name}`) — 반입마다 원천 하나, 같은 원천은 한 번",
            )
            continue
        seen_src[src] = name
        recs.sort(key=lambda x: str(x.get("id")))
        plan.benches.append(Bench(cid, d, m, src, _limited(recs, p.limit), len(recs)))
    seen_task: dict[str, str] = {}
    for _role, cid, d, m in got_s:
        name = str(m.get("name"))
        if rights_of(m)["evaluate"] == "deny":
            plan.fail(
                "rights.evaluate_allowed",
                "rights_action_denied",
                f"suites `{name}` 의 rights.evaluate = deny",
            )
        try:
            head = json.loads((d / "held_suite.json").read_text(encoding="utf-8"))
            lines = list(_rows(d, "items"))
        except Fail as e:
            plan.fail(e.item, e.error_type, f"suites {name}: {e.message}")
            continue
        except (OSError, ValueError) as e:
            plan.fail("inputs.manifest", "input_invalid", f"suites {name}: held_suite.json — {e}")
            continue
        task = head.get("task") if isinstance(head, Mapping) else None
        bad = [
            str(x.get("id"))
            for x in lines
            if not isinstance(x.get("block_view"), Mapping)
            or set(x["block_view"]) != {"question", "answer"}
        ]
        if not isinstance(task, str) or not task or bad:
            plan.fail(
                "inputs.manifest",
                "input_invalid",
                f"suites `{name}`: 머리 task 가 없거나 block_view{{question, answer}} 가 없는 줄 {len(bad)}개(예 {bad[:2]})",
            )
            continue
        if task in seen_task:
            plan.fail(
                "inputs.one_source_each",
                "input_invalid",
                f"과제 {task} 의 묶음이 suites 에 두 번 있습니다(`{seen_task[task]}` · `{name}`) — 과제마다 묶음 하나",
            )
            continue
        seen_task[task] = name
        reg = next(
            (
                str(x.get("content_id"))
                for x in head.get("inputs") or []
                if isinstance(x, Mapping) and x.get("role") == "registry"
            ),
            None,
        )
        lines.sort(key=lambda x: (str(x.get("id")), str(x.get("task"))))
        n_items = len({str(x.get("id")) for x in lines})
        plan.suites.append(Suite(cid, d, m, task, reg, _limited(lines, p.limit), n_items))
    regs = sorted({s.registry for s in plan.suites if s.registry is not None})
    if len(regs) > 1:
        plan.fail(
            "inputs.suites_one_registry",
            "input_invalid",
            "suites 의 보존 목록이 하나가 아닙니다("
            + ", ".join(f"{s.task}={str(s.registry)[14:26]}" for s in plan.suites if s.registry)
            + ") — 묶음 단계들의 registry `@v<N>` 을 같은 판으로 맞춥니다",
        )
    plan.registry = regs[0] if len(regs) == 1 else None


def assemble(plan: TbPlan) -> None:
    plan.built = TB.build(
        [(b.source, b.records) for b in plan.benches],
        [(s.task, s.lines) for s in plan.suites],
    )


def empty_problems(b: TB.Built) -> list[tuple[str, str, str]]:
    """(item, 오류, 메시지) — 원천·묶음마다 열쇠 > 0 이고 no_question = 0, 전체 열쇠 > 0(eval.trainblock_source_nonzero · 전체 합)."""
    out: list[tuple[str, str, str]] = []
    for src, st in sorted(b.by_source.items()):
        n = sum(st.keys.values())
        if n == 0 or st.no_question:
            out.append(
                (
                    "trainblock.keys_present",
                    "trainblock_source_empty",
                    f"{src}에서 지은 열쇠가 {n} · 질문 글이 빈 기록(원천 제외 표시 없음)이 {st.no_question} 입니다 — "
                    "반입 기록의 질문 칸과 지시문 칸을 확인합니다",
                )
            )
    for task, st2 in sorted(b.by_suite.items()):
        n = sum(st2["keys"].values())
        if n == 0:
            out.append(
                (
                    "trainblock.keys_present",
                    "trainblock_source_empty",
                    f"묶음 {task} 에서 지은 열쇠가 0 입니다(문항 {st2['items']}) — 묶음 줄의 block_view 를 확인합니다",
                )
            )
    if not b.derived:
        out.append(
            (
                "trainblock.keys_present",
                "trainblock_empty",
                "열쇠가 0 입니다 — 입력 반입 산출의 질문 칸을 확인합니다",
            )
        )
    return out


def inputs_doc(p: EvalParams) -> list[dict[str, str]]:
    return parents_of(p)


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(raw: dict[str, Any], out: Path, *, name: str | None = None) -> TbPlan:
    plan = TbPlan()
    for k in sorted(set(raw) & set(OUTDATED)):
        plan.fail("params.outdated", "param_invalid", f"없어진 키 `{k}` — {OUTDATED[k]}")
    p = FF._validate(raw, plan)  # type: ignore[arg-type]  # noqa: SLF001
    if p is None:
        return plan
    plan.params = p
    dflt = EvalParams().model_dump(mode="json")
    got = p.model_dump(mode="json")
    bad = sorted(k for k in raw if k not in KEYS and got.get(k) != dflt.get(k))
    if bad or not p.bench_qa:
        plan.fail(
            "trainblock.params_consistent",
            "param_invalid",
            f"trainblock 칸이 맞지 않습니다 — 받지 않는 칸 {bad} · bench_qa 입력 {len(p.bench_qa or [])}개(하나 이상 — 평가 전용 반입 전부)"
            f"(받는 칸: {list(KEYS)})",
        )
        FF._writable(out, plan)  # type: ignore[arg-type]  # noqa: SLF001
        return plan
    root = input_root(out)
    read_inputs(plan, p, root)
    if not plan.failures:
        try:
            assemble(plan)
        except (OSError, ValueError, KeyError, TypeError) as e:
            plan.fail(
                "inputs.boundary_recheck",
                "input_invalid",
                f"열쇠 짓기 실패 — {type(e).__name__}: {e}",
            )
    if plan.built is not None:
        for item, err, msg in empty_problems(plan.built):
            plan.fail(item, err, msg)
    plan.engine_versions = FF.zstd_versions()
    ids = [r.content_id for r in p.bench_qa or []] + [r.content_id for r in p.suites or []]
    rv = revoked_problems(root, ids)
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
                plan.notes.append(f"같은 derivation_key 의 차단 목록 완성본을 재사용({why})")
    return plan


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def blocklist_problems(art: Path) -> tuple[list[str], dict[str, Any] | None, list[dict[str, Any]]]:
    """blocklist 타입 checks ∪ requires — (문제, blocklist.json, 파생 층 줄)."""
    probs: list[str] = []
    idx: dict[str, list[str]] = {"ids": [], "derived": []}
    for pth in sorted(art.rglob("*")):
        if pth.is_dir():
            continue
        rel = pth.relative_to(art).as_posix()
        parts = rel.split("/")
        if len(parts) == 1 and parts[0] in TOP_FILES or parts[0] == M.LOGS_DIR:
            continue
        if len(parts) == 2 and parts[0] in idx and parts[1].startswith("shard_"):
            idx[parts[0]].append(parts[1])
            continue
        probs.append(f"layout.blocklist_shards: 모르는 파일 {rel}")
    for layer, names in idx.items():
        want = [f"shard_{i:06d}.jsonl.zst" for i in range(len(names))]
        if sorted(names) != want:
            probs.append(
                f"layout.blocklist_shards: {layer} 샤드가 shard_000000 부터 빈칸 없이가 아님({sorted(names)[:3]})"
            )
    head: dict[str, Any] | None = None
    try:
        head = json.loads((art / "blocklist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        probs.append(f"blocklist.header: blocklist.json 을 읽지 못함 — {e}")
    rows: dict[str, list[dict[str, Any]]] = {"ids": [], "derived": []}
    for layer in rows:
        try:
            files, sp = shard_files(art, layer)
            rows[layer] = [x for f in files for x in iter_jsonl_zst(f)]
        except (OSError, ValueError, UnicodeDecodeError) as e:
            probs.append(f"jsonl.parse_utf8: {layer} — {e}")
    bad_f = [
        r
        for r in rows["derived"]
        if not isinstance(r, dict)
        or set(r) != DERIVED_FIELDS
        or r.get("kind") not in DERIVED_KINDS
        or not isinstance(r.get("item_id"), str)
        or not r.get("item_id")
        or not isinstance(r.get("key"), str)
        or len(r["key"]) != 71
        or not r["key"].startswith("sha256:")
        or any(c not in "0123456789abcdef" for c in r["key"][7:])
    ]
    if bad_f:
        probs.append(
            f"entry.required_fields: 파생 층 줄 {len(bad_f)}개가 {{key, kind, item_id}} 꼴이 아님(예 {str(bad_f[0])[:120]})"
        )
    keys = [str(r.get("key")) for r in rows["derived"] if isinstance(r, dict)]
    if any(a >= b for a, b in zip(keys, keys[1:], strict=False)):
        probs.append("entry.order_by_key: 파생 층이 key 코드포인트 오름차순·중복 없음이 아님")
    if rows["ids"]:
        need = {"unit_id", "doc_id", "item_key", "train_policy"}
        if any(not isinstance(r, dict) or set(r) != need for r in rows["ids"]):
            probs.append(
                "entry.required_fields: id 층 줄의 키가 {unit_id, doc_id, item_key, train_policy} 가 아님"
            )
    if head is not None:
        if not isinstance(head, dict) or set(head) != HEADER_KEYS:
            probs.append(
                f"blocklist.header: 키가 {sorted(HEADER_KEYS)} 가 아님({sorted(head) if isinstance(head, dict) else head!r})"
            )
        else:
            lay = head.get("layers") or {}
            if lay != {"ids": len(rows["ids"]), "derived": len(rows["derived"])}:
                probs.append(
                    f"blocklist.header: layers {lay} ≠ 줄 수 ids {len(rows['ids'])} · derived {len(rows['derived'])}"
                )
            if head.get("norm_version") not in KNOWN_NORMS:
                probs.append(
                    f"blocklist.norm_declared: norm_version {head.get('norm_version')!r} 를 모름(아는 판 {KNOWN_NORMS})"
                )
    return probs, head if isinstance(head, dict) else None, rows["derived"]


#: 도구가 정한 값 낱말 — 산출에 늘 있는 글(벤치 보기 글과 우연히 같아도 문항 글이 아님: 실데이터에서 MMLU-Pro 보기 「key」「kind」 같은 낱말)
TOOL_WORDS = frozenset(
    {*DERIVED_KINDS, *TB.QUESTION_FROM, "bench_qa", "suites", N.NORM_VERSION, TB.RULE}
)


def _all_strings(x: Any) -> Iterator[str]:
    """JSON 값의 문자열(키 이름은 도구가 정한 칸 이름·원천 이름이라 빼고 값만) — 도구 낱말 제외."""
    if isinstance(x, str):
        if x not in TOOL_WORDS:
            yield x
    elif isinstance(x, Mapping):
        for v in x.values():
            yield from _all_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _all_strings(v)


def no_text_problems(art: Path, derived: Sequence[Mapping[str, Any]], plan: TbPlan) -> list[str]:
    """eval.no_eval_text — 산출(머리·measure·파생 층)의 어느 문자열도 입력의 질문·지시·정답·보기 글과 같지 않음."""
    texts: set[str] = set()
    for b in plan.benches:
        for r in b.records:
            pr = r.get("prompt") or {}
            for v in (
                pr.get("question"),
                pr.get("instruction"),
                (r.get("answer") or {}).get("text"),
            ):
                if isinstance(v, str) and v.strip():
                    texts.add(v)
            for o in pr.get("options") or []:
                if isinstance(o, Mapping) and isinstance(o.get("text"), str) and o["text"].strip():
                    texts.add(o["text"])
    for s in plan.suites:
        for ln in s.lines:
            bv = ln.get("block_view") or {}
            for v in (bv.get("question"), bv.get("answer")):
                if isinstance(v, str) and v.strip():
                    texts.add(v)
    blobs: list[Any] = [list(derived)]
    for nm in ("blocklist.json", M.MEASURES_NAME):
        try:
            blobs.append(json.loads((art / nm).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    hits = sorted({s for b in blobs for s in _all_strings(b) if s in texts})
    if hits:
        return [
            f"eval.no_eval_text: 산출에 입력 문항 글과 같은 문자열 {len(hits)}개(길이 {sorted(len(h) for h in hits)[:5]})"
        ]
    return []


def postcheck(art: Path, params: dict[str, Any], root: Path | None = None) -> list[str]:
    """blocklist checks ∪ requires + 도구 고유 넷(covers·source_nonzero·ids_empty·no_eval_text) + 공통 셋."""
    art = Path(art)
    if root is None:
        root = input_root(art.parents[2])
    probs, head, derived = blocklist_problems(art)
    try:
        p = EvalParams.model_validate(dict(params))
        plan = TbPlan(params=p)
        read_inputs(plan, p, root, for_postcheck=True)
        if plan.failures:
            raise Fail(
                "input_invalid",
                "; ".join(f.message for f in plan.failures[:3]),
                item="eval.trainblock_covers",
            )
    except Fail as e:
        return [
            *probs,
            f"eval.trainblock_covers: 입력을 다시 읽지 못함 — {e.error_type}: {e.message}",
        ] + common_artifact_problems(art, MEASURES)
    except Exception as e:  # noqa: BLE001 — 다시 읽기 실패도 검사 실패로
        return [
            *probs,
            f"eval.trainblock_covers: 입력을 다시 읽지 못함 — {type(e).__name__}: {e}",
        ] + common_artifact_problems(art, MEASURES)
    benches = [(b.source, b.records) for b in plan.benches]
    suites = [(s.task, s.lines) for s in plan.suites]
    want = TB.recount(benches, suites)
    have = {
        str(r["key"]): (str(r["kind"]), str(r["item_id"])) for r in derived if isinstance(r, dict)
    }
    if set(have) != set(want):
        miss, extra = set(want) - set(have), set(have) - set(want)
        probs.append(
            f"eval.trainblock_covers: 입력에서 다시 지은 열쇠 {len(want)} 대 산출 파생 층 {len(have)} — 빠짐 {len(miss)} · 남는 것 {len(extra)}"
        )
    else:
        diff = sorted(k for k in want if want[k] != have[k])
        if diff:
            probs.append(
                f"eval.trainblock_covers: kind·item_id 가 다시 셈과 다른 열쇠 {len(diff)}개"
            )
    plan.built = TB.build(benches, suites)
    for _item, _err, msg in empty_problems(plan.built):
        probs.append(f"eval.trainblock_source_nonzero: {msg}")
    if head is not None:
        if head.get("layers", {}).get("ids") != 0 or (art / "ids").exists():
            probs.append("eval.trainblock_ids_empty: id 층이 0 줄·샤드 0 개가 아님")
        want_head = TB.header(plan.built, inputs_doc(p))
        if head != want_head:
            diff = sorted(k for k in set(head) | set(want_head) if head.get(k) != want_head.get(k))
            probs.append(
                f"eval.trainblock_covers: blocklist.json 이 다시 지은 것과 다름 — 칸 {diff}"
            )
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8")).get(MEASURE)
        want_m = TB.measure(plan.built, registry=plan.registry)
        if meas != want_m:
            diff = sorted(
                k for k in set(want_m) | set(meas or {}) if want_m.get(k) != (meas or {}).get(k)
            )
            probs.append(f"eval.trainblock_covers: measure {MEASURE} 가 다시 셈과 다름 — 칸 {diff}")
    except (OSError, ValueError) as e:
        probs.append(f"eval.trainblock_covers: measures.json 을 읽지 못함 — {e}")
    probs += no_text_problems(art, derived, plan)
    return probs + common_artifact_problems(art, MEASURES)


# ═══════════════════════════ 실행 ═══════════════════════════


def sample_doc(plan: TbPlan, p: EvalParams) -> dict[str, Any] | None:
    if p.limit is None:
        return None
    return {
        "limit": p.limit,
        "units_in": sum(b.records_in for b in plan.benches) + sum(s.items_in for s in plan.suites),
        "units_taken": sum(len(b.records) for b in plan.benches)
        + sum(len({str(x.get("id")) for x in s.lines}) for s in plan.suites),
    }


def run(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    name = (bundle.get("outputs") or {}).get(ROLE) or DEFAULT_NAME
    plan = precheck(bundle.get("params") or {}, out, name=name)
    if plan.failures:
        raise FF.PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None and plan.key is not None and plan.built is not None
    test_knobs = knobs.measure()
    if plan.hit is not None and test_knobs is None:
        return {ROLE: plan.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    b = plan.built
    body = resolved_body(p)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_json(w.path / "blocklist.json", TB.header(b, inputs_doc(p)))
    F.write_sharded(w.path / "derived", b.derived, ROWS_PER_SHARD)
    M.write_resolved_config(w.path, body=body)
    write_json(
        w.path / M.MEASURES_NAME,
        {
            MEASURE: TB.measure(b, registry=plan.registry),
            "eval.sample": sample_doc(plan, p),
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
            ),  # 산출에 문항 글이 없음(열쇠 해시만) — 입력 권리를 싣지 않음(parents 는 기록)
            "measures": M.MEASURES_NAME,
        }
    )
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
            b = plan.built
            print(
                f"{TOOL}: 시작 전 검사 통과(반입 {len(plan.benches)} · 묶음 {len(plan.suites)} · 열쇠 {len(b.derived) if b else 0})"
                " — 같은 명령을 --precheck-only 없이 돌립니다"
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
