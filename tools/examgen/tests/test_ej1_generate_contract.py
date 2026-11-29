# SPDX-License-Identifier: Apache-2.0
"""§20.1~4 합성 끝점의 응답을 한 칸씩 바꿔 실제 생성 경로를 관찰한다."""

import json
import runpy
import sys
import tomllib

import eg_testlib as L
import pytest

from test_generate import _arts

CODES = ("ga", "na", "ma", "ba", "sa")


def fake_run(monkeypatch, out, params, command, change, run, *, expect_success=True):
    run.mkdir()
    bundle = run / "params.json"
    bundle.write_text(json.dumps(dict(bundle_version=1, params=params, outputs={})))
    dumps = json.dumps

    def encode(value, *args, **kwargs):
        if isinstance(value, dict):
            value = change(value)
        return dumps(value, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(json, "dumps", encode)
        patch.chdir(run)
        patch.setattr(
            sys,
            "argv",
            ["examgen", command, "--params", str(bundle), "--out", str(out), "--run-dir", str(run)],
        )
        with pytest.raises(SystemExit) as result:
            runpy.run_module("pmodel_examgen", run_name="__main__")
    if expect_success:
        assert result.value.code == 0
    return result.value.code


@pytest.mark.parametrize(
    ("step", "code", "reason"),
    [
        ("assess", "na", "eg.assess_codes"),  # 판 5(§20.11 ③ (가)): 경성 코드 (나)(사) 만 홀로 탈락 — (가)(마) 는 기록만 · (바) 는 쉬움 표
        ("judge", "na", "c2.eg_codes"),
    ],
)
def test_20_2_single_code_veto(tmp_path, monkeypatch, step, code, reason):
    out = tmp_path / "out"
    params = L.params(*L.standard_inputs(out))
    injected = []

    def switch(reply):
        if "made_true_by" in reply and reply.get("label") == "false":
            stage = "judge" if "verdict" in reply else "assess"
            if stage == step and reply.get("point") == "법원에":
                injected.append(stage)
                return dict(reply, codes={c: c == code for c in CODES}, code_note="합성")
        return reply

    fake_run(monkeypatch, out, params, "generate", switch, tmp_path / "run")
    assert injected
    _, _, records, units, _ = _arts(out)
    key = L.key_of("law:9001", "제10조")
    assert reason in units[key]["reasons"]
    assert key not in {r["anchor"]["key"] for r in records}
    assert records


def test_20_1_repeat_word_outside_edit(tmp_path, monkeypatch):
    out = tmp_path / "out"
    first, *rest = L.SENTS
    doc, article, subject, text = first
    monkeypatch.setattr(L, "SENTS", ((doc, article, subject, "법원에 알린 뒤 " + text), *rest))
    params = L.params(*L.standard_inputs(out))
    rc, _, log = L.run("generate", params, out, tmp_path / "run")
    assert rc == 0, log
    _, _, records, units, _ = _arts(out)
    key = L.key_of(doc, article)
    assert "eg.repeat_word" in units[key]["reasons"]
    assert records and all(r["anchor"]["key"] != key for r in records)


def judge_shape(records):
    return json.dumps(
        [
            [sorted(r["judges"]), sorted(r["judges"]["assess"]), sorted(r["judges"]["judge"])]
            for r in records
        ],
        separators=(",", ":"),
    ).encode()


def test_20_2_record_golden(tmp_path, monkeypatch):
    out = tmp_path / "out"
    rc, _, log = L.run("generate", L.params(*L.standard_inputs(out)), out, tmp_path / "run")
    assert rc == 0, log
    _, _, records, _, _ = _arts(out)
    assert records
    row = (
        b'[["assess","judge","vet"],["label","model","point","quote"],'
        b'["label","model","outcome","point","quotes","reasons"]]'
    )
    golden = b"[" + b",".join([row] * len(records)) + b"]"
    assert judge_shape(records) == golden
    monkeypatch.setitem(records[0]["judges"]["assess"], "codes", dict.fromkeys(CODES, False))
    with pytest.raises(AssertionError):
        assert judge_shape(records) == golden


def test_20_4_version_and_compatibility():
    spec = tomllib.loads((L.REPO / "tools/examgen/tool.toml").read_text())
    assert spec["tool"]["contract_version"] == 4  # 판 4 = §20.11(채택 규칙 판 2)
    assert spec["commands"]["calibrate"]["network"] is True
    assert "generate" not in spec.get("compat", {}).get("commands", [])


@pytest.mark.parametrize(
    ("original", "old", "new", "reason"),
    [
        ("정리 기간은 3일 이상 8일 이하로 정한다.", "8일", "2일", "eg.number_order"),
        ("정리 기간은 3일 이상 8일 이하로 정한다.", "8일", "5일", None),
        ("자료는 제12조에 따른 절차로 정리한다.", "제12조", "제19조", "eg.ref_only"),
    ],
)
def test_20_1_writer_edit_feedback(tmp_path, monkeypatch, original, old, new, reason):
    first, *rest = L.SENTS
    doc, article, subject, _ = first
    anchor = "담당자는 목록을 검토한 뒤 부록을 작성한다. " + original
    monkeypatch.setattr(L, "SENTS", ((doc, article, subject, anchor), *rest))
    out = tmp_path / "out"
    params = L.params(*L.standard_inputs(out))
    changed = []

    def replace_write(reply):
        if "why_false" in reply and "statement" in reply:
            changed.append(True)
            return {
                **reply,
                "abstain": False,
                "from": old,
                "to": new,
                "statement": anchor.replace(old, new),
                "kind": "term",
                "why_false": "합성",
            }
        return reply

    fake_run(monkeypatch, out, params, "generate", replace_write, tmp_path / "run")
    unit_art = L.art_dir(out, "examgen", "examgen-pilot-units")
    key = L.key_of(doc, article)
    unit = next(u for u in L.rows(unit_art, "units") if u["unit_id"] == key)
    assert changed
    if reason:
        assert reason in unit["reasons"]
    else:
        assert any(
            c["unit_id"] == key and c["cell"] == "gen.assess" for c in L.rows(unit_art, "calls")
        )


def test_20_2_disabled_judge_veto(tmp_path, monkeypatch, capsys):
    def exercise(out, *, expect_success=True):
        params = L.params(*L.standard_inputs(out))

        def inject(reply):
            if reply.get("verdict") == "pass" and reply.get("point") == "법원에":
                return dict(reply, codes={c: c == "na" for c in CODES}, code_note="합성")
            return reply

        return fake_run(
            monkeypatch, out, params, "generate", inject, out.parent / "run",
            expect_success=expect_success,
        )

    out = tmp_path / "enabled/out"
    exercise(out)
    _, _, records, units, _ = _arts(out)
    key = L.key_of("law:9001", "제10조")
    assert "c2.eg_codes" in units[key]["reasons"]
    assert key not in {r["anchor"]["key"] for r in records}

    capsys.readouterr()
    # 판 5: 판정 칸 결과는 판정 결정 훅(egaccept.decide_judge)이 정함 — 그것을 끄면 사후 검사 eg.codes_clear 가 잡아야 함
    from pmodel_examgen import egaccept

    monkeypatch.setattr(egaccept, "decide_judge", lambda *args, **kwargs: "pass")
    out = tmp_path / "disabled/out"
    assert exercise(out, expect_success=False) != 0
    log = capsys.readouterr()
    status = out.parent / "run/status.json"
    assert "eg.codes_clear" in log.out + log.err + (status.read_text() if status.exists() else "")
