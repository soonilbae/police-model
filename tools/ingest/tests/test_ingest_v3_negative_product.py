# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001, PLC0415
"""제품 음성 대조(계약 판 3) — 제품 소스의 **사본**을 일부러 깨뜨려 돌리고, 양성 시험과 **같은 검사 함수**가 잡는지 본다.
소스 트리는 건드리지 않는다(ingest_v3_lib.mutated_src 가 임시 디렉터리에 복사). 깨뜨릴 자리가 구현에서 사라졌으면 skip 하고
그 사실을 보고한다(시험이 아니라 대조 대상이 바뀐 것).

잡는 쪽은 둘 중 하나면 된다: ① 제품 자신의 postcheck 가 거부(종료코드 1, manifest 없음) ② 산출은 나왔고 이 시험의 검사기가 잡음.
어느 쪽이었는지 출력에 남긴다.
"""

from __future__ import annotations

import ingest_golden_lib as G
import ingest_v3_lib as V
import pytest
from test_ingest_v3_content import _tags_source_strings
from test_ingest_v3_hygiene import precheck_status_problems

pytestmark = pytest.mark.slow  # 음성 대조(제품 사본을 깨뜨려 돌림) — 전체 명령·CI 전체 잡에서 돈다


def _mut(tmp_path, rel, old, new):
    src = V.mutated_src(tmp_path / "mut", rel, old, new)
    if src is None:
        pytest.skip(f"음성 대조 대상 문자열이 {rel} 에 없음 — 구현이 바뀜(대조를 다시 지어야 함)")
    return src


def test_negative_history_exclusion_removed(tmp_path, synth_corpus, synth_expect):
    """연혁 판 판정을 지운 제품(register_only 인데 문서를 냄) → 제품 postcheck(raw_triage_recheck·closure) 또는 검사기가 잡음."""
    src = _mut(
        tmp_path,
        "pmodel_ingest/register.py",
        'if params.history_versions == "register_only" and current == "N":',
        "if False:",
    )
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "w", extra=("--source", "admrul"), src=src
    )
    if r.returncode != 0:
        print(
            "음성 대조(연혁 판 판정 제거): 제품 postcheck 가 거부 —", (r.stdout + r.stderr)[-500:]
        )
        assert "postcheck" in (r.stdout + r.stderr)
        assert not G.find_artifacts(tmp_path / "out").get("admrul-text"), (
            "postcheck 실패인데 text 완성본이 생김"
        )
        return
    probs = V.history_problems(tmp_path / "out", synth_expect["admrul"], mode="register_only")
    print("음성 대조(연혁 판 판정 제거): 검사기가 잡음 —", probs[:3])
    assert probs


def test_negative_unpaired_table_to_end(tmp_path, synth_corpus, synth_expect):
    """v2 결함 되살리기: 짝 없는 여는 표 태그를 문자열 끝까지 표로 → 태그 뒤 문장 손실을 검사기가 잡음."""
    src = _mut(
        tmp_path,
        "pmodel_ingest/adapters/common.py",
        "    # 남은 stack = 짝 없는 여는 태그 — 구간 없음.",
        "    pairs += [(a, len(s)) for a in stack]\n    # 남은 stack = 짝 없는 여는 태그 — 구간 없음.",
    )
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "w", extra=("--source", "admrul"), src=src
    )
    if r.returncode != 0:
        print(
            "음성 대조(짝 없는 표 끝까지): 제품 postcheck 가 거부 —", (r.stdout + r.stderr)[-500:]
        )
        return
    from pmodel_testing import artifacts as A

    docs = {
        d["id"]: d
        for d in A.read_documents(G.one(G.find_artifacts(tmp_path / "out"), "admrul-text"))
    }
    e = synth_expect["admrul"]
    probs = V.tag_loss_problems(
        docs[e["tags_doc"]]["text"], e["tag_sentences"], _tags_source_strings()
    )
    print("음성 대조(짝 없는 표 끝까지): 검사기가 잡음 —", probs)
    assert probs and any("문장 손실" in p for p in probs)


def test_negative_precheck_only_writes_status(tmp_path, synth_corpus):
    """--precheck-only 실패 때도 status.json 을 쓰는 제품 → 검사기가 잡음(완성 기록을 덮음)."""
    src = _mut(
        tmp_path,
        "pmodel_ingest/cli.py",
        "if not args.precheck_only:  # 시작 전 검사만은",
        "if True:  # 시작 전 검사만은",
    )
    bad = G.overlay_corpus(tmp_path / "bad", synth_corpus, drop=("lawcorpus/data/raw/*.json",))
    probs = precheck_status_problems(tmp_path / "out", synth_corpus, bad, tmp_path, src=src)
    print("음성 대조(precheck-only 가 status 씀): 검사기가 잡음 —", probs)
    assert probs and any("status.json 을 바꿈" in p for p in probs)


def test_negative_measures_meaning_handwritten(tmp_path, synth_corpus):
    """measures_meaning 에 손으로 고친 설명을 섞는 제품 → 검사기가 잡음."""
    import json

    src = _mut(
        tmp_path,
        "pmodel_ingest/register.py",
        'write_json(dir_ / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)',
        'write_json(dir_ / M.LOGS_DIR / "measures_meaning.json", {**MEASURES_MEANING, "names": '
        '{**MEASURES_MEANING["names"], "ingest.input_files": "손으로 고친 설명"}})',
    )
    r = G.run_register(
        synth_corpus, tmp_path / "out", tmp_path / "w", extra=("--source", "law"), src=src
    )
    assert r.returncode == 0, r.stderr[-1500:]
    art = G.one(G.find_artifacts(tmp_path / "out"), "law-raw")
    probs = V.measures_meaning_problems(
        json.loads((art / "logs/measures_meaning.json").read_text(encoding="utf-8"))
    )
    print("음성 대조(measures_meaning 손 설명): 검사기가 잡음 —", probs[:2])
    assert probs
