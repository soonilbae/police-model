# vendored from: packages/pmodel-gen/src/pmodel_gen/measures.py
# sha256: dcaf215ddfa60fdaea34cebe6fb3eb6df5ae7f323ac902d88d784d2d1f1f8e47
# SPDX-License-Identifier: Apache-2.0
"""측정 — 칸별 호출·토큰·지연, 상태·손실 장부, 비밀 검사, 분위수(§E2.2 `measures`)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import CELLS, cell_base
from .canon import sha_hex
from .flow import UnitOutcome


def pct(n: int, d: int) -> float | None:
    return None if d == 0 else round(n / d, 6)


def quantiles(values: Sequence[float], qs: Sequence[float] = (0.5, 0.9)) -> dict[str, float | None]:
    s = sorted(values)
    out: dict[str, float | None] = {}
    for q in qs:
        key = "p" + str(int(round(q * 100)))
        out[key] = (
            None if not s else s[min(len(s) - 1, max(0, -(-int(q * 1000) * len(s) // 1000) - 1))]
        )
    return out


def usage_of(rec: Mapping[str, Any]) -> tuple[int, int]:
    u = rec["response"]["raw"].get("usage") or {}
    return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)


def gen_measures(
    prefix: str,
    outcomes: Sequence[UnitOutcome],
    records: Sequence[Mapping[str, Any]],
    *,
    wall: float,
    ledger_counts: Mapping[str, int],
    concurrency: int,
) -> dict[str, Any]:
    """생성 공통 §G15.5 의 파일럿 measure(접두 `<도구>.`). 단위 장부·호출 기록에서 셈 — 0 과 「재지 않음」을 가름."""
    m: dict[str, Any] = {}
    units = [o for o in outcomes if o.status != "skipped"]
    n = len(units)
    first_pass = [
        o
        for o in units
        if o.attempts and o.attempts[0].get("c1_failed", None) == [] and o.status != "gen_failed"
    ]
    c1_failed0 = [o for o in units if o.attempts and o.attempts[0].get("c1_failed")]
    recovered = [
        o for o in c1_failed0 if len(o.attempts) > 1 and not o.attempts[1].get("c1_failed")
    ]
    at_c2 = [o for o in units if o.c2 is not None]
    gen_ok = [o for o in outcomes if o.status == "generated"]
    m[f"{prefix}.status"] = {
        "generated": len(gen_ok),
        "check_failed": {
            "c1": sum(1 for o in outcomes if o.status == "check_failed" and o.stage == "c1"),
            "c2": sum(1 for o in outcomes if o.status == "check_failed" and o.stage == "c2"),
        },
        "gen_failed": {
            k: sum(1 for o in outcomes if o.status == "gen_failed" and o.reasons == [k])
            for k in ("transport", "http_4xx")
        },
        "skipped": dict(
            sorted(Counter(o.reasons[0] for o in outcomes if o.status == "skipped").items())
        ),
    }
    m[f"{prefix}.c1_pass_first"] = {
        "n": n,
        "pass": len(first_pass),
        "rate": pct(len(first_pass), n),
    }
    m[f"{prefix}.retry_recovery"] = {
        "n": len(c1_failed0),
        "recovered": len(recovered),
        "rate": pct(len(recovered), len(c1_failed0)),
    }
    m[f"{prefix}.c2_pass"] = {
        "n": len(at_c2),
        "pass": sum(1 for o in at_c2 if o.status == "generated"),
        "rate": pct(sum(1 for o in at_c2 if o.status == "generated"), len(at_c2)),
    }
    m[f"{prefix}.accept_rate"] = {"n": n, "generated": len(gen_ok), "rate": pct(len(gen_ok), n)}
    c1r: Counter[str] = Counter()
    for o in units:
        for a in o.attempts:
            for f in a.get("c1_failed", []):
                c1r[f["check"]] += 1
    c2r = Counter(o.c2["outcome"] for o in at_c2 if o.c2 and o.c2["outcome"] != "pass")
    m[f"{prefix}.reasons"] = {
        "c1": dict(sorted(c1r.items())),
        "c2": {
            "verdict_no": c2r.get("fail", 0),
            "quote_missing": c2r.get("c2.quote_missing", 0) + c2r.get("c2.no_quote", 0),
            "parse": c2r.get("c2.parse", 0),
            "judge_incomplete": c2r.get("c2.judge_incomplete", 0),
        },
        "gen_failed": {
            k: sum(1 for o in outcomes if o.status == "gen_failed" and o.reasons == [k])
            for k in ("transport", "http_4xx")
        },
    }
    attempts = [a for o in units for a in o.attempts if "transport" not in a]
    m[f"{prefix}.refusal_empty_rate"] = pct(
        sum(
            1
            for a in attempts
            for f in a.get("c1_failed", [])
            if f["check"] in ("c1.refusal", "c1.empty_form")
        ),
        len(attempts),
    )
    m[f"{prefix}.think_leak_rate"] = pct(
        sum(1 for a in attempts for f in a.get("c1_failed", []) if f["check"] == "c1.think_leak"),
        len(attempts),
    )
    m[f"{prefix}.call_limit_rate"] = {
        "gen": pct(
            sum(
                1 for a in attempts for f in a.get("c1_failed", []) if f["check"] == "c1.call_limit"
            ),
            len(attempts),
        ),
        "judge": pct(
            sum(1 for o in at_c2 if o.c2 and o.c2["outcome"] == "c2.judge_incomplete"), len(at_c2)
        ),
    }
    by_cell: dict[str, dict[str, int]] = {c: {"in": 0, "out": 0, "calls": 0} for c in CELLS}
    lat: list[float] = []
    for r in records:
        pi, po = usage_of(r)
        c = by_cell[cell_base(r["cell"])]  # 여러 단계 생성 칸 gen.<단계> 는 gen 에 셈(gc-9)
        c["in"] += pi
        c["out"] += po
        c["calls"] += 1
        lat.append(float(sum(r["http"]["latency_ms"])))
    tin = sum(c["in"] for c in by_cell.values())
    tout = sum(c["out"] for c in by_cell.values())
    m[f"{prefix}.tokens"] = {
        "in": tin,
        "out": tout,
        "per_accepted": None if not gen_ok else round((tin + tout) / len(gen_ok), 1),
    }
    m[f"{prefix}.tokens_by_cell"] = {
        c: {"in": v["in"], "out": v["out"]} for c, v in by_cell.items()
    }
    m[f"{prefix}.calls"] = {
        **{c: v["calls"] for c, v in by_cell.items()},
        "sent": ledger_counts.get("sent", 0),
        "cached_partial": ledger_counts.get("cached_partial", 0),
        "cached_reuse": ledger_counts.get("cached_reuse", 0),
    }
    m[f"{prefix}.latency_ms"] = {**quantiles(lat, (0.5, 0.9, 0.99))}
    m[f"{prefix}.throughput"] = {
        "out_tokens_per_s": None if wall <= 0 else round(tout / wall, 3),
        "in_tokens_per_s": None if wall <= 0 else round(tin / wall, 3),
        "max_concurrency": concurrency,
    }
    gcalls = [o.gen_calls for o in units]
    m[f"{prefix}.calls_per_unit"] = {**quantiles(gcalls), "max": max(gcalls) if gcalls else None}
    m[f"{prefix}.judge_calls_per_unit"] = {
        **quantiles([o.judge_calls for o in at_c2]),
        "max": max((o.judge_calls for o in at_c2), default=None),
    }
    sc = [o.self_check_calls for o in units]
    m[f"{prefix}.self_check_calls"] = {
        "p50": quantiles(sc).get("p50"),
        "max": max(sc) if sc else None,
    }
    clean: Counter[str] = Counter()
    for o in outcomes:
        clean.update(o.cleanup_total)
    m[f"{prefix}.cleanup"] = {k: clean.get(k, 0) for k in ("head", "tail", "annotation", "wrapper")}
    return m


# ───────────────────────────── 산출 쓰기 ─────────────────────────────


#: 토큰 꼴 — 글자와 숫자가 함께 든 16자 이상 덩어리(뒤 `=` 채움 허용). 「bearer securities」 같은 영어 낱말은 숫자가 없어 안 걸린다(gc-12).
_TOKEN = r"(?=[A-Za-z0-9._~+/\-]*[0-9])(?=[A-Za-z0-9._~+/\-]*[A-Za-z])[A-Za-z0-9._~+/\-]{16,}=*"
#: 인증 머리 꼴(gc-12 — 옛 `Bearer\s+…{8,}`(re.I)는 판정 모델의 영어 추론(reasoning)에 나온 「bearer securities」(무기명 증권)를 잡아 논문 대량 시범이 끝에서 실패):
#: ① `Authorization` 머리(따옴표·`:`·`=` 뒤 인증 방식 + 값 — 값 길이 무관, 머리 이름·방식은 대소문자 무관)
#: ② 대소문자 그대로 `Bearer` + 토큰 꼴 ③ `api_key`/`api-key`/`apikey` + `:`·`=` + 토큰 꼴. 실제 키 값·끝점 주소는 needles 로 따로 대조.
_AUTH_RE = re.compile(  # 머리 이름은 글자 묶음으로 대소문자 무관(`re.I`·`\b` 보다 3배 빠름 — 대량 calls 수 GB 를 훑음)
    r"[Aa][Uu][Tt][Hh][Oo][Rr][Ii][Zz][Aa][Tt][Ii][Oo][Nn][\"']?\s*[:=]\s*[\"']?\s*(?i:bearer|basic|token|digest|apikey)\s+[A-Za-z0-9._~+/=\-]+"
    rf"|Bearer\s+{_TOKEN}"
    rf"|[Aa][Pp][Ii][_-]?[Kk][Ee][Yy][\"']?\s*[:=]\s*[\"']?\s*{_TOKEN}"
)


def secrets_problems(
    texts: Iterable[tuple[str, str]], *, key_values: Sequence[str] = (), urls: Sequence[str] = ()
) -> list[str]:
    """`gen.no_secrets` — 산출 전체에 인증 머리 꼴·키 값·끝점 주소가 없음. texts = (이름, 글)."""
    probs: list[str] = []
    needles = [k for k in key_values if k and len(k) >= 6] + [u for u in urls if u]
    for name, t in texts:
        if _AUTH_RE.search(t):
            probs.append(f"{name}: 인증 머리 꼴이 있습니다")
        for n in needles:
            if n in t:
                probs.append(
                    f"{name}: 키 값 또는 끝점 주소가 있습니다(앞 6자 sha {sha_hex(n[:6])[:8]})"
                )
    return probs
