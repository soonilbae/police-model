# SPDX-License-Identifier: Apache-2.0
"""죄명 표 `offense-1`(계약 상수 — docs/tools/casegen.md §4.3). 순수 데이터 모듈(표준 라이브러리만, 다른 모듈을 import 하지 않음) —
검사 모듈 `casecheck.py` 와 함께 eval `gensheet` ④ 의 기계 사본 묶음에 든다(계약 §5 〔GA18〕).

행 = {offense, case_names[], victims[], property, max_years|null, law_doc, article, phrase, sensitive_slots[], prosecution|null}.
- `offense`·`case_names`: 판결 죄명(원천 칸 `사건명` 을 「·」로 나눈 낱말, 공백 뺌) — 판결의 죄명이 표에 있는지는 이 이름으로 가린다(제목·본문 휴리스틱 아님).
- `victims` ⊆ {individual, org, state, none} · `property`: 재산범죄(피해금액 칸이 뜻을 가짐) · `max_years`: 법정형 장기(무기·사형 = 99, 항마다 달라 하나로 못 정하면 null —
  체포 요건 꼴을 배정하지 않음) · `phrase`: 현행 조문 본문에 글자 그대로 있어야 하는 법정형 구절(시작 전 검사 inputs.offense_phrases_present) ·
  `sensitive_slots`: 결론 민감 칸(바꾼 사실 kind 가 여기 닿으면 탈락 — §5.3) · `prosecution`: 소추조건 {kind: no_will(반의사불벌)|complaint(친고), article, phrase}
  (구절은 그 조 현행 본문에 글자 그대로 — 같은 시작 전 검사).
- 출발점 = 시범 검사기 15 행(㉡ work/casesynth-trial/check.py) + 학습 몫 형사 판결 후보의 사건명 빈도 상위(㉠ 구현 회차 CG1 셈 — 사건명 낱말 빈도, 경찰 실무 관련).
  성범죄·선거·조세·증권·아동 사건은 첫 판에 넣지 않음(서사의 위험·법리 복잡 — 두 에이전트 판정 뒤 넓힘, measure casegen.offense_coverage 로 덮는 몫을 봄).
- **채택은 두 에이전트 판정(`sheet --frame offense_table` → 판정 파일 → config casegen.offense_table_review)으로만** — 이 표의 행은 판정 전에는 하나도 쓰이지 않음(§4.3).
"""

from __future__ import annotations

import hashlib
import json

OFFENSE_TABLE_VERSION = "offense-1"
VICTIM_KINDS = ("individual", "org", "state", "none")
SENSITIVE_SLOTS = (
    "amount",
    "age",
    "time_of_day",
    "relation",
    "count",
    "injury",
    "weapon",
    "status",
    "place",
)
PROSECUTION_KINDS = ("no_will", "complaint")
HY = "형법"
SG = "특정경제범죄가중처벌등에관한법률"
TK = "특정범죄가중처벌등에관한법률"
RD = "도로교통법"
TA = "교통사고처리특례법"
ICT = "정보통신망이용촉진및정보보호등에관한법률"
DR = "마약류관리에관한법률"

ROWS: tuple[dict[str, object], ...] = (
    {
        "offense": "사기",
        "case_names": ["사기"],
        "victims": ["individual", "org", "state"],
        "property": True,
        "max_years": 20,
        "law_doc": HY,
        "article": "제347조",
        "phrase": "20년 이하의 징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "사기미수",
        "case_names": ["사기미수"],
        "victims": ["individual", "org", "state"],
        "property": True,
        "max_years": 20,
        "law_doc": HY,
        "article": "제347조",
        "phrase": "20년 이하의 징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "횡령",
        "case_names": ["횡령"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 5,
        "law_doc": HY,
        "article": "제355조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "배임",
        "case_names": ["배임"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 5,
        "law_doc": HY,
        "article": "제355조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "업무상횡령",
        "case_names": ["업무상횡령"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 10,
        "law_doc": HY,
        "article": "제356조",
        "phrase": "10년 이하의 징역",
        "sensitive_slots": ["amount", "relation", "status"],
        "prosecution": None,
    },
    {
        "offense": "업무상배임",
        "case_names": ["업무상배임"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 10,
        "law_doc": HY,
        "article": "제356조",
        "phrase": "10년 이하의 징역",
        "sensitive_slots": ["amount", "relation", "status"],
        "prosecution": None,
    },
    {
        "offense": "사문서위조",
        "case_names": ["사문서위조"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제231조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": None,
    },
    {
        "offense": "위조사문서행사",
        "case_names": ["위조사문서행사"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제234조",
        "phrase": "그 각 죄에 정한 형에 처한다",
        "sensitive_slots": ["status"],
        "prosecution": None,
    },
    {
        "offense": "상해",
        "case_names": ["상해"],
        "victims": ["individual"],
        "property": False,
        "max_years": 7,
        "law_doc": HY,
        "article": "제257조",
        "phrase": "7년 이하의 징역",
        "sensitive_slots": ["injury", "weapon", "count", "relation"],
        "prosecution": None,
    },
    {
        "offense": "폭행",
        "case_names": ["폭행"],
        "victims": ["individual"],
        "property": False,
        "max_years": 2,
        "law_doc": HY,
        "article": "제260조",
        "phrase": "2년 이하의 징역",
        "sensitive_slots": ["weapon", "count", "relation", "injury"],
        "prosecution": {
            "kind": "no_will",
            "article": "제260조",
            "phrase": "피해자의 명시한 의사에 반하여 공소를 제기할 수 없다",
        },
    },
    {
        "offense": "협박",
        "case_names": ["협박"],
        "victims": ["individual"],
        "property": False,
        "max_years": 3,
        "law_doc": HY,
        "article": "제283조",
        "phrase": "3년 이하의 징역",
        "sensitive_slots": ["weapon", "count", "relation"],
        "prosecution": {
            "kind": "no_will",
            "article": "제283조",
            "phrase": "피해자의 명시한 의사에 반하여 공소를 제기할 수 없다",
        },
    },
    {
        "offense": "업무방해",
        "case_names": ["업무방해"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제314조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["count"],
        "prosecution": None,
    },
    {
        "offense": "절도",
        "case_names": ["절도"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 6,
        "law_doc": HY,
        "article": "제329조",
        "phrase": "6년 이하의 징역",
        "sensitive_slots": ["time_of_day", "place", "weapon", "count", "relation"],
        "prosecution": None,
    },
    {
        "offense": "재물손괴",
        "case_names": ["재물손괴", "재물손괴등"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 3,
        "law_doc": HY,
        "article": "제366조",
        "phrase": "3년이하의 징역",
        "sensitive_slots": ["weapon", "count"],
        "prosecution": None,
    },
    {
        "offense": "공갈",
        "case_names": ["공갈"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 10,
        "law_doc": HY,
        "article": "제350조",
        "phrase": "10년 이하의 징역",
        "sensitive_slots": ["amount", "weapon", "count", "relation"],
        "prosecution": None,
    },
    {
        "offense": "무고",
        "case_names": ["무고"],
        "victims": ["state"],
        "property": False,
        "max_years": 10,
        "law_doc": HY,
        "article": "제156조",
        "phrase": "10년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": None,
    },
    {
        "offense": "위증",
        "case_names": ["위증"],
        "victims": ["state"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제152조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": None,
    },
    {
        "offense": "명예훼손",
        "case_names": ["명예훼손"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": None,
        "law_doc": HY,
        "article": "제307조",
        "phrase": "2년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": {
            "kind": "no_will",
            "article": "제312조",
            "phrase": "피해자의 명시한 의사에 반하여 공소를 제기할 수 없다",
        },
    },
    {
        "offense": "모욕",
        "case_names": ["모욕"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 1,
        "law_doc": HY,
        "article": "제311조",
        "phrase": "1년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": {
            "kind": "complaint",
            "article": "제312조",
            "phrase": "고소가 있어야 공소를 제기할 수 있다",
        },
    },
    {
        "offense": "공무집행방해",
        "case_names": ["공무집행방해"],
        "victims": ["state"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제136조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status", "weapon", "count"],
        "prosecution": None,
    },
    {
        "offense": "위계공무집행방해",
        "case_names": ["위계공무집행방해"],
        "victims": ["state"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제137조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": None,
    },
    {
        "offense": "업무상과실치사",
        "case_names": ["업무상과실치사"],
        "victims": ["individual"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제268조",
        "phrase": "5년 이하의 금고",
        "sensitive_slots": ["injury", "status"],
        "prosecution": None,
    },
    {
        "offense": "업무상과실치상",
        "case_names": ["업무상과실치상"],
        "victims": ["individual"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제268조",
        "phrase": "5년 이하의 금고",
        "sensitive_slots": ["injury", "status"],
        "prosecution": None,
    },
    {
        "offense": "뇌물수수",
        "case_names": ["뇌물수수"],
        "victims": ["state"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제129조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status", "amount"],
        "prosecution": None,
    },
    {
        "offense": "뇌물공여",
        "case_names": ["뇌물공여"],
        "victims": ["state"],
        "property": False,
        "max_years": 5,
        "law_doc": HY,
        "article": "제133조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["status", "amount"],
        "prosecution": None,
    },
    {
        "offense": "주거침입",
        "case_names": ["주거침입"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 3,
        "law_doc": HY,
        "article": "제319조",
        "phrase": "3년 이하의 징역",
        "sensitive_slots": ["time_of_day", "place", "count"],
        "prosecution": None,
    },
    {
        "offense": "살인",
        "case_names": ["살인"],
        "victims": ["individual"],
        "property": False,
        "max_years": 99,
        "law_doc": HY,
        "article": "제250조",
        "phrase": "사형, 무기 또는 5년 이상의 징역",
        "sensitive_slots": ["relation", "weapon"],
        "prosecution": None,
    },
    {
        "offense": "배임수재",
        "case_names": ["배임수재"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 5,
        "law_doc": HY,
        "article": "제357조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["amount", "status"],
        "prosecution": None,
    },
    {
        "offense": "배임증재",
        "case_names": ["배임증재"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 2,
        "law_doc": HY,
        "article": "제357조",
        "phrase": "2년 이하의 징역",
        "sensitive_slots": ["amount", "status"],
        "prosecution": None,
    },
    {
        "offense": "특정경제범죄가중처벌등에관한법률위반(사기)",
        "case_names": ["특정경제범죄가중처벌등에관한법률위반(사기)"],
        "victims": ["individual", "org", "state"],
        "property": True,
        "max_years": 99,
        "law_doc": SG,
        "article": "제3조",
        "phrase": "3년 이상의 유기징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "특정경제범죄가중처벌등에관한법률위반(횡령)",
        "case_names": ["특정경제범죄가중처벌등에관한법률위반(횡령)"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 99,
        "law_doc": SG,
        "article": "제3조",
        "phrase": "3년 이상의 유기징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "특정경제범죄가중처벌등에관한법률위반(배임)",
        "case_names": ["특정경제범죄가중처벌등에관한법률위반(배임)"],
        "victims": ["individual", "org"],
        "property": True,
        "max_years": 99,
        "law_doc": SG,
        "article": "제3조",
        "phrase": "3년 이상의 유기징역",
        "sensitive_slots": ["amount", "relation"],
        "prosecution": None,
    },
    {
        "offense": "마약류관리에관한법률위반(향정)",
        "case_names": ["마약류관리에관한법률위반(향정)"],
        "victims": ["none"],
        "property": False,
        "max_years": 10,
        "law_doc": DR,
        "article": "제60조",
        "phrase": "10년 이하의 징역",
        "sensitive_slots": ["count", "amount"],
        "prosecution": None,
    },
    {
        "offense": "도로교통법위반(무면허운전)",
        "case_names": ["도로교통법위반(무면허운전)"],
        "victims": ["none"],
        "property": False,
        "max_years": 1,
        "law_doc": RD,
        "article": "제152조",
        "phrase": "1년 이하의 징역",
        "sensitive_slots": ["count"],
        "prosecution": None,
    },
    {
        "offense": "도로교통법위반(음주운전)",
        "case_names": ["도로교통법위반(음주운전)"],
        "victims": ["none"],
        "property": False,
        "max_years": None,
        "law_doc": RD,
        "article": "제148조의2",
        "phrase": "1년 이상 5년 이하의 징역",
        "sensitive_slots": ["count", "status"],
        "prosecution": None,
    },
    {
        "offense": "도로교통법위반(사고후미조치)",
        "case_names": ["도로교통법위반(사고후미조치)"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": 5,
        "law_doc": RD,
        "article": "제148조",
        "phrase": "5년 이하의 징역",
        "sensitive_slots": ["injury"],
        "prosecution": None,
    },
    {
        "offense": "교통사고처리특례법위반",
        "case_names": ["교통사고처리특례법위반", "교통사고처리특례법위반(치상)"],
        "victims": ["individual"],
        "property": False,
        "max_years": 5,
        "law_doc": TA,
        "article": "제3조",
        "phrase": "5년 이하의 금고",
        "sensitive_slots": ["injury", "status"],
        "prosecution": {
            "kind": "no_will",
            "article": "제3조",
            "phrase": "피해자의 명시적인 의사에 반하여 공소(公訴)를 제기할 수 없다",
        },
    },
    {
        "offense": "정보통신망이용촉진및정보보호등에관한법률위반(명예훼손)",
        "case_names": ["정보통신망이용촉진및정보보호등에관한법률위반(명예훼손)"],
        "victims": ["individual", "org"],
        "property": False,
        "max_years": None,
        "law_doc": ICT,
        "article": "제70조",
        "phrase": "3년 이하의 징역",
        "sensitive_slots": ["status"],
        "prosecution": {
            "kind": "no_will",
            "article": "제70조",
            "phrase": "피해자가 구체적으로 밝힌 의사에 반하여 공소를 제기할 수 없다",
        },
    },
    {
        "offense": "특정범죄가중처벌등에관한법률위반(도주치상)",
        "case_names": ["특정범죄가중처벌등에관한법률위반(도주치상)"],
        "victims": ["individual"],
        "property": False,
        "max_years": None,
        "law_doc": TK,
        "article": "제5조의3",
        "phrase": "1년 이상의 유기징역",
        "sensitive_slots": ["injury"],
        "prosecution": None,
    },
    {
        "offense": "특정범죄가중처벌등에관한법률위반(도주치사)",
        "case_names": ["특정범죄가중처벌등에관한법률위반(도주치사)"],
        "victims": ["individual"],
        "property": False,
        "max_years": 99,
        "law_doc": TK,
        "article": "제5조의3",
        "phrase": "무기 또는 5년 이상의 징역",
        "sensitive_slots": ["injury"],
        "prosecution": None,
    },
)

#: 사망 결과 죄(피해자가 진술·고소하지 못함 — K3)
DEATH_MARKS = ("치사", "살인", "살해")


def name_key(s: str) -> str:
    """판결 죄명 열쇠 — 공백 뺌·가운뎃점 하나로·끝의 「등」 뗌은 하지 않음(「등」이 붙은 사건명은 표에 없는 죄가 더 있다는 뜻)."""
    return "".join(str(s).split()).replace("·", "ㆍ")


def row_key(row: dict[str, object]) -> str:
    return f"{row['law_doc']}|{row['article']}"


def row_id(row: dict[str, object]) -> str:
    """판정 파일의 행 id — 「<죄명>@<행 내용 sha256 앞 12>」(행을 고치면 id 가 바뀌어 옛 판정이 그 행을 덮지 못함)."""
    body = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{row['offense']}@{hashlib.sha256(body.encode('utf-8')).hexdigest()[:12]}"


def by_case_name() -> dict[str, dict[str, object]]:
    out: dict[str, dict[str, object]] = {}
    for r in ROWS:
        for n in r["case_names"]:  # type: ignore[union-attr]
            out[name_key(str(n))] = r
    return out


def table_digest() -> str:
    body = json.dumps(list(ROWS), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def is_death(offense: str) -> bool:
    return any(m in offense for m in DEATH_MARKS)


__all__ = [
    "OFFENSE_TABLE_VERSION",
    "PROSECUTION_KINDS",
    "ROWS",
    "SENSITIVE_SLOTS",
    "VICTIM_KINDS",
    "by_case_name",
    "is_death",
    "name_key",
    "row_id",
    "row_key",
    "table_digest",
]
