# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, S603 — 명령 줄 도구의 출력, 하위 프로세스(같은 인터프리터)
"""rewrite·selfgen 바이트 골든(계약 판 3·4 [compat] 의 증거 — docs/tools/respgen.md §21.10 · §22.9 · §24.5).

python compat_golden.py <src 뿌리(…/tools/respgen/src)> <작업 폴더> [결과 json] [--selfgen | --selfrw | --selfrj | --selftch]

같은 합성 fixture(respgen_fx — 이 시험 폴더의 것)를 짓고, 주어진 소스의 `rewrite` 를 가짜 엔진으로 세 꼴(전체·고장 손잡이 / 표본 --limit / 샤드 둘)로 돌려
산출 기록·보고의 content_id 를 낸다. 판 2 소스(git archive f5eef9f 의 tools/respgen/src)와 판 3 소스가 같은 값을 내면 rewrite 의 출력 규칙이 같다.
derivation_key·manifest 는 소스 지문이 들어 비교하지 않음(content_id = 내용 파일 + resolved_config 본문 — 계약 판·params·cache_ignore 가 들어 있음).
`--selfgen`(판 4 — §24.5): 같은 꼴로 `selfgen` 을 두 꼴(전체·고장 손잡이 / 표본 --limit)로 돌려 산출 기록·보고의 content_id — 판 3 소스(HEAD 0ed2ff5)와 판 4 소스가 같아야 함.
`--selfrw`(판 4 보강 R-srj — §26.6 ⓐ): 모드 없는 `selfrw` 를 두 꼴(전체·고장 손잡이 / 표본 --limit)로 — R-srj 직전 HEAD(5513432) 소스와 R-srj 소스가 같아야 함.
`--selfrj`(판 4 보강 2 R-tch — §28.6 ⓐ): 학생 없는 `selfrw` mode rejection 을 두 꼴(전체 / 표본 --limit 6 — 손잡이 SRJ_KNOBS)로 — R-tch 직전 HEAD(011bf68) 소스와 R-tch 소스가 같아야 함.
`--selftch`(판 4 보강 3 R-srjr — §32.6 ⓐ): 지역 교사 `selfrw` mode rejection(pick5_rej31b 꼴 — 가짜 교사 ≠ 가짜 학생)을 두 꼴(전체 / 표본 --limit 6 — 손잡이 SRJ_KNOBS)로 —
R-srjr 직전 HEAD(939192a) 소스와 R-srjr 소스가 같아야 함. fixture(교사·학생 체크포인트)는 tests/test_tch.py 의 local_params 그대로.
`--selffill`(판 4 보강 4 R-srt — §34.8 ⓐ): 지역 교사 `selfrw` mode rejection_rewrite(pick5_full31b 꼴 — 생각 끔)를 두 꼴(전체 / 표본 --limit 6 — 손잡이
test_srjr.KNOBS)로 — R-srt 직전 HEAD(4dc1931) 소스와 R-srt 소스가 같아야 함(생각 켬 두 칸이 null 이면 본문에서 빠져 바이트 그대로).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CASES = {
    "faults": {"env_faults": True, "limit": None, "shards": 1},
    "sample": {"env_faults": False, "limit": 6, "shards": 1},
    "two_shards": {"env_faults": False, "limit": None, "shards": 2},
}


def _run(src: Path, params: dict, out: Path, run_dir: Path, env: dict[str, str]) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(env)
    code = f"import sys; sys.path.insert(0, {str(src)!r}); from pmodel_respgen.cli import main; raise SystemExit(main())"
    r = subprocess.run(
        [sys.executable, "-I", "-c", code, "rewrite", "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir)],
        capture_output=True, text=True, timeout=300, cwd=run_dir, env=e, check=False,
    )  # fmt: skip
    st = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    if r.returncode != 0 or not st.is_file():
        raise SystemExit(f"rewrite 실패({r.returncode}): {r.stdout[-2000:]}{r.stderr[-2000:]}")
    return json.loads(st.read_text(encoding="utf-8"))


def golden(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(CASES)
) -> dict[str, dict[str, str]]:
    sys.path.insert(0, str(HERE))
    import respgen_fx as X  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = CASES[name]
        out = work / name / "out"
        p = X.world(out, shards=c["shards"])
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = {"PMODEL_RESPGEN_FAKE_FAULT": json.dumps(X.FAULTS)} if c["env_faults"] else {}
        st = _run(src, p, out, work / name / "run", env)
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("rewritten", "report")
        }
    return res


SG_CASES = {
    "faults": {"env_faults": True, "limit": None},
    "sample": {"env_faults": False, "limit": 6},
}


def golden_selfgen(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(SG_CASES)
) -> dict[str, dict[str, str]]:
    """selfgen 골든 — fixture = self_fx.sg_world(고장 손잡이 SG_FAULTS 포함 일반 지시 기록)."""
    sys.path.insert(0, str(HERE))
    import self_fx as SX  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = SG_CASES[name]
        out = work / f"sg-{name}" / "out"
        p = SX.sg_world(out)
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = SX.faults_env(SX.SG_FAULTS) if c["env_faults"] else {}
        code, st, log = SX.run("selfgen", p, out, work / f"sg-{name}" / "run", env=env, src=src)
        if code != 0 or not st:
            raise SystemExit(f"selfgen 실패({code}): {log[-3000:]}")
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("selfgen", "sg_report")
        }
    return res


SRW_CASES = {
    "faults": {"env_faults": True, "limit": None},
    "sample": {"env_faults": False, "limit": 6},
}


def golden_selfrw(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(SRW_CASES)
) -> dict[str, dict[str, str]]:
    """모드 없는 selfrw 골든(판 4 보강 R-srj — §26.6 ⓐ) — fixture = self_fx.srw_world(고장 손잡이 SRW_FAULTS_* 포함 혼합 기록)."""
    sys.path.insert(0, str(HERE))
    import self_fx as SX  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = SRW_CASES[name]
        out = work / f"srw-{name}" / "out"
        p = SX.srw_world(out)
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = SX.faults_env(SX.SRW_FAULTS_ANSWER, SX.SRW_FAULTS_FREE) if c["env_faults"] else {}
        code, st, log = SX.run("selfrw", p, out, work / f"srw-{name}" / "run", env=env, src=src)
        if code != 0 or not st:
            raise SystemExit(f"selfrw 실패({code}): {log[-3000:]}")
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("selfrw", "srw_report")
        }
    return res


#: 학생 없는 거부 표집(판 4 보강 2 R-tch — §28.6 ⓐ) 손잡이 — tests/test_srj.py KNOBS 와 같은 값(가짜 엔진은 정답을 모름 — 답 글을 손잡이가 줌)
SRJ_KNOBS = {
    "article_number:law:FX1:제2조": "answer=B",
    "mrc_boolean:qa:fx:1": "answer=아니오",
    "exam_fx:qa:1": "answer=3",
    "mrc_boolean:fault-new_article": "answer=예|hidden_cite",
    "mrc_boolean:fault-trailing": "answer=예|trailing",
    "mrc_boolean:fault-think": "answer=예|think",
    "mrc_boolean:fault-english": "answer=예|english",
}
SRJ_CASES = {"full": {"limit": None}, "sample": {"limit": 6}}


def golden_selfrj(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(SRJ_CASES)
) -> dict[str, dict[str, str]]:
    """학생 없는 selfrw mode rejection 골든(판 4 보강 2 R-tch — §28.6 ⓐ) — fixture = self_fx.srw_world 에서 facts_keep_min·evidence 를 빼고 mode rejection."""
    sys.path.insert(0, str(HERE))
    import self_fx as SX  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = SRJ_CASES[name]
        out = work / f"srj-{name}" / "out"
        p = SX.srw_world(out)
        p.pop("facts_keep_min")
        p.pop("evidence")
        p["mode"] = "rejection"
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = {SX.FAULT_ENV: json.dumps(SRJ_KNOBS, ensure_ascii=False)}
        code, st, log = SX.run("selfrw", p, out, work / f"srj-{name}" / "run", env=env, src=src)
        if code != 0 or not st:
            raise SystemExit(f"selfrw rejection 실패({code}): {log[-3000:]}")
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("selfrw", "srw_report")
        }
    return res


def golden_selftch(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(SRJ_CASES)
) -> dict[str, dict[str, str]]:
    """지역 교사 selfrw mode rejection 골든(판 4 보강 3 R-srjr — §32.6 ⓐ) — fixture = test_tch.local_params(교사·학생 체크포인트 · 손잡이 SRJ_KNOBS)."""
    sys.path.insert(0, str(HERE))
    import self_fx as SX  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    import test_tch as TT  # noqa: PLC0415
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = SRJ_CASES[name]
        out = work / f"tch-{name}" / "out"
        p = TT.local_params(out)
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = {SX.FAULT_ENV: json.dumps(SRJ_KNOBS, ensure_ascii=False)}
        code, st, log = SX.run("selfrw", p, out, work / f"tch-{name}" / "run", env=env, src=src)
        if code != 0 or not st:
            raise SystemExit(f"selfrw 지역 교사 rejection 실패({code}): {log[-3000:]}")
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("selfrw", "srw_report")
        }
    return res


def golden_selffill(
    src: Path, work: Path, cases: tuple[str, ...] = tuple(SRJ_CASES)
) -> dict[str, dict[str, str]]:
    """지역 교사 selfrw mode rejection_rewrite 골든(판 4 보강 4 R-srt — §34.8 ⓐ) — fixture = srw_world + 교사·학생 체크포인트(test_tch) + mode rejection_rewrite
    (pick5_full31b 꼴 — 생각 끔) · 손잡이 test_srjr.KNOBS(세 경로·두 차 실패·사실 빠짐이 모두 나옴)."""
    sys.path.insert(0, str(HERE))
    import self_fx as SX  # noqa: PLC0415 — fixture 는 이 시험 폴더의 것(같은 입력)
    import test_srjr as TJ  # noqa: PLC0415
    import test_tch as TT  # noqa: PLC0415
    from pmodel_respgen._vendor import manifest as M  # noqa: PLC0415

    res: dict[str, dict[str, str]] = {}
    for name in cases:
        c = SRJ_CASES[name]
        out = work / f"fill-{name}" / "out"
        p = SX.srw_world(out)
        p["mode"] = "rejection_rewrite"
        p.update(model=TT.ckpt_art(out, "fx-teacher", "fx/teacher"), student=TT.ckpt_art(out, "fx-student", "fx/it"),
                 rewriter="fx-teacher", rewriter_entry=dict(TT.TEACHER_ENTRY))  # fmt: skip
        if c["limit"] is not None:
            p["limit"] = c["limit"]
        env = {SX.FAULT_ENV: json.dumps(TJ.KNOBS, ensure_ascii=False)}
        code, st, log = SX.run("selfrw", p, out, work / f"fill-{name}" / "run", env=env, src=src)
        if code != 0 or not st:
            raise SystemExit(f"selfrw 지역 교사 rejection_rewrite 실패({code}): {log[-3000:]}")
        res[name] = {
            role: M.read_manifest(out / st[role])["content_id"] for role in ("selfrw", "srw_report")
        }
    return res


def main(argv: list[str]) -> int:
    sg = "--selfgen" in argv
    srw = "--selfrw" in argv
    srj = "--selfrj" in argv
    tch = "--selftch" in argv
    fill = "--selffill" in argv
    argv = [
        a for a in argv if a not in ("--selfgen", "--selfrw", "--selfrj", "--selftch", "--selffill")
    ]
    src, work = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    res = (
        golden_selffill(src, work)
        if fill
        else golden_selfgen(src, work)
        if sg
        else golden_selfrw(src, work)
        if srw
        else golden_selfrj(src, work)
        if srj
        else golden_selftch(src, work)
        if tch
        else golden(src, work)
    )
    text = json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True)
    if len(argv) > 2:
        Path(argv[2]).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
