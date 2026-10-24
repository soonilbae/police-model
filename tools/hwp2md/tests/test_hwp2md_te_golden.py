# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201, PLC0415 — 한글 문자열은 의도, 수는 fixture 에서 손으로 센 값, print 는 음성 대조 증거
"""실엔진 골든(test-engineer, 계약 판 1) — 모든 합성 fixture 를 진짜 rhwp 로 끝까지. `slow`(전체 묶음·CI 전체 잡).

기대값은 생성기의 손 기대 사실(EXPECT.json — 입력에서 도출, 구현을 보지 않음)과 계약 문장에서 온다.
그 위에 ① 독립 오라클 전부 ② 손실 장부 ③ 고르기·표본·층 고르기 재계산 ④ 재현성(두 루트 → 같은 content_id)
⑤ 제품 postcheck 의 음성 대조(산출물 사본을 한 군데씩 깨뜨려 그 검사 이름으로 실패, 원본은 통과) 를 본다.
"""

from __future__ import annotations

import json
import re
import unicodedata

import hwp2md_te_lib as L
import pytest

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("tool_installed")]


@pytest.fixture(scope="module")
def golden(tmp_path_factory, synth, need_rhwp):
    root = tmp_path_factory.mktemp("hwp2md_golden")
    env = L.Env(root).make()
    env.install_real(need_rhwp)
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    params = L.approved(env, L.base_params(d, cid, timeout_seconds=60))  # 파일럿 표본 → 승인 값(§0)
    r = L.run_convert(env, params, timeout=600)
    print(r.stdout[-1500:], r.stderr[-1500:])
    assert r.returncode == 0
    art = full_md(env)
    return {
        "env": env,
        "corpus": c,
        "raw": (d, cid),
        "params": params,
        "art": art,
        "recs": L.by_source(L.read_records(art)),
        "m": L.measures(art),
        "exp": L.expect(synth),
    }


def full_md(env):
    from pmodel_core import manifest as M

    arts = [a for a in L.md_artifacts(env) if not M.is_sample_artifact(M.read_manifest(a), a)]
    assert len(arts) == 1, arts
    return arts[0]


def rec(g, rel):
    return g["recs"]["raw:synthsrc/files/" + rel]


def body(r) -> str:
    return L.strip_markers(r["md"])


def in_order(text: str, parts: list[str]) -> bool:
    i = 0
    for p in parts:
        j = text.find(p, i)
        if j < 0:
            return False
        i = j + len(p)
    return True


def parts(r, role):
    return [p for p in r.get("page_parts") or [] if p["role"] == role]


# ── ① 오라클 · 장부 · 고르기 ─────────────────────────────────────────────────────────────────────────────


def test_oracle_all_checks(golden):
    fmts = {r["id"]: r["format"] for r in golden["corpus"].rows}
    got = L.failures(
        L.artifact_problems(
            golden["art"],
            formats=fmts,
            near_empty_chars=50,
            abs_paths=[str(golden["env"].root), str(L.ROOT)],
            tool_version="0.1.0",
        )
    )
    assert got == {}, json.dumps(got, ensure_ascii=False, indent=1)


def test_selection_recheck_and_ledger(golden):
    rows = golden["corpus"].rows
    sel, not_sel = L.select_rows(rows, "ingest_format")
    assert set(golden["recs"]) == {r["id"] for r in sel}
    m = golden["m"]
    assert L.ledger_problems(m, len(golden["recs"])) == []
    led = m["hwp2md.ledger"]
    assert (
        led["rows_in"] == len(rows)
        and led["rows_selected"] == len(sel)
        and led["rows_sampled_out"] == 0
    )
    assert m["hwp2md.selection"]["mode"] == "ingest_format"
    want = {f: sum(1 for r in sel if r["format"] == f) for f in {r["format"] for r in sel}}
    assert m["hwp2md.selection"]["selected_by_format"] == want


def test_measures_names_and_null_rules(golden):
    m = golden["m"]
    assert sorted(m) == sorted(L.tool_measure_names()), (
        "measures.json 키 = tool.toml [measures].names"
    )
    assert m["hwp2md.sample"] is None and m["hwp2md.extrapolated_full"] is None, (
        "전체 실행 = 표본 측정 null"
    )
    for k in L.tool_measure_names():
        if k not in ("hwp2md.sample", "hwp2md.extrapolated_full"):
            assert m[k] is not None, f"{k} 를 재지 않음(null)"
    assert m["hwp2md.timing"]["over_half_timeout"] == 0


def test_resolved_config_and_manifest(golden, need_rhwp):
    from pmodel_core import manifest as M

    man = M.read_manifest(golden["art"])
    assert M.validate_manifest(man, golden["art"]) == []
    assert man["type"] == "md_docs" and man["provenance_class"] == "human"
    assert man["parents"] == [{"role": "raw", "content_id": golden["raw"][1]}]
    ev = man["producer"]["engine_versions"] or {}
    sha = L.hashlib.sha256(need_rhwp.read_bytes()).hexdigest()
    assert sha in json.dumps(ev), (
        f"rhwp 바이너리 sha256 이 manifest producer.engine_versions 에 없음(§4.1): {ev}"
    )
    assert set(ev) == {"rhwp", "rhwp_commit", "rhwp_sha256", "rhwp_probe", "python"}, (
        f"키(§16 ⑤⑤): {sorted(ev)}"
    )
    assert ev["rhwp"] == "v0.8.7" and ev["rhwp_sha256"] == sha
    assert ev["rhwp_commit"] == L.tool_doc()["engines"]["rhwp"]["commit"]
    assert man["rights"]["store"] in ("allow", "poc_only")


# ── ② fixture 별 기대 사실 ───────────────────────────────────────────────────────────────────────────────


def test_hwpx_basic(golden):
    e, r = golden["exp"]["hwpx/basic.hwpx"], rec(golden, "hwpx/basic.hwpx")
    assert r["triage"]["exclude_reason"] is None and r["page_basis"] == "rhwp-layout"
    assert r["extractor"] == {"tool": "hwp2md", "engine": "rhwp", "engine_version": "v0.8.7"}
    b = body(r)
    assert in_order(b, e["body_in_order"]), f"본문 순서·문단 경계: {b[:400]!r}"
    for s in (*e["footnotes"], *e["header"], *e["footer"], *e["must_not_contain"]):
        assert s not in r["md"], (
            f"본문에 있으면 안 됨(각주·머리말·꼬리말은 page_parts, 미끼는 어디에도): {s}"
        )
    assert [p["text"].strip() for p in parts(r, "footnote")] and e["footnotes"][0] in parts(
        r, "footnote"
    )[0]["text"]
    fn = parts(r, "footnote")[0]
    if r["quality"].get("engine_path") == "doclang":  # 경로 A: 참조가 든 문단의 끝(D2-0187 ⑤)
        assert fn.get("anchor_char") == r["md"].index(e["body_in_order"][2]) + len(
            e["body_in_order"][2]
        )
    else:
        assert isinstance(fn.get("anchor_char"), int)
    assert any(e["header"][0] in p["text"] for p in parts(r, "header"))
    assert any(e["footer"][0] in p["text"] for p in parts(r, "footer"))
    (t,) = r["tables"]
    te = e["tables"][0]
    assert (t["rows"], t["cols"], t["cells"]) == (te["rows"], te["cols"], len(te["cells"]))
    assert t["merged_cells"] == sum(
        1 for x in te["cells"] if x["row_span"] > 1 or x["col_span"] > 1
    )
    frag = r["md"][t["start_char"] : t["end_char"]]
    assert 'colspan="2"' in frag and 'rowspan="2"' in frag
    assert len(r["figures"]) == e["pictures"] and "<!-- figure: 1 -->" in r["md"]
    assert ".bin" not in r["md"] and "_assets" not in r["md"], "엔진 그림 링크가 본문에 남음"
    assert "#" not in b, "제목 표지를 추측해 붙이지 않음(§3.2)"


def test_hwp5_basic_same_facts(golden):
    if not (golden["env"].corpus / "synthsrc/files/hwp/basic.hwp").is_file():
        pytest.skip("hwp/ fixture 없음(rhwp convert 로 만듦)")
    e, r = golden["exp"]["hwpx/basic.hwpx"], rec(golden, "hwp/basic.hwp")
    assert r["triage"]["exclude_reason"] is None
    assert in_order(body(r), e["body_in_order"])
    assert len(r["tables"]) == 1 and r["tables"][0]["merged_cells"] == 2
    assert r["quality"].get("integrity_check") in ("not_applicable", None)


def test_multi_section_order_and_pages(golden):
    e, r = golden["exp"]["hwpx/multi_section.hwpx"], rec(golden, "hwpx/multi_section.hwpx")
    assert in_order(body(r), e["body_in_order"]), (
        "구역 순서 = content.hpf spine(zip 멤버 순서 미끼)"
    )
    assert r["pages_total"] == 2 and [p["page"] for p in r["page_map"]] == [1, 2]
    assert r["md"].startswith("<!-- page: 1 -->\n")


def test_nfd_ctrl_normalized(golden):
    e, r = golden["exp"]["hwpx/nfd_ctrl.hwpx"], rec(golden, "hwpx/nfd_ctrl.hwpx")
    assert e["body_in_order"][0] in r["md"] and unicodedata.is_normalized("NFC", r["md"])
    assert "\u0085" not in r["md"] and "\u009f" not in r["md"]
    assert r["quality"]["control_removed"] >= 2


@pytest.mark.parametrize(
    "rel", ["hwpx/empty.hwpx", "docx/empty.docx", "hwpx/image_only.hwpx", "hwp/empty.hwp"]
)
def test_near_empty(golden, rel):
    if rel.startswith("hwp/") and "raw:synthsrc/files/" + rel not in golden["recs"]:
        pytest.skip("hwp/ fixture 없음")
    r = rec(golden, rel)
    assert r["triage"]["exclude_reason"] == "near_empty" and r["quality"]["body_chars"] < 50
    want_basis = "none" if rel.endswith(".docx") else "rhwp-layout"
    assert r["page_basis"] == want_basis, "near_empty 는 형식 쪽 기준 유지(D2-0193 ②)"
    assert "failure" not in r
    if rel == "hwpx/image_only.hwpx":
        assert len(r["figures"]) == 1 and r["quality"]["body_chars"] == 0


def test_hml_basic(golden):
    e, r = golden["exp"]["hml/basic.hml"], rec(golden, "hml/basic.hml")
    assert r["triage"]["exclude_reason"] is None and r["page_basis"] == "rhwp-layout"
    assert in_order(body(r), e["body_in_order"])
    # D2-0187 ⑤: 경로 B 는 머리말·꼬리말·각주를 본문과 가르지 못함 → page_parts 비우고 flag page_parts_mixed
    assert r.get("page_parts", []) == [] and "page_parts_mixed" in r["triage"]["flags"]
    assert len(r["tables"]) == 1 and r["tables"][0]["merged_cells"] == 2
    assert r["quality"].get("engine_path") == "markdown", (
        "HML 은 대체 경로 B(§4.3 — DocLang 이 HML 을 읽지 못함)"
    )
    assert "layout_line_breaks" in r["triage"]["flags"]


def test_docx_basic(golden):
    e, r = golden["exp"]["docx/basic.docx"], rec(golden, "docx/basic.docx")
    assert r["page_basis"] == "none" and r["pages_total"] is None and r["page_map"] == []
    assert r["extractor"]["engine"] == "hwp2md-docx"
    assert in_order(body(r), e["body_in_order"]) and "#" not in r["md"]
    for role, key in (("footnote", "footnotes"), ("header", "header"), ("footer", "footer")):
        assert e[key][0] not in r["md"]
        ps = parts(r, role)
        assert any(e[key][0] in p["text"] for p in ps) and all(p["page"] is None for p in ps)
    fn = parts(r, "footnote")[0]
    assert fn.get("anchor_char") == r["md"].index(e["body_in_order"][1]) + len(
        e["body_in_order"][1]
    ), "DOCX = 참조의 정확한 자리(문단 「첫 문단은 지어낸 문장이다.」 바로 뒤, D2-0187 ⑤)"
    (t,) = r["tables"]
    assert (t["rows"], t["cols"], t["cells"], t["merged_cells"], t["page"]) == (3, 3, 7, 2, None)


def test_xlsx_two_sheets(golden):
    e, r = golden["exp"]["xlsx/two_sheets.xlsx"], rec(golden, "xlsx/two_sheets.xlsx")
    assert r["page_basis"] == "xlsx-sheet" and r["pages_total"] == 2
    assert [p["label"] for p in r["page_map"]] == e["sheets_in_order"]
    assert r["md"].startswith('<!-- page: 1 label="첫시트" -->\n')
    for sheet, cells in e["sheet_cells"].items():
        for v in cells.values():
            assert str(v) in r["md"], f"{sheet} 칸 값 {v!r} 없음"
    assert "A2+B2" not in r["md"], "수식 문자열이 아니라 저장된 값(§3.3)"
    assert len(r["tables"]) == 2 and r["tables"][0]["merged_cells"] == 1
    assert 'colspan="2"' in r["md"][r["tables"][0]["start_char"] : r["tables"][0]["end_char"]]


@pytest.mark.parametrize(
    ("rel", "code"),
    [
        ("broken/truncated.hwpx", "UNSUPPORTED_FILE_FORMAT"),
        ("broken/zero.hwp", "EMPTY_FILE"),
        ("broken/not_hwp.hwp", "UNSUPPORTED_FILE_FORMAT"),
        ("broken/fake_ole.hwp", None),
        ("broken/missing_section.hwpx", None),
    ],
)
def test_broken_marked(golden, rel, code):
    r = rec(golden, rel)
    assert r["triage"]["exclude_reason"] == "conversion_error" and r["md"] == ""
    assert r["page_basis"] == "none", (
        "변환 실패 레코드는 형식과 무관하게 page_basis none(D2-0193 ②)"
    )
    assert r["failure"]["code"] and (code is None or r["failure"]["code"] == code), r["failure"]
    assert str(golden["env"].root) not in r["failure"]["detail"]


def test_bad_xml_partial_result(golden):
    r = rec(golden, "broken/bad_xml.hwpx")
    assert "partial_result" in r["triage"]["flags"], "끝 코드 0 부분 출력(§5.2 ⑤)을 표시해야 함"
    assert "Contents/section0.xml" in r["quality"]["xml_malformed_parts"]
    assert golden["m"]["hwp2md.partial_results"].get("hwpx") == 1


def test_hwpx_named_hwp(golden):
    r = rec(golden, "broken/hwpx_named.hwp")
    raw = next(x for x in golden["corpus"].rows if x["path"].endswith("broken/hwpx_named.hwp"))
    assert "format_mismatch" in raw["triage"]["flags"]
    assert r["triage"]["exclude_reason"] is None, "이름과 용기가 달라도 rhwp 가 알아봄(§2.2)"
    assert r["quality"].get("integrity_check") in ("not_applicable", "skipped")
    assert golden["m"]["hwp2md.format_mismatch_outcomes"]["hwp/zip"] == {
        "selected": 1,
        "ok": 1,
        "failed": 0,
    }


# ── ③ 재현성 · 표본 · 층 ─────────────────────────────────────────────────────────────────────────────────


def test_repro_second_root_same_content_id(golden, tmp_path, synth, need_rhwp):
    env = L.Env(tmp_path / "again").make()
    env.install_real(need_rhwp)
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    assert cid == golden["raw"][1]
    r = L.run_convert(env, L.approved(env, L.base_params(d, cid, timeout_seconds=60)), timeout=600)
    assert r.returncode == 0
    from pmodel_core import manifest as M

    a, b = M.read_manifest(golden["art"]), M.read_manifest(full_md(env))
    assert a["content_id"] == b["content_id"], (
        "같은 입력·파라미터·소스·엔진 → 같은 content_id(§12.2)"
    )
    drop = ("created", "host")
    assert {k: v for k, v in a.items() if k not in drop} == {
        k: v for k, v in b.items() if k not in drop
    }


def test_sample_deterministic(golden, tmp_path, synth, need_rhwp):
    rows = golden["corpus"].rows
    sel, _ = L.select_rows(rows, "ingest_format")
    want = {r["id"] for r in L.sample_rows(sel, {"files": 3})}
    cids = []
    for k in range(2):
        env = L.Env(tmp_path / f"s{k}").make()
        env.install_real(need_rhwp)
        c = L.standard_corpus(env.corpus, synth)
        d, cid = L.write_raw(env.output, c)
        r = L.run_convert(env, L.base_params(d, cid, sample={"files": 3}))
        assert r.returncode == 0, r.stderr[-800:]
        assert L.status(env, sample=True) is not None and L.status(env) is None, (
            "표본 status 는 status.sample.json"
        )
        art = L.only_md(env)
        assert set(L.by_source(L.read_records(art))) == want
        m = L.measures(art)
        assert m["hwp2md.sample"]["rows_sampled"] == 3 and m["hwp2md.extrapolated_full"] is not None
        assert m["hwp2md.ledger"]["rows_sampled_out"] == len(sel) - 3
        assert L.ledger_problems(m, 3) == []
        from pmodel_core import manifest as M

        man = M.read_manifest(art)
        assert M.is_sample_artifact(man, art)
        cids.append(man["content_id"])
    assert cids[0] == cids[1]


def test_pilot_strata_deterministic(golden, tmp_path, synth, need_rhwp):
    env = L.Env(tmp_path / "p").make()
    env.install_real(need_rhwp)
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    police = {c.rows[k]["attached_to"][0] for k in (0, 3, 5)}
    docs = [
        {
            "id": did,
            "metadata": {
                "src": {"소관부처명": "경찰청" if did in police else "다른청"},
                "triage": {"exclude_reason": None},
            },
        }
        for did in sorted({a for r in c.rows for a in r["attached_to"]})
    ]
    td, tcid = L.write_text(env.output, docs, raw_cid=cid)
    strata = [
        {
            "name": "police",
            "count": 2,
            "where": [{"field": "text.metadata.src.소관부처명", "values": ["경찰청"]}],
        },
        {"name": "none", "count": 1, "where": [{"field": "raw.magic", "values": ["parquet"]}]},
        {
            "name": "biggest",
            "count": 1,
            "order": "size_desc",
            "where": [{"field": "raw.format", "values": ["hwpx", "hwp"]}],
        },
    ]
    sel, _ = L.select_rows(c.rows, "ingest_format")
    want, by = L.pilot_rows(sel, strata, {x["id"]: x for x in docs})
    r = L.run_convert(
        env,
        L.base_params(
            d, cid, text=L.art_ref(td, tcid), sample={"files": 4}, pilot={"strata": strata}
        ),
    )
    assert r.returncode == 0, r.stderr[-800:]
    art = L.only_md(env)
    assert set(L.by_source(L.read_records(art))) == {x["id"] for x in want}
    assert L.measures(art)["hwp2md.sample"]["by_stratum"] == by


# ── ④ 제품 postcheck 음성 대조 ───────────────────────────────────────────────────────────────────────────


def _postcheck(env, art):
    return L.run_tool(env, "postcheck", ["--artifact", str(art), "--corpus-dir", str(env.corpus)])


def _mut_rec(rel, fn):
    def f(recs):
        for r in recs:
            if r["source_id"] == "raw:synthsrc/files/" + rel:
                fn(r)
        return recs

    return f


def _c1_in_body(r):
    """표식 뒤 첫 공백을 U+0085 로 — 길이·쪽 범위·글자 수(U+0085 는 공백 취급)를 흔들지 않고 제어문자만 넣음."""
    i = r["md"].index("-->\n") + 4
    j = r["md"].index(" ", i)
    r["md"] = r["md"][:j] + "\u0085" + r["md"][j + 1 :]


def _drop_first_marker(r):
    r["md"] = r["md"].replace("<!-- page: 1 -->\n", "", 1)


def _shift_table(r):
    r["tables"][0]["end_char"] -= 1


def _abs_in_measures(art):
    m = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    m["hwp2md.failure_codes"] = {**m["hwp2md.failure_codes"], "/DATA/leak": 0}
    (art / "measures.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")


def _break_ledger(art):
    m = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    m["hwp2md.ledger"]["documents_ok"] += 1
    (art / "measures.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")


POST_MUTATIONS = [
    (
        "text.nfc",
        _mut_rec("hwpx/basic.hwpx", lambda r: r.update(md=unicodedata.normalize("NFD", r["md"]))),
    ),
    (
        "hwp2md.control_chars",
        _mut_rec("hwpx/basic.hwpx", _c1_in_body),  # 길이 보존(쪽 범위 안 흔듦)
    ),
    (
        "hwp2md.body_chars_recount",
        _mut_rec(
            "hwpx/basic.hwpx",
            lambda r: r["quality"].update(body_chars=r["quality"]["body_chars"] + 1),
        ),
    ),
    ("hwp2md.tables_shape", _mut_rec("hwpx/basic.hwpx", _shift_table)),
    (
        "hwp2md.tables_shape",
        _mut_rec("hwpx/basic.hwpx", lambda r: r["quality"].update(engine_table_count=2)),
    ),
    (
        "hwp2md.figures_shape",
        _mut_rec("hwpx/basic.hwpx", lambda r: r["quality"].update(engine_image_count=0)),
    ),
    ("page.markers_match_map", _mut_rec("hwpx/multi_section.hwpx", _drop_first_marker)),
    (
        "hwp2md.engine_dispatch",
        _mut_rec("docx/basic.docx", lambda r: r.update(page_basis="rhwp-layout")),
    ),
    ("hwp2md.exclusion_consistent", _mut_rec("broken/zero.hwp", lambda r: r.update(md="남은 글"))),
    (
        "hwp2md.page_parts_shape",
        _mut_rec(
            "hwpx/basic.hwpx",
            lambda r: r["page_parts"].append({"page": 99, "role": "header", "text": "x"}),
        ),
    ),
    (
        "hwp2md.selection_recheck",
        lambda recs: [r for r in recs if not r["source_id"].endswith("docx/basic.docx")],
    ),
    ("record.order_by_id", lambda recs: list(reversed(recs))),
    (
        "hwp2md.engine_dispatch",
        _mut_rec("broken/zero.hwp", lambda r: r.update(page_basis="rhwp-layout")),
    ),  # D2-0193 ②
]


def test_product_postcheck_passes_original(golden, tmp_path):
    cp = L.copy_artifact(golden["art"], tmp_path / "out")
    r = _postcheck(golden["env"], cp)
    print(r.stdout[-400:], r.stderr[-400:])
    assert r.returncode == 0


@pytest.mark.parametrize(
    ("check", "mut"), POST_MUTATIONS, ids=[f"{k}-{n}" for n, (k, _m) in enumerate(POST_MUTATIONS)]
)
def test_product_postcheck_catches(golden, tmp_path, check, mut):
    cp = L.copy_artifact(golden["art"], tmp_path / "out")
    L.rewrite_records(cp, mut)
    L.refresh_manifest(cp)
    r = _postcheck(golden["env"], cp)
    out = r.stdout + r.stderr
    print(f"[음성 대조] {check} → rc={r.returncode}\n{out.strip()[-500:]}")
    assert r.returncode == 1, "postcheck 실패는 끝 코드 1(artifact_check_failed)"
    assert check in r.stderr, f"표준 오류에 실패한 검사 이름 {check} 가 없음(§16 ⑤⑦)"
    assert "artifact_check_failed" in out


@pytest.mark.parametrize(
    ("check", "mut"),
    [("hwp2md.no_absolute_paths", _abs_in_measures), ("hwp2md.ledger_closure", _break_ledger)],
)
def test_product_postcheck_catches_measures(golden, tmp_path, check, mut):
    cp = L.copy_artifact(golden["art"], tmp_path / "out")
    mut(cp)
    r = _postcheck(golden["env"], cp)
    out = r.stdout + r.stderr
    print(f"[음성 대조] {check} → rc={r.returncode}\n{out.strip()[-500:]}")
    assert r.returncode == 1 and check in out


def test_no_final_dir_without_manifest(golden):
    """산출물 규약: 최종 자리(<id 12자>/)에는 언제나 manifest 가 있고, 쓰다 만 것은 _tmp-* 에만."""
    out = golden["env"].output
    for p in (out / "hwp2md").rglob("*"):
        if p.is_dir() and re.fullmatch(r"[0-9a-f]{12}", p.name):
            assert (p / "manifest.json").is_file(), f"manifest 없는 최종 디렉터리: {p}"


def test_success_rate_flagged_and_meaning_copy(golden):
    """계약 판 1(되돌림 1·2회차): flag 붙은 문서도 성공에 들고 flag 별 수는 success_rate.flagged, 뜻 사본은 logs/measures_meaning.json."""
    sr = golden["m"]["hwp2md.success_rate"]
    assert isinstance(sr.get("flagged"), dict), f"success_rate.flagged 가 없음: {sr}"
    assert set(sr["flagged"]) <= set(L.md_docs_spec()["enums"]["triage_flags"]), (
        "flagged 는 최상위 한 벌(flag → 수)"
    )
    assert sr["flagged"].get("partial_result", 0) >= 1, (
        "bad_xml.hwpx 의 partial_result 가 세지지 않음"
    )
    assert sr["flagged"].get("layout_line_breaks", 0) >= 1, "HML(경로 B)의 layout_line_breaks"
    meaning = golden["art"] / "logs/measures_meaning.json"
    assert meaning.is_file()
    assert set(json.loads(meaning.read_text(encoding="utf-8"))) == set(L.tool_measure_names())


def test_producer_subset(golden):
    """§16 H34: 공용 md_docs 목록 중 pdf2md 전용 표시·칸(ocr_only·figure_text·blocks …)을 hwp2md 는 내지 않음."""
    assert L.producer_subset_problems(list(golden["recs"].values())) == []


def test_pilot_text_rule_product(golden, tmp_path, synth, need_rhwp):
    """D2-0184: 규칙 본문은 아니고 별표 문서(`<규칙 id>:annex1`)만 body_in_attachment — `text_rule.` 층이 그 규칙의 첨부를
    고르는 양성, 같은 조건을 `text.` 로 쓰면 0 건(음성 대조 — 넘김만 남음). raw. 점 경로(raw.origin.subtype)도 함께."""
    env = L.Env(tmp_path / "tr").make()
    env.install_real(need_rhwp)
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    target = next(r for r in c.rows if r["path"].endswith("hwpx/basic.hwpx"))
    rule = target["attached_to"][0]
    docs = [
        {"id": did, "metadata": {"triage": {"exclude_reason": None}}}
        for did in sorted({a for r in c.rows for a in r["attached_to"]})
    ]
    docs.append(
        {"id": f"{rule}:annex1", "metadata": {"triage": {"exclude_reason": "body_in_attachment"}}}
    )
    td, tcid = L.write_text(env.output, docs, raw_cid=cid)
    sel, _ = L.select_rows(c.rows, "ingest_format")
    tdocs = {x["id"]: x for x in docs}
    results = {}
    for kind in ("text_rule", "text"):
        strata = [
            {
                "name": "attach",
                "count": 1,
                "where": [
                    {
                        "field": f"{kind}.metadata.triage.exclude_reason",
                        "values": ["body_in_attachment"],
                    }
                ],
            },
            {
                "name": "annex_rest",
                "count": 1,
                "where": [{"field": "raw.origin.subtype", "values": ["annex"]}],
            },
        ]
        want, by = L.pilot_rows(sel, strata, tdocs)
        r = L.run_convert(
            env,
            L.base_params(
                d, cid, text=L.art_ref(td, tcid), sample={"files": 2}, pilot={"strata": strata}
            ),
            run_name=f"pilot-{kind}",
        )
        assert r.returncode == 0, r.stderr[-800:]
        st = L.status(env, f"pilot-{kind}", sample=True)
        art = env.output / st["md"]
        got = set(L.by_source(L.read_records(art)))
        results[kind] = (got, by)
        assert got == {x["id"] for x in want}
        assert L.measures(art)["hwp2md.sample"]["by_stratum"] == by
    print(f"[음성 대조] text_rule → {results['text_rule'][1]} / text → {results['text'][1]}")
    assert (
        target["id"] in results["text_rule"][0] and results["text_rule"][1]["attach"]["picked"] == 1
    )
    assert target["id"] not in results["text"][0] and results["text"][1]["attach"]["picked"] == 0


def test_source_tag_text_escaped(golden):
    """D2-0187 ②: 표 밖 원천 글자의 `<table`·`<!--` 는 이스케이프(실행 전체를 세우지 않음), 본문의 /DATA/ 는 원천 사실(통과)."""
    e, r = golden["exp"]["hwpx/tag_text.hwpx"], rec(golden, "hwpx/tag_text.hwpx")
    assert r["triage"]["exclude_reason"] is None and r.get("tables", []) == []
    for frag in e["must_contain"]:
        assert frag in r["md"], frag
    assert "<table" not in r["md"].lower()
    assert (
        r["quality"]["source_table_tag_escaped"] == 1
        and r["quality"]["source_comment_escaped"] == 1
    )
    ci = golden["m"]["hwp2md.char_issues"]
    assert ci["source_table_tag_escaped"] >= 1 and ci["source_comment_escaped"] >= 1


def test_failure_groups(golden):
    """D2-0187 ⑨: 실패 묶음 = 도구 상수 대응표(code → 묶음)로 센 수, 합 = 실패 문서 수."""
    fg = golden["m"]["hwp2md.failure_groups"]
    allowed = {
        "locked",
        "broken",
        "unsupported_or_broken",
        "unsupported_version",
        "timeout",
        "tool_mismatch",
        "other",
    }
    assert set(fg) <= allowed, fg
    fails = sum(1 for x in golden["recs"].values() if x["triage"]["exclude_reason"] in L.FAIL3)
    assert sum(fg.values()) == fails
