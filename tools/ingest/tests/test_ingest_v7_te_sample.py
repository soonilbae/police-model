# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품 모듈은 시험 안에서 늦게 import(없는 이름이 수집을 깨지 않게), print 는 음성 대조 증거
"""ingest 계약 판 7 독립 시험 ② — 표본 실행·원천 바이트 캐시 키·split 색인(test-engineer, HANDOFF 4b).

정본: docs/tools/ingest.md §12.4(표본 실행)·§12.6(source_inventory·재사용 직전 대조·split_index), spine.md §4 R7·R8.
기대값(고르는 순서·digest)은 pmodel_testing.origin_rules(계약 문안을 따로 옮긴 오라클)에서 만든다.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import origin_rules as R

_spec = importlib.util.spec_from_file_location(
    "v7lib", Path(__file__).parent / "fixtures" / "v7_te" / "v7lib.py"
)
V7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V7)
KINDS = ("raw", "text", "qa")
TIME_KEYS = (
    "created",
    "host",
    "resumed_from",
)  # manifest 에서 시각·기계에 따르는 키(재현성 비교에서 뺌)
# §12.4 회복 문구(input_is_sample) — 계약 문안 그대로
CONTRACT_INPUT_IS_SAMPLE = (
    "입력 `{name}` 은 표본 실행(`--sample`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. "
    "원천 단계를 `--sample` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. "
    "표본으로 끝까지 시험하려면 이 명령에도 같은 `--sample` 을 붙입니다"
)


def _status(out: Path, name: str = "status.sample.json") -> dict | None:
    p = out / "_runs" / "register" / V7.SRC / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def _error_names(st: dict | None) -> set[str]:
    if not st:
        return set()
    if st.get("error_type") == "precheck":
        return {f.get("error") for f in st.get("failures", [])}
    return {st.get("error_type")}


# ═══════════════════ 1. 파라미터 꼴(§12.4) ═══════════════════
BAD_SAMPLES = [
    {"files": 0},
    {"files": -1},
    {"files": 1.5},
    {"files": "2"},
    {"files": True},
    {"fraction": 0},
    {"fraction": 1.01},
    {"fraction": -0.1},
    {"fraction": "0.5"},
    {"files": 2, "fraction": 0.5},
    {},
    # 판 9 에서 `rows_per_file` 이 선택 키가 됨(ingest.md §14.4) — 옛 「모르는 키」 음성은 test_v9_negative 의 새 표본 꼴 음성으로 옮김.
    #   판 8 까지의 어댑터에 주면 param_invalid 가 아니라 param_not_applicable(test_v9_negative.test_rows_per_file_on_pre_v9_adapter_is_not_applicable)
    "files:2",
    [2],
]


@pytest.mark.parametrize(
    "value", BAD_SAMPLES, ids=[json.dumps(v, ensure_ascii=False) for v in BAD_SAMPLES]
)
def test_sample_bad_shape_param_invalid(tmp_path, value):
    corpus = V7.MK.build(tmp_path / "corpus", "main")
    fail = V7.precheck(V7.params(sample=value)["params"], corpus, tmp_path / "out")
    hit = [f for f in fail if f.error == "param_invalid" and "sample" in f"{f.item} {f.message}"]
    print(f"표본 꼴 음성[{value!r}] →", [(f.error, f.message[:90]) for f in hit[:1]])
    assert hit, [(f.error, f.message[:90]) for f in fail]
    # 헛통과 막음: 같은 준비에서 옳은 값은 통과해야 함(sample 을 모르는 키로 거부하는 것과 가름)
    assert not V7.precheck(V7.params(sample={"files": 1})["params"], corpus, tmp_path / "out"), (
        "옳은 값 {files:1} 도 거부 — 키를 모름"
    )


@pytest.mark.parametrize(
    "value", [{"files": 1}, {"files": 100}, {"fraction": 1.0}, {"fraction": 0.01}]
)
def test_sample_good_shape_accepted(tmp_path, value):
    corpus = V7.MK.build(tmp_path / "corpus", "main")
    fail = V7.precheck(V7.params(sample=value)["params"], corpus, tmp_path / "out")
    assert not fail, [(f.error, f.message[:120]) for f in fail]


# ═══════════════════ 2. 표본 실행 — 고르기·측정·정체성·재현성 ═══════════════════
@pytest.fixture(scope="module")
def samp(tmp_path_factory):
    base = tmp_path_factory.mktemp("v7sample")
    corpus = V7.MK.build(base / "corpus", "main")
    s = {"files": 3}
    procs = {
        "full": V7.run(corpus, base / "full"),
        "s1": V7.run(corpus, base / "s1", sample=s),
        "s2": V7.run(corpus, base / "s2", sample=s),
        "frac": V7.run(corpus, base / "frac", sample={"fraction": 0.3}),
    }
    procs["s1_again"] = V7.run(corpus, base / "s1", sample=s)
    # 같은 출력 루트: 전체 → 표본 — status.json 이 덮이지 않음
    shared = base / "shared"
    procs["shared_full"] = V7.run(corpus, shared)
    before = (
        (shared / "_runs/register" / V7.SRC / "status.json").read_bytes()
        if procs["shared_full"].returncode == 0
        else b""
    )
    procs["shared_sample"] = V7.run(corpus, shared, sample=s)
    return {
        "base": base,
        "corpus": corpus,
        "procs": procs,
        "shared": shared,
        "status_before": before,
        "sample": s,
    }


def _a(samp, which: str) -> dict[str, Path]:
    V7.ok(samp["procs"][which], which)
    return V7.arts(samp["base"] / which)


def test_sample_picks_by_path_sha256(samp):
    """§12.4: NFC 상대경로 sha256(UTF-8) 오름차순 앞 N 개. raw 는 「고른 파일 전수 등록」."""
    a = _a(samp, "s1")
    want = R.sample_pick([p for p, _ in V7.located(samp["corpus"])], samp["sample"])
    got = sorted(r["path"] for r in V7.raw_rows(a["raw"]) if r["origin"]["subtype"] == "record")
    assert got == sorted(want), f"표본 {got} ≠ 경로 해시 순 앞 3 {want}"


def test_sample_fraction_ceil(samp):
    """fraction 0.3 × 8 파일 = ceil(2.4) = 3 — files:3 과 같은 파일."""
    a = _a(samp, "frac")
    want = R.sample_pick([p for p, _ in V7.located(samp["corpus"])], {"fraction": 0.3})
    assert len(want) == 3
    assert sorted(r["path"] for r in V7.raw_rows(a["raw"])) == sorted(want)


def test_sample_records_only_from_sampled(samp):
    a = _a(samp, "s1")
    ids = {r["id"] for r in V7.raw_rows(a["raw"])}
    recs = A.read_records(a["qa"])
    assert recs and {r["metadata"]["raw_file_id"] for r in recs} <= ids


def test_sample_measures(samp):
    """§12.4 measures(both): ingest.sample·extrapolated_full 값, 장부 files_sampled_out = 고르지 않은 파일."""
    a = _a(samp, "s1")
    loc = V7.located(samp["corpus"])
    picked = set(R.sample_pick([p for p, _ in loc], samp["sample"]))
    bl, bs = sum(s for _, s in loc), sum(s for p, s in loc if p in picked)
    probs = []
    for k in KINDS:
        m = V7.measures(a[k])
        sm = m.get("ingest.sample")
        want = {
            "mode": "files",
            "value": 3,
            "files_located": len(loc),
            "bytes_located": bl,
            "files_sampled": 3,
            "bytes_sampled": bs,
        }
        if not isinstance(sm, dict) or {x: sm.get(x) for x in want} != want:
            probs.append(f"{k}: ingest.sample {sm} ≠ {want}")
        elif abs(sm.get("byte_ratio", -1) - bs / bl) > 1e-6:
            probs.append(f"{k}: byte_ratio {sm.get('byte_ratio')} ≠ {bs / bl:.6f}")
        ex = m.get("ingest.extrapolated_full")
        if not (
            isinstance(ex, dict)
            and ex.get("basis") == "bytes_linear"
            and all(isinstance(ex.get(x), (int, float)) and ex[x] >= 0 for x in ("wall_seconds",))
            and set(ex)
            == {
                "basis",
                "multiplier",
                "fixed_seconds",
                "wall_seconds",
            }  # 판 12(§17.2): 메모리 외삽 칸 없음 — 시간만
        ):
            probs.append(f"{k}: extrapolated_full {ex}")
        led = m.get("ingest.ledger") or {}
        probs += [f"{k}: {p}" for p in R.ledger_problems(led)]
        if led and (
            led.get("files_located"),
            led.get("files_sampled_out"),
            led.get("files_registered"),
        ) != (len(loc), len(loc) - 3, 3):
            probs.append(
                f"{k}: 장부 located·sampled_out·registered {led.get('files_located')}·{led.get('files_sampled_out')}·{led.get('files_registered')}"
            )
    assert not probs, probs


def test_sample_extrapolation_not_in_identity(samp):
    """§12.4: 외삽·peak_rss 는 measures.json 에만(files[] 밖) — content_id 에 들지 않음."""
    a = _a(samp, "s1")
    for k in KINDS:
        assert all(f["path"] != "measures.json" for f in G.manifest(a[k])["files"])


def test_sample_param_in_resolved_and_identity_differs(samp):
    """캐시 키·정체성(§12.4): sample 은 params_hash → derivation_key·content_id. 표본 ≠ 전체."""
    s, f = _a(samp, "s1"), _a(samp, "full")
    probs = []
    for k in KINDS:
        if V7.resolved(s[k])["params"].get("sample") != samp["sample"]:
            probs.append(f"{k}: resolved params.sample {V7.resolved(s[k])['params'].get('sample')}")
        ms, mf = G.manifest(s[k]), G.manifest(f[k])
        for key in ("derivation_key", "params_hash", "content_id"):
            if ms[key] == mf[key]:
                probs.append(f"{k}: 표본과 전체의 {key} 가 같음")
    assert not probs, probs


def test_sample_parent_is_same_run_sample_raw(samp):
    """§12.4 ③: text·qa 는 같은 표본 실행의 raw 를 parent 로(같은 실행 안이라 허용)."""
    a = _a(samp, "s1")
    raw_cid = G.manifest(a["raw"])["content_id"]
    for k in ("text", "qa"):
        assert {p["role"]: p["content_id"] for p in G.manifest(a[k])["parents"]}.get(
            "raw"
        ) == raw_cid


def _strip(m: dict) -> dict:
    return {k: v for k, v in m.items() if k not in TIME_KEYS}


def test_sample_reproducible(samp):
    """같은 표본 두 번(새 출력 루트) = 같은 content_id·derivation_key, manifest(시각 제외) 같음."""
    a, b = _a(samp, "s1"), _a(samp, "s2")
    diff = [k for k in KINDS if _strip(G.manifest(a[k])) != _strip(G.manifest(b[k]))]
    assert not diff, {
        k: sorted(
            x
            for x in _strip(G.manifest(a[k]))
            if _strip(G.manifest(a[k]))[x] != _strip(G.manifest(b[k])).get(x)
        )
        for k in diff
    }


def test_sample_cli_flag_same_as_param(samp, tmp_path):
    """§12.4·D2-0113 ④: CLI `--sample files:<N>|fraction:<p>` 는 파라미터 sample 로 옮김 — 같은 값이면 같은 산출물(content_id)."""
    s1 = _a(samp, "s1")
    r = V7.L.run_qa(
        "mrc016",
        samp["corpus"],
        tmp_path / "flag",
        params=V7.params(),
        extra=("--sample", "files:3"),
    )
    V7.ok(r, "--sample files:3")
    a = V7.arts(tmp_path / "flag")
    assert {k: G.manifest(a[k])["content_id"] for k in KINDS} == {
        k: G.manifest(s1[k])["content_id"] for k in KINDS
    }
    r = V7.L.run_qa(
        "mrc016",
        samp["corpus"],
        tmp_path / "flag2",
        params=V7.params(),
        extra=("--sample", "fraction:0.3"),
    )
    V7.ok(r, "--sample fraction:0.3")
    f = _a(samp, "frac")
    assert (
        G.manifest(V7.arts(tmp_path / "flag2")["raw"])["content_id"]
        == G.manifest(f["raw"])["content_id"]
    )


@pytest.mark.parametrize(
    "flag",
    ["files:0", "fraction:1.5", "rows:0", "rows:abc", "files:1,rows:0", "files", "files:abc"],
)  # 판 9: `rows:<M>`(M ≥ 1)은 올바른 꼴이 됨 — 옛 "rows:3" 음성은 빼고 값이 틀린 rows 꼴로
def test_sample_cli_flag_bad(samp, tmp_path, flag):
    r = V7.L.run_qa(
        "mrc016", samp["corpus"], tmp_path / "bad", params=V7.params(), extra=("--sample", flag)
    )
    msg = (
        (r.stdout + r.stderr).replace(str(tmp_path), "<tmp>").replace(str(samp["base"]), "<fx>")
    )  # 경로 속 「sample」 지움
    print(
        f"--sample 음성[{flag}] → 종료코드 {r.returncode}",
        next((x.strip() for x in msg.splitlines() if "sample" in x), "")[:140],
    )
    assert (
        r.returncode == 2
        and "param_invalid" in msg
        and "sample" in msg
        and not G.find_artifacts(tmp_path / "bad")
    ), msg[-600:]


def test_sample_rerun_reuses_and_status_sample_json(samp):
    """같은 명령 두 번 = 재개(두 번째는 모두 재사용). 표본 실행은 status.sample.json 에 씀 — status.json 을 만들지 않음."""
    V7.ok(samp["procs"]["s1_again"], "s1 재실행")
    st = _status(samp["base"] / "s1")
    assert st is not None, "status.sample.json 없음"
    assert st.get("state") == "completed" and st.get("cached") == {k: True for k in KINDS}, st
    assert _status(samp["base"] / "s1", "status.json") is None, "표본 실행이 status.json 을 썼다"


def test_sample_does_not_overwrite_status_json(samp):
    V7.ok(samp["procs"]["shared_full"], "shared 전체")
    V7.ok(samp["procs"]["shared_sample"], "shared 표본")
    p = samp["shared"] / "_runs/register" / V7.SRC
    assert (p / "status.json").read_bytes() == samp["status_before"], (
        "표본 실행이 status.json(지금 쓰는 산출물)을 덮었다"
    )
    st = _status(samp["shared"])
    assert st and st.get("raw") != json.loads(samp["status_before"])["raw"]


# ── 표본 산출물 차단(§12.4 하류 차단, R7) ──
def _is_sample(m: dict, d: Path) -> bool:
    """D2-0113 ④: spine 구현의 두 인자 꼴 is_sample_artifact(manifest, 산출물 디렉터리)가 정본."""
    from pmodel_core import manifest as M

    return bool(M.is_sample_artifact(m, d))


@pytest.mark.parametrize("k", KINDS)
def test_is_sample_artifact(samp, k):
    s, f = _a(samp, "s1"), _a(samp, "full")
    assert _is_sample(G.manifest(s[k]), s[k]) is True
    assert _is_sample(G.manifest(f[k]), f[k]) is False


def test_is_sample_artifact_negative_limit(samp, tmp_path):
    """R7: sample 이 아니라 limit 이 null 이 아닌 본문도 표본(「sample(또는 limit)」) — 전체 산출물 사본의 본문을 고쳐 봄."""
    from pmodel_core import manifest as M

    f = _a(samp, "full")["raw"]
    d = tmp_path / "raw"
    shutil.copytree(f, d)
    rc = M.read_resolved_config(d / "resolved_config.yaml")
    body = dict(rc["body"])
    body["params"] = {**body["params"], "limit": 10}
    (d / "resolved_config.yaml").unlink()  # 한 번만 쓰는 파일 — 사본에서 지우고 다시 씀
    M.write_resolved_config(d, body=body)
    assert _is_sample(G.manifest(d), d) is True


def test_promotion_rejects_sample(samp):
    """R7 ①: 표본 산출물의 승격 사건을 받지 않음, 전체 산출물은 받음."""
    from pmodel_core import config as K

    pp = getattr(K, "promotion_problems", None)
    assert pp is not None, "승격 사건 검사(spine) 없음 — R7 ① 미구현"
    s, f = _a(samp, "s1"), _a(samp, "full")
    got = pp(s["qa"])
    print("승격 음성[표본 qa] →", got[:1])
    assert got and not pp(f["qa"])


def test_consumer_rejects_sample_input(samp):
    """R7 ②: 소비 도구 precheck — 전체 실행이 표본 산출물을 입력으로 받으면 input_is_sample(문구 = §12.4), 표본끼리는 허용."""
    from pmodel_core import manifest as M

    fn = getattr(M, "sample_input_problem", None)
    assert fn is not None, "소비 쪽 판정(spine 공용) 없음 — R7 ② 미구현"
    s, f = _a(samp, "s1"), _a(samp, "full")
    ms = G.manifest(s["raw"])
    msg = fn(ms, s["raw"], consumer_is_sample=False)
    print("소비 음성[표본 raw 를 전체 실행이] →", (msg or "")[:120])
    assert msg == CONTRACT_INPUT_IS_SAMPLE.format(name=ms["name"]), msg
    assert fn(ms, s["raw"], consumer_is_sample=True) is None
    assert fn(G.manifest(f["raw"]), f["raw"], consumer_is_sample=False) is None


# ═══════════════════ 3. 원천 바이트 캐시 키(§12.6, R8) ═══════════════════
@pytest.fixture(scope="module")
def base_run(tmp_path_factory):
    base = tmp_path_factory.mktemp("v7cache")
    corpus = V7.MK.build(base / "corpus", "main")
    r = V7.run(corpus, base / "out")
    return {"base": base, "corpus": corpus, "proc": r}


def _fresh(base_run, tmp_path) -> tuple[Path, Path, dict[str, Path]]:
    """기준 실행의 corpus·출력을 tmp 로 복사(원천을 고쳐도 다른 시험에 새지 않게)."""
    V7.ok(base_run["proc"], "기준")
    corpus, out = tmp_path / "corpus", tmp_path / "out"
    shutil.copytree(base_run["corpus"], corpus)
    shutil.copytree(base_run["base"] / "out", out)
    return corpus, out, V7.arts(out)


def test_source_inventory_in_raw_body(base_run, tmp_path):
    """R8: raw resolved_config 본문 source_inventory = {digest: path\\tsize 의 sha256, files, bytes, sidecars}."""
    corpus, _out, a = _fresh(base_run, tmp_path)
    inv = V7.resolved(a["raw"]).get("source_inventory")
    loc = V7.located(corpus)
    want = {
        "digest": "sha256:" + R.inventory_digest(loc),
        "files": len(loc),
        "bytes": sum(s for _, s in loc),
        "sidecars": [],
    }
    assert inv == want, f"{inv} ≠ {want}"


def test_inventory_digest_oracle_negative():
    """오라클 대조군: 크기 하나·경로 하나가 다르면 digest 가 다르고, 순서·NFD 는 같은 digest."""
    import unicodedata

    rows = [("가/a.json", 10), ("가/b.json", 20)]
    d = R.inventory_digest(rows)
    assert R.inventory_digest([("가/a.json", 11), rows[1]]) != d
    assert R.inventory_digest([("가/c.json", 10), rows[1]]) != d
    assert R.inventory_digest(list(reversed(rows))) == d
    assert R.inventory_digest([(unicodedata.normalize("NFD", p), s) for p, s in rows]) == d


def _rerun(corpus: Path, out: Path):
    """다시 돌리고 (status, 이번 실행이 가리키는 산출물) — 새 판이 생기면 같은 이름이 둘이라 status.json 의 경로로 고름."""
    r = V7.run(corpus, out)
    V7.ok(r, "재실행")
    st = G.status_json(out, V7.SRC) or {}
    return st, {k: Path(st[k]) for k in KINDS if st.get(k)}


def test_size_change_gives_new_key(base_run, tmp_path):
    """D2-0075 ③ 고침: 원천 파일 크기가 바뀌면(내용 뜻은 같게 — JSON 뒤 공백) raw 의 derivation_key 가 새로 — 재사용하지 않음."""
    corpus, out, a = _fresh(base_run, tmp_path)
    dk0 = G.manifest(a["raw"])["derivation_key"]
    f = corpus / V7.DIR / "TL_unanswerable.json"
    f.write_bytes(f.read_bytes() + b"\n")
    st, _ = _rerun(corpus, out)
    allraw = G.find_artifacts(out)["aihub-mrc016-raw"]
    keys = {G.manifest(d)["derivation_key"] for d in allraw}
    print("캐시 키[크기 +1] → cached", st.get("cached"), "raw 판", len(allraw))
    assert st.get("cached", {}).get("raw") is False and len(keys) == 2 and dk0 in keys, (
        st.get("cached"),
        keys,
    )


def test_added_file_gives_new_key(base_run, tmp_path):
    corpus, out, _a0 = _fresh(base_run, tmp_path)
    (corpus / V7.DIR / "VL_tableqa.json").write_text(
        json.dumps({"Dataset": {"name": "가상"}, "data": []}), encoding="utf-8"
    )
    st, a = _rerun(corpus, out)
    assert st.get("cached", {}).get("raw") is False
    assert V7.resolved(a["raw"])["source_inventory"]["files"] == len(V7.located(corpus))


def test_mtime_only_reuses(base_run, tmp_path):
    """§12.6: digest = 경로·크기(원천 바이트·mtime 은 키에 없음) — mtime 만 바꾸면 같은 키로 재사용."""
    corpus, out, a = _fresh(base_run, tmp_path)
    dk0 = G.manifest(a["raw"])["derivation_key"]
    for f in (corpus / V7.DIR).glob("*.json"):
        os.utime(f, (2_000_000_000, 2_000_000_000))
    st, a2 = _rerun(corpus, out)
    assert st.get("cached") == {k: True for k in KINDS}, st.get("cached")
    assert G.manifest(a2["raw"])["derivation_key"] == dk0


def test_same_size_edit_gap_caught_by_postcheck(base_run, tmp_path):
    """알려진 한계(§12.6): 크기가 같은 제자리 수정은 캐시 적중에서 잡히지 않음 → postcheck(sha256_from_bytes)가 잡음."""
    corpus, out, _a0 = _fresh(base_run, tmp_path)
    f = corpus / V7.DIR / "TL_unanswerable.json"
    b = f.read_bytes()
    i = b.index("가상".encode())
    f.write_bytes(b[:i] + "모의".encode() + b[i + len("가상".encode()) :])  # 같은 바이트 길이
    assert f.stat().st_size == len(b)
    st, a = _rerun(corpus, out)
    assert st.get("cached", {}).get("raw") is True, (
        "크기 같은 수정인데 재사용하지 않음(계약은 재사용 — 키에 바이트 없음)"
    )
    probs = V7.postcheck("raw", a["raw"], corpus, a)
    hit = [p for p in probs if p.startswith("ingest.sha256_from_bytes")]
    print("제자리 수정 → postcheck", hit[:1] or probs[:2])
    assert hit, probs[:4]


# ═══════════════════ 4. split 색인(§12.6) ═══════════════════
def _split_of(corpus: Path) -> dict[str, str]:
    return {
        p: ("Training" if Path(p).name.startswith("TL_") else "Validation")
        for p, _ in V7.located(corpus)
    }


def test_split_index_positive_and_sidecar(base_run, tmp_path):
    """sha256 이 맞는 members.tsv → 실행, raw 본문 sidecars 에 그 파일, 기록 src_split = split_map 대로(TL = train, VL = val)."""
    corpus, _out, base = _fresh(base_run, tmp_path)
    rel, sha = V7.write_members(corpus, _split_of(corpus))
    out = tmp_path / "out_si"
    r = V7.run(corpus, out, split_index=V7.split_index(rel, sha))
    V7.ok(r, "split_index")
    a = V7.arts(out)
    inv = V7.resolved(a["raw"])["source_inventory"]
    assert {"path": rel, "sha256": sha} in inv["sidecars"], inv
    split0 = {x["id"]: x["metadata"]["src_split"] for x in A.read_records(base["qa"])}
    split1 = {x["id"]: x["metadata"]["src_split"] for x in A.read_records(a["qa"])}
    assert split1 == split0


def test_split_index_changed(base_run, tmp_path):
    """음성 대조: members.tsv 가 sources.toml 의 sha256 과 다름 → split_index_changed(class data, exit 2), 회복 문구, 산출물 없음."""
    corpus, _out, _a = _fresh(base_run, tmp_path)
    rel, sha = V7.write_members(corpus, _split_of(corpus))
    V7.write_members(corpus, _split_of(corpus), extra="# 누가 고침\n")
    out = tmp_path / "out_si"
    r = V7.run(corpus, out, split_index=V7.split_index(rel, sha))
    msg = (r.stdout + r.stderr).replace(str(tmp_path), "<tmp>")
    print(
        "split 음성[sha 다름] → 종료코드",
        r.returncode,
        next((x.strip() for x in msg.splitlines() if "split_index" in x), "")[:150],
    )
    assert r.returncode == 2, msg[-800:]
    assert (
        "split_index_changed" in _error_names(G.status_json(out, V7.SRC))
        or "split_index_changed" in msg
    )
    assert "split_index.sha256" in msg and "--precheck-only" in msg, "§12.6 회복 문구"
    assert not G.find_artifacts(out)


def test_split_index_value_outside_map(base_run, tmp_path):
    corpus, _out, _a = _fresh(base_run, tmp_path)
    so = _split_of(corpus)
    so[next(iter(sorted(so)))] = "test_ood"
    rel, sha = V7.write_members(corpus, so)
    out = tmp_path / "out_si"
    r = V7.run(corpus, out, split_index=V7.split_index(rel, sha))
    msg = (r.stdout + r.stderr).replace(str(tmp_path), "<tmp>")
    print("split 음성[split_map 밖 test_ood] → 종료코드", r.returncode)
    assert r.returncode == 2 and (
        "input_schema_mismatch" in _error_names(G.status_json(out, V7.SRC))
        or "input_schema_mismatch" in msg
    )


def test_split_index_new_members_new_key(base_run, tmp_path):
    """sidecar 바이트가 키에 듦: members.tsv 를 바꾸고(해시도 새 값) 다시 돌리면 raw 의 derivation_key 가 새로."""
    corpus, _out, _a = _fresh(base_run, tmp_path)
    out = tmp_path / "out_si"
    rel, sha = V7.write_members(corpus, _split_of(corpus))
    V7.ok(V7.run(corpus, out, split_index=V7.split_index(rel, sha)), "1")
    dk1 = G.manifest(V7.arts(out)["raw"])["derivation_key"]
    p = corpus / rel
    p.write_bytes(
        p.read_bytes().replace(b"\t-\n", b"\tx\n", 1)
    )  # subset_column = null 이라 쓰지 않는 열 — 뜻은 같고 바이트만 다름
    sha2 = hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha2 != sha
    V7.ok(V7.run(corpus, out, split_index=V7.split_index(rel, sha2)), "2")
    keys = {G.manifest(d)["derivation_key"] for d in G.find_artifacts(out)["aihub-mrc016-raw"]}
    assert dk1 in keys and len(keys) == 2, keys
