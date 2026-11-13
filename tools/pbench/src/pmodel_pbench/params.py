# SPDX-License-Identifier: Apache-2.0
"""pbench 파라미터 — docs/tools/pbench.md §5 표가 문안. 기본값은 이 모델에만 둔다(tool.toml [parameters] 는 여기서 생성).

명령마다 엄격 모델 하나(`IdsParams`·`HoldoutParams`)로 검증하고, tool.toml 의 `params_model` 은 두 모델의 **합집합** `PbenchParams`
(명령마다 필수인 키는 합집합에서 null 허용·선택 — 명령별 필수는 precheck `params.schema` 가 그 명령의 모델로 봄. 계약 §5 「생성 표는 합집합의 표」).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_STRICT = ConfigDict(extra="forbid", frozen=True)
REGROUP_KEYS = ("doc_id", "case_key", "context_hash", "question_near_dup")
REGROUP_IMPLEMENTED = (
    "doc_id",
    "case_key",
    "context_hash",
    "question_near_dup",
)  # 넷째는 QA 입력이 없을 때 해당 없음으로 통과
TIERS = ("easy", "main", "final_aux", "final_heldout")
TIERS_IMPLEMENTED = ("easy", "main")
POLICIES = ("keep_in_cpt", "remove_held_out")
POLICIES_IMPLEMENTED = ("keep_in_cpt",)
POSITIONS = ("balanced_cyclic", "random_once", "pride")
POSITIONS_IMPLEMENTED = ("balanced_cyclic",)
LOG_LEVELS = ("debug", "info", "warning", "error")
IDS_KEYS = (
    "text",
    "qa",
    "qa_domain",
    "registry_prior",
    "registry_eval",
    "qa_reserve",
    "duty_precedent_articles",
    "duty_precedent_max",
    "eval_use_sources",
    "full_run_approval",
    "final_heldout_sources",
    "time_split_after",
    "item_sampling",
    "source_doc_policy",
    "regroup_keys",
    "seed",
    "limit",
    "log_level",
)
HOLDOUT_KEYS = (
    "candidates",
    "registry",
    "external",
    "tiers",
    "easy_share",
    "position",
    "seed",
    "limit",
    "log_level",
)
#: holdout_dev(기준점용 개발 묶음 — pbench.md §19): 외부 문항만 받고 tier 는 main 하나, 예시 풀을 따로 낸다
DEV_KEYS = (
    "registry",
    "external",
    "context",
    "external_dev",
    "exam_split",
    "final_heldout_sources",
    "position",
    "seed",
    "limit",
    "log_level",
)
#: final(봉인 시험 묶음 0.1판 S1 — pbench.md §20.5): 사람 저작 봉인 묶음 셋·v0.1·차단목록 v0.1·겹침 보고·근접 색인
FINAL_KEYS = (
    "external",
    "context",
    "candidates",
    "qa_domain",
    "registry",
    "registry_eval",
    "marks",
    "blocklist_other",
    "regroup_keys",
    "near_dup",
    "giant_component_max_share",
    "exam_split",
    "final_heldout_sources",
    "gate_ids_sha256",
    "scored_tier",
    "scored_min_items",
    "task_by",
    "position",
    "full_run_approval",
    "seed",
    "limit",
    "log_level",
)
#: overlap(근접 중복 실측 표 — §20.1, 판 6 S2): 사람 값이 없어도 돈다(near_dup·giant_component_max_share 를 받지 않음)
OVERLAP_KEYS = (
    "external",
    "qa_domain",
    "candidates",
    "registry",
    "registry_eval",
    "regroup_keys",
    "seed",
    "limit",
    "log_level",
)
#: final_gen(생성 갈래 — §20.3 ⑩)
GEN_KEYS = (
    "gen_items",
    "registry",
    "near_index",
    "blocklist_human",
    "gen_prior",
    "near_dup",
    "position",
    "full_run_approval",
    "seed",
    "limit",
    "log_level",
)
#: 명령 → 받는 키(명령 사이 키 혼동을 param_invalid 로 막는 데 씀)
COMMAND_KEYS = {
    "ids": IDS_KEYS,
    "holdout": HOLDOUT_KEYS,
    "holdout_dev": DEV_KEYS,
    "final": FINAL_KEYS,
    "final_gen": GEN_KEYS,
    "overlap": OVERLAP_KEYS,
}


def _doc(text: str, **extra: object) -> dict[str, object]:
    return {"doc": text, **extra}


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


def _count_keys(v: dict[str, list[str]] | None) -> dict[str, list[str]] | None:
    """셈 조건 키 꼴 = 「subset」 또는 「src.<필드>」(pbench.md §17.11 ①) — 그 밖은 스키마 위반(param_invalid)."""
    for k in v or {}:
        if k != "subset" and not (k.startswith("src.") and len(k) > 4):
            raise ValueError(f"셈 조건 키 {k!r}: 「subset」 또는 「src.<필드>」 꼴만 씁니다")
    return v


class QaReserve(BaseModel):
    model_config = _STRICT
    target_items: int = Field(ge=0)
    count_where: dict[str, Annotated[list[str], Field(min_length=1)]] | None = None
    count_except: dict[str, Annotated[list[str], Field(min_length=1)]] | None = None

    _check_where = field_validator("count_where")(_count_keys)
    _check_except = field_validator("count_except")(_count_keys)


class ItemSampling(BaseModel):
    model_config = _STRICT
    per_statute: int = Field(ge=0)
    police_statute_max: int = Field(ge=0)
    police_ministries: list[str]


class ExternalDev(BaseModel):
    """holdout_dev: 외부 문항 task 의 세분 기준(원천이 적어 둔 필드 이름)과 예시 풀 크기(pbench.md §19.2·§19.3)."""

    model_config = _STRICT
    task_by: str = Field(min_length=1)
    pool_per_task: int | None = Field(default=None, ge=0)


class ExamSplit(BaseModel):
    """holdout_dev: 기출 분할 수(config holdout.polqa_split 그대로 — 도구는 gate·tune 만 읽고 reserve 는 읽지 않는다, §19.4)."""

    model_config = _STRICT
    tune: int = Field(ge=0)
    gate: int = Field(ge=0)
    reserve: int | None = Field(default=None, ge=0)


class NearDup(BaseModel):
    """질문 근접 중복 경계값(config holdout.near_dup — 사람 값 Q2-164, §20.3 ③). 값이 하나라도 null 이면 final·final_gen 은 시작 전 param_value_missing(S2)."""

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

    def missing(self) -> list[str]:
        """값이 빈(null) 칸 이름들 — 비어 있지 않아야 final·final_gen 이 돈다."""
        return [k for k, v in self.model_dump().items() if v is None]


D_TEXT = _doc(
    "ids: 입력 text_jsonl 참조 목록 [{ref, content_id, path}] — spine 이 레시피 consumes.text(목록, S2)를 해석해 넣음. 판 3: text·qa 가운데 하나 이상(precheck)"
)
D_QA = _doc(
    "ids: 입력 qa_jsonl 참조 목록 [{ref, content_id, path}] — 평가 전용 원천(권리 train = deny 이고 evaluate ≠ deny)의 문항 기록을 보존 단위(kind record)로(계약 판 3, pbench.md §16). spine 이 레시피 consumes.qa(목록, S2)를 해석해 넣음. text·qa 가운데 하나 이상"
)
D_QA_DOMAIN = _doc(
    "ids: 입력 qa_jsonl 참조 목록 [{ref, content_id, path}] — 학습에도 쓰는 도메인 QA 원천(권리 train ≠ deny — 평가 전용 원천이면 input_invalid)의 기록 가운데 보존 규칙이 고른 것을 보존 단위(kind record)로(계약 판 4, pbench.md §17). 그 qa 의 parent text(지문 문서)는 경계 검사·묶음에서만 읽음. qa 와 같은 run 에서 받지 않음. 기본 [](params 해시에서 빠짐)"
)
D_PRIOR = _doc(
    "ids: 옛 배선 판 id_registry 참조(제어 parent registry_prior) — 있으면 postcheck pbench.contains_prior 가 옛 판의 단위마다 같은 unit_id·reason·train_policy 가 새 판에 있는지 봄(계약 판 4, pbench.md §17.4). 기본 null(params 해시에서 빠짐)"
)
D_EVAL = _doc(
    "ids: 평가 목록 id_registry 참조(제어 parent registry_eval) — 있으면 postcheck pbench.sources_disjoint_from 가 이 판의 sources 가 평가 목록의 sources 와 겹치지 않음을 봄(계약 판 4, pbench.md §17.2). 기본 null(params 해시에서 빠짐)"
)
D_RESERVE = _doc(
    "ids: 원천별 보존 문항 수 목표 {<원천>: {target_items, count_where?, count_except?}} — config holdout.qa_reserve(사람 값 Q2-140·D2-0306). 사건·문서 단위로 해시 순에 셈이 1 이상인 단위만 목표 문항 수에 닿을 때까지 고름. 셈 대상 기록 = 제외 표시 없음 ∧ count_where({키: [값…]} — 키마다 기록 값이 목록에 있음) ∧ count_except(어느 키에도 맞지 않음). 키 꼴 = subset(metadata.subset) 또는 src.<필드>(metadata.src.<필드>), 값 = 원천 문자열 그대로(어느 기록에도 맞지 않는 값은 input_invalid). 목록에 없는 원천은 학습만(보존 0). qa_domain 이 있을 때만 뜻이 있음. 기본 null(params 해시에서 빠짐)"
)
D_DUTY_ART = _doc(
    "ids: 직무 판례 조문 목록 — config holdout.duty_precedent_articles(사람 값 Q2-140·D2-0306). 항목 꼴 「<법령 이름>」 = 그 법 전 조문, 「<법령 이름> 제N조[의M]」 = 그 조 하나(항·호는 보지 않음, 이름은 공백을 지운 문자열이 같아야 함). 판례 원문의 참조조문 칸을 pbench.md §17.11 ② 규칙(괄호·머리표 지움·쉼표로 나눔·앞 조각 법령 이름 이어받기)으로 읽어 인용 가운데 하나라도 걸리면 그 판례가 후보. 기본 [](params 해시에서 빠짐)"
)
D_DUTY_MAX = _doc(
    "ids: 직무 판례(duty_precedent) 상한 — config holdout.duty_precedent_max(사람 값 Q2-140). 후보(시점 분리·묶음 닫기로 이미 보존된 판례는 뺌)를 sha256(duty:<seed>:<판례일련번호>) 순으로 앞에서 이만큼. duty_precedent_articles 가 있으면 필수. 기본 null(params 해시에서 빠짐)"
)
D_FULL = _doc(
    "ids: 전체 실행 승인 = 결정 번호@승인한 표본 산출물 id 12자(사람이 적음 — config holdout.study_full_run_approval, 이 기계의 config.local.yaml). qa_domain 이 있는 실행이 --limit 없이 돌 때 null 이거나 같은 이름 아래 그 id 의 표본 산출물이 없거나 그 표본의 파라미터·입력 content_id·도구 판이 지금 실행과 다르면 precheck 거부(full_run_not_approved). text·qa 만인 실행(v0·eval)에는 걸지 않음. cache_ignore(산출물 정체에 들지 않음). pbench.md §17.11 ⑥-5"
)
D_EVAL_USE = _doc(
    "ids: 쓰임이 평가 전용인 학습 허용 원천 이름 목록 — config qa.trustbench_exception.sources(ingest 설정 — 사람 결정 D2-0095 의 정본 한 곳). qa_domain 원천이 여기 들면 기록 전부 사유 eval_use. 목록의 원천은 qa_domain 입력에 있어야 함. 기본 [](params 해시에서 빠짐)"
)
D_FINAL = _doc(
    "ids: 최종 보존 후보 원천 이름 목록 — qa 입력 원천이 여기 들면 단위 사유 final_reserve, 아니면 eval_source. config holdout.final_heldout_sources. 목록의 원천은 qa 입력에 있어야 함(precheck inputs.final_sources_wired). 계약 판 3. holdout_dev: 이 원천(또는 보존 ID 목록이 final_reserve 로 적은 기록)이 external 입력에 있으면 거부(precheck inputs.dev_no_final_sources, pbench.md §19.4 ①)"
)
D_SPLIT = _doc(
    "ids: 시점 분리 기준 달 YYYY-MM(그 달 1일 이후 선고 판례를 문서째 보존) — config holdout.recent_precedent_after. text 입력이 있으면 필수(판 3)"
)
D_SAMP = _doc(
    "ids: 법령 조문 항목 표집 {per_statute, police_statute_max, police_ministries} — config holdout.statute_qa_sampling. text 입력이 있으면 필수(판 3)"
)
D_POLICY = _doc(
    "ids: 원천 문서 정책 — config holdout.source_doc_policy. text 입력이 있으면 필수(판 3)",
    implemented=list(POLICIES_IMPLEMENTED),
)
D_REGROUP = _doc(
    "ids: 묶음 키 — config holdout.regroup_unit. question_near_dup 는 qa 입력이 있을 때 뜻이 있음(판 3 — 같은 원천 안 같은 group_id + 원천 사이 정규화 질문·보기 일치; case_key·context_hash 는 기록에 해당 없어 pbench.qa_units.keys_not_applied). ids 명령 필수",
    implemented=list(REGROUP_IMPLEMENTED),
)
D_SEED = _doc(
    "항목 표집·tier 나누기 시드(도구 기본값 0 — 보존 집합을 바꾸는 손잡이). holdout_dev: 예시 풀·기출 분할의 해시 시드"
)
D_LIMIT = _doc(
    "표본 실행 — ids: 입력마다 단위 해시 순 앞 N 단위 + 보존 바닥, holdout·holdout_dev: 입력이 표본이면 전부(공통 §A3)"
)
D_LOG = _doc("로그 수준(cache_ignore)")
D_CAND = _doc(
    "holdout: 평가 후보 bench_candidates 참조 목록 ≥ 1(S2). holdout 명령 필수. final: ≥ 1, overlap: 선택(판 6)"
)
D_REG = _doc(
    "holdout: 보존 ID id_registry 참조(제어 parent). holdout·holdout_dev 명령 필수. holdout_dev 는 평가용 목록(id-registry-eval-v0)을 받아 입력 기록마다 record 단위가 있는지 봄(precheck inputs.external_registered)"
)
D_EXT = _doc(
    "holdout: 외부 다지선다 qa_jsonl 참조 목록(선택 — ingest 어댑터가 생긴 뒤의 조건부 갈래). holdout_dev: 개발 묶음의 입력(필수 ≥ 1, 원천이 적어 둔 필드로 task 를 세분 — 최종 보존 원천은 거부). final·overlap(판 6): 기출 두 산출 + 대조만 하는 원천(KMMLU-Redux) — overlap 은 ≥ 1"
)
D_TIERS = _doc("holdout: 만들 tier — 판 1 구현은 easy·main", implemented=list(TIERS_IMPLEMENTED))
D_EASY = _doc("holdout: 묶음을 easy 로 보낼 몫(sha256 첫 바이트 < 256 × 값)")
D_EXTDEV = _doc(
    "holdout_dev: {task_by, pool_per_task} — config holdout.dev_suites.<원천 키>(pbench.md §19.2·§19.3). task_by = 기록 metadata.src 의 필드 이름(문항 task = external:<원천>:<그 필드 값>, 필드가 비면 거부 — 조용히 묶지 않음), pool_per_task = 과제마다 예시 풀로 뗄 묶음 수(null = 풀을 이 방식으로 만들지 않음; exam_split 과 함께 줄 수 없음). holdout_dev 명령 필수"
)
D_CONTEXT = _doc(
    "holdout_dev: 지문 text_jsonl 참조 목록(선택, 여럿 가능 — external 의 parent 문서 산출물, 기출은 doc_role = qa_context 문서). 외부 문항 가운데 prompt.context_mode ≠ none 인 문항의 지문을 doc_ref.doc_id 로 찾아 prompt.question 앞에 `{지문}` + 빈 줄 하나 + `{질문}` 꼴로 접음(pbench.md §19.10). 지문이 필요한 문항이 있는데 이 입력이 없거나 문서를 못 찾으면 input_invalid(조용히 지문 없이 싣지 않음). 묶음·분할(gate·tune·풀)·줄기+보기 열쇠는 지문에 닿지 않음. 기본 [](params 해시에서 빠짐)"
)
D_EXAM = _doc(
    "holdout_dev: 기출 분할 수 {tune, gate, reserve?} — config holdout.polqa_split 그대로(reserve 는 읽지 않음). 있으면 gate(봉인 후보)를 먼저 정해 산출에 싣지 않고 id 목록·sha256 만 measure 로 고정, tune 은 suite_main·나머지는 suite_pool(pbench.md §19.4). 해시 시드 = seed. 없으면 이 분할을 하지 않음"
)
D_POS = _doc(
    "holdout: 정답 위치 처리 — config bench.mcq_position. holdout·holdout_dev 명령 필수",
    implemented=list(POSITIONS_IMPLEMENTED),
)

D_F_EXT = _doc(
    "final: 외부 문항 qa_jsonl 참조 목록(≥ 1) — 2026 기출(final_heldout_sources 원천)·2022~2025 기출(시행 연도를 읽을 수 있는 원천 — gate 고정 목록의 재료)·대조만 하는 원천(KMMLU-Redux 등, S2). 원천마다 산출물 하나. final 명령 필수(pbench.md §20.2)"
)
D_F_CAND = _doc(
    "final: 채점형 후보 bench_candidates 참조 목록(≥ 1 — 조문 번호 맞히기·115 쟁점 극성). 후보의 parent registry 는 registry(연구용 v0) 와 같아야 함. 각 과제에서 묶음 해시 순으로 scored_min_items 에 닿을 때까지 담음"
)
D_F_REG = _doc(
    "final·final_gen: 보존 목록 id_registry(제어 parent). final = 연구용 v0(version = v0, purpose = study — id-registry-study-v0, v0.1 이 이 판을 품음), final_gen = final 이 낸 v0.1"
)
D_F_REGEV = _doc(
    "final: 평가 목록 id_registry(id-registry-eval-v0, 제어 parent) — 평가 기록마다 record 단위·묶음. final 명령 필수. marks 의 평가 목록과 같은 산출물이어야 함(precheck inputs.marks_eval_list_same)"
)
D_F_MARKS = _doc(
    "final: prep cross 의 표시 겹 clean_marks(제어 parent) — 평가 문항별 학습 쪽 적중(eval.eval_refs)을 contam 에 모음(재지 않음)"
)
D_F_OTHER = _doc(
    "final: 개발 묶음 차단목록 blocklist 참조 목록(선택, 제어 parent — blocklist-study-v0 등) — 파생 층 줄을 v0.1 차단목록에 합침, id 층은 복사하지 않고 v0.1 ∪ 평가 목록 단위 안에 있는지만 봄. 기본 []"
)
D_F_NEAR = _doc(
    "final·final_gen: 근접 중복 경계값 {exact_max_chars, jaccard_from_chars, jaccard, short_min_words, answer_token_vocab} — config holdout.near_dup(사람 값 Q2-164, `pmodel run holdout_overlap` 실측 표 뒤). 값이 하나라도 null 이면 표본·전체 모두 시작 전 param_value_missing. 길이 L(틀 제거·정규화 뒤) ≤ exact_max_chars 는 정규화 글 완전 일치만, ≥ jaccard_from_chars 는 글자 5-그램 Jaccard ≥ jaccard, 사이는 문턱이 1.0 에서 jaccard 로 선형. short_min_words 어절 미만이거나 answer_token_vocab 만으로 된 글(정규화 전 어절)은 근접 간선을 만들지 않고 사유별로 셈. 기본 null"
)
D_F_GIANT = _doc(
    "final: 거대 성분 경보 몫 0 < x ≤ 1 — config holdout.giant_component_max_share(사람 값 Q2-097). 한 성분이 한 과제 문항의 이 몫을 넘으면 postcheck 실패. null 이면 전체 실행은 param_value_missing, 표본은 셈만"
)
D_F_GATE = _doc(
    "final: 2022~2025 기출 gate 목록(§19.4 ①~④ 로 다시 구함)의 고정 기록 sha256 — config holdout.final_aux_gate_ids_sha256(D2-0440 ①). 다르면 시작 전 input_invalid. 입력 기출이 표본 산출물이면 대조하지 않음(전체 목록이 아님)"
)
D_F_TIER = _doc(
    "final: 채점형 묶음의 tier — config holdout.scored_tasks_tier(지금 final_aux, D2-0427)"
)
D_F_MINITEMS = _doc("final: 채점형 과제당 문항 수 — config holdout.min_items_per_task")
D_F_TASKBY = _doc(
    "final: 기출 문항 task 의 세분 필드 이름(metadata.src.<필드>, 예 Subject — config holdout.dev_suites.<원천>.task_by). null 이면 task = external:<원천>. 필드가 비면 input_invalid. 계약 §20.5 에 없는 선택 키(구현 쪽 결정)"
)
D_F_CTXQ = _doc(
    "final: 지문 text_jsonl 참조 목록(선택, 여럿) — 봉인 문항 가운데 context_mode ≠ none 문항의 지문을 {지문} + 빈 줄 + {질문} 으로 접음(§20.3 ②). 기본 []"
)
D_F_QAD = _doc(
    "final: 학습 쪽 도메인 QA qa_jsonl 참조 목록(선택, carries = false) — 평가 문항과 줄기+정렬 보기 열쇠가 같은 기록을 같은 성분으로(S1 = 정확 일치). 글은 메모리에서만 쓰고 산출에 싣지 않음. 기본 []"
)
D_G_ITEMS = _doc(
    "final_gen: 생성 도구의 벤치 용도 산출 bench_candidates 참조 목록(≥ 1) — item_origin = generated · gen.purpose = bench · gen.review.status = passed 인 문항만(아니면 입력째 거부)"
)
D_G_NEAR = _doc(
    "final_gen: final 의 near_index(overlap_index, 제어 parent) — 봉인 문항 근접 색인(해시만). 사람 저작 봉인 문항과 가까운 생성 문항을 봉인 묶음을 열지 않고 가려냄"
)
D_G_HUMAN = _doc(
    "final_gen: final 의 차단목록 v0.1(제어 parent) — 열쇠 완전 일치 대조(near_human_sealed 로 셈)"
)
D_G_PRIOR = _doc(
    "final_gen: 직전 생성 차단목록의 불변 판(@v<N>, 선택, 제어 parent) — 그 파생 줄의 item_id 가 이번 입력 문항 id 에 모두 들어야 함(누적, precheck inputs.gen_prior_contained). 기본 null"
)
D_F_FULL = _doc(
    "final·final_gen: 전체 실행 승인 = 결정 번호@승인한 표본 산출물 id 12자(사람이 적음 — config holdout.final_full_run_approval·final_gen_full_run_approval). --limit 없는 실행이 null 이거나 표본이 다르면 precheck 거부(full_run_not_approved). cache_ignore"
)


class IdsParams(BaseModel):
    model_config = _STRICT
    text: list[ArtRef] = Field(default=[], json_schema_extra=D_TEXT)
    qa: list[ArtRef] = Field(default=[], json_schema_extra=D_QA)
    qa_domain: list[ArtRef] = Field(default=[], json_schema_extra=D_QA_DOMAIN)
    registry_prior: ArtRef | None = Field(default=None, json_schema_extra=D_PRIOR)
    registry_eval: ArtRef | None = Field(default=None, json_schema_extra=D_EVAL)
    qa_reserve: dict[str, QaReserve] | None = Field(default=None, json_schema_extra=D_RESERVE)
    duty_precedent_articles: list[str] = Field(default=[], json_schema_extra=D_DUTY_ART)
    duty_precedent_max: int | None = Field(default=None, ge=0, json_schema_extra=D_DUTY_MAX)
    eval_use_sources: list[str] = Field(default=[], json_schema_extra=D_EVAL_USE)
    full_run_approval: str | None = Field(
        default=None, pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$", json_schema_extra=D_FULL
    )
    final_heldout_sources: list[str] = Field(default=[], json_schema_extra=D_FINAL)
    time_split_after: str | None = Field(
        default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", json_schema_extra=D_SPLIT
    )
    item_sampling: ItemSampling | None = Field(default=None, json_schema_extra=D_SAMP)
    source_doc_policy: Literal["keep_in_cpt", "remove_held_out"] | None = Field(
        default=None, json_schema_extra=D_POLICY
    )
    regroup_keys: list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] = Field(
        min_length=1, json_schema_extra=D_REGROUP
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class HoldoutParams(BaseModel):
    model_config = _STRICT
    candidates: list[ArtRef] = Field(min_length=1, json_schema_extra=D_CAND)
    registry: ArtRef = Field(json_schema_extra=D_REG)
    external: list[ArtRef] = Field(default=[], json_schema_extra=D_EXT)
    tiers: list[Literal["easy", "main", "final_aux", "final_heldout"]] = Field(
        default=["easy", "main"], min_length=1, json_schema_extra=D_TIERS
    )
    easy_share: float = Field(default=0.5, ge=0.0, le=1.0, json_schema_extra=D_EASY)
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(json_schema_extra=D_POS)
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class HoldoutDevParams(BaseModel):
    """holdout_dev — 기준점용 개발 묶음(pbench.md §19). 외부 문항만 받는다(candidates 없음 — holdout 은 그대로 후보 ≥ 1)."""

    model_config = _STRICT
    external: list[ArtRef] = Field(min_length=1, json_schema_extra=D_EXT)
    context: list[ArtRef] = Field(default=[], json_schema_extra=D_CONTEXT)
    registry: ArtRef = Field(json_schema_extra=D_REG)
    external_dev: ExternalDev = Field(json_schema_extra=D_EXTDEV)
    exam_split: ExamSplit | None = Field(default=None, json_schema_extra=D_EXAM)
    final_heldout_sources: list[str] = Field(default=[], json_schema_extra=D_FINAL)
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(json_schema_extra=D_POS)
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )

    @model_validator(mode="after")
    def _one_pool_rule(self) -> HoldoutDevParams:
        if self.exam_split is not None and self.external_dev.pool_per_task is not None:
            raise ValueError(
                "exam_split 과 external_dev.pool_per_task 는 함께 줄 수 없습니다 — 예시 풀은 기출 분할의 나머지(exam_split)이거나 과제마다 뗀 묶음(pool_per_task) 둘 중 하나입니다(pbench.md §19.3·§19.4)"
            )
        return self


class FinalParams(BaseModel):
    """final — 사람 저작 봉인 묶음 셋·v0.1·차단목록 v0.1·겹침 보고·근접 색인(pbench.md §20, S1)."""

    model_config = _STRICT
    external: list[ArtRef] = Field(min_length=1, json_schema_extra=D_F_EXT)
    context: list[ArtRef] = Field(default=[], json_schema_extra=D_F_CTXQ)
    candidates: list[ArtRef] = Field(min_length=1, json_schema_extra=D_F_CAND)
    qa_domain: list[ArtRef] = Field(default=[], json_schema_extra=D_F_QAD)
    registry: ArtRef = Field(json_schema_extra=D_F_REG)
    registry_eval: ArtRef = Field(json_schema_extra=D_F_REGEV)
    marks: ArtRef = Field(json_schema_extra=D_F_MARKS)
    blocklist_other: list[ArtRef] = Field(default=[], json_schema_extra=D_F_OTHER)
    regroup_keys: list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] = Field(
        min_length=1, json_schema_extra=D_REGROUP
    )
    near_dup: NearDup | None = Field(default=None, json_schema_extra=D_F_NEAR)
    giant_component_max_share: float | None = Field(
        default=None, gt=0.0, le=1.0, json_schema_extra=D_F_GIANT
    )
    exam_split: ExamSplit = Field(json_schema_extra=D_EXAM)
    final_heldout_sources: list[str] = Field(min_length=1, json_schema_extra=D_FINAL)
    gate_ids_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", json_schema_extra=D_F_GATE)
    scored_tier: Literal["final_aux", "main"] = Field(json_schema_extra=D_F_TIER)
    scored_min_items: int = Field(ge=1, json_schema_extra=D_F_MINITEMS)
    task_by: str | None = Field(default=None, min_length=1, json_schema_extra=D_F_TASKBY)
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(json_schema_extra=D_POS)
    full_run_approval: str | None = Field(
        default=None, pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$", json_schema_extra=D_F_FULL
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


D_O_EXT = _doc(
    "overlap: 외부 문항 qa_jsonl 참조 목록(≥ 1) — 기출 두 산출 + KMMLU-Redux(대조만). 봉인 원천(2026 기출)도 표본에 듦 — 산출에 문항 글이 없으므로. overlap 명령 필수(pbench.md §20.2)"
)
D_O_CAND = _doc(
    "overlap: 채점형 후보 bench_candidates 참조 목록(선택) — 조문 번호 맞히기·115 쟁점 극성. 후보의 parent registry 는 registry(연구용 v0)와 같아야 함. 질문만 대조(틀 문구 제거는 과제별). 기본 []"
)
D_O_QAD = _doc(
    "overlap: 학습 쪽 도메인 QA qa_jsonl 참조 목록(선택, carries = false) — 평가 ↔ 학습 QA 쌍 표의 상대. 글은 메모리에서만 쓰고 산출에 싣지 않음. 기본 []"
)


class OverlapParams(BaseModel):
    """overlap — 근접 중복 실측 표(pbench.md §20.1·§20.8). 글 없는 표만 낸다."""

    model_config = _STRICT
    external: list[ArtRef] = Field(min_length=1, json_schema_extra=D_O_EXT)
    qa_domain: list[ArtRef] = Field(default=[], json_schema_extra=D_O_QAD)
    candidates: list[ArtRef] = Field(default=[], json_schema_extra=D_O_CAND)
    registry: ArtRef = Field(json_schema_extra=D_F_REG)
    registry_eval: ArtRef = Field(json_schema_extra=D_F_REGEV)
    regroup_keys: list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] = Field(
        min_length=1, json_schema_extra=D_REGROUP
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class FinalGenParams(BaseModel):
    """final_gen — 생성 갈래 봉인 묶음과 문항 단위 차단목록(pbench.md §20.3 ⑩)."""

    model_config = _STRICT
    gen_items: list[ArtRef] = Field(min_length=1, json_schema_extra=D_G_ITEMS)
    registry: ArtRef = Field(json_schema_extra=D_F_REG)
    near_index: ArtRef = Field(json_schema_extra=D_G_NEAR)
    blocklist_human: ArtRef = Field(json_schema_extra=D_G_HUMAN)
    gen_prior: ArtRef | None = Field(default=None, json_schema_extra=D_G_PRIOR)
    near_dup: NearDup | None = Field(default=None, json_schema_extra=D_F_NEAR)
    position: Literal["balanced_cyclic", "random_once", "pride"] = Field(json_schema_extra=D_POS)
    full_run_approval: str | None = Field(
        default=None, pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$", json_schema_extra=D_F_FULL
    )
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


class PbenchParams(BaseModel):
    """세 명령의 합집합(tool.toml [parameters] 생성용). 실행 검증은 명령별 모델."""

    model_config = _STRICT
    text: list[ArtRef] | None = Field(default=None, json_schema_extra=D_TEXT)
    qa: list[ArtRef] = Field(default=[], json_schema_extra=D_QA)
    qa_domain: list[ArtRef] = Field(default=[], json_schema_extra=D_QA_DOMAIN)
    registry_prior: ArtRef | None = Field(default=None, json_schema_extra=D_PRIOR)
    registry_eval: ArtRef | None = Field(default=None, json_schema_extra=D_EVAL)
    qa_reserve: dict[str, QaReserve] | None = Field(default=None, json_schema_extra=D_RESERVE)
    duty_precedent_articles: list[str] = Field(default=[], json_schema_extra=D_DUTY_ART)
    duty_precedent_max: int | None = Field(default=None, ge=0, json_schema_extra=D_DUTY_MAX)
    eval_use_sources: list[str] = Field(default=[], json_schema_extra=D_EVAL_USE)
    full_run_approval: str | None = Field(
        default=None, pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$", json_schema_extra=D_FULL
    )
    final_heldout_sources: list[str] = Field(default=[], json_schema_extra=D_FINAL)
    time_split_after: str | None = Field(
        default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", json_schema_extra=D_SPLIT
    )
    item_sampling: ItemSampling | None = Field(default=None, json_schema_extra=D_SAMP)
    source_doc_policy: Literal["keep_in_cpt", "remove_held_out"] | None = Field(
        default=None, json_schema_extra=D_POLICY
    )
    regroup_keys: (
        list[Literal["doc_id", "case_key", "context_hash", "question_near_dup"]] | None
    ) = Field(default=None, json_schema_extra=D_REGROUP)
    candidates: list[ArtRef] | None = Field(default=None, json_schema_extra=D_CAND)
    registry: ArtRef | None = Field(default=None, json_schema_extra=D_REG)
    external: list[ArtRef] = Field(default=[], json_schema_extra=D_EXT)
    context: list[ArtRef] = Field(default=[], json_schema_extra=D_CONTEXT)
    external_dev: ExternalDev | None = Field(default=None, json_schema_extra=D_EXTDEV)
    exam_split: ExamSplit | None = Field(default=None, json_schema_extra=D_EXAM)
    tiers: list[Literal["easy", "main", "final_aux", "final_heldout"]] = Field(
        default=["easy", "main"], json_schema_extra=D_TIERS
    )
    easy_share: float = Field(default=0.5, ge=0.0, le=1.0, json_schema_extra=D_EASY)
    position: Literal["balanced_cyclic", "random_once", "pride"] | None = Field(
        default=None, json_schema_extra=D_POS
    )
    marks: ArtRef | None = Field(default=None, json_schema_extra=D_F_MARKS)
    blocklist_other: list[ArtRef] = Field(default=[], json_schema_extra=D_F_OTHER)
    near_dup: NearDup | None = Field(default=None, json_schema_extra=D_F_NEAR)
    giant_component_max_share: float | None = Field(
        default=None, gt=0.0, le=1.0, json_schema_extra=D_F_GIANT
    )
    gate_ids_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$", json_schema_extra=D_F_GATE
    )
    scored_tier: Literal["final_aux", "main"] | None = Field(
        default=None, json_schema_extra=D_F_TIER
    )
    scored_min_items: int | None = Field(default=None, ge=1, json_schema_extra=D_F_MINITEMS)
    task_by: str | None = Field(default=None, min_length=1, json_schema_extra=D_F_TASKBY)
    gen_items: list[ArtRef] = Field(default=[], json_schema_extra=D_G_ITEMS)
    near_index: ArtRef | None = Field(default=None, json_schema_extra=D_G_NEAR)
    blocklist_human: ArtRef | None = Field(default=None, json_schema_extra=D_G_HUMAN)
    gen_prior: ArtRef | None = Field(default=None, json_schema_extra=D_G_PRIOR)
    seed: int = Field(default=0, ge=0, json_schema_extra=D_SEED)
    limit: int | None = Field(default=None, ge=1, json_schema_extra=D_LIMIT)
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", json_schema_extra=D_LOG
    )


#: 판 4 가 더한 키 — 기본값이면 params 해시·resolved_config 에서 뺀다(판 3 이하 실행의 params·산출 바이트 불변, [compat] 의 근거)
ADDED_PARAMS_OMIT_IF_DEFAULT = (
    "marks",  # 판 6(final 만 받음) — 기존 명령의 params 에는 없음
    "blocklist_other",
    "near_dup",
    "giant_component_max_share",
    "gate_ids_sha256",
    "scored_tier",
    "scored_min_items",
    "task_by",
    "gen_items",
    "near_index",
    "blocklist_human",
    "gen_prior",
    "qa_domain",
    "registry_prior",
    "registry_eval",
    "qa_reserve",
    "duty_precedent_articles",
    "duty_precedent_max",
    "eval_use_sources",
    "full_run_approval",
    "context",  # holdout_dev 의 지문 입력(§19.10) — 없으면 이 키가 생기기 전 holdout_dev 의 params 와 같다
)


def dump(p: BaseModel) -> dict[str, object]:
    """resolved_config 의 params — 판 4 가 더한 키가 기본값(없음)이면 적지 않는다."""
    d = p.model_dump(mode="json")
    for k in ADDED_PARAMS_OMIT_IF_DEFAULT:
        if k in d and d[k] in (None, [], {}):
            del d[k]
    for v in (
        d.get("qa_reserve") or {}
    ).values():  # 셈 조건이 없는 원천의 params 는 그 키가 생기기 전과 같게
        for c in ("count_where", "count_except"):
            if v.get(c) is None:
                v.pop(c, None)
    return d


MODELS: dict[str, type[BaseModel]] = {
    "ids": IdsParams,
    "holdout": HoldoutParams,
    "holdout_dev": HoldoutDevParams,
    "final": FinalParams,
    "final_gen": FinalGenParams,
    "overlap": OverlapParams,
}
#: 없어진·바뀐 키(spine outdated 규칙과 같은 꼴 — 키 → 이주 안내). 판 1 은 비어 있음
OUTDATED: dict[str, str] = {}
CACHE_IGNORE = (
    "log_level",
    "full_run_approval",
)  # tool.toml [tool].cache_ignore — ids 명령(holdout 은 아래)
HOLDOUT_CACHE_IGNORE = (
    "log_level",
)  # holdout 은 full_run_approval 을 받지 않으므로 본문의 params_hash_excludes 가 옛 판과 같음
PARAMS_MODEL = PbenchParams  # tool.toml [tool].params_model
