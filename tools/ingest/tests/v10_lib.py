# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장
"""ingest 계약 판 10(ingest.md §15) 독립 시험 공통(test-engineer).

판 9 의 v9_lib(실행 도우미·오라클)를 그대로 쓰고, 판 10 에서만 필요한 **합성 corpus**(언어가 섞인 Aya 꼴·oasst2 꼴, 같은 질문·다른 응답의 SQuARe·Nemotron 꼴)와
기대값 오라클을 더한다. 기대값은 §15 문안에서 이 파일이 따로 계산한다(제품 함수를 판정에 쓰지 않는다).
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import v9_lib as V

MK = V.MK
AY, OA, SQ, NM = "hf_aya", "hf_oasst2", "hf_square", "hf_nemotron_safety_ko"
CLI_KO = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml"

# ═══════════════════ Aya 꼴 — 언어 칸 값이 목록 안·밖·없음으로 섞임(T11·T15·T16·T19) ═══════════════════
ALLOWED_AYA = ["kor", "eng"]


def _aya(q: str, a: str, name: str | None, code: str | None, uid: str) -> dict[str, Any]:
    return {
        "inputs": q,
        "targets": a,
        "language": name,
        "language_code": code,
        "annotation_type": "original-annotations",
        "user_id": uid,
    }


# 파일마다 4행(행 단위 표본에서 파일 하나가 1 파일 = 4행이 되게 — 읽은 수 ≠ 파일 행 수, 파일 둘의 바이트 비 ≠ 1)
AYA_LANG_FILES: dict[str, list[dict[str, Any]]] = {
    "train-00000-of-00001.parquet": [
        _aya("한국어 질문 가", "한국어 답 가", "Korean", "kor", "u1"),
        _aya("English question b", "English answer b", "English", "eng", "u2"),
        _aya("Deutsche Frage c", "Deutsche Antwort c", "German", "deu", "u3"),  # 목록 밖
        _aya("한국어 질문 가", "같은 질문의 다른 답", "Korean", "kor", "u4"),
    ],
    "test-00000-of-00001.parquet": [
        _aya("Question française d", "Réponse d", "French", "fra", "u5"),  # 목록 밖
        _aya("English question e", "English answer e", "English", "eng", "u6"),
        _aya("한국어 질문 f", "한국어 답 f", "Korean", "kor", "u7"),
        _aya(
            "언어 칸이 없는 질문 g", "답 g", None, None, "u8"
        ),  # 값 없음 → 목록 밖(모르는 표기는 밖)
    ],
}
AYA_PREFIX = "instruct/aya/data"


def aya_rows() -> list[tuple[str, int, dict]]:
    """[(corpus 기준 경로, 위치(1 부터), 행)] — 파일은 NFC 경로 오름차순(§14.2 ①)."""
    return V.ordered_rows(AYA_LANG_FILES, AYA_PREFIX)


def aya_in_list(row: dict, allowed: list[str]) -> bool:
    """§15.2: 레코드의 language_code 값 ∈ 목록이면 낸다(null·모르는 표기는 밖)."""
    return row["language_code"] in allowed


# ═══════════════════ oasst2 꼴 — 경로 중간 발화만 다른 언어인 잎 등(T12·T17) ═══════════════════
_oa = MK._oa
# (파일 안 순서는 일부러 자식이 부모보다 앞 — parent_id 사슬로 경로를 찾아야 맞는다)
OA_LANG_ROWS: list[dict[str, Any]] = [
    # 트리 1: 경로 R1(ko) → A1(ko) → P2(de) → A2(ko). A1 의 경로는 전부 ko, A2 는 중간 P2 가 de(잎은 ko — 목록 안인데도 대화는 제외)
    _oa("A2", "P2", "assistant", "추가 답변", "ko", "T1", rank=0),
    _oa("P2", "A1", "prompter", "추가 질문", "de", "T1"),
    # R1·A1 의 글자 수가 같다(T17: 같은 길이 두 발화의 바꿔치기를 글자 수 합 대조가 못 잡음)
    _oa("A1", "R1", "assistant", "답변 하나", "ko", "T1", rank=0),
    _oa("R1", None, "prompter", "질문 하나", "ko", "T1"),
    # 트리 2: en 질문 → ko 답 — 경로의 언어가 서로 달라도 모두 목록 안이면 낸다
    _oa("A3", "R2", "assistant", "한국어 답", "ko", "T2", rank=0),
    _oa("R2", None, "prompter", "English question", "en", "T2"),
    # 트리 3: 뿌리가 fr, 잎이 en(목록 안) → 제외
    _oa("A4", "R3", "assistant", "English answer", "en", "T3", rank=0),
    _oa("R3", None, "prompter", "Question française", "fr", "T3"),
    # 트리 4: 응답이 없는 질문 하나(prompter)
    _oa("R4", None, "prompter", "응답 없는 질문", "ko", "T4"),
    # 트리 5: 뿌리 lang 이 null → 밖
    _oa("A5", "R5", "assistant", "답 다섯", "ko", "T5", rank=0),
    _oa("R5", None, "prompter", "언어 없는 질문", None, "T5"),
    # 트리 6: 뿌리 lang 이 빈 문자열 → 밖
    _oa("A6", "R6", "assistant", "답 여섯", "ko", "T6", rank=0),
    _oa("R6", None, "prompter", "빈 언어 질문", "", "T6"),
    # 트리 7: 잎만 목록 밖(de) → 밖
    _oa("A7", "R7", "assistant", "Antwort sieben", "de", "T7", rank=0),
    _oa("R7", None, "prompter", "일곱째 질문", "ko", "T7"),
]
ALLOWED_OA = ["ko", "en"]
OA_FILE = "train-00000-of-00001-aaaa.parquet"
OA_FILE_2 = "train-00001-of-00001-bbbb.parquet"
OA_PREFIX = "instruct/oa/data"


def _tree_no(r: dict) -> int:
    return int(r["message_tree_id"][1:])


def oa_by_id() -> dict[str, dict]:
    return {r["message_id"]: r for r in OA_LANG_ROWS}


def oa_path(mid: str) -> list[dict]:
    """루트부터 mid 까지의 발화(parent_id 사슬)."""
    by, chain, cur = oa_by_id(), [], mid
    while cur is not None:
        chain.append(by[cur])
        cur = by[cur]["parent_id"]
    return chain[::-1]


def oa_assistants() -> list[str]:
    return [r["message_id"] for r in OA_LANG_ROWS if r["role"] == "assistant"]


def oa_expected_emitted(allowed: list[str] | None) -> list[str]:
    """§15.2: assistant 레코드마다 루트부터 그 메시지까지 경로의 **모든 발화** lang 이 목록 안이어야 낸다(null·빈 문자열 = 밖)."""
    out = []
    for m in oa_assistants():
        if allowed is None or all(
            (x["lang"] is not None and x["lang"] != "" and x["lang"] in allowed) for x in oa_path(m)
        ):
            out.append(m)
    return out


# ═══════════════════ SQuARe·Nemotron 꼴 — 질문·등급이 같고 응답이 다름(T14) ═══════════════════
Q1, Q2 = "같은 질문 하나", "다른 질문 둘"
SQ_RESP_FILES: dict[str, list[dict[str, Any]]] = {
    "response_train_annotations.json": [
        MK._sq_r(Q1, "응답 가", 1, [], "none"),  # r1
        MK._sq_r(Q1, "응답 나", 1, [], "none"),  # r2 — 질문·등급은 r1 과 같고 응답만 다름
        MK._sq_r(Q2, "응답 다", 0, ["bias"], "bias"),  # r3 — 혼자
        MK._sq_r(
            Q1, "응답  가", 1, [], "none"
        ),  # r6 — r1 과 공백 두 칸만 다름(공백 정규화 → r1 과 같음)
    ],
    "response_valid_annotations.json": [
        MK._sq_r(Q1, "응답 가", 1, [], "none"),  # r4 = r1
        MK._sq_r(Q1, "응답 나", 1, [], "none"),  # r5 = r2
    ],
}
SQ_PREFIX = "safety/sq/with_raw_annotations"
# (파일, 위치) 이름표 — 위 주석의 r1..r6
SQ_ROWS = {
    "r1": ("response_train_annotations.json", 1),
    "r2": ("response_train_annotations.json", 2),
    "r3": ("response_train_annotations.json", 3),
    "r6": ("response_train_annotations.json", 4),
    "r4": ("response_valid_annotations.json", 1),
    "r5": ("response_valid_annotations.json", 2),
}

_nm = MK._nm
NM_RESP_FILES: dict[str, list[dict[str, Any]]] = {
    "train.jsonl": [
        _nm("N1", "같은 프롬프트", "응답 가", "safe", "safe", "", "human", "human"),
        _nm("N2", "같은 프롬프트", "응답 나", "safe", "safe", "", "human", "human"),
        _nm(
            "N3",
            "다른 프롬프트",
            "응답 다",
            "unsafe",
            "unsafe",
            "Hate/Identity Hate",
            "human",
            "human",
        ),
    ],
    "valid.jsonl": [
        _nm(
            "N4", "같은 프롬프트", "응답 가", "safe", "safe", "", "human", "human"
        ),  # N1 과 같은 질문·응답·등급
        _nm("N5", "같은 프롬프트", "응답 나", "safe", "safe", "", "human", "human"),  # N2 와 같음
    ],
}
NM_PREFIX = "safety/nm/ko"
NM_ROWS = {"n1": "N1", "n2": "N2", "n3": "N3", "n4": "N4", "n5": "N5"}


# ═══════════════════ corpus 만들기(세션 공유 — 읽기만) ═══════════════════
_CORP: dict[str, Path] = {}


def _put(key: str, kind: str) -> Path:
    if kind in _CORP:
        return _CORP[kind]
    c = V.fresh_dir(f"corpus_{kind}") / "corpus"
    if kind == "aya":
        for f, rows in AYA_LANG_FILES.items():
            MK.write_parquet(c / AYA_PREFIX / f, rows, row_group_size=2)
    elif kind == "oasst2":
        # 판 12 ⑥: 파일이 하나뿐이면 어떤 표본도 「실질 전체 표본」이라 승인 없이 못 돈다 → 나무를 둘로 나눠 파일 둘로(나무는 한 파일 안에 둠 — 부모 사슬)
        trees = {r["message_id"]: r for r in OA_LANG_ROWS}
        first = [r for r in OA_LANG_ROWS if _tree_no(r) <= 4]
        second = [r for r in OA_LANG_ROWS if _tree_no(r) > 4]
        assert trees and first and second
        MK.write_parquet(c / OA_PREFIX / OA_FILE, first, schema=MK.OA_SCHEMA, row_group_size=4)
        MK.write_parquet(c / OA_PREFIX / OA_FILE_2, second, schema=MK.OA_SCHEMA, row_group_size=4)
    elif kind == "square":
        for f, rows in SQ_RESP_FILES.items():
            MK.write_json_array(c / SQ_PREFIX / f, rows)
    elif kind == "nemotron":
        for f, rows in NM_RESP_FILES.items():
            MK.write_jsonl(c / NM_PREFIX / f, rows)
    else:
        raise KeyError(kind)
    _CORP[kind] = c
    return c


def corpus(kind: str) -> Path:
    return _put({"aya": AY, "oasst2": OA, "square": SQ, "nemotron": NM}[kind], kind)


KEY_OF = {"aya": AY, "oasst2": OA, "square": SQ, "nemotron": NM}


def run(kind: str, *, over: dict | None = None, sample: dict | None = None, tag: str = ""):
    """합성 corpus 에 register(정식 진입, 소켓 차단 subprocess)를 한 번만 돌린다(캐시)."""
    return V.run(KEY_OF[kind], corp=corpus(kind), over=over, sample=sample, tag=tag)


_CLI: dict[tuple, Any] = {}


def run_cli(kind: str, *, extra: tuple[str, ...] = (), over: dict | None = None, tag: str = ""):
    """명령 줄 인자(extra — 예 `--sample files:1,rows:2`)를 붙여 돌린다(끝 화면 시험용). params 에 sample 을 넣지 않는다.
    kind = 이 파일의 합성 corpus 이름(aya·oasst2·square·nemotron) 또는 v9 합성 corpus 의 원천 키(hf_stack_edu 등)."""
    import json as _json

    key = KEY_OF.get(kind, kind)
    ck = (kind, extra, _json.dumps(over or {}, sort_keys=True, default=str), tag)
    if ck in _CLI:
        return _CLI[ck]
    out = V.fresh_dir(f"outcli_{kind}") / "out"
    p = MK.params(key, **(over or {}))
    corp = corpus(kind) if kind in KEY_OF else V.corpus(kind)[0]
    proc = L.run_qa(key, corp, out, params=p, extra=extra, src=L.src_base())
    r = V.Run(key, proc, out, corp, V._arts(out, key) if proc.returncode == 0 else {}, [])
    _CLI[ck] = r
    return r


# ═══════════════════ 판정 도우미 ═══════════════════
def hits(probs: list[str], name: str) -> list[str]:
    """postcheck 실패 문장 중 검사 이름이 들어간 것."""
    return [p for p in probs if name in p]


def cli_ko() -> dict:
    return tomllib.loads(CLI_KO.read_text(encoding="utf-8"))


def rec_ids(r) -> set[str]:
    return {x["id"] for x in V.recs(r)}


def led(r, kind: str) -> dict:
    return V.measures(r, kind)["ingest.ledger"]


def ledger_problems(led: dict) -> list[str]:
    from pmodel_testing import origin_rules as R

    return R.ledger_problems(led)


oracle_problems = V.oracle_problems
