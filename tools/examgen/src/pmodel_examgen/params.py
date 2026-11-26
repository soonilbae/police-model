# SPDX-License-Identifier: Apache-2.0
"""examgen 파라미터 — docs/tools/examgen.md §9 가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만.

엔진 공통 칸(`GenParamsBase`)을 잇고 도구 고유 칸만 더한다. 이 도구가 **뜻을 덮는** 공통 칸(`purpose`·`harness`·`limit`)은 칸을 다시 적고,
**받지 않는** 공통 칸(`UNACCEPTED`)은 null 만 허용한다 — 값이 오면 precheck `params.not_accepted` 가 param_invalid 로 시작 전에 거부한다.
config 실키·레시피 배선은 배선 회차 EG-w(계약 §12) — 이 판은 칸과 기본값만.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from ._vendor.pmodel_gen.params import ArtRef, GenParamsBase

#: 과목 표(닫힌 목록 — trainset §22.22.1 ③ `EG_SUBJECTS_V1` 과 같은 값)
EG_SUBJECTS_V1: tuple[str, ...] = (
    "헌법", "경찰학", "형사법", "형법", "형사소송법", "경찰행정학", "경찰실무", "범죄학", "그 밖",
)  # fmt: skip
#: 받을 수 있는 풀 원천(계약 §3 — 법령(헌법 포함)·판례·경찰대학 교재·경찰 업무 매뉴얼. 수사 교재 사건기록은 뺌)
SOURCES_ALLOWED: tuple[str, ...] = ("law", "precedent", "police_textbook", "police_manual")
#: 받지 않는 공통 칸 — null 만(판정 방식 비교 명령 셋·조각 입력·생성 범위 고르기는 이 도구 계약에 없음)
UNACCEPTED = (
    "agent_max_model_calls",
    "chunks",
    "eval_index",
    "strata",
    "audits",
    "base",
    "judge_reuse",
    "judge_arms",
    "origin_units",
    "origin_texts",
    "rounds",
    "audit_dir",
    "audit_pins",
    "judge_arm",
    "acceptance_drop_max_pp",
    "defect_rise_max_pp",
    "require_cost_reduction",
    "quality_cost_cap",
    "defect_decide_on",
    "new_pass_topup_max",
    "quality_target",
    "part",
    "subsets",
    "police_ministries",
    "src_filters",
)


class ExamgenParams(GenParamsBase):
    pool: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 주 입력 — 참 후보 문장 풀 exam_pool_jsonl(trainset exam_pool — 원천 하나, 권리 전달, action train). 단위 = 문장 하나(닻)"
        },
    )
    anchor_quota: dict[str, int] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "과목 → 닻 수(config examgen.anchor_quota.<원천>) — 과목 층마다 sha256(eganc:<seed>:<문장 열쇠>) 순 앞 n. 열쇠는 과목 표 EG_SUBJECTS_V1 안(밖이면 param_invalid), 표에 없는 과목은 0. null 이면 풀 전부"
        },
    )
    subject_targets: dict[str, Annotated[float, Field(ge=0.0)]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "★ EG2c 과목 목표 비중(config examgen.subject_targets — 기출 과목 분포, 원천 넷이 같은 값) — 이 풀에 닻이 있는 과목만으로 비중을 다시 나눠 과목 몫 = 목표 크기(limit, 없으면 고를 수 있는 닻 전부) × (1 − subject_other_max)을 최대 나머지로. 몫이 풀보다 크면 있는 만큼만(measure examgen.anchors.targets 의 short — 다른 과목으로 돌리지 않음). 열쇠는 과목 표 EG_SUBJECTS_V1 안의 「그 밖」 밖 과목(밖이면 param_invalid), 목표에 없는 과목은 0. anchor_quota 와 함께 못 줌. null 이면 과목 목표 없음(옛 고르기)"
        },
    )
    subject_other_max: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        json_schema_extra={
            "doc": "★ EG2c 「그 밖」 과목 닻의 비중 상한(config examgen.subject_other_max) — 고른 닻 전체 가운데 이 비중 이하(⌊limit × 값⌋ 이하 · 고른 과목 닻 × 값/(1−값) 이하). null 이면 상한 없음(과목 목표가 있으면 그 밖이 남은 자리를 채움)"
        },
    )
    article_share_max: float | None = Field(
        default=None,
        gt=0.0,
        le=1.0,
        json_schema_extra={
            "doc": "★ EG2c 같은 조 닻의 비중 상한(config examgen.article_share_max) — 한 조의 닻 ≤ max(1, ⌊고른 닻 전체 × 값⌋)(고른 전체가 줄면 다시 셈). 조 = 법령 문장의 법령·조 · 판례 문장의 주제 조(교재·매뉴얼은 밖). null 이면 상한 없음"
        },
    )
    share_tags_known: list[str] = Field(
        default=[],
        json_schema_extra={
            "doc": "mix 생산자 기록값 대조 짝(trainset exam 과 같은 키 — config sft.mix.police_share_extra_targets). 기록만 — 거짓 진술 레코드에는 몫 이름이 없음"
        },
    )
    purpose: str = Field(
        default="sft",
        json_schema_extra={
            "doc": "용도 — 엔진 어휘(cpt·sft·rl·bench) 가운데 이 도구 묶음이 하는 용도(sft)만 허용 — 어휘 밖은 param_invalid, 어휘 안이어도 sft 가 아니면 param_value_not_implemented",
            "implemented": ["sft"],
        },
    )
    harness: Literal["agent", "single_call"] = Field(
        default="single_call",
        json_schema_extra={
            "doc": "생성 칸 꼴 — 이 도구는 single_call 만(쓰기·눈 가린 판정 두 단계는 단일 호출, 계약 §4 ⑤). 판정 칸은 언제나 도구 반복"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행 — 닻 N(과목 몫을 고른 뒤 sha256(eganc:<seed>:<문장 열쇠>) 순 앞 N). 시범 = 갈래마다 약 1,200(계약 §10 ①)"
        },
    )
    true_vet: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "참 보기 판정(계약 §17 — D2-0703 ①): 참이면 닻 문장 자체를 먼저 눈 가린 Qwen 판정 단계(gen.vet — temperature 0)로 「혼자 읽힘·지금 한국 경찰·법 제도의 사실 진술·글 깨짐 없음」을 보고, 판정 칸(gpt-oss)도 같은 세 칸을 답해 둘 다 통과한 닻만 거짓을 씀. 교재·매뉴얼 풀은 참이어야 함(거짓이면 시작 전 param_invalid), 법령·판례는 선택(config examgen.true_vet.<원천>)"
        },
    )
    c2_retry: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "판정 탈락 고쳐 쓰기 — 이 도구는 계약 상수 거짓(엄격 검증 D2-0700 — 탈락분은 버리고 닻을 더 씀, 계약 §4 ③). 참이면 시작 전 param_invalid. config 에 두지 않음"
        },
    )


PARAMS_MODEL = ExamgenParams
MODELS: dict[str, type[BaseModel]] = {"generate": ExamgenParams}
#: 파라미터 칸마다 열쇠 쪽 표지(엔진 설계 §E7.3) — 공통 칸은 엔진 keys.COMMON_KEY_SIDE, 여기에는 이 도구 고유 칸과 뜻을 덮은 칸만.
KEY_SIDE: dict[str, str] = {
    "pool": "run",  # 입력 산출 — 내용 정체는 unit_key.input(닻 글 sha)이 잡음
    "anchor_quota": "run",  # 닻 유무만 바꿈
    "subject_targets": "run",  # ★ EG2c 닻 유무만 바꿈(요청 바이트 불변)
    "subject_other_max": "run",
    "article_share_max": "run",
    "share_tags_known": "check",
    "purpose": "run",
    "true_vet": "request",  # 참 보기 판정 단계 호출 유무 · 판정 칸 사용자 턴의 <원문 점검> 글을 바꿈
    # 받지 않거나(strata — null 만) 쓰지 않는 공통 칸(boundary_terms·min_chars). 정체에 들지 않게 run
    "strata": "run",
    "boundary_terms": "run",
    "min_chars": "run",
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level",)  # num_workers 는 빼지 않음 — 비결정(원격 생성) 도구(D2-0031)
