# SPDX-License-Identifier: Apache-2.0
"""엔진 시험용 합성 묶음 — SFT 류 **두 단계**(질문 → 응답) 생성기의 묶음 파일 한 벌(엔진 설계 §E4·§E9.2 단계 5 의 예행, GE49).

이 묶음은 도구 폴더 없이 임시 폴더에 쓰이고, 플러그인은 시험 모듈 안에 있다 — **엔진은 한 줄도 고치지 않는다**.
"""

from __future__ import annotations

import json
from pathlib import Path

PACK_YAML = """\
schema: pack-1
id: sft-mini
version: "1.0"
purpose: sft
output: {type: synthetic_jsonl, role: items}
engine: {min: gc-4}
plugins:
  units: [t.units]
  assign: [t.assign]
  context: [t.context]
  feedback: [t.feedback]
  select: [t.select]
  record: [t.record]
compose:
  gen: [base, "src-{stratum}"]
  gen.answer: [base, ans]
prompts:
  gen: {id: q-1, user: prompts/question.user.txt}
  gen.answer: {id: a-1, user: prompts/answer.user.txt}
flow:
  generate:
    steps:
      - {name: question, schema: schemas/question.schema.json, final_tool: QuestionOut}
      - {name: answer, schema: schemas/answer.schema.json, final_tool: AnswerOut, text_field: answer}
    n: {param: n_candidates}
  check: {bundle: checks.yaml}
  rewrite: {after_c1: 1}
  select: {plugin: t.select}
record: record.yaml
"""

CHECKS_YAML = """\
checks:
  - {name: t.q_has_mark, step: question, always: true}
  - {name: t.q_len, step: question, args: {min_len: {param: min_len}}}
  - {name: t.a_short, step: answer, always: true}
modes_from: {fail: fact_checks}
"""

RECORD_YAML = """\
kind: sft_chat
plugin: t.record
fields: {text: 응답}
"""

QUESTION_SCHEMA = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
    "additionalProperties": False,
}
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}


def skill(name: str, version: int = 1, body: str = "지시") -> str:
    return f'---\nname: {name}\ndescription: "{name} 시험용"\nmetadata:\n  version: {version}\n---\n{body}\n'


def write_pack(root: Path, *, pack_yaml: str = PACK_YAML, checks: str = CHECKS_YAML) -> Path:
    """합성 묶음 폴더를 쓴다 — skill 넷(base·src-law·ans)·프롬프트 둘·스키마 둘·검사 목록·레코드 꼴."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "pack.yaml").write_text(pack_yaml, encoding="utf-8")
    (root / "checks.yaml").write_text(checks, encoding="utf-8")
    (root / "record.yaml").write_text(RECORD_YAML, encoding="utf-8")
    for n in ("base", "src-law", "ans"):
        d = root / "skills" / n
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(skill(n), encoding="utf-8")
    (root / "prompts").mkdir(exist_ok=True)
    (root / "prompts" / "question.user.txt").write_text(
        "단위 {unit_id}\n{feedback}원문: {source}\n제목: {title}\n질문을 쓰십시오.",
        encoding="utf-8",
    )
    (root / "prompts" / "answer.user.txt").write_text(
        "단위 {unit_id}\n{feedback}원문: {source}\n질문: {question}\n응답을 쓰십시오.",
        encoding="utf-8",
    )
    (root / "schemas").mkdir(exist_ok=True)
    (root / "schemas" / "question.schema.json").write_text(
        json.dumps(QUESTION_SCHEMA, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (root / "schemas" / "answer.schema.json").write_text(
        json.dumps(ANSWER_SCHEMA, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return root


def structured(**fields) -> dict:
    """구조 출력 응답(도구 호출 없음 — 단일 호출 칸의 `response_format` 답)."""
    return {
        "choices": [
            {
                "message": {"role": "assistant", "content": json.dumps(fields, ensure_ascii=False)},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1},
    }
