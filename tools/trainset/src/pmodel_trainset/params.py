# SPDX-License-Identifier: Apache-2.0
"""trainset 파라미터 — docs/tools/trainset.md §8.1 표가 문안. 기본값은 이 모델에만.

`TrainsetParams` = 네 명령의 합집합(tool.toml [parameters] 생성용 — 명령마다 필수인 값도 여기서는 선택). 실행 검증은 명령별 모델(`MODELS`).
구현 회차 1: `verifiers` 명령만 구현 · 회차 2·3: `build` · 회차 4: `sheet`(interp_polarity 틀)·019 과제·해석례 극성 · 회차 5: 규칙 계산 T14·`sheet`(rule_table 틀).
구현 회차 7(계약 판 2 — §19): `cpt`(CPT 규칙 문답 — 법령·행정규칙 꼴). 판 1 명령(build·verifiers·sheet)의 모델은 그대로(산출 params 바이트 불변 — §19.11).
"""

from __future__ import annotations

from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)

#: 구현 회차 4 까지 — 문서 과제 T6·T7·T8(판례)·T9·T10(회차 2) + QA 과제 T1·T2·T3·T11·T13·선호 쌍 T3′(회차 3) + 019 T4·T5·T8·해석례 극성 T12(회차 4) + 규칙 계산 T14(회차 5)
QA_TASK_NAMES: tuple[str, ...] = (
    "aihub_115_issue",
    "criminal_statute_qa",
    "admin_statute_qa",
    "mrc_span",
    "mrc_boolean",
    "mrc_choice",
    "mrc_unanswerable",
    "mrc_unanswerable_pair",
    "judgment_qa",
    "judgment_sum",
    "decision_qa",
    "decision_sum",
    "interp_qa",
    "interp_sum",
    "civil_judgment_qa",
    "disposition_labels",
    "charge_names",
    "interp_polarity",
)
TASKS_IMPLEMENTED: tuple[str, ...] = (
    "holding_to_summary",
    "holding_polarity",
    "reference_articles",
    "article_number",
    "article_cloze",
    *QA_TASK_NAMES,
    "deadline_calc",
)
#: 구현된 config 값(그 밖은 param_value_not_implemented — 계약 §8.1·§10 의 대안 값은 뒤 판)
LAW_QA_CONTEXT_IMPLEMENTED: tuple[str, ...] = ("unit", "none")  # both(두 꼴을 함께 냄)는 뒤 판
POLARITY_BALANCE_IMPLEMENTED: tuple[str, ...] = ("natural",)  # Q2-169 잠정 (가)
UNKNOWN_ORIGIN_IMPLEMENTED: tuple[str, ...] = ("register_only",)
QUALITY_IMPLEMENTED: dict[str, tuple[str, ...]] = {
    "context_dependent": ("attach_or_drop",),
    "instruction_only": ("drop",),
    "answer_not_in_context": ("drop",),
    "question_echo_top1": ("drop",),  # RLHF 선호 1위 규칙 — 이 도구 원천에는 대상 없음(값만 확인)
}
FRAMES_IMPLEMENTED: tuple[str, ...] = (
    "interp_polarity",
    "rule_table",
    "exam_item",
    "exam_gen_item",
    "safety_label",
)
COMMANDS_IMPLEMENTED = (
    "verifiers",
    "build",
    "sheet",
    "cpt",
    "exam",
    "exam_pool",
    "exam_gen",
    "general",
)
#: general 의 045 참조문 값(config qa.knowledge_dialog_reference_text·_loss — 값 목록은 config 주석 그대로, 계약 §21.4 ③)
RefText = Literal["include", "exclude_until_rights_confirmed"]
RefLoss = Literal["expert_utterances_only", "all_assistant_turns"]
#: general 이 구현한 참조문 손실 값 — sft 는 assistant 턴에만 손실을 두므로 참조문(system)은 언제나 입력에만(§21.4 ③). all_assistant_turns 도 같은 꼴이라 받음
REF_LOSS_IMPLEMENTED: tuple[str, ...] = ("expert_utterances_only", "all_assistant_turns")
#: CPT 규칙 문답 꼴 id(계약 상수 `CPT_FORMS_V1` 의 열쇠 — cptforms.py 가 정본, 이 목록은 파라미터 검증용 같은 값)
CptForm = Literal[
    "article_title",
    "definition",
    "definition_reverse",
    "value_cloze",
    "value_truefalse",
    "proviso",
    "list_items",
    "cross_ref",
    "cross_ref_title",
    "article_number",
    "cited_article",
    "cited_article_truefalse",
    "case_name",
    "holding_polarity",
    "gloss",
    "value_choice",
    "cited_article_choice",
    "charge_choice",
]
CPT_FORM_NAMES: tuple[str, ...] = get_args(CptForm)
#: interp_polarity 틀이 받는 원천(계약 §3.3 — 형사·행정 해석례)
INTERP_SOURCES: tuple[str, ...] = ("aihub_criminal", "aihub_admin")
#: 과제 → 받는 원천(계약 §10 trainset.tasks 의 배선 — 원천에 맞지 않는 과제면 param_invalid). 판례 참조조문은 019 도(회차 4)
TASK_SOURCES: dict[str, tuple[str, ...]] = {
    "aihub_115_issue": ("aihub_115",),
    "criminal_statute_qa": ("aihub_criminal",),
    "admin_statute_qa": ("aihub_admin",),
    "mrc_span": ("aihub_mrc016", "aihub_mrc151", "aihub_news_mrc"),
    "mrc_boolean": ("aihub_mrc016", "aihub_mrc151", "aihub_news_mrc"),
    "mrc_choice": ("aihub_mrc016", "aihub_mrc151"),
    "mrc_unanswerable": ("aihub_mrc016", "aihub_news_mrc"),
    "mrc_unanswerable_pair": ("aihub_mrc016", "aihub_news_mrc"),
    "disposition_labels": ("aihub_019",),
    "charge_names": ("aihub_019",),
    "holding_to_summary": ("precedent",),
    "holding_polarity": ("precedent",),
    "reference_articles": ("precedent", "aihub_019"),
    "article_number": ("law",),
    "article_cloze": ("law",),
    "judgment_qa": ("aihub_criminal", "aihub_admin"),
    "judgment_sum": ("aihub_criminal", "aihub_admin"),
    "decision_qa": ("aihub_criminal", "aihub_admin"),
    "decision_sum": ("aihub_criminal", "aihub_admin"),
    "interp_qa": ("aihub_criminal", "aihub_admin"),
    "interp_sum": ("aihub_criminal", "aihub_admin"),
    "interp_polarity": ("aihub_criminal", "aihub_admin"),
    "civil_judgment_qa": ("aihub_civil",),
    "deadline_calc": ("law",),
}
#: 이 도구가 지시학습·강화학습·선호 쌍 재료로 받는 원천(계약 §5 「넣지 않는 원천」의 여집합 — 그 밖은 source_not_allowed)
SOURCES_ALLOWED: tuple[str, ...] = tuple(sorted({s for v in TASK_SOURCES.values() for s in v}))
#: 과제 → 그 과제가 쓸 수 있는 경찰 몫 이름(계약 §5.3 — params.share_tags_known 이 config 목록과 대조)
SHARE_TAGS_OF_TASK: dict[str, tuple[str, ...]] = {
    "criminal_statute_qa": ("criminal_statute_qa",),
    "admin_statute_qa": ("admin_statute_qa_police",),
    "aihub_115_issue": ("aihub_115_criminal_issue",),
}
TaskName = Literal[
    "aihub_115_issue",
    "criminal_statute_qa",
    "admin_statute_qa",
    "mrc_span",
    "mrc_boolean",
    "mrc_choice",
    "mrc_unanswerable",
    "mrc_unanswerable_pair",
    "disposition_labels",
    "charge_names",
    "holding_to_summary",
    "holding_polarity",
    "reference_articles",
    "article_number",
    "article_cloze",
    "judgment_qa",
    "judgment_sum",
    "decision_qa",
    "decision_sum",
    "interp_qa",
    "interp_sum",
    "interp_polarity",
    "civil_judgment_qa",
    "deadline_calc",
]
#: build 의 과제 이름(config `trainset.tasks.<원천>` 의 값 — 계약 §5·§10). 115 형사 분류는 도구가 산출 과제 이름을 가름(값 아님)
TASKS: tuple[str, ...] = get_args(TaskName)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class InterpPolarityGate(BaseModel):
    """해석례 극성 검수 관문(config trainset.interp_polarity_gate — Q2-170 잠정값 + 검수 기록, 계약 §5.9)."""

    model_config = _STRICT
    sample_n: int = Field(ge=1)
    reviewers: int = Field(ge=1)
    max_error_rate: float = Field(ge=0.0, le=1.0)
    filled_path: str | None = None
    filled_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class RuleCalc(BaseModel):
    """규칙 계산 과제(config trainset.rule_calc — 사람 값, 계약 §5.8·§10). 양식 둘이 null 이면 T14 전부 보류."""

    model_config = _STRICT
    per_rule_max: int | None = Field(default=None, ge=1)
    reviewers: int | None = Field(default=None, ge=1)
    filled_path: str | None = None
    filled_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class QaQuality(BaseModel):
    """config qa.quality 통째로(값은 그대로 — 읽는 쪽이 이 도구로 옮겨 옴, 계약 §1.3 ②)."""

    model_config = _STRICT
    context_dependent: str = Field(min_length=1)
    instruction_only: str = Field(min_length=1)
    answer_not_in_context: str = Field(min_length=1)
    question_echo_top1: str = Field(min_length=1)
    max_answer_chars_sft: int = Field(ge=1)


class LlmGeneratedPolicy(BaseModel):
    """config qa.llm_generated_policy 그대로(D2-0089)."""

    model_config = _STRICT
    reviewed_llm_train: Literal["allow", "deny"]
    expert_full_reviewed_eval: Literal["allow", "deny"]
    eval_audit_max_error_rate: float = Field(ge=0.0, le=1.0)
    prohibited_models: list[str]


#: ★ EX1b 과목 몫 기본값(조율자 처분 — D2-0689 범위, config 실키 배선은 조율자): 민사·상사 법령 = 민법·상법·민사소송법·가족관계의 등록 등에 관한 법률,
#: 우선 법령 = 형법·형사소송법(헌법은 출제 법령 목록에 없음) + 목록 칸 「소관경찰청」 = 1
EXAM_CIVIL_LAW_IDS = ("001706", "001702", "001700", "010444")
EXAM_PRIORITY_LAW_IDS = ("001692", "001671")
#: ★ EX1b 현행 기준일 기본값(조율자 처분 날짜 — 시행일자가 이 날 뒤인 법령 문서는 아직 시행 전이라 뺌)
EXAM_IN_FORCE_ON = "2026-11-25"
#: ★ EX1e 판례 참 문장의 선고 연도 하한 기본값(조율자 지시 「선고가 오래된 판례(예: 1990 이전) 참 문장 제외」 — 변경 판례 거름이 놓친 묵시 변경·법 개정 안전판)
EXAM_PREC_MIN_YEAR = 1990
#: ★ EX1c 법령 문항 ≤ 판례 문항 × 이 값(조율자 처분 §22.19 ① — 판례 몫 ≥ 40%, 옛 60 : 40 엄격 비를 완화). 판례 run 산출(exam_case)을 받을 때만 적용
EXAM_LAW_PER_CASE_MAX = 1.5
LAW_ID6 = r"^\d{6}$"
DATE_RE = r"^\d{4}-\d{2}-\d{2}$"
#: ★ EX2 기출꼴 관문 셈 단위 기본값(사람 결정 D2-0737 ① — 정답 결함 = 시트 전체 행, 쉬움 결함 = 꼴마다) · 이번 판 보류 꼴(② — 시트 행 < 80 인 penalty_swap 71·agent 50)
EXAM_ANSWER_DEFECT_UNIT = "sheet"
EXAM_EASY_DEFECT_UNIT = "shape"
EXAM_SHAPES_DEFERRED = ("agent", "penalty_swap")
#: 변형 꼴 이름(examrules.EX_EDITS_V1 과 같은 목록 — examrules 가 이 모듈을 import 하므로 여기 다시 적고 시험이 대조)
ExamShape = Literal["value", "modal", "agent", "antonym", "neg_drop", "penalty_swap", "charge"]
DefectUnit = Literal["sheet", "shape"]
#: ★ EX5 관문 판정자 결합 방식 기본값(계약 §22.32.11 ⑤ · 사람 질문 ⑥ — 결정 전까지 지금 규칙 = 합집합). examgate.COMBINES 와 같은 목록(시험이 대조)
EXAM_REVIEW_COMBINE = "union"
ReviewCombine = Literal["union", "majority", "all"]


class ExamUpper(BaseModel):
    """★ EX2 관문 기준 짝(계약 §22.32.1 ⑥ — config trainset.exam_gate.max_upper_95: {answer, easy}). 열쇠는 둘만(빠지거나 다른 열쇠 → param_invalid)."""

    model_config = _STRICT
    answer: float = Field(ge=0.0, le=1.0)
    easy: float = Field(ge=0.0, le=1.0)


#: 관문 기준 — 옛 스칼라 x(= {answer: x, easy: x}, 언제나 같거나 엄함) 또는 짝
ReviewUpper = Annotated[float, Field(ge=0.0, le=1.0)] | ExamUpper


class ExamSubjects(BaseModel):
    """exam 과목 몫(★ EX1b — config trainset.exam.subjects): 민사·상사 법령 문항 몫 상한 · 양 상한으로 자를 때 앞세우는 법령."""

    model_config = _STRICT
    civil_law_ids: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(
        default_factory=lambda: list(EXAM_CIVIL_LAW_IDS)
    )
    civil_share_max: float = Field(default=0.10, ge=0.0, le=1.0)
    priority_law_ids: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(
        default_factory=lambda: list(EXAM_PRIORITY_LAW_IDS)
    )
    priority_police_jurisdiction: bool = True


class NearDup(BaseModel):
    """질문 근접 중복 경계값(config holdout.near_dup — pbench 와 같은 꼴, 계약 §7 B4 의 짧은 글 규칙이 읽음)."""

    model_config = _STRICT
    exact_max_chars: int | None = Field(default=None, ge=0)
    jaccard_from_chars: int | None = Field(default=None, ge=1)
    jaccard: float | None = Field(default=None, gt=0.0, le=1.0)
    short_min_words: int | None = Field(default=None, ge=1)
    answer_token_vocab: list[str] | None = None

    @model_validator(mode="after")
    def _ordered(self) -> NearDup:
        if (
            self.jaccard_from_chars is not None
            and self.exact_max_chars is not None
            and self.jaccard_from_chars <= self.exact_max_chars
        ):
            raise ValueError("jaccard_from_chars 는 exact_max_chars 보다 커야 합니다")
        return self


def _doc(text: str, **extra: object) -> dict[str, object]:
    return {"doc": text, **extra}


D_CLEAN = _doc("build — 그 원천의 정제 문서 clean_text_jsonl(원천 하나, 권리를 나름). build 필수")
D_QA = _doc("build — 같은 원천의 사람 저작 QA 기록 qa_jsonl(선택 — 문서 과제만 하는 원천은 없음)")
D_MARKS = _doc("build·sheet — prep cross 의 표시 겹 clean_marks(제어). build·sheet 필수")
D_REGISTRY = _doc(
    "build·sheet — 연구용 보존 목록 id_registry(v0, 제어 parent) — 정제 문서의 부모 판과 같아야 함. build·sheet 필수"
)
D_REGISTRY_FINAL = _doc(
    "build·sheet — 보존 목록 v0.1 id_registry(제어, 부모 아님) — v0 를 품는지 확인 뒤 한 번 더 거름. build·sheet 필수"
)
D_BLOCKLIST = _doc("build·sheet — 학습 차단목록 blocklist(v0.1, 제어 parent). build·sheet 필수")
D_NEAR_INDEX = _doc(
    "build·sheet — 봉인 문항 근접 색인 overlap_index(제어, 부모 아님). build·sheet 필수"
)
D_BLOCKLIST_GEN = _doc("build·sheet — 생성 갈래 차단목록 blocklist(선택, 제어)")
D_STATUTE = _doc(
    "build·sheet — 법령 정제 문서 clean_text_jsonl(선택 — 법령 문답·민사 판결 문답·규칙 계산 원천·rule_table 틀)"
)
D_VERIFIERS = _doc("build — 이 도구 verifiers 명령의 검증기 묶음 verifier(제어 parent). build 필수")
D_INTERP_SHEET = _doc(
    "build — 해석례 극성 검수 시트 audit_sheet(선택, 제어) — 없으면 interp_polarity 전부 보류"
)
D_CALC_SHEET = _doc(
    "build — 규칙표 검수 시트 audit_sheet(선택, 제어) — 없으면 deadline_calc 전부 보류"
)
D_SHEET_QA = _doc(
    "sheet(interp_polarity 틀) — 형사·행정 QA 기록 qa_jsonl(여럿). 계약 §3.3 의 qa — build 의 qa 와 역할 이름이 겹칠 수 없어(spine 규칙) 이름을 가름"
)
D_SHEET_CLEAN = _doc(
    "sheet(interp_polarity 틀) — 형사·행정 정제 문서 clean_text_jsonl(여럿). 계약 §3.3 의 clean — 같은 이유로 이름을 가름"
)
D_TASKS = _doc(
    "build — 지을 과제 이름 목록(config trainset.tasks.<원천>). 원천에 맞지 않는 과제면 param_invalid",
    implemented=list(TASKS_IMPLEMENTED),
)
D_LAW_QA_CONTEXT = _doc(
    "build — 법령 문답 지시학습에 근거 조 글을 붙일지(Q2-171 잠정 unit). 강화학습 프롬프트에는 어떤 값이든 붙이지 않음"
)
D_POLARITY_BALANCE = _doc("build — 긍정/부정 과제의 두 답 비율(Q2-169 잠정 natural)")
D_INTERP_GATE = _doc(
    "build·sheet — 해석례 극성 검수 관문 {sample_n, reviewers, max_error_rate, filled_path, filled_sha256} — 뒤 둘이 null 이면 interp_polarity 전부 보류"
)
D_RULE_CALC = _doc(
    "build·sheet — 규칙 계산 과제 {per_rule_max, reviewers, filled_path, filled_sha256}(사람 값) — 양식 둘이 null 이면 deadline_calc 전부 보류"
)
D_MRC_PAIRS = _doc("build — MRC 「답 없음」 선호 쌍을 낼지(config qa.mrc_unanswerable_pairs)")
D_QA_QUALITY = _doc("build — config qa.quality 통째로")
D_CIVIL_PREC = _doc("build — 민사 판결 문답의 사용 조건(config qa.civil_prec_qa)")
D_CIVIL_USES = _doc("build — 민사 QA 의 허용 용도(config qa.civil_qa_uses)")
D_LLM_POLICY = _doc("build — LLM 생성이 섞인 QA 의 용도 규칙(config qa.llm_generated_policy)")
D_UNKNOWN = _doc("build — 생성 출처 불명 QA 의 처리(config qa.unknown_origin)")
D_SHARE = _doc(
    "build — 경찰 몫 이름 목록(config sft.mix.police_share_targets) — 이 도구가 쓰는 이름이 없으면 share_tag_unknown"
)
D_MINISTRIES = _doc(
    "build — 경찰 소관 부처 목록(config synth.generation.pilot.police_ministries — sftgen 과 같은 키)"
)
D_NEAR = _doc("build·sheet — 질문 근접 중복 경계값(config holdout.near_dup — 짧은 글 규칙)")
D_FRAME = _doc("sheet — 검수 시트 틀(레시피 run 의 배선 값)", implemented=list(FRAMES_IMPLEMENTED))
D_TEMPLATE = _doc("build — 틀 문구 판(계약 상수)")
D_SEED = _doc(
    "build·sheet — 보기 섞기·표집 시드(sha256 규칙). 보존 조의 오답 보기 씨앗(계약 상수 0)과 무관"
)
D_LIMIT = _doc("build·sheet — 표본 실행: 원천 기록·문서 해시 순 앞 N(공통 §A3)")
D_CHUNKS = _doc(
    "cpt — 같은 원천의 조각 산출 source_chunks(chunk split — 조상 정제 문서 = clean, 제어 parent). 문답을 붙일 조각(근거 끝자리를 담은 조각). cpt 필수"
)
D_FORMS = _doc(
    "cpt — 이 원천에서 낼 CPT 규칙 문답 꼴 id 목록(config trainset.cpt.forms.<원천> — 계약 §19.9). 원천의 꼴 칸 밖이면 param_invalid, 비었거나 없으면 param_value_missing",
    implemented=list(
        CPT_FORM_NAMES
    ),  # 법령 꼴(회차 7) · 판례·구조 적은 원천 꼴(회차 8) · 4지 새 꼴(D2-0679 ① — §19.15)
)
D_EXAM_REVIEW = _doc(
    "exam — 기출꼴 문항 검수 시트 audit_sheet(선택, 제어 — sheet --frame exam_item 산출). 판정 파일과 함께 있어야 채택 꼴을 정함"
)
D_MAX_ITEMS = _doc(
    "exam — 문항 수 상한(config trainset.exam.max_items.<원천>, null = 전부). 넘치면 (과목 몫 층: 우선 → 그 밖 → 민사·상사, 문항 id sha256) 차례로 앞에서 자름(EX1b)"
)
D_STATUTE_IDS = _doc(
    "exam·sheet(exam_item) — 경찰 출제 법령 ID 목록 파일(config sft.mix.police_statute_ids_path — mix 와 같은 값, 저장소 뿌리 기준 상대 경로)"
)
D_STATUTE_IDS_SHA = _doc(
    "exam·sheet(exam_item) — 위 목록 파일의 sha256(config sft.mix.police_statute_ids_sha256 — 다르면 시작 전 input_invalid)"
)
D_EXAM_SUBJECTS = _doc(
    "exam·sheet(exam_item) — 과목 몫(config trainset.exam.subjects — ★ EX1b 조율자 처분): civil_law_ids(민사·상사 법령 ID) 문항 몫 ≤ civil_share_max, "
    "양 상한으로 자를 때 priority_law_ids(형법·형사소송법)와 목록 칸 소관경찰청 = 1 법령(priority_police_jurisdiction)을 앞세움"
)
D_EXTRA_STATUTES = _doc(
    "exam·sheet(exam_item) — 출제 법령 목록 밖 법령 ID 를 이 명령에만 더함(config trainset.exam.extra_statutes — ★ EX1c, 기본 빈 목록 · 「대한민국헌법」 넣을지는 사람 값)"
)
D_EXAM_CASE = _doc(
    "exam — 법령 run 만: 같은 seed 의 판례 run 산출 exam_sft_jsonl(선택, 제어 — 부모 아님). 주면 법령 문항 ≤ 판례 문항 × law_per_case_max(★ EX1c)"
)
D_LAW_PER_CASE = _doc(
    "exam — 법령 문항 상한 = 판례 run 문항 × 이 값(config trainset.exam.law_per_case_max — ★ EX1c 조율자 처분 1.5 = 판례 몫 ≥ 40%). exam_case 가 있을 때만"
)
D_IN_FORCE_ON = _doc(
    "exam·sheet(exam_item) — 현행 기준일 YYYY-MM-DD(config trainset.exam.in_force_on — ★ EX1b): 법령 문서의 원천 칸 시행일자가 이 날 뒤면 뺌(not_in_force)"
)
D_PREC_MIN_YEAR = _doc(
    "exam·sheet(exam_item)·exam_pool·exam_gen·sheet(exam_gen_item) — 판례 참 문장의 선고 연도 하한(config trainset.exam.prec_min_year — ★ EX1e, 기본 1990): "
    "선고 연도(선고일자 · 없으면 사건번호 연도)가 이보다 이르거나 못 읽으면 그 판례 문장을 참 보기·풀 후보로 쓰지 않음(old_case) · null = 거르지 않음"
)
D_REVIEW_PATH = _doc(
    "exam — 기출꼴 문항 검수 판정 파일 경로(config trainset.exam_gate.filled_path — null 이면 거짓 보기를 쓰는 문항 전부 보류)"
)
D_REVIEW_SHA = _doc("exam — 위 판정 파일의 sha256(config trainset.exam_gate.filled_sha256)")
D_REVIEW_N = _doc(
    "exam·sheet(exam_item) — 꼴별 검수 표본 크기(config trainset.exam_gate.sample_n — 사람 결정 D2-0694 의 80)"
)
D_REVIEW_UPPER = _doc(
    "exam·exam_gen — 꼴(갈래) 채택 기준 결함률 Wilson 95% 상한(config trainset.exam_gate.max_upper_95 — 사람 결정 D2-0694 · D2-0723 ①): "
    "짝 {answer(정답 결함 (가)(나)(다)(라)(사) 상한 — 0.05), easy(쉬움 결함 (마)(바) 상한 — 0.20)} 또는 옛 스칼라 x(= {answer: x, easy: x} — EX2 §22.32.1 ⑥)",
    one_of=[{"scalar": "float 0~1 — 둘 다 이 값"}, {"answer": "float 0~1", "easy": "float 0~1"}],
)
D_ANSWER_UNIT = _doc(
    "exam — 정답 결함 셈 단위(config trainset.exam_gate.answer_defect_unit 제안 — 사람 결정 D2-0737 ①, 기본 sheet): "
    "sheet = 시트 전체 행으로 Wilson 상한(모든 꼴 공통) · shape = 꼴마다"
)
D_EASY_UNIT = _doc(
    "exam — 쉬움 결함 셈 단위(config trainset.exam_gate.easy_defect_unit 제안 — 사람 결정 D2-0737 ①, 기본 shape): shape = 꼴마다 · sheet = 시트 전체 행"
)
D_REVIEW_COMBINE = _doc(
    "exam — 판정자 결합 방식(계약 §22.32.11 ⑤ · 사람 질문 ⑥ 대비 — 기본 union = 지금 규칙): "
    "union = 판정자 가운데 하나라도 그 종류 코드를 적으면 결함 · majority = 판정자 절반 넘게(셋 중 둘 — 판정자 ≥ 3, 모자라면 review_mismatch) · "
    "all = 판정자 모두(둘 다)"
)
D_SHAPES_DEFERRED = _doc(
    "exam — 이번 판 관문 대상에서 빼는 변형 꼴(config trainset.exam_gate.shapes_deferred 제안 — 사람 결정 D2-0737 ②, 기본 [agent, penalty_swap] = 시트 행 < 80): "
    "채택도 탈락도 아님 — 그 꼴 거짓을 쓰는 문항은 review_pending(다음 판으로)"
)
D_POOL = _doc(
    "exam_gen·sheet(exam_gen_item) — 같은 원천·같은 seed 의 exam_pool 산출 exam_pool_jsonl(참 후보 풀 — 부모 clean·statute 가 이 run 의 입력과 같아야 함, EG1)"
)
D_GEN_FALSE = _doc(
    "exam_gen·sheet(exam_gen_item) — 같은 원천의 examgen generate 산출 exam_false_jsonl(채택된 거짓 문장 — 그 부모 풀 = 이 run 의 pool, EG1)"
)
D_EXAM_GEN_REVIEW = _doc(
    "exam_gen — 생성 몫 검수 시트 audit_sheet(선택, 제어 — sheet --frame exam_gen_item 산출). 판정 파일(config trainset.exam_gen_gate.filled_*)과 함께 있어야 갈래(= 원천)를 채택"
)
#: sha256 — 「sha256:」 앞머리가 있어도 없어도 받음(config sft.mix 값은 앞머리 있음)
SHA_PREFIXED = r"^(?:sha256:)?[0-9a-f]{64}$"
D_REF_TEXT = _doc(
    "general(045 run 만) — 지식검색 대화 참조문을 system 발화로 실을지(config qa.knowledge_dialog_reference_text — 이름을 config 잎과 같게, 계약 §21.9)"
)
D_REF_LOSS = _doc(
    "general(045 run 만) — 참조문 손실 규칙(config qa.knowledge_dialog_reference_loss — 혼합의 생산자 기록값 대조 C16 이 이 이름을 찾음)"
)
D_SAFETY_GATE = _doc(
    "general(Nemotron run 만)·sheet(safety_label 틀) — 안전 라벨 표본 검수 관문 {sample_n, reviewers, max_error_rate, filled_path, filled_sha256}"
    "(config trainset.safety_label_gate — 계약 §21.6). 뒤 둘이 null 이면 Nemotron 기록 전부 review_pending"
)
D_SAFETY_SHEET = _doc(
    "general(Nemotron run 만) — 안전 라벨 검수 시트 audit_sheet(sheet --frame safety_label 산출, 제어 — 부모 아님)"
)
D_LOG = _doc("로그 수준(cache_ignore)")
D_WORKERS = _doc("작업자 수(cache_ignore — 결과는 워커 수와 무관)")

LogLevel = Literal["debug", "info", "warning", "error"]
LawQaContext = Literal["unit", "none", "both"]
PolarityBalance = Literal["natural", "downsample", "upsample"]
CivilPrec = Literal["cited_article_must_exist_in_statute", "all"]
CivilUse = Literal["sft", "fewshot", "bench"]
Frame = Literal["interp_polarity", "rule_table"]
#: 합집합 모델의 틀 목록(판 3 — exam_item 틀은 ExamSheetParams 가 받음. 판 1 SheetParams 의 Frame 은 그대로 — 끝난 시트 run 의 params 바이트 불변)
FrameAll = Literal["interp_polarity", "rule_table", "exam_item", "exam_gen_item", "safety_label"]


class SafetyLabelGate(BaseModel):
    """Nemotron 안전 라벨 표본 검수 관문(config trainset.safety_label_gate — Q2-237, 계약 §21.6). 꼴은 해석례 극성 관문과 같음."""

    model_config = _STRICT
    sample_n: int = Field(ge=1)
    reviewers: int = Field(ge=1)
    max_error_rate: float = Field(ge=0.0, le=1.0)
    filled_path: str | None = None
    filled_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class TrainsetParams(BaseModel):
    """네 명령의 합집합(tool.toml [parameters] 생성용). 실행 검증은 명령별 모델."""

    model_config = _STRICT
    clean: ArtRef | None = Field(default=None, json_schema_extra=D_CLEAN)
    qa: ArtRef | None = Field(default=None, json_schema_extra=D_QA)
    marks: ArtRef | None = Field(default=None, json_schema_extra=D_MARKS)
    registry: ArtRef | None = Field(default=None, json_schema_extra=D_REGISTRY)
    registry_final: ArtRef | None = Field(default=None, json_schema_extra=D_REGISTRY_FINAL)
    blocklist: ArtRef | None = Field(default=None, json_schema_extra=D_BLOCKLIST)
    near_index: ArtRef | None = Field(default=None, json_schema_extra=D_NEAR_INDEX)
    blocklist_gen: ArtRef | None = Field(default=None, json_schema_extra=D_BLOCKLIST_GEN)
    statute: ArtRef | None = Field(default=None, json_schema_extra=D_STATUTE)
    verifiers: ArtRef | None = Field(default=None, json_schema_extra=D_VERIFIERS)
    interp_sheet: ArtRef | None = Field(default=None, json_schema_extra=D_INTERP_SHEET)
    calc_sheet: ArtRef | None = Field(default=None, json_schema_extra=D_CALC_SHEET)
    sheet_qa: list[ArtRef] | None = Field(default=None, json_schema_extra=D_SHEET_QA)
    sheet_clean: list[ArtRef] | None = Field(default=None, json_schema_extra=D_SHEET_CLEAN)
    tasks: list[TaskName] | None = Field(default=None, min_length=1, json_schema_extra=D_TASKS)
    law_qa_context: LawQaContext | None = Field(default=None, json_schema_extra=D_LAW_QA_CONTEXT)
    polarity_balance: PolarityBalance | None = Field(
        default=None, json_schema_extra=D_POLARITY_BALANCE
    )
    interp_polarity_gate: InterpPolarityGate | None = Field(
        default=None, json_schema_extra=D_INTERP_GATE
    )
    rule_calc: RuleCalc | None = Field(default=None, json_schema_extra=D_RULE_CALC)
    mrc_unanswerable_pairs: bool | None = Field(default=None, json_schema_extra=D_MRC_PAIRS)
    qa_quality: QaQuality | None = Field(default=None, json_schema_extra=D_QA_QUALITY)
    civil_prec_qa: CivilPrec | None = Field(default=None, json_schema_extra=D_CIVIL_PREC)
    civil_qa_uses: list[CivilUse] | None = Field(default=None, json_schema_extra=D_CIVIL_USES)
    llm_generated_policy: LlmGeneratedPolicy | None = Field(
        default=None, json_schema_extra=D_LLM_POLICY
    )
    unknown_origin: str | None = Field(default=None, min_length=1, json_schema_extra=D_UNKNOWN)
    share_tags_known: list[str] | None = Field(default=None, json_schema_extra=D_SHARE)
    police_ministries: list[str] | None = Field(default=None, json_schema_extra=D_MINISTRIES)
    near_dup: NearDup | None = Field(default=None, json_schema_extra=D_NEAR)
    frame: FrameAll | None = Field(default=None, json_schema_extra=D_FRAME)
    chunks: ArtRef | None = Field(default=None, json_schema_extra=D_CHUNKS)
    forms: list[CptForm] | None = Field(default=None, json_schema_extra=D_FORMS)
    exam_review: ArtRef | None = Field(default=None, json_schema_extra=D_EXAM_REVIEW)
    max_items: int | None = Field(default=None, ge=1, json_schema_extra=D_MAX_ITEMS)
    subjects: ExamSubjects | None = Field(default=None, json_schema_extra=D_EXAM_SUBJECTS)
    in_force_on: str | None = Field(default=None, pattern=DATE_RE, json_schema_extra=D_IN_FORCE_ON)
    prec_min_year: int | None = Field(
        default=None, ge=1945, le=2100, json_schema_extra=D_PREC_MIN_YEAR
    )
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] | None = Field(
        default=None, json_schema_extra=D_EXTRA_STATUTES
    )
    exam_case: ArtRef | None = Field(default=None, json_schema_extra=D_EXAM_CASE)
    pool: ArtRef | None = Field(default=None, json_schema_extra=D_POOL)
    gen_false: ArtRef | None = Field(default=None, json_schema_extra=D_GEN_FALSE)
    exam_gen_review: ArtRef | None = Field(default=None, json_schema_extra=D_EXAM_GEN_REVIEW)
    safety_sheet: ArtRef | None = Field(default=None, json_schema_extra=D_SAFETY_SHEET)
    knowledge_dialog_reference_text: RefText | None = Field(
        default=None, json_schema_extra=D_REF_TEXT
    )
    knowledge_dialog_reference_loss: RefLoss | None = Field(
        default=None, json_schema_extra=D_REF_LOSS
    )
    safety_label_gate: SafetyLabelGate | None = Field(default=None, json_schema_extra=D_SAFETY_GATE)
    law_per_case_max: float | None = Field(default=None, gt=0.0, json_schema_extra=D_LAW_PER_CASE)
    police_statute_ids_path: str | None = Field(default=None, json_schema_extra=D_STATUTE_IDS)
    police_statute_ids_sha256: str | None = Field(
        default=None, pattern=SHA_PREFIXED, json_schema_extra=D_STATUTE_IDS_SHA
    )
    review_filled_path: str | None = Field(default=None, json_schema_extra=D_REVIEW_PATH)
    review_filled_sha256: str | None = Field(
        default=None, pattern=SHA_PREFIXED, json_schema_extra=D_REVIEW_SHA
    )
    review_sample_n: int | None = Field(default=None, ge=1, json_schema_extra=D_REVIEW_N)
    review_max_upper: ReviewUpper | None = Field(default=None, json_schema_extra=D_REVIEW_UPPER)
    review_answer_defect_unit: DefectUnit | None = Field(
        default=None, json_schema_extra=D_ANSWER_UNIT
    )
    review_easy_defect_unit: DefectUnit | None = Field(default=None, json_schema_extra=D_EASY_UNIT)
    review_shapes_deferred: list[ExamShape] | None = Field(
        default=None, json_schema_extra=D_SHAPES_DEFERRED
    )
    review_combine: ReviewCombine | None = Field(default=None, json_schema_extra=D_REVIEW_COMBINE)
    template: Literal["tmpl-1"] = Field(default="tmpl-1", json_schema_extra=D_TEMPLATE)
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: LogLevel = Field(default="info", json_schema_extra=D_LOG)
    num_workers: int = Field(default=0, ge=0, json_schema_extra=D_WORKERS)


class VerifiersParams(BaseModel):
    """verifiers — 입력 없음(정본 패키지의 도구 안 사본에서 만듦, 계약 §3.2)."""

    model_config = _STRICT
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class BuildParams(BaseModel):
    """build — 원천 하나 → 그 원천의 과제들(계약 §3.1). 회차 2 부터 구현."""

    model_config = _STRICT
    clean: ArtRef
    qa: ArtRef | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    statute: ArtRef | None = None
    verifiers: ArtRef
    interp_sheet: ArtRef | None = None
    calc_sheet: ArtRef | None = None
    tasks: list[TaskName] = Field(min_length=1)
    law_qa_context: LawQaContext
    polarity_balance: PolarityBalance
    interp_polarity_gate: InterpPolarityGate
    rule_calc: RuleCalc
    mrc_unanswerable_pairs: bool
    qa_quality: QaQuality
    civil_prec_qa: CivilPrec
    civil_qa_uses: list[CivilUse]
    llm_generated_policy: LlmGeneratedPolicy
    unknown_origin: str = Field(min_length=1)
    share_tags_known: list[str]
    police_ministries: list[str]
    near_dup: NearDup
    template: Literal["tmpl-1"] = "tmpl-1"
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class SheetParams(BaseModel):
    """sheet — 틀마다 run 하나(계약 §3.3). 회차 4: interp_polarity 틀 · 회차 5: rule_table 틀(입력 statute — 법령 정제 문서).
    경계 재료(marks·registry·registry_final·blocklist·near_index·blocklist_gen)는 계약 §7 「시트의 표집 전에도 B1~B5 를 같은 규칙으로」를 지키려고 받음
    (계약 §3.3 표에는 없음 — 구현 회차 4 보고 ★)."""

    model_config = _STRICT
    frame: Frame
    sheet_qa: list[ArtRef] | None = None
    sheet_clean: list[ArtRef] | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    statute: ArtRef | None = None
    interp_polarity_gate: InterpPolarityGate | None = None
    rule_calc: RuleCalc | None = None
    near_dup: NearDup | None = None
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class CptParams(BaseModel):
    """cpt — 원천 하나 → 그 원천의 CPT 규칙 문답(계약 판 2 §19.1). 경계 재료는 build 와 같은 역할 · 붙일 자리는 조각 산출(chunks)."""

    model_config = _STRICT
    clean: ArtRef
    chunks: ArtRef
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    statute: ArtRef | None = None
    forms: list[CptForm] | None = None
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class ExamParams(BaseModel):
    """exam — 원천 하나(법령 또는 판례) → 기출꼴 4지 지시학습 기록(계약 판 3 §22.11). 경계 재료는 build·cpt 와 같은 역할."""

    model_config = _STRICT
    clean: ArtRef
    statute: ArtRef | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    exam_review: ArtRef | None = None
    max_items: int | None = Field(default=None, ge=1)
    subjects: ExamSubjects = Field(default_factory=ExamSubjects)
    in_force_on: str = Field(default=EXAM_IN_FORCE_ON, pattern=DATE_RE)
    prec_min_year: int | None = Field(default=EXAM_PREC_MIN_YEAR, ge=1945, le=2100)
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(default_factory=list)
    exam_case: ArtRef | None = None
    law_per_case_max: float = Field(default=EXAM_LAW_PER_CASE_MAX, gt=0.0)
    police_statute_ids_path: str = Field(min_length=1)
    police_statute_ids_sha256: str = Field(pattern=SHA_PREFIXED)
    share_tags_known: list[str]
    review_filled_path: str | None = None
    review_filled_sha256: str | None = Field(default=None, pattern=SHA_PREFIXED)
    review_sample_n: int = Field(ge=1)
    review_max_upper: ReviewUpper
    review_answer_defect_unit: DefectUnit = EXAM_ANSWER_DEFECT_UNIT
    review_easy_defect_unit: DefectUnit = EXAM_EASY_DEFECT_UNIT
    review_shapes_deferred: list[ExamShape] = Field(
        default_factory=lambda: list(EXAM_SHAPES_DEFERRED)
    )
    review_combine: ReviewCombine = EXAM_REVIEW_COMBINE
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class ExamSheetParams(BaseModel):
    """sheet --frame exam_item — 기출꼴 문항 꼴별 검수 시트(계약 판 3 §22.9 ②). 입력 정제 문서는 sheet_clean 하나(원천 run 마다)."""

    model_config = _STRICT
    frame: Literal["exam_item"]
    sheet_clean: list[ArtRef] = Field(min_length=1, max_length=1)
    statute: ArtRef | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    subjects: ExamSubjects = Field(default_factory=ExamSubjects)
    in_force_on: str = Field(default=EXAM_IN_FORCE_ON, pattern=DATE_RE)
    prec_min_year: int | None = Field(default=EXAM_PREC_MIN_YEAR, ge=1945, le=2100)
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(default_factory=list)
    police_statute_ids_path: str = Field(min_length=1)
    police_statute_ids_sha256: str = Field(pattern=SHA_PREFIXED)
    review_sample_n: int = Field(ge=1)
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class ExamPoolParams(BaseModel):
    """exam_pool — 원천 하나(법령·판례·교재·매뉴얼) → 기출꼴 참 후보 문장 풀 exam_pool_jsonl(계약 판 4 §22.22.1). 경계 재료·과목·현행 기준일은 exam 과 같은 키."""

    model_config = _STRICT
    clean: ArtRef
    statute: ArtRef | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    subjects: ExamSubjects = Field(default_factory=ExamSubjects)
    in_force_on: str = Field(default=EXAM_IN_FORCE_ON, pattern=DATE_RE)
    prec_min_year: int | None = Field(default=EXAM_PREC_MIN_YEAR, ge=1945, le=2100)
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(default_factory=list)
    police_statute_ids_path: str = Field(min_length=1)
    police_statute_ids_sha256: str = Field(pattern=SHA_PREFIXED)
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class ExamGenParams(BaseModel):
    """exam_gen — 원천 하나 + 풀 + 채택된 거짓 문장(examgen) → 기출꼴 문항 exam_gen_sft_jsonl(계약 판 4 §22.22.2).
    limit = 표본 실행(쓸 거짓 문장 수 상한 — sha256 순 앞 N, 문서는 자르지 않음 — 시범 거짓 산출을 받는 실행)."""

    model_config = _STRICT
    clean: ArtRef
    statute: ArtRef | None = None
    pool: ArtRef
    gen_false: ArtRef
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    exam_gen_review: ArtRef | None = None
    max_items: int | None = Field(default=None, ge=1)
    subjects: ExamSubjects = Field(default_factory=ExamSubjects)
    in_force_on: str = Field(default=EXAM_IN_FORCE_ON, pattern=DATE_RE)
    prec_min_year: int | None = Field(default=EXAM_PREC_MIN_YEAR, ge=1945, le=2100)
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(default_factory=list)
    police_statute_ids_path: str = Field(min_length=1)
    police_statute_ids_sha256: str = Field(pattern=SHA_PREFIXED)
    share_tags_known: list[str]
    review_filled_path: str | None = None
    review_filled_sha256: str | None = Field(default=None, pattern=SHA_PREFIXED)
    review_sample_n: int = Field(ge=1)
    review_max_upper: ReviewUpper
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class ExamGenSheetParams(BaseModel):
    """sheet --frame exam_gen_item — 생성 몫 문항 검수 시트(갈래 = 원천, 계약 판 4 §22.22.2 ⑦). 입력은 exam_gen 과 같은 재료(정제 문서는 sheet_clean 하나)."""

    model_config = _STRICT
    frame: Literal["exam_gen_item"]
    sheet_clean: list[ArtRef] = Field(min_length=1, max_length=1)
    statute: ArtRef | None = None
    pool: ArtRef
    gen_false: ArtRef
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    blocklist_gen: ArtRef | None = None
    subjects: ExamSubjects = Field(default_factory=ExamSubjects)
    in_force_on: str = Field(default=EXAM_IN_FORCE_ON, pattern=DATE_RE)
    prec_min_year: int | None = Field(default=EXAM_PREC_MIN_YEAR, ge=1945, le=2100)
    extra_statutes: list[Annotated[str, Field(pattern=LAW_ID6)]] = Field(default_factory=list)
    police_statute_ids_path: str = Field(min_length=1)
    police_statute_ids_sha256: str = Field(pattern=SHA_PREFIXED)
    review_sample_n: int = Field(ge=1)
    near_dup: NearDup
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class GeneralParams(BaseModel):
    """general — 일반 지시·대화·안전 원천 하나의 QA 기록 → 지시학습 기록 general_sft_jsonl(계약 판 6 §21 — 문안의 판 3).
    qa 는 선택으로 두고 시작 전 검사 inputs.general_qa_present 가 집행(계약 §21.9 — 오류 input_invalid). 원천 → 꼴 표는 계약 상수(general.GENERAL_SOURCES_V1).
    045 run 만 knowledge_dialog_reference_*(둘 다 필수), Nemotron run 만 safety_label_gate(필수)·safety_sheet — 다른 run 이 받으면 param_invalid."""

    model_config = _STRICT
    qa: ArtRef | None = None
    clean: ArtRef | None = None
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    safety_sheet: ArtRef | None = None
    llm_generated_policy: LlmGeneratedPolicy
    unknown_origin: str = Field(min_length=1)
    near_dup: NearDup
    knowledge_dialog_reference_text: RefText | None = None
    knowledge_dialog_reference_loss: RefLoss | None = None
    safety_label_gate: SafetyLabelGate | None = None
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


class SafetySheetParams(BaseModel):
    """sheet --frame safety_label — Nemotron 안전 라벨 층별 검수 시트(계약 §21.6). 입력 QA 는 sheet_qa 하나(Nemotron 반입 산출),
    후보 = general 과 같은 변환·경계 검사를 지난 Nemotron 기록(관문 앞) — 그래서 general 의 출처 규칙·근접 값을 같은 키로 받음."""

    model_config = _STRICT
    frame: Literal["safety_label"]
    sheet_qa: list[ArtRef] = Field(min_length=1, max_length=1)
    marks: ArtRef
    registry: ArtRef
    registry_final: ArtRef
    blocklist: ArtRef
    near_index: ArtRef
    llm_generated_policy: LlmGeneratedPolicy
    unknown_origin: str = Field(min_length=1)
    near_dup: NearDup
    safety_label_gate: SafetyLabelGate
    seed: int = Field(default=0, ge=0)
    limit: int | None = Field(default=None, ge=1)
    log_level: LogLevel = "info"
    num_workers: int = Field(default=0, ge=0)


PARAMS_MODEL = TrainsetParams  # tool.toml [tool].params_model
MODELS: dict[str, type[BaseModel]] = {
    "build": BuildParams,
    "verifiers": VerifiersParams,
    "sheet": SheetParams,
    "cpt": CptParams,
    "exam": ExamParams,
    "exam_pool": ExamPoolParams,
    "exam_gen": ExamGenParams,
    "general": GeneralParams,
}
#: 명령 → 그 명령이 받는 키(다른 명령의 키를 쓰면 어느 명령의 키인지 알려 줌)
COMMAND_KEYS: dict[str, tuple[str, ...]] = {c: tuple(m.model_fields) for c, m in MODELS.items()}
#: sheet 의 exam_item 틀은 ExamSheetParams(판 3) — 키 집합은 두 모델의 합
COMMAND_KEYS["sheet"] = tuple(
    dict.fromkeys(
        [
            *SheetParams.model_fields,
            *ExamSheetParams.model_fields,
            *ExamGenSheetParams.model_fields,
            *SafetySheetParams.model_fields,
        ]
    )
)
#: 없어진·바뀐 키(키 → 이주 안내). 판 1 은 비어 있음
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = ("log_level", "num_workers")
