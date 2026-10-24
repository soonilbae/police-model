#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""이식성 — 원천 위치는 corpus 기준 상대 경로이고, 코드·선언·산출물 manifest 에 원본 보관소 절대 경로가 없다.

사람 결정 D2-0154 ④: 단계 1(반입·ingest) 뒤에는 원본 보관소가 옮겨지거나 사라져도 이후 단계가 그대로 돌아야 한다
— 실행 입력은 corpus/(상대 경로)와 output/ 뿐이고, 보관소 경로는 반입 기록·basis_note·주석의 정보로만 남는다.

규칙(이름은 출력의 [괄호] 안):
- location-absolute / location-parent / location-empty / location-type: sources 의 위치 키 값이 절대 경로·`..`·빈 값·문자열 아님
- absolute-path: sources 의 위치 키 밖 값(ignore_keys 제외)에 절대 경로가 있다 — 새 위치 키가 조용히 빠지지 않게
- archive-path: scan_include 파일·output manifest 에 보관소 경로(archives)가 있다. 주석·ignore_keys 아래 값·scan_exclude 는 뺀다

output/ 은 git 밖이라 없을 수 있다 — 없거나 manifest 가 0개면 「잴 것 없음」을 stderr 로 알리고 그 부분은 통과로 둔다
(stdout 은 위반 줄·알려진 공백 줄·요약 한 줄만 — 다른 검사기와 같은 모양).
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
import tokenize
import tomllib
from pathlib import Path

# -I 는 스크립트 디렉터리를 sys.path 에 넣지 않는다 — 같은 디렉터리의 _cilib 을 직접 잇는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cilib import (  # noqa: E402
    CONFIG_REL,
    GAP_KEYS,
    CheckError,
    Finding,
    Result,
    cfg_str,
    cfg_strs,
    cfg_tables,
    matches_any,
    run,
    section,
    split_known,
    target_files,
)

_ABS = re.compile(r"^(?:/|~|\\|[A-Za-z]:[\\/])")
#: 줄 주석이 `#` 인 형식(따옴표 밖 `#` 부터 끝까지). .py 는 tokenize, .toml·.json 은 파싱해서 값만 본다.
HASH_COMMENT = (".yaml", ".yml", ".sh", ".cfg", ".ini", ".gitignore")


def walk(obj, path: str, ignore: set[str], *, keys: bool = True):
    """(키 경로, 문자열) — ignore 키 아래는 들어가지 않는다. keys 면 키 이름 자체도 문자열로 본다."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) in ignore:
                continue
            sub = f"{path}.{k}" if path else str(k)
            if keys:
                yield sub, str(k)
            yield from walk(v, sub, ignore, keys=keys)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]", ignore, keys=keys)
    elif isinstance(obj, str):
        yield path, obj


def dig(entry: dict, dotted: str):
    cur = entry
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _strip_hash_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i]
    return line


def code_text(rel: str, data: bytes) -> list[tuple[int, str]]:
    """(줄 번호, 주석을 뺀 내용). 파싱이 안 되는 .py 는 주석 줄(`#` 시작)만 뺀다."""
    text = data.decode("utf-8", "replace")
    if rel.endswith((".py", ".pyi")):
        try:
            toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
        except (tokenize.TokenError, SyntaxError, IndentationError):
            pass
        else:
            return [
                (t.start[0], t.string)
                for t in toks
                if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE)
            ]
    lines = text.splitlines()
    if rel.endswith(HASH_COMMENT) or rel.endswith((".py", ".pyi", ".toml")):
        return [(i, _strip_hash_comment(ln)) for i, ln in enumerate(lines, 1)]
    return list(enumerate(lines, 1))


def structured(rel: str, data: bytes):
    """TOML·JSON·JSONL 은 파싱해서 값만 본다(주석은 파서가 버린다). 파싱이 안 되면 None — 줄 단위로 대신."""
    try:
        text = data.decode("utf-8")
        if rel.endswith(".toml"):
            return tomllib.loads(text)
        if rel.endswith(".json"):
            return json.loads(text)
        if rel.endswith(".jsonl"):
            return [json.loads(ln) for ln in text.splitlines() if ln.strip()]
    except (UnicodeDecodeError, ValueError):
        return None
    return None


def archive_hits(rel: str, data: bytes, archives: list[str], ignore: set[str]):
    """(어디, 보관소) — 긴 보관소 이름부터 대 본다(/DATA/raw-data-agent 를 /DATA/raw-data 로 적지 않게)."""
    order = sorted(archives, key=len, reverse=True)

    def first(s: str) -> str | None:
        return next((a for a in order if a in s), None)

    obj = structured(rel, data)
    if obj is not None:
        for where, s in walk(obj, "", ignore):
            a = first(s)
            if a:
                yield None, where, a
        return
    for line, s in code_text(rel, data):
        a = first(s)
        if a:
            yield line, None, a


def output_root(root: Path, default: str) -> tuple[Path, str]:
    """출력 루트와 그 출처. 우선순위는 spine 과 같다: 환경변수 PMODEL_OUTPUT > pmodel.toml output_dir > ci.toml."""
    env = os.environ.get("PMODEL_OUTPUT")
    if env:
        return (root / env).resolve(), "PMODEL_OUTPUT"
    pm = root / "pmodel.toml"
    if pm.is_file():
        try:
            v = tomllib.loads(pm.read_text(encoding="utf-8")).get("output_dir")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
            raise CheckError(f"pmodel.toml 을 읽지 못했다: {e}") from e
        if isinstance(v, str) and v:
            return (root / v).resolve(), "pmodel.toml output_dir"
    return (root / default).resolve(), f"{CONFIG_REL} output_dir"


def _under(where: str, base: str) -> bool:
    return where == base or where.startswith((f"{base}.", f"{base}["))


def check_locations(
    rel: str, doc: dict, keys: list[str], ignore: set[str], add, told: set[tuple[str, str]]
) -> tuple[int, int]:
    """sources 한 파일의 (위치 값 수, 위치 키가 나온 수). 위반은 add 로, 절대 경로로 잡은 값의 (파일, 키 경로)는 told 에."""
    n = present = 0
    for name, entry in doc.items():
        if not isinstance(entry, dict):
            continue
        for key in keys:
            val = dig(entry, key)
            if val is None:
                continue
            present += 1
            items = list(walk(val, f"{name}.{key}", set(), keys=False))
            if not isinstance(val, (str, list, dict)) or len(items) != _leaves(val):
                add(
                    Finding(
                        rel,
                        "location-type",
                        f"{name}.{key} 는 문자열(또는 그 목록·표)이어야 한다: {val!r}",
                    )
                )
            for where, s in items:
                n += 1
                if not s.strip():
                    add(Finding(rel, "location-empty", f"{where} 가 빈 값"))
                elif _ABS.match(s):
                    told.add((rel, where))
                    add(
                        Finding(
                            rel, "location-absolute", f"{where} = {s!r} — corpus 기준 상대 경로로"
                        )
                    )
                elif ".." in s.replace("\\", "/").split("/"):
                    add(
                        Finding(
                            rel,
                            "location-parent",
                            f"{where} = {s!r} — `..` 로 corpus 밖을 가리킨다",
                        )
                    )
        for where, s in walk(entry, name, ignore):
            if _ABS.match(s) and not any(_under(where, f"{name}.{k}") for k in keys):
                told.add((rel, where))
                add(
                    Finding(
                        rel,
                        "absolute-path",
                        f"{where} = {s!r} — 위치 키({', '.join(keys)}) 밖의 절대 경로",
                    )
                )
    return n, present


def _leaves(v) -> int:
    if isinstance(v, dict):
        return sum(_leaves(x) for x in v.values())
    if isinstance(v, list):
        return sum(_leaves(x) for x in v)
    return 1


def check(root: Path, cfg: dict, files: list[str]) -> Result:
    n = "portability"
    sec = section(
        cfg, n, ["sources_glob", "location_keys", "archives", "scan_include", "output_dir"]
    )
    sources_glob = cfg_strs(sec, n, "sources_glob", nonempty=True)
    keys = cfg_strs(sec, n, "location_keys", nonempty=True)
    archives = cfg_strs(sec, n, "archives", nonempty=True)
    include = cfg_strs(sec, n, "scan_include", nonempty=True)
    exclude = cfg_strs(sec, n, "scan_exclude")
    ignore = set(cfg_strs(sec, n, "ignore_keys"))
    out_default = cfg_str(sec, n, "output_dir")
    manifest_glob = cfg_str(sec, n, "manifest_glob", default="**/manifest.json")
    gaps = cfg_tables(sec, n, "known_gap", keys=GAP_KEYS)
    res = Result("check_portability")
    res.hint = (
        "원천 위치는 corpus 기준 상대 glob 으로 적고, 보관소 경로는 basis_note·주석·_intake 기록에만 둔다"
        f"(D2-0154 ④). 기준값은 {CONFIG_REL} [portability]"
    )
    found: list[Finding] = []
    add = found.append
    full = not files
    listed = target_files(root, files)

    # ① sources 위치
    src_files = [r for r in listed if matches_any(r, sources_glob)]
    if full and not src_files:
        raise CheckError(f"{n}: sources 파일이 없다({sources_glob}) — 위치 검사를 못 함")
    n_loc = n_keys = 0
    told: set[tuple[str, str]] = (
        set()
    )  # 위치 규칙으로 잡은 절대 경로 — 보관소 규칙으로 다시 적지 않음
    for rel in src_files:
        try:
            doc = tomllib.loads((root / rel).read_text(encoding="utf-8"))
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
            add(Finding(rel, "location-type", f"TOML 로 읽지 못했다: {e}"))
            continue
        v, k = check_locations(rel, doc, keys, ignore, add, told)
        n_loc, n_keys = n_loc + v, n_keys + k
    # 키가 하나도 없을 때만 검사 불능(키 이름 오타). 키는 있는데 값이 문자열이 아니면 위의 location-type 위반
    if full and n_keys == 0 and not found:
        raise CheckError(
            f"{n}: sources 에서 위치 값을 하나도 읽지 못했다 — 위치 키 {keys} 가 어느 행에도 없다, 키 이름을 확인"
        )

    # ② 코드·선언 파일
    # 위반 하나 = 줄 하나: 위치 규칙으로 잡은 값은 여기서 다시 적지 않는다
    def scan(rel: str, data: bytes) -> None:
        for line, where, a in archive_hits(rel, data, archives, ignore):
            if (rel, where) in told:
                continue
            at = f"{where} 에 " if where else ""
            msg = f"{at}보관소 경로 {a!r} — corpus·output 상대 경로로"
            found.append(Finding(rel, "archive-path", msg, line))

    for rel in listed:
        if matches_any(rel, include) and not matches_any(rel, exclude):
            res.checked += 1
            scan(rel, (root / rel).read_bytes())
    if full and res.checked == 0:
        raise CheckError(f"{n}: 전체 검사인데 scan_include({include}) 에 드는 파일이 0개다")

    # ③ output manifest(git 밖 — 전체 검사에서만)
    if full:
        out, origin = output_root(root, out_default)
        mans = sorted(p for p in out.glob(manifest_glob) if p.is_file()) if out.is_dir() else []
        for p in mans:
            try:
                rel = p.relative_to(root).as_posix()
            except ValueError:
                rel = p.as_posix()
            if matches_any(rel, exclude):
                continue
            res.checked += 1
            scan(rel, p.read_bytes())
        what = (
            f"manifest {len(mans)}개"
            if mans
            else "잴 것 없음(" + ("디렉터리 없음" if not out.is_dir() else "manifest 0개") + ")"
        )
        sys.stderr.write(f"  output {out} ({origin}): {what}\n")
    else:
        sys.stderr.write("  output: 파일 모드 — 산출물 manifest 는 보지 않음(전체 검사에서 잰다)\n")
    sys.stderr.write(
        f"  sources 위치 {n_loc}개(파일 {len(src_files)}개), 보관소 {len(archives)}곳\n"
    )
    split_known(res, found, gaps, full_scan=full)
    return res


def main(argv: list[str] | None = None) -> int:
    return run(argv, __doc__.splitlines()[0], check)


if __name__ == "__main__":
    sys.exit(main())
