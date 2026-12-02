#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gemma 첫 실험 성공 판정(조율자 운영 도구 — 도구 코드 아님). 정본: docs/tools/sft.md §42.11 · 같은 셈 대조 = §42.17 `evcond-1` · 사전 등록 = §42.18 `sftsel-1` ③.

규칙(사람 결정 D2-0724 ① · D2-0728 ② — 값은 설정 experiments.gemma_repro.success 에서 읽음, 이 파일에 숫자를 두지 않음). 갈래마다:
  ⓐ 기출  = 505 eval.accuracy ≥ 기준(gemma-4-12b-it 그대로 — A0m) 505 × (1 + exam_rel_gain_min)
  ⓑ 일반  = 감시 넷 eval.accuracy 단순 평균 ≥ 기준 넷 평균 × (1 − general_rel_drop_max)
  성공 = ⓐ ∧ ⓑ · 경계 같음 = 통과(EPS 1e-12).
갈래 → 산출 이름은 레시피에서 읽음(sft_short_gemma_lora · ev_final_pool_gemma · ev_gemma_sft · a0m_gen_*). 입력 = 출력 루트의 승인 산출
(평가·지시학습 끝 = `approved` · 기준 모델 = `gate_passed` 별칭)의 measures.json·bundle.json·manifest.json 과 모델 checkpoint.json 의 bos·declaration.arch 만
(문항 글·results.jsonl 은 열지 않음). 장부·설정은 쓰지 않음 — 장부 문안 한 줄을 찍고 조율자가 옮김.

〔사람 결정 D2-0867 — 구현 회차 A2〕 「1바퀴 끝 대 final」 행(보고만 — 판정·끝 코드 무관): 갈래마다 1바퀴 끝 저장점(sft_short_gemma_lora outputs.epoch_point)의
299·감시 넷 평가(ev_sft_point_gemma run <갈래>_tune·<갈래>_watch_<묶음>)를 final 행 아래에 — 없으면 「1바퀴 끝 — 아직 없음」, 대조가 어긋나면 「조건 어긋남 — <칸>」(값 없음).

〔§42.26 · D2-0907〕 지시 출발 갈래 `it`: 단계 이름을 갈래 → 단계 표 ARM_STAGES 에서 고름(표에 없는 갈래 = 기존 상수 넷). 그 갈래는 505 사전 등록 밖이라
505 를 찾지 않고(입력 모자람 아님) ⓐ 기출을 개발 기출 299 로 대신 셈(기준 A0m 299 · 같은 exam_rel_gain_min 상대) — 판정 줄·JSON 에 「잠정 — 299 대용」
(provisional: true · exam_suite: "tune") · 505 열 「—」 · direction None. ⓑ 일반은 그대로. 지시 출발만 판정할 때는 --arms it.

끝 코드: 0 판정 끝 · 성공 갈래 하나 이상 · 2 판정 끝 · 성공 갈래 없음(사람에게) · 3 입력 모자람 · 조건 불일치(evcond-1) · 사전 등록 밖 505(판정 못 함).
실행: python3 -I scripts/ops/judge_gemma_repro.py [--output-root DIR] [--recipe FILE] [--config FILE] [--arms b0,loracpt[,cand] | it] [--json FILE]
자기 시험: python3 -I scripts/ops/judge_gemma_repro.py --selftest
표준 라이브러리 + yaml 만 씀.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
RULE_ID = "evcond-1"
DECISION = "D2-0728 ②"
EPS = 1e-12
DEFAULT_ARMS = ("b0", "loracpt")  # 사람 결정 D2-0826 ⑤ — cand 는 첫 판정 뒤 --arms 로 더함
BASE_ARM = "gemma-4-12b-it"  # each_model 갈래(base_model.model_choice.measure_only 의 항목 — 산출 이름 끝에 「.<갈래>」)
WATCH = ("kmmlu_redux", "kmmlu_pro", "haerae", "mmlu_pro")
WATCH_LABEL = {
    "kmmlu_redux": "KMMLU-Redux",
    "kmmlu_pro": "KMMLU-Pro(법 밖)",
    "haerae": "HAE-RAE",
    "mmlu_pro": "MMLU-Pro(법 밖)",
}
POOL, TUNE = "pool", "tune"
SUITE_LABEL = {POOL: "최종 기출 505", TUNE: "개발 기출 299", **WATCH_LABEL}
# 레시피 단계 이름(§42.11 「갈래 → 산출 이름은 레시피에서 읽음」 — 단계 이름만 여기, 산출 이름은 레시피의 outputs)
ST_SFT = "sft_short_gemma_lora"
ST_POOL = "ev_final_pool_gemma"
ST_EV = "ev_gemma_sft"
ST_POINT = "ev_sft_point_gemma"  # 〔D2-0867 · §42.22〕 1바퀴 끝 저장점 평가(보고만)
# 〔§42.26 · D2-0907〕 갈래 → 단계 표(표에 없는 갈래 = 위 상수 넷). 산출 이름은 표에 두지 않음 — 레시피 outputs 에서 읽음
# (run id 규약 `<갈래>` · `<갈래>_tune` · `<갈래>_watch_<묶음>` 그대로). pool = None → 505 사전 등록 밖 갈래(299 대용 잠정 판정)
ARM_STAGES: dict[str, dict[str, str | None]] = {
    "it": {
        "sft": "sft_short_gemma_it_lora",
        "ev": "ev_gemma_sft_it",
        "point": "ev_sft_point_it_gemma",
        "pool": None,
    },
}
PROVISIONAL_NOTE = "잠정 — 개발 기출 299 대용(505 사전 등록 밖 · 최종 성공 판정 아님)"
POINT_NOTE = "1바퀴 끝 가중치는 1바퀴만 학습한 모델과 같지 않음(학습률이 전체 일정의 중간) — 2바퀴째가 더한 것의 근사 신호"
ST_BASE = {
    POOL: "a0m_gen_tune_pool",
    TUNE: "a0m_gen_tune",
    **{w: f"a0m_gen_watch_{w}" for w in WATCH},
}
FINAL_POOL_PREFIX = "final-pool-"
GEMMA_ARCH_PREFIX = "gemma4"

# §42.17 표 `evcond-1` 의 「필수 같음」 칸 — (갈래, 칸 이름, 읽는 자리, 예비 칸 — 쓰지 않음). 읽는 자리: (파일, 경로…) · 파일 = bundle | measures | manifest | bos
# 대조 전에 두 쪽 모두 「칸 없음 정규화」(§42.17 〔정정 2026-11-30 — D2-0837〕 · normalize_determinism)를 거친다:
#   ⓐ batch_invariant_policy·batch_invariant_reason — 칸 없음 = "required"·null 로 읽고 **대조하지 않음**(보고 칸 — 설정 방식이지 적용값이 아님)
#   ⓑ turn_end_stop — 칸 없음 = null 로 읽고 turn_end_stop.id 를 그 값으로 대조(한쪽만 칸 있음 = 어긋남)
#   ⓒ batch_invariant — 정규화하지 않음(칸 없음 = 입력 모자람 → 끝 코드 3). 그 밖 칸도 없으면 입력 모자람.
EVCOND: tuple[tuple[str, str, tuple[str, ...], bool], ...] = (
    ("묶음", "평가 묶음 content_id", ("bundle", "eval_suite_content_id"), False),
    ("묶음", "제외 문항", ("bundle", "dropped_items"), False),
    ("묶음", "장부 들어옴", ("measures", "eval.ledger", "in"), False),
    ("묶음", "장부 나감", ("measures", "eval.ledger", "out"), False),
    ("렌더", "렌더 판", ("bundle", "render", "id"), False),
    ("렌더", "답 지시 sha", ("bundle", "render", "ans_inst_sha256"), False),
    ("렌더", "채팅 틀 sha", ("bundle", "render", "chat_template_sha256"), False),
    ("렌더", "생각 모드", ("bundle", "render", "thinking", "mode"), False),
    ("렌더", "생각 끄는 방법", ("bundle", "render", "thinking", "method"), False),
    ("렌더", "생각 값", ("bundle", "render", "thinking", "value"), False),
    ("렌더", "예시 문항(few-shot)", ("measures", "eval.fewshot"), False),
    ("추출·채점", "추출 규칙", ("bundle", "extract_ref"), False),
    ("추출·채점", "하네스 판", ("bundle", "harness_version"), False),
    ("추출·채점", "우연 정답률", ("bundle", "chance"), False),
    ("생성", "생성 상한 토큰", ("bundle", "gen_config", "max_tokens"), False),
    ("생성", "온도", ("bundle", "gen_config", "temperature"), False),
    ("생성", "생성 시드", ("bundle", "gen_config", "seed"), False),
    ("생성", "시드 목록", ("bundle", "seeds"), False),
    ("엔진 적용값", "엔진", ("measures", "eval.determinism", "engine"), False),
    ("엔진 적용값", "배치", ("measures", "eval.determinism", "batch"), False),
    ("엔진 적용값", "텐서 병렬", ("measures", "eval.determinism", "tensor_parallel"), False),
    ("엔진 적용값", "접두 캐시", ("measures", "eval.determinism", "prefix_caching"), False),
    ("엔진 적용값", "배치 불변", ("measures", "eval.determinism", "batch_invariant"), False),
    (
        "엔진 적용값",
        "턴 끝 멈춤 id",
        ("measures", "eval.determinism", "turn_end_stop", "id"),
        False,
    ),
    ("엔진 적용값", "엔진 판", ("manifest", "producer", "engine_versions"), False),
    ("토크나이저", "토크나이저 줄", ("manifest", "tokenizer_line"), False),
    ("BOS", "BOS 접두 id", ("bos", "prefix_ids"), False),
)
REPORT_RATES = (
    "extract_fail_rate",
    "truncated_rate",
    "abstain_rate",
    "fallback_rate",
    "multi_rate",
)


def arm_stages(arm: str) -> dict[str, str | None]:
    """갈래의 레시피 단계 이름 넷(sft · ev · point · pool) — 표 ARM_STAGES 에 없으면 기존 상수 넷."""
    return ARM_STAGES.get(arm) or {"sft": ST_SFT, "ev": ST_EV, "point": ST_POINT, "pool": ST_POOL}


class InputProblem(Exception):  # noqa: N818 — 선례 select_lr_gemma.py 와 같은 이름
    """입력 모자람 · 조건 불일치 · 사전 등록 밖 505 → 끝 코드 3."""


# ---------------------------------------------------------------- 읽기
def _load_json(p: Path) -> Any:
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def _load_yaml(p: Path) -> Any:
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    with p.open(encoding="utf-8") as f:
        return yaml.load(f, Loader=loader)  # noqa: S506 — SafeLoader 계열만


def _load_resolved(p: Path) -> dict:
    """resolved_config.yaml = 머리 주석(#) + JSON 본문(select_lr_gemma.py 와 같은 읽기)."""
    text = p.read_text(encoding="utf-8")
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    try:
        return json.loads(body) or {}
    except ValueError:
        return yaml.safe_load(text) or {}


def _dig(d: Any, path: tuple[str, ...]) -> Any:
    for k in path:
        if not isinstance(d, dict) or k not in d:
            raise KeyError(".".join(path))
        d = d[k]
    return d


def find_alias(out_root: Path, tool: str, name: str, alias: str) -> tuple[Path, str] | None:
    """별칭(철회 아님)이 가리키는 산출 폴더와 content_id — 없으면 None(가장 늦은 산출로 대신하지 않음)."""
    al = out_root / tool / name / "_aliases.json"
    if not al.is_file():
        return None
    try:
        rows = _load_json(al).get("aliases", [])
    except (ValueError, OSError, AttributeError):
        return None
    for a in rows:
        if (
            a.get("alias") == alias
            and not a.get("revoked")
            and isinstance(a.get("content_id"), str)
        ):
            d = out_root / tool / name / a["content_id"].split(":")[-1][:12]
            if (d / "manifest.json").is_file():
                return d, a["content_id"]
    return None


def read_model(out_root: Path, tool: str, name: str, alias: str) -> dict:
    hit = find_alias(out_root, tool, name, alias)
    if hit is None:
        raise InputProblem(f"모델 승인 별칭 없음: {tool}/{name}@{alias}")
    d, cid = hit
    try:
        ck = _load_json(d / "checkpoint.json")
    except (OSError, ValueError) as e:
        raise InputProblem(f"checkpoint.json 을 읽지 못함: {d} ({e})") from e
    bos = ck.get("bos")
    return {
        "name": name,
        "dir": d,
        "content_id": cid,
        "bos": bos if isinstance(bos, dict) else {},
        "arch": (ck.get("declaration") or {}).get("arch"),
    }


def read_eval(out_root: Path, name: str) -> dict:
    hit = find_alias(out_root, "eval", name, "approved")
    if hit is None:
        raise InputProblem(f"평가 승인 별칭 없음: eval/{name}@approved")
    d, cid = hit
    try:
        me = _load_json(d / "measures.json")
        bu = _load_json(d / "bundle.json")
        mf = _load_json(d / "manifest.json")
    except (OSError, ValueError) as e:
        raise InputProblem(f"평가 산출을 읽지 못함: {d} ({e})") from e
    acc = me.get("eval.accuracy")
    if not isinstance(acc, (int, float)) or isinstance(acc, bool) or not math.isfinite(acc):
        raise InputProblem(f"정답률 칸 eval.accuracy 가 수가 아님: {d}")
    if me.get("eval.sample") is not None or me.get("eval.test_knobs") is not None:
        raise InputProblem(f"표본·시험 손잡이 산출은 판정에 쓰지 않음: {d}")
    lo, hi = me.get("eval.accuracy_ci_low"), me.get("eval.accuracy_ci_high")
    ci = (
        (float(lo), float(hi))
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (lo, hi))
        else None
    )
    gen = me.get("eval.generation") if isinstance(me.get("eval.generation"), dict) else {}
    norm = normalize_determinism(me)
    det = norm.get("eval.determinism") if isinstance(norm.get("eval.determinism"), dict) else {}
    return {
        "name": name,
        "dir": d,
        "id": d.name,
        "content_id": cid,
        "accuracy": float(acc),
        "ci": ci,
        "n": me.get("eval.n"),
        "measures": norm,  # 칸 없음 정규화 뒤(대조는 이것으로)
        "engine_policy": {  # 보고 칸(대조하지 않음)
            "batch_invariant_policy": det.get("batch_invariant_policy"),
            "batch_invariant_reason": det.get("batch_invariant_reason"),
        },
        "bundle": bu,
        "manifest": mf,
        "overall": gen.get("overall") if isinstance(gen.get("overall"), dict) else {},
        "by_task": gen.get("by_task") if isinstance(gen.get("by_task"), dict) else {},
    }


def read_success(cfg: Path) -> dict:
    try:
        c = _load_yaml(cfg)
        s = c["experiments"]["gemma_repro"]["success"]
        g, d = s["exam_rel_gain_min"], s["general_rel_drop_max"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as e:
        raise InputProblem(f"설정 experiments.gemma_repro.success 를 읽지 못함: {cfg} ({e})") from e
    for k, v in (("exam_rel_gain_min", g), ("general_rel_drop_max", d)):
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0 <= v < 1):
            raise InputProblem(
                f"설정 experiments.gemma_repro.success.{k} = {v!r} — 0 이상 1 미만의 수가 아님(사람 값)"
            )
    return {"exam_rel_gain_min": float(g), "general_rel_drop_max": float(d)}


# ---------------------------------------------------------------- 레시피 → 이름
def _stage(rec: dict, st: str) -> dict:
    s = (rec.get("stages") or {}).get(st)
    if not isinstance(s, dict) or not isinstance(s.get("runs"), list):
        raise InputProblem(f"레시피에 단계 {st} 가 없음")
    return s


def _run(rec: dict, st: str, rid: str) -> dict:
    for r in _stage(rec, st)["runs"]:
        if isinstance(r, dict) and r.get("id") == rid:
            return r
    raise InputProblem(f"레시피 단계 {st} 에 run {rid} 가 없음")


def _out(run: dict, role: str, st: str) -> str:
    v = (run.get("outputs") or {}).get(role)
    if not isinstance(v, str) or not v:
        raise InputProblem(f"레시피 단계 {st} run {run.get('id')} 에 outputs.{role} 가 없음")
    return v


def _ref(ref: Any) -> tuple[str, str, str]:
    """art://<도구>/<이름>@<별칭> → (도구, 이름, 별칭)."""
    if not isinstance(ref, str) or not ref.startswith("art://") or "@" not in ref:
        raise InputProblem(f"참조 꼴이 아님: {ref!r}")
    body, alias = ref[len("art://") :].rsplit("@", 1)
    tool, _, name = body.partition("/")
    return tool, name, alias


def recipe_names(rec: dict, arms: list[str], base_arm: str) -> dict:
    names: dict[str, Any] = {"arms": {}, "base": {}, "prereg": []}
    for a in arms:
        ast = arm_stages(a)
        st_sft = str(ast["sft"])
        sft_run = _run(rec, st_sft, a)
        final = _out(sft_run, "final", st_sft)
        # pool 이 None 인 갈래는 505 를 찾지 않음(§42.26 (다) — 입력 모자람 아님)
        ev = {s: eval_step(a, s) for s in ((POOL,) if ast["pool"] else ()) + (TUNE, *WATCH)}
        outs = {}
        for s, (st, rid) in ev.items():
            r = _run(rec, st, rid)
            outs[s] = _out(r, "results", st)
            tool, nm, _al = _ref((r.get("consumes") or {}).get("model_native"))
            if (tool, nm) != ("sft", final):
                raise InputProblem(
                    f"레시피 {st} run {rid} 의 모델이 갈래 {a} 의 지시학습 끝({final})이 아님({tool}/{nm}) — 배선 확인"
                )
        names["arms"][a] = {"final": final, "evals": outs, "provisional": not ast["pool"]}
    model_ref = None
    for s, st in ST_BASE.items():
        runs = [r for r in _stage(rec, st)["runs"] if isinstance(r, dict) and r.get("each_model")]
        if len(runs) != 1:
            raise InputProblem(f"레시피 단계 {st} 에 each_model run 이 하나가 아님({len(runs)})")
        names["base"][s] = f"{_out(runs[0], 'results', st)}.{base_arm}"
        m = (runs[0].get("consumes") or {}).get("model")
        if model_ref is not None and m != model_ref:
            raise InputProblem(f"기준 단계들의 모델 참조가 서로 다름({model_ref} 대 {m})")
        model_ref = m
    tool, nm, al = _ref(model_ref)
    names["base_model"] = {"tool": tool, "name": f"{nm}.{base_arm}", "alias": al}
    names["prereg"] = sorted(
        _out(r, "results", ST_POOL) for r in _stage(rec, ST_POOL)["runs"] if isinstance(r, dict)
    )
    return names


# ---------------------------------------------------------------- 사전 등록 대조(§42.18 ③)
def prereg_violations(out_root: Path, prereg: list[str]) -> list[str]:
    """출력 루트의 final-pool-* 산출(끝난 것 — manifest.json 이 있는 폴더 전부) 가운데 모델이 Gemma 계열인데 레시피 run 표 밖인 것."""
    base = out_root / "eval"
    bad: list[str] = []
    if not base.is_dir():
        return bad
    for nd in sorted(
        p for p in base.iterdir() if p.is_dir() and p.name.startswith(FINAL_POOL_PREFIX)
    ):
        if nd.name in prereg:
            continue
        for d in sorted(p for p in nd.iterdir() if p.is_dir() and not p.name.startswith("_")):
            if not (d / "manifest.json").is_file():
                continue
            try:
                params = _load_resolved(d / "resolved_config.yaml").get("params") or {}
                m = params.get("model_native") or params.get("model") or {}
                mdir = Path(str(m.get("path", "")).replace("<output>", str(out_root)))
                arch = (_load_json(mdir / "checkpoint.json").get("declaration") or {}).get("arch")
            except (OSError, ValueError, AttributeError, yaml.YAMLError):
                bad.append(
                    f"eval/{nd.name}/{d.name}(모델 계열을 확인하지 못함 — 사전 등록 밖으로 봄)"
                )
                continue
            if isinstance(arch, str) and arch.startswith(GEMMA_ARCH_PREFIX):
                bad.append(f"eval/{nd.name}/{d.name}(모델 arch {arch})")
    return bad


# ---------------------------------------------------------------- 같은 셈 대조(§42.17 evcond-1)
def normalize_determinism(me: dict) -> dict:
    """§42.17 칸 없음 정규화 — eval 이 조건부로만 적는 칸을 두 쪽 같은 규칙으로 채운 measures 사본(원본은 바꾸지 않음).

    batch_invariant_policy·batch_invariant_reason 없음 → "required"·None(보고 칸) · turn_end_stop 없음 → {"id": None}(대조 칸) ·
    batch_invariant 는 손대지 않음(없으면 대조 때 입력 모자람). eval.determinism 자체가 없으면 그대로 둠(대조 때 입력 모자람)."""
    det = me.get("eval.determinism")
    if not isinstance(det, dict):
        return me
    d2 = dict(det)
    d2.setdefault("batch_invariant_policy", "required")
    d2.setdefault("batch_invariant_reason", None)
    d2.setdefault("turn_end_stop", {"id": None})
    return {**me, "eval.determinism": d2}


def _cond_value(ev: dict, model: dict, path: tuple[str, ...], optional: bool) -> Any:
    src, rest = path[0], path[1:]
    doc = {
        "bundle": ev["bundle"],
        "measures": ev["measures"],
        "manifest": ev["manifest"],
        "bos": model["bos"],
    }[src]
    try:
        v = _dig(doc, rest)
    except KeyError:
        raise InputProblem(
            f"{ev['name']}: 대조 칸 {src}.{'.'.join(rest)} 이 없음(evcond-1 — 판정 못 함)"
        ) from None
    if rest == ("dropped_items",) and isinstance(v, list):
        return sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in v)  # 집합으로 대조
    return v


def evcond_mismatch(cand: dict, cmodel: dict, base: dict, bmodel: dict) -> list[str]:
    """필수 같음 칸 가운데 어긋난 것(「갈래 · 칸 이름: 후보 값 대 기준 값」)."""
    out = []
    for group, label, path, optional in EVCOND:
        a = _cond_value(cand, cmodel, path, optional)
        b = _cond_value(base, bmodel, path, optional)
        if a != b:
            out.append(f"{group} · {label}: 후보 {_short(a)} 대 기준 {_short(b)}")
    return out


def _short(v: Any) -> str:
    s = json.dumps(v, ensure_ascii=False, sort_keys=True) if not isinstance(v, str) else v
    return s if len(s) <= 80 else s[:77] + "…"


# ---------------------------------------------------------------- 판정
def _hw(ev: dict) -> float | None:
    return (ev["ci"][1] - ev["ci"][0]) / 2 if ev["ci"] else None


def judge_arm(c: dict[str, dict], b: dict[str, dict], succ: dict) -> dict:
    """ⓐ 기출 = 505(c 에 505 가 없으면 299 로 대신 — 잠정, §42.26 (다)) · ⓑ 일반 = 감시 넷 평균."""
    g, d = succ["exam_rel_gain_min"], succ["general_rel_drop_max"]
    provisional = POOL not in c
    ex = TUNE if provisional else POOL
    exam, bexam = c[ex]["accuracy"], b[ex]["accuracy"]
    thr_exam = bexam * (1 + g)
    wavg = sum(c[w]["accuracy"] for w in WATCH) / len(WATCH)
    bwavg = sum(b[w]["accuracy"] for w in WATCH) / len(WATCH)
    thr_w = bwavg * (1 - d)
    pass_exam = exam >= thr_exam - EPS
    pass_w = wavg >= thr_w - EPS
    # 경계 표시(판정은 그대로): 판정 값이 문턱에서 그 값 95% 구간 반폭 안. 감시 평균의 반폭 = √(Σ 반폭²) ÷ 4(묶음끼리 독립 근사)
    hw_exam = _hw(c[ex])
    hws = [_hw(c[w]) for w in WATCH]
    hw_w = (
        math.sqrt(sum(h * h for h in hws)) / len(WATCH) if all(h is not None for h in hws) else None
    )
    rel = {
        s: (c[s]["accuracy"] - b[s]["accuracy"]) / b[s]["accuracy"] if b[s]["accuracy"] else None
        for s in c
    }
    direction = None
    if (
        not provisional
        and rel[POOL] is not None
        and rel[TUNE] is not None
        and (rel[POOL] > 0) != (rel[TUNE] > 0)
    ):
        direction = "방향 어긋남(299 와 505 의 상대 변화 부호가 다름)"
    return {
        "provisional": provisional,
        "exam_suite": ex,
        "exam": exam,
        "exam_base": bexam,
        "exam_threshold": thr_exam,
        "exam_pass": pass_exam,
        "watch_avg": wavg,
        "watch_base_avg": bwavg,
        "watch_threshold": thr_w,
        "watch_pass": pass_w,
        "success": pass_exam and pass_w,
        "boundary": {
            "exam": hw_exam is not None and abs(exam - thr_exam) <= hw_exam + EPS,
            "watch": hw_w is not None and abs(wavg - thr_w) <= hw_w + EPS,
            "exam_halfwidth": hw_exam,
            "watch_halfwidth": hw_w,
        },
        "rel_change": rel,
        "pp_change": {s: c[s]["accuracy"] - b[s]["accuracy"] for s in c},
        "direction": direction,
        "tune": c[TUNE]["accuracy"],
        "tune_base": b[TUNE]["accuracy"],
    }


# ---------------------------------------------------------------- 1바퀴 끝 대 final(보고만 — §42.11 〔D2-0867〕)
def point_names(rec: dict, arms: list[str]) -> dict[str, dict | None]:
    """갈래 → {model: 저장점 산출 이름, evals: {묶음: 평가 산출 이름}} — 레시피에 저장점이 없으면 None, 배선이 어긋나면 {error}. 판정 입력이 아님(예외를 밖으로 내지 않음)."""
    out: dict[str, dict | None] = {}
    for a in arms:
        st_sft, st_point = str(arm_stages(a)["sft"]), str(arm_stages(a)["point"])
        try:
            ep = (_run(rec, st_sft, a).get("outputs") or {}).get("epoch_point")
            if not isinstance(ep, str) or not ep:
                out[a] = None
                continue
            evs = {}
            for s in (TUNE, *WATCH):
                rid = f"{a}_tune" if s == TUNE else f"{a}_watch_{s}"
                r = _run(rec, st_point, rid)
                tool, nm, _al = _ref((r.get("consumes") or {}).get("model_native"))
                if (tool, nm) != ("sft", ep):
                    raise InputProblem(
                        f"레시피 {st_point} run {rid} 의 모델이 갈래 {a} 의 저장점({ep})이 아님({tool}/{nm})"
                    )
                evs[s] = _out(r, "results", st_point)
            out[a] = {"model": ep, "evals": evs}
        except InputProblem as e:
            out[a] = {"error": str(e)}
    return out


def point_row(
    out_root: Path,
    pn: dict | None,
    base: dict[str, dict],
    bmodel: dict,
    cand: dict[str, dict],
    st_sft: str = ST_SFT,
) -> dict:
    """한 갈래의 「1바퀴 끝」 행 — status: missing(아직 없음) · mismatch(조건 어긋남 — 값 없음) · measured(값).
    같은 셈 대조 = evcond-1(저장점 299 ↔ 기준 299 · 저장점 감시 ↔ 기준 감시) + 계보(묶음 모델 = 저장점 승인 content_id)."""
    if pn is None:
        return {
            "status": "missing",
            "why": f"레시피에 저장점 산출({st_sft} outputs.epoch_point)이 없음",
        }
    if "error" in pn:
        return {"status": "mismatch", "why": [pn["error"]]}
    try:
        model = read_model(out_root, "sft", pn["model"], "approved")
        evs = {s: read_eval(out_root, nm) for s, nm in pn["evals"].items()}
    except InputProblem as e:
        return {"status": "missing", "why": str(e)}
    why: list[str] = []
    for s, ev in evs.items():
        if ev["bundle"].get("model_content_id") != model["content_id"]:
            why.append(f"{SUITE_LABEL[s]} 계보 — 묶음의 모델 ≠ 저장점 {pn['model']}@approved")
        try:
            why += [f"{SUITE_LABEL[s]} {x}" for x in evcond_mismatch(ev, model, base[s], bmodel)]
        except InputProblem as e:
            why.append(f"{SUITE_LABEL[s]} {e}")
    if why:
        return {"status": "mismatch", "why": why}
    by = {}
    for s, ev in evs.items():
        b, f = base[s]["accuracy"], cand[s]["accuracy"]
        by[s] = {
            "output": f"eval/{ev['name']}/{ev['id']}",
            "accuracy": ev["accuracy"],
            "ci": ev["ci"],
            "pp_vs_base": ev["accuracy"] - b,
            "rel_vs_base": (ev["accuracy"] - b) / b if b else None,
            "minus_final_pp": ev["accuracy"] - f,
            "extract_fail_rate": ev["overall"].get("extract_fail_rate"),
            "truncated_rate": ev["overall"].get("truncated_rate"),
        }
    wavg = sum(evs[w]["accuracy"] for w in WATCH) / len(WATCH)
    bw = sum(base[w]["accuracy"] for w in WATCH) / len(WATCH)
    fw = sum(cand[w]["accuracy"] for w in WATCH) / len(WATCH)
    return {
        "status": "measured",
        "model": {"name": model["name"], "content_id": model["content_id"]},
        "tune": evs[TUNE]["accuracy"],
        "watch_avg": wavg,
        "watch_avg_pp_vs_base": wavg - bw,
        "watch_avg_rel_vs_base": (wavg - bw) / bw if bw else None,
        "watch_avg_minus_final_pp": wavg - fw,
        "by_suite": by,
    }


def pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.2f}%"


def pp(x: float | None) -> str:
    return "—" if x is None else f"{x * 100 + 0.0:+.2f}%p"


def rel_s(x: float | None) -> str:
    return "—" if x is None else f"{x * 100 + 0.0:+.1f}%"


# ---------------------------------------------------------------- 다음 명령(ux 2026-11-30 지적 3-1)
def eval_step(arm: str, s: str) -> tuple[str, str]:
    """갈래 arm 의 묶음 s 평가를 내는 레시피 (단계, run) — recipe_names 의 짝과 같음(단계는 arm_stages 에서)."""
    ast = arm_stages(arm)
    if s == POOL:
        if not ast["pool"]:
            raise InputProblem(
                f"갈래 {arm} 는 최종 기출 505 평가 단계가 없음(사전 등록 밖 — §42.26)"
            )
        return str(ast["pool"]), arm
    if s == TUNE:
        return str(ast["ev"]), f"{arm}_tune"
    return str(ast["ev"]), f"{arm}_watch_{s}"


def next_cmd(stage: str, run_id: str | None = None) -> str:
    """문제 줄 끝의 다음 명령 — 그 산출을 내고 승인한 뒤 다시 판정."""
    r = f" --run {run_id}" if run_id else ""
    return f" → `pmodel run {stage}{r}` 뒤 `pmodel decide`(승인)"


def status_cmd(stage: str | None) -> str:
    """구체 run 을 모를 때의 다음 명령 — 그 단계 상태를 보고 돌린 뒤 승인(단계를 모르면 전체 상태)."""
    where = f" --stage {stage}" if stage else ""
    return f" → `pmodel status{where}` 로 확인해 돌린 뒤 `pmodel decide`(승인)"


def stage_of(rec: dict, name: str) -> str | None:
    """산출 이름(each_model 갈래 접미 「.<갈래>」 포함)을 내는 레시피 단계 — 없으면 None."""
    for st, sv in (rec.get("stages") or {}).items():
        for r in (sv or {}).get("runs") or [] if isinstance(sv, dict) else []:
            for v in ((r or {}).get("outputs") or {}).values() if isinstance(r, dict) else []:
                if isinstance(v, str) and (name == v or name.startswith(v + ".")):
                    return str(st)
    return None


#: 앞 단계(설정·레시피)에서 멈출 때의 다음 행동 — 산출이 아니라 파일을 고친 뒤 이 스크립트를 다시 돌림
RERUN = " → 고친 뒤 `python3 -I scripts/ops/judge_gemma_repro.py` 로 다시 판정합니다"


# ---------------------------------------------------------------- 본체
def run(
    out_root: Path,
    recipe: Path,
    cfg: Path,
    arms: list[str],
    json_out: Path | None,
    base_arm: str = BASE_ARM,
    echo=print,
) -> int:
    echo(
        f"[Gemma 첫 실험 성공 판정 — {DECISION} · 같은 셈 대조({RULE_ID} — 후보와 기준이 같은 채점 조건인지) · docs/tools/sft.md §42.11·§42.17]"
    )
    echo(f"출력 루트: {out_root} · 레시피: {recipe} · 설정: {cfg} · 갈래: {', '.join(arms)}")
    problems: list[str] = []
    hint = RERUN  # 바깥 단계에서 멈출 때 붙일 다음 명령(단계마다 바꿈 — ux 2026-11-30 지적 3-1: 모든 문제 줄에 명령 하나)
    try:
        succ = read_success(cfg)
        try:
            rec = _load_yaml(recipe)
        except (OSError, yaml.YAMLError) as e:
            raise InputProblem(f"레시피를 읽지 못함: {recipe} ({e})") from e
        names = recipe_names(rec, arms, base_arm)
        hint = status_cmd(ST_POOL)
        bad = prereg_violations(out_root, names["prereg"])
        if bad:
            raise InputProblem(
                "사전 등록 밖 최종 기출(505 문항) 사용(docs/tools/sft.md §42.18 ③ — 레시피 ev_final_pool_gemma run 표가 동결 목록): "
                + " · ".join(bad)
            )
        bm = names["base_model"]
        hint = status_cmd(stage_of(rec, bm["name"]))
        bmodel = read_model(out_root, bm["tool"], bm["name"], bm["alias"])
        hint = RERUN
        base: dict[str, dict] = {}
        for s, nm in names["base"].items():
            try:
                base[s] = read_eval(out_root, nm)
            except InputProblem as e:
                problems.append(f"기준 {SUITE_LABEL[s]}: {e}{next_cmd(ST_BASE[s])}")
        cands: dict[str, dict[str, dict]] = {}
        cmodels: dict[str, dict] = {}
        for a in arms:
            an = names["arms"][a]
            try:
                cmodels[a] = read_model(out_root, "sft", an["final"], "approved")
            except InputProblem as e:
                problems.append(
                    f"갈래 {a}: {e}{next_cmd(str(arm_stages(a)['sft']), a)}"
                    f"(이 갈래의 평가 산출 {len(an['evals'])} 개 확인은 모델 승인 뒤)"
                )
                continue
            cands[a] = {}
            for s, nm in an["evals"].items():
                try:
                    cands[a][s] = read_eval(out_root, nm)
                except InputProblem as e:
                    problems.append(f"갈래 {a} {SUITE_LABEL[s]}: {e}{next_cmd(*eval_step(a, s))}")
        # 계보 · evcond-1(짝: 같은 묶음끼리 — 후보 505 ↔ 기준 505 · 299 ↔ 299 · 감시 묶음별)
        for s, ev in base.items():
            if ev["bundle"].get("model_content_id") != bmodel["content_id"]:
                problems.append(
                    f"기준 {SUITE_LABEL[s]}: 묶음의 모델 {ev['bundle'].get('model_content_id')} ≠ {bm['name']}@{bm['alias']} {bmodel['content_id']}"
                    + next_cmd(ST_BASE[s])
                )
        for a, evs in cands.items():
            for s, ev in evs.items():
                mc = ev["bundle"].get("model_content_id")
                if mc != cmodels[a]["content_id"]:
                    problems.append(
                        f"갈래 {a} {SUITE_LABEL[s]}: 묶음의 모델 {mc} ≠ 지시학습 끝 {cmodels[a]['name']}@approved {cmodels[a]['content_id']}"
                        + next_cmd(*eval_step(a, s))
                    )
                if mc == bmodel["content_id"]:
                    problems.append(
                        f"갈래 {a} {SUITE_LABEL[s]}: 후보 모델이 기준 모델과 같음{status_cmd(eval_step(a, s)[0])}"
                    )
                if s in base:
                    try:
                        for x in evcond_mismatch(ev, cmodels[a], base[s], bmodel):
                            problems.append(
                                f"갈래 {a} {SUITE_LABEL[s]}: 조건 불일치 — {x}"
                                f"(기준을 같은 조건으로{next_cmd(ST_BASE[s])})"
                            )
                    except InputProblem as e:
                        problems.append(
                            f"갈래 {a} {SUITE_LABEL[s]}: {e}{status_cmd(eval_step(a, s)[0])}"
                        )
    except InputProblem as e:
        problems.insert(0, f"{e}{hint}")
    if problems:
        echo(
            f"\n판정 못 함(입력 모자람 · 조건 불일치 · 사전 등록 밖 최종 기출 505 문항) — {len(problems)} 건:"
        )
        for x in problems:
            echo(f"  - {x}")
        echo(
            "→ 끝 코드 3 — 판정 못 함. 다음 행동: 줄 끝의 명령으로 모자란 산출을 마저 내고 승인하거나, 조건이 다르면 기준 run 을 같은 조건으로 "
            "다시 돌린 뒤(docs/tools/sft.md §42.17) 이 스크립트를 다시 돌립니다."
        )
        if json_out:
            json_out.write_text(
                json.dumps(
                    {
                        "rule": RULE_ID,
                        "decision": DECISION,
                        "status": "refused",
                        "problems": problems,
                    },
                    ensure_ascii=False,
                    indent=1,
                ),
                encoding="utf-8",
            )
        return 3

    res = {a: judge_arm(cands[a], base, succ) for a in arms}
    # 〔D2-0867〕 1바퀴 끝 대 final — 보고만(판정 res·끝 코드를 바꾸지 않음 · 어떤 실패도 그 행에만)
    try:
        pnames = point_names(rec, arms)
    except Exception as e:  # noqa: BLE001 — 보고 행은 판정을 막지 않음
        pnames = {a: {"error": f"레시피에서 저장점 이름을 읽지 못함 — {e}"} for a in arms}
    prow: dict[str, dict] = {}
    for a in arms:
        try:
            prow[a] = point_row(
                out_root, pnames.get(a), base, bmodel, cands[a], str(arm_stages(a)["sft"])
            )
        except Exception as e:  # noqa: BLE001
            prow[a] = {"status": "mismatch", "why": [f"읽지 못함 — {type(e).__name__}: {e}"]}
    hdr = (
        ["갈래", "최종 기출 505", "개발 기출 299", "감시 넷 평균"]
        + [WATCH_LABEL[w] for w in WATCH]
        + ["추출 실패(505)", "상한 도달(505)"]
    )
    echo("\n" + " | ".join(hdr))
    echo(
        " | ".join(
            [
                f"기준({base_arm})",
                pct(base[POOL]["accuracy"]),
                pct(base[TUNE]["accuracy"]),
                pct(res[arms[0]]["watch_base_avg"]),
            ]
            + [pct(base[w]["accuracy"]) for w in WATCH]
            + [
                pct(base[POOL]["overall"].get("extract_fail_rate")),
                pct(base[POOL]["overall"].get("truncated_rate")),
            ]
        )
    )
    for a in arms:
        c, r = cands[a], res[a]
        has_pool = POOL in c  # 없음 = 505 사전 등록 밖 갈래(§42.26) — 505 열 「—」
        echo(
            " | ".join(
                [
                    a + ("(잠정 — 299 대용)" if r["provisional"] else ""),
                    f"{pct(c[POOL]['accuracy'])}({rel_s(r['rel_change'][POOL])})"
                    if has_pool
                    else "—",
                    f"{pct(r['tune'])}({rel_s(r['rel_change'][TUNE])})",
                    f"{pct(r['watch_avg'])}",
                ]
                + [f"{pct(c[w]['accuracy'])}({pp(r['pp_change'][w])})" for w in WATCH]
                + (
                    [
                        pct(c[POOL]["overall"].get("extract_fail_rate")),
                        pct(c[POOL]["overall"].get("truncated_rate")),
                    ]
                    if has_pool
                    else ["—", "—"]
                )
            )
        )
    echo(f"— 1바퀴 끝(보고만 — 판정·끝 코드와 무관): {POINT_NOTE}")
    for a in arms:
        pr = prow[a]
        if pr["status"] == "missing":
            echo(f"{a} 1바퀴 끝 — 아직 없음({pr['why']}){status_cmd(arm_stages(a)['point'])}")
            continue
        if pr["status"] == "mismatch":
            echo(f"{a} 1바퀴 끝 — 조건 어긋남 — " + " · ".join(pr["why"]))
            continue
        by = pr["by_suite"]
        echo(
            " | ".join(
                [
                    f"{a} 1바퀴 끝",
                    "—(재지 않음)",
                    f"{pct(pr['tune'])}({rel_s(by[TUNE]['rel_vs_base'])})",
                    f"{pct(pr['watch_avg'])}",
                ]
                + [f"{pct(by[w]['accuracy'])}({pp(by[w]['pp_vs_base'])})" for w in WATCH]
                + ["—", "—"]
            )
        )
        echo(
            f"{a} 1바퀴 끝 − final: 299 {pp(by[TUNE]['minus_final_pp'])} · 감시 넷 평균 {pp(pr['watch_avg_minus_final_pp'])} · "
            + " · ".join(f"{WATCH_LABEL[w]} {pp(by[w]['minus_final_pp'])}" for w in WATCH)
            + f" · A0m 대비 299 {pp(by[TUNE]['pp_vs_base'])}·감시 평균 {pp(pr['watch_avg_pp_vs_base'])}({rel_s(pr['watch_avg_rel_vs_base'])})"
            + " · 추출 실패/상한 도달 "
            + " · ".join(
                f"{SUITE_LABEL[s]} {pct(by[s]['extract_fail_rate'])}/{pct(by[s]['truncated_rate'])}"
                for s in (TUNE, *WATCH)
            )
        )
    echo(
        "범례 — 괄호: 최종 기출 505·개발 기출 299 = 기준 대비 상대 변화(%) · 감시 묶음 = 기준 대비 차이(%p, 퍼센트포인트)"
        "(성공 규칙도 기출은 상대 상승, 일반은 감시 넷 평균의 상대 낙폭 — docs/tools/sft.md §42.11)"
    )
    g, d = succ["exam_rel_gain_min"], succ["general_rel_drop_max"]
    exam_thr = " · ".join(
        f"기출 {SUITE_LABEL[s].split()[-1]}{'(잠정 대용)' if s == TUNE else ''} ≥ {pct(base[s]['accuracy'])} × (1 + {g}) = {pct(base[s]['accuracy'] * (1 + g))}"
        for s in (POOL, TUNE)
        if any(res[a]["exam_suite"] == s for a in arms)
    )
    echo(
        f"\n문턱(설정 experiments.gemma_repro.success): {exam_thr} · "
        f"감시 넷 평균 ≥ {pct(res[arms[0]]['watch_base_avg'])} × (1 − {d}) = {pct(res[arms[0]]['watch_threshold'])}"
    )
    lines = []
    for a in arms:
        r = res[a]
        verdict = "성공" if r["success"] else "실패"
        why = f"기출 {'통과' if r['exam_pass'] else '미달'} · 일반 {'통과' if r['watch_pass'] else '미달'}"
        notes = []
        if r["boundary"]["exam"] or r["boundary"]["watch"]:
            which = " · ".join(
                k
                for k, v in (("기출", r["boundary"]["exam"]), ("일반", r["boundary"]["watch"]))
                if v
            )
            notes.append(
                f"경계({which}) — 시드 하나로는 판정이 흔들릴 수 있음(둘째 시드는 사람이 정함)"
            )
        if r["direction"]:
            notes.append(r["direction"])
        if r["provisional"]:
            notes.insert(0, PROVISIONAL_NOTE)
        echo(f"판정 {a}: {verdict}({why})" + (" · " + " · ".join(notes) if notes else ""))
        exam_s = (
            f"299(대용) {pct(r['exam'])}·문턱 {pct(r['exam_threshold'])} · 505 —"
            if r["provisional"]
            else f"505 {pct(r['exam'])}·문턱 {pct(r['exam_threshold'])}"
        )
        # 잠정 갈래는 앞의 기출 칸이 곧 299
        tune_s = "" if r["provisional"] else f" · 299 {pct(r['tune'])}"
        lines.append(
            f"{a} {verdict}({exam_s} · 감시 평균 {pct(r['watch_avg'])}·문턱 {pct(r['watch_threshold'])}{tune_s}"
            + (f" · {'·'.join(notes)}" if notes else "")
            + ")"
        )
    diffs = {}
    if "b0" in res and "loracpt" in res:
        diffs = {
            s: cands["loracpt"][s]["accuracy"] - cands["b0"][s]["accuracy"]
            for s in (POOL, TUNE, *WATCH)
        }
        echo(
            "갈래 사이 loracpt − b0(사전학습 효과 — 보고만): "
            + " · ".join(f"{SUITE_LABEL[s]} {pp(v)}" for s, v in diffs.items())
        )

    def ci_s(e: dict) -> str:
        return f"[{pct(e['ci'][0])}, {pct(e['ci'][1])}]" if e["ci"] else "[—]"

    for a in arms:
        echo(
            f"{a} 보고: 95% 구간 505 {ci_s(cands[a][POOL]) if POOL in cands[a] else '—'} · 299 {ci_s(cands[a][TUNE])} · 추출 실패/상한 도달(짝마다 후보 대 기준) "
            + " · ".join(
                f"{SUITE_LABEL[s]} {pct(cands[a][s]['overall'].get('extract_fail_rate'))}/{pct(cands[a][s]['overall'].get('truncated_rate'))}"
                f" 대 {pct(base[s]['overall'].get('extract_fail_rate'))}/{pct(base[s]['overall'].get('truncated_rate'))}"
                for s in (POOL, TUNE, *WATCH)
                if s in cands[a]
            )
        )
    pol = sorted(
        {
            f"{a}: 후보 {cands[a][s]['engine_policy']['batch_invariant_policy']} 대 기준 {base[s]['engine_policy']['batch_invariant_policy']}"
            for a in arms
            for s in (POOL, TUNE, *WATCH)
            if s in cands[a]
        }
    )
    echo("엔진 설정 방식(보고 — 대조 밖, 칸 없음 = required · §42.17 정규화): " + " · ".join(pol))
    ledger = (
        f"조율자 기록 — 첫 실험 성공 판정({DECISION} · 같은 셈 대조 {RULE_ID} 통과): "
        + " / ".join(lines)
        + "."
    )
    echo(f"장부 문안: {ledger}")
    echo(
        "(이 스크립트는 장부·설정을 쓰지 않음 — 조율자가 옮김. 둘 다 성공해도 505 로 순위를 매기지 않음 — §42.18 ①)"
    )
    code = 0 if any(r["success"] for r in res.values()) else 2
    only_prov = code == 0 and all(r["provisional"] for r in res.values() if r["success"])
    echo(
        (
            "→ 끝 코드 0 — 성공 갈래 있음(잠정 — 299 대용뿐, 최종 성공 주장에는 505 사전 등록이 따로 필요 — §42.26). "
            "다음 행동: 위 장부 문안을 조율자가 장부에 옮깁니다."
            if only_prov
            else "→ 끝 코드 0 — 성공 갈래 있음. 다음 행동: 위 장부 문안을 조율자가 장부에 옮깁니다."
        )
        if code == 0
        else "→ 끝 코드 2 — 성공 갈래 없음. 다음 행동: 이 표를 사람에게 올립니다(다음 방향은 사람 결정 — docs/tools/sft.md §42.11)."
    )
    if json_out:
        out = {
            "rule": RULE_ID,
            "decision": DECISION,
            "status": "judged",
            "exit_code": code,
            "success_config": succ,
            "baseline": {
                "model": {"name": bmodel["name"], "content_id": bmodel["content_id"]},
                "evals": {
                    s: {
                        "output": f"eval/{e['name']}/{e['id']}",
                        "accuracy": e["accuracy"],
                        "ci": e["ci"],
                        "n": e["n"],
                        "overall": e["overall"],
                        "engine_policy": e["engine_policy"],
                    }
                    for s, e in base.items()
                },
            },
            "arms": {
                a: {
                    "model": {"name": cmodels[a]["name"], "content_id": cmodels[a]["content_id"]},
                    "evals": {
                        s: {
                            "output": f"eval/{e['name']}/{e['id']}",
                            "accuracy": e["accuracy"],
                            "ci": e["ci"],
                            "n": e["n"],
                            "overall": e["overall"],
                            "engine_policy": e["engine_policy"],
                            "by_task": {
                                t: {k: v.get(k) for k in REPORT_RATES}
                                for t, v in e["by_task"].items()
                                if isinstance(v, dict)
                            },
                        }
                        for s, e in cands[a].items()
                    },
                    **res[a],
                    "epoch_point": prow[a],  # 〔D2-0867〕 보고만 — 판정 칸(success 등)과 무관
                }
                for a in arms
            },
            "epoch_point_note": POINT_NOTE,
            "arm_diff_loracpt_minus_b0": diffs or None,
            "ledger_text": ledger,
        }
        json_out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return code


# ---------------------------------------------------------------- 자기 시험(가짜 출력 루트 · 가짜 레시피 — 수치만)
def _cid(tag: str) -> str:
    h = (tag.encode().hex() * 64)[:64]
    return f"merkle:sha256:{h}"


def _fake_recipe(arms=DEFAULT_ARMS, rename: dict | None = None) -> dict:
    rn = rename or {}

    def nm(x: str) -> str:
        return rn.get(x, x)

    st: dict[str, Any] = {
        ST_SFT: {"runs": []},
        ST_POOL: {"runs": []},  # 사전 등록 목록 — 505 갈래가 없어도 단계는 있음(실제 레시피처럼)
        ST_EV: {"runs": []},
        ST_POINT: {"runs": []},
    }
    for a in arms:
        ast = arm_stages(a)  # 〔§42.26〕 갈래마다 단계 이름 — pool 이 None 이면 505 run 없음
        for k in ("sft", "ev", "point"):
            st.setdefault(str(ast[k]), {"runs": []})
        s_sft, s_ev, s_point = str(ast["sft"]), str(ast["ev"]), str(ast["point"])
        final = nm(f"sft-short-{a}-lora-gemma-4-12b")
        ep = f"sft-short-{a}-lora-ep1-gemma-4-12b"
        st[s_sft]["runs"].append(
            {"id": a, "outputs": {"final": final, "trace": final + "-trace", "epoch_point": ep}}
        )
        pn = f"art://sft/{ep}@approved"
        st[s_point]["runs"].append(
            {
                "id": f"{a}_tune",
                "consumes": {"model_native": pn},
                "outputs": {"results": f"ev-ep1-{a}-tune"},
            }
        )
        for w in WATCH:
            st[s_point]["runs"].append(
                {
                    "id": f"{a}_watch_{w}",
                    "consumes": {"model_native": pn},
                    "outputs": {"results": f"ev-ep1-{a}-watch-{w}"},
                }
            )
        mn = f"art://sft/{final}@approved"
        if ast["pool"]:
            st[str(ast["pool"])]["runs"].append(
                {
                    "id": a,
                    "consumes": {"model_native": mn},
                    "outputs": {"results": nm(f"final-pool-{a}-lora-gemma-4-12b")},
                }
            )
        st[s_ev]["runs"].append(
            {
                "id": f"{a}_tune",
                "consumes": {"model_native": mn},
                "outputs": {"results": nm(f"ev-sft-short-{a}-tune")},
            }
        )
        for w in WATCH:
            st[s_ev]["runs"].append(
                {
                    "id": f"{a}_watch_{w}",
                    "consumes": {"model_native": mn},
                    "outputs": {"results": nm(f"ev-sft-short-{a}-watch-{w}")},
                }
            )
    for s, stage in ST_BASE.items():
        st[stage] = {
            "runs": [
                {
                    "id": "m",
                    "each_model": {"list": "x", "use": "baseline"},
                    "consumes": {"model": "art://ckpt/model-ckpt@gate_passed"},
                    "outputs": {"results": f"a0-gen-{s}"},
                }
            ]
        }
    return {"stages": st}


_SUITE_CID = {s: _cid(f"s{k}") for k, s in enumerate((POOL, TUNE, *WATCH))}


def _put_alias(base: Path, cid: str, alias: str) -> Path:
    d = base / cid.split(":")[-1][:12]
    d.mkdir(parents=True, exist_ok=True)
    (base / "_aliases.json").write_text(
        json.dumps({"aliases": [{"alias": alias, "content_id": cid, "revoked": False}]})
    )
    return d


def _put_model(
    out: Path, tool: str, name: str, cid: str, alias: str, bos=(2,), arch="gemma4_unified"
) -> None:
    d = _put_alias(out / tool / name, cid, alias)
    (d / "manifest.json").write_text(json.dumps({"content_id": cid, "name": name}))
    (d / "checkpoint.json").write_text(
        json.dumps(
            {
                "bos": {"prefix_ids": list(bos), "source": "chat_template_head"},
                "declaration": {"arch": arch},
            }
        )
    )


def _eval_docs(suite: str, model_cid: str, acc: float) -> tuple[dict, dict, dict]:
    bundle = {
        "eval_suite_content_id": _SUITE_CID[suite],
        "dropped_items": [],
        "model_content_id": model_cid,
        "render": {
            "id": "render-7",
            "ans_inst_sha256": "a" * 64,
            "chat_template_sha256": "c" * 64,
            "thinking": {"mode": "off", "method": "template_kwarg", "value": "enable_thinking"},
        },
        "extract_ref": "extract-2",
        "harness_version": "eval-3",
        "chance": 0.25,
        "gen_config": {"max_tokens": 2048, "temperature": 0, "seed": 0},
        "seeds": [0],
    }
    measures = {
        "eval.accuracy": acc,
        "eval.accuracy_ci_low": max(0.0, acc - 0.05),
        "eval.accuracy_ci_high": min(1.0, acc + 0.05),
        "eval.n": 100,
        "eval.sample": None,
        "eval.test_knobs": None,
        "eval.fewshot": None,
        "eval.ledger": {"in": 100, "out": 100, "unit": "문항"},
        "eval.determinism": {
            "engine": "vllm",
            "batch": 64,
            "tensor_parallel": 1,
            "prefix_caching": False,
            "batch_invariant": True,
            "turn_end_stop": {"id": 106, "token": "<turn|>"},
        },
        "eval.generation": {
            "overall": {"extract_fail_rate": 0.03, "truncated_rate": 0.01, "n": 100},
            "by_task": {
                "t1": {
                    "extract_fail_rate": 0.03,
                    "truncated_rate": 0.01,
                    "abstain_rate": 0.0,
                    "fallback_rate": 0.0,
                    "multi_rate": 0.0,
                    "n": 100,
                }
            },
        },
    }
    manifest = {
        "producer": {
            "engine_versions": {"torch": "2.13.0", "transformers": "5.19.0", "vllm": "0.28.0"}
        },
        "tokenizer_line": "sha256:" + "b" * 64,
    }
    return bundle, measures, manifest


def _put_eval(
    out: Path,
    name: str,
    suite: str,
    model_cid: str,
    acc: float,
    model_path: str,
    approve: bool = True,
    mutate=None,
) -> None:
    cid = _cid("e" + name)
    base = out / "eval" / name
    d = _put_alias(base, cid, "approved") if approve else base / cid.split(":")[-1][:12]
    d.mkdir(parents=True, exist_ok=True)
    if not approve:
        (base / "_aliases.json").write_text(json.dumps({"aliases": []}))
    bu, me, mf = _eval_docs(suite, model_cid, acc)
    if mutate:
        mutate(bu, me, mf)
    mf = {**mf, "content_id": cid, "name": name}
    (d / "manifest.json").write_text(json.dumps(mf))
    (d / "bundle.json").write_text(json.dumps(bu))
    (d / "measures.json").write_text(json.dumps(me))
    (d / "resolved_config.yaml").write_text(
        "# pmodel resolved_config\n"
        + json.dumps({"command": "evaluate", "params": {"model_native": {"path": model_path}}})
    )


BASE_ACC = {
    POOL: 0.60,
    TUNE: 0.60,
    "kmmlu_redux": 0.60,
    "kmmlu_pro": 0.70,
    "haerae": 0.80,
    "mmlu_pro": 0.70,
}  # 감시 평균 0.70


def _fake_tree(
    root: Path,
    cand_acc: dict[str, dict[str, float]],
    rename: dict | None = None,
    mutate: dict | None = None,
    skip: tuple = (),
    cand_bos: dict | None = None,
    point: dict | None = None,
) -> tuple[Path, Path, Path]:
    out = root / "output"
    rec = _fake_recipe(tuple(cand_acc), rename)
    rp = root / "recipe.yaml"
    rp.write_text(yaml.safe_dump(rec, allow_unicode=True))
    names = recipe_names(rec, list(cand_acc), BASE_ARM)
    bcid = _cid("base-model")
    _put_model(out, "ckpt", f"model-ckpt.{BASE_ARM}", bcid, "gate_passed")
    for s, nm in names["base"].items():
        _put_eval(out, nm, s, bcid, BASE_ACC[s], f"<output>/ckpt/model-ckpt.{BASE_ARM}/x")
    for a, accs in cand_acc.items():
        an = names["arms"][a]
        mcid = _cid("m" + a)
        if ("model", a) not in skip:
            _put_model(out, "sft", an["final"], mcid, "approved", bos=(cand_bos or {}).get(a, (2,)))
        for s, nm in an["evals"].items():
            if (a, s) in skip:
                continue
            _put_eval(
                out,
                nm,
                s,
                mcid,
                accs[s],
                f"<output>/sft/{an['final']}/{mcid.split(':')[-1][:12]}",
                approve=(a, s, "noalias") not in skip,
                mutate=(mutate or {}).get((a, s)),
            )
    # 〔D2-0867〕 1바퀴 끝 저장점과 그 평가(point = {acc: {갈래: {묶음: 정답률}}, mutate: {(갈래, 묶음): fn}}) — 없으면 「아직 없음」
    pts = point_names(rec, list(cand_acc))
    for a, accs in ((point or {}).get("acc") or {}).items():
        pn = pts[a]
        assert pn is not None and "error" not in pn
        pcid = _cid("p" + a)
        _put_model(out, "sft", pn["model"], pcid, "approved")
        for s, nm in pn["evals"].items():
            _put_eval(
                out,
                nm,
                s,
                pcid,
                accs[s],
                f"<output>/sft/{pn['model']}/{pcid.split(':')[-1][:12]}",
                mutate=((point or {}).get("mutate") or {}).get((a, s)),
            )
    cfg = root / "decision.yaml"
    cfg.write_text(
        "experiments:\n  gemma_repro:\n    success:\n      exam_rel_gain_min: 0.10\n      general_rel_drop_max: 0.10\n"
    )
    return out, rp, cfg


def _accs(pool: float, watch_avg_target: float, tune: float = 0.66) -> dict[str, float]:
    sh = watch_avg_target - 0.70
    return {POOL: pool, TUNE: tune, **{w: BASE_ACC[w] + sh for w in WATCH}}


def selftest() -> int:
    thr_exam = 0.60 * 1.10  # 0.66
    thr_w = 0.70 * 0.90  # 0.63
    pass2 = {"b0": _accs(thr_exam, thr_w), "loracpt": _accs(0.70, 0.69)}

    def m_set(path: tuple[str, ...], val):
        def f(bu, me, mf):
            doc = {"bundle": bu, "measures": me, "manifest": mf}[path[0]]
            for k in path[1:-1]:
                doc = doc[k]
            doc[path[-1]] = val

        return f

    def m_del(path: tuple[str, ...]):
        def f(bu, me, mf):
            doc = {"bundle": bu, "measures": me, "manifest": mf}[path[0]]
            for k in path[1:-1]:
                doc = doc[k]
            del doc[path[-1]]

        return f

    def m_policy(policy: str, reason):
        def f(bu, me, mf):
            me["eval.determinism"]["batch_invariant_policy"] = policy
            me["eval.determinism"]["batch_invariant_reason"] = reason

        return f

    cases: list[tuple[str, int, dict]] = [
        ("경계 같음 통과(505 = 문턱 · 감시 평균 = 문턱)", 0, {"acc": pass2}),
        ("505 만 통과 → 실패", 2, {"acc": {"b0": _accs(0.70, 0.62), "loracpt": _accs(0.70, 0.62)}}),
        (
            "감시만 통과 → 실패",
            2,
            {"acc": {"b0": _accs(0.65, 0.69), "loracpt": _accs(0.659, 0.70)}},
        ),
        (
            "묶음 판이 다른 짝 → 3",
            3,
            {
                "acc": pass2,
                "mutate": {("b0", TUNE): m_set(("bundle", "eval_suite_content_id"), _cid("other"))},
            },
        ),
        (
            "evcond-1 채팅 틀 sha → 3",
            3,
            {
                "acc": pass2,
                "mutate": {
                    ("loracpt", POOL): m_set(("bundle", "render", "chat_template_sha256"), "d" * 64)
                },
            },
        ),
        (
            "evcond-1 생성 상한 → 3",
            3,
            {
                "acc": pass2,
                "mutate": {("b0", "haerae"): m_set(("bundle", "gen_config", "max_tokens"), 4096)},
            },
        ),
        (
            "evcond-1 엔진 판 → 3",
            3,
            {
                "acc": pass2,
                "mutate": {
                    ("b0", POOL): m_set(
                        ("manifest", "producer", "engine_versions"),
                        {"torch": "2.13.0", "transformers": "5.19.0", "vllm": "0.29.0"},
                    )
                },
            },
        ),
        ("evcond-1 BOS 접두 → 3", 3, {"acc": pass2, "bos": {"loracpt": (2, 2)}}),
        (
            "evcond-1 끝 id → 3",
            3,
            {
                "acc": pass2,
                "mutate": {
                    ("b0", TUNE): m_set(
                        ("measures", "eval.determinism", "turn_end_stop"),
                        {"id": 1, "token": "<eos>"},
                    )
                },
            },
        ),
        (
            "evcond-1 끝 id 칸 없음(한쪽만) → 3",
            3,
            {
                "acc": pass2,
                "mutate": {("b0", TUNE): m_del(("measures", "eval.determinism", "turn_end_stop"))},
            },
        ),
        (
            # 〔정정 2026-11-30 — D2-0837〕 지금 실제 꼴: 기준 A0m = best_effort·사유 null, 후보 = required(칸 없음) · 적용값 둘 다 true
            "정책 칸만 다른 짝(후보 칸 없음 = required ↔ 기준 best_effort · 적용값 둘 다 true) → 대조 통과",
            0,
            {"acc": pass2, "base_mutate": m_policy("best_effort", None)},
        ),
        (
            "evcond-1 배치 불변 칸 없음(정규화하지 않음) → 3",
            3,
            {
                "acc": pass2,
                "mutate": {
                    ("loracpt", "haerae"): m_del(
                        ("measures", "eval.determinism", "batch_invariant")
                    )
                },
            },
        ),
        (
            "evcond-1 배치 불변 적용값 다름(정책 칸은 같아도) → 3",
            3,
            {
                "acc": pass2,
                "mutate": {
                    ("b0", POOL): m_set(("measures", "eval.determinism", "batch_invariant"), False)
                },
            },
        ),
        (
            "턴 끝 칸이 양쪽 다 없는 짝 → 대조 통과(둘 다 null)",
            0,
            {"acc": pass2, "all_mutate": m_del(("measures", "eval.determinism", "turn_end_stop"))},
        ),
        (
            "필수 칸 없음(장부) → 3",
            3,
            {"acc": pass2, "mutate": {("b0", POOL): m_del(("measures", "eval.ledger"))}},
        ),
        ("감시 하나 없음 → 3", 3, {"acc": pass2, "skip": (("b0", "mmlu_pro"),)}),
        ("승인 별칭 없음 → 3", 3, {"acc": pass2, "skip": (("loracpt", TUNE, "noalias"),)}),
        ("지시학습 끝 승인 없음 → 3", 3, {"acc": pass2, "skip": (("model", "b0"),)}),
        ("사전 등록 밖 final-pool-* → 3", 3, {"acc": pass2, "extra_pool": True}),
        (
            "레시피 run 이름을 바꾸면 따라감",
            0,
            {
                "acc": pass2,
                "rename": {
                    "final-pool-b0-lora-gemma-4-12b": "final-pool-b0-renamed",
                    "ev-sft-short-loracpt-tune": "ev-renamed-tune",
                    "sft-short-b0-lora-gemma-4-12b": "sft-renamed-b0",
                },
            },
        ),
    ]
    WHY = {  # noqa: N806 — 사례 제목 앞부분 → 문제 줄에 있어야 할 칸 이름
        "묶음 판": "평가 묶음 content_id",
        "evcond-1 채팅 틀": "채팅 틀 sha",
        "evcond-1 생성 상한": "생성 상한 토큰",
        "evcond-1 엔진 판": "엔진 판",
        "evcond-1 BOS": "BOS 접두 id",
        "evcond-1 끝 id": "턴 끝 멈춤 id",
        "evcond-1 배치 불변 칸 없음": "batch_invariant",
        "evcond-1 배치 불변 적용값": "배치 불변:",
        "필수 칸 없음": "eval.ledger",
        "감시 하나 없음": "평가 승인 별칭 없음",
        "승인 별칭 없음": "평가 승인 별칭 없음",
        "지시학습 끝 승인 없음": "모델 승인 별칭 없음",
        "사전 등록 밖": "final-pool-cand",
    }
    fails = 0
    for title, want, kw in cases:
        with tempfile.TemporaryDirectory(prefix="judge-") as td:
            root = Path(td)
            out, rp, cfg = _fake_tree(
                root,
                kw["acc"],
                kw.get("rename"),
                kw.get("mutate"),
                kw.get("skip", ()),
                kw.get("bos"),
            )
            for glob, fn in (("a0-gen-*", kw.get("base_mutate")), ("*", kw.get("all_mutate"))):
                if fn is None:
                    continue
                for d in (out / "eval").glob(f"{glob}/*/measures.json"):
                    bu, me, mf = {}, _load_json(d), {}
                    fn(bu, me, mf)
                    d.write_text(json.dumps(me))
            if kw.get("extra_pool"):
                _put_eval(
                    out,
                    "final-pool-cand-lora-gemma-4-12b",
                    POOL,
                    _cid("mb0"),
                    0.7,
                    f"<output>/sft/sft-short-b0-lora-gemma-4-12b/{_cid('mb0').split(':')[-1][:12]}",
                )
            log: list[str] = []
            jo = root / "j.json"
            code = run(out, rp, cfg, list(kw["acc"]), jo, echo=log.append)
            got = _load_json(jo) if jo.is_file() else {}
            ok = code == want and got.get("status") == ("judged" if want in (0, 2) else "refused")
            if want == 0 and title.startswith("경계"):
                ok = (
                    ok
                    and got["arms"]["b0"]["success"]
                    and got["arms"]["b0"]["boundary"]["exam"]
                    and got["arms"]["b0"]["boundary"]["watch"]
                )
                ok = (
                    ok
                    and any("경계" in x for x in log)
                    and any(x.startswith("장부 문안:") for x in log)
                )
            if title.startswith(
                "정책 칸만"
            ):  # 보고 칸에 정규화 값이 실림(후보 required·null · 기준 best_effort·null)
                ok = (
                    ok
                    and got["baseline"]["evals"][POOL]["engine_policy"]
                    == {"batch_invariant_policy": "best_effort", "batch_invariant_reason": None}
                    and got["arms"]["b0"]["evals"][POOL]["engine_policy"]
                    == {"batch_invariant_policy": "required", "batch_invariant_reason": None}
                    and any("엔진 설정 방식(보고" in x for x in log)
                )
            if (
                want == 3
            ):  # 거부가 바꾼 그 칸 때문인지(다른 까닭으로 우연히 3 이 아닌지) — 문제 줄에 그 칸 이름이 있고, 문제는 그 하나뿐
                key = next(v for k, v in WHY.items() if title.startswith(k))
                probs = got.get("problems", [])
                ok = ok and any(key in x for x in probs) and all(key in x for x in probs)
            print(f"[{'통과' if ok else '실패'}] {title}: 끝 코드 {code}(기대 {want})")
            if not ok:
                fails += 1
                print("\n".join(log))
    # 설정 값을 바꾸면 판정이 따라 바뀜(숫자 박힘 없음): 505 = 0.65 는 문턱 0.66 미달 → exam_rel_gain_min 0.05 면 0.63 문턱으로 통과
    n_extra = 0
    with tempfile.TemporaryDirectory(prefix="judge-") as td:
        root = Path(td)
        acc = {"b0": _accs(0.65, 0.69), "loracpt": _accs(0.65, 0.69)}
        out, rp, cfg = _fake_tree(root, acc)
        c1 = run(out, rp, cfg, list(acc), None, echo=lambda *_: None)
        cfg.write_text(
            cfg.read_text().replace("exam_rel_gain_min: 0.10", "exam_rel_gain_min: 0.05")
        )
        c2 = run(out, rp, cfg, list(acc), None, echo=lambda *_: None)
        ok = c1 == 2 and c2 == 0
        print(
            f"[{'통과' if ok else '실패'}] 설정 값을 바꾸면 판정이 따라 바뀜: 0.10 → 끝 코드 {c1}(기대 2) · 0.05 → {c2}(기대 0)"
        )
        fails += 0 if ok else 1
        n_extra += 1
        # 설정 값이 수가 아니면 판정 못 함
        cfg.write_text(
            cfg.read_text().replace("exam_rel_gain_min: 0.05", "exam_rel_gain_min: pending")
        )
        c3 = run(out, rp, cfg, list(acc), None, echo=lambda *_: None)
        ok = c3 == 3
        print(f"[{'통과' if ok else '실패'}] 설정 값이 수가 아님 → 끝 코드 {c3}(기대 3)")
        fails += 0 if ok else 1
        n_extra += 1
    # 〔D2-0867 — §42.11〕 1바퀴 끝 대 final 행(보고만): 있음 / 없음 / 조건 어긋남 → 판정·끝 코드는 행 없는 판정과 같음
    verdict_keys = (
        "success",
        "exam_pass",
        "watch_pass",
        "exam",
        "watch_avg",
        "exam_threshold",
        "watch_threshold",
    )
    pt_acc = {a: {TUNE: 0.64, **{w: BASE_ACC[w] - 0.01 for w in WATCH}} for a in pass2}
    ref_verdict = None
    for title, point, want_status, key in (
        ("1바퀴 끝 행 없음 → 「아직 없음」 · 판정 같음", None, "missing", "아직 없음"),
        ("1바퀴 끝 행 있음 → 값 · 판정 같음", {"acc": pt_acc}, "measured", "1바퀴 끝 − final"),
        (
            "1바퀴 끝 조건 어긋남(저장점 299 채팅 틀 sha) → 그 행만 「조건 어긋남」 · 판정 같음",
            {
                "acc": pt_acc,
                "mutate": {
                    ("b0", TUNE): m_set(("bundle", "render", "chat_template_sha256"), "d" * 64)
                },
            },
            "mismatch",
            "조건 어긋남 — 개발 기출 299 렌더 · 채팅 틀 sha",
        ),
    ):
        with tempfile.TemporaryDirectory(prefix="judge-") as td:
            root = Path(td)
            out, rp, cfg = _fake_tree(root, pass2, point=point)
            log = []
            jo = root / "j.json"
            code = run(out, rp, cfg, list(pass2), jo, echo=log.append)
            got = _load_json(jo)
            v = {a: {k: got["arms"][a][k] for k in verdict_keys} for a in pass2}
            ref_verdict = ref_verdict or v
            st = got["arms"]["b0"]["epoch_point"]
            ok = (
                code == 0
                and got["exit_code"] == 0
                and v == ref_verdict
                and st["status"] == want_status
            )
            ok = ok and any(key in x for x in log) and any(POINT_NOTE in x for x in log)
            if want_status == "measured":
                by = st["by_suite"]
                ok = (
                    ok
                    and abs(st["tune"] - 0.64) < 1e-12
                    and abs(by[TUNE]["minus_final_pp"] - (0.64 - pass2["b0"][TUNE])) < 1e-12
                    and abs(st["watch_avg"] - 0.69) < 1e-12
                    and abs(st["watch_avg_pp_vs_base"] + 0.01) < 1e-12
                )
            if want_status == "mismatch":  # 값을 싣지 않음 · 다른 갈래 행은 값
                ok = (
                    ok
                    and "tune" not in st
                    and got["arms"]["loracpt"]["epoch_point"]["status"] == "measured"
                )
            print(
                f"[{'통과' if ok else '실패'}] {title}: 끝 코드 {code}(기대 0) · 행 {st['status']}"
            )
            if not ok:
                fails += 1
                print("\n".join(log))
            n_extra += 1
    # 〔§42.26 · D2-0907〕 지시 출발 갈래 it(505 사전 등록 밖) — 기출은 299 대용(잠정) · 일반은 그대로
    thr_tune = BASE_ACC[TUNE] * 1.10  # 0.66
    for title, accs, want, mut, key in (
        (
            "갈래 it(505 없음) 299 대용 통과 → 잠정 성공",
            {"it": _accs(0.0, 0.69, tune=0.70)},
            0,
            None,
            None,
        ),
        (
            "음성 대조 — 갈래 it 299 가 문턱 미달(감시는 통과) → 실패",
            {"it": _accs(0.0, 0.69, tune=thr_tune - 0.005)},
            2,
            None,
            None,
        ),
        (
            "음성 대조 — 갈래 it 의 평가 묶음 모델이 지시학습 끝과 다름 → 3",
            {"it": _accs(0.0, 0.69, tune=0.70)},
            3,
            {("it", "haerae"): m_set(("bundle", "model_content_id"), _cid("other-model"))},
            "≠ 지시학습 끝 sft-short-it-lora-gemma-4-12b",
        ),
    ):
        with tempfile.TemporaryDirectory(prefix="judge-") as td:
            root = Path(td)
            out, rp, cfg = _fake_tree(root, accs, mutate=mut)
            log = []
            jo = root / "j.json"
            code = run(out, rp, cfg, list(accs), jo, echo=log.append)
            got = _load_json(jo) if jo.is_file() else {}
            ok = code == want
            # 505 를 찾지 않음: 505 평가가 없어도 입력 모자람이 아니고, 문제 줄·로그에 505 산출 이름이 없음
            ok = ok and not any("final-pool-it" in x for x in log)
            if want in (0, 2):
                r = got.get("arms", {}).get("it", {})
                ok = (
                    ok
                    and got.get("status") == "judged"
                    and r.get("provisional") is True
                    and r.get("exam_suite") == TUNE
                    and r.get("direction") is None
                    and POOL not in r.get("evals", {})
                    and abs(r.get("exam_threshold", -1) - thr_tune) < 1e-12
                    and abs(r.get("exam", -1) - accs["it"][TUNE]) < 1e-12
                    and r.get("exam_pass") is (want == 0)
                    and r.get("watch_pass") is True
                    and r.get("success") is (want == 0)
                    and any(x.startswith("판정 it:") and PROVISIONAL_NOTE in x for x in log)
                    and any(x.startswith("it(잠정 — 299 대용) | — |") for x in log)
                    and PROVISIONAL_NOTE in got.get("ledger_text", "")
                )
            else:
                probs = got.get("problems", [])
                ok = (
                    ok and got.get("status") == "refused" and probs and all(key in x for x in probs)
                )
                ok = ok and all("ev_gemma_sft_it --run it_watch_haerae" in x for x in probs)
            print(f"[{'통과' if ok else '실패'}] {title}: 끝 코드 {code}(기대 {want})")
            if not ok:
                fails += 1
                print("\n".join(log))
            n_extra += 1
    total = len(cases) + n_extra
    print(f"자기 시험: {total - fails}/{total} 통과")
    return 0 if fails == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gemma 첫 실험 성공 판정(D2-0728 ② · sft.md §42.11)")
    ap.add_argument("--output-root", type=Path, default=REPO / "output")
    ap.add_argument("--recipe", type=Path, default=REPO / "recipes/police/recipe.yaml")
    ap.add_argument("--config", type=Path, default=REPO / "recipes/police/config/decision.yaml")
    ap.add_argument(
        "--arms",
        default=",".join(DEFAULT_ARMS),
        help="판정할 갈래(쉼표) — 기본 b0,loracpt(D2-0826 ⑤)",
    )
    ap.add_argument(
        "--base-arm", default=BASE_ARM, help="기준 갈래(each_model 이름 끝) — 기본 gemma-4-12b-it"
    )
    ap.add_argument("--json", type=Path, default=None, help="표·판정·근거를 JSON 으로도 씀")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    if not arms or len(set(arms)) != len(arms):
        print("갈래 목록이 비었거나 겹침 → 끝 코드 3")
        return 3
    return run(
        a.output_root.resolve(), a.recipe.resolve(), a.config.resolve(), arms, a.json, a.base_arm
    )


if __name__ == "__main__":
    sys.exit(main())
