# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""골든 대조의 음성 대조 — 제품 어댑터 출력을 사본에서 일부러 망가뜨려 골든·방언 검사가 잡는지 보인다.

제품 코드는 고치지 않는다. 어댑터가 낸 문서 dict 의 사본만 고친다.
"""

from __future__ import annotations

import copy
import json
import re
import unicodedata

import ingest_golden_lib as G
import pytest
from test_ingest_adapters_golden import _render

LAW_KEY = ("010060", "0100602026012300645")
PREC_KEY = ("361504",)


@pytest.fixture(scope="module")
def law_docs(fixture_corpus):
    d = json.loads(
        (fixture_corpus / "lawcorpus/data/raw/010060_283051.json").read_text(encoding="utf-8")
    )
    return _render("law", d)


def _exp(source, key):
    return next(e for e in G.load_expected(source) if G.exp_key(e) == key)


def _all_problems(docs, exp, source="law"):
    p = G.expectation_problems(docs, exp, with_metadata=False)
    for d in docs:
        p += G.generic_problems(d, source=source)
    return p


def _mut(docs, fn):
    out = copy.deepcopy(docs)
    for d in out:
        d["text"] = fn(d["text"])
    return out


def test_baseline_clean(law_docs):
    assert _all_problems(law_docs, _exp("law", LAW_KEY)) == []


MUTATIONS = {
    "목록 평탄화(항·호·목 들여쓰기 제거)": (lambda t: re.sub(r"(?m)^ +- ", "- ", t), "목록 깊이"),
    "NFD 섞기": (lambda t: unicodedata.normalize("NFD", t), "NFC"),
    # 원천 문장을 시험 코드에 옮기지 않으려고(D2-0059 ③) 문장 끝 모양으로 자리를 찾는다
    "개정 꼬리표 되살리기": (
        lambda t: re.sub(r"(다음 각 호와 같다\.)", r"\1 <개정 2007.9.3, 2026.1.23>", t, count=1),
        "<개정 2007.9.3",
    ),
    "줄 하나 유실(목의 이어지는 줄)": (
        lambda t: re.sub(r"(?m)^ +선거관리위원회 소속 5급\(상당\) 이하 공무원 및 파견.*\n", "", t),
        "조각",
    ),
    "#### 헤딩": (lambda t: t + "\n\n#### 비고", "heading_level"),
    "표 셀 안 줄바꿈": (
        lambda t: t.replace("| 5급(상당) 공무원 |", "| 5급(상당)\n공무원 |"),
        "table_row_break",
    ),
    "표를 괘선 코드로 되돌림": (
        lambda t: re.sub(r"(?ms)^\| 직급별.*?100,000원 \|$", "```\n┃직급별│지급액┃\n```", t),
        "GFM 표",
    ),
    "굵게": (lambda t: t.replace("사무총장이 정한다.", "**사무총장**이 정한다."), "emphasis"),
    "링크": (
        lambda t: t.replace(
            "「선거관리위원회법」 제19조의2(특별",
            "[「선거관리위원회법」](https://law.go.kr) 제19조의2(특별",
        ),
        "link",
    ),
    "끝 공백·줄바꿈": (lambda t: t + "\n\n", "앞뒤 공백"),
    "들여쓰기 코드": (
        lambda t: t.replace(
            "\n\n이 규칙은 「선거관리위원회법」", "\n\n        이 규칙은 「선거관리위원회법」"
        ),
        "indented_code",
    ),
    "쪽 표식(HTML 주석)": (lambda t: t + "\n\n<!-- page: 2 -->", "html_comment"),
    "HTML 엔티티 잔재": (
        lambda t: t.replace("「국민투표법 」", "&lt;국민투표법&gt;"),
        "html_entity",
    ),
}


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_mutation_caught(law_docs, name):
    fn, needle = MUTATIONS[name]
    probs = _all_problems(_mut(law_docs, fn), _exp("law", LAW_KEY))
    print(f"[{name}] 잡힘 {len(probs)}건: {probs[:2]}")
    assert any(needle in p for p in probs), f"{name}: 잡히지 않음 — {probs[:5]}"


def test_main_doc_wrongly_excluded_caught(law_docs):
    docs = copy.deepcopy(law_docs)
    for d in docs:
        d["exclude_reason"] = "empty_body"
    probs = G.expectation_problems(docs, _exp("law", LAW_KEY), with_metadata=False)
    assert any("모두 제외됨" in p for p in probs), probs


def test_stub_kept_caught(fixture_corpus):
    """스텁 남기기: 본문 없는 산재 판결이 제외되지 않은 채 나오면 골든이 잡는다."""
    import pyarrow.parquet as pq

    rows = [
        r
        for f in (fixture_corpus / "lawcorpus/hf_joonhok/data").glob("*.parquet")
        for r in pq.read_table(f).to_pylist()
        if r["판례정보일련번호"] == 361504
    ]
    docs = _render("precedent", rows[0])
    for d in docs:
        d["exclude_reason"] = None
    probs = G.expectation_problems(docs, _exp("precedent", PREC_KEY), with_metadata=False)
    assert any("exclude_reason 기대" in p for p in probs), probs


# ── 계약 v2 새 규칙의 음성 대조(되돌림 3회차) ─────────────────────────────────────


def _record_docs(fixture_corpus, source, key):
    import pyarrow.parquet as pq

    if source == "law":
        f = next(
            f
            for f in (fixture_corpus / "lawcorpus/data/raw").glob("*.json")
            if json.loads(f.read_text(encoding="utf-8"))["법령"]["법령키"] == key[1]
        )
        return _render("law", json.loads(f.read_text(encoding="utf-8")))
    if source == "precedent":
        row = next(
            r
            for f in (fixture_corpus / "lawcorpus/hf_joonhok/data").glob("*.parquet")
            for r in pq.read_table(f).to_pylist()
            if str(r["판례정보일련번호"]) == key[0]
        )
        return _render("precedent", row)
    f = next(
        f
        for f in (fixture_corpus / "lawcorpus/admrul/raw").glob("*.json")
        if f.stem.endswith("_" + key[0])
    )
    return _render("admrul", json.loads(f.read_text(encoding="utf-8")))


def _fold_rows(t: str) -> str:
    """GFM 표의 몸통 행들을 한 행으로 접는다(셀 안 줄 잇기 사고의 모양)."""
    lines = t.split("\n")
    out, i = [], 0
    while i < len(lines):
        if lines[i].startswith("| 서울지방노동위원회"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            out.append(
                "| " + " | ".join(" ".join(r[k] for r in rows) for k in range(len(rows[0]))) + " |"
            )
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


V2_MUTATIONS = {
    "괘선 표 13행을 한 행으로 접음": (
        "law",
        ("003161", "0031612026062336423"),
        _fold_rows,
        "GFM 표",
    ),
    "셀 안 줄 잇기 낱말 공백(충남 칸)": (
        "law",
        ("003161", "0031612026062336423"),
        lambda t: t.replace(
            "대전광역시ㆍ충청남도ㆍ세종특별자치시", "대전광역시ㆍ충청남도ㆍ세종특별 자치시"
        ),
        "GFM 표",
    ),
    "장 머리 꼬리표 잔여": (
        "law",
        ("005220", "0052202025123035947"),
        lambda t: t.replace(
            "제2장 체신관서소속 현금출납", "제2장 체신관서소속 현금출납 <개정 2021.1.5>"
        ),
        "<개정 2021.1.5>",
    ),
    "값 없는 【】 표제 헤딩 잔존": (
        "precedent",
        ("104587",),
        lambda t: t.replace("## 전문\n\n", "## 전문\n\n### 신청인\n\n", 1),
        "###신청인",
    ),
    "<img alt> 를 [그림: alt] 로 안 바꿈": (
        "admrul",
        ("2200000101377",),
        lambda t: t.replace(
            "[그림: img145612755]", '<img src="/flDownload.do?flSeq=145612755" alt="img145612755">'
        ),
        "[그림: img145612755]",
    ),
    "fallback 코드 블록 안 빈 줄": (
        "admrul",
        ("6312",),
        lambda t: t.replace("```text\n", "```text\n\n", 1),
        "코드 블록 안 빈 줄",
    ),
    "U+00A0 잔존": (
        "admrul",
        ("6312",),
        lambda t: t.replace("위원회는 위원장을", "위원회는 위원장을"),
        "U+00A0",
    ),
}


@pytest.mark.parametrize("name", list(V2_MUTATIONS))
def test_v2_mutation_caught(fixture_corpus, name):
    source, key, fn, needle = V2_MUTATIONS[name]
    docs = _record_docs(fixture_corpus, source, key)
    exp = next(e for e in G.load_expected(source) if G.exp_key(e) == key)
    base = G.expectation_problems(docs, exp, with_metadata=False) + [
        x for d in docs for x in G.generic_problems(d, source=source)
    ]
    mutated = _mut(docs, fn)
    assert mutated != docs, (
        f"{name}: 변형이 적용되지 않음(대상 글자가 출력에 없음) — 기준 문제 {base[:2]}"
    )
    probs = G.expectation_problems(mutated, exp, with_metadata=False) + [
        x for d in mutated for x in G.generic_problems(d, source=source)
    ]
    new = [p for p in probs if p not in base]
    print(f"[v2/{name}] 잡힘 {new[:2]}")
    assert any(needle in p for p in new), f"{name}: 잡히지 않음 — {new[:5]}"
