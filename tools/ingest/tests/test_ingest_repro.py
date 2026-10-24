# SPDX-License-Identifier: Apache-2.0
"""재현성·재개·precheck 시험(T-23·T-24, 설계 §2.4 ⑧, ingest.md §2.2·§3).

- 같은 입력을 **다른 출력 루트**에 두 번 → content_id·files[]·derivation_key 동일(created·host 제외). 소켓 차단 상태.
- 같은 루트에 다시 → 실행하지 않고 완성본을 돌려줌(by-key): 디렉터리·manifest 바이트 그대로.
- 레코드 집합을 바꿔도(부분 corpus) 남은 레코드의 문서 id·본문은 그대로(id 는 순번이 아니라 원천 키, §3).
- `--precheck-only` 는 산출물을 만들지 않음. precheck 실패는 한 번에 모아 보고하고 종료코드 2.
"""

from __future__ import annotations

import shutil

import ingest_golden_lib as G
from pmodel_testing import artifacts as A

VOLATILE = {"created", "host"}
#: 실행마다 다른 measures(시간·메모리 — files[] 밖이라 content_id 에 안 듦, 계약 판 7 §12.4)
TIMING = {"ingest.wall_seconds", "ingest.peak_rss_mb", "ingest.extrapolated_full"}


def _ident(art):
    m = G.manifest(art)
    return {
        "content_id": m["content_id"],
        "derivation_key": m["derivation_key"],
        "files": sorted((f["path"], f["size"], f["sha256"]) for f in m["files"]),
    }


def test_two_roots_same_content(tmp_path, full_run, fixture_corpus):
    r1 = full_run["proc"]
    assert r1.returncode == 0, r1.stderr[-2000:]
    r2 = G.run_register(fixture_corpus, tmp_path / "out2", tmp_path / "work2")
    assert r2.returncode == 0, r2.stderr[-2000:]
    a1, a2 = G.find_artifacts(full_run["out"]), G.find_artifacts(tmp_path / "out2")
    assert sorted(a1) == sorted(a2)
    diffs = []
    for name in sorted(a1):
        i1, i2 = _ident(G.one(a1, name)), _ident(G.one(a2, name))
        for k in i1:
            if i1[k] != i2[k]:
                diffs.append(f"{name}.{k}: {str(i1[k])[:80]} ≠ {str(i2[k])[:80]}")
        m1, m2 = G.manifest(G.one(a1, name)), G.manifest(G.one(a2, name))
        other = {k for k in set(m1) | set(m2) if k not in VOLATILE and m1.get(k) != m2.get(k)}
        if other:
            diffs.append(f"{name}: created·host 밖에서 다른 manifest 필드 {sorted(other)}")
        s1 = {k: v for k, v in G.measures(G.one(a1, name)).items() if k not in TIMING}
        s2 = {k: v for k, v in G.measures(G.one(a2, name)).items() if k not in TIMING}
        if s1 != s2:
            diffs.append(
                f"{name}: measures 가 다름 {[k for k in s1 if s1.get(k) != s2.get(k)][:5]}"
            )
    assert not diffs, "\n".join(diffs)


def test_rerun_same_root_is_noop(full_run, fixture_corpus):
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-2000:]
    before = {
        n: [
            (p, (p / "manifest.json").read_bytes(), (p / "manifest.json").stat().st_mtime_ns)
            for p in ps
        ]
        for n, ps in G.find_artifacts(full_run["out"]).items()
    }
    r = G.run_register(fixture_corpus, full_run["out"], full_run["work"])
    assert r.returncode == 0, r.stderr[-2000:]
    after = {
        n: [
            (p, (p / "manifest.json").read_bytes(), (p / "manifest.json").stat().st_mtime_ns)
            for p in ps
        ]
        for n, ps in G.find_artifacts(full_run["out"]).items()
    }
    assert before == after, "같은 명령 두 번째가 산출물을 새로 쓰거나 바꿨다(by-key 재사용이 아님)"
    tmp_dirs = [p for p in full_run["out"].rglob("_tmp-*") if p.is_dir()]
    assert not tmp_dirs, f"재실행이 _tmp 디렉터리를 남김: {tmp_dirs[:3]}"


def test_ids_independent_of_record_set(tmp_path, full_run, fixture_corpus):
    """법령 하나만 남긴 corpus → 그 법령의 문서 id·본문이 전체 실행과 같다(순번·위치 의존 없음)."""
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-2000:]
    sub = G.overlay_corpus(tmp_path / "corpus", fixture_corpus)
    for f in (sub / "lawcorpus/data/raw").glob("*.json"):
        if f.name != "001431_149585.json":
            f.unlink()
    r = G.run_register(sub, tmp_path / "out", tmp_path / "work")
    assert r.returncode == 0, r.stderr[-2000:]
    full = {
        d["id"]: d["text"]
        for d in A.read_documents(G.one(G.find_artifacts(full_run["out"]), "law-text"))
        if d["id"].startswith("law:0014312014010712209")
    }
    part = {
        d["id"]: d["text"]
        for d in A.read_documents(G.one(G.find_artifacts(tmp_path / "out"), "law-text"))
    }
    assert full and part == full, (sorted(full), sorted(part))


def test_precheck_only_writes_nothing(tmp_path, fixture_corpus):
    r = G.run_register(
        fixture_corpus, tmp_path / "out", tmp_path / "work", extra=("--precheck-only",)
    )
    assert r.returncode == 0, f"{r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    assert G.find_artifacts(tmp_path / "out") == {}, "--precheck-only 가 산출물을 만들었다"


def test_precheck_collects_all_problems(tmp_path, fixture_corpus):
    """빠진 입력 둘(판례 parquet·행정규칙 첨부 색인)을 한 번에 보고하고 종료코드 2, 산출물 없음(설계 §2.4)."""
    bad = G.overlay_corpus(
        tmp_path / "corpus",
        fixture_corpus,
        drop=("lawcorpus/hf_joonhok/data/*.parquet", "lawcorpus/admrul/files.jsonl"),
    )
    r = G.run_register(bad, tmp_path / "out", tmp_path / "work")
    msg = r.stdout + r.stderr
    assert r.returncode == 2, f"종료코드 {r.returncode}(precheck 실패는 2)\n{msg[-2000:]}"
    assert "hf_joonhok" in msg and "files.jsonl" in msg, (
        f"두 문제를 한 번에 보고하지 않음:\n{msg[-2000:]}"
    )
    arts = G.find_artifacts(tmp_path / "out")
    assert not any(n.startswith(("precedent", "admrul")) for n in arts), (
        f"precheck 실패 원천의 산출물이 생김: {sorted(arts)}"
    )


def test_text_rebuilt_over_existing_raw_matches(tmp_path, fixture_corpus, full_run):
    """text 완성본이 없어지고(manifest 없는 _tmp 디렉터리만 남음) raw 완성본만 있을 때: manifest 없는 디렉터리는 산출물로 보이지 않고,
    다시 돌리면 raw 를 parent 로 text 만 만들어 끊김 없이 돈 것과 같은 content_id(ingest.md §2.2 캐시 규칙).
    (끊기는 tmp 출력 루트의 _tmp-* 를 남겨 둔 채 manifest 를 지우는 방식으로 흉내 — 제품의 시험용 훅에 의존하지 않음)"""
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-2000:]
    out = tmp_path / "out"
    shutil.copytree(full_run["out"], out)
    for m in out.glob("ingest/*-text/*/manifest.json"):
        art = m.parent
        shutil.move(str(art), str(out / f"_tmp-interrupted-{art.parent.name}"))
        (out / f"_tmp-interrupted-{art.parent.name}" / "manifest.json").unlink()
    assert not any(n.endswith("-text") for n in G.find_artifacts(out)), (
        "manifest 없는 디렉터리가 산출물로 보임"
    )
    r = G.run_register(fixture_corpus, out, tmp_path / "work")
    assert r.returncode == 0, r.stderr[-2000:]
    a_full, a_res = G.find_artifacts(full_run["out"]), G.find_artifacts(out)
    for s in G.SOURCES:
        assert _ident(G.one(a_full, f"{s}-text")) == _ident(G.one(a_res, f"{s}-text")), s
