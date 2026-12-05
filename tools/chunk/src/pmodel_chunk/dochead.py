# SPDX-License-Identifier: Apache-2.0
"""문서 머리 `dochead-1`(respgen.md §35.32 ② — chunk `sample` 선택 파라미터 `doc_head`를 준 run 만).

md 렌더 문서(`metadata.render.renderer = prep.md`)의 첫 조각(같은 doc_id 의 start = 0 조각) 글에서:
- 첫 비지 않은 줄이 `^#\\s+(.+)$` 이면 제목 후보 → 끝의 각주 표지(`*` · `숫자)` 반복 — 여는 괄호 바로 뒤의 `숫자)` 는 표지가 아님) 제거 · NFC ·
  길이 6~120 코드포인트 밖이면 제목 없음
- 다음 비지 않은 줄이 2~4음절 한글 이름 꼴(이름 안 공백·`*`·`숫자)` 허용 · `ㆍ`·`·`·`,` 로 여럿)이면 공백·표지를 지운 저자 목록
산출 칸 `metadata.doc_head = {rule, title|null, authors[], basis: first_heading|none}` — 법령·행정규칙·판례(src 칸이 있는 원천)에는 칸을 만들지 않음.

이 모듈의 `review_sample` 은 개발 시점 판독 재료(data-engineer 가 KCI 무작위 문서의 제목 추출을 첫 쪽과 대조)를 내는 함수다 — 파이프라인 입력이 아니다.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

RULE = "dochead-1"
TITLE_LEN = (6, 120)
_H1 = re.compile(r"^#\s+(.+)$")
_TAIL = re.compile(r"(?:\s*(?:\*+|(?<!\()\d+\)))+\s*$")
_MARKS = re.compile(r"\*+|\d+\)")
_NAME_SEP = re.compile(r"[ㆍ·,]")
_NAME = re.compile(r"^[가-힣]{2,4}$")


def is_md(row: Mapping[str, Any]) -> bool:
    r = (row.get("metadata") or {}).get("render")
    return isinstance(r, Mapping) and r.get("renderer") == "prep.md"


def _lines(text: str) -> list[str]:
    return [x.strip() for x in text.split("\n") if x.strip()]


def authors_of(line: str) -> list[str]:
    """저자 줄 → 이름 목록(꼴이 아니면 빈 목록)."""
    t = unicodedata.normalize("NFC", _MARKS.sub("", line))
    parts = [re.sub(r"\s+", "", x) for x in _NAME_SEP.split(t)]
    parts = [x for x in parts if x]
    if not parts or not all(_NAME.match(x) for x in parts):
        return []
    return parts


def classify(text: str) -> tuple[dict[str, Any], str]:
    """첫 조각 글 → (doc_head 칸, 셈 갈래 title | no_heading | out_of_length)."""
    ls = _lines(unicodedata.normalize("NFC", text))
    m = _H1.match(ls[0]) if ls else None
    if m is None:
        return {"rule": RULE, "title": None, "authors": [], "basis": "none"}, "no_heading"
    title = unicodedata.normalize("NFC", _TAIL.sub("", m.group(1)).strip())
    authors = authors_of(ls[1]) if len(ls) > 1 else []
    if not (TITLE_LEN[0] <= len(title) <= TITLE_LEN[1]):
        return {"rule": RULE, "title": None, "authors": authors, "basis": "none"}, "out_of_length"
    return {"rule": RULE, "title": title, "authors": authors, "basis": "first_heading"}, "title"


def first_chunks(rows: Iterable[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """md 렌더 문서마다 첫 조각(start = 0)."""
    out: dict[str, Mapping[str, Any]] = {}
    for r in rows:
        c = (r.get("metadata") or {}).get("chunk") or {}
        if is_md(r) and c.get("start") == 0:
            out.setdefault(str(c.get("doc_id")), r)
    return out


def attach(
    rows: list[dict[str, Any]], firsts: Mapping[str, Mapping[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """표본 조각에 doc_head 를 붙이고 measure chunk.pilot_sample.doc_head(문서 단위 — 같은 문서 조각 여럿은 한 번)를 셈."""
    out: list[dict[str, Any]] = []
    seen: dict[str, tuple[str, str, bool]] = {}
    for r in rows:
        if not is_md(r):
            out.append(r)
            continue
        doc = str(r["metadata"]["chunk"]["doc_id"])
        f = firsts.get(doc)
        if f is None:
            dh, kind = (
                {"rule": RULE, "title": None, "authors": [], "basis": "none"},
                "no_first_chunk",
            )
        else:
            dh, kind = classify(str(f["text"]))
        seen.setdefault(doc, (str(r.get("source")), kind, bool(dh["authors"])))
        row = {k: r[k] for k in r}
        meta = dict(r["metadata"])
        meta["doc_head"] = dh
        row["metadata"] = meta
        out.append(row)

    def count(xs: list[tuple[str, str, bool]]) -> dict[str, int]:
        return {"md_docs": len(xs), "title": sum(1 for _s, k, _a in xs if k == "title"),
                "no_heading": sum(1 for _s, k, _a in xs if k == "no_heading"),
                "out_of_length": sum(1 for _s, k, _a in xs if k == "out_of_length"),
                "no_first_chunk": sum(1 for _s, k, _a in xs if k == "no_first_chunk"),
                "authors": sum(1 for _s, _k, a in xs if a)}  # fmt: skip

    vals = list(seen.values())
    m = count(vals) | {
        "rule": RULE,
        "by_source": {
            s: count([v for v in vals if v[0] == s]) for s in sorted({v[0] for v in vals})
        },
    }
    return out, m


def review_sample(
    rows: Iterable[Mapping[str, Any]], *, n: int = 100, seed: int = 0
) -> list[dict[str, Any]]:
    """판독 재료 — md 문서 전부(제목이 없는 문서 포함 — 「제목 확보 수 / 표본 수」 분모)에서 sha256("dochead-review:<seed>:<doc_id>") 순 앞 n 문서.
    줄마다 {doc_id, title, authors, basis, kind, head_lines(첫 조각의 비지 않은 앞 다섯 줄 — 각 200자)}. 판독자는 확보분(title 있음)에서 첫 쪽 제목과 같은지 본다."""
    firsts = first_chunks(rows)
    order = sorted(
        firsts, key=lambda d: (hashlib.sha256(f"dochead-review:{seed}:{d}".encode()).hexdigest(), d)
    )
    out = []
    for d in order[:n]:
        text = str(firsts[d]["text"])
        dh, kind = classify(text)
        out.append({"doc_id": d, "title": dh["title"], "authors": dh["authors"], "basis": dh["basis"], "kind": kind,
                    "head_lines": [x[:200] for x in _lines(unicodedata.normalize("NFC", text))[:5]]})  # fmt: skip
    return out


def main(argv: list[str]) -> int:
    """개발 명령 — python -m pmodel_chunk.dochead <split 산출 디렉터리> [n] [seed] → 표준 출력에 판독 재료 JSONL + 끝줄 셈."""
    from . import _frame as F  # noqa: PLC0415, N812

    d = Path(argv[0])
    n = int(argv[1]) if len(argv) > 1 else 100
    seed = int(argv[2]) if len(argv) > 2 else 0
    rows = list(F.iter_shards(d / "documents"))
    got = review_sample(rows, n=n, seed=seed)
    for x in got:
        sys.stdout.write(json.dumps(x, ensure_ascii=False) + "\n")
    summary = {"sampled": len(got), "title": sum(1 for x in got if x["title"]),
               "by_kind": {k: sum(1 for x in got if x["kind"] == k) for k in ("title", "no_heading", "out_of_length")}}  # fmt: skip
    sys.stdout.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
