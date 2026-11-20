# SPDX-License-Identifier: Apache-2.0
"""엔진 gc-13 — 주 입력 일반화(`GenTool.main_input`·`main_lineage`·`input_label` — 자리가 문서인 생성기, casegen 계약 §14.3 ①)와
목록 글 칸(`steps[].text_json` — 구조 출력의 글 칸이 목록·객체면 JSON 글로). 둘 다 기본값이면 옛 동작(옛 도구 요청 바이트·산출 불변).

음성 대조: 같은 목록 응답을 `text_json` 없이 받으면 옛 동작대로 c1.form_parse 로 탈락."""

from __future__ import annotations

import dataclasses
import json
from types import SimpleNamespace

from conftest import ScriptEngine, make_ledger, run
from packkit import skill, structured
from pmodel_gen import GENCORE_VERSION, keys
from pmodel_gen import gencli as GC
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen import registry as R

LIST_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"q": {"type": "string"}},
                "required": ["q"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def _pack(root, *, text_json: bool):
    root.mkdir(parents=True, exist_ok=True)
    tj = ", text_json: true" if text_json else ""
    (root / "pack.yaml").write_text(
        'schema: pack-1\nid: list-mini\nversion: "1.0"\npurpose: sft\noutput: {type: synthetic_jsonl, role: items}\nengine: {min: gc-4}\n'
        "plugins:\n  assign: [l.assign]\n  record: [l.record]\ncompose:\n  gen: [base]\nprompts:\n  gen: {id: g-1, user: prompts/gen.user.txt}\n"
        f"flow:\n  generate:\n    steps:\n      - {{name: items, schema: schemas/items.schema.json, final_tool: ItemsOut, text_field: items{tj}}}\n"
        "  rewrite: {after_c1: 1}\nrecord: record.yaml\n",
        encoding="utf-8",
    )
    (root / "record.yaml").write_text(
        "kind: sft_chat\nplugin: l.record\nfields: {text: 응답}\n", encoding="utf-8"
    )
    (root / "skills" / "base").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "base" / "SKILL.md").write_text(skill("base"), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    (root / "prompts" / "gen.user.txt").write_text(
        "단위 {unit_id}\n{feedback}원문: {source}\n목록을 쓰십시오.", encoding="utf-8"
    )
    (root / "schemas").mkdir(exist_ok=True)
    (root / "schemas" / "items.schema.json").write_text(
        json.dumps(LIST_SCHEMA, ensure_ascii=False), encoding="utf-8"
    )
    return root


REG = R.Registry()


@REG.register("assign", "l.assign", version=1)
def assign(ctx):
    return {}


@REG.register("record", "l.record", version=1)
def record(ctx, outcome):
    return []


def _run(tmp_path, *, text_json: bool, replies):
    pk = P.load_pack(
        _pack(tmp_path / "pack", text_json=text_json),
        engine_version=GENCORE_VERSION,
        param_names=(),
    )
    eng = ScriptEngine(replies)
    plugins = REG.resolve(pk)
    base = keys.unit_key_base(
        tool="t",
        pack=pk.identity(),
        plugins=plugins.request_descriptors(),
        gencore={"version": GENCORE_VERSION},
        harness={},
        roles={},
        params={},
        base_seed=7,
    )
    resolved = P.resolve_refs(pk, SimpleNamespace())
    rt = PF.PackRuntime(
        tool="t",
        pack=pk,
        flow=resolved["flow"],
        loop=resolved.get("loop", {}),
        plugins=plugins,
        params=SimpleNamespace(),
        ledger=make_ledger(eng),
        sampling={"temperature": 0.0, "max_tokens": 64},
        extra_body={},
        unit_key=lambda u, a: keys.unit_key_fn(
            base, unit_id=u.id, chunk_sha256=u.sha256, assignment=a
        ),
    )
    return run(PF.run_pack_unit(rt, PF.PackUnit("u1", "sha-u1", "원문 한 줄")))


#: 30 자가 넘는 목록(엔진 C1 「빈 양식」 규칙이 30 자 이하 「[…]」 한 덩이를 자리표시로 보므로 — 목록 글 칸도 그 규칙을 그대로 받음)
ITEMS = [
    {"q": "기록의 사실관계에서 첫째로 물을 만한 물음"},
    {"q": "기록의 사실관계에서 둘째로 물을 만한 물음"},
]


def test_text_json_turns_a_list_field_into_json_text(tmp_path):
    out = _run(tmp_path, text_json=True, replies=[structured(items=ITEMS), structured(items=ITEMS)])
    assert out.status == "generated"
    assert json.loads(out.text) == ITEMS and out.text == json.dumps(ITEMS, ensure_ascii=False)


def test_without_text_json_a_list_field_is_form_parse_as_before(tmp_path):
    out = _run(
        tmp_path, text_json=False, replies=[structured(items=ITEMS), structured(items=ITEMS)]
    )
    assert out.status == "check_failed" and out.reasons[0] == "c1.form_parse"


def test_empty_list_is_not_text(tmp_path):
    out = _run(tmp_path, text_json=True, replies=[structured(items=[]), structured(items=[])])
    assert out.status == "check_failed" and out.reasons[0] == "c1.form_parse"


def test_gentool_main_input_defaults_keep_old_behavior():
    f = {x.name: x.default for x in dataclasses.fields(GC.GenTool)}
    assert (
        f["main_input"] == ("chunks", "source_chunks")
        and f["main_lineage"] is True
        and f["input_label"] == "조각"
    )
