# SPDX-License-Identifier: Apache-2.0
"""tokenizer_line·chat_line(설계 §6.4, D2-0045) — stdlib 만(사본 가능), 인코딩은 `encode` 콜백. probe = OLMo-core 방식 +
한글 음절·한자·전각 구두점·이모지(아스트랄) — ASCII 만 같은 두 토크나이저가 같은 줄기로 보이지 않게."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from typing import Any

LINES_RULES_VERSION = 1
#: 범주 → probe 문자열. 모든 범주가 tokenizer_line 에 들어간다.
PROBE_CATEGORIES: Mapping[str, str] = {
    "ascii": "Hello, world! 0123456789 The quick brown fox.", "hanja": "漢字 文字 一二三 學習",
    "hangul": "가나다라 한국어 문장을 나눕니다. 띄어쓰기없이붙인말도있습니다", "emoji": "😀 👍🏽 🇰🇷 👩‍💻",
    "fullwidth_punct": "「인용」『겹낫표』、。！？（괄호）・〜", "mixed": "  공백  여러\t탭\n줄바꿈 ＡＢＣ１２３ ①②"}
PROBES: tuple[str, ...] = tuple(PROBE_CATEGORIES.values())
#: tokenizer.json 에서 토큰화 결과를 바꾸는 부분(판·자르기·채우기 설정은 뺀다).
SEMANTIC_KEYS = ("normalizer", "pre_tokenizer", "model", "post_processor", "decoder")


def _sha(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                                      .encode("utf-8")).hexdigest()


def semantics(tokenizer_json: Mapping) -> dict:
    """정규화한 tokenizer.json 의미 부분 — 추가 토큰은 id 순, 모르는 최상위 키는 보지 않는다."""
    out = {k: tokenizer_json.get(k) for k in SEMANTIC_KEYS}
    added = tokenizer_json.get("added_tokens") or []
    out["added_tokens"] = sorted(([a.get("id"), a.get("content"), bool(a.get("special"))] for a in added if isinstance(a, Mapping)),
                                 key=lambda x: (x[0] is None, x[0] if isinstance(x[0], int) else 0, str(x[1])))
    return out


def probe_report(encode: Callable[[str], list[int]]) -> list[dict]:
    """범주별 probe 인코딩(화면·감사 파일용)."""
    rows = [{"category": c, "text": t, "ids": (ids := list(encode(t))), "n_tokens": len(ids), "n_codepoints": len(t)}
            for c, t in PROBE_CATEGORIES.items()]
    if bad := [r["category"] for r in rows if not all(type(i) is int for i in r["ids"])]:
        raise ValueError(f"encode 가 정수 목록을 돌려주지 않았다(범주 {', '.join(bad)})")
    return rows


def tokenizer_line(*, tokenizer_json: Mapping, special_token_ids: Mapping[str, int], encode: Callable[[str], list[int]]) -> str:
    """sha256(semantics ∥ 정렬된 special_token_ids ∥ probe 인코딩) — special_token_ids 의 순서는 보지 않는다."""
    if not all(isinstance(k, str) and type(v) is int for k, v in special_token_ids.items()):
        raise ValueError("special_token_ids 는 {이름: 정수 id}")
    return _sha({"rules": LINES_RULES_VERSION, "semantics": semantics(tokenizer_json),
                 "special_token_ids": dict(sorted(special_token_ids.items())), "probes": [r["ids"] for r in probe_report(encode)]})


def chat_line(*, template: str, kwargs: Mapping, render_rules_version: int) -> str:
    """sha256(chat_template ∥ canonical json(kwargs) ∥ render 규칙 판)."""
    if not isinstance(template, str) or not template or type(render_rules_version) is not int:
        raise ValueError("chat_line: template 은 비지 않은 문자열, render_rules_version 은 정수")
    return _sha({"rules": LINES_RULES_VERSION, "template": template, "kwargs": dict(kwargs),
                 "render_rules_version": render_rules_version})
