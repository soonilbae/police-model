# SPDX-License-Identifier: Apache-2.0
"""mix 판 15 — sft-overlay 풀이 몫 규칙 rsn-share-1(MX-rsn — docs/tools/mix.md §52) 구현자 최소 자기 시험. 계약·넓은 음성 대조는 test-engineer 몫.

① 셈 단위(가짜 토큰 셈): 답 줄 기록 10(풀이 31·32·0 토큰 섞음) → 몫 · 눈금 경계(31 = 없음 · 32 = 있음) · by_origin 합 = 전체 ·
   되새김은 답 줄 꼴이어도 판정 밖 · by_route(kept_original·none) · 분모 0 이면 null(판정 안 함) · ok.
② 공용 사본: srw-split-1·rsn-1 함수 넷 = respgen selfrules 소스 그대로(sha) · answer-line-1 = 검증기 정본 바이트 · 같은 입력에서 respgen 함수와 같은 답 ·
   음성 대조(사본 한 줄을 바꾼 소스 트리 → copies_diff 가 잡음).
③ 끝까지(합성 sft 혼합 · 짧은 풀이 swap): 하한 null → 판정 없음·본문 판 13·rationale_min_share 본문에서 빠짐 · 하한 > 몫 → share_unmet(끝 코드 2·산출 없음) ·
   하한 ≤ 몫 → 통과·본문·manifest 판 15·ok 참 · measure 값을 테스트가 따로 센 값과 대조 · 사후 검사 음성 대조(measure 를 바꾸면 mix.overlay_recount).
④ [compat] 골든 — 판 14 코드(기준 커밋 트리 V14_REV)와 판 15 코드로 같은 입력(하한 없음): records·exposure·resolved_config 바이트·content_id 같음,
   measures 는 mix.overlay.rationale 하나만 늘어남.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

import pytest
import test_mix_ov2 as OV2
import test_mix_ovl as OVL
from pmodel_core import manifest as mf
from pmodel_mix import ovmix
from pmodel_mix import rsnshare as RSN
from pmodel_mix.shards import iter_shards

REPO = OVL.REPO
#: 판 14 코드의 기준 커밋(이 회차 앞 — [compat] 골든의 옛 코드, §52.3)
V14_REV = "e70b9c4"
RESPGEN_SRC = REPO / "tools" / "respgen" / "src"


# ───────────────────────────── ① 셈 단위 ─────────────────────────────


def _rec(asst: str, *, applied: bool | None = None, route: str | None = None) -> dict[str, Any]:
    r: dict[str, Any] = {
        "messages": [{"role": "user", "content": "문제"}, {"role": "assistant", "content": asst}],
        "meta": {},
    }
    if applied is not None:
        r["meta"]["selfrw"] = {"applied": applied, **({"route": route} if route else {})}
    return r


def _count(texts: list[str]) -> list[int]:
    """가짜 토큰 셈 — 글자 「가」 하나 = 토큰 하나(그 밖 글자는 0)."""
    return [t.count("가") for t in texts]


def _p(v: list[int]) -> dict[str, Any]:
    return ovmix._p5090(v)


def _al(n_tok: int, **kw: Any) -> dict[str, Any]:
    return _rec(("가" * n_tok) + "\n답: ②", **kw)


def test_share_cut_boundary_and_origins() -> None:
    # 답 줄 기록 10: 풀이 32 토큰 넷(있음) · 31 토큰 셋(없음) · 0 토큰 셋(없음)
    rows = [
        ("swapped_new", _al(32, applied=True, route="teacher_correct")),
        ("swapped_new", _al(31, applied=True, route="teacher_correct")),
        ("swapped_new", _al(32, applied=True, route="rewritten_with_answer")),
        ("swapped_new", _al(0, applied=True)),  # route 없음 → none
        ("kept_original", _al(32, applied=False)),
        ("kept_original", _al(31, applied=False)),
        ("restored", _al(32)),
        ("restored", _al(0)),
        ("base_only", _al(31)),
        ("base_only", _al(0)),
        # 판정 밖 — 자유 글(답 줄 없음) · 되새김(답 줄 꼴이어도)
        ("swapped_new", _rec("가" * 40, applied=True, route="facts_rewrite")),
        ("replay", _al(40)),
        ("replay", _rec("가" * 5)),
    ]
    m = RSN.measure(rows, _count, 0.5, _p)
    assert m["rule"] == "rsn-share-1" and m["cut"] == 32 and m["min_share"] == 0.5
    a = m["answer_line"]
    assert (a["n"], a["with_rationale"]) == (10, 4)
    assert a["share"] == 0.4 and m["ok"] is False
    assert a["tokens"] == _p(sorted([32, 31, 32, 0, 32, 31, 32, 0, 31, 0]))
    # 보고 칸 all — 자유 글·되새김은 응답 전체를 풀이 글로(40 · 40 · 5 → 둘 있음)
    assert m["all"] == {"n": 13, "with_rationale": 6, "share": 6 / 13}
    bo = m["by_origin"]
    assert sum(v["n"] for v in bo.values()) == m["all"]["n"]
    assert sum(v["answer_line_n"] for k, v in bo.items() if k != "replay") == a["n"]
    assert sum(v["with_rationale"] for k, v in bo.items() if k != "replay") == a["with_rationale"]
    assert bo["replay"] == {"n": 2, "answer_line_n": None, "with_rationale": None, "share": None}
    assert bo["swapped_new"] == {"n": 5, "answer_line_n": 4, "with_rationale": 2, "share": 0.5}
    assert bo["kept_original"] == {"n": 2, "answer_line_n": 2, "with_rationale": 1, "share": 0.5}
    br = m["by_route"]
    assert br["teacher_correct"] == {"answer_line_n": 2, "with_rationale": 1, "share": 0.5}
    assert br["rewritten_with_answer"] == {"answer_line_n": 1, "with_rationale": 1, "share": 1.0}
    assert br["facts_rewrite"] == {"answer_line_n": 0, "with_rationale": 0, "share": None}
    assert br["none"] == {"answer_line_n": 1, "with_rationale": 0, "share": 0.0}
    assert br["kept_original"] == {"answer_line_n": 2, "with_rationale": 1, "share": 0.5}
    assert RSN.unmet_message(m) is not None and "0.4000(4/10" in RSN.unmet_message(m)  # type: ignore[operator]
    # 하한 0.4 = 몫 → 통과(같거나 크면) · null → 판정 없음
    assert RSN.measure(rows, _count, 0.4, _p)["ok"] is True
    m0 = RSN.measure(rows, _count, None, _p)
    assert m0["ok"] is None and m0["min_share"] is None and RSN.unmet_message(m0) is None


def test_no_answer_line_records_share_null() -> None:
    """분모 0(답 줄 기록 없음) — 몫 null · 하한이 있어도 판정하지 않음(없음 ≠ 0)."""
    rows = [("swapped_new", _rec("가" * 50, applied=True)), ("replay", _al(0))]
    m = RSN.measure(rows, _count, 0.5, _p)
    assert m["answer_line"] == {
        "n": 0,
        "with_rationale": 0,
        "share": None,
        "tokens": {"p50": None, "p90": None},
    }
    assert m["ok"] is None and RSN.unmet_message(m) is None


def test_multi_turn_is_not_answer_line() -> None:
    """srw-split-1 — [user, assistant] 두 턴이 아니면 답 줄 기록 아님(시스템 턴·다턴)."""
    r = _al(40)
    r["messages"].insert(0, {"role": "system", "content": "s"})
    m = RSN.measure([("base_only", r)], _count, 0.5, _p)
    assert m["answer_line"]["n"] == 0 and m["all"]["with_rationale"] == 1


# ───────────────────────────── ② 공용 사본 ─────────────────────────────


def test_copies_match_respgen_and_verify() -> None:
    assert RSN.copies_diff() == []
    sha = RSN.sources_sha256()
    # answer-line-1 원본 sha = respgen 사본 머리에 적힌 sha(같은 정본)
    head = (RESPGEN_SRC / "pmodel_respgen/_vendor/pmodel_verify/answer_line.py").read_text(
        encoding="utf-8"
    )
    assert f"# sha256: {sha['answer_line.py']}" in head
    sys.path.insert(0, str(RESPGEN_SRC))
    try:
        from pmodel_respgen import selfrules as SR  # noqa: PLC0415, N812 — 시험에서만 다른 도구 직접 대조
    finally:
        sys.path.remove(str(RESPGEN_SRC))
    cases = [
        _al(3),
        _rec("풀이\n\n**답:** ③  \n"),
        _rec("풀이 <think>답: ①</think>\n결론"),
        _rec("답:"),
        _rec(""),
        {"messages": [{"role": "user", "content": "q"}]},
        _rec(unicodedata.normalize("NFD", "한글 풀이\n답: 가")),
    ]
    for c in cases:
        assert RSN.split_kind(c) == SR.split_kind(c), c
        a = c["messages"][-1]["content"]
        for k in ("answer_line", "free"):
            assert RSN.rationale_text(a, k) == SR.rationale_text(a, k)


def test_copy_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 사본 함수 한 줄을 바꾼 소스 트리는 copies_diff 가 잡음."""
    src = tmp_path / "src"
    shutil.copytree(OVL.X.MIX_SRC, src)
    p = src / "pmodel_mix" / "rsnshare.py"
    s = p.read_text(encoding="utf-8")
    bad = s.replace('t = "\\n".join(t.split("\\n")[: ll[0]])', 't = t.split("\\n")[0]', 1)
    assert bad != s
    p.write_text(bad, encoding="utf-8")
    code = f"from pmodel_mix import rsnshare as R; print(R.copies_diff(__import__('pathlib').Path({str(REPO)!r})))"
    r = subprocess.run(
        [sys.executable, "-c", code],
        env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert "rationale_text" in r.stdout, r.stdout
    print("음성 대조[사본 한 줄 변경] →", r.stdout.strip())  # noqa: T201


# ───────────────────────────── ③ 끝까지 ─────────────────────────────


@pytest.fixture(scope="module")
def ow(tmp_path_factory: pytest.TempPathFactory) -> OVL.OvWorld:
    return OVL.OvWorld(tmp_path_factory.mktemp("rsn"))


SHORT = "짧은 풀이."
LONG = "이 문항은 형법 총칙의 죄형법정주의 원칙을 묻습니다. " * 4


def _short_swap(ow: OVL.OvWorld) -> Path:
    """적용 기록(넷째부터)의 새 응답을 짝수는 짧은 풀이 · 홀수는 긴 풀이로 — 경로 칸을 번갈아 적음."""
    rows, _plan = OVL.selfrw_rows(ow.picked)
    for i, r in enumerate(rows):
        sr = r["meta"]["selfrw"]
        if not sr["applied"] or i < 3:  # 원 응답 유지 · 외국 문자 · 벤치 겹침(되돌림) 줄은 그대로
            continue
        r["messages"][-1] = {
            "role": "assistant",
            "content": (SHORT if i % 2 == 0 else LONG) + "\n답: 가나다",
        }
        sr["route"] = "teacher_correct" if i % 2 == 0 else "rewritten_with_answer"
    return ow.make_swap(rows, name="sft-mixed-pick-srw-rsn")


def _independent(d: Path, ow: OVL.OvWorld) -> dict[str, Any]:
    """산출을 따로 읽어 센 답 줄 몫(테스트 쪽 구현 — 마지막 비지 않은 줄이 「답:」 줄(뒤 글 있음)이면 답 줄 기록, 그 앞 글을 토큰 셈).
    fixture 의 「답 10: …」 같은 줄은 answer-line-1 의 답 줄이 아님(쌍점이 「답」 바로 뒤가 아님)."""
    from tokenizers import Tokenizer  # noqa: PLC0415

    tok = Tokenizer.from_file(str(Path(ow.w.tok) / "tokenizer" / "tokenizer.json"))
    replay = {r["id"] for x in ow.replay for r in iter_shards(x / "records")}
    n = w = 0
    for r in iter_shards(d / "records"):
        m = r["messages"]
        if r["id"] in replay or len(m) != 2 or m[0]["role"] != "user":
            continue
        lines = [ln for ln in m[1]["content"].split("\n")]
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines or not re.match(r"^[\s>#*\-]*답\s*\**\s*[:：]\s*\S", lines[-1]):
            continue
        n += 1
        body = unicodedata.normalize("NFC", "\n".join(lines[:-1])).strip()
        w += len(tok.encode(body, add_special_tokens=False).ids) >= 32
    return {"n": n, "with": w}


def test_overlay_null_reports_only(ow: OVL.OvWorld) -> None:
    sw = _short_swap(ow)
    rc, st, err = OVL.run_cmd(
        ow.w, ow.w.root / "runs" / "rsn-null", "sft-overlay", ow.ov_params(swap=ow.w.ref(sw)), "rsn-null"
    )  # fmt: skip
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    m = OVL.meas(d)["mix.overlay.rationale"]
    ind = _independent(d, ow)
    assert (m["answer_line"]["n"], m["answer_line"]["with_rationale"]) == (ind["n"], ind["with"])
    assert 0 < m["answer_line"]["share"] < 1  # 짧은 풀이가 섞여 몫이 한쪽에 붙지 않음(자 의심)
    assert m["min_share"] is None and m["ok"] is None
    body = OV2._body(d)
    assert body["contract_version"] == 13 and "rationale_min_share" not in body["params"]
    assert mf.read_manifest(d)["contract_version"] == 13
    assert m["by_route"]["teacher_correct"]["share"] == 0.0  # 짧은 풀이 갈래
    assert m["by_route"]["rewritten_with_answer"]["share"] == 1.0
    ow.rsn_swap, ow.rsn_share = sw, m["answer_line"]["share"]  # type: ignore[attr-defined]


def test_overlay_share_unmet_and_pass(ow: OVL.OvWorld) -> None:
    sw, share = ow.rsn_swap, ow.rsn_share  # type: ignore[attr-defined]
    hi = round(share + 0.05, 4)
    run_dir = ow.w.root / "runs" / "rsn-hi"
    rc, st, err = OVL.run_cmd(
        ow.w, run_dir, "sft-overlay", ow.ov_params(swap=ow.w.ref(sw), rationale_min_share=hi), "rsn-hi"
    )  # fmt: skip
    assert rc == 2, err
    assert st is not None and st.get("error_type") == "share_unmet", st
    assert OVL.items(st) == ["mix.rationale_share"]
    assert not (ow.w.out / "mix" / "rsn-hi").exists() or not any(
        (p / mf.MANIFEST_NAME).is_file()
        for p in (ow.w.out / "mix" / "rsn-hi").iterdir()
        if p.is_dir()
    )  # 산출 없음
    print("하한 미달 →", st["failures"][0]["message"])  # noqa: T201
    lo = round(share - 0.05, 4)
    rc, st, err = OVL.run_cmd(
        ow.w, ow.w.root / "runs" / "rsn-lo", "sft-overlay", ow.ov_params(swap=ow.w.ref(sw), rationale_min_share=lo), "rsn-lo"
    )  # fmt: skip
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    m = OVL.meas(d)["mix.overlay.rationale"]
    assert m["min_share"] == lo and m["ok"] is True and m["answer_line"]["share"] == share
    assert (
        OV2._body(d)["contract_version"] == 15
        and OV2._body(d)["params"]["rationale_min_share"] == lo
    )
    assert mf.read_manifest(d)["contract_version"] == 15
    # 사후 검사 음성 대조 — measure 를 바꾼 사본은 다시 셈(mix.overlay_recount)에 걸림
    res = shutil.copytree(d, ow.w.root / "rsn-lo-bad")
    assert not ovmix.postcheck(res, out=ow.w.out)
    mm = OVL.meas(res)
    mm["mix.overlay.rationale"]["answer_line"]["share"] = 0.99
    (res / mf.MEASURES_NAME).write_text(json.dumps(mm, ensure_ascii=False), encoding="utf-8")
    got = ovmix.postcheck(res, out=ow.w.out)
    assert "mix.overlay_recount" in {n for n, _m in got}, got


def test_param_range(ow: OVL.OvWorld) -> None:
    for bad in (0, 1.5, -0.1):
        rc, st, err = OVL.run_cmd(
            ow.w, ow.w.root / "runs" / f"rsn-bad-{bad}", "sft-overlay", ow.ov_params(rationale_min_share=bad),
            f"rsn-bad-{bad}", precheck_only=True,
        )  # fmt: skip
        assert rc == 2 and st is not None and st.get("error_type") == "param_invalid", (bad, err)


# ───────────────────────────── ④ [compat] 골든 ─────────────────────────────


def _src_at(rev: str, tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", rev, "tools/mix/src"],
            capture_output=True, check=True, timeout=120,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
    return tmp / "tools" / "mix" / "src"


def test_compat_overlay_same_as_v14(ow: OVL.OvWorld, tmp_path: Path) -> None:
    src = _src_at(V14_REV, tmp_path)
    if src is None:
        pytest.skip(f"git archive {V14_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("v15", None), ("v14", OV2._env(src))):
        rc, st, err = OVL.run_cmd(
            ow.w, ow.w.root / "runs" / f"rsng-{tag}", "sft-overlay", ow.ov_params(), f"rsng-{tag}", env=env
        )  # fmt: skip
        assert rc == 0, err
        got[tag] = ow.w.out / st["overlaid"]
    a, b = got["v14"], got["v15"]
    OV2._same_records(a, b)
    assert OV2._sha(a / mf.RESOLVED_CONFIG_NAME) == OV2._sha(b / mf.RESOLVED_CONFIG_NAME)
    assert OVL.cid(a) == OVL.cid(b)
    assert mf.read_manifest(a)["contract_version"] == mf.read_manifest(b)["contract_version"] == 13
    ma, mb = OV2._strip_time(OVL.meas(a)), OV2._strip_time(OVL.meas(b))
    extra = mb.pop("mix.overlay.rationale")
    assert ma == mb and extra["min_share"] is None
    # 같은 입력에 하한만 준 run 은 기록 바이트 같고 본문 판·params 만 다름(판정만 — 기록을 빼거나 고르지 않음)
    p = copy.deepcopy(ow.ov_params(rationale_min_share=0.01))
    rc, st, err = OVL.run_cmd(ow.w, ow.w.root / "runs" / "rsng-min", "sft-overlay", p, "rsng-min")
    assert rc == 0, err
    c = ow.w.out / st["overlaid"]
    OV2._same_records(b, c)
    bb, bc = OV2._body(b), OV2._body(c)
    assert bc.pop("contract_version") == 15 and bb.pop("contract_version") == 13
    assert bc["params"].pop("rationale_min_share") == 0.01
    assert bb == bc
