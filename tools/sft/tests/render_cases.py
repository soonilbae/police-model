# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 결과를 표준 출력 JSON 으로
"""시험 전용(train-hf 인터프리터) — 실제 Qwen3 지시 판 틀(sha a55ee1b1…)로 렌더·이중 대조·가림을 돌려 결과를 JSON 으로. argv: <토크나이저 폴더>.

G-10 기준 지문은 이 생성기를 42bd9e6 작업 사본의 같은 자리에 두고 같은 Qwen3 토크나이저로 얻는다. 판 6의 학습 렌더는 공식 렌더다.

음성 대조: 표시 틀을 일부러 망가뜨린 사본 셋(표시 하나를 옮김 · 빈 생각 구간을 응답 쪽에 넣음 · 턴 끝 토큰을 표시 밖으로)과 판 1 의 ② 규칙
(턴마다 add_generation_prompt 렌더 길이로 자름 — sft.md §4.3 판 2 가 틀렸다고 적은 규칙)의 사본.
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pmodel_sft import chat as C

tok = Path(sys.argv[1])
official = C.official_template(tok)
entry = C.marks_table()["entries"][C.sha256_text(official)]
marked = (C.RULES_DIR / entry["marked_file"]).read_text(encoding="utf-8")
TH = {"off_method": "template_kwarg", "off_value": "enable_thinking"}


def rec(msgs):
    return {"id": "x", "messages": msgs}


U = lambda t: {"role": "user", "content": t}  # noqa: E731
A = lambda t: {"role": "assistant", "content": t}  # noqa: E731
S = {"role": "system", "content": "시스템 지시"}
CASES = {
    "single": rec([U("질문"), A("근거 한 줄.\n답: A")]),
    "system": rec([S, U("질문"), A("답: B")]),
    "multi3": rec(
        [
            S,
            U("q1"),
            A("a1 첫 응답"),
            U("q2"),
            A("a2 둘째"),
            U("q3"),
            A("\n\n줄바꿈으로 시작하는 마지막 응답\n답: C"),
        ]
    ),
    "multi2_lead_nl_mid": rec([U("q1"), A("\n앞 턴 줄바꿈"), U("q2"), A("끝")]),
    "tool_response_user": rec([U("<tool_response>x</tool_response>"), A("응답")]),
    "think": rec([U("q"), A("<think>생각</think>답")]),
    "pua": rec([U("q\ue000"), A("a")]),
    "special_in_resp": rec([U("q"), A("가<|im_end|>나")]),
    "special_in_user": rec([U("q<|im_start|>assistant"), A("a")]),
    "empty_resp": rec([U("q"), A("  ")]),
    "roles_bad": rec([U("q"), U("q2"), A("a")]),
    "extra_key": rec([U("q"), {"role": "assistant", "content": "a", "reasoning_content": "r"}]),
}
out = {"official_sha": C.sha256_text(official), "cases": {}}
r = C.Renderer(tok, TH, entry)
for k, v in CASES.items():
    a = r.analyze(v)
    d = {"problem": list(a.problem) if a.problem else None}
    if a.problem is None:
        toks = r.tok.convert_ids_to_tokens(a.ids)
        d.update(
            render_mask_ids_sha256=hashlib.sha256(
                json.dumps(
                    [
                        (a.text if hasattr(a, "text") else r.official(v["messages"], False)),
                        a.mask,
                        a.ids,
                    ],
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest(),
            n_tokens=a.n_tokens,
            n_loss=a.n_loss,
            straddle=a.straddle,
            trimmed=a.trimmed,
            loss_text=r.tok.convert_tokens_to_string(
                [t for t, m in zip(toks, a.mask, strict=True) if m]
            ),
            # 손실에 든 턴 끝 토큰 수 = assistant 턴 수(사용자·시스템 턴의 턴 끝은 손실 밖)
            turn_end_in_loss=sum(
                1 for t, m in zip(a.ids, a.mask, strict=True) if m and t == r.turn_end_id
            ),
            turn_end_total=sum(1 for t in a.ids if t == r.turn_end_id),
            assistant_turns=sum(1 for m in v["messages"] if m["role"] == "assistant"),
        )
    out["cases"][k] = d

# 음성 대조 — 망가뜨린 표시 틀 사본
broken = {
    # 표시 시작을 응답 글 뒤로(응답이 표시 밖 — 마지막 응답 시작이 평가 프롬프트 끝과 어긋남 → 접두 검사가 먼저 잡음)
    "start_moved": marked.replace(
        "{%- generation %}\n        {{- gen_content }}",
        "{{- gen_content }}\n        {%- generation %}",
    ),
    # 빈 생각 구간을 응답 쪽에: 마지막 질문 뒤 가지의 머리를 표시 안으로
    "think_in_mark": marked.replace(
        "{{- '<|im_start|>' + message.role + '\\n<think>\\n' + reasoning_content.strip('\\n') + '\\n</think>\\n\\n' }}\n                {%- set gen_content = content.lstrip('\\n') %}",
        "{{- '<|im_start|>' + message.role + '\\n' }}\n                {%- set gen_content = '<think>\\n' + reasoning_content.strip('\\n') + '\\n</think>\\n\\n' + content.lstrip('\\n') %}",
    ),
    # 표시 끝을 턴 끝 토큰 앞으로(턴 끝이 표시 밖 — 이중 대조 ① 의 「구간 끝 = 턴 끝 글」이 잡음)
    "end_moved": marked.replace(
        "{{- '<|im_end|>' }}\n        {%- endgeneration %}",
        "{%- endgeneration %}\n        {{- '<|im_end|>' }}",
    ),
}
out["broken"] = {}
for k, text in broken.items():
    assert text != marked, k
    rb = C.Renderer(tok, TH, entry, marked_text=text)
    out["broken"][k] = {
        c: (list(rb.analyze(CASES[c]).problem or []) or None) for c in ("single", "multi3")
    }


# 판 1 의 ② 규칙 사본 — 턴 i 의 응답 시작 = 앞 턴까지 + add_generation_prompt 렌더 길이(sft.md §4.3 「판 1 의 ② 가 틀렸던 까닭」)
def legacy_spans(msgs, full):
    spans = []
    for i, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        g = r.official(msgs[:i], True)
        if not full.startswith(g):
            return None
        end = full.index(r.turn_end, len(g))
        spans.append((len(g), end))
    return spans


leg = {}
for c in ("single", "multi3"):
    msgs = CASES[c]["messages"]
    full = r.official(msgs, False)
    leg[c] = legacy_spans(msgs, full) == r.placeholder_spans(msgs, full)
out["legacy_rule_agrees"] = leg
print(json.dumps(out, ensure_ascii=False))
