# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 한 글자 별칭(D·DC·HD·R); 원본 줄 그대로
"""trainset `calctasks.py` 의 기한 계산 틀·법령 문서 색인·조 글 대조·시트 행 열쇠 함수 **기계 사본**(docs/tools/eval.md §21.3.2 ⑥ — trainset 코드는 고치지 않음).

모듈 이름이 원본과 같은 까닭: 관문 함수 사본(`heldsrc_review.calc_gate`)이 원본 글 그대로 `from . import calctasks` 를 부른다.
아래 이름의 소스는 `tools/trainset/src/pmodel_trainset/calctasks.py` 의 같은 이름 정의와 글자 하나 다르지 않다(시험
`tests/test_eval_heldsuite.py::test_trainset_copies_identical` 이 대조). `datecalc.py`·`holidays.py`·`rules_calc.py` 는 trainset 과 바이트 같은 사본.
학습 틀 `TEMPLATES`(tmpl-calc-1)는 평가 전용 틀(`heldcalc.EVAL_TEMPLATES`)이 학습 틀과 고정 글이 겹치지 않는지 시작 전에 대조하는 재료.
사본 이름: START_MIN · START_MAX · TEMPLATES · WEEKDAY_TEMPLATES · RL_TAIL · CONTEXT_HEAD · UNIT_KO · josa · cite_label · LawDocs · article_problems · holiday_digest · expected_of.
"""

from __future__ import annotations

import datetime as _dt
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from . import datecalc as DC
from . import heldsrc_doc as D
from . import holidays as HD
from . import rules_calc as R

START_MIN = _dt.date(2021, 4, 1)


START_MAX = _dt.date(2023, 10, 31)


TEMPLATES: Mapping[str, str] = {
    "c1": "{date}에 {role_topic} {event}. {ask}은 언제인가?",
    "c2": "{case}에서 {role_subj} {date}에 {event}. {ask}을 날짜로 답하시오.",
    "c3": "다음 상황에서 {ask}을 구하시오.\n상황: {role_topic} {date}에 {event}.",
    "c4": "{case}. {role_subj} {event_adn} 날은 {date}이다. {ask}은 며칠인가?",
    "c5": "{role_topic} {date}에 {event}. 관계 법령에 따를 때 {ask}은?",
}


WEEKDAY_TEMPLATES = frozenset({"c2", "c4"})


RL_TAIL = "\n\n마지막 줄에 「답: YYYY-MM-DD」 꼴로 날짜를 적으십시오."


CONTEXT_HEAD = "참고 조문:"


UNIT_KO = {"day": "일", "month": "개월", "year": "년"}


def josa(word: str, pair: tuple[str, str]) -> str:
    """받침 있으면 pair[0](은·이), 없으면 pair[1](는·가)."""
    ch = word[-1]
    if "가" <= ch <= "힣":
        return word + (pair[0] if (ord(ch) - 0xAC00) % 28 else pair[1])
    return word + pair[0]


def cite_label(law: str, art: str, para: int | None) -> str:
    return f"{law} {art}" + (f" 제{para}항" if para is not None else "")


@dataclass
class LawDocs:
    """법령 이름 → (문서 id, 문서 글) — 입력 법령 정제 문서의 학습 뷰에서(문서 id 순 첫 것)."""

    by_name: dict[str, tuple[str, str]]
    #: 법령 정제 산출물 content_id(시트 근거의 원문 경로 — 판정자가 `output/prep/law-clean/<앞 12>/documents` 에서 같은 문서·조를 찾음)
    artifact: str = ""

    @classmethod
    def of_docs(cls, docs: Iterable[Mapping[str, Any]]) -> LawDocs:
        want = set(R.laws())
        got: dict[str, tuple[str, str]] = {}
        for d in sorted(docs, key=lambda x: str(x["id"])):
            if (d.get("metadata") or {}).get("doc_kind") != "law_main":
                continue
            name = D.law_name(d)
            if name in want and name not in got:
                got[name] = (str(d["id"]), str(d.get("text") or ""))
        return cls(got)

    def text(self, law: str, art: str) -> str | None:
        hit = self.by_name.get(law)
        return R.article_text(hit[1], art) if hit else None


def article_problems(ld: LawDocs) -> list[str]:
    """inputs.rule_articles_present — 규칙 행의 기간 조·계산 근거 조가 입력 법령 문서에 있고 조 글 sha256 이 규칙표 값과 같고, 인용 항이 그 조 글에 있음."""
    out: list[str] = []
    for (law, art), want in sorted(R.ARTICLE_SHA256.items()):
        t = ld.text(law, art)
        if t is None:
            out.append(f"{law} {art}: 입력 법령 문서에 없음")
        elif R.text_sha(t) != want:
            out.append(
                f"{law} {art}: 조 글 sha256 {R.text_sha(t)[:12]} ≠ 규칙표 {R.RULE_VERSION} 의 {want[:12]}(rule_article_changed — 법령 개정·정제 판 변경)"
            )
    for rule in R.RULES:
        for _role, law, art, para in rule["cites"]:
            t = ld.text(law, art)
            if t is not None and R.paragraph(t, para) is None:
                out.append(
                    f"{rule['rule_id']}: {cite_label(law, art, para)} 의 항을 조 글에서 못 찾음"
                )
    return out


def holiday_digest(y: int) -> str:
    return R.text_sha(json.dumps(HD.year_rows(y), ensure_ascii=False, sort_keys=True))


def expected_of(kind: str, rule_id: str, start: str | None) -> str | None:
    """지금 판(규칙표·계산기·공휴일 표)으로 다시 계산한 시트 행 열쇠 — 관문이 입력 시트와 대조(판을 올리지 않고 표를 바꾼 것을 잡음)."""
    if kind == "holidays":
        y = int(rule_id.split("-", 1)[1])
        return holiday_digest(y) if y in HD.TABLE else None
    rule = next((r for r in R.RULES if r["rule_id"] == rule_id), None)
    if rule is None:
        return None
    if kind == "rule":
        return R.rule_digest(rule)
    if kind == "example" and start:
        return DC.calc(rule, _dt.date.fromisoformat(start)).end.isoformat()
    return None
