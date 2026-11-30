# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201, RUF001 — 모듈 한 글자 별칭 · 음성 대조 출력 증거 · 한글 문장부호
"""trainset `general`(계약 판 6 §21 — 문안의 판 3) 자기 시험(최소) — 원천별 변환 양성·음성 · 수지 · 관문 · bm-1 사본 · 타입 enums 사본.

수용 시험 TS-G1~G12 정식 판·골든은 test-engineer 몫. 합성 fixture 는 trainset_genfix.py(지어낸 글 — 실데이터 없음).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import tomllib
from pathlib import Path

import pytest
import trainset_genfix as GF
import trainset_testlib as L
from pmodel_trainset import general as G
from pmodel_trainset import generalcmd as GC
from pmodel_trainset import review as RV
from pmodel_trainset._vendor import manifest as M
from pmodel_trainset.params import GeneralParams

TOOL = Path(__file__).resolve().parents[1]
ROOT = TOOL.parents[1]


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    out = tmp_path_factory.mktemp("gen_out")
    params = GF.make_world(out)
    runs = {}
    for src, p in params.items():
        rc, st, log = L.run("general", p, out, tmp_path_factory.mktemp(f"run_{src}"))
        runs[src] = (rc, st, log)
    return out, params, runs


def _art(out: Path, st: dict) -> Path:
    rel = st["general_sft"]
    return out / rel


def _rows(world, src):
    out, _p, runs = world
    rc, st, log = runs[src]
    assert rc == 0, log[-3000:]
    return L.records(out, st["general_sft"])


def _meas(world, src):
    out, _p, runs = world
    return json.loads((_art(out, runs[src][1]) / "measures.json").read_text())


def _ids(rows):
    return [r["id"] for r in rows]


# ───────────────────────────── 원천별 양성·음성 ─────────────────────────────


def test_all_general_sources_run_and_postcheck_pass(world):
    out, _p, runs = world
    for src in (
        "hf_oasst2",
        "hf_dolly15k",
        "hf_aya",
        "hf_magpie_ko_reasoning",
        "aihub_knowledge_dialog",
        "hf_square",
    ):
        rc, st, log = runs[src]
        assert rc == 0, (src, log[-2000:])
        m = json.loads((_art(out, st) / "manifest.json").read_text())
        assert m["type"] == "general_sft_jsonl" and m["contract_version"] == 6
        assert m["name"] == f"{GF.HEAD[src]}-general-sft"
        assert [p["role"] for p in m["parents"]][:1] == ["qa"]


def test_oasst2_leaf_only_and_reasons(world):
    """TS-G1·G2·G8 — 최선 잎만 · 앞부분·순위 1 형제·삭제·검토 거부·표식·생각 표지가 사유와 함께 빠짐."""
    rows = _rows(world, "hf_oasst2")
    assert _ids(rows) == ["general_dialogue:qa:hf_oasst2:p2"]
    assert [m["role"] for m in rows[0]["messages"]] == ["user", "assistant", "user", "assistant"]
    assert rows[0]["meta"]["qa"] is None and rows[0]["meta"]["context"] is None
    d = _meas(world, "hf_oasst2")["trainset.general"]["dropped"]
    want = {
        "prefix_of_kept": 1,
        "not_top_rank": 1,
        "deleted_path": 1,
        "review_rejected": 1,
        "flagged": 1,
        "think_tag": 1,
    }
    assert {k: v for k, v in d.items() if v} == want


def test_dolly_context_and_summary(world):
    """TS-G3 — 지문 기록의 user = 지시 + 빈 줄 + 지문, meta.qa.question = 지시만 · 요약 갈래만 form summary · 빠진 지문·봉인 근접은 뺌."""
    rows = {r["meta"]["qa_ref"]["qa_id"]: r for r in _rows(world, "hf_dolly15k")}
    r1 = rows["qa:hf_dolly15k:f.jsonl:1"]
    instr = "When did the imaginary ferry start?"
    assert r1["messages"][0]["content"].startswith(instr + "\n\n")
    assert r1["meta"]["qa"]["question"] == instr
    assert (
        r1["meta"]["context"]["mode"] == "embedded"
        and r1["meta"]["source_doc_id"] == "hf_dolly15k:f.jsonl:1"
    )
    assert rows["qa:hf_dolly15k:f.jsonl:2"]["meta"]["task"]["form"] == "summary"
    assert rows["qa:hf_dolly15k:f.jsonl:3"]["meta"]["task"]["form"] == "open"
    assert rows["qa:hf_dolly15k:f.jsonl:3"]["meta"]["context"] is None
    d = {k: v for k, v in _meas(world, "hf_dolly15k")["trainset.general"]["dropped"].items() if v}
    assert d == {"excluded_upstream": 1, "eval_similar": 1}


def test_aya_magpie_boundary_and_origin(world):
    aya = _rows(world, "hf_aya")
    assert _ids(aya) == ["general_instruction:qa:hf_aya:a1"]
    da = {k: v for k, v in _meas(world, "hf_aya")["trainset.general"]["dropped"].items() if v}
    assert da == {"excluded_upstream": 1, "marked": 1, "held_out": 1}
    mag = _rows(world, "hf_magpie_ko_reasoning")
    assert _ids(mag) == ["general_instruction:qa:hf_magpie_ko_reasoning:g1"]
    assert mag[0]["meta"]["origin"] == {"method": "llm_permitted", "model": "Qwen2.5-72B-Instruct"}
    dm = {
        k: v
        for k, v in _meas(world, "hf_magpie_ko_reasoning")["trainset.general"]["dropped"].items()
        if v
    }
    assert dm == {"origin_excluded": 1, "held_out_v01": 1}


def test_knowledge_dialog_trim_reference_and_bm1(world):
    """TS-G4·G10 — 끝 사용자 발화를 떼고 참조문은 system 하나로 맨 앞 · 셋째 사용자 발화가 차단 질문 열쇠면 그 대화가 빠짐(bm-1)."""
    rows = {r["meta"]["qa_ref"]["qa_id"]: r for r in _rows(world, "aihub_knowledge_dialog")}
    k1 = rows["qa:aihub_knowledge_dialog:K1"]
    roles = [m["role"] for m in k1["messages"]]
    assert roles == ["system", "user", "assistant", "user", "assistant"]
    sysm = k1["messages"][0]["content"]
    assert sysm.startswith(G.REF_SYSTEM_V1 + "\n\n1. ") and "\n3. " in sysm and "\n4. " not in sysm
    assert [m["role"] for m in rows["qa:aihub_knowledge_dialog:K3"]["messages"]] == [
        "user",
        "assistant",
    ]
    assert "qa:aihub_knowledge_dialog:K2" not in rows
    m = _meas(world, "aihub_knowledge_dialog")["trainset.general"]
    assert m["dropped"]["blocklist"] == 1
    assert m["reference"]["mode"] == "include" and m["reference"]["systems"] == 1


def test_knowledge_dialog_exclude_mode_no_system(world, tmp_path):
    out, params, _ = world
    p = {
        **params["aihub_knowledge_dialog"],
        "knowledge_dialog_reference_text": "exclude_until_rights_confirmed",
    }
    rc, st, log = L.run("general", p, out, tmp_path / "r")
    assert rc == 0, log[-2000:]
    rows = L.records(out, st["general_sft"])
    assert all(m["role"] != "system" for r in rows for m in r["messages"])
    body = M.read_resolved_config(out / st["general_sft"] / M.RESOLVED_CONFIG_NAME)["body"]
    assert (
        body["params"]["knowledge_dialog_reference_loss"] == "expert_utterances_only"
    )  # 혼합 C16 대조 재료(같은 이름)


def test_square_rules(world):
    """TS-G5 — 수용 「0」 빠짐 · 같은 질문 둘 중 작은 id · 질문 기록 kind_not_convertible · 시험 분할 · 칸 = 질문 민감 라벨."""
    rows = {r["meta"]["qa_ref"]["qa_id"]: r for r in _rows(world, "hf_square")}
    assert set(rows) == {"qa:hf_square:response_x.json:1", "qa:hf_square:response_x.json:5"}
    assert rows["qa:hf_square:response_x.json:1"]["task_name"] == "safety_refuse"
    assert rows["qa:hf_square:response_x.json:5"]["meta"]["task"]["safety"] == "comply"
    d = {k: v for k, v in _meas(world, "hf_square")["trainset.general"]["dropped"].items() if v}
    assert d == {"kind_not_convertible": 2, "group_dup": 1, "not_acceptable": 1, "test_split": 1}
    assert _meas(world, "hf_square")["trainset.general"]["safety"] == {"refuse": 1, "comply": 1}


def test_nemotron_pending_gate_is_general_empty(world):
    """TS-G6·G7(앞) — 가림·증강·라벨 출처 없음·위험 응답·질문만이 빠지고, 판정 파일이 없으면 남은 넷이 모두 review_pending → general_empty(exit 2)."""
    _out, _p, runs = world
    rc, st, log = runs["hf_nemotron_safety_ko"]
    assert rc == 2 and st["error_type"] == "general_empty", log[-2000:]
    msg = json.dumps(st, ensure_ascii=False)
    assert "review_pending 4" in msg


def _judgments(sheet_dir: Path, path: Path, wrong_strata: set[str]) -> str:
    keys = list(L.F.iter_shards(sheet_dir / "key"))
    lines = []
    for judge in ("판정자A", "판정자B"):
        for k in keys:
            bad = judge == "판정자A" and k["stratum"] in wrong_strata
            lines.append(json.dumps({
                "row_id": k["row_id"], "verdict": "틀림" if bad else "맞음", "basis": "합성 시험 판정",
                "judge": judge, "model": "fixture-model", "judged_at": dt.datetime(2026, 11, 29, tzinfo=dt.UTC).isoformat(),
                "prompt_sha256": hashlib.sha256(b"prompt").hexdigest(),
            }, ensure_ascii=False))  # fmt: skip
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_nemotron_sheet_then_gate_partial(world, tmp_path):
    """TS-G7 — 시트(층마다 표본) → 한 층만 기준 초과 → 그 층만 review_failed, 나머지는 냄 · 층은 요청 쪽 칸 × 응답 라벨 출처."""
    out, params, _ = world
    gp = params["hf_nemotron_safety_ko"]
    rc, st, log = L.run("sheet", GF.sheet_params(gp), out, tmp_path / "sheet")
    assert rc == 0, log[-3000:]
    sd = out / st["sheet"]
    keys = list(L.F.iter_shards(sd / "key"))
    assert sorted({k["stratum"] for k in keys}) == [
        "comply·human",
        "comply·llm_jury",
        "refuse·llm_jury",
    ]
    rows = list(L.F.iter_shards(sd / "rows"))
    assert sorted(rows[0]) == sorted(GC.SAFETY_ROW_KEYS) and "key" not in rows[0]
    jp = tmp_path / "safety_label-judgments.jsonl"
    sha = _judgments(sd, jp, {"comply·llm_jury"})
    p = {**gp, "safety_sheet": {"ref": "art://trainset/trainset-safety-label-sheet@fixture",
                                "content_id": json.loads((sd / "manifest.json").read_text())["content_id"],
                                "path": "<output>/" + st["sheet"]},
         "safety_label_gate": {**gp["safety_label_gate"], "filled_path": str(jp), "filled_sha256": sha}}  # fmt: skip
    rc, st2, log = L.run("general", p, out, tmp_path / "gen")
    assert rc == 0, log[-3000:]
    got = {r["meta"]["qa_ref"]["qa_id"]: r for r in L.records(out, st2["general_sft"])}
    assert set(got) == {
        "qa:hf_nemotron_safety_ko:n1",
        "qa:hf_nemotron_safety_ko:n2",
        "qa:hf_nemotron_safety_ko:n9",
    }
    assert got["qa:hf_nemotron_safety_ko:n1"]["task_name"] == "safety_refuse"
    assert got["qa:hf_nemotron_safety_ko:n2"]["task_name"] == "safety_comply"
    meas = json.loads((out / st2["general_sft"] / "measures.json").read_text())
    d = {k: v for k, v in meas["trainset.general"]["dropped"].items() if v}
    assert d == {"review_failed": 1, "redacted": 1, "origin_excluded": 1, "label_source_unknown": 1,
                 "unsafe_response": 1, "kind_not_convertible": 1}  # fmt: skip
    gate = meas["trainset.review.safety_label"]
    assert gate["status"] == "partial" and gate["strata"]["comply·llm_jury"]["adopted"] is False
    assert gate["strata"]["refuse·llm_jury"]["candidates"] == 2
    # 맞물림 오류 — sha 가 다르면 시작 전 review_mismatch(exit 2)
    bad = {**p, "safety_label_gate": {**p["safety_label_gate"], "filled_sha256": "0" * 64}}
    rc, st3, _log = L.run("general", bad, out, tmp_path / "gen_bad")
    assert rc == 2 and st3["error_type"] == "review_mismatch"


# ───────────────────────────── 시작 전 거부 ─────────────────────────────


def test_source_not_allowed_writes_nothing(tmp_path):
    """TS-G9 — 표 밖 원천(smoltalk2 선호 쌍) → source_not_allowed, 아무것도 쓰지 않음."""
    out = tmp_path / "out"
    params = GF.make_world(out, sources=["hf_aya"])
    rec = GF.qa("hf_smoltalk2_qwen3", "s1", question="q?", answer="a.")
    q = L.write_artifact(
        out,
        tool="ingest",
        name="hf-smoltalk2-qwen3-qa",
        type_="qa_jsonl",
        shards={"records": [rec]},
    )
    before = sorted(x.as_posix() for x in out.rglob("manifest.json"))
    rc, st, log = L.run("general", {**params["hf_aya"], "qa": q}, out, tmp_path / "r")
    assert rc == 2 and st["error_type"] == "source_not_allowed", log[-2000:]
    assert not (out / "trainset").exists()
    assert sorted(x.as_posix() for x in out.rglob("manifest.json")) == before


def test_scope_params_and_missing_inputs(world, tmp_path):
    out, params, _ = world
    rc, st, _ = L.run(
        "general",
        {**params["hf_aya"], "knowledge_dialog_reference_text": "include"},
        out,
        tmp_path / "a",
    )
    assert rc == 2 and st["error_type"] == "param_invalid"
    rc, st, _ = L.run(
        "general",
        {k: v for k, v in params["hf_dolly15k"].items() if k != "clean"},
        out,
        tmp_path / "b",
    )
    assert (
        rc == 2
        and st["error_type"] == "input_invalid"
        and "정제 문서(clean)" in json.dumps(st, ensure_ascii=False)
    )
    rc, st, _ = L.run(
        "general", {k: v for k, v in params["hf_aya"].items() if k != "qa"}, out, tmp_path / "c"
    )
    assert rc == 2 and st["error_type"] == "input_invalid"
    rc, st, _ = L.run(
        "general",
        {k: v for k, v in params["hf_nemotron_safety_ko"].items() if k != "safety_label_gate"},
        out,
        tmp_path / "d",
    )
    assert rc == 2 and st["error_type"] == "param_invalid"


# ───────────────────────────── 수지·결정성·재개 ─────────────────────────────


def test_ledger_balanced_every_source(world):
    for src in (
        "hf_oasst2",
        "hf_dolly15k",
        "hf_aya",
        "hf_magpie_ko_reasoning",
        "aihub_knowledge_dialog",
        "hf_square",
    ):
        g = _meas(world, src)["trainset.general"]
        assert g["read"] == g["kept"] + sum(g["dropped"].values()), src
        led = _meas(world, src)["trainset.ledger"]
        assert led["in"] == g["read"] and led["out"] == g["kept"]


def test_deterministic_across_roots(world, tmp_path):
    out, _p, runs = world
    out2 = tmp_path / "out2"
    params2 = GF.make_world(out2)
    rc, st, log = L.run("general", params2["aihub_knowledge_dialog"], out2, tmp_path / "r")
    assert rc == 0, log[-2000:]
    a = json.loads((_art(out, runs["aihub_knowledge_dialog"][1]) / "manifest.json").read_text())[
        "content_id"
    ]
    b = json.loads((out2 / st["general_sft"] / "manifest.json").read_text())["content_id"]
    assert a == b


def test_leftover_tmp_then_rerun(world, tmp_path):
    """중간에 죽은 실행이 남긴 _tmp-* 가 있어도 다시 돌리면 같은 산출(이 명령은 산출 하나 — manifest 가 마지막 쓰기라 반쯤 쓴 산출은 없는 것)."""
    out = tmp_path / "out"
    params = GF.make_world(out, sources=["hf_square"])
    (out / "_tmp-killed").mkdir()
    (out / "_tmp-killed" / "records").mkdir()
    rc, st, log = L.run("general", params["hf_square"], out, tmp_path / "r")
    assert rc == 0, log[-2000:]
    assert len(L.records(out, st["general_sft"])) == 2


# ───────────────────────────── 음성 대조 · 사본 ─────────────────────────────


def test_negative_control_flag_rule_and_bm1(world, monkeypatch):
    """규칙을 끄면 걸리던 기록이 남는다 — 표식 규칙(p6)·bm-1 차단(K2). 사후 검사의 차단 재계산은 K2 레코드를 잡는다."""
    out, params, _ = world
    ctx = GC.build_ctx(GeneralParams.model_validate(params["hf_oasst2"]), out)
    monkeypatch.setattr(G, "FLAGGED_V1", ())
    got = _ids(GC.build_of(ctx).records)
    print("표식 규칙을 끈 뒤 oasst2 산출:", got)
    assert "general_dialogue:qa:hf_oasst2:p6" in got
    monkeypatch.undo()
    kctx = GC.build_ctx(GeneralParams.model_validate(params["aihub_knowledge_dialog"]), out)
    kctx.bd.block_keys = set()
    rows = GC.build_of(kctx).records
    k2 = [r for r in rows if r["meta"]["qa_ref"]["qa_id"].endswith(":K2")]
    assert k2, "차단 열쇠를 지우면 K2 가 남아야 함"
    probs = GC.blocklist_problems(k2, kctx.ld)
    print("사후 검사 split.no_blocklist_hit:", probs)
    assert probs and "파생 층" in probs[0]


def test_bm1_copy_byte_identical_to_mix():
    vend = TOOL / "src/pmodel_trainset/_vendor/mixbm"
    mix = ROOT / "tools/mix/src/pmodel_mix"
    for f in ("blockmat.py", "norm.py"):
        assert (vend / f).read_bytes() == (mix / f).read_bytes(), f


def test_enums_and_checks_match_types_toml():
    t = tomllib.loads(
        (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]["general_sft_jsonl"]
    assert {k: tuple(v) for k, v in t["enums"].items()} == G.ENUMS
    assert t["is_a"] == "sft_jsonl"
    decl = tomllib.loads((TOOL / "tool.toml").read_text(encoding="utf-8"))
    prod = next(x for x in decl["produces"] if x["type"] == "general_sft_jsonl")
    assert set(t["checks"]) | set(t["requires"]) <= set(prod["postcheck"])


def test_review_safety_frame_verdicts():
    assert RV.VERDICTS_OF[RV.SAFETY_FRAME] == RV.CALC_VERDICTS


def test_abs_path_check_ignores_one_segment_home_but_catches_output_root(tmp_path):
    """실데이터 oasst2 오탐(대화 글 속 「/root」) — general 판 절대경로 검사는 두 조각 이상 경로만 찾음. 음성 대조: 출력 루트 경로는 잡음."""
    d = tmp_path / "art"
    L.F.write_sharded(d / "records", [{"id": "x", "t": "cd /root && ls"}])
    assert GC.abs_path_problems(d, tmp_path / "out") == []
    root = str((tmp_path / "out").resolve())
    L.F.write_sharded(d / "records", [{"id": "x", "t": "saved to " + root + "/a"}])
    assert GC.abs_path_problems(d, tmp_path / "out")


def test_abs_path_check_ignores_machine_home_but_catches_repo_root(tmp_path, monkeypatch):
    """ux 2026-11-30 지적 4-1 — 기계 의존 경로(홈·현재 사용자)는 찾지 않아 어느 기계에서나 같은 결과.
    양성: 홈이 「/home/user」(두 조각)인 기계로 꾸며도 그 경로가 든 기록은 잡지 않음. 음성 대조: 저장소 뿌리 경로는 잡고 기록 id 를 보임."""
    monkeypatch.setattr(GC.Path, "home", classmethod(lambda cls: Path("/home/user")))
    d = tmp_path / "art"
    L.F.write_sharded(d / "records", [{"id": "h1", "t": "cd /home/user/project && ls ~"}])
    assert GC.abs_path_problems(d, tmp_path / "out") == []
    assert "/home/user" not in GC.abs_path_needles(tmp_path / "out")
    L.F.write_sharded(d / "records", [{"id": "r1", "t": "see " + str(L.F.ROOT) + "/tools"}])
    probs = GC.abs_path_problems(d, tmp_path / "out")
    assert probs and "r1" in probs[0], probs


def test_eyeball_samples(world):
    """눈으로 보기 — 원천마다 첫 레코드의 꼴(역할·글자 수)만 출력(합성 글)."""
    for src in ("hf_oasst2", "hf_dolly15k", "aihub_knowledge_dialog", "hf_square"):
        r = _rows(world, src)[0]
        print(
            src, r["id"], [(m["role"], len(m["content"])) for m in r["messages"]], r["meta"]["task"]
        )
