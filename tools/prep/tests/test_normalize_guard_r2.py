# SPDX-License-Identifier: Apache-2.0
"""H23-R2: contract-first independent normalization and local-input regression tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from pmodel_prep import hygiene as H
from pmodel_prep import textrules as T
from test_normalize_block_guard_r1 import configured_run
from test_prep_v2_dev import clean_text

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / "work/prep-v2/h23/r2/tests"


def output(text: str, *, synthetic_map=False):
    return clean_text(configured_run(synthetic_map=synthetic_map), text, "synthetic:r2")


@pytest.mark.parametrize(
    "marker", ["～" * 35, "｀｀｀text", "＃", "＞", "－", "＊", "１．", "１）"]
)
def test_only_grammar_token_is_preserved_other_hygiene_runs(marker):
    # All lexical content is synthetic. The unrelated A and both double spaces must normalize.
    before = marker + "  제목  Ａ"
    after = marker + " 제목 A"
    out = output(before, synthetic_map=True)
    assert out.rec["text"] == after
    assert not sum(out.gate.chars.values())
    assert not T.dialect_problems(after)
    assert out.st["normalize_reverted_lines"] == 1
    assert output(after, synthetic_map=True).rec["text"] == after


def test_later_symbol_guard_does_not_undo_earlier_ordinary_mapping():
    out = output("☃# 제목  Ａ")
    assert out.rec["text"] == "☃# 제목 A"
    assert not sum(out.gate.chars.values())
    assert out.st["normalize_reverted_lines"] == 1


def test_adjacent_lines_and_blank_line_edits_do_not_become_locked():
    text = "앞  문장 Ａ\n\n\n" + "～" * 35 + "  뒤  Ａ\n다음  문장 Ａ"
    out = output(text)
    assert out.rec["text"] == "앞 문장 A\n\n" + "～" * 35 + " 뒤 A\n다음 문장 A"
    assert not sum(out.gate.chars.values())
    assert out.st["normalize_reverted_lines"] == 1


def test_ordinary_mid_sentence_wave_is_not_preserved():
    out = output("범위  1～3 Ａ")
    assert out.rec["text"] == "범위 1~3 A"
    assert out.st["normalize_reverted_lines"] == 0


def test_grammar_reversal_never_exempts_unknown_markup_or_hard_controls():
    assert output("～" * 35 + " &notKnownSynthetic;").gate.chars.get("markup", 0) > 0
    # Normalization may clean controls; a raw final output gate must still reject them.
    run = configured_run()
    for char in ["\x00", "\ue001", "\ufffd"]:
        assert H.gate("～" * 35 + char, run.cx).chars.get("char", 0) > 0


@pytest.mark.slow
def test_block_classifier_has_bounded_long_whitespace_cost():
    code = r"""
import json, resource, time
from pmodel_prep.hygiene import normalize_block_kinds
resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
started=time.monotonic()
for n in [1000,10000,100000]:
 for text in [' '*n+'x', ' '*n, '---'+' '*n+'x', ' '*n+'|---|']:
  result=normalize_block_kinds(text)
  if text.endswith('x') or not text.strip(): assert not result
  else: assert 'table_separator' in result
print(json.dumps({'elapsed':time.monotonic()-started}))
"""
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=5
    )
    assert proc.returncode == 0, "bounded classifier child exceeded limits or failed"
    assert json.loads(proc.stdout)["elapsed"] < 2.0


def real_nine(mode):
    proc = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).with_name("r2_real_regression.py")), mode],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, (
        f"R2_REAL_INPUT_ENV: bounded {mode} child failed ({proc.returncode}); body output suppressed"
    )
    data = json.loads(proc.stdout)
    assert data["ok"], (
        "R2_REAL_INPUT_ENV: actual approved input unavailable or regression setup invalid"
    )
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f"real-nine-{mode}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )
    return data


@pytest.mark.slow
def test_actual_failed_nine_records_pass_in_memory_postcheck():
    data = real_nine("current")
    assert data["selected_documents"] == data["passed_documents"] == 9
    assert not data["source_and_output_bodies_persisted"]


@pytest.mark.slow
def test_legacy_whole_line_reversal_is_caught_by_same_actual_nine():
    data = real_nine("legacy")
    assert data["selected_documents"] == 9
    assert data["passed_documents"] < 9
    failed = [r for r in data["records"] if sum(r["gate_chars"].values())]
    assert len(failed) == 8
    assert sum(r["gate_chars"].get("space", 0) for r in failed) == 138
