# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, RUF002 — 점검 번호(ⅱ) 글자
"""점검 ⑤b·⑨ (ⅱ) 큰 간격 뒤집힘 허용 0.02 — 공용 엔진 사본 셋 대조와 경계(cpt.md §15.43 (가), D2-0915·0916 — 구현자 최소 자기 시험).

빠른 묶음(workspace 환경 — torch 없음, 표준 라이브러리만 import 하는 forget.py 를 경로로 올림):
① 정본 · cpt 사본 · sft 사본이 머리 두 줄 빼고 바이트 같음(음성 대조: 사본 한 벌의 상수를 되돌리면 잡힘) · 머리 sha256 · VENDORED.json 대조는 판 올림 전까지 strict xfail
② 사본 셋 모두 허용 = 0.02 · 나머지 (ⅱ) 상수(최소 1 줄 · 간격 1.0 nat · 일치율 0.90) 그대로
③ 음성 대조: 1,000 줄에 큰 간격 뒤집힘 2.5%(25 줄) = 실패 · 1.5%(15 줄) = 통과 — 사본 셋 모두
④ 실패 run 의 실측(진단 work/tool-builder/2026-12-02_probe5b/REPORT.md ㉡: 일반 155/48,097 · 개발 5/1,196, 뒤집힘 985 · 16)이 새 허용 안
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ORIGIN_REL = "packages/pmodel-train/src/pmodel_train/forget.py"
ORIGIN = ROOT / ORIGIN_REL
COPIES = {
    "cpt": ROOT / "tools/cpt/src/pmodel_cpt/_vendor/pmodel_train",
    "sft": ROOT / "tools/sft/src/pmodel_sft/_vendor/pmodel_train",
}


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclass 가 모듈을 찾음
    spec.loader.exec_module(mod)  # 모듈 위 import 는 표준 라이브러리뿐
    return mod


MODS = {
    "정본": _load(ORIGIN, "_flip_share_origin"),
    **{t: _load(d / "forget.py", f"_flip_share_{t}") for t, d in COPIES.items()},
}


def _copy_problems(origin: bytes, copy: bytes, vendored: dict, version: str) -> list[str]:
    """사본 한 벌 = 머리 두 줄(원본 경로 · 원본 sha256) + 원본 바이트, VENDORED.json 의 forget.py 값 · 판이 정본과 같음."""
    digest = hashlib.sha256(origin).hexdigest()
    head1, head2, body = copy.split(b"\n", 2)
    probs = []
    if head1 != f"# vendored from: {ORIGIN_REL}".encode():
        probs.append("머리 1 줄이 원본 경로가 아님")
    if head2 != f"# sha256: {digest}".encode():
        probs.append("머리 sha256 ≠ 정본 바이트")
    if body != origin:
        probs.append("본문 ≠ 정본 바이트")
    if vendored.get("files", {}).get("forget.py") != digest:
        probs.append("VENDORED.json forget.py ≠ 정본 바이트")
    if vendored.get("version") != version:
        probs.append(f"VENDORED.json 판 {vendored.get('version')} ≠ 정본 {version}")
    return probs


def _origin_version() -> str:
    init = (ORIGIN.parent / "__init__.py").read_text(encoding="utf-8")
    (line,) = [ln for ln in init.splitlines() if ln.startswith("TRAIN_VERSION = ")]
    return line.split('"')[1]


@pytest.mark.parametrize("tool", sorted(COPIES))
def test_copies_byte_equal_origin(tool):
    """본문 = 정본 바이트(머리 두 줄 뺌). 머리 sha256 · VENDORED.json 대조는 아래 xfail 시험 — 판 올림 회차까지 어긋남이 알려져 있음."""
    origin = ORIGIN.read_bytes()
    d = COPIES[tool]
    vendored = json.loads((d / "VENDORED.json").read_text(encoding="utf-8"))
    probs = _copy_problems(origin, (d / "forget.py").read_bytes(), vendored, _origin_version())
    assert "본문 ≠ 정본 바이트" not in probs and "머리 1 줄이 원본 경로가 아님" not in probs, probs
    # 음성 대조: 사본의 허용값을 옛 0.001 로 되돌리면(머리는 그대로) 본문 · 머리 대조가 잡음
    tampered = (
        (d / "forget.py")
        .read_bytes()
        .replace(b"TRAIN_BIG_FLIP_SHARE = 0.02", b"TRAIN_BIG_FLIP_SHARE = 0.001", 1)
    )
    assert tampered != (d / "forget.py").read_bytes()
    assert "본문 ≠ 정본 바이트" in _copy_problems(origin, tampered, vendored, _origin_version())


@pytest.mark.xfail(
    strict=True,
    reason="〔2026-12-02 D2-0916〕 허용값 0.02 를 사본 셋에 손으로 고쳐(96b95e4) 사본 머리 sha256 · VENDORED.json 이 옛 정본(tr-9)을 가리킴 — "
    "사슬 v29 가 같은 코드로 도는 동안 엔진 판 올림(tr-10 · vendor release/sync)을 미룸. 판 올림 회차가 이 표지를 지움(strict — 고쳐지면 XPASS 로 실패해 알림)",
)
@pytest.mark.parametrize("tool", sorted(COPIES))
def test_copies_header_and_vendored_match_origin(tool):
    origin = ORIGIN.read_bytes()
    d = COPIES[tool]
    vendored = json.loads((d / "VENDORED.json").read_text(encoding="utf-8"))
    assert _copy_problems(origin, (d / "forget.py").read_bytes(), vendored, _origin_version()) == []


@pytest.mark.parametrize("which", sorted(MODS))
def test_constants(which):
    fg = MODS[which]
    assert fg.TRAIN_BIG_FLIP_SHARE == 0.02
    assert (fg.TRAIN_BIG_FLIP_MIN, fg.TRAIN_BIG_GAP_NAT, fg.TRAIN_AGREE_MIN) == (1, 1.0, 0.90)
    assert fg.big_flip_allowed(100) == 2.0 and fg.big_flip_allowed(10) == 1.0  # 최소 1 줄


def _rec(parts: dict[str, tuple[int, int, int]]) -> dict:
    """{부분: (줄, 뒤집힘, 큰 간격 뒤집힘)} → 기록한 수 꼴 train_path."""
    return {
        "by_part": {
            p: {"lines": n, "agree_share": (n - f) / n, "flips": f, "flips_big_gap": b}
            for p, (n, f, b) in parts.items()
        }
    }


@pytest.mark.parametrize("which", sorted(MODS))
def test_share_negative_control(which):
    fg = MODS[which]
    # 1,000 줄 · 뒤집힘 50(일치 0.95 — 일치율 문턱은 넘김): 큰 간격 25 줄(2.5%) 실패 · 15 줄(1.5%) 통과 · 20 줄(2.0%) 경계 통과
    bad = _rec({"forgetting_watch": (1000, 50, 25)})
    assert not fg.check_5b_train_pass(bad)
    (msg,) = fg._train_problems(bad["by_part"])
    assert "뒤집힘 25 > 허용 20" in msg, msg
    assert fg.check_5b_train_pass(_rec({"forgetting_watch": (1000, 50, 15)}))
    assert fg.check_5b_train_pass(_rec({"forgetting_watch": (1000, 50, 20)}))
    assert not fg.check_5b_train_pass(_rec({"forgetting_watch": (1000, 50, 21)}))


@pytest.mark.parametrize("which", sorted(MODS))
def test_failed_run_measurements_within_new_allowance(which):
    fg = MODS[which]
    run = _rec({"forgetting_watch": (48097, 985, 155), "domain_watch": (1196, 16, 5)})
    assert fg._train_problems(run["by_part"]) == []
    assert fg.check_5b_train_pass(run)
    # 대조: 옛 허용 0.1% 였다면 둘 다 넘음(48.1 · 1.196 → 155 · 5 실패) — 이 실측이 실제로 옛 규칙에 걸렸던 수임을 보임
    old = {p: max(1.0, v["lines"] * 0.001) for p, v in run["by_part"].items()}
    assert all(run["by_part"][p]["flips_big_gap"] > a for p, a in old.items())
