# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, N818, C901, PLR0911, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭, 단계 흐름을 한 함수에서(절차를 한눈에)
"""판 5 명령 `qanswer`(respgen.md §35.5 · §35.12 · §35.14~§35.16 · §35.19 · §35.20 — 구현 회차 R-qg3, SFT 만).

흐름(응답 규칙 qa-ans-1 — srt-1 · srjr-1 2차 재사용 · 풀이 주장 대조 qa-claim-1):
  ① 입력 = qverify 산출(qgen_verified_jsonl — mode sft, 처분 pass · pass_split 만 — 요구 qgv.verified) · 사용자 턴은 바꾸지 않음
  ② 31B 생각 켬 1차(srj-prompt-1 = 사용자 턴 그대로) → srt-1 앞 판정 → srj-1 채택(답 일치) → 생각 글을 보이는 풀이로 옮겨 담기 → 이어 판정
     → 통과 = 경로 teacher_correct
  ③ 1차에서 떨어진 기록(사유 무관) → 2차(srw-prompt-2 답 줄 꼴 — [정답] + [근거] = 정답 근거 원문 문장) 생각 켬 → 같은 판정(srw-3 답 줄 가지)
     → 통과 = 경로 rewritten_with_answer · 둘 다 실패 = 사유 answer_failed(꼬리표 qa:p1:<사유> · qa:p2:<사유>) — 원 응답이 없어 keep_original 자리 없음
  ④ 채택 응답의 풀이(답 줄 뺀 글)를 QA_SENT_SPLIT_V1 로 나눠 gpt-oss 한 번(qa-claim-1) — contradicted 하나라도 → claim_contradicted ·
     not_in_source(모델 판정) 하나라도 → claim_unsupported · 그 밖에 인용 불일치(supported 인데 인용이 근거에 없음)만 → cite_mismatch(26판 D2-1078) · 결측은 다음 씨앗으로 missing_retry 번 → verify_missing(§35.11 ⑤ 그대로)
  ⑤ 산출 둘: qgen_sft_jsonl(채택 응답 + 머리 qanswer.json + 호출 장부 calls — 31B 생성 줄·gpt-oss 줄) · qgen_report(처분 장부 — 글 없음 ·
     감사 표본 qa-audit-1 = SFT 투입 승인 모집단 §35.16 4′ ②)
사후 검사 `qa.claims_recheck` 는 같은 조립 함수를 산출의 호출 장부로 다시 돌려 기록·머리를 바이트로 대조한다(31B 생성 줄은 학생 토큰 셈까지 장부에 실림 —
엔진 없이 같은 판정). 31B 생성은 selfrun 의 덩이 길(run_chunks · make_engine · TeacherPair — 생각 켬 갈래만 더함)을 그대로 쓴다.
"""

from __future__ import annotations

import copy
import shutil
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import TOOL, TOOL_VERSION
from . import _frame as F
from . import checks as CH
from . import consts as K
from . import inputs as I
from . import qaprompt as QA
from . import qathink as QT
from . import qgforms as G
from . import qgplan as P
from . import qgrun as QG
from . import qvaudit as A
from . import qvcalls as QV
from . import qvprompt as QP
from . import qvrun as QR
from . import runcost as RC
from . import selfrules as SR
from . import selfrun as SRUN
from . import served as SV
from . import served_auth as SA
from ._qagen import heldmap as HM
from ._vendor import keyindex as KX
from ._vendor import manifest as M
from ._vendor.pmodel_verify import answer_line as AL
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE_QG, COMMAND_FIELDS, OUTDATED, QanswerParams

COMMAND = "qanswer"
ROLE, ROLE_REP = "qanswer", "qa_report"
TYPE, TYPE_REP = "qgen_sft_jsonl", "qgen_report"
ITEMS_TYPE = "qgen_verified_jsonl"
ROUTES = ("teacher_correct", "rewritten_with_answer")
#: qanswer 처분 사유(닫힌 목록 qg_drop_reason 안 — §35.14 · types [types.qgen_report.enums] qa_drop_reason 사본 — 순서까지 같게)
#: 두 시도(1차 생성 · 2차 정답 제시 재작성)가 모두 실패하면 answer_failed 하나 — 시도별 원인은 꼬리표 qa:p1:<원인> · qa:p2:<원인>(〔plan-reviewer 131908Z 조건 3〕)
QA_DROP_REASONS = ("answer_failed",)
#: 한 차(1차·2차)에서 날 수 있는 사유 — srt-1 앞 판정 + srj-1 / srw-3 답 줄 가지 + srt-1 이어 판정(measure 칸 — 0 건도 칸)
#: 꼬리표 qa:p1:<원인>·qa:p2:<원인> 의 원인 닫힌 목록 = 이 사유 + 주장 대조 원인 CLAIM_CAUSES(types [types.qgen_report.enums] qa_attempt_cause 사본 — QA_ATTEMPT_CAUSES)
PASS_REASONS = (
    "prompt_too_long",
    "think_leak",
    "too_long",
    "empty",
    "no_answer_line",
    "answer_mismatch",
    "cites_hidden_context",
    "lang",
    "seq_over",
)
#: 주장 대조(qa-claim-1) 원인 — 21판 §35.14 표: 사유가 아니라 꼬리표 원인. 26판(D2-1078 · §35.12 ④): 인용 불일치(supported 인데 인용이 근거에 그대로 없음)는
#: claim_unsupported(모델이 근거에 없다고 판정)와 갈라 cite_mismatch — 앞섬 = contradicted → 모델 not_in_source → 인용 불일치(셈은 measure claims.quote_mismatch ·
#: claims.not_in_source 는 지금처럼 인용 불일치를 포함)
CLAIM_CAUSES = ("claim_contradicted", "claim_unsupported", "cite_mismatch")
QA_ATTEMPT_CAUSES = (*PASS_REASONS, *CLAIM_CAUSES)
#: 답 줄 꼴이 아닌 검증 기록(생성하지 않음) — answer_failed 의 꼬리표
NOT_ANSWER_LINE_TAG = "qa:not_answer_line"
#: task.family(〔R-qg3 설계 범위〕 계약이 값을 정하지 않음 — mix 판 16 swap-plan 과 맞출 자리) · share_tags = 꼴 몫 묶음(qa.gen.sft.form_shares 이름)
FAMILY = "qgen"
RULE_VERSIONS = {
    "qa-ans-1": QA.ANSWER_RULE,
    "qa-claim-1": QA.CLAIM_RULE,
    "srt-1": QT.SRT_RULE_ID,
    "srjr-1": K.SRJR_RULE_ID,
    "srj-1": K.SRJ_RULE_ID,
    "srw-3": K.SRW_RULE_ID,
    "srj-prompt-1": K.SRJ_PROMPT_ID,
    "srw-prompt-2": K.SRW_PROMPT_ID,
    "rsn-1": K.RSN_RULE_ID,
    "QA_SENT_SPLIT_V1": QA.SPLIT_ID,
    "QV_RENDER_V1": QP.RENDER_ID,
    "qa-audit-1": A.AUDIT_RULE,
}
#: §34.13 ⑧ — 응답 규칙 판 2(answer_rule: qa-ans-2 — 생각 글을 학습 글에서 뺌, srt-2). 기록 meta.rule_version · 머리·보고 rule_versions 에 이 이름
ANSWER_RULE_2 = "qa-ans-2"


def rule_versions(p: QanswerParams) -> dict[str, str]:
    """머리·보고·contract_constants 의 rule_versions — qa-ans-1(answer_rule 없음)은 RULE_VERSIONS 그대로(바이트 불변) ·
    qa-ans-2 는 같은 자리에서 qa-ans-1 → qa-ans-2 · srt-1 → srt-2 로만 바꿈."""
    if p.answer_rule != ANSWER_RULE_2:
        return dict(RULE_VERSIONS)
    swap = {"qa-ans-1": (ANSWER_RULE_2, ANSWER_RULE_2), "srt-1": (QT.SRT2_RULE_ID, QT.SRT2_RULE_ID)}
    return dict(swap.get(k, (k, v)) for k, v in RULE_VERSIONS.items())


def answer_rule_of(p: QanswerParams) -> str:
    return ANSWER_RULE_2 if p.answer_rule == ANSWER_RULE_2 else QA.ANSWER_RULE


QA_MEASURES = (
    "respgen.qanswer.counts",
    "respgen.qanswer.routes",
    "respgen.qanswer.rationale",
    "respgen.qanswer.claims",
    "respgen.qanswer.cost",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
    "respgen.sample",
    "respgen.extrapolated_full",
)
POSTCHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles", "messages.no_think",
    "qga.claims_clean", "qga.user_turn_rendered", "qga.answer_line_last", "qga.leak_passthrough",
    "split.no_registered_units", "record.lineage",
    "qa.claims_recheck", "qa.missing_share",
    "respgen.ledger_closed", "respgen.no_absolute_paths", "respgen.no_endpoint_secrets",
)  # fmt: skip
FILES = ("qanswer.json", "records", "calls")
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
#: 마지막 형식 사전 점검 결과(시작 전 검사가 같은 프로세스에서 남김)
PROBE: QV.Probe | None = None


# ═════════════════════════════ 입력 ═════════════════════════════


@dataclass
class QaLoaded:
    """selfrun.make_engine·make_student·engine_slots·run_chunks 가 읽는 칸(p·model·ckpt·student·student_ckpt·command)을 갖춘 입력 묶음 —
    model = 31B 생성기(입력 generator) · think_on = 생각 켬 · engine_max_new = think_max_new(srt-1 ②)."""

    p: QanswerParams
    items: F.Input
    model: F.Input
    student: F.Input
    chunks: list[F.Input]
    registry: F.Input
    verifier: F.Input
    evidence: list[F.Input] = field(default_factory=list)
    ihdr: dict[str, Any] = field(default_factory=dict)
    item_rows: list[dict[str, Any]] = field(default_factory=list)
    ckpt: dict[str, Any] = field(default_factory=dict)
    student_ckpt: dict[str, Any] = field(default_factory=dict)
    command: str = COMMAND
    think_on: bool = True

    @property
    def engine_max_new(self) -> int:
        return int(self.p.think_max_new)


def load(p: QanswerParams, out: Path) -> tuple[QaLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    found: list[F.Finding] = []
    s = p.limit is not None

    def one(role: str, ref: Any, want: str) -> F.Input | None:
        try:
            return F.load_input(out, role, ref.model_dump(), expect_type=want, consumer_is_sample=s)
        except F.Fail as e:
            found.extend(e.findings)
            return None

    items = one("items", p.items, ITEMS_TYPE)
    gen = one("generator", p.generator, "checkpoint_hf")
    stu = one("student", p.student, "checkpoint_hf")
    chunks = [one(f"chunks[{i}]", r, "source_chunks") for i, r in enumerate(p.chunks)]
    reg = one("registry", p.registry, "id_registry")
    ver = one("verifier", p.verifier, "verifier")
    ev = [one(f"evidence[{i}]", r, I.EVIDENCE_TYPE) for i, r in enumerate(p.evidence or [])]
    if found or None in (items, gen, stu, reg, ver) or None in chunks or None in ev:
        return None, found
    assert items and gen and stu and reg and ver
    L = QaLoaded(p, items, gen, stu, [c for c in chunks if c], reg, ver, [e for e in ev if e])
    try:
        L.ihdr = F.read_json(items.dir / "qverify.json")
        L.item_rows = list(F.iter_shards(items.dir / "records"))
        L.ckpt = F.read_json(gen.dir / "checkpoint.json")
        L.student_ckpt = F.read_json(stu.dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        found.append(
            F.Finding(
                "inputs.types", "input_invalid", f"입력 산출물의 내용 파일을 읽지 못합니다: {e}"
            )
        )
    return (None if found else L), found


def chunk_rows(L: QaLoaded) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for inp in L.chunks:
        rows.extend(F.iter_shards(inp.dir / "documents"))
    return rows


def evidence_want(L: QaLoaded) -> set[str]:
    return {
        str(a["doc_id"])
        for r in L.item_rows
        for a in ((r.get("meta") or {}).get("gen") or {}).get("evidence_attached") or []
    }


# ═════════════════════════════ 시작 전 검사 ═════════════════════════════


def validate(raw: dict[str, Any]) -> tuple[QanswerParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    mine = COMMAND_FIELDS[COMMAND]
    others = sorted(
        k for k in set(raw) - mine if any(k in v for c, v in COMMAND_FIELDS.items() if c != COMMAND)
    )
    if others:
        f.append(F.Finding("params.command_fit", "param_invalid",
                           f"qanswer 는 다른 명령 전용 파라미터 {others} 를 받지 않습니다(레시피 단계의 params_from_config 에서 뺍니다)"))  # fmt: skip
        raw = {k: v for k, v in raw.items() if k not in others}
    try:
        return QanswerParams.model_validate(raw), f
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


def params_findings(p: QanswerParams) -> list[F.Finding]:
    f: list[F.Finding] = []
    if p.profile.mode != "sft":
        f.append(F.Finding("params.profile", "param_invalid",
                           f"qanswer 는 SFT 용도만 받습니다(profile.mode = {p.profile.mode!r} — §35.5 · config qa.gen.sft)"))  # fmt: skip
    if not p.generator_name:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "generator_name(31B 응답 작성기 등록부 이름 — config qa.gen.generator)이 비어 있습니다"))  # fmt: skip
    if p.model is None:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "판정자 model 이 없습니다 — 레시피 단계의 each_model {list: qa.gen.verifiers, use: generator} 가 등록부 항목을 넣어야 합니다(풀이 주장 대조 §35.12 ④)"))  # fmt: skip
    else:
        bad = sorted(set(p.model.request_fields or {}) & SV.RESERVED_REQUEST_FIELDS)
        if bad:
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    f"판정자 {p.model.name} 의 request_fields 가 예약된 칸 {bad} 을 덮습니다",
                )
            )
    if len(set(p.verify.seeds)) != 2:
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                f"verify.seeds {p.verify.seeds} — 서로 다른 씨앗 둘이어야 합니다",
            )
        )
    if p.max_new > p.think_max_new:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"max_new {p.max_new}(보이는 답 글 상한)이 think_max_new {p.think_max_new}(생각 + 답 글 상한)보다 큽니다"))  # fmt: skip
    n = p.engine_max_model_len
    if n is not None and n < p.think_max_new + 1:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"engine_max_model_len {n} 이 think_max_new {p.think_max_new} + 프롬프트 1 보다 작습니다(srt-1 — §34.2 문맥 ①′)"))  # fmt: skip
    return f


def input_findings(L: QaLoaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    p, h = L.p, L.ihdr
    bad_mode = [
        r["id"]
        for r in L.item_rows
        if ((r.get("meta") or {}).get("qgen") or {}).get("mode") != "sft"
    ]
    if h.get("mode") != "sft" or bad_mode:
        f.append(F.Finding("inputs.items_mode_sft", "input_invalid",
                           f"검증 문답 머리 mode = {h.get('mode')!r}(기록 {len(bad_mode)}건이 sft 아님) — qanswer 는 SFT 용도 검증 산출만 받습니다(§35.5 — 한 문항은 한 용도에만)"))  # fmt: skip
    if (h.get("verifier") or {}).get("reference"):
        f.append(F.Finding("inputs.items_not_reference", "input_invalid",
                           f"검증 문답이 참고 비교 행(판정자 {(h.get('verifier') or {}).get('name')!r} — reference)입니다 — 참고 행 산출은 보고만이라 응답을 쓰지 않습니다(§35.11 ⑦)"))  # fmt: skip
    if (h.get("verifier") or {}).get("name") == QR.VOTE_NAME or h.get("method") == "teacher_vote":
        f.append(F.Finding("inputs.items_not_reference", "input_invalid",
                           "검증 문답이 검증 방식 대조 전용 산출(method = teacher_vote · 판정자 teacher_vote)입니다 — 대조 전용 산출은 참고 행과 같이 응답을 쓰지 않습니다"
                           "(§35.19) · items 입력을 method = blind2 로 검증한 산출로 바꿉니다"))  # fmt: skip
    if not (h.get("leak") or {}).get("list_content_id"):
        f.append(F.Finding("inputs.leak_passthrough", "input_invalid",
                           "검증 문답 머리 leak.list_content_id 가 없습니다 — 지문 차단 없이 만든 qgen 문항은 응답을 쓰지 않습니다(§35.13 표 — 전달 기록 = qverify 머리 값)"))  # fmt: skip
    for role, inps in (("chunks", L.chunks), ("registry", [L.registry])):
        want = sorted(str(x["content_id"]) for x in h.get("inputs") or [] if x.get("role") == role)
        got = sorted(c.content_id for c in inps)
        if want != got:
            f.append(F.Finding(f"inputs.{role}_same", "input_invalid",
                               f"검증 문답 머리의 {role} 입력 {len(want)}개와 이 run 의 {role} {len(got)}개가 다릅니다 — qverify 에 준 산출을 그대로 겁니다"))  # fmt: skip
    want_ev = evidence_want(L)
    if want_ev:
        have = QR.evidence_texts([e.dir for e in L.evidence], want_ev)
        miss = sorted(want_ev - set(have))
        if miss:
            f.append(F.Finding("inputs.evidence_found", "input_invalid",
                               f"검증 문답이 붙인 근거 문서 {len(miss)}개를 evidence 입력에서 찾지 못합니다(예 {miss[0]}) — 판정용 근거 원문을 지을 수 없습니다"))  # fmt: skip
    cids = [
        x.content_id
        for x in (L.items, L.model, L.student, *L.chunks, L.registry, L.verifier, *L.evidence)
    ]
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in (L.items, *L.chunks):
        why = F.rights_action_problem(inp, "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    e = p.generator_entry
    if not (bool(repo) and e.repo == repo and e.revision == rev):
        f.append(F.Finding("inputs.generator_entry", "rewriter_not_pair",
                           f"응답 작성기 {p.generator_name}(받은 체크포인트 repo {repo}, revision {rev})가 등록부 항목(repo {e.repo}, revision {e.revision})과 다릅니다 — "
                           "단계의 generator 입력을 그 모델의 반입 산출로 바꾸거나 generator_entry 를 같은 모델로 고칩니다"))  # fmt: skip
    f += CH.decl_findings(
        L.ckpt,
        e,
        [p.generator_name] if p.generator_name else [],
        p.prohibited_models,
        what="응답 작성",
    )
    th = (L.ckpt.get("declaration") or {}).get("thinking") or {}
    if th.get("off_method") != "template_kwarg" or not th.get("off_value"):
        f.append(F.Finding("model.instruct_declared", "model_declaration_missing",
                           f"체크포인트 선언 thinking = {dict(th)!r} — 생각 켬 응답(srt-1 ①)은 틀 인자로 켜는 선언(off_method = template_kwarg · off_value)이 필요합니다"))  # fmt: skip
    f += QR.student_findings(L)  # type: ignore[arg-type] — student_ckpt 칸만 읽음
    f += QG.env_findings(L, out)  # type: ignore[arg-type] — p.engine·ckpt·chunks 칸만 읽음
    return f


def precheck(raw: dict[str, Any], out: Path) -> list[F.Finding]:
    global PROBE
    PROBE = None
    p, f = validate(raw)
    if p is None:
        return f
    f += params_findings(p)
    L, lf = load(p, Path(out))
    f += lf
    if L is not None:
        f += input_findings(L, Path(out))
    if p.model is not None and not f:
        ep = [F.Finding(i, e, m) for i, e, m in SA.precheck(COMMAND)]
        f += ep
        if not ep:
            pr, pf = QV.probe(p, command=COMMAND)
            f += pf
            PROBE = pr
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════════ 조립(결정적 — 호출 장부만 읽음) ═════════════════════════════


class LedgerMissing(Exception):
    """사후 검사 — 조립이 부른 호출이 장부에 없음."""


@dataclass
class Item:
    rec: dict[str, Any]
    source: str
    p1: dict[str, Any] | None = None
    p2: dict[str, Any] | None = None
    v1: QT.Composed | None = None
    v2: QT.Composed | None = None
    route: str | None = None
    new: str | None = None
    row: dict[str, Any] | None = None  # 채택 차의 생성 줄
    sents: list[str] = field(default_factory=list)
    claim_row: dict[str, Any] | None = None
    claim_tries: int = 0
    claims: dict[str, Any] | None = None
    outcome: str | None = None
    reason: str | None = None
    tags: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return str(self.rec["id"])

    @property
    def answer_line(self) -> bool:
        """srw-split-1 — 사용자·응답 두 턴이고 응답 마지막 줄이 answer-line-1 로 뽑힘(검증 문답 SFT 기록은 모두 이 꼴 — 아니면 생성하지 않고 answer_failed)."""
        return SR.split_kind(self.rec) == "answer_line"

    @property
    def user(self) -> str:
        return str(self.rec["messages"][0]["content"])

    @property
    def form(self) -> str:
        return str(self.rec["meta"]["gen"]["form"])

    @property
    def accepted(self) -> bool:
        return self.outcome in ("pass", "pass_split")


def prompt2_of(rec: Mapping[str, Any]) -> str:
    """2차 srw-prompt-2 답 줄 꼴(§35.12 ② — [정답] = 답 줄의 답 · [참고 풀이] 없음 · [근거] = 정답 근거 원문 문장 · 머리 = 근거 숨은 꼴)."""
    user, asst = SR.turns(rec)  # type: ignore[misc]
    sent = str(rec["meta"]["gen"]["answer"]["sentence"])
    return SR.prompt_answer(user, SR.answer_ref(asst), sent, "none")


def source_of(
    rec: Mapping[str, Any], chunks: Mapping[str, Mapping[str, Any]], evidence: Mapping[str, str]
) -> str:
    """판정용 근거 원문 — qverify 와 같은 꼴(청크 글 + 붙인 근거 「[참조 조문 — 같은 문서]」)."""
    g = rec["meta"]["gen"]
    ch = chunks[str(g["unit_id"])]
    ev = "".join(
        "\n\n[참조 조문 — 같은 문서]\n" + evidence.get(str(a["doc_id"]), "")[a["start"] : a["end"]]
        for a in g.get("evidence_attached") or []
    )
    return str(ch["text"]) + ev


class Builder:
    """qanswer 조립 — 실행(생성 = 31B 덩이 · 대조 = 끝점)과 사후 검사(둘 다 = 장부)가 같은 단계 함수를 부름."""

    def __init__(self, p: QanswerParams, rows: Sequence[dict[str, Any]], chunks: Mapping[str, dict[str, Any]], evidence: Mapping[str, str], *,
                 structured: str, input_sample: bool = False) -> None:  # fmt: skip
        self.p = p
        self.structured = structured
        live = sorted(rows, key=lambda r: r["id"])
        self.units_in = len(live)
        if p.limit is not None and not input_sample:
            keep = {
                r["id"]
                for r in sorted(live, key=lambda r: (G.sha(f"qa:{p.seed}:{r['id']}"), r["id"]))[
                    : p.limit
                ]
            }
            live = [r for r in live if r["id"] in keep]
        self.items = [Item(r, source_of(r, chunks, evidence)) for r in live]
        self.by_id = {it.id: it for it in self.items}

    # ── ② ③ 생성 ──
    def gen_items(self) -> list[dict[str, Any]]:
        """덩이 일감 {id, rec, prompt(1차 — 사용자 턴 그대로), prompt2(2차 — srw-prompt-2)} — id 순."""
        return [
            {
                "id": it.id,
                "rec": it.rec,
                "prompt": SR.prompt_rejection(it.user),
                "prompt2": prompt2_of(it.rec),
            }
            for it in self.items
            if it.answer_line
        ]

    def judge(self, it: Item, row: Mapping[str, Any], stage: int) -> QT.Composed:
        return QT.judge(
            it.rec, row, stage, max_new=self.p.max_new, seq_len=self.p.seq_len, rule=self.p.srt_rule
        )

    def decide_gen(self, gens: Mapping[str, Mapping[str, Any]]) -> None:
        """생성 줄(장부) → 경로. gens = 장부 줄 id → 줄. 1차가 떨어진 기록은 2차 줄이 있어야 함(없으면 LedgerMissing)."""
        for it in self.items:
            if not it.answer_line:
                it.outcome, it.reason = "dropped", "answer_failed"
                it.tags.append(NOT_ANSWER_LINE_TAG)
                continue
            r1 = gens.get(f"gen:{it.id}:p1")
            if r1 is None:
                raise LedgerMissing(f"gen:{it.id}:p1")
            it.p1 = dict(r1)
            it.v1 = self.judge(it, it.p1, 1)
            if it.v1.reason is None:
                it.route, it.new, it.row = "teacher_correct", it.v1.new, it.p1
                continue
            r2 = gens.get(f"gen:{it.id}:p2")
            if r2 is None:
                raise LedgerMissing(f"gen:{it.id}:p2")
            it.p2 = dict(r2)
            it.v2 = self.judge(it, it.p2, 2)
            if it.v2.reason is None:
                it.route, it.new, it.row = "rewritten_with_answer", it.v2.new, it.p2
            else:
                it.outcome, it.reason = "dropped", "answer_failed"
                it.tags += [f"qa:p1:{it.v1.reason}", f"qa:p2:{it.v2.reason}"]
        for it in self.items:
            if it.route is not None:
                it.tags.append(f"route:{it.route}")
                it.sents = QA.sentences(SR.rationale_text(str(it.new), "answer_line"))

    # ── ④ 풀이 주장 대조 ──
    def _req(self, it: Item, attempt: int) -> QV.Req:
        seed = int(self.p.verify.seeds[0]) + QV.RETRY_SEED_STEP * (attempt - 1)
        return QV.Req(
            f"claim:{it.id}#{attempt}",
            "claim",
            it.id,
            attempt,
            seed,
            QA.prompt(it.sents, it.source),
        )

    def claim_targets(self) -> list[Item]:
        return [it for it in self.items if it.route is not None and it.sents]

    def parse_claims(
        self, it: Item, row: Mapping[str, Any]
    ) -> tuple[str | None, list[dict[str, Any]]]:
        """(결측 꼴 | None, 번호 순 판정). 번호가 빠지거나 겹치거나 라벨이 닫힌 목록 밖이면 결측 form."""
        st = row.get("status")
        if st != "ok":
            return ("length" if st == "length" else "connect" if st == "connect" else "empty"), []
        v = QV.parse_payload(row, self.structured, pack=QA)
        if v is None:
            return "form", []
        got: dict[int, dict[str, Any]] = {}
        for x in v.get("items") or []:
            if not isinstance(x, Mapping):
                return "form", []
            try:
                k = int(str(x.get("sentence") or "").strip().rstrip("."))
            except ValueError:
                return "form", []
            lab = str(x.get("label") or "").strip()
            if k in got or lab not in QA.LABELS:
                return "form", []
            got[k] = {"label": lab, "quote": str(x.get("quote") or "")}
        if sorted(got) != list(range(1, len(it.sents) + 1)):
            return "form", []
        return None, [got[k] for k in sorted(got)]

    def stage_claims(self, fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]]) -> None:
        """첫 시도 + 결측이면 다음 씨앗으로 missing_retry 번(§35.11 ⑤ 그대로)."""
        pend = self.claim_targets()
        for r in range(1, int(self.p.verify.missing_retry) + 2):
            if not pend:
                break
            reqs = [self._req(it, r) for it in pend]
            got = fetch("claim" if r == 1 else f"claim.r{r - 1}", reqs)
            nxt = []
            for it, rq in zip(pend, reqs, strict=True):
                row = got.get(rq.id)
                if row is None:
                    raise LedgerMissing(rq.id)
                it.claim_row, it.claim_tries = dict(row), r
                if self.parse_claims(it, row)[0] is not None:
                    nxt.append(it)
            pend = nxt

    def decide_claims(self) -> None:
        for it in self.items:
            if it.route is None:
                continue
            if not it.sents:  # 풀이 0 — 대조 없이 통과(풀이 몫에만 셈 §35.12 ④)
                it.claims = {
                    "n": 0,
                    "supported": 0,
                    "no_claim": 0,
                    "contradicted": 0,
                    "not_in_source": 0,
                    "quote_mismatch": 0,
                }
                it.outcome = str(it.rec["meta"]["qgen"]["verify"]["outcome"])
                it.tags.append("claims:none")
                continue
            assert it.claim_row is not None
            miss, labs = self.parse_claims(it, it.claim_row)
            if miss is not None:
                it.outcome, it.claims = "verify_missing", None
                it.tags.append(f"claims:missing:{miss}")
                continue
            c = Counter()
            for x in labs:
                lab = x["label"]
                if lab == "supported" and not (
                    len(P.fold(x["quote"])) >= QA.QUOTE_MIN and P.contains(it.source, x["quote"])
                ):
                    lab = "not_in_source"
                    c["quote_mismatch"] += 1
                c[lab] += 1
            it.claims = {
                "n": len(labs),
                **{k: c.get(k, 0) for k in QA.LABELS},
                "quote_mismatch": c.get("quote_mismatch", 0),
            }
            cause = (
                "claim_contradicted"
                if c.get("contradicted")
                else "claim_unsupported"
                if c.get("not_in_source", 0)
                > c.get(
                    "quote_mismatch", 0
                )  # 모델이 not_in_source 로 판정한 문장(인용 불일치로 바꾼 것 밖)
                else "cite_mismatch"
                if c.get("quote_mismatch")
                else None
            )
            if cause is not None:
                # 21판 §35.14 〔131908Z ③ · 132137Z ②〕 — 처분 사유는 answer_failed 하나 · 원인은 대조한 시도의 꼬리표(2차 경로면 1차 원인도 함께)
                k = 1 if it.route == "teacher_correct" else 2
                it.outcome, it.reason = "dropped", "answer_failed"
                if k == 2 and it.v1 is not None and it.v1.reason is not None:
                    it.tags.append(f"qa:p1:{it.v1.reason}")
                it.tags.append(f"qa:p{k}:{cause}")
            else:
                it.outcome = str(it.rec["meta"]["qgen"]["verify"]["outcome"])


def drive(
    B: Builder,
    gens: Mapping[str, Mapping[str, Any]],
    fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]],
) -> None:
    """단계 순서 하나 — 생성 줄로 경로 → 풀이 주장 대조(결측 다시) → 처분. 실행과 사후 검사가 같은 순서로 부름."""
    B.decide_gen(gens)
    B.stage_claims(fetch)
    B.decide_claims()


# ═════════════════════════════ 31B 생성(덩이 — selfrun.run_chunks) ═════════════════════════════


def _gen_pass(
    e: Any, p: QanswerParams, gen: list[dict[str, Any]], key: str, stage: int
) -> dict[str, dict[str, Any]]:
    """한 차 — 렌더(생각 켬 틀) → 문맥 상한(엔진 문맥 − think_max_new — srt-1 §34.2)을 넘으면 prompt_too_long(보내지 않음 · 셈) → batch 단위 탐욕 1회."""
    res: dict[str, dict[str, Any]] = {}
    ids = e.render_ids([[{"role": "user", "content": it[key]}] for it in gen])
    limit = e.max_model_len() - int(p.think_max_new)
    ready: list[tuple[dict[str, Any], list[int]]] = []
    for it, x in zip(gen, ids, strict=True):
        res[it["id"]] = {"id": f"gen:{it['id']}:p{stage}", "kind": "gen", "unit": it["id"], "pass": stage,
                         "prompt_sha256": SR.sha(it[key]), "prompt_tokens": len(x)}  # fmt: skip
        if len(x) > limit:
            res[it["id"]]["skipped"] = "prompt_too_long"
        else:
            ready.append((it, x))
    for a in range(0, len(ready), p.batch):
        part = ready[a : a + p.batch]
        for (it, _x), o in zip(
            part, e.generate_ids([(it["id"], x) for it, x in part]), strict=True
        ):
            res[it["id"]].update(SRUN._gen_row(o))  # noqa: SLF001 — 같은 도구의 생성 줄 꼴
    return res


def unit_of(it: Mapping[str, Any]) -> str:
    """덩이 열쇠 — 문항의 원 청크 id(§35.21 「qanswer 는 문항의 원 청크」 · meta.gen.unit_id) — 원 청크를 num_engines 묶음에 균등 분할(SRUN.partition_keys)."""
    return str(it["rec"]["meta"]["gen"]["unit_id"])


def cost_tap(event: str, rows: list[dict[str, Any]] | None) -> None:
    """덩이 사건 → 실행 기록 비용 줄(rg-runcost-1). 줄 = 문항마다 {id, p1?, p2?} — 생성 호출은 p1·p2 칸."""
    gens = [x[k] for x in rows or [] for k in ("p1", "p2") if isinstance(x.get(k), dict)]
    {
        "resumed": lambda: RC.ATTEMPT.gen_resumed(gens),
        "dispatch": RC.ATTEMPT.gen_dispatch,
        "returned": lambda: RC.ATTEMPT.gen_returned(gens),
        "recorded": RC.ATTEMPT.gen_recorded,
    }[event]()


def make_work(p: QanswerParams) -> Callable[[Any, list[dict[str, Any]]], list[dict[str, Any]]]:
    def work(e: Any, chunk: list[dict[str, Any]]) -> list[dict[str, Any]]:
        r1 = _gen_pass(e, p, chunk, "prompt", 1)
        QT.annotate(
            [(it["rec"], r1[it["id"]], 1) for it in chunk],
            max_new=p.max_new,
            count=e.count_many,
            chat_lens=e.chat_lens,
            rule=p.srt_rule,
        )
        g2 = [
            it
            for it in chunk
            if QT.judge(
                it["rec"], r1[it["id"]], 1, max_new=p.max_new, seq_len=p.seq_len, rule=p.srt_rule
            ).reason
            is not None
        ]
        r2 = _gen_pass(e, p, g2, "prompt2", 2) if g2 else {}
        QT.annotate(
            [(it["rec"], r2[it["id"]], 2) for it in g2],
            max_new=p.max_new,
            count=e.count_many,
            chat_lens=e.chat_lens,
            rule=p.srt_rule,
        )
        return [
            {"id": it["id"], "p1": r1[it["id"]], **({"p2": r2[it["id"]]} if it["id"] in r2 else {})}
            for it in chunk
        ]

    return work


# ═════════════════════════════ 산출 ═════════════════════════════


def use_of(L: QaLoaded) -> str:
    return str(L.ihdr.get("use") or "train")


def input_list(L: QaLoaded) -> list[dict[str, str]]:
    xs = [("items", L.items), ("generator", L.model), ("student", L.student)] + [
        ("chunks", c) for c in L.chunks
    ]
    xs += [("registry", L.registry), ("verifier", L.verifier)] + [
        ("evidence", e) for e in L.evidence
    ]
    return [{"role": r, "content_id": i.content_id} for r, i in xs]


def parents_of(L: QaLoaded) -> list[dict[str, str]]:
    return ([{"role": "items", "content_id": L.items.content_id}] + [{"role": "chunks", "content_id": c.content_id} for c in L.chunks]
            + [{"role": "registry", "content_id": L.registry.content_id}, {"role": "generator", "content_id": L.model.content_id},
               {"role": "student", "content_id": L.student.content_id}])  # fmt: skip


def gen_identity(L: QaLoaded) -> dict[str, Any]:
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    e = L.p.generator_entry
    match = bool(repo) and e.repo == repo and e.revision == rev
    return {
        "name": L.p.generator_name if match else None,
        "repo": repo,
        "revision": rev,
        "content_id": L.model.content_id,
    }


def student_identity(L: QaLoaded) -> dict[str, Any]:
    return {"name": L.student.name, "content_id": L.student.content_id}


def record_of(
    it: Item,
    *,
    model: Mapping[str, Any],
    student: Mapping[str, Any],
    leak_cid: str | None,
    rule_version: str = QA.ANSWER_RULE,
) -> dict[str, Any]:
    """§35.14 qgen_sft_jsonl 기록 — 사용자 턴·meta.qa 는 검증 문답 그대로 · 새 assistant · meta.task·exposure_key·qgen{…, answer, leak_list_passthrough}.
    〔R-qg3 보고〕 meta.gen 은 검증 문답 그대로 옮김(record 문자열 밖 — 용도 간 겹침 qv-xmode-1 의 사실 열쇠 재료 meta.gen.answer.sentence, §35.13 ①′)."""
    r = it.rec
    meta = r["meta"]
    g, q = meta["gen"], meta["qgen"]
    form = str(g["form"])
    row = it.row or {}
    assert it.new is not None and it.claims is not None
    return {
        "id": it.id,
        "task_name": r["task_name"],
        "messages": [copy.deepcopy(r["messages"][0]), {"role": "assistant", "content": it.new}],
        "meta": {
            "source": meta.get("source"), "source_doc_id": meta.get("source_doc_id"), "unit_key": meta.get("unit_key"),
            "group_id": meta.get("group_id"), "split": meta.get("split"), "rule_version": rule_version, "qa": copy.deepcopy(meta["qa"]),
            "task": {"family": FAMILY, "form": form, "share_tags": [G.SHARE_GROUP[form]] if form in G.SHARE_GROUP else [], "chance": q.get("chance")},
            "exposure_key": f"{meta.get('source_doc_id')}#{meta.get('unit_key') or ''}",
            "gen": copy.deepcopy(g),
            "qgen": {
                "mode": "sft", "slot_id": q["slot_id"], "form": form, "key_kind": q["key_kind"], "fact_id": g["fact_id"],
                "verify": {"outcome": q["verify"]["outcome"]}, "tags": sorted(set(q.get("tags") or []) | set(it.tags)),
                "answer": {"route": it.route, "think": {"thought_tokens": row.get("thought_tokens"), "response_tokens": row.get("resp_tokens")},
                           "claims": {"n": it.claims["n"], "supported": it.claims["supported"], "no_claim": it.claims["no_claim"]},
                           "model": dict(model), "student": dict(student)},
                "leak_list_passthrough": {"input_list_content_id": leak_cid, "checked_here": False},
            },
        },
    }  # fmt: skip


def prior_cost(L: QaLoaded, out: Path) -> dict[str, Any]:
    """앞 단계 own(§35.15 — 남의 cumulative 를 다시 더하지 않음): qverify 머리 cost.own + 그 부모 qgen 의 own(qgen.json — 없으면 qverify measure 의 parent_qgen_own)."""
    vown = dict(((L.ihdr.get("cost") or {}).get("own")) or {})
    cands = (L.ihdr.get("cands") or {}).get("content_id")
    qd = F.find_artifact(Path(out), str(cands)) if cands else None
    if qd is not None and (qd / "qgen.json").is_file():
        qc = QR.qgen_cost(qd, F.read_json(qd / "qgen.json"))
    else:
        vm = L.items.measures().get("respgen.qverify.cost") or {}
        po = dict(vm.get("parent_qgen_own") or {})
        qc = {
            "own": {k: v for k, v in po.items() if k != "gpu_seconds"},
            "gpu_seconds": po.get("gpu_seconds"),
        }
    vm = L.items.measures().get("respgen.qverify.cost") or {}
    return {"qgen_own": dict(qc["own"]), "qgen_gpu_seconds": qc["gpu_seconds"], "qverify_own": vown,
            "qverify_gpu_seconds": ((vm.get("own") or {}).get("gpu_seconds"))}  # fmt: skip


def outputs(B: Builder, L: QaLoaded, calls: Mapping[str, Mapping[str, Any]], *, served: Mapping[str, Any] | None, structured: str,
            engine: Mapping[str, Any], prior: Mapping[str, Any]) -> dict[str, Any]:  # fmt: skip
    """(기록 줄, 호출 장부 줄, qanswer.json 머리, 처분 줄) — 내용 파일의 재료(결정적 — 장부·입력만 읽음)."""
    p = B.p
    leak_cid = (L.ihdr.get("leak") or {}).get("list_content_id")
    mid, sid = gen_identity(L), student_identity(L)
    recs = sorted(
        (
            record_of(it, model=mid, student=sid, leak_cid=leak_cid, rule_version=answer_rule_of(p))
            for it in B.items
            if it.accepted
        ),
        key=lambda r: r["id"],
    )
    oc = Counter(str(it.outcome) for it in B.items)
    dr = Counter(str(it.reason) for it in B.items if it.outcome == "dropped")
    rows = sorted((dict(x) for x in calls.values()), key=lambda r: r["id"])
    gens = [x for x in rows if x.get("kind") == "gen"]
    vrows = [x for x in rows if x.get("kind") != "gen"]
    us = [x.get("usage") or {} for x in vrows]
    rt = [u.get("reasoning_tokens") for u in us if u.get("reasoning_tokens") is not None]
    sent = [x for x in gens if not x.get("skipped")]
    own = {"gen_calls": len(sent), "gen_tokens": {"in": sum(int(x.get("prompt_tokens") or 0) for x in sent), "out": sum(int(x.get("n_tokens") or 0) for x in sent)},
           "verify_calls": len(vrows),
           "verify_tokens": {"in": sum(int(u.get("prompt_tokens") or 0) for u in us), "out": sum(int(u.get("completion_tokens") or 0) for u in us),
                             "reasoning": sum(int(x) for x in rt) if rt else None}}  # fmt: skip
    qo, vo = prior["qgen_own"], prior["qverify_own"]
    cum = {"gen_calls": int(qo.get("gen_calls") or 0) + int(vo.get("gen_calls") or 0) + own["gen_calls"],
           "verify_calls": int(qo.get("verify_calls") or 0) + int(vo.get("verify_calls") or 0) + own["verify_calls"]}  # fmt: skip
    acc = [it for it in B.items if it.accepted]
    stok = sum(int((it.row or {}).get("train_tokens") or 0) for it in acc)
    rc = Counter(str(it.route) for it in acc)
    header = {
        "command": COMMAND, "mode": "sft", "rule_versions": rule_versions(p), "prompt_pack_sha256": QA.pack_sha256(),
        "render": {"id": QP.RENDER_ID, "sha256": QA.render_sha256()}, "srt": dict(QT.const_versions(p.srt_rule)),
        "profile": p.profile.model_dump(mode="json"), "verify": p.verify.model_dump(mode="json"), "inputs": input_list(L), "use": use_of(L),
        "items": {"content_id": L.items.content_id, "in": B.units_in, "taken": len(B.items), "verifier": (L.ihdr.get("verifier") or {}).get("name")},
        "generator": mid, "student": sid, "engine": dict(engine),
        "verifier": {"name": p.model.name if p.model is not None else None, "repo": p.model.repo if p.model is not None else None,
                     "served": dict(served) if served else None, "structured": structured},
        "counts": {"in": len(B.items), "pass": oc.get("pass", 0), "pass_split": oc.get("pass_split", 0), "verify_missing": oc.get("verify_missing", 0),
                   "dropped": {k: dr.get(k, 0) for k in QA_DROP_REASONS}},
        "routes": {r: rc.get(r, 0) for r in ROUTES},
        "leak_list_passthrough": {"input_list_content_id": leak_cid, "checked_here": False},
        "cost": {"own": own, "cumulative": cum, "prior": {"qgen": dict(qo), "qverify": dict(vo)}, "accepted": {"records": len(recs), "student_tokens": stok},
                 "gpu_seconds_at": "measure respgen.qanswer.cost(기계 값 — 내용 밖)"},
    }  # fmt: skip
    outcomes = [{"id": it.id, "status": it.outcome, **({"reason": it.reason} if it.outcome == "dropped" else {}), "tags": sorted(set(it.tags))}
                for it in sorted(B.items, key=lambda x: x.id)]  # fmt: skip
    return {"records": recs, "calls": rows, "header": header, "outcomes": outcomes}


def _q(xs: Sequence[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))], 6)


def measures(B: Builder, o: Mapping[str, Any], cost_m: Mapping[str, Any]) -> dict[str, Any]:
    p = B.p
    items = B.items
    h = o["header"]["counts"]
    by_form: dict[str, dict[str, int]] = {}
    for it in items:
        x = by_form.setdefault(it.form, {"in": 0, "accepted": 0, "dropped": 0, "verify_missing": 0})
        x["in"] += 1
        x[
            "accepted"
            if it.accepted
            else "dropped"
            if it.outcome == "dropped"
            else "verify_missing"
        ] += 1
    f1 = Counter(
        str(it.v1.reason) for it in items if it.v1 is not None and it.v1.reason is not None
    )
    f2 = Counter(
        str(it.v2.reason) for it in items if it.v2 is not None and it.v2.reason is not None
    )
    flags: Counter[str] = Counter()
    targets = 0
    for it in items:
        for v, r in ((it.v1, it.p1), (it.v2, it.p2)):
            if v is None or r is None:
                continue
            if not r.get("skipped"):
                targets += 1
            for fl in v.flags:
                flags[fl] += 1
    counts = {"in": h["in"], "accepted": h["pass"] + h["pass_split"],
              "dispositions": {"pass": h["pass"], "pass_split": h["pass_split"], "dropped": sum(h["dropped"].values()), "verify_missing": h["verify_missing"]},
              "dropped": dict(h["dropped"]), "by_form": dict(sorted(by_form.items())),
              "pass1_failed": {k: f1.get(k, 0) for k in PASS_REASONS}, "pass2_failed": {k: f2.get(k, 0) for k in PASS_REASONS},
              "think": {"rule": p.srt_rule, "targets": targets, "thought_empty": flags.get("thought_empty", 0), "multi_channel": flags.get("multi_channel", 0),
                        "special_left": flags.get("special_left", 0), "truncated": flags.get("truncated", 0),
                        "too_long_response": flags.get("too_long_response", 0)}}  # fmt: skip
    if (
        p.srt_rule == QT.SRT2_RULE_ID
    ):  # §34.13 ⑥ — qanswer 는 지금 measure 에 같은 diag 하위 칸만(qa-ans-2 일 때 · 판정 아님)
        counts["think"]["diag"] = think_diag_measure(items)
    routes: dict[str, Any] = {}
    rsn_by: dict[str, Any] = {}
    for rt in ROUTES:
        tgt = [
            it
            for it in items
            if (it.p1 is not None if rt == "teacher_correct" else it.p2 is not None)
        ]
        gen_ok = [it for it in items if it.route == rt]
        acc = [it for it in gen_ok if it.accepted]
        rs = [int((it.row or {}).get("rsn_tokens") or 0) for it in acc]
        th = [int((it.row or {}).get("thought_tokens") or 0) for it in acc]
        rp = [int((it.row or {}).get("resp_tokens") or 0) for it in acc]
        routes[rt] = {"targets": len(tgt), "generated": len(gen_ok), "claim_dropped": sum(1 for it in gen_ok if it.outcome == "dropped"),
                      "verify_missing": sum(1 for it in gen_ok if it.outcome == "verify_missing"), "accepted": len(acc),
                      "accept_share": round(len(acc) / len(tgt), 6) if tgt else None,
                      "rationale_share_ge32": round(sum(1 for x in rs if x >= 32) / len(rs), 6) if rs else None,
                      "thought_tokens": {"p50": _q(th, 0.5), "p90": _q(th, 0.9)}, "response_tokens": {"p50": _q(rp, 0.5), "p90": _q(rp, 0.9)}}  # fmt: skip
        rsn_by[rt] = SRUN._rsn_cell(rs)  # noqa: SLF001 — rsn-1 한 칸(같은 도구)
    acc_all = [it for it in items if it.accepted]
    rationale = {"rule": K.RSN_RULE_ID, "answer_line": SRUN._rsn_cell([int((it.row or {}).get("rsn_tokens") or 0) for it in acc_all]),  # noqa: SLF001
                 "by_route": rsn_by, "denominator": "채택 기록(답 줄 기록 전부 — SFT qgen 기록은 모두 답 줄)"}  # fmt: skip
    cl: Counter[str] = Counter()
    resp = 0
    for it in items:
        if it.claims is None:
            continue
        resp += 1
        for k in (*QA.LABELS, "quote_mismatch"):
            cl[k] += int(it.claims.get(k) or 0)
        cl["sentences"] += int(it.claims["n"])
    vrows = [x for x in o["calls"] if x.get("kind") == "claim"]
    miss: Counter[str] = Counter(
        str(x.get("status")) for x in vrows if x.get("status") in ("length", "empty", "connect")
    )
    fm = sum(
        1
        for x in vrows
        if x.get("status") == "ok" and QV.parse_payload(x, B.structured, pack=QA) is None
    )
    bad_shape = sum(1 for it in items if any(t.startswith("claims:missing:form") for t in it.tags))
    claims = {"rule": QA.CLAIM_RULE, "responses": resp, "sentences": cl.get("sentences", 0), **{k: cl.get(k, 0) for k in QA.LABELS},
              "quote_mismatch": cl.get("quote_mismatch", 0), "no_rationale": sum(1 for it in items if "claims:none" in it.tags),
              "dropped": {cz: sum(1 for it in items if it.outcome == "dropped" and any(t.endswith(":" + cz) and t.startswith("qa:p") for t in it.tags))
                          for cz in CLAIM_CAUSES},
              "missing": {"calls": len(vrows), "length": miss.get("length", 0), "empty": miss.get("empty", 0), "form": fm, "connect": miss.get("connect", 0),
                          "label_shape": bad_shape, "retried": sum(1 for x in vrows if int(x.get("attempt") or 1) > 1), "final_missing": h["verify_missing"],
                          "share": round(h["verify_missing"] / h["in"], 6) if h["in"] else None, "max_share": p.verify.missing_max_share}}  # fmt: skip
    return {"respgen.qanswer.counts": counts, "respgen.qanswer.routes": routes, "respgen.qanswer.rationale": rationale,
            "respgen.qanswer.claims": claims, "respgen.qanswer.cost": dict(cost_m)}  # fmt: skip


def think_diag_measure(items: Sequence[Item]) -> dict[str, Any]:
    """srt-2 진단 셈(§34.13 ⑥ — selfrun.ThinkTally 의 diag 와 같은 꼴 · 경로 = qanswer 둘)."""
    dg: dict[str, Any] = {"v3": 0, "by_group": dict.fromkeys(K.SRW_CITE_GROUPS, 0), "lang_low": 0, "special": 0,
                          "thoughts": {"all": 0, "with_letters": 0}, "stage": dict.fromkeys(SRUN.SRT2_DIAG_STAGES, 0)}  # fmt: skip
    for it in items:
        for v, r in ((it.v1, it.p1), (it.v2, it.p2)):
            if v is None or r is None:
                continue
            if v.stage is not None and str(v.stage) in dg["stage"]:
                dg["stage"][str(v.stage)] += 1
            t = QT.thought_diag(it.rec, r)
            if t is None:
                continue
            dg["thoughts"]["all"] += 1
            dg["thoughts"]["with_letters"] += int(t["lang_low"] is not None)
            dg["v3"] += int(bool(t["v3"]))
            for g in t["v3"]:
                dg["by_group"][g] = dg["by_group"].get(g, 0) + 1
            dg["lang_low"] += int(bool(t["lang_low"]))
            dg["special"] += int(bool(t["special"]))
    rsn = {
        rt: [
            int((it.row or {}).get("rsn_tokens") or 0)
            for it in items
            if it.route == rt and it.accepted
        ]
        for rt in ROUTES
    }
    return {"thought_v3_hits": {"n": dg["v3"], "by_group": dg["by_group"]}, "thought_lang_low": dg["lang_low"],
            "thought_special": dg["special"], "thoughts": dg["thoughts"],
            "a_rationale_tokens": {rt: {"p50": _q(xs, 0.5), "p90": _q(xs, 0.9)} for rt, xs in rsn.items()},
            "by_reason_stage": dg["stage"]}  # fmt: skip


def cost_measure(o: Mapping[str, Any], prior: Mapping[str, Any], gpu_own: float) -> dict[str, Any]:
    """§35.15 cost — own(이 단계에서 더해진 것만 — 31B 응답 작성 + 주장 대조) · cumulative(qgen own + qverify own + 자기 own) · 채택 단가."""
    c = o["header"]["cost"]
    own = {"gpu_seconds": round(float(gpu_own), 3), **c["own"]}
    gq, gv = prior.get("qgen_gpu_seconds"), prior.get("qverify_gpu_seconds")
    cum = {"gpu_seconds": (round(float(gq) + float(gv or 0.0) + float(gpu_own), 3) if gq is not None else None),
           "gen_calls": c["cumulative"]["gen_calls"], "verify_calls": c["cumulative"]["verify_calls"]}  # fmt: skip
    acc = c["accepted"]
    pend = not acc["records"] or not acc["student_tokens"]
    per_rec = (
        None
        if not acc["records"]
        else {
            k: (round(float(v) / acc["records"], 9) if v is not None else None)
            for k, v in cum.items()
        }
    )
    per_tok = (
        None
        if pend
        else {
            k: (round(float(v) / acc["student_tokens"], 12) if v is not None else None)
            for k, v in cum.items()
        }
    )
    return {"own": own, "cumulative": cum, "prior": {"qgen_own": {**dict(prior["qgen_own"]), "gpu_seconds": gq},
                                                     "qverify_own": {**dict(prior["qverify_own"]), "gpu_seconds": gv}},
            "accepted": dict(acc), "per_accepted_record": per_rec, "per_accepted_token": per_tok, "rate_pending": pend}  # fmt: skip


def report_doc(
    B: Builder, o: Mapping[str, Any], meas: Mapping[str, Any], rec_cid: str
) -> dict[str, Any]:
    """qa_report report.json(§35.14 — 글 없음) + 감사 표본 qa-audit-1(SFT 투입 승인 모집단 = 이 산출 — §35.16 4′ ② · ⑦ 경로별)."""
    p = B.p
    acc = [it.id for it in B.items if it.accepted]
    split = [
        it.id
        for it in B.items
        if it.accepted and "blind_split" in (it.rec["meta"]["qgen"].get("tags") or [])
    ]
    dropped = [(it.id, str(it.reason)) for it in B.items if it.outcome == "dropped"]
    audit = A.draw(accepted=acc, split_tagged=split, dropped=dropped,
                   seed=p.audit_seed, n=p.audit_n)  # fmt: skip
    audit["population"]["content_id"] = rec_cid
    route = {it.id: str(it.route) for it in B.items if it.accepted}
    audit["layers"]["A"]["by_route"] = A.by_route(audit["layers"]["A"]["ids"], route, ROUTES)
    m = meas
    c = o["header"]["cost"]["own"]
    cm = m["respgen.qanswer.counts"]
    per = Counter(str(it.rec["meta"]["gen"]["unit_id"]) for it in B.items if it.accepted)
    chunks = sorted({str(it.rec["meta"]["gen"]["unit_id"]) for it in B.items})
    xs = [per.get(x, 0) for x in chunks]
    by_src: dict[str, dict[str, int]] = {}
    for it in B.items:
        x = by_src.setdefault(str(it.rec["meta"].get("source")), {"in": 0, "accepted": 0})
        x["in"] += 1
        x["accepted"] += int(it.accepted)
    return {
        "command": COMMAND, "mode": "sft", "counts": cm, "by_form": cm["by_form"], "by_source": dict(sorted(by_src.items())),
        "by_chunk_summary": {"chunks": len(chunks), "zero_share": round(sum(1 for x in xs if not x) / len(xs), 6) if xs else None,
                             "accepted_per_chunk": {"p10": _q(xs, 0.1), "p50": _q(xs, 0.5), "p90": _q(xs, 0.9)}},
        "dispositions": cm["dispositions"], "missing": m["respgen.qanswer.claims"]["missing"],
        "leak": dict(o["header"]["leak_list_passthrough"]), "routes": m["respgen.qanswer.routes"],
        "cost": {"calls": c["gen_calls"] + c["verify_calls"], "tokens_in": c["gen_tokens"]["in"] + c["verify_tokens"]["in"],
                 "tokens_out": c["gen_tokens"]["out"] + c["verify_tokens"]["out"], "gpu_seconds": None,
                 "gpu_seconds_at": "measure respgen.qanswer.cost.own.gpu_seconds(기계 값 — 내용 밖)"},
        "rule_versions": rule_versions(p), "records_content_id": rec_cid, "parent_content_id": o["header"]["items"]["content_id"], "audit": audit,
    }  # fmt: skip


def body_for(
    p: QanswerParams, role: str, parents_in_run: Mapping[str, str] | None = None
) -> dict[str, Any]:
    params = p.model_dump(mode="json")
    if params.get("evidence", "x") is None:
        params.pop("evidence")
    if params.get("engine_max_model_len", "x") is None:
        params.pop("engine_max_model_len")
    if (
        params.get("answer_rule", "x") is None
    ):  # §34.13 ⑧ — null(qa-ans-1)은 본문에서 빠짐(기존 run 열쇠·바이트 불변)
        params.pop("answer_rule")
    b = F.resolved_body(role=role, command=COMMAND, params=params, cache_ignore=CACHE_IGNORE)
    b["parents_in_run"] = dict(parents_in_run or {})
    return b


CACHE_IGNORE = CACHE_IGNORE_QG  # 〔D2-1136〕 num_engines 는 실행 열쇠·본문 안(덩이 구성 — §35.21)


def engine_versions(p: QanswerParams) -> dict[str, str]:
    v = dict(I.engine_versions(p))  # type: ignore[arg-type] — engine·batch·seed·student 칸만 읽음
    v["openai_http"] = SV.CLIENT_VERSION
    return v


def derivation_key(body: Mapping[str, Any], parents: list[dict[str, str]], p: QanswerParams) -> str:
    """실행 열쇠(§35.20) — 입력 content_id(부모 + 제어 입력은 본문 params 의 참조) + 파라미터 + 규칙 상수(소스 digest) + 엔진 판(31B · 끝점 전송 · 학생 가짜)."""
    return M.derivation_key(
        parents=parents, params_hash=M.params_hash(body["params"]), resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL, tool_version=TOOL_VERSION, engine=p.engine, engine_versions=engine_versions(p), contract_version=F.CONTRACT_VERSION,
        source_digest=M.tree_digest([F.SRC_DIR], F.ROOT), image_digest=None, tokenizer_line=None, chat_line=None, seed=p.seed,
    )  # fmt: skip


def engine_info_no_start(L: QaLoaded) -> dict[str, Any]:
    """머리 engine 칸(내용 — 파라미터·설치 판에서만 지음: 엔진을 띄웠는지·몇 개인지와 무관하게 같은 바이트) · 실제 엔진 정보는 measure respgen.engine."""
    v = I.engine_versions(L.p)  # type: ignore[arg-type]
    eng = L.p.engine
    return {"name": eng, "version": v.get("fake") if eng == "fake" else v.get("vllm"), "batch": L.p.batch, "max_new_tokens": L.p.think_max_new,
            "batch_invariant": True if eng == "fake" else None, "student_tokenizer": v.get("student") or f"transformers-{v.get('transformers')}",
            "think_on": True}  # fmt: skip


def build(L: QaLoaded, out: Path, gens: Mapping[str, Mapping[str, Any]], fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]], *,
          structured: str) -> Builder:  # fmt: skip
    by_id = {str(r["id"]): r for r in chunk_rows(L)}
    want = evidence_want(L)
    ev = QR.evidence_texts([e.dir for e in L.evidence], want) if want else {}
    B = Builder(
        L.p,
        L.item_rows,
        by_id,
        ev,
        structured=structured,
        input_sample=M.is_sample_artifact(L.items.manifest, L.items.dir),
    )
    drive(B, gens, fetch)
    return B


def run_qanswer(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = QanswerParams.model_validate(raw)
    RC.begin(COMMAND)
    L, found = load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE: None, ROLE_REP: None, **(bundle.get("outputs") or {})}
    parents = parents_of(L)
    body = body_for(p, ROLE)
    key = derivation_key(body, parents, p)
    name = str(names.get(ROLE) or f"{L.items.name}-answered")
    name_rep = str(names.get(ROLE_REP) or f"{name}-report")
    hit = F.cached(out, key, name)
    if hit is not None:
        cid = M.read_manifest(hit)["content_id"]
        rp = [{"role": ROLE, "content_id": cid}]
        hit_rep = F.cached(out, derivation_key(body_for(p, ROLE_REP, {ROLE: cid}), rp, p), name_rep)
        if hit_rep is not None:
            RC.ATTEMPT.cached = True
            return {
                ROLE: hit.relative_to(out).as_posix(),
                ROLE_REP: hit_rep.relative_to(out).as_posix(),
                "cached": {ROLE: True, ROLE_REP: True},
            }
    pr = PROBE
    if pr is None:
        pr, pf = QV.probe(p, command=COMMAND)
        if pr is None:
            raise F.Fail(pf[0].error, pf[0].message, findings=pf)
    served, structured = pr.served, pr.structured
    partial = Path(out) / "_partial" / key.split(":", 1)[1] / COMMAND
    # ── ② ③ 31B 생성(덩이 — 다 쓴 덩이는 이어 받음) ──
    by_id = {str(r["id"]): r for r in chunk_rows(L)}
    want = evidence_want(L)
    ev = QR.evidence_texts([e.dir for e in L.evidence], want) if want else {}
    B0 = Builder(
        p,
        L.item_rows,
        by_id,
        ev,
        structured=structured,
        input_sample=M.is_sample_artifact(L.items.manifest, L.items.dir),
    )
    t_read = time.monotonic()
    (partial / "gen").mkdir(parents=True, exist_ok=True)
    eng_s: list[float] = []
    RC.ATTEMPT.engine_seconds = eng_s  # 실행 기록 비용 줄 — 일꾼이 닫을 때 더함(실패해도)
    part = SRUN.partition_keys(
        (unit_of({"rec": it.rec}) for it in B0.items), p.num_engines
    )  # 덩이 균등 묶음(§35.21 — 문항의 원 청크)
    done, resumed, started, first_ready = SRUN.run_chunks(
        L,
        SRUN.grouped(B0.gen_items(), unit_of, part),
        partial / "gen",
        make_work(p),
        eng_s,
        cost_tap,
    )  # type: ignore[arg-type]
    ej = partial / "gen" / "engine.json"
    info = F.read_json(ej) if ej.is_file() else {**engine_info_no_start(L), "num_engines": 0}
    gens: dict[str, dict[str, Any]] = {}
    for ch in done:
        for x in ch:
            for k in ("p1", "p2"):
                if k in x:
                    gens[str(x[k]["id"])] = dict(x[k])
    gpu_own = round(sum(eng_s), 3)  # 엔진별 합(엔진마다 뜬 뒤 닫힐 때까지 — §35.21)
    # ── ④ 풀이 주장 대조(끝점 — 덩이 단위 부분 산출) ──
    try:
        ep = SA.endpoint_from_env(COMMAND)
    except SV.ServedError as e:
        raise F.Fail(e.error, e.message, e.item) from None
    SA.guard_partial(partial, ep, keep=("gen",))  # §35.34 ⑦ 재개 표지 — 주장 대조 덩이만(31B 생성 덩이 gen 은 대상 밖)
    sender = QV.Sender(SA.client(ep), ep, p, structured, pack=QA)
    calls: dict[str, dict[str, Any]] = dict(gens)
    rs_v: list[str] = []

    def fetch(phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        if not reqs:
            return {}
        got, rs = QV.run_phase(sender, reqs, partial / phase)
        rs_v.extend(rs)
        calls.update(got)
        return got

    B = build(L, out, gens, fetch, structured=structured)
    prior = prior_cost(L, out)
    o = outputs(
        B,
        L,
        calls,
        served=served,
        structured=structured,
        engine=engine_info_no_start(L),
        prior=prior,
    )
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas.update(measures(B, o, cost_measure(o, prior, gpu_own)))
    RC.set_own(meas["respgen.qanswer.cost"])
    meas["respgen.engine"] = {**dict(info), "num_engines": started}
    sample = (
        {"limit": p.limit, "units_in": B.units_in, "units_taken": len(B.items)}
        if p.limit is not None
        else None
    )
    meas.update(F.sample_measures(prefix="respgen", sample=sample, inputs=[L.items], by="문항", memory_rule="streaming", t0=t0,
                                  fixed_seconds=round((first_ready if first_ready is not None else t_read) - t0, 3)))  # fmt: skip
    resumed_all = [f"gen/{x}" for x in resumed] + rs_v
    resumed_from = "sha256:" + G.sha("\n".join(sorted(resumed_all))) if resumed_all else None
    # ── 산출 1: SFT 응답 기록 ──
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    F.write_json(w.path / "qanswer.json", o["header"])
    F.write_sharded(w.path / "records", list(o["records"]))
    if o["calls"]:
        F.write_sharded(w.path / "calls", list(o["calls"]))
    final = commit(
        out,
        w,
        ROLE,
        TYPE,
        name,
        body,
        parents,
        key,
        L,
        meas,
        argv,
        bundle,
        raw,
        lambda d: postcheck_dir(d, Path(out)),
        resumed_from,
    )
    rec_cid = M.read_manifest(final)["content_id"]
    # ── 산출 2: 보고(같은 실행 부모 = 응답 기록 산출) ──
    rp = [{"role": ROLE, "content_id": rec_cid}]
    body_rep = body_for(p, ROLE_REP, {ROLE: rec_cid})
    key_rep = derivation_key(body_rep, rp, p)
    w2 = M.ArtifactWriter(out, tool=TOOL, name=name_rep)
    F.write_json(w2.path / "report.json", report_doc(B, o, meas, rec_cid))
    F.write_sharded(w2.path / "outcomes", list(o["outcomes"]))
    final_rep = commit(out, w2, ROLE_REP, TYPE_REP, name_rep, body_rep, rp, key_rep, L, meas, argv, bundle, raw,
                       lambda d: report_postcheck(d, Path(out)), resumed_from)  # fmt: skip
    shutil.rmtree(partial.parent, ignore_errors=True)
    return {
        ROLE: final.relative_to(out).as_posix(),
        ROLE_REP: final_rep.relative_to(out).as_posix(),
        "cached": {ROLE: False, ROLE_REP: False},
    }


def commit(out: Path, w: Any, role: str, type_: str, name: str, body: dict[str, Any], parents: list[dict[str, str]], key: str, L: QaLoaded,
           meas: Mapping[str, Any], argv: list[str], bundle: Mapping[str, Any], raw: Mapping[str, Any],
           postcheck: Callable[[Path], list[F.Finding]], resumed_from: str | None) -> Path:  # fmt: skip
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, dict(meas))
    found = postcheck(w.path)
    found += SA.secret_findings(w.path, argv)  # §35.34 ⑦ respgen.no_endpoint_secrets — gcp run 만(쥔 비밀이 없으면 빈 목록)
    if found:
        err = (
            "verify_missing_excess"
            if all(x.error == "verify_missing_excess" for x in found)
            else "postcheck_failed"
        )
        raise F.Fail(err, "; ".join(f"{x.item}: {x.message}" for x in found[:8]), findings=found)
    recipe = bundle.get("recipe")
    recipe = recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
    origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
    M.write_run_context(w.path, argv=argv, recipe=recipe, origin=origin,
                        paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
                        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
                        params_ignored={k: raw[k] for k in CACHE_IGNORE if k in raw} or None)  # fmt: skip
    F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(MEASURES_MEANING))
    F.write_json(w.path / M.LOGS_DIR / "contract_constants.json", const_versions(L.p))
    final = w.commit({
        "contract_version": F.CONTRACT_VERSION, "resumed_from": resumed_from, "derivation_key": key, "name": name,
        "type": type_, "provenance_class": "synthetic" if type_ == TYPE else "derived", "parents": parents,
        "producer": {"tool": TOOL, "tool_version": TOOL_VERSION, "engine": L.p.engine, "engine_versions": engine_versions(L.p),
                     "image_digest": None, "git_sha": None},
        "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None, "chat_line": None, "rights": F.rights_min([L.items.manifest, *[c.manifest for c in L.chunks]]),
        "measures": M.MEASURES_NAME,
    })  # fmt: skip
    KX.record(out, key, final)
    return final


def const_versions(p: QanswerParams | None = None) -> dict[str, Any]:
    """logs/contract_constants.json — answer_rule 없음(qa-ans-1)은 지금 그대로 · qa-ans-2 는 rules·SRT 가 srt-2 판(§34.13 ⑧ SRT2_CONST_VERSIONS)."""
    rv = rule_versions(p) if p is not None else dict(RULE_VERSIONS)
    srt = QT.const_versions(p.srt_rule) if p is not None else QT.SRT_CONST_VERSIONS
    return {"rules": rv, "QA_CLAIM_PROMPT_V1": QA.pack_sha256(), "QV_RENDER_V1": QA.render_sha256(), "SRT": dict(srt),
            "SRJR": dict(K.SRJR_CONST_VERSIONS), "QA_SENT_SPLIT_V1": QA._SPLIT.pattern, "QUOTE_MIN": QA.QUOTE_MIN, "RETRY_SEED_STEP": QV.RETRY_SEED_STEP,  # noqa: SLF001
            "QV_CHUNK_V1": QV.QV_CHUNK_V1, "SRW_CHUNK_V1": K.SRW_CHUNK_V1, "FAMILY": FAMILY,
            "QA_AUDIT": {"rule": A.AUDIT_RULE, "estimator": A.AUDIT_EST, "B_MAX": A.B_MAX, "C_MAX": A.C_MAX}}  # fmt: skip


# ═════════════════════════════ 사후 검사 ═════════════════════════════


def _fail(item: str, msg: str, err: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, err, msg)


def _paths(d: Path, out: Path) -> list[F.Finding]:
    return [
        F.Finding("respgen.no_absolute_paths", "postcheck_failed", x)
        for x in F.no_absolute_paths_problems(d, out)
    ]


def _no_think(recs: Iterable[Mapping[str, Any]]) -> str | None:
    for r in recs:
        for m in r.get("messages") or []:
            t = str(m.get("content") or "")
            if "<think>" in t or "</think>" in t or QT.has_special(t):
                return str(r.get("id"))
    return None


#: §35.14 qgen_sft_jsonl record 문자열의 meta.gen 필수 칸(〔R-qg3 ③ · 125253Z〕) — answer 아래 여섯 칸 포함.
#: generator 는 name 만 필수(〔plan-reviewer 131115Z 조건 1〕) — family 는 부모 기록에 있을 때만 그대로 보존(record_of 가 부모 meta.gen 을 통째로 옮기므로
#: 없으면 칸이 생략됨 · 근거 없는 값을 채우지 않음). 지금 부모 qverify 기록(= qgen 후보 gen.model{name, repo, revision, content_id})에는 family 가 없음.
GEN_REQUIRED = ("unit_id", "chunk_sha256", "form", "fact_id", "answer", "generator")
GEN_ANSWER_REQUIRED = ("span", "start", "end", "sentence", "sentence_start", "sentence_end")


def gen_missing(g: Any) -> list[str]:
    """meta.gen 에서 빠진 필수 칸 이름(없으면 빈 목록) — 값 null 은 span·start·end 만 허용(모델 정답 꼴은 좌표 없음)."""
    if not isinstance(g, Mapping):
        return ["meta.gen"]
    miss = [k for k in GEN_REQUIRED if k not in g or (g[k] is None)]
    a = g.get("answer")
    if isinstance(a, Mapping):
        miss += [f"answer.{k}" for k in GEN_ANSWER_REQUIRED if k not in a]
        miss += [
            f"answer.{k}"
            for k in ("sentence", "sentence_start", "sentence_end")
            if k in a and a[k] is None
        ]
    gen = g.get("generator")
    if gen is not None and (not isinstance(gen, Mapping) or not gen.get("name")):
        miss.append("generator.name")
    return miss


def postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_sft_jsonl 사후 검사 — 입력·장부를 다시 읽어 대조(제 산출이 맞다고 믿지 않음). 하류 요구 qga.answer_line_last·qga.leak_passthrough 포함."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    try:
        hdr = F.read_json(d / "qanswer.json")
        recs = list(F.iter_shards(d / "records"))
        calls = list(F.iter_shards(d / "calls"))
    except (OSError, ValueError) as e:
        return [_fail("jsonl.parse_utf8", f"내용 파일을 읽지 못합니다: {e}")]
    known = (
        *FILES,
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("layout.records_shards", f"계약 밖 파일 {extra}"))
    f += QR._record_shape(recs)  # noqa: SLF001 — training_jsonl 상속 검사(같은 도구)
    bad = _no_think(recs)
    if bad:
        f.append(_fail("messages.no_think", f"기록 {bad}: 생각 구간 표지·특수 토큰 글자가 남음"))
    want_h = ("command", "mode", "rule_versions", "prompt_pack_sha256", "render", "srt", "profile", "verify", "inputs", "use", "items", "generator",
              "student", "engine", "verifier", "counts", "routes", "leak_list_passthrough", "cost")  # fmt: skip
    miss = [k for k in want_h if k not in hdr]
    if miss:
        f.append(_fail("qa.claims_recheck", f"qanswer.json 에 없는 칸 {miss}"))
        return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)
    # respgen.ledger_closed — 입력 = 채택 + 탈락 + 결측 · 채택 = 기록 수 · 경로 합 = 채택
    c = hdr["counts"]
    acc_n = c["pass"] + c["pass_split"]
    if (
        acc_n != len(recs)
        or c["in"] != acc_n + c["verify_missing"] + sum(c["dropped"].values())
        or sum(hdr["routes"].values()) != acc_n
    ):
        f.append(
            _fail(
                "respgen.ledger_closed",
                f"머리 셈 {c} · 경로 {hdr['routes']} 이 닫히지 않거나 채택 {acc_n} ≠ 기록 {len(recs)}",
            )
        )
    # qga.claims_clean — 채택 기록의 주장 대조가 깨끗함(n = supported + no_claim · 경로가 둘 가운데 하나)
    for r in recs:
        a = ((r.get("meta") or {}).get("qgen") or {}).get("answer") or {}
        cl = a.get("claims") or {}
        if (
            a.get("route") not in ROUTES
            or not isinstance(cl.get("n"), int)
            or cl["n"] != int(cl.get("supported") or 0) + int(cl.get("no_claim") or 0)
        ):
            f.append(
                _fail(
                    "qga.claims_clean",
                    f"기록 {r.get('id')}: meta.qgen.answer 의 경로·주장 셈이 깨끗하지 않음({a.get('route')}, {cl})",
                )
            )
            break
    # qga.leak_passthrough — 전달 기록 = 부모 qverify 머리 값(null 아님) · checked_here false
    try:
        p = QanswerParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
    except (OSError, M.ManifestError, KeyError, ValidationError) as e:
        f.append(_fail("qa.claims_recheck", f"resolved_config 의 파라미터를 읽지 못합니다: {e}"))
        return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)
    share = c["verify_missing"] / c["in"] if c["in"] else 0.0
    if share > p.verify.missing_max_share:
        f.append(_fail("qa.missing_share",
                       f"끝점 응답 결측 몫 {round(share, 4)} 가 상한 {p.verify.missing_max_share} 를 넘음 — 끝점 상태·출력 상한(verify_max_tokens)을 확인하고 같은 명령"
                       "(재사용 장부로 성공한 호출은 다시 보내지 않음)", "verify_missing_excess"))  # fmt: skip
    L, lf = load(p, out)
    if L is None:
        f.append(
            _fail(
                "qa.claims_recheck",
                "입력을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3]),
            )
        )
        return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)
    leak_cid = (L.ihdr.get("leak") or {}).get("list_content_id")
    bad_l = [
        r["id"]
        for r in recs
        if ((r["meta"].get("qgen") or {}).get("leak_list_passthrough") or {})
        != {"input_list_content_id": leak_cid, "checked_here": False}
    ]
    if (
        not leak_cid
        or bad_l
        or hdr["leak_list_passthrough"]
        != {"input_list_content_id": leak_cid, "checked_here": False}
    ):
        f.append(
            _fail(
                "qga.leak_passthrough",
                f"leak_list_passthrough 가 부모 qverify 머리 leak.list_content_id {leak_cid!r} 와 다르거나 null(기록 {bad_l[:3]})",
            )
        )
    items = {str(r["id"]): r for r in L.item_rows}
    # record.required_fields — meta.gen 필수 기록 칸(§35.14 〔R-qg3 ③ · 125253Z〕 — 부모 검증 문답의 meta.gen 그대로: 용도 간 겹침 qv-xmode-1 의 사실 열쇠 재료)
    short = [(r.get("id"), gen_missing((r.get("meta") or {}).get("gen"))) for r in recs]
    short = [(i, w) for i, w in short if w]
    diff = [r.get("id") for r in recs
            if G.canon((r.get("meta") or {}).get("gen")) != G.canon(((items.get(str(r.get("id"))) or {}).get("meta") or {}).get("gen"))]  # fmt: skip
    if short or diff:
        f.append(_fail("record.required_fields",
                       (f"기록 {short[0][0]}: meta.gen 필수 칸 없음 {short[0][1]}(모두 {len(short)}건)" if short
                        else f"기록 {diff[0]}: meta.gen 이 부모 검증 문답의 meta.gen 과 다름(모두 {len(diff)}건)")
                       + " — 받는 쪽 용도 간 겹침(qv-xmode-1)이 meta.gen.answer.sentence 를 읽음"))  # fmt: skip
    if short:  # 칸이 없으면 아래 재조립·계보 검사가 읽을 수 없음 — 여기서 멈춤
        return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)
    for r in recs:
        it = items.get(str(r["id"]))
        if it is None:
            f.append(_fail("qga.user_turn_rendered", f"기록 {r['id']}: 부모 검증 문답에 없음"))
            break
        g = it["meta"]["gen"]
        pseudo = {"form": g["form"], "question": it["meta"]["qa"]["question"], "options": g.get("options"),
                  "answer": {"letter": g.get("letter"), "truth": g.get("truth"), "text": g["answer"].get("span")}}  # fmt: skip
        if r["messages"][0] != it["messages"][0] or r["messages"][0]["content"] != QP.user_turn(
            pseudo
        ):
            f.append(
                _fail(
                    "qga.user_turn_rendered",
                    f"기록 {r['id']}: 사용자 턴이 부모 검증 문답·렌더 사본(QV_RENDER_V1)으로 다시 지은 글과 다름",
                )
            )
            break
    for r in recs:
        it = items.get(str(r["id"]))
        if it is None:
            break
        gold_line = str(it["messages"][1]["content"])
        ll = SR.last_line(str(r["messages"][1]["content"]))
        if (
            ll is None
            or ll[1] != gold_line
            or AL.extract(ll[1]) is None
            or AL.extract(ll[1]) != AL.extract(gold_line)
        ):
            f.append(
                _fail(
                    "qga.answer_line_last",
                    f"기록 {r['id']}: 마지막 줄이 answer-line-1 로 뽑힌 정답 답 줄(부모 기록 바이트)과 다름",
                )
            )
            break
    # split.no_registered_units · record.lineage(부모 청크 문서) · 보존 단위 청크
    units = list(F.iter_shards(L.registry.dir / "units"))
    whole = {str(u["doc_id"]) for u in units if u.get("item_key") is None}
    ikeys = {(str(u["doc_id"]), str(u["item_key"])) for u in units if u.get("item_key") is not None}
    reg = [
        r["id"]
        for r in recs
        if str(r["meta"]["source_doc_id"]) in whole
        or (str(r["meta"]["source_doc_id"]), str(r["meta"]["unit_key"])) in ikeys
    ]
    rows = chunk_rows(L)
    by_id = {str(x["id"]): x for x in rows}
    hv = HM.view_from_units(units, [P.make_chunk(x, None) for x in rows])
    held = [
        r["id"]
        for r in recs
        if str(r["meta"]["gen"]["unit_id"]) in by_id
        and hv.verdict(P.make_chunk(by_id[str(r["meta"]["gen"]["unit_id"])], None))[0] is not None
    ]
    if reg or held:
        f.append(
            _fail(
                "split.no_registered_units",
                f"보존 단위(또는 보존 단위에 걸친 청크)에서 나온 기록 {(reg + held)[:3]}",
            )
        )
    docs = {
        str(x["metadata"].get("source_doc_id") or x["metadata"]["chunk"]["doc_id"]) for x in rows
    }
    lost = [
        r["id"]
        for r in recs
        if str(r["meta"]["source_doc_id"]) not in docs
        or str(r["meta"]["gen"]["unit_id"]) not in by_id
    ]
    if lost:
        f.append(_fail("record.lineage", f"부모 청크 문서·조각에 없는 기록 {lost[:3]}"))
    # qa.claims_recheck — 같은 조립 함수를 장부로 다시 돌려 바이트 대조(31B 생성 줄 · gpt-oss 줄 · 요청 sha)
    ledger = {str(x["id"]): x for x in calls}
    gens = {k: v for k, v in ledger.items() if v.get("kind") == "gen"}
    used: set[str] = set()
    sha_bad: list[str] = []
    structured = (hdr.get("verifier") or {}).get("structured") or "json_schema"

    def fetch(_phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        got: dict[str, dict[str, Any]] = {}
        for rq in reqs:
            row = ledger.get(rq.id)
            if row is None:
                raise LedgerMissing(rq.id)
            if row.get("request_sha256") != QV.core_sha(
                QV.request_core(rq, p=p, structured=structured, pack=QA)
            ):
                sha_bad.append(rq.id)
            used.add(rq.id)
            got[rq.id] = dict(row)
        return got

    try:
        B = build(L, out, gens, fetch, structured=structured)
    except LedgerMissing as e:
        f.append(_fail("qa.claims_recheck", f"조립이 부른 호출 {e} 이 장부에 없습니다"))
        return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)
    for it in B.items:
        for k, r_ in (("p1", it.p1), ("p2", it.p2)):
            if r_ is None:
                continue
            used.add(str(r_["id"]))
            want = SR.sha(SR.prompt_rejection(it.user) if k == "p1" else prompt2_of(it.rec))
            if r_.get("prompt_sha256") != want:
                sha_bad.append(str(r_["id"]))
    if sha_bad:
        f.append(
            _fail(
                "qa.claims_recheck",
                f"장부의 요청 sha 가 다시 지은 요청과 다름 {sha_bad[:3]} — 요청 글·조립 규칙이 산출과 다름",
            )
        )
    if set(ledger) - used:
        f.append(
            _fail(
                "qa.claims_recheck",
                f"조립이 부르지 않은 호출이 장부에 있음 {sorted(set(ledger) - used)[:3]}",
            )
        )
    prior = {
        "qgen_own": (hdr["cost"].get("prior") or {}).get("qgen") or {},
        "qverify_own": (hdr["cost"].get("prior") or {}).get("qverify") or {},
    }
    o = outputs(B, L, {k: ledger[k] for k in sorted(used) if k in ledger}, served=(hdr.get("verifier") or {}).get("served"), structured=structured,
                engine=hdr.get("engine") or {}, prior=prior)  # fmt: skip
    if [G.canon(x) for x in o["records"]] != [G.canon(x) for x in recs]:
        diff = next(
            (a["id"] for a, b in zip(o["records"], recs, strict=False) if G.canon(a) != G.canon(b)),
            None,
        )
        f.append(
            _fail(
                "qa.claims_recheck",
                f"장부로 다시 조립한 기록이 산출과 다릅니다(처음 다른 기록 {diff} · 다시 {len(o['records'])} · 산출 {len(recs)})",
            )
        )
    if G.canon(o["header"]) != G.canon(hdr):
        diffk = sorted(k for k in hdr if G.canon(hdr.get(k)) != G.canon(o["header"].get(k)))
        f.append(
            _fail(
                "qa.claims_recheck",
                f"qanswer.json 을 다시 조립한 결과가 산출과 다릅니다(칸 {diffk})",
            )
        )
    return f + F.common_postcheck(d, QA_MEASURES) + _paths(d, out)


def report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_report(qa_report) — report.shape(두 자리 · 글 없음 · 처분·사유 닫힌 목록 · 명령별 머리 칸) ·
    report.ledger_matches_records(처분 줄 = 부모 기록·머리 셈 · records/parent content_id · 감사 표본 = 추출식 재구성과 같음 — 경로별 ids_sha256·n 포함)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    try:
        doc = F.read_json(d / "report.json")
        rows = list(F.iter_shards(d / "outcomes"))
    except (OSError, ValueError) as e:
        return [_fail("report.shape", f"보고 파일을 읽지 못합니다: {e}")]
    known = (
        "report.json",
        "outcomes",
        M.MANIFEST_NAME,
        M.RESOLVED_CONFIG_NAME,
        M.MEASURES_NAME,
        M.LOGS_DIR,
        M.RUN_CONTEXT_NAME,
    )
    extra = sorted(x.name for x in d.iterdir() if x.name not in known)
    if extra:
        f.append(_fail("report.shape", f"계약 밖 파일 {extra}"))
    need_k = (
        "command",
        "mode",
        "counts",
        "by_form",
        "by_source",
        "by_chunk_summary",
        "dispositions",
        "missing",
        "leak",
        "cost",
        "rule_versions",
    )
    miss = [k for k in (*need_k, *QR.REPORT_HEAD[COMMAND]) if k not in doc]
    if miss:
        f.append(
            _fail("report.shape", f"report.json 에 없는 칸 {miss}(명령별 머리 칸 — §35.14 표)")
        )
    if doc.get("command") != COMMAND:
        f.append(
            _fail("report.shape", f"report.json command = {doc.get('command')!r} — qanswer 보고")
        )
    from . import qgcheck as QC  # noqa: PLC0415

    for r in rows:
        if (set(r) - {"id", "status", "reason", "tags"} or r.get("status") not in QR.OUTCOMES or (r["status"] == "dropped") != ("reason" in r)
                or ("reason" in r and (r["reason"] not in QC.QG_DROP_REASONS_V1 or r["reason"] not in QA_DROP_REASONS))):  # fmt: skip
            f.append(
                _fail(
                    "report.shape",
                    f"처분 줄 {r.get('id')}: 칸·처분·사유가 계약 밖(글 칸 없음 · 처분 {QR.OUTCOMES} · 사유 {QA_DROP_REASONS})",
                )
            )
            break
    # 시도별 원인 꼬리표(〔131908Z 조건 3〕) — answer_failed 줄은 qa:p1:<원인>·qa:p2:<원인> 둘을 갖고, 모든 qa:p 꼬리표의 원인은 닫힌 목록 qa_attempt_cause 안
    for r in rows:
        tags = [str(t) for t in r.get("tags") or []]
        pt = {
            t.split(":", 2)[1]: t.split(":", 2)[2]
            for t in tags
            if t.startswith(("qa:p1:", "qa:p2:"))
        }
        bad_c = [c for c in pt.values() if c not in QA_ATTEMPT_CAUSES]
        af = r.get("reason") == "answer_failed"
        shape_ok = (
            (NOT_ANSWER_LINE_TAG in tags and not pt)
            or (
                "p1" in pt
                and (pt["p1"] in CLAIM_CAUSES)
                == (
                    "p2" not in pt
                )  # 1차가 생성 판정에서 떨어지면 2차가 있음 · 1차 주장 대조 실패면 2차 없음(§35.12 ④ 한 번 대조)
            )
        )
        if bad_c or (af and not shape_ok) or (not af and (pt or NOT_ANSWER_LINE_TAG in tags)):
            f.append(_fail("report.shape",
                           f"처분 줄 {r.get('id')}: 시도별 원인 꼬리표 {sorted(pt.items())} 가 계약 밖(answer_failed 만 갖고 · qa:not_answer_line 하나 또는 "
                           f"qa:p1:<원인>(+ 생성 판정 원인이면 qa:p2:<원인>) · 원인 = {list(QA_ATTEMPT_CAUSES)})"))  # fmt: skip
            break
    ids = [r.get("id") for r in rows]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        f.append(_fail("report.shape", "처분 줄이 id 순·유일이 아닙니다"))
    par = None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        cid = (body.get("parents_in_run") or {}).get(ROLE)
        par = F.find_artifact(out, str(cid)) if cid else None
    except (OSError, M.ManifestError, KeyError):
        par = None
    if par is None:
        f.append(
            _fail(
                "report.ledger_matches_records", "부모 산출(같은 실행의 응답 기록)을 찾지 못합니다"
            )
        )
    else:
        rec_rows = list(F.iter_shards(par / "records"))
        recs = {str(r["id"]) for r in rec_rows}
        hc = F.read_json(par / "qanswer.json")["counts"]
        pm = M.read_manifest(par)
        acc = {str(r["id"]) for r in rows if r["status"] in ("pass", "pass_split")}
        oc = Counter(str(r["status"]) for r in rows)
        dr = Counter(str(r["reason"]) for r in rows if r["status"] == "dropped")
        if (acc != recs or oc.get("pass", 0) != hc["pass"] or oc.get("pass_split", 0) != hc["pass_split"] or oc.get("verify_missing", 0) != hc["verify_missing"]
                or dict(dr) != {k: v for k, v in hc["dropped"].items() if v} or len(rows) != hc["in"]
                or doc.get("records_content_id") != pm.get("content_id")):  # fmt: skip
            f.append(
                _fail(
                    "report.ledger_matches_records",
                    f"처분 줄 셈 {dict(oc)} · 사유 {dict(dr)} 이 부모 머리 {hc}·기록 {len(recs)} 과 다름",
                )
            )
        want_parent = next(
            (str(x["content_id"]) for x in pm.get("parents") or [] if x.get("role") == "items"),
            None,
        )
        if doc.get("parent_content_id") != want_parent:
            f.append(_fail("report.ledger_matches_records",
                           f"parent_content_id {doc.get('parent_content_id')!r} 가 같은 실행 응답 산출의 검증 문답 부모({want_parent})와 다름"))  # fmt: skip
        # 감사 — 최종 산출 id·seed·audit_n 으로 추출식을 다시 돌려 층 A·B·C·경로 나눔(실제 meta.qgen.answer.route)을 통째로 대조(〔125910Z 조건 1〕)
        route = {
            str(r["id"]): str(
                ((r.get("meta") or {}).get("qgen") or {}).get("answer", {}).get("route")
            )
            for r in rec_rows
        }
        split = sorted(
            str(r["id"])
            for r in rec_rows
            if "blind_split" in (((r.get("meta") or {}).get("qgen") or {}).get("tags") or [])
        )
        f += QR.audit_findings(d, doc, rows, sorted(recs), cid=str(pm.get("content_id")), split=split,
                               route=route)  # fmt: skip
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_fail("respgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, ())


# ═════════════════════════════ 장부 다시 돌리기(읽기 전용 — 판정 시트 판 3 ⓡb 재료 §35.36 ⑤ ②) ═════════════════════════════


def replay(d: Path, out: Path) -> Builder | str:
    """끝난 qanswer 산출 → 같은 조립 함수를 그 장부로 다시 돌린 Builder(1차 응답 글·판정 사유·경로·주장 대조 라벨) | 실패 까닭 글.
    산출을 바꾸지 않음 — 탈락 응답의 글과 문장별 라벨은 이미 장부(calls — 31B 생성 줄 raw · gpt-oss 주장 대조 줄)에 있어 qa_report 를 넓히지 않고 읽음
    (〔R-qv3 보고〕 계약 §35.36 ⑤ ② 「qa_report 에 남김」 대신 — qa_report 는 글 없는 타입·판 1 바이트 불변)."""
    try:
        hdr = F.read_json(d / "qanswer.json")
        calls = list(F.iter_shards(d / "calls"))
        p = QanswerParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
    except (OSError, ValueError, KeyError, M.ManifestError, ValidationError) as e:
        return f"응답 산출을 다시 읽지 못합니다: {e}"
    L, lf = load(p, out)
    if L is None:
        return "응답 산출의 입력을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3])
    ledger = {str(x["id"]): x for x in calls}
    gens = {k: v for k, v in ledger.items() if v.get("kind") == "gen"}
    structured = (hdr.get("verifier") or {}).get("structured") or "json_schema"

    def fetch(_phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        got: dict[str, dict[str, Any]] = {}
        for rq in reqs:
            if rq.id not in ledger:
                raise LedgerMissing(rq.id)
            got[rq.id] = dict(ledger[rq.id])
        return got

    try:
        return build(L, out, gens, fetch, structured=structured)
    except LedgerMissing as e:
        return f"조립이 부른 호출 {e} 이 응답 산출 장부에 없습니다"


def first_responses(B: Builder) -> list[dict[str, Any]]:
    """1차 응답 전체(리뷰 101120Z ④ — 거름 전 모집단): 문항마다 1차 생성 줄이 있으면 {id, route_p1 ∈ accepted | gen_failed | claim_failed | claim_missing,
    cause(gen 판정 사유 또는 주장 대조 원인 | None), response(판정자에게 보일 응답 글 — 옮겨 담은 새 응답 또는 1차 원 글), claims(문장 라벨 셈 | None)}."""
    out: list[dict[str, Any]] = []
    for it in B.items:
        if it.p1 is None or it.p1.get("skipped"):
            continue
        v1 = it.v1
        resp = str(v1.new) if (v1 is not None and v1.new) else str(it.p1.get("raw") or "")
        if v1 is not None and v1.reason is not None:
            route, cause = "gen_failed", str(v1.reason)
        elif it.route == "teacher_correct" and it.outcome == "verify_missing":
            route, cause = "claim_missing", None
        elif it.route == "teacher_correct" and it.outcome == "dropped":
            cause = next((t.split(":", 2)[2] for t in it.tags if t.startswith("qa:p1:")), None)
            route = "claim_failed"
        else:
            route, cause = "accepted", None
        out.append(
            {
                "id": it.id,
                "route_p1": route,
                "cause": cause,
                "response": resp,
                "claims": dict(it.claims) if it.claims else None,
            }
        )
    return out
