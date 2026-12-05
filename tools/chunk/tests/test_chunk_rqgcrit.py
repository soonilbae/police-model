# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLR2004 — 손으로 센 기대값
"""chunk sample 제외 둘(R-qg-crit — docs/tools/respgen.md §35.27 ④·§35.29 ②·§35.31 · generation-common §G2.3 ⑥) 구현자 최소 시험.

- 판 1 바이트 증거([compat].commands 에 sample 을 더한 근거): 제외를 주지 않은 sample 산출 content_id 가 직전 소스(git archive 6ad1ba5 의
  tools/chunk/src)와 같음 — 아래 SAMPLE_GOLDEN(직전 소스로 잰 값) · 음성 대조(사본에서 표본 해시 접두를 바꾸면 갈림).
- 제외: exclude_chunks(제어 입력 — 부모·권리 밖 · 겹침 0) · exclude_doc_kinds(부칙) · 셈·장부 칸 · 사후 검사 다시 셈 · 본문 칸.
계약 오라클·음성 대조 확장은 test-engineer 몫.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import chunk_testlib as T
from pmodel_chunk import checks as CK
from pmodel_chunk._vendor import manifest as M

#: 직전 소스(git archive 6ad1ba5 — R-qg-crit 직전 HEAD 의 tools/chunk/src)로 잰 sample 산출 content_id(제외 없음 — 판 1 경로).
#: 재현: golden(<archive>/tools/chunk/src, 작업 폴더) — 2026-12-05 직전 소스·새 소스 두 번 재어 같음
SAMPLE_GOLDEN = {
    "plain": "merkle:sha256:4521c38184899d009d13797afa41b0720124cfa75bc9fad42f94d3aae3a87db7",
    "limit": "merkle:sha256:2d9455a1f134d03ce7c28988833c23535efd6787192b859e25cca920e8f08284",
}


def _law_doc(i: int, ministry: str, kind: str = "law_main") -> dict:
    return T.doc(
        f"law-{kind}-{i:03d}",
        f"# 법령{i}\n\n"
        + "\n\n".join(f"## 제{k}조\n\n" + f"조문 {i} 내용을 쓴다. " * 60 for k in range(1, 4)),
        source="law",
        kind=kind,
        src={"소관부처": ministry},
    )


def _inputs(root: Path, tmp: Path) -> list[dict[str, str]]:
    law = [_law_doc(i, "경찰청") for i in range(12)] + [
        _law_doc(i, "경찰청", "law_addenda") for i in range(6)
    ]
    prec = [
        T.doc(f"prec-{i:03d}", "문단 " + f"사건 {i} 판단 이유. " * 150, source="precedent")
        for i in range(10)
    ]
    refs = []
    for name, docs, src in (("law-clean", law, "law"), ("precedent-clean", prec, "precedent")):
        ref = T.make_clean(root, name, docs)
        rc, _st, log = T.run(
            "split",
            {"clean": ref, "min_chars": 500, "max_chars": 1200},
            root,
            tmp / f"r-{name}",
            outputs={"out": f"{src}-chunks"},
        )
        assert rc == 0, log
        refs.append(T.latest(root, "chunk", f"{src}-chunks"))
    return refs


def _params(refs: list[dict[str, str]], **kw: object) -> dict:
    return {
        "chunks": refs,
        "strata": {"law": ["law"], "precedent": ["precedent"]},
        "police_ministries": ["경찰청"],
        "chunks_per_stratum": 6,
        "confirm_share": 0.5,
        "seed": 5,
        **kw,
    }


def _cid(root: Path, ref: dict[str, str]) -> str:
    d = root / ref["path"][len("<output>/") :]
    return str(json.loads((d / "manifest.json").read_text())["content_id"])


def golden(src: Path, work: Path) -> dict[str, str]:
    """주어진 chunk 소스로 같은 fixture 의 sample(제외 없음 — 전체·표본) content_id 를 냄."""
    root = work / "out"
    refs = _inputs(root, work)
    env = {"PYTHONPATH": str(src)}
    got = {}
    for name, kw in (("plain", {}), ("limit", {"limit": 10_000})):
        rc, _st, log = T.run(
            "sample",
            _params(refs, **kw),
            root,
            work / f"s-{name}",
            outputs={"out": f"p-{name}"},
            env=env,
        )
        assert rc == 0, log
        got[name] = _cid(root, T.latest(root, "chunk", f"p-{name}"))
    return got


def test_sample_v1_bytes_same_as_head(tmp_path: Path) -> None:
    """[compat] 증거 — 제외를 주지 않은 sample 은 직전 소스와 같은 content_id(판 1 바이트)."""
    assert golden(T.SRC, tmp_path) == SAMPLE_GOLDEN


def test_sample_golden_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 사본에서 표본 해시 접두를 바꾸면 골든이 갈림(골든이 출력 규칙을 실제로 잼)."""
    src = tmp_path / "src"
    shutil.copytree(T.SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    f = src / "pmodel_chunk" / "core.py"
    s = f.read_text(encoding="utf-8")
    assert s.count('f"pilot:{seed}:{cid}"') == 1
    f.write_text(s.replace('f"pilot:{seed}:{cid}"', 'f"pilot2:{seed}:{cid}"'), encoding="utf-8")
    got = golden(src, tmp_path / "g")
    assert got["plain"] != SAMPLE_GOLDEN["plain"]


def test_exclude_chunks_and_doc_kinds(tmp_path: Path) -> None:
    """exclude_chunks: 개발 표본 id 와 겹침 0 · 부모·권리 밖(제어 입력) · 머리 입력 목록에 content_id · exclude_doc_kinds: 부칙 0 ·
    셈 excluded{chunks, doc_kinds} · 장부 excluded_chunk·excluded_doc_kind · 본문 params 에 두 칸(주지 않은 run 은 없음)."""
    root = tmp_path / "out"
    refs = _inputs(root, tmp_path)
    rc, _st, log = T.run("sample", _params(refs), root, tmp_path / "dev", outputs={"out": "dev"})
    assert rc == 0, log
    dev = T.latest(root, "chunk", "dev")
    dev_ids = {r["id"] for r in T.rows_of(root, dev)}
    assert any("law_addenda" in r["metadata"].get("doc_kind", "") for r in T.rows_of(root, dev))
    p = _params(refs, exclude_chunks=dev, exclude_doc_kinds=["law_addenda", "admrul_addenda"])
    rc, _st, log = T.run("sample", p, root, tmp_path / "cf", outputs={"out": "confirm"})
    assert rc == 0, log
    cf = T.latest(root, "chunk", "confirm")
    d = root / cf["path"][len("<output>/") :]
    rows = T.rows_of(root, cf)
    assert rows and not ({r["id"] for r in rows} & dev_ids)
    assert not [r for r in rows if r["metadata"].get("doc_kind") == "law_addenda"]
    man = json.loads((d / "manifest.json").read_text())
    assert [x["role"] for x in man["parents"]] == ["chunks", "chunks"]  # 제외 입력은 부모 아님
    head = json.loads((d / "chunks.json").read_text())
    assert {"role": "exclude_chunks", "content_id": dev["content_id"]} in head["inputs"]
    ms = json.loads((d / "measures.json").read_text())
    ex = ms["chunk.pilot_sample"]["excluded"]
    led = ms["chunk.ledger"]["dropped"]
    assert ex["chunks"] == len(dev_ids) == led["excluded_chunk"]
    assert ex["doc_kinds"] == led["excluded_doc_kind"] > 0
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    assert body["exclude_chunks"]["content_id"] == dev["content_id"]
    assert body["exclude_doc_kinds"] == ["law_addenda", "admrul_addenda"]
    dev_body = M.read_resolved_config(
        root / dev["path"][len("<output>/") :] / M.RESOLVED_CONFIG_NAME
    )["body"]["params"]
    assert "exclude_chunks" not in dev_body and "exclude_doc_kinds" not in dev_body
    assert (
        "excluded"
        not in json.loads((root / dev["path"][len("<output>/") :] / "measures.json").read_text())[
            "chunk.pilot_sample"
        ]
    )
    assert CK.postcheck(d, out=root) == []


def test_exclude_recompute_catches_tamper(tmp_path: Path) -> None:
    """사후 검사 chunk.sample_recompute 가 제외까지 다시 셈 — 제외를 빼고 다시 뽑은 것과 산출이 다르면 잡음(제외 칸을 지운 resolved_config)."""
    root = tmp_path / "out"
    refs = _inputs(root, tmp_path)
    rc, _st, log = T.run("sample", _params(refs), root, tmp_path / "dev", outputs={"out": "dev"})
    assert rc == 0, log
    dev = T.latest(root, "chunk", "dev")
    p = _params(refs, exclude_chunks=dev)
    rc, _st, log = T.run("sample", p, root, tmp_path / "cf", outputs={"out": "confirm"})
    assert rc == 0, log
    d = root / T.latest(root, "chunk", "confirm")["path"][len("<output>/") :]
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    del body["params"]["exclude_chunks"]
    (d / M.RESOLVED_CONFIG_NAME).chmod(0o644)
    (d / M.RESOLVED_CONFIG_NAME).unlink()
    M.write_resolved_config(d, body=body)
    items = {x.item for x in CK.postcheck(d, out=root)}
    assert "chunk.sample_recompute" in items
