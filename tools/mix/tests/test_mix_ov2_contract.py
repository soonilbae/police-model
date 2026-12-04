# SPDX-License-Identifier: Apache-2.0
"""mix §44·§45. 판 12의 합성 생산자와 고정된 판 12 실행본으로 계약을 대조한다."""

import copy
import json
import shutil
import subprocess
import tomllib

import pytest
import test_mix_ovl as F
from pmodel_core import manifest as mf
from pmodel_mix import ovmix
from pmodel_mix.shards import iter_shards, write_sharded


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    human_rows = F.S.human_rows
    replay_rows = F.selfgen_rows

    def originals():
        rows = human_rows()
        for i, row in enumerate(rows):
            row["messages"][-1]["content"] += (
                " 松柏アイ" + chr(0x5500 + 2 * i) + chr(0x5501 + 2 * i)
            )
        return rows

    def replays(src, n, **kwargs):
        rows = replay_rows(src, n, **kwargs)
        rows[1]["messages"][-1]["content"] += " 松柏"
        return rows

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(F.S, "human_rows", originals)
        patch.setattr(F, "selfgen_rows", replays)
        return F.OvWorld(tmp_path_factory.mktemp("overlay"))


@pytest.fixture(scope="module")
def sample(world):
    base = {r["id"]: r for r in iter_shards(world.picked / "records")}
    selected = [r for r in base.values() if "松柏" in r["messages"][-1]["content"]][:4]
    assert len(selected) == 4
    swaps = copy.deepcopy(selected)
    other_chars = selected[0]["messages"][-1]["content"][-2:]
    assert other_chars not in selected[1]["messages"][-1]["content"]
    for row, suffix in zip(swaps, ["松柏", other_chars, "アイ", None], strict=True):
        row["meta"]["selfrw"] = {
            "applied": suffix is not None,
            "rule_ref": "srw-1",
            "model": {"content_id": "fx"},
        }
        if suffix is None:
            row["meta"]["selfrw"]["reason"] = "answer_mismatch"
        else:
            row["messages"][-1]["content"] = f"다시 쓴 글 {suffix}"
    swap = world.make_swap(swaps, name="contract-swap")
    params = world.ov_params(swap=world.w.ref(swap), drop_span_answer_not_in_rationale=False)
    rc, status, err = F.run_cmd(
        world.w, world.w.root / "contract", "sft-overlay", params, "contract"
    )
    assert rc == 0, (status, err)
    return world, world.w.out / status["overlaid"], selected, swaps


def test_overlay_rows(sample):
    world, artifact, base, swaps = sample
    by_id = {json.loads(line)["id"]: line for line in F.lines(artifact)}
    originals = {json.loads(line)["id"]: line for line in F.lines(world.picked)}
    for i in (1, 2):
        assert by_id[base[i]["id"]] == originals[base[i]["id"]]
    for i in (0, 3):
        assert json.loads(by_id[base[i]["id"]]) == swaps[i]
    overlay = F.meas(artifact)["mix.overlay"]
    assert overlay["rule"] == "ov-2"
    assert overlay["swap"]["restored"]["foreign_script"] == 2
    assert ovmix.postcheck(artifact) == []


def test_replay_balance(sample):
    world, artifact, _, _ = sample
    counts = F.meas(artifact)["mix.overlay"]["replay"]["by_source"]
    for source in world.replay:
        rows = list(iter_shards(source / "records"))
        stat = counts[rows[0]["meta"]["source"]]
        excluded = stat["excluded"]
        assert set(excluded) == {
            "registry",
            "blocklist",
            "exposure_dup",
            "foreign_script",
            "span_not_in_rationale",
            "bench_overlap",
        }
        assert excluded["span_not_in_rationale"] is None
        assert excluded["foreign_script"] == 1
        assert all(
            type(v) is int and v >= 0 for k, v in excluded.items() if k != "span_not_in_rationale"
        )
        assert len(rows) == stat["candidates"] + sum(v for v in excluded.values() if v is not None)


def test_original_allowance_control(sample, monkeypatch):
    world, artifact, _, _ = sample
    original = ovmix.sq_reason
    monkeypatch.setattr(ovmix, "sq_reason", lambda rec, p, *, orig="": original(rec, p))
    failures = dict(ovmix.postcheck(artifact, out=world.w.out))
    assert "mix.overlay_recount" in failures, failures


@pytest.mark.parametrize("restored", [False, True], ids=["kept", "restored"])
def test_forged_response(sample, tmp_path, restored):
    world, artifact, base, swaps = sample
    target = tmp_path / "forged"
    shutil.copytree(artifact, target)
    rows = list(iter_shards(target / "records"))
    if restored:
        index = next(i for i, r in enumerate(rows) if r["id"] == base[1]["id"])
        rows[index] = swaps[1]
    else:
        next(r for r in rows if r["id"] == base[0]["id"])["messages"][-1]["content"] += " 紫雲"
    for shard in (target / "records").glob("*.zst"):
        shard.unlink()
    write_sharded(target / "records", rows, 50_000)
    failures = dict(ovmix.postcheck(target, out=world.w.out))
    assert "mix.overlay_recount" in failures, failures
    if not restored:
        assert "mix.sft_filters_residual" in failures, failures


def test_compat_declaration():
    decl = tomllib.loads((F.REPO / "tools/mix/tool.toml").read_text())
    # 판 14(MX-rel §46) — blend 만 바꿈, sft-pick·sft-overlay 본문은 12·13 그대로
    # 판 15(MX-rsn §52.3 — tool-builder 가 고침 · test-engineer 확인 요청): 하한 없는 sft-overlay 본문은 13 그대로라 [compat] 에 sft-overlay
    # 판 16(MX-qg §55.4 — tool-builder 가 고침 · test-engineer 확인 요청): 새 명령 셋·qgen 입력 run 만 16, near-allow 는 판 15 산출과 바이트 같아 [compat] 에 더함
    assert decl["tool"]["contract_version"] == 16
    assert decl["compat"]["compatible_from"] == 5
    assert set(decl["compat"]["commands"]) == {
        "sft-pick",
        "sft",
        "count",
        "blend",
        "cpt",
        "sft-overlay",
        "near-allow",
    }


def test_version_12_golden(world, tmp_path):
    archive = subprocess.check_output(
        ["git", "archive", "0ed2ff5", "tools/mix/src", "tools/mix/tool.toml"], cwd=F.REPO
    )
    subprocess.run(["tar", "-x", "-C", str(tmp_path)], input=archive, check=True)
    src = tmp_path / "tools/mix/src"
    rc, status, err = F.S.run_sft(
        world.w, tmp_path / "sft", F.TOV.ov_params(world.w), name="golden-sft", src=src
    )
    assert rc == 0, (status, err)
    rc, picked, err = F.run_cmd(
        world.w,
        tmp_path / "pick",
        "sft-pick",
        world.pick_params(),
        "golden-pick",
        env={"PYTHONPATH": str(src)},
    )
    assert rc == 0, (picked, err)
    for actual, golden, version in [
        (world.base, world.w.out / status["mixed"], 11),
        (world.picked, world.w.out / picked["picked"], 12),
    ]:
        assert mf.read_manifest(actual)["contract_version"] == version
        expected = {
            11: "merkle:sha256:6e75c9cfee6995d5f8562c18a19e5b66b436b87e1d45abc468bd883291b157b0",
            12: "merkle:sha256:33b627ea140b342793af579523257b20c99dbc2cc227e3412f75702130f2691c",
        }
        assert F.cid(actual) == F.cid(golden) == expected[version]
        for rel in ["resolved_config.yaml", "exposure.jsonl.zst"]:
            assert (actual / rel).read_bytes() == (golden / rel).read_bytes()
        assert {p.name: p.read_bytes() for p in (actual / "records").iterdir()} == {
            p.name: p.read_bytes() for p in (golden / "records").iterdir()
        }
        volatile = {"mix.wall_seconds", "mix.peak_rss_mb", "mix.extrapolated_full"}
        m_actual = {k: v for k, v in F.meas(actual).items() if k not in volatile}
        m_golden = {k: v for k, v in F.meas(golden).items() if k not in volatile}
        # 조율자 결정 Q-rel2-1 (a)(D2-0964 예정 · mix.md §48.3): mix.config_reads 는 빼고 「차이 = 새 소유 잎 수(read +48 · elsewhere +3)」 단언
        # 설정을 읽지 않는 sft-pick 은 두 쪽 다 그 칸이 없음(조율자 결정 Q-rel2-1 (a))
        assert ("mix.config_reads" in m_actual) == ("mix.config_reads" in m_golden)
        if "mix.config_reads" in m_actual:  # 조율자 결정 Q-rel2-1 (a)
            config_reads_a = m_actual.pop("mix.config_reads")
            config_reads_g = m_golden.pop("mix.config_reads")
            assert config_reads_a == {  # 조율자 결정 Q-rel2-1 (a)
                **config_reads_g,
                "read": config_reads_g["read"] + 55,  # D2-0972: 48+7(§49)
                "elsewhere": config_reads_g["elsewhere"] + 3,
            }
        assert m_actual == m_golden

    # 원 응답을 참조할 필요가 없는 새 응답은 판을 올려도 같은 줄을 낸다.
    rows, _ = F.selfrw_rows(world.picked)
    rows = [row for row in rows if row["meta"]["selfrw"]["applied"]][:5]
    for row in rows:
        row["messages"][-1]["content"] = "다시 적은 한글 응답"
    swap = world.make_swap(rows, name="golden-overlay-swap")
    params = world.ov_params(swap=world.w.ref(swap), drop_span_answer_not_in_rationale=False)
    outputs = []
    for name, env in [("old-overlay", {"PYTHONPATH": str(src)}), ("new-overlay", {})]:
        rc, status, err = F.run_cmd(world.w, tmp_path / name, "sft-overlay", params, name, env=env)
        assert rc == 0, (status, err)
        outputs.append(world.w.out / status["overlaid"])
    old, new = outputs
    assert F.cid(old) != F.cid(new)
    assert {p.name: p.read_bytes() for p in (old / "records").iterdir()} == {
        p.name: p.read_bytes() for p in (new / "records").iterdir()
    }
    assert (old / "exposure.jsonl.zst").read_bytes() == (new / "exposure.jsonl.zst").read_bytes()
    old_config = (old / "resolved_config.yaml").read_bytes()
    assert old_config.count(b'"contract_version": 12') == 1
    assert (
        old_config.replace(b'"contract_version": 12', b'"contract_version": 13')
        == (new / "resolved_config.yaml").read_bytes()
    )
    before, after = F.meas(old), F.meas(new)
    assert before["mix.overlay"].pop("rule") == "ov-1"
    assert after["mix.overlay"].pop("rule") == "ov-2"
    # 판 15(MX-rsn §52.2 — tool-builder 가 고침 · test-engineer 확인 요청): 풀이 몫 measure 하나가 더해짐(content_id 밖)
    assert "mix.overlay.rationale" not in before
    assert after.pop("mix.overlay.rationale")["min_share"] is None
    assert {k: v for k, v in before.items() if k not in volatile} == {
        k: v for k, v in after.items() if k not in volatile
    }
