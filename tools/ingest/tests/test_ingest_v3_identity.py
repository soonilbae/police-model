# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001
"""정체성(content_id)과 실행 문맥의 분리 — 계약 판 3, D2-0059 ①, 설계 §6.3 「정체성 입력 ⊆ 캐시 키 입력」·§6.6.

양성(같아야 함):
  (a) 같은 입력을 **재실행 경로**로 다시 돌림 — 산출물 logs/run_context.json 의 `re_run` 명령, 그리고 resolved_config.yaml 을
      --params 로 되먹임(머리 re-run 줄의 도구 단독 대응) — 다른 출력 루트에서 content_id·derivation_key 동일
  (b) sources.toml 에서 **그 원천과 무관한 항목**(다른 원천 항목의 설명 필드·주석)을 고침 → 그 원천의 content_id 동일
  (c) 두 출력 루트 → 같은 content_id(합성 corpus)
음성(달라야 함 — 해석된 본문 값은 정체성):
  파라미터 값(amend_tags) · 권리 값(distribute) · 권리 확정 여부(pending_human_decision) → content_id·derivation_key 가 바뀌고
  같은 루트에서 옛 산출물을 재사용하지 않음(「미결」 표시 재생성, 감사 N2).
제품 음성 대조: 사본 소스에서 resolved_config 머리에 argv 를 넣거나 derivation_key 에서 resolved_config_sha256 을 빼면 잡힘.
"""

from __future__ import annotations

from pathlib import Path

import ingest_golden_lib as G
import ingest_v3_lib as V
import pytest

SOURCES = G.SOURCES


def _ok(run):
    r = run["proc"] if isinstance(run, dict) else run
    assert r.returncode == 0, (
        f"register 종료코드 {r.returncode}\n--- stdout ---\n{r.stdout[-2500:]}\n--- stderr ---\n{r.stderr[-2500:]}"
    )


def _base(synth_base):
    _ok(synth_base)
    return V.idents(synth_base["out"])


# ── (c) 두 출력 루트 ──────────────────────────────────────────────────────────


def test_two_roots_same_identity(tmp_path, synth_base, synth_corpus):
    base = _base(synth_base)
    assert sorted(base) == sorted(f"{s}-{k}" for s in SOURCES for k in ("raw", "text")), sorted(
        base
    )
    r = G.run_register(synth_corpus, tmp_path / "out2", tmp_path / "work2")
    _ok(r)
    probs = V.compare_idents(base, V.idents(tmp_path / "out2"))
    assert not probs, "\n".join(probs)


# ── (a) 재실행 경로 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("source", SOURCES)
def test_rerun_via_run_context_re_run(tmp_path, synth_base, synth_corpus, source):
    """run_context.json 의 re_run 명령을 (--out 만 새 루트로 바꿔) 그대로 돌리면 그 원천의 두 산출물 content_id·derivation_key 동일."""
    base = _base(synth_base)
    art = G.one(G.find_artifacts(synth_base["out"]), f"{source}-text")
    rc = V.read_run_context(art)
    assert rc is not None and isinstance(rc.get("re_run"), str) and rc["re_run"], (
        f"run_context.re_run 없음: {rc!r}"
    )
    args = V.rerun_args(
        rc["re_run"], new_out=tmp_path / "out", base_dirs=[G.ROOT, art, synth_base["work"] / "_run"]
    )
    r = G.run_register(synth_corpus, tmp_path / "out", tmp_path / "work", args=args)
    _ok(r)
    names = [f"{source}-raw", f"{source}-text"]
    got = V.idents(tmp_path / "out", names)
    probs = V.compare_idents({n: base[n] for n in names}, got)
    assert not probs, f"re_run = {rc['re_run']!r}\n" + "\n".join(probs)


@pytest.mark.parametrize("source", SOURCES)
def test_rerun_via_resolved_config_as_params(tmp_path, synth_base, synth_corpus, source):
    """resolved_config.yaml 을 --params 로 되먹여 다른 루트에 → content_id·derivation_key 동일, run_context 는 params_file·recipe null."""
    base = _base(synth_base)
    art = G.one(G.find_artifacts(synth_base["out"]), f"{source}-text")
    out = tmp_path / "out"
    r = G.run_register(
        synth_corpus,
        out,
        tmp_path / "work",
        args=["--params", str(art / V.RESOLVED), "--out", str(out)],
    )
    _ok(r)
    names = [f"{source}-raw", f"{source}-text"]
    probs = V.compare_idents({n: base[n] for n in names}, V.idents(out, names))
    arts = G.find_artifacts(out)
    for n in names:
        probs += V.run_context_problems(G.one(arts, n), out_root=out, via="params")
    assert not probs, "\n".join(probs)


# ── (b) 무관한 sources.toml 고침 ──────────────────────────────────────────────


def _unrelated_edit(text: str) -> str:
    t = "# 시험이 덧붙인 주석 — content_id 와 무관해야 함\n" + text + "\n# 끝 주석도 무관\n"
    t = V.set_in_section(
        t,
        "precedent",
        "terms_sha256",
        '"0000000000000000000000000000000000000000000000000000000000000000"',
    )
    t = V.set_in_section(
        t, "precedent", "basis_note", '"시험이 고친 판례 설명 — 법령·행정규칙 산출물과 무관"'
    )
    return t


def test_unrelated_sources_edit_keeps_identity(tmp_path, synth_base, synth_corpus):
    base = _base(synth_base)
    rec = V.copy_recipe(tmp_path / "recipe", sources_edit=_unrelated_edit)
    r = G.run_register(
        synth_corpus,
        tmp_path / "out",
        tmp_path / "work",
        recipe=rec,
        extra=("--source", "law", "--source", "admrul"),
    )
    _ok(r)
    names = ["law-raw", "law-text", "admrul-raw", "admrul-text"]
    probs = V.compare_idents({n: base[n] for n in names}, V.idents(tmp_path / "out", names))
    assert not probs, "\n".join(probs)


# ── 음성: 해석된 본문 값이 바뀌면 정체성도 바뀜 ──────────────────────────────────────────


def _differs(base: dict, got: dict, names: list[str]) -> list[str]:
    """names 마다 content_id 와 derivation_key 가 **둘 다 달라야** 한다 — 같으면 그 이름을 문제로."""
    return [
        f"{n}.{k} 가 같음(본문 값이 바뀌었는데 정체성/캐시 키가 그대로)"
        for n in names
        for k in ("content_id", "derivation_key")
        if base[n][k] == got[n][k]
    ]


def test_param_value_changes_identity(tmp_path, synth_base, synth_corpus):
    """config.local.yaml 로 convert.amend_tags = inline → law 두 산출물의 content_id·derivation_key 가 바뀜(해석된 값은 정체성)."""
    base = _base(synth_base)
    rec = V.copy_recipe(tmp_path / "recipe", config_local="convert:\n  amend_tags: inline\n")
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "law")
    )
    _ok(r)
    got = V.idents(tmp_path / "out", ["law-raw", "law-text"])
    probs = _differs(base, got, ["law-raw", "law-text"])
    _, body = V.read_resolved(G.one(G.find_artifacts(tmp_path / "out"), "law-raw"))
    if body.get("params", {}).get("amend_tags") != "inline":
        probs.append(
            f"resolved_config params.amend_tags = {body.get('params', {}).get('amend_tags')!r}(inline 이어야 함)"
        )
    assert not probs, "\n".join(probs)


def test_rights_value_changes_identity(tmp_path, synth_base, synth_corpus):
    base = _base(synth_base)
    rec = V.copy_recipe(
        tmp_path / "recipe",
        sources_edit=lambda t: V.set_in_section(t, "law", "distribute", '"poc_only"'),
    )
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "law")
    )
    _ok(r)
    got = V.idents(tmp_path / "out", ["law-raw", "law-text"])
    probs = _differs(base, got, ["law-raw", "law-text"])
    m = G.manifest(G.one(G.find_artifacts(tmp_path / "out"), "law-raw"))
    if m.get("rights", {}).get("distribute") != "poc_only":
        probs.append(f"manifest rights.distribute = {m.get('rights', {}).get('distribute')!r}")
    assert not probs, "\n".join(probs)


def pending_flip_problems(out: Path, synth_corpus, tmp_path, *, src=None) -> list[str]:
    """같은 출력 루트에서: 확정(false)으로 한 번 → 미결(true)로 바꿔 다시 → 새 산출물이 생기고(옛것 재사용 아님) 그 source_review 가 true,
    옛 산출물은 그대로(불변). 다시 false 로 돌리면 처음 것을 재사용(같은 키)."""
    probs = []
    r0 = G.run_register(synth_corpus, out, tmp_path / "work0", extra=("--source", "law"), src=src)
    if r0.returncode != 0:
        return [f"기준 실행 실패 {r0.returncode}: {r0.stderr[-800:]}"]
    first = {n: G.one(G.find_artifacts(out), n) for n in ("law-raw", "law-text")}
    first_id = {n: V.ident(a) for n, a in first.items()}
    _, b0 = V.read_resolved(first["law-raw"])
    if (b0.get("source_review") or {}).get("pending_human_decision") is not False:
        probs.append(
            f"sources.toml false 인데 source_review.pending_human_decision = {(b0.get('source_review') or {}).get('pending_human_decision')!r}"
        )
    rec = V.copy_recipe(
        tmp_path / "recipe_pending",
        sources_edit=lambda t: V.set_in_section(t, "law", "pending_human_decision", "true"),
    )
    r1 = G.run_register(
        synth_corpus, out, tmp_path / "work1", recipe=rec, extra=("--source", "law"), src=src
    )
    if r1.returncode != 0:
        return probs + [f"미결 실행 실패 {r1.returncode}: {r1.stderr[-800:]}"]
    arts = G.find_artifacts(out)
    for n in ("law-raw", "law-text"):
        lst = arts.get(n, [])
        new = [a for a in lst if a != first[n]]
        if len(lst) != 2 or len(new) != 1:
            probs.append(
                f"{n}: 미결로 바꿔 다시 돌렸는데 완성본 {len(lst)}개(새 산출물 1개가 더 있어야 함 — 옛 산출물을 캐시로 재사용)"
            )
            continue
        _, b1 = V.read_resolved(new[0])
        if (b1.get("source_review") or {}).get("pending_human_decision") is not True:
            probs.append(
                f"{n}: 새 산출물 source_review.pending_human_decision = "
                f"{(b1.get('source_review') or {}).get('pending_human_decision')!r}(true 여야 함)"
            )
        if V.ident(first[n]) != first_id[n]:
            probs.append(f"{n}: 옛 산출물 manifest 가 바뀜(불변이어야 함)")
    return probs


def test_pending_flag_regenerates_artifact(tmp_path, synth_base, synth_corpus):
    """N2: 권리 「미결」 표시는 resolved_config 본문 → content_id·derivation_key 에 들어가므로, 값을 바꿔 다시 돌리면 새 산출물."""
    _ok(synth_base)
    probs = pending_flip_problems(tmp_path / "out", synth_corpus, tmp_path)
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", SOURCES)
def test_source_review_mirrors_sources_toml(synth_base, source):
    """sources.toml 의 그 원천 항목 값 그대로(지금 셋 다 pending_human_decision = false, D2-0058 ②)."""
    _ok(synth_base)
    st = G.sources_toml()[source]
    want = {
        "source": source,
        "pending_human_decision": st["pending_human_decision"],
        "basis": st.get("basis"),
    }
    probs = []
    for kind in ("raw", "text"):
        _, body = V.read_resolved(G.one(G.find_artifacts(synth_base["out"]), f"{source}-{kind}"))
        if body.get("source_review") != want:
            probs.append(f"{source}-{kind}: source_review {body.get('source_review')!r} ≠ {want}")
    assert not probs, "\n".join(probs)


# ── 제품 음성 대조(소스 사본을 일부러 깨뜨림 — 소스 트리는 건드리지 않음) ─────────────────────────────

_VENDOR = "pmodel_ingest/_vendor/manifest.py"
# 규칙 판과 무관하게: vendored render_resolved_config 를 감싸 머리 첫 줄에 실제 argv 를 붙임(모듈 끝에서 전역 이름을 덮음)
_ARGV_WRAP = """
_te_orig_render = render_resolved_config
def render_resolved_config(*a, **k):   # 규칙 판 4(stage, body)·5(body) 어느 서명이든
    _t = _te_orig_render(*a, **k)
    _a, _b = _t.split(chr(10), 1)
    return _a + " " + " ".join(__import__("sys").argv[1:]) + chr(10) + _b
"""


def test_negative_argv_in_header_is_caught(tmp_path, synth_base, synth_corpus):
    """음성 대조: resolved_config 머리에 실제 argv 를 섞은 제품 사본 → 두 출력 루트의 content_id 가 갈라져야(또는 제품 postcheck 가 거부)."""
    _ok(synth_base)
    src = V.mutated_src_append(tmp_path / "mut", _VENDOR, _ARGV_WRAP)
    r1 = G.run_register(
        synth_corpus, tmp_path / "o1", tmp_path / "w1", extra=("--source", "law"), src=src
    )
    r2 = G.run_register(
        synth_corpus, tmp_path / "o2", tmp_path / "w2", extra=("--source", "law"), src=src
    )
    if r1.returncode != 0 or r2.returncode != 0:
        msg = r1.stdout + r1.stderr + r2.stdout + r2.stderr
        print("음성 대조: 제품 postcheck 가 거부 —", msg[-600:])
        assert "resolved_config" in msg, f"깨뜨린 제품이 다른 이유로 실패: {msg[-1500:]}"
        return
    probs = V.compare_idents(
        V.idents(tmp_path / "o1", ["law-raw"]),
        V.idents(tmp_path / "o2", ["law-raw"]),
        keys=("content_id",),
    )
    print("음성 대조(argv 머리) 잡힘:", probs)
    assert probs, (
        "argv 를 머리에 넣었는데 두 루트의 content_id 가 같음 — 시험이 실행 문맥 누수를 못 잡음"
    )


def test_negative_key_without_resolved_config_is_caught(tmp_path, synth_corpus):
    """음성 대조: derivation_key 에서 resolved_config_sha256 을 뺀 제품 사본 → 「미결」로 바꿔도 옛 산출물 재사용 → 검사가 잡아야."""
    src = V.mutated_src(
        tmp_path / "mut",
        _VENDOR,
        '"resolved_config_sha256": resolved_config_sha256,',
        '"resolved_config_sha256": None,',
    )
    if src is None:
        pytest.skip("음성 대조 대상(vendored derivation_key payload)이 없음 — vendor 재복사 전")
    probs = pending_flip_problems(tmp_path / "out", synth_corpus, tmp_path, src=src)
    print("음성 대조(키에서 resolved_config 뺌) 잡힘:", probs)
    assert probs, (
        "derivation_key 에서 resolved_config_sha256 을 뺐는데 「미결」 재생성 검사가 통과 — 시험이 못 잡음"
    )


# ── 2. resolved_config 닫힌 키 · run_context 필수 키 ─────────────────────────────────────


@pytest.mark.parametrize("source", SOURCES)
def test_resolved_config_closed_keys(synth_base, source):
    _ok(synth_base)
    arts = G.find_artifacts(synth_base["out"])
    probs = []
    for kind in ("raw", "text"):
        art = G.one(arts, f"{source}-{kind}")
        probs += V.resolved_config_problems(art)
        _, body = V.read_resolved(art)
        for k in ("re_run_tool", "origin", "argv", "recipe"):
            if k in body:
                probs.append(f"{source}-{kind}: 본문에 {k}(실행 문맥은 run_context)")
    assert not probs, "\n".join(probs)


@pytest.mark.parametrize("source", SOURCES)
def test_resolved_config_rerun_line_rules_v5(synth_base, source):
    """규칙 판 5(설계 §6.6, spine.md): 머리 둘째 줄 = `# re-run: pmodel tool <tool> <command> -c resolved_config.yaml`(본문 값).
    규칙 판 5 구현 전에는 구현 대기로 실패한다."""
    _ok(synth_base)
    probs = []
    for kind in ("raw", "text"):
        head, body = V.read_resolved(G.one(G.find_artifacts(synth_base["out"]), f"{source}-{kind}"))
        want = V.RERUN_V5.format(tool=body.get("tool"), command=body.get("command"))
        if len(head) < 2 or head[1] != want:
            probs.append(
                f"{source}-{kind}: re-run 줄 {head[1] if len(head) > 1 else None!r} ≠ {want!r}"
            )
    assert not probs, "\n".join(probs)


def test_negative_rerun_line_checker(tmp_path, synth_base):
    """검사기 음성 대조: 옛 꼴(pmodel run … --recipe)·command 가 본문과 다른 줄을 잡음."""
    import json
    import shutil

    _ok(synth_base)
    src = G.one(G.find_artifacts(synth_base["out"]), "law-raw")
    _, body = V.read_resolved(src)
    for bad in (
        "# re-run: pmodel run register --recipe resolved_config.yaml",
        V.RERUN_V5.format(tool=body["tool"], command="postcheck"),
    ):
        assert bad != V.RERUN_V5.format(tool=body["tool"], command=body["command"])
    art = tmp_path / src.name
    shutil.copytree(src, art)
    head, b = V.read_resolved(art)
    head[1] = "# re-run: pmodel run register --recipe resolved_config.yaml"
    (art / V.RESOLVED).write_text(
        "\n".join(head) + "\n" + json.dumps(b, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    h2, b2 = V.read_resolved(art)
    assert h2[1] != V.RERUN_V5.format(tool=b2["tool"], command=b2["command"])


@pytest.mark.parametrize("source", SOURCES)
def test_run_context_required_keys(synth_base, source):
    _ok(synth_base)
    arts = G.find_artifacts(synth_base["out"])
    probs = []
    for kind in ("raw", "text"):
        probs += V.run_context_problems(
            G.one(arts, f"{source}-{kind}"), out_root=synth_base["out"], via="recipe"
        )
    if source == "admrul":
        rc = V.read_run_context(G.one(arts, "admrul-raw")) or {}
        if V.origin_of(rc, "history_versions") != "config":
            probs.append(
                f"admrul origin.history_versions = {V.origin_of(rc, 'history_versions')!r}(config.yaml 에서 왔으므로 config)"
            )
    assert not probs, "\n".join(probs)


def test_origin_config_local_when_overridden(tmp_path, synth_corpus):
    """config.local.yaml 로 바꾼 값은 origin = config_local(설계 §6.6 ⑧) — 그런데 같은 값이면 content_id 는 같음."""
    rec = V.copy_recipe(
        tmp_path / "recipe",
        config_local="sources:\n  use:\n    admrul_history_versions: register_only\n",
    )
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "work", recipe=rec, extra=("--source", "admrul")
    )
    _ok(r)
    r0 = G.run_register(
        synth_corpus, tmp_path / "out0", tmp_path / "work0", extra=("--source", "admrul")
    )
    _ok(r0)
    art = G.one(G.find_artifacts(tmp_path / "out"), "admrul-raw")
    probs = []
    rc = V.read_run_context(art) or {}
    if V.origin_of(rc, "history_versions") != "config_local":
        probs.append(
            f"origin.history_versions = {V.origin_of(rc, 'history_versions')!r}(config_local 이어야 함)"
        )
    probs += V.compare_idents(
        V.idents(tmp_path / "out0", ["admrul-raw", "admrul-text"]),
        V.idents(tmp_path / "out", ["admrul-raw", "admrul-text"]),
    )
    assert not probs, "\n".join(probs)


def test_negative_resolved_config_checker(tmp_path, synth_base):
    """검사기 음성 대조: 산출물 사본의 resolved_config 에 re_run_tool·origin·argv 머리·log_level 을 넣으면 각각 잡힘."""
    import json
    import shutil

    _ok(synth_base)
    src = G.one(G.find_artifacts(synth_base["out"]), "law-raw")
    caught = {}
    for label, fn in {
        "본문 re_run_tool": lambda h, b: (h, {**b, "re_run_tool": "x"}),
        "본문 origin": lambda h, b: (h, {**b, "origin": {"amend_tags": "config"}}),
        "머리 argv 줄": lambda h, b: ([*h, "# argv: python -m pmodel_ingest register --out /x"], b),
        "params.log_level": lambda h, b: (h, {**b, "params": {**b["params"], "log_level": "INFO"}}),
        "source_review 없음": lambda h, b: (
            h,
            {k: v for k, v in b.items() if k != "source_review"},
        ),
    }.items():
        art = tmp_path / label.replace(" ", "_") / src.name
        shutil.copytree(src, art)
        head, body = V.read_resolved(art)
        h2, b2 = fn(head, body)
        (art / V.RESOLVED).write_text(
            "\n".join(h2)
            + "\n"
            + json.dumps(b2, ensure_ascii=False, indent=2, sort_keys=True)
            + "\n",
            encoding="utf-8",
        )
        caught[label] = V.resolved_config_problems(art)
    print("검사기 음성 대조:", {k: v[:1] for k, v in caught.items()})
    missed = [k for k, v in caught.items() if not v]
    assert not missed, f"검사기가 못 잡음: {missed}"
