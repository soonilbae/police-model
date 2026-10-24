---
name: feedback-verify-baseline
description: 선언·설계 문서를 고친 뒤 돌리는 확인 셋 — dryrun 은 샌드박스에서, selftest 는 남의 편집과 겹치면 무관하게 깨진다
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

선언이나 설계 문서를 고친 뒤 돌리는 것:

```
DSM_ARTIFACT_ROOT=$(mktemp -d)/artifacts python3 pipeline/dsm dryrun   # ★ 샌드박스에서
python3 pipeline/dsm status
python3 pipeline/dsm plan <내가 고친 스테이지>
bash pipeline/selftest.sh        # 합격/불합격 — 기준선은 그 세션에서 직접 뜬 값
```

**★ 진짜 아티팩트 루트에서 `dsm dryrun --force` 를 치지 마라.** 2026-08-28 에 검사자가 그렇게 쳐서 **도는 중인 `s01_acquire` 위에 STUB 17건이 얹혔고** `dsm status` 가 17개 전부 "예행용 가짜"로 바뀌었다(`dryrun --clear` 로 복구). `--force` 없이 치면 진짜 산출이 있는 스테이지에서 "덮어쓰지 않는다"며 거부하는데 **그 거부가 정상 기준선이다** — 회귀로 오독하지 마라. 끝까지 흐르는 것을 보고 싶으면 `DSM_ARTIFACT_ROOT` 를 임시 디렉토리로 두고 친다. `selftest.sh` 는 스스로 샌드박스를 파므로 그냥 돌려도 된다.

**★ selftest 불합격이 내 것이 아닐 수 있다.** `tool-builder` 가 `dsm_core/` 를 동시에 고치는 중이면 로드가 몇 분 동안 깨진다(실측: `run_when` 을 매핑→목록으로 옮기는 사이 `validate` 가 `AttributeError` 로 섰다). 그 창에 걸린 `dsm run` 계열 검사가 무더기로 FAIL 로 찍힌다. 그리고 selftest 마지막의 «계약·선언이 시작과 같다» 는 **내가 도중에 파일을 고쳐도** FAIL 이 된다(시작·끝 지문 대조).

**Why:** 위 셋은 전부 "내 변경과 무관한 실패"인데 보고에 섞이면 받는 쪽이 없는 문제를 고치러 간다.

**How to apply:** 고치기 **전에** 기준선을 받아 두고, 편집이 **끝난 뒤** 한 번 더 돌려 대조한다. 재실행 중에는 저장소 파일을 건드리지 않는다. 그래도 남는 실패는 「어느 검사가 · 무엇 때문에 · 내 변경과 무관하다고 보는 근거」까지 적어 보고한다.
