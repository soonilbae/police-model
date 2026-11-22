---
name: project-respgen-registry-entry
description: respgen 등록부 통째 받기 결함(D2-0642 ①) 고침 — 칸 선언(GenModel 선례)으로 extra 금지 유지·음성 대조 두 방향·status 그림자 루트는 pmodel.toml 상대 경로 함정
metadata:
  type: project
---
2026-11-22 respgen `ModelEntry` 가 등록부 생성 끝점 칸(chat_template_kwargs·request_fields·thinking.reasoning_channel)을 거부 → 칸을 선택으로 선언(pmodel_gen GenModel 과 같은 꼴), extra 금지 유지.

- **Why:** extra 무시로 풀면 오타 칸도 조용히 통과 — 음성 대조를 두 방향(옛 모델로 되돌림 → 받음 시험 실패 / extra ignore → 오타 시험 실패)으로 돌려 둘 다 잡히는지 보였다.
- **How to apply:** 등록부(base_model.models)를 통째로 받는 도구는 실제 config 키 전수(yaml 로드해 칸 합집합)로 모델을 대 보라. 작은 fixture 등록부만으론 못 잡음.
- status 전후: 진짜 /DATA/police-model/pmodel.toml 을 사본 트리에 복사하면 output_dir 이 상대("output")라 빈 루트를 봄 — 그림자 루트(shadow.sh: 산출 폴더 symlink, _registry·_index 복사)를 가리키는 pmodel.toml 을 따로 써야 한다. status 한 번 3분+ — 백그라운드로.
- 하네스: `cd 워크트리 && python -c "..."` 여러 줄 명령이 거부됨 → 스크립트 파일을 tmp 에 쓰고 실행.
