---
name: feedback-registry-entry-is-run-param
description: 모델 등록부 항목에 칸을 더하거나 바꾸기 전에 — 항목 전체가 each_model run 의 model 파라미터(ckpt·eval 에서 cache_ignore 아님)라 이미 반입한 모델 항목을 건드리면 그 run 들이 모두 낡음; 짝·선택 같은 관계는 등록부 밖 새 키로
metadata:
  type: feedback
---
`packages/pmodel-core/src/pmodel_core/eachmodel.py` 의 `model_param` 은 등록부 항목을 **통째로** run 파라미터 `model` 에 넣는다. ckpt·eval tool.toml 은 `model` 을 cache_ignore 하지 않음(mix 만 함) → `qwen3-8b-base` 처럼 반입·관문·기준점·토큰 셈이 끝난 항목에 `instruct_pair` 하나만 채워도 그 run 열 개 남짓이 「낡음」. 반대로 「모델 미정」으로 막힌 항목(repo null)은 채워도 낡을 산출이 없음(status 이유 문구만 바뀜 ㉠ 2026-11-21).

**Why:** 2026-11-21 D2-0579 [1] 「공식 지시 모델 등록·기반과 짝」 반영 때 status 전후 대조 전에 코드에서 발견. 짝은 새 키 `base_model.instruct_pairs`(등록부 밖)로 두고 등록부 칸은 「옛 자리」로 표시해 해결.

**How to apply:** 등록부를 고치기 전 `pmodel status --json` 에서 그 이름의 run 상태부터 본다(done 이면 항목 불변). 관계·선택(짝·배포 출발 모델 등)은 등록부 밖 새 키로. 함께 볼 것: mix 의 읽지 않는 키 거부 장치는 `cpt.replay_ratio*`·`sft.mix`·`sft.general_*`·`experiments.arm_params` 등을 소유 접두로 쥐므로 그 아래 새 키는 주석으로만(tools/mix/tool.toml `[config_reads] owned`). 후보 모델의 구조·크기는 이 기계 HF 캐시(`~/.cache/huggingface/hub/models--*/snapshots/*/config.json`·`model.safetensors.index.json` total_size)로 원격 없이 잴 수 있다. 관련 [[feedback-registry-dotted-names-cf1]] [[feedback-config-value-frozen-by-split-test]] [[feedback-unread-config-guard-design]]
