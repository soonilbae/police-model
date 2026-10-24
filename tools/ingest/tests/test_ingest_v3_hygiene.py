# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001
"""계약 판 3 의 상태·사본·위생 시험.

6. `--precheck-only` 는 status.json 을 만들거나 바꾸지 않음(ingest.md §2.5, 사용자 점검 N2)
7. logs/measures_meaning.json = tool.toml [measures] 줄 주석의 기계적 사본(§2.6, 감사 N6) — raw·text 같은 내용
8. network_required 없음(tool.toml·errors.py·소스), `-W error` 로 src 전 모듈 컴파일(SyntaxWarning 0), LICENSE Apache-2.0·.gitignore 허용
10. fixture 커밋 규칙(D2-0059 ③): 실제 원천 발췌와 그 기대 출력은 git 제외, 합성 생성기는 커밋 대상 — `git check-ignore` 로
"""

from __future__ import annotations

import json
import re
import shutil
import warnings

import ingest_golden_lib as G
import ingest_v3_lib as V
import pytest


def _ok(r):
    r = r["proc"] if isinstance(r, dict) else r
    assert r.returncode == 0, (
        f"register 종료코드 {r.returncode}\n--- stdout ---\n{r.stdout[-2500:]}\n--- stderr ---\n{r.stderr[-2500:]}"
    )


# ── 6. --precheck-only 와 status.json ─────────────────────────────────────────────


def _status_path(out, source):
    return out / "_runs" / "register" / source / "status.json"


def precheck_status_problems(out, corpus, bad_corpus, tmp_path, *, src=None) -> list[str]:
    probs = []
    r = G.run_register(corpus, out, tmp_path / "w0", extra=("--source", "law"), src=src)
    if r.returncode != 0:
        return [f"기준 실행 실패: {r.stderr[-600:]}"]
    sp = _status_path(out, "law")
    if not sp.is_file():
        return ["실제 실행 뒤 status.json 이 없음"]
    before = sp.read_bytes()
    st = json.loads(before)
    if st.get("error_type"):
        probs.append(f"성공 실행의 status.json 에 error_type: {st.get('error_type')!r}")
    r1 = G.run_register(
        corpus, out, tmp_path / "w1", extra=("--source", "law", "--precheck-only"), src=src
    )
    if r1.returncode != 0:
        probs.append(f"통과해야 할 --precheck-only 종료코드 {r1.returncode}")
    if sp.read_bytes() != before:
        probs.append("통과한 --precheck-only 가 completed status.json 을 바꿈")
    r2 = G.run_register(
        bad_corpus, out, tmp_path / "w2", extra=("--source", "law", "--precheck-only"), src=src
    )
    if r2.returncode != 2:
        probs.append(f"실패해야 할 --precheck-only 종료코드 {r2.returncode}(2 여야 함)")
    if sp.read_bytes() != before:
        probs.append(
            "실패한 --precheck-only 가 completed status.json 을 바꿈(마지막 실행 기록이 지워짐)"
        )
    fresh = tmp_path / "fresh_out"
    G.run_register(
        corpus, fresh, tmp_path / "w3", extra=("--source", "law", "--precheck-only"), src=src
    )
    if _status_path(fresh, "law").exists():
        probs.append("--precheck-only 가 status.json 을 새로 만듦")
    return probs


@pytest.fixture()
def bad_corpus(tmp_path, synth_corpus):
    return G.overlay_corpus(tmp_path / "bad", synth_corpus, drop=("lawcorpus/data/raw/*.json",))


def test_precheck_only_never_writes_status(tmp_path, synth_corpus, bad_corpus):
    probs = precheck_status_problems(tmp_path / "out", synth_corpus, bad_corpus, tmp_path)
    assert not probs, "\n".join(probs)


# ── 7. measures_meaning.json ─────────────────────────────────────────────────────


def test_measures_meaning_is_mechanical_copy(synth_base):
    _ok(synth_base)
    arts = G.find_artifacts(synth_base["out"])
    probs, copies = [], {}
    for name in sorted(arts):
        art = G.one(arts, name)
        p = art / "logs" / "measures_meaning.json"
        if not p.is_file():
            probs.append(f"{name}: logs/measures_meaning.json 없음")
            continue
        copies[name] = p.read_bytes()
        probs += [f"{name}: {x}" for x in V.measures_meaning_problems(json.loads(copies[name]))]
        if any(f["path"].startswith("logs/") for f in G.manifest(art)["files"]):
            probs.append(f"{name}: logs/ 가 content_id 대상(files[])에 들어감")
    if len(set(copies.values())) > 1:
        probs.append(
            f"산출물(쪽·원천)마다 사본 내용이 다름: {sorted(copies)}(쪽에 따라 내용을 바꾸지 않음)"
        )
    assert not probs, "\n".join(probs[:40])


def test_measures_meaning_has_no_handwritten_text(synth_base):
    """사본의 모든 문자열 값이 tool.toml 원문에 있음 — 이름별 주석·값 뜻 주석 밖의 손 문장(출처 안내 포함)도 두지 않음(§2.6)."""
    _ok(synth_base)
    art = G.one(G.find_artifacts(synth_base["out"]), "law-raw")
    doc = json.loads((art / "logs" / "measures_meaning.json").read_text(encoding="utf-8"))
    extra = V.handwritten_strings(doc)
    assert not extra, f"tool.toml 에 없는 문자열(손으로 쓴 설명): {extra}"


def test_negative_measures_meaning_checker():
    """검사기 음성 대조: tool.toml 주석에서 기계적으로 만든 사본은 통과, 뜻을 뒤바꾸거나 손으로 쓴 설명을 더하면 잡힘."""
    declared, head = V.declared_measure_comments()
    good = {"measures": dict(declared), "notes": head}
    assert not V.measures_meaning_problems(good), V.measures_meaning_problems(good)
    swapped = {
        "measures": {
            **declared,
            "ingest.raw_exclude_reason_counts": declared["ingest.exclude_reason_counts"],
        },
        "notes": head,
    }
    handwritten = {"measures": {**declared, "ingest.input_bytes": "손으로 쓴 설명"}, "notes": head}
    no_head = {"measures": dict(declared)}
    res = {
        k: V.measures_meaning_problems(v)
        for k, v in (("뒤바꿈", swapped), ("손 설명", handwritten), ("머리 주석 없음", no_head))
    }
    print("음성 대조(measures_meaning):", {k: v[:1] for k, v in res.items()})
    assert all(res.values()), res
    assert not V.handwritten_strings(good), V.handwritten_strings(good)
    hw = V.handwritten_strings({**good, "_note": "이 파일은 사본입니다"})
    print("음성 대조(손 문장 스캔):", hw)
    assert hw == ["이 파일은 사본입니다"]


# ── 8. network_required · SyntaxWarning · LICENSE ─────────────────────────────────


def test_network_required_removed():
    probs = []
    if "network_required" in V.tool_doc()["errors"]:
        probs.append("tool.toml [errors] 에 network_required")
    hits = [
        str(p.relative_to(G.ROOT))
        for p in (G.TOOL / "src").rglob("*.py")
        if "network_required" in p.read_text(encoding="utf-8")
    ]
    if hits:
        probs.append(f"소스에 network_required 가 남음: {hits}")
    import importlib

    errs = importlib.import_module("pmodel_ingest.errors").ERRORS
    if "network_required" in errs:
        probs.append("errors.py ERRORS 에 network_required")
    assert not probs, "\n".join(probs)


def _compile_problems(files) -> list[str]:
    probs = []
    for p in files:
        src = p.read_text(encoding="utf-8")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                compile(src, str(p), "exec")
            except (SyntaxError, SyntaxWarning) as e:
                probs.append(f"{p}: {type(e).__name__}: {e}")
    return probs


def test_src_compiles_without_syntax_warning():
    files = sorted((G.TOOL / "src").rglob("*.py"))
    assert len(files) >= 10, files
    probs = _compile_problems(files)
    assert not probs, "\n".join(probs)


def test_negative_syntax_warning_caught(tmp_path):
    p = tmp_path / "bad.py"
    p.write_text('X = "\\|"\n', encoding="utf-8")  # boxtable.py:10 의 v2 결함과 같은 모양
    probs = _compile_problems([p])
    print("음성 대조(SyntaxWarning):", probs)
    assert probs and "invalid escape" in probs[0]


def test_license_apache_and_not_ignored():
    lic = G.ROOT / "LICENSE"
    probs = []
    if not lic.is_file():
        probs.append("LICENSE 없음")
    else:
        t = lic.read_text(encoding="utf-8")
        if "Apache License" not in t or "Version 2.0, January 2004" not in t:
            probs.append("LICENSE 가 Apache-2.0 본문이 아님")
    gi = (G.ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    if "!/LICENSE" not in [ln.strip() for ln in gi]:
        probs.append(".gitignore 에 !/LICENSE 줄 없음")
    if V.git_check_ignored(["LICENSE"])["LICENSE"]:
        probs.append("git 이 LICENSE 를 무시함")
    import tomllib

    for pp in [
        G.ROOT / "pyproject.toml",
        *sorted(G.ROOT.glob("tools/*/pyproject.toml")),
        *sorted(G.ROOT.glob("packages/*/pyproject.toml")),
    ]:
        lic_decl = tomllib.loads(pp.read_text(encoding="utf-8")).get("project", {}).get("license")
        if lic_decl not in (None, "Apache-2.0"):
            probs.append(f"{pp.relative_to(G.ROOT)}: license = {lic_decl!r}")
    assert not probs, "\n".join(probs)


# ── 10. fixture 커밋 규칙 ──────────────────────────────────────────────────────

FX = "tools/ingest/tests/fixtures"
MUST_IGNORE = [  # 실제 원천 발췌·그 변형·그 기대 출력(손 도출 기대값을 담은 생성기 포함)
    f"{FX}/corpus/lawcorpus/data/raw/001431_149585.json",
    f"{FX}/corpus_synth/lawcorpus/data/raw/x.json",
    f"{FX}/expected/law.jsonl.gz",
    f"{FX}/expected/synth.jsonl.gz",
    f"{FX}/.corpus_stamp.json",
    f"{FX}/make_fixtures.py",
    "corpus/lawcorpus/data/raw/001431_149585.json",
    "output/ingest/law-text/x/manifest.json",
]
MUST_COMMIT = [  # 순수 합성 생성기(기대값 포함)와 시험 코드
    f"{FX}/make_synthetic.py",
    "tools/ingest/tests/ingest_v3_lib.py",
    "tools/ingest/tests/conftest.py",
    "tools/ingest/tests/fixtures/.gitignore",
]


def test_fixture_commit_rule_by_git_check_ignore():
    got = V.git_check_ignored(MUST_IGNORE + MUST_COMMIT)
    probs = [
        f"git 제외여야 함(실제 원천 발췌·그 기대 출력): {p}" for p in MUST_IGNORE if not got[p]
    ]
    probs += [f"커밋 대상이어야 함(합성 생성기·시험 코드): {p}" for p in MUST_COMMIT if got[p]]
    assert not probs, "\n".join(probs)


_PHRASE = re.compile(r"[가-힣][가-힣0-9·,() ]{14,}[가-힣]")


def _real_phrases(corpus) -> set[str]:
    """실제 원천 발췌 fixture 의 문자열 값에서 한글 구절(16자 이상)을 모음."""
    phrases: set[str] = set()

    def walk(o):
        if isinstance(o, str):
            for m in _PHRASE.finditer(o):
                phrases.add(m.group(0))
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for p in sorted(corpus.rglob("*.json")):
        walk(json.loads(p.read_text(encoding="utf-8")))
    for p in sorted(corpus.rglob("*.parquet")):
        import pyarrow.parquet as pq

        walk(pq.read_table(p).to_pylist())
    return phrases


def committable_files() -> list:
    """tools/ingest/tests 아래에서 git 이 무시하지 않는 파일(= 커밋하면 들어가는 것)."""
    import subprocess

    r = subprocess.run(
        [
            "git",
            "-C",
            str(G.ROOT),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "tools/ingest/tests",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return [G.ROOT / ln for ln in r.stdout.splitlines() if ln.strip()]


def test_committable_files_hold_no_real_source_text():
    """커밋 대상 파일에 실제 원천의 한글 구절(16자 이상)이 없음 — 「합성본만 커밋」의 기계 판정.
    실제 원천 발췌 fixture(git 제외)가 이 기계에 있을 때만 대조할 수 있다."""
    corpus = G.FIXTURES / "corpus"
    if not corpus.is_dir():
        pytest.skip("실제 원천 발췌 fixture 가 없는 기계 — 대조할 원천이 없음")
    phrases = _real_phrases(corpus)
    assert len(phrases) > 50, f"(시험 결함) 원천 구절이 너무 적음: {len(phrases)}"
    hits = {}
    for f in committable_files():
        if f.suffix not in (".py", ".toml", ".json", ".md", ".txt", ".jsonl", ".yaml", ".yml"):
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        found = [p for p in phrases if p in t]
        if found:
            hits[str(f.relative_to(G.ROOT))] = (len(found), found[0][:40])
    assert not hits, f"커밋 대상 파일에 실제 원천 구절: {hits}"


def test_negative_real_text_scan(tmp_path):
    """검사기 음성 대조: 실제 원천 구절을 담은 파일을 잡고, 합성 생성기는 통과시킨다."""
    corpus = G.FIXTURES / "corpus"
    if not corpus.is_dir():
        pytest.skip("실제 원천 발췌 fixture 없음")
    phrases = _real_phrases(corpus)
    sample = sorted(phrases)[len(phrases) // 2]
    leaked = f'X = "{sample}"\n'
    assert any(p in leaked for p in phrases)
    synth = (G.FIXTURES / "make_synthetic.py").read_text(encoding="utf-8")
    clash = [p for p in phrases if p in synth]
    print(
        "음성 대조(원천 구절 스캔): 심은 구절 잡힘 —", sample[:30], "/ 합성 생성기 충돌", len(clash)
    )
    assert not clash, f"합성 생성기에 실제 원천 구절: {clash[:3]}"


def test_synthetic_generator_is_deterministic(tmp_path):
    """합성 생성기 두 번 → 같은 바이트(골든 fixture 는 생성 스크립트가 정본)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_synthetic", G.FIXTURES / "make_synthetic.py"
    )
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    a, b = mk.build(tmp_path / "a"), mk.build(tmp_path / "b")
    assert G.tree_digest_of(a) == G.tree_digest_of(b)
    shutil.rmtree(tmp_path / "a")
