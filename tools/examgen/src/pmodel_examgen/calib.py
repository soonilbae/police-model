# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(F·M·GC·GK·PF·C·PK·U) · 한글 문장부호
"""판정 탐지력 보정 `calibrate`(docs/tools/examgen.md §20.3 — 판 3 EJ1, 사람 결정 D2-0723 ② · 통과 문턱 D2-0737 ③).

사람 쪽 두 판정자가 이미 판독한 검수 시트 행을 정답지로, **생성 run 과 같은 두 판정**(눈 가린 판정 단계 `gen.assess` + 판정 칸 `judge`, 같은 묶음 판·같은 판정 샘플링 —
temperature 0)의 탐지력(재현율·특이도·정밀도)을 잰다. 산출(`exam_judge_calibration`)은 보정 보고뿐 — 학습 자료가 아니고 어느 단계도 consumes 하지 않는다.

닫힌 규칙(계약 §20.3):
- ① **정답지**(판정 파일에서 기계로 유도 — 따로 짓는 파일 없음): 행 **양성** = 두 판정자 모두 verdict 결함 **이고** 두 판정자의 코드가 각각 {(가)·(마)·(바)} 가운데 하나 이상 ·
  **음성** = 두 판정자 모두 통과 · 그 밖 **제외**(사유: 판정자 엇갈림 `excluded_disagree` · 둘 다 결함이나 한 판정자라도 코드가 (나)(다)(라)(사)뿐 `excluded_non_false_codes`).
  독립 풀이(solved)는 쓰지 않는다. 판정 파일의 행 집합 = 시트 행 전부(아니면 input_invalid). 판정 파일 꼴·코드 표 = trainset §22.32.1 ①② 의 사본(`parse_answer` — 사본 동기 시험).
- ② **단위·예측**: 행의 **거짓 보기 하나마다** 두 판정을 부른다 — 진술 = 시트 key 의 원 구간 글에 edit 를 적용한 글(틀 exam_item) · 생성판 key gens 의 statement(틀 exam_gen_item),
  원문 = 원 구간 글, 관련 문장 = 풀의 그 닻 이웃(없으면 빈 목록 + `anchor_not_in_pool`). 보기 「채택 안 됨」 = 생성 run 과 같은 판단 함수(§5 assess 검사 · judge 칸 코드 대조 ·
  §20.2 codes — AND). 같은 (닻, 진술)은 한 번만 판정한다(행이 둘이어도 같은 요청 바이트). 행 예측 결함 = 거짓 보기 하나라도 채택 안 됨. 판정 하나씩의 결과도 따로 셈.
  판정 칸 원문 점검(true_vet)은 그 보기를 지은 생성 run 과 같게 — 생성판 key 의 judges.vet 이 있으면 켬, 규칙판(exam_item)·vet 없음은 끔(데이터로 정함 — 설계 범위 안의 결정).
- ⑤ **판정 3값**: 행을 sha256(row_id) 첫 바이트 짝·홀로 반씩 — 짝 = 고침용(tune), 홀 = 판정용(judge). `insufficient` = 판정용 반의 양성 또는 음성 < positives_min ·
  `pass` = 판정용 반 recall ≥ recall_min ∧ specificity ≥ specificity_min · `fail` = 그 밖. 처분(⑥): pass → pass · 그 밖 → 고침 횟수(묶음 판정 프롬프트 판 − EJ1 첫 판) < max_fixes 면
  fix, 아니면 hold(생성판 보류).
- 전송 결함으로 판정을 못 한 보기는 「채택 안 됨」으로 세지 않는다(재지 못함 = null) — 그 행은 혼동표 밖이고 `unjudged_rows` 로 센다.
- **판 4 = 채택 규칙 판 2 `eg-accept-2`(계약 §20.11 X3)**: 보기 판단 = 생성 run 과 같은 함수(`egaccept` — 경성 · 쉬움 표 셋 중 둘 · 기록만). 재료 A1 = 반복 0 의 눈 가린 판정 ·
  A2 = 반복 1 의 눈 가린 판정(생성 run 의 둘째 호출과 같은 call_key) · J = 반복 0 의 판정 칸(판정 결정 훅 `eg.judge_decide` 가 A1·A2 를 메모로 받아 정함). 그래서 반복이 모두 끝난 뒤
  판정 칸을 부른다(눈 가린 판정 전부 → 판정 칸 전부). 반복 1 의 판정 칸은 일치 측정만(반복 k 의 판단 = A1 반복 k · A2 반복 k+1 · J 반복 k). 고침 횟수 = 판정 프롬프트 판 차의 큰 쪽 +
  (채택 규칙 판 − 1). 예측 칸 이름은 그대로 — `assess.rejected` = A1 경성 ∨ A1·A2 모두 쉬움, `judge.rejected` = 판정 칸 경성 ∨ 쉬움(「단독 신호」), `rejected` = 판 2 판단,
  `assess.reasons` 에 표 표지(vote.a1·vote.a2·vote.a2_unread·a2.unjudged)를 남겨 `calib.report_matches` 가 예측만으로 판 2 를 다시 센다.

순수 함수(시험이 직접 부름): `parse_answer` · `defect_class_of` · `read_answer_set` · `derive_labels` · `labels_bytes` · `half_of` · `options_of` · `confusion` · `rates` ·
`wilson_low` · `decide` · `disposition` · `fix_round` · `summarize` · `no_text_problems`.
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import datetime as _dt
import hashlib
import json
import math
import re
import shutil
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import _frame as F
from . import egaccept as A
from . import egchk as C
from . import packdata as PK
from ._vendor import manifest as M
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.endpoint import (
    PAIRED_ENDPOINT_ENV,
    EndpointInfo,
    endpoint_from_env,
    paired_choice,
)
from ._vendor.pmodel_gen.errors import AuthFailure, GenError, TransportFailure
from ._vendor.pmodel_gen.fake import FakeKnobs
from ._vendor.pmodel_gen.ledger import CallLedger
from ._vendor.pmodel_gen.measures import usage_of
from ._vendor.pmodel_gen.transport import HttpEngine, ReplayEngine, ReplaySetup
from .plan import ExamUnit, sha

#: 산출 타입·역할·기본 이름·파일(계약 §20.3 ③ — calls/ 는 호출 기록·캐시 재생용, 구현 기록 「계약과 다른 곳」)
OUT_TYPE = "exam_judge_calibration"
OUT_ROLE = "calibration"
OUT_NAME = "exam-judge-calibration"
FILES = ("report.json", "labels.jsonl", "predictions.jsonl")
#: 보정 규칙 판(보고·measure 에 남음 — 정답지·반 나누기·판정 규칙을 바꾸면 올림)
CALIB_RULE = "eg-calib-1"
#: 받는 시트 틀(계약 §20.3 — 밖이면 input_invalid)
FRAMES = ("exam_item", "exam_gen_item")
LETTERS = "ABCD"
#: 판정 파일 줄 꼴(trainset §22.32.1 ② 사본 — 닫힌 키 아홉 + 선택 키 defect_class)
ANSWER_KEYS = (
    "row_id",
    "solved",
    "verdict",
    "defects",
    "basis",
    "judge",
    "model",
    "judged_at",
    "prompt_sha256",
)
ANSWER_OPTIONAL = ("defect_class",)
SOLVED = ("A", "B", "C", "D", "모름")
VERDICTS = ("통과", "결함")
#: 결함 코드 → 종류(trainset §22.32.1 ① `EX_DEFECT_CLASS_V1` 사본 — 계약 상수)
EX_DEFECT_CLASS_V1: Mapping[str, str] = {
    "가": "정답결함",
    "나": "정답결함",
    "다": "정답결함",
    "라": "정답결함",
    "마": "쉬움결함",
    "바": "쉬움결함",
    "사": "정답결함",
}
DEFECT_CODES = tuple(EX_DEFECT_CLASS_V1)
DEFECT_CLASS_VALUES = ("", "정답결함", "쉬움결함", "정답결함+쉬움결함")
#: 생성 판정이 보는 거짓 진술의 결함 코드(계약 §20.3 ①) · 코드 → by_code 칸 이름
FALSE_CODES = ("가", "마", "바")
CODE_FIELD = {"가": "ga", "마": "ma", "바": "ba"}
LABELS = ("positive", "negative", "excluded_disagree", "excluded_non_false_codes")
REVIEWERS = 2
#: EJ1 첫 판정 묶음 프롬프트 판 번호(고침 횟수 = 지금 판 − 이 값 — 계약 §20.3 ⑥. judge 첫 판은 egj-3: egj-2 는 EG2b 가 이미 씀)
CALIB_BASE_PROMPTS: Mapping[str, int] = {"gen.assess": 2, "judge": 3}
_HEX64 = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")
#: labels·predictions 의 글 칸 금지(calib.no_text) — 허용 키 표(닫힘)와 글 값 꼴
LABEL_KEYS = frozenset({"row_id", "sheet", "half", "label", "codes_a", "codes_b"})
PRED_KEYS = frozenset(
    {"row_id", "sheet", "option", "item", "true_vet", "assess", "judge", "rejected"}
)
PRED_ASSESS_KEYS = frozenset({"label", "codes", "rejected", "reasons", "unjudged"})
PRED_JUDGE_KEYS = frozenset({"answer", "label", "codes", "rejected", "outcome", "unjudged"})
#: 판정 칸 「미판정」 결과 — 최종 답 꼴을 못 읽음(c2.parse)·도구 반복 상한에 답 없음(c2.judge_incomplete). 결함도 통과도 아닌 셋째 값(EJ0 실측 D2-0748 ③)
JUDGE_UNJUDGED = ("c2.parse", "c2.judge_incomplete")
_TOKEN = re.compile(r"^[0-9A-Za-z_.:#@\-]{0,80}$")
#: 반복 값 검사(params.repeats_for_rule — 계약 §20.11 ⑥)의 회복 글
REPEATS_MSG = (
    "채택 규칙 판 2(eg-accept-2)는 반복 1 의 눈 가린 판정을 판단 재료로 씁니다 — 판정 반복(repeats)이 2 이상이어야 합니다"
    "(config examgen.judge_calibration.repeats). 값을 2 로 적은 뒤 같은 명령에 --precheck-only 를 붙여 다시 확인합니다"
)


def canon(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ───────────────────────────── 판정 파일(trainset §22.32.1 ①② 사본) ─────────────────────────────


def codes_of(defects: str) -> list[str]:
    return [x.strip() for x in defects.split(",") if x.strip()]


def defect_class_of(codes: Iterable[str]) -> str:
    """코드 → 종류 글(「」·「정답결함」·「쉬움결함」·「정답결함+쉬움결함」)."""
    kinds = {EX_DEFECT_CLASS_V1[c] for c in codes if c in EX_DEFECT_CLASS_V1}
    return "+".join(k for k in ("정답결함", "쉬움결함") if k in kinds)


def parse_answer(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """판정 파일 글 → (줄 목록, 꼴 문제). trainset examgate.parse 의 판 올림(§22.32.1 ② — 코드 일곱·선택 키 defect_class · 통과 행 basis 빈칸 허용)과 같은 판정."""
    rows: list[dict[str, str]] = []
    probs: list[str] = []
    for i, ln in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError as e:
            probs.append(f"{i}행: JSON 이 아님 — {e}")
            continue
        if not isinstance(o, dict) or not (
            set(ANSWER_KEYS) <= set(o) <= set(ANSWER_KEYS) | set(ANSWER_OPTIONAL)
        ):
            probs.append(f"{i}행: 키가 {list(ANSWER_KEYS)}(+ 선택 defect_class) 와 다름")
            continue
        if not all(isinstance(o[k], str) for k in o):
            probs.append(f"{i}행: 값이 모두 글이어야 함")
            continue
        if o["solved"] not in SOLVED:
            probs.append(f"{i}행: solved {o['solved']!r} — {list(SOLVED)} 가운데 하나")
        if o["verdict"] not in VERDICTS:
            probs.append(f"{i}행: verdict {o['verdict']!r} — {list(VERDICTS)} 가운데 하나")
        ds = codes_of(o["defects"])
        if any(x not in DEFECT_CODES for x in ds) or (o["verdict"] == "결함" and not ds):
            probs.append(
                f"{i}행: defects {o['defects']!r} — 결함이면 {list(DEFECT_CODES)} 가운데 쉼표로 이은 글"
            )
        elif "defect_class" in o:
            want = defect_class_of(ds)
            if o["defect_class"] not in DEFECT_CLASS_VALUES or o["defect_class"] != want:
                probs.append(
                    f"{i}행: defect_class {o['defect_class']!r} ≠ 코드 {o['defects']!r} 로 유도한 {want!r} — 코드를 고치거나 defect_class 를 지웁니다"
                )
        # 근거(basis)는 결함 행만 필수 · 통과 행은 빈칸 허용(계약 §20.3 ① · §20.9 ④ — trainset §22.32.1 ② 와 같은 판정). 키는 닫힌 목록 그대로 필수
        need = ("judge", "model") if o["verdict"] == "통과" else ("basis", "judge", "model")
        for k in need:
            if not o[k].strip():
                probs.append(f"{i}행: {k} 가 비었음")
        try:
            if _dt.datetime.fromisoformat(o["judged_at"]).tzinfo is None:
                probs.append(f"{i}행: judged_at 에 시간대가 없음")
        except ValueError:
            probs.append(f"{i}행: judged_at {o['judged_at']!r} 이 ISO 8601 시각이 아님")
        if not re.match(r"^[0-9a-f]{64}$", o["prompt_sha256"]):
            probs.append(f"{i}행: prompt_sha256 이 64자 소문자 16진이 아님")
        rows.append(o)
    if not rows and not probs:
        probs.append("판정 줄이 없음")
    return rows, probs


@dataclass(frozen=True)
class AnswerSet:
    """시트 하나의 판정자 둘 — `by_judge[i]` = {row_id: 줄}(판정 파일 차례 = 설정 차례), `files` = [{path, sha256, judge, model}]."""

    by_judge: tuple[Mapping[str, Mapping[str, str]], ...]
    files: tuple[Mapping[str, str], ...]


def shown_path(path: str) -> str:
    """보고에 적는 판정 파일 경로 — 상대 경로는 그대로, 저장소 안 절대 경로는 저장소 기준 상대로, 그 밖 절대 경로는 끝 두 조각만(산출에 절대경로를 남기지 않음 — 공통 §A6)."""
    fp = Path(path)
    if not fp.is_absolute():
        return path
    try:
        return fp.resolve().relative_to(F.ROOT.resolve()).as_posix()
    except ValueError:
        return "…/" + "/".join(fp.parts[-2:])


def resolve_path(path: str, cwd: Path | None = None) -> Path:
    fp = Path(path)
    return fp if fp.is_absolute() else (cwd or Path.cwd()) / fp


def read_answer_set(
    sheet_label: str,
    row_ids: Sequence[str],
    files: Sequence[Mapping[str, str]],
    *,
    cwd: Path | None = None,
) -> tuple[AnswerSet | None, list[str]]:
    """`inputs.answer_sets`(계약 §20.3 ⑧) — 시트마다 판정 파일 둘 · sha 대조 · 꼴(사본 parse) · 파일마다 판정자 하나·모델 하나 · 행 집합 = 시트 행 전부 ·
    두 판정자·두 모델이 서로 다름. 문제가 있으면 (None, [회복 글…])."""
    probs: list[str] = []
    if len(files) != REVIEWERS:
        return None, [
            f"보정 정답지 시트 {sheet_label} 의 판정 파일이 {len(files)} 개입니다 — 판정자 {REVIEWERS} 명의 파일을 config examgen.judge_calibration.answer_sets 에 적습니다"
        ]
    want = set(row_ids)
    by: list[dict[str, Mapping[str, str]]] = []
    meta: list[dict[str, str]] = []
    for f in files:
        path, want_sha = str(f["path"]), str(f["sha256"]).split(":", 1)[-1]
        try:
            raw = resolve_path(path, cwd).read_bytes()
        except OSError as e:
            probs.append(f"보정 정답지 판정 파일 {path} 를 읽지 못합니다 — {e}")
            continue
        got = sha_bytes(raw)
        if got != want_sha:
            probs.append(
                f"보정 정답지 판정 파일 {path} 의 sha256 {got[:12]} 이 config {want_sha[:12]} 와 다릅니다 — 파일이 맞다면 config examgen.judge_calibration.answer_sets 의 sha256 을 고칩니다"
            )
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            probs.append(f"보정 정답지 판정 파일 {path} 가 UTF-8 이 아닙니다 — {e}")
            continue
        rows, bad = parse_answer(text)
        if bad:
            probs.append(f"보정 정답지 판정 파일 {path} 꼴: {'; '.join(bad[:3])}")
            continue
        judges = sorted({r["judge"] for r in rows})
        models = sorted({r["model"] for r in rows})
        if len(judges) != 1 or len(models) != 1:
            probs.append(
                f"보정 정답지 판정 파일 {path} 에 판정자 {judges}·모델 {models} 가 섞였습니다 — 파일 하나 = 판정자 하나"
            )
            continue
        ids = [r["row_id"] for r in rows]
        dup = sorted(k for k, n in Counter(ids).items() if n > 1)
        if dup or set(ids) != want:
            miss, extra = sorted(want - set(ids)), sorted(set(ids) - want)
            probs.append(
                f"보정 정답지 판정 파일 {path} 의 행 집합이 시트 {sheet_label} 와 다릅니다(빠진 행 {len(miss)} · 시트에 없는 행 {len(extra)} · 겹친 행 {len(dup)}) — {(miss + extra + dup)[:3]}"
            )
            continue
        by.append({r["row_id"]: r for r in rows})
        meta.append(
            {"path": shown_path(path), "sha256": got, "judge": judges[0], "model": models[0]}
        )
    if probs:
        return None, probs
    if meta[0]["judge"] == meta[1]["judge"] or meta[0]["model"] == meta[1]["model"]:
        return None, [
            f"보정 정답지 시트 {sheet_label} 의 두 판정 파일이 판정자·모델이 서로 다르지 않습니다({meta[0]['judge']}/{meta[0]['model']} · {meta[1]['judge']}/{meta[1]['model']}) — 서로 다른 두 판정자의 파일을 적습니다"
        ]
    return AnswerSet(tuple(by), tuple(meta)), []


# ───────────────────────────── 정답지·반 나누기 ─────────────────────────────


def half_of(row_id: str) -> str:
    """sha256(row_id) 첫 바이트 짝 = 고침용 `tune` · 홀 = 판정용 `judge`(계약 §20.3 ⑤)."""
    return "tune" if hashlib.sha256(row_id.encode("utf-8")).digest()[0] % 2 == 0 else "judge"


def _ordered_codes(codes: Iterable[str]) -> list[str]:
    s = set(codes)
    return [c for c in DEFECT_CODES if c in s]


def label_of(a: Mapping[str, str], b: Mapping[str, str]) -> str:
    """두 판정자 줄 → 정답지 라벨(닫힌 규칙 ①)."""
    va, vb = a["verdict"], b["verdict"]
    if va == "통과" and vb == "통과":
        return "negative"
    if va == "결함" and vb == "결함":
        ca, cb = set(codes_of(a["defects"])), set(codes_of(b["defects"]))
        if ca & set(FALSE_CODES) and cb & set(FALSE_CODES):
            return "positive"
        return "excluded_non_false_codes"
    return "excluded_disagree"


def derive_labels(sheet: str, row_ids: Sequence[str], ans: AnswerSet) -> list[dict[str, Any]]:
    """시트 하나의 정답지 줄(row_id 순) — {row_id, sheet, half, label, codes_a[], codes_b[]}(글 칸 없음)."""
    a, b = ans.by_judge
    out = []
    for rid in sorted(row_ids):
        ra, rb = a[rid], b[rid]
        out.append(
            {
                "row_id": rid,
                "sheet": sheet,
                "half": half_of(rid),
                "label": label_of(ra, rb),
                "codes_a": _ordered_codes(codes_of(ra["defects"])),
                "codes_b": _ordered_codes(codes_of(rb["defects"])),
            }
        )
    return out


def labels_bytes(labels: Iterable[Mapping[str, Any]]) -> bytes:
    """labels.jsonl 바이트 — (sheet, row_id) 순 · 정준 JSON 한 줄씩(재유도 바이트 대조 `calib.labels_derive` 의 자)."""
    rows = sorted(labels, key=lambda x: (str(x["sheet"]), str(x["row_id"])))
    return "".join(canon(r) + "\n" for r in rows).encode("utf-8")


# ───────────────────────────── 시트 → 거짓 보기 ─────────────────────────────


def anchor_key(origin: Mapping[str, Any]) -> str:
    """풀 레코드 id 와 같은 꼴 `<doc_id>#<start>-<end>`(trainset exam_pool)."""
    return f"{origin['doc_id']}#{int(origin['start'])}-{int(origin['end'])}"


def options_of(frame: str, key: Mapping[str, Any]) -> list[dict[str, Any]]:
    """시트 key 줄 하나 → 거짓 보기 목록 [{letter, anchor_key, anchor, statement, true_vet}]. 꼴이 어긋나면 ValueError(input_invalid)."""
    origins, truths = key.get("origins") or [], key.get("truths") or []
    if len(origins) != len(truths) or len(origins) > len(LETTERS):
        raise ValueError(f"{key.get('row_id')}: origins·truths 길이가 맞지 않음")
    out: list[dict[str, Any]] = []
    for i, (o, t) in enumerate(zip(origins, truths, strict=True)):
        if t:
            continue
        text = str(o.get("text") or "")
        if frame == "exam_item":
            e = (key.get("edits") or [None] * len(origins))[i]
            if not isinstance(e, Mapping):
                raise ValueError(f"{key.get('row_id')}: 거짓 보기 {LETTERS[i]} 에 edit 가 없음")
            s = int(o["start"])
            a0, a1 = (int(x) for x in e["at"])
            if text[a0 - s : a1 - s] != e["from"]:
                raise ValueError(
                    f"{key.get('row_id')}: 거짓 보기 {LETTERS[i]} 의 edit.from 이 원 구간 글과 다름"
                )
            st = text[: a0 - s] + str(e["to"]) + text[a1 - s :]
            vet = False
        elif frame == "exam_gen_item":
            g = (key.get("gens") or [None] * len(origins))[i]
            if not isinstance(g, Mapping) or not isinstance(g.get("statement"), str):
                raise ValueError(
                    f"{key.get('row_id')}: 거짓 보기 {LETTERS[i]} 에 gens.statement 가 없음"
                )
            if str(g.get("anchor") or "") != text:
                raise ValueError(
                    f"{key.get('row_id')}: 거짓 보기 {LETTERS[i]} 의 gens.anchor 가 원 구간 글과 다름"
                )
            st = g["statement"]
            vet = ((g.get("judges") or {}).get("vet")) is not None
        else:
            raise ValueError(f"틀 {frame!r} 는 받지 않음")
        out.append(
            {
                "letter": LETTERS[i],
                "anchor_key": anchor_key(o),
                "anchor": text,
                "statement": st,
                "true_vet": vet,
            }
        )
    if not out:
        raise ValueError(f"{key.get('row_id')}: 거짓 보기가 없음")
    return out


def item_id(akey: str, statement: str, true_vet: bool) -> str:
    """판정 항목 열쇠 — 같은 (닻, 진술, 원문 점검 켬/끔)은 한 번만 판정(같은 요청 바이트)."""
    return sha(f"egcal\x1f{akey}\x1f{statement}\x1f{int(true_vet)}")[:20]


# ───────────────────────────── 셈 ─────────────────────────────


def confusion(pairs: Iterable[tuple[str, bool]]) -> dict[str, int]:
    """(정답지 라벨, 예측 결함) → 혼동표 {tp, fn, tn, fp}(양성·음성만 — 제외 라벨은 셈 밖)."""
    c = {"tp": 0, "fn": 0, "tn": 0, "fp": 0}
    for lab, pred in pairs:
        if lab == "positive":
            c["tp" if pred else "fn"] += 1
        elif lab == "negative":
            c["fp" if pred else "tn"] += 1
    return c


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 6) if b else None


def wilson_low(k: int, n: int, z: float = 1.959963984540054) -> float | None:
    """Wilson 95% 하한(재현율 구간 아래 끝). n = 0 이면 None."""
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    rad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(max(0.0, (centre - rad) / den), 6)


def rates(c: Mapping[str, int]) -> dict[str, Any]:
    pos, neg = c["tp"] + c["fn"], c["tn"] + c["fp"]
    return {
        "positives": pos,
        "negatives": neg,
        "confusion": dict(c),
        "recall": _ratio(c["tp"], pos),
        "specificity": _ratio(c["tn"], neg),
        "precision": _ratio(c["tp"], c["tp"] + c["fp"]),
        "recall_ci95_low": wilson_low(c["tp"], pos),
    }


def decide(judge_half: Mapping[str, Any], targets: Mapping[str, Any]) -> str:
    """판정 3값(계약 §20.3 ⑤) — 판정용 반 수치만 받는다(고침용 반은 인자에 없음 — I-EJ1-3)."""
    pm = int(targets["positives_min"])
    if judge_half["positives"] < pm or judge_half["negatives"] < pm:
        return "insufficient"
    r, s = judge_half["recall"], judge_half["specificity"]
    if (
        r is not None
        and s is not None
        and r >= float(targets["recall_min"])
        and s >= float(targets["specificity_min"])
    ):
        return "pass"
    return "fail"


def fix_round(prompt_ids: Mapping[str, str], accept_rule: str = A.ACCEPT_RULE) -> int:
    """고침 횟수 = 판정 묶음 프롬프트 판 번호 − EJ1 첫 판(가장 많이 올린 쪽) + (채택 규칙 판 − 1)(계약 §20.11 ⑦ — 첫 판 eg-accept-1). 프롬프트 판 번호를 못 읽으면 그 몫 0."""
    n = 0
    for cell, base in CALIB_BASE_PROMPTS.items():
        m = re.search(r"-(\d+)$", str(prompt_ids.get(cell) or ""))
        if m:
            n = max(n, int(m.group(1)) - base)
    return n + max(0, A.rule_number(accept_rule) - 1)


def disposition(verdict: str, rounds: int, max_fixes: int) -> str:
    """처분(계약 §20.3 ⑥) — pass → pass · 그 밖 → 고침 횟수 < max_fixes 면 fix(판정 묶음을 고쳐 판 올림), 아니면 hold(생성판 보류)."""
    if verdict == "pass":
        return "pass"
    return "fix" if rounds < max_fixes else "hold"


def row_predictions(
    preds: Sequence[Mapping[str, Any]],
) -> dict[tuple[str, str], dict[str, bool | None]]:
    """보기 예측 → 행 예측 {(sheet, row_id): {both, assess, judge}} — 하나라도 채택 안 됨이면 결함. 재지 못한 보기(null)가 있고 결함이 정해지지 않으면 null."""
    acc: dict[tuple[str, str], dict[str, list[bool | None]]] = defaultdict(
        lambda: {"both": [], "assess": [], "judge": []}
    )
    for p in preds:
        k = (str(p["sheet"]), str(p["row_id"]))
        acc[k]["both"].append(p["rejected"])
        acc[k]["assess"].append(p["assess"]["rejected"])
        acc[k]["judge"].append(p["judge"]["rejected"])

    def fold(vs: list[bool | None]) -> bool | None:
        if any(v is True for v in vs):
            return True
        if any(v is None for v in vs):
            return None
        return False

    return {k: {s: fold(v) for s, v in d.items()} for k, d in acc.items()}


def summarize(
    labels: Sequence[Mapping[str, Any]],
    preds: Sequence[Mapping[str, Any]],
    sources: Mapping[str, str],
    targets: Mapping[str, Any],
) -> dict[str, Any]:
    """정답지 + 보기 예측 → measure `examgen.calibration` 의 숫자(verdict·labels_sha256·anchor_not_in_pool 은 부르는 쪽이 더함). `sources` = 시트 → 원천."""
    rp = row_predictions(preds)
    by_label = Counter(str(x["label"]) for x in labels)

    def pairs(rows: Iterable[Mapping[str, Any]], step: str = "both") -> list[tuple[str, bool]]:
        out = []
        for x in rows:
            v = rp.get((str(x["sheet"]), str(x["row_id"])), {}).get(step)
            if v is not None:
                out.append((str(x["label"]), bool(v)))
        return out

    judged = [
        x for x in labels if rp.get((str(x["sheet"]), str(x["row_id"])), {}).get("both") is not None
    ]
    overall = rates(confusion(pairs(labels)))
    halves = {
        h: rates(confusion(pairs([x for x in labels if x["half"] == h]))) for h in ("tune", "judge")
    }
    by_source: dict[str, dict[str, Any]] = {}
    for src in sorted(set(sources.values())):
        r = rates(confusion(pairs([x for x in labels if sources.get(str(x["sheet"])) == src])))
        by_source[src] = {
            "recall": r["recall"],
            "specificity": r["specificity"],
            "positives": r["positives"],
            "negatives": r["negatives"],
        }
    by_sheet: dict[str, dict[str, Any]] = {}
    for sh in sorted({str(x["sheet"]) for x in labels}):
        r = rates(confusion(pairs([x for x in labels if str(x["sheet"]) == sh])))
        by_sheet[sh] = {
            "recall": r["recall"],
            "specificity": r["specificity"],
            "positives": r["positives"],
            "negatives": r["negatives"],
        }
    by_code: dict[str, Any] = {}
    for code, fld in CODE_FIELD.items():
        rows = [
            x for x in labels if x["label"] == "positive" and code in {*x["codes_a"], *x["codes_b"]}
        ]
        c = confusion(pairs(rows))
        by_code[fld] = _ratio(c["tp"], c["tp"] + c["fn"])
    per_step = {}
    for step in ("assess", "judge"):
        r = rates(confusion(pairs(labels, step)))
        per_step[step] = {
            "recall": r["recall"],
            "specificity": r["specificity"],
            "confusion": r["confusion"],
        }
    jh = halves["judge"]
    un_reason: dict[str, Counter[str]] = {"assess": Counter(), "judge": Counter()}
    un_opts = {"assess": 0, "judge": 0, "either": 0}
    for p in preds:
        a, j = p["assess"].get("unjudged"), p["judge"].get("unjudged")
        for step, v in (("assess", a), ("judge", j)):
            if v is not None:
                un_opts[step] += 1
                un_reason[step][str(v)] += 1
        un_opts["either"] += a is not None or j is not None
    unjudged = {
        "options": un_opts,
        "options_rate": _ratio(un_opts["either"], len(preds)),
        "rows": len(labels) - len(judged),
        "rows_rate": _ratio(len(labels) - len(judged), len(labels)),
        "by_reason": {k: dict(sorted(v.items())) for k, v in un_reason.items()},
    }
    return {
        "rule": CALIB_RULE,
        "rows": len(labels),
        "positives": by_label.get("positive", 0),
        "negatives": by_label.get("negative", 0),
        "excluded": {
            "disagree": by_label.get("excluded_disagree", 0),
            "non_false_codes": by_label.get("excluded_non_false_codes", 0),
        },
        "unjudged_rows": len(labels) - len(judged),
        "unjudged": unjudged,
        "confusion": overall["confusion"],
        "recall": overall["recall"],
        "specificity": overall["specificity"],
        "precision": overall["precision"],
        "recall_ci95_low": overall["recall_ci95_low"],
        "by_half": halves,
        "by_source": by_source,
        "by_sheet": by_sheet,
        "by_code": by_code,
        "per_step": per_step,
        "targets": dict(targets),
        "verdict": decide(jh, targets),
    }


def tune_misses(
    labels: Sequence[Mapping[str, Any]], preds: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """고침용 반의 오답 행 목록(계약 §20.3 ⑤ — 판정 프롬프트를 고칠 때 보는 반 · 판정용 반은 내지 않음). 행 id 만(글 없음).
    by_code = 놓친 양성 행을 그 행 판정자 코드((가)·(마)·(바) → ga·ma·ba)별로 — 프롬프트 고침 재료(EJ0 처분 D2-0750 ③)."""
    rp = row_predictions(preds)
    fn, fp = [], []
    by_code: dict[str, list[str]] = {fld: [] for fld in CODE_FIELD.values()}
    for x in labels:
        if x["half"] != "tune":
            continue
        v = rp.get((str(x["sheet"]), str(x["row_id"])), {}).get("both")
        rid = f"{x['sheet']}:{x['row_id']}"
        if x["label"] == "positive" and v is False:
            fn.append(rid)
            for code, fld in CODE_FIELD.items():
                if code in {*x["codes_a"], *x["codes_b"]}:
                    by_code[fld].append(rid)
        elif x["label"] == "negative" and v is True:
            fp.append(rid)
    return {
        "false_negative": sorted(fn),
        "false_positive": sorted(fp),
        "by_code": {k: sorted(v) for k, v in by_code.items()},
    }


def _token_ok(v: Any) -> bool:
    if isinstance(v, str):
        return bool(_TOKEN.match(v)) or v in DEFECT_CODES
    if isinstance(v, bool) or v is None or isinstance(v, int):
        return True
    if isinstance(v, list):
        return all(_token_ok(x) for x in v)
    if isinstance(v, Mapping):
        return all(isinstance(k, str) and _TOKEN.match(k) and _token_ok(x) for k, x in v.items())
    return False


def no_text_problems(
    labels: Iterable[Mapping[str, Any]], preds: Iterable[Mapping[str, Any]]
) -> list[str]:
    """`calib.no_text` — labels·predictions 에 진술·원문 글 칸이 없음: 키는 닫힌 표 안, 글 값은 짧은 기호(id·라벨·코드·검사 이름)뿐."""
    out: list[str] = []
    for i, r in enumerate(labels, 1):
        if set(r) != LABEL_KEYS or not _token_ok(r):
            out.append(f"labels {i}행: 키 {sorted(set(r) - LABEL_KEYS)} 또는 글 값이 기호가 아님")
    for i, r in enumerate(preds, 1):
        bad = set(r) != PRED_KEYS
        a, j = r.get("assess"), r.get("judge")
        bad = bad or not isinstance(a, Mapping) or set(a) != PRED_ASSESS_KEYS
        bad = bad or not isinstance(j, Mapping) or set(j) != PRED_JUDGE_KEYS
        if bad or not _token_ok(r):
            out.append(f"predictions {i}행: 키가 닫힌 표와 다르거나 글 값이 기호가 아님")
    return out[:5]


# ───────────────────────────── 실행 ─────────────────────────────


@dataclass
class Sheet:
    label: str  #: 시트 id 앞 12
    name: str
    inp: F.Input
    frame: str
    source: str
    keys: list[dict[str, Any]]


def load_sheet(inp: F.Input) -> Sheet:
    head = F.read_json(inp.dir / "sheet.json")
    keys = list(F.iter_shards(inp.dir / "key"))
    srcs = sorted({str(k.get("source")) for k in keys})
    return Sheet(
        inp.content_id.split(":")[-1][:12],
        str((inp.manifest or {}).get("name") or ""),
        inp,
        str((head or {}).get("frame") or ""),
        srcs[0] if len(srcs) == 1 else "+".join(srcs),
        keys,
    )


def answer_files_of(p: Any, sh: Sheet) -> list[Mapping[str, str]] | None:
    """config answer_sets 에서 이 시트의 판정 파일 둘 — 열쇠 = 시트 산출 이름(계약 §20.3) 또는 시트 id 앞 12."""
    sets = p.answer_sets or {}
    got = sets.get(sh.name) or sets.get(sh.label)
    return None if got is None else [{"path": f.path, "sha256": f.sha256} for f in got]


def load_inputs(p: Any, out: Path) -> tuple[list[Sheet], list[F.Input], F.Input | None]:
    sheets = [
        load_sheet(
            F.load_input(
                out,
                f"sheets[{i}]",
                r.model_dump(),
                expect_type="audit_sheet",
                consumer_is_sample=True,
            )
        )
        for i, r in enumerate(p.sheets or [])
    ]
    pools = [
        F.load_input(
            out,
            f"pools[{i}]",
            r.model_dump(),
            expect_type="exam_pool_jsonl",
            consumer_is_sample=True,
        )
        for i, r in enumerate(p.pools or [])
    ]
    reuse = (
        F.load_input(
            out,
            "calib_reuse",
            p.calib_reuse.model_dump(),
            expect_type=OUT_TYPE,
            consumer_is_sample=True,
        )
        if p.calib_reuse
        else None
    )
    return sheets, pools, reuse


def build_labels(
    p: Any, sheets: Sequence[Sheet], cwd: Path | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """시트들 → (정답지 줄, 시트 보고 줄, 문제). 문제가 있으면 정답지는 빈 목록."""
    labels: list[dict[str, Any]] = []
    info: list[dict[str, Any]] = []
    probs: list[str] = []
    for sh in sheets:
        files = answer_files_of(p, sh)
        if files is None:
            probs.append(
                f"보정 정답지에 시트 {sh.name}({sh.label}) 의 판정 파일이 없습니다 — config examgen.judge_calibration.answer_sets 에 「{sh.name}」 열쇠로 판정 파일 둘을 적습니다"
            )
            continue
        ids = [str(k["row_id"]) for k in sh.keys]
        ans, bad = read_answer_set(sh.label, ids, files, cwd=cwd)
        if ans is None:
            probs += bad
            continue
        labels += derive_labels(sh.label, ids, ans)
        info.append(
            {
                "sheet": sh.label,
                "name": sh.name,
                "content_id": sh.inp.content_id,
                "frame": sh.frame,
                "source": sh.source,
                "rows": len(ids),
                "answer_files": [dict(x) for x in ans.files],
            }
        )
    return (labels if not probs else []), info, probs


def sheet_findings(sheets: Sequence[Sheet]) -> list[F.Finding]:
    """`inputs.sheet_frames`(틀이 둘 밖이면 input_invalid) + 거짓 보기 꼴."""
    f: list[F.Finding] = []
    for sh in sheets:
        if sh.frame not in FRAMES:
            f.append(
                F.Finding(
                    "inputs.sheet_frames",
                    "input_invalid",
                    f"보정 입력 시트 {sh.name}({sh.label})의 틀 {sh.frame!r} 은 받지 않습니다(받는 틀: {', '.join(FRAMES)})",
                )
            )
            continue
        for k in sh.keys:
            try:
                options_of(sh.frame, k)
            except (ValueError, KeyError, TypeError) as e:
                f.append(
                    F.Finding(
                        "inputs.sheet_frames",
                        "input_invalid",
                        f"보정 입력 시트 {sh.name}({sh.label}): {e}",
                    )
                )
                break
    return f


def _pool_index(pools: Sequence[F.Input]) -> dict[str, Mapping[str, Any]]:
    idx: dict[str, Mapping[str, Any]] = {}
    for pl in pools:
        for r in F.iter_shards(pl.dir / "records"):
            idx.setdefault(str(r["id"]), r)
    return idx


def calib_replay_setup(d: Path, *, want_judge: bool, replayed_from: str | None) -> ReplaySetup:
    """기준 보정 산출(report.json 의 endpoint 사실)로 재생 엔진을 짓는다 — 생성 장부 재생(units.json)과 같은 뜻, 자리만 report.json."""
    try:
        rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
        ends = rep["endpoint"]
        gen = ends["gen"]
        ep = EndpointInfo(
            "replay://",
            "",
            str(gen["served_model"]),
            int(gen["max_model_len"]),
            int(rep.get("concurrency") or 8),
        )
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise GenError(
            "replay_needs_reuse",
            f"기준 보정 산출({d.name})의 report.json 에 끝점 사실이 없습니다 — {e}",
            "replay.reuse_present",
        ) from e
    jep = jeng = None
    if want_judge:
        j = ends.get("judge") or {}
        if not j.get("served_model") or j.get("max_model_len") is None:
            raise GenError(
                "replay_needs_reuse",
                f"기준 보정 산출({d.name})의 report.json 에 판정 끝점 사실이 없습니다",
                "replay.reuse_present",
            )
        jep = EndpointInfo(
            "replay://", "", str(j["served_model"]), int(j["max_model_len"]), ep.max_concurrency
        )
        jeng = ReplayEngine(j, served_model=jep.model)
    return ReplaySetup(ep, ReplayEngine(gen, served_model=ep.model), jep, jeng, replayed_from)


def calib_runtime(rt: PF.PackRuntime) -> PF.PackRuntime:
    """보정용 실행기 — 눈 가린 판정 단계의 반복 표(gc-16 `steps[].votes`)를 끈 사본. 보정은 반복을 따로 부르고(반복 k = 배정 「r<k>」 — 생성 run 의 둘째 호출과 같은 call_key)
    판단은 반복이 모두 끝난 뒤 짓는다(경성 탈락이어도 모두 부름 — 계약 §20.11 ③ 「보정은 지금처럼 모두 부름」). 요청 바이트·호출 열쇠는 그대로(반복 표는 호출 수만 바꿈)."""
    flow = copy.deepcopy(dict(rt.flow))
    gen = dict(flow.get("generate") or {})
    gen["steps"] = [{k: v for k, v in st.items() if k != "votes"} for st in gen.get("steps") or []]
    flow["generate"] = gen
    return dataclasses.replace(rt, flow=flow)


async def assess_item(rt: PF.PackRuntime, unit: ExamUnit, statement: str) -> dict[str, Any]:
    """거짓 보기 하나의 눈 가린 판정(`gen.assess` — 생성 run 과 같은 요청 바이트·같은 검사). 반환 {fields, reasons, unjudged, hard}.
    hard = 이 단계 검사 탈락(판 5 — 경성 eg.assess_false·eg.assess_elsewhere·eg.assess_codes 만 탈락을 냄 · 반복 표가 없어 eg.easy_vote 는 재지 않음) · 미판정이면 None."""
    ctx = PF._make_ctx(rt, unit)
    PF.restore_steps(ctx, {"write": statement})
    ukey = rt.unit_key(unit, ctx.assignment)
    steps = rt.flow["generate"]["steps"]
    step = next(s for s in steps if s["name"] == "assess")
    sub = await PF._run_step(rt, ctx, step, steps, ukey, last=False)
    fields = ctx.state.memo.get("fields") or {}
    reasons = [str(r) for r in sub.reasons]
    un: str | None = None
    if sub.status == "gen_failed":
        un = "transport:" + (reasons[0] if reasons else "")
    elif sub.status == "check_failed" and reasons and all(r.startswith("c1.") for r in reasons):
        un = reasons[
            0
        ]  # 엔진 내장 형식 검사(c1.form_parse·refusal·empty_form·truncated·think_leak·call_limit)만 걸림 = 답을 못 읽음
    return {
        "fields": dict(fields) if isinstance(fields, Mapping) else {},
        "reasons": reasons,
        "unjudged": un,
        "hard": None if un is not None else sub.status != "generated",
    }


async def judge_item(
    rt: PF.PackRuntime,
    unit: ExamUnit,
    statement: str,
    votes: Sequence[Mapping[str, Any] | None],
) -> dict[str, Any]:
    """거짓 보기 하나의 판정 칸(`judge` — 인용 재대조 · 판정 결정 훅 eg.judge_decide). `votes` = 눈 가린 판정 답 [A1, A2] — 생성 run 과 같이 단위 메모(`votes.assess`)로 넘겨
    훅이 같은 함수로 결과를 정한다. 반환 {answer, label, codes, outcome, unjudged, structured}."""
    ctx = PF._make_ctx(rt, unit)
    PF.restore_steps(ctx, {"write": statement})
    ctx.state.memo["votes"] = {
        "assess": [dict(v) if isinstance(v, Mapping) else None for v in votes]
    }
    ukey = rt.unit_key(unit, ctx.assignment)
    jo = await PF.judge_step(rt, ctx, statement, None, 0, ukey)
    jx = ctx.state.memo.get("judge_extra") or {}
    res = jo.result
    un: str | None = (
        "transport"
        if jo.run_status == "transport"
        else res.outcome
        if res.outcome in JUDGE_UNJUDGED
        else None
    )
    raw = ctx.state.memo.get("eg.judge_raw") or {}
    return {
        "answer": res.verdict,  # 판정 칸 답(pass|fail|null) — 칸 이름 verdict 는 spine 어휘 검사(types.toml record)에 걸려 answer
        "label": jx.get("label") if isinstance(jx.get("label"), str) else None,
        "codes": _codes_dict({"codes": jx.get("codes")}),
        "outcome": res.outcome,
        "unjudged": un,
        "structured": raw.get("structured") if un is None else None,
    }


def option_judgment(
    a1: Mapping[str, Any], a2: Mapping[str, Any], j: Mapping[str, Any]
) -> dict[str, Any]:
    """판 2 판단(계약 §20.11 ③ — egaccept 같은 함수) → 예측 한 줄의 {assess, judge, rejected}. a1·a2 = `assess_item` 결과, j = `judge_item` 결과."""
    a1_un, a2_un, j_un = a1["unjudged"], a2["unjudged"], j["unjudged"]
    va1 = None if a1_un is not None else A.ba_vote(a1["fields"])
    va2 = None if a2_un is not None else A.ba_vote(a2["fields"])
    a2_unread = None if a2_un is not None else va2 is None
    js = j.get("structured")
    vj = None if j_un is not None else A.judge_easy(js)
    j_hard = None if j_un is not None else A.judge_hard(js) is not None
    got = A.combine(
        a1_hard=a1["hard"], a2_unreadable=a2_unread, votes=[va1, va2, vj], j_hard=j_hard
    )
    tokens = (
        ([A.VOTE_A1] if va1 else [])
        + ([A.VOTE_A2] if va2 else [])
        + (["vote.a2_unread"] if a2_unread else [])
        + (["a2.unjudged"] if a2_un is not None else [])
    )
    fields = a1["fields"] or {}
    assess = {
        "label": fields.get("label") if isinstance(fields.get("label"), str) else None,
        "codes": _codes_dict(fields),
        "rejected": got["assess"],
        "reasons": [*a1["reasons"], *tokens],
        "unjudged": a1_un if a1_un is not None else (f"a2:{a2_un}" if a2_un is not None else None),
    }
    judge = {
        "answer": j["answer"],
        "label": j["label"],
        "codes": j["codes"],
        "rejected": got["judge"],
        "outcome": j["outcome"],
        "unjudged": j_un,
    }
    return {"assess": assess, "judge": judge, "rejected": got["rejected"]}


def judgment_from_pred(p: Mapping[str, Any]) -> dict[str, bool | None]:
    """예측 한 줄만으로 판 2 판단을 다시 셈(`calib.report_matches` — 자기 인증 금지): assess.reasons 의 경성 검사 이름·표 표지 · judge.outcome · judge.rejected."""
    a, j = p["assess"], p["judge"]
    rs = {str(r) for r in a.get("reasons") or []}
    a_un = a.get("unjudged")
    a1_un = a_un is not None and not str(a_un).startswith("a2:")
    a2_un = "a2.unjudged" in rs
    a1_hard = None if a1_un else bool(rs & set(A.A_HARD_CHECKS))
    va1 = None if a1_un else A.VOTE_A1 in rs
    va2 = None if a2_un else A.VOTE_A2 in rs
    a2_unread = None if a2_un else "vote.a2_unread" in rs
    j_un = j.get("unjudged") is not None
    j_hard = None if j_un else j.get("outcome") in A.J_HARD_OUTCOMES
    vj = None if j_un else (bool(j.get("rejected")) and not j_hard)
    return A.combine(a1_hard=a1_hard, a2_unreadable=a2_unread, votes=[va1, va2, vj], j_hard=j_hard)


def votes_measure(preds: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """measure `examgen.votes`(calibrate) — 반복 0 의 거짓 보기 가운데 A1 경성 통과 · 표를 다 읽은 것의 쉬움 표 분포."""
    vc: Counter[str] = Counter()
    for p in preds:
        a, j = p["assess"], p["judge"]
        rs = {str(r) for r in a.get("reasons") or []}
        if a.get("unjudged") is not None or rs & set(A.A_HARD_CHECKS) or "vote.a2_unread" in rs:
            continue
        j_un = j.get("unjudged") is not None
        j_hard = (not j_un) and j.get("outcome") in A.J_HARD_OUTCOMES
        # 판정 칸이 경성이면 쉬움 신호를 예측에서 가를 수 없음 — 세지 않음(그 보기는 판정 칸 경성으로 이미 탈락)
        vj = None if (j_un or j_hard) else bool(j.get("rejected"))
        k = A.votes_class(A.VOTE_A1 in rs, A.VOTE_A2 in rs, vj)
        if k is not None:
            vc[k] += 1
    return {k: vc.get(k, 0) for k in A.VOTES_KEYS}


def repeat_agreement(runs: Sequence[Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """같은 판정 항목을 n 번(반복 k ≥ 1 은 배정 「r<k>」 — 시드만 다름) 부른 결과의 일치(EJ0 실측 D2-0748 ④ — 결정성을 가정하지 않음).
    일치 = 보기 판단(rejected — 미판정 null 포함)이 n 번 모두 같음. n = 1 이면 일치율 null(재지 않음)."""
    n = len(runs)
    if n <= 1:
        return {
            "n": n,
            "items": len(runs[0]) if runs else 0,
            "agree_items": None,
            "agreement": None,
            "by_step": {"assess": None, "judge": None},
            "flipped_items": [],
        }
    ids = sorted(runs[0])
    flipped = []
    step_agree = {"assess": 0, "judge": 0}
    for i in ids:
        if len({repr(r[i]["rejected"]) for r in runs}) > 1:
            flipped.append(i)
        for step in ("assess", "judge"):
            step_agree[step] += len({repr(r[i][step]["rejected"]) for r in runs}) == 1
    agree = len(ids) - len(flipped)
    return {
        "n": n,
        "items": len(ids),
        "agree_items": agree,
        "agreement": _ratio(agree, len(ids)),
        "by_step": {k: _ratio(v, len(ids)) for k, v in step_agree.items()},
        "flipped_items": flipped,
    }


def _codes_dict(fields: Mapping[str, Any]) -> dict[str, bool] | None:
    got = C.codes_flagged(fields)
    return None if got is None else {k: k in got for k in C.CODE_KEYS}


def run_calibrate(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    from . import CONTRACT_VERSION, TOOL, TOOL_VERSION  # noqa: PLC0415
    from . import fakeeg as FE  # noqa: PLC0415
    from . import units as U  # noqa: PLC0415
    from .checks import MEASURE_NAMES  # noqa: PLC0415
    from .cli import GENTOOL, params_for  # noqa: PLC0415 — 순환 피함
    from .errors import ERRORS  # noqa: F401, PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415
    from .params import CACHE_IGNORE, ExamgenParams  # noqa: PLC0415

    p = ExamgenParams.model_validate(raw)
    assert p.model is not None
    if p.repeats < 2:  # precheck params.repeats_for_rule 가 먼저 막음(직접 부른 경우의 이중 안전)
        raise F.Fail("param_invalid", REPEATS_MSG, "params.repeats_for_rule")
    eng = p.engine
    sheets, pools, reuse = load_inputs(p, out)
    params = params_for(p, "calibrate", eng)
    parents = [
        {"role": f"sheets[{i}]", "content_id": s.inp.content_id} for i, s in enumerate(sheets)
    ]
    parents += [{"role": f"pools[{i}]", "content_id": x.content_id} for i, x in enumerate(pools)]
    if reuse is not None:
        parents.append({"role": "calib_reuse", "content_id": reuse.content_id})
    body = F.resolved_body(
        role=OUT_ROLE, command="calibrate", params=params, cache_ignore=CACHE_IGNORE
    )
    versions = GENTOOL.engine_versions(eng, p.harness)
    versions = {**versions, "eg_calib": CALIB_RULE, "eg_accept": A.ACCEPT_RULE}
    key = M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine=eng,
        engine_versions=versions,
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([F.SRC_DIR, PK.PACK_DIR], F.ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=p.seed,
    )
    name = str((bundle.get("outputs") or {}).get(OUT_ROLE) or OUT_NAME)
    hit = F.cached(out, key, name)
    if hit is not None:
        return {OUT_ROLE: hit.relative_to(out).as_posix(), "cached": {OUT_ROLE: True}}
    rss_read = F.peak_rss_mb()

    labels, sheet_info, probs = build_labels(p, sheets)
    if probs:
        raise F.Fail("input_invalid", "; ".join(probs[:3]), "inputs.answer_sets")
    sources = {s.label: s.source for s in sheets}
    pool = _pool_index(pools)

    # 거짓 보기 → 판정 항목(같은 닻·진술·원문 점검은 한 번)
    opts: list[dict[str, Any]] = []
    items: dict[str, tuple[ExamUnit, str, bool]] = {}
    not_in_pool: set[str] = set()
    mismatch: set[str] = set()
    for sh in sheets:
        for k in sorted(sh.keys, key=lambda x: str(x["row_id"])):
            for o in options_of(sh.frame, k):
                rec = pool.get(o["anchor_key"])
                if (
                    rec is not None
                    and str((rec.get("anchor") or {}).get("text") or "") != o["anchor"]
                ):
                    mismatch.add(o["anchor_key"])
                    rec = None
                if rec is None:
                    not_in_pool.add(o["anchor_key"])
                    rec = {
                        "id": o["anchor_key"],
                        "meta": {"source": sh.source},
                        "anchor": {"text": o["anchor"]},
                        "neighbors": [],
                    }
                iid = item_id(o["anchor_key"], o["statement"], o["true_vet"])
                if iid not in items:
                    items[iid] = (
                        ExamUnit(
                            id=o["anchor_key"],
                            sha256=sha(o["anchor"]),
                            text=o["anchor"],
                            rec=rec,
                            stratum=sh.source,
                        ),
                        o["statement"],
                        o["true_vet"],
                    )
                opts.append(
                    {
                        "sheet": sh.label,
                        "row_id": str(k["row_id"]),
                        "option": o["letter"],
                        "item": iid,
                        "true_vet": o["true_vet"],
                    }
                )

    # 끝점·장부(생성 run 과 같은 짜임 — gencli.run_generate)
    pc = paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
    replay = None
    if eng == "replay":
        assert reuse is not None  # precheck replay.reuse_present 가 보장
        replay = calib_replay_setup(
            reuse.dir, want_judge=pc is not None, replayed_from=reuse.content_id
        )
    endpoint = (
        replay.endpoint
        if replay is not None
        else endpoint_from_env()
        if eng == "openai_http"
        else EndpointInfo("fake://", "FAKE_KEY", "fake-model", 32768, 4)
    )
    engine = (
        replay.engine
        if replay is not None
        else FE.ExamgenFakeEngine(FakeKnobs.from_env(), served_model=endpoint.model)
        if eng == "fake"
        else HttpEngine(endpoint, http_retries=p.http_retries)
    )
    reuse_calls = GK.read_calls(reuse.dir) if reuse is not None else {}
    partial = out / "_partial" / key.split(":", 1)[-1] / "calls"
    ledger = CallLedger(
        engine,
        tool=TOOL,
        base_seed=p.seed,
        served_model=endpoint.model,
        model_name=p.model.name,
        partial_dir=partial,
        reuse_calls=reuse_calls,
        abort_after=p.abort_after_consecutive_failures,
    )
    jengine = None
    jendpoint = None
    jledger = None
    if pc is not None:
        jname, jspec = pc
        jendpoint = (
            replay.judge_endpoint
            if replay is not None
            else endpoint_from_env(var=PAIRED_ENDPOINT_ENV)
            if eng == "openai_http"
            else EndpointInfo("fake://", "FAKE_KEY", f"fake-judge-{jname}", 32768, 4)
        )
        assert jendpoint is not None
        jengine = (
            replay.judge_engine
            if replay is not None
            else FE.ExamgenFakeEngine(FakeKnobs.from_env(), served_model=jendpoint.model)
            if eng == "fake"
            else HttpEngine(jendpoint, http_retries=p.http_retries)
        )
        jledger = CallLedger(
            jengine,
            tool=TOOL,
            base_seed=p.seed,
            served_model=jendpoint.model,
            model_name=jname,
            partial_dir=partial,
            reuse_calls=reuse_calls,
            abort_after=p.abort_after_consecutive_failures,
        )

    def make_rt(true_vet: bool) -> tuple[Any, PF.PackRuntime]:
        q = p.model_copy(update={"true_vet": true_vet})
        env = U.RunEnv(q, ledger, set(), endpoint.max_len)
        if jledger is not None:
            env.judge_ledger, env.judge_spec, env.judge_name = jledger, pc[1], pc[0]  # type: ignore[index]
        return env, calib_runtime(U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine))

    env0, rt0 = make_rt(False)
    env1, rt1 = make_rt(True)
    conc = getattr(p, "concurrency", None) or endpoint.max_concurrency
    facts_box: dict[str, Any] = {}

    async def main() -> dict[str, dict[str, Any]]:
        try:
            facts_box["gen"] = await _probe(env0, engine, endpoint, p, eng, "gen")
            if jengine is not None and jendpoint is not None:
                facts_box["judge"] = await _probe(env0, jengine, jendpoint, p, eng, "judge")
            sem = asyncio.Semaphore(max(1, int(conc)))

            def unit_of(k: int, iid: str) -> tuple[ExamUnit, str, bool]:
                u, st, tv = items[iid]
                if k:  # 반복 k ≥ 1 — 배정 글 「r<k>」 만 달라 호출 시드가 다름(같은 요청 글 · 새 호출 = 생성 run 의 둘째 눈 가린 판정과 같은 call_key). 반복 0 = 생성 run 과 같은 요청 바이트
                    u = dataclasses.replace(u, assignment=f"r{k}")
                return u, st, tv

            async def one_a(k: int, iid: str) -> tuple[int, str, dict[str, Any]]:
                u, st, tv = unit_of(k, iid)
                async with sem:
                    return k, iid, await assess_item(rt1 if tv else rt0, u, st)

            # ① 눈 가린 판정 전부(반복 모두) — 판 2 의 판정 칸 결과가 A1·A2 를 받으므로 먼저 끝냄
            got_a = await asyncio.gather(
                *(one_a(k, i) for k in range(p.repeats) for i in sorted(items))
            )
            a_runs: list[dict[str, dict[str, Any]]] = [{} for _ in range(p.repeats)]
            for k, iid, r in got_a:
                a_runs[k][iid] = r

            async def one_j(k: int, iid: str) -> tuple[int, str, dict[str, Any]]:
                u, st, tv = unit_of(k, iid)
                a1, a2 = a_runs[k][iid], a_runs[(k + 1) % p.repeats][iid]
                votes = [
                    None if a1["unjudged"] else a1["fields"],
                    None if a2["unjudged"] else a2["fields"],
                ]
                async with sem:
                    return k, iid, await judge_item(rt1 if tv else rt0, u, st, votes)

            # ② 판정 칸 전부 — 반복 k 의 판단 = A1 반복 k · A2 반복 k+1(돌아 감) · J 반복 k (반복 0 = 예측 · 나머지 = 일치 측정)
            got_j = await asyncio.gather(
                *(one_j(k, i) for k in range(p.repeats) for i in sorted(items))
            )
        finally:
            await engine.close()
            if jengine is not None:
                await jengine.close()
        runs: list[dict[str, dict[str, Any]]] = [{} for _ in range(p.repeats)]
        for k, iid, j in got_j:
            a1, a2 = a_runs[k][iid], a_runs[(k + 1) % p.repeats][iid]
            runs[k][iid] = option_judgment(a1, a2, j)
        return runs

    t_run = time.monotonic()
    try:
        runs = asyncio.run(main())
    except AuthFailure as e:
        raise F.Fail(
            "endpoint_auth_failed", f"끝점이 인증을 거부했습니다: {e}", "endpoint.key_present"
        ) from e
    except GenError as e:
        raise F.Fail(e.error, e.message, e.item) from e
    wall = time.monotonic() - t_run

    results = runs[0]  # 예측 = 반복 0(생성 run 과 같은 요청 바이트) · 반복 일치는 따로 셈
    preds = []
    for o in sorted(opts, key=lambda x: (x["sheet"], x["row_id"], x["option"])):
        r = results[o["item"]]
        preds.append({**o, "assess": r["assess"], "judge": r["judge"], "rejected": r["rejected"]})
    lb = labels_bytes(labels)
    lsha = sha_bytes(lb)
    calib = summarize(labels, preds, sources, p.targets.model_dump())
    pk = PK.pack()
    prompts = {c: str(pk.decl["prompts"][c]["id"]) for c in ("gen.assess", "judge")}
    rounds = fix_round(prompts)
    calib.update(
        {
            "labels_sha256": lsha,
            "anchor_not_in_pool": len(not_in_pool),
            "anchor_text_mismatch": len(mismatch),
            "false_options": len(preds),
            "items": len(items),
            "true_vet_items": sum(1 for _u, _s, tv in items.values() if tv),
            "repeat": repeat_agreement(runs),
            "tune_misses": tune_misses(labels, preds),
            "fix_round": rounds,
            "max_fixes": p.max_fixes,
            "disposition": disposition(calib["verdict"], rounds, p.max_fixes),
        }
    )
    calib["accept_rule"] = A.ACCEPT_RULE
    # 끝점별 미판정 사유(EJ0 처분 D2-0750 ② — 시간 초과는 pmodel.toml 끝점 timeout_s 영향): 눈 가린 판정 = 생성 끝점, 판정 칸 = 판정 끝점
    reg_gen, reg_judge = p.model.name, (pc[0] if pc is not None else p.model.name)
    by_ep: dict[str, dict[str, int]] = {}
    for step, reg in (("assess", reg_gen), ("judge", reg_judge)):
        tgt = by_ep.setdefault(reg, {})
        for r, n in calib["unjudged"]["by_reason"][step].items():
            tgt[r] = tgt.get(r, 0) + n
    calib["unjudged"]["by_endpoint"] = {
        k: dict(sorted(v.items())) for k, v in sorted(by_ep.items())
    }
    calib["unjudged"]["timeout_s"] = {
        reg_gen: endpoint.timeout_s,
        **({reg_judge: jendpoint.timeout_s} if jendpoint is not None else {}),
    }
    all_records = [*ledger.records, *(jledger.records if jledger is not None else [])]
    counts = Counter(ledger.counts)
    if jledger is not None:
        counts.update(jledger.counts)
    calls = sorted(
        all_records,
        key=lambda r: (str(r["unit_id"] or ""), r["attempt"], r["cell"], r["turn"], r["call_key"]),
    )
    tok: dict[str, dict[str, int]] = {}
    for r in calls:
        cell = (
            r["cell"] if r["cell"] in ("judge", "probe") else "gen"
        )  # probe = 끝점 0번 검사(망침 표본 없음)
        ui, uo = usage_of(r)
        t = tok.setdefault(cell, {"in": 0, "out": 0})
        t["in"] += ui
        t["out"] += uo
    jh = calib["by_half"]["judge"]
    ji = env0.judge_identity()
    report = {
        "tool": TOOL,
        "contract_version": CONTRACT_VERSION,
        "rule": CALIB_RULE,
        "accept_rule": A.ACCEPT_RULE,  # 판 4(계약 §20.11 ⑦) — 채택 규칙 판(생성 run 과 같은 함수)
        "pack": {
            "id": pk.id,
            "version": pk.version,
            "request_digest": pk.request_digest,
            "check_digest": pk.check_digest,
            "prompts": prompts,
        },
        "sheets": sheet_info,
        "labels_sha256": lsha,
        "targets": p.targets.model_dump(),
        "split": p.split,
        "decision": {
            "half": "judge",
            "positives": jh["positives"],
            "negatives": jh["negatives"],
            "confusion": jh["confusion"],
            "recall": jh["recall"],
            "specificity": jh["specificity"],
            "precision": jh["precision"],
            "recall_ci95_low": jh["recall_ci95_low"],
            "recall_min": p.targets.recall_min,
            "specificity_min": p.targets.specificity_min,
            "positives_min": p.targets.positives_min,
            "verdict": calib["verdict"],
            "fix_round": rounds,
            "max_fixes": p.max_fixes,
            "disposition": calib["disposition"],
            "accept_rule": A.ACCEPT_RULE,
        },
        "calibration": calib,
        "tune_misses": tune_misses(labels, preds),
        "endpoint": {"gen": facts_box.get("gen"), "judge": facts_box.get("judge")},
        "judge_model": {
            "name": (ji or {}).get("name"),
            "served_model": (ji or {}).get("served_model"),
        },
        "concurrency": int(conc),
    }
    # ★ report.json 에는 실행마다 달라지는 칸(보낸/캐시 호출 수·재생 표지·시간)을 두지 않는다 — 같은 호출 기록 재생이면 바이트 같음(계약 §20.5 TS-EJ1-6).
    #   그 칸은 measures(examgen.calls — replayed_from 포함)에만.
    m: dict[str, Any] = dict.fromkeys(MEASURE_NAMES)
    m[f"{TOOL}.calibration"] = calib
    m[f"{TOOL}.votes"] = votes_measure(
        preds
    )  # 판 4(계약 §20.11 X4) — 반복 0 거짓 보기의 쉬움 표 분포 · examgen.flags 는 generate 만(null)
    # 표본 실행 표지(계약 §20.9 ③): limit 은 받되 판정 범위를 줄이지 않는다 — units_in = 시트에서 읽은 거짓 보기 수, units_taken = 판정에 넣은 수(언제나 같음). 전체 실행이면 null
    m[f"{TOOL}.sample"] = (
        None
        if p.limit is None
        else {"limit": p.limit, "units_in": len(opts), "units_taken": len(preds)}
    )
    m[f"{TOOL}.calls"] = {
        "gen": sum(1 for r in calls if r["cell"].startswith("gen")),
        "judge": sum(1 for r in calls if r["cell"] == "judge"),
        "roundtrip": 0,
        "probe": sum(1 for r in calls if r["cell"] == "probe"),
        "sent": counts.get("sent", 0),
        "cached_partial": counts.get("cached_partial", 0),
        "cached_reuse": counts.get("cached_reuse", 0),
        "total": len(calls),
        "replayed_from": replay.replayed_from if replay is not None else None,
    }
    m[f"{TOOL}.tokens_by_cell"] = {
        k: tok.get(k, {"in": 0, "out": 0}) for k in ("gen", "judge", "probe")
    }
    m[f"{TOOL}.pack"] = {
        "id": pk.id,
        "version": pk.version,
        "request_digest": pk.request_digest,
        "check_digest": pk.check_digest,
    }
    m[f"{TOOL}.judge_model"] = {
        "paired": ji is not None,
        "name": (ji or {}).get("name"),
        "served_model": (ji or {}).get("served_model"),
    }
    m[f"{TOOL}.endpoint"] = facts_box.get("gen")
    m[f"{TOOL}.wall_seconds"] = round(wall, 3)
    m[f"{TOOL}.peak_rss_mb"] = max(F.peak_rss_mb(), rss_read)

    def write(d: Path) -> None:
        F.write_json(d / "report.json", report)
        (d / "labels.jsonl").write_bytes(lb)
        (d / "predictions.jsonl").write_text(
            "".join(canon(x) + "\n" for x in preds), encoding="utf-8"
        )
        F.write_sharded(d / "calls", calls, 400)

    rights = F.rights_min([])  # 보고뿐 — 권리를 나르는 부모 없음(judge_compare 선례)
    from ._vendor.pmodel_gen.output import commit_outcomes  # noqa: PLC0415

    done = commit_outcomes(
        out,
        [
            {
                "role": OUT_ROLE,
                "type": OUT_TYPE,
                "name": name,
                "body": body,
                "parents": parents,
                "rights": rights,
                "write": write,
                "key": key,
                "measures": m,
                "provenance": "derived",
                "postcheck": lambda d, _sib: post_calibration(d, out, p),
            }
        ],
        ledger_tool=TOOL,
        tool_version=TOOL_VERSION,
        contract_version=CONTRACT_VERSION,
        engine={"name": engine.name, "versions": versions},
        argv=argv,
        bundle=bundle,
        command="calibrate",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
        meaning=MEASURES_MEANING,
    )
    shutil.rmtree(out / "_partial" / key.split(":", 1)[-1], ignore_errors=True)
    return {OUT_ROLE: done[OUT_ROLE].relative_to(out).as_posix(), "cached": {OUT_ROLE: False}}


async def _probe(
    env: Any, engine: Any, ep: EndpointInfo, p: Any, eng: str, role: str
) -> dict[str, Any]:
    """끝점 0번 검사(생성 run 과 같은 함수 — gencli.endpoint_probes)."""
    try:
        facts = await GC.endpoint_probes(env, engine, p.harness, role=role)
    except TransportFailure as e:
        raise GenError(
            "endpoint_unavailable",
            f"끝점 0번 검사 호출이 실패했습니다({e.kind}) — 서버가 떠 있는지 확인한 뒤 같은 명령",
            "endpoint.reachable",
        ) from e
    facts["max_model_len"] = (
        facts.get("max_model_len") if facts.get("max_model_len") is not None else ep.max_len
    )
    if eng == "openai_http" and (
        facts["served_model"] != ep.model or facts["max_model_len"] != ep.max_len
    ):
        raise GenError(
            "endpoint_model_mismatch",
            f"{'판정 모델 ' if role == 'judge' else ''}끝점이 서빙하는 모델 {facts['served_model']!r}·{facts['max_model_len']} 이 끝점 표 {ep.model!r}·{ep.max_len} 와 다릅니다",
            "endpoint.paired_model_matches" if role == "judge" else "endpoint.model_matches",
        )
    return facts


# ───────────────────────────── precheck · postcheck ─────────────────────────────


def params_findings(p: Any) -> list[F.Finding]:
    """`params.targets`(0~1 · positives_min ≥ 1 — 스키마가 먼저 막음, 여기선 뜻 검사) · `params.not_accepted`(calibrate 가 안 받는 칸) · `params.decided`(판정 칸 호출 상한) ·
    `params.repeats_for_rule`(판 4 — 반복 < 2 면 판 2 판단을 못 지음)."""
    f: list[F.Finding] = []
    t = p.targets
    if not (
        0.0 <= t.recall_min <= 1.0 and 0.0 <= t.specificity_min <= 1.0 and t.positives_min >= 1
    ):
        f.append(
            F.Finding(
                "params.targets",
                "param_invalid",
                "targets 는 recall_min·specificity_min 이 0~1, positives_min 이 1 이상이어야 합니다(config examgen.judge_calibration.targets)",
            )
        )
    # limit 은 받는다(계약 §20.9 ③ — 표본 표지만 남기고 판정 범위는 줄이지 않음). 나머지 generate 전용 칸은 거부
    bad = [
        k
        for k in (
            "pool",
            "anchor_quota",
            "subject_targets",
            "subject_other_max",
            "article_share_max",
        )
        if getattr(p, k, None) is not None
    ]
    if bad:
        f.append(
            F.Finding(
                "params.not_accepted",
                "param_invalid",
                f"calibrate 는 {', '.join(bad)} 를 받지 않습니다 — 보정은 시트 행 전부를 판정합니다(계약 §20.3). 레시피에서 그 키를 빼십시오",
            )
        )
    if p.repeats < 2:
        f.append(F.Finding("params.repeats_for_rule", "param_invalid", REPEATS_MSG))
    if p.judge_max_model_calls is None:
        f.append(
            F.Finding(
                "params.decided",
                "params_undecided",
                "판정 칸 호출 상한 judge_max_model_calls 가 비었습니다 — 생성 run 과 같은 값(config synth.generation 의 판정 호출 상한)을 적습니다",
            )
        )
    return f


def precheck(p: Any, out: Path, f: list[F.Finding]) -> list[F.Finding]:
    """calibrate 시작 전 전수 조사(계약 §20.3 ⑧) — 파라미터 · 입력(시트·풀·재생 기준) · 틀 · 정답지 · 폐기 · skill·묶음 · 재생 · 역할 · 끝점. 오류 이름은 엔진 공통 그대로."""
    from .checks import _after_required  # noqa: PLC0415
    from .cli import GENTOOL  # noqa: PLC0415

    f = f + [
        x
        for x in _after_required(p, "calibrate")
        if x.item in ("params.not_accepted", "judge.paired", "params.implemented")
    ]
    f += params_findings(p)
    try:
        sheets, pools, reuse = load_inputs(p, out)
    except F.Fail as e:
        return f + e.findings
    f += sheet_findings(sheets)
    if not any(x.item == "inputs.sheet_frames" for x in f):
        _labels, _info, probs = build_labels(p, sheets)
        f += [F.Finding("inputs.answer_sets", "input_invalid", why) for why in probs]
    cids = (
        [s.inp.content_id for s in sheets]
        + [x.content_id for x in pools]
        + ([reuse.content_id] if reuse else [])
    )
    for why in F.revoked_problems(out, cids):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    f += GK.proxy_findings()
    f += GENTOOL.skills_check(out)
    f += GK.pack_precheck(GENTOOL, out)
    if p.engine == "replay":
        if reuse is None:
            f.append(
                F.Finding(
                    "replay.reuse_present",
                    "replay_needs_reuse",
                    "engine = replay 는 재생할 기준 보정 산출(calib_reuse)이 필요합니다 — 파라미터 calib_reuse 에 이전 보정 산출을 넣은 뒤 같은 명령",
                )
            )
        else:
            try:
                calib_replay_setup(
                    reuse.dir,
                    want_judge=paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
                    is not None,
                    replayed_from=None,
                )
            except GenError as e:
                f.append(F.Finding(e.item, e.error, e.message))
    f += GK.roles_findings(p)
    f += GK.endpoint_findings(p, GENTOOL.engine_factory() if GENTOOL.engine_factory else None)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def post_calibration(d: Path, out: Path, p: Any) -> list[F.Finding]:
    """보정 산출 사후 검사(자기 인증 금지 — 처음부터 다시 셈): `calib.labels_derive`(입력 판정 파일로 다시 유도한 정답지와 바이트 같음) · `calib.counts`(양성·음성·제외 합 = 시트 행 합 ·
    예측 줄 = 거짓 보기 수) · `calib.no_text` · `calib.report_matches`(report·measure 숫자 = labels·predictions 로 다시 셈) · `gen.no_secrets` + 공통."""
    from .checks import MEASURE_NAMES  # noqa: PLC0415

    def bad(item: str, msg: str) -> F.Finding:
        return F.Finding(item, "postcheck_failed", msg)

    f: list[F.Finding] = []
    missing = [n for n in FILES if not (d / n).is_file()]
    if missing:
        return [bad("calib.counts", f"보정 산출 파일이 없습니다: {missing}")]
    try:
        labels = _read_jsonl(d / "labels.jsonl")
        preds = _read_jsonl(d / "predictions.jsonl")
        report = F.read_json(d / "report.json")
    except (OSError, ValueError) as e:
        return [bad("calib.counts", f"보정 산출을 읽지 못합니다 — {e}")]
    try:
        sheets, _pools, _reuse = load_inputs(p, out)
        want_labels, _info, probs = build_labels(p, sheets)
    except F.Fail as e:
        return [
            bad(
                "calib.labels_derive",
                f"입력을 다시 읽지 못합니다 — {e.findings[0].message if e.findings else e}",
            )
        ]
    if probs:
        f.append(bad("calib.labels_derive", f"정답지를 다시 유도하지 못합니다 — {probs[0]}"))
    elif labels_bytes(want_labels) != (d / "labels.jsonl").read_bytes():
        f.append(
            bad(
                "calib.labels_derive",
                "labels.jsonl 이 입력 판정 파일로 다시 유도한 정답지와 바이트가 다릅니다",
            )
        )
    n_rows = sum(len(s.keys) for s in sheets)
    by = Counter(str(x.get("label")) for x in labels)
    if sum(by.values()) != n_rows or set(by) - set(LABELS):
        f.append(
            bad(
                "calib.counts",
                f"정답지 줄 {sum(by.values())} ≠ 시트 행 합 {n_rows}(또는 라벨 밖 값 {sorted(set(by) - set(LABELS))})",
            )
        )
    n_opts = sum(len(options_of(s.frame, k)) for s in sheets for k in s.keys) if not f else None
    if n_opts is not None and len(preds) != n_opts:
        f.append(bad("calib.counts", f"예측 줄 {len(preds)} ≠ 거짓 보기 수 {n_opts}"))
    for why in no_text_problems(labels, preds):
        f.append(bad("calib.no_text", why))
    if not f:
        # 판 4(계약 §20.11 X3): 예측의 세 판단(rejected·assess.rejected·judge.rejected)을 예측 칸만으로 판 2 규칙으로 다시 셈
        for i, x in enumerate(preds, 1):
            again_j = judgment_from_pred(x)
            mine_j = {
                "assess": x["assess"].get("rejected"),
                "judge": x["judge"].get("rejected"),
                "rejected": x.get("rejected"),
            }
            if again_j != mine_j:
                f.append(
                    bad(
                        "calib.report_matches",
                        f"predictions {i}행: 판 2 판단 {mine_j} 이 예측 칸으로 다시 센 값 {again_j} 과 다릅니다",
                    )
                )
                break
        if (report or {}).get("accept_rule") != A.ACCEPT_RULE:
            f.append(
                bad(
                    "calib.report_matches",
                    f"report.json accept_rule {(report or {}).get('accept_rule')!r} ≠ {A.ACCEPT_RULE}",
                )
            )
        prompts_r = ((report or {}).get("pack") or {}).get("prompts") or {}
        dec_r = (report or {}).get("decision") or {}
        if dec_r.get("fix_round") != fix_round(prompts_r):
            f.append(
                bad(
                    "calib.report_matches",
                    f"report.json decision.fix_round {dec_r.get('fix_round')!r} ≠ 프롬프트 판·채택 규칙 판으로 다시 센 {fix_round(prompts_r)}",
                )
            )
    if not f:
        sources = {s.label: s.source for s in sheets}
        again = summarize(labels, preds, sources, p.targets.model_dump())
        got = (report or {}).get("calibration") or {}
        for k in (
            "unjudged",
            "positives",
            "negatives",
            "excluded",
            "confusion",
            "recall",
            "specificity",
            "by_half",
            "per_step",
            "by_code",
            "verdict",
        ):
            mine = got.get(k)
            if k == "unjudged" and isinstance(
                mine, dict
            ):  # 끝점 칸은 실행이 더함(예측에서 다시 셀 수 없음)
                mine = {a: b for a, b in mine.items() if a not in ("by_endpoint", "timeout_s")}
            if mine != again.get(k):
                f.append(
                    bad(
                        "calib.report_matches",
                        f"report.json calibration.{k} 이 labels·predictions 로 다시 센 값과 다릅니다",
                    )
                )
                break
        if (report or {}).get("labels_sha256") != sha_bytes((d / "labels.jsonl").read_bytes()):
            f.append(
                bad("calib.report_matches", "report.json labels_sha256 이 labels.jsonl 과 다릅니다")
            )
        dec = (report or {}).get("decision") or {}
        if dec.get("verdict") != again["verdict"] or dec.get("disposition") != disposition(
            again["verdict"], int(dec.get("fix_round", 0)), int(dec.get("max_fixes", p.max_fixes))
        ):
            f.append(
                bad(
                    "calib.report_matches",
                    "report.json decision 의 판정·처분이 다시 센 값과 다릅니다",
                )
            )
    f += GK.secret_scan(d)
    for why in F.no_absolute_paths_problems(d, out):
        f.append(bad("examgen.no_absolute_paths", why))
    return f + F.common_postcheck(d, MEASURE_NAMES)


__all__ = [
    "ANSWER_KEYS",
    "CALIB_RULE",
    "EX_DEFECT_CLASS_V1",
    "FALSE_CODES",
    "LABELS",
    "OUT_TYPE",
    "AnswerSet",
    "confusion",
    "decide",
    "defect_class_of",
    "derive_labels",
    "disposition",
    "fix_round",
    "half_of",
    "assess_item",
    "calib_runtime",
    "judge_item",
    "judgment_from_pred",
    "option_judgment",
    "votes_measure",
    "label_of",
    "labels_bytes",
    "no_text_problems",
    "options_of",
    "parse_answer",
    "post_calibration",
    "precheck",
    "rates",
    "read_answer_set",
    "run_calibrate",
    "summarize",
    "tune_misses",
    "wilson_low",
]
