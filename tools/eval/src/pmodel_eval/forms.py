# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(FR·ST)
"""문항 꼴 표지 산출 `item_forms` 와 사람 확인 시트 `form_sheet`(docs/tools/eval.md §18.3~§18.5) — 순수 데이터 로직.

- 표지(`item_forms`): 반입 산출 qa_jsonl 의 기록마다 한 줄 `{item_id, source, subset, case_form, basis, signals[], src_type}` — **글 없음**
  (질문·보기·정답이 어떤 칸에도 없음). 줄 순서 = item_id 코드포인트 오름차순, 샤드 = `forms/shard_{idx:06d}.jsonl.zst`.
- 시트(`form_sheet`): 열린 묶음(easy·main) 문항 ∩ 표지 줄에서 층마다 sha256(`<seed>|<item_id>`) 순 앞 k 개 — 글은 묶음 문항에서.
  사람에게 보이는 칸(rows)과 정답 열쇠(key)를 가름. 행은 층이 섞이게 줄 세우고 행의 층 이름에는 표지가 들어가지 않는다.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import formrules as FR
from . import stats as ST
from .runtime import iter_jsonl_zst, shard_files

ROWS_PER_SHARD = 20000
ZSTD_LEVEL = 10
FORM_KEYS = ("item_id", "source", "subset", "case_form", "basis", "signals", "src_type")
HEADER_KEYS = ("rule", "rule_sha256", "task_map", "inputs", "counts", "rows")
SHEET_ROW_KEYS = ("row_id", "stratum", "question", "options", "src_type")
SHEET_KEY_KEYS = (
    "row_id",
    "item_id",
    "source",
    "subset",
    "case_form",
    "basis",
    "layer",
    "signals",
    "src_type",
)
SHEET_HEADER_KEYS = (
    "seed",
    "forms_content_id",
    "pool_content_ids",
    "strata",
    "guide",
    "rows",
    "per_stratum",
    "per_task",
)
JUDGMENT_COLUMNS = ("row_id", "case_judgment", "type_agree", "reviewer", "note")
CASE_VALUES = ("사례", "아님", "모름")
TYPE_VALUES = ("맞음", "아님", "모름")
OPEN_TIERS = ("easy", "main")
NULL_KEY = "null"  # JSON 키로 쓰는 「값 없음」(src_type 이 비었음 — 조용히 묶지 않고 따로 셈)
GUIDE = (
    "줄기나 보기 가운데 하나 이상이 **특정 인물(기호·익명 표지 포함)이 나오는 구체적 사실관계**를 서술하고, "
    "그 사실에 대한 법적 판단(범죄 성립·적법성·처분·결론)을 묻거나 고르게 하면 `사례`. "
    "인물 없는 일반 명제(「~한 경우 ~이다」)·조문 글·학설 비교는 `아님`. "
    "답을 외워서 푸는지 따져서 푸는지는 보지 않음(꼴만 봄). 망설여지면 `모름`."
)
TYPE_GUIDE = "기출 행의 `type_agree` 는 시트에 함께 보이는 원천 유형(PRECEDENT·STATUTE·DOCTRINE·APPLY)이 문항과 맞는지만 — `맞음`·`아님`·`모름`."


# ═══════════════════════════ 반입 기록 읽기 ═══════════════════════════


def qa_files(d: Path) -> tuple[list[Path], list[str]]:
    return shard_files(d, "records")


def qa_record_problem(r: Any) -> str | None:
    """표지에 필요한 칸만 본 가벼운 경계 검사(types qa_jsonl 의 전체 검사는 생산자 몫) — 문제 글 또는 None."""
    if not isinstance(r, dict):
        return "기록이 JSON 객체가 아님"
    for k in ("id", "source"):
        if not isinstance(r.get(k), str) or not r[k]:
            return f"`{k}` 가 비지 않은 문자열이 아님"
    pr, md = r.get("prompt"), r.get("metadata")
    if not isinstance(pr, dict) or not isinstance(md, dict):
        return "prompt·metadata 가 객체가 아님"
    if pr.get("question") is not None and not isinstance(pr["question"], str):
        return "prompt.question 이 문자열도 null 도 아님"
    opts = pr.get("options")
    if not isinstance(opts, list) or not all(
        isinstance(o, dict) and isinstance(o.get("text"), str) for o in opts
    ):
        return "prompt.options 가 {text} 객체 목록이 아님"
    if md.get("subset") is not None and not isinstance(md["subset"], str):
        return "metadata.subset 이 문자열도 null 도 아님"
    src = md.get("src")
    if src is not None and not isinstance(src, dict):
        return "metadata.src 가 객체도 null 도 아님"
    return None


def iter_qa(d: Path) -> Iterator[dict[str, Any]]:
    files, _ = qa_files(d)
    for f in files:
        yield from iter_jsonl_zst(f)


def material(r: Mapping[str, Any]) -> str:
    pr = r["prompt"]
    return FR.material_of(pr.get("question"), [o["text"] for o in pr["options"]])


def mark_record(r: Mapping[str, Any], rules: FR.Rules) -> dict[str, Any]:
    """qa 기록 하나 → 표지 줄(글 없음). 원천·하위 과제가 과제표에 없으면 UnmappedSource."""
    md = r["metadata"]
    type2 = (md.get("src") or {}).get("type2")
    m = rules.mark(r["source"], md.get("subset"), material(r), type2)
    return {
        "item_id": r["id"],
        "source": r["source"],
        "subset": md.get("subset"),
        "case_form": m.case_form,
        "basis": m.basis,
        "signals": list(m.signals),
        "src_type": m.src_type,
    }


def build_rows(
    inputs: Sequence[tuple[str, str, Path]],
    rules: FR.Rules,
    *,
    limit: int | None = None,
    unmapped: dict[tuple[str, str | None], int] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(표지 줄들(id 순), inputs 머리). 입력 하나의 원천은 하나여야 함 — 아니면 ValueError.

    limit 이면 입력 전체를 합쳐 id 순 앞 N 개만 남김(표본 실행). inputs[].records = 줄이 된 기록 수.
    `unmapped` 를 주면 과제표에 없는 (원천, 하위 과제)를 센 뒤 그 기록은 건너뜀(시작 전 전수 조사용) — 안 주면 UnmappedSource 로 멈춤.
    """
    rows: list[dict[str, Any]] = []
    srcs: dict[str, set[str]] = {}
    ids_of: dict[str, list[str]] = {}
    for _role, cid, d in inputs:
        s = srcs.setdefault(cid, set())
        ids = ids_of.setdefault(cid, [])
        for r in iter_qa(d):
            s.add(r["source"])
            try:
                row = mark_record(r, rules)
            except FR.UnmappedSource:
                if unmapped is None:
                    raise
                key = (r["source"], r["metadata"].get("subset"))
                unmapped[key] = unmapped.get(key, 0) + 1
                continue
            rows.append(row)
            ids.append(row["item_id"])
    all_ids = [r["item_id"] for r in rows]
    if len(set(all_ids)) != len(all_ids):
        dup = sorted(i for i, n in Counter(all_ids).items() if n > 1)[:3]
        raise ValueError(f"item_id 가 겹침(입력 사이·입력 안) — 예: {dup}")
    rows.sort(key=lambda r: r["item_id"])
    if limit is not None:
        rows = rows[:limit]
    kept = {r["item_id"] for r in rows}
    docs = []
    for role, cid, _d in inputs:
        sources = sorted(srcs[cid])
        if len(sources) != 1:
            raise ValueError(f"입력 {cid[-12:]} 의 원천이 하나가 아님: {sources}")
        docs.append(
            {
                "role": role,
                "content_id": cid,
                "source": sources[0],
                "records": sum(1 for i in ids_of[cid] if i in kept),
            }
        )
    return rows, docs


def counts_of(rows: Iterable[Mapping[str, Any]], rules: FR.Rules) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for r in rows:
        c = out.setdefault(r["source"], {"case": 0, "other": 0, "unmarked": 0, "src_type": {}})
        c[r["case_form"]] += 1
        if rules.has_src_type(r["source"]) and r["case_form"] in ("case", "other"):
            k = r["src_type"] if r["src_type"] is not None else NULL_KEY
            st = c["src_type"].setdefault(k, {"case": 0, "other": 0})
            st[r["case_form"]] += 1
    return out


def header_doc(
    rows: Sequence[Mapping[str, Any]], docs: list[dict[str, Any]], rules: FR.Rules
) -> dict[str, Any]:
    return {
        "rule": rules.rule,
        "rule_sha256": rules.sha256,
        "task_map": rules.task_map,
        "inputs": docs,
        "counts": counts_of(rows, rules),
        "rows": len(rows),
    }


# ═══════════════════════════ 쓰기·읽기 ═══════════════════════════


def dumps(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def write_jsonl_zst(path: Path, rows: Iterable[Any]) -> int:
    import zstandard  # noqa: PLC0415 — 쓰는 함수 안에서만(train-hf 에 없을 때 오류 이름을 정확히)

    buf = io.StringIO()
    n = 0
    for r in rows:
        buf.write(dumps(r))
        buf.write("\n")
        n += 1
    data = zstandard.ZstdCompressor(
        level=ZSTD_LEVEL, threads=0, write_checksum=True, write_content_size=True
    ).compress(buf.getvalue().encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return n


def write_sharded(dir_: Path, rows: Sequence[Any], per_shard: int = ROWS_PER_SHARD) -> None:
    """`<dir>/shard_{idx:06d}.jsonl.zst` — 줄이 0 이면 샤드 0 개(디렉터리도 만들지 않음)."""
    for i in range(0, len(rows), per_shard):
        write_jsonl_zst(dir_ / f"shard_{i // per_shard:06d}.jsonl.zst", rows[i : i + per_shard])


def write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def read_sharded(d: Path, sub: str) -> tuple[list[dict[str, Any]], list[str]]:
    files, probs = shard_files(d, sub)
    rows: list[dict[str, Any]] = []
    for f in files:
        rows.extend(iter_jsonl_zst(f))
    return rows, probs


def load_forms(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(forms.json, 표지 줄들) — 읽기만, 검사는 하지 않음."""
    header = json.loads((d / "forms.json").read_text(encoding="utf-8"))
    rows, _ = read_sharded(d, "forms")
    return header, rows


# ═══════════════════════════ 시트 ═══════════════════════════


def layer_of(row: Mapping[str, Any]) -> str | None:
    """표지 줄 → 시트 층 이름 또는 None(층 없음 — 과제 전체를 「그 밖」으로 표시했거나 표시 안 함).

    규칙(cf-1) 표지는 (원천, 표지) 두 층, 과제표(tm-1)가 과제 전체를 사례로 표시한 하위 과제는 하위 과제마다 한 층(eval.md §18.4).
    """
    src = row["source"]
    if row["basis"] == "rule":
        return f"{src}:{row['case_form']}"
    if row["basis"] == "task" and row["case_form"] == "case":
        return f"{src}:task:{row['subset']}"
    return None


def requested_size(layer: str, per_case: int, per_other: int, per_task: int) -> int:
    if layer.endswith(":case") and ":task:" not in layer:
        return per_case
    if layer.endswith(":other"):
        return per_other
    return per_task


def stratum_label(layer: str, rows_by_layer_sample: Mapping[str, Any] | None = None) -> str:
    """사람에게 보이는 층 이름 — 표지(case·other)가 새지 않게 원천 이름까지만(과제 전체 층은 하위 과제 이름까지)."""
    parts = layer.split(":task:")
    return f"{parts[0]}/{parts[1]}" if len(parts) == 2 else layer.rsplit(":", 1)[0]


def pool_candidates(
    forms_rows: Sequence[Mapping[str, Any]], pool_items: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, list[str]], dict[str, Any]]:
    """(층 → 후보 문항 id 들, 센 것). 후보 = pool 문항 ∩ 표지 줄(원천이 같음) ∩ 층이 있는 줄.

    층은 pool 후보가 하나라도 있는 원천에 대해서만 만듦(후보 0 인 층도 요청 크기와 함께 보임 — 조용히 채우지 않음)."""
    by_id = {r["item_id"]: r for r in forms_rows}
    cand: dict[str, list[str]] = {}
    seen_sources: set[str] = set()
    n_no_line = n_no_layer = n_src_mismatch = 0
    for iid in sorted(pool_items):
        row = by_id.get(iid)
        if row is None:
            n_no_line += 1
            continue
        if row["source"] != pool_items[iid].get("source"):
            n_src_mismatch += 1
            continue
        lay = layer_of(row)
        if lay is None:
            n_no_layer += 1
            continue
        seen_sources.add(row["source"])
        cand.setdefault(lay, []).append(iid)
    # 후보가 없어도 원천 안에 존재하는 층(규칙 두 층, 과제 전체 사례 하위 과제)은 빈 층으로 보임
    for r in forms_rows:
        if r["source"] in seen_sources:
            lay = layer_of(r)
            if lay is not None:
                cand.setdefault(lay, [])
    return cand, {
        "pool_no_line": n_no_line,
        "pool_no_layer": n_no_layer,
        "pool_source_mismatch": n_src_mismatch,
    }


def draw_sheet(
    forms_rows: Sequence[Mapping[str, Any]],
    pool_items: Mapping[str, Mapping[str, Any]],
    *,
    seed: int,
    per_case: int,
    per_other: int,
    per_task: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """(시트 행들, 열쇠들, strata, 센 것). 결정적 — 같은 입력·시드 → 같은 시트."""
    cand, counted = pool_candidates(forms_rows, pool_items)
    by_id = {r["item_id"]: r for r in forms_rows}
    strata: dict[str, dict[str, int]] = {}
    drawn: list[str] = []
    for lay in sorted(cand):
        k = requested_size(lay, per_case, per_other, per_task)
        ids = cand[lay]
        pick = ST.stratified_pick({lay: ids}, k, seed)[lay] if ids and k > 0 else []
        strata[lay] = {"pool": len(ids), "requested": k, "drawn": len(pick)}
        drawn += pick
    order = sorted(drawn, key=lambda i: (hashlib.sha256(f"{seed}|row|{i}".encode()).hexdigest(), i))
    rows: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []
    for n, iid in enumerate(order, 1):
        it, fr = pool_items[iid], by_id[iid]
        rid = f"r{n:05d}-{hashlib.sha256(iid.encode()).hexdigest()[:6]}"  # 순번 + 문항 지문 — 다른 시트의 양식이 조용히 맞아 들지 않게
        lay = layer_of(fr)
        assert lay is not None
        rows.append(
            {
                "row_id": rid,
                "stratum": stratum_label(lay),
                "question": it["prompt"]["question"],
                "options": [o["text"] for o in it["prompt"]["options"]],
                "src_type": fr["src_type"],
            }
        )
        keys.append(
            {
                "row_id": rid,
                "item_id": iid,
                "source": fr["source"],
                "subset": fr["subset"],
                "case_form": fr["case_form"],
                "basis": fr["basis"],
                "layer": lay,
                "signals": list(fr["signals"]),
                "src_type": fr["src_type"],
            }
        )
    return rows, keys, strata, counted


def judgments_template(keys: Sequence[Mapping[str, Any]]) -> str:
    """사람이 채울 양식(빈 판정 칸) — 줄마다 row_id 와 빈 칸."""
    lines = ["\t".join(JUDGMENT_COLUMNS)]
    lines += [f"{k['row_id']}\t\t\t\t" for k in keys]
    return "\n".join(lines) + "\n"
