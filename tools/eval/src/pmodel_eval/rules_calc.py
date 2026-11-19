# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(VN)
"""규칙표 `rule-calc-1` — 규칙 계산(기간·기한) 과제 T14 의 계약 상수(docs/tools/trainset.md §5.8). **초안 — 두 에이전트 판정 전**(D2-0520 ①②).

행마다 법령 정제 문서(law-clean)에서 읽은 기간 조와 계산 근거 조를 적고, 그 조 글의 sha256 을 `articles` 에 둔다. 시작 전 검사 `inputs.rule_articles_present` 가
입력 법령 문서에서 같은 조를 찾아 글 sha256 을 다시 대조한다(다르면 `input_invalid` — 법령 개정·정제 판 변경 → 새 판·재판정).
조 글 = `articles.parse` 가 읽는 그 조의 본문(헤딩 줄 뒤 ~ 다음 `## ` 줄 앞, 앞뒤 공백 제거) 가운데 「삭제」가 아닌 첫 것의 NFC — sha256 은 그 UTF-8 바이트.
값을 읽은 산출물 ㉠: `output/prep/law-clean/5d7fc3014a2d`(승인 판) `documents/shard_000000.jsonl.zst` — 문서 id 는 행의 `cites` 를 판정 시트가 함께 실음.

인용 `cites` = (역할, 법령 이름, 조 열쇠, 항 | None) — 역할 ∈ period(기간 조) · start(기산점) · via(준용 사슬) · first(초일 처리) · calendar(역에 의한 계산) · end(말일 처리).
항 번호는 조 글의 「①②…」 줄로 판정 시트가 발췌를 뽑는다(없으면 조 전체).

넣지 않은 갈래(회차 5 메모 — 판정자가 확인할 수 있게 적음):
- 구속기간(형사소송법 제92조·제202조·제203조): 영장실질심사·구속적부심사의 서류 접수~반환 기간이 구속기간에 들지 않아(제201조의2 제7항·제214조의2 제13항)
  상황 문장에 그 날짜를 다 적지 않으면 정답이 틀린다(v1 `procedure.py` 가 겪은 것) — 이 판 밖.
- 공소시효·형의 시효: 짧은 것(1년 — 제249조 제1항 제7호)은 법정형이 구류·과료뿐인 범죄라 현실 사례가 드물고, 나머지는 공휴일 표 범위(2021~2024)를 넘음.
- 민사소송법 항소기간(2주)·시(時) 단위 기간(체포 48시간 등): 계약이 일·월·연 단위만 받음.
- 검찰청법 제10조 항고기간(30일): 법령 정제 문서에 검찰청법이 없음 ㉠.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from . import articles
from ._vendor.pmodel_verify import norms as VN

RULE_VERSION = "rule-calc-1"
#: 상황 문장 틀 판(calctasks.TEMPLATES)
TEMPLATE_VERSION = "tmpl-calc-1"
CITE_ROLES = ("period", "start", "via", "first", "calendar", "end")
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮"

_KCRIM = "형사소송법"
_CIVIL = "민법"
_ADMIN_BASIC = "행정기본법"

#: 계산 근거 묶음(같은 묶음을 여러 행이 씀)
_CRIM_DAYS = (
    ("first", _KCRIM, "제66조", 1),
    ("end", _KCRIM, "제66조", 3),
)
_ADMIN_DAYS = (
    ("via", _ADMIN_BASIC, "제6조", 1),
    ("first", _CIVIL, "제157조", None),
    ("end", _CIVIL, "제159조", None),
    ("end", _CIVIL, "제161조", None),
)
_LITIGATION_VIA = (
    ("via", "행정소송법", "제8조", 2),
    ("via", "민사소송법", "제170조", None),
)

#: 규칙 행 — 사람 이름·가공 인명 없음(역할 일반명만 — v1 교훈). 틀 자리: role(역할 일반명) · case(사건 종류) · event(사건 — 끝맺는 꼴) ·
#: event_adn(사건 — 꾸미는 꼴) · ask(물음 — 「…날」로 끝남)
RULES: tuple[Mapping[str, Any], ...] = (
    {
        "rule_id": "crim_appeal_7d",
        "period_name": "항소 제기기간",
        "value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "판결을 선고한 날",
        "cites": (("period", _KCRIM, "제358조", None), ("start", _KCRIM, "제343조", 2), *_CRIM_DAYS),
        "case": "형사 사건", "role": "피고인",
        "event": "제1심 법원에서 유죄 판결을 선고받았다", "event_adn": "제1심 법원에서 유죄 판결을 선고받은",
        "ask": "항소를 제기할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_final_appeal_7d",
        "period_name": "상고 제기기간",
        "value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "판결을 선고한 날",
        "cites": (("period", _KCRIM, "제374조", None), ("start", _KCRIM, "제343조", 2), *_CRIM_DAYS),
        "case": "형사 사건", "role": "피고인",
        "event": "항소심 법원에서 판결을 선고받았다", "event_adn": "항소심 법원에서 판결을 선고받은",
        "ask": "상고를 제기할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_immediate_kogo_7d",
        "period_name": "즉시항고 제기기간",
        "value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "결정을 고지한 날",
        "cites": (("period", _KCRIM, "제405조", None), ("start", _KCRIM, "제343조", 2), *_CRIM_DAYS),
        "case": "형사 사건", "role": "피고인",
        "event": "법원으로부터 즉시항고를 할 수 있는 결정을 고지받았다",
        "event_adn": "법원으로부터 즉시항고를 할 수 있는 결정을 고지받은",
        "ask": "즉시항고를 제기할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_summary_order_7d",
        "period_name": "약식명령에 대한 정식재판 청구기간",
        "value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "약식명령의 고지를 받은 날",
        "cites": (("period", _KCRIM, "제453조", 1), ("start", _KCRIM, "제453조", 1), *_CRIM_DAYS),
        "case": "약식 사건", "role": "피고인",
        "event": "법원으로부터 약식명령의 고지를 받았다", "event_adn": "법원으로부터 약식명령의 고지를 받은",
        "ask": "정식재판을 청구할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_appeal_brief_20d",
        "period_name": "항소이유서 제출기간",
        "value": 20, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "소송기록 접수 통지를 받은 날",
        "cites": (("period", _KCRIM, "제361조의3", 1), ("start", _KCRIM, "제361조의3", 1), *_CRIM_DAYS),
        "case": "형사 항소 사건", "role": "항소인",
        "event": "항소법원으로부터 소송기록 접수 통지를 받았다",
        "event_adn": "항소법원으로부터 소송기록 접수 통지를 받은",
        "ask": "항소이유서를 제출하여야 하는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_final_appeal_brief_20d",
        "period_name": "상고이유서 제출기간",
        "value": 20, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "소송기록 접수 통지를 받은 날",
        "cites": (("period", _KCRIM, "제379조", 1), ("start", _KCRIM, "제379조", 1), *_CRIM_DAYS),
        "case": "형사 상고 사건", "role": "상고인",
        "event": "상고법원으로부터 소송기록 접수 통지를 받았다",
        "event_adn": "상고법원으로부터 소송기록 접수 통지를 받은",
        "ask": "상고이유서를 제출하여야 하는 기간의 마지막 날",
    },
    {
        "rule_id": "crim_jaejeong_10d",
        "period_name": "재정신청서 제출기간",
        "value": 10, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "항고기각 결정을 통지받은 날",
        "cites": (("period", _KCRIM, "제260조", 3), ("start", _KCRIM, "제260조", 3), *_CRIM_DAYS),
        "case": "불기소처분 사건", "role": "고소인",
        "event": "불기소처분에 대한 항고가 기각되어 그 항고기각 결정을 통지받았다",
        "event_adn": "불기소처분에 대한 항고가 기각되어 그 항고기각 결정을 통지받은",
        "ask": "재정신청서를 제출하여야 하는 기간의 마지막 날",
    },
    {
        "rule_id": "summary_trial_7d",
        "period_name": "즉결심판에 대한 정식재판 청구기간",
        "value": 7, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "즉결심판의 선고·고지를 받은 날",
        "cites": (
            ("period", "즉결심판에 관한 절차법", "제14조", 1),
            ("start", "즉결심판에 관한 절차법", "제14조", 1),
            ("via", "즉결심판에 관한 절차법", "제19조", None),
            *_CRIM_DAYS,
        ),
        "case": "즉결심판 사건", "role": "피고인",
        "event": "즉결심판의 선고를 받았다", "event_adn": "즉결심판의 선고를 받은",
        "ask": "정식재판청구서를 경찰서장에게 제출하여야 하는 기간의 마지막 날",
    },
    {
        "rule_id": "admin_suit_known_90d",
        "period_name": "취소소송 제소기간(안 날부터)",
        "value": 90, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "처분 등이 있음을 안 날",
        "cites": (
            ("period", "행정소송법", "제20조", 1),
            ("start", "행정소송법", "제20조", 1),
            *_LITIGATION_VIA,
            ("first", _CIVIL, "제157조", None),
            ("end", _CIVIL, "제159조", None),
            ("end", _CIVIL, "제161조", None),
        ),
        "case": "행정 사건", "role": "처분의 상대방",
        "event": "행정청의 처분을 통지받아 처분이 있음을 알게 되었다(행정심판은 청구하지 않았다)",
        "event_adn": "행정청의 처분을 통지받아 처분이 있음을 알게 된(행정심판은 청구하지 않은)",
        "ask": "취소소송을 제기할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "admin_suit_made_1y",
        "period_name": "취소소송 제소기간(처분이 있은 날부터)",
        "value": 1, "unit": "year", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "처분 등이 있은 날",
        "cites": (
            ("period", "행정소송법", "제20조", 2),
            ("start", "행정소송법", "제20조", 2),
            *_LITIGATION_VIA,
            ("first", _CIVIL, "제157조", None),
            ("calendar", _CIVIL, "제160조", None),
            ("end", _CIVIL, "제159조", None),
            ("end", _CIVIL, "제161조", None),
        ),
        "case": "행정 사건", "role": "처분의 상대방",
        "event": "처분을 받았으나 처분이 있음을 알지 못한 채 지냈다(행정심판은 청구하지 않았다)",
        "event_adn": "처분을 받았으나 처분이 있음을 알지 못한(행정심판은 청구하지 않은)",
        "ask": "처분이 있음을 계속 알지 못한 경우 취소소송을 제기할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "admin_appeal_known_90d",
        "period_name": "행정심판 청구기간(안 날부터)",
        "value": 90, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "처분이 있음을 알게 된 날",
        "cites": (("period", "행정심판법", "제27조", 1), ("start", "행정심판법", "제27조", 1), *_ADMIN_DAYS),
        "case": "행정 사건", "role": "처분의 상대방",
        "event": "행정청의 처분을 통지받아 처분이 있음을 알게 되었다",
        "event_adn": "행정청의 처분을 통지받아 처분이 있음을 알게 된",
        "ask": "행정심판을 청구할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "admin_appeal_made_180d",
        "period_name": "행정심판 청구기간(처분이 있었던 날부터)",
        "value": 180, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "처분이 있었던 날",
        "cites": (("period", "행정심판법", "제27조", 3), ("start", "행정심판법", "제27조", 3), *_ADMIN_DAYS),
        "case": "행정 사건", "role": "처분의 상대방",
        "event": "처분을 받았으나 처분이 있음을 알지 못한 채 지냈다",
        "event_adn": "처분을 받았으나 처분이 있음을 알지 못한",
        "ask": "처분이 있음을 계속 알지 못한 경우 행정심판을 청구할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "fine_objection_60d",
        "period_name": "과태료 이의제기 기간",
        "value": 60, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "과태료 부과 통지를 받은 날",
        "cites": (("period", "질서위반행위규제법", "제20조", 1), ("start", "질서위반행위규제법", "제20조", 1), *_ADMIN_DAYS),
        "case": "과태료 사건", "role": "당사자",
        "event": "행정청으로부터 과태료 부과 통지를 받았다", "event_adn": "행정청으로부터 과태료 부과 통지를 받은",
        "ask": "행정청에 이의제기를 할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "license_objection_60d",
        "period_name": "운전면허 처분 이의신청 기간",
        "value": 60, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "처분을 받은 날",
        "cites": (("period", "도로교통법", "제94조", 1), ("start", "도로교통법", "제94조", 1), *_ADMIN_DAYS),
        "case": "운전면허 행정처분 사건", "role": "운전자",
        "event": "운전면허 정지처분을 받았다", "event_adn": "운전면허 정지처분을 받은",
        "ask": "시·도경찰청장에게 이의를 신청할 수 있는 기간의 마지막 날",
    },
    {
        "rule_id": "traffic_fine_10d",
        "period_name": "범칙금 1차 납부기간(도로교통법)",
        "value": 10, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "범칙금 납부통고서를 받은 날",
        "cites": (("period", "도로교통법", "제164조", 1), ("start", "도로교통법", "제164조", 1), *_ADMIN_DAYS),
        "case": "교통 법규 위반 사건", "role": "운전자",
        "event": "경찰서장으로부터 범칙금 납부통고서를 받았다", "event_adn": "경찰서장으로부터 범칙금 납부통고서를 받은",
        "ask": "범칙금을 내야 하는 1차 납부기간의 마지막 날",
    },
    {
        "rule_id": "minor_offense_fine_10d",
        "period_name": "범칙금 1차 납부기간(경범죄 처벌법)",
        "value": 10, "unit": "day", "first_day": "excluded", "end_rule": "extend",
        "start_kind": "통고처분서를 받은 날",
        "cites": (("period", "경범죄 처벌법", "제8조", 1), ("start", "경범죄 처벌법", "제8조", 1), *_ADMIN_DAYS),
        "case": "경범죄 사건", "role": "범칙자",
        "event": "경찰서장으로부터 통고처분서를 받았다", "event_adn": "경찰서장으로부터 통고처분서를 받은",
        "ask": "범칙금을 납부하여야 하는 1차 납부기간의 마지막 날",
    },
)  # fmt: skip

#: 조 글 sha256 — (법령 이름, 조 열쇠) → sha256(NFC 조 글). 값은 위 승인 판 법령 정제 문서에서 잼 ㉠(개발 스크립트 — 회차 5 메모)
ARTICLE_SHA256: Mapping[tuple[str, str], str] = {
    ("경범죄 처벌법", "제8조"): "f910f40c5cd8506fdfe12e5f824dacda2737da2f4b5dc1ab0bb7e28c778dff4c",
    ("도로교통법", "제164조"): "7521ee9419d1f244c9b3a3e72540446cd27f42ca328fbdfd3c2e23270b428915",
    ("도로교통법", "제94조"): "b0929e20d6e5341684d3cfd4a7d2e12f9b43b50a8f23209b5088236c03388b6d",
    ("민법", "제157조"): "d6a6b2a209bbb0e6d502fc903c2a73dbfb5cac08c724ef79767dd3ccc5b53576",
    ("민법", "제159조"): "b543135915cd0a98bf5faa43388057c6d1a332c778e914f67c3e166e78b7b5ab",
    ("민법", "제160조"): "25ebf8c43d28d53757fcb862435b521659c02e5b9744151418544c387900b5fb",
    ("민법", "제161조"): "8aa107dded29814d503ea76092325ae5f808e51cde78902083a96874c4ba25e2",
    ("민사소송법", "제170조"): "aeaedf855906817e4a02a22158cacf5a5f49fa60bdf3488557627c09976cb2d2",
    ("즉결심판에 관한 절차법", "제14조"): "065caea71b7d224a46ad85f284febbb6d2efdba1d267d3b831ee43be59202126",
    ("즉결심판에 관한 절차법", "제19조"): "0e335be1f7460d4ce040f99dc313b4e7dc4e4bbd81c97d94b223e30fd4ae5ea4",
    ("질서위반행위규제법", "제20조"): "f5b0d573ca6069f935434a106efa13d9fcfe42c26ee1fc155726d55e6ee9079c",
    ("행정기본법", "제6조"): "96199145da4d68624115971ca224ec90ea5d27d3b3d921e62de4e20ef94f4e31",
    ("행정소송법", "제20조"): "4002d97e5a9fd104fd74aeafee7b441b9985d023e0b33ddd24698207f0492995",
    ("행정소송법", "제8조"): "53eefa4d440d1eb825ca94781968a79a8ab978ba2bd45c199d23d37ac89fcafb",
    ("행정심판법", "제27조"): "1f161c645b1a4962eab5d15c4d02d87eec217ed219e03e4230cbbebdd00c141e",
    ("형사소송법", "제260조"): "3b44e4e6f737d185db6ec969ccbbaedcdbc5a8e1bd7e6eba2a77debc8250c534",
    ("형사소송법", "제343조"): "dd245a1710041e44b79511326d29928ec2a0642e27fb42a553d6d9ef2439b056",
    ("형사소송법", "제358조"): "b4888088e56e574e97d101e3a9441f8dfdade1c0285e12d6ecbe68de782cc4bc",
    ("형사소송법", "제361조의3"): "4edf444f42545e3d01f1efb402e4f67a2d03be3b148a6383914a69634e3425fc",
    ("형사소송법", "제374조"): "cebee6d054ddeef20593fc387f126f412f7643ea1f6a1215fcbad7d413e8a930",
    ("형사소송법", "제379조"): "3fbb855bafad71a678259caae877a8a2c88ed0ded8d52865cf0744c90c399460",
    ("형사소송법", "제405조"): "71c563bbcb6ce2604508a27a735f30391d50bc52bc34a52ecb5a86ca0c2cc9f5",
    ("형사소송법", "제453조"): "d182ce016e081e53612550d7e7cfbf0651707a2128231905c97bd59b076fc704",
    ("형사소송법", "제66조"): "461a49e5f131807a6d4095c3392b6c6175f2d6b3755206936a5c8e796a863965",
}  # fmt: skip

_NO_SPACE = re.compile(r"\s+")


def article_key(law: str, art: str) -> str:
    """`article-1` 열쇠 — 검증기 공용 정규화(§5.5)와 같은 함수로."""
    keys = VN.article_keys(f"{law} {art}")
    if len(keys) != 1:
        raise ValueError(f"조 열쇠를 하나로 만들지 못함: {law} {art} → {keys}")
    return keys[0]


def article_text(doc_text: str, art: str) -> str | None:
    """법령 문서 글 → 그 조의 글(「삭제」가 아닌 첫 것, NFC). 없으면 None."""
    for k, _t, b in articles.parse(doc_text):
        if k == art and b and not b.startswith("삭제"):
            return unicodedata.normalize("NFC", b)
    return None


def text_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: 조 글 끝에 붙어 오는 편·장·절·관 제목 줄(렌더러가 조 사이에 둔 구조 줄 — 조 본문이 아님). 발췌·참고 조문에서만 뗌(sha 는 조 글 그대로)
STRUCT_LINE = re.compile(r"^제\s*\d+\s*(?:편|장|절|관)(?:\s|$)")


def paragraph(text: str, para: int | None) -> str | None:
    """조 글 → 그 항(「①」 등으로 시작하는 줄과 그 아래 호 줄). para 가 None 이면 조 글 전체. 못 찾으면 None. 편·장·절·관 제목 줄은 뗌."""
    lines = [ln for ln in text.split("\n") if not STRUCT_LINE.match(ln.strip())]
    if para is None:
        return "\n".join(lines).strip() or None
    mark = CIRCLED[para - 1]
    out: list[str] = []
    for ln in lines:
        head = ln.lstrip("- ").lstrip()
        if head.startswith(mark):
            out = [ln]
            continue
        if out:
            if any(head.startswith(c) for c in CIRCLED):
                break
            out.append(ln)
    return "\n".join(out).strip() or None


def laws() -> list[str]:
    return sorted({law for r in RULES for _role, law, _a, _p in r["cites"]})


def rule_articles(rule: Mapping[str, Any]) -> list[tuple[str, str]]:
    """규칙 행이 기대는 (법령 이름, 조 열쇠) — 인용 순서, 겹침 없음."""
    seen: list[tuple[str, str]] = []
    for _role, law, art, _p in rule["cites"]:
        if (law, art) not in seen:
            seen.append((law, art))
    return seen


def period_cite(rule: Mapping[str, Any]) -> tuple[str, str, int | None]:
    for role, law, art, para in rule["cites"]:
        if role == "period":
            return law, art, para
    raise ValueError(f"{rule['rule_id']}: period 인용이 없음")


def canonical(rule: Mapping[str, Any]) -> dict[str, Any]:
    """판정 시트 열쇠·규칙 행 지문에 쓰는 규칙 행의 뜻 칸(틀 문구 제외)."""
    return {
        "rule_id": rule["rule_id"],
        "period_name": rule["period_name"],
        "value": rule["value"],
        "unit": rule["unit"],
        "first_day": rule["first_day"],
        "end_rule": rule["end_rule"],
        "start_kind": rule["start_kind"],
        "cites": [list(c) for c in rule["cites"]],
        "articles": {
            article_key(law, art): ARTICLE_SHA256.get((law, art))
            for law, art in rule_articles(rule)
        },
    }


def rule_digest(rule: Mapping[str, Any]) -> str:
    return text_sha(json.dumps(canonical(rule), ensure_ascii=False, sort_keys=True))


def problems(templates: Sequence[str]) -> list[str]:
    """규칙표 꼴 검사(계약 상수 — 시작 전·단위 시험): 행 수 10~20 · id 겹침 · 단위·초일·말일 값 · period 인용 하나 · 인용 역할 · 틀 ≥ 4 · 조 sha 있음 · 물음이 「날」로 끝남."""
    out: list[str] = []
    if not 10 <= len(RULES) <= 20:
        out.append(f"행 수 {len(RULES)} 이 10~20 밖(D2-0489 [4](가))")
    ids = [r["rule_id"] for r in RULES]
    if len(set(ids)) != len(ids):
        out.append("rule_id 겹침")
    if len(templates) < 4:
        out.append(f"틀 {len(templates)} 개 < 4")
    for r in RULES:
        rid = r["rule_id"]
        if r["unit"] not in ("day", "month", "year") or r["first_day"] not in (
            "excluded",
            "included",
        ):
            out.append(f"{rid}: 단위·초일 값")
        if r["end_rule"] not in ("extend", "no_extend"):
            out.append(f"{rid}: 말일 처리 값")
        if sum(1 for c in r["cites"] if c[0] == "period") != 1:
            out.append(f"{rid}: period 인용이 하나가 아님")
        if any(c[0] not in CITE_ROLES for c in r["cites"]):
            out.append(f"{rid}: 인용 역할 목록 밖")
        if r["unit"] in ("month", "year") and not any(c[0] == "calendar" for c in r["cites"]):
            out.append(f"{rid}: 월·연 기간인데 역에 의한 계산 근거가 없음")
        for law, art in rule_articles(r):
            if (law, art) not in ARTICLE_SHA256:
                out.append(f"{rid}: {law} {art} 의 조 글 sha256 이 없음")
        if not str(r["ask"]).endswith("날"):
            out.append(f"{rid}: 물음이 「날」로 끝나지 않음")
        for k in ("case", "role", "event", "event_adn", "period_name", "start_kind"):
            if not str(r.get(k) or "").strip():
                out.append(f"{rid}: {k} 빔")
    return out
