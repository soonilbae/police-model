# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, RUF001, SIM102 — 모듈 한두 글자 별칭 · 계약 기호 T(전체 걸음) · 점검 번호(①…⑨) 글자 · 판정 갈래를 계약 표 순서대로
"""출발 전 점검 `preflight`(docs/tools/sft.md §11 — 구현 회차 S2). 산출 = report(sft_preflight: report.json + plan.json).

본 학습과 **같은 파라미터**로 PREFLIGHT_STEPS_V1 = max(20, ⌈T ÷ 50⌉) 걸음을 실제로 학습하고(가중치는 산출하지 않음) 점검 ①~⑨ 를 잰다.
하나라도 실패하면 산출 없이 `preflight_check_failed`(human · 2). 「보고」 항목(③ 분포 격차 · ⑦ 메모리 실측 없음 · ⑨ 망각 문항 없음)은 산출을 막지 않는다.

엔진 호출(같은 학습 열·같은 엔진 경로 — 분할이면 분할):
  1 회 — 첫 걸음 전 init 가중치로 ② 걸음 1 기록의 모델 자신의 손실 · ③ 분포 격차 표본 손실 · ⑨ 망각 문항 채점(받으면) → 걸음 1…n 학습 ·
         걸음 k 에 재개 상태 · 걸음 n 가중치를 작업 자리로 내보냄(⑥). 학습 전 자기 점검(기록 경계 — ④)은 엔진이 언제나 함.
  2 회 — 상태 k 에서 k+1…n 다시 → 1 회와 대조(⑤ — 한 장 바이트 같음 · 여러 장 손실 허용오차).
  ⑧(LoRA 만 — 구현 회차 S3): 1 회 마지막 걸음 뒤 어댑터를 단 모델의 걸음 n 기록 손실(엔진) 대 내보낸 병합 가중치를 새로 올린 모델의 같은 기록 손실
  (engine.merged_probe_loss) — 상대 LORA_MERGE_REL_TOL 안. 전체 학습은 「해당 없음 → pass」.
판정은 `judge` 한 곳 — 사후 검사 `sft.preflight_recompute` 가 같은 함수로 measure 에서 다시 낸다.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any

from . import TOOL, checks, extrap, knobs
from . import data as D
from . import schedule as SC
from ._vendor import keyindex
from ._vendor import manifest as M
from ._vendor.pmodel_train import resumecheck as RC
from ._vendor.pmodel_train import state as ST
from .runtime import Fail, Finding, peak_rss_mb, rights_min, rights_of, write_json

#: 점검 번호(report.json checks · measure sft.preflight.checks 의 열쇠 — sft.md §11 표)
CHECK_IDS = ("①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩")
#: ② 첫 걸음 손실 대 모델 자신의 손실 — 상대 허용(bf16)
FIRST_LOSS_REL_TOL = 2e-3
#: ⑤ 여러 장 재개 동일성의 손실 곡선 허용(cpt §13.5 — bf16). 한 장은 바이트 같음
RESUME_REL_TOL = 2e-3  # 옛 한 값(§42.24 전) — 지금 판정은 아래 셋
#: 〔§42.24 — D2-0884〕 ⑤ tolerance 판 두 겹: 재개 첫 걸음 손실 · 학습률 · 이후 걸음 손실(설계 범위의 검출 값)
#: 〔C-fp — §42.36 · cpt.md §15.54〕 값의 정본은 공용 엔진 tr-11 resumecheck(cpt ④ 와 한 몸) — 이 이름들은 별칭. sft 는 모든 체제에서
#: 이후 걸음 ≤ 1e-2 를 판정(보고만은 사전학습 전체 파라미터 여러 장뿐 — D2-1162 ①) + 상태 지문 겹을 더함
RESUME_FIRST_STEP_TOL = RC.RESUME_FIRST_STEP_TOL
RESUME_LR_TOL = RC.RESUME_LR_TOL
RESUME_LATER_TOL = RC.RESUME_LATER_TOL
#: ⑧ 어댑터를 단 모델 대 병합 가중치 모델의 같은 기록 손실 — 상대 허용(bf16, sft.md §6.2 ⑤ · cpt §15.24 ⑦)
LORA_MERGE_REL_TOL = 2e-3
#: 〔§42.23 ② — D2-0875〕 왕복 (가)·점검 ⑧ 허용식 τ = max(바닥, min(k × 어댑터 효과, 상한)) — 설계 범위의 검출 값
MERGE_TOL_FLOOR = LORA_MERGE_REL_TOL
MERGE_TOL_K = 0.1
MERGE_TOL_CAP = 1e-2


def merge_loss_tolerance(
    loss_adapter: float | None,
    loss_merged: float | None,
    loss_init: float | None,
    *,
    rel: float | None = None,
) -> dict[str, Any]:
    """병합본 손실 대조의 허용식(sft.md §42.23 ② — 왕복 (가)·점검 ⑧ 이 같이 부르는 함수 하나): d = |L_병합본 − L_어댑터| ÷ L_어댑터 ·
    어댑터 효과 e = |L_어댑터 − L_init| ÷ L_어댑터(L_init = 같은 모델에서 어댑터를 끈 손실) · τ = max(2e-3, min(0.1 × e, 1e-2)).
    L_init 을 못 재면 e 없음 → τ = 2e-3(바닥 — 없음 ≠ 넓힘). judged_by = 어느 항이 τ 를 정했나(floor | ratio | cap). d 를 못 재면 ok = False.
    rel = 두 손실이 없을 때 쓰는 d(측정값 detail 의 rel_diff — 재판정이 측정 칸만으로 서게)."""
    la, lm, li = loss_adapter, loss_merged, loss_init
    d = abs(lm - la) / max(abs(la), 1e-30) if la is not None and lm is not None else rel
    e = abs(la - li) / max(abs(la), 1e-30) if la is not None and li is not None else None
    if e is None or MERGE_TOL_K * e <= MERGE_TOL_FLOOR:
        tol, by = MERGE_TOL_FLOOR, "floor"
    elif MERGE_TOL_K * e >= MERGE_TOL_CAP:
        tol, by = MERGE_TOL_CAP, "cap"
    else:
        tol, by = MERGE_TOL_K * e, "ratio"
    return {
        "rel": d,
        "adapter_effect": e,
        "tol": tol,
        "judged_by": by,
        "ok": d is not None and d <= tol,
    }


def merge_tol_words(t: dict[str, Any]) -> str:
    """실패 문구의 허용식 꼴(d·e·τ·정한 항)."""
    e = t.get("adapter_effect")
    return (
        f"상대 {t.get('rel')} · 어댑터 효과 {e if e is not None else '재지 못함'} · 허용 {t.get('tol')}"
        f"(= max({MERGE_TOL_FLOOR}, min({MERGE_TOL_K} × 효과, {MERGE_TOL_CAP})) — {t.get('judged_by')} 항)"
    )


#: ⑦ 장당 최대 메모리 실측 대 사전 검사 식 — 상대 ±30%
MEMORY_REL_TOL = 0.30
#: ③ 분포 격차 고정 표본 — sha256("<seed>:gap:<id>") 순 앞 이만큼(sft.md §8.3)
GAP_SAMPLE_V1 = 2000
#: ⑤ 재개 상태 걸음 — 끝에서 이만큼 앞(걸음이 적으면 반 — 저장 간격의 배수가 끝 전에 하나만 오게)
RESUME_TAIL_STEPS = 3
#: ⑥ 고정 시험 문항(지어낸 글 — 원천 발췌·기출 내용 없음): eval render-7 규칙의 생성 직전 프롬프트 = 학습 렌더의 손실 밖 머리
FIXED_ITEM = {
    "id": "preflight-fixed-1",
    "messages": [
        {"role": "user", "content": "점검 문항: 가상의 규정 제1조가 정한 요건은 몇 가지인가?"},
        {"role": "assistant", "content": "가상의 규정 제1조는 요건 둘을 둡니다.\n답: B"},
    ],
}
REPORT_KEYS = ("checks", "measures", "inputs", "params_digest", "equipment")
PLAN_KEYS = (
    "records",
    "steps_total",
    "records_per_step",
    "epochs",
    "warmup_steps",
    "decay_steps",
    "schedule",
    "alarm_points",
    "tokens",
    "preflight",
    "by_source",
    "step_denominator",
)
#: 재개 간격(resume_every_steps — 실행 열쇠 밖)에 기대는 계획 칸 — plan.json·measure 가 아니라 logs/plan_device_time.json 에(감사 TT3 ·
#: §30 원칙 ⓐ: 열쇠 밖 설정이 측정값·산출 바이트를 바꾸지 않음). 디스크 어림(재개 상태 유무)·여유(장비 상태)도 같은 파일
PLAN_LOG_KEYS = ("resume_every_steps", "resume_saves", "device_time")
PLAN_LOG_NAME = "plan_device_time.json"


def _rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-30)


def _median(xs: list[float]) -> float | None:
    s = sorted(xs)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def resume_step(n: int) -> int:
    """점검 ⑤ 의 재개 상태 걸음 k — n ≥ 6 이면 n − 3, 아니면 ⌈n ÷ 2⌉(저장 간격 k 의 배수가 마지막 걸음 전에 k 하나만 오게 — 최근 둘만 두는 정리에 지워지지 않게)."""
    return n - RESUME_TAIL_STEPS if n >= 2 * RESUME_TAIL_STEPS else -(-n // 2)


def gap_sample(used: list[str], seed: int) -> list[str]:
    """③ 분포 격차 고정 표본 — 쓰는 기록을 sha256("<seed>:gap:<id>") 오름차순으로 앞 GAP_SAMPLE_V1 개(sft.md §8.3)."""
    return sorted(used, key=lambda r: hashlib.sha256(f"{seed}:gap:{r}".encode()).hexdigest())[
        :GAP_SAMPLE_V1
    ]


# ══════════════════════════ 판정 ══════════════════════════


def judge(
    m: dict[str, Any], *, state_fp_doc: dict[str, Any] | None = None
) -> tuple[dict[str, str], dict[str, str]]:
    """측정값 m(measure sft.preflight.detail) → (점검 번호 → pass | fail | report, 번호 → 실패·보고 까닭). sft.md §11 표의 통과 조건 그대로."""
    res: dict[str, str] = {}
    why: dict[str, str] = {}
    c1 = m.get("①") or {}
    tls = c1.get("too_long_share")  # 없음은 0 이 아님 — 칸이 없으면 통과로 읽지 않음
    bal = c1.get("by_source_balance") or {}  # 〔판 2 — §42.19〕 없음은 통과가 아님
    bal_ok = (
        bal.get("records_sum") is not None
        and bal.get("records_sum") == bal.get("records_used")
        and bal.get("response_sum") is not None
        and bal.get("response_sum") == bal.get("cache_loss_tokens")
    )
    if (
        c1.get("problem_records") == 0
        and tls is not None
        and tls <= c1.get("too_long_max", D.TOO_LONG_MAX_V1)
        and bal_ok
    ):
        res["①"] = "pass"
    else:
        res["①"] = "fail"
        why["①"] = (
            f"틀 자기 점검 — 문제 기록 {c1.get('problem_records')}건 · 길이 초과 몫 {c1.get('too_long_share')}(상한 {c1.get('too_long_max')})"
            + (
                ""
                if bal_ok
                else f" · 출처별 계획 합 대조 어긋남(기록 {bal.get('records_sum')} ≠ 쓴 기록 {bal.get('records_used')} 또는 응답 토큰 {bal.get('response_sum')} ≠ 캐시 손실 토큰 {bal.get('cache_loss_tokens')} — 셈 회귀)"
            )
        )
    c2 = m.get("②") or {}
    if c2.get("rel_diff") is not None and c2["rel_diff"] <= c2.get("tolerance", FIRST_LOSS_REL_TOL):
        res["②"] = "pass"
    else:
        res["②"] = "fail"
        why["②"] = (
            f"첫 걸음 손실 {c2.get('loss_first')} 이 학습 전 모델 자신의 손실 {c2.get('ref_loss')} 과 상대 {c2.get('rel_diff')} 만큼 다름"
            f"(허용 {c2.get('tolerance', FIRST_LOSS_REL_TOL)}) — 손실 계산 경로(융합 손실·가림·정규화)가 모델 정의와 다름"
        )
    c3 = m.get("③") or {}
    res["③"] = "report"
    why["③"] = (
        f"분포 격차(보고) — 출발 모델의 응답 손실 {c3.get('nll')}(표본 {c3.get('records')}기록 · 손실 대상 토큰 {c3.get('loss_tokens')})"
    )
    c4 = m.get("④") or {}
    pk, mk = c4.get("pack") or {}, c4.get("mask") or {}
    w4 = c4.get("window") or {}
    if int(w4.get("window_layers") or 0) > 0 and int(w4.get("boundaries") or 0) < 1:
        # 〔판 2 — §42.7〕 창 층이 있는데 잰 묶음에 기록 경계가 없음 — 증명 재료 없음
        res["④"] = "fail"
        why["④"] = (
            f"증명 재료 없음 — 모델 설정에 창 층 {w4.get('window_layers')}개(창 {w4.get('sliding_window')})가 있는데 잰 묶음에 기록 경계가 없습니다"
            "(창 층에서 경계 차단이 성립하는지 재지 못함 — sft.md §42.7)"
        )
    elif pk.get("ok") is True and mk.get("ok") is True:
        res["④"] = "pass"
    elif pk.get("ok") is None and mk.get("ok") is None:
        res["④"] = "report"
        why["④"] = (
            f"묶음 동일성을 잴 기록이 둘 미만(걸음 1 첫 시퀀스 기록 {pk.get('records')}) — 잴 수 없음"
        )
    else:
        res["④"] = "fail"
        why["④"] = (
            f"기록 경계 주의 차단 — 이어 붙인 손실 {pk.get('packed')} 대 기록별 합 {pk.get('separate')}(상대 {pk.get('rel')} · 허용 {pk.get('tolerance')}) · "
            f"경계 차단 비율 켬 {mk.get('masked_change')} 대 끔 {mk.get('unmasked_change')}"
        )
    c5 = m.get("⑤") or {}
    # 〔C-fp〕 지문 칸이 있는 detail 은 산출 값으로 판정을 다시 냄(공용 재판정 — 필수 칸 · 16진 원값 · 지문 요약 · 체제). 옛 산출은 그대로
    redo5 = (
        RC.resume_recheck(c5, later_report_allowed=False, tol=_tol(), fp_doc=state_fp_doc)
        if "state_fp" in c5
        else []
    )
    if c5.get("problems") == [] and not redo5:
        res["⑤"] = "pass"
    else:
        res["⑤"] = "fail"
        why["⑤"] = "; ".join(
            (c5.get("problems") or ([] if redo5 else ["저장 → 재개 대조를 하지 못함"]))
            + (
                [f"산출 값으로 다시 낸 재개 판정이 기록과 다름 — 걸린 겹 {redo5}"]
                if redo5 and c5.get("problems") == []
                else []
            )
        )
    c6 = m.get("⑥") or {}
    rd = c6.get("render") or {}
    has_mrt = isinstance(
        c6.get("merge_roundtrip"), dict
    )  # 〔판 2 — §42.16〕 왕복을 재지 않았으면 통과가 아님
    if c6.get("problems") == [] and rd.get("ok") is True and has_mrt:
        res["⑥"] = "pass"
    else:
        res["⑥"] = "fail"
        why["⑥"] = "; ".join(
            [
                *(c6.get("problems") or []),
                *([] if rd.get("ok") else [f"고정 문항 렌더 {rd}"]),
                *([] if has_mrt else ["병합 내보내기 왕복을 재지 않음"]),
            ]
        )
    c7 = m.get("⑦") or {}
    mem = c7.get("memory") or {}
    if mem.get("measured"):
        if mem.get("rel_diff") is None or abs(mem["rel_diff"]) > mem.get(
            "tolerance", MEMORY_REL_TOL
        ):
            res["⑦"] = "fail"
            why["⑦"] = (
                f"장당 최대 메모리 실측 {mem.get('measured_gb')} GB 가 사전 검사 식 {mem.get('estimate_gb')} GB 와 상대 {mem.get('rel_diff')} 만큼 다름"
                f"(허용 ±{mem.get('tolerance', MEMORY_REL_TOL)}) — 장 수·묶음·메모리 식 확인"
            )
    if "⑦" not in res:
        flags = []
        if not mem.get("measured"):
            flags.append(f"메모리 실측 없음({mem.get('why') or 'GPU 장치가 아님'}) — 판정하지 않음")
        if c7.get("mfu") is None:
            flags.append("MFU 를 재지 못함")
        res["⑦"] = "report" if flags else "pass"
        if flags:
            why["⑦"] = "; ".join(flags)
    c8 = m.get("⑧") or {}
    if c8.get("applicable") is False:
        res["⑧"] = "pass"  # 전체 학습 — 해당 없음
    elif merge_loss_tolerance(
        c8.get("loss_adapter"), c8.get("loss_merged"), c8.get("loss_init"), rel=c8.get("rel_diff")
    )["ok"]:  # 〔§42.23 ②〕 허용식을 detail 값에서 다시 셈(사후 재판정과 같은 식)
        res["⑧"] = "pass"
    else:  # LoRA 인데 잰 값이 없음(없음 ≠ 통과) 또는 허용을 넘음
        t8 = merge_loss_tolerance(
            c8.get("loss_adapter"),
            c8.get("loss_merged"),
            c8.get("loss_init"),
            rel=c8.get("rel_diff"),
        )
        res["⑧"] = "fail"
        why["⑧"] = (
            f"어댑터를 단 모델의 손실 {c8.get('loss_adapter')} 과 내보낸 병합 가중치 모델의 같은 기록 손실 {c8.get('loss_merged')} 이 "
            f"다름({merge_tol_words(t8)}) — 병합 배율 alpha ÷ r 와 대상 층 목록을 확인합니다"
        )
    c9 = m.get("⑨") or {}
    if c9.get("status") == "run":
        from ._vendor.pmodel_train import forget as FG  # noqa: PLC0415

        if FG.check_5b_both_pass(
            c9
        ):  # 두 겹(cpt §15.38 · sft.md ⑨ 〔2026-11-28〕) — (ⅰ) eval 동형 채점 · (ⅱ) 학습 경로(train_path)
            res["⑨"] = "pass"
        else:
            res["⑨"] = "fail"
            why["⑨"] = FG.check_5b_messages(c9)
    else:
        res["⑨"] = "report"
        why["⑨"] = c9.get("why") or "망각 문항(probe)을 받지 않음"
    c10 = (
        m.get("⑩") or {}
    )  # 〔판 2 — §42.15 (나)〕 학습기 입구 라벨 독립 대조 — 잰 시퀀스가 없으면 통과가 아님
    if c10.get("problems") == [] and int(c10.get("sequences") or 0) > 0:
        res["⑩"] = "pass"
    else:
        res["⑩"] = "fail"
        why["⑩"] = "학습기 입구 라벨 독립 대조 — " + (
            "; ".join(c10.get("problems") or []) or "붙잡은 시퀀스가 없음"
        )
    return {k: res[k] for k in CHECK_IDS}, why


# ══════════════════════════ 대조 ══════════════════════════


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
    """점검 ⑤ 저장 → 재개 대조(sft.md §42.36 · cpt.md §15.54 — 공용 엔진 tr-11 `resumecheck.resume_check` 한 몸, cpt ④ 와 같음). 판정 겹 =
    상태 지문(state_fp) + 체제별 손실 겹(regime — sft 는 exact 면 bytes, 아니면 이후 걸음까지 판정). state_fp None = 지문 없음 → 실패.
    restarted_at_step = 1 회가 부분 산출 상태에서 이어 온 걸음(k 이하면 첫 걸음의 끊지 않은 값 없음 → 실패)."""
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


def window_layers(init_dir: Path | None) -> dict[str, Any]:
    """점검 ④ 의 층 꼴(sft.md §42.7): init model/config.json(다중모달 래퍼는 text_config)의 layer_types 셈 · sliding_window · 창 층 수.
    layer_types 가 없고 미닫이 창이 켜져 있으면(sliding_window 값 · use_sliding_window 가 거짓이 아님) 모든 층을 창 층으로 셈."""
    try:
        cfg = checks.text_config(
            json.loads((Path(init_dir) / "model" / "config.json").read_text(encoding="utf-8"))
        )  # type: ignore[arg-type]
    except (OSError, ValueError, TypeError):
        cfg = {}
    lt = cfg.get("layer_types")
    sw = cfg.get("sliding_window")
    counts: dict[str, int] = {}
    if isinstance(lt, list):
        for t in lt:
            counts[str(t)] = counts.get(str(t), 0) + 1
        n_win = sum(v for k, v in counts.items() if "sliding" in k)
    elif sw is not None and cfg.get("use_sliding_window") is not False:
        n_win = int(cfg.get("num_hidden_layers") or 0)
    else:
        n_win = 0
    return {
        "layer_types": dict(sorted(counts.items())) if counts else None,
        "sliding_window": int(sw) if isinstance(sw, int) and n_win else None,
        "window_layers": n_win,
    }


def pack_probe_ids(sv: D.Survey, seed: int, seq_len: int, window: int | None) -> dict[str, Any]:
    """점검 ④ 의 잴 묶음 고르기(sft.md §42.7 — 결정적, sha256("<seed>:pack4:<id>") 순): 혼합에 창보다 긴 기록이 있으면 그 순 앞의 긴 기록 하나를 뒤에 두고
    같은 순에서 seq_len 안에 함께 들어가는 첫 기록을 앞에 둠(기록 경계 하나 · 창보다 긴 기록 포함). 없으면 같은 순의 앞 두 기록(seq_len 안). 못 고르면 ids = None
    (엔진이 걸음 1 첫 시퀀스로 잼 — 판정이 경계 수를 봄)."""
    key = {r: hashlib.sha256(f"{seed}:pack4:{r}".encode()).hexdigest() for r in sv.used}
    order = sorted(sv.used, key=lambda r: (key[r], r))
    long_all = [r for r in order if window is not None and sv.lengths[r] > window]
    ids: list[str] | None = None
    tail = long_all[0] if long_all else None
    cands = order if tail is None else [r for r in order if r != tail]
    if tail is not None:
        head = next((r for r in cands if sv.lengths[r] + sv.lengths[tail] <= seq_len), None)
        ids = [head, tail] if head is not None else None
    if ids is None and len(order) >= 2:
        a = order[0]
        b = next((r for r in order[1:] if sv.lengths[a] + sv.lengths[r] <= seq_len), None)
        ids = [a, b] if b is not None else None
    return {
        "ids": ids,
        "long_in_pack": sum(1 for r in ids or [] if window is not None and sv.lengths[r] > window),
        "long_in_mix": len(long_all),
        "rule": "sha256(<seed>:pack4:<id>) 순 — 창보다 긴 기록이 있으면 그 하나를 뒤에, seq_len 안 첫 기록을 앞에(sft.md §42.7)",
    }


def _cache_loss_tokens(tok_dir: Path | None, used: list[str]) -> int | None:
    """토큰 캐시 가림(mask.u8)에서 다시 센 쓴 기록 손실 토큰 합(기록 첫 자리 제외 — 한 칸 밀기). 출처별 계획 보고의 합 대조 재료(§42.19)."""
    if tok_dir is None:
        return None
    cache = D.TokCache(tok_dir)
    return sum(sum(cache.get(r)[1][1:]) for r in used)


def label_tap_check(tap_path: Path, plan: checks.Plan) -> dict[str, Any]:
    """점검 ⑩ 학습기 입구 라벨 독립 대조(sft.md §42.15 (나)): 엔진이 첫 걸음에 붙잡은 실제 호출 인자(x·lab·pos — 순위 0 앞 시퀀스 8 개까지)를 캐시 가림과
    다른 길로 지은 오라클(chat.Renderer.oracle_labels — 자리표 차분 구간 + 자기 오프셋 겹침)과 대조. ⓐ 라벨 자리 = 오라클(기록마다) · ⓑ 라벨 값 = 그 자리 x ·
    ⓒ 기록 첫 자리·BOS 접두·gen_head_extra 토큰 = 무시 · ⓓ pos 가 기록마다 0 부터 · ⓔ 붙잡은 묶음의 손실 대상 몫 = 계획(같은 기록)의 응답 토큰 몫."""
    from . import chat as C  # noqa: PLC0415
    from .cli import _records_by_id  # noqa: PLC0415

    try:
        tap = json.loads(Path(tap_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"sequences": 0, "problems": [f"붙잡은 호출 인자를 읽지 못함 — {e}"]}
    seqs = tap.get("sequences") or []
    sv = plan.survey
    assert sv is not None and plan.src_dir is not None and plan.entry is not None
    assert plan.records_dir is not None
    rids = sorted({r for s in seqs for r in s["rids"]})
    recs = _records_by_id(plan.records_dir, rids)
    sdecl = plan.src_meta.get("declaration") or {}
    rnd = C.Renderer(
        plan.src_dir / "tokenizer", sdecl.get("thinking"), plan.entry, bos_prefix=plan.bos_prefix
    )
    oracle = {r: rnd.oracle_labels(recs[r]) if r in recs else None for r in rids}
    return {**label_tap_compare(seqs, oracle, sv.n_loss, sv.lengths), "step": tap.get("step")}


def label_tap_compare(
    seqs: list[dict[str, Any]],
    oracle: dict[str, dict[str, Any] | None],
    n_loss: dict[str, int],
    lengths: dict[str, int],
) -> dict[str, Any]:
    """점검 ⑩ 의 대조 본체(순수 함수 — 시험이 직접 부름): seqs = [{rids, x, lab, pos}] · oracle = 기록 id → Renderer.oracle_labels · n_loss·lengths = 계획(시작 전 조사)."""
    probs: list[str] = []
    lab_n = tok_n = orc_n = 0
    for si, s in enumerate(seqs):
        x, lab, pos = s["x"], s["lab"], s["pos"]
        off = 0
        for r in s["rids"]:
            o = oracle.get(r)
            if o is None:
                probs.append(
                    f"시퀀스 {si} 기록 {r}: 오라클을 짓지 못함(기록을 찾지 못했거나 응답 구간이 없음)"
                )
                break
            ln = len(o["ids"])
            seg = range(off, off + ln)
            if x[off : off + ln] != o["ids"]:
                probs.append(f"시퀀스 {si} 기록 {r}: 입력 id 가 오라클 렌더 id 와 다름")
            got = {j for j, t in enumerate(seg) if lab[t] != -100}
            if got != set(o["labels"]):
                probs.append(
                    f"시퀀스 {si} 기록 {r}: ⓐ 라벨 자리 {len(got)}개 ≠ 오라클 {len(o['labels'])}개(오라클 밖 {len(got - set(o['labels']))} · 빠짐 {len(set(o['labels']) - got)})"
                )
            if any(lab[off + j] != x[off + j] for j in got):
                probs.append(f"시퀀스 {si} 기록 {r}: ⓑ 라벨 값이 그 자리 입력 id 와 다름(밀림)")
            ign = {0, *o["prefix"], *o["extra"]}
            if got & ign:
                probs.append(
                    f"시퀀스 {si} 기록 {r}: ⓒ 기록 첫 자리·BOS 접두·생성 머리 덧붙임 토큰에 라벨이 있음({sorted(got & ign)[:4]})"
                )
            if pos is None or pos[off : off + ln] != list(range(ln)):
                probs.append(
                    f"시퀀스 {si} 기록 {r}: ⓓ 위치 번호가 기록 첫 자리에서 0 으로 돌아가지 않음"
                )
            lab_n += len(got)
            orc_n += len(o["labels"])
            tok_n += ln
            off += ln
        else:
            if off != len(x):
                probs.append(f"시퀀스 {si}: 기록 길이 합 {off} ≠ 시퀀스 길이 {len(x)}")
    cap = [r for s in seqs for r in s["rids"]]
    plan_loss = sum(n_loss.get(r, 0) for r in cap)
    plan_tok = sum(lengths.get(r, 0) for r in cap)
    label_share = round(lab_n / tok_n, 6) if tok_n else None
    plan_share = round(plan_loss / plan_tok, 6) if plan_tok else None
    if (lab_n, tok_n) != (plan_loss, plan_tok):
        probs.append(
            f"ⓔ 붙잡은 묶음의 손실 대상 {lab_n}/{tok_n} 토큰이 계획(같은 기록)의 응답 토큰 {plan_loss}/{plan_tok} 와 다름"
        )
    return {
        "sequences": len(seqs),
        "records": len(cap),
        "label_tokens": lab_n,
        "oracle_tokens": orc_n,
        "label_share": label_share,
        "plan_share": plan_share,
        "problems": probs,
    }


def _render_check(tok_dir: Path, plan: checks.Plan) -> dict[str, Any]:
    """⑥ 뒤 칸 — 내보낸 토크나이저로 고정 시험 문항을 eval render-7 규칙(생각 끔 · add_generation_prompt)으로 렌더한 프롬프트 = 학습 렌더의 손실 밖 접두
    (Renderer.analyze 의 §4.2 접두 검사 + 이중 대조를 그 토크나이저로)."""
    from . import chat as C  # noqa: PLC0415

    sdecl = plan.src_meta.get("declaration") or {}
    try:
        off = C.official_template(tok_dir)
        entry = C.marks_table()["entries"].get(C.sha256_text(off or ""))
        if entry is None:
            return {"ok": False, "why": "내보낸 토크나이저의 틀이 틀 표(tpl-marks-2)에 없음"}
        rnd = C.Renderer(tok_dir, sdecl.get("thinking"), entry, bos_prefix=plan.bos_prefix)
        a = rnd.analyze(FIXED_ITEM)
        g = rnd.official(FIXED_ITEM["messages"][:-1], True)
    except (OSError, ValueError, KeyError) as e:
        return {"ok": False, "why": f"렌더하지 못함 — {e}"}
    return {
        "item": FIXED_ITEM["id"],
        "rule": "render-7 프롬프트(생각 끔 · add_generation_prompt) ⊑ 학습 렌더 · 마지막 응답 시작 = 그 길이",
        "prompt_chars": len(g),
        "problem": list(a.problem) if a.problem else None,
        "ok": a.problem is None,
    }


# ══════════════════════════ 실행 ══════════════════════════


def run_preflight(bundle: dict[str, Any], out: Path, argv: list[str], t0: float) -> dict[str, Any]:
    """preflight 명령의 전 경로: 시작 전 검사(전수) → 엔진 1·2 회 → 내보낸 시험 체크포인트 검사 → 판정 → 실패면 preflight_check_failed(산출 없음)
    → report 쓰기 → 사후 검사 → manifest."""
    from . import engine as E  # noqa: PLC0415
    from .cli import (  # noqa: PLC0415
        DEFAULT_OUTPUTS,
        PARTIAL_DIR,
        TOK_ROOT,
        _break_exports,
        _ckpt_meta,
        _commit,
        _copy_template_source,
        _PrecheckFailed,
        _write_common,
        lora_spec,
        merge_roundtrip_check,
    )

    names = {**DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    base_rss = extrap.rss_now_mb()
    tok_root = out / PARTIAL_DIR / TOK_ROOT
    plan = checks.precheck(
        bundle.get("params") or {}, out, names=names, tok_root=tok_root, command="preflight"
    )
    if plan.failures:
        raise _PrecheckFailed(plan.failures)
    p, sv = plan.params, plan.survey
    assert (
        p is not None
        and sv is not None
        and plan.init_dir is not None
        and plan.src_dir is not None
        and plan.tok_dir is not None
        and p.records_per_step is not None
        and p.gpu_peak_tflops is not None
    )
    test_knobs = knobs.measure()
    if test_knobs is None and "report" in plan.hits:
        shutil.rmtree(plan.tok_dir, ignore_errors=True)
        # 같은 실행 열쇠의 끝난 점검 — 산출은 그대로, 화면 표시만 지금 문턱으로(문턱은 cache_ignore)
        try:
            hit_mfu = json.loads((plan.hits["report"] / "report.json").read_text(encoding="utf-8"))[
                "measures"
            ]["sft.throughput"]["mfu"]
        except (OSError, ValueError, KeyError, TypeError):
            hit_mfu = None
        return {
            "report": plan.hits["report"].relative_to(out).as_posix(),
            "cached": {"report": True},
            "screen_notes": [f["message"] for f in mfu_flags(hit_mfu, p.mfu_report_below)["flags"]],
        }
    key = plan.keys["report"]
    T, n = plan.steps_total, plan.steps_run
    k = resume_step(n)
    partial = out / PARTIAL_DIR / key.split(":")[-1]
    scratch = partial / "scratch"
    export = partial / "export"
    for d in (scratch, export):
        shutil.rmtree(d, ignore_errors=True)
    lrs = SC.lrs(T, float(p.lr or 0), p.schedule.model_dump())
    gap = gap_sample(sv.used, p.seed)
    win = window_layers(plan.init_dir)
    pack4 = pack_probe_ids(sv, p.seed, p.seq_len, win["sliding_window"])
    probe_spec = None
    if plan.probe_batch is not None:
        from . import probe as PR  # noqa: PLC0415

        probe_spec = PR.score_spec(plan, partial / "probe_plan")
    base = {
        "init_model_dir": str(plan.init_dir / "model"),
        "tok_dir": str(plan.tok_dir),
        "seed": p.seed,
        "epochs": p.epochs,
        "per_step": p.records_per_step,
        "seq_len": p.seq_len,
        "steps_total": T,
        "steps_run": n,
        "lrs": lrs,
        "deterministic": checks.kernel_deterministic(p),
        "activation_checkpointing": p.memory.activation_checkpointing,
        "fused_loss": p.memory.fused_loss,
        "restart_positions": not knobs.no_record_mask(),
        "label_break": knobs.label_break(),
        "label_tap_compensate": knobs.label_tap_compensate(),
        "pack_probe": pack4["ids"],
        "device": "cuda",
        "scratch": str(scratch),
        "loss_scale": knobs.loss_scale(),
        "lora": lora_spec(p, None),
    }

    def ck(tag: str, first: int, **kw: Any) -> dict[str, Any]:
        return {
            "sig": f"{key}:{tag}:{first}:{n}",
            "first_step": first,
            "last_step": n,
            "step_tokens": 1,
            "resume_root": None,
            "resume_every": None,
            "save_last": False,
            "export_root": None,
            "export_steps": [],
            "init_state": None,
            "kill_after_state": None,
            "skip_optim_resume": False,
            "log_prefix": TOOL,
            **kw,
        }

    def engine(spec: dict[str, Any], phase: str) -> dict[str, Any]:
        try:
            return E.train({**base, **spec}, num_gpus=p.num_gpus)
        except E.EngineFailure as e:
            if e.kind == "param_value_not_implemented" and e.message.startswith(E.PACK_FAIL_PREFIX):
                raise _PrecheckFailed(
                    [
                        Finding(
                            "preflight.④",
                            "preflight_check_failed",
                            f"출발 전 점검 ④ 가 통과하지 못했습니다({phase}): {e.message}",
                        )
                    ]
                ) from e
            raise Fail(e.kind, e.message, item="preflight") from e
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    # 〔C-fp — §42.36〕 상태 지문 자리(재개 상태 뿌리의 형제 logs/) — 1 회(저장 직후)·2 회(되살린 직후)만 켬
    fp_root = partial / "logs" / ST.STATE_FP_DIR
    fp_ck = {"dir": str(fp_root)}
    # 〔§42.36 · cpt.md §15.54 ⑦-1〕 1 회는 부분 산출에서 잇지 않고 언제나 처음부터(옛 시도의 재개 상태·지문을 지움 — 이 열쇠의 부분 산출 안만)
    for old in (partial / "state", fp_root):
        shutil.rmtree(old, ignore_errors=True)
    t_eng = time.monotonic()
    r1 = engine(
        {
            "out_model_dir": str(export / "model"),
            "lora": lora_spec(p, export / "adapter", merge_probe=True),
            "ref_first": True,
            "gap_records": gap,
            "probe": probe_spec,
            "probe_rotate": knobs.probe_rotate(),
            "label_tap": str(partial / "label_tap.json"),  # 점검 ⑩ 재료(첫 걸음 실제 호출 인자)
            "ck": ck(
                "run",
                1,
                resume_root=str(partial / "state"),
                resume_every=k,
                kill_after_state=knobs.kill_after_state(),
                fingerprint=fp_ck,
            ),
        },
        "1 회 — init 측정·걸음 1…n 학습",
    )
    shutil.rmtree(fp_root / f"step_{k}" / "restored", ignore_errors=True)
    r2 = engine(
        {
            "out_model_dir": None,
            "ck": ck(
                "resume",
                k + 1,
                init_state=str(partial / "state" / f"step-{k:09d}"),
                skip_optim_resume=knobs.skip_optim_resume(),
                fingerprint=fp_ck,
                fp_break=knobs.fp_break(),
            ),
        },
        "2 회 — 상태 k 에서 재개",
    )
    state_fp = RC.collect_state_fp(fp_root, k, p.num_gpus)
    eng_seconds = round(time.monotonic() - t_eng, 3)
    # ⑥ 내보낸 시험 체크포인트(작업 자리 — 산출 아님): 틀 출처 바이트·checkpoint.json → §10 검사 1~6 + 고정 문항 렌더
    tr1 = r1["trace"]
    tokens_n = sum(r["tokens"] for r in tr1)
    adapter_sha = None
    if p.lora is not None:
        from ._vendor.pmodel_train import lora as LR  # noqa: PLC0415

        adapter_sha = LR.file_sha256(export / "adapter" / LR.ADAPTER_WEIGHTS)
    _copy_template_source(plan.src_dir, export, plan.gen_config_derived)
    _break_exports(export / "model")
    write_json(export / "checkpoint.json", _ckpt_meta(plan, n, tokens_n, adapter_sha))
    c6_probs = checks.final_problems(
        export, p, plan.src_m.get("tokenizer_line"), plan.init_dir, plan.src_dir
    )
    render = _render_check(export / "tokenizer", plan)
    # ⑥ 병합 내보내기 왕복 merge-rt-2(sft.md §42.16 ① · (나)는 §42.34 B — 시험 체크포인트: (다)(라)는 본 run 전에 잡힘)
    mrt, _mrt_rows, mrt_probs = merge_roundtrip_check(
        plan,
        export,
        export / "adapter" if p.lora is not None else None,
        str(r1.get("device") or "cuda"),
    )
    # ⑩ 학습기 입구 라벨 독립 대조(sft.md §42.15 (나))
    c10 = label_tap_check(partial / "label_tap.json", plan)
    # ── 측정 ──
    picked = len(sv.picked)
    by_src = D.by_source(sv)
    c1 = {
        "records_in": sv.n_in,
        "records_picked": picked,
        "problem_records": sum(len(v) for v in sv.problems.values()) + len(sv.duplicate_ids),
        "too_long": len(sv.too_long),
        # 〔S-full — §42.31〕 검증 몫의 길이 초과도 같은 몫에 셈(시작 전 검사 records.too_long_share 와 같은 식 — 분할 없으면 0)
        "too_long_share": round((len(sv.too_long) + len(sv.val_too_long)) / picked, 6)
        if picked
        else None,
        "too_long_max": D.TOO_LONG_MAX_V1,
        "checks": [
            "records.roles",
            "records.no_think",
            "records.no_special_tokens",
            "records.response_nonempty",
            "template.prefix_consistent",
            "template.mask_agrees",
            "template.bos_once",
            "records.too_long_share",
        ],
        # 〔판 2 — §42.19〕 출처별 계획 보고의 합 대조(셈 회귀): 기록 수 합 = N′ · 응답 토큰 합 = 토큰 캐시 가림에서 다시 센 손실 토큰 합
        "by_source_balance": {
            "records_sum": sum(v["records"] for v in by_src.values()),
            "records_used": len(sv.used),
            "response_sum": sum(v["response_tokens"]["sum"] for v in by_src.values()),
            "cache_loss_tokens": _cache_loss_tokens(plan.tok_dir, sv.used),
        },
    }
    c2 = {
        "loss_first": tr1[0]["loss"] if tr1 and tr1[0]["step"] == 1 else None,
        "ref_loss": r1.get("ref_loss_first"),
        "tolerance": FIRST_LOSS_REL_TOL,
        "method": p.training_method,
        "loss_path": {
            "fused_loss": p.memory.fused_loss,
            "ref": "transformers 순전파 + labels(기록마다 따로)",
        },
    }
    c2["rel_diff"] = (
        _rel(c2["loss_first"], c2["ref_loss"])
        if c2["loss_first"] is not None and c2["ref_loss"] is not None
        else None
    )
    c3 = {
        **(r1.get("start_response_nll") or {}),
        "sample_rule": f"sha256(<seed>:gap:<id>) 순 앞 {GAP_SAMPLE_V1}",
    }
    pc = r1.get("pack_check") or {}
    n4 = pc.get("records")
    c4 = {
        "pack": {kk: pc.get(kk) for kk in ("records", "packed", "separate", "rel", "ok")}
        | {"tolerance": 2e-3, "judged_on": pc.get("judged_on")}
        # 〔2026-12-01 D2-0871〕 bf16 값이 문턱을 넘어 fp32 로 다시 쟀으면 그 bf16 값(보고 — 판정은 fp32)
        | (
            {"bf16": {kk: (pc.get("bf16") or {}).get(kk) for kk in ("packed", "separate", "rel")}}
            if pc.get("bf16")
            else {}
        ),
        "mask": pc.get("mask"),
        # 〔판 2 — §42.7〕 창 층에서도 경계 차단이 성립함을 재는 재료: 층 꼴 셈 · 창 · 잰 묶음의 기록 경계 수 · 그 묶음의 창보다 긴 기록 수
        "window": {
            **win,
            "boundaries": (int(n4) - 1) if isinstance(n4, int) and n4 > 0 else 0,
            "long_records_in_pack": pack4["long_in_pack"],
            "long_records_in_mix": pack4["long_in_mix"],
            "rule": pack4["rule"],
        },
    }
    exact = p.num_gpus == 1 and checks.kernel_deterministic(p)
    c5 = _resume_check(
        tr1,
        r2["trace"],
        k,
        n,
        exact=exact,
        regime=RC.regime_of(
            exact=exact,
            training_method=p.training_method,
            num_gpus=p.num_gpus,
            later_report_allowed=False,  # sft 는 이후 걸음 판정 유지(D2-1162 ①)
        ),
        state_fp=state_fp,
        restarted_at_step=(r1.get("checkpointing") or {}).get("restarted_at_step"),
        attempt=attempt_of(argv),
    )
    # 〔§42.36 · cpt.md §15.54 ⑦-2 · D2-1166 ②〕 지문 내용 문서 — 부분 산출 logs/ 에 작업 사본, 성공하면 산출 state_fp.json
    fp_doc = c5.pop("_state_fp_doc")
    (partial / "logs").mkdir(parents=True, exist_ok=True)
    (partial / "logs" / RC.STATE_FP_FILE).write_bytes(RC.state_fp_bytes(fp_doc))
    c6 = {
        "problems": [*c6_probs, *mrt_probs],
        "merge_roundtrip": mrt,
        "render": render,
        "checks": "sft.md §10 1~7"
        + (
            "(6 LoRA — checkpoint.lora_merged·checkpoint.lora_adapter_shape·sft.lora_meta 포함)"
            if p.lora is not None
            else "(6 은 LoRA 칸·adapter/ 가 없는지만)"
        ),
    }
    steps_secs = list(r1.get("step_seconds") or [])
    thr_secs = steps_secs[1:] if len(steps_secs) > 1 else steps_secs
    thr_toks = [r["tokens"] for r in (tr1[1:] if len(tr1) > 1 else tr1)]
    tok_s = round(sum(thr_toks) / sum(thr_secs), 1) if thr_secs and sum(thr_secs) else None
    n_par = int(plan.init_meta.get("params") or 0)
    if plan.lora_params is None:
        flops_tok = 6 * n_par
        mfu_rule = "6 × 매개변수 × tok/s ÷ (num_gpus × gpu_peak_tflops × 10¹²) — 전체 학습"
    else:  # LoRA 근사(cpt §15.24 ⑧ — 동결 가중치의 기울기를 셈하지 않음)
        flops_tok = 4 * n_par + 6 * plan.lora_params
        mfu_rule = "LoRA 근사: (4 × 매개변수 + 6 × 어댑터 매개변수) × tok/s ÷ (num_gpus × gpu_peak_tflops × 10¹²) — cpt.md §15.24 ⑧"
    mfu = flops_tok * tok_s / (p.num_gpus * p.gpu_peak_tflops * 1e12) if tok_s and n_par else None
    dev = r1.get("device") or "cuda"
    est = plan.memory_estimate_gb
    meas_gb = round(float(r1.get("peak_gpu_mb") or 0.0) * 2**20 / 1e9, 3) if dev == "cuda" else None
    disk_need = checks.disk_need_bytes(n_par, plan.lora_params, "train", p.resume_every_steps)
    try:
        free = shutil.disk_usage(out).free
    except OSError:
        free = None
    c7 = {
        "memory": {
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
        },
        "tok_s": tok_s,
        "mfu": mfu,
        "mfu_rule": mfu_rule,
    }
    disk_log = {
        "main_run_estimate_bytes": disk_need,
        "free_bytes": free,
        "rule": (checks.DISK_RULE_FULL if plan.lora_params is None else checks.DISK_RULE_LORA)
        + " — 보고만, 본 학습 run 의 env.disk_free 가 판정",
    }
    if p.lora is None:
        c8: dict[str, Any] = {
            "applicable": False,
            "why": "전체 학습 — LoRA 병합 동일성 해당 없음",
        }
    else:  # (가) 엔진 — 어댑터를 단 모델 · (나) 내보낸 병합 가중치를 새로 올린 모델, 같은 기록(걸음 n)
        lp = (r1.get("lora") or {}).get("merge_probe") or {}
        ids8 = list(lp.get("records") or [])
        lm8 = (
            E.merged_probe_loss(
                model_dir=export / "model",
                tok_dir=plan.tok_dir,
                ids=ids8,
                device=r1.get("device") or "cuda",
            )
            if ids8
            else {}
        )
        la, lb = lp.get("loss"), lm8.get("loss")
        t8 = merge_loss_tolerance(la, lb, lp.get("loss_init"))  # 〔§42.23 ②〕
        c8 = {
            "applicable": True,
            "step": lp.get("step"),
            "records": len(ids8),
            "loss_tokens": lp.get("loss_tokens"),
            "loss_adapter": la,
            "loss_merged": lb,
            "rel_diff": _rel(lb, la) if la is not None and lb is not None else None,
            # 어댑터를 끈 같은 모델·같은 기록 손실 · 효과 · 허용식 τ · 정한 항(sft.md §42.23 ②)
            "loss_init": lp.get("loss_init"),
            "adapter_effect": t8["adapter_effect"],
            "tolerance": t8["tol"],
            "judged_by": t8["judged_by"],
            "rule": "걸음 n 기록(기록마다 따로) — 어댑터를 단 모델(학습 엔진) 대 내보낸 병합 가중치를 새로 올린 모델의 응답 토큰 손실",
        }
    if probe_spec is not None and r1.get("probe_check") is not None:
        c9 = {
            **r1["probe_check"],
            "status": "run",
            "probe_seconds": r1.get("probe_seconds"),  # 학습 경로 채점 한 번
            "eval_seconds": r1.get("probe_eval_seconds"),  # (ⅰ) eval 동형 채점(점검에서 한 번)
        }
    else:
        c9 = {
            "status": "not_run",
            "why": "망각 문항(probe)을 받지 않은 점검 — ⑨ 는 probe 를 받을 때만(공식 지시 출발 C 는 배선이 묶음)",
        }
    detail = {
        "①": c1,
        "②": c2,
        "③": c3,
        "④": c4,
        "⑤": c5,
        "⑥": c6,
        "⑦": c7,
        "⑧": c8,
        "⑨": c9,
        "⑩": c10,
    }
    verdict, why = judge(detail, state_fp_doc=fp_doc)
    failed = [c for c in CHECK_IDS if verdict[c] == "fail"]
    if failed:
        # 산출을 내지 않음(실패한 점검이 승인될 길이 없게). 부분 산출은 남김(원인 조사 재료 — 같은 열쇠로 다시 돌리면 비움)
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
    plan_doc = _plan_doc(p, plan, sv, k, tok_s, r1)
    plan_log = {kk: plan_doc.pop(kk) for kk in PLAN_LOG_KEYS}
    pf_measure = {
        "checks": verdict,
        "why": why,
        "detail": detail,
        "steps": {
            "run": n,
            "resume_from_step": k,
            "T": T,
            "rule": "max(20, ⌈T ÷ 50⌉) — T·표본 상한 안",
        },
    }
    # ── 산출 ──
    wall = round(time.monotonic() - t0, 3)
    rss = peak_rss_mb()
    lens = [sv.lengths[r] for r in sv.used]
    sample = {"limit": p.limit, "units_in": T, "units_taken": n} if p.limit is not None else None
    vers = dict(plan.engine_versions)
    loss_tok = sum(r["loss_tokens"] for r in tr1)
    sp = D.StepPlan(sv.used, p.epochs, p.records_per_step, p.seed)
    measures: dict[str, Any] = dict.fromkeys(checks.MEASURES)
    measures.update(
        {
            "sft.records": {
                "in": sv.n_in,
                "picked": picked,
                "too_long": len(sv.too_long),
                "used": len(sv.used),
                "dropped_tail": sp.dropped_tail,
                "bucket_share": D.bucket_share(sv),
            },
            "sft.records.render_trimmed": sv.trimmed,
            "sft.tokens": {
                "total": tokens_n,
                "loss": loss_tok,
                "response_share": round(loss_tok / tokens_n, 6) if tokens_n else None,
                "per_record": {
                    "p50": D.percentile(lens, 0.5),
                    "p90": D.percentile(lens, 0.9),
                    "max": max(lens) if lens else None,
                },
                "pack_fill": (plan.pack or {}).get("fill"),
            },
            "sft.tokens.boundary_straddle": sv.straddle,
            "sft.steps": {
                "T": T,
                "warmup": plan.warmup,
                "records_per_step": p.records_per_step,
                "run": n,
            },
            "sft.loss": {
                "first": c2["loss_first"],
                "last": tr1[-1]["loss"] if tr1 else None,
                "start_response_nll": c3.get("nll"),
            },
            "sft.lora": checks.lora_measure(plan, p),
            "sft.engine": {
                "torch": vers.get("torch"),
                "transformers": vers.get("transformers"),
                "attn_implementation": "sdpa",
                "flash_attn": False,
                "num_gpus": p.num_gpus,
                "dtype": checks.DTYPE,
                "fused_loss": p.memory.fused_loss,
                "activation_checkpointing": p.memory.activation_checkpointing,
                "determinism": r1.get("determinism"),
            },
            "sft.throughput": {
                "tok_s": tok_s,
                "mfu": mfu,
                "step_seconds_p50": _median(thr_secs),
            },
            "sft.preflight": pf_measure,
            "sft.plan": plan_doc,
            "sft.tokenizer_rule": plan.tok_rule,
            "sft.merge_roundtrip": mrt,
            "sft.sample": sample,
            "sft.test_knobs": test_knobs,
            "sft.wall_seconds": wall,
            "sft.peak_rss_mb": rss,
            "sft.ids_compare": None,  # 〔S-full〕 compare-ids 만
        }
    )
    if sample is not None:
        ins = [(plan.records_m, plan.records_dir), (plan.init_m, plan.init_dir)]
        measures["sft.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="걸음",
            wall=wall,
            peak=rss,
            base=base_rss,
            inputs_sample=any(M.is_sample_artifact(m, d) for m, d in ins),
            upstream=extrap.upstream_ratio(ins),
            own_wall=round(wall - eng_seconds + eng_seconds * T / max(1, n), 3),
        )
    w = M.ArtifactWriter(out, tool=TOOL, name=names["report"])
    report = {
        "checks": dict(verdict),
        "measures": {
            "sft.preflight": pf_measure,
            "sft.throughput": measures["sft.throughput"],
            "sft.loss": measures["sft.loss"],
            "memory_estimate_gb": est,
        },
        "inputs": inputs_of(p),
        "params_digest": checks.params_digest(p),
        "equipment": checks.equipment_of(p, plan),
    }
    write_json(w.path / "report.json", report)
    write_json(w.path / "plan.json", plan_doc)
    (w.path / RC.STATE_FP_FILE).write_bytes(
        RC.state_fp_bytes(fp_doc)
    )  # 〔C-fp〕 report.json 이 이름·sha256 으로 가리킴
    write_json(
        w.path / M.LOGS_DIR / PLAN_LOG_NAME,
        {
            "scope": "실행 열쇠 밖 값(재개 간격 resume_every_steps)·장비 상태(디스크 여유)에 기대는 계획 칸 — 측정값·plan.json 밖(sft.md §34 ②)",
            **plan_log,
            "disk": disk_log,
        },
    )
    write_json(
        w.path / M.LOGS_DIR / "step_seconds.json",
        {"scope": "1 회 학습 경로 걸음 시간(저장 제외)", "step_seconds": steps_secs},
    )
    flags = mfu_flags(mfu, p.mfu_report_below)
    write_json(w.path / M.LOGS_DIR / "preflight_flags.json", flags)
    body = checks.resolved_body(p, "report", "preflight")
    ignored = {kk: v for kk, v in p.model_dump(mode="json").items() if kk in checks.CACHE_IGNORE}
    _write_common(w.path, body, measures, bundle, argv, out, ignored, command="preflight")
    probs = checks.postcheck(w.path, "report", params=p, plan=plan)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    rights = rights_min(rights_of(plan.records_m), rights_of(plan.init_m))
    if p.chat_source is not None:
        rights = rights_min(rights, rights_of(plan.src_m))
    final = _commit(
        w, role="report", key=key, body=body, plan=plan, rights=rights, resumed_from=None
    )
    if test_knobs is None:
        keyindex.record(out, key, final)
    shutil.rmtree(partial, ignore_errors=True)
    shutil.rmtree(plan.tok_dir, ignore_errors=True)
    return {
        "report": final.relative_to(out).as_posix(),
        "cached": {"report": False},
        "screen_notes": [f["message"] for f in flags["flags"]],
    }


def mfu_flags(mfu: float | None, below: float | None) -> dict[str, Any]:
    """점검 ⑦ MFU 「낮음 — 원인 확인 필요」 표시(sft.md §11 ⑦ 〔판 4〕 — 판정 아님): 문턱 = 파라미터 mfu_report_below(cpt 와 같은 config 잎 · cache_ignore).
    logs/preflight_flags.json 과 끝 화면 한 줄에만 — report.json·measure 에는 MFU 값만(문턱이 산출 바이트를 바꾸지 않음). 문턱이 없으면(null) 표시 없음 ·
    MFU 를 재지 못했으면 표시하지 않음(⑦ 의 「MFU 를 재지 못함」 보고가 따로 있음)."""
    low = mfu is not None and below is not None and mfu < below
    return {
        "mfu": mfu,
        "mfu_report_below": below,
        "flags": (
            [
                {
                    "check": "⑦",
                    "kind": "mfu_low",
                    "message": f"점검 ⑦ MFU {mfu:.3g} 가 보고 문턱 {below} 보다 낮습니다 — 원인 확인 필요"
                    "(작은 걸음 묶음에 장이 많으면 통신이 이김 — sft.md §18)",
                }
            ]
            if low
            else []
        ),
        "note": "표시일 뿐 판정이 아님 — 문턱은 실행 열쇠 밖(cache_ignore)이라 report.json·measure 가 아니라 logs(sft.md §11 ⑦)",
    }


def inputs_of(p: Any) -> dict[str, Any]:
    """report.json inputs — records·init·chat_source content_id(지시 출발이면 chat_source = null)."""
    return {
        "records": p.records.content_id,
        "init": checks.init_cid(p),
        "chat_source": p.chat_source.content_id if p.chat_source is not None else None,
    }


def _plan_doc(
    p: Any, plan: checks.Plan, sv: D.Survey, k: int, tok_s: float | None, r1: dict[str, Any]
) -> dict[str, Any]:
    """학습 계획(sft.md §11 「학습 계획」 — plan.json = measure sft.plan): 쓰는 기록 N′ · 걸음 T · 예열·감쇠 걸음 · 경보 지점 걸음 · 재개 저장 간격 ·
    예상 장비 시간 · 기록 토큰 분포·응답 토큰 몫·묶음 채움률(전체 T 걸음)."""
    T = plan.steps_total
    sp = D.StepPlan(sv.used, p.epochs, p.records_per_step, p.seed)
    tot = loss = 0
    for s in range(1, T + 1):
        recs = sp.step_records(s)
        tot += sum(sv.lengths[r] for r in recs)
        loss += sum(sv.n_loss[r] for r in recs)
    fill = D.pack_stats(sp, sv.lengths, p.seq_len, p.num_gpus, T).get("fill")
    lens = [sv.lengths[r] for r in sv.used]
    ckp = r1.get("checkpointing") or {}
    save_s = _median(list(ckp.get("save_seconds") or []))
    exp_s = r1.get("export_seconds")
    step_s = _median(list((r1.get("step_seconds") or [])[1:]))
    saves = (T // p.resume_every_steps) if p.resume_every_steps else 0
    extra = (saves * (save_s or 0.0)) + (exp_s or 0.0)
    share = (extra / (T * step_s)) if step_s else None
    secs = (tot / tok_s * (1 + share)) if tok_s and share is not None else None
    return {
        "records": {"used": len(sv.used), "picked": len(sv.picked), "too_long": len(sv.too_long)},
        "steps_total": T,
        "records_per_step": p.records_per_step,
        "epochs": p.epochs,
        "warmup_steps": plan.warmup,
        "decay_steps": T - plan.warmup,
        "schedule": {"lr": p.lr, **p.schedule.model_dump(mode="json")},
        # 경보 지점(S4 — C 만): [{share, step = round(몫 × T)}] · 받지 않은 갈래는 null
        "alarm_points": (
            [{"share": x, "step": round(x * T)} for x in p.alarm_points]
            if p.alarm_points is not None
            else None
        ),
        "resume_every_steps": p.resume_every_steps,
        "resume_saves": saves,
        "tokens": {
            "total": tot,
            "loss": loss,
            "response_share": round(loss / tot, 6) if tot else None,
            "per_record": {
                "p50": D.percentile(lens, 0.5),
                "p90": D.percentile(lens, 0.9),
                "max": max(lens) if lens else None,
            },
            "pack_fill": fill,
        },
        "device_time": {
            "tokens": tot,
            "tokens_per_s": tok_s,
            "eval_save_share": round(share, 6) if share is not None else None,
            "eval_save_basis": {
                "save_seconds": save_s,
                "saves": saves,
                "export_seconds": exp_s,
                "step_seconds": step_s,
                # 점검 ⑨ (ⅰ) eval 동형 채점(cpt §15.38 ④-5·6): 이 점검이 probe 로 한 번 잼 → 같은 probe 의 학습 run 은 건너뜀(더하는 시간 0) ·
                # probe 없는 점검이면 학습 run 이 첫 걸음 전에 함(시간 미측정 — null)
                "eval_dtype_check": {
                    "preflight_seconds": r1.get("probe_eval_seconds"),
                    "training_seconds": 0.0 if r1.get("probe_eval_seconds") is not None else None,
                },
            },
            "seconds": round(secs, 1) if secs is not None else None,
            "hours": round(secs / 3600, 3) if secs is not None else None,
            "days": round(secs / 86400, 4) if secs is not None else None,
            "rule": "전체 학습 토큰 ÷ 실측 tok/s × (1 + 실측 저장 몫) — 저장 몫 = (재개 저장 수 × 저장 초 + 내보내기 초) ÷ (T × 걸음 초)",
        },
        "preflight": {"steps": plan.steps_run, "resume_from_step": k},
        # 〔판 2 — §42.19〕 출처별 길이·응답 토큰(학습 토크나이저 · 표집 뒤 쓴 기록 — 원천 칸 없음은 none 줄)
        "by_source": D.by_source(sv),
        # 걸음 분모 실현(같은 「바퀴」라도 걸음당 기록 수가 다르면 갱신량·응답 토큰 노출이 다름 — §42.19)
        "step_denominator": {
            "steps": T,
            "records_per_step": p.records_per_step,
            "epochs": p.epochs,
            "loss_tokens_total": loss,
            "loss_tokens_per_step_mean": round(loss / T, 3) if T else None,
        },
    }


# ══════════════════════════ 사후 검사 ══════════════════════════


def shape_problems(art: Path) -> list[str]:
    """preflight.shape(types.toml sft_preflight) — 두 파일만(공통 파일 밖), report.json·plan.json 키, inputs 칸(records·init content_id ·
    chat_source content_id 또는 null), checks 열쇠 ①…⑨ · 값 ∈ {pass, report}."""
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
    if isinstance(rep, dict):
        probs += state_fp_presence(art, rep, "sft.preflight", "⑤")
    if not isinstance(rep, dict) or sorted(rep) != sorted(REPORT_KEYS):
        probs.append(
            f"preflight.shape: report.json 키 {sorted(rep) if isinstance(rep, dict) else rep!r} ≠ {sorted(REPORT_KEYS)}"
        )
        return probs
    cid = re.compile(r"^merkle:sha256:[0-9a-f]{64}$")
    ins = rep.get("inputs") or {}
    ok_ins = (
        sorted(ins) == ["chat_source", "init", "records"]
        and all(isinstance(ins[x], str) and cid.match(ins[x]) for x in ("records", "init"))
        and (
            ins["chat_source"] is None
            or (isinstance(ins["chat_source"], str) and cid.match(ins["chat_source"]))
        )
    )
    if not ok_ins:
        probs.append(
            f"preflight.shape: inputs {ins!r} 가 {{records, init, chat_source}} content_id 꼴이 아님"
        )
    chk = rep.get("checks") or {}
    bad = {kk: v for kk, v in chk.items() if v not in ("pass", "report")}
    if bad or sorted(chk) != sorted(CHECK_IDS):
        probs.append(
            f"preflight.shape: checks 열쇠·값이 계약과 다름(값은 pass | report — fail 은 산출이 없음): {chk!r}"
        )
    eq = rep.get("equipment")
    # 〔판 2 — §42.5〕 kernel_determinism 은 기본값이 아닐 때만 있는 선택 칸(칸 없음 = bitwise)
    if not isinstance(eq, dict) or sorted(
        k for k in eq if k not in checks.PREFLIGHT_EQUIPMENT_OPTIONAL
    ) != sorted(checks.PREFLIGHT_EQUIPMENT):
        probs.append(
            f"preflight.shape: equipment 키가 {list(checks.PREFLIGHT_EQUIPMENT)}(+ 선택 {list(checks.PREFLIGHT_EQUIPMENT_OPTIONAL)}) 와 다름"
        )
    if not isinstance(pl, dict) or sorted(pl) != sorted(PLAN_KEYS):
        probs.append(
            f"preflight.shape: plan.json 키 {sorted(pl) if isinstance(pl, dict) else pl!r} ≠ {sorted(PLAN_KEYS)}"
        )
    return probs


def state_fp_presence(art: Path, rep: dict[str, Any], measure: str, cid: str) -> list[str]:
    """state-fp-1 산출 가름(cpt.md §15.54 ⑦-2 · D2-1166 ②): 재개 detail 에 state_fp 참조가 있으면 state_fp.json 필수 · 참조가 없는 옛 산출
    (C-fp 전 — 그대로 읽음)에는 그 파일이 있으면 안 됨."""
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


def recompute_problems(art: Path, p: Any, equipment: dict[str, Any] | None) -> list[str]:
    """sft.preflight_recompute — measure sft.preflight 의 점검별 측정값에서 판정을 judge 로 다시 내 report.json·measure 의 checks 와 같은지,
    fail 이 없는지, inputs·params_digest(·equipment — 실행 중 검사만, 단독 재검사는 입력 디렉터리를 다시 찾음)가 파라미터에서 다시 센 값과 같은지,
    plan.json = measure sft.plan 인지."""
    try:
        rep = json.loads((art / "report.json").read_text(encoding="utf-8"))
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"sft.preflight_recompute: 읽지 못함 — {e}"]
    pf = meas.get("sft.preflight") or {}
    detail = pf.get("detail")
    if not isinstance(detail, dict):
        return ["sft.preflight_recompute: measure sft.preflight.detail 이 없음"]
    verdict, _why = judge(detail, state_fp_doc=load_state_fp(art))
    probs = []
    if verdict != pf.get("checks") or verdict != rep.get("checks"):
        probs.append(
            f"sft.preflight_recompute: 다시 낸 판정 {verdict} ≠ measure {pf.get('checks')} · report.json {rep.get('checks')}"
        )
    if "fail" in verdict.values():
        probs.append(
            f"sft.preflight_recompute: 실패한 점검이 있는데 산출이 생김 {[kk for kk, v in verdict.items() if v == 'fail']}"
        )
    want: dict[str, Any] = {"inputs": inputs_of(p), "params_digest": checks.params_digest(p)}
    if equipment is not None:
        want["equipment"] = equipment
    for kk, v in want.items():
        if rep.get(kk) != v:
            probs.append(
                f"sft.preflight_recompute: report.json {kk} {rep.get(kk)!r} ≠ 다시 센 {v!r}"
            )
    pl = (
        json.loads((art / "plan.json").read_text(encoding="utf-8"))
        if (art / "plan.json").is_file()
        else {}
    )
    if pl != meas.get("sft.plan"):
        probs.append("sft.preflight_recompute: plan.json ≠ measure sft.plan")
    return probs
