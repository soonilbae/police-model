# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001
"""계약 판 4 시험(2026-10-16) — 괘선 표 판정 범위 확장·목록 안 블록·한 줄 가로선·paths.origin·--params 꾸러미, 사용자 점검 N4·N5·N8.

정본: docs/tools/ingest.md 판 4 §1(--params)·§2.2(origin)·§4.1 「박스문자 표」·공백 규칙·§5(register_only 의 superseded·dup_group),
tool.toml contract_version·[measures] 주석, types.toml dialect.md_v1_syntax. 기대값은 fixtures/make_synthetic.py 의 EXPECT(손 도출).
"""

from __future__ import annotations

import json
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


def _fence_line_set(text: str) -> set[int]:
    """울타리 안(울타리 줄 포함) 줄 번호 집합 — 여는 줄의 접두와 같은 접두의 닫는 줄로 짝지음."""
    lines, inside, i = text.split("\n"), set(), 0
    while i < len(lines):
        m = re.match(r"^( *)(`{3,})", lines[i])
        if m:
            pre, k = m.group(1), i + 1
            while k < len(lines) and lines[k] != pre + m.group(2):
                k += 1
            inside.update(range(i, min(k, len(lines) - 1) + 1))
            i = k + 1
            continue
        i += 1
    return inside


def _prose_problems(text: str, frags: list[str]) -> list[str]:
    inside = _fence_line_set(text)
    lines = text.split("\n")
    probs = []
    for f in frags:
        hit = [i for i, ln in enumerate(lines) if f in ln]
        if not hit:
            probs.append(f"{f!r} 가 text 에 없음")
        elif any(i in inside for i in hit):
            probs.append(f"{f!r} 가 코드 블록 안에 들어감(별표 밖 줄 중간 괘선은 산문)")
    return probs


# ── 1. 부칙 안 여러 줄 괘선 표 → 0열 울타리 원문 그대로 ─────────────────────────────


def test_addenda_box_table_fence_at_col0(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["addenda"]]["text"]
    f = V.find_fence(t, e["addenda_fence_lines"])
    probs = []
    if f is None:
        probs.append("부칙 괘선 표가 원문 그대로 든 ```text 블록이 없음")
    elif f[2] != 0:
        probs.append(f"부칙(목록 밖) 표 블록이 0열이 아님: 접두 {f[2]}칸")
    probs += _prose_problems(t, [e["addenda_before"], e["addenda_after"]])
    assert not probs, "\n".join(probs) + "\n--- text ---\n" + t


# ── 2. 목·호 안 괘선 표: 2d+2 접두·앞뒤 빈 줄·원문·다음 항목 ───────────────────────────


def test_list_item_blocks(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["main"]]["text"]
    probs = V.item_block_problems(
        t,
        item_first=e["ho_first"],
        depth=e["ho_depth"],
        kind="table",
        rows=e["gfm_rows"],
        after=e["ho_after"],
    )
    probs += V.item_block_problems(
        t,
        item_first=e["mok_first"],
        depth=e["mok_depth"],
        kind="fence",
        content=e["mok_fence_lines"],
        after=e["mok_after"],
        next_item=e["mok_next"],
    )
    probs += G.whitespace_problems(t)
    assert not probs, "\n".join(probs) + "\n--- text ---\n" + t


def test_list_item_blocks_commonmark(synth_base, synth_expect):
    """독립 CommonMark 파서(markdown-it)로: 목 안 울타리의 부모 항목 = 그 목, 내용 = 원문 줄, 호 안 표의 부모 = 그 호,
    들여쓰기 코드 블록 0(목록이 끊겨 깊은 항목이 코드로 읽히지 않음)."""
    _ok(synth_base)
    e = synth_expect["law"]
    docs = _docs(synth_base["out"], "law-text")
    texts = [docs[k]["text"] for k in sorted(docs)]
    res = V.commonmark_blocks(texts)
    if res is None:
        pytest.skip("markdown-it(CommonMark 파서)가 없는 기계")
    blocks = [b for r in res for b in r]
    probs = []
    if any(b["type"] == "code_block" for b in blocks):
        probs.append(
            f"들여쓰기 코드 블록이 생김: {[b for b in blocks if b['type'] == 'code_block'][:2]}"
        )
    want = "\n".join(e["mok_fence_lines"]) + "\n"
    mok = [
        b
        for b in blocks
        if b["type"] == "fence"
        and b["content"] == want
        and (b["item"] or "") == "- " + e["mok_first"]
    ]
    if not mok:
        probs.append(
            f"목 「{e['mok_first']}」 을 부모로 가진 원문 그대로의 울타리가 없음: "
            f"{[(b['item'], b['depth']) for b in blocks if b['type'] == 'fence']}"
        )
    if not any(
        b["type"] == "table_open" and (b["item"] or "") == "- " + e["ho_first"] for b in blocks
    ):
        probs.append(
            f"호 「{e['ho_first']}」 를 부모로 가진 GFM 표가 없음: "
            f"{[(b['item'], b['depth']) for b in blocks if b['type'] == 'table_open']}"
        )
    assert not probs, "\n".join(probs)


# ── 3·4. 별표 밖 줄 중간 괘선은 산문 · 항목 첫 줄은 표 후보 아님 ─────────────────────────


def test_midline_box_outside_annex_is_prose(synth_base, synth_expect):
    _ok(synth_base)
    e, a = synth_expect["law"], synth_expect["admrul"]
    t = _docs(synth_base["out"], "law-text")[e["main"]]["text"]
    probs = _prose_problems(t, e["midline_prose"])
    ad = _docs(synth_base["out"], "admrul-text")[a["tags_addenda"]]["text"]
    probs += _prose_problems(ad, [a["addenda_midline"]])
    if "```" in ad:
        probs.append("줄바꿈 잃은 행정규칙 부칙에 코드 블록이 생김")
    assert not probs, "\n".join(probs)


def test_item_first_line_not_table_candidate(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["main"]]["text"]
    lines = t.split("\n")
    hit = [i for i, ln in enumerate(lines) if re.match(r"^  - ", ln) and e["ho_rule_first"] in ln]
    assert hit, (
        f"첫 줄이 가로선인 호가 깊이 1 목록 줄(`  - …{e['ho_rule_first']}`)로 나오지 않음\n{t}"
    )
    assert not (set(hit) & _fence_line_set(t)), "항목 첫 줄이 코드 블록 안에 들어감"


# ── 5. 한 줄 가로선 → too_small 코드 블록 ─────────────────────────────────────────


def test_one_line_rule_is_too_small_block(synth_base, synth_expect):
    _ok(synth_base)
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["main"]]["text"]
    probs = []
    f = V.find_fence(t, [e["rule_line"]])
    if f is None or f[2] != 0:
        probs.append(f"한 줄 가로선이 0열 ```text 블록에 원문 그대로 있지 않음: {f}")
    mt = G.measures(G.one(G.find_artifacts(synth_base["out"]), "law-text"))
    fb = {k: v for k, v in (mt.get("ingest.render_table_fallback_by_reason") or {}).items() if v}
    if fb != e["fallback_by_reason"]:
        probs.append(
            f"render_table_fallback_by_reason {fb} ≠ {e['fallback_by_reason']}(별표·부칙·목 병합 3 + 한 줄 1)"
        )
    if mt.get("ingest.render_box_table_fallback") != sum(e["fallback_by_reason"].values()):
        probs.append(
            f"render_box_table_fallback {mt.get('ingest.render_box_table_fallback')!r} ≠ 사유 합"
        )
    assert not probs, "\n".join(probs)


# ── 6. 음성: 목록 안 울타리 접두를 깨뜨림 ─────────────────────────────────────────


def _mutate_mok_fence(text: str, e: dict, how: str) -> str:
    lines = text.split("\n")
    pre = 2 * e["mok_depth"] + 2
    f = V.find_fence(text, e["mok_fence_lines"])
    assert f is not None and f[2] == pre, f"(준비) 목 울타리 없음 — 양성 시험이 먼저 실패: {f}"
    a, b, _ = f
    if how == "한 칸 빼기":
        for i in range(a, b + 1):
            lines[i] = lines[i][1:]
    else:  # 닫는 울타리만 0열로
        lines[b] = lines[b].lstrip(" ")
    return "\n".join(lines)


def test_negative_list_fence_prefix(synth_base, synth_expect):
    """들여쓴 울타리 접두를 한 칸 빼면 공백 규칙(제품 checks + 독립 오라클)이 잡고, 닫는 울타리만 0열로 꺼내면 방언 (b)가 잡음."""
    _ok(synth_base)
    import importlib

    checks = importlib.import_module("pmodel_ingest.checks")
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["main"]]["text"]
    if not (hasattr(checks, "whitespace_problems") and hasattr(checks, "dialect_problems")):
        pytest.skip("제품 checks 에 whitespace_problems·dialect_problems 가 없음")
    assert not checks.whitespace_problems(t) and not checks.dialect_problems(t), (
        "(준비) 원래 text 를 제품 검사가 거부"
    )
    one = _mutate_mok_fence(t, e, "한 칸 빼기")
    close0 = _mutate_mok_fence(t, e, "닫는 울타리 0열")
    res = {
        "한 칸 빼기 / 제품 whitespace_rule": checks.whitespace_problems(one),
        "한 칸 빼기 / 오라클 공백 규칙": G.whitespace_problems(one),
        "한 칸 빼기 / 제품 dialect": checks.dialect_problems(one),
        "닫는 울타리 0열 / 제품 dialect": checks.dialect_problems(close0),
        "닫는 울타리 0열 / 제품 whitespace_rule": checks.whitespace_problems(close0),
    }
    cm = V.commonmark_blocks([one])
    if cm is not None:
        parents = [
            b["item"]
            for b in cm[0]
            if b["type"] == "fence" and "가상합계칸" in (b["content"] or "")
        ]
        res["한 칸 빼기 / CommonMark 부모"] = (
            [f"목 울타리의 부모가 {parents[0]!r} 로 바뀜"]
            if parents and parents[0] != "- " + e["mok_first"]
            else []
        )
    print(
        "음성 대조(목록 안 울타리 접두):", {k: [str(x)[:80] for x in v][:1] for k, v in res.items()}
    )
    must = [
        "한 칸 빼기 / 제품 whitespace_rule",
        "한 칸 빼기 / 오라클 공백 규칙",
        "닫는 울타리 0열 / 제품 dialect",
    ]
    if cm is not None:
        must.append("한 칸 빼기 / CommonMark 부모")
    missed = [k for k in must if not res[k]]
    assert not missed, f"못 잡음: {missed}"


# ── 7. 행정규칙 별표 fallback 첫 줄 앞 공백 ─────────────────────────────────────────


def test_admrul_annex_fence_keeps_first_line_spaces(synth_base, synth_expect):
    _ok(synth_base)
    a = synth_expect["admrul"]
    t = _docs(synth_base["out"], "admrul-text")[a["tags_annex"]]["text"]
    f = V.find_fence(t, a["annex_fence_lines"])
    assert f is not None and f[2] == 0, (
        f"행정규칙 별표 표가 원문 그대로(첫 줄 앞 공백 3칸 포함) ```text 블록에 없음\n{t}"
    )


# ── 9. register_only: superseded_version 없음, dup_group 은 낸 문서끼리 ─────────────────────


def dup_super_problems(out, a: dict, *, mode: str) -> list[str]:
    docs = _docs(out, "admrul-text")
    mt = G.measures(G.one(G.find_artifacts(out), "admrul-text"))
    probs = []

    def tri(d):
        return (d.get("metadata") or {}).get("triage") or {}

    sup = [d["id"] for d in docs.values() if "superseded_version" in (tri(d).get("flags") or [])]
    cnt = (mt.get("ingest.triage_flag_counts") or {}).get("superseded_version") or 0
    cur = docs.get(a["dup_cur_doc"])
    hist = docs.get(a["dup_hist_prefix"])
    if cur is None:
        return [f"현행 판 문서 {a['dup_cur_doc']} 없음"]
    if mode == "register_only":
        if sup or cnt:
            probs.append(
                f"register_only 인데 superseded_version: 문서 {sup}, triage_flag_counts {cnt}"
            )
        if tri(cur).get("dup_group") is not None:
            probs.append(
                f"{a['dup_cur_doc']}: 짝이 연혁 판뿐인데 dup_group {tri(cur).get('dup_group')!r}(낸 문서끼리만 묶음)"
            )
    else:
        if hist is None:
            return [f"include 인데 연혁 판 문서 {a['dup_hist_prefix']} 없음"]
        if not tri(cur).get("dup_group") or tri(cur).get("dup_group") != tri(hist).get("dup_group"):
            probs.append(
                f"include 인데 본문 같은 두 판의 dup_group 이 같지 않음: {tri(cur).get('dup_group')!r} / {tri(hist).get('dup_group')!r}"
            )
        if "superseded_version" not in (tri(hist).get("flags") or []):
            probs.append(f"include 인데 {a['dup_hist_prefix']} 에 superseded_version 없음")
    return probs


def test_register_only_no_superseded_and_dup_among_emitted(synth_base, synth_expect):
    _ok(synth_base)
    probs = dup_super_problems(synth_base["out"], synth_expect["admrul"], mode="register_only")
    assert not probs, "\n".join(probs)


@pytest.fixture(scope="module")
def include_out(tmp_path_factory, synth_corpus):
    base = tmp_path_factory.mktemp("include4")
    rec = V.copy_recipe(
        base / "recipe", config_local="sources:\n  use:\n    admrul_history_versions: include\n"
    )
    r = G.run_register(
        synth_corpus, base / "out", base / "work", recipe=rec, extra=("--source", "admrul")
    )
    _ok(r)
    return base / "out"


def test_include_dup_and_superseded(include_out, synth_expect):
    probs = dup_super_problems(include_out, synth_expect["admrul"], mode="include")
    assert not probs, "\n".join(probs)


def test_negative_dup_super_checker(include_out, synth_base, synth_expect):
    _ok(synth_base)
    a = dup_super_problems(include_out, synth_expect["admrul"], mode="register_only")
    b = dup_super_problems(synth_base["out"], synth_expect["admrul"], mode="include")
    print("음성 대조(dup·superseded 검사기):", a[:2], b[:2])
    assert a and b


# ── 10. --params 맨 params 거부 · 꾸러미 통과 ─────────────────────────────────────


def test_params_bare_rejected_bundle_accepted(tmp_path, synth_base, synth_corpus):
    _ok(synth_base)
    art = G.one(G.find_artifacts(synth_base["out"]), "law-text")
    _, body = V.read_resolved(art)
    bare = tmp_path / "bare.json"
    bare.write_text(json.dumps(body["params"], ensure_ascii=False), encoding="utf-8")
    bundle = tmp_path / "bundle.json"
    bundle.write_text(
        json.dumps(
            {"params": body["params"], "source_review": body["source_review"]}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    r1 = G.run_register(
        synth_corpus,
        tmp_path / "o1",
        tmp_path / "w1",
        args=["--params", str(bare), "--out", str(tmp_path / "o1")],
    )
    msg = r1.stdout + r1.stderr
    probs = []
    if r1.returncode != 2 or "param_invalid" not in msg + json.dumps(
        G.status_json(tmp_path / "o1", "law") or {}
    ):
        probs.append(
            f"맨 params 가 param_invalid(종료 2)로 거부되지 않음: 종료 {r1.returncode}\n{msg[-800:]}"
        )
    if "Traceback" in msg:
        probs.append("맨 params 에 traceback")
    if G.find_artifacts(tmp_path / "o1"):
        probs.append("맨 params 로 산출물이 생김")
    r2 = G.run_register(
        synth_corpus,
        tmp_path / "o2",
        tmp_path / "w2",
        args=["--params", str(bundle), "--out", str(tmp_path / "o2")],
    )
    if r2.returncode != 0:
        probs.append(
            f"꾸러미 {{params, source_review}} 가 거부됨: {r2.returncode}\n{(r2.stdout + r2.stderr)[-800:]}"
        )
    else:
        probs += V.compare_idents(
            V.idents(synth_base["out"], ["law-raw", "law-text"]),
            V.idents(tmp_path / "o2", ["law-raw", "law-text"]),
        )
    assert not probs, "\n".join(probs)


# ── tool-builder 요청: 사용자 점검 N4·N5·N8, toolspec 사본 대조 ───────────────────────────


def _no_tb(r):
    msg = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in msg, (
        f"traceback 이 사용자에게 나감:\n{msg[-1500:]}"
    )
    return msg


@pytest.mark.parametrize("case", ["text 산출을 --raw 로", "다른 원천의 raw"])
def test_n4_postcheck_raw_mismatch(tmp_path, synth_base, case):
    _ok(synth_base)
    arts = G.find_artifacts(synth_base["out"])
    raw = (
        G.one(arts, "precedent-text")
        if case == "text 산출을 --raw 로"
        else G.one(arts, "precedent-raw")
    )
    r = G.run_cli(
        [
            "postcheck",
            "--artifact",
            str(G.one(arts, "law-text")),
            "--raw",
            str(raw),
            "--corpus-dir",
            str(synth_base["corpus"]),
        ],
        cwd=tmp_path,
    )
    msg = _no_tb(r)
    assert r.returncode == 2, f"{case}: 종료코드 {r.returncode}(2 여야 함)\n{msg[-1200:]}"
    assert "--raw" in msg, f"{case}: 다음 행동 안내(--raw 를 어떻게 줄지)가 없음\n{msg[-1200:]}"


def test_n5_unknown_source_lists_keys(tmp_path, synth_corpus):
    r = G.run_cli(
        [
            "register",
            "--recipe",
            str(G.ROOT / "recipes/police"),
            "--corpus-dir",
            str(synth_corpus),
            "--out",
            str(tmp_path / "out"),
            "--source",
            "lwa",
        ],
        cwd=tmp_path,
    )
    msg = _no_tb(r)
    probs = []
    if r.returncode != 2:
        probs.append(f"종료코드 {r.returncode}(2 여야 함)")
    missing = [k for k in ("law", "precedent", "admrul") if k not in msg]
    if missing:
        probs.append(f"sources.toml 원천 키 목록이 안내에 없음: {missing}")
    if "돌린다" in msg:
        probs.append("모르는 원천인데 「돌린다」 문구가 섞임")
    if G.find_artifacts(tmp_path / "out"):
        probs.append("산출물이 생김")
    assert not probs, "\n".join(probs) + f"\n{msg[-1200:]}"


def test_n8_negative_workers_rejected(tmp_path, synth_corpus):
    r = G.run_cli(
        [
            "register",
            "--recipe",
            str(G.ROOT / "recipes/police"),
            "--corpus-dir",
            str(synth_corpus),
            "--out",
            str(tmp_path / "out"),
            "--source",
            "law",
            "--workers",
            "-3",
        ],
        cwd=tmp_path,
    )
    msg = _no_tb(r)
    assert r.returncode == 2 and not G.find_artifacts(tmp_path / "out"), (
        f"--workers -3: 종료 {r.returncode}\n{msg[-1000:]}"
    )


def test_toolspec_check_passes_and_catches_copy_drift(tmp_path):
    """toolspec --check: 지금 소스는 통과, errors.py 사본을 깨뜨린 소스 사본은 불일치로 실패(소스 트리는 건드리지 않음)."""
    ok = G.run_cli(["toolspec", "--check", "--tool-toml", str(G.TOOL / "tool.toml")], cwd=tmp_path)
    assert ok.returncode == 0, (
        f"지금 소스의 toolspec --check 실패\n{(ok.stdout + ok.stderr)[-1200:]}"
    )
    src = V.mutated_src(
        tmp_path / "mut",
        "pmodel_ingest/errors.py",
        '"disk_full": {"class": "resource"',
        '"disk_full": {"class": "resourcex"',
    )
    if src is None:
        pytest.skip("errors.py 사본에서 깨뜨릴 자리를 못 찾음")
    import os
    import subprocess
    import sys

    env = {**os.environ, "PYTHONPATH": str(src)}
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_ingest",
            "toolspec",
            "--check",
            "--tool-toml",
            str(G.TOOL / "tool.toml"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    msg = r.stdout + r.stderr
    print("음성 대조(toolspec 사본):", r.returncode, msg.strip()[-200:])
    assert r.returncode != 0 and "errors" in msg, (
        f"errors.py 사본을 깨뜨렸는데 toolspec --check 가 통과\n{msg[-800:]}"
    )


# ── 되돌림 2(tool-builder 제안, ingest.md §11.3): 머리와 같은 줄 · 머리 없는 연속 원소 · 옛 BOX 밖 박스문자 ─────────────


def test_head_same_line_box_is_not_candidate(synth_base, synth_expect):
    """조 머리·부칙 머리 뒤에 같은 원천 줄로 이어 오는 괘선 글자는 표 후보 아님 → 코드 블록 밖."""
    _ok(synth_base)
    e = synth_expect["law"]
    docs = _docs(synth_base["out"], "law-text")
    probs = _prose_problems(docs[e["main"]]["text"], e["head_same_line"])
    probs += _prose_problems(docs[e["addenda"]]["text"], e["addenda_head_same_line"])
    assert not probs, "\n".join(probs)


def test_admrul_headless_elements_form_one_table(synth_base, synth_expect):
    """행정규칙 조문내용의 머리 없는 연속 원소(원소 하나 = 한 줄)가 한 표 구간 → 원문 그대로 든 코드 블록 하나."""
    _ok(synth_base)
    a = synth_expect["admrul"]
    t = _docs(synth_base["out"], "admrul-text")[a["tags_doc"]]["text"]
    f = V.find_fence(t, a["headless_fence_lines"])
    assert f is not None and f[2] == 0, (
        f"머리 없는 연속 원소 다섯 줄이 한 ```text 블록(0열)에 원문 그대로 있지 않음\n{t}"
    )


def test_annex_odd_box_chars_are_candidates(synth_base, synth_expect):
    """별표 줄에 옛 BOX 집합 밖 박스문자(┍┑┕┙ — U+2500–257F 안)만 있어도 괘선 줄 → 표 후보 → 코드 블록, 앞뒤 문장은 산문."""
    _ok(synth_base)
    e = synth_expect["law"]
    t = _docs(synth_base["out"], "law-text")[e["odd_annex"]]["text"]
    probs = []
    if V.find_fence(t, e["odd_fence_lines"]) is None:
        probs.append("특수 모서리 표 세 줄이 원문 그대로 든 ```text 블록이 없음")
    probs += _prose_problems(t, e["odd_prose"])
    assert not probs, "\n".join(probs) + "\n--- text ---\n" + t


def test_negative_prose_and_fence_checkers():
    """검사기 음성 대조: 산문이어야 할 줄이 울타리 안이면 잡고, 울타리 내용이 한 줄이라도 다르면 find_fence 가 못 찾음."""
    t = "# t\n\n```text\n┌──┐ 가상 머리 줄 뒤 괘선 글자\n```"
    assert _prose_problems(t, ["┌──┐ 가상 머리 줄 뒤 괘선 글자"])
    good = "# t\n\n```text\n┍┑\n│가상특수칸│\n┕┙\n```"
    assert V.find_fence(good, ["┍┑", "│가상특수칸│", "┕┙"]) is not None
    assert V.find_fence(good.replace("┕┙", " ┕┙"), ["┍┑", "│가상특수칸│", "┕┙"]) is None
