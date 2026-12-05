# SPDX-License-Identifier: Apache-2.0
"""respgen 파라미터(docs/tools/respgen.md §4·§7·§8·§14). tool.toml [parameters] 는 이 모델에서 생성한다(toolspec --write).

모든 모델이 `extra="forbid"`·`frozen=True`(중첩까지). 기본값은 여기에만 둔다. 사람 값(rewriter·form·keep)의 「값 밖」은
스키마가 아니라 시작 전 검사가 이름 붙여 거부한다(params.values_present·params.form_known — 오류 이름이 계약 §11).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
FORMS_IMPLEMENTED = ["rationale_then_answer_line"]
KEEP_IMPLEMENTED = ["answer_match_only"]
ENGINES = ("vllm", "openai_http", "fake")


class ArtRef(BaseModel):
    """spine 이 입력 산출물 참조를 푼 꼴 `{ref, content_id, path}`."""

    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class ThinkingDecl(BaseModel):
    model_config = _STRICT
    default: str | None = None
    off_method: str | None = None
    off_value: str | None = None
    #: 생성 끝점 항목(gpt-oss 등)의 선언 — 추론을 응답 따로 칸에 냄. 이 도구는 읽지 않음(등록부 통째 받기 — §17 막힘 ①)
    reasoning_channel: Literal["separate"] | None = None

    @field_validator("default", mode="before")
    @classmethod
    def _bool_default(cls, v: Any) -> Any:
        # YAML 의 따옴표 없는 on·off 는 참·거짓 — 문자열로 받아 시작 전 검사가 안내하게(ckpt 와 같은 처리)
        return {True: "<true>", False: "<false>"}[v] if isinstance(v, bool) else v


class TokenizerRef(BaseModel):
    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    doc_sep_token: str | None = None


class Dims(BaseModel):
    model_config = _STRICT
    hidden: int | None = None
    layers: int | None = None
    heads: int | None = None
    kv_heads: int | None = None
    intermediate: int | None = None
    max_seq: int | None = None


class ModelEntry(BaseModel):
    """config `base_model.models.<이름>` 등록부 항목 그대로(모든 칸 선택 — 이 도구는 repo·revision·family 만 읽음).

    재작성 모델 항목 하나만 받는다(감사 QW2 — respgen.md §18). 칸 선언은 등록부 공통 꼴 그대로 — 생성 끝점 항목의
    `chat_template_kwargs`·`request_fields`·`reasoning_channel`(꼴은 pmodel-gen `GenModel` 과 같음)도 받기만 하고 읽지 않는다.
    모르는 칸(오타)은 여전히 거부(extra 금지 — 중첩까지).
    """

    model_config = _STRICT
    repo: str | None = None
    revision: str | None = None
    kind: str | None = None
    params_b: float | None = None
    family: str | None = None
    instruct_pair: str | None = None
    arch: str | None = None
    chat_template: str | None = None
    thinking: ThinkingDecl | None = None
    released: str | None = None
    license: str | None = None
    actions: dict[str, str] | None = None
    dims: Dims | None = None
    init_seed: int | None = None
    tokenizer: TokenizerRef | None = None
    #: 생성 끝점 항목 전용(원격 생성 모델 — 요청의 틀 변수·최상위 칸, 생성 공통 판 2.5). 이 도구는 읽지 않음
    chat_template_kwargs: dict[str, Any] | None = None
    request_fields: dict[str, Any] | None = None
    reasoning_channel: Literal["separate"] | None = None


class ServedModel(ModelEntry):
    """판 4 보강 2(§28.2 (나)) — 끝점 교사: 레시피 each_model(`use: generator`)이 파라미터 `model` 에 넣는 등록부 항목 + `name`·`use`.
    spine 은 이 `name` 과 같은 `pmodel.toml [endpoints."<이름>"]` 이 있으면 env PMODEL_ENDPOINT 를 줌(runner `_endpoint_env`)."""

    name: str = Field(min_length=1)
    use: str = Field(min_length=1)


class RespgenParams(BaseModel):
    model_config = _STRICT
    records: ArtRef = Field(
        json_schema_extra={
            "doc": "다시 쓸 기록 — trainset build 의 sft_jsonl 승인 산출 하나(원천 하나). spine 이 consumes.records 를 해석해 넣음"
        }
    )
    model: ArtRef = Field(
        json_schema_extra={
            "doc": "재작성 모델 — checkpoint_hf(ckpt import 산출). 이름·판·선언은 checkpoint.json 의 source·declaration 에서 읽음"
        }
    )
    verifier: ArtRef = Field(
        json_schema_extra={
            "doc": "검증기 묶음 verifier(trainset verifiers 의 산출 bundle — 제어 입력, 부모 아님)"
        }
    )
    evidence: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "정제 문서 clean_text_jsonl(여럿, 선택 — 제어 입력). 지문 없는 조문 과제의 조 글을 source_doc_id·unit_key 로 찾는 재료"
        },
    )
    rewriter: str | None = Field(
        json_schema_extra={
            "doc": "재작성 모델의 등록부 이름 — 짝 표의 한 칸(config base_model.instruct_pairs.<주 모델 기반 이름>, 감사 QW2). "
            "null 이면 param_value_missing. 산출 기록 meta.rewrite.model.name 에 적힘"
        },
    )
    rewriter_entry: ModelEntry = Field(
        json_schema_extra={
            "doc": "재작성 모델의 등록부 항목 하나(config base_model.models.<rewriter> — 감사 QW2: 등록부 통째가 아니라 이 항목만 실행 열쇠에). "
            "받은 체크포인트의 source.repo·revision 과 대조(model.is_pair)·계열(model.output_use_allowed)"
        }
    )
    prohibited_models: list[str] = Field(
        json_schema_extra={
            "doc": "출력 학습 금지 계열(config qa.llm_generated_policy.prohibited_models — D2-0068 ②)"
        }
    )
    form: str = Field(
        json_schema_extra={
            "doc": "응답 꼴(config sft.response_form.form — 사람 결정 값)",
            "implemented": FORMS_IMPLEMENTED,
        }
    )
    keep: str = Field(
        json_schema_extra={
            "doc": "채택 규칙(config sft.response_form.keep — 사람 결정 값)",
            "implemented": KEEP_IMPLEMENTED,
        }
    )
    engine: Literal["vllm", "fake"] = Field(
        default="vllm",
        json_schema_extra={
            "doc": "생성 엔진 — vllm(실엔진) | fake(결정적 가짜 — 시험·배선 점검, 산출 engine.name = fake 로 언제나 갈림)"
        },
    )
    batch: int = Field(
        ge=1,
        json_schema_extra={
            "doc": "엔진 동시 처리 수 상한(config sft.respgen.batch — 기계 값). 배치 구성이 비트를 바꿀 수 있어 실행 열쇠에 듦(§7)"
        },
    )
    seed: int = Field(
        default=0,
        ge=0,
        json_schema_extra={
            "doc": "엔진 표집 씨앗 자리·표본 순서 sha256(rw:<seed>:<id>)·분포 격차 표본 순서의 씨앗"
        },
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra={
            "doc": "표본 실행(원칙 10) — 기록 sha256(rw:<seed>:<id>) 순 앞 N(입력이 표본이면 그 전부)"
        },
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra={"doc": "로그 수준(cache_ignore)"}
    )


# ════════════════════ 판 3 — selfrw(§22.7) · selfgen(§21.9 · §22.8) ════════════════════
# RespgenParams(위)는 명령 rewrite 의 모델 그대로(판 2 — 칸·순서·기본값을 바꾸지 않음: rewrite 의 resolved_config 본문이 바이트 같아야 [compat]).
# 명령마다 모델이 따로이고 tool.toml [parameters] 는 세 명령의 합집합(RespgenAllParams)에서 생성한다(trainset 과 같은 짜임).

Pending = Literal["pending"]

D_MIXED = "자기 재작성할 지시학습 혼합 — mix sft-pick(또는 전체 sft 혼합)의 mixed_training_jsonl 하나(selfrw 전용 — §22.3)"
D_RECORDS_ALL = (
    "rewrite = 다시 쓸 기록(trainset build 의 sft_jsonl 승인 산출 하나 — 원천 하나) · "
    "selfgen = 일반 지시 원천 하나의 general_sft_jsonl(trainset general). spine 이 consumes.records 를 해석해 넣음"
)
D_MODEL_ALL = (
    "재작성·생성 모델 — checkpoint_hf(ckpt import 산출) 참조 {ref, content_id, path}. 이름·판·선언은 checkpoint.json 의 source·declaration 에서 읽음. "
    "rewrite·selfgen·학생 없는 selfrw 는 필수(시작 전 검사). selfrw 교사 모드(§28)에서는 지역 교사 체크포인트이거나, 끝점 교사면 입력 대신 "
    "레시피 each_model(use: generator)이 넣는 등록부 항목 + name·use(spine 이 그 이름의 끝점 env PMODEL_ENDPOINT 를 줌) — 정확히 하나(inputs.generator_one)"
)
D_ENGINE_ALL = (
    "생성 엔진 — vllm(실엔진 — 지역 체크포인트) | openai_http(selfrw 끝점 교사 — 우리 끝점의 채팅 API, 이 기계 주소만 endpoint.local_only, config eval.generation.engine_served) | "
    "fake(결정적 가짜 — 시험·배선 점검, 산출 engine.name = fake 로 언제나 갈림)"
)
D_STUDENT = (
    "selfrw 교사 모드(판 4 보강 2 §28) — 학생 체크포인트 checkpoint_hf 참조(기록을 학습할 모델 — 선택, 있으면 교사 모드 · mode = rejection · rejection_rewrite 만). "
    "seq_over·len_tokens 를 학생 틀·토크나이저로 셈 · meta.selfrw.student. null 이면 resolved params 본문에서 빠짐 · "
    "qverify(R-qg2) = 필수 — 채택 기록의 학생 학습 토큰 셈(비용 단가 분모 §35.17 ⑤)의 틀·토크나이저"
)
D_SAMPLES = (
    "selfrw 거부 표집의 문항당 표집 수 k(§28.2 — config sft.selfrw.teacher_samples, 사람 결정 Q2-251 ①). null·1 = srj-1(탐욕 1회 — 본문에서 빠짐) · "
    "k > 1 = srj-2(온도 sample_temperature 로 k 개 → 표본 번호 순 처음 통과한 하나 채택, 모두 실패면 표본 0 의 사유)"
)
D_SAMPLE_TEMPERATURE = "selfrw 거부 표집 표집 온도(§28.2 — config sft.selfrw.teacher_temperature, Q2-251 ①) — samples > 1 일 때만 필수(아니면 주지 않음 — param_invalid). null 이면 본문에서 빠짐"
D_GENERATOR = (
    "selfgen — 생성 모델의 등록부 이름(config base_model.deploy_start, null 이면 짝 표의 주 모델 칸). "
    "null 이면 param_value_missing. 산출 기록 meta.selfgen.model.name 에 적힘"
)
D_GENERATOR_ENTRY = "selfgen — 생성 모델의 등록부 항목 하나(config base_model.models.<generator>). 받은 체크포인트의 repo·revision 과 대조(model.is_c_start)"
D_DEPLOY_START = "selfgen — config base_model.deploy_start(이름 | null) — model.is_c_start 의 재료"
D_PAIR = "selfgen — config base_model.instruct_pairs.<주 모델 기반 이름>(짝 공식 지시 모델 이름) — deploy_start 가 null 일 때 model.is_c_start 의 재료"
D_MAX_NEW = "selfrw — 출력 상한(토큰, config sft.selfrw.max_new — 사람 결정 Q2-247 [2] 1,024). null·pending 이면 param_value_missing"
D_FACTS = "selfrw — 자유 글 기록의 수치·조문 표기 보존 몫 하한(config sft.selfrw.facts_keep_min — Q2-247 [3] 1.0, 규칙 srw-facts-1)"
D_ON_FAIL = "selfrw — 검증 실패 처분(config sft.selfrw.on_fail — Q2-247 [4]): keep_original = 지금 응답 그대로 두고 meta.selfrw.applied false · drop = 기록을 냄"
D_SEQ_LEN = "selfrw — 학습 렌더 토큰 상한(config sft.training.seq_len) — 새 기록을 출발 모델 틀로 렌더한 토큰 수가 넘으면 seq_over"
D_TAKE = "selfgen — 원천 run 마다 생성할 수 K(config sft.selfrw.replay_take.<원천> — §22.8). sha256(sg:<seed>:<id>) 순 앞 K(기록이 적으면 전부)"
D_NUM_ENGINES = "selfrw·selfgen — 띄울 엔진 수(config compute.gpus — 기계 값). 실제 = min(이 값, 보이는 장 수), 장마다 엔진 하나. 출력 글을 바꾸지 않아 실행 열쇠 밖(cache_ignore — §22.4 ④)"
D_NUM_ENGINES_QG = (
    "qgen·qanswer(판 5 — 〔D2-1136〕 §35.20·§35.21)는 다름: 입력 청크를 청크 id 순으로 이 수만큼 균등 묶음(덩이 수 = 엔진 수)으로 나누고 실엔진은 배치 모양에 따라 글이 "
    "달라져 도구 실행 열쇠(derivation_key)·본문(content_id) 안 — 엔진 수가 바뀌면 산출 content_id 가 바뀜(파일럿 정본 = 실제 쓸 엔진 수). spine run_key 는 아래 "
    "[tool].cache_ignore(명령 구분 없는 합집합)를 따라 아직 이 칸을 빼므로 엔진 수만 바꾼 재실행을 낡음으로 보지 않음(명령별 cache_ignore 자리 없음 — 구현 기록 §39 보고)"
)
D_SEED_ALL = "엔진 씨앗 자리 · 표본 순서 sha256(rw:<seed>:<id>)(rewrite·selfrw) · 고르기 sha256(sg:<seed>:<id>)(selfgen) · 분포 격차 표본 순서의 씨앗"
D_MODE = (
    "selfrw — 자기 재작성 모드(판 4 보강 §26 — config sft.selfrw.rejection_mode, 갈래 정의 값): rewrite(기본 — 정답·참고 풀이·근거를 주고 다시 쓰게 함) | "
    "rejection(거부 표집 — 정답·참고·근거 없이 사용자 턴 그대로 풀게 해 답 일치만 채택, 불일치·자유 글은 원 응답 유지) | "
    "rejection_rewrite(판 4 보강 3 §32 — config sft.selfrw.fill_mode: 1차 거부 표집 → 1차에서 떨어진 답 줄 기록은 정답·참고 풀이·근거를 주고 다시 쓰기 · "
    "자유 글은 사실 보존 재작성 → 그래도 실패면 on_fail — 규칙 srjr-1, 표집 1회만). "
    "null·rewrite 는 resolved params 본문에서 빠짐(모드 없는 run 의 열쇠 불변). rejection 은 facts_keep_min·evidence 를 받지 않음 · "
    "rejection_rewrite 는 facts_keep_min 필수 · evidence 를 받음(rewrite 와 같음)"
)
D_LIMIT_ALL = "표본 실행(원칙 10) — rewrite·selfrw = sha256(rw:<seed>:<id>) 순 앞 N(입력이 표본이면 그 전부) · selfgen = 고른 K 안에서 앞 N"
D_ENGINE_MAX_MODEL_LEN = (
    "selfrw·selfgen — 지역 vLLM 엔진의 문맥 상한(토큰, vllm.LLM max_model_len — RG-ctx 장부 D2-0960). null = 모델 config 값 그대로(본문에서 빠짐 — 기존 run 의 열쇠 불변). "
    "31B 교사(pick5_rej31b)는 config sft.selfrw.teacher_max_model_len — 모델 config 의 262,144 로는 KV 캐시가 모자라 엔진이 뜨지 않음. "
    "selfrw 는 seq_len + max_new 이상, selfgen 은 출력 상한 1,024 + 1 이상이어야 함(아니면 param_invalid). 끝점 교사(openai_http)는 서빙 쪽 값이라 주지 않음(주면 param_invalid). "
    "주면 프롬프트 상한(규칙 rw-ctx-1 · 이 값 − 출력 상한)도 그만큼 줄어듦"
)


def _doc(text: str) -> dict[str, Any]:
    return {"doc": text}


class SelfrwParams(BaseModel):
    """명령 selfrw(§22.7). 사람 값 넷(max_new·facts_keep_min·on_fail·seq_len)의 null·pending 은 스키마가 아니라
    시작 전 검사 params.values_present 가 param_value_missing 으로 거부(계약 §22.7 오류 문구).

    판 4 보강 2(§28 — 교사 거부 표집): `model` 은 입력(checkpoint_hf — 지금·지역 교사) 또는 끝점 교사의 등록부 항목(ServedModel)이고 없을 수 있음
    (정확히 하나 — 시작 전 검사 inputs.generator_one). `rewriter`·`rewriter_entry` 는 끝점 교사에서 주지 않음(params.teacher_mode).
    값을 주면 dump 가 같으므로 학생 없는 run 의 본문 바이트는 그대로(새 칸 student·samples·sample_temperature 는 null·1 이면 본문에서 빠짐 — selfrun.body_for)."""

    model_config = _STRICT
    mixed: ArtRef
    model: ArtRef | ServedModel | None = None
    verifier: ArtRef
    evidence: list[ArtRef] | None = None
    rewriter: str | None = None
    rewriter_entry: ModelEntry | None = None
    prohibited_models: list[str]
    max_new: int | Pending | None = Field(default=None)
    facts_keep_min: float | Pending | None = Field(default=None)
    on_fail: Literal["keep_original", "drop", "pending"] | None = None
    seq_len: int | Pending | None = Field(default=None)
    num_engines: int = Field(default=1, ge=1)
    engine: Literal["vllm", "openai_http", "fake"] = "vllm"
    batch: int = Field(ge=1)
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    #: 판 4 보강 §26.2 — 맨 끝 칸(앞 칸 순서·기본값 불변). None·rewrite = 지금 경로(본문에서 빠짐 — selfrun.body_for)
    #: 판 4 보강 3 §32.2 — rejection_rewrite(1차 = rejection 길 · 2차 = rewrite 길 — 아래 pass1_rejection·fill)
    mode: Literal["rewrite", "rejection", "rejection_rewrite"] | None = None
    #: 판 4 보강 2 §28.2 — 학생 입력(있으면 교사 모드) · 문항당 표집 수 k · 표집 온도(k > 1 만). null(·samples 1)이면 본문에서 빠짐
    student: ArtRef | None = None
    samples: int | None = Field(default=None, ge=1)
    sample_temperature: float | None = Field(default=None, gt=0.0)
    #: 판 4 보강 4(§34.2 — R-srt) — 교사 생각 켬 · 생각 켬 출력 상한. null 이면 본문에서 빠짐(selfrun.body_for — 생각 끔 run 의 열쇠·바이트 불변).
    #: 계약 문안은 「맨 끝 칸」이나 RG-ctx 시험이 engine_max_model_len 을 맨 끝으로 지키므로 그 앞에 끼움(null 은 본문에서 빠져 바이트 같음)
    teacher_thinking: Literal["visible", "channel"] | None = None
    think_max_new: int | None = Field(default=None, ge=1)
    #: §34.13 ⑧(R-thsplit) — 판정 판 2 srt-2(생각 글을 학습 글에서 뺌 · 검사는 보이는 답 글에만). null = srt-1(본문에서 빠짐 — 기존 run 열쇠·바이트 불변) ·
    #: teacher_thinking 이 없으면 주면 param_invalid(selfchecks.think_findings). 자리 = teacher_thinking·think_max_new 바로 뒤(toolspec 생성 순서)
    think_rule: Literal["srt-2"] | None = None
    #: RG-ctx(D2-0960) — 맨 끝 칸. 지역 vLLM 문맥 상한(null = 모델 config 값 — 본문에서 빠짐 · selfrun.body_for)
    engine_max_model_len: int | None = Field(default=None, ge=1)

    @property
    def think(self) -> bool:
        """판 4 보강 4(§34 srt-1) — 교사 생각 켬 갈래(teacher_thinking = visible)."""
        return self.teacher_thinking == "visible"

    @property
    def srt_rule(self) -> str:
        """생각 켬 판정 판(§34.13) — think_rule 이 없으면 srt-1(지금 그대로)."""
        return str(self.think_rule or "srt-1")

    @property
    def gen_max_new(self) -> int:
        """엔진 출력 상한(요청 max_tokens) — 생각 켬 갈래 = think_max_new(§34.3 ②) · 그 밖 = max_new."""
        return int(self.think_max_new if self.think else self.max_new)  # type: ignore[arg-type]

    @property
    def rejection(self) -> bool:
        """모드 rejection 하나(§26 — 자유 글을 생성하지 않고 facts_keep_min·evidence 를 받지 않음)."""
        return self.mode == "rejection"

    @property
    def fill(self) -> bool:
        """판 4 보강 3(§32) — 모드 rejection_rewrite(1차 = rejection 길 → 2차 = rewrite 길)."""
        return self.mode == "rejection_rewrite"

    @property
    def pass1_rejection(self) -> bool:
        """1차가 거부 표집인 모드(rejection · rejection_rewrite) — 교사 모드(student)를 받을 수 있는 모드."""
        return self.mode in ("rejection", "rejection_rewrite")

    @property
    def teacher(self) -> bool:
        """교사 모드(§28) — 학생 입력이 있음."""
        return self.student is not None

    @property
    def served(self) -> bool:
        """끝점 교사(§28.1 (나)) — 파라미터 model 이 등록부 항목(ServedModel)."""
        return isinstance(self.model, ServedModel)

    @property
    def k(self) -> int:
        """문항당 표집 수 — null 이면 1(srj-1 탐욕 1회)."""
        return int(self.samples or 1)

    @field_validator("max_new", "seq_len")
    @classmethod
    def _pos_int(cls, v: Any) -> Any:
        if isinstance(v, int) and v < 1:
            raise ValueError("1 이상의 정수여야 함")
        return v

    @field_validator("facts_keep_min")
    @classmethod
    def _share(cls, v: Any) -> Any:
        if isinstance(v, float | int) and not 0.0 <= float(v) <= 1.0:
            raise ValueError("0~1 의 수여야 함")
        return v


class SelfgenParams(BaseModel):
    """명령 selfgen(§21.9 — K 자리는 §22.8 의 take 로 바뀜: sc_max_records·sc_general_ratio 를 두지 않음)."""

    model_config = _STRICT
    records: ArtRef
    model: ArtRef
    generator: str | None
    generator_entry: ModelEntry
    deploy_start: str | None
    pair: str | None
    prohibited_models: list[str]
    take: int | Pending | None = None
    num_engines: int = Field(default=1, ge=1)
    engine: Literal["vllm", "fake"] = "vllm"
    batch: int = Field(ge=1)
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    #: RG-ctx(D2-0960) — 맨 끝 칸(SelfrwParams 와 같은 뜻). null 이면 본문에서 빠짐
    engine_max_model_len: int | None = Field(default=None, ge=1)

    @field_validator("take")
    @classmethod
    def _pos_take(cls, v: Any) -> Any:
        if isinstance(v, int) and v < 1:
            raise ValueError("1 이상의 정수여야 함")
        return v


# ════════════════════ 판 5 — qgen(§35.18) ════════════════════

D_CHUNKS = "qgen — 원문 청크 source_chunks(여럿 — chunk split·sample 산출, 원천 하나에 run 하나가 기본 · 파일럿은 층이 섞인 표본 산출 하나). spine 이 consumes.chunks 를 해석해 넣음"
D_REGISTRY = "qgen — 보존 단위 목록 id_registry(pbench — 제어 입력). 보존 문서·조항에 걸친 청크는 계획하지 않음(qg.held_out — D2-0497 ②)"
D_SEEDS = (
    "qgen — 사람 저작 기출꼴 예시 씨앗 sft_jsonl(여럿 · 선택 · SFT 만 — §35.8 ④). 첫 파일럿 회차는 배선하지 않음. "
    "씨앗 거름(ndb-1)에 지문 목록(leak_list — eval_leak_fingerprints)이 필요한데 그 타입이 아직 없어 이 판은 씨앗을 받으면 input_invalid"
)
D_GENERATOR_NAME = "qgen — 생성기 등록부 이름(config qa.gen.generator — gemma-4-31b-it, D2-1010). 산출 머리·후보 gen.model.name. null 이면 param_value_missing"
D_PROFILE = (
    "qgen — 용도 프로필 덩이(config qa.gen.cpt · qa.gen.sft · qa.gen.rl 통째 — §35.18): mode · max_facts_per_chunk · forms_per_fact(cpt) · "
    "four_form_min_share(cpt) · answer_form(cpt) · overgen · blind_solves · audit_max_error · forms(cpt = 원천 갈래 → 꼴 목록, sft·rl = 꼴 목록) · "
    "form_shares(sft) · scenario_mcq_max_share(sft) · seed_k(sft). 모르는 칸은 거부"
)
D_REPORT_ONLY = (
    "qgen — 첫 파일럿에서 적중만 세고 탈락에 쓰지 않는 새 의미 검사 이름(config qa.gen.checks_report_only — §35.10 거름 권한 표). "
    "qg.scope_kept·qg.distractor_rules·qg.option_len_cv·qg.scenario_decides·qg.seed_copy·qv.axis.* 만 받음(구조·운영된 규칙은 처음부터 탈락 — params.profile)"
)
D_STRATA = (
    "qgen — 원천 갈래 표(갈래 → 기록 source 이름 목록 — config synth.generation.pilot.strata 와 같은 값). 청크에 파일럿 층(metadata.chunk.pilot.stratum)이 "
    "있으면 그것이 먼저. 갈래가 정해지지 않은 청크는 허용 꼴이 없음(계획만 하고 자리 0 — counts.slots_skipped.no_stratum)"
)
D_SELF_SOLVE_K = "qgen — 31B 재풀이 꼬리표 수(config qa.gen.self_solve_k 1 · 파일럿 qa.gen.pilot.self_solve_k 4 — §35.10). 거름에 쓰지 않음"
D_THINK_MAX_NEW = (
    "qgen — 생각 켬 생성의 출력 상한(토큰 — 생각 칸 + 보이는 답 글, config sft.selfrw.teacher_think_max_new 4,096). 요청 max_tokens · "
    "selfrw(판 4 보강 4 §34.2 — srt-1) = teacher_thinking 이 있을 때만 필수(없으면 주지 않음 — param_invalid) · null 이면 본문에서 빠짐"
)
D_THINK_RULE = (
    "selfrw 교사 생각 켬의 판정 판(§34.13 — 갈래 정의 값 · config sft.selfrw.teacher_think_rule 을 그 run 만 읽음): null = srt-1(새 응답 = 생각 글 + 빈 줄 + 보이는 답 — "
    "지금, 본문에서 빠짐) | srt-2 = 생각 글을 학습 글에서 빼고(새 응답 = 보이는 답 A′ 만) 검사는 A′ 에만 — 생각 글의 숨은 근거·한글 몫·특수 글자는 진단 셈(measure diag)으로만. "
    "teacher_thinking 이 없으면 주지 않음(param_invalid)"
)
D_ANSWER_RULE = "qanswer 응답 규칙 판(§34.13 ⑧): null = qa-ans-1(srt-1 — 지금, 본문에서 빠짐) | qa-ans-2 = 생각 글을 학습 글에서 뺌(srt-2 — 기록 meta.rule_version = qa-ans-2)"
D_TEACHER_THINKING = (
    "selfrw 교사 생각 켬(판 4 보강 4 §34.2 — config sft.selfrw.teacher_thinking_form, 갈래 정의 값): null = 생각 끔(지금 — 본문에서 빠짐) | "
    "visible = 31B 가 생각 켬으로 풀고 생각 글을 「보이는 풀이 → 답 줄」 응답으로 옮겨 담음(규칙 srt-1 — 교사 모드 · 지역 교사 · mode rejection·rejection_rewrite · "
    "samples 1 만) | channel = 생각 칸 그대로 학습(Q2-258 (나)) — 이 판에서는 받지 않음(param_invalid)"
)
D_MAX_NEW_QG = (
    "qgen — 보이는 답 글(생각 칸 밖)의 상한(토큰, config sft.selfrw.max_new) — 넘으면 qg.truncated"
)


D_GEN_RULE = (
    "qgen(선택 — §35.27·§35.29 ②) — 생성 규칙 판: qg-gen-1(판 1) | qg-gen-2(판 2 — 계획 지정 구절 plan_span · 자기 문서 이름 조각·조문 인정 · 이름 구간 가린 답 노출 · "
    "출처 표지 qg.source_attributed · 잘림 → 생각 끔 재시도 · 빈 계획 사유 · claim 종류) | qg-gen-3(판 3 §35.32 — 판 2 전부 + 원천별 출처 표지 재료 src-mark-1 · "
    "출처 특정 검사 qg.source_specific 처음부터 탈락 · 지시문 QG_PROMPT_V3). 주지 않으면(null) resolved params 본문에서 칸이 빠져 판 1 바이트 그대로"
)
D_SS_REPORT_ONLY = (
    "qgen(선택 — 판 3 gen_rule qg-gen-3 만 · §35.32 ⑤ ⓑ·ⓒ) — qg.source_specific 를 「보고만」으로 둘 원천 행 목록(precedent · law · admrule · annex · kci · "
    "cited_case — 계약 표 QG_SOURCE_MARKS_V1 의 행). 그 행 후보는 검사가 실패해도 버리지 않고 꼬리표 report_only:qg.source_specific 만 붙임. "
    "주지 않으면 본문에서 칸이 빠짐(모든 행 탈락)"
)
D_VERIFY_RULE = (
    "qverify(선택 — §35.27 ⑤·§35.28·§35.29 ②) — 검증 규칙 판: qv-1(판 1) | qv-2(판 2 — 자리 고르기 qv-pick-2 답 비노출 둘째 순위 · coverage 판 2 칸 qv-cov-2 · "
    "기록 meta.gen.pick) | qv-3(판 3 §35.36 — 판 2 전부 + 범위·양태 축을 인용 축 scope_terms·modality_quote 로 바꾸고 출처 특정·질문 결정성 인용 축을 더함 · "
    "「모델은 인용, 판정은 코드」 · 처분 줄 checks·votes·cf(축별 반사실 처분) · 권한 표 판 filter_table · 머리 judge_pack). "
    "판 2·판 3 후보 산출(gen_rule qg-gen-2·qg-gen-3)은 판 2·판 3 으로만 받음. 주지 않으면 본문에서 칸이 빠져 판 1 바이트 그대로"
)
D_AXES_RULE = (
    "inspect-sheet·inspect-import(선택 — §35.26 ⑤′·§35.29 ②) — 판정 축 판: qg-insp-1(판 1 — QG_INSPECT_AXES_V1) | qg-insp-2(판 2 — QG_INSPECT_AXES_V2 · "
    "하위 코드 · 쌍·청크(두 세션)·탐침 항목 · coverage) | qg-insp-3(판 3 §35.36 — 판 2 전부 + 시트 열쇠의 검사 결과 · 심은 사본(표시 없이 섞음) · "
    "응답 탈락 층 ⓡb · 짝 대조 compare_report · 두 관점 지표 · 검사 단위 혼동행렬 · 민감도·등급). 시트와 반입이 같은 판이어야 함. 주지 않으면 본문에서 칸이 빠져 판 1 바이트 그대로"
)
D_PLANT_RULE = (
    "qverify(선택 — §35.36 ⑥ · verify_rule qv-3 run 만) — 심은 결함 규칙 plant-1(QV_PLANT_V1): 후보 가운데 sha256(plant:<seed>:<id>) 순으로 기반 문항을 골라 "
    "코드가 결함을 심은 사본을 같은 검증 호출에 섞어 보냄 · 사본은 산출 records 에 넣지 않고 보고 qv_report.planted 에만(사후 검사 qv.plant_isolated). "
    "주지 않으면 본문에서 빠짐"
)
D_PLANT_PER_KIND = (
    "qverify(plant_rule 을 줄 때 필수 — 사람 결정 D2-1283 「심은 결함 묶음당 8」, config qa.gen.filter.plant.per_kind) — 결함 종류마다 심을 사본 수"
    "(용도마다 종류 넷 → 2 = 묶음당 8). null 이면 plant_rule 을 받지 않음(param_value_missing)"
)
D_FILTER_TABLE = (
    "qverify(verify_rule qv-3 일 때 필수 — §35.36 ②⑥ 권한 표 판, config qa.gen.filter.tables.<판> 하나 + 이름): {name, report_only[검사], votes_drop_at_k}. "
    "판 3 새 축 넷과 일반 지식 가운데 report_only 밖 = 탈락 권한(승격은 축 하나씩 — D2-1276 (나)). 출처 특정·질문 결정성은 탈락 사유 닫힌 목록에 자리가 없어 "
    "보고만으로만 받음(계약 보완 전 — 구현 기록 §45). votes_drop_at_k = 반복 판정 k ≥ 이 값을 결함 신호로(null = 첫 호출 하나 — 사람 결정 D2-1283 ③: 기본 단일 판정, "
    "다수결은 짝 대조로 순효과가 확인된 검사의 새 권한 표 판에서만)"
)
D_VOTES_M = (
    "qverify(선택 — §35.36 ④ 측정 갈래 · verify_rule qv-3 만) — 새 축 넷의 호출 수 m(씨앗만 다르게 · 같은 지시). 1(기본) = 반복 없음 · 3 = 일치 수 꼬리표 측정. "
    "주지 않으면 본문에서 빠짐(= 1)"
)
D_BIAS_PROBE = (
    "qverify(선택 — verify_rule qv-3 만 · 장부 D2-1285 ② 판정자 편향 짝 보고): swap-1 = 4지 일반 후보의 첫 맹검 풀이를 보기 순서를 뒤집은 글로 같은 씨앗에 한 번 더 부름 → "
    "정답 일치가 뒤집힌 몫을 정답 보기 길이 차이 칸·정답 위치별로(보고만 — 처분에 쓰지 않음 · 같은 모델 반복은 독립 감사자로 세지 않음). 주지 않으면 본문에서 빠짐"
)
D_COMPARE_REPORT = (
    "inspect-sheet(선택 — qg-insp-3 만 · §35.36 ②′ 짝 대조) — 같은 후보 산출을 다른 판정판·반복으로 판정한 qv_report 하나 이상: [0] = 기존판 ⓐ · [1] = 기존판 반복 ⓑ(잡음 폭). "
    "이 run 의 verify_report(target) = 신규판 ⓒ. 모두 parent_content_id 가 cands 와 같아야 함(inputs.compare_same_cands)"
)
D_SENS_MIN = (
    "inspect-import·insp-tally(선택 — 사람 결정 D2-1283 ② 0.5 · config qa.gen.inspect.mass.sensitivity_min) — 판정자 심은 결함 탐지율 기준: 묶음 관측 탐지율 < 이 값 → 경보(LOW) · "
    "단측 95% 정확 이항 하한 ≥ 이 값 → 「기준 충족」(MEASURED — 묶음 하나로는 드물고 insp-tally 같은 판정판 누적으로) · 분모 = 기반 문항 독립 판독분만 · 유효 분모 0 → UNDECIDED. "
    "null 이면 늘 UNDECIDED"
)
D_FILTER_TARGETS = (
    "inspect-import·insp-tally(선택 — 사람 결정 D2-1283 ① · config qa.gen.filter.targets) — 용도별 {residual_max = 필터 뒤 남는 결함 경보선(CPT 0.20 · SFT 0.15 · RL 0.10)}. "
    "판정자 기준 잔존 결함률(통과 가운데 결함 — 원천 층 가중 추정)이 넘으면 경보(관문 아님). 잘못 버림은 목표 없이 출고 재현율·비용만 보고. null 이면 경보 null"
)
D_INSP_MASS = (
    "inspect-sheet(선택 — qg-insp-3 생산 묶음 표본 · 사람 결정 D2-1283 ② · config qa.gen.inspect.mass): {pass_per_source = 검증 통과 원천별 5 · vdrop_per_reason = 검증 탈락 사유별 3 · "
    "gdrop_per_reason = 생성 탈락 사유별 2}(고정 수 — 모집단이 작으면 전수). 주면 비율 칸(accepted_share·dropped_share·min_per_stratum)은 표본 수에 쓰지 않고 청크 층·같은 사실 쌍은 두지 않음"
    "(포괄률은 소표본 ⓠ 몫 — §35.36 ② 5) · 다시 판독은 repeat_share(D2-1283 0.20). 주지 않으면 본문에서 빠짐(개발 소표본 — 비율 규칙)"
)
D_INSPECTIONS = "insp-tally — 판정 반입 qgen_inspection 여럿(qg-insp-3 · 샤드마다). 같은 용도 · 규칙 판 · 권한 표 판 · 끝점 계열 · 판정자 판(판정 모델 + 지시서 sha)끼리 묶어 첫 판독 혼동행렬을 가중 합산"
D_QUALITY_FROM = (
    "inspect-sheet(qg-insp-3 · CPT · compare_report 가 있을 때만 · 선택 — R-qg-mass-b · 설계 리뷰 135845Z ①): base = 판 2 품질(ⓠ) 표본을 compare_report[0](기존판)의 실제 채택 집합에서 "
    "층 ⓠ(q|<원천>)로 뽑음(층 ⓐ 와 같은 해시 순 sha256(\"insp:<seed>:<id>\") · 같은 몫) — 이미 다른 층 표본인 문항은 그 첫 판독을 재사용(표지만 더함) · 빠진 것만 새로 더함 · "
    "청크 층 ⓚ 의 문항 = 같은 청크의 기존판 채택 문항(ⓠ2 분모). 주지 않으면 본문에서 빠짐(대상 판 ⓐ 통과층 · 대상 판 채택 — 지금)"
)
D_FOCUS_IDS = (
    "inspect-sheet(선택 — §35.34 ⑨ VX-0 · R-vx): qv-compare --json 산출 파일의 경로(저장소 뿌리 기준 상대)·sha256 — 주면 층화 표집 대신 그 파일의 focus_ids"
    "(끝점만 다른 두 qverify 의 처분 뒤바뀐 후보) 전부를 시트에 실음(층마다 그 id 만 · 청크 층·생성 탈락 층은 비고 · 다시 판독 몫은 repeat_share 그대로). "
    "mass·quality_from 과 함께 받지 않음. 주지 않으면 본문에서 칸이 빠져 지금 바이트 그대로"
)
D_VERIFIED = "qg-tally — 샤드 검증 산출 qgen_verified_jsonl 여럿(mode cpt — qverify 산출). 계보(manifest.parents 의 cands · chunks)에서 후보 머리·샤드 표지를 읽음"
D_LIST = "qg-tally — 목록 source_chunks 하나(제어 입력 — chunk select 목록 산출 · 소표본이면 그 표본 산출). 남은 청크 = 목록 청크 − 샤드가 다룬 청크 · scope all 이면 분할 검사"
D_RATIO_BAND = "qg-tally — 양 범위 [하한, 상한](config qa.gen.qty.criteria.ratio_band — 사람 결정 D2-1271 ② [0.7, 1.5]) — 파생 없이 목표 점검(qg-noderiv-1)의 유일한 문턱 · 보고만. 주지 않으면 band_place null"
D_BAND_SOURCES = "qg-tally(선택) — 양 범위를 볼 원천 목록(§35.35 ④ ⓠ4 파동 1 층 — 예 law · admrul · police_manual · police_textbook). 주지 않으면 전체 비"
D_GPUS = "qg-tally(선택) — 남은 일수 어림의 장 수(config compute.gpus — 기계 값 · 8). 주지 않으면 days_left null"
D_SCOPE = "qg-tally — upto = 그때까지 검증이 끝난 샤드 묶음(분할 검사 없음) · all = 마지막 묶음(사후 검사 tally.partition — 샤드 번호 0..K−1 하나씩 · 청크 합집합 = 목록)"
#: 규칙 판 파라미터(§35.29 ②) — null 이면 resolved params 본문에서 뺌(판 1 run 의 content_id·실행 열쇠 그대로)
RULE_PARAMS = ("gen_rule", "verify_rule", "axes_rule")
#: 판 3 판정 필터 칸(§35.36 — R-qv3) — null 이면 본문에서 뺌(판 1·2 run 의 바이트·열쇠 그대로)
QV3_PARAMS = (
    "plant_rule",
    "plant_per_kind",
    "filter_table",
    "votes_m",
    "bias_probe",
    "compare_report",
    "sensitivity_min",
    "filter_targets",
    "mass",
)
#: 서빙 손잡이(§35.33 ② qg-eff-1 — qgen 만 · R-qg-serve) — 주지 않으면(null) 본문에서 빠져 판 1·2·3 산출 바이트 그대로
SERVE_PARAMS = (
    "engine_fill",
    "engine_tp",
    "engine_mem_util",
    "engine_prefix_cache",
    "engine_max_batched_tokens",
    "engine_batch_invariant",
    "group_rule",
    "group_requests",
)
#: 판정자 판(장부 D2-1290 ⑧ — 감사 QF13) — qg-insp-3 반입만 · null 이면 본문에서 뺌(판 1·2 반입·그 전 판 3 반입의 바이트·열쇠 그대로)
INSP3_PARAMS = ("judge_instructions", "quality_from")
#: VX-0 재판독(§35.34 ⑨ — R-vx) — null 이면 본문에서 뺌(지금 시트의 바이트·열쇠 그대로)
VX_PARAMS = ("focus_ids",)
#: 판 3 선택 파라미터(§35.32 ⑤ ⓑ) — 규칙 판 파라미터처럼 null 이면 본문에서 뺌
NULL_DROP_PARAMS = (
    *RULE_PARAMS,
    "source_specific_report_only",
    *SERVE_PARAMS,
    *QV3_PARAMS,
    *INSP3_PARAMS,
    *VX_PARAMS,
)
D_ENGINE_FILL = (
    "qgen(선택 — §35.33 ② 서빙 손잡이) — 채움 방식: static(덩이 요청을 batch 개씩 잘라 조각마다 엔진 호출 — 지금) | continuous(덩이의 탐욕 요청 전부·"
    "표집 요청 전부를 각각 엔진 호출 한 번에 넣고 엔진이 max_num_seqs(= batch) 자리를 끝나는 대로 채움). 실행 열쇠 안. 주지 않으면 본문에서 칸이 빠져 지금 바이트 그대로"
)
D_ENGINE_TP = (
    "qgen(선택 — §35.33 ②) — 엔진 하나의 텐서 병렬 장 수: 1 | 2. 2 면 엔진 자리 = 장 둘 묶음(엔진 수 = min(num_engines, 보이는 장 ÷ 2)) · "
    "engine_tp × num_engines > 보이는 장 이면 시작 전 거부(env.gpu). 실행 열쇠 안(합산 순서가 바뀜). 주지 않으면 본문에서 빠짐(= 1)"
)
D_ENGINE_MEM_UTIL = "qgen(선택 — §35.33 ②) — vLLM gpu_memory_utilization 0.5~0.98(KV 풀 크기 → 선점 · 배치 구성). 실행 열쇠 안. 주지 않으면 엔진 판 기본값"
D_ENGINE_PREFIX_CACHE = (
    "qgen(선택 — §35.33 ② · ③ ④) — true = vLLM prefix caching 켬 + **덩이 시작마다 캐시 비움**(reset_prefix_cache — 실패하면 run 실패) · "
    "덩이 사이에 엔진 상태가 남지 않게. 실행 열쇠 안. 주지 않으면 끔(지금)"
)
D_ENGINE_MAX_BATCHED = "qgen(선택 — §35.33 ②) — chunked prefill 걸음당 토큰 예산(vLLM max_num_batched_tokens) · batch 이상. 실행 열쇠 안. 주지 않으면 엔진 판 기본값"
D_ENGINE_BATCH_INVARIANT = "qgen(선택 — §35.33 ②) — false = vLLM 배치 불변 모드(VLLM_BATCH_INVARIANT) 끔 · true = 지금과 같은 켬을 명시. 실행 열쇠 안. 주지 않으면 켬(지금)"
D_GROUP_RULE = (
    "qgen(선택 — §35.33 ② 덩이 규칙) — even(입력 청크를 num_engines 묶음에 균등 분할 — 지금) | fixed(단계마다 요청을 (청크 id, 요청 id) 순으로 세워 "
    "group_requests 개씩 끊은 덩이를 엔진 일꾼이 대기열에서 가져감 — 덩이 구성이 엔진 수와 무관). ★ fixed 에서도 num_engines 는 본문·실행 열쇠에 남음"
    "(실엔진 1 대 2 이상 바이트 동일 증명 전 — 리뷰 080207Z ①). 주지 않으면 본문에서 빠짐(= even)"
)
D_GROUP_REQUESTS = (
    "qgen(group_rule fixed 일 때만 · 필수) — fixed 덩이 크기 R(요청 수). 실행 열쇠 안"
)
SourceMarkRow = Literal["precedent", "law", "admrule", "annex", "kci", "cited_case"]


def body_params(p: BaseModel) -> dict[str, Any]:
    """resolved params 본문 — model_dump(json) 에서 값이 null 인 규칙 판 파라미터를 뺌(§35.29 ② — 주지 않은 run 은 판 1 바이트)."""
    d = p.model_dump(mode="json")
    for k in NULL_DROP_PARAMS:
        if k in d and d[k] is None:
            del d[k]
    return d


class QgProfile(BaseModel):
    """용도 프로필 덩이(§35.18 — config qa.gen.<용도> 통째). 사람 값·설계 값이 섞여 있음(설정 주석 표시) — 도구는 칸 꼴만 보고 값은 그대로 씀."""

    model_config = _STRICT
    mode: Literal["cpt", "sft", "rl"]
    max_facts_per_chunk: int = Field(ge=1)
    forms_per_fact: int | None = Field(default=None, ge=1)
    four_form_min_share: float | None = Field(default=None, ge=0.0, le=1.0)
    answer_form: str | None = None
    overgen: int = Field(ge=1)
    blind_solves: int | None = Field(default=None, ge=1)
    audit_max_error: float | None = Field(default=None, ge=0.0, le=1.0)
    forms: dict[str, list[str]] | list[str]
    form_shares: dict[str, float] | None = None
    scenario_mcq_max_share: float | None = Field(default=None, ge=0.0, le=1.0)
    seed_k: int | None = Field(default=None, ge=1)


class QgenParams(BaseModel):
    """명령 qgen(§35.5·§35.18). 입력 역할 = chunks(many)·generator·registry·evidence(선택)·seeds(선택). 끝점 없음(31B 지역 vLLM · 생각 켬)."""

    model_config = _STRICT
    chunks: list[ArtRef] = Field(min_length=1)
    generator: ArtRef
    registry: ArtRef
    evidence: list[ArtRef] | None = None
    seeds: list[ArtRef] | None = None
    generator_name: str | None = None
    generator_entry: ModelEntry
    prohibited_models: list[str]
    mode: Literal["cpt", "sft", "rl"]
    profile: QgProfile
    checks_report_only: list[str]
    strata: dict[str, list[str]] | None = None
    self_solve_k: int = Field(default=1, ge=1)
    engine_max_model_len: int | None = Field(default=None, ge=1)
    think_max_new: int = Field(ge=1)
    max_new: int = Field(ge=1)
    num_engines: int = Field(default=1, ge=1)
    engine: Literal["vllm", "fake"] = "vllm"
    batch: int = Field(ge=1)
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    gen_rule: Literal["qg-gen-1", "qg-gen-2", "qg-gen-3"] | None = None
    source_specific_report_only: list[SourceMarkRow] | None = Field(default=None, min_length=1)
    #: 서빙 손잡이(§35.33 ② — R-qg-serve) · 모두 null 이면 본문에서 빠짐(NULL_DROP_PARAMS)
    engine_fill: Literal["static", "continuous"] | None = None
    engine_tp: Literal[1, 2] | None = None
    engine_mem_util: float | None = Field(default=None, ge=0.5, le=0.98)
    engine_prefix_cache: bool | None = None
    engine_max_batched_tokens: int | None = Field(default=None, ge=1)
    engine_batch_invariant: bool | None = None
    group_rule: Literal["even", "fixed"] | None = None
    group_requests: int | None = Field(default=None, ge=1)

    @property
    def continuous(self) -> bool:
        """연속 채움(§35.33 ②) — engine_fill = continuous 를 준 run 만."""
        return self.engine_fill == "continuous"

    @property
    def tp(self) -> int:
        """엔진 하나의 장 수(§35.33 ②) — 주지 않으면 1(§7 결정 조건)."""
        return int(self.engine_tp or 1)

    @property
    def fixed_groups(self) -> bool:
        """덩이 규칙 fixed(§35.33 ②) — group_rule = fixed 를 준 run 만."""
        return self.group_rule == "fixed"

    def serve_init(self) -> dict[str, Any] | None:
        """엔진 init 요청의 서빙 칸 — 준 손잡이만(엔진 몫: tp · mem_util · prefix_cache · max_batched_tokens · batch_invariant · fill).
        아무 서빙 손잡이도 주지 않았으면 None(init 요청 글이 지금 그대로). 하나라도 주면 엔진 지표(선점 수)를 켬."""
        if all(getattr(self, k) is None for k in SERVE_PARAMS):
            return None
        d: dict[str, Any] = {"metrics": True}
        for k, name in (("engine_fill", "fill"), ("engine_tp", "tp"), ("engine_mem_util", "mem_util"),
                        ("engine_prefix_cache", "prefix_cache"), ("engine_max_batched_tokens", "max_batched_tokens"),
                        ("engine_batch_invariant", "batch_invariant")):  # fmt: skip
            v = getattr(self, k)
            if v is not None:
                d[name] = v
        return d

    @property
    def v2(self) -> bool:
        """판 2 지침(§35.27) — gen_rule = qg-gen-2 를 준 run, 그리고 판 2 전부를 가진 판 3(qg-gen-3 · §35.32) run."""
        return self.gen_rule in ("qg-gen-2", "qg-gen-3")

    @property
    def v3(self) -> bool:
        """판 3 출처 특정(§35.32) — gen_rule = qg-gen-3 를 준 run 만."""
        return self.gen_rule == "qg-gen-3"


# ════════════════════ 판 5 — qverify(§35.5 · §35.11 · §35.18 — R-qg2) ════════════════════

D_CANDS = "qverify — 문답 후보 qgen_candidates 하나(qgen 산출 — 부모). spine 이 consumes.cands 를 해석해 넣음"
D_BLOCKLIST = "qverify — 차단목록 blocklist(pbench holdout — 제어 입력). 파생 층 norm-1 열쇠에 걸린 문항은 뺌(사유 blocklist)"
D_LEAK_LIST = (
    "qverify — 다섯 평가 몫 지문 목록 eval_leak_fingerprints(eval leakprint — 제어 입력, **필수**: 없으면 시작하지 않음 §35.13 ③). "
    "spine 이 consumes.leak_list 를 해석해 넣음(R-ndb · D2-1092)"
)
D_START_MIX = "qverify(RL 만 — 필수) — RL 출발 모델이 학습한 최종 혼합 mixed_training_jsonl(제어 입력 — 용도 간 겹침 qv-xmode-1 재료, §35.13 ①′)"
D_START_TRAINED = (
    "qverify(RL 만 — 필수) — 그 학습 run 을 RL 출발 저장점과 함께 돌린 sft trained-ids 산출(sft_trained_ids — sft.md §42.32 · 제어 입력). "
    "spine 이 consumes.start_trained 를 해석해 넣음(R-qg 보강 2 — 소비 역할). ids.json.records_content_id ≠ start_mix 이거나 ids.json.checkpoint 가 null 이면 거부(inputs.start_trained_pair)"
)
D_VERIFY = (
    "qverify — 검증 설정 덩이(config qa.gen.verify 통째 — §35.18): method · method_compare · mismatch_rule · effort · max_tokens · temperature · "
    "seeds(둘) · missing_retry · missing_max_share · abort_after_consecutive_failures · probe_calls. 모르는 칸은 거부"
)
D_METHOD = (
    "qverify — 검증 방식(갈래 정의 값 — config qa.gen.verify.method · 방식 대조 run 은 qa.gen.verify.method_compare): blind2(제안 — gpt-oss 맹검 두 번 · "
    "유일성 · 축 질문) | teacher_vote(종전 추천 — qgen 의 31B 재풀이 꼬리표 k ≥ 4 다수결 + 인용 일치 ≥ 1, 끝점 호출 없음). null = verify.method"
)
D_VERIFIERS = "qverify — 판정자 목록(config qa.gen.verifiers) · 참고 비교 행 목록(qa.gen.reference_verifiers) — params.verifier_listed(파라미터 model.name 이 둘 가운데)"
D_AUDIT = "qverify — 감사 표본 뽑기 qa-audit-1(§35.16): 씨앗(sha256(audit:<seed>:<id>) 순) · 층 A 크기 n(Q2-274 추천 150 — 사람 값, 채택이 적으면 전수)"


class QvVerify(BaseModel):
    """검증 설정 덩이(§35.18 — config qa.gen.verify 통째). 사람 값(mismatch_rule — Q2-268)·설계 값이 섞임."""

    model_config = _STRICT
    method: Literal["blind2", "teacher_vote"]
    method_compare: Literal["teacher_vote"] | None = None
    mismatch_rule: Literal["two_mismatch_drop", "all_must_match"]
    effort: Literal["low", "medium", "high"]
    max_tokens: int = Field(ge=1)
    temperature: float = Field(ge=0.0)
    seeds: list[int] = Field(min_length=2, max_length=2)
    missing_retry: int = Field(ge=0)
    missing_max_share: float = Field(ge=0.0, le=1.0)
    abort_after_consecutive_failures: int = Field(ge=1)
    probe_calls: int = Field(ge=1)


class QvFilterTable(BaseModel):
    """권한 표 판 하나(§35.36 ②⑥ — config qa.gen.filter.tables.<판> + 그 판 이름). 샤드 검증 run 은 자기가 쓰는 판 하나만 받음(끝난 샤드 열쇠 불변)."""

    model_config = _STRICT
    name: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_.-]+$")
    report_only: list[str]
    votes_drop_at_k: int | None = Field(default=None, ge=1)


class TargetPair(BaseModel):
    """용도 하나의 남는 결함 경보선(사람 결정 D2-1283 ① — 관문 아님 · 보고 대조값)."""

    model_config = _STRICT
    residual_max: float | None = Field(default=None, ge=0.0, le=1.0)


class InspMass(BaseModel):
    """생산 묶음 판정 표본 고정 수(사람 결정 D2-1283 ② — config qa.gen.inspect.mass 의 표본 칸)."""

    model_config = _STRICT
    pass_per_source: int = Field(ge=1)
    vdrop_per_reason: int = Field(ge=1)
    gdrop_per_reason: int = Field(ge=1)


class FilterTargets(BaseModel):
    model_config = _STRICT
    cpt: TargetPair | None = None
    sft: TargetPair | None = None
    rl: TargetPair | None = None


class QverifyParams(BaseModel):
    """명령 qverify(§35.5 · §35.11 · §35.13 · §35.18). 입력 역할 = cands·chunks(many)·registry·blocklist·verifier·student(+ RL: start_mix·start_trained) ·
    지문 목록 leak_list(필수 — 소비 역할, R-ndb). 판정자 = each_model 파라미터 model(gpt-oss 등록부 항목 + name·use — 끝점 env)."""

    model_config = _STRICT
    cands: ArtRef
    chunks: list[ArtRef] = Field(min_length=1)
    registry: ArtRef
    blocklist: ArtRef
    leak_list: ArtRef | None = None
    verifier: ArtRef
    student: ArtRef
    start_mix: ArtRef | None = None
    start_trained: ArtRef | None = None
    model: ServedModel | None = None
    profile: QgProfile
    verify: QvVerify
    method: Literal["blind2", "teacher_vote"] | None = None
    checks_report_only: list[str]
    verifiers: list[str] | None = None
    reference_verifiers: list[str] | None = None
    audit_seed: int = Field(default=0, ge=0)
    audit_n: int = Field(default=150, ge=1)
    engine: Literal["openai_http"] = "openai_http"
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    verify_rule: Literal["qv-1", "qv-2", "qv-3"] | None = None
    #: 판 3(§35.36 — R-qv3) · null 이면 본문에서 빠짐
    plant_rule: Literal["plant-1"] | None = None
    plant_per_kind: int | None = Field(default=None, ge=1)
    filter_table: QvFilterTable | None = None
    votes_m: int | None = Field(default=None, ge=1, le=5)
    bias_probe: Literal["swap-1"] | None = None

    @property
    def v2(self) -> bool:
        """판 2 이상 검증 규칙(§35.27 ⑤ · §35.28) — verify_rule = qv-2 · qv-3(판 3 은 판 2 전부 + 새 축 — §35.36)."""
        return self.verify_rule in ("qv-2", "qv-3")

    @property
    def v3(self) -> bool:
        """판 3 검증 규칙(§35.36 — 인용 축 넷 · 꼬리표 · 권한 표 판 · 심기)."""
        return self.verify_rule == "qv-3"

    @property
    def m(self) -> int:
        return int(self.votes_m or 1)

    @property
    def mode(self) -> str:
        return self.profile.mode

    @property
    def how(self) -> str:
        """실제 검증 방식(method 가 없으면 verify.method)."""
        return self.method or self.verify.method


# ════════════════════ 판 5 — qanswer(§35.5 · §35.12 · §35.18 — R-qg3) ════════════════════

D_ITEMS = "qanswer — 검증 문답 qgen_verified_jsonl 하나(qverify 산출 — 부모, mode = sft 만). spine 이 consumes.items 를 해석해 넣음"
D_QA_MODEL = (
    "qanswer — 풀이 주장 대조 qa-claim-1 의 판정자(gpt-oss) — 레시피 each_model {list: qa.gen.verifiers, use: generator} 가 넣는 등록부 항목 + name·use"
    "(끝점 env PMODEL_ENDPOINT). 31B 응답 작성기는 입력 generator(지역 vLLM)"
)


class QanswerParams(BaseModel):
    """명령 qanswer(§35.5 · §35.12 · §35.18 — R-qg3). 입력 역할 = items(qverify 산출 — 부모)·generator(31B — 지역 vLLM 생각 켬)·student(학생 —
    토큰 셈)·chunks(같은 참조)·registry(보존 단위 — 〔R-qg3 보고〕 계약 표 §35.5 에 없으나 상속 요구 split.no_registered_units 가 부모 id_registry 를 요구)·
    verifier·evidence(선택). 판정자 = each_model 파라미터 model(gpt-oss — 풀이 주장 대조). 응답 규칙 qa-ans-1(srt-1 · srjr-1 2차 재사용)."""

    model_config = _STRICT
    items: ArtRef
    generator: ArtRef
    student: ArtRef
    chunks: list[ArtRef] = Field(min_length=1)
    registry: ArtRef
    verifier: ArtRef
    evidence: list[ArtRef] | None = None
    model: ServedModel | None = None
    generator_name: str | None = None
    generator_entry: ModelEntry
    prohibited_models: list[str]
    profile: QgProfile
    verify: QvVerify
    audit_seed: int = Field(default=0, ge=0)
    audit_n: int = Field(default=150, ge=1)
    engine_max_model_len: int | None = Field(default=None, ge=1)
    think_max_new: int = Field(ge=1)
    #: §34.13 ⑧(R-thsplit) — 응답 규칙 판 2 qa-ans-2(srt-2 — 생각 글을 학습 글에서 뺌). null = qa-ans-1(본문에서 빠짐 — 기존 run 열쇠·바이트 불변)
    answer_rule: Literal["qa-ans-2"] | None = None
    max_new: int = Field(ge=1)
    seq_len: int = Field(ge=1)
    num_engines: int = Field(default=1, ge=1)
    engine: Literal["vllm", "fake"] = "vllm"
    batch: int = Field(ge=1)
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"

    @property
    def mode(self) -> str:
        return self.profile.mode

    @property
    def srt_rule(self) -> str:
        """응답 규칙이 쓰는 생각 켬 판정 판(§34.13) — qa-ans-2 = srt-2 · 없으면 srt-1(qa-ans-1 그대로)."""
        return "srt-2" if self.answer_rule == "qa-ans-2" else "srt-1"

    # selfrun.make_engine·make_student·engine_slots 의 갈래 칸(지역 교사 + 학생 토크나이저 — 끝점 교사 아님)
    @property
    def teacher(self) -> bool:
        return True

    @property
    def served(self) -> bool:
        return False


# ════════════════════ 판 5 — inspect-sheet · inspect-import(§35.26 — R-qg-insp) ════════════════════

D_TARGET = (
    "inspect-sheet — 표본 모집단의 검증 문답 qgen_verified_jsonl 하나(qverify 산출 — 층 ⓐ 검증 통과). SFT 도 qverify 산출을 여기에 두고 "
    "응답 산출(qanswer)은 answers 로 따로(〔R-qg-insp 설계 범위〕 풀이 없는 세션과 풀이 세션을 가름). spine 이 consumes.target 을 해석해 넣음"
)
D_ANSWERS = "inspect-sheet(SFT 만 · 선택) — 응답 산출 qgen_sft_jsonl 하나(qanswer — 부모 items = target). 풀이 판정 층 ⓡ 의 모집단(rationale_grounded 를 보는 세션)"
D_REPORT = "inspect-sheet — (계약 ⑦ 의 report — 산출 역할 report(rewrite)와 이름이 겹쳐 verify_report) target 을 낸 같은 qverify 실행의 보고 qgen_report(qv_report — 층 ⓑ 검증 탈락 id·사유). records_content_id = target · parent_content_id = cands"
D_INSP_SEED = 'inspect-sheet — 표본 뽑기 씨앗(층 안 sha256("insp:<seed>:<id>") 순 · 반복 판독 sha256("insp-r:<seed>:<열쇠>") 순 · 숨긴 번호 sha256("insp-id:<seed>:<열쇠>") 순)'
D_ACC_SHARE = "inspect-sheet — 층 ⓐ(검증 통과)·ⓡ(응답) 층마다 뽑는 몫(§35.26 ② · 사람 값 Q2-278 추천 0.20) — ⌈몫 × 층 크기⌉ 와 min_per_stratum 의 큰 값(층 크기 ≤ min_per_stratum 이면 전수)"
D_DROP_SHARE = "inspect-sheet — 층 ⓑ(검증 탈락)·ⓒ(생성 단계 탈락) 사유마다 뽑는 몫(Q2-278 추천 0.10) — ⌈몫 × 사유 크기⌉ 최소 1(사유 크기 ≤ min_per_stratum 이면 전수)"
D_MIN_STRATUM = "inspect-sheet — 층 최소 표본 수이자 전수 문턱(§35.26 ② — 5)"
D_REPEAT_SHARE = "inspect-sheet — 반복 판독 몫(§35.26 ③ — 0.30, 최소 6) — 다른 세션에서 같은 숨긴 번호를 다시 판정(자기 일치)"
D_STRATA_BY = "inspect-sheet — 층 ⓐ·ⓡ 의 층 나눔: source = 원천 갈래만(§35.26 ⑨ 첫 적용 — 설계 범위) · source_group = 원천 갈래 × 꼴 묶음(mcq4 | ox | short)"
D_SHEET = "inspect-import — 판정 시트 qgen_inspect_sheet 하나(inspect-sheet 산출 — 부모). spine 이 consumes.sheet 를 해석해 넣음"
D_JUDGEMENTS = (
    "inspect-import — 판정 파일 목록 [{path(저장소 뿌리 기준 상대 경로 — work/inspect/<시트 id 앞 12>/<세션>.json), sha256}](제어 입력 — 바이트 sha 가 다르면 시작 전 input_invalid · "
    "산출 머리 files 에 이름·sha 를 적음). 세션마다 JSON 한 개(codex_role.sh inspector 의 마지막 메시지)"
)
D_JUDGE_INSTR = (
    "inspect-import(선택 — axes_rule qg-insp-3 만 · 장부 D2-1290 ⑧) — 판정자 지시서 {path = 저장소 뿌리 기준 상대 경로(.claude/agents/inspector.md — "
    "codex_role.sh 가 역할 지침으로 붙이는 정의 파일), sha256 = 그 바이트의 sha256}. 반입이 파일을 읽어 sha 를 대조하고 inspection.json judge.instructions 에 남김 — "
    "insp-tally 가 판정 모델(judge.model)과 함께 묶음 열쇠에 넣어 판정자 판이 바뀐 반입끼리 누적하지 않음. 주지 않으면 본문에서 빠지고 judge.instructions = null"
)
D_JUDGE = "inspect-import — 판정자 표지 {model(gpt-6.2-astra), role(inspector), sandbox(read-only)} — 산출 머리 judge 칸(§35.26 ③ — 조율자가 실제로 띄운 값)"


class InspJudge(BaseModel):
    model_config = _STRICT
    model: str = "gpt-6.2-astra"
    role: str = "inspector"
    sandbox: Literal["read-only"] = "read-only"


class FocusIds(BaseModel):
    """inspect-sheet 집중 목록 파일 하나(§35.34 ⑨ — qv-compare --json 산출) — 경로(저장소 뿌리 기준 상대)와 바이트 sha256."""

    model_config = _STRICT
    path: str = Field(min_length=1, pattern=r"^[^/]")
    sha256: str = Field(pattern=r"^(?:sha256:)?[0-9a-f]{64}$")

    @field_validator("path")
    @classmethod
    def _relative(cls, v: str) -> str:
        if ".." in v.split("/"):
            raise ValueError("집중 목록 경로에 .. 를 쓸 수 없습니다(저장소 뿌리 기준 상대 경로)")
        return v


class JudgeInstructions(BaseModel):
    """판정자 지시서 파일 하나(장부 D2-1290 ⑧) — 경로(저장소 뿌리 기준 상대)와 바이트 sha256. 판정 파일과 같은 꼴이나 확장자는 묻지 않음."""

    model_config = _STRICT
    path: str = Field(min_length=1, pattern=r"^[^/]")
    sha256: str = Field(pattern=r"^(?:sha256:)?[0-9a-f]{64}$")

    @field_validator("path")
    @classmethod
    def _relative(cls, v: str) -> str:
        if ".." in v.split("/"):
            raise ValueError(
                "판정자 지시서 경로에 .. 를 쓸 수 없습니다(저장소 뿌리 기준 상대 경로)"
            )
        return v


class JudgementFile(BaseModel):
    """판정 파일 하나 — 경로(저장소 뿌리 기준 상대 — 산출에 절대 경로를 남기지 않게)와 바이트 sha256(examgen AnswerFile 과 같은 꼴)."""

    model_config = _STRICT
    path: str = Field(min_length=1, pattern=r"^[^/].*\.json$")
    sha256: str = Field(pattern=r"^(?:sha256:)?[0-9a-f]{64}$")

    @field_validator("path")
    @classmethod
    def _relative(cls, v: str) -> str:
        if ".." in v.split("/"):
            raise ValueError("판정 파일 경로에 .. 를 쓸 수 없습니다(저장소 뿌리 기준 상대 경로)")
        return v


class InspectSheetParams(BaseModel):
    """명령 inspect-sheet(§35.26 ②④⑦ — CPU·결정적). 입력 = target(qverify)·answers(SFT qanswer — 선택)·verify_report(qv_report)·cands·chunks·evidence(선택)·leak_list."""

    model_config = _STRICT
    target: ArtRef
    answers: ArtRef | None = None
    verify_report: ArtRef
    cands: ArtRef
    chunks: list[ArtRef] = Field(min_length=1)
    evidence: list[ArtRef] | None = None
    leak_list: ArtRef
    insp_seed: int = Field(ge=0)
    accepted_share: float = Field(gt=0.0, le=1.0)
    dropped_share: float = Field(gt=0.0, le=1.0)
    min_per_stratum: int = Field(ge=1)
    repeat_share: float = Field(ge=0.0, le=1.0)
    strata_by: Literal["source", "source_group"]
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    axes_rule: Literal["qg-insp-1", "qg-insp-2", "qg-insp-3"] | None = None
    compare_report: list[ArtRef] | None = Field(default=None, min_length=1, max_length=2)
    mass: InspMass | None = None
    quality_from: Literal["base"] | None = None
    focus_ids: FocusIds | None = None

    @property
    def v2(self) -> bool:
        """판 2 이상(판 3 은 판 2 시트 전부 + §35.36 칸)."""
        return self.axes_rule in ("qg-insp-2", "qg-insp-3")

    @property
    def v3(self) -> bool:
        return self.axes_rule == "qg-insp-3"


class InspectImportParams(BaseModel):
    """명령 inspect-import(§35.26 ⑥⑧ — CPU·결정적). 입력 = sheet(부모) + 판정 파일(제어 — 경로·sha)."""

    model_config = _STRICT
    sheet: ArtRef
    judgements: list[JudgementFile] = Field(min_length=1)
    judge: InspJudge = Field(default_factory=InspJudge)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    axes_rule: Literal["qg-insp-1", "qg-insp-2", "qg-insp-3"] | None = None
    sensitivity_min: float | None = Field(default=None, ge=0.0, le=1.0)
    filter_targets: FilterTargets | None = None
    judge_instructions: JudgeInstructions | None = None

    @property
    def v2(self) -> bool:
        return self.axes_rule in ("qg-insp-2", "qg-insp-3")

    @property
    def v3(self) -> bool:
        return self.axes_rule == "qg-insp-3"


class InspTallyParams(BaseModel):
    """명령 insp-tally(§35.36 ⑧ 3 — CPU · 결정적 · 읽기만). 입력 = 판정 반입 qgen_inspection 여럿(판 3)."""

    model_config = _STRICT
    inspections: list[ArtRef] = Field(min_length=1)
    sensitivity_min: float | None = Field(default=None, ge=0.0, le=1.0)
    filter_targets: FilterTargets | None = None
    log_level: Literal["debug", "info", "warning", "error"] = "info"


class QgTallyParams(BaseModel):
    """명령 qg-tally(§35.35 ⑥ 5 · §35.36 ⑦ 4 · §35.37 ④ — R-qg-mass-b · CPU · 결정적 · 읽기만). 입력 = 샤드 검증 산출 여럿 · 목록 · 판정 반입(선택)."""

    model_config = _STRICT
    verified: list[ArtRef] = Field(min_length=1)
    inspections: list[ArtRef] | None = None
    scope: Literal["upto", "all"]
    ratio_band: list[float] | None = Field(default=None, min_length=2, max_length=2)
    band_sources: list[str] | None = Field(default=None, min_length=1)
    gpus: int | None = Field(default=None, ge=1)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    list: ArtRef  # 제어 입력 역할 이름 그대로(§35.35 ⑥ 5) — 칸 이름이 내장 list 를 가리므로 list[…] 꼴 칸보다 뒤에 둠


class RespgenAllParams(BaseModel):
    """세 명령의 합집합 — tool.toml [parameters] 생성용(실행 검증은 명령별 모델 MODELS). 명령별 필수는 명령 모델이 집행."""

    model_config = _STRICT
    records: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_RECORDS_ALL))
    mixed: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_MIXED))
    model: ArtRef | ServedModel | None = Field(default=None, json_schema_extra=_doc(D_MODEL_ALL))
    verifier: ArtRef | None = Field(
        default=None,
        json_schema_extra=_doc(
            "rewrite·selfrw — 검증기 묶음 verifier(trainset verifiers 의 산출 bundle — 제어 입력, 부모 아님) · qverify — 같은 묶음(계보 기록 — §35.5)"
        ),
    )
    evidence: list[ArtRef] | None = Field(
        default=None,
        json_schema_extra=_doc(
            "rewrite·selfrw — 정제 문서 clean_text_jsonl(여럿, 선택 — 제어 입력). 지문 없는 조문 과제의 조 글을 source_doc_id·unit_key 로 찾는 재료 · "
            "qgen — 근거 닫기(§35.8 ⑤ — 근거 문장이 가리키는 같은 문서의 조 글을 붙임)"
        ),
    )
    rewriter: str | None = Field(
        default=None,
        json_schema_extra=_doc(
            "rewrite·selfrw — 재작성 모델의 등록부 이름(짝 표의 한 칸 config base_model.instruct_pairs.<주 모델 기반 이름>). "
            "null 이면 param_value_missing. 산출 기록 meta.rewrite·meta.selfrw 의 model.name"
        ),
    )
    rewriter_entry: ModelEntry | None = Field(
        default=None,
        json_schema_extra=_doc(
            "rewrite·selfrw — 재작성 모델의 등록부 항목 하나(config base_model.models.<rewriter>). 받은 체크포인트의 source.repo·revision 과 대조(model.is_pair)"
        ),
    )
    generator: str | ArtRef | None = Field(
        default=None,
        json_schema_extra=_doc(
            D_GENERATOR
            + " · qgen = 31B 생성기 체크포인트 checkpoint_hf 참조 {ref, content_id, path}(spine 이 consumes.generator 를 해석해 넣음 — ckpt import 산출, 부모)"
        ),
    )
    generator_entry: ModelEntry | None = Field(
        default=None,
        json_schema_extra=_doc(
            D_GENERATOR_ENTRY
            + " · qgen — 생성기 등록부 항목(config base_model.models.<qa.gen.generator>) — 받은 체크포인트와 대조(inputs.generator_entry)"
        ),
    )
    deploy_start: str | None = Field(default=None, json_schema_extra=_doc(D_DEPLOY_START))
    pair: str | None = Field(default=None, json_schema_extra=_doc(D_PAIR))
    prohibited_models: list[str] = Field(
        json_schema_extra=_doc(
            "출력 학습 금지 계열(config qa.llm_generated_policy.prohibited_models — D2-0068 ②)"
        )
    )
    form: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rewrite — 응답 꼴(config sft.response_form.form — 사람 결정 값)",
            "implemented": FORMS_IMPLEMENTED,
        },
    )
    keep: str | None = Field(
        default=None,
        json_schema_extra={
            "doc": "rewrite — 채택 규칙(config sft.response_form.keep — 사람 결정 값)",
            "implemented": KEEP_IMPLEMENTED,
        },
    )
    max_new: int | Pending | None = Field(
        default=None, json_schema_extra=_doc(D_MAX_NEW + " · " + D_MAX_NEW_QG)
    )
    facts_keep_min: float | Pending | None = Field(default=None, json_schema_extra=_doc(D_FACTS))
    on_fail: Literal["keep_original", "drop", "pending"] | None = Field(
        default=None, json_schema_extra=_doc(D_ON_FAIL)
    )
    seq_len: int | Pending | None = Field(default=None, json_schema_extra=_doc(D_SEQ_LEN))
    take: int | Pending | None = Field(default=None, json_schema_extra=_doc(D_TAKE))
    num_engines: int = Field(
        default=1, ge=1, json_schema_extra=_doc(D_NUM_ENGINES + " · " + D_NUM_ENGINES_QG)
    )
    engine: Literal["vllm", "openai_http", "fake"] = Field(
        default="vllm",
        json_schema_extra=_doc(D_ENGINE_ALL),
    )
    batch: int = Field(
        ge=1,
        json_schema_extra=_doc(
            "엔진 동시 처리 수 상한(config sft.respgen.batch — 기계 값). 배치 구성이 비트를 바꿀 수 있어 실행 열쇠에 듦(§7)"
        ),
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=_doc(D_SEED_ALL))
    limit: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra=_doc(
            D_LIMIT_ALL
            + " · qgen = 청크 sha256(qg:<seed>:<청크 id>) 순 앞 N(입력이 표본이면 그 전부)"
        ),
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=_doc("로그 수준(cache_ignore)")
    )
    mode: Literal["rewrite", "rejection", "rejection_rewrite", "cpt", "sft", "rl"] | None = Field(
        default=None,
        json_schema_extra=_doc(
            D_MODE
            + " · qgen = 용도(config qa.gen.<용도>.mode — 갈래 정의 값): cpt | sft | rl — 필수, profile.mode 와 같아야 함"
        ),
    )
    student: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_STUDENT))
    samples: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_SAMPLES))
    sample_temperature: float | None = Field(
        default=None, gt=0.0, json_schema_extra=_doc(D_SAMPLE_TEMPERATURE)
    )
    #: 판 5 qgen(§35.18) — engine_max_model_len 앞에 끼움(합집합 모델은 [parameters] 생성용 — 명령 모델의 dump 바이트와 무관. RG-ctx 시험이 맨 끝 칸을 봄)
    chunks: list[ArtRef] | None = Field(default=None, json_schema_extra=_doc(D_CHUNKS))
    registry: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_REGISTRY))
    seeds: list[ArtRef] | None = Field(default=None, json_schema_extra=_doc(D_SEEDS))
    generator_name: str | None = Field(default=None, json_schema_extra=_doc(D_GENERATOR_NAME))
    profile: QgProfile | None = Field(default=None, json_schema_extra=_doc(D_PROFILE))
    checks_report_only: list[str] | None = Field(
        default=None, json_schema_extra=_doc(D_REPORT_ONLY)
    )
    strata: dict[str, list[str]] | None = Field(default=None, json_schema_extra=_doc(D_STRATA))
    self_solve_k: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_SELF_SOLVE_K))
    think_max_new: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_THINK_MAX_NEW))
    #: 판 5 qverify(§35.18 — R-qg2) — engine_max_model_len 앞에 끼움(RG-ctx 시험이 맨 끝 칸을 봄)
    cands: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_CANDS))
    blocklist: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_BLOCKLIST))
    leak_list: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_LEAK_LIST))
    start_mix: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_START_MIX))
    start_trained: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_START_TRAINED))
    verify: QvVerify | None = Field(default=None, json_schema_extra=_doc(D_VERIFY))
    method: Literal["blind2", "teacher_vote"] | None = Field(
        default=None, json_schema_extra=_doc(D_METHOD)
    )
    verifiers: list[str] | None = Field(default=None, json_schema_extra=_doc(D_VERIFIERS))
    reference_verifiers: list[str] | None = Field(default=None, json_schema_extra=_doc(D_VERIFIERS))
    audit_seed: int | None = Field(default=None, ge=0, json_schema_extra=_doc(D_AUDIT))
    audit_n: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_AUDIT))
    #: 판 5 qanswer(§35.5 — R-qg3) — engine_max_model_len 앞에 끼움(RG-ctx 시험이 맨 끝 칸을 봄)
    items: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_ITEMS))
    #: 판 5 inspect-sheet·inspect-import(§35.26 — R-qg-insp) — engine_max_model_len 앞에 끼움(RG-ctx 시험이 맨 끝 칸을 봄)
    target: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_TARGET))
    answers: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_ANSWERS))
    verify_report: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_REPORT))
    insp_seed: int | None = Field(default=None, ge=0, json_schema_extra=_doc(D_INSP_SEED))
    accepted_share: float | None = Field(
        default=None, gt=0.0, le=1.0, json_schema_extra=_doc(D_ACC_SHARE)
    )
    dropped_share: float | None = Field(
        default=None, gt=0.0, le=1.0, json_schema_extra=_doc(D_DROP_SHARE)
    )
    min_per_stratum: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_MIN_STRATUM))
    repeat_share: float | None = Field(
        default=None, ge=0.0, le=1.0, json_schema_extra=_doc(D_REPEAT_SHARE)
    )
    strata_by: Literal["source", "source_group"] | None = Field(
        default=None, json_schema_extra=_doc(D_STRATA_BY)
    )
    sheet: ArtRef | None = Field(default=None, json_schema_extra=_doc(D_SHEET))
    judgements: list[JudgementFile] | None = Field(
        default=None, json_schema_extra=_doc(D_JUDGEMENTS)
    )
    judge: InspJudge | None = Field(default=None, json_schema_extra=_doc(D_JUDGE))
    #: 판 5 보강 R-qg-crit(§35.29 ② — 규칙 판 파라미터 셋) — engine_max_model_len 앞에 끼움(RG-ctx 시험이 맨 끝 칸을 봄)
    gen_rule: Literal["qg-gen-1", "qg-gen-2", "qg-gen-3"] | None = Field(
        default=None, json_schema_extra=_doc(D_GEN_RULE)
    )
    source_specific_report_only: list[SourceMarkRow] | None = Field(
        default=None, min_length=1, json_schema_extra=_doc(D_SS_REPORT_ONLY)
    )
    verify_rule: Literal["qv-1", "qv-2", "qv-3"] | None = Field(
        default=None, json_schema_extra=_doc(D_VERIFY_RULE)
    )
    axes_rule: Literal["qg-insp-1", "qg-insp-2", "qg-insp-3"] | None = Field(
        default=None, json_schema_extra=_doc(D_AXES_RULE)
    )
    #: §35.36 판정 필터 강화(R-qv3) — 규칙 판 칸 바로 뒤 · engine_max_model_len 앞(RG-ctx 시험이 맨 끝 칸을 봄)
    plant_rule: Literal["plant-1"] | None = Field(
        default=None, json_schema_extra=_doc(D_PLANT_RULE)
    )
    plant_per_kind: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_PLANT_PER_KIND))
    filter_table: QvFilterTable | None = Field(default=None, json_schema_extra=_doc(D_FILTER_TABLE))
    votes_m: int | None = Field(default=None, ge=1, le=5, json_schema_extra=_doc(D_VOTES_M))
    bias_probe: Literal["swap-1"] | None = Field(default=None, json_schema_extra=_doc(D_BIAS_PROBE))
    compare_report: list[ArtRef] | None = Field(
        default=None, min_length=1, max_length=2, json_schema_extra=_doc(D_COMPARE_REPORT)
    )
    sensitivity_min: float | None = Field(
        default=None, ge=0.0, le=1.0, json_schema_extra=_doc(D_SENS_MIN)
    )
    filter_targets: FilterTargets | None = Field(
        default=None, json_schema_extra=_doc(D_FILTER_TARGETS)
    )
    mass: InspMass | None = Field(default=None, json_schema_extra=_doc(D_INSP_MASS))
    inspections: list[ArtRef] | None = Field(default=None, json_schema_extra=_doc(D_INSPECTIONS))
    judge_instructions: JudgeInstructions | None = Field(
        default=None, json_schema_extra=_doc(D_JUDGE_INSTR)
    )
    #: 판 4 보강 4 selfrw(§34.2 — R-srt) — engine_max_model_len 앞에 끼움(RG-ctx 시험이 맨 끝 칸을 봄 · think_max_new 는 qgen 칸을 같이 씀)
    teacher_thinking: Literal["visible", "channel"] | None = Field(
        default=None, json_schema_extra=_doc(D_TEACHER_THINKING)
    )
    #: §34.13 ⑧(R-thsplit) — 판정 판 2 둘(selfrw think_rule · qanswer answer_rule) — teacher_thinking 바로 뒤 · engine_max_model_len 앞(RG-ctx 시험이 맨 끝 칸을 봄)
    think_rule: Literal["srt-2"] | None = Field(default=None, json_schema_extra=_doc(D_THINK_RULE))
    answer_rule: Literal["qa-ans-2"] | None = Field(
        default=None, json_schema_extra=_doc(D_ANSWER_RULE)
    )
    #: R-qg-mass-b(§35.35 ⑥ 5 · §35.37 ④ · 설계 리뷰 135845Z ①) — inspect-sheet quality_from · qg-tally 칸. engine_max_model_len 앞(RG-ctx 시험이 맨 끝 칸을 봄)
    quality_from: Literal["base"] | None = Field(default=None, json_schema_extra=_doc(D_QUALITY_FROM))
    #: R-vx(§35.34 ⑨) — inspect-sheet focus_ids. engine_max_model_len 앞(RG-ctx 시험이 맨 끝 칸을 봄)
    focus_ids: FocusIds | None = Field(default=None, json_schema_extra=_doc(D_FOCUS_IDS))
    verified: list[ArtRef] | None = Field(default=None, json_schema_extra=_doc(D_VERIFIED))
    scope: Literal["upto", "all"] | None = Field(default=None, json_schema_extra=_doc(D_SCOPE))
    ratio_band: list[float] | None = Field(default=None, min_length=2, max_length=2, json_schema_extra=_doc(D_RATIO_BAND))
    band_sources: list[str] | None = Field(default=None, min_length=1, json_schema_extra=_doc(D_BAND_SOURCES))
    gpus: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_GPUS))
    #: 칸 이름 list(제어 입력 역할 그대로) — 값을 클래스 이름공간에 묶으면 다른 칸의 list[…] 주석이 깨지므로 Annotated 기본값으로(대입 없음)
    list: Annotated[ArtRef | None, Field(default=None, json_schema_extra=_doc(D_LIST))]
    #: §35.33 ② 서빙 손잡이(R-qg-serve · qgen 만) — engine_max_model_len 앞(RG-ctx 시험이 맨 끝 칸을 봄)
    engine_fill: Literal["static", "continuous"] | None = Field(
        default=None, json_schema_extra=_doc(D_ENGINE_FILL)
    )
    engine_tp: Literal[1, 2] | None = Field(default=None, json_schema_extra=_doc(D_ENGINE_TP))
    engine_mem_util: float | None = Field(
        default=None, ge=0.5, le=0.98, json_schema_extra=_doc(D_ENGINE_MEM_UTIL)
    )
    engine_prefix_cache: bool | None = Field(
        default=None, json_schema_extra=_doc(D_ENGINE_PREFIX_CACHE)
    )
    engine_max_batched_tokens: int | None = Field(
        default=None, ge=1, json_schema_extra=_doc(D_ENGINE_MAX_BATCHED)
    )
    engine_batch_invariant: bool | None = Field(
        default=None, json_schema_extra=_doc(D_ENGINE_BATCH_INVARIANT)
    )
    group_rule: Literal["even", "fixed"] | None = Field(
        default=None, json_schema_extra=_doc(D_GROUP_RULE)
    )
    group_requests: int | None = Field(default=None, ge=1, json_schema_extra=_doc(D_GROUP_REQUESTS))
    engine_max_model_len: int | None = Field(
        default=None,
        ge=1,
        json_schema_extra=_doc(
            D_ENGINE_MAX_MODEL_LEN
            + " · qgen = 31B 문맥(config sft.selfrw.teacher_max_model_len) — think_max_new + 1 이상"
        ),
    )


PARAMS_MODEL = RespgenAllParams  # tool.toml [tool].params_model(명령 넷의 합집합 — 판 5 qgen 더함)
MODELS: dict[str, type[BaseModel]] = {
    "rewrite": RespgenParams,
    "selfrw": SelfrwParams,
    "selfgen": SelfgenParams,
    "qgen": QgenParams,
    "qverify": QverifyParams,
    "qanswer": QanswerParams,
    "inspect-sheet": InspectSheetParams,
    "inspect-import": InspectImportParams,
    "insp-tally": InspTallyParams,
    "qg-tally": QgTallyParams,
}
OUTDATED: dict[str, str] = {}
#: rewrite 의 cache_ignore — 판 2 그대로(본문 params_hash_excludes 가 resolved_config 에 들어 content_id 재료 — 바꾸면 [compat] 이 깨짐)
CACHE_IGNORE = ("log_level",)
#: selfrw·selfgen 의 cache_ignore — 엔진 수는 출력 글을 바꾸지 않음(§22.4 ④). tool.toml [tool].cache_ignore = 둘의 합집합
CACHE_IGNORE_SELF = ("log_level", "num_engines")
#: 판 5 qgen·qanswer 의 cache_ignore(〔D2-1136〕 §35.20·§35.21) — num_engines 가 덩이 구성(청크 균등 묶음 수)을 정하고 실엔진 bf16 은 배치 모양에 따라
#: 글이 달라지므로 엔진 수는 실행 열쇠·본문 안. tool.toml [tool].cache_ignore(spine run_key — 명령 구분 없는 합집합)는 selfrw·selfgen 열쇠를 지키려고 그대로 둠
CACHE_IGNORE_QG = ("log_level",)
#: 명령마다 받는 파라미터 이름(params.command_fit — 다른 명령 전용 파라미터를 받으면 param_invalid)
COMMAND_FIELDS: dict[str, frozenset[str]] = {
    c: frozenset(m.model_fields) for c, m in MODELS.items()
}
