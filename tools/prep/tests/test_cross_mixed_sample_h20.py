# SPDX-License-Identifier: Apache-2.0
"""표본 clean 하나가 전체 QA의 limit까지 해제하지 않아야 한다."""

from types import SimpleNamespace

import prep_v2_world as W
from pmodel_core import manifest as M
from pmodel_prep.clean import sample_rank
from pmodel_prep.cross_run import _sample_ids
from pmodel_prep.post_cross import _qa_rule
from pmodel_prep.typechecks import Bag
from prep_v2_te_lib import Env


def test_mixed_sample_inputs_limit_each_full_input(tmp_path):
    def artifact(name, folder, sample):
        ids = [f"{name}:{i}" for i in range(7)]
        path = W.make_art(
            tmp_path,
            "ingest",
            name,
            "qa_jsonl" if folder == "records" else "text_jsonl",
            fill=lambda p: W.write_sharded(p / folder, [{"id": i} for i in ids], 100),
            sample=sample,
        )
        return SimpleNamespace(dir=path, m=M.read_manifest(path)), ids

    clean_sample, clean_ids = artifact("clean-sample", "documents", True)
    clean_full, full_docs = artifact("clean-full", "documents", False)
    qa_sample, sample_records = artifact("qa-sample", "records", True)
    qa_full, full_records = artifact("qa-full", "records", False)
    cp = SimpleNamespace(
        ctx=SimpleNamespace(sample_inputs=True),
        cleans=[clean_sample, clean_full],
        qas=[qa_sample, qa_full],
    )
    docs, records = _sample_ids(cp, 2)

    def rank(values):
        return sorted(values, key=lambda i: (sample_rank(i), i))[:2]

    assert docs == set(clean_ids + rank(full_docs))
    assert records == set(sample_records + rank(full_records))


def test_qa_postcheck_does_not_reclassify_unselected_full_records(tmp_path):
    ids = [f"qa:full:{i}" for i in range(7)]
    chosen = min(ids, key=lambda i: (sample_rank(i), i))
    recs = [
        {
            "id": i,
            "source": "law",
            "prompt": {"question": "깨끗한 질문" if i == chosen else "깨진 � 질문"},
        }
        for i in ids
    ]
    path = W.qa_art(tmp_path / "out", "full-qa", "law", recs)
    run = Env(tmp_path / "tables").build()
    cp = SimpleNamespace(
        p=SimpleNamespace(limit=1),
        cleans=[],
        qas=[SimpleNamespace(dir=path, m=M.read_manifest(path))],
        ts=SimpleNamespace(mask_marking=set()),
        gate_ctx=lambda source: run.cx,
    )
    bag = Bag()
    _qa_rule(bag, [], cp)
    assert bag.problems() == []
    cp.p.limit = None
    bag = Bag()
    _qa_rule(bag, [], cp)
    assert bag.problems(), "전체 대조에서는 실제 위생 실패를 잡아야 함"
