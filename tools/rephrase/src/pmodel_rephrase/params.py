# SPDX-License-Identifier: Apache-2.0
"""rephrase 파라미터 — docs/tools/rephrase.md §4 표가 문안(명령 공용 모델 하나, 중첩까지 extra=forbid). 기본값은 이 모델에만."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ._vendor.pmodel_gen.params import (  # noqa: F401 — 옛 이름 다시 내보내기(시험·cli 호환)
    _RESERVED_REQUEST_FIELDS,
    _STRICT,
    ArtRef,
    GenModel,
    GenParamsBase,
    PairedSpec,
    Sampling,
)
from .diversity import DEFAULT_FLOOR, DEFAULT_JACCARD_MAX

STYLES = ("explanatory", "plain_language", "structured_summary", "question_led")
STYLES_IMPLEMENTED = ("explanatory", "plain_language", "structured_summary")
AUDIENCES = ("officer", "examinee", "citizen")
LAW_KINDS = ("name_expand", "frame", "quoted_explain")
LAW_KINDS_IMPLEMENTED = ("quoted_explain",)
FACT_CHECKS = (
    "numbers",
    "polarity",
    "modality",
    "proviso",
    "fluency",
    "conditions",
    "table_rows",
    "hedges",
    "legal_terms",
    "diversity",
    "truncation",
    "joined_words",
    "qualifiers",
)
#: 판 2.13(D2-0469 ⑤) — 합쳐진 검사의 옛 이름 → 합친 검사 이름. 옛 config 가 그대로 돌게 별칭으로 받음(합친 검사를 켬)
FACT_CHECK_ALIASES = {
    "proviso": "conditions",
    "truncation": "fluency",
    "joined_words": "fluency",
    "qualifiers": "hedges",
}
DIVERSITY_MODES = ("enforce", "record")
SPEECH_LEVELS = ("handa", "hamnida")
VARIANTS_IMPLEMENTED = (1,)
STRATA = ("law", "admrule", "precedent", "manual", "textbook", "kci")


class RephraseParams(GenParamsBase):
    arms: list[ArtRef] | None = Field(
        default=None,
        min_length=1,
        json_schema_extra={
            "doc": "compare 의 입력 — 모델 갈래마다 단위 장부 generation_units(many)"
        },
    )
    self_check_tool: bool | None = Field(
        default=None,
        json_schema_extra={
            "doc": "생성 에이전트에 결정적 검사기 도구 check_draft 를 줄지(Q2-162 — null 이면 거부)"
        },
    )
    c2_retry: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "판 2.9 — 2차 판정이 「판정 탈락」(해석 실패·인용 없음 제외)을 내고 그 단위가 아직 재시도를 안 썼으면, 판정이 어긋났다고 한 점검 항목·이유·근거 인용을 쉬운 말 피드백으로 한 번 다시 생성(단위당 생성 합쳐 2번 이하, 재시도 글은 C1 과 새 판정을 거침). false(기본)면 정체성·열쇠·장부가 옛 바이트 그대로"
        },
    )
    variants: int = Field(
        default=1,
        ge=1,
        json_schema_extra={
            "doc": "조각마다 변종 수(config rephrase.variants_per_chunk)",
            "implemented": list(VARIANTS_IMPLEMENTED),
        },
    )
    styles: list[Literal["explanatory", "plain_language", "structured_summary", "question_led"]] = (
        Field(
            default=["explanatory", "plain_language", "structured_summary"],
            min_length=1,
            json_schema_extra={
                "doc": "허용 문체(question_led 는 구현 안 됨 — D2-0268 ①)",
                "implemented": list(STYLES_IMPLEMENTED),
            },
        )
    )
    styles_by_stratum: (
        dict[
            str,
            list[Literal["explanatory", "plain_language", "structured_summary", "question_led"]],
        ]
        | None
    ) = Field(
        default=None,
        json_schema_extra={
            "doc": "원천 갈래별 허용 문체(판 2.4) — 갈래 → 문체 목록. 적힌 갈래는 `styles` 대신 이 목록으로만 배정(법령·행정규칙은 quoted_explain 고정이라 키로 못 씀). 없으면(null) 모든 갈래가 `styles`. 예: 매뉴얼·논문은 구조 요약을 빼고 explanatory·plain_language 만",
            "implemented": list(STYLES_IMPLEMENTED),
        },
    )
    audiences: list[Literal["officer", "examinee", "citizen"]] = Field(
        default=["officer", "examinee", "citizen"],
        min_length=1,
        json_schema_extra={"doc": "허용 독자(변종 배정 재료)"},
    )
    law_variant_kinds: list[Literal["name_expand", "frame", "quoted_explain"]] = Field(
        default=["quoted_explain"],
        min_length=1,
        json_schema_extra={
            "doc": "법령·행정규칙 변종 종류 — 이 판은 quoted_explain(모델)만",
            "implemented": list(LAW_KINDS_IMPLEMENTED),
        },
    )
    fact_checks: list[
        Literal[
            "numbers",
            "polarity",
            "modality",
            "proviso",
            "fluency",
            "conditions",
            "table_rows",
            "hedges",
            "legal_terms",
            "diversity",
            "truncation",
            "joined_words",
            "qualifiers",
        ]
    ] = Field(
        default=["numbers", "polarity", "modality", "proviso"],
        json_schema_extra={
            "doc": "켤 결정적 검사(config rephrase.fact_checks). 빠진 검사는 skip 으로 기록. fluency = 한국어 자연스러움(rp.fluency — 새 외국 문자·어체 혼용·기대 어체·반복 문장) · conditions = 조건·요건 구절 보존(rp.conditions — 필요한 때·~하기 위하여·~한 경우·~에 한하여·제외·인근·~없는 한의 갈래별 수, 판 2.5) · table_rows = 표 내용 줄 수 보존(rp.table_rows, 판 2.5) · hedges = 정도어·완곡 표현 보존(rp.hedges — 다소·아주·전혀·일부·대체로·「~것으로 알려진다/보인다」·「~경우가 많다」·「~할 수 있다」의 갈래별 수, 판 2.7) · legal_terms = 개정·시행 문언·법률 용어·정의어 보존(rp.legal_terms — …로 한다·시행한다·폐지한다·지급제시·손괴·「…」란 의 용어, 판 2.7). 판 2.10: hedges 에 「많은 경우에」·「급작스럽게·점차」·「아무런」 갈래가, legal_terms 에 서로 바꿔 쓰면 안 되는 낱말 갈래(위촉·임명·선임 / 발령·공포·시행 / 경찰청장·시·도경찰청장·청장 / 지체 없이·즉시)·풀이의 기간 단위 바꿈·인용 밖으로 나간 단서·사라진 개정 이력 표지와 항 번호(법령 인용 + 풀이)·따옴표 용어와 전문 용어 수가 더해졌다. 판 2.11: diversity = 다양성 하한(rp.diversity — 자유 글(「」 인용·표·제목·값 어절 제외)의 새 2-그램 몫이 문체별 diversity_floor 이상이고 원문과의 어절 5-그램 자카드가 jaccard_max 이하이며 원문과 글자가 같지 않을 것. 자유 글이 80자 미만이면 재지 못함 = skip). 끄면(기본) 다양성은 기록·measure 만 하고 탈락시키지 않음. 판 2.12(D2-0467): truncation = 끊긴 문장(rp.truncation — 원문에 없는 줄 끝 「…」·글 끝이 연결어미·조사로 끝남·그런 문단이 원문보다 많음) · joined_words = 원문에 없는 붙여 쓰기 비문(rp.joined_words — 「대한기대」·「하려면도」·「실시2한다」·「의 대한」) · qualifiers = 한정어·권장어 탈락(rp.qualifiers — 「가급적·되도록·원칙적으로」·「급핸들」·「대상이 된」·「오직·단지」·「최소한·적어도」 수, 「주·정차」→「주차」, 인용 풀이는 인용 뒤 풀이가 인용 속 한정어를 이어 말하는지, 「<단서 생략>」 표지를 내용으로 풀이함). 켜면 qualifiers 는 생성 프롬프트의 보존 목록에도 한정어 줄을 더함. **판 2.13(D2-0469 ⑤): 검사 5쌍을 합침 — proviso → conditions(갈래 「다만」)·truncation·joined_words → fluency·qualifiers → hedges(boundary_pairs 는 numbers 에 들어가며 따로 이름이 없음). 옛 이름은 별칭으로 받아 합친 검사를 켬(config 를 안 고쳐도 돎). 하위 규칙 정리: 기대 어체와 다름·새 사람 이름·한정어 W2~W7·개정 이력 표지/항 번호는 탈락 없이 기록만, 조건 인근·부근·구조 요약 소제목 낱말·끝맺지 못한 글은 지움**. 형식 찌꺼기(rp.format_artifacts — 글자 그대로의 \\n·<rewritten> 꼴)·덧붙은 제목·목록 기호(rp.structure_added — 구조 요약 문체는 건너뜀)·깨진 글자(rp.broken_chars)·구조 요약 문체의 문장·소제목·이력 표지 보존(rp.structured_keep — 구조 요약 문체만 판정)은 항상 켬"
        },
    )
    diversity_mode: Literal["enforce", "record"] = Field(
        default="enforce",
        json_schema_extra={
            "doc": "판 2.13(D2-0469 ①) — fact_checks 에 diversity 가 있을 때 다양성 하한의 쓰임. enforce(기본 = 옛 동작) = 완전 복사·새 2-그램 몫 하한 미달·자카드 초과 모두 C1 탈락 · record = 완전 복사만 탈락하고 하한 미달·자카드 초과는 탈락시키지 않고 기록만(단위 줄 `diversity`·`below_floor`·measure 유효 채택률 — 원문 반복 취급은 혼합이 정함). n-best 가 고르는 점수는 그대로. 기본값이면 정체성·열쇠가 옛 바이트 그대로"
        },
    )
    n_candidates: int = Field(
        default=1,
        ge=1,
        le=8,
        json_schema_extra={
            "doc": "판 2.11 n-best — 단위의 첫 생성 칸에서 독립 시드로 이만큼 후보를 만들어 C1 을 전부 돌리고, 모든 검사를 통과한 것 가운데 다양성(자유 글 새 2-그램 몫, 같으면 자카드가 낮은 것)이 가장 높은 하나만 2차 판정(C2)에 보냄. 1(기본)이면 옛 동작 = 정체성·열쇠·장부가 옛 바이트 그대로. 후보 묶음은 생성 한 바퀴로 셈(재시도 논리 그대로 — 단위당 생성 바퀴 2회 이하). 권장 3(비용 약 생성 토큰 3배)"
        },
    )
    diversity_floor: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_FLOOR),
        json_schema_extra={
            "doc": "판 2.11 다양성 하한(config rephrase.diversity_floor) — 문체 → 자유 글 새 2-그램 몫(자 B, 공백 제거 2-그램 다중집합 차) 하한. 기본 설명형·쉬운 말 0.10 · 구조 요약 0.08 · 인용 풀이(인용 밖 풀이 글) 0.15. 적히지 않은 문체는 기본값. fact_checks 에 diversity 가 있을 때 탈락 기준이고, 없으면 measure·장부의 「하한 통과」 기준(유효 채택률)으로만 씀"
        },
    )
    jaccard_max: float = Field(
        default=DEFAULT_JACCARD_MAX,
        gt=0,
        le=1,
        json_schema_extra={
            "doc": "판 2.11 — 자유 글의 어절 5-그램과 원문 어절 5-그램의 자카드 상한(config rephrase.jaccard_max). 이보다 크면 원문과 같은 구절이 너무 많아 반복으로 봄(기본 0.5)"
        },
    )
    speech_levels: dict[str, str] | None = Field(
        default=None,
        json_schema_extra={
            "doc": "독자별 어체(config rephrase.speech_levels) — 독자 → handa(한다체) | hamnida(합니다체). 있으면 프롬프트에 어체를 밝히고 rp.fluency 가 다수 어체를 대조. 없으면 어체 혼용만 봄"
        },
    )
    exclude_addenda: bool = Field(
        default=False,
        json_schema_extra={
            "doc": "법령·행정규칙 부칙 조각(조각 metadata.doc_kind 가 law_addenda·admrul_addenda — 개정령 시행일·적용례·경과조치)을 생성 전에 뺌(config rephrase.exclude_addenda — 사람 결정 D2-0498 ②, sftgen D2-0493 ② 와 같은 표지). 빠진 조각은 skipped(addenda). 기본 false = 옛 동작(지난 장부 재생이 그대로)"
        },
    )
    held_granularity: Literal["doc", "item"] = Field(
        default="doc",
        json_schema_extra={
            "doc": "보존 거름 단위(config rephrase.held_granularity — 사람 결정 D2-0498 ②) — doc = 보존 단위가 하나라도 있는 문서째 뺌(옛 동작) · item = 문서째 보존은 문서째, 조항 단위 보존은 그 조항에 걸치는 조각만 뺌(sftgen D2-0494 와 같은 대응 — heldmap)"
        },
    )

    @field_validator("styles_by_stratum")
    @classmethod
    def _styles_by_stratum_closed(
        cls, v: dict[str, list[str]] | None
    ) -> dict[str, list[str]] | None:
        """키는 비법령 갈래만(법령은 quoted_explain 고정), 값은 구현된 문체를 하나 이상 — 오타·빈 목록이 조용히 무시되지 않게."""
        for k, styles in (v or {}).items():
            if k not in STRATA or k in ("law", "admrule"):
                raise ValueError(
                    f"styles_by_stratum 의 {k!r} — 비법령 갈래만 {[x for x in STRATA if x not in ('law', 'admrule')]}"
                )
            if not any(x in STYLES_IMPLEMENTED for x in styles):
                raise ValueError(
                    f"styles_by_stratum[{k!r}] 에 구현된 문체가 없음 — {STYLES_IMPLEMENTED}"
                )
        return v

    @field_validator("diversity_floor")
    @classmethod
    def _diversity_floor_closed(cls, v: dict[str, float]) -> dict[str, float]:
        """키는 문체(구현된 셋 + 인용 풀이), 값은 0~1 — 오타가 조용히 기본 하한이 되지 않게."""
        ok = (*STYLES_IMPLEMENTED, "quoted_explain")
        for k, x in v.items():
            if k not in ok or not 0 <= x <= 1:
                raise ValueError(f"diversity_floor 의 {k!r}: {x!r} — 문체 {ok}, 값 0~1")
        return v

    @field_validator("speech_levels")
    @classmethod
    def _speech_levels_closed(cls, v: dict[str, str] | None) -> dict[str, str] | None:
        """독자 이름은 닫힌 목록, 값은 handa|hamnida — 오타가 조용히 어체 없음이 되지 않게."""
        for a, lv in (v or {}).items():
            if a not in AUDIENCES or lv not in SPEECH_LEVELS:
                raise ValueError(
                    f"speech_levels 의 {a!r}: {lv!r} — 독자 {AUDIENCES}, 값 {SPEECH_LEVELS}"
                )
        return v


def canonical_fact_checks(names: Sequence[str]) -> list[str]:
    """fact_checks 의 옛 이름(proviso·truncation·joined_words·qualifiers)을 합친 검사 이름으로 바꾸고 중복을 뺌(첫 등장 순서 유지)."""
    return list(dict.fromkeys(FACT_CHECK_ALIASES.get(n, n) for n in names))


PARAMS_MODEL = RephraseParams
MODELS: dict[str, type[BaseModel]] = {
    c: RephraseParams for c in ("generate", "compare", "audit_import", "rejudge", "judge_compare")
}
#: 파라미터 칸마다 **열쇠 쪽 표지**(엔진 설계 §E7.3 〔GE4〕) — `request`(요청 본문의 바이트를 짓거나 바꿈 → `unit_key`) · `check`(같은 요청을 다시 보낼지·몇 개 보낼지·어느 결과를 고를지·탈락시킬지만 바꿈 → `checker_version`) ·
#: `run`(요청도 결과도 안 바꿈 — run 정체에만). 분류 기준 한 줄(GE38): 요청 본문 바이트를 직접 지으면 요청 쪽, 재요청 여부만 바꾸면 검사 쪽. 공통 칸(model·sampling·seed·harness·…)의 표지는 엔진 `keys.COMMON_KEY_SIDE` 가 갖고,
#: 여기에는 다르게쓰기 고유 칸만 적는다. 표지가 없는 칸이 있으면 시험 `test_params_key_side_declared` 가 실패한다.
KEY_SIDE: dict[str, str] = {
    "purpose": "run",  # 묶음 pack.yaml 의 purpose 가 요청 정체에 듦
    "strata": "request",  # 원천 → 갈래(skill·프롬프트가 갈래로 갈림)
    "variants": "run",  # 단위(변종) 수 — 단위 목록만 바꿈
    "styles": "request",  # 배정(문체) 후보 — assign 플러그인이 읽음
    "styles_by_stratum": "request",
    "audiences": "request",
    "law_variant_kinds": "request",
    "fact_checks": "check",  # 켜는(탈락시키는) 검사 목록. 다만 맥락 플러그인(rp.preserve_list)이 읽어 요청 쪽에도 듦(reads_params)
    "diversity_mode": "check",
    "diversity_floor": "check",
    "jaccard_max": "check",
    "speech_levels": "request",  # 프롬프트 어체 줄
    "boundary_terms": "request",  # 보존 목록 글
    "min_chars": "run",  # 생성 전 제외(skipped) 기준 — 단위 목록만 바꿈
    "exclude_addenda": "run",  # 생성 전 제외(skipped(addenda)) — 단위 목록만 바꿈
    "held_granularity": "run",  # 생성 전 제외(skipped(held_out)) 범위 — 단위 목록만 바꿈
}

OUTDATED: dict[str, str] = {}
CACHE_IGNORE = (
    "log_level",
)  # num_workers 는 빼지 않는다 — 비결정(원격 생성) 도구는 num_workers 를 cache_ignore 할 수 없음(D2-0031, 계약 시험)
