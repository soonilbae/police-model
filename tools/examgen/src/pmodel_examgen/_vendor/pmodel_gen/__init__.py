# vendored from: packages/pmodel-gen/src/pmodel_gen/__init__.py
# sha256: c89fc714fb4ca38d634a4bad14cdd3c4ebdcb890b7530a19a0893d6ae1b0878e
# SPDX-License-Identifier: Apache-2.0
"""생성 엔진 정본 `pmodel_gen` — 생성 도구(rephrase·qagen …)가 바이트 같은 사본(`_vendor/pmodel_gen`)으로 쓰는 공통 코드.

설계: docs/design/generation-engine.md(판 2). 이 패키지의 모든 import 는 상대 import 다(사본이 `pmodel_<도구>._vendor.pmodel_gen` 으로
import 되므로). 엔진은 `pmodel_core`·도구 모듈을 import 하지 않는다 — 도구 고유의 틀(`_frame`)·manifest 사본은 `bind` 로 주입받는다(§E2.4).
`httpx` 는 `transport.HttpEngine` 안에서만 늦게 import(§E7.1 ⑥).
"""

from __future__ import annotations

from typing import Any

#: 엔진 판 — 사본 대상 파일을 하나라도 바꾸면 올리고 RELEASES.json 에 행을 더한다(§E7.4). 옛 `gencore.py` 의 판은 gc-2, 단계 1 = gc-3, 단계 2(묶음·플러그인·사실 검사 이동) = gc-4, 단계 2 보완(엔진 공통 흐름 — 판정·풀이·검증·거름·망침·도구 반복 칸) = gc-5, 단계 3(공통 명령 틀 `gencli`·공통 검사 `gencheck`·`GenParamsBase`·`RunEnvMixin`·`compare`) = gc-6, 판정 방식 비교 명령(`audit_import`·`rejudge`·`judge_compare`) = gc-7,
#: 판정 비교 회차 4 고침(judge_compare 채택률 점 추정·품질 갈래 채택률 기록만·추가 라벨 대상 고르기·새 통과분 라벨 판 잇기 `origin.item_id` — D2-0486 ③) = gc-8,
#: SFT 생성기(sftgen) 엔진 판 — 여러 단계 묶음의 앞 단계 글 되살리기(망침 칸 E1·판정 다시 하기 후보 `steps` E2·판정 입력 sha 에 앞 단계 글 GE136)·
#: 여러 단계 호출 칸 `gen.<단계>` 의 정렬·계수·검사(gencli·measures·gencheck)·도구가 쓰지 않는 공통 칸(`self_check_tool`)을 갖지 않는 생성기 = gc-9(docs/tools/sftgen.md §6.3).
#: 보존 목록 줄 넘기기(`GenTool.held_units` — 문서째·조항 단위 보존을 가른 `HeldUnits` 를 `prepare` 에, 기본 꺼짐이라 옛 도구 동작 같음 — D2-0494) = gc-10.
#: 대량 생성(사람 결정 D2-0498) — `scope = all` 구현(gen.use = train · 생성 모델 라이선스 검사)·생성 범위 고르기(`selection` — 해시 몫 `part`·원천별 부분 몫 `subsets`·
#: 경찰 소관 거름 `police_ministries`·원천 필드 거름 `src_filters`, 공통 파라미터 — 기본값이면 옛 동작)·동시 단위 수 파라미터 `concurrency` = gc-11.
#: 인증 머리 검사(`gen.no_secrets`)를 실제 머리·토큰 꼴로 좁힘 — 옛 `Bearer\s+…{8,}`(대소문자 무관)가 판정 모델의 영어 추론에 나온 「bearer securities」를 잡아
#: 논문 대량 시범이 사후 검사에서 실패(2026-11-18) = gc-12(요청 바이트·호출 열쇠 불변, 사후 검사만).
#: 주 입력 일반화(`GenTool.main_input`·`main_lineage`·`input_label` — 자리가 문서인 생성기, casegen 계약 §14.3 ①)·목록 글 칸(`steps[].text_json`) = gc-13
#: (기본값이면 옛 동작 — 요청 바이트·호출 열쇠·산출 불변, 옛 판 사본을 쥔 도구는 그대로).
#: 기출꼴 거짓 보기 생성기(examgen — docs/tools/examgen.md §4·§12 EG2e): 단계별 생성 샘플링(`steps[].sampling: judge` — 생성 모델의 눈 가린 판정 단계를 판정 칸 계약 상수로)·
#: 판정 칸 코드 대조 플러그인(`plugins.judge_check` — pass 를 도구 규칙으로 `c2.<이름>` 탈락)·C1 피드백이 None 이면 고쳐 쓰지 않음 = gc-14
#: (선언·플러그인이 없으면 옛 동작 — 요청 바이트·호출 열쇠·산출 불변. 사본 동기화는 examgen 만).
#: 단계 켬/끔(`steps[].when: {param: 이름}` — examgen 참 보기 판정 단계를 원천별로 켬, docs/tools/examgen.md §17 EG2b): 거짓으로 풀린 단계는 호출·검사 없이 건너뜀
#: (칸 이름·시드 식은 전체 단계 목록 기준 그대로)·첫 호출 길이 measure 는 켜진 첫 단계 칸 = gc-15(선언이 없으면 옛 동작 — 사본 동기화는 examgen 만).
#: 판정 보정 고침 2회차(examgen 채택 규칙 판 2 — docs/tools/examgen.md §20.11 E1): 단계 반복 표(`steps[].votes: k` — 첫 호출이 그 단계 검사를 통과하면 같은 요청 바이트로
#: k − 1 번 더 부름, 배정 「r<k>」 씨앗 · 구조 출력 묶음은 `ctx.state.memo["votes"]` · 반복 호출에도 내장 c1.* · 단위 줄 시도에 `votes` 열쇠 칸)·
#: 판정 결정 훅(`plugins.judge_decide` — 판정 칸 최종 결과를 모델 verdict 대신 도구 규칙이 정함, verdict fail 도 pass 로 둘 수 있음) = gc-16
#: (선언이 없으면 옛 동작 — 요청 바이트·호출 열쇠·산출 불변. 사본 동기화는 examgen 만).
GENCORE_VERSION = "gc-16"
CLEAN_RULE = "clean-gen-1"
#: 호출 칸 이름(`CallCtx.cell` — 시드 식에 들어가므로 바꾸면 지난 장부 재생이 깨짐)
CELLS = ("gen", "judge", "roundtrip", "probe")


def cell_base(cell: str) -> str:
    """호출 칸의 갈래 — 여러 단계 묶음의 생성 칸 `gen.<단계>` 는 `gen`(gc-9). 그 밖은 그대로."""
    return "gen" if cell.startswith("gen.") else cell


def cell_rank(cell: str) -> int:
    """호출 기록 정렬 순위(`CELLS` 순) — `gen.<단계>` 는 `gen` 과 같은 순위(같은 시도 번호 안에서는 차례·열쇠로 갈림). 모르는 칸은 ValueError."""
    return CELLS.index(cell_base(cell))


def bind(*, frame: Any = None, manifest: Any = None) -> None:
    """도구가 자기 모듈을 엔진에 넣는다 — 실행 틀(`_frame`)·manifest 사본(산출 확정). 여러 번 불러도 같다.

    사실 검사(`factcheck`)는 단계 2 에서 엔진 안으로 옮겨 와 더는 주입하지 않는다."""
    from . import bound, output  # noqa: PLC0415

    output.bind(frame=frame, manifest=manifest)
    bound.bind(frame=frame, manifest=manifest)


def gencore_tree() -> str | None:
    """이 엔진 사본의 tree_digest — 도구 안 사본 폴더의 `VENDORED.json` 에서 읽음(정본 자리에는 그 파일이 없어 None). 산출 정체(engine_versions)에 든다."""
    import json  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    p = Path(__file__).with_name("VENDORED.json")
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8")).get("tree_digest")
