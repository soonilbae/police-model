# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·P·T·S)·계약 예외 이름(Fail)
"""타입 경계 검사(types.toml checks ∪ requires) — 입력 clean_text_jsonl·id_registry(prep 의 같은 검사 사본 — 어긋나면 사본 대조 시험)·
training_jsonl·blocklist·tokenizer_line. 산출 binidx 의 검사는 checks.py.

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

from . import textcheck as T
from .artifacts import content_paths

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
)  # clean_text_jsonl.enums.exclude_reason 판 2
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
)  # 앞 다섯 = 판 3 까지, 뒤 다섯 = pbench 계약 판 4(연구용 보존 목록, pbench.md §17.3)
TRAIN_POLICIES = ("exclude_doc", "exclude_item")
REGISTRY_VERSIONS = ("v0", "v0.1", "v1")
REGISTRY_PURPOSES = ("wiring", "study")
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
_ATTR_NAME = re.compile(r"^pmodel__[a-z0-9][a-z0-9-]*__[a-z0-9_]+$")
_DUP = re.compile(r"^sha256:[0-9a-f]{64}$")
#: 차단목록 파생 층 kind 의 닫힌 목록 — types.toml `blocklist.enums.derived_kind` 의 사본(판 2, D2-0230; 시험 MX-10)
DERIVED_KINDS = ("question", "question_answer", "title_answer")
MAX_SAMPLES = 5
#: types.toml 의 `is_a` 사슬 사본(타입 → 바로 위 타입, 판 8 회차 MX — casegen.md §8.1 〔GA3〕). 도구는 pmodel-core 를 의존하지 않으므로
#: 사본으로 들고, 같은지는 단위 시험(tests/test_mix_v8.py)이 types.toml 을 읽어 대조한다.
IS_A = {
    "clean_text_jsonl": "text_jsonl",
    "synthetic_text_jsonl": "text_jsonl",
    "source_chunks": "text_jsonl",
    "clean_qa_jsonl": "qa_jsonl",
    "synthetic_jsonl": "training_jsonl",
    "synthetic_sft_jsonl": "training_jsonl",
    "case_sft_jsonl": "synthetic_sft_jsonl",
    "sft_jsonl": "training_jsonl",
    "sft_rewritten_jsonl": "sft_jsonl",  # 판 9 회차 MX-rw(mix.md §31.5 ①) — respgen 재작성 산출을 human 역할로 받음
    "exam_sft_jsonl": "sft_jsonl",  # 회차 EX3(trainset.md §22.11) — 기출꼴 규칙판(trainset exam)을 human 역할로 받음
    "exam_gen_sft_jsonl": "synthetic_sft_jsonl",  # 회차 EG4(examgen.md §12) — 기출꼴 생성판(trainset exam_gen)을 generated 역할로
    "general_sft_jsonl": "sft_jsonl",  # 회차 G3(mix.md §34.2 ①) — 일반 지시·대화·안전 원천 변환(trainset general)을 human 역할로
    "general_selfgen_jsonl": "general_sft_jsonl",  # 〔2026-12-03 D2-0939〕 respgen 판 3 selfgen(자기 생성 되새김)을 general 역할로 받음 — mix.md §42·types is_a
    "checkpoint_native": "checkpoint_hf",
    "qgen_verified_jsonl": "synthetic_jsonl",  # 판 16 회차 MX-qg(mix.md §55.1) — respgen qverify 검증 문답(mode cpt)을 blend·blend-relevance 의 qa 역할로
    "qgen_sft_jsonl": "training_jsonl",  # 판 16 회차 MX-qg(mix.md §55.2) — respgen qanswer 응답 기록을 swap-plan·swap-apply 의 gen_swap 역할로
}
#: types.toml 에서 requires(상속 포함)에 `response.answer_line_gold` 를 가진 타입 — 생산자가 「마지막 줄 답」 꼴을 보증하므로
#: 혼합의 응답 재작성 꼴 검사(inputs.response_form)에서 면제(trainset.md §22.11 · TS-EX11). 사본 — 시험이 types.toml 과 대조
FORMED_TYPES_V1 = ("exam_sft_jsonl", "exam_gen_sft_jsonl")
#: 생산자 resolved_config 의 `share_tags_known` 이 덧붙임 목록(config sft.mix.police_share_extra_targets)을 받은 타입 —
#: 기존 목록(sft.mix.police_share_targets)이 아니라 덧붙임 목록과 대조(trainset.md §22.11 파라미터 · examgen.md §6)
EXTRA_SHARE_TYPES_V1 = ("exam_sft_jsonl", "exam_gen_sft_jsonl")
#: gen.chunk_sha256 이 조각이 아니라 **원문 문서 학습 뷰**(prepview train) 글 sha256 인 생성 타입(types.toml 주석 — 문서 단위 계보, 회차 EG4).
#: gen.unit_id = 「<문서 id>#<시작>-<끝>」(기출꼴 생성판 — 닻 문장 열쇠) 또는 문서 id. casegen(case_sft_jsonl)은 넣지 않음 — 그 sha 는
#: 자기 판결 뷰(cgtypes JudgmentView) 글이라 prepview 학습 뷰와 다르고, 학습 밖(D2-0634)이라 옛 조각 대조 그대로 둠(mix.md §40.2 ④)
DOC_LINEAGE_TYPES_V1 = ("exam_gen_sft_jsonl",)
#: record.lineage 를 **지문 기록만** 보는 타입(mix.md §34.2 ② · trainset.md §21.8): meta.context.doc_id 가 null 이 아니면 그 문서를 text 계열 부모에서 찾고,
#: null 이면 이 검사 밖(생산자 사후 검사 general.lineage 가 qa_ref.qa_id ∈ 부모 QA 기록을 이미 봄 — 지문 없는 기록의 source_doc_id 는 원천 QA 기록 id).
#: 다른 타입의 규칙은 그대로(모든 기록의 source_doc_id 가 text 계열 부모 문서에 있어야 함)
CONTEXT_LINEAGE_TYPES_V1 = ("general_sft_jsonl",)


def type_in(actual: Any, declared: tuple[str, ...]) -> bool:
    """`actual` 이 `declared` 가운데 하나이거나 그 하위 타입인가."""
    return any(type_is_a(actual, d) for d in declared)


def type_is_a(actual: Any, declared: str) -> bool:
    """`actual` 이 `declared` 와 같거나 그 `is_a` 사슬 아래인가(spine FL-04 와 같은 뜻 — 하위 타입 허용)."""
    seen: set[str] = set()
    t = actual if isinstance(actual, str) else None
    while t is not None and t not in seen:
        if t == declared:
            return True
        seen.add(t)
        t = IS_A.get(t)
    return False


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
    """(샤드 이름, 줄 번호, 줄 바이트). zstd 를 풀지 못하면 ValueError."""
    for f in files:
        with open(f, "rb") as fh:
            data = zstandard.ZstdDecompressor().stream_reader(fh).read()
        for i, raw in enumerate(data.split(b"\n"), 1):
            if raw.strip():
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
    """text_jsonl(clean=False) 또는 clean_text_jsonl(clean=True)의 checks ∪ requires 전수.

    clean_params = 생산자 resolved_config 의 params(pii_mask — pii.masking_applied 의 「masked 키 ⊆ 범주」),
    measures = 생산자 measures(table.box_normalized 의 「남은 블록 수 = Σ kept」)."""
    bag = Bag()
    for msg in shard_layout(d, "documents", allow_sidecars=clean):
        bag.add("layout.documents_shards", msg)
    prev_id: str | None = None
    ids: set[str] = set()
    remaining_boxes = 0
    cats = list((clean_params or {}).get("pii_mask") or [])
    try:
        lines = list(iter_lines(shard_files(d, "documents")))
    except (OSError, zstandard.ZstdError, ValueError) as e:
        bag.add("jsonl.parse_utf8", f"샤드를 풀지 못함: {e}")
        lines = []
    n_docs = 0
    for shard, ln, raw in lines:
        where = f"{shard}:{ln}"
        try:
            r = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            bag.add("jsonl.parse_utf8", f"{where} {e}")
            continue
        n_docs += 1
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
        rid, text, meta = r["id"], r["text"], r["metadata"]
        if rid in ids:
            bag.add("record.id_unique", rid)
        ids.add(rid)
        if prev_id is not None and not prev_id < rid:
            bag.add("record.order_by_id", f"{prev_id} ≥ {rid}")
        prev_id = rid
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
        if (meta.get("render") or {}).get("dialect") == "md-v1" and (
            dp := T.dialect_problems(text)
        ):
            bag.add("dialect.md_v1_syntax", f"{rid}: {dp[0]}")
        if not clean:
            continue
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
        for sp in spans:
            ok = (
                isinstance(sp, dict)
                and isinstance(sp.get("start"), int)
                and isinstance(sp.get("end"), int)
                and 0 <= sp["start"] <= sp["end"] <= len(text)
                and (
                    last_page is None
                    or (isinstance(sp.get("page"), int) and sp["page"] >= last_page)
                )
            )
            if not ok:
                bag.add("page_spans.in_range", f"{rid}: {sp!r}")
            elif sp.get("page_role") not in PAGE_ROLES:
                bag.add("labels.enums", f"{rid}: page_role {sp.get('page_role')!r}")
            if isinstance(sp, dict):
                last_page = sp.get("page")
        remaining_boxes += len(T.box_blocks(text))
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
    if clean:
        outcomes = (measures or {}).get("prep.tables_by_outcome_tables")
        if isinstance(outcomes, Mapping):
            kept_count = outcomes.get("box_kept")
        else:
            kept = ((measures or {}).get("prep.box_tables") or {}).get("kept")
            kept_count = sum(int(v) for v in kept.values()) if isinstance(kept, Mapping) else None
        if type(kept_count) is not int or kept_count < 0:
            bag.add("table.box_normalized", "생산자 measure의 남긴 괘선 표 수가 없거나 정수가 아님")
        elif remaining_boxes != kept_count:
            bag.add(
                "table.box_normalized",
                f"남은 괘선 블록 {remaining_boxes} ≠ 남긴 수 {kept_count}",
            )
        sidecars = sorted(
            {p.parent.name for p in (Path(d) / "attributes").glob("*/shard_*.jsonl.zst")}
        )
        for name in sidecars:
            if not _ATTR_NAME.match(name):
                bag.add("attributes.name_pattern", name)
            sc = [
                json.loads(x)["id"]
                for _s, _l, x in iter_lines(shard_files(Path(d) / "attributes", name))
            ]
            if sc != [json.loads(raw)["id"] for _s, _l, raw in lines]:
                bag.add("attributes.sidecar_alignment", f"{name}: 줄별 id 가 문서와 다름")
    return bag.problems()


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
        lines = list(iter_lines(shard_files(d, "units")))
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


# ───────────────────────────── training_jsonl ─────────────────────────────

TRAIN_META_KEYS = ("source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa")


def training_problems(
    d: Path,
    *,
    reg_units: list[dict[str, Any]] | None,
    lineage_docs: dict[str, dict[str, Any]] | None,
) -> tuple[Problems, list[dict[str, Any]]]:
    """training_jsonl 의 checks ∪ requires → (문제, 레코드). reg_units = 이 산출물의 parent id_registry 단위
    (split.no_registered_units), lineage_docs = text 계열 parent 의 {문서 id: {exclude_reason, doc_role}}(record.lineage)."""
    bag = Bag()
    for msg in shard_layout(d, "records"):
        bag.add("layout.records_shards", msg)
    recs: list[dict[str, Any]] = []
    try:
        lines = list(iter_lines(shard_files(d, "records")))
    except (OSError, zstandard.ZstdError, ValueError) as e:
        bag.add("jsonl.parse_utf8", str(e))
        lines = []
    ex_doc = {u["doc_id"] for u in reg_units or [] if u.get("train_policy") == "exclude_doc"}
    ex_item = {(u["doc_id"], u["item_key"]) for u in reg_units or [] if u.get("kind") == "item"}
    prev = None
    seen: set[str] = set()
    for shard, ln, raw in lines:
        try:
            r = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            bag.add("jsonl.parse_utf8", f"{shard}:{ln} {e}")
            continue
        meta = r.get("meta") if isinstance(r, dict) else None
        if not (
            isinstance(r, dict)
            and isinstance(r.get("id"), str)
            and r["id"]
            and isinstance(r.get("task_name"), str)
            and r["task_name"]
            and isinstance(r.get("messages"), list)
            and r["messages"]
            and isinstance(meta, dict)
            and all(k in meta for k in TRAIN_META_KEYS)
        ):
            bag.add("record.required_fields", f"{shard}:{ln}")
            continue
        recs.append(r)
        if r["id"] in seen:
            bag.add("record.id_unique", r["id"])
        seen.add(r["id"])
        if prev is not None and not prev < r["id"]:
            bag.add("record.order_by_id", f"{prev} ≥ {r['id']}")
        prev = r["id"]
        if not nfc_ok(r):
            bag.add("text.nfc", r["id"])
        roles = [m.get("role") if isinstance(m, dict) else None for m in r["messages"]]
        body = [x for x in roles if x != "system"]
        ok = (
            all(
                isinstance(m, dict) and isinstance(m.get("content"), str) and m["content"]
                for m in r["messages"]
            )
            and all(x in ("system", "user", "assistant") for x in roles)
            and "system" not in roles[1:]
            and body
            and body[-1] == "assistant"
            and all(body[i] != body[i + 1] for i in range(len(body) - 1))
            and body[0] == "user"
        )
        if not ok:
            bag.add("messages.roles", r["id"])
        if reg_units is not None and (
            meta["source_doc_id"] in ex_doc or (meta["source_doc_id"], meta["unit_key"]) in ex_item
        ):
            bag.add(
                "split.no_registered_units",
                f"{r['id']}: ({meta['source_doc_id']}, {meta['unit_key']}) 가 보존 단위",
            )
        if lineage_docs is not None:
            src = lineage_docs.get(meta["source_doc_id"])
            if src is None:
                bag.add(
                    "record.lineage",
                    f"{r['id']}: 원천 문서 {meta['source_doc_id']} 가 parent 에 없음",
                )
            elif src.get("exclude_reason") is not None:
                bag.add(
                    "record.lineage", f"{r['id']}: 원천 문서가 제외 라벨({src['exclude_reason']})"
                )
    if reg_units is None:
        bag.add("split.no_registered_units", "parent 에 id_registry 가 없음")
    if lineage_docs is None:
        bag.add("record.lineage", "parent 에 text 계열 산출물이 없음")
    return bag.problems(), recs


# ───────────────────────────── blocklist ─────────────────────────────


def blocklist_problems(
    d: Path, known_norms: tuple[str, ...]
) -> tuple[Problems, dict[str, Any] | None, list[dict[str, Any]]]:
    """blocklist 의 checks ∪ requires → (문제, blocklist.json, 파생 층 줄)."""
    bag = Bag()
    probs: list[str] = []
    idx: dict[str, list[int]] = {"ids": [], "derived": []}
    for rel in content_paths(d):
        parts = rel.split("/")
        if len(parts) == 1 and parts[0] in ("resolved_config.yaml", "blocklist.json"):
            continue
        if len(parts) == 2 and parts[0] in idx and (m := _SHARD.match(parts[1])):
            idx[parts[0]].append(int(m.group(1)))
            continue
        probs.append(f"모르는 파일: {rel}")
    for k, v in idx.items():
        if sorted(v) != list(range(len(v))):
            probs.append(f"{k} 샤드 번호가 0 부터 빈칸 없이가 아님")
    for p in probs:
        bag.add("layout.blocklist_shards", p)
    head = None
    try:
        head = json.loads((Path(d) / "blocklist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        bag.add("blocklist.header", f"blocklist.json 을 읽지 못함: {e}")
    layers: dict[str, list[dict[str, Any]]] = {}
    for layer, need, order_key in (
        ("ids", ("unit_id", "doc_id", "item_key", "train_policy"), "unit_id"),
        ("derived", ("key", "kind", "item_id"), "key"),
    ):
        rows = []
        try:
            for shard, ln, raw in iter_lines(shard_files(d, layer)):
                try:
                    r = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as e:
                    bag.add("jsonl.parse_utf8", f"{layer}/{shard}:{ln} {e}")
                    continue
                if not (isinstance(r, dict) and all(k in r for k in need)):
                    bag.add("entry.required_fields", f"{layer}/{shard}:{ln}")
                    continue
                if layer == "derived" and (
                    r["kind"] not in DERIVED_KINDS or not _DUP.match(str(r["key"]))
                ):
                    bag.add("entry.required_fields", f"{layer}/{shard}:{ln} kind·key 꼴")
                rows.append(r)
        except (OSError, zstandard.ZstdError, ValueError) as e:
            bag.add("jsonl.parse_utf8", str(e))
        ks = [str(r[order_key]) for r in rows]
        if any(not a < b for a, b in zip(ks, ks[1:], strict=False)):
            bag.add("entry.order_by_key", f"{layer}: {order_key} 오름차순·중복 없음이 아님")
        layers[layer] = rows
    if head is not None:
        need = ("norm_version", "key_rule", "layers", "inputs")
        if not all(k in head for k in need):
            bag.add("blocklist.header", f"키 없음: {[k for k in need if k not in head]}")
        else:
            lay = head["layers"] if isinstance(head["layers"], Mapping) else {}
            for k in ("ids", "derived"):
                if lay.get(k) != len(layers.get(k, [])):
                    bag.add(
                        "blocklist.header",
                        f"layers.{k} {lay.get(k)} ≠ 줄 수 {len(layers.get(k, []))}",
                    )
            if head["norm_version"] not in known_norms:
                bag.add(
                    "blocklist.norm_declared",
                    f"norm_version {head['norm_version']!r} 를 모름(아는 판 {list(known_norms)})",
                )
    return bag.problems(), head, layers.get("derived", [])


# ───────────────────────────── tokenizer_line ─────────────────────────────


def tokenizer_problems(
    d: Path, manifest_line: str | None, tokline: Any
) -> tuple[Problems, dict[str, Any] | None]:
    """tokenizer_line 의 checks — files_present·audit_shape·line_recomputes(ckpt tokline-1 사본으로 다시 계산)."""
    import hashlib  # noqa: PLC0415 — 이 함수에서만

    probs: Problems = []
    try:
        audit = json.loads((Path(d) / "tokenizer-audit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [("tokenizer.audit_shape", f"tokenizer-audit.json 을 읽지 못함: {e}")], None
    miss = [k for k in tokline.AUDIT_KEYS if k not in audit]
    if miss or not audit.get("probes"):
        probs.append(("tokenizer.audit_shape", f"audit 키 없음 {miss} 또는 probe 가 빔"))
    tok = Path(d) / "tokenizer"
    files = (
        ((audit.get("source") or {}).get("files") or {})
        if isinstance(audit.get("source"), Mapping)
        else {}
    )
    for f in tokline.REQUIRED_FILES:
        if not (tok / f).is_file():
            probs.append(("tokenizer.files_present", f"tokenizer/{f} 없음"))
    for f, sha in sorted(files.items()):
        p = tok / f
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != str(sha).removeprefix(
            "sha256:"
        ):
            probs.append(
                (
                    "tokenizer.files_present",
                    f"tokenizer/{f} 가 없거나 sha256 이 audit.source.files 와 다름",
                )
            )
    if not probs:
        try:
            probs += [
                ("tokenizer.line_recomputes", x.split(": ", 1)[-1])
                for x in tokline.recompute_problems(tok, audit, manifest_line)
            ]
        except ImportError as e:
            probs.append(
                (
                    "tokenizer.line_recomputes",
                    f"tokenizers 라이브러리를 불러오지 못해 다시 계산할 수 없음 — {e}",
                )
            )
    return probs, audit
