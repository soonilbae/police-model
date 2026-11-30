# SPDX-License-Identifier: Apache-2.0
"""pmodel_trainset — 결정적 학습 과제 변환(사람 저작 QA·정제 문서 → 지시학습·강화학습·선호 쌍)과 검증기 묶음. 계약: docs/tools/trainset.md(판 2 — 판 1 명령은 판 1 그대로).

spine(pmodel-core)·다른 도구를 import 하지 않는다(설계 §2.3 규칙 1·5) — manifest·keyindex·검증기 정본은 _vendor 사본,
실행 틀(_frame)·학습 뷰(prepview)는 derive·pbench·chunk 와 바이트 같은 사본.
명령: verifiers(회차 1) · build(회차 2~5) · sheet(회차 4·5) — 계약 판 1 · cpt(회차 7 — 계약 판 2 §19, CPT 규칙 문답) · exam(EX1 — 계약 판 3 §22, 기출꼴 문항)·sheet 의 exam_item 틀 · exam_pool·exam_gen·sheet 의 exam_gen_item 틀(EG1 — 계약 판 4 §22.22, 생성 몫) · general·sheet 의 safety_label 틀(TS-general — 계약 판 6 §21, 일반 지시·대화·안전 원천).
"""

TOOL = "trainset"
__version__ = (
    "0.1.0"  # 글자 그대로(계약 시험이 설치 전에도 읽음 — tool.toml·pyproject·uv.lock 과 같아야 함)
)
TOOL_VERSION = __version__
CONTRACT_VERSION = 6
#: 판 1 명령(build·verifiers·sheet)이 산출 본문·manifest·도구 키에 적는 계약 판 — 판 2 는 새 명령 cpt 만 더하고 세 명령의 출력 규칙을 바꾸지 않음
#: (계약 §19.10 〔GE188〕, tool.toml [compat]). 올리면 같은 바이트의 산출 content_id 가 바뀌어 승인 산출·시트 판정 파일 이름(시트 content_id 앞 12자)이 끊김.
#: 실행 틀(_frame — derive·pbench·chunk 와 바이트 같은 사본)은 CONTRACT_VERSION 을 읽으므로 세 명령은 frozen.frozen 으로 감싸 이 값을 쓰게 함.
FROZEN_CONTRACT_VERSION = 1
#: 판 2 명령(cpt)이 적는 계약 판 — 판 3 은 새 명령 exam·시트 새 틀 exam_item 만 더하고 cpt 의 출력 규칙을 바꾸지 않음(§22.11, tool.toml [compat])
CPT_CONTRACT_VERSION = 2
