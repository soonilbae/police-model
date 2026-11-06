# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806 — 모듈 한 글자 별칭(S·T·J·O·P)·계약 오류 이름(TextInInput)·판정 표의 원자 이름
"""사전 등록 문서(docs/tools/verdict.md §4) — 틀 `PREREG_TEMPLATE_V1` 을 값으로 채워 `prereg.md`(사람이 읽음) + `prereg.json`(기계가 읽음)을 만든다.

빈 칸이 하나라도 있으면 산출하지 않는다(`prereg_incomplete`). 문항 글은 어디에도 없다 — 문항 id 목록과 그 sha256 만.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import fakegen
from . import judge as J
from . import oc as O
from . import plan as P
from . import stats as S
from .params import VerdictParams

TEMPLATE_VERSION = "PREREG_TEMPLATE_V1"
ITEM_TITLES = (
    "시험 ID",
    "분할",
    "판정식",
    "주 검정·민감도",
    "파일럿 크기 식",
    "과목별 하위 점수",
    "작동특성",
    "문항 카드 규칙",
    "렌더·채점",
    "접근 통제",
    "사후 검정력·재측정 금지",
    "가짜 자료로 돌린 판정",
    "분석 코드 고정",
    "외부 통계 검토",
    "변경 기록",
    "사람 서명 자리",
)
SIGNATURE_LINE = "서명 = 이 산출물의 `pmodel decide` 승인 결정(결정 번호·승인자·날짜). `pmodel show <이 산출물>` 이 보임"
PROFESSIONAL_REVIEW_LINE = "서명 결정의 근거 문장에 검토자·날짜 또는 「검토자 없음 — 내부 재계산만」 을 적는다(계획 P3, D2-0118 ①)"
ACCESS_LINES = [
    "gate_once·final_heldout 은 봉인되어 spine 이 판정 단계에서만 연다",
    "판정 전에 차이를 계산하지 않는다",
    "봉인 문항을 외부 API 로 보내지 않는다",
    "평문 금지 범위: 논문 본문·부록·발표·공개 저장소·프롬프트 예시",
]
POWER_LINES = [
    "판정 뒤 사후 검정력을 보고하지 않는다(Card 2020)",
    "판정 시험 결과를 보고 바꾼 모델은 같은 시험으로 다시 재지 않는다",
]
RENDER_LINES = ["파싱 실패·거절·잘림·동점 = 오답"]
CARD_LINES = [
    "감사 오류 유형: 정답 열쇠 · 문항 결함 · 시점 지남(pbench.md §18.5)",
    "열쇠 수정은 결과를 보기 전에, 양쪽에 똑같이",
    "오염 민감도 세 열: 전체 / 시점 분리 / 탐침 양성 제외 — 가중은 고정(D2-0128 ③·D2-0384 A5)",
]
VALIDITY_RULES = {
    "cluster_vs_item": "묶음 구간과 문항 구간의 판단(+ / 0 / −)이 합산 또는 어느 과제에서든 다르면 판단 불가",
    "time_split_sign_flip": "시점 분리 열의 구간이 전체 점 추정과 반대편에서 0 을 배제하면 판단 불가(칸이 있을 때만)",
    "polarity_gap": "기출 긍정형·부정형 차 — 보고만(문턱 없음)",
    "seed_disagree": "시드마다 따로 낸 판정이 다르면 판단 불가",
}
DECISION_ORDER = [
    "⓪-a 타당도 검사 실패 → 판단 불가",
    "⓪-b 안전장치는 판정 시험 앞 단계의 게이트가 봄 — 봉인을 여는 단계가 그 승인된 산출물을 입력으로 받으므로 여기 오면 통과",
    "⓪-c 시드마다 따로 낸 판정이 다름 → 판단 불가",
    "① 중단 = 마지막 지점 합산 Δ 구간 상한 < 중단 문턱 그리고 추세가 양이 아님",
    "② 악화 = 어느 과제든 Δ_t 구간 상한 < 0",
    "③ GO = 합산 Δ 구간 하한 > 0 그리고 정답 BPB 점추정이 개선 방향",
    "④ 그 밖 판단 불가",
]


def pilot_size_formula(p: VerdictParams) -> dict[str, Any]:
    now = None
    if p.cpt_budget_tokens is None:
        note = "본 예산 미정 — 2차 사전 등록에서 값"
    else:
        now = max(p.pilot_tokens, int(p.cpt_budget_tokens * p.pilot_budget_share))
        note = "지금 값 계산됨"
    return {
        "formula": "max(stop_rule.pilot_tokens, cpt.budget_tokens × stop_rule.pilot_budget_share)",
        "pilot_tokens": p.pilot_tokens,
        "pilot_budget_share": p.pilot_budget_share,
        "cpt_budget_tokens": p.cpt_budget_tokens,
        "pilot_tokens_now": now,
        "note": note,
        "pilot_seeds": p.pilot_seeds,
        "learning_curve_checkpoints": list(p.learning_curve_checkpoints),
        "pilot_share_alert_max": p.pilot_share_alert_max,
    }


def dryrun(
    p: VerdictParams, gate_view: Mapping[str, Mapping[str, list[str]]], holdout_cid: str
) -> dict[str, Any]:
    """가짜 자료(효과 0)로 `judge` 와 같은 코드를 끝까지 돌린 판정."""
    spec = P.spec_from_params(p)
    sc = fakegen.fake_scores(
        gate_view,
        seeds=p.pilot_seeds,
        checkpoints=spec.checkpoints,
        seed=fakegen.fake_seed(holdout_cid),
    )
    rec = J.run_judgement(
        sc["gate"],
        sc["curve"],
        sc["bpb"],
        spec,
        prereg_id=f"dryrun:{holdout_cid}",
        test_id="dryrun",
    )
    return {
        "outcome": rec["outcome"],
        "path": rec["path"],
        "cell": rec["cell"],
        "delta": rec["delta"],
        "ci_low": rec["ci_low"],
        "ci_high": rec["ci_high"],
        "seed_agree": rec["seed_agree"],
        "trend_positive": rec["trend"]["positive"],
        "validity_failed": rec["validity"]["failed"],
        "n_boot": rec["n_boot"],
        "scores_seed": fakegen.fake_seed(holdout_cid),
        "assumption": "효과 0 가짜 점수(B0·B1 모두 Bernoulli 0.5) — 개발 평가 몫은 판정 몫과 같은 묶음 구조를 dev: 이름으로 한 벌 더",
        "sentence": rec["sentence"],
    }


def oc_summary(oc: Mapping[str, Any], oc_cid: str) -> dict[str, Any]:
    return {
        "oc_table_content_id": oc_cid,
        "false_worse": oc["false_worse"],
        "audit_demotion": oc["audit_demotion"],
        "false_go": oc["false_go"],
        "false_stop": oc["false_stop"],
        "reps": oc["reps"],
        "mcse_max": oc["mcse_max"],
        "fastpath_agreement": oc["fastpath_agreement"],
        "scenario_rows": len(oc["scenarios"]),
        "assumptions_grid": oc["assumptions_grid"],
    }


def build(
    p: VerdictParams,
    *,
    id_lists: Mapping[str, Any],
    gate_view: Mapping[str, Mapping[str, list[str]]],
    registry: Mapping[str, Any],
    holdout_cid: str,
    oc: Mapping[str, Any],
    oc_cid: str,
    fresh_modules: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """prereg.json 본문. fresh_modules 가 없으면 지금 설치된 분석 모듈에서 셈."""
    mods = fresh_modules if fresh_modules is not None else P.analysis_modules()
    code_sha = P.analysis_code_sha256(mods)
    snap = P.config_snapshot(p)
    gate = id_lists["gate_once"]
    items: list[dict[str, Any]] = [
        {
            "no": 1,
            "heading": ITEM_TITLES[0],
            "value": {
                "gate_once": {
                    "sha256": gate["sha256"],
                    "items_by_task": gate["items_by_task"],
                    "groups_by_task": gate["groups_count_by_task"],
                },
                "final_heldout": {
                    "sha256": id_lists["final_heldout"]["sha256"],
                    "items": id_lists["final_heldout"]["items"],
                },
                "other": id_lists["other"],
                "note": "문항 id 목록(파일)은 prereg.json 의 holdout_id_lists, 묶음 수는 Miller 표 3 에 따라 함께 적음",
            },
            "source": "보존 ID 목록 v0.1(문항 글 없음)",
        },
        {
            "no": 2,
            "heading": ITEM_TITLES[1],
            "value": {
                "regroup_unit": list(p.regroup_unit),
                "polqa_split": p.polqa_split.model_dump(),
                "holdout_ids_content_id": holdout_cid,
                "registry_version": registry.get("version"),
                "rules_version": registry.get("rules_version"),
            },
            "source": "보존 ID 목록 + config holdout.*",
        },
        {
            "no": 3,
            "heading": ITEM_TITLES[2],
            "value": {
                "table": "table-1",
                "order": DECISION_ORDER,
                "validity_rules": VALIDITY_RULES,
                "pilot_gain_threshold_pp": p.pilot_gain_threshold_pp,
                "trend_rule": p.trend_rule,
                "g1_any_task_negative": p.g1_any_task_negative,
                "g1_task_weight": p.g1_task_weight,
                "g1_tasks": list(p.g1_tasks),
                "indeterminate_default": p.indeterminate_default,
                "g3_caseqa": p.g3_caseqa,
                "caseqa_gate_min": p.caseqa_gate_min.model_dump(),
                "safety": {
                    "forgetting_limits": p.forgetting_limits.model_dump(),
                    "replay_bump_on_violation": p.replay_bump_on_violation,
                },
            },
            "source": "config stop_rule.*",
        },
        {
            "no": 4,
            "heading": ITEM_TITLES[3],
            "value": {
                "versions": {**S.VERSIONS},
                "bootstrap_n": p.bootstrap_n,
                "seed_rule": "seed-1: sha256(<사전 등록 content_id>|<시험 id>|<비교 이름>) 앞 8바이트 big-endian → numpy PCG64",
                "main": "cb-1 묶음 bootstrap(층 = 과제, 묶음 = 분할 연결 성분)",
                "sensitivity": "mn-1 McNemar mid-p(시드마다·과제마다)",
                "disagree_rule": "주 검정과 민감도가 갈리면 주 검정을 따르고 둘 다 보고",
            },
            "source": "도구 상수 + config eval.bootstrap_n",
        },
        {"no": 5, "heading": ITEM_TITLES[4], "value": pilot_size_formula(p), "source": "config"},
        {
            "no": 6,
            "heading": ITEM_TITLES[5],
            "value": {
                "enabled": p.polqa_subject_subscores,
                "interval": "wl-1 Wilson(+ jb-1 보조 열)",
                "field": "원천이 적어 둔 과목 필드(제목 휴리스틱 아님)",
                "rule": "판정 밖 — 교재 지식 효과는 이것으로만 주장",
            },
            "source": "보존 ID 목록 + config",
        },
        {"no": 7, "heading": ITEM_TITLES[6], "value": oc_summary(oc, oc_cid), "source": "oc_table"},
        {
            "no": 8,
            "heading": ITEM_TITLES[7],
            "value": {
                "rules": CARD_LINES,
                "audit_sample_per_task": p.audit_sample_per_task,
                "audit_max_error_rate": p.audit_max_error_rate,
            },
            "source": "config + pbench 계약",
        },
        {
            "no": 9,
            "heading": ITEM_TITLES[8],
            "value": {
                "mcq_scoring": p.mcq_scoring.model_dump(),
                "mcq_position": p.mcq_position,
                "thinking_mode": p.thinking_mode,
                "rules": RENDER_LINES,
            },
            "source": "config",
        },
        {"no": 10, "heading": ITEM_TITLES[9], "value": ACCESS_LINES, "source": "도구 상수"},
        {"no": 11, "heading": ITEM_TITLES[10], "value": POWER_LINES, "source": "도구 상수"},
        {
            "no": 12,
            "heading": ITEM_TITLES[11],
            "value": dryrun(p, gate_view, holdout_cid),
            "source": "이 명령이 실행",
        },
        {
            "no": 13,
            "heading": ITEM_TITLES[12],
            "value": {
                "analysis_code_sha256": code_sha,
                "analysis_modules": mods,
                "versions": P.versions(),
            },
            "source": "이 명령이 셈",
        },
        {
            "no": 14,
            "heading": ITEM_TITLES[13],
            "value": PROFESSIONAL_REVIEW_LINE,
            "source": "서명 결정의 근거 문장",
        },
        {
            "no": 15,
            "heading": ITEM_TITLES[14],
            "value": {"previous_content_id": "없음(첫 판)", "changes": []},
            "source": "앞 판 content_id(있으면)",
        },
        {"no": 16, "heading": ITEM_TITLES[15], "value": SIGNATURE_LINE, "source": "결정 장부"},
    ]
    return {
        "template": TEMPLATE_VERSION,
        "items": items,
        "analysis_code_sha256": code_sha,
        "analysis_modules": mods,
        "config_snapshot": snap,
        "repo_commit": P.repo_commit(),
        "holdout_ids_content_id": holdout_cid,
        "oc_table_content_id": oc_cid,
        "dryrun": items[11]["value"],
        "changes": [],
        "holdout_id_lists": {
            "gate_once": gate["ids_by_task"],
            "gate_once_groups": gate["groups_by_task"],
            "final_heldout": id_lists["final_heldout"]["ids"],
        },
        "versions": P.versions(),
    }


def incomplete_items(doc: Mapping[str, Any]) -> list[str]:
    """빈 칸(없음·null·빈 문자열·빈 표) 목록 — 16 항목이 모두 채워져야 함. 변경 기록의 `changes: []`(첫 판)는 칸이 있으므로 통과."""
    probs: list[str] = []
    items = doc.get("items")
    if not isinstance(items, list) or [i.get("no") for i in items] != list(range(1, 17)):
        return ["항목이 1~16 번 순서로 모두 있지 않음"]
    for it in items:
        v = it.get("value")
        if v is None or v == "" or v == {} or v == []:
            probs.append(f"항목 {it['no']}({it.get('heading')}) 이 비었음")
        elif isinstance(v, dict):
            empties = [
                k
                for k, x in v.items()
                if x is None
                and not (it["no"] == 5 and k in ("cpt_budget_tokens", "pilot_tokens_now"))
            ]
            if empties:
                probs.append(f"항목 {it['no']}({it.get('heading')}) 의 칸이 null: {empties}")
    return probs


def render_md(doc: Mapping[str, Any], oc: Mapping[str, Any], rule: str) -> str:
    """prereg.md — 사람이 읽는 사전 등록 문서."""
    L: list[str] = []
    a = L.append
    a("# 사전 등록 — 판정 통계(1차, P3 말)")
    a("")
    a(
        f"틀 `{doc['template']}` · 분석 코드 sha256 `{doc['analysis_code_sha256']}` · 저장소 커밋 `{doc['repo_commit']}`"
    )
    a("")
    a(
        "이 문서는 **불변 산출물**이다. 서명은 이 산출물의 `pmodel decide` 승인 결정이고, 판정 때 분석 코드·config 값·점수의 문항 id 집합을 다시 대조한다(어긋나면 `prereg_mismatch`)."
    )
    a("2026 시험 문항 원문은 이 문서 어디에도 없다 — 문항 id 와 sha256 만.")
    a("")
    for it in doc["items"]:
        a(f"## {it['no']}. {it['heading']}")
        a("")
        a(f"_출처: {it['source']}_")
        a("")
        a(_render_value(it["value"]))
        a("")
    a("## 부록 — 작동특성 판정 확률표(추세 규칙: " + rule + ")")
    a("")
    a("| 시나리오 | 묶음 상관 ρ | B0 따라가기 λ | 실행 잡음 | 중단 | 악화 | GO | 판단 불가 |")
    a("|---|---|---|---|---|---|---|---|")
    for row in oc["scenarios"]:
        pr = row["probs"]
        asm = row["assumptions"]
        a(
            f"| {row['name']} | {asm['rho']:g} | {asm['lam']:g} | {asm['sigma_run']:g} | {pr['stop']:.4f} | {pr['worse']:.4f} | {pr['go']:.4f} | {pr['indeterminate']:.4f} |"
        )
    a("")
    return "\n".join(L) + "\n"


def _render_value(v: Any, depth: int = 0) -> str:
    pad = "  " * depth
    if isinstance(v, Mapping):
        lines = []
        for k, x in v.items():
            if isinstance(x, (Mapping, list)) and x:
                lines.append(f"{pad}- **{k}**:")
                lines.append(_render_value(x, depth + 1))
            else:
                lines.append(f"{pad}- **{k}**: {_scalar(x)}")
        return "\n".join(lines)
    if isinstance(v, list):
        if all(not isinstance(x, (Mapping, list)) for x in v):
            return "\n".join(f"{pad}- {_scalar(x)}" for x in v)
        return "\n".join(f"{pad}-\n" + _render_value(x, depth + 1) for x in v)
    return pad + _scalar(v)


def _scalar(x: Any) -> str:
    if isinstance(x, float):
        return f"{x:.6g}"
    if x is None:
        return "없음"
    return str(x)


def reps_problem(oc: Mapping[str, Any]) -> str | None:
    reps = oc.get("reps") or {}
    if reps.get("null", 0) < O.REPS_NULL_MIN or reps.get("other", 0) < O.REPS_OTHER_MIN:
        return f"작동특성 반복 수 미달: 효과 0 {reps.get('null')} < {O.REPS_NULL_MIN} 또는 그 밖 {reps.get('other')} < {O.REPS_OTHER_MIN}"
    return None
