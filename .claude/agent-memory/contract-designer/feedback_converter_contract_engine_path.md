---
name: feedback-converter-contract-engine-path
description: 변환기(hwp2md·pdf2md) 계약에서 엔진 출력 경로를 고르기 전에 — 엔진의 「공식」 Markdown 이 표를 쪽마다 반복하는 등 수지가 깨질 수 있으니 독립 자 기준선으로 대조하고, 경로 선택은 바이트가 아니라 엔진의 답으로
metadata:
  type: feedback
---

2026-10-23 hwp2md 계약에서 겪음: rhwp `export-markdown` 을 설계 표가 지정했지만, data-engineer 기준선(원문 쪽 독립 계측 truth.py)이 쪽을 넘는 표를 쪽마다 통째로 반복(HWP5 글자 10배, 극단 57배)하고 조판 줄바꿈으로 낱말을 자른다는 것을 보여 줌 → 주 경로를 `export-doclang` 으로 바꾸고(설계 범위 결정), doclang 이 못 읽는 형식만 대체 경로. 계약 첫 문안을 쓴 뒤에 이 사실이 들어와 문서를 세 번 고침.

**Why:** 엔진 문서·이름(「markdown 내보내기」)을 믿고 출력 경로를 계약에 박으면 조용한 부풀림·손실이 postcheck 를 통과함(모양 검사는 내용 수지를 못 봄).
**How to apply:** 변환기 계약을 짓기 전에 data-engineer 기준선(원문 글자·표 수 대 엔진 출력)이 있는지 먼저 묻고, 없으면 계약에 「엔진 표 수 = 본문 표 수」 같은 수지 대조 postcheck 와 독립 자 measure 를 넣는다. 형식별 경로 선택은 변환기가 바이트를 보지 않고 **엔진의 오류 코드(미지원)로** 고르면 D2-0065(변환기는 형식을 판정하지 않음)와 부딪히지 않는다. 관련: [[feedback-rule-criteria-from-source-fields]], [[feedback-concurrent-implementer-reads-draft]]
