# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""산출물 디렉터리 독립 검사기 — types.toml 의 raw_files·text_jsonl 검사 목록을 이름 그대로 구현한다(qa_jsonl 은 qa_oracle).

제품 postcheck 와 같은 이름(`record.id_unique` …)을 쓰되 **코드는 따로** 짰다. 용도:
  1. 제품 산출물을 이 오라클로 다시 재어 제품 postcheck 의 누락을 잡는다.
  2. 음성 대조 — 일부러 깨뜨린 사본을 이 검사기와 제품 postcheck 양쪽에 넣어 둘 다 잡는지 본다.

반환은 `{검사 이름: [문제 문자열]}`. 문제 없는 검사도 키로 넣어(빈 목록) 「검사하지 않음」과 「통과」를 가른다.
"""

from __future__ import annotations

import io
import json
import re
import tomllib
import unicodedata
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from typing import Any

from pmodel_testing import dialect

_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _types(types_toml: Path) -> dict:
    with open(types_toml, "rb") as f:
        return tomllib.load(f)


def read_zst_lines(path: Path) -> Iterator[bytes]:
    try:
        import zstandard
    except ImportError as e:  # 검사를 조용히 건너뛰지 않는다
        raise RuntimeError(
            "zstandard 가 없어 jsonl.zst 샤드를 읽을 수 없다 — 검사 불가(통과 아님)"
        ) from e
    with open(path, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as r:
        yield from io.BufferedReader(r).read().split(b"\n")


def _layout(art: Path, sub: str, probs: list[str], *, allow_empty: bool = False) -> list[Path]:
    """allow_empty = 레코드 0 개면 샤드 0 개(디렉터리 없음 포함)를 허용하는 타입(text_jsonl·qa_jsonl, types.toml 의 그 줄 주석)."""
    d = art / sub
    if not d.is_dir():
        if not allow_empty:
            probs.append(f"{sub}/ 디렉터리가 없다")
        elif (art / "manifest.json").is_file() and f'"{sub}/shard_' in (
            art / "manifest.json"
        ).read_text(encoding="utf-8"):
            probs.append(f"{sub}/ 가 없는데 manifest 에 그 샤드가 적혀 있다")
        return []
    shards, idxs = [], []
    for f in sorted(d.iterdir()):
        m = _SHARD.match(f.name)
        if not m or not f.is_file():
            probs.append(f"{sub}/{f.name}: 샤드 이름 규약(shard_{{idx:06d}}.jsonl.zst) 밖의 항목")
            continue
        shards.append(f)
        idxs.append(int(m.group(1)))
    # manifest 가 있으면 그것이 적은 샤드는 모두 있어야 한다 — 「레코드 0 개 = 샤드 0 개」 허용이 샤드 결손을 가리지 않게
    mf = art / "manifest.json"
    if mf.is_file():
        try:
            listed = {
                f["path"]
                for f in json.loads(mf.read_text(encoding="utf-8")).get("files", [])
                if isinstance(f, dict) and str(f.get("path", "")).startswith(f"{sub}/")
            }
        except (ValueError, OSError):
            listed = set()
        present = {f"{sub}/{f.name}" for f in shards}
        for miss in sorted(listed - present):
            probs.append(f"{miss}: manifest 에 적힌 샤드가 없다")
    if not shards:
        if not allow_empty:
            probs.append(f"{sub}/ 에 샤드가 하나도 없다")
    elif idxs != list(range(len(idxs))):
        probs.append(f"{sub}/ 샤드 번호가 000000 부터 연속이 아니다: {idxs[:10]}")
    return shards


def _records(shards: list[Path], probs: list[str]) -> list[tuple[str, int, Any]]:
    out = []
    for sh in shards:
        lines = list(read_zst_lines(sh))
        if lines and lines[-1] == b"":
            lines.pop()
        for n, raw in enumerate(lines, 1):
            try:
                obj = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                probs.append(f"{sh.name}:{n}: UTF-8 JSON 아님 ({type(e).__name__})")
                continue
            if not isinstance(obj, dict):
                probs.append(f"{sh.name}:{n}: JSON 객체가 아님")
                continue
            out.append((sh.name, n, obj))
    return out


layout_shards = _layout
records_of = _records


def _all_strings(x: Any) -> Iterator[str]:
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _all_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _all_strings(v)


def origin_meta_problems(meta: dict, origin_enum: list[str]) -> list[str]:
    """text_jsonl metadata.origin_if_present(ingest.md §12.1): origin_method 가 있으면 qa_jsonl 의 닫힌 목록 안,
    origin_model 은 llm_permitted ⇒ 비지 않은 str · llm_prohibited ⇒ str 또는 없음 · 그 밖 ⇒ 없음, third_party_document 는 bool."""
    p: list[str] = []
    om, mo = meta.get("origin_method"), meta.get("origin_model")
    if "origin_method" in meta and om not in origin_enum:
        p.append(f"metadata.origin_method={om!r} 닫힌 목록 밖")
    if om == "llm_permitted":
        if not (isinstance(mo, str) and mo.strip()):
            p.append(f"llm_permitted 인데 metadata.origin_model={mo!r}")
    elif om == "llm_prohibited":
        if mo is not None and not (isinstance(mo, str) and mo.strip()):
            p.append(f"llm_prohibited 인데 metadata.origin_model={mo!r}")
    elif mo is not None:
        p.append(f"origin_method={om!r} 인데 metadata.origin_model={mo!r}(적지 않아야)")
    if "third_party_document" in meta and not isinstance(meta["third_party_document"], bool):
        p.append(f"metadata.third_party_document={meta['third_party_document']!r} 가 bool 이 아님")
    return p


def check_text_jsonl(
    art: Path, types_toml: Path, *, with_extra: bool = False, id_fields: list[dict] | None = None
) -> dict[str, list[str]]:
    """id_fields = 생산자가 받은 `[{doc_kind, field, nullable}]`(resolved_config). None 이면 metadata.source_identity 는 해당 없음."""
    spec = _types(types_toml)
    tj = spec["types"]["text_jsonl"]
    dialects = set(spec.get("text_dialects", []))
    enums = tj.get("enums", {})
    r: dict[str, list[str]] = {
        k: []
        for k in (
            "layout.documents_shards",
            "jsonl.parse_utf8",
            "record.required_fields",
            "record.id_unique",
            "record.order_by_id",
            "text.nfc",
            "text.nonempty",
            "metadata.render",
            "metadata.triage_if_present",
            "metadata.doc_role_enum",
            "metadata.source_identity",
            "dialect.md_v1_syntax",
        )
    }
    if with_extra:
        r["dialect.md_v1_extra"] = []
    origin_check = "metadata.origin_if_present" in tj.get(
        "checks", []
    )  # 계약 판 7(ingest.md §12.1) 부터
    if origin_check:
        r["metadata.origin_if_present"] = []
    origin_enum = spec["types"].get("qa_jsonl", {}).get("enums", {}).get("origin_method", [])
    shards = _layout(art, "documents", r["layout.documents_shards"], allow_empty=True)
    recs = _records(shards, r["jsonl.parse_utf8"])
    ids: list[str] = []
    seen: set[str] = set()
    for sh, n, o in recs:
        where = f"{sh}:{n}"
        rid, text, src, meta = o.get("id"), o.get("text"), o.get("source"), o.get("metadata")
        bad = []
        if not (isinstance(rid, str) and rid):
            bad.append("id")
        if not isinstance(text, str):
            bad.append("text")
        if not (isinstance(src, str) and src):
            bad.append("source")
        if not isinstance(meta, dict):
            bad.append("metadata")
        if bad:
            r["record.required_fields"].append(f"{where}: 필드 없음·형 오류 {bad}")
            if not isinstance(meta, dict):
                meta = {}
        if isinstance(rid, str):
            if rid in seen:
                r["record.id_unique"].append(f"{where}: id 중복 {rid!r}")
            seen.add(rid)
            ids.append(rid)
        for s in _all_strings(o):
            if unicodedata.normalize("NFC", s) != s:
                r["text.nfc"].append(f"{where}: NFC 아닌 문자열 {s[:40]!r}")
                break
        if isinstance(text, str) and text == "":
            r["text.nonempty"].append(f"{where}: text 가 빈 문자열")
        rend = meta.get("render")
        if not (
            isinstance(rend, dict)
            and rend.get("dialect") in dialects
            and isinstance(rend.get("renderer"), str)
            and isinstance(rend.get("version"), str)
        ):
            r["metadata.render"].append(f"{where}: metadata.render 형식 위반 {rend!r}")
        tri = meta.get("triage")
        if tri is not None:
            if not isinstance(tri, dict):
                r["metadata.triage_if_present"].append(f"{where}: triage 가 객체가 아님")
            else:
                fl = tri.get("flags")
                if not isinstance(fl, list) or any(
                    f not in enums.get("triage_flags", []) for f in fl
                ):
                    r["metadata.triage_if_present"].append(
                        f"{where}: triage.flags 닫힌 목록 밖 {fl!r}"
                    )
                er = tri.get("exclude_reason")
                if er is not None and er not in enums.get("exclude_reason", []):
                    r["metadata.triage_if_present"].append(
                        f"{where}: exclude_reason 닫힌 목록 밖 {er!r}"
                    )
                dg = tri.get("dup_group")
                if dg is not None and not (isinstance(dg, str) and dg.startswith("sha256:")):
                    r["metadata.triage_if_present"].append(f"{where}: dup_group 형식 {dg!r}")
                for k in ("flags", "exclude_reason", "dup_group"):
                    if k not in tri:
                        r["metadata.triage_if_present"].append(f"{where}: triage.{k} 키 없음")
        if "doc_role" in meta and meta["doc_role"] not in enums.get("doc_role", []):
            # 필드가 없으면 corpus 로 읽으므로 통과, 있으면 닫힌 목록 안의 문자열(null 도 아님)
            r["metadata.doc_role_enum"].append(
                f"{where}: metadata.doc_role {meta['doc_role']!r} 닫힌 목록 밖"
            )
        if origin_check:
            r["metadata.origin_if_present"] += [
                f"{where}: {x}" for x in origin_meta_problems(meta, origin_enum)
            ]
        if id_fields is not None:
            msrc = meta.get("src")
            kind = meta.get("doc_kind")
            need = [f for f in id_fields if f.get("doc_kind") in (kind, "*")]
            if need and not isinstance(msrc, dict):
                r["metadata.source_identity"].append(f"{where}: metadata.src 없음")
            elif need:
                for f in need:
                    k = f["field"]
                    if k not in msrc:
                        r["metadata.source_identity"].append(
                            f"{where}: metadata.src.{k} 없음(doc_kind={kind})"
                        )
                    elif msrc[k] is None and not f.get("nullable", False):
                        r["metadata.source_identity"].append(
                            f"{where}: metadata.src.{k} 가 null(nullable 아님)"
                        )
        if isinstance(rend, dict) and rend.get("dialect") == "md-v1" and isinstance(text, str):
            vs = dialect.check_md_v1(text)
            for v in dialect.strict(vs):
                r["dialect.md_v1_syntax"].append(f"{where} id={rid}: {v}")
            if with_extra:
                for v in dialect.measured(vs) + dialect.extra(vs):
                    r["dialect.md_v1_extra"].append(f"{where} id={rid}: {v}")
    if ids != sorted(ids):
        k = next(i for i in range(1, len(ids)) if ids[i - 1] > ids[i])
        r["record.order_by_id"].append(
            f"문서 순서가 id 코드포인트 오름차순이 아님(첫 어긋남 {ids[k - 1]!r} > {ids[k]!r})"
        )
    return r


_LANG2 = re.compile(r"^[a-z]{2}$")


def raw_origin_optional_problems(origin: dict) -> list[str]:
    """raw_files origin 의 선택 키(types.toml raw_files entry.required_fields — 있을 때만 값, null·빈 글 금지):
    lang = ISO 639-1 두 글자 소문자, record_id = 비지 않은 str(생산자 ingest 계약 판 8 §13.5)."""
    bad = []
    if "lang" in origin and not (isinstance(origin["lang"], str) and _LANG2.match(origin["lang"])):
        bad.append(f"origin.lang={origin['lang']!r}")
    if "record_id" in origin and not (isinstance(origin["record_id"], str) and origin["record_id"]):
        bad.append(f"origin.record_id={origin['record_id']!r}")
    return bad


def check_raw_files(
    art: Path, types_toml: Path, *, corpus_dir: Path | None, source_key: str | None
) -> dict[str, list[str]]:
    spec = _types(types_toml)
    en = spec["types"]["raw_files"].get("enums", {})
    r: dict[str, list[str]] = {
        k: []
        for k in (
            "layout.index_shards",
            "jsonl.parse_utf8",
            "entry.required_fields",
            "entry.id_unique",
            "entry.order_by_id",
            "entry.path_relative_nfc",
            "entry.enums",
            "entry.single_rights_ref",
            "triage.canonical_pairing",
            "triage.route_consistent",
            "entry.files_exist_size_match",
        )
    }
    shards = _layout(art, "index", r["layout.index_shards"])
    recs = _records(shards, r["jsonl.parse_utf8"])
    ids, seen, canon = [], set(), {}
    rights = set()
    for sh, n, o in recs:
        where = f"{sh}:{n}"
        tri = o.get("triage") if isinstance(o.get("triage"), dict) else {}
        bad = [
            k
            for k in ("id", "path", "format", "magic", "source", "rights_ref")
            if not (isinstance(o.get(k), str) and o.get(k))
        ]
        if not (
            isinstance(o.get("size"), int)
            and not isinstance(o.get("size"), bool)
            and o["size"] >= 0
        ):
            bad.append("size")
        if not (isinstance(o.get("sha256"), str) and _HEX64.match(o["sha256"])):
            bad.append("sha256")
        if not isinstance(o.get("origin"), dict):
            bad.append("origin")
        else:
            bad += raw_origin_optional_problems(o["origin"])
        if not isinstance(o.get("attached_to"), list):
            bad.append("attached_to")
        if (
            not isinstance(o.get("triage"), dict)
            or not isinstance(tri.get("flags"), list)
            or not isinstance(tri.get("canonical"), bool)
        ):
            bad.append("triage")
        if bad:
            r["entry.required_fields"].append(f"{where}: {bad}")
        rid = o.get("id")
        if isinstance(rid, str):
            if rid in seen:
                r["entry.id_unique"].append(f"{where}: id 중복 {rid!r}")
            seen.add(rid)
            ids.append(rid)
            canon[rid] = tri.get("canonical")
        p = o.get("path")
        if isinstance(p, str):
            pp = PurePosixPath(p)
            if (
                unicodedata.normalize("NFC", p) != p
                or "\\" in p
                or pp.is_absolute()
                or ".." in pp.parts
            ):
                r["entry.path_relative_nfc"].append(f"{where}: path 규약 위반 {p!r}")
            elif corpus_dir is not None:
                # path 는 항상 NFC(정본), 디스크 이름이 다를 때만 path_on_disk(types.toml entry.files_exist_size_match)
                pod = o.get("path_on_disk")
                if pod is not None:
                    base = p.split("~", 1)[0] if "~" in PurePosixPath(p).name else p
                    if pod == p or unicodedata.normalize("NFC", pod) != unicodedata.normalize(
                        "NFC", base
                    ):
                        r["entry.path_relative_nfc"].append(
                            f"{where}: path_on_disk {pod!r} 가 path 와 같거나 NFC 로 path 가 되지 않음"
                        )
                f = corpus_dir / (pod if pod is not None else p)
                if not f.is_file():
                    r["entry.files_exist_size_match"].append(f"{where}: 파일 없음 {p}")
                elif f.stat().st_size != o.get("size"):
                    r["entry.files_exist_size_match"].append(
                        f"{where}: 크기 {f.stat().st_size} ≠ size {o.get('size')}"
                    )
        for fld, key in (("format", "format"), ("magic", "magic")):
            if o.get(fld) not in en.get(key, []):
                r["entry.enums"].append(f"{where}: {fld}={o.get(fld)!r} 닫힌 목록 밖")
        for fl in tri.get("flags", []) or []:
            if fl not in en.get("triage_flags", []):
                r["entry.enums"].append(f"{where}: triage.flags {fl!r} 닫힌 목록 밖")
        if tri.get("exclude_reason") is not None and tri["exclude_reason"] not in en.get(
            "exclude_reason", []
        ):
            r["entry.enums"].append(
                f"{where}: exclude_reason {tri['exclude_reason']!r} 닫힌 목록 밖"
            )
        if tri.get("route") is not None and tri["route"] not in en.get("route", []):
            r["entry.enums"].append(f"{where}: route {tri['route']!r} 닫힌 목록 밖")
        rtm = tri.get("relevance_tier_meta")
        if rtm is not None and rtm not in en.get("relevance_tier_meta", []):
            r["entry.enums"].append(f"{where}: relevance_tier_meta {rtm!r} 닫힌 목록 밖")
        rights.add(o.get("rights_ref"))
        if tri.get("convert") is True and tri.get("route") not in ("hwp2md", "pdf2md"):
            r["triage.route_consistent"].append(
                f"{where}: convert=true 인데 route={tri.get('route')!r}"
            )
        if tri.get("route") is None and tri.get("convert") is True:
            r["triage.route_consistent"].append(f"{where}: route=null 인데 convert=true")
    for sh, n, o in recs:
        tri = o.get("triage") if isinstance(o.get("triage"), dict) else {}
        if tri.get("canonical") is False:
            co = tri.get("canonical_of")
            if canon.get(co) is not True:
                r["triage.canonical_pairing"].append(
                    f"{sh}:{n}: canonical=false 인데 canonical_of={co!r} 가 canonical=true 행이 아님"
                )
    if len(rights) > 1:
        r["entry.single_rights_ref"].append(f"rights_ref 가 여럿: {sorted(map(str, rights))}")
    if source_key is not None and rights and rights != {source_key}:
        r["entry.single_rights_ref"].append(
            f"rights_ref {sorted(map(str, rights))} ≠ 원천 키 {source_key!r}"
        )
    if ids != sorted(ids):
        r["entry.order_by_id"].append("행 순서가 id 코드포인트 오름차순이 아님")
    if corpus_dir is None:
        r["entry.files_exist_size_match"].append("corpus_dir 를 받지 못해 검사하지 못함(통과 아님)")
    return r


def failures(report: dict[str, list[str]]) -> dict[str, list[str]]:
    return {k: v for k, v in report.items() if v}


def read_documents(art: Path) -> list[dict]:
    probs: list[str] = []
    shards = _layout(art, "documents", probs, allow_empty=True)
    return [o for _, _, o in _records(shards, probs)]


def read_records(art: Path) -> list[dict]:
    probs: list[str] = []
    shards = _layout(art, "records", probs, allow_empty=True)
    return [o for _, _, o in _records(shards, probs)]


def read_index(art: Path) -> list[dict]:
    probs: list[str] = []
    shards = _layout(art, "index", probs)
    return [o for _, _, o in _records(shards, probs)]
