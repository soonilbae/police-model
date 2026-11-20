# SPDX-License-Identifier: Apache-2.0
"""`eval.qc_recheck`(계약 문안 qc.recheck) — 판정 파일 바이트에서 채택·사유·단위 판정을 **따로 구현한 코드**로 다시 셈(docs/tools/eval.md §24.8 ③).

qcadopt.py 를 import 하지 않는다(pbench.exam_split_recheck 의 독립 구현 규칙). Wilson 상한도 여기서 따로 셈.
돌려주는 것 = 문제 문구 목록(빈 목록 = 같음).
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

Z = 1.959963984540054


def _upper(k: int, n: int) -> float:
    p = k / n
    den = 1.0 + Z * Z / n
    mid = p + Z * Z / (2.0 * n)
    rad = Z * math.sqrt(p * (1.0 - p) / n + Z * Z / (4.0 * n * n))
    return min(1.0, (mid + rad) / den)


def _sha(ids: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def recheck(
    header: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    review_raw: bytes,
    *,
    rule_doc: Mapping[str, Any],
    held_rule_items: Mapping[str, Sequence[str]] | None,
    bench: Mapping[str, Any] | None,
    qc: Mapping[str, Any],
    lines: Sequence[Mapping[str, Any]],
    limit: int | None,
) -> list[str]:
    judges = list(rule_doc["judges"])
    keep_codes = set(rule_doc["codes"]["pass"])
    votes: dict[str, dict[str, tuple[str, frozenset[str], Any]]] = {}
    for raw in review_raw.decode("utf-8").splitlines():
        if raw.strip():
            x = json.loads(raw)
            votes.setdefault(x["row_id"], {})[x["judge"]] = (
                x["verdict"],
                frozenset(x["codes"]),
                x["blind"],
            )
    take = rows if limit is None else rows[:limit]
    want: dict[str, tuple[str, tuple[str, ...]]] = {}
    row_fail: dict[str, set[str] | None] = {}  # row_id → None(통과) | 사유
    for row in take:
        v = votes[row["row_id"]]
        verdicts = [v[j][0] for j in judges]
        if "fail" not in verdicts:
            row_fail[row["row_id"]] = None
        else:
            s: set[str] = set()
            for j in judges:
                s |= set(v[j][1])
            s -= keep_codes
            if len(set(verdicts)) > 1:
                s.add("split")
            row_fail[row["row_id"]] = s
        if row["family"] != "rule":
            f = row_fail[row["row_id"]]
            want[row["item_id"]] = ("passed", ()) if f is None else ("excluded", tuple(sorted(f)))
    if header["scope"] == "held:deadline":
        rule_row = {row["item_id"].split(":", 1)[1]: row for row in take if row["family"] == "rule"}
        for rid, items in (held_rule_items or {}).items():
            if rid not in rule_row:
                continue
            rf = row_fail[rule_row[rid]["row_id"]]
            bad_sample = False
            for i in items:
                if i in want and want[i][0] == "excluded":
                    bad_sample = True
            for i in items:
                if i not in want and limit is not None:
                    continue  # 표본 실행은 시트 행만
                if rf is not None:
                    prev = set(want[i][1]) if i in want else set()
                    want[i] = ("excluded", tuple(sorted(prev | rf)))
                elif bad_sample:
                    if i not in want or want[i][0] == "passed":
                        want[i] = ("excluded", ("rule_sample_failed",))
                elif i not in want:
                    want[i] = ("passed", ())
    for x in header.get("pre_excluded_items") or []:
        want[x["item_id"]] = ("excluded", (x["code"],))
    got = {ln["item_id"]: (ln["status"], tuple(ln["reasons"])) for ln in lines}
    probs: list[str] = []
    if set(got) != set(want):
        probs.append(
            f"줄 문항 집합이 다시 셈과 다름 — 빠진 {len(set(want) - set(got))} · 더한 {len(set(got) - set(want))}"
        )
    diff = [i for i in want if i in got and got[i] != want[i]]
    if diff:
        probs.append(f"통과·사유가 다시 셈과 다른 줄 {len(diff)}(예 {diff[0]})")
    passed = [i for i, (s, _) in want.items() if s == "passed"]
    if qc.get("passed_ids_sha256") != _sha(passed):
        probs.append("passed_ids_sha256 이 다시 셈과 다름")
    if qc.get("checked_ids_sha256") != _sha(list(want)):
        probs.append("checked_ids_sha256 이 다시 셈과 다름")
    if str(header["scope"]).startswith("bench:") and bench is not None:
        for unit in header["units"]:
            n = d = 0
            for row in take:
                if row["unit"] != unit:
                    continue
                v = votes[row["row_id"]]
                if all(v[j][2] == "abstain" for j in judges):
                    continue
                n += 1
                if bench["defect_rule"] == "agreed":
                    d += all(v[j][0] == "fail" for j in judges)
                else:
                    d += any(v[j][0] == "fail" for j in judges)
            u = (qc.get("units") or {}).get(unit) or {}
            meets = n > 0 and _upper(d, n) <= float(bench["defect_upper_max"])
            if u.get("n") != n or u.get("defects") != d or u.get("meets") is not meets:
                probs.append(f"단위 {unit} 판정이 다시 셈과 다름(n {n} · 결함 {d} · 포함 {meets})")
            elif n > 0 and abs(float(u.get("wilson_upper")) - _upper(d, n)) > 1e-9:
                probs.append(f"단위 {unit} Wilson 상한이 다시 셈과 다름")
    return probs
