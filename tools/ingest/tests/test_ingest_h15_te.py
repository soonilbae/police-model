# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 제품 모듈은 시험 안에서 늦게 import, print 는 음성 대조 증거, 한글 문장
"""ingest 계약 판 8 — PDF 원천 등록 독립 시험 T1~T7(test-engineer, H15).

정본: docs/tools/ingest.md §13.9(시험 기준)·§13.2(경로 배정)·§13.3(police_pdf)·§13.4(kci_meta)·§13.5(raw_files)·§13.6(measure·검사·오류)·
§13.7(옛 산출물), 장부 D2-0236·D2-0237. 합성 원천 = fixtures/h15/make_h15.py(커밋), 기대 = fixtures/h15/expected_h15.json·
expected_v7_shards.json(생성기와 함께 커밋). 실행 길 = 레시피 사본 + `register --recipe … --source <키>`(운영 명령과 같음).
실데이터 corpus.sqlite 는 쓰지 않는다.

계약 문안 사이 어긋남(보고): §13.9 T5 는 「PDF 하나를 지우면 meta_record_missing」이지만 §13.4 ③ 은 「메타 행에 파일이 없는 것은 실패가
아니고 measure(rows_without_file)로만, PDF 에 짝 메타 행이 없으면 meta_record_missing」. 이 시험은 규칙 절(§13.4 ③)을 따른다.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path, PurePosixPath

import ingest_golden_lib as G
import ingest_h15_lib as H
import ingest_v3_lib as V3
import pytest

EXP = H.expected()
CONTRACT_NEW_PARAMS = ("meta_index", "academic_cpt_tiers", "academic_c_tier_domains")
V10_NEW_PARAMS = (
    "languages_allowed",
    "language_index",
    "language_script_subsets",
)  # 판 10(§15.2)·판 11(§16.4)·판 12(§17.5) — 옛 산출물에 없던 키가 null(판 12 는 빈 목록)로 해석되어 나타남


def _flat_diff(got: dict, want: dict, pre: str = "") -> dict:
    """중첩 dict 의 다른 잎만 {경로: (실제, 기대)} — 없는 키는 '<없음>'."""
    out = {}
    for k in sorted(set(got) | set(want)):
        g, w = got.get(k, "<없음>"), want.get(k, "<없음>")
        if isinstance(g, dict) and isinstance(w, dict):
            out.update(_flat_diff(g, w, f"{pre}{k}."))
        elif g != w:
            out[f"{pre}{k}"] = (g, w)
    return out


def _cnt(d: dict | None, k: str) -> int:
    """measure 의 개수 사전에서 k 의 값 — 사전 자체는 있어야 하고(None 이면 실패), 0 인 키는 빠져 있어도 됨."""
    assert isinstance(d, dict), f"개수 사전이 아님: {d!r}"
    v = d.get(k, 0)
    assert isinstance(v, int) and not isinstance(v, bool), (k, v)
    return v


# ═══════════════════ 준비 ═══════════════════
@pytest.fixture(scope="module")
def police(tmp_path_factory):
    base = tmp_path_factory.mktemp("h15_police")
    corpus = H.MK.build_police(base / "corpus")
    rec = H.recipe(base / "recipe")
    r = H.run(corpus, base, rec, *H.POLICE)
    return {"base": base, "corpus": corpus, "rec": rec, "proc": r, "out": base / "out"}


@pytest.fixture(scope="module")
def kci(tmp_path_factory):
    base = tmp_path_factory.mktemp("h15_kci")
    corpus = base / "corpus"
    rel, sha = H.MK.build_kci(corpus)
    rec = H.recipe(base / "recipe", sha=sha)
    r = H.run(corpus, base, rec, "kci")
    return {
        "base": base,
        "corpus": corpus,
        "rec": rec,
        "proc": r,
        "out": base / "out",
        "sha": sha,
        "rel": rel,
    }


def _police_arts(police):
    H.ok(police["proc"], "police 셋 등록")
    return H.arts(police["out"])


def _kci_art(kci):
    H.ok(kci["proc"], "kci 등록")
    a = H.arts(kci["out"])
    assert set(a) == {"kci-raw"}, sorted(a)
    return a["kci-raw"]


# ═══════════════════ T1 — police_pdf golden(§13.3) ═══════════════════
def test_t1_only_raw_artifacts(police):
    """raw 만 내는 어댑터: 산출물 = 원천마다 -raw 하나, text·qa 없음(§13.3 산출 행, tool.toml produces_* 밖)."""
    assert set(_police_arts(police)) == {
        "police-manual-raw",
        "police-textbook-raw",
        "police-investigation-textbook-raw",
    }


@pytest.mark.parametrize("source", H.POLICE)
def test_t1_police_rows_golden(police, source):
    """행 golden — route pdf2md, 스텁 response_stub·convert false, 나머지 convert true, 같은 바이트 dup_group, tier null,
    origin 에 lang·record_id 키 없음(§13.3 행·triage)."""
    a = _police_arts(police)[f"{source.replace('_', '-')}-raw"]
    got = H.rows(a)
    want = EXP["police"][source]
    assert [r["id"] for r in got] == [r["id"] for r in want]
    diffs = [
        (w["id"].rsplit("/", 1)[1], _flat_diff(g, w))
        for g, w in zip(got, want, strict=True)
        if g != w
    ]
    assert not diffs, diffs[:3]
    assert all("lang" not in r["origin"] and "record_id" not in r["origin"] for r in got)


@pytest.mark.parametrize("source", H.POLICE)
def test_t1_police_oracle_and_postcheck(police, source):
    a = _police_arts(police)[f"{source.replace('_', '-')}-raw"]
    assert H.oracle(a, police["corpus"], source) == {}
    assert H.product_postcheck(a, police["corpus"]) == []


def test_t1_police_measures_and_ledger(police):
    """§13.6 measure: route·convert 개수 값, 등급·짝 measure 는 null(재지 않음 ≠ 0). 장부: 파일 = 레코드, convert=false 는 제외가 아님(§13.3)."""
    a = _police_arts(police)["police-manual-raw"]
    m = G.measures(a)
    probs = []
    for k in (
        "ingest.route_counts",
        "ingest.convert_counts",
        "ingest.relevance_tier_meta_counts",
        "ingest.meta_join",
    ):
        if k not in m:
            probs.append(f"measure {k} 키 없음")
    assert not probs, probs
    assert _cnt(m["ingest.route_counts"], "pdf2md") == 5
    assert (
        _cnt(m["ingest.route_counts"], "hwp2md") == 0
        and _cnt(m["ingest.route_counts"], "null") == 0
    )
    assert (
        _cnt(m["ingest.convert_counts"], "true"),
        _cnt(m["ingest.convert_counts"], "false"),
    ) == (4, 1)
    assert _cnt(m["ingest.convert_counts"], "null") == 0
    assert m["ingest.relevance_tier_meta_counts"] is None, m["ingest.relevance_tier_meta_counts"]
    assert m["ingest.meta_join"] is None, m["ingest.meta_join"]
    led = m["ingest.ledger"]
    want = {
        "files_located": 5,
        "files_sampled_out": 0,
        "files_registered": 5,
        "files_excluded": {},
        "files_read": 5,
        "records_read": 5,
        "records_emitted": 4,
        "records_without_output": 0,
        "units_emitted": {},
    }
    got = {k: led.get(k) for k in want}
    assert got == want, got
    assert led["records_excluded"].get("response_stub") == 1
    assert sum(led["records_excluded"].values()) == 1, led["records_excluded"]


def test_t1_police_resolved_params(police):
    """§13.2: police_pdf 는 값을 주지 않으면 by_canonical_format 으로 해석하고 resolved_config 에 보임. 학술 파라미터는 값 없음."""
    p = H.resolved(_police_arts(police)["police-manual-raw"])
    assert (
        p["contract_version"] == _declared_cv()
    )  # 판 9 에서 선언이 9 로 올라감(test_tool_declares_contract_9 가 값을 고정)
    pp = p["params"]
    assert pp["adapter"] == "police_pdf" and pp["route_assignment"] == "by_canonical_format"
    assert pp["relevance_meta"] == "none"
    assert all(pp.get(k) is None for k in CONTRACT_NEW_PARAMS), {
        k: pp.get(k) for k in CONTRACT_NEW_PARAMS
    }


def test_t1_negative_postcheck_catches_route_rule(police, tmp_path):
    """음성 대조: 행을 고친 대역 — ① 스텁의 convert = true ② route = hwp2md ③ convert = null → 제품 postcheck ingest.route_rule 이 잡음."""
    a = _police_arts(police)["police-manual-raw"]
    cases = {
        "스텁 convert=true": lambda rs: [
            dict(r, triage={**r["triage"], "convert": True}) for r in rs
        ],
        "route=hwp2md": lambda rs: [
            dict(r, triage={**r["triage"], "route": "hwp2md"}) if i == 0 else r
            for i, r in enumerate(rs)
        ],
        "convert=null": lambda rs: [
            dict(r, triage={**r["triage"], "convert": None}) if i == 0 else r
            for i, r in enumerate(rs)
        ],
    }
    missed = []
    for name, fn in cases.items():
        c = H.copy_art(a, tmp_path / name)
        H.rewrite_rows(c, fn)
        probs = H.product_postcheck(c, police["corpus"])
        print(f"T1 음성[{name}] →", [p[:120] for p in probs][:3])
        if not any("ingest.route_rule" in p for p in probs):
            missed.append(name)
    assert not missed, f"ingest.route_rule 이 잡지 못함: {missed}"


# ═══════════════════ T2 — kci_meta golden(§13.4) ═══════════════════
def test_t2_kci_rows_golden(kci):
    """행마다 relevance_tier_meta·convert·origin.lang(빈 값·표 밖 값은 키 없음)·origin.record_id 가 golden 과 같음."""
    got = H.rows(_kci_art(kci))
    want = EXP["kci"]
    assert [r["id"] for r in got] == [r["id"] for r in want]
    diffs = [
        (w["id"].rsplit("/", 1)[1], _flat_diff(g, w))
        for g, w in zip(got, want, strict=True)
        if g != w
    ]
    assert not diffs, diffs[:3]


def test_t2_kci_oracle_and_postcheck(kci):
    a = _kci_art(kci)
    assert H.oracle(a, kci["corpus"], "kci") == {}
    assert H.product_postcheck(a, kci["corpus"]) == []


def test_t2_kci_measures(kci):
    """ingest.meta_join(lang_unmapped = {라틴어: 1}, 파일 없는 메타 행 1, 주 분야 없음 1)·등급 개수·route·convert(§13.6)."""
    m = G.measures(_kci_art(kci))
    mj = m.get("ingest.meta_join")
    assert isinstance(mj, dict), mj
    want = EXP["kci_meta_join"]
    probs = [
        f"{k}: {mj.get(k)!r} ≠ {v!r}"
        for k, v in want.items()
        if k not in ("lang",) and mj.get(k) != v
    ]
    lang = {k: v for k, v in (mj.get("lang") or {}).items() if v}
    if lang != want["lang"]:
        probs.append(f"lang {lang} ≠ {want['lang']}")
    assert not probs, probs
    tc = m.get("ingest.relevance_tier_meta_counts")
    for k, v in EXP["kci_tier_counts"].items():
        assert _cnt(tc, k) == v, (k, tc)
    assert _cnt(tc, "null") == 0
    assert _cnt(m["ingest.route_counts"], "pdf2md") == 6
    assert (
        _cnt(m["ingest.convert_counts"], "true"),
        _cnt(m["ingest.convert_counts"], "false"),
    ) == (4, 2)


def test_t2_kci_resolved_and_sidecar(kci):
    """§13.2: kci_meta 기본 해석 by_canonical_format·rules_v3, config 값이 파라미터로, meta_index 가 원천 항목에서, sidecar 에 sqlite(§13.4 ⑦)."""
    body = H.resolved(_kci_art(kci))
    p = body["params"]
    assert body["contract_version"] == _declared_cv()
    assert (p["route_assignment"], p["relevance_meta"]) == ("by_canonical_format", "rules_v3")
    assert p["academic_cpt_tiers"] == ["A", "B"] and p["academic_c_tier_domains"] == [H.CYBER]
    assert p["meta_index"] == {"path": kci["rel"], "sha256": kci["sha"], "source": "kci"}
    assert {"path": kci["rel"], "sha256": kci["sha"]} in body["source_inventory"]["sidecars"], body[
        "source_inventory"
    ]


def test_t2_deleted_row_not_converted(tmp_path):
    """§13.4 ⑤: records.deleted = 1 이면 등급은 그대로 두고 convert = false, meta_join.deleted 에 셈."""
    corpus = tmp_path / "corpus"
    _rel, sha = H.MK.build_kci(corpus, overrides={"A": {"deleted": 1}})
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci")
    H.ok(r, "deleted 행")
    a = H.arts(tmp_path / "out")["kci-raw"]
    row = next(
        x for x in H.rows(a) if x["origin"].get("record_id") == "kci:oai:kci.go.kr:ARTI/100001"
    )
    assert row["triage"]["relevance_tier_meta"] == "A" and row["triage"]["convert"] is False, row[
        "triage"
    ]
    assert G.measures(a)["ingest.meta_join"]["deleted"] == 1


# ═══════════════════ T3 — 변환하지 않을 논문이 새지 않음 ═══════════════════
def _pdf2md_lib():
    return H._load("pdf2md_te_lib_h15", G.ROOT / "tools/pdf2md/tests/pdf2md_te_lib.py")


def _pdf2md_from(art, out, corpus, base, tag):
    lib = _pdf2md_lib()
    man = G.manifest(art)
    raw = {
        "ref": f"art://ingest/{man['name']}@v{man['version']}",
        "content_id": man["content_id"],
        "path": f"<output>/{art.relative_to(out).as_posix()}",
    }
    run = lib.run_convert(
        base,
        lib.base_params(raw=raw, sample={"files": 50}),
        corpus=corpus,
        out=out,
        work=base / f"work_{tag}",
        tag=tag,
        out_name=f"kci-md-{tag}",
    )
    return run, lib


def test_t3_pdf2md_fake_sees_only_convert_true(kci, tmp_path):
    """T2 산출물 → pdf2md fake 엔진: md 레코드의 source_id 집합 = convert = true 행 집합(C 다른 분야·X 행 id 가 없음)."""
    a = _kci_art(kci)
    want = {r["id"] for r in H.rows(a) if r["triage"]["convert"] is True}
    out = tmp_path / "out"
    shutil.copytree(kci["out"], out)
    art = out / a.relative_to(kci["out"])
    run, lib = _pdf2md_from(art, out, kci["corpus"], tmp_path, "t3")
    assert run.rc == 0 and run.art is not None, str(run)
    got = set(lib.records(run.art))
    leaked = got - want
    assert not leaked and got == want, f"새어 든 행 {sorted(leaked)}, 빠진 행 {sorted(want - got)}"
    assert len(want) == 4


def test_t3_negative_all_convert_caught(kci, tmp_path):
    """음성 대조(대역): 행을 「모두 convert = true」로 바꾼 raw 는 ① 제품 postcheck ingest.relevance_recheck 가 잡고
    ② 그대로 pdf2md 에 넣으면 C 다른 분야·X 행이 md 에 새어 듦 — 위 T3 집합 대조가 그 누출을 잡을 수 있음을 보임."""
    a = _kci_art(kci)
    out = tmp_path / "out"
    shutil.copytree(kci["out"], out)
    art = out / a.relative_to(kci["out"])
    H.rewrite_rows(art, lambda rs: [dict(r, triage={**r["triage"], "convert": True}) for r in rs])
    probs = H.product_postcheck(art, kci["corpus"])
    print("T3 음성[모두 convert=true] postcheck →", [p[:140] for p in probs][:3])
    assert any("ingest.relevance_recheck" in p for p in probs), probs[:5]
    tier_bad = H.copy_art(a, tmp_path / "tier_bad")
    H.rewrite_rows(
        tier_bad,
        lambda rs: [dict(r, triage={**r["triage"], "relevance_tier_meta": "A"}) for r in rs],
    )
    probs2 = H.product_postcheck(tier_bad, kci["corpus"])
    print("T3 음성[모두 등급 A] postcheck →", [p[:140] for p in probs2][:3])
    assert any("ingest.relevance_recheck" in p for p in probs2), probs2[:5]
    run, lib = _pdf2md_from(art, out, kci["corpus"], tmp_path, "t3neg")
    if run.rc == 0 and run.art is not None:
        leaked = {i for i in lib.records(run.art)} - {
            r["id"] for r in EXP["kci"] if r["triage"]["convert"]
        }
        print("T3 음성[모두 convert=true → pdf2md] 새어 든 행 →", sorted(leaked))
        assert len(leaked) == 2, leaked
    else:
        print(
            "T3 음성: pdf2md 가 고친 대역 raw 를 받지 않음(manifest 와 내용 불일치 감지) →",
            run.codes(),
        )


def test_t3_negative_sha_mismatch_postcheck(tmp_path):
    """음성 대조: 메타 행 ft_sha256 이 PDF 바이트와 다르면 postcheck ingest.meta_sha256_match 로 실패 — 산출물(manifest) 없음(§13.4 ③)."""
    corpus = tmp_path / "corpus"
    _rel, sha = H.MK.build_kci(corpus, overrides={"B": {"ft_sha256": "f" * 64}})
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci")
    print(
        "T3 음성[ft_sha256 불일치] → 종료코드",
        r.returncode,
        [ln for ln in H.msg(r).splitlines() if "meta_sha256" in ln][:2],
    )
    assert r.returncode != 0, H.msg(r)[-1500:]
    assert "ingest.meta_sha256_match" in H.msg(r) or "meta_sha256_match" in json.dumps(
        G.status_json(tmp_path / "out", "kci") or {}
    )
    assert not G.find_artifacts(tmp_path / "out")


# ═══════════════════ T4 — config 값이 코드가 아니라 config 에서(§13.4 ⑤) ═══════════════════
def _kci_with_local(tmp_path, local: str):
    corpus = tmp_path / "corpus"
    _rel, sha = H.MK.build_kci(corpus)
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha, config_local=local), "kci")
    return r, tmp_path / "out"


def _conv(out) -> dict[str, bool]:
    a = H.arts(out)["kci-raw"]
    return {r["origin"]["record_id"].rsplit("/", 1)[1]: r["triage"]["convert"] for r in H.rows(a)}


def test_t4_c_domains_empty(tmp_path):
    r, out = _kci_with_local(tmp_path, H.academic_local(domains=[]))
    H.ok(r, "c_tier_include_domains = []")
    c = _conv(out)
    assert c["100003"] is False, c  # C(사이버)
    assert c["100001"] is True and c["100002"] is True, c
    p = H.resolved(H.arts(out)["kci-raw"])["params"]
    assert p["academic_c_tier_domains"] == []


def test_t4_cpt_tiers_a_only(tmp_path):
    r, out = _kci_with_local(tmp_path, H.academic_local(cpt=["A"]))
    H.ok(r, "cpt_tiers = [A]")
    c = _conv(out)
    assert c["100002"] is False, c  # B
    assert c["100001"] is True and c["100006"] is True and c["100003"] is True, c


@pytest.mark.parametrize(
    "local,why",
    [
        (H.academic_local(cpt=["Z"]), "cpt_tiers [Z]"),
        (H.academic_local(domains=["없는분야"]), "없는 분야 이름"),
    ],
)
def test_t4_negative_out_of_list_param_invalid(tmp_path, local, why):
    """음성 대조: 목록 밖 값(config 오타) → precheck param_invalid, 종료코드 2, 산출물 없음."""
    r, out = _kci_with_local(tmp_path, local)
    names = H.error_names(out, "kci", r)
    print(f"T4 음성[{why}] → 종료코드 {r.returncode}, 오류 {sorted(names)}")
    assert r.returncode == 2 and "param_invalid" in names, H.msg(r)[-1500:]
    assert not G.find_artifacts(out)


APPLICABILITY = [
    (
        "kci 에 academic_cpt_tiers 없음",
        lambda sha: H.kci_params(sha, academic_cpt_tiers=None),
        "param_not_applicable",
    ),
    (
        "kci 에 academic_c_tier_domains 없음",
        lambda sha: H.kci_params(sha, academic_c_tier_domains=None),
        "param_not_applicable",
    ),
    (
        "kci 에 route_assignment = none 명시",
        lambda sha: H.kci_params(sha, route_assignment="none"),
        "param_not_applicable",
    ),
    (
        "kci 에 relevance_meta = none 명시",
        lambda sha: H.kci_params(sha, relevance_meta="none"),
        "param_not_applicable",
    ),
    (
        "police_pdf 에 academic_cpt_tiers",
        lambda sha: H.police_params(academic_cpt_tiers=["A"]),
        "param_not_applicable",
    ),
    (
        "police_pdf 에 route_assignment = none 명시",
        lambda sha: H.police_params(route_assignment="none"),
        "param_not_applicable",
    ),
    (
        "police_pdf 에 meta_index",
        lambda sha: H.police_params(
            meta_index={"path": "x.sqlite", "sha256": sha, "source": "kci"}
        ),
        "param_not_applicable",
    ),
    (
        "law 에 by_canonical_format",
        lambda sha: {**G.params_for("law"), "route_assignment": "by_canonical_format"},
        "param_not_applicable",
    ),
    (
        "kci meta_index.source = doaj",
        lambda sha: H.kci_params(
            sha, meta_index={"path": H.MK.META_REL, "sha256": sha, "source": "doaj"}
        ),
        "param_value_not_implemented",
    ),
    (
        "kci academic_cpt_tiers [Z]",
        lambda sha: H.kci_params(sha, academic_cpt_tiers=["Z"]),
        "param_invalid",
    ),
]


@pytest.mark.parametrize("why,mk,err", APPLICABILITY, ids=[a[0] for a in APPLICABILITY])
def test_t4_applicability(tmp_path, why, mk, err):
    """§13.2·§13.4 ⑤·§13.6 params.adapter_applicability 확장 — 제품 precheck 가 오류 이름으로 거부."""
    corpus = tmp_path / "corpus"
    _rel, sha = H.MK.build_kci(corpus)
    H.MK.build_police(corpus)
    got = H.precheck_names(mk(sha), corpus, tmp_path / "out")
    print(f"T4 적용 가능성[{why}] →", got[:2])
    assert err in {n for n, _ in got}, got


# ═══════════════════ T5 — 같은 입력 = 같은 산출물, 원천이 바뀌면 멈춤 ═══════════════════
def _ident(art):
    m = G.manifest(art)
    return m["content_id"], sorted((f["path"], f["sha256"]) for f in m["files"])


@pytest.mark.parametrize("which", ["police", "kci"])
def test_t5_rerun_reuse_and_index_rebuild(which, police, kci, tmp_path):
    fx = police if which == "police" else kci
    srcs = H.POLICE if which == "police" else ("kci",)
    H.ok(fx["proc"], which)
    out = tmp_path / "out"
    shutil.copytree(fx["out"], out)
    before = {
        n: (_ident(a), (a / "manifest.json").stat().st_mtime_ns) for n, a in H.arts(out).items()
    }
    r2 = H.run(fx["corpus"], tmp_path, fx["rec"], *srcs, out=out)
    H.ok(r2, "두 번째")
    after = {
        n: (_ident(a), (a / "manifest.json").stat().st_mtime_ns) for n, a in H.arts(out).items()
    }
    assert after == before, "두 번째 실행이 산출물을 새로 쓰거나 바꿈(캐시 적중이 아님)"
    shutil.rmtree(out / "_index", ignore_errors=True)
    r3 = H.run(fx["corpus"], tmp_path, fx["rec"], *srcs, out=out)
    H.ok(r3, "_index 지운 뒤")
    assert {n: _ident(a) for n, a in H.arts(out).items()} == {n: v[0] for n, v in before.items()}
    r4 = H.run(fx["corpus"], tmp_path / "other", fx["rec"], *srcs)
    H.ok(r4, "다른 출력 루트")
    assert {n: _ident(a) for n, a in H.arts(tmp_path / "other/out").items()} == {
        n: v[0] for n, v in before.items()
    }


def test_t5_negative_sqlite_byte_changed(kci, tmp_path):
    """음성 대조: sqlite 한 바이트를 바꾸면(sources.toml 해시는 그대로) precheck meta_index_changed, 종료코드 2, 산출물 없음."""
    corpus = tmp_path / "corpus"
    shutil.copytree(kci["corpus"], corpus)
    db = corpus / kci["rel"]
    b = bytearray(db.read_bytes())
    b[-1] ^= 0x01
    db.write_bytes(bytes(b))
    r = H.run(corpus, tmp_path, kci["rec"], "kci")
    names = H.error_names(tmp_path / "out", "kci", r)
    print("T5 음성[sqlite 한 바이트] → 종료코드", r.returncode, sorted(names))
    assert r.returncode == 2 and "meta_index_changed" in names, H.msg(r)[-1500:]
    assert not G.find_artifacts(tmp_path / "out")


def test_t5_negative_wal_not_empty(kci, tmp_path):
    """§13.4 ②: `<sqlite>-wal` 이 0 B 가 아니면 같은 오류(쓰기 중인 데이터베이스)."""
    corpus = tmp_path / "corpus"
    shutil.copytree(kci["corpus"], corpus)
    (corpus / f"{kci['rel']}-wal").write_bytes(b"\x37\x7f\x06\x82" + b"\0" * 28)
    r = H.run(corpus, tmp_path, kci["rec"], "kci")
    names = H.error_names(tmp_path / "out", "kci", r)
    print("T5 음성[-wal 비지 않음] → 종료코드", r.returncode, sorted(names))
    assert r.returncode == 2 and "meta_index_changed" in names, H.msg(r)[-1500:]


def test_t5_negative_pdf_without_meta_row(kci, tmp_path):
    """음성 대조: 짝 메타 행이 없는 PDF 가 location 에 있으면 precheck meta_record_missing(목록에 그 파일), 종료코드 2(§13.4 ③)."""
    corpus = tmp_path / "corpus"
    shutil.copytree(kci["corpus"], corpus)
    stray = corpus / H.MK.KCI_PDF_DIR / "zz" / "oai_kci.go.kr_ARTI_999999.pdf"
    stray.parent.mkdir(parents=True)
    stray.write_bytes(H.MK.tiny_pdf("stray"))
    r = H.run(corpus, tmp_path, kci["rec"], "kci")
    names = H.error_names(tmp_path / "out", "kci", r)
    print("T5 음성[짝 없는 PDF] → 종료코드", r.returncode, sorted(names))
    assert r.returncode == 2 and "meta_record_missing" in names, H.msg(r)[-1500:]
    assert "ARTI_999999" in H.msg(r) + json.dumps(
        G.status_json(tmp_path / "out", "kci") or {}, ensure_ascii=False
    )
    assert not G.find_artifacts(tmp_path / "out")


def test_t5_pdf_deleted_counts_rows_without_file(kci, tmp_path):
    """§13.4 ③·§13.9 T5: PDF 를 지우면 그 메타 행은 「파일 없는 행」 — 실패가 아니고 rows_without_file 이 1 늘고(기준선 1 → 2) 행이 빠짐."""
    corpus = tmp_path / "corpus"
    shutil.copytree(kci["corpus"], corpus)
    gone = H.MK.kci_pdf_rel(H.MK.KCI_ROWS[1])
    (corpus / gone).unlink()
    r = H.run(corpus, tmp_path, kci["rec"], "kci")
    H.ok(r, "PDF 하나 지움")
    a = H.arts(tmp_path / "out")["kci-raw"]
    assert f"raw:{gone}" not in {x["id"] for x in H.rows(a)}
    mj = G.measures(a)["ingest.meta_join"]
    assert (mj["pdf_files"], mj["matched"], mj["rows_without_file"]) == (5, 5, 2), mj


def test_t5_negative_schema_mismatch(kci, tmp_path):
    """§13.4 ②: records 표에 필요한 열(ft_sha256)이 없으면 input_schema_mismatch."""
    corpus = tmp_path / "corpus"
    cols = tuple(c for c in H.MK.COLUMNS if c != "ft_sha256")
    _rel, sha = H.MK.build_kci(corpus, columns=cols)
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci")
    names = H.error_names(tmp_path / "out", "kci", r)
    print("T5 음성[ft_sha256 열 없음] → 종료코드", r.returncode, sorted(names))
    assert r.returncode == 2 and "input_schema_mismatch" in names, H.msg(r)[-1500:]


# ═══════════════════ T6 — 옛 원천 10개 레코드 불변(§13.7 ③) ═══════════════════
# 기대값 = 판 7 코드(커밋 0789c30)로 같은 합성 corpus·레시피 사본을 등록한 샤드 해시·resolved_config(gen_v7_shards.py).
def _gen():
    return H._load("gen_v7_shards", H.H15 / "gen_v7_shards.py")


def _v7_expected() -> dict:
    return json.loads((H.H15 / "expected_v7_shards.json").read_text(encoding="utf-8"))["artifacts"]


@pytest.fixture(scope="module")
def v8_old_sources(tmp_path_factory):
    base = tmp_path_factory.mktemp("h15_t6")
    gen = _gen()
    corpus = gen.build_corpus(base / "corpus")
    r = gen.register(corpus, base)
    return {
        "proc": r,
        "out": base / "out",
        "snap": gen.snapshot(base / "out") if r.returncode == 0 else None,
    }


def test_t6_expected_covers_ten_old_sources():
    """기대 파일이 §13.7 ③ 의 옛 원천 10개(법령·판례·행정규칙 + QA 7)를 덮고, QA 원천은 records/ 샤드까지 있음."""
    doc = json.loads((H.H15 / "expected_v7_shards.json").read_text(encoding="utf-8"))
    assert tuple(doc["sources"]) == _gen().SOURCES and len(doc["sources"]) == 10
    arts = doc["artifacts"]
    qa = [n for n in arts if n.endswith("-qa")]
    assert len(qa) == 7, sorted(qa)
    assert all(any(k.startswith("records/") for k in arts[n]["shards"]) for n in qa), {
        n: sorted(arts[n]["shards"]) for n in qa
    }


def _shard_diffs(got: dict, want: dict) -> dict:
    out = {}
    for n in sorted(set(got) | set(want)):
        g, w = got.get(n, {}).get("shards"), want.get(n, {}).get("shards")
        if g is None or w is None:
            out[n] = "산출물 없음(판 7·판 8 어느 한쪽)"
            continue
        d = {k: (g.get(k), w.get(k)) for k in sorted(set(g) | set(w)) if g.get(k) != w.get(k)}
        if d:
            out[n] = d
    return out


def test_t6_old_source_new_measures_null(v8_old_sources):
    """§13.6 null 규칙: route_assignment = none·relevance_meta = none·meta_index 없음인 옛 원천 raw 는 새 measure 넷이 null(0 이 아님)."""
    H.ok(v8_old_sources["proc"], "옛 원천 판 8 등록")
    bad = {}
    for n, a in H.arts(v8_old_sources["out"]).items():
        if not n.endswith("-raw"):
            continue
        m = G.measures(a)
        for k in (
            "ingest.route_counts",
            "ingest.convert_counts",
            "ingest.relevance_tier_meta_counts",
            "ingest.meta_join",
        ):
            if k not in m or m[k] is not None:
                bad[f"{n} {k}"] = m.get(k, "<키 없음>")
    assert not bad, bad


def test_t6_old_source_shards_unchanged(v8_old_sources):
    """판 8 코드로 옛 원천 10개 합성 corpus → index/·documents/·records/ 샤드 바이트 = 판 7 기대."""
    H.ok(v8_old_sources["proc"], "옛 원천 판 8 등록")
    diffs = _shard_diffs(v8_old_sources["snap"], _v7_expected())
    assert not diffs, diffs


def _resolved_diff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += _resolved_diff(
                a.get(k, "<없음>"), b.get(k, "<없음>"), f"{path}.{k}" if path else k
            )
        return out
    return [] if a == b else [(path, a, b)]


def _resolved_bad(got: dict, want: dict) -> list[str]:
    """§13.7 ③ 이 허용한 차이(contract_version 7 → 선언된 판(지금 9)·새 파라미터 키 값 null·parents_in_run) 밖의 차이."""
    bad = []
    for n, w in want.items():
        if n not in got:
            bad.append(f"{n}: 판 8 산출물 없음")
            continue
        for path, old, new in _resolved_diff(w["resolved_config"], got[n]["resolved_config"]):
            if path == "contract_version" and (old, new) == (7, _declared_cv()):
                continue
            if (
                path.startswith("params.")
                and path.split(".")[1] in (*CONTRACT_NEW_PARAMS, *V10_NEW_PARAMS)
                and old == "<없음>"
                and (new is None or (path == "params.language_script_subsets" and new == []))
            ):
                continue
            if path.startswith("parents_in_run."):
                continue
            # 판 11(§16.2): 캐시 키에서 빼는 파라미터에 full_run_approval 이 늘었다(params_hash 를 셈할 때 빼는 목록 — 산출물 정체와 무관)
            if (
                path == "params_hash_excludes"
                and isinstance(new, list)
                and isinstance(old, list)
                and [x for x in new if x not in old] == ["full_run_approval"]
                and [x for x in old if x not in new] == []
            ):
                continue
            bad.append(f"{n}: {path} {old!r} → {new!r}")
    return bad


def test_t6_resolved_config_diff_only_allowed(v8_old_sources):
    H.ok(v8_old_sources["proc"], "옛 원천 판 8 등록")
    bad = _resolved_bad(v8_old_sources["snap"], _v7_expected())
    assert not bad, bad


def _tamper_first_record(shard: Path) -> None:
    """zst 샤드 첫 레코드의 첫 문자열 값(키 정렬 순) 끝에 글자 하나를 더해 다시 씀 — 레코드 하나가 바뀐 판 8 출력을 흉내."""
    import zstandard

    lines = (
        zstandard.ZstdDecompressor().stream_reader(shard.read_bytes()).read().decode().splitlines()
    )
    rec = json.loads(lines[0])
    key = next(k for k in sorted(rec) if isinstance(rec[k], str))
    rec[key] += "x"
    lines[0] = json.dumps(rec, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    shard.write_bytes(
        zstandard.ZstdCompressor(level=3).compress(("\n".join(lines) + "\n").encode())
    )


@pytest.mark.parametrize(
    ("name", "shard_dir"),
    [
        ("law-raw", "index"),
        ("precedent-text", "documents"),
        ("aihub-mrc016-qa", "records"),
        ("aihub-trustbench-qa", "records"),
    ],
)
def test_t6_negative_tampered_record_caught(v8_old_sources, tmp_path, name, shard_dir):
    """음성 대조: 판 8 산출물 사본에서 레코드 하나를 실제로 바꾸면(제품 출력이 달라진 경우) 같은 대조 함수가 그 산출물·샤드를 잡음."""
    H.ok(v8_old_sources["proc"], "옛 원천 판 8 등록")
    out = tmp_path / "out"
    shutil.copytree(v8_old_sources["out"], out)
    art = H.arts(out)[name]
    shard = sorted((art / shard_dir).glob("*.zst"))[0]
    _tamper_first_record(shard)
    diffs = _shard_diffs(_gen().snapshot(out), _v7_expected())
    print(
        f"T6 음성[{name} {shard_dir}/ 레코드 하나 바꿈] →", {n: list(d) for n, d in diffs.items()}
    )
    assert set(diffs) == {name} and f"{shard_dir}/{shard.name}" in diffs[name], diffs


def test_t6_negative_resolved_param_changed_caught(v8_old_sources, tmp_path):
    """음성 대조: 옛 원천 resolved_config 의 파라미터 하나(id_fields)를 바꾼 사본은 허용 차이 밖으로 잡힘."""
    H.ok(v8_old_sources["proc"], "옛 원천 판 8 등록")
    out = tmp_path / "out"
    shutil.copytree(v8_old_sources["out"], out)
    art = H.arts(out)["aihub-115-qa"]
    p = art / "resolved_config.yaml"
    head, body = V3.read_resolved(art)
    body["params"]["id_fields"] = [*body["params"].get("id_fields", []), "tampered"]
    p.write_text(
        "\n".join(head)
        + "\n"
        + json.dumps(body, ensure_ascii=False, sort_keys=True, indent=1)
        + "\n",
        encoding="utf-8",
    )
    bad = _resolved_bad(_gen().snapshot(out), _v7_expected())
    print("T6 음성[resolved id_fields 바꿈] →", bad)
    assert any(b.startswith("aihub-115-qa: params.id_fields") for b in bad), bad


# ═══════════════════ T7 — sqlite 를 건드리지 않음(§13.4 ② immutable=1) ═══════════════════
@pytest.mark.parametrize(
    "readonly", [False, True], ids=["쓰기가능", "읽기전용(chmod a-w — 운영 잠금과 같음)"]
)
def test_t7_sqlite_untouched(tmp_path, readonly):
    corpus = tmp_path / "corpus"
    rel, sha = H.MK.build_kci(corpus)
    db = corpus / rel
    wal, shm = db.with_name(db.name + "-wal"), db.with_name(db.name + "-shm")
    os.utime(db, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    os.utime(wal, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    if readonly:
        for p in (db, wal):
            p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    before = {p.name: H.stat_of(p) for p in (db, wal, shm)}
    digest = hashlib.sha256(db.read_bytes()).hexdigest()
    try:
        r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci")
        H.ok(r, "T7 등록")
        after = {p.name: H.stat_of(p) for p in (db, wal, shm)}
        assert after == before, (
            f"sqlite 묶음 크기·mtime 이 바뀜(또는 -shm 이 생김): {before} → {after}"
        )
        assert not shm.exists() and not db.with_name(db.name + "-journal").exists()
        assert hashlib.sha256(db.read_bytes()).hexdigest() == digest
    finally:
        for p in (db, wal):
            if p.exists():
                p.chmod(p.stat().st_mode | stat.S_IWUSR)


def test_t7_negative_plain_open_creates_shm(tmp_path):
    """음성 대조: 시험이 잡는 방법이 실제로 잡힘 — WAL 모드 sqlite 를 `mode=ro` 만으로(immutable 없이) 열면 -shm 이 생겨 위 대조가 실패할 것."""
    import sqlite3

    db = tmp_path / "w.sqlite"
    con = sqlite3.connect(db)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t (x)")
    con.commit()
    con.close()
    shm = db.with_name(db.name + "-shm")
    assert not shm.exists()
    c2 = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    c2.execute("SELECT count(*) FROM t").fetchone()
    created = shm.exists()
    c2.close()
    print("T7 음성[mode=ro 만으로 열기] → -shm 생김", created)
    assert created
    shm.unlink(missing_ok=True)
    c3 = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
    c3.execute("SELECT count(*) FROM t").fetchone()
    c3.close()
    assert not shm.exists(), "immutable=1 인데도 -shm 이 생김"


def _declared_cv() -> int:
    import tomllib

    return tomllib.loads(
        (Path(__file__).resolve().parents[1] / "tool.toml").read_text(encoding="utf-8")
    )["tool"]["contract_version"]


def test_tool_declares_contract_at_least_9():
    """판 9(D2-0249) 이후: tool.toml contract_version ≥ 9 (판 10 = ingest.md §15). 판 8 산출물 시험은 _declared_cv 로 선언을 따라감."""
    assert _declared_cv() >= 9


# ═══════════════════ §13.4 ③ 상황별 결과 표 — 짝 검사 전수·rows_without_file 의 모집단·deleted 의 범위 ═══════════════════
# 음성 대조는 제품 소스 사본(`G.run_register(src=…)`)을 일부러 고쳐, 같은 판정 함수가 문제를 내는지 본다(소스 트리는 그대로).
def _mutant_src(tmp: Path, rel: str, old: str, new: str) -> Path:
    return _mutant_src_multi(tmp, [(rel, old, new)])


def _mutant_src_multi(tmp: Path, edits: list[tuple[str, str, str]]) -> Path:
    dst = tmp / "src_mutant"
    shutil.copytree(G.TOOL / "src", dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, old, new in edits:
        p = dst / rel
        text = p.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"변이 자리가 하나가 아님({text.count(old)}): {rel} — {old!r}"
        p.write_text(text.replace(old, new), encoding="utf-8")
    return dst


def _extra_row(n: int, rel_after_data: str, data: bytes, **over) -> tuple:
    d = {
        "id": f"kci:oai:kci.go.kr:ARTI/{n}",
        "source": "kci",
        "deleted": 0,
        "title": "합성 추가 논문",
        "journal": "합성",
        "year": "2024",
        "language": "한국어",
        "meta": H.MK._meta(),
        "domains": json.dumps({"policing": 1.0}),
        "journal_tier": "",
        "ft_status": "ok",
        "ft_path": H.MK.PREFIXES[n % 2] + rel_after_data,
        "ft_sha256": hashlib.sha256(data).hexdigest(),
        "selected": 1,
        **over,
    }
    return tuple(d[c] for c in H.MK.COLUMNS)


def _sample_order(corpus: Path, rels: list[str]) -> list[str]:
    """§12.4 고르기 순서를 시험이 따로 계산 — NFC 상대경로 sha256(UTF-8) 오름차순(제품 함수를 부르지 않음)."""
    import unicodedata

    return sorted(
        rels,
        key=lambda r: (hashlib.sha256(unicodedata.normalize("NFC", r).encode()).hexdigest(), r),
    )


def _kci_rels() -> list[str]:
    return [H.MK.kci_pdf_rel(r) for r in H.MK.KCI_ROWS]


# ── (1) 앞 200 개 뒤의 메타 없는 PDF 도 멈춤 ──
N_BEFORE = (
    250  # 짝 맞는 PDF 수 — 메타 없는 PDF 앞에 200 개를 넉넉히 넘게(제품의 어떤 상수도 읽지 않음)
)


@pytest.fixture(scope="module")
def big_kci(tmp_path_factory):
    base = tmp_path_factory.mktemp("h15_big")
    corpus = base / "corpus"
    H.MK.build_kci(corpus)
    rows = H.MK.kci_db_rows()
    for i in range(N_BEFORE):
        n = 200000 + i
        rel = f"{H.MK.KCI_PDF_DIR}/m{i % 10}/oai_kci.go.kr_ARTI_{n}.pdf"
        data = H.MK.tiny_pdf(f"extra {n}")
        (corpus / rel).parent.mkdir(parents=True, exist_ok=True)
        (corpus / rel).write_bytes(data)
        rows.append(_extra_row(n, rel.split("/data/", 1)[1], data))
    sha = H.MK.write_sqlite(corpus / H.MK.META_REL, rows)
    (corpus / f"{H.MK.META_REL}-wal").write_bytes(b"")
    orphan = f"{H.MK.KCI_PDF_DIR}/zz/oai_kci.go.kr_ARTI_999999.pdf"  # 경로 순으로 맨 뒤
    (corpus / orphan).parent.mkdir(parents=True)
    (corpus / orphan).write_bytes(H.MK.tiny_pdf("orphan"))
    rec = H.recipe(base / "recipe", sha=sha)
    return {"base": base, "corpus": corpus, "sha": sha, "rec": rec, "orphan": orphan}


def _orphan_problems(r, out: Path, orphan: str) -> list[str]:
    names = H.error_names(out, "kci", r)
    probs = []
    if r.returncode != 2 or "meta_record_missing" not in names:
        probs.append(
            f"종료코드 {r.returncode}·오류 {sorted(names)} — meta_record_missing(2) 이어야 함"
        )
    if PurePosixPath(orphan).name not in H.msg(r) + json.dumps(
        G.status_json(out, "kci") or {}, ensure_ascii=False
    ):
        probs.append("메시지·status 에 메타 없는 파일 이름이 없음")
    if G.find_artifacts(out):
        probs.append("산출물이 남음")
    return probs


def test_meta_record_missing_checks_all_pdfs(big_kci, tmp_path):
    """§13.4 ③ 표 5행: 등록할 PDF **전수** 의 짝을 봄 — 메타 없는 PDF 가 목록 201번째 이후여도 meta_record_missing(exit 2)."""
    total = len(_kci_rels()) + N_BEFORE + 1
    located = sorted(
        p.relative_to(big_kci["corpus"]).as_posix()
        for p in (big_kci["corpus"] / H.MK.KCI_PDF_DIR).rglob("*.pdf")
    )
    assert len(located) == total and located.index(big_kci["orphan"]) == total - 1 >= 200, (
        "fixture 전제"
    )
    r = H.run(big_kci["corpus"], tmp_path, big_kci["rec"], "kci")
    probs = _orphan_problems(r, tmp_path / "out", big_kci["orphan"])
    assert not probs, probs + [H.msg(r)[-1500:]]


def test_meta_record_missing_control_without_orphan(big_kci, tmp_path):
    """대조: 메타 없는 PDF 를 빼면 같은 256 개 원천은 짝 검사를 지남(위 실패가 개수·경로 모양 탓이 아님)."""
    corpus = tmp_path / "corpus"
    shutil.copytree(big_kci["corpus"], corpus)
    (corpus / big_kci["orphan"]).unlink()
    names = [
        e for e, _m in H.precheck_names(H.kci_params(big_kci["sha"]), corpus, tmp_path / "out")
    ]
    assert "meta_record_missing" not in names, names


@pytest.mark.parametrize("head", [200, 20])
def test_meta_record_missing_negative_head_only(big_kci, tmp_path, head):
    """음성 대조: 짝 검사가 앞 N 개만 보는 사본이면 위 판정이 문제를 냄(메타 없는 PDF 가 그 뒤라 지나감)."""
    src = _mutant_src(
        tmp_path,
        "pmodel_ingest/adapters/kci_meta.py",
        "for pdf_path in picked:",
        f"for pdf_path in picked[:{head}]:",
    )
    r = H.run(big_kci["corpus"], tmp_path, big_kci["rec"], "kci", src=src)
    probs = _orphan_problems(r, tmp_path / "out", big_kci["orphan"])
    print(f"음성[앞 {head} 개만 짝 검사] →", probs)
    assert probs


# ── (2) 표본 실행의 rows_without_file — 고르지 않은 파일의 메타 행은 「파일 없음」이 아님 ──
SAMPLE_N = 2


def _sample_join_problems(r, out: Path, corpus: Path) -> list[str]:
    """§13.4 ③ 「표본 실행」 문단·§13.6 셈의 범위: rows_without_file 만 고르기 전 목록과 대조(= 전체 실행 값 1 — 파일 없는 행 100007),
    나머지(pdf_files·matched·lang·lang_unmapped)는 고른 PDF 기준(§12.4 표본이 모집단 — 예외 목록은 원천 선언값 비율 대조뿐이고 비어 있음)."""
    if r.returncode != 0:
        return [f"표본 실행 종료코드 {r.returncode}"]
    arts = H.arts(out)
    assert len(arts) == 1, sorted(arts)
    a = next(iter(arts.values()))
    m = G.measures(a)
    mj = m["ingest.meta_join"]
    picked = set(_sample_order(corpus, _kci_rels())[:SAMPLE_N])
    by_rel = {H.MK.kci_pdf_rel(x): x for x in H.MK.KCI_ROWS}
    want_lang: dict[str, int] = {}
    want_unmapped: dict[str, int] = {}
    for rel in picked:
        x = by_rel[rel]
        if x["lang"]:
            want_lang[x["lang"]] = want_lang.get(x["lang"], 0) + 1
        elif x["language"]:
            want_unmapped[x["language"]] = want_unmapped.get(x["language"], 0) + 1
    full_rwf = H.expected()["kci_meta_join"]["rows_without_file"]
    probs = []
    if {x["path"] for x in H.rows(a)} != picked:
        probs.append(f"raw 행 ≠ 고른 파일 {sorted(picked)}")
    got = {
        k: mj.get(k) for k in ("pdf_files", "matched", "rows_without_file", "lang", "lang_unmapped")
    }
    want = {
        "pdf_files": SAMPLE_N,
        "matched": SAMPLE_N,
        "rows_without_file": full_rwf,
        "lang": want_lang,
        "lang_unmapped": want_unmapped,
    }
    for k in want:
        if got[k] != want[k]:
            probs.append(f"{k}: {got[k]!r} ≠ {want[k]!r}")
    return probs


def test_sample_rows_without_file_uses_unpicked_list(kci, tmp_path):
    """표본(files:2)에서 고르지 않은 4 개 PDF 의 메타 행은 rows_without_file 에 들지 않음 — 값은 전체 실행과 같은 1."""
    H.ok(kci["proc"], "kci 전체 등록")
    assert (
        G.measures(_kci_art(kci))["ingest.meta_join"]["rows_without_file"]
        == H.expected()["kci_meta_join"]["rows_without_file"]
    )
    r = H.run(kci["corpus"], tmp_path, kci["rec"], "kci", extra=("--sample", f"files:{SAMPLE_N}"))
    probs = _sample_join_problems(r, tmp_path / "out", kci["corpus"])
    assert not probs, probs + [H.msg(r)[-1500:]]


def test_sample_rows_without_file_negative_picked_list(kci, tmp_path):
    """음성 대조: rows_without_file 을 고른 목록과 대조하는 사본이면 고르지 않은 4 개가 「파일 없음」으로 세어져 잡힘."""
    src = _mutant_src(
        tmp_path, "pmodel_ingest/register.py", "for _lp in located:", "for _lp in files:"
    )
    r = H.run(
        kci["corpus"], tmp_path, kci["rec"], "kci", extra=("--sample", f"files:{SAMPLE_N}"), src=src
    )
    probs = _sample_join_problems(r, tmp_path / "out", kci["corpus"])
    print("음성[고른 목록과 대조] →", probs)
    assert probs


# ── (3) deleted — 짝 맞은 raw 행 중 deleted = 1 만(짝 없는 행의 deleted 는 세지 않음) ──
NO_FILE_ID = "kci:oai:kci.go.kr:ARTI/100007"


def _deleted_corpus(tmp: Path) -> tuple[Path, str]:
    """짝 맞은 행 A(파일 있음)와 파일 없는 행 100007 둘 다 deleted = 1."""
    corpus = tmp / "corpus"
    H.MK.build_kci(corpus)
    cols = H.MK.COLUMNS
    rows = []
    for t in H.MK.kci_db_rows(overrides={"A": {"deleted": 1}}):
        d = dict(zip(cols, t, strict=True))
        if d["id"] == NO_FILE_ID:
            d["deleted"] = 1
        rows.append(tuple(d[c] for c in cols))
    return corpus, H.MK.write_sqlite(corpus / H.MK.META_REL, rows)


def _a_excluded_n(corpus: Path) -> int:
    order = _sample_order(corpus, _kci_rels())
    n = order.index(H.MK.kci_pdf_rel(H.MK.KCI_ROWS[0]))  # A 앞까지만 고름
    assert n >= 1, "fixture 전제: A 가 고르기 순서 맨 앞이면 이 경우를 만들 수 없음"
    return n


def _deleted_problems(r, out: Path, want_deleted: int) -> list[str]:
    if r.returncode != 0:
        return [f"종료코드 {r.returncode}"]
    a = next(iter(H.arts(out).values()))
    mj = G.measures(a)["ingest.meta_join"]
    probs = []
    if mj["deleted"] != want_deleted:
        probs.append(f"deleted {mj['deleted']} ≠ {want_deleted}")
    if (
        mj["rows_without_file"] != 1
    ):  # 대상 행은 deleted 로 거르지 않음(§13.4 ③) — 파일 없는 100007 은 deleted 여도 여기만
        probs.append(f"rows_without_file {mj['rows_without_file']} ≠ 1")
    return probs


@pytest.mark.parametrize("mode", ["full", "sample_without_A"])
def test_deleted_counts_only_matched_rows(tmp_path, mode):
    """§13.6: deleted = 이 산출물의 raw 행이 된(표본이면 고른) PDF 의 짝 행 중 deleted = 1. 전체 1(A만), A 를 고르지 않은 표본 0."""
    corpus, sha = _deleted_corpus(tmp_path)
    extra = () if mode == "full" else ("--sample", f"files:{_a_excluded_n(corpus)}")
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci", extra=extra)
    probs = _deleted_problems(r, tmp_path / "out", 1 if mode == "full" else 0)
    assert not probs, probs + [H.msg(r)[-1500:]]


@pytest.mark.parametrize("mode", ["full", "sample_without_A"])
def test_deleted_negative_counts_all_target_rows(tmp_path, mode):
    """음성 대조: deleted 를 대상 행 전체(짝 없는 행 포함)에서 세는 사본이면 2 가 나와 잡힘."""
    corpus, sha = _deleted_corpus(tmp_path)
    extra = () if mode == "full" else ("--sample", f"files:{_a_excluded_n(corpus)}")
    src = _mutant_src(
        tmp_path,
        "pmodel_ingest/adapters/kci_meta.py",
        '"deleted": deleted_matched,',
        '"deleted": sum(1 for _r in ft_index.values() if _r.get("deleted") == 1),',
    )
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci", extra=extra, src=src)
    probs = _deleted_problems(r, tmp_path / "out", 1 if mode == "full" else 0)
    print(f"음성[대상 행 전체에서 셈·{mode}] →", probs)
    assert probs


# ── 감사 B1(docs/reviews/2026-10-27_h15_contract-audit.md): 짝 메타 없는 PDF 가 convert = true 로 남는 길 ──
KCI = "pmodel_ingest/adapters/kci_meta.py"
CHECKS = "pmodel_ingest/checks.py"
BYPASS_PRECHECK = (KCI, "for pdf_path in picked:", "for pdf_path in picked[:0]:")
#: 감사 전 동작으로 되돌림 — 어댑터는 짝 없는 행을 그대로 두고(assign_route 의 convert=True), postcheck 는 그 행을 건너뜀·matched 를 안 봄
OLD_FINISH = (KCI, 'e["triage"]["convert"] = False\n            continue', "continue")
OLD_RECHECK = (
    CHECKS,
    "if got_convert is not False:\n                        relev_bad.append(f\"{r['id']}: 짝 메타 없음인데",
    "if False:\n                        relev_bad.append(f\"{r['id']}: 짝 메타 없음인데",
)
OLD_MATCHED = (CHECKS, "and _matched != _pdf_files:", "and False:")


def _postcheck_with(src: Path, art: Path, corpus: Path) -> list[str]:
    """제품 postcheck_raw 를 주어진 소스(사본)로 별도 프로세스에서 — 음성 대조가 소스 트리·이 프로세스의 import 를 건드리지 않게."""
    import subprocess
    import sys

    code = (
        "import json,sys\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\n"
        "from pmodel_ingest import checks\nfrom pmodel_ingest.params import RegisterParams\n"
        "art=Path(sys.argv[2]); lines=(art/'resolved_config.yaml').read_text(encoding='utf-8').splitlines()\n"
        "body=json.loads('\\n'.join(l for l in lines if not l.startswith('#')))\n"
        "ph=json.loads((art/'manifest.json').read_text(encoding='utf-8')).get('params_hash')\n"
        "rp=RegisterParams.model_validate(body['params'])\n"
        "print(json.dumps([str(x) for x in checks.postcheck_raw(art, params=rp, corpus=Path(sys.argv[3]), expected_params_hash=ph)]))\n"
    )
    r = subprocess.run(
        [sys.executable, "-c", code, str(src), str(art), str(corpus)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _b1_leaked(out: Path, orphan: str) -> list[dict]:
    arts = H.arts(out)
    if "kci-raw" not in arts:
        return []
    return [
        x
        for x in H.rows(arts["kci-raw"])
        if x["path"] == orphan and x["triage"].get("convert") is True
    ]


def test_b1_precheck_bypassed_orphan_not_silently_converted(big_kci, tmp_path):
    """precheck 짝 검사를 건너뛴 사본(경로 계산이 갈라지거나 표본·재개가 우회한 경우를 흉내)으로도, 짝 없는 PDF 가
    convert = true 인 완성 산출물이 나오면 안 됨 — 어댑터가 convert 를 내리든(감사 고칠 것 ①) postcheck 가 멈추든(②③)."""
    src = _mutant_src_multi(tmp_path, [BYPASS_PRECHECK])
    r = H.run(big_kci["corpus"], tmp_path, big_kci["rec"], "kci", src=src)
    leaked = _b1_leaked(tmp_path / "out", big_kci["orphan"])
    print("B1[precheck 우회] → 종료코드", r.returncode, "새어 나간 행", len(leaked))
    assert not leaked, (
        f"짝 없는 PDF 가 convert=true 로 완성 산출물에 들어감(종료코드 {r.returncode})"
    )


@pytest.mark.parametrize(
    ("why", "edits"),
    [
        ("감사 전 동작(어댑터·postcheck 셋 다 되돌림)", [OLD_FINISH, OLD_RECHECK, OLD_MATCHED]),
    ],
)
def test_b1_negative_old_behaviour_leaks(big_kci, tmp_path, why, edits):
    """음성 대조: 감사 전 동작으로 되돌린 사본 + precheck 우회 → 위 시험의 판정이 새어 나간 행을 잡음."""
    src = _mutant_src_multi(tmp_path, [BYPASS_PRECHECK, *edits])
    r = H.run(big_kci["corpus"], tmp_path, big_kci["rec"], "kci", src=src)
    leaked = _b1_leaked(tmp_path / "out", big_kci["orphan"])
    print(f"B1 음성[{why}] → 종료코드", r.returncode, "새어 나간 행", [x["triage"] for x in leaked])
    assert leaked


@pytest.mark.parametrize(
    ("why", "edits", "leaks"),
    [
        ("어댑터만 되돌림 — postcheck 가 멈춤", [OLD_FINISH], False),
        ("postcheck 짝 없는 행 검사만 되돌림 — 어댑터가 convert 를 내림", [OLD_RECHECK], False),
    ],
)
def test_b1_layers_independent(big_kci, tmp_path, why, edits, leaks):
    """두 겹(어댑터 convert=False·postcheck)이 서로 따로 막는지 — 하나만 되돌려도 새지 않음."""
    src = _mutant_src_multi(tmp_path, [BYPASS_PRECHECK, *edits])
    r = H.run(big_kci["corpus"], tmp_path, big_kci["rec"], "kci", src=src)
    leaked = _b1_leaked(tmp_path / "out", big_kci["orphan"])
    print(f"B1 한 겹[{why}] → 종료코드", r.returncode, "새어 나간 행", len(leaked))
    assert bool(leaked) is leaks


def _orphan_tampered(kci, tmp_path) -> tuple[Path, Path]:
    """정상 kci 산출물 사본에 짝 메타 없는 PDF 행 하나(convert = true·등급 null)를 더함 — 파일도 corpus 사본에 둠."""
    corpus = tmp_path / "corpus"
    shutil.copytree(kci["corpus"], corpus)
    rel = f"{H.MK.KCI_PDF_DIR}/zz/oai_kci.go.kr_ARTI_999999.pdf"
    data = H.MK.tiny_pdf("orphan")
    (corpus / rel).parent.mkdir(parents=True)
    (corpus / rel).write_bytes(data)
    art = H.copy_art(_kci_art(kci), tmp_path / "art")

    def add(rows):
        x = json.loads(json.dumps(rows[0]))
        x.update(id=f"raw:{rel}", path=rel, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        x["origin"] = {"dataset": "kci", "subtype": "record", "path": rel}
        x["triage"].update(
            route="pdf2md", convert=True, relevance_tier_meta=None, exclude_reason=None
        )
        return [*rows, x]

    H.rewrite_rows(art, add)
    return art, corpus


def _orphan_flagged(probs: list[str]) -> bool:
    return any("relevance_recheck" in p and "999999" in p for p in probs)


def test_b1_postcheck_flags_orphan_convert_true(kci, tmp_path):
    """§13.4 ③ 표 5행 「언제」 칸: 짝 없는 행이 convert = true 면 postcheck ingest.relevance_recheck 가 실패로 셈(메타 행이 없어
    다시 계산할 수 없음). 대조: 같은 산출물을 고치지 않으면 relevance_recheck 문제 없음."""
    clean = [
        p for p in H.product_postcheck(_kci_art(kci), kci["corpus"]) if "relevance_recheck" in p
    ]
    assert not clean, clean
    art, corpus = _orphan_tampered(kci, tmp_path)
    probs = H.product_postcheck(art, corpus)
    print(
        "B1[짝 없는 행 convert=true] postcheck →",
        [p[:160] for p in probs if "relevance_recheck" in p],
    )
    assert _orphan_flagged(probs), probs


def test_b1_postcheck_negative_old_recheck(kci, tmp_path):
    """음성 대조: postcheck 의 짝 없는 행 검사를 감사 전으로 되돌린 사본은 같은 산출물에서 그 행을 잡지 못함."""
    art, corpus = _orphan_tampered(kci, tmp_path)
    probs = _postcheck_with(_mutant_src_multi(tmp_path, [OLD_RECHECK]), art, corpus)
    print(
        "B1 음성[postcheck 되돌림] → relevance_recheck 줄",
        [p[:160] for p in probs if "relevance_recheck" in p],
    )
    assert not _orphan_flagged(probs)


# ── 감사 고칠 것 1: ft_sha256 이 빈 메타 행은 종료 검사를 통과하지 않음 ──
OLD_EMPTY_SHA = [
    (CHECKS, "if not ft_sha:\n", "if False:\n"),
    (
        CHECKS,
        "elif row_sha and ft_sha != row_sha:",
        "elif ft_sha and row_sha and ft_sha != row_sha:",
    ),
]


def _empty_sha_run(tmp_path: Path, empty, src: Path | None = None) -> list[str]:
    corpus = tmp_path / "corpus"
    _rel, sha = H.MK.build_kci(corpus, overrides={"A": {"ft_sha256": empty}})
    r = H.run(corpus, tmp_path, H.recipe(tmp_path / "recipe", sha=sha), "kci", src=src)
    st = json.dumps(G.status_json(tmp_path / "out", "kci") or {}, ensure_ascii=False)
    probs = []
    if r.returncode == 0:
        probs.append("종료코드 0")
    if "meta_sha256_match" not in H.msg(r) + st:
        probs.append("meta_sha256_match 언급 없음")
    if G.find_artifacts(tmp_path / "out"):
        probs.append("산출물이 남음")
    return probs


@pytest.mark.parametrize("empty", ["", None], ids=["빈 문자열", "NULL"])
def test_meta_sha256_empty_fails_postcheck(tmp_path, empty):
    """§13.4 ③: 짝 맞은 행의 ft_sha256 은 전수 대조 — 비었으면 postcheck ingest.meta_sha256_match 실패(manifest 없음).
    대조: 값이 있으면 통과(T2), 값이 다르면 실패(test_t3_negative_sha_mismatch_postcheck)."""
    probs = _empty_sha_run(tmp_path, empty)
    assert not probs, probs


@pytest.mark.parametrize("empty", ["", None], ids=["빈 문자열", "NULL"])
def test_meta_sha256_empty_negative_old_check(tmp_path, empty):
    """음성 대조: 빈 값을 건너뛰던 감사 전 검사(`if ft_sha and row_sha and …`)로 되돌린 사본은 위 판정에 걸림."""
    probs = _empty_sha_run(tmp_path, empty, src=_mutant_src_multi(tmp_path, OLD_EMPTY_SHA))
    print(f"ft_sha256 음성[{empty!r}, 감사 전 검사] →", probs)
    assert probs
