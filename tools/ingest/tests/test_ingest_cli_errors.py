# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 표준 라이브러리 일부를 시험 안에서 늦게 import
"""CLI 오류 경로·상태 파일·판 장부 시험(되돌림 2회차 — tool.toml [errors]·status.json 규약, ingest.md §2.5, spine.md version 장부).

- status.json(`<out>/_runs/register/<source>/status.json`)의 error_type 은 tool.toml [errors] 의 이름(precheck 실패면 "precheck"
  + failures[].error 가 그 이름). 표 밖 이름 금지.
- 사용자 실수(없는 --recipe, postcheck 의 없는 --corpus-dir·--raw, pmodel.toml 의 모르는 키)는 traceback 이 아니라 한 줄 안내 + 종료코드.
- shim 은 sources.use 가 false 인 원천을 돌리지 않는다. precheck 는 같은 키 완성본이 있으면 「재사용」을 보고한다.
- 판 번호는 `_versions.jsonl` 장부로 매겨 지워진 판의 번호를 다른 내용에 다시 주지 않는다.
"""

from __future__ import annotations

import json
import os
import shutil
import stat

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A


def _no_traceback(r):
    msg = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in msg, (
        f"traceback 이 사용자에게 나감:\n{msg[-1500:]}"
    )
    return msg


def _shim(corpus, out, *extra, source="law"):
    args = [
        "register",
        "--recipe",
        str(G.ROOT / "recipes/police"),
        "--corpus-dir",
        str(corpus),
        "--out",
        str(out),
    ]
    if source:
        args += ["--source", source]
    return [*args, *extra]


def _error_names(st: dict) -> set[str]:
    if st.get("error_type") == "precheck":
        return {f.get("error") for f in st.get("failures", [])}
    return {st.get("error_type")}


# ── status.json error_type ────────────────────────────────────────────────────


def test_no_documents_status(tmp_path, fixture_corpus):
    """레코드 0 원천: 스키마는 맞지만 행이 0 인 판례 parquet → precheck 는 통과(열 목록이 맞음), 실행 뒤 문서 0 →
    종료코드 1, status.json error_type = no_documents, precedent-text 완성본 없음.
    (법령 디렉터리에 스텁만 둔 경우는 형식 탐침이 먼저 input_schema_mismatch 로 멈춤 — test_ingest_synth 가 본다.)"""
    import pyarrow.parquet as pq

    corpus = G.overlay_corpus(
        tmp_path / "corpus", fixture_corpus, drop=("lawcorpus/hf_joonhok/data/*.parquet",)
    )
    src = next((fixture_corpus / "lawcorpus/hf_joonhok/data").glob("*.parquet"))
    t = pq.read_table(src)
    pq.write_table(t.slice(0, 0), corpus / "lawcorpus/hf_joonhok/data" / src.name)
    r = G.run_cli(_shim(corpus, tmp_path / "out", source="precedent"), cwd=tmp_path)
    _no_traceback(r)
    st = G.status_json(tmp_path / "out", "precedent")
    assert r.returncode == 1, (
        f"종료코드 {r.returncode}(no_documents = 1)\n{(r.stdout + r.stderr)[-1200:]}"
    )
    assert st is not None and st.get("error_type") == "no_documents", f"status.json: {st}"
    assert "precedent-text" not in G.find_artifacts(tmp_path / "out")


def test_output_not_writable(tmp_path, fixture_corpus):
    out = tmp_path / "ro"
    out.mkdir()
    out.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        if os.access(out, os.W_OK):
            pytest.skip("root 등으로 읽기 전용 디렉터리에도 쓸 수 있음 — 시험 불가")
        r = G.run_cli(_shim(fixture_corpus, out), cwd=tmp_path)
        msg = _no_traceback(r)
        assert r.returncode == 2, f"종료코드 {r.returncode}(output_not_writable = 2)\n{msg[-1200:]}"
        assert "output_not_writable" in msg, msg[-1200:]
    finally:
        out.chmod(stat.S_IRWXU)


def test_param_invalid_status(tmp_path, fixture_corpus):
    """--params 에 모르는 키 → precheck(params.schema) 실패, 오류 이름 param_invalid, 종료코드 2."""
    p = G.params_for("law")
    p["bogus_key"] = 1
    pf = tmp_path / "params.json"
    pf.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    r = G.run_cli(
        [
            "register",
            "--params",
            str(pf),
            "--corpus-dir",
            str(fixture_corpus),
            "--out",
            str(tmp_path / "out"),
        ],
        cwd=tmp_path,
    )
    msg = _no_traceback(r)
    assert r.returncode == 2, f"종료코드 {r.returncode}\n{msg[-1200:]}"
    st = G.status_json(tmp_path / "out", "law")
    assert st is not None and "param_invalid" in _error_names(st), f"status.json: {st}"


def test_status_error_names_are_declared(tmp_path, fixture_corpus):
    """precheck 가 여러 항목에서 실패해도 status.json 의 오류 이름은 모두 tool.toml [errors] 안."""
    bad = G.overlay_corpus(tmp_path / "corpus", fixture_corpus, drop=("lawcorpus/data/raw/*.json",))
    r = G.run_cli(_shim(bad, tmp_path / "out"), cwd=tmp_path)
    _no_traceback(r)
    st = G.status_json(tmp_path / "out", "law")
    assert r.returncode == 2 and st is not None and st.get("error_type") == "precheck", (
        r.returncode,
        st,
    )
    names = _error_names(st)
    assert names and names <= G.declared_errors(), (
        f"선언 밖 오류 이름: {names - G.declared_errors()}"
    )
    assert "input_missing" in names, names


def test_precheck_only_keeps_failed_status(tmp_path, fixture_corpus):
    """계약 판 3(ingest.md §2.5, 사용자 점검 N2): --precheck-only 는 status.json 을 만들거나 바꾸지 않는다 — 실패한 실제 실행의
    기록은 그다음 점검이 통과해도 그대로(점검은 화면과 종료코드로만 알림). (옛 판의 「통과하면 status 를 새로 씀」 시험을 대체)"""
    bad = G.overlay_corpus(tmp_path / "bad", fixture_corpus, drop=("lawcorpus/data/raw/*.json",))
    out = tmp_path / "out"
    G.run_cli(_shim(bad, out), cwd=tmp_path)
    sp = out / "_runs/register/law/status.json"
    st0 = G.status_json(out, "law") or {}
    assert st0.get("error_type") and st0.get("failures"), (
        f"실패 뒤 status.json 에 실패가 없음: {st0}"
    )
    before = sp.read_bytes()
    r = G.run_cli(_shim(fixture_corpus, out, "--precheck-only"), cwd=tmp_path)
    _no_traceback(r)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1200:]
    assert sp.read_bytes() == before, (
        "통과한 --precheck-only 가 status.json 을 바꿈(계약 판 3: 쓰지 않음)"
    )


# ── traceback 금지 ───────────────────────────────────────────────────────────


def test_missing_recipe_is_one_line(tmp_path, fixture_corpus):
    r = G.run_cli(
        [
            "register",
            "--recipe",
            str(tmp_path / "nope"),
            "--corpus-dir",
            str(fixture_corpus),
            "--out",
            str(tmp_path / "out"),
            "--source",
            "law",
        ],
        cwd=tmp_path,
    )
    msg = _no_traceback(r)
    assert r.returncode == 2, f"종료코드 {r.returncode}\n{msg[-800:]}"


@pytest.mark.parametrize("bad", ["corpus", "raw"])
def test_postcheck_missing_paths_is_one_line(tmp_path, full_run, bad):
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-1500:]
    arts = G.find_artifacts(full_run["out"])
    args = ["postcheck", "--artifact", str(G.one(arts, "law-text"))]
    args += (
        ["--corpus-dir", str(tmp_path / "nope")]
        if bad == "corpus"
        else ["--raw", str(tmp_path / "nope")]
    )
    r = G.run_cli(args, cwd=tmp_path)
    msg = _no_traceback(r)
    assert r.returncode != 0, f"없는 {bad} 경로인데 종료코드 0\n{msg[-800:]}"


def test_pmodel_toml_unknown_key_rejected(tmp_path, fixture_corpus):
    (tmp_path / "pmodel.toml").write_text(
        f'corpus_dir = "{fixture_corpus}"\noutput_dir = "{tmp_path / "out"}"\ncorpus_dri = "x"\n',
        encoding="utf-8",
    )
    r = G.run_cli(
        ["register", "--recipe", str(G.ROOT / "recipes/police"), "--source", "law"],
        cwd=tmp_path,
        clean_env=True,
    )
    msg = _no_traceback(r)
    assert r.returncode == 2 and "paths_unknown" in msg and "corpus_dri" in msg, (
        f"{r.returncode}\n{msg[-1200:]}"
    )
    assert not G.find_artifacts(tmp_path / "out")


# ── shim·by-key·판 장부 ───────────────────────────────────────────────────────


def test_shim_skips_disabled_source(tmp_path, fixture_corpus):
    """config.local.yaml 에서 sources.use.admrul = false → --source 없이 돌려도 admrul 산출물 없음(recipe enabled_by)."""
    rec = tmp_path / "recipe"
    shutil.copytree(G.ROOT / "recipes/police", rec)
    # 계약 판 5 이후 QA run(회차 3·4b)·PDF run(판 8 — kci·police_*)도 켜져 있으므로, fixture 에 있는 law·precedent 만 남기고
    # 레시피의 나머지 run 은 모두 끔(목록을 고정하지 않고 recipe.yaml 의 enabled_by 에서 읽음 — run 이 늘어도 시험을 고치지 않게)
    import re

    keys = re.findall(
        r"^\s+enabled_by: sources\.use\.(\w+)\s*$",
        (G.ROOT / "recipes/police/recipe.yaml").read_text(encoding="utf-8"),
        re.M,
    )
    assert {"law", "precedent", "admrul"} <= set(keys), keys
    off = tuple(k for k in keys if k not in ("law", "precedent"))
    (rec / "config.local.yaml").write_text(
        "sources:\n  use:\n" + "".join(f"    {k}: false\n" for k in off), encoding="utf-8"
    )
    r = G.run_cli(
        [
            "register",
            "--recipe",
            str(rec),
            "--corpus-dir",
            str(fixture_corpus),
            "--out",
            str(tmp_path / "out"),
        ],
        cwd=tmp_path,
    )
    _no_traceback(r)
    arts = G.find_artifacts(tmp_path / "out")
    assert r.returncode == 0, (r.stdout + r.stderr)[-1200:]
    assert not any(n.startswith("admrul") for n in arts), f"꺼진 원천이 돌았다: {sorted(arts)}"
    assert {"law-text", "precedent-text"} <= set(arts), sorted(arts)


def test_precheck_reports_reuse(tmp_path, full_run):
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-1500:]
    before = G.find_artifacts(full_run["out"])
    r = G.run_cli(_shim(full_run["corpus"], full_run["out"], "--precheck-only"), cwd=tmp_path)
    msg = _no_traceback(r)
    assert r.returncode == 0, msg[-1200:]
    # 계약 판 3: --precheck-only 는 status.json 을 쓰지 않으므로 화면 출력으로만 알린다(ingest.md §2.5)
    assert any(k in msg for k in ("재사용", "by_key", "reuse")), (
        f"같은 키 완성본 재사용을 보고하지 않음:\n{msg[-1200:]}"
    )
    assert G.find_artifacts(full_run["out"]) == before


def test_version_ledger_never_reuses_number(tmp_path, fixture_corpus):
    """판 v1(내용 X) 을 지운 뒤 다른 내용 Y 를 같은 이름으로 내면 v2 — 지워진 판의 번호를 다시 주지 않음(spine.md version 장부)."""
    out = tmp_path / "out"
    r = G.run_cli(_shim(fixture_corpus, out), cwd=tmp_path)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    x = G.one(G.find_artifacts(out), "law-text")
    mx = G.manifest(x)
    assert mx["version"] == 1
    ledger = out / "ingest/law-text/_versions.jsonl"
    assert ledger.is_file(), "판 장부 _versions.jsonl 없음"
    shutil.rmtree(x)
    sub = G.overlay_corpus(
        tmp_path / "sub", fixture_corpus, drop=("lawcorpus/data/raw/006595_37067.json",)
    )
    r = G.run_cli(_shim(sub, out), cwd=tmp_path)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    y = G.one(G.find_artifacts(out), "law-text")
    my = G.manifest(y)
    assert my["content_id"] != mx["content_id"]
    assert my["version"] == 2, f"지워진 v1 번호를 다른 내용에 다시 줌: version={my['version']}"
    rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert [(r_["version"], r_["content_id"]) for r_ in rows] == [
        (1, mx["content_id"]),
        (2, my["content_id"]),
    ], rows
    assert A.read_documents(y), "Y 문서 없음"


def test_vendored_manifest_rules_version_at_least_3():
    """되돌림 2회차: 판 장부가 들어간 manifest 규칙 판(3) 이상 — 동일성 자체는 계약 시험(test_contract_vendor)이 본다."""
    import importlib

    vm = importlib.import_module("pmodel_ingest._vendor.manifest")
    assert vm.MANIFEST_RULES_VERSION >= 3, vm.MANIFEST_RULES_VERSION
