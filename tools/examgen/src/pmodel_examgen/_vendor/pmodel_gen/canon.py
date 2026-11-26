# vendored from: packages/pmodel-gen/src/pmodel_gen/canon.py
# sha256: 927b793bea9bea406d8606a422882a5e2282744710893f08d88e6f6dac9a7fbf
# SPDX-License-Identifier: Apache-2.0
"""표준 직렬화·지문·원문 대조 정규화 — 열쇠가 쓰는 바이트 규칙(엔진 설계 §E2.2 `canon`)."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any


def canonical(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def sha_hex(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def norm_cmp(s: str) -> str:
    """원문 대조용 — NFC + 공백 한 칸."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()
