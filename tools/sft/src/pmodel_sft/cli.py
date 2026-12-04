# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한두 글자 별칭·계약 오류 이름; 명령 줄 출력
"""sft 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4, 공통 §A1).

    python -m pmodel_sft train --params <attempt>/params.json --out <output_dir> --run-dir <run_dir> [--precheck-only]
    python -m pmodel_sft train-part --params … --out … --run-dir …     (C 의 지점 조각 — 산출 point·train_state·trace, sft.md §8.1)
    python -m pmodel_sft train-keep --params … --out … --run-dir …     (train + save_epoch 바퀴 끝 저장점 epoch_point — sft.md §42.22)
    python -m pmodel_sft train-adapter --params … --out … --run-dir …  (train 과 같은 학습 · 병합 없이 어댑터 산출 adapter — sft.md §42.28 ③)
    python -m pmodel_sft export-adapter --params … --out … --run-dir … (끝난 LoRA 병합 산출에서 어댑터를 꺼냄 — sft.md §42.28 ④)
    python -m pmodel_sft split --params … --out … --run-dir …          (학습·검증 공통 분할 sft_split — sft.md §42.31 판 1.1 · CPU)
    python -m pmodel_sft trained-ids --params … --out … --run-dir …    (학습 run 의 학습 가능·실제 학습·검증 id 집합 sft_trained_ids — §42.32 · CPU · 읽기 전용)
    python -m pmodel_sft compare-ids --params … --out … --run-dir …    (두 trained-ids 의 양방향 집합 차 수 sft_ids_compare — §42.31 판 1.3 · CPU)
    python -m pmodel_sft postcheck <산출물 디렉터리>
    python -m pmodel_sft toolspec [--check|--write]

산출(train): final(checkpoint_native, 꼴 hf — 틀 출처의 토크나이저·생성 설정·선언을 바이트 그대로, LoRA 면 병합 가중치 + adapter/) · trace(sft_trace). parents = records·init(·chat_source),
rights = 그 입력들의 최솟값(공통 §A9). train-part(S4): point(checkpoint_native — 지점 가중치) · train_state(sft_state — 다음 조각이 이어 받음) · trace. 시험용 env `PMODEL_SFT_BREAK`(knobs.py) — 켜진 산출은 measure sft.test_knobs 를 남기고 캐시 포인터에 올리지 않음.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, extrap, knobs
from . import chat as C
from . import data as D
from . import schedule as SC
from . import segment as SG
from . import toolspec as TS
from ._vendor import keyindex
from ._vendor import manifest as M
from .errors import exit_code, recovery
from .meaning import MEASURES_MEANING
from .params import NO_TRAIN_COMMANDS
from .runtime import (
    Fail,
    Finding,
    peak_rss_mb,
    rights_min,
    rights_of,
    run_context_paths,
    write_json,
    write_json_atomic,
)

DEFAULT_OUTPUTS = {
    "final": "sft-final",
    "trace": "sft-trace",
    "report": "sft-preflight",
    "point": "sft-point",
    "train_state": "sft-state",
    "epoch_point": "sft-epoch-point",
    "adapter": "sft-adapter",
    "partition": "sft-split",
    "ids": "sft-trained-ids",
    "compare": "sft-ids-compare",
}
#: 〔S-full — §42.31〕 검증 손실 지점 파일 자리(부분 산출 폴더 안 — 끊고 이으면 이미 잰 지점은 다시 재지 않음)
VAL_DIR = "val_points"
#: 〔A2 — §42.22 ②〕 train-keep 의 바퀴 끝 내보내기 자리(부분 산출 폴더 안 — 완료 표지 = <걸음>/model/ 이 있음, 공용 엔진 Checkpointer 의 export)
EPOCH_POINT_DIR = "epoch_point"
PARTIAL_DIR = "_partial"
TOK_ROOT = "sft-tok"


class _PrecheckFailed(Exception):
    def __init__(self, failures: list[Finding]) -> None:
        super().__init__(failures[0].message)
        self.failures = failures


def _failure_doc(failures: list[Finding], t0: float) -> dict[str, Any]:
    first = failures[0]
    return {
        "state": "failed",
        "error_type": first.error,
        "exit_code": exit_code(first.error),
        "message": first.message,
        "failures": [
            {"item": f.item, "error": f.error, "message": f.message, "recovery": recovery(f.error)}
            for f in failures
        ],
        "cached": {},
        "seconds": round(time.monotonic() - t0, 3),
    }


def _commit(
    w: M.ArtifactWriter,
    *,
    role: str,
    key: str,
    body: dict[str, Any],
    plan: checks.Plan,
    rights: dict[str, str],
    resumed_from: str | None,
) -> Path:
    p = plan.params
    assert p is not None
    return w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": resumed_from,
            "derivation_key": key,
            "name": w.name,
            "type": checks.ROLES[role],
            "provenance_class": "derived",
            "parents": checks.parents_of(p),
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
            "tokenizer_line": plan.src_m.get("tokenizer_line"),
            "chat_line": None,
            "rights": rights,
            "measures": M.MEASURES_NAME,
        }
    )


def _write_common(
    art: Path,
    body: dict[str, Any],
    measures: dict[str, Any],
    bundle: dict[str, Any],
    argv: list[str],
    out: Path,
    ignored: dict[str, Any],
    command: str = "train",
) -> None:
    M.write_resolved_config(art, body=body)
    write_json(art / M.MEASURES_NAME, measures)
    M.write_run_context(
        art,
        argv=argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored=ignored,
    )
    write_json(art / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)


def _link_tree(src: Path, dst: Path) -> None:
    """부분 산출 폴더의 내보내기를 산출 자리로 — 파일마다 하드 링크(같은 파일 시스템), 안 되면 복사."""
    import os  # noqa: PLC0415

    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if f.is_dir():
            (dst / rel).mkdir(parents=True, exist_ok=True)
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(f, dst / rel)
        except OSError:
            shutil.copy2(f, dst / rel)


def _copy_template_source(
    src_dir: Path, art: Path, derived: dict[str, Any] | None = None
) -> dict[str, Any]:
    """틀 출처의 tokenizer/·tokenizer-audit.json·model/generation_config.json 을 바이트 그대로(sft.md §4.1·§10 ⑤).
    〔판 2 — §42.8〕 틀 출처에 생성 설정 파일이 없으면 시작 전 검사가 계산한 파생(derived)을 키 정렬 JSON 으로 씀. 반환 = 어느 길이었는지(logs/template_source.json)."""
    (art / "tokenizer-audit.json").write_bytes((src_dir / "tokenizer-audit.json").read_bytes())
    (art / "tokenizer").mkdir()
    for f in sorted((src_dir / "tokenizer").iterdir()):
        (art / "tokenizer" / f.name).write_bytes(f.read_bytes())
    g = art / "model" / "generation_config.json"
    if g.exists():
        g.unlink()  # save_pretrained 가 init 에서 이어 쓴 것 — 틀 출처 것으로 바꿈(하드 링크라 부분 산출 원본은 그대로)
    src_g = src_dir / "model" / "generation_config.json"
    if src_g.is_file():
        g.write_bytes(src_g.read_bytes())
        return {
            "generation_config": "copied",
            "from": "chat template source model/generation_config.json",
        }
    if derived is None:
        raise Fail(
            "internal_error",
            "틀 출처에 model/generation_config.json 이 없는데 시작 전 검사가 파생 생성 설정을 만들지 않았습니다(sft.md §42.8)",
            item="train",
        )
    g.write_text(json.dumps(derived, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {
        "generation_config": "derived",
        "rule": "eos_token_id = [init model/config.json eos …, 턴 끝 id] · bos·pad = init 설정에 값이 있을 때만(sft.md §42.8)",
        "value": derived,
    }


def _break_exports(model_dir: Path) -> None:
    """시험 손잡이 — drop_eos(생성 설정 끝 토큰 비움) · config_token(모델 설정 eos 바꿈). 사후 검사 음성 대조 전용."""
    if knobs.drop_eos():
        g = model_dir / "generation_config.json"
        d = json.loads(g.read_text(encoding="utf-8"))
        g.unlink()
        d["eos_token_id"] = []
        g.write_text(json.dumps(d), encoding="utf-8")
    if knobs.config_token():
        c = model_dir / "config.json"
        d = json.loads(c.read_text(encoding="utf-8"))
        c.unlink()
        d["eos_token_id"] = 0
        c.write_text(json.dumps(d), encoding="utf-8")
    mb = knobs.merge_break()  # merge-rt-1 음성 대조(sft.md §42.16) — 내보낸 토크나이저를 망가뜨림
    tok = model_dir.parent / "tokenizer"
    if (
        mb == "no_template"
    ):  # 틀이 어디 있든(transformers 5 파일 꼴 · tokenizer_config.json 칸) 지움
        if (tok / "chat_template.jinja").exists():
            (tok / "chat_template.jinja").unlink()
        f = tok / "tokenizer_config.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.pop("chat_template", None) is not None:
                f.unlink()
                f.write_text(json.dumps(d), encoding="utf-8")
    if mb == "bos_twice" and (tok / "tokenizer_config.json").exists():
        f = tok / "tokenizer_config.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        f.unlink()
        d["add_bos_token"] = True
        f.write_text(json.dumps(d), encoding="utf-8")


# ─────────────── 병합 내보내기 왕복 merge-rt-2(sft.md §42.16 · (나)는 §42.34 B — 판정 문턱은 설계 범위의 검출 값) ───────────────
#: 〔§42.34 B — D2-1115〕 merge-rt-1 의 (나)(턴 끝 ⓠ ≥ ⓟ − 1)를 끝 사유 넷 판정으로 바꾼 판. (가)(다)(라)·재료·생성 조건은 그대로
MRT_RULE = "merge-rt-2"
#: 재료 기록 수(sha256("<seed>:mrt:<id>") 순 앞) · 새 토큰 최대 · 손실 상대 · 첫 생성 토큰 일치 몫
MRT_ROWS = 32
MRT_MAX_NEW = 256
MRT_LOSS_REL = 2e-3  # 〔§42.23〕 (가) 는 이제 preflight.merge_loss_tolerance(바닥 = 이 값)
MRT_FIRST_AGREE = 0.9
#: 〔merge-rt-2〕 끝 사유 넷 — 줄마다 정확히 하나(넷이 재료 줄 수를 나눔): 턴 끝 id 로 멈춤 · 끝 목록 안의 다른 id 로 멈춤 · 새 토큰 상한 · 첫 생성 토큰이 끝 id
MRT_REASONS = ("turn_end", "other_stop", "length_cap", "empty")
#: 〔merge-rt-2 판정 4〕 길이 상한에 닿은 줄 ⓠ − ⓟ 허용(§42.34 B — D2-1150·1151: +2 통과 · +3 이상 실패 · 실측 최대 it_srw 2차 +2 · measure length_cap_tol)
MRT_CAP_TOL = 2
MRT_CAP_TOL_STATUS = "fixed"
#: 줄별 기록(logs/merge_roundtrip.jsonl)의 끝 사유 이름 — merge-rt-1 때와 같은 낱말(옛 기록과 한 자로 읽힘)
MRT_LOG_END = {
    "turn_end": "turn_end",
    "other_stop": "eos",
    "length_cap": "length",
    "empty": "empty",
}


def _records_by_id(records_dir: Path, ids: list[str]) -> dict[str, dict[str, Any]]:
    want = set(ids)
    out: dict[str, dict[str, Any]] = {}
    for rec in D.iter_records(records_dir):
        rid = str(rec.get("id"))
        if rid in want:
            out[rid] = rec
            if len(out) == len(want):
                break
    return out


def _mrt_summary(
    rows: list[dict[str, Any]], stop: set[int], turn_end: int | None
) -> dict[str, Any]:
    gens = [r["gen"] for r in rows]
    n = sum(r["loss_n"] for r in rows)
    return {
        "turn_end": sum(1 for g in gens if g and turn_end is not None and g[-1] == turn_end),
        "empty": sum(1 for g in gens if g and g[0] in stop),
        "length_cap": sum(1 for g in gens if len(g) >= MRT_MAX_NEW and g[-1] not in stop),
        "loss": (sum(r["loss_sum"] for r in rows) / n) if n else None,
    }


def _end_reason(g: list[int], stop: set[int], turn_end: int | None) -> str:
    if g and g[0] in stop:
        return "empty"
    if g and turn_end is not None and g[-1] == turn_end:
        return "turn_end"
    if g and g[-1] in stop:
        return "eos"
    return "length"


def end_reason4(g: list[int], stop: set[int], turn_end: int | None) -> str:
    """〔merge-rt-2 — sft.md §42.34 B〕 한 줄의 끝 사유(MRT_REASONS 가운데 하나). 첫 생성 토큰이 끝 목록 안이면 빈 출력(생성 없음도 빈 출력) ·
    끝 목록 안의 턴 끝 id 로 멈췄으면 턴 끝 · 끝 목록 안의 다른 id 면 다른 끝 토큰 · 끝 토큰 없이 끝났으면(탐욕 생성은 새 토큰 상한에서만) 길이 상한."""
    if not g or g[0] in stop:
        return "empty"
    if g[-1] in stop:
        return "turn_end" if turn_end is not None and g[-1] == turn_end else "other_stop"
    return "length_cap"


def reason_counts(gens: list[list[int]], stop: set[int], turn_end: int | None) -> dict[str, int]:
    """끝 사유 넷의 줄 수(합 = 줄 수)."""
    c = dict.fromkeys(MRT_REASONS, 0)
    for g in gens:
        c[end_reason4(g, stop, turn_end)] += 1
    return c


def reason_table(pre: dict[str, int] | None, post: dict[str, int], rows: int) -> str:
    """보류 문구의 끝 사유 표(병합 전 → 내보낸 폴더 모델) — 한 줄."""
    words = {
        "turn_end": "턴 끝",
        "other_stop": "다른 끝 토큰",
        "length_cap": f"새 토큰 상한({MRT_MAX_NEW}) 닿음",
        "empty": "빈 출력",
    }
    cells = " · ".join(
        f"{words[k]} {'-' if pre is None else pre[k]} → {post[k]}" for k in MRT_REASONS
    )
    return f"끝 사유 표(병합 전 → 내보낸 폴더 모델, {rows}줄): {cells}"


def judge_generation(
    pre: dict[str, int], post: dict[str, int], agree: float | None, rows: int, tag: str
) -> tuple[dict[str, Any], list[str]]:
    """〔merge-rt-2 (나) — sft.md §42.34 B〕 탐욕 생성 판정(하나라도 어기면 문제): 1 빈 출력 ⓠ ≤ ⓟ · 2 다른 끝 토큰 ⓠ ≤ ⓟ ·
    3 첫 생성 토큰 일치 ≥ 0.9 · 4 길이 상한 닿은 줄 ⓠ − ⓟ ≤ 2(+3 이상 실패). 턴 끝 줄 수 자체는 판정하지 않음(넷이 줄 수를 나누므로 1·2·4 가 그 뜻을 대신).
    반환 (measure 칸 {length_cap_note(길이 상한 줄이 늘었으면 참 — 표시만), length_cap_tol{value, status}}, 문제[] — 문제가 있으면 끝에 끝 사유 표 한 줄)."""
    probs: list[str] = []
    if post["empty"] > pre["empty"]:
        probs.append(
            f"{tag} (나): 빈 출력(첫 생성 토큰이 끝 토큰) {post['empty']}/{rows} 이 병합 전 {pre['empty']}/{rows} 보다 많음"
        )
    if post["other_stop"] > pre["other_stop"]:
        probs.append(
            f"{tag} (나): 턴 끝이 아닌 다른 끝 토큰으로 멈춘 생성 {post['other_stop']}/{rows} 이 병합 전 {pre['other_stop']}/{rows} 보다 많음"
            "(병합이 생성을 끝내는 토큰을 바꾼 꼴)"
        )
    if agree is None or agree < MRT_FIRST_AGREE:
        probs.append(f"{tag} (나): 첫 생성 토큰 일치 {agree} < {MRT_FIRST_AGREE}")
    d = post["length_cap"] - pre["length_cap"]
    if d > MRT_CAP_TOL:
        probs.append(
            f"{tag} (나): 새 토큰 상한 {MRT_MAX_NEW} 에 닿은 생성 {post['length_cap']}/{rows} 이 병합 전 {pre['length_cap']}/{rows} 보다 {d}줄 많음"
            f"(허용 {MRT_CAP_TOL}줄) — 병합 뒤 모델이 턴 끝을 내지 못하는 꼴"
        )
    if probs:
        probs.append(f"{tag} (나) {reason_table(pre, post, rows)}")
    return {
        "length_cap_note": d > 0,
        "length_cap_tol": {"value": MRT_CAP_TOL, "status": MRT_CAP_TOL_STATUS},
    }, probs


def _mrt_ids(plan: checks.Plan) -> list[str]:
    """왕복 재료 = 쓴 기록의 sha256("<seed>:mrt:<id>") 순 앞 MRT_ROWS(merge-rt-1 · adapter-rt-1 같은 표집)."""
    p, sv = plan.params, plan.survey
    assert p is not None and sv is not None
    return sorted(
        sv.used, key=lambda r: (hashlib.sha256(f"{p.seed}:mrt:{r}".encode()).hexdigest(), r)
    )[:MRT_ROWS]


def _mrt_prompts(
    plan: checks.Plan, ids: list[str]
) -> tuple[dict[str, list[dict[str, Any]]], list[list[int]], dict[str, Any]]:
    """기록별 메시지 · 학습 렌더(틀 출처 토크나이저)의 생성 프롬프트 id(BOS 규칙 적용) · 생각 끔 인자."""
    assert plan.records_dir is not None and plan.src_dir is not None and plan.entry is not None
    recs = _records_by_id(plan.records_dir, ids)
    sdecl = plan.src_meta.get("declaration") or {}
    kw = C.thinking_kwargs(sdecl.get("thinking")) or {}
    rnd = C.Renderer(
        plan.src_dir / "tokenizer", sdecl.get("thinking"), plan.entry, bos_prefix=plan.bos_prefix
    )
    msgs_of = {
        r: [{"role": m["role"], "content": m["content"]} for m in recs[r]["messages"]] for r in ids
    }
    prompts = []
    for r in ids:
        raw = [
            int(t)
            for t in rnd.tok(rnd.prompt_text(msgs_of[r]), add_special_tokens=False)["input_ids"]
        ]
        prompts.append(C.with_bos(raw, plan.bos_prefix)[0])
    return msgs_of, prompts, kw


def _mrt_template(
    plan: checks.Plan,
    art: Path,
    ids: list[str],
    msgs_of: dict[str, list[dict[str, Any]]],
    prompts: list[list[int]],
    kw: dict[str, Any],
) -> dict[str, Any]:
    """(다) 틀 · 생성 프롬프트 id · BOS · 끝 목록 — 내보낸 토크나이저·생성 설정(하류 eval·vLLM 이 읽는 꼴)으로."""
    from transformers import AutoTokenizer  # noqa: PLC0415

    assert plan.tok_dir is not None
    cache = D.TokCache(plan.tok_dir)
    off = C.official_template(art / "tokenizer")
    template_sha_ok = off is not None and C.sha256_text(off) == plan.official_sha
    prompt_ids_ok = bos_ok = True
    why_q: list[str] = []
    try:
        qtok = AutoTokenizer.from_pretrained(str(art / "tokenizer"))
        for r, gi in zip(ids, prompts, strict=True):
            gq = str(
                qtok.apply_chat_template(
                    msgs_of[r][:-1], tokenize=False, add_generation_prompt=True, **kw
                )
            )
            raw = [int(t) for t in qtok(gq, add_special_tokens=False)["input_ids"]]
            qi = C.with_bos(raw, plan.bos_prefix)[0]
            cid, cm = cache.get(r)
            # 손실 밖 접두 = 마지막 응답 앞까지(앞 턴 응답은 그 안에서 학습 — 가림 1 일 수 있음) · 접두 끝 토큰은 손실 밖(경계를 걸친 토큰 없음)
            if qi != gi or cid[: len(qi)] != qi or (qi and cm[len(qi) - 1]):
                prompt_ids_ok = False
            sp = [int(t) for t in qtok(gq, add_special_tokens=True)["input_ids"]]
            if C.bos_once_problem(sp, plan.bos_prefix) or sp != qi:
                bos_ok = False
    except Exception as e:  # noqa: BLE001 — 틀이 없는 토크나이저(apply_chat_template 거부) 등은 (다) 실패로
        prompt_ids_ok = bos_ok = False
        why_q.append(
            f"내보낸 토크나이저로 생성 프롬프트를 렌더하지 못함 — {type(e).__name__}: {str(e)[:120]}"
        )
    try:
        el = checks.eos_list(art / "model" / "generation_config.json")
    except (OSError, ValueError):
        el = None
    eos_ok = el is not None and plan.turn_end_id is not None and plan.turn_end_id in el
    return {
        "off": off,
        "template_sha_ok": template_sha_ok,
        "prompt_ids_ok": prompt_ids_ok,
        "bos_ok": bos_ok,
        "eos_ok": eos_ok,
        "el": el,
        "why_q": why_q,
    }


def _mrt_template_probs(tag: str, t: dict[str, Any], plan: checks.Plan, rows: int) -> list[str]:
    """(다) 실패 문구(merge-rt-1 · adapter-rt-1 같은 꼴)."""
    probs: list[str] = []
    off = t["off"]
    if not t["template_sha_ok"]:
        probs.append(
            f"{tag} (다): 내보낸 토크나이저의 채팅 틀 sha256 {C.sha256_text(off)[:12] if off else '(틀 없음)'} ≠ 틀 출처 {str(plan.official_sha)[:12]}"
        )
    if not t["prompt_ids_ok"]:
        probs.append(
            f"{tag} (다): 내보낸 토크나이저로 렌더한 생성 프롬프트 id 가 학습 렌더의 손실 밖 접두 id 와 다름(기록 {rows}개 대조)"
            + (f" — {t['why_q'][0]}" if t["why_q"] else "")
        )
    if not t["bos_ok"]:
        probs.append(
            f"{tag} (다): 내보낸 토크나이저의 BOS 접두가 한 번이 아님(접두 {plan.bos_prefix})"
        )
    if not t["eos_ok"]:
        probs.append(
            f"{tag} (다): 내보낸 generation_config.json 끝 목록 {t['el']} 에 턴 끝 id {plan.turn_end_id} 이 없음"
        )
    return probs


def merge_roundtrip_check(
    plan: checks.Plan, art: Path, adapter_dir: Path | None, device: str
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """병합 내보내기 왕복 `merge-rt-2`(sft.md §42.16 · (나)는 §42.34 B): 같은 저장점의 ⓟ(LoRA — init + 내보낸 adapter/ 다시 붙임) ↔ ⓠ(내보낸 폴더를 디스크에서 다시 읽음).
    재료 = 쓴 기록의 sha256("<seed>:mrt:<id>") 순 앞 32. 판정 (가) 손실 상대 ≤ τ(§42.23 ②) · (나) 탐욕 생성 끝 사유 넷 — 빈 출력 ⓠ ≤ ⓟ · 다른 끝 토큰 ⓠ ≤ ⓟ ·
    첫 토큰 일치 ≥ 0.9 · 길이 상한 ⓠ − ⓟ ≤ 4(judge_generation) ·
    (다) 틀 sha · 생성 프롬프트 id = 학습 R′ 의 손실 밖 접두 · BOS 한 번 · 끝 목록 ⊇ 턴 끝 · (라) ⓠ 빈 출력이 절반 넘음. 전체 학습은 (다)(라)만.
    반환 (measure sft.merge_roundtrip, 줄별 logs — 기록 id·생성 id·끝 사유, 문제[])."""
    from . import engine as E  # noqa: PLC0415

    p = plan.params
    assert p is not None and plan.tok_dir is not None and plan.entry is not None
    assert plan.records_dir is not None and plan.src_dir is not None and plan.init_dir is not None
    ids = _mrt_ids(plan)
    msgs_of, prompts, kw = _mrt_prompts(plan, ids)
    probs: list[str] = []
    # (다) 틀 · 생성 프롬프트 id · BOS · 끝 목록 — ⓠ 토크나이저(하류 eval·vLLM 이 읽는 꼴)
    tq = _mrt_template(plan, art, ids, msgs_of, prompts, kw)
    template_sha_ok, prompt_ids_ok = tq["template_sha_ok"], tq["prompt_ids_ok"]
    bos_ok, eos_ok, el = tq["bos_ok"], tq["eos_ok"], tq["el"]
    stop = set(el or [])
    lspec = lora_spec(p, None) if p.lora is not None else None
    res = E.merge_roundtrip(
        q_model_dir=art / "model",
        init_model_dir=plan.init_dir / "model",
        adapter_dir=adapter_dir if lspec is not None else None,
        lora=lspec,
        tok_dir=plan.tok_dir,
        rids=ids,
        prompts=prompts,
        stop_ids=sorted(stop),
        max_new=MRT_MAX_NEW,
        device=device,
    )
    print(
        f"{TOOL}: 병합 내보내기 왕복({MRT_RULE}) — 기록 {len(ids)}개 · {'병합 전·뒤 두 모델' if lspec else '내보낸 모델'} · {res['seconds']}초"
    )
    te = plan.turn_end_id
    post, pre = res["post"], res["pre"]
    qs = _mrt_summary(post, stop, te)
    ps = _mrt_summary(pre, stop, te) if pre is not None else None
    # 〔merge-rt-2〕 끝 사유 넷(줄마다 하나 — 넷의 합 = 줄 수 · measure 의 turn_end_stops·empty·length_cap·other_stop 칸)
    q4 = reason_counts([r["gen"] for r in post], stop, te)
    p4 = reason_counts([r["gen"] for r in pre], stop, te) if pre is not None else None
    rows = len(ids)
    loss_rel = (
        abs(qs["loss"] - ps["loss"]) / max(abs(ps["loss"]), 1e-30)
        if ps is not None and qs["loss"] is not None and ps["loss"] is not None
        else None
    )
    # 〔§42.23 ② — D2-0875〕 (가) 허용식 τ = max(2e-3, min(0.1 × 어댑터 효과, 1e-2)) — 점검 ⑧ 과 같은 함수
    from .preflight import merge_loss_tolerance, merge_tol_words  # noqa: PLC0415

    n_init = sum(r["loss_n"] for r in pre) if pre is not None else 0
    loss_init = (
        sum(r["loss_sum_init"] for r in pre) / n_init
        if pre is not None and n_init and all("loss_sum_init" in r for r in pre)
        else None
    )
    t_a = merge_loss_tolerance(ps["loss"] if ps else None, qs["loss"], loss_init)
    agree = (
        sum(1 for a, b in zip(pre, post, strict=True) if a["gen"][:1] == b["gen"][:1]) / rows
        if pre is not None and rows
        else None
    )

    def lcp(a: list[int], b: list[int]) -> float:
        k = 0
        while k < min(len(a), len(b)) and a[k] == b[k]:
            k += 1
        return k / max(len(a), len(b), 1)

    mcp = (
        round(sum(lcp(a["gen"], b["gen"]) for a, b in zip(pre, post, strict=True)) / rows, 6)
        if pre is not None and rows
        else None
    )
    m = {
        "rule": MRT_RULE,
        "rows": rows,
        "loss_rel": loss_rel,
        # 〔§42.23 ②〕 어댑터를 끈 ⓟ 손실 · 효과 · 허용 τ · 정한 항(전체 학습은 null)
        "loss_init": loss_init,
        "adapter_effect": t_a["adapter_effect"] if ps is not None else None,
        "loss_tol": t_a["tol"] if ps is not None else None,
        "loss_judged_by": t_a["judged_by"] if ps is not None else None,
        "first_token_agree": round(agree, 6) if agree is not None else None,
        "turn_end_stops": {"pre": p4["turn_end"] if p4 else None, "post": q4["turn_end"]},
        "empty": {"pre": p4["empty"] if p4 else None, "post": q4["empty"]},
        "length_cap": {"pre": p4["length_cap"] if p4 else None, "post": q4["length_cap"]},
        # 〔merge-rt-2 — §42.34 B〕 다른 끝 토큰 줄 수 · 길이 상한 늘어남 표시 · 판정 4 의 허용(잠정값) — 전체 학습은 ⓟ 가 없어 note·tol null
        "other_stop": {"pre": p4["other_stop"] if p4 else None, "post": q4["other_stop"]},
        "length_cap_note": None,
        "length_cap_tol": None,
        "mean_common_prefix_ratio": mcp,
        "template_sha_ok": template_sha_ok,
        "prompt_ids_ok": prompt_ids_ok,
        "bos_ok": bos_ok,
        "eos_ok": eos_ok,
    }
    tag = f"{MRT_RULE}(병합 내보내기 왕복)"
    if ps is not None and not t_a["ok"]:
        probs.append(
            f"{tag} (가): 내보낸 폴더 모델의 응답 손실 {qs['loss']} 이 병합 전(init + 어댑터) {ps['loss']} 과 다름"
            f"({merge_tol_words(t_a)}) — 병합 배율 alpha ÷ r 와 대상 층 목록을 확인합니다"
        )
    if p4 is not None:
        # (나) 〔merge-rt-2 — §42.34 B〕 끝 사유 넷 판정(턴 끝 −1 조건은 지움)
        g_fields, g_probs = judge_generation(p4, q4, agree, rows, tag)
        m.update(g_fields)
        probs += g_probs
    probs += _mrt_template_probs(tag, tq, plan, rows)
    if q4["empty"] * 2 > rows:
        probs.append(
            f"{tag} (라): 내보낸 폴더 모델의 빈 출력이 {q4['empty']}/{rows} 로 절반을 넘음(틀 누락 꼴)"
        )
    log_rows = [
        {
            "id": r,
            "post": {"gen": b["gen"], "end": MRT_LOG_END[end_reason4(b["gen"], stop, te)]},
            "pre": (
                {"gen": pre[i]["gen"], "end": MRT_LOG_END[end_reason4(pre[i]["gen"], stop, te)]}
                if pre is not None
                else None
            ),
        }
        for i, (r, b) in enumerate(zip(ids, post, strict=True))
    ]
    return m, log_rows, probs


# ─────────────── 〔T3-S — sft.md §42.28 ③〕 train-adapter: 어댑터 산출 쓰기 · 내보내기 왕복 adapter-rt-1 ───────────────
ART_RULE = "adapter-rt-1"
#: (가′) 응답 손실 상대 문턱 — 고정(τ 식을 쓰지 않음: 비교 둘이 모두 병합 없는 경로라 차이는 A·B 의 bf16 반올림뿐 — §42.28 ③ · ⑨ ⓑ)
ART_LOSS_REL = 2e-3
ADAPTER_FORMAT = "peft_lora"


def _break_adapter(art: Path) -> None:
    """시험 손잡이 lora_break:no_scale(train-adapter) — 내보낸 adapter_config.json 의 lora_alpha 를 r 로(배율 alpha ÷ r 빠뜨린 내보내기 대역 —
    adapter-rt-1 (가′)·adapter.meta_shape 음성 대조). 하드 링크라 지우고 새로 씀(부분 산출 원본은 그대로)."""
    if knobs.lora_break() != "no_scale":
        return
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    f = art / "adapter" / LR.ADAPTER_CONFIG
    d = json.loads(f.read_text(encoding="utf-8"))
    f.unlink()
    d["lora_alpha"] = float(d["r"])
    f.write_text(json.dumps(d, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _write_adapter_art(
    plan: checks.Plan, art: Path, adapter_src: Path, step: int, tokens: int
) -> None:
    """어댑터 산출(lora_adapter — §42.28 ③): adapter/(학습 내보내기 바이트 그대로 — final 의 adapter/ 와 같은 함수) · model/config.json(init 의 것 바이트 그대로) ·
    틀 출처 토크나이저·tokenizer-audit·생성 설정(final 과 같은 규칙) · checkpoint.json(final 과 같은 칸 · format = peft_lora)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    assert plan.init_dir is not None and plan.src_dir is not None
    _link_tree(adapter_src, art / "adapter")
    (art / "model").mkdir(parents=True, exist_ok=True)
    (art / "model" / "config.json").write_bytes(
        (plan.init_dir / "model" / "config.json").read_bytes()
    )
    tpl_src = _copy_template_source(plan.src_dir, art, plan.gen_config_derived)
    _break_exports(art / "model")
    _break_adapter(art)
    write_json(art / M.LOGS_DIR / "template_source.json", tpl_src)
    meta = _ckpt_meta(plan, step, tokens, LR.file_sha256(art / "adapter" / LR.ADAPTER_WEIGHTS))
    meta["format"] = ADAPTER_FORMAT
    write_json(art / "checkpoint.json", meta)


def _adapter_spec_from_config(adapter_dir: Path) -> tuple[dict[str, Any] | None, str]:
    """내보낸 adapter_config.json 에서 도구 LoRA 경로의 spec{r, alpha, targets, dropout} — target_modules 정규식을 도구 대상 이름으로 되읽음.
    ⓟ 가 「내보낸 파일」로 다시 붙게(배율·대상이 파라미터가 아니라 내보낸 설정에서 옴). 못 읽으면 (None, 까닭)."""
    from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    try:
        cfg = json.loads((adapter_dir / LR.ADAPTER_CONFIG).read_text(encoding="utf-8"))
        targets = [t for t in LR.TARGET_LEAVES if LR.target_regex(t) == cfg.get("target_modules")]
        if len(targets) != 1:
            return (
                None,
                f"내보낸 adapter_config.json 의 target_modules 가 도구 대상 규칙({', '.join(LR.TARGET_LEAVES)})과 맞지 않음",
            )
        spec = {
            "r": int(cfg["r"]),
            "alpha": float(cfg["lora_alpha"]),
            "targets": targets[0],
            "dropout": float(cfg["lora_dropout"]),
        }
        LR.spec_of(spec)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return None, f"내보낸 adapter_config.json 을 읽지 못함 — {type(e).__name__}: {e}"
    return spec, ""


def adapter_roundtrip_check(
    plan: checks.Plan, art: Path, live: dict[str, Any] | None, device: str
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """내보내기 왕복 `adapter-rt-1`(sft.md §42.28 ③): ⓣ 학습이 끝난 모델(살아 있는 A·B — 엔진이 학습 끝에 잼) ↔ ⓟ init(bf16) + 내보낸 adapter/ 파일을
    도구 LoRA 경로로 다시 붙인 모델(merge-rt-1 ⓟ 와 같은 함수 · 배율·대상은 내보낸 adapter_config.json 에서). 재료 = merge-rt-1 과 같은 표집(앞 32).
    판정 (가′) 응답 손실 상대 |Lⓟ − Lⓣ| ÷ Lⓣ ≤ 2e-3 · (다) 틀·생성 프롬프트 id·BOS·끝 목록(내보낸 tokenizer/·generation_config.json) · (라) ⓟ 빈 출력이 절반 넘음.
    (나)(병합 전후 생성 비교)는 병합본이 없어 없음. 반환 (measure sft.merge_roundtrip — rule adapter-rt-1, 줄별 logs, 문제[])."""
    from . import engine as E  # noqa: PLC0415

    p = plan.params
    assert p is not None and plan.tok_dir is not None and plan.init_dir is not None
    ids = _mrt_ids(plan)
    msgs_of, prompts, kw = _mrt_prompts(plan, ids)
    tq = _mrt_template(plan, art, ids, msgs_of, prompts, kw)
    stop = set(tq["el"] or [])
    te = plan.turn_end_id
    rows = len(ids)
    tag = f"{ART_RULE}(내보내기 왕복)"
    probs: list[str] = []
    spec, why = _adapter_spec_from_config(art / "adapter")
    pre: list[dict[str, Any]] | None = None
    secs = None
    if spec is not None:
        res = E.adapter_roundtrip(
            init_model_dir=plan.init_dir / "model",
            adapter_dir=art / "adapter",
            lora={"spec": spec, "seed": p.seed},
            tok_dir=plan.tok_dir,
            rids=ids,
            prompts=prompts,
            stop_ids=sorted(stop),
            max_new=MRT_MAX_NEW,
            device=device,
        )
        pre, secs = res["pre"], res["seconds"]
    print(
        f"{TOOL}: 내보내기 왕복({ART_RULE}) — 기록 {rows}개 · 학습 끝 모델 대 init + 내보낸 어댑터 · {secs}초"
    )
    ps = _mrt_summary(pre, stop, te) if pre is not None else None
    n_p = sum(r["loss_n"] for r in pre) if pre is not None else 0
    l_init = (
        sum(r["loss_sum_init"] for r in pre) / n_p
        if pre is not None and n_p and all("loss_sum_init" in r for r in pre)
        else None
    )
    l_live = (
        live["loss_sum"] / live["loss_tokens"]
        if live is not None and live.get("loss_tokens")
        else None
    )
    l_p = ps["loss"] if ps is not None else None
    loss_rel = (
        abs(l_p - l_live) / max(abs(l_live), 1e-30)
        if l_p is not None and l_live is not None
        else None
    )
    effect = (
        abs(l_p - l_init) / max(abs(l_p), 1e-30) if l_p is not None and l_init is not None else None
    )
    # 〔2026-12-03 D2-0949 — 첫 GPU 실측에서 고정 문턱 2e-3 이 bf16 잡음(분할 혼합 정밀 ⓣ 대 bf16 ⓟ, 상대 0.00244)에 걸림〕
    #   (가′) 허용은 merge-rt-1 (가) 와 같은 τ 식(preflight.merge_loss_tolerance: max(2e-3, min(0.1×효과, 1e-2)))로 — 바닥은 그대로 2e-3
    from .preflight import merge_loss_tolerance as _mlt  # noqa: PLC0415

    _tol = _mlt(l_live, l_p, l_init)
    art_tol, art_by = float(_tol["tol"]), str(_tol["judged_by"])
    m = {
        "rule": ART_RULE,
        "rows": rows,
        "loss_rel": loss_rel,
        "loss_init": l_init,
        "adapter_effect": effect,
        "loss_tol": art_tol,
        "loss_judged_by": art_by,
        "first_token_agree": None,
        "turn_end_stops": {"pre": None, "post": ps["turn_end"] if ps else None},
        "empty": {"pre": None, "post": ps["empty"] if ps else None},
        "length_cap": {"pre": None, "post": ps["length_cap"] if ps else None},
        "mean_common_prefix_ratio": None,
        "template_sha_ok": tq["template_sha_ok"],
        "prompt_ids_ok": tq["prompt_ids_ok"],
        "bos_ok": tq["bos_ok"],
        "eos_ok": tq["eos_ok"],
    }
    if spec is None:
        probs.append(f"{tag} (가′): {why}")
    elif live is None or live.get("loss_tokens") != n_p:
        probs.append(
            f"{tag} (가′): 학습 끝 모델의 손실 재료가 없거나 기록 수가 다름(학습 끝 {None if live is None else live.get('loss_tokens')} · 다시 붙인 모델 {n_p} 토큰)"
        )
    elif loss_rel is None or loss_rel > art_tol:
        probs.append(
            f"{tag} (가′): init + 내보낸 어댑터 모델의 응답 손실 {l_p} 이 학습 끝 모델 {l_live} 과 다름(상대 {loss_rel} > τ {art_tol:.4g}[{art_by}]) — "
            "내보낸 adapter_config.json 의 배율(lora_alpha ÷ r)·대상 층과 어댑터 값을 확인합니다"
        )
    probs += _mrt_template_probs(tag, tq, plan, rows)
    if ps is not None and ps["empty"] * 2 > rows:
        probs.append(
            f"{tag} (라): init + 내보낸 어댑터 모델의 빈 출력이 {ps['empty']}/{rows} 로 절반을 넘음(틀 누락 꼴)"
        )
    write_json(
        art / M.LOGS_DIR / "adapter_roundtrip.json",
        {
            "rule": ART_RULE,
            "live": {"loss": l_live, **(live or {})},
            "reattached": {"loss": l_p, "loss_init": l_init, "loss_tokens": n_p, "spec": spec},
            "note": "ⓣ = 학습 끝 살아 있는 A·B(엔진) · ⓟ = init + 내보낸 adapter/(배율·대상은 내보낸 adapter_config.json) — 판정 칸은 measure sft.merge_roundtrip",
        },
    )
    log_rows = [
        {
            "id": r,
            "post": {"gen": pre[i]["gen"], "end": _end_reason(pre[i]["gen"], stop, te)}
            if pre is not None
            else None,
            "pre": None,
        }
        for i, r in enumerate(ids)
    ]
    return m, log_rows, probs


def lora_spec(
    p: Any, adapter_out: Path | None, *, merge_probe: bool = False
) -> dict[str, Any] | None:
    """엔진 spec 의 lora 칸(sft.md §6.2 — 전체 학습이면 None). base_ref = init content_id(adapter_config.json base_model_name_or_path — 절대 경로 없음)."""
    if p.lora is None:
        return None
    return {
        "spec": p.lora.model_dump(mode="json"),
        "seed": p.seed,
        "base_ref": checks.init_cid(p),
        "adapter_out": str(adapter_out) if adapter_out is not None else None,
        "merge_probe": merge_probe,
        "break_no_scale": knobs.lora_break() == "no_scale",
    }


def _ckpt_meta(
    plan: checks.Plan,
    step: int,
    tokens: int,
    adapter_sha256: str | None = None,
    segment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    p = plan.params
    assert p is not None
    im, sm = plan.init_meta, plan.src_meta
    decl = dict(im.get("declaration") or {})
    decl["chat_template"] = "from_tokenizer"
    decl["thinking"] = (sm.get("declaration") or {}).get("thinking")
    meta: dict[str, Any] = {
        "format": "hf",
        "arch": im["arch"],
        "model_family": im["model_family"],
        "params": im["params"],
        "dtype": "bf16",
        "init": {"mode": "continued", "from_content_id": checks.init_cid(p)},
        "tokenizer_line": plan.src_m.get("tokenizer_line"),
        "step": step,
        "tokens_seen": tokens,
        "declaration": decl,
    }
    if p.init_point_tokens is not None:  # 학습 곡선 출발 — 묶음의 어느 지점인지(sft.md §7)
        meta["init"]["from_point_tokens"] = p.init_point_tokens
    if (
        "bos" in sm
    ):  # 〔판 2 — §42.3〕 틀 출처의 bos 그대로(지시 출발 = init · 기반 출발 = chat_source — 산출 토크나이저가 그 판)
        meta["bos"] = sm["bos"]
    meta["training"] = {
        "kind": "sft",
        "method": p.training_method,
        "records": p.records.content_id,
        "records_share": p.records_share,
        "chat_source": p.chat_source.content_id if p.chat_source else None,
        "template": {"official_sha256": plan.official_sha, "marks_ref": C.marks_ref()},
        "params_digest": checks.params_digest(p),
        "pilot_digest": checks.pilot_digest(p),
        **checks.training_lora_meta(p, adapter_sha256),  # LoRA 만(sft.md §14 — 전체 학습은 칸 없음)
        **(segment or {}),  # train-part 의 point 만 {segment_key, until_share}(sft.md §14)
    }
    if (
        p.lora is not None and knobs.lora_break() == "adapter_sha"
    ):  # 시험 손잡이 — 어댑터 sha 를 틀리게(sft.lora_meta·checkpoint.lora_adapter_shape 음성 대조)
        meta["training"]["adapter_sha256"] = "0" * 64
    return meta


def _throughput(step_secs: list[float], trace: list[dict[str, Any]]) -> dict[str, Any]:
    # 걸음 시간은 이번 run 걸음만(이어 받은 조각은 앞 조각 시간을 이어 받지 않음 — 산출 progress.json 의 걸음 시간 비움) → trace 도 끝에서 같은 수의 줄만
    #   (S4 data-engineer 지적: 앞 조각 줄 토큰까지 세어 tok_s 가 2~2.7배 과대였음)
    rows = trace[len(trace) - len(step_secs) :] if step_secs else []
    secs = step_secs[1:]
    toks = [r["tokens"] for r in rows[1:]]
    if not secs or not sum(secs):
        return {"tok_s": None, "mfu": None, "step_seconds_p50": None}
    s = sorted(secs)
    return {
        "tok_s": round(sum(toks) / sum(secs), 1),
        "mfu": None,
        "step_seconds_p50": s[len(s) // 2],
    }


def _probe_points(plan: checks.Plan) -> list[int]:
    """조기 신호 지점 걸음(sft.md §8.1 ③) — 이번 run 의 시작 − 1 · 구간 안 경보 지점 · 마지막 걸음."""
    a, b = plan.first_step - 1, plan.steps_run
    return sorted({a, b, *(x for x in plan.point_steps if a < x <= b)})


def _probe_measure(
    plan: checks.Plan, watch_dir: Path, steps: list[int]
) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    """measure sft.forgetting_probe(조기 신호 — 보고만) · 끝 지점 값(state.json probe 칸) · 걸음 0 대조 결과(logs).
    기준 = probe 의 eval 기준 점수(ref_logprobs 로 고른 보기 — 조각마다 같은 기준이라 사슬과 끊지 않은 학습의 값이 같음)."""
    from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

    lines = plan.probe_lines
    meta = FG.line_meta(lines)
    benches = FG.bench_meta(plan.probe_doc or {})
    base = [FG.argmax_first(ln["ref_logprobs"]) for ln in lines]
    book = FG.Book(meta, benches, base, FG.FORGET_CI_LEVEL)
    total = plan.steps_total
    shares = list((plan.params.alarm_points if plan.params else None) or [])
    check = None
    for st in steps:
        doc = json.loads((watch_dir / f"step-{st:09d}.json").read_text(encoding="utf-8"))
        book.add(st, doc["picks"])
        if "check" in doc:
            check = doc["check"]

    def share_of(st: int) -> float:
        for x, ps in zip(shares, plan.point_steps, strict=True):
            if ps == st:
                return x
        return round(st / total, 6)

    pts = [
        {
            "share": share_of(p["tokens"]),
            "step": p["tokens"],
            "avg": p["avg"],
            "drop_pp": p["drop_pp"],
            "ci": p["ci"],
            "by_bench": p["by_bench"],
        }
        for p in book.fpoints()
    ]
    base_by = {}
    for b, v in sorted(benches.items()):
        if v["part"] != FG.PART_FORGET:
            continue
        ks = [k for k in book.base if k[0] == b]
        if ks:
            base_by[b] = {
                "acc": sum(book.base[k] for k in ks) / len(ks),
                "questions": len(ks),
                "in_alarm_avg": v["in_alarm_avg"],
            }
    dom = None
    dkeys = [k for k in book.base if benches.get(k[0], {}).get("part") == FG.PART_DOMAIN]
    if dkeys:
        dom = {
            "baseline": {
                "acc": sum(book.base[k] for k in dkeys) / len(dkeys),
                "questions": len(dkeys),
                "groups": len({book.groups[k] for k in dkeys}),
            },
            "points": [
                {
                    "share": share_of(p["tokens"]),
                    "step": p["tokens"],
                    "acc": p["acc"],
                    "diff_pp": p["diff_pp"],
                    "ci": p["ci"],
                }
                for p in book.dpoints()
            ],
        }
    m = {
        "baseline": {
            "avg": book.base_avg(),
            "by_bench": base_by,
            "benches_in_avg": sorted(b for b, v in base_by.items() if v["in_alarm_avg"]),
            "source": "eval 기준 점수(probe ref_logprobs)",
        },
        "points": pts,
        "domain": dom,
        "ci_level": FG.FORGET_CI_LEVEL,
        "boot_reps": FG.BOOT_REPS,
    }
    end = pts[-1] if pts else None
    end_v = {k: end[k] for k in SG.STATE_PROBE_KEYS} if end is not None else None
    return m, end_v, check


def _keep_resume_check(partial: Path, sig: str, save_step: int) -> None:
    """〔A2 — §42.22 ② 재개〕 부분 산출 폴더의 같은 서명 재개 상태가 저장 걸음 이상인데 그 걸음 저장점의 완료 표지(<걸음>/model/)가 없으면
    resume_mismatch — 이어 가면 저장점을 다시 낼 수 없음(그 걸음을 다시 지나지 않음)."""
    from ._vendor.pmodel_train import state as ST  # noqa: PLC0415

    hit = ST.latest_state(partial / "state", sig)
    if hit is None or hit[0] < save_step:
        return
    if (partial / EPOCH_POINT_DIR / str(save_step) / "model").is_dir():
        return
    raise Fail(
        "resume_mismatch",
        f"저장점 없이 지난 재개 상태 — 처음부터: 부분 산출 폴더의 재개 상태(걸음 {hit[0]})가 저장 걸음 {save_step} 을 지났는데 그 걸음 저장점"
        f"({EPOCH_POINT_DIR}/{save_step}/model)이 없습니다. 부분 산출 폴더 {partial.name} 의 state/ 를 지우고 같은 명령을 다시 돌리면 처음부터 학습합니다(sft.md §42.22)",
        item="train",
    )


def _save_point_doc(plan: checks.Plan) -> dict[str, Any]:
    """checkpoint.json training.save_point{epoch, step, steps_total}(+ 표본이면 reached — sft.md §42.22 ②)."""
    p = plan.params
    assert p is not None and plan.save_step is not None
    d: dict[str, Any] = {
        "epoch": p.save_epoch,
        "step": plan.save_step,
        "steps_total": plan.steps_total,
    }
    if plan.save_reached is not None:
        d["reached"] = plan.save_reached
    return d


def _save_point_measure(
    plan: checks.Plan, trace: list[dict[str, Any]], val_m: dict[str, Any] | None = None
) -> dict[str, Any]:
    """measure sft.steps.save_point{epoch, step, tokens_seen, loss}(+ 표본이면 reached) — 그 걸음까지 trace 누적 토큰 · 그 걸음 손실.
    〔§42.31〕 분할을 받은 run 은 + val_loss(그 걸음의 검증 손실 — sft.loss.val 의 같은 걸음 점)."""
    p = plan.params
    assert p is not None and plan.save_step is not None
    row = next(r for r in trace if r["step"] == plan.save_step)
    d: dict[str, Any] = {
        "epoch": p.save_epoch,
        "step": plan.save_step,
        "tokens_seen": sum(r["tokens"] for r in trace if r["step"] <= plan.save_step),
        "loss": row["loss"],
    }
    if plan.save_reached is not None:
        d["reached"] = plan.save_reached
    if val_m is not None:
        d["val_loss"] = next(
            (x["loss"] for x in val_m["points"] if x["step"] == plan.save_step), None
        )
    return d


def _val_points(plan: checks.Plan) -> list[int]:
    """〔§42.31 판 1.1〕 검증 손실 지점 — 이번 run 구간(first_step … steps_run) 안의 바퀴 끝 걸음(바퀴 e 끝 = e × ⌊쓴 기록 ÷ 걸음당 기록⌋) ·
    train-keep 은 저장 걸음도(표본이 바퀴 끝에 못 닿아 limit 걸음에 저장하면 그 걸음)."""
    p = plan.params
    assert p is not None and plan.survey is not None and p.records_per_step and p.epochs
    spe = len(plan.survey.used) // p.records_per_step
    pts = {e * spe for e in range(1, p.epochs + 1) if plan.first_step <= e * spe <= plan.steps_run}
    if plan.save_step is not None:
        pts.add(plan.save_step)
    return sorted(pts)


def _val_measure(plan: checks.Plan, vdir: Path, steps: list[int]) -> dict[str, Any]:
    """measure sft.loss.val{split_content_id, val_ids_sha256(분할의 검증 id 전부 — 길이 초과 포함), records(잰 기록 = 길이 안 검증 기록),
    too_long(셈에서 뺀 검증 기록), rule, points[{epoch(그 걸음까지 끝난 바퀴 수), step, loss}]}. 실제로 잰 검증 id 집합의 정본은 trained-ids(§42.31 판 1.3)."""
    p, sv = plan.params, plan.survey
    assert p is not None and sv is not None and p.split is not None and p.records_per_step
    spe = len(sv.used) // p.records_per_step
    pts = []
    for st in steps:
        f = vdir / f"step-{st:09d}.json"
        if not f.is_file():
            raise Fail(
                "internal_error",
                f"검증 손실 지점 걸음 {st} 의 결과({VAL_DIR}/{f.name})가 학습 뒤에 없습니다",
                item="train",
            )
        doc = json.loads(f.read_text(encoding="utf-8"))
        pts.append({"epoch": st // spe if spe else 0, "step": st, "loss": doc.get("loss")})
    return {
        "split_content_id": p.split.content_id,
        "val_ids_sha256": (plan.split_doc or {}).get("val_ids_sha256"),
        "records": len(sv.val_used),
        "too_long": len(sv.val_too_long),
        "rule": D.VAL_RULE,
        "points": pts,
    }


def _write_epoch_point(
    plan: checks.Plan, art: Path, partial: Path, trace: list[dict[str, Any]]
) -> None:
    """저장점 산출 쓰기 — 부분 산출 폴더의 내보내기(model/ · LoRA 면 adapter/)를 산출 자리로 · 틀 출처 토크나이저·생성 설정 · checkpoint.json(final 과 같은 칸 + save_point).
    병합 왕복 merge-rt-1 은 final 에서만(§42.22 ② — 같은 내보내기 함수·같은 틀 파일), 병합 가중치는 사후 검사 checkpoint.lora_merged 가 다시 셈."""
    p = plan.params
    assert p is not None and plan.save_step is not None and plan.src_dir is not None
    src = partial / EPOCH_POINT_DIR / str(plan.save_step)
    if not (src / "model").is_dir():
        raise Fail(
            "internal_error",
            f"저장 걸음 {plan.save_step} 의 내보내기({EPOCH_POINT_DIR}/{plan.save_step}/model)가 학습 뒤에 없습니다",
            item="train",
        )
    _link_tree(src / "model", art / "model")
    adapter_sha = None
    if p.lora is not None:
        from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

        _link_tree(src / "adapter", art / "adapter")
        adapter_sha = LR.file_sha256(art / "adapter" / LR.ADAPTER_WEIGHTS)
    tpl_src = _copy_template_source(plan.src_dir, art, plan.gen_config_derived)
    write_json(art / M.LOGS_DIR / "template_source.json", tpl_src)
    tokens = sum(r["tokens"] for r in trace if r["step"] <= plan.save_step)
    write_json(
        art / "checkpoint.json",
        _ckpt_meta(
            plan, plan.save_step, tokens, adapter_sha, {"save_point": _save_point_doc(plan)}
        ),
    )


def run_train(
    bundle: dict[str, Any], out: Path, argv: list[str], t0: float, command: str = "train"
) -> dict[str, Any]:
    """train·train-part 의 전 경로: 시작 전 검사(전수 렌더·가림 → 토큰 캐시 · 이음·파일럿 판정) → 학습(재개 · 조기 신호) → 산출 쓰기 → 종료 검사 → manifest."""
    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()
    tok_root = out / PARTIAL_DIR / TOK_ROOT
    plan = checks.precheck(
        bundle.get("params") or {}, out, names=names, tok_root=tok_root, command=command
    )
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    sv = plan.survey
    assert (
        p is not None
        and sv is not None
        and plan.init_dir is not None
        and plan.src_dir is not None
        and plan.tok_dir is not None
    )
    roles = checks.COMMAND_ROLES[command]
    test_knobs = knobs.measure()
    if test_knobs is None and set(plan.hits) == set(roles):
        shutil.rmtree(plan.tok_dir, ignore_errors=True)
        return {
            **{r: plan.hits[r].relative_to(out).as_posix() for r in roles},
            "cached": dict.fromkeys(roles, True),
        }
    from . import engine as E  # noqa: PLC0415

    partial = out / PARTIAL_DIR / plan.keys["trace"].split(":")[-1]
    scratch = partial / "scratch"
    final_model = partial / "final_model"
    final_adapter = partial / "final_adapter"
    for d in (scratch, final_model, final_adapter):
        shutil.rmtree(d, ignore_errors=True)
    lrs = SC.lrs(plan.steps_total, float(p.lr or 0), p.schedule.model_dump())
    assert p.records_per_step is not None
    part = command == "train-part"
    keep = command == "train-keep"
    adapter_cmd = command == checks.ADAPTER_TRAIN_COMMAND  # 〔T3-S — §42.28 ③〕 병합 없음
    if keep:
        assert plan.save_step is not None
        _keep_resume_check(partial, plan.keys["trace"], plan.save_step)
    ck = {
        "sig": plan.keys["trace"],
        "first_step": plan.first_step,
        "last_step": plan.steps_run,
        "step_tokens": 1,
        "resume_root": str(partial / "state"),
        "resume_every": p.resume_every_steps,
        "save_last": part,  # train-part 의 train_state 산출 = 마지막 걸음 상태(sft.md §9)
        # 〔A2 — §42.22 ②〕 train-keep: 저장 걸음 끝에 동기로 내보냄(공용 엔진 export — 재개 상태 저장보다 먼저 · 가중치·옵티마이저·난수·데이터 위치를 건드리지 않음)
        "export_root": str(partial / EPOCH_POINT_DIR) if keep else None,
        "export_steps": [plan.save_step] if keep else [],
        "init_state": str(plan.resume_dir / "state") if plan.resume_dir is not None else None,
        "kill_after_state": knobs.kill_after_state(),
        "skip_optim_resume": knobs.skip_optim_resume(),
        "log_prefix": TOOL,
    }
    watch = None
    watch_dir = partial / "probe_points"
    probe_steps: list[int] = []
    if p.probe is not None:  # 조기 신호(sft.md §8.1 ③ — 보고만) · 걸음 0 은 eval 기준 대조
        from . import probe as PR  # noqa: PLC0415

        probe_steps = _probe_points(plan)
        watch = {
            **PR.score_spec(plan, partial / "probe_plan"),
            "points": probe_steps,
            "dir": str(watch_dir),
            "check_start": plan.first_step == 1,
            "rotate": knobs.probe_rotate(),
            # 걸음 0 대조의 (ⅰ) — 받은 점검이 같은 probe 로 통과했으면 건너뜀(sft.md ⑨ 〔2026-11-28〕 = cpt §15.38 ④-5)
            "eval_skip": PR.preflight_eval_skip(plan) if plan.first_step == 1 else None,
        }
    spec = {
        "init_model_dir": str(plan.init_dir / "model"),
        "tok_dir": str(plan.tok_dir),
        "seed": p.seed,
        "epochs": p.epochs,
        "per_step": p.records_per_step,
        "seq_len": p.seq_len,
        "steps_total": plan.steps_total,
        "steps_run": plan.steps_run,
        "lrs": lrs,
        "deterministic": checks.kernel_deterministic(p),
        "out_model_dir": str(final_model),
        "activation_checkpointing": p.memory.activation_checkpointing,
        "fused_loss": p.memory.fused_loss,
        "restart_positions": not knobs.no_record_mask(),
        "label_break": knobs.label_break(),
        "label_tap_compensate": knobs.label_tap_compensate(),
        "device": "cuda",
        "scratch": str(scratch),
        "ck": ck,
        "lora": lora_spec(p, final_adapter),
        **({"watch": watch} if watch is not None else {}),
        "weight_decay": p.weight_decay,  # 〔§42.30〕 null = SFT_OPT_V1 의 0.0
    }
    val_steps = _val_points(plan) if p.split is not None else []
    if p.split is not None:  # 〔§42.31 판 1.1〕 바퀴 끝(train-keep 은 저장 걸음도) 검증 손실
        spec["val"] = {"points": val_steps, "dir": str(partial / VAL_DIR)}
    if adapter_cmd:  # 〔T3-S — §42.28 ③〕 병합 가중치를 쓰지 않음(adapter/ 만) · 학습 끝 ⓣ 손실(adapter-rt-1 재료 = merge-rt-1 과 같은 표집)
        spec["out_model_dir"] = None
        spec["lora"] = {**spec["lora"], "adapter_probe": _mrt_ids(plan)}
    try:
        res = E.train(spec, num_gpus=p.num_gpus)
    except E.EngineFailure as e:
        item = "probe.start_check" if e.kind == "preflight_check_failed" else "train"
        raise Fail(e.kind, e.message, item=item) from e
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    lr_n = (res.get("lora") or {}).get("trainable_params")
    if (
        p.lora is not None and lr_n != plan.lora_params
    ):  # 대상 층 고르기가 두 자리(엔진 · 시작 전 검사)에서 같은지
        raise Fail(
            "internal_error",
            f"엔진이 단 어댑터 매개변수 {lr_n} ≠ 시작 전 검사가 init 가중치 머리에서 센 {plan.lora_params}",
            item="train",
        )
    writers = {r: M.ArtifactWriter(out, tool=TOOL, name=names[r]) for r in roles}
    trace = res["trace"]
    tokens_seen = sum(r["tokens"] for r in trace)
    pdig = checks.params_digest(p)
    cs_cid = p.chat_source.content_id if p.chat_source else None
    seg_key = (
        SG.segment_key(pdig, plan.until_share, p.records.content_id, checks.init_cid(p), cs_cid)
        if part
        else None
    )
    probe_m, probe_end, probe_check = (
        _probe_measure(plan, watch_dir, probe_steps) if watch is not None else (None, None, None)
    )
    # ── final(train) · point(train-part) · adapter(train-adapter — §42.28 ③) ──
    wf = writers["adapter" if adapter_cmd else "point" if part else "final"]
    if adapter_cmd:
        _write_adapter_art(plan, wf.path, final_adapter, plan.steps_run, tokens_seen)
    else:
        _link_tree(final_model, wf.path / "model")
        adapter_sha = None
        if p.lora is not None:  # adapter/(PEFT 꼴 — sft.md §6.2 ④)
            from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

            _link_tree(final_adapter, wf.path / "adapter")
            adapter_sha = LR.file_sha256(wf.path / "adapter" / LR.ADAPTER_WEIGHTS)
        tpl_src = _copy_template_source(plan.src_dir, wf.path, plan.gen_config_derived)
        _break_exports(wf.path / "model")
        write_json(wf.path / M.LOGS_DIR / "template_source.json", tpl_src)
        write_json(
            wf.path / "checkpoint.json",
            _ckpt_meta(
                plan,
                plan.steps_run,
                tokens_seen,
                adapter_sha,
                {"segment_key": seg_key, "until_share": plan.until_share} if part else None,
            ),
        )
    # ── epoch_point(train-keep — 저장 걸음의 가중치, final 과 같은 꼴 + training.save_point · sft.md §42.22 ②) ──
    if keep:
        assert plan.save_step is not None
        _write_epoch_point(plan, writers["epoch_point"].path, partial, trace)
    # ── 병합 내보내기 왕복 merge-rt-2(sft.md §42.16 ② · (나)는 §42.34 B — train 끝 내보내기 직후 · manifest 전 · 조각 산출은 학습 상태라 하지 않음) ──
    #   실패(후보 보류)는 사후 검사 문제와 함께 한 번에 postcheck_failed 로(산출 없음)
    mrt: dict[str, Any] | None = None
    mrt_probs: list[str] = []
    if adapter_cmd:  # 〔T3-S — §42.28 ③〕 병합 왕복 대신 내보내기 왕복 adapter-rt-1(같은 measure 칸 · rule 로 가름)
        live = (res.get("lora") or {}).get("adapter_probe")
        mrt, mrt_rows, mrt_probs = adapter_roundtrip_check(
            plan, wf.path, live, str(res.get("device") or "cuda")
        )
        (wf.path / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        (wf.path / M.LOGS_DIR / "merge_roundtrip.jsonl").write_text(
            "".join(json.dumps(x, sort_keys=True) + "\n" for x in mrt_rows), encoding="utf-8"
        )
    elif not part:
        mrt, mrt_rows, mrt_probs = merge_roundtrip_check(
            plan,
            wf.path,
            wf.path / "adapter" if p.lora is not None else None,
            str(res.get("device") or "cuda"),
        )
        (wf.path / M.LOGS_DIR).mkdir(parents=True, exist_ok=True)
        (wf.path / M.LOGS_DIR / "merge_roundtrip.jsonl").write_text(
            "".join(json.dumps(x, sort_keys=True) + "\n" for x in mrt_rows), encoding="utf-8"
        )
    # ── train_state(train-part — 마지막 걸음 재개 상태, sft.md §9·§14) ──
    if part:
        ws = writers["train_state"]
        src = partial / "state" / f"step-{plan.steps_run:09d}"
        # 완료 표지 progress.json 에는 걸음 시간이 없음(공용 엔진 tr-5 — 부분 산출 logs/step_seconds/ 에 따로) → 상태 디렉터리를 그대로 산출로
        _link_tree(src, ws.path / "state")
        st_doc: dict[str, Any] = {
            "records": p.records.content_id,
            "init": checks.init_cid(p),
            "chat_source": cs_cid,
            "params_digest": pdig,
            "segment_key": seg_key,
            "until_share": plan.until_share,
            "step": plan.steps_run,
            "steps": plan.steps_total,
            "num_gpus": p.num_gpus,
            "format": "torch_save" if (ws.path / "state" / "model.pt").is_file() else "dcp",
            "probe": probe_end,
        }
        if p.limit is not None:
            st_doc["sample_steps"] = plan.steps_run
        write_json(ws.path / "state.json", st_doc)
    # ── trace ──
    wt = writers["trace"]
    (wt.path / "trace.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in trace),
        encoding="utf-8",
    )
    sp = D.StepPlan(sv.used, p.epochs, p.records_per_step, p.seed)
    order: dict[str, Any] = {
        "seed": p.seed,
        "order_rule": D.ORDER_RULE,
        "records_used": len(sv.used),
        "records_share": p.records_share,
        "epochs": p.epochs,
        "records_per_step": p.records_per_step,
        "steps": sp.total,
        "dropped_tail": sp.dropped_tail,
        "too_long": len(sv.too_long),
        "epoch_order_sha256": [D.order_sha(o) for o in sp.orders],
    }
    if p.limit is not None:
        order["sample_steps"] = plan.steps_run
    if part:
        order["until_share"] = plan.until_share
    write_json(wt.path / "data_order.json", order)
    write_json(
        wt.path / M.LOGS_DIR / "step_seconds.json",
        {
            "scope": "학습 경로만(저장 제외) — 걸음 시작부터 옵티마이저 걸음 뒤까지",
            "step_seconds": res.get("step_seconds"),
        },
    )
    write_json(
        wt.path / M.LOGS_DIR / "resume.json",
        {
            **(res.get("checkpointing") or {}),
            # 이은 조각(resume — sft_state) · 같은 run 의 끊고 이은 걸음은 restarted_at_step(cpt §15.22 ③ 과 같은 이름 구분)
            "resumed_from_state": p.resume.content_id if p.resume is not None else None,
            "first_step": plan.first_step,
            "last_step": plan.steps_run,
        },
    )
    write_json(
        wt.path / M.LOGS_DIR / "selfcheck.json",
        {
            "pack_check": res.get("pack_check"),
            "determinism": res.get("determinism"),
            "device": res.get("device"),
        },
    )
    # 판정·인정(실행 열쇠 밖 — measure 가 아니라 logs, sft.md §8.1 ④·§8.2) · 조기 신호 하락 문턱 넘음 한 줄
    if plan.alarm_judgment is not None:
        write_json(wt.path / M.LOGS_DIR / "alarm_judgment.json", plan.alarm_judgment)
    if plan.pilot_judgment is not None:
        write_json(wt.path / M.LOGS_DIR / "pilot_judgment.json", plan.pilot_judgment)
    if (
        plan.pilot_report is not None
    ):  # 〔판 2 — §42.6〕 짝마다 추출 실패율·상한 도달률(판정 밖 보고)
        write_json(wt.path / M.LOGS_DIR / "pilot_gate.json", plan.pilot_report)
    if probe_m is not None:
        thr = p.alarm_judge.drop_pp if p.alarm_judge is not None else None
        early = [pt for pt in probe_m["points"] if thr is not None and SG.over(pt["drop_pp"], thr)]
        write_json(
            wt.path / M.LOGS_DIR / "early_signal.json",
            {
                "start_check": probe_check,
                "drop_pp_threshold": thr,
                "over": [
                    {"share": x["share"], "step": x["step"], "drop_pp": x["drop_pp"]} for x in early
                ],
                "note": "학습 안 망각 문항(조기 신호 — 보고만, 멈추지 않음 · sft.md §8.1 ③). 정식 판정은 다음 조각의 생성 채점",
            },
        )
        for x in early:
            print(
                f"{TOOL}: 조기 신호 — 진행 {x['share']} 지점(걸음 {x['step']})의 학습 안 망각 문항 평균이 기준보다 {x['drop_pp']:.2f}%p 낮습니다"
                "(멈추지 않음 — 정식 판정은 다음 조각 시작 전 생성 채점)"
            )
    # ── measures ──
    val_m = _val_measure(plan, partial / VAL_DIR, val_steps) if p.split is not None else None
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    loss_tok = sum(r["loss_tokens"] for r in trace)
    lens = [sv.lengths[r] for r in sv.used]
    n_run = plan.steps_run - plan.first_step + 1
    sample = (
        {
            "limit": p.limit,
            "units_in": (
                (SG.point_step(plan.until_share, plan.steps_total) if part else plan.steps_total)
                - plan.first_step
                + 1
            ),
            "units_taken": n_run,
        }
        if p.limit is not None
        else None
    )
    vers = dict(plan.engine_versions)
    measures: dict[str, Any] = {
        "sft.records": {
            "in": sv.n_in,
            "picked": len(sv.picked),
            "too_long": len(sv.too_long),
            "used": len(sv.used),
            "dropped_tail": sp.dropped_tail,
            "bucket_share": D.bucket_share(sv),
            # 〔§42.31〕 분할을 받은 run 만 — 검증 몫으로 뺀 수(표집 = val + too_long + used · 칸 없음 = 분할 없음)
            **({"val": len(sv.val)} if p.split is not None else {}),
        },
        "sft.records.render_trimmed": sv.trimmed,
        "sft.tokens": {
            "total": tokens_seen,
            "loss": loss_tok,
            "response_share": round(loss_tok / tokens_seen, 6) if tokens_seen else None,
            "per_record": {
                "p50": D.percentile(lens, 0.5),
                "p90": D.percentile(lens, 0.9),
                "max": max(lens) if lens else None,
            },
            "pack_fill": (plan.pack or {}).get("fill"),
        },
        "sft.tokens.boundary_straddle": sv.straddle,
        "sft.steps": {
            "T": plan.steps_total,
            "warmup": plan.warmup,
            "records_per_step": p.records_per_step,
            "run": n_run,
            # 〔A2 — §42.22 ②〕 train-keep 만 하위 칸 save_point(그 밖 명령은 칸 자체 없음 — 기존 산출 바이트 불변)
            **({"save_point": _save_point_measure(plan, trace, val_m)} if keep else {}),
        },
        "sft.loss": {
            "first": trace[0]["loss"] if trace else None,
            "last": trace[-1]["loss"] if trace else None,
            "start_response_nll": None,
            # 〔§42.31 판 1.1〕 분할을 받은 run 만 하위 칸 val(칸 없음 = 분할 없음)
            **({"val": val_m} if val_m is not None else {}),
        },
        "sft.lora": checks.lora_measure(plan, p),
        "sft.engine": {
            "torch": vers.get("torch"),
            "transformers": vers.get("transformers"),
            "attn_implementation": "sdpa",
            "flash_attn": False,
            "num_gpus": p.num_gpus,
            "dtype": "bf16",
            "fused_loss": p.memory.fused_loss,
            "activation_checkpointing": p.memory.activation_checkpointing,
            "determinism": res.get("determinism"),
        },
        "sft.throughput": _throughput(res.get("step_seconds") or [], trace),
        # 출발 전 점검·학습 계획은 preflight 명령만(sft.md §11) — 학습 명령은 null(해당 없음)
        "sft.preflight": None,
        "sft.plan": None,
        # S4 — 측정값만(판정·문턱·인정은 logs): 이음 넷을 받은 조각 · 조기 신호(probe 를 받은 run) · 파일럿 셋을 받은 run. 받지 않았으면 null(해당 없음)
        "sft.alarm_check": plan.alarm_check,
        "sft.forgetting_probe": probe_m,
        "sft.pilot_gap": plan.pilot_gap,
        # 판 2(sft.md §42.4·§42.16): ㉳ 토큰화 규칙 대조 · 병합 내보내기 왕복(train 의 final 만 — train-part 는 null)
        "sft.tokenizer_rule": plan.tok_rule,
        "sft.merge_roundtrip": mrt,
        "sft.sample": sample,
        "sft.extrapolated_full": None,
        "sft.test_knobs": test_knobs,
        "sft.wall_seconds": wall,
        "sft.peak_rss_mb": rss,
        "sft.ids_compare": None,  # 〔S-full〕 compare-ids 만
    }
    ins = [(plan.records_m, plan.records_dir), (plan.init_m, plan.init_dir)]
    if sample is not None:
        measures["sft.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="걸음",
            wall=wall,
            peak=rss,
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=extrap.upstream_ratio(ins),
            own_wall=round(
                wall
                - res["train_seconds"]
                + res["train_seconds"] * sample["units_in"] / max(1, n_run),
                3,
            ),
        )
    rights = rights_min(rights_of(plan.records_m), rights_of(plan.init_m))
    if p.chat_source is not None:
        rights = rights_min(rights, rights_of(plan.src_m))
    if plan.resume_dir is not None:  # 이음 조각 — 앞 조각 상태도 부모(sft.md §3)
        rights = rights_min(rights, rights_of(plan.resume_m))
    ignored = {k: v for k, v in p.model_dump(mode="json").items() if k in checks.CACHE_IGNORE}
    bodies = {r: checks.resolved_body(p, r, command) for r in roles}
    for r in roles:
        _write_common(writers[r].path, bodies[r], measures, bundle, argv, out, ignored, command)
    probs: list[str] = []
    for r in roles:
        probs += checks.postcheck(
            writers[r].path,
            r,
            params=p,
            manifest_line=plan.src_m.get("tokenizer_line"),
            trace_dir=wt.path,
            records_dir=plan.records_dir,
            init_dir=plan.init_dir,
            src_dir=plan.src_dir,
            used=sv.used,
            val_ids=sv.val if p.split is not None else None,
        )
    if mrt_probs:  # merge-rt-2 · adapter-rt-1 — 후보 보류(sft.md §42.16 · §42.34 B · §42.28 ③)
        probs = ["후보 보류 — " + "; ".join(mrt_probs), *probs]
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    result: dict[str, Any] = {"cached": {}, "steps_per_second": res.get("steps_per_second")}
    resumed = (res.get("checkpointing") or {}).get("restarted_at_step")
    resumed_tag = (
        "sha256:" + hashlib.sha256(f"step-{resumed:09d}".encode()).hexdigest() if resumed else None
    )
    for role in ("trace", *(r for r in roles if r != "trace")):
        final = _commit(
            writers[role],
            role=role,
            key=plan.keys[role],
            body=bodies[role],
            plan=plan,
            rights=rights,
            resumed_from=resumed_tag,
        )
        if test_knobs is None:
            keyindex.record(out, plan.keys[role], final)
        result[role] = final.relative_to(out).as_posix()
        result["cached"][role] = False
    shutil.rmtree(partial, ignore_errors=True)
    shutil.rmtree(plan.tok_dir, ignore_errors=True)
    return result


def cmd_train(a: argparse.Namespace, argv: list[str]) -> int:
    t0 = time.monotonic()
    out = Path(a.out).resolve()
    try:
        bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: params 파일을 읽지 못함 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") or {}
    if a.precheck_only:
        plan = checks.precheck(
            raw, out, names={**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}, command=a.cmd
        )
        for n in plan.notes:
            print(f"{TOOL}: 알림 — {n}")
        for f in plan.failures:
            print(
                f"{TOOL}: {f.item}: {f.error}: {f.message}\n  다음: {recovery(f.error)}",
                file=sys.stderr,
            )
        if not plan.failures:
            what = (
                "어댑터 꺼내기 — 학습 없음"
                if a.cmd == "export-adapter"
                else "읽기 전용 — 학습 없음"
                if a.cmd in NO_TRAIN_COMMANDS
                else f"걸음 {plan.steps_run}/{plan.steps_total}, 메모리 추정 {plan.memory_estimate_gb} GB"
            )
            print(f"{TOOL}: 시작 전 검사 통과({what}) — 같은 명령을 --precheck-only 없이 돌립니다")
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
        if a.cmd == "preflight":
            from .preflight import run_preflight  # noqa: PLC0415

            res = run_preflight(bundle, out, argv, t0)
        elif a.cmd == "export-adapter":  # 〔T3-S — §42.28 ④〕
            from .export import run_export  # noqa: PLC0415

            res = run_export(bundle, out, argv, t0)
        elif (
            a.cmd in NO_TRAIN_COMMANDS
        ):  # 〔S-full — §42.31·§42.32〕 split · trained-ids · compare-ids
            from . import ids as IDS  # noqa: PLC0415

            res = IDS.run(bundle, out, argv, t0, a.cmd)
        else:
            res = run_train(bundle, out, argv, t0, command=a.cmd)
        sps = res.pop("steps_per_second", None)
        notes = res.pop("screen_notes", None) or []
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
        made = " · ".join(f"{r} {res[r]}" for r in checks.COMMAND_ROLES[a.cmd])
        print(f"{TOOL}: 끝 — {made}" + (f" · {sps} 걸음/초" if sps else ""))
        for n in notes:
            print(f"{TOOL}: 알림 — {n}")
        return 0
    except _PrecheckFailed as e:
        write_json_atomic(status, _failure_doc(e.failures, t0))
        for f in e.failures:
            print(f"{TOOL}: {f.item}: {f.error}: {f.message}", file=sys.stderr)
        return exit_code(e.failures[0].error)
    except Fail as e:
        write_json_atomic(status, _failure_doc([Finding(e.item, e.error_type, e.message)], t0))
        print(f"{TOOL}: {e.error_type}: {e.message}", file=sys.stderr)
        return exit_code(e.error_type)
    except Exception as e:  # noqa: BLE001 — 분류 안 된 실패도 status 에 남김
        doc = _failure_doc([Finding("internal", "internal_error", f"{type(e).__name__}: {e}")], t0)
        doc["traceback"] = traceback.format_exc()
        write_json_atomic(status, doc)
        traceback.print_exc()
        return 1


def cmd_postcheck(a: argparse.Namespace) -> int:
    probs = checks.postcheck(Path(a.artifact))
    for pr in probs:
        print(pr)
    print(
        f"{TOOL}: postcheck {'실패 ' + str(len(probs)) + '건' if probs else '통과'}: {a.artifact}"
    )
    return exit_code("artifact_check_failed") if probs else 0


def cmd_toolspec(a: argparse.Namespace) -> int:
    if a.write:
        TS.write_parameters()
        TS.sync_copies()
    diffs = TS.compare() + TS.copies_diff()
    for d in diffs:
        print(d)
    print(f"{TOOL}: toolspec {'차이 ' + str(len(diffs)) + '건' if diffs else '일치'}")
    return 1 if diffs else 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="pmodel_sft", description="sft — 지시학습(docs/tools/sft.md)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser(
        "train",
        help="mixed_training_jsonl + checkpoint_hf(+ chat_source) → checkpoint_native + sft_trace",
    )
    r.add_argument("--params", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--run-dir", required=True)
    r.add_argument("--corpus-dir")
    r.add_argument("--precheck-only", action="store_true")
    tp = sub.add_parser(
        "train-part",
        help="C 의 지점 조각 — 다음 경보 지점까지만 학습해 지점 가중치 point·학습 상태 train_state·trace(sft.md §8.1)",
    )
    tp.add_argument("--params", required=True)
    tp.add_argument("--out", required=True)
    tp.add_argument("--run-dir", required=True)
    tp.add_argument("--corpus-dir")
    tp.add_argument("--precheck-only", action="store_true")
    tk = sub.add_parser(
        "train-keep",
        help="train 과 같은 학습 + save_epoch 바퀴 끝 걸음의 가중치를 저장점 epoch_point 로 하나 더(sft.md §42.22)",
    )
    tk.add_argument("--params", required=True)
    tk.add_argument("--out", required=True)
    tk.add_argument("--run-dir", required=True)
    tk.add_argument("--corpus-dir")
    tk.add_argument("--precheck-only", action="store_true")
    ta = sub.add_parser(
        "train-adapter",
        help="train 과 같은 학습(LoRA 만) · 병합하지 않고 어댑터 산출 adapter(lora_adapter)·trace — 끝 점검 = 내보내기 왕복 adapter-rt-1(sft.md §42.28 ③)",
    )
    ta.add_argument("--params", required=True)
    ta.add_argument("--out", required=True)
    ta.add_argument("--run-dir", required=True)
    ta.add_argument("--corpus-dir")
    ta.add_argument("--precheck-only", action="store_true")
    xa = sub.add_parser(
        "export-adapter",
        help="끝난 LoRA 병합 산출(lora_final)에서 어댑터를 바이트 그대로 꺼냄 → adapter(lora_adapter) — 학습 없음·CPU(sft.md §42.28 ④)",
    )
    xa.add_argument("--params", required=True)
    xa.add_argument("--out", required=True)
    xa.add_argument("--run-dir", required=True)
    xa.add_argument("--corpus-dir")
    xa.add_argument("--precheck-only", action="store_true")
    for name, hlp in (
        (
            "split",
            "교사 혼합 하나 → 학습·검증 공통 분할 sft_split(규칙 sft-val-1 — CPU · sft.md §42.31 판 1.1)",
        ),
        (
            "trained-ids",
            "학습 run 의 trace(+ records·init·chat_source·split · 선택 checkpoint) → 학습 가능·실제 학습·검증 id 집합 sft_trained_ids(CPU · 읽기 전용 · sft.md §42.32)",
        ),
        (
            "compare-ids",
            "두 sft_trained_ids → 양방향 집합 차 수 sft_ids_compare(CPU · sft.md §42.31 판 1.3)",
        ),
    ):
        q = sub.add_parser(name, help=hlp)
        q.add_argument("--params", required=True)
        q.add_argument("--out", required=True)
        q.add_argument("--run-dir", required=True)
        q.add_argument("--corpus-dir")
        q.add_argument("--precheck-only", action="store_true")
    f = sub.add_parser(
        "preflight",
        help="출발 전 점검 — 본 학습과 같은 설정으로 짧게 학습해 점검표·측정·학습 계획 → sft_preflight(sft.md §11)",
    )
    f.add_argument("--params", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--run-dir", required=True)
    f.add_argument("--corpus-dir")
    f.add_argument("--precheck-only", action="store_true")
    pc = sub.add_parser("postcheck", help="완성된 산출물 하나를 다시 전수 검사")
    pc.add_argument("artifact")
    ts = sub.add_parser("toolspec", help="SftParams → tool.toml [parameters] 생성·대조")
    ts.add_argument("--check", action="store_true")
    ts.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd in (
        "train",
        "train-part",
        "train-keep",
        "preflight",
        "train-adapter",
        "export-adapter",
        *NO_TRAIN_COMMANDS,
    ):
        return cmd_train(a, argv)
    if a.cmd == "postcheck":
        return cmd_postcheck(a)
    return cmd_toolspec(a)
