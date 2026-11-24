# SPDX-License-Identifier: Apache-2.0
"""`ckpt gate` — 칸 ⑤ 장비 · ⑥ 라이선스와 관문 기록 gate.json(docs/tools/ckpt.md §13.4). torch 없이 돎(체크포인트·영수증 JSON 만 읽음).

⑤ 장비 식(정본은 이 칸 — config 주석은 여기를 가리킴): 학습 상태 = 저장 매개변수 × 16 바이트(16비트 가중치·기울기 2+2 + FP32 마스터 4 + Adam 두 상태 8,
optimizer_memory_saving = none 일 때) · 용량 = gpus × gpu_memory_gb × 10⁹ × (1 − headroom_share). 식이 판정하고 카드 한 장·옵티마이저 없는 실측으로 판정하지 않음.
v1 `tools/chat_vector_check.py:30-40`(저장 매개변수 기준)·조사 v1 1-7 「메모리는 저장 매개변수를 따름」을 고쳐 가져옴 — 원격 조회·카드 실측(`s07_screen/run.py:597-726`)은 가져오지 않음.
"""

from __future__ import annotations

import re
from typing import Any

from . import probes

GATE_CELLS = ("declaration", "import", "forward", "roundtrip", "equipment", "license")
#: 학습 상태 바이트 수 / 저장 매개변수 1개(optimizer_memory_saving = none)
STATE_BYTES_PER_PARAM = 16
GB = 10**9
_LICENSE_EXPR = re.compile(r"\b(OR|AND|WITH)\b", re.IGNORECASE)

TEXT_BASELINE_MOVE = (
    "학습 없이 기준점으로만 쓰려면 이름을 base_model.candidates 에서 baseline.matrix 로 옮깁니다"
)
TEXT_ROUNDTRIP = "이 도구 판에서는 이 후보를 쓸 수 없습니다(체크포인트를 올렸을 때 원래 모델과 같은 답을 내지 못함). 다른 후보를 고르거나, 저장소 이슈로 이 구조를 올립니다"


def cell(
    name: str, ok: bool | None, reason: str, values: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"cell": name, "ok": ok, "reason": reason, "values": values or {}}


def equipment_cell(
    params_text: int | None,
    gpus: int,
    gpu_memory_gb: float,
    headroom_share: float | None,
    saving: str,
) -> dict[str, Any]:
    """⑤ 장비 — 식이 판정. headroom_share 가 없으면 ok = null(기준 미정 — 실패와 구분)."""
    if params_text is None:
        return cell(
            "equipment",
            None,
            "체크포인트에 저장 매개변수 수(text_body.params_text) 기록이 없어 잴 수 없음",
        )
    state = params_text * STATE_BYTES_PER_PARAM
    values: dict[str, Any] = {
        "params_text": params_text,
        "state_gb": state / GB,
        "gpus": gpus,
        "gpu_memory_gb": gpu_memory_gb,
        "headroom_share": headroom_share,
        "optimizer_memory_saving": saving,
    }
    if headroom_share is None:
        return cell(
            "equipment", None, "기준 미정 — config compute.train_memory_headroom_share", values
        )
    capacity = gpus * gpu_memory_gb * GB * (1 - headroom_share)
    values["capacity_gb"] = capacity / GB
    values["margin_gb"] = (capacity - state) / GB
    if state <= capacity:
        return cell("equipment", True, "", values)
    return cell(
        "equipment",
        False,
        f"지금 장비(compute.gpus × gpu_memory_gb = {gpus} × {gpu_memory_gb:g} GB)로는 전체 파라미터 학습이 들어가지 않습니다"
        f"(필요 {state / GB:.1f} GB > 용량 {capacity / GB:.1f} GB) — {TEXT_BASELINE_MOVE}, 아니면 장비 값을 바꾼 뒤 다시",
        values,
    )


def license_cell(declared: str | None, card: str | None, allowed: list[str]) -> dict[str, Any]:
    """⑥ 라이선스 — 체크포인트의 declaration.license(SPDX 이름 하나)를 허용 목록과, 그리고 모델 카드와 대조."""
    values: dict[str, Any] = {"declared": declared, "card": card, "allowed": list(allowed)}
    if not declared:
        return cell(
            "license",
            False,
            "등록부 license 선언이 비어 있습니다 — config base_model.models.<이름>.license 를 적고 model_import 부터 다시",
            values,
        )
    if _LICENSE_EXPR.search(declared):
        return cell(
            "license",
            False,
            f"라이선스 식({declared})은 사람 확인 — 단일 이름으로 적거나 이 후보를 뺌",
            values,
        )
    allowed_lc = {a.lower() for a in allowed}
    if declared.lower() not in allowed_lc:
        return cell(
            "license",
            False,
            f"{declared} 는 학습 후보로 허용된 라이선스가 아닙니다(허용 범위: config base_model.training_licenses). {TEXT_BASELINE_MOVE}",
            values,
        )
    if card is None:
        return cell("license", True, "알림: 카드에 라이선스 칸 없음 — 선언으로 판정", values)
    if card.lower() == declared.lower():
        return cell("license", True, "", values)
    if card.lower() in allowed_lc:
        return cell(
            "license",
            False,
            f"등록부 선언({declared})과 고정한 revision 의 모델 카드({card})가 다릅니다 — 카드를 확인해 선언을 고칩니다",
            values,
        )
    return cell(
        "license",
        False,
        f"모델 카드의 라이선스({card})가 허용 목록 밖입니다 — 학습 후보로 쓸 수 없습니다. 기준점으로만 쓰려면 이름을 base_model.candidates 에서 baseline.matrix 로 옮깁니다",
        values,
    )


def _carried_cells(meta: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    """칸 ①~④ — 체크포인트의 declaration·text_body·roundtrip 을 옮김(값에서 다시 판정)."""
    decl, body, rt = meta.get("declaration"), meta.get("text_body"), meta.get("roundtrip")
    out = []
    out.append(
        cell("declaration", True, "", dict(decl))
        if isinstance(decl, dict)
        else cell(
            "declaration",
            None,
            "체크포인트에 declaration 기록이 없음 — 이 체크포인트는 반입 관문(model_import) 이전 판",
        )
    )
    out.append(
        cell("import", True, "", dict(body))
        if isinstance(body, dict)
        else cell(
            "import",
            None,
            "체크포인트에 text_body 기록이 없음 — 이 체크포인트는 반입 관문(model_import) 이전 판",
        )
    )
    if not isinstance(rt, dict):
        out.append(cell("forward", None, "체크포인트에 roundtrip 기록이 없음"))
        out.append(cell("roundtrip", None, "체크포인트에 roundtrip 기록이 없음"))
        return out
    diff, tol = rt.get("max_ref_diff"), rt.get("tol_ref")
    fwd_vals = {"max_ref_diff": diff, "tol_ref": tol, "probes": rt.get("probes")}
    if isinstance(diff, (int, float)) and isinstance(tol, (int, float)):
        out.append(
            cell("forward", True, "", fwd_vals)
            if diff <= tol
            else cell(
                "forward",
                False,
                f"참조 대조 최대 차이 {diff:.3e} > {tol:.3e}. {TEXT_ROUNDTRIP}",
                fwd_vals,
            )
        )
    else:
        out.append(cell("forward", None, "참조 대조 값(max_ref_diff·tol_ref)이 없음", fwd_vals))
    ratio, exact = rt.get("nll_ratio"), rt.get("reload_exact")
    rt_vals = {"reload_exact": exact, "nll_ratio": ratio, "nll_ratio_max": probes.NLL_RATIO_MAX}
    # 봉인 예외(D2-0675): 반입이 판정 제외 사유를 적었고 지시 모델(등록부 kind)이며 ③-a 기록이 통과면 손실 범위는 기록만
    exempt = probes.NLL_EXEMPT_KEY in rt and probes.nll_exempt(kind, diff, tol)
    if exempt:
        rt_vals[probes.NLL_EXEMPT_KEY] = rt[probes.NLL_EXEMPT_KEY]
    if (
        exact is True
        and isinstance(ratio, (int, float))
        and (ratio < probes.NLL_RATIO_MAX or exempt)
    ):
        out.append(cell("roundtrip", True, "", rt_vals))
    elif isinstance(ratio, (int, float)) and exact in (True, False):
        out.append(cell("roundtrip", False, TEXT_ROUNDTRIP, rt_vals))
    else:
        out.append(cell("roundtrip", None, "왕복 값(reload_exact·nll_ratio)이 없음", rt_vals))
    return out


def gate_pass(cells: list[dict[str, Any]]) -> bool | None:
    """모든 칸 ok 이면 true, 하나라도 false 면 false, false 없이 null 이 있으면 null."""
    oks = [c["ok"] for c in cells]
    if any(o is False for o in oks):
        return False
    return None if any(o is None for o in oks) else True


def build_gate(
    *,
    name: str,
    use: str,
    meta: dict[str, Any],
    receipt: dict[str, Any],
    gpus: int,
    gpu_memory_gb: float,
    headroom_share: float | None,
    saving: str,
    allowed_licenses: list[str],
    kind: str | None = None,
) -> dict[str, Any]:
    body = meta.get("text_body")
    params_text = body.get("params_text") if isinstance(body, dict) else None
    decl = meta.get("declaration")
    declared = decl.get("license") if isinstance(decl, dict) else None
    cells = [
        *_carried_cells(meta, kind),
        equipment_cell(
            params_text if isinstance(params_text, int) else None,
            gpus,
            gpu_memory_gb,
            headroom_share,
            saving,
        ),
        license_cell(declared, (receipt.get("card") or {}).get("license"), allowed_licenses),
    ]
    return {"name": name, "use": use, "cells": cells, "pass": gate_pass(cells)}
