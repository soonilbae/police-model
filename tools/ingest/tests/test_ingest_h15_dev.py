# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 제품 모듈은 늦게 import, print 는 음성 대조 증거, 한글 문장
"""ingest 계약 판 8 개발 시험 — 구현 상수가 정본과 같은가(test-engineer, H15 — docs/tools/ingest.md §13.4 ④⑤).

- `adapters/kci_meta.py` 의 `LANG_KCI` = §13.4 ④ 대응표(문서 표를 직접 읽음).
- `adapters/academic_rules.py` 의 `DOMAIN_LABELS` = `corpus/policecorpus/config/taxonomy.yaml` 의 label 14개.
- `academic_rules` 의 meta_score·tier·primary_domain = 원 스크립트(scripts/research/2026-10-15_doc_screen 의 lexicon.py·s4_relevance.py —
  본문 입력 없음) — 고정 fixture fixtures/h15/academic_rules_cases.json(생성기 gen_academic_cases.py, 1,500 행·사유 20가지)로.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import json
import re
import shutil
import sys
from pathlib import Path

import h15_orig_rules as O
import ingest_golden_lib as G
import pytest

H15 = G.FIXTURES / "h15"
DOC = G.ROOT / "docs/tools/ingest.md"


def _cases() -> dict:
    return json.loads((H15 / "academic_rules_cases.json").read_text(encoding="utf-8"))


def doc_lang_table(text: str) -> dict[str, str]:
    """§13.4 ④ 표 `| 한국어 | `ko` | 23,648 |` → {원천 값: 코드}. 빈 문자열·표 밖 값 행(코드 칸이 백틱 두 글자가 아님)은 뺌."""
    sec = text[text.index("### 13.4") : text.index("### 13.5")]
    start = sec.index("| `records.language`(KCI)")
    out = {}
    for ln in sec[start:].splitlines()[2:]:
        if not ln.startswith("|"):
            break
        cells = [c.strip() for c in ln.strip("|").split("|")]
        m = re.fullmatch(r"`([a-z]{2})`", cells[1])
        if m:
            out[cells[0]] = m.group(1)
    return out


def lang_problems(lang_kci: dict, table: dict[str, str]) -> list[str]:
    got = {k: v for k, v in lang_kci.items() if v}
    p = [f"{k}: 구현 {got.get(k)!r} ≠ 표 {v!r}" for k, v in table.items() if got.get(k) != v]
    p += [f"{k}: 표에 없는 값 {v!r}" for k, v in got.items() if k not in table]
    if lang_kci.get(""):
        p.append(f"빈 문자열이 {lang_kci['']!r} 로 대응됨(표: 키 없음)")
    return p


def _mod(name: str):
    return importlib.import_module(f"pmodel_ingest.adapters.{name}")


# ═══════════════════ LANG_KCI ═══════════════════
def test_doc_lang_table_parses():
    t = doc_lang_table(DOC.read_text(encoding="utf-8"))
    assert t == {
        "한국어": "ko",
        "영어": "en",
        "중국어": "zh",
        "일본어": "ja",
        "독일어": "de",
        "스페인어": "es",
        "아랍어": "ar",
    }, t


def test_lang_kci_matches_doc_table():
    lk = _mod("kci_meta").LANG_KCI
    assert not lang_problems(dict(lk), doc_lang_table(DOC.read_text(encoding="utf-8")))


def test_lang_negative_detects_drift():
    """음성 대조: 표에서 한 줄을 지우거나 코드를 바꾼 문서면 대조가 어긋남을 잡음."""
    text = DOC.read_text(encoding="utf-8")
    t = doc_lang_table(text)
    bad_doc = text.replace("| 아랍어 | `ar` |", "| 아랍어 | `xx` |")
    probs = lang_problems(t, doc_lang_table(bad_doc))
    print("LANG 음성[표 코드 바뀜] →", probs)
    assert probs
    probs2 = lang_problems({**t, "": "ko"}, t)
    print("LANG 음성[빈 문자열 → ko] →", probs2)
    assert probs2


# ═══════════════════ DOMAIN_LABELS ═══════════════════
def _labels_of(x) -> tuple[dict | None, list[str]]:
    if isinstance(x, dict):
        return dict(x), list(x.values())
    return None, list(x)


def test_domain_labels_match_taxonomy():
    tx = O.taxonomy_labels()
    assert len(tx) == 14
    keyed, labels = _labels_of(_mod("academic_rules").DOMAIN_LABELS)
    assert sorted(labels) == sorted(tx.values()), sorted(set(labels) ^ set(tx.values()))
    if keyed is not None:
        assert keyed == tx, {k: (keyed.get(k), v) for k, v in tx.items() if keyed.get(k) != v}


def test_domain_labels_negative(tmp_path):
    """음성 대조: taxonomy.yaml 의 label 하나를 바꾼 사본과 견주면 어긋남."""
    import yaml

    d = yaml.safe_load(O.TAXONOMY.read_text(encoding="utf-8"))
    d["domains"]["cybercrime"]["label"] = "사이버범죄"
    tx2 = {k: v["label"] for k, v in d["domains"].items()}
    _keyed, labels = _labels_of(O.taxonomy_labels())
    diff = sorted(set(labels) ^ set(tx2.values()))
    print("DOMAIN 음성[label 바뀜] →", diff)
    assert diff


def test_config_c_domains_are_labels():
    """config screening.academic.c_tier_include_domains 의 값이 taxonomy label 안(목록 밖이면 precheck param_invalid 가 될 값)."""
    import yaml

    c = yaml.safe_load((G.ROOT / "recipes/police/config.yaml").read_text(encoding="utf-8"))[
        "screening"
    ]["academic"]
    assert set(c["c_tier_include_domains"]) <= set(O.taxonomy_labels().values()), c[
        "c_tier_include_domains"
    ]
    assert set(c["cpt_tiers"]) <= {"A", "B", "C", "X"}


# ═══════════════════ academic_rules ↔ 원 스크립트 ═══════════════════
def _fields(c: dict) -> dict:
    return O.fields_from_record(
        c["title"], c["journal"], c["journal_tier"], c["meta"], c["domains"]
    )


def test_cases_fixture_is_current():
    """fixture 가 원 스크립트의 지금 결과와 같음(원 스크립트가 바뀌었거나 fixture 가 낡으면 실패 — 생성기를 다시 돌림)."""
    if not O.originals_present():
        pytest.skip("원 스크립트가 없는 기계(scripts/research 가 git 에 있으면 늘 있음)")
    d = _cases()
    bad = []
    for c in d["cases"]:
        f = _fields(c)
        t, why = O.tier(f)
        got = {
            "tier": t,
            "reason": why,
            "meta_score": list(O.meta_score(f)),
            "primary_domain": O.primary_domain(c["domains"]),
        }
        if got != c["expect"]:
            bad.append((c["case"], got, c["expect"]))
    assert not bad, bad[:3]
    assert len({c["expect"]["reason"] for c in d["cases"]}) >= 20, (
        "fixture 가 tier() 갈래를 충분히 밟지 않음"
    )


def product_eval(mod, c: dict) -> dict:
    """제품 academic_rules 로 한 행. meta_score 는 원 스크립트와 같은 입력 글로 직접, 등급은 어댑터가 쓰는 조립 그대로 —
    sqlite records 행 → score_row(행) → tier({**행, **점수})(kci_meta 의 길, §13.10 「tier(fields)」)."""
    f = _fields(c)
    title = f["title"] + " " + f["title_en"]
    ab = f["abstract"] + " " + f["abstract_en"]
    ms = list(mod.meta_score(title, f["keywords"], ab))
    row = {
        "title": c["title"],
        "journal": c["journal"],
        "journal_tier": c["journal_tier"],
        "meta": c["meta"],
        "domains": c["domains"],
    }
    tr = mod.tier({**row, **mod.score_row(row)}) if hasattr(mod, "score_row") else mod.tier(f)
    t, why = tr if isinstance(tr, tuple) else (tr, None)
    return {
        "tier": t,
        "reason": why,
        "meta_score": ms,
        "primary_domain": mod.primary_domain(c["domains"]),
    }


def compare(mod, cases: list[dict]) -> list[tuple]:
    bad = []
    for c in cases:
        got = product_eval(mod, c)
        exp = dict(c["expect"])
        if got["reason"] is None:
            exp["reason"] = None
        if got != exp:
            bad.append((c["case"], {k: (got[k], exp[k]) for k in exp if got[k] != exp[k]}))
    return bad


def test_academic_rules_match_original():
    mod = _mod("academic_rules")
    sig = inspect.signature(mod.tier)
    assert len(sig.parameters) >= 1, sig
    bad = compare(mod, _cases()["cases"])
    assert not bad, f"{len(bad)} 행 어긋남, 앞 3: {bad[:3]}"


def test_academic_rules_negative_mutated_weight(tmp_path):
    """음성 대조: 제품 academic_rules 사본의 낱말 가중치 하나(경찰 3 → 1)를 바꾸면 위 대조가 어긋남을 잡음(소스 트리는 그대로)."""
    src = Path(_mod("academic_rules").__file__)
    text = src.read_text(encoding="utf-8")
    pat = re.compile(r'\(r"경찰",\s*3\)')
    assert pat.search(text), (
        '제품 academic_rules 에 원 낱말 목록의 (r"경찰", 3) 항목이 없음 — 원 스크립트와 같은 꼴로 옮기지 않음'
    )
    pkg = tmp_path / "pmodel_ingest_mut"
    shutil.copytree(src.parent.parent, pkg)
    (pkg / "adapters" / src.name).write_text(
        pat.sub('(r"경찰", 1)', text, count=1), encoding="utf-8"
    )
    spec = importlib.util.spec_from_file_location(
        "pmodel_ingest_mut.adapters.academic_rules",
        pkg / "adapters" / src.name,
        submodule_search_locations=None,
    )
    sys.path.insert(0, str(tmp_path))
    try:
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        bad = compare(m, _cases()["cases"])
    finally:
        sys.path.remove(str(tmp_path))
        for k in [k for k in sys.modules if k.startswith("pmodel_ingest_mut")]:
            del sys.modules[k]
    print(f"academic_rules 음성[경찰 가중치 3→1] → 어긋난 행 {len(bad)}개, 예 {bad[:1]}")
    assert bad
