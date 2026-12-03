# SPDX-License-Identifier: Apache-2.0
"""mix 판 12 — sft-pick(pick-1)·sft-overlay(ov-1) 구현자 최소 자기 시험(docs/tools/mix.md §42). 계약·골든·넓은 음성 대조는 test-engineer 몫.

① pick-1 사본 = tools/sft data.pick_ids(같은 id·몫·씨앗 — 직접 호출 대조) · R·원천 몫 셈(9,528 · 0.10 → 1,059).
② 끝까지: 합성 sft 혼합 → sft-pick(줄 바이트 그대로 · 결정적 · 몫 행 물려받음 · 사후 검사) → 가짜 자기 재작성·자기 생성 산출 →
   sft-overlay(사용자 턴 불변 · 생산자 drop 은 뺌 · 외국 문자·13 어절 겹침은 base 줄로 되돌림 · 되새김 원천 몫 · 분모 규칙 · 수지 · 사후 검사).
③ 음성 대조: 사용자 턴을 바꾼 재작성 · 부모가 다른 재작성 · 되새김 재료 부족 · 표본의 표본.
④ [compat] — 판 11 코드(git 기준 트리)와 판 12 코드로 같은 sft 입력에서 혼합을 만들어 기록·노출·measures(시간 칸 밖)·resolved_config 바이트 같음.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import pytest
import sft_fixture as S
import test_mix_g3 as G3
import test_mix_ov as TOV
from pmodel_core import manifest as mf
from pmodel_mix import ovmix
from pmodel_mix.shards import iter_shards, write_sharded

REPO = X.REPO
SFT_SRC = REPO / "tools" / "sft" / "src"
#: 판 11 코드의 기준 커밋(이 회차 앞 — [compat] 골든의 옛 코드)
V11_REV = "30123a4"


def _sft_pick_ids() -> Any:
    sys.path.insert(0, str(SFT_SRC))
    try:
        from pmodel_sft.data import PICK_RULE, pick_ids  # noqa: PLC0415 — 시험만 남의 도구를 읽음(도구끼리는 import 하지 않음)
    finally:
        sys.path.remove(str(SFT_SRC))
    return PICK_RULE, pick_ids


def test_pick_rule_copy_matches_sft() -> None:
    rule, sft_pick = _sft_pick_ids()
    assert rule == ovmix.SFT_PICK_RULE
    rng = random.Random(7)
    ids = sorted({f"r:{rng.randrange(10**9)}~r{rng.randrange(3)}" for _ in range(3000)})
    for share in (0.0001, 0.05, 0.1, 0.5, 0.999, 1.0, 1.5):
        for seed in (0, 1, 42):
            assert ovmix.pick_ids(ids, share, seed) == sft_pick(ids, share, seed), (share, seed)
    assert len(ovmix.pick_ids(ids, 0.05, 0)) == -(-len(ids) * 5 // 100)


def test_replay_count_and_quotas() -> None:
    assert ovmix.replay_count(0.10, 9528) == 1059
    assert ovmix.replay_count(0.0, 9528) == 0
    w = {
        "hf_magpie_ko_reasoning": 0.35,
        "aihub_knowledge_dialog": 0.25,
        "hf_dolly15k": 0.15,
        "hf_oasst2": 0.15,
        "hf_aya": 0.10,
    }
    q = ovmix.quotas(1059, w)
    assert q == {
        "aihub_knowledge_dialog": 265,
        "hf_aya": 106,
        "hf_dolly15k": 159,
        "hf_magpie_ko_reasoning": 370,
        "hf_oasst2": 159,
    }
    assert sum(q.values()) == 1059
    # 같은 소수부는 원천 이름 순
    assert ovmix.quotas(1, {"b": 0.5, "a": 0.5}) == {"a": 1, "b": 0}


# ───────────────────────────── 끝까지 ─────────────────────────────


def commit(
    out: Path,
    *,
    tool: str,
    command: str,
    name: str,
    type_: str,
    parents: list[tuple[str, Path]],
    rows: list[dict[str, Any]],
    measures: dict[str, Any] | None = None,
) -> Path:
    """생산자 명령(본문 command)을 고를 수 있는 시험용 산출(CF.commit_art 와 같은 꼴). parents = [(역할, 산출 dir)]."""
    refs = {role: X.ref(out, d, "p") for role, d in parents}
    parents = [{"role": role, "content_id": cid(d)} for role, d in parents]  # type: ignore[misc]
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": type_,
        "command": command,
        "contract_version": 3,
        "params": {"fixture": "tools/mix/tests/test_mix_ovl", **refs},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write_sharded(w.path / "records", sorted(rows, key=lambda r: r["id"]), 40)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(json.dumps(measures or {}, sort_keys=True) + "\n")
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=parents, params_hash=ph, resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=tool, tool_version="0.1.0", engine=None, engine_versions=None, contract_version=3,
        source_digest=None, image_digest=None, tokenizer_line=None, chat_line=None, seed=None,
    )  # fmt: skip
    return w.commit(
        {
            "contract_version": 3, "resumed_from": None, "derivation_key": key, "name": name, "type": type_,
            "provenance_class": "derived", "parents": parents,
            "producer": {"tool": tool, "tool_version": "0.1.0", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
            "params_hash": ph, "resolved_config": mf.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None,
            "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "measures": mf.MEASURES_NAME,
        }
    )  # fmt: skip


def cid(d: Path) -> str:
    return mf.read_manifest(d)["content_id"]


# 조율자 결정 Q-rel2-1 (a)(2026-12-03 · 장부 D2-0964 예정 · mix.md §48.3): 판 14 §46.10 ① 이 소유 접두에 cpt.relevance_pilot 을 더해
# 설정 읽기 보고 mix.config_reads(처분별 잎 수)만 그 덩이 잎 수만큼 늚 — 출력 규칙 밖 보고 칸. 골든은 이 칸을 빼고 「차이 = 새 소유 잎 수」를 따로 단언.
# 실측(㉠ 2026-12-03 MX-rel2): read +48(relevance·cross_source_judgments·anneal_qa_share·qa_form_group_caps·doc_sample_share 아래 잎)·
# elsewhere +3(blend_ready·lr_peak·decay_floor) — blend 재료 read 89→137 · sft 재료 read 91→139, elsewhere 2→5.
CONFIG_READS_DELTA = {"read": 55, "elsewhere": 3}  # 2026-12-03 D2-0972: 등급 police_law(잎 3)·목록 둘(잎 4) 추가 → 48+7 = 55(설계자 실측 §49)


def config_reads_shift(old: dict, new: dict) -> None:
    """두 measures 에서 mix.config_reads 를 빼고(제자리) 새 쪽 = 옛 쪽 + 새 소유 잎 수인지 단언 — 조율자 결정 Q-rel2-1 (a).
    설정을 읽지 않는 명령(sft-pick)은 두 쪽 다 그 칸이 없어야 함."""
    assert ("mix.config_reads" in old) == ("mix.config_reads" in new), (sorted(old), sorted(new))
    if "mix.config_reads" not in old:
        return
    a, b = old.pop("mix.config_reads"), new.pop("mix.config_reads")
    want = {**a, **{k: a[k] + n for k, n in CONFIG_READS_DELTA.items()}}
    assert b == want, (a, b)


def run_cmd(
    w: S.World,
    run_dir: Path,
    command: str,
    params: dict[str, Any],
    name: str,
    *,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> tuple[int, dict[str, Any] | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"bundle_version": 1, "params": params, "origin": {}, "recipe": None, "outputs": {ovmix.ROLE[command]: name},
             "stage": "mix_ov", "run_id": name},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )  # fmt: skip
    e = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(filter(None, (str(X.MIX_SRC), os.environ.get("PYTHONPATH")))),
        **(env or {}),
    }
    argv = [
        sys.executable,
        "-m",
        "pmodel_mix",
        command,
        "--params",
        str(pf),
        "--out",
        str(w.out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=REPO)
    st = None
    for nm in ("status.json", "precheck.json"):
        if (run_dir / nm).is_file():
            st = json.loads((run_dir / nm).read_text(encoding="utf-8"))
            break
    return r.returncode, st, r.stderr


def lines(d: Path) -> list[str]:
    return list(ovmix.iter_lines(d))


def items(st: dict[str, Any] | None) -> list[str]:
    assert st is not None
    return [x["item"] for x in st.get("failures") or []]


def meas(d: Path) -> dict[str, Any]:
    return json.loads((d / "measures.json").read_text(encoding="utf-8"))


KANA = chr(0x30A2) + chr(0x30A4)  # 가타카나 두 글자(외국 문자 혼입 표본)


def selfrw_rows(picked: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """가짜 자기 재작성 — 첫 기록은 생산자 drop(없음), 둘째는 원 응답 유지, 셋째는 가나 혼입, 넷째는 벤치 13 어절 겹침, 나머지는 적용."""
    rows, plan = [], {}
    for i, o in enumerate(iter_shards(picked / "records")):
        if i == 0:
            plan[o["id"]] = "drop"
            continue
        r = copy.deepcopy(o)
        sr = {"applied": i != 1, "model": {"content_id": "fx"}, "rule_ref": "srw-1"}
        if i == 1:
            sr["reason"] = "answer_mismatch"
            plan[o["id"]] = "kept"
        else:
            body = {2: f"다시 쓴 풀이 {KANA} 가나다 입니다.", 3: f"풀이: {TOV.LONG_Q} 가나다."}.get(
                i, f"다시 쓴 풀이 {i} 가나다 입니다."
            )
            r["messages"][-1] = {"role": "assistant", "content": body + "\n답: 가나다"}
            plan[o["id"]] = {2: "restored_fs", 3: "restored_ov"}.get(i, "applied")
            if (
                isinstance(r["meta"].get("task"), dict)
                and r["meta"]["task"].get("evidence_span") is not None
            ):
                r["meta"]["task"]["evidence_span"] = None
        r["meta"]["selfrw"] = sr
        rows.append(r)
    return rows, plan


def selfgen_rows(src: str, n: int, *, dup_key: str | None = None) -> list[dict[str, Any]]:
    rows = []
    for k in range(n):
        r = G3.gen_record(k, ctx_doc=None)
        r["id"] = f"general_instruction:qa:{src}:g{k}"
        r["meta"]["source"] = src
        r["meta"]["qa_ref"] = {"qa_id": f"qa:{src}:g{k}", "source": src}
        r["meta"]["source_doc_id"] = f"qa:{src}:g{k}"
        r["meta"]["exposure_key"] = dup_key if (dup_key and k == 0) else f"qa:{src}:g{k}"
        r["messages"] = [
            r["messages"][0],
            {"role": "assistant", "content": f"자기 생성 응답 {src} {k} 입니다."},
        ]
        r["meta"]["selfgen"] = {
            "model": {"content_id": "fx"},
            "rule_ref": "sg-1",
            "truncated_turns": 1,
        }
        rows.append(r)
    return rows


class OvWorld:
    def __init__(self, root: Path) -> None:
        w = S.World(root)
        w.bqa, w.btext = TOV._bench_artifacts(w)  # type: ignore[attr-defined]
        w.ext = TOV._ext_blocklist(w, [w.bqa])  # type: ignore[attr-defined]
        self.w = w
        rc, st, err = S.run_sft(w, root / "runs" / "sft", TOV.ov_params(w), name="sft-mixed")
        assert rc == 0, err
        self.base = w.out / st["mixed"]
        rc, st, err = run_cmd(
            w, root / "runs" / "pick", "sft-pick", self.pick_params(), "sft-mixed-pick"
        )
        assert rc == 0, err
        self.picked = w.out / st["picked"]
        self.model = CF.commit_art(
            w.out, tool="ckpt", name="model-fx", type_="checkpoint_hf", parents=[],
            write=lambda p: (p / "model").mkdir() or (p / "model" / "config.json").write_text("{}\n"),
        )  # fmt: skip
        self.model2 = CF.commit_art(
            w.out, tool="ckpt", name="model-fx-2", type_="checkpoint_hf", parents=[],
            write=lambda p: (p / "model").mkdir() or (p / "model" / "config.json").write_text('{"x": 2}\n'),
        )  # fmt: skip
        rows, self.plan = selfrw_rows(self.picked)
        self.swap = self.make_swap(rows)
        self.dup_key = next(iter_shards(self.picked / "records"))["meta"]["exposure_key"]
        self.replay = []
        for src, n in (("hf_oasst2", 12), ("hf_dolly15k", 6)):
            g = G3.make_general(
                w,
                selfgen_rows(src, n),
                with_clean=False,
                name=f"{src.replace('_', '-')}-general-sft",
            )
            sg = commit(
                w.out, tool="respgen", command="selfgen", name=f"{src.replace('_', '-')}-general-selfgen", type_="general_selfgen_jsonl",
                parents=[("records", g), ("model", self.model)],
                rows=selfgen_rows(src, n, dup_key=self.dup_key if src == "hf_oasst2" else None),
                measures={"respgen.selfgen.counts": {"dropped": {"too_long": 1}}},
            )  # fmt: skip
            self.replay.append(sg)

    def pick_params(self, **over: Any) -> dict[str, Any]:
        return {"base": self.w.ref(self.base), "pick_share": 0.5, "pick_seed": 0, **over}

    def make_swap(
        self,
        rows: list[dict[str, Any]],
        *,
        name: str = "sft-mixed-pick-srw",
        parent: Path | None = None,
    ) -> Path:
        return commit(
            self.w.out, tool="respgen", command="selfrw", name=name, type_="selfrw_jsonl",
            parents=[("mixed", parent or self.picked), ("model", self.model)],
            rows=rows, measures={"respgen.selfrw.counts": {"kept_original": {"answer_mismatch": 1}}},
        )  # fmt: skip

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
            "replay_share": 0.2,
            "replay_weights": {"hf_oasst2": 0.6, "hf_dolly15k": 0.4},
            "seed": "ov-fx",
            "share_tolerance": {"share_abs": 0.01, "budget_rel": 0.02},
            "drop_foreign_script": True,
            "drop_span_answer_not_in_rationale": True,
        }
        p.update(over)
        return p


@pytest.fixture(scope="module")
def ow(tmp_path_factory: pytest.TempPathFactory) -> OvWorld:
    return OvWorld(tmp_path_factory.mktemp("ovl"))


def test_pick_bytes_rule_and_inherited_shares(ow: OvWorld) -> None:
    base_lines = lines(ow.base)
    ids = [json.loads(s)["id"] for s in base_lines]
    _rule, sft_pick = _sft_pick_ids()
    want = sft_pick(ids, 0.5, 0)
    got = lines(ow.picked)
    assert got == [
        s for s in base_lines if json.loads(s)["id"] in want
    ]  # 줄 바이트 그대로 · base 순서
    m = meas(ow.picked)
    assert m["mix.line"] == "pick"
    assert m["mix.pick"] == {
        "rule": "pick-1",
        "share": 0.5,
        "seed": 0,
        "in": len(ids),
        "picked": len(want),
    }
    bsh = meas(ow.base)["mix.shares"]
    for k, row in m["mix.shares"].items():
        assert row["inherited"] is True and row["ok"] == bsh[k]["ok"] is True
        assert {x: v for x, v in row.items() if x not in ("inherited", "realized_sample")} == bsh[k]
    assert m["mix.shares"]["total"]["realized_sample"] == len(want)
    assert ovmix.postcheck(ow.picked) == []
    # 결정적: 다른 이름으로 다시 → 같은 content_id
    rc, st, err = run_cmd(
        ow.w, ow.w.root / "runs" / "pick2", "sft-pick", ow.pick_params(), "sft-mixed-pick-again"
    )
    assert rc == 0, err
    assert cid(ow.w.out / st["picked"]) == cid(ow.picked)


def test_pick_rejects_pick_and_negative_control(ow: OvWorld) -> None:
    rc, st, _ = run_cmd(
        ow.w,
        ow.w.root / "runs" / "pp",
        "sft-pick",
        ow.pick_params(base=ow.w.ref(ow.picked)),
        "pp",
        precheck_only=True,
    )
    assert rc == 2 and "inputs.types" in items(st)
    # 음성 대조: 산출 줄 하나를 바꾸면 사후 검사가 잡음
    d = ow.w.root / "tamper"
    import shutil  # noqa: PLC0415

    shutil.copytree(ow.picked, d)
    rows = [json.loads(s) for s in lines(d)]
    rows[0]["messages"][-1]["content"] += " 덧붙임"
    for p in (d / "records").glob("*.zst"):
        p.unlink()
    write_sharded(d / "records", rows, 50_000)
    names = {n for n, _m in ovmix.postcheck(d, out=ow.w.out)}
    assert "mix.pick_recount" in names


def test_overlay_end_to_end(ow: OvWorld) -> None:
    rc, st, err = run_cmd(
        ow.w, ow.w.root / "runs" / "ov", "sft-overlay", ow.ov_params(), "sft-mixed-ov"
    )
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    base = {json.loads(s)["id"]: s for s in lines(ow.picked)}
    swap = {json.loads(s)["id"]: s for s in lines(ow.swap)}
    out = {json.loads(s)["id"]: s for s in lines(d)}
    for rid, how in ow.plan.items():
        if how == "drop":
            assert rid not in out
        elif how in ("restored_fs", "restored_ov"):
            assert out[rid] == base[rid]
        else:
            assert out[rid] == swap[rid]
        if rid in out:  # 사용자 턴 바이트 같음
            assert json.loads(out[rid])["messages"][:-1] == json.loads(base[rid])["messages"][:-1]
    m = meas(d)
    ov = m["mix.overlay"]
    n2 = len(base) - 1
    r = ovmix.replay_count(0.2, n2)
    assert ov["n_base"] == len(base) and ov["swap"]["dropped_by_swap"] == 1
    assert ov["swap"]["restored"] == {
        "foreign_script": 1,
        "span_not_in_rationale": 0,
        "bench_overlap": 1,
    }
    assert ov["swap"]["kept_original"] == {"answer_mismatch": 1}
    assert ov["swap"]["applied"] == len(ow.plan) - 4
    assert ov["replay"]["R"] == r
    q = ovmix.quotas(r, {"hf_oasst2": 0.6, "hf_dolly15k": 0.4})
    reps = [json.loads(s) for rid, s in out.items() if rid not in base]
    assert len(reps) == r and sum(q.values()) == r
    by = {}
    for o in reps:
        by[o["meta"]["source"]] = by.get(o["meta"]["source"], 0) + 1
        assert o["meta"]["mix"]["replay"] is True and o["meta"]["mix"]["bucket"] == "general"
        assert o["meta"]["mix"]["input"].startswith("replay[")
    assert by == {k: v for k, v in q.items() if v}
    assert ov["replay"]["by_source"]["hf_oasst2"]["excluded"]["exposure_dup"] == 1
    # 수지: 입력 = 후보 + Σ 제외
    for src, n in (("hf_oasst2", 12), ("hf_dolly15k", 6)):
        b = ov["replay"]["by_source"][src]
        assert b["candidates"] + sum(v for v in b["excluded"].values() if v) == n
    # 분모 규칙: 몫 행은 base′ 만 · replay 행 = R ÷ (N′ + R)
    sh = m["mix.shares"]
    assert sh["total"]["realized_sample"] == n2 and sh["total"]["inherited"] is True
    assert sh["replay"]["realized"] == r / (n2 + r) and sh["replay"]["ok"] is True
    assert all(v["ok"] is True for v in sh.values())  # sft inputs.records_requires 가 받는 조건
    pol = sum(1 for rid, s in out.items() if rid in base and json.loads(s)["meta"]["mix"]["police"])
    assert ov["police_share_total"] == pol / (n2 + r)
    assert m["mix.line"] == "overlay" and m["mix.general_profile"]["rule"] == "gp-1"
    assert set(m["mix.self_gen"]["by_input"]) == {"replay[0]", "replay[1]"}
    assert ovmix.postcheck(d) == []


@pytest.mark.parametrize(
    "case", ["user_turn", "parent", "insufficient", "share0_with_replay", "weights", "model2"]
)
def test_overlay_rejects(ow: OvWorld, case: str) -> None:
    over: dict[str, Any] = {}
    want = ""
    if case == "user_turn":  # 음성 대조 — 사용자 턴을 바꾼 재작성
        rows, _ = selfrw_rows(ow.picked)
        rows[3]["messages"][0]["content"] += " (바뀐 질문)"
        over["swap"] = ow.w.ref(ow.make_swap(rows, name="srw-bad-user"))
        want = "inputs.swap_matches_base"
    elif case == "parent":
        rows, _ = selfrw_rows(ow.picked)
        over["swap"] = ow.w.ref(ow.make_swap(rows, name="srw-bad-parent", parent=ow.base))
        want = "inputs.swap_matches_base"
    elif case == "insufficient":
        over["replay_share"] = 0.6
        want = "inputs.shares_feasible"
    elif case == "share0_with_replay":
        over["replay_share"] = 0.0
        want = "inputs.types"
    elif case == "weights":
        over["replay_weights"] = {"hf_oasst2": 0.6, "hf_aya": 0.4}
        want = "inputs.replay_sources_known"
    elif case == "model2":
        rows, _ = selfrw_rows(ow.picked)
        sw = commit(
            ow.w.out, tool="respgen", command="selfrw", name="srw-model2", type_="selfrw_jsonl",
            parents=[("mixed", ow.picked), ("model", ow.model2)], rows=rows,
        )  # fmt: skip
        over["swap"] = ow.w.ref(sw)
        want = "inputs.rewriter_single"
    rc, st, err = run_cmd(
        ow.w,
        ow.w.root / "runs" / f"bad-{case}",
        "sft-overlay",
        ow.ov_params(**over),
        f"bad-{case}",
        precheck_only=True,
    )
    assert rc == 2, err
    assert want in items(st), (items(st), err)
    if case == "insufficient":
        assert st["error_type"] == "replay_insufficient"


def test_overlay_rewrite_only(ow: OvWorld) -> None:
    """「재작성만」 갈래 — 되새김 0 · 되새김 입력 없음."""
    p = ow.ov_params(replay_share=0.0, replay=[])
    rc, st, err = run_cmd(
        ow.w, ow.w.root / "runs" / "srwonly", "sft-overlay", p, "sft-mixed-srwonly"
    )
    assert rc == 0, err
    d = ow.w.out / st["overlaid"]
    m = meas(d)
    assert m["mix.overlay"]["replay"]["R"] == 0
    assert m["mix.self_gen"] == {"by_input": {}, "general_self_gen_share": None}
    assert len(lines(d)) == len(lines(ow.picked)) - 1
    assert ovmix.postcheck(d) == []


# ───────────────────────────── [compat] — 판 11 코드 대 판 12 코드의 sft 산출 바이트 ─────────────────────────────


def _v11_src(tmp: Path) -> Path | None:
    try:
        tar = subprocess.run(
            ["git", "-C", str(REPO), "archive", V11_REV, "tools/mix/src"],
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    d = tmp / "v11"
    d.mkdir()
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    return d / "tools" / "mix" / "src"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_compat_sft_bytes_same_as_v11(tmp_path: Path) -> None:
    src11 = _v11_src(tmp_path)
    if src11 is None:
        pytest.skip(f"git archive {V11_REV} 를 만들 수 없음(저장소 밖)")
    w = S.World(tmp_path / "w")
    w.bqa, w.btext = TOV._bench_artifacts(w)  # type: ignore[attr-defined]
    w.ext = TOV._ext_blocklist(w, [w.bqa])  # type: ignore[attr-defined]
    p = TOV.ov_params(w)
    got = {}
    for tag, src in (("v11", src11), ("v12", None)):
        rc, st, err = S.run_sft(w, tmp_path / "runs" / tag, p, name=f"sft-mixed-{tag}", src=src)
        assert rc == 0, err
        got[tag] = w.out / st["mixed"]
    a, b = got["v11"], got["v12"]
    for rel in ("exposure.jsonl.zst", "resolved_config.yaml"):
        assert _sha(a / rel) == _sha(b / rel), rel
    assert sorted(x.name for x in (a / "records").iterdir()) == sorted(
        x.name for x in (b / "records").iterdir()
    )
    for x in (a / "records").iterdir():
        assert _sha(x) == _sha(b / "records" / x.name)
    ma, mb = meas(a), meas(b)
    for k in ("mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full"):
        ma.pop(k, None), mb.pop(k, None)
    # 조율자 결정 Q-rel2-1 (a) — 설정 읽기 보고 칸만 새 소유 잎 수만큼 다름
    config_reads_shift(ma, mb)
    assert ma == mb
    assert cid(a) == cid(b)
    assert mf.read_manifest(a)["contract_version"] == mf.read_manifest(b)["contract_version"] == 11
