# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""판 2 가 새로 받는·내는 타입의 경계 검사 — md_docs(변환 입력)·qa_jsonl(가벼운 경계)·page_digits_jsonl(digits)·clean_marks(cross 산출).

types.toml 의 checks 이름 그대로, 돌려주는 것은 (검사 이름, 문구) 목록. 모든 읽기는 샤드를 흘려 읽는다(판 2: 전량 적재 없음).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import zstandard

from .pages import PAGE_MARKER
from .shards import iter_jsonl_lines
from .typechecks import _SHARD, Bag, Problems, nfc_ok, shard_files, shard_layout

PAGE_BASIS = ("pdf-physical", "rhwp-layout", "xlsx-sheet", "none")
MARK_UNITS = ("doc", "record")
DUP_KINDS = ("exact", "near")
EVAL_KINDS = ("item", "item_answer", "passage")
MARK_FLAGS = ("labeler_instruction", "hygiene_fail", "hygiene_mark", "mask_tag")
HYGIENE_CLASSES = (
    "char",
    "symbol",
    "jamo",
    "markup",
    "space",
    "missing_answer",
    "link_list",
    "unpaired_title",
    "code_damage",
)


def md_docs_problems(d: Path) -> Problems:
    """md_docs 의 입력 경계 — 정제가 읽는 칸(id·source_id·md·page_basis·page_map 의 쪽 범위)이 맞는지."""
    bag = Bag()
    for msg in shard_layout(d, "documents"):
        bag.add("layout.documents_shards", msg)
    prev: str | None = None
    ids: set[str] = set()
    try:
        for sf in shard_files(d, "documents"):
            for ln, raw in enumerate(iter_jsonl_lines(sf), 1):
                where = f"{sf.name}:{ln}"
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{where} {e}")
                    continue
                pm = r.get("page_map") if isinstance(r, dict) else None
                if not (
                    isinstance(r, dict)
                    and isinstance(r.get("id"), str)
                    and str(r["id"]).startswith("md:")
                    and isinstance(r.get("source_id"), str)
                    and str(r["source_id"]).startswith("raw:")
                    and r["id"] == "md:" + r["source_id"][4:]
                    and isinstance(r.get("md"), str)
                    and r.get("page_basis") in PAGE_BASIS
                    and isinstance(pm, list)
                    and isinstance(r.get("triage"), dict)
                    and isinstance(r["triage"].get("flags"), list)
                    and isinstance(r.get("extractor"), dict)
                ):
                    bag.add("record.required_fields", where)
                    continue
                if r["id"] in ids:
                    bag.add("record.id_unique", r["id"])
                ids.add(r["id"])
                if prev is not None and not prev < r["id"]:
                    bag.add("record.order_by_id", f"{prev} ≥ {r['id']}")
                prev = r["id"]
                if not nfc_ok(r["md"]):
                    bag.add("text.nfc", r["id"])
                n_marks = len(PAGE_MARKER.findall(r["md"]))
                if n_marks != len(pm):
                    bag.add(
                        "page.markers_match_map", f"{r['id']}: 표식 {n_marks} ≠ page_map {len(pm)}"
                    )
                last = -1
                for e in pm:
                    if not (
                        isinstance(e, dict)
                        and isinstance(e.get("start_char"), int)
                        and isinstance(e.get("end_char"), int)
                        and last <= e["start_char"] <= e["end_char"] <= len(r["md"])
                    ):
                        bag.add("page.map_offsets_in_range", f"{r['id']}: {e!r}")
                        break
                    last = e["end_char"]
    except (OSError, zstandard.ZstdError, ValueError) as ex:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {ex}")
    return bag.problems()


def qa_light_problems(d: Path) -> Problems:
    """qa_jsonl 의 가벼운 경계 — 정제가 읽는 칸(id·source·metadata)·id 중복·순서. 전체 QA 검사는 생산자(ingest) 몫."""
    bag = Bag()
    for msg in shard_layout(d, "records"):
        bag.add("layout.records_shards", msg)
    prev: str | None = None
    try:
        for sf in shard_files(d, "records"):
            for ln, raw in enumerate(iter_jsonl_lines(sf), 1):
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{sf.name}:{ln} {e}")
                    continue
                if not (
                    isinstance(r, dict)
                    and isinstance(r.get("id"), str)
                    and r["id"]
                    and isinstance(r.get("metadata"), dict)
                ):
                    bag.add("record.required_fields", f"{sf.name}:{ln}")
                    continue
                if prev is not None and not prev < r["id"]:
                    bag.add("record.order_by_id", f"{prev} ≥ {r['id']}")
                prev = r["id"]
    except (OSError, zstandard.ZstdError, ValueError) as ex:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {ex}")
    return bag.problems()


def digits_problems(d: Path, md_cid: str | None) -> Problems:
    """page_digits_jsonl 의 checks ∪ requires(digits.md_matches)."""
    bag = Bag()
    for msg in shard_layout(d, "documents"):
        bag.add("layout.documents_shards", msg)
    prev: str | None = None
    ids: set[str] = set()
    try:
        for sf in shard_files(d, "documents"):
            for ln, raw in enumerate(iter_jsonl_lines(sf), 1):
                where = f"{sf.name}:{ln}"
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{where} {e}")
                    continue
                pgs = r.get("pages") if isinstance(r, dict) else None
                ok = (
                    isinstance(r, dict)
                    and isinstance(r.get("id"), str)
                    and r["id"]
                    and isinstance(r.get("md_content_id"), str)
                    and r["md_content_id"]
                    and isinstance(pgs, list)
                )
                if ok:
                    for p in pgs:
                        rc = p.get("recall") if isinstance(p, dict) else None
                        if not (
                            isinstance(p, dict)
                            and isinstance(p.get("page"), int)
                            and p["page"] >= 1
                            and isinstance(p.get("group"), int)
                            and p["group"] >= 1
                            and isinstance(p.get("layer_digits"), int)
                            and isinstance(p.get("out_digits"), int)
                            and (
                                rc is None
                                or (
                                    isinstance(rc, (int, float))
                                    and not isinstance(rc, bool)
                                    and 0 <= rc <= 1
                                )
                            )
                        ):
                            ok = False
                            break
                if not ok:
                    bag.add("record.required_fields", where)
                    continue
                if r["id"] in ids:
                    bag.add("record.id_unique", r["id"])
                ids.add(r["id"])
                if prev is not None and not prev < r["id"]:
                    bag.add("record.order_by_id", f"{prev} ≥ {r['id']}")
                prev = r["id"]
                if md_cid is not None and r["md_content_id"] != md_cid:
                    bag.add(
                        "digits.md_matches", f"{r['id']}: md_content_id 가 이 run 의 md 와 다름"
                    )
    except (OSError, zstandard.ZstdError, ValueError) as ex:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {ex}")
    return bag.problems()


def marks_problems(d: Path) -> Problems:
    """clean_marks 의 checks(§17.18 4) — `marks.json` + `marks/shard_*`."""
    bag = Bag()
    d = Path(d)
    from .artifacts import content_paths

    idx: list[int] = []
    for rel in content_paths(d):
        parts = rel.split("/")
        if len(parts) == 1 and parts[0] in ("marks.json", "resolved_config.yaml"):
            continue
        if len(parts) == 2 and parts[0] == "marks" and (m := _SHARD.match(parts[1])):
            idx.append(int(m.group(1)))
            continue
        bag.add("layout.marks_shards", f"모르는 파일: {rel}")
    if sorted(idx) != list(range(len(idx))):
        bag.add("layout.marks_shards", f"marks 샤드 번호가 0 부터 빈칸 없이가 아님: {sorted(idx)}")
    head: dict[str, Any] | None = None
    try:
        head = json.loads((d / "marks.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        bag.add("marks.header", f"marks.json 을 읽지 못함: {e}")
    prev: str | None = None
    n = 0
    n_by_unit = {"doc": 0, "record": 0}
    try:
        for sf in shard_files(d, "marks"):
            for ln, raw in enumerate(iter_jsonl_lines(sf), 1):
                where = f"{sf.name}:{ln}"
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{where} {e}")
                    continue
                n += 1
                if not _entry_ok(r):
                    bag.add("entry.required_fields", where)
                    continue
                n_by_unit[r["unit"]] += 1
                key = (r["unit"], r["id"])
                if prev is not None and not prev < r["id"]:
                    bag.add("entry.order_by_id", f"{prev} ≥ {r['id']}")
                prev = r["id"]
                del key
                fl = r["flags"]
                if (
                    any(
                        (r["hygiene"] or {}).get(k)
                        for k in ("missing_answer", "link_list", "unpaired_title", "code_damage")
                    )
                    and "hygiene_fail" not in fl
                ):
                    bag.add("marks.hygiene_on_records", "사용 불가 사유에 hygiene_fail 누락")
                if (r["hygiene"] is not None) and r["unit"] != "record":
                    bag.add("marks.hygiene_on_records", f"{r['id']}: 문서 줄에 hygiene")
                if bool({"hygiene_fail", "hygiene_mark"} & set(fl)) != bool(r["hygiene"]):
                    bag.add(
                        "marks.hygiene_on_records",
                        f"{r['id']}: hygiene_fail ⇔ hygiene 이 비지 않음 이 깨짐",
                    )
    except (OSError, zstandard.ZstdError, ValueError) as ex:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {ex}")
    if head is not None:
        need = ("rules", "inputs", "counts")
        if not all(k in head for k in need):
            bag.add("marks.header", f"marks.json 키 없음: {[k for k in need if k not in head]}")
        else:
            c = head["counts"] if isinstance(head["counts"], Mapping) else {}
            if (
                int(c.get("marked_docs", -1)) != n_by_unit["doc"]
                or int(c.get("marked_records", -1)) != n_by_unit["record"]
            ):
                bag.add(
                    "marks.header",
                    f"counts 의 표시 줄 수 {c.get('marked_docs')}·{c.get('marked_records')} ≠ 실제 {n_by_unit}",
                )
            if not isinstance(head["inputs"], list) or not all(
                isinstance(x, Mapping) and "content_id" in x for x in head["inputs"]
            ):
                bag.add("marks.header", "inputs 꼴이 맞지 않음")
    return bag.problems()


def _entry_ok(r: Any) -> bool:
    if not (
        isinstance(r, dict)
        and isinstance(r.get("id"), str)
        and r["id"]
        and r.get("unit") in MARK_UNITS
        and isinstance(r.get("source"), str)
        and isinstance(r.get("input"), str)
        and all(k in r for k in ("dup", "eval", "flags", "hygiene"))
        and isinstance(r["flags"], list)
        and all(f in MARK_FLAGS for f in r["flags"])
    ):
        return False
    dup = r["dup"]
    if dup is not None and not (
        isinstance(dup, dict)
        and dup.get("kind") in DUP_KINDS
        and isinstance(dup.get("cluster"), str)
        and isinstance(dup.get("rep_id"), str)
        and isinstance(dup.get("of_reserved"), bool)
    ):
        return False
    ev = r["eval"]
    if ev is not None and not (
        isinstance(ev, dict)
        and ev.get("kind") in EVAL_KINDS
        and isinstance(ev.get("spans"), list)
        and isinstance(ev.get("eval_refs"), list)
    ):
        return False
    hy = r["hygiene"]
    return hy is None or (isinstance(hy, dict) and all(k in HYGIENE_CLASSES for k in hy))
