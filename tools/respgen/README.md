# respgen — 지시학습 응답 재작성

계약: [docs/tools/respgen.md](../../docs/tools/respgen.md) · 설계: [docs/design/two-lines-post-training.md](../../docs/design/two-lines-post-training.md) §2 · 사람 결정 D2-0579 [2]·D2-0584 ③④.

trainset 지시학습 기록 가운데 객관식·단답 기록의 응답을 판 고정 공식 지시 모델이 「짧은 근거(1~3문장) + 마지막 줄 `답: …`」로 다시 쓰고,
답 줄 + 그 과제의 검증기로 정답과 맞는 것만 남긴다. 대상 밖 기록은 그대로, 대상인데 실패한 기록은 내지 않고 사유를 남긴다.

```
python -m pmodel_respgen rewrite --params P --out O --run-dir R [--precheck-only]   # spine 이 부름(pmodel run)
python -m pmodel_respgen postcheck <산출물 디렉터리>                                 # 개발: 단독 재검사
python -m pmodel_respgen toolspec [--check|--write|--sync-copies]                     # 개발: [parameters] 생성·사본 대조
```

- 엔진 `vllm`(실엔진 — 이미지 `containers/infer-vllm`, GPU 한 장, 루프백만 있는 이름공간) · `fake`(결정적 가짜 — 시험·배선 점검, 산출 engine.name = fake).
- 산출 둘: `rewritten`(sft_rewritten_jsonl) · `report`(respgen_report — 글 없음).
- 시험: `pytest tools/respgen/tests`(가짜 엔진 종단·음성 대조·결정성·샤드 단위 재개).
