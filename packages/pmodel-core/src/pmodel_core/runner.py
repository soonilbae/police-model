# SPDX-License-Identifier: Apache-2.0
"""단계 실행·상태·다음 할 일·사람 결정(spine.md §5.4·§5.5·§5.11) — 루프·자동 재실행·하위 단계 연쇄 없음(D2-0043·0048).
attempt·도구 status.json·장부에서 매번 계산(상태 파일을 더 두지 않음). 같은 명령 두 번: 살아 있으면 already_running · 같은 run_key 로
끝났으면 재사용(판정·승격만 마저) · 아니면 재개/새로. 낡음은 그 단계 자신의 입력에서만(하류로 번지지 않음 — v1 STALE 전파 금지)."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import access, config, decisions, executor, gates, outdated, registry, resolver, sealed
from . import recipe as rp
from .errors import PmodelError, Problem, ProblemsMixin
from .manifest import MEASURES_NAME, ManifestError, read_manifest, validate_manifest
from .recipe import RecipeBundle, RecipeError, RunPlan, plan_stage, run_key
from .spec import TOOL_DEFECT, nm, tx

RUNS, DEV_RUNS = "_runs", "_dev_runs"
STATES = ("running", "failed", "blocked", "decision", "awaiting_approval", "stale", "ready", "done", "off")   # 나쁜 쪽이 앞
STATE_KO = dict(zip(STATES, ("실행 중", "실패", "막힘", "결정 대기", "사람 승인 대기", "낡음", "실행 가능", "끝남", "꺼짐"), strict=True))
#: 낡음 이유 표시 순서 — 상류(입력)부터 → 권리·파라미터 → 코드 판(`stale_whys`). 판정(낡음 여부·run_key)과 무관한 표시 규칙
STALE_WHY = (("inputs", "상류 판 변경"), ("rights", "권리 변경"), ("params", "설정 변경"),
             ("source_digest", "코드 판 변경"), ("tool_version", "도구 판 변경"), ("contract_version", "도구 판 변경"))
_CODE_KEYS = ("source_digest", "tool_version", "contract_version")
_PROTO = re.compile(r"^단계 (\S+) 의 실행 (\S+) — 도구 (\S+)(.*)$")
_CAUGHT = (sealed.SealedRefused, executor.ExecutorUnavailable, executor.AlreadyRunning)
GLOBAL_CODES = ("registry_invalid", "decision_invalid", "environment", "run_record_invalid")     # 단계에 가두지 않음(§5.11.4)


class RunFailedError(ProblemsMixin, PmodelError):
    """`tool_protocol_missing` 등 — 도구를 띄우기 전에 멈춤."""


@dataclass
class StageResult:
    stage: str
    state: str = ""
    runs: list[dict] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    alerts: list[Problem] = field(default_factory=list)
    next: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    pilot: dict = field(default_factory=dict)             # `next` 가 표본으로 돌릴 인자 {run_ids, sample|limit} — 표본 전용 단계·승인 대기(--json 에 싣지 않음)
    gap: list[Problem] = field(default_factory=list)      # 승인 대기 run 의 human_input_needed(§5.18.5)


StageStatus = StageResult
_json = executor.read_record


@dataclass
class DecideItem:
    id: str
    kind: str
    stage: str | None
    target: str
    reason: str
    choices: tuple[str, ...]
    refs: dict = field(default_factory=dict)
    as_dict = asdict


def _event(attempt: Path, plan: RunPlan, event: str, level: str = "info", **fields: Any) -> None:
    with open(Path(attempt) / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now(UTC).isoformat(timespec="seconds"), "run_id": plan.run_id, "tool": plan.tool, "step": plan.stage,
                            "level": level, "event": event, "fields": fields}, ensure_ascii=False, sort_keys=True, default=str) + "\n")


def run_dir(bundle: RecipeBundle, stage: str, run_id: str) -> Path:
    return bundle.settings.output_dir / RUNS / stage / run_id


def _outputs(bundle: RecipeBundle, status: dict | None, roles: list[str]) -> dict[str, Path] | None:
    """status.json 의 역할 → 산출물 디렉터리(끝 세 조각으로만 읽음 — 절대경로·원격 루트와 무관). manifest 가 하나라도 없으면 None."""
    out = {r: bundle.settings.output_dir.joinpath(*Path(v).parts[-3:]) for r in roles
           if isinstance(v := (status or {}).get(r), str) and len(Path(v).parts) >= 3}
    try:
        ok = (status or {}).get("state") == "completed" and len(out) == len(roles) and all(read_manifest(d) for d in out.values())
    except ManifestError:
        ok = False
    return out if ok else None


_KNOB_ENV = {  # 시험 손잡이 env. 켜지면 지름길을 타지 않고 산출물 이름에 .test (E4)
    "hwp2md": ("PMODEL_HWP2MD_BREAK", "PMODEL_HWP2MD_CRASH_AFTER"),
    "pdf2md": ("PMODEL_PDF2MD_BREAK", "PMODEL_PDF2MD_CRASH_AFTER"),
    "prep": ("PMODEL_PREP_BREAK",), "mix": ("PMODEL_MIX_BREAK",), "cpt": ("PMODEL_CPT_BREAK",),
    "eval": ("PMODEL_EVAL_BREAK", "PMODEL_EVAL_ENGINE"), "derive": ("PMODEL_DERIVE_BREAK",),
    "pbench": ("PMODEL_PBENCH_BREAK",), "ckpt": ("PMODEL_CKPT_BREAK",), "ingest": ("PMODEL_INGEST_BREAK",),
}


def knob_env(tool: str) -> dict[str, str]:
    """이 프로세스에 켜진 그 도구의 시험 손잡이. 빈 값·0 은 꺼짐."""
    return {k: v for k in _KNOB_ENV.get(tool, ()) if (v := os.environ.get(k)) and v != "0"}


def test_variant(name: str) -> str:
    """산출물 이름에 갈래 .test 하나(이미 있으면 그대로). 이름 문법은 규칙 판 4 그대로."""
    return name if name.endswith(".test") else f"{name}.test"


def blocked_reuse(outs: dict[str, Path]) -> bool:
    """시험 손잡이 산출물은 재사용 대상이 아님 — measures 표지 또는 이름 갈래 .test."""
    for d in outs.values():
        if len(d.parts) >= 2 and d.parts[-2].endswith(".test") or config.test_knobs_of(d) is not None:
            return True
    return False


def completed_outputs(bundle: RecipeBundle, stage: str, run_id: str, *, sample: bool = False, taint: bool = False) -> dict[str, Path] | None:
    """이 run 의 끝난 산출물(§5.11.5, D2-0152) — 마지막 전체 attempt 가 공용 완료 판정(attempt_complete)을 통과하면 그 status.json 의
    역할 → 디렉터리. 전체 attempt 가 없으면 도구 단독 실행 규칙(completed + 산출 경로마다 manifest 유효 — executor 의 같은 검사). 그 밖 None."""
    rd = run_dir(bundle, stage, run_id)
    full = _kin(executor.Executor.detect(rd), sample)       # sample = 표본 판(status.sample.json) — 같은 공용 판정
    if sample and not full:
        return None
    if full and not executor.attempt_complete(bundle.settings.output_dir, full[-1].dir):
        return None
    roles = list(next((r.get("outputs") or {} for r in bundle.stage(stage)["runs"] if r["id"] == run_id), {}))
    outs = _outputs(bundle, _json(rd / ("status.sample.json" if sample else "status.json")), roles)
    if outs is not None and not taint and blocked_reuse(outs):      # taint=True 는 시험 손잡이 산출물도 돌려줌(status 가 「재사용 안 함」을 알리는 용도)
        return None
    return outs if outs is not None and (full or all(executor._is_full_valid(d) for d in outs.values())) else None


def _trap(e: PmodelError) -> list[Problem]:
    """§5.11.4 단계에 가두기 — 문제 목록이 없거나 전역 문제(장부·실행 기록·기계)면 다시 올린다(그 코드로 명령 전체가 끝남)."""
    if not (probs := list(getattr(e, "problems", None) or [])) or any(p.code in GLOBAL_CODES for p in probs):
        raise e
    return probs


def _kin(det: executor.Detected, sample: bool) -> list[executor.AttemptInfo]:
    """같은 종류(표본/전체) attempt — precheck-only 는 없는 것으로 친다(D2-0145 ②)."""
    return [a for a in det.attempts if a.plan and not a.plan.get("precheck_only") and executor.is_sample_plan(a.plan) == sample]


def _measures(d: Path) -> dict:
    return _json(d / MEASURES_NAME) or {}


def _cid(d: Path) -> str:
    return (read_manifest(d) or {}).get("content_id", "")


def _smi(plan: RunPlan) -> dict:
    """표본 사슬로 푼 입력(S1) — 실행 결과 줄에 「표본 입력」으로 보임. 없으면 키도 없음."""
    return {"sample_inputs": plan.sample_inputs} if plan.sample_inputs else {}


def _row(outs: dict[str, Path], cached: Any) -> dict:
    return {r: {"path": "/".join(d.parts[-3:]), "content_id": _cid(d), "cached": cached(r)} for r, d in outs.items()}


def item_id(kind: str, target: str, extra: str = "") -> str:
    return f"{kind}-" + hashlib.sha256(f"{kind}\0{target}\0{extra}".encode()).hexdigest()[:8]


def _decisions(bundle: RecipeBundle) -> list | None:
    try:                 # 읽지 못하면 None — 「있다고 하지 않는다」(v1 `_adr_exists`)
        return decisions.load(bundle.recipe_dir)
    except decisions.DecisionError:
        return None


def _judge(bundle: RecipeBundle, plan: RunPlan, outs: dict[str, Path], res: StageResult, *, sample: bool, only_missing: bool,
           ar: Any = None) -> None:
    """게이트 판정(기록) → 자동 승격(gate_passed) 또는 decide 목록. only_missing = 재사용 때 지금 gate_version 기록이 없는 것만."""
    cfg, out = bundle.config, bundle.settings.output_dir
    blocking = [g for g in gates.active_for(bundle.gates, plan.stage, config=cfg) if g.blocking]
    evals = registry.read(out, "gate_evals")
    for role, d in outs.items():
        cid, ids, bad = _cid(d), [], []
        for g in gates.active_for(bundle.gates, plan.stage, role, config=cfg):
            ver = gates.current_version(g, cfg)
            old = [e for e in evals if (e["content_id"], e["gate_id"], e["gate_version"]) == (cid, g.id, ver)]
            r = old[-1] if only_missing and old else gates.evaluate(g, _measures(d), config=cfg).as_dict()
            if r["outcome"] is None:
                continue
            ids.append(r["event_id"] if "event_id" in r else gates.record(out, d, gates.GateResult(**r)))
            if g.blocking and r["outcome"] != gates.PASS:
                bad.append((g.id, r["outcome"], r["reason"]))
        aid = item_id("approve", cid)
        if sample:
            continue
        if not blocking:
            if registry.alias_target(out, *d.parts[-3:-1], "approved") != cid:
                res.next.append(f"pmodel decide {aid}")
        elif bad:
            res.problems += [Problem("gate_failed" if v == gates.FAIL else "gate_indeterminate", f"{plan.run_id}.{role}: 판정 기준 {gid} "
                                     f"{'미달' if v == gates.FAIL else '판단 불가'} — {why}", str(d), f"pmodel decide {aid}") for gid, v, why in bad]
        elif registry.alias_target(out, *d.parts[-3:-1], "gate_passed") != cid:
            try:
                registry.promote(out, artifact_dir=d, alias="gate_passed", scope=None, outcome=gates.PASS, gate_eval_ids=ids,
                                 decision_id=None, actor="run", recipe_dir=bundle.recipe_dir, stage=plan.stage,
                                 gate_versions={g.id: gates.current_version(g, cfg) for g in blocking if g.role == role},
                                 carries_rights={p.role: p.carries_rights for p in bundle.tools[plan.tool].produce(role).parents},
                                 accept_risk=ar if ar is not None and "promote" in (ar.refs.get("actions") or ()) else None)
            except registry.PromotionRefused as e:
                res.problems += [Problem(p.code, p.message, p.where, f"pmodel decide {aid}") for p in e.problems]


def _env(bundle: RecipeBundle, plan: RunPlan, token: str | None) -> dict[str, str]:
    """spine 이 더하는 env: 오프라인(compute.offline — 네트워크 단계 **와** 그 명령의 network 선언이 둘 다 있을 때만 뺌)·PYTHONPATH 앞에 도구 src·찾은 루트·봉인 토큰."""
    comp, s = bundle.config.get("compute") or {}, bundle.settings
    net = plan.stage in (comp.get("network_stages") or []) and (d := bundle.tools.get(plan.tool)) is not None and d.uses_network(plan.command)
    env = dict(config.OFFLINE_ENV) if comp.get("offline") is True and not net else {}
    env["PYTHONPATH"] = os.pathsep.join(x for x in (str(bundle.root / "tools" / plan.tool / "src"), os.environ.get("PYTHONPATH")) if x)
    env.update(PMODEL_OUTPUT=str(s.output_dir), PMODEL_CORPUS=str(s.corpus_dir), PMODEL_WORK=str(s.work_dir))
    return {**env, access.TOKEN_ENV: token} if token else env


def _endpoint_env(bundle: RecipeBundle, plan: RunPlan, kind: str) -> dict[str, str]:
    """펼친 모델 run(each_model — 파라미터 model.name)의 이름과 같은 `pmodel.toml [endpoints."<이름>"]` 이 있으면 env `PMODEL_ENDPOINT`(JSON, 키 값 없음)와
    인증 파일의 그 비밀 변수 하나(`key_env` 또는 gcp 의 `credentials_env` — S-G6). 기계 값이라 run_key·params·기록 어디에도 들지 않음. ssh 실행기는 env 를 원격 명령줄에 싣는다 — 키 값은 싣지 않음."""
    m = plan.params.get("model")
    if not (isinstance(m, Mapping) and isinstance(m.get("name"), str)):
        return {}
    env = config.endpoint_env(bundle.settings, m["name"], tool=plan.tool, command=plan.command, with_secret=kind == "local")
    pair = plan.params.get("paired_models")     # {모델 이름: 짝 모델 이름}(예: 교차 판정 — 사람 결정 2026-11-12) → 짝의 끝점도 PMODEL_PAIRED_ENDPOINT 로
    if isinstance(pair, Mapping) and isinstance(other := pair.get(m["name"]), str):
        env |= config.endpoint_env(bundle.settings, other, tool=plan.tool, command=plan.command, with_secret=kind == "local", env_name=config.PAIRED_ENDPOINT_ENV)
    return env


_MEASURE_KO = {"wall_seconds": "걸린 시간", "peak_rss_mb": "최대 메모리"}
_UNIT = {"wall_seconds": "초", "peak_rss_mb": "MB"}
_ALERT = re.compile(r"^알림: 전체 실행의 (\S+) = (\S+) 가 표본 외삽값 (\S+) 의 (\S+)배")


def _over(limit: tuple | None) -> str:
    e, factor, k = limit or (0, 0, "wall_seconds")
    return f"표본에서 환산한 값 {e:.3g}{_UNIT.get(k, '')}의 {factor:g}배를 넘음(배수 키 compute.extrapolation_alert_factor)"


def _wait(ex: executor.Executor, h: executor.Handle, attempt: Path, plan: RunPlan, limit: tuple | None, res: StageResult) -> dict:
    """끝날 때까지 기다림(처음엔 짧게, 곧 1초 간격). 경과가 외삽의 배수를 넘으면 한 번 알림 — 멈출지는 운영자."""
    t0, i, alerted = time.monotonic(), 0, False
    while (st := ex.status(h))["state"] == "running":
        time.sleep(min(1.0, 0.05 * 2 ** min(i, 5)))  # 지수 상한 — 긴 실행(약 17분+)에서 2**i 가 float 범위를 넘던 결함(2026-10-24 hwp2md 전체 변환)
        i += 1
        if limit is not None and not alerted and time.monotonic() - t0 > limit[0] * limit[1]:
            alerted = True
            res.alerts.append(a := Problem("extrapolation_exceeded", f"실행 {plan.run_id}: {_MEASURE_KO['wall_seconds']}(wall_seconds) "
                                           f"{time.monotonic() - t0:.3g}초(실행 중) — {_over(limit)}", str(attempt), ""))
            _event(attempt, plan, "alert", "warning", code=a.code, message=a.message)
    registry.forget_index()      # 도구(다른 프로세스)가 산출물을 새로 썼을 수 있음 — 계보 색인을 다시 걷게 함
    return st


def _stdout_failures(log: Path) -> list[dict]:
    """도구 표준 출력의 마지막 JSON 객체에서 사전 점검 항목(§5.21 ①) → [{item, error, message, recovery}](있는 칸만). `precheck`·`failures` 는
    {item, error, message} 목록이거나 {항목: [메시지…]} 표. precheck.json 을 안 남긴 도구용."""
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace")[-1_000_000:]
    except OSError:
        return []
    dec, last = json.JSONDecoder(), {}
    for m in re.finditer(r"^\{", text, re.M):
        try:
            if isinstance(obj := dec.raw_decode(text, m.start())[0], dict):
                last = obj
        except ValueError:
            continue
    got = last.get("precheck") or last.get("failures") or []
    if isinstance(got, dict):
        got = [{"item": k, "message": str(m)} for k, ms in got.items() for m in (ms if isinstance(ms, list) else [ms]) if m]
    return [f for f in got if isinstance(f, dict) and (f.get("error") or f.get("message"))]


def _failure(plan: RunPlan, decl: Any, stt: dict, rec: dict | None, where: Path, log: Path, res: StageResult, line: str, precheck: bool = False, akey: str | None = None) -> list[dict]:
    """도구가 알린 실패(status.json·precheck.json 의 failures) → 문제(§5.18.1). 항목마다 한 줄 — 문제 코드·끝 코드는 첫 항목의 오류 이름이
    tool.toml [errors] 에서 가진 class 가 정함, 고치는 법 = 그 이름의 recovery 전문(문제의 next). 이름이 선언에 없거나 기록이 없으면 도구 결함."""
    rec = rec or ({"error_type": "precheck"} if precheck and stt["rc"] == 2 else {})       # 사전 점검 끝 코드 2 = 입력·설정 문제(§A1)
    fails, et = [f for f in rec.get("failures") or [] if isinstance(f, dict)], rec.get("error_type")
    fails = fails or (_stdout_failures(log) if precheck else [])      # precheck.json 이 없으면 도구 표준 출력의 JSON 에서
    first, items = (str(fails[0].get("error") or et) if fails else et), []
    e = decl.errors.get(first) if isinstance(first, str) else None
    if e is not None or first == "precheck":
        cls = (e or {}).get("class") or ("input" if e is None else "bug")
        pre = cls in ("input", "config", "rights")      # 입력·설정·권리 → 시작 전 검사 갈래(전체 실행에서도)
        code = "input_invalid" if pre else "human_input_needed" if cls == "human" else "environment" if precheck and cls in ("environment", "resource") else "run_failed"
        rows = [(str(f.get("error") or et), str(f.get("message", "")), str(f.get("item") or ""), f) for f in fails] or [(first, f"도구가 자세한 내용을 남기지 않음(로그: {log})", "", {})]
        human = cls == "human" and akey      # 사람이 값을 적을 자리(config.local.yaml 의 설정 키)를 줄 맨 앞에 — 300자 자르기에 안 잘리게(§5.21 ③)
        rows = [(f"{plan.run_id}: " + (f"승인 값은 config.local.yaml 의 {akey} 에 적습니다 — " if human else "") + f"{n} — {m}",
                 str((decl.errors.get(n) or {}).get("recovery") or f.get("recovery") or ""), i) for n, m, i, f in rows]
        res.problems += [Problem(code, t, str(log), r, "precheck") if pre else Problem(code, t, str(where), r) for t, r, _ in rows]
        items = [{"item": i, "message": t.split(" — ", 1)[-1]} for t, _, i in rows if i]      # 항목 이름은 화면에 안 내고 --json 의 run 행(failures)에만(§5.21 ①)
        res.next.append(f"pmodel show --approval-lines {plan.stage}" if human else line)      # 고친 뒤 낼 한 줄(낸 명령 그대로) — 승인 대기는 같은 명령을 되풀이하지 않고 승인 줄 초안으로
    elif stt["state"] == "interrupted":
        res.problems.append(Problem("run_failed", f"{plan.run_id}: 도구 끝 코드 없이 멈춤(취소했거나 프로세스가 사라짐 — 끊김)", str(where), "같은 명령"))
    else:
        rc = "없음" if stt["rc"] is None else stt["rc"]
        res.problems.append(Problem("unclassified_failure", f"{plan.run_id}: 분류 안 된 실패(도구 끝 코드 {rc}, 도구가 알린 실패 이름: "
                                    f"{et if isinstance(et, str) and et else '없음'}) — 로그: {log}", str(Path(log).parent.parent), "같은 명령"))
    return items


def _fresh(rd: Path, name: str, since: Path) -> dict | None:
    """run 디렉터리의 도구 기록 — 이번 attempt(since = handle.json) 이후 쓴 것만(옛 기록을 이번 실패로 읽지 않음)."""
    f = Path(rd) / name
    return _json(f) if f.is_file() and since.is_file() and f.stat().st_mtime >= since.stat().st_mtime else None


def tool_error(decl: Any, rd: Path, name: str, since: Path) -> tuple[str, str] | None:
    """run 디렉터리의 도구 기록(status.json · precheck.json)에서 이번 attempt 이후 쓴 오류 → (이름, recovery 첫 문장). 없으면 None."""
    if not isinstance(et := (_fresh(rd, name, since) or {}).get("error_type"), str) or not et:
        return None
    return et, str((decl.errors.get(et) or {}).get("recovery", "")).split(". ")[0].rstrip(".")


def pilot_kw(bundle: RecipeBundle, stage: str, run_id: str) -> dict:
    """그 run 의 표본 옵션(§5.18.2) — 표본 수는 run 의 sample_from_config(없으면 1), 옵션은 도구가 받는 쪽(sample 먼저)."""
    n = rp.sample_count(bundle, stage, run_id)
    return {"sample": {"files": n}} if "sample" in bundle.tools[bundle.stage(stage)["tool"]].parameters else {"limit": n}


def pilot_cmd(bundle: RecipeBundle, stage: str, run_id: str) -> str:
    return f"pmodel run {stage} --run {run_id}{_sample_opt(pilot_kw(bundle, stage, run_id))}"


def _approval_key(bundle: RecipeBundle, plan: RunPlan) -> str | None:
    """그 run 의 승인 값 설정 키(config.local.yaml 에 사람이 적는 점 경로) — 도구가 `[run].approval_param` 을 선언한 run 만."""
    ap = bundle.tools[plan.tool].approval_param
    return next((r.get("params_from_config") or {} for r in bundle.stage(plan.stage)["runs"] if r["id"] == plan.run_id), {}).get(ap, ap) if ap else None


def _gap(bundle: RecipeBundle, plan: RunPlan, det: executor.Detected) -> tuple[Problem, list[str]] | None:
    """전체 실행에 사람 승인이 필요한데(tool.toml [run].approval_param) 그 값이 비었으면 (문제, 다음 명령들) — §5.18.5. 표본 실행·표본 전용 단계·
    레시피가 그 파라미터를 싣지 않은 run(도구 기본값이 정함)은 해당 없음. 값의 옳고 그름은 판정하지 않음(도구 몫)."""
    ap = bundle.tools[plan.tool].approval_param
    if not ap or plan.skipped or plan.params.get(ap, 0) is not None or executor.is_sample_plan(plan.params) or bundle.stage(plan.stage).get("sample_only"):
        return None
    key = _approval_key(bundle, plan)
    sk = _kin(det, True)
    pil = completed_outputs(bundle, plan.stage, plan.run_id, sample=True) if sk and sk[-1].plan.get("base_key") == plan.base_key else None
    # 표본 명령은 pmodel 이 띄울 수 있는 도구(`[run].protocol`)일 때만 권함 — 아니면 거부될 명령 대신 tool_protocol_missing 과 같은 안내(도구 문서 1절)
    solo = f"docs/tools/{bundle.tools[plan.tool].name}.md 1절의 단독 명령 표" if bundle.tools[plan.tool].run_protocol is None else None
    nxt = [f"pmodel show {'/'.join(d.parts[-3:])}" for d in pil.values()] if pil else [solo or pilot_cmd(bundle, plan.stage, plan.run_id)]
    return Problem("human_input_needed", f"단계 {plan.stage} 실행 {plan.run_id}: 전체 실행 승인 값이 비었음", key, nxt[0]), nxt


def pilot_alerts(bundle: RecipeBundle, plan: RunPlan, det: executor.Detected | None = None) -> list[Problem]:
    """전체 실행 전 「표본 먼저」 알림(막지 않음) — 봉인 단계·표본 옵션이 없는 도구에는 내지 않음(D2-0145 ③, 감사 I2).
    짝짓기는 base_key(입력 판을 뺀 「같은 명령·같은 설정」 — §A11 S1b)."""
    rd, decl = run_dir(bundle, plan.stage, plan.run_id), bundle.tools[plan.tool]
    sk = _kin(det or executor.Executor.detect(rd), True)
    if not {"sample", "limit"} & set(decl.parameters):     # 표본 옵션이 없는 도구(ckpt)
        return []
    if plan.sealed_tier or (bundle.stage(plan.stage).get("opens_sealed")) or (sk and sk[-1].plan.get("base_key") == plan.base_key
                                                                              and executor.attempt_complete(bundle.settings.output_dir, sk[-1].dir)):
        return []
    return [Problem("pilot_missing", f"{plan.stage}/{plan.run_id}" + (f" (--limit: {decl.limit_doc})" if decl.limit_doc else ""), str(rd),
                    pilot_cmd(bundle, plan.stage, plan.run_id))]


def _opt_for(bundle: RecipeBundle, stage: str, kw: dict) -> str:
    """그 단계 도구가 받는 표본 옵션만으로 명령 글자를(§5.21 ②) — 낸 옵션을 도구가 안 받으면 그 도구의 기본 표본 수(`pilot_kw`)로, 옵션이 없는 도구면 없음."""
    ps = bundle.tools[bundle.stage(stage)["tool"]].parameters
    asked = {k: v for k, v in kw.items() if k in ("sample", "limit") and v is not None}
    keep = {k: v for k, v in asked.items() if k in ps}
    return _sample_opt(keep or (pilot_kw(bundle, stage, bundle.stage(stage)["runs"][0]["id"]) if asked and {"sample", "limit"} & set(ps) else {}))


def _sample_opt(params: dict) -> str:
    """표본 옵션을 명령 줄 글자로(다음 명령이 표본을 이어 가게 — UX R1 [4])."""
    smp, lim = params.get("sample"), params.get("limit")
    return (f" --limit {lim}" if lim is not None else "") + (f" --sample {_sample_text(smp)}" if smp else "")


def _sample_text(smp: dict) -> str:
    """sample 파라미터 → 한 줄 `--sample` 값(files|fraction 먼저, rows 나중 — 예 files:1,rows:2000)."""
    return ",".join(f"{'rows' if k == 'rows_per_file' else k}:{smp[k]}" for k in ("files", "fraction", "rows_per_file") if k in smp)


def _sample_report(plan: RunPlan, outs: dict[str, Path], rd: Path) -> dict:
    """끝 화면용 표본·등록만 정보(공용 이름 규약 `<도구>.sample` measure·파라미터 register_only). 없으면 빈 dict."""
    rep: dict = {"register_only": True} if plan.params.get("register_only") is True else {}
    # 언어 거름으로 등록만 된 수 — 공용 이름 규약 `<도구>.records_language_register_only`: qa 산출물의 값, qa 가 없으면 text(raw 는 늘 0 이라 안 봄). null 이면 내지 않음.
    key = f"{plan.tool}.records_language_register_only"
    if (n := next((v for r in ("qa", "text") if r in outs and isinstance(v := _measures(outs[r]).get(key), int) and not isinstance(v, bool)), None)) is not None:
        rep["language_register_only"] = n
    if executor.is_sample_plan(plan.params) and (smp := plan.params.get("sample")):
        m = next((v for d in outs.values() if isinstance(v := _measures(d).get(f"{plan.tool}.sample"), dict)), None)
        rep.update(shape=_sample_text(smp), status=str(rd / "status.sample.json"), measure=m or {})
    return rep


def _execute(bundle: RecipeBundle, plan: RunPlan, res: StageResult, *, precheck_only: bool, open_sealed: str | None,
             rd: Path | None = None, ar: Any = None, again: str | None = None, rebuild_compatible: bool = False) -> None:
    out, dev, decl = bundle.settings.output_dir, rd is not None, bundle.tools[plan.tool]
    rd = rd or run_dir(bundle, plan.stage, plan.run_id)
    sample = executor.is_sample_plan(plan.params)
    sname = "status.sample.json" if sample else "status.json"
    with executor.run_lock(rd):
        det = executor.Executor.detect(rd)
        if (run := det.running) is not None:
            raise executor.AlreadyRunning(Problem("already_running", f"{plan.stage}/{plan.run_id} — 실행 중(시도 {run.n})",
                                                  str(run.dir), f"기다리거나 `pmodel run {plan.stage} --cancel`"))
        kin = _kin(det, sample)
        same = [a for a in kin if a.plan.get("run_key") == plan.run_key]
        last = same[-1] if same else None
        done = bool(same) and kin[-1] is last and executor.attempt_complete(out, last.dir)
        outs = _outputs(bundle, _json(rd / sname), list(plan.outputs)) if done else None
        if outs is not None and blocked_reuse(outs):
            outs = None          # 시험 산출물은 끝났어도 재사용하지 않음(done 은 그대로라 resume 가 안 켜짐)
        # 지름길: 같은 run_key 의 마지막 attempt 가 완료일 때만. 원천 run 은 제외. 엔진 도구·시험 손잡이는 예외(E2·E4).
        if outs is not None and plan.source_review is None and not precheck_only and not decl.external_engine and not knob_env(plan.tool):
            _judge(bundle, plan, outs, res, sample=sample, only_missing=True, ar=ar)
            _event(last.dir, plan, "rejudged")
            res.runs.append({"run_id": plan.run_id, "state": "reused", "attempt": last.n, "resumed": False, **_smi(plan),
                             "outputs": _row(outs, lambda r: True)})
            return
        # kin 이 있는 _already_done 은 호환 완료뿐. 명시 재생성도 단독 완료·같은 키 재사용은 유지한다.
        if not (dev or sample or precheck_only) and (fin := _already_done(bundle, plan, kin)) is not None and not (rebuild_compatible and kin):
            res.runs.append({"run_id": plan.run_id, "state": "already_done", "note": fin[0], "outputs": _row(fin[1], lambda r: True)})
            return
        gap = None if dev else _gap(bundle, plan, det)
        if gap and not precheck_only:      # 사람 승인 값이 비었음 — 도구를 띄우지 않음(§5.18.5, 사전 점검은 도구가 승인 값까지 봄)
            res.problems.append(gap[0])
            res.next += gap[1]
            return
        if decl.run_protocol is None:
            raise RunFailedError(Problem("tool_protocol_missing", f"단계 {plan.stage} 의 실행 {plan.run_id} — 도구 {decl.name}",
                                         f"docs/tools/{decl.name}.md 1절", ""))
        resume, token = last is not None and not done, None
        if plan.sealed_tier is not None:    # 시작 전 검사는 검사만(토큰 없음 — D2-0145 ②). 이미 연 봉인은 issue 가 먼저 한 길(끝 8)
            st = (bundle.recipe.get("stages") or {}).get(plan.stage) or {}
            token = sealed.issue(out, bundle.recipe_dir, tier=plan.sealed_tier, decision_id=open_sealed, stage=plan.stage, precheck_only=precheck_only,
                                 suite_content_ids=_suites(plan), run_key=plan.run_key, opens_sealed=st.get("opens_sealed"), run_dir=rd)
        ex = executor.choose_for(bundle, plan.stage, decl, plan.params)     # 실행 이미지 = engine 파라미터가 고른 [engines.<값>].image, 없으면 [tool].image
        env = {**_env(bundle, plan, token), **_endpoint_env(bundle, plan, ex.kind)}     # 인증 파일이 없으면 attempt 를 만들기 전에 멈춤
        py, a = ex.interpreter(), executor.new_attempt(rd)     # 인터프리터가 없으면 attempt 를 만들기 전에 멈춤(S3)
        executor.write_json_once(a / "plan.json", {
            "flow": bundle.flow.name if bundle.flow else None,
            "run_key": plan.run_key, "base_key": plan.base_key, "components": plan.components, "stage": plan.stage,
            "run_id": plan.run_id, "tool": plan.tool, "command": plan.command, "executor": ex.kind, "resume": resume,
            "sample": plan.params.get("sample"), "limit": plan.params.get("limit"), "resumed_attempt": last.n if resume else None,
            "precheck_only": precheck_only, "accept_risk": ar.id if ar is not None else None, "sample_inputs": plan.sample_inputs})
        recipe_path = bundle.recipe_dir / "recipe.yaml"
        executor.write_json_once(a / "params.json", {
            "bundle_version": 1, "params": plan.params, **({"source_review": plan.source_review} if plan.source_review else {}),
            "origin": plan.origin, "recipe": {"path": str(recipe_path), "sha256": hashlib.sha256(recipe_path.read_bytes()).hexdigest()},
            "outputs": {r: test_variant(n) for r, n in plan.outputs.items()} if knob_env(plan.tool) else plan.outputs,
            "stage": plan.stage, "run_id": plan.run_id})
        _event(a, plan, "plan", run_key=plan.run_key, resume=resume, **({"sample_inputs": plan.sample_inputs} if plan.sample_inputs else {}))
        if token:
            _event(a, plan, "token_issued", tier=plan.sealed_tier)
        res.alerts += [] if sample or dev else [x for x in pilot_alerts(bundle, plan, det) if x not in res.alerts]   # 사전 점검도 실행 전 화면(§5.11.6 ⑥)
        argv = [py, "-m", (decl.entry or "").split(":")[0].split(".")[0], plan.command, "--params", str(a / "params.json"),
                "--out", str(out), "--run-dir", str(rd), "--corpus-dir", str(bundle.settings.corpus_dir)]
        h = ex.submit(executor.Job(argv + ["--precheck-only"] * precheck_only, env, bundle.root, rd, a))
        _event(a, plan, "submit", executor=ex.kind)
        factor = (bundle.config.get("compute") or {}).get("extrapolation_alert_factor")
        so = None if sample or not (sk := _kin(det, True)) or not executor.attempt_complete(out, sk[-1].dir) else _outputs(
            bundle, _json(rd / "status.sample.json"), list(plan.outputs))
        smp = {k: v for d in (so or {}).values() for k, v in _measures(d).items()} or None
        wall = ((smp or {}).get(f"{plan.tool}.extrapolated_full") or {}).get("wall_seconds")
        stt = _wait(ex, h, a, plan, (wall, factor, "wall_seconds") if not precheck_only and all(isinstance(x, (int, float)) for x in (factor, wall)) and wall > 0
                    else None, res)      # 사전 점검은 외삽 한계를 걸지 않음(§5.18.2)
        _event(a, plan, "finished", rc=stt["rc"], state=stt["state"])
        if token:
            sealed.consume_report(out, access.token_hash(token))
        for role, tier in plan.input_tiers.items():   # easy·main 조회 1회(시작 전 검사는 세지 않음)
            if tier in ("easy", "main") and not precheck_only:
                sealed.record_query(out, tier=tier, suite_content_id=plan.inputs[role], run_key=plan.run_key, stage=plan.stage, run_id=plan.run_id)
        res.runs.append(info := {"run_id": plan.run_id, "attempt": int(a.name[-3:]), "resumed": resume, "state": "failed", "outputs": {}, **_smi(plan)})
        line = f"{again}{_sample_opt(plan.params)}{' --precheck-only' * precheck_only}" if again else "같은 명령"      # 고친 뒤 낼 줄 — 낸 옵션 그대로
        if precheck_only:      # 끝 코드 0 → 0, 그 밖 → 도구의 precheck.json(§A1)이 갈래를 정함
            info["state"] = "precheck_ok" if stt["rc"] == 0 else "precheck_failed"
            if stt["rc"] != 0:
                if fl := _failure(plan, decl, stt, _fresh(rd, "precheck.json", a / "handle.json"), rd, ex.log_path(h), res, line, True, _approval_key(bundle, plan)):
                    info["failures"] = fl
            else:
                res.next += gap[1] if gap else [f"{again or 'pmodel run ' + plan.stage}{_sample_opt(plan.params)}  # 시작 전 검사 통과 — --precheck-only 없이"]
            return
        fresh = (rd / sname).is_file() and (rd / sname).stat().st_mtime >= (a / "handle.json").stat().st_mtime
        status = _json(rd / sname) if fresh else None      # 앞 attempt 가 쓴 것은 이번 실행의 결과가 아님
        if stt["rc"] != 0 or status is None or status.get("state") != "completed":
            if fl := _failure(plan, decl, stt, status, rd / sname, ex.log_path(h), res, line, akey=_approval_key(bundle, plan)):
                info["failures"] = fl
            return
        outs = _outputs(bundle, status, decl.roles_for(plan.params, command=plan.command))
        msgs = decl.check_produced(plan.params, [r for r in decl.roles() if r in status], command=plan.command)
        msgs += [f"{plan.run_id}.{r}: {x} — {TOOL_DEFECT}" for r, d in (outs or {}).items() for x in validate_manifest(read_manifest(d), d)]
        if msgs or outs is None:     # 완료 판정은 manifest 유무·유효성만(재해시 없음)
            res.problems += [Problem("unclassified_failure", x, str(rd), "같은 명령")
                             for x in msgs or [f"{plan.run_id}: status.json 의 산출 경로에 manifest 없음 — {TOOL_DEFECT}"]]
            return
        info.update(state="completed", outputs=_row(outs, lambda r: bool((status.get("cached") or {}).get(r))))
        _event(a, plan, "outputs", outputs=info["outputs"])
        if rep := _sample_report(plan, outs, rd):
            info["sample_report"] = rep
        if smp is not None:
            full = {k: v for d in outs.values() for k, v in _measures(d).items()}
            for m in (m for x in config.extrapolation_alerts(plan.tool, smp, full, factor=factor) if (m := _ALERT.match(x))):
                k, f, e = m[1], float(m[2]), float(m[3])
                res.alerts.append(al := Problem("extrapolation_exceeded", f"실행 {plan.run_id}: {_MEASURE_KO.get(k, k)}({k}) {f:.3g}{_UNIT.get(k, '')} — "
                                                f"{_over((e, factor, k))}", str(rd), ""))
                _event(a, plan, "alert", "warning", code=al.code, message=al.message)
        if not dev:
            _judge(bundle, plan, outs, res, sample=sample, only_missing=False, ar=ar)


def run_tool(bundle: RecipeBundle, tool: str, command: str, params: dict, source_review: dict | None, *,
             sample: dict | None, limit: int | None, precheck_only: bool) -> StageResult:
    """개발용 `pmodel tool` — `<output>/_dev_runs/<도구>.<명령>/` 에서(은퇴 점검이 세는 `_runs` 밖). 본문 params 의 art 참조는
    다시 해석하지 않고 디렉터리가 있는지만 본다. 게이트·승격 없음."""
    decl, o, where = bundle.tools.get(tool), bundle.settings.output_dir, "pmodel tool 인자"
    if decl is None or command not in decl.commands:
        raise RecipeError(Problem("tool_not_found" if decl is None else "recipe_invalid", f"도구·명령 {tool} {command} 이 이 레시피에 없음"
                                  + (f"(명령: {', '.join(decl.commands)})" if decl else ""), where, "같은 명령"))
    if old := outdated.check(params, scope=f"tool:{tool}", where="-c 파일의 params", rules=bundle.outdated_rules):
        raise outdated.OutdatedKeyError(old)
    if gone := [r["ref"] for r in resolver.art_refs(params) if not o.joinpath(*Path(r["path"]).parts[1:]).is_dir()]:
        raise RecipeError(Problem("ref_unresolved", f"입력 {gone} 이 은퇴함(디렉터리 없음)", where, "되살리거나 다시 만듦"))
    params = {**params, **rp.sample_args(decl, sample, limit)}
    comp = {"rules": 1, "stage": f"{tool}.{command}", "params": params}
    plan = RunPlan(f"{tool}.{command}", "dev", tool, command, params, dict.fromkeys(params, "params_file"), source_review,
                   {r: r for r in decl.roles_for(params, command=command)}, {}, run_key(comp), run_key(comp), comp, "local", None, None)
    res = StageResult(plan.stage)
    try:
        _execute(bundle, plan, res, precheck_only=precheck_only, open_sealed=None, rd=o / DEV_RUNS / plan.stage)
    except (RunFailedError, *_CAUGHT) as e:
        res.problems += e.problems
    return res


JOBS_POLL_S = 5.0     # --jobs 의 남은 메모리 확인 간격(실행기 고정값 — 설정에 두지 않음)


def _mem_available_gb() -> float | None:
    """`/proc/meminfo` 의 MemAvailable(GB). 읽지 못하면 None(기다리지 않음 — 못 잰 것을 「충분함」으로 치지 않고 화면 알림은 호출자)."""
    try:
        return int(next(x for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")).split()[1]) / 2**20
    except (OSError, StopIteration, ValueError):
        return None


def run_stage(bundle: RecipeBundle, stage: str, *, sample: dict | None = None, limit: int | None = None,
              run_ids: list[str] | None = None, accept_risk: Any = None, precheck_only: bool = False, yes: bool = True,
              open_sealed: str | None = None, cancel: bool = False, jobs: int = 1, rebuild_compatible: bool = False) -> StageResult:
    """그 단계 하나(하위 단계를 이어 돌리지 않음). 문제는 StageResult.problems — 첫 문제 코드가 끝 코드를 정한다."""
    res = StageResult(stage)
    if cancel:
        for rid in run_ids or [r["id"] for r in bundle.stage(stage)["runs"]]:
            if (a := executor.Executor.detect(run_dir(bundle, stage, rid)).running) is not None:
                (executor.LocalExecutor() if a.handle.kind == "local" else executor.SshExecutor(None)).cancel(a.handle)
                res.runs.append({"run_id": rid, "state": "cancelled", "attempt": a.n})
        return res
    if bundle.stage(stage).get("sample_only") and sample is None and limit is None:      # 표본 전용 단계(§5.18.2) — 표본 옵션 없는 실행은 띄우지 않음
        res.problems += [Problem("sample_not_supported", f"단계 {stage} 실행 {i} — 표본 전용 단계라 표본 옵션 없는 실행을 받지 않음", "명령 줄",
                                 pilot_cmd(bundle, stage, i), "sample_only") for i in run_ids or [r["id"] for r in bundle.stage(stage)["runs"]]]
        return res
    ids = {g.id for g in gates.active_for(bundle.gates, stage)}
    if frozen := [p for p in gates.frozen_problems(bundle.gates, config=bundle.config, decisions=_decisions(bundle))
                  if any(f'"{i}"' in p.where for i in ids)]:
        res.problems += [Problem(p.code, p.message, p.where, f"pmodel decide {item_id('frozen', p.where)}") for p in frozen]
        return res
    ar = decisions.get(bundle.recipe_dir, accept_risk) if accept_risk else None
    plans = _plans(bundle, stage, res, sample=sample, limit=limit, run_ids=run_ids, accept_risk=ar)

    def one(plan: RunPlan) -> None:
        try:
            _execute(bundle, plan, res, precheck_only=precheck_only, open_sealed=open_sealed, ar=ar, rebuild_compatible=rebuild_compatible,
                     again=f"pmodel run {stage}" + (" --rebuild-compatible" if rebuild_compatible else "") + "".join(f" --run {i}" for i in run_ids or []))
        except (RunFailedError, *_CAUGHT) as e:
            nxt = f"pmodel decide {item_id('sealed', plan.run_key, plan.sealed_tier or '')}"
            res.problems += [Problem(p.code, p.message, p.where, nxt if p.code == "sealed_decision_missing" else p.next) for p in e.problems]

    if jobs > 1 and (far := [p for p in plans if not p.skipped and p.executor != "local"]):      # 동시 실행은 local 만(spine.md §5.20 ④)
        res.problems.append(Problem("option_not_supported", f"--jobs {jobs} — 실행 {', '.join(p.run_id for p in far)} 의 실행기가 {far[0].executor}", "명령 줄", f"pmodel run {stage}"))
        return res
    pool, futs, floor = ThreadPoolExecutor(jobs) if jobs > 1 else None, [], rp.cfg_get(bundle.config, "compute.jobs_memory_floor_gb", 32)
    for plan in plans:
        res.alerts += plan.alerts
        if plan.skipped:
            res.runs.append({"run_id": plan.run_id, "state": "skipped", "note": plan.skipped})
        elif pool is None:
            one(plan)
        else:      # 자리(최대 jobs)가 나고 남은 메모리가 하한 이상이면 띄움 — 도는 run 이 없으면 기다려도 늘지 않으니 바로 띄움. 실패하면 새 run 은 띄우지 않음
            while not res.problems and (n := sum(not f.done() for f in futs)) and (n >= jobs or (_mem_available_gb() or floor) < floor):
                time.sleep(JOBS_POLL_S)
            if res.problems:
                break
            futs.append(pool.submit(one, plan))
    if pool is not None:
        pool.shutdown(wait=True)
        res.runs.sort(key=lambda r: [p.run_id for p in plans].index(r["run_id"]))      # 끝난 순서가 아니라 계획 순서로
        for f in futs:
            f.result()      # 잡지 않은 예외는 숨기지 않고 올림
    res.problems, res.alerts = merge_protocol(res.problems, stage), merge_protocol(res.alerts, stage)
    return res


def merge_protocol(probs: list[Problem], stage: str) -> list[Problem]:
    """같은 단계·같은 도구의 tool_protocol_missing 은 실행 이름을 모아 한 줄(§5.11.6 ③). 다른 문제는 그대로·순서 보존."""
    hits = {id(p): m for p in probs if p.code == "tool_protocol_missing" and (m := _PROTO.match(p.message))}
    runs: dict[str, list[str]] = {}
    for m in hits.values():
        runs.setdefault(m[3], []).append(m[2])
    out, seen = [], set()
    for p in probs:
        if (m := hits.get(id(p))) is None:
            out.append(p)
        elif m[3] not in seen:
            seen.add(m[3])
            ids = list(dict.fromkeys(runs[m[3]]))
            out.append(replace(p, message=f"단계 {m[1]} 의 실행 {len(ids)}개({', '.join(ids)}) — 도구 {m[3]}{m[4]}"))
    return out


def _plans(bundle: RecipeBundle, stage: str, res: StageResult, **kw: Any) -> list[RunPlan]:
    """계획. 참조가 풀리지 않으면 막힘 — 다음 명령에 그 산출물을 만드는 단계(또는 결정 항목)를 적는다."""
    try:
        return plan_stage(bundle, stage, **kw)
    except resolver.UpstreamRevoked as e:
        res.problems += [Problem(p.code, p.message, p.where, f"pmodel decide {item_id('revoked', p.where, stage)} --choose accept_risk "
                                 f"--evidence {tx('screen.evidence_slot')} --by {tx('screen.by_slot')}") for p in e.problems]
    except resolver.RefError as e:
        for p in e.problems:
            r, ps = _producer(bundle, p)
            tgt = _nearest(bundle, ps, kw) if ps and (kw.get('sample') or kw.get('limit')) else ps
            nxt = p.next if ps is None else f"pmodel run {tgt}{_opt_for(bundle, tgt, kw)}"
            if r is not None and r.alias == "approved" and ps:    # 먼저 승인 — 그 이름의 승인 항목 id(없으면 만드는 단계)
                try:      # 앞 단계의 문제는 이 단계에 가두지 않고 조회만 포기(그 문제는 앞 단계 행에 나옴, §5.11.4)
                    ids = [i.id for i in pending_decisions(bundle, stages=[ps]) if i.kind == "approve"
                           and i.refs.get("path", "").startswith(f"{r.tool}/{r.name}/")]
                except PmodelError as e:
                    ids = _trap(e) and []
                nxt = f"pmodel decide {ids[-1]}" if ids else nxt
            res.problems.append(Problem(p.code, p.message, p.where, nxt))
    return []


def _model_undecided(bundle: RecipeBundle, stage: str, rid: str) -> str | None:
    """each_model 로 펼친 run 이고 등록부 항목의 repo·revision 이 비었으면 그 설정 경로 글, 아니면 None."""
    run = next((r for r in bundle.stage(stage)["runs"] if r["id"] == rid), None)
    name = ((run or {}).get("_model") or {}).get("name")
    ent = ((bundle.config.get("base_model") or {}).get("models") or {}).get(name) if name else None
    if not isinstance(ent, dict) or (ent.get("repo") and ent.get("revision")) or ent.get("kind") == "random_init":
        return None
    return f"base_model.models.{name}"


def _plans_per_run(bundle: RecipeBundle, stage: str, ss: StageResult, ids: list[str]) -> tuple[list[RunPlan], list[tuple[str, list[Problem]]]]:
    """단계 전체 계획이 처음 못 푼 입력에서 멈췄을 때 run 마다 따로 계획 → (풀린 계획들, [(막힌 run, 문제들)]). ss.problems 는 막힌 run 의 문제만 남김."""
    plans, stuck, probs = [], [], []
    for rid in ids:
        one = StageResult(stage)
        try:
            got = _plans(bundle, stage, one, sample=None, limit=None, run_ids=[rid], accept_risk=None)
        except PmodelError as e:
            got, one.problems = [], _trap(e)
        if one.problems:
            stuck.append((rid, one.problems))
            probs += [p for p in one.problems if p not in probs]
        plans += got
    ss.problems = probs
    return plans, stuck


def _producer(bundle: RecipeBundle, p: Problem) -> tuple[resolver.ArtRef | None, str | None]:
    """풀리지 않은 참조 문제 → (참조, 그 산출물을 만드는 단계). 참조를 읽지 못하면 (None, None)."""
    try:
        r = resolver.parse_ref(p.message.split(": ")[0].split(" ")[0])
        return r, rp.producer_stage(bundle, r.tool, r.name)
    except resolver.RefError:
        return None, None


def _nearest(bundle: RecipeBundle, stage: str, kw: dict, seen: frozenset = frozenset()) -> str:
    """표본 사슬의 다음 명령(§5.18.2) — 만드는 단계가 입력이 없어 막혀 있으면 실행할 수 있는 가장 가까운 앞 단계까지 거슬러 감(고리면 처음 막힌 단계에서 멈춤)."""
    try:
        rp.plan_stage(bundle, stage, sample=kw.get("sample"), limit=kw.get("limit"), run_ids=None, accept_risk=None)
    except resolver.RefError as e:
        ups = [ps for p in e.problems if (ps := _producer(bundle, p)[1]) and ps != stage and ps not in seen]
        return _nearest(bundle, ups[0], kw, seen | {stage}) if ups else stage
    except PmodelError:
        pass
    return stage


def stage_status(bundle: RecipeBundle, stage: str) -> StageResult:
    ss = StageResult(stage)
    try:      # 그 단계의 계획에서 난 문제는 그 단계에 가둔다(§5.11.4) — 나머지 단계는 끝까지
        plans = _plans(bundle, stage, ss, sample=None, limit=None, run_ids=None, accept_risk=None)
    except PmodelError as e:
        ss.problems, plans = _trap(e), []
    stuck: list[tuple[str, list[Problem]]] = []
    if not plans and ss.problems and len(ids := [r["id"] for r in bundle.stage(stage)["runs"]]) > 1:
        plans, stuck = _plans_per_run(bundle, stage, ss, ids)     # run 이 여럿(each_model 등)이면 run 마다 따로 계획 — 풀리는 run 의 상태를 가리지 않음(D2-0414)
    risked, lifts = _risked(bundle, stage)
    if ss.problems and all(p.code in ("upstream_revoked", "lineage_unverified") and p.where in lifts for p in ss.problems) \
            and set(risked) >= {r["id"] for r in bundle.stage(stage)["runs"]}:      # 위험 감수로 끝난 단계(D2-0145 ⑦)
        ss.state, ss.runs, ss.problems = "done", [{"run_id": k, "state": "done", "reason": f"끝남(위험 감수 {v})"} for k, v in risked.items()], []
        return ss
    try:
        items = pending_decisions(bundle, stages=[stage])
    except PmodelError as e:
        ss.problems, items = ss.problems + [p for p in _trap(e) if p not in ss.problems], []
    ss.problems = [replace(p, next=f"pmodel run {stage}") if p.next == "같은 명령" else p for p in ss.problems]
    states = ["blocked"] if ss.problems else []
    ss.reasons, ss.next = [p.message for p in ss.problems], list(dict.fromkeys(p.next for p in ss.problems))
    pending, chain, appr, pilots = {i.target for i in items}, [], [], []   # content_id(승인) · run id(봉인 열기)
    so = bool(bundle.stage(stage).get("sample_only"))      # 표본 전용 단계는 완료 표본 attempt 로 판정(키는 base_key — 표본 옵션을 뺀 것, §5.18.2)
    for plan in plans:
        ss.alerts += plan.alerts
        full = _kin(det := executor.Executor.detect(run_dir(bundle, stage, plan.run_id)), so)
        kk = "base_key" if so else "run_key"
        same, done = [a for a in full if a.plan.get(kk) == getattr(plan, kk)], [a for a in full[-1:] if executor.attempt_complete(bundle.settings.output_dir, a.dir)]
        gap = _gap(bundle, plan, det)
        if plan.skipped:
            st, why = "off", plan.skipped
        elif det.running is not None:
            st, why = "running", f"시도 {det.running.n} 실행 중"
        elif same and full[-1] is same[-1] and executor.attempt_complete(bundle.settings.output_dir, same[-1].dir) \
                and completed_outputs(bundle, stage, plan.run_id, sample=so) is not None:      # 끝남도 공용 판정 하나(§5.11.6 ⑧)
            st, why = "done", "끝남"
        elif same and full[-1] is same[-1] and executor.attempt_complete(bundle.settings.output_dir, same[-1].dir) and blocked_reuse(
                completed_outputs(bundle, stage, plan.run_id, sample=so, taint=True) or {}):
            st, why = "ready", "실행 가능(지난 산출물은 시험 손잡이로 만든 것이라 재사용하지 않음)"
        elif sp := _spent(bundle, plan):
            st, why = "blocked", f"막힘(봉인 이미 엶 — {sp})"
            ss.problems.append(Problem("sealed_already_opened", f"{stage}/{plan.run_id}: {why}", stage, "pmodel show access"))
        elif plan.run_id in pending:
            st, why = "decision", "봉인 시험을 열 결정 대기"
        elif same and (gone := _gone(bundle, plan)):     # 완료라 했는데 레시피 출력 역할이 빠짐 — 도구 결함(끝남으로 세지 않음)
            st, why = "failed", f"산출 역할 {', '.join(gone)} 없음 — 도구 결함"
        elif same:
            te = tool_error(bundle.tools[plan.tool], run_dir(bundle, stage, plan.run_id), "status.json", same[-1].dir / "handle.json")
            st, why = "failed", f"시도 {same[-1].n} 이 끝나지 않음(" + ("도구 끝 코드 없음 — 끊김" if same[-1].rc is None else f"도구 끝 코드 {same[-1].rc}") + ")" + (
                f" — 도구가 알린 실패 {te[0]}: {te[1]}" if te else "")
        elif not full and completed_outputs(bundle, stage, plan.run_id, sample=so):
            st, why = "done", "끝남(도구 단독 실행 — spine 실행 기록 없음)"   # 규약 전 도구(§5.0 ④)의 status.json 을 읽기만
        elif done and (cw := _compat_why(bundle.tools[plan.tool], done[-1].plan.get("components") or {}, plan.components)):
            st, why = "done", cw      # 호환 갈래(ingest.md §20.3 1단계) — 재실행 안내 없음·승인 사건·별칭 그대로. 승인 값 판정도 이미 끝난 run 이라 건너뜀
        elif gap:      # 전체 실행 승인 값이 비었음 — 완료 전체 attempt 가 없을 때만 여기까지 옴(§5.18.5)
            st, why = "awaiting_approval", f"사람 승인 대기: 전체 실행 승인 값이 비었음(설정 키 {gap[0].where}) — 표본 " + ("있음" if gap[1][0].startswith("pmodel show") else "없음")
            ss.gap.append(gap[0])
            appr += gap[1]
            pilots += [plan] if gap[1][0].startswith("pmodel run") else []     # 표본 명령을 띄울 수 있을 때만(규약 없는 도구는 안내 줄)
        elif done:
            old, new = done[-1].plan.get("components") or {}, plan.components
            st, why = "stale", "낡음: " + stale_whys(bundle.tools[plan.tool], old, new)
        else:
            st, why = "ready", "실행 가능"
        if st in ("ready", "stale") and det.attempts and (te := tool_error(bundle.tools[plan.tool], run_dir(bundle, stage, plan.run_id), "precheck.json",
                                                                          det.attempts[-1].dir / "handle.json")):
            why += f" — 지난 시작 전 검사 실패 {te[0]}: {te[1]}"       # precheck.json(§A1 · UX R1 [2])
        if st == "done" and {_cid(d) for d in (completed_outputs(bundle, stage, plan.run_id) or {}).values()} & pending:
            st, why = "decision", "결정 대기(승인)"
        pilots += [plan] if so and st in ("ready", "stale", "failed") else []
        states.append(st)
        ss.runs.append({"run_id": plan.run_id, "state": st, "reason": why})
        ss.reasons += [f"{plan.run_id}: {why}"] if st != "done" else []
        chain += _sample_chain(bundle, plan, det, ss)
    undecided = [rid for rid, _ in stuck if _model_undecided(bundle, stage, rid)]
    for rid, ps in stuck:
        why = f"막힘: 모델 미정({_model_undecided(bundle, stage, rid)})" if rid in undecided else f"막힘: {ps[0].message}"
        ss.runs.append({"run_id": rid, "state": "blocked", "reason": why})
    if stuck and (fin := [r["run_id"] for r in ss.runs if r["state"] == "done"]):
        rest = [r for r, _ in stuck if r not in undecided]
        ss.reasons.insert(0, f"끝난 실행 {len(fin)}개: {', '.join(fin)}"
                          + (f" — 모델 미정 {len(undecided)}개: {', '.join(undecided)}(등록부 repo·revision 이 비어 있음 — 정하면 fetch_models 부터)" if undecided else "")
                          + (f" — 막힌 실행 {len(rest)}개: {', '.join(rest)}(아래 이유)" if rest else ""))
        und = re.compile(r"\.(?:" + "|".join(map(re.escape, undecided)) + r")(?![a-z0-9-])") if undecided else None
        if und:     # 미정 자리의 「승인된 판 없음」 줄은 위 한 줄로 갈음
            ss.reasons = [x for x in ss.reasons if not und.search(x)]
            ss.problems = [p for p in ss.problems if not und.search(p.message)] or ss.problems[:1]
    ss.state = min(states, key=STATES.index) if states else "off"
    ss.alerts = merge_protocol(ss.alerts, stage)
    if pilots:      # 표본으로만 돌 수 있는 run — `next` 가 이 인자로 표본 실행을 계획(첫 run 하나)
        ss.pilot = {"run_ids": [pilots[0].run_id], **pilot_kw(bundle, stage, pilots[0].run_id)}
    ss.next += {**dict.fromkeys(("ready", "stale", "failed"), [pilot_cmd(bundle, stage, p.run_id) for p in pilots] if so else [f"pmodel run {stage}"]),
                "awaiting_approval": list(dict.fromkeys(appr)),
                "blocked": ["pmodel show access"] if any(p.code == "sealed_already_opened" for p in ss.problems) else [],
                "decision": ["pmodel decide", *(decide_line(i) for i in items)]}.get(ss.state, [])
    ss.next = list(dict.fromkeys([*ss.next, *chain]))
    return ss


#: 호환 판정에서 비교 밖인 run_key 성분 — 도구·코드 판(출력 규칙이 같다고 도구가 `[compat]` 로 보증한 범위)
_COMPAT_SKIP = ("contract_version", "tool_version", "source_digest")


def _compat_body(decl: Any, comp: dict) -> dict:
    """호환 비교에 쓰는 성분 — `_COMPAT_SKIP` 을 빼고, 표본 없는 실행이면 params 에서 표본 전용 파라미터(`[run].sample_only_params`)도 뺌.
    그 규칙(§5.18.6 E3)이 생기기 전에 끝난 전체 실행은 그 파라미터를 키 성분에 담고 있어, 출력 규칙이 같아도 params 가 달라 보이기 때문(D2-0412)."""
    body = {k: v for k, v in comp.items() if k not in _COMPAT_SKIP}
    params, sop = body.get("params"), tuple(getattr(decl, "sample_only_params", ()) or ())
    if sop and isinstance(params, dict) and all(params.get(k) is None for k in rp.SAMPLE_KEYS):
        body["params"] = {k: v for k, v in params.items() if k not in sop}
    return body


def _compat_range(decl: Any, old: dict, new: dict) -> tuple[int, int] | None:
    """도구가 `[compat]` 로 보증한 범위 안이면 (옛 계약 판, 지금 판) — 코드 차이가 용서되는 조건(성분 비교 제외). 아니면 None."""
    cf, ov, nv = getattr(decl, "compatible_from", None), old.get("contract_version"), new.get("contract_version")
    if cf is None or type(ov) is not int or type(nv) is not int or not cf <= ov <= nv:
        return None
    if (cc := getattr(decl, "compat_commands", None)) and (old.get("command") not in cc or new.get("command") not in cc):
        return None
    return ov, nv


def _is_art(v: Any) -> bool:
    return isinstance(v, dict) and "content_id" in v or isinstance(v, list) and bool(v) and all(isinstance(x, dict) and "content_id" in x for x in v)


def _short_id(cid: Any) -> str:
    return str(cid).split(":")[-1][:8] if cid else "없음"


def stale_whys(decl: Any, old: dict, new: dict) -> str:
    """낡음 이유 — 바뀐 것을 **모두** 상류(입력 산출·모델)→권리·파라미터→코드 판 순으로 「; 」로 이음. 호환 선언(`_compat_range`)으로 용서되는 코드 차이는
    「(호환)」 표지(원인 아님 — 다른 이유가 따로 있음). 표시만 — 낡음 판정·run_key 는 건드리지 않음(ux 2026-11-30, 감사 SM1·SM14)."""
    forgiven = _compat_range(decl, old, new) is not None
    parts: list[str] = []
    inputs_differ = old.get("inputs") != new.get("inputs")
    for k, ko in STALE_WHY:
        if k == "rights":
            same = (old.get("params") or {}).get(k) == (new.get("params") or {}).get(k)
        elif k == "params":     # 권리는 따로 말하고, 입력 산출 참조(content_id 를 담은 값)는 상류 판 변경이 이미 말하므로 뺌
            skip = {"rights"} | {x for x in set(old.get(k) or {}) | set(new.get(k) or {}) if inputs_differ and (
                _is_art((old.get(k) or {}).get(x)) or _is_art((new.get(k) or {}).get(x)))}
            same = {x: v for x, v in (old.get(k) or {}).items() if x not in skip} == {x: v for x, v in (new.get(k) or {}).items() if x not in skip}
        else:
            same = old.get(k) == new.get(k)
        if same:
            continue
        if k == "inputs":
            oi, ni = old.get(k) or {}, new.get(k) or {}
            ks = sorted(x for x in set(oi) | set(ni) if oi.get(x) != ni.get(x))
            ko += "(입력 " + ", ".join(f"{x} {_short_id(oi.get(x))}→{_short_id(ni.get(x))}" for x in ks[:3]) + (f" 외 {len(ks) - 3}개" if len(ks) > 3 else "") + ")"
        elif k in _CODE_KEYS and forgiven:
            ko += "(호환)"
        if ko not in parts:
            parts.append(ko)
    return "; ".join(parts) or "설정 변경"


def _compat_why(decl: Any, old: dict, new: dict) -> str | None:
    """옛 완료 attempt 가 「호환」이면 상태 이유 글, 아니면 None. 호환 = 도구가 `[compat].compatible_from` 을 적었고, 옛 attempt 의 계약 판이
    compatible_from 이상·지금 판 이하이며, `_COMPAT_SKIP` 밖의 성분(params·inputs·rights·명령…)이 모두 같음. 2단계(재사용)는 하지 않음.
    `[compat].commands` 가 있으면 옛·새 성분의 명령이 모두 그 목록 안일 때만(D2-0422 — 한 명령의 출력 규칙만 바뀐 판에서 나머지 명령의 산출을 호환으로 둠)."""
    if (rng := _compat_range(decl, old, new)) is None:
        return None
    ov, nv = rng
    if _compat_body(decl, old) != _compat_body(decl, new):
        return None
    return f"끝남(호환 — 계약 판 {ov} 산출물, 지금 판 {nv} 와 같은 출력 규칙)"


def _already_done(bundle: RecipeBundle, plan: RunPlan, kin: list) -> tuple[str, dict[str, Path]] | None:
    """`done` 인데 run_key 가 다른 둘(단독 실행 산출물·호환)은 다시 띄우지 않음(전량 재등록 방지, §5.20 ②) → (이유, 산출물) 또는 None."""
    last = kin[-1] if kin else None
    why = "끝남(도구 단독 실행 — spine 실행 기록 없음)" if last is None else _compat_why(bundle.tools[plan.tool], last.plan.get("components") or {}, plan.components) \
        if executor.attempt_complete(bundle.settings.output_dir, last.dir) and last.plan.get("run_key") != plan.run_key else None
    return (why, outs) if why and (outs := completed_outputs(bundle, plan.stage, plan.run_id)) else None


def approval_lines(bundle: RecipeBundle, stage: str) -> list[dict]:
    """`show --approval-lines`(§5.20 ③, 쓰기 없음): 승인 대기 run 마다 설정 키·최근 완성 표본의 첫 산출물 id 12자·실질 전체 표본 여부(승인 근거 안 됨)."""
    waiting = [r["run_id"] for r in stage_status(bundle, stage).runs if r["state"] == "awaiting_approval"]
    out = []
    for p in plan_stage(bundle, stage, sample=None, limit=None, run_ids=waiting, accept_risk=None) if waiting else ():
        if (gap := _gap(bundle, p, executor.Executor.detect(run_dir(bundle, stage, p.run_id)))) is None:
            continue
        ent: dict = {"run_id": p.run_id, "key": gap[0].where, "next": gap[1][0]}
        if gap[1][0].startswith("pmodel show") and (so := completed_outputs(bundle, stage, p.run_id, sample=True)):
            d = next(iter(so.values()))
            m = _measures(d).get(f"{p.tool}.sample") or {}
            ent = {**ent, "sample": d.name, "not_basis": m.get("files_sampled") is not None and m.get("files_sampled") == m.get("files_located") and not m.get("records_unread")}
        elif p.run_id not in {r["id"] for r in bundle.stage(stage)["runs"] if r.get("sample_from_config")}:
            ent["next"] = f"pmodel run {stage} --run {p.run_id} --sample <권장 꼴 — tools/{p.tool}/README.md 의 표본 표 참조>"      # 표본 수를 모르면 files:1 로 짐작하지 않음(파일 하나인 원천은 그것이 전체 표본)
        out.append(ent)
    return out


def _sample_chain(bundle: RecipeBundle, plan: RunPlan, det: executor.Detected, ss: StageResult) -> list[str]:
    """이 run 의 마지막 완료 표본 판(있으면 이유 줄에 「표본 판 있음」)과 표본 사슬의 다음 명령 — 그 산출물을 소비하는 단계에 같은 표본 옵션(UX R1 [5])."""
    if not (so := completed_outputs(bundle, plan.stage, plan.run_id, sample=True)):
        return []
    opt = _sample_opt(_kin(det, True)[-1].plan)
    ss.reasons.append(f"{plan.run_id}: 표본 판 있음({', '.join('/'.join(d.parts[-3:]) for d in so.values())}{opt})")
    refs = tuple(f"art://{plan.tool}/{n}@" for n in plan.outputs.values())
    return [f"pmodel run {s}{_opt_for(bundle, s, _kin(det, True)[-1].plan)}" for s, st in (bundle.recipe.get("stages") or {}).items() for r in st.get("runs") or []
            if any(str(v).startswith(refs) for c in (r.get("consumes") or {}).values() for v in (c if isinstance(c, list) else [c]))]


def _gone(bundle: RecipeBundle, plan: RunPlan) -> list[str]:
    """status.json 이 completed 인데 빠진 레시피 출력 역할."""
    st = _json(run_dir(bundle, plan.stage, plan.run_id) / "status.json") or {}
    return [r for r in plan.outputs if r not in st] if st.get("state") == "completed" else []


def decide_line(i: DecideItem) -> str:
    """인자를 다 채운 결정 명령 한 줄 — 근거·결정권자는 자리 글(§5.11.6 ⑤, 그대로 내면 거부)."""
    pre = f" --preregistration {i.refs['preregistration']}" if i.refs.get("preregistration") else ""
    return f"pmodel decide {i.id} --choose {i.choices[0]}{pre} --evidence {tx('screen.evidence_slot')} --by {tx('screen.by_slot')}"


def _risked(bundle: RecipeBundle, stage: str) -> tuple[dict[str, str], set[str]]:
    """위험 감수(accept-risk)로 끝난 run → 결정 id, 그 결정들이 연 철회 content_id(plan.json 의 accept_risk — 정체성 밖 기록)."""
    out, ds = {}, {d.id: d for d in _decisions(bundle) or []}
    for r in bundle.stage(stage)["runs"]:
        rd = run_dir(bundle, stage, r["id"])
        kin = _kin(executor.Executor.detect(rd), False)
        if kin and (rid := kin[-1].plan.get("accept_risk")) in ds and executor.attempt_complete(bundle.settings.output_dir, kin[-1].dir):
            out[r["id"]] = rid
    return out, {c for rid in out.values() for c in ds[rid].refs.get("content_ids") or ()}


def _suites(plan: RunPlan) -> list[str]:
    return sorted(c for r, c in plan.inputs.items() if plan.input_tiers.get(r) == plan.sealed_tier)


def _spent(bundle: RecipeBundle, plan: RunPlan) -> str | None:
    """「이미 엶」 사유 — sealed.spent 하나(issue 와 같은 판정, D2-0146 ②)."""
    return sealed.spent(bundle.settings.output_dir, tier=plan.sealed_tier, suite_content_ids=_suites(plan), run_key=plan.run_key,
                        run_dir=run_dir(bundle, plan.stage, plan.run_id)) if plan.sealed_tier else None


def all_status(bundle: RecipeBundle) -> list[StageResult]:
    return [stage_status(bundle, s) for s in bundle.stages()]


def _upstream(bundle: RecipeBundle, stage: str, seen: set | None = None) -> set[str]:
    """그 단계의 입력을 내는 단계들(거슬러 끝까지 — 레시피 consumes 참조로)."""
    seen = set() if seen is None else seen
    for r in bundle.stage(stage).get("runs") or []:
        for c in (r.get("consumes") or {}).values():
            for v in c if isinstance(c, list) else [c]:
                try:
                    ref = resolver.parse_ref(v)
                except resolver.RefError:
                    continue
                if (ps := rp.producer_stage(bundle, ref.tool, ref.name)) and ps not in seen:
                    seen.add(ps)
                    _upstream(bundle, ps, seen)
    return seen


def stage_target(bundle: RecipeBundle, stage: str) -> tuple[StageResult, dict]:
    """S7 `next --stage` — 위쪽 단계에 완료 표본 판이 있으면 표본 사슬(그 마지막 표본 옵션)로, 없으면 전체로 그 단계의 할 일 하나.
    돌려주는 dict = 표본 옵션 {sample, limit}(비면 전체). 막히면 문제의 다음 명령(만드는 단계·승인)에 같은 표본 옵션을 붙임."""
    last = sorted((a.dir.joinpath("handle.json").stat().st_mtime, a.plan) for s in _upstream(bundle, stage)
                  for r in bundle.stage(s).get("runs") or [] for a in _kin(executor.Executor.detect(run_dir(bundle, s, r["id"])), True)[-1:]
                  if completed_outputs(bundle, s, r["id"], sample=True))
    full = stage_status(bundle, stage)
    if not last or full.state == "done":      # 전체 실행이 이미 끝났으면 옛 표본 사슬로 되돌리지 않음
        return full, {}
    opt = {k: last[-1][1].get(k) for k in ("sample", "limit") if last[-1][1].get(k) is not None}
    ss, o = StageResult(stage), _sample_opt(opt)
    plans = _plans(bundle, stage, ss, run_ids=None, accept_risk=None, **{"sample": opt.get("sample"), "limit": opt.get("limit")})
    ss.next = list(dict.fromkeys(p.next for p in ss.problems))      # 표본 옵션은 _plans 가 붙임
    done = bool(plans) and all(p.skipped or completed_outputs(bundle, stage, p.run_id, sample=True) and _kin(executor.Executor.detect(
        run_dir(bundle, stage, p.run_id)), True)[-1].plan.get("base_key") == p.base_key for p in plans)
    ss.state = "blocked" if ss.problems else "done" if done else "ready"
    ss.reasons = [p.message for p in ss.problems] + ([f"표본 사슬({o.strip()}) — 이 단계의 표본 판이 이미 있음"] if done else [])
    return ss, opt


def next_stage(bundle: RecipeBundle) -> StageResult | None:
    return next((s for s in all_status(bundle) if s.state not in ("done", "off")), None)


def pending_decisions(bundle: RecipeBundle, stages: list[str] | None = None, alerts: list[Problem] | None = None) -> list[DecideItem]:
    """장부·status.json·게이트 기록에서 매번 계산(저장하지 않음). id = (종류, 대상, 사유)의 해시 — 호출마다 같다.
    alerts 를 주면 단계마다 가둔다(§5.11.4 — 찾지 못한 단계는 알림 stage_unreadable, 이미 나온 항목은 그대로), 안 주면 문제를 올린다."""
    out, cfg, o, dsl = [], bundle.config, bundle.settings.output_dir, _decisions(bundle)
    ds = dsl or []
    decided, promoted = {(d.kind, d.refs.get("content_id")) for d in ds}, {(a["content_id"], a["alias"]) for a in registry.aliases(o)}
    evals = registry.read(o, "gate_evals")
    wanted = {(m[1], m[2]) for st in (bundle.recipe.get("stages") or {}).values() for r in st.get("runs") or []
              for ref in (r.get("consumes") or {}).values() if (m := resolver._REF.match(str(ref))) and m[3] == "approved"}
    for stage in stages or bundle.stages():
        try:
            _stage_items(bundle, stage, out, ds, decided, promoted, evals, wanted)
        except PmodelError as e:
            p = _trap(e)[0]
            if alerts is None:
                raise
            alerts.append(Problem("stage_unreadable", f"{stage}: {p.message}", stage, f"pmodel status --stage {stage}"))
    for p in gates.frozen_problems(bundle.gates, config=cfg, decisions=dsl):
        gid = next((g.id for g in bundle.gates if f'"{g.id}"' in p.where), p.where)
        out.append(DecideItem(item_id("frozen", p.where), "frozen", None, gid, p.message, ("accept_change",)))
    return out


def _stage_items(bundle: RecipeBundle, stage: str, out: list[DecideItem], ds: list, decided: set, promoted: set, evals: list, wanted: set) -> None:
    """한 단계의 결정 항목을 out 에 더한다(승인·다시 적용 → 봉인 열기 → 철회 상류). 끝난 산출물 = completed_outputs 하나(D2-0152)."""
    cfg, o = bundle.config, bundle.settings.output_dir
    blocking, st = [g for g in gates.active_for(bundle.gates, stage, config=cfg) if g.blocking], bundle.stage(stage)
    for r in st["runs"]:
        for role, d in (completed_outputs(bundle, stage, r["id"]) or {}).items():
            cid, ref = _cid(d), {"path": "/".join(d.parts[-3:])}
            if ("approve", cid) in decided:
                out += [DecideItem(item_id("replay", cid), "replay", stage, cid, "승인 결정은 있는데 이 기계에 승격 없음",
                                   ("apply", "ignore"), ref)] if (cid, "approved") not in promoted else []
                continue
            if ("reject", cid) in decided or (cid, "approved") in promoted:
                continue
            vers = {g.id: gates.current_version(g, cfg) for g in blocking if g.role == role}
            bad = sorted({e["gate_id"] for e in evals if e["content_id"] == cid and vers.get(e["gate_id"]) == e["gate_version"]
                          and e["outcome"] != gates.PASS})
            if blocking and not bad and (d.parts[-3], d.parts[-2]) not in wanted:   # 하류가 @approved 를 찾으면 승인 항목을 냄
                continue
            out += [DecideItem(item_id("revoked", p.where, f"{stage}:promote"), "revoked", stage, p.where, p.message, ("accept_risk",
                    "keep_blocked"), {"content_ids": [p.where], "actions": ["promote"], "stage": stage}) for p in registry.guard(o, [cid], action="promote", accept_risk=None, stage=stage, record=False)]
            out.append(DecideItem(item_id("approve", cid), "approve", stage, cid, f"판정 기준 {', '.join(bad)} 을 통과하지 못함" if blocking
                                  else "막는 판정 기준이 없는 단계 — 승인 대기", ("approve", "reject"), ref))
    probe, lifts = StageResult(stage), _risked(bundle, stage)[1]
    for plan in _plans(bundle, stage, probe, sample=None, limit=None, run_ids=None, accept_risk=None):
        if plan.sealed_tier and not _spent(bundle, plan) and not any(d.kind == "open_sealed" and (d.refs.get("stage"),
                                                                     d.refs.get("tier")) == (stage, plan.sealed_tier) for d in ds):
            pre = _heldout_openings(ds)[-1:] if plan.sealed_tier == "final_aux" else [     # final_aux: 함께 여는 final_heldout 의 현행 열기 결정(가장 나중)
                d.id for d in ds if d.refs.get("stage") == stage and d.kind != "open_sealed"][-1:]
            multi = plan.sealed_tier == "final_aux" and len(_heldout_openings(ds)) > 1
            out.append(DecideItem(item_id("sealed", plan.run_key, plan.sealed_tier), "sealed", stage, plan.run_id,
                                  "봉인 시험을 열 결정 없음" + (f" — {nm('tier', 'final_heldout')} 열기 결정이 여럿이라 가장 나중 번호를 채움" if multi else ""),
                                  ("open",), {"tier": plan.sealed_tier, "stage": stage,
                                  "eval_suites": _suites(plan), **({"preregistration": pre[0]} if pre else {})}))
    out += [DecideItem(item_id("revoked", p.where, stage), "revoked", stage, p.where, p.message, ("accept_risk", "keep_blocked"),
                       {"content_ids": [p.where], "actions": [st.get("kind") or "resolve"], "stage": stage})
            for p in probe.problems if p.code in ("upstream_revoked", "lineage_unverified") and p.where not in lifts]


def apply_decision(bundle: RecipeBundle, item_id_: str, choice: str, *, evidence: str, approved_by: str, accept_risk: str | None = None,
                   revoke: str | None = None, reason: str | None = None, preregistration: str | None = None) -> decisions.Decision | None:
    """고른 것을 결정 장부에 쓰고 효과(승격·철회)를 낸다. 효과 없이 끝나는 선택(ignore·keep_blocked)은 None."""
    o, rd, kw = bundle.settings.output_dir, bundle.recipe_dir, {"evidence": evidence, "approved_by": approved_by}
    if revoke is not None:
        if not (cid := _cid(o.joinpath(*Path(revoke).parts[-3:]))):     # 두·세 조각이면 그 이름의 판 목록으로(§5.11.6 ④)
            parts = Path(revoke).parts
            raise RecipeError(Problem("input_invalid", f"철회할 산출물 없음: {revoke} — 받는 꼴: <도구>/<이름>/<id12>", "명령 줄",
                                      f"pmodel show {'/'.join(parts[:2])}" if len(parts) in (2, 3) else "pmodel decide --help"))
        dec = decisions.record(rd, kind="revoke", decision=reason or "철회", refs={"content_id": cid}, **kw)
        registry.revoke(o, content_id=cid, decision_id=dec.id, reason=reason or "철회", actor="decide", recipe_dir=rd)
        return dec
    it = next((i for i in pending_decisions(bundle, alerts=[]) if i.id == item_id_), None)    # 다른 단계의 문제로 이 결정을 막지 않음
    if it is None or choice not in it.choices:      # 명령 줄 입력 실수(장부 손상 아님 — D2-0157)
        near = (difflib.get_close_matches(choice, it.choices, n=1) or list(it.choices[:1])) if it else []
        raise RecipeError(Problem("input_invalid", f"없는 항목: {item_id_}" if it is None else
                                  f"항목 {item_id_} — 받지 않는 선택: {choice} — 받는 선택: {', '.join(it.choices)}", "명령 줄",
                                  f"pmodel decide {it.id} --choose {near[0]}" if it else "pmodel decide"))
    ar = decisions.get(rd, accept_risk) if accept_risk else None      # 명시한 결정만 — 장부의 옛 accept_risk 를 묵시로 쓰지 않음
    if it.kind == "approve":
        d, carry = _carry(bundle, it)     # 사전 거부 = promote 의 거부 사유 전부(쓰기 없음) — 막힌 승인을 장부에 남기지 않음(D2-0145 ⑤)
        if choice == "approve" and (revs := registry.promotion_problems(o, artifact_dir=d, alias="approved", accept_risk=ar,
                                                                        carries_rights=carry, stage=it.stage)):
            raise registry.PromotionRefused([Problem(p.code, p.message, p.where, f"pmodel decide {item_id('revoked', p.where, f'{it.stage}:promote')}"
                                                     " → 그 결정 번호로 --accept-risk" if p.code == "upstream_revoked" else p.next) for p in revs])
        dec = decisions.record(rd, kind=choice, decision=f"{choice} {it.refs.get('path')}", refs={"content_id": it.target}, **kw)
        return _promote_approved(bundle, it, dec, ar) if choice == "approve" else dec
    if it.kind == "replay":
        return _promote_approved(bundle, it, next(d for d in decisions.load(rd) if d.kind == "approve" and
                                                  d.refs.get("content_id") == it.target), ar) if choice == "apply" else None
    if it.kind == "revoked":
        return decisions.record(rd, kind="accept_risk", decision=f"철회 상류 무시 — {it.stage}", refs=it.refs, **kw) \
            if choice == "accept_risk" else None
    if it.kind == "sealed":     # 앞선 결정 번호 = 장부에 있는 결정(final_heldout, 선택) · 함께 여는 final_heldout 의 현행 열기 결정(final_aux, 필수)
        ds = decisions.load(rd)      # final_aux 의 같음 조건은 issue 와 같은 함수 하나(sealed.aux_prereg_why)
        if it.refs["tier"] == "final_aux" and (why := sealed.aux_prereg_why(ds, preregistration)):
            raise RecipeError(Problem("decision_invalid", sealed.aux_prereg_text(it.stage, preregistration, why), "명령 줄(--preregistration)",
                                      "pmodel decide", "ref"))
        if it.refs["tier"] != "final_aux" and preregistration and not any(d.id == preregistration for d in ds):
            raise RecipeError(Problem("decision_invalid", f"앞선 결정 번호 {preregistration} — 장부에 없음", "명령 줄(--preregistration)",
                                      "pmodel decide", "ref"))
        return decisions.record(rd, kind="open_sealed", decision=f"봉인 열기 {it.refs.get('tier')} — {it.stage}",
                                refs={**it.refs, "preregistration": preregistration}, **kw)
    g = bundle.gates.gates[it.target]
    grp = _freeze_group(bundle, g)       # 같은 단계 고정 게이트가 여럿이면 결정 하나가 모두를 덮음(봉인 열기의 번호가 하나이므로)
    ver = {x.id: (gates.current_version if x.frozen else gates.preregistration_version)(x, bundle.config) for x in grp}
    return decisions.record(rd, kind="gate_change", decision=f"기준 변경 {', '.join(ver)}",
                            refs={"gate_id": g.id, "gate_version": ver[g.id]} if len(ver) == 1 else {"gates": ver}, **kw)


def _freeze_group(bundle: RecipeBundle, g: gates.Gate) -> list[gates.Gate]:
    """g 와 함께 결정이 필요한 게이트 — g 가 그 단계 고정 막는 게이트면 같은 단계에서 지금 결정이 없는(frozen_problems 가 말하는) 고정 막는 게이트 전부."""
    fixed = {x.id: x for x in gates.active_for(bundle.gates, g.stage, config=bundle.config) if x.blocking and x.frozen}
    if g.id not in fixed:
        return [g]
    probs = gates.frozen_problems(gates.GateSet(bundle.gates.path, fixed), config=bundle.config, decisions=_decisions(bundle))
    return [x for x in fixed.values() if x.id == g.id or any(f'"{x.id}"' in p.where for p in probs)]


def _heldout_openings(ds: list) -> list[str]:
    """장부의 현행(대체되지 않은) final_heldout 열기 결정 번호(파일 순서) — final_aux 열기 항목이 미리 채우는 값."""
    gone = decisions.superseded(ds)
    return [d.id for d in ds if d.kind == "open_sealed" and d.refs.get("tier") == "final_heldout" and d.id not in gone]


def _carry(bundle: RecipeBundle, it: DecideItem) -> tuple[Path, dict | None]:
    """승인 대상 디렉터리와 그 역할 parent 의 carries_rights(모르면 None = 엄격)."""
    d = bundle.settings.output_dir.joinpath(*Path(it.refs["path"]).parts)
    m = read_manifest(d) or {}
    decl = bundle.tools.get((m.get("producer") or {}).get("tool"))
    role = next((r for st in (bundle.recipe.get("stages") or {}).values() for run in st.get("runs") or []
                 for r, n in (run.get("outputs") or {}).items() if n == m.get("name")), None)
    return d, {p.role: p.carries_rights for p in decl.produce(role).parents} if decl and role in decl.roles() else None


def _promote_approved(bundle: RecipeBundle, it: DecideItem, dec: decisions.Decision, ar: Any) -> decisions.Decision:
    d, carry = _carry(bundle, it)
    registry.promote(bundle.settings.output_dir, artifact_dir=d, alias="approved", scope=None, outcome=None, gate_eval_ids=[],
                     decision_id=dec.id, actor="decide", recipe_dir=bundle.recipe_dir, stage=it.stage, carries_rights=carry, accept_risk=ar)
    return dec
