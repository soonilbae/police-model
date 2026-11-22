# SPDX-License-Identifier: Apache-2.0
"""`pmodel` — 명령 일곱, 모두 `--json`(spine.md §5.11). stdlib argparse(D2-0142). 운영 명령은 값 덮기를 받지 않음(D2-0047).
모든 진입점이 outdated 를 먼저(recipe.load_bundle). 끝 코드는 첫 문제의 코드로. traceback 은 내지 않음.
사람용 화면·도움말의 문장은 문구 파일 `spec/cli_ko.toml` 에만 있다(§5.11.1~§5.11.3) — 이 파일은 꼴만 짠다. `--json` 은 그 파일을 읽지 않는다."""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shlex
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from . import config, gates, index, recipe, registry, resolver, runner, sealed, toolgen
from . import errors as er
from . import manifest as mf
from .errors import ConfigError, PmodelError, Problem, ProblemsMixin, UserError
from .manifest import ManifestError, read_manifest, read_resolved_config, verify_dir
from .spec import cli_text as _t
from .spec import nm, tx
from .spec import text_node as _node

SCHEMA = "pmodel.cli/1"
ARGS = {"run": "stage --run+ --sample --limit:int --precheck-only! --accept-risk --open-sealed --cancel! --jobs:int --rebuild-compatible!",
        "tool": "tool command? dotlist* -c --params-table! --check! --write! --sample --limit:int --precheck-only!",
        "next": "--yes!", "status": "--stage", "show": "target --verify! --approval-lines!", "index": "--check!",
        "decide": "item? --choose --evidence --by --accept-risk --revoke --reason --preregistration"}
ARGS["next"] += " --stage"     # 그 단계까지의 사슬(vertical-slice §A11 S7)
COMMANDS = ("run", "tool", "next", "status", "decide", "show", "index")
#: 끝 코드 → 문제 코드 묶음(정본). 뜻·다음 행동의 글은 문구 파일 `[exit.N]`(`--help` 끝의 표도 그것으로).
EXIT_CODES: dict[int, tuple[str, ...]] = {
    0: (),
    1: ("decision_pending", "index_differs", "gate_failed", "gate_indeterminate", "promotion_refused", "upstream_revoked", "lineage_unverified",
        "sealed_decision_missing", "gate_frozen_changed", "human_input_needed"),
    2: tuple("outdated_key config_unknown_key config_duplicate_key config_invalid option_not_supported settings_missing artifact_invalid input_invalid sealed_sample_refused recipe_invalid "  # noqa: SIM905
             "gate_spec_invalid ref_invalid sealed_stage_mismatch sample_not_supported tool_protocol_missing "
             "rights_purpose_blocked decision_invalid registry_invalid run_record_invalid params_table_mismatch".split()),
    3: ("executor_unavailable", "tool_not_found", "index_failed", "environment"),
    4: ("already_running",), 5: ("cancelled_by_user",), 6: ("run_failed", "unclassified_failure"), 7: ("ref_unresolved", "input_is_sample", "input_is_test_artifact"),
    8: ("sealed_already_opened",),
}
_EXIT = {c: n for n, cs in EXIT_CODES.items() for c in cs}
_FALLBACK = ((ConfigError, "config_invalid"), (UserError, "input_invalid"), (er.EnvironmentError, "environment"),
             (er.ArtifactError, "artifact_invalid"), (ManifestError, "artifact_invalid"))
_ART = re.compile(resolver._REF.pattern.strip("^$"))
_CID = re.compile(re.escape(mf.CONTENT_ID_PREFIX) + rf"([0-9a-f]{{{mf.ID_DIR_LEN}}})[0-9a-f]*")


# ── 화면 꼴 ──────────────────────────────────────────────────────────────────

def shown(s: Any) -> str:
    """산출물 참조 렌더러(§5.11.1 ③) — `art://` 참조와 content_id 꼴만 바꾼다(자유 글의 낱말은 건드리지 않음)."""
    def ref(m: re.Match) -> str:
        al = m[3]
        return tx("screen.ref", tool=m[1], name=m[2], alias=tx("name.alias.v", n=al[1:]) if al[0] == "v" and al[1:].isdigit() else nm("alias", al))
    return _CID.sub(lambda m: tx("screen.version_id", id12=m[1]), _ART.sub(ref, str(s)))


# ── 공용 ─────────────────────────────────────────────────────────────────────

class Cancelled(ProblemsMixin, UserError):  # noqa: N818
    """대화형 확인에서 빈 입력·EOF·거절 — 끝 코드 5."""


class _ArgvError(Exception):
    def __init__(self, message: str, prog: str):
        super().__init__(message)
        self.cmd = next((c for c in COMMANDS if prog.split()[-1:] == [c]), None)


def ask(q: str, default: str | None = None) -> str:
    """대화형 질문 — 대괄호 기본값은 Enter 로 받음, 기본값 없는 빈 입력·EOF 는 취소(5)."""
    try:
        if not (v := input(q + (tx("prompt.default", default=default) if default else "")).strip()) and default is not None:
            return default
        if not v:
            raise EOFError
    except (EOFError, KeyboardInterrupt):
        raise Cancelled(Problem("cancelled_by_user", "확인에서 취소함(빈 입력)", "", "같은 명령")) from None
    return v


def _problems(e: PmodelError) -> list[Problem]:
    if getattr(e, "problems", None):
        return list(e.problems)
    code = next((c for k, c in _FALLBACK if isinstance(e, k)), "config_invalid")
    head, *rest = str(e).splitlines() or [""]
    return [Problem(code, head, "", " ".join(x.strip() for x in rest) or "같은 명령")]


CLIP = 300


def say(*parts: object) -> None:
    sys.stdout.write(" ".join(map(str, parts)) + "\n")


def _piece(piece: str) -> tuple[str, int | float] | None:
    k, _, n = piece.partition(":")
    try:
        if k == "fraction":
            return (k, float(n)) if 0 < float(n) <= 1 else None
        return ("rows_per_file" if k == "rows" else k, int(n)) if k in ("files", "rows") and int(n) >= 1 and str(int(n)) == n else None
    except ValueError:
        return None


def _sample(v: str | None, a: argparse.Namespace | None = None) -> dict | None:
    """`--sample` 꼴 다섯(spine.md §5.4) → 도구 파라미터 sample. 도구가 rows_per_file 을 받는지는 도구 precheck 의 일."""
    if v is None:
        return None
    got = [_piece(x) for x in v.split(",")]
    keys = [g[0] for g in got if g]
    if None not in got and len(set(keys)) == len(keys) and not {"files", "fraction"} <= set(keys):
        return {k: dict(got)[k] for k in ("files", "fraction", "rows_per_file") if k in keys}
    raise _bad_input(f"--sample {v} — 받는 꼴: files:<1 이상 정수> · fraction:<0 초과 1 이하> · rows:<1 이상 정수> · 앞의 둘 중 하나와 rows 를 쉼표로(예: files:1,rows:2000)",
                     _line(_set(a.line, "--sample", "files:1")) if a is not None else "pmodel run --help")


def _line(parts: list[str], raw: str = "") -> str:
    """명령 줄 한 줄 — raw 는 이미 셸 안전한 꼬리(자리 글 \"(근거 한 줄)\" 처럼 따옴표째 붙임)."""
    return " ".join(x for x in ("pmodel " + shlex.join(parts), raw) if x).strip()


def _set(parts: list[str], opt: str, val: str | None) -> list[str]:
    """옵션 값을 바꾼 줄(없으면 붙임, val None 이면 그 옵션을 뺌)."""
    out, i = [], 0
    while i < len(parts):
        x = parts[i]
        if x == opt or x.startswith(opt + "="):
            i += 1 if "=" in x else 2
            continue
        out.append(x)
        i += 1
    return out + ([opt, val] if val is not None else [])


def _bad_input(msg: str, nxt: str, where: str = "명령 줄") -> recipe.RecipeError:
    return recipe.RecipeError(Problem("input_invalid", msg, where, nxt))


def _slot(k: str) -> str:
    return tx(f"screen.{k}_slot")


def _result(r: runner.StageResult) -> tuple[dict, list[Problem], list[Problem], list[str]]:
    return {"stage": r.stage, "runs": r.runs}, r.problems, r.alerts, r.next


def _stage_ok(a: argparse.Namespace, b: recipe.RecipeBundle) -> None:
    """단계 이름 오타 — 다음 명령은 낸 명령 줄에서 그 이름만 고친 한 줄(`status --stage` 오타가 `pmodel run …` 으로 나오지 않게)."""
    try:
        b.stage(a.stage)
    except recipe.RecipeError as e:
        fix = [e.problems[0].next.removeprefix("pmodel run ") if x == a.stage else x for x in a.line]
        raise recipe.RecipeError([replace(p, next="pmodel " + shlex.join(fix)) if p.next.startswith("pmodel run ") else p
                                  for p in e.problems]) from None


# ── 명령 ─────────────────────────────────────────────────────────────────────

def cmd_run(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    _stage_ok(a, b)
    return _result(runner.run_stage(b, a.stage, sample=_sample(a.sample, a), limit=a.limit, run_ids=a.run or None, cancel=a.cancel,
                                    accept_risk=a.accept_risk, precheck_only=a.precheck_only, open_sealed=a.open_sealed,
                                    jobs=_jobs(a), rebuild_compatible=a.rebuild_compatible))


def _jobs(a: argparse.Namespace) -> int:
    if a.jobs is not None and a.jobs < 1:
        raise _bad_input(f"--jobs {a.jobs} — 1 이상의 정수", _line(_set(a.line, "--jobs", "2")))
    return a.jobs or 1


def _dotlist(params: dict, items: list[str]) -> dict:
    """설계 §5.3 dotlist: `a.b=1` 있는 키 바꾸기 · `+a.b=1` 새 키 · `~a.b` 지우기(값은 JSON 으로 읽고, 못 읽으면 문자열)."""
    for it in items:
        op, path = (it[0], it[1:]) if it[:1] in "~+" else ("", it)
        key, eq, raw = path.partition("=")
        *head, leaf = key.split(".")
        node = params
        for h in head:
            node = node.setdefault(h, {})
        if (op == "~") == bool(eq) or (op == "" and leaf not in node):
            raise _bad_input(f"dotlist {it} — 받는 꼴: a.b=값(있는 키) · +a.b=값(새 키) · ~a.b(지우기)", "pmodel tool --help")
        if op == "~":
            node.pop(leaf, None)
            continue
        node[leaf] = _val(raw)
    return params


def _val(raw: str) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def cmd_tool(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    tdir = b.root / "tools" / a.tool
    if a.params_table:
        if a.write:
            toolgen.write(tdir, b.root)
        d = toolgen.diff(tdir, b.root)
        return ({"tool": a.tool, "diff": d}, [Problem("params_table_mismatch", x, str(tdir / "tool.toml"),
                f"pmodel tool {a.tool} --params-table --write") for x in d], [], [])
    if not a.command:
        cs = list(b.tools[a.tool].commands) if a.tool in b.tools else []
        raise _bad_input(f"도구 {a.tool} 의 명령 없음" + (f" — 받는 명령: {', '.join(cs)}" if cs else ""),
                         f"pmodel tool {a.tool} {cs[0]}" if cs else "pmodel tool --help")
    params, review = {}, None
    if a.c:
        p = Path(a.c)
        if p.name.endswith("resolved_config.yaml"):
            rc = read_resolved_config(p)
            if (rc["tool"][0], rc["command"]) != (a.tool, a.command):
                raise ConfigError(f"{p} 는 {rc['tool'][0]} {rc['command']} 의 것 — 인자({a.tool} {a.command})와 다름")
            params, review = dict(rc["body"]["params"]), rc["body"].get("source_review")
        else:
            params = recipe._read(p, "toml" if p.suffix == ".toml" else "yaml")
    params = _dotlist(params, a.dotlist)
    return _result(runner.run_tool(b, a.tool, a.command, params, review, sample=_sample(a.sample, a), limit=a.limit,
                                   precheck_only=a.precheck_only))


def cmd_next(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    if a.stage:
        if b.flow and a.stage in b.flow.planned:
            return {"stage": None, "plan": [], "executed": False, "reasons": [tx("screen.next.planned", stage=a.stage)]}, [], [], []
        _stage_ok(a, b)
        if a.stage not in b.stages():
            raise _bad_input(f"현재 흐름 밖 단계: {a.stage}", "pmodel next")
    s, opt = runner.stage_target(b, a.stage) if a.stage else (runner.next_stage(b), {})     # --stage = 그 단계까지의 사슬(S7)
    if s is None:
        return {"stage": None, "plan": [], "executed": False, "reasons": [tx("screen.next.planned", stage=b.flow.planned[0])] if b.flow and b.flow.planned else []}, [], [], ["모두 끝남"]
    if s.state == "done":       # --stage 의 단계가 이미 끝남(표본 사슬이면 그 표본 판)
        return {"stage": s.stage, "state": "done", "reasons": s.reasons, "plan": [], "executed": False}, [], [], s.next
    res = {"stage": s.stage, "state": s.state, "reasons": s.reasons, "plan": [], "executed": False}
    smp = {"sample": opt.get("sample"), "limit": opt.get("limit"), **s.pilot}      # s.pilot = 표본으로만 돌 수 있는 run 의 인자(표본 전용·승인 대기, §5.18.2)
    if s.state == "awaiting_approval" and not s.pilot:      # 완료 표본이 있음 — 사람이 승인 값을 적을 차례(실행하지 않음, 끝 코드 1)
        return res, s.gap, [], s.next
    if s.state in ("blocked", "decision", "running"):
        code = {"blocked": "ref_unresolved", "decision": "decision_pending", "running": "already_running"}[s.state]
        probs = s.problems or [Problem(code, f"{s.stage}: {runner.STATE_KO[s.state]} — {'; '.join(s.reasons)}", s.stage,
                                       (s.next or ["pmodel decide"])[0])]
        return res, probs, [], s.next
    plans = recipe.plan_stage(b, s.stage, accept_risk=None, **{"run_ids": None, **smp})
    res["plan"] = [{"run_id": p.run_id, "tool": p.tool, "command": p.command, "inputs": p.inputs, "outputs": p.outputs,
                    "executor": p.executor, "skipped": p.skipped, "run_key": p.run_key} for p in plans]
    pre = runner.merge_protocol([x for p in plans if not p.skipped for x in (*p.alerts, *([] if opt or s.pilot else runner.pilot_alerts(b, p)))], s.stage)   # 알림은 확인 질문 앞에(D2-0145 ③)
    if not a.yes:
        if a.json or not sys.stdin.isatty():     # 터미널이 아니면 계획만(끝 0) — 실행은 --yes(D2-0146 ⑤)
            again = ["pmodel next" + (f" --stage {a.stage}" if a.stage else "") + " --yes",
                     f"pmodel run {s.stage}{''.join(f' --run {i}' for i in smp.get('run_ids') or [])}{runner._opt_for(b, s.stage, smp)}"]
            return res, [], [replace(x, variant="plan") if x.code == "pilot_missing" else x for x in pre], again
        say("\n".join([*_plan_lines(a, res), *_alert_lines(a, pre)]))
        a.shown = True
        if ask(tx("prompt.confirm_run", stage=s.stage)).lower() not in (_node("prompt.yes") or ["y"]):
            raise Cancelled(Problem("cancelled_by_user", "확인에서 취소함", "", "pmodel next"))
    out, probs, alerts, nxt = _result(runner.run_stage(b, s.stage, **smp))
    return {**res, "executed": True, "run": out}, probs, alerts, nxt


def cmd_status(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    if a.stage:
        _stage_ok(a, b)
    a.view = sts = [runner.stage_status(b, a.stage)] if a.stage else runner.all_status(b)
    rows = [{"stage": s.stage, "state": s.state, "state_ko": runner.STATE_KO[s.state], "reasons": s.reasons, "runs": s.runs,
             "next": s.next} for s in sts]
    return {"stages": rows, "paths": config.describe(b.settings)}, [], [x for s in sts for x in s.alerts], [n for s in sts for n in s.next][:1]


def cmd_decide(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    if a.choose and not a.item and not a.revoke:      # 항목 이름 없는 선택을 조용히 버리지 않음(§5.11.6 ⑨)
        raise _bad_input(f"빠진 것: 항목 이름(--choose {a.choose} 를 받을 항목)", "pmodel decide")
    if not a.item and not a.revoke:
        items = runner.pending_decisions(b, alerts=(alerts := []))
        a.lines = [runner.decide_line(i) for i in items]
        if a.json or not items or not sys.stdin.isatty():
            return {"items": [i.as_dict() for i in items]}, [], alerts, a.lines
        say("\n".join(_decide_lines(a, {"items": [i.as_dict() for i in items]})))
        k = ask(tx("prompt.pick", n=len(items)))
        it = items[int(k) - 1] if k.isdigit() and 0 < int(k) <= len(items) else None
        if it is None:
            raise Cancelled(Problem("cancelled_by_user", f"번호 {k} 가 목록에 없음", "", "pmodel decide"))
        a.item, a.choose = it.id, ask(tx("prompt.choose", choices=_choices(it.choices)))
        a.preregistration = a.preregistration or (ask(tx("prompt.preregistration"), it.refs.get("preregistration") or (
            "" if it.refs.get("tier") == "final_heldout" else None)) if it.kind == "sealed" else None)
        a.evidence, a.by = a.evidence or ask(tx("prompt.evidence")), a.by or ask(tx("prompt.by"))
    _decide_args(a, b)
    try:
        d = runner.apply_decision(b, a.item or "", a.choose or "revoke", evidence=a.evidence, approved_by=a.by, revoke=a.revoke,
                                  reason=a.reason, preregistration=a.preregistration, accept_risk=a.accept_risk)
    except recipe.RecipeError as e:     # 받지 않는 선택 → 가까운 선택으로 고친 한 줄(낸 근거·결정권자는 그대로)
        raise recipe.RecipeError([replace(p, next=_line(_set(a.line, "--choose", p.next.split("--choose ")[1].split()[0])))
                                  if p.code == "input_invalid" and "--choose " in p.next else p for p in e.problems]) from None
    if d is None:
        return {"decision": None}, [], [], []
    st = d.refs.get("stage")
    nxt = {"accept_risk": f"pmodel run {st} --accept-risk {d.id}", "open_sealed": f"pmodel run {st} --open-sealed {d.id}",
           "gate_change": f"gates.toml 의 frozen_version = \"{d.refs.get('gate_version')}\" · frozen_decision = \"{d.id}\""}
    if d.kind == "gate_change" and "gates" in d.refs:     # 게이트 여럿을 덮은 결정 — 게이트마다 한 줄
        return {"decision": d.as_dict()}, [], [], [f"gates.toml [gates.\"{gid}\"] 의 frozen_version = \"{v}\" · frozen_decision = \"{d.id}\"" for gid, v in d.refs["gates"].items()]
    if d.refs.get("actions") == ["promote"]:     # 위험 감수 뒤 승인 한 줄
        return {"decision": d.as_dict()}, [], [], [f"{runner.decide_line(i)} --accept-risk {d.id}" for i in runner.pending_decisions(b, stages=[st], alerts=[])
                                                   if i.kind == "approve"] or ["pmodel decide"]
    return {"decision": d.as_dict()}, [], [], [nxt[d.kind]] if d.kind in nxt else ["pmodel status"]


def _decide_args(a: argparse.Namespace, b: recipe.RecipeBundle) -> None:
    """결정 인자 검사(§5.11.6 ④⑤) — 빠진 옵션은 자리로 채운 한 줄, 자리 글 그대로인 값은 거부(장부에 남기지 않음)."""
    parts = Path(a.revoke or "").parts
    if a.revoke and (len(parts) != 3 or not runner._cid(b.settings.output_dir.joinpath(*parts))):     # 대상 판정이 옵션 판정보다 먼저(R7)
        raise _bad_input(f"철회할 산출물 없음: {a.revoke} — 받는 꼴: <도구>/<이름>/<id12>",
                         f"pmodel show {'/'.join(parts[:2])}" if len(parts) in (2, 3) else "pmodel decide --help")
    if a.revoke and a.choose not in (None, "revoke"):
        raise _bad_input(f"--revoke 와 함께 받는 선택: revoke 하나 — 받은 값: {a.choose}", _line(_set(a.line, "--choose", None)))
    if a.item and not a.choose:
        it = next((i for i in runner.pending_decisions(b, alerts=[]) if i.id == a.item), None)
        fill = " ".join(f"--{k} {_slot(k)}" for k in ("evidence", "by") if not getattr(a, k))      # 한 번에 다 채운 줄(U2-4)
        raise _bad_input(f"빠진 옵션: --choose (항목 {a.item})", _line(_set(a.line, "--choose", it.choices[0]), fill) if it else "pmodel decide")
    keys = (("reason",) if a.revoke else ()) + ("evidence", "by")
    opt = {"evidence": "--evidence", "by": "--by", "reason": "--reason"}
    if miss := [k for k in keys if not getattr(a, k)]:
        raise _bad_input(f"빠진 옵션: {' · '.join(opt[k] for k in miss)}", _line(a.line, " ".join(f"{opt[k]} {_slot(k)}" for k in miss)))
    if same := [k for k in keys if getattr(a, k) == _slot(k).strip('"')]:
        raise _bad_input(f"자리 글 그대로인 옵션: {' · '.join(f'{opt[k]} {_slot(k)}' for k in same)} — 실제 값으로 바꿈", "pmodel decide --help")


def cmd_show(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    o, t = b.settings.output_dir, a.target
    if a.approval_lines:      # 승인 줄 초안 — 쓰기 없음(spine.md §5.20 ③)
        _stage_ok(argparse.Namespace(stage=t, line=a.line), b)
        return {"stage": t, "approval_lines": runner.approval_lines(b, t)}, [], [], []
    if t == "config":
        return {"config_local": dict(sorted((k, v) for k, v in config.leaf_values(b.config).items() if b.config_origin.get(k) == "config_local"))}, [], [], []
    if t == "gates":
        return {"gates": [{"id": g.id, "stage": g.stage, "status": g.status, "blocking": g.blocking, "frozen": g.frozen,
                           "threshold": gates.thresholds(g, b.config)[0], "gate_version": gates.current_version(g, b.config),
                           "preregistration_version": gates.preregistration_version(g, b.config)} for g in b.gates]}, [], [], []
    if t == "access":
        return {"access": sealed.access_summary(o)}, [], [], []
    if t in b.stages():
        s = runner.stage_status(b, t)      # 다음 명령에 끝난 실행의 산출물마다 pmodel show(§5.11.6 ① 7)
        looks = [f"pmodel show {'/'.join(d.parts[-3:])}" for r in b.stage(t)["runs"] for d in (runner.completed_outputs(b, t, r["id"]) or {}).values()]
        return {"stage": t, "state": s.state, "reasons": s.reasons, "runs": s.runs}, s.problems, [], list(dict.fromkeys([*s.next, *looks]))
    if "@" in t:      # 장부로만 푼다 — show 는 철회 상류여도 막지 않고 표시만(§5.5)
        r = resolver.parse_ref(f"art://{t}")
        if (tc := resolver.target_content_id(o, r)) is None:     # 그 별칭의 판이 아직 없음 = 앞 단계가 먼저(7)
            ids = [runner.decide_line(i) for i in runner.pending_decisions(b, alerts=[]) if i.kind == "approve"
                   and i.refs.get("path", "").startswith(f"{r.tool}/{r.name}/")]
            raise recipe.RecipeError(Problem("ref_unresolved", f"art://{t}: 판이 아직 없음", f"{r.tool}/{r.name}", (ids or ["pmodel decide"])[0]))
        d = o / r.tool / r.name / tc[len("merkle:sha256:"):][:12]
    else:
        d = o.joinpath(*t.split("/"))
        if len(t.split("/")) == 2:
            ds = sorted(x for x in d.iterdir() if x.is_dir() and not x.name.startswith("_")) if d.is_dir() else []
            return {"target": t, "versions": [x.name for x in ds]}, [], [], [f"pmodel show {t}/{x.name}" for x in ds[:1]]
    if (m := read_manifest(d) if d.is_dir() else None) is None:      # 없는 대상 = 입력 오류 + 가까운 이름·받는 꼴(D2-0146 ⑥)
        near = difflib.get_close_matches(t, [*b.stages(), *("/".join(x.parts[-2:]) for x in o.glob("*/*") if not x.name.startswith("_"))], n=2)
        raise _bad_input(f"없는 대상: {t}{' — 가까운 이름: ' + ', '.join(near) if near else ''} — 받는 꼴: config · gates · access · "
                         f"<단계>({', '.join(b.stages())}) · <도구>/<이름>[@v<N>|@approved|@gate_passed|/<id12>]",
                         f"pmodel show {near[0]}" if near else "pmodel show --help")
    cid = m["content_id"]
    res = {"path": "/".join(d.parts[-3:]), **({"sample": True} if mf.is_sample_artifact(m, d) else {}), "manifest": m, "measures": runner._measures(d),
           "gate_evals": [e for e in registry.read(o, "gate_evals") if e["content_id"] == cid],
           "promotions": [e for e in registry.read(o, "promotions") if e.get("content_id") == cid],
           "revoked_ancestors": [r.__dict__ for r in registry.revoked_ancestors(o, cid)]}
    if units := _ledger_units(d):
        res["ledger_units"] = units
    a.extra = _show_extra(b, d, m, res["measures"])
    if a.verify:
        res["verify"] = verify_dir(d)
    return res, [Problem("artifact_invalid", x, str(d), "산출물을 은퇴하고 다시 만듦") for x in res.get("verify") or []], [], []


def _show_extra(b: recipe.RecipeBundle, d: Path, m: dict, measures: dict) -> list[str]:
    """사람용 화면에만 더하는 줄(--json 의 키는 늘지 않음): measure 뜻(`logs/measures_meaning.json` — 없으면 이름만, §5.18.2) · 표본 환산의 근거와
    고정 몫(§5.18.4) · 다시 만드는 명령(승인 값은 content_id 밖이라 resolved_config 머리에 없음 — run_context 의 params_ignored 에서, §5.18.5)."""
    try:
        names = json.loads((d / mf.LOGS_DIR / "measures_meaning.json").read_text(encoding="utf-8")) or {}
        names = names["names"] if isinstance(names.get("names"), dict) else names      # {"names": {측정값: 뜻}} 또는 바로 {측정값: 뜻}
    except (OSError, ValueError, AttributeError):
        names = {}
    out = [tx("screen.show.measure_meaning", measure=k, meaning=names[k]) for k in measures if isinstance(names.get(k), str)]
    for k, v in measures.items():
        if k.endswith(".extrapolated_full") and isinstance(v, dict) and v.get("basis") is not None:
            out += [tx("screen.show.extrapolated", measure=k, basis=json.dumps(v["basis"], ensure_ascii=False)),
                    *([tx("screen.show.extrapolated_fixed", seconds=v["fixed_seconds"])] if v.get("fixed_seconds") is not None else [])]
    tool = (m.get("producer") or {}).get("tool")
    if (ap := getattr(b.tools.get(tool), "approval_param", None)) and m.get("resolved_config") is not None:
        try:
            rc = read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)
            val = ((json.loads((d / mf.LOGS_DIR / "run_context.json").read_text(encoding="utf-8")) or {}).get("params_ignored") or {}).get(ap)
        except (OSError, ValueError, AttributeError, ManifestError):
            val = None
        if val is not None:
            out.append(tx("screen.show.rerun", command=shlex.join(["pmodel", "tool", tool, rc["command"], "-c", str(d / mf.RESOLVED_CONFIG_NAME),
                                                                  f"+{ap}={val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)}"])))
    return out


def _ledger_units(d: Path) -> dict[str, str]:
    """장부 measure(`<도구>.ledger`)의 단위 — logs/measures_meaning.json 의 뜻 문구 「단위 = <말>」에서(§A4). 없으면 빈 표."""
    try:
        names = (json.loads((d / mf.LOGS_DIR / "measures_meaning.json").read_text(encoding="utf-8")) or {}).get("names") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    return {k: m[1].strip() for k, v in names.items() if k.endswith(".ledger") and (m := re.search(r"단위\s*=\s*([^,.;()—]+)", str(v)))}


def cmd_index(a: argparse.Namespace, b: recipe.RecipeBundle) -> tuple:
    o, db = b.settings.output_dir, b.settings.output_dir / index.DB
    before = index.digest(db) if a.check and db.is_file() else None
    dg = index.digest(index.build(o, b.recipe_dir))
    return {"db": str(db), "digest": dg}, [Problem("index_differs", f"지금 색인({before}) ≠ 새로 만든 것({dg})", str(db),
                                                   "pmodel index")] if a.check and before != dg else [], [], []


# ── 사람용 화면(§5.11.1) ───────────────────────────────────────────────────────

def _cmd(nx: str, line: list[str]) -> str | None:
    """문제의 next → 다음 명령 한 줄. 「같은 명령」·「옵션 없이 같은 명령」은 낸 명령 줄로, 명령이 아닌 글은 None."""
    if nx in ("같은 명령", "옵션 없이 같은 명령"):
        drop = {"--sample", "--limit"} if nx != "같은 명령" else set()
        keep = [x for i, x in enumerate(line) if x.split("=")[0] not in drop and (i == 0 or line[i - 1] not in drop)]
        return "pmodel " + shlex.join(keep)
    return nx if nx.startswith("pmodel ") else None


def _artifact(b: recipe.RecipeBundle | None, cid: str) -> str:
    """content_id → `<도구>/<이름>/<판 12자>`(디렉터리를 찾으면) 또는 「판 <12자>」."""
    i12 = cid[len(mf.CONTENT_ID_PREFIX):][:mf.ID_DIR_LEN]
    hit = next(iter(sorted(b.settings.output_dir.glob(f"*/*/{i12}"))), None) if b is not None and i12 else None
    return "/".join(hit.parts[-3:]) if hit else shown(cid)


def _choices(cs: Any) -> str:
    return " · ".join(tx("screen.choice", ko=nm("choice", c), key=c) for c in cs)


_USER = ("input_invalid", "sample_not_supported", "sealed_sample_refused")


def _pcmd(p: Problem, a: argparse.Namespace) -> str | None:
    """문제의 다음 명령 — 사용자 입력 문제는 낸 줄을 되풀이하거나 비우지 않고 도움말로(§5.11.6 ④ ⓑⓒ)."""
    c = _cmd(p.next, a.line) if p.next else None
    if p.code in _USER and p.variant != "precheck" and (c is None or c == _line(a.line)):   # 도구 사전 점검 실패는 명령 줄 오류가 아님
        return f"pmodel {a.cmd} --help" if a.cmd else "pmodel --help"
    return c


def _table(kind: str, p: Problem) -> dict | None:
    """문구 표 — 갈래 표가 있으면 그것, 빠진 칸은 갈래 없는 표에서(§5.11.6 ⑨)."""
    base = _node(f"{kind}.{p.code}")
    if not isinstance(base, dict):
        return None
    sub = base.get(p.variant) if p.variant else None
    return {**{k: v for k, v in base.items() if isinstance(v, str)}, **(sub if isinstance(sub, dict) else {})}


def _problem_lines(probs: list[Problem], line: list[str]) -> list[str]:
    out, base_at = [], tx("screen.at_default")
    for code, var in dict.fromkeys((p.code, p.variant) for p in probs):      # 갈래가 다르면 블록 따로
        ps = [p for p in probs if (p.code, p.variant) == (code, var)]
        pt, n = _table("problem", ps[0]), _EXIT.get(code, 2)
        what, why, todo = (pt["what"], pt["why"], pt["todo"]) if isinstance(pt, dict) else (tx(f"exit.{n}.name"), tx(f"exit.{n}.todo"), tx(f"exit.{n}.todo"))
        at, wheres = (pt or {}).get("at") or base_at, list(dict.fromkeys(p.where for p in ps))
        out.append(tx("screen.problem_title", what=what))
        out += [tx("screen.problem_what_at", detail=shown(p.message), at=at, where=shown(p.where)) if len(wheres) > 1 and p.where
                else tx("screen.problem_what", detail=shown(p.message)) for p in ps]
        out.append(tx("screen.problem_why", why=why))
        extra = " ".join(dict.fromkeys(shown(p.next) for p in ps if p.next and _cmd(p.next, line) is None))
        w = wheres[0] if len(wheres) == 1 else ""
        out.append((tx("screen.problem_todo_at", todo=todo, at=at, where=shown(w)) if w else tx("screen.problem_todo", todo=todo))
                   + (" " + extra if extra else ""))
    return out


def _alert_lines(a: argparse.Namespace, alerts: list[Problem]) -> list[str]:
    out = [tx("screen.alerts_head", n=len(alerts))] if alerts else []
    for x in alerts:
        al = _table("alert", x) or _table("problem", x) or {}
        out.append(tx("screen.alert_next", what=al.get("what", ""), detail=shown(x.message), next=_cmd(x.next, a.line) or shown(x.next)) if x.next
                   else tx("screen.alert", what=al.get("what", ""), detail=shown(x.message), todo=al.get("todo", "")))
    return out


def _plan_lines(a: argparse.Namespace, r: dict) -> list[str]:
    out = [tx("screen.next.head", stage=r["stage"], state=nm("stage_state", r.get("state"))), tx("screen.next.plan_head")]
    for p in r["plan"]:
        out.append(tx("screen.next.plan_run_skipped", run_id=p["run_id"], skipped=p["skipped"]) if p["skipped"] else tx(
            "screen.next.plan_run", run_id=p["run_id"], tool=p["tool"], command=p["command"], executor=nm("executor", p["executor"]),
            inputs=", ".join(tx("screen.next.input", role=k, artifact=_artifact(a.b, v)) for k, v in p["inputs"].items()) or tx("screen.none"),
            outputs=", ".join(tx("screen.next.input", role=k, artifact=f"{p['tool']}/{v}") for k, v in p["outputs"].items()) or tx("screen.none")))
    return out


def _run_lines(a: argparse.Namespace, r: dict) -> list[str]:
    out = [tx("screen.tool.head", tool=a.tool, command=a.command or "--params-table") if a.cmd == "tool" else
           tx("screen.run.head", stage=r["stage"], n=len(r.get("runs") or []))]
    for x in r.get("runs") or []:
        st = nm("run_state", x.get("state"))
        out.append(tx("screen.run.skipped", run_id=x["run_id"], note=x.get("note")) if x.get("state") == "skipped" else
                   tx("screen.run.already_done", run_id=x["run_id"], note=x.get("note")) if x.get("state") == "already_done" else tx(
            "screen.run.row_attempt", run_id=x["run_id"], state=st, attempt=tx("screen.attempt", n=x["attempt"]),
            resumed=tx("screen.run.resumed") if x.get("resumed") else "") if "attempt" in x else tx("screen.run.row", run_id=x["run_id"], state=st))
        out += [tx("screen.run.output_cached" if o.get("cached") else "screen.run.output", role=k, artifact=o["path"])
                for k, o in (x.get("outputs") or {}).items()]
        out += [tx("screen.run.sample_input", role=k, name=v.split("/")[1], artifact=v) for k, v in (x.get("sample_inputs") or {}).items()]
        out += _sample_report_lines(x.get("sample_report"))
    return out


def _sample_report_lines(rep: dict | None) -> list[str]:
    """표본·등록만 끝 줄(공용 이름 규약 — spine.md §5.4). 순서: 표본 → 등록만 → 언어 거름. 값이 없는 키가 필요한 문장은 내지 않음."""
    if not rep:
        return []
    out, m, ks = [], rep.get("measure") or {}, ("files_sampled", "files_located")
    if rep.get("shape") and all(m.get(k) is not None for k in (*ks, "records_read")):
        fill = {"shape": rep["shape"], "status": rep["status"], "read": m["records_read"], "files_sampled": m[ks[0]], "files_located": m[ks[1]]}
        out.append(tx("screen.run.sample_rows", total=m["records_in_sampled_files"], **fill) if m.get("records_in_sampled_files") is not None
                   else tx("screen.run.sample_files", **fill))
    if rep.get("register_only"):
        out.append(tx("screen.run.register_only"))
    if rep.get("language_register_only") is not None:
        out.append(tx("screen.run.language_register_only", n=rep["language_register_only"]))
    return out


def _decide_lines(a: argparse.Namespace, r: dict) -> list[str]:
    items = r["items"]
    out = [tx("screen.decide.head", n=len(items)) if items else tx("screen.decide.none")]
    for n, i in enumerate(items, 1):
        refs = i.get("refs") or {}
        tgt = refs.get("path") or (f"{nm('tier', refs.get('tier'))} · " + tx("screen.decide.target_run", run=i["target"]) if i["kind"] == "sealed" else
                                   tx("screen.decide.target_gate", gate=i["target"]) if i["kind"] == "frozen" else _artifact(a.b, i["target"]))
        out += [tx("screen.decide.item", n=n, id=i["id"], kind=nm("decide_kind", i["kind"]), stage=i["stage"]) if i.get("stage") else
                tx("screen.decide.item_global", n=n, id=i["id"], kind=nm("decide_kind", i["kind"])), tx("screen.decide.item_target", target=tgt),
                tx("screen.decide.item_reason", reason=shown(i["reason"])), tx("screen.decide.item_choices", choices=_choices(i["choices"])),
                *([tx("screen.decide.item_look", command=f"pmodel show {refs['path']}")] if i["kind"] in ("approve", "replay") and refs.get("path") else []),
                tx("screen.decide.item_command", command=a.lines[n - 1])]
    return out


def _status_lines(a: argparse.Namespace, r: dict) -> list[str]:
    sts, rec = a.view, a.b.recipe_dir.name
    cnt = {s: sum(x.state == s for x in sts) for s in runner.STATES}
    out = [tx("screen.status.head", recipe=rec, n=len(sts), counts=" · ".join(tx("screen.status.count", state=nm("stage_state", s), n=k)
                                                                             for s, k in cnt.items() if k))]
    for s in sts:
        code = s.problems[0].code if s.problems else ""
        why = (_node("blocked_reason") or {}).get(code) or tx(f"exit.{_EXIT.get(code, 2)}.short")
        out.append(tx("screen.status.row_blocked", stage=s.stage, why=why) if s.state == "blocked" and code else
                   tx("screen.status.row", stage=s.stage, state=nm("stage_state", s.state)))
        if s.state in ("done", "off"):
            continue
        if s.problems and all(x.get("state") == "blocked" for x in s.runs):      # 계획 단계에서 막힌 단계(run 마다 따로 계획해 모두 막힌 단계 포함 — D2-0414 뒤 회귀, 감사 TT6) — 문제마다 무엇이·다음에 무엇을(「왜」는 pmodel show <단계>)
            pairs = []
            for p in s.problems:
                pt = _table("problem", p) or {}
                at = pt.get("at") or tx("screen.at_default")
                todo = pt.get("todo") or tx(f"exit.{_EXIT.get(p.code, 2)}.todo")
                pairs.append((tx("screen.status.problem_what", detail=shown(p.message)),
                              tx("screen.status.problem_todo", todo=todo, at=at, where=shown(p.where)) if p.where else
                              tx("screen.status.problem_todo_noat", todo=todo)))
            for i, (what, todo_line) in enumerate(pairs):      # 이어진 문제의 「다음에 무엇을」이 같으면 마지막에 한 번만(run 마다 같은 막힘)
                out += [what, *([todo_line] if i + 1 == len(pairs) or pairs[i + 1][1] != todo_line else [])]
        else:
            out += [tx("screen.status.reason", reason=shown(x)) for x in s.reasons]
        out += [tx("screen.status.next", cmd=c) for c in s.next]
    out.append(tx("screen.status.paths_head"))
    out += [tx("screen.status.path" if p["exists"] else "screen.status.path_missing", label=nm("path", p["key"]), path=p["path"], origin=p["origin"])
            for p in r["paths"]]
    return out


def _show_lines(a: argparse.Namespace, r: dict) -> list[str]:
    t = a.target
    if "approval_lines" in r:
        al = r["approval_lines"]
        return [y for x in al for y in ([tx("screen.show.approval_line", key=x["key"], id=x["sample"]), *([tx("screen.show.approval_not_basis")] if x["not_basis"] else [])]
                                        if "sample" in x else [tx("screen.show.approval_none", key=x["key"], command=x["next"])])] or [tx("screen.show.approval_empty")]
    if (t, r.get("config_local", r.get("access"))) in (("config", {}), ("access", {})):      # 비면 한 줄({} 를 내지 않음)
        return [tx(f"screen.show.{t}_none")]
    head = tx("screen.show.config") if t == "config" else \
        tx("screen.show.gates", n=len(r["gates"])) if t == "gates" else tx("screen.show.access") if t == "access" else \
        tx("screen.show.stage", stage=t) if "state" in r else tx("screen.show.versions", target=t, n=len(r["versions"])) if "versions" in r \
        else tx("screen.show.artifact", artifact=r["path"])
    body = yaml.safe_dump(json.loads(json.dumps(r, default=str)), allow_unicode=True, sort_keys=False, default_flow_style=False, width=10**9)
    return [head, *([tx("screen.show.sample")] if r.get("sample") else []),
            *(tx("screen.show.ledger_unit", measure=k, unit=v) for k, v in (r.get("ledger_units") or {}).items()), *getattr(a, "extra", []), *("  " + x for x in body.rstrip("\n").splitlines()),
            *([tx("screen.show.verify_ok")] if r.get("verify") == [] else [])]


def _body(a: argparse.Namespace, r: Any, probs: list[Problem], nxt: list[str]) -> tuple[list[str], list[str]]:
    """명령별 본문(§5.11.1 ⑧)과 화면에 낼 다음 명령."""
    c = a.cmd
    if r is None:
        return [], nxt
    if c == "tool" and "diff" in r:
        return ([] if r["diff"] else [tx("screen.tool.params_written" if a.write else "screen.tool.params_same")]), nxt
    if c in ("run", "tool"):
        return _run_lines(a, r), nxt
    if c == "status":
        return _status_lines(a, r), nxt
    if c == "show":
        return _show_lines(a, r), nxt
    if c == "index":
        return ([] if probs else [tx("screen.index.same" if a.check else "screen.index.built", db=r["db"])]), nxt
    if c == "decide":
        if "items" in r:
            return _decide_lines(a, r) + ([tx("screen.decide.not_tty")] if r["items"] and not a.json else []), nxt
        d = r.get("decision")
        if d and d["kind"] == "revoke":
            return [tx("screen.decide.revoked", id=d["id"], artifact=a.revoke)], nxt
        return [tx("screen.decide.decided", id=d["id"], kind=nm("decision_kind", d["kind"])) if d else tx("screen.decide.no_effect")], nxt
    if r["stage"] is None:      # next
        return [tx("screen.next.all_done"), *r.get("reasons", [])], []
    if r.get("state") in ("blocked", "decision", "running", "done"):
        return [tx("screen.next.head", stage=r["stage"], state=nm("stage_state", r["state"])),
                *(tx("screen.status.reason", reason=shown(x)) for x in r.get("reasons") or [] if r["state"] == "done")], nxt
    plan = [] if getattr(a, "shown", False) else _plan_lines(a, r)
    return plan + (_run_lines(a, r["run"]) if r["executed"] else [tx("screen.next.not_tty")]), nxt


def _emit(a: argparse.Namespace, result: Any, probs: list[Problem], alerts: list[Problem], nxt: list[str]) -> int:
    flow = getattr(getattr(a, "b", None), "flow", None)
    if isinstance(result, dict) and flow and a.cmd in ("next", "status"):
        result = {**result, "flow": flow.name}
    code, alerts = _EXIT.get(probs[0].code, 2) if probs else 0, list({(x.code, x.message): x for x in alerts}.values())   # 같은 알림 한 번
    if a.json:
        nxt = list(dict.fromkeys([*(p.next for p in probs if p.next), *nxt]))
        say(json.dumps({"schema": SCHEMA, "command": a.cmd, "ok": not probs, "exit_code": code, "result": result,
                          "problems": [p.as_dict() for p in probs], "alerts": [x.as_dict() for x in alerts], "next": nxt},
                         ensure_ascii=False, indent=1, default=str))
        return code
    body, nxt = _body(a, result, probs, nxt)
    if a.cmd in ("run", "tool", "next") and not getattr(a, "precheck_only", False) and (a.cmd != "next" or (result or {}).get("executed")):
        alerts = [x for x in alerts if x.code != "pilot_missing"]      # 이미 시작한 실행의 화면에는 「표본 먼저」를 내지 않음(§5.11.6 ⑥)
    alerts = [x for x in alerts if x.code not in {p.code for p in probs}]      # 문제 블록이 같은 것을 말하면 알림은 뺌
    out = [*([tx("screen.next.flow", name=flow.name)] if flow and a.cmd in ("next", "status") else []), *body, *_alert_lines(a, alerts), *_problem_lines(probs, a.line), *([tx("screen.json_hint")] if probs else [])]
    todo = tx("problem.human_input_needed.todo") if probs and probs[0].code == "human_input_needed" else tx(f"exit.{code}.todo")      # §5.18.1 예외 — decide 를 권하지 않음
    out += [tx("screen.result", name=tx(f"exit.{code}.name"), todo=todo, code=code)] if code else []
    out = [x if len(x) <= CLIP else x[:CLIP] + tx("screen.clipped") for x in "\n".join(out).split("\n")]      # 화면 줄은 가로 300자까지(--json 은 그대로, §5.21 ③)
    cmds = list(dict.fromkeys([*(c for p in probs if (c := _pcmd(p, a))), *((_cmd(n, a.line) or n) for n in nxt)]))
    out += [tx("screen.next_head"), *(tx("screen.next_item", cmd=c) for c in cmds)] if cmds else []
    if out:
        say("\n".join(out))
    return code


# ── 명령 줄·도움말(§5.11.2) ─────────────────────────────────────────────────────

class _Fmt(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage: Any, actions: Any, groups: Any, prefix: str | None = None) -> None:
        super().add_usage(usage, actions, groups, tx("help.usage") if prefix is None else prefix)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Any:      # 영어 usage·문구 대신 input_invalid 문제 하나(§5.11.1 ⑨)
        raise _ArgvError(message, self.prog)


def _h(s: str) -> str:
    return s.replace("%", "%%")


def _parser() -> argparse.ArgumentParser:
    epilog = "\n".join([tx("help.epilog_head"), *(tx("help.epilog_row", code=n, name=tx(f"exit.{n}.name"), todo=tx(f"exit.{n}.todo"))
                                                for n in EXIT_CODES)])
    kw = {"formatter_class": _Fmt, "add_help": False, "epilog": _h(epilog), **({"color": False} if sys.version_info >= (3, 14) else {})}

    def head(p: argparse.ArgumentParser) -> None:
        p._positionals.title, p._optionals.title = tx("help.positionals"), tx("help.options")
        p.add_argument("-h", "--help", action="help", help=_h(tx("help.help")))

    head(ap := _Parser(prog=tx("help.prog") if _t() else "pmodel", description=_h(tx("help.description")), **kw))
    sub = ap.add_subparsers(dest="cmd", required=True, title=tx("help.commands"), metavar=f"<{tx('help.commands')}>")
    for name, spec in ((c, ARGS[c]) for c in COMMANDS):     # 꼬리표: ! = 켜기, + = 여러 번, ? * = 위치 인자 개수, :int = 정수
        head(p := sub.add_parser(name, help=_h(tx(f"help.{name}.summary")), description=_h(tx(f"help.{name}.description")), **kw))
        for t in ("--json!", *spec.split()):
            arg = t.split(":")[0].rstrip("!+?*")
            doc = (_node(f"help.{name}.args") or {}).get(arg) or {"text": tx("help.json") if arg == "--json" else arg}
            kw2 = ({"action": "store_true"} if t[-1] == "!" else {"action": "append"} if t[-1] == "+" else {"nargs": t[-1]}
                   if t[-1] in "?*" else {"type": int} if t.endswith(":int") else {})
            p.add_argument(arg, **kw2, help=_h(doc.get("text", "")), **({"metavar": doc["metavar"]} if "metavar" in doc and t[-1] != "!" else {}))
    return ap


def _argv_text(msg: str) -> str:
    for k, v in (_node("argparse") or {}).items():     # 위에서부터 차례로 부분 문자열 바꾸기(§5.11.6 ⑥)
        msg = msg.replace(k, v)
    return re.sub(r"'([^']*)'", r"「\1」", msg)


def _unknown_first(ap: argparse.ArgumentParser, argv: list[str]) -> None:
    """모르는 옵션을 빠진 위치 인자보다 먼저 말한다(argparse 는 빠진 인자를 먼저 말함)."""
    sp = next((x.choices.get(argv[0]) for x in ap._actions if isinstance(x, argparse._SubParsersAction)), None) if argv else None
    opts = sp._option_string_actions if sp is not None else {}
    unk = [x for x in argv[1:] if x.startswith("-") and len(x) > 1 and not x[1].isdigit() and (k := x.split("=")[0]) not in opts
           and not (k.startswith("--") and any(o.startswith(k) for o in opts))]
    if sp is not None and unk:
        raise _ArgvError(f"unrecognized arguments: {' '.join(unk)}", sp.prog)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    a = argparse.Namespace(json="--json" in argv, cmd=None, line=[x for x in argv if x != "--json"], b=None)
    if argv and not argv[0].startswith("-") and argv[0] not in COMMANDS:     # 모르는 명령 — input_invalid + 가까운 명령(§5.11.1 ⑨)
        near = difflib.get_close_matches(argv[0], COMMANDS, n=1)
        return _emit(a, None, [Problem("input_invalid", f"모르는 명령: {argv[0]}" + (f" — 가까운 이름: {near[0]}" if near else f" — 받는 명령: {', '.join(COMMANDS)}"),
                                       "명령 줄", f"pmodel {near[0]}" if near else "pmodel --help")], [], [])
    try:
        _unknown_first(ap := _parser(), argv)
        vars(a).update(vars(ap.parse_args(argv)))
    except _ArgvError as e:
        a.cmd = e.cmd
        return _emit(a, None, [Problem("input_invalid", _argv_text(str(e)), "명령 줄", f"pmodel {e.cmd} --help" if e.cmd else "pmodel --help")], [], [])
    try:
        a.b = recipe.load_bundle(config.load_settings())      # outdated 먼저(모든 진입점)
        return _emit(a, *globals()[f"cmd_{a.cmd}"](a, a.b))
    except (PmodelError, ManifestError) as e:   # ManifestError: 사본 가능 모듈의 예외(PmodelError 밖) — traceback 대신 문제 블록
        return _emit(a, None, _problems(e), [], [])


if __name__ == "__main__":
    sys.exit(main())
