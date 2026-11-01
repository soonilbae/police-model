# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import(수집만으로 실패하지 않게)·음성 대조 출력 증거
"""SC-00 (docs/tools/spine.md §5.18.0·§5.18.7) — spine 정리 회차는 키를 바꾸지 않는다.

1. 골든: tiny 레시피(stub-a·stub-b)의 run_key·base_key·derivation_key·content_id 를 고정값(`tests/fixtures/sc00/expected_keys.json`,
   생성 = `gen_golden.py`, 이 회차 구현 전 코드로 뜸)과 대조. run_key 는 components 로 다시 셈해(in-process) 공식도 고정.
2. 사본·`manifest.py`·`keyindex.py` 무변경: sha256 고정(`frozen_sources.json`).
3. 실제 산출물(output/ingest·hwp2md·pdf2md·derive·pbench 등) 읽기 전용 대조: 내용 재해시 == 기록 content_id, params_hash ·
   resolved_config 해시 == 기록, derivation_key 를 기록 성분으로 다시 셈한 값 == manifest. ingest 는 모든 작은 산출물이 지금 소스로
   맞거나 의도한 이월 목록(`carryover.json` — 근거 커밋·결정)의 근거 커밋 소스로 맞아야 함(목록 밖이 옛 소스로만 맞으면 「신고 안 된
   이월」), 다른 도구는 그 뒤 소스가 바뀐 산출물을 셀 수 없어 일치가 하나 이상.
음성 대조: run_key 성분 하나를 더한 대역(in-process·하위 프로세스 둘) → 같은 단언이 골든과 달라 잡는다.
"""

from __future__ import annotations

import functools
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
    assert (
        len([k for k in GOLDEN if k.startswith("stub-")]) == 5
    )  # 산출물 5 개 모두 고정(결측 0 으로 세지 않음)
    assert len([k for k, v in GOLDEN.items() if "run_key" in v]) == 5  # make 4 + evaluate 1


def test_sc00_run_key_formula_from_components():
    from pmodel_core import recipe

    n = 0
    for name, g in GOLDEN.items():
        if "components" in g:
            assert recipe.run_key(g["components"]) == g["run_key"], name
            n += 1
    assert n >= 5


def test_sc00_manifest_and_keyindex_sources_untouched():
    assert spine_keys.frozen_sources(REPO) == json.loads(
        (FIX / "frozen_sources.json").read_text(encoding="utf-8")
    )


# ── 음성 대조 ────────────────────────────────────────────────────────────


def test_sc00_negative_extra_run_key_component_caught_in_process():
    from pmodel_core import recipe

    g = GOLDEN["make/easy"]
    fake = {
        "make/easy": {
            **g,
            "run_key": recipe.run_key({**g["components"], "sample_from_config": "x.pilot"}),
        }
    }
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
    assert spine_keys.frozen_sources(tmp_path) == want  # 사본 자체는 같음
    victim = next(r for r in want if "/_vendor/manifest.py" in r)
    (tmp_path / victim).write_text(
        (tmp_path / victim).read_text(encoding="utf-8") + "# x\n", encoding="utf-8"
    )
    bad = {k for k, v in spine_keys.frozen_sources(tmp_path).items() if want[k] != v}
    print("음성 대조(사본 한 줄 변경):", bad)
    assert bad == {victim}


# ── 실제 산출물(읽기 전용) ───────────────────────────────────────────────

OUT = REPO / "output"


def _real_output_present() -> bool:
    """이월 목록이 가리키는 실제 산출물이 **전부** output/ 에 있는가 — 깨끗한 사본(output/ 은 있어도 비었거나, 표본 실행으로 몇 개만 생긴 경우)에서 거짓 실패하지 않게."""
    if not OUT.is_dir():
        return False
    arts = json.loads((FIX / "carryover.json").read_text(encoding="utf-8"))["artifacts"]
    return all(
        list((OUT / e["tool"]).glob(f"*/{e['content_id'].split(':')[-1][:12]}")) for e in arts
    )


needs_real_output = pytest.mark.skipif(
    not _real_output_present(),
    reason="실제 output 없음 — 이월 목록이 가리키는 산출물이 <repo>/output 에 전부는 없음(깨끗한 사본·다른 기계)",
)

REAL = [
    "ingest/law-raw",
    "ingest/precedent-raw",
    "ingest/aihub-mrc016-raw",
    "ingest/aihub-news-mrc-raw",
    "hwp2md/admrul-hwp-md",
    "pdf2md/police-textbook-md",
    "pdf2md/police-manual-md",
    "derive/law-train",
    "derive/precedent-bench-candidates",
    "prep/law-clean",
    "pbench/suite-easy-v0",
    "eval/baseline-tiny-easy",
]


def _real_dirs(pat: str) -> list[Path]:
    return sorted(p.parent for p in OUT.glob(f"{pat}/*/manifest.json"))[:3]


def _seeds(body: dict) -> list:
    return [None, 0, body.get("seed")]


def _recompute_dk(d: Path, m: dict, body: dict, source_digest: str | None, seed) -> str:
    from pmodel_core import manifest as M

    p = m["producer"]
    return M.derivation_key(
        parents=m["parents"],
        params_hash=m["params_hash"],
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=p["tool"],
        tool_version=p["tool_version"],
        engine=p["engine"],
        engine_versions=p["engine_versions"],
        contract_version=m["contract_version"],
        source_digest=source_digest,
        image_digest=p["image_digest"],
        tokenizer_line=m["tokenizer_line"],
        chat_line=m["chat_line"],
        seed=seed,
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
        _recompute_dk(d, m, body, sd, sed) == m["derivation_key"]
        for sd in cands
        for sed in _seeds(body)
    )
    return bad, matched


@needs_real_output
@pytest.mark.parametrize("pat", REAL)
def test_sc00_real_artifact_keys_recompute(pat):
    dirs = _real_dirs(pat)
    if not dirs:
        pytest.skip(f"output/{pat} 없음")
    sized = [
        d for d in dirs if sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) < 3_000_000
    ]
    if not sized:
        pytest.skip("읽기 전용 대조에는 큰 산출물(>3MB)")
    for d in sized:
        bad, _ = check_real(d)
        assert bad == [], f"{d}: {bad}"


# ── 의도한 이월(fixtures/sc00/carryover.json) — D2-0236 ⑦: 옛 ingest 산출물은 다시 만들지 않고 @approved 로 재사용 ──
CARRYOVER = json.loads((FIX / "carryover.json").read_text(encoding="utf-8"))["artifacts"]


def _dk_match(d: Path, source_digest: str | None) -> bool:
    from pmodel_core import manifest as M

    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    body = M.read_resolved_config(d / "resolved_config.yaml")["body"]
    return any(
        _recompute_dk(d, m, body, source_digest, s) == m["derivation_key"] for s in _seeds(body)
    )


@functools.cache
def rev_source_digest(tool: str, rev: str) -> str:
    """커밋 rev 의 tools/<tool>/src 를 `git archive` 로 임시 디렉터리에 꺼내 소스 digest(작업 트리는 건드리지 않음)."""
    import io
    import subprocess
    import tarfile
    import tempfile

    from pmodel_core import manifest as M

    data = subprocess.run(
        ["git", "-C", str(REPO), "archive", "--format=tar", rev, f"tools/{tool}/src"],
        check=True,
        capture_output=True,
    ).stdout
    with tempfile.TemporaryDirectory() as td:
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            tf.extractall(td, filter="data")
        return M.tree_digest([Path(td) / "tools" / tool / "src"], Path(td))


def _sized_dirs(family: str) -> list[tuple[str, Path]]:
    out = []
    for pat in REAL:
        if pat.split("/")[0] != family:
            continue
        for d in _real_dirs(pat):
            if sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) < 3_000_000:
                out.append((pat, d))
    return out


def carryover_problems(
    entries: list[dict], digest_of=rev_source_digest, family: str = "ingest"
) -> list[str]:
    """목록 항목 = 근거 커밋 소스로 반드시 맞음(지금 소스로도 맞으면 목록이 낡음). 목록 밖 = 지금 소스로 맞아야 함 —
    목록의 근거 커밋 소스로만 맞으면 「신고 안 된 이월」. 목록에 있는데 output 에 없으면 목록이 낡음."""
    from pmodel_core import manifest as M

    current = M.tree_digest([REPO / "tools" / family / "src"], REPO)
    by_cid = {e["content_id"]: e for e in entries if e["tool"] == family}
    revs = sorted({e["rev"] for e in CARRYOVER if e["tool"] == family})
    probs, seen = [], set()
    for pat, d in _sized_dirs(family):
        cid = json.loads((d / "manifest.json").read_text(encoding="utf-8"))["content_id"]
        now = _dk_match(d, None) or _dk_match(d, current)
        e = by_cid.get(cid)
        if e is not None:
            seen.add(cid)
            if e["name"] != pat:
                probs.append(f"{pat}/{d.name}: 목록 이름 {e['name']} 과 다름")
            try:
                ok = _dk_match(d, digest_of(e["tool"], e["rev"]))
            except Exception as exc:  # noqa: BLE001 — 근거 커밋을 꺼내지 못함도 실패
                probs.append(f"{pat}/{d.name}: 근거 커밋 {e['rev']} 소스를 꺼내지 못함 — {exc}")
                continue
            if not ok:
                probs.append(
                    f"{pat}/{d.name}: 이월 근거 커밋 {e['rev']} 소스로 derivation_key 가 맞지 않음"
                )
            if now:
                probs.append(f"{pat}/{d.name}: 지금 소스로도 맞음 — 이월 목록이 낡음(항목을 지움)")
        elif not now:
            old = [r for r in revs if _dk_match(d, digest_of(family, r))]
            probs.append(
                f"{pat}/{d.name}: 신고 안 된 이월 — 옛 소스 {old} 로만 맞음(carryover.json 에 근거 결정과 함께 올림)"
                if old
                else f"{pat}/{d.name}: 지금 소스·이월 근거 소스 어느 것으로도 derivation_key 가 맞지 않음"
            )
    probs += [
        f"{e['name']}: 목록에 있으나 output 에 없음({e['content_id'][:24]}…)"
        for c, e in by_cid.items()
        if c not in seen
    ]
    return probs


@needs_real_output
def test_sc00_real_derivation_key_recomputed_for_some_in_each_family():
    """ingest: 모든 (작은) 실제 산출물이 지금 소스로 맞거나, 이월 목록의 근거 커밋 소스로 맞아야 한다(숨은 키 성분 없음).
    다른 도구: 소스가 그 뒤 바뀐 산출물은 다시 셀 수 없으니 일치가 하나 이상."""
    probs = carryover_problems(CARRYOVER)
    print("ingest 이월 대조:", probs or "문제 없음", "— 이월", [e["name"] for e in CARRYOVER])
    assert not probs, probs
    assert _sized_dirs("ingest"), "ingest 실제 산출물이 하나도 대조되지 않음"
    hits = {}
    for pat in REAL:
        if pat.startswith("ingest/"):
            continue
        for d in _real_dirs(pat):
            if sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) >= 3_000_000:
                continue
            bad, ok = check_real(d)
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            hits.setdefault(pat.split("/")[0], []).append(ok or (not bad and compat_ok(m)))
    print("도구별 derivation_key 재계산 일치 또는 [compat] 호환:", hits)
    assert any(any(v) for v in hits.values()), hits


def compat_ok(m: dict, tools_dir: Path | None = None) -> bool:
    """D2-0271 호환 규칙(1단계): 도구가 tool.toml `[compat].compatible_from` 을 선언했고 산출물 manifest 의 contract_version 이 그 판 이상이면 소스 지문이 달라도 「끝남(호환)」.
    (소스 지문이 바뀐 도구의 옛 산출물을 키 재계산 불일치만으로 낡았다고 보지 않는다 — 불일치의 책임이 호환 선언에 있음.)"""
    import tomllib

    tool = m["producer"]["tool"]
    toml = (tools_dir or REPO / "tools") / tool / "tool.toml"
    if not toml.is_file():
        return False
    cf = tomllib.loads(toml.read_text(encoding="utf-8")).get("compat", {}).get("compatible_from")
    return isinstance(cf, int) and int(m.get("contract_version", 0)) >= cf


def test_sc00_compat_judgement_needs_a_declaration_and_a_new_enough_contract(tmp_path):
    """음성 대조: 선언이 없거나 manifest 판이 선언보다 옛것이면 호환이 아님."""
    (tmp_path / "t1").mkdir()
    (tmp_path / "t1" / "tool.toml").write_text(
        "[tool]\nname = 't1'\n\n[compat]\ncompatible_from = 3\n", encoding="utf-8"
    )
    (tmp_path / "t2").mkdir()
    (tmp_path / "t2" / "tool.toml").write_text("[tool]\nname = 't2'\n", encoding="utf-8")
    mk = lambda tool, cv: {"producer": {"tool": tool}, "contract_version": cv}  # noqa: E731
    assert compat_ok(mk("t1", 3), tmp_path) and compat_ok(mk("t1", 5), tmp_path)
    assert not compat_ok(mk("t1", 2), tmp_path), "선언보다 옛 판 산출물이 호환으로 셈됨"
    assert not compat_ok(mk("t2", 9), tmp_path), "선언 없는 도구가 호환으로 셈됨"
    assert not compat_ok(mk("nope", 9), tmp_path)


def _tampered_rev_digest(tool: str, rev: str) -> str:
    """음성 대조용 「다른 커밋의 소스」 — rev 소스 사본의 파일 하나 끝에 한 줄을 더한 digest."""
    import io
    import subprocess
    import tarfile
    import tempfile

    from pmodel_core import manifest as M

    data = subprocess.run(
        ["git", "-C", str(REPO), "archive", "--format=tar", rev, f"tools/{tool}/src"],
        check=True,
        capture_output=True,
    ).stdout
    with tempfile.TemporaryDirectory() as td:
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            tf.extractall(td, filter="data")
        f = sorted((Path(td) / "tools" / tool / "src").rglob("*.py"))[0]
        f.write_text(f.read_text(encoding="utf-8") + "# other commit\n", encoding="utf-8")
        return M.tree_digest([Path(td) / "tools" / tool / "src"], Path(td))


@needs_real_output
@pytest.mark.parametrize("how", ["없는 커밋", "다른 소스의 커밋"])
def test_sc00_negative_carryover_wrong_rev_caught(how):
    """음성 대조: 이월 항목의 근거 커밋을 다른 것으로 바꾸면 항목마다 실패."""
    if how == "없는 커밋":
        entries = [{**e, "rev": "0000000"} for e in CARRYOVER]
        probs = carryover_problems(entries)
    else:
        probs = carryover_problems(CARRYOVER, digest_of=_tampered_rev_digest)
    print(f"음성 대조(이월 커밋 → {how}):", [p[:120] for p in probs])
    assert len([p for p in probs if "근거 커밋" in p]) == len(CARRYOVER), probs


@needs_real_output
def test_sc00_negative_undeclared_carryover_caught():
    """음성 대조: 목록에서 항목 하나를 빼면 그 산출물이 「신고 안 된 이월」로 잡힘."""
    probs = carryover_problems(CARRYOVER[1:])
    print("음성 대조(이월 항목 하나 뺌):", probs)
    assert any(CARRYOVER[0]["name"] in p and "신고 안 된 이월" in p for p in probs), probs


@needs_real_output
def test_sc00_negative_stale_carryover_entry_caught():
    """음성 대조: output 에 없는 content_id 를 목록에 두면 「목록이 낡음」."""
    probs = carryover_problems(
        [*CARRYOVER, {**CARRYOVER[0], "content_id": "merkle:sha256:" + "0" * 64}]
    )
    print("음성 대조(없는 산출물 항목):", probs)
    assert any("output 에 없음" in p for p in probs), probs


@needs_real_output
def test_sc00_negative_real_tampered_params_hash_caught():
    d = _real_dirs("ingest/law-raw")[0]
    bad, matched = check_real(d, tamper="params_hash")
    print("음성 대조(기록 params_hash 변조):", bad, matched)
    assert any("params_hash" in b for b in bad)
    assert not matched
