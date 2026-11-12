# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""chunk 단위 시험 — 조각 규칙 chunk-1(덮음·표·코드 보존)·split 종단·sample(CK-06·CK-07)·음성 대조·공용 사본 일치."""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import chunk_testlib as T
import pytest
from pmodel_chunk import checks as CK
from pmodel_chunk import chunking as K
from pmodel_chunk import core as C
from pmodel_chunk import toolspec

REPO = T.REPO
LAW = "# 경찰관 직무집행법\n\n" + "\n\n".join(
    f"## 제{i}조 (제목{i})\n\n① "
    + ("가나다라마바사 " * 40)
    + f"\n② 둘째 항 {i}. "
    + ("아자차카타파하 " * 30)
    for i in range(1, 9)
)
TABLE = "| 구분 | 내용 |\n|---|---|\n" + "\n".join(f"| {i} | {'값' * 30} |" for i in range(40))
CODE = "```text\n" + "\n".join("코드줄 " * 20 for _ in range(30)) + "\n```"
PREC = "\n\n".join(
    [
        "# 판결문",
        "문단 " + ("판시 내용을 설명한다. " * 30),
        TABLE,
        "문단 " + ("이유를 든다. " * 40),
        CODE,
        "끝 " + ("맺는다. " * 50),
    ]
)


def _covers(text: str, pieces: list[K.Piece]) -> bool:
    pos = 0
    for p in pieces:
        if p.start != pos or p.end <= p.start:
            return False
        pos = p.end
    return pos == len(text)


def test_chunk_covers_text_without_gap_or_overlap():
    for text, legal in ((LAW, True), (PREC, False), (LAW, False)):
        for mx in (300, 700, 2000):
            ps = K.chunk_text(text, legal=legal, min_chars=100, max_chars=mx)
            assert _covers(text, ps), (legal, mx)
            assert ps[-1].boundary == "doc"


def test_random_documents_always_covered():
    rnd = random.Random(7)
    bits = [
        "## 제1조\n",
        "① 항 내용이다. ",
        "문장이다. ",
        "\n\n",
        "\n",
        "| a | b |\n|---|---|\n| 1 | 2 |\n",
        "```\n코드\n\n코드\n```\n",
        "글자" * 30,
    ]
    for _ in range(200):
        text = "".join(rnd.choice(bits) for _ in range(rnd.randint(1, 60)))
        for legal in (True, False):
            ps = K.chunk_text(text, legal=legal, min_chars=50, max_chars=rnd.choice([80, 200, 500]))
            assert _covers(text, ps)


def test_table_and_code_blocks_never_split():
    ps = K.chunk_text(PREC, legal=False, min_chars=100, max_chars=400)
    for p in ps:
        body = PREC[p.start : p.end]
        assert body.count("```") % 2 == 0, "코드 울타리가 조각 사이에서 갈라짐"
        if "|---|---|" in body:
            assert body.count("\n| ") >= 40 or "| 구분 |" in body
    tbl = [p for p in ps if "| 구분 |" in PREC[p.start : p.end]]
    assert len(tbl) == 1 and "| 39 |" in PREC[tbl[0].start : tbl[0].end]
    assert any(p.oversize for p in ps), "상한을 넘는 표·코드 덩어리는 oversize 로 셈"


def test_law_cuts_at_articles_and_labels_boundary():
    ps = K.chunk_text(LAW, legal=True, min_chars=100, max_chars=1500)
    assert len(ps) > 1
    for p in ps[:-1]:
        nxt = LAW[p.end : p.end + 3]
        assert nxt == "## " or p.boundary != "article"
        if p.boundary == "article":
            assert nxt == "## "


def test_short_flag():
    ps = K.chunk_text("짧은 글", legal=False, min_chars=500, max_chars=2000)
    assert len(ps) == 1 and ps[0].short and ps[0].boundary == "doc"
    assert not K.chunk_text("글" * 600, legal=False, min_chars=500, max_chars=2000)[0].short


def test_rule_digest_depends_on_values():
    assert K.rule_digest(500, 2000) != K.rule_digest(500, 1999)
    assert K.rule_digest(500, 2000) == K.rule_digest(500, 2000)


# ───────────────────────────── 종단 ─────────────────────────────


def _docs():
    return [
        T.doc("prec-1", PREC),
        T.doc("prec-2", "# 제외\n\n" + "글" * 800, exclude="empty_body"),
        T.doc("prec-3", "문단 " + "다른 글을 쓴다. " * 200),
        T.doc("prec-4", "# QA\n" + "지문 " * 300, role="qa_context"),
        T.doc("prec-5", "짧다"),
    ]


@pytest.fixture
def root(tmp_path):
    return tmp_path / "output"


def _split(root, tmp_path, name="precedent-clean", docs=None, source="precedent", **kw):
    ref = T.make_clean(root, name, docs if docs is not None else _docs())
    params = {"clean": ref, "min_chars": 500, "max_chars": 1200, **kw}
    rc, st, log = T.run(
        "split", params, root, tmp_path / f"r-{name}", outputs={"out": f"{source}-chunks"}
    )
    assert rc == 0, log
    return ref, st


def test_split_end_to_end_and_postcheck(root, tmp_path):
    _, st = _split(root, tmp_path)
    assert st["cached"] == {"out": False}
    ref = T.latest(root, "chunk", "precedent-chunks")
    rows = T.rows_of(root, ref)
    ids = [r["id"] for r in rows]
    assert ids == sorted(ids)
    docs = {r["metadata"]["chunk"]["doc_id"] for r in rows}
    assert docs == {"prec-1", "prec-3", "prec-5"}, "제외 라벨·QA 지문 문서는 조각이 없음"
    ms = json.loads((root / ref["path"][len("<output>/") :] / "measures.json").read_text())
    led = ms["chunk.ledger"]
    assert (
        led["in"] == 5
        and led["out"] == 3
        and led["dropped"] == {"excluded_empty_body": 1, "qa_context": 1}
    )
    assert ms["chunk.pilot_sample"] is None and ms["chunk.counts"]["short"] >= 1
    assert CK.postcheck(root / ref["path"][len("<output>/") :], out=root) == []
    # 같은 입력 다시 → 캐시
    rc, st2, _ = T.run(
        "split",
        {"clean": T.latest(root, "prep", "precedent-clean"), "min_chars": 500, "max_chars": 1200},
        root,
        tmp_path / "r2",
        outputs={"out": "precedent-chunks"},
    )
    assert rc == 0 and st2["cached"] == {"out": True}


def test_split_content_id_same_in_another_root(tmp_path):
    cids = []
    for i in range(2):
        r = tmp_path / f"root{i}" / "output"
        _split(r, tmp_path / f"w{i}")
        cids.append(T.latest(r, "chunk", "precedent-chunks")["content_id"])
    assert cids[0] == cids[1]


def test_split_sample_run_and_denied_rights(root, tmp_path):
    ref = T.make_clean(root, "p-clean", _docs())
    rc, st, log = T.run(
        "split", {"clean": ref, "limit": 2}, root, tmp_path / "rs", outputs={"out": "s-chunks"}
    )
    assert rc == 0, log
    ms = json.loads(next((root / "chunk" / "s-chunks").glob("*/measures.json")).read_text())
    assert ms["chunk.sample"]["units_taken"] == 2
    ref2 = T.make_clean(root, "d-clean", _docs(), rights={"download": "allow", "store": "allow"})
    rc, st, _ = T.run("split", {"clean": ref2}, root, tmp_path / "rd")
    assert rc == 2 and st["error_type"] == "rights_action_denied"


def test_postcheck_catches_tampered_chunk(root, tmp_path):
    _split(root, tmp_path)
    d = next((root / "chunk" / "precedent-chunks").glob("*/manifest.json")).parent
    # 샤드를 풀어 한 조각 글을 바꾸고 다시 압축(manifest 는 그대로라 files_listed 도 잡지만 recompute 가 따로 잡는지 본다)
    from pmodel_chunk import _frame as F

    rows = list(F.iter_shards(d / "documents"))
    rows[0]["text"] = rows[0]["text"] + "덧붙임"
    F.write_sharded(d / "documents", rows)
    names = {x.item for x in CK.postcheck(d, out=root)}
    assert {"chunk.fields", "artifact.files_listed"} <= names


# ───────────────────────────── sample ─────────────────────────────


def _law_doc(i, ministry):
    return T.doc(
        f"law-{i:03d}",
        f"# 법령{i}\n\n"
        + "\n\n".join(f"## 제{k}조\n\n" + "조문 내용을 쓴다. " * 60 for k in range(1, 4)),
        source="law",
        kind="law_main",
        src={"소관부처": ministry},  # 법령 원천의 키(행정규칙은 「소관부처명」)
    )


def _pilot_inputs(root, tmp_path):
    law = [_law_doc(i, "경찰청" if i % 2 == 0 else "법무부") for i in range(30)]
    law.append(
        T.doc(
            "law-zzz",
            "# 경찰 관련 타부처 법\n\n" + "조문 내용을 쓴다. " * 200,
            source="law",
            kind="law_main",
            src={"소관부처": "해양수산부"},
        )
    )
    prec = [
        T.doc(f"prec-{i:03d}", "문단 " + f"사건 {i} 판단 이유. " * 150, source="precedent")
        for i in range(30)
    ]
    refs = []
    for name, docs, src in (("law-clean", law, "law"), ("precedent-clean", prec, "precedent")):
        _split(root, tmp_path / name, name=name, docs=docs, source=src)
        refs.append(T.latest(root, "chunk", f"{src}-chunks"))
    return refs


def _sample_params(refs, **kw):
    return {
        "chunks": refs,
        "strata": {"law": ["law"], "precedent": ["precedent"], "empty": ["no_such_source"]},
        "police_ministries": ["경찰청", "해양경찰청"],
        "chunks_per_stratum": 8,
        "confirm_share": 0.5,
        "seed": 3,
        **kw,
    }


def test_sample_ck06_deterministic_and_balanced(root, tmp_path):
    refs = _pilot_inputs(root, tmp_path)
    rc, st, log = T.run(
        "sample", _sample_params(refs), root, tmp_path / "s1", outputs={"out": "pilot-chunks"}
    )
    assert rc == 0, log
    ref = T.latest(root, "chunk", "pilot-chunks")
    rows = T.rows_of(root, ref)
    by = {}
    for r in rows:
        p = r["metadata"]["chunk"]["pilot"]
        by.setdefault(p["stratum"], []).append(
            (r["id"], p["split"], r["metadata"]["chunk"]["doc_id"])
        )
    assert sorted(by) == ["law", "precedent"]
    assert all(len(v) == 8 for v in by.values())
    assert all(sum(1 for x in v if x[2] == d) <= 2 for v in by.values() for d in {x[2] for x in v})
    ms = json.loads((root / ref["path"][len("<output>/") :] / "measures.json").read_text())
    ps = ms["chunk.pilot_sample"]
    assert ps["per_stratum"]["empty"] == {"eligible": 0, "picked": 0, "opt": 0, "confirm": 0}
    assert ps["short_strata"] == {"empty": 0}
    assert ms["chunk.ledger"]["in"] == ms["chunk.ledger"]["out"] + sum(
        ms["chunk.ledger"]["dropped"].values()
    )
    # 같은 입력·같은 시드 → 같은 content_id, 다른 시드 → 다른 집합
    rc, st, _ = T.run(
        "sample", _sample_params(refs), root, tmp_path / "s2", outputs={"out": "pilot-chunks"}
    )
    assert st["cached"] == {"out": True}
    rc, _, _ = T.run(
        "sample",
        _sample_params(refs, seed=4),
        root,
        tmp_path / "s3",
        outputs={"out": "pilot-chunks"},
    )
    assert rc == 0
    ids = [sorted(r["id"] for r in T.rows_of(root, ref2)) for ref2 in _all_versions(root)]
    assert ids[0] != ids[1]


def _all_versions(root):
    return [
        T.ref_of(root, d.parent)
        for d in sorted((root / "chunk" / "pilot-chunks").glob("*/manifest.json"))
    ]


def test_sample_ck07_ministry_field_not_title(root, tmp_path):
    refs = _pilot_inputs(root, tmp_path)
    rc, _, log = T.run(
        "sample",
        _sample_params(refs, chunks_per_stratum=40),
        root,
        tmp_path / "s",
        outputs={"out": "pilot-chunks"},
    )
    assert rc == 0, log
    rows = T.rows_of(root, T.latest(root, "chunk", "pilot-chunks"))
    law = [r for r in rows if r["metadata"]["chunk"]["pilot"]["stratum"] == "law"]
    assert law and all(r["metadata"]["src"]["소관부처"] == "경찰청" for r in law)
    assert not any(r["metadata"]["chunk"]["doc_id"] == "law-zzz" for r in rows), (
        "제목에 「경찰」이 든 다른 부처 법령은 표본에 없음"
    )


def test_sample_negative_control_seed_ignored_is_caught(root, tmp_path, monkeypatch):
    """시드를 무시하는 대역으로 만든 표본 → 진짜 코드의 postcheck(chunk.sample_recompute)가 잡는다(CK-06 음성 대조)."""
    from pmodel_chunk import cli

    refs = _pilot_inputs(root, tmp_path)
    monkeypatch.setattr(
        C, "pick_key", lambda seed, cid: hashlib.sha256(f"pilot:0:{cid}".encode()).hexdigest()
    )
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": _sample_params(refs, seed=9), "outputs": {"out": "pilot-chunks"}}),
        encoding="utf-8",
    )
    rc = cli.main(
        ["sample", "--params", str(pf), "--out", str(root), "--run-dir", str(tmp_path / "rn")]
    )
    assert rc == 0, "대역은 자기 재계산과 일치해 같은 프로세스 안에서는 통과한다"
    monkeypatch.undo()
    d = next((root / "chunk" / "pilot-chunks").glob("*/manifest.json")).parent
    assert "chunk.sample_recompute" in {x.item for x in CK.postcheck(d, out=root)}


# ───────────────────────────── 선언·사본 ─────────────────────────────


def test_tool_toml_matches_models():
    assert toolspec.compare() == [] and toolspec.copies_diff() == []


@pytest.mark.parametrize(
    "rel",
    [
        "_frame.py",
        "prepview.py",
        "_vendor/manifest.py",
        "_vendor/keyindex.py",
        "_vendor/__init__.py",
    ],
)
def test_shared_modules_identical(rel):
    a = (REPO / "tools/chunk/src/pmodel_chunk" / rel).read_bytes()
    b = (REPO / "tools/derive/src/pmodel_derive" / rel).read_bytes()
    assert a == b


def test_mdsyntax_copy_matches_derive_typechecks():
    mine = (REPO / "tools/chunk/src/pmodel_chunk/mdsyntax.py").read_text(encoding="utf-8")
    theirs = (REPO / "tools/derive/src/pmodel_derive/typechecks.py").read_text(encoding="utf-8")
    body = mine.split("import re\n\n", 1)[1].strip()
    assert body in theirs


def test_no_absolute_paths_in_package():
    for p in Path(REPO / "tools/chunk/src").rglob("*.py"):
        assert "/DATA/" not in p.read_text(encoding="utf-8"), p


def test_blank_piece_between_oversize_blocks_is_absorbed() -> None:
    """상한을 넘는 표 둘 사이의 빈 줄이 따로 조각이 되면 text.nonempty 위반 — 앞 조각에 붙는다(실데이터 교재 표본에서 발견)."""
    from pmodel_chunk.chunking import chunk_text

    row = "| " + " | ".join(["가"] * 10) + " |\n"
    t = "머리말 문단입니다.\n\n" + row * 300 + "\n" + row * 300
    ps = chunk_text(t, legal=False, min_chars=5, max_chars=2000)
    assert all(t[p.start : p.end].strip() for p in ps)
    assert ps[0].start == 0 and ps[-1].end == len(t)
    assert all(a.end == b.start for a, b in zip(ps, ps[1:]))
