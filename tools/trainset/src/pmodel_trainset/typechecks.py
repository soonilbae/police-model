# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·K·T·U·H·N·C·P)
"""types.toml 경계 검사(checks ∪ requires)의 도구 안 구현 — 입력 재검사(precheck `inputs.boundary_recheck`)와 자기 산출 postcheck.

정본은 packages/pmodel-core/src/pmodel_core/spec/types.toml 의 검사 이름·주석이다. 이 파일은 세로 한 줄의 데이터 도구(pbench·derive)에
**바이트 그대로 같은 사본**으로 들어간다(시험 `test_shared_modules_identical`). `BOUNDARY` 의 이름 목록이 types.toml 의
boundary_checks 와 같은지는 각 도구 시험 `test_boundary_names_match_types_toml` 이 본다.

한계(판 1, 숨기지 않음):
- `pii.masking_applied` 의 「생산자의 탐지 함수를 본문에 다시 돌리면 0 건」은 생산자(prep)의 규칙 사본이 없어 **돌리지 않는다** —
  표지 수 = Σ masked·범주 ⊆ 생산자 마스킹 범주·rules 꼴만 본다(계약 질문으로 보고).
- `qa_jsonl` 의 지문 검사(`qa.doc_ref_resolves`·`qa.spans_match_doc`·`qa.embedded_context_role`)는 그 qa 산출물의 parent 문서 산출물(manifest.parents 의 text_jsonl 계열)을
  찾을 수 있을 때 doc_ref 를 풀어 본다(계약 판 3 — ids 의 qa 입력이 지문 문서를 가진 평가 자료를 받으려고). parent 를 찾지 못하면 지문이 있는 레코드는 실패로 보고한다(모름 ≠ 통과).
  **대화(dialogue)가 있는 레코드는 이 판도 확인하지 못해 실패로 보고한다.**
- `group.closed` 의 소비자 쪽 판정은 구조만 본다 — group_id 꼴(`group:<열쇠>`), 문서·항목 단위가 한 묶음에 섞이지 않음, 항목 묶음은 단위 하나,
  한 묶음 안 train_policy 가 같음. 입력에서 성분을 다시 잇는 완전한 재검사는 생산자 postcheck `pbench.groups_recheck` 의 몫.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from . import _frame as F
from ._vendor import manifest as M

TEXT_CHECKS = [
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
    "metadata.origin_if_present",
    "metadata.source_identity",
    "dialect.md_v1_syntax",
]
CLEAN_CHECKS = TEXT_CHECKS + [
    "attributes.sidecar_alignment",
    "attributes.span_in_range",
    "attributes.name_pattern",
    "labels.enums",
    "page_spans.in_range",
    "table.box_normalized",
    "labels.relevance_tier",
    "page_spans.present",
    "pii.masking_applied",
]
ITEM_CHECKS = [
    "layout.item_shards",
    "jsonl.parse_utf8",
    "item.required_fields",
    "item.id_unique",
    "item.order_by_id",
    "text.nfc",
    "item.enums",
    "item.answer_in_options",
    "item.answer_not_in_prompt",
]
BOUNDARY: dict[str, list[str]] = {
    "text_jsonl": TEXT_CHECKS,
    "clean_text_jsonl": CLEAN_CHECKS,
    "id_registry": [
        "layout.unit_shards",
        "jsonl.parse_utf8",
        "unit.required_fields",
        "unit.id_unique",
        "unit.order_by_id",
        "unit.enums",
        "registry.header",
        "group.closed",
    ],
    "bench_candidates": ITEM_CHECKS + ["item.units_registered"],
    "eval_suite": ITEM_CHECKS + ["suite.header", "access.tier_present"],
    "blocklist": [
        "layout.blocklist_shards",
        "jsonl.parse_utf8",
        "entry.required_fields",
        "entry.order_by_key",
        "blocklist.header",
        "blocklist.norm_declared",
    ],
    "training_jsonl": [
        "layout.records_shards",
        "jsonl.parse_utf8",
        "record.required_fields",
        "record.id_unique",
        "record.order_by_id",
        "text.nfc",
        "messages.roles",
        "split.no_registered_units",
        "record.lineage",
    ],
    "qa_jsonl": [
        "layout.records_shards",
        "jsonl.parse_utf8",
        "qa_record.required_fields",
        "qa_record.id_unique",
        "qa_record.order_by_id",
        "text.nfc",
        "qa.enums",
        "qa.kind_shape",
        "qa.positions_complete",
        "qa.doc_ref_shape",
        "qa.doc_ref_resolves",
        "qa.spans_match_doc",
        "qa.origin_review_shape",
        "qa.source_identity",
        "qa.embedded_context_role",
    ],
}
TEXT_FAMILY = ("text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl")

# types.toml [enums] 사본(정본은 types.toml — 대조 시험 test_enum_copies_match_types_toml)
DIALECTS = ("md-v1", "raw")
TRIAGE_FLAGS = (
    "empty_body",
    "body_in_attachment",
    "noncurrent_version",
    "superseded_version",
    "out_of_scope",
)
TEXT_EXCLUDE = ("empty_body", "body_in_attachment")
DOC_ROLES = ("corpus", "qa_context")
ORIGIN_METHODS = (
    "human",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "unknown",
    "machine_noise",
)
RELEVANCE_TIERS = ("A", "B", "C", "X", "U")
QUALITY_BUCKETS = ("low", "mid", "high", "unjudged")
CLEAN_EXCLUDE = (
    "empty_body",
    "body_in_attachment",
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
)  # clean_text_jsonl.enums.exclude_reason 판 2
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
UNIT_KINDS = (
    "doc",
    "item",
    "record",
)  # record = 계약 판 3(pbench.md §16) — 평가 전용 원천의 QA 기록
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
)  # 앞 다섯 = 판 3 까지, 뒤 다섯 = 계약 판 4(pbench.md §17.3 — 연구용 보존 목록)
TRAIN_POLICIES = ("exclude_doc", "exclude_item")
REGISTRY_VERSIONS = ("v0", "v0.1", "v1")
REGISTRY_PURPOSES = ("wiring", "study")
ITEM_ORIGINS = ("human", "derived", "generated")
RECORD_SOURCES = ("human", "synthetic")
SCORINGS = ("choice",)
TIERS = ("easy", "main", "final_aux", "final_heldout")
EXPOSURE_QUESTION = ("blocked", "unknown")
EXPOSURE_SOURCE = ("in_training", "held_out", "external")
DERIVED_KINDS = ("question", "question_answer", "title_answer")
KNOWN_NORM_VERSIONS = ("norm-1",)
MESSAGE_ROLES = ("system", "user", "assistant")
QA_KINDS = (
    "free",
    "summary",
    "boolean",
    "choice",
    "span",
    "unanswerable",
    "label",
    "relation",
    "preference",
    "graded",
    "prompt_only",
    "dialogue",
)
QA_CONTEXT_MODES = ("embedded", "ref", "none")
QA_POLARITY = ("yes", "no", "unknown")
QA_SRC_SPLIT = ("train", "val", "test", "none", "unknown")
QA_ORIGIN_PARTS = ("question", "answer", "summary", "context", "reference")
QA_EXCLUDE = ("span_relocate_failed", "answer_not_in_options", "answer_missing", "prompt_missing")
QA_KIND_SHAPE = {
    "free": ["answer.text"],
    "summary": ["answer.text"],
    "boolean": ["answer.label", "answer.polarity"],
    "choice": ["prompt.options", "answer.choice_index", "answer.text"],
    "span": ["answer.spans", "answer.text"],
    "unanswerable": ["answer.unanswerable"],
    "label": ["answer.labels"],
    "relation": ["answer.triples"],
    "preference": ["answer.ranking"],
    "graded": ["prompt.options", "answer.grades"],
    "prompt_only": [],
    "dialogue": ["dialogue.messages"],
}

_HEX64 = re.compile(r"^sha256:[0-9a-f]{64}$")
_ATTR_NAME = re.compile(r"^pmodel__[a-z0-9_]+__[a-z0-9_]+$")
_PII_MARK = re.compile(r"\[PII:([A-Za-z0-9_]+)\]")
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
BOX_CHARS = re.compile("[─-╿]")
MAX_SHOWN = 5


class Report:
    """검사 이름 → 문제 문자열(앞 MAX_SHOWN 개 + 수)."""

    def __init__(self, names: Iterable[str]) -> None:
        self.names = list(names)
        self.found: dict[str, list[str]] = {n: [] for n in self.names}
        self.count: Counter[str] = Counter()

    def add(self, name: str, msg: str) -> None:
        if name not in self.found:
            raise KeyError(f"선언 밖 검사 이름: {name}")
        self.count[name] += 1
        if len(self.found[name]) < MAX_SHOWN:
            self.found[name].append(msg)

    def problems(self) -> dict[str, list[str]]:
        out = {}
        for n in self.names:
            if self.count[n]:
                extra = self.count[n] - len(self.found[n])
                out[n] = self.found[n] + ([f"…그 밖 {extra}건"] if extra > 0 else [])
        return out


# ───────────────────────────── 공용 조각 ─────────────────────────────


def nfc_ok(x: Any) -> bool:
    if isinstance(x, str):
        return unicodedata.is_normalized("NFC", x)
    if isinstance(x, Mapping):
        return all(nfc_ok(k) and nfc_ok(v) for k, v in x.items())
    if isinstance(x, list | tuple):
        return all(nfc_ok(v) for v in x)
    return True


def ws_norm(s: str) -> str:
    return "".join(str(s).split())


def layout_problems(
    d: Path,
    allowed_files: Iterable[str],
    shard_dirs: Iterable[str],
    *,
    sidecar_root: str | None = None,
) -> list[str]:
    """내용 파일이 허용 목록·샤드 자리만이고, 샤드 idx 가 000000 부터 빈칸 없이."""
    allowed = set(allowed_files) | {M.RESOLVED_CONFIG_NAME}
    dirs = list(shard_dirs)
    probs = []
    seen: dict[str, list[int]] = defaultdict(list)
    for rel, _p in M.content_files(Path(d)):
        parent, _, base = rel.rpartition("/")
        if rel in allowed:
            continue
        m = _SHARD.match(base)
        ok_dir = parent in dirs or (
            sidecar_root is not None
            and parent.startswith(sidecar_root + "/")
            and parent.count("/") == sidecar_root.count("/") + 1
        )
        if m and ok_dir:
            seen[parent].append(int(m.group(1)))
        else:
            probs.append(f"자리 밖 파일: {rel}")
    for parent, idx in seen.items():
        if sorted(idx) != list(range(len(idx))):
            probs.append(
                f"{parent}: 샤드 번호가 000000 부터 빈칸 없이 이어지지 않음 {sorted(idx)[:6]}"
            )
    return probs


def read_shard_records(
    d: Path, sub: str, rep: Report, parse_name: str | None = "jsonl.parse_utf8"
) -> list[dict[str, Any]]:
    rows = []
    for p in F.shard_paths(Path(d) / sub):
        try:
            for i, line in F.read_lines(p):
                try:
                    r = json.loads(line)
                except ValueError as e:
                    if parse_name:
                        rep.add(parse_name, f"{sub}/{p.name}:{i}: JSON 이 아님 — {e}")
                    continue
                if not isinstance(r, dict):
                    if parse_name:
                        rep.add(parse_name, f"{sub}/{p.name}:{i}: 객체가 아님")
                    continue
                rows.append(r)
        except (UnicodeDecodeError, OSError, Exception) as e:  # noqa: BLE001 — zstd·UTF-8 해석 실패를 그대로 셈
            if parse_name:
                rep.add(parse_name, f"{sub}/{p.name}: 읽지 못함 — {type(e).__name__}: {e}")
            else:
                raise
    return rows


def order_checks(rows: list[dict[str, Any]], key: str, rep: Report, uniq: str, order: str) -> None:
    ids = [r.get(key) for r in rows]
    c = Counter(ids)
    for k, n in c.items():
        if n > 1:
            rep.add(uniq, f"{key} {k!r} 가 {n}번")
    for a, b in zip(ids, ids[1:], strict=False):
        if isinstance(a, str) and isinstance(b, str) and not a < b:
            rep.add(order, f"순서 어긋남: {a!r} 다음 {b!r}")
            break


def producer_params(d: Path) -> dict[str, Any]:
    try:
        return M.read_resolved_config(Path(d) / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    except (OSError, M.ManifestError, KeyError):
        return {}


def registry_units(d: Path) -> list[dict[str, Any]]:
    return list(F.iter_shards(Path(d) / "units"))


# ───────────────────────────── md-v1 방언(ingest checks.py 의 사본 — types dialect.md_v1_syntax) ─────────────────────────────

_HEAD_LINE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
_FENCE_ANY = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
_TABLE_SEP = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_LIST_ITEM = re.compile(r"^((?:  )*)- ")
_HTML_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|"
    "fieldset|figcaption|figure|footer|form|frame|frameset|h1|h2|h3|h4|h5|h6|head|header|hr|html|iframe|legend|li|link|"
    "main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|"
    "title|tr|track|ul"
)
_HTML_BLOCK = (
    r"<(?:script|pre|style|textarea)(?:[\s>]|$)|<!--|<\?|<![A-Za-z]|<!\[CDATA\[|"
    rf"</?(?:{_HTML_BLOCK_TAGS})(?:[\s/>]|/>|$)"
)
_BLOCK_START = re.compile(
    r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|>|[-+*](?:[ \t]|$)|\d{1,9}[.)](?:[ \t]|$)|(?i:"
    + _HTML_BLOCK
    + r")"
    r"|(?:`{3,}|~{3,})|(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$)"
)


def _pipes(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", line))


def fence_states(lines: list[str]) -> tuple[list[str | None], bool, list[tuple[int, int, str]]]:
    """줄마다 울타리 상태("open"·"in"·"close"·None), 닫히지 않은 울타리가 남았나, 울타리 블록 [(여는 줄, 닫는 줄, 정보 문자열)]."""
    out: list[str | None] = []
    blocks: list[tuple[int, int, str]] = []
    cols: list[int] = []
    fence: tuple[str, int, int, int, str] | None = None
    for i, ln in enumerate(lines):
        if fence is not None:
            m = _FENCE_ANY.match(ln)
            if (
                m
                and m.group(2)[0] == fence[0]
                and len(m.group(2)) >= fence[1]
                and not m.group(3).strip()
                and fence[2] <= len(m.group(1)) <= fence[2] + 3
            ):
                out.append("close")
                blocks.append((fence[3], i, fence[4]))
                fence = None
            else:
                out.append("in")
            continue
        if not ln.strip():
            out.append(None)
            continue
        lead = len(ln) - len(ln.lstrip(" "))
        cols = [c for c in cols if c <= lead]
        base = cols[-1] if cols else 0
        m = _FENCE_ANY.match(ln)
        if m and lead - base <= 3:
            out.append("open")
            fence = (m.group(2)[0], len(m.group(2)), base, i, m.group(3).strip())
            continue
        if _LIST_ITEM.match(ln):
            cols.append(lead + 2)
        out.append(None)
    return out, fence is not None, blocks


def _breaks_table(line: str) -> bool:
    return bool(_BLOCK_START.match(line.lstrip(" ") if line.startswith("  ") else line))


def dialect_problems(text: str) -> list[str]:
    out: list[str] = []
    lines = text.split("\n")
    states, unclosed, _ = fence_states(lines)
    prev = ""
    for i, ln in enumerate(lines):
        if states[i] is None:
            h = _HEAD_LINE.match(ln)
            if h and len(h.group(1)) > 3:
                out.append(f"(a) 헤딩 깊이 {len(h.group(1))}: {ln[:40]!r}")
            if _TABLE_SEP.match(ln.strip()) and prev.strip().startswith("|"):
                ncol = _pipes(prev.strip())
                if _pipes(ln.strip()) != ncol:
                    out.append(f"(c) 표 구분 줄 열 수 다름: {prev[:40]!r}")
                j = i + 1
                while j < len(lines) and states[j] is None and lines[j].strip().startswith("|"):
                    if _pipes(lines[j].strip()) != ncol:
                        out.append(f"(c) 표 행 열 수 다름: {lines[j][:40]!r}")
                        break
                    j += 1
                else:
                    lead = len(ln) - len(ln.lstrip(" "))
                    if (
                        j < len(lines)
                        and states[j] is None
                        and lines[j].strip()
                        and not _breaks_table(lines[j])
                        and len(lines[j]) - len(lines[j].lstrip(" ")) >= lead
                    ):
                        out.append(f"(c) 표 바로 뒤에 빈 줄 없이 붙은 줄: {lines[j][:40]!r}")
        prev = ln
    if unclosed:
        out.append("(b) 코드 울타리 짝이 맞지 않음")
    if "<!--" in text:
        out.append("(d) HTML 주석/쪽 표식")
    return out


def box_blocks(text: str) -> int:
    """table.box_normalized 의 대상 — ```text 울타리 블록 중 U+2500–U+257F 글자가 든 줄이 있는 것의 수."""
    lines = text.split("\n")
    _, _, blocks = fence_states(lines)
    n = 0
    for a, b, info in blocks:
        if info.split()[:1] == ["text"] and any(BOX_CHARS.search(x) for x in lines[a + 1 : b]):
            n += 1
    return n


# ───────────────────────────── 문서(text_jsonl·clean_text_jsonl) ─────────────────────────────


def _check_docs(d: Path, type_: str, rep: Report) -> None:
    clean = type_ == "clean_text_jsonl"
    side_root = "attributes" if clean else None
    for p in layout_problems(d, [], ["documents"], sidecar_root=side_root):
        rep.add("layout.documents_shards", p)
    params = producer_params(d)
    id_fields = params.get("id_fields") or []
    pii_cats = set(params.get("pii_mask") or []) if clean else set()
    box_left = 0
    prev_id: str | None = None
    seen: set[str] = set()
    ids_by_line: list[str] = []
    textlen: dict[str, int] = {}
    for p in F.shard_paths(Path(d) / "documents"):
        try:
            lines = list(F.read_lines(p))
        except Exception as e:  # noqa: BLE001
            rep.add("jsonl.parse_utf8", f"documents/{p.name}: 읽지 못함 — {type(e).__name__}: {e}")
            continue
        for i, line in lines:
            try:
                r = json.loads(line)
            except ValueError as e:
                rep.add("jsonl.parse_utf8", f"documents/{p.name}:{i}: {e}")
                continue
            where = f"documents/{p.name}:{i}"
            rid, text, src, meta = r.get("id"), r.get("text"), r.get("source"), r.get("metadata")
            if not (
                isinstance(rid, str)
                and rid
                and isinstance(text, str)
                and isinstance(src, str)
                and src
                and isinstance(meta, dict)
            ):
                rep.add("record.required_fields", f"{where}: id·text·source·metadata 꼴이 아님")
                continue
            ids_by_line.append(rid)
            textlen[rid] = len(text)
            if rid in seen:
                rep.add("record.id_unique", f"id {rid!r} 중복")
            seen.add(rid)
            if prev_id is not None and not prev_id < rid:
                rep.add("record.order_by_id", f"{prev_id!r} 다음 {rid!r}")
            prev_id = rid
            if not nfc_ok(r):
                rep.add("text.nfc", f"{rid}: NFC 가 아닌 문자열")
            if not text:
                rep.add("text.nonempty", f"{rid}: 빈 본문")
            rend = meta.get("render")
            if not (
                isinstance(rend, dict)
                and rend.get("dialect") in DIALECTS
                and isinstance(rend.get("renderer"), str)
                and isinstance(rend.get("version"), str)
            ):
                rep.add("metadata.render", f"{rid}: render = {rend!r}")
                rend = {}
            tri = meta.get("triage")
            if tri is not None and not (
                isinstance(tri, dict)
                and isinstance(tri.get("flags"), list)
                and set(tri["flags"]) <= set(TRIAGE_FLAGS)
                and tri.get("exclude_reason") in (*TEXT_EXCLUDE, None)
                and (tri.get("dup_group") is None or _HEX64.match(str(tri.get("dup_group"))))
            ):
                rep.add("metadata.triage_if_present", f"{rid}: triage = {tri!r}")
            if "doc_role" in meta and meta["doc_role"] not in DOC_ROLES:
                rep.add("metadata.doc_role_enum", f"{rid}: doc_role = {meta['doc_role']!r}")
            om = meta.get("origin_method")
            if om is not None or "origin_model" in meta or "third_party_document" in meta:
                ok = om is None or om in ORIGIN_METHODS
                mod = meta.get("origin_model")
                if om == "llm_permitted":
                    ok = ok and isinstance(mod, str) and bool(mod)
                elif om == "llm_prohibited":
                    ok = ok and (mod is None or (isinstance(mod, str) and bool(mod)))
                else:
                    ok = ok and "origin_model" not in meta
                if "third_party_document" in meta:
                    ok = ok and isinstance(meta["third_party_document"], bool)
                if not ok:
                    rep.add(
                        "metadata.origin_if_present",
                        f"{rid}: origin_method={om!r} origin_model={mod!r}",
                    )
            kind = meta.get("doc_kind")
            srcd = meta.get("src") if isinstance(meta.get("src"), dict) else {}
            for f in id_fields:
                if f.get("doc_kind") == kind:
                    if f.get("field") not in srcd:
                        rep.add(
                            "metadata.source_identity",
                            f"{rid}: metadata.src 에 {f.get('field')!r} 가 없음",
                        )
                    elif not f.get("nullable", False) and srcd.get(f["field"]) in (None, ""):
                        rep.add(
                            "metadata.source_identity",
                            f"{rid}: metadata.src.{f.get('field')} 가 비었음(nullable 아님)",
                        )
            if rend.get("dialect") == "md-v1":
                for x in dialect_problems(text):
                    rep.add("dialect.md_v1_syntax", f"{rid}: {x}")
            if not clean:
                continue
            labels = r.get("labels")
            if not isinstance(labels, dict):
                rep.add("labels.enums", f"{rid}: labels 가 없음")
                rep.add("labels.relevance_tier", f"{rid}: labels 가 없음")
                rep.add("pii.masking_applied", f"{rid}: labels.pii 가 없음")
                labels = {}
            else:
                if not (
                    labels.get("quality_bucket") in QUALITY_BUCKETS
                    and labels.get("relevance_tier") in RELEVANCE_TIERS
                    and labels.get("exclude_reason") in (*CLEAN_EXCLUDE, None)
                ):
                    rep.add(
                        "labels.enums",
                        f"{rid}: labels = {dict((k, labels.get(k)) for k in ('quality_bucket', 'relevance_tier', 'exclude_reason'))}",
                    )
                if labels.get("relevance_tier") not in RELEVANCE_TIERS:
                    rep.add(
                        "labels.relevance_tier",
                        f"{rid}: relevance_tier = {labels.get('relevance_tier')!r}",
                    )
                pii = labels.get("pii")
                if not (
                    isinstance(pii, dict)
                    and isinstance(pii.get("rules"), str)
                    and pii["rules"]
                    and isinstance(pii.get("masked"), dict)
                ):
                    rep.add("pii.masking_applied", f"{rid}: labels.pii = {pii!r}")
                else:
                    marks = Counter(_PII_MARK.findall(text))
                    masked = {k: v for k, v in pii["masked"].items() if v}
                    if pii_cats and not set(pii["masked"]) <= pii_cats:
                        rep.add(
                            "pii.masking_applied",
                            f"{rid}: masked 범주 {sorted(set(pii['masked']) - pii_cats)} 가 생산자 마스킹 범주 밖",
                        )
                    if dict(marks) != masked:
                        rep.add(
                            "pii.masking_applied",
                            f"{rid}: 본문 표지 수 {dict(marks)} ≠ masked {masked}",
                        )
            ps = r.get("page_spans")
            if not isinstance(ps, list):
                rep.add("page_spans.present", f"{rid}: page_spans 가 없음")
            else:
                last = -1
                for s in ps:
                    if not (
                        isinstance(s, dict)
                        and isinstance(s.get("start"), int)
                        and isinstance(s.get("end"), int)
                        and 0 <= s["start"] <= s["end"] <= len(text)
                        and s["start"] >= last
                    ):
                        rep.add("page_spans.in_range", f"{rid}: page_span {s!r}")
                        break
                    last = s["end"]
                    if s.get("page_role") not in PAGE_ROLES:
                        rep.add("labels.enums", f"{rid}: page_role = {s.get('page_role')!r}")
            attrs = r.get("attributes") or {}
            if not isinstance(attrs, dict):
                rep.add("attributes.span_in_range", f"{rid}: attributes 가 객체가 아님")
                attrs = {}
            for name, spans in attrs.items():
                if not _ATTR_NAME.match(str(name)):
                    rep.add("attributes.name_pattern", f"{rid}: 속성 이름 {name!r}")
                for sp in spans if isinstance(spans, list) else [None]:
                    if not (
                        isinstance(sp, list) and len(sp) == 3 and 0 <= sp[0] <= sp[1] <= len(text)
                    ):
                        rep.add("attributes.span_in_range", f"{rid}: {name} span {sp!r}")
                        break
            box_left += box_blocks(text)
    if not clean:
        return
    side = Path(d) / "attributes"
    doc_shards = F.shard_paths(Path(d) / "documents")
    if side.is_dir():
        for sd in sorted(x for x in side.iterdir() if x.is_dir()):
            if not _ATTR_NAME.match(sd.name):
                rep.add("attributes.name_pattern", f"사이드카 이름 {sd.name!r}")
            sh = F.shard_paths(sd)
            if len(sh) != len(doc_shards):
                rep.add(
                    "attributes.sidecar_alignment",
                    f"{sd.name}: 샤드 {len(sh)} ≠ 문서 샤드 {len(doc_shards)}",
                )
                continue
            got = [json.loads(x).get("id") for p in sh for _, x in F.read_lines(p)]
            if got != ids_by_line:
                rep.add("attributes.sidecar_alignment", f"{sd.name}: 줄별 id 가 문서와 다름")
            for p in sh:
                for _, x in F.read_lines(p):
                    rr = json.loads(x)
                    for name, spans in (rr.get("attributes") or {}).items():
                        for sp in spans or []:
                            if not (
                                isinstance(sp, list)
                                and len(sp) == 3
                                and 0 <= sp[0] <= sp[1] <= textlen.get(rr.get("id"), -1)
                            ):
                                rep.add(
                                    "attributes.span_in_range",
                                    f"{sd.name}/{rr.get('id')}: {name} span {sp!r}",
                                )
    kept = Path(d) / M.MEASURES_NAME
    kept_sum = 0
    outcomes = None
    if kept.is_file():
        measures = F.read_json(kept)
        outcomes = measures.get("prep.tables_by_outcome_tables")
        if isinstance(outcomes, dict):
            kept_sum = outcomes.get("box_kept")
            if type(kept_sum) is not int or kept_sum < 0:
                rep.add("table.box_normalized", "판 2의 남긴 괘선 표 수가 없거나 정수가 아님")
                kept_sum = 0
        else:
            bt = measures.get("prep.box_tables") or {}
            kept_sum = (
                sum(v for v in (bt.get("kept") or {}).values() if isinstance(v, int))
                if isinstance(bt, dict)
                else 0
            )
    boxes_match = box_left == kept_sum if isinstance(outcomes, dict) else box_left in (0, kept_sum)
    if not boxes_match:
        rep.add(
            "table.box_normalized",
            f"남은 괘선 표 블록 {box_left} ≠ 남긴 수 {kept_sum}",
        )


# ───────────────────────────── 보존 ID(id_registry) ─────────────────────────────

UNIT_KEYS = (
    "unit_id",
    "kind",
    "source",
    "doc_id",
    "item_key",
    "group_id",
    "reason",
    "train_policy",
)
REGISTRY_KEYS = (
    "version",
    "purpose",
    "rules_version",
    "seed",
    "regroup_keys",
    "sources",
    "inputs",
    "counts",
)


def _check_registry(d: Path, rep: Report) -> None:
    for p in layout_problems(d, ["registry.json"], ["units"]):
        rep.add("layout.unit_shards", p)
    rows = read_shard_records(d, "units", rep)
    for r in rows:
        u = r.get("unit_id")
        if set(r) != set(UNIT_KEYS):
            rep.add("unit.required_fields", f"{u!r}: 키 {sorted(r)}")
            continue
        if (r["kind"] in ("doc", "record")) != (r["item_key"] is None):
            rep.add("unit.required_fields", f"{u}: kind ∈ {{doc, record}} ⇔ item_key = null 아님")
        want = (
            f"{r['kind']}:{r['doc_id']}"
            if r["kind"] in ("doc", "record")
            else f"item:{r['doc_id']}#{r['item_key']}"
        )
        if u != want:
            rep.add("unit.required_fields", f"{u}: unit_id 가 {want!r} 가 아님")
        if not (
            r["kind"] in UNIT_KINDS
            and r["reason"] in UNIT_REASONS
            and r["train_policy"] in TRAIN_POLICIES
        ):
            rep.add(
                "unit.enums",
                f"{u}: kind/reason/train_policy = {r['kind']}/{r['reason']}/{r['train_policy']}",
            )
        elif r["kind"] == "item" and r["train_policy"] == "exclude_doc":
            rep.add("unit.enums", f"{u}: 항목 단위가 exclude_doc")
    order_checks(rows, "unit_id", rep, "unit.id_unique", "unit.order_by_id")
    hp = Path(d) / "registry.json"
    if not hp.is_file():
        rep.add("registry.header", "registry.json 이 없음")
    else:
        h = F.read_json(hp)
        if not isinstance(h, dict) or set(REGISTRY_KEYS) - set(h):
            rep.add(
                "registry.header",
                f"registry.json 키가 모자람: {sorted(set(REGISTRY_KEYS) - set(h or {}))}",
            )
        else:
            if h["version"] not in REGISTRY_VERSIONS or h["purpose"] not in REGISTRY_PURPOSES:
                rep.add("registry.header", f"version/purpose = {h['version']!r}/{h['purpose']!r}")
            if not isinstance(h["counts"], dict) or sum(h["counts"].values()) != len(rows):
                rep.add("registry.header", f"counts 합 ≠ 단위 수 {len(rows)}")
            extra = {r.get("source") for r in rows} - set(h["sources"] or [])
            if extra:
                rep.add("registry.header", f"단위의 source {sorted(map(str, extra))} 가 sources 밖")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        g = r.get("group_id")
        if isinstance(g, str) and g.startswith("group:") and len(g) > len("group:"):
            groups[g].append(r)
        else:
            rep.add(
                "group.closed", f"{r.get('unit_id')}: group_id {g!r} 가 `group:<열쇠>` 꼴이 아님"
            )
    for g, us in groups.items():
        kinds = {u.get("kind") for u in us}
        if "item" in kinds and len(kinds) > 1:
            rep.add(
                "group.closed",
                f"{g}: 항목 단위가 문서·기록 단위와 한 묶음에 섞임(항목 단위는 문서 묶음으로 번지지 않음)",
            )
        elif kinds == {"item"} and len(us) > 1:
            rep.add(
                "group.closed", f"{g}: 항목 단위 묶음에 단위가 {len(us)}개(항목은 자기 하나가 묶음)"
            )
        # 판 4(pbench.md §17.3): QA 기록이 문서의 묶음에 함께 올 수 있다(follows_doc·묶음 닫기) — 같은 묶음은 같은 쪽이라 정책은 하나
        if len({u.get("train_policy") for u in us}) > 1:
            rep.add("group.closed", f"{g}: 한 묶음 안 train_policy 가 갈림(같은 묶음은 같은 쪽)")
        if any(
            u.get("kind") == "record" and u.get("train_policy") == "exclude_doc" for u in us
        ) and not any(u.get("kind") == "doc" for u in us):
            rep.add(
                "unit.enums",
                f"{g}: 기록 단위가 exclude_doc 인데 묶음에 문서 단위가 없음(exclude_doc 기록은 문서 묶음 안에서만)",
            )


# ───────────────────────────── 문항(bench_candidates·eval_suite) ─────────────────────────────

CAND_KEYS = (
    "id",
    "task",
    "item_origin",
    "record_source",
    "source",
    "source_doc_id",
    "unit_key",
    "group_id",
    "prompt",
    "answer",
    "scoring",
)
SUITE_KEYS = (*CAND_KEYS, "reviewed_by", "exposure")


def _registry_lookup(
    units: list[dict[str, Any]],
) -> tuple[dict[tuple[str, str], str], dict[str, str]]:
    items = {(u["doc_id"], u["item_key"]): u["group_id"] for u in units if u.get("kind") == "item"}
    docs = {u["doc_id"]: u["group_id"] for u in units if u.get("kind") == "doc"}
    return items, docs


def _check_items(
    d: Path,
    type_: str,
    rep: Report,
    out: Path | None,
    given: Mapping[str, list[Path]] | None = None,
) -> list[dict[str, Any]]:
    suite = type_ == "eval_suite"
    allowed = ["access.json", "suite.json"] if suite else []
    for p in layout_problems(d, allowed, ["items"]):
        rep.add("layout.item_shards", p)
    rows = read_shard_records(d, "items", rep)
    keys = SUITE_KEYS if suite else CAND_KEYS
    for r in rows:
        rid = r.get("id")
        pr, an = r.get("prompt"), r.get("answer")
        opts = pr.get("options") if isinstance(pr, dict) else None
        ok = (
            set(keys) <= set(r)
            and isinstance(rid, str)
            and rid
            and isinstance(pr, dict)
            and isinstance(pr.get("question"), str)
            and isinstance(opts, list)
            and len(opts) >= 2
            and all(
                isinstance(o, dict) and isinstance(o.get("text"), str) and "key" in o for o in opts
            )
            and isinstance(an, dict)
            and isinstance(an.get("choice_index"), int)
            and isinstance(an.get("text"), str)
            and 0 <= an["choice_index"] < len(opts)
        )
        if ok and "title" in r:
            # 판 2(D2-0230): title 은 선택이지만 있으면 비지 않은 문자열(null·빈 글 거부 — NFC 는 text.nfc 가 봄)
            ok = isinstance(r["title"], str) and bool(r["title"].strip())
        if suite and ok:
            ex = r.get("exposure")
            ok = isinstance(ex, dict) and set(ex) == {"question", "source_text"}
        if not ok:
            rep.add("item.required_fields", f"{rid!r}: 필드·형이 맞지 않음")
            continue
        if not nfc_ok(r):
            rep.add("text.nfc", f"{rid}: NFC 가 아닌 문자열")
        enum_ok = (
            r["item_origin"] in ITEM_ORIGINS
            and r["record_source"] in RECORD_SOURCES
            and r["scoring"] in SCORINGS
        )
        if suite:
            enum_ok = (
                enum_ok
                and r["exposure"]["question"] in EXPOSURE_QUESTION
                and r["exposure"]["source_text"] in EXPOSURE_SOURCE
            )
        if not enum_ok:
            rep.add(
                "item.enums",
                f"{rid}: item_origin/record_source/scoring(/exposure) 값이 닫힌 목록 밖",
            )
        texts = [o["text"] for o in opts]
        if an["text"] != texts[an["choice_index"]] or len(set(texts)) != len(texts):
            rep.add(
                "item.answer_in_options",
                f"{rid}: 정답 {an['text']!r} ≠ 보기[{an['choice_index']}] 또는 같은 보기 둘",
            )
        if ws_norm(an["text"]) and ws_norm(an["text"]) in ws_norm(pr["question"]):
            rep.add("item.answer_not_in_prompt", f"{rid}: 정답 {an['text']!r} 이 질문 안에 있음")
    order_checks(rows, "id", rep, "item.id_unique", "item.order_by_id")
    if suite:
        sp, ap = Path(d) / "suite.json", Path(d) / "access.json"
        tier = None
        if not ap.is_file():
            rep.add("access.tier_present", "access.json 이 없음")
        else:
            tier = F.read_json(ap).get("tier")
            if tier not in TIERS:
                rep.add("access.tier_present", f"access.json tier = {tier!r}")
        if not sp.is_file():
            rep.add("suite.header", "suite.json 이 없음")
        else:
            h = F.read_json(sp)
            need = {"tier", "suite_rules_version", "seed", "tasks", "inputs"}
            if not isinstance(h, dict) or need - set(h):
                rep.add("suite.header", f"suite.json 키가 모자람: {sorted(need - set(h or {}))}")
            else:
                n = sum((t or {}).get("n", 0) for t in (h["tasks"] or {}).values())
                if n != len(rows):
                    rep.add("suite.header", f"tasks 의 n 합 {n} ≠ 문항 수 {len(rows)}")
                if h["tier"] != tier:
                    rep.add(
                        "suite.header", f"suite.json tier {h['tier']!r} ≠ access.json tier {tier!r}"
                    )
    else:
        regs = parents_of(d, out, given, ["id_registry"])
        if regs is None:
            rep.add(
                "item.units_registered",
                "parent id_registry 를 알 수 없음(manifest 가 없고 parent 를 주지 않음)",
            )
        elif not regs:
            rep.add("item.units_registered", "parents 에 id_registry 산출물이 없음(또는 찾지 못함)")
        else:
            for x in check_units_registered(rows, registry_units(regs[0])):
                rep.add("item.units_registered", x)
    return rows


def parents_of(
    d: Path, out: Path | None, given: Mapping[str, list[Path]] | None, types: Iterable[str]
) -> list[Path] | None:
    """그 타입들의 parent 디렉터리 — given(쓰기 전 postcheck: manifest 가 아직 없음)이 있으면 그것, 아니면 manifest.parents 에서.
    None = 판정할 수 없음(manifest 도 given 도 없음)."""
    ts = list(types)
    if given is not None:
        return [p for t in ts for p in given.get(t, [])]
    if out is None or not (Path(d) / M.MANIFEST_NAME).is_file():
        return None
    m = M.read_manifest(Path(d))
    return [p for t in ts for _r, p in F.parent_dirs(out, m or {}, type_=t) if p is not None]


def check_units_registered(rows: list[dict[str, Any]], units: list[dict[str, Any]]) -> list[str]:
    """item.units_registered 의 판정(매니페스트 없이 — 생산자 postcheck 가 쓰기 전에 부름)."""
    items_reg, docs_reg = _registry_lookup(units)
    probs = []
    for r in rows:
        g = items_reg.get((r.get("source_doc_id"), r.get("unit_key"))) or docs_reg.get(
            r.get("source_doc_id")
        )
        if g is None:
            probs.append(f"{r.get('id')}: 단위가 registry 에 없음")
        elif g != r.get("group_id"):
            probs.append(f"{r.get('id')}: group_id {r.get('group_id')!r} ≠ 단위의 묶음 {g!r}")
    return probs


# ───────────────────────────── 차단목록(blocklist) ─────────────────────────────


def _check_blocklist(d: Path, rep: Report) -> None:
    for p in layout_problems(d, ["blocklist.json"], ["ids", "derived"]):
        rep.add("layout.blocklist_shards", p)
    ids = read_shard_records(d, "ids", rep)
    der = read_shard_records(d, "derived", rep)
    for r in ids:
        if (
            set(r) != {"unit_id", "doc_id", "item_key", "train_policy"}
            or r.get("train_policy") not in TRAIN_POLICIES
        ):
            rep.add("entry.required_fields", f"ids {r.get('unit_id')!r}: 키·값 {r}")
    for r in der:
        if (
            set(r) != {"key", "kind", "item_id"}
            or not _HEX64.match(str(r.get("key")))
            or r.get("kind") not in DERIVED_KINDS
            or not isinstance(r.get("item_id"), str)
        ):
            rep.add("entry.required_fields", f"derived {r.get('key')!r}: 키·값 {r}")
    for name, rows, k in (("ids", ids, "unit_id"), ("derived", der, "key")):
        ks = [r.get(k) for r in rows]
        if any(
            not (isinstance(a, str) and isinstance(b, str) and a < b)
            for a, b in zip(ks, ks[1:], strict=False)
        ):
            rep.add("entry.order_by_key", f"{name}: {k} 오름차순·중복 없음이 아님")
    hp = Path(d) / "blocklist.json"
    if not hp.is_file():
        rep.add("blocklist.header", "blocklist.json 이 없음")
        rep.add("blocklist.norm_declared", "blocklist.json 이 없음")
        return
    h = F.read_json(hp)
    need = {"norm_version", "key_rule", "layers", "inputs"}
    if not isinstance(h, dict) or need - set(h):
        rep.add("blocklist.header", f"blocklist.json 키가 모자람: {sorted(need - set(h or {}))}")
        return
    lay = h.get("layers") or {}
    if lay.get("ids") != len(ids) or lay.get("derived") != len(der):
        rep.add("blocklist.header", f"layers {lay} ≠ 줄 수 ids {len(ids)}·derived {len(der)}")
    if h.get("norm_version") not in KNOWN_NORM_VERSIONS:
        rep.add(
            "blocklist.norm_declared",
            f"norm_version {h.get('norm_version')!r} 를 모름(아는 판: {list(KNOWN_NORM_VERSIONS)})",
        )


# ───────────────────────────── 학습 기록(training_jsonl) ─────────────────────────────

META_KEYS = ("source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa")


def messages_problem(msgs: Any) -> str | None:
    if not isinstance(msgs, list) or not msgs:
        return "messages 가 비었음"
    roles = [m.get("role") if isinstance(m, dict) else None for m in msgs]
    if any(r not in MESSAGE_ROLES for r in roles):
        return f"role 값 {roles}"
    if "system" in roles[1:]:
        return "system 이 맨 앞이 아닌 자리에 있음"
    body = roles[1:] if roles[0] == "system" else roles
    if (
        not body
        or body[-1] != "assistant"
        or any(body[i] == body[i + 1] for i in range(len(body) - 1))
        or body[0] != "user"
    ):
        return f"user·assistant 가 번갈아 나오고 마지막이 assistant 가 아님: {roles}"
    if any(not (isinstance(m.get("content"), str) and m["content"]) for m in msgs):
        return "content 가 빈 메시지"
    return None


def split_problems(rows: list[dict[str, Any]], units: list[dict[str, Any]]) -> list[str]:
    """split.no_registered_units 의 판정."""
    ex_doc = {u["doc_id"] for u in units if u.get("train_policy") == "exclude_doc"}
    ex_item = {
        (u["doc_id"], u["item_key"]) for u in units if u.get("train_policy") == "exclude_item"
    }
    probs = []
    for r in rows:
        meta = r.get("meta") or {}
        sd, uk = meta.get("source_doc_id"), meta.get("unit_key")
        if sd in ex_doc:
            probs.append(f"{r.get('id')}: 문서 {sd} 는 exclude_doc 보존 단위")
        elif (sd, uk) in ex_item:
            probs.append(f"{r.get('id')}: 항목 ({sd}, {uk}) 은 exclude_item 보존 단위")
    return probs


def doc_exclusion(text_dir: Path) -> dict[str, str | None]:
    """문서 id → 제외 사유(clean 은 labels.exclude_reason, text 는 metadata.triage.exclude_reason)."""
    out = {}
    for r in F.iter_shards(Path(text_dir) / "documents"):
        lab = r.get("labels")
        if isinstance(lab, dict) and "exclude_reason" in lab:
            out[r["id"]] = lab.get("exclude_reason")
        else:
            out[r["id"]] = ((r.get("metadata") or {}).get("triage") or {}).get("exclude_reason")
    return out


def lineage_problems(rows: list[dict[str, Any]], excl: Mapping[str, str | None]) -> list[str]:
    probs = []
    for r in rows:
        sd = (r.get("meta") or {}).get("source_doc_id")
        if sd not in excl:
            probs.append(f"{r.get('id')}: source_doc_id {sd!r} 가 parent 문서에 없음")
        elif excl[sd] is not None:
            probs.append(f"{r.get('id')}: parent 문서 {sd} 는 제외 사유 {excl[sd]} — 재료가 아님")
    return probs


def _check_training(
    d: Path, rep: Report, out: Path | None, given: Mapping[str, list[Path]] | None = None
) -> None:
    for p in layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", p)
    rows = read_shard_records(d, "records", rep)
    for r in rows:
        rid = r.get("id")
        meta = r.get("meta")
        if not (
            isinstance(rid, str)
            and rid
            and isinstance(r.get("task_name"), str)
            and r["task_name"]
            and isinstance(r.get("messages"), list)
            and r["messages"]
            and isinstance(meta, dict)
            and set(META_KEYS) <= set(meta)
        ):
            rep.add("record.required_fields", f"{rid!r}: id·task_name·messages·meta 꼴이 아님")
            continue
        qa = meta.get("qa")
        if isinstance(qa, dict) and "title" in qa:
            t = qa["title"]
            if not (isinstance(t, str) and t.strip()):
                rep.add(
                    "record.required_fields", f"{rid!r}: meta.qa.title 이 비지 않은 문자열이 아님"
                )
                continue
        if not nfc_ok(r):
            rep.add("text.nfc", f"{rid}: NFC 가 아닌 문자열")
        why = messages_problem(r["messages"])
        if why:
            rep.add("messages.roles", f"{rid}: {why}")
    order_checks(rows, "id", rep, "record.id_unique", "record.order_by_id")
    regs = parents_of(d, out, given, ["id_registry"])
    if regs is None:
        rep.add(
            "split.no_registered_units",
            "parent id_registry 를 알 수 없음(manifest 가 없고 parent 를 주지 않음)",
        )
    elif not regs:
        rep.add("split.no_registered_units", "parents 에 id_registry 가 없음(또는 찾지 못함)")
    else:
        for x in split_problems(rows, registry_units(regs[0])):
            rep.add("split.no_registered_units", x)
    texts = parents_of(d, out, given, TEXT_FAMILY)
    if texts is None:
        rep.add(
            "record.lineage",
            "parent 문서 산출물을 알 수 없음(manifest 가 없고 parent 를 주지 않음)",
        )
    elif not texts:
        rep.add("record.lineage", "manifest parents 에 문서 산출물(text_jsonl 계열)이 없음")
    else:
        excl: dict[str, str | None] = {}
        for t in texts:
            excl.update(doc_exclusion(t))
        for x in lineage_problems(rows, excl):
            rep.add("record.lineage", x)


# ───────────────────────────── 외부 QA(qa_jsonl) — 판 1 은 지문 없는 문항만 ─────────────────────────────

QA_KEYS = (
    "id",
    "source",
    "kind",
    "prompt",
    "answer",
    "evidence",
    "doc_ref",
    "dialogue",
    "review",
    "group_id",
    "metadata",
    "triage",
)


def _get(r: Mapping[str, Any], dotted: str) -> Any:
    x: Any = r
    for part in dotted.split("."):
        if not isinstance(x, Mapping):
            return None
        x = x.get(part)
    return x


def _qa_doc_index(
    d: Path,
    out: Path | None,
    given: Mapping[str, list[Path]] | None,
    rows: list[dict[str, Any]],
) -> tuple[dict[str, str | None], dict[str, str]] | None:
    """(문서 id → doc_role, 오프셋 검사에 필요한 문서 id → text) — qa 산출물의 parent 문서 산출물에서. 알 수 없으면 None."""
    texts = parents_of(d, out, given, TEXT_FAMILY)
    if not texts:
        return None
    need = {
        r["doc_ref"]["doc_id"]
        for r in rows
        if isinstance(r.get("doc_ref"), dict)
        and r["doc_ref"].get("doc_id")
        and any(
            isinstance(it, dict) and (it.get("start") is not None or it.get("end") is not None)
            for it in [
                *(r.get("answer") or {}).get("spans", []),
                *(r.get("answer") or {}).get("plausible_spans", []),
                *(r.get("evidence") or []),
            ]
        )
    }
    roles: dict[str, str | None] = {}
    body: dict[str, str] = {}
    for t in texts:
        for r in F.iter_shards(Path(t) / "documents"):
            roles[r["id"]] = (r.get("metadata") or {}).get("doc_role")
            if r["id"] in need:
                body[r["id"]] = r.get("text") or ""
    return roles, body


def _check_qa(
    d: Path,
    rep: Report,
    out: Path | None = None,
    given: Mapping[str, list[Path]] | None = None,
) -> None:
    for p in layout_problems(d, [], ["records"]):
        rep.add("layout.records_shards", p)
    rows = (
        read_shard_records(d, "records", rep, parse_name=None)
        if F.shard_paths(Path(d) / "records")
        else []
    )
    params = producer_params(d)
    qa_id_fields = params.get("qa_id_fields") or []
    has_ref = any(isinstance(r, dict) and r.get("doc_ref") is not None for r in rows)
    idx = _qa_doc_index(d, out, given, rows) if has_ref else None
    for r in rows:
        rid = r.get("id")
        if (
            set(QA_KEYS) - set(r)
            or not isinstance(r.get("prompt"), dict)
            or not isinstance(r.get("answer"), dict)
        ):
            rep.add(
                "qa_record.required_fields", f"{rid!r}: 키 {sorted(set(QA_KEYS) - set(r))} 가 없음"
            )
            continue
        if not nfc_ok(r):
            rep.add("text.nfc", f"{rid}: NFC 가 아닌 문자열")
        meta = r.get("metadata") or {}
        tri = r.get("triage") or {}
        if not (
            r["kind"] in QA_KINDS
            and r["prompt"].get("context_mode") in QA_CONTEXT_MODES
            and r["answer"].get("polarity") in (*QA_POLARITY, None)
            and meta.get("src_split") in QA_SRC_SPLIT
            and meta.get("origin_method") in ORIGIN_METHODS
            and tri.get("exclude_reason") in (*QA_EXCLUDE, None)
        ):
            rep.add("qa.enums", f"{rid}: 닫힌 목록 밖 값")
        if tri.get("exclude_reason") is None:
            for f in QA_KIND_SHAPE.get(r["kind"], []):
                v = _get(r, f)
                if v is None or v == "" or v == []:
                    rep.add("qa.kind_shape", f"{rid}: {f} 가 비었음(kind {r['kind']})")
        opts = r["prompt"].get("options") or []
        if [o.get("src_pos") for o in opts if isinstance(o, dict)] != list(range(len(opts))):
            rep.add("qa.positions_complete", f"{rid}: options 의 src_pos 가 0..n-1 순서가 아님")
        cm, ref = r["prompt"].get("context_mode"), r.get("doc_ref")
        if (cm == "none") != (ref is None):
            rep.add("qa.doc_ref_shape", f"{rid}: context_mode {cm!r} 와 doc_ref 가 맞지 않음")
        if r.get("dialogue") is not None or (ref is not None and idx is None):
            msg = f"{rid}: 지문·대화가 있는 외부 문항 — 대화이거나 parent 문서 산출물을 찾지 못해 이 검사를 돌리지 못함"
            rep.add("qa.doc_ref_resolves", msg)
            rep.add("qa.spans_match_doc", msg)
            rep.add("qa.embedded_context_role", msg)
        elif ref is not None and idx is not None:
            roles, body = idx
            did = ref.get("doc_id") if isinstance(ref, dict) else None
            if ref.get("resolved") is True and did not in roles:
                rep.add(
                    "qa.doc_ref_resolves", f"{rid}: doc_ref.doc_id {did!r} 가 parent 문서에 없음"
                )
            elif ref.get("resolved") is True:
                want = "qa_context" if cm == "embedded" else None
                role = roles[did]
                if (cm == "embedded" and role != want) or (
                    cm == "ref" and role not in ("corpus", None)
                ):
                    rep.add(
                        "qa.embedded_context_role",
                        f"{rid}: context_mode {cm} 인데 문서 doc_role {role!r}",
                    )
                for it in [
                    *r["answer"].get("spans", []),
                    *r["answer"].get("plausible_spans", []),
                    *(r.get("evidence") or []),
                ]:
                    if isinstance(it, dict) and (
                        it.get("start") is not None or it.get("end") is not None
                    ):
                        t = body.get(did, "")
                        s0, e0 = it.get("start"), it.get("end")
                        if not (
                            isinstance(s0, int)
                            and isinstance(e0, int)
                            and 0 <= s0 <= e0 <= len(t)
                            and t[s0:e0] == it.get("text")
                        ):
                            rep.add(
                                "qa.spans_match_doc", f"{rid}: 스팬 [{s0}:{e0}] 가 문서 본문과 다름"
                            )
        parts = meta.get("origin_parts")
        if parts is not None and not (
            isinstance(parts, dict)
            and set(parts) == set(QA_ORIGIN_PARTS)
            and all(v in (*ORIGIN_METHODS, None) for v in parts.values())
        ):
            rep.add("qa.origin_review_shape", f"{rid}: origin_parts {parts!r}")
        src = meta.get("src") or {}
        for f in qa_id_fields:
            name = f.get("field") if isinstance(f, dict) else f
            sub = (
                f.get("subset", "all") if isinstance(f, dict) else "all"
            )  # 판 3: 하위마다 다른 원천 ID 열(bench_items) — 그 하위 기록만
            if sub not in ("all", meta.get("subset")):
                continue
            if name not in src:
                rep.add("qa.source_identity", f"{rid}: metadata.src 에 {name!r} 가 없음")
    order_checks(rows, "id", rep, "qa_record.id_unique", "qa_record.order_by_id")


# ───────────────────────────── 들머리 ─────────────────────────────


def check(
    type_: str, d: Path, *, out: Path | None = None, parents: Mapping[str, list[Path]] | None = None
) -> dict[str, list[str]]:
    """그 타입의 경계 검사 전수. 반환 = 실패한 검사 이름 → 문제(빈 dict = 통과).
    out = 출력 루트(manifest.parents 로 parent 를 찾을 때), parents = 타입 → parent 디렉터리(쓰기 전 postcheck — manifest 가 아직 없음)."""
    rep = Report(BOUNDARY[type_])
    if type_ in ("text_jsonl", "clean_text_jsonl"):
        _check_docs(Path(d), type_, rep)
    elif type_ == "id_registry":
        _check_registry(Path(d), rep)
    elif type_ in ("bench_candidates", "eval_suite"):
        _check_items(Path(d), type_, rep, out, parents)
    elif type_ == "blocklist":
        _check_blocklist(Path(d), rep)
    elif type_ == "training_jsonl":
        _check_training(Path(d), rep, out, parents)
    elif type_ == "qa_jsonl":
        _check_qa(Path(d), rep, out, parents)
    return rep.problems()


def findings(
    type_: str,
    d: Path,
    *,
    out: Path | None,
    error: str,
    item: str | None = None,
    skip: Iterable[str] = (),
    parents: Mapping[str, list[Path]] | None = None,
) -> list[F.Finding]:
    """check 의 결과를 Finding 으로 — item 을 주면 그 이름(precheck 항목)으로, 아니면 검사 이름으로."""
    sk = set(skip)
    res = []
    for name, msgs in check(type_, d, out=out, parents=parents).items():
        if name in sk:
            continue
        res.append(
            F.Finding(
                item or name, error, f"{name}: " + "; ".join(msgs) if item else "; ".join(msgs)
            )
        )
    return res
