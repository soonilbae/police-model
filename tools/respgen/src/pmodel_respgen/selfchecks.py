# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, C901, PLR0911, PLR0912, PLR0915 — 모듈 한 글자 별칭, Loaded 를 L 로, 검사 이름마다 갈래가 많은 한 함수(검사 목록을 한눈에)
"""판 3 명령의 시작 전 검사(selfrw §22.5 · selfgen §21.7)와 종료 검사(types selfrw_jsonl·selfrw_report·general_selfgen_jsonl·selfgen_report).

종료 검사는 **입력 기록을 다시 읽어** 산출을 대조한다(제 산출이 맞다고 믿지 않음): 사용자 턴·meta·답 줄은 입력과 바이트로 대조하고,
장부(measures counts)는 산출 기록·보고 줄을 다시 세어 대조한다. 하류 요구(split.*·record.lineage)는 기록 id·사용자 턴·meta 불변 +
입력 산출물의 계보(보존 ID 목록·차단 목록·문서 산출물)로 보인다 — 응답 글이 바뀐 몫의 13 어절 겹침은 받는 쪽 mix sft-overlay 가 다시 셈(§22.6).
"""

from __future__ import annotations

import copy
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import checks as C
from . import consts as K
from . import inputs as I
from . import qathink as QT
from . import rewrite as R
from . import selfrules as SR
from . import selfrun as RUN
from . import served as SV
from . import served_auth as SA
from . import typechecks as T
from ._vendor import manifest as M
from .params import COMMAND_FIELDS, MODELS, OUTDATED, ArtRef

ROLES = ("selfrw", "srw_report", "selfgen", "sg_report")
SRW_META_KEYS = (
    "applied",
    "model",
    "rule_ref",
    "prompt_ref",
    "facts_ref",
    "kind",
    "gen",
    "original_sha256",
    "engine",
)
SG_META_KEYS = (
    "model",
    "rule_ref",
    "turns_ref",
    "take_ref",
    "gen",
    "original_sha256",
    "truncated_turns",
    "engine",
)
SRW_RECORD_CHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles", "messages.no_think",
    "selfrw.ledger_balanced", "selfrw.ids_preserved", "selfrw.user_turn_unchanged", "selfrw.meta_unchanged",
    "selfrw.answer_line_kept", "selfrw.generator_single", "selfrw.student_single",
    "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit", "record.lineage",
    "respgen.no_absolute_paths",
)  # fmt: skip
SG_RECORD_CHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles", "task.enums", "general.no_think_tag", "general.safety_label", "general.lineage",
    "selfgen.ledger_balanced", "selfgen.ids_preserved", "selfgen.meta_unchanged", "selfgen.prompt_head", "selfgen.generator_single",
    "split.no_registered_units", "split.no_registered_docs", "split.no_registered_records", "split.no_blocklist_hit", "record.lineage",
    "respgen.no_absolute_paths",
)  # fmt: skip
REPORT_CHECKS = ("report.shape", "report.ledger_matches_records", "respgen.no_absolute_paths")
SRW_REPORT_KEYS = ("counts", "len_tokens", "hit_max_share", "facts", "citation_new_rate", "engine")
#: 모드 rejection 보고(판 4 보강 §26.5) — rewrite 꼴 + mode · rejection
SRJ_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "rejection")
SRJ_MEASURE_KEYS = ("targets", "accepted", "accept_share", "kept_original", "by_form", "by_source")
#: 판 4 보강 2(§28.5) — 교사 모드 보고 칸 teacher · k > 1 의 rejection.accepted_at
TEACHER_REPORT_KEYS = ("mode", "name", "student")
#: 모드 rejection_rewrite 보고(판 4 보강 3 §32.5) — rewrite 꼴 + mode · fill · rationale(measure 와 같은 꼴)
SRJR_REPORT_KEYS = (*SRW_REPORT_KEYS, "mode", "fill", "rationale")
SRJR_FILL_KEYS = ("routes", "pass1", "pass2", "by_form", "by_source", "len_tokens")
SRJR_RSN_KEYS = ("answer_line", "free")
#: 판 4 보강 4(§34.5 — srt-1) 생각 켬 갈래 보고에만 더하는 칸 · think 칸 꼴(measure respgen.selfrw.think 와 같음) · 기록 meta.selfrw.think 칸
THINK_REPORT_KEYS = ("teacher_thinking", "think", "leak_list_passthrough")
THINK_MEASURE_KEYS = ("form", "rule", "targets", "closed", "unclosed", "multi_channel", "thought_empty", "special_left", "too_long_response",
                      "thought_tokens", "response_tokens", "thought_hangul_share", "by_pass", "by_route")  # fmt: skip
THINK_META_KEYS = ("form", "rule_ref", "thought_tokens", "response_tokens", "thought_empty")
#: §34.13 ⑥ — srt-2 measure think 의 진단 하위 칸 diag 꼴 · 보고 outcomes 의 원 응답 유지 줄에 더하는 칸
SRT2_DIAG_KEYS = (
    "thought_v3_hits",
    "thought_lang_low",
    "thought_special",
    "thoughts",
    "a_rationale_tokens",
    "by_reason_stage",
)
SRT2_OUTCOME_KEYS = ("cand", "hit")
SG_REPORT_KEYS = ("source", "counts", "truncated_turns", "len_tokens", "hit_max_share", "engine")
#: types.toml [types.general_sft_jsonl.enums] 사본(상속 — task.enums)
GENERAL_ENUMS = {
    "family": ("general", "safety"),
    "form": ("open", "summary"),
    "context_mode": ("none", "embedded"),
}
TEXT_TYPES = frozenset({"text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl"})


# ═════════════════════════════ 시작 전 검사 ═════════════════════════════


def validate(command: str, raw: dict[str, Any]) -> tuple[Any | None, list[F.Finding]]:
    """params.outdated · params.command_fit(다른 명령 전용 파라미터) · params.schema."""
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    mine = COMMAND_FIELDS[command]
    others = sorted(
        k for k in set(raw) - mine if any(k in v for c, v in COMMAND_FIELDS.items() if c != command)
    )
    if others:
        f.append(F.Finding("params.command_fit", "param_invalid",
                           f"{command} 은 다른 명령 전용 파라미터 {others} 를 받지 않습니다(레시피 단계의 params_from_config 에서 뺍니다)"))  # fmt: skip
        raw = {k: v for k, v in raw.items() if k not in others}
    try:
        p = MODELS[command].model_validate(raw)
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            *f,
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            ),
        ]
    if (
        command == "selfrw" and p.rejection and raw.get("facts_keep_min") is not None
    ):  # 판 4 보강 §26.4
        f.append(F.Finding("params.schema", "param_invalid",
                           "mode = rejection 은 facts_keep_min 을 받지 않습니다 — 레시피 run 에서 그 줄을 뺍니다"))  # fmt: skip
    if command == "selfrw" and p.fill and p.k > 1:  # 판 4 보강 3 §32.2 · §32.4
        f.append(F.Finding("params.schema", "param_invalid",
                           f"rejection_rewrite 는 표집 1회만입니다 — k > 1 은 이 판 밖(받은 samples = {p.k}). 레시피 run 에서 samples 를 빼거나 1 로 둡니다"))  # fmt: skip
    if (
        command == "selfrw" and p.teacher_thinking is None and p.think_max_new is not None
    ):  # 판 4 보강 4 §34.2
        f.append(F.Finding("params.schema", "param_invalid",
                           "think_max_new 는 교사 생각 켬(teacher_thinking)일 때만 받습니다 — 레시피 run 에서 그 줄을 뺍니다"))  # fmt: skip
    if (
        command == "selfrw" and p.teacher_thinking is None and p.think_rule is not None
    ):  # §34.13 ⑧ — 판정 판 2 는 생각 켬 갈래에만
        f.append(F.Finding("params.schema", "param_invalid",
                           "think_rule(생각 켬 판정 판 srt-2)은 교사 생각 켬(teacher_thinking)일 때만 받습니다 — 레시피 run 에서 그 줄을 뺍니다(§34.13 ⑧)"))  # fmt: skip
    f.extend(ctx_findings(command, p))
    return p, f


def ctx_findings(command: str, p: Any) -> list[F.Finding]:
    """RG-ctx(D2-0960) — 엔진 문맥 상한 engine_max_model_len 의 짝 검사(params.schema · param_invalid). null 이면 빈 목록(지금 경로 그대로).
    selfrw = seq_len + max_new 이상(둘 중 하나가 아직 없으면 params.values_present 가 먼저 거부 — 여기서는 셈하지 않음) ·
    selfgen = 출력 상한 SG_MAX_NEW_V1 + 1 이상(selfgen 은 학습 렌더 상한 seq_len 을 받지 않음 — 프롬프트 자리가 한 토큰도 없으면 모든 문항이 prompt_too_long) ·
    끝점 교사(engine openai_http)는 서빙 쪽 문맥(끝점 표 max_len)을 쓰므로 받지 않음."""
    n = getattr(p, "engine_max_model_len", None)
    if n is None:
        return []
    if getattr(p, "engine", None) == "openai_http":
        return [F.Finding("params.schema", "param_invalid",
                          "engine_max_model_len 은 지역 vLLM 엔진의 문맥 상한입니다 — 끝점 교사(engine = openai_http)는 서빙 쪽 값(끝점 표 max_len)을 쓰므로 레시피 run 에서 그 줄을 뺍니다")]  # fmt: skip
    if command == "selfgen":
        need, why = K.SG_MAX_NEW_V1 + 1, f"출력 상한 {K.SG_MAX_NEW_V1} + 프롬프트 1"
    elif getattr(
        p, "think", False
    ):  # 판 4 보강 4 §34.2 ①′ — 생각 켬 갈래는 think_max_new + 1(selfgen ② 꼴)
        if not isinstance(p.think_max_new, int):
            return []
        need, why = (
            p.think_max_new + 1,
            f"생각 켬 출력 상한 think_max_new {p.think_max_new} + 프롬프트 1",
        )
    else:
        if not (isinstance(p.seq_len, int) and isinstance(p.max_new, int)):
            return []
        need, why = (
            p.seq_len + p.max_new,
            f"학습 렌더 상한 seq_len {p.seq_len} + 출력 상한 max_new {p.max_new}",
        )
    if n < need:
        return [F.Finding("params.schema", "param_invalid",
                          f"engine_max_model_len {n} 이 {why} = {need} 보다 작습니다 — 이 문맥으로는 프롬프트와 출력을 함께 담지 못합니다"
                          f"(레시피 run 이 읽는 config 값 — 31B 교사는 sft.selfrw.teacher_max_model_len — 을 {need} 이상으로 고칩니다)")]  # fmt: skip
    return []


def _missing(v: Any) -> bool:
    return v is None or v == "pending"


def srw_values(p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    if (
        not p.served and not p.rewriter
    ):  # 끝점 교사는 rewriter 를 받지 않음(params.teacher_mode — 파라미터 model 이 이름·항목을 실음)
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "rewriter(재작성 모델 이름 — config base_model.instruct_pairs 의 주 모델 칸 · 교사 모드는 sft.selfrw.teacher_local)가 비어 있어 생성 모델을 정할 수 없습니다"))  # fmt: skip
    if not p.served and p.rewriter_entry is None:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "rewriter_entry(생성 모델의 등록부 항목 — config base_model.models.<rewriter>)가 비어 있어 받은 체크포인트와 대조할 수 없습니다"))  # fmt: skip
    if (
        p.teacher_thinking is not None and p.think_max_new is None
    ):  # 판 4 보강 4 §34.2 — 생각 켬이면 출력 상한 필수
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "think_max_new(생각 켬 출력 상한 — config sft.selfrw.teacher_think_max_new)가 비어 있어 생각 켬 생성의 max_tokens 를 정할 수 없습니다"))  # fmt: skip
    for k, where in (("max_new", "sft.selfrw.max_new"), ("facts_keep_min", "sft.selfrw.facts_keep_min"),
                     ("on_fail", "sft.selfrw.on_fail"), ("seq_len", "sft.training.seq_len")):  # fmt: skip
        if (
            k == "facts_keep_min" and p.rejection
        ):  # 판 4 보강 §26.4 — rejection 은 max_new·on_fail·seq_len 만
            continue
        if _missing(getattr(p, k)):
            f.append(
                F.Finding(
                    "params.values_present",
                    "param_value_missing",
                    f"config {where} 가 정해지지 않았습니다 — 사람 결정 Q2-247",
                )
            )
    return f


def teacher_findings(p: Any) -> list[F.Finding]:
    """판 4 보강 2(§28.4) — inputs.generator_one · params.teacher_mode(입출력 없이 파라미터만). 학생 없는 rewrite·rejection run 은
    생성 모델 입력이 있으면 빈 목록(지금 경로 그대로)."""
    f: list[F.Finding] = []
    has_input = isinstance(p.model, ArtRef)
    if not has_input and not p.served:
        f.append(F.Finding("inputs.generator_one", "input_invalid",
                           "생성 모델이 없습니다 — consumes 의 model(체크포인트 반입본) 또는 끝점 교사의 each_model(등록부 이름 — 파라미터 model) 가운데 정확히 하나를 줍니다"))  # fmt: skip
    if p.served and not p.teacher:
        f.append(F.Finding("inputs.generator_one", "input_invalid",
                           "끝점 교사(파라미터 model 이 등록부 항목)는 학생 입력 student 가 있어야 합니다 — consumes 에 student(학생 체크포인트 반입본)를 더합니다"))  # fmt: skip
    if (
        p.teacher and not p.pass1_rejection
    ):  # 판 4 보강 3 §32.4 — rejection_rewrite 도 교사 모드를 받음
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "교사 모드(student 입력)는 mode = rejection · rejection_rewrite 일 때만입니다 — 교사 재작성만 하는 모드는 이 판 밖(§28.2 · §32.4)"))  # fmt: skip
    if has_input and p.engine == "openai_http":
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "engine = openai_http 는 끝점 교사(파라미터 model = 등록부 항목)에만 — 체크포인트 입력 model 은 vllm(또는 fake)으로 돌립니다"))  # fmt: skip
    if p.served and p.engine != "openai_http":
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           f"끝점 교사는 engine = openai_http(config eval.generation.engine_served)여야 합니다 — 받은 값 {p.engine!r}"))  # fmt: skip
    if p.served and (p.rewriter is not None or p.rewriter_entry is not None):
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "끝점 교사는 rewriter·rewriter_entry 를 받지 않습니다(파라미터 model 이 이름·등록부 항목을 실음) — 레시피 run 에서 그 줄을 뺍니다"))  # fmt: skip
    k = p.k
    if k > 1 and p.sample_temperature is None:
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           f"samples = {k}(> 1)이면 sample_temperature(config sft.selfrw.teacher_temperature)가 있어야 합니다"))  # fmt: skip
    if k <= 1 and p.sample_temperature is not None:
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "sample_temperature 는 samples > 1 일 때만 받습니다(탐욕 1회는 온도 0) — 레시피 run 에서 그 줄을 뺍니다"))  # fmt: skip
    if (
        k > 1 and not p.rejection and not p.fill
    ):  # rejection_rewrite 의 k > 1 은 params.schema 가 먼저 거부(같은 일을 두 번 적지 않음)
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "samples > 1(규칙 srj-2)은 mode = rejection 일 때만입니다"))  # fmt: skip
    f += think_findings(p)
    if p.served:
        m = p.model
        th = m.thinking
        if m.kind != "instruct" or th is None or m.chat_template_kwargs is None:
            f.append(F.Finding("params.teacher_mode", "model_declaration_missing",
                               f"끝점 교사 {m.name} 의 등록부 항목에 kind = instruct · thinking · chat_template_kwargs 가 다 있어야 합니다"
                               f"(받은 kind {m.kind!r} · thinking {'있음' if th else '없음'} · chat_template_kwargs {'있음' if m.chat_template_kwargs is not None else '없음'})"))  # fmt: skip
        elif not (
            th.off_method == "template_kwarg"
            and th.off_value
            and (m.chat_template_kwargs or {}).get(th.off_value) is False
        ):
            f.append(F.Finding("params.teacher_mode", "thinking_cannot_be_disabled",
                               f"끝점 교사 {m.name} 의 생각을 끌 수 없습니다 — 등록부 thinking.off_method = template_kwarg 이고 "
                               f"chat_template_kwargs[{th.off_value!r}] = false 여야 합니다(받은 off_method {th.off_method!r})"))  # fmt: skip
        bad = sorted(set(m.request_fields or {}) & SV.RESERVED_REQUEST_FIELDS)
        if bad:
            f.append(F.Finding("params.teacher_mode", "param_invalid",
                               f"끝점 교사 {m.name} 의 request_fields 가 예약된 칸 {bad} 을 덮습니다"))  # fmt: skip
    return f


def think_findings(p: Any) -> list[F.Finding]:
    """판 4 보강 4(§34.2 — srt-1) 받는 조건(params.teacher_mode · param_invalid — 새 오류 이름 없음): channel 거부 · 교사 모드(학생 있음) ·
    지역 교사(engine vllm·fake — 끝점 교사 + 생각 켬은 서빙 쪽 생각 분리기에 기대게 되어 이 판 밖) · mode rejection·rejection_rewrite · 표집 1회.
    교사 체크포인트 선언(틀 인자로 켜는 법)은 입력을 읽은 뒤 teacher_local_findings 가 봄. teacher_thinking 이 없으면 빈 목록(지금 경로 그대로)."""
    tt = getattr(p, "teacher_thinking", None)
    if tt is None:
        return []
    if tt == "channel":
        return [F.Finding("params.teacher_mode", "param_invalid",
                          "teacher_thinking = channel(생각 칸 그대로 학습(Q2-258 (나)))은 사람 결정과 sft 렌더 계약(생각 칸을 학습 렌더에 싣는 법) 뒤입니다 — "
                          "respgen.md §34.6. 지금은 visible 만 받습니다")]  # fmt: skip
    f: list[F.Finding] = []
    if not p.teacher:
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           "교사 생각 켬(teacher_thinking)은 교사 모드(학생 입력 student)에서만 받습니다 — §34.2"))  # fmt: skip
    if p.served or p.engine not in ("vllm", "fake"):
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           f"교사 생각 켬은 지역 교사(engine = vllm · fake)에서만 받습니다 — 끝점 교사는 서빙 쪽 생각 분리기에 기대게 되어 이 판 밖(받은 engine {p.engine!r} · §34.2)"))  # fmt: skip
    # mode ∈ {rejection, rejection_rewrite} — 교사 모드 자체가 그 두 모드만 받으므로(teacher_findings) 같은 일을 두 번 적지 않음
    if p.k > 1:
        f.append(F.Finding("params.teacher_mode", "param_invalid",
                           f"교사 생각 켬은 탐욕 1회만입니다 — samples > 1 과 함께 쓰는 것은 이 판 밖(받은 samples = {p.k} · §34.3 ②)"))  # fmt: skip
    return f


def served_output_findings(p: Any) -> list[F.Finding]:
    """model.output_use_allowed(끝점 교사 — §28.4): 등록부 항목의 계열·라이선스·repo 가 출력 학습 금지 목록에 걸리는가(decl_findings 와 같은 셈)."""
    m = p.model
    hay = {x for x in ((m.family or "").lower(), (m.repo or "").lower()) if x}
    lic = (m.license or "").lower()
    bad = sorted(
        {
            w
            for w in (x.lower() for x in p.prohibited_models)
            if w and (any(w in h for h in hay) or w in lic)
        }
    )
    if bad:
        return [F.Finding("model.output_use_allowed", "model_output_not_allowed",
                          f"끝점 교사 {m.name} 의 계열·라이선스가 출력 학습 금지 목록 {bad} 에 걸립니다(D2-0068 ②)")]  # fmt: skip
    return []


def teacher_local_findings(L: RUN.SelfLoaded) -> list[F.Finding]:
    """지역 교사(§28.4 (가)) — model.matches_entry(교사 체크포인트 source repo·revision = rewriter_entry — 짝 검사 model.is_pair 대신) + 선언·판·권리."""
    p, ck = L.p, L.ckpt
    repo, rev = I.ckpt_repo_revision(ck)
    e = p.rewriter_entry
    f: list[F.Finding] = []
    if e is not None and not (bool(repo) and e.repo == repo and e.revision == rev):
        f.append(F.Finding("model.matches_entry", "rewriter_not_pair",
                           f"받은 교사 체크포인트(repo {repo}, revision {rev})가 교사 {p.rewriter} 의 등록부 항목(repo {e.repo}, revision {e.revision})과 다릅니다"))  # fmt: skip
    if e is not None:
        f += C.decl_findings(
            ck, e, [p.rewriter] if p.rewriter else [], p.prohibited_models, what="교사"
        )
    if getattr(p, "think", False):  # 판 4 보강 4 §34.2 — 켜는 법 = 선언의 끄는 틀 인자를 참으로
        th = (ck.get("declaration") or {}).get("thinking") or {}
        if th.get("off_method") != "template_kwarg" or not th.get("off_value"):
            f.append(F.Finding("params.teacher_mode", "param_invalid",
                               f"교사 체크포인트 선언 thinking = {dict(th)!r} — 교사 생각 켬(srt-1)은 틀 인자로 켜는 선언(off_method = template_kwarg · off_value)이 필요합니다(§34.2)"))  # fmt: skip
    return f


def student_findings(L: RUN.SelfLoaded) -> list[F.Finding]:
    """student.declared(§28.4) — 학생 체크포인트 chat_template = from_tokenizer · 토크나이저 폴더에 틀(chat_template.jinja 또는 tokenizer_config.json chat_template)."""
    assert L.student is not None
    decl = L.student_ckpt.get("declaration") or {}
    f: list[F.Finding] = []
    if decl.get("chat_template") != "from_tokenizer":
        f.append(F.Finding("student.declared", "model_declaration_missing",
                           f"학생 체크포인트 선언 chat_template = {decl.get('chat_template')!r} — from_tokenizer(학습 렌더 틀)여야 합니다"))  # fmt: skip
    tok = L.student.dir / "tokenizer"
    has = (tok / "chat_template.jinja").is_file() and (
        tok / "chat_template.jinja"
    ).stat().st_size > 0
    if not has and (tok / "tokenizer_config.json").is_file():
        try:
            has = bool(F.read_json(tok / "tokenizer_config.json").get("chat_template"))
        except (OSError, ValueError):
            has = False
    if not has:
        f.append(F.Finding("student.declared", "model_declaration_missing",
                           "학생 체크포인트 토크나이저 폴더에 채팅 틀이 없습니다(tokenizer/chat_template.jinja · tokenizer_config.json chat_template) — seq_over 를 학생 틀로 셀 수 없습니다"))  # fmt: skip
    return f


def endpoint_findings(p: Any) -> list[F.Finding]:
    """endpoint.*(§28.4 (나) — eval §44.5 와 같은 다섯): 끝점 표·인증 변수·이 기계 주소·/models 대조."""
    if not p.served:
        return []
    return [F.Finding(item, err, msg) for item, err, msg in SA.precheck("selfrw")]  # gcp 끝점 표는 받지 않음(§35.34 ③)


def sg_values(p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not p.generator:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "generator(생성 모델 이름 — config base_model.deploy_start, null 이면 짝 표의 주 모델 칸)가 비어 있어 생성 모델을 정할 수 없습니다"))  # fmt: skip
    if _missing(p.take):
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "config sft.selfrw.replay_take.<원천> 이 정해지지 않아 생성 수 K 를 정할 수 없습니다"))  # fmt: skip
    return f


def _common_inputs(L: RUN.SelfLoaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    cids = (
        [L.records.content_id]
        + ([L.model.content_id] if L.model else [])
        + ([L.student.content_id] if L.student else [])
        + ([L.verifier.content_id] if L.verifier else [])
        + [e.content_id for e in L.evidence]
    )
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(L.records, "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    return f


def srw_lookup_need(rows: Iterable[Mapping[str, Any]]) -> dict[str, set[str]]:
    need: dict[str, set[str]] = {}
    for r in rows:
        if (
            SR.split_kind(r) == "answer_line"
            and R.spec_of(r) is not None
            and R.evidence_kind(r) == "lookup"
        ):
            doc, uk = R.lookup_key(r)
            need.setdefault(doc, set()).add(uk)
    return need


def srw_precheck(p: Any, out: Path) -> list[F.Finding]:
    f = srw_values(p)
    if p.rejection and p.evidence is not None:  # 판 4 보강 §26.4
        f.append(F.Finding("inputs.types", "input_invalid",
                           "거부 표집은 근거를 모델에 주지 않습니다 — evidence 를 빼세요"))  # fmt: skip
    f += teacher_findings(p)  # 판 4 보강 2 §28.4
    f += endpoint_findings(p)
    if p.served:
        f += served_output_findings(p)
    L, lf = RUN.load("selfrw", p, out)
    f += lf
    if L is None:
        return f
    rows = RUN.srw_selected(L)
    done = sum(1 for _k, r in I.iter_records(L.records) if "selfrw" in (r.get("meta") or {}))
    if done:
        f.append(F.Finding("inputs.mixed_not_selfrw", "input_invalid",
                           f"입력 {L.records.name} 은 이미 자기 재작성된 혼합입니다(meta.selfrw 가 있는 기록 {done}건) — 자기 재작성을 두 번 겹치지 않습니다"))  # fmt: skip
    f += _common_inputs(L, out)
    if p.teacher and L.model is not None:  # 지역 교사 — 짝 검사 대신 model.matches_entry(§28.4)
        f += teacher_local_findings(L)
    elif L.model is not None and p.rewriter_entry is not None:
        f += C.model_findings(L)  # type: ignore[arg-type] — 같은 칸(p.rewriter·rewriter_entry·prohibited_models·ckpt)
    if L.student is not None:
        f += student_findings(L)
    used = {
        s["verifier"]
        for r in rows
        if SR.split_kind(r) == "answer_line" and (s := R.spec_of(r)) is not None
    }
    f += C.verifier_findings(L, used)  # type: ignore[arg-type]
    need = (
        {} if p.rejection else srw_lookup_need(rows)
    )  # 판 4 보강 §26.4 — rejection 은 evidence.covers 를 돌지 않음
    if need:
        n_units = sum(len(v) for v in need.values())
        if not L.evidence:
            f.append(F.Finding("evidence.covers", "input_invalid",
                               f"지문 없는 조문 과제 {n_units} 조의 근거(정제 문서 조 글)가 필요한데 evidence 입력이 없습니다"))  # fmt: skip
        else:
            got = I.article_texts(L, need)  # type: ignore[arg-type]
            miss = sorted((d, u) for d, us in need.items() for u in us if (d, u) not in got)
            if miss:
                f.append(F.Finding("evidence.covers", "input_invalid",
                                   f"근거 조 글을 evidence 에서 찾지 못한 조 {len(miss)}/{n_units}(앞 5: {miss[:5]})"))  # fmt: skip
    f += C.env_findings(L, out)  # type: ignore[arg-type]
    return f


def sg_precheck(p: Any, out: Path) -> list[F.Finding]:
    f = sg_values(p)
    L, lf = RUN.load("selfgen", p, out)
    f += lf
    if L is None:
        return f
    sources: Counter[str] = Counter()
    safety = no_head = 0
    for _k, r in I.iter_records(L.records):
        meta = r.get("meta") or {}
        sources[str(meta.get("source"))] += 1
        if (meta.get("task") or {}).get("family") != "general":
            safety += 1
        if SR.prompt_head(r) is None:
            no_head += 1
    if safety:
        f.append(F.Finding("inputs.selfgen_source", "input_invalid",
                           f"안전 기록 {safety} 건 — 안전 몫 자기 생성은 사람 결정(Q2-239) 전입니다. 레시피에서 이 원천의 selfgen 단계를 뺍니다"))  # fmt: skip
    if no_head:
        f.append(F.Finding("inputs.selfgen_source", "input_invalid",
                           f"첫 사용자 턴 뒤에 응답이 없는 기록 {no_head} 건 — general_sft_jsonl 의 messages.roles 를 어김(생산자 확인)"))  # fmt: skip
    if len(sources) != 1:
        f.append(F.Finding("inputs.single_source", "input_invalid",
                           f"records 의 기록이 한 원천이 아닙니다(meta.source {dict(sources)}) — 원천 하나에 run 하나(§21.4)"))  # fmt: skip
    f += _common_inputs(L, out)
    want = p.deploy_start or p.pair
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    e = p.generator_entry
    if p.generator and (
        p.generator != want or not (bool(repo) and e.repo == repo and e.revision == rev)
    ):
        f.append(F.Finding("model.is_c_start", "rewriter_not_pair",
                           f"생성 모델 {p.generator}(받은 체크포인트 repo {repo}, revision {rev} · 항목 repo {e.repo}, revision {e.revision})이 "
                           f"C 갈래 출발 모델 {want}(deploy_start {p.deploy_start!r} · 짝 {p.pair!r})이 아닙니다"))  # fmt: skip
    f += C.decl_findings(
        L.ckpt, e, [p.generator] if p.generator else [], p.prohibited_models, what="생성"
    )
    f += C.env_findings(L, out)  # type: ignore[arg-type]
    return f


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(command, raw)
    if p is None:
        return f
    f += srw_precheck(p, out) if command == "selfrw" else sg_precheck(p, out)
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════════ 종료 검사 공용 ═════════════════════════════


def _canon(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _meta_wo(meta: Mapping[str, Any], key: str, *, drop_span: bool) -> dict[str, Any]:
    m = copy.deepcopy(dict(meta))
    m.pop(key, None)
    if drop_span and isinstance(m.get("task"), dict) and "evidence_span" in m["task"]:
        m["task"]["evidence_span"] = None
    return m


def _read_out(rep: T.Rep, d: Path) -> list[dict[str, Any]]:
    shards = F.shard_paths(d / "records")
    want = [f"shard_{i:06d}.jsonl.zst" for i in range(len(shards))]
    if [p.name for p in shards] != want:
        rep.add(
            "layout.records_shards",
            f"샤드 이름이 0 부터 이어지지 않음: {[p.name for p in shards][:5]}",
        )
    others = [
        rel
        for rel, _p in M.content_files(d)
        if not rel.startswith("records/shard_") and rel != M.RESOLVED_CONFIG_NAME
    ]
    if others:
        rep.add("layout.records_shards", f"records 샤드 밖 내용 파일: {others[:5]}")
    outs: list[dict[str, Any]] = []
    for p in shards:
        try:
            for ln, line in F.read_lines(p):
                try:
                    outs.append(json.loads(line))
                except ValueError as e:
                    rep.add("jsonl.parse_utf8", f"{p.name}:{ln}: {e}")
        except UnicodeDecodeError as e:
            rep.add("jsonl.parse_utf8", f"{p.name}: {e}")
    return outs


def _basic(rep: T.Rep, outs: list[dict[str, Any]]) -> None:
    """record.required_fields(꼴) · record.id_unique · record.order_by_id · text.nfc · messages.roles."""
    seen: set[str] = set()
    prev = None
    for r in outs:
        rid = r.get("id")
        if not (
            isinstance(rid, str)
            and rid
            and isinstance(r.get("task_name"), str)
            and isinstance(r.get("meta"), dict)
        ):
            rep.add("record.required_fields", f"{rid!r}: id·task_name·meta 꼴이 아님")
        if rid in seen:
            rep.add("record.id_unique", f"{rid}: id 중복")
        seen.add(rid)
        if prev is not None and isinstance(rid, str) and rid <= prev:
            rep.add("record.order_by_id", f"{rid} 가 앞 기록 {prev} 보다 작거나 같음")
        prev = rid if isinstance(rid, str) else prev
        for s in T._strings(r):
            if unicodedata.normalize("NFC", s) != s:
                rep.add("text.nfc", f"{rid}: NFC 가 아닌 글")
                break
        msgs = r.get("messages") or []
        roles = [m.get("role") for m in msgs if isinstance(m, dict)]
        body = [x for x in roles if x != "system"]
        ok = (
            len(roles) == len(msgs) and bool(roles) and roles[-1] == "assistant"
            and all(x in ("system", "user", "assistant") for x in roles) and "system" not in roles[1:]
            and bool(body) and body[0] == "user" and all(a != b for a, b in zip(body, body[1:], strict=False))
            and all(isinstance(m.get("content"), str) and m["content"].strip() for m in msgs)
        )  # fmt: skip
        if not ok:
            rep.add(
                "messages.roles",
                f"{rid}: 턴 꼴이 user·assistant 번갈아·마지막 assistant·내용 있음이 아님({roles})",
            )


def _ancestor_types(out: Path, m: Mapping[str, Any], depth: int = 3) -> set[str]:
    """입력 산출물의 조상 타입(깊이 depth 까지) — 보존 ID 목록·차단 목록·문서 산출물이 계보에 있는지."""
    seen: set[str] = set()
    types: set[str] = set()
    frontier = [m]
    for _ in range(depth):
        nxt = []
        for mm in frontier:
            for _r, dd in F.parent_dirs(out, mm):
                if dd is None or str(dd) in seen:
                    continue
                seen.add(str(dd))
                pm = M.read_manifest(dd) or {}
                types.add(str(pm.get("type")))
                nxt.append(pm)
        frontier = nxt
    return types


def _lineage(rep: T.Rep, out: Path, inp: F.Input, want_type: str, *, need_text: bool) -> None:
    """하류 요구 다섯 — 입력이 그 타입의 완성본이고 계보에 보존 ID 목록·차단 목록(·문서 산출물)이 있음."""
    bad = M.verify_dir(inp.dir)
    names = (
        "split.no_registered_units",
        "split.no_registered_docs",
        "split.no_registered_records",
        "split.no_blocklist_hit",
        "record.lineage",
    )
    for n in names:
        if bad:
            rep.add(n, f"입력 기록 산출물이 manifest 와 다름: {bad[:2]}")
        if inp.manifest.get("type") != want_type:
            rep.add(n, f"입력 타입 {inp.manifest.get('type')!r} ≠ {want_type}")
    types = _ancestor_types(out, inp.manifest)
    if "id_registry" not in types:
        for n in names[:3]:
            rep.add(n, "입력 기록 산출물의 계보에 id_registry 가 없음(찾지 못함)")
    if "blocklist" not in types:
        rep.add("split.no_blocklist_hit", "입력 기록 산출물의 계보에 blocklist 가 없음(찾지 못함)")
    if need_text and not types & TEXT_TYPES:
        rep.add("record.lineage", "입력 기록 산출물의 계보에 문서 산출물(text_jsonl 계열)이 없음")


def _params(d: Path) -> dict[str, Any]:
    return T._body(d)["params"]


# ═════════════════════════════ selfrw 종료 검사 ═════════════════════════════


def _srw_input(d: Path, out: Path) -> tuple[F.Input, list[dict[str, Any]], dict[str, Any]]:
    params = _params(d)
    inp = F.load_input(
        out, "mixed", params["mixed"], expect_type="mixed_training_jsonl", consumer_is_sample=True
    )
    ids = I.selected_ids(
        inp,
        params.get("limit"),
        int(params.get("seed") or 0),
        M.is_sample_artifact(inp.manifest, inp.dir),
    )
    rows = [r for _k, r in I.iter_records(inp) if ids is None or r["id"] in ids]
    return inp, rows, params


def srw_records_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(SRW_RECORD_CHECKS)
    try:
        pp0 = _params(d)
    except (OSError, KeyError, M.ManifestError):
        pp0 = {}
    mode = pp0.get("mode")
    f = F.common_postcheck(d, _srw_measures(pp0, d))
    outs = _read_out(rep, d)
    _basic(rep, outs)
    try:
        inp, rows, params = _srw_input(d, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("selfrw.ids_preserved", f"입력 기록을 다시 읽지 못함: {e}")
        return f + rep.findings()
    on_fail = params.get("on_fail")
    mode = params.get("mode")
    f += _leak_passthrough_findings(d, inp.dir)
    reasons = K.srw_reasons(mode)  # 모드별 사유 집합(§26.5)
    always_kept = K.SRJ_ALWAYS_KEPT if mode == "rejection" else ()
    k = int(params.get("samples") or 1)
    fill = (
        mode == "rejection_rewrite"
    )  # 판 4 보강 3 §32.5 — 경로 짝 · first_reason · fill.routes 대사
    rule_ref = (
        (K.SRJ2_RULE_ID if k > 1 else K.SRJ_RULE_ID)
        if mode == "rejection"
        else K.SRJR_RULE_ID
        if fill
        else K.SRW_RULE_ID
    )
    pmodel = params.get("model") or {}
    model_cid = pmodel.get("content_id")
    served_name = (
        pmodel.get("name") if "content_id" not in pmodel else None
    )  # 끝점 교사 — 파라미터 model = 등록부 항목(§28.5)
    student_cid = (params.get("student") or {}).get("content_id")
    think = params.get("teacher_thinking") == "visible"  # 판 4 보강 4 §34.5
    srt_rule = str(
        params.get("think_rule") or QT.SRT_RULE_ID
    )  # §34.13 ⑧ — rule_ref ∈ {srt-1, srt-2} = run 의 think_rule
    meta_keys = (
        *SRW_META_KEYS,
        *(("student",) if student_cid else ()),
        *(("route",) if fill else ()),
        *(("think",) if think else ()),
    )
    routes_seen: Counter[str] = Counter()
    models_seen: set[str] = set()
    students_seen: set[Any] = set()
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    counts = meas.get("respgen.selfrw.counts") or {}
    by_id = {r.get("id"): r for r in outs if isinstance(r.get("id"), str)}
    n_applied = n_kept = n_missing = 0
    kept_reasons: Counter[str] = Counter()
    cids: set[Any] = set()
    in_ids: set[str] = set()
    for r0 in rows:
        rid = r0["id"]
        in_ids.add(rid)
        r = by_id.get(rid)
        if r is None:
            n_missing += 1
            if on_fail != "drop":
                rep.add(
                    "selfrw.ids_preserved",
                    f"{rid}: 입력 기록이 산출에 없음(on_fail = {on_fail} 이면 입력 id 전부를 냄)",
                )
            continue
        meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
        sr = meta.get("selfrw")
        msgs, msgs0 = r.get("messages") or [], r0.get("messages") or []
        if not msgs or not msgs0 or _canon(msgs[0]) != _canon(msgs0[0]):
            rep.add("selfrw.user_turn_unchanged", f"{rid}: 사용자 턴이 입력과 바이트로 다름")
        if r.get("task_name") != r0.get("task_name"):
            rep.add("selfrw.meta_unchanged", f"{rid}: task_name 이 입력과 다름")
        if not isinstance(sr, dict):
            rep.add("record.required_fields", f"{rid}: meta.selfrw 가 없음")
            continue
        for m in msgs:
            if (
                isinstance(m, dict)
                and isinstance(m.get("content"), str)
                and (
                    "<think>" in m["content"]
                    or "</think>" in m["content"]
                    or (think and QT.has_special(m["content"]))
                )
            ):  # 판 4 보강 4 §34.5 — 생각 켬 갈래는 SRT_SPECIAL_V1 글자도(messages.no_think 갈래)
                rep.add(
                    "messages.no_think",
                    f"{rid}: 생각 구간 표지(또는 생각 켬 특수 토큰 글자)가 남음",
                )
                break
        if sr.get("applied") is True:
            n_applied += 1
            if sorted(sr) != sorted(meta_keys) or sr.get("kind") not in K.SRW_KINDS:
                rep.add(
                    "record.required_fields", f"{rid}: meta.selfrw 칸이 계약과 다름({sorted(sr)})"
                )
            gen = sr.get("gen") if isinstance(sr.get("gen"), dict) else {}
            if (k > 1) != ("sample_index" in gen) or (k > 1 and (gen.get("samples") != k or not isinstance(gen.get("sample_index"), int)
                                                                  or not 0 <= gen["sample_index"] < k)):  # fmt: skip
                rep.add(
                    "record.required_fields",
                    f"{rid}: meta.selfrw.gen 의 samples·sample_index 가 표집 수 {k} 와 맞지 않음(k = 1 이면 칸 없음)",
                )
            if think:  # 판 4 보강 4 §34.3 ⑦ · §34.5 — meta.selfrw.think 꼴 · 새 응답 길이 상한 · gen.max_new_think
                th = sr.get("think") if isinstance(sr.get("think"), dict) else {}
                if (sorted(th) != sorted(THINK_META_KEYS) or th.get("form") != "visible" or th.get("rule_ref") != srt_rule
                        or not isinstance(th.get("thought_tokens"), int) or not isinstance(th.get("response_tokens"), int)
                        or not isinstance(th.get("thought_empty"), bool)):  # fmt: skip
                    rep.add("record.required_fields",
                            f"{rid}: meta.selfrw.think 가 {{form: visible, rule_ref: {srt_rule}, thought_tokens, response_tokens, thought_empty}} 꼴이 아님: {th!r}")  # fmt: skip
                elif th["response_tokens"] > QT.SRT_RESPONSE_MAX_V1:
                    rep.add("record.required_fields",
                            f"{rid}: 새 응답 학생 토큰 {th['response_tokens']} > SRT_RESPONSE_MAX_V1 {QT.SRT_RESPONSE_MAX_V1}")  # fmt: skip
                if gen.get("max_new_think") != params.get("think_max_new"):
                    rep.add("record.required_fields",
                            f"{rid}: meta.selfrw.gen.max_new_think {gen.get('max_new_think')!r} ≠ 파라미터 think_max_new {params.get('think_max_new')!r}")  # fmt: skip
            if student_cid:
                students_seen.add(
                    ((sr.get("student") or {}) if isinstance(sr.get("student"), dict) else {}).get(
                        "content_id"
                    )
                )
            models_seen.add(_canon(sr.get("model")))
            if sr.get("rule_ref") != rule_ref or (
                mode == "rejection" and sr.get("kind") != "answer_line"
            ):
                rep.add("record.required_fields",
                        f"{rid}: meta.selfrw.rule_ref {sr.get('rule_ref')!r}·kind {sr.get('kind')!r} 가 모드 {mode or 'rewrite'} 와 맞지 않음")  # fmt: skip
            if fill:  # §32.3 ⑤ 표 — 경로 · prompt_ref · facts_ref · kind 짝(새 검사 이름 없이 장부 대사 갈래로)
                rt = sr.get("route")
                refs = K.SRJR_ROUTE_REFS.get(rt) if isinstance(rt, str) else None
                if (
                    refs is None
                    or (sr.get("prompt_ref"), sr.get("facts_ref"), sr.get("kind")) != refs
                ):
                    rep.add("selfrw.ledger_balanced",
                            f"{rid}: route {rt!r}·prompt_ref {sr.get('prompt_ref')!r}·facts_ref {sr.get('facts_ref')!r}·kind {sr.get('kind')!r} 가 §32.3 ⑤ 표의 짝이 아님")  # fmt: skip
                routes_seen[str(rt)] += 1
            if _meta_wo(meta, "selfrw", drop_span=True) != _meta_wo(
                r0.get("meta") or {}, "selfrw", drop_span=True
            ) or ((meta.get("task") or {}).get("evidence_span") is not None):
                rep.add(
                    "selfrw.meta_unchanged",
                    f"{rid}: meta 가 selfrw·task.evidence_span 밖으로 입력과 다름(또는 evidence_span 이 null 아님)",
                )
            if sr.get("original_sha256") != SR.sha(str(msgs0[-1].get("content") if msgs0 else "")):
                rep.add("selfrw.meta_unchanged", f"{rid}: selfrw.original_sha256 이 원 응답과 다름")
            if len(msgs) != 2:
                rep.add(
                    "selfrw.user_turn_unchanged",
                    f"{rid}: 적용 기록이 [user, assistant] 두 턴이 아님",
                )
                continue
            kind0 = SR.split_kind(r0)
            if sr.get("kind") != kind0:
                rep.add(
                    "selfrw.answer_line_kept",
                    f"{rid}: kind {sr.get('kind')} ≠ 입력에서 다시 가른 {kind0}",
                )
            elif kind0 == "answer_line":
                line0 = SR.last_line(str(msgs0[1]["content"]))
                new = str(msgs[1].get("content", ""))
                if line0 is None or new.split("\n")[-1] != line0[1]:
                    rep.add(
                        "selfrw.answer_line_kept",
                        f"{rid}: 새 응답의 마지막 줄이 입력 답 줄과 바이트로 다름",
                    )
            cids.add(
                ((sr.get("model") or {}) if isinstance(sr.get("model"), dict) else {}).get(
                    "content_id"
                )
            )
        elif sr.get("applied") is False:
            n_kept += 1
            # §32.3 ⑤ — rejection_rewrite 의 답 줄 기록은 first_reason(1차 사유 — 답 줄 기록이 받을 수 있는 아홉 가운데 하나)도
            want_first = fill and SR.split_kind(r0) == "answer_line"
            if sorted(sr) != (["applied", "first_reason", "reason"] if want_first else ["applied", "reason"]) \
                    or sr.get("reason") not in reasons or (want_first and sr.get("first_reason") not in K.SRJ_TARGET_REASONS):  # fmt: skip
                rep.add(
                    "record.required_fields",
                    f"{rid}: 원 응답 유지 기록의 meta.selfrw 는 "
                    + (
                        "{applied: false, reason, first_reason}"
                        if want_first
                        else "{applied: false, reason}"
                    )
                    + " 이어야 함",
                )
            kept_reasons[str(sr.get("reason"))] += 1
            if on_fail != "keep_original" and sr.get("reason") not in always_kept:
                rep.add(
                    "selfrw.ledger_balanced",
                    f"{rid}: on_fail = {on_fail} 인데 원 응답 유지 기록이 있음",
                )
            if _canon(msgs) != _canon(msgs0):
                rep.add(
                    "selfrw.user_turn_unchanged",
                    f"{rid}: 원 응답 유지 기록의 messages 가 입력과 다름",
                )
            if _meta_wo(meta, "selfrw", drop_span=False) != _meta_wo(
                r0.get("meta") or {}, "selfrw", drop_span=False
            ):
                rep.add("selfrw.meta_unchanged", f"{rid}: 원 응답 유지 기록의 meta 가 입력과 다름")
        else:
            rep.add("record.required_fields", f"{rid}: meta.selfrw.applied 가 참·거짓이 아님")
    extra = sorted(set(by_id) - in_ids)
    if extra:
        rep.add(
            "selfrw.ids_preserved",
            f"입력(표본이면 고른 기록)에 없는 id {len(extra)}건: {extra[:3]}",
        )
    # selfrw.generator_single(판 4 보강 2 §28.5 — 뜻 넓힘): 적용 기록의 meta.selfrw.model 이 모두 같고, 입력 model 이 있으면 그 content_id ·
    # 끝점 교사면 content_id null · name = 파라미터 model.name · 부모에 model 역할 없음(manifest 가 있을 때 — 단독 재검사)
    if len(models_seen) > 1:
        rep.add(
            "selfrw.generator_single", f"적용 기록의 meta.selfrw.model 이 {len(models_seen)} 가지"
        )
    if served_name is not None:
        names = {
            json.loads(m).get("name") if isinstance(json.loads(m), dict) else None
            for m in models_seen
        }
        if cids and (cids != {None} or names != {served_name}):
            rep.add("selfrw.generator_single",
                    f"끝점 교사 산출의 meta.selfrw.model content_id {sorted(map(str, cids))[:3]}·name {sorted(map(str, names))[:3]} ≠ (null, {served_name})")  # fmt: skip
        try:
            man = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
        except M.ManifestError:
            man = None
        if man is not None and any(x.get("role") == "model" for x in man.get("parents") or []):
            rep.add(
                "selfrw.generator_single", "끝점 교사 산출인데 manifest 부모에 model 역할이 있음"
            )
    elif cids and cids != {model_cid}:
        rep.add(
            "selfrw.generator_single",
            f"적용 기록의 생성 모델 content_id {sorted(map(str, cids))[:3]} ≠ 부모 model {model_cid}",
        )
    # selfrw.student_single(§28.5 — 도구 범위 새 검사): 교사 모드 적용 기록의 meta.selfrw.student.content_id 가 모두 = 부모 student
    if student_cid and students_seen and students_seen != {student_cid}:
        rep.add("selfrw.student_single",
                f"적용 기록의 학생 content_id {sorted(map(str, students_seen))[:3]} ≠ 부모 student {student_cid}")  # fmt: skip
    if counts:
        kept_m = counts.get("kept_original") or {}
        drop_m = counts.get("dropped") or {}
        if sorted(kept_m) != sorted(reasons) or sorted(drop_m) != sorted(reasons):
            rep.add("selfrw.ledger_balanced",
                    f"measure 장부의 사유 칸이 모드 {mode or 'rewrite'} 의 사유 집합({len(reasons)}칸)과 다름")  # fmt: skip
        if (counts.get("in") != len(rows) or counts.get("applied") != n_applied or sum(kept_m.values()) != n_kept
                or sum(drop_m.values()) != n_missing or len(rows) != n_applied + n_kept + n_missing
                or any(kept_m.get(k, 0) != v for k, v in kept_reasons.items())):  # fmt: skip
            rep.add("selfrw.ledger_balanced",
                    f"입력 {len(rows)} · 적용 {n_applied} · 유지 {n_kept} · 뺌 {n_missing} ≠ measure 장부 {json.dumps({k: counts.get(k) for k in ('in', 'applied')})}")  # fmt: skip
    else:
        rep.add("selfrw.ledger_balanced", "measures.json 에 respgen.selfrw.counts 가 없음")
    if fill:  # §32.5 — 입력 = 세 경로 합 + kept_original + dropped · 경로 셈 = 기록의 route 셈
        fr = (
            (meas.get("respgen.selfrw.fill") or {})
            if isinstance(meas.get("respgen.selfrw.fill"), dict)
            else {}
        ).get("routes")
        want_r = {
            **{r: routes_seen.get(r, 0) for r in K.SRJR_ROUTES},
            "kept_original": n_kept,
            "dropped": n_missing,
        }
        if fr != want_r or sum(want_r.values()) != len(rows):
            rep.add(
                "selfrw.ledger_balanced",
                f"measure fill.routes {fr} ≠ 기록에서 다시 센 경로 {want_r}(입력 {len(rows)})",
            )
    if (
        think and srt_rule == QT.SRT2_RULE_ID
    ):  # §34.13 ⑧ — 생성 장부로 같은 판정·같은 A′ 바이트(P 가 들어 있지 않음의 증거)
        for msg in srt2_recheck(d, rows, by_id, params):
            rep.add("selfrw.ledger_balanced", msg)
    _lineage(rep, out, inp, "mixed_training_jsonl", need_text=True)
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def srt2_recheck(
    d: Path, rows: Sequence[Mapping[str, Any]], by_id: Mapping[str, Mapping[str, Any]], params: Mapping[str, Any]
) -> list[str]:  # fmt: skip
    """srt-2 run 의 생성 장부(logs/think_ledger.jsonl.zst)를 selfrun.srt_judge 로 다시 판정해 처분·경로·새 응답 바이트를 기록과 대조(§34.13 ⑧).
    채택 차 = 1차(답 줄 기록) → 2차(1차가 떨어진 답 줄 기록·자유 글) — mode rejection 은 1차만(장부 줄 = 생성 줄 그대로)."""
    path = d / M.LOGS_DIR / RUN.THINK_LEDGER
    try:
        led = {str(x["id"]): x for _ln, line in F.read_lines(path) for x in (json.loads(line),)}
    except (OSError, ValueError, KeyError) as e:
        return [f"srt-2 생성 장부 {M.LOGS_DIR}/{RUN.THINK_LEDGER} 를 읽지 못함: {e}"]
    fill = params.get("mode") == "rejection_rewrite"
    kw = {
        "max_new": int(params["max_new"]),
        "seq_len": int(params["seq_len"]),
        "rule": QT.SRT2_RULE_ID,
    }
    fk = float(params.get("facts_keep_min") or 1.0)
    bad: list[str] = []
    for r0 in rows:
        rid = str(r0["id"])
        kind = SR.split_kind(r0)
        rec = by_id.get(rid)
        if kind is None or rec is None:
            continue
        x = led.get(rid)
        if x is None:
            bad.append(f"{rid}: srt-2 생성 장부에 줄이 없음")
            continue
        tries: list[tuple[str, Mapping[str, Any], int]] = []
        if not fill:
            tries = [("teacher_correct", x, 1)] if kind == "answer_line" else []
        else:
            if kind == "answer_line" and isinstance(x.get("p1"), Mapping):
                tries.append(("teacher_correct", x["p1"], 1))
            if isinstance(x.get("p2"), Mapping):
                tries.append(
                    (
                        "rewritten_with_answer" if kind == "answer_line" else "facts_rewrite",
                        x["p2"],
                        2,
                    )
                )
        new: str | None = None
        route: str | None = None
        reason: str | None = None
        for rt, row, st in tries:
            c = RUN.srt_judge(r0, kind, row, st, facts_keep_min=fk if kind == "free" else 1.0, **kw)  # type: ignore[arg-type]
            if c.reason is None:
                new, route = c.new, rt
                break
            reason = c.reason
        sr = (rec.get("meta") or {}).get("selfrw") or {}
        got = str(((rec.get("messages") or [{}, {}])[-1]).get("content", ""))
        if new is not None:
            if sr.get("applied") is not True or (fill and sr.get("route") != route) or got != new:
                bad.append(
                    f"{rid}: 생성 장부로 다시 지은 처분·새 응답(srt-2 — 보이는 답 A′ 만)이 기록과 다름(경로 {route} · 적용 {sr.get('applied')!r})"
                )
        elif sr.get("applied") is True:
            bad.append(f"{rid}: 생성 장부로 다시 판정하면 떨어지는데({reason}) 기록은 적용")
    return bad


def _srt2_outcome_ok(x: Mapping[str, Any]) -> bool:
    """srt-2 보고 outcomes 의 cand·hit 꼴(§34.13 ⑥): cand = [{pass, stage, reason, text}] · hit = [{pass, stage, group, text}]."""
    cand, hit = x.get("cand"), x.get("hit")
    return (
        isinstance(cand, list) and isinstance(hit, list)
        and all(isinstance(c, dict) and sorted(c) == ["pass", "reason", "stage", "text"] and c["pass"] in ("p1", "p2")
                and (c["text"] is None or isinstance(c["text"], str)) for c in cand)
        and all(isinstance(h, dict) and sorted(h) == ["group", "pass", "stage", "text"] and h["stage"] in (3, 5, 7) for h in hit)
    )  # fmt: skip


def srw_report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(REPORT_CHECKS)
    try:
        pp0 = _params(d)
    except (OSError, KeyError, M.ManifestError):
        pp0 = {}
    mode = pp0.get("mode")
    rej = mode == "rejection"
    fill = mode == "rejection_rewrite"  # 판 4 보강 3 §32.5
    teacher = bool(pp0.get("student"))
    think = pp0.get("teacher_thinking") == "visible"  # 판 4 보강 4 §34.5
    srt_rule = str(
        pp0.get("think_rule") or QT.SRT_RULE_ID
    )  # §34.13 ⑥ — srt-2 는 think.diag · outcomes cand·hit
    srt2 = think and srt_rule == QT.SRT2_RULE_ID
    k = int(pp0.get("samples") or 1)
    reasons = K.srw_reasons(mode)  # 모드별 사유 집합(§26.5)
    f = F.common_postcheck(d, _srw_measures(pp0, d))
    try:
        doc = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"report.json 을 읽지 못함: {e}")
        return f + rep.findings()
    files = sorted(rel for rel, _p in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if files != ["outcomes.jsonl.zst", "report.json"]:
        rep.add("report.shape", f"내용 파일이 report.json·outcomes.jsonl.zst 가 아님: {files}")
    keys = (
        *(SRJ_REPORT_KEYS if rej else SRJR_REPORT_KEYS if fill else SRW_REPORT_KEYS),
        *(("teacher",) if teacher else ()),
        *(THINK_REPORT_KEYS if think else ()),
    )
    if not isinstance(doc, dict) or sorted(doc) != sorted(keys):
        rep.add(
            "report.shape",
            f"report.json 키 {sorted(doc) if isinstance(doc, dict) else doc!r} ≠ {sorted(keys)}",
        )
        return f + rep.findings()
    fd = doc.get("facts")
    if rej:  # §26.5 — rejection 은 사실 검사 없음 {checked: 0, kept_share: null, no_keys: 0}
        if fd != {"checked": 0, "kept_share": None, "no_keys": 0}:
            rep.add(
                "report.shape",
                f"rejection 보고의 facts 가 {{checked: 0, kept_share: null, no_keys: 0}} 이 아님(§26.5): {fd!r}",
            )
        rj = doc.get("rejection")
        rkeys = (
            *SRJ_MEASURE_KEYS,
            *(("accepted_at",) if k > 1 else ()),
        )  # §28.5 — k > 1 만 accepted_at
        if doc.get("mode") != "rejection" or not isinstance(rj, dict) or sorted(rj) != sorted(rkeys) \
                or sorted(rj.get("kept_original") or {}) != sorted(K.SRJ_TARGET_REASONS):  # fmt: skip
            rep.add("report.shape",
                    f"rejection 보고의 mode·rejection 칸이 계약 꼴(§26.5 {list(rkeys)})이 아님: mode {doc.get('mode')!r}")  # fmt: skip
        elif k > 1 and (
            sorted(rj["accepted_at"]) != sorted(str(j) for j in range(k))
            or sum(rj["accepted_at"].values()) != rj.get("accepted")
        ):
            rep.add(
                "report.shape",
                f"rejection.accepted_at 칸이 표본 번호 0..{k - 1} 이 아니거나 합 ≠ accepted",
            )
    elif (
        not isinstance(fd, dict)
        or sorted(fd) != ["checked", "kept_share", "no_keys"]
        or not isinstance(fd.get("kept_share"), dict)
        or sorted(fd["kept_share"]) != ["p10", "p50"]
    ):
        rep.add(
            "report.shape",
            f"report.json facts 꼴이 {{checked, kept_share{{p10, p50}}, no_keys}} 가 아님(판 4 §24.4): {fd!r}",
        )
    if fill:  # §32.5 — mode · fill{…} · rationale{answer_line, free}(칸 이름·사유 칸 = 계약 꼴, 0 건도 칸)
        fl, rs = doc.get("fill"), doc.get("rationale")
        p1, p2 = (
            (fl or {}).get("pass1") if isinstance(fl, dict) else None,
            (fl or {}).get("pass2") if isinstance(fl, dict) else None,
        )
        ok = (
            doc.get("mode") == "rejection_rewrite" and isinstance(fl, dict) and sorted(fl) == sorted(SRJR_FILL_KEYS)
            and sorted(fl.get("routes") or {}) == sorted((*K.SRJR_ROUTES, "kept_original", "dropped"))
            and isinstance(p1, dict) and sorted(p1.get("failed") or {}) == sorted(K.SRJ_TARGET_REASONS)
            and isinstance(p2, dict) and sorted(p2) == ["answer_line", "free"]
            and sorted((p2["answer_line"] or {}).get("failed") or {}) == sorted(K.SRJR_PASS2_ANSWER_REASONS)
            and sorted((p2["free"] or {}).get("failed") or {}) == sorted(K.SRJR_PASS2_FREE_REASONS)
            and sorted(fl.get("len_tokens") or {}) == sorted(K.SRJR_ROUTES)
            and isinstance(rs, dict) and sorted(rs) == sorted(SRJR_RSN_KEYS)
            and sorted(((rs.get("answer_line") or {}).get("share_ge")) or {}) == sorted(str(x) for x in K.RSN_CUTS_V1)
            and sorted(((rs.get("answer_line") or {}).get("by_route")) or {}) == ["kept_original", "rewritten_with_answer", "teacher_correct"]
        )  # fmt: skip
        if not ok:
            rep.add(
                "report.shape",
                f"rejection_rewrite 보고의 mode·fill·rationale 칸이 계약 꼴(§32.5)이 아님: mode {doc.get('mode')!r}",
            )
    if teacher:  # §28.5 — teacher{mode: local | served, name, student}
        tdoc = doc.get("teacher")
        if (
            not isinstance(tdoc, dict)
            or sorted(tdoc) != sorted(TEACHER_REPORT_KEYS)
            or tdoc.get("mode") not in ("local", "served")
        ):
            rep.add(
                "report.shape",
                f"교사 모드 보고의 teacher 칸이 {{mode: local | served, name, student}} 이 아님: {tdoc!r}",
            )
    if think:  # §34.5 — teacher_thinking · think(measure 와 같은 꼴) · leak_list_passthrough(§34.9)
        td = doc.get("think")
        lp = doc.get("leak_list_passthrough")
        meas0 = _measures_of(d)
        meas_think = meas0.get("respgen.selfrw.think")
        # §34.12 ① 보고 칸 = measure 의 사본(measure 이름이 없는 산출 — 그 이름 전에 끝난 것 — 은 [compat])
        lp_same = (
            RUN.LEAK_PASSTHROUGH_MEASURE not in meas0 or meas0[RUN.LEAK_PASSTHROUGH_MEASURE] == lp
        )
        ok = (
            doc.get("teacher_thinking") == "visible" and isinstance(td, dict)
            and sorted(td) == sorted((*THINK_MEASURE_KEYS, *(("diag",) if srt2 else ())))
            and td.get("form") == "visible" and td.get("rule") == srt_rule
            and (not srt2 or (isinstance(td.get("diag"), dict) and sorted(td["diag"]) == sorted(SRT2_DIAG_KEYS)
                              and sorted(td["diag"].get("by_reason_stage") or {}) == sorted(RUN.SRT2_DIAG_STAGES)))
            and sorted(td.get("by_pass") or {}) == sorted(RUN.THINK_PASSES) and sorted(td.get("by_route") or {}) == sorted(K.SRJR_ROUTES)
            and td == meas_think
            and isinstance(lp, dict) and sorted(lp) == ["checked_here", "input_list_content_id"] and lp.get("checked_here") is False
            and lp_same
        )  # fmt: skip
        if not ok:
            rep.add("report.shape",
                    "생각 켬 보고의 teacher_thinking·think·leak_list_passthrough 칸이 계약 꼴(§34.5 · §34.9 · srt-2 는 diag §34.13 ⑥)이 아니거나 think ≠ measure respgen.selfrw.think "
                    "또는 leak_list_passthrough ≠ measure respgen.selfrw.leak_list_passthrough(§34.12 ①)")  # fmt: skip
    disp0 = "kept_original" if pp0.get("on_fail") == "keep_original" else "dropped"
    c0 = doc.get("counts") or {}
    for disp in ("kept_original", "dropped"):
        if sorted(c0.get(disp) or {}) != sorted(reasons):
            rep.add(
                "report.shape",
                f"counts.{disp} 의 사유 칸이 모드 {mode or 'rewrite'} 의 사유 집합(닫힌 목록 selfrw_drop_reason 의 {len(reasons)}칸 — 0 건도 칸)과 다름",
            )
    rows: list[dict[str, Any]] = []
    try:
        for _ln, line in F.read_lines(d / "outcomes.jsonl.zst"):
            x = json.loads(line)
            want_cand = (srt2 and x.get("applied") is False and disp0 == "kept_original" and x.get("kind") is not None
                         and not (rej and x.get("kind") != "answer_line"))  # fmt: skip
            if (
                want_cand
            ):  # §34.13 ⑥ — srt-2 원 응답 유지 줄에만 cand·hit(꼴이 맞으면 떼고 지금 꼴 검사로)
                if set(SRT2_OUTCOME_KEYS) <= set(x) and _srt2_outcome_ok(x):
                    x = {kk: v for kk, v in x.items() if kk not in SRT2_OUTCOME_KEYS}
                else:
                    rep.add(
                        "report.shape",
                        f"srt-2 원 응답 유지 줄 {x.get('id')} 의 cand·hit 칸이 계약 꼴(§34.13 ⑥)이 아님",
                    )
            ok = set(x) in ({"id", "kind", "applied"}, {"id", "kind", "applied", "reason"}) and (
                x.get("applied") is True
                and "reason" not in x
                or x.get("applied") is False
                and x.get("reason") in reasons
            )
            if fill:  # §32.5 — {id, kind, applied, reason?, route?(적용), first_reason?(원 응답 유지된 답 줄 기록)}
                ok = (
                    x.get("applied") is True and set(x) == {"id", "kind", "applied", "route"}
                    and K.SRJR_ROUTE_REFS.get(x.get("route"), (None, None, None))[2] == x.get("kind")
                ) or (
                    x.get("applied") is False and x.get("reason") in reasons
                    and set(x) == {"id", "kind", "applied", "reason", *(("first_reason",) if "first_reason" in x else ())}
                    and ("first_reason" not in x or (x.get("kind") == "answer_line" and x["first_reason"] in K.SRJ_TARGET_REASONS))
                )  # fmt: skip
            if not ok or x.get("kind") not in (*K.SRW_KINDS, None):
                rep.add(
                    "report.shape",
                    f"outcomes 줄 꼴이 계약과 다름(글 칸 없음 · 사유 닫힌 목록): {sorted(x)}",
                )
            rows.append(x)
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"outcomes.jsonl.zst 를 읽지 못함: {e}")
    try:
        rcid = (T._body(d).get("parents_in_run") or {}).get("selfrw")
        rd = F.find_artifact(out, rcid) if rcid else None
        if rd is None:
            rep.add("report.ledger_matches_records", f"같은 실행의 기록 산출({rcid})을 찾지 못함")
            return f + rep.findings()
        _inp, in_rows, params = _srw_input(rd, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("report.ledger_matches_records", f"기록 산출·입력을 읽지 못함: {e}")
        return f + rep.findings()
    applied = {
        r["id"]
        for r in F.iter_shards(rd / "records")
        if ((r.get("meta") or {}).get("selfrw") or {}).get("applied") is True
    }
    ids = [x["id"] for x in rows]
    if sorted(ids) != sorted(r["id"] for r in in_rows) or len(ids) != len(set(ids)):
        rep.add(
            "report.ledger_matches_records",
            f"outcomes {len(ids)} 줄 ≠ 입력 {len(in_rows)} 기록(id 집합 대조)",
        )
    if {x["id"] for x in rows if x.get("applied") is True} != applied:
        rep.add("report.ledger_matches_records", "outcomes 의 적용 id ≠ 기록 산출의 적용 id")
    disp = "kept_original" if params.get("on_fail") == "keep_original" else "dropped"
    always_kept = K.SRJ_ALWAYS_KEPT if rej else ()
    want = {"in": len(rows), "applied": sum(1 for x in rows if x.get("applied") is True),
            "kept_original": dict.fromkeys(reasons, 0), "dropped": dict.fromkeys(reasons, 0)}  # fmt: skip
    for x in rows:
        if x.get("applied") is False and x.get("reason") in reasons:
            want["kept_original" if x["reason"] in always_kept else disp][x["reason"]] += 1
    c = doc.get("counts") or {}
    if {k: c.get(k) for k in want} != want:
        rep.add(
            "report.ledger_matches_records",
            f"counts { ({k: c.get(k) for k in want}) } ≠ 다시 센 값 {want}",
        )
    for kind in K.SRW_KINDS:
        bk = ((c.get("by_kind") or {}).get(kind)) or {}
        n = sum(1 for x in rows if x.get("kind") == kind)
        if bk.get("in") != n:
            rep.add(
                "report.ledger_matches_records", f"by_kind.{kind}.in {bk.get('in')} ≠ outcomes {n}"
            )
    if rej and isinstance(
        doc.get("rejection"), dict
    ):  # §26.5 — 대상 = 답 줄 기록 · 채택 = 그 가운데 적용
        rj = doc["rejection"]
        tg = [x for x in rows if x.get("kind") == "answer_line"]
        acc = sum(1 for x in tg if x.get("applied") is True)
        if rj.get("targets") != len(tg) or rj.get("accepted") != acc:
            rep.add("report.ledger_matches_records",
                    f"rejection targets·accepted {rj.get('targets')}·{rj.get('accepted')} ≠ outcomes 답 줄 기록 {len(tg)}·적용 {acc}")  # fmt: skip
        if any(x.get("applied") is True and x.get("kind") != "answer_line" for x in rows):
            rep.add("report.ledger_matches_records", "rejection 인데 답 줄 기록 밖 기록이 적용됨")
    if fill and isinstance(
        doc.get("fill"), dict
    ):  # §32.5 — outcomes 의 경로 셈 = fill.routes · 1차 대상·채택 = 답 줄 기록·teacher_correct
        fl = doc["fill"]
        rc: Counter[str] = Counter(str(x.get("route")) for x in rows if x.get("applied") is True)
        n_kept = sum(1 for x in rows if x.get("applied") is False and disp == "kept_original")
        want_r = {
            **{r: rc.get(r, 0) for r in K.SRJR_ROUTES},
            "kept_original": n_kept,
            "dropped": len(rows) - sum(rc.values()) - n_kept,
        }
        if fl.get("routes") != want_r:
            rep.add(
                "report.ledger_matches_records",
                f"fill.routes {fl.get('routes')} ≠ outcomes 에서 다시 센 경로 {want_r}",
            )
        tg = sum(1 for x in rows if x.get("kind") == "answer_line")
        p1 = fl.get("pass1") or {}
        if (
            p1.get("targets") != tg
            or p1.get("accepted") != rc.get("teacher_correct", 0)
            or sum((p1.get("failed") or {}).values()) != tg - rc.get("teacher_correct", 0)
        ):
            rep.add("report.ledger_matches_records",
                    f"fill.pass1 targets·accepted {p1.get('targets')}·{p1.get('accepted')} ≠ outcomes 답 줄 기록 {tg}·teacher_correct {rc.get('teacher_correct', 0)}")  # fmt: skip
        kept_first = Counter(
            x["first_reason"] for x in rows if x.get("applied") is False and "first_reason" in x
        )
        if any((p1.get("failed") or {}).get(k, 0) < v for k, v in kept_first.items()):
            rep.add(
                "report.ledger_matches_records",
                f"outcomes 의 first_reason 셈 {dict(kept_first)} 이 fill.pass1.failed 보다 큼",
            )
    if think and isinstance(
        doc.get("think"), dict
    ):  # §34.5 — think.targets = Σ by_pass.targets · 차별 채택 = outcomes 경로 셈
        td = doc["think"]
        bp = td.get("by_pass") or {}
        if td.get("targets") != sum(
            int((bp.get(kk) or {}).get("targets") or 0) for kk in RUN.THINK_PASSES
        ):
            rep.add("report.ledger_matches_records",
                    f"think.targets {td.get('targets')} ≠ Σ by_pass.targets {[(bp.get(kk) or {}).get('targets') for kk in RUN.THINK_PASSES]}")  # fmt: skip
        if fill:
            rc2: Counter[str] = Counter(
                str(x.get("route")) for x in rows if x.get("applied") is True
            )
            want_acc = {"pass1": rc2.get("teacher_correct", 0), "pass2_answer": rc2.get("rewritten_with_answer", 0),
                        "pass2_free": rc2.get("facts_rewrite", 0)}  # fmt: skip
        else:
            want_acc = {
                "pass1": sum(1 for x in rows if x.get("applied") is True),
                "pass2_answer": 0,
                "pass2_free": 0,
            }
        got_acc = {kk: (bp.get(kk) or {}).get("accepted") for kk in RUN.THINK_PASSES}
        if got_acc != want_acc:
            rep.add(
                "report.ledger_matches_records",
                f"think.by_pass 채택 {got_acc} ≠ outcomes 에서 다시 센 값 {want_acc}",
            )
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


# ═════════════════════════════ selfgen 종료 검사 ═════════════════════════════


def _sg_input(d: Path, out: Path) -> tuple[F.Input, list[dict[str, Any]], int, dict[str, Any]]:
    params = _params(d)
    inp = F.load_input(
        out, "records", params["records"], expect_type="general_sft_jsonl", consumer_is_sample=True
    )
    all_rows = [r for _k, r in I.iter_records(inp)]
    order = sorted(all_rows, key=lambda r: SR.take_key(int(params.get("seed") or 0), r["id"]))
    take = params.get("take")
    sel = order[: int(take)] if isinstance(take, int) else order
    if params.get("limit") is not None and not M.is_sample_artifact(inp.manifest, inp.dir):
        sel = sel[: int(params["limit"])]
    ids = {r["id"] for r in sel}
    return inp, [r for r in all_rows if r["id"] in ids], len(all_rows), params


def sg_records_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(SG_RECORD_CHECKS)
    f = F.common_postcheck(d, RUN.SG_MEASURES)
    outs = _read_out(rep, d)
    _basic(rep, outs)
    try:
        inp, rows, n_in, params = _sg_input(d, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("selfgen.ids_preserved", f"입력 기록을 다시 읽지 못함: {e}")
        return f + rep.findings()
    model_cid = (params.get("model") or {}).get("content_id")
    by_in = {r["id"]: r for r in rows}
    cids: set[Any] = set()
    need_text = False
    for r in outs:
        rid = r.get("id")
        meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
        task = meta.get("task") or {}
        ctx = meta.get("context") or {}
        if (
            task.get("family") not in GENERAL_ENUMS["family"]
            or task.get("form") not in GENERAL_ENUMS["form"]
            or task.get("share_tags") != []
        ):
            rep.add(
                "task.enums",
                f"{rid}: family·form·share_tags 가 닫힌 목록 밖({task.get('family')}, {task.get('form')})",
            )
        if meta.get("context") is not None and ctx.get("mode") not in GENERAL_ENUMS["context_mode"]:
            rep.add("task.enums", f"{rid}: context.mode {ctx.get('mode')!r} 가 닫힌 목록 밖")
        if task.get("family") != "general" or task.get("safety") is not None:
            rep.add(
                "general.safety_label",
                f"{rid}: 자기 생성 기록은 family general · safety null 이어야 함(Q2-239 전)",
            )
        if ctx.get("doc_id"):
            need_text = True
        for m in r.get("messages") or []:
            if (
                isinstance(m, dict)
                and m.get("role") == "assistant"
                and ("<think>" in str(m.get("content")) or "</think>" in str(m.get("content")))
            ):
                rep.add("general.no_think_tag", f"{rid}: assistant 글에 생각 구간 표지가 남음")
        r0 = by_in.get(rid)
        if r0 is None:
            rep.add("selfgen.ids_preserved", f"{rid}: 고른 입력 기록(sg-take-1)에 없는 id")
            continue
        sg = meta.get("selfgen")
        if not isinstance(sg, dict) or sorted(sg) != sorted(SG_META_KEYS):
            rep.add("record.required_fields", f"{rid}: meta.selfgen 칸이 계약과 다름")
            continue
        if (
            _meta_wo(meta, "selfgen", drop_span=True)
            != _meta_wo(r0.get("meta") or {}, "selfgen", drop_span=True)
            or task.get("evidence_span") is not None
        ):
            rep.add(
                "selfgen.meta_unchanged",
                f"{rid}: meta 가 selfgen·task.evidence_span 밖으로 입력과 다름",
            )
        if r.get("task_name") != r0.get("task_name"):
            rep.add("selfgen.meta_unchanged", f"{rid}: task_name 이 입력과 다름")
        h = SR.prompt_head(r0)
        msgs = r.get("messages") or []
        if (
            h is None
            or _canon(msgs[:-1]) != _canon(h[0])
            or not msgs
            or msgs[-1].get("role") != "assistant"
        ):
            rep.add(
                "selfgen.prompt_head",
                f"{rid}: messages 가 입력의 (system?) + 첫 user + assistant 하나가 아님",
            )
        elif sg.get("original_sha256") != SR.sha(h[1]) or sg.get("truncated_turns") != h[2]:
            rep.add(
                "selfgen.meta_unchanged",
                f"{rid}: selfgen.original_sha256·truncated_turns 가 입력에서 다시 센 값과 다름",
            )
        cids.add(
            (sg.get("model") or {}).get("content_id") if isinstance(sg.get("model"), dict) else None
        )
    if cids and cids != {model_cid}:
        rep.add(
            "selfgen.generator_single",
            f"생성 모델 content_id {sorted(map(str, cids))[:3]} ≠ 부모 model {model_cid}",
        )
    meas = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    c = meas.get("respgen.selfgen.counts") or {}
    if not c:
        rep.add("selfgen.ledger_balanced", "measures.json 에 respgen.selfgen.counts 가 없음")
    elif (c.get("in") != n_in or c.get("taken") != len(rows) or c.get("generated") != len(outs)
          or len(rows) != len(outs) + sum((c.get("dropped") or {}).values())):  # fmt: skip
        rep.add(
            "selfgen.ledger_balanced",
            f"입력 {n_in} · 고름 {len(rows)} · 산출 {len(outs)} ≠ measure 장부 {c}",
        )
    # general.lineage — 생산자 검사(qa_ref·context.doc_id ∈ 부모)는 입력이 통과했고 meta 가 그대로(위 selfgen.meta_unchanged)
    if inp.manifest.get("type") != "general_sft_jsonl" or M.verify_dir(inp.dir):
        rep.add(
            "general.lineage",
            "입력이 general_sft_jsonl 완성본이 아님(general.lineage 를 이어받을 수 없음)",
        )
    _lineage(rep, out, inp, "general_sft_jsonl", need_text=need_text)
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def sg_report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    d = Path(d)
    out = Path(out) if out is not None else T._out_of(d)
    rep = T.Rep(REPORT_CHECKS)
    f = F.common_postcheck(d, RUN.SG_MEASURES)
    try:
        doc = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"report.json 을 읽지 못함: {e}")
        return f + rep.findings()
    files = sorted(rel for rel, _p in M.content_files(d) if rel != M.RESOLVED_CONFIG_NAME)
    if files != ["dropped.jsonl.zst", "report.json"]:
        rep.add("report.shape", f"내용 파일이 report.json·dropped.jsonl.zst 가 아님: {files}")
    if not isinstance(doc, dict) or sorted(doc) != sorted(SG_REPORT_KEYS):
        rep.add(
            "report.shape",
            f"report.json 키 {sorted(doc) if isinstance(doc, dict) else doc!r} ≠ {sorted(SG_REPORT_KEYS)}",
        )
        return f + rep.findings()
    drops: list[dict[str, Any]] = []
    try:
        for _ln, line in F.read_lines(d / "dropped.jsonl.zst"):
            x = json.loads(line)
            if sorted(x) != ["id", "reason"] or x["reason"] not in K.SG_DROP_REASONS:
                rep.add(
                    "report.shape",
                    f"dropped 줄 꼴이 계약과 다름(글 칸 없음 · 사유 닫힌 목록): {sorted(x)}",
                )
            drops.append(x)
    except (OSError, ValueError) as e:
        rep.add("report.shape", f"dropped.jsonl.zst 를 읽지 못함: {e}")
    try:
        rcid = (T._body(d).get("parents_in_run") or {}).get("selfgen")
        rd = F.find_artifact(out, rcid) if rcid else None
        if rd is None:
            rep.add("report.ledger_matches_records", f"같은 실행의 기록 산출({rcid})을 찾지 못함")
            return f + rep.findings()
        _inp, rows, n_in, _params = _sg_input(rd, out)
    except (F.Fail, OSError, KeyError, M.ManifestError) as e:
        rep.add("report.ledger_matches_records", f"기록 산출·입력을 읽지 못함: {e}")
        return f + rep.findings()
    out_ids = [r["id"] for r in F.iter_shards(rd / "records")]
    drop_ids = [x["id"] for x in drops]
    if (
        set(drop_ids) & set(out_ids)
        or len(drop_ids) != len(set(drop_ids))
        or sorted(drop_ids + out_ids) != sorted(r["id"] for r in rows)
    ):
        rep.add(
            "report.ledger_matches_records",
            f"고름 {len(rows)} ≠ 산출 {len(out_ids)} + 빠짐 {len(drop_ids)}(id 집합 대조)",
        )
    want = {"in": n_in, "taken": len(rows), "generated": len(out_ids),
            "dropped": {k: sum(1 for x in drops if x["reason"] == k) for k in K.SG_DROP_REASONS}}  # fmt: skip
    if doc.get("counts") != want:
        rep.add("report.ledger_matches_records", f"counts {doc.get('counts')} ≠ 다시 센 값 {want}")
    for x in F.no_absolute_paths_problems(d, out):
        rep.add("respgen.no_absolute_paths", x)
    return f + rep.findings()


def _srw_measures(params: Mapping[str, Any], d: Path | None = None) -> tuple[str, ...]:
    """selfrw 산출이 실어야 할 measure 이름 — 모드·교사 모드별(새 이름은 새 꼴 산출에만 요구 — 판 4 로 끝난 산출의 단독 재검사 불변).
    §34.12 ① respgen.selfrw.leak_list_passthrough 는 모든 갈래 — 단 manifest 가 아직 없는 산출(지금 짓는 것)에만 요구([compat]: 그 이름 전에 끝난 산출)."""
    new = (
        (RUN.LEAK_PASSTHROUGH_MEASURE,)
        if d is not None and not (Path(d) / M.MANIFEST_NAME).is_file()
        else ()
    )
    extra = (
        RUN.THINK_MEASURES if params.get("teacher_thinking") == "visible" else ()
    )  # 판 4 보강 4 §34.5 — 생각 켬 갈래만
    if (
        params.get("mode") == "rejection_rewrite"
    ):  # 판 4 보강 3 §32.5 — rejection 칸은 null(요구하지 않음)
        base = RUN.SRJR_TCH_MEASURES if params.get("student") else RUN.SRJR_MEASURES
    elif params.get("student"):
        base = RUN.TCH_MEASURES
    else:
        base = RUN.SRJ_MEASURES if params.get("mode") == "rejection" else RUN.SRW_MEASURES
    return (*base, *(x for x in extra if x not in base), *new)


def _measures_of(d: Path) -> dict[str, Any]:
    try:
        m = F.read_json(Path(d) / M.MEASURES_NAME)
    except (OSError, ValueError):
        return {}
    return m if isinstance(m, dict) else {}


def _leak_passthrough_findings(d: Path, input_dir: Path) -> list[F.Finding]:
    """§34.12 ① measure 값 = {input_list_content_id: 입력 혼합 measure mix.near_block.list_content_id(없으면 null), checked_here: false}.
    이름이 없으면(그 이름 전에 끝난 산출 — [compat]) 여기서는 보지 않음(새 산출의 이름 있음은 artifact.measures_present 가 봄)."""
    m = _measures_of(d)
    if RUN.LEAK_PASSTHROUGH_MEASURE not in m:
        return []
    got, want = m[RUN.LEAK_PASSTHROUGH_MEASURE], RUN.leak_passthrough_of(input_dir)
    if got != want:
        return [F.Finding("artifact.measures_present", "postcheck_failed",
                          f"measure {RUN.LEAK_PASSTHROUGH_MEASURE} = {got!r} ≠ 입력 혼합 산출에서 다시 지은 값 {want!r}(§34.12 ①)")]  # fmt: skip
    return []


def standalone(role: str, d: Path, out: Path | None) -> list[F.Finding]:
    return {"selfrw": srw_records_postcheck, "srw_report": srw_report_postcheck,
            "selfgen": sg_records_postcheck, "sg_report": sg_report_postcheck}[role](d, out)  # fmt: skip
