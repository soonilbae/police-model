# SPDX-License-Identifier: Apache-2.0
"""BOS 접두(D2-0418) — checkpoint.json bos.prefix_ids 를 프롬프트 머리에 한 번 붙이고, 이어쓰기에는 붙이지 않음."""

from __future__ import annotations

import json

from pmodel_eval import scoring as S
from pmodel_eval.engines import hf


class _Rec:
    def __init__(self) -> None:
        self.reqs: list[tuple[list[int], list[int]]] = []

    def logprobs(self, reqs):
        self.reqs += [(list(p), list(c)) for p, c in reqs]
        return [(-1.0, len(c), False) for _p, c in reqs]


def _items():
    opts = [{"text": "가"}, {"text": "나"}]
    return [
        {
            "id": "x1",
            "task": "t",
            "prompt": {"question": "질문", "options": opts},
            "answer": {"choice_index": 0, "text": "가"},
        }
    ]


def _enc(text: str) -> list[int]:
    return [100 + (ord(ch) % 50) for ch in text]


def test_prefix_goes_once_on_prompt_only() -> None:
    for tier in ("main", "easy"):
        rec = _Rec()
        S.score(_items(), tier, rec, _enc, ci_seed=1, prefix=[2])
        assert rec.reqs
        for p, c in rec.reqs:
            assert p[0] == 2 and p.count(2) == 1
            assert 2 not in c
        base = _Rec()
        S.score(_items(), tier, base, _enc, ci_seed=1)
        assert [(p[1:], c) for p, c in rec.reqs] == base.reqs


def test_too_long_counts_prefix() -> None:
    # easy = render-2(보기 목록 없음)의 길이로 — 옛 render-1 길이로는 이제 넘지 않음(D2-0428 ②)
    p_len = len(_enc(S.render_easy("질문"))) + len(_enc(" 가"))
    assert S.too_long_ids(_items(), "easy", _enc, p_len) == set()
    assert S.too_long_ids(_items(), "easy", _enc, p_len, [2]) == {"x1"}
    # main = render-1 길이(바이트 불변)
    m_len = len(_enc(S.render("질문", ["가", "나"]))) + len(_enc(" 가"))
    assert S.too_long_ids(_items(), "main", _enc, m_len) == set()
    assert S.too_long_ids(_items(), "main", _enc, m_len, [2]) == {"x1"}


def test_bos_prefix_reads_checkpoint(tmp_path) -> None:
    assert hf.bos_prefix(tmp_path) == []
    (tmp_path / "checkpoint.json").write_text(
        json.dumps({"bos": {"prefix_ids": [2], "add_bos_token": None, "conflict": False}})
    )
    assert hf.bos_prefix(tmp_path) == [2]
    (tmp_path / "checkpoint.json").write_text(
        json.dumps({"bos": {"prefix_ids": [], "add_bos_token": False, "conflict": False}})
    )
    assert hf.bos_prefix(tmp_path) == []
