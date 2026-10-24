# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import(수집만으로 실패하지 않게)·음성 대조 출력 증거
"""SC-00 (docs/tools/spine.md §5.18.0·§5.18.7) — spine 정리 회차는 키를 바꾸지 않는다.

1. 골든: tiny 레시피(stub-a·stub-b)의 run_key·base_key·derivation_key·content_id 를 고정값(`tests/fixtures/sc00/expected_keys.json`,
   생성 = `gen_golden.py`, 이 회차 구현 전 코드로 뜸)과 대조. run_key 는 components 로 다시 셈해(in-process) 공식도 고정.
2. 사본·`manifest.py`·`keyindex.py` 무변경: sha256 고정(`frozen_sources.json`).
3. 실제 산출물(output/ingest·hwp2md·pdf2md·derive·pbench 등) 읽기 전용 대조: 내용 재해시 == 기록 content_id, params_hash ·
   resolved_config 해시 == 기록, derivation_key 를 기록 성분으로 다시 셈한 값 == manifest (소스 digest 가 그 뒤 도구 소스가 바뀌어
   달라진 산출물은 계산할 수 없어 건너뜀 — 건너뜀이 아니라 일치한 것이 최소 하나는 있어야 통과).
음성 대조: run_key 성분 하나를 더한 대역(in-process·하위 프로세스 둘) → 같은 단언이 골든과 달라 잡는다.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from pmodel_testing import smoke, spine_keys

FIX = Path(__file__).parent / "fixtures" / "sc00"
REPO = smoke.PKG.parents[1]
GOLDEN = json.loads((FIX / "expected_keys.json").read_text(encoding="utf-8"))
KEY_FIELDS = ("run_key", "base_key", "derivation_key", "content_id")


def key_diffs(actual: dict, golden: dict) -> list[str]:
    """골든의 모든 칸이 같은 값이어야 한다 — 빠진 칸도 차이(결측을 같음으로 세지 않는다)."""
    out = []
    for name, g in golden.items():
        a = actual.get(name)
        if a is None:
            out.append(f"{name}: 없음")
            continue
        for f in KEY_FIELDS:
            if f in g and a.get(f) != g[f]:
                out.append(f"{name}.{f}: {a.get(f)} ≠ 골든 {g[f]}")
    extra = sorted(set(actual) - set(golden))
    return out + [f"{n}: 골든에 없는 항목" for n in extra]


@pytest.fixture(scope="module")
def actual(tmp_path_factory) -> dict:
    return spine_keys.collect_keys(smoke.make_repo(tmp_path_factory.mktemp("sc00")))


def test_sc00_golden_keys_unchanged(actual):
    assert key_diffs(actual, GOLDEN) == []
    assert len([k for k in GOLDEN if k.startswith("stub-")]) == 5            # 산출물 5 개 모두 고정(결측 0 으로 세지 않음)
    assert len([k for k, v in GOLDEN.items() if "run_key" in v]) == 5        # make 4 + evaluate 1


def test_sc00_run_key_formula_from_components():
    from pmodel_core import recipe

    n = 0
    for name, g in GOLDEN.items():
        if "components" in g:
            assert recipe.run_key(g["components"]) == g["run_key"], name
            n += 1
    assert n >= 5


def test_sc00_manifest_and_keyindex_sources_untouched():
    assert spine_keys.frozen_sources(REPO) == json.loads((FIX / "frozen_sources.json").read_text(encoding="utf-8"))


# ── 음성 대조 ────────────────────────────────────────────────────────────

def test_sc00_negative_extra_run_key_component_caught_in_process():
    from pmodel_core import recipe

    g = GOLDEN["make/easy"]
    fake = {"make/easy": {**g, "run_key": recipe.run_key({**g["components"], "sample_from_config": "x.pilot"})}}
    d = key_diffs(fake, {"make/easy": g})
    print("음성 대조(in-process):", d)
    assert d and "make/easy.run_key" in d[0]


def test_sc00_negative_extra_component_in_subprocess_caught(tmp_path):
    """하위 프로세스의 spine 이 run_key 성분을 하나 더 넣는 대역(sitecustomize) → 골든 대조가 잡는다."""
    sc = tmp_path / "patch"
    sc.mkdir()
    (sc / "sitecustomize.py").write_text(
        "from pmodel_core import recipe\n"
        "_o = recipe.run_key\n"
        "recipe.run_key = lambda c: _o({**c, 'extra_component': 1})\n",
        encoding="utf-8",
    )
    root = smoke.make_repo(tmp_path, name="neg")
    pp = os.pathsep.join(filter(None, [str(sc), os.environ.get("PYTHONPATH")]))
    broken = spine_keys.collect_keys(root, extra_env={"PYTHONPATH": pp}, netblock=False)
    d = key_diffs(broken, GOLDEN)
    print("음성 대조(하위 프로세스):", d[:2])
    assert any(".run_key:" in x for x in d)


def test_sc00_negative_frozen_source_change_caught(tmp_path):
    """manifest.py 사본 하나에 주석 한 줄만 더한 저장소 사본 → 같은 비교가 어긋남을 잡는다."""
    import shutil

    want = json.loads((FIX / "frozen_sources.json").read_text(encoding="utf-8"))
    for rel in want:
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, dst)
    assert spine_keys.frozen_sources(tmp_path) == want            # 사본 자체는 같음
    victim = next(r for r in want if "/_vendor/manifest.py" in r)
    (tmp_path / victim).write_text((tmp_path / victim).read_text(encoding="utf-8") + "# x\n", encoding="utf-8")
    bad = {k for k, v in spine_keys.frozen_sources(tmp_path).items() if want[k] != v}
    print("음성 대조(사본 한 줄 변경):", bad)
    assert bad == {victim}


# ── 실제 산출물(읽기 전용) ───────────────────────────────────────────────

OUT = REPO / "output"
REAL = [
    "ingest/law-raw", "ingest/precedent-raw", "ingest/aihub-mrc016-raw", "ingest/aihub-news-mrc-raw",
    "hwp2md/admrul-hwp-md",
    "pdf2md/police-textbook-md", "pdf2md/police-manual-md",
    "derive/law-train", "derive/precedent-bench-candidates",
    "prep/law-clean", "pbench/suite-easy-v0", "eval/baseline-tiny-easy",
]


def _real_dirs(pat: str) -> list[Path]:
    return sorted(p.parent for p in OUT.glob(f"{pat}/*/manifest.json"))[:3]


def _seeds(body: dict) -> list:
    return [None, 0, body.get("seed")]


def _recompute_dk(d: Path, m: dict, body: dict, source_digest: str | None, seed) -> str:
    from pmodel_core import manifest as M

    p = m["producer"]
    return M.derivation_key(
        parents=m["parents"], params_hash=m["params_hash"],
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=p["tool"], tool_version=p["tool_version"], engine=p["engine"], engine_versions=p["engine_versions"],
        contract_version=m["contract_version"], source_digest=source_digest, image_digest=p["image_digest"],
        tokenizer_line=m["tokenizer_line"], chat_line=m["chat_line"], seed=seed,
    )


def check_real(d: Path, *, tamper: str | None = None) -> tuple[list[str], bool]:
    """(위반 줄, derivation_key 를 다시 셈해 맞춘 여부). `tamper` 는 음성 대조용 — 읽은 manifest 사본만 고친다."""
    from pmodel_core import manifest as M

    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if tamper == "params_hash":
        m["params_hash"] = "sha256:" + "0" * 64
    body = M.read_resolved_config(d / "resolved_config.yaml")["body"]
    bad = []
    if M.content_id(d) != m["content_id"]:
        bad.append("content_id 재해시 ≠ 기록")
    if M.params_hash(body["params"]) != m["params_hash"]:
        bad.append("params_hash ≠ 본문 params 해시")
    rc = next(f for f in m["files"] if f["path"] == "resolved_config.yaml")
    if "sha256:" + rc["sha256"] != M.resolved_config_sha256(body=body):
        bad.append("resolved_config sha256 ≠ 기록")
    tool = m["producer"]["tool"]
    base = REPO
    cands = [None, M.tree_digest([base / "tools" / tool / "src"], base)]
    matched = any(
        _recompute_dk(d, m, body, sd, sed) == m["derivation_key"] for sd in cands for sed in _seeds(body)
    )
    return bad, matched


@pytest.mark.skipif(not OUT.is_dir(), reason="output/ 없음(환경)")
@pytest.mark.parametrize("pat", REAL)
def test_sc00_real_artifact_keys_recompute(pat):
    dirs = _real_dirs(pat)
    if not dirs:
        pytest.skip(f"output/{pat} 없음")
    sized = [d for d in dirs if sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) < 3_000_000]
    if not sized:
        pytest.skip("읽기 전용 대조에는 큰 산출물(>3MB)")
    for d in sized:
        bad, _ = check_real(d)
        assert bad == [], f"{d}: {bad}"


@pytest.mark.skipif(not OUT.is_dir(), reason="output/ 없음(환경)")
def test_sc00_real_derivation_key_recomputed_for_some_in_each_family():
    """도구 소스가 그 뒤 바뀐 산출물은 키를 다시 셀 수 없다 — 그래도 ingest 에는 소스가 안 바뀐 산출물이 있어 일치가 있어야 한다."""
    hits = {}
    for pat in REAL:
        for d in _real_dirs(pat):
            if sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) >= 3_000_000:
                continue
            _, ok = check_real(d)
            hits.setdefault(pat.split("/")[0], []).append(ok)
    print("도구별 derivation_key 재계산 일치:", hits)
    assert any(hits.get("ingest", [])), "ingest 산출물 어느 것도 derivation_key 를 다시 셈해 맞추지 못함"
    assert any(any(v) for v in hits.values() if v is not hits.get("ingest")), hits


@pytest.mark.skipif(not OUT.is_dir(), reason="output/ 없음(환경)")
def test_sc00_negative_real_tampered_params_hash_caught():
    d = _real_dirs("ingest/law-raw")[0]
    bad, matched = check_real(d, tamper="params_hash")
    print("음성 대조(기록 params_hash 변조):", bad, matched)
    assert any("params_hash" in b for b in bad)
    assert not matched
