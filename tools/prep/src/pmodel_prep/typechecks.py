# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""타입 경계 검사(types.toml checks ∪ requires) — text_jsonl·clean_text_jsonl(입력 경계·출력 postcheck)·id_registry(입력 경계).

검사 이름은 types.toml 의 이름 그대로이고, 돌려주는 것은 (검사 이름, 문구) 목록이다(빈 목록 = 통과). 문서를 한 번씩 훑는다.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import zstandard

from . import textrules as T
from .artifacts import content_paths
from .shards import iter_jsonl_lines

Problems = list[tuple[str, str]]

#: types.toml 닫힌 목록의 사본(text_jsonl.enums·clean_text_jsonl.enums·id_registry.enums·qa_jsonl enums.origin_method)
DIALECTS = ("md-v1", "raw")
DOC_ROLES = ("corpus", "qa_context")
TRIAGE_FLAGS = (
    "empty_body",
    "body_in_attachment",
    "noncurrent_version",
    "superseded_version",
    "out_of_scope",
)
EXCLUDE_REASONS = ("empty_body", "body_in_attachment")  # 상류 text_jsonl metadata.triage
#: clean_text_jsonl.enums.exclude_reason(types.toml — prep.md §17.18 1)의 사본
LABEL_EXCLUDE = (
    *EXCLUDE_REASONS,
    "annex_form",
    "conversion_error",
    "conversion_timeout",
    "encrypted",
    "ocr_only",
    "near_empty",
    "excluded_from_train",
    "conversion_loss",
    "jamo_unrestored",
    "regrouped",
    "license_not_allowed",
)
RELEVANCE_TIERS = ("A", "B", "C", "X", "U")
QUALITY_BUCKETS = ("low", "mid", "high", "unjudged")
PAGE_ROLES = (
    "body",
    "cover",
    "toc",
    "references",
    "english_abstract",
    "header_footer",
    "form",
    "blank",
)
ORIGIN_METHODS = (
    "human",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "synthetic",
    "machine_noise",
    "unknown",
)
UNIT_KINDS = (
    "doc",
    "item",
    "record",
)  # record = 계약 판 3(pbench.md §16) — 평가 전용 원천의 QA 기록. 판 2 prep 은 세 kind 를 모두 앎(types.toml id_registry.enums 의 사본)
UNIT_REASONS = (
    "time_split",
    "item_sample",
    "group_closure",
    "eval_source",
    "final_reserve",
    "duty_precedent",
    "case_reserve",
    "doc_reserve",
    "eval_use",
    "follows_doc",
)  # 앞 다섯 = 판 3 까지, 뒤 다섯 = pbench 계약 판 4(연구용 보존 목록, pbench.md §17.3)
TRAIN_POLICIES = ("exclude_doc", "exclude_item")
REGISTRY_VERSIONS = ("v0", "v0.1", "v1")
REGISTRY_PURPOSES = ("wiring", "study")
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
_ATTR_NAME = re.compile(r"^pmodel__[a-z0-9][a-z0-9-]*__[a-z0-9_]+$")
_DUP = re.compile(r"^sha256:[0-9a-f]{64}$")
MAX_SAMPLES = 5


def nfc_ok(x: Any) -> bool:
    if isinstance(x, str):
        return unicodedata.is_normalized("NFC", x)
    if isinstance(x, Mapping):
        return all(nfc_ok(k) and nfc_ok(v) for k, v in x.items())
    if isinstance(x, list):
        return all(nfc_ok(v) for v in x)
    return True


def shard_layout(
    d: Path,
    sub: str,
    *,
    extra_ok: tuple[str, ...] = ("resolved_config.yaml",),
    allow_sidecars: bool = False,
) -> list[str]:
    """`<sub>/shard_{idx:06d}.jsonl.zst` 만(+ 허용 파일), idx 가 000000 부터 빈칸 없이. 문제 문구 목록."""
    probs: list[str] = []
    idx: list[int] = []
    for rel in content_paths(d):
        parts = rel.split("/")
        if len(parts) == 1 and parts[0] in extra_ok:
            continue
        if len(parts) == 2 and parts[0] == sub and (m := _SHARD.match(parts[1])):
            idx.append(int(m.group(1)))
            continue
        if (
            allow_sidecars
            and len(parts) == 3
            and parts[0] == "attributes"
            and _SHARD.match(parts[2])
        ):
            continue
        probs.append(f"모르는 파일: {rel}")
    if sorted(idx) != list(range(len(idx))):
        probs.append(f"{sub} 샤드 번호가 0 부터 빈칸 없이가 아님: {sorted(idx)}")
    return probs


def shard_files(d: Path, sub: str) -> list[Path]:
    return sorted((Path(d) / sub).glob("shard_*.jsonl.zst"))


def iter_lines(files: list[Path]) -> Iterator[tuple[str, int, bytes]]:
    """(샤드 이름, 줄 번호, 줄 바이트) — 샤드를 통째로 읽지 않고 흘려 읽음(판 2: 전량 적재 없음). zstd 를 풀지 못하면 zstandard.ZstdError."""
    for f in files:
        for i, raw in enumerate(iter_jsonl_lines(f), 1):
            yield f.name, i, raw


class Bag:
    """검사 이름별 실패 수·표본 문구."""

    def __init__(self) -> None:
        self.n: Counter[str] = Counter()
        self.samples: dict[str, list[str]] = {}

    def add(self, name: str, msg: str) -> None:
        self.n[name] += 1
        s = self.samples.setdefault(name, [])
        if len(s) < MAX_SAMPLES:
            s.append(msg)

    def problems(self) -> Problems:
        return [(k, f"{self.n[k]}건 — " + " / ".join(self.samples[k])) for k in sorted(self.n)]


def _render_ok(r: Any) -> bool:
    return (
        isinstance(r, Mapping)
        and r.get("dialect") in DIALECTS
        and isinstance(r.get("renderer"), str)
        and isinstance(r.get("version"), str)
    )


def _triage_ok(t: Any) -> bool:
    if t is None:
        return True
    return (
        isinstance(t, Mapping)
        and isinstance(t.get("flags"), list)
        and all(f in TRIAGE_FLAGS for f in t["flags"])
        and t.get("exclude_reason") in (None, *EXCLUDE_REASONS)
        and (t.get("dup_group") is None or bool(_DUP.match(str(t.get("dup_group")))))
    )


def _origin_ok(meta: Mapping[str, Any]) -> bool:
    om = meta.get("origin_method")
    mo = meta.get("origin_model", None)
    has_mo = "origin_model" in meta
    if "third_party_document" in meta and not isinstance(meta["third_party_document"], bool):
        return False
    if om is None:
        return not has_mo
    if om not in ORIGIN_METHODS:
        return False
    if om == "llm_permitted":
        return isinstance(mo, str) and bool(mo)
    if om == "llm_prohibited":
        return (not has_mo) or (isinstance(mo, str) and bool(mo))
    return not has_mo


def _identity_problem(meta: Mapping[str, Any], id_fields: list[Mapping[str, Any]]) -> str | None:
    src = meta.get("src") if isinstance(meta.get("src"), Mapping) else {}
    for f in id_fields:
        if f.get("doc_kind") != meta.get("doc_kind"):
            continue
        if f.get("field") not in src:
            return f"metadata.src 에 {f.get('field')} 없음"
        if not f.get("nullable") and src.get(f.get("field")) is None:
            return f"metadata.src.{f.get('field')} 가 null"
    return None


def text_family_problems(
    d: Path,
    *,
    clean: bool,
    id_fields: list[Mapping[str, Any]] | None,
    clean_params: Mapping[str, Any] | None = None,
    measures: Mapping[str, Any] | None = None,
) -> Problems:
    """text_jsonl(clean=False) 또는 clean_text_jsonl(clean=True)의 checks ∪ requires 전수 — 샤드를 흘려 읽음(판 2: 전량 적재 없음).

    clean_params = 생산자 resolved_config 의 params(pii_mask·pii_keep — pii.masking_applied 의 자),
    measures = 생산자 measures(table.box_normalized 의 「남은 블록 수 = 남긴 수」)."""
    bag = Bag()
    for msg in shard_layout(d, "documents", allow_sidecars=clean):
        bag.add("layout.documents_shards", msg)
    prev_id: str | None = None
    ids: set[str] = set()
    remaining_boxes = 0
    cats = list((clean_params or {}).get("pii_mask") or [])
    keep = list((clean_params or {}).get("pii_keep") or [])
    sidecars = (
        sorted({p.parent.name for p in (Path(d) / "attributes").glob("*/shard_*.jsonl.zst")})
        if clean
        else []
    )
    for name in sidecars:
        if not _ATTR_NAME.match(name):
            bag.add("attributes.name_pattern", name)
    try:
        for sf in shard_files(d, "documents"):
            shard_ids: list[str] = []
            protect = _protected_spans(d, sf.name) if (clean and cats) else {}
            for ln, raw in enumerate(iter_jsonl_lines(sf), 1):
                where = f"{sf.name}:{ln}"
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{where} {e}")
                    continue
                if not (
                    isinstance(r, dict)
                    and isinstance(r.get("id"), str)
                    and r["id"]
                    and isinstance(r.get("text"), str)
                    and isinstance(r.get("source"), str)
                    and r["source"]
                    and isinstance(r.get("metadata"), dict)
                ):
                    bag.add("record.required_fields", where)
                    continue
                shard_ids.append(r["id"])
                remaining_boxes += _doc_problems(
                    bag,
                    r,
                    clean=clean,
                    id_fields=id_fields,
                    cats=cats,
                    keep=keep,
                    ids=ids,
                    prev=prev_id,
                    protect=protect.get(r["id"]),
                )
                prev_id = r["id"]
            for name in sidecars:
                sp = Path(d) / "attributes" / name / sf.name
                if not sp.is_file():
                    bag.add("attributes.sidecar_alignment", f"{name}: 샤드 {sf.name} 가 없음")
                    continue
                sc = [json.loads(x)["id"] for x in iter_jsonl_lines(sp)]
                if sc != shard_ids:
                    bag.add(
                        "attributes.sidecar_alignment", f"{name}/{sf.name}: 줄별 id 가 문서와 다름"
                    )
    except (OSError, zstandard.ZstdError, ValueError) as e:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {e}")
    if clean:
        m = measures or {}
        kept = (m.get("prep.tables_by_outcome_tables") or {}).get("box_kept")
        if kept is None:
            kk = (m.get("prep.box_tables") or {}).get("kept")
            kept = sum(int(v) for v in kk.values()) if isinstance(kk, Mapping) else None
        if kept is None:
            bag.add(
                "table.box_normalized",
                "생산자 measure(prep.tables_by_outcome_tables.box_kept)가 없음",
            )
        elif remaining_boxes != int(kept):
            bag.add("table.box_normalized", f"남은 괘선 블록 {remaining_boxes} ≠ 남긴 수 {kept}")
    return bag.problems()


def _protected_spans(d: Path, shard: str) -> dict[str, list[list[int]]]:
    """가상 값으로 바꾼 자리(속성 surrogate·court_masked)의 구간 — 문서 id → 구간. PII 탐지 재실행에서 뺌."""
    out: dict[str, list[list[int]]] = {}
    for nm in ("pmodel__prep__surrogate", "pmodel__prep__court_masked"):
        sp = Path(d) / "attributes" / nm / shard
        if not sp.is_file():
            continue
        for raw in iter_jsonl_lines(sp):
            r = json.loads(raw.decode("utf-8"))
            for v in (r.get("attributes") or {}).get(nm) or []:
                out.setdefault(r["id"], []).append(v)
    return out


def _doc_problems(
    bag: Bag,
    r: dict[str, Any],
    *,
    clean: bool,
    id_fields: list[Mapping[str, Any]] | None,
    cats: list[str],
    keep: list[str],
    ids: set[str],
    prev: str | None,
    protect: list[list[int]] | None = None,
) -> int:
    """문서 한 줄의 검사 — 남은 괘선 블록 수를 돌려줌."""
    rid, text, meta = r["id"], r["text"], r["metadata"]
    if rid in ids:
        bag.add("record.id_unique", rid)
    ids.add(rid)
    if prev is not None and not prev < rid:
        bag.add("record.order_by_id", f"{prev} ≥ {rid}")
    if not nfc_ok(r):
        bag.add("text.nfc", rid)
    if not text:
        bag.add("text.nonempty", rid)
    if not _render_ok(meta.get("render")):
        bag.add("metadata.render", rid)
    if not _triage_ok(meta.get("triage")):
        bag.add("metadata.triage_if_present", rid)
    if "doc_role" in meta and meta["doc_role"] not in DOC_ROLES:
        bag.add("metadata.doc_role_enum", rid)
    if not _origin_ok(meta):
        bag.add("metadata.origin_if_present", rid)
    if id_fields and (why := _identity_problem(meta, id_fields)):
        bag.add("metadata.source_identity", f"{rid}: {why}")
    if (meta.get("render") or {}).get("dialect") == "md-v1" and (dp := T.dialect_problems(text)):
        bag.add("dialect.md_v1_syntax", f"{rid}: {dp[0]}")
    if not clean:
        return 0
    labels, spans, attrs = r.get("labels"), r.get("page_spans"), r.get("attributes")
    if not isinstance(attrs, dict):
        bag.add("attributes.span_in_range", f"{rid}: attributes 가 객체가 아님")
        attrs = {}
    for name, vals in attrs.items():
        if not _ATTR_NAME.match(str(name)):
            bag.add("attributes.name_pattern", f"{rid}: {name}")
        for v in vals if isinstance(vals, list) else [None]:
            if not (
                isinstance(v, list)
                and len(v) == 3
                and isinstance(v[0], int)
                and isinstance(v[1], int)
                and 0 <= v[0] <= v[1] <= len(text)
            ):
                bag.add("attributes.span_in_range", f"{rid}: {name} {v!r}")
    if not isinstance(labels, dict):
        bag.add("labels.enums", f"{rid}: labels 없음")
        bag.add("labels.relevance_tier", f"{rid}: labels 없음")
        bag.add("pii.masking_applied", f"{rid}: labels 없음")
        labels = {}
    else:
        if (
            labels.get("quality_bucket") not in QUALITY_BUCKETS
            or labels.get("relevance_tier") not in RELEVANCE_TIERS
            or labels.get("exclude_reason") not in (None, *LABEL_EXCLUDE)
        ):
            bag.add("labels.enums", rid)
        if labels.get("relevance_tier") not in RELEVANCE_TIERS:
            bag.add("labels.relevance_tier", rid)
    if not isinstance(spans, list):
        bag.add("page_spans.present", rid)
        spans = []
    last_page = None
    last_end = 0
    for sp in spans:
        ok = (
            isinstance(sp, dict)
            and isinstance(sp.get("start"), int)
            and isinstance(sp.get("end"), int)
            and last_end <= sp["start"] <= sp["end"] <= len(text)
            and (last_page is None or (isinstance(sp.get("page"), int) and sp["page"] >= last_page))
        )
        if not ok:
            bag.add("page_spans.in_range", f"{rid}: {sp!r}")
        elif sp.get("page_role") not in PAGE_ROLES:
            bag.add("labels.enums", f"{rid}: page_role {sp.get('page_role')!r}")
        if isinstance(sp, dict):
            last_page = sp.get("page")
            if isinstance(sp.get("end"), int):
                last_end = sp["end"]
    pii = labels.get("pii")
    if labels:
        if not (
            isinstance(pii, dict)
            and pii.get("rules") == T.PII_RULES
            and isinstance(pii.get("masked"), dict)
        ):
            bag.add(
                "pii.masking_applied",
                f"{rid}: labels.pii 가 {{rules: {T.PII_RULES}, masked}} 꼴이 아님",
            )
        else:
            masked = pii["masked"]
            if not set(masked) <= set(cats):
                bag.add(
                    "pii.masking_applied",
                    f"{rid}: masked 키 {sorted(set(masked) - set(cats))} 가 마스킹 범주 밖",
                )
            found = T.marker_counts(text)
            want = {k: v for k, v in masked.items() if v}
            if found != want:
                bag.add("pii.masking_applied", f"{rid}: 본문 표지 {found} ≠ masked {want}")
            if res := T.residual(text, cats, keep, [tuple(x[:2]) for x in protect or []]):
                bag.add("pii.masking_applied", f"{rid}: 다시 탐지하면 {res}")
    return len(T.box_blocks(text))


def registry_problems(d: Path) -> tuple[Problems, dict[str, Any] | None, list[dict[str, Any]]]:
    """id_registry 의 checks 전수 → (문제, registry.json, 단위 목록).

    group.closed 의 「생산자가 입력에서 다시 이은 성분과 같음」은 묶음 규칙(pbench.md §3.3)을 다시 짓는 일이라 소비자는
    꼴만 본다(group_id 가 `group:` 으로 시작하고 비지 않음, 같은 group_id 단위의 kind·train_policy 가 서로 어긋나지 않음)."""
    bag = Bag()
    for msg in shard_layout(d, "units", extra_ok=("resolved_config.yaml", "registry.json")):
        bag.add("layout.unit_shards", msg)
    head: dict[str, Any] | None = None
    try:
        head = json.loads((Path(d) / "registry.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        bag.add("registry.header", f"registry.json 을 읽지 못함: {e}")
    units: list[dict[str, Any]] = []
    try:
        lines = list(
            iter_lines(shard_files(d, "units"))
        )  # 보존 목록 단위(크기는 목록에 비례 — 작음)
    except (OSError, zstandard.ZstdError, ValueError) as e:
        bag.add("jsonl.parse_utf8", str(e))
        lines = []
    keys = ("unit_id", "kind", "source", "doc_id", "item_key", "group_id", "reason", "train_policy")
    prev = None
    seen: set[str] = set()
    for shard, ln, raw in lines:
        try:
            u = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            bag.add("jsonl.parse_utf8", f"{shard}:{ln} {e}")
            continue
        if not (isinstance(u, dict) and all(k in u for k in keys)) or (
            u.get("kind") in ("doc", "record")
        ) != (u.get("item_key") is None):
            bag.add("unit.required_fields", f"{shard}:{ln}")
            continue
        units.append(u)
        uid = u["unit_id"]
        if uid in seen:
            bag.add("unit.id_unique", uid)
        seen.add(uid)
        if prev is not None and not prev < uid:
            bag.add("unit.order_by_id", f"{prev} ≥ {uid}")
        prev = uid
        if (
            u["kind"] not in UNIT_KINDS
            or u["reason"] not in UNIT_REASONS
            or u["train_policy"] not in TRAIN_POLICIES
            or (u["kind"] == "item" and u["train_policy"] == "exclude_doc")
        ):
            bag.add("unit.enums", uid)
        want = (
            f"{u['kind']}:{u['doc_id']}"
            if u["kind"] in ("doc", "record")
            else f"item:{u['doc_id']}#{u['item_key']}"
        )
        if uid != want:
            bag.add("unit.required_fields", f"unit_id {uid} ≠ 파생 {want}")
        if not (
            isinstance(u["group_id"], str)
            and u["group_id"].startswith("group:")
            and len(u["group_id"]) > 6
        ):
            bag.add("group.closed", f"{uid}: group_id {u['group_id']!r}")
    if head is not None:
        need = (
            "version",
            "purpose",
            "rules_version",
            "seed",
            "regroup_keys",
            "sources",
            "inputs",
            "counts",
        )
        if not all(k in head for k in need):
            bag.add("registry.header", f"키 없음: {[k for k in need if k not in head]}")
        else:
            if head["version"] not in REGISTRY_VERSIONS or head["purpose"] not in REGISTRY_PURPOSES:
                bag.add(
                    "registry.header", f"version·purpose {head['version']!r}·{head['purpose']!r}"
                )
            counts = head["counts"] if isinstance(head["counts"], Mapping) else {}
            if sum(int(v) for v in counts.values()) != len(units):
                bag.add(
                    "registry.header",
                    f"Σ counts {sum(int(v) for v in counts.values())} ≠ 단위 {len(units)}",
                )
            srcs = set(head["sources"]) if isinstance(head["sources"], list) else set()
            if bad := sorted({u["source"] for u in units} - srcs):
                bag.add("registry.header", f"단위의 source {bad} 가 sources 밖")
    by_group: dict[str, set[str]] = {}
    for u in units:
        by_group.setdefault(u["group_id"], set()).add(
            u["train_policy"] if u["kind"] == "doc" else "item"
        )
    for g, pol in sorted(by_group.items()):
        if "exclude_doc" in pol and "exclude_item" in pol:
            bag.add("group.closed", f"{g}: 문서 단위 정책이 섞임 {sorted(pol)}")
    return bag.problems(), head, units
