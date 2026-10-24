# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001
"""ux-manager 재검(ingest 회차 2) 구현 결함의 시험 — **구현보다 먼저, 계약에서**(test-engineer, ux 회차 1).

근거: 설계 §6.6(config.local.yaml — 없는 키·오타는 거부, 값이 없으면 추천값), §2.4(precheck ⑧ by-key 적중 = 완성본 + 키 일치,
§6.3 manifest 없는 디렉터리는 없는 것·files[] 로 부분 검증), recipes/police/sources.toml 머리(pending_human_decision 은 모든 원천
항목에 필수 true|false), ingest.md §2.5(오류 규약·종료코드, traceback 금지), 기록 work/ux/progress.md.
정확한 메시지 꼴은 정하지 않고 「무엇이 / 어디서」가 보이는지만 본다. 합성 fixture·임시 디렉터리만 쓴다.
"""

from __future__ import annotations

import json
import re
import shutil

import ingest_golden_lib as G
import ingest_v3_lib as V
import pytest


def _no_tb(r) -> str:
    msg = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in msg, (
        f"traceback 이 사용자에게 나감:\n{msg[-1500:]}"
    )
    return msg


def _shim(rec, corpus, out, *extra, source="law"):
    return [
        "register",
        "--recipe",
        str(rec),
        "--corpus-dir",
        str(corpus),
        "--out",
        str(out),
        "--source",
        source,
        *extra,
    ]


# ── [1] config.local.yaml 의 없는 키(오타) → 실행 전 거부 ────────────────────────────


def test_config_local_unknown_key_rejected(tmp_path, synth_corpus):
    rec = V.copy_recipe(
        tmp_path / "recipe", config_local="sources:\n  use:\n    admrul_history_version: include\n"
    )
    r = G.run_cli(_shim(rec, synth_corpus, tmp_path / "out", source="admrul"), cwd=tmp_path)
    msg = _no_tb(r)
    probs = []
    if r.returncode != 2:
        probs.append(f"종료코드 {r.returncode}(실행 전 거부 = 2)")
    if "admrul_history_version" not in msg:
        probs.append("틀린 키 이름(admrul_history_version)이 메시지에 없음")
    if "admrul_history_versions" not in msg:
        probs.append("비슷한 키 이름(admrul_history_versions) 안내가 없음")
    if G.find_artifacts(tmp_path / "out"):
        probs.append("거부해야 할 설정으로 산출물이 생김(오타 키를 무시하고 추천값으로 돎)")
    assert not probs, "\n".join(probs) + f"\n--- 출력 ---\n{msg[-1200:]}"


# ── [9] config.local.yaml 값 오타 → 운영자가 쓴 키·층이 메시지에 ─────────────────────────


def test_config_local_bad_value_names_key_and_layer(tmp_path, synth_corpus):
    rec = V.copy_recipe(
        tmp_path / "recipe", config_local="sources:\n  use:\n    admrul_history_versions: includ\n"
    )
    r = G.run_cli(_shim(rec, synth_corpus, tmp_path / "out", source="admrul"), cwd=tmp_path)
    msg = _no_tb(r)
    probs = []
    if r.returncode != 2:
        probs.append(f"종료코드 {r.returncode}(2)")
    if "sources.use.admrul_history_versions" not in msg:
        probs.append(
            "운영자가 쓴 키 sources.use.admrul_history_versions 가 메시지에 없음(파라미터 이름만으로는 고칠 곳을 모름)"
        )
    if "config.local.yaml" not in msg:
        probs.append("값이 온 층 config.local.yaml 이 메시지에 없음")
    if G.find_artifacts(tmp_path / "out"):
        probs.append("산출물이 생김")
    assert not probs, "\n".join(probs) + f"\n--- 출력 ---\n{msg[-1200:]}"


# ── [10] sources.toml 원천 항목에 pending_human_decision 없음 → 거부 ─────────────────────


def _drop_pending(text: str, section: str) -> str:
    out, cur, dropped = [], None, False
    for ln in text.splitlines(keepends=True):
        s = ln.strip()
        if s.startswith("[") and s.endswith("]") and not s.startswith("[["):
            cur = s[1:-1].strip()
        if cur == section and re.match(r"^pending_human_decision\s*=", s):
            dropped = True
            continue
        out.append(ln)
    assert dropped
    return "".join(out)


def test_sources_missing_pending_flag_rejected(tmp_path, synth_corpus):
    rec = V.copy_recipe(tmp_path / "recipe", sources_edit=lambda t: _drop_pending(t, "law"))
    r = G.run_cli(_shim(rec, synth_corpus, tmp_path / "out"), cwd=tmp_path)
    msg = _no_tb(r)
    probs = []
    if r.returncode != 2:
        probs.append(f"종료코드 {r.returncode}(2)")
    if "pending_human_decision" not in msg:
        probs.append("빠진 필드 이름 pending_human_decision 이 메시지에 없음")
    if G.find_artifacts(tmp_path / "out"):
        probs.append(
            "권리 확정 여부가 없는 원천으로 산출물이 생김(source_review 가 null·기본값으로 기록됨)"
        )
    assert not probs, "\n".join(probs) + f"\n--- 출력 ---\n{msg[-1200:]}"


# ── [3] 변조된 완성본을 같은 루트 재실행이 조용히 재사용하지 않음 ──────────────────────────


def _shard(art):
    sh = sorted((art / "documents").glob("shard_*.jsonl.zst")) or sorted(
        (art / "index").glob("shard_*.jsonl.zst")
    )
    assert sh, f"샤드 없음: {art}"
    return sh[0]


def _corrupt(p, how: str) -> None:
    b = bytearray(p.read_bytes())
    if how == "같은 크기 바이트 바꿈":
        i = len(b) // 2
        b[i] ^= 0xFF
    else:  # 잘림
        b = b[: len(b) // 2]
    p.write_bytes(bytes(b))


@pytest.mark.parametrize("kind", ["text", "raw"])
@pytest.mark.parametrize("how", ["같은 크기 바이트 바꿈", "잘림"])
def test_tampered_artifact_not_silently_reused(tmp_path, synth_corpus, kind, how):
    from pmodel_core import manifest as CM

    out = tmp_path / "out"
    r0 = G.run_register(synth_corpus, out, tmp_path / "w0", extra=("--source", "law"))
    assert r0.returncode == 0, r0.stderr[-1500:]
    art = G.one(G.find_artifacts(out), f"law-{kind}")
    _corrupt(_shard(art), how)
    assert CM.verify_dir(art), "(준비) 변조가 verify_dir 로 보이지 않음"
    r = G.run_register(synth_corpus, out, tmp_path / "w1", extra=("--source", "law"))
    msg = _no_tb(r)
    if r.returncode != 0:
        print(
            f"변조 감지({kind}, {how}): 종료 {r.returncode} — {msg.strip().splitlines()[-1][:200]}"
        )
        return
    bad = {
        str(a): CM.verify_dir(a)
        for n, lst in G.find_artifacts(out).items()
        if n.startswith("law-")
        for a in lst
    }
    bad = {k: v for k, v in bad.items() if v}
    assert not bad, (
        f"변조된 law-{kind} 완성본을 재사용하고 종료 0 — by-key 적중 전에 files[] 크기·해시를 대조해야 함\n"
        f"{json.dumps({k: [str(x) for x in v][:2] for k, v in bad.items()}, ensure_ascii=False)[:800]}\n{msg[-800:]}"
    )


# ── [4]·[5]·사소: 손상 shard 단독 postcheck ─────────────────────────────────────


@pytest.fixture()
def corrupted(tmp_path, synth_base):
    assert synth_base["proc"].returncode == 0, synth_base["proc"].stderr[-1500:]
    out = tmp_path / "out"
    shutil.copytree(synth_base["out"], out)
    art = G.one(G.find_artifacts(out), "law-text")
    sh = _shard(art)
    _corrupt(sh, "같은 크기 바이트 바꿈")
    r = G.run_cli(
        ["postcheck", "--artifact", str(art), "--corpus-dir", str(synth_base["corpus"])],
        cwd=tmp_path,
    )
    return {"r": r, "rel": sh.relative_to(art).as_posix()}


def test_postcheck_corrupt_shard_reports_changed_file(corrupted):
    r = corrupted["r"]
    msg = _no_tb(r)
    assert r.returncode != 0, f"손상 shard 인데 postcheck 종료 0\n{msg[-1000:]}"
    assert corrupted["rel"] in msg, f"바뀐 파일 {corrupted['rel']} 이 보고에 없음\n{msg[-1000:]}"


def test_postcheck_failure_count_line(corrupted):
    """사소: 실패 끝줄의 실패 수는 「N건」 꼴."""
    msg = _no_tb(corrupted["r"])
    last = [ln for ln in msg.strip().splitlines() if ln.strip()][-1]
    assert re.search(r"\d+\s*건", last), f"끝줄에 「N건」 꼴의 실패 수가 없음: {last!r}"


def test_postcheck_recovery_not_register_context(corrupted):
    """[5] 단독 postcheck 실패는 tool.toml [errors] artifact_check_failed(종료 1)로 알리고 그 recovery 를 쓰며,
    register 문맥 문구(postcheck_failed 의 「manifest 를 쓰지 않았습니다」·_runs/register)는 쓰지 않음(ingest.md §2.5)."""
    msg = _no_tb(corrupted["r"])
    err = V.tool_doc()["errors"]
    probs = []
    if "artifact_check_failed" not in err:
        pytest.fail(
            "tool.toml [errors] 에 artifact_check_failed 가 없음(선언이 바뀜 — 시험을 다시 맞출 것)"
        )
    if corrupted["r"].returncode != err["artifact_check_failed"]["exit"]:
        probs.append(
            f"종료코드 {corrupted['r'].returncode} ≠ artifact_check_failed.exit {err['artifact_check_failed']['exit']}"
        )
    rec = err["artifact_check_failed"]["recovery"]
    if "artifact_check_failed" not in msg and rec[:40] not in msg:
        probs.append("artifact_check_failed 이름도 그 recovery 문구도 메시지에 없음")
    probs += [
        f"register 문맥 문구 {p!r}"
        for p in ("manifest 를 쓰지 않았습니다", "_runs/register")
        if p in msg
    ]
    assert not probs, "\n".join(probs) + f"\n{msg[-1000:]}"


def test_precheck_only_creates_nothing_under_output(tmp_path, synth_corpus):
    """사소: --precheck-only 는 출력 루트에 디렉터리·파일을 만들지 않음(status.json 도, _runs/ 도)."""
    out = tmp_path / "fresh_out"
    r = G.run_cli(
        _shim(G.ROOT / "recipes/police", synth_corpus, out, "--precheck-only"), cwd=tmp_path
    )
    _no_tb(r)
    assert r.returncode == 0, (r.stdout + r.stderr)[-1000:]
    made = sorted(p.relative_to(out).as_posix() for p in out.rglob("*")) if out.exists() else []
    assert not made, f"--precheck-only 가 출력 루트에 만든 것: {made[:10]}"


# ── 검사기 음성 대조(이 파일의 판정이 실제로 갈리는지) ─────────────────────────────────


def test_negative_helpers():
    t = '[law]\nadapter = "law"\npending_human_decision = false\n[precedent]\npending_human_decision = false\n'
    out = _drop_pending(t, "law")
    assert (
        "pending_human_decision" not in out.split("[precedent]")[0]
        and out.count("pending_human_decision") == 1
    )
    with pytest.raises(AssertionError):
        _drop_pending(out, "law")
