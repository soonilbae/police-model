#!/usr/bin/env -S python3 -I
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201, S603, S607 — 한글 문자열은 의도, print 는 rhwp 흉내, 하위 프로세스는 의도(진짜 엔진 대행·고아 자식 흉내)
"""가짜 rhwp(test-engineer) — 진짜 엔진에 일을 넘기되, 고른 입력에서만 일부러 잘못 행동한다.

계약(docs/tools/hwp2md.md §4.1·§16): 엔진 자리는 `<work_dir>/tools/bin/rhwp` 하나이고 precheck 의 **행동 대조 탐침**이
판 문자열만 흉내 낸 가짜를 막는다. 그래서 이 가짜는 기본이 **진짜 엔진 대행**(os.execv — 탐침을 그대로 통과)이고,
「대상」 입력(sha256 으로 고름)에만 모드를 적용한다. 시험은 `<work_dir>/tools/bin/rhwp` 에 이 파일을 두고
옆에 설정 `rhwp.fake.json` 을 둔다(제품이 하위 프로세스 환경을 비워도 닿게 — 환경 변수 FAKE_RHWP_* 가 있으면 그것이 이김).

설정(JSON, 모두 선택):
  real     진짜 rhwp 경로(없으면 대행 불가 — 대상 밖 호출도 끝 코드 127)
  mode     아래 모드(기본 passthrough)
  targets  대상 입력의 sha256 목록, 또는 "*"(모든 입력 — 탐침 포함)
  sleep    hang·slow·orphan_pipe 의 초(기본 hang 3600, slow 2, orphan_pipe 30)
  code     fail 모드의 rhwp 오류 코드(기본 UNSUPPORTED_FILE_FORMAT)
  log      호출마다 JSON 한 줄(argv·cwd·대상 여부·모드)을 덧붙일 파일

모드(대상 입력에서만. version_other 는 --version 에):
  passthrough   대행만
  hang          아무것도 쓰지 않고 잠
  hang_child    손자(sleep)를 띄우고 둘 다 잠 — 부모만 죽이면 손자가 남음(프로세스 그룹 종료 시험)
  orphan_pipe   대행 결과를 다 내고 끝 코드 0, 그러나 stdout·stderr 를 쥔 손자가 sleep 초 남음
  slow          sleep 초 잔 뒤 대행
  crash         Rust panic 흉내, 끝 코드 101, 출력 없음
  fail          「오류: … 오류코드: <code>」, 끝 코드 1
  drm           fail 과 같고 code = DRM_PROTECTED
  abs_detail    fail 과 같고 메시지에 입력 절대경로·/DATA/ 경로가 듦(failure.detail 절대경로 지우기 시험)
  no_output     끝 코드 0, stdout 비움, 파일 안 씀
  warn          대행 + 표준 오류에 「LAYOUT_OVERFLOW」 경고 한 줄
  inject_c1     대행 + 출력(stdout·새로 쓴 파일)의 「지어낸」 을 「지어\\u0085낸」 으로(XML·JSON 에 담기는 C1 제어문자)
  inject_nfd    대행 + 출력의 「지어낸」 을 NFD 로
  corrupt       대행 + 출력 끝에 「<!-- fake -->」(행동 대조 탐침이 달라짐)
  escape        대행 + 작업 디렉터리의 부모에 fake-rhwp-escaped.txt 를 씀
  json_noise    대행 + dump-pages 표준 출력 앞에 JSON 아닌 경고 줄(엔진 쪽 배치 출력을 못 읽는 경우 — 감사 H56)
  backwards_widetable  대행 + dump-pages 의 쪽 번호를 거꾸로(쪽이 거꾸로 감 → 쪽 없이 다시 짓는 길) · DocLang 첫 표 첫 행 끝에
                빈 칸 표지(<ecel/>)·export-tables 첫 표 cols+1(엔진 격자 폭 > 실제 칸 — 그 길의 표 불일치, 감사 H56 r4)
  slow_layout   대상 입력의 조판 명령(dump-pages·export-text)만 sleep 초 잔 뒤 대행 — 본문(DocLang)은 빨리, 조판만 상한 넘김(D2-0193 ①)
  info_fails    `info` 가 불리면 끝 코드 1(어느 경로에서도 info 를 부르지 않는지 — D2-0193 ①). 그 밖은 대행
  kill_parent   자기를 띄운 부모 프로세스(제품의 파일별 작업 프로세스)를 SIGKILL — 작업 프로세스가 신호로 죽은 경우(D2-0187 ⑧)
  version_other --version 이 「rhwp v0.9.0」
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

SIDECAR = "rhwp.fake.json"


def _conf() -> dict:
    here = Path(sys.argv[0])
    conf: dict = {}
    side = here.with_name(SIDECAR)
    if side.is_file():
        conf = json.loads(side.read_text(encoding="utf-8"))
    for k in ("real", "mode", "targets", "sleep", "code", "log"):
        v = os.environ.get(f"FAKE_RHWP_{k.upper()}")
        if v:
            conf[k] = v.split(",") if k == "targets" and v != "*" else v
    return conf


def _input_file(argv: list[str]) -> Path | None:
    for a in argv[1:]:
        if not a.startswith("-"):
            p = Path(a)
            if p.is_file():
                return p
    return None


def _sha(p: Path) -> str:
    return hashlib.sha256(p.resolve().read_bytes()).hexdigest()


def _is_target(conf: dict, inp: Path | None) -> bool:
    t = conf.get("targets")
    if t == "*":
        return True
    return inp is not None and bool(t) and _sha(inp) in set(t)


def _log(conf: dict, **kw: object) -> None:
    if conf.get("log"):
        with open(conf["log"], "a", encoding="utf-8") as f:
            f.write(
                json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(), **kw}, ensure_ascii=False)
                + "\n"
            )


def _passthrough(conf: dict) -> None:
    real = conf.get("real")
    if not real or not Path(real).is_file():
        print("fake-rhwp: 진짜 엔진 경로(real)가 없어 대행할 수 없음", file=sys.stderr)
        sys.exit(127)
    os.execv(real, [real, *sys.argv[1:]])


def _watch_dirs(argv: list[str]) -> list[Path]:
    dirs = [Path.cwd()]
    for i, a in enumerate(argv):
        if a in ("-o", "--output", "--assets-dir") and i + 1 < len(argv):
            p = Path(argv[i + 1])
            dirs.append(p if p.suffix == "" else p.parent)
    return dirs


def _snapshot(dirs: list[Path]) -> dict[Path, tuple[int, int]]:
    snap = {}
    for d in dirs:
        if d.is_dir():
            for p in d.rglob("*"):
                if p.is_file():
                    st = p.stat()
                    snap[p] = (st.st_mtime_ns, st.st_size)
    return snap


def _run_real_and_transform(conf: dict, fn) -> int:
    real = conf.get("real")
    if not real or not Path(real).is_file():
        print("fake-rhwp: 진짜 엔진 경로(real)가 없음", file=sys.stderr)
        return 127
    dirs = _watch_dirs(sys.argv)
    before = _snapshot(dirs)
    r = subprocess.run([real, *sys.argv[1:]], stdin=sys.stdin, capture_output=True, check=False)
    after = _snapshot(dirs)
    for p, sig in after.items():
        if before.get(p) != sig:
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            p.write_text(fn(text), encoding="utf-8")
    out = r.stdout
    with contextlib.suppress(UnicodeDecodeError):
        out = fn(out.decode("utf-8")).encode("utf-8")
    sys.stdout.buffer.write(out)
    sys.stderr.buffer.write(r.stderr)
    sys.stdout.flush()
    return r.returncode


def _reverse_pages(t: str) -> str:
    try:
        d = json.loads(t)
    except json.JSONDecodeError:
        return t
    pages = d.get("pages") or []
    idx = [p.get("pageIndex") for p in pages]
    for p, i in zip(pages, reversed(idx), strict=True):
        p["pageIndex"] = i
    return json.dumps(d, ensure_ascii=False)


def _widen_first_table(t: str) -> str:
    try:
        d = json.loads(t)
    except json.JSONDecodeError:
        return t
    if d.get("tables"):
        d["tables"][0]["cols"] = int(d["tables"][0].get("cols", 0)) + 1
    return json.dumps(d, ensure_ascii=False)


def _grandchild(seconds: float) -> None:
    subprocess.Popen(
        ["sleep", str(int(seconds))], stdin=subprocess.DEVNULL
    )  # stdout·stderr 를 물려받음 — 일부러 기다리지 않음


def main() -> int:
    conf = _conf()
    mode = conf.get("mode", "passthrough")
    argv = sys.argv[1:]
    if argv[:1] in (["--version"], ["-V"]):
        _log(conf, target=False, mode=mode)
        if mode == "version_other":
            print("rhwp v0.9.0")
            return 0
        _passthrough(conf)
    if mode == "info_fails" and argv[:1] == ["info"]:
        _log(conf, target=True, mode=mode)
        print(
            "오류: 가짜 엔진 — info 는 부르면 안 됨(D2-0193 ①). 오류코드: TE_INFO_CALLED.",
            file=sys.stderr,
        )
        return 1
    inp = _input_file(argv)
    target = _is_target(conf, inp)
    _log(
        conf,
        target=target,
        mode=mode if target else "passthrough",
        input_sha256=_sha(inp) if inp else None,
    )
    if not target or mode in ("passthrough", "version_other", "info_fails"):
        _passthrough(conf)
    sleep = float(
        conf.get("sleep")
        or {"hang": 3600, "hang_child": 3600, "slow": 2, "orphan_pipe": 30}.get(mode, 1)
    )
    if mode == "hang":
        time.sleep(sleep)
        return 0
    if mode == "hang_child":
        _grandchild(sleep)
        time.sleep(sleep)
        return 0
    if mode == "slow":
        time.sleep(sleep)
        _passthrough(conf)
    if mode == "crash":
        print(
            "thread 'main' panicked at src/parser/body.rs:1:1:\nindex out of bounds (fake)",
            file=sys.stderr,
        )
        return 101
    if mode in ("fail", "drm", "abs_detail"):
        code = "DRM_PROTECTED" if mode == "drm" else conf.get("code", "UNSUPPORTED_FILE_FORMAT")
        where = (
            f" {inp.resolve() if inp else ''} /DATA/fake/leak.hwp" if mode == "abs_detail" else ""
        )
        print(
            f"오류: 문서 파싱 실패 - 유효하지 않은 파일{where}: 가짜 엔진. 오류코드: {code}.",
            file=sys.stderr,
        )
        return 1
    if mode == "no_output":
        return 0
    if mode == "slow_layout":
        if argv and argv[0] in ("dump-pages", "export-text"):
            time.sleep(sleep)
        _passthrough(conf)
    if mode == "json_noise":
        if argv and argv[0] == "dump-pages":
            return _run_real_and_transform(conf, lambda t: "LAYOUT_OVERFLOW: 가짜 경고\n" + t)
        _passthrough(conf)
    if mode == "backwards_widetable":
        if argv and argv[0] == "dump-pages":
            return _run_real_and_transform(conf, _reverse_pages)
        if argv and argv[0] == "export-tables":
            return _run_real_and_transform(conf, _widen_first_table)
        if (
            argv and argv[0] == "export-doclang"
        ):  # 첫 행 끝에 빈 칸 표지 — 격자 폭 4 인데 칸이 덮는 폭은 3
            return _run_real_and_transform(conf, lambda t: t.replace("<nl/>", "<ecel/><nl/>", 1))
        _passthrough(conf)
    if mode == "kill_parent":
        os.kill(os.getppid(), signal.SIGKILL)
        time.sleep(5)
        return 0
    if mode == "warn":
        rc = _run_real_and_transform(conf, lambda s: s)
        print("LAYOUT_OVERFLOW: 가짜 경고(fake)", file=sys.stderr)
        return rc
    if mode == "inject_c1":
        return _run_real_and_transform(conf, lambda s: s.replace("지어낸", "지어\u0085낸"))
    if mode == "inject_nfd":
        return _run_real_and_transform(
            conf, lambda s: s.replace("지어낸", unicodedata.normalize("NFD", "지어낸"))
        )
    if mode == "corrupt":
        return _run_real_and_transform(conf, lambda s: s + "\n<!-- fake -->\n")
    if mode == "escape":
        rc = _run_real_and_transform(conf, lambda s: s)
        (Path.cwd().parent / "fake-rhwp-escaped.txt").write_text("escaped\n", encoding="utf-8")
        return rc
    if mode == "orphan_pipe":
        rc = _run_real_and_transform(conf, lambda s: s)
        _grandchild(sleep)
        return rc
    print(f"fake-rhwp: 모르는 모드 {mode!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
