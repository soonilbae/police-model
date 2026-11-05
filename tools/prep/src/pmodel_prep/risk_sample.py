# SPDX-License-Identifier: Apache-2.0
"""위험 모양 문서 층화 선택 — 입력은 한 번 흘리고 각 층 후보는 상한만 보관한다."""

from __future__ import annotations

import hashlib
import heapq
import unicodedata
from collections.abc import Iterable
from typing import Any


def risk_kinds(text: str, policy: Any) -> frozenset[str]:
    """모양 검출은 보수적인 선형 스캔이다. 본문/낱말을 기록하거나 결과로 반환하지 않는다."""
    found: set[str] = set()
    wanted = set(policy.kinds)
    for line in text.splitlines():
        stripped = line.lstrip(" \t\u3000\u00a0")
        if len(line) - len(stripped) >= policy.long_leading_spaces:
            found.add("long_leading_spaces")
        if stripped.startswith(("```", "~~~")):
            found.add("fence")
        if "|" in line or any("\u2500" <= c <= "\u257f" for c in line):
            found.add("table")
        if ("<" in line and ">" in line) or ("＜" in line and "＞" in line):
            found.add("html_like")
        run = 0
        for char in line:
            if unicodedata.east_asian_width(char) == "F" and unicodedata.category(char)[0] in "PS":
                run += 1
                if run >= policy.fullwidth_run:
                    found.add("fullwidth_run")
                    break
            else:
                run = 0
        if found >= wanted:
            break
    return frozenset(found & wanted)


def risk_rank(seed: str, kind: str, doc_id: str) -> int:
    return int(hashlib.sha256((seed + "\0" + kind + "\0" + doc_id).encode()).hexdigest(), 16)


class RiskSampler:
    def __init__(self, policy: Any, source: str, baseline_units: Iterable[str] = ()):
        self.policy = policy
        self.required = set(policy.required_ids_by_source.get(source, []))
        self.baseline_units = set(baseline_units)
        self.found_required: dict[str, str] = {}
        self.heaps: dict[str, list[tuple[int, str, str]]] = {k: [] for k in policy.kinds}
        self.available = {k: 0 for k in policy.kinds}

    def feed(self, rec: dict[str, Any], unit: str, kind: str) -> None:
        doc_id = rec["id"]
        if doc_id in self.required:
            self.found_required[doc_id] = unit
        if unit in self.baseline_units:
            return
        text = rec.get("md" if kind == "md" else "text") or ""
        for name in risk_kinds(text, self.policy):
            self.available[name] += 1
            heap = self.heaps[name]
            item = (-risk_rank(self.policy.seed, name, doc_id), doc_id, unit)
            if len(heap) < self.policy.max_extra_docs:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)

    def finish(self, baseline_units: Iterable[str]) -> tuple[set[str], dict[str, Any]]:
        base = set(baseline_units)
        missing = sorted(self.required - self.found_required.keys())
        if missing:
            raise ValueError("sample_risk required ids missing: " + ", ".join(missing))
        chosen = {doc_id for doc_id, unit in self.found_required.items() if unit not in base}
        if len(chosen) > self.policy.max_extra_docs:
            raise ValueError("sample_risk required extra documents exceed max_extra_docs")
        candidates = {k: sorted(v, reverse=True) for k, v in self.heaps.items()}
        offsets = {k: 0 for k in candidates}
        coverage = {k: 0 for k in candidates}
        # 층 순서도 설정값이다. 한 바퀴마다 각 층에서 아직 없는 문서 하나를 더한다.
        while len(chosen) < self.policy.max_extra_docs:
            changed = False
            for k in self.policy.kinds:
                choices = candidates[k]
                while offsets[k] < len(choices):
                    _rank, doc_id, unit = choices[offsets[k]]
                    offsets[k] += 1
                    if unit in base or doc_id in chosen:
                        continue
                    chosen.add(doc_id)
                    coverage[k] += 1
                    changed = True
                    break
                if len(chosen) == self.policy.max_extra_docs:
                    break
            if not changed:
                break
        return chosen, {
            "max_extra_docs": self.policy.max_extra_docs,
            "extra_documents": len(chosen),
            "selected_ids": sorted(chosen),
            "required_ids": sorted(self.required),
            "required_already_in_baseline": sorted(self.required - chosen),
            "available_extra_by_kind": self.available,
            "selected_from_kind": coverage,
            "selection": "required IDs then round-robin configured kind order; per-kind SHA256 rank; deduplicate against original unit selection",
        }
