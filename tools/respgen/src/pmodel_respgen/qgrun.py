# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803, N818, C901, PLR0911, PLR0912, PLR0913, PLR0915 — 모듈 한 글자 별칭, 단계 흐름을 한 함수에서(절차를 한눈에)
"""판 5 명령 `qgen`(respgen.md §35.5~§35.10 · §35.14·§35.15·§35.19·§35.20) — 31B(지역 vLLM · 생각 켬)가 청크에서 닫힌책 문답 후보를 한 번 저장.

흐름(단계마다 호출 장부 줄 — 결정적 조립은 장부만 읽음):
  ① 계획 qg-plan-1: 청크마다 코드 후보(qakit 사본) + 31B 계획 JSON → 계획 코드 확인(형식 실패는 다시 1회)
  ② 꼴 배정 qg-assign-1 · 정답 고정 qg-key-1 · 근거 닫기 — 모델 없음(문서 풀 = 입력 청크 전부)
  ③ 생성 qg-gen-1: 자리마다 후보 overgen 개(다른 질문 틀) → 코드 검사 qg-check-1(생성·형식 실패만 다시 1회)
  ④ 보기 섞기 qg-shuffle-1(run 안 — 검사를 지난 후보만) → ⑤ 31B 재풀이 꼬리표 self_solve(거름에 쓰지 않음)
엔진 호출은 단계별 덩이(§35.21 〔D2-1136〕 덩이 균등 묶음 — 입력 청크를 청크 id 순으로 num_engines 묶음에 균등 분할 · 한 묶음이 SRW_CHUNK_V1 요청을 넘으면 그 수씩 더 자름 · 덩이 안은 배치)로 부분 산출 `<output>/_partial/<열쇠>/<산출 이름>/qgen/<단계>/chunk_*.jsonl.zst`(산출 이름 칸 — R-qg-serve: 열쇠가 같고 이름만 다른 두 run 이 부분 산출을 나눠 쓰지 않게) 에 원자적으로 쓰고 다시 돌리면
다 쓴 덩이를 건너뜀(v1 16.6 GPU-h 사고). 엔진은 단계 사이에 다시 띄우지 않음(장마다 하나 — 첫 단계에서 띄워 끝까지).
사후 검사 `qg.recheck` 는 같은 조립 함수를 산출의 호출 장부로 다시 돌려 사실·후보·머리를 바이트로 대조한다(코드 검사 다시 돌림).
"""

from __future__ import annotations

import contextlib
import shutil
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import TOOL, TOOL_VERSION
from . import _frame as F
from . import checks as CH
from . import consts as KC
from . import inputs as I
from . import qgcheck as QC
from . import qgforms as G
from . import qgkey as QK
from . import qgplan as P
from . import qgprompt as QP
from . import qgsource as QS
from . import runcost as RC
from . import selfrun as SRUN
from ._qagen import heldmap as HM
from ._qagen import qakit as K
from ._vendor import keyindex as KX
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE_QG as CACHE_IGNORE
from .params import COMMAND_FIELDS, OUTDATED, QgenParams, body_params

COMMAND = "qgen"
ROLE = "qgen"
TYPE = "qgen_candidates"
ROLE_REP = "qg_report"  # R-qg2(§35.14 — 타입 qgen_report)
MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
QGEN_MEASURES = (
    "respgen.qgen.counts",
    "respgen.qgen.shuffle",
    "respgen.qgen.self_solve",
    "respgen.qgen.report_only",
    "respgen.qgen.cost",
    "respgen.qgen.timing",
    *SRUN.COMMON_MEASURES,
)
POSTCHECKS = (
    "qgcand.fields",
    "qgcand.ledger_closed",
    "qgcand.shuffle_recount",
    "qgcand.spans_in_chunk",
    "qg.recheck",
    "qg.no_candidates",
    "respgen.ledger_closed",
    "respgen.no_absolute_paths",
)
FILES = ("qgen.json", "facts", "candidates", "calls")
SOLVE_TEMPERATURE = 1.0  # §35.10 「온도 1.0 · 씨앗 = seed + 번호」


def solve_seed(seed: int, j: int) -> int:
    """재풀이 표집 씨앗(§35.10 「seed + 번호」) — 파라미터 seed 와 시도 번호 j 만 씀(엔진 번호·덩이 번호·엔진 수와 무관 — §35.21)."""
    return seed + j


OPT_FORMS = tuple(f for f, s in G.QG_FORMS_V1.items() if s["options"] == 4)
TRUTH_FORMS = ("tf_fix", "ox_k", "ox_a")
CHUNK_PER_GROUP = KC.SRW_CHUNK_V1


# ═════════════════════════════ 입력 ═════════════════════════════


@dataclass
class QgLoaded:
    p: QgenParams
    chunks: list[F.Input]
    generator: F.Input
    registry: F.Input
    evidence: list[F.Input] = field(default_factory=list)
    seeds: list[F.Input] = field(default_factory=list)
    ckpt: dict[str, Any] = field(default_factory=dict)
    units: list[dict[str, Any]] = field(default_factory=list)


def load(p: QgenParams, out: Path) -> tuple[QgLoaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    found: list[F.Finding] = []
    s = p.limit is not None

    def one(role: str, ref: Any, want: str) -> F.Input | None:
        try:
            return F.load_input(out, role, ref.model_dump(), expect_type=want, consumer_is_sample=s)
        except F.Fail as e:
            found.extend(e.findings)
            return None

    chunks = [one(f"chunks[{i}]", r, "source_chunks") for i, r in enumerate(p.chunks)]
    gen = one("generator", p.generator, "checkpoint_hf")
    reg = one("registry", p.registry, "id_registry")
    ev = [one(f"evidence[{i}]", r, I.EVIDENCE_TYPE) for i, r in enumerate(p.evidence or [])]
    seeds = [one(f"seeds[{i}]", r, "sft_jsonl") for i, r in enumerate(p.seeds or [])]
    if found or gen is None or reg is None:
        return None, found
    L = QgLoaded(
        p, [c for c in chunks if c], gen, reg, [e for e in ev if e], [x for x in seeds if x]
    )
    try:
        L.ckpt = F.read_json(gen.dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        found.append(
            F.Finding(
                "inputs.types",
                "input_invalid",
                f"generator 의 checkpoint.json 을 읽지 못합니다: {e}",
            )
        )
    L.units = list(F.iter_shards(reg.dir / "units"))
    return (None if found else L), found


def chunk_rows(L: QgLoaded) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for inp in L.chunks:
        rows.extend(F.iter_shards(inp.dir / "documents"))
    return rows


def evidence_docs(L: QgLoaded, want: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for inp in L.evidence:
        for r in F.iter_shards(inp.dir / "documents"):
            if r.get("id") in want and r["id"] not in out:
                out[str(r["id"])] = str(r.get("text") or "")
    return out


# ═════════════════════════════ 시작 전 검사 ═════════════════════════════


def validate(raw: dict[str, Any]) -> tuple[QgenParams | None, list[F.Finding]]:
    """params.outdated · params.command_fit · params.schema(selfchecks.validate 와 같은 규칙)."""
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
                           f"qgen 은 다른 명령 전용 파라미터 {others} 를 받지 않습니다(레시피 단계의 params_from_config 에서 뺍니다)"))  # fmt: skip
        raw = {k: v for k, v in raw.items() if k not in others}
    try:
        return QgenParams.model_validate(raw), f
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


def params_findings(p: QgenParams) -> list[F.Finding]:
    """params.values_present · params.profile(용도·꼴·몫·보고만 목록) · 문맥 짝(params.schema)."""
    f: list[F.Finding] = []
    if not p.generator_name:
        f.append(F.Finding("params.values_present", "param_value_missing",
                           "generator_name(생성기 등록부 이름 — config qa.gen.generator)이 비어 있습니다"))  # fmt: skip
    pr = p.profile
    if pr.mode != p.mode:
        f.append(F.Finding("params.profile", "param_invalid",
                           f"mode = {p.mode!r} 인데 profile.mode = {pr.mode!r} — 용도 프로필(config qa.gen.<용도>)과 mode 가 같은 용도여야 합니다"))  # fmt: skip
    forms = (
        [x for xs in pr.forms.values() for x in xs]
        if isinstance(pr.forms, Mapping)
        else list(pr.forms)
    )
    bad = sorted(
        {x for x in forms if x not in G.QG_FORMS_V1 or p.mode not in G.QG_FORMS_V1[x]["modes"]}
    )
    if bad:
        f.append(F.Finding("params.profile", "param_invalid",
                           f"profile.forms 의 {bad} 는 QG_FORMS_V1 에서 용도 {p.mode} 가 쓸 수 없는 꼴입니다(§35.7 표 — 용도별 허용 꼴)"))  # fmt: skip
    if p.mode == "cpt" and not isinstance(pr.forms, Mapping):
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                "cpt 프로필의 forms 는 원천 갈래 → 꼴 목록 표여야 합니다(§35.18)",
            )
        )
    if p.mode != "cpt" and isinstance(pr.forms, Mapping):
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                f"{p.mode} 프로필의 forms 는 꼴 목록이어야 합니다(§35.18)",
            )
        )
    if p.mode == "cpt" and pr.forms_per_fact is None:
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                "cpt 프로필에 forms_per_fact 가 없습니다(config qa.gen.cpt.forms_per_fact)",
            )
        )
    if pr.form_shares is not None:
        ks = set(pr.form_shares) - {"mcq4", "ox", "short"}
        if ks or abs(sum(pr.form_shares.values()) - 1.0) > 1e-6:
            f.append(F.Finding("params.profile", "param_invalid",
                               f"profile.form_shares {dict(pr.form_shares)} — 묶음 이름은 mcq4·ox·short 이고 합이 1 이어야 합니다(Q2-276)"))  # fmt: skip
    ro = sorted(set(p.checks_report_only) - set(G.REPORT_ONLY_ALLOWED))
    if ro:
        f.append(F.Finding("params.profile", "param_invalid",
                           f"checks_report_only 의 {ro} 는 「보고만」으로 둘 수 없는 검사입니다 — 구조·운영된 규칙은 처음부터 탈락(§35.10 거름 권한 표). "
                           f"받는 이름: {', '.join(G.REPORT_ONLY_ALLOWED)}"))  # fmt: skip
    if p.source_specific_report_only is not None and not p.v3:
        f.append(F.Finding("params.profile", "param_invalid",
                           "source_specific_report_only 는 판 3(gen_rule qg-gen-3) run 에서만 받습니다 — 그 밖의 판에는 출처 특정 검사 qg.source_specific 가 없습니다(§35.32 ⑤)"))  # fmt: skip
    if p.seeds and p.mode != "sft":
        f.append(
            F.Finding(
                "params.profile",
                "param_invalid",
                "예시 씨앗(seeds)은 SFT 용도에서만 받습니다(§35.8 ④)",
            )
        )
    if p.max_new > p.think_max_new:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"max_new {p.max_new}(보이는 답 글 상한)이 think_max_new {p.think_max_new}(생각 + 답 글 상한)보다 큽니다"))  # fmt: skip
    n = p.engine_max_model_len
    if n is not None and n < p.think_max_new + 1:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"engine_max_model_len {n} 이 think_max_new {p.think_max_new} + 프롬프트 1 보다 작습니다 — 이 문맥으로는 요청을 담지 못합니다"))  # fmt: skip
    return f + serve_findings(p)


def serve_findings(p: QgenParams) -> list[F.Finding]:
    """서빙 손잡이 짝(§35.33 ② — params.schema): fixed ⇔ group_requests · chunked prefill 예산 ≥ batch."""
    f: list[F.Finding] = []
    if p.fixed_groups and p.group_requests is None:
        f.append(F.Finding("params.schema", "param_invalid",
                           "group_rule fixed 에는 덩이 크기 group_requests(요청 수)가 필요합니다(§35.33 ② — 설정 qa.gen.serve.group_requests)"))  # fmt: skip
    if p.group_requests is not None and not p.fixed_groups:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"group_requests {p.group_requests} 는 group_rule fixed 에서만 받습니다(지금 group_rule {p.group_rule!r} — even 은 덩이를 엔진 수로 나눔)"))  # fmt: skip
    m = p.engine_max_batched_tokens
    if m is not None and m < p.batch:
        f.append(F.Finding("params.schema", "param_invalid",
                           f"engine_max_batched_tokens {m} 이 batch {p.batch} 보다 작습니다 — 걸음마다 자리 하나에 토큰 하나도 못 줍니다"))  # fmt: skip
    return f


def input_findings(L: QgLoaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    p = L.p
    for inp in L.chunks:
        cm = F.read_json(inp.dir / "chunks.json") if (inp.dir / "chunks.json").is_file() else {}
        if not cm.get("rule_digest"):
            f.append(F.Finding("inputs.chunks_lineage", "input_invalid",
                               f"조각 산출물 {inp.name} 의 chunks.json 이 없거나 rule_digest 가 없습니다"))  # fmt: skip
    ids: Counter[str] = Counter(str(r["id"]) for r in chunk_rows(L))
    dup = sorted(k for k, n in ids.items() if n > 1)
    if dup:
        f.append(F.Finding("inputs.chunks_unique", "input_invalid",
                           f"같은 청크 id 가 입력 둘 이상에 있습니다({len(dup)}건 — 예 {dup[:3]}) — 같은 청크를 두 번 계획하지 않게 입력을 나눕니다"))  # fmt: skip
    cids = [x.content_id for x in (*L.chunks, L.generator, L.registry, *L.evidence, *L.seeds)]
    for why in F.revoked_problems(Path(out), cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for inp in L.chunks:
        why = F.rights_action_problem(inp, "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    # 생성기 — 받은 체크포인트 = 등록부 항목(지금 model.matches_entry 와 같은 검사 · 실패 rewriter_not_pair)
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    e = p.generator_entry
    if not (bool(repo) and e.repo == repo and e.revision == rev):
        f.append(F.Finding("inputs.generator_entry", "rewriter_not_pair",
                           f"생성기 {p.generator_name}(받은 체크포인트 repo {repo}, revision {rev})가 등록부 항목(repo {e.repo}, revision {e.revision})과 다릅니다 — "
                           "단계의 generator 입력을 그 모델의 반입 산출로 바꾸거나 generator_entry 를 같은 모델로 고칩니다"))  # fmt: skip
    f += CH.decl_findings(
        L.ckpt, e, [p.generator_name] if p.generator_name else [], p.prohibited_models, what="생성"
    )
    th = (L.ckpt.get("declaration") or {}).get("thinking") or {}
    if th.get("off_method") != "template_kwarg" or not th.get("off_value"):
        f.append(F.Finding("model.instruct_declared", "model_declaration_missing",
                           f"체크포인트 선언 thinking = {dict(th)!r} — 생각 켬 생성(§35.8 ②)은 틀 인자로 켜는 선언(off_method = template_kwarg · off_value)이 필요합니다"))  # fmt: skip
    for inp in L.seeds:
        bad = sum(
            1
            for r in F.iter_shards(inp.dir / "records")
            if (r.get("meta") or {}).get("split") != "train"
        )
        if bad:
            f.append(F.Finding("inputs.seeds_train_only", "input_invalid",
                               f"씨앗 {inp.name} 에 meta.split ≠ train 기록 {bad}건 — 학습 쪽 기록만 예시 씨앗이 됩니다(§35.8 ④ ②)"))  # fmt: skip
    if L.seeds:
        f.append(F.Finding("inputs.leak_list_parts", "input_invalid",
                           "예시 씨앗(seeds)은 평가 지문 목록(leak_list — eval_leak_fingerprints)으로 거른 뒤에만 씁니다(§35.8 ④ ①) — "
                           "이 판에는 지문 목록 입력이 없어(타입이 아직 없음 — eval leakprint 회차) 씨앗을 받지 않습니다. 레시피에서 seeds 를 뺍니다"))  # fmt: skip
    f += env_findings(L, out)
    return f


def env_findings(L: QgLoaded, out: Path) -> list[F.Finding]:
    """env.gpu · env.engine_pins · env.engine_offline(실엔진만 — checks.env_findings 와 같은 규칙) · env.disk_free(입력 청크 바이트 × 3)."""
    f: list[F.Finding] = []
    p = L.p
    if p.engine == "vllm":
        gpus = (CH.GPU_INFO or CH.gpu_info)()
        params = L.ckpt.get("params")
        need_mb = (
            int(params) * 2 / (1 << 20) * KC.GPU_MEM_MARGIN_V1 if isinstance(params, int) else None
        )
        if (
            need_mb is not None
        ):  # 텐서 병렬이면 장마다 모델의 1/tp(§35.33 ② — tp 1 이면 지금 식 그대로)
            need_mb = need_mb / p.tp
        if not gpus:
            f.append(F.Finding("env.gpu", "gpu_unavailable", "보이는 GPU 가 없습니다(nvidia-smi)"))
        elif need_mb is not None and max(g["total_mb"] for g in gpus) < need_mb:
            f.append(F.Finding("env.gpu", "gpu_unavailable",
                               f"장당 메모리 {max(g['total_mb'] for g in gpus)} MB < 모델 bf16 크기 × {KC.GPU_MEM_MARGIN_V1} = {int(need_mb)} MB"))  # fmt: skip
        if gpus and p.engine_tp is not None and p.engine_tp * p.num_engines > len(gpus):
            f.append(F.Finding("env.gpu", "gpu_unavailable",
                               f"engine_tp {p.engine_tp} × num_engines {p.num_engines} = {p.engine_tp * p.num_engines} 장이 필요한데 보이는 장은 {len(gpus)} 입니다"
                               "(§35.33 ② — 장 배정은 CUDA_VISIBLE_DEVICES)"))  # fmt: skip
        lock = I.lock_versions()
        if lock is None:
            f.append(
                F.Finding(
                    "env.engine_pins",
                    "engine_version_mismatch",
                    f"이미지 잠금 파일 {I.LOCK} 이 없습니다",
                )
            )
        else:
            inst = I.installed_versions()
            for k in ("vllm", "torch", "transformers"):
                if I.base_version(inst[k]) != lock.get(k):
                    f.append(F.Finding("env.engine_pins", "engine_version_mismatch",
                                       f"설치된 {k} 판 {inst[k]} 가 이미지 잠금 파일의 {lock.get(k)} 과 다릅니다"))  # fmt: skip
        from .engines import vllm as EV  # noqa: PLC0415

        if EV.network_mode() is None:
            f.append(F.Finding("env.engine_offline", "engine_network_open",
                               "루프백만 있는 네트워크 이름공간을 만들 수 없습니다(지금 이름공간에 망 장치가 있고 `unshare -rn` 이 안 됨)"))  # fmt: skip
    size = sum(sh.stat().st_size for inp in L.chunks for sh in F.shard_paths(inp.dir / "documents"))
    try:
        free = shutil.disk_usage(out).free
    except OSError:
        free = 0
    if free < size * CH.DISK_FACTOR:
        f.append(
            F.Finding(
                "env.disk_free",
                "disk_full",
                f"출력 루트 여유 {free:,} B < 필요 추정 {size * CH.DISK_FACTOR:,} B",
            )
        )
    return f


def precheck(raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw)
    if p is None:
        return f
    f += params_findings(p)
    L, lf = load(p, Path(out))
    f += lf
    if L is not None:
        f += input_findings(L, Path(out))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ═════════════════════════════ 조립(결정적 — 호출 장부만 읽음) ═════════════════════════════


@dataclass(frozen=True)
class Req:
    id: str
    kind: str  # plan | gen | solve
    unit: str  # 청크 id | 후보 id
    attempt: int
    prompt: str
    temperature: float
    seed: int
    chunk: str = ""  # 덩이 열쇠(§35.21 — 요청이 속한 청크 id · 계획은 unit 과 같음)
    think: bool = True  # 판 2 qg-think-2(§35.27 ③) — 잘림 재시도만 False(생각 끔 렌더). 판 1 요청은 늘 True(장부 줄에 칸 없음)


class LedgerMissing(Exception):
    """사후 검사 — 조립이 부른 호출이 장부에 없음(장부가 산출과 맞지 않음)."""


@dataclass
class Cand:
    """후보 하나의 조립 상태(기록은 record() 가 짓는다)."""

    slot: QK.Slot
    i: int
    call: dict[str, Any] | None
    attempt: int
    gen: QC.Gen | None
    checks: dict[str, str]
    status: str
    reason: str | None
    hits: list[str]
    truth: bool | None = None
    letter: str | None = None
    pair: str | None = None
    self_solve: dict[str, Any] | None = None
    notes: dict[str, bool] = field(
        default_factory=dict
    )  # 판 2 깔때기 셈 재료(qgcheck.run_checks notes)
    first_checks: dict[str, str] | None = (
        None  # 판 2 — 재시도가 있었으면 첫 시도 검사 결과(깔때기 retry 셈)
    )
    #: 판 3(§35.32 · 설계 리뷰 063622Z ①②) — 출처 특정 검사 기록 {material, result, path, skip} · 탈락 권한 있는 실패 검사 전부(검사 id 순)
    source: dict[str, Any] | None = None
    drop_checks: list[str] | None = None

    @property
    def id(self) -> str:
        return self.slot.cand_id(self.i)


def attrib_of(sl: QK.Slot) -> str:
    """판 2 생성 프롬프트의 출처 표지 칸(§35.27 ①) — holding·claim 사실만(그 밖은 빈 글 → 「(없음)」)."""
    kind = sl.fact.kind
    if kind == "holding":
        src = (sl.chunk.row.get("metadata") or {}).get("src")
        court = src.get("법원명") if isinstance(src, Mapping) else None
        name = str(court).strip() if isinstance(court, str) and court.strip() else "법원"
        return f"판례 법리 — 「{name}」 과 「판례·판결·판시」 가운데 하나를 글에 밝힘"
    if kind == "claim":
        return "저자의 주장·해석 — 「…에 관한 연구는」 「…라는 견해에 따르면」 「…논문은 …라고 본다」 같은 출처 표지를 글에 밝힘(확정 법리처럼 쓰지 않음)"
    return ""


class Builder:
    """qgen 조립 — 단계 함수(요청 목록을 내고, 장부 줄을 받아 상태를 만듦). 실행과 사후 검사가 같은 함수를 부름."""

    def __init__(self, p: QgenParams, rows: Sequence[dict[str, Any]], units: Sequence[Mapping[str, Any]],
                 evidence: Mapping[str, str], gen_identity: Mapping[str, Any], *, input_sample: bool = False) -> None:  # fmt: skip
        self.p = p
        allc = sorted((P.make_chunk(r, p.strata) for r in rows), key=lambda c: c.id)
        self.all_chunks = allc
        self.units_in = len(allc)
        if p.limit is not None and not input_sample:
            order = sorted(allc, key=lambda c: (G.sha(f"qg:{p.seed}:{c.id}"), c.id))[: p.limit]
            keep = {c.id for c in order}
            self.chunks = [c for c in allc if c.id in keep]
        else:
            self.chunks = list(allc)
        self.held = HM.view_from_units(list(units), allc)
        self.cands_of: dict[str, list[P.CodeCand]] = {}
        with (
            K.candidate_memo()
        ):  # 문서 풀과 계획 후보가 같은 조각의 후보 뽑기를 한 번만(qakit 사본의 기억 장치)
            self.pool = K.build_doc_pool((c.doc_id, c.text, c.stratum or "") for c in allc)
            for c in self.chunks:
                self.cands_of[c.id] = P.code_cands(c)
        self.evidence = dict(evidence)
        self.gen_identity = dict(gen_identity)
        self.chunk_status: dict[str, str] = {}
        self.facts: dict[str, list[P.Fact]] = {}
        self.slots: list[QK.Slot] = []
        self.slot_skips: Counter[str] = Counter()
        self.cands: list[Cand] = []
        self.v2 = bool(getattr(p, "v2", False))
        #: 판 3 출처 특정(§35.32) — gen_rule qg-gen-3 run 만. 판 3 은 판 2 의 모든 규칙을 가짐(self.v2 도 참)
        self.v3 = bool(getattr(p, "v3", False))
        self.materials: dict[str, QS.Material] = {}
        #: 판 2 — 청크마다 {source, status, plan_think, empty_reason}(qgen.json chunk_status · qverify coverage 판 2 재료)
        self.chunk_info: dict[str, dict[str, Any]] = {}

    # ── ① 계획 ──
    def plan_reqs(self, calls: Mapping[str, Mapping[str, Any]] | None = None) -> list[Req]:
        out: list[Req] = []
        for ch in self.chunks:
            verdict, _keys = self.held.verdict(ch)
            if verdict is not None:
                self.chunk_status[ch.id] = f"held_{verdict}"
                continue
            if ch.addenda:
                self.chunk_status[ch.id] = "addenda"
                continue
            cands = self.cands_of[ch.id]
            prompt = QP.plan_prompt(
                chunk=ch.text,
                cands=P.cands_block(ch, cands),
                max_facts=self.p.profile.max_facts_per_chunk,
                v2=self.v2,
                **({"v3": True} if self.v3 else {}),
            )
            if calls is None:
                out.append(
                    Req(f"plan:{ch.id}#1", "plan", ch.id, 1, prompt, 0.0, self.p.seed, ch.id)
                )
            else:
                row = calls.get(f"plan:{ch.id}#1")
                if row is not None and not row.get("skipped") and self._plan_parsed(row) is None:
                    out.append(
                        Req(
                            f"plan:{ch.id}#2",
                            "plan",
                            ch.id,
                            2,
                            prompt + "\n" + QP.sections(self.v2, self.v3)["retry"],
                            0.0,
                            self.p.seed,
                            ch.id,
                            # 판 2 qg-think-2: 첫 호출이 출력 상한에서 잘렸으면(형식 실패와 겹쳐도 잘림 우선) 재시도는 생각 끔
                            think=not (self.v2 and bool(row.get("truncated"))),
                        )
                    )
        return out

    @staticmethod
    def _plan_parsed(row: Mapping[str, Any]) -> Any:
        if row.get("truncated"):
            return None
        v = P.parse_json(str(row.get("text") or ""))
        return v if isinstance(v, Mapping) and isinstance(v.get("facts"), list) else None

    def make_facts(self, calls: Mapping[str, Mapping[str, Any]]) -> None:
        mx = self.p.profile.max_facts_per_chunk
        for ch in self.chunks:
            if ch.id in self.chunk_status:
                continue
            r1 = need(calls, f"plan:{ch.id}#1")
            if r1.get("skipped"):
                self.chunk_status[ch.id] = "prompt_too_long"
                continue
            parsed = self._plan_parsed(r1)
            think = "on"
            if parsed is None:
                r2 = need(calls, f"plan:{ch.id}#2")
                parsed = None if r2.get("skipped") else self._plan_parsed(r2)
                think = "off_retry" if self.v2 and r1.get("truncated") else "on"
            if self.v2:
                self.chunk_info[ch.id] = {"plan_think": think}
            if parsed is None:
                self.chunk_status[ch.id] = "plan_failed"
                continue
            fs = P.check_plan(ch, self.cands_of[ch.id], parsed, mx, v2=self.v2)
            self.facts[ch.id] = fs
            self.chunk_status[ch.id] = (
                "planned" if any(f.status == "kept" for f in fs) else "empty_plan"
            )
            if self.v2 and not fs:
                self.chunk_info[ch.id]["empty_reason"] = P.empty_reason_of(parsed) or "unspecified"

    # ── ② 배정·정답 고정 ──
    def make_slots(self) -> None:
        p = self.p
        pr = p.profile
        share = G.ShareState(pr.form_shares, pr.scenario_mcq_max_share)
        seen: set[str] = set()
        for ch in self.chunks:
            kept = [f for f in self.facts.get(ch.id, []) if f.status == "kept"]
            if not kept:
                continue
            allowed = G.forms_for(pr, p.mode, ch.stratum)
            ffs: list[G.FactForms] = []
            keys: list[dict[str, Any]] = []
            evs: list[list[dict[str, Any]]] = []
            for fact in kept:
                assert fact.sentence is not None
                attached, unclosed = QK.close_refs(
                    ch, ch.text[fact.sentence[0] : fact.sentence[1]], self.evidence
                )
                if unclosed:
                    fact.tags.append("ref_unclosed")
                if unclosed and p.mode != "cpt":
                    self.slot_skips["ref_unclosed"] += 1
                    ffs.append(G.FactForms(ch.id, fact.id, ()))
                    keys.append({})
                    evs.append(attached)
                    continue
                if (
                    ch.stratum is None
                ):  # 원천 갈래를 모름 — 허용 꼴 없음(forms_unavailable 과 따로 셈)
                    self.slot_skips["no_stratum"] += 1
                    fact.tags.append("no_stratum")
                kk: dict[str, Any] = {}
                for form in allowed:
                    spec = G.QG_FORMS_V1[form]
                    if spec["key"] == "code":
                        k = QK.code_key(form, ch, fact, self.pool)
                        if k is None:
                            continue
                    else:
                        if spec.get("a_point") and not fact.a_point:
                            continue
                        k = (None, None, [])
                    kk[form] = k
                ffs.append(G.FactForms(ch.id, fact.id, tuple(kk)))
                keys.append(kk)
                evs.append(attached)
            if p.mode == "cpt":
                picks = G.assign_cpt(ffs, seed=p.seed, per_fact=int(pr.forms_per_fact or 2))
            else:
                picks = [[x] if (x := share.pick(ff, seed=p.seed)) else [] for ff in ffs]
            for fact, ff, kk, ev, forms in zip(kept, ffs, keys, evs, picks, strict=True):
                if not ff.feasible and not {"ref_unclosed", "no_stratum"} & set(fact.tags):
                    self.slot_skips["forms_unavailable"] += 1
                for form in forms:
                    span, alt, ds = kk[form]
                    if span is not None:
                        sk = f"{span[0]}-{span[1]}"
                    else:
                        assert fact.scope_span is not None
                        sk = f"s{fact.scope_span[0]}-{fact.scope_span[1]}"
                    assert fact.sentence is not None
                    sl = QK.Slot(
                        p.mode,
                        form,
                        ch,
                        fact,
                        sk,
                        span,
                        fact.sentence,
                        alt,
                        list(ds),
                        ev,
                        list(fact.tags),
                    )
                    if sl.id in seen:
                        self.slot_skips["duplicate_slot"] += 1
                        continue
                    seen.add(sl.id)
                    self.slots.append(sl)
        self.slots.sort(key=lambda s: s.id)

    # ── ③ 생성 ──
    def _gen_prompt(self, sl: QK.Slot, i: int, retry: bool) -> str:
        ch, fact, spec, form = sl.chunk, sl.fact, sl.spec, sl.form
        statement = spec["shape"] == "statement"
        code = spec["key"] == "code"
        t = G.template_of(self.p.seed, sl.id, form, i)
        ev = ""
        if sl.evidence:
            ev = (
                "[참조 조문 — 같은 문서]\n"
                + "\n\n".join(a["text"] for a in sl.evidence)
                + "\n[/참조 조문]\n"
            )
        return QP.gen_prompt(
            shape=str(spec["shape"]), form=form, title=ch.title or "", article=K.article_key(ch.text, sl.sentence[0]) or "",
            scope=fact.scope, modality=fact.modality, k_point=fact.k_point, a_point=fact.a_point,
            answer=sl.answer_text() if code and not statement else "", anchor=sl.answer_text() if statement else "",
            keyword=fact.cand.span(ch.text) if form == "reverse_q" and fact.cand else "",
            template=G.QG_TEMPLATES_V1[form][t], evidence=ev, chunk=ch.text, retry=retry,
            **({"v2": True, "attrib": attrib_of(sl)} if self.v2 and not self.v3 else {}),
            **({"v2": True, "v3": True, "source_mark": QS.mark_text(self.material(sl))} if self.v3 else {}),
        )  # fmt: skip

    def material(self, sl: QK.Slot) -> QS.Material:
        """판 3 — 자리의 출처 표지 재료(src-mark-1 · 지시문과 검사가 같은 재료)."""
        m = self.materials.get(sl.id)
        if m is None:
            m = self.materials[sl.id] = QS.material_of(sl)
        return m

    def gen_reqs(self, calls: Mapping[str, Mapping[str, Any]] | None = None) -> list[Req]:
        out: list[Req] = []
        for sl in self.slots:
            for i in range(self.p.profile.overgen):
                cid = sl.cand_id(i)
                if calls is None:
                    out.append(
                        Req(
                            f"gen:{cid}#1",
                            "gen",
                            cid,
                            1,
                            self._gen_prompt(sl, i, False),
                            0.0,
                            self.p.seed,
                            sl.chunk.id,
                        )
                    )
                    continue
                row = calls.get(f"gen:{cid}#1")
                if row is None or row.get("skipped"):
                    continue
                res = self._check(sl, row)[1]
                if any(res.get(c) == "fail" for c in QC.RETRY_ON):
                    out.append(
                        Req(
                            f"gen:{cid}#2",
                            "gen",
                            cid,
                            2,
                            self._gen_prompt(sl, i, True),
                            0.0,
                            self.p.seed,
                            sl.chunk.id,
                            # 판 2 qg-think-2: 잘림(형식 실패·빈 응답과 겹쳐도 잘림 우선)이면 생각 끔 재시도 · 그 밖은 판 1 그대로 생각 켬
                            think=not (self.v2 and res.get("qg.truncated") == "fail"),
                        )
                    )
        return out

    def _check(
        self,
        sl: QK.Slot,
        row: Mapping[str, Any],
        notes: dict[str, bool] | None = None,
        source: dict[str, Any] | None = None,
    ) -> tuple[QC.Gen, dict[str, str]]:
        raw = str(row.get("text") or "")
        th = row.get("think")
        g = QC.Gen(raw, list(th) if isinstance(th, list) else None, bool(row.get("truncated")), row.get("visible_tokens"),
                   QC.parse_fields(str(sl.spec["shape"]), raw))  # fmt: skip
        held = self.held.verdict(sl.chunk)[0] is not None
        extra = "\n".join(a["text"] for a in sl.evidence)
        if not self.v2:
            return g, QC.run_checks(sl, g, max_new=self.p.max_new, held=held, src_extra=extra)
        # 판 2 생각 끔 재시도의 보이는 JSON 상한 = think_max_new(§35.27 ③ — 새 설정 값 없음)
        mx = self.p.think_max_new if row.get("think_mode") == "off_retry" else self.p.max_new
        if self.v3:  # 판 3 qg-check-3 — 판 2 전부 + qg.source_specific(§35.32 ④)
            src = source if source is not None else {}
            src.setdefault("material", self.material(sl))
            return g, QC.run_checks(
                sl,
                g,
                max_new=mx,
                held=held,
                src_extra=extra,
                v2=True,
                notes=notes,
                v3=True,
                source=src,
            )
        return g, QC.run_checks(sl, g, max_new=mx, held=held, src_extra=extra, v2=True, notes=notes)

    def make_candidates(self, calls: Mapping[str, Mapping[str, Any]]) -> None:
        ro = self.p.checks_report_only
        for sl in self.slots:
            for i in range(self.p.profile.overgen):
                cid = sl.cand_id(i)
                r1 = need(calls, f"gen:{cid}#1")
                if r1.get("skipped"):
                    self.cands.append(
                        Cand(
                            sl,
                            i,
                            r1,
                            1,
                            None,
                            dict.fromkeys(QC.check_ids(self.v2, self.v3), "skip"),
                            "dropped",
                            "prompt_too_long",
                            [],
                            **self._v3_skip(sl),
                        )
                    )
                    continue
                row, attempt = r1, 1
                notes: dict[str, bool] = {}
                source: dict[str, Any] = {}
                g, res = self._check(sl, r1, notes, source)
                first = None
                if any(res.get(c) == "fail" for c in QC.RETRY_ON):
                    first = res
                    r2 = need(calls, f"gen:{cid}#2")
                    if r2.get("skipped"):
                        self.cands.append(
                            Cand(
                                sl,
                                i,
                                r2,
                                2,
                                None,
                                dict.fromkeys(QC.check_ids(self.v2, self.v3), "skip"),
                                "dropped",
                                "prompt_too_long",
                                [],
                                **self._v3_skip(sl),
                            )
                        )
                        continue
                    row, attempt = r2, 2
                    notes = {}
                    source = {}
                    g, res = self._check(sl, r2, notes, source)
                ps = sl.fact.plan_span
                ssro = self.v3 and self.material(sl).row in (
                    self.p.source_specific_report_only or ()
                )
                d = QC.drops(res, mode=self.p.mode, report_only=ro, v2=self.v2, plan_span=ps,
                             **({"v3": True, "ss_report_only": ssro} if self.v3 else {}))  # fmt: skip
                st, reason = ("dropped", QC.REASON_OF[d[0]]) if d else ("candidate", None)
                self.cands.append(
                    Cand(
                        sl,
                        i,
                        row,
                        attempt,
                        g,
                        res,
                        st,
                        reason,
                        QC.report_hits(res, ro, v2=self.v2, plan_span=ps, ss_report_only=ssro),
                        notes=notes,
                        first_checks=first if self.v2 else None,
                        source=(source or {"material": self.material(sl)}) if self.v3 else None,
                        drop_checks=[QC.REASON_OF[x] for x in d] if self.v3 else None,
                    )  # fmt: skip
                )
        self.cands.sort(key=lambda c: c.id)

    def _v3_skip(self, sl: QK.Slot) -> dict[str, Any]:
        """판 3 — 생성 전 탈락(prompt_too_long) 후보의 출처 기록(검사 안 함 = result null)."""
        if not self.v3:
            return {}
        return {"source": {"material": self.material(sl)}, "drop_checks": ["prompt_too_long"]}

    # ── ④ 섞기 ──
    def shuffle(self) -> None:
        seed = self.p.seed
        live = [c for c in self.cands if c.status == "candidate"]
        letters = QK.balanced(
            [c.id for c in live if c.slot.form in OPT_FORMS],
            lambda i: QK.pos_key(seed, i),
            QK.LETTERS,
        )
        truths = QK.balanced(
            [c.id for c in live if c.slot.form in TRUTH_FORMS],
            lambda i: QK.truth_key(seed, i),
            (True, False),
        )
        pairs = QK.balanced(
            [c.id for c in live if c.slot.form == "ox_pair"],
            lambda i: QK.pos_key(seed, i),
            ("OX", "XO"),
        )
        for c in live:
            c.letter, c.truth, c.pair = letters.get(c.id), truths.get(c.id), pairs.get(c.id)

    # ── ⑤ 재풀이 꼬리표 ──
    def shown(self, c: Cand) -> tuple[str, str, str]:
        """(재풀이 문제 글, 답 꼴 안내 이름, 정답 열쇠 — 정규화 꼴)."""
        return shown_of(self.record(c))

    def solve_reqs(self) -> list[Req]:
        out: list[Req] = []
        for c in self.cands:
            if c.status != "candidate":
                continue
            q, hint, _gold = self.shown(c)
            prompt = QP.solve_prompt(chunk=c.slot.chunk.text, question=q, hint=hint, v2=self.v2,
                                     **({"v3": True} if self.v3 else {}))  # fmt: skip
            for j in range(1, self.p.self_solve_k + 1):
                out.append(
                    Req(
                        f"solve:{c.id}#{j}",
                        "solve",
                        c.id,
                        j,
                        prompt,
                        SOLVE_TEMPERATURE,
                        solve_seed(self.p.seed, j),
                        c.slot.chunk.id,
                    )
                )
        return out

    def attach_solve(self, calls: Mapping[str, Mapping[str, Any]]) -> None:
        for c in self.cands:
            if c.status != "candidate":
                continue
            _q, hint, gold = self.shown(c)
            answers: list[str | None] = []
            agree = quote_ok = 0
            hay = c.slot.chunk.text + "".join("\n" + a["text"] for a in c.slot.evidence)
            for j in range(1, self.p.self_solve_k + 1):
                row = need(calls, f"solve:{c.id}#{j}")
                v = None if row.get("skipped") else P.parse_json(str(row.get("text") or ""))
                ans = norm_answer(v.get("answer"), hint) if isinstance(v, Mapping) else None
                answers.append(ans)
                if ans is not None and agrees(ans, gold, hint):
                    agree += 1
                qt = v.get("quote") if isinstance(v, Mapping) else None
                if isinstance(qt, str) and len(P.fold(qt)) >= 4 and P.contains(hay, qt):
                    quote_ok += 1
            c.self_solve = {
                "k": self.p.self_solve_k,
                "answers": answers,
                "agree": agree,
                "quote_ok": quote_ok,
            }

    # ── 기록 ──
    def record(self, c: Cand) -> dict[str, Any]:
        sl, ch, fact = c.slot, c.slot.chunk, c.slot.fact
        spec, form = sl.spec, sl.form
        f = (c.gen.parsed if c.gen else None) or {}
        sent = {"text": sl.sentence_text(), "start": sl.sentence[0], "end": sl.sentence[1]}
        ans: dict[str, Any] = {}
        rec: dict[str, Any] = {
            "id": c.id, "mode": sl.mode, "slot_id": sl.id, "form": form, "key_kind": spec["key"], "fact_id": fact.id,
            "unit": {"chunk_id": ch.id, "chunk_sha256": ch.sha256, "source": ch.source, "source_doc_id": ch.source_doc_id,
                     "unit_key": K.article_key(ch.text, sl.sentence[0])},
        }  # fmt: skip
        question = str(f.get("question") or "")
        options: list[dict[str, str]] | None = None
        swap: dict[str, Any] | None = None
        if spec["key"] == "code" and sl.answer is not None:
            ans.update(text=sl.answer_text(), start=sl.answer[0], end=sl.answer[1])
        ans["sentence"] = sent
        if spec["shape"] == "statement":
            stmt = str(f.get("statement") or "")
            fix = bool(fact.cand and fact.cand.kind in ("subject", "definition"))
            false = (
                K.swap_in_statement(stmt, sl.answer_text(), sl.alt or "", fix_josa=fix)
                if sl.alt
                else None
            )
            if form == "ox_pair":
                question = G.QG_OX_PAIR_STEM_V1
                if c.pair and false is not None:
                    pair = (
                        [(stmt, "anchor"), (false, "swap")]
                        if c.pair == "OX"
                        else [(false, "swap"), (stmt, "anchor")]
                    )
                    options = [{"text": t, "from": fr} for t, fr in pair]
                    ans["letter"] = c.pair
                    swap = {
                        "from": sl.answer_text(),
                        "to": sl.alt,
                        "kind": fact.cand.kind if fact.cand else None,
                    }
                else:
                    options = [{"text": stmt, "from": "anchor"}]
            else:
                question = stmt
                if c.truth is not None:
                    ans["truth"] = c.truth
                    if not c.truth and false is not None:
                        question = false
                        swap = {
                            "from": sl.answer_text(),
                            "to": sl.alt,
                            "kind": fact.cand.kind if fact.cand else None,
                        }
                        if form == "tf_fix":
                            ans["correct_statement"] = sl.sentence_text()
        elif form == "ox_a":
            question = str(f.get("statement_true") or "")
            if c.truth is not None:
                ans["truth"] = c.truth
                question = question if c.truth else str(f.get("statement_false") or "")
            ans["text"] = question
        elif spec["options"] == 4:
            correct = sl.answer_text() if form == "mcq4_v" else str(f.get("correct") or "")
            wrong = (
                list(sl.distractors) if form == "mcq4_v" else [str(w) for w in f.get("wrong") or []]
            )
            if spec["key"] == "model":
                ans["text"] = correct
            if c.letter is not None and len(wrong) == 3:
                options = [{"text": t, "from": fr if form != "mcq4_v" or fr == "answer" else "pool"}
                           for t, fr in QK.shuffle_options(self.p.seed, c.id, correct, wrong, c.letter)]  # fmt: skip
                ans["letter"] = c.letter
            else:
                options = [{"text": correct, "from": "answer"}] + [
                    {"text": w, "from": "pool" if form == "mcq4_v" else "wrong"} for w in wrong
                ]
        rec["question"] = question
        if f.get("scene"):
            rec["scene"] = str(f["scene"])
        if options is not None:
            rec["options"] = options
        rec["answer"] = ans
        if swap is not None:
            rec["swap"] = swap
        rec["evidence_attached"] = [
            {"doc_id": a["doc_id"], "start": a["start"], "end": a["end"]} for a in sl.evidence
        ]
        rec["tags"] = sorted(set(sl.tags) | {f"report_only:{h}" for h in c.hits})
        rec["checks"] = dict(c.checks)
        rec["status"] = c.status
        if c.reason:
            rec["reason"] = c.reason
        if c.self_solve is not None:
            rec["self_solve"] = c.self_solve
        row = c.call or {}
        rec["gen"] = {
            "model": dict(self.gen_identity),
            "prompt": {
                "id": f"{QP.prompt_id(self.v2, self.v3)}:gen.{spec['shape']}",
                "sha256": row.get("prompt_sha256"),
            },
            "sampling": {"temperature": 0, "seed": self.p.seed},
            "attempt": c.attempt,
            "think_tokens": row.get("think_tokens"),
        }
        if self.v2:  # 판 2 qg-think-2 — 이 후보를 낸 호출의 생각 상태(on | off_retry)
            rec["gen"]["think"] = str(row.get("think_mode") or "on")
        if (
            self.v3 and c.source is not None
        ):  # 판 3(§35.32 · 설계 리뷰 063622Z ①②) — 출처 표지 기록 · 탈락 권한 있는 실패 전부
            s = c.source
            rec["source_mark"] = QS.record(
                s["material"], s.get("result"), s.get("path"), s.get("skip")
            )
            rec["reasons_all"] = list(c.drop_checks or [])
        return rec


def shown_of(rec: Mapping[str, Any]) -> tuple[str, str, str]:
    """후보 기록 → (재풀이 문제 글, 답 꼴 안내 이름, 정답 열쇠 — 정규화 꼴). qverify 맹검 대조가 같은 함수를 씀(R-qg2)."""
    form = rec["form"]
    lines = [x for x in (rec.get("scene"), rec.get("question")) if x]
    if form == "ox_pair":
        lines += [f"{n}. {o['text']}" for n, o in enumerate(rec.get("options") or [], 1)]
        return "\n".join(lines), "ox_pair", str(rec["answer"].get("letter") or "")
    if form in OPT_FORMS:
        lines += [
            f"{lt}. {o['text']}"
            for lt, o in zip(QK.LETTERS, rec.get("options") or [], strict=False)
        ]
        return "\n".join(lines), "letter", str(rec["answer"].get("letter") or "")
    if form in ("ox_k", "ox_a"):
        return "\n".join(lines), "ox", "O" if rec["answer"].get("truth") else "X"
    if form == "tf_fix":
        return "\n".join(lines), "truefalse", "참" if rec["answer"].get("truth") else "거짓"
    return (
        "\n".join(lines),
        "list" if form == "list_q" else "span",
        str(rec["answer"].get("text") or ""),
    )


def need(calls: Mapping[str, Mapping[str, Any]], cid: str) -> Mapping[str, Any]:
    row = calls.get(cid)
    if row is None:
        raise LedgerMissing(cid)
    return row


_OX = {"o": "O", "x": "X", "○": "O", "×": "X", "✕": "X"}


def norm_answer(v: Any, hint: str) -> str | None:
    if not isinstance(v, str) or not v.strip():
        return None
    t = P.fold(v)
    if hint == "letter":
        m = next((ch for ch in t.upper() if ch in "ABCD"), None)
        return m
    if hint == "ox":
        return next((_OX[ch.lower()] for ch in t if ch.lower() in _OX), None)
    if hint == "ox_pair":
        got = [_OX[ch.lower()] for ch in t if ch.lower() in _OX]
        return "".join(got[:2]) if len(got) >= 2 else None
    if hint == "truefalse":
        return "참" if t.startswith("참") else "거짓" if t.startswith("거짓") else None
    return t


def _items(s: str) -> set[str]:
    """목록 답 → 항목 집합(쉼표·「및」·가운뎃점으로 가름, norm-1)."""
    return {K.norm1(x) for x in s.replace("및", ",").replace("·", ",").split(",") if K.norm1(x)}


def agrees(ans: str, gold: str, hint: str) -> bool:
    if hint in ("letter", "ox", "ox_pair", "truefalse"):
        return ans == gold
    a, g = K.norm1(ans), K.norm1(gold)
    if hint == "list":
        return bool(_items(gold)) and _items(ans) == _items(gold)
    return len(a) >= 2 and len(g) >= 1 and (g in a or a in g)


# ═════════════════════════════ 엔진 ═════════════════════════════


class EnginePool:
    """엔진 자리(장마다 하나)를 단계 사이에 유지 — 31B 를 단계마다 다시 띄우지 않음. 끝나면 close_all."""

    def __init__(self, L: QgLoaded) -> None:
        self.L = L
        self.slots = self._slots()
        self.engines: dict[int, Any] = {}
        self.ready: list[float] = []
        self.info: dict[str, Any] | None = None
        self.lock = threading.Lock()
        self.started = 0  # 띄운 엔진 수(닫은 뒤에도 셈 — measure)

    def _slots(self) -> list[str | None]:
        return engine_slots(
            self.L.p, None if self.L.p.engine == "fake" else (CH.GPU_INFO or CH.gpu_info)()
        )

    def get(self, k: int) -> Any:
        e = self.engines.get(k)
        if e is None:
            e = self.engines[k] = make_engine(self.L, self.slots[k])
            RC.ATTEMPT.engine_up()  # 실행 기록 비용 줄(rg-runcost-1 — 실패해도 남김)
            with self.lock:
                self.started += 1
                self.ready.append(time.monotonic())
                if self.info is None:
                    self.info = dict(e.info())
        return e

    def preemptions(self) -> int | None:
        """띄운 엔진들의 선점 수 합(§35.33 ④) — 엔진 하나라도 내지 않으면(지표 꺼짐 · 가짜) None. 엔진을 띄우지 않았으면 None."""
        got = []
        for e in self.engines.values():
            try:
                got.append(e.preemptions())
            except Exception:  # noqa: BLE001 — 지표 읽기 실패는 결과를 바꾸지 않음(null)
                return None
        if not got or any(x is None for x in got):
            return None
        return int(sum(got))

    def prefix_resets(self) -> int:
        """덩이 시작 접두 캐시 비움 호출 수 합(engine_prefix_cache — 주지 않으면 0)."""
        return int(sum(int(getattr(e, "prefix_resets", 0) or 0) for e in self.engines.values()))

    def close_all(self) -> None:
        for e in self.engines.values():
            try:
                e.close()
            except Exception:  # noqa: BLE001, S112 — 닫기 실패는 결과를 바꾸지 않음
                continue
        self.engines.clear()
        RC.ATTEMPT.engines_down()


def engine_slots(p: QgenParams, gpus: Sequence[Mapping[str, Any]] | None) -> list[str | None]:
    """엔진 자리(CUDA_VISIBLE_DEVICES 한 칸 — None = 물려받음). 가짜(gpus None) = num_engines 자리.
    텐서 병렬 tp(§35.33 ② — 주지 않으면 1): 자리 = 보이는 장을 앞에서부터 tp 개씩 묶은 것 · 엔진 수 = max(1, min(num_engines, 보이는 장 ÷ tp)).
    tp 1 이면 지금 규칙 그대로(엔진 하나면 None — 부르는 쪽의 장을 물려받음)."""
    if gpus is None:
        return [None] * p.num_engines
    tp = p.tp
    n = max(1, min(p.num_engines, len(gpus) // tp))
    if n == 1 and (tp == 1 or len(gpus) == tp):
        return [None]
    return [",".join(str(g["index"]) for g in gpus[i * tp : (i + 1) * tp]) for i in range(n)]


def make_engine(L: QgLoaded, device: str | None) -> Any:
    p = L.p
    if p.engine == "fake":
        from .engines.fake import FakeEngine  # noqa: PLC0415

        return FakeEngine(
            batch=p.batch,
            seed=p.seed,
            max_new=p.think_max_new,
            max_model_len=p.engine_max_model_len,
            serve=p.serve_init(),
        )
    from .engines import vllm as EV  # noqa: PLC0415

    mode = EV.network_mode()
    if mode is None:  # pragma: no cover — 시작 전 검사 env.engine_offline 이 먼저 막음
        raise F.Fail(
            "engine_network_open",
            "루프백만 있는 네트워크 이름공간을 만들 수 없습니다",
            "env.engine_offline",
        )
    return EV.VllmEngine(
        model_dir=L.generator.dir / "model", tokenizer_dir=L.generator.dir / "tokenizer",
        declaration=L.ckpt.get("declaration") or {}, batch=p.batch, seed=p.seed, mode=mode,
        ids_mode={"max_new": p.think_max_new, "bos_prefix": SRUN.bos_prefix(L.ckpt)}, cuda_device=device,
        max_model_len=p.engine_max_model_len, think_on=True, serve=p.serve_init(),
    )  # fmt: skip


def slices(xs: Sequence[Any], p: QgenParams) -> list[Sequence[Any]]:
    """한 덩이 안 엔진 호출 조각(§35.33 ② 채움 방식): static(지금) = batch 개씩 · continuous = 전부 한 호출(엔진이 max_num_seqs 자리를 끝나는 대로 채움)."""
    if p.continuous:
        return [xs] if xs else []
    return [xs[a : a + p.batch] for a in range(0, len(xs), p.batch)]


def work(e: Any, p: QgenParams, reqs: Sequence[Req]) -> list[dict[str, Any]]:
    """한 덩이 — 렌더 → 문맥 상한 넘는 요청은 prompt_too_long(엔진에 보내지 않음 · 셈) → 탐욕·표집 따로 배치 → 보이는 글·생각 토큰 셈.
    engine_prefix_cache(§35.33 ③ ④): 덩이 시작마다 엔진 접두 캐시를 비움 — 결과가 덩이 내용에만 달리게(실패하면 run 실패)."""
    if p.engine_prefix_cache:
        e.reset_prefix_cache()
    if all(r.think for r in reqs):
        ids = e.render_ids([[{"role": "user", "content": r.prompt}] for r in reqs])
    else:  # 판 2 qg-think-2 — 생각 끔 재시도는 끄는 틀 인자로 렌더(선언 thinking.off_value = false)
        on = [r for r in reqs if r.think]
        off = [r for r in reqs if not r.think]
        got = dict(
            zip(
                [r.id for r in on],
                e.render_ids([[{"role": "user", "content": r.prompt}] for r in on]) if on else [],
                strict=True,
            )
        )
        got |= dict(
            zip(
                [r.id for r in off],
                e.render_ids([[{"role": "user", "content": r.prompt}] for r in off], think=False),
                strict=True,
            )
        )
        ids = [got[r.id] for r in reqs]
    limit = e.max_model_len() - p.think_max_new
    rows: dict[str, dict[str, Any]] = {}
    fit: list[tuple[Req, list[int]]] = []
    v2 = bool(getattr(p, "v2", False))
    for r, x in zip(reqs, ids, strict=True):
        rows[r.id] = {
            "id": r.id, "kind": r.kind, "unit": r.unit, "attempt": r.attempt, "prompt_sha256": QP.sha(r.prompt),
            "prompt_tokens": len(x), "sampling": {"temperature": r.temperature, "seed": r.seed, "max_tokens": p.think_max_new},
        }  # fmt: skip
        if v2:  # 판 2 — 호출 장부에 생각 상태 on | off_retry(§35.27 ③ · 칸 이름 think_mode — 장부의 think 칸은 생각 글 · 판 1 장부 줄은 칸 없음)
            rows[r.id]["think_mode"] = "on" if r.think else "off_retry"
        if len(x) > limit:
            rows[r.id]["skipped"] = "prompt_too_long"
        else:
            fit.append((r, x))
    greedy = [(r, x) for r, x in fit if r.temperature == 0]
    sampled = [(r, x) for r, x in fit if r.temperature > 0]
    for part in slices(greedy, p):
        for (r, _x), g in zip(part, e.generate_ids([(r.id, x) for r, x in part]), strict=True):
            rows[r.id].update(
                text=g.text,
                think=None if g.think is None else list(g.think),
                n_tokens=g.n_tokens,
                truncated=g.truncated,
            )
    for part in slices(sampled, p):
        gs = e.generate_ids_seeded([(r.id, x, r.seed) for r, x in part], SOLVE_TEMPERATURE)
        for (r, _x), g in zip(part, gs, strict=True):
            rows[r.id].update(
                text=g.text,
                think=None if g.think is None else list(g.think),
                n_tokens=g.n_tokens,
                truncated=g.truncated,
            )
    done = [rows[r.id] for r, _x in fit]
    if done:
        vis = e.count_many([str(x["text"]) for x in done])
        th = e.count_many(["".join(x["think"] or []) for x in done])
        for x, v, t in zip(done, vis, th, strict=True):
            x["visible_tokens"], x["think_tokens"] = int(v), int(t)
    return [rows[r.id] for r in reqs]


def group_by_chunk(reqs: Sequence[Req], part: Mapping[str, int]) -> list[list[Req]]:
    """덩이 나눔(§35.21 〔D2-1136〕 덩이 균등 묶음): 입력 청크를 청크 id 순으로 num_engines 개 묶음에 균등 분할한 표 `part`
    (`SRUN.partition_keys` — 실행마다 한 번, 단계 사이 같음)로 요청을 모음 — 묶음 번호 순 · 묶음 안 = 청크 id 순(같은 청크 안 = 들어온 순서) ·
    한 묶음의 요청이 CHUNK_PER_GROUP(256)을 넘으면 그 안에서 그 수씩 더 자름 · 그 단계에 요청이 없는 묶음은 덩이 없음.
    덩이 구성이 num_engines 로 정해지므로 실엔진 바이트 재현 조건 = 같은 num_engines(실행 열쇠 안 — §35.20)."""
    return SRUN.grouped(reqs, lambda r: r.chunk, part)


def engine_calls_of(rows: Sequence[Mapping[str, Any]], p: QgenParams) -> int:
    """덩이 하나의 엔진 생성 호출 수(채움 방식 규칙 slices 그대로 — 문맥 초과로 보내지 않은 요청 빼고 탐욕·표집 따로) — measure 만."""
    sent = [x for x in rows if not x.get("skipped")]
    g = [x for x in sent if float((x.get("sampling") or {}).get("temperature") or 0) == 0]
    s = [x for x in sent if float((x.get("sampling") or {}).get("temperature") or 0) > 0]
    return len(slices(g, p)) + len(slices(s, p))


def group_fixed(reqs: Sequence[Req], size: int) -> list[list[Req]]:
    """덩이 규칙 fixed(§35.33 ②): 요청을 (청크 id, 요청 id) 코드포인트 순으로 세워 size 개씩 끊음 — 덩이 구성이 엔진 수와 무관."""
    xs = sorted(reqs, key=lambda r: (r.chunk, r.id))
    return [xs[i : i + size] for i in range(0, len(xs), size)]


def groups_of(reqs: Sequence[Req], part: Mapping[str, int], p: QgenParams) -> list[list[Req]]:
    """단계의 덩이 — group_rule fixed 면 group_fixed, 아니면(주지 않음 · even) 청크 균등 묶음(지금)."""
    if p.fixed_groups:
        return group_fixed(reqs, int(p.group_requests or 1))
    return group_by_chunk(reqs, part)


def run_phase(
    pool: EnginePool,
    reqs: Sequence[Req],
    partial: Path,
    part: Mapping[str, int],
    stats: dict[str, Any] | None = None,
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """덩이 생성 — 다 쓴 덩이는 부분 산출에서 읽고 남은 덩이를 엔진 일꾼들이 덩이 번호 순으로 가져감(엔진 자리마다 하나 · 일꾼 수 = min(엔진 자리, 남은 덩이)).
    → (호출 id → 장부 줄 — 덩이 번호 순 병합, 이어 받은 덩이 이름). stats 를 주면 단계 셈(§35.33 ④ respgen.qgen.timing — 산출 밖)을 채움."""
    groups = groups_of(reqs, part, pool.L.p)
    partial.mkdir(parents=True, exist_ok=True)
    paths = [partial / f"chunk_{k:06d}.jsonl.zst" for k in range(len(groups))]
    done: list[list[dict[str, Any]] | None] = []
    resumed: list[str] = []
    for k, g in enumerate(groups):
        got = SRUN._read_chunk(paths[k], [r.id for r in g])  # noqa: SLF001 — 같은 도구의 덩이 읽기(목록 일치 확인)
        done.append(got)
        if got is not None:
            resumed.append(f"{partial.name}/{paths[k].name}")
            RC.ATTEMPT.gen_resumed(got)
    pending = [k for k, d in enumerate(done) if d is None]
    busy_s = [0.0]
    if pending:
        lock = threading.Lock()
        queue = list(pending)
        errors: list[BaseException] = []
        p = pool.L.p

        def worker(slot: int) -> None:
            try:
                while True:
                    with lock:
                        if errors or not queue:
                            return
                        k = queue.pop(0)
                    e = pool.get(slot)
                    RC.ATTEMPT.gen_dispatch()
                    t1 = time.monotonic()
                    rows = work(e, p, groups[k])
                    busy = time.monotonic() - t1
                    RC.ATTEMPT.gen_returned(rows)
                    F.write_jsonl_zst(paths[k], rows)
                    RC.ATTEMPT.gen_recorded()
                    with lock:
                        done[k] = rows
                        busy_s[0] += busy
            except BaseException as x:  # noqa: BLE001 — 일꾼 실패를 부르는 쪽으로
                with lock:
                    errors.append(x)

        n = min(len(pool.slots), len(pending))
        if n == 1:
            worker(0)
        else:
            ts = [
                threading.Thread(target=worker, args=(i,), name=f"qg-engine-{i}") for i in range(n)
            ]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
        if errors:
            raise errors[0]
    if stats is not None:
        stats.update(
            groups=len(groups),
            groups_resumed=len(groups) - len(pending),
            requests=len(reqs),
            out_tokens=sum(int(x.get("n_tokens") or 0) for d in done if d for x in d),
            engine_calls=sum(engine_calls_of(d, pool.L.p) for d in done if d),
            engine_busy_seconds=round(busy_s[0], 3),
        )
    return {x["id"]: x for d in done if d for x in d}, resumed


def drive(
    B: Builder, fetch: Callable[[str, list[Req]], dict[str, dict[str, Any]]]
) -> dict[str, dict[str, Any]]:
    """단계 순서 하나 — 실행(fetch = 엔진)과 사후 검사(fetch = 장부 찾기)가 같은 순서로 부름."""
    calls: dict[str, dict[str, Any]] = {}
    calls.update(fetch("plan1", B.plan_reqs()))
    calls.update(fetch("plan2", B.plan_reqs(calls)))
    B.make_facts(calls)
    B.make_slots()
    calls.update(fetch("gen1", B.gen_reqs()))
    calls.update(fetch("gen2", B.gen_reqs(calls)))
    B.make_candidates(calls)
    B.shuffle()
    calls.update(fetch("solve", B.solve_reqs()))
    B.attach_solve(calls)
    return calls


# ═════════════════════════════ 산출 ═════════════════════════════


def input_is_sample(L: QgLoaded) -> bool:
    """입력 청크가 표본 산출(`--limit`)이면 표본 실행이 그 전부를 씀(I.selected_ids 와 같은 규칙)."""
    return any(M.is_sample_artifact(c.manifest, c.dir) for c in L.chunks)


def gen_identity(p: QgenParams, L: QgLoaded) -> dict[str, Any]:
    repo, rev = I.ckpt_repo_revision(L.ckpt)
    return {
        "name": p.generator_name,
        "repo": repo,
        "revision": rev,
        "content_id": L.generator.content_id,
    }


def outputs(
    B: Builder,
    calls: Mapping[str, Mapping[str, Any]],
    L_inputs: Sequence[Mapping[str, str]],
    engine: Mapping[str, Any],
) -> dict[str, Any]:
    """(사실 줄, 후보 줄, 호출 장부 줄, qgen.json 머리, 셈) — 내용 파일의 재료(결정적)."""
    p = B.p
    facts = sorted((f.row() for fs in B.facts.values() for f in fs), key=lambda r: r["id"])
    cands = [B.record(c) for c in B.cands]
    dropped = Counter(c.reason for c in B.cands if c.status == "dropped")
    fdrop = Counter(f.reason for fs in B.facts.values() for f in fs if f.status == "dropped")
    cs = Counter(B.chunk_status.values())
    live4 = [r for r in cands if r["status"] == "candidate" and r["form"] in OPT_FORMS]
    by_letter = {lt: sum(1 for r in live4 if r["answer"].get("letter") == lt) for lt in QK.LETTERS}
    v2 = B.v2
    header = {
        "command": COMMAND,
        "mode": p.mode,
        "rule_versions": {r: r for r in G.rules(v2, B.v3)},
        "prompt_pack_sha256": QP.pack_sha256(v2, B.v3),
        "profile": p.profile.model_dump(mode="json"),
        "checks_report_only": list(p.checks_report_only),
        "inputs": list(L_inputs),
        "generator": dict(B.gen_identity),
        "engine": dict(engine),
        "counts": {
            "chunks": len(B.chunks),
            "chunks_planned": cs.get("planned", 0),
            "chunks_empty_plan": cs.get("empty_plan", 0),
            "chunks_skipped": {k: cs.get(k, 0) for k in ("held_doc", "held_item", "held_unsure", "addenda", "prompt_too_long", "plan_failed")},
            "facts": sum(len(fs) for fs in B.facts.values()),
            "facts_kept": sum(1 for fs in B.facts.values() for f in fs if f.status == "kept"),
            "facts_dropped": {k: fdrop.get(k, 0) for k in P.plan_reasons(v2)},
            "slots": len(B.slots),
            "slots_skipped": {k: B.slot_skips.get(k, 0) for k in ("ref_unclosed", "forms_unavailable", "duplicate_slot", "no_stratum")},
            "candidates": len(cands),
            "kept": sum(1 for r in cands if r["status"] == "candidate"),
            "dropped": {k: dropped.get(k, 0) for k in QC.drop_reasons(v2, B.v3) if dropped.get(k)},
        },
        "shuffle": {"by_letter": by_letter},
        "cost": cost_header(calls),
    }  # fmt: skip
    if v2:  # 판 2 새 칸(§35.28 ④ — 판 1 칸은 그대로): 깔때기 셈 · 청크별 처지(qverify coverage 판 2 재료)
        header["funnel"] = funnel(B, cands, calls)
        if B.v3:  # 판 3 깔때기 새 하위 칸(§35.32 ⑥ — 판 2 칸 그대로)
            header["funnel"]["source_specific"] = source_specific_funnel(B)
            header["funnel"]["source_material"] = QS.material_counts(
                [B.material(sl) for sl in B.slots]
            )
        header["chunk_status"] = chunk_status_map(B)
    return {
        "facts": facts,
        "cands": cands,
        "calls": sorted((dict(x) for x in calls.values()), key=lambda r: r["id"]),
        "header": header,
    }


def chunk_status_map(B: Builder) -> dict[str, dict[str, Any]]:
    """판 2 qgen.json chunk_status — 다룬 청크마다 {source, status(planned | empty_plan | plan_failed | held_* | addenda | prompt_too_long), plan_think?, empty_reason?}."""
    out: dict[str, dict[str, Any]] = {}
    for ch in B.chunks:
        x: dict[str, Any] = {"source": ch.source, "status": B.chunk_status.get(ch.id)}
        x.update(B.chunk_info.get(ch.id) or {})
        out[ch.id] = x
    return dict(sorted(out.items()))


def funnel(
    B: Builder, cands: Sequence[Mapping[str, Any]], calls: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """판 2 respgen.qgen.counts.funnel(§35.28 ④ — 어느 고침이 무엇을 바꿨나를 단계 셈으로 귀속)."""
    facts = [f for fs in B.facts.values() for f in fs]
    kept = [f for f in facts if f.status == "kept"]
    span_rej = Counter(
        f.reason for f in facts if f.status == "dropped" and str(f.reason).startswith("plan_span_")
    )
    slotted = {sl.fact.id for sl in B.slots}
    by_c = {c.id: c for c in B.cands}
    sa_ps = [
        c
        for c in B.cands
        if c.slot.fact.plan_span and c.checks.get("qg.source_attributed") in ("pass", "fail")
    ]
    sa_ex = [
        c
        for c in B.cands
        if not c.slot.fact.plan_span and c.checks.get("qg.source_attributed") in ("pass", "fail")
    ]
    off = [x for x in calls.values() if x.get("think_mode") == "off_retry" and not x.get("skipped")]
    off_plan = [x for x in off if x.get("kind") == "plan"]
    off_gen = [x for x in off if x.get("kind") == "gen"]
    gen_ok = 0
    for x in off_gen:
        c = by_c.get(str(x.get("unit")))
        gen_ok += int(c is not None and c.attempt == 2 and c.checks.get("qg.form_parse") == "pass")
    er = Counter(str(v.get("empty_reason")) for v in B.chunk_info.values() if v.get("empty_reason"))
    return {
        "facts": {"kept": len(kept), "cand_null": sum(1 for f in kept if "cand_null" in f.tags),
                  "plan_span": {"ok": sum(1 for f in kept if f.plan_span), "rejected": dict(sorted(span_rej.items()))},
                  "by_kind": {k: sum(1 for f in kept if f.kind == k) for k in G.ATTRIB_FACT_KINDS}},
        "facts_no_form": sum(1 for f in kept if f.id not in slotted),
        "entity_masked": {"name_fragment": sum(1 for c in B.cands if c.notes.get("name_fragment")),
                          "article": sum(1 for c in B.cands if c.notes.get("article"))},
        "answer_masked_by_name": sum(1 for c in B.cands if c.notes.get("answer_masked")),
        "source_attributed": {"plan_span": {"checked": len(sa_ps), "dropped": sum(1 for c in sa_ps if c.reason == "qg.source_attributed")},
                              "existing": {"checked": len(sa_ex), "failed_report_only": sum(1 for c in sa_ex if c.checks.get("qg.source_attributed") == "fail")}},
        "retry_think_off": {"plan": len(off_plan), "gen": len(off_gen),
                            "json_ok_plan": sum(1 for x in off_plan if Builder._plan_parsed(x) is not None), "json_ok_gen": gen_ok},
        "empty_reason": dict(sorted(er.items())),
    }  # fmt: skip


def source_specific_funnel(B: Builder) -> dict[str, Any]:
    """판 3 respgen.qgen.counts.funnel.source_specific(§35.32 ⑥ + 설계 리뷰 063622Z ①②) — 원천(청크 source)별 검사 셈 · 통과 경로 ·
    새 검사만 실패(fail_only) · 다른 탈락 권한 검사와 함께 실패(fail_with_others) · 새 검사 때문에 실제로 더 버린 것(added_drop) ·
    같은 후보의 새 검사 권한 전후 채택 짝(pairs — 추가 생성 없이 거름 효과만)."""
    ss = "qg.source_specific"
    by: dict[str, dict[str, Any]] = {}
    pairs = dict.fromkeys(("kept_kept", "kept_dropped", "dropped_dropped"), 0)
    dropped = added = ro = 0
    for c in B.cands:
        s = c.source or {}
        x = by.setdefault(c.slot.chunk.source, {"checked": 0, "pass": 0, "fail": 0, "skip_no_material": 0, "skip_not_required": 0, "not_run": 0,
                                                "fail_only": 0, "fail_with_others": 0, "added_drop": 0, "report_only": 0, "paths": {}})  # fmt: skip
        dc = list(c.drop_checks or [])
        others = [k for k in dc if k != ss]
        before = "dropped" if others else "kept"
        after = "dropped" if c.status == "dropped" else "kept"
        pairs[f"{before}_{after}"] += 1
        dropped += int(c.reason == ss)
        r = s.get("result")
        if r is None:
            x["not_run"] += 1
            continue
        x["checked"] += 1
        if r == "pass":
            x["pass"] += 1
            x["paths"][s["path"]] = x["paths"].get(s["path"], 0) + 1
        elif r == "fail":
            x["fail"] += 1
            x["fail_with_others" if others else "fail_only"] += 1
            if dc == [ss]:
                x["added_drop"] += 1
                added += 1
            if ss in c.hits:
                x["report_only"] += 1
                ro += 1
        else:
            x[f"skip_{s['skip']}"] += 1
    for x in by.values():
        x["paths"] = {k: x["paths"][k] for k in QS.PATHS if k in x["paths"]}
    return {
        "by_source": dict(sorted(by.items())),
        "dropped": dropped,
        "added_drop": added,
        "report_only": ro,
        "pairs": pairs,
    }


def cost_header(calls: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """qgen.json 칸 cost(§35.15 own/cumulative 꼴 — R-qg2 보정): qgen 은 첫 단계라 own = cumulative. 31B GPU 초는 기계·재개에 따라
    달라 내용 밖(measure respgen.qgen.cost 에만 — gpu_seconds_at 이 가리킴). 검증 호출은 이 단계에서 0(qverify·qanswer 몫)."""
    sent = [x for x in calls.values() if not x.get("skipped")]
    own = {
        "gen_calls": len(sent),
        "gen_tokens": {"in": sum(int(x.get("prompt_tokens") or 0) for x in sent), "out": sum(int(x.get("n_tokens") or 0) for x in calls.values())},
        "verify_calls": 0,
        "verify_tokens": {"in": 0, "out": 0, "reasoning": 0},
    }  # fmt: skip
    return {
        "own": own,
        "cumulative": {"gen_calls": own["gen_calls"], "verify_calls": 0},
        "gpu_seconds_at": "measure respgen.qgen.cost.own.gpu_seconds(기계 값 — 내용 밖)",
    }


#: 층 칸(stratum)이 없는 청크의 by_stratum 키(0 이 아니라 「층 모름」 — 칸 이름으로 밝힘)
STRATUM_NONE = "_no_stratum"


def measures(B: Builder, o: Mapping[str, Any]) -> dict[str, Any]:
    cands = o["cands"]
    by_form: dict[str, dict[str, int]] = {}
    for sl in B.slots:
        by_form.setdefault(sl.form, {"slots": 0, "candidates": 0, "dropped": 0})["slots"] += 1
    for r in cands:
        x = by_form.setdefault(r["form"], {"slots": 0, "candidates": 0, "dropped": 0})
        x["candidates"] += 1
        x["dropped"] += int(r["status"] == "dropped")
    by_src: dict[str, dict[str, int]] = {}
    for ch in B.chunks:
        by_src.setdefault(
            ch.source, {"chunks": 0, "facts": 0, "slots": 0, "candidates": 0, "dropped": 0}
        )["chunks"] += 1
    src_of = {c.id: c.source for c in B.chunks}
    for fs in B.facts.values():
        for f in fs:
            by_src[src_of[f.chunk_id]]["facts"] += int(f.status == "kept")
    for sl in B.slots:
        by_src[sl.chunk.source]["slots"] += 1
    for r in cands:
        by_src[r["unit"]["source"]]["candidates"] += 1
        by_src[r["unit"]["source"]]["dropped"] += int(r["status"] == "dropped")
    # 층별(plan-reviewer 161126Z ⓑ — 후보 0 청크 포함) · 층 칸이 없는 청크는 키 STRATUM_NONE
    by_str: dict[str, dict[str, int]] = {}
    str_of = {c.id: (c.stratum or STRATUM_NONE) for c in B.chunks}
    for ch in B.chunks:
        by_str.setdefault(
            str_of[ch.id], {"chunks_in": 0, "chunks_with_candidates": 0, "candidates": 0}
        )["chunks_in"] += 1
    with_cand: set[str] = set()
    for r in cands:
        cid = str(r["unit"]["chunk_id"])
        by_str[str_of[cid]]["candidates"] += 1
        with_cand.add(cid)
    for cid in with_cand:
        by_str[str_of[cid]]["chunks_with_candidates"] += 1
    kinds = Counter(f.kind for fs in B.facts.values() for f in fs if f.status == "kept")
    h = o["header"]["counts"]
    counts = {
        "chunks": h["chunks"], "chunks_empty_plan": h["chunks_empty_plan"], "chunks_skipped": h["chunks_skipped"],
        "facts": {"planned": h["facts"], "kept": h["facts_kept"], "by_kind": dict(sorted(kinds.items()))},
        "slots": h["slots"], "candidates": h["candidates"], "kept": h["kept"], "dropped": h["dropped"],
        "by_form": dict(sorted(by_form.items())), "by_source": dict(sorted(by_src.items())), "by_stratum": dict(sorted(by_str.items())),
    }  # fmt: skip
    if B.v2:  # 판 2 깔때기(§35.28 ④ — 판 1 칸 그대로 · 머리 funnel 과 같은 값)
        counts["funnel"] = o["header"]["funnel"]
    live4 = [r for r in cands if r["status"] == "candidate" and r["form"] in OPT_FORMS]
    longest = 0
    cvs: list[float] = []
    for r in live4:
        opts = [o_["text"] for o_ in r.get("options") or []]
        if len(opts) == 4:
            lens = [len(P.fold(x)) for x in opts]
            li = QK.LETTERS.index(r["answer"]["letter"])
            longest += int(lens[li] == max(lens) and lens.count(max(lens)) == 1)
            cv = QC.option_len_cv(opts)
            if cv is not None:
                cvs.append(cv)
    shuffle = {
        "by_letter": o["header"]["shuffle"]["by_letter"],
        "longest_is_answer_share": round(longest / len(live4), 6) if live4 else None,
        "option_len_cv": {"p50": _q(cvs, 0.5), "p90": _q(cvs, 0.9)},
    }
    live = [r for r in cands if r["status"] == "candidate"]
    k = B.p.self_solve_k
    sf: dict[str, dict[str, Any]] = {}
    for r in live:
        x = sf.setdefault(r["form"], {"n": 0, "agree": 0, "quote_ok": 0})
        x["n"] += 1
        x["agree"] += r["self_solve"]["agree"]
        x["quote_ok"] += r["self_solve"]["quote_ok"]
    tot = len(live) * k
    self_solve = {
        "k": k,
        "agree_share": round(sum(r["self_solve"]["agree"] for r in live) / tot, 6) if tot else None,
        "quote_ok_share": round(sum(r["self_solve"]["quote_ok"] for r in live) / tot, 6) if tot else None,
        "by_form": {f: {"n": x["n"], "agree_share": round(x["agree"] / (x["n"] * k), 6), "quote_ok_share": round(x["quote_ok"] / (x["n"] * k), 6)}
                    for f, x in sorted(sf.items())},
    }  # fmt: skip
    report_only = {}
    for name in B.p.checks_report_only:
        if not name.startswith("qg."):
            continue
        checked = [r for r in cands if r["checks"].get(name) in ("pass", "fail")]
        hit_ids = [r["id"] for r in checked if r["checks"][name] == "fail"]
        report_only[name] = {
            "checked": len(checked),
            "hits": len(hit_ids),
            "hit_ids_sha256": G.sha("\n".join(hit_ids)),
        }
    return {
        "respgen.qgen.counts": counts,
        "respgen.qgen.shuffle": shuffle,
        "respgen.qgen.self_solve": self_solve,
        "respgen.qgen.report_only": report_only,
        "respgen.think_leak": sum(1 for r in cands if r["checks"].get("qg.think_leak") == "fail"),
    }


def timing_measure(
    p: QgenParams, phases: Mapping[str, Any], preempt: int | None, resets: int, pool: EnginePool
) -> dict[str, Any]:
    """measure respgen.qgen.timing(§35.33 ④ — 산출 밖 · 기계·재개에 따라 달라짐): 단계별 벽시계·덩이·요청·출력 토큰·엔진 바쁜 초 · 선점 수(엔진이 내지 않으면 null) ·
    서빙 설정(준 손잡이 — 주지 않은 칸은 null = 지금 기본) · 덩이 시작 캐시 비움 횟수."""
    return {
        "phases": {k: dict(v) for k, v in phases.items()},
        "preemptions": preempt,
        "engine": {
            "fill": p.engine_fill or "static",
            "tp": p.tp,
            "batch": p.batch,
            "mem_util": p.engine_mem_util,
            "prefix_cache": bool(p.engine_prefix_cache),
            "batch_invariant": (pool.info or {}).get("batch_invariant"),
            "max_batched_tokens": p.engine_max_batched_tokens,
            "group_rule": p.group_rule or "even",
            "group_requests": p.group_requests,
            "num_engines": p.num_engines,
            "engines_started": pool.started,
        },
        "prefix_resets": resets,
    }


def _q(xs: Sequence[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))], 6)


def body_for(p: QgenParams) -> dict[str, Any]:
    b = F.resolved_body(
        role=ROLE, command=COMMAND, params=body_params(p), cache_ignore=CACHE_IGNORE
    )
    b["parents_in_run"] = {}
    return b


def parents_of(L: QgLoaded) -> list[dict[str, str]]:
    return [{"role": "chunks", "content_id": c.content_id} for c in L.chunks] + [
        {"role": "generator", "content_id": L.generator.content_id}
    ]


def input_list(L: QgLoaded) -> list[dict[str, str]]:
    xs = [("chunks", c) for c in L.chunks] + [("generator", L.generator), ("registry", L.registry)]
    xs += [("evidence", e) for e in L.evidence] + [("seeds", s) for s in L.seeds]
    return [{"role": r, "content_id": i.content_id} for r, i in xs]


def write_content(d: Path, o: Mapping[str, Any]) -> None:
    F.write_json(d / "qgen.json", o["header"])
    for sub, rows in (("facts", o["facts"]), ("candidates", o["cands"]), ("calls", o["calls"])):
        if rows:
            F.write_sharded(d / sub, list(rows))


def run_qgen(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = QgenParams.model_validate(raw)
    RC.begin(COMMAND)
    L, found = load(p, out)
    if L is None:  # pragma: no cover — precheck 가 먼저 막음
        raise F.Fail(found[0].error, found[0].message, findings=found)
    parents = parents_of(L)
    body = body_for(p)
    key = SRUN.derivation_key(body, parents, p)
    base = L.chunks[0].name if len(L.chunks) == 1 else "multi"
    name = str((bundle.get("outputs") or {}).get(ROLE) or f"{base}-qgen-{p.mode}")
    name_rep = str((bundle.get("outputs") or {}).get(ROLE_REP) or f"{name}-report")
    hit = F.cached(out, key, name)
    if hit is not None:
        cid = M.read_manifest(hit)["content_id"]
        rp = [{"role": ROLE, "content_id": cid}]
        hit_rep = F.cached(out, SRUN.derivation_key(body_rep_for(p, cid), rp, p), name_rep)
        if hit_rep is not None:
            RC.ATTEMPT.cached = True
            return {
                ROLE: hit.relative_to(out).as_posix(),
                ROLE_REP: hit_rep.relative_to(out).as_posix(),
                "cached": {ROLE: True, ROLE_REP: True},
            }
    rows = chunk_rows(L)
    want = {
        str(r["metadata"].get("source_doc_id") or r["metadata"]["chunk"]["doc_id"]) for r in rows
    }
    B = Builder(
        p,
        rows,
        L.units,
        evidence_docs(L, want),
        gen_identity(p, L),
        input_sample=input_is_sample(L),
    )
    t_read = time.monotonic()
    # 부분 산출 자리 = 열쇠 + 산출 이름(R-qg-serve — §35.33 ③ ② 재현 실측은 설정이 같고 run 만 다른 두 run 을 동시에 돌림: 도구 열쇠가 같아
    # 이름 칸이 없으면 한 run 이 다른 run 의 덩이를 이어 받거나 끝난 run 이 남의 부분 산출을 지움)
    partial = Path(out) / "_partial" / key.split(":", 1)[1] / name / COMMAND
    pool = EnginePool(L)
    resumed: list[str] = []
    part = SRUN.partition_keys(
        (c.id for c in B.chunks), p.num_engines
    )  # 덩이 균등 묶음 표(§35.21 — 실행마다 한 번)
    try:

        def fetch(phase: str, reqs: list[Req]) -> dict[str, dict[str, Any]]:
            if not reqs:
                return {}
            st: dict[str, Any] = {}
            t1 = time.monotonic()
            got, rs = run_phase(pool, reqs, partial / phase, part, st)
            phases[phase] = {"wall_seconds": round(time.monotonic() - t1, 3), **st}
            resumed.extend(rs)
            return got

        phases: dict[str, dict[str, Any]] = {}
        calls = drive(B, fetch)
        t_end = time.monotonic()
        preempt, resets = pool.preemptions(), pool.prefix_resets()
    finally:
        pool.close_all()
    info = pool.info or engine_info_no_start(L)
    eng = {k: v for k, v in info.items() if k != "num_engines"}
    o = outputs(B, calls, input_list(L), eng)
    meas: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    meas.update(measures(B, o))
    meas["respgen.engine"] = {**info, "num_engines": pool.started}
    gpu_s = round(
        sum(t_end - r for r in pool.ready) * p.tp, 3
    )  # 엔진별 합(엔진마다 뜬 뒤 끝까지 — 장을 잡은 시간) × 엔진 하나의 장 수(§35.33 ② engine_tp — 주지 않으면 1 · 장 초)
    c = o["header"]["cost"]
    meas["respgen.qgen.cost"] = {
        "own": {"gpu_seconds": gpu_s, **c["own"]},
        "cumulative": {"gpu_seconds": gpu_s, **c["cumulative"]},
        "engines": pool.started,
    }
    RC.set_own(meas["respgen.qgen.cost"])
    meas["respgen.qgen.timing"] = timing_measure(p, phases, preempt, resets, pool)
    sample = (
        {"limit": p.limit, "units_in": B.units_in, "units_taken": len(B.chunks)}
        if p.limit is not None
        else None
    )
    meas.update(F.sample_measures(prefix="respgen", sample=sample, inputs=L.chunks, by="조각", memory_rule="streaming", t0=t0,
                                  fixed_seconds=round((min(pool.ready) if pool.ready else t_read) - t0, 3)))  # fmt: skip
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    write_content(w.path, o)
    final = commit(out, w, name, body, parents, key, L, meas, argv, bundle, raw, resumed)
    # ── 산출 2: 보고 qg_report(R-qg2 — 타입 qgen_report · 같은 실행 부모 = 후보 산출 · 글 없음) ──
    from . import qvrun as QVR  # noqa: PLC0415 — 보고 짓기·사후 검사는 qverify 와 같은 함수

    cid = M.read_manifest(final)["content_id"]
    rp = [{"role": ROLE, "content_id": cid}]
    body_rep = body_rep_for(p, cid)
    key_rep = SRUN.derivation_key(body_rep, rp, p)
    w2 = M.ArtifactWriter(out, tool=TOOL, name=name_rep)
    rep, outcomes = qg_report_doc(o, meas, cid)
    F.write_json(w2.path / "report.json", rep)
    F.write_sharded(w2.path / "outcomes", outcomes)
    final_rep = commit(out, w2, name_rep, body_rep, rp, key_rep, L, meas, argv, bundle, raw, resumed, role=ROLE_REP,
                       type_=QVR.TYPE_REP, check=lambda d: QVR.report_postcheck(d, Path(out)))  # fmt: skip
    shutil.rmtree(partial.parent, ignore_errors=True)
    with contextlib.suppress(
        OSError
    ):  # 열쇠 폴더는 비었을 때만(같은 열쇠의 다른 이름 run 이 돌고 있을 수 있음)
        partial.parent.parent.rmdir()
    return {
        ROLE: final.relative_to(out).as_posix(),
        ROLE_REP: final_rep.relative_to(out).as_posix(),
        "cached": {ROLE: False, ROLE_REP: False},
    }


def body_rep_for(p: QgenParams, cid: str) -> dict[str, Any]:
    b = F.resolved_body(
        role=ROLE_REP,
        command=COMMAND,
        params=body_params(p),
        cache_ignore=CACHE_IGNORE,
    )
    b["parents_in_run"] = {ROLE: cid}
    return b


def qg_report_doc(
    o: Mapping[str, Any], meas: Mapping[str, Any], cid: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """qg_report(§35.14 — 글 없음): report.json + 처분 줄 {id, status, reason?, tags}."""
    h = o["header"]
    cands = o["cands"]
    per: Counter[str] = Counter(r["unit"]["chunk_id"] for r in cands if r["status"] == "candidate")
    chunks = sorted(
        {str(r["unit"]["chunk_id"]) for r in cands} | {str(f["chunk_id"]) for f in o["facts"]}
    )
    xs = [per.get(c, 0) for c in chunks]
    c = h["cost"]["own"]
    cm = meas.get("respgen.qgen.counts") or {}
    rep = {
        "command": COMMAND, "mode": h["mode"], "counts": h["counts"], "by_form": cm.get("by_form"), "by_source": cm.get("by_source"),
        "by_chunk_summary": {"chunks": len(chunks), "with_candidates": sum(1 for x in xs if x), "zero_share": round(sum(1 for x in xs if not x) / len(xs), 6) if xs else None,
                             "candidates_per_chunk": {"p10": _q(xs, 0.1), "p50": _q(xs, 0.5), "p90": _q(xs, 0.9)}},
        "dispositions": {"candidate": h["counts"]["kept"], "dropped": sum(h["counts"]["dropped"].values())},
        "missing": None, "missing_why": "qgen 은 끝점을 부르지 않음 — 결측은 qverify·qanswer 의 셈",
        "leak": h.get("leak"), "leak_why": None if h.get("leak") else "qgen 은 씨앗(seeds)을 쓸 때만 지문 목록을 받음 — 이 run 은 받지 않음",
        "cost": {"calls": c["gen_calls"], "tokens_in": c["gen_tokens"]["in"], "tokens_out": c["gen_tokens"]["out"], "gpu_seconds": None,
                 "gpu_seconds_at": "measure respgen.qgen.cost.own.gpu_seconds(기계 값 — 내용 밖)"},
        "rule_versions": dict(h["rule_versions"]), "records_content_id": cid,
        "parent_content_id": None, "parent_why": "qgen 은 부모 산출이 없음 — 입력 청크는 qgen.json inputs(§35.14 명령별 머리 칸)",
    }  # fmt: skip
    outcomes = [{"id": r["id"], "status": r["status"], **({"reason": r["reason"]} if r["status"] == "dropped" else {}), "tags": list(r.get("tags") or [])}
                for r in cands]  # fmt: skip
    return rep, outcomes


def engine_info_no_start(L: QgLoaded) -> dict[str, Any]:
    v = I.engine_versions(L.p)
    eng = L.p.engine
    return {"name": eng, "version": v.get("fake") if eng == "fake" else v.get("vllm"), "batch": L.p.batch,
            "max_new_tokens": L.p.think_max_new, "batch_invariant": True if eng == "fake" else None}  # fmt: skip


def commit(out: Path, w: Any, name: str, body: dict[str, Any], parents: list[dict[str, str]], key: str, L: QgLoaded, meas: Mapping[str, Any],
           argv: list[str], bundle: Mapping[str, Any], raw: Mapping[str, Any], resumed: Sequence[str], *, role: str = ROLE, type_: str = TYPE,
           check: Callable[[Path], list[F.Finding]] | None = None) -> Path:  # fmt: skip
    """selfrun._commit 과 같은 순서(내용 → resolved_config → measures → postcheck → run_context → manifest) — 후보 = synthetic · 보고 = derived."""
    M.write_resolved_config(w.path, body=body)
    F.write_json(w.path / M.MEASURES_NAME, dict(meas))
    found = check(w.path) if check is not None else postcheck_dir(w.path, Path(out))
    if found:
        raise F.Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    recipe = bundle.get("recipe")
    recipe = recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
    origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
    M.write_run_context(
        w.path, argv=argv, recipe=recipe, origin=origin,
        paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {COMMAND} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: raw[k] for k in CACHE_IGNORE if k in raw} or None,
    )  # fmt: skip
    F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(MEASURES_MEANING))
    v2 = bool(getattr(L.p, "v2", False))
    v3 = bool(getattr(L.p, "v3", False))
    if v3:
        cv = G.const_versions(QP.pack_sha256(), v3=True, prompt_v3_sha=QP.pack_sha256(True, True))
    elif v2:
        cv = G.const_versions(QP.pack_sha256(), v2=True, prompt_v2_sha=QP.pack_sha256(True))
    else:
        cv = G.const_versions(QP.pack_sha256())
    F.write_json(w.path / M.LOGS_DIR / "contract_constants.json", cv)
    resumed_from = "sha256:" + G.sha("\n".join(sorted(resumed))) if resumed else None
    final = w.commit({
        "contract_version": F.CONTRACT_VERSION, "resumed_from": resumed_from, "derivation_key": key, "name": name,
        "type": type_, "provenance_class": "synthetic" if role == ROLE else "derived", "parents": parents,
        "producer": {"tool": TOOL, "tool_version": TOOL_VERSION, "engine": L.p.engine, "engine_versions": I.engine_versions(L.p),
                     "image_digest": None, "git_sha": None},
        "params_hash": M.params_hash(body["params"]), "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None, "chat_line": None, "rights": F.rights_min([c.manifest for c in L.chunks]), "measures": M.MEASURES_NAME,
    })  # fmt: skip
    KX.record(out, key, final)
    return final


# ═════════════════════════════ 사후 검사(types qgen_candidates) ═════════════════════════════


def _fail(item: str, msg: str) -> F.Finding:
    return F.Finding(item, "postcheck_failed", msg)


def postcheck_dir(d: Path, out: Path | None) -> list[F.Finding]:
    """qgcand.fields · qgcand.ledger_closed · qgcand.shuffle_recount · qgcand.spans_in_chunk · qg.recheck · respgen.ledger_closed ·
    respgen.no_absolute_paths · artifact.* — 입력 청크·장부를 다시 읽어 대조(제 산출이 맞다고 믿지 않음)."""
    d = Path(d)
    out = Path(out) if out is not None else d.parents[2]
    f: list[F.Finding] = []
    try:
        hdr = F.read_json(d / "qgen.json")
        facts = list(F.iter_shards(d / "facts"))
        cands = list(F.iter_shards(d / "candidates"))
        calls = list(F.iter_shards(d / "calls"))
    except (OSError, ValueError) as e:
        return [_fail("qgcand.fields", f"내용 파일을 읽지 못합니다: {e}")]
    # qgcand.fields
    want_h = (
        "command",
        "mode",
        "rule_versions",
        "prompt_pack_sha256",
        "profile",
        "inputs",
        "generator",
        "engine",
        "counts",
        "shuffle",
    )
    miss = [k for k in want_h if k not in hdr]
    if miss:
        f.append(_fail("qgcand.fields", f"qgen.json 에 없는 칸 {miss}"))
    # 규칙 판(§35.29 ⑤) — 판 2 run 은 머리 rule_versions 에 qg-gen-2 가 있음(qg.recheck 가 파라미터 gen_rule 로 지은 머리와 바이트 대조)
    rev = G.gen_rev(hdr.get("rule_versions"))
    v2, v3 = rev >= 2, rev == 3
    if v2 and not {"funnel", "chunk_status"} <= set(hdr):
        f.append(_fail("qgcand.fields", "판 2 qgen.json 에 funnel·chunk_status 칸이 없습니다"))
    if v3 and not {"source_specific", "source_material"} <= set(hdr.get("funnel") or {}):
        f.append(
            _fail(
                "qgcand.fields",
                "판 3 qgen.json funnel 에 source_specific·source_material 칸이 없습니다",
            )
        )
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
        f.append(_fail("qgcand.fields", f"계약 밖 파일 {extra}"))
    ckeys = (
        "id",
        "mode",
        "slot_id",
        "form",
        "key_kind",
        "fact_id",
        "unit",
        "question",
        "answer",
        "evidence_attached",
        "tags",
        "checks",
        "status",
        "gen",
    )
    for rows, what in ((facts, "facts"), (cands, "candidates"), (calls, "calls")):
        ids = [r.get("id") for r in rows]
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            f.append(_fail("qgcand.fields", f"{what} 줄이 id 코드포인트 순·유일이 아닙니다"))
    for r in cands:
        bad = [k for k in ckeys if k not in r]
        form = r.get("form")
        if (
            bad
            or form not in G.QG_FORMS_V1
            or r.get("mode") != hdr.get("mode")
            or hdr.get("mode") not in G.QG_FORMS_V1[form]["modes"]
        ):
            f.append(
                _fail(
                    "qgcand.fields",
                    f"후보 {r.get('id')}: 칸 {bad} 없음 또는 꼴·용도 {form}/{r.get('mode')} 가 QG_FORMS_V1 밖",
                )
            )
            break
        if r["key_kind"] != G.QG_FORMS_V1[form]["key"] or r["status"] not in (
            "candidate",
            "dropped",
        ):
            f.append(_fail("qgcand.fields", f"후보 {r['id']}: key_kind·status 꼴"))
            break
        if (r["status"] == "dropped") != ("reason" in r) or (
            r.get("reason") is not None and r["reason"] not in QC.drop_reasons(v2, v3)
        ):
            f.append(
                _fail(
                    "qgcand.fields",
                    f"후보 {r['id']}: reason 은 dropped 에만 · 닫힌 목록 qg_drop_reason 안",
                )
            )
            break
        if v3 and not (
            isinstance(r.get("source_mark"), Mapping)
            and r["source_mark"].get("row") in G.SOURCE_MARK_ROWS
            and isinstance(r.get("reasons_all"), list)
            and (r["status"] == "dropped") == bool(r["reasons_all"])
            and (r.get("reason") is None or r["reason"] == r["reasons_all"][0])
        ):
            f.append(
                _fail(
                    "qgcand.fields",
                    f"후보 {r['id']}: 판 3 칸 source_mark·reasons_all 꼴(행 닫힌 목록 · 탈락이면 첫 사유 = reason)",
                )
            )
            break
        if set(r["checks"]) != set(QC.check_ids(v2, v3)) or set(r["checks"].values()) - {
            "pass",
            "fail",
            "skip",
        }:
            f.append(
                _fail(
                    "qgcand.fields",
                    f"후보 {r['id']}: checks 칸이 QG_CHECK_IDS 와 다르거나 값이 pass|fail|skip 밖",
                )
            )
            break
        if not r["id"].startswith(f"qg:{r['mode']}:{form}:{r['unit']['chunk_id']}@") or not r[
            "id"
        ].startswith(r["slot_id"] + "~"):
            f.append(
                _fail(
                    "qgcand.fields",
                    f"후보 {r['id']}: id 꼴 qg:<mode>:<form>:<chunk_id>@<자리 열쇠>~<후보 번호> 아님",
                )
            )
            break
    for r in facts:
        if r.get("status") not in ("kept", "dropped") or (r["status"] == "dropped") != (
            "reason" in r
        ):
            f.append(_fail("qgcand.fields", f"사실 {r.get('id')}: status·reason 꼴"))
            break
    # respgen.ledger_closed · qgcand.ledger_closed — 후보 = 채택 + Σ 탈락, 머리 셈 = 줄 셈
    c = hdr.get("counts") or {}
    nd = Counter(r.get("reason") for r in cands if r.get("status") == "dropped")
    kept = sum(1 for r in cands if r.get("status") == "candidate")
    # qg.no_candidates(계약 9판 §35.14 「채택 0 처분」) — 채택 후보가 0 인 run 은 빈 묶음이 하류(qverify)로 흐르지 않게 실패(사유 셈은 머리·measure 에)
    if kept == 0:
        cs = c.get("chunks_skipped") or {}
        f.append(
            _fail(
                "qg.no_candidates",
                f"채택 후보(status = candidate)가 0 입니다 — 청크 {c.get('chunks')} · 계획 빈 청크 {c.get('chunks_empty_plan')} · "
                f"건너뛴 청크 {dict(cs)} · 후보 {len(cands)}(탈락 {dict(nd)}). 문맥 상한·계획 형식·검사 사유를 measure respgen.qgen.counts 에서 보고 고친 뒤 같은 명령",
            )
        )
    if (
        c.get("candidates") != len(cands)
        or c.get("kept") != kept
        or len(cands) != kept + sum(nd.values())
    ):
        f.append(
            _fail(
                "respgen.ledger_closed",
                f"후보 {len(cands)} ≠ 채택 {kept} + 탈락 {sum(nd.values())}(머리 candidates {c.get('candidates')} · kept {c.get('kept')})",
            )
        )
    if {k: v for k, v in (c.get("dropped") or {}).items()} != {k: v for k, v in nd.items() if v}:
        f.append(
            _fail("qgcand.ledger_closed", f"머리 dropped {c.get('dropped')} ≠ 줄 셈 {dict(nd)}")
        )
    if c.get("facts") != len(facts) or c.get("facts_kept") != sum(
        1 for r in facts if r.get("status") == "kept"
    ):
        f.append(_fail("qgcand.ledger_closed", "머리 facts·facts_kept ≠ 사실 줄 셈"))
    call_ids = {r["id"] for r in calls}
    gen_missing = [
        r["id"]
        for r in cands
        if r.get("reason") != "prompt_too_long"
        and f"gen:{r['id']}#{r['gen']['attempt']}" not in call_ids
    ]
    if gen_missing:
        f.append(_fail("qgcand.ledger_closed", f"후보의 생성 호출이 장부에 없음 {gen_missing[:3]}"))
    # qgcand.shuffle_recount
    live4 = [r for r in cands if r.get("status") == "candidate" and r.get("form") in OPT_FORMS]
    bl = {lt: sum(1 for r in live4 if r["answer"].get("letter") == lt) for lt in QK.LETTERS}
    if bl != (hdr.get("shuffle") or {}).get("by_letter") or (
        live4 and max(bl.values()) - min(bl.values()) > 1
    ):
        f.append(
            _fail(
                "qgcand.shuffle_recount",
                f"4지 정답 위치 다시 셈 {bl} ≠ 머리 {(hdr.get('shuffle') or {}).get('by_letter')} 또는 위치별 차이 > 1",
            )
        )
    for r in live4:
        opts = r.get("options") or []
        lt = r["answer"].get("letter")
        if (
            len(opts) != 4
            or lt not in QK.LETTERS
            or opts[QK.LETTERS.index(lt)].get("from") != "answer"
        ):
            f.append(
                _fail(
                    "qgcand.shuffle_recount", f"후보 {r['id']}: 정답 글자 자리의 보기가 정답이 아님"
                )
            )
            break
    # 입력 다시 읽기 — qgcand.spans_in_chunk · qg.recheck
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        p = QgenParams.model_validate(body["params"])
    except (OSError, M.ManifestError, KeyError, ValidationError) as e:
        f.append(_fail("qg.recheck", f"resolved_config 의 파라미터를 읽지 못합니다: {e}"))
        return f + F.common_postcheck(d, QGEN_MEASURES) + _paths(d, out)
    L, lf = load(p, out)
    if L is None:
        f.append(
            _fail(
                "qgcand.spans_in_chunk",
                "입력 청크를 다시 읽지 못합니다: " + "; ".join(x.message for x in lf[:3]),
            )
        )
        return f + F.common_postcheck(d, QGEN_MEASURES) + _paths(d, out)
    rows = chunk_rows(L)
    by_id = {str(r["id"]): r for r in rows}
    for r in cands:
        ch = by_id.get(r["unit"]["chunk_id"])
        if ch is None:
            f.append(
                _fail(
                    "qgcand.spans_in_chunk",
                    f"후보 {r['id']}: 청크 {r['unit']['chunk_id']} 가 입력에 없음",
                )
            )
            break
        t = str(ch["text"])
        a, s = r["answer"], r["answer"]["sentence"]
        ok = t[s["start"] : s["end"]] == s["text"]
        if r["key_kind"] == "code" and "start" in a:
            ok = (
                ok
                and t[a["start"] : a["end"]] == a["text"]
                and s["start"] <= a["start"]
                and a["end"] <= s["end"]
            )
        ok = ok and r["unit"]["chunk_sha256"] == str(
            ch["metadata"]["chunk"].get("sha256") or r["unit"]["chunk_sha256"]
        )
        sw = r.get("swap")
        if sw is not None and K.norm1(str(sw.get("to") or "")) in K.norm1(s["text"]):
            ok = False
        if not ok:
            f.append(
                _fail(
                    "qgcand.spans_in_chunk",
                    f"후보 {r['id']}: 정답·근거 문장 좌표가 청크 글과 다르거나 바꾼 값이 근거 문장에 있음",
                )
            )
            break
    for r in facts:
        ch = by_id.get(r["chunk_id"])
        sc = r.get("scope") or {}
        if (
            ch is not None
            and sc.get("start") is not None
            and not P.contains(str(ch["text"])[sc["start"] : sc["end"]], sc.get("text") or "")
        ):
            f.append(
                _fail("qgcand.spans_in_chunk", f"사실 {r['id']}: scope 좌표의 글이 scope 와 다름")
            )
            break
    # qg.recheck — 같은 조립 함수를 장부로 다시 돌려 바이트 대조
    ledger = {str(r["id"]): r for r in calls}
    want = {
        str(r["metadata"].get("source_doc_id") or r["metadata"]["chunk"]["doc_id"]) for r in rows
    }
    B = Builder(
        p,
        rows,
        L.units,
        evidence_docs(L, want),
        gen_identity(p, L),
        input_sample=input_is_sample(L),
    )
    used: set[str] = set()
    sha_bad: list[str] = []

    def fetch(_phase: str, reqs: list[Req]) -> dict[str, dict[str, Any]]:
        got: dict[str, dict[str, Any]] = {}
        for rq in reqs:
            row = ledger.get(rq.id)
            if row is None:
                raise LedgerMissing(rq.id)
            if row.get("prompt_sha256") != QP.sha(rq.prompt):
                sha_bad.append(rq.id)
            used.add(rq.id)
            got[rq.id] = dict(row)
        return got

    try:
        drive(B, fetch)
        o = outputs(B, {k: ledger[k] for k in sorted(used)}, input_list(L), hdr.get("engine") or {})
    except LedgerMissing as e:
        f.append(_fail("qg.recheck", f"조립이 부른 호출 {e} 이 장부에 없습니다"))
        return f + F.common_postcheck(d, QGEN_MEASURES) + _paths(d, out)
    if sha_bad:
        f.append(
            _fail(
                "qg.recheck",
                f"장부의 요청 sha 가 다시 지은 요청과 다름 {sha_bad[:3]} — 프롬프트 묶음·조립 규칙이 산출과 다름",
            )
        )
    if set(ledger) - used:
        f.append(
            _fail(
                "qg.recheck",
                f"조립이 부르지 않은 호출이 장부에 있음 {sorted(set(ledger) - used)[:3]}",
            )
        )
    canon = G.canon
    if [canon(x) for x in o["facts"]] != [canon(x) for x in facts]:
        f.append(_fail("qg.recheck", "사실 줄을 다시 조립한 결과가 산출과 다릅니다"))
    if [canon(x) for x in o["cands"]] != [canon(x) for x in cands]:
        diff = next(
            (a["id"] for a, b in zip(o["cands"], cands, strict=False) if canon(a) != canon(b)), None
        )
        f.append(
            _fail(
                "qg.recheck",
                f"후보 줄을 다시 조립한(코드 검사·섞기 다시 돌림) 결과가 산출과 다릅니다(처음 다른 후보 {diff})",
            )
        )
    if canon(o["header"]) != canon(hdr):
        f.append(_fail("qg.recheck", "qgen.json 을 다시 조립한 결과가 산출과 다릅니다"))
    return f + F.common_postcheck(d, QGEN_MEASURES) + _paths(d, out)


def _paths(d: Path, out: Path) -> list[F.Finding]:
    return [
        F.Finding("respgen.no_absolute_paths", "postcheck_failed", x)
        for x in F.no_absolute_paths_problems(d, out)
    ]
