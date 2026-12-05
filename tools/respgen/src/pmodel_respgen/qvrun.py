# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, N818, C901, PLR0911, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭, 단계 흐름을 한 함수에서(절차를 한눈에)
"""판 5 명령 `qverify`(respgen.md §35.5 · §35.11 · §35.13~§35.16 · §35.19 · §35.20 — 구현 회차 R-qg2).

흐름(검증 방식 blind2 — 단계마다 호출 장부 줄, 결정적 조립은 장부만 읽음):
  ① 형식 사전 점검(시작 전 검사 verify.probe — 끝점 모델 ID·문맥 상한·추론 분리·구조 출력 꼴 고정)
  ② 맹검 풀이(씨앗 둘 · 처분 표 qv-1 — 용도·정답 고정 꼴별) → ③ 유일성 시험(보기마다 반박 구절 — 구절 존재는 코드)
  ④ 축별 닫힌 질문(scope_narrow · modality_same · CPT general_knowledge — 첫 파일럿은 「보고만」) — 결측은 다음 씨앗으로 missing_retry 번
  ⑤ 거름: 차단목록·평가 몫 지문(ndb-1) → 용도 간 겹침(RL — qv-xmode-1) → 근접 중복(qv-dedup-1) → 문서 간 같은 토큰열 → 자리 고르기
  ⑥ 산출 둘: qgen_verified_jsonl(채택분 + 호출 장부) · qgen_report(처분 장부 — 글 없음 · 감사 표본 qa-audit-1 · 방식 대조 칸)
검증 방식 teacher_vote 는 끝점을 부르지 않고 qgen 의 31B 재풀이 꼬리표(k ≥ 4)로 다수결 + 인용 일치 ≥ 1 을 처분으로 씀(§35.17 ③ — 파일럿 대조 전용).
사후 검사 `qv.recheck` 는 같은 조립 함수를 산출의 호출 장부로 다시 돌려 기록·머리를 바이트로 대조한다(같은 장부 → 같은 처분 — §35.11 ⑥).
"""

from __future__ import annotations

import os
import shutil
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import TOOL, TOOL_VERSION
from . import _frame as F
from . import qgcheck as QC
from . import qgforms as G
from . import qglen as QL
from . import qgplan as P
from . import qgrun as QG
from . import qgsource as QS
from . import qvaudit as A
from . import qvaxes as AX
from . import qvbal as BAL
from . import qvcalls as QV
from . import qvleak as LK
from . import qvplant as PL
from . import qvprompt as QP
from . import runcost as RC
from . import served as SV
from . import served_auth as SA
from ._qagen import heldmap as HM
from ._qagen import qakit as K
from ._vendor import keyindex as KX
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import COMMAND_FIELDS, OUTDATED, QverifyParams, body_params

COMMAND = "qverify"
ROLE, ROLE_REP = "qverify", "qv_report"
TYPE, TYPE_REP = "qgen_verified_jsonl", "qgen_report"
QV_RULE = "qv-1"
DEDUP_RULE = "qv-dedup-1"
VOTE_RULE = "qv-vote-1"
VOTE_NAME = "teacher_vote"  # §35.14 R-qg2 ④ — 대조 전용 산출의 verifier.name(mix·qanswer 가 거부)
RULE_VERSIONS = {
    "qv-1": QV_RULE,
    "qv-dedup-1": DEDUP_RULE,
    "qv-xmode-1": LK.XMODE_RULE,
    "qa-audit-1": A.AUDIT_RULE,
    "qv-vote-1": VOTE_RULE,
    "QV_RENDER_V1": QP.RENDER_ID,
    "ndb-text-1": LK.ND.TEXT_RULE,  # 지문 차단·용도 간 겹침의 질문·보기 꺼내기(공용 사본 — 옛 QV_STEM_V1 대신)
    "qv-bal-2": BAL.RULE,
}
#: 판 2(§35.27 ⑤ · §35.28 — verify_rule = qv-2 run 만 · 판 1 RULE_VERSIONS 는 불변)
PICK_RULE_V2 = "qv-pick-2"
COV_RULE_V2 = "qv-cov-2"
RULE_VERSIONS_V2 = {**RULE_VERSIONS, PICK_RULE_V2: PICK_RULE_V2, COV_RULE_V2: COV_RULE_V2}
#: 판 3(§35.36 — verify_rule = qv-3 run 만 · 판 2 전부 + 인용 축 넷 · 처분 줄 검사 결과·꼬리표·반사실 처분 · 권한 표 판)
QV3_RULE = "qv-3"
#: 일치 수 꼬리표 규칙 이름 — 계약 §35.36 ④ 의 「qv-vote-1」은 판 1 teacher_vote 규칙(§35.17 ③ VOTE_RULE)과 이름이 겹쳐 〔R-qv3 보고〕 tag 를 붙임
VOTE_TAG_RULE = "qv-vote-tag-1"
CF_RULE = "qv-cf-1"  # 축별 반사실 처분(리뷰 101120Z ① — 그 축이 탈락 권한을 가졌다면의 최종 처분 · 거름까지 다시 셈)
RULE_VERSIONS_V3 = {**RULE_VERSIONS_V2, QV3_RULE: QV3_RULE, VOTE_TAG_RULE: VOTE_TAG_RULE, CF_RULE: CF_RULE,
                    "QV_PROMPT_V3": QP.PROMPT_ID_V3, "QV_MODALITY_CLASS_V1": "QV_MODALITY_CLASS_V1"}  # fmt: skip
#: 반복 판정의 씨앗 걸음(꼬리표 호출 j = 2..m — 결측 다시 보내기 걸음 1000 과 겹치지 않게 100)
VOTE_SEED_STEP = 100
#: qv-pick-2 답 노출 순위를 쓰지 않는 꼴(진술·보기에 앵커가 들어가는 꼴 — 늘 같은 몫, §35.27 ⑤)
PICK_EXEMPT_FORMS_V2 = ("tf_fix", "ox_k", "ox_a", "ox_pair", "mcq4_v", "mcq4_p", "mcq4_a")


def rule_versions(v2: bool, v3: bool = False, plant: bool = False) -> dict[str, str]:
    if v3:
        return {**RULE_VERSIONS_V3, **({PL.RULE: PL.RULE} if plant else {})}
    return dict(RULE_VERSIONS_V2 if v2 else RULE_VERSIONS)


def rules_of(p: QverifyParams) -> dict[str, str]:
    return rule_versions(p.v2, p.v3, p.plant_rule is not None)


def exposure_of(rec: Mapping[str, Any]) -> float | None:
    """qv-pick-2 답 노출 몫(§35.27 ⑤) — 정답의 2자 이상 어절(NFC · 공백 나눔 · 조사 떼지 않음) 가운데 질문·사안 글(정식 명칭 구간 포함)에 나오는 몫.
    앵커가 진술·보기에 들어가는 꼴은 None(이 순위를 쓰지 않음) · 2자 이상 어절이 없으면 0."""
    import unicodedata  # noqa: PLC0415

    if rec.get("form") in PICK_EXEMPT_FORMS_V2:
        return None
    ans = unicodedata.normalize("NFC", str((rec.get("answer") or {}).get("text") or ""))
    toks = [t for t in ans.split() if len(t) >= 2]
    if not toks:
        return 0.0
    shown = unicodedata.normalize(
        "NFC", " ".join(str(x) for x in (rec.get("scene"), rec.get("question")) if x)
    )
    return round(sum(1 for t in toks if t in shown) / len(toks), 6)


DEDUP_JACCARD = 0.8  # §35.13 ① — 같은 꼴 질문 글자 5-그램 Jaccard ≥ 0.8 → 하나만(재설계 §2.4)
DEDUP_N = 5
VOTE_MIN_K = 4  # §35.17 ③ — 31B self_solve k = 4 다수결
OUTCOMES = ("pass", "pass_split", "dropped", "verify_missing")
VERIFY_REASONS = (
    "blind_mismatch",
    "uniqueness_failed",
    "scope_narrow",
    "modality_changed",
    "not_general",
)
FILTER_REASONS = ("blocklist", "unscannable", "used_in_sft", "dedup")
#: qverify 탈락 사유 닫힌 목록(types.toml [types.qgen_report.enums] qv_drop_reason 의 사본 — 순서까지 같게) =
#: qg_drop_reason 전부 + used_in_sft(§35.13 ①′ — 검증 단계에서만 생기는 사유 · §35.14 닫힌 목록)
QV_DROP_REASONS_V1 = (*QC.QG_DROP_REASONS_V1, "used_in_sft")
#: 판 2 더함(§35.29 ⑤) — 닫힌 목록 qv_drop_reason(types.toml) = V1 + 이것의 합집합
QV_DROP_REASONS_V2_ADD = QC.QG_DROP_REASONS_V2_ADD
#: 판 3 더함(§35.32 ④ — qgen 판 3 의 qg.source_specific). qv_drop_reason = V1 + V2_ADD + V3_ADD 합집합 · 판 2 검증(qv-2)의 허용 집합 = 이 합집합
#: (qverify 처분 줄에는 검증·거름 사유만 생기므로 판 2 후보를 받은 run 에 넓은 집합을 써도 산출 바이트는 같음)
QV_DROP_REASONS_V3_ADD = QC.QG_DROP_REASONS_V3_ADD
QV_DROP_REASONS_ALL = (*QV_DROP_REASONS_V1, *QV_DROP_REASONS_V2_ADD, *QV_DROP_REASONS_V3_ADD)
OPT4 = ("mcq4_v", "mcq4_p", "mcq4_a")
#: 축 이름 → (호출 종류, 보고만 검사 이름, 탈락 사유, 「실패」 값)
AXES: dict[str, tuple[str, str, str]] = {
    "scope_narrow": ("axis.scope_narrow", "qv.axis.scope_narrow", "scope_narrow"),
    "modality_same": ("axis.modality_same", "qv.axis.modality_same", "modality_changed"),
    "general_knowledge": ("axis.general_knowledge", "qv.axis.general_knowledge", "not_general"),
}
QV_MEASURES = (
    "respgen.qverify.votes",
    "respgen.qverify.planted",
    "respgen.qverify.counts",
    "respgen.qverify.yield",
    "respgen.qverify.chunk_forms",
    "respgen.qverify.coverage",
    "respgen.qverify.judge",
    "respgen.qverify.cross_mode",
    "respgen.qverify.report_only",
    "respgen.qverify.missing",
    "respgen.qverify.balance",
    "respgen.qverify.leak",
    "respgen.qverify.cost",
    "respgen.qverify.cpt_len",
    "respgen.wall_seconds",
    "respgen.peak_rss_mb",
    "respgen.sample",
    "respgen.extrapolated_full",
)
POSTCHECKS = (
    "layout.records_shards", "jsonl.parse_utf8", "record.required_fields", "record.id_unique", "record.order_by_id", "text.nfc",
    "messages.roles",
    "qgv.fields", "qgv.key_recheck", "qgv.evidence_in_chunk", "qgv.dedup_recheck", "qgv.xmode_recheck", "qgv.shuffle_balance",
    "qgv.verified", "qgv.leak_zero",
    "split.no_registered_units", "record.lineage", "gen.unit_lineage", "gen.no_held_out", "gen.single_model",
    "qv.recheck", "qv.leak_zero", "qv.balance", "qv.missing_share", "qv.plant_isolated",
    "respgen.ledger_closed", "respgen.no_absolute_paths", "respgen.no_endpoint_secrets",
)  # fmt: skip
REPORT_POSTCHECKS = (
    "report.shape",
    "report.ledger_matches_records",
    "qv.plant_isolated",
    "respgen.no_absolute_paths",
    "respgen.no_endpoint_secrets",
)
#: 판 3 처분 줄이 더하는 칸(§35.36 ②④ · 리뷰 101120Z ①) — 판 1·2 처분 줄은 {id, status, reason?, tags} 그대로
OUTCOME_V3_KEYS = ("checks", "votes", "cf")
#: qgen_report 명령별 머리 칸(§35.14 표 — 〔plan-reviewer 125635Z 조건 2〕): records_content_id(같은 실행의 주 산출) · parent_content_id(주 산출의 부모 — qgen 은 null) · 감사 모집단
REPORT_HEAD = {
    "qgen": ("records_content_id", "parent_content_id"),
    "qverify": ("records_content_id", "parent_content_id", "audit", "method_compare"),
    "qanswer": ("records_content_id", "parent_content_id", "audit"),
}
FILES = ("qverify.json", "records", "calls")
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
#: 마지막 형식 사전 점검 결과(시작 전 검사가 같은 프로세스에서 남김 — 실행이 다시 부르지 않게)
PROBE: QV.Probe | None = None


# ═════════════════════════════ 입력 ═════════════════════════════


@dataclass
class QvLoaded:
    p: QverifyParams
    cands: F.Input
    chunks: list[F.Input]
    registry: F.Input
    blocklist: F.Input
    verifier: F.Input
    student: F.Input
    leak: F.Input | None = None
    start_mix: F.Input | None = None
    start_trained: F.Input | None = None
    qhdr: dict[str, Any] = field(default_factory=dict)
    cand_rows: list[dict[str, Any]] = field(default_factory=list)
    facts: list[dict[str, Any]] = field(default_factory=list)
    student_ckpt: dict[str, Any] = field(default_factory=dict)
    ids_doc: dict[str, Any] | None = None
    trained: list[str] | None = None


def load(p: QverifyParams, out: Path) -> tuple[QvLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    found: list[F.Finding] = []
    s = p.limit is not None

    def one(role: str, ref: Any, want: str) -> F.Input | None:
        if ref is None:
            return None
        try:
            return F.load_input(out, role, ref.model_dump(), expect_type=want, consumer_is_sample=s)
        except F.Fail as e:
            found.extend(e.findings)
            return None

    cands = one("cands", p.cands, "qgen_candidates")
    chunks = [one(f"chunks[{i}]", r, "source_chunks") for i, r in enumerate(p.chunks)]
    reg = one("registry", p.registry, "id_registry")
    blk = one("blocklist", p.blocklist, "blocklist")
    ver = one("verifier", p.verifier, "verifier")
    stu = one("student", p.student, "checkpoint_hf")
    leak = one("leak_list", p.leak_list, LK.LEAK_TYPE)
    smix = one("start_mix", p.start_mix, "mixed_training_jsonl")
    stra = one("start_trained", p.start_trained, "sft_trained_ids")
    if found or None in (cands, reg, blk, ver, stu) or None in chunks:
        return None, found
    assert cands and reg and blk and ver and stu
    L = QvLoaded(p, cands, [c for c in chunks if c], reg, blk, ver, stu, leak, smix, stra)
    try:
        L.qhdr = F.read_json(cands.dir / "qgen.json")
        L.cand_rows = list(F.iter_shards(cands.dir / "candidates"))
        L.facts = list(F.iter_shards(cands.dir / "facts"))
        L.student_ckpt = F.read_json(stu.dir / "checkpoint.json")
        if stra is not None:
            L.ids_doc = F.read_json(stra.dir / "ids.json")
            L.trained = [str(x) for x in F.read_json(stra.dir / "lists" / "trained.json")]
    except (OSError, ValueError) as e:
        found.append(
            F.Finding(
                "inputs.types", "input_invalid", f"입력 산출물의 내용 파일을 읽지 못합니다: {e}"
            )
        )
    return (None if found else L), found


def chunk_rows(L: QvLoaded) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for inp in L.chunks:
        rows.extend(F.iter_shards(inp.dir / "documents"))
    return rows


def evidence_inputs(L: QvLoaded, out: Path) -> tuple[list[Path], list[str]]:
    """후보 산출 머리(qgen.json inputs)의 근거 입력(role evidence)을 content_id 로 찾음 — 새 입력 없이(계약 입력 표 그대로) 근거 닫기 글을 다시 붙임."""
    dirs, missing = [], []
    for x in L.qhdr.get("inputs") or []:
        if x.get("role") == "evidence":
            d = F.find_artifact(Path(out), str(x["content_id"]))
            (dirs.append(d) if d is not None else missing.append(str(x["content_id"])))
    return dirs, missing


def evidence_texts(dirs: Sequence[Path], want: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for d in dirs:
        for r in F.iter_shards(d / "documents"):
            if r.get("id") in want and r["id"] not in out:
                out[str(r["id"])] = str(r.get("text") or "")
    return out


# ═════════════════════════════ 시작 전 검사 ═════════════════════════════


def validate(raw: dict[str, Any]) -> tuple[QverifyParams | None, list[F.Finding]]:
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
                           f"qverify 는 다른 명령 전용 파라미터 {others} 를 받지 않습니다(레시피 단계의 params_from_config 에서 뺍니다)"))  # fmt: skip
        raw = {k: v for k, v in raw.items() if k not in others}
    try:
        return QverifyParams.model_validate(raw), f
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


def params_findings(p: QverifyParams) -> list[F.Finding]:
    f: list[F.Finding] = []
    ro = sorted(set(p.checks_report_only) - set(G.REPORT_ONLY_ALLOWED))
    if ro:
        f.append(F.Finding("params.profile", "param_invalid",
                           f"checks_report_only 의 {ro} 는 「보고만」으로 둘 수 없는 검사입니다(§35.10 거름 권한 표) — 받는 이름: {', '.join(G.REPORT_ONLY_ALLOWED)}"))  # fmt: skip
    v = p.verify
    if len(set(v.seeds)) != 2:
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                f"verify.seeds {v.seeds} — 맹검 두 번의 씨앗은 서로 달라야 합니다",
            )
        )
    if p.how == "blind2":
        if p.model is None:
            f.append(F.Finding("params.values_present", "param_value_missing",
                               "판정자 model 이 없습니다 — 레시피 단계의 each_model {list: qa.gen.verifiers, use: generator} 가 등록부 항목을 넣어야 합니다"))  # fmt: skip
        else:
            pool = list(p.verifiers or []) + list(p.reference_verifiers or [])
            if p.verifiers is None:
                f.append(F.Finding("params.verifier_listed", "param_value_missing",
                                   "verifiers(config qa.gen.verifiers)가 없습니다 — 판정자가 승인 목록에 있는지 볼 수 없습니다"))  # fmt: skip
            elif p.model.name not in pool:
                f.append(F.Finding("params.verifier_listed", "param_invalid",
                                   f"판정자 {p.model.name!r} 가 qa.gen.verifiers {p.verifiers} · reference_verifiers {p.reference_verifiers or []} 어디에도 없습니다"))  # fmt: skip
            bad = sorted(set(p.model.request_fields or {}) & SV.RESERVED_REQUEST_FIELDS)
            if bad:
                f.append(
                    F.Finding(
                        "params.verifier_listed",
                        "param_invalid",
                        f"판정자 {p.model.name} 의 request_fields 가 예약된 칸 {bad} 을 덮습니다",
                    )
                )
    else:
        if p.model is not None:
            f.append(F.Finding("params.profile", "param_invalid",
                               "teacher_vote 는 끝점을 부르지 않습니다 — 판정자 model(each_model)을 주지 않습니다(§35.22 qverify_sft_pilot_vote)"))  # fmt: skip
        if v.method_compare is not None and p.method is None:
            pass
    if p.how == "teacher_vote" and v.method_compare is not None and p.method is None:
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                "method_compare 는 method = blind2 run 에서만 씁니다",
            )
        )
    f += v3_param_findings(p)
    rl = p.mode == "rl"
    if not rl and (p.start_mix is not None or p.start_trained is not None):
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                f"start_mix·start_trained 는 RL 용도에서만 받습니다(받은 용도 {p.mode})",
            )
        )
    return f


def v3_param_findings(p: QverifyParams) -> list[F.Finding]:
    """판 3(§35.36) 칸 — qv-3 밖에서 판 3 칸 거부 · 권한 표 판 필수·이름 닫힌 목록 · 승격 가능 축 · 심기 수(Q2-296 미확정이면 막음)."""
    f: list[F.Finding] = []

    def bad(item: str, err: str, msg: str) -> None:
        f.append(F.Finding(item, err, msg))

    v3_given = [
        k
        for k in ("plant_rule", "plant_per_kind", "filter_table", "votes_m", "bias_probe")
        if getattr(p, k) is not None
    ]
    if not p.v3:
        if v3_given:
            bad(
                "params.profile",
                "param_invalid",
                f"{v3_given} 는 verify_rule = qv-3 run 에서만 받습니다(§35.36)",
            )
        return f
    if p.how != "blind2":
        bad(
            "params.profile",
            "param_invalid",
            "verify_rule qv-3 은 gpt-oss 검증(method blind2)에서만 씁니다",
        )
    ft = p.filter_table
    if ft is None:
        bad("params.values_present", "param_value_missing",
            "verify_rule qv-3 은 권한 표 판 filter_table({name, report_only, votes_drop_at_k} — config qa.gen.filter.tables.<판>)이 있어야 합니다")  # fmt: skip
    else:
        known = {*AX.V3_CHECK.values(), AX.GK_CHECK}
        unk = sorted(set(ft.report_only) - known)
        if unk:
            bad(
                "params.filter_table",
                "param_invalid",
                f"filter_table.report_only 의 {unk} 는 판 3 검증 호출 이름이 아닙니다 — 받는 이름: {sorted(known)}",
            )
        names = [AX.V3_CHECK[a] for a in AX.V3_AXES] + ([AX.GK_CHECK] if p.mode == "cpt" else [])
        stuck = sorted(c for c in names if c not in ft.report_only and c not in AX.PROMOTABLE_V3)
        if stuck:
            bad("params.filter_table", "param_invalid",
                f"{stuck} 에 탈락 권한을 줄 수 없습니다 — 탈락 사유 닫힌 목록(types qv_drop_reason)에 그 사유가 없음(계약 보완 전 · 구현 기록 §45) — "
                "report_only 에 둡니다")  # fmt: skip
        if ft.votes_drop_at_k is not None and ft.votes_drop_at_k > p.m:
            bad(
                "params.filter_table",
                "param_invalid",
                f"votes_drop_at_k {ft.votes_drop_at_k} > 호출 수 votes_m {p.m}",
            )
    if p.plant_rule is not None and p.plant_per_kind is None:
        bad("params.values_present", "param_value_missing",
            "plant_rule plant-1 은 종류마다 심을 사본 수 plant_per_kind(사람 값 Q2-296 — config qa.gen.filter.plant.per_kind)가 있어야 합니다")  # fmt: skip
    if p.plant_rule is None and p.plant_per_kind is not None:
        bad(
            "params.profile",
            "param_invalid",
            "plant_per_kind 는 plant_rule plant-1 과 함께만 받습니다",
        )
    return f


def input_findings(L: QvLoaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    p = L.p
    # 판 3 후보(qg-gen-3)는 판 2 의 모든 규칙을 가짐 — qv-2 가 받음(§35.32 ④)
    rev = G.gen_rev(L.qhdr.get("rule_versions"))
    cands_v2 = rev >= 2
    if cands_v2 != p.v2:
        f.append(F.Finding("inputs.cands_rule", "input_invalid",
                           f"후보 산출 규칙 판({'qg-gen-' + str(rev)})과 검증 규칙 판({p.verify_rule or 'qv-1'})이 맞지 않습니다 — "
                           "판 2·판 3 후보(gen_rule qg-gen-2·qg-gen-3)는 verify_rule qv-2(또는 판 3 판정 필터 qv-3 — §35.36)로, 판 1 후보는 판 1(verify_rule 없음)로 검증합니다(§35.29 ② — coverage 판 2 칸이 판 2 후보 머리를 읽음)"))  # fmt: skip
    if L.qhdr.get("mode") != p.mode:
        f.append(F.Finding("inputs.cands_mode", "input_invalid",
                           f"후보 산출 머리 mode = {L.qhdr.get('mode')!r} ≠ 프로필 mode {p.mode!r} — 한 문항은 한 용도에만(§35.4)"))  # fmt: skip
    want = sorted(
        str(x["content_id"]) for x in L.qhdr.get("inputs") or [] if x.get("role") == "chunks"
    )
    got = sorted(c.content_id for c in L.chunks)
    if want != got:
        f.append(F.Finding("inputs.chunks_same", "input_invalid",
                           f"후보 산출 머리의 청크 입력 {len(want)}개와 이 run 의 chunks {len(got)}개가 다릅니다 — qgen 에 준 청크 산출을 그대로 겁니다"))  # fmt: skip
    if L.leak is None:
        f.append(F.Finding("inputs.leak_list_parts", "input_invalid",
                           "지문 목록(leak_list — eval_leak_fingerprints)이 없습니다 — qverify 는 지문 목록 없이 시작하지 않습니다(§35.13 ③). eval leakprint 의 승인 판을 받아 같은 명령"))  # fmt: skip
    else:
        _lst, lf = LK.load_leak_list(L.leak)
        f += lf
    why = LK.rule_problem()
    if why:
        f.append(F.Finding("inputs.leak_rule", "input_invalid", why))
    if p.mode == "rl":
        f += start_pair_findings(L)
    live = [r for r in L.cand_rows if r.get("status") == "candidate"]
    if p.how == "teacher_vote" or p.verify.method_compare == "teacher_vote":
        short = [
            r["id"] for r in live if int((r.get("self_solve") or {}).get("k") or 0) < VOTE_MIN_K
        ]
        if short:
            f.append(F.Finding("inputs.self_solve_k", "input_invalid",
                               f"teacher_vote 는 31B 재풀이 꼬리표 k ≥ {VOTE_MIN_K} 이 필요합니다 — {len(short)}개 후보가 모자람(예 {short[:2]}). "
                               "qgen 을 self_solve_k = qa.gen.pilot.self_solve_k(4)로 돌린 후보 산출을 겁니다"))  # fmt: skip
    if any(r.get("evidence_attached") for r in live):
        _d, miss = evidence_inputs(L, out)
        if miss:
            f.append(F.Finding("inputs.evidence_found", "input_invalid",
                               f"후보 산출 머리가 가리키는 근거 입력 {len(miss)}개를 출력 루트에서 찾지 못합니다(예 {miss[0]}) — 근거 닫기 글 없이는 판정용 원문을 지을 수 없습니다"))  # fmt: skip
    cids = [
        x.content_id
        for x in (
            L.cands,
            *L.chunks,
            L.registry,
            L.blocklist,
            L.verifier,
            L.student,
            L.leak,
            L.start_mix,
            L.start_trained,
        )
        if x
    ]
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in (L.cands, *L.chunks):
        why = F.rights_action_problem(inp, "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    f += student_findings(L)
    return f


def start_pair_findings(L: QvLoaded) -> list[F.Finding]:
    """inputs.start_trained_pair(§35.13 ①′) — ⓐ ids.json.records_content_id = start_mix content_id ⓑ ids.json.checkpoint 가 null 이 아님."""
    if L.start_mix is None or L.start_trained is None:
        return [F.Finding("inputs.start_trained_pair", "input_invalid",
                          "RL 용도는 start_mix(출발 모델이 학습한 최종 혼합)와 start_trained(그 학습을 출발 저장점과 함께 돌린 sft trained-ids)가 모두 필요합니다")]  # fmt: skip
    d = L.ids_doc or {}
    f: list[F.Finding] = []
    if d.get("records_content_id") != L.start_mix.content_id:
        f.append(F.Finding("inputs.start_trained_pair", "input_invalid",
                           f"start_trained 의 ids.json.records_content_id {d.get('records_content_id')!r} ≠ start_mix content_id {L.start_mix.content_id!r}"))  # fmt: skip
    if not isinstance(d.get("checkpoint"), Mapping) or not d["checkpoint"].get("content_id"):
        f.append(F.Finding("inputs.start_trained_pair", "input_invalid",
                           "start_trained 의 ids.json.checkpoint 가 null 입니다 — 저장점 없이 실행 끝까지 센 산출은 출발 저장점의 「본 기록」과 다를 수 있어 받지 않습니다"
                           "(sft trained-ids 를 RL 출발 저장점과 함께(checkpoint 입력) 다시 돌립니다)"))  # fmt: skip
    if L.trained is None:
        f.append(
            F.Finding(
                "inputs.start_trained_pair",
                "input_invalid",
                "start_trained 에 lists/trained.json 이 없습니다",
            )
        )
    return f


def student_findings(L: QvLoaded) -> list[F.Finding]:
    """student.declared — 학생 체크포인트 chat_template = from_tokenizer(채택 학생 토큰을 학생 틀로 셈)."""
    decl = L.student_ckpt.get("declaration") or {}
    if decl.get("chat_template") != "from_tokenizer":
        return [F.Finding("student.declared", "model_declaration_missing",
                          f"학생 체크포인트 선언 chat_template = {decl.get('chat_template')!r} — from_tokenizer(채택 학생 토큰 셈의 틀)여야 합니다")]  # fmt: skip
    return []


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
    if p.how == "blind2" and p.model is not None and not f:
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
    visible: str
    source: str
    hint: str
    gold: str
    n_first: int
    all_required: bool
    calls: dict[str, dict[str, Any]] = field(
        default_factory=dict
    )  # 자리(b1·b2·u·a.<축>) → 마지막 시도 장부 줄
    tries: Counter[str] = field(default_factory=Counter)
    blind: list[dict[str, Any]] = field(default_factory=list)
    uniq: dict[str, Any] | None = None
    axes: dict[str, Any] = field(default_factory=dict)
    contradictory: int = 0
    verdict: str | None = None  # 검증 단계 처분(pass · pass_split · dropped · verify_missing)
    vreason: str | None = None
    outcome: str | None = None
    reason: str | None = None
    tags: list[str] = field(default_factory=list)
    vote: dict[str, Any] | None = None
    #: 판 3(§35.36) — 처분 줄 검사 결과 · 꼬리표 · 호출마다 (신호, 결측) · 출처 특정 문서 정보 글 · 심은 사본 표지
    checks: dict[str, str] = field(default_factory=dict)
    votes: dict[str, dict[str, Any]] = field(default_factory=dict)
    sig: dict[str, list[tuple[bool | None, str | None]]] = field(default_factory=dict)
    meta: str = ""
    plant: dict[str, Any] | None = None

    @property
    def id(self) -> str:
        return str(self.rec["id"])

    @property
    def form(self) -> str:
        return str(self.rec["form"])

    @property
    def accepted(self) -> bool:
        return self.outcome in ("pass", "pass_split")


def _axis_of(slot: str) -> str:
    """축 자리 a.<축>[~j] → 축 이름(j = 반복 판정 차례 — 판 3 꼬리표)."""
    return slot[2:].split("~", 1)[0] if slot.startswith("a.") else ""


def _yes(v: Any) -> bool | None:
    t = str(v or "").strip().lower()
    if t in ("예", "네", "yes", "y", "true", "참"):
        return True
    if t in ("아니오", "아니요", "no", "n", "false", "거짓"):
        return False
    return None


class Builder:
    """qverify 조립 — 실행(fetch = 끝점)과 사후 검사(fetch = 장부)가 같은 단계 함수를 부름."""

    def __init__(self, p: QverifyParams, L_rows: Sequence[dict[str, Any]], facts: Sequence[dict[str, Any]],
                 chunks: Mapping[str, dict[str, Any]], evidence: Mapping[str, str], *, structured: str,
                 input_sample: bool = False, gen_rev: int = 1) -> None:  # fmt: skip
        self.p = p
        self.structured = structured
        self.chunks, self.evidence, self.gen_rev = chunks, evidence, gen_rev
        live = sorted((r for r in L_rows if r.get("status") == "candidate"), key=lambda r: r["id"])
        self.units_in = len(live)
        if p.limit is not None and not input_sample:
            keep = {
                r["id"]
                for r in sorted(live, key=lambda r: (G.sha(f"qv:{p.seed}:{r['id']}"), r["id"]))[
                    : p.limit
                ]
            }
            live = [r for r in live if r["id"] in keep]
        self.facts = {str(x["id"]): x for x in facts}
        self.all_cands = list(L_rows)
        self.items: list[Item] = []
        for r in live:
            ch = chunks[r["unit"]["chunk_id"]]
            ev = "".join(
                "\n\n[참조 조문 — 같은 문서]\n"
                + evidence.get(a["doc_id"], "")[a["start"] : a["end"]]
                for a in r.get("evidence_attached") or []
            )
            _t, hint, gold = QG.shown_of(r)
            code = r["key_kind"] == "code"
            all_req = p.mode == "rl" or not code or p.verify.mismatch_rule == "all_must_match"
            n_first = (
                1 if (p.mode == "cpt" and code and int(p.profile.blind_solves or 1) == 1) else 2
            )
            self.items.append(
                Item(r, QP.visible(r), str(ch["text"]) + ev, hint, gold, n_first, all_req)
            )
        self.by_id = {it.id: it for it in self.items}
        #: 판 3 — 요청 묶음(판 1 이름·스키마 + 판 3 넷) · 심은 사본(plant-1 — 거름·기록·처분 줄 밖)
        self.pack = QP.PACK_V3 if p.v3 else None
        self.plants: list[Item] = []
        self.cf: dict[str, dict[str, dict[str, Any]]] = {}
        self._memo: dict[str, Any] = {}
        if p.v3:
            for it in self.items:
                it.meta = self._meta(it.rec, chunks)
        if p.plant_rule is not None:
            assert p.plant_per_kind is not None
            rows = {it.id: it.rec for it in self.items}
            srcs = {it.id: it.source for it in self.items}
            copies = PL.draw(list(rows.values()), seed=p.seed, per_kind=int(p.plant_per_kind), mode=p.mode, facts=self.facts,
                             chunk_rows={str(r["unit"]["chunk_id"]): chunks[r["unit"]["chunk_id"]] for r in rows.values()}, sources=srcs)  # fmt: skip
            for c in copies:
                base = self.by_id[str(c["plant"]["base_id"])]
                _t, hint, gold = QG.shown_of(c)
                pit = Item(
                    c,
                    QP.visible(c),
                    base.source,
                    hint,
                    gold,
                    base.n_first,
                    base.all_required,
                    meta=base.meta,
                    plant=dict(c["plant"]),
                )
                self.plants.append(pit)

    @staticmethod
    def _meta(rec: Mapping[str, Any], chunks: Mapping[str, dict[str, Any]]) -> str:
        """판 3 출처 특정 호출의 문서 정보 칸(출처 표지 재료 — src-mark-1 · 원문 밖 메타)."""
        try:
            mk = QS.mark_text(PL.material_of(rec, chunks[rec["unit"]["chunk_id"]]))
        except (KeyError, TypeError, ValueError):
            mk = ""
        return (QP.META_HEAD_V3 + mk) if mk else ""

    def chunk_of(self, rec: Mapping[str, Any]) -> dict[str, Any]:
        return self.chunks[rec["unit"]["chunk_id"]]

    def extra_of(self, rec: Mapping[str, Any]) -> str:
        """qgen 코드 검사의 붙인 근거 글(qgrun._check 의 src_extra 와 같은 꼴)."""
        return "\n".join(
            self.evidence.get(a["doc_id"], "")[a["start"] : a["end"]]
            for a in rec.get("evidence_attached") or []
        )

    def all_items(self) -> list[Item]:
        """조립 단계가 부르는 문항 — 일반 후보 + 심은 사본(사본은 거름·기록·처분 줄·셈 밖)."""
        return self.items + self.plants

    # ── 요청 ──
    def _seed(self, slot: str, attempt: int) -> int:
        base = self.p.verify.seeds[1] if slot == "b2" else self.p.verify.seeds[0]
        j = int(slot.split("~", 1)[1]) if "~" in slot else 1
        return int(base) + VOTE_SEED_STEP * (j - 1) + QV.RETRY_SEED_STEP * (attempt - 1)

    def swapped(self, it: Item) -> tuple[str, str]:
        """편향 짝(swap-1) — 보기 순서를 뒤집은 보이는 글 · 그 글에서의 정답 글자."""
        c = dict(it.rec)
        c["options"] = list(c.get("options") or [])[::-1]
        lt = (it.rec.get("answer") or {}).get("letter")
        gold = QP.LETTERS[3 - QP.LETTERS.index(lt)] if lt in QP.LETTERS else it.gold
        return QP.visible(c), gold

    def _req(self, it: Item, slot: str, attempt: int) -> QV.Req:
        if slot == "bx":
            vis, _g = self.swapped(it)
            pr = QP.prompt("blind", vis, it.source, hint=QP.ANSWER_HINT[it.hint])
            return QV.Req(
                f"blind:{it.id}:{slot}#{attempt}",
                "blind",
                it.id,
                attempt,
                self._seed("b1", attempt),
                pr,
            )
        if slot in ("b1", "b2"):
            kind = "blind"
            pr = QP.prompt("blind", it.visible, it.source, hint=QP.ANSWER_HINT[it.hint])
        elif slot == "u":
            kind = "uniq"
            what, label = self._uniq_labels(it)[1:]
            pr = QP.prompt("uniq", it.visible, it.source, what=what, label=label)
        elif _axis_of(slot) in AX.V3_AXES:
            ax = _axis_of(slot)
            kind = AX.V3_KIND[ax]
            src = it.source + (it.meta if ax == "source_identifiable" else "")
            pr = QP.prompt_v3(kind, it.visible, src)
        else:
            kind = AXES[slot[2:]][0]
            pr = QP.prompt(kind, it.visible, it.source)
        tag = "blind" if kind == "blind" else "uniq" if kind == "uniq" else "axis"
        return QV.Req(
            f"{tag}:{it.id}:{slot}#{attempt}", kind, it.id, attempt, self._seed(slot, attempt), pr
        )

    @staticmethod
    def _uniq_labels(it: Item) -> tuple[list[str], str, str]:
        if it.form in OPT4:
            return list(QP.LETTERS), "보기", "A | B | C | D"
        if it.form == "ox_pair":
            return ["1", "2"], "진술", "1 | 2"
        return ["진술"], "진술", "진술"

    def missing(self, it: Item, slot: str, row: Mapping[str, Any]) -> str | None:
        """결측 꼴(length · empty · form · connect) 또는 None. 축 질문의 라벨 모순도 결측(form)으로(§35.11 ③)."""
        st = row.get("status")
        if st != "ok":
            return "length" if st == "length" else "connect" if st == "connect" else "empty"
        v = QV.parse_payload(row, self.structured, pack=self.pack)
        if v is None:
            return "form"
        if slot.startswith("a.") and _axis_of(slot) in AX.V3_AXES:
            return self._v3(it, slot, v)[1]
        if slot.startswith("a."):
            val, contra = self._axis_value(slot[2:], v)
            if contra:
                return "contradiction"
            if val is None:
                return "form"
        if slot in ("b1", "b2", "bx") and QG.norm_answer(v.get("answer"), it.hint) is None:
            return "form"
        return None

    def stage(
        self,
        fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]],
        name: str,
        want: list[tuple[Item, str]],
    ) -> None:
        """한 단계 — 첫 시도 + 결측이면 다음 씨앗으로 missing_retry 번(§35.11 ⑤)."""
        reqs = [self._req(it, slot, 1) for it, slot in want]
        got = fetch(name, reqs)
        pend = []
        for (it, slot), rq in zip(want, reqs, strict=True):
            row = need(got, rq.id)
            it.calls[slot] = dict(row)
            it.tries[slot] = 1
            if self.missing(it, slot, row):
                pend.append((it, slot))
        for r in range(1, int(self.p.verify.missing_retry) + 1):
            if not pend:
                break
            reqs = [self._req(it, slot, r + 1) for it, slot in pend]
            got = fetch(f"{name}.r{r}", reqs)
            nxt = []
            for (it, slot), rq in zip(pend, reqs, strict=True):
                row = need(got, rq.id)
                it.calls[slot] = dict(row)
                it.tries[slot] = r + 1
                if self.missing(it, slot, row):
                    nxt.append((it, slot))
            pend = nxt

    # ── 맹검 ──
    def _blind(self, it: Item, slot: str) -> dict[str, Any]:
        row = it.calls[slot]
        miss = self.missing(it, slot, row)
        if miss:
            return {"seed": row.get("seed"), "answer": None, "match": None, "missing": miss}
        v = QV.parse_payload(row, self.structured, pack=self.pack) or {}
        ans = QG.norm_answer(v.get("answer"), it.hint)
        return {
            "seed": row.get("seed"),
            "answer": ans,
            "match": bool(ans is not None and QG.agrees(ans, it.gold, it.hint)),
        }

    def decide_blind(self, it: Item) -> None:
        slots = [s for s in ("b1", "b2") if s in it.calls]
        it.blind = [self._blind(it, s) for s in slots]
        if any(b.get("missing") for b in it.blind):
            it.verdict, it.vreason = "verify_missing", None
            return
        m = [bool(b["match"]) for b in it.blind]
        if it.n_first == 1:
            if m[0]:
                it.verdict = "pass"
            elif len(m) == 1:  # 2회째가 필요 없는 경우(all_must_match) — 바로 버림
                it.verdict, it.vreason = "dropped", "blind_mismatch"
            else:
                it.verdict, it.vreason = (
                    ("pass_split", None)
                    if m[1] and not it.all_required
                    else ("dropped", "blind_mismatch")
                )
            return
        if all(m):
            it.verdict = "pass"
        elif any(m) and not it.all_required:
            it.verdict = "pass_split"
        else:
            it.verdict, it.vreason = "dropped", "blind_mismatch"

    def needs_uniq(self, it: Item) -> bool:
        return it.form in OPT4 or (self.p.mode != "cpt" and it.form in ("ox_k", "ox_a", "ox_pair"))

    def decide_uniq(self, it: Item) -> None:
        row = it.calls["u"]
        if self.missing(it, "u", row):
            it.uniq = {"quotes_ok": None, "distinct": None, "ok": None}
            it.verdict, it.vreason = "verify_missing", None
            return
        v = QV.parse_payload(row, self.structured, pack=self.pack) or {}
        labels = self._uniq_labels(it)[0]
        got: dict[str, dict[str, Any]] = {}
        dup = False
        for x in v.get("items") or []:
            if not isinstance(x, Mapping):
                continue
            lab = str(x.get("option") or "").strip().rstrip(".)").strip()
            lab = lab[:1].upper() if it.form in OPT4 and lab else lab
            if lab in got:
                dup = True
            got[lab] = dict(x)
        quotes_ok = (
            (not dup)
            and set(got) == set(labels)
            and all(
                len(P.fold(str(got[lb].get("quote") or ""))) >= 4
                and P.contains(it.source, str(got[lb].get("quote") or ""))
                for lb in labels
            )
        )
        wrong = self._wrong_labels(it)
        wq = [P.fold(str(got.get(lb, {}).get("quote") or "")) for lb in wrong]
        distinct = len(set(wq)) == len(wq)
        it.uniq = {
            "quotes_ok": bool(quotes_ok),
            "distinct": bool(distinct),
            "ok": bool(quotes_ok and distinct),
        }
        if not it.uniq["ok"]:
            it.verdict, it.vreason = "dropped", "uniqueness_failed"

    @staticmethod
    def _wrong_labels(it: Item) -> list[str]:
        a = it.rec["answer"]
        if it.form in OPT4:
            return [x for x in QP.LETTERS if x != a.get("letter")]
        if it.form == "ox_pair":
            return [
                str(i)
                for i, o in enumerate(it.rec.get("options") or [], 1)
                if o.get("from") == "swap"
            ]
        return [] if a.get("truth") else ["진술"]

    # ── 축 ──
    def axes_of(self) -> list[str]:
        if self.p.v3:  # 판 3 — 범위·양태는 인용 축으로 바꾸고 출처 특정·질문 결정성을 더함(§35.36 ③) · 일반 지식은 판 1 호출 그대로(CPT)
            return list(AX.V3_AXES) + (["general_knowledge"] if self.p.mode == "cpt" else [])
        return ["scope_narrow", "modality_same"] + (
            ["general_knowledge"] if self.p.mode == "cpt" else []
        )

    def axis_slots(self) -> list[str]:
        """축 단계의 자리 — 판 3 새 축 넷은 반복 판정 m 번(a.<축>, a.<축>~2 …) · 일반 지식·판 1·2 축은 한 번."""
        out: list[str] = []
        for a in self.axes_of():
            out.append(f"a.{a}")
            if self.p.v3 and a in AX.V3_AXES:
                out += [f"a.{a}~{j}" for j in range(2, self.p.m + 1)]
        return out

    def _v3(self, it: Item, slot: str, v: Mapping[str, Any]) -> tuple[bool | None, str | None]:
        ax = _axis_of(slot)
        return AX.judge(ax, v, rec=it.rec, visible=it.visible, source=it.source, meta=it.meta)

    def _v3_of_row(self, it: Item, slot: str) -> tuple[bool | None, str | None]:
        row = it.calls[slot]
        miss = self.missing(it, slot, row)
        if miss:
            return None, miss
        v = QV.parse_payload(row, self.structured, pack=self.pack) or {}
        return self._v3(it, slot, v)

    def table_ro(self) -> set[str]:
        """판 3 권한 표 판의 보고만 검사(qv.axis.* — §35.36 ②⑥). 판 1·2 는 checks_report_only."""
        ft = self.p.filter_table
        return set(ft.report_only) if ft is not None else set()

    def decide_axes_v3(self, it: Item) -> None:
        """판 3 처분 — 축마다 m 번의 (신호, 결측)을 꼬리표로 · 권한 표 판의 보고만 밖(승격)이면 첫 호출(또는 votes_drop_at_k)로 탈락 · 처분 줄 checks."""
        ro = self.table_ro()
        ft = self.p.filter_table
        kk = ft.votes_drop_at_k if ft is not None else None
        code_ss = (it.rec.get("checks") or {}).get("qg.source_specific") == "pass"
        for ax in self.axes_of():
            if ax == "general_knowledge":
                row = it.calls["a.general_knowledge"]
                st = self.missing(it, "a.general_knowledge", row)
                if st == "contradiction":
                    it.contradictory += 1
                chk = AX.GK_CHECK
                if st:
                    it.axes[ax] = None
                    it.checks[chk] = "skip"
                    it.sig[chk] = [(None, st)]
                    if chk not in ro and it.verdict in ("pass", "pass_split"):
                        it.verdict, it.vreason = "verify_missing", None
                    continue
                v = QV.parse_payload(row, self.structured, pack=self.pack) or {}
                fail = bool(self._axis_value(ax, v)[0])
                it.axes[ax] = not fail
                it.checks[chk] = "fail" if fail else "pass"
                it.sig[chk] = [(fail, None)]
                if fail and chk in ro:
                    it.tags.append(f"report_only:{chk}")
                elif fail and it.verdict in ("pass", "pass_split"):
                    it.verdict, it.vreason = "dropped", AX.PROMOTABLE_V3[chk]
                continue
            chk = AX.V3_CHECK[ax]
            res = [
                self._v3_of_row(it, f"a.{ax}" + (f"~{j}" if j > 1 else ""))
                for j in range(1, self.p.m + 1)
            ]
            it.sig[chk] = res
            it.votes[chk] = {"m": len(res), "k": sum(1 for x, mi in res if mi is None and x is True),
                             "missing": sum(1 for _x, mi in res if mi is not None)}  # fmt: skip
            first, miss1 = res[0]
            if ax == "source_identifiable" and code_ss:
                it.checks[chk] = (
                    "skip"  # 코드(qg.source_specific = pass)가 이미 판정 — 호출 결과는 꼬리표에 보조 기록(§35.36 ③)
                )
                continue
            it.checks[chk] = (
                "skip" if (miss1 is not None or first is None) else ("fail" if first else "pass")
            )
            sig, miss = self._decision(res, kk)
            if sig and chk in ro:
                it.tags.append(f"report_only:{chk}")
            if chk in ro or it.verdict not in ("pass", "pass_split"):
                continue
            if miss:
                it.verdict, it.vreason = "verify_missing", None
            elif sig:
                it.verdict, it.vreason = "dropped", AX.PROMOTABLE_V3[chk]

    @staticmethod
    def _decision(
        res: Sequence[tuple[bool | None, str | None]], k_at: int | None
    ) -> tuple[bool, bool]:
        """(결함 신호, 결측) — k_at 없으면 첫 호출 · 있으면 결측 아닌 호출의 신호 수 ≥ k_at(모두 결측이면 결측)."""
        if k_at is None:
            return bool(res[0][1] is None and res[0][0]), res[0][1] is not None
        ok = [x for x, mi in res if mi is None]
        return sum(1 for x in ok if x is True) >= k_at, not ok

    def note_checks(self, it: Item) -> None:
        """판 3 처분 줄 checks 의 맹검·유일성 칸(호출이 돈 것만)."""
        if it.blind:
            it.checks["qv.blind"] = (
                "skip"
                if any(b.get("missing") for b in it.blind)
                else ("fail" if it.vreason == "blind_mismatch" else "pass")
            )
        if it.uniq is not None:
            it.checks["qv.uniqueness"] = (
                "skip" if it.uniq.get("ok") is None else ("pass" if it.uniq["ok"] else "fail")
            )

    # ── 반사실 처분(리뷰 101120Z ① — 축별 · 거름까지 다시 셈) ──
    def cf_variants(self) -> list[tuple[str, str, Callable[[Item], str | None]]]:
        """(변형 이름, 처분 줄 사유로 쓸 검사 이름, 문항 → 「drop」 | 「missing」 | None). 권한 표의 보고만 검사마다 첫 호출 · m > 1 이면 k ≥ t 도."""
        ro = self.table_ro()
        out: list[tuple[str, str, Callable[[Item], str | None]]] = []

        def first_of(chk: str) -> Callable[[Item], str | None]:
            def f(it: Item) -> str | None:
                if chk == AX.V3_CHECK["source_identifiable"] and it.checks.get(chk) == "skip" and \
                        (it.rec.get("checks") or {}).get("qg.source_specific") == "pass":  # fmt: skip
                    return None
                r = it.sig.get(chk) or [(None, None)]
                x, mi = r[0]
                return "missing" if mi is not None else ("drop" if x else None)

            return f

        def at_k(chk: str, t: int) -> Callable[[Item], str | None]:
            def f(it: Item) -> str | None:
                if (it.rec.get("checks") or {}).get(
                    "qg.source_specific"
                ) == "pass" and chk == AX.V3_CHECK["source_identifiable"]:
                    return None
                sig, miss = self._decision(it.sig.get(chk) or [(None, None)], t)
                return "missing" if miss else ("drop" if sig else None)

            return f

        names = [AX.V3_CHECK[a] for a in AX.V3_AXES] + (
            [AX.GK_CHECK] if self.p.mode == "cpt" else []
        )
        for chk in names:
            if chk not in ro:
                continue
            out.append((chk, chk, first_of(chk)))
            if self.p.m > 1 and chk != AX.GK_CHECK:
                out += [(f"{chk}@k>={t}", chk, at_k(chk, t)) for t in range(1, self.p.m + 1)]
        return out

    def counterfactuals(self, refilter: Callable[[], Any]) -> None:
        """변형마다 — 검증 처분이 통과인 문항에 그 검사의 탈락 권한을 준 뒤 거름(차단·겹침·근접 중복·자리 고르기)을 다시 돌려 최종 처분을 셈.
        실제 처분과 다른 문항만 self.cf[id][변형] = {status, reason?}(사유 = 검사 이름 · 닫힌 목록 밖 칸). 끝나면 실제 상태로 되돌림."""
        snap = {
            it.id: (it.verdict, it.vreason, it.outcome, it.reason, list(it.tags))
            for it in self.items
        }
        for var, chk, sig in self.cf_variants():
            for it in self.items:
                if it.verdict in ("pass", "pass_split"):
                    s_ = sig(it)
                    if s_ == "missing":
                        it.verdict, it.vreason = "verify_missing", None
                    elif s_ == "drop":
                        it.verdict, it.vreason = "dropped", chk
            refilter()
            for it in self.items:
                a = snap[it.id]
                if (it.outcome, it.reason) != (a[2], a[3]):
                    self.cf.setdefault(it.id, {})[var] = {
                        "status": it.outcome,
                        **({"reason": it.reason} if it.outcome == "dropped" else {}),
                    }
            for it in self.items:
                it.verdict, it.vreason, it.outcome, it.reason, tags = snap[it.id]
                it.tags = list(tags)

    @staticmethod
    def _axis_value(axis: str, v: Mapping[str, Any]) -> tuple[bool | None, bool]:
        """(축 「실패」 여부 — 범위 빠짐 예 · 양태 다름 · 일반 지식 아님, 라벨 모순). 라벨을 못 읽으면 (None, False)."""
        if axis == "scope_narrow":
            y = _yes(v.get("omitted"))
            q = str(v.get("missing_quote") or "").strip()
            if y is None:
                return None, False
            return y, (y and not q) or (not y and bool(q))
        if axis == "modality_same":
            y = _yes(v.get("same"))
            a, b = (
                P.fold(str(v.get("source_modality") or "")),
                P.fold(str(v.get("question_modality") or "")),
            )
            if y is None:
                return None, False
            contra = bool(a and b) and ((y and a != b) or (not y and a == b))
            return (not y), contra
        y = _yes(v.get("general"))
        return (None, False) if y is None else ((not y), False)

    def decide_axes(self, it: Item) -> None:
        ro = set(self.p.checks_report_only)
        for ax in self.axes_of():
            slot = f"a.{ax}"
            row = it.calls[slot]
            st = self.missing(it, slot, row)
            if st == "contradiction":
                it.contradictory += 1
            if st:
                it.axes[ax] = None
                if AXES[ax][1] not in ro and it.verdict in ("pass", "pass_split"):
                    it.verdict, it.vreason = "verify_missing", None
                continue
            v = QV.parse_payload(row, self.structured, pack=self.pack) or {}
            fail = bool(self._axis_value(ax, v)[0])
            it.axes[ax] = {
                "scope_narrow": fail,
                "modality_same": not fail,
                "general_knowledge": not fail,
            }[ax]
            if fail and AXES[ax][1] in ro:
                it.tags.append(f"report_only:{AXES[ax][1]}")
            elif fail and it.verdict in ("pass", "pass_split"):
                it.verdict, it.vreason = "dropped", AXES[ax][2]

    # ── teacher_vote ──
    @staticmethod
    def vote_of(rec: Mapping[str, Any]) -> dict[str, Any]:
        """31B 재풀이 꼬리표 → 종전 추천 처분(§35.17 ③ — k = 4 다수결 = 정답 그리고 인용 일치 ≥ 1)."""
        ss = rec.get("self_solve") or {}
        k, agree, qok = (
            int(ss.get("k") or 0),
            int(ss.get("agree") or 0),
            int(ss.get("quote_ok") or 0),
        )
        ok = k >= VOTE_MIN_K and agree * 2 > k and qok >= 1
        why = (
            None
            if ok
            else (
                "vote:k_short"
                if k < VOTE_MIN_K
                else "vote:no_majority"
                if agree * 2 <= k
                else "vote:no_quote"
            )
        )
        return {"k": k, "agree": agree, "quote_ok": qok, "ok": ok, "why": why}

    # ── 거름(호출 없음) ──
    def _once(self, key: tuple[str, str], fn: Callable[[], Any]) -> Any:
        """같은 Builder 안에서 같은 문항의 거름 대조를 한 번만(반사실 처분이 거름을 여러 번 돌림 — 결과 바이트는 그대로)."""
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def filters(
        self, *, leak: LK.NdbRule | None, bl_keys: set[str], xmode: dict[str, Any] | None
    ) -> dict[str, Any]:
        """⑤ 차단·지문 → 용도 간 겹침 → 근접 중복 → 문서 간 같은 토큰열 → 자리 고르기. 처분이 pass·pass_split 인 것만 대상."""
        stats: dict[str, Any] = {"leak": {"checked": 0, "exact": 0, "band": 0, "by_part": {}, "unscannable": 0, "blocklist": 0},
                                 "xmode": {"question": 0, "fact": 0, "both": 0, "by_origin": {"qgen": 0, "existing": 0}, "dropped": 0}}  # fmt: skip
        for it in self.items:
            it.outcome, it.reason = it.verdict, it.vreason
        live = [it for it in self.items if it.accepted]
        lk = stats["leak"]
        for it in live:
            q = QP._q(it.rec)  # noqa: SLF001 — 같은 회차 모듈의 질문 꼴
            opts = [str(o["text"]) for o in it.rec.get("options") or []]
            # §35.13 ③ 대조 글 — 구조 칸의 ndb-text-1 꺼내기(4지 = 질문 + 보기 · O/X = 진술 · 단답 = 질문 — 모든 용도 같음)
            ct = self._once(("ct", it.id), lambda q=q, opts=opts: LK.compare_text(q, opts))
            if ct is None:
                lk["unscannable"] += 1
                it.outcome, it.reason = "dropped", "unscannable"
                continue
            lk["checked"] += 1
            if self._once(
                ("bl", it.id),
                lambda q=q, it=it: LK.blocklist_hit(
                    q, str(it.rec["answer"].get("text") or ""), bl_keys
                ),
            ):
                lk["blocklist"] += 1
                it.outcome, it.reason = "dropped", "blocklist"
                it.tags.append("blocklist:derived")
                continue
            h = (
                self._once(("ndb", it.id), lambda ct=ct: leak.hit(*ct))
                if leak is not None
                else None
            )
            if h is not None:
                lk[h[0]] += 1
                lk["by_part"][h[1]] = lk["by_part"].get(h[1], 0) + 1
                it.outcome, it.reason = "dropped", "blocklist"
                it.tags.append(f"ndb:{h[0]}")
        if xmode is not None:
            xs = stats["xmode"]
            for it in [x for x in self.items if x.accepted]:
                qk = LK.stem_key(QP._q(it.rec))  # noqa: SLF001
                fk = LK.fact_key(
                    it.rec["unit"].get("source_doc_id"), it.rec["answer"]["sentence"]["text"]
                )
                hq = qk is not None and qk in xmode["q"]
                hf = fk is not None and fk in xmode["f"]
                if hq or hf:
                    xs["both" if hq and hf else "question" if hq else "fact"] += 1
                    org = xmode["q"].get(qk) if hq else xmode["f"].get(fk)
                    xs["by_origin"][org] += 1
                    xs["dropped"] += 1
                    it.outcome, it.reason = "dropped", "used_in_sft"
        rank = {"pass": 0, "pass_split": 1}
        order = sorted(
            (x for x in self.items if x.accepted), key=lambda x: (rank[str(x.outcome)], x.id)
        )
        kept: dict[str, list[tuple[set[str], Item]]] = {}
        facts_kept: set[str] = set()
        for it in order:
            g = grams(QP._q(it.rec))  # noqa: SLF001
            if self.p.mode != "cpt" and it.rec["fact_id"] in facts_kept:
                it.outcome, it.reason = "dropped", "dedup"
                it.tags.append("dedup:same_fact")
                continue
            near = next(
                (
                    o
                    for gs, o in kept.get(it.form, [])
                    if jaccard(g, gs) >= DEDUP_JACCARD and o.rec["slot_id"] != it.rec["slot_id"]
                ),
                None,
            )
            if near is not None:
                it.outcome, it.reason = "dropped", "dedup"
                it.tags.append("dedup:near")
                continue
            kept.setdefault(it.form, []).append((g, it))
            facts_kept.add(str(it.rec["fact_id"]))
        groups: dict[tuple[str, str, str], list[Item]] = {}
        for it in (x for x in self.items if x.accepted):
            key = (
                it.form,
                K.norm1(str(it.rec["answer"].get("text") or "")),
                K.norm1(it.rec["answer"]["sentence"]["text"]),
            )
            groups.setdefault(key, []).append(it)
        for xs_ in groups.values():
            docs = sorted({str(x.rec["unit"].get("source_doc_id")) for x in xs_})
            if len(docs) > 1:
                for x in xs_:
                    if str(x.rec["unit"].get("source_doc_id")) != docs[0]:
                        x.outcome, x.reason = "dropped", "dedup"
                        x.tags.append("dedup:cross_doc")
        by_slot: dict[str, list[Item]] = {}
        for it in (x for x in self.items if x.accepted):
            by_slot.setdefault(str(it.rec["slot_id"]), []).append(it)
        for xs_ in by_slot.values():
            if self.p.v2:  # qv-pick-2(§35.27 ⑤): 정답 확정성 → 답 비노출(노출 몫 작은 쪽) → id(같은 자리 = 같은 꼴이라 꼴 다양화 기여는 같음)
                xs_.sort(key=lambda x: (rank[str(x.outcome)], exposure_of(x.rec) or 0.0, x.id))
            else:
                xs_.sort(key=lambda x: (rank[str(x.outcome)], x.id))
            for x in xs_[1:]:
                x.outcome, x.reason = "dropped", "dedup"
                x.tags.append("dedup:slot_pick")
        for it in self.items:
            if (
                it.outcome == "pass_split" or it.verdict == "pass_split"
            ) and "blind_split" not in it.tags:
                it.tags.append("blind_split")
        return stats


def grams(text: str) -> set[str]:
    t = K.norm1(text)
    if len(t) < DEDUP_N:
        return {t} if t else set()
    return {t[i : i + DEDUP_N] for i in range(len(t) - DEDUP_N + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    i = len(a & b)
    return i / (len(a) + len(b) - i)


def need(calls: Mapping[str, Mapping[str, Any]], cid: str) -> Mapping[str, Any]:
    row = calls.get(cid)
    if row is None:
        raise LedgerMissing(cid)
    return row


def drive(B: Builder, fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]]) -> None:
    """단계 순서 하나 — 실행(fetch = 끝점)과 사후 검사(fetch = 장부)가 같은 순서로 부름."""
    if B.p.how == "teacher_vote":
        for it in B.items:
            it.vote = B.vote_of(it.rec)
            it.verdict, it.vreason = (
                ("pass", None) if it.vote["ok"] else ("dropped", "blind_mismatch")
            )
            if not it.vote["ok"]:
                it.tags.append(str(it.vote["why"]))
        return
    every = B.all_items()  # 일반 후보 + 심은 사본(판 3 plant-1 — 없으면 B.items 그대로)
    first = [(it, "b1") for it in every] + [(it, "b2") for it in every if it.n_first == 2]
    first.sort(key=lambda t: (t[0].id, t[1]))
    B.stage(fetch, "blind", first)
    second = []
    for it in every:
        if (
            it.n_first == 1
            and not B.missing(it, "b1", it.calls["b1"])
            and not B._blind(it, "b1")["match"]
            and not it.all_required
        ):  # noqa: SLF001
            second.append((it, "b2"))
    B.stage(fetch, "blind_b", second)
    for it in every:
        B.decide_blind(it)
    if B.p.v3 and B.p.bias_probe is not None:  # 장부 D2-1285 ② — 편향 짝(보고만 · 일반 후보 4지만)
        bx = [
            (it, "bx")
            for it in B.items
            if it.form in OPT4 and "b1" in it.calls and not B.missing(it, "b1", it.calls["b1"])
        ]
        B.stage(fetch, "bias", bx)
    uq = [(it, "u") for it in every if it.verdict in ("pass", "pass_split") and B.needs_uniq(it)]
    B.stage(fetch, "uniq", uq)
    for it, _s in uq:
        B.decide_uniq(it)
    ax = [
        (it, slot)
        for it in every
        if it.verdict in ("pass", "pass_split")
        for slot in B.axis_slots()
    ]
    B.stage(fetch, "axes", ax)
    for it in every:
        if B.p.v3:
            B.note_checks(it)
        if it.verdict in ("pass", "pass_split"):
            (B.decide_axes_v3 if B.p.v3 else B.decide_axes)(it)
    if B.p.verify.method_compare == "teacher_vote":
        for it in B.items:
            it.vote = B.vote_of(it.rec)


# ═════════════════════════════ 산출 ═════════════════════════════


def input_is_sample(L: QvLoaded) -> bool:
    return M.is_sample_artifact(L.cands.manifest, L.cands.dir)


def use_of(L: QvLoaded) -> str:
    """파일럿 표본(chunk sample 산출) 계보면 pilot_only(혼합 금지 — §35.5) · 아니면 train."""
    for inp in L.chunks:
        cm = F.read_json(inp.dir / "chunks.json") if (inp.dir / "chunks.json").is_file() else {}
        if cm.get("command") == "sample":
            return "pilot_only"
    return "train"


def input_list(L: QvLoaded) -> list[dict[str, str]]:
    xs = (
        [("cands", L.cands)]
        + [("chunks", c) for c in L.chunks]
        + [("registry", L.registry), ("blocklist", L.blocklist)]
    )
    xs += [(r, x) for r, x in (("leak_list", L.leak), ("verifier", L.verifier), ("student", L.student), ("start_mix", L.start_mix),
                               ("start_trained", L.start_trained)) if x is not None]  # fmt: skip
    return [{"role": r, "content_id": i.content_id} for r, i in xs]


def parents_of(L: QvLoaded) -> list[dict[str, str]]:
    return (
        [{"role": "cands", "content_id": L.cands.content_id}]
        + [{"role": "chunks", "content_id": c.content_id} for c in L.chunks]
        + [{"role": "registry", "content_id": L.registry.content_id}]
    )


def xmode_keys(L: QvLoaded) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """RL — 출발 모델이 실제 학습한 기록(start_mix ∩ lists/trained.json)의 질문·사실 열쇠 → 처음 본 계보(qgen | existing)."""
    if L.p.mode != "rl" or L.start_mix is None or L.trained is None:
        return None, None
    q: dict[str, str] = {}
    fk: dict[str, str] = {}
    n = unrec = 0
    for r in LK.iter_trained(L.start_mix, L.trained):
        n += 1
        a, b, is_qg = LK.record_keys(r)
        org = "qgen" if is_qg else "existing"
        if a is not None:
            q.setdefault(a, org)
        if b is None:
            unrec += 1
        else:
            fk.setdefault(b, org)
    d = L.ids_doc or {}
    ck = d.get("checkpoint") or {}
    start = {
        "trace_content_id": (d.get("run") or {}).get("trace_content_id"),
        "checkpoint": {
            "content_id": ck.get("content_id"),
            "role": ck.get("role"),
            "step": ck.get("step"),
        },
        "steps_counted": (d.get("steps") or {}).get("counted"),
        "records_content_id": d.get("records_content_id"),
        "init_content_id": d.get("init_content_id"),
    }
    info = {"start": start, "start_mix": L.start_mix.content_id, "start_trained": L.start_trained.content_id if L.start_trained else None,
            "trained_records": (d.get("counts") or {}).get("trained"), "records_seen": n, "question_keys": len(q), "fact_keys": len(fk),
            "fact_key_unrecoverable": unrec}  # fmt: skip
    return {"q": q, "f": fk}, info


def record_of(
    it: Item, *, p: QverifyParams, facts: Mapping[str, Any], verifier: Mapping[str, Any], use: str
) -> dict[str, Any]:
    r = it.rec
    u, a = r["unit"], r["answer"]
    q = QP._q(r)  # noqa: SLF001
    if p.mode == "cpt":
        user, asst = QP.cpt_visible(r), QP.cpt_answer(r)
    else:
        user, asst = QP.user_turn(r), QP.answer_line(r)
    g = r["gen"]
    gen: dict[str, Any] = {
        "unit_id": u["chunk_id"], "unit_key": u.get("unit_key"), "source_doc_id": u.get("source_doc_id"), "chunk_sha256": u["chunk_sha256"],
        "use": use, "attempt": g.get("attempt"), "generator": dict(g["model"]), "form": r["form"], "fact_id": r["fact_id"], "slot_id": r["slot_id"],
        "answer": {"span": a.get("text"), "start": a.get("start"), "end": a.get("end"), "sentence": a["sentence"]["text"],
                   "sentence_start": a["sentence"]["start"], "sentence_end": a["sentence"]["end"]},
        "prompt": dict(g.get("prompt") or {}), "sampling": dict(g.get("sampling") or {}),
        "checks": {k: v for k, v in (r.get("checks") or {}).items() if v in ("pass", "skip")},
    }  # fmt: skip
    if r.get("options") is not None:
        gen["options"] = [dict(o) for o in r["options"]]
    if a.get("truth") is not None:
        gen["truth"] = bool(a["truth"])
    if a.get("letter") is not None:
        gen["letter"] = a["letter"]
    if r.get("swap") is not None:
        gen["swap"] = dict(r["swap"])
    if r.get("evidence_attached"):
        gen["evidence_attached"] = [dict(x) for x in r["evidence_attached"]]
    if p.v2:  # 판 2 — 고른 후보의 답 노출 몫(meta.gen.pick · §35.27 ⑤)
        gen["pick"] = {"rule": PICK_RULE_V2, "exposure": exposure_of(r)}
    fact = facts.get(str(r["fact_id"])) or {}
    verify: dict[str, Any] = {
        "verifier": dict(verifier),
        "blind": [
            {"seed": b["seed"], "answer": b["answer"], "match": b["match"]} for b in it.blind
        ],
        "axes": {
            ax: it.axes.get(ax)
            for ax in (
                ["scope_narrow", "modality_same"]
                + (["general_knowledge"] if p.mode == "cpt" else [])
            )
        },
        "outcome": it.outcome,
        "rule_ref": QV_RULE,
    }
    if it.uniq is not None:
        verify["uniqueness"] = {"quotes_ok": it.uniq["quotes_ok"], "distinct": it.uniq["distinct"]}
    if it.vote is not None and p.how == "teacher_vote":
        verify["vote"] = {
            "k": it.vote["k"],
            "agree": it.vote["agree"],
            "quote_ok": it.vote["quote_ok"],
            "rule_ref": VOTE_RULE,
        }
    qg: dict[str, Any] = {
        "mode": p.mode, "slot_id": r["slot_id"], "key_kind": r["key_kind"],
        "fact": {"kind": fact.get("kind"), "scope": (fact.get("scope") or {}).get("text")},
        "verify": verify, "tags": sorted(set(it.tags) | set(r.get("tags") or [])), "chance": G.QG_FORMS_V1[r["form"]]["chance"],
    }  # fmt: skip
    if r.get("self_solve") is not None:
        qg["self_solve"] = {"k": r["self_solve"]["k"], "agree": r["self_solve"]["agree"]}
    return {
        "id": it.id,
        "task_name": f"qgen.{p.mode}.{r['form']}",
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": asst}],
        "meta": {
            "source": u.get("source"), "source_doc_id": u.get("source_doc_id"), "unit_key": u.get("unit_key"),
            "group_id": f"doc:{u.get('source_doc_id')}", "split": "train", "rule_version": QV_RULE,
            "qa": {"question": q, "answer": asst}, "gen": gen, "qgen": qg,
        },
    }  # fmt: skip


def verifier_identity(p: QverifyParams, served: Mapping[str, Any] | None) -> dict[str, Any]:
    if p.how == "teacher_vote":
        return {"name": VOTE_NAME, "served_model": None}
    m = p.model
    assert m is not None
    return {"name": m.name, "served_model": (served or {}).get("endpoint_model")}


def qgen_cost(L_cands_dir: Path, qhdr: Mapping[str, Any]) -> dict[str, Any]:
    """부모 qgen 의 own(§35.15 — 남의 cumulative 를 다시 더하지 않음): 내용 머리 cost.own + measure 의 gpu_seconds(기계 값 — 내용 밖)."""
    c = qhdr.get("cost") or {}
    own = dict(c.get("own") or {})
    if (
        not own and "gen_calls" in c
    ):  # R-qg2 보정 전 qgen 산출(cost = {gen_calls, gen_tokens{prompt, output}})
        gt = c.get("gen_tokens") or {}
        own = {
            "gen_calls": c.get("gen_calls"),
            "gen_tokens": {"in": gt.get("prompt"), "out": gt.get("output")},
            "verify_calls": 0,
        }
    meas = (
        F.read_json(L_cands_dir / M.MEASURES_NAME)
        if (L_cands_dir / M.MEASURES_NAME).is_file()
        else {}
    )
    mc = meas.get("respgen.qgen.cost") or {}
    gpu = (
        (mc.get("own") or {}).get("gpu_seconds")
        if isinstance(mc.get("own"), Mapping)
        else mc.get("gpu_seconds")
    )
    return {"own": own, "gpu_seconds": gpu}


def outputs(B: Builder, L: QvLoaded, calls: Mapping[str, Mapping[str, Any]], *, served: Mapping[str, Any] | None, structured: str,
            stats: Mapping[str, Any], xinfo: Mapping[str, Any] | None, leak_rule: str | None, student_tokens: int | None,
            use: str) -> dict[str, Any]:  # fmt: skip
    """(기록 줄, 호출 장부 줄, qverify.json 머리, 처분 줄) — 내용 파일의 재료(결정적)."""
    p = B.p
    ver = verifier_identity(p, served)
    recs = [
        record_of(it, p=p, facts=B.facts, verifier=ver, use=use) for it in B.items if it.accepted
    ]
    recs.sort(key=lambda r: r["id"])
    oc = Counter(str(it.outcome) for it in B.items)
    dr = Counter(str(it.reason) for it in B.items if it.outcome == "dropped")
    live4 = [r for r in recs if r["meta"]["gen"]["form"] in OPT4]
    by_letter = {
        lt: sum(1 for r in live4 if r["meta"]["gen"].get("letter") == lt) for lt in QP.LETTERS
    }
    vrows = [x for x in calls.values()]
    us = [x.get("usage") or {} for x in vrows]
    rt = [u.get("reasoning_tokens") for u in us if u.get("reasoning_tokens") is not None]
    qc = qgen_cost(L.cands.dir, L.qhdr)
    own = {"gen_calls": 0, "gen_tokens": {"in": 0, "out": 0}, "verify_calls": len(vrows),
           "verify_tokens": {"in": sum(int(u.get("prompt_tokens") or 0) for u in us), "out": sum(int(u.get("completion_tokens") or 0) for u in us),
                             "reasoning": sum(int(x) for x in rt) if rt else None}}  # fmt: skip
    q_own = qc["own"]
    header = {
        "command": COMMAND, "mode": p.mode, "method": p.how, "method_compare": p.verify.method_compare if p.how == "blind2" else None,
        "rule_versions": rules_of(p), "prompt_pack_sha256": QP.pack_sha256(),
        "profile": p.profile.model_dump(mode="json"), "verify": p.verify.model_dump(mode="json"),
        "checks_report_only": list(p.checks_report_only), "inputs": input_list(L), "use": use,
        "cands": {"content_id": L.cands.content_id, "generator": L.qhdr.get("generator"), "in": B.units_in, "taken": len(B.items)},
        "verifier": {**ver, "repo": p.model.repo if p.model is not None else None,
                     "reference": bool(p.model is not None and p.model.name in (p.reference_verifiers or [])),
                     "served": dict(served) if served else None, "structured": structured if p.how == "blind2" else None},
        "counts": {"in": len(B.items), "pass": oc.get("pass", 0), "pass_split": oc.get("pass_split", 0), "verify_missing": oc.get("verify_missing", 0),
                   "dropped": {k: v for k, v in sorted(dr.items())}},
        "leak": {"list_content_id": L.leak.content_id if L.leak else None, "rule": leak_rule, "checked_here": True,
                 "hits": {"exact": stats["leak"]["exact"], "band": stats["leak"]["band"], "by_part": dict(sorted(stats["leak"]["by_part"].items()))},
                 "unscannable": stats["leak"]["unscannable"], "blocklist": stats["leak"]["blocklist"], "blocklist_content_id": L.blocklist.content_id},
        "xmode": ({"rule": LK.XMODE_RULE, **dict(xinfo)} if xinfo is not None else None),
        "shuffle": {"by_letter": by_letter},
        "balance": balance_of([it.rec for it in B.items if it.rec["form"] in OPT4], live4, p.mode),
        "cost": {"own": own, "cumulative": {"gen_calls": int(q_own.get("gen_calls") or 0) + 0,
                                             "verify_calls": int(q_own.get("verify_calls") or 0) + own["verify_calls"]},
                 "accepted": {"records": len(recs), "student_tokens": student_tokens},
                 "gpu_seconds_at": "measure respgen.qverify.cost(기계 값 — 내용 밖)"},
    }  # fmt: skip
    outcomes = [{"id": it.id, "status": it.outcome, **({"reason": it.reason} if it.outcome == "dropped" else {}), "tags": sorted(set(it.tags))}
                for it in sorted(B.items, key=lambda x: x.id)]  # fmt: skip
    if p.v3:  # 판 3 처분 줄(§35.36 ②④ · 리뷰 101120Z ①) — 검사마다 결과 · 꼬리표 · 실제와 다른 반사실 처분만
        header["judge_pack"] = judge_pack(p)
        header["bias"] = bias_of(B)
        for o_, it in zip(outcomes, sorted(B.items, key=lambda x: x.id), strict=True):
            o_["checks"] = dict(sorted(it.checks.items()))
            o_["votes"] = {k: dict(v) for k, v in sorted(it.votes.items())}
            o_["cf"] = {k: dict(v) for k, v in sorted(B.cf.get(it.id, {}).items())}
    return {
        "records": recs,
        "calls": sorted((dict(x) for x in calls.values()), key=lambda r: r["id"]),
        "header": header,
        "outcomes": outcomes,
    }


def bias_of(B: Builder) -> dict[str, Any] | None:
    """판정자 편향 짝 swap-1(장부 D2-1285 ②) — 첫 맹검 일치와 보기 순서 뒤집은 맹검 일치가 다른 몫 · 정답 보기 길이 차이 칸(정답 − 오답 평균, 접은 글자)·정답 위치별."""
    if not (B.p.v3 and B.p.bias_probe):
        return None
    rows = []
    for it in sorted(B.items, key=lambda x: x.id):
        if "bx" not in it.calls or B.missing(it, "bx", it.calls["bx"]):
            continue
        v = QV.parse_payload(it.calls["bx"], B.structured, pack=B.pack) or {}
        _vis, gold = B.swapped(it)
        a = QG.norm_answer(v.get("answer"), it.hint)
        m2 = bool(a is not None and QG.agrees(a, gold, it.hint))
        m1 = bool(B._blind(it, "b1")["match"])  # noqa: SLF001
        opts = [len(P.fold(str(o.get("text") or ""))) for o in it.rec.get("options") or []]
        lt = (it.rec.get("answer") or {}).get("letter")
        gi = QP.LETTERS.index(lt) if lt in QP.LETTERS else None
        diff = (
            None
            if gi is None or len(opts) != 4
            else opts[gi] - sum(x for j, x in enumerate(opts) if j != gi) / 3
        )
        rows.append((m1 != m2, diff, lt))

    def bin_(d: float | None) -> str:
        return "unknown" if d is None else ("le_-5" if d <= -5 else "ge_5" if d >= 5 else "mid")

    by_bin: dict[str, dict[str, int]] = {}
    by_pos: dict[str, dict[str, int]] = {}
    for flip, d, lt in rows:
        for tbl, k in ((by_bin, bin_(d)), (by_pos, str(lt))):
            x = tbl.setdefault(k, {"n": 0, "flips": 0})
            x["n"] += 1
            x["flips"] += int(flip)
    n, fl = len(rows), sum(1 for r in rows if r[0])
    return {"rule": B.p.bias_probe, "n": n, "flips": fl, "flip_share": round(fl / n, 6) if n else None,
            "by_length_bin": dict(sorted(by_bin.items())), "by_gold_position": dict(sorted(by_pos.items())),
            "note": "보기 순서 뒤집기 짝 — 같은 모델·같은 씨앗의 편향 측정(독립 감사자 아님 · 처분에 쓰지 않음) · 길이 칸 = 정답 보기 글자 − 오답 평균(≤ −5 · 사이 · ≥ 5)"}  # fmt: skip


def judge_pack(p: QverifyParams) -> dict[str, Any]:
    """판정 지시판(§35.36 ⑧ 1 · ⑦ ④ 변경점 — 생산 샤드는 당시 판을 산출 머리에 보존 · D2-1276)."""
    ft = p.filter_table
    return {"verify_rule": p.verify_rule, "prompts_sha256": QP.pack_sha256_v3(),
            "filter_table": ft.model_dump(mode="json") if ft is not None else None, "votes_m": p.m,
            "plant": {"rule": p.plant_rule, "per_kind": p.plant_per_kind} if p.plant_rule else None, "bias_probe": p.bias_probe}  # fmt: skip


def planted_rows(B: Builder) -> list[dict[str, Any]]:
    """qv_report.planted(§35.36 ⑥ 4) — 사본마다 코드 행(ⓐ) · 검증 호출 행(ⓑ) · 처분. 글 없음."""
    out: list[dict[str, Any]] = []
    for it in sorted(B.plants, key=lambda x: x.id):
        pl = it.plant or {}
        base = B.by_id[str(pl["base_id"])]
        code = PL.code_checks(it.rec, base.rec, fact=B.facts.get(str(base.rec["fact_id"])), chunk_row=B.chunk_of(base.rec),
                              src_extra=B.extra_of(base.rec), rev=B.gen_rev, mode=B.p.mode)  # fmt: skip
        ver: dict[str, dict[str, Any]] = {}
        if it.blind:
            ver["qv.blind"] = {"m": len(it.blind), "k": sum(1 for b in it.blind if b.get("match") is False),
                               "missing": sum(1 for b in it.blind if b.get("missing"))}  # fmt: skip
        if it.uniq is not None:
            ver["qv.uniqueness"] = {
                "m": 1,
                "k": int(it.uniq.get("ok") is False),
                "missing": int(it.uniq.get("ok") is None),
            }
        for chk, res in sorted(it.sig.items()):
            ver[chk] = {
                "m": len(res),
                "k": sum(1 for x, mi in res if mi is None and x is True),
                "missing": sum(1 for _x, mi in res if mi is not None),
            }
        out.append({"plant_id": it.id, "base_id": str(pl["base_id"]), "kind": str(pl["kind"]),
                    "detected": {"code": code, "verifier": ver, "disposition": it.verdict, "reason": it.vreason}})  # fmt: skip
    return out


def planted_measure(rows: Sequence[Mapping[str, Any]], mode: str) -> dict[str, Any]:
    """respgen.qverify.planted{by_kind{planted, code_detected, verifier_detected, verifier_signal}} — 코드 = 그 종류의 해당 검사 fail ·
    검증 = 처분 탈락(권한) · 신호 = 그 종류에 대응하는 검증 호출 가운데 하나라도 결함 신호(보고만 포함)."""
    sig_of = {"scope_widen": ("qv.axis.scope_terms", "qv.axis.scope_narrow"), "modality_swap": ("qv.axis.modality_quote",),
              "value_swap": ("qv.blind",), "source_erase": ("qv.axis.source_identifiable",), "out_of_source_answer": ("qv.blind",)}  # fmt: skip
    by: dict[str, dict[str, int]] = {}
    for k in PL.kinds_for(mode):
        rs = [r for r in rows if r["kind"] == k]
        code = PL.QV_PLANT_V1[k]["code"]
        by[k] = {"planted": len(rs), "code_detected": sum(1 for r in rs if r["detected"]["code"].get(code) == "fail"),
                 "code_skipped": sum(1 for r in rs if r["detected"]["code"].get(code) == "skip"),
                 "verifier_detected": sum(1 for r in rs if r["detected"]["disposition"] == "dropped"),
                 "verifier_signal": sum(1 for r in rs if any((r["detected"]["verifier"].get(c) or {}).get("k", 0) > 0 for c in sig_of[k]))}  # fmt: skip
    return {"rule": PL.RULE, "by_kind": by, "planted": len(rows)}


def _q(xs: Sequence[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))], 6)


def measures(B: Builder, L: QvLoaded, o: Mapping[str, Any], stats: Mapping[str, Any], xinfo: Mapping[str, Any] | None,
             cost_m: Mapping[str, Any]) -> dict[str, Any]:  # fmt: skip
    p = B.p
    items = B.items
    acc = [it for it in items if it.accepted]
    h = o["header"]["counts"]
    by_form: dict[str, dict[str, int]] = {}
    by_kk: dict[str, dict[str, int]] = {}
    by_src: dict[str, dict[str, int]] = {}
    for it in items:
        for tbl, k in (
            (by_form, it.form),
            (by_kk, it.rec["key_kind"]),
            (by_src, it.rec["unit"].get("source")),
        ):
            x = tbl.setdefault(
                str(k), {"in": 0, "pass": 0, "pass_split": 0, "dropped": 0, "verify_missing": 0}
            )
            x["in"] += 1
            x[str(it.outcome)] += 1
    counts = {"in": h["in"], "dispositions": {k: (h[k] if k != "dropped" else sum(h["dropped"].values())) for k in OUTCOMES},
              "dropped": h["dropped"], "by_form": dict(sorted(by_form.items())), "by_key_kind": dict(sorted(by_kk.items())),
              "by_source": dict(sorted(by_src.items()))}  # fmt: skip
    chunk_ids = sorted(
        {str(r["unit"]["chunk_id"]) for r in B.all_cands}
        | {str(f["chunk_id"]) for f in B.facts.values()}
    )
    acc_by_chunk = Counter(str(it.rec["unit"]["chunk_id"]) for it in acc)
    per = [acc_by_chunk.get(c, 0) for c in chunk_ids]
    slots_in = {str(it.rec["slot_id"]) for it in items}
    yld = {"per_chunk": {"accepted": {"p10": _q(per, 0.1), "p50": _q(per, 0.5), "p90": _q(per, 0.9)},
                         "zero_share": round(sum(1 for x in per if x == 0) / len(per), 6) if per else None, "chunks": len(per)},
           "accept_share": round(len(acc) / len(items), 6) if items else None,
           "per_slot": round(len({str(it.rec['slot_id']) for it in acc}) / len(slots_in), 6) if slots_in else None}  # fmt: skip
    kept_facts = Counter(str(f["chunk_id"]) for f in B.facts.values() if f.get("status") == "kept")
    forms_acc: dict[str, set[str]] = {}
    forms_all: dict[str, set[str]] = {}
    forms_ver: dict[str, set[str]] = {}
    for it in acc:
        forms_acc.setdefault(str(it.rec["unit"]["chunk_id"]), set()).add(it.form)
    for r in B.all_cands:
        forms_all.setdefault(str(r["unit"]["chunk_id"]), set()).add(str(r["form"]))
    for it in items:
        if it.verdict in ("pass", "pass_split"):
            forms_ver.setdefault(str(it.rec["unit"]["chunk_id"]), set()).add(it.form)
    dist = [len(forms_acc.get(c, set())) for c in chunk_ids]
    elig = [c for c in chunk_ids if kept_facts.get(c, 0) >= 2]
    below: Counter[str] = Counter()
    for c in chunk_ids:
        if len(forms_acc.get(c, set())) >= 4:
            continue
        if kept_facts.get(c, 0) < 2:
            below["facts_lt2"] += 1
        elif len(forms_all.get(c, set())) < 4:
            below["forms_unavailable"] += 1
        elif len(forms_ver.get(c, set())) >= 4:
            below["dedup"] += 1
        else:
            below["dropped_in_verify"] += 1
    fm = Counter(it.form for it in acc)
    chunk_forms = {"distinct_forms": {"p10": _q(dist, 0.1), "p50": _q(dist, 0.5), "p90": _q(dist, 0.9)},
                   "share_ge4": round(sum(1 for x in dist if x >= 4) / len(dist), 6) if dist else None,
                   "share_ge4_eligible": round(sum(1 for c in elig if len(forms_acc.get(c, set())) >= 4) / len(elig), 6) if elig else None,
                   "below4_reasons": {k: below.get(k, 0) for k in ("facts_lt2", "forms_unavailable", "dropped_in_verify", "dedup")},
                   "form_mix": {k: round(v / len(acc), 6) for k, v in sorted(fm.items())} if acc else {}}  # fmt: skip
    facts_planned = sum(1 for f in B.facts.values() if f.get("status") == "kept")
    per_fact = Counter(str(it.rec["fact_id"]) for it in acc)
    coverage = {"facts_planned": facts_planned, "facts_touched": len(per_fact),
                "touched_share": round(len(per_fact) / facts_planned, 6) if facts_planned else None,
                "forms_per_fact": {"1": sum(1 for v in per_fact.values() if v == 1), "2": sum(1 for v in per_fact.values() if v >= 2)}}  # fmt: skip
    if p.v2:  # qv-cov-2(§35.28 ④ — 판 1 네 칸은 이름·뜻 그대로 · 하위 칸만 더함) · 0건 청크 몫 두 분모(D2-1187 사전 등록)
        coverage.update(coverage_v2(B, L, acc, chunk_ids, per))
    both = [
        it
        for it in items
        if len(it.blind) == 2 and all(b.get("answer") is not None for b in it.blind)
    ]
    ver_ok = [
        it
        for it in items
        if it.verdict in ("pass", "pass_split") or it.vreason in VERIFY_REASONS[1:]
    ]
    u_checked = [it for it in items if it.uniq is not None and it.uniq.get("ok") is not None]
    ax_n: Counter[str] = Counter()
    ax_hit: Counter[str] = Counter()
    for it in items:
        for ax, v in it.axes.items():
            if v is None:
                continue
            ax_n[ax] += 1
            ax_hit[ax] += int((v is True) if ax == "scope_narrow" else (v is False))
    ax_all = [x for x in o["calls"] if str(x.get("kind", "")).startswith("axis.")]
    ax_rows = len(ax_all)
    contra_rows = 0
    for x in ax_all:
        if str(x["kind"])[5:] in AX.V3_AXES:
            continue  # 판 3 인용 축 — 라벨 칸이 없어 라벨·이유 모순 없음(인용 불일치는 결측 셈)
        v = QV.parse_payload(x, B.structured, pack=B.pack)
        if v is not None and B._axis_value(str(x["kind"])[5:], v)[1]:  # noqa: SLF001
            contra_rows += 1
    split_n = sum(1 for it in items if it.verdict == "pass_split")
    judge = {"blind_agree_between_seeds": round(sum(1 for it in both if it.blind[0]["answer"] == it.blind[1]["answer"]) / len(both), 6) if both else None,
             "split_share": round(split_n / len(ver_ok), 6) if ver_ok else None,
             "uniqueness_fail_share": round(sum(1 for it in u_checked if not it.uniq["ok"]) / len(u_checked), 6) if u_checked else None,  # type: ignore[index]
             "axis": {"scope_narrow_yes": round(ax_hit["scope_narrow"] / ax_n["scope_narrow"], 6) if ax_n["scope_narrow"] else None,
                      "modality_changed": round(ax_hit["modality_same"] / ax_n["modality_same"], 6) if ax_n["modality_same"] else None,
                      "not_general": round(ax_hit["general_knowledge"] / ax_n["general_knowledge"], 6) if ax_n["general_knowledge"] else None},
             "contradictory_label_share": round(contra_rows / ax_rows, 6) if ax_rows else None,
             "method": p.how}  # fmt: skip
    if p.how == "teacher_vote":
        judge["vote"] = {"k_min": VOTE_MIN_K, "rule": VOTE_RULE}
    if p.v3:
        judge["axis_v3"] = axis_v3_measure(items)
    ro: dict[str, Any] = {}
    for name in sorted(B.table_ro()) if p.v3 else p.checks_report_only:
        if not name.startswith("qv."):
            continue
        ax = name.split(".")[-1]
        checked = (
            [it for it in items if it.checks.get(name) in ("pass", "fail")]
            if p.v3
            else [it for it in items if it.axes.get(ax) is not None]
        )
        hit = sorted(it.id for it in items if f"report_only:{name}" in it.tags)
        ro[name] = {
            "checked": len(checked),
            "hits": len(hit),
            "hit_ids_sha256": G.sha("\n".join(hit)),
        }
    retried = sum(1 for x in o["calls"] if int(x.get("attempt") or 1) > 1)
    all_miss: Counter[str] = Counter()
    for x in o["calls"]:
        st = x.get("status")
        if st in ("length", "empty", "connect"):
            all_miss[str(st)] += 1
    fm_n = sum(
        1
        for x in o["calls"]
        if x.get("status") == "ok" and QV.parse_payload(x, B.structured, pack=B.pack) is None
    )
    final_missing = h["verify_missing"]
    missing = {"calls": len(o["calls"]), "length": all_miss.get("length", 0), "empty": all_miss.get("empty", 0), "form": fm_n,
               "connect": all_miss.get("connect", 0), "contradictory": contra_rows, "retried": retried,
               "final_missing": final_missing, "share": round(final_missing / h["in"], 6) if h["in"] else None,
               "max_share": p.verify.missing_max_share}  # fmt: skip
    recs4 = [r for r in o["records"] if r["meta"]["gen"]["form"] in OPT4]
    cvs: list[float] = []
    for r in recs4:
        opts = [x["text"] for x in r["meta"]["gen"].get("options") or []]
        if len(opts) == 4:
            cv = QC.option_len_cv(opts)
            if cv is not None:
                cvs.append(cv)
    bal = o["header"]["balance"]
    balance = {"n": len(recs4), **bal,
               "longest_is_answer_share": round(bal["unique_longest_is_answer"] / len(recs4), 6) if recs4 else None,
               "option_len_cv": {"p50": _q(cvs, 0.5), "p90": _q(cvs, 0.9)}}  # fmt: skip
    lh = o["header"]["leak"]
    leak = {"list_content_id": lh["list_content_id"], "rule": lh["rule"], "checked": stats["leak"]["checked"], "hits": lh["hits"],
            "unscannable": lh["unscannable"], "blocklist": lh["blocklist"]}  # fmt: skip
    cross = None
    if xinfo is not None:
        xs = stats["xmode"]
        cross = {**dict(xinfo), "hits": {"question": xs["question"], "fact": xs["fact"], "both": xs["both"]},
                 "hits_by_origin": dict(xs["by_origin"]), "dropped": xs["dropped"],
                 "cpt_overlap": None, "cpt_overlap_why": "CPT 담금질 산출을 입력으로 받지 않음 — 재지 않음(보고만 칸, §35.13 ①′)"}  # fmt: skip
    v3m: dict[str, Any] = {}
    if p.v3:
        hist: dict[str, Any] = {}
        for it in items:
            for chk, vt in it.votes.items():
                h = hist.setdefault(
                    chk,
                    {
                        "m": vt["m"],
                        "k_hist": {str(k): 0 for k in range(vt["m"] + 1)},
                        "missing_any": 0,
                    },
                )
                if vt["missing"]:
                    h["missing_any"] += 1
                else:
                    h["k_hist"][str(vt["k"])] += 1
        v3m["respgen.qverify.votes"] = {
            "rule": VOTE_TAG_RULE,
            "by_call": dict(sorted(hist.items())),
        }
        v3m["respgen.qverify.planted"] = (
            planted_measure(planted_rows(B), p.mode) if B.plants or p.plant_rule else None
        )
    return {
        **v3m,
        "respgen.qverify.counts": counts, "respgen.qverify.yield": yld, "respgen.qverify.chunk_forms": chunk_forms,
        "respgen.qverify.coverage": coverage, "respgen.qverify.judge": judge, "respgen.qverify.cross_mode": cross,
        "respgen.qverify.report_only": ro, "respgen.qverify.missing": missing, "respgen.qverify.balance": balance,
        "respgen.qverify.leak": leak, "respgen.qverify.cost": dict(cost_m),
    }  # fmt: skip


def axis_v3_measure(items: Sequence[Item]) -> dict[str, Any]:
    """judge.axis_v3 — 판 3 축마다 첫 호출의 판정 수 · 결함 신호 · 해당 없음 · 결측(인용 불일치 quote · 형식 form …)."""
    out: dict[str, Any] = {}
    for chk in [AX.V3_CHECK[a] for a in AX.V3_AXES]:
        rs = [it.sig[chk][0] for it in items if chk in it.sig]
        sig = [x for x, mi in rs if mi is None]
        miss = Counter(str(mi) for _x, mi in rs if mi is not None)
        n = sum(1 for x in sig if x is not None)
        out[chk] = {"called": len(rs), "judged": n, "signal": sum(1 for x in sig if x is True), "n_a": sum(1 for x in sig if x is None),
                    "missing": dict(sorted(miss.items())), "signal_share": round(sum(1 for x in sig if x is True) / n, 6) if n else None}  # fmt: skip
    return out


#: coverage 판 2 의 chunks_skipped 키(§35.28 ④) — 보존 셋(held_doc·held_item·held_unsure)은 held 로 묶음
_SKIP_KEYS_V2 = ("addenda", "held", "prompt_too_long")


def coverage_v2(
    B: Builder, L: QvLoaded, acc: Sequence[Item], chunk_ids: Sequence[str], per: Sequence[int]
) -> dict[str, Any]:
    """§35.28 ④ respgen.qverify.coverage 판 2 칸 — 원천별 분모 셋 재료 · 생각 끔 재시도 채택 · 0건 청크 몫(주 분모 = 다룬 청크 − 부칙 조각 · 보조 = yield 분모).
    재료: 후보 산출 머리 chunk_status(qgen 판 2) · 사실 줄 · 후보 줄 · 채택 기록."""
    cs: Mapping[str, Mapping[str, Any]] = L.qhdr.get("chunk_status") or {}
    facts = list(B.facts.values())
    kept = [f for f in facts if f.get("status") == "kept"]
    src_of_chunk = {c: str(v.get("source")) for c, v in cs.items()}
    cand_by_fact: dict[str, list[Mapping[str, Any]]] = {}
    for r in B.all_cands:
        cand_by_fact.setdefault(str(r["fact_id"]), []).append(r)
    touched = {str(it.rec["fact_id"]) for it in acc}
    by_src: dict[str, dict[str, Any]] = {}

    def row(src: str) -> dict[str, Any]:
        return by_src.setdefault(src, {"chunks": 0, "chunks_skipped": dict.fromkeys(_SKIP_KEYS_V2, 0), "chunks_no_fact": {},
                                       "facts_planned": 0, "facts_cand_null": 0, "facts_plan_span": 0, "facts_assigned": 0,
                                       "facts_with_candidates": 0, "facts_touched": 0, "touched_share": None})  # fmt: skip

    kept_by_chunk = Counter(str(f["chunk_id"]) for f in kept)
    for cid, v in sorted(cs.items()):
        x = row(src_of_chunk[cid])
        x["chunks"] += 1
        st = str(v.get("status"))
        if st.startswith("held_"):
            x["chunks_skipped"]["held"] += 1
        elif st in ("addenda", "prompt_too_long"):
            x["chunks_skipped"][st] += 1
        elif not kept_by_chunk.get(cid):
            why = str(
                v.get("empty_reason")
                or ("plan_failed" if st == "plan_failed" else "facts_all_dropped")
            )
            x["chunks_no_fact"][why] = x["chunks_no_fact"].get(why, 0) + 1
    for f in kept:
        x = row(src_of_chunk.get(str(f["chunk_id"]), "_unknown"))
        fid = str(f["id"])
        cs_ = cand_by_fact.get(fid) or []
        x["facts_planned"] += 1
        x["facts_cand_null"] += int(
            f.get("cand") is None or (f.get("cand") or {}).get("kind") == "plan_span"
        )
        x["facts_plan_span"] += int((f.get("cand") or {}).get("kind") == "plan_span")
        x["facts_assigned"] += int(bool(cs_))
        x["facts_with_candidates"] += int(any(r.get("status") == "candidate" for r in cs_))
        x["facts_touched"] += int(fid in touched)
    for x in by_src.values():
        x["chunks_no_fact"] = dict(sorted(x["chunks_no_fact"].items()))
        x["touched_share"] = (
            round(x["facts_touched"] / x["facts_planned"], 6) if x["facts_planned"] else None
        )
    plan_off = {c for c, v in cs.items() if v.get("plan_think") == "off_retry"}
    acc_from = {"plan": sum(1 for it in acc if str(it.rec["unit"]["chunk_id"]) in plan_off),
                "gen": sum(1 for it in acc if (it.rec.get("gen") or {}).get("think") == "off_retry")}  # fmt: skip
    acc_by_chunk = Counter(str(it.rec["unit"]["chunk_id"]) for it in acc)
    main_den = [c for c, v in cs.items() if v.get("status") != "addenda"]
    main_num = sum(1 for c in main_den if not acc_by_chunk.get(c))
    zero = {
        "main": {"denominator": len(main_den), "zero": main_num, "share": round(main_num / len(main_den), 6) if main_den else None,
                 "rule": "다룬 청크(qgen chunk_status) − 부칙 조각 청크 · 분자 = 그 가운데 채택 0 청크(건너뛴 청크 포함)"},
        "aux": {"denominator": len(per), "zero": sum(1 for x in per if x == 0), "share": round(sum(1 for x in per if x == 0) / len(per), 6) if per else None,
                "rule": "respgen.qverify.yield.per_chunk.chunks 와 같은 분모(후보·사실이 있던 청크)"},
    }  # fmt: skip
    assert len(per) == len(chunk_ids)
    return {
        "rule": COV_RULE_V2,
        "by_source": dict(sorted(by_src.items())),
        "accepted_from_think_off": acc_from,
        "zero_chunks": zero,
    }


def balance_of(
    cands4: Sequence[Mapping[str, Any]], recs4: Sequence[Mapping[str, Any]], mode: str
) -> dict[str, Any]:
    """§35.15 `respgen.qverify.balance` 기록 칸(qv-bal-2) — 검증 전 위치별 4지 후보 수 · 채택 위치 수 · 유일 최장 보기 문항 수 · 그중 정답 수 · 경보.
    경보는 SFT·RL 만(CPT 는 보고만 — alarm null). 경보가 나도 산출은 냄(사후 검사는 재계산 불일치만 실패)."""
    bc = dict.fromkeys(QP.LETTERS, 0)
    for r in cands4:
        lt = (r.get("answer") or {}).get("letter")
        if lt in bc:
            bc[lt] += 1
    items: list[tuple[str, list[int]]] = []
    for r in recs4:
        g = r["meta"]["gen"]
        opts = [str(x["text"]) for x in g.get("options") or []]
        if len(opts) == 4 and g.get("letter") in QP.LETTERS:
            items.append((str(g["letter"]), [len(P.fold(x)) for x in opts]))
    t = BAL.tally(items)
    out: dict[str, Any] = {"rule": BAL.RULE, "by_letter_candidates": bc, **t}
    if mode == "cpt":
        out["alarm"] = None
        out["alarm_why"] = "CPT 는 보고만(§35.4 보기 균형 행 「완화」) — 경보 qv-bal-2 는 SFT·RL"
    else:
        out["alarm"] = BAL.alarm(t["by_letter"], t["unique_longest"], t["unique_longest_is_answer"])
    return out


def balance_findings(
    d: Path, hdr: Mapping[str, Any], B: Builder, recs: Sequence[Mapping[str, Any]]
) -> list[F.Finding]:
    """qv.balance(§35.19 〔122804Z ②〕) — 기록·입력 후보로 다시 센 집계·경보가 머리 balance·measure 와 **어긋날 때만** 실패. 경보 자체는 실패가 아님."""
    want = balance_of(
        [it.rec for it in B.items if it.rec["form"] in OPT4],
        [r for r in recs if r["meta"]["gen"]["form"] in OPT4],
        str(hdr["mode"]),
    )
    f: list[F.Finding] = []
    if G.canon(hdr.get("balance")) != G.canon(want):
        f.append(
            _fail("qv.balance", f"보기 균형 다시 셈 {want} ≠ 머리 balance {hdr.get('balance')}")
        )
    try:
        meas = F.read_json(d / M.MEASURES_NAME).get("respgen.qverify.balance") or {}
    except (OSError, ValueError) as e:
        return [*f, _fail("qv.balance", f"measures.json 을 읽지 못합니다: {e}")]
    got = {k: meas.get(k) for k in want}
    if G.canon(got) != G.canon(want):
        diffk = sorted(k for k in want if G.canon(meas.get(k)) != G.canon(want[k]))
        f.append(
            _fail(
                "qv.balance",
                f"보기 균형 다시 셈이 measure respgen.qverify.balance 와 다름(칸 {diffk})",
            )
        )
    return f


def cost_measure(o: Mapping[str, Any], qc: Mapping[str, Any]) -> dict[str, Any]:
    """§35.15 cost — own(이 단계에서 더해진 것만 — 검증 호출) · cumulative(부모 qgen own + 자기 own) · 채택 단가(채택 0 이면 단가 보류)."""
    c = o["header"]["cost"]
    own = {"gpu_seconds": 0.0, **c["own"]}
    q_own = qc["own"]
    q_gpu = qc["gpu_seconds"]
    cum = {"gpu_seconds": (float(q_gpu) + 0.0) if q_gpu is not None else None, "gen_calls": c["cumulative"]["gen_calls"],
           "verify_calls": c["cumulative"]["verify_calls"]}  # fmt: skip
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
    return {"own": own, "cumulative": cum, "parent_qgen_own": {**dict(q_own), "gpu_seconds": q_gpu}, "accepted": dict(acc),
            "per_accepted_record": per_rec, "per_accepted_token": per_tok, "rate_pending": pend}  # fmt: skip


def report_doc(
    B: Builder, o: Mapping[str, Any], meas: Mapping[str, Any], rec_cid: str
) -> dict[str, Any]:
    """qv_report report.json(§35.14 — 글 없음) + 감사 표본(qa-audit-1) + 방식 대조 네 칸."""
    p = B.p
    acc = [it.id for it in B.items if it.accepted]
    split = [it.id for it in B.items if it.accepted and "blind_split" in it.tags]
    dropped = [(it.id, str(it.reason)) for it in B.items if it.outcome == "dropped"]
    audit = A.draw(
        accepted=acc,
        split_tagged=split,
        dropped=dropped,
        seed=p.audit_seed,
        n=p.audit_n,
    )
    audit["population"]["content_id"] = rec_cid
    mc = None
    if p.how == "blind2" and p.verify.method_compare == "teacher_vote":
        bok = {
            it.id: it.verdict in ("pass", "pass_split")
            for it in B.items
            if it.verdict != "verify_missing"
        }
        vok = {it.id: bool((it.vote or {}).get("ok")) for it in B.items if it.vote is not None}
        mc = A.compare_cells(bok, vok, p.audit_seed)
    c = o["header"]["cost"]
    m = meas
    return {
        "command": COMMAND, "mode": p.mode, "method": p.how,
        "counts": m["respgen.qverify.counts"], "by_form": m["respgen.qverify.counts"]["by_form"], "by_source": m["respgen.qverify.counts"]["by_source"],
        "by_chunk_summary": m["respgen.qverify.yield"]["per_chunk"],
        "dispositions": m["respgen.qverify.counts"]["dispositions"], "missing": m["respgen.qverify.missing"], "leak": m["respgen.qverify.leak"],
        "cost": {"calls": c["own"]["verify_calls"], "tokens_in": c["own"]["verify_tokens"]["in"], "tokens_out": c["own"]["verify_tokens"]["out"],
                 "gpu_seconds": 0.0},
        "rule_versions": dict(o["header"]["rule_versions"]), "records_content_id": rec_cid, "parent_content_id": o["header"]["cands"]["content_id"], "audit": audit, "method_compare": mc,
        **({"judge_pack": o["header"]["judge_pack"], "planted": planted_rows(B), "bias": o["header"]["bias"]} if p.v3 else {}),
    }  # fmt: skip


def body_for(
    p: QverifyParams, role: str, parents_in_run: Mapping[str, str] | None = None
) -> dict[str, Any]:
    b = F.resolved_body(
        role=role, command=COMMAND, params=body_params(p), cache_ignore=("log_level",)
    )
    b["parents_in_run"] = dict(parents_in_run or {})
    return b


def derivation_key(body: Mapping[str, Any], parents: list[dict[str, str]], p: QverifyParams) -> str:
    """실행 열쇠(§35.20) — 입력 content_id(부모 + 제어 입력은 본문 params 의 참조) + 파라미터 + 규칙 상수(소스 digest). 끝점 url·서빙 이름은 기계 값(열쇠 밖)."""
    return M.derivation_key(
        parents=parents, params_hash=M.params_hash(body["params"]), resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL, tool_version=TOOL_VERSION, engine=p.engine, engine_versions=engine_versions(p), contract_version=F.CONTRACT_VERSION,
        source_digest=M.tree_digest([F.SRC_DIR], F.ROOT), image_digest=None, tokenizer_line=None, chat_line=None, seed=p.seed,
    )  # fmt: skip


def engine_versions(p: QverifyParams) -> dict[str, str]:
    from .engines.fake import FAKE_STUDENT_ENV, FAKE_STUDENT_VERSION  # noqa: PLC0415

    v: dict[str, str] = {"openai_http": SV.CLIENT_VERSION} if p.how == "blind2" else {}
    if os.environ.get(FAKE_STUDENT_ENV) == "1":
        v["student"] = FAKE_STUDENT_VERSION
    return v


def cpt_len_of(B: Builder, L: QvLoaded, recs: Sequence[Mapping[str, Any]], st: Any) -> dict[str, Any]:
    """§35.35 ③ respgen.qverify.cpt_len — 채택 기록(record_of 꼴) · 후보 머리 chunk_status · 청크 글 · 계획 사실 줄 · 학생 토크나이저(특수 토큰 없이)."""
    return QL.measure(
        recs,
        chunk_status=L.qhdr.get("chunk_status"),
        chunks=B.chunks,
        facts=list(B.facts.values()),
        cap=B.p.profile.max_facts_per_chunk,
        count_many=st.count_many,
        tokenizer={"student": L.student.name, "content_id": L.student.content_id, "engine": st.version()},
    )


def make_student(L: QvLoaded) -> Any:
    from .engines.fake import FAKE_STUDENT_ENV, FakeStudent  # noqa: PLC0415

    if os.environ.get(FAKE_STUDENT_ENV) == "1":
        return FakeStudent()
    from .engines import vllm as EV  # noqa: PLC0415
    from .selfrun import bos_prefix  # noqa: PLC0415

    mode = EV.network_mode()
    if mode is None:  # pragma: no cover
        raise F.Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            "env.engine_offline",
        )
    return EV.StudentTokenizer(model_dir=L.student.dir / "model", tokenizer_dir=L.student.dir / "tokenizer",
                               declaration=L.student_ckpt.get("declaration") or {}, bos_prefix=bos_prefix(L.student_ckpt), mode=mode)  # fmt: skip


def build(L: QvLoaded, out: Path, fetch: Callable[[str, list[QV.Req]], dict[str, dict[str, Any]]], *, structured: str) -> tuple[Builder, dict[str, Any], dict[str, Any] | None]:  # fmt: skip
    """입력 → 조립(drive) → 거름까지. → (Builder, 거름 셈, 용도 간 겹침 정보)."""
    rows = chunk_rows(L)
    by_id = {str(r["id"]): r for r in rows}
    live = [r for r in L.cand_rows if r.get("status") == "candidate"]
    want = {str(a["doc_id"]) for r in live for a in r.get("evidence_attached") or []}
    ev = evidence_texts(evidence_inputs(L, out)[0], want) if want else {}
    B = Builder(
        L.p,
        L.cand_rows,
        L.facts,
        by_id,
        ev,
        structured=structured,
        input_sample=input_is_sample(L),
        gen_rev=G.gen_rev(L.qhdr.get("rule_versions")),
    )
    drive(B, fetch)
    lst = LK.load_leak_list(L.leak)[0] if L.leak is not None else None
    fac = LK.rule_factory()
    rule = fac(lst) if (fac is not None and lst is not None) else None
    xk, xinfo = xmode_keys(L)
    bk = LK.blocklist_keys(L.blocklist)
    stats = B.filters(leak=rule, bl_keys=bk, xmode=xk)
    stats["rule"] = rule.name if rule is not None else None
    if B.p.v3:  # 리뷰 101120Z ① — 축별 반사실 처분(거름까지 다시 셈 · 실제 처분은 그대로 되돌림)
        B.counterfactuals(lambda: B.filters(leak=rule, bl_keys=bk, xmode=xk))
    return B, stats, xinfo


def run_qverify(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = QverifyParams.model_validate(raw)
    RC.begin(COMMAND)
    L, found = load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    names = {ROLE: None, ROLE_REP: None, **(bundle.get("outputs") or {})}
    parents = parents_of(L)
    body = body_for(p, ROLE)
    key = derivation_key(body, parents, p)
    base = L.cands.name
    name = str(names.get(ROLE) or f"{base}-verified")
    name_rep = str(names.get(ROLE_REP) or f"{base}-verified-report")
    hit = F.cached(out, key, name)
    if hit is not None:
        cid = M.read_manifest(hit)["content_id"]
        rp = [{"role": ROLE, "content_id": cid}]
        body_rep = body_for(p, ROLE_REP, {ROLE: cid})
        hit_rep = F.cached(out, derivation_key(body_rep, rp, p), name_rep)
        if hit_rep is not None:
            RC.ATTEMPT.cached = True
            return {
                ROLE: hit.relative_to(out).as_posix(),
                ROLE_REP: hit_rep.relative_to(out).as_posix(),
                "cached": {ROLE: True, ROLE_REP: True},
            }
    served: dict[str, Any] | None = None
    structured = "none"
    sender = None
    if p.how == "blind2":
        pr = PROBE
        if pr is None:
            pr, pf = QV.probe(p, command=COMMAND)
            if pr is None:
                raise F.Fail(pf[0].error, pf[0].message, findings=pf)
        served, structured = pr.served, pr.structured
        try:
            ep = SA.endpoint_from_env(COMMAND)
        except SV.ServedError as e:
            raise F.Fail(e.error, e.message, e.item) from None
        sender = QV.Sender(SA.client(ep), ep, p, structured, QP.PACK_V3 if p.v3 else None)
    partial = Path(out) / "_partial" / key.split(":", 1)[1] / COMMAND
    if sender is not None:  # §35.34 ⑦ 재개 표지 — 표지가 다르거나 없으면 이 폴더의 덩이를 이어 받지 않음
        SA.guard_partial(partial, sender.ep)
    resumed: list[str] = []

    def fetch(phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        if not reqs:
            return {}
        assert sender is not None
        got, rs = QV.run_phase(sender, reqs, partial / phase)
        resumed.extend(rs)
        return got

    calls: dict[str, dict[str, Any]] = {}

    def fetch_rec(phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        got = fetch(phase, reqs)
        calls.update(got)
        return got

    B, stats, xinfo = build(L, out, fetch_rec, structured=structured)
    use = use_of(L)
    acc = [it for it in B.items if it.accepted]
    stok: int | None = None
    cpt_len: dict[str, Any] | None = None
    if acc or p.mode == "cpt":
        st = make_student(L)
        try:
            recs_acc = [
                record_of(it, p=p, facts=B.facts, verifier=verifier_identity(p, served), use=use)
                for it in acc
            ]
            if acc:
                stok = int(sum(st.chat_lens([r["messages"] for r in recs_acc])))
            if p.mode == "cpt":  # §35.35 ③ cpt-len-1 — measure 만(내용 밖 · 판 1·2 산출 바이트 불변)
                cpt_len = cpt_len_of(B, L, recs_acc, st)
        finally:
            st.close()
    o = outputs(
        B,
        L,
        calls,
        served=served,
        structured=structured,
        stats=stats,
        xinfo=xinfo,
        leak_rule=stats["rule"],
        student_tokens=stok,
        use=use,
    )
    qc = qgen_cost(L.cands.dir, L.qhdr)
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas.update(measures(B, L, o, stats, xinfo, cost_measure(o, qc)))
    meas["respgen.qverify.cpt_len"] = cpt_len
    RC.set_own(meas["respgen.qverify.cost"])
    meas["respgen.engine"] = {"name": "openai_http" if p.how == "blind2" else None, "version": SV.CLIENT_VERSION if p.how == "blind2" else None,
                              "batch": None, "max_new_tokens": p.verify.max_tokens, "batch_invariant": None}  # fmt: skip
    sample = (
        {"limit": p.limit, "units_in": B.units_in, "units_taken": len(B.items)}
        if p.limit is not None
        else None
    )
    meas.update(
        F.sample_measures(
            prefix="respgen",
            sample=sample,
            inputs=[L.cands],
            by="후보",
            memory_rule="streaming",
            t0=t0,
        )
    )
    # ── 산출 1: 검증 문답 ──
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    F.write_json(w.path / "qverify.json", o["header"])
    F.write_sharded(w.path / "records", list(o["records"]))
    if o["calls"]:
        F.write_sharded(w.path / "calls", list(o["calls"]))
    resumed_from = "sha256:" + G.sha("\n".join(sorted(resumed))) if resumed else None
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
    # ── 산출 2: 보고(같은 실행 부모 = 검증 문답 산출) ──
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


def commit(out: Path, w: Any, role: str, type_: str, name: str, body: dict[str, Any], parents: list[dict[str, str]], key: str, L: QvLoaded,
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
                        params_ignored={k: raw[k] for k in ("log_level",) if k in raw} or None)  # fmt: skip
    F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(MEASURES_MEANING))
    F.write_json(w.path / M.LOGS_DIR / "contract_constants.json", const_versions(L.p.v2, L.p))
    final = w.commit({
        "contract_version": F.CONTRACT_VERSION, "resumed_from": resumed_from, "derivation_key": key, "name": name,
        "type": type_, "provenance_class": "synthetic" if type_ == TYPE else "derived", "parents": parents,
        "producer": {"tool": TOOL, "tool_version": TOOL_VERSION, "engine": L.p.engine, "engine_versions": engine_versions(L.p),
                     "image_digest": None, "git_sha": None},
        "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None, "chat_line": None, "rights": F.rights_min([L.cands.manifest, *[c.manifest for c in L.chunks]]),
        "measures": M.MEASURES_NAME,
    })  # fmt: skip
    KX.record(out, key, final)
    return final


def const_versions(v2: bool = False, p: QverifyParams | None = None) -> dict[str, Any]:
    v3: dict[str, Any] = {}
    if p is not None and p.v3:
        v3 = {"QV_PROMPT_V3": QP.pack_sha256_v3(), "QV_MODALITY_CLASS_V1": [list(x) for x in AX.QV_MODALITY_CLASS_V1],
              "PROMOTABLE_V3": dict(AX.PROMOTABLE_V3), "VOTE_SEED_STEP": VOTE_SEED_STEP,
              "QV_PLANT_V1": {k: {"axis": v["axis"], "code": v["code"], "modes": list(v["modes"])} for k, v in PL.QV_PLANT_V1.items()},
              "QV_MODALITY_SWAP_V1": [list(x) for x in PL.QV_MODALITY_SWAP_V1]}  # fmt: skip
    return {**v3, "rules": rules_of(p) if p is not None else rule_versions(v2), "QV_PROMPT_V1": QP.pack_sha256(), "DEDUP": {"n": DEDUP_N, "jaccard": DEDUP_JACCARD},
            "VOTE_MIN_K": VOTE_MIN_K, "LEAK_PARTS_V1": dict(LK.LEAK_PARTS_V1), "QV_CHUNK_V1": QV.QV_CHUNK_V1,
            "RETRY_SEED_STEP": QV.RETRY_SEED_STEP, "BALANCE": {"rule": BAL.RULE, "p": "1/4", "alpha": "0.01/4", "position": "정확 이항 양쪽 α/2", "longest": "P(X ≥ c | 이항(m, 1/4)) ≤ α"},
            "QA_AUDIT": {"rule": A.AUDIT_RULE, "estimator": A.AUDIT_EST, "B_MAX": A.B_MAX, "C_MAX": A.C_MAX}}  # fmt: skip


# ═════════════════════════════ 사후 검사 ═════════════════════════════


def _fail(item: str, msg: str, err: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, err, msg)


def _record_shape(recs: Sequence[Mapping[str, Any]]) -> list[F.Finding]:
    """training_jsonl 상속 검사(record.required_fields · id_unique · order_by_id · text.nfc · messages.roles)."""
    import unicodedata  # noqa: PLC0415

    f: list[F.Finding] = []
    ids = [r.get("id") for r in recs]
    if len(set(ids)) != len(ids):
        f.append(_fail("record.id_unique", "기록 id 가 유일하지 않습니다"))
    if ids != sorted(ids):
        f.append(_fail("record.order_by_id", "기록이 id 코드포인트 순이 아닙니다"))
    meta_keys = ("source", "source_doc_id", "unit_key", "group_id", "split", "rule_version", "qa")
    for r in recs:
        if not (isinstance(r.get("id"), str) and r["id"] and isinstance(r.get("task_name"), str) and r["task_name"]
                and isinstance(r.get("messages"), list) and r["messages"] and all(k in (r.get("meta") or {}) for k in meta_keys)):  # fmt: skip
            f.append(
                _fail(
                    "record.required_fields", f"기록 {r.get('id')}: id·task_name·messages·meta 칸"
                )
            )
            break
    for r in recs:
        ms = r.get("messages") or []
        ok = [m.get("role") for m in ms] == ["user", "assistant"] and all(
            isinstance(m.get("content"), str) and m["content"] for m in ms
        )
        if not ok:
            f.append(
                _fail(
                    "messages.roles",
                    f"기록 {r.get('id')}: messages 가 user → assistant 한 쌍이 아니거나 글이 빔",
                )
            )
            break

    def strs(x: Any) -> Iterable[str]:
        if isinstance(x, str):
            yield x
        elif isinstance(x, Mapping):
            for v in x.values():
                yield from strs(v)
        elif isinstance(x, list):
            for v in x:
                yield from strs(v)

    for r in recs:
        if any(unicodedata.normalize("NFC", s) != s for s in strs(r)):
            f.append(_fail("text.nfc", f"기록 {r.get('id')}: NFC 가 아닌 글"))
            break
    return f


def postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_verified_jsonl 사후 검사 — 입력·장부를 다시 읽어 대조(제 산출이 맞다고 믿지 않음)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    try:
        hdr = F.read_json(d / "qverify.json")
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
    f += _record_shape(recs)
    want_h = ("command", "mode", "method", "rule_versions", "prompt_pack_sha256", "profile", "verify", "inputs", "cands", "verifier", "counts", "leak",
              "xmode", "shuffle", "cost", "use")  # fmt: skip
    miss = [k for k in want_h if k not in hdr]
    if miss:
        f.append(_fail("qgv.fields", f"qverify.json 에 없는 칸 {miss}"))
        return f + F.common_postcheck(d, QV_MEASURES) + _paths(d, out)
    for r in recs:
        q = (r.get("meta") or {}).get("qgen") or {}
        v = q.get("verify") or {}
        if (
            not all(
                k in q for k in ("mode", "slot_id", "key_kind", "fact", "verify", "tags", "chance")
            )
            or not all(k in v for k in ("verifier", "blind", "axes", "outcome", "rule_ref"))
            or q.get("mode") != hdr["mode"]
        ):
            f.append(
                _fail(
                    "qgv.fields",
                    f"기록 {r.get('id')}: meta.qgen 칸이 record 문자열과 다르거나 용도가 머리와 다름",
                )
            )
            break
    bad = [r["id"] for r in recs if (r["meta"]["qgen"]["verify"].get("outcome") not in ("pass", "pass_split")
                                    or r["meta"]["qgen"]["verify"].get("rule_ref") != QV_RULE)]  # fmt: skip
    if bad:
        f.append(
            _fail(
                "qgv.verified",
                f"verify.outcome ∉ {{pass, pass_split}} 이거나 rule_ref ≠ {QV_RULE} 인 기록 {bad[:3]}",
            )
        )
    # respgen.ledger_closed — 후보 = 채택 + 탈락 + 결측(머리 셈) · 채택 = 기록 수
    c = hdr["counts"]
    if c["pass"] + c["pass_split"] != len(recs) or c["in"] != c["pass"] + c["pass_split"] + c[
        "verify_missing"
    ] + sum(c["dropped"].values()):
        f.append(
            _fail(
                "respgen.ledger_closed",
                f"머리 셈 {c} 이 닫히지 않거나 채택 {c['pass'] + c['pass_split']} ≠ 기록 {len(recs)}",
            )
        )
    # qgv.shuffle_balance — 머리 by_letter = 기록 다시 셈 · 정답 글자 자리 보기 = 정답
    r4 = [r for r in recs if r["meta"]["gen"]["form"] in OPT4]
    bl = {lt: sum(1 for r in r4 if r["meta"]["gen"].get("letter") == lt) for lt in QP.LETTERS}
    if bl != (hdr.get("shuffle") or {}).get("by_letter"):
        f.append(
            _fail(
                "qgv.shuffle_balance",
                f"4지 정답 위치 다시 셈 {bl} ≠ 머리 {(hdr.get('shuffle') or {}).get('by_letter')}",
            )
        )
    for r in r4:
        o = r["meta"]["gen"].get("options") or []
        lt = r["meta"]["gen"].get("letter")
        if len(o) != 4 or lt not in QP.LETTERS or o[QP.LETTERS.index(lt)].get("from") != "answer":
            f.append(
                _fail("qgv.shuffle_balance", f"기록 {r['id']}: 정답 글자 자리의 보기가 정답이 아님")
            )
            break
    # qv.missing_share
    try:
        p = QverifyParams.model_validate(
            M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
    except (OSError, M.ManifestError, KeyError, ValidationError) as e:
        f.append(_fail("qv.recheck", f"resolved_config 의 파라미터를 읽지 못합니다: {e}"))
        return f + F.common_postcheck(d, QV_MEASURES) + _paths(d, out)
    share = c["verify_missing"] / c["in"] if c["in"] else 0.0
    if share > p.verify.missing_max_share:
        f.append(_fail("qv.missing_share",
                       f"끝점 응답 결측 몫 {round(share, 4)} 가 상한 {p.verify.missing_max_share} 를 넘음 — 끝점 상태·출력 상한(verify_max_tokens)을 확인하고 같은 명령"
                       "(재사용 장부로 성공한 호출은 다시 보내지 않음)", "verify_missing_excess"))  # fmt: skip
    L, lf = load(p, out)
    if L is None:
        f.append(
            _fail(
                "qv.recheck", "입력을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3])
            )
        )
        return f + F.common_postcheck(d, QV_MEASURES) + _paths(d, out)
    rows = chunk_rows(L)
    by_id = {str(r["id"]): r for r in rows}
    cand_by_id = {str(r["id"]): r for r in L.cand_rows}
    # qgv.key_recheck · qgv.evidence_in_chunk · gen.unit_lineage
    for r in recs:
        g = r["meta"]["gen"]
        cand = cand_by_id.get(r["id"])
        ch = by_id.get(g["unit_id"])
        if cand is None or cand.get("status") != "candidate":
            f.append(_fail("qgv.key_recheck", f"기록 {r['id']}: 후보 산출에 채택 후보로 없음"))
            break
        want_a = QP.cpt_answer(cand) if hdr["mode"] == "cpt" else QP.answer_line(cand)
        want_u = QP.cpt_visible(cand) if hdr["mode"] == "cpt" else QP.user_turn(cand)
        if (
            r["messages"][1]["content"] != want_a
            or r["messages"][0]["content"] != want_u
            or g["answer"]["span"] != cand["answer"].get("text")
        ):
            f.append(
                _fail(
                    "qgv.key_recheck",
                    f"기록 {r['id']}: 사용자 턴·답이 후보(정답 고정 칸)에서 다시 지은 글과 다름",
                )
            )
            break
        if ch is None or str(ch["metadata"]["chunk"].get("sha256")) != g["chunk_sha256"]:
            f.append(
                _fail(
                    "gen.unit_lineage",
                    f"기록 {r['id']}: unit_id {g['unit_id']} 가 부모 청크에 없거나 chunk_sha256 이 다름",
                )
            )
            break
        t = str(ch["text"])
        a = g["answer"]
        ok = t[a["sentence_start"] : a["sentence_end"]] == a["sentence"]
        if cand["key_kind"] == "code" and a.get("start") is not None:
            ok = ok and t[a["start"] : a["end"]] == a["span"]
        if not ok:
            f.append(
                _fail(
                    "qgv.evidence_in_chunk", f"기록 {r['id']}: 정답·근거 문장 좌표가 청크 글과 다름"
                )
            )
            break
    docs = {
        str(x["metadata"].get("source_doc_id") or x["metadata"]["chunk"]["doc_id"]) for x in rows
    }
    lost = [r["id"] for r in recs if str(r["meta"]["source_doc_id"]) not in docs]
    if lost:
        f.append(
            _fail("record.lineage", f"meta.source_doc_id 가 부모 청크 문서에 없는 기록 {lost[:3]}")
        )
    gens = {G.canon(r["meta"]["gen"]["generator"]) for r in recs}
    if len(gens) > 1:
        f.append(_fail("gen.single_model", f"한 산출 안 생성기가 {len(gens)}개"))
    # split.no_registered_units · gen.no_held_out
    units = list(F.iter_shards(L.registry.dir / "units"))
    whole = {str(u["doc_id"]) for u in units if u.get("item_key") is None}
    items = {(str(u["doc_id"]), str(u["item_key"])) for u in units if u.get("item_key") is not None}
    reg = [
        r["id"]
        for r in recs
        if str(r["meta"]["source_doc_id"]) in whole
        or (str(r["meta"]["source_doc_id"]), str(r["meta"]["unit_key"])) in items
    ]
    if reg:
        f.append(_fail("split.no_registered_units", f"보존 단위에서 나온 기록 {reg[:3]}"))
    chunks_used = [
        P.make_chunk(by_id[r["meta"]["gen"]["unit_id"]], None)
        for r in recs
        if r["meta"]["gen"]["unit_id"] in by_id
    ]
    hv = HM.view_from_units(units, [P.make_chunk(x, None) for x in rows])
    held = [c.id for c in chunks_used if hv.verdict(c)[0] is not None]
    if held:
        f.append(_fail("gen.no_held_out", f"보존 단위에 걸친 청크에서 나온 기록 {held[:3]}"))
    # qgv.dedup_recheck — 자리 하나 · 같은 꼴 근접 중복 없음 · SFT·RL 같은 사실 하나
    slots = Counter(r["meta"]["qgen"]["slot_id"] for r in recs)
    dup_slot = [k for k, n in slots.items() if n > 1]
    near = None
    by_form: dict[str, list[tuple[set[str], str]]] = {}
    for r in recs:
        gs = grams(r["meta"]["qa"]["question"])
        for gs2, rid in by_form.get(r["meta"]["gen"]["form"], []):
            if jaccard(gs, gs2) >= DEDUP_JACCARD:
                near = (rid, r["id"])
                break
        by_form.setdefault(r["meta"]["gen"]["form"], []).append((gs, r["id"]))
    fact_dup = (
        [k for k, n in Counter(r["meta"]["gen"]["fact_id"] for r in recs).items() if n > 1]
        if hdr["mode"] != "cpt"
        else []
    )
    if dup_slot or near or fact_dup:
        f.append(
            _fail(
                "qgv.dedup_recheck",
                f"자리 중복 {dup_slot[:2]} · 근접 중복 {near} · 같은 사실 {fact_dup[:2]}",
            )
        )
    # qgv.leak_zero · qv.leak_zero — 머리 목록 식별자 있음 + 같은 규칙으로 다시 돌린 적중 0(+ 차단목록 파생 층)
    lh = hdr["leak"]
    leak_bad: str | None = None
    if (
        not lh.get("list_content_id")
        or L.leak is None
        or lh["list_content_id"] != L.leak.content_id
    ):
        leak_bad = f"머리 leak.list_content_id {lh.get('list_content_id')!r} 가 없거나 입력 지문 목록과 다름"
    else:
        lst, _lf = LK.load_leak_list(L.leak)
        fac = LK.rule_factory()
        if lst is None or fac is None:
            leak_bad = "지문 목록·판정 함수 ndb-1 을 다시 세우지 못함"
        else:
            rule = fac(lst)
            keys = LK.blocklist_keys(L.blocklist)
            for r in recs:
                cand = cand_by_id.get(r["id"])
                if (
                    cand is None
                ):  # 후보에 없는 기록 — qgv.key_recheck 가 이미 실패로 셈(여기서 내부 오류로 죽지 않게)
                    continue
                ct = LK.compare_text(
                    QP._q(cand),  # noqa: SLF001
                    [str(o["text"]) for o in cand.get("options") or []],
                )
                if (
                    ct is None
                    or rule.hit(*ct)
                    or LK.blocklist_hit(
                        QP._q(cand),  # noqa: SLF001
                        str(cand["answer"].get("text") or ""),
                        keys,
                    )
                ):
                    leak_bad = f"기록 {r['id']} 가 지문 목록·차단목록에 걸림"
                    break
            if lh.get("rule") != rule.name:
                leak_bad = f"머리 leak.rule {lh.get('rule')!r} ≠ 다시 세운 판정 함수 {rule.name!r}"
    if leak_bad:
        f.append(_fail("qgv.leak_zero", leak_bad))
        f.append(_fail("qv.leak_zero", leak_bad))
    # qgv.xmode_recheck(RL) — 출발 학습 기록 열쇠와 다시 대조
    if hdr["mode"] == "rl":
        xk, _xi = xmode_keys(L)
        if xk is None:
            f.append(
                _fail("qgv.xmode_recheck", "RL 산출인데 start_mix·start_trained 를 다시 읽지 못함")
            )
        else:
            for r in recs:
                cand = cand_by_id.get(r["id"])
                if cand is None:
                    continue
                qk = LK.stem_key(QP._q(cand))  # noqa: SLF001
                fk = LK.fact_key(
                    cand["unit"].get("source_doc_id"), cand["answer"]["sentence"]["text"]
                )
                if (qk is not None and qk in xk["q"]) or (fk is not None and fk in xk["f"]):
                    f.append(
                        _fail(
                            "qgv.xmode_recheck",
                            f"기록 {r['id']} 의 질문·사실 열쇠가 출발 모델 학습 기록과 겹침",
                        )
                    )
                    break
    # qv.recheck — 같은 조립 함수를 장부로 다시 돌려 바이트 대조
    ledger = {str(x["id"]): x for x in calls}
    used: set[str] = set()
    sha_bad: list[str] = []
    structured = (hdr.get("verifier") or {}).get("structured") or "none"

    def fetch(_phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        got: dict[str, dict[str, Any]] = {}
        for rq in reqs:
            row = ledger.get(rq.id)
            if row is None:
                raise LedgerMissing(rq.id)
            if row.get("request_sha256") != QV.core_sha(
                QV.request_core(rq, p=p, structured=structured, pack=QP.PACK_V3 if p.v3 else None)
            ):
                sha_bad.append(rq.id)
            used.add(rq.id)
            got[rq.id] = dict(row)
        return got

    try:
        B, stats, xinfo = build(L, out, fetch, structured=structured)
        o = outputs(B, L, {k: ledger[k] for k in sorted(used)}, served=(hdr.get("verifier") or {}).get("served"), structured=structured,
                    stats=stats, xinfo=xinfo, leak_rule=stats["rule"], student_tokens=hdr["cost"]["accepted"]["student_tokens"],
                    use=use_of(L))  # fmt: skip
    except LedgerMissing as e:
        f.append(_fail("qv.recheck", f"조립이 부른 호출 {e} 이 장부에 없습니다"))
        return f + F.common_postcheck(d, QV_MEASURES) + _paths(d, out)
    f += balance_findings(d, hdr, B, recs)
    f += plant_isolation(
        recs, [it.id for it in B.plants], [plant_turns(p, it.rec) for it in B.plants]
    )
    if sha_bad:
        f.append(
            _fail(
                "qv.recheck",
                f"장부의 요청 sha 가 다시 지은 요청과 다름 {sha_bad[:3]} — 요청 글·조립 규칙이 산출과 다름",
            )
        )
    if set(ledger) - used:
        f.append(
            _fail(
                "qv.recheck",
                f"조립이 부르지 않은 호출이 장부에 있음 {sorted(set(ledger) - used)[:3]}",
            )
        )
    if [G.canon(x) for x in o["records"]] != [G.canon(x) for x in recs]:
        diff = next(
            (a["id"] for a, b in zip(o["records"], recs, strict=False) if G.canon(a) != G.canon(b)),
            None,
        )
        f.append(
            _fail("qv.recheck", f"장부로 다시 조립한 기록이 산출과 다릅니다(처음 다른 기록 {diff})")
        )
    if G.canon(o["header"]) != G.canon(hdr):
        diffk = sorted(k for k in hdr if G.canon(hdr.get(k)) != G.canon(o["header"].get(k)))
        f.append(
            _fail("qv.recheck", f"qverify.json 을 다시 조립한 결과가 산출과 다릅니다(칸 {diffk})")
        )
    return f + F.common_postcheck(d, QV_MEASURES) + _paths(d, out)


def plant_turns(p: QverifyParams, rec: Mapping[str, Any]) -> tuple[str, str]:
    """사본 후보 → 기록이었다면의 (사용자 턴, 답 턴) — 격리 검사의 대조 꼴(값 바꿈 사본은 질문 글이 기반과 같고 답만 다름)."""
    return (
        (QP.cpt_visible(rec), QP.cpt_answer(rec))
        if p.mode == "cpt"
        else (QP.user_turn(rec), QP.answer_line(rec))
    )


def plant_isolation(
    recs: Sequence[Mapping[str, Any]],
    plant_ids: Sequence[str],
    plant_pairs: Sequence[tuple[str, str]],
) -> list[F.Finding]:
    """qv.plant_isolated(§35.36 ⑥ 4) — 심은 사본이 기록에 없음: 기록 id ∩ 사본 id = ∅ · id 가 「plant:」 로 시작하는 기록 없음 ·
    사본의 (사용자 턴, 답 턴) 짝과 같은 기록 없음."""
    ids = {str(r.get("id")) for r in recs}
    hit = sorted((ids & set(plant_ids)) | {i for i in ids if i.startswith("plant:")})
    pairs = {tuple(x) for x in plant_pairs}

    def pair_of(r: Mapping[str, Any]) -> tuple[str, str]:
        ms = r.get("messages") or []
        return (
            str((ms[0] if ms else {}).get("content")),
            str((ms[-1] if ms else {}).get("content")),
        )

    same = sorted(str(r.get("id")) for r in recs if pair_of(r) in pairs)
    if hit or same:
        return [
            _fail(
                "qv.plant_isolated",
                f"심은 사본이 산출 기록에 섞였습니다(id {hit[:3]} · 같은 글 {same[:3]})",
            )
        ]
    return []


def rebuild_report_v3(
    par: Path, out: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]] | str:
    """판 3 보고의 처분 줄·planted·judge_pack 을 부모 검증 산출의 장부로 다시 지음(사후 검사 — 같은 장부 → 같은 처분 줄). 실패면 까닭 글."""
    try:
        hdr = F.read_json(par / "qverify.json")
        calls = list(F.iter_shards(par / "calls"))
        p = QverifyParams.model_validate(
            M.read_resolved_config(par / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        )
    except (OSError, ValueError, KeyError, M.ManifestError, ValidationError) as e:
        return f"부모 검증 산출을 다시 읽지 못합니다: {e}"
    L, lf = load(p, out)
    if L is None:
        return "입력을 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3])
    ledger = {str(x["id"]): x for x in calls}
    structured = (hdr.get("verifier") or {}).get("structured") or "none"

    def fetch(_phase: str, reqs: list[QV.Req]) -> dict[str, dict[str, Any]]:
        got: dict[str, dict[str, Any]] = {}
        for rq in reqs:
            if rq.id not in ledger:
                raise LedgerMissing(rq.id)
            got[rq.id] = dict(ledger[rq.id])
        return got

    try:
        B, stats, xinfo = build(L, out, fetch, structured=structured)
    except LedgerMissing as e:
        return f"조립이 부른 호출 {e} 이 장부에 없습니다"
    o = outputs(B, L, ledger, served=(hdr.get("verifier") or {}).get("served"), structured=structured, stats=stats, xinfo=xinfo,
                leak_rule=stats["rule"], student_tokens=hdr["cost"]["accepted"]["student_tokens"], use=use_of(L))  # fmt: skip
    return list(o["outcomes"]), planted_rows(B), dict(o["header"]["judge_pack"])


def report_postcheck(d: Path, out: Path | None) -> list[F.Finding]:
    """qgen_report(qv_report) — report.shape(두 자리만 · 글 없음 · 사유 닫힌 목록) · report.ledger_matches_records(처분 줄 = 부모 기록·머리 셈)."""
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
    cmd = doc.get("command")
    miss = [k for k in (*need_k, *REPORT_HEAD.get(str(cmd), ())) if k not in doc]
    if miss:
        f.append(
            _fail("report.shape", f"report.json 에 없는 칸 {miss}(명령별 머리 칸 — §35.14 표)")
        )
    if cmd == "qgen" and doc.get("parent_content_id") is not None:
        f.append(
            _fail(
                "report.shape",
                "qgen 보고의 parent_content_id 는 null(부모 산출 없음 — 입력 청크는 inputs)",
            )
        )
    statuses = ("candidate", "dropped") if cmd == "qgen" else OUTCOMES
    rv = doc.get("rule_versions") or {}
    allowed = (
        set(QC.drop_reasons(G.gen_rev(rv) >= 2, G.gen_rev(rv) == 3))
        if cmd == "qgen"
        else set(QV_DROP_REASONS_ALL if PICK_RULE_V2 in rv else QV_DROP_REASONS_V1)
    )
    v3 = QV3_RULE in rv and cmd == COMMAND
    line_keys = {"id", "status", "reason", "tags", *(OUTCOME_V3_KEYS if v3 else ())}
    for r in rows:
        if (
            set(r) - line_keys
            or (v3 and not set(OUTCOME_V3_KEYS) <= set(r))
            or r.get("status") not in statuses
            or (r["status"] == "dropped") != ("reason" in r)
            or ("reason" in r and r["reason"] not in allowed)
        ):
            f.append(
                _fail(
                    "report.shape",
                    f"처분 줄 {r.get('id')}: 칸·처분·사유가 계약 밖(글 칸 없음 · 처분 {statuses} · 사유 닫힌 목록)",
                )
            )
            break
    ids = [r.get("id") for r in rows]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        f.append(_fail("report.shape", "처분 줄이 id 순·유일이 아닙니다"))
    if cmd not in ("qgen", COMMAND):
        f.append(_fail("report.shape", f"report.json command = {cmd!r} — qgen·qverify 만"))
        return f + F.common_postcheck(d, ())
    par = None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        cid = (body.get("parents_in_run") or {}).get("qgen" if cmd == "qgen" else ROLE)
        par = F.find_artifact(out, str(cid)) if cid else None
    except (OSError, M.ManifestError, KeyError):
        par = None
    if par is None:
        f.append(
            _fail(
                "report.ledger_matches_records",
                "부모 산출(같은 실행의 후보·검증 문답)을 찾지 못합니다",
            )
        )
    elif cmd == "qgen":
        cands = list(F.iter_shards(par / "candidates"))
        want = [
            {
                "id": r["id"],
                "status": r["status"],
                **({"reason": r["reason"]} if r["status"] == "dropped" else {}),
            }
            for r in cands
        ]
        got = [{k: v for k, v in r.items() if k != "tags"} for r in rows]
        if (
            want != got
            or doc.get("counts") != F.read_json(par / "qgen.json").get("counts")
            or doc.get("records_content_id") != M.read_manifest(par).get("content_id")
            or doc.get("parent_content_id") is not None
        ):
            f.append(
                _fail(
                    "report.ledger_matches_records",
                    "처분 줄·셈이 부모 후보 산출(candidates·qgen.json counts)과 다름",
                )
            )
    else:
        recs = {str(r["id"]) for r in F.iter_shards(par / "records")}
        acc = {str(r["id"]) for r in rows if r["status"] in ("pass", "pass_split")}
        hc = F.read_json(par / "qverify.json")["counts"]
        oc = Counter(str(r["status"]) for r in rows)
        dr = Counter(str(r["reason"]) for r in rows if r["status"] == "dropped")
        if (acc != recs or oc.get("pass", 0) != hc["pass"] or oc.get("pass_split", 0) != hc["pass_split"]
                or oc.get("verify_missing", 0) != hc["verify_missing"] or dict(dr) != {k: v for k, v in hc["dropped"].items() if v}
                or len(rows) != hc["in"]):  # fmt: skip
            f.append(
                _fail(
                    "report.ledger_matches_records",
                    f"처분 줄 셈 {dict(oc)} · 사유 {dict(dr)} 이 부모 머리 {hc}·기록 {len(recs)} 과 다름",
                )
            )
        pm = M.read_manifest(par)
        want_parent = next(
            (str(x["content_id"]) for x in pm.get("parents") or [] if x.get("role") == "cands"),
            None,
        )
        if (
            doc.get("records_content_id") != pm.get("content_id")
            or doc.get("parent_content_id") != want_parent
        ):
            f.append(_fail("report.ledger_matches_records",
                           f"records_content_id·parent_content_id 가 같은 실행의 검증 문답 산출({pm.get('content_id')})·그 후보 부모({want_parent})와 다름"))  # fmt: skip
        f += audit_findings(d, doc, rows, sorted(recs), cid=str(pm.get("content_id")), split=sorted(str(r["id"]) for r in rows if "blind_split" in (r.get("tags") or [])
                                                                                                    and r["status"] in ("pass", "pass_split")))  # fmt: skip
        if v3:  # 판 3 — 심은 사본 격리 · 처분 줄(checks·votes·cf)·planted·judge_pack 을 부모 장부로 다시 지어 대조
            pids = [str(x.get("plant_id")) for x in doc.get("planted") or []]
            if set(pids) & (recs | {str(r["id"]) for r in rows}):
                f.append(
                    _fail(
                        "qv.plant_isolated",
                        f"심은 사본 id 가 검증 기록·처분 줄에 있습니다 {sorted(set(pids) & recs)[:3]}",
                    )
                )
            again = rebuild_report_v3(par, out)
            if isinstance(again, str):
                f.append(_fail("report.ledger_matches_records", again))
            else:
                if [G.canon(x) for x in again[0]] != [G.canon(x) for x in rows]:
                    f.append(
                        _fail(
                            "report.ledger_matches_records",
                            "처분 줄(checks·votes·cf)을 부모 장부로 다시 지은 결과가 산출과 다릅니다",
                        )
                    )
                if G.canon(again[1]) != G.canon(doc.get("planted")) or G.canon(again[2]) != G.canon(
                    doc.get("judge_pack")
                ):
                    f.append(
                        _fail(
                            "report.ledger_matches_records",
                            "planted·judge_pack 을 부모 장부로 다시 지은 결과가 산출과 다릅니다",
                        )
                    )
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_fail("respgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, ())


#: 감사 층 재구성의 모집단(〔plan-reviewer 131908Z 조건 2〕 — qvaudit.draw 와 같은 순서 A → B → C · 층별 n = A: 파라미터 audit_n · B: B_MAX · C: C_MAX)
LAYER_SOURCES = {
    "A": "A = 최종 산출의 채택 id 전체에서 sha256(audit:<seed>:<id>) 순 추출(n_A = audit_n · 승인 오류율 분모는 A 만)",
    "B": f"B = A 를 뺀 뒤 blind_split 꼬리표가 붙은 채택 id 에서 sha256(audit-b:<seed>:<id>) 순 추출(≤ {A.B_MAX})",
    "C": f"C = 처분 줄의 탈락 id 를 사유별로 나눠 n_C(≤ {A.C_MAX})를 사유별 탈락 수에 비례 배분(끝수는 큰 사유부터 · 동률이면 사유 이름 순) · 사유마다 sha256(audit-c:<seed>:<id>) 순 추출",
}


def audit_findings(d: Path, doc: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], accepted: Sequence[str], *, cid: str, split: Sequence[str],
                   route: Mapping[str, str] | None = None) -> list[F.Finding]:  # fmt: skip
    """감사 표본 재구성(〔plan-reviewer 125910Z 조건 1〕) — 최종 산출 id(채택)·처분 줄·기록된 seed·파라미터 audit_n 으로 §35.16 추출식
    (sha256("audit:<seed>:<id>") 순 앞 n)을 **다시 돌려** 층 A·B·C 를 짓고 보고값과 통째로 대조(같은 경로 안 표본 치환도 잡음).
    route(qanswer) 가 있으면 층 A 를 실제 경로로 나눈 by_route{경로: {ids_sha256, n}} 도 대조."""
    a = doc.get("audit") or {}
    try:
        params = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        n = int(params["audit_n"])
        seed = int(params["audit_seed"])
    except (OSError, M.ManifestError, KeyError, TypeError, ValueError) as e:
        return [
            _fail(
                "report.ledger_matches_records",
                f"감사 파라미터(audit_seed·audit_n)를 resolved_config 에서 읽지 못합니다: {e}",
            )
        ]
    dropped = [(str(r["id"]), str(r["reason"])) for r in rows if r.get("status") == "dropped"]
    want = A.draw(
        accepted=list(accepted),
        split_tagged=list(split),
        dropped=dropped,
        seed=seed,
        n=n,
    )
    want["population"]["content_id"] = cid
    if route is not None:
        want["layers"]["A"]["by_route"] = A.by_route(want["layers"]["A"]["ids"], route)
    f: list[F.Finding] = []
    if a.get("seed") != seed or (a.get("population") or {}) != want["population"]:
        f.append(_fail("report.ledger_matches_records",
                       f"감사 모집단 {a.get('population')}·seed {a.get('seed')} 이 최종 산출(N {want['population']['N']} · content_id {cid})·파라미터 seed {seed} 와 다름"))  # fmt: skip
    for lay in ("A", "B", "C"):
        if G.canon((a.get("layers") or {}).get(lay)) != G.canon(want["layers"][lay]):
            f.append(_fail("report.ledger_matches_records",
                           f"감사 층 {lay} 이 추출식(sha256(audit:<seed>:<id>) 순 앞 n — seed {seed} · 층 A n {n})으로 다시 뽑은 표본과 다름 — "
                           f"재구성 입력 = 최종 산출 id·처분 줄(outcomes)·seed·층별 n, 순서 A → B → C: {LAYER_SOURCES[lay]}"))  # fmt: skip
    return f


def _paths(d: Path, out: Path) -> list[F.Finding]:
    return [
        F.Finding("respgen.no_absolute_paths", "postcheck_failed", x)
        for x in F.no_absolute_paths_problems(d, out)
    ]
