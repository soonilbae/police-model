# SPDX-License-Identifier: Apache-2.0
"""derive 자기 시험(구현 손) — 분절·적격 판정 단위, 합성 상류로 bench·train 단독 실행, 결정성, 권리·보존 판 거부.

계약 수용 시험(DV-01~07)·음성 대조의 정본은 test-engineer 의 tools/derive/tests/test_*_te*.py.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from derive_testlib import fake_clean, ids_params, ref, run
from pmodel_derive import _frame as F
from pmodel_derive import tasks


def _rows(out: Path, name: str, sub: str) -> list[dict]:
    d = Path(out) / ref(out, "derive", name)["path"][len("<output>/") :]
    return list(F.iter_shards(d / sub))


def _setup(out: Path, tmp: Path, source: str, **kw) -> dict:
    rc, _st, log = run("pbench", "ids", ids_params(out), out, tmp / "r-ids")
    assert rc == 0, log
    return {
        "clean": fake_clean(out, source, **kw),
        "registry": ref(out, "pbench", "id-registry-v0"),
    }


def test_segments_and_judge():
    sec = "[1] 공고 없이 부과한 처분의 적법 여부(소극) [2] 가. 적극적으로 공고를 게시한 자가 면하는지 여부(적극) 나. 짧음(소극)"
    segs = tasks.segments(sec)
    assert [s[:3] for s in segs] == ["[1]", "[2]", "가. ", "나. "]
    assert [tasks.judge_polarity(s)[0] for s in segs] == [
        None,
        "too_short",
        "answer_in_prompt",
        "too_short",
    ]
    assert tasks.judge_polarity("가. 한 줄에 두 표지(적극)와 범위(소극)")[0] == "multi_marker"
    assert tasks.judge_polarity("표지가 줄 가운데(적극) 및 그 판단 기준")[0] == "no_marker"
    # 한글 음절 뒤의 「다.」는 표지가 아님(문장 끝)
    assert len(tasks.segments("이 경우 기록을 보존한다. 그 범위는 넓다(적극)")) == 1


def test_bench_train_disjoint_and_deterministic(fresh, tmp_path):
    for s in ("law", "precedent"):
        p = (
            _setup(fresh, tmp_path / s, s)
            if s == "law"
            else {"clean": fake_clean(fresh, s), "registry": ref(fresh, "pbench", "id-registry-v0")}
        )
        for c in ("bench", "train"):
            rc, st, log = run("derive", c, p, fresh, tmp_path / f"r-{c}-{s}")
            assert rc == 0, log
            assert st["cached"] == {("candidates" if c == "bench" else "training"): False}
        b = {
            (r["source_doc_id"], r["unit_key"])
            for r in _rows(fresh, f"{s}-bench-candidates", "items")
        }
        t = {
            (r["meta"]["source_doc_id"], r["meta"]["unit_key"])
            for r in _rows(fresh, f"{s}-train", "records")
        }
        assert b and t and not b & t
        rc, st, _ = run("derive", "train", p, fresh, tmp_path / f"r-again-{s}")
        assert rc == 0 and st["cached"] == {"training": True}


def test_content_id_same_in_another_root(upstream_root, tmp_path):
    cids = []
    for i in range(2):
        root = tmp_path / f"root{i}"
        shutil.copytree(upstream_root, root)
        out = root / "output"
        p = _setup(out, tmp_path / f"s{i}", "law")
        rc, st, log = run("derive", "bench", p, out, tmp_path / f"r{i}")
        assert rc == 0, log
        cids.append(ref(out, "derive", "law-bench-candidates")["content_id"])
    assert cids[0] == cids[1]


def test_train_denied_bench_allowed(fresh, tmp_path):
    rights = {k: "allow" for k in ("download", "store", "evaluate")}
    p = _setup(fresh, tmp_path, "law", rights=rights)  # train 없음 = deny
    rc, st, _ = run("derive", "train", p, fresh, tmp_path / "r-train")
    assert rc == 2 and st["error_type"] == "rights_action_denied"
    assert not (fresh / "derive").exists()
    rc, st, log = run("derive", "bench", p, fresh, tmp_path / "r-bench")
    assert rc == 0, log


def test_registry_must_match_clean(fresh, tmp_path):
    p = _setup(fresh, tmp_path, "law")
    rc, _st, log = run("pbench", "ids", ids_params(fresh, seed=5), fresh, tmp_path / "r-ids5")
    assert rc == 0, log
    regs = sorted(x.parent for x in (fresh / "pbench/id-registry-v0").glob("*/manifest.json"))
    other = next(
        d
        for d in regs
        if json.loads((d / "manifest.json").read_text())["content_id"]
        != p["registry"]["content_id"]
    )
    m = json.loads((other / "manifest.json").read_text())
    p2 = {
        **p,
        "registry": {
            "ref": "art://pbench/id-registry-v0@v2",
            "content_id": m["content_id"],
            "path": "<output>/" + other.relative_to(fresh).as_posix(),
        },
    }
    rc, st, _ = run("derive", "bench", p2, fresh, tmp_path / "r")
    assert rc == 2 and st["error_type"] == "input_invalid"
    assert any(f["item"] == "inputs.registry_same" for f in st["failures"])


def test_segment_marks_are_fourteen_letters():
    # 「등.」은 가~하 범위 안 음절이지만 열네 글자 표지가 아님 → 자르지 않음
    assert len(tasks.segments("가. 첫 쟁점의 판단 여부(적극) 등. 나머지 설명")) == 1
    assert len(tasks.segments("가. 첫 쟁점의 판단 여부(적극) 나. 둘째 쟁점의 판단 여부(소극)")) == 2


def test_distractors_of_held_out_not_in_train(fresh, tmp_path):
    p = _setup(fresh, tmp_path, "law")
    for c in ("bench", "train"):
        rc, _st, log = run("derive", c, p, fresh, tmp_path / f"r-{c}")
        assert rc == 0, log
    bench = _rows(fresh, "law-bench-candidates", "items")
    wrong = {
        (r["source_doc_id"], o["text"])
        for r in bench
        for o in r["prompt"]["options"]
        if o["text"] != r["answer"]["text"]
    }
    train = {
        (r["meta"]["source_doc_id"], r["meta"]["qa"]["answer"])
        for r in _rows(fresh, "law-train", "records")
    }
    assert wrong and not wrong & train
    d = fresh / ref(fresh, "derive", "law-train")["path"][len("<output>/") :]
    m = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert (
        m["derive.article"]["distractor_excluded"]
        == m["derive.ledger"]["dropped"]["distractor_of_held_out"]
        == len(
            wrong - {(r["source_doc_id"], r["unit_key"]) for r in bench}
        )  # 보존 항목인 오답은 held_out 으로 먼저 셈
    )
    assert (
        m["derive.polarity"] is None and "holding_polarity" not in m["derive.items"]
    )  # 법령 입력 — 극성은 돌지 않음
