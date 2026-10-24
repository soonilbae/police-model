# SPDX-License-Identifier: Apache-2.0
"""방언 v1 검사기 자체의 시험 — 오라클이 「안 될 때 잡는다」를 먼저 보인다(음성 대조)."""

from __future__ import annotations

import pytest
from pmodel_testing import dialect as D
from pmodel_testing.dialect import check_md_v1, gfm_tables, headings, list_indent, measured, strict

GOOD = """# 연호에 관한 법률

대한민국의 공용(公用) 연호(年號)는 서력기원(西曆紀元)으로 한다.

## 제2조(지급대상)

- ① 특별정려금을 지급하는 선거의 종류는 다음 각 호와 같다.
  - 1. 「공직선거법」 제2조(적용범위)의 규정에 의한 선거
    - 가. 임기만료에 의한 선거
      선거관리위원회 소속 5급(상당) 이하 공무원

### 부칙 <제775호,1961.12.2>

| 직급별 | 지급액 |
| --- | --- |
| 5급(상당) 공무원 | 150,000원 |

```
┌──┐
│**표**│ [링크](x) #### <!-- -->
└──┘
```

본문 <과세표준> 과 <NOTE> 는 원문이다. 3*4 = 12, 제1조_2 도 그대로."""


def kinds(t):
    return sorted({v.kind for v in check_md_v1(t)})


def test_good_document_has_no_violation():
    vs = check_md_v1(GOOD)
    assert vs == [], [str(v) for v in vs]


@pytest.mark.parametrize(
    "bad, kind",
    [
        ("# 제목\n\n#### 넷째 헤딩", "heading_level"),  # (a)
        ("# 제목\n\n```\n열린 채 끝", "unclosed_fence"),  # (b)
        ("# 제목\n\n| a | b |\n| --- | --- |\n| 셀 첫줄\n이어짐 | x |", "table_row_break"),  # (c)
        ("# 제목\n\n| a | b |\n| --- | --- |\n| 1 | 2 | 3 |", "table_row_break"),  # (c)
        ("# 제목\n\n<!-- page: 3 -->", "html_comment"),  # (d)
    ],
)
def test_strict_violations_caught(bad, kind):
    """types.toml dialect.md_v1_syntax (a)~(d) — postcheck 가 거부해야 하는 구조 위반."""
    got = {v.kind for v in strict(check_md_v1(bad))}
    assert kind in got, (bad, got)


@pytest.mark.parametrize(
    "bad, kind",
    [
        ("# 제목\n\n이것은 **굵게** 다", "emphasis"),
        ("# 제목\n\n이것은 *기울임* 이다", "emphasis"),
        ("# 제목\n\n이것은 __굵게__ 다", "emphasis"),
        ("# 제목\n\n[법제처](https://law.go.kr)", "link"),
        ("# 제목\n\n원문 http://www.law.go.kr/flDownload.do?flSeq=1", "link"),
        ("# 제목\n\n![그림](a.gif)", "image"),
        ("# 제목\n\n본문[^1]", "footnote_ref"),
    ],
)
def test_measured_foreign_syntax_caught(bad, kind):
    """거부하지 않고 measure 로 세는 허용 외 문법(dialect_foreign_syntax)."""
    got = {v.kind for v in measured(check_md_v1(bad))}
    assert kind in got, (bad, got)


def test_escaped_structure_is_not_a_violation():
    """ingest.md §4.1: 원천이 구조로 읽힐 모양이면 역슬래시로 무력화 — 그 결과는 위반이 아니다."""
    t = "# 제목\n\n\\#### 원문 샵\n\n<\\!-- 원문 주석 모양\n\n\\|---|---|\n\n\\```"
    assert strict(check_md_v1(t)) == [], [str(v) for v in check_md_v1(t)]


@pytest.mark.parametrize(
    "bad, kind",
    [
        ("# 제목\n\n본문\n===", "setext_heading"),
        ("# 제목\n\n---", "thematic_break"),
        ("# 제목\n\n> 인용", "blockquote"),
        ("# 제목\n\n        대한민국의 공용 연호", "indented_code"),
        ("# 제목\n\n줄 끝 공백 두 칸  \n다음 줄", "hard_break"),
        ('# 제목\n\n화폐단위 <img src="x">환</img>', "html_tag"),
        ("# 제목\n\n삭제 &lt;2016. 12. 13.&gt;", "html_entity"),
        ("# 제목\n\n<![CDATA[본문]]>", "cdata_marker"),
        ("# 제목\n\n`코드`", "inline_code"),
        ("# 제목\n\n| 머리 없는 표 |", "pipe_line"),
        ("# 제목\r\n\r\n본문", "control_char"),
    ],
)
def test_extra_violations_caught(bad, kind):
    assert kind in kinds(bad), (bad, kinds(bad))


def test_code_block_content_is_ignored():
    t = "# 제목\n\n````\n#### a **b** [c](d) <!-- e -->\n```\n````"
    assert check_md_v1(t) == []


def test_structure_helpers():
    assert headings(GOOD)[:2] == ["# 연호에 관한 법률", "## 제2조(지급대상)"]
    assert gfm_tables(GOOD) == [[["직급별", "지급액"], ["5급(상당) 공무원", "150,000원"]]]
    a, b, c = (list_indent(GOOD, s) for s in ("① 특별정려금", "1. 「공직선거법」", "가. 임기만료"))
    assert a is not None and b is not None and c is not None and a < b < c
    assert list_indent(GOOD, "대한민국의 공용") is None


def test_kind_partition_matches_contract():
    """분류가 계약과 같다: foreign 10개(ingest.md §2.6 닫힌 목록), 구조 넷, 겹침 없음."""
    assert {
        "emphasis",
        "link",
        "image",
        "footnote_ref",
        "inline_code",
        "blockquote",
        "html_tag",
        "html_entity",
        "cdata_marker",
        "pipe_line",
    } == D.MEASURED_KINDS
    assert {"heading_level", "unclosed_fence", "table_row_break", "html_comment"} == D.STRICT_KINDS
    assert not (D.STRICT_KINDS & D.MEASURED_KINDS) and not (D.MEASURED_KINDS & D.EXTRA_KINDS)
