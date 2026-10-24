---
name: feedback-new-asset-gate-closure
description: 새 선언·자료를 만들 때 반드시 돌리는 두 폐포 검사 — frozen 게이트가 요구하는 측정값, 그리고 배분↔라우터 대응
metadata:
  type: feedback
---

> **v1(dsm) 에서 이식한 교훈(2026-10-15).** 경로·명령(`dsm …`, `contracts/`, `stage.yaml`, `SP*/`)은 v1 것이다. v2 대응: `pmodel …`, `recipes/police/`, `tool.toml`·`types.toml`, `docs/`. 원칙만 가져가고 경로는 v2 로 읽는다.

스테이지의 **새 선언이나 자료(프롬프트·스키마·템플릿)를 만들면**, 내용을 다 쓴 뒤에
반드시 두 가지 **폐포(closure) 검사**를 돌린다. 둘 다 기계로 30초면 돈다.

**① frozen 게이트가 요구하는 측정값에 대응 절차가 있는가**

```
grep -n "id:" -A2 contracts/gates.yaml   # g_<stage> 의 규칙 목록
# 각 규칙의 expr 에 나오는 측정값이 새 자료 어디에서 만들어지나
```

`g_augment` 는 `frozen: true` 인데 규칙 `self_consistency: teacher_agreement_n5 == True`
가 있다. 프롬프트 자료 21개 어디에도 n=5 절차가 없었고, 게다가 그 자료가 정한
샘플링(생성기 seed 고정 · 검증기 greedy)으로는 **다섯 번 뽑으면 다섯이 같아** 다수결이
항상 참이 된다 — 규칙이 살아 있는 채로 아무것도 못 거른다.

**Why:** 이 저장소가 반복해서 당한 실패형은 "규칙이 사라지는 것"이 아니라
**"규칙은 남고 평가만 조용히 무의미해지는 것"** 이다. 게이트가 PASS 를 내므로
아무도 눈치채지 못한다. frozen 게이트는 내가 못 고치므로 **고르지 말고 미결로
자료에 적어 둔다** — 선택지와 각각의 비용을 함께.

**② 배분에 이름이 있는 형식·단위를 라우터·선행 단계가 열 수 있는가**

```
배분에 든 것 ∖ (라우터가 여는 것 ∪ "열지 않는 사유"가 적힌 것) == ∅
```

s03 프롬프트에서 라우터가 못 여는 형식 여섯이 남았고, 그 몫이 SFT 배분의
**0.48**(내가 `purpose_profiles.sft.target_mix` 에서 직접 합산)이었다. 설계가
"라우터 결과에만 배정"이라 못 박아서, 안 고쳤으면 SFT 물량 절반이 실행 시점까지
조용히 비어 있었다. **실측이 아니라 파일 하나로 판별됐어야 하는 종류의 구멍이다.**

**③ 그 게이트의 변수를 도구가 정말 보고 있나 — 눈으로 세지 말고 도구에 물어라**

```
python3 -c "import sys;sys.path.insert(0,'pipeline');from dsm_core import gates as G;print(G.required_vars(G.load_gates()['<게이트id>']))"
```

**`gates.yaml` 에 적힌 변수가 전부 나오지 않을 수 있다.** `_rule_exprs` 는 `rules`
에서 **`expr` 키를 가진 dict 와 순수 문자열만** 훑는다. 다른 모양(`if:`/`then:`/
`select:`)으로 쓴 규칙은 **레지스트리 검사를 통째로 빠져나간다** — 변수가
`measurements.yaml` 에 없어도 그래프가 정상으로 선다. 2026-08-28 `g_select` 에서
판정 변수 셋이 `gates.yaml` 밖 어디에도 없는 채로 있었고, 그 게이트가
`frozen: true` 이자 논문 RQ 사슬의 뿌리였다. **D-0093 이 `g_track` 감시 변수 여섯을
잡아낸 바로 그 검사에 남아 있던 구멍이다.**

**How to apply:** 자료를 다 쓴 직후, `contract-auditor` 를 부르기 **전에** 내가 먼저
돌린다. 그리고 그 폐포 검사 자체를 자료 안에 한 줄로 적어 둬야(`not_routed` 처럼
사유를 적는 칸을 만들어야) 다음 사람도 같은 검사를 돌릴 수 있다.
관련: [[feedback-verify-baseline]] · [[feedback-verify-relayed-numbers]]
