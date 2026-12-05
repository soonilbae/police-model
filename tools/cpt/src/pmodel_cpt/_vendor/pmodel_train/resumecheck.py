# vendored from: packages/pmodel-train/src/pmodel_train/resumecheck.py
# sha256: b524996883046beef7a265baf75a0c46b28c81d08be3dc46838bf2046a001854
# SPDX-License-Identifier: Apache-2.0
"""출발 전 점검의 재개 대조 판정 — cpt 점검 ④ · sft 점검 ⑤ 가 같이 쓰는 한 몸(tr-11 — cpt.md §15.54 · sft.md §42.36).

판정 겹(체제마다 — 아래 `regime_of`):
- **state_fp**(모든 체제): 저장 직후 대 되살린 직후 상태 지문(state.STATE_FP_ID)이 순위마다 같음 — 문턱 없음.
- 한 장 결정 조건(`bytes`): 비교 걸음 전부 손실·기울기 노름·학습률 바이트 같음(이후 걸음까지 — 리뷰 235301Z ⑥).
- 그 밖: (ㄱ) 재개 첫 걸음 k+1 손실 상대 ≤ 1e-4 — 비교 값은 **끊지 않은** 1 회의 값이어야 함(1 회가 부분 산출 상태에서 이어 왔으면
  실패 — 리뷰 235301Z ①) · (ㄴ) 토큰 수 같음 · 학습률 상대 ≤ 1e-6 · (ㄷ) 이후 걸음 k+2…n 손실 상대 ≤ 1e-2 — **판정하는 체제에서만**
  (전체 파라미터 + 장 수 ≥ 2 인 사전학습 점검은 보고만 — `later_steps_judged: false`, 실패 사유 목록에 넣지 않음 · D2-1162 ①②).

산출에 남기는 재판정 재료(D2-1162 ③): 두 run 의 걸음별 원값(손실·자르기 전 기울기 노름·학습률 — float64 16진 비트열 `float.hex` 와
dtype 이름 함께) · 양쪽 순위별 지문 요약 · judged_by · 체제. `resume_recheck` 는 이 칸들만으로 판정을 다시 내고, 칸 하나라도 없으면 실패.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .state import STATE_FP_ID, compare_state_fp, read_state_fp

RESUME_FIRST_STEP_TOL = 1e-4  # (ㄱ) 재개 첫 걸음 손실 — 되살린 상태의 순전파
RESUME_LR_TOL = 1e-6  # (ㄴ) 모든 비교 걸음 학습률(토큰 수는 같음)
RESUME_LATER_TOL = 1e-2  # (ㄷ) 이후 걸음 손실 — 판정하는 체제에서만
#: 걸음별 원값 칸(두 run 마다) — 16진 비트열로도 저장
RAW_FIELDS = ("loss", "grad_norm", "lr")
RAW_DTYPE = "float64"  # trace 의 값은 파이썬 float(IEEE 754 binary64)
#: 재판정 필수 칸(D2-1162 ③) — 하나라도 없으면 재판정 실패
RECHECK_REQUIRED = (
    "state_fp",
    "per_step",
    "judged_by",
    "regime",
    "first_step_uninterrupted",
    "resume_step",
    "steps_compared",
)
REGIMES = ("bytes", "later_judged", "later_report")
HEAD_NOTE = "값은 모두 두 run 사이 상대 차"
LATER_REPORT_NOTE = "잡음 크기 참고(판정 아님 — cpt.md §15.54)"


UNINTERRUPTED = "uninterrupted"
#: 〔D2-1166 ①〕 이후 걸음 손실 「보고만」 체제의 장 수 — 실측 근거(D2-1157)가 있는 8장 전체 파라미터 사전학습뿐(2·4장은 판정 유지)
LATER_REPORT_GPUS = 8
#: 〔§15.54 ⑦-2 · D2-1166 ②〕 점검 산출의 지문 내용 파일 — report.json detail 은 이 파일을 이름·sha256 으로 가리킴
STATE_FP_FILE = "state_fp.json"


def state_fp_bytes(doc: dict[str, Any]) -> bytes:
    """state_fp.json 의 바이트(정규 JSON — 열쇠 정렬 · 줄바꿈 하나). 도구가 쓰고 재판정이 sha256 을 다시 셈."""
    import json  # noqa: PLC0415

    return (json.dumps(doc, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode(
        "utf-8"
    )


def state_fp_sha256(doc: dict[str, Any]) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(state_fp_bytes(doc)).hexdigest()


def collect_state_fp(fp_root: Path, k: int, world: int) -> dict[str, Any]:
    """지문 모음(§15.54 ⑦-2 의 내용 꼴) — 저장 쪽(1 회가 상태 k 를 쓴 직후)·되살린 쪽(2 회가 되살린 직후) 순위 파일 전부(항목별 해시 포함)를
    {rule, step, world, saved{rank<r>: 지문}, restored{rank<r>: 지문}, problems} 로. 한쪽 순위 하나라도 없으면 problems 에 남음."""
    saved = read_state_fp(fp_root, k, "saved")
    restored = read_state_fp(fp_root, k, "restored")
    return {
        "rule": STATE_FP_ID,
        "step": k,
        "world": world,
        "saved": {f"rank{r}": d for r, d in sorted(saved.items())},
        "restored": {f"rank{r}": d for r, d in sorted(restored.items())},
        "problems": compare_state_fp(saved, restored),
    }


def reference_first_step(
    a: list[dict[str, Any]], k: int, restarted_at_step: int | None, attempt: str | None
) -> dict[str, Any]:
    """첫 걸음 대조값(§15.54 ⑦-1) — 상태 k 를 저장한 1 회가 중단 없이 계산한 걸음 k+1 손실. 1 회가 부분 산출 상태(걸음 k 이하)에서
    이어 왔으면 saved_by = resumed(대조값 없음 — 판정 실패)."""
    row = next((r for r in a if r.get("step") == k + 1), None)
    loss = row.get("loss") if row else None
    ok = restarted_at_step is None or restarted_at_step >= k + 1
    return {
        "step": k + 1,
        "loss": loss,
        "loss_hex": float(loss).hex() if isinstance(loss, (int, float)) else None,
        "saved_by": UNINTERRUPTED if ok and loss is not None else "resumed",
        "restarted_at_step": restarted_at_step,
        "attempt": attempt,
    }


def _ref_ok(ref: Any, rows: dict[int, dict[str, Any]], k: int) -> bool:
    """대조값이 중단 없는 값이고 1 회의 걸음 k+1 원값(16진)과 같은지."""
    if (
        not isinstance(ref, dict)
        or ref.get("saved_by") != UNINTERRUPTED
        or ref.get("step") != k + 1
    ):
        return False
    run = (rows.get(k + 1) or {}).get("run") or {}
    return bool(ref.get("loss_hex")) and ref.get("loss_hex") == (run.get("hex") or {}).get("loss")


def _rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-12)


def regime_of(
    *, exact: bool, training_method: str, num_gpus: int, later_report_allowed: bool
) -> dict[str, Any]:
    """체제 판별(D2-1166 ① — D2-1162 ① 정정): exact(한 장 + 결정 조건 + 손잡이 꺼짐) → bytes · 전체 파라미터 + 8장 + 그 도구가 보고만을 허용
    (사전학습 점검) → later_report · 그 밖(2·4장 전체 · 여러 장 LoRA · 한 장 + nondeterministic 손잡이 · sft) → later_judged."""
    if exact:
        name = "bytes"
    elif later_report_allowed and training_method == "full" and num_gpus == LATER_REPORT_GPUS:
        name = "later_report"
    else:
        name = "later_judged"
    return {
        "name": name,
        "training_method": training_method,
        "num_gpus": num_gpus,
        "later_steps_judged": name != "later_report",
        "rule": "한 장 결정 조건 = 바이트 · 전체 파라미터 8장(사전학습) = 이후 걸음 보고만 · 그 밖 = 이후 걸음 ≤ 1e-2",
    }


def _raw(x: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {f: x.get(f) for f in RAW_FIELDS}
    out["tokens"] = x.get("tokens")
    out["hex"] = {
        f: float(x[f]).hex() if isinstance(x.get(f), (int, float)) else None for f in RAW_FIELDS
    }
    out["dtype"] = RAW_DTYPE
    return out


def tolerances(tol: dict[str, float] | None = None) -> dict[str, float]:
    """문턱 셋 — 도구가 자기 별칭 상수를 부를 때마다 넘김(규칙을 끈 사본을 시험이 잡을 수 있게). 없으면 정본 상수."""
    t = {
        "first_step": RESUME_FIRST_STEP_TOL,
        "later_steps": RESUME_LATER_TOL,
        "lr": RESUME_LR_TOL,
    }
    return {**t, **(tol or {})}


def _lr_rel(y: float, x: float) -> float | None:
    if x:
        return _rel(y, x)
    return 0.0 if y == x else None


def _judge_rows(
    rows: dict[int, dict[str, Any]],
    steps: list[int],
    k: int,
    regime: dict[str, Any],
    first_uninterrupted: Any,
    tol: dict[str, float],
) -> tuple[list[str], dict[str, Any]]:
    """걸음별 원값(run·resumed)으로 손실·학습률·토큰 겹을 냄 → (걸린 겹, 셈 값). run 과 resume_recheck 가 같이 씀."""
    failed: list[str] = []
    rels: dict[int, dict[str, Any]] = {}
    missing = False
    for s in steps:
        v = rows.get(s)
        if not v or not v.get("run") or not v.get("resumed"):
            missing = True
            continue
        x, y = v["run"], v["resumed"]
        try:
            xs = {f: float.fromhex(x["hex"][f]) for f in RAW_FIELDS}
            ys = {f: float.fromhex(y["hex"][f]) for f in RAW_FIELDS}
        except (KeyError, TypeError, ValueError):
            missing = True
            continue
        rels[s] = {
            "rel": _rel(ys["loss"], xs["loss"]),
            "grad_norm_rel": _rel(ys["grad_norm"], xs["grad_norm"]),
            "lr_rel": _lr_rel(ys["lr"], xs["lr"]),
            "bytes_same": all(x["hex"][f] == y["hex"][f] for f in RAW_FIELDS),
            "tokens_same": (x.get("tokens") == y.get("tokens"))
            if x.get("tokens") is not None and y.get("tokens") is not None
            else None,
        }
    name = regime.get("name")
    first = rels.get(k + 1)
    if first_uninterrupted is not True:
        failed.append("first_step")
    if name == "bytes":
        if missing or any(not r["bytes_same"] for r in rels.values()):
            failed.append("bytes")
    else:
        if (first is None or first["rel"] > tol["first_step"]) and "first_step" not in failed:
            failed.append("first_step")
        if missing or any(r["tokens_same"] is not True for r in rels.values()):
            failed.append("tokens")
        if any(r["lr_rel"] is None or r["lr_rel"] > tol["lr"] for r in rels.values()):
            failed.append("lr")
        if regime.get("later_steps_judged") is True and any(
            r["rel"] > tol["later_steps"] for s, r in rels.items() if s >= k + 2
        ):
            failed.append("later_steps")
    return failed, {"rels": rels, "missing": missing}


def resume_check(
    a: list[dict[str, Any]],
    b: list[dict[str, Any]],
    k: int,
    n: int,
    *,
    regime: dict[str, Any],
    state_fp: dict[str, Any] | None,
    restarted_at_step: int | None,
    tol: dict[str, float] | None = None,
    attempt: str | None = None,
) -> dict[str, Any]:
    """재개 대조 detail — a = 1 회(끊지 않음 · 상태 k 를 씀) trace · b = 2 회(상태 k 에서 재개) trace · state_fp = {saved{순위: 요약}, restored{…},
    problems}(도구가 지문 파일을 모아 `state.compare_state_fp` 로 비교한 것 — None = 지문을 모으지 못함). restarted_at_step = 1 회가 부분 산출의
    상태에서 이어 온 걸음(없으면 None) — k 이하에서 이었으면 1 회의 걸음 k+1 값은 끊지 않은 값이 아님."""
    ra = {r["step"]: r for r in a}
    rb = {r["step"]: r for r in b}
    steps = list(range(k + 1, n + 1))
    rows: dict[int, dict[str, Any]] = {}
    probs: list[str] = []
    for s in steps:
        x, y = ra.get(s), rb.get(s)
        if x is None or y is None:
            probs.append(f"걸음 {s} 의 trace 줄이 없음")
            continue
        rows[s] = {"run": _raw(x), "resumed": _raw(y)}
    ref = reference_first_step(a, k, restarted_at_step, attempt)
    first_uninterrupted = _ref_ok(ref, rows, k)
    t = tolerances(tol)
    failed, got = _judge_rows(rows, steps, k, regime, first_uninterrupted, t)
    fp = state_fp if isinstance(state_fp, dict) else {"saved": {}, "restored": {}}
    doc = {
        "rule": STATE_FP_ID,
        "step": fp.get("step", k),
        "world": fp.get("world"),
        "saved": fp.get("saved") or {},
        "restored": fp.get("restored") or {},
        "reference_first_step": ref,
    }
    fp_probs = list(fp.get("problems") or []) if state_fp is not None else ["지문을 모으지 못함"]
    if fp_probs:
        failed.insert(0, "state_fp")
    per_step: dict[str, dict[str, Any]] = {}
    for s, v in rows.items():
        r = got["rels"].get(s) or {}
        per_step[str(s)] = {
            "run": v["run"],
            "resumed": v["resumed"],
            # 옛 칸 이름 그대로(보고 — 판정은 위 원값에서 다시 셈)
            "loss_run": v["run"]["loss"],
            "loss_resumed": v["resumed"]["loss"],
            "rel": r.get("rel"),
            "grad_norm_rel": r.get("grad_norm_rel"),
            "lr_same": v["run"]["lr"] == v["resumed"]["lr"],
            "lr_rel": r.get("lr_rel"),
            "tokens_same": r.get("tokens_same"),
            "bytes_same": r.get("bytes_same"),
        }
    later = [v["rel"] for st, v in per_step.items() if int(st) >= k + 2 and v["rel"] is not None]
    name = regime["name"]
    note = None
    if name == "later_report":
        note = (
            f"이후 걸음(k+2…n) 손실 차 최댓값 {max(later):.3g} — {LATER_REPORT_NOTE}"
            if later
            else f"이후 걸음 없음 — {LATER_REPORT_NOTE}"
        )
    if failed:
        each = " · ".join(
            f"걸음 {st} 손실 차 {_fmt(v['rel'])}(기울기 노름 차 {_fmt(v['grad_norm_rel'])} · 토큰 같음 {v['tokens_same']} · 학습률 차 {_fmt(v['lr_rel'])})"
            + (f" — {LATER_REPORT_NOTE}" if name == "later_report" and int(st) >= k + 2 else "")
            for st, v in per_step.items()
        )
        probs.append(
            f"재개한 학습이 끊지 않은 학습과 다름 — 걸린 겹 {failed}(판정 조건 — {_rules(regime, t)}) · {HEAD_NOTE}: {each} — {_hint(failed, fp_probs, first_uninterrupted, restarted_at_step, k)}"
        )
    return {
        "resume_step": k,
        "steps_compared": steps,
        "mode": "bytes" if name == "bytes" else "tolerance",
        "regime": regime,
        "later_steps_judged": regime["later_steps_judged"],
        "max_rel_diff": max(
            [v["rel"] for v in per_step.values() if v["rel"] is not None], default=None
        ),
        "first_step_rel": per_step.get(str(k + 1), {}).get("rel"),
        "first_step_uninterrupted": first_uninterrupted,
        "restarted_at_step": restarted_at_step,
        "judged_by": failed or None,
        "per_step": per_step,
        "values_note": HEAD_NOTE,
        "later_steps_note": note,
        "tolerance": t,
        # 〔§15.54 ⑦-2〕 내용 꼴 그대로(rule·step·world·saved{rank<r>}·restored{rank<r>}·reference_first_step) — 지금은 report.json 안
        # 〔§15.54 ⑦-2 · D2-1166 ②〕 지문은 산출의 state_fp.json(아래 _state_fp_doc — 도구가 꺼내 씀)에 · detail 은 그 파일을 가리킴
        "state_fp": {
            "rule": STATE_FP_ID,
            "file": STATE_FP_FILE,
            "sha256": state_fp_sha256(doc),
            "step": doc["step"],
            "world": doc["world"],
            "problems": fp_probs,
            "ok": not fp_probs,
        },
        "problems": probs,
        "_state_fp_doc": doc,
    }


def _fmt(v: Any) -> str:
    return f"{v:.3g}" if isinstance(v, (int, float)) else str(v)


def _rules(regime: dict[str, Any], t: dict[str, float]) -> str:
    if regime["name"] == "bytes":
        return "지문 같음 · 비교 걸음 전부 바이트 같음"
    later = (
        f"이후 걸음 ≤ {t['later_steps']}" if regime["later_steps_judged"] else "이후 걸음은 보고만"
    )
    return (
        f"지문 같음 · 첫 걸음 ≤ {t['first_step']} · 학습률 차 ≤ {t['lr']} · 토큰 수 같음 · {later}"
    )


def _hint(
    failed: list[str], fp_probs: list[str], uninterrupted: bool, restarted: int | None, k: int
) -> str:
    out = []
    if "state_fp" in failed:
        out.append("저장 직후와 되살린 직후 상태가 다름: " + " · ".join(fp_probs))
    if not uninterrupted:
        out.append(
            "중단 없는 대조값 없음 — "
            + (
                f"1 회가 부분 산출의 상태(걸음 {restarted})에서 이어 옴"
                if restarted is not None
                else f"1 회의 걸음 {k + 1} 값이 없음"
            )
            + " · 부분 산출을 지우고 새 대조 실행"
        )
    elif "first_step" in failed:
        out.append(
            "재개 첫 걸음은 되살린 상태의 순전파라 같아야 함 — 되살린 가중치·자료 순서·난수 확인"
        )
    if {"tokens", "lr"} & set(failed):
        out.append("자료 순서·학습률 일정 복원 확인")
    if "bytes" in failed:
        out.append("한 장 결정 조건은 바이트 같아야 함")
    if "later_steps" in failed:
        out.append("역전파 비결정 몫이 허용을 넘음 — 최적화기 상태 복원 확인 · 문턱은 결정 뒤에만")
    return " · ".join(out)


def resume_recheck(
    c: dict[str, Any],
    *,
    later_report_allowed: bool,
    tol: dict[str, float] | None = None,
    fp_doc: dict[str, Any] | None = None,
) -> list[str]:
    """산출 재료로 판정을 다시 냄(D2-1162 ③ · §15.54 ⑦ 보완) — c = report.json 의 재개 detail(두 run 원값 · judged_by · 체제 · state_fp 참조),
    fp_doc = 같은 산출의 state_fp.json(양쪽 순위별 지문 · 이름별 해시 · reference_first_step). 둘 가운데 하나라도 없거나 필수 칸이 없으면
    「fields:<칸>」 · 참조 sha256 ≠ 문서 · 지문 다시 비교 · 걸음별 16진 원값에서 다시 셈 · 다시 낸 겹 ≠ judged_by 면 「judged_by」. 빈 목록 = 통과와 일치."""
    miss = [f for f in RECHECK_REQUIRED if f not in c]
    ptr = c.get("state_fp")
    if (
        not isinstance(ptr, dict)
        or ptr.get("rule") != STATE_FP_ID
        or ptr.get("file") != STATE_FP_FILE
        or not ptr.get("sha256")
    ):
        miss.append("state_fp(rule·file·sha256)")
    fp = fp_doc
    if not isinstance(fp, dict):
        miss.append(STATE_FP_FILE)
    elif fp.get("rule") != STATE_FP_ID or not all(
        x in fp for x in ("step", "world", "saved", "restored", "reference_first_step")
    ):
        miss.append(f"{STATE_FP_FILE}(rule·step·world·saved·restored·reference_first_step)")
    reg = c.get("regime")
    if (
        not isinstance(reg, dict)
        or reg.get("name") not in REGIMES
        or not isinstance(reg.get("later_steps_judged"), bool)
    ):
        miss.append("regime.name·later_steps_judged")
    if miss:
        return [f"fields:{m}" for m in dict.fromkeys(miss)]
    try:
        k = int(c["resume_step"])
        steps = [int(s) for s in c["steps_compared"]]
        per = c["per_step"] if isinstance(c["per_step"], dict) else {}
        rows = {int(s): v for s, v in per.items() if isinstance(v, dict)}
    except (TypeError, ValueError):
        return ["fields:per_step"]
    if not steps:
        return ["fields:steps_compared"]
    # 체제 이름이 학습 방식·장 수·도구의 허용(사전학습만 보고만)과 맞는지 — 「보고만」을 손으로 붙이는 위조를 잡음
    want = regime_of(
        exact=reg["name"] == "bytes",
        training_method=str(reg.get("training_method")),
        num_gpus=int(reg.get("num_gpus") or 0),
        later_report_allowed=later_report_allowed,
    )
    failed_regime = (
        ["regime"]
        if want["name"] != reg["name"]
        or want["later_steps_judged"] != reg["later_steps_judged"]
        or (reg["name"] == "bytes" and reg.get("num_gpus") != 1)
        else []
    )
    assert isinstance(fp, dict) and isinstance(ptr, dict)
    if state_fp_sha256(fp) != ptr["sha256"] or fp.get("step") != k:
        failed_regime.append("state_fp_ref")
    # 첫 걸음 대조값은 보존된 reference_first_step 에서 다시 냄(보고 칸 first_step_uninterrupted 를 믿지 않음)
    ref_ok = _ref_ok(fp.get("reference_first_step"), rows, k)
    failed, got = _judge_rows(rows, steps, k, reg, ref_ok, tolerances(tol))
    if ref_ok != c.get("first_step_uninterrupted"):
        failed_regime.append("first_step_uninterrupted")
    if compare_state_fp(fp["saved"], fp["restored"]):
        failed.insert(0, "state_fp")
    stored = c.get("judged_by") or []
    out = failed_regime + failed
    # 사람이 보는 10진·파생 칸이 16진 원값에서 다시 센 값과 같은지(파생 칸만 손으로 고친 위조를 잡음)
    if _derived_mismatch(rows, got["rels"]):
        out.append("per_step")
    if sorted(failed) != sorted(stored):
        out.append("judged_by")
    return out


def _derived_mismatch(rows: dict[int, dict[str, Any]], rels: dict[int, dict[str, Any]]) -> bool:
    for s, v in rows.items():
        r = rels.get(s)
        if r is None:
            continue
        try:
            raw = {
                side: {f: float.fromhex(v[side]["hex"][f]) for f in RAW_FIELDS}
                for side in ("run", "resumed")
            }
        except (KeyError, TypeError, ValueError):
            return True
        want = {
            "loss_run": raw["run"]["loss"],
            "loss_resumed": raw["resumed"]["loss"],
            "rel": r["rel"],
            "grad_norm_rel": r["grad_norm_rel"],
            "lr_rel": r["lr_rel"],
            "lr_same": raw["run"]["lr"] == raw["resumed"]["lr"],
            "tokens_same": r["tokens_same"],
            "bytes_same": r["bytes_same"],
        }
        if any(v.get(kk) != vv for kk, vv in want.items()):
            return True
        for side in ("run", "resumed"):
            if any(v[side].get(f) != raw[side][f] for f in RAW_FIELDS):
                return True
    return False
