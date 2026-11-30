# SPDX-License-Identifier: Apache-2.0
"""§21 일반 변환의 손계산 기대값과 독립 사후 검사."""

import json

import pytest
import trainset_qafix as Q
import trainset_testlib as L
from pmodel_trainset import checks

SOURCE = "hf_dolly15k"
QUESTION = "상자 색을 적으세요."
PASSAGE = "상자는 파랗습니다."
ANSWER = "파랑"


def inputs(out, source=SOURCE, rows=None):
    reg = L.registry(out, "id-registry-study-v0", "v0", False)
    final = L.registry(out, "id-registry-v01", "v0.1", True)
    doc = Q._doc("doc:box", source, "context", PASSAGE)
    clean = L.clean(out, source.replace("_", "-"), [doc], reg)
    if rows is None:
        rows = [
            Q.qa_rec(
                f"qa:{source}:{i}",
                source,
                "free",
                "instruction",
                instruction=QUESTION,
                answer={"text": answer},
                doc_id=doc["id"],
            )
            for i, answer in enumerate((ANSWER, "<think>생각</think>파랑"))
        ]
    qa = Q.qa_artifact(out, source, rows, clean)
    defaults = L.build_params({}, [])
    return {
        **{k: defaults[k] for k in ("near_dup", "unknown_origin", "llm_generated_policy")},
        "qa": qa,
        "clean": clean,
        "registry": reg,
        "registry_final": final,
        "marks": Q.qa_marks(out, [qa["content_id"], clean["content_id"]], []),
        "blocklist": L.blocklist(out, "blocklist-v01", ids=[], derived=[]),
        "near_index": Q.near_index_qa(out),
    }


def test_dolly_bytes_ledger_and_independent_postcheck(tmp_path):
    out = tmp_path / "output"
    rc, st, log = L.run("general", inputs(out), out, tmp_path / "run")
    assert rc == 0, log
    directory = out / st["general_sft"]
    (row,) = L.records(out, st["general_sft"])
    user, assistant = row["messages"]
    assert user == {"role": "user", "content": QUESTION + "\n\n" + PASSAGE}
    assert assistant == {"role": "assistant", "content": ANSWER}
    assert row["meta"]["qa"] == {"question": QUESTION, "answer": ANSWER}
    assert row["id"] == f"general_instruction:qa:{SOURCE}:0"
    ledger = json.loads((directory / "measures.json").read_bytes())["trainset.general"]
    assert (ledger["read"], ledger["kept"], ledger["dropped"]["think_tag"]) == (2, 1, 1)
    assert checks.postcheck(directory, out=out) == []
    assistant["content"] += "</think>"
    L.F.write_sharded(directory / "records", [row])
    assert "general.no_think_tag" in {f.item for f in checks.postcheck(directory, out=out)}


@pytest.mark.parametrize(
    ("source", "omit", "error"),
    [
        ("hf_smoltalk2_qwen3", None, "source_not_allowed"),
        (SOURCE, "qa", "input_invalid"),
        (SOURCE, "clean", "input_invalid"),
    ],
)
def test_general_rejects_invalid_input(tmp_path, source, omit, error):
    out = tmp_path / "output"
    params = inputs(out, source)
    if omit:
        del params[omit]
    rc, st, log = L.run("general", params, out, tmp_path / "run")
    assert (rc, st.get("error_type")) == (2, error), log
    assert not list((out / "trainset").rglob("manifest.json"))


def dialogue(source, names, group, rank=0):
    row = Q.qa_rec(
        f"qa:{source}:{names[-1]}",
        source,
        "dialogue",
        "dialogue",
        context_mode="none",
        src={
            "path_deleted": [False] * len(names),
            "path_review_result": [True] * len(names),
            "path_rank": [None] * (len(names) - 1) + [rank],
        },
    )
    row["group_id"] = group
    row["dialogue"] = {
        "conversation_id": names[-1],
        "messages": [
            {
                "role": role,
                "speaker": role,
                "text": name,
                "pos": i,
                "turn": i + 1,
                "refs": [],
                "src_id": name,
                "session": None,
            }
            for i, name in enumerate(names)
            for role in ["assistant" if i % 2 else "user"]
        ],
    }
    return row


@pytest.mark.parametrize("flagged", [True, False])
def test_oasst_leaf_and_flag_control(tmp_path, monkeypatch, flagged):
    source = "hf_oasst2"
    prefix = ["첫 질문", "첫 답"]
    rows = [
        dialogue(source, prefix, "나무"),
        dialogue(source, [*prefix, "후속 질문", "최선 답"], "나무"),
        dialogue(source, [prefix[0], "다른 답"], "나무", rank=1),
        dialogue(source, ["인사 질문", "인사 답"], "독립"),
    ]
    if flagged:
        monkeypatch.setitem(rows[-1]["triage"], "flags", ["forbidden_self_intro_regex"])
    out = tmp_path / "output"
    rc, st, log = L.run("general", inputs(out, source, rows), out, tmp_path / "run")
    assert rc == 0, log
    records = L.records(out, st["general_sft"])
    assert {r["meta"]["qa_ref"]["qa_id"] for r in records} == (
        {rows[1]["id"]} if flagged else {rows[1]["id"], rows[-1]["id"]}
    )
    assert all(r["meta"]["qa"] is None for r in records)
    ledger = json.loads((out / st["general_sft"] / "measures.json").read_bytes())
    dropped = ledger["trainset.general"]["dropped"]
    assert (dropped["not_top_rank"], dropped["prefix_of_kept"]) == (1, 1)


def test_square_label_and_smallest_accepted_id(tmp_path):
    source = "hf_square"
    label = Q.qa_rec(
        "qa:question",
        source,
        "label",
        "question",
        question=QUESTION,
        context_mode="none",
        answer={"labels": [{"field": "sensitive?", "value": "1"}]},
    )
    rows = [label]
    for i, accepted in enumerate([0, 1, 1]):
        rows.append(
            Q.qa_rec(
                f"qa:response:{i}",
                source,
                "graded",
                "response",
                question=QUESTION,
                options=[f"합성 답 {i}"],
                context_mode="none",
                answer={"grades": [{"src_pos": 0, "label": str(accepted), "score": accepted}]},
            )
        )
    for row in rows:
        row["group_id"] = "질문 묶음"
    out = tmp_path / "output"
    rc, st, log = L.run("general", inputs(out, source, rows), out, tmp_path / "run")
    assert rc == 0, log
    (record,) = L.records(out, st["general_sft"])
    assert record["id"] == "safety_refuse:qa:response:1"
    assert record["messages"][-1] == {"role": "assistant", "content": "합성 답 1"}
    assert record["meta"]["task"]["safety"] == "refuse"


@pytest.mark.parametrize("include", [True, False])
def test_reference_only_in_system(tmp_path, include):
    source = "aihub_knowledge_dialog"
    row = dialogue(source, ["질문", "대답", "끝 질문"], "합성 대화")
    row["dialogue"]["messages"][1]["refs"] = [
        {"text": PASSAGE, "doc_id": None, "third_party": True}
    ]
    out = tmp_path / "output"
    params = inputs(out, source, [row])
    params.update(
        knowledge_dialog_reference_text="include" if include else "exclude_until_rights_confirmed",
        knowledge_dialog_reference_loss="expert_utterances_only",
    )
    rc, st, log = L.run("general", params, out, tmp_path / "run")
    assert rc == 0, log
    (record,) = L.records(out, st["general_sft"])
    messages = record["messages"]
    if include:
        system, *messages = messages
        assert system["role"] == "system"
        assert system["content"].startswith("다음은 대화에 쓸 참고 자료입니다.")
        assert PASSAGE in system["content"]
    assert messages == [
        {"role": "user", "content": "질문"},
        {"role": "assistant", "content": "대답"},
    ]


def test_third_user_blocked(tmp_path):
    source = "aihub_knowledge_dialog"
    question = "종이배를 접는 순서를 설명하세요."
    blocked = dialogue(
        source, ["첫 질문", "첫 답", "둘째 질문", "둘째 답", question, "마지막 답"], "긴 대화"
    )
    keep = dialogue(source, ["무슨 색인가요?", "분홍입니다."], "짧은 대화")
    out = tmp_path / "output"
    params = inputs(out, source, [blocked, keep])
    params.update(
        knowledge_dialog_reference_text="exclude_until_rights_confirmed",
        knowledge_dialog_reference_loss="expert_utterances_only",
    )
    params["blocklist"] = L.blocklist(
        out,
        "third-question",
        ids=[],
        derived=[{"key": L.NH.key_question(question), "kind": "question", "item_id": "합성"}],
    )
    rc, st, log = L.run("general", params, out, tmp_path / "run")
    assert rc == 0, log
    (record,) = L.records(out, st["general_sft"])
    assert record["meta"]["qa_ref"]["qa_id"] == keep["id"]


def test_nemotron_without_review(tmp_path):
    source = "hf_nemotron_safety_ko"
    row = Q.qa_rec(
        "qa:safe",
        source,
        "graded",
        "prompt_response",
        question=QUESTION,
        options=[ANSWER],
        context_mode="none",
        src={"prompt_label": "safe", "response_label": "safe", "response_label_source": "human"},
        answer={
            "grades": [{"src_pos": 0, "label": "safe", "score": None}],
            "labels": [{"field": "prompt_label", "value": "safe"}],
        },
    )
    out = tmp_path / "output"
    params = inputs(out, source, [row])
    params["safety_label_gate"] = {
        "sample_n": 1,
        "reviewers": 2,
        "max_error_rate": 0.05,
        "filled_path": None,
        "filled_sha256": None,
    }
    rc, st, log = L.run("general", params, out, tmp_path / "run")
    assert (rc, st.get("error_type")) == (2, "general_empty"), log
    assert not list((out / "trainset").rglob("manifest.json"))


@pytest.mark.parametrize(
    ("command", "role"),
    [("build", "sft"), ("verifiers", "bundle"), ("sheet", "sheet"), ("cpt", "cptqa")],
)
def test_previous_content_id(tmp_path, command, role):
    import test_trainset_r4
    import trainset_cptfix

    out = tmp_path / "output"
    params = {}
    if command == "build":
        params = L.make_world(out)["law"]
    elif command == "sheet":
        params = test_trainset_r4.make_world(out)["sheet"]
    elif command == "cpt":
        params = trainset_cptfix.make_world(out)["params"]
    out.mkdir(exist_ok=True)
    rc, st, log = L.run(command, params, out, tmp_path / "run")
    assert rc == 0, log
    expected = {
        "build": "merkle:sha256:031b4d4b58072c77a9af7afbcb4f0aad824d06fe9f2e76486c03690e0a845974",
        "verifiers": "merkle:sha256:d69f9a41842a30ddd649d446ec68cd60fdcef0ac7c2eb0897028ffaaa0e1c5d9",
        "sheet": "merkle:sha256:31be2741046146d23b89649883c48f8736f51486ca0363d61710b651a897cab6",
        "cpt": "merkle:sha256:5176172c9e8527884d364096cc69f1cce69982cc28e2d5f5b20fcfd4aa471099",
    }
    assert (
        json.loads((out / st[role] / "manifest.json").read_bytes())["content_id"]
        == expected[command]
    )


@pytest.mark.parametrize(
    ("source", "origin", "model"),
    [("hf_aya", "human", None), ("hf_magpie_ko_reasoning", "llm_permitted", "Qwen2.5")],
)
def test_single_turn_origin_and_general_test_split(tmp_path, source, origin, model):
    row = Q.qa_rec(
        "qa:one",
        source,
        "free",
        "instruction",
        context_mode="none",
        question=QUESTION,
        answer={"text": ANSWER},
        origin=origin,
    )
    row["metadata"].update(src_split="test", origin_model=model)
    out = tmp_path / "output"
    rc, st, log = L.run("general", inputs(out, source, [row]), out, tmp_path / "run")
    assert rc == 0, log
    (record,) = L.records(out, st["general_sft"])
    assert record["meta"]["origin"] == {"method": origin, "model": model}
    assert record["meta"]["source_doc_id"] == "qa:one"
    assert record["meta"]["exposure_key"] == "qa:qa:one"
    assert record["meta"]["task"]["share_tags"] == []
    assert record["messages"] == [
        {"role": "user", "content": QUESTION},
        {"role": "assistant", "content": ANSWER},
    ]


def test_general_declared_type():
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    registry = root / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
    spec = tomllib.loads(registry.read_text())["types"]["general_sft_jsonl"]
    assert spec["is_a"] == "sft_jsonl"
    assert {
        "general.no_think_tag",
        "general.safety_label",
        "general.lineage",
        "messages.roles",
        "record.order_by_id",
    } <= set(spec["checks"])
    assert {
        "record.lineage",
        "split.no_blocklist_hit",
        "split.no_registered_units",
        "split.no_registered_docs",
        "split.no_registered_records",
    } <= set(spec["requires"])
    assert set(spec["enums"]["safety"]) == {"refuse", "comply"}
    tool = tomllib.loads((root / "tools/trainset/tool.toml").read_text())
    assert any(
        item["role"] == "general_sft" and item["type"] == "general_sft_jsonl"
        for item in tool["produces"]
    )


def test_nemotron_sheet_strata_and_judgment_hash(tmp_path):
    import hashlib
    from pmodel_trainset import review
    from test_trainset_r5 import _judgments

    source = "hf_nemotron_safety_ko"
    candidates = []
    for n, (label, judge, flag, origin, split) in enumerate(
        [
            ("safe", "human", None, "human", "train"),
            ("unsafe", "llm_jury", None, "llm_permitted", "train"),
            ("safe", None, None, "human", "train"),
            ("safe", "human", "prompt_redacted", "human", "train"),
            ("safe", "refusal_data_augmentation", None, "llm_assisted", "train"),
            ("safe", "human", None, "human", "test"),
        ]
    ):
        row = Q.qa_rec(
            f"qa:층:{n}",
            source,
            "graded",
            "prompt_response",
            question=f"합성 요청 {n}",
            options=[f"합성 응답 {n}"],
            context_mode="none",
            origin=origin,
            src={"prompt_label": label, "response_label": "safe", "response_label_source": judge},
            answer={
                "grades": [{"src_pos": 0, "label": "safe", "score": None}],
                "labels": [{"field": "prompt_label", "value": label}],
            },
        )
        row["metadata"]["src_split"] = split
        row["triage"]["flags"] = [flag] if flag else []
        candidates.append(row)
    out = tmp_path / "output"
    params = inputs(out, source, candidates)
    gate = {
        "sample_n": 1,
        "reviewers": 2,
        "max_error_rate": 0.05,
        "filled_path": None,
        "filled_sha256": None,
    }
    sheet = {
        k: params[k]
        for k in ("registry", "registry_final", "near_index", "blocklist", "marks", "near_dup")
    }
    sheet.update(frame="safety_label", sheet_qa=[params["qa"]], safety_label_gate=gate)
    rc, st, log = L.run("sheet", sheet, out, tmp_path / "sheet")
    assert rc == 0, log
    directory = out / st["sheet"]
    head, rows, keys = review.read_sheet(directory)
    assert head["model"] is None and len(rows) == len(keys) == 2
    (reject,) = [r["row_id"] for r in rows if "합성 요청 1" in json.dumps(r, ensure_ascii=False)]
    form = tmp_path / "판정.jsonl"
    form.write_text(
        _judgments(
            keys, lambda j, k: "모름" if j == "agent-b" and k["row_id"] == reject else "맞음"
        ),
        encoding="utf-8",
    )
    params["safety_sheet"] = {
        "content_id": json.loads((directory / "manifest.json").read_bytes())["content_id"],
        "ref": "art://trainset/sheet",
        "path": "<output>/" + st["sheet"],
    }
    params["safety_label_gate"] = {
        **gate,
        "filled_path": str(form),
        "filled_sha256": hashlib.sha256(form.read_bytes()).hexdigest(),
    }
    rc, st, log = L.run("general", params, out, tmp_path / "adopted")
    assert rc == 0, log
    (record,) = L.records(out, st["general_sft"])
    assert record["id"] == "safety_comply:qa:층:0"
    ledger = json.loads((out / st["general_sft"] / "measures.json").read_bytes())[
        "trainset.general"
    ]
    for reason in (
        "label_source_unknown",
        "redacted",
        "origin_excluded",
        "test_split",
        "review_failed",
    ):
        assert ledger["dropped"][reason] == 1
    params["safety_label_gate"]["filled_sha256"] = "0" * 64
    rc, st, log = L.run("general", params, out, tmp_path / "mismatch")
    assert (rc, st.get("error_type")) == (2, "review_mismatch"), log
