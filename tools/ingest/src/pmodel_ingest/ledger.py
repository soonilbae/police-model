"""손실 장부(§12.5)·provenance 유도(§12.2)·표본 외삽·최대 메모리(§12.4) — register 와 postcheck 가 함께 쓰는 순수 함수."""
from __future__ import annotations

import resource
from collections.abc import Iterable, Mapping
from typing import Any

RECORD_REASONS = ("parse_error", "response_stub", "noncurrent_version", "out_of_scope", "register_only")
FILE_FIELDS = ("files_located", "files_sampled_out", "files_registered", "files_excluded", "files_read")


def peak_rss_mb() -> float:
    """이 프로세스와 끝난 자식(워커) 중 최대 RSS(MB, getrusage — 리눅스 ru_maxrss 는 KiB)."""
    me = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    kids = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(me, kids) / 1024, 1)


def extrapolate(sample: Mapping[str, Any] | None, wall: float, rss: float, *, scale_rss: bool | float) -> dict[str, Any] | None:
    """ingest.extrapolated_full — 바이트 비율로 선형(basis = bytes_linear). 메모리: True = 1 / byte_ratio 배(qa 병합 — 기록 전부를
    메모리에), 수 = 그 배수(상한 1 / byte_ratio — text 의 샤드 묶음처럼 상한까지만 자라는 자료 구조), False = 표본 값 그대로(raw)."""
    if not sample:
        return None
    r = float(sample.get("byte_ratio") or 0) or 1.0
    if scale_rss is True:
        f = 1 / r
    elif scale_rss is False:
        f = 1.0
    else:
        f = min(1 / r, max(1.0, float(scale_rss)))
    return {"basis": "bytes_linear", "wall_seconds": round(wall / r, 1), "peak_rss_mb": round(rss * f, 1)}


def shard_buffer_factor(units: int, per_shard: int) -> float:
    """text 단계 메모리 배수 — 문서를 샤드 하나(per_shard 개)까지 모았다가 쓰므로 전량의 묶음 / 표본의 첫 묶음."""
    return per_shard / max(1, min(units, per_shard))


def file_fields(*, located: int, registered: int, junk: int) -> dict[str, Any]:
    return {"files_located": located, "files_sampled_out": located - registered, "files_registered": registered,
            "files_excluded": {"junk_file": junk} if junk else {}, "files_read": registered - junk}


def record_excluded(meas: Mapping[str, Any], stubs: int) -> dict[str, int]:
    """레코드 칸 — 같은 산출물의 기존 measure(null = 0 이 아니라 「재지 않음」이지만 그 사유의 레코드가 없다는 뜻이라 0)."""
    return {"parse_error": int(meas.get("ingest.records_parse_error") or 0), "response_stub": stubs,
            "noncurrent_version": int(meas.get("ingest.records_history_excluded") or 0),
            "out_of_scope": int(meas.get("ingest.records_out_of_scope_excluded") or 0),
            "register_only": int(meas.get("ingest.records_register_only_excluded") or 0)}


def build(files: Mapping[str, Any], meas: Mapping[str, Any], stubs: int, *, emitted: int | None,
          units: dict[str, int]) -> dict[str, Any]:
    """장부 한 벌. emitted = None 이면(raw) 제외되지 않은 레코드 전부를 「넘긴 것」으로 셈(without_output = 0)."""
    read = int(meas.get("ingest.records_read") or 0)
    ex = record_excluded(meas, stubs)
    rest = read - sum(ex.values())
    em = rest if emitted is None else emitted
    return {**{k: files[k] for k in FILE_FIELDS}, "records_read": read, "records_excluded": ex,
            "records_emitted": em, "records_without_output": rest - em, "units_emitted": units}


def balance_problems(led: Any) -> list[str]:
    """① ② 보존식과 모양."""
    if not isinstance(led, Mapping):
        return [f"ingest.ledger 가 객체가 아님: {led!r}"]
    need = (*FILE_FIELDS, "records_read", "records_excluded", "records_emitted", "records_without_output", "units_emitted")
    miss = [k for k in need if k not in led]
    if miss:
        return [f"키 {miss} 없음"]
    p = []
    for k in ("files_located", "files_sampled_out", "files_registered", "files_read", "records_read", "records_emitted",
              "records_without_output"):
        v = led[k]
        if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            p.append(f"{k}={v!r} 가 0 이상 정수가 아님")
    for k, allowed in (("files_excluded", ("junk_file",)), ("records_excluded", RECORD_REASONS)):
        d = led[k]
        if not isinstance(d, Mapping) or any(x not in allowed or not isinstance(v, int) or v < 0 for x, v in d.items()):
            p.append(f"{k} 모양·사유 {d!r}")
    if not (isinstance(led["units_emitted"], Mapping) and set(led["units_emitted"]) <= {"documents", "qa_records"}):
        p.append(f"units_emitted 모양 {led['units_emitted']!r}")
    if p:
        return p
    if led["files_located"] != led["files_sampled_out"] + led["files_registered"]:
        p.append(f"① files_located {led['files_located']} ≠ sampled_out {led['files_sampled_out']} + registered "
                 f"{led['files_registered']}")
    if led["files_registered"] != sum(led["files_excluded"].values()) + led["files_read"]:
        p.append(f"① files_registered {led['files_registered']} ≠ Σfiles_excluded + files_read {led['files_read']}")
    rhs = sum(led["records_excluded"].values()) + led["records_emitted"] + led["records_without_output"]
    if led["records_read"] != rhs:
        p.append(f"② records_read {led['records_read']} ≠ Σrecords_excluded + emitted + without_output = {rhs}")
    return p


def closure_problems(led: Any, *, files: Mapping[str, Any], meas: Mapping[str, Any], stubs: int,
                     emitted: int | None, units: Mapping[str, int], sampled: bool) -> list[str]:
    """ingest.ledger_closure — ①② + ③ 각 칸 = 다시 센 값·기존 measure + ④ units_emitted = 실제로 쓴 수.
    files = 다시 센 파일 칸(raw 는 원천·raw 행에서, text·qa 는 parent raw 의 장부와 같아야 함)."""
    p = balance_problems(led)
    if p:
        return [f"ingest.ledger_closure: {x}" for x in p]
    for k in FILE_FIELDS:
        if led[k] != files[k]:
            p.append(f"③ {k} {led[k]!r} ≠ 다시 센 값 {files[k]!r}")
    if not sampled and (led["files_sampled_out"] != 0 or led["files_located"] != led["files_registered"]):
        p.append("③ 전체 실행(sample = null)인데 files_sampled_out ≠ 0")
    if led["records_read"] != int(meas.get("ingest.records_read") or 0):
        p.append(f"③ records_read {led['records_read']} ≠ ingest.records_read {meas.get('ingest.records_read')}")
    want_ex = record_excluded(meas, stubs)
    got_ex = {k: int(led["records_excluded"].get(k, 0)) for k in RECORD_REASONS}
    if got_ex != want_ex:
        p.append(f"③ records_excluded {got_ex} ≠ 기존 measure·raw 행 {want_ex}")
    if emitted is not None and led["records_emitted"] != emitted:
        p.append(f"③ records_emitted {led['records_emitted']} ≠ 다시 센 값 {emitted}")
    if dict(led["units_emitted"]) != dict(units):
        p.append(f"④ units_emitted {led['units_emitted']} ≠ 실제로 쓴 수 {dict(units)}")
    return [f"ingest.ledger_closure: {x}" for x in p]


# ── provenance(§12.2) ──────────────────────────────────────────────────
def derive_provenance(units: Iterable[Mapping[str, Any]], *, default: str | None, qa: bool) -> str:
    """제외되지 않은(exclude_reason null) 기록·문서의 생성 출처(키 없으면 human)가 모두 같으면 그 값, 다르면 mixed.
    0 개면 원천 항목 origin_method(없으면 human). 문서의 제외 = metadata.triage.exclude_reason."""
    seen: set[str] = set()
    for u in units:
        m = u.get("metadata") or {}
        tri = (u.get("triage") if qa else m.get("triage")) or {}
        if tri.get("exclude_reason") is not None:
            continue
        seen.add(m.get("origin_method") or "human")
        if len(seen) > 1:
            return "mixed"
    if not seen:
        return default or "human"
    return next(iter(seen))
