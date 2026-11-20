"""손실 장부(§12.5)·provenance 유도(§12.2)·표본 외삽(시간만, §17.2)·실측 최대 메모리 — register 와 postcheck 가 함께 쓰는 순수 함수."""
from __future__ import annotations

import resource
from collections.abc import Iterable, Mapping
from typing import Any

RECORD_REASONS = ("parse_error", "response_stub", "noncurrent_version", "out_of_scope", "register_only", "register_only_language", "duplicate_record", "declared")   # 끝 둘 = 판 14(§19.2 재배열 판 같은 글 문단) — declared = 판 15(선언한 기록 제외 §21.1) — 옛 판 장부에는 키가 없음(없으면 0)
FILE_FIELDS = ("files_located", "files_sampled_out", "files_registered", "files_excluded", "files_read")


def peak_rss_mb() -> float:
    """이 프로세스와 끝난 자식(워커) 중 최대 RSS(MB, getrusage — 리눅스 ru_maxrss 는 KiB)."""
    me = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    kids = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(me, kids) / 1024, 1)


def parse_fraction(receipts: Any) -> float | None:
    """판 15(§21.4) — 청크 처리 시간 가운데 파일 통째 파싱이 차지한 몫 = Σparse_s / Σchunk_s(영수증이 parse_s 를 적은 것이 하나라도 있을 때만, 없으면 None).
    파싱 시간은 워커마다 CPU 초라 단계 벽시계에 그대로 못 더하므로 몫으로만 쓴다."""
    rs = [r for r in receipts if isinstance(r, Mapping)]
    parse = sum(float(r.get("parse_s") or 0.0) for r in rs)
    total = sum(float(r.get("chunk_s") or 0.0) for r in rs)
    if parse <= 0.0 or total <= 0.0:
        return None
    return min(parse / total, 1.0)


def extrapolate(sample: Mapping[str, Any] | None, wall: float, *, stage: str, fixed_seconds: float = 0.0,
                parse_fraction: float | None = None) -> dict[str, Any] | None:
    """ingest.extrapolated_full(계약 판 12, §17.2 — 메모리 예상 제거 D2-0256) = {basis, multiplier, fixed_seconds, wall_seconds} — 시간만.

    판 15(D2-0276, §21.4): fixed_seconds = 단계 시작~첫 레코드 처리 시작(언어 색인 짓기 포함 — 표본 크기와 무관한 몫). 변동 몫(단계 시간 − 고정 몫)은
    raw 와 행 단위 표본이 아닌 text·qa 는 × 1/byte_ratio(basis bytes_linear). 행 단위 표본(rows_per_file)의 text·qa 는 **읽기**와 **짓기**로 가름(모든 형식):
    읽기 몫(parse_fraction — 청크 시작~첫 레코드 처리 시작의 비, 없으면 0) × (1/byte_ratio) × (고른 파일 전체 바이트 / 읽은 행 그룹·줄 바이트, 못 재는 형식은 1),
    짓기 몫 × (1/byte_ratio) × (고른 파일의 레코드 수 / 읽은 행 수). basis = bytes_parse_rows_build, multiplier = 짓기 몫 배율, 키 parse_seconds·build_seconds 를 더함."""
    if not sample:
        return None
    ratio = float(sample.get("byte_ratio") or 0) or 1.0
    mult = 1 / ratio
    if stage not in ("raw", "qa", "text"):
        raise ValueError(f"모르는 단계 {stage!r}")
    fixed = min(max(float(fixed_seconds), 0.0), float(wall))
    var = float(wall) - fixed
    if stage == "raw" or not sample.get("rows_per_file"):
        return {"basis": "bytes_linear", "multiplier": mult, "fixed_seconds": round(fixed, 1), "wall_seconds": round(fixed + var * mult, 1)}
    tot = int(sample.get("records_in_sampled_files") or 0)
    read = int(sample.get("records_read") or 0)
    rb, rr = sample.get("row_bytes_in_sampled_files"), sample.get("row_bytes_read")
    read_mult = mult * (float(rb) / max(float(rr), 1.0) if (rb is not None and rr is not None) else 1.0)
    build_mult = mult * (tot / max(read, 1))
    pf = min(max(float(parse_fraction or 0.0), 0.0), 1.0)
    parse_s, build_s = var * pf, var * (1.0 - pf)
    return {"basis": "bytes_parse_rows_build", "multiplier": build_mult, "fixed_seconds": round(fixed, 1),
            "parse_seconds": round(parse_s, 1), "build_seconds": round(build_s, 1),
            "wall_seconds": round(fixed + parse_s * read_mult + build_s * build_mult, 1)}


def declared_measure(exclusions: Any, hit_ids: Any, filters: Any = (), filtered: Any = None) -> dict[str, Any] | None:
    """measure ingest.records_declared_excluded(판 15 §21.2) = {total, by_reason{answer_conflict, duplicate_item}, by_decision{<D2-NNNN>: n}, ids[]}.
    exclusions = 파라미터 record_exclusions, hit_ids = 이 단계가 실제로 뺀 src_item_id(raw 는 빈 목록 — 0 값 dict). 정렬은 코드포인트 순.
    판 19(§25): filters = 파라미터 record_filters, filtered = hit_ids 가운데 원천 칸 거름으로 뺀 것 → 규칙 번호 — 거름이 있으면 by_reason 에
    out_of_scope_origin 칸이 더해짐(거름이 없는 run 은 판 15 모양 그대로). 둘 다 비면 null."""
    if not exclusions and not filters:
        return None
    by = {(x.id if hasattr(x, "id") else x["id"]): x for x in exclusions}
    flt = dict(filtered or {})
    ids = sorted(set(hit_ids))
    br = dict.fromkeys(("answer_conflict", "duplicate_item", *(("out_of_scope_origin",) if filters else ())), 0)
    bd: dict[str, int] = {}
    for i in ids:
        x = by[i] if i in by else filters[flt[i]]
        reason = x.reason if hasattr(x, "reason") else x["reason"]
        dec = x.decision if hasattr(x, "decision") else x["decision"]
        br[reason] += 1
        bd[dec] = bd.get(dec, 0) + 1
    return {"total": len(ids), "by_reason": br, "by_decision": dict(sorted(bd.items())), "ids": ids}


def file_fields(*, located: int, registered: int, junk: int) -> dict[str, Any]:
    return {"files_located": located, "files_sampled_out": located - registered, "files_registered": registered,
            "files_excluded": {"junk_file": junk} if junk else {}, "files_read": registered - junk}


def record_excluded(meas: Mapping[str, Any], stubs: int, duplicates: int = 0, declared: int = 0) -> dict[str, int]:
    """레코드 칸 — 같은 산출물의 기존 measure(null = 0 이 아니라 「재지 않음」이지만 그 사유의 레코드가 없다는 뜻이라 0)."""
    return {"parse_error": int(meas.get("ingest.records_parse_error") or 0), "response_stub": stubs,
            "noncurrent_version": int(meas.get("ingest.records_history_excluded") or 0),
            "out_of_scope": int(meas.get("ingest.records_out_of_scope_excluded") or 0),
            "register_only": int(meas.get("ingest.records_register_only_excluded") or 0),
            "register_only_language": int(meas.get("ingest.records_language_register_only") or 0),
            "duplicate_record": int(duplicates), "declared": int(declared)}


def build(files: Mapping[str, Any], meas: Mapping[str, Any], stubs: int, *, emitted: int | None,
          units: dict[str, int], duplicates: int = 0, declared: int = 0) -> dict[str, Any]:
    """장부 한 벌. emitted = None 이면(raw) 제외되지 않은 레코드 전부를 「넘긴 것」으로 셈(without_output = 0)."""
    read = int(meas.get("ingest.records_read") or 0)
    ex = record_excluded(meas, stubs, duplicates, declared)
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
                     emitted: int | None, units: Mapping[str, int], sampled: bool, duplicates: int = 0,
                     declared: int = 0) -> list[str]:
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
    want_ex = record_excluded(meas, stubs, duplicates, declared)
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
