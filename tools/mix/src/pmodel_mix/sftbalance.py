# SPDX-License-Identifier: Apache-2.0
"""출처별 수지 대사 — measure `mix.sft_balance` 와 사후 다시 셈 `mix.balance_recount`(mix.md §41.5 · 1차 재점검 권고 5).

줄 = 원천(`meta.source`). 원천마다 들어옴·거름(사유별)·남음·몫 밖·고유하게 들어감·산출 행·반복 사본·노출 열쇠·응답 토큰을 한자리에 적고,
갈래(안전·일반·도메인) × 경찰/경찰 밖 합을 행·고유·응답 토큰 세 몫으로 함께 보인다(1차 교훈 — 행 몫만으로는 노출과 학습량이 가려짐).
문턱·판정 없음(보고). 산출 레코드 바이트는 바꾸지 않는다(measure 만 더함).

셈 정의(measure 쪽 · 사후 다시 셈 쪽이 같은 함수를 씀):
- `rows` = 산출 행(반복 사본 포함) · `picked_unique` = 산출에 한 번 이상 든 입력 기록 수(열쇠 = (입력 키, 입력 id)) · `repeat_rows` = 차.
- `exposure_keys` = 산출 행의 `meta.exposure_key` 고유 수(원재료 축) · `exposure_max` = 그 원천 안에서 한 열쇠의 최다 행.
- `response_tokens` = 산출 행마다 마지막 assistant 글을 섞기 토크나이저로 센 토큰(특수 토큰 없이 — `mix.evidence_tokens` 와 같은 셈)의
  {sum, p50, p90, max} — 분포도 행 기준(반복 사본 포함) · 백분위 = 최근접 순위(정렬 뒤 ⌈q·n⌉ 번째) · 행이 없으면 sum 0 · 나머지 null(0 이 아님).
- 몫 셋: `share_rows`(분모 = Σrows = 총 건수) · `share_unique`(분모 = Σpicked_unique) · `share_response_tokens`(분모 = Σresponse_tokens.sum) — 분모 0 이면 null.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

MEASURE = "mix.sft_balance"
CHECK = "mix.balance_recount"
#: 수지 사후 검사가 어긋날 때 맨 앞에 붙는 뜻 한 줄(ux 2026-11-30 지적 2-1) — 결정적 셈의 회귀라 설정을 바꿔도 풀리지 않음
HEADER = (
    "출처별 수지가 맞지 않습니다 — 도구 결함(셈 회귀)이지 데이터·설정 문제가 아닙니다. 설정을 바꾸지 말고 "
    "run 디렉터리의 status.json failures 를 도구 관리자에게 보고합니다(아래 ⓐ~ⓔ = docs/tools/mix.md §41.5 대사 등식)"
)
BUCKETS = ("safety", "general", "domain")
SIDES = ("police", "nonpolice")
PERCENTILE_RULE = "nearest_rank"
BATCH = 256


def percentile(vals: list[int], q: float) -> int | None:
    """최근접 순위 백분위(정렬된 목록) — 빈 목록이면 None."""
    if not vals:
        return None
    return vals[max(0, math.ceil(q * len(vals) - 1e-12) - 1)]


def tok_stats(vals: Iterable[int]) -> dict[str, int | None]:
    v = sorted(vals)
    return {
        "sum": sum(v),
        "p50": percentile(v, 0.5),
        "p90": percentile(v, 0.9),
        "max": v[-1] if v else None,
    }


def _share(a: int, b: int) -> float | None:
    return a / b if b else None


def bucket_of(source: str, p: Any) -> str | None:
    """원천 → 갈래(닫힌 목록 셋 가운데 정확히 하나에 든 것 — classify 와 같은 규칙). 둘 이상·없음이면 None."""
    hits = [
        b
        for b, v in (
            ("safety", p.general_safety_sources),
            ("general", p.general_sources),
            ("domain", p.domain_sources or []),
        )
        if source in v
    ]
    return hits[0] if len(hits) == 1 else None


def _out_side(
    rows: Iterable[tuple[str, str | None, bool, str, tuple[str, str], int]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, dict[str, Any]]]]:
    """산출 쪽 셈(measure 와 사후 다시 셈이 같은 함수) — rows = (원천, 갈래, 경찰, 노출 열쇠, 입력 기록 열쇠, 응답 토큰) 행마다 하나(반복 포함).

    → (원천별 {rows, picked_unique, repeat_rows, exposure_keys, exposure_max, police_rows, response_tokens}, 갈래 × 경찰 {rows, picked_unique, response_tokens_sum})."""
    per: dict[str, dict[str, Any]] = {}
    toks: dict[str, list[int]] = {}
    keys: dict[str, set[tuple[str, str]]] = {}
    expo: dict[str, Counter[str]] = {}
    cell: dict[tuple[str, str], dict[str, Any]] = {}
    for src, b, pol, ekey, key, n in rows:
        s = per.setdefault(src, {"rows": 0, "police_rows": 0})
        s["rows"] += 1
        s["police_rows"] += bool(pol)
        toks.setdefault(src, []).append(n)
        keys.setdefault(src, set()).add(key)
        expo.setdefault(src, Counter())[ekey] += 1
        c = cell.setdefault(
            (str(b), SIDES[0] if pol else SIDES[1]), {"rows": 0, "keys": set(), "tok": 0}
        )
        c["rows"] += 1
        c["keys"].add(key)
        c["tok"] += n
    for src, s in per.items():
        s["picked_unique"] = len(keys[src])
        s["repeat_rows"] = s["rows"] - s["picked_unique"]
        s["exposure_keys"] = len(expo[src])
        s["exposure_max"] = max(expo[src].values())
        s["response_tokens"] = tok_stats(toks[src])
    by: dict[str, dict[str, dict[str, Any]]] = {}
    for b in BUCKETS:
        by[b] = {}
        for side in SIDES:
            c = cell.get((b, side)) or {"rows": 0, "keys": set(), "tok": 0}
            by[b][side] = {
                "rows": c["rows"],
                "picked_unique": len(c["keys"]),
                "response_tokens_sum": c["tok"],
            }
    # 갈래 밖(None — 원천 목록 배정 결함)은 precheck 가 막으므로 정상 산출에 없음. 있으면 칸을 따로 둬 합이 맞지 않게 하지 않음
    stray = {k: v for k, v in cell.items() if k[0] not in BUCKETS}
    if stray:
        by["unassigned"] = {
            side: {
                "rows": sum(v["rows"] for k, v in stray.items() if k[1] == side),
                "picked_unique": len(
                    set().union(*(v["keys"] for k, v in stray.items() if k[1] == side))
                ),
                "response_tokens_sum": sum(v["tok"] for k, v in stray.items() if k[1] == side),
            }
            for side in SIDES
        }
    return per, by


def _with_shares(
    per: dict[str, dict[str, Any]], by: dict[str, dict[str, dict[str, Any]]]
) -> tuple[dict[str, int], dict[str, dict[str, dict[str, Any]]]]:
    den = {
        "rows": sum(s["rows"] for s in per.values()),
        "picked_unique": sum(s["picked_unique"] for s in per.values()),
        "response_tokens": sum(s["response_tokens"]["sum"] for s in per.values()),
    }
    for s in per.values():
        s["share_rows"] = _share(s["rows"], den["rows"])
        s["share_unique"] = _share(s["picked_unique"], den["picked_unique"])
        s["share_response_tokens"] = _share(s["response_tokens"]["sum"], den["response_tokens"])
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for b, sides in by.items():
        out[b] = {}
        allc = {
            "rows": sum(v["rows"] for v in sides.values()),
            "picked_unique": sum(v["picked_unique"] for v in sides.values()),
            "response_tokens_sum": sum(v["response_tokens_sum"] for v in sides.values()),
        }
        for side, v in [*sides.items(), ("all", allc)]:
            out[b][side] = {
                **v,
                "share_rows": _share(v["rows"], den["rows"]),
                "share_unique": _share(v["picked_unique"], den["picked_unique"]),
                "share_response_tokens": _share(v["response_tokens_sum"], den["response_tokens"]),
            }
    return den, out


def build(
    recs: Iterable[Any],
    picks: Iterable[tuple[Any, int]],
    resp_by_key: Mapping[tuple[str, str], int],
    p: Any,
    reasons: Iterable[str],
    tokenizer_line: str | None,
) -> dict[str, Any]:
    """measure `mix.sft_balance` — recs = 계획 재료 전부(Rec), picks = 계획(반복 포함), resp_by_key = (입력 키, 입력 id) → 응답 토큰."""
    reasons = tuple(reasons)
    src_in: dict[str, dict[str, Any]] = {}
    picked = {(r.inp, r.rid) for r, _k in picks}
    for r in recs:
        s = src_in.setdefault(
            r.source,
            {
                "in": 0,
                "dropped": dict.fromkeys(reasons, 0),
                "eligible": 0,
                "not_picked": 0,
                "_police": 0,
            },
        )
        s["in"] += 1
        s["_police"] += bool(r.police)
        if r.why is not None:
            s["dropped"][r.why] += 1
            continue
        s["eligible"] += 1
        s["not_picked"] += (r.inp, r.rid) not in picked
    rows = []
    for r, _k in picks:
        key = (r.inp, r.rid)
        if key not in resp_by_key:
            raise KeyError(f"응답 토큰을 세지 않은 산출 기록 {key}")
        rows.append((r.source, r.bucket, bool(r.police), r.ekey, key, int(resp_by_key[key])))
    per_out, by_out = _out_side(rows)
    per: dict[str, dict[str, Any]] = {}
    empty_out = {
        "rows": 0,
        "police_rows": 0,
        "picked_unique": 0,
        "repeat_rows": 0,
        "exposure_keys": 0,
        "exposure_max": None,
        "response_tokens": tok_stats([]),
    }
    for src in sorted(set(src_in) | set(per_out)):
        a = src_in.get(src) or {
            "in": 0,
            "dropped": dict.fromkeys(reasons, 0),
            "eligible": 0,
            "not_picked": 0,
            "_police": 0,
        }
        n_in, n_pol = a["in"], a.pop("_police")
        per[src] = {
            "bucket": bucket_of(src, p),
            # 경찰 여부는 기록 단위 판정(몫 이름 · 출제 법령 가상 몫)이라 원천 안에서 갈릴 수 있음 — 입력 기록 전부 기준
            "police": (True if n_pol == n_in else False if n_pol == 0 else "mixed")
            if n_in
            else None,
            **a,
            **copy_out(per_out.get(src) or empty_out),
        }
    den, by = _with_shares(per, by_out)
    return {
        "tokenizer_line": tokenizer_line,
        "total_records": den["rows"],
        "denominators": den,
        "percentile": PERCENTILE_RULE,
        "by_source": per,
        "by_bucket": by,
    }


def copy_out(d: Mapping[str, Any]) -> dict[str, Any]:
    return {k: (dict(v) if isinstance(v, Mapping) else v) for k, v in d.items()}


class Recount:
    """사후 다시 셈 재료 — 산출 행을 흘려 읽으며 (원천, 다시 판정한 갈래, 다시 판정한 경찰, 노출 열쇠, 입력 기록 열쇠)를 모으고,
    응답 글은 입력 기록마다 한 번만(반복 사본은 같은 글 — 지문 대조가 따로 봄) 256 개씩 토큰화한다. 본문을 목록에 올리지 않음."""

    def __init__(self, tok: Any) -> None:
        self.tok = tok
        self.rows: list[tuple[str, str | None, bool, str, tuple[str, str]]] = []
        self.ntok: dict[tuple[str, str], int] = {}
        self._batch: list[tuple[tuple[str, str], str]] = []
        self._seen: set[tuple[str, str]] = set()

    def note(
        self,
        source: str,
        bucket: str | None,
        police: bool,
        ekey: str,
        key: tuple[str, str],
        text: str,
    ) -> None:
        self.rows.append((source, bucket, bool(police), ekey, key))
        if key in self._seen:
            return
        self._seen.add(key)
        self._batch.append((key, text))
        if len(self._batch) >= BATCH:
            self._flush()

    def _flush(self) -> None:
        if not self._batch:
            return
        encs = self.tok.encode_batch([t for _k, t in self._batch], add_special_tokens=False)
        for (k, _t), e in zip(self._batch, encs, strict=True):
            self.ntok[k] = len(e.ids)
        self._batch.clear()

    def problems(
        self,
        meas: Mapping[str, Any],
        *,
        total: int | None,
        reasons: Iterable[str],
        ledger: Any,
        evidence: Any,
        tokenizer_line: Any,
    ) -> list[str]:
        """대사 등식 ⓐ~ⓔ(mix.md §41.5) + 장부·응답 토큰 대조. 어긋남마다 한 줄."""
        self._flush()
        reasons = tuple(reasons)
        bal = meas.get(MEASURE)
        if not isinstance(bal, Mapping) or not isinstance(bal.get("by_source"), Mapping):
            return [f"{MEASURE} 꼴이 아님: {type(bal).__name__}"]
        probs: list[str] = []
        per_m: Mapping[str, Any] = bal["by_source"]
        per_r, by_r = _out_side((s, b, pol, e, k, self.ntok[k]) for s, b, pol, e, k in self.rows)
        den_r, by_r2 = _with_shares({k: copy_out(v) for k, v in per_r.items()}, by_r)
        n_rows = len(self.rows)
        # ⓐ Σrows = 총 건수(= 산출 행)
        try:
            s_rows = sum(int(v["rows"]) for v in per_m.values())
        except (KeyError, TypeError, ValueError) as e:
            return [f"{MEASURE}.by_source 꼴이 아님: {e}"]
        if (
            s_rows != n_rows
            or (total is not None and s_rows != total)
            or bal.get("total_records") != n_rows
        ):
            probs.append(
                f"ⓐ Σrows {s_rows} · total_records {bal.get('total_records')} ≠ 산출 행 {n_rows} · 총 건수 {total}"
            )
        if bal.get("tokenizer_line") != tokenizer_line:
            probs.append(
                f"tokenizer_line {bal.get('tokenizer_line')!r} ≠ manifest {tokenizer_line!r}"
            )
        if bal.get("percentile") != PERCENTILE_RULE:
            probs.append(f"percentile {bal.get('percentile')!r} ≠ {PERCENTILE_RULE}")
        for src, v in sorted(per_m.items()):
            try:
                drop = v["dropped"]
                if set(drop) != set(reasons):
                    probs.append(f"{src}: dropped 사유 {sorted(drop)} ≠ 닫힌 목록 {list(reasons)}")
                # ⓑ in = eligible + Σdropped
                if v["in"] != v["eligible"] + sum(drop.values()):
                    probs.append(
                        f"ⓑ {src}: in {v['in']} ≠ eligible {v['eligible']} + Σdropped {sum(drop.values())}"
                    )
                # ⓒ eligible = picked_unique + not_picked
                if v["eligible"] != v["picked_unique"] + v["not_picked"]:
                    probs.append(
                        f"ⓒ {src}: eligible {v['eligible']} ≠ picked_unique {v['picked_unique']} + not_picked {v['not_picked']}"
                    )
                # ⓓ rows = picked_unique + repeat_rows
                if v["rows"] != v["picked_unique"] + v["repeat_rows"]:
                    probs.append(
                        f"ⓓ {src}: rows {v['rows']} ≠ picked_unique {v['picked_unique']} + repeat_rows {v['repeat_rows']}"
                    )
            except (KeyError, TypeError) as e:
                probs.append(f"{src}: 칸이 모자람 {e}")
                continue
        # ⓔ 산출을 다시 읽어 센 값 = measure(원천별 · 갈래 × 경찰 · 분모)
        fields = (
            "rows",
            "police_rows",
            "picked_unique",
            "repeat_rows",
            "exposure_keys",
            "exposure_max",
            "response_tokens",
            "share_rows",
            "share_unique",
            "share_response_tokens",
        )
        for src in sorted(set(per_m) | set(per_r)):
            got, want = per_m.get(src) or {}, per_r.get(src)
            if want is None:
                if got.get("rows") != 0:
                    probs.append(
                        f"ⓔ {src}: measure rows {got.get('rows')} 인데 산출에 그 원천 행이 없음"
                    )
                continue
            want = {
                **want,
                **{
                    k: _share_of(want, k, den_r)
                    for k in ("share_rows", "share_unique", "share_response_tokens")
                },
            }
            for f in fields:
                if got.get(f) != want[f]:
                    probs.append(
                        f"ⓔ {src}.{f}: measure {got.get(f)!r} ≠ 산출을 다시 센 값 {want[f]!r}"
                    )
        if bal.get("denominators") != den_r:
            probs.append(f"ⓔ denominators {bal.get('denominators')} ≠ 다시 센 {den_r}")
        if bal.get("by_bucket") != by_r2:
            probs.append("ⓔ by_bucket ≠ 산출을 다시 센 값(갈래 · 경찰을 산출만으로 다시 판정)")
        # 장부 대조 — 원천별 합 = mix.sft_ledger 전체(입력·거름 사유·고유 선택)
        if isinstance(ledger, Mapping):
            try:
                if sum(v["in"] for v in per_m.values()) != ledger["in"]:
                    probs.append(f"Σin ≠ mix.sft_ledger.in {ledger['in']}")
                if sum(v["picked_unique"] for v in per_m.values()) != ledger["selected"]:
                    probs.append(f"Σpicked_unique ≠ mix.sft_ledger.selected {ledger['selected']}")
                if sum(v["not_picked"] for v in per_m.values()) != ledger["not_selected"]:
                    probs.append(
                        f"Σnot_picked ≠ mix.sft_ledger.not_selected {ledger['not_selected']}"
                    )
                for r in reasons:
                    if sum(v["dropped"].get(r, 0) for v in per_m.values()) != ledger["dropped"].get(
                        r
                    ):
                        probs.append(f"Σdropped.{r} ≠ mix.sft_ledger.dropped.{r}")
            except (KeyError, TypeError, AttributeError) as e:
                probs.append(f"mix.sft_ledger 와 대조하지 못함: {e}")
        if (
            isinstance(evidence, Mapping)
            and evidence.get("response_tokens") != den_r["response_tokens"]
        ):
            probs.append(
                f"Σresponse_tokens.sum {den_r['response_tokens']} ≠ mix.evidence_tokens.response_tokens {evidence.get('response_tokens')}"
            )
        return probs


def _share_of(v: Mapping[str, Any], k: str, den: Mapping[str, int]) -> float | None:
    if k == "share_rows":
        return _share(v["rows"], den["rows"])
    if k == "share_unique":
        return _share(v["picked_unique"], den["picked_unique"])
    return _share(v["response_tokens"]["sum"], den["response_tokens"])
