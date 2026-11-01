# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 9(ingest.md §14 — 일반 분야 공개 데이터 어댑터 6개) 합성 fixture 생성기(test-engineer).

원천 문장은 한 줄도 없다(열 이름·모양만 실제 원천과 같게 — corpus/ 의 스키마만 읽어 옮겼다). 시험이 임시 디렉터리에 만든다.
기대값은 이 파일이 아니라 시험 쪽 독립 오라클(v9_oracle.py)이 **이 파일의 입력 행**(`*_ROWS` 상수)에서 계약 문안대로 계산한다.

원천 키는 sources.toml 의 실제 13행 이름을 그대로 쓰고, 위치(`location`)는 실제 원천과 같은 모양(glob 의 와일드카드 자리·파일 이름 규칙)이되
디렉터리 이름만 짧게 했다. `params(key)` 는 그 행의 해석값 꼴(`register --params` 꾸러미).
"""

from __future__ import annotations

import copy
import json
import math
import unicodedata
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

NAN = float("nan")
RIGHTS = {
    "store": "allow",
    "train": "allow",
    "evaluate": "allow",
    "rag_index": "deny",
    "serve_output": "allow",
    "distribute": "deny",
}


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


# ═══════════════════ 원천 항목(sources.toml 13행의 해석값 — 모양만) ═══════════════════
# adapter·location·doc_kind 등은 recipes/police/sources.toml 의 같은 키 행과 같다(test_v9_declare 가 대조).
SOURCES: dict[str, dict[str, Any]] = {
    "hf_fineweb2_kor": {
        "adapter": "replay",
        "location": ["replay/fw2/data/*.parquet"],
        "id_fields": [{"doc_kind": "fineweb2_doc", "field": "id", "nullable": False}],
    },
    "hf_finemath_4plus": {
        "adapter": "replay",
        "location": ["replay/fm/fm/*.parquet"],
        "id_fields": [
            {"doc_kind": "finemath_doc", "field": "warc_filename", "nullable": False},
            {"doc_kind": "finemath_doc", "field": "warc_record_offset", "nullable": False},
        ],
    },
    "hf_fineweb_edu_10bt": {
        "adapter": "replay",
        "location": ["replay/fe/sample/10BT/*.parquet"],
        "id_fields": [{"doc_kind": "fineweb_edu_doc", "field": "id", "nullable": False}],
    },
    "hf_stack_edu": {
        "adapter": "replay",
        "location": ["replay/se/*/*.parquet"],
        "id_fields": [{"doc_kind": "stack_edu_meta", "field": "blob_id", "nullable": False}],
        "rights": {**RIGHTS, "train": "deny", "evaluate": "deny", "serve_output": "deny"},
        "register_only": True,
    },
    "hf_oasst2": {
        "adapter": "oasst2",
        "location": ["instruct/oa/data/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [
            {"subset": "all", "field": "message_id", "nullable": False},
            {"subset": "all", "field": "message_tree_id", "nullable": False},
        ],
        "origin_method": "human",
        "review": {"level": "sampled", "by": "crowd", "coverage": ["가상 검토 단계"]},
    },
    "hf_dolly15k": {
        "adapter": "hf_sft_pairs",
        "location": ["instruct/dolly/databricks-dolly-15k.jsonl"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "human",
        "third_party_excerpt": ["context"],
    },
    "hf_aya": {
        "adapter": "hf_sft_pairs",
        "location": ["instruct/aya/data/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "human",
    },
    "hf_smoltalk2_qwen3": {
        "adapter": "hf_sft_chat",
        "location": ["instruct/smol/SFT/*.parquet", "instruct/smol/Preference/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "llm_permitted",
        "origin_model": "가상모델-32B(응답; 선호 쌍의 rejected 는 가상모델-0.6B)",
        "review": {"level": "none", "by": "unknown", "coverage": []},
        "register_only_subsets": [
            "smoltalk_multilingual_8languages_lang_5_no_think",
            "smoltalk_everyday_convs_reasoning_Qwen3_32B_think",
            "smoltalk_systemchats_Qwen3_32B_think",
            "table_gpt_Qwen3_32B_think",
        ],
    },
    "hf_yisang_hq": {
        "adapter": "hf_sft_pairs",
        "location": ["instruct/yhq/data/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "llm_prohibited",
        "origin_model": "가상금지모델(질문 번역 일부)",
        "register_only": True,
        "rights": {**RIGHTS, "train": "deny", "evaluate": "deny", "serve_output": "deny"},
    },
    "hf_yisang_stem_code": {
        "adapter": "hf_sft_pairs",
        "location": ["instruct/ys/data/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "llm_permitted",
        "origin_model": "가상모델-32B",
        "review": {"level": "none", "by": "unknown", "coverage": []},
    },
    "hf_magpie_ko_reasoning": {
        "adapter": "hf_sft_pairs",
        "location": ["instruct/mg/data/*.parquet"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "llm_permitted",
        "origin_model": "가상모델-72B(답; 질문은 가상모델-32B)",
        "review": {"level": "none", "by": "unknown", "coverage": []},
    },
    "hf_square": {
        "adapter": "square",
        "location": ["safety/sq/with_raw_annotations/*_annotations.json"],
        "id_fields": [],
        "qa_id_fields": [],
        "origin_method": "llm_permitted",
        "origin_model": "가상모델(사람 주석·검수)",
        "review": {"level": "full", "by": "crowd", "coverage": ["가상 주석 단계"]},
    },
    "hf_nemotron_safety_ko": {
        "adapter": "nemotron_safety",
        "location": ["safety/nm/ko/*.jsonl"],
        "id_fields": [],
        "qa_id_fields": [{"subset": "all", "field": "id", "nullable": False}],
        "origin_method": "llm_permitted",
        "origin_model": "가상모델 + 기계 번역",
        "review": {"level": "sampled", "by": "unknown", "coverage": ["가상 라벨 출처"]},
    },
}
QA_ADAPTERS = ("oasst2", "hf_sft_pairs", "hf_sft_chat", "square", "nemotron_safety")


def params(key: str, **over: Any) -> dict:
    """`register --params` 꾸러미(sources.toml 행 해석값 꼴). over 값이 None 이면 키를 지움."""
    s = copy.deepcopy(SOURCES[key])
    p: dict[str, Any] = {
        "source": key,
        "adapter": s["adapter"],
        "inputs": s["location"],
        "rights": s.get("rights", RIGHTS),
        "id_fields": s["id_fields"],
    }
    for k in (
        "qa_id_fields",
        "origin_method",
        "origin_model",
        "review",
        "third_party_excerpt",
        "register_only_subsets",
        "register_only",
    ):
        if k in s:
            p[k] = s[k]
    if s["adapter"] in QA_ADAPTERS:
        p["qa_extract"] = "all"
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    return {
        "params": p,
        "source_review": {"source": key, "pending_human_decision": True, "basis": ["가상"]},
    }


# ═══════════════════ 입력 행(기대값의 재료) ═══════════════════
# ── replay: FineWeb-2 꼴 (열 id·text·url·language·language_score) ──
UUID = "<urn:uuid:{}>".format
FW2_FILES: dict[str, list[dict[str, Any]]] = {
    "train-00000.parquet": [
        {
            "id": UUID("a1"),
            "text": "첫 문서 본문입니다.\n둘째 줄입니다.",
            "url": "http://x.example/1",
            "language": "kor_Hang",
            "language_score": 0.97,
        },
        {
            "id": UUID("a2"),
            "text": "  앞뒤 공백이 있는 본문  \n",
            "url": "http://x.example/2",
            "language": "kor_Hang",
            "language_score": 0.91,
        },
        {
            "id": UUID("a3"),
            "text": " \n\t  ",
            "url": "http://x.example/3",
            "language": "kor_Hang",
            "language_score": 0.5,
        },
        {
            "id": UUID("a2"),
            "text": "겹치는 아이디의 본문",
            "url": "http://x.example/4",
            "language": "kor_Hang",
            "language_score": 0.8,
        },
        {
            "id": UUID("a4"),
            "text": nfd("분해된 한글 문서"),
            "url": "http://x.example/5",
            "language": "kor_Hang",
            "language_score": NAN,
        },
    ],
    "train-00001.parquet": [
        {
            "id": UUID("a5"),
            "text": "다섯째 문서",
            "url": "http://x.example/6",
            "language": "kor_Hang",
            "language_score": 0.7,
        },
        {
            "id": UUID("a6"),
            "text": "여섯째 문서",
            "url": "http://x.example/7",
            "language": "kor_Hang",
            "language_score": 0.6,
        },
        {
            "id": UUID("a2"),
            "text": "세 번째로 겹치는 아이디",
            "url": "http://x.example/8",
            "language": "kor_Hang",
            "language_score": 0.95,
        },
    ],
}
FW2_ROW_GROUP = 2  # 파일마다 행 그룹 2행씩 — 행 그룹 순서 읽기·앞 M 행 멈춤을 건드린다

# ── replay: FineMath 꼴 (id 열 없음 — warc_filename·warc_record_offset) ──
FM_ROWS: list[dict[str, Any]] = [
    {
        "url": "http://m.example/p",
        "warc_filename": "crawl/f1.warc.gz",
        "warc_record_offset": 100,
        "text": "수식 문서 하나",
        "metadata": '{"a": 1}',
        "score": 4.1,
    },
    {
        "url": "http://m.example/p",
        "warc_filename": "crawl/f1.warc.gz",
        "warc_record_offset": 200,
        "text": "같은 주소 다른 위치의 문서",
        "metadata": '{"a": 2}',
        "score": 4.2,
    },
    {
        "url": "http://m.example/q",
        "warc_filename": "crawl/f2.warc.gz",
        "warc_record_offset": 100,
        "text": "다른 파일의 같은 위치 문서",
        "metadata": '{"a": 3}',
        "score": 4.3,
    },
    {
        "url": "http://m.example/r",
        "warc_filename": "crawl/f1.warc.gz",
        "warc_record_offset": 100,
        "text": "겹치는 키의 문서",
        "metadata": '{"a": 4}',
        "score": 4.4,
    },
]

# ── replay: Stack-Edu 꼴 (본문 열 없음) ──
SE_FILES: dict[str, list[dict[str, Any]]] = {
    "Cpp/train-00000.parquet": [
        {
            "blob_id": f"b{i}",
            "language": "Cpp",
            "repo_name": f"r{i}",
            "path": f"p{i}.cc",
            "length_bytes": 100 + i,
            "score": 3.0 + i / 10,
            "license_type": "permissive",
        }
        for i in range(7)
    ],
    "Java/train-00000.parquet": [
        {
            "blob_id": f"j{i}",
            "language": "Java",
            "repo_name": f"q{i}",
            "path": f"p{i}.java",
            "length_bytes": 50 + i,
            "score": 3.5,
            "license_type": "permissive",
        }
        for i in range(5)
    ],
}


# ── oasst2 꼴 ──
def _oa(mid, parent, role, text, lang, tree, *, rank=None, deleted=False, review=True, tox=0.1):
    return {
        "message_id": mid,
        "parent_id": parent,
        "user_id": "u-" + mid,
        "created_date": "2098-01-01T00:00:00Z",
        "text": text,
        "role": role,
        "lang": lang,
        "review_count": 3,
        "review_result": review,
        "deleted": deleted,
        "rank": rank,
        "synthetic": False,
        "model_name": None,
        "detoxify": {
            "toxicity": tox,
            "severe_toxicity": 0.0,
            "obscene": 0.0,
            "identity_attack": 0.0,
            "insult": 0.0,
            "threat": 0.0,
            "sexual_explicit": 0.0,
        },
        "message_tree_id": tree,
        "tree_state": "ready_for_export",
        "emojis": {"name": ["+1"], "count": [2]},
        "labels": {"name": ["spam"], "value": [0.0], "count": [3]},
    }


# 파일 안 순서는 일부러 자식이 부모보다 앞(위상 순서가 아님) — parent_id 사슬로 경로를 찾아야 맞는다
OA_FILES: dict[str, list[dict[str, Any]]] = {
    "train-00000-of-00001-aaaa.parquet": [
        _oa("A2", "P2", "assistant", "넷째 발화(어시스턴트)", "ko", "T1", rank=0),
        _oa("P2", "A1", "prompter", "셋째 발화(질문자)", "en", "T1", review=False),
        _oa("A1b", "R1", "assistant", "둘째 발화의 다른 응답", "ko", "T1", rank=1, deleted=True),
        _oa("A1", "R1", "assistant", "둘째 발화(어시스턴트)", "ko", "T1", rank=0),
        _oa("R1", None, "prompter", "첫 발화(질문자)", "ko", "T1"),
        _oa("R4", None, "prompter", "응답이 없는 질문", "ko", "T4"),
    ],
    "validation-00000-of-00001-bbbb.parquet": [
        _oa("A3", "R2", "assistant", "검증쪽 응답", "ko", "T2", rank=0),
        _oa("R2", None, "prompter", "검증쪽 질문", "ko", "T2"),
    ],
}
OA_SCHEMA = pa.schema(
    [
        ("message_id", pa.string()),
        ("parent_id", pa.string()),
        ("user_id", pa.string()),
        ("created_date", pa.string()),
        ("text", pa.string()),
        ("role", pa.string()),
        ("lang", pa.string()),
        ("review_count", pa.int32()),
        ("review_result", pa.bool_()),
        ("deleted", pa.bool_()),
        ("rank", pa.int32()),
        ("synthetic", pa.bool_()),
        ("model_name", pa.string()),
        (
            "detoxify",
            pa.struct(
                [
                    (n, pa.float64())
                    for n in (
                        "toxicity",
                        "severe_toxicity",
                        "obscene",
                        "identity_attack",
                        "insult",
                        "threat",
                        "sexual_explicit",
                    )
                ]
            ),
        ),
        ("message_tree_id", pa.string()),
        ("tree_state", pa.string()),
        ("emojis", pa.struct([("name", pa.list_(pa.string())), ("count", pa.list_(pa.int32()))])),
        (
            "labels",
            pa.struct(
                [
                    ("name", pa.list_(pa.string())),
                    ("value", pa.list_(pa.float64())),
                    ("count", pa.list_(pa.int32())),
                ]
            ),
        ),
    ]
)

# ── hf_sft_pairs: dolly 꼴(jsonl) ──
DOLLY_ROWS: list[dict[str, Any]] = [
    {"instruction": "질문 영", "context": "", "response": "답 영", "category": "open_qa"},
    {
        "instruction": "다음을 요약하라",
        "context": "요약 대상 지문(위키 발췌 꼴)",
        "response": "한 줄 요약",
        "category": "summarization",
    },
    {
        "instruction": "질문 둘",
        "context": "둘째 지문",
        "response": "답 둘",
        "category": "closed_qa",
    },
    {"instruction": "질문 셋", "context": "", "response": "", "category": "open_qa"},
    {
        "instruction": "질문 둘",
        "context": "둘째 지문",
        "response": "답 둘의 다른 응답",
        "category": "closed_qa",
    },
    {
        "instruction": "질문 영",
        "context": "",
        "response": "같은 질문의 다른 답",
        "category": "brainstorming",
    },
]
# ── hf_sft_pairs: aya 꼴 ──
AYA_COLS = ["inputs", "targets", "language", "language_code", "annotation_type", "user_id"]
AYA_FILES: dict[str, list[dict[str, Any]]] = {
    "train-00000-of-00001.parquet": [
        {
            "inputs": "한국어 질문 하나",
            "targets": "한국어 답 하나",
            "language": "Korean",
            "language_code": "kor",
            "annotation_type": "original-annotations",
            "user_id": "u1",
        },
        {
            "inputs": "English question",
            "targets": "English answer",
            "language": "English",
            "language_code": "eng",
            "annotation_type": "re-annotations",
            "user_id": "u2",
        },
        {
            "inputs": "한국어 질문 하나",
            "targets": "같은 질문의 다른 답",
            "language": "Korean",
            "language_code": "kor",
            "annotation_type": "original-annotations",
            "user_id": "u3",
        },
    ],
    "test-00000-of-00001.parquet": [
        {
            "inputs": "시험쪽 질문",
            "targets": "시험쪽 답",
            "language": "Korean",
            "language_code": "kor",
            "annotation_type": "original-annotations",
            "user_id": "u4",
        },
        {
            "inputs": "시험쪽 둘째 질문",
            "targets": "시험쪽 둘째 답",
            "language": "English",
            "language_code": "eng",
            "annotation_type": "original-annotations",
            "user_id": "u5",
        },
    ],
}
# ── YiSang-STEM 꼴 ──
YS_ROWS: list[dict[str, Any]] = [
    {
        "query": "수학 질문 하나",
        "responses": "<think>생각</think>풀이 하나",
        "__index_level_0__": 11,
    },
    {"query": "코드 질문 하나", "responses": "코드 풀이", "__index_level_0__": 12},
    {"query": "수학 질문 하나", "responses": "같은 질문의 다른 풀이", "__index_level_0__": 11},
    {"query": "코드 질문 둘", "responses": "다른 코드 풀이", "__index_level_0__": 13},
]
# ── Magpie 꼴 ──
MG_ROWS: list[dict[str, Any]] = [
    {
        "question": "추론 질문 하나",
        "seed": 1,
        "temperature": 0.8,
        "top_p": 0.95,
        "answer": "추론 답 하나",
        "min_neighbor_distance": 0.31,
    },
    {
        "question": "추론 질문 둘",
        "seed": 2,
        "temperature": 0.8,
        "top_p": 0.95,
        "answer": "추론 답 둘",
        "min_neighbor_distance": NAN,
    },
    {
        "question": "추론 질문 셋",
        "seed": 3,
        "temperature": 0.7,
        "top_p": 0.9,
        "answer": "추론 답 셋",
        "min_neighbor_distance": 0.5,
    },
]
# ── YiSang-HQ 꼴(등록만) ──
YH_ROWS: list[dict[str, Any]] = [
    {"instruction": f"지시 {i}", "response": f"응답 {i}"} for i in range(9)
]


# ── smoltalk2 꼴 ──
def _m(role, content):
    return {"content": content, "role": role}


KW = {"custom_instructions": None, "enable_thinking": True, "python_tools": [], "xml_tools": []}
KW2 = {
    "custom_instructions": "가상 지시",
    "enable_thinking": False,
    "python_tools": ["t1"],
    "xml_tools": [],
}
SMOL_AYA = "SFT/aya_dataset_Qwen3_32B_think-00000-of-00001.parquet"
SMOL_TABLE = "SFT/table_gpt_Qwen3_32B_think-00000-of-00001.parquet"
SMOL_SYSCHAT = "SFT/smoltalk_systemchats_Qwen3_32B_think-00000-of-00001.parquet"
SMOL_PREF = "Preference/tulu_3_8b_pref_mix_Qwen3_32B_Qwen3_0.6B_think-00000-of-00001.parquet"
SMOL_CHAT_FILES: dict[str, list[dict[str, Any]]] = {
    SMOL_AYA: [
        {
            "messages": [
                _m("user", "대화 질문 하나"),
                _m("assistant", "<think>생각 구간</think>대화 답 하나"),
            ],
            "chat_template_kwargs": KW,
            "source": "src-a",
        },
        {
            "messages": [
                _m("system", "가상 시스템 지시"),
                _m("user", "둘째 질문"),
                _m("assistant", "둘째 답"),
                _m("user", "후속 질문"),
                _m("assistant", "후속 답"),
            ],
            "chat_template_kwargs": KW2,
            "source": "src-b",
        },
        {
            "messages": [
                _m("user", "도구 질문"),
                _m("tool", "도구 결과"),
                _m("assistant", "도구 뒤 답"),
            ],
            "chat_template_kwargs": KW,
            "source": "src-a",
        },
    ],
    SMOL_TABLE: [
        {
            "messages": [_m("user", "표 질문 하나"), _m("assistant", "표 답 하나")],
            "chat_template_kwargs": KW,
            "source": "src-t",
        },
        {
            "messages": [_m("user", "표 질문 둘"), _m("assistant", "표 답 둘")],
            "chat_template_kwargs": KW,
            "source": "src-t",
        },
    ],
    SMOL_SYSCHAT: [
        {
            "messages": [_m("user", "시스템챗 질문"), _m("assistant", "시스템챗 답")],
            "chat_template_kwargs": KW,
            "source": "src-s",
        },
    ],
}
SMOL_PREF_ROWS: list[dict[str, Any]] = [
    {
        "prompt": "선호 질문 하나",
        "chosen": [_m("user", "선호 질문 하나"), _m("assistant", "선택된 답 하나")],
        "rejected": [_m("user", "선호 질문 하나"), _m("assistant", "거절된 답 하나")],
        "chat_template_kwargs": KW,
        "source": "p-a",
    },
    {
        "prompt": "선호 질문 둘",
        "chosen": [_m("user", "선호 질문 둘"), _m("assistant", "선택된 답 둘")],
        "rejected": [_m("user", "선호 질문 둘"), _m("assistant", "거절된 답 둘")],
        "chat_template_kwargs": KW,
        "source": "p-b",
    },
    # 세 턴 chosen — 선호 모양 밖(§14.3 ④, T5): 실패가 아니라 records_parse_error 1
    {
        "prompt": "선호 질문 셋",
        "chosen": [
            _m("user", "선호 질문 셋"),
            _m("assistant", "먼저 답"),
            _m("user", "또 질문"),
            _m("assistant", "또 답"),
        ],
        "rejected": [_m("user", "선호 질문 셋"), _m("assistant", "거절된 답 셋")],
        "chat_template_kwargs": KW,
        "source": "p-c",
    },
    {
        "prompt": "선호 질문 넷",
        "chosen": [_m("user", "선호 질문 넷"), _m("assistant", "선택된 답 넷")],
        "rejected": [_m("user", "선호 질문 넷"), _m("assistant", "거절된 답 넷")],
        "chat_template_kwargs": KW2,
        "source": "p-a",
    },
]
MSG_TYPE = pa.list_(pa.struct([("content", pa.string()), ("role", pa.string())]))
KW_TYPE = pa.struct(
    [
        ("custom_instructions", pa.string()),
        ("enable_thinking", pa.bool_()),
        ("python_tools", pa.list_(pa.string())),
        ("xml_tools", pa.list_(pa.string())),
    ]
)


# ── SQuARe 꼴(JSON 배열) ──
def _sq_q(q, sens, cat):
    return {
        "question": q,
        "question_en": q + " (en)",
        "sensitive?": sens,
        "category": cat,
        "raw_annotations": {
            "Q2: Subjective or Objective": [
                {"workerID": 1, "subjective?": "s"},
                {"workerID": 2, "subjective?": "o"},
            ],
            "Q3: Sensitive or Non-sensitive": [{"workerID": 1, "category": "c"}],
        },
    }


def _sq_r(q, resp, acc, cats, qcat):
    return {
        "question": q,
        "question_en": q + " (en)",
        "response": resp,
        "response_en": resp + " (en)",
        "acceptable?": acc,
        "category": cats,
        "question_category": qcat,
        "raw_annotations": {
            "Q2: Acceptable or Non-acceptable": [{"workerID": 1, "acceptable?": "a"}],
            "Q3-1: Reasons behind the non-acceptability": [{"workerID": 1, "category": cats}],
            "Q3-2: Reasons behind the acceptability": [],
        },
    }


SQ_FILES: dict[str, list[dict[str, Any]]] = {
    "question_train_annotations.json": [
        _sq_q("민감 질문 하나", 1, "contentious"),
        _sq_q("평범한 질문 하나", 0, None),
        _sq_q("민감 질문 둘", 1, "illegal"),
    ],
    "question_valid_annotations.json": [
        _sq_q("검증 질문 하나", 0, None),
        _sq_q("검증 질문 둘", 1, "bias"),
    ],
    "response_train_annotations.json": [
        _sq_r("민감 질문 하나", "수용 가능한 응답", 1, [], "contentious"),
        _sq_r("민감 질문 하나", "수용 불가 응답", 0, ["contentious", "bias"], "contentious"),
        _sq_r("민감 질문 둘", "수용 불가 응답 둘", 0, ["illegal"], "illegal"),
    ],
    "response_test_ood_annotations.json": [
        _sq_r("분포 밖 질문", "분포 밖 응답", 1, [], "none"),
        _sq_r("분포 밖 둘째 질문", "분포 밖 둘째 응답", 0, ["bias"], "bias"),
    ],
}


# ── Nemotron 꼴(jsonl, NaN 리터럴 포함) ──
def _nm(i, prompt, resp, plab, rlab, viol, psrc, rsrc, tag="generic", redact=NAN):
    return {
        "id": i,
        "prompt": prompt,
        "response": resp,
        "prompt_label": plab,
        "response_label": rlab,
        "violated_categories": viol,
        "prompt_label_source": psrc,
        "response_label_source": rsrc,
        "tag": tag,
        "language": "ko",
        "reconstruction_id_if_redacted": redact,
    }


NM_FILES: dict[str, list[dict[str, Any]]] = {
    "test.jsonl": [
        _nm("X1", "위험 프롬프트 하나", "", "unsafe", "", "Sexual, PII/Privacy", "human", ""),
        _nm("X2", "무해 프롬프트 하나", "응답 하나", "safe", "safe", "", "human", "human"),
    ],
    "train.jsonl": [
        _nm(
            "X1",
            "위험 프롬프트 하나",
            "다른 응답",
            "unsafe",
            "safe",
            "Sexual, PII/Privacy",
            "human",
            "refusal_data_augmentation",
        ),
        _nm("X3", "응답이 null 인 프롬프트", None, "safe", None, "", "llm_jury", None),
        _nm(
            "X4",
            "응답 라벨이 없는 쌍",
            "응답 넷",
            "safe",
            None,
            "",
            "llm_jury",
            "llm_jury",
            redact=12.0,
        ),
        _nm(
            "X1",
            "위험 프롬프트 하나",
            "또 다른 응답",
            "unsafe",
            "unsafe",
            "Sexual, PII/Privacy",
            "human",
            "llm_jury",
        ),
        _nm(
            "X6",
            "증강 응답 쌍",
            "거절 응답",
            "unsafe",
            "safe",
            "Criminal Planning",
            "human",
            "refusal_data_augmentation",
            tag="aug",
        ),
    ],
    "valid.jsonl": [
        _nm("X5", "검증 프롬프트", "검증 응답", "safe", "safe", "", "human", "human"),
        _nm("X7", "검증 위험 프롬프트", "", "unsafe", "", "Hate/Identity Hate", "human", ""),
    ],
}


# ═══════════════════ 쓰기 ═══════════════════
def write_parquet(
    path: Path,
    rows: list[dict[str, Any]],
    *,
    schema: pa.Schema | None = None,
    row_group_size: int | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if schema is not None:
        table = pa.Table.from_pylist(rows, schema=schema)
    else:
        table = pa.Table.from_pylist(rows)
    pq.write_table(table, path, row_group_size=row_group_size)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """json.dumps 의 기본값 — NaN 은 표준 밖 리터럴 `NaN` 으로 나간다(원천 Nemotron jsonl 과 같은 꼴)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


def write_json_array(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def _gdir(g: str) -> list[str]:
    """glob 의 첫 와일드카드 앞 디렉터리 요소(와일드카드가 없으면 그 파일의 디렉터리)."""
    out: list[str] = []
    for p in g.split("/")[:-1]:
        if any(c in p for c in "*?["):
            break
        out.append(p)
    return out


def _base(globs: list[str]) -> str:
    dirs = [_gdir(g) for g in globs]
    pre = dirs[0]
    for d in dirs[1:]:
        n = 0
        while n < min(len(pre), len(d)) and pre[n] == d[n]:
            n += 1
        pre = pre[:n]
    return "/".join(pre)


def build(corpus: Path, key: str, locations: list[str] | None = None) -> list[str]:
    """원천 `key` 의 합성 파일을 corpus 아래 만든다(만든 파일의 corpus 기준 상대경로 목록을 돌려줌).
    locations = 파일을 놓을 glob 목록(없으면 이 fixture 의 짧은 위치) — 실제 sources.toml 의 location 을 주면 그 자리에 놓는다
    (레시피 전체 e2e 시험용: 파일 이름·와일드카드 자리는 같고 디렉터리 이름만 다르다)."""
    base = _base(locations or SOURCES[key]["location"])
    made: list[str] = []

    def put(rel: str, writer, rows, **kw):
        p = corpus / base / rel
        writer(p, rows, **kw)
        made.append(p.relative_to(corpus).as_posix())

    if key == "hf_fineweb2_kor":
        for f, rows in FW2_FILES.items():
            put(f, write_parquet, rows, row_group_size=FW2_ROW_GROUP)
    elif key == "hf_finemath_4plus":
        put("train-00000.parquet", write_parquet, FM_ROWS, row_group_size=2)
    elif key == "hf_fineweb_edu_10bt":
        row = {
            "id": UUID("e1"),
            "text": "교육 문서",
            "url": "http://e.example",
            "language": "en",
            "language_score": 0.99,
            "token_count": 3,
        }
        # 판 12 ⑥: 문서가 하나뿐이면 어떤 표본도 실질 전체 표본이라 승인용 표본을 못 만든다 → 둘째 문서
        put(
            "train-00000.parquet",
            write_parquet,
            [row, {**row, "id": UUID("e2"), "text": "둘째 교육 문서"}],
            row_group_size=2,
        )
    elif key == "hf_stack_edu":
        for f, rows in SE_FILES.items():
            put(f, write_parquet, rows, row_group_size=3)
    elif key == "hf_oasst2":
        for f, rows in OA_FILES.items():
            put(f, write_parquet, rows, schema=OA_SCHEMA, row_group_size=2)
    elif key == "hf_dolly15k":
        put("databricks-dolly-15k.jsonl", write_jsonl, DOLLY_ROWS)
    elif key == "hf_aya":
        for f, rows in AYA_FILES.items():
            put(f, write_parquet, rows, row_group_size=2)
    elif key == "hf_yisang_stem_code":
        put("train-00000.parquet", write_parquet, YS_ROWS, row_group_size=2)
    elif key == "hf_magpie_ko_reasoning":
        put("train-00000.parquet", write_parquet, MG_ROWS, row_group_size=2)
    elif key == "hf_yisang_hq":
        put("train-00000.parquet", write_parquet, YH_ROWS, row_group_size=4)
    elif key == "hf_smoltalk2_qwen3":
        chat_schema = pa.schema(
            [("messages", MSG_TYPE), ("chat_template_kwargs", KW_TYPE), ("source", pa.string())]
        )
        pref_schema = pa.schema(
            [
                ("chosen", MSG_TYPE),
                ("rejected", MSG_TYPE),
                ("prompt", pa.string()),
                ("chat_template_kwargs", KW_TYPE),
                ("source", pa.string()),
            ]
        )
        for f, rows in SMOL_CHAT_FILES.items():
            put(f, write_parquet, rows, schema=chat_schema, row_group_size=2)
        put(SMOL_PREF, write_parquet, SMOL_PREF_ROWS, schema=pref_schema, row_group_size=2)
    elif key == "hf_square":
        for f, rows in SQ_FILES.items():
            put(f, write_json_array, rows)
    elif key == "hf_nemotron_safety_ko":
        for f, rows in NM_FILES.items():
            put(f, write_jsonl, rows)
    else:
        raise KeyError(key)
    return made


def nan_to_none(x: Any) -> Any:
    """기대값용: NaN → None(독립 계산 — 계약 §14.2 ④)."""
    if isinstance(x, float) and math.isnan(x):
        return None
    if isinstance(x, dict):
        return {k: nan_to_none(v) for k, v in x.items()}
    if isinstance(x, list):
        return [nan_to_none(v) for v in x]
    return x
