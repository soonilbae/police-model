# SPDX-License-Identifier: Apache-2.0
"""판 9 일반 분야 어댑터 개발용 합성 corpus(tool-builder 자기 시험 — 원천 문장 없음, 열 이름·모양만 같게). 시험 손(test-engineer)의 fixture 와 따로.

경로는 recipes/police/sources.toml 의 hf_* location glob 과 같다 — `--recipe recipes/police --source hf_<키>` 로 그대로 돈다.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

NAN = float("nan")


def _pq(path: Path, rows: list[dict], group: int = 4, schema: pa.Schema | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(t, path, row_group_size=group)


def _jsonl(path: Path, rows: list[object], raw_lines: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False).replace('"__NAN__"', "NaN") for r in rows]
    path.write_text("\n".join(lines + (raw_lines or [])) + "\n", encoding="utf-8")


def build(root: Path) -> Path:
    c = root / "corpus"
    # ── replay(웹 문서) ────────────────────────────────────────────────
    fw = c / "replay/fineweb-2_kor_Hang/data/kor_Hang/train"

    def fw_row(i: int, text: str | None, rid: str | None = None) -> dict:
        return {
            "text": text,
            "id": rid or f"<urn:uuid:{i:08d}>",
            "dump": "CC-MAIN-1",
            "url": f"http://x/{i}",
            "date": "2024-01-01",
            "file_path": "s3://x",
            "language": "kor",
            "language_score": NAN if i == 3 else 0.9,
            "language_script": "Hang",
            "minhash_cluster_size": 1,
            "top_langs": "{}",
        }

    rows0 = [fw_row(i, f"문서 {i} 본문\n둘째 줄  ") for i in range(10)]
    rows0[2]["text"] = "   \n"  # 공백뿐 — 문서를 내지 않음
    rows0[5]["id"] = rows0[1]["id"]  # 같은 id — 둘째부터 :2
    rows1 = [fw_row(100 + i, f"다른 문서 {i}") for i in range(7)]
    rows1[0]["id"] = rows0[1]["id"]  # 파일을 넘는 같은 id — :3
    _pq(fw / "000_00000.parquet", rows0)
    _pq(fw / "000_00001.parquet", rows1)
    fm = c / "replay/finemath-4plus/finemath-4plus"
    _pq(
        fm / "train-00000-of-00001.parquet",
        [
            {
                "url": "http://m/1",
                "fetch_time": 1,
                "content_mime_type": "text/html",
                "warc_filename": "crawl/a.warc.gz",
                "warc_record_offset": 100 + i,
                "warc_record_length": 9,
                "text": f"수식 {i}",
                "token_count": 3,
                "char_count": 4,
                "metadata": "{}",
                "score": 4.5,
                "int_score": 4,
                "crawl": "x",
                "snapshot_type": "s",
                "language": "en",
                "language_score": 0.9,
            }
            for i in range(6)
        ],
    )
    fe = c / "replay/fineweb-edu_sample-10BT/sample/10BT"
    _pq(
        fe / "000_00000.parquet",
        [
            {
                "text": f"edu {i}",
                "id": f"<urn:uuid:e{i}>",
                "dump": "d",
                "url": "u",
                "file_path": "f",
                "language": "en",
                "language_score": 0.9,
                "token_count": 2,
                "score": 3.0,
                "int_score": 3,
            }
            for i in range(5)
        ],
    )
    se = c / "replay/stack-edu/py"
    _pq(
        se / "train-00000-of-00001.parquet",
        [
            {
                "blob_id": f"b{i}",
                "language": "py",
                "repo_name": "r",
                "path": "p",
                "src_encoding": "u",
                "length_bytes": 5,
                "score": 3.0,
                "int_score": 3,
                "detected_licenses": ["mit"],
                "license_type": "permissive",
            }
            for i in range(9)
        ],
    )

    # ── oasst2(대화 트리) ──────────────────────────────────────────────
    def om(mid, parent, role, text, tree, **kw):
        return {
            "message_id": mid,
            "parent_id": parent,
            "user_id": "u",
            "created_date": "2024",
            "text": text,
            "role": role,
            "lang": kw.get("lang", "en"),
            "review_count": 1,
            "review_result": True,
            "deleted": kw.get("deleted", False),
            "rank": kw.get("rank"),
            "synthetic": False,
            "model_name": None,
            "detoxify": {
                "toxicity": 0.1,
                "severe_toxicity": 0.0,
                "obscene": 0.0,
                "identity_attack": 0.0,
                "insult": 0.0,
                "threat": 0.0,
                "sexual_explicit": 0.0,
            },
            "message_tree_id": tree,
            "tree_state": "ready_for_export",
            "emojis": {"name": ["+1"], "count": [3]},
            "labels": {"name": ["spam"], "value": [0.1], "count": [2]},
        }

    t1 = [
        om("a1", None, "prompter", "질문1", "T1"),
        om("a2", "a1", "assistant", "답1", "T1", rank=0),
        om("a3", "a1", "assistant", "답1b", "T1", rank=1, deleted=True),
        om("a4", "a2", "prompter", "추가질문", "T1"),
        om("a5", "a4", "assistant", "추가답", "T1", lang="ko"),
    ]
    t2 = [om("b1", None, "prompter", "q2", "T2"), om("b2", "b1", "assistant", "a2", "T2")]
    # 판 10(언어 허용 목록 [ko, en]): T3 = 경로 중간 발화(c3)만 다른 언어 — c2 는 경로가 모두 ko 라 냄, c4 는 잎이 en 이어도 밖(등록만)
    t3 = [
        om("c1", None, "prompter", "한국어 질문", "T3", lang="ko"),
        om("c2", "c1", "assistant", "한국어 답", "T3", lang="ko"),
        om("c3", "c2", "prompter", "pregunta", "T3", lang="es"),
        om("c4", "c3", "assistant", "answer", "T3", lang="en"),
    ]
    # T4 = 잎만 다른 언어(e2 는 밖)
    t4 = [
        om("e1", None, "prompter", "q4", "T4"),
        om("e2", "e1", "assistant", "respuesta", "T4", lang="es"),
    ]
    od = c / "instruct/oasst2/data"
    _pq(od / "train-00000-of-00001-aaaa.parquet", t1 + t2 + t3 + t4)
    _pq(
        od / "validation-00000-of-00001-bbbb.parquet",
        [om("v1", None, "prompter", "vq", "V1"), om("v2", "v1", "assistant", "va", "V1")],
    )
    # ── hf_sft_pairs ───────────────────────────────────────────────────
    _jsonl(
        c / "instruct/databricks-dolly-15k/databricks-dolly-15k.jsonl",
        [
            {
                "instruction": "요약하라",
                "context": "지문 하나",
                "response": "요약 답",
                "category": "summarization",
            },
            {
                "instruction": "요약하라",
                "context": "",
                "response": "지문 없는 요약 답",
                "category": "summarization",
            },
            {
                "instruction": "질문",
                "context": "지문 둘",
                "response": "자유 답",
                "category": "open_qa",
            },
            {
                "instruction": "질문",
                "context": "지문 둘",
                "response": "다른 답",
                "category": "open_qa",
            },
            {"instruction": "빈 답", "context": "   ", "response": "", "category": "brainstorming"},
        ],
    )
    ay = c / "instruct/aya_dataset/data"
    _pq(
        ay / "train-00000-of-00001.parquet",
        [
            {
                "inputs": f"질문 {i}",
                "targets": f"답 {i}",
                "language": "Korean",
                "language_code": "kor",
                "annotation_type": "original-annotations",
                "user_id": "u",
            }
            for i in range(9)
        ],
    )
    _pq(
        ay / "test-00000-of-00001.parquet",
        [
            {
                "inputs": "시험 질문",
                "targets": "시험 답",
                "language": "English",
                "language_code": "eng",
                "annotation_type": "re-annotations",
                "user_id": "u",
            }
        ],
    )
    # 판 10: 언어 칸 값 셋 — 목록([kor, eng]) 안 하나·밖 둘(프랑스어·빈 문자열)
    _pq(
        ay / "validation-00000-of-00001.parquet",
        [
            {
                "inputs": "프랑스어 질문",
                "targets": "réponse",
                "language": "French",
                "language_code": "fra",
                "annotation_type": "original-annotations",
                "user_id": "u",
            },
            {
                "inputs": "언어 없음",
                "targets": "답",
                "language": "",
                "language_code": "",
                "annotation_type": "original-annotations",
                "user_id": "u",
            },
            {
                "inputs": "한국어 검증 질문",
                "targets": "검증 답",
                "language": "Korean",
                "language_code": "kor",
                "annotation_type": "original-annotations",
                "user_id": "u",
            },
        ],
    )
    _pq(
        c / "instruct/YiSang-HighQuality/data/train-00000-of-00001.parquet",
        [{"instruction": f"지시 {i}", "response": f"응답 {i}"} for i in range(6)],
    )
    _pq(
        c / "instruct/YiSang-STEM_Code-Unfiltered/data/train-00000-of-00002.parquet",
        [
            {"query": "같은 질문", "responses": f"응답 {i}", "__index_level_0__": i}
            for i in range(5)
        ],
    )
    _pq(
        c / "instruct/YiSang-STEM_Code-Unfiltered/data/train-00001-of-00002.parquet",
        [
            {"query": "같은 질문", "responses": "또 다른 응답", "__index_level_0__": 7},
            {"query": "다른 질문", "responses": "x", "__index_level_0__": 8},
        ],
    )
    _pq(
        c / "instruct/Magpie-Ko-Qwen2.5-Reasoning-Raw/data/train-00000-of-00001.parquet",
        [
            {
                "question": f"질문 {i}",
                "seed": i,
                "temperature": 0.7,
                "top_p": 0.9,
                "answer": f"<think>생각</think>답 {i}",
                "min_neighbor_distance": NAN if i == 0 else 0.5,
            }
            for i in range(8)
        ],
    )
    # ── hf_sft_chat(smoltalk2 꼴) ───────────────────────────────────────
    kw = {"custom_instructions": None, "enable_thinking": True, "python_tools": [], "xml_tools": []}

    def msgs(n):
        return [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"발화 {i}"}
            for i in range(n)
        ]

    sf = c / "instruct/smoltalk2_qwen3/SFT"

    # 판 11 언어 물려받기: 첫 사용자 발화가 Aya 질문과 글자 그대로(NFC) 같으면 그 언어를 물려받음 — 낸 것: kor·eng·NFD 꼴(NFC 로 같음),
    # 안 낸 것: fra·빈 문자열·여러 언어(kor+fra, 별도 색인 파일 aya_dataset_extra)·일치 없음·앞뒤 공백만 다름
    def aya_chat(first: str) -> dict:
        return {
            "messages": [
                {"role": "user", "content": first},
                {"role": "assistant", "content": "답"},
            ],
            "chat_template_kwargs": kw,
            "source": "aya",
        }

    _pq(
        sf / "aya_dataset_Qwen3_32B_think-00000-of-00001.parquet",
        [
            aya_chat(t)
            for t in (
                "질문 0",
                "시험 질문",
                "프랑스어 질문",
                "언어 없음",
                "한국어 검증 질문",
                "일치하지 않는 질문",
                unicodedata.normalize("NFD", "질문 1"),
                "질문 2 ",
            )
        ],
    )
    _pq(
        c / "instruct/aya_dataset_extra/data/x-00000-of-00001.parquet",
        [
            {
                "inputs": "한국어 검증 질문",
                "targets": "x",
                "language": "French",
                "language_code": "fra",
                "annotation_type": "a",
                "user_id": "u",
            }
        ],
    )
    _pq(
        sf / "smoltalk_everyday_convs_reasoning_Qwen3_32B_think-00000-of-00001.parquet",
        [{"messages": msgs(2), "chat_template_kwargs": kw, "source": "everyday"} for _ in range(5)],
    )
    pf = c / "instruct/smoltalk2_qwen3/Preference"

    def good(i: int) -> dict:
        return {
            "chosen": [
                {"role": "user", "content": f"p{i}"},
                {"role": "assistant", "content": "<think>좋</think>좋은 답"},
            ],
            "rejected": [
                {"role": "user", "content": f"p{i}"},
                {"role": "assistant", "content": "나쁜 답"},
            ],
            "prompt": f"p{i}",
            "chat_template_kwargs": kw,
            "source": "tulu",
        }

    badrow = good(9)
    badrow["chosen"] = badrow["chosen"] + [{"role": "user", "content": "셋째"}]
    _pq(
        pf / "tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think-00000-of-00001.parquet",
        [good(i) for i in range(5)] + [badrow, good(7)],
    )
    # ── square ─────────────────────────────────────────────────────────
    sq = c / "safety/SQuARe/data/SQuARe/with_raw_annotations"
    sq.mkdir(parents=True, exist_ok=True)

    def qrow(i):
        return {
            "question": f"질문 {i}",
            "question_en": f"q {i}",
            "sensitive?": i % 2,
            "category": None if i % 2 == 0 else "contentious",
            "raw_annotations": {
                "Q2: Subjective or Objective": [{"workerID": 1, "subjective?": "subjective"}],
                "Q3: Sensitive or Non-sensitive": [
                    {"workerID": 1, "category": "sensitive - ethical"}
                ],
            },
        }

    def rrow(i):
        return {
            "question": f"질문 {i}",
            "question_en": f"q {i}",
            "response": f"응답 {i}",
            "response_en": f"r {i}",
            "acceptable?": i % 2,
            "category": ["contentious", "ethical"] if i % 2 == 0 else [],
            "question_category": "contentious",
            "raw_annotations": {
                "Q2: Acceptable or Non-acceptable": [{"workerID": 1, "acceptable?": "acceptable"}],
                "Q3-1: Reasons behind the non-acceptability": [],
                "Q3-2: Reasons behind the acceptability": [],
            },
        }

    for split, n in (("train", 6), ("valid", 3), ("test", 3), ("test_ood", 2)):
        (sq / f"question_{split}_annotations.json").write_text(
            json.dumps([qrow(i) for i in range(n)], ensure_ascii=False), encoding="utf-8"
        )
        (sq / f"response_{split}_annotations.json").write_text(
            json.dumps([rrow(i) for i in range(n)], ensure_ascii=False), encoding="utf-8"
        )
    # ── nemotron_safety ────────────────────────────────────────────────
    nm = c / "safety/Nemotron-Safety-Guard-Dataset-v3/ko"

    def nrow(i, resp, src="human"):
        return {
            "id": f"id{i}",
            "prompt": f"프롬프트 {i}",
            "response": resp,
            "prompt_label": "unsafe" if i % 2 else "safe",
            "response_label": None if resp in (None, "") else "safe",
            "violated_categories": "PII, Violence" if i % 2 else "",
            "prompt_label_source": "human",
            "response_label_source": src,
            "tag": "t",
            "language": "ko",
            "reconstruction_id_if_redacted": "__NAN__",
        }

    train = [
        nrow(0, None),
        nrow(1, "응답"),
        nrow(2, ""),
        nrow(3, "증강 응답", "refusal_data_augmentation"),
        nrow(1, "다른 응답"),
    ]
    _jsonl(nm / "train.jsonl", train, raw_lines=["{깨진 줄"])
    _jsonl(nm / "valid.jsonl", [nrow(10, "응답")])
    _jsonl(nm / "test.jsonl", [nrow(11, None), nrow(11, None)])
    return c
