# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 한 글자 별칭(D·VN); 원본 줄 그대로
"""trainset `qatasks.py` 의 원천 칸 읽기·법령 색인·노출 표시 함수 **기계 사본**(docs/tools/eval.md §20.4·§21.3.2 ② — trainset 코드는 고치지 않음).

아래 이름의 소스는 `tools/trainset/src/pmodel_trainset/qatasks.py` 의 같은 이름 정의와 글자 하나 다르지 않다(시험
`tests/test_eval_heldsuite.py::test_trainset_copies_identical` 이 대조). `articles.py` 는 trainset·pbench·derive 와 바이트 같은 사본.
사본 이름: SMCLASS · ITEM_SPLIT · Statute · compact · vn_law · StatuteIndex · article_key · _facts · charge_items · charge_in_prompt.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from . import articles
from . import heldsrc_doc as D
from ._vendor.pmodel_verify import norms as VN

SMCLASS = re.compile(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?")


ITEM_SPLIT = re.compile(
    r"[,，、;；\n]"
)  # 검증기 set-f1-1 의 항목 가름과 같은 글자(pmodel-verify norms._ITEM_SPLIT)


@dataclass
class Statute:
    doc_id: str
    law: str
    arts: dict[str, articles.Article]  # 조 열쇠 → 첫 조(삭제 조 제외)
    elig: list[str]  # T9 적격 조(derive 와 같은 판정) — T2′ 오답 보기
    text: str


def compact(s: str) -> str:
    return "".join(VN.nfc(str(s)).split())


def vn_law(name: str) -> str:
    """검증기 article-1 이 이 법령 이름을 읽은 꼴(「A 및 B 에 관한 법률」의 잘림까지 같게 — 인용 대조가 같은 함수로)."""
    ks = VN.article_keys(f"{name} 제1조")
    return ks[0].split("|", 1)[0] if ks else compact(name)


@dataclass
class StatuteIndex:
    by_name: dict[str, list[Statute]] = field(default_factory=dict)
    keyset: set[str] = field(
        default_factory=set
    )  # article-1 열쇠(법령 이름은 vn_law 꼴) — 민사 인용 조 실재 대조
    docs: dict[str, dict[str, Any]] = field(default_factory=dict)  # 법령 문서 id → 학습 뷰 문서

    @classmethod
    def of_docs(cls, docs: list[dict[str, Any]]) -> StatuteIndex:
        ix = cls()
        for d in sorted(docs, key=lambda x: x["id"]):
            if (d.get("metadata") or {}).get("doc_kind") != "law_main":
                continue
            did, law, text = str(d["id"]), D.law_name(d), str(d.get("text") or "")
            ix.docs[did] = d
            arts = articles.judge(text)
            first: dict[str, articles.Article] = {}
            for a in arts:
                if a.reason != "deleted" and a.key not in first:
                    first[a.key] = a
            st = Statute(did, law, first, [a.key for a in arts if a.reason is None], text)
            ix.by_name.setdefault(compact(law), []).append(st)
            vn = vn_law(law)
            ix.keyset |= {f"{vn}|{k}" for k in first}
        return ix

    def locate(self, title: str, key: str) -> Statute | None:
        """법령 이름(공백 무시) + 조 열쇠 → 그 조가 있는 첫 문서(문서 id 순)."""
        for st in self.by_name.get(compact(title), ()):
            if key in st.arts:
                return st
        return None


def article_key(sm: Any) -> str | None:
    """원천 조 칸(`smClass` — 뒤 공백이 붙은 값 268건 ㉠) → 「제N조[의M]」. 조 문법 밖이면 None."""
    m = SMCLASS.fullmatch(str(sm or "").strip())
    if m is None:
        return None
    return f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")


def _facts(src: Mapping[str, Any]) -> str:
    """019 기초사실 칸 `facts.bsisFacts`(문장 목록)를 줄바꿈으로 이음 — eval 「실제 사건 적용」(eval.md §20.4)과 같은 프롬프트 재료."""
    xs = (src.get("facts") or {}).get("bsisFacts") or []
    return "\n".join(str(x).strip() for x in xs if str(x).strip())


def charge_items(s: str) -> list[str]:
    """죄명 항목 — 검증기 set-f1-1(charge) 가름과 같은 글자로 가르고 앞뒤 공백만 뗌(열쇠는 검증기가 다시 정규화)."""
    return [x.strip() for x in ITEM_SPLIT.split(VN.nfc(s)) if x.strip()]


def charge_in_prompt(items: list[str], text: str) -> bool:
    """정답 죄명 열쇠 가운데 하나라도 글(공백을 뺀)에 그대로 있나 — eval 「실제 사건 적용」의 노출 표시와 같은 규칙(죄명 수와 무관)."""
    t = VN.key_norm(text)
    return any(k and k in t for k in (VN.key_norm(x) for x in items))
