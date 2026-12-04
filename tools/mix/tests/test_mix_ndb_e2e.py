# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 별칭(NS·S·R·RF·OVL·NDB·X)·보고 줄
"""mix 판 15 ③ — 근접 지문 차단(docs/tools/mix.md §54, 회차 MX-ndb) 구현자 최소 자기 시험 ② 끝까지(명령 하위 프로세스).

합성 입력만(지어낸 글). 심은 지문 줄 = 학습 기록 몇 개의 질문(완전 일치·밴드만 같은 근접 줄 둘 다)·다턴 기록의 둘째 사용자 턴·지시만 있는 턴(대조 불가).
① sft: 적중·대조 불가 기록이 빠지고 measure 가 따로 센 값과 같음 · 장부 사유 blocklist 로 닫힘 · 사후 검사 통과 · 판 15 표지 ·
   음성 대조(규칙 끔 = 같은 기록이 거름을 지나 장부 차단이 그만큼 적음) · 짝 검사(목록만 주고 끔 · 켜고 목록 없음 · 옛 판 목록) ·
   일부러 죽였다 재개해도 같은 바이트 · near_block 끈 run = 판 14 코드와 같은 바이트(골든).
② rl: 끄면 심은 과제·쌍이 산출에 남음(독립 판정으로 셈) · 켜면 빠지고 산출 둘 각각의 measure · 골든.
③ blend-relevance: 붙인 문답 가운데 심은 둘(생성·규칙)이 빠짐 · 사후 다시 셈 · blend 명령은 거부 · 골든.
④ near-allow → sft-overlay: 허용 집합(기록 id 만) · 결정적 · 두 overlay(응답만 다른 swap)가 같은 final_ids_sha256 · 입력 다른 허용 집합 거부 · 골든.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import mix_fixture as X
import ndb_support as NS
import pytest
import rel_fixture as RF
import rl_fixture as R
import sft_fixture as S
import test_mix_ov as TOV
import test_mix_ovl as OVL
from pmodel_core import manifest as mf
from pmodel_mix import ndb as NDB
from pmodel_mix import nearallow, ovmix, rlmix, sftmix
from pmodel_mix.shards import iter_shards, read_jsonl_zst

REPO = X.REPO
#: 판 15 MX-ndb 앞 코드(판 14·rsn 까지 — [compat] 골든의 옛 코드)
BASE_REV = "4dc1931"
TIME = ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full")


def _src_at(tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", BASE_REV, "tools/mix/src", "tools/mix/tool.toml"],
            capture_output=True, check=True, timeout=120,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    d = tmp / "base"
    d.mkdir()
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "tools" / "mix" / "src"


def _env(src: Path) -> dict[str, str]:
    return {"PYTHONPATH": os.pathsep.join(filter(None, (str(src), os.environ.get("PYTHONPATH"))))}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


def _body(d: Path) -> dict[str, Any]:
    return mf.read_resolved_config(d / mf.RESOLVED_CONFIG_NAME)["body"]


def _ids(d: Path, sub: str = "records") -> list[str]:
    return [r["id"] for r in iter_shards(d / sub)]


def _same_bytes(a: Path, b: Path, *, content_id: bool = True) -> None:
    """골든 — logs·manifest·measures 밖 파일 바이트 같음 · measures(시간 칸 밖) 같음 · 판·params_hash(·content_id) 같음."""

    def files(d: Path) -> list[str]:
        return sorted(
            x.relative_to(d).as_posix()
            for x in d.rglob("*")
            if x.is_file() and x.relative_to(d).parts[0] != "logs" and x.name not in ("manifest.json", "measures.json")
        )  # fmt: skip

    assert files(a) == files(b)
    for f in files(a):
        assert _sha(a / f) == _sha(b / f), f
    ma, mb = _meas(a), _meas(b)
    for k in TIME:
        ma.pop(k, None), mb.pop(k, None)
    assert ma == mb
    fa, fb = mf.read_manifest(a), mf.read_manifest(b)
    assert (
        fa["contract_version"] == fb["contract_version"] and fa["params_hash"] == fb["params_hash"]
    )
    if content_id:
        assert fa["content_id"] == fb["content_id"]


def _items(st: dict[str, Any] | None) -> list[str]:
    assert st is not None
    return [x["item"] for x in st.get("failures") or []]


def _q(r: dict[str, Any]) -> str:
    return str(r["meta"]["qa"]["question"])


# ───────────────────────────── ① sft ─────────────────────────────

EXTRA_Q = "가상 다턴 대화 끝에 나온 평가 문항 같은 질문 글은 다음 가운데 무엇인가 하는 물음"
EXTRA_OPTS = ["가상 보기 하나", "가상 보기 둘", "가상 보기 셋", "가상 보기 넷"]
PASS_Q = "걸리지 않는 가상 객관식 질문 글 하나는 무엇이라고 할 수 있는가"
#: 심은 구조 칸 질문 둘(fixture 의 다른 기록과 근접하지 않게 글을 따로 지음 — 「[src:nnn] … 질문 n …」 꼴끼리는 서로 근접)
D1 = "가상 순찰 구역 재편 계획에서 야간 근무조 편성 원칙으로 옳은 설명을 고르는 지어낸 문항"
D2 = "가상 유실물 보관 절차에 관하여 보관 기간이 지난 물건의 처리 순서를 묻는 지어낸 문항"


def _extras() -> list[dict[str, Any]]:
    a = S.sft_record("hf_oasst2", 901)
    a["meta"]["qa"] = None
    a["messages"] = [
        {"role": "user", "content": "안녕하세요 가상 대화를 시작합니다"},
        {"role": "assistant", "content": "네 말씀하세요"},
        {"role": "user", "content": NS.render7(EXTRA_Q, [EXTRA_OPTS[i] for i in (2, 0, 3, 1)])},
        {"role": "assistant", "content": "답: A"},
    ]
    b = S.sft_record("hf_oasst2", 902)
    b["meta"]["qa"] = None
    b["messages"] = [
        {
            "role": "user",
            "content": NS.render7(PASS_Q, ["가 보기", "나 보기", "다 보기", "라 보기"]),
        },
        {"role": "assistant", "content": "답: B"},
    ]
    c = S.sft_record("hf_oasst2", 903)
    c["meta"]["qa"] = None
    c["messages"] = [
        {"role": "user", "content": NDB.NDB_INSTRUCTIONS_V1["eval:genscore.GEN_INST_V1"]},
        {"role": "assistant", "content": "답: C"},
    ]
    return [a, b, c, S.sft_record("hf_oasst2", 904, q=D1), S.sft_record("hf_oasst2", 905, q=D2)]


class SftWorld:
    def __init__(self, root: Path) -> None:
        self.w = S.World(root, human_extra=_extras())
        near2 = {
            "part": "sealed_418", "eval_ref": NS.ref_of("sealed_418", 4), "len_norm": NS.norm_len(D2),
            "exact_key": "sha256:" + "a" * 64, "bands": NS.bands_of(D2),
        }  # fmt: skip
        self.planted = {
            "dev_299": [NS.row("dev_299", 3, D1)],
            "sealed_418": [near2],
            "aux_1000": [NS.row("aux_1000", 9, EXTRA_Q, EXTRA_OPTS)],
        }
        self.rows = NS.rows_with(self.planted)
        self.lst = NS.commit_list(self.w.out, self.rows)
        self.hit_ids = {"sft:hf_oasst2:0904", "sft:hf_oasst2:0905", "sft:hf_oasst2:0901"}
        self.unscannable_ids = {"sft:hf_oasst2:0903"}
        # 기대값을 pbench 출처 판정으로 따로 셈(입력 전부) — fixture 설계 확인(심은 셋만 걸림)
        rh = NS.record_hit(self.rows)
        allrecs = [*self.w.human_rows, *self.w.gen_rows]
        assert {r["id"] for r in allrecs if rh(r)} == self.hit_ids

    def params(self, **over: Any) -> dict[str, Any]:
        p = self.w.params(S.config_views(TOV.VIEW_FIX))
        p.update(over)
        return p

    def on(self, **over: Any) -> dict[str, Any]:
        return self.params(leak_list=self.w.ref(self.lst), near_block=True, **over)


@pytest.fixture(scope="module")
def sw(tmp_path_factory: pytest.TempPathFactory) -> SftWorld:
    return SftWorld(tmp_path_factory.mktemp("ndb-sft"))


def test_sft_blocks_and_measures(sw: SftWorld) -> None:
    rc, st, err = S.run_sft(sw.w, sw.w.root / "runs" / "on", sw.on(), name="sft-ndb-on")
    assert rc == 0, err
    d = sw.w.out / st["mixed"]
    out_ids = {i.split("~r")[0] for i in _ids(d)}
    assert not (out_ids & (sw.hit_ids | sw.unscannable_ids))
    m = _meas(d)[NDB.MEASURE]
    assert m["rule"] == "ndb-1" and m["text_rule"] == "ndb-text-1"
    assert m["list_content_id"] == mf.read_manifest(sw.lst)["content_id"]
    assert m["parts"] == NS.PARTS
    assert m["hits"] == {
        "by_part": {
            "dev_299": 1,
            "frozen_dev_505": 0,
            "sealed_418": 1,
            "sealed_996": 0,
            "aux_1000": 1,
        },
        "exact": 2,
        "band": 1,
    }
    assert m["unscannable"] == 1 and m["dropped"] == 4
    assert m["by_source"] == {"hf_oasst2": 4} and m["unscannable_by_source"] == {"hf_oasst2": 1}
    assert (
        m["turn_scanned_no_struct"]["records"] == 2
    )  # 0901(다턴)·0902(지시 붙은 턴) — 0903 은 글이 없어 대조 불가
    led = _meas(d)["mix.sft_ledger"]
    dr = led["dropped"]
    before = (
        dr["excluded_source"]
        + dr["exclude_doc_v01"]
        + dr["registered_unit_v01"]
        + (dr["blocklist"] - 4)
    )
    assert m["checked_records"] == led["in"] - before
    # 산출을 독립 판정(pbench 출처로 지은 목록 · 판정기는 사본)으로 다시 봐도 적중 0
    rh = NS.record_hit(sw.rows)
    assert not [r["id"] for r in iter_shards(d / "records") if rh(r)]
    body = _body(d)
    assert body["contract_version"] == 15 and body["params"]["near_block"] is True
    assert body["params"]["leak_list"]["content_id"] == mf.read_manifest(sw.lst)["content_id"]
    assert mf.read_manifest(d)["contract_version"] == 15
    assert {pp["role"] for pp in mf.read_manifest(d)["parents"]} >= {"human", "registry"}
    assert "leak_list" not in {
        pp["role"] for pp in mf.read_manifest(d)["parents"]
    }  # 제어 입력 — parents 밖
    assert sftmix.postcheck(d) == []
    sw.on_dir = d  # type: ignore[attr-defined]
    print("sft 근접 차단 measure →", json.dumps(m, ensure_ascii=False))  # noqa: T201


def test_sft_negative_control_rule_off(sw: SftWorld) -> None:
    """음성 대조 — 같은 입력에서 규칙을 끄면 심은 기록이 거름을 지나(장부 차단이 4 적음) 산출에 들 수 있음 · 끈 run 은 판 11 본문."""
    rc, st, err = S.run_sft(sw.w, sw.w.root / "runs" / "off", sw.params(), name="sft-ndb-off")
    assert rc == 0, err
    d = sw.w.out / st["mixed"]
    on = _meas(sw.on_dir)["mix.sft_ledger"]["dropped"]["blocklist"]  # type: ignore[attr-defined]
    assert _meas(d)["mix.sft_ledger"]["dropped"]["blocklist"] == on - 4
    assert NDB.MEASURE not in _meas(d)
    body = _body(d)
    assert (
        body["contract_version"] == 11
        and "near_block" not in body["params"]
        and "leak_list" not in body["params"]
    )
    rh = NS.record_hit(sw.rows)
    left = sorted(r["id"] for r in iter_shards(d / "records") if rh(r))
    # 끈 run 에서는 심은 기록이 거름을 지남(장부 차단 4 적음) — 산출에 실제로 든 것은 표집에 달림(보고만, 강한 음성 대조는 rl)
    print("음성 대조[규칙 끔] → 산출에 남은 적중 기록", left)  # noqa: T201
    # 사후 검사 음성 대조 — 켠 run 산출의 measure 를 바꾸면 mix.near_block_residual 이 잡음
    res = sw.w.root / "tamper"
    import shutil  # noqa: PLC0415

    shutil.copytree(sw.on_dir, res)  # type: ignore[attr-defined]
    mm = _meas(res)
    mm[NDB.MEASURE]["dropped"] = 3
    (res / mf.MEASURES_NAME).write_text(json.dumps(mm, ensure_ascii=False), encoding="utf-8")
    got = {n for n, _m in sftmix.postcheck(res, out=sw.w.out)}
    assert NDB.RESIDUAL_CHECK in got, got


@pytest.mark.parametrize(
    "case", ["list_without_switch", "switch_without_list", "old_rule", "missing_part"]
)
def test_sft_precheck_pairs_and_list_versions(sw: SftWorld, case: str) -> None:
    w = sw.w
    if case == "list_without_switch":
        p, want = sw.params(leak_list=w.ref(sw.lst)), ("param_invalid", "params.near_block_inputs")
    elif case == "switch_without_list":
        p, want = sw.params(near_block=True), ("input_invalid", "inputs.leak_list_parts")
    else:
        rows = sw.rows if case == "old_rule" else [r for r in sw.rows if r["part"] != "sealed_996"]
        bad = NS.commit_list(
            w.out,
            rows,
            name=f"eval-leak-{case.replace('_', '-')}",
            rule="leakprint-1" if case == "old_rule" else "leakprint-1b",
        )
        p, want = (
            sw.params(leak_list=w.ref(bad), near_block=True),
            ("input_invalid", "inputs.leak_list_parts"),
        )
    rc, st, err = S.run_sft(
        w, w.root / "runs" / f"pc-{case}", p, name=f"pc-{case}", precheck_only=True
    )
    assert rc == 2, err
    assert st["error_type"] == want[0] and want[1] in _items(st), st
    print(f"시작 전 거부[{case}] →", st["failures"][0]["message"][:160])  # noqa: T201


def test_sft_resume_after_crash_same_bytes(sw: SftWorld) -> None:
    p = sw.on()
    rc, _st, _e = S.run_sft(
        sw.w,
        sw.w.root / "runs" / "crash",
        p,
        name="sft-ndb-crash",
        env={"PMODEL_MIX_BREAK": "crash_after_chunks:1"},
    )
    assert rc == 75
    rc, st, err = S.run_sft(sw.w, sw.w.root / "runs" / "resume", p, name="sft-ndb-crash")
    assert rc == 0, err
    d = sw.w.out / st["mixed"]
    assert mf.read_manifest(d)["resumed_from"] is not None
    a = sw.on_dir  # type: ignore[attr-defined]
    for f in ("records/shard_000000.jsonl.zst", "exposure.jsonl.zst", mf.RESOLVED_CONFIG_NAME):
        assert _sha(a / f) == _sha(d / f), f
    assert mf.read_manifest(d)["content_id"] == mf.read_manifest(a)["content_id"]


def test_sft_golden_off_equals_base_code(sw: SftWorld, tmp_path: Path) -> None:
    src = _src_at(tmp_path)
    if src is None:
        pytest.skip(f"git archive {BASE_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("base", _env(src)), ("new", None)):
        rc, st, err = S.run_sft(
            sw.w, sw.w.root / "runs" / f"gold-{tag}", sw.params(), name=f"sft-gold-{tag}", env=env
        )
        assert rc == 0, (tag, err[-1500:])
        got[tag] = sw.w.out / st["mixed"]
    _same_bytes(got["base"], got["new"])
    assert mf.read_manifest(got["new"])["contract_version"] == 11


# ───────────────────────────── ② rl ─────────────────────────────


RL_TASK_Q = "가상 교통 단속 장비 점검 일지에 적힌 측정값의 보관 기간을 묻는 지어낸 과제 글"
RL_PAIR_Q = "가상 분실 신고 접수 대장에서 접수 번호를 매기는 규칙을 묻는 지어낸 쌍 질문 글"


@pytest.fixture(scope="module")
def rw(tmp_path_factory: pytest.TempPathFactory) -> R.RlWorld:
    """심은 과제·쌍은 따로 지은 글(fixture 의 「[src:nnn] 다음 글을 읽고 …」 꼴끼리는 숫자만 달라 서로 근접 — 그 하나를 심으면 쌍이 모두 걸려 산출 0)."""
    task = R.task_record("aihub_mrc016", 90, q=RL_TASK_Q, rid="task:aihub_mrc016:0090")
    pair = R.pair_record("aihub_mrc016", 90, "answer_preferred", q=RL_PAIR_Q, qa_id="qa-mrc-90")
    orig = R.pair_rows

    def pair_rows() -> dict[str, list[dict[str, Any]]]:
        d = orig()
        d["pairs[0]"] = [*d["pairs[0]"], pair]
        return d

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(R, "pair_rows", pair_rows)
        w = R.RlWorld(tmp_path_factory.mktemp("ndb-rl"), task_extra=[task])
    w.ndb_planted = {"tasks": task["id"], "pairs": pair["id"]}  # type: ignore[attr-defined]
    w.ndb_rows = NS.rows_with({  # type: ignore[attr-defined]
        "dev_299": [NS.row("dev_299", 5, RL_TASK_Q)],
        "frozen_dev_505": [NS.row("frozen_dev_505", 2, RL_PAIR_Q)],
    })  # fmt: skip
    w.ndb_list = NS.commit_list(w.out, w.ndb_rows)  # type: ignore[attr-defined]
    rh = NS.record_hit(w.ndb_rows)  # type: ignore[attr-defined]
    allrecs = [*w.task_rows["tasks[0]"], *w.task_rows["tasks[1]"], *w.pair_rows["pairs[0]"]]
    assert {r["id"] for r in allrecs if rh(r)} == set(w.ndb_planted.values())  # type: ignore[attr-defined]
    return w


def test_rl_off_keeps_planted_on_blocks(rw: R.RlWorld) -> None:
    rh = NS.record_hit(rw.ndb_rows)  # type: ignore[attr-defined]
    rc, st, err = R.run_rl(rw, rw.root / "runs" / "off", rw.params(), name="rl-ndb-off")
    assert rc == 0, err
    off = {k: rw.out / st[k] for k in (rlmix.ROLE_TASKS, rlmix.ROLE_PAIRS)}
    left = {k: {r["id"] for r in iter_shards(d / "records") if rh(r)} for k, d in off.items()}
    # 음성 대조: 끄면 심은 과제·쌍이 산출에 그대로
    assert (
        rw.ndb_planted["tasks"] in left[rlmix.ROLE_TASKS]
        and rw.ndb_planted["pairs"] in left[rlmix.ROLE_PAIRS]
    )  # type: ignore[attr-defined]
    print("음성 대조[규칙 끔] → 산출에 남은 적중", {k: len(v) for k, v in left.items()})  # noqa: T201
    rc, st, err = R.run_rl(
        rw, rw.root / "runs" / "on", rw.params(leak_list=rw.ref(rw.ndb_list), near_block=True), name="rl-ndb-on"  # type: ignore[attr-defined]
    )  # fmt: skip
    assert rc == 0, err
    for role, part in ((rlmix.ROLE_TASKS, "dev_299"), (rlmix.ROLE_PAIRS, "frozen_dev_505")):
        d = rw.out / st[role]
        on_ids = set(_ids(d))
        assert not on_ids & left[role]
        if role == rlmix.ROLE_TASKS:  # 과제는 상한에 안 닿는 fixture — 산출 = 끈 산출 − 적중
            assert on_ids == set(_ids(off[role])) - left[role]
        m = _meas(d)[NDB.MEASURE]
        assert (
            m["hits"]["exact"] >= 1
            and m["hits"]["by_part"][part] == m["hits"]["exact"] + m["hits"]["band"]
        )
        assert m["unscannable"] == 0 and m["dropped"] == m["hits"]["exact"] + m["hits"][
            "band"
        ] >= len(left[role])
        assert m["list_content_id"] == mf.read_manifest(rw.ndb_list)["content_id"]  # type: ignore[attr-defined]
        dd = (
            _meas(d)["mix.rl_ledger"]["dropped"]["blocklist"]
            - _meas(off[role])["mix.rl_ledger"]["dropped"]["blocklist"]
        )
        assert dd == m["dropped"]
        assert _body(d)["contract_version"] == 15 and mf.read_manifest(d)["contract_version"] == 15
        assert rlmix.postcheck(d) == []
        assert NDB.MEASURE not in _meas(off[role]) and _body(off[role])["contract_version"] == 11


def test_rl_golden_off_equals_base_code(rw: R.RlWorld, tmp_path: Path) -> None:
    src = _src_at(tmp_path)
    if src is None:
        pytest.skip(f"git archive {BASE_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("base", _env(src)), ("new", None)):
        rc, st, err = R.run_rl(
            rw, rw.root / "runs" / f"gold-{tag}", rw.params(), name=f"rl-gold-{tag}", env=env
        )
        assert rc == 0, (tag, err[-1500:])
        got[tag] = st
    for role in (rlmix.ROLE_TASKS, rlmix.ROLE_PAIRS):
        _same_bytes(rw.out / got["base"][role], rw.out / got["new"][role])


# ───────────────────────────── ③ blend-relevance ─────────────────────────────


@pytest.fixture(scope="module")
def bw(tmp_path_factory: pytest.TempPathFactory) -> RF.World:
    return RF.World(tmp_path_factory.mktemp("ndb-rel"))


def _rel_params(w: RF.World, **over: Any) -> dict[str, Any]:
    return RF.rel_params(w, RF.rel_views(relevance=RF.RELEVANCE), **over)


def _qa_used(d: Path) -> set[str]:
    return {r["id"] for r in read_jsonl_zst(d / "qa_items.jsonl.zst")}


def test_blend_relevance_blocks_planted_qa(bw: RF.World) -> None:
    rc, st, err = RF.BF.run_blend(bw, bw.root / "runs" / "off", _rel_params(bw), name="rel-ndb-off")
    assert rc == 0, (st, err[-1500:])
    off = bw.out / st["binidx"]
    used = _qa_used(off)
    gen = next(r for r in iter_shards(bw.qa / "records") if r["id"] in used)
    rule = next(
        r for r in iter_shards(bw.rule_qa / "records") if r["id"] in used and r["qa"].get("options")
    )
    rows = NS.rows_with({
        "dev_299": [NS.row("dev_299", 1, str(gen["meta"]["qa"]["question"] or gen["meta"]["qa"]["instruction"]))],
        "sealed_996": [NS.row("sealed_996", 1, str(rule["meta"]["qa"]["question"]), [str(o) for o in rule["qa"]["options"]])],
    })  # fmt: skip
    lst = NS.commit_list(bw.out, rows, name="eval-leak-rel-fx")
    # 기대값 — pbench 출처 판정(문답 꼴 qa · 심은 둘과 그 근접: fixture 문답은 틀이 같아 서로 근접할 수 있음)
    rh = NS.record_hit(rows, "qa")
    hits_in = {r["id"] for x in (bw.qa, bw.rule_qa) for r in iter_shards(x / "records") if rh(r)}
    assert {gen["id"], rule["id"]} <= hits_in
    rc, st, err = RF.BF.run_blend(
        bw, bw.root / "runs" / "on", _rel_params(bw, leak_list=bw.ref(lst), near_block=True), name="rel-ndb-on"
    )  # fmt: skip
    assert rc == 0, (st, err[-1500:])
    d = bw.out / st["binidx"]
    on_used = _qa_used(d)
    assert not on_used & hits_in  # 걸린 문답은 하나도 붙지 않음
    assert used & hits_in >= {gen["id"], rule["id"]}  # 음성 대조: 끈 run 에는 붙어 있었음
    m = _meas(d)[NDB.MEASURE]
    tot = m["hits"]["exact"] + m["hits"]["band"]
    assert m["hits"]["exact"] >= 2 and len(used & hits_in) <= tot <= len(hits_in)
    assert m["hits"]["by_part"]["dev_299"] >= 1 and m["hits"]["by_part"]["sealed_996"] >= 1
    assert m["unscannable"] == 0 and m["dropped"] == tot
    assert m["turn_scanned_no_struct"]["records"] == 0  # 문답 기록은 늘 구조 칸으로
    led = _meas(d)["mix.blend_ledger"]["qa"]["dropped"]["blocklist"]
    assert led == _meas(off)["mix.blend_ledger"]["qa"]["dropped"]["blocklist"] + tot
    from pmodel_mix import blendmix  # noqa: PLC0415

    assert blendmix.postcheck(d) == []
    assert _body(d)["contract_version"] == 15 and _body(off)["contract_version"] == 14
    assert NDB.MEASURE not in _meas(off)
    print(
        f"blend-relevance 근접 차단 → 적중 {m['hits']} · 끈 run 에서 붙었던 적중 {len(used & hits_in)}"
    )
    # blend 명령은 근접 차단을 받지 않음(blend-relevance 전용 — §54.1 표)
    p = bw.params(RF.BF.config_views())
    p.update(leak_list=bw.ref(lst), near_block=True)
    rc, st, _e = RF.BF.run_blend(
        bw, bw.root / "runs" / "blend-reject", p, name="blend-ndb", command="blend"
    )
    assert rc == 2 and st["error_type"] == "param_invalid", st


def test_blend_relevance_golden_off_equals_base_code(bw: RF.World, tmp_path: Path) -> None:
    src = _src_at(tmp_path)
    if src is None:
        pytest.skip(f"git archive {BASE_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("base", _env(src)), ("new", None)):
        rc, st, err = RF.BF.run_blend(
            bw, bw.root / "runs" / f"gold-{tag}", _rel_params(bw), name=f"rel-gold-{tag}", env=env
        )
        assert rc == 0, (tag, err[-1500:])
        got[tag] = bw.out / st["binidx"]
    _same_bytes(got["base"], got["new"], content_id=False)


# ───────────────────────────── ④ near-allow → sft-overlay ─────────────────────────────


REP_Q = "가상 해안 초소의 교대 시각표를 새로 짜는 방법을 알려 줄래 하고 묻는 지어낸 요청"


@pytest.fixture(scope="module")
def ow(tmp_path_factory: pytest.TempPathFactory) -> OVL.OvWorld:
    """되새김 hf_oasst2 g3 의 사용자 턴은 따로 지은 글(fixture 의 「가상의 등대 이야기 k …」 꼴끼리는 서로 근접 — 그 하나를 심으면 되새김이 모두 걸림)."""
    orig = OVL.selfgen_rows

    def selfgen_rows(src: str, n: int, **kw: Any) -> list[dict[str, Any]]:
        rows = orig(src, n, **kw)
        for r in rows:
            if src == "hf_oasst2" and r["id"].endswith(":g3"):
                r["messages"][0] = {"role": "user", "content": REP_Q}
        return rows

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(OVL, "selfgen_rows", selfgen_rows)
        o = OVL.OvWorld(tmp_path_factory.mktemp("ndb-ov"))
    picked = list(iter_shards(o.picked / "records"))
    base_hits = [picked[5], picked[6]]
    rep = next(r for r in iter_shards(o.replay[0] / "records") if r["id"].endswith(":g3"))
    assert rep["messages"][0]["content"] == REP_Q
    rows = NS.rows_with({
        "dev_299": [NS.row("dev_299", 5, _q(base_hits[0]))],
        "frozen_dev_505": [NS.row("frozen_dev_505", 6, _q(base_hits[1]))],
        "aux_1000": [NS.row("aux_1000", 3, rep["messages"][0]["content"])],
    })  # fmt: skip
    o.ndb_list = NS.commit_list(o.w.out, rows)  # type: ignore[attr-defined]
    # 기대값 — pbench 출처 판정(심은 줄과 그 근접: 「[src:nnn] … 질문 n …」 꼴 · 되새김 둘은 사용자 턴이 같은 글)
    rh = NS.record_hit(rows)
    o.ndb_base_hits = {r["id"] for r in picked if rh(r)}  # type: ignore[attr-defined]
    o.ndb_rep_hits = {r["id"] for x in o.replay for r in iter_shards(x / "records") if rh(r)}  # type: ignore[attr-defined]
    assert {r["id"] for r in base_hits} <= o.ndb_base_hits and rep["id"] in o.ndb_rep_hits  # type: ignore[attr-defined]
    return o


def _na_params(o: OVL.OvWorld, *, base: Path | None = None) -> dict[str, Any]:
    w = o.w
    return {
        "base": w.ref(base or o.picked),
        "replay": [w.ref(d) for d in o.replay],
        "leak_list": w.ref(o.ndb_list),
    }  # type: ignore[attr-defined]


def _run_na(
    o: OVL.OvWorld, tag: str, params: dict[str, Any]
) -> tuple[int, dict[str, Any] | None, str]:
    run_dir = o.w.root / "runs" / f"na-{tag}"
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"bundle_version": 1, "params": params, "origin": {}, "recipe": None,
                              "outputs": {nearallow.ROLE: f"near-allow-{tag}"}, "stage": "mix_near_allow", "run_id": tag},
                             ensure_ascii=False), encoding="utf-8")  # fmt: skip
    import sys  # noqa: PLC0415

    e = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(filter(None, (str(X.MIX_SRC), os.environ.get("PYTHONPATH")))),
    }
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_mix", "near-allow", "--params", str(pf), "--out", str(o.w.out), "--run-dir", str(run_dir)],
        env=e, capture_output=True, text=True, timeout=600, cwd=REPO,
    )  # fmt: skip
    st = None
    for nm in ("status.json", "precheck.json"):
        if (run_dir / nm).is_file():
            st = json.loads((run_dir / nm).read_text(encoding="utf-8"))
            break
    return r.returncode, st, r.stderr


def test_near_allow_set_and_determinism(ow: OVL.OvWorld) -> None:
    rc, st, err = _run_na(ow, "a", _na_params(ow))
    assert rc == 0, err
    d = ow.w.out / st[nearallow.ROLE]
    doc, sets = nearallow.read_allow(d)
    base_ids = set(_ids(ow.picked))
    rep_ids = {i for x in ow.replay for i in _ids(x)}
    nb, nr = len(ow.ndb_base_hits), len(ow.ndb_rep_hits)  # type: ignore[attr-defined]
    assert sets["base"] == base_ids - ow.ndb_base_hits  # type: ignore[attr-defined]
    assert sets["replay"] == rep_ids - ow.ndb_rep_hits  # type: ignore[attr-defined]
    c = doc["counts"]
    assert (c["base_in"], c["base_allowed"], c["replay_in"], c["replay_allowed"]) == (
        len(base_ids),
        len(base_ids) - nb,
        len(rep_ids),
        len(rep_ids) - nr,
    )
    assert (
        c["hits"]["exact"] + c["hits"]["band"] == nb + nr
        and c["hits"]["exact"] >= 3
        and c["unscannable"] == 0
    )
    print(
        f"near-allow → base 허용 {c['base_allowed']}/{c['base_in']} · 되새김 허용 {c['replay_allowed']}/{c['replay_in']} · 적중 {c['hits']}"
    )  # noqa: T201
    assert doc["inputs"] == {
        "base": mf.read_manifest(ow.picked)["content_id"],
        "replay": [mf.read_manifest(x)["content_id"] for x in ow.replay],
    }
    assert doc["list_content_id"] == mf.read_manifest(ow.ndb_list)["content_id"]  # type: ignore[attr-defined]
    # 근거 해시 = 허용 (from, id) 를 학습 입력 순서(base 파일 순 → replay 입력 순)대로 — 테스트가 따로 셈 · 보조 = 정렬
    want_order = [("base", i) for i in _ids(ow.picked) if i not in ow.ndb_base_hits]  # type: ignore[attr-defined]
    want_order += [("replay", i) for x in ow.replay for i in _ids(x) if i not in ow.ndb_rep_hits]  # type: ignore[attr-defined]
    assert doc["allowed_pairs_ordered_sha256"] == NDB.pairs_ordered_sha256(want_order)
    assert doc["allowed_ids_sha256"] == NDB.pairs_set_sha256(want_order)
    # 글 없음 — 산출 내용 파일에 사용자 턴·응답 글이 없음
    blob = (d / "allow.json").read_text(encoding="utf-8") + "".join(
        json.dumps(r, ensure_ascii=False) for r in iter_shards(d / "ids")
    )
    assert "가상" not in blob and "messages" not in blob
    assert nearallow.postcheck(d) == []
    m = mf.read_manifest(d)
    assert m["type"] == "near_allow_ids" and m["contract_version"] == 15
    assert {pp["role"] for pp in m["parents"]} == {"base", "replay"}
    # 결정성 — 같은 입력 다른 이름 → 같은 content_id · 같은 바이트
    rc, st2, err = _run_na(ow, "b", _na_params(ow))
    assert rc == 0, err
    d2 = ow.w.out / st2[nearallow.ROLE]
    assert mf.read_manifest(d2)["content_id"] == m["content_id"]
    for f in ("allow.json", "ids/shard_000000.jsonl.zst", mf.RESOLVED_CONFIG_NAME):
        assert _sha(d / f) == _sha(d2 / f)
    # 사후 검사 음성 대조 — 허용 집합에 심은 id 를 되넣으면 다시 지은 집합과 달라 잡힘
    import shutil  # noqa: PLC0415

    res = ow.w.root / "na-tamper"
    shutil.copytree(d, res)
    rows = list(iter_shards(res / "ids"))
    rows.append({"id": sorted(ow.ndb_base_hits)[0], "from": "base"})  # type: ignore[attr-defined]
    from pmodel_mix.shards import write_jsonl_zst  # noqa: PLC0415

    write_jsonl_zst(
        res / "ids" / "shard_000000.jsonl.zst", sorted(rows, key=lambda r: (r["from"], r["id"]))
    )
    got = {n for n, _m in nearallow.postcheck(res, out=ow.w.out)}
    assert {"allow.counts_recount", NDB.RESIDUAL_CHECK} <= got, got
    ow.ndb_allow = d  # type: ignore[attr-defined]


def _swap_b(o: OVL.OvWorld) -> Path:
    """응답만 다른 둘째 swap(적용·원 응답 유지·생산자 drop 의 꼴은 같음) — 교사 응답 방식만 다른 갈래 흉내."""
    rows, _plan = OVL.selfrw_rows(o.picked)
    for r in rows:
        if r["meta"]["selfrw"]["applied"] and "가나다 입니다" in r["messages"][-1]["content"]:
            r["messages"][-1] = {
                "role": "assistant",
                "content": "둘째 갈래가 다시 쓴 풀이 가나다 입니다.\n답: 가나다",
            }
    return o.make_swap(rows, name="sft-mixed-pick-srw-b")


def test_overlay_allow_ids_two_arms_same_final_ids(ow: OVL.OvWorld) -> None:
    allow = ow.ndb_allow  # type: ignore[attr-defined]
    got = {}
    for tag, swap in (("a", ow.swap), ("b", _swap_b(ow))):
        rc, st, err = OVL.run_cmd(
            ow.w, ow.w.root / "runs" / f"ov-allow-{tag}", "sft-overlay",
            ow.ov_params(swap=ow.w.ref(swap), allow_ids=ow.w.ref(allow)), f"ov-allow-{tag}",
        )  # fmt: skip
        assert rc == 0, err
        d = ow.w.out / st["overlaid"]
        ids = _ids(d)
        assert not set(ids) & (ow.ndb_base_hits | ow.ndb_rep_hits)  # type: ignore[attr-defined]
        m = _meas(d)[NDB.MEASURE]
        assert m["final_ids_sha256"] == NDB.ids_sha256(ids)
        rep_ids = {i for x in ow.replay for i in _ids(x)}
        rows_out = list(iter_shards(d / "records"))
        pairs = [
            ("replay" if (r["meta"].get("mix") or {}).get("replay") else "base", r["id"])
            for r in rows_out
        ]
        assert {i for f, i in pairs if f == "replay"} <= rep_ids
        assert m["final_pairs_ordered_sha256"] == NDB.pairs_ordered_sha256(pairs)
        assert m["allow_content_id"] == mf.read_manifest(allow)["content_id"]
        assert m["list_content_id"] == mf.read_manifest(ow.ndb_list)["content_id"]  # type: ignore[attr-defined]
        assert m["dropped"]["base"] == len(ow.ndb_base_hits)  # type: ignore[attr-defined]
        assert m["dropped"]["replay"] == len(ow.ndb_rep_hits)  # type: ignore[attr-defined]
        assert ovmix.postcheck(d) == []
        exb = {
            k: v["excluded"]["blocklist"]
            for k, v in OVL.meas(d)["mix.overlay"]["replay"]["by_source"].items()
        }
        assert sum(exb.values()) >= len(ow.ndb_rep_hits), exb  # type: ignore[attr-defined]
        assert _body(d)["contract_version"] == 15 and "allow_ids" in _body(d)["params"]
        got[tag] = (m["final_pairs_ordered_sha256"], d, m["final_ids_sha256"])
    assert (
        got["a"][0] == got["b"][0]
    )  # 두 갈래 문항 구성·순서 같음(§54.3 비교·대조군 재사용 조건 — 141636Z ①)
    assert got["a"][2] == got["b"][2]
    assert _sha(got["a"][1] / "records" / "shard_000000.jsonl.zst") != _sha(
        got["b"][1] / "records" / "shard_000000.jsonl.zst"
    )


def test_overlay_allow_is_per_source(ow: OVL.OvWorld) -> None:
    """141912Z — 허용 집합의 base id 하나를 출처 replay 로만 적은 허용 집합: 그 base 기록은 산출에 들지 않음((from, id) 단위)."""
    allow = ow.ndb_allow  # type: ignore[attr-defined]
    doc, sets = nearallow.read_allow(allow)
    moved = sorted(sets["base"])[3]
    pairs = sorted(
        [
            *(("base", i) for i in sets["base"] if i != moved),
            ("replay", moved),
            *(("replay", i) for i in sets["replay"]),
        ]
    )
    import census_fixture as CF  # noqa: PLC0415
    from pmodel_mix.shards import write_jsonl_zst  # noqa: PLC0415

    def write(p: Path) -> None:
        (p / "ids").mkdir()
        (p / "allow.json").write_text(
            json.dumps({**doc, "allowed_ids_sha256": NDB.pairs_set_sha256(pairs)}), encoding="utf-8"
        )
        write_jsonl_zst(p / "ids" / "shard_000000.jsonl.zst", nearallow.id_rows(pairs))

    alt = CF.commit_art(
        ow.w.out,
        tool="mix",
        name="near-allow-moved",
        type_="near_allow_ids",
        parents=[],
        write=write,
    )
    rc, st, err = OVL.run_cmd(
        ow.w, ow.w.root / "runs" / "ov-allow-moved", "sft-overlay", ow.ov_params(allow_ids=ow.w.ref(alt)), "ov-allow-moved"
    )  # fmt: skip
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    assert moved not in _ids(d)  # 다른 출처(replay)로만 허용된 같은 id 의 base 기록은 통과하지 않음
    assert _meas(d)[NDB.MEASURE]["dropped"]["base"] == len(ow.ndb_base_hits) + 1  # type: ignore[attr-defined]
    assert ovmix.postcheck(d) == []


def test_overlay_rejects_allow_of_other_base(ow: OVL.OvWorld) -> None:
    rc, st, err = _run_na(
        ow, "other", _na_params(ow, base=ow.base)
    )  # sft 혼합(표본 전)으로 지은 허용 집합
    assert rc == 0, err
    other = ow.w.out / st[nearallow.ROLE]
    rc, st, _e = OVL.run_cmd(
        ow.w, ow.w.root / "runs" / "ov-allow-mismatch", "sft-overlay", ow.ov_params(allow_ids=ow.w.ref(other)),
        "ov-allow-mismatch", precheck_only=True,
    )  # fmt: skip
    assert rc == 2 and st["error_type"] == "input_invalid" and _items(st) == [ovmix.ALLOW_CHECK], st
    print("허용 집합 입력 어긋남 →", st["failures"][0]["message"][:160])  # noqa: T201


def test_near_allow_requires_list(ow: OVL.OvWorld) -> None:
    p = _na_params(ow)
    p.pop("leak_list")
    rc, st, _e = _run_na(ow, "nolist", p)
    assert (
        rc == 2 and st["error_type"] == "input_invalid" and "inputs.leak_list_parts" in _items(st)
    ), st


def test_overlay_golden_no_allow_equals_base_code(ow: OVL.OvWorld, tmp_path: Path) -> None:
    src = _src_at(tmp_path)
    if src is None:
        pytest.skip(f"git archive {BASE_REV} 를 만들 수 없음(저장소 밖)")
    got = {}
    for tag, env in (("base", _env(src)), ("new", None)):
        rc, st, err = OVL.run_cmd(
            ow.w,
            ow.w.root / "runs" / f"ovg-{tag}",
            "sft-overlay",
            ow.ov_params(),
            f"ovg-{tag}",
            env=env,
        )
        assert rc == 0, (tag, err[-1500:])
        got[tag] = ow.w.out / st["overlaid"]
    _same_bytes(got["base"], got["new"])
    assert mf.read_manifest(got["new"])["contract_version"] == 13 and NDB.MEASURE not in _meas(
        got["new"]
    )
    _ = copy  # 모듈 별칭 유지
