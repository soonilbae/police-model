# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력, 한글 문장
"""정적 시험(test-engineer, pdf2md 계약 판 1): S-imports(§3.3.5·§6.4) · spine 비의존(§6.4) · 도구 상수 값(§3 표)·config 값을
코드 상수로 두지 않음(§3.2 ★).

- mineru·docvortex·vllm·torch(·mineru_vl_utils) import 는 `engine/worker.py` 하나에만 — 그 밖의 도구 src 가 import 하면
  data-cpu 환경에서 import 만으로 실패하거나, 엔진 판과 다른 판을 조용히 씀.
- 도구 src 는 pmodel_core 를 import 하지 않는다(manifest·keyindex·partial 은 `_vendor/` 사본).
"""

from __future__ import annotations

import ast
import re
import shutil

import pdf2md_te_lib as L
import pytest
from pmodel_testing.static import forbidden_imports, imports_of

ENGINE_TOPS = ("mineru", "docvortex", "vllm", "torch", "mineru_vl_utils", "transformers")
WORKER = "engine/worker.py"


def engine_import_hits(src) -> list[str]:
    root = src / "pmodel_pdf2md"
    hits = []
    for py in sorted(root.rglob("*.py")):
        if "__pycache__" in py.parts:
            continue
        rel = py.relative_to(root).as_posix()
        for ln, mod in imports_of(py):
            if mod.split(".")[0] in ENGINE_TOPS and rel != WORKER:
                hits.append(f"{rel}:{ln}: import {mod}")
    return hits


def test_engine_imports_only_in_worker():
    """S-imports."""
    assert (L.SRC / "pmodel_pdf2md").is_dir(), "도구 src 가 없다(묶음 A·B 구현 전)"
    hits = engine_import_hits(L.SRC)
    assert not hits, "엔진 꾸러미 import 가 engine/worker.py 밖에 있다:\n" + "\n".join(hits)


def test_engine_imports_negative_control(tmp_path):
    """음성 대조: 사본의 merge.py 에 `import torch` 를 넣으면 같은 판정이 잡는다."""
    src = tmp_path / "src"
    shutil.copytree(L.SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    p = src / "pmodel_pdf2md/merge.py"
    p.write_text(
        p.read_text(encoding="utf-8") + "\n\ndef _x():\n    import torch  # noqa\n",
        encoding="utf-8",
    )
    hits = engine_import_hits(src)
    print("[음성 대조 S-imports] →", hits)
    assert any("merge.py" in h and "torch" in h for h in hits)


def test_tool_src_does_not_import_spine():
    hits = forbidden_imports(L.SRC, "pmodel_core")
    assert not hits, (
        "도구 src 가 spine(pmodel_core)을 import 한다(§6.4 — _vendor 사본을 씀):\n"
        + "\n".join(hits)
    )


def test_worker_exists_and_uses_parser_api_only():
    """§3.3.1: 파이썬 파서 API(MinerUParser)만 — `mineru` 명령(원격 통계)·MinerUApiParser·`mineru-kit parse`(기본 주소 원격)는 쓰지 않음.
    텍스트층 방식(txt)을 명시하고 auto 를 쓰지 않음(MinerU 4.0 의 인자 이름은 parse_mode — 계약 문언은 ocr_mode)."""
    eng = L.SRC / "pmodel_pdf2md/engine"
    w = eng / "worker.py"
    if not w.is_file():
        pytest.fail("engine/worker.py 가 없다(묶음 A 구현 전)")
    text = w.read_text(encoding="utf-8")
    assert "MinerUParser" in text
    assert re.search(r"(?:ocr|parse)_mode\s*=\s*[\"']txt[\"']", text), (
        "txt 방식 명시가 없다(§3.3.1)"
    )
    assert not re.search(r"(?:ocr|parse)_mode\s*=\s*[\"']auto[\"']", text), (
        "auto 방식(문서 판정에 따라 전체 OCR)"
    )
    bad = []
    for py in sorted(eng.glob("*.py")):
        t = py.read_text(encoding="utf-8")
        if "MinerUApiParser" in t:
            bad.append(f"{py.name}: MinerUApiParser")
        tree = ast.parse(t)
        for n in ast.walk(tree):
            if (
                isinstance(n, ast.List)
                and n.elts
                and all(isinstance(x, ast.Constant) for x in n.elts[:2])
            ):
                head = [x.value for x in n.elts[:2]]
                if head[0] in ("mineru", "mineru-kit") or head[:2] == ["mineru-kit", "parse"]:
                    bad.append(f"{py.name}:{n.lineno}: 명령 {head}")
            if isinstance(n, ast.Constant) and n.value == "parse":
                bad.append(f"{py.name}:{n.lineno}: 'parse' 하위 명령 글자")
    assert not bad, bad


def test_thresholds_not_hardcoded():
    """§3.2 ★: config convert.pdf_triage 문턱은 파라미터로만 — 같은 값을 이름 붙은 코드 상수로 두지 않음.
    (값이 우연히 같은 다른 상수가 있을 수 있어, 「문턱 이름 + 값」 꼴만 본다.)"""
    t = L.config_convert()["pdf_triage"]
    pats = {
        k: re.compile(rf"(?i)\b{k}\b\s*[:=]\s*{re.escape(str(v))}\b")
        for k, v in t.items()
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    }
    hits = []
    for py in sorted((L.SRC / "pmodel_pdf2md").rglob("*.py")):
        if "__pycache__" in py.parts:
            continue
        for n, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            for rx in pats.values():
                if rx.search(line) and "Field(" not in line:
                    hits.append(f"{py.name}:{n}: {line.strip()[:100]}")
    assert not hits, "config 문턱이 코드 상수로 있다:\n" + "\n".join(hits)


def test_contract_constants_match_doc():
    """§3 도구 상수 표 — 결과에 영향이 있는 고정값이 계약 값과 같다(바꾸면 contract_version 을 올려야 함)."""
    src = {p.stem: p.read_text(encoding="utf-8") for p in (L.SRC / "pmodel_pdf2md").glob("*.py")}
    want = {
        "merge": {"GAP_RATIO": "0.15"},
        "quality": {"LOW_OUTPUT_FRAC": "0.5", "MIN_HANGUL_WORDS": "30"},
    }
    bad = []
    for m, kv in want.items():
        for k, v in kv.items():
            if not re.search(rf"^{k}\s*=\s*{re.escape(v)}\b", src.get(m, ""), re.M):
                bad.append(f"{m}.{k} ≠ {v}")
    assert not bad, bad
    assert re.search(
        r"^CONTRACT_VERSION\s*=\s*3\b", src.get("params", ""), re.M
    )  # 계약 판 3(명령 digits 추가)
    import tomllib

    doc = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))
    assert doc["tool"]["contract_version"] == 3  # 계약 판 3(명령 digits 추가)


def test_vendored_partial_identical_and_negative(tmp_path):
    """판 1.3: `_vendor/partial.py`(부분 산출물·재개)도 spine 원본과 바이트 동일(머리 두 줄 + 원본) — vendor 대조 대상. 한 바이트를 바꾼 사본은 잡힘."""
    import shutil as sh

    from pmodel_testing import vendor

    assert "partial.py" in vendor.VENDORABLE, "vendor 대조 대상에 partial.py 가 없다"
    copy = L.SRC / "pmodel_pdf2md/_vendor/partial.py"
    assert vendor.check_vendored(copy, L.ROOT) == []
    root = tmp_path / "repo"
    v = root / "tools/x/src/x/_vendor"
    v.mkdir(parents=True)
    (root / "packages/pmodel-core/src/pmodel_core").mkdir(parents=True)
    for n in ("manifest.py", "partial.py"):
        sh.copy2(
            L.ROOT / "packages/pmodel-core/src/pmodel_core" / n,
            root / "packages/pmodel-core/src/pmodel_core" / n,
        )
    sh.copy2(L.SRC / "pmodel_pdf2md/_vendor/manifest.py", v / "manifest.py")
    data = copy.read_bytes()
    (v / "partial.py").write_bytes(data.replace(b"CLAIM_TIMEOUT_S", b"CLAIM_TIMEOUT_X", 1))
    probs = vendor.check_vendored(v / "partial.py", root)
    print("[음성 대조 vendor partial] →", probs)
    assert any("본문" in p for p in probs), probs
