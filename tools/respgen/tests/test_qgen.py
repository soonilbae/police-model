# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501 — assert, 긴 기대 글
"""판 5 `qgen`(respgen.md §35 — 구현 회차 R-qg1) 계약 오라클 수준 시험(본격 확장은 test-engineer 몫).

ⓐ 코드 꼴 정답 = 청크 바이트 · 바꾼 값이 근거 문장에 있으면 버림 ⓑ 거름 권한 두 시점(첫 파일럿 「보고만」 qg.scope_kept / 승격 뒤 탈락 · qg.modality_kept 는 두 시점 모두 탈락)
ⓒ 보기 섞기 위치별 차이 ≤ 1 · 순서 의존 보기 버림 ⓔ 결정성(같은 입력 → 같은 바이트, 두 번 실행) · 일부러 죽였다 재개 → 같은 바이트.
덧붙여: 사후 검사 음성 대조(좌표·장부를 망가뜨리면 잡힘) · 시작 전 검사 셋 · qagen 사본 바이트 대조 · 닫힌 목록·record 문자열 사본 대조 · selfrw 판 고정 음성 대조.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import shutil
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import qgen_fx as Q
from pmodel_respgen import _frame as F
from pmodel_respgen import qgcheck as QC
from pmodel_respgen import qgforms as G
from pmodel_respgen import qgkey as QK
from pmodel_respgen import qgplan as P
from pmodel_respgen import qgrun as QR
from pmodel_respgen._vendor import manifest as M
from qgen_golden import GOLDEN, generate

ROOT = Path(__file__).resolve().parents[3]
QAGEN = ROOT / "tools/qagen/src/pmodel_qagen"


def _run(
    tmp: Path,
    name: str,
    params: dict[str, Any],
    env: dict[str, str] | None = None,
    out: Path | None = None,
) -> dict[str, Any]:
    out = out or tmp / name / "out"
    code, st, log = Q.run(params, out, tmp / name / "run", env=env)
    assert code == 0, log[-3000:]
    return Q.read(out, st)


def _world(tmp: Path, name: str, **kw: Any) -> tuple[Path, dict[str, Any]]:
    out = tmp / name / "out"
    out.mkdir(parents=True)
    return out, Q.world(out, **kw)


# ───────────────────────────── ⓐ 코드 꼴 정답 = 청크 바이트 ─────────────────────────────


def test_code_answer_is_chunk_bytes(tmp_path: Path) -> None:
    out, p = _world(tmp_path, "a", mode="cpt")
    r = _run(tmp_path, "a", p, out=out)
    text = {c["id"]: c["text"] for c in Q.chunks()}
    code = [c for c in r["cands"] if c["key_kind"] == "code"]
    assert code and r["header"]["counts"]["kept"] > 0
    for c in code:
        t = text[c["unit"]["chunk_id"]]
        a, s = c["answer"], c["answer"]["sentence"]
        assert t[a["start"] : a["end"]] == a["text"]
        assert (
            t[s["start"] : s["end"]] == s["text"]
            and s["start"] <= a["start"]
            and a["end"] <= s["end"]
        )
        if c.get("swap"):
            assert P.fold(c["swap"]["to"]) not in P.fold(s["text"])  # 바꾼 값은 근거 문장에 없음
            assert c["answer"].get("truth") is False and c["swap"]["to"] in c["question"]
            if c["form"] == "tf_fix":
                assert (
                    c["answer"]["correct_statement"] == s["text"]
                )  # 거짓이면 바른 진술 = 근거 원문 문장
    # 섞기 뒤 참거짓 몫이 고름(차이 ≤ 1)
    tf = [c for c in r["cands"] if c["form"] == "tf_fix" and c["status"] == "candidate"]
    n_true = sum(1 for c in tf if c["answer"]["truth"])
    assert abs(n_true - (len(tf) - n_true)) <= 1


def test_swap_value_in_sentence_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    """바꾼 값이 근거 문장에 있으면 그 꼴을 만들지 않음 — 문서 풀이 문장 안 값을 돌려줘도(가드 음성 대조) 버림."""
    sent = (
        "등록대상자는 주소를 정한 날부터 30일 이내에 등록하여야 하고 14일 이내에 신고하여야 한다."
    )
    assert not QK.swap_allowed("14일 이내", sent, "30일 이내")
    assert not QK.swap_allowed(
        "60일 이내", "다른 문장이다.", "30일 이내"
    )  # 정답 시점을 포함하는 「~이내」
    assert QK.swap_allowed("7일 이내", "다른 문장이다.", "30일 이내")
    row = Q.chunk_row(1, "# 가상등록법\n\n## 제2조(등록)\n\n" + sent + "\n", 0)
    ch = P.make_chunk(row, None)
    cands = P.code_cands(ch)
    c = next(x for x in cands if x.span(ch.text) == "30일 이내")
    fact = P.Fact(
        "f",
        ch.id,
        0,
        "period",
        c,
        "정한 날부터",
        None,
        "하여야",
        "",
        "",
        (c.sent_start, c.sent_end),
    )
    pool = QK.K.DocPool()
    monkeypatch.setattr(
        QK.K, "distractors", lambda *a, **k: ["14일 이내"]
    )  # 문장 안 값만 돌려주는 풀
    assert QK.code_key("tf_fix", ch, fact, pool) is None
    assert QK.code_key("mcq4_v", ch, fact, pool) is None
    monkeypatch.setattr(QK.K, "distractors", lambda *a, **k: ["7일 이내", "5일 이내", "3일 이내"])
    got = QK.code_key("tf_fix", ch, fact, pool)
    assert got is not None and got[1] == "7일 이내"


# ───────────────────────────── ⓑ 거름 권한 두 시점 ─────────────────────────────

KNOBS = {"gen:qg:cpt:value_q:*~0#1": "omit_scope", "gen:qg:cpt:value_q:*~1#1": "modality"}


@pytest.mark.parametrize("stage", ["pilot", "promoted"])
def test_report_only_two_stages(tmp_path: Path, stage: str) -> None:
    ro = (
        Q.REPORT_ONLY_PILOT
        if stage == "pilot"
        else [x for x in Q.REPORT_ONLY_PILOT if x != "qg.scope_kept"]
    )
    out, p = _world(tmp_path, stage, mode="cpt", report_only=ro)
    r = _run(tmp_path, stage, p, env=Q.faults(KNOBS), out=out)
    vq = [c for c in r["cands"] if c["form"] == "value_q"]
    no_scope = [c for c in vq if c["id"].endswith("~0")]
    modal = [c for c in vq if c["id"].endswith("~1")]
    assert no_scope and modal
    for c in no_scope:
        assert c["checks"]["qg.scope_kept"] == "fail"
        if stage == "pilot":  # 적중만 셈 — 다른 검사를 다 지나면 채택·감사 표본에 남음
            assert c["status"] == "candidate" and "report_only:qg.scope_kept" in c["tags"]
        else:  # 승격 뒤 — 같은 후보가 탈락
            assert c["status"] == "dropped" and c["reason"] == "qg.scope_kept"
    for c in modal:  # 양태 바뀜은 처음부터 탈락 권한 — 두 시점 모두 탈락
        assert (
            c["checks"]["qg.modality_kept"] == "fail"
            and c["status"] == "dropped"
            and c["reason"] == "qg.modality_kept"
        )
    ro_m = r["measures"]["respgen.qgen.report_only"]
    dropped = r["measures"]["respgen.qgen.counts"]["dropped"]
    assert dropped["qg.modality_kept"] == len(modal)
    assert "qg.modality_kept" not in ro_m
    if stage == "pilot":
        assert "qg.scope_kept" not in dropped
        checked = [c for c in r["cands"] if c["checks"]["qg.scope_kept"] in ("pass", "fail")]
        hits = "\n".join(c["id"] for c in no_scope)
        assert ro_m["qg.scope_kept"]["checked"] == len(checked)
        assert ro_m["qg.scope_kept"]["hit_ids_sha256"] == hashlib.sha256(hits.encode()).hexdigest()
        assert ro_m["qg.scope_kept"]["hits"] == len(no_scope)
    else:
        assert dropped["qg.scope_kept"] == len(no_scope)
        assert "qg.scope_kept" not in ro_m and r["header"]["counts"]["dropped"][
            "qg.scope_kept"
        ] == len(no_scope)


def test_report_only_rejects_structural_names(tmp_path: Path) -> None:
    out, p = _world(tmp_path, "ro", report_only=["qg.scope_kept", "qg.modality_kept"])
    code, _st, log = Q.run(p, out, tmp_path / "ro" / "run", extra=("--precheck-only",))
    assert code == 2 and "params.profile" in log and "qg.modality_kept" in log


# ───────────────────────────── ⓒ 보기 섞기 ─────────────────────────────


def _many_rows() -> list[dict[str, Any]]:
    """4지 자리 여럿 — 「~이내」 값 21~32(정답보다 작은 오답만이라 24 이상이 4지를 냄)."""
    rows, start = [], 0
    for k in range(4):
        body = f"# {Q.TITLE}\n\n" if k == 0 else ""
        for j in range(3):
            v = 21 + k * 3 + j
            body += (
                f"## 제{v}조(처리 {v})\n\n담당관은 신청을 받으면 {v}일 이내에 처리하여야 한다.\n\n"
            )
        rows.append(Q.chunk_row(k + 1, body, start))
        start += len(body) + 1
    return rows


def test_shuffle_balanced_and_order_dependent_dropped(tmp_path: Path) -> None:
    out, p = _world(tmp_path, "s", mode="cpt", rows=_many_rows())
    p["profile"]["forms"] = {"law": ["mcq4_v"]}
    r = _run(tmp_path, "s", p, out=out)
    live = [c for c in r["cands"] if c["status"] == "candidate" and c["form"] == "mcq4_v"]
    assert len(live) >= 8
    bl = r["header"]["shuffle"]["by_letter"]
    assert sum(bl.values()) == len(live) and max(bl.values()) - min(bl.values()) <= 1
    for c in live:
        opts, lt = c["options"], c["answer"]["letter"]
        assert (
            opts["ABCD".index(lt)]["text"] == c["answer"]["text"]
            and opts["ABCD".index(lt)]["from"] == "answer"
        )
        assert sorted(o["text"] for o in opts if o["from"] == "pool") == sorted(
            set(o["text"] for o in opts) - {c["answer"]["text"]}
        )
    # 순서 의존 보기(「모두 옳다」) — 섞지 않고 버림(사유 order_dependent)
    out2, p2 = _world(tmp_path, "o", mode="sft")
    p2["profile"]["forms"] = ["mcq4_p"]
    r2 = _run(tmp_path, "o", p2, env=Q.faults({"gen:qg:sft:mcq4_p:*~0#1": "order_dep"}), out=out2)
    dep = [c for c in r2["cands"] if c["id"].endswith("~0")]
    assert dep and all(
        c["status"] == "dropped"
        and c["reason"] == "order_dependent"
        and "letter" not in c["answer"]
        for c in dep
    )
    live2 = [c for c in r2["cands"] if c["status"] == "candidate"]
    bl2 = r2["header"]["shuffle"]["by_letter"]
    assert live2 and sum(bl2.values()) == len(live2) and max(bl2.values()) - min(bl2.values()) <= 1


# ───────────────────────────── ⓔ 결정성 · 재개 ─────────────────────────────


def test_deterministic_and_resume(tmp_path: Path) -> None:
    ids = []
    for name in ("d1", "d2"):
        out, p = _world(tmp_path, name, mode="sft")
        ids.append(_run(tmp_path, name, p, out=out)["manifest"]["content_id"])
    assert ids[0] == ids[1]
    # 일부러 죽였다(가짜 엔진 *kill_after — generate 호출 3번째 뒤 SIGKILL) 같은 명령으로 재개 → 같은 바이트
    out, p = _world(tmp_path, "k", mode="sft")
    code, _st, _log = Q.run(p, out, tmp_path / "k" / "run1", env=Q.faults({"*kill_after": 3}))
    assert code != 0
    files = list((out / "_partial").rglob("chunk_*.jsonl.zst"))
    partial = sorted(f"{f.parent.name}/{f.name}" for f in files)
    assert partial  # 다 쓴 덩이가 디스크에 남음
    code, st, log = Q.run(p, out, tmp_path / "k" / "run2")
    assert code == 0, log[-2000:]
    r = Q.read(out, st)
    assert r["manifest"]["content_id"] == ids[0]
    assert (
        r["manifest"]["resumed_from"]
        == "sha256:" + hashlib.sha256("\n".join(partial).encode()).hexdigest()
    )
    assert not (out / "_partial").exists() or not list((out / "_partial").rglob("chunk_*"))


# ───────────────────────────── 사후 검사 음성 대조 ─────────────────────────────


def _copy_artifact(r: dict[str, Any], dst: Path) -> Path:
    d = r["dir"]
    tgt = d.parent / (d.name + "x")
    shutil.copytree(d, tgt)
    (tgt / M.MANIFEST_NAME).unlink()  # 손댄 사본 — manifest 재해시는 보지 않게(내용 검사만)
    return tgt


def test_postcheck_catches_tampering(tmp_path: Path) -> None:
    out, p = _world(tmp_path, "pc", mode="cpt")
    r = _run(tmp_path, "pc", p, out=out)
    assert QR.postcheck_dir(r["dir"], out) == []
    # ① 정답 좌표를 한 칸 밀면 qgcand.spans_in_chunk · qg.recheck
    d = _copy_artifact(r, out)
    rows = list(F.iter_shards(d / "candidates"))
    c = next(x for x in rows if x["key_kind"] == "code" and "start" in x["answer"])
    c["answer"]["start"] += 1
    shutil.rmtree(d / "candidates")
    F.write_sharded(d / "candidates", rows)
    items = {x.item for x in QR.postcheck_dir(d, out)}
    assert {"qgcand.spans_in_chunk", "qg.recheck"} <= items
    # ② 장부의 생성 글을 바꾸면(검사 결과가 달라짐) qg.recheck
    d2 = r["dir"].parent / (r["dir"].name + "y")
    shutil.copytree(r["dir"], d2)
    (d2 / M.MANIFEST_NAME).unlink()
    calls = list(F.iter_shards(d2 / "calls"))
    g = next(x for x in calls if x["kind"] == "gen")
    g["text"] = json.dumps({"question": "동법에 따르면 무엇입니까?"}, ensure_ascii=False)
    shutil.rmtree(d2 / "calls")
    F.write_sharded(d2 / "calls", calls)
    assert "qg.recheck" in {x.item for x in QR.postcheck_dir(d2, out)}


def test_held_chunk_not_planned(tmp_path: Path) -> None:
    units = [{"unit_id": f"item:{Q.DOC}#제7조", "kind": "item", "source": "law", "doc_id": Q.DOC, "item_key": "제7조",
              "group_id": "g", "reason": "item_sample", "train_policy": "exclude_item"}]  # fmt: skip
    out, p = _world(tmp_path, "h", mode="cpt", units=units)
    r = _run(tmp_path, "h", p, out=out)
    held = [c["id"] for c in Q.chunks() if "제7조" in c["text"]]
    assert r["header"]["counts"]["chunks_skipped"]["held_item"] == 1
    assert not [c for c in r["cands"] if c["unit"]["chunk_id"] in held]
    assert all(c["checks"]["qg.held_out"] == "pass" for c in r["cands"])


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def test_precheck_profile_and_seeds(tmp_path: Path) -> None:
    out, p = _world(tmp_path, "pm", mode="cpt")
    p["mode"] = "sft"
    code, _st, log = Q.run(p, out, tmp_path / "pm" / "run", extra=("--precheck-only",))
    assert code == 2 and "params.profile" in log
    out2, p2 = _world(tmp_path, "sd", mode="sft")
    p2["seeds"] = [p2["registry"]]  # 타입이 틀린 씨앗 — 입력 검사가 먼저
    code2, _st, log2 = Q.run(p2, out2, tmp_path / "sd" / "run", extra=("--precheck-only",))
    assert code2 == 2 and "seeds[0]" in log2
    seeds = Q.X.write_artifact(
        out2, tool="trainset", name="fx-seeds", type_="sft_jsonl", shards={"records": [[]]}
    )
    p2["seeds"] = [seeds]
    code3, _st, log3 = Q.run(p2, out2, tmp_path / "sd" / "run3", extra=("--precheck-only",))
    assert code3 == 2 and "inputs.leak_list_parts" in log3  # 지문 목록 입력이 없어 씨앗을 받지 않음


# ───────────────────────────── 사본·선언 대조 ─────────────────────────────


def test_qagen_copies_identical() -> None:
    files = G.qagen_copy_files()
    assert {"qakit.py", "heldmap.py", "_vendor/pmodel_gen/factcheck.py"} <= set(files)
    here = G.QAGEN_COPY_DIR
    for rel in files:
        assert (here / rel).read_bytes() == (QAGEN / rel).read_bytes(), rel
    sys.path.insert(0, str(QAGEN.parent))
    import pmodel_qagen.qgtypes as T  # noqa: PLC0415

    assert inspect.getsource(P.law_title) == inspect.getsource(T.law_title)
    assert inspect.getsource(P.stratum_of) == inspect.getsource(T.stratum_of)


def test_types_block_matches_contract_and_constants() -> None:
    types = tomllib.loads(
        (ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text(encoding="utf-8")
    )["types"]
    t = types["qgen_candidates"]
    # R-qg-crit(§35.29 ⑤) — 합집합 = 판 1 튜플 뒤에 판 2 더함(판 1 튜플 자체는 불변)
    assert t["enums"]["qg_drop_reason"] == list(QC.QG_DROP_REASONS_ALL)
    assert list(QC.QG_DROP_REASONS_ALL[: len(QC.QG_DROP_REASONS_V1)]) == list(QC.QG_DROP_REASONS_V1)
    doc = (ROOT / "docs/tools/respgen.md").read_text(encoding="utf-8")
    rec = next(
        x for x in doc.split("\n") if x.startswith('record = "candidates: {id, mode, slot_id')
    )
    assert f'record = "{t["record"]}"' == rec  # record 문자열 = 계약 §35.14 바이트 그대로
    assert t["requires"] == ["qgcand.spans_in_chunk"] and "qgcand.spans_in_chunk" not in t["checks"]
    tool = tomllib.loads((ROOT / "tools/respgen/tool.toml").read_text(encoding="utf-8"))
    prod = next(x for x in tool["produces"] if x["role"] == "qgen")
    assert set(t["checks"]) | set(t["requires"]) <= set(
        prod["postcheck"]
    )  # 폐포 ② — 소비 요구 ⊆ 생산자 사후 검사
    assert set(QR.POSTCHECKS) <= set(prod["postcheck"])
    assert set(G.REPORT_ONLY_ALLOWED) >= set(Q.REPORT_ONLY_PILOT)


def test_selfrw_contract_freeze_negative_control(tmp_path: Path) -> None:
    """판 5 에서 selfrw 는 판 4 를 적음 — 사본 소스에서 고정(SELFRW_CONTRACT_VERSION = 4)을 5 로 바꾸면 selfrw 골든이 깨짐(고정이 일을 함)."""
    import compat_golden as CG  # noqa: PLC0415
    import test_srj as TS  # noqa: PLC0415

    src = tmp_path / "src"
    shutil.copytree(
        Path(QR.__file__).resolve().parents[1], src, ignore=shutil.ignore_patterns("__pycache__")
    )
    init = src / "pmodel_respgen" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    assert "SELFRW_CONTRACT_VERSION = 4" in text
    init.write_text(
        text.replace("SELFRW_CONTRACT_VERSION = 4", "SELFRW_CONTRACT_VERSION = 5"), encoding="utf-8"
    )
    got = CG.golden_selfrw(src, tmp_path / "g", cases=("sample",))
    assert got["sample"]["selfrw"] != TS.SRW_GOLDEN["sample"]["selfrw"]


@pytest.mark.parametrize(
    ("form", "planned"),
    [(form, False) for form in sorted(G.QG_FORMS_V1)] + [("list_q", True)],
)
def test_each_form_source_bytes(tmp_path, form, planned):
    spec = G.QG_FORMS_V1[form]
    mode = spec["modes"][0]
    body = "## 제8조(서류)\n\n등록관청이 접수하여야 하는 서류는 다음 각 호와 같다.\n1. 신청인의 등록 확인서\n2. 대리인의 서면 신청서\n\n"
    rows = [*Q.chunks(), Q.chunk_row(4, body, len(Q.DOC_TEXT) + 1)]
    text = {row["id"]: row["text"] for row in rows}
    out, p = _world(tmp_path, form, mode=mode, rows=rows)
    p["profile"]["forms"] = {"law": [form]} if mode == "cpt" else [form]
    if form == "mcq4_a":
        p["profile"]["scenario_mcq_max_share"] = 1.0
    env = None
    if planned:
        fact = {
            "cand": 1,
            "kind": "list",
            "scope": "등록관청이",
            "modality": "하여야",
            "k_point": "필수 서류",
        }
        env = Q.faults(
            {
                f"plan:{rows[-1]['id']}#1": {
                    "text": json.dumps({"facts": [fact]}, ensure_ascii=False)
                }
            }
        )
    result = _run(tmp_path, form, p, env=env, out=out)
    candidates = result["cands"]
    assert candidates, form
    for candidate in candidates:
        assert candidate["form"] == form
        source = text[candidate["unit"]["chunk_id"]]
        answer = candidate["answer"]
        sentence = answer["sentence"]
        assert 0 <= sentence["start"] < sentence["end"] <= len(source)
        assert sentence["text"].encode() == source[sentence["start"] : sentence["end"]].encode()
        if spec["key"] == "code":
            assert sentence["start"] <= answer["start"] < answer["end"] <= sentence["end"]
            assert answer["text"].encode() == source[answer["start"] : answer["end"]].encode()


@pytest.mark.parametrize("seed", [3, 19, 101])
@pytest.mark.parametrize(("form", "letters"), [("mcq4_v", "ABCD"), ("ox_pair", ("OX", "XO"))])
def test_seed_balance_from_candidates(tmp_path, seed, form, letters):
    out, params = _world(tmp_path, form, mode="rl", rows=_many_rows(), seed=seed)
    params["profile"]["forms"] = [form]
    result = _run(tmp_path, form, params, out=out)
    counts = dict.fromkeys(letters, 0)
    for row in result["cands"]:
        if row["status"] == "candidate":
            letter = row["answer"]["letter"]
            counts[letter] += 1
            if form == "ox_pair":
                assert letter == "".join(
                    {"anchor": "O", "swap": "X"}[o["from"]] for o in row["options"]
                )
    assert min(counts.values()) >= 1
    assert max(counts.values()) - min(counts.values()) <= 1


def test_qgen_golden_bytes(tmp_path):

    expected = {
        p.relative_to(GOLDEN).as_posix(): p.read_bytes() for p in GOLDEN.rglob("*") if p.is_file()
    }
    assert generate(tmp_path) == expected

def test_no_candidates_fails_postcheck(tmp_path: Path) -> None:
    """채택 0 처분(계약 9판 §35.14) — 모든 청크 계획이 형식 실패(다시 1회 뒤도)면 채택 후보 0 → 사후 검사 qg.no_candidates 실패(산출 확정 안 함).
    채택이 1 이상인 run 은 같은 검사를 지남."""
    out, p = _world(tmp_path, "nc", mode="cpt")
    code, st, log = Q.run(p, out, tmp_path / "nc" / "run", env=Q.faults({"plan:*": "bad_json"}))
    assert code == 1 and st.get("error_type") == "postcheck_failed" and "qg.no_candidates" in log
    assert not list((out / "respgen").rglob("manifest.json"))  # 빈 묶음이 확정 산출로 남지 않음
    out2, p2 = _world(tmp_path, "ok", mode="cpt")
    r = _run(tmp_path, "ok", p2, out=out2)
    assert r["header"]["counts"]["kept"] >= 1
    assert "qg.no_candidates" not in {x.item for x in QR.postcheck_dir(r["dir"], out2)}
