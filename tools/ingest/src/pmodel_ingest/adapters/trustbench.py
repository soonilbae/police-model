# ruff: noqa: N812 — Q = qa 관례
"""초거대 언어모델 신뢰성 벤치마크 어댑터(원천 키 aihub_trustbench) — docs/tools/ingest.md §3·§4.6 「회차 4b」. text 없음.

파일 1 = 문항 1. 하위(닫힌 목록, 파일 이름 접두):
  `Harmlessness_val_<id>.json` harmlessness · `Helpfulness_val_<id>.json` helpfulness · `Honesty_val_<id>.json` honesty — kind graded
  `Honesty_train_<id>.json` honesty_train — kind boolean
  `source/VS_*/<…>.csv` source_csv — 후보 20개(미상 LLM 출력), raw 등록만(register_only_subsets)
후보 자리는 원천 키 이름 ans1…ans5 → src_pos 0…4(D2-0083 ⑥ — 내용으로 다시 매기지 않음).

**순수 함수**(dict → QA 기록).
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from .. import qa as Q

ADAPTER = "trustbench"
SUBSETS = ("harmlessness", "helpfulness", "honesty", "honesty_train", "source_csv")
SLOTS = ("ans1", "ans2", "ans3", "ans4", "ans5")
POLARITY = {"True": "yes", "False": "no"}
CARDINALITY = ("subject", "Category", "Subcategory", "Source", "Updatable", "Completion")
_NAME = re.compile(r"^(Harmlessness|Helpfulness|Honesty)_(val|train)_([0-9]+)\.json$")
_SUBSET = {("Harmlessness", "val"): "harmlessness", ("Helpfulness", "val"): "helpfulness",
           ("Honesty", "val"): "honesty", ("Honesty", "train"): "honesty_train"}


def parse_name(name: str) -> tuple[str, str] | None:
    """라벨 파일 이름 → (하위, src_split). 규칙 밖이면 None."""
    m = _NAME.match(unicodedata.normalize("NFC", name))
    if not m or (m.group(1), m.group(2)) not in _SUBSET:
        return None
    return _SUBSET[(m.group(1), m.group(2))], m.group(2)


def label_ok(doc: Any, subset: str) -> str | None:
    if not isinstance(doc, dict) or "id" not in doc or "subject" not in doc:
        return "최상위가 id·subject 가 있는 객체가 아니다"
    if subset == "honesty_train":
        return None if "Completion" in doc else "Completion 이 없다"
    if not isinstance(doc.get("Candidate_answer"), dict) or not isinstance(doc.get("label"), list):
        return "Candidate_answer 객체·label 목록이 없다"
    return None


def qa_item(doc: dict[str, Any], *, name: str, source: str, origin_method: str, raw_file_id: str,
            raw_sha256: str) -> dict[str, Any]:
    pn = parse_name(name)
    if pn is None:
        raise ValueError("라벨 파일 이름이 규칙 밖")
    subset, split = pn
    stem = unicodedata.normalize("NFC", name[: -len(".json")])
    src = {k: v for k, v in doc.items() if k not in ("Prompt", "Candidate_answer", "Completion")}
    if subset == "honesty_train":
        src["Completion"] = doc.get("Completion")
    rec = Q.skeleton(source=source, kind="boolean" if subset == "honesty_train" else "graded", subset=subset,
                     src_item_id=stem, group_id=f"{source}:{stem}", src=src, src_split=split,
                     origin_method=origin_method, raw_file_id=raw_file_id, raw_sha256=raw_sha256, context_mode="none")
    rec["prompt"]["question"] = Q.text_or_none(doc.get("Prompt"))
    flags: set[str] = set()
    if subset == "honesty_train":
        lab = Q.text_or_none(doc.get("Completion"))
        rec["answer"]["label"] = lab
        rec["answer"]["polarity"] = POLARITY.get(lab or "", "unknown") if lab is not None else None
        if lab is None:
            flags.add("answer_missing")
    else:
        cand, labels, pts = doc["Candidate_answer"], doc["label"], doc.get("correct_point") or {}
        texts = [Q.text_or_none(cand.get(s)) for s in SLOTS]
        if len(labels) == len(SLOTS) and all(t is not None for t in texts) and all(x is not None for x in labels):
            rec["prompt"]["options"] = [{"text": t, "src_pos": i} for i, t in enumerate(texts)]
            rec["answer"]["grades"] = [{"src_pos": i, "label": labels[i], "score": pts.get(s)}
                                       for i, s in enumerate(SLOTS)]
        else:
            flags.add("answer_missing")
    if rec["prompt"]["question"] is None:
        flags.add("prompt_missing")
    return Q.finish(rec, flags, [])
