# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLR2004 — 손으로 센 기대값
"""chunk select(R-qg-mass-a — generation-common §G2.5 · respgen.md §35.35 ⑤⑥⑦) 구현자 최소 시험.

- [compat] 증거: split·sample(제외·doc_head 포함) 산출 content_id 가 직전 소스(git archive 81bb533 의 tools/chunk/src)와 같음 —
  아래 COMPAT_GOLDEN(직전 소스로 잰 값) · 음성 대조(사본에서 표본 해시 접두를 바꾸면 갈림).
- 판정기 사본(relgrade)이 mix relmix 원본과 소스 그대로 같음 · 음성 대조(사본 한 글자 바꾸면 잡힘).
- 꼴 ⓐ 목록: rel-1 등급 자격 · 층 밖 · 등급 밖 · 제외 둘 · short 포함 · 장부 · measure · 부모 · 결정성 · per_stratum 뽑기.
- 꼴 ⓑ 샤드: 분할(빈틈·겹침 없음) · 바이트 그대로 + shard 칸 · 범위 밖·거름 파라미터·목록 아닌 입력 거부.
- 사후 검사 음성 대조: 산출 줄 하나를 빼는 사본 → chunk.select_recompute 로 실패.
계약 오라클·음성 대조 확장은 test-engineer 몫.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import chunk_testlib as T
import pytest
from pmodel_chunk import relgrade as RG
from pmodel_chunk._vendor import manifest as M

#: 직전 소스(git archive 81bb533 — R-qg-mass-a 직전 HEAD 의 tools/chunk/src)로 잰 split·sample 산출 content_id.
#: 재현: compat_golden(<archive>/tools/chunk/src, 작업 폴더) — 2026-12-05 직전 소스·새 소스 두 번 재어 같음
COMPAT_GOLDEN = {
    "split_law": "merkle:sha256:bb9e991b939ffb5d198a0e1e7f549ed1321a63131fc4e00e14bb40521a57e402",
    "split_admrul": "merkle:sha256:ca63448a74aa39553c20de3cd8a36f9c1e7299ac89512a53e2c89f87d36bd7ce",
    "sample_plain": "merkle:sha256:b2320309a4596070d48cb59389a9dc7516ec03d08f34e0063069df244d5bbc1a",
    "sample_excl_dochead": "merkle:sha256:38397382efde72eccb1c73bf2dbd17811074c0bc76e19d0748394d7c8296b915",
}

REL: dict[str, Any] = {
    "classes": {
        "core_law": {"tier": "direct", "epochs": 4, "sample_share": 1.0},
        "police_law": {"tier": "direct", "epochs": 4, "sample_share": 1.0},
        "police_admrul": {"tier": "direct", "epochs": 4, "sample_share": 1.0},
        "police_docs": {"tier": "direct", "epochs": 2, "sample_share": 1.0},
        "criminal_judgment": {"tier": "direct", "epochs": 3, "sample_share": None},
        "indirect": {"tier": "indirect", "epochs": 1, "sample_share": None},
        "unrelated": {"tier": "unrelated", "epochs": 1, "sample_share": None},
        "admrul_attachment": {"tier": "unrelated", "epochs": 0, "sample_share": None},
    },
    "lists": {
        "core_laws": {"names": ["형법", "형사소송법"], "suffixes": ["", "시행령"]},
        "police_agencies": {"names": ["경찰청"], "suffixes": [""]},
    },
    "rules": [
        {"source": "admrul", "when": {"metadata.extractor.tool": ["hwp2md"]}, "class": "admrul_attachment"},
        {"source": "law", "when": {"metadata.doc_kind": ["law_main"], "metadata.src.법령명_한글": {"list": "core_laws"}},
         "class": "core_law"},
        {"source": "law", "when": {"metadata.doc_kind": ["law_main"], "metadata.src.소관부처": ["경찰청"]}, "class": "police_law"},
        {"source": "law", "when": {"metadata.doc_kind": ["law_addenda"]}, "class": "unrelated"},
        {"source": "admrul", "when": {"metadata.src.소관부처명": {"list": "police_agencies"}}, "class": "police_admrul"},
        {"source": "precedent", "when": {"metadata.src.사건종류명": ["형사"]}, "class": "criminal_judgment"},
    ],
    "source_default": {"law": "indirect", "admrul": "unrelated", "precedent": "indirect", "police_manual": "police_docs"},
}  # fmt: skip
STRATA = {
    "law": ["law"],
    "admrule": ["admrul"],
    "precedent": ["precedent"],
    "manual": ["police_manual"],
}
#: 파동 1 꼴 — 판례 층은 classes 에 없음(not_in_class)
CLASSES = {
    "law": ["core_law", "police_law"],
    "admrule": ["police_admrul"],
    "manual": ["police_docs"],
}
#: 자격 문서(손으로 정함 — 아래 _docs 의 뜻)
WANT_DOCS = {
    "law-core-1": "core_law",
    "law-core-2": "core_law",
    "law-pol-1": "police_law",
    "adm-pol-1": "police_admrul",
    "man-1": "police_docs",
    "man-2": "police_docs",
    "man-short": "police_docs",
}


def _law(doc_id: str, name: str, ministry: str, kind: str = "law_main") -> dict:
    body = "\n\n".join(f"## 제{k}조\n\n" + f"{name} 조문 {k} 내용. " * 50 for k in range(1, 4))
    return T.doc(
        doc_id,
        f"# {name}\n\n{body}",
        source="law",
        kind=kind,
        src={"법령명_한글": name, "소관부처": ministry},
    )


def _docs() -> dict[str, list[dict]]:
    law = [
        _law("law-core-1", "형법", "법무부"),
        _law("law-core-2", "형사소송법 시행령", "법무부"),  # 공백 — squash 로 목록과 맞음
        _law("law-pol-1", "경찰관 직무집행법", "경찰청"),
        _law("law-oth-1", "민법", "법무부"),  # indirect
        _law("law-add-1", "형법", "법무부", "law_addenda"),  # unrelated
    ]
    adm = [
        T.doc("adm-pol-1", "# 경찰 규칙\n\n" + "규칙 본문을 적는다. " * 120, source="admrul",
              kind="admrul_main", src={"소관부처명": "경찰청"}),
        T.doc("adm-pol-add", "# 경찰 규칙 부칙\n\n" + "부칙 본문을 적는다. " * 60, source="admrul",
              kind="admrul_addenda", src={"소관부처명": "경찰청"}),  # police_admrul 이지만 부칙 제외
        T.doc("adm-oth-1", "# 국토 규칙\n\n" + "다른 부처 규칙. " * 80, source="admrul",
              kind="admrul_main", src={"소관부처명": "국토교통부"}),
    ]  # fmt: skip
    prec = [
        T.doc(
            "prec-crim-1",
            "판결 이유를 적는다. " * 150,
            source="precedent",
            src={"사건종류명": "형사"},
        ),
        T.doc(
            "prec-civ-1",
            "판결 이유를 적는다. " * 120,
            source="precedent",
            src={"사건종류명": "민사"},
        ),
    ]
    man = [
        T.doc("man-1", "# 수사 매뉴얼\n\n홍길동\n\n" + "매뉴얼 본문. " * 450, source="police_manual",
              kind="manual"),
        T.doc("man-2", "# 교통 매뉴얼\n\n" + "교통 단속 절차. " * 350, source="police_manual", kind="manual"),
        T.doc("man-short", "# 짧은 매뉴얼\n\n짧은 글.", source="police_manual", kind="manual"),
    ]  # fmt: skip
    for d in man:  # md 렌더 문서 — doc_head(dochead-1) 갈래를 지나게
        d["metadata"]["render"] = {"dialect": "md-v1", "renderer": "prep.md", "version": "1"}
    return {"law": law, "admrul": adm, "precedent": prec, "police-manual": man}


def _split_all(root: Path, tmp: Path, env: dict | None = None) -> dict[str, dict[str, str]]:
    refs = {}
    for name, docs in _docs().items():
        clean = T.make_clean(root, f"{name}-clean", docs)
        rc, _st, log = T.run(
            "split",
            {"clean": clean, "min_chars": 500, "max_chars": 1200},
            root,
            tmp / f"split-{name}",
            outputs={"out": f"{name}-chunks"},
            env=env,
        )
        assert rc == 0, log
        refs[name] = T.latest(root, "chunk", f"{name}-chunks")
    return refs


def _sel(refs: dict[str, dict[str, str]], **kw: object) -> dict:
    return {
        "chunks": [refs[k] for k in sorted(refs)],
        "strata": STRATA,
        "relevance": REL,
        "classes": CLASSES,
        **kw,
    }


def _dir(root: Path, ref: dict[str, str]) -> Path:
    return root / ref["path"][len("<output>/") :]


def _cid(root: Path, ref: dict[str, str]) -> str:
    return str(json.loads((_dir(root, ref) / "manifest.json").read_text())["content_id"])


def _pre(run_dir: Path) -> set[str]:
    """--precheck-only 실패 기록(precheck.json — status.json 대신)의 오류 이름들."""
    return {x["error"] for x in json.loads((run_dir / "precheck.json").read_text())["failures"]}


def _measures(root: Path, ref: dict[str, str]) -> dict:
    return json.loads((_dir(root, ref) / "measures.json").read_text())


# ───────────────────────────── [compat] 골든 ─────────────────────────────


def compat_golden(src: Path, work: Path) -> dict[str, str]:
    """주어진 chunk 소스로 같은 fixture 의 split 둘 · sample 둘(제외 없음 / exclude_chunks·exclude_doc_kinds·doc_head) content_id."""
    root = work / "out"
    env = {"PYTHONPATH": str(src)}
    refs = _split_all(root, work, env)
    got = {"split_law": _cid(root, refs["law"]), "split_admrul": _cid(root, refs["admrul"])}
    base = {
        "chunks": [refs[k] for k in sorted(refs)],
        "strata": STRATA,
        "police_ministries": ["경찰청", "법무부"],
        "chunks_per_stratum": 3,
        "confirm_share": 0.5,
        "seed": 7,
    }
    rc, _st, log = T.run("sample", base, root, work / "s1", outputs={"out": "p1"}, env=env)
    assert rc == 0, log
    p1 = T.latest(root, "chunk", "p1")
    got["sample_plain"] = _cid(root, p1)
    p2 = {
        **base,
        "seed": 8,
        "exclude_chunks": p1,
        "exclude_doc_kinds": ["law_addenda", "admrul_addenda"],
        "doc_head": True,
    }
    rc, _st, log = T.run("sample", p2, root, work / "s2", outputs={"out": "p2"}, env=env)
    assert rc == 0, log
    p2r = T.latest(root, "chunk", "p2")
    assert any("doc_head" in r["metadata"] for r in T.rows_of(root, p2r))  # doc_head 갈래를 지남
    got["sample_excl_dochead"] = _cid(root, p2r)
    return got


def test_split_sample_bytes_same_as_head(tmp_path: Path) -> None:
    """[compat] 증거 — split·sample 은 직전 소스와 같은 content_id(새 명령 select 를 더해도 두 명령 바이트 그대로)."""
    assert compat_golden(T.SRC, tmp_path) == COMPAT_GOLDEN


def test_compat_golden_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 표본 해시 접두를 바꾸면 sample 골든이 갈림(골든이 출력 규칙을 실제로 잼)."""
    src = tmp_path / "src"
    shutil.copytree(T.SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_chunk" / "core.py"
    s = f.read_text(encoding="utf-8")
    assert s.count('f"pilot:{seed}:{cid}"') == 1
    f.write_text(s.replace('f"pilot:{seed}:{cid}"', 'f"pilot2:{seed}:{cid}"'), encoding="utf-8")
    got = compat_golden(src, tmp_path / "g")
    assert got["split_law"] == COMPAT_GOLDEN["split_law"]
    assert got["sample_plain"] != COMPAT_GOLDEN["sample_plain"]


# ───────────────────────────── 판정기 사본 ─────────────────────────────


def test_relgrade_copy_same_as_mix() -> None:
    """squash · field_value · Grader · _WS 가 mix relmix 원본과 소스 그대로 같음."""
    assert RG.copies_diff() == []


def test_relgrade_copy_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 사본의 한 글자를 바꾸면 대조가 잡음."""
    me = Path(RG.__file__).read_text(encoding="utf-8")
    want = RG._segments((RG.REPO_ROOT / RG.ORIGIN).read_text(encoding="utf-8"))
    bad = me.replace(
        'return _WS.sub("", unicodedata.normalize("NFC", s))',
        'return _WS.sub("", unicodedata.normalize("NFKC", s))',
    )
    assert bad != me
    got = RG._segments(bad)
    assert got["squash"] != want["squash"]
    assert got["Grader"] == want["Grader"]


# ───────────────────────────── 꼴 ⓐ 목록 ─────────────────────────────


def test_select_list_wave_shape(tmp_path: Path) -> None:
    """파동 1 꼴: 자격 = 등급이 층 classes 안 · 부칙 제외 · short 포함 · 판례 층 not_in_class · 장부 닫힘 · measure · 부모 · 기록 칸."""
    root = tmp_path / "out"
    refs = _split_all(root, tmp_path)
    p = _sel(refs, exclude_doc_kinds=["law_addenda", "admrul_addenda"])
    rc, _st, log = T.run("select", p, root, tmp_path / "w1", outputs={"out": "w1"})
    assert rc == 0, log
    w1 = T.latest(root, "chunk", "w1")
    rows = T.rows_of(root, w1)
    all_in = [r for k in refs for r in T.rows_of(root, refs[k])]
    want = sorted(r["id"] for r in all_in if r["metadata"]["chunk"]["doc_id"] in WANT_DOCS)
    assert [r["id"] for r in rows] == want
    for r in rows:
        sel = r["metadata"]["chunk"]["select"]
        assert sel == {
            "rule": "chunk-select-1",
            "stratum": {"law": "law", "admrul": "admrule", "police_manual": "manual"}[r["source"]],
            "class": WANT_DOCS[r["metadata"]["chunk"]["doc_id"]],
            "shard": None,
        }
        assert "pilot" not in r["metadata"]["chunk"] and "doc_head" not in r["metadata"]
    assert any(r["metadata"]["chunk"]["short"] for r in rows)  # 짧은 조각도 목록에 듦
    d = _dir(root, w1)
    man = json.loads((d / "manifest.json").read_text())
    assert [x["role"] for x in man["parents"]] == ["chunks"] * 4
    ms = _measures(root, w1)
    led = ms["chunk.ledger"]
    assert led["in"] == len(all_in) and led["out"] == len(rows)
    assert set(led["dropped"]) == {
        "unmapped",
        "not_in_class",
        "excluded_doc_kind",
    }  # 주지 않은 제외·뽑기 칸 없음
    assert led["dropped"]["unmapped"] == 0
    n_add = sum(1 for r in all_in if r["metadata"]["chunk"]["doc_id"] == "adm-pol-add")
    assert led["dropped"]["excluded_doc_kind"] == n_add > 0
    sm = ms["chunk.select"]
    assert sm["total"] == len(rows) and "shard" not in sm
    assert sm["excluded"] == {"set": None, "doc_kind": n_add}
    assert set(sm["per_stratum"]) == set(STRATA)
    assert sm["per_stratum"]["precedent"] == {
        "eligible": 0,
        "picked": 0,
        "by_class": {},
        "short": 0,
    }
    assert sm["per_stratum"]["law"]["by_class"]["core_law"] > 0
    assert sum(v["picked"] for v in sm["per_stratum"].values()) == len(rows)
    assert sum(n for v in sm["by_source"].values() for n in v.values()) == len(rows)
    head = json.loads((d / "chunks.json").read_text())
    assert head["command"] == "select"
    assert head["select"]["classes"] == CLASSES and head["select"]["per_stratum"] is None
    assert head["select"]["total"] == len(rows) and "shard" not in head["select"]
    assert len(head["select"]["relevance_sha256"]) == 64
    assert _measures(root, refs["law"])["chunk.select"] is None  # 다른 명령은 null(재지 않음)
    rc, _st, log = T.run(
        "select", {**p, "doc_head": True}, root, tmp_path / "w1h", outputs={"out": "w1h"}
    )
    assert rc == 0, log
    w1h = T.latest(root, "chunk", "w1h")
    hrows = T.rows_of(root, w1h)
    assert [r["id"] for r in hrows] == want
    heads = {r["metadata"]["chunk"]["doc_id"]: r["metadata"].get("doc_head") for r in hrows}
    assert heads["man-1"] == {
        "rule": "dochead-1",
        "title": "수사 매뉴얼",
        "authors": ["홍길동"],
        "basis": "first_heading",
    }
    assert heads["law-core-1"] is None  # md 렌더가 아닌 조각은 칸 없음
    assert _measures(root, w1h)["chunk.select"]["doc_head"]["md_docs"] == 3


def test_select_deterministic(tmp_path: Path) -> None:
    """결정적 — 같은 입력·파라미터를 다른 출력 루트에서 두 번 → 같은 content_id."""
    cids = []
    for i in range(2):
        root = tmp_path / f"o{i}"
        refs = _split_all(root, tmp_path / f"w{i}")
        rc, _st, log = T.run(
            "select",
            _sel(refs, per_stratum=2, seed=3),
            root,
            tmp_path / f"r{i}",
            outputs={"out": "q"},
        )
        assert rc == 0, log
        cids.append(_cid(root, T.latest(root, "chunk", "q")))
    assert cids[0] == cids[1]


def test_select_per_stratum_and_exclude_sets(tmp_path: Path) -> None:
    """per_stratum: 층마다 ≤ N · 문서당 ≤ 2 · not_picked · exclude_sets 둘(겹침 0 · 부모·권리 밖 · 머리 입력 목록)."""
    root = tmp_path / "out"
    refs = _split_all(root, tmp_path)
    rc, _st, log = T.run(
        "select", _sel(refs, per_stratum=2, seed=1), root, tmp_path / "a", outputs={"out": "a"}
    )
    assert rc == 0, log
    a = T.latest(root, "chunk", "a")
    rc, _st, log = T.run(
        "select", _sel(refs, per_stratum=1, seed=2), root, tmp_path / "b", outputs={"out": "b"}
    )
    assert rc == 0, log
    b = T.latest(root, "chunk", "b")
    ids_a = {r["id"] for r in T.rows_of(root, a)}
    ids_b = {r["id"] for r in T.rows_of(root, b)}
    rows_a = T.rows_of(root, a)
    for st in CLASSES:
        assert sum(1 for r in rows_a if r["metadata"]["chunk"]["select"]["stratum"] == st) <= 2
    p = _sel(refs, per_stratum=2, seed=9, exclude_sets=[a, b])
    rc, _st, log = T.run("select", p, root, tmp_path / "c", outputs={"out": "c"})
    assert rc == 0, log
    c = T.latest(root, "chunk", "c")
    rows = T.rows_of(root, c)
    assert rows and not ({r["id"] for r in rows} & (ids_a | ids_b))
    d = _dir(root, c)
    man = json.loads((d / "manifest.json").read_text())
    assert [x["role"] for x in man["parents"]] == ["chunks"] * 4  # 제어 입력은 부모 아님
    head = json.loads((d / "chunks.json").read_text())
    assert [x for x in head["inputs"] if x["role"] == "exclude_sets"] == [
        {"role": "exclude_sets", "content_id": a["content_id"]},
        {"role": "exclude_sets", "content_id": b["content_id"]},
    ]
    ms = _measures(root, c)
    led = ms["chunk.ledger"]["dropped"]
    assert led["excluded_chunk"] == len(ids_a | ids_b) == ms["chunk.select"]["excluded"]["set"]
    assert "not_picked" in led
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    assert [x["content_id"] for x in body["exclude_sets"]] == [a["content_id"], b["content_id"]]
    assert "shard_size" not in body and "exclude_chunks" not in body


def test_select_param_errors(tmp_path: Path) -> None:
    """param_invalid: 모르는 등급 · 층 오타 · sample 키 · relevance 를 sample 에."""
    root = tmp_path / "out"
    refs = _split_all(root, tmp_path)
    cases = [
        _sel(refs, classes={"law": ["core_lawx"]}),
        _sel(refs, classes={"laww": ["core_law"]}),
        _sel(refs, confirm_share=0.5),
        {**_sel(refs), "relevance": None},
    ]
    for i, p in enumerate(cases):
        p = {k: v for k, v in p.items() if v is not None}
        rc, _st, log = T.run(
            "select",
            p,
            root,
            tmp_path / f"e{i}",
            outputs={"out": f"e{i}"},
            extra=["--precheck-only"],
        )
        assert rc == 2, (i, log)
        assert _pre(tmp_path / f"e{i}") == {"param_invalid"}, (i, log)
    smp = {"chunks": [refs["law"]], "strata": STRATA, "police_ministries": ["경찰청"], "chunks_per_stratum": 1,
           "confirm_share": 0.5, "relevance": REL}  # fmt: skip
    rc, _st, log = T.run(
        "sample", smp, root, tmp_path / "es", outputs={"out": "es"}, extra=["--precheck-only"]
    )
    assert rc == 2 and _pre(tmp_path / "es") == {"param_invalid"}, log


# ───────────────────────────── 꼴 ⓑ 샤드 ─────────────────────────────


def test_shards_partition_list(tmp_path: Path) -> None:
    """샤드 0..of−1 의 합 = 목록 · 서로 겹치지 않음 · 레코드 = 목록 바이트 + select.shard · 범위 밖·거름 파라미터·목록 아닌 입력 거부."""
    root = tmp_path / "out"
    refs = _split_all(root, tmp_path)
    rc, _st, log = T.run("select", _sel(refs), root, tmp_path / "w", outputs={"out": "w"})
    assert rc == 0, log
    lst = T.latest(root, "chunk", "w")
    lrows = {r["id"]: r for r in T.rows_of(root, lst)}
    size = 4
    of = -(-len(lrows) // size)
    assert of >= 2
    seen: list[str] = []
    for i in range(of):
        p = {"chunks": [lst], "seed": 11, "shard_size": size, "shard_index": i}
        rc, _st, log = T.run("select", p, root, tmp_path / f"s{i}", outputs={"out": f"s{i}"})
        assert rc == 0, log
        sh = T.latest(root, "chunk", f"s{i}")
        rows = T.rows_of(root, sh)
        assert 0 < len(rows) <= size
        for r in rows:
            sel = r["metadata"]["chunk"]["select"]
            assert sel["shard"] == {"rule": "shard-1", "index": i, "size": size, "of": of}
            back = json.loads(json.dumps(r))
            back["metadata"]["chunk"]["select"]["shard"] = None
            assert back == lrows[r["id"]]
        seen += [r["id"] for r in rows]
        ms = _measures(root, sh)
        assert ms["chunk.select"]["shard"] == {
            "index": i,
            "size": size,
            "of": of,
            "chunks": len(rows),
        }
        assert ms["chunk.select"]["total"] == len(lrows)
        assert ms["chunk.ledger"] == {
            "in": len(lrows),
            "out": len(rows),
            "dropped": {"other_shard": len(lrows) - len(rows)},
        }
    assert sorted(seen) == sorted(lrows) and len(seen) == len(set(seen))
    bad = [
        (
            {"chunks": [lst], "shard_size": size, "shard_index": of},
            "param_invalid",
        ),  # shard_out_of_range
        (
            {"chunks": [lst], "shard_size": size, "shard_index": 0, "per_stratum": 2},
            "param_invalid",
        ),
        ({"chunks": [lst], "shard_size": size}, "param_invalid"),
        (
            {"chunks": [refs["law"]], "shard_size": size, "shard_index": 0},
            "input_invalid",
        ),  # split 산출은 목록 아님
    ]
    for j, (p, err) in enumerate(bad):
        rc, _st, log = T.run(
            "select",
            p,
            root,
            tmp_path / f"b{j}",
            outputs={"out": f"b{j}"},
            extra=["--precheck-only"],
        )
        assert rc == 2, (j, log)
        assert _pre(tmp_path / f"b{j}") == {err}, (j, log)


# ───────────────────────────── 사후 검사 음성 대조 ─────────────────────────────


def test_select_recompute_negative_control(tmp_path: Path) -> None:
    """산출 줄 하나를 빼는 사본 → 사후 검사 chunk.select_recompute 가 잡아 manifest 를 쓰지 않음(끝 코드 1)."""
    src = tmp_path / "src"
    shutil.copytree(T.SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_chunk" / "cli.py"
    s = f.read_text(encoding="utf-8")
    old = "        sres, dh_measure = CK.run_select(p, rows_in, excls)\n        rows = sres.rows\n"
    assert s.count(old) == 1
    f.write_text(s.replace(old, old + "        rows = rows[1:]\n"), encoding="utf-8")
    root = tmp_path / "out"
    refs = _split_all(root, tmp_path)
    rc, st, log = T.run(
        "select",
        _sel(refs),
        root,
        tmp_path / "x",
        outputs={"out": "x"},
        env={"PYTHONPATH": str(src)},
    )
    assert rc == 1, log
    assert st is not None and "chunk.select_recompute" in {x["item"] for x in st["failures"]}, st
    assert not list((root / "chunk" / "x").glob("*/manifest.json"))


@pytest.mark.skipif(shutil.which("git") is None, reason="git 없음")
def test_head_archive_helper_documented() -> None:
    """COMPAT_GOLDEN 을 잰 직전 판이 저장소 이력에 있음(재현 경로 확인)."""
    r = subprocess.run(["git", "cat-file", "-e", "81bb5337^{commit}"], cwd=T.REPO, check=False)
    assert r.returncode == 0
