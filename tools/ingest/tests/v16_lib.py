# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장(지어낸 것)
"""ingest 계약 판 16(ingest.md §19, 묶음 B — json_qa_records·dialogue_records·mrc_paragraphs) 독립 시험 공통(test-engineer).

- 실행 경로: **레시피 사본**(`make_recipe` — 진짜 recipes/police 를 복사해 묶음 B run 이 주석이면 풀고, 이미 풀려 있으면 그대로 둠 = 멱등)에서
  `register --recipe <사본> --source <키> [--sample …]` 을 소켓 차단 subprocess 로. 진짜 레시피가 정리돼도 깨지지 않는다.
- 입력은 모두 **지어낸 글**(원천 문장 없음). 키·모양·파일 이름 규칙만 계약(§19.2·§11.6·§4.6)을 따른다. tool-builder 의 fixture(fixtures/v16_dev)는 쓰지 않는다
  (구현자의 가정이 시험에 그대로 들어가지 않도록 — 생성기와 기대값을 따로 둠).
- 기대값은 시험 파일 안에 손으로 적는다(제품 함수를 부르지 않음).
"""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from pathlib import Path
from typing import Any, NamedTuple

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import v9_lib as V
from pmodel_testing import artifacts as A

ROOT = G.ROOT
B_IDS = (
    "aihub_civil",
    "aihub_mrc151",
    "aihub_rag",
    "aihub_tech_multisession",
    "aihub_assembly",
    "aihub_civil_complaint",
    "aihub_summary_report",
    "aihub_knowledge_dialog",
    "aihub_national_archives",
)
LEAF = [
    ("FileInfo.filename", "filename"),
    ("multisessionInfo.multisessionID", "multisessionID"),
    ("instructions[].data[].instruction_id", "instruction_id"),
    ("Meta(Acqusition).doc_id", "doc_id"),
    ("Meta(Refine).passage_id", "passage_id"),
    ("labels[].label_id", "label_id"),
    ("data[].instruct_id", "instruct_id"),
    ('field = "info.id"', 'field = "id"'),
]


# ── 레시피 사본(멱등) ───────────────────────────────────────────────────────
def _uncomment(lines: list[str], rid: str) -> list[str]:
    i = next((n for n, ln in enumerate(lines) if re.match(rf"^      # - id: {rid}\b", ln)), None)
    if i is None:
        return lines
    j = i
    while (
        j < len(lines)
        and lines[j].startswith("      # ")
        and not (j > i and lines[j].startswith("      # - id:"))
    ):
        j += 1
    return lines[:i] + ["      " + ln[8:] for ln in lines[i:j]] + lines[j:]


def make_recipe(dst: Path) -> Path:
    """recipes/police 를 dst 에 복사(config.local.yaml·pilots·ledger 는 뺌)하고 묶음 B run 이 아직 주석이면 풀며, 모자란 배선만 채운다(이미 있으면 건드리지 않음)."""
    shutil.copytree(
        ROOT / "recipes" / "police",
        dst,
        ignore=shutil.ignore_patterns("config.local.yaml", "pilots", "ledger", "__pycache__"),
    )
    rp = dst / "recipe.yaml"
    lines = rp.read_text(encoding="utf-8").split("\n")
    for rid in B_IDS:
        lines = _uncomment(lines, rid)
    text = "\n".join(lines)

    def block(rid: str) -> str | None:
        m = re.search(rf"^      - id: {rid}\b.*?(?=^      (?:#|- id:)|\Z)", text, re.S | re.M)
        return m.group(0) if m else None

    civ, kd = block("aihub_civil_complaint"), block("aihub_knowledge_dialog")
    if civ and block("aihub_public_complaint") is None:
        text = text.replace(
            civ,
            civ
            + civ.replace("aihub_civil_complaint", "aihub_public_complaint").replace(
                "aihub-civil-complaint", "aihub-public-complaint"
            ),
            1,
        )
    if kd and block("aihub_empathy_dialog") is None:
        emp = "\n".join(
            ln
            for ln in kd.replace("aihub_knowledge_dialog", "aihub_empathy_dialog")
            .replace("aihub-knowledge-dialog", "aihub-empathy-dialog")
            .split("\n")
            if "reference_text:" not in ln
        )
        text = text.replace(kd, kd + emp, 1)
    for rid, stem in (
        ("aihub_knowledge_dialog", "aihub-knowledge-dialog"),
        ("aihub_empathy_dialog", "aihub-empathy-dialog"),
    ):
        b = block(rid)
        if (
            b and f"text: {stem}-text" not in b
        ):  # 대화 어댑터는 문서도 낸다 — 정적 역할 집합이라 text 출력이 있어야 함
            text = text.replace(
                b,
                b.replace(
                    f"          raw: {stem}-raw\n",
                    f"          raw: {stem}-raw\n          text: {stem}-text\n",
                ),
                1,
            )
    rp.write_text(text, encoding="utf-8")
    sp = dst / "sources.toml"
    s = sp.read_text(encoding="utf-8")
    for a, b in LEAF:
        s = s.replace(
            a if a.startswith("field") else f'field = "{a}"',
            b if b.startswith("field") else f'field = "{b}"',
        )
    sp.write_text(s, encoding="utf-8")
    return dst


def sources(recipe: Path) -> dict:
    return tomllib.loads((recipe / "sources.toml").read_text(encoding="utf-8"))


def location(recipe: Path, key: str) -> list[str]:
    return list(sources(recipe)[key]["location"])


def fill(glob: str, *stars: str) -> str:
    out = glob
    for s in stars:
        out = out.replace("*", s, 1)
    assert "*" not in out, (glob, stars)
    return out


# ── 입력 쓰기 ──────────────────────────────────────────────────────────────
def wj(p: Path, obj: Any, *, bom: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((("﻿" if bom else "") + json.dumps(obj, ensure_ascii=False)).encode("utf-8"))


def put(corpus: Path, files: dict[str, Any]) -> Path:
    """{corpus 기준 상대경로: JSON 객체 | ("raw", 글)} → corpus 에 씀."""
    for rel, spec in files.items():
        if isinstance(spec, tuple) and spec[0] == "raw":
            p = corpus / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(spec[1].encode("utf-8"))
        elif isinstance(spec, tuple) and spec[0] == "bom":
            wj(corpus / rel, spec[1], bom=True)
        else:
            wj(corpus / rel, spec)
    return corpus


# ── 실행 ──────────────────────────────────────────────────────────────────
class R(NamedTuple):
    key: str
    proc: Any
    out: Path
    arts: dict[str, Path]


def run(
    recipe: Path,
    key: str,
    corpus: Path,
    *,
    sample: str | None = None,
    extra: tuple[str, ...] = (),
    src: Path | None = None,
    tag: str = "",
    out: Path | None = None,
) -> R:
    out = out or (V.fresh_dir(f"v16o_{key}{tag}") / "out")
    args = ["--recipe", str(recipe), "--out", str(out), "--source", key]
    if sample:
        args += ["--sample", sample]
    proc = G.run_register(
        corpus,
        out,
        V.fresh_dir(f"v16w_{key}{tag}"),
        recipe=recipe,
        args=args,
        extra=extra,
        src=src or L.src_base(),
    )
    return R(key, proc, out, _arts(out, key) if proc.returncode == 0 else {})


def _arts(out: Path, key: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    res: dict[str, Path] = {}
    for k in ("raw", "text", "qa"):
        lst = a.get(f"{stem}-{k}", [])
        if len(lst) > 1:  # 같은 out 에 표본 실행이 함께 있으면 가장 나중 것
            lst = sorted(lst, key=lambda d: (d / "manifest.json").stat().st_mtime)[-1:]
        if lst:
            res[k] = lst[0]
    return res


def ok(r: R) -> R:
    assert r.proc.returncode == 0, (
        f"{r.key} 종료 {r.proc.returncode}\n{r.proc.stdout[-2500:]}\n{r.proc.stderr[-1800:]}"
    )
    return r


def text_of(r: R) -> str:
    return r.proc.stdout + r.proc.stderr


def recs(r: R) -> list[dict]:
    return A.read_records(r.arts["qa"])


def docs(r: R) -> list[dict]:
    return A.read_documents(r.arts["text"])


def raw_rows(r: R) -> list[dict]:
    return A.read_index(r.arts["raw"])


def by_item(r: R) -> dict[str, dict]:
    return {x["metadata"]["src_item_id"]: x for x in recs(r)}


def doc_by_id(r: R) -> dict[str, dict]:
    return {d["id"]: d for d in docs(r)}


def mq(r: R) -> dict:
    return G.measures(r.arts["qa"])


def mt(r: R) -> dict:
    return G.measures(r.arts["text"])


def mr(r: R) -> dict:
    return G.measures(r.arts["raw"])


def ledger(r: R, kind: str = "qa") -> dict:
    return G.measures(r.arts[kind])["ingest.ledger"]


def content_ids(r: R) -> dict[str, str]:
    return {k: G.manifest(v)["content_id"] for k, v in sorted(r.arts.items())}


# ── 승인된 전체 실행(잠금 통과) ──────────────────────────────────────────────
DECISION = "D2-0276"


def run_full(
    recipe: Path,
    key: str,
    corpus: Path,
    *,
    pre: str = "files:1,rows:1",
    extra: tuple[str, ...] = (),
    src: Path | None = None,
    tag: str = "",
    approve: bool = True,
) -> R:
    """표본 한 번(파일 하나·행 1 — 실질 전체가 아니게) → 그 raw id 로 config.local.yaml 에 승인 값 → 같은 out 에서 표본 없이 전체 실행. 돌려주는 R 은 전체 실행."""
    out = V.fresh_dir(f"v16f_{key}{tag}") / "out"
    s = run(recipe, key, corpus, sample=pre, out=out, src=src, tag=tag + "s")
    ok(s)
    if approve:
        rid = G.find_artifacts(out)[key.replace("_", "-") + "-raw"][0].name
        (recipe / "config.local.yaml").write_text(
            f"sources:\n  full_run_approval:\n    {key}: {DECISION}@{rid}\n", encoding="utf-8"
        )
    try:
        return run(recipe, key, corpus, extra=extra, out=out, src=src, tag=tag)
    finally:
        (recipe / "config.local.yaml").unlink(missing_ok=True)


def census_text(art: Path) -> str:
    """산출물의 logs/ 와 measures 파일 글 전부(census 안에 어떤 값이 셈되어 있는지 이름 모르고 찾을 때)."""
    parts = [p.read_text(encoding="utf-8") for p in sorted((art / "logs").glob("*")) if p.is_file()]
    name = G.manifest(art).get("measures") or "measures.json"
    parts.append((art / name).read_text(encoding="utf-8"))
    return "\n".join(parts)


def by_glob(r: R) -> dict:
    return G.measures(r.arts["raw"])["ingest.sample"]["by_glob"]
