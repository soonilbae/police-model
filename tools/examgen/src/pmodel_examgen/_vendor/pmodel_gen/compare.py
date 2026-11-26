# vendored from: packages/pmodel-gen/src/pmodel_gen/compare.py
# sha256: 0cd3e0852f719d210866fdd671e1aa94b84e18a509953e9b299cd22d2ce9109f
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 사람용 표 줄
"""파일럿 비교표 `compare`(생성 공통 §G15.7·엔진 설계 §E2.3 `compare`) — 도구 × 모델 갈래마다 주 지표·흐름·결함·비용·고려 사항. 추천은 내지 않음(도구는 판정하지 않고 재료를 냄).

수치는 단위 장부(units/·calls/)에서 다시 셈한다(자기 인증 금지) — 장부 measure 를 옮기지 않는다. 처리량·다양성처럼 장부에 없는 몫만 갈래 산출의 measure 를
옮기고 표에 「장부 밖 measure」로 표시한다. 같은 조건 확인 `compare.same_setup`: 같은 도구의 갈래끼리 입력·skill·도구·프롬프트·검사기·하네스·파라미터가 같아야 한다.

옛 `rephrase/compare.py` 를 엔진으로 옮긴 것이다 — 이름·인자·표 꼴·measure 이름(`<도구>.compare.*`)은 그대로이고, 도구 이름·파라미터 모델·`params_for`·measure 뜻·cache_ignore 는 도구 맥락(`GenTool`)에서 받는다.
한 도구(rephrase)만 이 명령을 연다(qagen 은 안 엶 — 그래도 qagen 장부를 `arms` 로 읽을 수는 있다: 장부 두 층이면 맨 아래 층 줄로 셈).
"""

from __future__ import annotations

import math
import random
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import CELLS
from .bound import F, M
from .measures import usage_of

if TYPE_CHECKING:
    from .gencli import GenTool

BOOT_N = 2000  # 계약 상수 compare.bootstrap_n
BOOT_SEED = 20261112
SETUP_KEYS = (
    "inputs",
    "skills",
    "judge_skills",
    "tools",
    "judge_tools",
    "prompt_ids",
    "checker_version",
    "harness",
    "setup_params_sha256",
    "pack",  # §E9.9 ⑩ — 묶음 요청 지문(units.json 머리 pack.request_digest). 옛 장부엔 칸이 없어 None 끼리 같음
)
#: 생성 칸 꼴 비교(GE84 — 같은 모델·harness 만 다른 갈래)에서 빼는 칸 — harness 가 바꾸는 칸(생성 도구 정의·설정 지문에 harness 값이 듦).
#: 대신 harness 블록은 꼴 표지(kind·runner·version)를 뺀 나머지(호출 상한·자기 검사 도구·재시도)가 같아야 한다.
HARNESS_SPLIT_KEYS = ("harness", "tools", "setup_params_sha256")
HARNESS_FORM_KEYS = ("kind", "runner", "version")
OUT_TYPE = "gen_compare"


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)


def _top(c: Counter[str], k: int = 5) -> list[list[Any]]:
    return [[a, b] for a, b in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:k]]


def _pct(n: int, d: int) -> float | None:
    return None if d == 0 else round(n / d, 6)


def _q(vals: list[float], q: float) -> float | None:
    s = sorted(vals)
    return None if not s else s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


class Arm:
    def __init__(self, inp: F.Input) -> None:
        self.inp = inp
        self.units_doc = F.read_json(inp.dir / "units.json")
        raw = list(F.iter_shards(inp.dir / "units"))
        # 장부 두 층(qagen: 조각 줄 kind = unit + 문항 자리 줄 kind = slot)이면 비교 단위는 맨 아래 층(자리) — 조각 줄을 같이 세면 이중으로 셈
        leaf = "slot" if any(ln.get("kind") == "slot" for ln in raw) else "unit"
        self.lines = [ln for ln in raw if ln.get("kind", "unit") == leaf]
        self.calls = list(F.iter_shards(inp.dir / "calls"))
        self.measures = inp.measures()

    @property
    def tool(self) -> str:
        return str(self.units_doc["tool"])

    @property
    def model(self) -> str:
        return str(self.units_doc["model"]["name"])

    @property
    def harness(self) -> str:
        """생성 칸 꼴(agent|single_call) — 옛 장부도 harness.kind 를 가짐."""
        return str((self.units_doc.get("harness") or {}).get("kind") or "")


def arm_labels(arms: list[Arm]) -> dict[int, str]:
    """표 줄 이름 — 같은 도구에 같은 모델 갈래가 여럿이면(생성 칸 꼴 비교 — GE84) `모델·하네스`, 아니면 모델 이름(옛 표 꼴 그대로)."""
    seen: Counter[tuple[str, str]] = Counter((a.tool, a.model) for a in arms)
    return {
        id(a): (f"{a.model}·{a.harness}" if seen[(a.tool, a.model)] > 1 else a.model) for a in arms
    }


def precheck_arms(ins: list[F.Input]) -> list[F.Finding]:
    f: list[F.Finding] = []
    arms = []
    for i in ins:
        try:
            arms.append(Arm(i))
        except (OSError, ValueError, KeyError) as e:
            f.append(
                F.Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"{i.ref}: 단위 장부를 읽지 못합니다 — {type(e).__name__}: {e}",
                )
            )
    if f:
        return f
    for a in arms:
        if a.units_doc.get("scope") != "pilot":
            f.append(
                F.Finding(
                    "compare.pilot_only",
                    "input_invalid",
                    f"{a.inp.ref}: 파일럿 장부(scope = pilot)가 아닙니다(scope {a.units_doc.get('scope')!r})",
                )
            )
    by_tool: dict[str, list[Arm]] = {}
    for a in arms:
        by_tool.setdefault(a.tool, []).append(a)
    for tool, group in by_tool.items():
        # 갈래는 모델 또는 하네스로 가른다(GE84) — 같은 모델이면 harness 만 달라야, 모델이 다르면 harness 도 같아야
        for i, base in enumerate(group):
            for other in group[i + 1 :]:
                same_model = base.model == other.model
                keys = [k for k in SETUP_KEYS if not (same_model and k in HARNESS_SPLIT_KEYS)]
                diff = [k for k in keys if _setup_value(base, k) != _setup_value(other, k)]
                if same_model and _harness_rest(base) != _harness_rest(other):
                    diff.append("harness(꼴 밖 칸)")
                if diff:
                    f.append(
                        F.Finding(
                            "compare.same_setup",
                            "compare_setup_mismatch",
                            f"비교할 갈래끼리 {', '.join(diff)} 이 다릅니다({tool}: {base.model}·{base.harness} ↔ {other.model}·{other.harness}) — 같은 표본·skill 판·검사기로 갈래를 다시 돌린 뒤 비교",
                        )
                    )
        pairs = Counter((a.model, a.harness) for a in group)
        if any(n > 1 for n in pairs.values()):
            f.append(
                F.Finding(
                    "compare.same_setup",
                    "compare_setup_mismatch",
                    f"같은 도구({tool})에 같은 모델·같은 하네스 갈래가 둘 이상입니다 — 갈래는 모델 또는 하네스로 갈라야 합니다",
                )
            )
    return f


def _harness_rest(a: Arm) -> dict[str, Any]:
    return {
        k: v for k, v in (a.units_doc.get("harness") or {}).items() if k not in HARNESS_FORM_KEYS
    }


def _setup_value(a: Arm, k: str) -> Any:
    v = a.units_doc.get(k)
    if k == "pack":
        return (v or {}).get("request_digest")
    if (
        k == "inputs"
    ):  # 입력 조각 content_id 만(registry·blocklist 는 같은 판이어야 하지만 reuse 는 갈래마다 달라도 됨)
        return [x for x in (v or []) if x.get("role") == "chunks"]
    return v


# ───────────────────────────── 한 갈래의 줄 ─────────────────────────────


def row_of(a: Arm, licenses: list[str]) -> dict[str, Any]:
    lines = [ln for ln in a.lines if ln["status"] != "skipped"]
    n = len(lines)
    first_ok = [
        ln
        for ln in lines
        if ln["attempts"]
        and not ln["attempts"][0].get("c1_failed")
        and ln["status"] != "gen_failed"
    ]
    c1_fail0 = [ln for ln in lines if ln["attempts"] and ln["attempts"][0].get("c1_failed")]
    recov = [
        ln for ln in c1_fail0 if len(ln["attempts"]) > 1 and not ln["attempts"][1].get("c1_failed")
    ]
    at_c2 = [ln for ln in lines if ln.get("c2")]
    c2_ok = [
        ln for ln in at_c2 if ln["c2"].get("outcome") == "pass"
    ]  # 묶음 단계(근접 중복)가 C2 통과 뒤에 내린 것은 C2 탈락이 아님
    gen = [ln for ln in lines if ln["status"] == "generated"]
    c1r: Counter[str] = Counter()
    c2r: Counter[str] = Counter()
    atts = [x for ln in lines for x in ln["attempts"] if "transport" not in x]
    for x in atts:
        for fl in x.get("c1_failed", []):
            c1r[fl["check"]] += 1
    for ln in at_c2:
        if ln["c2"]["outcome"] != "pass":
            c2r[ln["c2"]["outcome"]] += 1
    cleanup: Counter[str] = Counter(c["kind"] for x in atts for c in x.get("cleanup", []))
    by_cell: dict[str, list[dict[str, Any]]] = {c: [] for c in CELLS}
    for r in a.calls:
        by_cell[r["cell"]].append(r)

    def toks(rs: list[dict[str, Any]]) -> tuple[int, int]:
        pi = po = 0
        for r in rs:
            x, y = usage_of(r)
            pi, po = pi + x, po + y
        return pi, po

    ti = sum(toks(v)[0] for v in by_cell.values())
    to = sum(toks(v)[1] for v in by_cell.values())
    jt = sum(toks(by_cell["judge"]))
    lat = [float(sum(r["http"]["latency_ms"])) for r in a.calls]
    gcalls = [sum(len(x.get("call_keys", [])) for x in ln["attempts"]) for ln in lines]
    jcalls = [
        len(ln["c2"]["call_keys"]) for ln in at_c2 if ln["c2"].get("call_keys")
    ]  # 왕복 불일치로 판정에 안 간 자리는 안 셈
    first_prompt = [
        usage_of(r)[0]
        for r in by_cell["gen"]
        if r["turn"] == 0 and r["attempt"] == 0 and r["unit_id"]
    ]
    # 판 2.11 — 유효 채택률(채택이면서 다양성 하한 통과 ÷ 단위): 단위 줄에 `diversity` 가 있는 갈래(rephrase 판 2.11 이후)만 — 없으면 재지 않음(null)
    has_div = any("diversity" in ln for ln in lines)
    floor_met = sum(1 for ln in gen if (ln.get("diversity") or {}).get("status") == "ok")
    probes = a.units_doc.get("probes")
    lo, hi = wilson(len(first_ok), n)
    doc = a.units_doc
    lic = doc["model"]["license"]
    allowed = lic in licenses
    m = a.measures
    return {
        "tool": a.tool,
        "model": a.model,
        "harness": a.harness,
        "license": lic,
        "license_allowed": allowed,
        "n_units": n,
        "metrics": {
            "c1_pass_first": {
                "n": n,
                "pass": len(first_ok),
                "rate": _pct(len(first_ok), n),
                "ci95": [lo, hi],
            },
            "accept_rate": {"n": n, "generated": len(gen), "rate": _pct(len(gen), n)},
            "effective_accept_rate": None
            if not has_div
            else {
                "n": n,
                "floor_met": floor_met,
                "rate": _pct(floor_met, n),
                "note": "주 지표 — 채택이면서 다양성 하한 통과(채택률은 보조)",
            },
            "retry_recovery": {
                "n": len(c1_fail0),
                "recovered": len(recov),
                "rate": _pct(len(recov), len(c1_fail0)),
            },
            "c2_pass_aux": {
                "n": len(at_c2),
                "pass": len(c2_ok),
                "rate": _pct(len(c2_ok), len(at_c2)),
                "note": "보조 — 같은 모델의 자기 판정",
            },
            "judge_probe_sensitivity": None
            if not probes
            else {
                "n": len(probes),
                "caught": sum(1 for x in probes if x["caught"]),
                "rate": _pct(sum(1 for x in probes if x["caught"]), len(probes)),
            },
            "top_reasons": {"c1": _top(c1r), "c2": _top(c2r)},
            "refusal_empty_rate": _pct(
                sum(c1r.get(k, 0) for k in ("c1.refusal", "c1.empty_form")), len(atts)
            ),
            "think_leak_rate": _pct(c1r.get("c1.think_leak", 0), len(atts)),
            "call_limit_rate": {
                "gen": _pct(c1r.get("c1.call_limit", 0), len(atts)),
                "judge": _pct(c2r.get("c2.judge_incomplete", 0), len(at_c2)),
            },
            "transport_failure_rate": _pct(
                sum(1 for ln in lines if ln["status"] == "gen_failed"), n
            ),
            "latency_ms": {"p50": _q(lat, 0.5), "p90": _q(lat, 0.9)},
            "tokens_per_accepted": None if not gen else round((ti + to) / len(gen), 1),
            "calls_per_unit": {
                "gen_p50": _q([float(x) for x in gcalls], 0.5),
                "judge_p50": _q([float(x) for x in jcalls], 0.5),
            },
            "judge_token_share": None if ti + to == 0 else round(jt / (ti + to), 4),
            "cleanup_total": sum(cleanup.values()),
            "cleanup_by_kind": {
                k: cleanup.get(k, 0) for k in ("head", "tail", "annotation", "wrapper")
            },
            "chunk_tokens_p90": _q([float(x) for x in first_prompt], 0.9),
        },
        "outside_ledger": {
            "throughput": m.get(f"{a.tool}.throughput"),
            "diversity": m.get(f"{a.tool}.diversity"),
            "note": "장부 밖 measure(갈래 산출의 measures.json 에서 옮김) — 장부에서 다시 셀 수 없는 칸",
        },
        "audit_accuracy": None,
        "considerations": {
            "license": lic,
            "license_allowed": allowed,
            "pilot_note": None
            if allowed
            else "파일럿 측정용 — 대량·mix 로 넘기지 않음(Q2-161 결정 대기)",
            "revision_verified": False,  # 끝점으로는 서빙 판을 검증할 수 없음 — 등록부 revision 은 사람이 확인한 값
            "endpoint": doc.get("endpoint"),
        },
    }


# ───────────────────────────── 차이(짝 부트스트랩) ─────────────────────────────


def _indicators(a: Arm) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for ln in a.lines:
        if ln["status"] == "skipped":
            continue
        out[ln["unit_id"]] = {
            "c1_pass_first": int(
                bool(ln["attempts"])
                and not ln["attempts"][0].get("c1_failed")
                and ln["status"] != "gen_failed"
            ),
            "accept_rate": int(ln["status"] == "generated"),
        }
    return out


def diffs_of(arms: list[Arm]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    by_tool: dict[str, list[Arm]] = {}
    for a in arms:
        by_tool.setdefault(a.tool, []).append(a)
    for tool, group in sorted(by_tool.items()):
        if len(group) != 2:
            continue
        a, b = sorted(group, key=lambda x: (x.model, x.harness))
        lab = arm_labels(group)
        ia, ib = _indicators(a), _indicators(b)
        common = sorted(set(ia) & set(ib))
        for metric in ("c1_pass_first", "accept_rate"):
            d = [ia[u][metric] - ib[u][metric] for u in common]
            if not d:
                out.append(
                    {
                        "tool": tool,
                        "metric": metric,
                        "a": lab[id(a)],
                        "b": lab[id(b)],
                        "n_pairs": 0,
                        "est": None,
                        "lo": None,
                        "hi": None,
                    }
                )
                continue
            rnd = random.Random(f"{BOOT_SEED}:{tool}:{metric}")
            k = len(d)
            means = sorted(sum(d[rnd.randrange(k)] for _ in range(k)) / k for _ in range(BOOT_N))
            out.append(
                {
                    "tool": tool,
                    "metric": metric,
                    "a": lab[id(a)],
                    "b": lab[id(b)],
                    "n_pairs": k,
                    "est": round(sum(d) / k, 6),
                    "lo": round(means[int(0.025 * BOOT_N)], 6),
                    "hi": round(means[int(0.975 * BOOT_N) - 1], 6),
                }
            )
    return out


# ───────────────────────────── 표 ─────────────────────────────


def _fmt(v: Any) -> str:
    if v is None:
        return "재지 않음"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def _rate(x: Any) -> str:
    return "재지 않음" if x is None else _fmt(x.get("rate") if isinstance(x, dict) else x)


def render_md(report: dict[str, Any]) -> str:
    rows = report["rows"]
    head = [
        "도구",
        "모델",
        "단위",
        "첫 시도 C1 통과(95% 구간)",
        "채택률",
        "유효 채택률(다양성 하한 통과)",
        "사람 감사 정확도",
        "재시도 회복",
        "2차 통과(보조·자기 판정)",
        "판정 감도",
        "거절·빈 양식",
        "생각 샘",
        "호출 상한(생성/판정)",
        "전송 실패",
        "지연 p50/p90(ms)",
        "채택 1건당 토큰",
        "단위당 호출(생성/판정)",
        "판정 토큰 몫",
        "주석 제거",
        "조각 토큰 p90",
    ]
    lines = [
        "# 생성 파일럿 비교표",
        "",
        "> 추천은 없습니다 — 고르는 일은 사람입니다. 사람 감사 정확도는 이번 회차에 재지 않았습니다(다음 회차 감사 뒤 채움).",
        "",
        "| " + " | ".join(head) + " |",
        "|" + "---|" * len(head),
    ]
    for r in rows:
        m = r["metrics"]
        c = m["c1_pass_first"]
        lines.append(
            "| "
            + " | ".join(
                [
                    r["tool"],
                    r.get("arm") or r["model"],
                    str(r["n_units"]),
                    f"{_fmt(c['rate'])} ({_fmt(c['ci95'][0])}~{_fmt(c['ci95'][1])})",
                    _rate(m["accept_rate"]),
                    _rate(m["effective_accept_rate"]),
                    _fmt(r["audit_accuracy"]),
                    _rate(m["retry_recovery"]),
                    _rate(m["c2_pass_aux"]),
                    _rate(m["judge_probe_sensitivity"]),
                    _fmt(m["refusal_empty_rate"]),
                    _fmt(m["think_leak_rate"]),
                    f"{_fmt(m['call_limit_rate']['gen'])}/{_fmt(m['call_limit_rate']['judge'])}",
                    _fmt(m["transport_failure_rate"]),
                    f"{_fmt(m['latency_ms']['p50'])}/{_fmt(m['latency_ms']['p90'])}",
                    _fmt(m["tokens_per_accepted"]),
                    f"{_fmt(m['calls_per_unit']['gen_p50'])}/{_fmt(m['calls_per_unit']['judge_p50'])}",
                    _fmt(m["judge_token_share"]),
                    str(m["cleanup_total"]),
                    _fmt(m["chunk_tokens_p90"]),
                ]
            )
            + " |"
        )
    if any(r.get("pair_labels") for r in rows):
        lines += ["", "## 짝 라벨 결함률(참고 — 생성 칸 꼴 비교, D2-0478 ③)", ""]
        for r in rows:
            pl = r.get("pair_labels")
            lines.append(
                f"- {r['tool']} · {r.get('arm') or r['model']}: "
                + (
                    "짝 라벨 없음"
                    if not pl
                    else f"{_fmt(pl['rate'])} ({pl['k']}/{pl['n']}, 감사자 갈림 {pl['split_excluded']} 뺌)"
                )
            )
    lines += ["", "## 탈락 이유 상위 5", ""]
    for r in rows:
        t = r["metrics"]["top_reasons"]
        lines.append(
            f"- {r['tool']} · {r.get('arm') or r['model']} — C1: {t['c1'] or '없음'} · C2: {t['c2'] or '없음'}"
        )
    lines += ["", "## 최종 선택 때 고려 사항", ""]
    for r in rows:
        c = r["considerations"]
        ep = c.get("endpoint") or {}
        lines.append(
            f"- {r['tool']} · {r.get('arm') or r['model']} — 라이선스 {c['license']} · 학습 허용 목록 {'안' if c['license_allowed'] else '밖'}"
            + ("" if c["license_allowed"] else f" · {c['pilot_note']}")
            + f" · 서빙 판 확인(revision_verified) {c['revision_verified']} · 끝점 0번 검사: 도구 호출 {ep.get('tool_calls')} · 구조 출력 강제 {ep.get('json_schema')} · 고정 요청 토큰 {ep.get('fixed_prompt_tokens')}"
        )
    lines += ["", "## 두 갈래 차이(짝 부트스트랩 95% 구간)", ""]
    if not report["diff"]:
        lines.append("- 갈래가 둘인 도구가 없어 차이를 내지 않았습니다.")
    for d in report["diff"]:
        lines.append(
            f"- {d['tool']} · {d['metric']}: {d['a']} − {d['b']} = {_fmt(d['est'])} ({_fmt(d['lo'])}~{_fmt(d['hi'])}, 짝 {d['n_pairs']})"
        )
    lines += ["", "## 조건", ""]
    for a, s in report["setup"].items():
        lines.append(
            f"- {a}: 입력 조각 {s['chunks_content_id'][:23]}… · 검사기 {s['checker_version']} · skill {len(s['skills'])}+{len(s['judge_skills'])} · 샘플링 {s['sampling']}"
        )
    return "\n".join(lines) + "\n"


def render_tsv(report: dict[str, Any]) -> str:
    cols = [
        "tool",
        "model",
        "n_units",
        "c1_pass_first",
        "c1_pass_first_lo",
        "c1_pass_first_hi",
        "accept_rate",
        "effective_accept_rate",
        "audit_accuracy",
        "retry_recovery",
        "c2_pass_aux",
        "judge_probe_sensitivity",
        "refusal_empty_rate",
        "think_leak_rate",
        "transport_failure_rate",
        "tokens_per_accepted",
        "license",
        "license_allowed",
    ]
    out = ["\t".join(cols)]
    for r in report["rows"]:
        m = r["metrics"]
        vals = [
            r["tool"],
            r["model"],
            r["n_units"],
            m["c1_pass_first"]["rate"],
            m["c1_pass_first"]["ci95"][0],
            m["c1_pass_first"]["ci95"][1],
            m["accept_rate"]["rate"],
            (m["effective_accept_rate"] or {}).get("rate"),
            r["audit_accuracy"],
            m["retry_recovery"]["rate"],
            m["c2_pass_aux"]["rate"],
            (m["judge_probe_sensitivity"] or {}).get("rate"),
            m["refusal_empty_rate"],
            m["think_leak_rate"],
            m["transport_failure_rate"],
            m["tokens_per_accepted"],
            r["license"],
            r["license_allowed"],
        ]
        out.append("\t".join("" if v is None else str(v) for v in vals))
    return "\n".join(out) + "\n"


def pair_labels(a: Arm, audits: list[tuple[Any, list[dict], list[dict]]]) -> dict[str, Any] | None:
    """생성 칸 꼴 비교의 짝 라벨(GE84·D2-0478 ③) — 개발 묶음 행 가운데 층위 `pair` 이고 글 sha 가 이 갈래 **채택 단위의 마지막 시도 글**과 같은 행의
    두 감사자 일치 결함 몫(참고). 행 판단은 judge_compare 와 같은 규칙(감사자 갈림·하나뿐인 행 뺌). 짝 라벨 행이 없으면 None."""
    if not audits:
        return None
    from .judgecmp import row_judgments  # noqa: PLC0415 — judgecmp 가 이 모듈을 import

    judg, rows = row_judgments(audits)
    shas = set()
    for ln in a.lines:
        if ln["status"] == "generated":
            got = [x.get("text_sha256") for x in ln["attempts"] if x.get("text_sha256")]
            if got:
                shas.add(got[-1])
    mine = [r for r in rows.values() if r.get("layer") == "pair" and r.get("text_sha256") in shas]
    if not mine:
        return None
    js = [judg.get(r["row_id"]) for r in mine]
    k, n = sum(1 for j in js if j == "defect"), sum(1 for j in js if j in ("defect", "ok"))
    return {
        "k": k,
        "n": n,
        "split_excluded": sum(1 for j in js if j == "split"),
        "rate": _pct(k, n),
        "note": "참고 — 짝 라벨(층위 pair) 가운데 이 갈래 채택 글과 이어진 행의 두 감사자 일치 결함 몫. 「크게 나빠짐」 안전 확인용",
    }


def build_report(
    arms: list[Arm],
    licenses: list[str],
    inputs: list[dict[str, str]],
    audits: list[tuple[Any, list[dict], list[dict]]] | None = None,
) -> dict[str, Any]:
    order = sorted(arms, key=lambda x: (x.tool, x.model, x.harness))
    lab = arm_labels(arms)
    rows = []
    for a in order:
        r = row_of(a, licenses)
        r["arm"] = lab[id(a)]
        r["pair_labels"] = pair_labels(a, audits or [])
        rows.append(r)
    setup: dict[str, Any] = {}
    for a in order:
        d = a.units_doc
        setup[f"{a.tool}/{lab[id(a)]}"] = {
            "chunks_content_id": next(
                (x["content_id"] for x in d["inputs"] if x["role"] == "chunks"), ""
            ),
            "checker_version": d["checker_version"],
            "skills": d["skills"],
            "judge_skills": d["judge_skills"],
            "harness": d["harness"],
            "pack": _setup_value(a, "pack"),
            "sampling": d["sampling"],
            "setup_params_sha256": d["setup_params_sha256"],
        }
    return {"rows": rows, "diff": diffs_of(arms), "setup": setup, "inputs": inputs}


def compare_measure_names(tool_name: str) -> list[str]:
    """`<도구>.compare.rows|setup|diff` — measure 이름은 도구 앞머리로(계약 시험 `compare.*` measure 이름)."""
    return [f"{tool_name}.compare.{k}" for k in ("rows", "setup", "diff")]


# ───────────────────────────── 명령 · 검사 ─────────────────────────────


def run_compare(
    tool: GenTool,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    del t0
    p = tool.params_cls.model_validate(raw)
    assert p.arms
    ins = [
        F.load_input(
            out,
            f"arms[{i}]",
            r.model_dump(),
            expect_type="generation_units",
            consumer_is_sample=True,
        )
        for i, r in enumerate(p.arms)
    ]
    body = F.resolved_body(
        role="report",
        command="compare",
        params=tool.params_for(p, "compare", "builtin"),
        cache_ignore=tool.cache_ignore,
    )
    auds = [
        F.load_input(
            out, f"audits[{i}]", r.model_dump(), expect_type="gen_audit", consumer_is_sample=True
        )
        for i, r in enumerate(getattr(p, "audits", None) or [])
    ]
    parents = [{"role": "arms", "content_id": i.content_id} for i in ins] + [
        {"role": "audits", "content_id": i.content_id} for i in auds
    ]
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get("report") or "gen-pilot-compare")
    hit = F.cached(out, key, name)
    if hit is not None:
        return {"report": hit.relative_to(out).as_posix(), "cached": {"report": True}}
    arms = [Arm(i) for i in ins]
    from .judgecmp import _read_audit  # noqa: PLC0415

    report = build_report(
        arms,
        p.training_licenses,
        [{"role": i.role, "content_id": i.content_id} for i in [*ins, *auds]],
        [_read_audit(i.dir) for i in auds],
    )
    names = compare_measure_names(tool.name)
    m: dict[str, Any] = dict.fromkeys(names)
    m[names[0]] = len(report["rows"])
    m[names[1]] = {
        k: {
            "setup_params_sha256": v["setup_params_sha256"],
            "checker_version": v["checker_version"],
        }
        for k, v in report["setup"].items()
    }
    m[names[2]] = {
        f"{d['tool']}.{d['metric']}": {"est": d["est"], "lo": d["lo"], "hi": d["hi"]}
        for d in report["diff"]
    }

    def write(d: Path) -> None:
        F.write_json(d / "compare.json", report)
        (d / "compare.md").write_text(render_md(report), encoding="utf-8")
        (d / "compare.tsv").write_text(render_tsv(report), encoding="utf-8")

    oc = F.Outcome(
        "report",
        OUT_TYPE,
        name,
        body,
        parents,
        F.rights_min([]),
        write,
        lambda d: post_report(tool, d, out, p),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=tool.meaning,
        argv=argv,
        bundle=bundle,
        command="compare",
        ignored={k: raw[k] for k in tool.cache_ignore if k in raw},
    )
    return {"report": final.relative_to(out).as_posix(), "cached": {"report": False}}


def post_report(tool: GenTool, d: Path, out: Path, p: Any) -> list[F.Finding]:
    f: list[F.Finding] = []
    for fn in ("compare.json", "compare.md", "compare.tsv"):
        if not (d / fn).is_file():
            f.append(F.Finding("compare.fields", "postcheck_failed", f"{fn} 가 없습니다"))
    if f:
        return f
    got = F.read_json(d / "compare.json")
    if not {"rows", "diff", "setup", "inputs"} <= set(got):
        return [F.Finding("compare.fields", "postcheck_failed", "compare.json 키가 어긋남")]
    assert p.arms
    arms = [
        Arm(
            F.load_input(
                out,
                f"arms[{i}]",
                r.model_dump(),
                expect_type="generation_units",
                consumer_is_sample=True,
            )
        )
        for i, r in enumerate(p.arms)
    ]
    want = {(a.tool, a.model, a.harness): a for a in arms}
    for r in got["rows"]:
        a = want.get((r["tool"], r["model"], r.get("harness") or "")) or next(
            (
                x
                for x in arms
                if (x.tool, x.model) == (r["tool"], r["model"]) and "harness" not in r
            ),
            None,
        )
        if a is None:
            f.append(
                F.Finding(
                    "compare.recompute",
                    "postcheck_failed",
                    f"{r['tool']}/{r['model']} 줄에 해당하는 입력 장부가 없습니다",
                )
            )
            continue
        lines = [ln for ln in a.lines if ln["status"] != "skipped"]
        n = len(lines)
        first = sum(
            1
            for ln in lines
            if ln["attempts"]
            and not ln["attempts"][0].get("c1_failed")
            and ln["status"] != "gen_failed"
        )
        gen = sum(1 for ln in lines if ln["status"] == "generated")
        c2 = [ln for ln in lines if ln.get("c2")]
        m = r["metrics"]
        checks = {
            "n_units": (r["n_units"], n),
            "c1_pass_first": (m["c1_pass_first"]["pass"], first),
            "accept_rate": (m["accept_rate"]["generated"], gen),
            "c2_pass_aux": (m["c2_pass_aux"]["n"], len(c2)),
        }
        if m.get("effective_accept_rate") is not None:
            checks["effective_accept_rate"] = (
                m["effective_accept_rate"]["floor_met"],
                sum(
                    1
                    for ln in lines
                    if ln["status"] == "generated"
                    and (ln.get("diversity") or {}).get("status") == "ok"
                ),
            )
        for k, (g, w) in checks.items():
            if g != w:
                f.append(
                    F.Finding(
                        "compare.recompute",
                        "postcheck_failed",
                        f"{r['tool']}/{r['model']} {k}: 표 {g} ≠ 장부에서 다시 센 값 {w}",
                    )
                )
    if len(got["rows"]) != len(arms):
        f.append(
            F.Finding(
                "compare.recompute", "postcheck_failed", "표의 줄 수가 입력 갈래 수와 다릅니다"
            )
        )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    rows_name = compare_measure_names(tool.name)[0]
    if ms.get(rows_name) != len(got["rows"]):
        f.append(
            F.Finding(
                "compare.recompute",
                "postcheck_failed",
                f"measure {rows_name} 가 표와 다릅니다",
            )
        )
    return f + F.common_postcheck(d, compare_measure_names(tool.name))
