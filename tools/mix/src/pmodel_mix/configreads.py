# SPDX-License-Identifier: Apache-2.0
"""설정 읽기 장치(mix.md §19.3, 판 7) — 혼합이 맡은 설정 자리의 잎마다 처분이 있는지, 읽는 잎의 값이 받은 파라미터와 같은지.

정본은 tool.toml `[config_reads]` 이다(도구는 실행 때 tool.toml 을 읽지 않음). 아래 `CONFIG_READS` 는 그 표의 **기계적 사본** —
같은지는 `toolspec --check` 와 단위 시험이 본다(다르면 `python -m pmodel_mix toolspec --sync-copies`).

처분 넷: `read`(읽어 집행 — "<명령>:<파라미터>" 하나 또는 목록) · `grid`(실험 격자) · `other`(mix 의 다른 명령 전용) ·
`elsewhere`(혼합 접두 안이지만 다른 도구가 읽음). 처분 열쇠는 잎 경로이거나 그 위 마디 경로 — 마디에 준 처분은 그 아래 잎 전부를 덮고,
`read` 이면 파라미터가 그 마디 값을 통째로 받는다(예: `mix.share_tolerance` → 파라미터 `share_tolerance` 객체).
"""

from __future__ import annotations

import fnmatch
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

KINDS = ("read", "grid", "other", "elsewhere")
#: 값이 「아직 정하지 않음」인 표시(사람 값을 기본값으로 대신하지 않음 — param_value_missing)
PENDING = ("pending",)


@dataclass(frozen=True)
class Finding:
    item: str
    error: str
    message: str


def leaves(d: Any, at: str = "") -> dict[str, Any]:
    """점 경로 잎 → 값(dict 는 재귀, 빈 dict·목록·스칼라는 잎) — spine `config.leaf_values` 와 같은 규칙."""
    if isinstance(d, Mapping) and d:
        out: dict[str, Any] = {}
        for k, v in d.items():
            out.update(leaves(v, f"{at}.{k}" if at else str(k)))
        return out
    return {at: d}


def _ancestors(path: str) -> list[str]:
    parts = path.split(".")
    return [".".join(parts[: i + 1]) for i in range(len(parts))]


def owned(path: str, table: Mapping[str, Any]) -> bool:
    """잎 경로가 혼합 소유 접두(`owned` — `*` 는 한 마디 이름 안의 글자, fnmatch)에 드는가 — 자신이나 위 마디 하나가 맞으면."""
    pats = table["owned"]
    return any(fnmatch.fnmatchcase(a, p) for a in _ancestors(path) for p in pats)


def disposition_of(path: str, table: Mapping[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """잎 경로 → (처분 열쇠, 처분) — 가장 긴(가까운) 마디의 처분. 없으면 None."""
    lv = table["leaves"]
    for a in reversed(_ancestors(path)):
        if a in lv:
            return a, lv[a]
    return None


def kind_of(disp: Mapping[str, Any]) -> str:
    ks = [k for k in KINDS if k in disp]
    return ks[0] if len(ks) == 1 else "invalid"


def reads_of(disp: Mapping[str, Any]) -> list[tuple[str, str]]:
    """처분 `read` → [(명령, 파라미터)]."""
    v = disp.get("read")
    vals = [v] if isinstance(v, str) else list(v or [])
    return [tuple(x.split(":", 1)) for x in vals]  # type: ignore[misc]


def get_path(cfg: Mapping[str, Any], dotted: str) -> tuple[bool, Any]:
    cur: Any = cfg
    for k in dotted.split("."):
        if not isinstance(cur, Mapping) or k not in cur:
            return False, None
        cur = cur[k]
    return True, cur


def table_problems(table: Mapping[str, Any]) -> list[str]:
    """선언 자체의 모양 — 처분 하나씩, read 꼴 "<명령>:<파라미터>", 처분 열쇠가 소유 접두 안."""
    probs = []
    for key, disp in table["leaves"].items():
        if kind_of(disp) == "invalid":
            probs.append(f"{key}: 처분은 {KINDS} 가운데 정확히 하나")
        if not owned(key, table):
            probs.append(f"{key}: 소유 접두(owned) 밖의 처분")
        for r in reads_of(disp) if "read" in disp else []:
            if len(r) != 2 or not all(r):
                probs.append(f'{key}: read 꼴은 "<명령>:<파라미터>"')
    return probs


def check(
    views: Mapping[str, Any | None],
    params: Mapping[str, Any],
    defaults: Mapping[str, Any],
    command: str,
    table: Mapping[str, Any],
) -> tuple[list[Finding], dict[str, int]]:
    """precheck `config.owned_keys_read`(§19.3 ②) — (실패, 처분별 잎 수 {read, grid, other, elsewhere, unread}).

    `views` = 보기 파라미터 이름 → 받은 부분 트리(없으면 None — 실패), `params` = 이 명령이 받은 파라미터(값), `defaults` = 그 파라미터의 기본값
    (설정에 아직 없는 잎을 처분이 가리킬 때 — 파라미터가 기본값 그대로여야 함). 값 비교는 이 명령의 `read` 처분만."""
    f: list[Finding] = []
    vmap = table["views"]
    cfg: dict[str, Any] = {}
    for pname, top in vmap.items():
        v = views.get(pname)
        if v is None:
            f.append(
                Finding(
                    "config.owned_keys_read",
                    "param_invalid",
                    f"보기 파라미터 {pname}(설정 {top} 부분 트리)를 받지 못함 — 레시피가 params_from_config 로 {pname}: {top} 를 넘겨야 함(mix.md §19.3 ③)",
                )
            )
            continue
        cfg[top] = v
    counts = dict.fromkeys((*KINDS, "unread"), 0)
    for path in sorted(leaves(cfg)):
        if not path or not owned(path, table):
            continue
        d = disposition_of(path, table)
        if d is None:
            counts["unread"] += 1
            f.append(
                Finding(
                    "config.owned_keys_read",
                    "config_key_unread",
                    f"설정 `{path}` 는 혼합 단계가 맡은 자리인데 이 판의 mix 가 읽지 않음([config_reads] 에 처분 없음)",
                )
            )
            continue
        k = kind_of(d[1])
        counts[k if k in counts else "unread"] += 1
    for key, disp in sorted(table["leaves"].items()):
        for cmd, pname in reads_of(disp) if "read" in disp else []:
            if cmd != command:
                continue
            present, val = get_path(cfg, key)
            got = params.get(pname)
            top = key.split(".", 1)[0]
            if top not in cfg:
                continue  # 보기를 받지 못함 — 위에서 이미 실패
            if not present:
                if got != defaults.get(pname):
                    f.append(
                        Finding(
                            "config.owned_keys_read",
                            "config_value_mismatch",
                            f"레시피가 {pname} 에 설정 `{key}` 와 다른 값을 넘김(설정에 그 키가 없음 · 받은 값 {got!r})",
                        )
                    )
                continue
            if _norm(val) != _norm(got):
                f.append(
                    Finding(
                        "config.owned_keys_read",
                        "config_value_mismatch",
                        f"레시피가 {pname} 에 설정 `{key}` 와 다른 값을 넘김(설정 {val!r} · 받은 값 {got!r})",
                    )
                )
    return f, counts


def _norm(v: Any) -> Any:
    """값 비교 — 정수·실수 표기 차이(25 vs 25.0)는 같은 값, bool 은 수가 아님."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, Mapping):
        return {str(k): _norm(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    return v


# ── 생성된 사본(손으로 고치지 않는다 — toolspec --sync-copies) ─────────────────
CONFIG_READS: dict[str, Any] = {
    "owned": [
        "mix",
        "replay",
        "sft.mix",
        "sft.general_*",
        "cpt.replay_ratio*",
        "cpt.epochs_*",
        "cpt.instruction_mix_*",
        "cpt.anneal_share",
        "cpt.budget_tokens",
        "cpt.kci_gate",
        "cpt.precedent_low_relevance_*",
        "cpt.relevance_pilot",
        "cpt.qa_type_caps",
        "cpt.qa_answer_render",
        "cpt.closed_book_qa",
        "synth.rephrase_*",
        "synth.qa_share_unit",
        "synth.domain_doc_qa.cpt_forms_*",
        "synth.domain_doc_qa.explanatory_max_share",
        "rl.external_preference",
        "rl.mix",
        "qa.context_to_cpt",
        "qa.knowledge_dialog_reference_loss",
        "experiments.arm_params"
    ],
    "views": {
        "cfg_mix": "mix",
        "cfg_replay": "replay",
        "cfg_sft": "sft",
        "cfg_cpt": "cpt",
        "cfg_synth": "synth",
        "cfg_rl": "rl",
        "cfg_qa": "qa",
        "cfg_experiments": "experiments"
    },
    "leaves": {
        "mix.excluded_sources": {
            "read": [
                "cpt:excluded_sources",
                "count:excluded_sources",
                "sft:excluded_sources",
                "sft-instruct-start:excluded_sources",
                "blend:excluded_sources",
                "blend-relevance:excluded_sources",
                "rl:excluded_sources"
            ]
        },
        "mix.title_answer_alert_share": {
            "read": "cpt:title_answer_alert_share"
        },
        "mix.compare_doc_sample_share": {
            "other": "cpt"
        },
        "mix.compare_doc_sample_seed": {
            "other": "cpt"
        },
        "mix.share_tolerance": {
            "read": [
                "sft:share_tolerance",
                "sft-instruct-start:share_tolerance",
                "blend:share_tolerance",
                "blend-relevance:share_tolerance",
                "sft-overlay:share_tolerance"
            ]
        },
        "mix.sft_total_records": {
            "read": "sft:sft_total_records"
        },
        "mix.sft_max_repeats": {
            "read": [
                "sft:sft_max_repeats",
                "sft-instruct-start:sft_max_repeats"
            ]
        },
        "mix.seed": {
            "read": [
                "sft:seed",
                "sft-instruct-start:seed",
                "blend:seed",
                "blend-relevance:seed",
                "rl:seed",
                "sft-overlay:seed"
            ]
        },
        "replay.ccl_train_allowed": {
            "elsewhere": "prep"
        },
        "replay.augmentation_types_allowed": {
            "elsewhere": "ingest"
        },
        "replay.channel_ratio": {
            "read": [
                "blend:channel_ratio",
                "blend-relevance:channel_ratio"
            ]
        },
        "replay.empty_channel": {
            "read": [
                "blend:empty_channel",
                "blend-relevance:empty_channel"
            ]
        },
        "replay.genre_caps": {
            "read": [
                "blend:genre_caps",
                "blend-relevance:genre_caps"
            ]
        },
        "replay.aihub121_council_max_share": {
            "read": [
                "blend:council_max_share",
                "blend-relevance:council_max_share"
            ]
        },
        "replay.english_channel": {
            "read": [
                "blend:english_channel",
                "blend-relevance:english_channel"
            ]
        },
        "replay.channel_sources": {
            "read": [
                "blend:channel_sources",
                "blend-relevance:channel_sources"
            ]
        },
        "sft.general_ratio": {
            "read": "sft:general_ratio"
        },
        "sft.general_sources": {
            "read": [
                "sft:general_sources",
                "sft-instruct-start:general_sources"
            ]
        },
        "sft.general_safety": {
            "read": [
                "sft:general_safety",
                "sft-instruct-start:general_safety"
            ]
        },
        "sft.general_safety_sources": {
            "read": [
                "sft:general_safety_sources",
                "sft-instruct-start:general_safety_sources"
            ]
        },
        "sft.mix.denominator": {
            "read": [
                "sft:denominator",
                "sft-instruct-start:denominator"
            ]
        },
        "sft.mix.long_response_max_tokens": {
            "read": [
                "sft:long_response_max_tokens",
                "sft-instruct-start:long_response_max_tokens"
            ]
        },
        "sft.mix.police_share_min": {
            "read": "sft:police_share_min"
        },
        "sft.mix.police_share_targets": {
            "read": [
                "sft:police_share_targets",
                "sft-instruct-start:police_share_targets"
            ]
        },
        "sft.mix.instruct_start_police_share_min": {
            "read": "sft-instruct-start:police_share_min"
        },
        "sft.mix.instruct_start_general_ratio": {
            "read": "sft-instruct-start:general_ratio"
        },
        "sft.mix.police_share_extra_targets": {
            "read": [
                "sft:police_share_extra",
                "sft-instruct-start:police_share_extra"
            ]
        },
        "sft.mix.police_statute_ids_path": {
            "read": [
                "sft:police_statute_ids_path",
                "sft-instruct-start:police_statute_ids_path"
            ]
        },
        "sft.mix.police_statute_ids_sha256": {
            "read": [
                "sft:police_statute_ids_sha256",
                "sft-instruct-start:police_statute_ids_sha256"
            ]
        },
        "sft.mix.generated_share_max": {
            "read": [
                "sft:generated_share_max",
                "sft-instruct-start:generated_share_max"
            ]
        },
        "sft.mix.domain_reading_max": {
            "read": [
                "sft:domain_reading_max",
                "sft-instruct-start:domain_reading_max"
            ]
        },
        "sft.mix.admin_doc_reading_max": {
            "read": [
                "sft:admin_doc_reading_max",
                "sft-instruct-start:admin_doc_reading_max"
            ]
        },
        "sft.mix.news_mrc_share": {
            "read": [
                "sft:news_mrc_share",
                "sft-instruct-start:news_mrc_share"
            ]
        },
        "sft.mix.cpt_qa_overlap": {
            "read": [
                "sft:cpt_qa_overlap",
                "sft-instruct-start:cpt_qa_overlap"
            ]
        },
        "sft.mix.safety_refuse_share": {
            "read": [
                "sft:safety_refuse_share",
                "sft-instruct-start:safety_refuse_share"
            ]
        },
        "sft.mix.domain_sources": {
            "read": [
                "sft:domain_sources",
                "sft-instruct-start:domain_sources"
            ]
        },
        "sft.mix.general_source_caps": {
            "read": [
                "sft:general_source_caps",
                "sft-instruct-start:general_source_caps"
            ]
        },
        "sft.mix.excluded_tasks": {
            "read": [
                "sft:excluded_tasks",
                "sft-instruct-start:excluded_tasks"
            ]
        },
        "sft.mix.drop_foreign_script": {
            "read": [
                "sft:drop_foreign_script",
                "sft-instruct-start:drop_foreign_script",
                "sft-overlay:drop_foreign_script"
            ]
        },
        "sft.mix.drop_span_answer_not_in_rationale": {
            "read": [
                "sft:drop_span_answer_not_in_rationale",
                "sft-instruct-start:drop_span_answer_not_in_rationale",
                "sft-overlay:drop_span_answer_not_in_rationale"
            ]
        },
        "sft.mix.addenda_question_sources": {
            "read": [
                "sft:addenda_question_sources",
                "sft-instruct-start:addenda_question_sources"
            ]
        },
        "cpt.budget_tokens": {
            "read": [
                "blend:budget_tokens",
                "blend-relevance:budget_tokens"
            ]
        },
        "cpt.replay_ratio": {
            "read": [
                "blend:replay_ratio",
                "blend-relevance:replay_ratio"
            ]
        },
        "cpt.replay_ratio_probe": {
            "grid": "B2 되새김 비율 탐침 — 갈래 run 이 experiments.arm_params 로 replay_ratio 에 한 점씩"
        },
        "cpt.epochs_max": {
            "read": "blend:epochs_max"
        },
        "cpt.epochs_group": {
            "read": "blend:epochs_group"
        },
        "cpt.instruction_mix_status": {
            "read": [
                "blend:instruction_mix_status",
                "blend-relevance:instruction_mix_status"
            ]
        },
        "cpt.instruction_mix_placement": {
            "read": [
                "blend:instruction_mix_placement",
                "blend-relevance:instruction_mix_placement"
            ]
        },
        "cpt.instruction_mix_placement_probe": {
            "grid": "A13 문답 위치 탐침 — 갈래 run 이 instruction_mix_placement 에 한 점씩"
        },
        "cpt.instruction_mix_per_1k_source_tokens": {
            "read": [
                "blend:instruction_mix_per_1k",
                "blend-relevance:instruction_mix_per_1k"
            ]
        },
        "cpt.instruction_mix_distinct_per_occurrence": {
            "read": [
                "blend:instruction_mix_distinct_per_occurrence",
                "blend-relevance:instruction_mix_distinct_per_occurrence"
            ]
        },
        "cpt.instruction_mix_max_repeats": {
            "read": [
                "blend:instruction_mix_max_repeats",
                "blend-relevance:instruction_mix_max_repeats"
            ]
        },
        "cpt.instruction_mix_attach_to_rephrase": {
            "read": [
                "blend:instruction_mix_attach_to_rephrase",
                "blend-relevance:instruction_mix_attach_to_rephrase"
            ]
        },
        "cpt.instruction_mix_probe": {
            "grid": "A13 문답 양 탐침 — 갈래 run 이 instruction_mix_per_1k 에 한 점씩"
        },
        "cpt.instruction_mix_denominator": {
            "read": [
                "blend:instruction_mix_denominator",
                "blend-relevance:instruction_mix_denominator"
            ]
        },
        "cpt.anneal_share": {
            "read": [
                "blend:anneal_share",
                "blend-relevance:anneal_share"
            ]
        },
        "cpt.kci_gate": {
            "read": [
                "blend:kci_gate",
                "blend-relevance:kci_gate"
            ]
        },
        "cpt.qa_answer_render": {
            "read": [
                "blend:qa_answer_render",
                "blend-relevance:qa_answer_render"
            ]
        },
        "cpt.qa_type_caps": {
            "read": [
                "blend:qa_type_caps",
                "blend-relevance:qa_type_caps"
            ]
        },
        "cpt.precedent_low_relevance_max_share": {
            "read": [
                "blend:precedent_low_relevance_max_share",
                "blend-relevance:precedent_low_relevance_max_share"
            ]
        },
        "cpt.closed_book_qa": {
            "read": [
                "blend:closed_book_qa",
                "blend-relevance:closed_book_qa"
            ]
        },
        "cpt.relevance_pilot.relevance": {
            "read": "blend-relevance:relevance"
        },
        "cpt.relevance_pilot.cross_source_judgments": {
            "read": "blend-relevance:cross_source_judgments"
        },
        "cpt.relevance_pilot.anneal_qa_share": {
            "read": "blend-relevance:anneal_qa_share"
        },
        "cpt.relevance_pilot.qa_form_group_caps": {
            "read": "blend-relevance:qa_form_group_caps"
        },
        "cpt.relevance_pilot.doc_sample_share": {
            "read": "blend-relevance:doc_sample_share"
        },
        "cpt.relevance_pilot.blend_ready": {
            "elsewhere": "recipe"
        },
        "cpt.relevance_pilot.lr_peak": {
            "elsewhere": "cpt"
        },
        "cpt.relevance_pilot.decay_floor": {
            "elsewhere": "cpt"
        },
        "synth.rephrase_replace_repeat_share.core": {
            "read": [
                "blend:rephrase_replace_repeat_share",
                "blend-relevance:rephrase_replace_repeat_share"
            ]
        },
        "synth.rephrase_compare_share": {
            "grid": "A23 「전부 대체」 갈래(쉼 — 재서술 몫 0 인 동안 돌지 않음)"
        },
        "synth.rephrase_epoch_assignment": {
            "read": [
                "blend:rephrase_epoch_assignment",
                "blend-relevance:rephrase_epoch_assignment"
            ]
        },
        "synth.rephrase_min_original_occurrences": {
            "read": [
                "blend:rephrase_min_original_occurrences",
                "blend-relevance:rephrase_min_original_occurrences"
            ]
        },
        "synth.domain_doc_qa.cpt_forms_removed": {
            "read": [
                "blend:cpt_forms_removed",
                "blend-relevance:cpt_forms_removed"
            ]
        },
        "synth.domain_doc_qa.cpt_forms_start_share_zero": {
            "read": [
                "blend:cpt_forms_start_share_zero",
                "blend-relevance:cpt_forms_start_share_zero"
            ]
        },
        "synth.domain_doc_qa.explanatory_max_share": {
            "read": [
                "sft:explanatory_max_share",
                "sft-instruct-start:explanatory_max_share"
            ]
        },
        "synth.qa_share_unit": {
            "read": [
                "blend:qa_share_unit",
                "blend-relevance:qa_share_unit"
            ]
        },
        "rl.external_preference.max_share": {
            "read": "rl:external_preference_max_share"
        },
        "rl.external_preference.thinking_span_in_loss": {
            "read": "rl:thinking_span_in_loss"
        },
        "rl.mix.max_tasks_per_exposure_key": {
            "read": "rl:max_tasks_per_exposure_key"
        },
        "qa.context_to_cpt": {
            "read": [
                "cpt:context_to_cpt",
                "count:context_to_cpt",
                "blend:context_to_cpt",
                "blend-relevance:context_to_cpt"
            ]
        },
        "qa.knowledge_dialog_reference_loss": {
            "read": [
                "sft:knowledge_dialog_reference_loss",
                "sft-instruct-start:knowledge_dialog_reference_loss"
            ]
        },
        "experiments.arm_params": {
            "grid": "갈래 덮어쓰기 자리(§19.3 ⑤) — 갈래 run 이 파라미터 arm 과 함께 그 잎을 파라미터로 배선(blend, M2)"
        }
    }
}  # GENERATED
