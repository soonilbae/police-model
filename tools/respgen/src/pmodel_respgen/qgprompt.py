# SPDX-License-Identifier: Apache-2.0
"""`QG_PROMPT_V1`(respgen.md §35.8 ③) — 프롬프트 묶음 파일 `qg_prompt_v1.txt` 를 읽어 계획·생성·재풀이 요청 글을 짓는다.

파일 머리(첫 「=== 」 줄 앞)는 MIT 고지와 설명 — 요청 글에 들어가지 않는다. 묶음의 sha256 은 산출 머리 `prompt_pack_sha256`·상수 판 `QG_PROMPT_V1`.
요청 글마다 sha256 을 후보 기록 `gen.prompt.sha256` 과 호출 장부에 남긴다(재생·감사 재료).
"""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path
from string import Template

PROMPT_FILE = Path(__file__).resolve().with_name("qg_prompt_v1.txt")
PROMPT_ID = "QG_PROMPT_V1"
#: 판 2 묶음(§35.27 — QG_PROMPT_V1 사본 + 판 2 규칙 · gen_rule = qg-gen-2 run 만). 판 1 run 은 이 파일을 읽지 않음
PROMPT_FILE_V2 = Path(__file__).resolve().with_name("qg_prompt_v2.txt")
PROMPT_ID_V2 = "QG_PROMPT_V2"


def prompt_id(v2: bool = False) -> str:
    return PROMPT_ID_V2 if v2 else PROMPT_ID


_SECTION = re.compile(r"^=== ([a-z_.]+) ===$", re.M)
#: 재풀이 답 꼴 안내(꼴 모양별)
ANSWER_HINT = {
    "letter": "보기 글자 하나(A·B·C·D 가운데)",
    "ox": "O 또는 X",
    "ox_pair": "두 진술 각각 O 또는 X 를 쉼표로(예: O,X)",
    "truefalse": "참 또는 거짓",
    "span": "원문의 구절 그대로(짧게)",
    "list": "해당하는 것을 모두, 쉼표로",
}


@lru_cache(maxsize=2)
def pack_bytes(v2: bool = False) -> bytes:
    return (PROMPT_FILE_V2 if v2 else PROMPT_FILE).read_bytes()


def pack_sha256(v2: bool = False) -> str:
    return hashlib.sha256(pack_bytes(v2)).hexdigest()


@lru_cache(maxsize=2)
def sections(v2: bool = False) -> dict[str, str]:
    text = pack_bytes(v2).decode("utf-8")
    ms = list(_SECTION.finditer(text))
    out: dict[str, str] = {}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out[m.group(1)] = text[m.end() + 1 : end].rstrip("\n")
    return out


def _sub(name: str, v2: bool = False, **kw: str) -> str:
    return Template(sections(v2)[name]).substitute(**kw)


def plan_prompt(*, chunk: str, cands: str, max_facts: int, v2: bool = False) -> str:
    return _sub("plan", v2, chunk=chunk, cands=cands or "(없음)", max_facts=str(max_facts))


def gen_prompt(
    *,
    shape: str,
    form: str,
    title: str,
    article: str,
    scope: str,
    modality: str,
    k_point: str,
    a_point: str,
    answer: str,
    anchor: str,
    keyword: str,
    template: str,
    evidence: str,
    chunk: str,
    retry: bool,
    v2: bool = False,
    attrib: str = "",
) -> str:
    task = sections(v2)[f"task.{shape}"]
    extra = {"attrib": attrib or "(없음)"} if v2 else {}
    body = _sub(
        "gen",
        v2,
        **extra,
        form=form,
        title=title or "(없음)",
        article=article or "(없음)",
        scope=scope or "(없음)",
        modality=modality or "(없음)",
        k_point=k_point or "(없음)",
        a_point=a_point or "(없음)",
        answer=answer or "(없음)",
        anchor=anchor or "(없음)",
        keyword=keyword or "(없음)",
        template=template,
        evidence=evidence,
        chunk=chunk,
        task=task,
    )
    return body + ("\n" + sections(v2)["retry"] if retry else "")


def solve_prompt(*, chunk: str, question: str, hint: str, v2: bool = False) -> str:
    return _sub("solve", v2, chunk=chunk, question=question, answer_hint=ANSWER_HINT[hint])


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
