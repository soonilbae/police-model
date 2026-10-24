# SPDX-License-Identifier: Apache-2.0
"""색인 `<output>/_registry/registry.db`(SQLite) — 파생물, 쓰는 주체는 `build` 하나(spine.md §5.10).

원천은 산출물 manifest(+measures)·`_retired/`·사건 장부·결정 장부·`_runs/*/*/status*.json` 이고, 다른 명령은 색인 없이도 동작한다.
「지우고 다시 만들면 같은 결과」: 만든 시각·호스트·절대경로를 넣지 않고(경로는 출력 루트 기준 상대), 비교는 SQLite 바이트가
아니라 `dump`(표 이름순·정렬 키순 정규 JSON 줄)로 한다.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from . import decisions, registry
from . import manifest as mf
from .errors import ArtifactError, Problem, ProblemsMixin
from .retire import RETIRED_DIR, RUNS_DIR
from .rights import effective

DB = "_registry/registry.db"
INDEX_RULES_VERSION = 1
LOCK = "_registry/.index.lock"
#: 표 → 열(정렬 키 = 열 순서). 바꾸면 INDEX_RULES_VERSION 을 올린다.
TABLES = {
    "meta": ("key", "value"),
    "artifacts": ("content_id", "tool", "name", "version", "id12", "type", "provenance_class", "derivation_key", "created",
                  "sample", "retired", "path"),
    "parents": ("child", "role", "parent"),
    "rights": ("content_id", "action", "level"),
    "measures": ("content_id", "name", "value_json"),
    "events": ("event_id", "ledger", "event", "content_id", "ts", "json"),
    "aliases": ("tool", "name", "alias", "scope", "content_id", "event_id"),
    "decisions": ("id", "kind", "date", "json"),
    "runs": ("stage", "run_id", "file", "state", "error_type", "outputs"),
}


class IndexBuildError(ProblemsMixin, ArtifactError):
    """색인을 만들지 못함(끝 코드 3, `index_failed`)."""


def _cj(obj: object) -> str:
    return mf.canonical_json(obj).decode("utf-8")


def _artifact_rows(out: Path, rows: dict[str, list[tuple]]) -> None:
    for retired, root in ((0, out), (1, out / RETIRED_DIR)):
        for mp in sorted(root.glob(f"[!_]*/[!_]*/[!_]*/{mf.MANIFEST_NAME}")):
            d = mp.parent
            m = mf.read_manifest(d) or {}
            cid = m["content_id"]
            rows["artifacts"].append((cid, d.parts[-3], d.parts[-2], m.get("version"), d.name, m.get("type"),
                                      m.get("provenance_class"), m.get("derivation_key"), m.get("created"),
                                      int(mf.is_sample_artifact(m, d)), retired, d.relative_to(out).as_posix()))
            rows["parents"] += [(cid, p["role"], p["content_id"]) for p in m.get("parents") or []]
            rows["rights"] += [(cid, a, lv) for a, lv in effective(m.get("rights")).items()]
            if (d / mf.MEASURES_NAME).is_file():
                ms = json.loads((d / mf.MEASURES_NAME).read_text(encoding="utf-8"))
                rows["measures"] += [(cid, k, _cj(v)) for k, v in ms.items()]


def _run_rows(out: Path) -> list[tuple]:
    rows = []
    for st in sorted((out / RUNS_DIR).glob("*/*/status*.json")):
        stage, run_id = st.parts[-3], st.parts[-2]
        doc = None
        with contextlib.suppress(OSError, ValueError):
            doc = json.loads(st.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            rows.append((stage, run_id, st.name, "unreadable", None, "{}"))
            continue
        outs = {k: "/".join(Path(v).parts[-3:]) for k, v in doc.items() if isinstance(v, str) and len(Path(v).parts) >= 3
                and len(Path(v).name) == mf.ID_DIR_LEN and all(c in "0123456789abcdef" for c in Path(v).name)}
        rows.append((stage, run_id, st.name, doc.get("state"), doc.get("error_type"), _cj(outs)))
    return rows


def _rows(out: Path, recipe_dir: Path) -> dict[str, list[tuple]]:
    rows: dict[str, list[tuple]] = {t: [] for t in TABLES}
    rows["meta"].append(("index_rules_version", str(INDEX_RULES_VERSION)))
    _artifact_rows(out, rows)
    for lg in registry.LEDGERS:
        rows["events"] += [(r["event_id"], lg, r["event"], r.get("content_id") or r.get("suite_content_id"), r.get("ts"), _cj(r))
                           for r in registry.read(out, lg)]
    rows["aliases"] = [tuple(a[c] for c in TABLES["aliases"]) for a in registry.aliases(out)]
    rows["decisions"] = [(d.id, d.kind, d.date, _cj(d.as_dict())) for d in decisions.load(recipe_dir)]
    rows["runs"] = _run_rows(out)
    return rows


def build(output_dir: Path, recipe_dir: Path) -> Path:
    """색인을 처음부터 다시 만든다(임시 파일 → `os.replace`, `.index.lock` 아래). 장부·결정 장부가 깨졌으면 그 오류를 그대로 올린다."""
    out = Path(output_dir)
    reg = out / DB
    reg.parent.mkdir(parents=True, exist_ok=True)
    with open(out / LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            rows = _rows(out, Path(recipe_dir))
        except (mf.ManifestError, OSError, ValueError, KeyError, TypeError) as e:
            raise IndexBuildError(Problem("index_failed", f"색인 원천을 읽지 못함 — {type(e).__name__}: {e}", str(out),
                                          "pmodel index")) from e
        tmp = reg.with_name(f".{reg.name}.tmp-{os.getpid()}")
        tmp.unlink(missing_ok=True)
        with contextlib.closing(sqlite3.connect(tmp)) as con:
            for t, cols in TABLES.items():
                con.execute(f"CREATE TABLE {t} ({', '.join(cols)})")
                con.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})", rows[t])
            con.commit()
        os.replace(tmp, reg)
        for tool, name in sorted({(a[0], a[1]) for a in rows["aliases"]}):
            registry.write_aliases(out, tool, name)
    return reg


def dump(db: Path) -> str:
    """표 이름순, 표마다 열 순서 정렬의 정규 JSON 줄 — 비교의 정본."""
    if not Path(db).is_file():
        raise IndexBuildError(Problem("index_failed", f"색인이 없음: {db}", str(db), "pmodel index"))
    with contextlib.closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True)) as con:
        lines = [_cj({"table": t, **dict(zip(TABLES[t], row, strict=True))}) for t in sorted(TABLES)
                 for row in con.execute(f"SELECT {', '.join(TABLES[t])} FROM {t} ORDER BY {', '.join(TABLES[t])}")]
    return "\n".join(lines) + "\n"


def digest(db: Path) -> str:
    return "sha256:" + hashlib.sha256(dump(db).encode("utf-8")).hexdigest()
