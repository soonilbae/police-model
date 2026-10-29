"""`register` 파라미터의 정본 — pydantic v2(extra="forbid", frozen, 중첩까지 forbid). 값은 레시피가 준다.

tool.toml `[parameters]` 는 `pmodel_ingest.toolspec.parameters_table()` 이 이 모델의 model_json_schema() 에서
만든다. 기본값은 이 모델에만 둔다(설계 §6.6). 이 판에서 구현된 값은 `IMPLEMENTED` 가 정본이다.
"""
from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

#: tool.toml [adapters] 의 사본(implemented + reserved 순서). 개발 시험·toolspec --check 가 tool.toml 과 같은지 본다.
ADAPTERS = ("law", "precedent", "admrul", "p115", "mrc016", "aihub_criminal", "aihub_admin", "p019", "trustbench",
            "news_mrc", "police_pdf", "kci_meta",
            "aihub_civil", "p114", "mrc151", "rlhf", "rag", "replay")
IMPLEMENTED_ADAPTERS = ("law", "precedent", "admrul", "p115", "mrc016", "aihub_criminal", "aihub_admin", "p019",
                        "trustbench", "news_mrc", "police_pdf", "kci_meta")
#: 산출물 선택성(계약 판 5) — tool.toml [adapters].produces_text·produces_qa 의 사본. raw 는 언제나.
PRODUCES_TEXT = ("law", "precedent", "admrul", "aihub_criminal", "aihub_admin", "aihub_civil", "p115", "p019", "p114",
                 "mrc016", "mrc151", "rag", "replay", "news_mrc")
PRODUCES_QA = ("aihub_criminal", "aihub_admin", "aihub_civil", "p115", "p019", "p114", "mrc016", "mrc151", "rlhf",
               "trustbench", "rag", "news_mrc")
#: 어댑터의 하위 이름(닫힌 목록, ingest.md §4.6). 값 = (하위 이름 목록, 파일 단위로 판정되는 하위). 구현된 QA 어댑터만 —
#: 나머지 어댑터는 그 계약에서 채운다(그 전에는 precheck 가 adapter_not_implemented 로 먼저 막음).
_LAWQA = (*(f"{k}_{t}" for k in ("law", "prec", "decision", "interp") for t in ("qa", "sum")), "source")
SUBSETS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "p115": (("issue_qa", "other_qa", "sbl_precedent", "sbl_adjudication"),
             ("issue_qa", "other_qa", "sbl_precedent", "sbl_adjudication")),
    "mrc016": (("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice", "unanswerable"),
               ("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice", "unanswerable")),
    "aihub_criminal": (_LAWQA, _LAWQA),
    "aihub_admin": (_LAWQA, _LAWQA),
    "p019": (("judgment", "terms"), ("judgment", "terms")),
    "trustbench": (("harmlessness", "helpfulness", "honesty", "honesty_train", "source_csv"),
                   ("harmlessness", "helpfulness", "honesty", "honesty_train", "source_csv")),
    "news_mrc": (("span_extraction", "span_inference", "text_entailment", "unanswerable"),
                 ("span_extraction", "span_inference", "text_entailment", "unanswerable")),
}
RIGHT_ACTIONS = ("download", "store", "train", "evaluate", "rag_index", "serve_output", "distribute",
                 "serve_passage", "cross_border_process", "release_weights")
ORIGIN_METHODS = ("human", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise")
ORIGIN_PARTS = ("question", "answer", "summary", "context", "reference")
RIGHT_LEVELS = ("deny", "poc_only", "allow")
IMPLEMENTED: dict[str, tuple[str, ...]] = {
    "adapter": IMPLEMENTED_ADAPTERS,
    "split_restore": ("none",),
    "route_assignment": ("none", "by_canonical_format"),   # police_pdf·kci_meta 의 기본값(§13.2)
    "relevance_meta": ("none", "rules_v3"),                 # kci_meta 의 기본값(§13.4 ⑤)
    "qa_extract": ("all", None),   # None = QA 어댑터가 아니라 값이 없음(적용 여부는 params.adapter_applicability)
    "out_of_scope_mode": ("register_only", None),   # include(내고 표시만)는 이 판 미구현 — 범위 밖 하위가 있는 원천은 회차 4
}
#: 결과에 영향이 없어 캐시 키에서 빼는 것(tool.toml cache_ignore). rights 는 키에 들어간다(권리 변경 = 새 산출물).
CACHE_IGNORE = ("log_level", "num_workers")
#: 오프라인 실행 env(spine pmodel_core.config.OFFLINE_ENV 와 같은 값 — 도구는 spine 을 import 하지 않으므로 사본).
#: ingest 는 네트워크를 쓰지 않지만 실행 중 이 값을 켜 하위 프로세스까지 오프라인으로 돈다(env.offline).
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "UV_OFFLINE": "1",
               "WANDB_MODE": "offline"}

Level = Literal["deny", "poc_only", "allow"]
_STRICT = ConfigDict(extra="forbid", frozen=True)


class Attachments(BaseModel):
    """index = 첨부 색인(files.jsonl), base = 색인의 path 가 가리키는 기준 디렉터리, scan = unindexed 탐색 디렉터리."""

    model_config = _STRICT
    index: str
    base: str
    scan: str


class Join(BaseModel):
    """보조 색인 조인: index(jsonl)의 key 와 원천의 source_key 가 같은 행에서 fields 를 metadata.src 로."""

    model_config = _STRICT
    index: str
    key: str
    source_key: str
    fields: list[str]


class IdField(BaseModel):
    model_config = _STRICT
    doc_kind: str
    field: str
    nullable: bool


class QaIdField(BaseModel):
    model_config = _STRICT
    subset: str
    field: str
    nullable: bool


class Rights(BaseModel):
    """행위 10개 → deny/poc_only/allow. 적히지 않은 행위 = deny(D2-0034). 끝 셋은 계약 판 7(D2-0102 ⑧·D2-0112 ①)."""

    model_config = _STRICT
    download: Level = "deny"
    store: Level = "deny"
    train: Level = "deny"
    evaluate: Level = "deny"
    rag_index: Level = "deny"
    serve_output: Level = "deny"
    distribute: Level = "deny"
    serve_passage: Level = "deny"
    cross_border_process: Level = "deny"
    release_weights: Level = "deny"


OriginMethod = Literal["human", "llm_permitted", "llm_assisted", "llm_prohibited", "unknown", "machine_noise"]


class Review(BaseModel):
    """원천 설명서의 사람 검토 공정(계약 판 7 §12.1·§12.3) — 기록마다 그대로 실음."""

    model_config = _STRICT
    level: Literal["none", "sampled", "full"]
    by: Literal["expert", "crowd", "unknown"]
    coverage: list[str]


class OriginParts(BaseModel):
    """구성요소별 생성 출처(§12.1). 없는 키 = 원천 origin_method."""

    model_config = _STRICT
    question: OriginMethod | None = None
    answer: OriginMethod | None = None
    summary: OriginMethod | None = None
    context: OriginMethod | None = None
    reference: OriginMethod | None = None


class SplitIndex(BaseModel):
    """반입 때 만든 파일 목록(`_intake/members.tsv`)의 split 열(§12.6). sha256 은 원천 항목에 고정."""

    model_config = _STRICT
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    key_column: str = Field(min_length=1)
    split_column: str = Field(min_length=1)
    subset_column: str | None = None
    split_map: dict[str, Literal["train", "val", "test", "none"]]


class MetaIndex(BaseModel):
    """KCI 메타데이터 원천 corpus.sqlite — {path, sha256, source}. kci_meta 어댑터에 필수(계약 판 8 §13.4)."""

    model_config = _STRICT
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: str = Field(min_length=1)


def sample_problem(v: Any) -> str | None:
    """sample 꼴(§12.4): {files: int ≥ 1} 또는 {fraction: 0 < p ≤ 1} 하나. 맞으면 None."""
    if not isinstance(v, dict) or len(v) != 1:
        return f"sample 은 {{files: N}} 또는 {{fraction: p}} 하나여야 한다 (값 {v!r})"
    (k, x), = v.items()
    if k == "files":
        if isinstance(x, bool) or not isinstance(x, int) or x < 1:
            return f"sample.files 는 1 이상 정수여야 한다 (값 {x!r})"
        return None
    if k == "fraction":
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not (0 < float(x) <= 1) or math.isnan(float(x)):
            return f"sample.fraction 은 0 < p ≤ 1 인 수여야 한다 (값 {x!r})"
        return None
    return f"sample 의 키는 files 또는 fraction — {k!r} 는 모른다"


class RegisterParams(BaseModel):
    model_config = _STRICT

    source: str = Field(
        pattern=r"^[a-z][a-z0-9_]*$",
        json_schema_extra={"doc": "sources.toml 의 원천 키. rights_ref 로 씀. 산출물 이름은 레시피 outputs 가 주며 원천 키의 _ 는 - 로 바꿔 씀(예 aihub_criminal → aihub-criminal-raw, 설계 §6.3 이름 문법)"},
    )
    adapter: Literal[ADAPTERS] = Field(json_schema_extra={"implemented": list(IMPLEMENTED_ADAPTERS)})  # type: ignore[valid-type]
    inputs: list[str] = Field(
        min_length=1, json_schema_extra={"doc": "corpus_dir 기준 상대 glob. 정렬해 읽음"},
    )
    attachments: Attachments | None = Field(
        default=None,
        json_schema_extra={"adapters": ["admrul"],
                           "doc": "corpus_dir 기준 상대경로. index = 첨부 색인(files.jsonl), base = 색인의 path 가 가리키는 기준 디렉터리, scan = unindexed 를 찾으려 훑는 디렉터리(base 아래)"},
    )
    join: Join | None = Field(
        default=None,
        json_schema_extra={"adapters": ["precedent"],
                           "doc": "보조 색인 조인: index(jsonl)의 key 와 원천의 source_key 가 같은 행에서 fields 를 metadata.src 로. 키는 양쪽을 10진 정수 문자열로 정규화해 비교(앞 0·공백 제거, 정수가 아니면 짝 없음). 짝 없으면 null + join_unmatched, 짝은 있으나 값이 빈 문자열이면 null + join_empty_values"},
    )
    id_fields: list[IdField] = Field(
        json_schema_extra={"doc": "metadata.src 에 반드시 있어야 할 원천 식별 필드(doc_kind 별). types.toml metadata.source_identity 가 검사. sources.toml 원천 항목의 id_fields"},
    )
    rights: Rights = Field(
        json_schema_extra={"doc": "sources.toml 원천 항목의 해석값. 캐시 키에 들어감(권리 변경 = 새 산출물)"},
    )
    amend_tags: Literal["metadata", "inline"] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["law", "admrul"],
                           "doc": "개정 꼬리표 <개정 …> 를 본문에서 빼 metadata.amend_tags 로(metadata) 또는 본문에 둠(inline). Q2-010"},
    )
    history_versions: Literal["include", "register_only"] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["admrul"],
                           "doc": "행정규칙 연혁 판(원천 필드 현행여부 = N). include = 문서를 내고 flag noncurrent_version, register_only = raw_files 에만 등록(exclude_reason noncurrent_version)하고 그 레코드의 문서(main·부칙·별표)를 내지 않음. admrul 에 필수. config sources.use.admrul_history_versions, D2-0058 ③"},
    )
    qa_extract: Literal["all", "police_only", "metadata_only"] | None = Field(
        default=None,
        json_schema_extra={"adapters": list(PRODUCES_QA), "implemented": ["all"],
                           "doc": "QA 기록으로 낼 범위. all = 그 원천의 QA 전부(D2-0061 ①). police_only·metadata_only 는 config qa.collect 의 대안값 자리(이 판 미구현). produces_qa 어댑터에 필수, 그 밖에는 값 없음. config qa.collect"},
    )
    origin_method: OriginMethod | None = Field(
        default=None,
        json_schema_extra={"doc": "모든 QA 기록의 metadata.origin_method 와 모든 문서의 metadata.origin_method(qa_context 문서는 origin_parts.context 가 앞섬)로 그대로. unknown = 원천 설명서 미확인(그 자체로 제외 아님), llm_permitted = LLM 생성이고 생성 모델 약관이 출력 사용을 허용함을 사람이 확인(계약 판 6, D2-0068 ①·D2-0071 ④), llm_prohibited = 생성 모델이 금지 계열로 밝혀짐, machine_noise = 기계적 변형(계약 판 7). produces_qa 어댑터에 필수, text 어댑터는 선택(값이 없으면 문서에 적지 않음 = human, 계약 판 7 §12.2). sources.toml origin_method, D2-0061 ⑦·D2-0079 ⑥"},
    )
    origin_model: str | None = Field(
        default=None, min_length=1,
        json_schema_extra={"doc": "생성 모델 이름 — 모든 QA 기록의 metadata.origin_model 과 문서의 metadata.origin_model 로 그대로. origin_method = llm_permitted 이면 필수(비지 않은 문자열), llm_prohibited 이면 선택(밝혀진 모델 이름), 그 밖에는 값 없음(계약 판 7 §12.8 ⑩). sources.toml origin_model, D2-0068 ①"},
    )
    review: Review | None = Field(
        default=None,
        json_schema_extra={"adapters": list(PRODUCES_QA),
                           "doc": "원천 설명서의 사람 검토 공정 {level: none|sampled|full, by: expert|crowd|unknown, coverage: [str]} — 모든 QA 기록의 review 로 그대로. 없으면 기록에 {level: none, by: unknown, coverage: []}. origin_method ∈ {llm_permitted, llm_assisted} 인 QA 원천은 필수(spine R5). sources.toml review, 계약 판 7 §12.1·§12.3"},
    )
    origin_parts: OriginParts | None = Field(
        default=None,
        json_schema_extra={"adapters": list(PRODUCES_QA),
                           "doc": "구성요소별 생성 출처 {question?, answer?, summary?, context?, reference?} — 없는 키는 origin_method. 기록의 metadata.origin_parts 채우기 규칙과 qa_context 문서의 metadata.origin_method 가 씀. sources.toml origin_parts, 계약 판 7 §12.1"},
    )
    third_party_excerpt: list[Literal["question", "answer", "summary", "context", "reference"]] = Field(
        default=[],
        json_schema_extra={"adapters": list(PRODUCES_QA),
                           "doc": "제3자 저작물 구절이 든 구성요소 이름 목록 — 기록의 metadata.third_party_excerpt(그 기록에 있는 구성요소만), context 가 있으면 qa_context 문서에 metadata.third_party_document = true. sources.toml third_party_excerpt, 계약 판 7 §12.1"},
    )
    register_only: bool = Field(
        default=False,
        json_schema_extra={"doc": "원천 파일을 모두 raw_files 에 등록만(exclude_reason register_only)하고 text·qa 는 빈 산출물. 레시피가 직접 주지 않음 — spine 이 enabled_by 값 register_only 일 때 넣음(spine R6, 계약 판 7 §12.8 ③)"},
    )
    register_only_subsets: list[str] = Field(
        default=[],
        json_schema_extra={"doc": "언제나 등록만 하는 하위 이름 목록(어댑터 표 ingest.md §4.6 의 파일 단위 하위) — qa.out_of_scope 값과 무관하게 그 하위 레코드는 exclude_reason register_only. out_of_scope_subsets 와 겹치지 않음. sources.toml register_only_subsets, 계약 판 7 §12.8 ③"},
    )
    split_index: SplitIndex | None = Field(
        default=None,
        json_schema_extra={"doc": "반입 파일 목록의 split 색인 {path, sha256, key_column, split_column, subset_column, split_map} — precheck 가 sha256 을 대조(다르면 split_index_changed), split_map 밖 값은 거부. 원천 split(raw origin.split·QA metadata.src_split)을 이 표로. sources.toml split_index, 계약 판 7 §12.6"},
    )
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={"one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p ≤ 1"}],
                           "doc": "표본 실행 — 원천 파일 중 일부만 읽음(NFC 상대경로 sha256 순 앞 N 개, fraction 이면 ceil(p × 전체) 개, 최소 1). null = 전체. CLI --sample files:<N>|fraction:<p>. 계약 판 7 §12.4"},
    )
    qa_id_fields: list[QaIdField] = Field(
        default=[],
        json_schema_extra={"adapters": list(PRODUCES_QA),
                           "doc": "metadata.subset 별로 QA 기록의 metadata.src 에 반드시 있어야 할 원천 식별 필드(subset = all 이면 모든 기록). types.toml qa.source_identity 가 검사. produces_qa 어댑터에 필수(비지 않음). sources.toml qa_id_fields"},
    )
    out_of_scope_subsets: list[str] = Field(
        default=[],
        json_schema_extra={"doc": "과제 범위 밖 하위 이름 목록(어댑터 표 ingest.md §4.6 의 닫힌 목록, 파일 단위로 판정되는 하위만) 또는 [\"all\"]. 기본 빈 목록. sources.toml out_of_scope_subsets, D2-0061 ①"},
    )
    out_of_scope_mode: Literal["register_only", "include"] | None = Field(
        default=None,
        json_schema_extra={"implemented": ["register_only"], "doc": "범위 밖 하위의 처리. register_only = raw_files 에만 등록(exclude_reason out_of_scope)하고 문서·QA 기록을 내지 않음, include = 내고 flag out_of_scope. out_of_scope_subsets 가 비지 않으면 필수, 비면 값 없음. config qa.out_of_scope"},
    )
    split_restore: Literal["none", "zip_crc_manifest"] = Field(
        default="none", json_schema_extra={"implemented": ["none"], "doc": "AI Hub split 복원(T-15) 자리"},
    )
    route_assignment: Literal["none", "by_canonical_format"] = Field(
        default="none",
        json_schema_extra={"implemented": ["none", "by_canonical_format"],
                           "doc": "pdf2md/hwp2md 경로 배정(§13.2). none 이면 triage.route = null, convert = null. police_pdf·kci_meta 는 값이 없으면 by_canonical_format 으로 해석(해석된 값이 resolved_config 에 보임). 다른 어댑터는 by_canonical_format 을 주면 param_not_applicable"},
    )
    relevance_meta: Literal["none", "rules_v3"] = Field(
        default="none",
        json_schema_extra={"implemented": ["none", "rules_v3"],
                           "doc": "메타데이터 관련성 1차 등급(§5.4 ①, §13.4 ⑤). none 이면 triage.relevance_tier_meta = null. kci_meta 는 값이 없으면 rules_v3 으로 해석. 다른 어댑터는 rules_v3 을 주면 param_not_applicable"},
    )
    meta_index: MetaIndex | None = Field(
        default=None,
        json_schema_extra={"adapters": ["kci_meta"],
                           "doc": "KCI corpus.sqlite 의 경로·sha256·원천 이름. kci_meta 어댑터에 필수. sources.toml meta_index, 계약 판 8 §13.4"},
    )
    academic_cpt_tiers: list[Literal["A", "B", "C", "X"]] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["kci_meta"],
                           "doc": "변환(convert=true) 하는 관련성 등급 목록. kci_meta 어댑터에 필수. config screening.academic.cpt_tiers, 계약 판 8 §13.4 ⑤"},
    )
    academic_c_tier_domains: list[str] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["kci_meta"],
                           "doc": "C 등급 중 변환할 주요 분야 목록(primary_domain 이 이 목록에 있는 C 등급만 변환). 비어도 됨. kci_meta 어댑터에 필수. config screening.academic.c_tier_include_domains, 계약 판 8 §13.4 ⑤"},
    )
    log_level: Literal["debug", "info", "warning"] = "info"
    num_workers: int = Field(default=0, ge=0, json_schema_extra={"doc": "0 = 자동. 결과에 영향 없음"})

    @model_validator(mode="before")
    @classmethod
    def _adapter_defaults(cls, data: Any) -> Any:
        """police_pdf·kci_meta 는 route_assignment 를 주지 않으면 by_canonical_format, kci_meta 는 relevance_meta 를 주지 않으면 rules_v3(§13.2)."""
        if not isinstance(data, dict):
            return data
        ad = data.get("adapter")
        if ad in ("police_pdf", "kci_meta") and "route_assignment" not in data:
            data = {**data, "route_assignment": "by_canonical_format"}
        if ad == "kci_meta" and "relevance_meta" not in data:
            data = {**data, "relevance_meta": "rules_v3"}
        return data

    @field_validator("sample")
    @classmethod
    def _sample_shape(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and (why := sample_problem(v)):
            raise ValueError(why)
        return v

    def join_dict(self) -> dict | None:
        return self.join.model_dump() if self.join is not None else None

    def hashed(self) -> dict:
        """params_hash 에 들어가는 정규화본 — CACHE_IGNORE 를 뺀다."""
        d = self.model_dump(mode="json")
        for k in CACHE_IGNORE:
            d.pop(k, None)
        return d
