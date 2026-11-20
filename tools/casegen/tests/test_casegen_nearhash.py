# SPDX-License-Identifier: Apache-2.0
"""근접 대조 규칙 고정 — casegen `nearhash` 는 sftgen `nearhash`(pbench near·gen 규칙 사본 — 그 시험이 pbench 와 대조)와 몸이 같다(머리 설명만 다름).
계약 §5.2 「cg.eval_match·cg.eval_near — sftgen 과 같은 규칙, 함수는 이 도구에서 다시 짓고 시험으로 고정」."""

from __future__ import annotations

import ast
from pathlib import Path

from pmodel_casegen import nearhash as NH

REPO = Path(__file__).resolve().parents[3]


def _body(p: Path) -> str:
    tree = ast.parse(p.read_text(encoding="utf-8"))
    if (
        tree.body
        and isinstance(tree.body[0], ast.Expr)
        and isinstance(tree.body[0].value, ast.Constant)
    ):
        tree.body = tree.body[1:]
    return ast.dump(tree)


def test_body_equals_sftgen_nearhash() -> None:
    assert _body(Path(NH.__file__)) == _body(REPO / "tools/sftgen/src/pmodel_sftgen/nearhash.py")


def test_question_key_and_near_check_smoke() -> None:
    idx = NH.NearIndex.from_rows(
        [
            {
                "bands": NH.bands_of(
                    NH.norm(
                        "피의자가 영장 없이 체포된 경우 사법경찰관이 하여야 하는 일은 무엇입니까"
                    )
                ),
                "eval_ref": "e0",
                "exact_key": NH.exact_key(
                    NH.norm(
                        "피의자가 영장 없이 체포된 경우 사법경찰관이 하여야 하는 일은 무엇입니까"
                    )
                ),
                "len_norm": 40,
                "suite": "s",
            }
        ],
        {**NH.RULES, "stage": "s2-length-adaptive", "tmpl": {"affixes": {}}},
    )
    assert NH.near_check(
        "피의자가 영장 없이 체포된 경우 사법경찰관이 하여야 하는 일은 무엇입니까?",
        idx,
        short_min_words=3,
        answer_token_vocab=[],
    ).near
    assert not NH.near_check(
        "편의점 물건을 두 번 가져간 행위의 죄수는 무엇입니까?",
        idx,
        short_min_words=3,
        answer_token_vocab=[],
    ).near
