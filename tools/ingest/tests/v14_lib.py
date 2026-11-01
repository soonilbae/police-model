# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장
"""ingest 계약 판 14(ingest.md §19, 묶음 A — json_records·register_files) 독립 시험 공통(test-engineer).

판 13 도우미(v13_lib)를 빌려 쓰되, 원천 행의 **실제 location**(glob) 자리에 합성 파일을 둔다(와일드카드 자리에 들어갈 이름은 시험이 정함).
합성 문서는 모두 지어낸 글이다. 기대값은 §19.2·§19.3·§11.6 문안에서 시험이 따로 계산한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import v9_lib as V
import v13_lib as W

_N = [0]
_CACHE: dict[tuple, V.Run] = {}


def location(key: str) -> list[str]:
    return list(G.sources_toml()[key]["location"])


def fill(glob: str, *stars: str) -> str:
    """glob 의 `*` 를 왼쪽부터 stars 로 채운 상대경로."""
    out = glob
    for s in stars:
        out = out.replace("*", s, 1)
    assert "*" not in out, (glob, stars)
    return out


def write_json(p: Path, obj: Any, *, bom: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8-sig" if bom else "utf-8")


def corpus_at(files: dict[str, Any]) -> Path:
    """{corpus 기준 상대경로: JSON 객체 | ("raw", 바이트)} → 임시 corpus."""
    _N[0] += 1
    c = V.fresh_dir(f"v14c{_N[0]}") / "corpus"
    for rel, spec in files.items():
        p = c / rel
        if isinstance(spec, tuple) and spec[0] == "raw":
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(spec[1] if isinstance(spec[1], bytes) else spec[1].encode("utf-8"))
        else:
            write_json(p, spec)
    return c


def params(key: str, **over: Any) -> dict:
    """원천 행의 실제 location·id_fields·권리로 `register --params` 꾸러미. over 값 None 이면 키 삭제."""
    p = W.params(key, **{"qa_extract": None, **over})  # 문서 어댑터는 qa_extract 를 받지 않는다
    p["params"].setdefault("id_fields", G.sources_toml()[key].get("id_fields", []))
    return p


def run(
    key: str,
    files: dict[str, Any],
    *,
    over: dict | None = None,
    sample: dict | None = None,
    tag: str = "",
    src: Path | None = None,
    approve: bool = False,
) -> V.Run:
    """합성 파일로 register 한 번(세션 캐시). approve=True 면 run_qa 의 자동 승인(부분 표본 → 승인 값)을 거쳐 전체 실행."""
    over = dict(over or {})
    if sample is not None:
        over["sample"] = sample
    ck = (
        key,
        json.dumps(
            {k: (list(v) if isinstance(v, tuple) else v) for k, v in files.items()},
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        ),
        json.dumps(over, sort_keys=True, default=str),
        tag,
        approve,
    )
    if ck in _CACHE:
        return _CACHE[ck]
    c = corpus_at(files)
    out = V.fresh_dir(f"v14o_{key}") / "out"
    pk = params(key, **over)
    if approve:
        proc = L.run_qa(key, c, out, params=pk, src=src or L.src_base())
    else:
        proc = L._exec(
            key, c, out, params=pk, extra=(), src=src or L.src_base(), timeout=300, name="p.json"
        )
    r = V.Run(key, proc, out, c, V._arts(out, key, sample) if proc.returncode == 0 else {}, [])
    _CACHE[ck] = r
    return r


def ok(r: V.Run) -> V.Run:
    return V.ok(r)


def errors(r: V.Run) -> set[str]:
    return W.errors(r)


def render_stats(r: V.Run, kind: str = "text") -> dict:
    p = r.arts[kind] / "logs" / "render_stats.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def docs_by_id(r: V.Run) -> dict[str, dict]:
    return {d["id"]: d for d in V.docs(r)}


# ── 레시피 전체 e2e 용 최소 합성 원천(묶음 A 의 여섯 run) ──
SYNTH_KEYS_DOC = ("aihub_121_corpus", "aihub_pes2o", "aihub_gutenberg", "aihub_books")
SYNTH_KEYS_REG = ("aihub_114", "aihub_rlhf")


def _el(i):
    return {
        "data_id": f"d{i}",
        "data_file": f"f{i}.txt",
        "data_title": "제목",
        "data_type": "t",
        "data_year": 2020,
        "collected_date": "2020-01-01",
        "data_institution": "기관",
        "data_author": "a",
        "data_source": "s",
        "data_ccl": "CC BY",
        "data_count": 3,
        "data_category": "c",
        "contents": f"합성 본문 {i} 입니다.",
    }


def build_synthetic(corpus: Path, key: str) -> list[str]:
    """그 원천의 location 자리에 최소 합성 파일을 둔다 — glob 마다 파일 둘, 파일마다 레코드 둘 이상(승인용 부분 표본이 가능하도록). 만든 상대경로를 돌려준다."""
    loc = location(key)
    made: list[str] = []

    def put(rel: str, obj: Any) -> None:
        write_json(corpus / rel, obj)
        made.append(rel)

    if key == "aihub_121_corpus":
        for gi, g in enumerate(loc):
            for n in (1, 2):
                put(
                    fill(g, f"S{n}", f"AB01-00-0{gi}{n}"),
                    {
                        "dataset_info": {"augmentation_type": "None", "augmentation_id": "0"},
                        "data_info": [_el(gi * 100 + n * 10 + j) for j in (1, 2)],
                    },
                )
    elif key in ("aihub_pes2o", "aihub_gutenberg"):
        for n in (1, 2):
            put(
                fill(loc[0], f"s{n}"),
                [
                    {
                        "text": f"영어 원문 {n}{j}",
                        "nw": 3,
                        "meta": {"id": f"i{n}{j}", "source": "s2"},
                    }
                    for j in (1, 2)
                ],
            )
    elif key == "aihub_books":
        for gi, g in enumerate(loc):
            for n in (1, 2):
                put(
                    fill(g, f"{gi}{n}", "A", str(n)),
                    {
                        "chunk_number": n,
                        "paragraphs": [
                            {
                                "id": f"p{gi}{n}{j}",
                                "info": {"kdc": "800"},
                                "sentences": [{"original_text": f"문장 {gi}{n}{j}"}],
                            }
                            for j in (1, 2)
                        ],
                    },
                )
    elif key == "aihub_114":
        for n in (1, 2):
            put(fill(loc[0], f"r{n}"), [{"a": 1}, {"a": 2}])
    elif key == "aihub_rlhf":
        for g in loc:
            if "*" in g:
                for n in (1, 2):
                    put(fill(g, f"r{n}"), [{"a": 1}, {"a": 2}])
            else:
                put(g, [{"a": 1}, {"a": 2}])
    else:
        raise KeyError(key)
    return made
