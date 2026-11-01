# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 13 — B12 회귀(기존 어댑터 산출 파일 바이트 = 판 12) + 산출물 호환 1단계(ingest.md §20, D2-0271) 독립 시험(test-engineer).

- B12: 기준 = 판 12 를 처음 담은 커밋(BASELINE_COMMIT)의 `tools/ingest/src` 를 `git archive` 로 꺼내 같은 합성 입력을 돌린 산출 — 지금 소스의 산출 파일(index·documents·records)과 바이트가 같아야 한다
  (manifest·resolved_config·measures 의 판 번호·시간 칸은 대조 밖). `[compat].compatible_from` 을 낮게 적을 수 있는 유일한 증거이므로, 변이로 바이트를 바꾸면 이 시험이 실패해야 한다.
- 호환: 판 12 산출물(흉내: 새 measure 둘을 뺀 measures.json + manifest.contract_version = 12)이 판 13 코드의 단독 재검사를 통과, 새 파라미터 기본값은 params 해시에서 빠짐, `since` 사본 대조.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v9_lib as V

ROOT = G.ROOT
BASELINE_COMMIT = "35fe357"  # 일반 분야 학습 데이터 수집(ingest 판 9~12) 커밋 — contract_version 12
BASELINE_VERSION = 12
NEW_MEASURES = ("ingest.json_repairs", "ingest.qa_file_shapes")


def _tool() -> dict:
    return tomllib.loads((ROOT / "tools/ingest/tool.toml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def baseline_src(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("baseline12")
    p = subprocess.run(
        f"git -C {ROOT} archive {BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/ingest/src/pmodel_ingest").is_dir():
        pytest.skip(f"기준 커밋 {BASELINE_COMMIT} 의 소스를 꺼내지 못함: {p.stderr[-200:]}")
    assert "CONTRACT_VERSION = 12" in (
        base / "tools/ingest/src/pmodel_ingest/register.py"
    ).read_text(encoding="utf-8"), "기준 소스가 판 12 가 아님"
    return base / "tools/ingest/src"


# ═══════════════════ 선언 ═══════════════════
def test_compat_declaration_is_backed_by_the_regression_baseline():
    t = _tool()
    cf, cv = t["compat"]["compatible_from"], t["tool"]["contract_version"]
    assert cf <= cv
    assert cf >= BASELINE_VERSION, (
        f"compatible_from={cf} 을 {BASELINE_VERSION} 보다 낮게 적으려면 그 판의 산출 바이트 증거(회귀 시험의 기준 커밋)가 더 옛 판이어야 한다"
    )


def test_measure_since_copy_matches_tool_toml_and_selects_names_by_version():
    from pmodel_ingest import checks
    from pmodel_ingest.meaning import MEASURES_MEANING

    t = _tool()
    since = t["measures"]["since"]
    assert dict(MEASURES_MEANING["since"]) == since, "meaning.py 사본과 tool.toml since 가 다름"
    names = set(t["measures"]["names"])
    assert set(since) <= names and all(
        isinstance(v, int) and 1 <= v <= t["tool"]["contract_version"] for v in since.values()
    )
    assert set(NEW_MEASURES) <= set(since) and all(since[n] == 13 for n in NEW_MEASURES)

    # 판마다 그 판까지 생긴 이름만(since 없는 이름은 처음부터) — 선언의 since 에서 따로 셈
    def want(v):
        return {n for n in names if since.get(n, 0) <= v}

    for v in (11, 12, 13, 14, t["tool"]["contract_version"]):
        assert set(checks.measure_names_at(v)) == want(v), v
    assert set(checks.measure_names_at(12)) == names - {n for n, v in since.items() if v > 12}
    assert set(checks.measure_names_at(t["tool"]["contract_version"])) == names


# ═══════════════════ 판 12 산출물이 판 13 단독 재검사를 통과 ═══════════════════
def _recheck(d: Path, corpus: Path) -> list[str]:
    from pmodel_ingest import checks

    return list(checks.postcheck(d, corpus=corpus))


def _old_run(baseline_src: Path, key: str, tag: str = "c") -> tuple[Path, Path, dict[str, Path]]:
    """판 12 소스(기준 커밋)로 만든 진짜 판 12 산출물. (출력 루트, corpus, {raw·text·qa: 디렉터리})"""
    corp, _ = V.corpus(key)
    out = V.fresh_dir(f"c12_{tag}_{key}") / "out"
    proc = L.run_qa(key, corp, out, params=V.MK.params(key), src=baseline_src)
    assert proc.returncode == 0, proc.stdout[-600:]
    arts = V._arts(out, key)
    assert all(G.manifest(d)["contract_version"] == 12 for d in arts.values())
    return out, corp, arts


@pytest.mark.parametrize("key", ["hf_dolly15k", "hf_oasst2", "hf_square", "hf_fineweb2_kor"])
def test_real_version_12_artifacts_pass_the_version_13_standalone_postcheck(baseline_src, key):
    _out, corp, arts = _old_run(baseline_src, key)
    for kind, d in arts.items():
        probs = _recheck(d, corp)
        print(key, kind, "→", probs[:2])
        assert not probs, f"{key}-{kind}: 판 12 산출물이 판 13 재검사에서 실패: {probs[:3]}"
        assert not any(
            n in json.loads((d / "measures.json").read_text(encoding="utf-8")) for n in NEW_MEASURES
        ), "전제: 판 12 산출물에는 새 measure 가 없다"


def test_negative_control_version_13_artifact_without_the_new_measures_fails(tmp_path):
    r = V.ok(V.run("hf_dolly15k", tag="compat"))
    shutil.copytree(r.out, tmp_path / "o")
    bad = []
    for mf in sorted((tmp_path / "o").glob("ingest/*/*/manifest.json")):
        mp = mf.parent / "measures.json"
        me = json.loads(mp.read_text(encoding="utf-8"))
        for k in NEW_MEASURES:
            me.pop(k, None)
        mp.write_text(json.dumps(me, ensure_ascii=False), encoding="utf-8")
        bad += [p for p in _recheck(mf.parent, r.corpus) if "measures_present" in p]
    assert bad, "판 13 산출물이 새 measure 없이 통과함 — since 가 판을 가리지 못한다"


def test_version_12_artifact_missing_an_old_measure_still_fails(baseline_src):
    """호환이 검사를 느슨하게 만들지 않는다: 판 12 에도 있던 이름이 빠지면 판 12 산출물이어도 실패."""
    _out, corp, arts = _old_run(baseline_src, "hf_dolly15k", "miss")
    mp = arts["qa"] / "measures.json"
    me = json.loads(mp.read_text(encoding="utf-8"))
    me.pop("ingest.records_read")
    mp.write_text(json.dumps(me, ensure_ascii=False), encoding="utf-8")
    assert any("measures_present" in p for p in _recheck(arts["qa"], corp))


def test_version_12_artifact_carrying_a_version_13_name_is_flagged_as_undeclared(baseline_src):
    _out, corp, arts = _old_run(baseline_src, "hf_dolly15k", "extra")
    mp = arts["qa"] / "measures.json"
    me = json.loads(mp.read_text(encoding="utf-8"))
    me["ingest.json_repairs"] = None
    mp.write_text(json.dumps(me, ensure_ascii=False), encoding="utf-8")
    assert any("measures_present" in p for p in _recheck(arts["qa"], corp)), (
        "판 12 인데 판 13 의 이름을 가진 산출물은 선언 밖이다"
    )


# ═══════════════════ 새 파라미터 기본값은 해시에서 빠짐 ═══════════════════
def _params(**over):
    from pmodel_ingest.params import RegisterParams

    d = V.MK.params("hf_dolly15k", **over)["params"]
    return RegisterParams.model_validate(d)


def test_added_param_with_default_value_is_omitted_from_the_hash_payload(monkeypatch):
    from pmodel_ingest import params as P

    # 선언된 목록(판 14·15 가 더한 파라미터)은 실제 파라미터 이름이고 기본값이 있어야 한다. 규칙 자체는 합성으로 목록에 넣어 시험한다(language_script_subsets 의 기본값은 빈 목록)
    fields = P.RegisterParams.model_fields
    assert all(
        k in fields and not fields[k].is_required() for k in P.ADDED_PARAMS_OMIT_IF_DEFAULT
    ), P.ADDED_PARAMS_OMIT_IF_DEFAULT
    real = P.ADDED_PARAMS_OMIT_IF_DEFAULT
    assert "language_script_subsets" not in real, (
        "판 12 에서 더한 파라미터는 목록 밖(판 12 산출물 해시에 이미 들어 있음)"
    )
    base_h = _params().hashed()
    assert "language_script_subsets" in base_h, "대조: 목록이 비면 기본값도 해시 재료에 든다"
    monkeypatch.setattr(P, "ADDED_PARAMS_OMIT_IF_DEFAULT", (*real, "language_script_subsets"))
    omitted = _params().hashed()
    assert "language_script_subsets" not in omitted, "기본값이면 해시 재료에서 빠져야 함"
    assert {k: v for k, v in base_h.items() if k != "language_script_subsets"} == omitted, (
        "그 밖 키는 그대로"
    )
    nondefault = _params(language_script_subsets=["tulu_x"], languages_allowed=["kor"]).hashed()
    assert nondefault["language_script_subsets"] == ["tulu_x"], "기본값이 아니면 해시 재료에 든다"
    assert _params().hashed() == omitted


def test_cache_ignore_keys_stay_out_of_the_hash_payload():
    h = _params().hashed()
    for k in ("log_level", "num_workers", "full_run_approval"):
        assert k not in h


# ═══════════════════ B12 — 기존 어댑터 산출 바이트 = 판 12 ═══════════════════
def payload_files(art: Path) -> dict[str, bytes]:
    out = {}
    for sub in ("index", "documents", "records"):
        for f in sorted((art / sub).rglob("*")) if (art / sub).is_dir() else []:
            if f.is_file():
                out[f"{sub}/{f.relative_to(art / sub)}"] = f.read_bytes()
    return out


def compare_runs(a: dict[str, Path], b: dict[str, Path]) -> list[str]:
    bad = []
    assert set(a) == set(b), (sorted(a), sorted(b))
    for kind in a:
        fa, fb = payload_files(a[kind]), payload_files(b[kind])
        if set(fa) != set(fb):
            bad.append(f"{kind}: 파일 목록이 다름 {sorted(set(fa) ^ set(fb))[:3]}")
        for n in sorted(set(fa) & set(fb)):
            if fa[n] != fb[n]:
                bad.append(f"{kind}/{n}: 바이트가 다름")
    return bad


HF_KEYS = [
    "hf_fineweb2_kor",
    "hf_dolly15k",
    "hf_aya",
    "hf_oasst2",
    "hf_square",
    "hf_nemotron_safety_ko",
    "hf_smoltalk2_qwen3",
    "hf_stack_edu",
]


@pytest.mark.parametrize("key", HF_KEYS)
def test_b12_hf_adapters_payload_bytes_equal_version_12(baseline_src, key):
    corp, _ = V.corpus(key)
    runs = {}
    for tag, src in (("old", baseline_src), ("new", L.src_base())):
        out = V.fresh_dir(f"b12_{tag}_{key}") / "out"
        p = V.MK.params(key)
        proc = L.run_qa(key, corp, out, params=p, src=src)
        assert proc.returncode == 0, f"{tag}: {proc.stdout[-800:]}"
        runs[tag] = V._arts(out, key)
    bad = compare_runs(runs["old"], runs["new"])
    print(key, "→", bad[:3])
    assert not bad, bad


def test_b12_old_qa_adapters_payload_bytes_equal_version_12(baseline_src, tmp_path):
    mk = L.te_module()
    corpus = mk.build(tmp_path / "corpus", "main")
    for adapter in ("p115", "mrc016"):
        runs = {}
        for tag, src in (("old", baseline_src), ("new", L.src_base())):
            out = tmp_path / f"out_{tag}_{adapter}"
            proc = L.run_qa(adapter, corpus, out, src=src, approve=False)
            assert proc.returncode == 0, f"{adapter} {tag}: {proc.stdout[-600:]}"
            runs[tag] = L.arts(out, adapter)
        bad = compare_runs(runs["old"], runs["new"])
        assert not bad, (adapter, bad)


def test_b12_law_family_payload_bytes_equal_version_12(baseline_src, synth_corpus, tmp_path):
    runs = {}
    import ingest_v3_lib as V3

    rec = V3.copy_recipe(
        tmp_path / "recipe", single_config=True
    )  # 판 12 옛 shim 은 나눈 설정(config/*.yaml)을 못 읽음 — 합쳐 한 파일로 쓴 사본
    for tag, src in (("old", baseline_src), ("new", L.src_base())):
        out = tmp_path / f"out_{tag}"
        args = [
            "--recipe",
            str(rec),
            "--out",
            str(out),
            "--source",
            "law",
            "--source",
            "precedent",
            "--source",
            "admrul",
        ]
        r = G.run_register(
            synth_corpus, out, tmp_path / f"work_{tag}", recipe=rec, args=args, src=src
        )
        assert r.returncode == 0, f"{tag}: {r.stdout[-600:]}{r.stderr[-400:]}"
        runs[tag] = {f"{n}": v[0] for n, v in G.find_artifacts(out).items()}
    bad = compare_runs(runs["old"], runs["new"])
    assert not bad, bad[:5]


def test_b12_contract_version_is_the_only_declared_difference_in_the_manifest(baseline_src):
    corp, _ = V.corpus("hf_dolly15k")
    mans = {}
    for tag, src in (("old", baseline_src), ("new", L.src_base())):
        out = V.fresh_dir(f"b12m_{tag}") / "out"
        assert (
            L.run_qa(
                "hf_dolly15k", corp, out, params=V.MK.params("hf_dolly15k"), src=src
            ).returncode
            == 0
        )
        mans[tag] = G.manifest(V._arts(out, "hf_dolly15k")["qa"])
    assert (mans["old"]["contract_version"], mans["new"]["contract_version"]) == (
        12,
        _tool()["tool"]["contract_version"],
    )
    assert mans["old"]["derivation_key"] != mans["new"]["derivation_key"], (
        "정체(키)는 엄격하게 그대로 달라진다 — 호환은 키가 아니라 재검사·상태 쪽"
    )
    assert mans["old"]["params_hash"] == mans["new"]["params_hash"], (
        "새 파라미터가 없으므로 params 해시는 같다"
    )


def test_each_declared_added_param_is_omitted_at_its_default_and_present_otherwise():
    """판 14·15 가 더한 파라미터마다: 기본값이면 해시 재료에 없고(옛 run 과 같은 params 해시), 기본값이 아니면 있다."""
    from pmodel_ingest import params as P

    for k in P.ADDED_PARAMS_OMIT_IF_DEFAULT:
        assert k not in _params().hashed(), f"{k}: 기본값인데 해시 재료에 듦"
    probe = {
        "augmentation_types_allowed": ["None"],
        "record_exclusions": [
            {"id": "x", "reason": "duplicate_item", "decision": "D2-0273", "pair": "y"}
        ],
    }
    for k in P.ADDED_PARAMS_OMIT_IF_DEFAULT:
        if k not in probe:
            continue
        try:
            h = _params(**{k: probe[k]}).hashed()
        except Exception:  # noqa: BLE001 — 어댑터가 받지 않는 파라미터면 모델 검증 밖(어댑터 짝 검사는 precheck 몫)
            continue
        assert k in h, f"{k}: 기본값이 아닌데 해시 재료에 없음"
