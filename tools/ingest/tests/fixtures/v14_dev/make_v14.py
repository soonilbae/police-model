# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 14 묶음 A(ingest.md §19 — json_records 문서 모양 셋·register_files) 합성 fixture 생성기(tool-builder 의 개발 시험용).

원천 문장은 한 줄도 없다 — 키·모양·파일 이름 규칙만 실제 원천과 같고 글은 지어낸 것. 위치(`location`)는 sources.toml 실제 행의 glob 자리에 둔다.
기대값은 시험이 이 파일의 입력(`*_ROWS`)에서 따로 계산한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

AIHUB = "aihub/한국어_성능이_개선된_초거대AI_언어모델_개발_및_데이터"
BOOKS = "replay/대규모_구매도서_기반_한국어_말뭉치_데이터"
P114 = "lawcorpus/법률_지식기반_관계_데이터"
SOURCES = (
    "aihub_121_corpus",
    "aihub_pes2o",
    "aihub_gutenberg",
    "aihub_books",
    "aihub_rlhf",
    "aihub_114",
)


def jd(p: Path, o: Any, *, bom: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(
        (("﻿" if bom else "") + json.dumps(o, ensure_ascii=False, indent=1)).encode("utf-8")
    )


def rec121(
    i: int, *, inst: str = "정책브리핑", title: str | None = None, contents: str | None = None
) -> dict[str, Any]:
    return {
        "data_id": f"id{i}",
        "data_file": f"source/{i}.txt",
        "data_title": title or f"제목{i}",
        "data_type": "문서",
        "data_year": "2020",
        "collected_date": "230101",
        "data_institution": inst,
        "data_author": ["a"],
        "data_source": "http://x",
        "data_ccl": "CC BY",
        "data_count": 3,
        "data_category": {"main": "문어체", "middle": "기타", "sub": ""},
        "contents": f"본문 {i} 입니다.\n둘째 줄." if contents is None else contents,
    }


def info(aug: str, n: int) -> dict[str, Any]:
    return {"augmentation_type": aug, "augmentation_id": n, "last_updated": "240105"}


#: 121 — 파일 이름 → (증강 유형, 레코드). 8행 파일 둘(원본), typeA 한 파일(등록만), 이름과 유형이 어긋난 파일(실패로 셈)
ROWS_121: dict[str, tuple[str, list[dict[str, Any]]]] = {
    "TS_01_구어체_SL01/SL01-00-00.json": (
        "None",
        [
            rec121(1),
            rec121(2, contents="   "),
            rec121(3, inst="위키문헌", title="2008다1234"),
            rec121(4, inst="위키문헌", title="형사소송법"),
            rec121(5),
            rec121(6),
            rec121(7),
            rec121(8),
        ],
    ),
    "TS_01_구어체_SL01/SL01-05-00.json": ("typeA", [rec121(11), rec121(12), rec121(13)]),
    "VS_01_문어체_WL01/WL01-00-00.json": (
        "None",
        [
            rec121(21),
            rec121(22),
            rec121(23),
            rec121(24),
            rec121(25),
            rec121(26),
            rec121(27),
            rec121(28),
        ],
    ),
    "VS_01_문어체_WL01/WL01-00-01.json": (
        "typeB",
        [rec121(31)],
    ),  # 이름의 증강 번호 00 = None 인데 유형 typeB
}


def pes_rec(j: int, text: str | None = None) -> dict[str, Any]:
    return {
        "text": f"Paper {j} text.\n\nSecond." if text is None else text,
        "dataset": "peS2o_v1",
        "metadata": {
            "added": "x",
            "created": "y",
            "id": str(1000 + j),
            "source": "s2ag/train",
            "version": "v1",
        },
        "nw": 4,
    }


ROWS_PES: dict[str, list[dict[str, Any]]] = {
    f"p{k}.json": [pes_rec(10 * k + j) for j in range(6)] for k in range(3)
}
ROWS_PES["p1.json"][2] = pes_rec(12, text="  \n ")  # 공백뿐


def gut_rec(i: str, text: str) -> dict[str, Any]:
    return {"dataset": "project_gutenberg_v1", "text": text, "meta": {"id": i}, "nw": 2}


#: 구텐베르크 — 같은 id 가 파일 안·파일 사이에서 겹침(둘째부터 :2…), BOM 으로 시작하는 본문(원문 그대로)
ROWS_GUT: dict[str, list[dict[str, Any]]] = {
    "g0.json": [
        gut_rec("1-0", "﻿Book A"),
        gut_rec("1-0", "Book A again"),
        gut_rec("1-0", "   "),
        gut_rec("2-0", "Book B"),
        gut_rec("3-0", "Book C"),
    ],
    "g1.json": [gut_rec("1-0", "Book D"), gut_rec("4-0", "Book E")],
}


def para(pid: str, kdc: str | None, sents: list[str]) -> dict[str, Any]:
    return {
        "info": {"kdc": kdc, "class": 0, "author": {}, "published_year": 2020},
        "sentences": [
            {"text": s, "original_text": s, "id": f"{pid}.{i}"} for i, s in enumerate(sents)
        ],
        "id": pid,
    }


#: 구매도서 — numbered(TL_320·VL_320)·unscramble(TL_unscramble). 번호 묶음 BOOK.2 는 unscramble 과 글이 같아 장부 duplicate_record
ROWS_BOOKS: dict[str, dict[str, Any]] = {
    "TL_320/BOOK_CORPUS_320_TEXT_0001.json": {
        "chunk_number": 1,
        "paragraphs": [
            para("BOOK_320.1", "327", ["가나다.", "라마바."]),
            para("BOOK_320.2", "320", ["같은 글."]),
            para("BOOK_320.3", "320", ["유일한 글."]),
            para("BOOK_320.4", None, ["넷째."]),
        ],
    },
    "TL_unscramble/BOOK_CORPUS_320_TEXT_0001.json": {
        "chunk_number": 1,
        "paragraphs": [
            para("BOOK_320.1", "320", ["다른 순서."]),
            para("BOOK_320.2", "320", ["같은 글."]),
            para("BOOK_320.3", "320", ["셋째 다른."]),
            para("BOOK_320.4", "320", ["넷째 다른."]),
        ],
    },
    "VL_320/BOOK_CORPUS_320_TEXT_0002.json": {
        "chunk_number": 2,
        "paragraphs": [
            para("BOOK_320.10001", "320", ["검증 문단."]),
            para("BOOK_320.10002", "320", ["둘째 검증."]),
            para("BOOK_320.10003", "320", ["셋째 검증."]),
            para("BOOK_320.10004", "320", ["넷째 검증."]),
        ],
    },
}


def build(corpus: Path, key: str) -> None:
    """key 의 location 자리에 합성 파일을 둔다."""
    if key == "aihub_121_corpus":
        for rel, (aug, recs) in ROWS_121.items():
            jd(corpus / AIHUB / rel, {"dataset_info": info(aug, 0), "data_info": recs}, bom=True)
    elif key == "aihub_pes2o":
        for name, recs in ROWS_PES.items():
            jd(corpus / AIHUB / "Other/외부데이터/peS2o" / name, recs)
    elif key == "aihub_gutenberg":
        for name, recs in ROWS_GUT.items():
            jd(corpus / AIHUB / "Other/외부데이터/project_gutenberg" / name, recs)
    elif key == "aihub_books":
        for rel, doc in ROWS_BOOKS.items():
            jd(corpus / BOOKS / rel, doc)
    elif key == "aihub_rlhf":
        for nm in (
            "TL_02.RLHF데이터_RMlabel.json",
            "TL_02.RLHF데이터_SFTlabel.json",
            "VL_RMlabel.json",
            "VL_SFTlabel.json",
        ):
            jd(
                corpus / AIHUB / nm,
                {"dataset_info": {"a": 1}, "data_info": [{"question": f"q{i}"} for i in range(5)]},
            )
        for nm in ("PPOdata", "RMdata", "SFTdata"):
            jd(
                corpus / AIHUB / "source/TS_02.RLHF데이터" / f"{nm}.json",
                {"dataset_info": {"a": 1}, "data_info": [{"question": "q"}]},
            )
            jd(
                corpus / AIHUB / "source/VS_02.RLHF데이터" / f"{nm}.json",
                {"dataset_info": {"a": 1}, "data_info": [{"question": "q"}, {"question": "r"}]},
            )
    elif key == "aihub_114":
        for i in range(6):
            jd(
                corpus / P114 / f"90-{i}.json",
                {"Dataset": "x", "Entities": [], "Triple": [], "info": {}},
            )
    else:
        raise KeyError(key)
