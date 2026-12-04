# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(PNR·PN·PFN)
"""mix ndb-1(다섯 평가 몫 근접 지문 차단 — docs/tools/mix.md §54) 시험 재료 — 가짜 지문 목록(eval leakprint 산출 꼴).

**모든 글은 지어낸 것이다** — 어느 기출·벤치의 글도 옮기지 않았다(봉인·개발 기출 글은 읽지 않음 — D2-0691·0692).
목록 줄은 pbench 근접 함수(시험에서만 출처를 직접 import — 도구 코드는 사본을 씀)로 eval leakprint 와 같은 규칙으로 짓는다:
대조 글 = norm-1(줄기) + 정렬한 norm-1(보기) · 짧은 글 규칙에 걸리면 bands = [] · 그 밖은 MinHash 밴드 16. 몫 크기는 계약 상수 그대로(채움 줄).
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
from pmodel_mix.shards import write_sharded

REPO = X.REPO
PB_SRC = REPO / "tools" / "pbench" / "src"
if str(PB_SRC) not in sys.path:
    sys.path.append(str(PB_SRC))  # 뒤에 붙임 — 도구 패키지 자리를 가리지 않게
from pmodel_pbench import final as PFN  # noqa: E402
from pmodel_pbench import near as PNR  # noqa: E402
from pmodel_pbench import norm as PN  # noqa: E402

PARTS = {
    "dev_299": 299,
    "frozen_dev_505": 505,
    "sealed_418": 418,
    "sealed_996": 996,
    "aux_1000": 1000,
}
NEAR_DUP = {
    "exact_max_chars": 20,
    "jaccard_from_chars": 60,
    "jaccard": 0.8,
    "short_min_words": 3,
    "answer_token_vocab": ["O", "X", "예", "아니오"],
}
#: 틀 머리(정규화 전) — 목록 rules.tmpl.affixes 에 해시로만 실림
HEAD = "다음 가상 지문을 읽고 답하시오. "


def rules(*, head: bool = True) -> dict[str, Any]:
    h = PN.norm(HEAD)
    aff = (
        {"fx_exam": {"head": {"chars": len(h), "sha256": PNR.sha(h)}, "tail": None}} if head else {}
    )
    return {
        "tmpl": {"rule": "tmpl-1", "min_share": 0.01, "min_count": 20, "affixes": aff},
        "norm": "norm-1",
        "shingle": {"unit": "char", "n": 5},
        "bands": 16,
        "rows": 4,
        "stage": "s2-length-adaptive",
    }


class _ND:
    short_min_words = NEAR_DUP["short_min_words"]
    answer_token_vocab = NEAR_DUP["answer_token_vocab"]


def ref_of(part: str, i: int) -> str:
    return hashlib.sha256(f"fx:{part}:{i}".encode()).hexdigest()[:12]


def row(part: str, i: int, q: str, opts: Sequence[str] = ()) -> dict[str, Any]:
    """평가 문항 하나의 지문 줄(eval leakprint 의 열린 몫 줄과 같은 규칙 — pbench near.build_node 의 틀 없는 꼴)."""
    stem = PN.norm(q)
    text, n_len, _k = PNR.compose(stem, [PN.norm(o) for o in opts])
    skip = PNR.skip_reason(q, list(opts), _ND)
    bands = [] if skip else list(PNR.bands_of(text) or [])
    assert PNR.exact_key(text) == PFN.compare_key(q, list(opts), exam=bool(opts))
    return {
        "part": part,
        "eval_ref": ref_of(part, i),
        "len_norm": n_len,
        "exact_key": PNR.exact_key(text),
        "bands": bands,
    }


def bands_of(q: str, opts: Sequence[str] = ()) -> list[int]:
    text, _n, _k = PNR.compose(PN.norm(q), [PN.norm(o) for o in opts])
    return list(PNR.bands_of(text) or [])


def norm_len(q: str, opts: Sequence[str] = ()) -> int:
    return PNR.compose(PN.norm(q), [PN.norm(o) for o in opts])[1]


def filler(part: str, i: int) -> dict[str, Any]:
    return row(
        part,
        i,
        f"채움 평가 문항 {part} {i} 의 가상 질문 글은 학습 기록과 겹치지 않는 지어낸 문장이다",
        [f"채움 보기 {i} 가", f"채움 보기 {i} 나", f"채움 보기 {i} 다", f"채움 보기 {i} 라"],
    )


def rows_with(planted: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """몫마다 심은 줄 + 채움 줄로 기대 수를 채운 목록 줄((part, eval_ref) 순)."""
    out: list[dict[str, Any]] = []
    for part, n in PARTS.items():
        got = list(planted.get(part, []))
        k = 0
        while len(got) < n:
            got.append(filler(part, 10_000 + k))
            k += 1
        out += got
    return sorted(out, key=lambda r: (r["part"], r["eval_ref"]))


def write_list(
    d: Path,
    rows: list[dict[str, Any]],
    *,
    rule: str = "leakprint-1b",
    near_dup: Any = NEAR_DUP,
    rules_doc: dict[str, Any] | None = None,
    parts: dict[str, Any] | None = None,
) -> None:
    """list.json + items 샤드를 디렉터리에(manifest 없이 — load_list 단위 시험용)."""
    d.mkdir(parents=True, exist_ok=True)
    by: dict[str, int] = {}
    for r in rows:
        by[str(r.get("part"))] = by.get(str(r.get("part")), 0) + 1
    doc: dict[str, Any] = {
        "rule": rule,
        "rules": rules_doc if rules_doc is not None else rules(),
        "near_dup": near_dup,
        "parts": parts
        if parts is not None
        else {
            p: {
                "suite": f"fx-{p}",
                "source_content_id": "merkle:sha256:" + "0" * 64,
                "items": by.get(p, 0),
                "expected": n,
            }
            for p, n in PARTS.items()
        },
    }
    if near_dup is None:
        doc.pop("near_dup")
    (d / "list.json").write_text(
        json.dumps(doc, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )
    write_sharded(d / "items", rows, 1000)


def commit_list(
    out: Path,
    rows: list[dict[str, Any]],
    *,
    name: str = "eval-leak-fingerprints-fx",
    type_: str = "eval_leak_fingerprints",
    **kw: Any,
) -> Path:
    """eval leakprint 산출 꼴의 시험용 산출물(manifest 포함)."""
    return CF.commit_art(
        out,
        tool="eval",
        name=name,
        type_=type_,
        parents=[],
        write=lambda p: write_list(p, rows, **kw),
        params={"fixture": "tools/mix/tests/ndb_support"},
    )


def render7(q: str, opts: Sequence[str], *, head: str | None = None) -> str:
    """eval render-7 꼴 사용자 턴(지시 + 「질문: …」 + 보기 「A. …」 + 답 꼴 지시) — head 를 주면 지시 줄을 바꿈."""
    from pmodel_mix import ndb  # noqa: PLC0415

    inst = head if head is not None else ndb.NDB_INSTRUCTIONS_V1["eval:genscore.GEN_INST_V1"]
    body = "\n".join([f"질문: {q}"] + [f"{chr(65 + i)}. {o}" for i, o in enumerate(opts)])
    return f"{inst}\n\n{body}" + ndb.NDB_INSTRUCTIONS_V1["eval:genscore.ANS_INST_V1"]


def judge_rows(rows: Iterable[dict[str, Any]]) -> Callable[[str, Sequence[str]], Any]:
    from pmodel_mix import ndb  # noqa: PLC0415

    j = ndb.Judge(list(rows), rules(), NEAR_DUP)
    return j.hit


def pbench_judge(rows: Iterable[dict[str, Any]]) -> Callable[[str, Sequence[str]], bool]:
    """독립 판정 — 봉인 도구 pbench 의 gen.near_human(출처)을 직접 부름(기대값을 사본과 따로 셈)."""
    from pmodel_pbench import gen as PG  # noqa: PLC0415

    idx = PG.NearIdx(list(rows), rules())

    class ND:
        def __init__(self) -> None:
            for k, v in NEAR_DUP.items():
                setattr(self, k, v)

        def missing(self) -> list[str]:
            return []

    nd = ND()

    def hit(q: str, opts: Sequence[str]) -> bool:
        it = {
            "prompt": {"question": q, "options": [{"text": o} for o in opts]},
            "answer": {"text": ""},
        }
        return bool(PG.near_human(it, idx, set(), nd))

    return hit


def record_hit(
    rows: Iterable[dict[str, Any]], mode: str = "turns"
) -> Callable[[dict[str, Any]], bool]:
    """기록 하나가 걸리나 — 꺼내기는 ndb-text-1(단위 시험이 따로 봄), 판정은 pbench 출처."""
    from pmodel_mix import ndb  # noqa: PLC0415

    hit = pbench_judge(rows)
    return lambda r: any(hit(t.question, t.options) for t in ndb.record_texts(r, mode))
