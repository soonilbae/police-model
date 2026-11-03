# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·T·D)
"""derive 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/derive.md §5, 공통 §A5."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import _frame as F
from . import prepview as V
from . import tasks as D
from . import typechecks as T
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import OUTDATED, TASKS_IMPLEMENTED, DeriveParams

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
ACTION = {"bench": "evaluate", "train": "train"}
OUT_TYPE = {"bench": "bench_candidates", "train": "training_jsonl"}


def validate(raw: dict[str, Any]) -> tuple[DeriveParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        return DeriveParams.model_validate(raw), f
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


def load(p: DeriveParams, out: Path) -> tuple[F.Input, F.Input]:
    s = p.limit is not None
    clean = F.load_input(
        out, "clean", p.clean.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=s
    )
    reg = F.load_input(
        out, "registry", p.registry.model_dump(), expect_type="id_registry", consumer_is_sample=s
    )
    return clean, reg


def input_docs(p: DeriveParams, out: Path, clean: F.Input, command: str) -> list[dict[str, Any]]:
    marks = None
    if p.marks is not None:
        marks_input = F.load_input(
            out,
            "marks",
            p.marks.model_dump(),
            expect_type="clean_marks",
            consumer_is_sample=p.limit is not None,
        )
        marks = V.Marks.read(marks_input.dir)
    V.require_marks(clean.manifest, marks, clean.content_id)
    if marks is None:
        return D.read_docs(clean.dir)
    return list(V.documents(clean.dir, clean.content_id, marks, train=command == "train"))


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw)
    if p is None:
        return f
    bad = [t for t in p.tasks if t not in TASKS_IMPLEMENTED]
    if bad:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"tasks = {', '.join(bad)} 은 이 판에서 구현되지 않았습니다(구현된 값: {', '.join(TASKS_IMPLEMENTED)} — 조문 cloze·주문 결론·참조조문은 뒤의 판)",
            )
        )
    nopolicy = [t for t in p.tasks if t in TASKS_IMPLEMENTED and t not in D.TITLE_POLICY]
    if nopolicy:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"tasks = {', '.join(nopolicy)} 은 제목 정책 표(TITLE_POLICY)에 행이 없어 만들 수 없습니다(판 2 — 과제를 더할 때 정책을 함께 정해야 합니다)",
            )
        )
    try:
        clean, reg = load(p, Path(out))
    except F.Fail as e:
        return f + e.findings
    for inp in (clean, reg):
        f += T.findings(
            inp.manifest["type"],
            inp.dir,
            out=Path(out),
            error="input_invalid",
            item="inputs.boundary_recheck",
        )
    try:
        input_docs(p, Path(out), clean, command)
    except F.Fail as e:
        f.extend(e.findings)
    except (ValueError, OSError, KeyError, TypeError) as e:
        f.append(F.Finding("inputs.boundary_recheck", "input_invalid", str(e)))
    pc = {
        x["content_id"] for x in clean.manifest.get("parents") or [] if x.get("role") == "registry"
    }
    if reg.content_id not in pc:
        f.append(
            F.Finding(
                "inputs.registry_same",
                "input_invalid",
                f"정제 문서 {clean.ref} 를 만들 때의 보존 ID 판 {sorted(pc)} ≠ 이 실행의 registry {reg.content_id}",
            )
        )
    for why in F.revoked_problems(
        Path(out), [clean.content_id, reg.content_id] + ([p.marks.content_id] if p.marks else [])
    ):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(clean, ACTION[command])
    if why:
        f.append(F.Finding(f"rights.{ACTION[command]}_allowed", "rights_action_denied", why))
    why = F.output_writable_problem(Path(out))
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def title_policy_problems(
    rows: list[dict[str, Any]], command: str, meas: dict[str, Any]
) -> list[str]:
    """`derive.title_policy` — 줄마다 과제의 제목 정책(`TITLE_POLICY`)과 대조하고, measure `derive.titles` 가 줄과 같은지 본다.

    required = 모든 줄에 비지 않은 문자열 title(후보 `title`, 학습 `meta.qa.title`)이고 질문에 그 글이 들어 있음.
    none = 키 없음. 표에 없는 과제는 실패."""
    out: list[str] = []
    seen: dict[str, dict[str, int]] = {}
    for r in rows:
        task = str(r.get("task") if command == "bench" else r.get("task_name"))
        pol = D.TITLE_POLICY.get(task)
        if pol is None:
            out.append(f"{r.get('id')!r}: 과제 {task!r} 가 제목 정책 표에 없음")
            continue
        if command == "bench":
            holder: dict[str, Any] = r
            q = str((r.get("prompt") or {}).get("question", ""))
        else:
            holder = (r.get("meta") or {}).get("qa") or {}
            q = str(holder.get("question", ""))
        has = "title" in holder
        t = holder.get("title")
        c = seen.setdefault(task, {"with_title": 0, "without_title": 0})
        c["with_title" if has else "without_title"] += 1
        if pol == "required":
            if not (isinstance(t, str) and t.strip()):
                out.append(f"{r.get('id')!r}: 정책 required 인데 title 이 없거나 비어 있음")
            elif t not in q:
                out.append(
                    f"{r.get('id')!r}: title {t!r} 가 질문에 들어 있지 않음(질문과 따로 짓지 않음)"
                )
        elif has:
            out.append(f"{r.get('id')!r}: 정책 none 인 과제 {task!r} 에 title 이 있음")
    got = meas.get("derive.titles")
    if not isinstance(got, dict):
        out.append("measure derive.titles 가 없음")
        return out
    for task, v in got.items():
        pol = D.TITLE_POLICY.get(task)
        if not isinstance(v, dict) or pol is None or v.get("policy") != pol:
            out.append(f"derive.titles[{task}] 의 policy 가 표({pol!r})와 다름: {v!r}")
            continue
        if pol == "required" and v.get("without_title") != 0:
            out.append(
                f"derive.titles[{task}]: required 인데 without_title = {v.get('without_title')}"
            )
        want = seen.get(task, {"with_title": 0, "without_title": 0})
        if (v.get("with_title"), v.get("without_title")) != (
            want["with_title"],
            want["without_title"],
        ):
            out.append(f"derive.titles[{task}] = {v!r} 가 산출 줄에서 센 값 {want!r} 와 다름")
    for task in seen:
        if task not in got:
            out.append(f"과제 {task!r} 의 줄이 있는데 derive.titles 에 키가 없음")
    return out


def post(
    d: Path,
    out: Path,
    command: str,
    clean: F.Input,
    reg: F.Input,
    p: DeriveParams,
    units: list[dict[str, Any]],
    docs: list[dict[str, Any]],
    input_is_sample: bool,
) -> list[F.Finding]:
    typ = OUT_TYPE[command]
    given = {"id_registry": [reg.dir], "clean_text_jsonl": [clean.dir]}
    f = [
        F.Finding(k, "postcheck_failed", "; ".join(v))
        for k, v in T.check(typ, d, out=out, parents=given).items()
    ]
    sub = "items" if command == "bench" else "records"
    got = list(F.iter_shards(Path(d) / sub))
    again = D.derive(docs, units, command, p, input_is_sample=input_is_sample).rows
    if got != again:
        f.append(
            F.Finding(
                "derive.rederive",
                "postcheck_failed",
                "입력에서 다시 지은 문항·보기 순서가 산출과 다릅니다",
            )
        )
    meas = F.read_json(Path(d) / M.MEASURES_NAME)
    for x in title_policy_problems(got, command, meas):
        f.append(F.Finding("derive.title_policy", "postcheck_failed", x))
    if command == "bench":
        for x in T.check_units_registered(got, units):
            f.append(F.Finding("derive.only_registered", "postcheck_failed", x))
    for x in F.ledger_closure_problems(meas.get("derive.ledger")):
        f.append(F.Finding("derive.ledger_closure", "postcheck_failed", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("derive.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사."""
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
    p = DeriveParams.model_validate(body["params"])
    command = str(body["command"])
    clean = F.load_input(
        out, "clean", p.clean.model_dump(), expect_type="clean_text_jsonl", consumer_is_sample=True
    )
    reg = F.load_input(
        out, "registry", p.registry.model_dump(), expect_type="id_registry", consumer_is_sample=True
    )
    units = list(F.iter_shards(reg.dir / "units"))
    is_sample = M.is_sample_artifact(clean.manifest, clean.dir)
    return post(
        d, out, command, clean, reg, p, units, input_docs(p, out, clean, command), is_sample
    )
