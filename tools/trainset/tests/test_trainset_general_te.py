# SPDX-License-Identifier: Apache-2.0
"""TS-G8의 발화 역할 경계와 짝 없는 닫는 표지를 확인한다."""

import json

import trainset_genfix as G
import trainset_qafix as Q
import trainset_testlib as L


def test_think_tag_role_and_unpaired_close(tmp_path, monkeypatch):
    source = "hf_aya"
    rows = [
        Q.qa_rec(
            f"qa:{source}:{i}",
            source,
            "free",
            "instruction",
            context_mode="none",
            question=question,
            answer={"text": answer},
            origin="human",
        )
        for i, (question, answer) in enumerate(
            [
                ("</think>는 어떤 표지인가요?", "닫는 표지입니다."),
                ("어떤 표지인가요?", "닫는 표지입니다.</think>"),
            ]
        )
    ]
    out = tmp_path / "output"
    monkeypatch.setattr(G, "records_by_source", lambda: {source: rows})
    params = G.make_world(out, sources=[source])[source]
    rc, status, log = L.run("general", params, out, tmp_path / "run")
    assert rc == 0, log
    artifact = status["general_sft"]
    (kept,) = L.records(out, artifact)
    assert kept["meta"]["qa_ref"]["qa_id"] == rows[0]["id"]
    ledger = json.loads((out / artifact / "measures.json").read_bytes())["trainset.general"]
    assert (ledger["read"], ledger["kept"], ledger["dropped"]["think_tag"]) == (2, 1, 1)
