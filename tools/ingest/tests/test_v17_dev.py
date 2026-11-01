# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 한글 문장
"""ingest 계약 판 17(ingest.md §22 — P1 마무리 묶음) 구현자(tool-builder)의 최소 자기 시험.

실행 규약(`--params` 꾸러미·`--run-dir`)·by_key.jsonl·승인 대조 ⓓ·shim 설정 로더(config.yaml ⊕ config/*.yaml)·작은 결함 둘(빈 발화 건너뛰기·위키문헌 헌재 결정).
계약 시험 22.10 의 본격 판은 test-engineer 몫이다(여기는 구현이 돌고 핵심 칸이 맞는지만).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import ingest_golden_lib as G
import pytest
import zstandard

HERE = Path(__file__).resolve().parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE / "fixtures" / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = _load("make_v16", "v16_dev/make_v16.py")
REAL = G.ROOT / "recipes" / "police"


def _jl(art: Path, sub: str) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / sub).glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def _arts(out: Path, key: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    return {k: G.one(a, f"{stem}-{k}") for k in ("raw", "text", "qa") if f"{stem}-{k}" in a}


def _copy_recipe(dst: Path) -> Path:
    shutil.copytree(
        REAL,
        dst,
        ignore=shutil.ignore_patterns("config.local.yaml", "pilots", "ledger", "__pycache__"),
    )
    return dst


def _shim(
    tmp: Path,
    key: str,
    sample: str,
    *,
    tag: str,
    recipe: Path = REAL,
    src: Path | None = None,
    out: Path | None = None,
    precheck: bool = False,
    corpus: Path | None = None,
    build: bool = True,
):
    corpus = corpus or (tmp / "corpus")
    if build:
        MK.build(corpus, key)
    out = out or (tmp / f"out_{tag}")
    args = ["--recipe", str(recipe), "--out", str(out), "--source", key]
    if sample:
        args += ["--sample", sample]
    if precheck:
        args.append("--precheck-only")
    return G.run_register(corpus, out, tmp / f"work_{tag}", recipe=recipe, args=args, src=src), out


@pytest.fixture(scope="module")
def tmp(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("v17")


@pytest.fixture(scope="module")
def shim_rag(tmp):
    r, out = _shim(tmp, "aihub_rag", "rows:1", tag="rag")
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    return out, _arts(out, "aihub_rag")


# ═══════════════════ ① 실행 규약 — 같은 params 면 같은 content_id·키 ═══════════════════
def _bundle(raw_dir: Path, path: Path, **over) -> Path:
    """산출물의 resolved_config.yaml 본문에서 spine 꾸러미 꼴(spine.md §5.4)을 만든다."""
    text = (raw_dir / "resolved_config.yaml").read_text(encoding="utf-8")
    body = json.loads(
        "".join(ln for ln in text.splitlines(True) if not ln.lstrip().startswith("#"))
    )
    stem = body["params"]["source"].replace("_", "-")
    doc = {
        "bundle_version": 1,
        "params": {**body["params"], **over},
        "source_review": body.get("source_review"),
        "origin": {},
        "recipe": {},
        "outputs": {"raw": f"{stem}-raw", "text": f"{stem}-text", "qa": f"{stem}-qa"},
        "stage": "register",
        "run_id": body["params"]["source"],
    }
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return path


def test_protocol_run_gives_same_content_ids_and_keys_and_writes_run_dir(tmp, shim_rag):
    _out, a = shim_rag
    bundle = _bundle(a["raw"], tmp / "bundle_rag.json")
    out2, run_dir = tmp / "out_proto", tmp / "out_proto" / "_runs" / "register" / "aihub_rag"
    r = G.run_register(
        tmp / "corpus",
        out2,
        tmp / "work_proto",
        args=[
            "--params",
            str(bundle),
            "--out",
            str(out2),
            "--run-dir",
            str(run_dir),
            "--corpus-dir",
            str(tmp / "corpus"),
        ],
    )
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    b = _arts(out2, "aihub_rag")
    for role in ("raw", "text", "qa"):
        ma, mb = G.manifest(a[role]), G.manifest(b[role])
        assert ma["content_id"] == mb["content_id"], role
        assert ma["derivation_key"] == mb["derivation_key"], (
            f"{role}: shim 과 spine 실행 규약이 같은 키"
        )
    st = json.loads((run_dir / "status.sample.json").read_text(encoding="utf-8"))
    assert (
        st["state"] == "completed"
        and st["exit_code"] == 0
        and st["cached"] == {"raw": False, "text": False, "qa": False}
    )
    for role in ("raw", "text", "qa"):
        assert (
            st[role].startswith(f"ingest/aihub-rag-{role}/")
            and len(st[role].rsplit("/", 1)[1]) == 12
        ), "protocol 1: 출력 루트 기준 상대경로 <도구>/<이름>/<id 12자>"
    lines = [
        json.loads(x) for x in (run_dir / "by_key.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [x["role"] for x in lines] == ["raw", "text", "qa"] and all(
        x["sample"] is True for x in lines
    )
    assert {x["role"]: x["derivation_key"] for x in lines} == {
        k: G.manifest(b[k])["derivation_key"] for k in ("raw", "text", "qa")
    }
    assert all(set(x) == {"derivation_key", "role", "content_id", "sample", "ts"} for x in lines)


def test_protocol_precheck_only_writes_no_status_and_failure_exit_codes(tmp, shim_rag):
    _out, a = shim_rag
    bundle = _bundle(a["raw"], tmp / "bundle_rag2.json")
    out3, rd = tmp / "out_proto2", tmp / "run_dir2"
    r = G.run_register(
        tmp / "corpus",
        out3,
        tmp / "work_proto2",
        args=[
            "--params",
            str(bundle),
            "--out",
            str(out3),
            "--run-dir",
            str(rd),
            "--corpus-dir",
            str(tmp / "corpus"),
            "--precheck-only",
        ],
    )
    assert (
        r.returncode == 0
        and not (rd / "status.json").exists()
        and not (rd / "status.sample.json").exists()
    )
    bad = _bundle(
        a["raw"], tmp / "bundle_bad.json", adapter="nope"
    )  # precheck·설정 실패 = 끝 코드 2, status 에 규약 키
    r = G.run_register(
        tmp / "corpus",
        out3,
        tmp / "work_proto3",
        args=[
            "--params",
            str(bad),
            "--out",
            str(out3),
            "--run-dir",
            str(rd),
            "--corpus-dir",
            str(tmp / "corpus"),
        ],
    )
    assert r.returncode == 2
    st = json.loads((rd / "status.sample.json").read_text(encoding="utf-8"))
    assert (
        st["state"] in ("failed", "precheck_failed")
        and st["exit_code"] == 2
        and st["error_type"] == "precheck"
        and st["failures"]
    )


# ═══════════════════ ② by_key.jsonl — 승인 대조 ⓓ (H10 (ii)) ═══════════════════
def _mutated_src(tmp: Path, name: str, marker: str) -> Path:
    dst = tmp / name
    if not dst.exists():
        shutil.copytree(G.TOOL / "src", dst, ignore=shutil.ignore_patterns("__pycache__"))
        p = dst / "pmodel_ingest" / "qa.py"
        p.write_text(
            p.read_text(encoding="utf-8") + f"\n# {marker}\n", encoding="utf-8"
        )  # 소스 지문만 바뀜(동작 같음)
    return dst


def test_approval_survives_same_sample_rerun_with_changed_source(tmp):
    corpus = tmp / "corpus_bk"
    out = tmp / "out_bk"
    r, _ = _shim(tmp, "aihub_rag", "rows:1", tag="bk1", out=out, corpus=corpus)
    assert r.returncode == 0, r.stdout[-1200:]
    a = _arts(out, "aihub_rag")
    raw12 = G.manifest(a["raw"])["content_id"].split(":")[-1][:12]
    man_before = (a["raw"] / "manifest.json").read_bytes()
    recipe = _copy_recipe(tmp / "recipe_bk")
    (recipe / "config.local.yaml").write_text(
        f"sources:\n  full_run_approval:\n    aihub_rag: D2-0001@{raw12}\n", encoding="utf-8"
    )  # 시험 사본의 표본 id(진짜 승인 값 아님)
    src_a = _mutated_src(tmp, "src_bk_a", "bk-a")
    # 코드만 바뀐 뒤 같은 표본을 다시 돌림 → 같은 내용이라 산출물로 수렴하고 by_key.jsonl 에 새 키 줄
    r, _ = _shim(tmp, "aihub_rag", "rows:1", tag="bk2", out=out, corpus=corpus, src=src_a)
    assert r.returncode == 0, r.stdout[-1200:]
    assert (a["raw"] / "manifest.json").read_bytes() == man_before, "BK2: 산출물·manifest 는 불변"
    lines = [
        json.loads(x)
        for x in (out / "_runs" / "register" / "aihub_rag" / "by_key.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert (
        len({x["derivation_key"] for x in lines if x["role"] == "raw"}) == 2
        and len({x["content_id"] for x in lines if x["role"] == "raw"}) == 1
    )
    # 승인 대조 ⓓ: 지금 도구로 다시 센 키가 by_key.jsonl 에 있어 통과(전체 실행 precheck)
    r, _ = _shim(
        tmp,
        "aihub_rag",
        "",
        tag="bk3",
        out=out,
        corpus=corpus,
        src=src_a,
        recipe=recipe,
        precheck=True,
    )
    assert r.returncode == 0 and "full_run_not_approved" not in r.stdout + r.stderr, (
        r.stdout[-1500:] + r.stderr[-600:]
    )
    # 음성: 코드를 또 바꾸고 표본을 다시 돌리지 않으면 by_key.jsonl 에 그 키가 없음 → 거부
    src_b = _mutated_src(tmp, "src_bk_b", "bk-b")
    r, _ = _shim(
        tmp,
        "aihub_rag",
        "",
        tag="bk4",
        out=out,
        corpus=corpus,
        src=src_b,
        recipe=recipe,
        precheck=True,
    )
    assert (
        r.returncode == 2
        and "full_run_not_approved" in r.stdout + r.stderr
        and "by_key.jsonl" in r.stdout + r.stderr
    )


# ═══════════════════ ③ shim 설정 로더 — config.yaml ⊕ config/*.yaml ═══════════════════
def _cli():
    from pmodel_ingest import cli

    return cli


def _w(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_loader_layers_override_and_origin(tmp_path):
    cli = _cli()
    r = tmp_path / "r"
    _w(r / "config.yaml", "common:\n  a: 1\nsources:\n  use:\n    x: true\n")
    _w(
        r / "config" / "ingest.yaml",
        "sources:\n  full_run_approval:\n    x: null\nqa:\n  collect: all\n",
    )
    _w(r / "config" / "mix.yaml", "replay:\n  channel: kor\n")
    _w(r / "config.local.yaml", "qa:\n  collect: police_only\n")
    assert cli.config_value(r, "common", "a") == ("1", "config")
    assert cli.config_value(r, "sources", "use", "x") == ("true", "config")
    assert cli.config_value(r, "replay", "channel") == ("kor", "config:mix.yaml")
    assert cli.config_value(r, "qa", "collect") == ("police_only", "config_local"), (
        "config.local 이 마지막에 덮음"
    )
    assert cli.config_value(r, "none", "such") == (None, "tool_default")
    cli.check_config_duplicates(r)  # sources 처럼 키 집합이 겹치지 않는 매핑은 통과
    cli.check_config_local(r)


def test_loader_rejects_same_key_in_two_files_and_local_unknown_key(tmp_path):
    cli = _cli()
    r = tmp_path / "r"
    _w(r / "config.yaml", "qa:\n  collect: all\n")
    _w(r / "config" / "ingest.yaml", "qa:\n  collect: all\n")
    with pytest.raises(cli.CliError) as e:
        cli.check_config_duplicates(r)
    assert "config_duplicate_key" in str(e.value.message) and "qa.collect" in str(e.value.message)
    r2 = tmp_path / "r2"  # 잎과 그 잎을 가진 매핑이 두 파일에 걸쳐도 거부
    _w(r2 / "config.yaml", "qa: 3\n")
    _w(r2 / "config" / "ingest.yaml", "qa:\n  collect: all\n")
    with pytest.raises(cli.CliError):
        cli.check_config_duplicates(r2)
    r3 = tmp_path / "r3"
    _w(r3 / "config.yaml", "a:\n  b: 1\n")
    _w(r3 / "config" / "x.yaml", "c:\n  d: 2\n")
    _w(r3 / "config.local.yaml", "c:\n  zz: 9\n")  # 나눈 파일의 키도 local 의 기준 — 없는 키는 거부
    with pytest.raises(cli.CliError):
        cli.check_config_local(r3)
    _w(r3 / "config.local.yaml", "c:\n  d: 9\n")
    cli.check_config_local(r3)


def test_every_register_run_resolves_its_config_keys_in_the_real_recipe():
    """나눈 뒤 shim 이 옛 단일 파일만 읽으면 절이 비어 실패 — params_from_config 가 가리키는 모든 키가 합친 층에서 값을 가져야 한다."""
    cli = _cli()
    cli.check_config_duplicates(REAL)
    missing = []
    for run in cli.recipe_runs(REAL):
        for _k, dotted in (run.get("params_from_config") or {}).items():
            val, layer = cli.config_value(REAL, *str(dotted).split("."))
            if (
                val is None
                and layer == "tool_default"
                and not str(dotted).startswith("sources.full_run_approval.")
            ):
                missing.append((run.get("id"), dotted))
    assert not missing, missing[:5]


# ═══════════════════ ④ 작은 결함 — 빈 발화·헌재 결정(새 파라미터, 기본값 = 지금 동작) ═══════════════════
def _ctx(shape: str, **kw):
    from pmodel_ingest.adapters import jsonqa as qa_mod

    return qa_mod, qa_mod.Ctx(
        source="s",
        shape=shape,
        rel="a/TECH-1.json",
        pos=1,
        split="none",
        origin_method="human",
        origin_model=None,
        raw_id="r",
        raw_sha="x",
        fctx={},
        **kw,
    )


def test_empty_utterance_default_is_error_and_drop_keeps_the_session():
    row = MK.tech(
        "TECH-1.json",
        "M1",
        [
            ("speaker1", "질문", None),
            ("speaker2", "   ", None),
            ("speaker1", "다시 질문", None),
            ("speaker2", "답", None),
        ],
    )
    qa_mod, c = _ctx("session_dialog")
    with pytest.raises(qa_mod.RowErr):  # 지금 동작 — 빈 발화 하나가 세션 전체를 형식 오류로
        qa_mod.build(c, row)
    qa_mod, c = _ctx("session_dialog", empty_message="drop")
    b = qa_mod.build(c, row)
    rec = b.recs[0]
    msgs = rec["dialogue"]["messages"]
    assert [m["pos"] for m in msgs] == [0, 1, 2] and [m["turn"] for m in msgs] == [1, 3, 4], (
        "pos 는 실린 메시지로 0 부터, 원천 차례는 turn 에 그대로"
    )
    assert (
        "empty_message_dropped" in rec["triage"]["flags"]
        and rec["triage"]["exclude_reason"] is None
    )
    allempty = MK.tech("TECH-2.json", "M2", [("speaker1", " ", None), ("speaker2", "", None)])
    with pytest.raises(qa_mod.RowErr):
        qa_mod.build(c, allempty)


def test_empty_message_default_leaves_params_hash_unchanged():
    from pmodel_ingest.params import ADDED_PARAMS_OMIT_IF_DEFAULT, RegisterParams

    assert {"empty_message", "title_case_scope"} <= set(ADDED_PARAMS_OMIT_IF_DEFAULT)
    f = RegisterParams.model_fields
    assert f["empty_message"].default is None and f["title_case_scope"].default is None


def test_wiki_title_filter_court_only_keeps_constitutional_decisions():
    from pmodel_ingest.adapters import jsonrec as J

    def row(title):
        return {"data_institution": "위키문헌", "data_title": title}

    for t, want_all, want_court in (
        ("2008다1234", True, True),
        ("2019헌마123", True, False),
        ("2006헌바1", True, False),
        ("형사소송법", False, False),
    ):
        assert J.is_title_case(row(t)) is want_all and J.is_title_case(row(t), "all") is want_all, t
        assert J.is_title_case(row(t), "court_only") is want_court, t
    assert J.is_title_case({"data_institution": "정책브리핑", "data_title": "2008다1234"}) is False


def test_empty_message_end_to_end_with_independent_recount(tmp):
    """빈 발화가 든 세션을 drop 으로 끝까지 — 독립 재집계(jsonqachecks)·표식 재계산(turn 빈자리)이 통과해야 한다."""
    from pmodel_ingest import source_set

    corpus = tmp / "corpus_empty"
    base = corpus / MK.TECH
    empty = MK.tech(
        "X",
        "ME",
        [
            ("speaker1", "질문 하나", None),
            ("speaker2", " ", None),
            ("speaker1", "둘째 질문", None),
            ("speaker2", "답변 하나", MK.REF_A),
        ],
    )
    for i in range(5):
        MK.jd(
            base / f"TECH-10{i}.json",
            MK.tech(
                f"TECH-10{i}.json",
                f"M10{i}",
                [("speaker1", "질문", None), ("speaker2", "답", None)],
            ),
        )
    # 빈 발화 파일이 표본(files:5 / 6)에 반드시 들도록 이름을 고름(경로 해시 순)
    for k in range(40):
        name = f"TECH-9{k:02d}.json"
        files = sorted(base.glob("TECH-*.json")) + [base / name]
        picked = source_set.pick(files, corpus, {"files": 5})
        if base / name in picked:
            break
    else:
        pytest.fail("표본에 드는 이름을 못 찾음")
    MK.jd(base / name, {**empty, "FileInfo": {"filename": name}})
    recipe = _copy_recipe(tmp / "recipe_empty")
    ry = recipe / "recipe.yaml"
    y = ry.read_text(encoding="utf-8")
    anchor = "          qa_extract: qa.collect\n        outputs:\n          raw: aihub-tech-multisession-raw"
    assert anchor in y
    ry.write_text(
        y.replace(
            anchor,
            "          qa_extract: qa.collect\n          empty_message: qa.tech_empty_message\n        outputs:\n          raw: aihub-tech-multisession-raw",
            1,
        ),
        encoding="utf-8",
    )
    for cf in [
        recipe / "config.yaml",
        *sorted((recipe / "config").glob("*.yaml")),
    ]:  # `qa:` 절이 있는 설정 파일(나누기 전후 모두)에 새 키
        c = cf.read_text(encoding="utf-8")
        if "\nqa:\n" in "\n" + c:
            cf.write_text(
                ("\n" + c).replace("\nqa:\n", "\nqa:\n  tech_empty_message: drop\n", 1)[1:],
                encoding="utf-8",
            )
            break
    else:
        pytest.fail("qa 절을 못 찾음")
    out = tmp / "out_empty"
    args = [
        "--recipe",
        str(recipe),
        "--out",
        str(out),
        "--source",
        "aihub_tech_multisession",
        "--sample",
        "files:5",
    ]
    r = G.run_register(corpus, out, tmp / "work_empty", recipe=recipe, args=args)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-800:]
    a = _arts(out, "aihub_tech_multisession")
    rec = next(x for x in _jl(a["qa"], "records") if x["metadata"]["src_item_id"] == name[:-5])
    assert "empty_message_dropped" in rec["triage"]["flags"] and [
        m["turn"] for m in rec["dialogue"]["messages"]
    ] == [1, 3, 4]
    assert G.measures(a["qa"])["ingest.qa_flag_counts"].get("empty_message_dropped") == 1


def test_source_digest_files_are_stable_text():
    """소스 지문 대상(tools/ingest/src)에 __pycache__·임시 파일 말고 py 만 있다 — 지문이 시험 부산물로 흔들리지 않음."""
    odd = [
        p
        for p in (G.TOOL / "src").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".py"
    ]
    assert not odd, odd[:3]
    assert hashlib.sha256(b"").hexdigest()


def test_spine_run_register_matches_shim_content_ids_and_keys(tmp, shim_rag):
    """RP1(실제): `pmodel run register` 가 도구를 실행 규약(protocol 1)으로 띄워 shim 과 같은 content_id·derivation_key 를 낸다."""
    import os
    import subprocess

    exe = G.ROOT / ".venv" / "bin" / "pmodel"
    if not exe.is_file():
        pytest.skip("pmodel 실행 파일 없음")
    _out, a = shim_rag
    out2, work2 = tmp / "out_spine", tmp / "work_spine"
    work2.mkdir()
    env = {
        **os.environ,
        "PMODEL_CORPUS": str(tmp / "corpus"),
        "PMODEL_OUTPUT": str(out2),
        "PMODEL_WORK": str(work2),
        "UV_OFFLINE": "1",
    }
    r = subprocess.run(
        [str(exe), "run", "register", "--run", "aihub_rag", "--sample", "rows:1"],
        capture_output=True,
        text=True,
        cwd=str(G.ROOT),
        env=env,
        timeout=300,
    )
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    b = _arts(out2, "aihub_rag")
    for role in ("raw", "text", "qa"):
        ma, mb = G.manifest(a[role]), G.manifest(b[role])
        assert (
            ma["content_id"] == mb["content_id"] and ma["derivation_key"] == mb["derivation_key"]
        ), role
    assert (out2 / "_runs" / "register" / "aihub_rag" / "by_key.jsonl").is_file() and list(
        (out2 / "_runs" / "register" / "aihub_rag").glob("attempt_*")
    )


# ═══════════════════ ② 독해 중복 레코드 — drop_duplicate_records(기본 꺼짐 = 지금 출력) ═══════════════════
def _mrc_corpus(corpus: Path) -> None:
    base = corpus / MK.MRC151
    d1 = MK.mrc_doc(
        "F1",
        "C1",
        "금융 문서 첫 문단입니다 숫자 38 입니다.",
        [MK.mrc_q("Q1", 1, "무슨 숫자?", "38", 18), MK.mrc_q("Q1b", 1, "또 무슨 숫자?", "38", 18)],
    )
    d2 = MK.mrc_doc("F2", "C2", "둘째 문서 글.", [MK.mrc_q("Q2", 1, "무엇?", "글", 7)])
    d4 = MK.mrc_doc("F4", "C4", "넷째 문서 글.", [MK.mrc_q("Q4", 1, "무엇?", "글", 7)])
    MK.jd(
        base / "TL_span_extraction.json", {"Dataset": {}, "data": [d1, d2, d1, d4]}
    )  # 셋째 = 첫째와 같은 레코드(rows:3 이라 넷째는 읽지 않음)
    MK.jd(
        base / "VL_span_extraction.json",
        {
            "Dataset": {},
            "data": [
                MK.mrc_doc("F9", "C9", "검증 문서 글.", [MK.mrc_q("Q9", 1, "무엇?", "글", 7)]),
                MK.mrc_doc("F8", "C8", "여덟째 문서 글.", [MK.mrc_q("Q8", 1, "무엇?", "글", 8)]),
            ],
        },
    )


def test_drop_duplicate_records_off_by_default_and_counts_when_on(tmp):
    corpus = tmp / "corpus_dup"
    _mrc_corpus(corpus)
    # 기본(꺼짐): 중복 레코드의 문항도 기록으로 — 지금 출력
    r, out0 = _shim(tmp, "aihub_mrc151", "rows:3", tag="dup_off", corpus=corpus, build=False)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    a0 = _arts(out0, "aihub_mrc151")
    ids0 = sorted(x["id"] for x in _jl(a0["qa"], "records"))
    assert (
        len(ids0) == 7
        and G.measures(a0["qa"])["ingest.ledger"]["records_excluded"]["duplicate_record"] == 0
        and any(i.endswith(":2") for i in ids0)
    )
    # 켬: 둘째 레코드(내용 같음)를 문서·문항 없이 duplicate_record 로
    recipe = _copy_recipe(tmp / "recipe_dup")
    ry = recipe / "recipe.yaml"
    y = ry.read_text(encoding="utf-8")
    anchor = "      - id: aihub_mrc151"
    assert anchor in y
    i = y.index(anchor)
    j = y.index("        params_from_config:\n", i) + len("        params_from_config:\n")
    ry.write_text(
        y[:j] + "          drop_duplicate_records: qa.mrc_drop_duplicates\n" + y[j:],
        encoding="utf-8",
    )
    for cf in [recipe / "config.yaml", *sorted((recipe / "config").glob("*.yaml"))]:
        c = "\n" + cf.read_text(encoding="utf-8")
        if "\nqa:\n" in c:
            cf.write_text(
                c.replace("\nqa:\n", "\nqa:\n  mrc_drop_duplicates: true\n", 1)[1:],
                encoding="utf-8",
            )
            break
    else:
        pytest.fail("qa 절을 못 찾음")
    r, out1 = _shim(
        tmp, "aihub_mrc151", "rows:3", tag="dup_on", corpus=corpus, recipe=recipe, build=False
    )
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-800:]
    a1 = _arts(out1, "aihub_mrc151")
    recs1 = _jl(a1["qa"], "records")
    assert len(recs1) == 5 and not any(x["id"].endswith(":2") for x in recs1), (
        "중복 레코드의 문항 둘이 빠짐"
    )
    for role in ("text", "qa"):
        led = G.measures(a1[role])["ingest.ledger"]
        assert led["records_excluded"]["duplicate_record"] == 1 and led["records_read"] == 5, (
            role,
            led,
        )
    assert len(_jl(a1["text"], "documents")) == len({x["doc_ref"]["doc_id"] for x in recs1})
    # 켠 산출물은 기본 산출물과 params 가 달라 별개(정체가 다름) — 기본 값 산출물의 content_id 는 위 기본 실행과 같은 파라미터라 불변
    assert G.manifest(a0["qa"])["content_id"] != G.manifest(a1["qa"])["content_id"]
