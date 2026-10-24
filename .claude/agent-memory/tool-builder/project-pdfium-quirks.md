---
name: project-pdfium-quirks
description: pypdfium2 5.14.0 실측 함정 — 오류 코드 잔류(센티넬로 초기화), 자르기 상자 밖 글자, 느슨한/조밀한 글자 상자 차이(pdf2md 2026-10-23)
metadata:
  type: project
---

pdf2md 묶음 A 구현 중 ㉠ 잰 pdfium 동작(판을 올리면 다시 확인):
- 열기 실패가 오류 코드를 쓰지 않는 문서(합성 0쪽·쪽 수 음수)는 **앞 파일의 FPDF_GetLastError 값이 남는다** → 앞이 DRM(5)이면 DRM 으로 잘못 가름.
  열기 직전에 없는 경로를 FPDF_LoadDocument 해 코드를 2(파일)로 맞춰 두면, 열기 뒤에도 2 면 「이번 열기는 코드를 안 씀」(textlayer._reset_last_error).
- 사용자 암호가 필요한 표준 암호는 오류 4(계약 1.2 문안은 5 만 적음), DRM 은 5, 끝 잘림은 3.
- 기본 글자 추출은 자르기 상자 밖 글자까지 줌 — 글자 상자 중심이 자르기 상자 안인 것만 셈(원천 기준선 get_text_bounded 와 일치).
- FPDFText_GetLooseCharBox = 전진 폭 기준(PyMuPDF rawdict 와 같은 꼴, D2-0024 의 0.15em 이 잰 상자), GetCharBox = 잉크 상자.
  띄어쓰기 기하 재추출 결과가 어느 상자냐에 따라 갈림(합성 fixture 의 0.1em 간격 쪽).

**Why:** 이 셋이 각각 시험 실패·census 어긋남으로 드러났다. **How to apply:** pdfium 판을 올리거나 새 PDF 도구를 지을 때 이 넷을 먼저 시험한다.
