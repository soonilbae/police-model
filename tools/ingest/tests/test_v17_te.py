# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 17(ingest.md §22.10) 독립 시험(test-engineer) — CF4·RP1·RP3·BK1·BK2.

- CF4: 같은 레시피에서 spine(`plan_stage`) 과 shim(`cli.params_from_run`)이 모든 register run 에 같은 params.
- RP1: 같은 params 면 shim 실행과 `pmodel run register` 가 같은 content_id·derivation_key.
- RP3: spine 이 꾸린 params 꾸러미로 도구를 직접 부를 때 status 파일 규약 키·끝 코드 0·1·2·`--precheck-only`(status 안 씀).
- BK1·BK2: 같은 내용 표본을 코드만 바꿔 다시 돌리면 by_key.jsonl 에 새 키 줄이 붙고 승인 대조 ⓓ 가 통과, 기록이 없거나 content_id 가 다르면 거부; manifest·산출물·_vendor 사본은 바이트 불변.
입력은 지어낸 글(v16_data). 기대값은 이 파일이 계약 문안(spine.md §5.4·ingest.md §22)에서 따로 정한다.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v16_data as D
import v16_lib as X
import v17_lib as U
from pmodel_core import config
from pmodel_core import recipe as R

ROOT = G.ROOT


@pytest.fixture(scope="module")
def shared_tools(tmp_path_factory) -> Path:
    return U.copy_tools(tmp_path_factory.mktemp("v17tools") / "tools")


# ═══════════════════ CF4 — shim 과 spine 이 같은 params ═══════════════════
SHIM_SCRIPT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from pmodel_ingest import cli
rd = Path(sys.argv[2])
out = {}
for run, ro in cli.plan_from_recipe(rd, None):
    p = cli.params_from_run(rd, run, register_only=ro)[0]
    out[run["id"]] = json.dumps(p, sort_keys=True, ensure_ascii=False, default=str)
print(json.dumps(out, ensure_ascii=False))
"""


def shim_params(src: Path, recipe_dir: Path) -> dict[str, str]:
    p = subprocess.run(
        [sys.executable, "-c", SHIM_SCRIPT, str(src), str(recipe_dir)],
        capture_output=True,
        text=True,
        cwd=str(recipe_dir.parent),
    )
    assert p.returncode == 0, p.stderr[-800:]
    return json.loads(p.stdout)


def spine_params(root: Path) -> dict[str, str]:
    b = R.load_bundle(config.load_settings(root))
    return {
        p.run_id: json.dumps(p.params, sort_keys=True, ensure_ascii=False, default=str)
        for p in R.plan_stage(
            b, "register", sample=None, limit=None, run_ids=None, accept_risk=None
        )
        if not p.skipped
    }


@pytest.fixture(scope="module")
def cf4_repo(tmp_path_factory, shared_tools):
    return U.repo_copy(tmp_path_factory.mktemp("cf4"), "r", shared_tools)


def test_cf4_shim_and_spine_give_every_register_run_the_same_params(cf4_repo, shared_tools):
    sp = spine_params(cf4_repo)
    sh = shim_params(shared_tools / "ingest" / "src", cf4_repo / "recipes" / "police")
    assert len(sp) >= 56 and set(sh) == set(sp), (
        f"run 집합이 다름 — shim 만 {sorted(set(sh) - set(sp))[:3]}, spine 만 {sorted(set(sp) - set(sh))[:3]}"
    )
    bad = [k for k in sp if sp[k] != sh[k]]
    assert not bad, (bad[:3], sp[bad[0]][:300], sh[bad[0]][:300]) if bad else None


def test_cf4_negative_control_a_shim_that_drops_a_passthrough_key_is_caught(cf4_repo, tmp_path):
    """음성 대조: 원천 항목 통과 키 목록에서 `review` 를 뺀 shim 사본은 spine 과 params 가 달라진다."""
    root = tmp_path / "tools" / "ingest"
    shutil.copytree(G.TOOL / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    f = root / "src" / "pmodel_ingest" / "cli.py"
    t = f.read_text(encoding="utf-8")
    old = '"review", "origin_parts", "third_party_excerpt"'
    assert old in t, "cli.py 의 통과 키 목록이 바뀜 — 변이를 새로 지어야 함"
    f.write_text(t.replace(old, '"origin_parts", "third_party_excerpt"', 1), encoding="utf-8")
    sp = spine_params(cf4_repo)
    sh = shim_params(root / "src", cf4_repo / "recipes" / "police")
    assert [k for k in sp if sp[k] != sh.get(k)], (
        "통과 키를 뺐는데도 params 가 같음 — 시험이 params 를 대조하고 있지 않음"
    )


# ═══════════════════ RP1 — 같은 params → 같은 content_id·키 ═══════════════════
RP1_CASES = {
    "aihub_civil": (D.build_civil, "files:1"),
    "aihub_mrc151": (D.build_151, "files:1,rows:1"),
}


@pytest.fixture(scope="module")
def rp1(tmp_path_factory, shared_tools):
    base = tmp_path_factory.mktemp("rp1")
    root = U.repo_copy(base, "r", shared_tools)
    rd = root / "recipes" / "police"
    res = {}
    for key, (build, sample) in RP1_CASES.items():
        X.put(root / "corpus", build(rd))
        p, doc = U.spine(root, "run", "register", "--run", key, "--sample", sample, "--json")
        assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:]
        shim_out = base / f"shim_{key}"
        r = G.run_register(
            root / "corpus",
            shim_out,
            base / f"w_{key}",
            recipe=rd,
            args=["--recipe", str(rd), "--out", str(shim_out), "--source", key, "--sample", sample],
            src=shared_tools / "ingest" / "src",
        )  # 같은 순간의 소스 사본 — 구현자가 고치는 중이어도 지문이 같음
        assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]
        res[key] = (root, shim_out, doc)
    return res


@pytest.mark.parametrize("key", list(RP1_CASES))
def test_rp1_spine_run_and_shim_run_give_the_same_content_ids_and_keys(rp1, key):
    root, shim_out, doc = rp1[key]
    a, b = U.arts_of(root / "out", key), U.arts_of(shim_out, key)
    assert set(a) == set(b) == {"raw", "text", "qa"}
    ia, ib = U.ids_of(a), U.ids_of(b)
    for role in ("raw", "text", "qa"):
        assert ia[role][0] == ib[role][0], f"{role}: content_id 가 다름"
        assert ia[role][1] == ib[role][1], (
            f"{role}: derivation_key 가 다름(shim 과 spine 이 같은 params·같은 소스 지문이어야 함)"
        )
    # spine 쪽 run 결과도 같은 산출물을 가리킴
    outs = doc["result"]["runs"][0]["outputs"]
    assert {r: o["content_id"] for r, o in outs.items()} == {
        r: ia[r][0] for r in ("raw", "text", "qa")
    }


def test_rp1_negative_control_a_changed_sample_shape_gives_different_ids(
    rp1, tmp_path, shared_tools
):
    """음성 대조: 같은 원천을 다른 표본 꼴로 돌리면 raw 산출물의 content_id 가 달라진다(대조가 값을 보고 있음)."""
    root, _shim_out, _ = rp1["aihub_civil"]
    rd = root / "recipes" / "police"
    out2 = tmp_path / "o2"
    r = G.run_register(
        root / "corpus",
        out2,
        tmp_path / "w2",
        recipe=rd,
        args=[
            "--recipe",
            str(rd),
            "--out",
            str(out2),
            "--source",
            "aihub_civil",
            "--sample",
            "files:2",
        ],
    )
    assert r.returncode == 0, r.stdout[-800:]
    assert (
        U.ids_of(U.arts_of(out2, "aihub_civil"))["raw"][0]
        != U.ids_of(U.arts_of(root / "out", "aihub_civil"))["raw"][0]
    )


# ═══════════════════ RP3 — status 파일 규약·끝 코드·--precheck-only ═══════════════════
RESERVED = {
    "state",
    "error_type",
    "exit_code",
    "cached",
    "seconds",
    "failures",
    "traceback",
    "sample",
    "message",
}


@pytest.fixture(scope="module")
def rp3(tmp_path_factory, rp1):
    """spine 이 꾸린 params 꾸러미(attempt_001/params.json — 규약의 정본)를 그대로 받아 도구를 직접 부른다."""
    root, _shim_out, _doc = rp1["aihub_civil"]
    bundle = next(
        (root / "out" / "_runs" / "register" / "aihub_civil").glob("attempt_*/params.json")
    )
    base = tmp_path_factory.mktemp("rp3")

    def call(name: str, corpus: Path, *extra: str):
        out, rd = base / f"out_{name}", base / f"rd_{name}"
        r = G.run_register(
            corpus,
            out,
            base / f"w_{name}",
            args=[
                "--params",
                str(bundle),
                "--out",
                str(out),
                "--run-dir",
                str(rd),
                "--corpus-dir",
                str(corpus),
                *extra,
            ],
        )
        return r, out, rd

    return {"root": root, "bundle": bundle, "call": call, "base": base}


def _status(rd: Path) -> dict:
    return json.loads((rd / "status.sample.json").read_text(encoding="utf-8"))


def test_rp3_success_writes_the_protocol_status_keys_and_relative_output_paths(rp3):
    r, out, rd = rp3["call"]("ok", rp3["root"] / "corpus")
    assert r.returncode == 0, r.stdout[-1200:] + r.stderr[-400:]
    st = _status(rd)
    assert st["state"] == "completed" and st["error_type"] is None and st["exit_code"] == 0
    assert isinstance(st["seconds"], (int, float)) and isinstance(st["cached"], dict)
    assert set(st["cached"]) == {"raw", "text", "qa"} and all(
        isinstance(v, bool) for v in st["cached"].values()
    )
    roles = {
        k for k in set(st) - RESERVED if isinstance(st[k], str)
    }  # 도구가 더하는 보조 키(timings·run_estimate)는 객체 — 경로(문자열) 키만 역할
    assert roles == {"raw", "text", "qa"}, (
        f"산출물 경로는 최상위 키 <역할> — 예약 키 밖의 문자열 키 {sorted(roles)}"
    )
    for role in roles:
        assert re.fullmatch(rf"ingest/aihub-civil-{role}/[0-9a-f]{{12}}", st[role]), (
            f"{role}: {st[role]!r} — 출력 루트 기준 상대경로 <도구>/<이름>/<id 12자> 여야 함"
        )
        assert (out / st[role] / "manifest.json").is_file(), (
            "status 의 경로가 가리키는 산출물에 manifest 가 없음(완료 판정은 manifest 유무)"
        )
    assert not (rd / "status.json").exists(), (
        "표본 실행은 status.sample.json 만(전체 실행의 status.json 을 덮지 않음)"
    )


def test_rp3_exit_codes_two_for_input_and_one_for_data_failure(rp3, tmp_path):
    root = rp3["root"]
    # 2: 입력이 모양 표 밖 — 시작 전 검사 실패
    bad = tmp_path / "bad_corpus"
    shutil.copytree(root / "corpus", bad)
    victim = next(p for p in sorted((bad / "lawcorpus").rglob("민사법_*.json")))
    victim.write_text(json.dumps({"unexpected": [1]}), encoding="utf-8")
    r, _out, rd = rp3["call"]("bad", bad)
    assert r.returncode == 2, r.stdout[-800:]
    st = _status(rd)
    assert st["exit_code"] == 2 and st["error_type"] == "precheck" and st["state"] != "completed"
    assert st["failures"] and {"item", "error", "message", "recovery"} <= set(st["failures"][0]), (
        st["failures"][0]
    )
    assert not any(k for k in set(st) - RESERVED if str(st[k]).startswith("ingest/")), (
        "실패인데 산출물 경로를 적음"
    )
    # 1: 읽은 파일이 모두 읽히지 않아 문서를 하나도 못 냄 — 데이터 실패
    cut = tmp_path / "cut_corpus"
    for p in (root / "corpus").rglob("*.json"):
        q = cut / p.relative_to(root / "corpus")
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text(
            '{"info": {"doc_id": "X", "doc_class": "1", "taskType": "01(QA)"}, "taskinfo": {"sentences": ["잘',
            encoding="utf-8",
        )
    r, _out, rd = rp3["call"]("cut", cut)
    assert r.returncode == 1, r.stdout[-900:]
    st = _status(rd)
    assert (
        st["exit_code"] == 1
        and st["state"] == "failed"
        and st["error_type"]
        and st["error_type"] != "precheck"
    )


def test_rp3_precheck_only_writes_no_status_and_still_fails_with_two(rp3, tmp_path):
    r, _out, rd = rp3["call"]("po", rp3["root"] / "corpus", "--precheck-only")
    assert r.returncode == 0, r.stdout[-600:]
    assert (
        not (rd / "status.json").exists()
        and not (rd / "status.sample.json").exists()
        and not list(G.find_artifacts(_out).items())
    ), "--precheck-only 가 상태·산출물을 씀"
    empty = tmp_path / "empty_corpus"
    empty.mkdir()
    r, _out2, rd2 = rp3["call"]("po2", empty, "--precheck-only")
    assert (
        r.returncode == 2
        and not (rd2 / "status.sample.json").exists()
        and not (rd2 / "status.json").exists()
    )


def test_rp3_negative_control_wrong_exit_code_for_precheck_failure_is_caught(rp3, tmp_path):
    """음성 대조: 시작 전 검사 실패의 끝 코드를 1 로 바꾼 도구 사본은 위 시험의 기대(2)를 깬다."""
    dst = tmp_path / "tools" / "ingest" / "src"
    shutil.copytree(G.TOOL / "src", dst, ignore=shutil.ignore_patterns("__pycache__"))
    f = dst / "pmodel_ingest" / "cli.py"
    t = f.read_text(encoding="utf-8")
    old = '"exit_code": 2,  # precheck 실패는 종료코드 2'
    assert old in t, "cli.py 의 precheck 끝 코드 줄이 바뀜 — 변이를 새로 지어야 함"
    f.write_text(
        t.replace(old, '"exit_code": 1,  # precheck 실패는 종료코드 2', 1), encoding="utf-8"
    )
    bad = tmp_path / "bad_corpus"
    shutil.copytree(rp3["root"] / "corpus", bad)
    next(iter(sorted((bad / "lawcorpus").rglob("민사법_*.json")))).write_text(
        json.dumps({"unexpected": [1]}), encoding="utf-8"
    )
    out, rd = tmp_path / "o", tmp_path / "rd"
    r = G.run_register(
        bad,
        out,
        tmp_path / "w",
        src=dst,
        args=[
            "--params",
            str(rp3["bundle"]),
            "--out",
            str(out),
            "--run-dir",
            str(rd),
            "--corpus-dir",
            str(bad),
        ],
    )
    st = json.loads((rd / "status.sample.json").read_text(encoding="utf-8"))
    assert st["exit_code"] != 2, "변이가 효과 없음 — 시험이 status 의 exit_code 를 보고 있지 않음"
    assert r.returncode in (1, 2)


# ═══════════════════ BK1·BK2 — by_key.jsonl 과 승인 대조 ⓓ ═══════════════════
KEY = "aihub_civil"


@pytest.fixture(scope="module")
def bk_world(tmp_path_factory):
    """원 소스로 표본 S1 → 소스 지문만 바뀐(주석 한 줄 — 동작 같음) 소스로 같은 표본 S2. 승인 대조 시험이 이 out 의 사본에서 갈라진다."""
    base = tmp_path_factory.mktemp("bk")
    recipe = X.make_recipe(base / "recipe")
    corpus = X.put(base / "corpus", D.build_civil(recipe))
    out = base / "out"
    s1 = X.ok(X.run(recipe, KEY, corpus, sample="files:1", out=out, tag="s1"))
    before = {k: U.tree_digest(v) for k, v in s1.arts.items()}
    mut = L.copy_src(base / "mut")
    f = mut / "pmodel_ingest" / "qa.py"
    f.write_text(
        f.read_text(encoding="utf-8") + "\n# 소스 지문만 바꾸는 한 줄(동작 같음)\n",
        encoding="utf-8",
    )
    s2 = X.ok(X.run(recipe, KEY, corpus, sample="files:1", out=out, src=mut, tag="s2"))
    return {
        "base": base,
        "recipe": recipe,
        "corpus": corpus,
        "out": out,
        "mut": mut,
        "s1": s1,
        "s2": s2,
        "before": before,
    }


def test_bk2_rerun_with_changed_code_leaves_manifest_and_artifacts_byte_identical(bk_world):
    w = bk_world
    assert {k: v.name for k, v in w["s1"].arts.items()} == {
        k: v.name for k, v in w["s2"].arts.items()
    }, "같은 내용 표본이라 산출물 id 가 같아야(수렴)"
    after = {k: U.tree_digest(v) for k, v in w["s2"].arts.items()}
    assert after == w["before"], (
        "같은 표본을 다시 돌렸더니 산출물(manifest 포함) 바이트가 바뀜 — 산출물은 불변"
    )
    man = G.manifest(w["s2"].arts["raw"])
    lines = U.by_key_lines(w["out"], KEY)
    assert {x["derivation_key"] for x in lines if x["role"] == "raw"} >= {man["derivation_key"]}
    assert len({x["derivation_key"] for x in lines if x["role"] == "raw"}) == 2, (
        "코드만 바꿔 다시 돌렸으면 raw 에 새 키 줄이 하나 더 붙어야 함"
    )
    for role in ("raw", "text", "qa"):
        mine = [x for x in lines if x["role"] == role]
        assert (
            len(mine) == 2
            and mine[0]["content_id"]
            == mine[1]["content_id"]
            == G.manifest(w["s2"].arts[role])["content_id"]
        )
        assert (
            set(mine[0]) == {"derivation_key", "role", "content_id", "sample", "ts"}
            and mine[0]["sample"] is True
        )


def test_bk2_vendor_manifest_copies_are_unchanged_for_every_tool():
    """모든 도구의 `_vendor/manifest.py` 사본이 기준 커밋(HEAD)과 바이트 같음 — 바뀌면 모든 도구의 소스 지문(= 승인·키)이 바뀐다."""
    checked = 0
    for p in sorted((ROOT / "tools").glob("*/src/*/_vendor/manifest.py")):
        rel = p.relative_to(ROOT)
        g = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"], capture_output=True)
        if g.returncode != 0:
            continue
        checked += 1
        assert g.stdout == p.read_bytes(), f"{rel} 가 HEAD 와 다름"
    assert checked >= 4, f"사본이 {checked} 개뿐 — 도구 수가 줄었거나 경로가 바뀜"


def _full_with_approval(w, tmp_path, *, tamper=None, src=None, name="x"):
    out = tmp_path / f"out_{name}"
    shutil.copytree(w["out"], out)
    rid = w["s1"].arts["raw"].name
    if tamper:
        tamper(out / "_runs" / "register" / KEY / "by_key.jsonl")
    (w["recipe"] / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    {KEY}: D2-0277@{rid}\n", encoding="utf-8"
    )
    try:
        return X.run(w["recipe"], KEY, w["corpus"], out=out, src=src, tag=name)
    finally:
        (w["recipe"] / "config.local.yaml").unlink(missing_ok=True)


def _refused(r) -> bool:
    return r.proc.returncode == 2 and "full_run_not_approved" in X.text_of(r)


def test_bk1_approval_passes_after_the_same_sample_is_rerun_with_changed_code(bk_world, tmp_path):
    r = _full_with_approval(bk_world, tmp_path, src=bk_world["mut"], name="ok")
    X.ok(r)
    assert {"raw", "text", "qa"} <= set(r.arts)


def test_bk1_without_the_by_key_record_the_approval_is_refused(bk_world, tmp_path):
    r = _full_with_approval(
        bk_world, tmp_path, src=bk_world["mut"], name="nolog", tamper=lambda p: p.unlink()
    )
    assert _refused(r), X.text_of(r)[-800:]
    assert not (bk_world["recipe"] / "config.local.yaml").exists()


def test_bk1_a_by_key_line_pointing_at_another_content_id_is_refused(bk_world, tmp_path):
    def swap(p: Path) -> None:
        lines = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        for x in lines:
            if x["role"] == "raw":
                x["content_id"] = "merkle:sha256:" + "0" * 64
        p.write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8"
        )

    r = _full_with_approval(bk_world, tmp_path, src=bk_world["mut"], name="swap", tamper=swap)
    assert _refused(r), X.text_of(r)[-800:]


def test_bk1_unchanged_code_needs_no_by_key_record(bk_world, tmp_path):
    """짝(대조군): 코드가 안 바뀌었으면 manifest 의 키가 그대로 맞아 by_key 기록이 없어도 통과 — by_key 는 코드가 바뀐 때의 보충 증거일 뿐."""
    r = _full_with_approval(bk_world, tmp_path, name="same", tamper=lambda p: p.unlink())
    X.ok(r)
