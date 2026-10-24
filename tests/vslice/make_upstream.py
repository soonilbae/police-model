# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — 명령 줄 출력, 원천 꼴을 흉내 내는 전각·괘선 글자
"""세로 한 줄 시험용 합성 상류 — 「가짜 ingest 산출물」 생성기(게시판 27번, test-engineer).

법령·판례·행정규칙(+ 권리 deny 원천 하나)의 ingest 꼴 산출물(raw_files·text_jsonl)을 임시 output 루트에 만든다.
manifest·resolved_config·run_context·판 번호 장부는 spine API(`pmodel_core.manifest`)로 쓴다 — 손으로 흉내 내지 않는다.
문장은 모두 지어낸 것(법령명「가상…」·번호 99xxxx), 원천 발췌 없음. 꼴은 실제 산출 `output/ingest/{law,precedent,admrul}-text/`
의 manifest·샤드와 `docs/tools/ingest.md`·types.toml 에 맞춤. 입력 기준선(work/research/2026-10-23_vslice_baseline/REPORT.md)의
특이점을 일부러 넣었고 그 목록이 `QUIRKS`(문서 id 와 뜻)다.

    python tests/vslice/make_upstream.py <root> [--seed N]   # <root>/{output,corpus,recipe/sources.toml}, 요약 JSON 을 stdout 에

같은 seed → 같은 바이트(content_id·샤드 sha256·manifest 의 시각·호스트 밖 전부).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import random
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard
from pmodel_core import manifest as mf

SEED = 20261023
TOOL, TOOL_VERSION, CONTRACT_VERSION = (
    "ingest",
    "0.1.0",
    7,
)  # 실제 산출물(output/ingest/*-text)과 같은 값
RENDER_VERSION = "4"
ZSTD_LEVEL = 10  # ingest shards.py 와 같은 설정(단일 스레드·한 프레임·체크섬·내용 크기)
FIXTURE_MARK = "tests/vslice/make_upstream.py"
RIGHTS_ALLOWED_LAW = {  # recipes/police/sources.toml [law]·[precedent]·[admrul] 의 값(시험이 실제 파일과 대조)
    "download": "allow",
    "store": "allow",
    "train": "allow",
    "evaluate": "allow",
    "rag_index": "allow",
    "serve_output": "allow",
    "distribute": "allow",
    "serve_passage": "poc_only",
}
#: 권리 차단 음성 대조용 원천의 기본 권리 — 저장만 허용(그래서 ingest 산출물이 있을 수 있음), 나머지 행위는 적지 않음 = deny.
DENIED_RIGHTS_DEFAULT = {"download": "allow", "store": "allow"}
SOURCES = ("law", "precedent", "admrul", "synth_denied")


# ───────────────────────────── 원천 항목(sources.toml 꼴) ─────────────────────────────

SOURCE_ENTRIES: dict[str, dict[str, Any]] = {
    "law": {
        "adapter": "law",
        "location": ["lawcorpus/data/raw/*.json"],
        "format": "json",
        "basis": ["D2-0058", "D2-0034", "D2-0039"],
        "id_fields": [
            {"doc_kind": "law_main", "field": "법령ID", "nullable": False},
            {"doc_kind": "law_main", "field": "법령키", "nullable": False},
            {"doc_kind": "law_addenda", "field": "법령키", "nullable": False},
            {"doc_kind": "law_annex", "field": "법령키", "nullable": False},
        ],
    },
    "precedent": {
        "adapter": "precedent",
        "location": ["lawcorpus/hf_joonhok/data/train-*.json"],
        "format": "json",
        "basis": ["D2-0058", "D2-0010", "D2-0034", "D2-0039"],
        "id_fields": [
            {"doc_kind": "precedent", "field": "판례정보일련번호", "nullable": False},
            {"doc_kind": "precedent", "field": "사건번호", "nullable": False},
            {"doc_kind": "precedent", "field": "참조조문", "nullable": True},
        ],
    },
    "admrul": {
        "adapter": "admrul",
        "location": ["lawcorpus/admrul/raw/*.json"],
        "format": "json",
        "basis": ["D2-0058", "D2-0034", "D2-0039"],
        "id_fields": [
            {"doc_kind": "admrul_main", "field": "행정규칙ID", "nullable": False},
            {"doc_kind": "admrul_main", "field": "행정규칙일련번호", "nullable": False},
            {"doc_kind": "admrul_addenda", "field": "행정규칙일련번호", "nullable": False},
            {"doc_kind": "admrul_annex", "field": "행정규칙일련번호", "nullable": False},
        ],
    },
    "synth_denied": {
        "adapter": "law",
        "location": ["synthcorpus/denied/*.json"],
        "format": "json",
        "basis": ["fixture"],
        "id_fields": [
            {"doc_kind": "law_main", "field": "법령ID", "nullable": False},
            {"doc_kind": "law_main", "field": "법령키", "nullable": False},
        ],
    },
}


def rights_for(source: str, denied_rights: dict[str, str] | None = None) -> dict[str, str]:
    """행위 10개 전부를 채운 권리(적히지 않은 행위 = deny) — 실제 manifest 와 같은 모양."""
    given = (
        (DENIED_RIGHTS_DEFAULT if denied_rights is None else denied_rights)
        if source == "synth_denied"
        else RIGHTS_ALLOWED_LAW
    )
    return {a: given.get(a, "deny") for a in mf.RIGHT_ACTIONS}


def sources_toml_text(denied_rights: dict[str, str] | None = None) -> str:
    """recipes/police/sources.toml 꼴 fixture(실제 파일은 건드리지 않음)."""

    def tv(v: Any) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, str):
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, list):
            return "[" + ", ".join(tv(x) for x in v) + "]"
        if isinstance(v, dict):
            return "{ " + ", ".join(f"{k} = {tv(x)}" for k, x in v.items()) + " }"
        raise TypeError(v)

    out = [
        "# 합성 원천 레지스트리 — tests/vslice/make_upstream.py 가 만든 fixture. 실제 recipes/police/sources.toml 아님",
        "schema_version = 1",
        f"actions = {tv(list(mf.RIGHT_ACTIONS))}",
        "",
    ]
    for key in SOURCES:
        e = SOURCE_ENTRIES[key]
        r = rights_for(key, denied_rights)
        out.append(f"[{key}]")
        out += [
            f"adapter = {tv(e['adapter'])}",
            f"location = {tv(e['location'])}",
            f"format = {tv(e['format'])}",
        ]
        out += [f"{a} = {tv(v)}" for a, v in r.items() if v != "deny"]  # 적히지 않은 행위 = deny
        out += [
            'retention = "poc_end"',
            "pending_human_decision = false",
            f"basis = {tv(e['basis'])}",
            f"basis_note = {tv('합성 fixture — 권리 차단 음성 대조용' if key == 'synth_denied' else '합성 fixture — 실제 행의 권리 값을 옮김')}",
        ]
        out.append("id_fields = [")
        out += [f"  {tv(f)}," for f in e["id_fields"]]
        out += ["]", ""]
    return "\n".join(out)


# ───────────────────────────── 글자 도우미 ─────────────────────────────


def _w(ch: str) -> int:
    """표시 폭 — 원천 괘선 표는 한글·한자·괘선을 2칸, 나머지를 1칸으로 맞춘다(실제 별표 꼴, 코드포인트 위치가 아님)."""
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F", "A") else 1


def _pad(s: str, cols: int) -> str:
    width = sum(_w(c) for c in s)
    if width > cols:
        raise ValueError(f"칸 글자가 칸보다 넓다: {s!r} ({width} > {cols})")
    return s + " " * (cols - width)


def box_table(
    rows: list[list[list[str]]], widths: list[int], *, merge_row: int | None = None
) -> str:
    """괘선 표(```text 울타리 안). rows[행][칸] = 줄 목록, widths = 칸마다 괘선 글자 수(표시 폭 2칸씩).
    merge_row 를 주면 그 행의 첫 두 칸을 병합(그 행의 칸막이 위치가 다른 행과 다름 — prep 의 irregular_columns 사유)."""

    def rule(left: str, mid: str, right: str, ch: str, joint01: str | None = None) -> str:
        segs = [ch * w for w in widths]
        return left + segs[0] + (joint01 or mid) + mid.join(segs[1:]) + right

    lines = [rule("┏", "┯", "┓", "━")]
    for i, row in enumerate(rows):
        if i:
            j = "┴" if i == merge_row else "┬" if i - 1 == merge_row else None
            lines.append(rule("┠", "┼", "┨", "─", j))
        height = max(len(c) for c in row)
        for k in range(height):
            cells = [c[k] if k < len(c) else "" for c in row]
            if i == merge_row:
                parts = [_pad(cells[0], 2 * widths[0] + 2 + 2 * widths[1])]
                parts += [_pad(c, 2 * w) for c, w in zip(cells[2:], widths[2:], strict=True)]
            else:
                parts = [_pad(c, 2 * w) for c, w in zip(cells, widths, strict=True)]
            lines.append("┃" + "│".join(parts) + "┃")
    lines.append(rule("┗", "┷", "┛", "━"))
    return "```text\n" + "\n".join(lines) + "\n```"


def body_hash(text: str) -> str | None:
    """dup_group 값 — 제목 줄(첫 `# `)을 뺀 본문을 공백 정규화한 sha256(docs/tools/ingest.md §5 의 정의)."""
    first, _, rest = text.partition("\n")
    norm = " ".join((rest if first.startswith("# ") else text).split())
    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest() if norm else None


def _nfc_all(x: Any) -> Any:
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x)
    if isinstance(x, list):
        return [_nfc_all(v) for v in x]
    if isinstance(x, dict):
        return {_nfc_all(k): _nfc_all(v) for k, v in x.items()}
    return x


def _dumps(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def write_jsonl_zst(path: Path, rows: list[Any]) -> None:
    data = "".join(_dumps(r) + "\n" for r in rows).encode("utf-8")
    comp = zstandard.ZstdCompressor(
        level=ZSTD_LEVEL, threads=0, write_checksum=True, write_content_size=True
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(comp.compress(data))


def read_jsonl_zst(path: Path) -> list[dict[str, Any]]:
    with open(path, "rb") as f:
        txt = io.TextIOWrapper(
            zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8", newline="\n"
        )
        return [json.loads(ln) for ln in txt if ln.strip()]


# ───────────────────────────── 문서 짓기 ─────────────────────────────


@dataclass
class Doc:
    id: str
    text: str
    source: str
    doc_kind: str
    src: dict[str, Any]
    raw_path: str
    exclude_reason: str | None = None
    flags: list[str] = field(default_factory=list)
    amend_tags: list[dict[str, str]] | None = None
    nfc_changed: str | None = None
    doc_role: str = "corpus"  # text_jsonl metadata.doc_role — qa_context 는 CPT 에 넣지 않는 QA 지문(D2-0061 ④)  # 원천 글자를 NFC 로 바꾼 꼴(class) — metadata.nfc


def _join(*blocks: str) -> str:
    return "\n\n".join(b for b in blocks if b is not None)


def _articles(arts: list[tuple[str, str | None]]) -> str:
    """[(헤딩, 본문|None)] → `## 헤딩\n\n본문` 묶음. 본문 None = 헤딩만(본문 빈 조문)."""
    return "\n\n".join(f"## {h}" if b is None else f"## {h}\n\n{b}" for h, b in arts)


_SUBJ = [
    "관할 관서의 장은",
    "현장요원은",
    "담당 공무원은",
    "위원회는",
    "신고를 받은 사람은",
    "시설의 관리자는",
]
_OBJ = ["순찰 기록을", "안내 표지를", "보고 서식을", "장비 목록을", "근무 일지를", "점검 결과를"]
_VERB = [
    "정해진 기간 안에 작성하여야 한다.",
    "매 분기 한 번 이상 점검하여야 한다.",
    "지체 없이 상급 관서에 알려야 한다.",
    "전자적 방법으로 보관할 수 있다.",
    "공개하지 아니할 수 있다.",
    "다음 근무자에게 인계하여야 한다.",
]
_TITLES = [
    "순찰의 실시",
    "기록의 작성",
    "장비의 관리",
    "보고의 절차",
    "교육의 실시",
    "협조의 요청",
    "자료의 제출",
    "점검의 방법",
    "비용의 부담",
    "권한의 위임",
    "시설의 운영",
    "업무의 위탁",
    "증표의 제시",
    "통지의 방법",
]


def _sentence(rng: random.Random) -> str:
    return f"{rng.choice(_SUBJ)} {rng.choice(_OBJ)} {rng.choice(_VERB)}"


def _law_src(
    *, lid: str, key: str, name: str, ministry: str, extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    src = {
        "공동부령정보": "",
        "공포번호": key[-5:],
        "공포법령여부": "Y",
        "공포일자": key[6:14],
        "법령ID": lid,
        "법령명_한글": name,
        "법령명_한자": name,
        "법령명약칭": "",
        "법령키": key,
        "법종구분": "법률",
        "법종구분코드": "A0002",
        "별표편집여부": "N",
        "소관부처": ministry,
        "소관부처코드": "9900000",
        "시행일자": key[6:14],
        "언어": "한글",
        "전화번호": "",
        "제개정구분": "일부개정",
        "제명변경여부": "N",
        "편장절관": "99000000",
        "한글법령여부": "Y",
    }
    src.update(extra or {})
    return src


def _annex_src(
    base: dict[str, Any], *, no: str, key: str, title: str, gu: str = "별표"
) -> dict[str, Any]:
    return {
        **base,
        "별표가지번호": "00",
        "별표구분": gu,
        "별표번호": no,
        "별표제목": title,
        "별표키": key,
    }


FINE_TABLE = box_table(
    [
        [["위반행위"], ["과태료"]],
        [["신고 지연"], ["10만원"]],
        [["기록 누락", "(반복)"], ["20만원"]],
    ],
    [6, 6],
)
MERGED_TABLE = box_table(
    [
        [["구분"], ["대상"], ["기간"]],
        [["정기 점검(전 시설)"], [""], ["매년"]],
        [["수시"], ["순찰차"], ["매월"]],
    ],
    [4, 6, 4],
    merge_row=1,
)
SINGLE_LINE_TABLE = box_table(
    [[["구역"], ["담당 부서"]], [["가 구역"], ["순찰1팀"]], [["나 구역"], ["순찰2팀(야간)"]]],
    [5, 7],
)
SHARED_ANNEX_BODY = _join(
    "## [별표 1] 과태료의 부과기준(제7조 관련)",
    "[별표 1]",
    "과태료의 부과기준(제7조 관련)",
    FINE_TABLE,
)


def law_docs(rng: random.Random) -> list[Doc]:
    docs: list[Doc] = []
    raw = "lawcorpus/data/raw/{}.json"

    # L1 경찰 소관 — 헤딩 꼴 변형·삭제 조문·본문 빈 조문·다른 조 인용
    k1 = "9900012025010199001"
    s1 = _law_src(lid="990001", key=k1, name="가상치안질서법", ministry="경찰청")
    p1 = raw.format("990001_1")
    main1 = _join(
        "# 가상치안질서법",
        _articles(
            [
                (
                    "제1조(목적)",
                    "이 법은 가상의 공공장소에서 질서를 유지하고 주민의 평온한 생활을 보호하기 위하여 필요한 사항을 정함을 목적으로 한다.",
                ),
                (
                    "제2조(정의)",
                    '이 법에서 사용하는 용어의 뜻은 다음과 같다.\n\n- 1. "순찰구역"이란 관할 관서의 장이 지정한 가상의 생활권역을 말한다.\n'
                    '- 2. "현장요원"이란 순찰구역에서 질서 유지 업무를 맡은 사람을 말한다.',
                ),
                (
                    "제3조 (순찰구역의 지정)",
                    "- ① 관할 관서의 장은 매년 순찰구역을 지정하고 그 경계를 공고하여야 한다.\n"
                    "- ② 제1항에 따른 공고에는 순찰구역의 명칭과 담당 부서를 적어야 한다.",
                ),
                ("제4조", "삭제 <2024.12.31>"),
                (
                    "제5조(현장요원의 의무)",
                    "현장요원은 순찰 중 알게 된 사실을 정해진 서식에 따라 기록하고 다음 근무자에게 인계하여야 한다.",
                ),
                (
                    "제5조의2(기록의 보존)",
                    "제5조에 따른 기록은 3년간 보존하여야 하며, 보존 기간이 끝난 기록은 지체 없이 파기하여야 한다.",
                ),
                ("제6조", None),
                (
                    "제7조(과태료)",
                    "제3조제1항에 따른 공고를 하지 아니한 자에게는 100만원 이하의 과태료를 부과한다.",
                ),
                (
                    "제8조(현장 확인)",
                    "관할 관서의 장은 신고가 들어온 순찰구역에 현장요원을 보내 사실을 확인하게 할 수 있다.",
                ),
                (
                    "제9조(협조의 요청)",
                    "관할 관서의 장은 순찰구역의 질서 유지를 위하여 이웃 관서에 인력 지원을 요청할 수 있다.",
                ),
            ]
        ),
    )
    docs.append(
        Doc(
            f"law:{k1}",
            main1,
            "law",
            "law_main",
            s1,
            p1,
            amend_tags=[
                {"anchor": "제3조 ①", "kind": "inline_tag", "tag": "<개정 2025.1.1>"},
                {"anchor": "제5조의2", "kind": "reference_field", "tag": "[본조신설 2025.1.1]"},
            ],
        )
    )
    docs.append(
        Doc(
            f"law:{k1}:addenda",
            _join(
                "# 가상치안질서법 부칙",
                "## 부칙 <제99001호,2025.1.1>",
                "이 법은 공포 후 6개월이 경과한 날부터 시행한다.",
            ),
            "law",
            "law_addenda",
            s1,
            p1,
            amend_tags=[],
        )
    )
    a1 = _annex_src(s1, no="0001", key="000100E", title="과태료의 부과기준(제7조 관련)")
    docs.append(
        Doc(
            f"law:{k1}:annex:별표:000100E",
            _join("# 가상치안질서법", SHARED_ANNEX_BODY),
            "law",
            "law_annex",
            a1,
            p1,
            amend_tags=[],
        )
    )
    a2 = _annex_src(s1, no="0002", key="000200E", title="순찰 횟수(제3조 관련)")
    docs.append(
        Doc(
            f"law:{k1}:annex:별표:000200E",
            _join(
                "# 가상치안질서법",
                "## [별표 2] 순찰 횟수(제3조 관련)",
                "[별표 2]",
                "| 구역 등급 | 주간 | 야간 |\n| --- | --- | --- |\n| 가 | 2회 | 3회 |\n| 나 | 1회 | 2회 |",
            ),
            "law",
            "law_annex",
            a2,
            p1,
            amend_tags=[],
        )
    )

    # L1 별표 3: 칸이 모두 한 줄인 한글 괘선 표 — 표시 폭으로만 열이 맞고 정규화할 수 있는 것(PR-01; 별표 1 은 여러 줄 칸 → PR-01b)
    a3 = _annex_src(s1, no="0003", key="000300E", title="순찰구역별 담당 부서(제3조 관련)")
    docs.append(
        Doc(
            f"law:{k1}:annex:별표:000300E",
            _join(
                "# 가상치안질서법",
                "## [별표 3] 순찰구역별 담당 부서(제3조 관련)",
                "[별표 3]",
                "순찰구역별 담당 부서(제3조 관련)",
                SINGLE_LINE_TABLE,
            ),
            "law",
            "law_annex",
            a3,
            p1,
            amend_tags=[],
        )
    )

    # L2 비경찰 소관 — L1 과 같은 본문 별표(제목 줄만 다름)·병합 칸 괘선 표·NFC 바뀐 원천 글자 표시
    k2 = "9900022025020199002"
    s2 = _law_src(lid="990002", key=k2, name="가상교통안내법", ministry="국토교통부")
    p2 = raw.format("990002_1")
    docs.append(
        Doc(
            f"law:{k2}",
            _join(
                "# 가상교통안내법",
                _articles(
                    [
                        (
                            "제1조(목적)",
                            "이 법은 가상의 도로에서 안내 표지를 설치하고 관리하는 데 필요한 사항을 정함을 목적으로 한다.",
                        ),
                        (
                            "제2조(안내표지의 설치)",
                            "시설의 관리자는 안내 표지를 보기 쉬운 곳에 설치하여야 한다.",
                        ),
                        (
                            "제2조의2(안내표지의 관리)",
                            "시설의 관리자는 안내 표지를 매 분기 한 번 이상 점검하여야 한다.",
                        ),
                        (
                            "제3조  (점검 기록)",
                            "시설의 관리자는 점검 결과를 기록하여 2년간 보관하여야 한다.",
                        ),
                        ("제4조(표지의 색상)", "안내 표지의 바탕은 청색으로 한다."),
                        (
                            "제5조(표지의 색상)",
                            "야간용 안내 표지의 바탕은 반사 재질의 청색으로 한다.",
                        ),
                        (
                            "제6조(제6조에 따른 비용의 부담)",
                            "안내 표지의 설치 비용은 시설의 관리자가 부담한다.",
                        ),
                        ("제7조(벌칙)", "제2조를 위반한 자는 50만원 이하의 벌금에 처한다."),
                        ("제8조(옛 표지의 철거)", "삭제 <2025.2.1>"),
                    ]
                ),
            ),
            "law",
            "law_main",
            s2,
            p2,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k2}:addenda",
            _join(
                "# 가상교통안내법 부칙",
                "## 부칙 <제99002호,2025.2.1>",
                "이 법은 공포한 날부터 시행한다.",
            ),
            "law",
            "law_addenda",
            s2,
            p2,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k2}:annex:별표:000100E",
            _join("# 가상교통안내법", SHARED_ANNEX_BODY),
            "law",
            "law_annex",
            _annex_src(s2, no="0001", key="000100E", title="과태료의 부과기준(제7조 관련)"),
            p2,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k2}:annex:별표:000200E",
            _join(
                "# 가상교통안내법",
                "## [별표 2] 점검 주기(제2조의2 관련)",
                "[별표 2]",
                "점검 주기(제2조의2 관련)",
                MERGED_TABLE,
            ),
            "law",
            "law_annex",
            _annex_src(s2, no="0002", key="000200E", title="점검 주기(제2조의2 관련)"),
            p2,
            amend_tags=[],
            nfc_changed="cjk_compat_ideograph",
        )
    )

    # L3 조문 헤딩이 하나도 없는 짧은 본문 + 헤딩만 남은 별표(empty_body)
    k3 = "9900032025030199003"
    s3 = _law_src(lid="990003", key=k3, name="가상연호법", ministry="행정안전부")
    p3 = raw.format("990003_1")
    docs.append(
        Doc(
            f"law:{k3}",
            "# 가상연호법\n\n가상의 공문서에는 단기 연호를 쓰지 아니하고 서기 연호를 쓴다.",
            "law",
            "law_main",
            s3,
            p3,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k3}:addenda",
            _join(
                "# 가상연호법 부칙",
                "## 부칙 <제99003호,2025.3.1>",
                "이 법은 공포한 날부터 시행한다.",
            ),
            "law",
            "law_addenda",
            s3,
            p3,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k3}:annex:서식:000100F",
            "# 가상연호법\n\n## [서식 1] 연호 표기 신청서",
            "law",
            "law_annex",
            _annex_src(s3, no="0001", key="000100F", title="연호 표기 신청서", gu="서식"),
            p3,
            amend_tags=[],
            exclude_reason="empty_body",
            flags=["empty_body"],
        )
    )

    # L5 적격 조 3개(4 미만) — derive too_few_articles·항목 표집 0
    k5 = "9900052025050199005"
    s5 = _law_src(lid="990005", key=k5, name="가상소규모법", ministry="법무부")
    p5 = raw.format("990005_1")
    docs.append(
        Doc(
            f"law:{k5}",
            _join(
                "# 가상소규모법",
                _articles(
                    [
                        ("제1조(목적)", "이 법은 가상의 작은 절차를 정함을 목적으로 한다."),
                        (
                            "제2조(신고)",
                            "신고를 받은 사람은 근무 일지를 정해진 기간 안에 작성하여야 한다.",
                        ),
                        ("제3조(접수)", "담당 공무원은 신고를 지체 없이 접수하여야 한다."),
                        ("제4조(통지)", "담당 공무원은 접수 결과를 신고한 사람에게 알려야 한다."),
                        ("제5조", "삭제 <2025.5.1>"),
                        ("제6조(벌칙)", "제2조를 위반한 자는 10만원 이하의 벌금에 처한다."),
                    ]
                ),
            ),
            "law",
            "law_main",
            s5,
            p5,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k5}:addenda",
            _join(
                "# 가상소규모법 부칙",
                "## 부칙 <제99005호,2025.5.1>",
                "이 법은 공포한 날부터 시행한다.",
            ),
            "law",
            "law_addenda",
            s5,
            p5,
            amend_tags=[],
        )
    )

    # L4 아주 긴 본문(경찰 소관이 쉼표로 둘) — 결정적 난수로 조문 600개
    k4 = "9900042025040199004"
    s4 = _law_src(lid="990004", key=k4, name="가상장문시행법", ministry="경찰청,행정안전부")
    p4 = raw.format("990004_1")
    arts: list[tuple[str, str | None]] = [
        (
            "제1조(목적)",
            "이 법은 가상의 긴 법령으로 장문 처리의 경계를 시험하기 위한 사항을 정함을 목적으로 한다.",
        )
    ]
    n = 2
    while len(arts) < 600:
        title = f"{rng.choice(_TITLES)} {n}" if n % 50 else rng.choice(_TITLES)
        sents = " ".join(_sentence(rng) for _ in range(rng.randint(3, 6)))
        if rng.random() < 0.25:
            sents = "\n".join(
                f"- {'①②③④'[i]} {_sentence(rng)} {_sentence(rng)}" for i in range(rng.randint(2, 4))
            )
        arts.append((f"제{n}조({title})", sents))
        if n == 300:  # 같은 조 열쇠가 두 번(derive duplicate_key)
            arts.append((f"제{n}조({rng.choice(_TITLES)} 재)", _sentence(rng)))
        if rng.random() < 0.1:
            arts.append(
                (f"제{n}조의2({rng.choice(_TITLES)})", " ".join(_sentence(rng) for _ in range(3)))
            )
        n += 1
    docs.append(
        Doc(
            f"law:{k4}",
            _join("# 가상장문시행법", _articles(arts)),
            "law",
            "law_main",
            s4,
            p4,
            amend_tags=[],
        )
    )
    docs.append(
        Doc(
            f"law:{k4}:addenda",
            _join(
                "# 가상장문시행법 부칙",
                "## 부칙 <제99004호,2025.4.1>",
                "이 법은 2026년 1월 1일부터 시행한다.",
            ),
            "law",
            "law_addenda",
            s4,
            p4,
            amend_tags=[],
        )
    )
    return docs


def _prec_src(
    no: int,
    *,
    court: str,
    case: str,
    name: str,
    kind: str,
    kind_code: str,
    date: int | None,
    refs: str | None,
    origin: str = "대법원",
    ref_cases: str | None = None,
) -> dict[str, Any]:
    dated = date is not None
    return {
        "데이터출처명": origin,
        "법원명": court,
        "사건명": name,
        "사건번호": case,
        "사건종류명": kind,
        "사건종류코드": kind_code,
        "선고": "선고" if dated else None,
        "선고일자": date,
        "참조조문": refs,
        "참조판례": ref_cases,
        "판결유형": "판결" if dated else None,
        "판례정보일련번호": no,
    }


def _prec_text(
    src: dict[str, Any],
    *,
    holding: str | None = None,
    summary: str | None = None,
    parties: list[tuple[str, str]] = (),
    lower: tuple[str, str] | None = None,
    related: str | None = None,
    order: list[str] = (),
    reasons: list[str] = (),
    extra: list[tuple[str, str]] = (),
) -> str:
    parts = [f"# {src['사건명']} [{src['사건번호']}]"]
    for h, v in (
        ("판시사항", holding),
        ("판결요지", summary),
        ("참조조문", src["참조조문"]),
        ("참조판례", src["참조판례"]),
    ):
        if v:
            parts.append(f"## {h}\n\n{v}")
    full = ["## 전문"]
    if related:
        full.append(f"### 연관판결\n\n{related}")
    full += [f"### {h}\n\n{v}" for h, v in parties]
    if lower:
        full.append(f"### {lower[0]}\n\n{lower[1]}")
    if order:
        full.append("### 주문\n\n" + "\n\n".join(order))
    full += [f"### {h}\n\n{v}" for h, v in extra]
    if reasons:
        full.append("### 이유\n\n" + "\n\n".join(reasons))
    parts.append("\n\n".join(full))
    return "\n\n".join(parts)


def precedent_docs(rng: random.Random) -> list[Doc]:
    p = "lawcorpus/hf_joonhok/data/train-00000-of-00001.json"
    out: list[Doc] = []

    def add(src: dict[str, Any], text: str, **kw: Any) -> None:
        out.append(
            Doc(f"prec:{src['판례정보일련번호']}", text, "precedent", "precedent", src, p, **kw)
        )

    def reasons(k: int) -> list[str]:
        return [f"{i + 1}. {_sentence(rng)} {_sentence(rng)}" for i in range(k)]

    # P1 기준일 뒤(2025-09) 대법원 형사 — 한 줄 다항목 극성, 참조조문 [1]/[2]·동법, 원심(서울고법) 연결, 상고기각
    s = _prec_src(
        990001,
        court="대법원",
        case="2025도99001",
        name="가상치안질서법위반",
        kind="형사",
        kind_code="400102",
        date=20250918,
        refs="[1] 가상치안질서법 제3조 / [2] 가상치안질서법 제5조의2, 동법 제7조",
    )
    add(
        s,
        _prec_text(
            s,
            holding="가. 순찰구역 공고가 없는 경우 현장요원의 기록 의무가 생기는지 여부(소극) 나. 기록을 인계하지 아니한 행위가 과태료 대상인지 여부(적극)",
            summary="가. 순찰구역의 공고가 없으면 기록 의무가 생기지 아니한다. 나. 기록을 인계하지 아니한 행위는 과태료 대상이 된다.",
            parties=[("피고인", "피고인"), ("상고인", "검사")],
            lower=("원심판결", "서울고등법원 2025. 3. 7. 선고 2024노99002 판결"),
            order=["상고를 기각한다."],
            reasons=reasons(3),
        ),
    )
    # P2 P1 의 원심(같은 법원·같은 번호) — 기준일 앞
    s = _prec_src(
        990002,
        court="서울고등법원",
        case="2024노99002",
        name="가상치안질서법위반",
        kind="형사",
        kind_code="400102",
        date=20250307,
        refs=None,
    )
    add(
        s,
        _prec_text(
            s,
            parties=[("피고인", "피고인"), ("항소인", "검사")],
            lower=("원심판결", "서울중앙지방법원 2024. 9. 13. 선고 2024고단99003 판결"),
            order=["검사의 항소를 기각한다."],
            reasons=reasons(2),
        ),
    )
    # P3 같은 사건번호·다른 법원 — P1 의 원심과 이어지면 안 됨
    s = _prec_src(
        990003,
        court="부산고등법원",
        case="2024노99002",
        name="가상교통안내법위반",
        kind="형사",
        kind_code="400102",
        date=20240920,
        refs="가상교통안내법 제2조",
    )
    add(
        s,
        _prec_text(
            s,
            parties=[("피고인", "피고인")],
            order=["피고인의 항소를 기각한다."],
            reasons=reasons(2),
        ),
    )
    # P4 파기 환송, 판시사항 [1] 표지 없음 [2] (적극), 참조조문 가나 표지, 「원판결」 구간 이름, 원심이 코퍼스에 없음
    s = _prec_src(
        990004,
        court="대법원",
        case="2023다99004",
        name="손해배상(기)",
        kind="민사",
        kind_code="400101",
        date=20231116,
        refs="가.나. 가상교통안내법 제2조, 제2조의2",
        ref_cases="대법원 2019. 5. 30. 선고 2018다99099 판결",
    )
    add(
        s,
        _prec_text(
            s,
            holding="[1] 가상교통안내법 제2조에서 말하는 「보기 쉬운 곳」의 의미 [2] 안내 표지를 점검하지 아니한 관리자에게 배상 책임이 있는지 여부(적극)",
            summary="[1] 보기 쉬운 곳은 통행인이 따로 찾지 않아도 알아볼 수 있는 곳을 말한다. [2] 점검 의무를 게을리한 관리자는 배상 책임을 진다.",
            parties=[("원고,상고인", "원고"), ("피고,피상고인", "가상시설관리 주식회사")],
            lower=("원판결", "서울고등법원 2023. 5. 12. 선고 2022나99005 판결"),
            order=["원심판결을 파기하고, 사건을 서울고등법원에 환송한다."],
            reasons=reasons(3),
        ),
    )
    # P5 산재 출처 — 선고일자·선고·판결유형 null, 연관판결 사슬, 본문에 PII 꼴(가짜 번호)과 보호 대상(사건번호·조문 인용)
    s = _prec_src(
        990005,
        court="서울행정법원",
        case="2019구단99005",
        name="요양불승인처분취소",
        kind="일반행정",
        kind_code="400107",
        date=None,
        refs=None,
        origin="근로복지공단산재판례",
    )
    add(
        s,
        _prec_text(
            s,
            related="서울고등법원,2020누99006,2심",
            order=["1. 원고의 청구를 기각한다.", "2. 소송비용은 원고가 부담한다."],
            extra=[("청구취지", "피고가 원고에게 한 요양불승인처분을 취소한다.")],
            reasons=[
                "1. 처분의 경위",
                "원고(주민등록번호 991231-1000000, 연락처 010-0000-0000, 전자우편 tester99@example.invalid)는 가상의 공장에서 근무하였다.",
                "2. 판단",
                "가상치안질서법 제5조의2에 따른 기록과 「제12조의2 제3항」에 의하면 2019구단99005 사건의 처분은 적법하다.",
            ],
        ),
    )
    # P6 산재 빈 본문(제목 + 연관판결 한 줄) → empty_body. 연관판결이 P5(같은 법원·같은 번호)를 가리킴
    s = _prec_src(
        990006,
        court="서울고등법원",
        case="2020누99006",
        name="요양불승인처분취소",
        kind="일반행정",
        kind_code="400107",
        date=None,
        refs=None,
        origin="근로복지공단산재판례",
    )
    add(
        s,
        _prec_text(s, related="서울행정법원,2019구단99005,1심"),
        exclude_reason="empty_body",
        flags=["empty_body"],
    )
    # P7 옛 판 참조조문(구 …(… 전의 것) … (현행 … 참조))·쉼표 앞 공백·같은법시행령, 섞인 주문(파기 + 나머지 상고기각)
    s = _prec_src(
        990007,
        court="대법원",
        case="2018도99007",
        name="가상치안질서법위반",
        kind="형사",
        kind_code="400102",
        date=20180412,
        refs="구 가상치안질서법(2017. 1. 1. 법률 제99001호로 개정되기 전의 것) 제3조(현행 제3조의2 참조) , 같은법시행령 제2조",
    )
    add(
        s,
        _prec_text(
            s,
            holding="[1] 개정 전 법률에 따른 공고 의무가 생기는지(적극)와 그 범위(소극)",
            parties=[("피고인", "피고인"), ("상고인", "피고인")],
            lower=("원심판결", "서울중앙지방법원 2017. 11. 3. 선고 2017노99008 판결"),
            order=[
                "원심판결 중 유죄 부분을 파기하고, 이 부분 사건을 서울중앙지방법원에 환송한다.",
                "나머지 상고를 기각한다.",
            ],
            reasons=reasons(2),
        ),
    )
    # P8·P9 같은 본문(제목 줄만 다름), 다른 사건 → 같은 dup_group
    same = dict(
        parties=[("원고,피상고인", "가상물류 주식회사"), ("피고,상고인", "가상구청장")],
        order=["상고를 기각한다."],
        reasons=[
            "1. 이 사건 처분의 경위는 원심이 적법하게 인정한 바와 같다.",
            "2. 원심의 판단에 법리 오해의 잘못이 없다.",
        ],
    )
    for no, case in ((990008, "2021두99008"), (990009, "2021두99009")):
        s = _prec_src(
            no,
            court="대법원",
            case=case,
            name="취득세부과처분취소",
            kind="세무",
            kind_code="400108",
            date=20211125,
            refs=None,
            origin="지방세법령정보시스템",
        )
        add(s, _prec_text(s, **same))
    # P10 사건번호 여럿(쉼표), 판시사항 표지가 줄 가운데
    s = _prec_src(
        990010,
        court="대법원",
        case="2019도99010, 2019감도99011",
        name="가상치안질서법위반·보호관찰",
        kind="형사",
        kind_code="400102",
        date=20190829,
        refs="가상치안질서법 제7조",
    )
    add(
        s,
        _prec_text(
            s,
            holding="기록 누락이 반복된 경우 보호관찰을 붙이는 것이 적법한지 여부(적극) 및 그 판단 기준",
            parties=[("피고인 겸 피보호관찰청구자", "피고인")],
            order=["상고를 모두 기각한다."],
            reasons=reasons(2),
        ),
    )
    # P11 단기 연호 선고일자(4290년대 int)
    s = _prec_src(
        990011,
        court="대법원",
        case="4290민상99011",
        name="소유권확인",
        kind="민사",
        kind_code="400101",
        date=42901015,
        refs=None,
    )
    add(
        s,
        _prec_text(
            s,
            holding="가상 토지의 소유권 확인 청구의 이익(소극)",
            order=["상고를 기각한다."],
            reasons=reasons(1),
        ),
    )
    # P12 기준일 뒤 두 번째(시점 분리 단위 2개), 청구기각 계열 아님 — 「상고기각」만
    s = _prec_src(
        990012,
        court="대법원",
        case="2025두99012",
        name="과태료부과처분취소",
        kind="일반행정",
        kind_code="400107",
        date=20251030,
        refs="가상치안질서법 제7조",
    )
    add(
        s,
        _prec_text(
            s,
            holding="[1] 공고 없이 부과한 과태료 처분의 적법 여부(소극) [2] 가. 적극적으로 공고를 게시한 관리자가 과태료를 면하는지 여부(적극) 나. 공고 기간이 지난 뒤 부과한 처분의 효력이 있는지 여부(소극)",
            parties=[("원고,상고인", "원고")],
            lower=("원심판결", "서울고등법원 2025. 6. 20. 선고 2025누99013 판결"),
            order=["상고를 기각한다."],
            reasons=reasons(2),
        ),
    )
    return out


def _adm_src(
    *,
    rid: str,
    no: str,
    name: str,
    ministry: str,
    kind: str,
    form: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    src = {
        "담당부서기관명": ministry,
        "담당부서기관코드": "",
        "담당자명": "",
        "발령번호": no[-5:],
        "발령일자": "20250101",
        "생성일자": "20250101",
        "소관부처명": ministry,
        "소관부처코드": "9900000",
        "시행일자": "20250101",
        "전화번호": "000-0000-0000",
        "제개정구분명": "일부개정",
        "제개정구분코드": "200403",
        "조문형식여부": form,
        "행정규칙ID": rid,
        "행정규칙명": name,
        "행정규칙일련번호": no,
        "행정규칙종류": kind,
        "행정규칙종류코드": "B9999",
        "현행여부": "Y",
    }
    src.update(extra or {})
    return src


SHARED_ADM_ANNEX = _join(
    "## [별표] 출입 등급",
    "[별표]",
    "출입 등급",
    box_table([[["등급"], ["대상"]], [["1급"], ["상시 출입자"]], [["2급"], ["방문자"]]], [4, 8]),
)
REVIEW_ARTICLE = "경찰청장은 이 규칙에 대하여 2026년 1월 1일을 기준으로 매 3년이 되는 시점마다 그 타당성을 검토하여 개선 등의 조치를 하여야 한다."


def admrul_docs(rng: random.Random) -> list[Doc]:
    raw = "lawcorpus/admrul/raw/{}.json"
    out: list[Doc] = []

    # A1 경찰청 훈령 — 헤딩 꼴 `제N조 (…)`·두 칸·붙임, 같은 조문번호 두 번, 개정 꼬리표 잔재, 제목 뒤 꼬리 글
    s1 = _adm_src(
        rid="9900001",
        no="99000000001",
        name="가상지구대운영규칙",
        ministry="경찰청",
        kind="훈령",
        form="Y",
    )
    p = raw.format("9900001_99000000001")
    out.append(
        Doc(
            "admrul:99000000001",
            _join(
                "# 가상지구대운영규칙",
                _articles(
                    [
                        (
                            "제1조 (목적)",
                            "이 규칙은 가상 지구대의 운영에 필요한 사항을 정함을 목적으로 한다.",
                        ),
                        (
                            "제2조  (정의)",
                            '이 규칙에서 "지구대"란 가상 경찰서 소속의 순찰 거점을 말한다.',
                        ),
                        (
                            "제3조(근무 형태)",
                            "- ①지구대의 근무는 주간과 야간으로 나눈다. <개정 2024. 3. 1.>\n- ②야간 근무자는 순찰 기록을 작성한다.\n\n[본조신설 2023. 5. 1.]",
                        ),
                        ("제4조 (보고)", "지구대장은 매일 근무 결과를 경찰서장에게 보고한다."),
                        ("제4조 (보고)", "지구대장은 중요 사건을 즉시 경찰서장에게 보고한다."),
                        ("제5조 (재검토기한) <개정 2025. 1. 1.>", REVIEW_ARTICLE),
                    ]
                ),
            ),
            "admrul",
            "admrul_main",
            s1,
            p,
            amend_tags=[{"anchor": "제3조 ①", "kind": "inline_tag", "tag": "<개정 2024. 3. 1.>"}],
        )
    )
    out.append(
        Doc(
            "admrul:99000000001:addenda",
            _join(
                "# 가상지구대운영규칙 부칙",
                "## 부칙 <제99001호,2025.1.1>",
                "이 훈령은 발령한 날부터 시행한다.",
            ),
            "admrul",
            "admrul_addenda",
            s1,
            p,
            amend_tags=[],
        )
    )
    out.append(
        Doc(
            "admrul:99000000001:annex:별표:000100",
            _join(
                "# 가상지구대운영규칙",
                "## [별표 1] 근무 편성표",
                "[별표 1]",
                "근무 편성표",
                box_table(
                    [
                        [["구분"], ["인원"], ["비고"]],
                        [["주간"], ["4명"], [""]],
                        [["야간"], ["6명"], ["순찰차 2대 99가9999"]],
                    ],
                    [4, 4, 10],
                ),
            ),
            "admrul",
            "admrul_annex",
            _annex_src(s1, no="0001", key="000100", title="근무 편성표"),
            p,
            amend_tags=[],
        )
    )

    # A2 조문형식여부 Y 인데 조문 헤딩 없음
    s2 = _adm_src(
        rid="9900002",
        no="99000000002",
        name="가상민원응대지침",
        ministry="행정안전부",
        kind="예규",
        form="Y",
    )
    p = raw.format("9900002_99000000002")
    out.append(
        Doc(
            "admrul:99000000002",
            "# 가상민원응대지침\n\n민원 담당 공무원은 방문한 민원인에게 처리 기간과 담당 부서를 먼저 알린다.\n\n"
            + _sentence(rng),
            "admrul",
            "admrul_main",
            s2,
            p,
            amend_tags=[],
        )
    )

    # A3 조문형식여부 N 인데 조문 있음 + 본문이 첨부에만 있는 별표(body_in_attachment)
    s3 = _adm_src(
        rid="9900003",
        no="99000000003",
        name="가상장비관리고시",
        ministry="해양경찰청",
        kind="고시",
        form="N",
    )
    p = raw.format("9900003_99000000003")
    out.append(
        Doc(
            "admrul:99000000003",
            _join(
                "# 가상장비관리고시",
                _articles(
                    [
                        (
                            "제1조(목적)",
                            "이 고시는 가상 함정 장비의 관리 기준을 정함을 목적으로 한다.",
                        ),
                        ("제2조(점검)", "장비 담당자는 장비 목록을 매월 점검하여야 한다."),
                        ("제3조(재검토기한)", REVIEW_ARTICLE),
                    ]
                ),
            ),
            "admrul",
            "admrul_main",
            s3,
            p,
            amend_tags=[],
        )
    )
    out.append(
        Doc(
            "admrul:99000000003:annex:별표:000100",
            "# 가상장비관리고시\n\n## [별표 1] 장비 목록",
            "admrul",
            "admrul_annex",
            _annex_src(s3, no="0001", key="000100", title="장비 목록"),
            p,
            amend_tags=[],
            exclude_reason="body_in_attachment",
            flags=["body_in_attachment"],
        )
    )

    # A4·A5 서로 다른 규칙에 같은 본문 별표 + 같은 상투 조문(재검토기한)
    for rid, no, name in (
        ("9900004", "99000000004", "가상청사보안지침"),
        ("9900005", "99000000005", "가상분소보안지침"),
    ):
        s = _adm_src(rid=rid, no=no, name=name, ministry="경찰청", kind="예규", form="Y")
        p = raw.format(f"{rid}_{no}")
        out.append(
            Doc(
                f"admrul:{no}",
                _join(
                    f"# {name}",
                    _articles(
                        [
                            (
                                "제1조(목적)",
                                f"이 예규는 {name[2:-4]}의 출입 보안에 필요한 사항을 정함을 목적으로 한다.",
                            ),
                            ("제2조(재검토기한)", REVIEW_ARTICLE),
                        ]
                    ),
                ),
                "admrul",
                "admrul_main",
                s,
                p,
                amend_tags=[],
            )
        )
        out.append(
            Doc(
                f"admrul:{no}:annex:별표:000100",
                _join(f"# {name}", SHARED_ADM_ANNEX),
                "admrul",
                "admrul_annex",
                _annex_src(s, no="0001", key="000100", title="출입 등급"),
                p,
                amend_tags=[],
            )
        )

    # A6 A1 과 같은 이름·다른 행정규칙ID
    s6 = _adm_src(
        rid="9900006",
        no="99000000006",
        name="가상지구대운영규칙",
        ministry="해양경찰청",
        kind="훈령",
        form="Y",
    )
    p = raw.format("9900006_99000000006")
    out.append(
        Doc(
            "admrul:99000000006",
            _join(
                "# 가상지구대운영규칙",
                _articles(
                    [
                        (
                            "제1조(목적)",
                            "이 규칙은 가상 해양 파출소의 운영에 필요한 사항을 정함을 목적으로 한다.",
                        )
                    ]
                ),
            ),
            "admrul",
            "admrul_main",
            s6,
            p,
            amend_tags=[],
        )
    )
    out.append(
        Doc(
            "admrul:99000000006:annex:별표:000100",
            _join(
                "# 가상지구대운영규칙",
                "## [별표 1] 점검 주기",
                "[별표 1]",
                "점검 주기",
                MERGED_TABLE,
            ),
            "admrul",
            "admrul_annex",
            _annex_src(s6, no="0001", key="000100", title="점검 주기"),
            p,
            amend_tags=[],
        )
    )
    # A7 QA 지문 문서(doc_role = qa_context) — mix 가 CPT 에서 빼야 함(D2-0061 ④)
    s7 = _adm_src(
        rid="9900007",
        no="99000000007",
        name="가상민원문답지문",
        ministry="경찰청",
        kind="예규",
        form="N",
    )
    out.append(
        Doc(
            "admrul:99000000007",
            "# 가상민원문답지문\n\n민원인이 지구대의 야간 근무 시간을 물었고 담당자가 근무표를 안내하였다.",
            "admrul",
            "admrul_main",
            s7,
            raw.format("9900007_99000000007"),
            amend_tags=[],
            doc_role="qa_context",
        )
    )
    return out


def denied_docs(rng: random.Random) -> list[Doc]:
    k = "9999992025010199999"
    s = _law_src(lid="999999", key=k, name="가상비공개자료법", ministry="경찰청")
    return [
        Doc(
            f"law:{k}",
            _join(
                "# 가상비공개자료법",
                _articles(
                    [
                        (
                            "제1조(목적)",
                            "이 법은 권리가 막힌 원천이 하류에서 걸러지는지 시험하기 위한 가상의 법이다.",
                        ),
                        ("제2조(열람)", _sentence(rng)),
                    ]
                ),
            ),
            "synth_denied",
            "law_main",
            s,
            "synthcorpus/denied/999999_1.json",
            amend_tags=[],
        )
    ]


BUILDERS = {
    "law": law_docs,
    "precedent": precedent_docs,
    "admrul": admrul_docs,
    "synth_denied": denied_docs,
}
RENDERER = {
    "law": "ingest.law",
    "precedent": "ingest.precedent",
    "admrul": "ingest.admrul",
    "synth_denied": "ingest.law",
}


def documents(source: str, seed: int = SEED) -> list[Doc]:
    """원천 하나의 문서(쓰기 전). 원천마다 따로 난수를 씨앗에서 끌어내 원천 순서와 무관하게 같음."""
    rng = random.Random(f"vslice:{seed}:{source}")
    docs = BUILDERS[source](rng)
    return sorted(docs, key=lambda d: d.id)


def records(docs: list[Doc], raw_sha: dict[str, str]) -> list[dict[str, Any]]:
    """text_jsonl 레코드 — dup_group 은 낸 문서끼리 묶음 크기 ≥ 2 일 때만."""
    hashes = {d.id: body_hash(d.text) for d in docs}
    size = Counter(h for h in hashes.values() if h)
    out = []
    for d in docs:
        meta: dict[str, Any] = {
            "doc_kind": d.doc_kind,
            "doc_role": d.doc_role,
            "nfc": {"changed": d.nfc_changed is not None, "class": d.nfc_changed},
            "raw_file_id": f"raw:{d.raw_path}",
            "raw_sha256": raw_sha[d.raw_path],
            "render": {
                "dialect": "md-v1",
                "renderer": RENDERER[d.source],
                "version": RENDER_VERSION,
            },
            "src": d.src,
            "triage": {
                "dup_group": hashes[d.id] if size[hashes[d.id]] >= 2 else None,
                "exclude_reason": d.exclude_reason,
                "flags": list(d.flags),
            },
        }
        if d.amend_tags is not None:
            meta["amend_tags"] = d.amend_tags
        out.append(_nfc_all({"id": d.id, "metadata": meta, "source": d.source, "text": d.text}))
    return out


# ───────────────────────────── 산출물 쓰기(spine API) ─────────────────────────────


def _params(source: str, rights: dict[str, str]) -> dict[str, Any]:
    e = SOURCE_ENTRIES[source]
    adapter = e["adapter"]
    return {
        "adapter": adapter,
        "amend_tags": None if adapter == "precedent" else "metadata",
        "attachments": None,
        "fixture": FIXTURE_MARK,  # 합성 표시(실제 ingest 파라미터에는 없는 키) — 실제 산출물과 섞이지 않게
        "history_versions": None,
        "id_fields": e["id_fields"],
        "inputs": e["location"],
        "join": None,
        "origin_method": None,
        "origin_model": None,
        "origin_parts": None,
        "out_of_scope_mode": None,
        "out_of_scope_subsets": [],
        "qa_extract": None,
        "qa_id_fields": [],
        "register_only": False,
        "register_only_subsets": [],
        "relevance_meta": "none",
        "review": None,
        "rights": rights,
        "route_assignment": "none",
        "sample": None,
        "source": source,
        "split_index": None,
        "split_restore": "none",
        "third_party_excerpt": [],
    }


def _body(
    source: str,
    role: str,
    params: dict[str, Any],
    parents_in_run: dict[str, str],
    inventory: dict[str, Any] | None,
) -> dict[str, Any]:
    body = {
        "command": "register",
        "contract_version": CONTRACT_VERSION,
        "params": params,
        "params_hash_excludes": ["log_level", "num_workers"],
        "parents_in_run": parents_in_run,
        "role": role,
        "source_review": {
            "basis": SOURCE_ENTRIES[source]["basis"],
            "pending_human_decision": False,
            "source": source,
        },
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
    }
    if inventory is not None:
        body["source_inventory"] = inventory
    return body


def _commit(
    output_dir: Path,
    *,
    name: str,
    type_: str,
    body: dict[str, Any],
    rights: dict[str, str],
    parents: list[dict[str, str]],
    measures: dict[str, Any],
    write_payload: Any,
    root: Path,
) -> Path:
    w = mf.ArtifactWriter(output_dir, tool=TOOL, name=name)
    write_payload(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(
        json.dumps(measures, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    me = Path(__file__).resolve()
    mf.write_run_context(
        w.path,
        argv=[FIXTURE_MARK, str(root)],
        recipe=None,
        origin={},
        paths={
            "corpus_dir": {"path": str((root / "corpus").resolve()), "origin": "인자 (fixture)"},
            "output_dir": {"path": str(output_dir.resolve()), "origin": "인자 (fixture)"},
        },
        re_run=f"python {FIXTURE_MARK} <root>",
    )
    engine_versions = {"fixture": "1", "zstandard": zstandard.__version__}
    ph = mf.params_hash(body["params"])
    dk = mf.derivation_key(
        parents=parents,
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions,
        contract_version=CONTRACT_VERSION,
        source_digest=mf.tree_digest([me], base=me.parent),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return w.commit(
        {
            "chat_line": None,
            "contract_version": CONTRACT_VERSION,
            "derivation_key": dk,
            "measures": mf.MEASURES_NAME,
            "name": name,
            "params_hash": ph,
            "parents": parents,
            "producer": {
                "engine": "builtin",
                "engine_versions": engine_versions,
                "git_sha": "unknown",
                "image_digest": None,
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
            },
            "provenance_class": "human",
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "resumed_from": None,
            "rights": rights,
            "tokenizer_line": None,
            "type": type_,
        }
    )


def build_source(
    root: Path, source: str, *, seed: int = SEED, denied_rights: dict[str, str] | None = None
) -> dict[str, Any]:
    """원천 하나의 raw·text 산출물을 만든다. 반환 = {raw, text(경로), raw_cid, text_cid, raw_ref, text_ref, name}."""
    root = Path(root)
    output_dir, corpus_dir = root / "output", root / "corpus"
    docs = documents(source, seed)
    rights = rights_for(source, denied_rights)
    params = _params(source, rights)
    stem = source.replace("_", "-")

    # 원천 파일(가짜 corpus) — 원천 레코드를 파일별로 모은 JSON(실제 판례 parquet 대신 JSON)
    by_file: dict[str, list[dict[str, Any]]] = {}
    for d in docs:
        by_file.setdefault(d.raw_path, []).append(
            {"doc_kind": d.doc_kind, "id": d.id, "src": d.src}
        )
    raw_sha: dict[str, str] = {}
    rows = []
    for rel in sorted(by_file):
        data = (
            json.dumps(
                {"fixture": FIXTURE_MARK, "records": _nfc_all(by_file[rel])},
                ensure_ascii=False,
                indent=1,
                sort_keys=True,
            )
            + "\n"
        ).encode("utf-8")
        f = corpus_dir / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        raw_sha[rel] = hashlib.sha256(data).hexdigest()
        rows.append(
            {
                "attached_to": [],
                "format": "json",
                "id": f"raw:{rel}",
                "magic": "text",
                "origin": {"dataset": source, "path": rel, "subtype": "record"},
                "path": rel,
                "rights_ref": source,
                "sha256": raw_sha[rel],
                "size": len(data),
                "source": source,
                "triage": {
                    "canonical": True,
                    "canonical_of": None,
                    "convert": None,
                    "dup_group": None,
                    "exclude_reason": None,
                    "flags": [],
                    "relevance_tier_meta": None,
                    "route": None,
                },
            }
        )
    rows.sort(key=lambda r: r["id"])
    inv_lines = "\n".join(f"{r['path']}\0{r['size']}" for r in rows)
    inventory = {
        "bytes": sum(r["size"] for r in rows),
        "digest": "sha256:" + hashlib.sha256(inv_lines.encode()).hexdigest(),
        "files": len(rows),
        "sidecars": [],
    }
    raw_dir = _commit(
        output_dir,
        name=f"{stem}-raw",
        type_="raw_files",
        body=_body(source, "raw", params, {}, inventory),
        rights=rights,
        parents=[],
        measures={"ingest.raw_files": len(rows), "vslice.fixture": FIXTURE_MARK},
        write_payload=lambda p: write_jsonl_zst(p / "index" / "shard_000000.jsonl.zst", rows),
        root=root,
    )
    raw_cid = mf.read_manifest(raw_dir)["content_id"]

    recs = records(docs, raw_sha)
    groups = Counter(
        r["metadata"]["triage"]["dup_group"] for r in recs if r["metadata"]["triage"]["dup_group"]
    )
    measures = {
        "ingest.documents": len(recs),
        "ingest.documents_by_kind": dict(
            sorted(Counter(r["metadata"]["doc_kind"] for r in recs).items())
        ),
        "ingest.documents_by_role": {
            "corpus": sum(r["metadata"]["doc_role"] == "corpus" for r in recs),
            "qa_context": sum(r["metadata"]["doc_role"] == "qa_context" for r in recs),
        },
        "ingest.dup_documents": sum(groups.values()),
        "ingest.dup_groups": len(groups),
        "ingest.exclude_reason_counts": dict(
            sorted(
                Counter(
                    r["metadata"]["triage"]["exclude_reason"]
                    for r in recs
                    if r["metadata"]["triage"]["exclude_reason"]
                ).items()
            )
        ),
        "vslice.fixture": FIXTURE_MARK,
    }
    text_dir = _commit(
        output_dir,
        name=f"{stem}-text",
        type_="text_jsonl",
        body=_body(source, "text", params, {"raw": raw_cid}, None),
        rights=rights,
        parents=[{"content_id": raw_cid, "role": "raw"}],
        measures=measures,
        write_payload=lambda p: write_jsonl_zst(p / "documents" / "shard_000000.jsonl.zst", recs),
        root=root,
    )
    text_m = mf.read_manifest(text_dir)
    return {
        "name": stem,
        "raw": raw_dir,
        "text": text_dir,
        "raw_cid": raw_cid,
        "text_cid": text_m["content_id"],
        "raw_ref": f"art://{TOOL}/{stem}-raw@v{mf.read_manifest(raw_dir)['version']}",
        "text_ref": f"art://{TOOL}/{stem}-text@v{text_m['version']}",
    }


@dataclass(frozen=True)
class Upstream:
    root: Path
    output_dir: Path
    corpus_dir: Path
    sources_toml: Path
    arts: dict[str, dict[str, Any]]  # 원천 키 → build_source 반환

    def summary(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "output_dir": str(self.output_dir),
            "corpus_dir": str(self.corpus_dir),
            "sources_toml": str(self.sources_toml),
            "arts": {k: {kk: str(vv) for kk, vv in v.items()} for k, v in self.arts.items()},
        }


def build(
    root: Path,
    *,
    seed: int = SEED,
    sources: tuple[str, ...] = SOURCES,
    denied_rights: dict[str, str] | None = None,
) -> Upstream:
    """<root>/output(산출물)·<root>/corpus(가짜 원천 파일)·<root>/recipe/sources.toml(원천 레지스트리 fixture)."""
    root = Path(root)
    rdir = root / "recipe"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "sources.toml").write_text(sources_toml_text(denied_rights), encoding="utf-8")
    arts = {s: build_source(root, s, seed=seed, denied_rights=denied_rights) for s in sources}
    return Upstream(root, root / "output", root / "corpus", rdir / "sources.toml", arts)


# ───────────────────────────── 특이점 목록(기준선 REPORT.md 의 절) ─────────────────────────────

#: (키, 원천, 문서 id, 뜻) — 하류 도구 시험이 「이 꼴을 어떻게 다루나」를 고정할 때 이 id 를 쓴다.
QUIRKS: tuple[tuple[str, str, str, str], ...] = (
    (
        "heading_space",
        "law",
        "law:9900012025010199001",
        "§2.1 `## 제3조 (순찰구역의 지정)` — 조 번호와 괄호 사이 공백",
    ),
    (
        "heading_no_title_deleted",
        "law",
        "law:9900012025010199001",
        "§2.1 `## 제4조` + 본문 「삭제 <2024.12.31>」 — 제목 없는 삭제 조문",
    ),
    (
        "article_empty_body",
        "law",
        "law:9900012025010199001",
        "§2.1 `## 제6조` 헤딩 바로 뒤 다음 헤딩 — 본문 빈 조문",
    ),
    (
        "article_ui",
        "law",
        "law:9900012025010199001",
        "§2.1 `## 제5조의2(기록의 보존)` — 가지 조문, 본문이 제5조를 인용(cloze 가 쉬워짐)",
    ),
    ("police_ministry", "law", "law:9900012025010199001", "pbench 경찰 소관 — 소관부처 = 경찰청"),
    (
        "police_ministry_multi",
        "law",
        "law:9900042025040199004",
        "소관부처 「경찰청,행정안전부」 — 쉼표로 나눠야 경찰 소관",
    ),
    (
        "gfm_table_annex",
        "law",
        "law:9900012025010199001:annex:별표:000200E",
        "별표 안 GFM 표(| --- |)",
    ),
    (
        "annex_dup_across_laws",
        "law",
        "law:9900012025010199001:annex:별표:000100E",
        "§3 L1·L2 별표 1 이 제목 줄만 다르고 본문 같음 → 같은 dup_group(다른 법령키) — 짝 law:9900022025020199002:annex:별표:000100E",
    ),
    (
        "box_table_regular",
        "law",
        "law:9900012025010199001:annex:별표:000100E",
        "prep 괘선 표 — 열 위치 일정(표시 폭 기준, 한글·괘선 2칸)",
    ),
    (
        "box_table_merged",
        "law",
        "law:9900022025020199002:annex:별표:000200E",
        "prep 괘선 표 — 병합 칸(열 위치가 줄마다 다름 → irregular_columns)",
    ),
    (
        "nfc_changed_meta",
        "law",
        "law:9900022025020199002:annex:별표:000200E",
        "metadata.nfc.changed = true(class cjk_compat_ideograph)",
    ),
    ("no_article_headings", "law", "law:9900032025030199003", "§2.1 조문 헤딩이 하나도 없는 본문"),
    (
        "annex_empty_body",
        "law",
        "law:9900032025030199003:annex:서식:000100F",
        "헤딩만 남은 서식 → exclude_reason empty_body",
    ),
    (
        "long_document",
        "law",
        "law:9900042025040199004",
        "§1 아주 긴 본문(조문 600개 이상, 10만 자 이상)",
    ),
    ("polarity_multi_line", "precedent", "prec:990001", "§2.2 한 줄에 「가. …(소극) 나. …(적극)」"),
    ("order_appeal_dismissed", "precedent", "prec:990001", "§2.2 주문 「상고를 기각한다.」"),
    (
        "refs_bracket_and_dongbeop",
        "precedent",
        "prec:990001",
        "§2.2 참조조문 `[1] … / [2] …, 동법 제7조`",
    ),
    (
        "recent_precedent",
        "precedent",
        "prec:990001",
        "pbench time_split — 선고일자 20250918 ≥ 2025-07 (짝 prec:990012)",
    ),
    (
        "lower_court_link",
        "precedent",
        "prec:990001",
        "§3 원심판결 「서울고등법원 … 2024노99002」 → prec:990002(같은 법원)",
    ),
    (
        "same_case_other_court",
        "precedent",
        "prec:990003",
        "§3 사건번호 2024노99002 가 prec:990002 와 같고 법원(부산고등법원)만 다름 — 이으면 안 됨",
    ),
    (
        "order_remand",
        "precedent",
        "prec:990004",
        "§2.2 주문 「원심판결을 파기하고, 사건을 … 환송한다.」",
    ),
    (
        "holding_unmarked_item",
        "precedent",
        "prec:990004",
        "§2.2 판시사항 `[1] …의 의미 [2] …(적극)` — 표지 없는 항목 섞임",
    ),
    (
        "refs_ganada",
        "precedent",
        "prec:990004",
        "§2.2 참조조문 `가.나. 가상교통안내법 제2조, 제2조의2`",
    ),
    (
        "lower_court_named_wonpangyeol",
        "precedent",
        "prec:990004",
        "구간 이름 `### 원판결`(원심판결 아님), 원심이 코퍼스에 없음",
    ),
    (
        "date_null",
        "precedent",
        "prec:990005",
        "§1 선고일자·선고·판결유형 null(산재 출처) — 짝 prec:990006",
    ),
    (
        "pii_like",
        "precedent",
        "prec:990005",
        "prep PII 꼴(가짜 주민등록번호·전화) + 보호 대상(사건번호·조문 인용)",
    ),
    (
        "related_chain",
        "precedent",
        "prec:990006",
        "§2.2 연관판결 「서울행정법원,2019구단99005,1심」 → prec:990005",
    ),
    (
        "precedent_empty_body",
        "precedent",
        "prec:990006",
        "§0 본문 = 제목 + 연관판결 한 줄 → exclude_reason empty_body",
    ),
    (
        "refs_old_version",
        "precedent",
        "prec:990007",
        "§2.2 `구 …(… 개정되기 전의 것) 제3조(현행 … 참조) , 같은법시행령 제2조`",
    ),
    ("order_mixed", "precedent", "prec:990007", "§2.2 섞인 주문(파기 환송 + 나머지 상고기각)"),
    (
        "precedent_dup_body",
        "precedent",
        "prec:990008",
        "§3 prec:990009 와 본문 같음(제목 줄만 다름) → 같은 dup_group, 다른 사건",
    ),
    ("multi_case_number", "precedent", "prec:990010", "§3 사건번호 「2019도99010, 2019감도99011」"),
    ("polarity_mid_line", "precedent", "prec:990010", "§2.2 표지 「(적극)」가 줄 가운데"),
    ("dangi_date", "precedent", "prec:990011", "§1 단기 연호 선고일자 42901015"),
    ("adm_heading_space", "admrul", "admrul:99000000001", "§2.3 `## 제1조 (목적)`"),
    ("adm_heading_double_space", "admrul", "admrul:99000000001", "§2.3 `## 제2조  (정의)` — 두 칸"),
    ("adm_duplicate_article_no", "admrul", "admrul:99000000001", "§2.3 같은 조문번호(제4조) 두 번"),
    (
        "adm_amend_residue",
        "admrul",
        "admrul:99000000001",
        "§2.3 본문 잔재 `<개정 …>`·`[본조신설 …]`",
    ),
    (
        "adm_heading_tail",
        "admrul",
        "admrul:99000000001",
        "§2.3 제목 뒤 꼬리 글 `## 제5조 (재검토기한) <개정 …>`",
    ),
    (
        "adm_form_y_no_articles",
        "admrul",
        "admrul:99000000002",
        "§2.3 조문형식여부 Y 인데 조문 없음",
    ),
    (
        "adm_form_n_with_articles",
        "admrul",
        "admrul:99000000003",
        "§2.3 조문형식여부 N 인데 조문 있음",
    ),
    (
        "adm_body_in_attachment",
        "admrul",
        "admrul:99000000003:annex:별표:000100",
        "§0 exclude_reason body_in_attachment",
    ),
    (
        "adm_annex_dup_across_rules",
        "admrul",
        "admrul:99000000004:annex:별표:000100",
        "§3 짝 admrul:99000000005:annex:별표:000100 — 같은 dup_group",
    ),
    (
        "adm_boilerplate_article",
        "admrul",
        "admrul:99000000004",
        "§2.3 상투 조문(재검토기한)이 여러 규칙에 같음 — A1·A3·A5",
    ),
    (
        "adm_same_name_other_id",
        "admrul",
        "admrul:99000000006",
        "§3 admrul:99000000001 과 같은 이름, 다른 행정규칙ID",
    ),
    (
        "rights_denied_source",
        "synth_denied",
        "law:9999992025010199999",
        "권리 차단 — store 만 allow, train·evaluate 등 deny",
    ),
    # 세로 한 줄 계약 동결(2026-10-23 07:20) 뒤 A12 요구 꼴로 더한 것
    (
        "eligible_articles_police",
        "law",
        "law:9900012025010199001",
        "derive 적격 조 5개(제3·5·5의2·8·9조) — 경찰 소관 항목 표집 재료",
    ),
    (
        "heading_double_space_law",
        "law",
        "law:9900022025020199002",
        "법령 헤딩 두 칸 `## 제3조  (점검 기록)`(derive 헤딩 꼴 넷)",
    ),
    (
        "deleted_with_title",
        "law",
        "law:9900022025020199002",
        "제목 있는 삭제 조문 `## 제8조(옛 표지의 철거)` + 「삭제 <…>」 → deleted",
    ),
    (
        "too_few_articles",
        "law",
        "law:9900052025050199005",
        "적격 조 3개 → too_few_articles, 항목 표집 0",
    ),
    (
        "qa_context_doc",
        "admrul",
        "admrul:99000000007",
        "metadata.doc_role = qa_context — mix 가 빼야 함(MX-01)",
    ),
    (
        "box_table_single_line",
        "law",
        "law:9900012025010199001:annex:별표:000300E",
        "칸이 모두 한 줄인 한글 괘선 표 — 정규화 대상(PR-01)",
    ),
    (
        "box_table_multiline_cell",
        "law",
        "law:9900012025010199001:annex:별표:000100E",
        "칸 하나가 두 줄(「기록 누락」+「(반복)」) → kept.multiline_cell(PR-01b)",
    ),
    (
        "duplicate_title",
        "law",
        "law:9900022025020199002",
        "같은 제목 두 조(제4조·제5조 「표지의 색상」) → 둘 다 duplicate_title",
    ),
    (
        "title_contains_article_no",
        "law",
        "law:9900022025020199002",
        "제목에 정답 조 번호가 든 조(제6조) → answer_in_prompt",
    ),
    (
        "duplicate_article_key",
        "law",
        "law:9900042025040199004",
        "같은 조 열쇠(제300조) 두 번 → duplicate_key",
    ),
    ("email_like", "precedent", "prec:990005", "PII 이메일 꼴 + 보호 대상 「제12조의2 제3항」"),
    (
        "holding_multi_marker",
        "precedent",
        "prec:990007",
        "한 항목에 표지 둘(적극·소극) → multi_marker",
    ),
    (
        "holding_mixed_bracket_ganada",
        "precedent",
        "prec:990012",
        "판시사항 `[1] … [2] 가. … 나. …` — 두 표지 섞임",
    ),
    (
        "holding_answer_word_in_issue",
        "precedent",
        "prec:990012",
        "쟁점 글에 「적극」이 든 항목(가.) → answer_in_prompt",
    ),
    (
        "adm_box_table_merged",
        "admrul",
        "admrul:99000000006:annex:별표:000100",
        "행정규칙 별표의 병합 칸 괘선 표",
    ),
    (
        "adm_box_table_regular",
        "admrul",
        "admrul:99000000001:annex:별표:000100",
        "행정규칙 별표의 정규화 가능한 괘선 표",
    ),
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="세로 한 줄 합성 상류(가짜 ingest 산출물) 생성기")
    ap.add_argument("root", type=Path)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    print(json.dumps(build(a.root, seed=a.seed).summary(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
