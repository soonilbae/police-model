---
name: project-trainset-d2-0505
description: trainset D2-0505 ④⑤⑥ 회차: T9 근접 완화(주인 나눔 재사용)·115 구간 빼기 후에도 재결문 `## 이유` 관계법령 노출 잔존·MRC 중복만 판정은 문서 표시를 직접 재읽기(prep 사건은 사유 하나)·건조 실행 전후 나란히 법
metadata:
  type: project
---

trainset 회차 3 보완(2026-11-16): ④ T9 근접은 걸린 봉인 항목 주인=후보 법령일 때만 뺌, ⑤ 115 지시학습 지문의 `## 참조조문`·`## 판결요지` 빼기, ⑥ MRC 중복 지문 다시 넣기.

**알아낸 것:**
- prep 의 `_prep_events` 는 `mark_drop` 첫 사유 하나만 남겨(중복 → 평가 겹침 순) 「중복만」을 사건만으로는 못 가림 → 문서 표시를 직접 읽어 `{**mark, "dup": None}` 으로 mark_drop 을 다시 봄. QaIn·QaWorld 에 `doc_mark_of` 를 새로 배선.
- 근접 완화는 `near_owner_class` 를 재사용(회차 3 의 나눔 measure). 주인 되짚기 재료(법령 문서)가 없으면 전부 「조문 아님」이 되어 통째로 풀리므로 `owners_ready` 로 막음.
- ⑤ 후에도 정답 노출 91.9% → 24.3%: 재결문(115 재결 14,409)은 `## 이유` 안 「관계법령」 줄에 정답이 있어 헤딩 구간이 아님. 결정문에 없으므로 보고만.
- 사후 검사의 marks_recheck·near_recheck 가 도구 판정과 같은 함수를 부르지 않으면 정상 산출을 잘못 잡음 → 같은 판정 함수를 부르고 음성 대조(그 호출을 끔)로 잡힘을 확인.
- 판은 안 올림: 실산출 0 + uv.lock 수정 금지.

**How to apply:**
- 전·후 건조 실행은 `git archive HEAD tools/trainset` 사본을 /tmp 에 풀어 같은 스크립트(/tmp/ts3/ts_real3.py 꼴)로 돌려 나란히 — 열 개 동시 가능(메모리 ~120 GB, 750초).
- 하네스: 워크트리 경로가 든 heredoc·`&` 복합은 거부 — 스크립트는 Write 도구로 /tmp/ts4/*.sh 에, 기다림은 foreground until-loop(180초 뒤 자동 백그라운드).
- ruff 는 `/DATA/police-model/.venv/bin/ruff`(gen-engine env 에 없음), meaning.py·errors.py 는 sync-copies 뒤 ruff format 필요.
