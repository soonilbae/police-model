---
name: examgen-eg2b
description: examgen EG2b — 엔진 HeldUnits 속성이 부를 때마다 재계산(닻마다 부르면 풀×보존줄), YAML `on:` 은 참·거짓 열쇠, spine 어휘 시험이 types 의 verdict·법령 막음, 참 후보를 채택 닻에 묶으면 표본은 주제째
metadata:
  type: project
---
EG2b(2026-11-26) 회차에서 배운 것:
- **표본 실행이 풀 크기에 비례 이상으로 느리면 cProfile 을 먼저**(EGPROF 로 자식 프로세스에 `-m cProfile -o`, SIGINT 로 끊어도 덤프됨). 원인은 「풀 읽기·이웃 대조」 추측이 아니라 엔진 `HeldUnits.whole_docs`·`items`(@property — 부를 때마다 보존 줄 수십만을 다시 훑음)를 닻마다 부른 것 — 법령 12,318 × limit 300 이 17 분+ → 색인 한 번 지어 10 초.
- **YAML 1.1 은 `on:` 열쇠를 True 로 읽는다** — 묶음 선언 새 칸 이름에 on/off/yes/no 쓰지 말 것(엔진 loop.on 은 pop(True) 로 되살리는 우회가 이미 있음). gc-15 는 `steps[].when`.
- **spine 어휘 시험(test_spine_has_no_domain_vocabulary)이 types.toml 주석·record 까지 본다** — 「법령·판례·경찰」과 도구 이름(verdict!)이 걸림. 레코드 칸 이름 verdict → outcome. EG1 의 768 줄 주석은 이미 걸려 있음(기준 트리에서도 실패 — 내 탓 아님을 base_tree 로 확인).
- 도구 판(version) 올림은 uv.lock 판까지 시험이 대조 → contract_version 만 올리고 도구 판은 그대로.
- 표본 examgen 산출을 받는 trainset sheet·exam_gen 은 `inputs.not_sample` 로 막힘 → dry.py 에 EXLIMIT(받은 거짓 상한), 가짜 관문 통과로 레코드까지 보려면 EXMAXUP=1.0·EXSAMPLEN 작게.
- 참 보기 후보를 「거짓이 채택된 닻」으로 묶으면 sha 순 표본은 주제마다 흩어져 문항(주제 안 단위 넷)이 거의 안 나옴(교재 가짜 채택 326 → no_topic_group 199) → true_vet 켬일 때 닻 차례 앞에 주제 해시(eg-anchor-2).
- 가짜 손잡이 두 개를 같은 해시(sha 앞 8 자리 % 100)로 걸면 작은 쪽이 큰 쪽 부분집합이라 한쪽 경로가 0 건 — 실데이터 건조 실행에서 경로마다 소금을 달리할 것.
- 실행 중인 bash 스크립트를 sed -i 로 고쳐도 도는 쪽은 옛 inode 를 읽음(새 줄은 다음 실행부터).
**Why:** EG-w 배선·시범과 다른 생성 도구가 같은 엔진 속성·묶음 칸을 쓸 때 같은 함정.
**How to apply:** 엔진 속성을 고리 안에서 부르기 전 @property 인지 보고, 묶음 YAML 새 열쇠는 예약어를 피하고, types 주석에 분야 낱말을 쓰지 않는다. [[exam-eg1-pool-gen]] [[feedback-measure-memory-as-process-tree]]
