"""`register` 파라미터의 정본 — pydantic v2(extra="forbid", frozen, 중첩까지 forbid). 값은 레시피가 준다.

tool.toml `[parameters]` 는 `pmodel_ingest.toolspec.parameters_table()` 이 이 모델의 model_json_schema() 에서
만든다. 기본값은 이 모델에만 둔다(설계 §6.6). 이 판에서 구현된 값은 `IMPLEMENTED` 가 정본이다.
"""
from __future__ import annotations

import math
import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema, field_validator, model_validator

#: tool.toml [adapters] 의 사본(implemented + reserved 순서). 개발 시험·toolspec --check 가 tool.toml 과 같은지 본다.
ADAPTERS = ("law", "precedent", "admrul", "p115", "mrc016", "aihub_criminal", "aihub_admin", "p019", "trustbench",
            "news_mrc", "police_pdf", "kci_meta", "replay", "oasst2", "hf_sft_pairs", "hf_sft_chat", "square",
            "nemotron_safety", "bench_items", "json_records", "register_files", "json_qa_records", "dialogue_records", "mrc_paragraphs")   # 판 14: + json_records(문서 모양 셋)·register_files. 예약 다섯(aihub_civil·p114·mrc151·rlhf·rag)은 이름을 버림(ingest.md §19.1)
IMPLEMENTED_ADAPTERS = ADAPTERS
#: 산출물 선택성(계약 판 5) — tool.toml [adapters].produces_text·produces_qa 의 사본. raw 는 언제나.
PRODUCES_TEXT = ("law", "precedent", "admrul", "aihub_criminal", "aihub_admin", "p115", "p019",
                 "mrc016", "replay", "news_mrc", "hf_sft_pairs", "bench_items", "json_records", "json_qa_records", "dialogue_records", "mrc_paragraphs")   # 판 14: json_records(문서 모양 — 묶음 B 가 QA 모양을 더할 때 produces_qa 도 정함)
PRODUCES_QA = ("aihub_criminal", "aihub_admin", "p115", "p019", "mrc016",
               "trustbench", "news_mrc", "oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety", "bench_items", "json_qa_records", "dialogue_records", "mrc_paragraphs")
#: 계약 판 9(§14.2 ③·§14.4) — 원천 ID 가 없는 QA 어댑터(qa_id_fields 는 빈 목록이어야 함)와 행 단위 표본(rows_per_file)을 받는 어댑터.
#: 어댑터 코드·시험은 원천 이름이 아니라 이 목록(어댑터 이름)과 열 집합·파일 이름 규칙·파라미터로만 가른다.
QA_ID_ABSENT = ("hf_sft_pairs", "hf_sft_chat", "square")
#: 계약 판 13(§18.3 ⑤) — 원천 ID 열이 하위(파일)마다 있거나 없는 어댑터: qa_id_fields 는 하위마다 그 열 하나(있을 때)·항목 없음(없을 때), 어기면 param_not_applicable.
#: 하위 이름은 파일에서 나오므로(§18.3 ④) 고정 목록(SUBSETS)이 아니라 location 이 찾은 문항 파일에서 구한다(checks.bench_subsets)
QA_ID_PER_SUBSET = ("bench_items",)
#: 판 16(ingest.md §19.2) — qa_id_fields 가 선택인 어댑터(원천 행마다 있거나 없음 — 민사·RAG 는 파일·위치로 식별): 필수 검사·금지 검사를 하지 않음
QA_ID_OPTIONAL = ("json_qa_records", "dialogue_records")
LOCKED_ADAPTERS = ("replay", "oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety", "json_records", "json_qa_records", "dialogue_records", "mrc_paragraphs")   # 끝 = 판 14(§19.4 잠금 — 사람 확인 대기 Q2-134 (마), 추천안). register_files(RLHF·114)는 잠금 밖(D2-0275 ⑧)
#: 계약 판 11(§16.2) — 표본이 아닌 실행에 full_run_approval 이 있어야 하는 어댑터(판 9 어댑터 여섯 — tool.toml [parameters].full_run_approval.adapters 의 사본)
ROWS_ADAPTERS = ("replay", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety", "bench_items", "json_records", "json_qa_records", "dialogue_records", "mrc_paragraphs")
#: 계약 판 10(§15.2)·판 11(§16.4) — languages_allowed 를 받는 어댑터(언어 칸이 어댑터 표에 있음 — hf_sft_chat 은 language_index 가 물려준 언어, 따로면 param_not_applicable;
#: tool.toml [parameters].languages_allowed.adapters 의 사본)
LANGUAGE_ADAPTERS = ("hf_sft_pairs", "oasst2", "hf_sft_chat")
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
    "mrc_paragraphs": (("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice"),
                       ("span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice")),
    # 판 16(ingest.md §19.2·§19.3) — json_qa_records 의 하위는 모양에서 정해져 이름이 많음. 파일 단위로 갈리는 하위(범위 밖·등록만 가능) = 유해질의 초안 txt 와 회의록의 요약·학습 갈래(레코드 안 갈래라 실제로는 기록을 안 냄)
    "json_qa_records": (("judgment_qa", "judgment_summary", "statute_qa", "statute_summary", "decision_qa", "decision_summary",
                         "interpretation_qa", "interpretation_summary", "qa", "classification", "summary", "summary1", "summary2", "summary3",
                         "spoken", "written", "unknown", "harmful", "harmful_draft", "context_summary", "context_learn"),
                        ("harmful_draft", "context_summary", "context_learn")),
    "dialogue_records": (("session_dialog", "flat_utterances"), ()),
    # 계약 판 9(ingest.md §14.3) — oasst2 는 하위 하나, hf_sft_pairs 는 열 집합 모양 다섯(파일 단위), hf_sft_chat 은 파일 이름 접두 여섯(파일 단위),
    # square 는 파일 이름 앞 토큰 둘(파일 단위), nemotron_safety 는 레코드 단위(응답 유무) — 파일 단위로 쓸 수 없음(등록만·범위 밖 하위 불가)
    "oasst2": (("conversation",), ("conversation",)),
    "hf_sft_pairs": (("instruction_context_response", "inputs_targets", "instruction_response", "query_responses",
                      "question_answer"),
                     ("instruction_context_response", "inputs_targets", "instruction_response", "query_responses",
                      "question_answer")),
    "hf_sft_chat": (("aya_dataset_Qwen3_32B_think", "smoltalk_everyday_convs_reasoning_Qwen3_32B_think",
                     "smoltalk_multilingual_8languages_lang_5_no_think", "smoltalk_systemchats_Qwen3_32B_think",
                     "table_gpt_Qwen3_32B_think", "tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think"),
                    ("aya_dataset_Qwen3_32B_think", "smoltalk_everyday_convs_reasoning_Qwen3_32B_think",
                     "smoltalk_multilingual_8languages_lang_5_no_think", "smoltalk_systemchats_Qwen3_32B_think",
                     "table_gpt_Qwen3_32B_think", "tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think")),
    "square": (("question", "response"), ("question", "response")),
    "nemotron_safety": (("prompt_only", "prompt_response"), ()),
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
#: 결과에 영향이 없어 캐시 키에서 빼는 것(tool.toml cache_ignore). rights 는 키에 들어간다(권리 변경 = 새 산출물). full_run_approval(판 11)은 실행 전 승인 표시일 뿐 산출물 정체와 무관.
CACHE_IGNORE = ("log_level", "num_workers", "full_run_approval")
#: 계약 판이 **더하기만**일 때(ingest.md §20.3) 새로 더한 파라미터 — 값이 기본값이면 params 해시에서 뺀다(옛 판 run 과 params 가 같게). 판 13 은 새 파라미터가 없어 비어 있음.
#: 더할 때: 이름을 여기 적고 같은 판에서 tool.toml [compat].compatible_from 의 증거(회귀 시험)를 갖춘다
ADDED_PARAMS_OMIT_IF_DEFAULT: tuple[str, ...] = ("augmentation_types_allowed", "record_exclusions", "reference_text", "empty_message", "title_case_scope", "drop_duplicate_records", "fetch", "record_filters")   # 판 19(ingest.md §25): 내려받기·원천 칸 거름 — 기본값(null·빈 목록)이면 해시에서 빠짐
#   판 14(§19.2): 기본값 null 이면 옛 run 과 params 가 같음
#: 오프라인 실행 env(spine pmodel_core.config.OFFLINE_ENV 와 같은 값 — 도구는 spine 을 import 하지 않으므로 사본).
#: ingest 는 네트워크를 쓰지 않지만 실행 중 이 값을 켜 하위 프로세스까지 오프라인으로 돈다(env.offline).
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "UV_OFFLINE": "1",
               "WANDB_MODE": "offline"}

Level = Literal["deny", "poc_only", "allow"]
_STRICT = ConfigDict(extra="forbid", frozen=True)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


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


class RecordExclusion(BaseModel):
    """선언한 기록 제외 한 줄(계약 판 15 §21.1) — id·pair 는 src_item_id(`<경로>:<파일 안 위치>`), reason 은 닫힌 목록 둘, decision 은 장부 번호 꼴."""

    model_config = _STRICT
    id: str = Field(min_length=1)
    reason: Literal["answer_conflict", "duplicate_item"]
    decision: str = Field(pattern=r"^D2-[0-9]{4}$")
    pair: str = Field(min_length=1)


def rel_path_problem(v: str) -> str | None:
    """corpus_dir·저장소 기준 상대 POSIX 경로인가 — 절대경로·'.'·'..' 조각·빈 조각·역빗금·NUL 이면 사유(판 19 §25)."""
    if not v or v.startswith("/") or "\\" in v or "\x00" in v:
        return f"상대 POSIX 경로가 아님: {v!r}"
    if any(part in ("", ".", "..") for part in v.split("/")):
        return f"경로 조각에 빈 것·'.'·'..' 이 있음: {v!r}"
    return None


def _rel(v: str) -> str:
    if (why := rel_path_problem(v)) is not None:
        raise ValueError(why)
    return v


class FetchFile(BaseModel):
    """내려받을 파일 하나(판 19 §25) — 저장소 안 경로·크기·내용 고정값. 고정값은 정확히 하나: sha256(LFS 파일 — 허브가 알리는 내용 sha256) 또는 git_oid(LFS 가 아닌 파일 — git blob sha1)."""

    model_config = _STRICT
    path: str = Field(min_length=1)
    size: int = Field(ge=0)
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    git_oid: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @field_validator("path")
    @classmethod
    def _path_ok(cls, v: str) -> str:
        return _rel(v)

    @model_validator(mode="after")
    def _one_pin(self) -> FetchFile:
        if (self.sha256 is None) == (self.git_oid is None):
            raise ValueError(f"files[{self.path}] 는 sha256·git_oid 중 정확히 하나를 적는다(LFS 파일은 sha256, 아니면 git_oid)")
        return self


class FetchExtra(BaseModel):
    """저장소 밖 동봉 파일 하나(판 19 §25 — 라이선스 원문 사본 등) — https 주소·자리(dest 아래 _intake/)·크기·sha256 고정."""

    model_config = _STRICT
    url: str = Field(pattern=r"^https://[^\s]+$")
    path: str = Field(min_length=1, pattern=r"^_intake/[^/\\\x00]+$")
    size: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


#: 중첩 모델 목록의 JSON 스키마를 「객체 목록」으로 적음 — spine·도구의 [parameters] 생성기가 칸 형을 array[object] 로 읽게(검증은 모델 그대로)
_OBJ_LIST = WithJsonSchema({"type": "array", "items": {"type": "object"}})


class Fetch(BaseModel):
    """내려받기 명세(판 19 §25) — 허브 데이터셋 저장소의 고정 판(40자 커밋)에서 files 만 받아 corpus_dir/<dest>/<path> 에 둠(이미 있고 고정값이 맞으면 받지 않음)."""

    model_config = _STRICT
    hub: Literal["huggingface_dataset"]
    repo: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    dest: str = Field(min_length=1)
    files: Annotated[list[FetchFile], _OBJ_LIST] = Field(min_length=1)
    extras: Annotated[list[FetchExtra], _OBJ_LIST]   # 동봉 파일(라이선스 원문 사본 등) — 없으면 빈 목록을 적음

    @field_validator("dest")
    @classmethod
    def _dest_ok(cls, v: str) -> str:
        return _rel(v)

    @model_validator(mode="after")
    def _unique(self) -> Fetch:
        paths = [f.path for f in self.files] + [x.path for x in self.extras]
        dup = sorted({x for x in paths if paths.count(x) > 1})
        if dup:
            raise ValueError(f"fetch 의 파일 자리가 겹친다: {dup[:3]}")
        if any(f.path == "_intake" or f.path.startswith("_intake/") for f in self.files):
            raise ValueError("fetch.files 는 _intake/ 아래를 쓰지 않는다(그 자리는 extras·내려받기 기록 몫)")
        if any(x.path.startswith(FETCH_RECORD_PREFIX) for x in self.extras):
            raise ValueError(f"fetch.extras 는 {FETCH_RECORD_PREFIX}* 를 쓰지 않는다(내려받기 기록 자리)")
        return self


#: 내려받기 기록 파일 이름 앞머리(dest 기준 — 뒤는 명세 sha256 앞 12자, pmodel_ingest.fetch.record_name, 판 19 §25)
FETCH_RECORD_PREFIX = "_intake/fetch_"


class RecordFilter(BaseModel):
    """원천 칸 값으로 기록을 빼는 규칙 한 줄(판 19 §25) — subset 의 레코드 중 원천 열 field 의 값(글, NFC)이 values 안이면 QA 기록·지문 문서를 내지 않음(장부 declared)."""

    model_config = _STRICT
    subset: str = Field(min_length=1)
    field: str = Field(min_length=1)
    values: list[str] = Field(min_length=1)
    reason: Literal["out_of_scope_origin"]
    decision: str = Field(pattern=r"^D2-[0-9]{4}$")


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


class LanguageIndex(BaseModel):
    """언어 물려받기 색인(계약 판 11 §16.4) — 다른 원천 파일(parquet)의 key_column 글(NFC)마다 language_column 값 집합. sha256 은 원천 항목에 고정.
    paths 와 sha256 은 같은 길이·같은 순서(파일마다 하나)."""

    model_config = _STRICT
    paths: list[str] = Field(min_length=1)
    sha256: list[str] = Field(min_length=1)
    key_column: str = Field(min_length=1)
    language_column: str = Field(min_length=1)
    subsets: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _shape(self) -> LanguageIndex:
        if len(self.paths) != len(self.sha256):
            raise ValueError(f"language_index.paths {len(self.paths)}개와 sha256 {len(self.sha256)}개의 수가 달라 파일마다 짝이 안 맞는다")
        bad = [h for h in self.sha256 if not _HEX64.match(h)]
        if bad:
            raise ValueError(f"language_index.sha256 은 소문자 16진 64자여야 한다 (틀린 값 {bad[:2]!r})")
        return self


def sample_problem(v: Any) -> str | None:
    """sample 꼴(§12.4·§14.4) — {files: N}·{fraction: p}·{rows_per_file: M}·{files: N, rows_per_file: M}·{fraction: p, rows_per_file: M}.
    {files}·{fraction} 은 둘 중 하나만, rows_per_file 은 선택(int ≥ 1). 맞으면 None."""
    if not isinstance(v, dict) or not v:
        return f"sample 은 {{files: N}}·{{fraction: p}}·{{rows_per_file: M}} 꼴(files·fraction 은 하나만, rows_per_file 은 함께 가능)이어야 한다 (값 {v!r})"
    for k in v:
        if k not in ("files", "fraction", "rows_per_file"):
            return f"sample 의 키는 files·fraction·rows_per_file — {k!r} 는 모른다"
    if "files" in v and "fraction" in v:
        return f"sample 은 files 와 fraction 을 함께 줄 수 없다 (값 {v!r})"
    x = v.get("files")
    if "files" in v and (isinstance(x, bool) or not isinstance(x, int) or x < 1):
        return f"sample.files 는 1 이상 정수여야 한다 (값 {x!r})"
    x = v.get("fraction")
    if "fraction" in v and (isinstance(x, bool) or not isinstance(x, (int, float)) or not (0 < float(x) <= 1)
                            or math.isnan(float(x))):
        return f"sample.fraction 은 0 < p ≤ 1 인 수여야 한다 (값 {x!r})"
    x = v.get("rows_per_file")
    if "rows_per_file" in v and (isinstance(x, bool) or not isinstance(x, int) or x < 1):
        return f"sample.rows_per_file 은 1 이상 정수여야 한다 (값 {x!r})"
    return None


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
    languages_allowed: list[str] | None = Field(
        default=None, min_length=1,
        json_schema_extra={"adapters": list(LANGUAGE_ADAPTERS),
                           "doc": "원천 언어 칸의 허용 값 목록(원천 표기 그대로). 목록 밖 언어의 레코드는 기록을 내지 않고 등록만(장부 records_excluded.register_only_language). null = 거르지 않음. 언어 칸은 어댑터 표가 정함(hf_sft_pairs 모양 inputs_targets = language_code, oasst2 = 경로의 모든 발화 lang, hf_sft_chat = language_index 가 물려준 언어 — 그 하위만). config sources.languages_allowed.<원천>, 계약 판 10 §15.2·판 11 §16.4"},
    )
    language_index: LanguageIndex | None = Field(
        default=None,
        json_schema_extra={"adapters": ["hf_sft_chat"],
                           "doc": "언어 물려받기 색인 {paths, sha256, key_column, language_column, subsets} — corpus_dir 기준 다른 원천 파일(parquet)의 key_column 글(NFC)마다 language_column 값 집합. subsets 의 레코드는 첫 사용자 발화(NFC)가 색인 글과 글자 그대로 같고 그 언어 값 전부가 languages_allowed 안일 때만 기록, 그 밖(일치 없음 포함)은 등록만. precheck 가 sha256 을 대조(다르면 language_index_changed). sources.toml language_index, 계약 판 11 §16.4"},
    )
    language_script_subsets: list[str] = Field(
        default=[],
        json_schema_extra={"adapters": ["hf_sft_chat"],
                           "doc": "글자 종류로 언어를 가르는 하위 이름 목록(선호 모양 하위만 — 언어 칸이 없는 하위). 그 하위의 레코드는 프롬프트(NFC)의 글자(일반 범주 L*) 중 languages_allowed 에서 유도한 글자(kor·ko → 한글, eng·en → 라틴)가 0.5 이상일 때만 기록, 그 밖(글자 없음 포함)은 등록만(장부 register_only_language). languages_allowed 와 함께만. sources.toml language_script_subsets, 계약 판 12 §17.5"},
    )
    augmentation_types_allowed: list[Literal["None", "typeA", "typeB"]] | None = Field(
        default=None, min_length=1,
        json_schema_extra={"adapters": ["json_records"],
                           "doc": "파일 단위 증강 유형(dataset_info.augmentation_type)의 허용 값 — 목록 밖 유형의 info_list_contents 파일은 문서를 내지 않고 raw_files 에만 등록(exclude_reason register_only). "
                                  "null = 거르지 않음. 값은 원천 표기(None·typeA·typeB) — 오타는 거부(조용히 원천 전체가 빠지지 않게). config replay.augmentation_types_allowed, 계약 판 14 §19.2"},
    )
    record_exclusions: list[RecordExclusion] = Field(
        default=[],
        json_schema_extra={"adapters": ["bench_items"],
                           "doc": "선언한 기록 제외 [{id, reason, decision, pair}] — 목록의 기록은 QA 기록도 지문 문서도 내지 않음(장부 records_excluded.declared, measure ingest.records_declared_excluded). "
                                  "id·pair = 기록 src_item_id(<경로>:<파일 안 위치 1부터>), reason = answer_conflict(같은 문항 정답 다름 — 두 기록 모두 목록에) | duplicate_item(같은 문항 같은 정답 — 늦은 쪽만, pair = 남는 쪽), "
                                  "decision = 장부 번호 D2-NNNN. precheck 가 원천과 대조(record_exclusion_unmatched). 기본 빈 목록 = params 해시에서 빠짐. sources.toml 원천 행 record_exclusions, 계약 판 15 §21.1"},
    )
    record_filters: list[RecordFilter] = Field(
        default=[],
        json_schema_extra={"adapters": ["bench_items"],
                           "doc": "원천 칸 거름 [{subset, field, values, reason, decision}] — 그 하위 레코드 중 원천 열 field 의 값(글, NFC 비교)이 values 안이면 QA 기록·지문 문서를 내지 않음"
                                  "(장부 records_excluded.declared, measure ingest.records_declared_excluded 의 by_reason.out_of_scope_origin). reason = out_of_scope_origin(원천 출처가 쓰임 범위 밖), "
                                  "decision = 장부 번호 D2-NNNN. precheck 가 하위·열·값이 지금 원천에 있는지 대조(record_exclusion_unmatched). 기본 빈 목록 = params 해시에서 빠짐. "
                                  "config sources.record_filters.<원천>, 계약 판 19 §25"},
    )
    fetch: Fetch | None = Field(
        default=None,
        json_schema_extra={"adapters": ["bench_items"],
                           "doc": "내려받기 명세 {hub, repo, revision, dest, files[{path, size, sha256|git_oid}], extras[{url, path, size, sha256}]} — 실행 첫머리에 허브 데이터셋 저장소의 고정 판에서 "
                                  "files 를 corpus_dir/<dest>/<path> 로, extras(라이선스 원문 사본 등)를 corpus_dir/<dest>/<path> 로 받음. 이미 있고 크기·고정값이 맞으면 받지 않음(네트워크 0 — 한 번만), "
                                  "어긋나면 덮어쓰지 않고 실패(fetch_mismatch). 받을 것이 남았는데 오프라인이면 fetch_offline. location(inputs)이 찾는 파일은 모두 files 안이어야 함. "
                                  "rights.download = allow 필요. config sources.fetch.<원천>, 계약 판 19 §25"},
    )
    reference_text: Literal["include", "exclude_until_rights_confirmed"] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["dialogue_records"],
                           "doc": "발화의 참조문(reference_text)을 기록의 refs[].text 로 싣는가 — include = 싣고 exclude_until_rights_confirmed·null = 싣지 않음(제외한 발화 수는 render_stats 에 셈). config qa.knowledge_dialog_reference_text, 계약 판 16 §19.3"},
    )
    empty_message: Literal["error", "drop"] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["dialogue_records"],
                           "doc": "기술 멀티세션(session_dialog)의 빈 발화 처리 — error·null = 지금 동작(발화 하나가 비면 그 세션 전체가 형식 오류), drop = 빈 발화만 건너뜀"
                                  "(그 메시지를 싣지 않고 pos 는 실린 메시지로 0 부터 다시, 원천 차례는 turn 에 그대로, 기록에 표식 empty_message_dropped — 표시만; 발화가 하나도 안 남으면 형식 오류). "
                                  "켜는 것은 사람 결정이라 기본값은 지금 동작이며 params 해시에서 빠짐. 계약 판 17 ingest.md §22.4 ①"},
    )
    drop_duplicate_records: bool | None = Field(
        default=None,
        json_schema_extra={"adapters": ["mrc_paragraphs"],
                           "doc": "내용이 같은 data[] 레코드의 둘째 이후를 내지 않고 장부 records_excluded.duplicate_record 로 셈(첫 출현이 남음 — 파일 순서 → 레코드 순서). "
                                  "null·false = 지금 동작(중복 레코드의 문항도 기록으로 나가 id 에 :2…). 켜는 것은 사람 결정이라 기본값은 지금 동작이며 params 해시에서 빠짐. 계약 판 17 ingest.md §22.4 ②"},
    )
    title_case_scope: Literal["all", "court_only"] | None = Field(
        default=None,
        json_schema_extra={"adapters": ["json_records"],
                           "doc": "위키문헌 판결 제목 문서(사건번호 꼴 제목)를 거르는 범위 — all·null = 지금 동작(전부 거름), court_only = 헌법재판소 결정(사건부호 「헌」)은 거르지 않고 문서로 냄"
                                  "(거름의 까닭은 판례 원천과의 중복인데 판례 원천은 법원 판결뿐). 켜는 것은 사람 결정이라 기본값은 지금 동작이며 params 해시에서 빠짐. 계약 판 17 ingest.md §22.4 ③"},
    )
    full_run_approval: str | None = Field(
        default=None, pattern=r"^D2-[0-9]{4}@[0-9a-f]{12}$",
        json_schema_extra={"adapters": list(LOCKED_ADAPTERS),
                           "doc": "전체 실행 승인 = 결정 번호@승인한 표본의 raw 산출물 id 앞 12자(사람이 적음). 판 9 어댑터 여섯에서 표본 실행이 아닌데 null 이거나 그 표본이 지금 실행과 다르면 precheck 거부(full_run_not_approved). 산출물 정체 밖(cache_ignore). config sources.full_run_approval.<원천>, 계약 판 11 §16.2"},
    )
    split_index: SplitIndex | None = Field(
        default=None,
        json_schema_extra={"doc": "반입 파일 목록의 split 색인 {path, sha256, key_column, split_column, subset_column, split_map} — precheck 가 sha256 을 대조(다르면 split_index_changed), split_map 밖 값은 거부. 원천 split(raw origin.split·QA metadata.src_split)을 이 표로. sources.toml split_index, 계약 판 7 §12.6"},
    )
    sample: dict[str, Any] | None = Field(
        default=None,
        json_schema_extra={"one_of": [{"files": "int ≥ 1"}, {"fraction": "float, 0 < p ≤ 1"}, {"rows_per_file": "int ≥ 1"},
                                      {"files": "int ≥ 1", "rows_per_file": "int ≥ 1"},
                                      {"fraction": "float, 0 < p ≤ 1", "rows_per_file": "int ≥ 1"}],
                           "doc": "표본 실행 — 원천 파일 중 일부만 읽음(NFC 상대경로 sha256 순 앞 N 개, fraction 이면 ceil(p × 전체) 개, 최소 1). rows_per_file 이 있으면 고른 파일마다 원천 순서 앞 M 레코드만(parquet 행 그룹 순서·jsonl 줄·JSON 배열 원소 — replay·hf_sft_pairs·hf_sft_chat·square·nemotron_safety·bench_items 만). null = 전체. CLI --sample files:<N>|fraction:<p>[,rows:<M>]|rows:<M>. 계약 판 7 §12.4·판 9 §14.4"},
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

    @field_validator("record_exclusions")
    @classmethod
    def _exclusions_shape(cls, v: list[RecordExclusion]) -> list[RecordExclusion]:
        ids = [x.id for x in v]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise ValueError(f"record_exclusions 의 id 가 겹친다: {dup[:3]}")
        same = [x.id for x in v if x.id == x.pair]
        if same:
            raise ValueError(f"record_exclusions 의 id 와 pair 가 같다: {same[:3]}")
        return v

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
        for k in ADDED_PARAMS_OMIT_IF_DEFAULT:
            if k in d and d[k] == type(self).model_fields[k].get_default(call_default_factory=True):
                d.pop(k)
        return d
