"""묶음(청크) 실패의 분류 — 계약 판 12(ingest.md §17.3 ①).

워커 프로세스에서 올라오는 예외를 오류 이름으로 가른다(표는 §17.3 ①):
원천 읽기 예외(`InputReadError` — 레코드 반복자·파일 열기) → input_read_failed, id 모호함(`IdAmbiguous`) → record_id_ambiguous,
산출 쓰기 예외(OSError — 공간 없음·할당량은 disk_full, 그 밖은 output_not_writable), 그 밖 internal_error.
예외 클래스는 워커에서 pickle 되어 올라오므로 인자 하나(문자열)만 받는다.
"""
from __future__ import annotations

import errno
from typing import Any

_NO_SPACE = {errno.ENOSPC, errno.EDQUOT}


class InputReadError(Exception):
    """원천 파일을 읽다가 낸 예외(반복자 자체) — 레코드 하나의 형식 오류가 아니라 파일을 읽지 못함."""


class IdAmbiguous(Exception):  # noqa: N818 — 계약 용어(record_id_ambiguous)
    """레코드 id 가 모호함(§17.3 ⑤) — 앞 칸 값에 ':' 가 있거나 겹침 접미사가 다른 레코드의 원래 id 와 같음."""


def classify(exc: BaseException) -> str:
    """예외 → 오류 이름(tool.toml [errors])."""
    if isinstance(exc, InputReadError):
        return "input_read_failed"
    if isinstance(exc, IdAmbiguous):
        return "record_id_ambiguous"
    if isinstance(exc, OSError):
        return "disk_full" if exc.errno in _NO_SPACE else "output_not_writable"
    return "internal_error"


def brief(exc: BaseException) -> str:
    """예외 종류와 첫 200자(status.json failed_chunk.error)."""
    return f"{type(exc).__name__}: {exc}"[:200]


def locator(job: dict[str, Any], stage: str, name: str) -> dict[str, Any]:
    """실패한 묶음의 자리 {stage, chunk, file, start, stop, error 제외} — file = 원천 상대경로(그 묶음의 첫 파일),
    start·stop = 그 파일 안 레코드 위치 [start, stop)(0 부터). 모양을 모르는 묶음은 null."""
    file = start = stop = None
    f = job.get("file")
    if "_where" in job:                           # raw 묶음 — 원천 파일 목록의 구간(file = 그 묶음의 첫 파일)
        w = job["_where"]
        return {"stage": stage, "chunk": name, "file": w["file"], "start": w["start"], "stop": w["stop"]}
    if isinstance(f, dict):                       # 판 9 어댑터 — (파일, 레코드 구간) 묶음
        file, start, stop = f.get("rel"), job.get("start"), job.get("stop")
    elif job.get("plan") is not None and job.get("sel"):   # 옛 QA 어댑터 — 계획의 파일 번호 묶음
        sel = job["sel"]
        file, start, stop = job["plan"][sel[0]].get("rel"), sel[0], sel[-1] + 1
    elif job.get("files"):                         # 옛 text 어댑터 — 파일 목록 묶음
        fl = job["files"]
        file, start, stop = _rel(fl[0][0], job.get("corpus")), 0, len(fl)
    elif job.get("path"):                          # 판례 — 파일 하나의 행 묶음
        file = _rel(job["path"], job.get("corpus"))
        b = job.get("batch")
        start, stop = (None, None) if b is None else (b, b + 1)
    return {"stage": stage, "chunk": name, "file": file, "start": start, "stop": stop}


def _rel(p: Any, corpus: Any) -> str:
    s = str(p)
    c = str(corpus) if corpus else ""
    return s[len(c):].lstrip("/") if c and s.startswith(c) else s
