# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""파일 하나 변환 → md_docs 레코드 하나(docs/tools/hwp2md.md §3·§4·§5). 작업 프로세스 안에서 돈다(파일마다 새 프로세스).

판정 순서(§5.2): encrypted → conversion_timeout → conversion_error → near_empty → 없음. 레코드는 언제나 냄(표시만).
"""

from __future__ import annotations

import contextlib
import os
import re
import resource
import shutil
import signal
import time
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from . import TOOL, TOOL_VERSION, integrity, mdpath, ooxml, truth
from . import body as B
from . import doclang as D
from . import engine as E
from .body import Para

RHWP_FORMATS = ("hwp", "hwpx", "hml")
PAGE_BASIS = {
    "hwp": "rhwp-layout",
    "hwpx": "rhwp-layout",
    "hml": "rhwp-layout",
    "docx": "none",
    "xlsx": "xlsx-sheet",
}
ENGINE_OF = {
    "hwp": "rhwp",
    "hwpx": "rhwp",
    "hml": "rhwp",
    "docx": "hwp2md-docx",
    "xlsx": "hwp2md-xlsx",
}
OOXML_MEMORY_BYTES = (
    8 << 30
)  # DOCX·XLSX 판독 작업 프로세스의 주소 공간 상한(도구 상수 — 선언 범위 폭탄 방어, port-notes §4.2)
DETAIL_MAX = 200
#: 엔진 출력 판독에서 나는 예외(JSON 깨짐·칸 없음·꼴 다름) — 도구 결함이 아니라 그 문서의 layout_mismatch(감사 H56 ②).
ENGINE_OUTPUT_ERRORS = (ValueError, KeyError, IndexError, TypeError)
FAIL_REASONS = ("encrypted", "conversion_timeout", "conversion_error")


#: 조판 쪽 명령 — 상한 시각까지 안 끝나면 그것만 끝내고 본문은 쪽 없이 냄(D2-0193 ①). 조판 몫 = 본문 뒤 남은 시간(새 문턱 없음)
LAYOUT_CMDS = frozenset(["dump-pages", "export-structure", "export-text"])


class _LayoutTimeout(Exception):
    pass


class _BuildTimeout(Exception):
    """본문 짓기(HTML 표·다시 읽기·글자 수)가 파일 상한을 넘음(H60)."""


def _bbuild(job: dict[str, Any], blocks: list[Any], **kw: Any) -> B.Built:
    """DOCX·XLSX 의 B.build 를 파일 하나의 남은 시간·주소 공간 상한 안에서(H60 — 작업 프로세스 안전 상한에 기대지 않음).
    rhwp 경로는 쓰지 않음: 조판이 상한 시각까지 가면 남은 시간이 0 이라 본문을 살리는 규칙(D2-0193 ①)과 부딪힘."""
    try:
        with _bounded(job):
            return B.build(blocks, **kw)
    except _Alarm as e:
        raise _BuildTimeout() from e


class _Alarm(Exception):
    pass


def engine_version(fmt: str) -> str:
    return E.VERSION if fmt in RHWP_FORMATS else TOOL_VERSION


def record_id(source_id: str) -> str:
    return "md:" + source_id[4:]


def scrub(s: str, paths: list[tuple[str, str]]) -> str:
    """절대경로를 지움 — 입력 경로는 `<corpus>/…`, 그 밖 루트·임시 디렉터리는 자리 이름으로, 남은 /DATA/… 도 지움."""
    for p, name in paths:
        if p:
            s = s.replace(p, name)
    s = re.sub(r"/DATA/\S*", "<abs>", s)
    return s


def _detail(line: str, roots: list[tuple[str, str]]) -> str:
    t = unicodedata.normalize("NFC", scrub(line.splitlines()[0] if line else "", roots))  # type: ignore[arg-type]
    t = "".join(c for c in t if not B._bad(c))
    return t[:DETAIL_MAX]


def _base(row: dict[str, Any]) -> dict[str, Any]:
    fmt = row["format"]
    return {
        "id": record_id(row["id"]),
        "source_id": row["id"],
        "md": "",
        "page_basis": PAGE_BASIS[fmt],
        "pages_total": None,
        "page_map": [],
        "pages_excluded": [],
        "extractor": {
            "tool": TOOL,
            "engine": ENGINE_OF[fmt],
            "engine_version": engine_version(fmt),
        },
        "triage": {"flags": [], "exclude_reason": None},
    }


def _failed(
    rec: dict[str, Any], reason: str, code: str, detail: str, q: dict[str, Any]
) -> dict[str, Any]:
    rec["page_basis"] = "none"  # 실패 문서는 형식과 무관하게 쪽 개념 없음(D2-0193 ③)
    rec["triage"] = {"flags": sorted(set(q.pop("_flags", [])) | {reason}), "exclude_reason": reason}
    rec["failure"] = {"code": code, "detail": detail}
    q["body_chars"] = 0
    rec["quality"] = q
    return rec


def convert_one(job: dict[str, Any]) -> dict[str, Any]:
    """job = {row, src, tmp, exe, timeout, near_empty, roots[[abs, 이름]]} → {record, seconds}."""
    t0 = time.monotonic()
    row = job["row"]
    fmt = row["format"]
    tmp = Path(job["tmp"])
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    rec = _base(row)
    q: dict[str, Any] = {"_flags": []}
    roots = [tuple(x) for x in job["roots"]]
    job["_end"] = t0 + float(
        job["timeout"]
    )  # 파일 하나의 합계 상한(원문 계수·무결성 확인·엔진·판독기 모두 — 감사 H53)
    job["_stray"] = 0
    try:
        src = job["src"]
        try:
            with _bounded(job):
                sc, st = truth.source_counts(src, fmt)
                q["source_chars"], q["source_tables"] = sc, st
                integ, bad_parts = integrity.check(src, fmt)
        except _Alarm:
            out = _failed(
                rec, "conversion_timeout", "timeout", f"원문 확인이 {job['timeout']}초를 넘음", q
            )
        except MemoryError:
            out = _failed(
                rec, "conversion_error", "MemoryError", "원문 확인이 주소 공간 상한을 넘음", q
            )
        else:
            q["integrity_check"] = integ
            q["xml_malformed_parts"] = bad_parts
            if bad_parts:
                q["_flags"].append("partial_result")
            link = tmp / f"input.{fmt}"
            os.symlink(src, link)
            try:
                if fmt in RHWP_FORMATS:
                    out = _rhwp(rec, q, job, tmp, link, roots)
                else:
                    out = _ooxml(rec, q, job, tmp, link, roots)
            except (_BuildTimeout, *ENGINE_OUTPUT_ERRORS) as e:
                # 본문 짓기가 파일 상한을 넘음(H60) = conversion_timeout · 엔진 출력의 꼴이 기대와 다름(H56 ②) = layout_mismatch
                keep = {
                    k: q[k]
                    for k in (
                        "source_chars",
                        "source_tables",
                        "integrity_check",
                        "xml_malformed_parts",
                    )
                    if k in q
                }
                rec = _base(row)  # 도중에 바꾼 칸을 버리고 처음 꼴로
                q = {
                    "_flags": ["partial_result"] if keep.get("xml_malformed_parts") else [],
                    **keep,
                }
                if isinstance(e, _BuildTimeout):
                    out = _failed(
                        rec,
                        "conversion_timeout",
                        "timeout",
                        f"본문 짓기가 파일 상한 {job['timeout']}초를 넘음",
                        q,
                    )
                else:
                    out = _failed(
                        rec,
                        "conversion_error",
                        "layout_mismatch",
                        _detail(f"엔진 출력 판독 실패 — {type(e).__name__}: {e}", roots),
                        q,
                    )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"record": out, "seconds": round(time.monotonic() - t0, 3), "stray": job["_stray"]}


def _left(job: dict[str, Any]) -> float:
    return max(0.0, job["_end"] - time.monotonic())


@contextlib.contextmanager
def _bounded(job: dict[str, Any]) -> Any:
    """파이썬 쪽 일(원문 계수·무결성 확인·DOCX/XLSX 판독)을 남은 시간(SIGALRM)·주소 공간 상한(RLIMIT_AS 소프트) 안에서.
    끝나면 상한을 되돌림(엔진 하위 프로세스는 이 상한을 물려받지 않게 — 엔진은 그 뒤에 띄움)."""
    left = _left(job)
    if left <= 0:
        raise _Alarm()

    def on_alarm(_s: int, _f: Any) -> None:
        raise _Alarm()

    old = signal.signal(signal.SIGALRM, on_alarm)
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    with contextlib.suppress(ValueError, OSError):
        resource.setrlimit(
            resource.RLIMIT_AS,
            (min(OOXML_MEMORY_BYTES, hard) if hard > 0 else OOXML_MEMORY_BYTES, hard),
        )
    signal.setitimer(signal.ITIMER_REAL, left)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)
        with contextlib.suppress(ValueError, OSError):
            resource.setrlimit(resource.RLIMIT_AS, (soft, hard))


def _finish(
    rec: dict[str, Any],
    q: dict[str, Any],
    built: B.Built,
    *,
    near_empty: int,
    pages_total: int | None,
    outline: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    rec["md"] = built.md
    rec["pages_total"] = pages_total
    rec["page_map"] = built.page_map
    if built.page_parts:
        rec["page_parts"] = built.page_parts
    if built.tables:
        rec["tables"] = built.tables
    if built.figures:
        rec["figures"] = built.figures
    if outline:
        rec["outline"] = outline
    pua, rep = B.char_stats(built.md)
    c = built.counts
    q.update(
        {
            "body_chars": built.body_chars,
            "paragraphs": len(built.para_starts),
            "tables": len(built.tables),
            "figures": len(built.figures),
            "page_parts": len(built.page_parts),
            "pua_chars": pua,
            "replacement_chars": rep,
            "source_comment_escaped": c.source_comment_escaped,
            "source_table_tag_escaped": c.source_table_tag_escaped,
            "control_removed": c.control_removed,
            "nfc_changed": c.nfc_changed,
            "empty_paragraphs_dropped": c.empty_paragraphs,
        }
    )
    if q.get("parts_dropped"):
        q["_flags"].append("parts_dropped")
    if q.get("engine_warnings"):
        q["_flags"].append("engine_warning")
    flags = set(q.pop("_flags"))
    ex = None
    if built.body_chars < near_empty:
        ex = "near_empty"
        flags.add(ex)
    rec["triage"] = {"flags": sorted(flags), "exclude_reason": ex}
    rec["quality"] = q
    return rec


# ── rhwp ─────────────────────────────────────────────────────────────────
def _rhwp(
    rec: dict[str, Any],
    q: dict[str, Any],
    job: dict[str, Any],
    tmp: Path,
    link: Path,
    roots: list[tuple[str, str]],
) -> dict[str, Any]:
    run = E.Runner(Path(job["exe"]), tmp, _left(job))
    name = (
        "../" + link.name
    )  # 명령마다 따로 작업 디렉터리(engine.Runner.dir_of) — 입력은 한 단계 위
    warnings = 0
    q.update(
        {
            "engine_path": None,
            "engine_format": None,
            "engine_loss_count": None,
            "field_guides_dropped": None,
            "engine_table_count": 0,
            "engine_image_count": 0,
            "parts_dropped": {},
        }
    )
    try:
        dl, dp, sx = run.run_many(
            [
                ("export-doclang", [name, "-o", "doc.xml", "--assets-dir", "assets", "--json"]),
                ("dump-pages", [name, "--json"]),
                ("export-structure", [name, "--json"]),
            ],
            optional=LAYOUT_CMDS,
        )
        warnings += sum(r.warnings() for r in (dl, dp, sx) if r.rc == 0)
        job["_stray"] += sum(int(r.stray) for r in (dl, dp, sx))
        if dl.rc == 0:
            q["engine_path"] = "doclang"
            xml = run.dir_of("export-doclang") / "doc.xml"
            if not xml.is_file() or xml.stat().st_size == 0:
                return _failed(
                    rec,
                    "conversion_error",
                    "engine_no_output",
                    "export-doclang 이 끝 코드 0 인데 출력이 없음",
                    q,
                )
            env = D.loads(dl.stdout) if dl.stdout.strip() else {}
            q["engine_loss_count"] = env.get("lossCount")
            try:
                parsed = D.parse(xml.read_bytes())
            except (
                ValueError,
                ET.ParseError,
            ) as e:  # XML·OTSL 판독 실패 = 그 문서의 layout_mismatch(그 밖 예외는 도구 결함)
                return _failed(
                    rec,
                    "conversion_error",
                    "layout_mismatch",
                    _detail(f"DocLang 판독 실패: {e}", roots),
                    q,
                )
            q["engine_table_count"] = parsed.tables_top
            assets = int(env.get("assetCount", parsed.pictures + parsed.part_pictures))
            if assets != parsed.pictures + parsed.part_pictures:
                return _failed(
                    rec,
                    "conversion_error",
                    "layout_mismatch",
                    f"DocLang 그림 {parsed.pictures + parsed.part_pictures}개 ≠ 엔진 자원 {assets}개",
                    q,
                )
            q["engine_image_count"] = (
                parsed.pictures
            )  # 본문(표 칸 포함) 그림 = 자리 표시와 대조할 수
            if (
                parsed.part_pictures
            ):  # 머리말·꼬리말·각주 안 그림은 본문 밖 — 자리 표시 없이 셈(파일럿에서 나옴)
                parsed.dropped["figure_in_page_part"] += parsed.part_pictures
            q["parts_dropped"] = dict(parsed.dropped)
            pages_total: int | None = None
            unmapped: str | None = (
                None  # 쪽을 못 낸 사유(quality.pages_unmapped_reason — D2-0193 ①)
            )
            if dp.timed_out:
                unmapped = "layout_timeout"
            elif dp.rc == 0:
                lay = D.layout_of(D.loads(dp.stdout))
                try:
                    done = D.assign_pages(parsed.blocks, lay, None)
                    if not done:
                        (tx,) = run.run_many(
                            [("export-text", [name, "--json"])], optional=LAYOUT_CMDS
                        )
                        warnings += tx.warnings() if tx.rc == 0 else 0
                        if tx.timed_out:
                            raise _LayoutTimeout()
                        if tx.rc != 0:
                            raise D.MapFail("export-text 실패")
                        parsed = D.parse(xml.read_bytes())
                        D.assign_pages(parsed.blocks, lay, D.page_texts_of(D.loads(tx.stdout)))
                    pages_total = lay.pages
                    q["multi_page_tables"] = D.multi_page_tables(lay)
                except D.MapFail:
                    unmapped = "layout_mismatch"
                except _LayoutTimeout:
                    unmapped = "layout_timeout"
            else:
                unmapped = "layout_mismatch"
            q["pages_unmapped_reason"] = unmapped
            if unmapped:
                q["multi_page_tables"] = None  # 쪽을 맞추지 못함 = 재지 않음
                for b in parsed.blocks:
                    if hasattr(b, "page"):
                        b.page = None
                    if isinstance(b, Para):
                        b.splits = []
                q["_flags"].append("pages_unmapped")
                rec["page_basis"] = "none"
            q["engine_warnings"] = warnings
            try:
                built = B.build(parsed.blocks, pages_total=pages_total)
            except B.TableMismatch as e:
                return _failed(
                    rec, "conversion_error", "layout_mismatch", _detail(str(e), roots), q
                )
            except ValueError:  # 쪽이 거꾸로 감 — 쪽 없이 다시(본문은 온전)
                if pages_total is None:
                    raise
                for b in parsed.blocks:
                    if hasattr(b, "page"):
                        b.page = None
                    if isinstance(b, Para):
                        b.splits = []
                q["_flags"].append("pages_unmapped")
                q["pages_unmapped_reason"] = "layout_mismatch"
                rec["page_basis"] = "none"
                pages_total = None
                try:
                    built = B.build(parsed.blocks, pages_total=None)
                except B.TableMismatch as e:
                    return _failed(
                        rec, "conversion_error", "layout_mismatch", _detail(str(e), roots), q
                    )
            return _finish(
                rec,
                q,
                built,
                near_empty=job["near_empty"],
                pages_total=pages_total,
                outline=_outline(sx, built.md, built.para_starts),
            )
        if dl.encrypted() or dp.encrypted():
            return _failed(
                rec,
                "encrypted",
                dp.code or dl.code or "encrypted",
                _detail(dp.first_error_line() or dl.first_error_line(), roots),
                q,
            )
        if not dl.doclang_unsupported():
            r0 = dp if dp.rc not in (0, None) else dl
            return _failed(
                rec,
                "conversion_error",
                r0.code or dl.code or f"rhwp_exit_{r0.rc}",
                _detail(r0.first_error_line() or dl.first_error_line(), roots),
                q,
            )
        # 경로 B
        q["engine_path"] = "markdown"
        txt = dl.stderr
        q["engine_format"] = (
            "hwp3" if "HWP 3.x" in txt else "hml" if "HWPML" in txt else "hwp5-distribution"
        )
        mk, tb = run.run_many(
            [("export-markdown", [name, "-o", "md", "--json"]), ("export-tables", [name, "--json"])]
        )
        warnings += sum(r.warnings() for r in (mk, tb) if r.rc == 0)
        job["_stray"] += sum(int(r.stray) for r in (mk, tb))
        if mk.rc != 0:
            if mk.encrypted():
                return _failed(
                    rec,
                    "encrypted",
                    mk.code or "encrypted",
                    _detail(mk.first_error_line(), roots),
                    q,
                )
            return _failed(
                rec,
                "conversion_error",
                mk.code or f"rhwp_exit_{mk.rc}",
                _detail(mk.first_error_line(), roots),
                q,
            )
        env = D.loads(mk.stdout) if mk.stdout.strip() else {}
        pages = sorted(env.get("pages", []), key=lambda p: p.get("page", 0))
        files = [
            run.dir_of("export-markdown") / "md" / Path(str(p.get("path", ""))).name for p in pages
        ]
        if not pages or any(not f.is_file() for f in files):
            return _failed(
                rec, "conversion_error", "engine_no_output", "export-markdown 쪽 파일이 없음", q
            )
        if int(env.get("pageCount", len(pages))) != len(pages):
            return _failed(
                rec,
                "conversion_error",
                "layout_mismatch",
                "export-markdown 쪽 수와 쪽 파일 수가 다름",
                q,
            )
        tj = D.loads(tb.stdout) if tb.rc == 0 and tb.stdout.strip() else None
        try:
            blocks, repeats, figs, multi = mdpath.build_blocks(
                [f.read_text(encoding="utf-8") for f in files], tj
            )
        except (mdpath.LayoutMismatch, UnicodeDecodeError) as e:
            return _failed(rec, "conversion_error", "layout_mismatch", _detail(str(e), roots), q)
        q["table_repeats_dropped"] = repeats
        q["multi_page_tables"] = multi
        q["engine_table_count"] = (
            len(tj.get("tables", []))
            if tj is not None
            else sum(1 for b in blocks if isinstance(b, B.Tbl))
        )
        q["engine_image_count"] = int(env.get("imageCount", figs))
        if q["engine_image_count"] != figs:
            return _failed(
                rec,
                "conversion_error",
                "layout_mismatch",
                f"쪽별 Markdown 그림 링크 {figs}개 ≠ 엔진 그림 {q['engine_image_count']}개",
                q,
            )
        q["_flags"].append("layout_line_breaks")
        q["_flags"].append(
            "page_parts_mixed"
        )  # 경로 B 는 머리말·꼬리말·각주·쪽 번호를 본문과 가르지 못함(page_parts 비움, D2-0187 ⑥)
        q["engine_warnings"] = warnings
        try:
            built = B.build(blocks, pages_total=len(pages))
        except B.TableMismatch as e:
            return _failed(rec, "conversion_error", "layout_mismatch", _detail(str(e), roots), q)
        return _finish(
            rec,
            q,
            built,
            near_empty=job["near_empty"],
            pages_total=len(pages),
            outline=_outline(sx, built.md, built.para_starts),
        )
    except E.Timeout:
        return _failed(
            rec, "conversion_timeout", "timeout", f"엔진 호출 합계가 {job['timeout']}초를 넘음", q
        )


def _outline(sx: E.Result, md: str, para_starts: list[int]) -> list[dict[str, Any]] | None:
    """export-structure 마디 → 본문 위치(글자는 복사하지 않음). 마디 제목 앞 글자로 본문 문단을 차례로 찾고, 못 찾으면 None."""
    if sx.rc != 0 or not sx.stdout.strip():
        return None
    try:
        st = D.loads(sx.stdout).get("structure") or {}
    except ValueError:
        return None
    nodes: list[dict[str, Any]] = []

    def walk(ns: list[dict[str, Any]]) -> None:
        for n in ns:
            nodes.append(n)
            walk(n.get("children") or [])

    walk(st.get("roots") or [])
    if not nodes:
        return None
    starts = sorted(para_starts)
    out = []
    pi = 0
    for n in nodes:
        key = B.nonspace(str(n.get("heading", "")))[:12]
        if not key:
            return None
        hit = None
        for j in range(pi, len(starts)):
            end = starts[j + 1] if j + 1 < len(starts) else len(md)
            if B.nonspace(md[starts[j] : end]).startswith(key):
                hit = j
                break
        if hit is None:
            return None
        pi = hit + 1
        out.append(
            {
                "level": int(n.get("level", 0)),
                "kind": str(n.get("kind", "")),
                "marker": n.get("marker"),
                "start_char": starts[hit],
                "end_char": None,
            }
        )
    for i, o in enumerate(out):
        nxt = next((x["start_char"] for x in out[i + 1 :] if x["level"] <= o["level"]), len(md))
        o["end_char"] = nxt
    return out


# ── DOCX·XLSX ────────────────────────────────────────────────────────────
def _ooxml(
    rec: dict[str, Any],
    q: dict[str, Any],
    job: dict[str, Any],
    tmp: Path,
    link: Path,
    roots: list[tuple[str, str]],
) -> dict[str, Any]:
    fmt = rec["extractor"]["engine"]
    q.update(
        {
            "engine_path": None,
            "engine_format": None,
            "engine_table_count": 0,
            "engine_image_count": 0,
            "parts_dropped": {},
            "engine_warnings": 0,
        }
    )

    not_zip: Exception | None = None
    try:
        with _bounded(job):
            try:
                r = (
                    ooxml.read_docx(str(link))
                    if fmt == "hwp2md-docx"
                    else ooxml.read_xlsx(str(link))
                )
            except zipfile.BadZipFile as e:
                not_zip = e
    except _Alarm:
        return _failed(rec, "conversion_timeout", "timeout", f"판독이 {job['timeout']}초를 넘음", q)
    except MemoryError:
        return _failed(rec, "conversion_error", "MemoryError", "판독기 주소 공간 상한을 넘음", q)
    except Exception as e:  # noqa: BLE001 — 판독기 예외 = 그 문서의 conversion_error(code = 예외 이름, 계약 §5.3)
        return _failed(rec, "conversion_error", type(e).__name__, _detail(str(e), roots), q)
    if not_zip is not None:  # 상한을 되돌린 뒤(엔진을 띄우므로)
        return _not_zip(rec, q, job, tmp, link, roots, not_zip)
    q["engine_table_count"] = r.tables_top
    q["engine_image_count"] = r.figures
    q["multi_page_tables"] = 0  # 쪽 없음(DOCX) · 표 하나 = 시트 하나(XLSX)
    q["parts_dropped"] = dict(r.dropped)
    q.update(r.quality)
    try:
        built = _bbuild(job, r.blocks, pages_total=r.pages, labels=r.labels)
    except B.TableMismatch as e:
        return _failed(rec, "conversion_error", "layout_mismatch", _detail(str(e), roots), q)
    return _finish(rec, q, built, near_empty=job["near_empty"], pages_total=r.pages, outline=None)


def _not_zip(
    rec: dict[str, Any],
    q: dict[str, Any],
    job: dict[str, Any],
    tmp: Path,
    link: Path,
    roots: list[tuple[str, str]],
    e: Exception,
) -> dict[str, Any]:
    """zip 으로 열리지 않음: rhwp info 를 한 번 불러(허용 명령·프로세스 그룹·파일 시간 상한 그대로) DRM 용기면 encrypted
    (DRM_PROTECTED), 아니면 그 문서의 conversion_error(code = 예외 이름). info 는 이 경로에서만 부름(D2-0201 ①)."""
    run = E.Runner(Path(job["exe"]), tmp, _left(job))
    try:
        r = run.run("info", ["../" + link.name])
    except E.Timeout:
        return _failed(rec, "conversion_timeout", "timeout", f"판독이 {job['timeout']}초를 넘음", q)
    except OSError:  # 엔진을 띄우지 못함 — 열지 못한 원인은 그대로 zip 오류
        r = None
    if r is not None:
        job["_stray"] += int(r.stray)
        if r.rc != 0 and r.encrypted():
            return _failed(
                rec,
                "encrypted",
                r.code or "encrypted",
                _detail(r.first_error_line(), roots),
                q,
            )
    return _failed(rec, "conversion_error", type(e).__name__, _detail(str(e), roots), q)


def worker_failed(job: dict[str, Any], code: str) -> dict[str, Any]:
    """작업 프로세스가 결과 없이 끝난 문서(안전 상한으로 죽임 = conversion_timeout, 신호로 죽음 = conversion_error)."""
    rec = _base(job["row"])
    q: dict[str, Any] = {"_flags": []}
    if code == "timeout":
        return _failed(
            rec,
            "conversion_timeout",
            "timeout",
            "작업 프로세스가 안전 상한 안에 끝나지 않아 끝냄",
            q,
        )
    return _failed(
        rec, "conversion_error", code, "작업 프로세스가 신호로 끝남(메모리 폭주 등) — 결과 없음", q
    )


def counts_of(records: list[dict[str, Any]]) -> Counter:
    return Counter(r["triage"]["exclude_reason"] for r in records)
