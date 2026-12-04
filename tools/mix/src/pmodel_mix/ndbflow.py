# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(A·M)
"""`ndb-1`(mix.md §54) 을 명령에 잇는 공통 손잡이 — 파라미터 짝 검사 · 지문 목록 적재(제어 입력) · 본문에서 끈 값 빼기 · 사후 다시 셈.

받는 명령(§54.2): sft · sft-instruct-start · blend-relevance · rl = 입력 `leak_list` + 파라미터 `near_block`(기본 거짓 — 거짓이면 두 칸이
본문에서 빠져 판 14 이하 산출과 같은 바이트·열쇠) · `near-allow` = `leak_list` 필수 · `sft-overlay` = `allow_ids`(near-allow 산출).
지문 목록은 제어 입력 — manifest parents·권리 밖, 실행 열쇠 안(본문 params 의 참조 content_id 로 — 판이 바뀌면 다시 돎).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from . import artifacts as A
from . import checks, ndb
from ._vendor import manifest as M
from .typechecks import type_is_a

PARAMS = ("leak_list", "near_block")
#: 판 15 §54 — near_block 을 켠 run 이 산출 본문·manifest·도구 키에 적는 계약 판
NDB_CONTRACT_VERSION = 15
PARAM_CHECK = "params.near_block_inputs"
NO_LIST = "지문 목록이 없거나 몫이 빠졌거나 수가 모자라거나 글 칸이 있음 — eval leakprint 의 승인 판을 받아 같은 명령"


def on(p: Any) -> bool:
    return bool(getattr(p, "near_block", False))


def pop_off(params: dict[str, Any]) -> None:
    """끈 run(near_block 거짓 · leak_list 없음)은 두 칸을 본문에 적지 않음 — 판 14 이하 본문과 바이트 같음(실행 열쇠 그대로)."""
    if not params.get("near_block"):
        params.pop("near_block", None)
    if params.get("leak_list") is None:
        params.pop("leak_list", None)


def contract_of(p: Any, off: int) -> int:
    return NDB_CONTRACT_VERSION if on(p) else off


def param_findings(p: Any, command: str) -> list[checks.Finding]:
    """near_block ↔ leak_list 짝 — 켰는데 목록이 없거나, 목록을 주고 끈 run(조용히 아무것도 거르지 않음)을 시작 전에 막음."""
    lst = getattr(p, "leak_list", None)
    if on(p) and lst is None:
        return [
            checks.Finding(
                "inputs.leak_list_parts",
                "input_invalid",
                f"{command}: near_block 이 참인데 지문 목록 leak_list 가 없습니다 — {NO_LIST}(mix.md §54.2)",
            )
        ]
    if not on(p) and lst is not None:
        return [
            checks.Finding(
                PARAM_CHECK,
                "param_invalid",
                f"{command}: 지문 목록 leak_list 를 주었는데 near_block 이 거짓입니다 — 근접 지문 차단을 켜려면 near_block: true, "
                "끄려면 leak_list 를 뺍니다(목록만 받고 거르지 않는 실행을 막음 · mix.md §54.2)",
            )
        ]
    return []


def load(
    out: Path, ref: Any, f: list[checks.Finding], *, role: str = "leak_list"
) -> ndb.LeakList | None:
    """지문 목록 참조({ref, content_id, path}) → LeakList. 시작 전 검사 inputs.leak_list_parts · inputs.leak_list_no_text(input_invalid)."""
    if ref is None:
        return None
    path = ref.path if hasattr(ref, "path") else ref.get("path")
    cid = ref.content_id if hasattr(ref, "content_id") else ref.get("content_id")
    try:
        d = A.art_dir(out, str(path))
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(checks.Finding("inputs.manifest", "input_missing", f"{role}: {e}"))
        return None
    if m is None:
        f.append(
            checks.Finding(
                "inputs.leak_list_parts",
                "input_invalid",
                f"{role}: 산출물이 없습니다({path} — manifest 없음) — {NO_LIST}",
            )
        )
        return None
    if m.get("content_id") != cid:
        f.append(
            checks.Finding(
                "inputs.manifest", "input_missing", f"{role}: content_id 가 파라미터와 다르다"
            )
        )
        return None
    if not type_is_a(m.get("type"), ndb.LEAK_TYPE):
        f.append(
            checks.Finding(
                "inputs.leak_list_parts",
                "input_invalid",
                f"{role}: 타입 {m.get('type')!r} ≠ {ndb.LEAK_TYPE!r} — {NO_LIST}",
            )
        )
        return None
    for msg in A.revoked_problems(out, [str(cid)]):
        f.append(checks.Finding("upstream.revoked", "upstream_revoked", f"{role}: {msg}"))
    lst, probs = ndb.load_list(d, str(cid))
    f += [checks.Finding(item, "input_invalid", msg) for item, msg in probs]
    return lst


def tally(lst: ndb.LeakList | None, mode: str = "turns") -> ndb.Tally | None:
    return None if lst is None else ndb.Tally(ndb.Judge.of(lst), mode)


def raw_list(out: Path, raw: Mapping[str, Any]) -> tuple[ndb.LeakList | None, list[str]]:
    """사후 검사용 — 본문 params 의 leak_list 를 다시 읽음. (목록, 문제 글)."""
    ref = raw.get("leak_list")
    if not isinstance(ref, Mapping):
        return None, ["본문 params 에 leak_list 가 없음(near_block 참)"]
    f: list[checks.Finding] = []
    lst = load(Path(out), ref, f)
    return lst, [x.message for x in f if x.item != "upstream.revoked"]


def residual_problems(
    out: Path,
    raw: Mapping[str, Any],
    meas: Mapping[str, Any],
    recs: Iterable[Mapping[str, Any]],
    *,
    mode: str = "turns",
    dropped_ledger: int | None = None,
) -> list[str]:
    """mix.near_block_residual(§54.4) — 산출 기록을 다시 읽어 같은 함수로 적중 0 · 대조 불가 0 · measure 닫힘. 끈 run 은 measure 가 없어야 함."""
    if not raw.get("near_block"):
        return (
            [f"near_block 을 끈 run 에 measure {ndb.MEASURE} 가 있음"]
            if ndb.MEASURE in meas
            else []
        )
    lst, probs = raw_list(out, raw)
    if lst is None:
        return probs or ["지문 목록을 다시 읽지 못함"]
    judge = ndb.Judge.of(lst)
    n, hit, bad = ndb.residual(judge, recs, mode)
    out_p = list(probs)
    if hit or bad:
        out_p.append(
            f"산출 기록 {n} 가운데 근접 지문 적중 {hit} · 대조 불가 {bad} — 둘 다 0 이어야 함"
        )
    out_p += ndb.measure_problems(meas.get(ndb.MEASURE), lst, dropped_ledger)
    return out_p


def near_dropped(meas: Mapping[str, Any]) -> int:
    """장부 사유 blocklist 안 근접 차단 몫(measure dropped — 끈 run 은 0)."""
    m = meas.get(ndb.MEASURE)
    return int(m.get("dropped", 0)) if isinstance(m, Mapping) else 0
