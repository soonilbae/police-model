# SPDX-License-Identifier: Apache-2.0
"""방언 v1 검사기 — 목록 항목 안의 블록(울타리·표·헤딩) 인식.

types.toml dialect.md_v1_syntax requires 주석: 「울타리·표 줄은 목록 항목 안에 있으면 그 이어 쓰기 들여쓰기
(깊이 d 항목의 2d+2 칸, CommonMark 목록 안 블록)를 뗀 뒤 판정」. docs/tools/ingest.md §4.1 「목록 항목 안의 표」.
예전 검사기는 울타리·구분 줄을 0~3 칸에서만 알아봐서 깊이 1 이상(4칸+)의 블록을 블록으로 보지 못했다 —
그래서 (부정) 그 안의 표 위반을 놓치고 (긍정) 울타리 안 원문(`<!--`·`####`)을 위반으로 셌다.
긍정 fixture 는 시스템 markdown-it(CommonMark)으로 「울타리·표가 그 목록 항목 안에 있음」을 따로 확인했다(보고 참조).
"""

from __future__ import annotations

import pytest
from pmodel_testing.dialect import (
    check_md_v1,
    code_blocks,
    gfm_tables,
    headings,
    outside_code,
    strict,
)

# 깊이 1 항목(이어 쓰기 4칸) 안의 괘선 fallback 코드 블록 — 안에 `<!--`·`####`·강조 모양 원문
POS_FENCE_D1 = """# 시험 규정

## 제3조(기준)

- ① 기준은 다음과 같다.
  - 1. 다음 표에 따른다.

    ```text
    ┌────┬────┐
    │ 구분 │ <!-- 원문 --> │
    #### 원문 샵 **별**
    └────┴────┘
    ```

    위 표의 단위는 원으로 한다.
  - 2. 다음 호"""

# 깊이 2 항목(이어 쓰기 6칸) 안의 GFM 표
POS_TABLE_D2 = """# 시험 규정

- ① 항
  - 1. 호
    - 가. 목

      | 구분 | 금액 |
      | --- | --- |
      | 갑 | 100 |

      목의 이어 쓰기 문단
    - 나. 다음 목"""

# 깊이 0 항목(2칸) — 예전에도 되던 경우의 회귀
POS_FENCE_D0 = "# 제목\n\n- ① 항\n\n  ```text\n  ┌─┐\n  │<!-- -->│\n  └─┘\n  ```\n- ② 다음 항"

# 순서 목록(`1. ` 내용 열 3) 안의 울타리
POS_FENCE_ORDERED = "# 제목\n\n1. 첫째\n\n   ```\n   #### 원문\n   ```\n2. 둘째"


@pytest.mark.parametrize(
    "doc",
    [POS_FENCE_D1, POS_TABLE_D2, POS_FENCE_D0, POS_FENCE_ORDERED],
    ids=["fence_d1", "table_d2", "fence_d0", "fence_ordered"],
)
def test_list_contained_blocks_have_no_violation(doc):
    vs = check_md_v1(doc)
    assert vs == [], [str(v) for v in vs]


def test_structure_helpers_see_list_contained_blocks():
    """골든 대조 보조 함수도 같은 판정: 블록 내용은 이어 쓰기 들여쓰기를 뗀 원문 줄, 울타리 안은 본문·헤딩이 아님."""
    cbs = code_blocks(POS_FENCE_D1)
    assert cbs == ["┌────┬────┐\n│ 구분 │ <!-- 원문 --> │\n#### 원문 샵 **별**\n└────┴────┘"], cbs
    body = outside_code(POS_FENCE_D1)
    assert "┌" not in body and "<!--" not in body and "위 표의 단위" in body
    assert headings(POS_FENCE_D1) == ["# 시험 규정", "## 제3조(기준)"]
    assert gfm_tables(POS_TABLE_D2) == [[["구분", "금액"], ["갑", "100"]]]
    assert code_blocks(POS_FENCE_ORDERED) == ["#### 원문"]


@pytest.mark.parametrize(
    "bad, kind",
    [
        # 목록 안 표의 셀 안 줄바꿈 (c)
        (
            "# 제목\n\n- ① 항\n  - 1. 호\n\n    | a | b |\n    | --- | --- |\n    | 셀 첫줄\n    이어짐 | x |",
            "table_row_break",
        ),
        # 목록 안 표의 열 수 불일치 (c)
        (
            "# 제목\n\n- ① 항\n  - 1. 호\n\n    | a | b |\n    | --- | --- |\n    | 1 | 2 | 3 |",
            "table_row_break",
        ),
        # 목록 안 표의 머리·구분 줄 열 수 불일치 (c)
        (
            "# 제목\n\n- ① 항\n  - 1. 호\n\n    | a | b |\n    | --- |\n    | 1 | 2 |",
            "table_row_break",
        ),
        # 목록 안 울타리가 끝까지 닫히지 않음 (b)
        ("# 제목\n\n- ① 항\n  - 1. 호\n\n    ```text\n    ┌─┐\n    └─┘", "unclosed_fence"),
        # 목록 안 울타리를 컨테이너 열보다 덜 들여쓴 줄로 닫음 → 항목이 닫혀 울타리 짝이 끊김 (b)
        ("# 제목\n\n- ① 항\n  - 1. 호\n\n    ```text\n    ┌─┐\n```\n\n본문", "unclosed_fence"),
        # 목록 안 헤딩 깊이 (a)
        ("# 제목\n\n- ① 항\n  - 1. 호\n\n    #### 넷째", "heading_level"),
        # 목록 안 HTML 주석 (d) — 울타리 밖이면 여전히 잡는다
        ("# 제목\n\n- ① 항\n  - 1. 호\n\n    <!-- page: 3 -->", "html_comment"),
    ],
    ids=[
        "cell_break",
        "row_cols",
        "delim_cols",
        "fence_unclosed",
        "fence_closed_outside",
        "heading_level",
        "html_comment",
    ],
)
def test_list_contained_strict_violations_caught(bad, kind):
    got = {v.kind for v in strict(check_md_v1(bad))}
    assert kind in got, (bad, [str(v) for v in check_md_v1(bad)])


def test_deep_item_after_column0_block_reads_as_indented_code():
    """ingest.md 결정 표: 목록 안 표를 0열로 꺼내면 뒤의 깊은 항목(4칸+ `- `)이 들여쓰기 코드로 읽힌다 — 그것을 잡는다."""
    t = "# 제목\n\n- ① 항\n  - 1. 호\n\n```text\n┌─┐\n```\n\n    - 가. 목"
    kinds = [v.kind for v in check_md_v1(t)]
    assert "indented_code" in kinds, kinds


def test_fence_one_column_off_inside_container_is_not_judged_here():
    """방언 구조 검사는 CommonMark 대로 컨테이너 열 + 0~3 칸 여유를 준다(한 칸 어긋남은 ingest.whitespace_rule 몫 —
    ingest.md 「공백 규칙의 울타리 줄」, 둘은 일부러 다름)."""
    t = "# 제목\n\n- ① 항\n  - 1. 호\n\n     ```\n     ┌─┐\n     ```"
    assert strict(check_md_v1(t)) == [], [str(v) for v in check_md_v1(t)]


def test_table_ends_at_next_block_or_container_close():
    """GFM: 표는 빈 줄·다른 블록의 시작·컨테이너가 닫히는 줄에서 끝난다 — 그것은 셀 안 줄바꿈 (c) 이 아니다.
    (실제 법령 산출 law:0020582026042136267 L259→260 처럼 목록 안 표 바로 뒤에 다음 항목이 붙은 꼴.) 빈 줄 누락은
    ingest 렌더 규약(§4.1 「블록 앞뒤 빈 줄」) 문제라 구조 위반 대신 table_unseparated 로 남긴다(예전 검사기는 이것을
    table_row_break 로 잡았다 — 탐지를 잃지 않음). markdown-it 으로 같은 판정을 확인."""
    nxt_item = "# 제목\n\n- ① 항\n  - 2. 호\n\n    | a | b |\n    | --- | --- |\n    | 1 | 2 |\n  - 3. 다음 호"
    assert [str(v) for v in check_md_v1(nxt_item)] == ["L9 table_unseparated:   - 3. 다음 호"]
    assert gfm_tables(nxt_item) == [[["a", "b"], ["1", "2"]]]
    out = "# 제목\n\n- ① 항\n  - 1. 호\n\n    | a | b |\n    | --- | --- |\n| 1 | 2 |"
    vs = check_md_v1(out)
    assert [(v.line, v.kind) for v in vs] == [(8, "table_unseparated"), (8, "pipe_line")], [
        str(v) for v in vs
    ]
    assert gfm_tables(out) == [[["a", "b"]]]  # 빠진 줄은 표 행이 아님
    heading = "# 제목\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n## 다음"
    assert [v.kind for v in check_md_v1(heading)] == ["table_unseparated"], [
        str(v) for v in check_md_v1(heading)
    ]
    assert check_md_v1(heading.replace("\n## 다음", "\n\n## 다음")) == []  # 빈 줄을 두면 깨끗
