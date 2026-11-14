---
name: project-rephrase-v213-consolidation
description: rephrase 판 2.13 규칙 정리 — 공용 factcheck 를 안 건드리고 rephrase 전용 rpcheck 층에서 합치기·기록만·삭제, 재생이 정리안 수치와 정확히 맞은 방법·함정
metadata:
  type: project
---

rephrase 판 2.13(D2-0469): 검사 28→23(합친 id 만 c1 표), fluency c·E3·W2~W7·G7 기록만, diversity_mode record, 판정 점검 13→7.

**Why:** factcheck.py·gencore.py 가 qagen 과 바이트 같은 사본이라 동시에 다른 작업자가 qagen 을 고치는 중 — 공용을 못 건드림. 그래서 `rpcheck.py` 가 FC.check_* 를 불러 부분(Part)으로 모으고 merge() 가 합침(켜짐·기록만 처리). 옛 이름은 `fact_checks` 별칭(`params.canonical_fact_checks`, `units.CHECK_SHORT`)만 두고 c1 표·measure 는 합친 id 만.

**How to apply:**
- 재생 두 틀을 먼저 만든다(수정 전에 옛 코드 `git archive HEAD` 사본으로 기준값): ① 개발 묶음 220건을 `U.run_fact_checks(env, unit, out)` 로(SimpleNamespace env, `U.RunEnv.enabled_checks(env)` 호출) ② 파일럿 호출 장부에서 원문(<원문>)·마지막 시도 글(응답 tool_calls 인수 text → `G.clean_generated` → sha 가 attempt.text_sha256 과 같은 것)을 복원해 재판정. 옛 코드가 장부의 c1_failed 와 551/551 같으면 틀이 맞음. 정리안 수치(69·53→67·52→62·26, 149→145→82)와 정확히 일치.
- 정리안의 W8(인용 뒤 풀이 대조)은 「유지」라 했지만 시뮬레이션은 급·대상이 된 인용 갈래까지 뺐다 — 수치(안 A 적중 −2 = R015·R017)에 맞추려면 W8 탈락은 권장·완곡 갈래만.
- 탈락 안 하는 갈래의 되돌림 줄은 FC.explain_failure 줄에서 문구로 걸러냄(`기대 어체는`·`원문에 없는 사람 이름`·`풀이·인용에 그대로 남기십시오`·인근·부근 라벨) — FC 문구가 바뀌면 깨지니 시험이 고정.
- 시험 헬퍼가 `-I` 에서 PYTHONPATH 를 무시하므로 재생 스크립트는 `python -B`(데이터는 jsonl 이라 안전). 워크트리 하네스는 `cd ... && git ...` 합성 명령·`cat <<EOF >` 를 거부하니 python3 -B - <<'PYEOF' 나 Write 로 스크립트 파일을 만든다.
- 합치면 fluency 의 truncation·joined 부분이 늘 pass 를 내 짧은 글도 skip 이 아니라 pass(알려진 차이).
- 하위 규칙의 표현상 통합(N3~N8·G2~G6·S4~S6)은 공용 factcheck 안이라 보류 — 동작 불변이라 보고에만 적음.
