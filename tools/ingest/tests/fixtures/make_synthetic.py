# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글·박스문자 문자열은 의도, pyarrow 는 build 안에서 늦게 import, print 는 CLI 안내
"""순수 합성 fixture — 실제 원천 문장을 한 줄도 담지 않는 ingest 입력(test-engineer, 계약 판 3).

D2-0059 ③: 골든·smoke fixture 는 **합성본만 커밋**한다. 이 스크립트(생성기)와 이 파일 안의 기대값(EXPECT)이
커밋 대상이고, 만든 corpus 는 시험 세션마다 임시 디렉터리에 새로 만든다(git 에 넣지 않음).
문장·이름·번호는 모두 지어낸 것이다(법령ID 99xxxx, 행정규칙ID 99xxxxx, 판례일련번호 99xxxxxx — 실제 원천 번호 범위 밖).

모양(필드 이름·중첩)만 원천 API 응답을 따른다 — docs/tools/ingest.md §2.1 의 「이 판이 기대하는 모양」.
기대값은 구현을 보지 않고 계약(ingest.md 판 3 §2.2·§2.6·§3·§4.1·§5, tool.toml [measures])에서 손으로 도출했다.

    python3 -I make_synthetic.py --out <디렉터리>     # <디렉터리>/lawcorpus/... 를 만든다
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

# ── 법령: 괘선 표 둘(하나는 병합 칸 → 코드 블록 원문 보존, 하나는 고른 칸 → GFM) ──────────────────────────────

LAW_KEY = "9900012099010100001"
LAW_FILE = "lawcorpus/data/raw/990001_990001.json"

# 병합 칸(둘째 내용 줄의 세로선 위치가 첫째와 다름 → 조건 1 merged_columns → fallback).
# 줄머리 공백 2칸·줄 안 공백·끝 공백을 일부러 넣었다: fallback 코드 블록은 정규화 1~5 만 거치고(6 줄 단위 공백 정리 없음)
# 빈 줄만 지운다(ingest.md §4.1) — 그래서 표 줄은 바이트 그대로 남아야 한다. (공백만 있는 줄은 박스문자가 없어 표 구간을
# 끊으므로 — 「박스문자가 든 줄이 연속된 구간」 — 표 안에 넣지 않았다.)
MERGED_TABLE = [
    "  ┌────┬────┐",
    "  │구분│내용│",
    "  ├────┴────┤",
    "  │ 가상합계칸 │   ",
    "  └─────────┘",
]
UNIFORM_TABLE = [
    "┌──────┬──────┐",
    "│항목  │값    │",
    "├──────┼──────┤",
    "│가상A │하나  │",
    "└──────┴──────┘",
]

# 판 4(ingest.md §4.1 「박스문자 표」) — 별표 밖 본문 필드의 괘선. 별표 밖 괘선 줄 = 앞 공백을 뺀 첫 글자가 박스문자인 줄
RULE_LINE = "──────────"  # 한 줄 구간 → too_small fallback 코드 블록(0열, 조 본문 문단)
MIDLINE_FORMULA = "초과 가상금 ─────"  # 줄 중간 괘선(산식 줄) → 산문
MIDLINE_IMG_SRC = (
    '가상 그림 앞 글자 <img src="x.gif">┌──┐│가│└──┘</img> 뒤 글자'  # 대체 글자 한 줄 표 → 산문
)
MIDLINE_IMG_OUT = "┌──┐│가│└──┘"
HO_FIRST = "1. 가상 첫째 호"
HO_AFTER = "가상 첫째 호의 표 뒤 문장"
MOK_FIRST = "가. 가상 목 첫 줄"
MOK_AFTER = "가상 목의 표 뒤 문장"
MOK_NEXT = "나. 다음 가상 목"
HO_RULE_FIRST = "──── 가상 둘째 호 첫 줄이 가로선으로 시작"  # 항목 첫 줄은 표 후보가 아님 → 목록 줄
HEAD_SAME_LINE = "┌──┐ 가상 머리 줄 뒤 괘선 글자"
ADDENDA_HEAD_SAME_LINE = "┌─┐ 가상 부칙 머리 뒤 괘선 글자"
ODD_BOX_TABLE = ["┍┑", "│가상특수칸│", "┕┙"]
ODD_BEFORE = "가상 특수 모서리 앞 문장."
ODD_AFTER = "가상 특수 모서리 뒤 문장."
HO_TABLE_END = "1. 가상 표로 끝나는 호"  # 판 5: 표로 끝난 항목 뒤 빈 줄
HO_AFTER_TABLE = "2. 가상 표 다음 호"
ADM_ITEM_TABLE_END = (
    "제2조(표항) ① 가상 첫째 항은 표로 끝난다.<table><tr><td>열가</td><td>열나</td></tr>"
    "<tr><td>값가</td><td>값나</td></tr></table>② 가상 둘째 항은 표 바로 뒤에 온다."
)
ADDENDA_BEFORE = "가상 부칙 표 앞 문장."
ADDENDA_AFTER = "가상 부칙 표 뒤 문장."

LAW = {
    "법령": {
        "법령키": LAW_KEY,
        "기본정보": {
            "법령명_한글": "시험용 가상 관리 법률",
            "법령ID": "990001",
            "공포번호": "00001",
            "공포일자": "20990101",
            "시행일자": "20990101",
            "제개정구분": "제정",
            "언어": "한글",
            "법종구분": {"content": "법률", "법종구분코드": "A0002"},
            "소관부처": {"content": "가상부", "소관부처코드": "0000001"},
        },
        "조문": {
            "조문단위": [
                {
                    "조문번호": "1",
                    "조문키": "0001001",
                    "조문여부": "조문",
                    "조문제목": "목적",
                    "조문내용": "제1조(목적) 이 가상 법률은 시험 도구가 문장을 잃지 않는지 보려고 지어낸 것이다.",
                },
                {
                    "조문번호": "2",
                    "조문키": "0002001",
                    "조문여부": "조문",
                    "조문제목": "용어",
                    "조문내용": "제2조(용어)",
                    "항": [
                        {"항번호": "①", "항내용": "① 가상 용어는 시험 실행 안에서만 뜻을 가진다."}
                    ],
                },
                # 판 4: 조 본문 문단 안 괘선 — 한 줄 가로선(too_small 코드 블록) / 줄 중간 괘선 두 가지(산문)
                {
                    "조문번호": "3",
                    "조문키": "0003001",
                    "조문여부": "조문",
                    "조문제목": "산식",
                    "조문내용": "\n".join(
                        [
                            "제3조(산식) 가상 산식은 다음과 같다.",
                            RULE_LINE,
                            MIDLINE_FORMULA,
                            MIDLINE_IMG_SRC,
                        ]
                    ),
                },
                # 판 4: 항·호·목 안 괘선 — 호 안 고른 표(GFM), 목 안 병합 표(fallback), 첫 줄이 가로선인 호(표 후보 아님)
                {
                    "조문번호": "4",
                    "조문키": "0004001",
                    "조문여부": "조문",
                    "조문제목": "표목록",
                    "조문내용": "제4조(표목록)",
                    "항": [
                        {
                            "항번호": "①",
                            "항내용": "① 가상 항 본문이다.",
                            "호": [
                                {
                                    "호번호": "1.",
                                    "호내용": "\n".join([HO_FIRST, *UNIFORM_TABLE, HO_AFTER]),
                                    "목": [
                                        {
                                            "목번호": "가.",
                                            "목내용": [[MOK_FIRST, *MERGED_TABLE, MOK_AFTER]],
                                        },
                                        {"목번호": "나.", "목내용": MOK_NEXT},
                                    ],
                                },
                                {"호번호": "2.", "호내용": HO_RULE_FIRST},
                            ],
                        }
                    ],
                },
                # 되돌림 2(tool-builder 제안, ingest.md §11.3 「머리와 같은 줄」): 조 머리와 같은 원천 줄에 이어 오는 괘선 글자는 표 후보 아님
                {
                    "조문번호": "5",
                    "조문키": "0005001",
                    "조문여부": "조문",
                    "조문제목": "머리",
                    "조문내용": "제5조(머리) " + HEAD_SAME_LINE,
                },
                # 판 5(ingest 회차 3): 표로 끝나는 호 바로 뒤 다음 호 — 표 뒤 빈 줄 없이 `  - 2.` 가 붙던 결함(table_unseparated)
                {
                    "조문번호": "6",
                    "조문키": "0006001",
                    "조문여부": "조문",
                    "조문제목": "표끝",
                    "조문내용": "제6조(표끝)",
                    "항": [
                        {
                            "항번호": "①",
                            "항내용": "① 가상 표끝 항 본문이다.",
                            "호": [
                                {
                                    "호번호": "1.",
                                    "호내용": "\n".join([HO_TABLE_END, *UNIFORM_TABLE]),
                                },
                                {"호번호": "2.", "호내용": HO_AFTER_TABLE},
                            ],
                        }
                    ],
                },
            ]
        },
        "부칙": {
            "부칙단위": [
                {
                    "부칙키": "2099010100001",
                    "부칙공포일자": "20990101",
                    "부칙공포번호": "00001",
                    "부칙내용": [
                        ["부칙 <제1호,2099.1.1>", "가상 법률은 시험을 돌리는 동안에만 쓴다."]
                    ],
                },
                # 판 4: 부칙 안 여러 줄 괘선 표(줄머리 공백 포함, 병합 칸) → 0열 울타리 안 원문 그대로
                {
                    "부칙키": "2099020100002",
                    "부칙공포일자": "20990201",
                    "부칙공포번호": "00002",
                    "부칙내용": [
                        ["부칙 <제2호,2099.2.1>", ADDENDA_BEFORE, *MERGED_TABLE, ADDENDA_AFTER]
                    ],
                },
                # 부칙 머리와 같은 원천 줄에 이어 오는 괘선 글자
                {
                    "부칙키": "2099030100003",
                    "부칙공포일자": "20990301",
                    "부칙공포번호": "00003",
                    "부칙내용": [["부칙 <제3호,2099.3.1> " + ADDENDA_HEAD_SAME_LINE]],
                },
            ]
        },
        "별표": {
            "별표단위": [
                {
                    "별표키": "000100",
                    "별표번호": "0001",
                    "별표가지번호": "00",
                    "별표구분": "별표",
                    "별표제목": "가상 병합 구분표",
                    "별표내용": [MERGED_TABLE],
                },
                {
                    "별표키": "000200",
                    "별표번호": "0002",
                    "별표가지번호": "00",
                    "별표구분": "별표",
                    "별표제목": "가상 고른 구분표",
                    "별표내용": [UNIFORM_TABLE],
                },
                # 되돌림 2: 옛 BOX 집합 밖 박스문자(┍┑┕┙, U+2500–257F 안)만 있는 줄도 별표 괘선 줄 → 한 내용 행 → too_small 코드 블록
                {
                    "별표키": "000300",
                    "별표번호": "0003",
                    "별표가지번호": "00",
                    "별표구분": "별표",
                    "별표제목": "가상 특수 모서리표",
                    "별표내용": [[ODD_BEFORE, *ODD_BOX_TABLE, ODD_AFTER]],
                },
            ]
        },
    }
}

# ── 판례: data_prec 조인은 사건종류코드만(D2-0059 ④). 법원종류코드는 색인에 있으나 모두 빈 값 ─────────────────

PREC_COLUMNS = (
    "판례정보일련번호",
    "사건명",
    "사건번호",
    "선고일자",
    "선고",
    "법원명",
    "사건종류명",
    "판결유형",
    "판시사항",
    "판결요지",
    "참조조문",
    "참조판례",
    "전문",
    "데이터출처명",
)
PREC_ROWS = [
    # 짝 있음·코드 있음
    dict(
        판례정보일련번호=99000001,
        사건명="가상 손해배상",
        사건번호="2099다1",
        선고일자=20990102,
        선고="선고",
        법원명="대법원",
        사건종류명="민사",
        판결유형="판결",
        판시사항="가상 판시 문장이다.",
        판결요지="가상 요지 문장이다.",
        참조조문="가상법 제1조",
        참조판례=None,
        전문="【원고】\n홍가상\n【이 유】\n가상 이유 문장이다.",
        데이터출처명="대법원",
    ),
    # 짝 있음·코드 빈 값 → 사건종류코드 null + join_empty_values
    dict(
        판례정보일련번호=99000002,
        사건명="가상 대여금",
        사건번호="2099다2",
        선고일자=20990103,
        선고="선고",
        법원명="가상지방법원",
        사건종류명="민사",
        판결유형="판결",
        판시사항=None,
        판결요지=None,
        참조조문=None,
        참조판례=None,
        전문="【이 유】\n둘째 가상 이유 문장이다.",
        데이터출처명="하급심",
    ),
    # 짝 없음 → 사건종류코드 null + join_unmatched
    dict(
        판례정보일련번호=99000003,
        사건명="가상 사기",
        사건번호="2099도3",
        선고일자=20990104,
        선고="선고",
        법원명="대법원",
        사건종류명="형사",
        판결유형="판결",
        판시사항="셋째 가상 판시.",
        판결요지=None,
        참조조문=None,
        참조판례=None,
        전문="【이 유】\n셋째 가상 이유 문장이다.",
        데이터출처명="대법원",
    ),
]
DATA_PREC = [
    {
        "id": "1",
        "판례일련번호": "99000001",
        "사건번호": "2099다1",
        "사건종류코드": "400101",
        "사건종류명": "민사",
        "법원종류코드": "",
        "법원명": "대법원",
        "선고": "선고",
        "선고일자": "2099.01.02",
        "판결유형": "판결",
        "사건명": "가상 손해배상",
        "데이터출처명": "대법원",
    },
    {
        "id": "2",
        "판례일련번호": "99000002",
        "사건번호": "2099다2",
        "사건종류코드": "",
        "사건종류명": "민사",
        "법원종류코드": "",
        "법원명": "가상지방법원",
        "선고": "선고",
        "선고일자": "2099.01.03",
        "판결유형": "판결",
        "사건명": "가상 대여금",
        "데이터출처명": "하급심",
    },
    {
        "id": "3",
        "판례일련번호": "99000999",
        "사건번호": "2099누9",
        "사건종류코드": "400107",
        "사건종류명": "일반행정",
        "법원종류코드": "",
        "법원명": "대법원",
        "선고": "선고",
        "선고일자": "2099.01.09",
        "판결유형": "판결",
        "사건명": "parquet 에 없는 가상 행",
        "데이터출처명": "대법원",
    },
]

# ── 행정규칙: 짝 없는 표 태그(결함 A) · 연혁 판(현행여부 N) + 같은 ID 의 현행 판 둘(하나는 본문 같음) · 첨부 하나 ──

ADM_TAGS_FILE = "lawcorpus/admrul/raw/9900101_9900000101.json"
ADM_HIST_FILE = "lawcorpus/admrul/raw/9900201_9900000201.json"
ADM_CUR_FILE = "lawcorpus/admrul/raw/9900201_9900000202.json"

# 표 태그 뒤 문장(결함 A: 닫히지 않은 <Table 00> 을 「끝까지 표」로 보면 이 문장들이 버려짐)
TAG_SENTENCES = [
    "표 태그 뒤의 첫째 가상 문장은 남아야 한다.",
    "닫는 태그 뒤의 둘째 가상 문장도 남아야 한다.",
    "짝 맞는 표 뒤의 셋째 가상 문장.",
    "대문자 여는 태그 뒤의 넷째 가상 문장.",
    "짝 없는 여는 태그 뒤 다섯째 가상 문장.",
    "안쪽 정상 표 뒤의 여섯째 가상 문장.",
]
ADM_MIDLINE_BOX = "┌──┬──┐│가│나│└──┴──┘"
ADM_ANNEX_TABLE = [
    "   ┌────┬────┐",
    "   │구분│내용│",
    "   ├────┴────┤",
    "   │ 가상합계칸 │",
    "   └─────────┘",
]
ADM_HEADLESS_TABLE = [
    "┌────┬────┐",
    "│조각│가상│",
    "├────┴────┤",
    "│ 가상묶음칸 │",
    "└─────────┘",
]
ADM_TAGS = {
    "AdmRulService": {
        "행정규칙기본정보": {
            "행정규칙ID": "9900101",
            "행정규칙일련번호": "9900000101",
            "행정규칙명": "가상 표 태그 시험 규정",
            "현행여부": "Y",
            "조문형식여부": "Y",
            "행정규칙종류": "훈령",
            "발령일자": "20990101",
            "발령번호": "1",
            "시행일자": "20990101",
            "제개정구분명": "제정",
            "소관부처명": "가상부",
        },
        "조문내용": [
            "제1조(목적) 이 가상 규정은 표 태그 시험을 위한 것이다.<Table 00>" + TAG_SENTENCES[0],
            "제2조(경계) 닫는 태그만 있는 경우를 본다.</table>" + TAG_SENTENCES[1],
            "제3조(혼합) 짝이 맞는 표가 먼저 온다.<table><tr><td>칸가</td><td>칸나</td></tr><tr><td>칸다</td><td>칸라</td></tr>"
            "</table>" + TAG_SENTENCES[2] + "<TABLE border=1>" + TAG_SENTENCES[3],
            # tool-builder 요청: 짝 없는 여는 태그(<TABLE 1>, 대문자) 안에 정상 표 — 안쪽 짝은 표, 바깥 여는 태그는 태그만 지움
            "제4조(안쪽) 바깥 태그가 닫히지 않는다.<TABLE 1>"
            + TAG_SENTENCES[4]
            + "<table><tr><td>칸마</td><td>칸바</td></tr>"
            "<tr><td>칸사</td><td>칸아</td></tr></table>" + TAG_SENTENCES[5],
            # 되돌림 2: 머리 없는 연속 원소(원소 하나 = 한 줄)가 한 표 구간으로 묶임 → 코드 블록 하나
            *ADM_HEADLESS_TABLE,
        ],
        # 판 4: 줄바꿈을 잃은 행정규칙 부칙 안의 줄 중간 괘선 → 산문(울타리 밖)
        "부칙": {
            "부칙공포일자": "20990101",
            "부칙내용": "부칙 <제1호,2099. 1. 1.>이 가상 규정은 시험 때에만 시행한다."
            + ADM_MIDLINE_BOX
            + "줄바꿈을 잃은 가상 표 뒤 문장.",
            "부칙공포번호": "1",
        },
        # 판 4 작업 6: 행정규칙 별표 fallback 블록 첫 줄 앞 공백 보존(병합 칸)
        "별표": {
            "별표단위": {
                "별표키": "000100",
                "별표번호": "0001",
                "별표가지번호": "00",
                "별표구분": "별표",
                "별표제목": "가상 공백 별표",
                "별표내용": "\n".join(ADM_ANNEX_TABLE),
            }
        },
    }
}
ADM_HIST = {
    "AdmRulService": {
        "행정규칙기본정보": {
            "행정규칙ID": "9900201",
            "행정규칙일련번호": "9900000201",
            "행정규칙명": "가상 연혁 규정",
            "현행여부": "N",
            "조문형식여부": "N",
            "행정규칙종류": "예규",
            "발령일자": "20980101",
            "발령번호": "7",
            "시행일자": "20980101",
            "제개정구분명": "제정",
            "소관부처명": "가상부",
        },
        "조문내용": "연혁 판의 가상 본문 문장은 학습과 색인에 들어가지 않는다.",
        "부칙": {
            "부칙공포일자": "20980101",
            "부칙내용": "부칙 <제7호,2098. 1. 1.>연혁 판 가상 부칙 문장.",
            "부칙공포번호": "7",
        },
        "별표": {
            "별표단위": {
                "별표키": "000100",
                "별표번호": "0001",
                "별표가지번호": "00",
                "별표구분": "별표",
                "별표제목": "가상 연혁 별표",
                "별표내용": "연혁 판 가상 별표 문장.",
            }
        },
        "첨부파일": {
            "첨부파일링크": "http://example.invalid/flDownload.do?flSeq=9900001",
            "첨부파일명": "가상서식.hwp",
        },
    }
}
ADM_CUR = {
    "AdmRulService": {
        "행정규칙기본정보": {
            "행정규칙ID": "9900201",
            "행정규칙일련번호": "9900000202",
            "행정규칙명": "가상 연혁 규정",
            "현행여부": "Y",
            "조문형식여부": "Y",
            "행정규칙종류": "예규",
            "발령일자": "20990101",
            "발령번호": "8",
            "시행일자": "20990101",
            "제개정구분명": "일부개정",
            "소관부처명": "가상부",
        },
        # 판 5(ingest 회차 3): 항 안 HTML 표로 끝난 ① 바로 뒤 ② — 표 뒤 빈 줄(table_unseparated 결함의 행정규칙 꼴)
        "조문내용": ["제1조(목적) 현행 판의 가상 본문 문장이다.", ADM_ITEM_TABLE_END],
    }
}
# 판 4 §5: register_only 에서 superseded_version 없음·dup_group 은 낸 문서끼리만 — 본문이 같은 연혁 판(N)·현행 판(Y) 짝
ADM_DUP_HIST_FILE = "lawcorpus/admrul/raw/9900301_9900000301.json"
ADM_DUP_CUR_FILE = "lawcorpus/admrul/raw/9900301_9900000302.json"
DUP_BODY = "가상 중복 규정의 같은 본문 문장이다."


def _dup_rec(serial: str, current: str, date: str) -> dict:
    return {
        "AdmRulService": {
            "행정규칙기본정보": {
                "행정규칙ID": "9900301",
                "행정규칙일련번호": serial,
                "행정규칙명": "가상 중복 규정",
                "현행여부": current,
                "조문형식여부": "N",
                "행정규칙종류": "고시",
                "발령일자": date,
                "발령번호": serial[-1],
                "시행일자": date,
                "제개정구분명": "제정",
                "소관부처명": "가상부",
            },
            "조문내용": DUP_BODY,
        }
    }


ADM_DUP_HIST = _dup_rec("9900000301", "N", "20970101")
ADM_DUP_CUR = _dup_rec("9900000302", "Y", "20990101")

# OLE 머리(hwp 의 기대 용기)로 시작하는 가짜 첨부 — 내용은 의미 없음
ATTACH_PATH = "files/001/9900001.hwp"
ATTACH_BYTES = bytes.fromhex("d0cf11e0a1b11ae1") + b"\0" * 504


def attach_row() -> dict:
    return {
        "flSeq": "9900001",
        "kind": "attach",
        "link": "http://example.invalid/flDownload.do?flSeq=9900001",
        "name": "가상서식.hwp",
        "label": None,
        "rules": ["9900201_9900000201"],
        "filename": "가상서식.hwp",
        "ext": "hwp",
        "bytes": len(ATTACH_BYTES),
        "sha256": hashlib.sha256(ATTACH_BYTES).hexdigest(),
        "content_type": "application/hwp",
        "path": ATTACH_PATH,
    }


# ── 기대값(계약에서 손으로 도출) ───────────────────────────────────────────────────────────────────────

EXPECT = {
    "records": {"law": 1, "precedent": 3, "admrul": 5},
    "law": {
        "main": f"law:{LAW_KEY}",
        "addenda": f"law:{LAW_KEY}:addenda",
        "merged_annex": f"law:{LAW_KEY}:annex:별표:000100",
        "uniform_annex": f"law:{LAW_KEY}:annex:별표:000200",
        # fallback 코드 블록 안에 남아야 하는 줄(빈 줄만 빠짐 — 공백만 있는 줄 포함). 줄 안·줄머리·끝 공백 그대로
        "fence_lines": [ln for ln in MERGED_TABLE if ln.strip()],
        "gfm_rows": [["항목", "값"], ["가상A", "하나"]],
        # 판 4 — 별표 밖 본문
        "addenda_fence_lines": [ln for ln in MERGED_TABLE if ln.strip()],
        "addenda_before": ADDENDA_BEFORE,
        "addenda_after": ADDENDA_AFTER,
        "rule_line": RULE_LINE,
        "midline_prose": [MIDLINE_FORMULA, MIDLINE_IMG_OUT],
        "ho_first": HO_FIRST,
        "ho_after": HO_AFTER,
        "ho_depth": 1,
        "mok_first": MOK_FIRST,
        "mok_after": MOK_AFTER,
        "mok_next": MOK_NEXT,
        "mok_depth": 2,
        "mok_fence_lines": [ln for ln in MERGED_TABLE if ln.strip()],
        "ho_rule_first": HO_RULE_FIRST,
        # 괘선 구간 셈: 별표 병합 1 + 부칙 병합 1 + 목 병합 1 = merged_columns 3, 한 줄 가로선 1 = too_small 1
        "fallback_by_reason": {
            "merged_columns": 3,
            "too_small": 2,
        },  # + 특수 모서리 별표(한 내용 행) too_small 1
        "head_same_line": [HEAD_SAME_LINE],
        "addenda_head_same_line": [ADDENDA_HEAD_SAME_LINE],
        "odd_annex": f"law:{LAW_KEY}:annex:별표:000300",
        "odd_fence_lines": ODD_BOX_TABLE,
        "odd_prose": [ODD_BEFORE, ODD_AFTER],
        "ho_table_end": HO_TABLE_END,
        "ho_after_table": HO_AFTER_TABLE,
    },
    "precedent": {
        # 판례정보일련번호 → metadata.src.사건종류코드(짝 없음·빈 값 = null)
        "case_code": {"prec:99000001": "400101", "prec:99000002": None, "prec:99000003": None},
        "join_unmatched": 1,
        "join_empty_values": {"사건종류코드": 1},
    },
    "admrul": {
        "tags_doc": "admrul:9900000101",
        "tag_sentences": TAG_SENTENCES,
        "tag_gfm_rows": [["칸가", "칸나"], ["칸다", "칸라"], ["칸마", "칸바"], ["칸사", "칸아"]],
        "tags_addenda": "admrul:9900000101:addenda",
        "addenda_midline": ADM_MIDLINE_BOX,
        "headless_fence_lines": ADM_HEADLESS_TABLE,
        "tags_annex": "admrul:9900000101:annex:별표:000100",
        "annex_fence_lines": ADM_ANNEX_TABLE,
        "hist_records": 2,
        "dup_hist_prefix": "admrul:9900000301",
        "dup_cur_doc": "admrul:9900000302",
        "hist_prefix": "admrul:9900000201",
        "hist_raw_id": f"raw:{ADM_HIST_FILE}",
        "hist_ids_include": [
            "admrul:9900000201",
            "admrul:9900000201:addenda",
            "admrul:9900000201:annex:별표:000100",
        ],
        "cur_doc": "admrul:9900000202",
        "item_table_end_doc": "admrul:9900000202",
        "item_after_table": "- ② 가상 둘째 항은 표 바로 뒤에 온다.",
        "hist_text": [
            "연혁 판의 가상 본문 문장은 학습과 색인에 들어가지 않는다.",
            "연혁 판 가상 부칙 문장.",
            "연혁 판 가상 별표 문장.",
        ],
        "attach_raw_id": f"raw:lawcorpus/admrul/{ATTACH_PATH}",
    },
}


def build(out: Path) -> Path:
    """out 아래에 lawcorpus/ 를 만든다(이미 있으면 덮어씀). out 을 돌려준다."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    def wj(rel: str, obj) -> None:
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    wj(LAW_FILE, LAW)
    wj(ADM_TAGS_FILE, ADM_TAGS)
    wj(ADM_HIST_FILE, ADM_HIST)
    wj(ADM_CUR_FILE, ADM_CUR)
    wj(ADM_DUP_HIST_FILE, ADM_DUP_HIST)
    wj(ADM_DUP_CUR_FILE, ADM_DUP_CUR)
    adm = out / "lawcorpus/admrul"
    (adm / ATTACH_PATH).parent.mkdir(parents=True, exist_ok=True)
    (adm / ATTACH_PATH).write_bytes(ATTACH_BYTES)
    (adm / "files.jsonl").write_text(
        json.dumps(attach_row(), ensure_ascii=False) + "\n", encoding="utf-8"
    )

    schema = pa.schema(
        [pa.field("판례정보일련번호", pa.int64(), nullable=False)]
        + [pa.field(c, pa.int64() if c == "선고일자" else pa.string()) for c in PREC_COLUMNS[1:]]
    )
    table = pa.Table.from_pylist(
        [{c: r[c] for c in PREC_COLUMNS} for r in PREC_ROWS], schema=schema
    )
    pdir = out / "lawcorpus/hf_joonhok/data"
    pdir.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, pdir / "train-00000-of-00001.parquet")
    jdir = out / "lawcorpus/data_prec"
    jdir.mkdir(parents=True, exist_ok=True)
    (jdir / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in DATA_PREC), encoding="utf-8"
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    build(Path(a.out))
    print(f"합성 fixture → {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
