# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""CLI 층 시험 — `python -m pmodel_ingest register --recipe recipes/police --out <루트>` 를 fixture corpus 로 한 번 돌려
산출물(raw_files·text_jsonl × 세 원천)을 **독립 오라클**(pmodel_testing.artifacts)·골든 기대값·census 수지로 대조한다.

CLI 는 소켓을 막은 subprocess 로 돈다(sitecustomize, T-24). 제품 코드는 import 하지 않는다(산출물을 파일로 읽음).
"""

from __future__ import annotations

import json

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A

MAIN_KINDS = {"law_main", "precedent", "admrul_main"}
RECORDS = {"law": 8, "precedent": 7, "admrul": 9}  # fixture 입력 레코드 수(make_fixtures.py)
# 연혁 판(현행여부 N) — 레시피 기본 register_only(D2-0058 ③)라 문서를 내지 않음: 2116359·2111579 (계약 판 3 §3)
HISTORY = {"law": None, "precedent": None, "admrul": 2}
INPUT_FILES = {"law": 8, "precedent": 1, "admrul": 9}
ATTACH_ROWS = {"law": 0, "precedent": 0, "admrul": 8}
# 001431(年) · 120537(兩) · 2116359(連) — 모두 한자 호환 글자. 2116359 는 연혁 판이라 렌더하지 않으므로 「렌더에 들어간 텍스트
# 필드 기준」(§2.6 NFC 행)으로 admrul 은 0
NFC_RECORDS = {"law": 1, "precedent": 1, "admrul": 0}
# ingest.md §5. admrul 의 empty_body(2111579 의 빈 별표)는 연혁 판 레코드라 register_only 에서 문서가 없음
EXCLUDES = {"law": {}, "precedent": {"empty_body": 2}, "admrul": {"body_in_attachment": 1}}
FALLBACK_REASONS = {
    "merged_columns",
    "ambiguous_rows",
    "text_on_rule",
    "merged_rows",
    "too_small",
    "text_loss",
}  # ingest.md §4.1 조건 1~6
FOREIGN_KEYS = {
    "emphasis",
    "link",
    "image",
    "footnote_ref",
    "inline_code",
    "blockquote",
    "html_tag",
    "html_entity",
    "cdata_marker",
    "pipe_line",
}  # ingest.md §2.6 dialect_foreign_syntax 닫힌 목록


def _ok(full_run):
    r = full_run["proc"]
    assert r.returncode == 0, (
        f"register 종료코드 {r.returncode}\n--- stdout ---\n{r.stdout[-3000:]}\n--- stderr ---\n{r.stderr[-3000:]}"
    )
    return G.find_artifacts(full_run["out"])


def test_register_exit_zero(full_run):
    _ok(full_run)


def test_six_artifacts(full_run):
    arts = _ok(full_run)
    want = {f"{s}-{k}" for s in G.SOURCES for k in ("raw", "text")}
    assert set(arts) == want, f"산출물 이름 기대 {sorted(want)}, 실제 {sorted(arts)}"
    for n in want:
        G.one(arts, n)


@pytest.mark.parametrize("source", G.SOURCES)
def test_manifest_lineage_and_rights(full_run, source):
    from pmodel_core import manifest as CM

    arts = _ok(full_run)
    raw, text = G.one(arts, f"{source}-raw"), G.one(arts, f"{source}-text")
    probs = []
    for art, ty in ((raw, "raw_files"), (text, "text_jsonl")):
        m = G.manifest(art)
        probs += [f"{art.parent.name}: {x}" for x in CM.validate_manifest(m, art)]
        probs += [f"{art.parent.name}: verify {x}" for x in CM.verify_dir(art)]
        if m.get("type") != ty:
            probs.append(f"{art.parent.name}: type {m.get('type')!r} ≠ {ty}")
        if m.get("producer", {}).get("tool") != "ingest":
            probs.append(f"{art.parent.name}: producer.tool ≠ ingest")
        if art.name != m["content_id"].split(":")[-1][:12]:
            probs.append(f"{art.parent.name}: 디렉터리 이름 ≠ content_id 앞 12자")
    mr, mt = G.manifest(raw), G.manifest(text)
    if mr.get("parents") != []:
        probs.append(f"raw parents 기대 [], 실제 {mr.get('parents')}")
    if mt.get("parents") != [{"role": "raw", "content_id": mr["content_id"]}]:
        probs.append(f"text parents 기대 raw 하나, 실제 {mt.get('parents')}")
    st = G.sources_toml()[source]
    want_rights = {a: st.get(a, "deny") for a in CM.RIGHT_ACTIONS}
    for nm, m in (("raw", mr), ("text", mt)):
        got = {a: m.get("rights", {}).get(a, "deny") for a in CM.RIGHT_ACTIONS}
        if got != want_rights:
            probs.append(f"{nm} rights {got} ≠ sources.toml {want_rights}")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_oracle_text_jsonl(full_run, source, types_toml):
    arts = _ok(full_run)
    rep = A.check_text_jsonl(
        G.one(arts, f"{source}-text"),
        types_toml,
        with_extra=False,
        id_fields=G.sources_toml()[source].get("id_fields"),
    )
    assert not A.failures(rep), json.dumps(A.failures(rep), ensure_ascii=False, indent=1)[:4000]


@pytest.mark.parametrize("source", G.SOURCES)
def test_oracle_raw_files(full_run, source, types_toml):
    arts = _ok(full_run)
    rep = A.check_raw_files(
        G.one(arts, f"{source}-raw"), types_toml, corpus_dir=full_run["corpus"], source_key=source
    )
    assert not A.failures(rep), json.dumps(A.failures(rep), ensure_ascii=False, indent=1)[:4000]


def _cases():
    for src in G.SOURCES:
        for e in G.load_expected(src):
            yield pytest.param(src, e, id=f"{src}-{'-'.join(map(str, G.exp_key(e)))}")


@pytest.fixture(scope="module")
def cli_docs(full_run):
    arts = _ok(full_run)
    return {s: A.read_documents(G.one(arts, f"{s}-text")) for s in G.SOURCES}


@pytest.mark.parametrize("source, exp", list(_cases()))
def test_cli_golden(cli_docs, source, exp):
    groups = G.group_docs(cli_docs[source], source)
    docs = groups.get(G.exp_key(exp), [])
    if G.is_history(exp):
        # 레시피 기본 register_only(D2-0058 ③): 연혁 판 레코드는 문서(main·부칙·별표)를 내지 않음 — 기대값은 아래 include 시험이 봄
        assert not docs, f"register_only 인데 연혁 판 문서가 나옴: {[d.get('id') for d in docs]}"
        return
    probs = G.expectation_problems(docs, exp, with_metadata=True)
    for d in docs:
        probs += [f"[{d.get('id')}] {x}" for x in G.generic_problems(d, source=source)]
    assert not probs, f"{exp['why']}\n" + "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_every_document_belongs_to_an_expected_record(cli_docs, source):
    want = {G.exp_key(e) for e in G.load_expected(source)}
    stray = [d.get("id") for d in cli_docs[source] if G.doc_key(d, source) not in want]
    assert not stray, f"기대 레코드에 속하지 않는 문서(식별 필드 없음·틀림): {stray}"


@pytest.mark.parametrize("source", G.SOURCES)
def test_raw_file_ref(full_run, cli_docs, source):
    """ingest.raw_file_ref: 모든 문서의 metadata.raw_file_id 가 raw_files 에 있고 raw_sha256 이 그 행 sha256."""
    arts = _ok(full_run)
    rows = {r["id"]: r for r in A.read_index(G.one(arts, f"{source}-raw"))}
    bad = []
    for d in cli_docs[source]:
        m = d.get("metadata") or {}
        r = rows.get(m.get("raw_file_id"))
        if r is None or r.get("sha256") != m.get("raw_sha256"):
            bad.append((d.get("id"), m.get("raw_file_id")))
    assert not bad, bad


def _raw_rows(full_run, source):
    return A.read_index(G.one(_ok(full_run), f"{source}-raw"))


@pytest.mark.parametrize("source", G.SOURCES)
def test_raw_record_rows(full_run, source):
    """텍스트 원천 파일마다 raw 행 하나(origin.subtype = record), id = raw:<path>."""
    rows = [
        r for r in _raw_rows(full_run, source) if (r.get("origin") or {}).get("subtype") == "record"
    ]
    probs = []
    if len(rows) != INPUT_FILES[source]:
        probs.append(f"record 행 {len(rows)} ≠ 입력 파일 {INPUT_FILES[source]}")
    for r in rows:
        if r.get("id") != f"raw:{r.get('path')}":
            probs.append(f"id {r.get('id')!r} ≠ raw:<path>")
        if r.get("attached_to") != []:
            probs.append(
                f"{r.get('path')}: 텍스트 원천 파일의 attached_to 는 빈 목록이어야 함: {r.get('attached_to')}"
            )
        if (r.get("triage") or {}).get("canonical") is not True:
            probs.append(f"{r.get('path')}: 첨부가 아닌 행은 canonical = true")
    assert not probs, "\n".join(probs)


def _attach_cases():
    for e in G.load_expected("admrul"):
        for r in e.get("raw", []):
            yield pytest.param(e, r, id=r["path"].rsplit("/", 1)[-1])


@pytest.mark.parametrize("exp, want", list(_attach_cases()))
def test_admrul_attachment_rows(full_run, exp, want):
    rows = {r.get("path"): r for r in _raw_rows(full_run, "admrul")}
    r = rows.get(want["path"])
    assert r is not None, f"첨부 행 없음: {want['path']}"
    tri = r.get("triage") or {}
    probs = []
    for k in ("format", "magic", "size", "sha256"):
        if r.get(k) != want[k]:
            probs.append(f"{k} 기대 {want[k]!r}, 실제 {r.get(k)!r}")
    if r.get("id") != f"raw:{want['path']}":
        probs.append(f"id {r.get('id')!r}")
    if (r.get("origin") or {}).get("subtype") != want["kind"]:
        probs.append(
            f"origin.subtype 기대 {want['kind']!r}, 실제 {(r.get('origin') or {}).get('subtype')!r}"
        )
    if r.get("attached_to") != [exp["ids"][0]]:
        probs.append(f"attached_to 기대 {[exp['ids'][0]]}, 실제 {r.get('attached_to')}")
    if tri.get("canonical") is not want["canonical"]:
        probs.append(f"canonical 기대 {want['canonical']}, 실제 {tri.get('canonical')}")
    if (
        "canonical_of_path" in want
        and tri.get("canonical_of") != f"raw:{want['canonical_of_path']}"
    ):
        probs.append(
            f"canonical_of 기대 raw:{want['canonical_of_path']}, 실제 {tri.get('canonical_of')}"
        )
    for f in want.get("flags_include", []):
        if f not in (tri.get("flags") or []):
            probs.append(f"flag {f} 없음: {tri.get('flags')}")
    if tri.get("route") is not None or tri.get("convert") is not None:
        probs.append(
            f"route_assignment=none 인데 route={tri.get('route')!r} convert={tri.get('convert')!r}"
        )
    assert not probs, "\n".join(probs)


_V8_ROUTE_META = (
    "ingest.route_counts",
    "ingest.convert_counts",
    "ingest.relevance_tier_meta_counts",
    "ingest.meta_join",
)


def _conditional_null(name: str, source: str) -> bool:
    """자기 쪽 안의 null 닫힌 목록 ②~⑤(tool.toml [measures] 주석, 계약 판 3): attach_* 는 attachments 있는 admrul 만 값,
    join_* 는 join 있는 precedent 만 값, render_amend_tags_moved 는 amend_tags 없는 precedent 에서 null,
    records_history_excluded 는 history_versions 없는 law·precedent 에서 null."""
    if name.startswith("ingest.attach_"):
        return source != "admrul"
    if name.startswith("ingest.join_"):
        return source != "precedent"
    if name == "ingest.render_amend_tags_moved":
        return source == "precedent"
    if name == "ingest.records_history_excluded":
        return source != "admrul"
    if (
        name in _V8_ROUTE_META
    ):  # 계약 판 8 §13.6: route_assignment = none·relevance_meta = none·meta_index 없음 — 세 원천 모두
        return True
    if (
        name == "ingest.records_out_of_scope_excluded"
    ):  # ⑥(계약 판 5): out_of_scope_subsets 가 빔 — 세 원천 모두
        return True
    # ⑦(계약 판 7): sample = null(표본 실행 아님) ⑧ register_only = false·register_only_subsets 빔
    return name in (
        "ingest.sample",
        "ingest.extrapolated_full",
        "ingest.records_register_only_excluded",
        "ingest.records_language_register_only",  # ⑨(계약 판 10): languages_allowed = null
        "ingest.json_repairs",  # ⑫(계약 판 13): 어댑터가 bench_items 가 아니면 null
        "ingest.qa_file_shapes",  # ⑫(계약 판 13)
        "ingest.records_declared_excluded",  # 판 15(§21.2): record_exclusions 가 빔이면 null
    )


@pytest.mark.parametrize("source", G.SOURCES)
def test_measures_sides_and_nulls(full_run, source, tool_doc):
    """두 산출물의 measures.json 키 집합 = [measures].names. 쪽은 [measures].raw_side·both 가 정본(이름 접두로 추정하지 않음):
    자기 쪽이 아닌 값은 null, 자기 쪽 안에서도 원천에 해당 없으면 null, 그 밖은 값이 있어야 함(0 은 「쟀더니 0」)."""
    arts = _ok(full_run)
    m = tool_doc["measures"]
    names, raw_side, both = list(m["names"]), set(m["raw_side"]), set(m["both"])
    qa_side = set(m.get("qa_side", []))  # 계약 판 5: qa 쪽 — QA 없는 세 원천의 raw·text 에서는 null
    assert raw_side <= set(names) and both <= set(names) and not (raw_side & both), (
        "raw_side·both 가 names 안이 아니거나 겹침"
    )
    text_side = set(names) - raw_side - both - qa_side
    probs = []
    for kind, mine in (("raw", raw_side), ("text", text_side)):
        ms = G.measures(G.one(arts, f"{source}-{kind}"))
        if set(ms) != set(names):
            probs.append(
                f"{source}-{kind}: 키 집합 ≠ names — 빠짐 {sorted(set(names) - set(ms))}, 남음 {sorted(set(ms) - set(names))}"
            )
        for n in names:
            v = ms.get(n)
            own = n in mine or n in both
            if not own and v is not None:
                probs.append(f"{source}-{kind}: 자기 쪽이 아닌 {n} = {v!r}(null 이어야 함)")
            elif own and _conditional_null(n, source) and v is not None:
                probs.append(
                    f"{source}-{kind}: 원천에 해당 없는 {n} = {v!r}(null 이어야 함, 0 아님)"
                )
            elif own and not _conditional_null(n, source) and v is None:
                probs.append(
                    f"{source}-{kind}: 자기 쪽 {n} 가 null(재야 함 — 없으면 0 또는 빈 dict)"
                )
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_measures_balanced(full_run, cli_docs, source):
    """census 수지 — 값은 그 measure 의 쪽 산출물에서 읽는다."""
    arts = _ok(full_run)
    mr, mt = G.measures(G.one(arts, f"{source}-raw")), G.measures(G.one(arts, f"{source}-text"))
    docs, rows = cli_docs[source], _raw_rows(full_run, source)
    exp_raw = {
        "ingest.input_files": INPUT_FILES[source],
        "ingest.raw_entries": len(rows),
        "ingest.path_nfc_collisions": 0,
        "ingest.attach_index_rows": ATTACH_ROWS[source] if source == "admrul" else None,
        "ingest.attach_rows_missing": 0 if source == "admrul" else None,
        "ingest.attach_unindexed_files": 0 if source == "admrul" else None,
        "ingest.attach_sha256_mismatch": 0 if source == "admrul" else None,
        "ingest.attach_noncanonical": 1 if source == "admrul" else None,
    }
    exp_text = {
        "ingest.records_read": RECORDS[source],
        "ingest.records_parse_error": 0,
        "ingest.documents": len(docs),
        "ingest.nfc_changed_records": NFC_RECORDS[source],
        "ingest.text_chars": sum(len(d["text"]) for d in docs),
        "ingest.cdata_markers_removed": 0,
        "ingest.join_unmatched": 0 if source == "precedent" else None,
        "ingest.records_history_excluded": HISTORY[source],
    }
    probs = [
        f"raw {k} 기대 {v!r}, 실제 {mr.get(k)!r}" for k, v in exp_raw.items() if mr.get(k) != v
    ]
    probs += [
        f"text {k} 기대 {v!r}, 실제 {mt.get(k)!r}" for k, v in exp_text.items() if mt.get(k) != v
    ]
    by_kind = mt.get("ingest.documents_by_kind") or {}
    if sum(by_kind.values()) != len(docs):
        probs.append(f"documents_by_kind 합 {sum(by_kind.values())} ≠ 문서 {len(docs)}")
    ex = {k: v for k, v in (mt.get("ingest.exclude_reason_counts") or {}).items() if v}
    if ex != EXCLUDES[source]:
        probs.append(f"exclude_reason_counts 기대 {EXCLUDES[source]}, 실제 {ex}")
    cls = {k: v for k, v in (mt.get("ingest.nfc_changed_by_class") or {}).items() if v}
    want_cls = {"cjk_compat_ideograph": NFC_RECORDS[source]} if NFC_RECORDS[source] else {}
    if cls != want_cls:
        probs.append(f"nfc_changed_by_class(0 아닌 값) 기대 {want_cls}, 실제 {cls}")
    fs = mt.get("ingest.dialect_foreign_syntax")
    if (
        not isinstance(fs, dict)
        or not set(fs) <= FOREIGN_KEYS
        or any(not isinstance(v, int) or v < 0 for v in fs.values())
    ):
        probs.append(f"dialect_foreign_syntax 가 닫힌 목록 10개 키 → 0 이상 정수가 아님: {fs!r}")
    elif fs.get("cdata_marker", 0) != 0:
        probs.append(
            f"dialect_foreign_syntax.cdata_marker = {fs['cdata_marker']}(정규화 1 뒤 0 이어야 정상)"
        )
    if source == "law" and not (
        isinstance(mt.get("ingest.html_entities_unescaped"), int)
        and mt["ingest.html_entities_unescaped"] >= 2
    ):
        probs.append(
            f"law html_entities_unescaped 기대 ≥ 2(011488 별표제목 &lt;·&gt;), 실제 {mt.get('ingest.html_entities_unescaped')!r}"
        )
    fb = mt.get("ingest.render_table_fallback_by_reason")
    if isinstance(fb, dict) and sum(fb.values()) != mt.get("ingest.render_box_table_fallback"):
        probs.append(
            f"render_table_fallback_by_reason 합 {sum(fb.values())} ≠ render_box_table_fallback {mt.get('ingest.render_box_table_fallback')}"
        )
    if isinstance(fb, dict) and not set(fb) <= FALLBACK_REASONS:
        probs.append(f"fallback 사유 이름이 닫힌 목록 밖: {sorted(set(fb) - FALLBACK_REASONS)}")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_one_main_document_per_record(cli_docs, source):
    """ingest.record_document_closure: main 문서 + 파싱 실패 + 스텁 + 연혁 판 제외 = 읽은 레코드(fixture 는 파싱 실패·스텁 0)."""
    mains = [d for d in cli_docs[source] if (d.get("metadata") or {}).get("doc_kind") in MAIN_KINDS]
    keys = [G.doc_key(d, source) for d in mains]
    assert len(mains) == RECORDS[source] - (HISTORY[source] or 0) and len(set(keys)) == len(keys), (
        len(mains),
        keys,
    )


@pytest.mark.parametrize(
    "exp",
    [e for e in G.load_expected("admrul") if G.is_history(e)],
    ids=lambda e: "-".join(map(str, G.exp_key(e))),
)
def test_history_record_raw_row(full_run, exp):
    """연혁 판 레코드 파일의 raw 행: exclude_reason = noncurrent_version, flags 에 같은 이름(exclude_reason ⊆ flags, §5)."""
    rows = [
        r
        for r in _raw_rows(full_run, "admrul")
        if (r.get("origin") or {}).get("subtype") == "record"
        and r["path"]
        .rsplit("/", 1)[-1]
        .startswith(f"{exp['key']['행정규칙ID']}_{exp['key'].get('행정규칙일련번호', '')}")
    ]
    assert len(rows) == 1, [r["path"] for r in rows]
    tri = rows[0].get("triage") or {}
    assert tri.get("exclude_reason") == "noncurrent_version" and "noncurrent_version" in (
        tri.get("flags") or []
    ), tri


@pytest.fixture(scope="module")
def include_docs(tmp_path_factory, fixture_corpus):
    """history_versions = include(config.local.yaml) 로 admrul 만 — 연혁 판 레코드의 골든을 그대로 대조."""
    import shutil

    base = tmp_path_factory.mktemp("include_real")
    rec = base / "recipe"
    shutil.copytree(G.ROOT / "recipes/police", rec)
    (rec / "config.local.yaml").write_text(
        "sources:\n  use:\n    admrul_history_versions: include\n", encoding="utf-8"
    )
    r = G.run_register(
        fixture_corpus, base / "out", base / "work", recipe=rec, extra=("--source", "admrul")
    )
    assert r.returncode == 0, (
        f"include 실행 종료코드 {r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    )
    return A.read_documents(G.one(G.find_artifacts(base / "out"), "admrul-text"))


@pytest.mark.parametrize(
    "exp",
    [e for e in G.load_expected("admrul") if G.is_history(e)],
    ids=lambda e: "-".join(map(str, G.exp_key(e))),
)
def test_cli_golden_history_include(include_docs, exp):
    docs = G.group_docs(include_docs, "admrul").get(G.exp_key(exp), [])
    probs = G.expectation_problems(docs, exp, with_metadata=True)
    for d in docs:
        probs += [f"[{d.get('id')}] {x}" for x in G.generic_problems(d, source="admrul")]
        fl = ((d.get("metadata") or {}).get("triage") or {}).get("flags") or []
        if "noncurrent_version" not in fl:
            probs.append(f"[{d.get('id')}] include 인데 flag noncurrent_version 없음: {fl}")
    assert not probs, f"{exp['why']}\n" + "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_resolved_config_source_review(full_run, source):
    """ingest.md §2.2: resolved_config.yaml 에 params 옆 source_review = {source, pending_human_decision, basis} — sources.toml 값 그대로."""
    arts = _ok(full_run)
    st = G.sources_toml()[source]
    want = {
        "source": source,
        "pending_human_decision": st.get("pending_human_decision"),
        "basis": st.get("basis"),
    }
    probs = []
    for kind in ("raw", "text"):
        rc = (G.one(arts, f"{source}-{kind}") / "resolved_config.yaml").read_text(encoding="utf-8")
        body = json.loads(
            "".join(ln for ln in rc.splitlines(True) if not ln.lstrip().startswith("#"))
        )
        got = body.get("source_review")
        if got != want:
            probs.append(f"{source}-{kind}: source_review 기대 {want}, 실제 {got!r}")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_manifest_contract_version_matches_declaration(full_run, source, tool_doc):
    arts = _ok(full_run)
    want = tool_doc["tool"]["contract_version"]
    got = {k: G.manifest(G.one(arts, f"{source}-{k}"))["contract_version"] for k in ("raw", "text")}
    assert set(got.values()) == {want}, f"manifest contract_version {got} ≠ tool.toml {want}"
