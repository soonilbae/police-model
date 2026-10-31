# SPDX-License-Identifier: Apache-2.0
"""계약 판 7 의 기대값 — `docs/tools/ingest.md` §12(정본 문안)·`docs/tools/spine.md` §4 R4~R9 를 시험 쪽에 옮겨 적은 것.

구현 코드(pmodel_core·pmodel_ingest)를 보고 맞춘 값이 아니다. 선언(types.toml·tool.toml·sources.toml)이 4b 에서 이 값과 같아져야
하고, 같아지기 전까지 그 대조 시험은 「미구현」으로 실패한다. 오라클 음성 대조는 이 사본(contract_v7_spec)으로 지금도 돈다.
"""

from __future__ import annotations

import copy
import tomllib
from pathlib import Path
from typing import Any

from pmodel_testing import qa_oracle as O  # noqa: N812 — 시험 쪽 관례(O = 오라클)

# §12.7 — 기존 7개 뒤에 이 순서로(「위 순서로 끝에 붙임」)
RIGHT_ACTIONS_V6 = (
    "download",
    "store",
    "train",
    "evaluate",
    "rag_index",
    "serve_output",
    "distribute",
)
RIGHT_ACTIONS_V7 = (*RIGHT_ACTIONS_V6, "serve_passage", "cross_border_process", "release_weights")
# D2-0112 ①: serve_passage = poc_only 는 이 셋, 그 밖은 적히지 않음(= deny)
SERVE_PASSAGE_POC_ONLY = ("law", "precedent", "admrul")
# §12.2
PROVENANCE_CLASSES_V7 = (
    "human",
    "derived",
    "synthetic",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "unknown",
    "machine_noise",
    "mixed",
)
MANIFEST_RULES_VERSION_V7 = 7
CONTRACT_VERSION_V7 = 7
# §12.3
SOURCE_PASSTHROUGH_V7 = (
    "attachments",
    "join",
    "origin_method",
    "origin_model",
    "qa_id_fields",
    "out_of_scope_subsets",
    "review",
    "origin_parts",
    "third_party_excerpt",
    "register_only_subsets",
    "split_index",
    "meta_index",  # H15 ingest §13.4 ①·spine.md §4 R5
    "language_index",  # ingest 판 11 §16.4·§16.10 ①
    "language_script_subsets",  # ingest 판 12 §17.5·§17.11
    "record_exclusions",  # ingest 판 15 §21.1
)

# §12.1 닫힌 목록
ORIGIN_METHOD_V7 = [
    "human",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "unknown",
    "machine_noise",
]
ENUMS_ADDED = {
    "review_level": ["none", "sampled", "full"],
    "review_by": ["expert", "crowd", "unknown"],
    "message_role": ["user", "assistant", "system", "other"],
    "origin_part": ["question", "answer", "summary", "context", "reference"],
}
KIND_SHAPE_DIALOGUE = ["dialogue.messages"]
QA_CHECKS_ADDED = ["qa.origin_review_shape"]
TEXT_CHECKS_ADDED = ["metadata.origin_if_present"]
RAW_ENUM_ADDED = "register_only"  # raw_files enums triage_flags·exclude_reason(§12.1 끝)

# §12.1 record 문자열 diff — 판 6 의 뒷부분을 판 7 로
_V6_TAIL = (
    "doc_ref{doc_id, src_key, src_value, resolved} | null, group_id, metadata{subset, src{…원천 필드 그대로}, src_split, "
    "src_item_id, origin_method, origin_model, raw_file_id, raw_sha256, offset_method}"
)
_V7_TAIL = (
    "doc_ref{doc_id, src_key, src_value, resolved} | null, "
    "dialogue{conversation_id, messages[{pos, session, turn, speaker, role, text, src_id, "
    "refs[{doc_id, text, src_field, third_party}]}]} | null, "
    "review{level, by, coverage[]}, "
    "group_id, metadata{subset, src{…원천 필드 그대로}, src_split, src_item_id, origin_method, origin_model, "
    "origin_parts{question, answer, summary, context, reference}, third_party_excerpt[], raw_file_id, raw_sha256, offset_method}"
)

# §12.9 tool.toml
TOOL_PARAMS_ADDED = (
    "sample",
    "register_only",
    "register_only_subsets",
    "review",
    "origin_parts",
    "third_party_excerpt",
    "split_index",
)
TOOL_POSTCHECKS_ADDED = {
    "text": (
        "ingest.provenance_derivation",
        "ingest.ledger_closure",
        "ingest.embedded_context_recheck",
    ),
    "qa": ("ingest.provenance_derivation", "ingest.ledger_closure", "ingest.origin_parts_rule"),
    "raw": ("ingest.ledger_closure",),
}
TOOL_MEASURES_ADDED = (
    "ingest.ledger",
    "ingest.sample",
    "ingest.extrapolated_full",
    "ingest.peak_rss_mb",
    "ingest.records_register_only_excluded",
    "ingest.qa_by_origin",
    "ingest.qa_dialogue_messages",
    "ingest.qa_messages_by_role",
    "ingest.qa_role_unmapped",
)
TOOL_ERRORS_ADDED = ("split_index_changed",)
SPINE_ERRORS_ADDED = ("input_is_sample",)  # spine 공용 오류(§12.4, R7) — class input, exit 2


def v7_record_string(v6_record: str) -> str:
    """types.toml 의 판 6 record 문자열에 §12.1 diff 를 적용. 이미 판 7 이면 그대로."""
    if "dialogue{" in v6_record:
        return v6_record
    assert _V6_TAIL in v6_record, (
        "types.toml qa_jsonl record 가 판 6 모양도 판 7 모양도 아님 — 이 사본을 계약과 다시 맞춘다"
    )
    return v6_record.replace(_V6_TAIL, _V7_TAIL)


def contract_v7_spec(types_toml: Path) -> dict[str, Any]:
    """오라클 입력 모양(qa_oracle.load_spec)의 판 7 사본 — 지금 types.toml 위에 §12.1 의 바뀌는 곳만 얹음."""
    spec = copy.deepcopy(O.load_spec(types_toml))
    with open(types_toml, "rb") as f:
        rec = tomllib.load(f)["types"]["qa_jsonl"]["record"]
    spec["shape"] = O.parse_record_shape(v7_record_string(rec))
    en = spec["enums"]
    if "dialogue" not in en["kind"]:
        en["kind"] = [*en["kind"], "dialogue"]
    en["origin_method"] = list(ORIGIN_METHOD_V7)
    for k, v in ENUMS_ADDED.items():
        en[k] = list(v)
    spec["kind_shape"] = {**spec["kind_shape"], "dialogue": list(KIND_SHAPE_DIALOGUE)}
    spec["checks"] = [*spec["checks"], *(c for c in QA_CHECKS_ADDED if c not in spec["checks"])]
    return spec


def shape_signature(shape: dict[str, Any]) -> Any:
    """parse_record_shape 결과를 비교용으로(키 순서·nullable 집합·열린 객체 표시)."""
    if shape is None:
        return None
    if "list" in shape:
        return ("list", shape_signature(shape["list"]))
    return (
        "obj",
        tuple((k, shape_signature(v)) for k, v in shape["obj"].items()),
        shape["open"],
        tuple(sorted(shape["nullable"])),
    )
