# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FC·G)
"""다르게쓰기 고유 로직 — 변종 배정·skill 고르기·생성/판정 칸·도구·C1 검사·망침 표본(docs/tools/rephrase.md §3, 생성 공통 §G3·§G6)."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import importlib.metadata
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import diversity as D
from . import factcheck as FC
from . import gencore as G
from . import rpcheck as RC
from . import sentcheck as SCK
from .params import STYLES_IMPLEMENTED, RephraseParams

TOOL = "rephrase"
FINAL_GEN = "RephraseOut"
FINAL_JUDGE = "JudgeOut"
PKG = Path(__file__).resolve().parent
SKILLS_DIR = PKG.parents[1] / "skills"
PROMPT_DIR = PKG / "prompts"
PROMPT_GEN_ID, PROMPT_JUDGE_ID = "rp-6", "rj-8"
LEGAL_STRATA = ("law", "admrule")
STRATA_ALL = ("law", "admrule", "precedent", "manual", "textbook", "kci")
#: 판 2.13(D2-0469 ⑤) 판정 점검 목록(일곱 항목) — 열세 항목을 뜻이 겹치는 것끼리 합침: facts_kept+list_items · conditions+proviso(+한정어) · strength(modality+negation+hedges_kept) ·
#: numbers(연도·기간 오독만) · legal_terms_kept · nothing_added(+no_added_structure) · natural_korean(+no_format_artifacts). 한 항목이라도 ok=false 면 fail(check_judge). gencore 의 V2(열세 항목)는 건드리지 않음(qagen 과 같은 사본)
RJ_CHECKLIST_V3 = (
    "facts_kept",  # 원문의 모든 문장·사실·항목이 있음(목록·표 항목 수 포함)
    "conditions",  # 조건·요건·「다만」 단서·한정어가 그대로
    "strength",  # 의무·허용·금지·간주·단정·정도어·완곡·권장어·부정/긍정의 세기가 같음
    "numbers",  # 숫자·날짜·기간·경계어의 뜻이 그대로(연도 오독·기간 단위 바꿈)
    "legal_terms_kept",  # 개정 문언·법률 용어·정의어·인용 글자가 다른 말로 바뀌지 않음
    "nothing_added",  # 원문에 없는 결론·제목·사실·평가·구조 표지가 더해지지 않음
    "natural_korean",  # 한국어가 자연스럽고 형식 찌꺼기가 없음
)
GEN_SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        # 판 2.5 — 고정 점검 목록을 verdict 앞에서 항목마다 채우게 함(생각을 끈 모델도 판정 전에 원문에 대 보는 칸이 생김). 한 항목이라도 ok=false 면 fail(check_judge)
        "checklist": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string", "enum": list(RJ_CHECKLIST_V3)},
                    "ok": {"type": "boolean"},
                },
                "required": ["item", "ok"],
                "additionalProperties": False,
            },
        },
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "reasons": {"type": "array", "items": {"type": "string", "enum": list(G.RJ_REASONS_V1)}},
        "quotes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"claim": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["claim", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["checklist", "verdict", "reasons", "quotes"],
    "additionalProperties": False,
}
C1_IDS = (
    "c1.form_parse",
    "c1.refusal",
    "c1.empty_form",
    "c1.think_leak",
    "c1.truncated",
    "c1.call_limit",
    *RC.PARENTS,  # 판 2.13 — 합친 15개(boundary_pairs·proviso·truncation·joined_words·qualifiers 는 다른 검사의 한 갈래로 들어감)
    "rp.eval_match",
    D.CHECK_ID,  # 판 2.11 — config fact_checks 에 diversity 가 있을 때만 c1 표에 나옴(c1_of 가 아니면 지움)
)
CHECK_SHORT = {
    "numbers": "rp.numbers",
    "polarity": "rp.polarity",
    "modality": "rp.modality",
    "fluency": "rp.fluency",
    "conditions": "rp.conditions",
    "table_rows": "rp.table_rows",
    "hedges": "rp.hedges",
    "legal_terms": "rp.legal_terms",
    "diversity": "rp.diversity",
    # 판 2.13 — 합친 검사의 옛 이름은 별칭(합친 검사를 켬)
    "proviso": "rp.conditions",
    "truncation": "rp.fluency",
    "joined_words": "rp.fluency",
    "qualifiers": "rp.hedges",
}
#: 독자 → 목적 문장(판 2.11 — 이름표만 넘기면 다양성을 못 만듦: 독자마다 설명의 초점·순서가 달라지게 목적을 말함. 새 의무·허용·사실은 만들지 않는다는 금지를 함께 둠)
AUDIENCE_PURPOSE = {
    "officer": "현장 경찰관이 이 내용을 현장에서 적용할 때 무엇을 어떤 순서로 확인하는지 알도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
    "examinee": "수험생이 요건과 예외를 구별해 정리해 읽도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
    "citizen": "시민이 이 내용이 자신에게 어떤 일이 생기게 하는지 알도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
}
#: 어체 → 프롬프트 한 줄(config rephrase.speech_levels 가 있을 때만 사용자 메시지에 들어감)
SPEECH_LINE = {"handa": "한다체(…다.)", "hamnida": "합니다체(…니다.)"}
ALWAYS_ON = (
    "rp.no_new_entities",
    "rp.length_ratio",
    "rp.law_verbatim",
    "rp.format_artifacts",
    "rp.structure_added",
    "rp.broken_chars",
    "rp.structured_keep",  # 판 2.10 — 구조 요약 문체만 판정(그 밖은 skip)
)
#: 마크다운 표 줄이 글자의 이 몫을 넘는 조각은 생성 전에 `skipped(table_heavy)` — 표는 글자 그대로여야 해서 다르게 쓸 거리가 없음(학습은 원문을 되풀이)
TABLE_HEAVY_SHARE = 0.5


def prompt_template(pid: str) -> str:
    return (PROMPT_DIR / pid / ("user.txt")).read_text(encoding="utf-8")


def prompts_sha256() -> str:
    return G.sha_hex(
        prompt_template(PROMPT_GEN_ID)
        + "\x1e"
        + prompt_template(PROMPT_JUDGE_ID)
        + "\x1e"
        + G.canonical(AUDIENCE_PURPOSE)
    )


def harness_version(kind: str) -> str:
    if kind != "agent":
        return "single_call-1"
    try:
        return "deepagents-" + importlib.metadata.version("deepagents")
    except importlib.metadata.PackageNotFoundError:
        return "deepagents-?"


# ───────────────────────────── 배정·skill ─────────────────────────────


def assign(
    unit_id: str,
    seed: int,
    *,
    legal: bool,
    styles: Sequence[str],
    audiences: Sequence[str],
    j: int = 0,
) -> tuple[str, str]:
    """변종 j 의 (문체, 독자) — 허용 조합을 sha256("assign:<seed>:<unit_id>:<조합>") 순으로 늘어놓은 j 번째(rephrase.md §3.1)."""
    if legal:
        combos = [("quoted_explain", a) for a in audiences]
    else:
        combos = [(s, a) for s in styles if s in STYLES_IMPLEMENTED for a in audiences]
    order = sorted(combos, key=lambda c: (G.sha_hex(f"assign:{seed}:{unit_id}:{c[0]}/{c[1]}"), c))
    return order[j % len(order)]


def styles_for(p: RephraseParams, stratum: str) -> Sequence[str]:
    """갈래의 허용 문체 — styles_by_stratum 에 갈래가 있으면 그 목록, 아니면 styles(판 2.4. 표가 null 이면 이전과 같음)."""
    return (p.styles_by_stratum or {}).get(stratum) or p.styles


def gen_skill_names(stratum: str, style: str) -> list[str]:
    return [
        "rp-base",
        f"rp-src-{stratum}",
        "rp-law-quoted-explain"
        if style == "quoted_explain"
        else "rp-style-" + style.replace("_", "-"),
    ]


#: 판정에 원천 갈래별 지시가 따로 있는 갈래(판 2.13 — 나머지 갈래의 지시는 rj-base 와 겹쳐 지움)
JUDGE_SRC_STRATA = ("kci", "precedent")


def judge_skill_names(stratum: str) -> list[str]:
    return [
        "rj-base",
        *([f"rj-src-{stratum}"] if stratum in JUDGE_SRC_STRATA else []),
        *(["rj-law-verbatim"] if stratum in LEGAL_STRATA else []),
    ]


# ───────────────────────────── 단위 ─────────────────────────────


@dataclass
class Unit:
    id: str
    text: str
    source: str
    stratum: str
    doc_id: str
    n: int
    sha256: str
    split: str | None
    style: str
    audience: str
    row: Mapping[str, Any]

    @property
    def legal(self) -> bool:
        return self.stratum in LEGAL_STRATA

    @property
    def assignment(self) -> str:
        return f"{self.style}/{self.audience}"


def stratum_of(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> str | None:
    pilot = row["metadata"]["chunk"].get("pilot")
    if pilot:
        return str(pilot["stratum"])
    for name, sources in (strata or {}).items():
        if row["source"] in sources:
            return name
    return None


def take_spread[T_](
    items: Sequence[T_], limit: int, stratum: Callable[[T_], str | None]
) -> list[T_]:
    """표본 실행 --limit: 층(이름순)마다 돌아가며 하나씩 뽑아 앞 N개가 한 층에 몰리지 않게 — 입력 순서(id 순)를 그대로 유지해 돌려줌."""
    by: dict[str, list[int]] = {}
    for i, it in enumerate(items):
        by.setdefault(stratum(it) or "", []).append(i)
    picked: list[int] = []
    rank = 0
    while len(picked) < limit and any(rank < len(v) for v in by.values()):
        for k in sorted(by):
            if rank < len(by[k]) and len(picked) < limit:
                picked.append(by[k][rank])
        rank += 1
    return [items[i] for i in sorted(picked)]


def neighbor_index(rows: Iterable[Mapping[str, Any]]) -> dict[tuple[str, int], str]:
    return {
        (r["metadata"]["chunk"]["doc_id"], r["metadata"]["chunk"]["n"]): r["text"] for r in rows
    }


def law_name_table(rows: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """약칭 → 정식 이름 — 입력 조각 metadata.src 의 법령명 칸(없으면 빈 표). 사전에 없으면 도구가 null 을 돌려줌.
    판 2.13 — 실제 원천의 키는 밑줄이 있는 「법령명_한글」·「법령명약칭」 이다(옛 키 「법령명한글」·「법령약칭명」 도 받음 — qagen 판 3.3 의 같은 고침). 옛 판은 밑줄 키를 못 읽어 약칭 표가 거의 비었다."""
    out: dict[str, str] = {}
    for r in rows:
        src = r["metadata"].get("src")
        if isinstance(src, Mapping):
            full = src.get("법령명_한글") or src.get("법령명한글") or src.get("행정규칙명")
            abbr = src.get("법령명약칭") or src.get("법령약칭명")
            if isinstance(full, str) and isinstance(abbr, str) and abbr.strip():
                out[unicodedata.normalize("NFC", abbr.strip())] = unicodedata.normalize("NFC", full)
    return out


def eval_hit(text: str, keys: set[str], *, min_len: int = 12) -> str | None:
    """출력 쪽 「같음」(생성 공통 §G7.3) — 출력의 줄·문장 하나가 차단목록 파생 층 열쇠(norm-1)와 같으면 그 열쇠. pbench·mix 의 norm-1 사본 규칙."""
    if not keys:
        return None
    pieces = [text, *text.split("\n")]
    for ln in list(pieces):
        pieces += [s for s in re.split(r"(?<=[.!?。])\s+", ln) if s]
    for s in pieces:
        n = norm1(s)
        if len(n) >= min_len and "sha256:" + hashlib.sha256(n.encode()).hexdigest() in keys:
            return "sha256:" + hashlib.sha256(n.encode()).hexdigest()
    return None


def norm1(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


# ───────────────────────────── 실행 환경 ─────────────────────────────


@dataclass
class RunEnv:
    p: RephraseParams
    ledger: G.CallLedger
    neighbors: dict[tuple[str, int], str]
    law_names: dict[str, str]
    eval_keys: set[str]
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, G.Skill] = field(default_factory=dict)
    #: 교차 판정(판 2.5) — paired_models 가 이 run 의 모델을 가리키면 2차 판정 칸의 호출 장부(판정 모델 끝점)·그 모델의 등록부 항목·이름. 없으면(None) 같은 모델이 판정(옛 동작)
    judge_ledger: G.CallLedger | None = None
    judge_spec: Any = None
    judge_name: str | None = None

    def skill(self, name: str) -> G.Skill:
        if name not in self._skills:
            self._skills[name] = G.load_skill(self.skills_dir, name)
        return self._skills[name]

    @property
    def model_name(self) -> str:
        assert self.p.model is not None
        return self.p.model.name

    @property
    def extra_body(self) -> dict[str, Any]:
        assert self.p.model is not None
        return self.p.model.extra_body()

    @property
    def separate_channel(self) -> bool:
        assert self.p.model is not None
        return self.p.model.separate_channel

    # ── 교차 판정 — 판정 칸(판정·망침 표본)은 이 셋을 씀. 교차가 아니면 생성 모델 것과 같음
    @property
    def paired(self) -> bool:
        return self.judge_ledger is not None

    @property
    def jledger(self) -> G.CallLedger:
        return self.judge_ledger or self.ledger

    @property
    def judge_extra_body(self) -> dict[str, Any]:
        return self.judge_spec.extra_body() if self.paired else self.extra_body

    @property
    def judge_separate_channel(self) -> bool:
        return self.judge_spec.separate_channel if self.paired else self.separate_channel

    @property
    def judge_sampling(self) -> dict[str, Any]:
        """판정 칸(2차 판정·왕복·망침 표본) 샘플링 — `judge_max_tokens` 가 null 이면 계약 상수 그대로(옛 요청과 같은 바이트)."""
        if self.p.judge_max_tokens is None:
            return dict(G.JUDGE_SAMPLING)
        return dict(G.JUDGE_SAMPLING, max_tokens=int(self.p.judge_max_tokens))

    def judge_identity(self) -> dict[str, Any] | None:
        """교차 판정일 때만 판정 모델의 이름·서빙 id(단위 줄 c2·단위 장부 머리·열쇠에 적음). 아니면 None — 옛 기록과 같은 바이트."""
        if not self.paired:
            return None
        sp = self.judge_spec
        return {
            "name": self.judge_name,
            "repo": sp.repo,
            "revision": sp.revision,
            "served_model": self.jledger.served_model,
            "request_fields": dict(sp.request_fields or {}) or None,
        }

    def gen_sampling(self, prompt_chars: int, chunk_chars: int) -> dict[str, Any]:
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)  # 한 글자 ≈ 한 토큰으로 어림(보수적)
        mt = int(min(s.max_tokens_ratio * chunk_chars + 256, max(64, self.max_len - est_prompt)))
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(64, mt),
        }

    def enabled_checks(self) -> set[str]:
        on = {CHECK_SHORT[k] for k in self.p.fact_checks}
        return (
            on | set(ALWAYS_ON)
        )  # 수치+경계어(boundary_pairs)는 rp.numbers 의 한 갈래 — 켜짐은 boundary_terms 가 있는지(boundary_on)


# ───────────────────────────── 도구 ─────────────────────────────


def _obj(props: dict[str, Any], required: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": False,
    }


def neighbor_tool(env: RunEnv, unit: Unit) -> G.ToolSpec:
    used: set[str] = set()

    def fn(a: Mapping[str, Any]) -> Any:
        which = a.get("which")
        if which not in ("prev", "next") or which in used:
            return {
                "found": False,
                "error": "which 는 prev|next 각 1회"
                if which in ("prev", "next")
                else "which 는 prev|next",
            }
        used.add(which)
        t = env.neighbors.get((unit.doc_id, unit.n + (-1 if which == "prev" else 1)))
        return {"found": t is not None, "text": t}

    return G.ToolSpec(
        "read_neighbor",
        "같은 문서의 바로 앞(prev)·뒤(next) 조각 글을 돌려줍니다. 지시어·생략 주어를 풀 때 쓰며 방향마다 한 번만 부를 수 있습니다. 조각이 없으면 found=false.",
        _obj({"which": {"type": "string", "enum": ["prev", "next"]}}, ["which"]),
        fn,
    )


def check_draft_tool(env: RunEnv, unit: Unit) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        text = str(a.get("text") or "")
        res = run_fact_checks(env, unit, text)
        bad = G.FC.failures(res)
        if not bad:
            return {"passed": True, "problems": []}
        return {
            "passed": False,
            "problems": explain_failures(env, unit, bad, text),
            "안내": "지적된 곳만 고쳐 다시 확인하십시오(나머지는 그대로).",
        }

    return G.ToolSpec(
        "check_draft",
        "쓴 글(text)에 결정적 검사(숫자·경계어·양태·극성·단서·새 개체·길이·한국어 자연스러움)를 돌려 통과 여부와 걸린 곳(원문·초안의 앞뒤 글과 무엇을 고칠지)을 쉬운 말로 돌려줍니다. 최종 검사와 같은 함수입니다.",
        _obj({"text": {"type": "string"}}, ["text"]),
        fn,
    )


def law_name_tool(env: RunEnv) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        return {
            "name": env.law_names.get(
                unicodedata.normalize("NFC", str(a.get("abbr") or "").strip())
            )
        }

    return G.ToolSpec(
        "law_full_name",
        "법령 약칭(abbr)의 정식 이름을 돌려줍니다. 사전에 없으면 name=null 이며 그때는 정식 이름을 지어내지 않습니다.",
        _obj({"abbr": {"type": "string"}}, ["abbr"]),
        fn,
    )


def gen_tools(env: RunEnv, unit: Unit) -> list[G.ToolSpec]:
    tools = [neighbor_tool(env, unit)]
    if env.p.self_check_tool:
        tools.append(check_draft_tool(env, unit))
    if unit.legal:
        tools.append(law_name_tool(env))
    return tools


def judge_tools(env: RunEnv, unit: Unit, c1: G.C1Result | None = None) -> list[G.ToolSpec]:
    """판정 도구 — read_source·read_neighbor·verify_quote(quotes 목록). c1 은 더는 도구로 주지 않음(사용자 메시지 요약 — judge_text)."""

    def read_source(a: Mapping[str, Any]) -> Any:
        s, e = a.get("start"), a.get("end")
        s = s if isinstance(s, int) and s >= 0 else 0
        e = e if isinstance(e, int) and e > s else len(unit.text)
        return {
            "text": unit.text[s:e],
            "start": s,
            "end": min(e, len(unit.text)),
            "length": len(unit.text),
        }

    return [
        G.ToolSpec(
            "read_source",
            "원문 조각 글(또는 start~end 코드포인트 구간)을 돌려줍니다.",
            _obj({"start": {"type": "integer"}, "end": {"type": "integer"}}),
            read_source,
        ),
        neighbor_tool(env, unit),
        # 판 2.4: 인용 여럿을 한 번에 대조(quotes 목록). 기계 1차 검사 결과는 도구가 아니라 사용자 메시지 요약(c1_summary)으로 줌
        G.verify_quotes_tool(unit.text),
    ]


# ───────────────────────────── C1 ─────────────────────────────


def speech_level_of(p: RephraseParams, audience: str) -> str | None:
    """독자의 기대 어체(handa|hamnida) — config rephrase.speech_levels 에 없으면 None(어체 혼용만 봄)."""
    return (p.speech_levels or {}).get(audience)


def run_fact_checks(env: RunEnv, unit: Unit, text: str) -> list[FC.CheckResult]:
    """C1 결정적 검사 — 판 2.13: 합친 15개(rpcheck.run) + 다양성(켠 때만). 켜지 않은 검사·합친 뒤에도 탈락시키지 않는 갈래는 「기록만」(2차 판정이 사용자 메시지의 기계 검사 요약에서 봄)."""
    on = env.enabled_checks()
    out = RC.run(
        unit.text,
        text,
        legal=unit.legal,
        style=unit.style,
        on=on,
        boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
        boundary_on=bool(env.p.boundary_terms),
        known_names=env.law_names.values(),
        speech_level=speech_level_of(env.p, unit.audience),
    )
    if D.CHECK_ID in on:  # 판 2.11 — 켠 때만(끄면 c1 표에도 안 나옴: 옛 장부 모양 그대로)
        out.append(D.check(diversity_of(env, unit, text), mode=env.p.diversity_mode))
    return out


def diversity_of(env: RunEnv, unit: Unit, text: str) -> D.Diversity:
    """글 하나의 다양성 측정(자유 글 기준 — diversity.py). 검사를 껐어도 기록·n-best 선별·measure 에 씀."""
    return D.measure(
        unit.text,
        text,
        unit.style,
        floors=env.p.diversity_floor,
        jaccard_max=env.p.jaccard_max,
        boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
    )


def c1_of(env: RunEnv, unit: Unit, g: G.GenAttempt, text: str) -> G.C1Result:
    checks = dict.fromkeys(spec_of(env).c1_checks, "skip")
    if D.CHECK_ID not in env.enabled_checks():  # 판 2.11 — 켜지 않은 run 은 옛 c1 표 모양 그대로
        del checks[D.CHECK_ID]
    failed: list[dict[str, Any]] = []
    notes: list[str] = []

    def fail(cid: str, detail: str) -> None:
        checks[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    for cid in (
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.think_leak",
        "c1.truncated",
        "c1.call_limit",
    ):
        checks[cid] = "pass"
    if g.form_error:
        fail(
            g.form_error,
            "구조 출력 해석 실패"
            if g.form_error == "c1.form_parse"
            else "생성 칸 모델 호출 상한 도달",
        )
    if g.truncated:
        fail("c1.truncated", "finish_reason = length")
    if g.think:
        fail("c1.think_leak", g.think)
    if g.text is not None:
        if is_refusal_text(text):
            fail("c1.refusal", text[:40])
        elif G.is_empty_form(text):
            fail("c1.empty_form", "정리 뒤 비었거나 빈 양식")
    hard = {f["check"] for f in failed}
    if text and not hard & {
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.call_limit",
        "c1.truncated",
    }:
        for r in run_fact_checks(env, unit, text):
            checks[r.check] = r.status
            if r.failed:
                failed.append({"check": r.check, "detail": r.detail})
            elif r.detail.startswith(
                "기록만"
            ):  # 꺼 둔 검사의 지적 — 재시도는 안 하되 판정 요약에 알림
                notes.append(f"{RC.labels().get(r.check, r.check)} — {r.detail[:120]}")
        hit = eval_hit(text, env.eval_keys)
        checks["rp.eval_match"] = "fail" if hit else ("pass" if env.eval_keys else "skip")
        if hit:
            failed.append({"check": "rp.eval_match", "detail": f"차단목록 열쇠 {hit[:20]}…"})
    return G.C1Result(checks, failed, notes)


def is_refusal_text(text: str) -> bool:
    return G.is_refusal(text)


#: 글 없이 코드가 내는 형식 탈락의 쉬운 말(글 두 개로 풀 수 없는 것)
HARD_WHY = {
    "c1.form_parse": "구조 출력(text 하나)을 읽지 못했습니다 — 구조 출력 도구로 text 만 내십시오",
    "c1.refusal": "거절·사과 투의 글이 나왔습니다 — 원문을 다르게 쓴 글만 내십시오",
    "c1.empty_form": "내용이 비었거나 빈 양식입니다 — 원문 전체를 다르게 쓴 글을 내십시오",
    "c1.think_leak": "생각 과정이 글에 섞였습니다 — 결과 글만 내십시오",
    "c1.truncated": "글이 중간에 잘렸습니다 — 더 간결하게 써서 끝까지 내십시오",
    "c1.call_limit": "도구 호출 횟수를 넘겼습니다 — 도구는 꼭 필요할 때만 쓰고 바로 답하십시오",
}


def explain_failures(
    env: RunEnv, unit: Unit, failed: Sequence[Mapping[str, Any]], text: str
) -> list[str]:
    """탈락 검사들을 위치·고칠 방향이 있는 쉬운 한국어 줄 목록으로(≤ 8줄·≤ 1,500자 — FC.format_failures). 다양성 탈락(판 2.11)은 복사 구간을 보이는 줄로 따로(≤ 6줄)."""
    div = [f for f in failed if f["check"] == D.CHECK_ID]
    others = [
        f for f in failed if f["check"] != D.CHECK_ID
    ]  # 판 2.13 — 합친 검사는 탈락한 갈래마다 위치·고칠 방향을 rpcheck 가 말함(한 번에 8줄·1,500자 안)
    lines = (
        RC.explain_failures(
            others,
            unit.text,
            text,
            legal=unit.legal,
            style=unit.style,
            boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            boundary_on=bool(env.p.boundary_terms),
            known_names=env.law_names.values(),
            speech_level=speech_level_of(env.p, unit.audience),
        )
        if others
        else []
    )
    if div:
        lines += [
            f"[다양성] {x}"
            for x in D.explain(
                unit.text,
                text,
                diversity_of(env, unit, text),
                unit.style,
                env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            )
        ]
    return lines


def feedback_of(
    res: G.C1Result,
    g: G.GenAttempt,
    *,
    env: RunEnv | None = None,
    unit: Unit | None = None,
    text: str | None = None,
) -> str:
    """재시도 피드백 — 탈락마다 위치·고칠 방향을 쉬운 말로, 지난 초안을 함께 주고 「지적된 곳만 고쳐」 다시 내게 함.
    env·unit·text 가 없으면(옛 호출) 검사 id 별 한 줄 detail 만."""
    del g
    hard = [f for f in res.failed if f["check"] in HARD_WHY]
    soft = [f for f in res.failed if f["check"] not in HARD_WHY]
    lines = ["[재시도 피드백]", "지난 시도의 초안이 다음 이유로 탈락했습니다."]
    if env is None or unit is None or text is None:
        lines += [f"- {f['check']}: {f['detail']}" for f in res.failed]
        return "\n".join(lines) + "\n"
    lines += [f"- {HARD_WHY[f['check']]}" for f in hard]
    if soft:
        lines += [f"- {x}" for x in explain_failures(env, unit, soft, text)]
    if text and not {f["check"] for f in hard} - {"c1.think_leak"}:
        div = any(f["check"] == D.CHECK_ID for f in soft)
        lines += [
            "아래 지난 초안에서 위 「다양성」 지적 구간은 문장 구조부터 새로 쓰고, 다른 지적된 곳은 그 곳만 고쳐 다시 내십시오(지적되지 않은 값·단서는 그대로)."
            if div
            else "아래 지난 초안에서 지적된 곳만 고쳐 다시 내십시오(나머지는 그대로).",
            "<지난초안>",
            text,
            "</지난초안>",
        ]
    else:
        lines.append("처음부터 다시 쓰되 위 문제를 피하십시오.")
    return "\n".join(lines) + "\n"


# ───────────────────────────── 판정 탈락 되돌림(판 2.9) ─────────────────────────────

#: 점검 항목 → 쉬운 말 이름(피드백 줄머리)
ITEM_LABEL = {
    "facts_kept": "원문의 문장·항목(목록·표 포함)이 모두 있음",
    "conditions": "조건·요건·단서·한정어 보존",
    "strength": "의무·허용·금지·간주·정도어·부정의 세기",
    "numbers": "숫자·날짜·경계어",
    "legal_terms_kept": "법령 문언·법률 용어·인용 글자",
    "nothing_added": "원문에 없는 내용·구조 표지를 더하지 않음",
    "natural_korean": "자연스러운 한국어·형식 찌꺼기 없음",
}
#: 점검 항목 → 고칠 방향(문체와 무관한 것)
ITEM_FIX = {
    "facts_kept": "원문의 문장·항목이 초안에서 빠졌습니다(합쳐진 목록·표의 줄 포함) — 빠진 문장·항목(제목·저자·각주 설명 포함)을 모두 다시 넣고, 목록·표는 원문과 같은 수로 두십시오",
    "conditions": "원문의 조건·요건·「다만」 단서·한정어(「급」·「대상이 된」·「주·정차」)가 빠지거나 바뀌었습니다(조건이 단정으로 바뀜·걸린 대상이 달라짐·「하고/하거나」 접속이 바뀜 포함) — 같은 대상에 같은 조건이 걸리게 원문 표현에 가깝게 되돌리고 원문에 없는 단서를 만들지 마십시오",
    "strength": "말의 세기가 바뀌었습니다 — 「하여야 한다/할 수 있다/아니 된다/본다」, 정도어·완곡(「일부」·「~것으로 알려져 있다」·「~경우가 많다」)·권장어(「가급적」)·부정과 긍정을 원문과 같은 자리·같은 세기로 두십시오",
    "numbers": "숫자·날짜·기간·횟수·조문 번호나 경계어(이상·이하·초과·미만·이내)의 뜻이 원문과 다릅니다 — 값과 기간 단위는 원문 그대로 두십시오",
    "legal_terms_kept": "법령 문언·법률 용어·정의된 용어·따옴표 인용의 글자가 다른 말로 바뀌었습니다 — 원문의 낱말 그대로 되돌리십시오",
    "natural_korean": "한국어가 어색하거나 형식 찌꺼기가 있습니다(비문·번역투·어체 혼용·되풀이·오타·끊긴 문장·글자 그대로의 「\\n」·꼬리표) — 해당 문장만 자연스럽게 고치고 찌꺼기는 걷어 내십시오",
}
#: 점검 항목 중 문체에 따라 고칠 방향이 달라지는 것 — 문체 → 문안(없으면 `"*"`)
ITEM_FIX_BY_STYLE = {
    "nothing_added": {
        "*": "원문에 없는 결론·평가·추측·제목·머리말·풀이·사실, 또는 원문에 없는 소제목·글머리표·번호 목록이 더해졌습니다 — 원문에 없는 문장·구조 표지를 모두 빼고 원문 내용만 풀어 쓰며 원문의 줄글은 줄글로 두십시오",
        "quoted_explain": "인용 뒤에 이어 쓴 풀이에 원문에 없는 조건·예·결론·평가가 들어갔거나 원문에 없는 소제목·번호가 생겼습니다 — 풀이는 인용한 조문을 쉬운 말로 다시 말하는 것으로만 쓰고(새 조건·예·결론 금지), 조문 구조를 그대로 따라가며 줄만 나누십시오",
        "structured_summary": "소제목이나 항목에 원문에 없는 해석·결론·평가·사실이 들어갔거나 문장이 다시 쓰였거나 번호 목록(「1)」·「a.」)이 새로 생겼습니다 — 글머리표(-)와 짧은 소제목은 쓰되, 소제목은 원문의 제목이나 원문 낱말로만 짓고(해석하는 말 금지), 항목은 원문 문장을 글자 그대로 옮기십시오(순서 바꿈·소제목 아래로 묶기만 허용, 번호는 새로 매기지 않음)",
    },
}
#: 점검 목록이 없거나 모두 true 인데 fail 인 판정(이유 코드만 있음)의 쉬운 말
REASON_FIX = {
    "meaning_changed": "뜻이 바뀐 곳이 있습니다",
    "fact_added": "원문에 없는 사실이 더해졌습니다",
    "fact_dropped": "원문의 사실이 빠졌습니다",
    "condition_changed": "요건·예외·단서·조건·숫자·세기가 바뀌었습니다",
    "scope_changed": "범위·대상이 바뀌었습니다",
    "law_text_altered": "법령 인용 글자가 바뀌었습니다",
    "unsupported_claim": "원문에 근거가 없는 주장이 있습니다",
    "unnatural_korean": "한국어가 어색합니다",
    "other": "점검 항목 가운데 어긋난 것이 있습니다",
}
C2_FB_QUOTES = 5  #: 피드백에 보이는 검수 인용 수
C2_FB_QUOTE_CHARS = 90  #: 인용 한 개의 최대 글자
C2_FB_MAX_CHARS = 2400  #: 지난 초안을 뺀 피드백의 최대 글자


def c2_failed_items(jo: G.JudgeOutcome) -> list[str]:
    """판정이 ok = false 로 낸 점검 항목(점검 목록 순서) — 점검 목록이 없는 판정이면 빈 목록."""
    return [c["item"] for c in (jo.result.checklist or []) if not c.get("ok")]


def c2_feedback_of(unit: Unit, jo: G.JudgeOutcome, text: str) -> str | None:
    """판 2.9 — 2차 판정 탈락(`verdict = fail`)을 쉬운 한국어 피드백으로: 어긋난 점검 항목·이유 코드마다 고칠 방향, 판정이 근거로 든 원문 문장(위치 포함), 지난 초안과
    「지적된 곳만 고쳐」 안내. 판정 쪽 문제(해석 실패·인용 없음·호출 상한)이거나 내용이 없으면 None(상태 기계가 `outcome == "fail"` 일 때만 부름 — 방어로 한 번 더 거름).
    판정의 이전 의견은 재시도 글의 새 판정에 넘기지 않음(여기서는 생성 쪽 피드백만 만듦)."""
    r = jo.result
    if r.outcome != "fail" or not text.strip():
        return None
    lines = ["[재시도 피드백]", "지난 시도의 초안을 검수자가 다음 이유로 탈락시켰습니다."]
    items = c2_failed_items(jo)
    for it in items:
        by_style = ITEM_FIX_BY_STYLE.get(it)
        fix = (by_style.get(unit.style) or by_style["*"]) if by_style else ITEM_FIX.get(it, "")
        if fix:
            lines.append(f"- [{ITEM_LABEL.get(it, it)}] {fix}")
    if not items:  # 점검 목록이 없는 판정 — 이유 코드로
        lines += [f"- {REASON_FIX[x]}" for x in r.reasons if x in REASON_FIX]
    if len(lines) <= 2:
        return None
    found = [q for q in r.quotes if q.get("found") and str(q.get("quote") or "").strip()]
    if found:
        total = max(1, len(G.norm_cmp(unit.text)))
        lines.append(
            "검수자가 판정의 근거로 든 원문 문장입니다 — 이 문장과 그 둘레가 초안에 같은 뜻으로 있는지 먼저 확인하십시오:"
        )
        for q in found[:C2_FB_QUOTES]:
            pos = G.verify_quote(q["quote"], unit.text)["start"]
            where = f"원문 앞에서 약 {round(100 * pos / total)}% 지점 · " if pos is not None else ""
            qt = " ".join(str(q["quote"]).split())
            qt = qt if len(qt) <= C2_FB_QUOTE_CHARS else qt[: C2_FB_QUOTE_CHARS - 1] + "…"
            claim = " ".join(str(q.get("claim") or "").split())[:50]
            lines.append(f"  · {where}'{qt}'" + (f" (검수 메모: {claim})" if claim else ""))
    head = "\n".join(lines)
    if len(head) > C2_FB_MAX_CHARS:
        head = head[: C2_FB_MAX_CHARS - 1] + "…"
    return (
        head
        + "\n위 지적된 곳만 고쳐 다시 내십시오 — 지적되지 않은 문장은 아래 지난 초안 그대로 두고, 고치면서 새로운 문제(다른 값·조건·단서가 빠지거나 생김)를 만들지 마십시오."
        + "\n<지난초안>\n"
        + text
        + "\n</지난초안>\n"
    )


# ───────────────────────────── 칸 실행 ─────────────────────────────


def unit_key_fn(env: RunEnv, unit: Unit) -> Any:
    names = spec_of(env).gen_skills(unit.stratum, unit.style)
    jnames = spec_of(env).judge_skills(unit.stratum)
    gt = [t.descriptor() for t in gen_tools(env, unit)] if env.p.harness == "agent" else []
    jt = [t.descriptor() for t in judge_tools(env, unit, None)]
    base = {
        "tool": TOOL,
        "model": {
            "name": env.model_name,
            "repo": env.p.model.repo if env.p.model else None,
            "revision": env.p.model.revision if env.p.model else None,
            "served_model": env.ledger.served_model,
        },
        "harness": {"kind": env.p.harness, "version": harness_version(env.p.harness)},
        "skills": [env.skill(n).descriptor() for n in names],
        "tools": gt,
        "judge_skills": [env.skill(n).descriptor() for n in jnames],
        "judge_tools": jt,
        "prompt": {"id": PROMPT_GEN_ID, "sha256": prompts_sha256()},
        "sampling": env.p.sampling[env.model_name].model_dump() if env.p.sampling else None,
        "base_seed": env.p.seed,
        "input": {"unit_id": unit.id, "chunk_sha256": unit.sha256},
        "assignment": unit.assignment,
    }
    if (
        env.p.judge_max_tokens is not None
    ):  # 판정 요청의 max_tokens 가 달라지므로 열쇠에 — 없으면 옛 열쇠 그대로
        base["judge_max_tokens"] = env.p.judge_max_tokens
    ji = env.judge_identity()
    if ji is not None:  # 교차 판정 — 같은 모델 판정과 열쇠를 나눔(없으면 옛 열쇠 그대로)
        base["judge_model"] = ji
    if (
        env.p.boundary_terms
    ):  # 보존 목록(사용자 메시지)에 경계어가 들어가므로 열쇠에 — 없으면 기본 경계어
        base["boundary_terms"] = sorted(env.p.boundary_terms)
    lv = speech_level_of(env.p, unit.audience)
    if lv:  # 프롬프트에 어체 줄이 들어가므로 열쇠에 — 없으면 옛 열쇠 그대로
        base["speech_level"] = lv
    if env.p.c2_retry:  # 판 2.9 — 판정 탈락 되돌림 재시도를 켠 run 만(꺼 두면 옛 열쇠 그대로)
        base["c2_retry"] = True
    if (
        env.p.n_candidates > 1
    ):  # 판 2.11 n-best — 후보 수가 결과를 바꾸므로 열쇠에(1 이면 옛 열쇠 그대로)
        base["n_candidates"] = env.p.n_candidates
    if (
        D.CHECK_ID in env.enabled_checks()
    ):  # 다양성 탈락 기준이 재시도 글을 바꾸므로 열쇠에(끄면 옛 열쇠 그대로)
        base["diversity"] = {"floor": env.p.diversity_floor, "jaccard_max": env.p.jaccard_max}
    if env.p.diversity_mode != "enforce" and D.CHECK_ID in env.enabled_checks():
        base["diversity"]["mode"] = (
            env.p.diversity_mode
        )  # 판 2.13 — 하한 미달을 탈락시키지 않으면 재시도 글이 달라짐
    base["checks_rev"] = (
        RC.RPCHECK_VERSION
    )  # 판 2.13 — 검사 정리(합치기·기록만·삭제)가 재시도 글·프롬프트(보존 목록)를 바꾸므로 열쇠에

    def key(attempt: int, fb_sha: str | None) -> str:
        d = {**base, "attempt": attempt}
        if fb_sha:
            d["feedback_sha256"] = fb_sha
        return "sha256:" + G.sha_hex(G.canonical(d))

    return key


def checklist_block(
    text: str,
    boundary_terms: Sequence[str] | None = None,
    *,
    legal: bool = False,
    style: str | None = None,
    extra_lines: Sequence[str] = (),
) -> str:
    """사용자 메시지의 「보존 목록」 — 원문에서 결정적으로 뽑은 값·경계어·조문·양태·단서·부정·표와(판 2.9) 정도어·완곡 표현·법령 문언·정의어·조건 구절(비면 빈 글).
    같은 원문 → 같은 글. `legal` = 법령·행정규칙 층(개정 문언 「…로 한다」 도 목록에 올림). 판 2.10: 법령 인용 + 풀이·구조 요약은 항 번호·개정 이력 표지도 목록에 올림."""
    lines = FC.preservation_checklist(
        text,
        boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
        extras=True,
        legal=legal,
        marks=legal or style == "structured_summary",
    )
    lines = [*lines, *extra_lines]  # 판 2.12 — qualifiers 검사를 켰을 때 한정어·권장어 줄
    if not lines:
        return ""
    head = (
        "다르게 쓰더라도 아래는 원문과 같게 남아야 합니다(숫자 표기를 바꾸는 것은 허용, 값은 그대로). "
        "목록의 값은 하나도 빠짐없이 글에 쓰고, 목록에 없는 개수·값을 새로 세어 쓰지 않습니다:"
    )
    return "\n<보존 목록>\n" + head + "\n" + "\n".join(lines) + "\n</보존 목록>\n"


def user_prompt(
    unit: Unit,
    feedback: str | None,
    speech_level: str | None = None,
    boundary_terms: Sequence[str] | None = None,
    extra_lines: Sequence[str] = (),
) -> str:
    return prompt_template(PROMPT_GEN_ID).format(
        unit_id=unit.id,
        audience=AUDIENCE_PURPOSE.get(unit.audience, unit.audience),
        style=unit.style,
        speech_line=f"어체: {SPEECH_LINE[speech_level]}\n" if speech_level else "",
        feedback=(feedback + "\n") if feedback else "",
        source=unit.text,
        checklist=checklist_block(
            unit.text,
            boundary_terms,
            legal=getattr(unit, "legal", False),
            style=getattr(unit, "style", None),
            extra_lines=extra_lines,
        ),
    )


async def gen_attempt(
    env: RunEnv, unit: Unit, attempt: int, fb: str | None, ukey: Any, cand: int = 0
) -> G.GenAttempt:
    skills = [env.skill(n) for n in spec_of(env).gen_skills(unit.stratum, unit.style)]
    system = G.compose_system_prompt(skills)
    user = user_prompt(
        unit,
        fb,
        speech_level_of(env.p, unit.audience),
        env.p.boundary_terms,
        SCK.qualifier_lines(unit.text)
        if "rp.hedges" in env.enabled_checks()
        else (),  # 판 2.13 — qualifiers 는 hedges 의 한 갈래
    )
    sampling = env.gen_sampling(len(system) + len(user), len(unit.text))
    # 판 2.11 n-best — 후보 j ≥ 1 은 배정 글에 「#c{j}」 를 붙여 호출 시드가 달라짐(후보 0 은 옛 호출과 같은 바이트 → 캐시 재생이 됨)
    assignment = unit.assignment if cand == 0 else f"{unit.assignment}#c{cand}"
    ctx = G.CallCtx(
        unit.id, ukey(attempt, G.sha_hex(fb) if fb else None), attempt, "gen", assignment
    )
    try:
        if env.p.harness == "agent":
            run = await G.run_agent(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                tools=gen_tools(env, unit),
                final_schema=GEN_SCHEMA,
                final_name=FINAL_GEN,
                call_limit=int(env.p.agent_max_model_calls or 3),
                sampling=sampling,
                extra_body=env.extra_body,
            )
            structured, status = run.structured, run.status
            keys, raws, n, sc, finish = (
                run.call_keys,
                run.raws,
                run.n_calls,
                run.tool_uses.get("check_draft", 0),
                run.finish_reasons,
            )
        else:
            structured, res = await G.run_single(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                schema=GEN_SCHEMA,
                schema_name=FINAL_GEN,
                sampling=sampling,
                extra_body=env.extra_body,
            )
            status = "ok" if structured is not None else "no_structured"
            keys, raws, n, sc = [res.record["call_key"]], [res.raw], 1, 0
            finish = [str(res.raw["choices"][0].get("finish_reason"))]
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    text = (
        structured.get("text")
        if isinstance(structured, dict) and isinstance(structured.get("text"), str)
        else None
    )
    if text is not None:
        text = unicodedata.normalize("NFC", FC.fix_fullwidth(text))
    form_error = None
    if status == "call_limit":
        form_error = "c1.call_limit"
    elif text is None:
        form_error = "c1.form_parse"
    return G.GenAttempt(
        text=text,
        form_error=form_error,
        truncated="length" in finish,
        think=G.think_leak(raws, text or "", separate_channel=env.separate_channel),
        call_keys=keys,
        n_calls=n,
        self_check_calls=sc,
        raws=raws,
    )


async def judge_text(
    env: RunEnv,
    unit: Unit,
    text: str,
    c1: G.C1Result | None,
    attempt: int,
    ukey: Any,
    *,
    cell: str = "judge",
) -> G.JudgeOutcome:
    jn = spec_of(env).judge_skills(unit.stratum)
    skills = [env.skill(n) for n in jn]
    system = G.compose_system_prompt(skills)
    user = prompt_template(PROMPT_JUDGE_ID).format(
        unit_id=unit.id,
        style=unit.style,
        source=unit.text,
        candidate=text,
        c1_summary=G.c1_summary_text(c1, RC.labels()),
    )
    ctx = G.CallCtx(unit.id, ukey(attempt, None), attempt, cell, unit.assignment)
    try:
        run = await G.run_agent(
            env.jledger,
            ctx,
            system_prompt=system,
            user_prompt=user,
            tools=judge_tools(env, unit, c1),
            final_schema=JUDGE_SCHEMA,
            final_name=FINAL_JUDGE,
            call_limit=int(env.p.judge_max_model_calls or 4),
            sampling=env.judge_sampling,
            extra_body=env.judge_extra_body,
        )
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    res = G.check_judge_snapped(
        run.structured,
        unit.text,
        G.RJ_REASONS_V1,
        status=run.status,
        checklist_items=RJ_CHECKLIST_V3,
    )
    return G.JudgeOutcome(
        res, run.call_keys, run.n_calls, [s.descriptor() for s in skills], run.status
    )


@dataclass
class Candidate:
    """n-best 후보 하나 — 생성 결과·정리한 글·C1 결과·다양성."""

    j: int
    g: G.GenAttempt
    text: str
    c1: G.C1Result
    dv: D.Diversity

    def rank(self) -> tuple[Any, ...]:
        """고르는 순서 — C1 을 통과한 것이 먼저(탈락 검사 수가 적은 순), 다음은 다양성(새 2-그램 몫)이 높은 것, 같으면 자카드가 낮은 것, 그래도 같으면 후보 번호."""
        return (
            len(self.c1.failed),
            -round(self.dv.score, 6),
            1.0 if self.dv.jaccard is None else round(self.dv.jaccard, 6),
            self.j,
        )


async def gen_nbest(env: RunEnv, unit: Unit, ukey: Any, state: dict[str, Any]) -> G.GenAttempt:
    """판 2.11 n-best — 첫 생성 칸을 독립 시드로 n 번 돌려 후보마다 C1 을 전부 돌리고, 모든 검사를 통과한 것 가운데 다양성이 가장 높은 하나를 골라 돌려줌(그 하나만 상태 기계의 C1·C2 로 감).
    통과한 후보가 없으면 탈락 검사가 가장 적은(같으면 다양성 높은) 후보 — 재시도 피드백이 그 글을 가리킴. 일부 후보의 전송 실패는 건너뜀(전부 실패하면 단위 gen_failed).
    합쳐 돌려주는 GenAttempt 의 호출 수·호출 열쇠는 모든 후보의 합(고른 후보 것이 앞)이라 비용과 장부가 맞음."""
    n = env.p.n_candidates
    res = await asyncio.gather(
        *(gen_attempt(env, unit, 0, None, ukey, cand=j) for j in range(n)), return_exceptions=True
    )
    cands: list[Candidate] = []
    transport: list[G.TransportFailure] = []
    for j, r in enumerate(res):
        if isinstance(r, G.TransportFailure):
            transport.append(r)
        elif isinstance(r, BaseException):
            raise r
        else:
            text, _ = G.clean_generated(r.text, unit.text) if r.text is not None else ("", [])
            cands.append(
                Candidate(
                    j,
                    r,
                    text,
                    c1_of(env, unit, r, text),
                    diversity_of(env, unit, text) if text else D.measure(unit.text, "", unit.style),
                )
            )
    if not cands:
        raise transport[0]
    best = min(cands, key=Candidate.rank)
    state["nbest"] = {
        "n": n,
        "picked": best.j,
        "transport_failed": len(transport),
        "candidates": [
            {
                "cand": c.j,
                "call_keys": list(c.g.call_keys),
                "n_calls": c.g.n_calls,
                "text_sha256": G.sha_hex(c.text) if c.text else None,
                "c1_failed": [f["check"] for f in c.c1.failed],
                "diversity": c.dv.as_dict() if c.text else None,
            }
            for c in sorted(cands, key=lambda c: c.j)
        ],
    }
    others = [c for c in sorted(cands, key=lambda c: c.j) if c is not best]
    return dataclasses.replace(
        best.g,
        call_keys=[*best.g.call_keys, *(k for c in others for k in c.g.call_keys)],
        n_calls=sum(c.g.n_calls for c in cands),
        self_check_calls=sum(c.g.self_check_calls for c in cands),
    )


def recorded_below_floor(env: RunEnv, status: str, dv: Mapping[str, Any] | None) -> bool:
    """판 2.13 — diversity_mode=record 인 run 에서 채택(generated)된 단위의 다양성이 하한 미달(below_floor)로 **기록만** 된 것. 이 표지는 탈락이 아니라 혼합이
    「원문 반복 취급」 할 후보라는 뜻(D2-0469 ①). enforce 에서는 하한 미달 글이 채택될 수 없으므로 항상 거짓."""
    return bool(
        env.p.diversity_mode == "record"
        and D.CHECK_ID in env.enabled_checks()
        and status == "generated"
        and (dv or {}).get("status") == "below_floor"
    )


async def process_unit(env: RunEnv, unit: Unit) -> G.UnitOutcome:
    ukey = unit_key_fn(env, unit)
    state: dict[str, Any] = {}

    async def gen(attempt: int, fb: str | None) -> G.GenAttempt:
        if attempt == 0 and env.p.n_candidates > 1:
            return await gen_nbest(env, unit, ukey, state)
        return await gen_attempt(env, unit, attempt, fb, ukey)

    def c1(g: G.GenAttempt, text: str) -> G.C1Result:
        r = c1_of(env, unit, g, text)
        state["text"] = text  # 되돌림 피드백이 지난 초안(정리한 글)을 되돌려 줌
        state["attempt"] = state.get("attempt", -1) + 1
        # 자연스러움 신호는 마지막 시도 것만 남김(measure rephrase.fluency — 검사를 껐어도 잼). 글이 없으면 재지 않음(None)
        lv = speech_level_of(env.p, unit.audience)
        state["fluency"] = (
            {**FC.fluency_signals(unit.text, text, speech_level=lv), "level_known": lv is not None}
            if text
            else None
        )
        return r

    async def judge(text: str, c1res: G.C1Result) -> G.JudgeOutcome:
        return await judge_text(env, unit, text, c1res, state["attempt"], ukey)

    def feedback(res: G.C1Result, g: G.GenAttempt) -> str:
        return feedback_of(res, g, env=env, unit=unit, text=state.get("text"))

    def c2_feedback(jo: G.JudgeOutcome, text: str) -> str | None:
        return c2_feedback_of(unit, jo, text)

    out = await G.run_state_machine(
        unit.id,
        source=unit.text,
        gen=gen,
        c1=c1,
        judge=judge,
        unit_key=ukey,
        feedback=feedback,
        c2_feedback=c2_feedback if env.p.c2_retry else None,
    )
    if (
        out.c2 is not None and env.paired
    ):  # 교차 판정 — 어느 모델이 판정했는지 단위 줄에 남김(같은 모델 판정이면 이 칸이 없음 = 옛 줄과 같음)
        out.c2["judge_model"] = env.judge_identity()
    out.extra = {
        "split": (unit.row["metadata"]["chunk"].get("pilot") or {}).get("split"),
        "stratum": unit.stratum,
        "style": unit.style,
        "audience": unit.audience,
        "ukey": out.attempts[-1]["unit_key"] if out.attempts else None,
        "final_attempt": state.get("attempt", 0),
        "fluency": state.get("fluency"),
    }
    # 판 2.11 — 마지막 시도 글의 다양성(검사를 껐어도 잼). 글이 없으면 None(재지 않음 — 0 이 아님)
    last = out.text if out.status == "generated" else state.get("text")
    out.extra["diversity"] = diversity_of(env, unit, last).as_dict() if last else None
    out.extra["below_floor"] = bool(
        out.status == "check_failed" and out.stage == "c1" and out.reasons == [D.CHECK_ID]
    ) or recorded_below_floor(env, out.status, out.extra["diversity"])
    if "nbest" in state and out.attempts and "transport" not in out.attempts[0]:
        out.extra["nbest"] = state["nbest"]
    return out


# ───────────────────────────── 망침 표본 ─────────────────────────────


def probe_order(seed: int, ids: Iterable[str]) -> list[str]:
    return sorted(ids, key=lambda i: (G.sha_hex(f"probe:{seed}:{i}"), i))


def pick_break_kind(text: str, terms: Iterable[str], per_kind: Mapping[str, int]) -> str | None:
    """이 후보에 쓸 망침 갈래 — 바꿀 자리가 있는 갈래 가운데 지금까지 가장 적게 쓴 것(같으면 FC.BREAK_KINDS 순서). 없으면 None.
    희귀 갈래(단서 삭제·양태 뒤집기)가 후보에 있으면 숫자 바꾸기에 묻히지 않고 먼저 뽑힘(판 2.4, 결정적)."""
    ok = FC.break_kinds_applicable(text, terms)
    return min(ok, key=lambda x: (per_kind.get(x, 0), FC.BREAK_KINDS.index(x))) if ok else None


async def run_probes(
    env: RunEnv, units: Mapping[str, Unit], outcomes: Sequence[G.UnitOutcome]
) -> dict[str, Any] | None:
    """판정 감도 — C2 를 통과한 후보 가운데 sha256 순 앞 judge_probes 개를 사실 하나(숫자·경계어·양태·부정·단서 — 갈래 고르기 pick_break_kind) 바꿔 같은 판정 에이전트(새 대화)로 다시 판정. 망친 글은 산출에 들어가지 않음."""
    k = env.p.judge_probes
    if k <= 0:
        return None
    ok = {o.unit_id: o for o in outcomes if o.status == "generated" and o.text}
    unbreakable = 0
    items: list[tuple[Unit, str, str, G.UnitOutcome]] = []
    terms = env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS
    per_kind: Counter = Counter()
    for uid in probe_order(env.p.seed, ok):
        if len(items) >= k:
            break
        o = ok[uid]
        kind = pick_break_kind(o.text or "", terms, per_kind)
        if kind is None:
            unbreakable += 1
            continue
        per_kind[kind] += 1
        items.append((units[uid], FC.break_fact_kind(o.text or "", kind, terms) or "", kind, o))

    async def one(it: tuple[Unit, str, str, G.UnitOutcome]) -> bool:
        unit, bad, _kind, o = it
        ukey = unit_key_fn(env, unit)
        jo = await judge_text(
            env, unit, bad, None, int(o.extra.get("final_attempt", 0)), ukey, cell="probe"
        )
        return jo.result.outcome != "pass"

    got = await asyncio.gather(*[one(i) for i in items]) if items else []
    n, caught = len(got), sum(1 for g in got if g)
    kinds = Counter(i[2] for i in items)
    return {
        "n": n,
        "caught": caught,
        "sensitivity": G.pct(caught, n),
        "unbreakable": unbreakable,
        "by_kind": dict(sorted(kinds.items())),
        "caught_by_kind": dict(
            sorted(Counter(i[2] for i, g in zip(items, got, strict=True) if g).items())
        ),
        "items": [
            {"unit_id": i[0].id, "kind": i[2], "caught": g} for i, g in zip(items, got, strict=True)
        ],
    }


# ───────────────────────────── 용도 cpt — 등록표에 꽂는 한 자리 ─────────────────────────────


def spec_of(env: RunEnv) -> G.PurposeSpec:
    return G.purpose_spec(env.p.purpose)


def build_cpt_piece(
    env: RunEnv,
    u: Unit,
    o: G.UnitOutcome,
    *,
    served_model: str,
    engine: G.Engine,
    flags: list[str],
    tool_version: str,
) -> dict[str, Any]:
    """채택된 단위 하나 → 조각 산출 레코드(synthetic_text_jsonl, 생성 공통 §G9.2)."""
    p = env.p
    assert p.model is not None
    att = o.attempts[-1]
    spec = spec_of(env)
    sampling = p.sampling[p.model.name].model_dump() if p.sampling else None
    return {
        "id": f"{u.id}~r00",
        "text": o.text,
        "source": u.source,
        "metadata": {
            "render": {"dialect": "raw", "renderer": TOOL, "version": tool_version},
            "doc_role": "corpus",
            "origin_method": "llm_permitted",
            "origin_model": p.model.name,
            "gen": {
                "purpose": p.purpose,
                "unit_id": u.id,
                "unit_key": att["unit_key"],
                "source_doc_id": u.doc_id,
                "chunk_sha256": u.sha256,
                "variant": 0,
                "style": u.style,
                "audience": u.audience,
                "use": "pilot_only" if p.scope == "pilot" else "train",
                "attempt": att["attempt"],
                "generator": {
                    "name": p.model.name,
                    "family": p.model.family,
                    "repo": p.model.repo,
                    "revision": p.model.revision,
                    "revision_verified": False,
                    "served_model": served_model,
                },
                "engine": {"name": engine.name, "version": engine.version},
                "harness": {"kind": p.harness, "version": harness_version(p.harness)},
                "skills": [env.skill(n).descriptor() for n in spec.gen_skills(u.stratum, u.style)],
                "tools": [t.descriptor() for t in gen_tools(env, u)]
                if p.harness == "agent"
                else [],
                "prompt": {
                    "id": PROMPT_GEN_ID,
                    "sha256": G.sha_hex(prompt_template(PROMPT_GEN_ID)),
                },
                "sampling": sampling,
                "checks": {k: v for k, v in att["c1"].items() if v in ("pass", "skip")},
                "judge": {
                    "verdict": (o.c2 or {}).get("verdict"),
                    "reasons": (o.c2 or {}).get("reasons", []),
                    "quotes_ok": (o.c2 or {}).get("quotes_ok"),
                    "calls": o.judge_calls,
                },
                "cleanup": att["cleanup"],
                "flags": flags,
                "eval_refs": [],
            },
        },
    }


G.register_purpose(
    G.PurposeSpec(
        name="cpt",
        gen_skills=gen_skill_names,
        judge_skills=judge_skill_names,
        c1_checks=C1_IDS,
        judge_rubric="rj-base",
        record_builder=build_cpt_piece,
        output_type="synthetic_text_jsonl",
        exact_answer=False,
        dialogue=False,
        human_audit=True,
    )
)
