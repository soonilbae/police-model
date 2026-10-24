# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001
"""계약 판 3 의 내용 규칙 — 순수 합성 fixture(fixtures/make_synthetic.py)로.

3. 행정규칙 연혁 판(현행여부 N): register_only(사람 결정 D2-0058 ③, 레시피 기본) → 문서 0·raw exclude_reason noncurrent_version·
   records_history_excluded 건수·수지 닫힘 / include → 문서가 나오고 flag 만(ingest.md §2.3·§3·§5)
4. 결함 A: 짝 없는 `<Table 00>`·`</table>`·`<TABLE …>` 뒤 문장 보존(§4.1 정규화 2)
9. 판례 조인은 사건종류코드만(D2-0059 ④), 괘선 표 fallback 코드 블록은 원문(박스문자·공백) 그대로(D2-0058 ①, §4.1)
+ measure null 닫힌 목록 ④⑤(§2.6)
"""

from __future__ import annotations

import re

import ingest_golden_lib as G
import ingest_v3_lib as V
import pytest
from pmodel_testing import artifacts as A


def _ok(r):
    r = r["proc"] if isinstance(r, dict) else r
    assert r.returncode == 0, (
        f"register 종료코드 {r.returncode}\n--- stdout ---\n{r.stdout[-2500:]}\n--- stderr ---\n{r.stderr[-2500:]}"
    )


def _docs(out, name):
    return {d["id"]: d for d in A.read_documents(G.one(G.find_artifacts(out), name))}


# ── 3. 연혁 판 ─────────────────────────────────────────────────────────────────


def test_history_register_only(synth_base, synth_expect):
    _ok(synth_base)
    probs = V.history_problems(synth_base["out"], synth_expect["admrul"], mode="register_only")
    assert not probs, "\n".join(probs)


@pytest.fixture(scope="module")
def include_run(tmp_path_factory, synth_corpus):
    base = tmp_path_factory.mktemp("include")
    rec = V.copy_recipe(
        base / "recipe", config_local="sources:\n  use:\n    admrul_history_versions: include\n"
    )
    r = G.run_register(
        synth_corpus, base / "out", base / "work", recipe=rec, extra=("--source", "admrul")
    )
    return {"proc": r, "out": base / "out"}


def test_history_include(include_run, synth_expect):
    _ok(include_run)
    probs = V.history_problems(include_run["out"], synth_expect["admrul"], mode="include")
    _, body = V.read_resolved(G.one(G.find_artifacts(include_run["out"]), "admrul-raw"))
    if body.get("params", {}).get("history_versions") != "include":
        probs.append(
            f"resolved_config params.history_versions = {body.get('params', {}).get('history_versions')!r}"
        )
    assert not probs, "\n".join(probs)


def test_negative_history_checker(include_run, synth_base, synth_expect):
    """검사기 음성 대조: include 산출물(연혁 판 문서가 있음)을 register_only 로 검사하면 잡히고, 그 반대도 잡힘."""
    _ok(include_run)
    _ok(synth_base)
    a = V.history_problems(include_run["out"], synth_expect["admrul"], mode="register_only")
    b = V.history_problems(synth_base["out"], synth_expect["admrul"], mode="include")
    print("음성 대조(include 를 register_only 로):", a[:3])
    print("음성 대조(register_only 를 include 로):", b[:3])
    assert a and b


def test_history_param_resolved(synth_base):
    """레시피 기본(config.yaml sources.use.admrul_history_versions = register_only)이 파라미터로 옮겨짐(shim = spine 대역)."""
    _ok(synth_base)
    _, body = V.read_resolved(G.one(G.find_artifacts(synth_base["out"]), "admrul-raw"))
    assert body.get("params", {}).get("history_versions") == "register_only", body.get("params")
    for s in ("law", "precedent"):
        _, b = V.read_resolved(G.one(G.find_artifacts(synth_base["out"]), f"{s}-raw"))
        assert b.get("params", {}).get("history_versions") is None, (
            f"{s}: history_versions 는 admrul 에만(§2.3)"
        )


def test_measure_null_closed_list(synth_base, synth_expect):
    """§2.6 null 닫힌 목록 ④⑤: records_history_excluded 는 history_versions 없는 law·precedent 에서 null(admrul register_only 는 값),
    render_amend_tags_moved 는 amend_tags 없는 precedent 에서 null(law·admrul 은 값). raw 쪽에서는 둘 다 자기 쪽 아님 → null."""
    _ok(synth_base)
    arts = G.find_artifacts(synth_base["out"])
    probs = []
    want_text = {
        ("law", "ingest.records_history_excluded"): None,
        ("precedent", "ingest.records_history_excluded"): None,
        ("admrul", "ingest.records_history_excluded"): synth_expect["admrul"]["hist_records"],
        ("precedent", "ingest.render_amend_tags_moved"): None,
    }
    for (s, n), v in want_text.items():
        got = G.measures(G.one(arts, f"{s}-text")).get(n, "∅")
        if got != v:
            probs.append(f"{s}-text {n} = {got!r}, 기대 {v!r}")
    for s in ("law", "admrul"):
        got = G.measures(G.one(arts, f"{s}-text")).get("ingest.render_amend_tags_moved", "∅")
        if not isinstance(got, int) or isinstance(got, bool):
            probs.append(
                f"{s}-text render_amend_tags_moved = {got!r}(amend_tags 가 있으므로 정수 — 0 포함)"
            )
    for s in G.SOURCES:
        mr = G.measures(G.one(arts, f"{s}-raw"))
        if mr.get("ingest.render_amend_tags_moved", "∅") is not None:
            probs.append(
                f"{s}-raw render_amend_tags_moved = {mr.get('ingest.render_amend_tags_moved', '∅')!r}(자기 쪽 아님 → null)"
            )
        # 계약 판 5: records_* 는 both(raw 단계가 판정) — raw 값 = text 값
        mt = G.measures(G.one(arts, f"{s}-text"))
        if mr.get("ingest.records_history_excluded", "∅") != mt.get(
            "ingest.records_history_excluded", "∅"
        ):
            probs.append(
                f"{s}-raw records_history_excluded {mr.get('ingest.records_history_excluded', '∅')!r} ≠ text "
                f"{mt.get('ingest.records_history_excluded', '∅')!r}(both)"
            )
    assert not probs, "\n".join(probs)


# ── 4. 결함 A: 짝 없는 표 태그 뒤 문장 ─────────────────────────────────────────────


def _tags_source_strings():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "make_synthetic", G.FIXTURES / "make_synthetic.py"
    )
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    return mk.ADM_TAGS["AdmRulService"]["조문내용"]


def test_unpaired_table_tag_keeps_following_text(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["admrul"]
    doc = _docs(synth_base["out"], "admrul-text").get(e["tags_doc"])
    assert doc is not None, f"{e['tags_doc']} 문서 없음"
    probs = V.tag_loss_problems(doc["text"], e["tag_sentences"], _tags_source_strings())
    rows = [
        [c.strip() for c in ln.strip().strip("|").split("|")]
        for ln in doc["text"].splitlines()
        if ln.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", ln)
    ]
    if rows != e["tag_gfm_rows"]:
        probs.append(f"짝 맞는 <table> 은 GFM 이어야 함: 표 행 {rows} ≠ {e['tag_gfm_rows']}")
    assert not probs, "\n".join(probs) + "\n--- text ---\n" + doc["text"]


def test_negative_tag_loss_checker(synth_expect):
    """검사기 음성 대조: v2 결함과 같은 모양(태그 뒤를 버림)과 태그 잔재를 넣은 text 를 잡는다."""
    e = synth_expect["admrul"]
    src = _tags_source_strings()
    good = "\n\n".join(
        re.sub(r"</?table[^>]*>|<t[rd]>|</t[rd]>", " ", s, flags=re.IGNORECASE) for s in src
    )
    assert not V.tag_loss_problems(good, e["tag_sentences"], src), (
        "검사기가 정상 text 를 거부(시험 결함)"
    )
    lost = "\n\n".join(re.split(r"<Table 00>", s)[0] if "<Table 00>" in s else s for s in src)
    lost = re.sub(r"</?table[^>]*>|<t[rd]>|</t[rd]>", " ", lost, flags=re.IGNORECASE)
    residue = good + "\n\n<Table 00>"
    a, b = (
        V.tag_loss_problems(lost, e["tag_sentences"], src),
        V.tag_loss_problems(residue, e["tag_sentences"], src),
    )
    print("음성 대조(태그 뒤 버림):", a)
    print("음성 대조(태그 잔재):", b)
    assert a and any("문장 손실" in x for x in a) and any("음절" in x for x in a)
    assert b and any("잔재" in x for x in b)


# ── 9. 판례 조인 · 괘선 표 원문 보존 ─────────────────────────────────────────────


def test_precedent_join_case_code_only(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["precedent"]
    docs = _docs(synth_base["out"], "precedent-text")
    probs = []
    if sorted(docs) != sorted(e["case_code"]):
        probs.append(f"판례 문서 id {sorted(docs)} ≠ {sorted(e['case_code'])}")
    for did, code in e["case_code"].items():
        src = ((docs.get(did) or {}).get("metadata") or {}).get("src") or {}
        if "사건종류코드" not in src:
            probs.append(
                f"{did}: metadata.src 에 사건종류코드 키가 없음(짝 없음·빈 값이면 null 로 있어야 함)"
            )
        elif src["사건종류코드"] != code:
            probs.append(f"{did}: 사건종류코드 {src['사건종류코드']!r} ≠ {code!r}")
        if "법원종류코드" in src:
            probs.append(f"{did}: 법원종류코드를 조인함(D2-0059 ④: 사건종류코드만)")
    mt = G.measures(G.one(G.find_artifacts(synth_base["out"]), "precedent-text"))
    if mt.get("ingest.join_unmatched") != e["join_unmatched"]:
        probs.append(f"join_unmatched {mt.get('ingest.join_unmatched')!r} ≠ {e['join_unmatched']}")
    if mt.get("ingest.join_empty_values") != e["join_empty_values"]:
        probs.append(
            f"join_empty_values {mt.get('ingest.join_empty_values')!r} ≠ {e['join_empty_values']}"
        )
    _, body = V.read_resolved(G.one(G.find_artifacts(synth_base["out"]), "precedent-raw"))
    if (body.get("params", {}).get("join") or {}).get("fields") != ["사건종류코드"]:
        probs.append(
            f"resolved params.join.fields = {(body.get('params', {}).get('join') or {}).get('fields')!r}"
        )
    if G.sources_toml()["precedent"]["join"]["fields"] != ["사건종류코드"]:
        probs.append("sources.toml precedent.join.fields ≠ [사건종류코드]")
    assert not probs, "\n".join(probs)


def _fences(text: str) -> list[list[str]]:
    out, cur = [], None
    for ln in text.split("\n"):
        if cur is None and ln.startswith("```text"):
            cur = []
        elif cur is not None and ln.startswith("```"):
            out.append(cur)
            cur = None
        elif cur is not None:
            cur.append(ln)
    return out


def box_preservation_problems(docs: dict, e: dict) -> list[str]:
    probs = []
    merged = docs.get(e["merged_annex"])
    uniform = docs.get(e["uniform_annex"])
    if merged is None or uniform is None:
        return [
            f"별표 문서 없음: {[k for k in (e['merged_annex'], e['uniform_annex']) if k not in docs]}"
        ]
    fences = _fences(merged["text"])
    if len(fences) != 1:
        probs.append(f"병합 칸 표의 ```text 코드 블록 수 {len(fences)} ≠ 1")
    elif fences[0] != e["fence_lines"]:
        probs.append(
            "코드 블록 안 줄이 원문과 다름(박스문자·줄머리·줄 안·끝 공백 그대로여야 함):\n"
            + "\n".join(
                f"  기대 {a!r}\n  실제 {b!r}"
                for a, b in zip(e["fence_lines"], fences[0] + [""] * 9, strict=False)
                if a != b
            )
        )
    if _fences(uniform["text"]):
        probs.append(
            "고른 칸 표가 코드 블록으로 남음(GFM 이어야 함 — 표 정규화는 prep 이지만 ingest 의 GFM 규칙은 그대로)"
        )
    rows = [
        [c.strip() for c in ln.strip().strip("|").split("|")]
        for ln in uniform["text"].splitlines()
        if ln.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", ln)
    ]
    if rows != e["gfm_rows"]:
        probs.append(f"고른 칸 표 GFM 행 {rows} ≠ {e['gfm_rows']}")
    return probs


def test_box_table_code_block_keeps_source(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["law"]
    docs = _docs(synth_base["out"], "law-text")
    probs = box_preservation_problems(docs, e)
    mt = G.measures(G.one(G.find_artifacts(synth_base["out"]), "law-text"))
    fb = {k: v for k, v in (mt.get("ingest.render_table_fallback_by_reason") or {}).items() if v}
    want = e["fallback_by_reason"]  # 계약 판 4: 별표 밖(부칙·목·조 본문) 표 구간도 셈
    if fb != want:
        probs.append(
            f"render_table_fallback_by_reason {fb} ≠ {want}(병합 칸은 조건 1 이 가장 앞선 위반)"
        )
    if mt.get("ingest.render_box_table_fallback") != sum(want.values()):
        probs.append(
            f"render_box_table_fallback {mt.get('ingest.render_box_table_fallback')!r} ≠ {sum(want.values())}"
        )
    assert not probs, "\n".join(probs)


def test_negative_box_preservation_checker(synth_base, synth_expect):
    """검사기 음성 대조: 코드 블록 줄의 공백을 정리(strip)하거나 박스문자를 걷어 낸 text 를 잡는다(그건 prep 의 일)."""
    _ok(synth_base)
    e = synth_expect["law"]
    docs = _docs(synth_base["out"], "law-text")
    caught = {}
    for label, fn in {
        "줄 strip": str.strip,
        "박스문자 걷기": lambda s: re.sub(r"[─-╿]", "", s),
    }.items():
        d2 = dict(docs)
        t = docs[e["merged_annex"]]["text"]
        fs = _fences(t)
        if not fs:
            pytest.skip("코드 블록이 없어 음성 대조를 만들 수 없음(양성 시험이 먼저 실패)")
        for ln in fs[0]:
            t = t.replace(ln, fn(ln), 1)
        d2[e["merged_annex"]] = {**docs[e["merged_annex"]], "text": t}
        caught[label] = box_preservation_problems(d2, e)
    print("음성 대조(괘선 코드 블록):", {k: v[:1] for k, v in caught.items()})
    assert all(caught.values()), caught
