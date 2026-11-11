# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문자열
"""CLI 화면 시험의 시나리오 묶음(spine.md §5.11.3 (h) — 「지금 수용 시험의 상황들」을 `--json` 없이 한 번 더).

같은 순서를 사람용(`json=False`)·`--json`(`json=True`) 두 꼴로 돌린다 — 화면 검사((f)·(h)·(h')·(k)·(l))는 사람용,
`--json` 키 집합 불변((j))은 `--json` 꼴. 키 집합 기준선(`tests/fixtures/cli_json_keys/keys.json`)은 이번 회차 전 spine 으로
같은 순서를 돌려 만든다(`tests/fixtures/cli_json_keys/make_keys.py`).

저장소 여섯(서로 독립 — 스레드로 나란히):
- A: 실패(도구 중단) → 이어서 실행 → 재사용 → 결정 대기 → decide 목록·결정 → 색인 → 명령 줄 오류·모르는 명령·단계 이름 오타 →
  봉인 결정 없음 → 최종 보고용 열기 결정 → 함께 열기 번호가 채워진 decide 목록 → 봉인 이미 엶(run·next·status)
- B: 처음 저장소 — 앞 단계가 먼저(막힘) · next 계획(터미널 아님) · status
- C: 배포 목적 + 시험용 권리 — status(막힘(권리)) · run · next · decide 목록 · show <단계>
- D: 끊긴 시도(rc 파일 없는 attempt) — status · show <단계> · next  (되돌림 1회차)
- E: pmodel.toml 없는 폴더 — status · run  (되돌림 1회차) · PMODEL_CONFIG 가 없는 파일(되돌림 2회차)
- F: 사전 점검 알림 · 승격 거부 · 틀린 결정 번호(위험 감수·봉인 열기) · 항목 없는 --choose · 함께 열기 번호 틀림  (되돌림 2회차)

stdin 은 늘 DEVNULL(터미널 아님 — D2-0146 ⑤의 「목록만·계획만」 갈래). 아이디(결정 항목·결정 번호)는 `--json` 보조 호출로 얻고
기록하지 않는다.
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import smoke


@dataclass
class Shot:
    repo: str
    name: str
    argv: list[str]
    rc: int
    stdout: str
    stderr: str
    doc: dict[str, Any] | None = field(default=None)

    @property
    def command(self) -> str:
        return self.argv[0] if self.argv else ""

    def __str__(self) -> str:
        return f"[{self.repo}:{self.name}] pmodel {' '.join(self.argv)} → rc={self.rc}\n{self.stdout[-2500:]}\n{self.stderr[-1500:]}"


def call(
    root: Path, argv: list[str], *, extra_env: dict[str, str] | None = None, timeout: float = 180
) -> tuple[int, str, str]:
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *argv],
        cwd=root,
        env=smoke.env(root, extra_env),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return r.returncode, r.stdout, r.stderr


def aux(root: Path, *argv: str) -> dict[str, Any]:
    """기록하지 않는 보조 호출(`--json`) — 아이디를 얻는 데만."""
    rc, out, err = call(root, [*argv, "--json"])
    try:
        return json.loads(out)
    except ValueError as e:
        raise AssertionError(
            f"보조 호출 {argv} 의 --json 을 읽지 못함(rc={rc})\n{out[-1500:]}\n{err[-1500:]}"
        ) from e


class _Rec:
    def __init__(self, repo: str, root: Path, as_json: bool) -> None:
        self.repo, self.root, self.as_json, self.shots = repo, root, as_json, []

    def __call__(self, name: str, *argv: str, extra_env: dict[str, str] | None = None) -> Shot:
        args = [*argv, "--json"] if self.as_json else list(argv)
        rc, out, err = call(self.root, args, extra_env=extra_env)
        doc = None
        if self.as_json:
            try:
                doc = json.loads(out)
            except ValueError:
                doc = None
        s = Shot(self.repo, name, list(argv), rc, out, err, doc)
        self.shots.append(s)
        return s


def _items(root: Path) -> list[dict[str, Any]]:
    return list(((aux(root, "decide").get("result") or {}).get("items")) or [])


def _open_sealed(root: Path, stage: str, *extra: str) -> str:
    """그 단계의 봉인 열기 항목을 open 으로 결정하고 결정 번호를 돌려준다(`--json` 보조 호출 — 기록하지 않음)."""
    sid = next(
        i
        for i in _items(root)
        if str(i.get("id", "")).startswith("sealed-") and i.get("stage") == stage
    )
    d = aux(
        root,
        "decide",
        sid["id"],
        "--choose",
        "open",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
        *extra,
    )
    rid = ((d.get("result") or {}).get("decision") or {}).get("id")
    assert rid, f"봉인 열기 결정을 남기지 못함: {d}"
    return rid


def _repo_a(tmp: Path, as_json: bool) -> list[Shot]:
    root = smoke.make_repo(tmp, name="a")
    rec = _Rec("A", root, as_json)
    rec(
        "실패(도구 중단)",
        "run",
        "make",
        "--run",
        "easy",
        extra_env={"PMODEL_STUB_CRASH_AFTER": "1"},
    )
    rec("status 실패", "status")
    rec("실행(이어서 함)", "run", "make")
    rec("재사용", "run", "make")
    rec("결정 대기 run", "run", "evaluate")
    rec("status 결정 대기", "status")
    rec("decide 목록", "decide")
    appr = next(i["id"] for i in _items(root) if str(i.get("id", "")).startswith("approve-"))
    rec(
        "decide 결정",
        "decide",
        appr,
        "--choose",
        "approve",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
    )
    rec("index", "index")
    rec("index --check", "index", "--check")
    rec("show 단계", "show", "make")
    rec("show 산출물", "show", "stub-a/items-easy@gate_passed")
    rec("show config", "show", "config")
    rec("show gates", "show", "gates")
    rec("show access", "show", "access")
    rec("명령 줄 오류(빠진 인자)", "run")
    rec("명령 줄 오류(정수 아님)", "run", "make", "--limit", "abc")
    rec("명령 줄 오류(모르는 인자)", "status", "--nope")
    rec("모르는 명령", "stauts")
    rec("단계 이름 오타", "run", "mkae")
    rec("표본 거부(봉인 단계)", "run", "pilot", "--limit", "1")
    rec("봉인 결정 없음", "run", "pilot")
    held = _open_sealed(
        root, "report"
    )  # final_aux 는 함께 여는 final_heldout 열기 결정이 먼저(D2-0428)
    rec(
        "decide 목록(함께 열기 번호 미리 채움)", "decide"
    )  # 항목 refs.preregistration 이 채워진 화면
    rid = _open_sealed(root, "pilot", "--preregistration", held)
    rec(
        "봉인 열고 도구 중단",
        "run",
        "pilot",
        "--open-sealed",
        rid,
        extra_env={"PMODEL_STUB_CRASH": "after_access"},
    )
    rec("봉인 이미 엶 run", "run", "pilot", "--open-sealed", rid)
    rec("봉인 이미 엶 next", "next")
    rec("status 봉인 이미 엶", "status")
    return rec.shots


def _repo_b(tmp: Path, as_json: bool) -> list[Shot]:
    root = smoke.make_repo(tmp, name="b")
    rec = _Rec("B", root, as_json)
    rec("앞 단계가 먼저", "run", "evaluate")
    rec("status 처음", "status")
    rec("next 계획(터미널 아님)", "next")
    rec("status --stage", "status", "--stage", "make")
    rec("status --stage 오타", "status", "--stage", "mkae")
    rec("show 없는 대상", "show", "nope")
    rec("tool 파라미터 실패", "tool", "stub-a", "make")
    rec("표본 꼴 틀림", "run", "make", "--sample", "lines:3")
    return rec.shots


def _repo_c(tmp: Path, as_json: bool) -> list[Shot]:
    root = smoke.make_repo(tmp, name="c")
    smoke.set_local(root, {"project": {"purpose": "deploy"}})
    rec = _Rec("C", root, as_json)
    rec("권리 status", "status")
    rec("권리 run", "run", "make")
    rec("권리 next", "next")
    rec("권리 decide 목록", "decide")
    rec("권리 show 단계", "show", "make")
    return rec.shots


def _repo_d(tmp: Path, as_json: bool) -> list[Shot]:
    """끊긴 시도 — 도구가 끝 코드를 남기지 못한 attempt(rc 파일 없음, §5.11.3 (h) 되돌림 1회차)."""
    root = smoke.make_repo(tmp, name="d")
    call(root, ["run", "make", "--run", "easy"], extra_env={"PMODEL_STUB_CRASH_AFTER": "1"})
    rc = smoke.attempts(root, "make", "easy")[-1] / "rc"
    assert rc.is_file(), f"전제: 끝난 attempt 에 rc 파일이 있음({rc})"
    rc.unlink()
    rec = _Rec("D", root, as_json)
    rec("끊긴 시도 status", "status")
    rec("끊긴 시도 show", "show", "make")
    rec("끊긴 시도 next", "next")
    return rec.shots


def _repo_e(tmp: Path, as_json: bool) -> list[Shot]:
    """pmodel.toml 없음 — 처음 쓰는 사람의 첫 화면(settings_missing, §5.11.6 ②)."""
    root = Path(tmp) / "e"
    root.mkdir(parents=True)
    rec = _Rec("E", root, as_json)
    rec("pmodel.toml 없음 status", "status")
    rec("pmodel.toml 없음 run", "run", "make")
    rec("PMODEL_CONFIG 없는 파일", "status", extra_env={"PMODEL_CONFIG": str(root / "nope.toml")})
    return rec.shots


def _repo_f(tmp: Path, as_json: bool) -> list[Shot]:
    """되돌림 2회차 — 승격 거부(R4)·명령 줄의 틀린 결정 번호(R1·R2)·항목 없는 --choose·함께 열기 번호 틀림(R5)·사전 점검 알림."""
    root = smoke.make_repo(tmp, name="f")
    rec = _Rec("F", root, as_json)
    rec("사전 점검(실행 직전 알림)", "run", "make", "--run", "easy", "--precheck-only")
    call(root, ["run", "make"])
    call(root, ["run", "evaluate"], extra_env={"PMODEL_STUB_BREAK": "rights_escalate"})
    appr = next(
        i["id"]
        for i in _items(root)
        if str(i.get("id", "")).startswith("approve-") and i.get("stage") == "evaluate"
    )
    rec(
        "승격 거부",
        "decide",
        appr,
        "--choose",
        "approve",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
    )
    rec("틀린 위험 감수 번호", "run", "evaluate", "--accept-risk", "R-deadbeef")
    rec("틀린 봉인 열기 번호", "run", "pilot", "--open-sealed", "R-00000000")
    rec(
        "항목 없는 --choose",
        "decide",
        "--choose",
        "approve",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
    )
    call(root, ["run", "pilot"])
    sid = next(
        i
        for i in _items(root)
        if str(i.get("id", "")).startswith("sealed-") and i.get("stage") == "pilot"
    )
    rec(  # final_aux 열기에 final_heldout 열기 결정이 아닌 번호(또는 없는 번호) — decision_invalid(D2-0428)
        "함께 열기 번호 틀림",
        "decide",
        sid["id"],
        "--choose",
        "open",
        "--evidence",
        "시험 근거",
        "--by",
        "tester",
        "--preregistration",
        "R-00000000",
    )
    return rec.shots


REPOS = (_repo_a, _repo_b, _repo_c, _repo_d, _repo_e, _repo_f)


def run_all(tmp: Path, *, as_json: bool) -> list[Shot]:
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(len(REPOS)) as ex:
        futs = [ex.submit(f, tmp / f.__name__.strip("_"), as_json) for f in REPOS]
        return [s for f in futs for s in f.result()]


def key_paths(doc: Any, prefix: str = "") -> set[str]:
    """JSON 의 키 경로(목록 첨자는 `[]`). 값이 아니라 모양만."""
    out: set[str] = set()
    if isinstance(doc, dict):
        for k, v in doc.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.add(p)
            out |= key_paths(v, p)
    elif isinstance(doc, list):
        for v in doc:
            out |= key_paths(v, prefix + "[]")
    return out
