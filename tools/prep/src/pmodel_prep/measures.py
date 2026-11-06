# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""measures 이름·꼴(docs/tools/prep.md §17.15) — 이름 끝이 단위(`_docs`·`_chars`·`_places` …). 문서마다 쌓은 `Counter`(`<칸>.<이름>` 키)를 합쳐 만든다.

clean 의 measure 는 합친 Counter + 실행 정보에서 **결정적으로** 만들어지므로 postcheck 가 다시 돌려 같은 함수로 대조한다(시간·메모리·표본 외삽만 빼고).
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from . import hygiene as H
from . import surrogate as S
from .tables import CHAR_MAP_CLASSES, SYMBOL_CATEGORIES
from .typechecks import LABEL_EXCLUDE

NS = "prep."
#: 내보내지 않은 빈 본문 문서의 사유(장부 `prep.ledger.dropped` 의 키 — prep.md §17.15)
DROP_REASONS = ("empty_input_body", "empty_body_after_clean", "hygiene_gate_failed")
CLEAN_NAMES = (
    "flow_docs", "excluded_docs", "ledger", "body_chars", "gate_left_chars", "gate_left_items", "gate_dropped_chars", "control_removed_chars",
    "symbols_removed_chars", "symbols_kept_chars", "pua_mapped_chars", "pua_removed_chars", "pua_removed_top_chars",
    "normalize_reverted_lines", "normalize_forced_lines", "char_map_chars", "jamo_restored_chars", "jamo_unrestored_docs", "tags_removed_items", "entities_unescaped_items",
    "entities_kept_items", "uppercase_angle_items", "surrogate_places", "surrogate_docs", "mask_tag_items", "surrogate_rule",
    "whitespace_fixed_places", "sentence_gaps_inserted_places", "page_roles_pages", "page_info_removed_lines",
    "page_info_removed_chars", "page_parts_unused_chars", "page_joins_places", "tables_by_outcome_tables",
    "table_digit_pages", "source_rules_docs", "regroup_paragraphs", "regroup_excerpt_docs", "overlap_pages",
    "license_docs", "ad_marked_docs", "ad_marking_status", "think_spans", "letter_spaced_lines",
    "spacing_one_syllable_docs", "reserved_docs", "registry_units", "registry_has_source", "pii",
    "memory_mb", "largest_buffer_docs",
)  # fmt: skip
CROSS_NAMES = (
    "cross_input_docs", "cross_input_records", "exact_dup_groups", "exact_dup_docs", "near_dup_pairs", "near_dup_groups",
    "near_dup_docs", "dup_of_reserved_docs", "eval_overlap_records", "eval_overlap_docs", "eval_overlap_spans",
    "eval_overlap_stem_jaccard", "qa_hygiene_records", "labeler_instruction_records", "ad_repeated_lines_docs",
    "ledger", "memory_mb", "largest_buffer_docs",
)  # fmt: skip
#: 파라미터가 있을 때만 나오는 이름 — 없으면 키 자체가 없어 옛 산출물의 measures 가 그대로(D2-0380)
OPTIONAL_CLEAN_NAMES = ("subset",)
COMMON_NAMES = ("sample", "extrapolated_full", "wall_seconds", "peak_rss_mb", "test_knobs")
ALL_NAMES = tuple(
    dict.fromkeys(
        NS + n for n in (*CLEAN_NAMES, *OPTIONAL_CLEAN_NAMES, *CROSS_NAMES, *COMMON_NAMES)
    )
)
#: 시간·메모리·표본 외삽 — 산출물 정체 밖이라 postcheck 가 다시 셈하지 않는 이름
NONDETERMINISTIC = tuple(NS + n for n in (*COMMON_NAMES, "memory_mb"))
CONTROL_KEYS = ("c0", "c1", "fffd", "nonchar", "zero_width", "soft_hyphen", "nul_to_space")
PART_ROLES = (
    "header",
    "footer",
    "page_number",
    "footnote",
    "endnote",
    "margin_note",
    "figure_text",
    "formula_text",
    "unplaced",
)
LINE_KEYS = (
    "page_markers",
    "figure_markers",
    "page_parts_lines",
    "edge_page_number_lines",
    "header_lines",
    "page_number_lines",
    "print_stamp_lines",
)
OUTCOMES = (
    "html_gfm",
    "single_cell_unwrapped",
    "nested_flattened",
    "nested_excluded",
    "form_table",
    "box_gfm",
    "box_flattened",
    "box_kept",
)
ROLES = ("toc", "blank", "references", "cover", "body")
RULE_NAMES = (
    "book", "regroup", "restore_jamo", "pua_family", "header_lines", "page_number_lines", "print_stamp_lines", "math",
    "think_markers", "ad", "mask_tags", "mask_style", "form_field_tags", "doc_license", "commentary_from_qa",
    "context_dependent", "exclude_docs", "page_overlap_list", "table_digit_check", "labeler_instructions", "short_paragraph_chars",
)  # fmt: skip
PER_RULE_KEYS = {
    "regroup": "regroup", "restore_jamo": "restore_jamo", "header_lines": "header_lines", "page_number_lines": "page_number_lines",
    "print_stamp_lines": "print_stamp_lines", "think_markers": "think_markers", "ad": "ad", "mask_tags": "mask_tags",
    "doc_license": "doc_license", "commentary_from_qa": "commentary_from_qa", "context_dependent": "context_dependent",
    "exclude_docs": "exclude_docs", "page_overlap_list": "page_overlap_list", "table_digit_check": "table_digit_check",
    "short_paragraph_chars": "short_paragraph_chars",
}  # fmt: skip


def sub(tot: Counter[str], prefix: str) -> dict[str, int]:
    p = prefix + "."
    return {k[len(p) :]: v for k, v in tot.items() if k.startswith(p)}


def top(tot: Counter[str], prefix: str, n: int = 20) -> list[dict[str, Any]]:
    d = sub(tot, prefix)
    return [{"code": k, "n": v} for k, v in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def quartiles(hist: dict[str, int]) -> list[float] | None:
    n = sum(hist.values())
    if not n:
        return None
    out = []
    for q in (0.25, 0.5, 0.75):
        acc, target = 0, q * n
        for b in range(20):
            acc += hist.get(str(b), 0)
            if acc >= target:
                out.append(round(b / 20, 2))
                break
    return out


def clean_measures(tot: Counter[str], info: dict[str, Any]) -> dict[str, Any]:
    """info: {in_docs, created_regroup, created_commentary, kind, rule_names, pua_family, registry_units, has_source, pii_mask,
    ad_status, same_value, regroup(dict), buffer_max}."""
    n_out = tot["docs.out"]
    created = info["created_regroup"] + info["created_commentary"]
    dropped = {k: tot[f"dropped.{k}"] for k in DROP_REASONS}  # 키 모두 언제나 적음(0 포함)
    n_dropped = sum(dropped.values())
    m: dict[str, Any] = {}
    m["flow_docs"] = {
        "in": info["in_docs"],
        "created_regroup": info["created_regroup"],
        "created_commentary": info["created_commentary"],
        "dropped": n_dropped,
        "out": n_out,
    }
    m["excluded_docs"] = {r: tot[f"excluded.{r}"] for r in LABEL_EXCLUDE}
    led = {"in": info["in_docs"], "created": created, "out": n_out, "dropped": dropped}
    m["ledger"] = {**led, "by_input": {info["kind"]: dict(led)}}
    m["body_chars"] = {"in": tot["body_chars.in"], "out": tot["body_chars.out"]}
    m["gate_left_chars"] = {c: tot[f"gate_chars.{c}"] for c in H.GATE_CLASSES}
    m["gate_left_items"] = {c: tot[f"gate_items.{c}"] for c in H.GATE_CLASSES}
    m["gate_dropped_chars"] = {
        c: tot[f"gate_dropped_chars.{c}"] for c in (*H.GATE_CLASSES, "dialect")
    }
    m["control_removed_chars"] = {k: tot[f"control.{k}"] for k in CONTROL_KEYS}
    m["symbols_removed_chars"] = {
        "total": tot["symbols_removed.total"],
        "by_block": dict(sorted(sub(tot, "symbols_block").items())),
        "by_source_top": top(tot, "symbols_top"),
    }
    m["symbols_kept_chars"] = {c: tot[f"symbols_kept.{c}"] for c in SYMBOL_CATEGORIES}
    fam = list(info["pua_family"])
    m["pua_mapped_chars"] = {f: tot[f"pua_mapped.{f}"] for f in fam}
    m["pua_removed_chars"] = {
        **{f: tot[f"pua_removed.{f}"] for f in fam},
        "unmapped": tot["pua_removed.unmapped"],
    }
    m["pua_removed_top_chars"] = top(tot, "pua_top")
    m["normalize_reverted_lines"] = tot["normalize_reverted_lines"]
    m["normalize_forced_lines"] = tot["normalize_forced_lines"]
    m["char_map_chars"] = {c: tot[f"char_map.{c}"] for c in CHAR_MAP_CLASSES}
    m["jamo_restored_chars"] = tot["jamo_restored"]
    m["jamo_unrestored_docs"] = tot["jamo_unrestored_docs"]
    m["tags_removed_items"] = dict(sorted(sub(tot, "tags_removed").items()))
    m["entities_unescaped_items"] = tot["entities"]
    m["entities_kept_items"] = dict(sorted(sub(tot, "entities_kept").items()))
    m["uppercase_angle_items"] = dict(
        sorted(sub(tot, "uppercase_angle").items(), key=lambda kv: (-kv[1], kv[0]))[:20]
    )
    sp = {
        k: tot[f"surrogate_places.{k}"]
        for k in (
            *S.KINDS,
            "deleted",
            "josa_mismatch",
            "hanja_paren_removed",
            "check_digit_broken",
            "skipped_protected",
        )
    }
    m["surrogate_places"] = sp
    m["surrogate_docs"] = {
        "surrogate": tot["surrogate_docs.surrogate"],
        "court_masked": tot["surrogate_docs.court_masked"],
    }
    m["mask_tag_items"] = dict(sorted(sub(tot, "mask_tag_items").items()))
    m["surrogate_rule"] = {
        "rule": S.RULE,
        "same_value": info["same_value"],
        "check": ["luhn", "resreg"],
    }
    m["whitespace_fixed_places"] = tot["whitespace"]
    m["sentence_gaps_inserted_places"] = tot["gaps"]
    m["page_roles_pages"] = {r: tot[f"page_roles.{r}"] for r in ROLES}
    m["page_info_removed_lines"] = {k: tot[f"removed_lines.{k}"] for k in LINE_KEYS}
    m["page_info_removed_chars"] = {k: tot[f"removed_chars.{k}"] for k in LINE_KEYS}
    m["page_parts_unused_chars"] = {r: tot[f"parts_unused.{r}"] for r in PART_ROLES}
    m["page_joins_places"] = {
        "continues_prev": tot["joins.continues_prev"],
        "hangul_hangul": tot["joins.hangul_hangul"],
    }
    m["tables_by_outcome_tables"] = {k: tot[f"tables_outcome.{k}"] for k in OUTCOMES}
    m["table_digit_pages"] = {
        k: tot[f"table_digit_pages.{k}"]
        for k in ("judged", "table_digit_low", "page_digit_low", "unknown")
    }
    m["source_rules_docs"] = {
        r: tot[f"source_rules_docs.{PER_RULE_KEYS.get(r, r)}"] for r in info["rule_names"]
    }
    rg = info.get("regroup") or Counter()
    m["regroup_paragraphs"] = {
        "grouped": rg.get("regroup_paragraphs.grouped", 0),
        "singles": rg.get("regroup_paragraphs.singles", 0),
    }
    m["regroup_excerpt_docs"] = info["created_regroup"]
    m["overlap_pages"] = tot["overlap_pages"]
    m["license_docs"] = dict(sorted(sub(tot, "license_docs").items()))
    m["ad_marked_docs"] = {"ad": tot["ad_marked.ad"], "ad_strong": tot["ad_marked.ad_strong"]}
    m["ad_marking_status"] = info["ad_status"]
    m["think_spans"] = {
        "marked": tot["think_spans.marked"],
        "unclosed": tot["think_spans.unclosed"],
    }
    m["letter_spaced_lines"] = {
        "total": tot["letter_spaced.lines"],
        "docs": tot["letter_spaced.docs"],
    }
    hist = {k: v for k, v in sub(tot, "spacing_hist").items() if k != "docs"}
    m["spacing_one_syllable_docs"] = {
        "docs": tot["spacing_hist.docs"],
        "hist_0_05": {str(k): hist.get(str(k), 0) for k in range(20)},
        "quartiles": quartiles(hist),
    }
    m["reserved_docs"] = {
        "reserved_doc": tot["reserved_docs.reserved_doc"],
        "reserved_item": tot["reserved_docs.reserved_item"],
    }
    m["registry_units"] = dict(info["registry_units"])
    m["registry_has_source"] = bool(info["has_source"])
    pii = {c: tot[f"pii.{c}"] for c in info["pii_mask"]}
    pii["protected"] = {k: tot[f"pii_protected.{k}"] for k in ("case_number", "statute_citation")}
    m["pii"] = pii
    m["largest_buffer_docs"] = info.get("buffer_max", 0)
    # 부분집합을 켠 실행에만 키가 생김(끄면 measures 가 옛 모양 그대로)
    if info.get("subset") is not None:
        m["subset"] = dict(info["subset"])
    return {NS + k: v for k, v in m.items()}
