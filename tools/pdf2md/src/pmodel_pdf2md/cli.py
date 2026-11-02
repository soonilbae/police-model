# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812 — 명령 줄 출력, 모듈 한 글자 별칭
"""pdf2md 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4 「도구 실행 규약」).

    python -m pmodel_pdf2md convert --params <attempt>/params.json --out <output_dir> --run-dir <run_dir>
                                    [--corpus-dir <corpus_dir>] [--work-dir <work_dir>] [--precheck-only]
    python -m pmodel_pdf2md digits  --params <attempt>/params.json --out <output_dir> --run-dir <run_dir>
                                    --corpus-dir <corpus_dir> [--work-dir <work_dir>] [--precheck-only]
        (계약 판 3 — 변환 산출 md_docs 와 그 원본(raw)을 견주어 쪽마다 숫자 재현율만 재는 CPU 명령. 산출 page_digits_jsonl, 판정 없음)
개발 명령(산출물 없음):
    python -m pmodel_pdf2md postcheck --artifact <산출물 디렉터리> --out <output_dir> [--corpus-dir …] [--work-dir …]
    python -m pmodel_pdf2md toolspec [--check | --write | --sync-copies]
    python -m pmodel_pdf2md triage --corpus-dir <corpus_dir> <상대경로 …> [--script ko|latin|other] --params <params.json>
    python -m pmodel_pdf2md show --artifact <산출물> [--doc <문서 id>] [--png-dir <자리>]   (문서 하나의 본문·원본 쪽 그림 대조)
    python -m pmodel_pdf2md report --artifacts <산출물 …> [--date YYYY-MM-DD]               (파일럿 대조표 — work/pdf2md-pilot/<날짜>/)
끝 코드: 0 성공, 1 데이터·계약 실패(postcheck 등), 2 precheck·입력·설정 실패. 표본 실행(sample·limit)은 status.sample.json.
시험 손잡이(env, 정체성 밖): PMODEL_PDF2MD_CRASH_AFTER=<k> — 이번 실행에서 새 청크 k 개 뒤 끝 코드 75 로 죽음(재개 시험).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import TOOL
from . import checks as C
from . import digits as DG
from . import errors as E
from . import run as RUN
from . import toolspec as TS
from ._vendor import manifest as M
from .params import ConvertParams, DigitsParams


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _ctx(a: argparse.Namespace) -> C.Ctx:
    corpus = a.corpus_dir or os.environ.get("PMODEL_CORPUS")
    work = getattr(a, "work_dir", None) or os.environ.get("PMODEL_WORK")
    out = Path(a.out).resolve()
    return C.Ctx(
        corpus_dir=Path(corpus).resolve() if corpus else None,
        output_dir=out,
        work_dir=Path(work).resolve() if work else (RUN.REPO_ROOT / "work").resolve(),
        repo_root=RUN.REPO_ROOT,
    )


def _params(raw: dict[str, Any]) -> ConvertParams:
    try:
        return ConvertParams.model_validate(raw)
    except ValidationError as e:
        errs = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)]
        raise RUN.Fail(
            "param_invalid",
            "파라미터가 스키마에 맞지 않음 — " + "; ".join(errs[:5]),
            [C.problem("params.schema", "param_invalid", m) for m in errs],
        ) from e


def _digits_params(raw: dict[str, Any]) -> DigitsParams:
    try:
        return DigitsParams.model_validate(raw)
    except ValidationError as e:
        errs = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)]
        raise RUN.Fail(
            "param_invalid",
            "digits 파라미터가 스키마에 맞지 않음 — " + "; ".join(errs[:5]),
            [C.problem("params.schema", "param_invalid", m) for m in errs],
        ) from e


def cmd_convert(a: argparse.Namespace) -> int:
    return _run_command(a, convert=True)


def cmd_digits(a: argparse.Namespace) -> int:
    return _run_command(a, convert=False)


def _run_command(a: argparse.Namespace, *, convert: bool) -> int:
    t0 = time.monotonic()
    bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    raw = bundle.get("params") or {}
    sample = raw.get("sample") is not None or raw.get("limit") is not None
    run_dir = Path(a.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    status_path = run_dir / ("status.sample.json" if sample else "status.json")

    def fail_doc(
        err: str,
        msg: str,
        failures: list[dict[str, Any]],
        tb: str | None = None,
        code: int | None = None,
    ) -> dict[str, Any]:
        doc = {
            "state": "failed",
            "error_type": err,
            "exit_code": E.exit_code(err) if code is None else code,
            "message": msg,
            "failures": [{**f, "recovery": E.recovery(f.get("error", err))} for f in failures],
            "cached": {},
            "seconds": round(time.monotonic() - t0, 3),
        }
        if tb:
            doc["traceback"] = tb
        return doc

    try:
        params = _params(raw) if convert else _digits_params(raw)
        ctx = _ctx(a)
        if ctx.corpus_dir is None:
            raise RUN.Fail(
                "paths_unknown", "corpus_dir 를 모름(--corpus-dir 또는 env PMODEL_CORPUS)"
            )
        if convert:
            res = RUN.convert(
                params,
                ctx,
                bundle,
                argv=sys.argv,
                t0=t0,
                precheck_only=a.precheck_only,  # type: ignore[arg-type]
            )
        else:
            res = DG.run(
                params,
                ctx,
                bundle,
                argv=sys.argv,
                t0=t0,
                precheck_only=a.precheck_only,  # type: ignore[arg-type]
            )
        _write_json(
            status_path,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        return 0
    except RUN.Fail as e:
        if a.precheck_only:
            print(
                json.dumps(
                    {
                        "precheck": e.failures
                        or [C.problem("params.schema", e.error_type, e.message)]
                    },
                    ensure_ascii=False,
                )
            )
            return 2 if e.failures or e.precheck else e.exit_code
        _write_json(status_path, fail_doc(e.error_type, e.message, e.failures, code=e.exit_code))
        print(
            f"{TOOL}: {e.error_type}: {e.message}\n  다음: {E.recovery(e.error_type)}",
            file=sys.stderr,
        )
        return e.exit_code
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — 분류 안 된 예외는 internal_error 로 status 에 남긴다
        tb = traceback.format_exc()
        if not a.precheck_only:
            _write_json(status_path, fail_doc("internal_error", str(e), [], tb))
        traceback.print_exc()
        return E.exit_code("internal_error")


def cmd_postcheck(a: argparse.Namespace) -> int:
    """이미 있는 산출물을 다시 검사(산출물을 고치지 않음). 끝 코드 0 통과, 1 실패."""
    d = Path(a.artifact).resolve()
    ctx = _ctx(a)
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    if (M.read_manifest(d) or {}).get("type") == DG.TYPE:
        return _postcheck_digits(d, body, ctx)
    params = _params(body["params"])
    inp = C.load_inputs(params, ctx, verify_files=False)
    chosen = C.choose(inp.rows, params.sample, params.limit)[0] if inp.rows else None
    man = M.read_manifest(d) or {}
    versions = (man.get("producer") or {}).get("engine_versions")
    res = C.postcheck(
        d,
        C.PostInputs(
            selected=chosen,
            read_layers=RUN._read_layers_fn(ctx),
            skip_layer_checks=ctx.corpus_dir is None,
            abs_paths=C.os_paths(ctx),
            engine_versions=versions,
            measure_names=RUN.MEASURE_NAMES,
        ),
    )
    bad = {k: v for k, v in res.items() if v}
    skipped = ["pdf2md.text_layer_only", "pdf2md.line_end_spaces"] if ctx.corpus_dir is None else []
    print(
        json.dumps(
            {
                "artifact": "/".join(d.parts[-3:]),
                "failed": bad,
                "passed": sorted(k for k, v in res.items() if not v and k not in skipped),
                "skipped_no_corpus_dir": skipped,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if bad else 0


def _postcheck_digits(d: Path, body: dict[str, Any], ctx: C.Ctx) -> int:
    """digits 산출물 재검사 — 입력(md·raw)을 다시 읽어 고른 문서를 다시 셈(고치지 않음, 통과 0 · 실패 1)."""
    params = _digits_params(body["params"])
    s = DG.load_inputs(params, ctx)
    res = DG.postcheck(
        d,
        DG.PostInputs(
            md_dir=s.md_dir,
            expect_ids=[c["id"] for c in s.chosen] if not s.problems else None,
            md_content_id=params.md_in.content_id,
            min_digits=params.min_digits,
            abs_paths=C.os_paths(ctx),
        ),
    )
    bad = {k: v for k, v in res.items() if v}
    print(
        json.dumps(
            {
                "artifact": "/".join(d.parts[-3:]),
                "input_problems": s.problems,
                "failed": bad,
                "passed": sorted(k for k, v in res.items() if not v),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if bad or s.problems else 0


def cmd_toolspec(a: argparse.Namespace) -> int:
    if a.write:
        TS.write_parameters()
    if a.sync_copies:
        TS.sync_copies()
    diffs = TS.compare() + TS.copies_diff() + types_diff()
    if a.check or not (a.write or a.sync_copies):
        for d in diffs:
            print(d)
        print("toolspec: 같음" if not diffs else f"toolspec: 차이 {len(diffs)}")
        return 1 if diffs else 0
    return 0


def types_diff() -> list[str]:
    """checks.MD_ENUMS·RAW_ENUMS 사본 ↔ types.toml(저장소에 있을 때만)."""
    import tomllib  # noqa: PLC0415

    p = RUN.REPO_ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
    if not p.is_file():
        return []
    t = tomllib.loads(p.read_text(encoding="utf-8"))["types"]
    out = []
    md = t["md_docs"]["enums"]
    for k, v in C.MD_ENUMS.items():
        if tuple(md.get(k, ())) != v:
            out.append(f"checks.MD_ENUMS[{k}] ≠ types.toml md_docs.enums.{k}")
    dg = t.get("page_digits_jsonl")
    if dg is None:
        out.append("types.toml 에 page_digits_jsonl 이 없음(판 3 산출 타입)")
    elif dg.get("record") != DG.RECORD_SHAPE:
        out.append("digits.RECORD_SHAPE ≠ types.toml page_digits_jsonl.record")
    raw = t["raw_files"]["enums"]
    for k, v in C.RAW_ENUMS.items():
        if tuple(raw.get(k, ())) != v:
            out.append(f"checks.RAW_ENUMS[{k}] ≠ types.toml raw_files.enums.{k}")
    return out


def cmd_triage(a: argparse.Namespace) -> int:
    """경로 목록의 바이트·열기·쪽·파일 판정만 JSON 줄로(산출물 없음 — census 대조 시험·사람 점검용)."""
    bundle = json.loads(Path(a.params).read_text(encoding="utf-8"))
    params = _params(bundle.get("params", bundle))
    tri, tl, pb = RUN._mod("triage"), RUN._mod("textlayer"), RUN._mod("pdfbytes")
    corpus = Path(a.corpus_dir).resolve()
    for rel in a.paths:
        path = corpus / rel
        out: dict[str, Any] = {"path": rel}
        v = pb.precheck_bytes(path)
        doc = tl.open_document(path, v) if not v.failure_code else None
        code = v.failure_code or (doc.failure_code if doc else None)
        if code:
            out.update({"failure_code": code, "file_class": "broken"})
        else:
            r = tri.classify(
                tl.read_pages(path, None, chars=False), RUN.triage_config(params), a.script
            )
            out.update(
                {
                    "file_class": r.file_class,
                    "exclude_reason": r.exclude_reason,
                    "pages_total": r.pages_total,
                    "page_classes": {str(k): c for k, c in sorted(r.page_classes.items())},
                    "excluded": {str(k): c for k, c in sorted(r.excluded.items())},
                    "flags": r.flags,
                }
            )
        print(json.dumps(out, ensure_ascii=False, sort_keys=True), flush=True)
    return 0


def cmd_show(argv: list[str]) -> int:
    from . import show as SHOW  # noqa: PLC0415 — 개발 명령(그림·압축 해제 의존은 쓸 때만)

    return SHOW.main(argv, repo_root=RUN.REPO_ROOT)


def cmd_report(argv: list[str]) -> int:
    from . import pilot_report as PR  # noqa: PLC0415

    return PR.main(argv, repo_root=RUN.REPO_ROOT)


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["show"]:  # 인자 해석은 각 명령이(spine 이 부르지 않는 개발 명령)
        return cmd_show(raw[1:])
    if raw[:1] == ["report"]:
        return cmd_report(raw[1:])
    ap = argparse.ArgumentParser(
        prog="pmodel_pdf2md",
        description="PDF 텍스트층 → 쪽 정보를 지킨 Markdown(md_docs). 운영자는 `pmodel run convert_pdf` 로 돌립니다"
        "(docs/tools/pdf2md.md §0) — 이 명령은 spine 이 부르는 자리와 개발 점검용입니다.",
    )
    sub = ap.add_subparsers(dest="command", required=True, metavar="명령")
    params_help = 'params.json — 파라미터를 감싼 꾸러미 {"params": {…}, "outputs": {"md": <산출물 이름>}, …}(spine 이 attempt 마다 씀)'
    corpus_help = "원천 루트(corpus_dir). 없으면 env PMODEL_CORPUS"
    work_help = "작업 루트(work_dir — 엔진 결과 캐시 자리). 없으면 env PMODEL_WORK, 그것도 없으면 <저장소>/work"
    c = sub.add_parser("convert", help="변환 실행(spine 실행 규약 protocol 1)")
    c.add_argument("--params", required=True, help=params_help)
    c.add_argument(
        "--out",
        required=True,
        help="출력 루트(output_dir) — 산출물은 <out>/pdf2md/<이름>/<id 12자>/",
    )
    c.add_argument(
        "--run-dir",
        required=True,
        help="실행 기록 자리 — status.json(표본 실행이면 status.sample.json)을 씀",
    )
    c.add_argument("--corpus-dir", help=corpus_help)
    c.add_argument("--work-dir", help=work_help)
    c.add_argument(
        "--precheck-only",
        action="store_true",
        help="시작 전 검사만 하고 끝냄(status 를 쓰지 않음, 통과 0 · 실패 2)",
    )
    d = sub.add_parser(
        "digits",
        help="쪽 숫자 재현율(변환 산출 md_docs ↔ 원 PDF 글자층, 판정 없음 — 계약 판 3, CPU)",
    )
    d.add_argument("--params", required=True, help=params_help)
    d.add_argument(
        "--out",
        required=True,
        help="출력 루트(output_dir) — 산출물은 <out>/pdf2md/<이름>/<id 12자>/",
    )
    d.add_argument(
        "--run-dir",
        required=True,
        help="실행 기록 자리 — status.json(표본 실행이면 status.sample.json)을 씀",
    )
    d.add_argument("--corpus-dir", help=corpus_help)
    d.add_argument("--work-dir", help=work_help)
    d.add_argument(
        "--precheck-only",
        action="store_true",
        help="시작 전 검사만 하고 끝냄(status 를 쓰지 않음, 통과 0 · 실패 2)",
    )
    pc = sub.add_parser(
        "postcheck", help="이미 있는 산출물을 다시 검사(고치지 않음, 통과 0 · 실패 1)"
    )
    pc.add_argument(
        "--artifact", required=True, help="검사할 산출물 디렉터리(<out>/pdf2md/<이름>/<id 12자>)"
    )
    pc.add_argument("--out", required=True, help="출력 루트 — 입력 원본 파일 목록을 찾는 자리")
    pc.add_argument(
        "--corpus-dir", help=corpus_help + " — 선택: 텍스트층 대조(PDF 를 다시 읽음)에 씀"
    )
    pc.add_argument("--work-dir", help=work_help)
    ts = sub.add_parser(
        "toolspec", help="tool.toml 과 코드 사본(파라미터 표·오류·measure·닫힌 목록) 대조"
    )
    ts.add_argument(
        "--check",
        action="store_true",
        help="대조만(차이가 있으면 끝 코드 1) — 아무 선택도 없을 때의 기본",
    )
    ts.add_argument(
        "--write",
        action="store_true",
        help="tool.toml 의 [parameters] 를 파라미터 모델에서 다시 씀",
    )
    ts.add_argument(
        "--sync-copies",
        action="store_true",
        help="errors.py·meaning.py 사본을 tool.toml 에서 다시 씀",
    )
    tr = sub.add_parser(
        "triage", help="경로 목록의 바이트·열기·쪽·파일 판정만 JSON 줄로(산출물 없음)"
    )
    tr.add_argument(
        "--corpus-dir", required=True, help="원천 루트(corpus_dir) — 경로는 이 아래 상대경로"
    )
    tr.add_argument(
        "--params",
        required=True,
        help=params_help + " — 판정 문턱만 씀(params 를 감싸지 않은 꼴도 받음)",
    )
    tr.add_argument(
        "--script",
        choices=["ko", "latin", "other"],
        default="ko",
        help="글자 판정 방식(ko = 한국어, latin = 라틴 문자 언어, other = 그 밖) — 기본 ko",
    )
    tr.add_argument("paths", nargs="+", help="corpus_dir 기준 PDF 상대경로(여럿)")
    sub.add_parser(
        "show", help="문서 하나의 변환 본문·원본 쪽 그림 대조(개발 명령 — `show --help`)"
    )
    sub.add_parser("report", help="파일럿 대조표(개발 명령 — `report --help`)")
    a = ap.parse_args(raw)
    return {
        "convert": cmd_convert,
        "digits": cmd_digits,
        "postcheck": cmd_postcheck,
        "toolspec": cmd_toolspec,
        "triage": cmd_triage,
    }[a.command](a)
