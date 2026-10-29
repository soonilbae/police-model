# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품·오라클은 시험 안에서 import, print 는 음성 대조 출력 증거, 원천 꼴 괘선·전각 글자
"""prep 수용 시험 PR-01~07(docs/tools/prep.md §12) — test-engineer. 합성 상류 + 하네스 tests/vslice/vslice_lib.py."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
pytestmark = pytest.mark.slow
BOX = re.compile(r"[─-╿]")


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(
        mu.build(tmp_path_factory.mktemp("pr_up")), fixture_registry=True
    )  # pbench 와 떼어 시험


def _docs(d: Path) -> dict[str, dict]:
    return {r["id"]: r for r in V.rows(d, "documents")}


def _gfm_rows(text: str) -> list[list[str]]:
    out = []
    for ln in text.split("\n"):
        if ln.startswith("|") and ln.endswith("|") and not re.fullmatch(r"\|(\s*:?-+:?\s*\|)+", ln):
            out.append([c.strip() for c in ln.strip("|").split("|")])
    return out


def test_pr_01_box_tables(ch, tmp_path) -> None:
    """PR-01: 표시 폭으로만 열이 맞는 한글 칸 괘선 표 → GFM(방언 (c) 통과), 병합 칸 표 → 그대로 + kept.irregular_columns = 1."""
    from pmodel_testing import artifacts

    law = _docs(ch.clean("law"))
    t1 = law["law:9900012025010199001:annex:별표:000300E"]["text"]
    assert not BOX.search(t1), "정규화할 수 있는 괘선 표가 남음(표시 폭 기준 열 맞춤을 못 읽음?)"
    assert _gfm_rows(t1) == [
        ["구역", "담당 부서"],
        ["가 구역", "순찰1팀"],
        ["나 구역", "순찰2팀(야간)"],
    ], _gfm_rows(t1)
    merged_in = next(
        d
        for d in V.docs_of(ch.up, "law")
        if d["id"].endswith("9900022025020199002:annex:별표:000200E")
    )["text"]
    assert law["law:9900022025020199002:annex:별표:000200E"]["text"] == merged_in, (
        "병합 칸 표는 원문 그대로여야 함"
    )
    m = V.measures(ch.clean("law"))["prep.box_tables"]
    assert (
        m["candidates"] == 4
        and m["normalized"] == 1
        and {k: v for k, v in m["kept"].items() if v}
        == {"irregular_columns": 1, "multiline_cell": 2}
    ), m
    ma = V.measures(ch.clean("admrul"))["prep.box_tables"]
    assert ma["normalized"] == 3 and {k: v for k, v in ma["kept"].items() if v} == {
        "irregular_columns": 1
    }, ma
    rep = artifacts.failures(artifacts.check_text_jsonl(ch.clean("law"), V.TYPES))
    assert "dialect.md_v1_syntax" not in rep, rep
    # 음성 대조 ①(시험 분기): 열 위치를 코드포인트로 세면 한글 칸 표의 칸막이 위치가 줄마다 달라 irregular — fixture 가 그 차이를 가름
    lines = [ln for ln in mu.SINGLE_LINE_TABLE.split("\n") if ln.startswith("┃")]
    cp = {ln.index("│") for ln in lines}
    print("음성 대조(코드포인트 열 위치):", sorted(cp))
    assert len(cp) > 1

    # 음성 대조 ②: 병합 칸 표를 GFM 으로 바꾼 산출물 → prep.box_tables_recheck
    def fake_gfm(p: Path) -> None:
        recs = V.rows(p, "documents")
        for r in recs:
            if r["id"].endswith("9900022025020199002:annex:별표:000200E"):
                r["text"] = re.sub(
                    r"```text\n.*?\n```",
                    "| 구분 | 대상 | 기간 |\n| --- | --- | --- |\n| 정기 점검 |  | 매년 |",
                    r["text"],
                    flags=re.S,
                )
        V.write_rows(p, "documents", recs)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(ch.clean("law"), fake_gfm, name="law-clean-fakegfm", out=ch.out)
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(병합 칸 표를 GFM 으로):", r.rc, r.says("prep.box_tables_recheck"))
    assert r.rc != 0 and r.says("prep.box_tables_recheck"), r.brief()


def test_pr_01b_multiline_cell_kept(ch, tmp_path) -> None:
    """PR-01b(D2-0189 ⑫): 칸 하나가 두 줄 이상인 괘선 표 → 바꾸지 않고 kept.multiline_cell, 원문 블록 바이트 그대로.
    음성 대조: 공백으로 이어 GFM 으로 바꾼 산출물 → prep.box_tables_recheck 실패."""
    did = "law:9900012025010199001:annex:별표:000100E"
    src = next(d for d in V.docs_of(ch.up, "law") if d["id"] == did)["text"]
    assert _docs(ch.clean("law"))[did]["text"] == src
    assert V.measures(ch.clean("law"))["prep.box_tables"]["kept"].get("multiline_cell") == 2
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만

    def join_lines(p: Path) -> None:
        recs = V.rows(p, "documents")
        for r in recs:
            if r["id"] == did:
                r["text"] = re.sub(
                    r"```text\n.*?\n```",
                    "| 위반행위 | 과태료 |\n| --- | --- |\n| 신고 지연 | 10만원 |\n| 기록 누락 (반복) | 20만원 |",
                    r["text"],
                    flags=re.S,
                )
        V.write_rows(p, "documents", recs)

    bad = V.recommit(ch.clean("law"), join_lines, name="law-clean-joined", out=ch.out)
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(여러 줄 칸을 이어 GFM):", r.rc, r.says("prep.box_tables_recheck"))
    assert r.rc != 0 and r.says("prep.box_tables_recheck"), r.brief()


def test_pr_02_pii(ch, tmp_path) -> None:
    """PR-02: 전화·이메일·주민번호 꼴 → [PII:…], 사건번호·「제12조의2 제3항」·법령 조문 인용 → 그대로."""
    d = _docs(ch.clean("precedent"))["prec:990005"]
    t = d["text"]
    for cat in ("resident_id", "phone", "email"):
        assert f"[PII:{cat}]" in t, (cat, t[-400:])
    for keep in ("2019구단99005", "「제12조의2 제3항」", "가상치안질서법 제5조의2"):
        assert keep in t, keep
    for raw in ("991231-1000000", "010-0000-0000", "tester99@example.invalid"):
        assert raw not in t
    masked = d["labels"]["pii"]["masked"]
    assert masked["resident_id"] == 1 and masked["phone"] == 1 and masked["email"] == 1, masked
    assert set(masked) == set(V.PII_MASK), "0 인 범주도 적어야 함(prep.md §3.3)"
    for src in ("law", "precedent", "admrul"):  # 다른 사건번호·조문 인용은 가려지지 않음
        for r in V.rows(ch.clean(src), "documents"):
            for case in re.findall(r"\d{2,4}[가-힣]{1,3}\d{4,}", r["text"]):
                assert "[PII:" not in case

    # 음성 대조: 사건번호를 가린 산출물 → prep.pii_recheck
    def mask_case(p: Path) -> None:
        recs = V.rows(p, "documents")
        for r in recs:
            if r["id"] == "prec:990005":
                r["text"] = r["text"].replace("2019구단99005 사건", "[PII:account] 사건")
                r["labels"]["pii"]["masked"]["account"] += 1
        V.write_rows(p, "documents", recs)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(ch.clean("precedent"), mask_case, name="precedent-clean-maskcase", out=ch.out)
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(사건번호 가림):", r.rc, r.says("prep.pii_recheck"))
    assert r.rc != 0 and r.says("prep.pii_recheck"), r.brief()


def test_pr_03_docs_and_metadata_preserved(ch, tmp_path) -> None:
    """PR-03: 문서 수·id·순서·metadata(바이트) 보존, 상류 exclude 문서가 labels.exclude_reason 으로 남음."""
    for src in ("law", "precedent", "admrul"):
        inp = V.docs_of(ch.up, src)
        out = V.rows(ch.clean(src), "documents")
        assert [r["id"] for r in out] == [r["id"] for r in inp], src
        for a, b in zip(inp, out, strict=True):
            assert json.dumps(a["metadata"], sort_keys=True, ensure_ascii=False) == json.dumps(
                b["metadata"], sort_keys=True, ensure_ascii=False
            )
            from pmodel_prep.rules import exclude_reason as _excl

            assert b["labels"]["exclude_reason"] == _excl(a["metadata"]), b["id"]
    ex = {
        r["id"]: r["labels"]["exclude_reason"]
        for s in ("law", "precedent", "admrul")
        for r in V.rows(ch.clean(s), "documents")
        if r["labels"]["exclude_reason"]
    }
    assert ex == {
        "law:9900032025030199003:annex:서식:000100F": "empty_body",
        "prec:990006": "empty_body",
        "admrul:99000000003:annex:별표:000100": "body_in_attachment",
    }, ex
    # 음성 대조: 문서 하나를 지운 산출물 → prep.docs_preserved
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        ch.clean("law"),
        lambda p: V.write_rows(p, "documents", V.rows(p, "documents")[1:]),
        name="law-clean-dropone",
        out=ch.out,
    )
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(문서 하나 지움):", r.rc, r.says("prep.docs_preserved"))
    assert r.rc != 0 and r.says("prep.docs_preserved"), r.brief()


def test_pr_04_labels_unjudged(ch, tmp_path) -> None:
    """PR-04: 모든 문서 relevance_tier = U, quality_bucket = unjudged, page_spans = []."""
    for src in ("law", "precedent", "admrul"):
        for r in V.rows(ch.clean(src), "documents"):
            assert (
                r["labels"]["relevance_tier"] == "U" and r["labels"]["quality_bucket"] == "unjudged"
            ), r["id"]
            assert r["page_spans"] == [] and r.get("attributes") == {}, r["id"]

    def grade_a(p: Path) -> None:
        recs = V.rows(p, "documents")
        recs[0]["labels"]["relevance_tier"] = "A"
        V.write_rows(p, "documents", recs)

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(ch.clean("law"), grade_a, name="law-clean-grade-a", out=ch.out)
    r = V.run_postcheck("prep", bad, out=ch.out)
    print("음성 대조(판 1 이 등급 A):", r.rc, r.says("prep.labels_rule"), r.says("labels.enums"))
    assert r.rc != 0 and r.says("prep.labels_rule"), r.brief()


def test_pr_05_registry_required(ch) -> None:
    """PR-05: registry 없이 실행 → precheck input_missing(필수 parent), 끝 코드 2, manifest 없음."""
    ghost = {
        "ref": "art://pbench/id-registry-v0@v99",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/pbench/id-registry-v0/000000000000",
    }
    r = V.run_tool(
        "prep",
        "clean",
        ch.clean_params("law", registry=ghost),
        out=ch.out,
        outputs={"clean": "law-clean-noreg"},
    )
    assert r.rc == 2 and "input_missing" in r.failure_errors(), r.brief()
    p = ch.clean_params("law")
    del p["registry"]
    r2 = V.run_tool(
        "prep", "clean", p, out=ch.out, outputs={"clean": "law-clean-noreg2"}, run_id="noreg2"
    )
    assert r2.rc == 2 and r2.art_dir("clean") is None, r2.brief()
    assert not V.name_dirs(ch.out, "prep", "law-clean-noreg") and not V.name_dirs(
        ch.out, "prep", "law-clean-noreg2"
    )


def test_pr_06_deterministic(ch, tmp_path) -> None:
    """PR-06: 같은 입력 두 번 → content_id 같음, num_workers 를 바꿔도 같음(다른 출력 루트)."""
    c2 = V.Chain(mu.build(tmp_path / "twin"), fixture_registry=True)
    r = V.run_tool(
        "prep",
        "clean",
        c2.clean_params("precedent", num_workers=3),
        out=c2.out,
        outputs={"clean": "precedent-clean"},
    )
    assert (
        V.manifest(r.need("clean"))["content_id"] == V.manifest(ch.clean("precedent"))["content_id"]
    )


def test_pr_07_sample_keeps_registry_units(tmp_path) -> None:
    """PR-07: --limit 표본은 registry(표본 판) 단위의 문서를 반드시 포함 — 그리고 단위 열쇠 해시 순 앞 N 단위의 문서(prep.md §9)."""
    import hashlib

    up = mu.build(tmp_path / "s")
    keep = {"doc:prec:990001", "doc:prec:990002", "item:law:9900012025010199001#제3조"}
    reg = V.make_fixture_registry(up, name="id-registry-sample", keep=keep, limit=1)
    c = V.Chain(up, limit=1, fixture_registry=True)
    unit_of = {
        "law": lambda d: d["metadata"]["src"]["법령키"],
        "precedent": lambda d: str(d["metadata"]["src"]["판례정보일련번호"]),
    }
    for src, reg_units in (("law", {"9900012025010199001"}), ("precedent", {"990001", "990002"})):
        r = V.run_tool(
            "prep",
            "clean",
            c.clean_params(src, registry=V.art(reg)),
            out=c.out,
            outputs={"clean": f"{src}-clean-s"},
            run_id=f"pr07-{src}",
        )
        got = {x["id"] for x in V.rows(r.need("clean"), "documents")}
        docs = V.docs_of(up, src)
        first = min(
            {unit_of[src](d) for d in docs},
            key=lambda k: hashlib.sha256(f"sample:{k}".encode()).hexdigest(),
        )
        want = {d["id"] for d in docs if unit_of[src](d) in reg_units | {first}}
        assert got == want, (src, sorted(got ^ want))
        assert (r.run_dir / "status.sample.json").is_file()
        assert V.manifest(r.need("clean")) and __import__(
            "pmodel_core.manifest"
        ).manifest.is_sample_artifact(V.manifest(r.need("clean")), r.need("clean"))


def test_pr_common(ch) -> None:
    """공통: postcheck 단독 재검사 통과, 장부 in = out, 절대경로 없음, rights = text 의 rights, parents = text + registry."""
    for src in ("law", "precedent", "admrul"):
        d = ch.clean(src)
        r = V.run_postcheck("prep", d, out=ch.out)
        assert r.rc == 0, r.brief()
        meas = V.measures(d)
        assert V.ledger_problems(meas, "prep") == []
        assert (
            meas["prep.ledger"]["in"] == meas["prep.ledger"]["out"]
            and meas["prep.ledger"]["dropped"] == {}
        )
        assert V.no_abs_paths(d) == []
        m = V.manifest(d)
        assert m["rights"] == V.manifest(ch.up.arts[src]["text"])["rights"]
        assert V.parents_by_role(d) == {
            "text": [V.manifest(ch.up.arts[src]["text"])["content_id"]],
            "registry": [V.manifest(ch.ids())["content_id"]],
        }
        assert m["type"] == "clean_text_jsonl" and m["provenance_class"] == "human"
