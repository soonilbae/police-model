# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한두 글자 별칭(M·BX·SC·SR) · 점검 번호(①…⑧) 글자
"""출발 전 점검 `preflight`(docs/tools/cpt.md §15.9 — 구현 회차 C4). 산출 = report(cpt_preflight: report.json + plan.json).

본 학습과 **같은 파라미터**(장 수·길이·마스킹·메모리·일정의 앞부분)로 `preflight_check.share × T` 걸음을 실제로 학습하고(가중치는 산출하지 않음),
점검 ①~⑧ 을 재서 「하나라도 어긋나면 출발하지 않는다」 — 실패한 점검이 있으면 산출을 내지 않고 `preflight_check_failed`(human · 2).
「보고」 항목(⑤b 미실행 · ⑥ MFU 보고 문턱 미달 · ⑧ 추천)은 산출을 막지 않는다(사람이 승인 화면에서 봄).

엔진 호출(같은 학습 열·같은 엔진 경로 — 분할이면 분할):
  1 회 — 걸음 1…n(n = ceil(share × T)): 첫 걸음 전 모델 자신의 손실(점검 ①) · 걸음 k(= n − 재개 걸음)에 재개 상태 · 걸음 n 을 작업 자리로 내보냄(⑤a)
  2 회 — 상태 k 에서 k+1…n 다시(결정 조건 켬) → 1 회와 대조(④)
  3 회 — 같은 걸음 결정 조건 끔(⑥ 결정 비용 — 보고)
  4 회 — 같은 걸음 마스킹 끔(⑦ — doc_mask = true 일 때만)
⑧ 은 접두 있는 학습 자료만 init 모델 추론(엔진 prefix_probe). 판정은 `judge` 한 곳 — 사후 검사 `cpt.preflight_recompute` 가 같은 함수로 measure 에서 다시 냄.
⑨(LoRA 만 — cpt.md §15.24 ⑦, 구현 회차 C-lora): 1 회 마지막 걸음 뒤 어댑터를 단 모델의 한 묶음 손실(엔진) 대 내보낸 병합 가중치를 새로 올린 모델의 같은 묶음 손실
(엔진 merged_probe_loss) — 상대 LORA_MERGE_REL_TOL 안. 전체 학습 점검의 checks 에는 ⑨ 열쇠가 없음(판 3 꼴 그대로).
"""

from __future__ import annotations

import json
import math
import random
import shutil
import time
from pathlib import Path
from typing import Any

from . import TOOL, checks, extrap, knobs
from . import binidx as BX
from . import series as SR
from ._vendor import keyindex
from ._vendor import manifest as M
from ._vendor.pmodel_train import resumecheck as RC
from ._vendor.pmodel_train import state as ST
from .runtime import Fail, Finding, iter_jsonl_zst, peak_rss_mb, rights_min, rights_of, write_json

#: 점검 번호(report.json checks · measure cpt.preflight.checks 의 열쇠 — cpt.md §15.13 「①…④, ⑤a, ⑤b, ⑥…⑧」)
CHECK_IDS = ("①", "②", "③", "④", "⑤a", "⑤b", "⑥", "⑦", "⑧")
#: LoRA 점검만 더하는 번호(cpt.md §15.24 ⑦ — 병합 동일성)
LORA_CHECK_IDS = ("⑨",)
#: ⑨ 어댑터 단 모델 대 병합 가중치 모델의 같은 묶음 손실 — 상대 허용(bf16, cpt.md §15.24 ⑦)
LORA_MERGE_REL_TOL = 2e-3
#: ① 첫 걸음 손실 대 모델 자신의 손실 — 상대 허용(bf16, cpt.md §15.6 ②)
FIRST_LOSS_REL_TOL = 2e-3
#: ② 걸음별 학습률 대 §15.4 식 — 상대 허용
LR_REL_TOL = 1e-6
#: ④ 재개 대조 — 〔C-fp — cpt.md §15.54 · 공용 엔진 tr-11 resumecheck〕 판정 겹 = 상태 지문(state-fp-1) + 체제별 손실 겹.
#: 전체 파라미터 + 장 수 ≥ 2 는 이후 걸음 손실 보고만(D2-1162 ①) · 한 장 결정 조건은 비교 걸음 전부 바이트 · 그 밖은 이후 걸음 ≤ 1e-2.
#: 값의 정본은 공용 엔진(cpt ④ · sft ⑤ 한 몸) — 이 이름들은 옛 시험·문서가 읽는 별칭
RESUME_FIRST_STEP_TOL = RC.RESUME_FIRST_STEP_TOL  # (ㄱ) 재개 첫 걸음 손실 — 되살린 상태의 순전파
RESUME_LR_TOL = RC.RESUME_LR_TOL  # (ㄴ) 모든 비교 걸음 학습률(토큰 수는 같음)
RESUME_LATER_TOL = RC.RESUME_LATER_TOL  # (ㄷ) 이후 걸음 손실 — 판정하는 체제에서만
#: ⑥ 장당 최대 메모리 실측 대 사전 검사 식 — 상대 ±30%
MEMORY_REL_TOL = 0.30
#: ③ 앞 창 = 전체 걸음의 이 몫(앞 1% — cpt.md §15.9 ③)
EARLY_WINDOW_SHARE = 0.01
#: ⑧ 표본 — 문서 중간에서 시작하는 시퀀스 최대 수 · 앞 토큰 수 · bootstrap 반복(설계 범위 — §15.5 「앞 32 토큰」)
PREFIX_PROBE_SEQS = 64
PREFIX_PROBE_TOKENS = 32
PREFIX_PROBE_BOOT = 1000
#: report.json · plan.json 칸(types.toml cpt_preflight — preflight.shape)
REPORT_KEYS = ("checks", "measures", "inputs", "params_digest", "equipment")
PLAN_KEYS = (
    "steps_total",
    "step_tokens",
    "tokens_total",
    "phases",
    "warmup_steps",
    "anneal_start_step",
    "eval_points",
    "merge_points",
    "doc_mask",
    "seq_start_bos",
    "blend_adequacy",
    "preflight",
)
#: 재개 간격(resume_every_tokens — 실행 열쇠 밖)에 기대는 계획 칸 — plan.json·measure 가 아니라 logs/plan_device_time.json 에(감사 TT3 ·
#: sft.md §30 원칙 ⓐ: 열쇠 밖 설정이 측정값·산출 바이트를 바꾸지 않음). 디스크 어림(재개 상태 유무)·여유(장비 상태)도 같은 파일
PLAN_LOG_KEYS = ("resume_every_tokens", "device_time")
PLAN_LOG_NAME = "plan_device_time.json"
#: 점검 ⑥ 결정성 비용의 note — 본 run 의 kernel_determinism 에 따라(cpt.md §15.40 ② — 칸 이름 불변, 기본값 문구 바이트 불변)
DET_COST_NOTE = {
    "bitwise": "결정 조건 ①(cuBLAS 작업 공간)은 프로세스 시작 때 정해져 끔 쪽에서도 켜져 있음 — 비용은 ②~④ 몫(보고만, 크면 사람에게 — 계획 초안 §2.3)",
    "tolerance": "본 run = 끔(kernel_determinism: tolerance), 켬 쪽이 비교 run — 결정 조건 ①(cuBLAS 작업 공간)은 프로세스 시작 때 정해져 끔 쪽에서도 켜져 있음 — 비용은 ②~④ 몫(보고만, 크면 사람에게 — 계획 초안 §2.3)",
}
#: blend 점검표에서 옮겨 적는 칸(값 그대로 — 다시 계산하지 않음, §15.9 「학습 계획」)
ADEQUACY_KEYS = (
    "required_tokens",
    "budget_reference",
    "sources",
    "concentration",
    "repeats",
    "forgetting_risk",
)


def _rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-30)


def _median(xs: list[float]) -> float | None:
    s = sorted(xs)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


# ══════════════════════════ ③ 실현 몫 — 학습 자료만으로(GPU 없음) ══════════════════════════


def early_window(
    train_dir: Path,
    *,
    seed: int,
    seq_len: int,
    per_step: int,
    prefix: list[int],
    steps_total: int,
    anneal_start: int,
    tolerance: float,
) -> dict[str, Any]:
    """③ 앞 1% 걸음의 되새김 토큰 몫(cpt.md §15.9 〔PT12〕). 학습 순서(구간 main 의 sha256 순서 열쇠 — binidx 와 같은 함수)대로 문서를 놓고
    앞 창(ceil(0.01 × T) 걸음, main 걸음 안)이 덮는 원 열 토큰 가운데 되새김(docs.jsonl kind = replay) 몫을 main 구간 되새김 몫 r 과 견줌.
    창 가장자리에서 잘린 문서는 창 안 몫. σ̂ = √((1 − r)² Σ_되새김 t_d² + r² Σ_도메인 t_d²) ÷ W_창, 허용 = max(tolerance, 3σ̂)."""
    blend = json.loads((train_dir / "blend.json").read_text(encoding="utf-8"))
    dsets = BX.all_datasets(blend)
    phase_of = {ds["name"]: ds["_phase"] for ds in dsets}
    ds_id = {ds["name"]: i for i, ds in enumerate(dsets)}
    lens = [BX.read_idx_arrays(train_dir / (BX._prefix(ds) + ".idx")).lengths for ds in dsets]
    replay: set[tuple[int, int]] = set()
    # 닫힌 책(cpt.md §15.33)이면 창의 문답 몫을 보고만(판정 밖 — 구간 첫머리일수록 문답이 덜 놓임, mix.md §38.3 ⑩)
    cb = BX.closed_book_rule(blend) is not None
    qa: set[tuple[int, int]] = set()
    no_kind = 0
    for r in iter_jsonl_zst(train_dir / "docs.jsonl.zst"):
        if phase_of.get(r["dataset"]) != "main":
            continue
        if cb and BX.is_qa_row(r):
            qa.add((ds_id[r["dataset"]], int(r["index"])))
        k = r.get("kind")
        if k is None:
            no_kind += 1
        elif k == "replay":
            replay.add((ds_id[r["dataset"]], int(r["index"])))
    window_steps = min(max(1, math.ceil(EARLY_WINDOW_SHARE * steps_total - 1e-9)), anneal_start - 1)
    out: dict[str, Any] = {
        "window_steps": window_steps,
        "docs_without_kind": no_kind,
    }
    if no_kind:
        return {
            **out,
            "ok": False,
            "why": f"main 구간 문서 {no_kind} 개에 kind(domain|replay) 칸이 없음 — 되새김 몫을 셀 수 없음(blend 판 7 이전 산출?)",
        }
    order = BX._phase_docs(train_dir, phase_of, ds_id, seed)["main"]
    ord_lens = [int(lens[i][j]) for _dg, i, j in order]
    if prefix:
        seqs = BX.pack_layout(ord_lens, seq_len, len(prefix))
        cover_end = [take + n for _pos, take, n, _ins in seqs]
        cover = BX.covered(cover_end, window_steps * per_step, seq_len)
    else:
        cover = window_steps * per_step * seq_len
    total_main = sum(ord_lens)
    rep_main = sum(n for (_dg, i, j), n in zip(order, ord_lens, strict=True) if (i, j) in replay)
    r_share = rep_main / total_main if total_main else 0.0
    pos = 0
    rep_in = qa_in = 0
    ss_rep = ss_dom = 0.0
    for (_dg, i, j), n in zip(order, ord_lens, strict=True):
        if pos >= cover:
            break
        t = min(n, cover - pos)
        if (i, j) in qa:
            qa_in += t
        if (i, j) in replay:
            rep_in += t
            ss_rep += t * t
        else:
            ss_dom += t * t
        pos += t
    w = pos
    share = rep_in / w if w else 0.0
    sigma = math.sqrt((1 - r_share) ** 2 * ss_rep + r_share**2 * ss_dom) / w if w else 0.0
    bound = max(tolerance, 3 * sigma)
    diff = share - r_share
    return {
        **out,
        "window_tokens": w,
        "replay_share": share,
        "phase_share": r_share,
        "diff": diff,
        "sigma_hat": sigma,
        "tolerance": tolerance,
        "bound": bound,
        "ok": abs(diff) <= bound + 1e-15,
        # 닫힌 책만 — 창이 덮은 원 열 토큰 가운데 문답 문서 토큰 몫(보고만, 문턱 없음). 옛 규칙은 칸 없음
        **({"qa_share": qa_in / w if w else 0.0} if cb else {}),
    }


def blend_recount(train_dir: Path, measures: dict[str, Any]) -> dict[str, Any]:
    """③ 「나머지는 같은 값」 — 학습 자료(docs.jsonl.zst)에서 다시 센 실현 몫·토큰이 blend 보고(mix.shares·mix.adequacy)와 같은지.
    칸: required_tokens{total, domain_text, domain_qa, replay, by_phase} · shares.replay·shares.anneal_tokens 의 realized · repeats.groups[g].occurrences_max."""
    ad = measures.get("mix.adequacy")
    sh = measures.get("mix.shares") or {}
    if not isinstance(ad, dict):
        return {
            "ok": False,
            "why": "학습 자료 manifest 의 measures 에 blend 점검표 mix.adequacy 가 없음 — blend(mix 판 8) 산출만 받음",
        }
    req = {"total": 0, "domain_text": 0, "domain_qa": 0, "replay": 0, "main": 0, "anneal": 0}
    occ: dict[str, int] = {}
    grp: dict[str, str] = {}
    for r in iter_jsonl_zst(train_dir / "docs.jsonl.zst"):
        t, q = int(r["tokens"]), int(r.get("qa_tokens") or 0)
        req["total"] += t
        req[r["phase"]] = req.get(r["phase"], 0) + t
        if r.get("kind") == "domain":
            req["domain_text"] += t - q
            req["domain_qa"] += q
            # 닫힌 책 문답 문서(mix.md §38.2 — 그 등장의 문답 쪽)는 원문 등장이 아님 — 같은 doc_id 라도 반복 수에 넣지 않음(구현 회차 C-cb)
            if not BX.is_qa_row(r):
                occ[r["doc_id"]] = occ.get(r["doc_id"], 0) + 1
                grp[r["doc_id"]] = r.get("group")
        else:
            req["replay"] += t
    rows: dict[str, dict[str, Any]] = {}

    def put(name: str, blend_v: Any, mine: Any, *, rel: bool = False) -> None:
        if rel:
            ok = (
                isinstance(blend_v, (int, float))
                and mine is not None
                and abs(blend_v - mine) <= 1e-12
            )
        else:
            ok = blend_v == mine
        rows[name] = {"blend": blend_v, "recount": mine, "ok": bool(ok)}

    rt = ad.get("required_tokens") or {}
    for k in ("total", "domain_text", "domain_qa", "replay"):
        put(f"required_tokens.{k}", rt.get(k), req[k])
    for ph in BX.PHASE_ORDER:
        put(f"required_tokens.by_phase.{ph}", (rt.get("by_phase") or {}).get(ph), req.get(ph, 0))
    tot = req["total"]
    put(
        "shares.replay.realized",
        (sh.get("replay") or {}).get("realized"),
        req["replay"] / tot if tot else None,
        rel=True,
    )
    put(
        "shares.anneal_tokens.realized",
        (sh.get("anneal_tokens") or {}).get("realized"),
        req.get("anneal", 0) / tot if tot else None,
        rel=True,
    )
    gmax: dict[str, int] = {}
    for d, n in occ.items():
        g = str(grp[d])
        gmax[g] = max(gmax.get(g, 0), n)
    want_g = ((ad.get("repeats") or {}).get("groups")) or {}
    for g in sorted(set(gmax) | set(want_g)):
        put(
            f"repeats.groups.{g}.occurrences_max",
            (want_g.get(g) or {}).get("occurrences_max"),
            gmax.get(g),
        )
    return {"ok": all(v["ok"] for v in rows.values()), "fields": rows}


# ══════════════════════════ 판정 — 한 곳(run 과 사후 검사가 같이 씀) ══════════════════════════


def judge(
    m: dict[str, Any], *, state_fp_doc: dict[str, Any] | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    """측정값 m(measure cpt.preflight 의 점검별 칸) → (점검 번호 → pass | fail | report, 점검 번호 → 실패·보고 까닭). §15.9 표의 통과 조건 그대로."""
    res: dict[str, str] = {}
    why: dict[str, str] = {}
    c1 = m.get("①") or {}
    if c1.get("rel_diff") is not None and c1["rel_diff"] <= c1.get("tolerance", FIRST_LOSS_REL_TOL):
        res["①"] = "pass"
    else:
        res["①"] = "fail"
        why["①"] = (
            f"첫 걸음 손실 {c1.get('loss_first')} 이 학습 전 모델 자신의 손실 {c1.get('ref_loss')} 과 상대 {c1.get('rel_diff')} 만큼 다름"
            f"(허용 {c1.get('tolerance', FIRST_LOSS_REL_TOL)}) — 손실 경로(융합 손실·소프트캡·BOS·래퍼)가 모델 정의와 다름"
        )
    c2 = m.get("②") or {}
    if c2.get("max_rel_diff") is not None and c2["max_rel_diff"] <= c2.get("tolerance", LR_REL_TOL):
        res["②"] = "pass"
    else:
        res["②"] = "fail"
        why["②"] = (
            f"걸음별 학습률이 계약 일정과 다름(최대 상대 차 {c2.get('max_rel_diff')}, 걸음 {c2.get('worst_step')})"
        )
    c3 = m.get("③") or {}
    ew, rc = c3.get("early_window") or {}, c3.get("recount") or {}
    if ew.get("ok") and rc.get("ok"):
        res["③"] = "pass"
    else:
        res["③"] = "fail"
        bad = [k for k, v in (rc.get("fields") or {}).items() if not v.get("ok")]
        why["③"] = "; ".join(
            x
            for x in (
                ew.get("why")
                or (
                    None
                    if ew.get("ok")
                    else f"앞 {ew.get('window_steps')} 걸음 되새김 몫 {ew.get('replay_share')} 과 main 구간 몫 {ew.get('phase_share')} 의 차 {ew.get('diff')} > 허용 {ew.get('bound')}"
                ),
                rc.get("why") or (f"blend 보고와 다른 칸 {bad}" if bad else None),
            )
            if x
        )
    c4 = m.get("④") or {}
    # 〔C-fp〕 지문 칸이 있는 detail 은 공용 재판정(필수 칸 · 16진 원값 · 지문 요약 · 체제) — 없는 옛 산출은 옛 두 겹 재셈(재판정하지 않음)
    redo = (
        RC.resume_recheck(c4, later_report_allowed=True, tol=_tol(), fp_doc=state_fp_doc)
        if "state_fp" in c4
        else _resume_recheck(c4)
    )
    if c4.get("ok") and not redo:
        res["④"] = "pass"
    else:
        res["④"] = "fail"
        why["④"] = "; ".join(
            (c4.get("problems") or ([] if redo else ["저장 → 재개 대조를 하지 못함"]))
            + (
                [f"산출 값으로 다시 낸 재개 판정이 기록과 다름 — 걸린 겹 {redo}"]
                if redo and c4.get("ok")
                else []
            )
        )
    c5 = m.get("⑤a") or {}
    if c5.get("problems") == []:
        res["⑤a"] = "pass"
    else:
        res["⑤a"] = "fail"
        why["⑤a"] = "; ".join(c5.get("problems") or ["내보낸 지점을 검사하지 못함"])
    c5b = m.get("⑤b") or {}
    if (
        c5b.get("status") == "run"
    ):  # probe 를 받은 점검 — 망각 채점 = eval 채점(§15.9 ⑤b, 구현 회차 C5)
        from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

        if FG.check_5b_both_pass(
            c5b
        ):  # 두 겹(cpt.md §15.38) — (ⅰ) eval 동형 채점 · (ⅱ) 학습 경로 채점 건전성(train_path)
            res["⑤b"] = "pass"
        else:
            res["⑤b"] = "fail"
            why["⑤b"] = FG.check_5b_messages(c5b)
    else:
        res["⑤b"] = "report"
        why["⑤b"] = c5b.get("why") or "망각 채점 대조는 학습 run 첫 걸음 전에 함"
    c6 = m.get("⑥") or {}
    mem = c6.get("memory") or {}
    flags = []
    if mem.get("measured"):
        if mem.get("rel_diff") is None or abs(mem["rel_diff"]) > mem.get(
            "tolerance", MEMORY_REL_TOL
        ):
            res["⑥"] = "fail"
            why["⑥"] = (
                f"장당 최대 메모리 실측 {mem.get('measured_gb')} GB 가 사전 검사 식 {mem.get('estimate_gb')} GB 와 상대 {mem.get('rel_diff')} 만큼 다름"
                f"(허용 ±{mem.get('tolerance', MEMORY_REL_TOL)}) — 메모리 식이 이 장비·모델에 맞지 않음"
            )
    else:
        flags.append(f"메모리 실측 없음({mem.get('why') or 'GPU 장치가 아님'}) — 판정하지 않음")
    if "⑥" not in res:
        mfu = c6.get("mfu")
        if mfu is None:
            flags.append("MFU 를 재지 못함")
        elif c6.get("mfu_below_report"):
            flags.append(f"MFU {mfu:.3f} < 보고 문턱 {c6.get('mfu_report_below')} — 원인 확인 필요")
        res["⑥"] = "report" if flags else "pass"
        if flags:
            why["⑥"] = "; ".join(flags)
    c7 = m.get("⑦") or {}
    if not c7.get("doc_mask") or (
        c7.get("loss") is not None and c7["loss"] <= c7.get("threshold", 0.0)
    ):
        res["⑦"] = "pass"
    else:
        res["⑦"] = "fail"
        why["⑦"] = (
            f"문서 경계 마스킹 처리량 손실 {c7.get('loss')} > 문턱 {c7.get('threshold')} — config.local.yaml 에 cpt.training.doc_boundary_mask: false 를 적고 점검을 다시 돌림"
        )
    c8 = m.get("⑧") or {}
    if c8.get("applicable"):
        res["⑧"] = "report"
        why["⑧"] = (
            f"시퀀스 첫 BOS 추천 = {c8.get('recommend')}(접두 있음 − 없음 손실 차 평균 {c8.get('mean_diff')}, 95% 구간 {c8.get('ci')})"
        )
    else:
        res["⑧"] = "pass"
    ids = CHECK_IDS
    if "⑨" in m:  # LoRA 점검(cpt.md §15.24 ⑦) — 병합 동일성
        ids = CHECK_IDS + LORA_CHECK_IDS
        c9 = m.get("⑨") or {}
        if c9.get("rel_diff") is not None and c9["rel_diff"] <= c9.get(
            "tolerance", LORA_MERGE_REL_TOL
        ):
            res["⑨"] = "pass"
        else:
            res["⑨"] = "fail"
            why["⑨"] = (
                f"어댑터를 단 모델의 손실 {c9.get('loss_adapter')} 과 내보낸 병합 가중치 모델의 같은 묶음 손실 {c9.get('loss_merged')} 이 "
                f"상대 {c9.get('rel_diff')} 만큼 다름(허용 {c9.get('tolerance', LORA_MERGE_REL_TOL)}) — 병합 배율 alpha ÷ r 와 대상 층 목록을 확인합니다"
            )
    return {k: res[k] for k in ids}, why


# ══════════════════════════ 실행 ══════════════════════════


def _lr_check(trace: list[dict[str, Any]], sched: Any) -> dict[str, Any]:
    worst, ws = 0.0, None
    for r in trace:
        want = sched.lr(r["step"])
        d = _rel(r["lr"], want) if want else abs(r["lr"])
        if d > worst:
            worst, ws = d, r["step"]
    return {"steps": len(trace), "max_rel_diff": worst, "worst_step": ws, "tolerance": LR_REL_TOL}


def determinism_cost(
    p: Any, r_main: dict[str, Any], r_cmp: dict[str, Any], k: int, n: int
) -> dict[str, Any]:
    """점검 ⑥ 결정 조건의 속도 비용 — 본 run(2 회, 상태 k 에서 이음)·비교 run(3 회, 본 run 의 반대 조건 — checks.determinism_compare) 걸음 시간.
    켬 쪽·끔 쪽은 kernel_determinism 으로 가름(cpt.md §15.40 ② — bitwise 면 본 run 이 켬, tolerance 면 비교 run 이 켬). ratio = 켬 ÷ 끔 뜻 그대로.
    재개 첫 걸음 k+1(적재 몫)을 뺀 k+2…n — 상태 k 에서 이은 run 의 목록은 공용 엔진 tr-5 부터 걸음 k+1 에서 시작(C6 — checks.run_steps)."""
    r_on, r_off = (r_main, r_cmp) if p.kernel_determinism == "bitwise" else (r_cmp, r_main)
    t_det = _median(checks.run_steps(r_on.get("step_seconds"), k + 2, n))
    t_nd = _median(checks.run_steps(r_off.get("step_seconds"), k + 2, n))
    return {
        "timed_steps": list(range(k + 2, n + 1)),  # 재개 첫 걸음(적재 몫이 섞임)은 뺌
        "det_step_seconds": t_det,
        "nondet_step_seconds": t_nd,
        "ratio": (t_det / t_nd) if t_det and t_nd else None,
        "note": DET_COST_NOTE[p.kernel_determinism],
    }


def _resume_check(
    a: list[dict[str, Any]],
    b: list[dict[str, Any]],
    k: int,
    n: int,
    *,
    exact: bool,
    regime: dict[str, Any] | None = None,
    state_fp: dict[str, Any] | None = None,
    restarted_at_step: int | None = None,
    attempt: str | None = None,
) -> dict[str, Any]:
    """점검 ④ 저장 → 재개 대조(cpt.md §15.54 — 공용 엔진 tr-11 `resumecheck.resume_check` 한 몸, sft ⑤ 와 같음). 판정 겹 = 상태 지문
    (state_fp — 저장 직후 대 되살린 직후, 순위마다 바이트) + 체제별 손실 겹(regime — `regime_of`; None 이면 exact 로 bytes · 아니면 이후 걸음 판정).
    state_fp None = 지문을 모으지 못함 → 실패(없음 ≠ 통과). restarted_at_step = 1 회가 부분 산출 상태에서 이어 온 걸음(k 이하면 첫 걸음 비교 값 없음 → 실패)."""
    reg = regime or RC.regime_of(
        exact=exact, training_method="full", num_gpus=1, later_report_allowed=False
    )
    return RC.resume_check(
        a,
        b,
        k,
        n,
        regime=reg,
        state_fp=state_fp,
        restarted_at_step=restarted_at_step,
        tol=_tol(),
        attempt=attempt,
    )


def _tol() -> dict[str, float]:
    """이 모듈의 별칭 문턱(부를 때마다 읽음 — 시험이 규칙을 끈 사본을 만들면 판정에 닿게)."""
    return {
        "first_step": RESUME_FIRST_STEP_TOL,
        "later_steps": RESUME_LATER_TOL,
        "lr": RESUME_LR_TOL,
    }


def attempt_of(argv: list[str]) -> str | None:
    """시도 이름(점검 첫 걸음 대조값의 attempt — cpt.md §15.54 ⑦-1) = --run-dir 의 마지막 이름(spine 은 attempt_NNN). 없으면 None."""
    for i, x in enumerate(argv):
        if x == "--run-dir" and i + 1 < len(argv):
            return Path(argv[i + 1]).name
        if x.startswith("--run-dir="):
            return Path(x.split("=", 1)[1]).name
    return None


def load_state_fp(art: Path) -> dict[str, Any] | None:
    """산출의 state_fp.json(§15.54 ⑦-2 · D2-1166 ②) — 없거나 읽지 못하면 None(재판정이 「fields:state_fp.json」 으로 실패)."""
    f = art / RC.STATE_FP_FILE
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _resume_recheck(c4: dict[str, Any]) -> list[str]:
    """④ detail 의 걸음별 값(per_step)으로 두 겹 판정을 다시 셈 — 걸린 겹 목록(빈 목록 = 통과 또는 다시 셀 재료 없음).
    judge 가 부르므로 사후 검사 cpt.preflight_recompute 도 같은 셈을 함(보고 칸 ok 만 믿지 않음 — 위조·손 편집 대조).
    per_step 이 없는 detail(바이트 대조 · 두 겹 전 옛 산출 — LoRA 승인 점검 둘)은 다시 세지 않음(그 판정은 ok 그대로)."""
    per = c4.get("per_step")
    if c4.get("mode") != "tolerance" or not isinstance(per, dict):
        return []
    rows: dict[int, dict[str, Any]] = {}
    for st, v in per.items():
        try:
            rows[int(st)] = v if isinstance(v, dict) else {}
        except (TypeError, ValueError):
            return ["per_step"]
    want = c4.get("steps_compared")
    steps = [int(s) for s in want] if isinstance(want, list) and want else sorted(rows)
    if not steps:
        return ["first_step"]
    k1 = int(c4["resume_step"]) + 1 if isinstance(c4.get("resume_step"), int) else steps[0]

    def rel_of(v: dict[str, Any]) -> float | None:
        a, b = v.get("loss_run"), v.get("loss_resumed")
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return _rel(float(b), float(a))
        r = v.get("rel")
        return float(r) if isinstance(r, (int, float)) else None

    failed: list[str] = []
    first = rel_of(rows[k1]) if k1 in rows else None
    if first is None or first > RESUME_FIRST_STEP_TOL:
        failed.append("first_step")
    if any(s not in rows or rows[s].get("tokens_same") is not True for s in steps):
        failed.append("tokens")
    lrs = [rows[s].get("lr_rel") for s in steps if s in rows]
    if any(not isinstance(x, (int, float)) or x > RESUME_LR_TOL for x in lrs):
        failed.append("lr")
    later = [rel_of(rows[s]) for s in steps if s in rows and s >= k1 + 1]
    if any(r is None or r > RESUME_LATER_TOL for r in later):
        failed.append("later_steps")
    return failed


def _same_state_noise(
    b: list[dict[str, Any]], c: list[dict[str, Any]], k: int, n: int, *, other: str
) -> dict[str, Any]:
    """점검 ④ 의 잡음 기준(보고만 — 판정에 쓰지 않음): 같은 재개 상태 k 에서 이은 두 run — 2 회(본 run 의 결정 조건)와
    3 회(⑥ 비교 run, 반대 조건) — 의 걸음별 손실 상대 차. 복원은 같고 역전파 수치 경로만 다른 짝이라, ④ 의 이후 걸음 차가
    이 크기 안이면 계산 잡음 몫으로 읽는다(D2-0975 진단 — 전체 파라미터 8장 웜업 앞에서 이 짝이 1.7% 갈림)."""
    rb = {r["step"]: r for r in b}
    rc = {r["step"]: r for r in c}
    per: dict[str, dict[str, Any]] = {}
    for s in range(k + 1, n + 1):
        x, y = rb.get(s), rc.get(s)
        if x is None or y is None:
            per[str(s)] = {"loss_resumed": None, "loss_other": None, "rel": None}
            continue
        per[str(s)] = {
            "loss_resumed": x["loss"],
            "loss_other": y["loss"],
            "rel": _rel(y["loss"], x["loss"]),
        }
    rels = [v["rel"] for v in per.values() if v["rel"] is not None]
    return {
        "pair": f"2 회(본 run 결정 조건) 대 3 회({other}) — 같은 상태 {k} 에서 이은 두 재개",
        "per_step": per,
        "max_rel": max(rels) if rels and len(rels) == len(per) else None,
        "first_step_rel": per[str(k + 1)]["rel"] if str(k + 1) in per else None,
        "judged": False,
    }


#: 점검 실패 때 판정 재료를 남기는 부분 산출 logs/ 의 파일 이름(산출 아님 — 성공하면 부분 산출째 지워짐)
FAILED_DETAIL_NAME = "preflight_failed.json"


def _write_failed_detail(path: Path, doc: dict[str, Any]) -> None:
    """실패 진단 재료 쓰기 — 쓰기 실패가 점검 실패 보고를 가리지 않게 삼킴(NaN 등은 문자로)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
    except (OSError, TypeError, ValueError):
        pass


def _bootstrap_ci(d: list[float], seed: int) -> list[float]:
    rnd = random.Random(seed)
    n = len(d)
    means = sorted(sum(d[rnd.randrange(n)] for _ in range(n)) / n for _ in range(PREFIX_PROBE_BOOT))
    lo = means[int(0.025 * PREFIX_PROBE_BOOT)]
    hi = means[int(0.975 * PREFIX_PROBE_BOOT) - 1]
    return [lo, hi]


def _probe_seqs(tokens_path: Path, doc_starts: Any, n_seq: int, seq_len: int) -> list[list[int]]:
    """⑧ 표본 — 학습 열 앞 n_seq 시퀀스 가운데 머리가 문서 머리가 아닌(문서 중간에서 시작하는) 것, 앞에서부터 PREFIX_PROBE_SEQS 개의 앞 토큰."""
    import array as _arr  # noqa: PLC0415

    heads = set(int(h) for h in doc_starts)
    out: list[list[int]] = []
    with open(tokens_path, "rb") as f:
        for i in range(n_seq):
            if i * seq_len in heads:
                continue
            f.seek(i * seq_len * 4)
            a = _arr.array("i")
            a.frombytes(f.read(PREFIX_PROBE_TOKENS * 4))
            out.append(list(a))
            if len(out) >= PREFIX_PROBE_SEQS:
                break
    return out


def _step_seqs(
    tokens_path: Path, step: int, per_step: int, seq_len: int, k: int
) -> list[list[int]]:
    """걸음 step 의 첫 k 시퀀스(학습 열 파일 — ⑨ 묶음)."""
    import array as _arr  # noqa: PLC0415

    out: list[list[int]] = []
    with open(tokens_path, "rb") as f:
        for i in range(k):
            f.seek(((step - 1) * per_step + i) * seq_len * 4)
            a = _arr.array("i")
            a.frombytes(f.read(seq_len * 4))
            out.append(list(a))
    return out


def _point_dir_problems(
    pt: Path, plan: checks.Plan, init_meta: dict[str, Any], step: int, tok: int
) -> tuple[list[str], list[str]]:
    """⑤a 내보낸 지점의 꼴(checkpoint_series 지점 — checkpoint.files_present·meta_shape) · ④ 뒤 칸(토크나이저·선언 이어받음)."""
    from .ckcheck import checkpoint_problems  # noqa: PLC0415
    from .cli import _ckpt_meta, _copy_tokenizer, _lora_extra  # noqa: PLC0415

    assert plan.params is not None
    pt.mkdir(parents=True, exist_ok=True)
    # 실패 뒤 같은 명령을 다시 돌리면 앞 run 이 복사한 것이 남아 있음
    shutil.rmtree(pt / "tokenizer", ignore_errors=True)
    _copy_tokenizer(plan.init_dir, pt)
    write_json(
        pt / "checkpoint.json",
        _ckpt_meta(plan, init_meta, step, tok, _lora_extra(plan.params, pt)),
    )
    shape = [
        x
        for x in checkpoint_problems(
            pt, manifest_line=plan.init_m.get("tokenizer_line"), native=True
        )
        if x.startswith(("checkpoint.files_present", "checkpoint.meta_shape"))
    ]
    # LoRA 지점(cpt.md §15.24 ⑦ ⑤a) — 병합 가중치 꼴·어댑터 모양·병합 = 기반 + 배율 · B · A
    shape += checks.lora_artifact_problems(pt, plan.params, plan.init_dir)
    inh = checks.inherited_problems(pt, plan.init_dir)
    tok_files = (
        []
        if (pt / "tokenizer").is_dir() and (pt / "tokenizer-audit.json").is_file()
        else ["최종 저장에 토크나이저가 없음"]
    )
    return shape, inh + tok_files


def run_preflight(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    """preflight 명령의 전 경로: 시작 전 검사 → 학습 열 조립 → 엔진 1~4 회 → ③·⑧ → 판정 → 실패면 preflight_check_failed(산출 없음) → report 쓰기 → 사후 검사 → manifest."""
    from .cli import (  # noqa: PLC0415
        DEFAULT_OUTPUTS,
        PARTIAL_DIR,
        _commit,
        _PrecheckFailed,
        _write_common,
    )

    names = {**DEFAULT_OUTPUTS, "report": "cpt-preflight", **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()
    plan = checks.precheck(bundle.get("params") or {}, out, names=names, command="preflight")
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p = plan.params
    assert (
        p is not None
        and p.preflight_check is not None
        and plan.train_dir is not None
        and plan.init_dir is not None
    )
    pc = p.preflight_check
    test_knobs = knobs.measure()
    if test_knobs is None and "report" in plan.hits:
        return {
            "report": plan.hits["report"].relative_to(out).as_posix(),
            "cached": {"report": True},
        }
    from .engines import hf  # noqa: PLC0415

    s = p.schedule
    per_step = s.micro_batch * s.grad_accum
    step_tok = per_step * s.seq_len
    sched, span = plan.schedule, plan.span
    assert sched is not None and span is not None and sched.anneal_start is not None
    n = span.last
    k = n - min(checks.PREFLIGHT_RESUME_STEPS, n - 1)
    partial = out / PARTIAL_DIR / plan.keys["report"].split(":")[-1]
    scratch = partial / "scratch"
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    init_meta = json.loads((plan.init_dir / "checkpoint.json").read_text(encoding="utf-8"))
    # 결정 조건 ②~④ = 파라미터 bitwise ∧ 시험 손잡이 꺼짐(cpt.md §15.40 ①)
    deterministic = checks.kernel_deterministic(p)
    try:
        asm = BX.assemble_phased_file(
            plan.train_dir,
            s.seed,
            s.seq_len,
            per_step,
            prefix=plan.seq_prefix,
            path=scratch / "tokens.i32",
        )
        # 닫힌 책 문답 순서(cpt.md §15.33) — 순서를 정한 즉시 「먼저 나온 문답 0」(엔진 첫 걸음 전), 측정은 이 점검이 쓰는 앞 n 걸음
        cb_measure = checks.closed_book_gate(asm, n, per_step, s.seq_len)
        common = {
            "init_model_dir": plan.init_dir / "model",
            "stream": None,
            "seq_len": s.seq_len,
            "micro_batch": s.micro_batch,
            "grad_accum": s.grad_accum,
            "steps_total": plan.steps_total,
            "steps_run": n,
            "lr_peak": pc.lr_peak,
            "warmup_steps": sched.warmup,
            "seed": s.seed,
            "dtype": s.dtype,
            "num_gpus": p.num_gpus,
            "activation_checkpointing": p.activation_checkpointing,
            "scratch_dir": scratch / "eng",
            "lrs": sched.lrs(n),
            "trace_v3": True,
            "fused_loss": p.fused_loss,
            "tokens_path": str(asm["path"]),
            "out_model_dir": None,
        }
        # LoRA(cpt.md §15.24 — 같은 설정으로 짧게): 엔진 네 회 모두 어댑터 학습, 1 회만 ⑨ (가) 손실을 잼
        lora = (
            {
                "spec": p.lora.model_dump(mode="json"),
                "seed": s.seed,
                "base_ref": p.init.content_id,
                "adapter_out": None,
            }
            if p.lora is not None
            else None
        )
        if lora is not None:
            common["lora"] = lora
        starts = asm["doc_starts"] if p.doc_mask else None
        key = plan.keys["report"]
        # 점검 ⑤b — probe 를 받으면 1 회의 첫 걸음 전(init 가중치)에 채점해 eval 기준 점수와 대조(판정은 judge — 산출 전에, 구현 회차 C5)
        wspec = None
        if p.probe is not None:
            from .cli import watch_spec  # noqa: PLC0415

            wspec = watch_spec(
                plan,
                partial,
                step_tok,
                f"{key}|{p.probe.content_id}",
                points=[],
                enforce_5b=True,  # 어긋나면 1 회 첫 걸음 전에 멈춤(짧은 학습을 버리지 않게)
            )

        def ck(tag: str, first: int, **kw: Any) -> dict[str, Any]:
            return {
                "sig": f"{key}:{tag}:{first}:{n}",
                "first_step": first,
                "last_step": n,
                "step_tokens": step_tok,
                "resume_root": None,
                "resume_every": None,
                "save_last": False,
                "export_root": None,
                "export_steps": [],
                "init_state": None,
                "kill_after_state": None,
                **kw,
            }

        def engine(**kw: Any) -> dict[str, Any]:
            try:
                return hf.train(**{**common, **kw})
            except hf.EngineFailure as e:
                raise Fail(e.kind, e.message, item="preflight") from e
            finally:
                shutil.rmtree(scratch / "eng", ignore_errors=True)

        # 〔C-fp — §15.54 ①〕 상태 지문 자리(재개 상태 뿌리의 형제 logs/) — 1 회(저장 직후)·2 회(되살린 직후)만 켬
        fp_root = partial / "logs" / ST.STATE_FP_DIR
        fp_ck = {"dir": str(fp_root)}
        # 〔§15.54 ⑦-1〕 1 회는 부분 산출에서 잇지 않고 언제나 처음부터 — 같은 열쇠 재시도에서 양쪽이 같은 저장점에서 이어 지문 밖 결함이
        # 함께 들어가는 길을 막음(옛 시도의 재개 상태·내보낸 지점·지문을 지움 — 이 열쇠의 부분 산출 안만)
        for old in (partial / "state", partial / "points", fp_root):
            shutil.rmtree(old, ignore_errors=True)
        # 1 회 — 걸음 1…n(① 기준 손실 · 걸음 k 재개 상태 · 걸음 n 내보냄). 같은 명령을 다시 돌리면 부분 산출의 상태에서 이어 감
        try:
            r1 = engine(
                deterministic=deterministic,
                doc_starts=starts,
                ref_first=True,
                ck=ck(
                    "run",
                    1,
                    resume_root=str(partial / "state"),
                    resume_every=k,
                    export_root=str(partial / "points"),
                    export_steps=[n],
                    kill_after_state=knobs.kill_after_state(),
                    fingerprint=fp_ck,
                ),
                **({"watch": wspec} if wspec is not None else {}),
                **({"lora": {**lora, "merge_probe": True}} if lora is not None else {}),
            )
        except Fail as e:  # 점검 ⑤b 가 어긋나면 엔진이 1 회 첫 걸음 전에 멈춤 — 짧은 학습을 하지 않고 점검 번호로 알림(산출 없음)
            if e.error_type != "preflight_check_failed":
                raise
            raise _PrecheckFailed(
                [
                    Finding(
                        "preflight.⑤b",
                        "preflight_check_failed",
                        f"출발 전 점검 ⑤b 가 통과하지 못했습니다: {e.message.removeprefix('점검 ⑤b: ')}",
                    )
                ]
            ) from e
        state_k = partial / "state" / f"step-{k:09d}"
        # 2 회 — 상태 k 에서 k+1…n(④ — 본 run 의 결정 조건) · 3 회 — 본 run 의 반대 조건(⑥ 비용 — cpt.md §15.40 ②: bitwise 면 끔,
        # tolerance 면 켬 — tolerance 는 여러 장뿐이라 순위 프로세스가 새로 떠 되돌림 불필요) · 4 회 — 마스킹 끔(⑦)
        # 되살린 쪽 지문은 이번 2 회가 쓴 것만(옛 시도가 남긴 파일을 지움 — 저장 쪽은 상태를 쓴 프로세스가 남긴 그대로)
        shutil.rmtree(fp_root / f"step_{k}" / "restored", ignore_errors=True)
        r2 = engine(
            deterministic=deterministic,
            doc_starts=starts,
            ck=ck(
                "resume",
                k + 1,
                init_state=str(state_k),
                fingerprint=fp_ck,
                fp_break=knobs.fp_break(),
            ),
        )
        state_fp = RC.collect_state_fp(fp_root, k, p.num_gpus)
        cmp_det, cmp_undo = checks.determinism_compare(p)
        r3 = engine(
            deterministic=cmp_det,
            undo_determinism=cmp_undo,
            doc_starts=starts,
            ck=ck("nondet", k + 1, init_state=str(state_k)),
        )
        r4 = (
            engine(
                deterministic=deterministic,
                doc_starts=None,
                ck=ck("nomask", k + 1, init_state=str(state_k)),
            )
            if p.doc_mask
            else None
        )
        # ⑧ 시퀀스 첫 BOS — 접두 있는 학습 자료만(§15.5)
        data_prefix = (
            BX.bos_prefix(json.loads((plan.train_dir / "blend.json").read_text(encoding="utf-8")))
            or []
        )
        c8: dict[str, Any] = {"applicable": bool(data_prefix)}
        if data_prefix:
            seqs = _probe_seqs(Path(asm["path"]), asm["doc_starts"], n * per_step, s.seq_len)
            if len(seqs) >= 2:
                pr = hf.prefix_probe(
                    init_model_dir=plan.init_dir / "model",
                    seqs=seqs,
                    prefix=data_prefix,
                    dtype=s.dtype,
                )
                d = [w - o for w, o in zip(pr["with"], pr["without"], strict=True)]
                ci = _bootstrap_ci(d, s.seed)
                c8.update(
                    {
                        "n": len(d),
                        "tokens": PREFIX_PROBE_TOKENS,
                        "mean_diff": sum(d) / len(d),
                        "ci": ci,
                        "recommend": "doc_prefix" if ci[1] < 0 else "none",
                        "rule": "접두 있음 − 없음 손실 차의 묶음(시퀀스) bootstrap 95% 구간이 0 을 덮지 않고 접두 쪽이 낮으면 doc_prefix, 아니면 none(§15.5)",
                    }
                )
            else:
                c8.update(
                    {
                        "n": len(seqs),
                        "recommend": None,
                        "why": "문서 중간에서 시작하는 시퀀스가 2 개 미만 — 잴 수 없음",
                    }
                )
        # ⑤a·④ 뒤 칸 — 내보낸 지점(작업 자리, 산출 아님)
        pt = partial / "points" / str(n * step_tok)
        shape, tail = _point_dir_problems(pt, plan, init_meta, n, n * step_tok)
        # ⑨ (나) — 내보낸 병합 가중치를 새로 올려 (가) 와 같은 묶음(마지막 걸음 첫 시퀀스들)의 손실(LoRA 만)
        c9 = None
        if lora is not None:
            lp = (r1.get("lora") or {}).get("merge_probe") or {}
            k9 = int(lp.get("sequences") or 0)
            seqs = _step_seqs(Path(asm["path"]), n, per_step, s.seq_len, k9)
            lm9 = (
                hf.merged_probe_loss(
                    model_dir=pt / "model",
                    tokens=seqs,
                    dtype=s.dtype,
                    device=r1.get("device") or "cuda",
                )
                if seqs
                else None
            )
            la9 = lp.get("loss")
            c9 = {
                "step": n,
                "sequences": k9,
                "loss_adapter": la9,
                "loss_merged": lm9,
                "rel_diff": _rel(lm9, la9) if la9 is not None and lm9 is not None else None,
                "tolerance": LORA_MERGE_REL_TOL,
                "rule": "마지막 걸음 첫 시퀀스 묶음 — 어댑터를 단 모델(학습 엔진) 대 내보낸 병합 가중치를 새로 올린 모델의 모델 자신의 손실(표지 = 다음 토큰, 마스킹 없음)",
            }
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    # ── 측정 ──
    tr1 = r1["trace"]
    c1 = {
        "loss_first": tr1[0]["loss"] if tr1 and tr1[0]["step"] == 1 else None,
        "ref_loss": r1.get("ref_loss_first"),
        "tolerance": FIRST_LOSS_REL_TOL,
        "loss_path": checks.loss_path_of(p),
    }
    c1["rel_diff"] = (
        _rel(c1["loss_first"], c1["ref_loss"])
        if c1["loss_first"] is not None and c1["ref_loss"] is not None
        else None
    )
    c2 = _lr_check(tr1, sched)
    blend_meas = json.loads((plan.train_dir / M.MEASURES_NAME).read_text(encoding="utf-8"))
    tol = p.early_window_tolerance
    assert tol is not None
    c3 = {
        "early_window": early_window(
            plan.train_dir,
            seed=s.seed,
            seq_len=s.seq_len,
            per_step=per_step,
            prefix=plan.seq_prefix,
            steps_total=plan.steps_total,
            anneal_start=sched.anneal_start,
            tolerance=tol,
        ),
        "recount": blend_recount(plan.train_dir, blend_meas),
    }
    exact4 = p.num_gpus == 1 and deterministic
    c4 = _resume_check(
        tr1,
        r2["trace"],
        k,
        n,
        exact=exact4,
        regime=RC.regime_of(
            exact=exact4,
            training_method="lora" if p.lora is not None else "full",
            num_gpus=p.num_gpus,
            later_report_allowed=True,  # 사전학습 점검 — 전체 파라미터 + 장 수 ≥ 2 는 이후 걸음 보고만(D2-1162 ①)
        ),
        state_fp=state_fp,
        restarted_at_step=(r1.get("checkpointing") or {}).get("restarted_at_step"),
        attempt=attempt_of(argv),
    )
    # 〔§15.54 ⑦-2 · D2-1166 ②〕 지문 내용 문서 — 부분 산출 logs/ 에 작업 사본(실패해도 남음), 성공하면 산출 state_fp.json
    fp_doc = c4.pop("_state_fp_doc")
    (partial / "logs").mkdir(parents=True, exist_ok=True)
    (partial / "logs" / RC.STATE_FP_FILE).write_bytes(RC.state_fp_bytes(fp_doc))
    # 잡음 기준(보고만 — D2-0975): 같은 상태 k 의 두 재개(2 회 · 3 회)
    if c4["mode"] == "tolerance":
        c4["same_state_noise"] = _same_state_noise(
            r2["trace"], r3["trace"], k, n, other="결정 조건 켬" if cmp_det else "결정 조건 끔"
        )
    # 1 회가 부분 산출의 상태에서 이어 왔는지(보고만) — 걸음 k 이후에서 이었으면 ④ 는 같은 상태의 두 재개를 대조한 셈
    c4["run_restarted_at_step"] = (r1.get("checkpointing") or {}).get("restarted_at_step")
    c4["problems"] = list(c4["problems"]) + tail
    c4["ok"] = not c4["problems"]
    c5a = {"point_tokens": n * step_tok, "problems": shape}
    wres = r1.get("watch") or {}
    if p.probe is not None and (wres.get("baseline") or {}).get("check") is not None:
        wb = wres["baseline"]
        c5b = {
            **wb["check"],
            "status": "run",
            # 학습 경로 채점 한 번의 시간(평가 지점마다 드는 시간 — 학습 계획) · (ⅰ) eval 동형 채점 시간(점검에서 한 번)
            "probe_seconds": None if wb.get("cached") else wb.get("seconds"),
            "eval_seconds": None if wb.get("cached") else (wb.get("eval") or {}).get("seconds"),
        }
    else:
        c5b = {
            "status": "not_run",
            "why": "망각 문항(probe) 없는 점검 — 망각 채점 대조(⑤b)는 stable·pretrain 의 0 지점에서 첫 걸음 전에 함",
        }
    step_s = (r1.get("step_seconds") or [])[span.first - 1 : span.last]
    thr = checks.throughput_of(step_s, step_tok)
    n_par = int(init_meta.get("params") or 0)
    peak_tf = p.gpu_peak_tflops
    assert peak_tf is not None
    tps = thr.get("tokens_per_s")
    if plan.lora_params is None:
        flops_tok = 6 * n_par
        rule = "6 × 매개변수 × tok/s ÷ (num_gpus × gpu_peak_tflops × 10¹²) — 분석 §5.4 근사"
    else:  # LoRA 근사(cpt.md §15.24 ⑧ — 동결 가중치의 기울기를 셈하지 않음)
        flops_tok = 4 * n_par + 6 * plan.lora_params
        rule = "LoRA 근사: (4 × 매개변수 + 6 × 어댑터 매개변수) × tok/s ÷ (num_gpus × gpu_peak_tflops × 10¹²) — cpt.md §15.24 ⑧"
    mfu = (flops_tok * tps / (p.num_gpus * peak_tf * 1e12)) if tps and n_par else None
    thr.update(
        {
            "mfu": mfu,
            "mfu_below_report": (mfu < pc.mfu_report_below) if mfu is not None else None,
            "mfu_rule": rule,
            "why_null": None
            if mfu is not None
            else "걸음 시간 또는 매개변수 수가 없어 MFU 를 셈하지 못함",
        }
    )
    dev = r1.get("device") or "cuda"
    est = plan.memory_estimate_gb
    meas_gb = round(float(r1.get("peak_gpu_mb") or 0.0) * 2**20 / 1e9, 3) if dev == "cuda" else None
    mem = {
        "estimate_gb": est,
        "measured_gb": meas_gb,
        "measured": meas_gb is not None,
        "rel_diff": ((meas_gb - est) / est) if (meas_gb is not None and est) else None,
        "tolerance": MEMORY_REL_TOL,
        **(
            {}
            if meas_gb is not None
            else {"why": f"엔진 장치 {dev} — GPU 최대 메모리를 재지 못함(GPU 시험 대기)"}
        ),
    }
    det_cost = determinism_cost(p, r2, r3, k, n)  # 본 run·반대 조건 비교 run(cpt.md §15.40 ②)
    n_points_main, merge_pts, eval_pts = _main_points(p, plan, step_tok)
    disk_need = SR.disk_estimate(
        params=n_par,
        n_points=n_points_main,
        resume=p.resume_every_tokens is not None,
        state_out=False,
        final=True,
        merged=merge_pts is not None,
        lora_params=plan.lora_params,
    )
    try:
        free = shutil.disk_usage(out).free
    except OSError:
        free = None
    c6 = {
        "mfu": mfu,
        "mfu_report_below": pc.mfu_report_below,
        "mfu_below_report": thr["mfu_below_report"],
        "memory": mem,
        "determinism_cost": det_cost,
    }
    disk_log = {
        "main_run_estimate_bytes": disk_need,
        "free_bytes": free,
        "margin": SR.DISK_MARGIN,
        "note": "보고만 — 본 학습 run 의 env.disk_free 가 판정",
    }
    if r4 is not None:
        # 켬 = 본 run(2 회 — 마스킹 켬, 본 run 의 결정 조건) · 끔 = 4 회(같은 결정 조건 — cpt.md §15.40 ②: tolerance 면 ⑥ 의 켬 쪽이 아님)
        t_on = _median(checks.run_steps(r2.get("step_seconds"), k + 2, n))
        t_off = _median(checks.run_steps(r4.get("step_seconds"), k + 2, n))
        loss7 = (1 - t_off / t_on) if t_on and t_off else None
    else:
        t_on = t_off = loss7 = None
    c7 = {
        "doc_mask": p.doc_mask,
        "on_step_seconds": t_on,
        "off_step_seconds": t_off,
        "loss": loss7,
        "threshold": pc.doc_mask_max_throughput_loss,
        "rule": "1 − (켬 tok/s ÷ 끔 tok/s) = 1 − 끔 걸음 시간 ÷ 켬 걸음 시간(같은 걸음 — 상태 k 에서)",
    }
    detail = {"①": c1, "②": c2, "③": c3, "④": c4, "⑤a": c5a, "⑤b": c5b, "⑥": c6, "⑦": c7, "⑧": c8}
    if c9 is not None:
        detail["⑨"] = c9
    verdict, why = judge(detail, state_fp_doc=fp_doc)
    failed = [c for c in verdict if verdict[c] == "fail"]
    if failed:
        # 산출을 내지 않음(실패한 점검이 승인될 길이 없게 — §15.9 오류). 부분 산출은 남김(원인 조사 재료 — 같은 열쇠로 다시 돌리면 비움)
        # 실패해도 판정 재료를 부분 산출 logs/ 에 남김(D2-0975 — 실패 경로는 measures 를 쓰지 않아 걸음별 손실이 사라졌음)
        _write_failed_detail(
            partial / "logs" / FAILED_DETAIL_NAME,
            {
                "checks": verdict,
                "why": why,
                "detail": detail,
                "runs": {
                    "1": {"what": "끊지 않음 1…n", "trace": tr1},
                    "2": {"what": f"상태 {k} 에서 재개(본 run 결정 조건)", "trace": r2["trace"]},
                    "3": {
                        "what": f"상태 {k} 에서 재개({'결정 조건 켬' if cmp_det else '결정 조건 끔'} — ⑥ 비교)",
                        "trace": r3["trace"],
                    },
                    "4": None
                    if r4 is None
                    else {"what": f"상태 {k} 에서 재개(마스킹 끔 — ⑦)", "trace": r4["trace"]},
                },
            },
        )
        raise _PrecheckFailed(
            [
                Finding(
                    f"preflight.{c}",
                    "preflight_check_failed",
                    f"출발 전 점검 {c} 가 통과하지 못했습니다: {why[c]}",
                )
                for c in failed
            ]
        )
    save_s = _median((r1.get("checkpointing") or {}).get("save_seconds") or [])
    exp_s = _median((r1.get("checkpointing") or {}).get("export_seconds") or [])
    plan_doc = _plan_doc(
        p,
        plan,
        step_tok,
        thr,
        save_s,
        exp_s,
        eval_pts,
        merge_pts,
        n_points_main,
        blend_meas,
        n,
        probe_s=c5b.get("probe_seconds"),
        eval_s=c5b.get("eval_seconds"),
    )
    plan_log = {kk: plan_doc.pop(kk) for kk in PLAN_LOG_KEYS}
    pf_measure = {
        "checks": verdict,
        "why": why,
        "early_window": {
            kk: c3["early_window"].get(kk)
            for kk in (
                "window_steps",
                "window_tokens",
                "replay_share",
                "phase_share",
                "diff",
                "sigma_hat",
                "tolerance",
                "bound",
                "qa_share",
            )
            if kk in c3["early_window"] or kk != "qa_share"
        },
        "probe_vs_eval": (
            {
                kk: c5b.get(kk)
                for kk in (
                    # (ⅰ) eval 동형 채점 — 칸 이름 · 뜻 그대로(cpt.md §15.38 ④-4)
                    "agree_share",
                    "avg_diff_pp",
                    "domain_diff_pp",
                    "ties",
                    "lines",
                    "by_part",
                    "pass",
                    "problems",
                    # 〔PT5-impl〕 probe 가 적은 자료형 · probe content_id(학습 run 의 (ⅰ) 건너뜀 대조) · (ⅰ) 이 직접 돌았나 · (ⅱ) 학습 경로
                    "dtype",
                    "probe",
                    "status",
                    "train_path",
                )
            }
            if c5b["status"] == "run"
            else None
        ),
        "probe_vs_eval_why": None if c5b["status"] == "run" else c5b["why"],
        "detail": detail,
        "steps": {"run": n, "resume_from_step": k, "planned": span.planned_last, "share": pc.share},
    }
    # ── 산출 ──
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    seen = checks.covered_trained(asm, n, per_step, s.seq_len, True)
    sample = (
        {"limit": p.limit, "units_in": span.planned_last, "units_taken": n} if span.sample else None
    )
    measures = {name: None for name in checks.MEASURES}
    measures.update(
        {
            "cpt.tokens_seen": tr1[-1]["tokens"],
            "cpt.steps": n,
            "cpt.loss_first": c1["loss_first"],
            "cpt.loss_final": tr1[-1]["loss"],
            "cpt.data_exhausted": False,
            "cpt.tail_tokens_dropped": {ph["name"]: ph["tail"] for ph in asm["phases"]},
            "cpt.memory_estimate_gb": est,
            "cpt.peak_gpu_mb": r1.get("peak_gpu_mb"),
            "cpt.determinism": r1.get("determinism"),
            # 장부: 점검이 학습한 원 열 토큰만 out, 나머지 본 학습 몫은 beyond_budget(출발 점검 몫 밖 — 사유 정의는 LEDGER_REASONS 주석)
            "cpt.ledger": {
                "unit": "토큰",
                "in": asm["tokens_in"],
                "out": seen,
                "dropped": {
                    "beyond_budget": asm["tokens_in"] - asm["tail"] - seen,
                    "tail": asm["tail"],
                },
            },
            "cpt.sample": sample,
            "cpt.test_knobs": test_knobs,
            "cpt.wall_seconds": wall,
            "cpt.peak_rss_mb": rss,
            "cpt.phases": {
                ph["name"]: {
                    "steps": ph["steps"],
                    "tokens": ph["tokens"],
                    "tail_dropped": ph["tokens"] - ph["cover_steps"],
                }
                for ph in asm["phases"]
            },
            "cpt.schedule": sched.measure(n),
            "cpt.throughput": thr,
            "cpt.doc_mask": {
                "enabled": p.doc_mask,
                "selfcheck": r1.get("doc_mask_check"),
                "seq_start_bos": "doc_prefix" if plan.seq_prefix else "none",
            },
            "cpt.loss_path": checks.loss_path_of(p),
            "cpt.disk": plan.disk,
            "cpt.preflight": pf_measure,
            "cpt.plan": plan_doc,
            "cpt.lora": checks.lora_measure(plan, p, n_par),
            "cpt.closed_book_order": cb_measure,
        }
    )
    if sample is not None:
        ins = [(plan.train_m, plan.train_dir), (plan.init_m, plan.init_dir)]
        measures["cpt.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="토큰",
            wall=wall,
            peak=rss,
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=extrap.upstream_ratio(ins),
            own_wall=round(wall * span.planned_last / max(1, n), 3),
        )
    w = M.ArtifactWriter(out, tool=TOOL, name=names["report"])
    report = {
        "checks": {c: v for c, v in verdict.items()},
        "measures": {
            "cpt.preflight": pf_measure,
            "cpt.throughput": thr,
            "cpt.memory_estimate_gb": est,
        },
        "inputs": {"train": p.train.content_id, "init": p.init.content_id},
        "params_digest": SR.resume_digest(checks.params_for_identity(p)),
        "equipment": checks.equipment_of(p),
    }
    write_json(w.path / "report.json", report)
    write_json(w.path / "plan.json", plan_doc)
    (w.path / RC.STATE_FP_FILE).write_bytes(
        RC.state_fp_bytes(fp_doc)
    )  # 〔C-fp〕 report.json 이 이름·sha256 으로 가리킴
    write_json(
        w.path / M.LOGS_DIR / PLAN_LOG_NAME,
        {
            "scope": "실행 열쇠 밖 값(재개 간격 resume_every_tokens)·장비 상태(디스크 여유)에 기대는 계획 칸 — 측정값·plan.json 밖(cpt.md §15.30 ②)",
            **plan_log,
            "disk": disk_log,
        },
    )
    body = checks.resolved_body(p, "report", "preflight")
    ignored = {kk: getattr(p, kk) for kk in checks.CACHE_IGNORE}
    _write_common(w.path, body, measures, bundle, argv, out, ignored, "preflight")
    probs = checks.postcheck(
        w.path,
        "report",
        params=p,
        manifest_line=plan.init_m.get("tokenizer_line"),
        command="preflight",
        train_dir=plan.train_dir,
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    rights = rights_min(rights_of(plan.train_m), rights_of(plan.init_m))
    final = _commit(w, role="report", key=plan.keys["report"], body=body, plan=plan, rights=rights)
    if test_knobs is None:
        keyindex.record(out, plan.keys["report"], final)
    shutil.rmtree(partial, ignore_errors=True)
    return {"report": final.relative_to(out).as_posix(), "cached": {"report": False}}


def _main_points(
    p: Any, plan: checks.Plan, step_tok: int
) -> tuple[int, list[int] | None, dict[str, Any] | None]:
    """본 학습(pretrain 처음부터 끝까지)의 평가 지점·병합 지점 — 이 도구의 같은 함수(series)로. checkpoints 가 없으면 지점 없음."""
    sched = plan.schedule
    assert sched is not None and sched.anneal_start is not None
    span = SR.plan_span(
        "pretrain",
        total=plan.steps_total,
        anneal_start=sched.anneal_start,
        step_tokens=step_tok,
        resumed=False,
        limit=None,
    )
    merge = (
        SR.merge_steps(sched.anneal_start, plan.steps_total, p.merge_k)
        if p.merge == "last_k_average"
        else None
    )
    if p.checkpoints is None:
        return 0, merge, None
    steps = SR.point_steps(
        span,
        p.checkpoints.eval_points_tokens,
        p.checkpoints.eval_every_tokens_after,
        p.merge_k if merge else None,
    )
    return len(steps), merge, {"steps": steps, "tokens_seen": [x * step_tok for x in steps]}


def _plan_doc(
    p: Any,
    plan: checks.Plan,
    step_tok: int,
    thr: dict[str, Any],
    save_s: float | None,
    exp_s: float | None,
    eval_pts: dict[str, Any] | None,
    merge_pts: list[int] | None,
    n_points: int,
    blend_meas: dict[str, Any],
    n_run: int,
    probe_s: float | None = None,
    eval_s: float | None = None,
) -> dict[str, Any]:
    """학습 계획 plan.json(cpt.md §15.9) — 본 학습의 걸음·구간·예열·감쇠 시작·지점·재개 간격과 예상 장비 시간 + blend 점검표 요약(값 그대로)."""
    sched = plan.schedule
    assert sched is not None
    total = plan.steps_total
    tokens = total * step_tok
    tps = thr.get("tokens_per_s")
    med = thr.get("step_seconds_median")
    every = SR.every_steps(p.resume_every_tokens, step_tok)
    n_saves = ((total - 1) // every) if every else 0
    n_exports = n_points + 1 + (1 if merge_pts else 0)
    share = None
    # 망각 문항 채점 = 평가 지점마다 + 기준점 한 번(점검 ⑤b 가 잰 init 채점 시간 — 학습 중 지점도 같은 문항·같은 계산, 구현 회차 C5)
    n_probe = n_points + 1
    if med and save_s is not None and exp_s is not None:
        share = (
            n_saves * save_s
            + n_exports * exp_s
            + (n_probe * probe_s if probe_s is not None else 0.0)
        ) / (total * med)
    secs = (tokens / tps) * (1 + (share or 0.0)) if tps else None
    ad = blend_meas.get("mix.adequacy")
    return {
        "steps_total": total,
        "step_tokens": step_tok,
        "tokens_total": tokens,
        "phases": {
            ph["name"]: {"steps": ph["steps"], "tokens": ph["tokens"]} for ph in plan.phases
        },
        "warmup_steps": sched.warmup,
        "anneal_start_step": sched.anneal_start,
        "eval_points": eval_pts,
        "merge_points": merge_pts,
        "resume_every_tokens": p.resume_every_tokens,
        "doc_mask": p.doc_mask,
        "seq_start_bos": p.seq_start_bos,
        "device_time": {
            "tokens": tokens,
            "tokens_per_s": tps,
            "eval_save_share": share,
            "eval_save_basis": {
                "saves": n_saves,
                "save_seconds": save_s,
                "exports": n_exports,
                "export_seconds": exp_s,
                "probe_points": n_probe,
                "probe_seconds": probe_s,
                "note": "망각 문항 채점 시간 = 점검 ⑤b 의 학습 경로 init 채점 시간 × (평가 지점 + 기준점)"
                if probe_s is not None
                else "망각 문항(probe) 없는 점검이라 채점 시간을 넣지 못함 — 학습 중 평가 지점마다 채점 시간이 더 듦",
                # 점검 ⑤b (ⅰ) eval 동형 채점(cpt.md §15.38 ④-5·6): 이 점검이 probe 로 한 번 잼 → 같은 probe 의 학습 run 은 건너뜀(더하는 시간 0).
                # probe 없는 점검이면 학습 run 이 0 지점에서 함 — 시간을 잴 재료가 없어 null
                "eval_dtype_check": {
                    "preflight_seconds": eval_s,
                    "training_seconds": 0.0 if eval_s is not None else None,
                    "note": "점검이 같은 probe 로 (ⅰ) 을 통과 — 학습 run 은 건너뜀(logs 「점검 <content_id> 에서 함」)"
                    if eval_s is not None
                    else "probe 없는 점검 — 학습 run 이 0 지점 첫 걸음 전에 (ⅰ) 을 함(init 을 eval 자료형으로 따로 올림 — 시간 미측정)",
                },
            },
            "seconds": round(secs, 1) if secs is not None else None,
            "hours": round(secs / 3600, 2) if secs is not None else None,
            "days": round(secs / 86400, 2) if secs is not None else None,
            "rule": "전체 학습 토큰 ÷ 실측 tok/s × (1 + 실측 평가·저장 몫) — tok/s 는 학습 경로 걸음 시간 중앙값(cpt.md §15.9)",
        },
        "blend_adequacy": {kk: ad.get(kk) for kk in ADEQUACY_KEYS}
        if isinstance(ad, dict)
        else None,
        "preflight": {"steps": n_run, "share": p.preflight_check.share},
    }


# ══════════════════════════ 사후 검사 ══════════════════════════


def shape_problems(art: Path) -> list[str]:
    """preflight.shape(types.toml cpt_preflight) — 두 파일만(공통 파일 밖), report.json·plan.json 키, inputs 두 값이 content_id 꼴, checks 값 ∈ {pass, report}."""
    import re  # noqa: PLC0415

    probs = []
    common = {M.MANIFEST_NAME, M.MEASURES_NAME, M.RESOLVED_CONFIG_NAME, M.LOGS_DIR}
    extra = sorted(
        x.name
        for x in art.iterdir()
        if x.name not in common | {"report.json", "plan.json", RC.STATE_FP_FILE}
    )
    if extra:
        probs.append(f"preflight.shape: 파일 목록 밖 {extra}")
    try:
        rep = json.loads((art / "report.json").read_text(encoding="utf-8"))
        pl = json.loads((art / "plan.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"preflight.shape: report.json·plan.json 을 읽지 못함 — {e}"]
    if not isinstance(rep, dict) or sorted(rep) != sorted(REPORT_KEYS):
        probs.append(
            f"preflight.shape: report.json 키 {sorted(rep) if isinstance(rep, dict) else rep!r} ≠ {sorted(REPORT_KEYS)}"
        )
        return probs
    probs += state_fp_presence(art, rep, "cpt.preflight", "④")
    cid = re.compile(r"^merkle:sha256:[0-9a-f]{64}$")
    ins = rep.get("inputs") or {}
    if sorted(ins) != ["init", "train"] or not all(
        isinstance(v, str) and cid.match(v) for v in ins.values()
    ):
        probs.append(f"preflight.shape: inputs {ins!r} 가 {{train, init}} content_id 꼴이 아님")
    chk = rep.get("checks") or {}
    bad = {k: v for k, v in chk.items() if v not in ("pass", "report")}
    lora_eq = (rep.get("equipment") or {}).get("training_method") == "lora"
    ids = CHECK_IDS + LORA_CHECK_IDS if lora_eq else CHECK_IDS
    if bad or sorted(chk) != sorted(ids):
        probs.append(
            f"preflight.shape: checks 열쇠·값이 계약과 다름(값은 pass | report — fail 은 산출이 없음): {chk!r}"
        )
    if not isinstance(pl, dict) or sorted(pl) != sorted(PLAN_KEYS):
        probs.append(
            f"preflight.shape: plan.json 키 {sorted(pl) if isinstance(pl, dict) else pl!r} ≠ {sorted(PLAN_KEYS)}"
        )
    return probs


def state_fp_presence(art: Path, rep: dict[str, Any], measure: str, cid: str) -> list[str]:
    """state-fp-1 산출 가름(§15.54 ⑦-2 · D2-1166 ②): 재개 detail 에 state_fp 참조가 있으면 state_fp.json 필수 · 참조가 없는 옛 산출
    (C-fp 전 — 옛 두 겹 재셈으로 읽음)에는 그 파일이 있으면 안 됨."""
    d = (((rep.get("measures") or {}).get(measure) or {}).get("detail") or {}).get(cid) or {}
    new = isinstance(d, dict) and isinstance(d.get("state_fp"), dict)
    have = (art / RC.STATE_FP_FILE).is_file()
    if new and not have:
        return [
            f"preflight.shape: state-fp-1 산출({cid} detail 에 state_fp 참조)인데 {RC.STATE_FP_FILE} 이 없음"
        ]
    if have and not new:
        return [
            f"preflight.shape: {RC.STATE_FP_FILE} 이 있는데 {cid} detail 에 state_fp 참조가 없음"
        ]
    return []


def recompute_problems(art: Path, p: Any) -> list[str]:
    """cpt.preflight_recompute(cpt.md §15.13) — measure cpt.preflight 의 점검별 측정값에서 판정을 judge 로 다시 내 report.json·measure 의 checks 와 같은지,
    fail 이 없는지, inputs·equipment·params_digest 가 파라미터에서 다시 센 값과 같은지."""
    try:
        rep = json.loads((art / "report.json").read_text(encoding="utf-8"))
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"cpt.preflight_recompute: 읽지 못함 — {e}"]
    pf = meas.get("cpt.preflight") or {}
    detail = pf.get("detail")
    if not isinstance(detail, dict):
        return ["cpt.preflight_recompute: measure cpt.preflight.detail 이 없음"]
    verdict, _why = judge(detail, state_fp_doc=load_state_fp(art))
    probs = []
    if verdict != pf.get("checks") or verdict != rep.get("checks"):
        probs.append(
            f"cpt.preflight_recompute: 다시 낸 판정 {verdict} ≠ measure {pf.get('checks')} · report.json {rep.get('checks')}"
        )
    if "fail" in verdict.values():
        probs.append(
            f"cpt.preflight_recompute: 실패한 점검이 있는데 산출이 생김 {[k for k, v in verdict.items() if v == 'fail']}"
        )
    want = {
        "inputs": {"train": p.train.content_id, "init": p.init.content_id},
        "equipment": checks.equipment_of(p),
        "params_digest": SR.resume_digest(checks.params_for_identity(p)),
    }
    for kk, v in want.items():
        if rep.get(kk) != v:
            probs.append(
                f"cpt.preflight_recompute: report.json {kk} {rep.get(kk)!r} ≠ 다시 센 {v!r}"
            )
    pl = (
        json.loads((art / "plan.json").read_text(encoding="utf-8"))
        if (art / "plan.json").is_file()
        else {}
    )
    if pl != meas.get("cpt.plan"):
        probs.append("cpt.preflight_recompute: plan.json ≠ measure cpt.plan")
    return probs
