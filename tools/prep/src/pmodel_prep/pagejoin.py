# SPDX-License-Identifier: Apache-2.0
"""결정적 한국어 쪽 경계 빈도 사전(H22)."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class Dictionary:
    counts: dict[str, int]
    total_tokens: int
    min_frequency: int = 1

    def should_join(self, left: str, right: str, policy: Any) -> bool:
        get = policy.get if isinstance(policy, dict) else lambda k: getattr(policy, k)
        minimum = get("min_frequency")
        if minimum < self.min_frequency:
            raise ValueError("input_invalid: dictionary frequency cutoff exceeds policy")
        if not left or not right or not re.fullmatch(r"[가-힣]+", left + right):
            return False
        merged = self.counts.get(left + right, 0)
        if merged < minimum:
            return False
        score = math.log(
            (merged + 1)
            * self.total_tokens
            / ((self.counts.get(left, 0) + 1) * (self.counts.get(right, 0) + 1))
        )
        return score >= get("min_log_score")


def load_dictionary(ref: Any, root: Path) -> Dictionary:
    get = ref.get if isinstance(ref, dict) else lambda k: getattr(ref, k)
    path = Path(get("path"))
    if not path.is_absolute():
        path = Path(root) / path
    expected = get("sha256")
    digest = hashlib.sha256()
    counts: dict[str, int] = {}
    total = None
    minimum = 1
    previous = ""
    try:
        with path.open("rb") as stream:
            for raw in stream:
                digest.update(raw)
                if not raw.endswith(b"\n") or b"\r" in raw:
                    raise ValueError("dictionary requires LF")
                line = raw.decode("utf-8").removesuffix("\n")
                if line.startswith("#"):
                    if line.startswith("# total_tokens="):
                        if total is not None:
                            raise ValueError("duplicate total_tokens")
                        total = int(line.split("=", 1)[1])
                    elif line.startswith("# min_frequency="):
                        minimum = int(line.split("=", 1)[1])
                    continue
                if line == "word\tcount" and not counts:
                    continue
                word, number = line.split("\t")
                count = int(number)
                if (
                    not re.fullmatch(r"[가-힣]{2,24}", word)
                    or unicodedata.normalize("NFC", word) != word
                    or word <= previous
                    or count < 1
                    or str(count) != number
                ):
                    raise ValueError("invalid dictionary row")
                counts[word] = count
                previous = word
        if expected not in (digest.hexdigest(), "sha256:" + digest.hexdigest()):
            raise ValueError("dictionary sha256 mismatch")
        if total is None or total < sum(counts.values()) or total < 1 or minimum < 1:
            raise ValueError("invalid dictionary totals")
    except (OSError, UnicodeError, TypeError, ValueError) as error:
        raise ValueError("input_invalid: page join dictionary invalid") from error
    return Dictionary(counts, total, minimum)
