# SPDX-License-Identifier: Apache-2.0
"""판 2.9 고침 — 사후 재검사(rp.recheck)가 생성 때 C1 과 같은 입력(문체)으로 도는지.

실데이터 사고: rephrase_pilot(Qwen)이 구조 요약(structured_summary) 문체 산출 12건(id 끝 `~r00`)에서
postcheck_failed(rp.structure_added) — 사후 재검사가 run_checks 에 style 을 안 넘겨 면제·길이 구간이 빠졌었다.
`~r00` 은 변종 0 의 조각 id 꼴 f"{unit_id}~r00" 일 뿐 재시도 표지가 아니다."""

from __future__ import annotations

import json
from pathlib import Path

import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import checks as CK
from pmodel_rephrase import cli
from pmodel_rephrase import gencore as G
from pmodel_rephrase import params as P

OUTPUTS = {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"}
SUMMARY_PREFIX = "## 상고 이유\n"  # 판 2.10: 구조 요약 소제목은 원문 낱말로만(「쟁점 정리」 같은 해석 소제목은 rp.structured_keep 탈락)


def _run_headed(tmp_path, monkeypatch, style):
    """생성 대역이 원문 앞에 제목·글머리표를 붙여 내게 하고 한 문체로 종단 실행 → (out, rc)."""
    rows = [T.chunk_row("prec-9", 1, T.PREC_TEXT)]
    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": T.params(c, r, b, styles=[style]), "outputs": OUTPUTS}),
        encoding="utf-8",
    )
    orig = G.FakeEngine.gen_text
    with monkeypatch.context() as m:
        m.setenv("PMODEL_REPHRASE_ENGINE", "fake")
        m.setenv("PMODEL_FAKE_KNOBS", json.dumps({"gen": "faithful", "judge": "pass"}))
        m.setattr(
            G.FakeEngine,
            "gen_text",
            lambda self, mode, src, seed=None: SUMMARY_PREFIX + orig(self, mode, src, seed),
        )
        rc = cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
    return out, rc


def _units(out):
    return T.rows(T.art_dir(out, "rephrase", "rephrase-pilot-units"), "units")


def test_structured_summary_with_new_headings_passes_generation_and_postcheck(
    tmp_path, monkeypatch
):
    out, rc = _run_headed(tmp_path, monkeypatch, "structured_summary")
    assert rc == 0
    assert _units(out)[0]["status"] == "generated"
    d = T.art_dir(out, "rephrase", "rephrase-pilot")
    piece = T.rows(d, "documents")[0]
    assert piece["id"].endswith("~r00") and piece["text"].startswith(SUMMARY_PREFIX)
    assert piece["metadata"]["gen"]["style"] == "structured_summary"
    assert CK.postcheck(d, out=out) == []


def test_negative_control_other_style_new_headings_fail_in_both_places(tmp_path, monkeypatch):
    # 생성 때 C1: 설명 문체에서 새 제목·글머리표는 탈락
    out, _rc = _run_headed(tmp_path / "a", monkeypatch, "explanatory")
    line = _units(out)[0]
    assert line["status"] != "generated"
    assert "rp.structure_added" in json.dumps(line["attempts"], ensure_ascii=False)
    # 사후 재검사: 구조 요약으로 만든 산출의 gen.style 을 설명으로 되돌리면 같은 글이 rp.recheck 에서 탈락
    out2, rc2 = _run_headed(tmp_path / "b", monkeypatch, "structured_summary")
    assert rc2 == 0
    d = T.art_dir(out2, "rephrase", "rephrase-pilot")
    rows = T.rows(d, "documents")
    rows[0]["metadata"]["gen"]["style"] = "explanatory"
    real = F.iter_shards
    with monkeypatch.context() as m:
        m.setattr(
            F,
            "iter_shards",
            lambda path: iter(rows) if Path(path) == d / "documents" else real(path),
        )
        body = CK.M.read_resolved_config(d / CK.M.RESOLVED_CONFIG_NAME)["body"]
        found = CK.post_pieces(d, out2, P.RephraseParams.model_validate(body["params"]))
    bad = [x for x in found if x.item == "rp.recheck" and "rp.structure_added" in x.message]
    assert bad, found
