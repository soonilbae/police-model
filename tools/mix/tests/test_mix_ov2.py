# SPDX-License-Identifier: Apache-2.0
"""mix 판 13(MX-ov2 — docs/tools/mix.md §44) 구현자 최소 자기 시험. 계약·넓은 음성 대조는 test-engineer 몫.

① 규칙 ov-2 단위: 덧씌운 새 응답의 외국 문자 허용 글자 = 사용자 턴 + meta.qa.answer + 원 응답(base 줄 마지막 assistant 글).
   양성(원 응답에 있던 한자를 옮김 → 걸리지 않음) · 음성(원 응답에도 없는 한자 · 가나 → 걸림) · 되새김(orig 없음)은 sftfilter 판정 그대로.
② 끝까지(원 응답에 한자가 있는 base): 판 13 은 옮긴 한자를 되돌리지 않고, 새 한자·가나는 base 줄로 되돌림(restored.foreign_script) ·
   사후 검사 통과 · 같은 입력을 판 12 코드(ov-1)로 돌리면 그 기록이 되돌려짐(음성 대조 — 차이가 규칙 하나뿐) · 되새김 판정은 두 판 같음 ·
   excluded 열쇠 여섯과 원천별 수지(입력 = candidates + Σexcluded) · 사후 검사 음성 대조(되돌린 줄을 새 응답 줄로 바꿔 넣으면 잡음).
③ [compat] 골든 — 판 12 코드(git 기준 트리 V12_REV)와 판 13 코드로 같은 입력: sft·sft-pick 은 records·exposure·measures(시간 칸 밖)·
   resolved_config 바이트·content_id 같음(본문 판 11·12 고정) · sft-overlay(ov-1 과 결과가 같은 입력)는 records·exposure 바이트 같고
   measures 는 mix.overlay.rule 만, resolved_config 본문은 contract_version 만 다름(판 13 산출 — [compat] 밖, §44.2).
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import sft_fixture as S
import test_mix_ov as TOV
import test_mix_ovl as OVL
from pmodel_core import manifest as mf
from pmodel_mix import ovmix
from pmodel_mix import sftfilter as SQ
from pmodel_mix.shards import iter_shards, write_sharded

REPO = OVL.REPO
#: 판 12 코드의 기준 커밋(이 회차 앞 — [compat] 골든의 옛 코드, §44.2)
V12_REV = "0ed2ff5"
#: 원 응답에만 있는 한자(사용자 턴·meta.qa.answer 에는 없음) — 지어낸 글
ORIG_HAN = "罪刑法定主義"
KANA = chr(0x30A2) + chr(0x30A4)
TAIL = "\n답: 가나다"
EXCLUDED_KEYS = {
    "registry",
    "blocklist",
    "exposure_dup",
    "foreign_script",
    "span_not_in_rationale",
    "bench_overlap",
}


# ───────────────────────────── ① 단위 ─────────────────────────────


def _rec(user: str, asst: str, gold: str) -> dict[str, Any]:
    return {
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": asst}],
        "meta": {"qa": {"answer": gold}, "task": {"form": "open"}},
    }


P_ON = SimpleNamespace(drop_foreign_script=True, drop_span_answer_not_in_rationale=True)
P_OFF = SimpleNamespace(drop_foreign_script=False, drop_span_answer_not_in_rationale=False)


def test_rule_name_and_versions() -> None:
    assert ovmix.OV_RULE == "ov-2"
    assert ovmix.CONTRACT_OF == {"sft-pick": 12, "sft-overlay": 13}


def test_ov2_allows_original_response_chars() -> None:
    base = _rec("질문 글", f"원 응답: {ORIG_HAN} 에 따른다.", "정답 글")
    orig = ovmix.orig_chars(base)
    assert set(orig) == set(SQ._assistant(base))
    moved = _rec("질문 글", f"다시 쓴 풀이 {ORIG_HAN[:2]} 가나다{TAIL}", "정답 글")
    assert ovmix.sq_reason(moved, P_ON, orig=orig) is None  # 양성 — 원 응답의 한자를 옮김
    assert ovmix.sq_reason(moved, P_ON) == "foreign_script"  # 판 12(ov-1) 판정 — 원 응답 없이
    assert ovmix.sq_reason(moved, P_OFF, orig=orig) is None


def test_ov2_still_drops_new_foreign_chars() -> None:
    base = _rec("질문 글", f"원 응답: {ORIG_HAN} 에 따른다.", "정답 글")
    orig = ovmix.orig_chars(base)
    new_han = _rec(
        "질문 글", f"다시 쓴 풀이 {ORIG_HAN[:2]}院 가나다{TAIL}", "정답 글"
    )  # 院 은 어디에도 없음
    assert ovmix.sq_reason(new_han, P_ON, orig=orig) == "foreign_script"
    kana = _rec("질문 글", f"다시 쓴 풀이 {ORIG_HAN[:2]} {KANA} 가나다{TAIL}", "정답 글")
    assert ovmix.sq_reason(kana, P_ON, orig=orig) == "foreign_script"
    # 가나는 원 응답에 있어도 걸림 — 허용 글은 한자 판정에만 쓰임(sftfilter 규칙 ② · 계약 문안 「허용 글 인자에 더함」)
    base_k = _rec("질문 글", f"원 응답 {KANA}", "정답 글")
    assert ovmix.sq_reason(kana, P_ON, orig=ovmix.orig_chars(base_k)) == "foreign_script"


def test_replay_judgement_unchanged() -> None:
    """되새김(orig 없음)은 sftfilter.foreign_script(사용자 턴, 응답, 정답) 그대로 — 판 12 와 같은 판정."""
    cases = [
        _rec("질문 法", "응답 法 가나다", ""),
        _rec("질문", "응답 法 가나다", ""),
        _rec("질문", "응답 法 가나다", "法"),
        _rec("질문", f"응답 {KANA}", ""),
        _rec("질문", "응답 영(零) 가나다", ""),
    ]
    seen = set()
    for r in cases:
        want = SQ.foreign_script(SQ._user(r), SQ._assistant(r), r["meta"]["qa"]["answer"])
        seen.add(want)
        assert (ovmix.sq_reason(r, P_ON) == "foreign_script") is want
    assert seen == {True, False}


# ───────────────────────────── 판 12 코드 ─────────────────────────────


def _v12_src(tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", V12_REV, "tools/mix/src", "tools/mix/tool.toml"],
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    d = tmp / "v12"
    d.mkdir()
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "tools" / "mix" / "src"


@pytest.fixture(scope="module")
def src12(tmp_path_factory: pytest.TempPathFactory) -> Path:
    s = _v12_src(tmp_path_factory.mktemp("src12"))
    if s is None:
        pytest.skip(f"git archive {V12_REV} 를 만들 수 없음(저장소 밖)")
    return s


def _env(src: Path) -> dict[str, str]:
    return {"PYTHONPATH": os.pathsep.join(filter(None, (str(src), os.environ.get("PYTHONPATH"))))}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _strip_time(m: dict[str, Any]) -> dict[str, Any]:
    drop = ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full")
    return {k: v for k, v in m.items() if k not in drop}


def _same_records(a: Path, b: Path) -> None:
    assert sorted(x.name for x in (a / "records").iterdir()) == sorted(
        x.name for x in (b / "records").iterdir()
    )
    for x in (a / "records").iterdir():
        assert _sha(x) == _sha(b / "records" / x.name), x.name
    assert _sha(a / "exposure.jsonl.zst") == _sha(b / "exposure.jsonl.zst")


def _body(d: Path) -> dict[str, Any]:
    return dict(mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"])


# ───────────────────────────── ② 원 응답에 한자가 있는 base ─────────────────────────────


def _han_rows() -> list[dict[str, Any]]:
    """원 응답에만 한자가 있는 사람 저작 기록 열여섯(혼합이 일부만 고름 — meta.qa.answer 는 한자 없음 — 판 12 는 새 응답에 옮긴 한자를 걸어 되돌림)."""
    rows = []
    for n in range(305, 321):
        r = S.sft_record("law", n)
        r["messages"][-1]["content"] += f" {ORIG_HAN} 의 원칙에 따른다."
        rows.append(r)
    return rows


class HanWorld:
    """test_mix_ovl.OvWorld 와 같은 짜임 — base 에 원 응답 한자 기록을 더하고 몫 1.0 으로 모두 고름."""

    def __init__(self, root: Path) -> None:
        w = S.World(root, human_extra=_han_rows())
        w.bqa, w.btext = TOV._bench_artifacts(w)  # type: ignore[attr-defined]
        w.ext = TOV._ext_blocklist(w, [w.bqa])  # type: ignore[attr-defined]
        self.w = w
        rc, st, err = S.run_sft(w, root / "runs" / "sft", TOV.ov_params(w), name="sft-mixed")
        assert rc == 0, err
        self.base = w.out / st["mixed"]
        rc, st, err = OVL.run_cmd(
            w, root / "runs" / "pick", "sft-pick",
            {"base": w.ref(self.base), "pick_share": 1.0, "pick_seed": 0}, "sft-mixed-pick",
        )  # fmt: skip
        assert rc == 0, err
        self.picked = w.out / st["picked"]
        self.model = OVL.CF.commit_art(
            w.out, tool="ckpt", name="model-fx", type_="checkpoint_hf", parents=[],
            write=lambda p: (p / "model").mkdir() or (p / "model" / "config.json").write_text("{}\n"),
        )  # fmt: skip
        rows, self.plan = self.selfrw_rows()
        self.swap = OVL.commit(
            w.out, tool="respgen", command="selfrw", name="sft-mixed-pick-srw", type_="selfrw_jsonl",
            parents=[("mixed", self.picked), ("model", self.model)], rows=rows,
            measures={"respgen.selfrw.counts": {"kept_original": {}}},
        )  # fmt: skip
        # 같은 base 에 「생산자가 적용하지 않은」(원 응답 그대로) 원 응답 한자 기록 하나를 둔 swap — 사후 거름 잔여의 대상 시험
        base_rows = {o["id"]: o for o in iter_shards(self.picked / "records")}
        self.kept_id = self.han[3]
        rows2 = []
        for r in rows:
            if r["id"] == self.kept_id:
                r = copy.deepcopy(base_rows[r["id"]])
                r["meta"]["selfrw"] = {
                    "applied": False,
                    "reason": "answer_mismatch",
                    "model": {"content_id": "fx"},
                    "rule_ref": "srw-1",
                }
            rows2.append(r)
        self.swap_kept = OVL.commit(
            w.out, tool="respgen", command="selfrw", name="sft-mixed-pick-srw-kept", type_="selfrw_jsonl",
            parents=[("mixed", self.picked), ("model", self.model)], rows=rows2,
            measures={"respgen.selfrw.counts": {"kept_original": {"answer_mismatch": 1}}},
        )  # fmt: skip
        self.replay = []
        for src, n in (("hf_oasst2", 12), ("hf_dolly15k", 6)):
            g = OVL.G3.make_general(
                w, OVL.selfgen_rows(src, n), with_clean=False,
                name=f"{src.replace('_', '-')}-general-sft",
            )  # fmt: skip
            sg = OVL.selfgen_rows(src, n)
            if src == "hf_oasst2":  # 되새김 한 건에 한자 — 두 판 모두 excluded.foreign_script
                sg[1]["messages"][-1]["content"] += " 院"
            self.replay.append(
                OVL.commit(
                    w.out,
                    tool="respgen",
                    command="selfgen",
                    name=f"{src.replace('_', '-')}-general-selfgen",
                    type_="general_selfgen_jsonl",
                    parents=[("records", g), ("model", self.model)],
                    rows=sg,
                    measures={"respgen.selfgen.counts": {"dropped": {}}},
                )  # fmt: skip
            )

    def selfrw_rows(self) -> tuple[list[dict[str, Any]], dict[str, str]]:
        han = sorted(
            o["id"] for o in iter_shards(self.picked / "records") if ORIG_HAN in SQ._assistant(o)
        )
        assert len(han) >= 4, han  # 혼합이 고른 것만 base 에 있음
        self.han = han
        new = {
            han[0]: (
                f"다시 쓴 풀이 {ORIG_HAN[:2]} 가나다 입니다.",
                "moved",
            ),  # 원 응답 한자를 옮김 → ov-2 유지
            han[1]: (
                f"다시 쓴 풀이 {ORIG_HAN[:2]}院 가나다 입니다.",
                "new_han",
            ),  # 새 한자 → 되돌림
            han[2]: (f"다시 쓴 풀이 {KANA} 가나다 입니다.", "kana"),  # 가나 → 되돌림
        }
        rows, plan = [], {}
        plain_han_done = False
        for o in iter_shards(self.picked / "records"):
            r = copy.deepcopy(o)
            rid = o["id"]
            if rid in new:
                body, how = new[rid]
            elif rid not in han and not plain_han_done:
                # 원 응답에 한자 없는 기록에 한자 → 되돌림(두 판 같음)
                body, how = f"다시 쓴 풀이 {ORIG_HAN[:2]} 가나다 입니다.", "plain_han"
                plain_han_done = True
            else:
                body, how = f"다시 쓴 풀이 {len(rows)} 가나다 입니다.", "applied"
            r["messages"][-1] = {"role": "assistant", "content": body + TAIL}
            task = r["meta"].get("task")
            if isinstance(task, dict) and task.get("evidence_span") is not None:
                task["evidence_span"] = None
            r["meta"]["selfrw"] = {
                "applied": True,
                "model": {"content_id": "fx"},
                "rule_ref": "srw-1",
            }
            rows.append(r)
            plan[rid] = how
        return rows, plan

    def ov_params(self, **over: Any) -> dict[str, Any]:
        w = self.w
        p = {
            "base": w.ref(self.picked),
            "swap": w.ref(self.swap),
            "replay": [w.ref(d) for d in self.replay],
            "registry": w.ref(w.reg0),
            "registry_v01": w.ref(w.reg01),
            "blocklist": w.ref(w.blocklist),
            "blocklist_add": [w.ref(w.blocklist_add), w.ref(w.ext)],  # type: ignore[attr-defined]
            "bench_qa": [w.ref(w.bqa)],  # type: ignore[attr-defined]
            "bench_text": [w.ref(w.btext)],  # type: ignore[attr-defined]
            "tokenizer": w.ref(w.tok),
            "replay_share": 0.1,  # base 가 OvWorld 보다 커서 되새김 재료 안에 들게
            "replay_weights": {"hf_oasst2": 0.6, "hf_dolly15k": 0.4},
            "seed": "ov-fx",
            "share_tolerance": {"share_abs": 0.01, "budget_rel": 0.02},
            "drop_foreign_script": True,
            "drop_span_answer_not_in_rationale": True,
        }
        p.update(over)
        return p


@pytest.fixture(scope="module")
def hw(tmp_path_factory: pytest.TempPathFactory) -> HanWorld:
    return HanWorld(tmp_path_factory.mktemp("ov2"))


def _by_id(d: Path) -> dict[str, str]:
    return {json.loads(s)["id"]: s for s in ovmix.iter_lines(d)}


def _excluded_balance(ov: dict[str, Any], n_in: dict[str, int]) -> None:
    for src, n in n_in.items():
        b = ov["replay"]["by_source"][src]
        assert set(b["excluded"]) == EXCLUDED_KEYS, b["excluded"]
        assert b["candidates"] + sum(v for v in b["excluded"].values() if v) == n, (src, b)


def test_overlay_ov2_end_to_end_and_v12_contrast(hw: HanWorld, src12: Path) -> None:
    got: dict[str, Path] = {}
    for tag, env in (("v13", None), ("v12", _env(src12))):
        rc, st, err = OVL.run_cmd(
            hw.w, hw.w.root / "runs" / f"ov-{tag}", "sft-overlay", hw.ov_params(), f"ov-{tag}",
            env=env,
        )  # fmt: skip
        assert rc == 0, err
        got[tag] = hw.w.out / st["overlaid"]
    base, swap = _by_id(hw.picked), _by_id(hw.swap)
    out13, out12 = _by_id(got["v13"]), _by_id(got["v12"])
    assert sorted(hw.plan.values()).count("applied") > 10
    for rid, how in hw.plan.items():
        want13 = swap[rid] if how in ("moved", "applied") else base[rid]
        assert out13[rid] == want13, (rid, how)
        want12 = swap[rid] if how == "applied" else base[rid]  # 판 12 는 옮긴 한자도 되돌림
        assert out12[rid] == want12, (rid, how)
    # 차이는 규칙 하나 — 옮긴 한자 기록 한 줄뿐(되새김 고르기 같음)
    diff = sorted(k for k in set(out13) | set(out12) if out13.get(k) != out12.get(k))
    assert diff == [k for k, h in hw.plan.items() if h == "moved"]
    o13 = OVL.meas(got["v13"])["mix.overlay"]
    o12 = OVL.meas(got["v12"])["mix.overlay"]
    assert o13["rule"] == "ov-2" and o12["rule"] == "ov-1"
    assert o13["swap"]["restored"] == {
        "foreign_script": 3,
        "span_not_in_rationale": 0,
        "bench_overlap": 0,
    }
    assert o12["swap"]["restored"]["foreign_script"] == 4
    assert o13["swap"]["applied"] == o12["swap"]["applied"] + 1
    assert o13["replay"] == o12["replay"]  # ⓒ 되새김 판정 같음
    assert o13["replay"]["by_source"]["hf_oasst2"]["excluded"]["foreign_script"] == 1
    _excluded_balance(o13, {"hf_oasst2": 12, "hf_dolly15k": 6})
    assert mf.read_manifest(got["v13"])["contract_version"] == 13
    assert mf.read_manifest(got["v12"])["contract_version"] == 12
    assert ovmix.postcheck(got["v13"]) == []


def test_overlay_unapplied_original_han_not_residual(hw: HanWorld, src12: Path) -> None:
    """생산자가 적용하지 않은(원 응답 그대로) 기록의 원 응답 한자는 새 응답이 아님 — 판 13 은 유지·사후 검사 통과.
    판 12 코드는 사후 거름 잔여가 그 기록까지 sq-1 로 봐 실행이 멈춤(계획은 두고 사후 검사만 거는 불일치 — §45.2)."""
    p = hw.ov_params(swap=hw.w.ref(hw.swap_kept))
    rc, st, err = OVL.run_cmd(hw.w, hw.w.root / "runs" / "ovk-v13", "sft-overlay", p, "ovk-v13")
    assert rc == 0, err
    d = hw.w.out / st["overlaid"]
    assert _by_id(d)[hw.kept_id] == _by_id(hw.swap_kept)[hw.kept_id]
    assert ORIG_HAN in SQ._assistant(json.loads(_by_id(d)[hw.kept_id]))
    assert OVL.meas(d)["mix.overlay"]["swap"]["kept_original"] == {"answer_mismatch": 1}
    assert ovmix.postcheck(d) == []
    rc, st, err = OVL.run_cmd(
        hw.w, hw.w.root / "runs" / "ovk-v12", "sft-overlay", p, "ovk-v12", env=_env(src12)
    )
    assert rc != 0
    assert "mix.sft_filters_residual" in OVL.items(st), (OVL.items(st), err)


def _tamper(src: Path, dst: Path, rid: str, row: dict[str, Any]) -> Path:
    shutil.copytree(src, dst)
    rows = [row if o["id"] == rid else o for o in iter_shards(dst / "records")]
    for p in (dst / "records").glob("*.zst"):
        p.unlink()
    write_sharded(dst / "records", rows, 50_000)
    return dst


def test_overlay_postcheck_negative_control(hw: HanWorld, tmp_path: Path) -> None:
    """음성 대조 둘. (가) 되돌린 기록(원 응답에 없는 한자) 줄을 새 응답 줄로 바꿔 넣음 → 줄 대조(mix.overlay_recount)가 잡음.
    (나) 유지한 기록(원 응답 한자를 옮김)의 새 응답에 원 응답에도 없는 한자를 더함 → 줄 대조 + 거름 잔여(원 응답을 허용 글로 같은 인자)가 잡음.
    반대로 손대지 않은 산출의 사후 검사 통과(끝까지 시험)는 거름 잔여가 원 응답 한자를 허용함을 보임."""
    rc, st, err = OVL.run_cmd(
        hw.w, hw.w.root / "runs" / "ov-nc", "sft-overlay", hw.ov_params(), "ov-nc"
    )
    assert rc == 0, err
    d0 = hw.w.out / st["overlaid"]
    sw = {o["id"]: o for o in iter_shards(hw.swap / "records")}
    rid = next(k for k, h in hw.plan.items() if h == "new_han")
    da = _tamper(d0, tmp_path / "a", rid, sw[rid])
    names = {n for n, _m in ovmix.postcheck(da, out=hw.w.out)}
    assert "mix.overlay_recount" in names, names
    rid = next(k for k, h in hw.plan.items() if h == "moved")
    row = copy.deepcopy(sw[rid])
    row["messages"][-1]["content"] = row["messages"][-1]["content"].replace(
        "가나다 입니다", "院 가나다 입니다"
    )
    db = _tamper(d0, tmp_path / "b", rid, row)
    got = ovmix.postcheck(db, out=hw.w.out)
    names = {n for n, _m in got}
    assert {"mix.overlay_recount", "mix.sft_filters_residual"} <= names, names
    assert any(
        rid in m and "foreign_script" in m for n, m in got if n == "mix.sft_filters_residual"
    )


# ───────────────────────────── ③ [compat] 골든 ─────────────────────────────


@pytest.fixture(scope="module")
def ow(tmp_path_factory: pytest.TempPathFactory) -> OVL.OvWorld:
    return OVL.OvWorld(tmp_path_factory.mktemp("ovl2"))


def test_compat_sft_and_pick_same_as_v12(ow: OVL.OvWorld, src12: Path) -> None:
    w = ow.w
    # sft(승인 혼합 꼴) — 판 12 코드 대 이 판 코드(ow.base)
    rc, st, err = S.run_sft(
        w, w.root / "runs" / "sft-v12", TOV.ov_params(w), name="sft-mixed-v12", src=src12
    )
    assert rc == 0, err
    a = w.out / st["mixed"]
    # sft-pick — 같은 base 에서
    rc, st, err = OVL.run_cmd(
        w, w.root / "runs" / "pick-v12", "sft-pick", ow.pick_params(), "sft-mixed-pick-v12",
        env=_env(src12),
    )  # fmt: skip
    assert rc == 0, err
    pa = w.out / st["picked"]
    for old, new, ver in ((a, ow.base, 11), (pa, ow.picked, 12)):
        _same_records(old, new)
        assert _sha(old / mf.RESOLVED_CONFIG_NAME) == _sha(new / mf.RESOLVED_CONFIG_NAME)
        mo, mn = _strip_time(OVL.meas(old)), _strip_time(OVL.meas(new))
        # 조율자 결정 Q-rel2-1 (a) — 설정 읽기 보고 칸만 새 소유 잎 수만큼 다름
        OVL.config_reads_shift(mo, mn)
        assert mo == mn
        assert OVL.cid(old) == OVL.cid(new)
        assert mf.read_manifest(old)["contract_version"] == ver
        assert mf.read_manifest(new)["contract_version"] == ver


def test_compat_overlay_records_same_as_v12(ow: OVL.OvWorld, src12: Path) -> None:
    """ov-1 과 결과가 같은 입력(원 응답에 한자 없음) — 산출 기록·노출 바이트 같음, 다른 것은 판·규칙 이름뿐."""
    w = ow.w
    got = {}
    for tag, env in (("v13", None), ("v12", _env(src12))):
        rc, st, err = OVL.run_cmd(
            w, w.root / "runs" / f"ovg-{tag}", "sft-overlay", ow.ov_params(), f"ovg-{tag}",
            env=env,
        )  # fmt: skip
        assert rc == 0, err
        got[tag] = w.out / st["overlaid"]
    a, b = got["v12"], got["v13"]
    _same_records(a, b)
    ma, mb = _strip_time(OVL.meas(a)), _strip_time(OVL.meas(b))
    assert ma["mix.overlay"].pop("rule") == "ov-1"
    assert mb["mix.overlay"].pop("rule") == "ov-2"
    # 판 15(§52.2 — 회차 MX-rsn): 이 판 코드는 풀이 몫 measure 하나를 더 냄(measures 는 content_id 밖 — 대조는 tests/test_mix_rsn.py)
    assert (
        "mix.overlay.rationale" not in ma and mb.pop("mix.overlay.rationale")["min_share"] is None
    )
    assert ma == mb
    ba, bb = _body(a), _body(b)
    assert ba.pop("contract_version") == 12
    assert bb.pop("contract_version") == 13
    assert ba == bb
    assert OVL.cid(a) != OVL.cid(b)  # 판 13 산출 — [compat] 밖(§44.2)
