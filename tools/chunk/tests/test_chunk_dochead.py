# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLR2004 — 손으로 센 기대값
"""chunk sample 선택 파라미터 doc_head(규칙 dochead-1 — docs/tools/respgen.md §35.32 ②) 구현자 최소 시험.

- 판 1 바이트: doc_head 를 주지 않은 sample 산출 content_id 는 test_chunk_rqgcrit.SAMPLE_GOLDEN 그대로(그 시험이 잼).
- 규칙: 각주 표지 지움 · 여는 괄호 뒤 숫자) 보존 · 길이 밖 · 제목 없음 · 저자 줄 정규화(공백·표지·구분자).
- 종단: md 렌더 표본 조각(첫 조각이 아니어도)에 문서 첫 조각의 제목 · 법령 조각에는 칸 없음 · measure 문서 단위 셈 · 사후 검사 · 본문 칸.
계약 오라클·음성 대조 확장은 test-engineer 몫.
"""

from __future__ import annotations

import json
from pathlib import Path

import chunk_testlib as T
from pmodel_chunk import checks as CK
from pmodel_chunk import dochead as DH
from pmodel_chunk._vendor import manifest as M


def test_classify_rules() -> None:
    dh, k = DH.classify("\n# 가상 경찰 직무 연구*1)\n\n김 종 구*89)\n\n본문이다.")
    assert k == "title" and dh == {
        "rule": "dochead-1",
        "title": "가상 경찰 직무 연구",
        "authors": ["김종구"],
        "basis": "first_heading",
    }
    dh, k = DH.classify("# 가상 제도 비교 연구(2)\n\n홍길동ㆍ김철수**, 이영희\n")
    assert dh["title"] == "가상 제도 비교 연구(2)" and dh["authors"] == [
        "홍길동",
        "김철수",
        "이영희",
    ]
    assert DH.classify("# 짧은글\n\n홍길동")[1] == "out_of_length"  # 6 자 미만
    assert DH.classify("# " + "가" * 121)[1] == "out_of_length"
    dh, k = DH.classify("## 장 제목\n\n본문")
    assert k == "no_heading" and dh["title"] is None and dh["basis"] == "none"
    assert DH.classify("# 가상 경찰 직무 연구\n\n국내외 선행 연구를 살핀다.")[0]["authors"] == []


def _md_doc(i: int, title_line: str) -> dict:
    d = T.doc(
        f"md:kci/{i:03d}.pdf",
        f"{title_line}\n\n홍 길 동*\n\n" + f"논문 {i} 의 본문 문단이다. " * 200,
        source="kci",
        kind="md",
    )
    d["metadata"]["render"]["renderer"] = "prep.md"
    d["metadata"]["src"] = {}
    return d


def test_sample_doc_head_end_to_end(tmp_path: Path) -> None:
    root = tmp_path / "out"
    kci = [
        _md_doc(i, f"# 가상 논문 제목 {i:03d}*1)" if i % 3 else "본문으로 시작하는 문서")
        for i in range(9)
    ]
    law = [
        T.doc(
            f"law-{i:03d}",
            f"# 법령{i}\n\n## 제1조\n\n" + "조문 내용. " * 200,
            source="law",
            kind="law_main",
            src={"소관부처": "경찰청"},
        )
        for i in range(4)
    ]
    refs = []
    for name, docs, src in (("kci-clean", kci, "kci"), ("law-clean", law, "law")):
        ref = T.make_clean(root, name, docs)
        rc, _st, log = T.run(
            "split",
            {"clean": ref, "min_chars": 500, "max_chars": 1200},
            root,
            tmp_path / f"r-{name}",
            outputs={"out": f"{src}-chunks"},
        )
        assert rc == 0, log
        refs.append(T.latest(root, "chunk", f"{src}-chunks"))
    p = {
        "chunks": refs,
        "strata": {"kci": ["kci"], "law": ["law"]},
        "police_ministries": ["경찰청"],
        "chunks_per_stratum": 8,
        "confirm_share": 0.5,
        "seed": 1,
    }
    rc, _st, log = T.run(
        "sample", {**p, "doc_head": True}, root, tmp_path / "s", outputs={"out": "dh"}
    )
    assert rc == 0, log
    ref = T.latest(root, "chunk", "dh")
    d = root / ref["path"][len("<output>/") :]
    rows = T.rows_of(root, ref)
    md = [r for r in rows if r["source"] == "kci"]
    assert md and all("doc_head" not in r["metadata"] for r in rows if r["source"] == "law")
    assert any(r["metadata"]["chunk"]["n"] > 1 for r in md)  # 첫 조각이 아니어도 문서 머리를 받음
    for r in md:
        i = int(r["metadata"]["chunk"]["doc_id"][-7:-4])
        dh = r["metadata"]["doc_head"]
        assert dh["title"] == (f"가상 논문 제목 {i:03d}" if i % 3 else None)
        assert dh["authors"] == (["홍길동"] if i % 3 else [])
    ms = json.loads((d / "measures.json").read_text())["chunk.pilot_sample"]["doc_head"]
    docs = {r["metadata"]["chunk"]["doc_id"] for r in md}
    assert (
        ms["md_docs"]
        == len(docs)
        == ms["title"] + ms["no_heading"] + ms["out_of_length"] + ms["no_first_chunk"]
    )
    assert ms["no_heading"] == sum(1 for x in docs if int(x[-7:-4]) % 3 == 0) and ms["by_source"][
        "kci"
    ]["md_docs"] == len(docs)
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    assert body["doc_head"] is True
    assert CK.postcheck(d, out=root) == []
    # 주지 않은 run — 칸·셈·본문 칸 없음
    rc, _st, log = T.run("sample", p, root, tmp_path / "s0", outputs={"out": "plain"})
    assert rc == 0, log
    ref0 = T.latest(root, "chunk", "plain")
    d0 = root / ref0["path"][len("<output>/") :]
    assert all("doc_head" not in r["metadata"] for r in T.rows_of(root, ref0))
    assert "doc_head" not in json.loads((d0 / "measures.json").read_text())["chunk.pilot_sample"]
    assert "doc_head" not in M.read_resolved_config(d0 / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    # 사후 검사 — 칸이 있어야 할 run 이 아닌데 있으면 잡음(chunk.fields)
    items = {x.item for x in CK.chunk_fields(md, {"command": "sample"}, doc_head=False)}
    assert items == {"chunk.fields"}
    # 판독 재료 — md 문서 전부에서(제목 없는 문서 포함) 결정적 순서
    allrows = [r for x in refs[:1] for r in T.rows_of(root, x)]
    a, b = DH.review_sample(allrows, n=5, seed=0), DH.review_sample(allrows, n=5, seed=0)
    assert (
        a == b
        and len(a) == 5
        and {"doc_id", "title", "authors", "basis", "kind", "head_lines"} == set(a[0])
    )
