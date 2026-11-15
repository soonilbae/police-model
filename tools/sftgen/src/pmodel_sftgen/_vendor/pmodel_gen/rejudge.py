# vendored from: packages/pmodel-gen/src/pmodel_gen/rejudge.py
# sha256: 0405cecb0198b87b2864bf37649e5679a1a1a8da8da774a09ab9bc213d573617
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""판정만 다시 하는 명령 `rejudge`(엔진 설계 §E9.10 (나)) — 기준 장부를 재생해 판정 입력을 뽑고(판정 탭), 그 글과 개발 묶음 글을 **고정한 채 판정 칸만** 갈래 하나로 다시 판정한다.

흐름(원격 호출은 2단계의 판정 칸에서만):
1. **기준 재생**(언제나 `replay` — GE55): 기준 장부의 `resolved_config` 파라미터로 단위를 다시 짓고 기준 장부 호출 기록만으로 끝까지 돈다(생성·1차 재시도·판정·망침 전부 캐시).
   판정 칸이 `_judge_call` 을 부르기 직전마다 탭이 `(맥락 사본, 글, C1, 시도, 열쇠)` 를 남긴다. 재생한 단위 상태·탈락 이유가 장부와 다르면 판정 전에 멈춤(`rejudge.base_replays` →
   `rejudge_base_mismatch`). 재생 동안 판정 쪽 장부를 지나간 호출 열쇠(판정·망침·문답 왕복 칸)가 기준 장부의 그 칸 열쇠와 같은지 센다(`rejudge.base_judge_covered`).
2. **갈래 판정**: 판정 칸만 갈래 실행기(같은 단위·같은 상태 사본, 판정 장부만 새 엔진 — `replay`·`fake`·`openai_http`)로 다시 부른다. 기준 장부 호출 기록 ∪ `judge_reuse` 호출 기록이 캐시라
   `current` 의 기준 장부 항목은 보낸 호출 0. `single` 은 `loop.judge` 를 끈 한 번 호출, `aligned` 는 묶음 판정 변형(`judge_variants/aligned`)으로 한 번 호출. 고쳐 쓰기·후보 고르기 없음.
   개발 묶음 행(`audits`)은 장부 위치 → 판정 입력 sha 순으로 기준 장부 항목에 잇고(GE53), 이어지지 않으면 개발 묶음 전용 항목(원문은 `chunks` 입력에서 조각 id 로 찾아 sha 대조 — GE85,
   못 찾으면 `chunk_absent`; 도구 훅 `judge_candidate_of` 로 판정 입력을 짓고 지금 검사기로 C1 을 다시 돌려 탈락이면 `c1_excluded`).
3. 망침 표본은 기준 장부와 같은 고르기(`probe_order`)로 같은 망친 글을 갈래 판정 칸에.

산출 `judge_rerun` 의 꼴(types.toml record + 이 판의 더함 — 계약 회차에 반영 요청):
- `rejudge.json` = {tool, contract_version, arm{name, mode, kind}, judge_model{…}, items_digest, limit|null, base{content_id, checker_version, gen_model},
  audits[{content_id}], checker_version, pack{id, version, request_digest, check_digest, variant_digest?}, gencore{version, tree_digest}, harness,
  counts{judged, pass, fail, incomplete, c1_excluded, unbuildable{<이유>: n}, joined_by{position, sha, none}}, tap{base_judge_keys, seen_judge_keys, base_digest, seen_digest},
  probe{n, caught, caught_by_kind, by_kind}|null, calls{sent, cached}}
- `items/` 줄 = {item_id, origin(base|audit|both), unit_id, attempt|null, unit_key|null, judge_input_sha256, text_sha256, row_ids[], c1{passed, reasons[]},
  outcome(pass|fail|incomplete), reasons[], checklist[], quotes_ok, call_keys[], tokens{prompt, completion, reasoning}, latency_ms, stratum} — item_id 순
  (`stratum` = 단위의 원천 갈래 — 판정 통과분 결함률의 층 가중(GE71)에 씀)
- `calls/` 줄 = generation_units 의 calls 꼴 그대로(판정 쪽 칸만 — cell = gen 이 하나도 없음)

열쇠 정의(설계 범위): `judge_input_sha256` = sha256(canonical{unit_id, assignment, text}) — 판정 칸이 받는 (단위·배정·글). `item_id` = sha256(unit_id ␟ attempt ␟ judge_input_sha256)
(개발 묶음 전용 항목은 attempt 자리에 `-`). `items_digest` = sha256(canonical(item_id 목록)).
"""

from __future__ import annotations

import asyncio
import dataclasses
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import GENCORE_VERSION, gencore_tree
from . import gencheck as GK
from . import packflow as PF
from .bound import F, M
from .canon import canonical, sha_hex
from .endpoint import PAIRED_ENDPOINT_ENV, endpoint_from_env
from .errors import AuthFailure, GenError
from .fake import FakeKnobs
from .flow import run_units
from .ledger import CallLedger
from .output import commit_outcomes
from .transport import Engine, EngineResult, HttpEngine, replay_setup

OUT_TYPE = "judge_rerun"
GEN_CELL_PREFIX = "gen"


# ───────────────────────────── 읽기 ─────────────────────────────


def read_rerun(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """judge_rerun 산출 읽기 — (머리, 항목 줄, 호출 줄)."""
    d = Path(d)
    return (
        F.read_json(d / "rejudge.json"),
        list(F.iter_shards(d / "items")),
        list(F.iter_shards(d / "calls")),
    )


def base_params(base_dir: Path) -> dict[str, Any]:
    """기준 장부의 `resolved_config` 파라미터 — 생성 쪽 값(문체·검사 켬 목록·후보 수·판정 칸 상한·시드)의 정본(GE55)."""
    return dict(M.read_resolved_config(Path(base_dir) / M.RESOLVED_CONFIG_NAME)["body"]["params"])


def judge_input_sha(
    unit_id: str, assignment: str, text: str, steps: Mapping[str, str] | None = None
) -> str:
    """판정 입력 sha — 여러 단계 묶음은 앞 단계 글(`steps`)도 판정 자리에 들어가므로 열쇠에 넣는다(gc-9 GE136). 비면 옛 식 그대로(한 단계 묶음 — 같은 sha)."""
    body: dict[str, Any] = {"unit_id": unit_id, "assignment": assignment, "text": text}
    if steps:
        body["steps"] = dict(sorted(steps.items()))
    return sha_hex(canonical(body))


def item_id_of(unit_id: str, attempt: int | None, jis: str) -> str:
    return "sha256:" + sha_hex(f"{unit_id}\x1f{'-' if attempt is None else attempt}\x1f{jis}")


def items_digest(items: Sequence[Mapping[str, Any]]) -> str:
    return sha_hex(canonical([it["item_id"] for it in items]))


def _key_digest(keys: set[str]) -> str:
    return sha_hex(canonical(sorted(keys)))


# ───────────────────────────── 갈래 실행기 ─────────────────────────────


class _NoGenEngine(Engine):
    """갈래 판정에서 생성 칸을 부르면 바로 멈추는 엔진(`rejudge.no_gen_calls` — 생성 글 고정)."""

    name = "no-gen"
    version = "no-gen-1"

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        raise GenError(
            "internal_error",
            "rejudge 가 생성 칸을 부르려 했습니다(생성 글은 고정 — 판정 칸만 다시 부름)",
            "rejudge.no_gen_calls",
        )

    async def get_json(self, path: str) -> dict[str, Any]:
        return {}

    def models_fingerprint(self, models: Mapping[str, Any]) -> str:
        return ""

    async def close(self) -> None:
        return None


def judge_variant_of(tool: Any, pack: Any, mode: str, registry: Any) -> PF.JudgeVariant | None:
    """갈래 방식 → 판정 변형. `aligned` 만 묶음 `judge_variants/aligned`(+ 변형 context 플러그인 — 등록표에서 이름으로) 를 쓴다."""
    if mode != "aligned":
        return None
    v = pack.variant(mode)
    ctxd = pack.variant_context(mode)
    names = list(ctxd.get("plugins") or [])
    infos = [registry.get("context", n) for n in names]
    schema = pack.schema(v["schema"]).obj
    return PF.JudgeVariant(
        name=mode,
        prompt=pack.read_text(v["prompt"]),
        schema=schema,
        final_tool=str(ctxd.get("final_tool") or "JudgeOut"),
        checklist=pack.variant_checklist(mode),
        context=tuple(i.fn for i in infos),
        digest=pack.variant_digest(mode, [i.closure_sha256 for i in infos]),
    )


def _arm_loop(loop: Mapping[str, Any], mode: str) -> dict[str, Any]:
    """갈래의 도구 반복 설정 — `single`·`aligned` 는 판정 칸을 한 번 호출로(`loop.judge.on = false`). 묶음 파일은 그대로(generate 지문 불변)."""
    out = {k: dict(v) for k, v in loop.items()}
    if mode in ("single", "aligned") and "judge" in out:
        out["judge"]["on"] = False
    return out


# ───────────────────────────── 1단계: 기준 재생 + 탭 ─────────────────────────────


@dataclasses.dataclass
class Tapped:
    ctx: Any
    text: str
    c1: Any
    attempt: int
    ukey: Callable[[int, str | None], str]


@dataclasses.dataclass
class BaseReplay:
    """기준 재생 결과 — 실행기·단위·결과·탭 항목·판정 쪽 장부가 지나간 호출 열쇠."""

    p: Any
    env: Any
    rt: Any
    units: list[Any]
    unit_by_id: dict[str, Any]
    outcomes: list[Any]
    tapped: list[Tapped]
    seen_keys: set[str]
    replay: Any


def replay_base(
    tool: Any, p: Any, out: Path, base: Any, chunks: Any, reg: Any, blk: Any
) -> BaseReplay:
    """기준 장부를 언제나 `replay` 로 다시 돌린다(파라미터 `engine` 과 무관 — GE55). 생성 쪽 파라미터는 기준 장부 `resolved_config` 에서."""
    raw = base_params(base.dir)
    for role in ("chunks", "registry", "blocklist"):
        raw[role] = getattr(p, role).model_dump()
    raw.update(engine="replay", reuse=p.base.model_dump())
    for k in ("audits", "base", "judge_reuse", "judge_arms", "judge_arm"):
        raw.pop(k, None)
    bp = tool.params_cls.model_validate(raw)
    from .gencli import held_of  # noqa: PLC0415 — gencli 가 이 모듈을 늦게 import(순환 피함)

    held, held_units = held_of(tool, reg)
    keys = {d["key"] for d in F.iter_shards(blk.dir / "derived")}
    extras = tool.extra_inputs(bp, out)
    prepared = tool.prepare(
        bp, chunks, held_units if held_units is not None else held, keys, extras
    )
    rs = replay_setup(base.dir, want_judge=True, replayed_from=base.content_id)
    calls = GK.read_calls(base.dir)
    ledger = CallLedger(
        rs.engine,
        tool=tool.name,
        base_seed=bp.seed,
        served_model=rs.endpoint.model,
        model_name=bp.model.name,
        reuse_calls=calls,
        abort_after=bp.abort_after_consecutive_failures,
    )
    env = prepared.make_env(ledger, rs.endpoint.max_len)
    from .endpoint import paired_choice  # noqa: PLC0415

    pc = paired_choice(bp.model.name, bp.paired_models, bp.paired_model_specs)
    if pc is None or rs.judge_engine is None or rs.judge_endpoint is None:
        raise GenError(
            "rejudge_params_mismatch",
            f"기준 장부 {base.content_id[14:26]} 에 교차 판정 짝이 없습니다 — 판정만 다시 하는 비교는 교차 판정(생성 Qwen → 판정 gpt-oss) 장부를 base 로",
            "rejudge.base_params_match",
        )
    jname, jspec = pc
    env.judge_ledger = CallLedger(
        rs.judge_engine,
        tool=tool.name,
        base_seed=bp.seed,
        served_model=rs.judge_endpoint.model,
        model_name=jname,
        reuse_calls=calls,
        abort_after=bp.abort_after_consecutive_failures,
    )
    env.judge_spec, env.judge_name = jspec, jname
    rt = tool.runtime_of(env, rs.engine)
    tapped: list[Tapped] = []

    def tap(ctx: Any, text: str, c1: Any, attempt: int, ukey: Any) -> None:
        tapped.append(Tapped(PF.snapshot_ctx(ctx), text, c1, attempt, ukey))

    rt = dataclasses.replace(rt, on_judge_input=tap)
    unit_by_id = {u.id: u for u in prepared.units}

    async def main() -> list[Any]:
        try:
            res = await run_units(
                prepared.units,
                lambda u: PF.run_pack_unit(rt, u),
                concurrency=rs.endpoint.max_concurrency,
            )
            tool.after_run(res, unit_by_id)
            await PF.run_pack_probes(dataclasses.replace(rt, on_judge_input=None), unit_by_id, res)
        finally:
            await rs.engine.close()
            await rs.judge_engine.close()
        return res

    done = asyncio.run(main())
    outcomes = sorted([*done, *prepared.skipped], key=lambda o: o.unit_id)
    cells = set(tool.judge_cells)
    seen = {r["call_key"] for r in env.judge_ledger.records if r["cell"] in cells}
    tapped.sort(key=lambda t: (t.ctx.unit.id, t.attempt))
    return BaseReplay(bp, env, rt, prepared.units, unit_by_id, outcomes, tapped, seen, rs)


def base_lines(base_dir: Path) -> dict[str, dict[str, Any]]:
    """기준 장부 단위 줄 — 흐름 단위 id → 줄(두 층 장부면 맨 아래 층)."""
    lines = list(F.iter_shards(Path(base_dir) / "units"))
    leaf = "slot" if any(ln.get("kind") == "slot" for ln in lines) else "unit"
    return {ln["id"]: ln for ln in lines if ln.get("kind", "unit") == leaf}


def replay_mismatch(
    outcomes: Sequence[Any], lines: Mapping[str, Mapping[str, Any]]
) -> list[tuple[str, Any, Any]]:
    """`rejudge.base_replays` — 재생한 단위 상태·탈락 이유가 장부 단위 줄과 같은가. 다른 것 (단위, 장부, 지금) 목록."""
    bad: list[tuple[str, Any, Any]] = []
    got = {o.unit_id: (o.status, o.stage, list(o.reasons)) for o in outcomes}
    for uid, ln in sorted(lines.items()):
        want = (ln.get("status"), ln.get("stage"), list(ln.get("reasons") or []))
        if ln.get("status") == "skipped" and uid not in got:
            continue  # 조각 층에서 건너뛴 단위(자리 장부에 줄만 있음)
        if got.get(uid) != want:
            bad.append((uid, want, got.get(uid)))
    for uid in sorted(set(got) - set(lines)):
        bad.append((uid, None, got[uid]))
    return bad


def base_judge_keys(base_dir: Path, cells: Sequence[str]) -> set[str]:
    """기준 장부 호출 기록에서 판정 쪽 칸(판정·망침·왕복)의 호출 열쇠 — 끝점 0번 검사(unit_id 없는 probe 줄)는 뺌."""
    return {
        r["call_key"]
        for r in F.iter_shards(Path(base_dir) / "calls")
        if r["cell"] in set(cells) and r.get("unit_id") is not None
    }


# ───────────────────────────── 2단계: 갈래 판정 ─────────────────────────────


def _outcome_of(jo: Any) -> str:
    r = jo.result
    if r.outcome == "pass":
        return "pass"
    if r.outcome == "c2.judge_incomplete" or jo.run_status == "transport":
        return "incomplete"
    return "fail"


def _reasons_of(jo: Any) -> list[str]:
    r = jo.result
    if r.outcome == "pass":
        return []
    if r.outcome == "fail":
        return list(r.reasons or [])
    return [r.outcome]


def _usage(rec: Mapping[str, Any]) -> tuple[int, int, int]:
    u = (rec.get("response") or {}).get("raw", {}).get("usage") or {}
    det = u.get("completion_tokens_details") or {}
    return (
        int(u.get("prompt_tokens") or 0),
        int(u.get("completion_tokens") or 0),
        int(det.get("reasoning_tokens") or 0),
    )


def _item_cost(
    keys: Sequence[str], by_key: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, int], float]:
    pt = ct = rt = 0
    lat = 0.0
    for k in keys:
        rec = by_key.get(k)
        if rec is None:
            continue
        a, b, c = _usage(rec)
        pt, ct, rt = pt + a, ct + b, rt + c
        lat += sum(float(x) for x in ((rec.get("http") or {}).get("latency_ms") or []))
    return {"prompt": pt, "completion": ct, "reasoning": rt}, round(lat, 1)


def _solve_keys(ctx: Any) -> list[str]:
    st = ctx.state
    return [k for s in (st.solves if st is not None else []) for k in s.call_keys]


@dataclasses.dataclass(frozen=True)
class Candidate:
    """도구 훅 `judge_candidate_of(rt, row, chunk_row, unit_by_id) -> Candidate | None` 의 결과 — 개발 묶음 행의 판정 입력(GE54).
    `unit` = 흐름 단위(도구 꼴 — 배정(문체·독자·꼴)은 행의 재구성 칸 값), `text` = 판정 칸이 받는 글, `axes` = 배정 축을 덮을 때만, `fields` = 구조 출력 칸(C1 재실행용),
    `steps` = 여러 단계 묶음의 앞 단계 글(단계 이름 → 글 — 예: 질문 → 응답 묶음의 질문, gc-9 E2). 있으면 판정 자리·C1 재실행 전에 되살린다."""

    unit: Any
    text: str
    axes: Mapping[str, str] | None = None
    fields: Mapping[str, Any] | None = None
    steps: Mapping[str, str] | None = None


@dataclasses.dataclass
class Item:
    item_id: str
    origin: str
    unit_id: str
    attempt: int | None
    unit_key: str | None
    jis: str
    text: str
    ctx: Any
    c1: Any
    c1_passed: bool
    c1_reasons: list[str]
    ukey: Callable[[int, str | None], str]
    stratum: str
    row_ids: list[str] = dataclasses.field(default_factory=list)


def _stratum(unit: Any) -> str:
    return str(getattr(unit, "stratum", "") or "")


def base_items(br: BaseReplay, lines: Mapping[str, Mapping[str, Any]]) -> list[Item]:
    """탭이 뽑은 판정 입력 → 기준 장부 항목(장부 위치 = (단위, 시도), 시도 열쇠 = 장부의 unit_key — GE75)."""
    out: list[Item] = []
    for t in br.tapped:
        u = t.ctx.unit
        jis = judge_input_sha(u.id, t.ctx.assignment, t.text, t.ctx.state.steps)
        atts = (lines.get(u.id) or {}).get("attempts") or []
        uk = next((a.get("unit_key") for a in atts if a.get("attempt") == t.attempt), None)
        out.append(
            Item(
                item_id=item_id_of(u.id, t.attempt, jis),
                origin="base",
                unit_id=u.id,
                attempt=t.attempt,
                unit_key=uk,
                jis=jis,
                text=t.text,
                ctx=t.ctx,
                c1=t.c1,
                c1_passed=True,
                c1_reasons=[],
                ukey=t.ukey,
                stratum=_stratum(u),
            )
        )
    return out


def _chunk_rows(chunks: Any) -> dict[str, dict[str, Any]]:
    """조각 입력의 줄 — 조각 id → 줄(원문은 언제나 chunks 입력에서만 — GE85)."""
    out: dict[str, dict[str, Any]] = {}
    for r in F.iter_shards(chunks.dir / "documents"):
        if r.get("id") is not None and isinstance(r.get("text"), str):
            out[str(r["id"])] = r
    return out


def audit_items(
    tool: Any,
    rt: Any,
    base_id: str,
    base: list[Item],
    audits: Sequence[Any],
    chunks: Any,
    judge_name: str,
    unit_by_id: Mapping[str, Any],
) -> tuple[list[Item], Counter[str], Counter[str], int]:
    """개발 묶음 행 → 기준 장부 항목에 잇거나(장부 위치 → 판정 입력 sha — GE53) 개발 묶음 전용 항목으로. (전용 항목, 재구성 불가 이유별 수, 이은 방법별 수, C1 재실행 탈락 수)."""
    from . import audit as AU  # noqa: PLC0415

    by_pos = {(it.unit_id, it.attempt): it for it in base}
    by_sha = {it.jis: it for it in base}
    by_id = {it.item_id: it for it in base}
    unb: Counter[str] = Counter()
    joined: Counter[str] = Counter({"position": 0, "sha": 0, "none": 0})
    c1_excluded = 0
    crow: dict[str, dict[str, Any]] | None = None
    dev: dict[str, Item] = {}
    for a in audits:
        _head, rows, _labels = AU.read_dev_audit(a.dir)
        for row in rows:
            ref = (row.get("origin") or {}).get("item_id")
            if ref:
                # 새 통과분 추가 라벨 행(층위 new_pass — 감사 열쇠가 판정 항목 id 를 가리킴, gc-8): 그 기준 장부 항목에만 붙고 개발 묶음 전용 항목을 짓지 않음
                if ref in by_id:
                    by_id[ref].row_ids.append(row["row_id"])
                    by_id[ref].origin = "both"
                    joined["position"] += 1
                else:
                    unb["label_only"] += 1
                continue
            if not row.get("buildable"):
                unb[str(row.get("unbuildable_reason") or "no_request_fields")] += 1
                continue
            if row.get("gen_model") and str(row["gen_model"]) == judge_name:
                unb["self_judged"] += 1
                continue
            o = row.get("origin") or {}
            if o.get("content_id") == base_id and (o.get("unit_id"), o.get("attempt")) in by_pos:
                it = by_pos[(o["unit_id"], o["attempt"])]
                it.row_ids.append(row["row_id"])
                it.origin = "both"
                joined["position"] += 1
                continue
            if crow is None:
                crow = _chunk_rows(chunks)
            ch = crow.get(str(row.get("chunk_id")))
            if ch is None or sha_hex(ch["text"]) != row.get("source_sha256"):
                unb["chunk_absent"] += 1  # 권리 규칙 — 원문은 chunks 입력에서만(GE85)
                continue
            if tool.judge_candidate_of is None:
                unb["no_request_fields"] += 1
                continue
            cand = tool.judge_candidate_of(rt, row, ch, unit_by_id)
            if cand is None:
                unb["no_request_fields"] += 1
                continue
            ctx = PF._make_ctx(rt, cand.unit)
            if cand.axes:
                ctx.axes = dict(cand.axes)
                own = getattr(cand.unit, "assignment", None)
                ctx.assignment = (
                    own if own else "/".join(f"{k}={ctx.axes[k]}" for k in sorted(ctx.axes))
                )
            PF.restore_steps(
                ctx, cand.steps
            )  # E2 — 앞 단계 글(여러 단계 묶음)을 판정 자리·C1 재실행에
            jis = judge_input_sha(cand.unit.id, ctx.assignment, cand.text, cand.steps)
            if jis in by_sha:
                it = by_sha[jis]
                it.row_ids.append(row["row_id"])
                it.origin = "both"
                joined["sha"] += 1
                continue
            joined["none"] += 1
            ctx.state.step = (rt.flow["generate"]["steps"][-1])["name"]
            ctx.state.attempt = 0
            ctx.state.text = cand.text
            ctx.state.memo["fields"] = cand.fields
            g = PF.GenAttempt(text=cand.text, fields=dict(cand.fields) if cand.fields else None)
            c1 = PF._c1(rt, ctx, g, cand.text, attempt=0)
            ctx.state.checked = c1.checked
            if c1.failed:
                c1_excluded += 1
                continue
            iid = item_id_of(cand.unit.id, None, jis)
            if iid in dev:
                dev[iid].row_ids.append(row["row_id"])
                continue
            dev[iid] = Item(
                item_id=iid,
                origin="audit",
                unit_id=cand.unit.id,
                attempt=None,
                unit_key=None,
                jis=jis,
                text=cand.text,
                ctx=ctx,
                c1=c1,
                c1_passed=True,
                c1_reasons=[],
                ukey=rt.unit_key(cand.unit, ctx.assignment),
                stratum=_stratum(cand.unit),
                row_ids=[row["row_id"]],
            )
    return list(dev.values()), unb, joined, c1_excluded


# ───────────────────────────── 명령 ─────────────────────────────


def _load(out: Path, role: str, ref: Any, typ: str, sample: bool = True) -> Any:
    return F.load_input(out, role, ref.model_dump(), expect_type=typ, consumer_is_sample=sample)


def run_rejudge(
    tool: Any,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    p = tool.params_cls.model_validate(raw)
    assert p.base and p.chunks and p.registry and p.blocklist and p.judge_arm and p.model
    s = p.limit is not None
    base = _load(out, "base", p.base, "generation_units")
    chunks = _load(out, "chunks", p.chunks, "source_chunks", s)
    reg = _load(out, "registry", p.registry, "id_registry", s)
    blk = _load(out, "blocklist", p.blocklist, "blocklist", s)
    audits = [_load(out, f"audits[{i}]", r, "gen_audit") for i, r in enumerate(p.audits or [])]
    jre = _load(out, "judge_reuse", p.judge_reuse, OUT_TYPE) if p.judge_reuse else None
    params = tool.params_for(p, "rejudge", p.engine)
    parents = [
        {"role": "base", "content_id": base.content_id},
        {"role": "chunks", "content_id": chunks.content_id},
        {"role": "registry", "content_id": reg.content_id},
        {"role": "blocklist", "content_id": blk.content_id},
        *({"role": "audits", "content_id": a.content_id} for a in audits),
        *([{"role": "judge_reuse", "content_id": jre.content_id}] if jre else []),
    ]
    body = F.resolved_body(
        role="rerun", command="rejudge", params=params, cache_ignore=tool.cache_ignore
    )
    versions = tool.engine_versions(p.engine, "agent")
    key = M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool.name,
        tool_version=tool.version,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        engine=p.engine,
        engine_versions=versions,
        contract_version=tool.contract_version,
        source_digest=M.tree_digest([F.SRC_DIR, tool.pack_dir], F.ROOT),
        seed=None,
    )
    name = str(
        (bundle.get("outputs") or {}).get("rerun") or f"{tool.name}-rejudge-{p.judge_arm.mode}"
    )
    hit = F.cached(out, key, name)
    if hit is not None:
        return {"rerun": hit.relative_to(out).as_posix(), "cached": {"rerun": True}}

    try:
        br = replay_base(tool, p, out, base, chunks, reg, blk)
    except GenError as e:
        if (
            e.error == "replay_miss"
        ):  # 지금 코드가 기준 장부에 없는 요청을 지음 = 기준 재생이 어긋남(판정 호출 전에 멈춤 — rejudge.base_replays)
            raise F.Fail(
                "rejudge_base_mismatch",
                f"기준 장부 {base.content_id[14:26]} 를 지금 코드로 재생했더니 장부에 없는 요청이 나왔습니다({e.message}). "
                "검사 규칙이 기준 장부 뒤에 바뀐 것입니다. 바뀌기 전 코드로 돌리거나, 지금 코드로 파일럿을 다시 만든 뒤 그 장부를 base 로",
                "rejudge.base_replays",
            ) from e
        raise F.Fail(e.error, e.message, e.item) from e
    lines = base_lines(base.dir)
    bad = replay_mismatch(br.outcomes, lines)
    if bad:
        uid, want, got = bad[0]
        raise F.Fail(
            "rejudge_base_mismatch",
            f"기준 장부 {base.content_id[14:26]} 를 지금 코드로 재생했더니 단위 {len(bad)} 개의 상태·탈락 이유가 장부와 다릅니다(첫 차이 {uid}: {want} → {got}). "
            "검사 규칙이 기준 장부 뒤에 바뀐 것입니다. 바뀌기 전 코드로 돌리거나, 지금 코드로 파일럿을 다시 만든 뒤 그 장부를 base 로",
            "rejudge.base_replays",
        )
    base_keys = base_judge_keys(base.dir, tool.judge_cells)

    # ── 갈래 실행기 — 같은 실행 환경, 판정 쪽 장부만 새 엔진(캐시 = 기준 장부 ∪ judge_reuse)
    mode = p.judge_arm.mode
    jname, jspec = br.env.judge_name, br.env.judge_spec
    reuse_calls = dict(GK.read_calls(base.dir))
    if jre is not None:
        reuse_calls.update(GK.read_calls(jre.dir))
    if p.engine == "replay":
        jeng: Engine = replay_setup(base.dir, want_judge=True).judge_engine  # type: ignore[assignment]
        jendpoint = br.replay.judge_endpoint
    elif p.engine == "fake":
        jendpoint = br.replay.judge_endpoint
        jeng = tool.fake_engine(FakeKnobs.from_env(), jendpoint.model)
    else:
        jendpoint = endpoint_from_env(var=PAIRED_ENDPOINT_ENV)
        jeng = HttpEngine(jendpoint, http_retries=p.http_retries)
    partial = out / "_partial" / key.split(":", 1)[-1] / "calls"
    jledger = CallLedger(
        jeng,
        tool=tool.name,
        base_seed=br.p.seed,
        served_model=br.replay.judge_endpoint.model,
        model_name=jname,
        partial_dir=partial,
        reuse_calls=reuse_calls,
        abort_after=p.abort_after_consecutive_failures,
    )
    guard = CallLedger(
        _NoGenEngine(),
        tool=tool.name,
        base_seed=br.p.seed,
        served_model=br.replay.endpoint.model,
        model_name=br.p.model.name,
    )
    variant = judge_variant_of(tool, tool.pack(), mode, tool.registry())
    rt_arm = dataclasses.replace(
        br.rt,
        ledger=guard,
        role_ledgers={"generator": [guard], "judge": [jledger]},
        loop=_arm_loop(br.rt.loop, mode),
        judge_variant=variant,
        on_judge_input=None,
    )

    items = base_items(br, lines)
    dev, unb, joined, c1_excluded = audit_items(
        tool, rt_arm, base.content_id, items, audits, chunks, jname, br.unit_by_id
    )
    items.sort(key=lambda it: it.item_id)
    dev.sort(key=lambda it: it.item_id)
    if p.limit is not None:  # GE58 — 판정 항목 수: 기준 장부 항목·개발 묶음 전용 항목 각각 앞 N
        items, dev = items[: p.limit], dev[: p.limit]
    all_items = sorted([*items, *dev], key=lambda it: it.item_id)

    async def one(it: Item) -> Any:
        ctx = PF.with_runtime(it.ctx, rt_arm)
        jo = await PF.judge_step(
            rt_arm, ctx, it.text, it.c1, 0 if it.attempt is None else it.attempt, it.ukey
        )
        return jo, _solve_keys(ctx)

    async def main() -> tuple[list[Any], dict[str, Any] | None]:
        try:
            res = await run_units(all_items, one, concurrency=jendpoint.max_concurrency)
            probe = await PF.run_pack_probes(rt_arm, br.unit_by_id, br.outcomes, limit=p.limit)
        finally:
            await jeng.close()
        return res, probe

    t_run = time.monotonic()
    try:
        results, probe = asyncio.run(main())
    except AuthFailure as e:
        raise F.Fail(
            "endpoint_auth_failed", f"판정 끝점이 인증을 거부했습니다: {e}", "endpoint.key_present"
        ) from e
    except GenError as e:
        raise F.Fail(e.error, e.message, e.item) from e
    wall = time.monotonic() - t_run

    calls = sorted(
        jledger.records,
        key=lambda r: (
            str(r["unit_id"] or ""),
            r["attempt"],
            PF_CELL_ORDER(r["cell"]),
            r["turn"],
            r["call_key"],
        ),
    )
    by_key = {r["call_key"]: r for r in calls}
    rows: list[dict[str, Any]] = []
    cnt: Counter[str] = Counter()
    for it, (jo, skeys) in zip(all_items, results, strict=True):
        oc = _outcome_of(jo)
        cnt[oc] += 1
        keys = [*skeys, *jo.call_keys]
        tok, lat = _item_cost(keys, by_key)
        r = jo.result
        rows.append(
            {
                "item_id": it.item_id,
                "origin": it.origin,
                "unit_id": it.unit_id,
                "attempt": it.attempt,
                "unit_key": it.unit_key,
                "judge_input_sha256": it.jis,
                "text_sha256": sha_hex(it.text),
                "row_ids": sorted(it.row_ids),
                "c1": {"passed": it.c1_passed, "reasons": it.c1_reasons},
                "outcome": oc,
                "reasons": _reasons_of(jo),
                "checklist": list(r.checklist or []),
                "quotes_ok": bool(r.quotes_ok),
                "call_keys": keys,
                "tokens": tok,
                "latency_ms": lat,
                "stratum": it.stratum,
            }
        )
    sent = int(jledger.counts.get("sent", 0))
    cached = sum(v for k, v in jledger.counts.items() if k.startswith("cached"))
    uj = F.read_json(base.dir / "units.json")
    pk = tool.pack()
    head = {
        "tool": tool.name,
        "contract_version": tool.contract_version,
        "arm": {"name": mode, "mode": mode, "kind": p.judge_arm.kind},
        "judge_model": {
            "name": jname,
            "family": jspec.family,
            "served_model": br.replay.judge_endpoint.model,
            "license": jspec.license,
            "request_fields": dict(jspec.request_fields or {}) or None,
        },
        "items_digest": items_digest(rows),
        "limit": p.limit,
        "base": {
            "content_id": base.content_id,
            "checker_version": uj.get("checker_version"),
            "gen_model": (uj.get("model") or {}).get("name"),
        },
        "audits": [{"content_id": a.content_id} for a in audits],
        "checker_version": br.env.checker_version(),
        "pack": {
            **pk.identity(),
            "check_digest": pk.check_digest,
            **({"variant_digest": variant.digest} if variant is not None else {}),
        },
        "gencore": {"version": GENCORE_VERSION, "tree_digest": gencore_tree()},
        "harness": br.env.harness_identity(),
        "counts": {
            "judged": len(rows),
            "pass": cnt.get("pass", 0),
            "fail": cnt.get("fail", 0),
            "incomplete": cnt.get("incomplete", 0),
            "c1_excluded": c1_excluded,
            "unbuildable": dict(sorted(unb.items())),
            "joined_by": dict(joined),
        },
        "tap": {
            "base_judge_keys": len(base_keys),
            "seen_judge_keys": len(br.seen_keys),
            "base_digest": _key_digest(base_keys),
            "seen_digest": _key_digest(br.seen_keys),
        },
        "probe": None
        if probe is None
        else {
            "n": probe["n"],
            "caught": probe["caught"],
            "caught_by_kind": probe["caught_by_kind"],
            "by_kind": probe["by_kind"],
        },
        "calls": {"sent": sent, "cached": cached},
    }
    pre = f"{tool.name}.rejudge"
    m: dict[str, Any] = {
        f"{pre}.counts": head["counts"],
        f"{pre}.calls": {**head["calls"], "wall_seconds": round(wall, 3)},
        f"{pre}.tap": {
            "base_judge_keys": len(base_keys),
            "seen_judge_keys": len(br.seen_keys),
            "missing": len(base_keys - br.seen_keys),
            "extra": len(br.seen_keys - base_keys),
        },
    }

    def write(d: Path) -> None:
        F.write_json(d / "rejudge.json", head)
        F.write_sharded(d / "items", rows, 2000)
        F.write_sharded(d / "calls", calls, 400)

    spec = {
        "role": "rerun",
        "type": OUT_TYPE,
        "name": name,
        "body": body,
        "parents": parents,
        "rights": F.rights_min([chunks.manifest]),
        "write": write,
        "key": key,
        "measures": m,
        "postcheck": lambda d, _sib: post_rerun(tool, d, out, p),
        "provenance": "synthetic",
    }
    done = commit_outcomes(
        out,
        [spec],
        ledger_tool=tool.name,
        tool_version=tool.version,
        contract_version=tool.contract_version,
        engine={"name": jeng.name, "versions": versions},
        argv=argv,
        bundle=bundle,
        command="rejudge",
        ignored={k: raw[k] for k in tool.cache_ignore if k in raw},
        meaning=tool.meaning,
    )
    import shutil  # noqa: PLC0415

    shutil.rmtree(out / "_partial" / key.split(":", 1)[-1], ignore_errors=True)
    return {"rerun": done["rerun"].relative_to(out).as_posix(), "cached": {"rerun": False}}


def PF_CELL_ORDER(cell: str) -> int:  # noqa: N802 — 호출 줄 정렬 열쇠(엔진 CELLS 순)
    from . import CELLS  # noqa: PLC0415

    return CELLS.index(cell)


# ───────────────────────────── precheck ─────────────────────────────


def rejudge_precheck(tool: Any, p: Any, out: Path, f: list[Any]) -> list[Any]:
    """`rejudge` 시작 전 전수 조사 — 입력·폐기·경계 재검사·권리·기준 장부(같은 도구·같은 입력·같은 판정 조건·교차 판정)·갈래·변형·묶음·재생·끝점(판정 역할)·프록시."""
    from . import audit as AU  # noqa: PLC0415

    try:
        s = p.limit is not None
        base = _load(out, "base", p.base, "generation_units")
        chunks = _load(out, "chunks", p.chunks, "source_chunks", s)
        reg = _load(out, "registry", p.registry, "id_registry", s)
        blk = _load(out, "blocklist", p.blocklist, "blocklist", s)
        audits = [_load(out, f"audits[{i}]", r, "gen_audit") for i, r in enumerate(p.audits or [])]
        jre = _load(out, "judge_reuse", p.judge_reuse, OUT_TYPE) if p.judge_reuse else None
    except F.Fail as e:
        return f + e.findings
    ins = [base, chunks, reg, blk, *audits, *([jre] if jre else [])]
    for why in F.revoked_problems(out, [i.content_id for i in ins]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for a in audits:  # 소비자 경계 재검사(GE86)
        for why in AU.dev_audit_boundary_problems(a.dir):
            f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"{a.ref}: {why}"))
    if jre is not None:
        for why in rerun_boundary_problems(jre.dir):
            f.append(F.Finding("inputs.boundary_recheck", "input_invalid", f"{jre.ref}: {why}"))
        jh = F.read_json(jre.dir / "rejudge.json") if (jre.dir / "rejudge.json").is_file() else {}
        if jh.get("tool") != tool.name:
            f.append(
                F.Finding(
                    "reuse.same_tool",
                    "input_invalid",
                    f"judge_reuse 는 같은 도구({tool.name})의 판정 장부여야 합니다(받은 도구 {jh.get('tool')!r})",
                )
            )
        elif (jh.get("base") or {}).get("content_id") != base.content_id:
            f.append(
                F.Finding(
                    "reuse.same_tool",
                    "input_invalid",
                    "judge_reuse 의 기준 장부가 이 run 의 base 와 다릅니다 — 같은 base 로 돌린 current 갈래 장부를 넣으세요",
                )
            )
    why = F.rights_action_problem(chunks, "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    f += base_findings(tool, p, base, chunks, reg, blk)
    f += arm_findings(tool, p)
    f += GK.proxy_findings()
    f += GK.pack_precheck(tool, out)
    f += GK.roles_findings(p)
    try:
        replay_setup(base.dir, want_judge=True)
    except GenError as e:
        f.append(F.Finding("replay.reuse_present", e.error, e.message))
    if p.engine == "openai_http":
        try:
            endpoint_from_env(var=PAIRED_ENDPOINT_ENV)
        except GenError as e:
            f.append(F.Finding(e.item or "endpoint.declared", e.error, e.message))
    return f


def base_findings(tool: Any, p: Any, base: Any, chunks: Any, reg: Any, blk: Any) -> list[Any]:
    """`rejudge.base_same_tool`·`base_same_inputs`·`base_params_match`(GE55·GE74)·`cross_model`(GE50)."""
    f: list[Any] = []
    uj = F.read_json(base.dir / "units.json") if (base.dir / "units.json").is_file() else {}
    if uj.get("tool") != tool.name:
        f.append(
            F.Finding(
                "rejudge.base_same_tool",
                "input_invalid",
                f"base 는 같은 도구({tool.name})의 단위 장부여야 합니다(받은 도구 {uj.get('tool')!r})",
            )
        )
        return f
    have = {x.get("role"): x.get("content_id") for x in uj.get("inputs") or []}
    for role, inp in (("chunks", chunks), ("registry", reg), ("blocklist", blk)):
        if have.get(role) != inp.content_id:
            f.append(
                F.Finding(
                    "rejudge.base_same_inputs",
                    "input_invalid",
                    f"{role} 가 기준 장부의 입력과 다릅니다(기준 {str(have.get(role))[14:26]} ≠ 지금 {inp.content_id[14:26]}) — 레시피의 판 고정 참조를 기준 장부 때 판으로",
                )
            )
    gen = (uj.get("model") or {}).get("name")
    jm = uj.get("judge_model") or {}
    bid = base.content_id[14:26]
    if p.model.name != gen:
        f.append(
            F.Finding(
                "rejudge.base_params_match",
                "rejudge_params_mismatch",
                f"이 run 의 생성 모델 {p.model.name!r} 이 기준 장부 {bid} 의 생성 모델 {gen!r} 과 다릅니다 — 레시피 each_model 목록을 기준 장부의 생성 모델로",
            )
        )
        return f
    jname = (p.paired_models or {}).get(gen)
    spec = (p.paired_model_specs or {}).get(jname) if jname else None
    now = (
        {
            "name": jname,
            "repo": spec.repo,
            "revision": spec.revision,
            "request_fields": dict(spec.request_fields or {}) or None,
        }
        if spec is not None
        else {"name": jname}
    )
    was = {k: jm.get(k) for k in ("name", "repo", "revision", "request_fields")}
    if not jm or now != was:
        f.append(
            F.Finding(
                "rejudge.base_params_match",
                "rejudge_params_mismatch",
                f"기준 장부 {bid} 는 생성 모델 {gen} 의 판정을 {jm.get('name')}({jm.get('request_fields')})로 했는데 지금 설정은 {jname}({now.get('request_fields')})입니다. "
                "판정 조건이 달라 기준 갈래가 캐시에 맞지 않습니다. config 의 교차 판정 짝·판정 모델 요청 칸을 기준 장부 때 값으로 맞춘 뒤 다시",
            )
        )
    if jname is not None and jname == gen:
        f.append(
            F.Finding(
                "rejudge.cross_model",
                "judge_self_judging",
                f"판정 모델 {jname} 이 기준 장부의 생성 모델과 같습니다(교차 판정 — D2-0453·D2-0478). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시",
            )
        )
    return f


def arm_findings(tool: Any, p: Any) -> list[Any]:
    """`rejudge.arm_allowed`(갈래 tools 에 이 도구가 있음 — 문답에 aligned 를 막음) · `rejudge.variant_declared`(aligned 면 묶음 변형 선언·폴더·플러그인 등록)."""
    f: list[Any] = []
    arm = p.judge_arm
    if arm.tools is not None and tool.name not in arm.tools:
        f.append(
            F.Finding(
                "rejudge.arm_allowed",
                "param_value_not_implemented",
                f"판정 갈래 {arm.mode} 은 이 도구({tool.name})에 열리지 않았습니다(갈래 tools = {arm.tools}) — 레시피에서 이 도구의 단계를 빼세요",
            )
        )
        return f
    if arm.mode == "aligned":
        try:
            judge_variant_of(tool, tool.pack(), arm.mode, tool.registry())
        except GenError as e:
            f.append(F.Finding("rejudge.variant_declared", e.error, e.message))
    return f


# ───────────────────────────── postcheck ─────────────────────────────

HEAD_KEYS = {
    "tool",
    "contract_version",
    "arm",
    "judge_model",
    "items_digest",
    "limit",
    "base",
    "audits",
    "checker_version",
    "pack",
    "gencore",
    "harness",
    "counts",
    "tap",
    "probe",
    "calls",
}
ITEM_KEYS = {
    "item_id",
    "origin",
    "unit_id",
    "attempt",
    "unit_key",
    "judge_input_sha256",
    "text_sha256",
    "row_ids",
    "c1",
    "outcome",
    "reasons",
    "checklist",
    "quotes_ok",
    "call_keys",
    "tokens",
    "latency_ms",
    "stratum",
}


def _f(item: str, msg: str) -> Any:
    return F.Finding(item, "postcheck_failed", msg)


def rerun_problems(d: Path, base_dir: Path | None, cells: Sequence[str] | None = None) -> list[Any]:
    """타입 checks(`rejudge.fields`·`items_order`·`calls.*`) + requires(`no_gen_calls`·`base_judge_covered`·`current_matches_base`). base_dir 가 없으면 기준 장부를 보는 requires 둘은 산출 안 값으로만."""
    try:
        head, items, calls = read_rerun(d)
    except (OSError, ValueError) as e:
        return [_f("rejudge.fields", f"판정 장부를 읽지 못함 — {type(e).__name__}: {e}")]
    f: list[Any] = []
    miss = sorted(HEAD_KEYS - set(head))
    if miss:
        return [_f("rejudge.fields", f"rejudge.json 에 없는 키 {miss}")]
    for it in items:
        if (
            set(it) != ITEM_KEYS
            or it["origin"] not in ("base", "audit", "both")
            or it["outcome"]
            not in (
                "pass",
                "fail",
                "incomplete",
            )
        ):
            f.append(
                _f(
                    "rejudge.fields",
                    f"항목 {str(it.get('item_id'))[:20]} 의 키·origin·outcome 이 어긋남",
                )
            )
            break
    cnt = Counter(it["outcome"] for it in items)
    c = head["counts"]
    if (c.get("judged"), c.get("pass"), c.get("fail"), c.get("incomplete")) != (
        len(items),
        cnt.get("pass", 0),
        cnt.get("fail", 0),
        cnt.get("incomplete", 0),
    ):
        f.append(_f("rejudge.fields", f"counts {c} ≠ 항목에서 센 값 {dict(cnt)}"))
    if head["items_digest"] != items_digest(items):
        f.append(_f("rejudge.fields", "items_digest 가 항목 id 목록과 다릅니다"))
    for it in items:
        jis = it["judge_input_sha256"]
        if it["item_id"] != item_id_of(it["unit_id"], it["attempt"], jis):
            f.append(
                _f(
                    "rejudge.fields",
                    f"item_id 를 (단위, 시도, 판정 입력 sha)로 다시 셈하니 다릅니다({it['item_id'][:20]})",
                )
            )
            break
    ids = [it["item_id"] for it in items]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        f.append(_f("rejudge.items_order", "항목이 item_id 순이 아니거나 중복입니다"))
    jm = head["judge_model"]
    f += GK.calls_problems(
        calls, {"model": {"served_model": jm["served_model"], "name": jm["name"]}}
    )
    known = {r["call_key"] for r in calls}
    for it in items:
        bad = GK.call_keys_resolve_problem(it["item_id"], it["call_keys"], known)
        if bad is not None:
            f.append(bad)
            break
    gens = [r for r in calls if str(r["cell"]).split(".")[0] == GEN_CELL_PREFIX]
    if gens:
        f.append(
            _f(
                "rejudge.no_gen_calls",
                f"호출 기록에 생성 칸 호출이 {len(gens)}건 있습니다(생성 글은 고정이어야 함)",
            )
        )
    tap = head["tap"]
    if tap.get("base_digest") != tap.get("seen_digest") or tap.get("base_judge_keys") != tap.get(
        "seen_judge_keys"
    ):
        f.append(
            _f(
                "rejudge.base_judge_covered",
                f"판정 탭이 지나간 판정·망침 호출 열쇠 {tap.get('seen_judge_keys')} 개가 기준 장부의 {tap.get('base_judge_keys')} 개와 같은 집합이 아닙니다",
            )
        )
    if base_dir is not None and cells is not None:
        want = base_judge_keys(base_dir, cells)
        if tap.get("base_judge_keys") != len(want) or tap.get("base_digest") != _key_digest(want):
            f.append(
                _f(
                    "rejudge.base_judge_covered",
                    "탭 머리의 기준 장부 열쇠 집합이 기준 장부 호출 기록과 다릅니다",
                )
            )
    if head["arm"]["mode"] == "current":
        f += current_problems(items, calls, base_dir)
    return f


def current_problems(
    items: Sequence[Mapping[str, Any]], calls: Sequence[Mapping[str, Any]], base_dir: Path | None
) -> list[Any]:
    """`rejudge.current_matches_base` — **기준 장부 항목에 대해**(GE93) 판정 결과가 장부와 100% 같고 그 항목의 호출은 모두 캐시(보낸 호출 0)."""
    f: list[Any] = []
    by_key = {r["call_key"]: r for r in calls}
    base_items_ = [it for it in items if it["origin"] in ("base", "both")]
    if base_dir is None:
        return f
    # 호출 기록 줄은 캐시로 재생해도 원래 바이트(cached 칸 = 거짓)라, 「보낸 호출 0」은 열쇠가 기준 장부 호출 기록에 있는지로 본다(장부가 캐시를 먼저 찾음)
    known = {r["call_key"] for r in F.iter_shards(Path(base_dir) / "calls")}
    sent = [k for it in base_items_ for k in it["call_keys"] if k not in known]
    if sent:
        f.append(
            _f(
                "rejudge.current_matches_base",
                f"current 갈래의 기준 장부 항목이 기준 장부에 없는 호출 {len(sent)}건을 보냈습니다(0 이어야 함)",
            )
        )
    lines = base_lines(base_dir)
    diff = 0
    first = None
    for it in base_items_:
        ln = lines.get(it["unit_id"]) or {}
        atts = ln.get("attempts") or []
        c2 = next(
            (a.get("c2") for a in atts if a.get("attempt") == it["attempt"] and a.get("c2")), None
        )
        if c2 is None and atts and atts[-1].get("attempt") == it["attempt"]:
            c2 = ln.get("c2")
        want = (
            None
            if c2 is None
            else (
                "pass"
                if c2.get("outcome") == "pass"
                else "incomplete"
                if c2.get("outcome") == "c2.judge_incomplete"
                else "fail"
            )
        )
        got = it["outcome"]
        same = (
            c2 is not None
            and want == got
            and list(c2.get("call_keys") or [])
            == [k for k in it["call_keys"] if (by_key.get(k) or {}).get("cell") != "roundtrip"]
        )
        if not same:
            diff += 1
            first = first or (it["unit_id"], it["attempt"], want, got)
    if diff:
        f.append(
            _f(
                "rejudge.current_matches_base",
                f"current 갈래의 기준 장부 항목 {diff}/{len(base_items_)} 개의 판정이 장부와 다릅니다(첫 차이 {first})",
            )
        )
    return f


def rerun_boundary_problems(d: Path) -> list[str]:
    """소비자 경계 재검사(`inputs.boundary_recheck` — GE86): 산출만으로 다시 셀 수 있는 타입 checks + requires(기준 장부를 다시 읽는 대조는 생산 때 postcheck 몫)."""
    return [f"{x.item}: {x.message}" for x in rerun_problems(Path(d), None)]


def post_rerun(tool: Any, d: Path, out: Path, p: Any) -> list[Any]:
    """postcheck — 타입 checks + requires 셋(기준 장부 대조 포함) + `gen.no_secrets` + `artifact.*`."""
    base_dir = None
    if p.base is not None:
        try:
            base_dir = F.art_dir(out, p.base.path)
        except (F.Fail, OSError):
            base_dir = None
    f = rerun_problems(Path(d), base_dir, tool.judge_cells)
    f += GK.secret_scan(Path(d))
    names = [f"{tool.name}.rejudge.{k}" for k in ("counts", "calls", "tap")]
    return f + F.common_postcheck(Path(d), names)


__all__ = [
    "OUT_TYPE",
    "Candidate",
    "base_judge_keys",
    "base_lines",
    "base_params",
    "item_id_of",
    "items_digest",
    "judge_input_sha",
    "judge_variant_of",
    "post_rerun",
    "read_rerun",
    "rejudge_precheck",
    "replay_base",
    "replay_mismatch",
    "rerun_boundary_problems",
    "rerun_problems",
    "run_rejudge",
]
