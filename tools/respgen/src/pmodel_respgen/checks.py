# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803 — 모듈 한 글자 별칭(F·M·K·R·I·T), Loaded 를 L 로
"""시작 전 검사(precheck — 시작 전 전수 조사)·종료 검사 진입점(postcheck) — docs/tools/respgen.md §8·§9.

precheck 는 입력을 바꾸지 않는다. 모든 항목을 끝까지 돌려 실패를 한 번에 알린다(첫 실패에서 멈추지 않음 — D2-0048).
"""

from __future__ import annotations

import os
import shutil
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import consts as K
from . import inputs as I
from . import rewrite as R
from . import typechecks as T
from ._vendor import pmodel_verify as V
from .engines import vllm as EV
from .engines.fake import FAKE_STUDENT_ENV
from .params import FORMS_IMPLEMENTED, KEEP_IMPLEMENTED, OUTDATED, RespgenParams

DISK_FACTOR = 3  # env.disk_free — 출력 루트 여유 ≥ 입력 기록 바이트 × 이 값(산출 + 부분 산출)
#: 시험 주입(엔진 환경) — 기본은 실제 함수
GPU_INFO: Callable[[], list[dict[str, Any]]] | None = None


def validate(raw: dict[str, Any]) -> tuple[RespgenParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        return RespgenParams.model_validate(raw), f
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


def params_findings(p: RespgenParams) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not p.rewriter:
        f.append(
            F.Finding(
                "params.values_present",
                "param_value_missing",
                "rewriter(재작성 모델 이름 — config base_model.instruct_pairs 의 주 모델 칸)가 비어 있어 재작성 모델을 정할 수 없습니다",
            )
        )
    if p.form not in FORMS_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.form_known",
                "param_invalid",
                f"form = {p.form!r} — 사람 결정 값은 {FORMS_IMPLEMENTED[0]} 하나입니다(config sft.response_form.form)",
            )
        )
    if p.keep not in KEEP_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.form_known",
                "param_invalid",
                f"keep = {p.keep!r} — 사람 결정 값은 {KEEP_IMPLEMENTED[0]} 하나입니다(config sft.response_form.keep)",
            )
        )
    return f


def records_findings(L: I.Loaded, ids: set[str] | None) -> list[F.Finding]:
    """inputs.single_source · inputs.scope_known — 기록 전수(원천은 전부, 대상 표 대조는 표본이면 고른 기록).

    정답을 표 규칙으로 읽지 못하는 기록(gold_unverifiable)·보기 줄머리를 바꿀 수 없는 기록(option_markers)은 기록 단위 대상 실패라
    여기서 거부하지 않는다(실행이 장부에 사유로 남김 — 데이터 실패가 원천 run 전체를 세우지 않게)."""
    f: list[F.Finding] = []
    sources: Counter[str] = Counter()
    unknown: Counter[tuple[str, str]] = Counter()
    for _, r in I.iter_records(L.records):
        sources[str((r.get("meta") or {}).get("source"))] += 1
        if ids is not None and r["id"] not in ids:
            continue
        if R.in_scope_form(r) and R.spec_of(r) is None:
            unknown[(str(r.get("task_name")), R.form_of(r))] += 1
    if len(sources) != 1:
        f.append(
            F.Finding(
                "inputs.single_source",
                "input_invalid",
                f"records 의 기록이 한 원천이 아닙니다(meta.source {dict(sources)}) — 원천 하나에 run 하나(§4)",
            )
        )
    for (task, form), n in sorted(unknown.items()):
        f.append(
            F.Finding(
                "inputs.scope_known",
                "input_invalid",
                f"대상 표 {K.SCOPE_ID} 에 없는 과제 {task}(꼴 {form}) {n}건 — 새 과제는 표 판을 올려 받습니다",
            )
        )
    return f


def model_findings(L: I.Loaded) -> list[F.Finding]:
    f: list[F.Finding] = []
    p, ck = L.p, L.ckpt
    repo, rev = I.ckpt_repo_revision(ck)
    e = p.rewriter_entry
    if p.rewriter and not I.rewriter_matches(p, ck):
        f.append(
            F.Finding(
                "model.is_pair",
                "rewriter_not_pair",
                f"받은 재작성 모델(repo {repo}, revision {rev})이 짝 모델 {p.rewriter} 의 등록부 항목(repo {e.repo}, revision {e.revision})과 다릅니다",
            )
        )
    names = [p.rewriter] if p.rewriter else []
    return f + decl_findings(ck, e, names, p.prohibited_models, what="재작성")


def decl_findings(
    ck: dict[str, Any], e: Any, names: list[str], prohibited: list[str], *, what: str
) -> list[F.Finding]:
    """model.instruct_declared · model.revision_pinned · model.output_use_allowed — rewrite·selfrw(재작성)·selfgen(생성) 공용."""
    f: list[F.Finding] = []
    repo, rev = I.ckpt_repo_revision(ck)
    decl = ck.get("declaration") or {}
    if decl.get("chat_template") != "from_tokenizer":
        f.append(
            F.Finding(
                "model.instruct_declared",
                "model_declaration_missing",
                f"체크포인트 선언 chat_template = {decl.get('chat_template')!r} — {what} 모델은 from_tokenizer(공식 지시 모델의 틀)여야 합니다",
            )
        )
    th = decl.get("thinking") or {}
    if not (th.get("off_method") not in (None, "none") or th.get("default") == "off"):
        f.append(
            F.Finding(
                "model.instruct_declared",
                "thinking_cannot_be_disabled",
                f"체크포인트 선언 thinking = {th!r} — 생각 끄는 법(off_method ≠ none 또는 default = off)이 선언되지 않았습니다",
            )
        )
    if not (isinstance(rev, str) and len(rev) == 40 and all(c in "0123456789abcdef" for c in rev)):
        f.append(
            F.Finding(
                "model.revision_pinned",
                "input_invalid",
                f"checkpoint.json source.revision = {rev!r} — 40 자리 커밋 해시(ckpt fetch 영수증 계보)여야 합니다",
            )
        )
    fams = {(e.family or "").lower()}
    lic = str(decl.get("license") or "").lower()
    hay = (
        {x for x in fams if x}
        | {str(ck.get("model_family") or "").lower()}
        | {repo.lower() if repo else ""}
    )
    bad = sorted(
        {
            w
            for w in (x.lower() for x in prohibited)
            if any(w and w in h for h in hay) or (w and w in lic)
        }
    )
    if bad:
        f.append(
            F.Finding(
                "model.output_use_allowed",
                "model_output_not_allowed",
                f"{what} 모델 {names or [repo]} 의 계열·라이선스가 출력 학습 금지 목록 {bad} 에 걸립니다(D2-0068 ②)",
            )
        )
    return f


def used_verifiers(L: I.Loaded, ids: set[str] | None) -> set[str]:
    out = set()
    for _, r in I.iter_records(L.records):
        if ids is not None and r["id"] not in ids:
            continue
        s = R.spec_of(r)
        if s is not None:
            out.add(s["verifier"])
    return out


def verifier_findings(L: I.Loaded, used: set[str]) -> list[F.Finding]:
    f: list[F.Finding] = []
    have = {v.get("ref"): v.get("sha256") for v in L.bundle.get("verifiers") or []}
    ver = L.bundle.get("verify_version")
    for ref in sorted(used):
        want = K.VERIFIERS_V1.get(ref)
        mine = V.REGISTRY[ref].source_sha256 if ref in V.REGISTRY else None
        if ref not in have:
            why = "검증기 묶음에 없음"
        elif ver != K.VERIFY_VERSION_V1:
            why = f"묶음 판 {ver} ≠ 대상 표의 판 {K.VERIFY_VERSION_V1}"
        elif have[ref] != want or mine != want:
            why = f"sha 가 다름(묶음 {str(have[ref])[:12]} · 대상 표 {str(want)[:12]} · 도구 안 사본 {str(mine)[:12]})"
        else:
            continue
        f.append(
            F.Finding(
                "verifier.covers_scope",
                "verifier_missing",
                f"대상 과제가 쓰는 검증기 {ref}({K.VERIFY_VERSION_V1}) — {why}",
            )
        )
    return f


def evidence_findings(L: I.Loaded, ids: set[str] | None) -> list[F.Finding]:
    need = I.lookup_needed(L, ids)
    if not need:
        return []
    n_units = sum(len(v) for v in need.values())
    if not L.evidence:
        return [
            F.Finding(
                "evidence.covers",
                "input_invalid",
                f"지문 없는 조문 과제 {n_units} 조의 근거(정제 문서 조 글)가 필요한데 evidence 입력이 없습니다",
            )
        ]
    got = I.article_texts(L, need)
    miss = sorted((d, u) for d, us in need.items() for u in us if (d, u) not in got)
    if miss:
        return [
            F.Finding(
                "evidence.covers",
                "input_invalid",
                f"근거 조 글을 evidence 에서 찾지 못한 조 {len(miss)}/{n_units}(앞 5: {miss[:5]}) — 근거 없는 조문 근거는 지어내기 쉬워 「근거 없음」으로 보내지 않습니다",
            )
        ]
    return []


def env_findings(L: I.Loaded, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    p = L.p
    # 판 4 보강 2(§28): 끝점 교사(openai_http)는 GPU 를 쓰지 않지만 학생 토크나이저 작업 프로세스(transformers — 루프백만 있는 이름공간)를 띄우므로
    # 잠금 판·이름공간은 같이 봄(학생 토크나이저가 가짜 — 시험 손잡이 — 면 둘 다 건너뜀)
    tok_worker = (
        p.engine == "openai_http"
        and getattr(p, "student", None) is not None
        and os.environ.get(FAKE_STUDENT_ENV) != "1"
    )
    if p.engine == "vllm" or tok_worker:
        gpus = (GPU_INFO or gpu_info)() if p.engine == "vllm" else [{"index": 0, "total_mb": 0}]
        params = L.ckpt.get("params")
        need_mb = (
            int(params) * 2 / (1 << 20) * K.GPU_MEM_MARGIN_V1 if isinstance(params, int) else None
        )
        if not gpus:
            f.append(F.Finding("env.gpu", "gpu_unavailable", "보이는 GPU 가 없습니다(nvidia-smi)"))
        elif (
            p.engine == "vllm"
            and need_mb is not None
            and max(g["total_mb"] for g in gpus) < need_mb
        ):
            f.append(
                F.Finding(
                    "env.gpu",
                    "gpu_unavailable",
                    f"장당 메모리 {max(g['total_mb'] for g in gpus)} MB < 모델 bf16 크기 × {K.GPU_MEM_MARGIN_V1} = {int(need_mb)} MB",
                )
            )
        lock = I.lock_versions()
        if lock is None:
            f.append(
                F.Finding(
                    "env.engine_pins",
                    "engine_version_mismatch",
                    f"이미지 잠금 파일 {I.LOCK} 이 없습니다(eval V1 생성 엔진과 같은 이미지 — 잠금 대기)",
                )
            )
        else:
            inst = I.installed_versions()
            for k in ("vllm", "torch", "transformers"):
                if I.base_version(inst[k]) != lock.get(k):
                    f.append(
                        F.Finding(
                            "env.engine_pins",
                            "engine_version_mismatch",
                            f"설치된 {k} 판 {inst[k]} 가 이미지 잠금 파일의 {lock.get(k)} 과 다릅니다",
                        )
                    )
        if EV.network_mode() is None:
            f.append(
                F.Finding(
                    "env.engine_offline",
                    "engine_network_open",
                    "루프백만 있는 네트워크 이름공간을 만들 수 없습니다(지금 이름공간에 망 장치가 있고 `unshare -rn` 이 안 됨)",
                )
            )
    size = sum(sh.stat().st_size for sh in I.record_shards(L.records))
    try:
        free = shutil.disk_usage(out).free
    except OSError:
        free = 0
    if free < size * DISK_FACTOR:
        f.append(
            F.Finding(
                "env.disk_free",
                "disk_full",
                f"출력 루트 여유 {free:,} B < 필요 추정 {size * DISK_FACTOR:,} B",
            )
        )
    return f


def gpu_info() -> list[dict[str, Any]]:
    """보이는 GPU [{index, total_mb}] — nvidia-smi 조회만(GPU 를 쓰지 않음). 없으면 []."""
    import subprocess  # noqa: PLC0415

    if not shutil.which("nvidia-smi"):
        return []
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    vis = os.environ.get("CUDA_VISIBLE_DEVICES")
    allow = None if vis is None else {x.strip() for x in vis.split(",") if x.strip()}
    out = []
    for line in r.stdout.strip().splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) == 2 and (allow is None or parts[0] in allow):
            out.append({"index": int(parts[0]), "total_mb": int(parts[1])})
    return out


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    """§8 표의 항목 전부(통과하면 빈 목록). 판 3 명령(selfrw §22.5 · selfgen §21.7)은 selfchecks."""
    if command in ("selfrw", "selfgen"):
        from . import selfchecks as SC  # noqa: PLC0415 — 순환 import 피함

        return SC.precheck(command, raw, Path(out))
    if command == "qgen":  # 판 5(§35.19)
        from . import qgrun as QG  # noqa: PLC0415 — 순환 import 피함

        return QG.precheck(raw, Path(out))
    if command == "qverify":  # 판 5(§35.19 — R-qg2)
        from . import qvrun as QVR  # noqa: PLC0415 — 순환 import 피함

        return QVR.precheck(raw, Path(out))
    if command == "qg-tally":  # §35.35 ⑥ 5 · §35.37 ④(R-qg-mass-b)
        from . import qgtally as QGT  # noqa: PLC0415 — 순환 import 피함

        return QGT.precheck(raw, Path(out))
    if command == "insp-tally":  # 판 3 §35.36 ⑧ 3(R-qv3)
        from . import insptally as TALLY  # noqa: PLC0415 — 순환 import 피함

        return TALLY.precheck(raw, Path(out))
    if command in ("inspect-sheet", "inspect-import"):  # 판 5(§35.26 — R-qg-insp)
        from . import insprun as INSP  # noqa: PLC0415 — 순환 import 피함

        return INSP.precheck(command, raw, Path(out))
    if command == "qanswer":  # 판 5(§35.19 — R-qg3)
        from . import qarun as QAR  # noqa: PLC0415 — 순환 import 피함

        return QAR.precheck(raw, Path(out))
    p, f = validate(raw)
    if p is None:
        return f
    f += params_findings(p)
    L, lf = I.load(p, Path(out))
    f += lf
    if L is None:
        return f
    ids = I.selected_ids(L.records, p.limit, p.seed, L.records_is_sample)
    f += records_findings(L, ids)
    for why in F.revoked_problems(
        Path(out),
        [L.records.content_id, L.model.content_id, L.verifier.content_id]
        + [e.content_id for e in L.evidence],
    ):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(L.records, "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    f += model_findings(L)
    f += verifier_findings(L, used_verifiers(L, ids))
    f += evidence_findings(L, ids)
    f += env_findings(L, Path(out))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def postcheck(d: Path, out: Path | None = None) -> list[F.Finding]:
    """개발 명령·spine 의 단독 재검사 — 완성된(또는 _tmp) 산출물 디렉터리 하나."""
    return T.standalone(Path(d), out)
