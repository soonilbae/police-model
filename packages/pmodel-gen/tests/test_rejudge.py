# SPDX-License-Identifier: Apache-2.0
"""판정만 다시 하는 명령 `rejudge`(엔진 설계 §E9.10 (나))의 검사 함수 — 기준 재생 대조(`rejudge.base_replays`)·산출 꼴·요구 셋(`no_gen_calls`·`base_judge_covered`·`current_matches_base`)의
통과와 음성 대조. 합성 산출(jsonl 파일)과 가짜 실행 틀로 — 네트워크 없음. 실제 기준 장부 종단은 개발 확인(도구 CLI 직접 — 회차 2 보고)."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_gen import bound
from pmodel_gen import rejudge as RJ
from pmodel_gen.request import call_key

SERVED, NAME = "openai/gpt-oss-120b", "gpt-oss-120b"


@dataclass
class _Finding:
    item: str
    error: str
    message: str


def _read_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _iter_shards(d: Path):
    for f in sorted(Path(d).glob("*.jsonl")):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                yield json.loads(ln)


@pytest.fixture
def frame(monkeypatch):
    monkeypatch.setitem(
        bound._STATE,
        "frame",
        SimpleNamespace(Finding=_Finding, read_json=_read_json, iter_shards=_iter_shards),
    )


def _write(d: Path, sub: str, rows: list[dict]) -> None:
    (d / sub).mkdir(parents=True, exist_ok=True)
    (d / sub / "shard_000000.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


def _call(unit: str, attempt: int, cell: str, text: str) -> dict:
    req = {"model": SERVED, "messages": [{"role": "user", "content": text}], "seed": 1}
    return {
        "call_key": call_key(SERVED, NAME, req),
        "unit_key": "sha256:u",
        "unit_id": unit,
        "attempt": attempt,
        "cell": cell,
        "turn": 0,
        "request": req,
        "response": {"raw": {"usage": {"prompt_tokens": 10, "completion_tokens": 5}}},
        "http": {"latency_ms": [1.0]},
        "t_start": 0.0,
        "cached": False,
    }


def _item(unit: str, attempt: int, outcome: str, keys: list[str]) -> dict:
    jis = RJ.judge_input_sha(unit, "a", f"글 {unit} {attempt}")
    return {
        "item_id": RJ.item_id_of(unit, attempt, jis),
        "origin": "base",
        "unit_id": unit,
        "attempt": attempt,
        "unit_key": "sha256:u",
        "judge_input_sha256": jis,
        "text_sha256": "x",
        "row_ids": [],
        "c1": {"passed": True, "reasons": []},
        "outcome": outcome,
        "reasons": [] if outcome == "pass" else ["fact_dropped"],
        "checklist": [],
        "quotes_ok": True,
        "call_keys": keys,
        "tokens": {"prompt": 10, "completion": 5, "reasoning": 0},
        "latency_ms": 1.0,
        "stratum": "law",
    }


def _artifact(tmp: Path) -> tuple[Path, Path]:
    """판정 장부 하나(current 갈래 — 기준 장부 항목 둘)와 그 기준 장부."""
    c1, c2 = _call("u1", 0, "judge", "판정 u1"), _call("u2", 1, "judge", "판정 u2")
    probe = _call("u1", 0, "probe", "망침 u1")
    calls = sorted(
        [c1, c2, probe],
        key=lambda r: (
            r["unit_id"],
            r["attempt"],
            ["gen", "judge", "roundtrip", "probe"].index(r["cell"]),
            0,
            r["call_key"],
        ),
    )
    items = sorted(
        [_item("u1", 0, "pass", [c1["call_key"]]), _item("u2", 1, "fail", [c2["call_key"]])],
        key=lambda it: it["item_id"],
    )
    keys = {c1["call_key"], c2["call_key"], probe["call_key"]}
    head = {
        "tool": "t",
        "contract_version": 2,
        "arm": {"name": "current", "mode": "current", "kind": "reference"},
        "judge_model": {"name": NAME, "served_model": SERVED},
        "items_digest": RJ.items_digest(items),
        "limit": None,
        "base": {"content_id": "B"},
        "audits": [],
        "checker_version": "ck",
        "pack": {},
        "gencore": {},
        "harness": {},
        "counts": {
            "judged": 2,
            "pass": 1,
            "fail": 1,
            "incomplete": 0,
            "c1_excluded": 0,
            "unbuildable": {},
            "joined_by": {},
        },
        "tap": {
            "base_judge_keys": 3,
            "seen_judge_keys": 3,
            "base_digest": RJ._key_digest(keys),
            "seen_digest": RJ._key_digest(keys),
        },
        "probe": None,
        "calls": {"sent": 0, "cached": 3},
    }
    d = tmp / "rerun"
    d.mkdir()
    (d / "rejudge.json").write_text(json.dumps(head, ensure_ascii=False), encoding="utf-8")
    _write(d, "items", items)
    _write(d, "calls", calls)
    b = tmp / "base"
    _write(
        b,
        "calls",
        [
            _call("u1", 0, "gen", "생성 u1"),
            c1,
            c2,
            probe,
            {**_call("", 0, "probe", "끝점"), "unit_id": None},
        ],
    )
    _write(
        b,
        "units",
        [
            {
                "id": "u1",
                "kind": "unit",
                "status": "generated",
                "stage": None,
                "reasons": [],
                "attempts": [{"attempt": 0, "unit_key": "k"}],
                "c2": {"outcome": "pass", "call_keys": [c1["call_key"]]},
            },
            {
                "id": "u2",
                "kind": "unit",
                "status": "check_failed",
                "stage": "c2",
                "reasons": ["c2.verdict_fail"],
                "attempts": [{"attempt": 0, "c1_failed": [1]}, {"attempt": 1, "unit_key": "k"}],
                "c2": {"outcome": "fail", "call_keys": [c2["call_key"]]},
            },
        ],
    )
    return d, b


def _items_of(d: Path) -> list[dict]:
    return list(_iter_shards(d / "items"))


def _rewrite(d: Path, items=None, calls=None, head=None) -> None:
    if items is not None:
        _write(d, "items", items)
    if calls is not None:
        _write(d, "calls", calls)
    if head is not None:
        (d / "rejudge.json").write_text(json.dumps(head, ensure_ascii=False), encoding="utf-8")


def test_rerun_artifact_passes_all_checks_against_its_base(tmp_path, frame):
    d, b = _artifact(tmp_path)
    assert RJ.rerun_problems(d, b, ("judge", "probe")) == []
    assert RJ.rerun_boundary_problems(d) == []


def test_rerun_negative_controls(tmp_path, frame):
    d, b = _artifact(tmp_path)
    head = _read_json(d / "rejudge.json")
    items = _items_of(d)
    calls = list(_iter_shards(d / "calls"))

    def items_after(fn) -> list[str]:
        _rewrite(d, items=fn(copy.deepcopy(items)), head=head)
        got = [x.item for x in RJ.rerun_problems(d, b, ("judge", "probe"))]
        _rewrite(d, items=items, head=head)
        return got

    # 판정 결과 하나를 바꾸면 counts 가 어긋나고(fields) current 의 장부 대조가 실패
    def flip(xs):
        return [{**xs[0], "outcome": "fail" if xs[0]["outcome"] == "pass" else "pass"}, *xs[1:]]

    got = items_after(flip)
    assert "rejudge.fields" in got and "rejudge.current_matches_base" in got
    # 순서 뒤집기 → items_order
    assert "rejudge.items_order" in items_after(lambda xs: list(reversed(xs)))
    # 기준 장부에 없는 열쇠로 판정(보낸 호출) → current_matches_base·keys_resolve
    got = items_after(lambda xs: [{**xs[0], "call_keys": ["sha256:none"]}, *xs[1:]])
    assert "calls.keys_resolve" in got and "rejudge.current_matches_base" in got
    # 생성 칸 호출이 섞임 → no_gen_calls
    gen = _call("u0", 0, "gen", "생성")
    _rewrite(d, calls=[gen, *calls])
    assert "rejudge.no_gen_calls" in [x.item for x in RJ.rerun_problems(d, b, ("judge", "probe"))]
    _rewrite(d, calls=calls)
    # 탭이 하나를 놓침 → base_judge_covered
    bad = copy.deepcopy(head)
    bad["tap"]["seen_judge_keys"], bad["tap"]["seen_digest"] = 2, "x"
    _rewrite(d, head=bad)
    assert "rejudge.base_judge_covered" in [
        x.item for x in RJ.rerun_problems(d, b, ("judge", "probe"))
    ]
    _rewrite(d, head=head)
    assert RJ.rerun_problems(d, b, ("judge", "probe")) == []


def test_replay_mismatch_catches_a_changed_check(tmp_path, frame):
    """`rejudge.base_replays` — 지금 검사기가 기준 장부와 다르게 판단하면(더 엄한 검사 → C1 탈락) 단위 상태가 달라져 잡힌다."""
    _d, b = _artifact(tmp_path)
    lines = RJ.base_lines(b)
    same = [
        SimpleNamespace(unit_id=k, status=v["status"], stage=v["stage"], reasons=v["reasons"])
        for k, v in lines.items()
    ]
    assert RJ.replay_mismatch(same, lines) == []
    stricter = [
        *same[:1],
        SimpleNamespace(unit_id="u2", status="check_failed", stage="c1", reasons=["x.new"]),
    ]
    bad = RJ.replay_mismatch(stricter, lines)
    assert bad and bad[0][0] == "u2"
    extra = [*same, SimpleNamespace(unit_id="u9", status="generated", stage=None, reasons=[])]
    assert RJ.replay_mismatch(extra, lines)[0][0] == "u9"


def test_base_judge_keys_skip_endpoint_probe_lines(tmp_path, frame):
    _d, b = _artifact(tmp_path)
    assert len(RJ.base_judge_keys(b, ("judge", "probe"))) == 3, "unit_id 없는 끝점 0번 검사 줄은 뺌"


def test_arm_loop_turns_off_the_judge_loop_only_for_single_and_aligned():
    loop = {"gen": {"on": True}, "judge": {"tools": ["read_source"], "call_limit": 5}}
    assert RJ._arm_loop(loop, "current") == loop
    assert RJ._arm_loop(loop, "single")["judge"]["on"] is False
    assert RJ._arm_loop(loop, "aligned")["judge"]["on"] is False
    assert loop["judge"].get("on") is None, "묶음 쪽 loop 는 그대로(generate 지문 불변)"


def test_item_id_and_digest_are_stable():
    jis = RJ.judge_input_sha("u", "s/a", "글")
    assert RJ.item_id_of("u", 0, jis) == RJ.item_id_of("u", 0, jis) != RJ.item_id_of("u", None, jis)
    assert RJ.items_digest([{"item_id": "a"}, {"item_id": "b"}]) != RJ.items_digest(
        [{"item_id": "b"}, {"item_id": "a"}]
    )


def test_audit_input_is_refused_only_for_generate(frame):
    """GE81 — 감사 묶음(audits) 금지는 generate 명령에만. rejudge·judge_compare·compare 는 받음(음성 대조: generate 면 지적)."""
    from pmodel_gen import gencheck as GK  # noqa: PLC0415 — 이 시험만 씀

    p = SimpleNamespace(audits=[{"ref": "art://x"}])
    assert [x.item for x in GK.audit_forbidden_findings(p, "generate")] == [
        "audit.forbidden_in_pilot"
    ]
    for cmd in ("rejudge", "judge_compare", "compare", "audit_import"):
        assert GK.audit_forbidden_findings(p, cmd) == []
    assert GK.audit_forbidden_findings(SimpleNamespace(audits=None), "generate") == []
