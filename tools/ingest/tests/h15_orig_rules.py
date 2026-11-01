# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 늦은 import, 한글 문장
"""원 스크립트(2026-10-15 선별 규칙)를 시험 기준으로 부르는 도우미(test-engineer, H15 — docs/tools/ingest.md §13.4 ⑤).

- `scripts/research/2026-10-15_doc_screen/lexicon.py`(meta_score·낱말 목록)와 `s4_relevance.py`(tier·CRIM_LAW)를 **읽기만** 해 부른다.
  s4_relevance 는 머리에서 pandas·numpy 를 import 하지만 tier() 는 `np.isnan` 만 쓰므로, 이 환경에 없을 때는 그 둘을
  최소 대역으로 넣고 불러온 뒤 sys.modules 를 되돌린다(원 스크립트는 고치지 않음).
- 메타데이터만의 등급 = H15 설계 근거 스크립트(scripts/research/2026-10-27_h15_meta_tier/meta_tier_recall.py)와 같은 조립:
  ft_dens = 「없음」(NaN), 첫 쪽 글로 바꾸기 없음.
- 주 분야 = domains JSON 의 최고 점수 키(같으면 앞) → taxonomy.yaml label, 비면 None.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
import types
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SCREEN = ROOT / "scripts/research/2026-10-15_doc_screen"


def corpus_dir() -> Path:
    """원천 corpus 자리 — env PMODEL_CORPUS, 없으면 pmodel.toml 의 corpus_dir(상대경로는 pmodel.toml 기준), 그것도 없으면 <repo>/corpus."""
    import os
    import tomllib

    if env := os.environ.get("PMODEL_CORPUS", "").strip():
        return Path(env).expanduser()
    cfg = ROOT / "pmodel.toml"
    if cfg.is_file():
        v = tomllib.loads(cfg.read_text(encoding="utf-8")).get("corpus_dir")
        if isinstance(v, str) and v.strip():
            p = Path(v).expanduser()
            return p if p.is_absolute() else (cfg.parent / p)
    return ROOT / "corpus"


TAXONOMY = corpus_dir() / "policecorpus/config/taxonomy.yaml"


def require_taxonomy() -> Path:
    """분류표(git 밖 원천 자료)가 없으면 이유를 적고 건너뜀(시험 안에서만 부름)."""
    if not TAXONOMY.is_file():
        import pytest

        pytest.skip(
            f"분류표 없음 — {TAXONOMY} (원천 corpus 가 있는 기계에서만 돎: pmodel.toml 의 corpus_dir)"
        )
    return TAXONOMY


#: 원 스크립트 경로(§13.4 ⑤) — 시험이 「원 스크립트가 있는가」를 볼 때 씀
ORIGINALS = (SCREEN / "lexicon.py", SCREEN / "s4_relevance.py")


def originals_present() -> bool:
    return all(p.is_file() for p in ORIGINALS)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@cache
def modules() -> tuple[Any, Any]:
    """(lexicon, s4_relevance) — 이름 충돌을 막으려 sys.modules 를 불러온 뒤 되돌림."""
    saved = {k: sys.modules.get(k) for k in ("lexicon", "numpy", "pandas")}
    try:
        lex = _load("lexicon", SCREEN / "lexicon.py")
        sys.modules["lexicon"] = lex  # s4_relevance 의 `import lexicon as L`
        for nm in ("numpy", "pandas"):
            try:
                __import__(nm)
            except ImportError:
                stub = types.ModuleType(nm)
                stub.nan = math.nan
                stub.isnan = math.isnan
                sys.modules[nm] = stub
        s4 = _load("h15_orig_s4_relevance", SCREEN / "s4_relevance.py")
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return lex, s4


@cache
def taxonomy_labels() -> dict[str, str]:
    """taxonomy.yaml domains.<키>.label — {키: 이름}(파일 순서)."""
    import yaml

    d = yaml.safe_load(require_taxonomy().read_text(encoding="utf-8"))
    return {k: v["label"] for k, v in d["domains"].items()}


def fields_from_record(
    title: str | None,
    journal: str | None,
    journal_tier: str | None,
    meta_json: str | None,
    domains_json: str | None,
) -> dict[str, Any]:
    """sqlite records 행 → 원 스크립트의 입력 칸(2026-10-15 s2_meta.py 와 같은 정규화 — None → '', keywords 목록은 ' ; ')."""
    m = json.loads(meta_json or "{}")
    kw = m.get("keywords") or []
    return {
        "title": title or "",
        "title_en": m.get("title_en") or "",
        "journal": journal or "",
        "journal_tier": journal_tier or "",
        "abstract": m.get("abstract") or "",
        "abstract_en": m.get("abstract_en") or "",
        "keywords": " ; ".join(kw) if isinstance(kw, list) else str(kw),
        "category": m.get("category") or "",
        "domains": domains_json or "{}",
    }


def meta_score(f: dict[str, Any]) -> tuple:
    lex, _ = modules()
    title = (f["title"] or "") + " " + (f["title_en"] or "")
    ab = (f["abstract"] or "") + " " + (f["abstract_en"] or "")
    return tuple(lex.meta_score(title, f["keywords"] or "", ab))


def tier(f: dict[str, Any]) -> tuple[str, str]:
    """메타데이터만의 (등급, 사유) — meta_tier_recall.py 의 조립 그대로."""
    _, s4 = modules()
    title = (f["title"] or "") + " " + (f["title_en"] or "")
    ab = (f["abstract"] or "") + " " + (f["abstract_en"] or "")
    pos, ns, ts, neg, nl, tl, hits = meta_score(f)
    crim = len(s4.CRIM_LAW.findall(title + " " + (f["keywords"] or "") + " " + ab))
    x = dict(
        f,
        pos=pos,
        nstrong=ns,
        tstrong=ts,
        neg=neg,
        nlaw=nl,
        tlaw=tl,
        hits=hits,
        crim_law=crim,
        ft_dens=math.nan,
    )
    t, why = s4.tier(x)
    return t, why


def primary_domain(domains_json: str | None) -> str | None:
    try:
        dm = json.loads(domains_json or "{}")
    except ValueError:
        dm = {}
    if not dm:
        return None
    return taxonomy_labels()[max(dm, key=dm.get)]


def convert(t: str, dom: str | None, cpt_tiers: list[str], c_domains: list[str]) -> bool:
    return t in cpt_tiers or (t == "C" and dom in c_domains)
