# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 별칭 VN, 판정 규칙 정규식 한 줄
"""판례 참조조문 정답 노출 판정 — **정본 = eval `pmodel_eval/precleak.py`**, trainset `pmodel_trainset/precleak.py` 는 바이트 같은 사본.

쓰는 곳: eval 떼어 둔 몫 묶음의 판례 참조조문(`prec_articles` — 판시사항에 정답 조가 든 문항을 적격에서 뺌)·115 쟁점 판단(`issue` — 지문·질문의
노출 표시), trainset 판례 참조조문 과제 T8(판시사항에 정답 조가 든 후보를 뺌 — 사람 결정 D2-0555 ③). 두 도구가 같은 판정을 쓰도록 모듈째 사본을
두고, trainset 시험 `tests/test_trainset_t8_leak.py` 가 두 파일의 바이트를 대조한다(정본이 바뀌면 실패해 알림). 의존은 검증기 사본
`_vendor/pmodel_verify/norms.py`(두 도구의 사본이 바이트 같음 — 같은 시험이 대조)뿐.

규칙 판 `prec-leak-2`(사람 결정 D2-0557 ① — 「법령이름은 경찰기출문제에서 사용한 것을 참고하여 띄어쓰기가 적용되지 않도록」): 「드러남」 =
  ① `article_keys(판시사항)` 와 정답 열쇠가 겹침
  ② 공백을 뺀 판시사항에 「<열쇠의 법령 이름><제N조>」가 글자 그대로(뒤에 「의M」 없이 — 「제3조의2」 는 제3조가 아님)
  ③ **정규화 대조**(판 2 에서 더함): 판시사항의 조 언급마다 앞 이름 문맥을 읽어, 정규화한 이름 문맥이 정규화한 정답 법령 이름으로 끝나고 조가 같음.
     법령 이름 정규화 = 띄어쓰기 없는 꼴(경찰 기출 표기처럼 공백을 비교에 쓰지 않음) · 괄호 안(개정 연혁 「(2009. 1. 30. 법률 제9401호로 …
     개정되기 전의 것)」·닫히지 않은 괄호) 지움 · 따옴표(「」『』‘’“” 등)·가운뎃점 지움 — 따옴표 너머 이름을 읽음 · 앞 열거 표지([1]·가.·/)와
     이음(및·와·항·호 — 「제2의7호」 꼴 포함) 뗌 · 「구」「신」 접두 뗌 · 이름 뒤 조사(이·가·은·는·의·상·에서·에) 하나 허용 · 「제」 없는 조 표기(「형법 195조」)도 조 언급.
     판시사항 쪽: 「같은 법」「동법」(+시행령·시행규칙) = 앞 조 언급의 이름(시행령·시행규칙·부칙 뗌) + 접미, 앞 조 언급과 「같은 법」 사이에 줄글이 있으면
     (「구 자연공원법 위반으로 기소된 사안에서 … 같은 법 제82조」) 그 줄글에 정답 법령 이름이 들어 있으면 같은 법 · 이름 없이 이음(「, 제5조」)만이면
     앞 이름을 이어받음 · 「부칙 제N조」 = 앞 이름 + 「부칙」(본칙 조와 섞지 않음).
  정답 쪽 열쇠는 부르는 쪽이 준다: eval 은 정답 열쇠(`reference_keys` — 검증기가 읽는 열쇠), trainset T8 은 그것에 더해 참조조문 글 전체를 같은
  규칙으로 읽은 열쇠(`ref_leak_keys` — 「같은 법」·부칙 조·괄호 연혁이 깨뜨린 이름까지)를 합쳐 줌.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from ._vendor.pmodel_verify import norms as VN

#: 이 판정의 규칙 판(두 도구의 산출 규칙 이름이 이 판을 뜻함 — eval `hs-prec-3`·`hs-issue-2`, trainset T8 `trainset-1.2`)
LEAK_RULE = "prec-leak-2"

_PAREN = re.compile(r"[(（][^()（）]*[)）]")
_ITEM = re.compile(r"[(（]([가-하])[)）]\s*목")
_OPEN = re.compile(r"[(（][^)）]*$")
_DROP = re.compile(r"[\s「」『』‘’“”\"'`〈〉《》<>·ㆍ‧・]")
#: 조 언급 — 「제」 없는 꼴(「형법 195조」)도 읽음(이름 문맥이 정답 법령 이름으로 끝나야 맞으므로 「3조원」 같은 낱말은 걸리지 않음)
_ART = re.compile(r"(?<!\d)제?(\d+)조(?:의(\d+))?")
_JOIN = re.compile(
    r"^(?:제?\d+(?:의\d+)?(?:항|호|목)|[가-하]목|\[[^\]]{0,20}\]|[가-하]\.|\d+\.|[,，、;；/:：.~\-]|및|또는|와|과|내지|각호|전단|후단|본문|단서)+"
)
_SEP = re.compile(r"[,，、;；/:：]")
_SAME = re.compile(r"(?:같은법|동법|같은법률)(시행령|시행규칙)?$")
_SAME_EXACT = re.compile(r"^(?:이법|본법|위법)(시행령|시행규칙)?$")
_SUBORD = re.compile(r"(?:시행령|시행규칙|부칙)$")
_OLD = re.compile(r"^(?:구|신)(?=..)")
_PARTICLE = re.compile(r"(?:이|가|은|는|의|상|에서|에)$")
#: 「같은 법」 문맥 표지 — 이름 문맥 앞의 「~」 와 접미 앞의 이 글자
_SAME_MARK = "\x00"


def compact(s: str) -> str:
    return "".join(VN.nfc(str(s)).split())


def _unparen(s: str) -> str:
    s = _ITEM.sub(r"\1목", s)
    for _ in range(8):
        n = _PAREN.sub(" ", s)
        if n == s:
            break
        s = n
    return s


def _flat(s: str) -> str:
    return _DROP.sub("", _unparen(VN.nfc(str(s))))


def law_core(name: str) -> str:
    """법령 이름 → 대조 꼴: 괄호 안(닫히지 않은 괄호 포함) 지움 · 공백·따옴표·가운뎃점 지움 · 마지막 구분자 뒤 · 앞 열거 표지·이음 뗌 · 「구」「신」 뗌."""
    s = _OPEN.sub("", _flat(name))
    s = _SEP.split(s)[-1]
    s = _JOIN.sub("", s)
    return _OLD.sub("", s)


def mentions(text: str) -> list[tuple[str, str]]:
    """글 안의 조 언급 → [(이름 문맥, 「제N조[의M]」)] — 이름 문맥 = 앞 조 언급 뒤부터 이 조 앞까지(앞 이음·항호·열거 표지 뗌).
    이음만이면 앞 문맥을 이어받고, 「부칙」만이면 앞 문맥 + 「부칙」, 「같은 법」은 앞 조 언급의 이름(시행령·시행규칙·부칙 뗌) + 접미 —
    그 사이에 줄글이 있으면 「~<앞 이름><줄글>\\x00<접미>」(대조 때 이 안에 든 이름으로 봄)."""
    c = _flat(text)
    out: list[tuple[str, str]] = []
    prev = ""
    pos = 0
    for m in _ART.finditer(c):
        seg = _JOIN.sub("", c[pos : m.start()])
        pos = m.end()
        art = f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")
        if not seg:
            ctx = prev
        elif seg == "부칙":
            ctx = prev + "부칙"
        else:
            sm = _SAME.search(seg) or _SAME_EXACT.match(seg)
            if sm:
                base = _SUBORD.sub("", prev.lstrip("~").partition(_SAME_MARK)[0])
                pre = seg[: sm.start()]
                suf = sm.group(1) or ""
                ctx = base + suf if not pre else "~" + base + pre + _SAME_MARK + suf
            else:
                ctx = seg
        out.append((ctx, art))
        prev = ctx
    return out


def ref_leak_keys(text: str) -> list[str]:
    """참조조문 글 → 「<정규화 이름>|<조>」 열쇠(정렬·중복 없음) — 부칙 조는 「<이름>부칙|제N조」, 「같은 법」은 앞 이름으로 풂."""
    out: set[str] = set()
    for ctx, art in mentions(text):
        if ctx.startswith("~"):
            body, _, suf = ctx[1:].partition(_SAME_MARK)
            name = law_core(body) + suf
        else:
            name = law_core(ctx)
        if name:
            out.add(f"{name}|{art}")
    return sorted(out)


def _named(ctx: str, core: str) -> bool:
    if ctx.startswith("~"):
        body, _, suf = ctx[1:].partition(_SAME_MARK)
        if suf and not core.endswith(suf):
            return False
        return (core[: len(core) - len(suf)] if suf else core) in body
    t = law_core(ctx)
    return t.endswith(core) or _PARTICLE.sub("", t).endswith(core)


def normalized_hit(keys: Sequence[str], text: str) -> bool:
    """③ 정규화 대조 — 정답 열쇠 가운데 하나라도 글의 조 언급(같은 조)과 정규화한 이름이 맞음. 정규화한 이름이 두 글자 미만인 열쇠는 보지 않음."""
    ms = mentions(text)
    for k in keys:
        law, _, art = k.partition("|")
        core = law_core(law)
        if len(core) < 2 or not art:
            continue
        if any(a == art and _named(ctx, core) for ctx, a in ms):
            return True
    return False


def prec_answer_in_prompt(keys: Sequence[str], holding: str) -> bool:
    """판시사항(또는 지문·질문)에 정답 조가 듦 — ①②③(모듈 머리말). ② 가 필요한 까닭: 줄글에서 article_keys 는 조 앞 낱말을 통째로 법령 이름에
    붙여(「위와같은기재는민사소송법|제402조의3」) ① 만으로는 노출을 놓침. ③ 이 필요한 까닭: 한쪽에만 괄호 개정 연혁·「구」 접두가 있거나, 「같은 법」·
    따옴표 너머 이름·부칙으로 적힌 노출을 ①② 가 놓침(trainset 판례 T8 건조 실행 — 독립 판정이 남은 지시학습의 10.1% 를 노출로 봄, 사람 결정 D2-0557 ①)."""
    if set(keys) & set(VN.article_keys(holding)):
        return True
    c = compact(holding)
    for k in keys:
        law, _, art = k.partition("|")
        if law and art and re.search(re.escape(law + art) + r"(?!의\d)", c):
            return True
    return normalized_hit(keys, holding)
