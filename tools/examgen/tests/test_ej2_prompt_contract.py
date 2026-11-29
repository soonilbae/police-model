"""§20.10의 정본 문안, 이전 판의 불변 부분과 보정 산출을 대조한다."""

import hashlib
import json
from pathlib import Path
import re

import pytest
import yaml

from test_ej1_calibration_contract import calibration, run_calibration
from pmodel_examgen import calib, checks


TOOL = Path(__file__).resolve().parents[1]
PACK = TOOL / "pack"
PREFIX = {'assess': '66fa5bc8b344c62bbb2ef30979558c15fd89709a450a66abfac586d8dde5dac1', 'judge': '67348f7edc107de0123c4960581ddee4e33370ebe0015f4dd9ed12dcf49d8258'}
FIELDS = "code_note codes label point made_true_by quote".split()
CONTRACT = (TOOL.parents[1] / "docs/tools/examgen.md").read_text().split(
    "### 20.10 ", 1
)[1].split("**④ 문안 정본**", 1)[1]


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def wording(letter):
    return CONTRACT.split(letter + " `pack/", 1)[1].split("```\n", 1)[1].split("\n```", 1)[0]


@pytest.mark.parametrize("skill,version,letter", [("ega", 3, "ⓐ"), ("egj", 4, "ⓓ")])
def test_system_prompt(skill, version, letter):
    text = (PACK / f"skills/{skill}-base/SKILL.md").read_text()
    _, header, body = text.split("---", 2)
    assert str(yaml.safe_load(header)["metadata"]["version"]) == str(version)
    if skill == "ega":
        assert body.strip() == wording(letter)
    else:
        markers = ('- reasons', '- label:', '- point:', '- made_true_by:', '- quotes:', '- <원문 점검>')
        lines = body.splitlines()
        preserved = [line for line in lines if line.startswith(markers)]
        assert digest(preserved) == "1220dd240a56f75f2f580a44b217917232dd50c45dd217ce08189de6d4542ed6"
        revised = [line for line in lines if line.strip() and not line.startswith(markers)]
        assert revised == [line for line in wording(letter).splitlines() if line.strip()]


@pytest.mark.parametrize("name,letter", [("assess", "ⓑ"), ("judge", "ⓔ")])
def test_user_prompt(name, letter):
    text = (PACK / f"prompts/{name}.user.txt").read_text().rstrip()
    prefix, paragraph = text.rsplit("\n", 1)
    assert digest(prefix.rstrip()) == PREFIX[name]
    assert paragraph == wording(letter)


def test_schema():
    schema = json.loads((PACK / "schemas/assess.schema.json").read_bytes())
    assert set(schema["required"]) == set(FIELDS)
    note = schema["properties"]["code_note"].pop("description")
    assert note == CONTRACT.split("code_note.description` = 「", 1)[1].split("」(P7", 1)[0]
    assert list(schema["properties"]) == FIELDS
    assert digest(schema["properties"]) == "371a140667c41828915db044cc304ca643a423076aee0b732dba14481d3dc966"


def test_checklist():
    checklist = yaml.safe_load((PACK / "checklists/judge.yaml").read_bytes())
    assert checklist.pop("version") == 3
    expected = re.findall(r"^\d+\. (\w+) — (.*?) → 이유 (\w+)$", wording("ⓓ"), re.M)
    assert len(expected) == len(checklist["items"]) == 10
    for item, (identifier, ask, _) in zip(checklist["items"], expected, strict=True):
        assert (item["id"], item.pop("ask")) == (identifier, ask)
    assert digest(checklist) == "390390a29c0d0054f6c55e59740ed2225178b7b8c02dadd5c94c044ed1d14f52"


def test_pack_and_fix_round():
    pack = yaml.safe_load((PACK / "pack.yaml").read_bytes())
    ids = {name: prompt["id"] for name, prompt in pack["prompts"].items()}
    assert ids == {"gen.write": "egw-2", "gen.vet": "egv-1", "gen.assess": "ega-3", "judge": "egj-4"}
    # 판 5 = §20.11(고침 2회차 — 프롬프트 id 그대로, 채택 규칙 판 2) · 판 6 = EG-fix(§20.12 ④ 1 — checks.yaml 만, 고침 횟수 그대로)
    assert pack["version"] == "6"
    assert calib.fix_round(ids, "eg-accept-1") == 1  # 고침 1회차 = 프롬프트 판 차
    assert calib.fix_round(ids) == 2  # 고침 2회차 = 프롬프트 판 차 1 + (채택 규칙 판 2 − 1)


def test_postcheck_recomputes_labels(calibration, monkeypatch):
    out, _, _ = calibration
    directory = run_calibration(calibration, "baseline")
    assert checks.postcheck(directory, out=out) == []
    path = directory / "labels.jsonl"
    original = path.read_bytes()
    match = re.search(rb'("half"\s*:\s*")(judge|tune)(")', original)
    assert match
    replacement = {b"judge": b"tune", b"tune": b"judge"}[match[2]]
    altered = original[:match.start(2)] + replacement + original[match.end(2):]
    path.chmod(0o644)
    path.write_bytes(altered)
    for name in ("measures.json", "report.json"):
        summary = directory / name
        summary.chmod(0o644)
        summary.write_bytes(summary.read_bytes().replace(
            hashlib.sha256(original).hexdigest().encode(), hashlib.sha256(altered).hexdigest().encode()
        ))

    def verify():
        assert "calib.labels_derive" in {failure.item for failure in checks.postcheck(directory, out=out)}

    verify()
    monkeypatch.setattr(checks, "postcheck", lambda *args, **kwargs: [])
    with pytest.raises(AssertionError):
        verify()
