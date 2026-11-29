# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·GK·GC·PL·R·C)
"""examgen 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/examgen.md §9, 생성 공통 §G15.4, 공통 §A5.

공통 항목(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)의 구현은 엔진 `gencheck`·`gencli` 에 있고, 이 파일은 이 도구 고유 검사만 갖는다.
postcheck 는 산출물을 **처음부터 다시** 셈한다(자기 인증 금지): 닻 고르기는 같은 입력에서 다시 짓고(`units.covers_input`), 레코드마다 한 자리 차이·부정 셈을
같은 순수 함수로 다시 돌리며(`egf.single_site`), 두 판정의 최종 답을 호출 기록에서 다시 읽어 대조하고(`egf.judged_false`·`eg.rederive`), 닻 글을 풀과 바이트 대조한다(`egf.anchor_text`).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from . import _frame as F
from . import egaccept as A
from . import egchk as C
from . import egrules as R
from . import packdata as _packdata  # noqa: F401 — 엔진 bind(단독 postcheck 경로에서도 frame·manifest 가 묶이게 — casegen CG2 교훈)
from . import plan as PL
from ._vendor import manifest as M
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen.cleanup import clean_generated
from ._vendor.pmodel_gen.factcheck import fix_fullwidth
from .meaning import MEASURES_MEANING
from .params import EG_SUBJECTS_V1, OUTDATED, SOURCES_ALLOWED, UNACCEPTED, ExamgenParams

TOOL = "examgen"
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
STATUSES = GK.STATUSES
UNIT_KEYS = GK.UNIT_KEYS
UNITS_HEAD = {
    "pack",
    "plugins",
    "gencore",
    "tool",
    "contract_version",
    "scope",
    "use",
    "purpose",
    "model",
    "endpoint",
    "harness",
    "skills",
    "judge_skills",
    "tools",
    "judge_tools",
    "prompt_ids",
    "sampling",
    "checker_version",
    "cleanup_rule",
    "numnorm",
    "inputs",
    "setup_params_sha256",
    "counts",
}
REC_KEYS = {"id", "meta", "anchor", "statement", "edit", "judges", "gen"}
META_KEYS = {"source", "source_doc_id", "unit_key", "topic_key", "subject", "split", "exposure_key"}
ANCHOR_KEYS = {"key", "doc_id", "start", "end", "text"}
EDIT_KEYS = {"kind", "gen_kind", "at", "from", "to"}
GEN_KEYS = {"unit_id", "unit_key", "chunk_sha256", "use", "pack", "generator", "attempts", "flags"}
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
#: 참 보기 판정을 반드시 켜야 하는 원천(D2-0703 ① — 교재·매뉴얼 참 문장 결함 30~60%, 규칙만으로 검수 기준을 못 넘음). 법령·판례는 선택
TRUE_VET_REQUIRED = ("police_textbook", "police_manual")
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리(엔진 틀이 부를 때마다 값을 읽음)
ENGINE_FACTORY: Callable[[Any], Any] | None = None
#: 풀 보존 목록이 다를 때의 회복 글(계약 §9 — 무엇이/왜/어떻게)
POOL_REGISTRY_MSG = (
    "거짓 문장의 재료 풀(`trainset exam_pool <원천>`)을 지을 때의 보존 목록이 이 실행과 다릅니다. 평가 보존 문장이 거짓 보기 재료로 새지 않게 같은 목록이어야 합니다. "
    "풀 단계를 지금 보존 목록으로 다시 돌린 뒤 이 단계를 다시 돌립니다."
)


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── precheck ─────────────────────────────


def _after_required(p: ExamgenParams, command: str) -> list[F.Finding]:
    """도구 고유 파라미터 검사 — 엔진 「사람이 정할 값」 검사 앞."""
    f: list[F.Finding] = []
    bad = [k for k in UNACCEPTED if getattr(p, k, None) is not None]
    if bad:
        f.append(
            F.Finding(
                "params.not_accepted",
                "param_invalid",
                f"examgen 은 공통 칸 {', '.join(bad)} 를 받지 않습니다(null 만 — 계약 §9). 레시피·config 배선에서 그 키를 빼십시오",
            )
        )
    if p.harness != "single_call":
        f.append(
            F.Finding(
                "params.implemented",
                "param_invalid",
                "harness 는 single_call 만 받습니다 — 쓰기·눈 가린 판정 두 단계는 단일 호출입니다(판정 칸은 언제나 도구 반복, 계약 §4 ⑤)",
            )
        )
    if p.c2_retry:
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                "c2_retry 는 계약 상수 거짓입니다 — 판정 탈락분은 고쳐 쓰지 않고 버립니다(엄격 검증, 계약 §4 ③). 설정에서 그 키를 빼십시오",
            )
        )
    out = sorted(set(p.anchor_quota or {}) - set(EG_SUBJECTS_V1))
    if out:
        f.append(
            F.Finding(
                "params.anchor_quota_subjects",
                "param_invalid",
                f"anchor_quota 의 과목 {out} 가 과목 표(EG_SUBJECTS_V1: {', '.join(EG_SUBJECTS_V1)}) 밖입니다 — config examgen.anchor_quota 의 열쇠를 과목 표 이름으로 고칩니다",
            )
        )
    tg = getattr(p, "subject_targets", None)
    if tg is not None:
        bad = sorted(set(tg) - (set(EG_SUBJECTS_V1) - {"그 밖"}))
        if bad:
            f.append(
                F.Finding(
                    "params.subject_targets",
                    "param_invalid",
                    f"subject_targets 의 과목 {bad} 는 받지 않습니다 — 열쇠는 과목 표(EG_SUBJECTS_V1)의 「그 밖」 밖 과목({', '.join(x for x in EG_SUBJECTS_V1 if x != '그 밖')})이고, 「그 밖」은 비중이 아니라 상한 subject_other_max 로 줍니다(config examgen.subject_targets·subject_other_max)",
                )
            )
        if not any(v > 0 for v in tg.values()):
            f.append(
                F.Finding(
                    "params.subject_targets",
                    "param_invalid",
                    "subject_targets 의 비중이 모두 0 입니다 — 과목 목표를 주지 않으려면 null 로 둡니다(config examgen.subject_targets)",
                )
            )
        if p.anchor_quota is not None:
            f.append(
                F.Finding(
                    "params.subject_targets",
                    "param_invalid",
                    "subject_targets 와 anchor_quota 를 함께 줄 수 없습니다 — 과목 몫을 비중으로 정하면(subject_targets) 원천 × 과목 닻 수(anchor_quota)는 null 로 둡니다",
                )
            )
    if p.model is not None:
        jn = (p.paired_models or {}).get(p.model.name)
        if not jn:
            f.append(
                F.Finding(
                    "judge.paired",
                    "param_invalid",
                    f"판정 모델이 생성 모델({p.model.name})과 달라야 합니다(교차 판정 — Qwen 생성·gpt-oss 판정, D2-0453 ②) — paired_models 에 이 모델의 판정 모델을 적으십시오",
                )
            )
        elif jn == p.model.name:
            f.append(
                F.Finding(
                    "judge.paired",
                    "judge_self_judging",
                    f"판정 모델 {jn} 이 생성 모델과 같습니다(교차 판정 — D2-0453 ②). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시",
                )
            )
    return f


def validate(raw: dict[str, Any], command: str) -> tuple[ExamgenParams | None, list[F.Finding]]:
    return GK.validate_params(  # type: ignore[no-any-return]
        raw,
        command,
        params_cls=ExamgenParams,
        outdated=OUTDATED,
        pack=_pack,
        need={
            "generate": ["pool", "registry", "blocklist", "model"],
            "calibrate": ["sheets", "pools", "answer_sets", "model"],
        },
        after_required=_after_required,
        undecided_keys=("judge_max_model_calls",),
    )


def _pack() -> Any:
    from . import packdata as PK  # noqa: PLC0415

    return PK.pack()


def pool_findings(p: ExamgenParams, pool: F.Input) -> list[F.Finding]:
    """`inputs.pool_source`(풀 원천 ∈ 네 원천 · 원천 하나) · `inputs.pool_registry_same`(풀의 보존 목록 = 이 run 의 registry) · `inputs.rights`(B5)."""
    f: list[F.Finding] = []
    srcs: Counter[str] = Counter()
    no_sha: list[str] = []
    for r in F.iter_shards(pool.dir / "records"):
        meta = r.get("meta") or {}
        srcs[str(meta.get("source") or "")] += 1
        if not _SHA.match(str(meta.get("doc_sha256") or "")):
            no_sha.append(str(r.get("id")))
    if no_sha:
        f.append(
            F.Finding(
                "inputs.pool_doc_sha",
                "input_invalid",
                f"풀 레코드 {len(no_sha)} 개에 meta.doc_sha256(부모 정제 문서 학습 뷰 글 sha256)이 없습니다(예: {no_sha[0]}) — 거짓 레코드의 문서 단위 계보(gen.chunk_sha256)를 지을 수 없습니다. "
                "풀 단계(`trainset exam_pool`)를 지금 판(계약 판 4 이상)으로 다시 돌린 뒤 이 단계를 다시 돌립니다",
            )
        )
    need = sorted(s for s in srcs if s in TRUE_VET_REQUIRED)
    if need and not p.true_vet:
        f.append(
            F.Finding(
                "params.true_vet",
                "param_invalid",
                f"{need[0]} 풀은 참 보기 판정(true_vet)을 켜야 합니다 — 교재·매뉴얼 참 문장은 규칙만으로 결함을 거르지 못합니다(D2-0703 ①). "
                f"config examgen.true_vet.{need[0]} 를 true 로 두고 다시 돌립니다",
            )
        )
    out = sorted(s for s in srcs if s not in SOURCES_ALLOWED)
    if out:
        f.append(
            F.Finding(
                "inputs.pool_source",
                "source_not_allowed",
                f"풀에 이 도구가 받지 않는 원천 {out} 이 있습니다(받는 원천: {', '.join(SOURCES_ALLOWED)} — 수사 교재 사건기록은 뺌, 계약 §3). 레시피 pool 입력을 네 원천의 풀로 바꿉니다",
            )
        )
    elif len(srcs) > 1:
        f.append(
            F.Finding(
                "inputs.pool_source",
                "input_invalid",
                f"풀에 원천이 {len(srcs)} 개 섞였습니다({sorted(srcs)}) — 원천마다 run 하나(권리 최솟값 전파). 원천별 풀을 넣습니다",
            )
        )
    m = pool.manifest or {}
    regs = [x.get("content_id") for x in m.get("parents") or [] if x.get("role") == "registry"]
    want = p.registry.content_id if p.registry else None
    if not regs or regs[0] != want:
        f.append(F.Finding("inputs.pool_registry_same", "input_invalid", POOL_REGISTRY_MSG))
    why = F.rights_action_problem(pool, "train")
    if why:
        f.append(F.Finding("inputs.rights", "rights_action_denied", why))
    return f


def extra_findings(p: ExamgenParams, out: Path, extras: Any, pool: F.Input) -> list[F.Finding]:
    return pool_findings(p, pool)


def all_skill_names() -> list[str]:
    from .egreq import gen_skill_names, judge_skill_names  # noqa: PLC0415

    u = PL.ExamUnit(id="x", sha256="", text="")
    return sorted({*gen_skill_names(u), *judge_skill_names(u)})


def skills_findings(out: Path) -> list[F.Finding]:
    from . import packdata as PK  # noqa: PLC0415

    return GK.skills_findings(TOOL, PK.SKILLS_DIR, all_skill_names(), out)  # type: ignore[no-any-return]


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함(cli 가 이 모듈을 import)

    if command == "calibrate":
        from . import calib as CB  # noqa: PLC0415

        p, f = validate(raw, command)
        if p is None:
            return f
        return CB.precheck(p, Path(out), f)
    return GC.precheck(GENTOOL, command, raw, out)  # type: ignore[no-any-return]


# ───────────────────────────── postcheck ─────────────────────────────


class Inputs:
    """postcheck 가 입력에서 다시 만드는 것 — 풀 레코드·보존 목록·차단목록 열쇠·닻 고르기."""

    def __init__(self, out: Path, p: ExamgenParams) -> None:
        from types import SimpleNamespace  # noqa: PLC0415

        from ._vendor.pmodel_gen.gencli import HeldUnits  # noqa: PLC0415

        assert p.pool and p.registry and p.blocklist and p.model

        def ld(role: str, ref: Any, typ: str) -> F.Input:
            return F.load_input(
                out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=True
            )

        self.pool_in = ld("pool", p.pool, "exam_pool_jsonl")
        reg = ld("registry", p.registry, "id_registry")
        blk = ld("blocklist", p.blocklist, "blocklist")
        self.held = PL.held_index(HeldUnits.from_lines(F.iter_shards(reg.dir / "units")))
        self.keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
        self.rows = list(F.iter_shards(self.pool_in.dir / "records"))
        self.by_id = {str(r["id"]): r for r in self.rows}
        self.plan = PL.plan_units(SimpleNamespace(params=p), self.rows, self.held)


def _units_dir(d: Path, out: Path, siblings: Mapping[str, Path] | None) -> Path | None:
    return GK.units_dir(TOOL, d, out, siblings)  # type: ignore[no-any-return]


def read_records(d: Path, findings: list[F.Finding]) -> list[dict[str, Any]]:
    """records/ 샤드를 읽음 + layout.records_shards·jsonl.parse_utf8."""
    rec = Path(d) / "records"
    names = sorted(x.name for x in rec.iterdir()) if rec.is_dir() else []
    idx = []
    for n in names:
        m = _SHARD.match(n)
        if not m:
            findings.append(
                _f("layout.records_shards", f"records/{n}: shard_NNNNNN.jsonl.zst 꼴이 아닙니다")
            )
        else:
            idx.append(int(m.group(1)))
    if idx != list(range(len(idx))):
        findings.append(
            _f("layout.records_shards", f"샤드 번호가 0 부터 연속이 아닙니다: {idx[:10]}")
        )
    rows: list[dict[str, Any]] = []
    for sh in F.shard_paths(rec):
        try:
            lines = list(F.read_lines(sh))
        except Exception as e:  # noqa: BLE001 — zstd·UTF-8 해석 실패를 그대로 셈
            findings.append(
                _f("jsonl.parse_utf8", f"records/{sh.name}: 읽지 못함 — {type(e).__name__}: {e}")
            )
            continue
        for i, line in lines:
            try:
                r = json.loads(line)
            except ValueError as e:
                findings.append(_f("jsonl.parse_utf8", f"records/{sh.name}:{i}: {e}"))
                continue
            if not isinstance(r, dict):
                findings.append(_f("jsonl.parse_utf8", f"records/{sh.name}:{i}: 객체가 아님"))
                continue
            rows.append(r)
    return rows


def _all_nfc(node: Any) -> bool:
    if isinstance(node, str):
        return unicodedata.is_normalized("NFC", node)
    if isinstance(node, Mapping):
        return all(_all_nfc(k) and _all_nfc(v) for k, v in node.items())
    if isinstance(node, list):
        return all(_all_nfc(x) for x in node)
    return True


def site_problem(r: Mapping[str, Any]) -> str | None:
    """`egf.single_site` — statement = anchor.text 에 edit 한 자리 바꿈을 적용한 글 · 어절 차이 덩이 하나 · 부정 셈이 늘지 않음 · 부정 걷기만이 아님."""
    a = str(r["anchor"]["text"])
    st = str(r["statement"])
    e = r["edit"]
    at = e.get("at")
    if e.get("kind") != "gen" or e.get("gen_kind") not in R.EG_KINDS_V1:
        return f"edit.kind {e.get('kind')!r}·gen_kind {e.get('gen_kind')!r} 가 닫힌 값 밖"
    if not (
        isinstance(at, list)
        and len(at) == 2
        and all(isinstance(x, int) for x in at)
        and 0 <= at[0] <= at[1] <= len(a)
    ):
        return f"edit.at {at!r} 가 원문 구간이 아님"
    if a[at[0] : at[1]] != e.get("from") or a[: at[0]] + str(e.get("to")) + a[at[1] :] != st:
        return "statement 가 원문에 edit 한 자리 바꿈을 적용한 글과 다름"
    d = R.diff(a, st)
    if not d.ok:
        return f"한 자리 차이가 아님 — {d.why}"
    if list(d.at) != list(at):
        return f"edit.at {at} 가 최소 차이 구간 {list(d.at)} 와 다름"
    if R.neg_added(a, st):
        return "부정 표지 셈이 늘어남"
    if R.neg_only(a, st, d):
        return "부정만 걷어 낸 꼴"
    return None


def _content_json(call: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """호출 기록의 응답 → 구조 출력(본문 JSON 또는 마지막 도구 호출 인수)."""
    if not call:
        return None
    msg = ((call.get("response") or {}).get("raw") or {}).get("choices", [{}])[0].get(
        "message"
    ) or {}
    for tc in reversed(msg.get("tool_calls") or []):
        try:
            return json.loads((tc.get("function") or {}).get("arguments") or "")  # type: ignore[no-any-return]
        except ValueError:
            return None
    try:
        v = json.loads(msg.get("content") or "")
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def finals(ln: Mapping[str, Any], calls: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """단위 장부 줄 + 호출 기록 → 단계별 마지막 구조 출력 {vet, write, assess, assess2, judge}. assess2 = 눈 가린 판정 둘째 호출(엔진 gc-16 반복 표 — 시도 줄 `votes`, 없으면 None)."""
    out: dict[str, Any] = {}
    for step in ("vet", "write", "assess"):
        att = [a for a in ln.get("attempts") or [] if a.get("step") == step and a.get("call_keys")]
        out[step] = _content_json(calls.get(att[-1]["call_keys"][-1])) if att else None
        if step == "assess":
            vs = (att[-1].get("votes") or []) if att else []
            vk = (vs[0].get("call_keys") or []) if vs else []
            out["assess2"] = _content_json(calls.get(vk[-1])) if vk else None
    jk = (ln.get("c2") or {}).get("call_keys") or []
    out["judge"] = _content_json(calls.get(jk[-1])) if jk else None
    return out


#: 채택 규칙 판 2(eg-accept-2 — 계약 §20.11)를 쓰는 첫 묶음 판. 그 앞 판 레코드는 옛 규칙으로 재검사(옛 산출 단독 재검사)
ACCEPT2_SINCE_PACK = 5


def judge_quote_miss(anchor: str, j: Mapping[str, Any] | None) -> bool:
    """장부의 판정 칸 최종 답 → 인용 재대조 실패(엔진과 같은 인용 맞춤·재대조 — check_judge_snapped)."""
    from ._vendor.pmodel_gen.cells.judge import check_judge_snapped  # noqa: PLC0415

    pk = _pack()
    cl = pk.checklist(pk.decl["flow"]["judge"]["checklist"])
    res = check_judge_snapped(
        dict(j or {}),
        anchor,
        cl["reasons"],
        checklist_items=[it["id"] for it in cl["items"]],
    )
    return A.quote_miss(res.verdict, res.quotes)


def accept2_problem(r: Mapping[str, Any], fin: Mapping[str, Any], true_vet: bool) -> str | None:
    """판 5 레코드 — 장부의 A1·A2·J 답으로 채택 규칙 판 2 를 다시 셈: 채택이어야 하고 `gen.flags` 가 다시 센 표지와 같아야 함(자기 인증 금지)."""
    a1, a2, j = fin.get("assess"), fin.get("assess2"), fin.get("judge")
    if a2 is None:
        return "장부에 눈 가린 판정 둘째 호출(반복 표 votes)의 응답이 없음"
    why = A.assess_hard(a1) or (A.EASY_VOTE if A.assess_vote_problem([a1, a2]) else None)
    if why is None:
        out = A.decide_judge(j, [a1, a2])
        why = None if out == "pass" else out
    if why is not None:
        return f"장부 응답으로 다시 센 채택 규칙 판 2 가 채택이 아님 — {why}"
    anchor = str(r["anchor"]["text"])
    want = A.flags_of(
        anchor=anchor,
        statement=str(r["statement"]),
        a1=a1,
        a2=a2,
        j=j,
        j_quote_miss=judge_quote_miss(anchor, j),
        true_vet=true_vet,
    )
    got = list(((r.get("gen") or {}).get("flags")) or [])
    if got != want:
        return f"gen.flags {got} ≠ 장부 응답으로 다시 센 표지 {want}"
    bad = sorted(set(got) - set(A.EG_FLAGS_V1))
    if bad:
        return f"gen.flags 에 닫힌 목록 EG_FLAGS_V1 밖 표지 {bad}"
    return None


def statement_of(w: Mapping[str, Any], anchor: str) -> str:
    """쓰기 단계 답(WriteOut) → 진술 — 엔진과 같은 정리(NFC·전각 · clean_generated)."""
    raw = unicodedata.normalize("NFC", fix_fullwidth(str(w.get("statement") or "")))
    st, _cl = clean_generated(raw, anchor)
    return st


def rederive(r: Mapping[str, Any], fin: Mapping[str, Any], true_vet: bool = False) -> str | None:
    """`eg.rederive` — 장부 마지막 쓰기 응답에서 진술(엔진과 같은 정리)·한 자리 차이·두 판정 답을 다시 지어 레코드와 대조.
    묶음 판 5(§20.11 X2): 장부의 A1·A2·J 로 채택 규칙 판 2 를 다시 세어 채택 · `gen.flags` 일치까지."""
    w, a, j = fin.get("write"), fin.get("assess"), fin.get("judge")
    if not (w and a and j):
        return "장부에 쓰기·눈 가린 판정·판정 칸의 마지막 응답이 다 있지 않음"
    st = statement_of(w, str(r["anchor"]["text"]))
    d = R.diff(str(r["anchor"]["text"]), st)
    want_id = C.record_id(str(r["anchor"]["key"]), st)
    if (
        st != r["statement"]
        or want_id != r["id"]
        or list(d.at) != list(r["edit"]["at"])
        or w.get("kind") != r["edit"]["gen_kind"]
    ):
        return "레코드 진술·id·edit 가 장부 마지막 쓰기 응답에서 다시 지은 것과 다름"
    ja, jj = r["judges"]["assess"], r["judges"]["judge"]
    if (a.get("label"), a.get("point"), a.get("quote")) != (
        ja.get("label"),
        ja.get("point"),
        ja.get("quote"),
    ):
        return "judges.assess 가 장부의 눈 가린 판정 응답과 다름"
    if (j.get("label"), j.get("point")) != (jj.get("label"), jj.get("point")):
        return "judges.judge 가 장부의 판정 응답과 다름"
    if list(j.get("reasons") or []) != list(jj.get("reasons") or []):
        return "judges.judge.reasons 가 장부의 판정 응답 이유와 다름"
    pv = _pack_major(r)
    if pv is not None and pv >= ACCEPT2_SINCE_PACK:
        return accept2_problem(r, fin, true_vet)
    if list(((r.get("gen") or {}).get("flags")) or []):
        return "묶음 판 4 이하 레코드인데 gen.flags 가 비지 않음"
    return None


def vetted_problem(
    r: Mapping[str, Any], fin: Mapping[str, Any] | None, true_vet: bool
) -> str | None:
    """`eg.vetted`(계약 §17) — true_vet 켬: judges.vet 의 두 칸(눈 가린 Qwen 단계 outcome ok·세 항목 참 / 판정 칸 src_* 세 칸 참)이 모두 통과이고
    장부의 마지막 참 보기 판정 응답·판정 칸 응답과 같음. 끔: judges.vet = null(그 run 장부에 참 보기 판정 호출이 없음).
    묶음 판 5(§20.11 ③ (다)): 판정 칸 src_* 는 기록만이라 「통과」를 요구하지 않고 장부와 같은지만 봄(참 보기 판정 단계 칸은 그대로 통과 요구)."""
    v = (r.get("judges") or {}).get("vet")
    if not true_vet:
        if v is not None:
            return "true_vet 끔인데 judges.vet 이 있음"
        if fin is not None and fin.get("vet") is not None:
            return "true_vet 끔인데 장부에 참 보기 판정 응답이 있음"
        return None
    if not isinstance(v, dict) or set(v) != {"assess", "judge"}:
        return "true_vet 켬인데 judges.vet{assess, judge} 가 없음"
    va, vj = v["assess"] or {}, v["judge"] or {}
    why = C.vet_problem({**va, "verdict": va.get("outcome")})
    if why:
        return f"judges.vet.assess 가 통과가 아님 — {why}"
    bad = [k for k in C.VET_ITEMS if vj.get(k) is not True]
    pv = _pack_major(r)
    if bad and (pv is None or pv < ACCEPT2_SINCE_PACK):
        # 묶음 판 5(§20.11 ③ (다)): 판정 칸 원문 점검은 기록만(표지 judge_source — 닻 거름은 trainset 이 judges.vet 두 판정 통과로 함, D2-0703 ①) → 장부 대조만
        return f"judges.vet.judge 원문 점검 {bad} 가 참이 아님"
    if fin is not None:
        a, j = fin.get("vet") or {}, fin.get("judge") or {}
        if (
            a.get("verdict") != va.get("outcome")
            or any(a.get(k) != va.get(k) for k in C.VET_ITEMS)
            or list(a.get("reasons") or []) != list(va.get("reasons") or [])
        ):
            return "judges.vet.assess 가 장부의 참 보기 판정 응답과 다름"
        if any(j.get(f"src_{k}") != vj.get(k) for k in C.VET_ITEMS):
            return "judges.vet.judge 가 장부의 판정 칸 원문 점검 칸과 다름"
    return None


#: 결함 코드별 질문 칸(codes)을 낸 첫 묶음 판(판 3 — 계약 §20.2). 그 앞 판 레코드는 codes 대조를 하지 않음(옛 산출 단독 재검사)
CODES_SINCE_PACK = 3
#: 지움 금지(eg.no_delete — 계약 §20.12 ④ 1)를 쓰는 첫 묶음 판. 그 앞 판 레코드는 해당 없음(옛 산출 단독 재검사)
NO_DELETE_SINCE_PACK = 6


def _pack_major(r: Mapping[str, Any]) -> int | None:
    try:
        return int(str(((r.get("gen") or {}).get("pack") or {}).get("version")))
    except ValueError:
        return None


def judged_problem(r: Mapping[str, Any], fin: Mapping[str, Any] | None) -> str | None:
    """`egf.judged_false`(types.toml 정의) — assess.label = false · judge.outcome = pass ∧ label = false · 두 made_true_by 빈 목록(장부 응답).
    묶음 판 5(§20.11 X6): point 겹침은 기록만(gen.flags — eg.rederive 가 다시 셈) · 판 4 이하 레코드는 옛 정의 그대로(두 point 가 차이 구간과 겹침)."""
    a, st = str(r["anchor"]["text"]), str(r["statement"])
    ja, jj = r["judges"].get("assess") or {}, r["judges"].get("judge") or {}
    if ja.get("label") != "false":
        return f"judges.assess.label = {ja.get('label')!r}"
    if jj.get("outcome") != "pass" or jj.get("label") != "false":
        return f"judges.judge outcome {jj.get('outcome')!r}·label {jj.get('label')!r}"
    pv = _pack_major(r)
    if pv is None or pv < ACCEPT2_SINCE_PACK:
        d = R.diff(a, st)
        for who, pt in (("assess", ja.get("point")), ("judge", jj.get("point"))):
            if not (d.ok and R.point_overlaps(st, str(pt or ""), d.at_new)):
                return f"judges.{who}.point 가 바꾼 구간과 겹치지 않음"
    if fin is not None:
        for who in ("assess", "judge"):
            mt = (fin.get(who) or {}).get("made_true_by")
            if mt != []:
                return f"장부의 {who} 응답 made_true_by = {mt!r}(빈 목록이어야 함)"
    return None


def no_delete_problem(r: Mapping[str, Any]) -> str | None:
    """`eg.no_delete`(도구 고유 — 묶음 판 6, 계약 §20.12 ④ 1) — 채택 레코드의 원문·진술을 다시 diff 해 지움 꼴이 아님(쓰기 단계 검사와 같은 함수 — 레코드 칸을 믿지 않음).
    묶음 판 6 앞 레코드는 해당 없음."""
    pv = _pack_major(r)
    if pv is None or pv < NO_DELETE_SINCE_PACK:
        return None
    d = R.diff(str(r["anchor"]["text"]), str(r["statement"]))
    return R.deletion_only(d) if d.ok else None


def codes_clear_problem(r: Mapping[str, Any], fin: Mapping[str, Any] | None) -> str | None:
    """`eg.codes_clear`(도구 고유 — 판 3 계약 §20.2) — 채택 레코드의 두 판정 장부 마지막 응답의 codes 다섯 칸이 모두 거짓(레코드 칸이 아니라 장부에서 다시 읽음 —
    자기 인증 금지). 묶음 판 3 앞 레코드는 해당 없음(옛 산출 단독 재검사). 장부 응답이 없으면 egf.judged_false·eg.rederive 가 따로 지적."""
    if fin is None:
        return None
    pv = _pack_major(r)
    if pv is not None and pv < CODES_SINCE_PACK:
        return None
    if pv is not None and pv >= ACCEPT2_SINCE_PACK:
        # 판 5(§20.11 ③): 경성 (나)(사) 거짓 · 칸 읽힘 · 쉬움 표 < 2 — (가)(마) 는 기록만(gen.flags)
        for who in ("assess", "judge"):
            if fin.get(who) is None:
                continue
            why = C.hard_codes_problem(fin.get(who))
            if why:
                return f"장부의 {who} 응답 — {why}"
        n = A.vote_count(
            [
                A.ba_vote(fin.get("assess")),
                A.ba_vote(fin.get("assess2")),
                A.judge_easy(fin.get("judge")),
            ]
        )
        if n >= 2:
            return f"장부 응답의 쉬움 표 {n}(2 이상이면 채택 안 됨)"
        return None
    for who in ("assess", "judge"):
        if fin.get(who) is None:
            continue
        why = C.codes_problem(fin.get(who))
        if why:
            return f"장부의 {who} 응답 — {why}"
    return None


def post_out(
    d: Path, out: Path, p: ExamgenParams, siblings: Mapping[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    rows = read_records(d, f)
    inp = Inputs(out, p)
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    ud = _units_dir(d, out, siblings)
    lines: list[dict[str, Any]] = []
    calls: dict[str, dict[str, Any]] = {}
    uj: dict[str, Any] = {}
    if ud is None or not (ud / "units.json").is_file():
        f.append(_f("eg.ledger_matches", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = GK.read_units_dir(ud)
        calls = GK.read_calls(ud)
    by_unit = {str(ln["unit_id"]): ln for ln in lines}
    seen: set[str] = set()
    prev: str | None = None
    models: set[str] = set()
    for r in rows:
        rid = r.get("id")
        if not (
            isinstance(rid, str)
            and set(r) == REC_KEYS
            and isinstance(r.get("meta"), dict)
            and set(r["meta"]) == META_KEYS
            and isinstance(r.get("anchor"), dict)
            and set(r["anchor"]) == ANCHOR_KEYS
            and isinstance(r.get("edit"), dict)
            and set(r["edit"]) == EDIT_KEYS
            and isinstance(r.get("judges"), dict)
            and set(r["judges"]) == {"assess", "judge", "vet"}
            and isinstance(r.get("statement"), str)
        ):
            f.append(_f("record.required_fields", f"{rid!r}: 레코드 칸이 계약 §8 꼴과 다름"))
            continue
        g = r.get("gen")
        if not isinstance(g, dict) or set(g) != GEN_KEYS:
            f.append(
                _f("gen.fields", f"{rid}: gen 키가 어긋남 — {sorted(GEN_KEYS ^ set(g or {}))}")
            )
            continue
        if rid in seen:
            f.append(_f("record.id_unique", f"id {rid!r} 가 중복입니다"))
        seen.add(rid)
        if prev is not None and not prev < rid:
            f.append(_f("record.order_by_id", f"순서 어긋남: {prev!r} 다음 {rid!r}"))
        prev = rid
        if not _all_nfc(r):
            f.append(_f("text.nfc", f"{rid}: NFC 가 아닌 글이 있습니다"))
        # 지움 금지(판 6)는 레코드의 원문·진술만으로 다시 셈 — 닻 대조(egf.anchor_text)가 어긋나 아래 검사를 건너뛰어도 재계산은 돈다
        why = no_delete_problem(r)
        if why:
            f.append(_f("eg.no_delete", f"{rid}: {why}"))
        key = str(r["anchor"]["key"])
        src = inp.by_id.get(key)
        if (
            src is None
            or (src.get("anchor") or {}).get("text") != r["anchor"]["text"]
            or any(
                (src.get("anchor") or {}).get(k) != r["anchor"][k]
                for k in ("doc_id", "start", "end")
            )
        ):
            f.append(
                _f("egf.anchor_text", f"{rid}: anchor 가 부모 풀의 {key} 문장과 바이트 같지 않음")
            )
            continue
        if any((src.get("meta") or {}).get(k) != r["meta"][k] for k in META_KEYS):
            f.append(_f("egf.anchor_text", f"{rid}: meta 가 부모 풀 레코드의 칸과 다름"))
        doc_sha = (src.get("meta") or {}).get("doc_sha256")
        if (
            g["unit_id"] != key
            or not _SHA.match(str(g["chunk_sha256"] or ""))
            or g["chunk_sha256"] != doc_sha
            or key not in inp.plan.ids
        ):
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{rid}: gen.unit_id·chunk_sha256 가 다시 지은 닻(풀 문장)·부모 풀의 문서 sha(meta.doc_sha256)와 다름",
                )
            )
        if g["use"] != use_want:
            f.append(
                _f(
                    "gen.use_matches_scope",
                    f"{rid}: use {g['use']!r} ≠ scope {p.scope!r} 의 {use_want!r}",
                )
            )
        models.add(str((g.get("generator") or {}).get("name")))
        if PL.is_held(src, inp.held):
            f.append(_f("gen.no_held_out", f"{rid}: 닻이 보존 목록 문장입니다"))
        if R.sha256_norm_key(r["statement"]) in inp.keys:
            f.append(
                _f("gen.no_held_out", f"{rid}: 진술의 norm-1 열쇠가 차단목록 파생 층에 있습니다")
            )
        why = site_problem(r)
        if why:
            f.append(_f("egf.single_site", f"{rid}: {why}"))
        ln = by_unit.get(key)
        fin = finals(ln, calls) if ln is not None else None
        why = judged_problem(r, fin)
        if why:
            f.append(_f("egf.judged_false", f"{rid}: {why}"))
        why = codes_clear_problem(r, fin)
        if why:
            f.append(_f("eg.codes_clear", f"{rid}: {why}"))
        if ln is None:
            f.append(_f("eg.ledger_matches", f"{rid}: 단위 장부에 닻 {key} 줄이 없음"))
        elif fin is not None:
            why = rederive(r, fin, bool(p.true_vet))
            if why:
                f.append(_f("eg.rederive", f"{rid}: {why}"))
        why = vetted_problem(r, fin, bool(p.true_vet))
        if why:
            f.append(_f("eg.vetted", f"{rid}: {why}"))
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    if rows and uj and uj["model"]["name"] not in models:
        f.append(_f("gen.single_model", "산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
    if lines:
        gen_ids = sorted(x for ln in lines if ln["status"] == "generated" for x in ln["piece_ids"])
        if gen_ids != sorted(str(r.get("id")) for r in rows):
            f.append(
                _f(
                    "eg.ledger_matches",
                    "산출 레코드 id 가 단위 장부 generated 줄의 piece_ids 와 다릅니다",
                )
            )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    if ms.get("examgen.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure examgen.held_out_overlap_total = {ms.get('examgen.held_out_overlap_total')!r}(0 이어야 함)",
            )
        )
    for x in F.ledger_closure_problems(ms.get("examgen.ledger")):
        f.append(_f("eg.ledger_matches", f"examgen.ledger: {x}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("examgen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def post_units(
    d: Path, out: Path, p: ExamgenParams, siblings: Mapping[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = GK.read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    hf, fatal = GK.units_header_problems(
        TOOL, UNITS_HEAD, d, uj, lines, p, count_lines=lines, count_what="닻 줄"
    )
    f += hf
    if fatal:
        return f
    keys = {c["call_key"] for c in calls}
    for ln in lines:
        if not set(ln) >= UNIT_KEYS or ln["status"] not in STATUSES or ln["kind"] != "unit":
            f.append(_f("units.fields", f"{ln.get('id')}: 키·status·kind 가 어긋남"))
            continue
        cks = [k for a in ln["attempts"] for k in a.get("call_keys", [])]
        cks += list((ln.get("c2") or {}).get("call_keys", []))
        bad = GK.call_keys_resolve_problem(ln["id"], cks, keys)
        if bad is not None:
            f.append(bad)
    f += GK.calls_problems(calls, uj)
    inp = Inputs(out, p)
    want = [(u.id, u.skip_reason) for u in inp.plan.units]
    got = [(ln["unit_id"], ln["reasons"][0] if ln["status"] == "skipped" else None) for ln in lines]
    if got != want:
        f.append(
            _f(
                "units.covers_input",
                f"입력에서 다시 고른 닻 {len(want)} 개(건너뜀 사유 포함)와 장부 줄 {len(got)} 개가 다릅니다(닻마다 줄 하나)",
            )
        )
    f += _checks_ran(lines)
    f += GK.secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for x in F.ledger_closure_problems(ms.get("examgen.ledger")):
        f.append(_f("eg.ledger_matches", f"examgen.ledger: {x}"))
    if (ms.get("examgen.ledger") or {}).get("in") != len(lines):
        f.append(
            _f("eg.ledger_matches", f"examgen.ledger.in 이 단위 줄 수({len(lines)})와 다릅니다")
        )
    if uj.get("replayed_from"):
        f += GK.replay_sent_zero(TOOL, d, uj)
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _checks_ran(lines: list[dict[str, Any]]) -> list[F.Finding]:
    """`eg.checks_ran`(v1 「실행 안 함」 사고): 선언 검사마다, 그 단계까지 간(내장 항목에 안 걸린) 시도가 하나라도 있으면 실행(pass|fail) 건수 > 0."""
    declared = [(c["name"], c.get("step")) for c in _pack().checks().get("checks") or []]
    ran: Counter[str] = Counter()
    reached: Counter[str] = Counter()
    for ln in lines:
        for a in ln["attempts"]:
            c1 = a.get("c1") or {}
            # 그 시도에서 어느 검사든 탈락했으면 도달로 세지 않음 — 앞 검사 탈락으로 뒤 검사가 skip 인 시도만 모인 run(전부 「만들지 않음」 등)이
            # 「실행 안 함」으로 잡혀 산출이 막히지 않게(data-engineer EG2 J). 모두 통과한 시도에서 한 번도 안 돈 검사는 그대로 잡음
            if not c1 or any(v == "fail" for v in c1.values()):
                continue
            for name, step in declared:
                if a.get("step") not in (None, step) or name not in c1:
                    continue
                reached[name] += 1
                if c1[name] in ("pass", "fail"):
                    ran[name] += 1
    return [
        _f(
            "eg.checks_ran",
            f"선언 검사 {name} 가 해당 시도 {reached[name]} 개에서 한 번도 돌지 않았습니다",
        )
        for name, _s in declared
        if reached[name] > 0 and ran[name] == 0
    ]


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(generate 의 false·units)."""
    d = Path(artifact_dir).resolve()
    m = M.read_manifest(d)
    if m is None:
        return [
            F.Finding(
                "artifact.files_listed", "artifact_check_failed", f"manifest 가 없습니다: {d}"
            )
        ]
    out = Path(out) if out is not None else d.parents[2]
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    p = ExamgenParams.model_validate(body["params"])
    if m["type"] == "exam_judge_calibration":
        from . import calib as CB  # noqa: PLC0415

        return CB.post_calibration(d, out, p)
    if m["type"] == "exam_false_jsonl":
        return post_out(d, out, p)
    return post_units(d, out, p)


__all__ = ["MEASURE_NAMES", "UNITS_HEAD", "postcheck", "precheck", "validate"]
