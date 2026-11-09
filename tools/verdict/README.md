# pmodel-verdict

판정 통계(묶음 bootstrap·McNemar mid-p·Wilson·Jeffreys·층화 배분) · 작동특성 · 사전 등록 · 판정 — 독립 도구(사람 결정 D2-0392 ①). 계약·근거: [`docs/tools/verdict.md`](../../docs/tools/verdict.md), 공통 규약 [`docs/design/vertical-slice.md`](../../docs/design/vertical-slice.md).
CPU·numpy 만(GPU 없음, 네트워크 없음). 세 명령이 같은 통계 코드(`stats.py`·`table.py`·`judge.py` — **분석 코드 고정 대상**)를 쓴다.

| 명령 | 입력 → 산출 |
|---|---|
| `oc` | 보존 ID 목록 v0.1(`id_registry`, purpose = study) + config → `oc_table`(`oc.json`) |
| `prereg` | `oc_table` + 보존 ID 목록 + config → `preregistration`(`prereg.md`·`prereg.json` — 16 항목·분석 코드 sha256·config 사본·가짜 자료 판정) |
| `judge` | 승인된 `preregistration` + 문항 단위 점수(`gate.jsonl`·`curve.jsonl`·`bpb.jsonl` — 문항 글 칸 없음) → `outcome_record`(`record.json`) |

```bash
# spine 이 띄우는 꼴(도구 단독 실행도 같음). params.json = {bundle_version, params, origin, recipe, outputs{oc|prereg|verdict: 이름}}
.venv/bin/python -m pmodel_verdict oc --params params.json --out output --run-dir output/_dev_runs/verdict.oc
.venv/bin/python -m pmodel_verdict judge ... --precheck-only              # 시작 전 검사만
.venv/bin/python -m pmodel_verdict postcheck output/verdict/<이름>/<id12>   # 산출물 단독 재검사(판정은 독립 재셈)
.venv/bin/python -m pmodel_verdict toolspec --check                        # [parameters]·errors·measures 사본 ↔ tool.toml
```

- **독립 재셈**: `recheck.py` 는 `stats`·`table`·`judge`·`oc` 를 import 하지 않는다(정적 시험 VD-10). bootstrap 구간은 같은 시드·같은 난수 줄을 순수 파이썬 반복으로 다시 돌려 **비트까지** 같아야 한다.
- **동결**: 사전 등록은 불변 산출물이고 서명은 `pmodel decide` 승인이다. `judge` 는 지금 분석 코드 sha256·config 값·점수의 문항 id 집합·계보를 사전 등록과 다시 대조하고 어긋나면 `prereg_mismatch`.
- **numpy**: 판 2.3.5 로 고정(`uv.lock`) — 난수 줄(PCG64)이 판에 묶이므로 실행 기록(`versions.numpy`)에 적는다. 오프라인 환경에서는 uv 캐시에 cp314 휠이 없어 `uv sync` 에 네트워크가 한 번 필요하다.
- 작동특성 `oc` 의 전체 실행(반복 하한 100,000·20,000, 가정 격자 12칸 × 시나리오 6)은 한 장비에서 약 20분(CPU 한 코어, 판정 몫 3과제 × 1,000문항 가정).
- 2026 시험 문항 원문은 어디에도 없다 — 문항 id 와 sha256 만.
