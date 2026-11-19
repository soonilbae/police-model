# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 한 글자 별칭(H·VN); 원본 줄 그대로
"""판례 참조조문 과제(T8) 정답 노출 판정 — eval `heldsuite.prec_answer_in_prompt` 의 **기계 사본**(docs/tools/trainset.md §5 T8·§18.12, 사람 결정 D2-0555 ③).

정본 = `tools/eval/src/pmodel_eval/heldsuite.py` 의 같은 이름 정의(eval 떼어 둔 몫 묶음 판례 참조조문 hs-prec 의 노출 판정 — 건조 실행 data-engineer 점검으로
줄글 「법령 이름 + 제N조」 판정을 더한 판). 이 파일의 함수 소스는 정본과 글자 하나 다르지 않다(시험 `tests/test_trainset_t8_leak.py` 가 ast 로 잘라 대조 —
정본이 바뀌면 실패해 알림). 별칭 `H` = 이 도구의 `qatasks`(eval `heldsrc.compact` 가 `qatasks.compact` 의 기계 사본 — eval 시험이 대조) ·
`VN` = 검증기 사본 `_vendor/pmodel_verify.norms`(eval 사본과 바이트 같음 — 같은 시험이 대조).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from . import qatasks as H
from ._vendor.pmodel_verify import norms as VN


def prec_answer_in_prompt(keys: Sequence[str], holding: str) -> bool:
    """판시사항에 정답 조가 듦 — ① article_keys(판시사항) 와 열쇠가 겹침 또는 ② 공백을 뺀 판시사항에 「<열쇠의 법령 이름><제N조>」가
    글자 그대로(뒤에 「의M」 없이). ② 가 필요한 까닭: 줄글에서 article_keys 는 조 앞 낱말을 통째로 법령 이름에 붙여(「위와같은기재는민사소송법|제402조의3」)
    ① 만으로는 노출을 놓침(건조 실행 data-engineer 점검 — 고른 500 가운데 240 이 정답 조를 글자 그대로 담고 있었음)."""
    if set(keys) & set(VN.article_keys(holding)):
        return True
    c = H.compact(holding)
    for k in keys:
        law, _, art = k.partition("|")
        if law and art and re.search(re.escape(law + art) + r"(?!의\d)", c):
            return True
    return False
