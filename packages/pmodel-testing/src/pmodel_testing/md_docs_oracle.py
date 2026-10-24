# SPDX-License-Identifier: Apache-2.0
"""md_docs 산출물 독립 검사기 — types.toml `[types.md_docs]` 의 checks ∪ requires 를 이름 그대로 구현한다(test-engineer).

두 생산자(hwp2md·pdf2md)가 함께 쓰는 한 벌이다(같은 타입 오라클을 두 벌 두지 않음). 제품 postcheck 와 같은 이름을 쓰되
코드는 따로 짰다 — 정의의 정본은 types.toml 주석(md_docs 줄 주석)이고, 닫힌 목록은 `[types.md_docs.enums]` 에서 읽는다.

반환은 `{검사 이름: [문제 문자열]}`. 문제 없는 검사도 키로 넣어(빈 목록) 「검사하지 않음」과 「통과」를 가른다.
덧붙인 키 `quality.body_chars_rule`(이름 목록 밖 — 공용 정의 「quality.body_chars = 표식·그림 자리 표시·HTML 표 태그를 뺀
공백 아닌 글자 수」를 다시 셈)는 시험이 골라 쓴다.
"""

from __future__ import annotations

import json
import re
import tomllib
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_testing.artifacts import layout_shards, records_of

# 쪽 표식: `<!-- page: N -->` 또는 `<!-- page: N label="…" -->`(label 은 JSON 문자열 꼴) + 줄바꿈 하나
MARKER = re.compile(r'<!-- page: ([0-9]+)(?: label=("(?:[^"\\\n]|\\.)*"))? -->\n')
FIGURE = re.compile(r"<!-- figure: [0-9]+ -->")
TABLE = re.compile(r"<table>.*?</table>", re.S)
TAG = re.compile(r"<[^>]*>")
FAILURE_REASONS = ("conversion_error", "conversion_timeout", "encrypted")
NAMES = (
    "layout.documents_shards",
    "jsonl.parse_utf8",
    "record.required_fields",
    "record.id_unique",
    "record.order_by_id",
    "text.nfc",
    "page.markers_match_map",
    "page.map_offsets_in_range",
    "page.basis_present",
)


def load_spec(types_toml: Path) -> dict[str, Any]:
    with open(types_toml, "rb") as f:
        t = tomllib.load(f)["types"]["md_docs"]
    return {
        "checks": list(t.get("checks", [])),
        "requires": list(t.get("requires", [])),
        "enums": dict(t["enums"]),
    }


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _nestr(v: Any) -> bool:
    return isinstance(v, str) and v != ""


def _strings(x: Any):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def body_chars(md: str) -> int:
    """공용 정의: md 에서 쪽 표식·그림 자리 표시·HTML 표 태그를 뺀 공백 아닌 글자 수."""
    s = MARKER.sub("", md)
    s = FIGURE.sub("", s)
    s = TABLE.sub(lambda m: TAG.sub("", m.group(0)), s)
    return sum(1 for ch in s if not ch.isspace())


def markers(md: str) -> list[tuple[int, int, int, str | None]]:
    """[(시작, 끝, 쪽, label)] — 끝 = 표식 뒤 줄바꿈 다음 자리."""
    out = []
    for m in MARKER.finditer(md):
        label = json.loads(m.group(2)) if m.group(2) else None
        out.append((m.start(), m.end(), int(m.group(1)), label))
    return out


def _shape(o: dict, where: str, en: dict) -> list[str]:  # noqa: C901, PLR0912, PLR0915 — 필드 목록을 한 곳에
    p: list[str] = []
    for k in ("id", "source_id"):
        if not _nestr(o.get(k)):
            p.append(f"{where}: {k} 가 비지 않은 문자열이 아님 ({o.get(k)!r})")
    if not isinstance(o.get("md"), str):
        p.append(f"{where}: md 가 문자열이 아님")
    if o.get("page_basis") not in en["page_basis"]:
        p.append(f"{where}: page_basis={o.get('page_basis')!r} 닫힌 목록 밖")
    pt = o.get("pages_total", "<없음>")
    if not (pt is None or (_is_int(pt) and pt >= 1)):
        p.append(f"{where}: pages_total={pt!r} 는 1 이상 정수 또는 null")
    for k in ("page_map", "pages_excluded"):
        if not isinstance(o.get(k), list):
            p.append(f"{where}: {k} 가 목록이 아님")
    ex = o.get("extractor")
    if not isinstance(ex, dict) or not all(
        _nestr(ex.get(k)) for k in ("tool", "engine", "engine_version")
    ):
        p.append(
            f"{where}: extractor{{tool, engine, engine_version}} 가 비지 않은 문자열이 아님 ({ex!r})"
        )
    q = o.get("quality")
    if not isinstance(q, dict) or not (_is_int(q.get("body_chars")) and q["body_chars"] >= 0):
        p.append(f"{where}: quality.body_chars 가 0 이상 정수가 아님")
    tr = o.get("triage")
    reason = None
    if (
        not isinstance(tr, dict)
        or not isinstance(tr.get("flags"), list)
        or "exclude_reason" not in tr
    ):
        p.append(f"{where}: triage{{flags[], exclude_reason}} 꼴이 아님 ({tr!r})")
    else:
        reason = tr["exclude_reason"]
        bad = [f for f in tr["flags"] if f not in en["triage_flags"]]
        if bad:
            p.append(f"{where}: triage.flags 닫힌 목록 밖 {bad}")
        if reason is not None and reason not in en["exclude_reason"]:
            p.append(f"{where}: triage.exclude_reason={reason!r} 닫힌 목록 밖")
        if reason is not None and reason not in tr["flags"]:
            p.append(f"{where}: exclude_reason={reason!r} 가 flags 에 없음(exclude_reason ⊆ flags)")
    sid = o.get("source_id")
    if isinstance(sid, str):
        if not sid.startswith("raw:"):
            p.append(f"{where}: source_id 가 'raw:' 로 시작하지 않음 ({sid!r})")
        elif o.get("id") != "md:" + sid[4:]:
            p.append(f"{where}: id={o.get('id')!r} ≠ 'md:' + source_id[4:]")
    has_fail = "failure" in o and o["failure"] is not None
    if (reason in FAILURE_REASONS) != has_fail:
        p.append(
            f"{where}: failure 유무가 exclude_reason={reason!r} 와 맞지 않음(failure ⇔ {'·'.join(FAILURE_REASONS)})"
        )
    if has_fail:
        f = o["failure"]
        if (
            not isinstance(f, dict)
            or not _nestr(f.get("code"))
            or not isinstance(f.get("detail"), str)
        ):
            p.append(f"{where}: failure{{code, detail}} 꼴이 아님 ({f!r})")
    if reason in FAILURE_REASONS and (
        o.get("md") != "" or o.get("page_map") or o.get("pages_excluded") or pt is not None
    ):
        p.append(
            f"{where}: exclude_reason={reason} 인데 md·page_map·pages_excluded 가 비지 않았거나 pages_total 이 null 이 아님"
        )
    for i, it in enumerate(o.get("page_map") or []):
        w = f"{where}: page_map[{i}]"
        if not isinstance(it, dict):
            p.append(f"{w} 객체 아님")
            continue
        if not (_is_int(it.get("page")) and it["page"] >= 1):
            p.append(f"{w}.page={it.get('page')!r}")
        if "label" not in it or not (it["label"] is None or isinstance(it["label"], str)):
            p.append(f"{w}.label 은 str 또는 null 이고 있어야 함")
        if not (_is_int(it.get("start_char")) and _is_int(it.get("end_char"))):
            p.append(f"{w}: start_char·end_char 정수 아님")
        if "source_bbox" in it and not _bbox(it["source_bbox"]):
            p.append(f"{w}.source_bbox 꼴이 아님 ({it['source_bbox']!r})")
        if "flags" in it and (
            not isinstance(it["flags"], list) or any(x not in en["page_flags"] for x in it["flags"])
        ):
            p.append(f"{w}.flags={it['flags']!r} 닫힌 목록(page_flags) 밖")
    for i, it in enumerate(o.get("pages_excluded") or []):
        if (
            not isinstance(it, dict)
            or not (_is_int(it.get("page")) and it["page"] >= 1)
            or not _nestr(it.get("reason"))
        ):
            p.append(f"{where}: pages_excluded[{i}] 꼴이 아님 ({it!r})")
    p += _optional(o, where, en)
    return p


def _bbox(b: Any) -> bool:
    return (
        isinstance(b, list)
        and len(b) == 4
        and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in b)
    )


def _optional(o: dict, where: str, en: dict) -> list[str]:  # noqa: C901, PLR0912
    p: list[str] = []
    if "page_parts" in o:
        if not isinstance(o["page_parts"], list):
            p.append(f"{where}: page_parts 가 목록이 아님")
        else:
            for i, it in enumerate(o["page_parts"]):
                ok = (
                    isinstance(it, dict)
                    and (it.get("page") is None or _is_int(it.get("page")))
                    and it.get("role") in en["part_role"]
                    and isinstance(it.get("text"), str)
                    and (
                        "anchor_char" not in it
                        or it["anchor_char"] is None
                        or _is_int(it["anchor_char"])
                    )
                )
                if not ok:
                    p.append(f"{where}: page_parts[{i}] 꼴·role 이 맞지 않음 ({it!r})"[:300])
    shapes = {
        "tables": (
            "n",
            "page",
            "start_char",
            "end_char",
            "rows",
            "cols",
            "cells",
            "merged_cells",
            "nested",
        ),
        "figures": ("n", "page", "start_char", "end_char"),
        "outline": ("level", "kind", "marker", "start_char", "end_char"),
        "blocks": ("page", "start_char", "end_char", "kind"),
    }
    for k, keys in shapes.items():
        if k not in o:
            continue
        if not isinstance(o[k], list):
            p.append(f"{where}: {k} 가 목록이 아님")
            continue
        for i, it in enumerate(o[k]):
            if not isinstance(it, dict) or any(x not in it for x in keys):
                p.append(f"{where}: {k}[{i}] 에 필드가 빠짐({'·'.join(keys)})")
                continue
            if not (_is_int(it["start_char"]) and _is_int(it["end_char"])):
                p.append(f"{where}: {k}[{i}] start_char·end_char 정수 아님")
            if k == "blocks":
                if it["kind"] not in en["block_kind"]:
                    p.append(f"{where}: blocks[{i}].kind={it['kind']!r} 닫힌 목록(block_kind) 밖")
                if (
                    "source_bbox" in it
                    and it["source_bbox"] is not None
                    and not _bbox(it["source_bbox"])
                ):
                    p.append(f"{where}: blocks[{i}].source_bbox 꼴이 아님")
                if "continues_prev" in it and not isinstance(it["continues_prev"], bool):
                    p.append(f"{where}: blocks[{i}].continues_prev 가 bool 이 아님")
    if "line_ends" in o and (
        not isinstance(o["line_ends"], list) or not all(_is_int(x) for x in o["line_ends"])
    ):
        p.append(f"{where}: line_ends 가 정수 목록이 아님")
    return p


def _markers_problems(o: dict, where: str) -> list[str]:  # noqa: C901, PLR0912
    p: list[str] = []
    md = o.get("md") if isinstance(o.get("md"), str) else ""
    pm = [x for x in (o.get("page_map") or []) if isinstance(x, dict)]
    pe = [x for x in (o.get("pages_excluded") or []) if isinstance(x, dict)]
    pt = o.get("pages_total")
    mk = markers(md)
    if o.get("page_basis") == "none":
        if mk or pm or pt is not None:
            p.append(
                f"{where}: page_basis = none 인데 표식 {len(mk)}·page_map {len(pm)}·pages_total {pt!r}"
            )
        return p
    want = 0 if pt is None else pt - len(pe)
    if not (len(mk) == len(pm) == want):
        p.append(
            f"{where}: 표식 {len(mk)} · page_map {len(pm)} · pages_total − len(pages_excluded) = {want} 가 같지 않음"
        )
    pages = [x.get("page") for x in pm]
    if pages != sorted(pages):
        p.append(f"{where}: page_map 쪽이 오름차순이 아님 {pages[:10]}")
    if _is_int(pt):
        exp = [k for k in range(1, pt + 1) if k not in {x.get("page") for x in pe}]
        if pages != exp:
            p.append(
                f"{where}: page_map 쪽 ≠ 1..pages_total − pages_excluded (앞 10: {pages[:10]} / {exp[:10]})"
            )
    for k, (it, m) in enumerate(zip(pm, mk, strict=False)):
        s, e, page, label = m
        if it.get("start_char") != e:
            p.append(
                f"{where}: {k}번째 표식이 page_map.start_char 바로 앞에서 끝나지 않음({e} ≠ {it.get('start_char')})"
            )
        if page != it.get("page") or label != it.get("label"):
            p.append(
                f"{where}: {k}번째 표식(쪽 {page}, label {label!r}) ≠ page_map(쪽 {it.get('page')}, label {it.get('label')!r})"
            )
        nxt = mk[k + 1][0] if k + 1 < len(mk) else len(md)
        if it.get("end_char") != nxt:
            p.append(
                f"{where}: page_map[{k}].end_char={it.get('end_char')} ≠ 다음 표식 시작(또는 len(md))={nxt}"
            )
    if mk and mk[0][0] != 0:
        p.append(
            f"{where}: 첫 표식 앞에 본문이 있음(쪽 범위가 본문을 빈틈없이 덮지 않음, 앞 {mk[0][0]}자)"
        )
    return p


def _range_problems(o: dict, where: str) -> list[str]:
    p: list[str] = []
    md = o.get("md") if isinstance(o.get("md"), str) else ""
    n = len(md)

    def chk(name: str, s: Any, e: Any) -> None:
        if not (_is_int(s) and _is_int(e) and 0 <= s <= e <= n):
            p.append(f"{where}: {name} [{s!r}, {e!r}] 가 0..len(md)={n} 밖이거나 start > end")

    prev_end = 0
    for i, it in enumerate(o.get("page_map") or []):
        if isinstance(it, dict):
            chk(f"page_map[{i}]", it.get("start_char"), it.get("end_char"))
            if _is_int(it.get("start_char")) and it["start_char"] < prev_end:
                p.append(f"{where}: page_map[{i}] 가 앞 쪽과 겹침")
            if _is_int(it.get("end_char")):
                prev_end = it["end_char"]
    for k in ("tables", "figures", "outline", "blocks"):
        for i, it in enumerate(o.get(k) or []):
            if isinstance(it, dict):
                chk(f"{k}[{i}]", it.get("start_char"), it.get("end_char"))
    for i, it in enumerate(o.get("page_parts") or []):
        if isinstance(it, dict) and it.get("anchor_char") is not None:
            chk(f"page_parts[{i}].anchor_char", it["anchor_char"], it["anchor_char"])
    for i, x in enumerate(o.get("line_ends") or []):
        chk(f"line_ends[{i}]", x, x)
    return p


def check_records(objs: list[dict], spec: dict[str, Any]) -> dict[str, list[str]]:
    """레코드 목록(샤드 순서 그대로)에 레코드 단위 검사를 돌린다(배치 검사는 check_md_docs)."""
    en = spec["enums"]
    rep: dict[str, list[str]] = {k: [] for k in NAMES if not k.startswith(("layout.", "jsonl."))}
    rep["quality.body_chars_rule"] = []
    seen: set[str] = set()
    prev = None
    for i, o in enumerate(objs):
        where = f"#{i} {str(o.get('id'))[:80]}"
        rep["record.required_fields"] += _shape(o, where, en)
        oid = o.get("id")
        if oid in seen:
            rep["record.id_unique"].append(f"{where}: id 중복")
        seen.add(oid)
        if isinstance(oid, str) and prev is not None and oid < prev:
            rep["record.order_by_id"].append(f"{where}: id 가 앞 레코드({prev[:80]})보다 작음")
        prev = oid if isinstance(oid, str) else prev
        bad = [s for s in _strings(o) if unicodedata.normalize("NFC", s) != s]
        if bad:
            rep["text.nfc"].append(f"{where}: NFC 가 아닌 문자열 {len(bad)}개 (예 {bad[0][:40]!r})")
        rep["page.markers_match_map"] += _markers_problems(o, where)
        rep["page.map_offsets_in_range"] += _range_problems(o, where)
        if o.get("page_basis") not in en["page_basis"]:
            rep["page.basis_present"].append(f"{where}: page_basis={o.get('page_basis')!r}")
        q = o.get("quality")
        if (
            isinstance(o.get("md"), str)
            and isinstance(q, dict)
            and q.get("body_chars") != body_chars(o["md"])
        ):
            rep["quality.body_chars_rule"].append(
                f"{where}: quality.body_chars={q.get('body_chars')!r} ≠ 다시 센 {body_chars(o['md'])}"
            )
    return rep


def check_md_docs(art: Path, types_toml: Path) -> dict[str, list[str]]:
    spec = load_spec(types_toml)
    declared = set(spec["checks"]) | set(spec["requires"])
    missing = declared - set(NAMES)
    if missing:  # types.toml 에 이름이 늘면 이 오라클도 늘어야 함 — 조용히 통과시키지 않음
        raise RuntimeError(f"md_docs 오라클이 모르는 검사 이름: {sorted(missing)}")
    lay: list[str] = []
    shards = layout_shards(art, "documents", lay, allow_empty=True)
    parse: list[str] = []
    recs = records_of(shards, parse)
    rep = {"layout.documents_shards": lay, "jsonl.parse_utf8": parse}
    rep.update(check_records([r[2] for r in recs], spec))
    return rep


def read_md_docs(art: Path) -> list[dict]:
    probs: list[str] = []
    recs = records_of(layout_shards(art, "documents", probs, allow_empty=True), probs)
    if probs:
        raise RuntimeError("; ".join(probs))
    return [r[2] for r in recs]


def failures(rep: dict[str, list[str]]) -> dict[str, list[str]]:
    return {k: v for k, v in rep.items() if v}
