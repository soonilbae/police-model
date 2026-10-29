"""원천 파일 집합 — 찾기·표본 고르기(§12.4)·원천 목록 digest(§12.6 source_inventory)·split 색인(§12.6 split_index).

raw 단계·text 단계·precheck·postcheck 가 모두 이 함수로 「이 실행의 텍스트 원천 파일」을 정한다(같은 표본을 고르게).
"""
from __future__ import annotations

import csv
import glob
import hashlib
import io
import math
import unicodedata
from pathlib import Path
from typing import Any

from . import rawfiles


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def resolve_inputs(corpus: Path, globs: list[str]) -> list[Path]:
    """glob 들을 펴서 NFC 상대경로 순으로(중복 제거). NFD 이름도 디스크 실물 그대로 연다(v1 resolve_under)."""
    seen: dict[str, Path] = {}
    for g in globs:
        for p in glob.glob(str(corpus / g)):
            pp = Path(p)
            if pp.is_file():
                seen.setdefault(pp.relative_to(corpus).as_posix(), pp)
    # NFC 경로 순(정체성 기준), 같은 NFC 경로가 둘이면 디스크 이름 순 — 하나도 버리지 않는다
    return [seen[k] for k in sorted(seen, key=lambda k: (rawfiles.nfc(k), k))]


def _path_sha(rel: str) -> str:
    return hashlib.sha256(nfc(rel).encode("utf-8")).hexdigest()


def pick(located: list[Path], corpus: Path, sample: dict[str, Any] | None) -> list[Path]:
    """§12.4 고르기 — NFC 상대경로의 sha256(UTF-8) 오름차순 앞 N 개(fraction 이면 ceil(p × 찾은 수), 최소 1).
    고른 파일은 찾은 순서(NFC 경로 순)대로 돌려준다 — 처리 순서·id 는 표본이 아닐 때와 같은 규칙."""
    if not sample:
        return list(located)
    order = sorted(located, key=lambda p: (_path_sha(p.relative_to(corpus).as_posix()), p.relative_to(corpus).as_posix()))
    n = int(sample["files"]) if "files" in sample else max(1, math.ceil(float(sample["fraction"]) * len(located)))
    keep = set(order[:n])
    return [p for p in located if p in keep]


def selected_inputs(params: Any, corpus: Path) -> tuple[list[Path], list[Path]]:
    """(찾은 파일, 이 실행이 등록할 파일). 표본이 아니면 둘이 같다."""
    located = resolve_inputs(corpus, params.inputs)
    return located, pick(located, corpus, params.sample)


def sample_measure(params: Any, corpus: Path, located: list[Path], picked: list[Path]) -> dict[str, Any] | None:
    """measure ingest.sample(§12.4) — 표본 실행이 아니면 None."""
    if not params.sample:
        return None
    bl = sum(p.stat().st_size for p in located)
    bs = sum(p.stat().st_size for p in picked)
    mode = "files" if "files" in params.sample else "fraction"
    return {"mode": mode, "value": params.sample[mode], "files_located": len(located), "bytes_located": bl,
            "files_sampled": len(picked), "bytes_sampled": bs, "byte_ratio": (bs / bl) if bl else 1.0}


def sidecar_paths(params: Any) -> list[str]:
    """정체성 입력이 되는 작은 보조 파일(§12.6) — join 색인·첨부 색인·split 색인·meta_index. corpus 기준 경로."""
    out = []
    if getattr(params, "join", None) is not None:
        out.append(params.join.index)
    if getattr(params, "attachments", None) is not None:
        out.append(params.attachments.index)
    if getattr(params, "split_index", None) is not None:
        out.append(params.split_index.path)
    if getattr(params, "meta_index", None) is not None:
        out.append(params.meta_index.path)
    return out


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def inventory(params: Any, corpus: Path, files: list[Path] | None = None) -> dict[str, Any]:
    """raw resolved_config 본문 source_inventory(§12.6) — 원천 바이트를 캐시 키에 넣는 대신 (NFC 경로, 크기) 목록의 digest.
    files = 이 실행이 등록할 텍스트 원천 파일(표본이면 고른 것). sidecars 는 전량 sha256."""
    if files is None:
        files = selected_inputs(params, corpus)[1]
    rows = sorted((rawfiles.rel_nfc(p, corpus), p.stat().st_size) for p in files)
    body = "".join(f"{p}\t{s}\n" for p, s in rows)
    side = []
    for rel in sidecar_paths(params):
        p = corpus / rel
        side.append({"path": rel, "sha256": file_sha256(p) if p.is_file() else None})
    return {"digest": "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest(), "files": len(rows),
            "bytes": sum(s for _, s in rows), "sidecars": side}


# ── split 색인(§12.6) ───────────────────────────────────────────────────────
SPLIT_INDEX_RECOVERY = (
    "원천 디렉터리의 `_intake/members.tsv`(반입 때 만든 파일 목록 — 파일마다 split 을 적은 표)가 sources.toml 의 "
    "`split_index.sha256` 과 다릅니다. 반입을 다시 했다면 반입 기록 문서(`docs/data/corpus-intake-*.md`)에 적힌 새 해시와 "
    "`sha256sum <그 파일>` 결과가 같은지 보고 sources.toml 의 값을 그 해시로 고칩니다. 반입을 다시 하지 않았는데 다르면 "
    "누가 파일을 고친 것이니 고치지 말고 관리자에게 알립니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다")


def read_split_index(params: Any, corpus: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """(키 → 정규화한 split, 문제 [(오류 이름, 사람 말)]). 키 = members.tsv key_column 값(NFC).
    문제: 파일 없음 → input_missing, sha256 다름 → split_index_changed, 열 없음·split_map 밖 값 → input_schema_mismatch."""
    si = params.split_index
    if si is None:
        return {}, []
    p = corpus / si.path
    if not p.is_file():
        return {}, [("input_missing", f"split_index.path 가 없다: {si.path} (corpus_dir {corpus} 아래)")]
    data = p.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != si.sha256:
        return {}, [("split_index_changed", f"{si.path} 의 sha256 {got} ≠ split_index.sha256 {si.sha256} — "
                                            + SPLIT_INDEX_RECOVERY)]
    rows = list(csv.reader(io.StringIO(data.decode("utf-8")), delimiter="\t"))
    rows = [r for r in rows if r and not r[0].startswith("#")]
    if not rows:
        return {}, [("input_schema_mismatch", f"{si.path} 가 비었다(머리 줄 없음)")]
    head = rows[0]
    need = [c for c in (si.key_column, si.split_column, si.subset_column) if c]
    miss = [c for c in need if c not in head]
    if miss:
        return {}, [("input_schema_mismatch", f"{si.path} 에 열 {miss} 가 없다 — 있는 열: {head}")]
    ki, sj = head.index(si.key_column), head.index(si.split_column)
    out: dict[str, str] = {}
    outside: dict[str, int] = {}
    for r in rows[1:]:
        if len(r) <= max(ki, sj):
            continue
        v = r[sj]
        if v not in si.split_map:
            outside[v] = outside.get(v, 0) + 1
            continue
        out[nfc(r[ki])] = si.split_map[v]
    if outside:
        return {}, [("input_schema_mismatch", f"{si.path} 의 {si.split_column} 값 {sorted(outside)} 가 split_index.split_map "
                                              f"{sorted(si.split_map)} 밖이다 — sources.toml 의 그 원천 항목 split_map 에 대응을 적는다")]
    return out, []


def split_for(rel: str, split_map: dict[str, str], params: Any) -> str | None:
    """원천 파일(corpus 기준 NFC 상대경로)의 split — members.tsv 키가 corpus 기준 경로면 그대로, 아니면 원천 디렉터리
    (`<원천 디렉터리>/_intake/members.tsv` 의 원천 디렉터리) 기준 경로로 맞춘다. 없으면 None(어댑터 규칙 그대로)."""
    rel = nfc(rel)
    if rel in split_map:
        return split_map[rel]
    base = Path(params.split_index.path).parent
    if base.name == "_intake":
        base = base.parent
    b = base.as_posix().rstrip("/") + "/"
    if rel.startswith(b):
        return split_map.get(rel[len(b):])
    return None
