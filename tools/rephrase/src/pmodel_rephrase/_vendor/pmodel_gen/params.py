# vendored from: packages/pmodel-gen/src/pmodel_gen/params.py
# sha256: e085c336e8958221016f48b34967595ec5499a63358fac5a1458cd042587a383
# SPDX-License-Identifier: Apache-2.0
"""생성 도구 공통 파라미터 모델(엔진 설계 §E2.3 `GenParamsBase`) — 두 생성 도구(rephrase·qagen)가 같은 글로 갖던 칸·등록부 항목 꼴을 한 곳에.

도구 파라미터 모델은 이것을 이어 **고유 칸만** 더한다(중첩까지 `extra="forbid"`). 칸의 「열쇠 쪽」 표지는 칸 이름으로 `keys.COMMON_KEY_SIDE`(공통)·도구 `KEY_SIDE`(고유)가 갖는다.
기본값·문안은 이 모델에만 있다(옛 두 도구 `params.py` 의 같은 글을 그대로 옮김 — tool.toml `[parameters]` 표가 바이트 같음).
"""

from __future__ import annotations

from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .selection import HashPart

_STRICT = ConfigDict(extra="forbid", frozen=True)
#: 등록부 항목의 `request_fields` 가 덮으면 안 되는 최상위 칸(gencore.RESERVED_REQUEST_FIELDS 와 같은 목록 — 시험이 같은지 봄)
_RESERVED_REQUEST_FIELDS = frozenset(
    {
        "model",
        "messages",
        "seed",
        "tools",
        "tool_choice",
        "response_format",
        "temperature",
        "top_p",
        "top_k",
        "presence_penalty",
        "max_tokens",
        "max_completion_tokens",
        "stream",
        "n",
        "stop",
        "chat_template_kwargs",
    }
)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class GenModel(BaseModel):
    """spine each_model 이 넣는 등록부 항목 + name·use(base_model.models 한 항목)."""

    model_config = _STRICT
    name: str
    use: Literal["generator"]
    repo: str | None = None
    revision: str | None = None
    kind: str | None = None
    params_b: float | None = None
    family: str
    license: str
    thinking: dict[str, str] | None = None
    chat_template_kwargs: dict[str, Any]
    instruct_pair: str | None = None
    #: 판 2.5 — 요청 몸통의 최상위 칸으로 그대로 더하는 값(예 gpt-oss: {reasoning_effort: low} — 틀 변수 길로는 안 통함). 없으면 옛 동작
    request_fields: dict[str, Any] | None = None
    #: 판 2.5 — 추론을 응답의 따로 칸(reasoning/reasoning_content)에 내는 모델이면 "separate"(= `thinking.reasoning_channel: separate` 와 같은 뜻, 둘 중 하나만 적어도 됨).
    #: 이 모델은 생각을 끌 수 없으므로(`thinking.off_method: none`) 그 칸이 차 있는 것은 생각 샘이 아님 — 본문·최종 글에 섞이면 그대로 샘
    reasoning_channel: Literal["separate"] | None = None

    @field_validator("request_fields")
    @classmethod
    def _request_fields_not_reserved(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        """호출 장부·샘플링·구조 출력이 정하는 칸을 덮지 못하게(오타가 조용히 요청을 바꾸지 않게)."""
        bad = sorted(set(v or {}) & _RESERVED_REQUEST_FIELDS)
        if bad:
            raise ValueError(f"request_fields 가 예약된 칸을 덮을 수 없음: {bad}")
        return v

    @property
    def separate_channel(self) -> bool:
        """추론을 따로 칸에 내는 모델인가(think_leak 가 그 칸을 샘으로 세지 않음)."""
        return "separate" in (
            self.reasoning_channel,
            (self.thinking or {}).get("reasoning_channel"),
        )

    def extra_body(self) -> dict[str, Any]:
        """요청의 `extra_body` — 틀 변수(`chat_template_kwargs`) + 최상위 칸(`request_fields`). 호출 장부가 최상위 칸으로 풀어 보냄."""
        body: dict[str, Any] = {}
        if self.chat_template_kwargs or not self.request_fields:
            body["chat_template_kwargs"] = dict(self.chat_template_kwargs)
        body.update(self.request_fields or {})
        return body


class PairedSpec(GenModel):
    """교차 판정 모델의 등록부 항목(`paired_model_specs` 의 값) — 생성 모델 항목과 같은 꼴이되, 등록부 원본 항목에는 없는 name·use·chat_template_kwargs 는 생략 가능
    (이름은 `paired_model_specs` 의 열쇠, 틀 변수는 빈 값)."""

    name: str | None = None  # type: ignore[assignment]
    use: Literal["generator", "judge"] | None = None  # type: ignore[assignment]
    chat_template_kwargs: dict[str, Any] = Field(default_factory=dict)


class Sampling(BaseModel):
    model_config = _STRICT
    temperature: float = Field(ge=0)
    top_p: float = Field(gt=0, le=1)
    top_k: int = Field(ge=-1)
    presence_penalty: float
    max_tokens_ratio: float = Field(gt=0)


class JudgeArm(BaseModel):
    """판정 갈래 하나(config `synth.generation.judge_compare.arms.<이름>` — 엔진 설계 §E9.10 (나)). 갈래 이름 = `mode` 값(D2-0478 뒤 1:1). 판정 모델 칸은 없음(GE59 — `cross_judge.pairs` 가 정본)."""

    model_config = _STRICT
    mode: Literal["current", "single", "aligned"]
    kind: Literal["reference", "cost", "quality"]
    tools: list[str] | None = None


class QualityTarget(BaseModel):
    """생성 개선 멈출 기준(config `synth.generation.quality_target` — D2-0468 ①②·D2-0469 ④). judge_compare 는 「참고 — 개발 묶음 추정」으로만 나란히 적는다."""

    model_config = _STRICT
    defect_max_pct: dict[str, float]
    sample_size: list[int] = Field(min_length=2, max_length=2)
    c1_rejected_layer: list[int] = Field(min_length=2, max_length=2)


class GenParamsBase(BaseModel):
    """생성 도구 파라미터의 공통 칸 — 입력 산출물 참조·모델·교차 판정·묶음 용도·범위·하네스·호출 상한·샘플링·시드·엔진·표본·로그·작업자 +
    판정 방식 비교 명령 셋(`audit_import`·`rejudge`·`judge_compare` — 엔진 설계 §E9.10)의 칸. 명령 셋의 칸은 `generate` 의 쓰는 키 목록에 들지 않는다(params_hash 보존 — GE88)."""

    model_config = _STRICT
    chunks: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 입력 — 조각 source_chunks(파일럿은 chunk sample 산출) 참조"
        },
    )
    registry: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 보존 ID id_registry 참조(제어) — 보존 문서의 조각은 생성 전에 뺌"
        },
    )
    blocklist: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 차단목록 blocklist 참조(제어) — 출력 쪽 「같음」 대조"
        },
    )
    eval_index: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택 — 평가 대조 색인 ngram_index(생산자 pbench 안건). 없으면 「닮음」 표지는 null"
        },
    )
    reuse: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "선택 — 같은 도구·같은 모델의 앞선 단위 장부(generation_units). 그 호출 기록을 캐시로 읽음"
        },
    )
    model: GenModel | None = Field(
        default=None,
        json_schema_extra={
            "doc": "generate 의 생성 모델 — spine each_model 이 넣는 등록부 항목(한 run = 한 모델)"
        },
    )
    paired_models: dict[str, str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "교차 판정(판 2.5) — 생성 모델 등록부 이름 → 판정 모델 등록부 이름. 이 run 의 모델 이름이 열쇠이면 2차 판정·왕복·망침 표본 칸 전부를 판정 모델 끝점(env PMODEL_PAIRED_ENDPOINT)으로 보내고 생성·1차 재시도는 생성 모델에 남김. 없으면(null) 옛 동작 = 같은 모델이 판정"
        },
    )
    paired_model_specs: dict[str, PairedSpec] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "paired_models 가 가리키는 판정 모델의 등록부 항목(이름 → 항목 — 생성 모델 항목과 같은 꼴, request_fields·thinking.reasoning_channel 포함). paired_models 의 모든 값이 여기 있어야 함"
        },
    )
    purpose: str = Field(
        default="cpt",
        json_schema_extra={
            "doc": "용도 — 엔진 어휘(cpt·sft·rl·bench) 가운데 이 도구 묶음이 하는 용도(cpt)만 허용 — 어휘 밖은 param_invalid, 어휘 안이어도 묶음 용도가 아니면 param_value_not_implemented",
            "implemented": ["cpt"],
        },
    )
    scope: Literal["pilot", "all"] = Field(
        default="pilot",
        json_schema_extra={
            "doc": "pilot = 입력 표본 조각 전부(gen.use = pilot_only — 학습·혼합으로 못 넘어감) · all = 대량 생성(gen.use = train — 학습 재료. 생성 모델 라이선스가 training_licenses 밖이면 시작 전 거부). 시범 몫은 all + part",
            "implemented": ["pilot", "all"],
        },
    )
    harness: Literal["agent", "single_call"] = Field(
        default="agent",
        json_schema_extra={
            "doc": "생성 칸 꼴 — agent(LLM 도구 반복 — 엔진 own 반복) | single_call(대조 꼴, 도구 없음). 판정 칸은 언제나 에이전트"
        },
    )
    loop_runner: Literal["own"] = Field(
        default="own",
        json_schema_extra={
            "doc": "도구 반복 구현(닫힌 목록 — 지금은 own 하나, 엔진 설계 §E3.4). 이름·판이 열쇠의 harness 에 듦. 이 환경에 없는 구현은 시작 전 거부"
        },
    )
    agent_max_model_calls: int | None = Field(
        default=None,
        ge=1,
        le=10,
        json_schema_extra={
            "doc": "생성 칸 attempt 하나의 모델 호출 상한(Q2-162 — null 이면 시작 전 검사가 거부)"
        },
    )
    judge_max_model_calls: int | None = Field(
        default=None,
        ge=1,
        le=10,
        json_schema_extra={"doc": "판정 에이전트의 모델 호출 상한(Q2-162 — null 이면 거부)"},
    )
    judge_max_tokens: int | None = Field(
        default=None,
        ge=256,
        le=32768,
        json_schema_extra={
            "doc": "2차 판정·왕복·망침 표본 칸(C2)의 출력 토큰 상한(요청 max_tokens) — null 이면 계약 상수 2048(옛 동작, 정체성·열쇠 그대로). 값을 주면 요청 몸통·호출 열쇠·단위 열쇠에 들어감(생성 칸·끝점 검사는 그대로). 추론 몫이 큰 판정 모델(gpt-oss)용"
        },
    )
    http_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        json_schema_extra={
            "doc": "전송 오류에 같은 호출을 다시 보내는 최대 수(대기 2·4·8초 — attempt 로 세지 않음)"
        },
    )
    abort_after_consecutive_failures: int = Field(
        default=20,
        ge=1,
        json_schema_extra={"doc": "연속 전송 실패가 이만큼이면 run 을 멈춤(endpoint_unavailable)"},
    )
    judge_probes: int = Field(
        default=64,
        ge=0,
        json_schema_extra={
            "doc": "판정 감도를 재는 망친 표본 수(0 이면 안 잼 — measure judge_probe 는 null)"
        },
    )
    sampling: dict[str, Sampling] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 칸 샘플링 — 등록부 이름 → {temperature, top_p, top_k, presence_penalty, max_tokens_ratio}. model.name 항목이 없으면 거부"
        },
    )
    strata: dict[str, list[str]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "원천 갈래 표(config synth.generation.pilot.strata) — 조각에 pilot 층 표지가 없을 때 source 로 갈래를 정함"
        },
    )
    boundary_terms: list[str] = Field(
        default=["이상", "이하", "초과", "미만", "이내", "내지"],
        json_schema_extra={
            "doc": "「수치 + 경계어」 짝 검사의 경계어(config synth.legal_boundary_terms). 빈 목록이면 검사 skip"
        },
    )
    min_chars: int = Field(
        default=500,
        ge=1,
        json_schema_extra={
            "doc": "이보다 짧은 조각은 생성 전에 뺌(config synth.rephrase.min_chars)"
        },
    )
    training_licenses: list[str] = Field(
        default=[],
        json_schema_extra={
            "doc": "학습 허용 라이선스 목록(config base_model.training_licenses) — 파일럿은 기록만, 대량만 막음"
        },
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={"doc": "배정·표본·호출 시드의 바탕(config synth.generation.seed)"},
    )
    engine: Literal["openai_http", "fake", "replay"] = Field(
        default="openai_http",
        json_schema_extra={
            "doc": "엔진 — openai_http(실제 끝점) | fake(시험 대역, 파라미터로만 고름) | replay(장부 재생 — reuse 필수, 모델·네트워크 호출 0)"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={"doc": "표본 실행 — 입력 조각의 앞 N(id 순, 공통 §A3)"},
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )
    # ── 판정 방식 비교 명령 셋(엔진 설계 §E9.10 — 소비 역할과 같은 이름 칸은 spine 이 레시피 입력 역할을 같은 이름 파라미터로 넘기기 때문: GE73)
    audits: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rejudge·judge_compare(·rephrase compare)의 입력 — 개발 묶음 gen_audit(many). judge_compare 는 필수(GE94). generate 는 받지 않음(audit.forbidden_in_pilot)"
        },
    )
    base: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rejudge·judge_compare 의 입력 — 기준 단위 장부 generation_units(판 고정 @vN). rejudge 는 이것을 언제나 replay 로 재생해 판정 입력을 뽑음"
        },
    )
    judge_reuse: ArtRef | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rejudge 의 선택 입력 — 앞선 갈래(current)의 judge_rerun. 그 호출 기록을 캐시로 읽음(문답 왕복·망침 결과를 갈래 사이 같게)"
        },
    )
    judge_arms: list[ArtRef] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={"doc": "judge_compare 의 입력 — 판정 갈래마다 judge_rerun(many)"},
    )
    origin_units: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "audit_import 의 선택 입력 — 감사 원본 단위 장부 generation_units(many). 장부 위치·재구성 칸·표집 모집단의 출처"
        },
    )
    origin_texts: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "audit_import 의 선택 입력 — 감사 원본 통과분 산출(many — 글 sha·단위 열쇠로 원본을 찾음)"
        },
    )
    rounds: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "audit_import 의 감사 판 목록(config synth.generation.dev_bundle.<도구>) — 감사 폴더 아래 하위 폴더 이름"
        },
    )
    audit_dir: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "audit_import 의 감사 폴더(config synth.generation.dev_bundle.dir — 작업 폴더 기준 상대 경로, Q-E19). 저장 뒤에는 산출만 씀"
        },
    )
    audit_pins: dict[str, dict[str, str]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "audit_import 의 파일 고정 목록 {판: {파일 이름: sha256}}(config synth.generation.dev_bundle.pins — GE63). 비어 있으면 첫 실행 오류가 계산한 목록을 메시지로 냄"
        },
    )
    judge_arm: JudgeArm | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rejudge 의 판정 갈래 {mode, kind, tools?}(config synth.generation.judge_compare.arms.<이름>) — current(지금 판정 에이전트 반복)·single(한 번 호출)·aligned(문장 맞대기 — 다르게쓰기만)"
        },
    )
    acceptance_drop_max_pp: float | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "judge_compare 채택 기준 — 채택률(단위)이 이만큼(%p)까지 떨어져도 비열등(짝 부트스트랩 95% 구간 아래 끝으로 봄, 모든 갈래)"
        },
    )
    defect_rise_max_pp: float | None = Field(
        default=None,
        ge=0,
        json_schema_extra={
            "doc": "judge_compare 채택 기준 — 판정 통과분 결함률이 이만큼(%p)까지 올라도 비열등(비용 절감 갈래만)"
        },
    )
    require_cost_reduction: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "judge_compare 채택 기준 — 비용 절감 갈래는 채택 1건당 토큰(생성 + 판정)이 기준보다 작아야 채택(D2-0479 ①)"
        },
    )
    quality_cost_cap: float | None = Field(
        default=None,
        gt=0,
        json_schema_extra={
            "doc": "judge_compare 채택 기준 — 품질 개선 갈래의 채택 1건당 토큰 상한(기준 갈래 값의 배수, 사람 값 D2-0483 — 1.5)"
        },
    )
    defect_decide_on: Literal["point_with_bounds"] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "judge_compare — 결함률 판정 방식(D2-0478 ④): 점 추정 + 새 통과분 두 끝(낙관·보수), 사이면 라벨 더"
        },
    )
    new_pass_topup_max: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "judge_compare — 새 통과분이 이 수 이하면 전부, 넘으면 이 수만 두 감사자 추가 라벨(D2-0478 ②, 도구·갈래마다)"
        },
    )
    quality_target: QualityTarget | None = Field(
        default=None,
        json_schema_extra={
            "doc": "judge_compare 가 나란히 적는 멈출 기준(config synth.generation.quality_target — D2-0468 ①). 「참고 — 개발 묶음 추정」으로만 표시"
        },
    )
    num_workers: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "작업자 수(동시성은 끝점 표의 max_concurrency — 비결정 도구라 cache_ignore 아님)"
        },
    )
    # ── 생성 범위 고르기(엔진 gc-11 — 사람 결정 D2-0498 ②③, `selection.py`). 모두 실행(run) 쪽 — 요청 바이트를 바꾸지 않고 「어느 자리가 있나」만 바꿈
    part: HashPart | None = Field(
        default=None,
        json_schema_extra={
            "doc": "해시 몫 {of, take, by: chunk|doc} — 조각 id(또는 문서 id) sha256 의 몫 번호가 take 안인 조각만(시범 = 몫 일부, null = 전부). 시드와 무관해 시범 자리 = 전체 run 의 같은 자리(같은 요청 바이트 — 전체 run 이 시범 장부를 reuse 로 읽으면 캐시로 다시 나옴). 빠진 조각은 장부에 줄을 남기지 않음"
        },
    )
    subsets: dict[str, HashPart] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "원천별 부분 몫 — 층 이름 → {of, take, by}(예 논문 다르게쓰기 10% = 조각 id, 형사 판례 문서 절반 = by doc). 층마다 소금이 달라 시범 몫과 독립. 빠진 조각은 장부에 줄을 남기지 않음"
        },
    )
    police_ministries: list[str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "경찰 소관 거름(config synth.generation.pilot.police_ministries) — 법령 층 metadata.src.소관부처 · 행정규칙 층 metadata.src.소관부처명(쉼표로 나눈 값)이 이 안인 문서만. 밖이거나 비면 skipped(ministry). null 이면 거르지 않음"
        },
    )
    src_filters: dict[str, dict[str, list[str]]] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "원천 필드 거름 — 층 이름 → {metadata.src 필드: 허용 값}(예 precedent: {사건종류명: [형사]}). 그 층 조각은 필드 값(쉼표로 나눈 값 하나라도)이 목록 안이어야 남음. 밖이거나 비면 skipped(src_field). null 이면 거르지 않음"
        },
    )
    concurrency: int | None = Field(
        default=None,
        ge=1,
        le=256,
        json_schema_extra={
            "doc": "동시에 돌리는 단위 수(config synth.generation.bulk.concurrency). null 이면 끝점 표 max_concurrency(pmodel.toml). 요청 바이트는 바뀌지 않음"
        },
    )

    @model_validator(mode="after")
    def _paired_closed(self) -> Self:
        """paired_models 의 판정 모델은 모두 paired_model_specs 에 있어야 하고(이름 오타가 조용히 옛 동작이 되지 않게), specs 만 있고 paired_models 가 없으면 거부."""
        pm, specs = self.paired_models or {}, self.paired_model_specs or {}
        missing = sorted({v for v in pm.values() if v not in specs})
        if missing:
            raise ValueError(
                f"paired_models 의 판정 모델 {missing} 의 항목이 paired_model_specs 에 없음"
            )
        if specs and not pm:
            raise ValueError("paired_model_specs 만 있고 paired_models 가 없음")
        return self
