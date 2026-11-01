# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장
"""ingest 계약 판 13(ingest.md §18 평가 자료 어댑터 bench_items) 독립 시험 공통(test-engineer).

합성 문항은 이 시험 파일들이 직접 짓는다(실제 문항 글 없음 — 2026 기출 글을 시험 출력·주석에 싣지 않는다). 파일은 `x/` 아래 평평하게 두고(rel = 파일 이름),
`register --params`(정식 진입, 소켓 차단 subprocess)로 돌린다. 기대값은 §18.3 문안에서 시험이 따로 계산한다.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pyarrow as pa
import pyarrow.parquet as pq
import v9_lib as V

NAN = float("nan")
GLOBS = ["x/*.json", "x/*.jsonl", "x/*.parquet"]
_N = [0]


def sources() -> dict:
    return G.sources_toml()


def params(key: str = "bench_kbl", **over: Any) -> dict:
    """sources.toml 행에서 `register --params` 꾸러미(권리·출처·검토)를 짓고 over 로 덮는다(값 None 이면 키 삭제)."""
    s = copy.deepcopy(sources()[key])
    p: dict[str, Any] = {
        "source": key,
        "adapter": s["adapter"],
        "inputs": list(s["location"]),
        "rights": {a: s.get(a, "deny") for a in G.ACTIONS},
        "qa_extract": "all",
        "id_fields": s.get("id_fields", []),
    }
    for k in (
        "qa_id_fields",
        "origin_method",
        "origin_model",
        "review",
        "origin_parts",
        "third_party_excerpt",
        "register_only_subsets",
        "out_of_scope_subsets",
        "split_index",
    ):
        if k in s:
            p[k] = s[k]
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    return {
        "params": p,
        "source_review": {"source": key, "pending_human_decision": False, "basis": ["가상"]},
    }


# ── 파일 쓰기 ──
def write_json(p: Path, rows: list[dict], *, triple: dict[str, str] | None = None) -> None:
    """triple = {열 이름: 값} 이면 그 열을 파이썬식 삼중 따옴표 글로 쓴다(엄밀한 JSON 아님) — 값은 행의 그 열 값과 같아야 함."""
    p.parent.mkdir(parents=True, exist_ok=True)
    if not triple:
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    parts = []
    for r in rows:
        items = []
        for k, v in r.items():
            if k in triple and v:
                items.append(f'"{k}": """{v}"""')
            else:
                items.append(f'"{k}": {json.dumps(v, ensure_ascii=False)}')
        parts.append("{" + ", ".join(items) + "}")
    p.write_text("[\n" + ",\n".join(parts) + "\n]", encoding="utf-8")


def write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def write_parquet(p: Path, rows: list[dict], *, row_group: int = 2) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), p, row_group_size=row_group)


def corpus_with(files: dict[str, Any]) -> Path:
    """{파일 이름: (형식, 행들[, 옵션])} → 임시 corpus 의 x/ 아래. 형식 json·jsonl·parquet·raw(바이트/글 그대로)."""
    _N[0] += 1
    c = V.fresh_dir(f"v13c{_N[0]}") / "corpus"
    for name, spec in files.items():
        fmt, rows, *opt = spec
        p = c / "x" / name
        if fmt == "json":
            write_json(p, rows, **(opt[0] if opt else {}))
        elif fmt == "jsonl":
            write_jsonl(p, rows)
        elif fmt == "parquet":
            write_parquet(p, rows)
        elif fmt == "raw":
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(rows if isinstance(rows, bytes) else rows.encode("utf-8"))
        else:
            raise KeyError(fmt)
    return c


_CACHE: dict[tuple, V.Run] = {}


def run(
    files: dict[str, Any],
    *,
    key: str = "bench_kbl",
    over: dict | None = None,
    sample: dict | None = None,
    tag: str = "",
    src: Path | None = None,
) -> V.Run:
    """합성 파일로 register 한 번(세션 캐시 — 같은 입력은 한 번만)."""
    over = dict(over or {})
    over.setdefault("inputs", sorted({"x/*." + n.rsplit(".", 1)[1] for n in files}))
    over.setdefault("qa_id_fields", [])
    if sample is not None:
        over["sample"] = sample
    ck = (
        key,
        json.dumps(
            {
                k: [list(map(str, v)) if isinstance(v, tuple) else v for v in (f,)]
                for k, f in files.items()
            },
            default=str,
            sort_keys=True,
        ),
        json.dumps(over, sort_keys=True, default=str),
        tag,
    )
    if ck in _CACHE:
        return _CACHE[ck]
    c = corpus_with(files)
    out = V.fresh_dir(f"v13o_{key}") / "out"
    proc = L._exec(
        key,
        c,
        out,
        params=params(key, **over),
        extra=(),
        src=src or L.src_base(),
        timeout=300,
        name="p.json",
    )
    r = V.Run(key, proc, out, c, V._arts(out, key, sample) if proc.returncode == 0 else {}, [])
    _CACHE[ck] = r
    return r


def ok(r: V.Run, what: str = "") -> V.Run:
    return V.ok(r, what)


def errors(r: V.Run) -> set[str]:
    st = None
    for name in ("status.json", "status.sample.json"):
        p = r.out / "_runs" / "register" / r.key / name
        if p.is_file():
            st = json.loads(p.read_text(encoding="utf-8"))
            break
    return V.error_names(st)


def by_id(r: V.Run) -> dict[str, dict]:
    return {x["id"]: x for x in V.recs(r)}


def oracle_problems(r: V.Run) -> dict[str, list[str]]:
    """pmodel_testing 의 독립 오라클(타입·모양·장부)로 text·qa 산출물을 검사 — 실행의 resolved_config 파라미터를 그대로 씀."""
    from pmodel_testing import artifacts as A
    from pmodel_testing import origin_rules as R
    from pmodel_testing import qa_oracle as Q

    p = V.resolved(next(iter(r.arts.values())))["params"]
    out: dict[str, list[str]] = {}
    if "text" in r.arts:
        rep = A.check_text_jsonl(r.arts["text"], V.TYPES, id_fields=p.get("id_fields") or None)
        out.update({f"text:{k}": v for k, v in rep.items() if v})
    if "qa" in r.arts:
        rep = Q.check_qa_jsonl(
            r.arts["qa"],
            V.TYPES,
            text_art=r.arts.get("text"),
            qa_id_fields=p.get("qa_id_fields"),
            source=r.key,
        )
        out.update({f"qa:{k}": v for k, v in rep.items() if v})
    for k, art in r.arts.items():
        probs = R.ledger_problems(G.measures(art).get("ingest.ledger"))
        if probs:
            out[f"ledger:{k}"] = probs
    return out
