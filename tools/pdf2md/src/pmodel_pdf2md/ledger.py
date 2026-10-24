# SPDX-License-Identifier: Apache-2.0
"""손실 장부(docs/tools/pdf2md.md §4) — measure `pdf2md.ledger` 와 보존식 ①~③(`pdf2md.ledger_closure`).

파일·쪽마다의 사유는 레코드(triage·failure·pages_excluded)가 정본이고 장부는 그 합이다. 장부는 레코드와 고르기 수만으로
다시 셀 수 있어야 한다(postcheck 가 산출물 레코드에서 다시 세어 measure 와 대조).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from .model import failure_head

LEDGER_KEYS = (
    "rows_in",
    "rows_not_routed",
    "files_selected",
    "files_sampled_out",
    "files_limited_out",
    "files_converted",
    "files_excluded",
    "files_failed",
    "files_pages_unknown",
    "pages_total",
    "pages_kept",
    "pages_excluded",
    "pages_blank",
)


def build(
    records: Iterable[Mapping[str, Any]],
    *,
    rows_in: int,
    rows_not_routed: int,
    files_selected: int,
    files_sampled_out: int,
    files_limited_out: int,
    pages_blank: int,
) -> dict[str, Any]:
    """레코드 → 장부. pages_blank = 남은 쪽 중 빈 쪽(B) 수 — 쪽 판정 기록에서(레코드에 쪽 분류가 없으므로 run 이 셈)."""
    excl: Counter = Counter()
    failed: Counter = Counter()
    pexcl: Counter = Counter()
    converted = pages_total = pages_kept = unknown = 0
    for r in records:
        reason = r["triage"]["exclude_reason"]
        if reason is None:
            converted += 1
        else:
            excl[reason] += 1
        if r.get("failure"):
            failed[failure_head(r["failure"]["code"])] += 1
        if (
            r.get("pages_total") is None
        ):  # 열지 못함·암호·엔진 실패·그림 — 쪽 수를 모름(0 이 아님, D2-0183 ⑯)
            unknown += 1
        else:
            pages_total += r["pages_total"]
        pages_kept += len(r.get("page_map") or [])
        for e in r.get("pages_excluded") or []:
            pexcl[e["reason"]] += 1
    return {
        "rows_in": rows_in,
        "rows_not_routed": rows_not_routed,
        "files_selected": files_selected,
        "files_sampled_out": files_sampled_out,
        "files_limited_out": files_limited_out,
        "files_converted": converted,
        "files_excluded": dict(sorted(excl.items())),
        "files_failed": dict(sorted(failed.items())),
        "files_pages_unknown": unknown,
        "pages_total": pages_total,
        "pages_kept": pages_kept,
        "pages_excluded": dict(sorted(pexcl.items())),
        "pages_blank": pages_blank,
    }


def closure_problems(ledger: Mapping[str, Any], n_records: int) -> list[str]:
    """보존식 ①~③. 빈 목록 = 맞음."""
    lg = ledger
    out: list[str] = []
    if missing := [k for k in LEDGER_KEYS if k not in lg]:
        return [f"장부에 칸이 없음: {missing}"]
    if lg["rows_in"] != lg["rows_not_routed"] + lg["files_selected"]:
        out.append(
            f"① rows_in {lg['rows_in']} ≠ rows_not_routed {lg['rows_not_routed']} + files_selected {lg['files_selected']}"
        )
    if lg["files_selected"] != lg["files_sampled_out"] + lg["files_limited_out"] + n_records:
        out.append(
            f"② files_selected {lg['files_selected']} ≠ sampled_out {lg['files_sampled_out']} + limited_out "
            f"{lg['files_limited_out']} + 레코드 {n_records}"
        )
    excl = sum(lg["files_excluded"].values())
    if n_records != lg["files_converted"] + excl:
        out.append(
            f"② 레코드 {n_records} ≠ files_converted {lg['files_converted']} + Σ files_excluded {excl}"
        )
    failed = sum(lg["files_failed"].values())
    fail_reasons = sum(
        v
        for k, v in lg["files_excluded"].items()
        if k in ("conversion_error", "conversion_timeout", "encrypted")
    )
    if failed != fail_reasons:
        out.append(
            f"② Σ files_failed {failed} ≠ 실패 사유(conversion_error·conversion_timeout·encrypted) 파일 {fail_reasons}"
        )
    pex = sum(lg["pages_excluded"].values())
    if lg["pages_total"] != lg["pages_kept"] + pex:
        out.append(
            f"③ pages_total {lg['pages_total']} ≠ pages_kept {lg['pages_kept']} + Σ pages_excluded {pex}"
        )
    if not 0 <= lg["files_pages_unknown"] <= n_records:
        out.append(f"③ files_pages_unknown {lg['files_pages_unknown']} 이 0..레코드 수 밖")
    if not 0 <= lg["pages_blank"] <= lg["pages_kept"]:
        out.append(f"③ pages_blank {lg['pages_blank']} 이 0..pages_kept({lg['pages_kept']}) 밖")
    return out
