# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·OT·PL·RV)
"""`sheet` 명령 — 감사 시트(docs/tools/casegen.md §3·§4.3). 틀 `offense_table`(죄명 표 행마다 현행 근거 조 글 — 두 에이전트 판정용, CG1) ·
`first_look`(첫 보기 — 채택·탈락 전부와 탈락 이유, CG2 — 몸은 firstlook.py). new·calibration 틀은 시작 전 param_value_not_implemented(파일럿 감사 회차).

시트 = sheet.json(stage·seed·frame·model·counts) · rows(판정자에게 보이는 칸: row_id·kind·offense·claim·evidence) ·
key(row_id·offense·law_doc·article·phrase·prosecution·table·table_sha256·statute) · form/judgments.jsonl(빈 판정 줄 — trainset 판정 파일 꼴, 열쇠 일곱).
row_id = 죄명 표 행 id(행 내용 sha256 — 판정 파일이 지금 표의 행을 가리키는지 generate 시작 전 검사가 대조).
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import _frame as F
from . import firstlook as FL
from . import offense_table as OT
from . import plan as PL
from . import review as RV
from .params import FRAMES_IMPLEMENTED, CasegenParams

ROLE = "sheet"
NAME = {
    "offense_table": "casegen-offense-sheet",
    "first_look": "casegen-first-look-sheet",
    "new": "casegen-new-sheet",
    "calibration": "casegen-calibration-sheet",
}
HEADER_KEYS = ("stage", "seed", "frame", "model", "counts")
COUNT_KEYS = ("accepted", "rejected_c1", "rejected_c2", "corrupted")
ROW_KEYS = ("row_id", "kind", "offense", "claim", "evidence")
KEY_KEYS = (
    "row_id",
    "offense",
    "law_doc",
    "article",
    "phrase",
    "prosecution",
    "table",
    "table_sha256",
    "statute",
)
FORM_FILE = "judgments.jsonl"
CACHE_IGNORE = ("log_level",)
_VICTIM = {"individual": "개인", "org": "법인·단체", "state": "국가·공무", "none": "피해자 없음"}


def _validate(raw: dict[str, Any]) -> tuple[CasegenParams | None, list[F.Finding]]:
    from . import checks as C  # noqa: PLC0415

    return C.validate(raw, "sheet")


def precheck(raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = _validate(raw)
    if p is None:
        return f
    if p.frame not in FRAMES_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"sheet 틀 {p.frame!r} 는 아직 구현되지 않았습니다(파일럿 감사 회차) — 지금은 {', '.join(FRAMES_IMPLEMENTED)} 만",
            )
        )
        return f
    if p.frame == FL.FRAME:
        return f + _precheck_first_look(p, out)
    try:
        st = F.load_input(
            out,
            "statute",
            p.statute.model_dump(),
            expect_type="clean_text_jsonl",
            consumer_is_sample=p.limit is not None,
        )  # type: ignore[union-attr]
    except F.Fail as e:
        return f + e.findings
    for why in F.revoked_problems(out, [st.content_id]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    from . import checks as C  # noqa: PLC0415

    f += C.phrase_findings(st)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def _precheck_first_look(p: CasegenParams, out: Path) -> list[F.Finding]:
    """first_look 시작 전 — 입력 넷·한 run 맞물림·철회·generate 설정 파일(가상 표·차단 목록·판정 파일 — 자리를 다시 짓는 재료)·출력."""
    from . import checks as C  # noqa: PLC0415

    try:
        fl = FL.load(out, p)
    except F.Fail as e:
        return e.findings
    f: list[F.Finding] = []
    for why in F.revoked_problems(
        out, [fl.rec.content_id, fl.ledger.content_id, fl.prec.content_id, fl.statute.content_id]
    ):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    f += C.table_findings(fl.gp, RV.files_root())
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def build(statute_in: F.Input) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """죄명 표 행마다 시트 행·열쇠 — 근거 = 그 조의 현행 글(+ 소추조건 조 글)."""
    from .statute import StatuteIndex  # noqa: PLC0415

    ix = StatuteIndex.of(F.iter_shards(statute_in.dir / "documents"), want=PL.wanted_laws())
    rows, keys = [], []
    for r in OT.ROWS:
        rid = OT.row_id(dict(r))
        a = ix.article(OT.row_key(dict(r)))
        pros = r.get("prosecution")
        pa = ix.article(f"{r['law_doc']}|{pros['article']}") if pros else None  # type: ignore[index]
        claim = (
            f"판결 죄명 {', '.join(map(str, r['case_names']))}(사건명 낱말) → {r['law_doc']} {r['article']} · 피해자 종류 {', '.join(_VICTIM[v] for v in r['victims'])}"  # type: ignore[union-attr]
            f" · 재산범죄 {'예' if r['property'] else '아니오'} · 법정형 장기 {('무기·사형' if r['max_years'] == 99 else str(r['max_years']) + '년') if r['max_years'] is not None else '하나로 정하지 않음'}"
            f" · 법정형 구절 「{r['phrase']}」 · 결론 민감 칸 {', '.join(map(str, r['sensitive_slots'])) or '없음'}"  # type: ignore[call-overload]
            + (
                f" · 소추조건 {'반의사불벌' if pros['kind'] == 'no_will' else '친고'}({r['law_doc']} {pros['article']} 「{pros['phrase']}」)"
                if pros
                else " · 소추조건 없음"
            )  # type: ignore[index]
        )
        ev = f"({r['law_doc']} {r['article']}) " + (
            a.body if a is not None else "(현행 조문을 찾지 못함)"
        )
        if pros:
            ev += f"\n({r['law_doc']} {pros['article']}) " + (
                pa.body if pa is not None else "(현행 조문을 찾지 못함)"
            )  # type: ignore[index]
        rows.append(
            {
                "row_id": rid,
                "kind": "offense_row",
                "offense": str(r["offense"]),
                "claim": claim,
                "evidence": ev,
            }
        )
        keys.append(
            {
                "row_id": rid,
                "offense": str(r["offense"]),
                "law_doc": str(r["law_doc"]),
                "article": str(r["article"]),
                "phrase": str(r["phrase"]),
                "prosecution": dict(pros) if pros else None,
                "table": OT.OFFENSE_TABLE_VERSION,
                "table_sha256": OT.table_digest(),  # type: ignore[arg-type]
                "statute": statute_in.content_id,
            }
        )
    return rows, keys


def header(
    p: CasegenParams, n: int, counts: dict[str, int] | None = None, model: str | None = None
) -> dict[str, Any]:
    return {
        "stage": "casegen.sheet",
        "seed": p.seed,
        "frame": p.frame,
        "model": model,
        "counts": counts or {"accepted": n, "rejected_c1": 0, "rejected_c2": 0, "corrupted": 0},
    }


def write(
    d: Path,
    p: CasegenParams,
    rows: list[dict[str, Any]],
    keys: list[dict[str, Any]],
    head: dict[str, Any] | None = None,
) -> None:
    F.write_json(d / "sheet.json", head or header(p, len(rows)))
    F.write_sharded(d / "rows", rows)
    F.write_sharded(d / "key", keys)
    (d / "form").mkdir(parents=True, exist_ok=True)
    (d / "form" / FORM_FILE).write_text(RV.template([r["row_id"] for r in rows]), encoding="utf-8")


def sheet_fields(d: Path) -> list[str]:
    """sheet.fields(타입 audit_sheet 의 checks) — sheet.json 키·counts 합 = 행 수 · rows 와 key 가 같은 row_id(같은 순서) · 양식의 row_id 가 rows 와 같고 판정 칸이 빔 · 선언 밖 파일 없음."""
    d = Path(d)
    out: list[str] = []
    allowed = {
        "sheet.json",
        "rows",
        "key",
        "form",
        "manifest.json",
        "measures.json",
        "resolved_config.yaml",
        "logs",
    }
    stray = sorted(
        x.name for x in d.iterdir() if x.name not in allowed and not x.name.startswith(".")
    )
    if stray:
        out.append(f"선언 밖 파일 {stray[:3]}")
    try:
        head = F.read_json(d / "sheet.json")
        rows = list(F.iter_shards(d / "rows"))
        keys = list(F.iter_shards(d / "key"))
        form = (d / "form" / FORM_FILE).read_text(encoding="utf-8")
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [*out, f"시트 파일을 읽지 못함 — {e}"]
    if not isinstance(head, Mapping) or sorted(head) != sorted(HEADER_KEYS):
        return [*out, f"sheet.json 키가 {list(HEADER_KEYS)} 와 다름"]
    counts = head.get("counts") or {}
    if sorted(counts) != sorted(COUNT_KEYS) or sum(int(counts[k]) for k in COUNT_KEYS) != len(rows):
        out.append("counts 합이 행 수와 다름")
    rk, kk = (FL.ROW_KEYS, FL.KEY_KEYS) if head.get("frame") == FL.FRAME else (ROW_KEYS, KEY_KEYS)
    if any(sorted(r) != sorted(rk) for r in rows) or any(sorted(k) != sorted(kk) for k in keys):
        out.append("rows·key 의 키가 닫힌 목록과 다름")
    if [r["row_id"] for r in rows] != [k["row_id"] for k in keys]:
        out.append("rows 와 key 의 row_id 가 다름")
    fr, probs = RV.parse_template(form)
    if probs or fr != [r["row_id"] for r in rows]:
        out.append(
            f"양식 form/{FORM_FILE} 의 row_id 가 rows 와 다르거나 판정 칸이 차 있음 {probs[:2]}"
        )
    return out


def post_sheet(
    d: Path,
    out: Path,
    p: CasegenParams,
    want: tuple[list[dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> list[F.Finding]:
    from . import checks as C  # noqa: PLC0415

    f: list[F.Finding] = []
    probs = sheet_fields(d)
    if not probs and p.frame == FL.FRAME:
        if want is None:
            fl = FL.load(out, p)
            r_, k_, _info = FL.build(fl, RV.files_root())
            want = (r_, k_)
        if list(F.iter_shards(d / "rows")) != want[0] or list(F.iter_shards(d / "key")) != want[1]:
            probs.append("입력에서 다시 지은 첫 보기 행·열쇠가 산출과 다릅니다")
        elif F.read_json(d / "sheet.json").get("counts") != FL.counts(want[0]):
            probs.append("sheet.json counts 가 행 종류 셈과 다릅니다")
    elif not probs:
        if want is None:
            st = F.load_input(
                out,
                "statute",
                p.statute.model_dump(),
                expect_type="clean_text_jsonl",
                consumer_is_sample=True,
            )  # type: ignore[union-attr]
            want = build(st)
        if list(F.iter_shards(d / "rows")) != want[0] or list(F.iter_shards(d / "key")) != want[1]:
            probs.append("입력에서 다시 지은 시트 행·열쇠가 산출과 다릅니다")
    if probs:
        f.append(F.Finding("sheet.fields", "postcheck_failed", "; ".join(probs[:5])))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(F.Finding("casegen.no_absolute_paths", "postcheck_failed", x))
    return f + F.common_postcheck(d, C.MEASURE_NAMES)


def run_sheet(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import checks as C  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415

    p = CasegenParams.model_validate(raw)
    if p.frame == FL.FRAME:
        return run_first_look(p=p, raw=raw, out=out, bundle=bundle, argv=argv, t0=t0)
    params = {
        k: v
        for k, v in p.model_dump(mode="json").items()
        if k in ("statute", "frame", "seed", "log_level")
    }
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    st = F.load_input(
        out,
        "statute",
        p.statute.model_dump(),
        expect_type="clean_text_jsonl",
        consumer_is_sample=p.limit is not None,
    )  # type: ignore[union-attr]
    parents = [{"role": "statute", "content_id": st.content_id}]
    body = F.resolved_body(role=ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or NAME[str(p.frame)])
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    rows, keys = build(st)
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["casegen.sheet_rows"] = {
        "rows": len(rows),
        "frame": p.frame,
        "table": OT.OFFENSE_TABLE_VERSION,
        "table_sha256": OT.table_digest(),
        "missing_article": sum(1 for r in rows if "(현행 조문을 찾지 못함)" in r["evidence"]),
    }
    m.update(
        F.sample_measures(
            prefix="casegen",
            sample=None,
            inputs=[st],
            by="행",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    oc = F.Outcome(
        ROLE,
        "audit_sheet",
        name,
        body,
        parents,
        F.rights_min([st.manifest]),
        lambda d: write(d, p, rows, keys),
        lambda d: post_sheet(d, out, p, (rows, keys)),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="sheet",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


#: first_look 이 정체성에 넣는 파라미터(limit = 표본 표지 — 행을 줄이지 않음. 표본 generate 산출을 읽으려면 붙임)
FIRST_LOOK_USED = ("records", "ledger", "prec", "statute", "frame", "seed", "limit", "log_level")


def run_first_look(
    *,
    p: CasegenParams,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    from . import checks as C  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415

    params = {k: v for k, v in p.model_dump(mode="json").items() if k in FIRST_LOOK_USED}
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    fl = FL.load(out, p)
    parents = [
        {"role": "records", "content_id": fl.rec.content_id},
        {"role": "ledger", "content_id": fl.ledger.content_id},
        {"role": "prec", "content_id": fl.prec.content_id},
        {"role": "statute", "content_id": fl.statute.content_id},
    ]
    body = F.resolved_body(role=ROLE, command="sheet", params=params, cache_ignore=CACHE_IGNORE)
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(ROLE) or NAME[FL.FRAME])
    hit = F.cached(out, key, name)
    if hit is not None:
        return {ROLE: hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    rows, keys, info = FL.build(fl, RV.files_root())
    head = header(p, len(rows), FL.counts(rows), info.get("model"))
    m: dict[str, Any] = dict.fromkeys(C.MEASURE_NAMES)
    m["casegen.sheet_rows"] = {
        "rows": len(rows),
        "frame": FL.FRAME,
        "by_kind": info["by_kind"],
        "cases": info["cases"],
        "gen_failed": info["gen_failed"],
        "skipped": info["skipped"],
    }
    m.update(
        F.sample_measures(
            prefix="casegen",
            sample=(
                {"limit": p.limit, "units_in": info["cases"], "units_taken": info["cases"]}
                if p.limit is not None
                else None
            ),
            inputs=[fl.rec, fl.ledger],
            by="행",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    oc = F.Outcome(
        ROLE,
        "audit_sheet",
        name,
        body,
        parents,
        F.rights_min([fl.rec.manifest, fl.prec.manifest, fl.statute.manifest]),
        lambda d: write(d, p, rows, keys, head),
        lambda d: post_sheet(d, out, p, (rows, keys)),
        key=key,
    )
    final = F.commit(
        out,
        oc,
        measures=m,
        meaning=MEASURES_MEANING,
        argv=argv,
        bundle=bundle,
        command="sheet",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
    )
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


__all__ = [
    "FORM_FILE",
    "NAME",
    "build",
    "post_sheet",
    "precheck",
    "run_first_look",
    "run_sheet",
    "sheet_fields",
]
