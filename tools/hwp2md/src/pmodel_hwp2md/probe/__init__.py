# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, N806 — 모듈 한 글자 별칭(M·E·H·B·D·P)·계약 예외 이름(Fail·MapFail …)·검사 모음 변수(P·L)
"""행동 대조 탐침(docs/tools/hwp2md.md §4.1 ③) — 합성 HWPX(원천 글자 없음, `rhwp scaffold`+`edit` 로 지은 머리말·각주·쪽 나눔·표·
`| * <br>` 글자) 를 이 계약이 쓰는 rhwp 명령으로 돌린 출력의 digest 가 PROBE_DIGEST 와 같아야 함. 판을 올리면 함께 바꿈.

digest = sha256(명령 이름 + 끝 코드 + 정규화 출력 …) — 정규화: JSON 봉투의 경로 칸(source·output·outputDir·assetsDir·pages[].path)을 지우고,
파일 출력은 내용 그대로(DocLang XML 의 `<src uri>` 는 고정 상대경로 `assets` 를 줌).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from .. import engine as E

PROBE_FILE = Path(__file__).with_name("probe.hwpx")
PROBE_DIGEST = "sha256:c0245eb3012bd0b1993363cac482e3d761574d730ea3ac578b6e5cf96280eca4"
_PATH_KEYS = ("source", "output", "outputDir", "assetsDir")


def _norm_json(b: bytes) -> bytes:
    try:
        d = json.loads(b.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return b

    def strip(x):  # noqa: ANN001, ANN202
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in _PATH_KEYS and k != "path"}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x

    return json.dumps(strip(d), ensure_ascii=False, sort_keys=True).encode("utf-8")


def run_probe(exe: Path, timeout: float = 60.0) -> str:
    h = hashlib.sha256()
    tmp = Path(tempfile.mkdtemp(prefix="hwp2md-probe-"))
    try:
        os.symlink(PROBE_FILE, tmp / "input.hwpx")
        run = E.Runner(exe, tmp, timeout)
        jobs = [
            (
                "export-doclang",
                ["../input.hwpx", "-o", "doc.xml", "--assets-dir", "assets", "--json"],
            ),
            ("dump-pages", ["../input.hwpx", "--json"]),
            ("export-structure", ["../input.hwpx", "--json"]),
            ("export-text", ["../input.hwpx", "--json"]),
            ("export-markdown", ["../input.hwpx", "-o", "md", "--json"]),
            ("export-tables", ["../input.hwpx", "--json"]),
        ]
        for r in run.run_many(jobs):
            h.update(f"{r.cmd}\0{r.rc}\0".encode())
            h.update(_norm_json(r.stdout))
        for f in sorted(
            p
            for p in tmp.rglob("*")
            if p.is_file() and not p.is_symlink() and not p.name.startswith(".rhwp-")
        ):
            h.update(f.relative_to(tmp).as_posix().encode() + b"\0" + f.read_bytes())
        return "sha256:" + h.hexdigest()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
