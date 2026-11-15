---
name: project-qagen-recheck-unswap
description: qagen 사후 재검사(qg.recheck) 거짓 진술 역치환 실패 — 바꾼 값이 법령 이름에도 있으면 두 번; 장부 sha 로 후보 고름·오프라인 사후 검사 재생법
metadata:
  type: project
---

2026-11-15 qagen_confirm2 사후 검사 실패 1건: 거짓 참거짓 진술을 `swap_in_statement(final, to, from)` 로 되돌리는데 바꾼 값(「지구대장 등」)이 모델 참 진술의 법령 이름(「지구대장 등 직인 관리규칙」)에도 있어 두 번 → None → 거짓 진술 그대로를 검사. 묶음 크기 2·주제 이름 끔·qg.align 과는 무관(조율자 가설 빗나감).

**Why:** 생성 때 C1 은 모델 글, 사후 검사는 레코드에서 다시 지은 글로 돌아 입력이 갈림. 역함수가 유일하지 않은 변환은 사후 검사에서 늘 이 꼴로 깨진다.
**How to apply:** 레코드에서 생성 글을 다시 지을 땐 후보 전부 + 단위 장부 시도의 `text_sha256` 으로 고른다(`qakit.unswap_candidates`). 오프라인 재생은 `checks.post_items(레코드 _tmp, output, params, {"units": 단위 _tmp})` — 레코드와 단위 장부는 서로 다른 `_tmp-*` 에 있음(mtime 으로 짝 찾기), 읽기만 하므로 output 쓰기 없음. 판 번호를 안 올려야 `_partial/<key_u>/calls` 재사용. 워크트리 격리 에이전트는 스크립트를 워크트리 `work/` 에 두어야 함(공유 경로 Write 거부). [[project-qagen-v35-align-topic]]
