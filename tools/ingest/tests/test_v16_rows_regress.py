# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — (1) 컨테이너 원소 행 표본 수지(N8) (2) 기존 어댑터 산출 바이트 불변(N9: `mrc016`·`news_mrc`가 151 읽기와 코드를 나눔).

N9 기준 = 판 12 를 처음 담은 커밋(test_v13_compat.BASELINE_COMMIT)의 `tools/ingest/src` 를 `git archive` 로 꺼내 같은 합성 입력을 돌린 산출. 파일 목록·바이트가 같아야 한다
(manifest·resolved_config·measures 의 판 번호·시간 칸은 대조 밖 — compare_runs 가 payload 만 본다).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v13_lib as W
import v16_data as D
import v16_lib as X
from test_v13_compat import BASELINE_COMMIT, compare_runs


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rrow") / "recipe")


# ═══════════════════ 행 표본 ═══════════════════
def test_n8_row_sample_counts_container_elements_in_each_picked_file(recipe, tmp_path):
    tl, vl = D.g(recipe, "aihub_mrc151", 0), D.g(recipe, "aihub_mrc151", 1)

    def f(tag: str) -> dict:
        return {
            "Dataset": {},
            "data": [
                D.doc151(
                    f"{tag}{n}",
                    [
                        D.para151(
                            f"{tag}{n}c",
                            f"{tag}{n} 글입니다",
                            [D.q151(f"Q{tag}{n}", 1, "무엇", "글", 0)],
                        )
                    ],
                )
                for n in range(4)
            ],
        }

    files = {
        X.fill(tl, "span_extraction"): f("a"),
        X.fill(tl, "text_entailment"): f("b"),
        X.fill(vl, "span_extraction"): f("v"),
    }
    r = X.ok(
        X.run(recipe, "aihub_mrc151", X.put(tmp_path / "corpus", files), sample="files:1,rows:2")
    )
    led = X.ledger(r)
    assert led["records_read"] == 4, (
        "TL 한 파일 × 2 + VL 한 파일 × 2 = data[] 원소 4(글로브마다 파일 1, 파일마다 행 2)"
    )
    assert len(X.recs(r)) == 4 and X.ledger(r, "raw")["files_sampled_out"] == 1
    assert len(X.by_glob(r)) == 2 and sorted(X.by_glob(r).values()) == [1, 1]


def test_n8_row_sample_on_rag_documents(recipe, tmp_path):
    g = D.g(recipe, "aihub_rag")
    files = {
        X.fill(g, "구어체", "g1", "a"): [
            D.ragdoc(f"R{n}", [D.chunk(0, f"R{n} 본문", f"R{n}", 4)]) for n in range(5)
        ],
        X.fill(g, "문어체", "g2", "b"): [
            D.ragdoc(f"W{n}", [D.chunk(0, f"W{n} 본문", f"W{n}", 4)]) for n in range(5)
        ],
    }
    r = X.ok(X.run(recipe, "aihub_rag", X.put(tmp_path / "corpus", files), sample="files:1,rows:3"))
    assert X.ledger(r)["records_read"] == 3 and len(X.recs(r)) == 12, (
        "glob 이 하나라 파일 하나, 그 파일에서 문서(최상위 배열 원소) 3개 — 청크가 아님"
    )
    assert X.ledger(r, "raw")["files_sampled_out"] == 1 and list(X.by_glob(r).values()) == [1]


# ═══════════════════ N9: 기존 어댑터 바이트 불변 ═══════════════════
@pytest.fixture(scope="module")
def baseline_src(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("baseline_b")
    p = subprocess.run(
        f"git -C {G.ROOT} archive {BASELINE_COMMIT} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/ingest/src/pmodel_ingest").is_dir():
        pytest.skip(f"기준 커밋 {BASELINE_COMMIT} 의 소스를 꺼내지 못함: {p.stderr[-200:]}")
    return base / "tools/ingest/src"


def _mrc(prefix: str, impossible_type: int, choice_type: int | None) -> dict:
    """016·017 꼴(`answers`, 표는 context 안 HTML) — 스팬·추론·Yes/No·응답불가·(다지선다)·문항 없는 문단·표 문항."""
    tab = "<table><tr><td>항목</td><td>값</td></tr><tr><td>가나</td><td>12,345</td></tr></table>"
    ctx = "첫 문단 글입니다 합계는 777 입니다."
    qas = [
        {
            "qa_type": 1,
            "question_id": f"{prefix}1",
            "question": "합계는",
            "is_impossible": False,
            "answers": {
                "text": "777",
                "answer_start": ctx.index("777"),
                "clue_start": None,
                "clue_text": None,
                "options": None,
            },
        },
        {
            "qa_type": 5,
            "question_id": f"{prefix}2",
            "question": "합계가 777 입니까",
            "is_impossible": False,
            "answers": {
                "text": "Yes",
                "answer_start": None,
                "clue_start": ctx.index("합계"),
                "clue_text": "합계는 777",
                "options": None,
            },
        },
        {
            "qa_type": impossible_type,
            "question_id": f"{prefix}3",
            "question": "작성자는",
            "is_impossible": True,
            "answers": {
                "text": "없음",
                "answer_start": 0,
                "clue_start": None,
                "clue_text": None,
                "options": None,
            },
        },
    ]
    if choice_type:
        qas.append(
            {
                "qa_type": choice_type,
                "question_id": f"{prefix}4",
                "question": "고르세요",
                "is_impossible": False,
                "answers": {
                    "text": "둘째",
                    "answer_start": 0,
                    "clue_start": None,
                    "clue_text": None,
                    "options": ["첫째", "둘째"],
                },
            }
        )
    p1 = [
        {"context_id": f"{prefix}c1", "context": ctx, "qas": qas},
        {"context_id": f"{prefix}c2", "context": "문항이 없는 문단", "qas": []},
    ]
    p3 = [
        {
            "context_id": f"{prefix}c3",
            "context": "표 문단 " + tab,
            "qas": [
                {
                    "qa_type": 3 if choice_type else 1,
                    "question_id": f"{prefix}5",
                    "question": "가나의 값은",
                    "is_impossible": False,
                    "answers": {
                        "text": "12,345",
                        "answer_start": ("표 문단 " + tab).index("12,345"),
                        "clue_start": None,
                        "clue_text": None,
                        "options": None,
                    },
                }
            ],
        }
    ]
    # 문서 한 벌 = 레코드 하나(문단이 둘 이상이면 ingest.record_document_closure 가 문서 수를 레코드 수로 세어 떨어지는 결함이 있어 이 회귀 시험은 그 길을 피함 — 별도 시험이 따로 봄)

    def el(i, ps):
        return {
            "doc_id": f"{prefix}D{i}",
            "doc_title": "제목",
            "doc_source": "기관",
            "doc_published": 20200101,
            "doc_class": {"class": "c", "code": "k"},
            "created": "2021",
            "paragraphs": ps,
        }

    return {"Dataset": {}, "data": [el(1, p1), el(3, p3)]}


@pytest.mark.parametrize(
    "key,prefix,imp,choice", [("aihub_mrc016", "S", 7, 6), ("aihub_news_mrc", "N", 7, None)]
)
def test_n9_existing_mrc_adapters_payload_bytes_equal_version_12(
    baseline_src, tmp_path, key, prefix, imp, choice
):
    p0 = W.params(key)
    corpus = tmp_path / "corpus"
    tl, vl = p0["params"]["inputs"]
    X.put(
        corpus,
        {
            X.fill(tl, "span_extraction"): _mrc(prefix + "t", imp, choice),
            X.fill(vl, "span_extraction"): _mrc(prefix + "v", imp, choice),
        },
    )
    runs = {}
    for tag, src in (("old", baseline_src), ("new", L.src_base())):
        out = tmp_path / f"out_{tag}"
        proc = L.run_qa(
            key.replace("aihub_", ""),
            corpus,
            out,
            params=W.params(key, split_index=None),
            src=src,
            approve=False,
        )
        assert proc.returncode == 0, f"{key} {tag}: {proc.stdout[-900:]}{proc.stderr[-400:]}"
        a = G.find_artifacts(out)
        stem = key.replace("_", "-")
        runs[tag] = {
            k: G.one(a, f"{stem}-{k}") for k in ("raw", "text", "qa") if f"{stem}-{k}" in a
        }
    assert set(runs["old"]) == {"raw", "text", "qa"}
    bad = compare_runs(runs["old"], runs["new"])
    assert not bad, bad
