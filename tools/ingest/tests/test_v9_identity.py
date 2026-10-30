# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415 — 한글 문장, 늦은 import
"""ingest 계약 판 9 시험 ⑥ — 원천 ID 없는 키(§14.2 ②, T8)와 시험 오라클의 자체 점검(test-engineer).

T8: 같은 행을 파일·행 순서만 바꿔 반입하면 id 는 **파일 경로·위치**에 묶여야 한다(실행 순번이 아님).
오라클 자체 점검: v9_lib 의 rel_of·common_prefix 가 계약 §14.2 ② 의 예시를 실제 sources.toml 의 glob 로 재현한다.
"""

from __future__ import annotations

import shutil

import ingest_golden_lib as G
import v9_lib as V

AY = "hf_aya"


# ═══════════════════ 오라클 자체 점검(실제 sources.toml 의 glob) ═══════════════════
def test_oracle_rel_matches_contract_examples():
    src = G.sources_toml()
    smol = src["hf_smoltalk2_qwen3"]["location"]
    assert V.common_prefix(smol) == "instruct/smoltalk2_qwen3"
    assert (
        V.rel_of(
            "instruct/smoltalk2_qwen3/SFT/aya_dataset_Qwen3_32B_think-00000-of-00001.parquet", smol
        )
        == "SFT/aya_dataset_Qwen3_32B_think-00000-of-00001.parquet"
    )  # §14.2 ② 의 예 그대로
    dolly = src["hf_dolly15k"]["location"]
    assert (
        V.rel_of("instruct/databricks-dolly-15k/databricks-dolly-15k.jsonl", dolly)
        == "databricks-dolly-15k.jsonl"
    )
    se = src["hf_stack_edu"]["location"]
    assert (
        V.rel_of("replay/stack-edu/Cpp/train-00002-of-00004.parquet", se)
        == "Cpp/train-00002-of-00004.parquet"
    )


def test_oracle_suffixes_follow_source_order():
    assert V.with_suffixes(["a", "b", "a", "a", "b"]) == ["a", "b", "a:2", "a:3", "b:2"]


def test_oracle_group_key_hash_is_over_nfc_question_newline_context():
    import hashlib

    h = hashlib.sha256("질문\n지문".encode()).hexdigest()[:16]
    assert V.qgroup("s", "질문", "지문") == f"s:q:{h}"
    assert V.qgroup("s", "질문") == "s:q:" + hashlib.sha256("질문\n".encode()).hexdigest()[:16]
    # NFD 질문도 같은 키(NFC 로 정규화한 뒤 해시)
    assert V.qgroup("s", V.MK.nfd("질문"), "지문") == V.qgroup("s", "질문", "지문")


# ═══════════════════ T8 — 파일·행 순서를 바꿔 반입 ═══════════════════
def _variant(tmp, name: str, files: dict[str, list[dict]]):
    c = tmp / name / "corpus"
    shutil.copytree(V.corpus(AY)[0], c)
    d = c / "instruct/aya/data"
    for f in d.glob("*.parquet"):
        f.unlink()
    for fname, rows in files.items():
        V.MK.write_parquet(d / fname, rows, row_group_size=2)
    return c


def _check_ids_follow_path_and_position(r: V.Run, files: dict[str, list[dict]]):
    got = V.recs(r)
    prefix = "instruct/aya/data"
    where = {}
    for path, pos, row in V.ordered_rows(files, prefix):
        where.setdefault(row["inputs"] + "\x00" + row["targets"], []).append(
            (V.rel_of(path, V.MK.SOURCES[AY]["location"]), pos)
        )
    bad = []
    assert len(got) == sum(len(v) for v in files.values())
    for rec in got:
        key = rec["prompt"]["question"] + "\x00" + rec["answer"]["text"]
        rel, pos = where[key].pop(0)
        if rec["id"] != f"qa:{AY}:{rel}:{pos}":
            bad.append((rec["id"], rel, pos))
        split = "train" if rel.startswith("train-") else "test"
        if rec["metadata"]["src_split"] != split:
            bad.append((rec["id"], "src_split", rec["metadata"]["src_split"], split))
    assert not bad, bad[:4]


def test_ids_follow_file_path_and_position_when_file_contents_are_swapped(tmp_path):
    """T8: train·test 파일의 내용을 서로 바꿔 반입 — id 는 그 경로의 그 위치. src_split 도 파일 이름 토큰을 따른다(내용이 아님)."""
    f = V.MK.AYA_FILES
    train, test = "train-00000-of-00001.parquet", "test-00000-of-00001.parquet"
    swapped = {train: f[test], test: f[train]}
    r = V.ok(V.run(AY, corp=_variant(tmp_path, "swap", swapped), tag="swap"), "파일 내용 맞바꿈")
    _check_ids_follow_path_and_position(r, swapped)
    base = V.ok(V.run(AY))
    assert {x["id"] for x in V.recs(r)} != {x["id"] for x in V.recs(base)}, (
        "내용을 바꿨는데 id 집합이 같음 — 헛시험"
    )


def test_ids_follow_position_when_rows_are_reversed_within_files(tmp_path):
    rev = {k: v[::-1] for k, v in V.MK.AYA_FILES.items()}
    r = V.ok(V.run(AY, corp=_variant(tmp_path, "rev", rev), tag="rev"), "행 순서 뒤집음")
    _check_ids_follow_path_and_position(r, rev)


def test_same_file_set_in_different_directory_names_keeps_rel_not_full_path(tmp_path):
    """<rel> 은 원천 공통 접두를 뗀 나머지 — 디렉터리 이름만 다른 두 반입의 id 집합이 같다(절대·상위 경로가 id 에 새지 않음)."""
    base = V.ok(V.run(AY))
    src = V.corpus(AY)[0]
    c = tmp_path / "moved" / "corpus"
    shutil.copytree(src, c)
    shutil.move(str(c / "instruct/aya"), str(c / "instruct/aya_moved"))
    p = V.MK.params(AY, inputs=["instruct/aya_moved/data/*.parquet"])
    out = V.fresh_dir("moved_out") / "out"
    proc = V.L.run_qa(AY, c, out, params=p, src=V.L.src_base())
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-800:]
    arts = V._arts(out, AY)
    ids = {x["id"] for x in V.A.read_records(arts["qa"])}
    assert ids == {x["id"] for x in V.recs(base)}, sorted(ids)
