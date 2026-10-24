---
name: feedback-worker-process-orphans
description: 파일별 작업 프로세스는 ProcessPoolExecutor(forkserver) 말고 subprocess + PR_SET_PDEATHSIG 로 — 부모가 죽으면 고아가 남고, ruff --unsafe-fixes 는 print 를 지운다
metadata:
  type: feedback
---

파일 하나 = 작업 하나 격리를 `ProcessPoolExecutor(mp_context=forkserver, max_tasks_per_child=1)` 로 지으면 두 사고가 난다(hwp2md 2026-10-23 ㉠):
① `__main__.py` 가 `if __name__ == "__main__":` 가드 없이 `main()` 을 부르면 forkserver 가 __main__ 을 다시 불러 **명령 전체를 다시 돈다**.
② 부모가 `os._exit`·kill -9 로 죽으면 forkserver·작업 프로세스가 고아(ppid 1)로 남아 표준 출력을 쥐고 있어 셸 파이프(`| tail`)가 끝나지 않는다 — 재개 시험이 「멈춤」으로 보인다.
해법: 파일마다 `subprocess.Popen([sys.executable, "-m", "<pkg>._worker", job.json, out.json], preexec_fn=prctl(PR_SET_PDEATHSIG, SIGKILL))`, 결과는 파일로. 엔진 호출에도 같은 preexec + start_new_session.

**Why:** 「일부러 죽였다 재개」 시험(16.6 GPU-h 사고 대비)이 이것을 잡았다 — 정상 경로만 돌렸으면 못 봤다.
**How to apply:** 작업 프로세스를 띄우는 모든 도구. 죽인 뒤 `ps` 로 남은 프로세스 0 을 보고에 넣는다. 그리고 `ruff check --fix --unsafe-fixes` 는 T201 위반 `print` 를 **지워** 운영자 알림이 사라진다(그 뒤 `import sys` 도 지움) — unsafe fix 뒤에는 diff 를 꼭 본다. 관련: [[feedback-negative-control]]

추가(2026-10-23 파일럿 ㉠): 작업 프로세스 안 시간 상한을 SIGALRM 으로만 걸면 긴 C 호출(zip 멤버 풀기·큰 XML 한 번에 파싱) 동안 신호가 처리되지 않아 상한을 못 지킨다 — 60초 상한 XLSX 하나가 부모 안전 상한(240초)에서야 끝났다. 파이썬 판독기에도 프로세스 단위 상한(부모가 그 작업만 죽임)을 상한값 그대로 두는 편이 맞다.
