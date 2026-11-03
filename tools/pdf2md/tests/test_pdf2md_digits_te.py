# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문장, 늦은 import
"""pdf2md 계약 판 3 — 명령 `digits`(prep.md §17.21) 최소 자기 시험(구현자). 계약·골든·음성 대조 전수는 test-engineer 몫.

보는 것: ① 이식 함수가 조사 회차의 같은 이름 함수와 같은 값(자체 시험 다섯 + 묶음 번호) ② 합성 PDF·손으로 지은 md 산출물로 종단 —
양성(숫자가 빠진 쪽 → recall 0), 음성(온전한 쪽 → 1.0, 같은 글자층 이웃 쪽을 합치면 1.0 / 따로 재면 0.5), 문턱 미만 → null
③ 두 번 돌려 해시 같음 · 죽였다 재개해도 같음 ④ 음성 대조: 다른 raw·바뀐 PDF·표본 md 를 전체 실행에 ⑤ convert 쪽이 안 바뀜(판 2 호환 근거).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pdf2md_te_lib as L
import pytest

ROOT = L.ROOT
SRC = L.SRC
MK = L.MK
RAW = L.RAW
sys.path.insert(0, str(SRC))

from pmodel_pdf2md import digits as DG  # noqa: E402
from pmodel_pdf2md import params as PRM  # noqa: E402
from pmodel_pdf2md import render as R  # noqa: E402

A = "표 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6"
RESEARCH = ROOT / "work/research/2026-11-01_cleaning/rules_candidates.py"


# ═══════════════════ ① 순수 함수 ═══════════════════
def test_ported_function_keeps_the_research_self_tests():
    """rules_candidates.py 의 자체 시험(3. 숫자 재현율) 다섯 줄 그대로."""
    f = DG.digit_recall_pages
    assert f([A], [A]) == [1.0]
    assert f([A], ["표"]) == [0.0]
    assert f([A, A], ["표 1 2 3 4 5 6 7 8", "9 0 1 2 3 4 5 6"]) == [1.0, 1.0]
    assert f(["적음 1 2"], ["x"]) == [None]


@pytest.mark.skipif(
    not RESEARCH.is_file(), reason="조사 회차 스크립트(work/, git 제외)가 이 기계에 없음"
)
def test_ported_function_equals_the_research_function_on_mixed_inputs():
    spec = importlib.util.spec_from_file_location("rules_candidates", RESEARCH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    layers = [A, A, "", "", "가나 7", A + " 9", A + " 9", A + " 9", "x"]
    outs = [A, "표", "1 2", "", "7", A, "9", "", "1"]
    for m in (1, 3, 15, 30):
        assert DG.digit_recall_pages(layers, outs, m) == mod.digit_recall_pages(layers, outs, m)


def test_groups_number_and_adjacency():
    """묶음 번호는 1 부터, 같은 글자층 이웃 쪽만 묶음(쪽 번호가 끊기면 같은 글자층이어도 갈림), 빈 글자층은 묶지 않음."""
    got = DG.digit_groups([A, A, A, "", ""], [A, "", "", "", ""], 15, [4, 5, 7, 8, 9])
    assert [g["group"] for g in got] == [1, 1, 2, 3, 4]
    assert got[0]["recall"] == got[1]["recall"] == 1.0 and got[2]["recall"] == 0.0
    assert got[0]["layer_digits"] == 16 and got[0]["out_digits"] == 16 and got[3]["recall"] is None


# ═══════════════════ ② 종단(합성 PDF + 손으로 지은 md 산출물) ═══════════════════
P1 = "T 12 34 56 78 90 12 34 56"  # 숫자 16
P2 = "U 98 76 54 32 10 98 76 54"  # 숫자 16 — 쪽 2·3 은 글자층이 같음
P4 = "n 1 2"  # 숫자 2 < 15
P5 = "z 11 22 33 44 55 66 77 88"  # 숫자 16 — md 에서 숫자를 뺌
PAGES = [P1, P2, P2, P4, P5]
OUT = {  # 쪽 → md 의 그 쪽 본문(숫자 다중집합이 어떻게 겹치는지가 기대값)
    1: P1,
    2: "U 98 76 54 32",  # 쪽 2·3 을 합치면 P2 전부(1.0), 따로 재면 각각 0.5
    3: "10 98 76 54",
    4: P4,
    5: "z 숫자없음",
}
EXPECT = {
    1: (1, 16, 16, 1.0),
    2: (2, 16, 16, 1.0),
    3: (2, 16, 16, 1.0),
    4: (3, 2, 2, None),
    5: (4, 16, 0, 0.0),
}


def make_pdf(name: str, pages: list[str]) -> bytes:
    d = MK.Doc(name)
    d.font_t3("K1", MK.allchars(*pages))
    for t in pages:
        d.page(MK.line(d, 56, 780, t))
    return d.build()


def write_md(
    out: Path, raw_ref: dict, docs: list[dict], *, name: str = "synth-md", sample=None
) -> dict:
    """손으로 지은 md_docs 산출물(변환을 돌리지 않음 — 쪽 본문을 시험이 정함). raw 부모 하나. 돌려줌: md 참조 {ref, content_id, path}."""
    m = RAW._core()
    w = m.ArtifactWriter(out, tool="pdf2md", name=name)
    import zstandard

    (w.path / "documents").mkdir()
    lines = [
        json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"
        for d in docs
    ]
    (w.path / "documents/shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor(level=3).compress(b"".join(lines))
    )
    params = {"raw": raw_ref, "sample": sample, "limit": None}
    body = {
        "tool": "pdf2md",
        "tool_version": "0.0.0",
        "role": "md",
        "command": "convert",
        "contract_version": 2,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    m.write_resolved_config(w.path, body=body)
    (w.path / m.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    final = w.commit(
        {
            "contract_version": 2,
            "resumed_from": None,
            "derivation_key": "sha256:"
            + hashlib.sha256(
                json.dumps([name, [d["id"] for d in docs], sample]).encode()
            ).hexdigest(),
            "name": name,
            "type": "md_docs",
            "provenance_class": "human",
            "parents": [{"role": "raw", "content_id": raw_ref["content_id"]}],
            "producer": {
                "tool": "pdf2md",
                "tool_version": "0.0.0",
                "engine": "fake",
                "engine_versions": {},
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": m.params_hash(params),
            "resolved_config": m.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict(RAW.RIGHTS_OK),
            "measures": m.MEASURES_NAME,
        }
    )
    man = m.read_manifest(final)
    return {
        "ref": f"art://pdf2md/{name}@v{man['version']}",
        "content_id": man["content_id"],
        "path": f"<output>/{final.relative_to(out).as_posix()}",
    }


def md_doc(rel: str, outs: dict[int, str]) -> dict:
    md, pm = "", []
    for pg, body in outs.items():
        md += R.marker(pg, None)
        start = len(md)
        md += body + "\n\n"
        pm.append({"page": pg, "label": None, "start_char": start, "end_char": len(md)})
    for a, b in zip(pm, pm[1:], strict=False):  # 끝 = 다음 표식의 시작
        a["end_char"] = b["start_char"] - len(R.marker(b["page"], None))
    return {
        "id": "md:" + rel,
        "source_id": "raw:" + rel,
        "md": md,
        "page_map": pm,
        "pages_total": len(outs),
        "page_parts": [],
    }


def build(base: Path, n_extra: int = 0, md_sample=None):
    """합성 corpus(쪽 5개 PDF 하나 + 같은 작은 PDF n_extra 개) · raw_files · md_docs. 돌려줌: (corpus, out, raw_ref, md_ref, rels)."""
    corpus, out = base / "corpus", base / "out"
    d = corpus / RAW.SUBDIR
    d.mkdir(parents=True)
    ents, docs = {}, []
    small = make_pdf("small", [P1])
    files = {"digits_doc": (make_pdf("digits_doc", PAGES), OUT)}
    files.update({f"small_{i:03d}": (small, {1: P1}) for i in range(n_extra)})
    for name, (data, outs) in files.items():
        (d / f"{name}.pdf").write_bytes(data)
        rel = f"{RAW.SUBDIR}/{name}.pdf"
        ents[name] = {
            "name": name,
            "rel": rel,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "format": "pdf",
            "magic": "pdf",
        }
        docs.append(md_doc(rel, outs))
    docs.sort(key=lambda r: r["id"])
    raw_ref = RAW.write_raw_files(out, [RAW.raw_row(e) for e in ents.values()])
    md_ref = write_md(out, raw_ref, docs, sample=md_sample)
    return corpus, out, raw_ref, md_ref, {k: e["rel"] for k, e in ents.items()}


def run_digits(
    base: Path,
    md_ref: dict,
    raw_ref: dict,
    corpus: Path,
    out: Path,
    *,
    tag: str = "d",
    over=None,
    env=None,
    precheck_only=False,
    name="synth-digits",
):
    work, run_dir = base / "work", base / f"{tag}_dir"
    for x in (work, run_dir):
        x.mkdir(parents=True, exist_ok=True)
    params = {"md_in": md_ref, "raw": raw_ref, **(over or {})}
    # H20: 종단 계산 시험도 실제 표본→검토 토큰→전체 경로를 따른다(합성 원천만).
    if (
        params.get("sample") is None
        and params.get("limit") is None
        and "full_run_approval" not in params
    ):
        pilot, _status, artifact = run_digits(
            base,
            md_ref,
            raw_ref,
            corpus,
            out,
            tag=tag + "_pilot",
            over={**(over or {}), "sample": {"fraction": 1.0}},
            env={k: v for k, v in (env or {}).items() if not k.startswith("PMODEL_")},
            name=name + "-pilot",
        )
        if pilot.returncode == 0 and artifact is not None:
            params["full_run_approval"] = "D2-0000@" + artifact.name
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"params": params, "outputs": {"digits": name}, "origin": {}, "recipe": None},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [str(SRC), *filter(None, [os.environ.get("PYTHONPATH")])]
            ),
            "PMODEL_OUTPUT": str(out),
            "PMODEL_CORPUS": str(corpus),
            "PMODEL_WORK": str(work),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    e.update(env or {})
    argv = [
        sys.executable,
        "-m",
        "pmodel_pdf2md",
        "digits",
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
        "--corpus-dir",
        str(corpus),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    proc = subprocess.run(
        argv, cwd=str(ROOT), env=e, capture_output=True, text=True, timeout=300, check=False
    )
    sample = params.get("sample") is not None or params.get("limit") is not None
    sp = run_dir / ("status.sample.json" if sample else "status.json")
    status = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    art = None
    if status and isinstance(status.get("digits"), str):
        art = out.joinpath(*Path(status["digits"]).parts[-3:])
    return proc, status, art


def read_digits(art: Path) -> dict[str, dict]:
    from pmodel_pdf2md import checks as C

    out = {}
    for p in sorted((art / "documents").glob("shard_*.jsonl.zst")):
        for r in C.read_jsonl_zst(p):
            out[r["id"]] = r
    return out


@pytest.fixture(scope="module")
def e2e(tmp_path_factory):
    base = tmp_path_factory.mktemp("digits_e2e")
    corpus, out, raw_ref, md_ref, rels = build(base)
    proc, status, art = run_digits(base, md_ref, raw_ref, corpus, out)
    return dict(
        base=base,
        corpus=corpus,
        out=out,
        raw_ref=raw_ref,
        md_ref=md_ref,
        rels=rels,
        proc=proc,
        status=status,
        art=art,
    )


def test_e2e_positive_and_negative_pages(e2e):
    assert e2e["art"] is not None, (e2e["proc"].stdout + e2e["proc"].stderr)[-1500:]
    rec = read_digits(e2e["art"])["md:" + e2e["rels"]["digits_doc"]]
    assert rec["md_content_id"] == e2e["md_ref"]["content_id"]
    got = {
        p["page"]: (p["group"], p["layer_digits"], p["out_digits"], p["recall"])
        for p in rec["pages"]
    }
    assert got == EXPECT, got
    # 독립 자: 쪽 2·3 을 따로 재면 0.5 — 합치기가 꺼져 있으면 이 시험이 갈림
    assert DG.digit_recall_pages([P2, P2], [OUT[2], OUT[3]]) == [1.0, 1.0]
    only2 = DG._recall(P2, OUT[2])[0]
    assert only2 == 0.5


def test_e2e_manifest_measures_and_no_judgement(e2e):
    art = e2e["art"]
    man = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    assert man["type"] == "page_digits_jsonl" and man["contract_version"] == PRM.CONTRACT_VERSION
    assert {p["role"] for p in man["parents"]} == {"md", "raw"}
    assert man["rights"] == RAW.RIGHTS_OK  # md 의 권리 그대로
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    d = meas["pdf2md.digits"]
    assert d["docs"]["ok"] == 1 and d["docs"]["no_page_map"] == 0 and d["pages"]["total"] == 5
    assert d["pages"]["recall_measured"] == 4 and d["pages"]["recall_null_below_min_digits"] == 1
    assert d["groups"] == {"count": 4, "merged_groups": 1, "merged_pages": 2}
    assert d["recall_hist"]["ge_0.99"] == 3 and d["recall_hist"]["lt_0.50"] == 1
    assert sum(d["recall_hist"].values()) == d["pages"]["recall_measured"]
    assert meas["pdf2md.sample"] is None and meas["pdf2md.extrapolated_full"] is None
    # 판정 필드 없음(변환 원칙 C3)
    rec = next(iter(read_digits(art).values()))
    assert set(rec) == {"id", "md_content_id", "pages"}
    assert all(
        set(p) == {"page", "group", "layer_digits", "out_digits", "recall"} for p in rec["pages"]
    )


def test_e2e_rerun_is_cached_and_standalone_postcheck_passes(e2e):
    proc, status, art = run_digits(
        e2e["base"], e2e["md_ref"], e2e["raw_ref"], e2e["corpus"], e2e["out"], tag="again"
    )
    assert art == e2e["art"] and status["cached"] == {"digits": True}
    pc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_pdf2md",
            "postcheck",
            "--artifact",
            str(e2e["art"]),
            "--out",
            str(e2e["out"]),
            "--corpus-dir",
            str(e2e["corpus"]),
        ],
        cwd=str(ROOT),
        env={**os.environ, "PYTHONPATH": str(SRC)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert pc.returncode == 0, pc.stdout + pc.stderr
    assert json.loads(pc.stdout)["failed"] == {}


def test_e2e_deterministic_across_two_fresh_outputs(tmp_path):
    """같은 입력으로 새 출력 루트에서 두 번 — content_id 가 같음(결정적)."""
    ids = []
    for k in range(2):
        base = tmp_path / f"r{k}"
        base.mkdir()
        corpus, out, raw_ref, md_ref, _ = build(base, n_extra=3)
        _, status, art = run_digits(base, md_ref, raw_ref, corpus, out)
        assert art is not None
        ids.append(json.loads((art / "manifest.json").read_text(encoding="utf-8"))["content_id"])
    assert ids[0] == ids[1]


def test_crash_and_resume_gives_the_same_artifact(tmp_path):
    """청크(32 문서) 하나 끝낸 뒤 일부러 죽였다(끝 코드 75) 다시 돌리면 끝난 청크를 건너뛰고 같은 content_id."""
    n = DG.CHUNK_DOCS + 8
    ids = []
    for k, crash in enumerate((None, "1")):
        base = tmp_path / f"c{k}"
        base.mkdir()
        corpus, out, raw_ref, md_ref, _ = build(base, n_extra=n)
        if crash:
            proc, status, art = run_digits(
                base,
                md_ref,
                raw_ref,
                corpus,
                out,
                tag="x",
                env={"PMODEL_PDF2MD_CRASH_AFTER": crash},
            )
            assert proc.returncode == 75 and art is None
            assert any((out / "_partial").glob("*/digits/chunk-00000.jsonl.receipt.json")), (
                "청크 하나는 디스크에 있어야 함"
            )
        proc, status, art = run_digits(base, md_ref, raw_ref, corpus, out, tag="y")
        assert art is not None, (proc.stdout + proc.stderr)[-800:]
        if crash:
            assert "chunks_skipped=1" in proc.stdout
        ids.append(json.loads((art / "manifest.json").read_text(encoding="utf-8"))["content_id"])
    assert ids[0] == ids[1]


# ═══════════════════ ④ 음성 대조 ═══════════════════
def test_negative_raw_not_the_md_parent_is_input_invalid(tmp_path):
    corpus, out, raw_ref, md_ref, rels = build(tmp_path)
    data = (
        corpus / rels["digits_doc"]
    ).read_bytes()  # 크기·sha256 은 실제 값 — 다른 문제 없이 「raw 부모가 다름」만 남게
    row = {
        "name": "x",
        "rel": rels["digits_doc"],
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "format": "pdf",
        "magic": "pdf",
    }
    extra = (
        corpus / RAW.SUBDIR / "extra.pdf"
    )  # 내용이 같은 목록은 content_id 도 같으므로 행 하나를 더해 다른 원본 파일 목록으로 만듦
    extra.write_bytes(data)
    row2 = {**row, "name": "y", "rel": f"{RAW.SUBDIR}/extra.pdf"}
    other = RAW.write_raw_files(
        out, [RAW.raw_row(row), RAW.raw_row(row2, convert=False, route=None)], name="other-raw"
    )
    assert other["content_id"] != raw_ref["content_id"]
    proc, status, art = run_digits(tmp_path, md_ref, other, corpus, out)
    assert art is None and proc.returncode == 2
    assert status["error_type"] == "input_invalid" and [f["error"] for f in status["failures"]] == [
        "input_invalid"
    ], status


def test_negative_changed_pdf_is_isolated_and_all_changed_fails(tmp_path):
    """PDF 한 개의 바이트가 바뀜(크기는 같게) → sha256 불일치 문서는 pages = [] 로 격리되고 센다. 읽을 수 있는 문서가 하나도 없으면 실패."""
    corpus, out, raw_ref, md_ref, rels = build(tmp_path, n_extra=2)
    p = corpus / rels["small_000"]
    data = bytearray(p.read_bytes())
    data[-1] ^= 0x01  # 끝 개행 → 다른 바이트(파일 크기 같음 — 크기 대조는 통과, sha256 대조가 잡음)
    p.write_bytes(bytes(data))
    proc, status, art = run_digits(tmp_path, md_ref, raw_ref, corpus, out)
    assert art is not None, (proc.stdout + proc.stderr)[-800:]
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))["pdf2md.digits"]
    assert meas["docs"]["source_changed"] == 1 and meas["docs"]["ok"] == 2
    assert json.loads((art / "logs/digits_isolated.json").read_text(encoding="utf-8")) == {
        "source_changed": ["md:" + rels["small_000"]]
    }
    recs = read_digits(art)
    assert recs["md:" + rels["small_000"]]["pages"] == []  # 「모름」이지 0 이 아님
    # 모두 바뀜 → 산출 0 은 실패
    for rel in rels.values():
        q = corpus / rel
        b = bytearray(q.read_bytes())
        b[-1] ^= 0x02
        q.write_bytes(bytes(b))
    proc2, status2, art2 = run_digits(
        tmp_path, md_ref, raw_ref, corpus, out, tag="all", name="synth-digits-all"
    )
    assert art2 is None and proc2.returncode != 0


def test_negative_sample_md_into_full_digits_is_refused(tmp_path):
    corpus, out, raw_ref, md_ref, _ = build(tmp_path, md_sample={"files": 1})
    proc, status, art = run_digits(tmp_path, md_ref, raw_ref, corpus, out)
    assert (
        art is None
        and proc.returncode == 2
        and "input_is_sample" in json.dumps(status, ensure_ascii=False)
    )
    proc, status, art = run_digits(
        tmp_path, md_ref, raw_ref, corpus, out, over={"limit": 1}, tag="s"
    )  # 표본 실행끼리는 허용
    assert art is not None, (proc.stdout + proc.stderr)[-800:]
    assert (
        json.loads((art / "measures.json").read_text(encoding="utf-8"))["pdf2md.sample"][
            "files_sampled"
        ]
        == 1
    )


def test_digits_postcheck_catches_tampered_records(e2e, tmp_path):
    """산출물을 베껴 한 쪽의 묶음 값을 어긋나게 고치면 digits.pages_in_map 이 잡는다(검사가 죽지 않았다는 증거)."""
    import shutil

    import zstandard
    from pmodel_pdf2md import checks as C

    d = tmp_path / "copy"
    shutil.copytree(e2e["art"], d)
    sh = d / "documents/shard_000000.jsonl.zst"
    recs = list(C.read_jsonl_zst(sh))
    recs[0]["pages"][1]["recall"] = 0.5  # 쪽 2 만 다른 값 — 같은 묶음(쪽 3)과 어긋남
    sh.write_bytes(
        zstandard.ZstdCompressor().compress(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in recs).encode()
        )
    )
    res = DG.postcheck(
        d, DG.PostInputs(md_dir=None, expect_ids=None, md_content_id=None, min_digits=15)
    )
    assert res["digits.pages_in_map"], res


# ═══════════════════ ⑤ convert 쪽이 안 바뀜 · 선언 ═══════════════════
def test_declaration_is_contract_version_3_with_compat_kept():
    t = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))
    assert t["tool"]["contract_version"] == 3 == PRM.CONTRACT_VERSION
    assert t["compat"]["compatible_from"] == 2  # 출력 규칙 불변 — 기존 변환 산출 「끝남(호환)」
    assert t["tool"]["commands"] == ["convert", "digits"]
    prod = {p["role"]: p for p in t["produces"]}
    assert prod["md"]["commands"] == ["convert"] and prod["digits"]["type"] == "page_digits_jsonl"
    assert {c["role"] for c in t["consumes"]} == {"raw", "md_in"}


def test_convert_params_and_measures_are_unchanged_by_digits():
    names = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))["measures"]["names"]
    from pmodel_pdf2md import run as RUN

    assert (
        set(RUN.MEASURE_NAMES) == set(names) - set(PRM.DIGITS_ONLY_MEASURES)
        and len(RUN.MEASURE_NAMES) == 33
    )
    fields = set(PRM.ConvertParams.model_fields)
    assert not ({"md_in", "min_digits"} & fields), (
        "convert 의 params(resolved_config)에 digits 전용 칸이 새면 판 2 산출과 바이트가 달라짐"
    )
    with pytest.raises(Exception, match="md_in"):
        PRM.ConvertParams.model_validate({**L.base_params(), "md_in": None})


def test_declared_postcheck_names_equal_the_ones_the_code_reports(e2e):
    """tool.toml [[produces]] digits 의 postcheck 이름 = DG.postcheck 가 돌려주는 검사 이름(선언과 구현이 갈라지지 않음)."""
    t = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))
    declared = set(next(p for p in t["produces"] if p["role"] == "digits")["postcheck"])
    md_dir = e2e["out"].joinpath(*Path(e2e["md_ref"]["path"]).parts[-3:])
    res = DG.postcheck(
        e2e["art"],
        DG.PostInputs(
            md_dir=md_dir, expect_ids=None, md_content_id=e2e["md_ref"]["content_id"], min_digits=15
        ),
    )
    assert set(res) == declared, sorted(set(res) ^ declared)


# ═══════════════════ ⑥ 계약 시험(test-engineer) — 예규 꼴 표 양성 · 백서 음성 · 같은 글자층 이웃 쪽 · 격리 · 재개 ═══════════════════
# 합성 PDF 만 쓴다(실제 경찰 문서·기출 글 없음). 기대 재현율은 계약 §17.21 의 식 「Σ_숫자 min(글자층 개수, 출력 개수) ÷ 글자층 숫자 수」를
# 아래 독립 함수(oracle_recall)로 손 계산해 둠 — 제품의 digit_recall_pages 를 기대값으로 쓰지 않는다.
from collections import Counter  # noqa: E402


def oracle_recall(layer: str, out: str, min_digits: int = 15):
    a = Counter(c for c in layer if c.isdigit())
    b = Counter(c for c in out if c.isdigit())
    n = sum(a.values())
    if n < min_digits:
        return None
    return sum(min(v, b[k]) for k, v in a.items()) / n


def digit_seq(seed: int, n: int) -> list[str]:
    return [str((seed * 7 + j * 3 + j * j) % 10) for j in range(n)]


def threshold() -> float:
    import yaml

    cfg = yaml.safe_load((ROOT / "recipes/police/config/clean.yaml").read_text(encoding="utf-8"))
    return float(cfg["clean"]["table_rules"]["digit_recall_min"])


def make_pdf_lines(
    name: str,
    pages: list[list[str]],
    *,
    offbox: dict[int, str] | None = None,
    invisible: dict[int, str] | None = None,
) -> bytes:
    """pages[i] = 그 쪽의 줄 목록(위에서 아래로). offbox[i] = i 쪽에 쪽 상자 밖(x=900)에 그리는 줄, invisible[i] = 보이지 않는 글(렌더 모드 3 — OCR 층 꼴)."""
    d = MK.Doc(name)
    d.font_t3(
        "K1",
        MK.allchars(
            *(ln for pg in pages for ln in pg),
            *(offbox or {}).values(),
            *(invisible or {}).values(),
        ),
    )
    for i, lines in enumerate(pages):
        content = b"".join(MK.line(d, 56, 780 - 20 * k, t) for k, t in enumerate(lines))
        if offbox and i in offbox:
            content += MK.line(d, 900, 700, offbox[i])
        if invisible and i in invisible:
            content += MK.line(d, 56, 600, invisible[i], mode=3)
        d.page(content)
    return d.build()


def build_custom(base: Path, files: dict[str, tuple[bytes, dict[int, str]]]):
    """files[이름] = (PDF 바이트, {쪽: md 쪽 본문}) → (corpus, out, raw_ref, md_ref, rels)."""
    corpus, out = base / "corpus", base / "out"
    d = corpus / RAW.SUBDIR
    d.mkdir(parents=True)
    ents, docs = {}, []
    for name, (data, outs) in files.items():
        (d / f"{name}.pdf").write_bytes(data)
        rel = f"{RAW.SUBDIR}/{name}.pdf"
        ents[name] = {
            "name": name,
            "rel": rel,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "format": "pdf",
            "magic": "pdf",
        }
        docs.append(md_doc(rel, outs))
    docs.sort(key=lambda r: r["id"])
    raw_ref = RAW.write_raw_files(out, [RAW.raw_row(e) for e in ents.values()])
    md_ref = write_md(out, raw_ref, docs)
    return corpus, out, raw_ref, md_ref, {k: e["rel"] for k, e in ents.items()}


def police_like(base: Path):
    """예규 꼴(표 쪽 7개가 숫자를 잃음) · 백서 꼴(거의 다 보존) · 국가보안법 꼴(같은 글자층 이웃 쪽) 세 문서."""
    # 예규: 10쪽 — 쪽 1 정상, 쪽 2~8 표 쪽(글자층 숫자 25, 출력은 앞 k 개만), 쪽 9 는 22/25, 쪽 10 은 숫자 10(문턱 미만)
    kept = [0, 6, 12, 15, 17, 20, 21]
    pages, outs, lay = [], {}, {}
    for pg in range(1, 11):
        n = 10 if pg == 10 else 25
        ds = digit_seq(pg, n)
        lines = [
            "별표 " + "가나다라마바사아자차"[pg - 1] + " " + " ".join(ds[:12]),
            "합계 " + " ".join(ds[12:]),
        ]
        pages.append(lines)
        lay[pg] = "\n".join(lines)
        k = {1: 25, 9: 22, 10: 10}.get(pg, kept[pg - 2] if 2 <= pg <= 8 else 0)
        outs[pg] = "| 구분 | 값 |\n| --- | --- |\n| 표 | " + " ".join(ds[:k]) + " |"
    # 백서: 6쪽 — 숫자 30개를 모두 보존(1.0), 쪽 6 은 숫자 12(문턱 미만)
    wp_pages, wp_outs, wp_lay = [], {}, {}
    for pg in range(1, 7):
        n = 12 if pg == 6 else 30
        ds = digit_seq(40 + pg, n)
        lines = [
            "백서 " + "가나다라마바"[pg - 1] + " " + " ".join(ds[:15]),
            "통계 " + " ".join(ds[15:]),
        ]
        wp_pages.append(lines)
        wp_lay[pg] = "\n".join(lines)
        wp_outs[pg] = "본문 " + " ".join(ds)
    # 국가보안법 꼴: 쪽 2~5 의 글자층이 글자까지 같음(두 쪽 펼침) — 출력은 숫자 20개를 네 쪽에 5개씩 나눠 가짐
    ns_ds = digit_seq(99, 20)
    same = ["조문 해설 " + " ".join(ns_ds[:10]), "참조 " + " ".join(ns_ds[10:])]
    ns_pages = [["머리 " + " ".join(digit_seq(5, 16))], same, same, same, same]
    ns_outs = {1: "머리 " + " ".join(digit_seq(5, 16))}
    for i in range(4):
        ns_outs[i + 2] = "해설 " + " ".join(ns_ds[5 * i : 5 * i + 5])
    files = {
        "ruling": (make_pdf_lines("ruling", pages), outs),
        "whitepaper": (make_pdf_lines("whitepaper", wp_pages), wp_outs),
        "natsec": (make_pdf_lines("natsec", ns_pages), ns_outs),
    }
    layers = {
        "ruling": lay,
        "whitepaper": wp_lay,
        "natsec": {1: "\n".join(ns_pages[0]), **{i + 2: "\n".join(same) for i in range(4)}},
    }
    return build_custom(base, files), outs, wp_outs, ns_outs, layers


def pages_of(art: Path, rel: str) -> dict[int, dict]:
    return {p["page"]: p for p in read_digits(art)["md:" + rel]["pages"]}


def check_police_like(art: Path, rels: dict[str, str], outs, wp_outs, ns_outs, layers) -> list[str]:
    probs: list[str] = []
    thr = threshold()
    # 예규: 손 계산한 재현율과 같고, 표 쪽 7개는 모두 기준 미만(양성), 정상 쪽은 기준 이상, 문턱 미만 쪽은 null
    ru = pages_of(art, rels["ruling"])
    want = {pg: oracle_recall(layers["ruling"][pg], outs[pg]) for pg in range(1, 11)}
    if {pg: p["recall"] for pg, p in ru.items()} != want:
        probs.append(
            f"예규 재현율 { ({pg: p['recall'] for pg, p in ru.items()}) } ≠ 손 계산 {want}"
        )
    low = [pg for pg in range(2, 9) if ru[pg]["recall"] is not None and ru[pg]["recall"] < thr]
    if low != list(range(2, 9)):
        probs.append(f"예규 표 쪽 7개가 모두 기준 {thr} 미만이어야 함: {low}")
    if any(ru[pg]["recall"] is None or ru[pg]["recall"] < thr for pg in (1, 9)):
        probs.append("예규 정상 쪽이 기준 미만으로 나옴(거짓 양성)")
    if ru[10]["recall"] is not None:
        probs.append("숫자가 문턱(15) 미만인 쪽은 null 이어야 함(0 이 아님)")
    # 백서: 기준(≥0.99) 이상 — 걸림 0, 문턱 미만 쪽은 null
    wp = pages_of(art, rels["whitepaper"])
    judged = [p["recall"] for p in wp.values() if p["recall"] is not None]
    if len(judged) != 5 or any(r < 0.99 for r in judged) or wp[6]["recall"] is not None:
        probs.append(f"백서 음성: {[p['recall'] for p in wp.values()]}")
    # 국가보안법 꼴: 같은 글자층 이웃 쪽은 한 묶음 — 거짓 양성 0
    ns = pages_of(art, rels["natsec"])
    grp = {ns[pg]["group"] for pg in (2, 3, 4, 5)}
    if len(grp) != 1 or {ns[pg]["recall"] for pg in (2, 3, 4, 5)} != {1.0}:
        probs.append(
            f"같은 글자층 이웃 쪽 묶음/거짓 양성: {[(pg, ns[pg]['group'], ns[pg]['recall']) for pg in ns]}"
        )
    if any(ns[pg]["layer_digits"] != 20 or ns[pg]["out_digits"] != 20 for pg in (2, 3, 4, 5)):
        probs.append("묶음의 layer_digits 는 한 번(20), out_digits 는 합(20)")
    if ns[1]["group"] == ns[2]["group"]:
        probs.append("다른 글자층인 쪽 1 이 묶임")
    return probs


@pytest.fixture(scope="module")
def police(tmp_path_factory):
    base = tmp_path_factory.mktemp("digits_police")
    (corpus, out, raw_ref, md_ref, rels), outs, wp_outs, ns_outs, layers = police_like(base)
    proc, status, art = run_digits(base, md_ref, raw_ref, corpus, out)
    return dict(
        base=base,
        corpus=corpus,
        out=out,
        raw_ref=raw_ref,
        md_ref=md_ref,
        rels=rels,
        proc=proc,
        art=art,
        args=(outs, wp_outs, ns_outs, layers),
    )


def test_police_like_positive_negative_and_neighbour_pages(police):
    """예규 꼴 표 7쪽 양성 · 백서 음성 · 같은 글자층 이웃 쪽 거짓 양성 0 — 기대값은 손 계산(oracle_recall)."""
    assert police["art"] is not None, (police["proc"].stdout + police["proc"].stderr)[-1200:]
    probs = check_police_like(police["art"], police["rels"], *police["args"])
    assert probs == [], probs


def test_police_like_values_do_not_depend_on_threshold_judgement(police):
    """digits 는 판정하지 않는다 — 기준값(0.85)을 어떤 칸에도 적지 않음(소비자 몫)."""
    text = "".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in police["art"].rglob("*")
        if p.is_file() and p.suffix in (".json", ".yaml")
    )
    assert "digit_recall_min" not in text and "0.85" not in json.dumps(read_digits(police["art"]))


def hidden_page(base: Path, env=None):
    ds = digit_seq(3, 16)
    data = make_pdf_lines(
        "box",
        [["본문 " + " ".join(ds[:8]), "표 " + " ".join(ds[8:])]],
        offbox={0: "밖 " + " ".join(digit_seq(8, 10))},
        invisible={0: "숨김 " + " ".join(digit_seq(6, 10))},
    )
    corpus, out, raw_ref, md_ref, rels = build_custom(
        base, {"box": (data, {1: "본문 " + " ".join(ds)})}
    )
    proc, status, art = run_digits(base, md_ref, raw_ref, corpus, out, env=env)
    return proc, (pages_of(art, rels["box"])[1] if art is not None else None)


def test_offbox_and_invisible_text_are_not_in_the_denominator(tmp_path):
    """쪽 상자 밖(x=900)과 보이지 않는 글(렌더 모드 3)의 숫자는 글자층(보이는 글자·쪽 상자 안)에 들지 않아 분모에 안 든다(계약 §17.21 글자층 정의)."""
    proc, p = hidden_page(tmp_path)
    assert p is not None, (proc.stdout + proc.stderr)[-800:]
    assert p["layer_digits"] == 16 and p["out_digits"] == 16 and p["recall"] == 1.0, (
        p
    )  # 밖·숨김 20개가 분모에 들면 36 → 0.44


@pytest.mark.slow
def test_negative_control_hidden_digits_in_denominator(tmp_path):
    """음성 대조: 글자층을 보이는 글자가 아니라 전체 글로 읽는 사본 → 숨은 숫자가 분모에 들어 위 시험이 실패한다."""
    src = L.copy_src(tmp_path)
    L.mutate(
        src,
        "digits.py",
        'unicodedata.normalize("NFC", x.visible_text())',
        'unicodedata.normalize("NFC", x.text)',
    )
    base = tmp_path / "run"
    base.mkdir()
    proc, p = hidden_page(base, env={"PYTHONPATH": str(src)})
    print("[음성 대조 hidden] ", p)
    assert p is not None and (p["layer_digits"] != 16 or p["recall"] != 1.0), p


def test_isolation_marks_unknown_not_zero_and_never_fails_the_pipeline(tmp_path):
    """PDF 한 개의 바이트가 바뀌면(크기 같음) 그 문서만 pages = [] — 0 이 아님. 다른 문서 값은 그대로, 격리 목록·measure 에 셈."""
    (corpus, out, raw_ref, md_ref, rels), outs, wp_outs, ns_outs, layers = police_like(tmp_path)
    p = corpus / rels["whitepaper"]
    data = bytearray(p.read_bytes())
    data[-1] ^= 0x01
    p.write_bytes(bytes(data))
    proc, status, art = run_digits(tmp_path, md_ref, raw_ref, corpus, out)
    assert art is not None, (proc.stdout + proc.stderr)[-800:]
    recs = read_digits(art)
    assert recs["md:" + rels["whitepaper"]]["pages"] == []
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))["pdf2md.digits"]
    assert meas["docs"]["source_changed"] == 1 and meas["docs"]["ok"] == 2
    ru = pages_of(art, rels["ruling"])
    assert [ru[pg]["recall"] for pg in range(1, 11)] == [
        oracle_recall(layers["ruling"][pg], outs[pg]) for pg in range(1, 11)
    ]


def test_resume_after_kill_equals_uninterrupted_run_byte_for_byte(tmp_path):
    """청크 하나를 끝낸 뒤 죽였다 다시 돌려도(끝난 청크는 건너뜀) 문서 줄 바이트·content_id 가 끊김 없이 돈 실행과 같다."""
    n = DG.CHUNK_DOCS + 8
    got = []
    for k, crash in enumerate((None, "1")):
        base = tmp_path / f"c{k}"
        base.mkdir()
        corpus, out, raw_ref, md_ref, _ = build(base, n_extra=n)
        if crash:
            proc, _s, art0 = run_digits(
                base,
                md_ref,
                raw_ref,
                corpus,
                out,
                tag="x",
                env={"PMODEL_PDF2MD_CRASH_AFTER": crash},
            )
            assert proc.returncode == 75 and art0 is None
            assert not list(out.glob("pdf2md/synth-digits/*/manifest.json")), (
                "죽은 실행이 manifest 를 남김"
            )
        proc, _s, art = run_digits(base, md_ref, raw_ref, corpus, out, tag="y")
        assert art is not None, (proc.stdout + proc.stderr)[-800:]
        got.append(
            (
                json.loads((art / "manifest.json").read_text(encoding="utf-8"))["content_id"],
                (art / "documents/shard_000000.jsonl.zst").read_bytes(),
            )
        )
    assert got[0] == got[1]


# ═══════════════════ ⑦ 음성 대조(제품 사본에 한 곳을 깬 변이 — 위 계약 시험이 실패해야 함) ═══════════════════
DIGITS_MUTANTS = [
    (
        "묶음 합치기 끔(거짓 양성 175쪽 사고)",
        "digits.py",
        "            and layers[j + 1] == layers[i]\n",
        "            and False\n",
    ),
    (
        "재현율을 min 없이 센 대역(출력이 적어도 1.0)",
        "digits.py",
        "return sum(min(v, b[k]) for k, v in a.items()) / n, n, sum(b.values())",
        "return 1.0, n, sum(b.values())",
    ),
    (
        "문턱 미만 쪽을 null 로 두지 않는 대역(0 으로 셈)",
        "digits.py",
        '"recall": r if (r is not None and n >= min_digits) else None,',
        '"recall": (r if r is not None else 0.0),',
    ),
]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("label", "rel", "old", "new"), DIGITS_MUTANTS, ids=[m[0][:12] for m in DIGITS_MUTANTS]
)
def test_negative_controls_mutant_digits_break_the_contract_tests(tmp_path, label, rel, old, new):
    src = L.copy_src(tmp_path)
    L.mutate(src, rel, old, new)
    base = tmp_path / "run"
    base.mkdir()
    (corpus, out, raw_ref, md_ref, rels), *rest = police_like(base)
    proc, status, art = run_digits(base, md_ref, raw_ref, corpus, out, env={"PYTHONPATH": str(src)})
    if art is None:
        print(f"[음성 대조 {label}] 실행이 실패함 — {(proc.stdout + proc.stderr)[-200:]!r}")
        return
    probs = check_police_like(art, rels, *rest)
    print(f"[음성 대조 {label}] 잡힌 문제 {len(probs)}건 — 첫째: {probs[:1]}")
    assert probs, f"변이({label})가 계약 시험을 통과함"
