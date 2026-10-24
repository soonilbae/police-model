# SPDX-License-Identifier: Apache-2.0
"""`runner._wait` 회귀 시험 — 대기 간격을 `0.05 * 2 ** i` 로 셈해 긴 실행(약 17분+, i>1000)에서
float 넘침(OverflowError)으로 spine 이 죽던 결함(2026-10-24 hwp2md 전체 변환).

실제로 기다리지 않는다: `time.sleep` 은 가짜 시계를 앞으로 돌리고 `time.monotonic` 은 그 시계를 읽는다.
음성 대조: 제품 `_wait` 의 소스에서 상한(`min(i, 5)`)만 걷어 낸 사본(= 고치기 전 셈)을 같은 방식으로 돌리면 넘침이 나야 한다.
"""

import inspect
import json
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_core import runner

N_RUNNING = 1200   # i 가 1000 을 넘는 횟수(2**1024 부터 float 변환 불가)


class _Clock:
    """가짜 시계 — sleep(x) 이 now 를 x 만큼 앞으로. 부른 인자를 모두 기록."""

    def __init__(self):
        self.now, self.sleeps = 1000.0, []

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s

    def monotonic(self):
        return self.now


class _Ex:
    """status 가 n 번 running 을 낸 뒤 done."""

    def __init__(self, n):
        self.left, self.calls = n, 0

    def status(self, h):
        self.calls += 1
        if self.left > 0:
            self.left -= 1
            return {"state": "running"}
        return {"state": "done", "rc": 0}


@pytest.fixture
def clock(monkeypatch):
    c = _Clock()
    monkeypatch.setattr(runner.time, "sleep", c.sleep)
    monkeypatch.setattr(runner.time, "monotonic", c.monotonic)
    return c


def _args(tmp_path, n=N_RUNNING, limit=None):
    res = runner.StageResult(stage="convert")
    plan = SimpleNamespace(run_id="r1", tool="t", stage="convert")
    return _Ex(n), "h", tmp_path, plan, limit, res


def _events(attempt: Path):
    f = attempt / "events.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.is_file() else []


def test_long_run_finishes_without_overflow_and_sleep_capped(clock, tmp_path):
    ex, h, att, plan, limit, res = _args(tmp_path)
    st = runner._wait(ex, h, att, plan, limit, res)
    assert st["state"] == "done"
    assert ex.calls == N_RUNNING + 1                       # running 을 전부 겪은 뒤에만 끝남(조기 종료 아님)
    assert len(clock.sleeps) == N_RUNNING
    assert max(clock.sleeps) <= 1.0 and min(clock.sleeps) > 0
    assert clock.sleeps[0] == pytest.approx(0.05)          # 처음엔 짧게
    assert clock.sleeps[5:] == [1.0] * (N_RUNNING - 5)     # 곧 1초 간격으로 고정
    assert res.alerts == []                                # limit 이 없으면 알림 없음
    assert not (tmp_path / "events.jsonl").exists()


def test_extrapolation_alert_exactly_once(clock, tmp_path):
    # 외삽 100초 × 2배 = 200초 문턱. 가짜 시계는 약 1195초를 흘림 → 문턱을 넘고도 알림은 한 번.
    ex, h, att, plan, _, res = _args(tmp_path)
    runner._wait(ex, h, att, plan, (100.0, 2.0, "wall_seconds"), res)
    assert [a.code for a in res.alerts] == ["extrapolation_exceeded"]
    assert "r1" in res.alerts[0].message and res.alerts[0].where == str(tmp_path)
    ev = [e for e in _events(tmp_path) if e["event"] == "alert"]
    assert len(ev) == 1 and ev[0]["fields"]["code"] == "extrapolation_exceeded" and ev[0]["level"] == "warning"


def test_no_alert_when_under_limit(clock, tmp_path):
    ex, h, att, plan, _, res = _args(tmp_path, n=50)       # 약 45초 흐름
    runner._wait(ex, h, att, plan, (100.0, 2.0, "wall_seconds"), res)
    assert res.alerts == [] and _events(tmp_path) == []


def test_no_wait_when_already_done(clock, tmp_path):
    ex, h, att, plan, limit, res = _args(tmp_path, n=0)
    assert runner._wait(ex, h, att, plan, (1.0, 1.0, "wall_seconds"), res)["state"] == "done"
    assert clock.sleeps == [] and res.alerts == []


# ---- 음성 대조: 고치기 전 셈이면 같은 시험 조건에서 넘침이 난다 ----

def _legacy_wait():
    """제품 `_wait` 소스에서 지수 상한만 걷어 낸 함수(= 고치기 전). 걷어 낼 곳이 없으면 시험이 낡은 것이니 실패."""
    src = textwrap.dedent(inspect.getsource(runner._wait))
    old = "2 ** min(i, 5)"
    assert old in src, "제품 `_wait` 의 지수 상한 표기가 바뀜 — 음성 대조 사본을 새 표기에 맞추라"
    ns: dict = {}
    exec(compile(src.replace(old, "2 ** i"), "<legacy _wait>", "exec"), vars(runner), ns)  # noqa: S102 — 제품 소스 사본, 외부 입력 아님
    return ns["_wait"]


def test_negative_control_legacy_formula_overflows(clock, tmp_path):
    legacy = _legacy_wait()
    ex, h, att, plan, limit, res = _args(tmp_path)
    with pytest.raises(OverflowError):
        legacy(ex, h, att, plan, limit, res)
    assert len(clock.sleeps) > 1000                        # 상한 없이 i 가 1000 대까지 간 뒤에야 터짐(짧은 실행은 안전했음)
    assert max(clock.sleeps) <= 1.0                        # 터지기 직전까지는 min(1.0, …) 이 가렸음 — 그래서 늦게 드러난 결함


def test_negative_control_legacy_formula_fine_on_short_run(clock, tmp_path):
    # 대조의 대조: 사본 자체는 짧은 실행에서 멀쩡 — 시험이 「사본이 항상 터진다」가 아니라 「긴 실행에서만 터진다」를 보임.
    ex, h, att, plan, limit, res = _args(tmp_path, n=200)
    assert _legacy_wait()(ex, h, att, plan, limit, res)["state"] == "done"
