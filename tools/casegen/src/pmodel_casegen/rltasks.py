# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FM·M·NH·RC·V·VN)
"""`rl` 명령 — 판례 사안 적용 강화학습 과제(docs/tools/casegen.md §8.2 · 기존 타입 rl_tasks). 구현 회차 CG2.

- 대상: 판정 통과 레코드(case_sft_jsonl — 여럿) 가운데 `answer_kind ∈ {short, set, date, amount}` ∧ `answer_fixed_by = skeleton`(정답을 코드가 뼈대에서 계산 — 〔GA23〕).
  지금 꼴 목록(cg-forms-1)에서는 조문 집합(apply_article·confiscation)·날짜(repeat_date)·금액(amount_calc·amount_lookup). 객관식 4지는 우연 정답률 0.25 라 지시학습만.
- 보상 정답 `expected` = 레코드 `meta.case.gold`(자리 계획이 뼈대에서 계산한 값 — generate 사후 검사 `cg.recheck` 가 입력에서 다시 지어 대조) 를 검증기 꼴로:
  조문 집합 `set-f1-1{item: article}`(「법령 이름 제N조」 목록) · 날짜 `exact-1{norm: date}`(ISO 날짜) · 금액 `exact-1{norm: number}`(「N원」). 모델이 쓴 정답(`meta.case.answer`)은 쓰지 않는다.
- 우연 정답률 `task.chance`: 조문 집합 = 「가장 흔한 집합을 늘 답함」의 기대 F1(trainset `build.set_chance` 의 기계 사본 — trainset.md §6.3, 꼴마다 한 값) ·
  날짜·금액 = **기록 베끼기 확률**(과제마다 — 정답 값이 기록에 있으면 1 ÷ 기록 속 서로 다른 그 꼴 값 수, 없으면 0. 열린 답이라도 금액 찾기처럼 기록에 후보가
  한둘뿐이면 베끼기만으로 맞으므로 — data-engineer CG2 검증 ★3. 상수 전략의 몫은 0 = trainset `CHANCE_OPEN`).
  chance ≥ 0.25(mix 강화학습 문턱 — mix 는 넘는 과제를 입력 결함으로 거부)면 뺌(`dropped{chance_too_high}` — 조문 집합은 꼴째, 날짜·금액은 과제마다).
- 정답 법령 이름에 「및」·「또는」이 든 조문 집합 과제는 뺌(`dropped{verifier_law_name}`) — 검증기 `article-1` 이 띄어 쓴 「… 및 …」에서 이름을 잘라 맞게 답해도 보상이 0(㉠ 정보통신망법).
- 표본 generate 산출(`gen.use = pilot_only`)은 rl 도 표본(`--limit`)으로만 — 시범분이 전체 강화학습 과제로 넘어가지 않게(시작 전 `inputs.records_use`).
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import _frame as F
from . import casecheck as CC
from . import forms as FM
from . import nearhash as NH
from . import reccheck as RC
from ._vendor import manifest as M
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import norms as VN
from .params import CasegenParams

ROLE = "tasks"
NAME = "casegen-rl-tasks"
RL_RULE = "cg-rl-1"
#: 강화학습 대상 답 꼴(계약 §8.2) — choice 는 우연 정답률 0.25 라 지시학습만
RL_KINDS = ("short", "set", "date", "amount")
#: mix 강화학습 문턱(trainset 계약 상수 < 0.25 — mix rlmix.RL_CHANCE_MAX 와 같은 값. 넘는 과제가 있으면 mix 가 입력 결함으로 거부)
CHANCE_MAX = 0.25
#: 열린 답(날짜·금액)의 우연 정답률(trainset CHANCE_OPEN)
CHANCE_OPEN = 0.0
#: 검증기 article-1 이 띄어 쓴 법령 이름을 자르는 낱말(norms._LAW_SEP 의 「\\s(및|또는|와|과)\\s」 가운데 법령 이름에 실제로 드는 것)
_SPLIT_WORDS = ("및", "또는")
DROP_REASONS = ("not_rl_form", "no_gold", "verifier_law_name", "chance_too_high")
USED = ("records", "verifier", "seed", "limit", "log_level")
CACHE_IGNORE = ("log_level",)
TASK_META_KEYS = (
    "source",
    "source_doc_id",
    "unit_key",
    "group_id",
    "split",
    "rule_version",
    "qa",
    "task",
    "qa_ref",
    "context",
    "exposure_key",
    "reward",
)
REFS = ("exact-1", "set-f1-1")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def is_rl_form(form: str) -> bool:
    return FM.fixed_by(form) == "skeleton" and FM.answer_kind(form) in RL_KINDS


def reward_of(form: str, gold: Mapping[str, Any]) -> tuple[str, dict[str, Any], Any] | None:
    """(검증기 이름, 인수, expected) — 뼈대 정답 gold(자리 계획 꼴 {kind, …})에서. 꼴이 안 맞으면 None."""
    kind = FM.answer_kind(form)
    if kind == "set" and gold.get("kind") == "articles" and gold.get("keys"):
        return "set-f1-1", {"item": "article"}, [str(k).replace("|", " ") for k in gold["keys"]]
    if kind == "date" and gold.get("kind") == "date" and gold.get("value"):
        return "exact-1", {"norm": "date"}, str(gold["value"])
    if kind == "amount" and gold.get("kind") == "amount" and gold.get("value") is not None:
        return "exact-1", {"norm": "number"}, f"{int(gold['value'])}원"
    return None


def law_name_splits(expected: Sequence[str]) -> bool:
    return any(w in str(e).split(" ", 1)[0] for e in expected for w in _SPLIT_WORDS)


def set_chance(expected: list[list[str]], item: str = "article") -> float:
    """집합 과제의 우연 정답률 — 「가장 흔한 집합을 늘 답함」 전략의 기대 F1(trainset build.set_chance 의 기계 사본 — trainset.md §6.3). 같은 수면 열쇠 글 순으로 앞."""
    if not expected:
        return 0.0
    keysets = [frozenset(VN.item_keys(e, item)) for e in expected]
    cnt = Counter(keysets)
    top = min(cnt, key=lambda s: (-cnt[s], sorted(s)))
    return round(sum(VN.f1(set(top), set(s)) for s in keysets) / len(keysets), 6)


def record_text(user: str) -> str:
    return user.split("<기록>\n", 1)[-1].split("\n</기록>", 1)[0]


def copy_chance(args: Mapping[str, Any], expected: Any, user: str) -> float:
    """날짜·금액 과제의 기록 베끼기 확률 — 정답 값이 기록에 있으면 1 ÷ 기록 속 서로 다른 그 꼴 값 수, 없으면 0(CHANCE_OPEN)."""
    rec = record_text(user)
    if args.get("norm") == "number":
        vals: set[Any] = set(CC.amounts(rec))
        want: Any = int(str(expected).removesuffix("원"))
    else:
        vals = {d for d in CC.dates(rec) if d[2] is not None}
        want = CC.iso_tuple(str(expected))
    return round(1 / len(vals), 6) if want in vals else CHANCE_OPEN


def task_record(
    r: Mapping[str, Any], ref: str, args: Mapping[str, Any], expected: Any, chance: float
) -> dict[str, Any]:
    m, c = r["meta"], r["meta"]["case"]
    info = V.REGISTRY[ref]
    assert info.gold is not None
    user = str(r["messages"][0]["content"])
    return {
        "id": r["id"],
        "task_name": r["task_name"],
        "messages": [{"role": "user", "content": user}],
        "meta": {
            "source": m["source"],
            "source_doc_id": m["source_doc_id"],
            "unit_key": m["unit_key"],
            "group_id": m["group_id"],
            "split": "train",
            "rule_version": RL_RULE,
            "qa": {"question": user, "answer": info.gold(expected, args)},
            "task": {
                "family": "case",
                "form": c["form"],
                "share_tags": list(m["task"]["share_tags"]),
                "chance": chance,
            },
            "qa_ref": None,
            "context": {"doc_id": None, "mode": "none", "chars": 0},
            "exposure_key": m["exposure_key"],
            "reward": {
                "verifier_ref": info.ref,
                "verifier_sha256": info.source_sha256,
                "family": info.family,
                "expected": expected,
                "args": dict(args),
            },
        },
    }


def build(
    records: Iterable[Mapping[str, Any]], *, seed: int, limit: int | None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """레코드 → 과제(결정적 — id 순). limit 이 있으면 대상 과제를 sha256(`cg-rl:<seed>:<id>`) 순 앞 N(표본)."""
    dropped: dict[str, Counter[str]] = defaultdict(Counter)
    cand: dict[str, list[tuple[Mapping[str, Any], str, dict[str, Any], Any]]] = defaultdict(list)
    n_in = 0
    for r in records:
        n_in += 1
        c = r["meta"]["case"]
        form = str(c["form"])
        if not is_rl_form(form):
            dropped[form]["not_rl_form"] += 1
            continue
        rw = reward_of(form, c.get("gold") or {})
        if rw is None:
            dropped[form]["no_gold"] += 1
            continue
        ref, args, expected = rw
        if ref == "set-f1-1" and law_name_splits(expected):
            dropped[form]["verifier_law_name"] += 1
            continue
        cand[form].append((r, ref, args, expected))
    if limit is not None:
        keep = {
            str(x[0]["id"])
            for x in sorted(
                (x for xs in cand.values() for x in xs),
                key=lambda x: sha(f"cg-rl:{seed}:{x[0]['id']}"),
            )[:limit]
        }
        cand = defaultdict(
            list, {f: [x for x in xs if str(x[0]["id"]) in keep] for f, xs in cand.items()}
        )
    tasks: list[dict[str, Any]] = []
    chance_of: dict[str, float] = {}
    for form in sorted(cand):
        xs = cand[form]
        if not xs:
            continue
        if xs[0][1] == "set-f1-1":
            ch = set_chance([list(x[3]) for x in xs], "article")
            chance_of[form] = ch
            if ch >= CHANCE_MAX:
                dropped[form]["chance_too_high"] += len(xs)
                continue
            tasks += [task_record(r, ref, args, exp, ch) for r, ref, args, exp in xs]
            continue
        each = [copy_chance(x[2], x[3], str(x[0]["messages"][0]["content"])) for x in xs]
        chance_of[form] = max(
            each
        )  # 날짜·금액 꼴은 과제마다 — measure 는 그 꼴의 최댓값(뺀 과제 포함)
        for x, ch in zip(xs, each, strict=True):
            if ch >= CHANCE_MAX:
                dropped[form]["chance_too_high"] += 1
                continue
            r, ref, args, exp = x
            tasks.append(task_record(r, ref, args, exp, ch))
    tasks.sort(key=lambda t: t["id"])
    by_kind = Counter(FM.answer_kind(t["meta"]["task"]["form"]) for t in tasks)
    info = {
        "records_in": n_in,
        "tasks": len(tasks),
        "by_form": dict(sorted(Counter(t["meta"]["task"]["form"] for t in tasks).items())),
        "by_kind": dict(sorted(by_kind.items())),
        "chance": dict(sorted(chance_of.items())),
        "chance_max": CHANCE_MAX,
        "dropped": {f: dict(sorted(v.items())) for f, v in sorted(dropped.items())},
    }
    return tasks, info


# ───────────────────────────── 입력 ─────────────────────────────


class RLInputs:
    """records(여럿)·verifier + records 의 parent 보존 목록·차단목록(split.* 독립 재셈의 재료)."""

    def __init__(self, out: Path, p: CasegenParams) -> None:
        s = p.limit is not None
        assert p.records and p.verifier is not None
        self.recs = [
            F.load_input(
                out,
                f"records[{i}]",
                r.model_dump(),
                expect_type="case_sft_jsonl",
                consumer_is_sample=s,
            )
            for i, r in enumerate(p.records)
        ]
        self.ver = F.load_input(
            out, "verifier", p.verifier.model_dump(), expect_type="verifier", consumer_is_sample=s
        )
        self.bundle = F.read_json(self.ver.dir / "verifiers.json")
        self.held_docs: set[str] = set()
        self.held_items: set[tuple[str, str]] = set()
        self.keys: set[str] = set()
        self.missing_parents: list[str] = []
        for ri in self.recs:
            pr = {x["role"]: x["content_id"] for x in ri.manifest.get("parents") or []}
            for role in ("registry", "blocklist"):
                d = F.find_artifact(out, str(pr.get(role))) if pr.get(role) else None
                if d is None:
                    self.missing_parents.append(f"{ri.role} 의 {role}")
                    continue
                if role == "registry":
                    units = list(F.iter_shards(d / "units"))
                    self.held_docs |= {str(u["doc_id"]) for u in units}
                    self.held_items |= {
                        (str(u["doc_id"]), str(u["item_key"]))
                        for u in units
                        if u.get("item_key") is not None
                    }
                else:
                    self.keys |= {x["key"] for x in F.iter_shards(d / "derived")}

    def records(self) -> Iterable[dict[str, Any]]:
        for ri in self.recs:
            yield from F.iter_shards(ri.dir / "records")


def bundle_problems(bundle: Mapping[str, Any]) -> list[str]:
    """`inputs.verifier_bundle` — 쓰는 검증기(exact-1·set-f1-1)가 묶음에 같은 지문으로 있고 사전 검증 셋을 모두 통과(verifier requires verifier.probes_all_pass)."""
    have = {str(v.get("ref")): v for v in bundle.get("verifiers") or []}
    out = []
    for ref in REFS:
        v = have.get(ref)
        if v is None:
            out.append(f"검증기 {ref} 가 묶음에 없음")
            continue
        if v.get("sha256") != V.REGISTRY[ref].source_sha256:
            out.append(
                f"검증기 {ref} 지문이 이 도구 사본과 다름(묶음 {str(v.get('sha256'))[:12]} ≠ 사본 {V.REGISTRY[ref].source_sha256[:12]})"
            )
        fam = V.REGISTRY[ref].family
        if ref not in (bundle.get("aliases") or {}).get(str(fam), []):
            out.append(f"보상 갈래 {fam} 의 별칭표에 {ref} 가 없음")
        pr = ((bundle.get("probes") or {}).get(ref) or {}).get("by_kind") or {}
        if not pr or any(
            int(c.get("n") or 0) < 1 or c.get("pass") != c.get("n") for c in pr.values()
        ):
            out.append(f"검증기 {ref} 사전 검증 셋이 전부 통과하지 않음")
    return out


def precheck(p: CasegenParams, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    try:
        ri = RLInputs(out, p)
    except F.Fail as e:
        return e.findings
    for why in F.revoked_problems(out, [*(r.content_id for r in ri.recs), ri.ver.content_id]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    for why in bundle_problems(ri.bundle):
        f.append(F.Finding("inputs.verifier_bundle", "input_invalid", why))
    for x in ri.missing_parents:
        f.append(
            F.Finding(
                "inputs.manifest",
                "input_missing",
                f"{x}(parent)를 출력 루트에서 찾지 못합니다 — split 재셈 재료",
            )
        )
    if p.limit is None:
        pilot = [r.role for r in ri.recs if _first_use(r) == "pilot_only"]
        if pilot:
            f.append(
                F.Finding(
                    "inputs.records_use",
                    "input_invalid",
                    f"입력 {', '.join(pilot)} 은 시범 산출(gen.use = pilot_only)입니다 — 시범분은 전체 강화학습 과제로 넘기지 않습니다. 표본으로 시험하려면 `--limit <N>` 을 붙입니다",
                )
            )
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def _first_use(ri: F.Input) -> str | None:
    for r in F.iter_shards(ri.dir / "records"):
        return str(((r.get("meta") or {}).get("gen") or {}).get("use"))
    return None


# ───────────────────────────── 사후 검사 ─────────────────────────────


def _f(item: str, msg: str) -> F.Finding:
    return F.Finding(item, "postcheck_failed", msg)


def task_checks(
    tasks: Sequence[Mapping[str, Any]],
    *,
    sources: Mapping[str, Mapping[str, Any]],
    held_docs: set[str],
    held_items: set[tuple[str, str]],
    keys: set[str],
    bundle: Mapping[str, Any],
    chance: Mapping[str, Any],
) -> list[F.Finding]:
    """rl_tasks checks·requires 전수 + 도구 고유(cg.rl_gold_from_skeleton·cg.rl_chance_below·cg.rl_from_records)."""
    f: list[F.Finding] = []
    seen: set[str] = set()
    prev: str | None = None
    aliases = {str(k): [str(x) for x in v] for k, v in (bundle.get("aliases") or {}).items()}
    have = {(v.get("ref"), v.get("sha256")) for v in bundle.get("verifiers") or []}
    for t in tasks:
        tid, meta = t.get("id"), t.get("meta")
        if not (
            isinstance(tid, str)
            and tid
            and isinstance(t.get("task_name"), str)
            and isinstance(meta, Mapping)
            and tuple(sorted(meta)) == tuple(sorted(TASK_META_KEYS))
        ):
            f.append(_f("record.required_fields", f"{tid!r}: id·task_name·meta 칸 꼴이 아님"))
            continue
        if tid in seen:
            f.append(_f("record.id_unique", f"id {tid!r} 가 중복"))
        seen.add(tid)
        if prev is not None and not prev < tid:
            f.append(_f("record.order_by_id", f"순서 어긋남: {prev!r} 다음 {tid!r}"))
        prev = tid
        if not RC._all_nfc(t):  # noqa: SLF001 — 같은 도구 안 공용 함수
            f.append(_f("text.nfc", f"{tid}: NFC 가 아닌 글"))
        msgs = t.get("messages")
        if not (
            isinstance(msgs, list)
            and len(msgs) == 1
            and isinstance(msgs[0], Mapping)
            and msgs[0].get("role") == "user"
            and isinstance(msgs[0].get("content"), str)
            and msgs[0]["content"]
        ):
            f.append(_f("messages.prompt_roles", f"{tid}: messages 가 user 한 턴이 아님"))
            continue
        rw, task = meta["reward"], meta["task"]
        if not (
            isinstance(rw, Mapping)
            and rw.get("verifier_ref") in V.REGISTRY
            and isinstance(rw.get("verifier_sha256"), str)
            and len(rw["verifier_sha256"]) == 64
            and rw.get("family") in aliases
            and rw.get("expected") not in (None, "", [], {})
            and isinstance(rw.get("args"), Mapping)
            and isinstance(task, Mapping)
            and isinstance(task.get("chance"), int | float)
        ):
            f.append(_f("reward.fields", f"{tid}: meta.reward·task.chance 꼴이 틀림"))
            continue
        if (rw["verifier_ref"], rw["verifier_sha256"]) not in have or rw[
            "verifier_ref"
        ] not in aliases.get(rw["family"], []):
            f.append(
                _f(
                    "reward.verifier_in_bundle",
                    f"{tid}: ({rw['verifier_ref']}, sha) 가 묶음·별칭표에 없음",
                )
            )
        info = V.REGISTRY[rw["verifier_ref"]]
        try:
            ok = (
                info.gold is not None
                and info.fn(info.gold(rw["expected"], rw["args"]), rw["expected"], rw["args"]).match
            )
        except Exception as e:  # noqa: BLE001 — 검증기 예외는 그 과제의 실패
            ok = False
            f.append(
                _f("reward.gold_passes", f"{tid}: 정답 렌더 검증 중 예외 {type(e).__name__}: {e}")
            )
        if not ok:
            f.append(
                _f(
                    "reward.gold_passes",
                    f"{tid}: 정답 렌더가 검증기 {rw['verifier_ref']} 에서 불일치",
                )
            )
        sd, uk = meta.get("source_doc_id"), meta.get("unit_key")
        if sd in held_docs:
            f.append(_f("split.no_registered_units", f"{tid}: 문서 {sd} 는 보존 목록 단위"))
            f.append(_f("split.no_registered_docs", f"{tid}: 문서 {sd} 는 보존 목록 문서"))
        if (sd, uk) in held_items:
            f.append(_f("split.no_registered_records", f"{tid}: 항목 ({sd}, {uk}) 은 보존 단위"))
        user = msgs[0]["content"]
        stem = user.split("</기록>", 1)[-1].strip().split("\n", 1)[0]
        if NH.key_question(stem) in keys or NH.key_question(user) in keys:
            f.append(
                _f("split.no_blocklist_hit", f"{tid}: 질문 norm-1 열쇠가 차단목록 파생 층에 있음")
            )
        src = sources.get(tid)
        if (
            src is None
            or src["meta"]["source_doc_id"] != sd
            or str(src["messages"][0]["content"]) != user
        ):
            f.append(
                _f("record.lineage", f"{tid}: 같은 id·원천 판결·사용자 턴의 입력 레코드가 없음")
            )
            continue
        c = src["meta"]["case"]
        want = (
            reward_of(str(c["form"]), c.get("gold") or {}) if is_rl_form(str(c["form"])) else None
        )
        if (
            want is None
            or c.get("answer_fixed_by") != "skeleton"
            or (want[0], want[1], want[2]) != (rw["verifier_ref"], dict(rw["args"]), rw["expected"])
        ):
            f.append(
                _f(
                    "cg.rl_gold_from_skeleton",
                    f"{tid}: expected 가 입력 레코드의 뼈대 정답(meta.case.gold — skeleton 꼴)에서 다시 지은 값과 다름",
                )
            )
        ch = task["chance"]
        want_ch = (
            chance.get(str(task.get("form")))
            if rw["verifier_ref"] == "set-f1-1"
            else copy_chance(rw["args"], rw["expected"], user)
        )
        if ch >= CHANCE_MAX or want_ch != ch:
            f.append(
                _f(
                    "cg.rl_chance_below",
                    f"{tid}: task.chance {ch} — 문턱 {CHANCE_MAX} 이상이거나 다시 셈한 값 {want_ch}(조문 집합 = measure 꼴 값 · 날짜·금액 = 기록 베끼기 확률)과 다름",
                )
            )
    return f


def post_tasks(
    d: Path, out: Path, p: CasegenParams, want: list[dict[str, Any]] | None = None
) -> list[F.Finding]:
    from . import checks as C  # noqa: PLC0415

    f: list[F.Finding] = []
    rows = RC.read_records(d, f)
    ri = RLInputs(out, p)
    sources: dict[str, Mapping[str, Any]] = {}
    for r in ri.records():
        sources.setdefault(str(r["id"]), r)
    if want is None:
        want, _info = build(list(sources.values()), seed=p.seed, limit=p.limit)
    if rows != want:
        f.append(_f("cg.rl_from_records", "입력 레코드에서 다시 지은 과제가 산출과 다릅니다"))
    for x in ri.missing_parents:
        f.append(
            _f("split.no_registered_units", f"{x}(parent)를 찾지 못해 보존·차단목록 재셈을 못 함")
        )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    f += task_checks(
        rows,
        sources=sources,
        held_docs=ri.held_docs,
        held_items=ri.held_items,
        keys=ri.keys,
        bundle=ri.bundle,
        chance=((ms.get("casegen.rl") or {}).get("chance") or {}),
    )
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("casegen.no_absolute_paths", x))
    return f + F.common_postcheck(d, C.MEASURE_NAMES)


# ───────────────────────────── 실행 ─────────────────────────────


def run_rl(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import checks as C  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415

    p = CasegenParams.model_validate(raw)
    params = {k: v for k, v in p.model_dump(mode="json").items() if k in USED}
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    ri = RLInputs(out, p)
    parents = [{"role": "records", "content_id": r.content_id} for r in ri.recs] + [
        {"role": "verifier", "content_id": ri.ver.content_id}
    ]
    body = F.resolved_body(role=ROLE, command="rl", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or NAME)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    recs = list(ri.records())
    tasks, info = build(recs, seed=p.seed, limit=p.limit)
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["casegen.rl"] = info
    m.update(
        F.sample_measures(
            prefix="casegen",
            sample=(
                {
                    "limit": p.limit,
                    "units_in": info["records_in"],
                    "units_taken": info["records_in"],
                }
                if p.limit is not None
                else None
            ),
            inputs=ri.recs,
            by="과제",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    oc = F.Outcome(
        ROLE,
        "rl_tasks",
        name,
        body,
        parents,
        F.rights_min([r.manifest for r in ri.recs]),
        lambda d: F.write_sharded(d / "records", tasks),
        lambda d: post_tasks(d, out, p, tasks),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="rl",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


__all__ = [
    "CHANCE_MAX",
    "NAME",
    "RL_KINDS",
    "build",
    "bundle_problems",
    "is_rl_form",
    "post_tasks",
    "precheck",
    "reward_of",
    "run_rl",
    "set_chance",
    "task_checks",
]
