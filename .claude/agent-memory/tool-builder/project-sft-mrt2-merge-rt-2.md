---
name: project-sft-mrt2-merge-rt-2
description: sft MRT2(2026-12-04) 병합 왕복 (나) merge-rt-2 — preflight report.json 이 measure 를 품어 「measure 만 바뀜」 compat 주장이 점검 산출엔 틀림 · tiny fixture 는 상한 32/32 라 (나) 음성 대조는 허용을 −1 로 바꾼 사본으로
metadata:
  type: project
---

sft 회차 MRT2(sft.md §42.34 B · 구현 기록 §42.35). 판정 함수 `cli.judge_generation`·`end_reason4`·`reason_counts`.

**알아낸 것:**
- 계약이 「measure 는 content_id 밖 → compat 영향 없음」이라 해도 **preflight 의 report.json(내용 파일)이 measure `sft.preflight` 를 통째로 품는다**(detail ⑥ merge_roundtrip 포함). measure 칸만 바꾸는 회차도 preflight 산출 바이트는 결정적으로 달라짐 → compat 골든에서 report.json 을 칸 단위로 펼쳐 대조하고 보고.
- 작은 무작위 Qwen3 fixture 는 탐욕 생성이 32/32 줄 모두 새 토큰 상한에 닿음(턴 끝 0) — (나) 의 끝 사유 판정은 fixture 에서 퇴화. 배선 음성 대조는 git archive 사본에 새 소스를 덮고 허용 상수를 −1 로 바꿔 train 하나만 돌림(work/mrt2/neg_train.py 꼴).
- 끝난 파일럿 재판정은 `logs/merge_roundtrip.jsonl` 의 `end` 낱말(turn_end·eos·length·empty)과 gen[:1] 만으로 됨 — 글 없이 GPU 없이. 줄 기록 낱말은 옛 그대로 두어 옛 기록과 한 자로 읽힘.
- 기존 시험 세 곳이 실패 문구의 규칙 이름("merge-rt-1")을 단언 — 규칙 이름을 바꾸는 회차는 grep 해 함께 고치고 보고.

[[project-sft-sfull-trained-ids]] [[feedback-report-dont-fix-contracts]] [[negative-control]]
