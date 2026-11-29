---
name: project-cpt-tp-impl
description: cpt TP-impl(2026-11-29, D2-0812) kernel_determinism — 점검 ⑦ 이 ⑥ 의 t_det 를 빌려 씀(종단 시험만 잡음)·실행 열쇠는 소스 지문만 갈림(성분 대조 방법)·손잡이와 파라미터 분리
metadata:
  type: project
---

cpt 파라미터 `kernel_determinism`(bitwise 기본 · tolerance) 구현 회차(docs/tools/cpt.md §15.40).

- **숨은 결합**: preflight.py 점검 ⑦(마스킹 처리량)이 ⑥ 의 `t_det`(= 본 run 2 회 걸음 시간)를 「켬 쪽」으로 빌려 썼음. ⑥ 을 함수로 빼고 켬/끔을 뒤집자 NameError — 빠른 단위 시험은 못 잡고 **CPU 두 순위 tolerance 점검 종단 시험**이 잡음. ⑦ 은 본 run(r2) 시간을 직접 읽게 고침.
- **손잡이 ≠ 파라미터**: 비교 run 조건을 `not deterministic` 으로 쓰면 PMODEL_CPT_BREAK=nondeterministic 일 때 기본 점검의 3 회 run 이 「켬」으로 바뀜(음성 대조 동작 변경). 비교 조건은 파라미터로만 가르고 손잡이는 켬을 막기만.
- **열쇠 확인 방법**: spine `recipe.plan_stage`(쓰기 없음)로 HEAD 사본 뿌리·작업 사본 뿌리에서 세 단계 성분을 셈 → source_digest 밖 성분 모두 같음, run_key 는 소스 지문만큼 갈림 → status 는 끝난 run 을 「끝남(호환)」. 도구 쪽은 실제 _runs/*/params.json 으로 params_hash·resolved_body·equipment 를 두 코드로 셈 → 파일 바이트 같음. 열쇠 성분 params 는 cache_ignore 칸(gpus 등)이 빠져 있어 TrainParams 로 다시 읽으려면 채워야 함.
- 그림자 루트(make_shadow.py — _index·_registry·_runs/cpt_* 사본, 나머지 링크) + 두 뿌리에 pmodel.toml·main 의 config.local.yaml 사본.

**How to apply:** 점검(preflight) 측정 칸을 고칠 땐 같은 run 결과를 다른 점검이 빌려 쓰는지 grep(`t_det`·`r2` 류) 먼저, 그리고 tolerance/여러 장 종단 시험을 꼭 돌림. [[feedback-negative-control]] [[project-cpt-pt5-impl]] [[project-cpt-c6-ln]]
