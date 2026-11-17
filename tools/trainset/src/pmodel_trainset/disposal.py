# SPDX-License-Identifier: Apache-2.0
"""019 주문 라벨 표 `disp-1`(계약 상수 — docs/tools/trainset.md §5.4)와 주문 구간 찾기.

라벨은 **원천 필드 `disposalcontent`(주문 문구)의 문장마다** 닫힌 정규식 표로 매긴다 — 원천 코드 `disposalform` 은 읽지 않는다(TS-07).
표에 맞는 라벨이 없고 「부수」 문장(소송비용·가집행·노역장 유치 등 라벨 없는 문장)도 아니면 그 기록은 보류(`disposal_unmapped`).
표를 한 줄이라도 바꾸면 새 판(`disp-2`) — 첫 값은 구현 회차 4 의 원천 표본(형사·민사·행정 각 100, §18.7)에서 정했다.

주문 구간 = 정제 문서에서 줄 「주문」(글자 사이 공백 허용) 다음부터 구조 줄 「취지」·「청구취지」·「항소취지」·「상고취지」·「이유」·「범죄사실」 앞까지.
프롬프트에서는 이 구간과 그 앞(문서 머리 — 사건명 줄 포함)을 지운다.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

DISP_VERSION = "disp-1"
#: T4 의 meta.qa.question(차단목록·근접 대조 글) — 프롬프트의 재료는 판결문(지문 `doc`)이고 물음은 이 고정 글 하나
QUESTION = "판결문을 읽고 주문에 해당하는 라벨을 모두 고르십시오."

#: 라벨 표 — (라벨, 갈래, 정규식). 문장의 공백을 모두 뺀 글에 `search`. 한 문장에 여럿이 맞으면 모두(「징역 2년 및 벌금 …에 처한다」 = 징역·벌금).
#: 산출의 라벨 순서 = 이 표의 순서(같은 집합이면 같은 글).
LABEL_TABLE: tuple[tuple[str, str, str], ...] = (
    # ── 상소 ──
    ("항소기각", "상소", r"항소.*?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)"),
    ("상고기각", "상소", r"상고.*?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)"),
    ("항고기각", "상소", r"(?<!재)항고.*?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)"),
    ("원심파기", "상소", r"파기한다|파기하고|파기하며|파기\.?$"),
    (
        "원판결취소",
        "상소",
        r"(?:제1심|1심|원심|원|재심대상)(?:판결|결정|심판).*?취소(?:한다|하고|하며|하는바)",
    ),
    ("원판결변경", "상소", r"(?:제1심|1심|원심|원)(?:판결|결정).*?변경(?:한다|하고)"),
    ("환송", "상소", r"환송한다|환송하고"),
    ("이송", "상소", r"이송한다|이송하고"),
    # ── 형사 ──
    ("징역", "형사", r"(?<!무기)징역(?:\d|장기|단기|형?을?\d|\(장기)|무기징역에처"),
    ("금고", "형사", r"금고\d"),
    ("벌금", "형사", r"벌금\d"),
    ("구류", "형사", r"구류\d"),
    ("집행유예", "형사", r"집행을유예"),
    ("선고유예", "형사", r"선고를유예"),
    ("무죄", "형사", r"무죄(?:로판결한다|를선고한다|이다|\.?$)"),
    ("면소", "형사", r"면소(?:한다|를선고한다|\.?$)"),
    (
        "공소기각",
        "형사",
        r"공소(?:를|는)(?:각|모두)?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)",
    ),
    ("몰수", "형사", r"몰수한다|몰수하고"),
    ("추징", "형사", r"추징한다|추징하고"),
    ("형면제", "형사", r"형(?:의집행)?을면제"),
    ("치료감호", "형사", r"치료감호에처"),
    # ── 민사 ──
    (
        "이행명령",
        "민사",
        r"(?:지급|이행|인도|명도|철거|퇴거|양도|말소|인수|반환)(?:하라|한다|하고|하며)",
    ),
    (
        "청구기각",
        "민사",
        r"(?:청구|사건소|(?<![가-힣])소)(?:를|들을|는|와|및|도)?.*?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)",
    ),
    ("각하", "민사", r"각하(?:한다|하고|\.?$)"),
    ("확인", "민사", r"확인(?:한다|하고)"),
    (
        "신청기각",
        "민사",
        r"신청(?:을|들을|은)?(?:각|모두)?기각(?:한다|하고|하며|하는바|하는것으로|하기로한다|\.?$)",
    ),
    ("이혼", "민사", r"이혼한다"),
    # ── 행정·민사 취소(판결 취소가 아닌 처분·행위 취소) ──
    (
        "처분등취소",
        "행정",
        r"(?:(?:처분|부과|재결|심결|명령|고지|등록|(?<![원심1])결정)|\d원)(?:을|를|은|는)?(?:각|모두)?취소(?:한다|하고|하는바)|(?:계약|합의|행위)[^.]{0,30}?취소(?:한다|하고|하는바)",
    ),
)
#: 「부수」 문장(라벨 없음 — 문장이 이것에만 맞으면 라벨 없이 지나감)
AUX_TABLE: tuple[str, ...] = (
    r"비용.*?부담",
    r"가집행",
    r"노역장",
    r"가납",
    r"구금일수|산입한다",
    r"공시",
    r"단수금액",
    r"열람에제공",
    r"친권자|양육자|양육비|면접교섭",
    r"참가신청을허가",
    r"보호관찰|사회봉사|수강|이수|부착|공개|고지|취업제한|명한다",
    r"환부한다|피해자에게교부",
    r"(?:집행|효력)을정지",
)
LABELS = tuple(x[0] for x in LABEL_TABLE)
_LAB = tuple((name, re.compile(rx)) for name, _g, rx in LABEL_TABLE)
_AUX = tuple(re.compile(rx) for rx in AUX_TABLE)
_SENT_END = re.compile(r"(?<=다)\.\s+|(?<=다)\.$")
_HANGUL = re.compile(r"[가-힣]")
_LEAD = re.compile(r"^(?:\d+|[가-하])[.)]\s*|^\(\d+\)\s*")


def sentences(items: Sequence[str]) -> list[str]:
    """주문 문구 목록 → 문장 목록(항목 안의 문장 끝 「다.」에서 더 가름, 앞 번호표 「1.」·「가.」 를 뗌, 빈 문장 버림)."""
    out: list[str] = []
    for it in items:
        for s in _SENT_END.split(str(it)):
            s = _LEAD.sub("", s.strip()).strip()
            if (
                len(_HANGUL.findall(s)) >= 2
            ):  # 「다」·「.」 같은 조각(원천 항목 가름의 찌꺼기)은 문장이 아님
                out.append(s)
    return out


def sentence_labels(s: str) -> tuple[list[str], bool]:
    """(맞은 라벨 목록 — 표 순서, 부수 문장인가)."""
    c = "".join(s.split())
    labs = [name for name, rx in _LAB if rx.search(c)]
    return labs, (not labs and any(rx.search(c) for rx in _AUX))


def labels_of(items: Sequence[str] | None) -> tuple[list[str], list[str]]:
    """주문 문구 → (라벨 목록 — 표 순서·중복 없음, 표에 안 맞은 문장 목록). 안 맞은 문장이 하나라도 있으면 그 기록은 보류(disposal_unmapped)."""
    got: set[str] = set()
    miss: list[str] = []
    for s in sentences(items or []):
        labs, aux = sentence_labels(s)
        if labs:
            got.update(labs)
        elif not aux:
            miss.append(s)
    return [x for x in LABELS if x in got], miss


# ───────────────────────────── 주문 구간 ─────────────────────────────

_START = re.compile(r"주\s*문")
_END = re.compile(
    r"취\s*지|청\s*구\s*취\s*지|항\s*소\s*취\s*지|상\s*고\s*취\s*지|이\s*유|범\s*죄\s*사\s*실"
)


def locate(text: str) -> tuple[int, int] | None:
    """주문 구간 — (「주문」 줄 번호, 끝 구조 줄 번호) | None(못 찾음 — disposal_unlocated). 줄 번호는 `text.split("\\n")` 기준, 첫 「주문」 줄."""
    lines = text.split("\n")
    start = next((i for i, ln in enumerate(lines) if _START.fullmatch(ln.strip())), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if _END.fullmatch(lines[j].strip())), None)
    return None if end is None else (start, end)


def prompt_body(text: str) -> str | None:
    """프롬프트 글 — 주문 구간과 문서 머리(주문 줄 앞 전부)를 지우고 끝 구조 줄부터. 못 찾으면 None."""
    loc = locate(text)
    if loc is None:
        return None
    return "\n".join(text.split("\n")[loc[1] :]).strip()


def cut_problem(prompt: str) -> str | None:
    """T4 프롬프트에서 문서 머리·주문 구간이 지워졌나(사후 검사 trainset.sections_cut — TS-13 의 019 몫): 라벨 줄 뒤 판결문 글의 첫 줄이 끝 구조 줄(취지·이유 등)이고
    문서 제목 줄(「# 」)이 없어야 함. 문제가 없으면 None."""
    body = prompt.split("\n\n", 1)[1] if "\n\n" in prompt else ""
    lines = [ln for ln in body.split("\n") if ln.strip()]
    if not lines or not _END.fullmatch(lines[0].strip()):
        return "판결문 글이 끝 구조 줄(취지·이유 등)로 시작하지 않음 — 주문 구간이 남았을 수 있음"
    if any(ln.startswith("# ") for ln in lines):
        return "문서 제목 줄이 남음 — 문서 머리를 지우지 않음"
    return None
