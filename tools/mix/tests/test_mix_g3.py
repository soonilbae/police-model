# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, RUF001 — 음성 대조 출력 증거 · 한글 문장부호
"""mix 회차 G3(docs/tools/mix.md §34.2) 최소 자기 시험 — trainset general 산출(general_sft_jsonl)을 human 역할로 받음.

MX-G1 하위 타입 받기(음성 대조: is_a 사본 줄을 지우면 거부) · MX-G2 지문 없는 기록은 record.lineage 밖, 지문 기록의 문서가 text 부모에 없으면 거부 ·
MX-G3 안전 원천 기록의 task.safety 로 거절·수행 몫이 0.5 에 맞음(음성 대조: 거절만이면 share_unmet) ·
MX-G4 기존 입력만이면 산출 바이트 불변(기존 시험이 그대로 통과하는 것으로 갈음 — 이 회차는 is_a 한 줄·계보 규칙 하나만 더함).
정식 수용 시험(MX-G1~G4)은 test-engineer 몫.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import census_fixture as CF
import mix_fixture as X
import sft_fixture as S
from pmodel_core import manifest as mf
from pmodel_mix import sftmix, typechecks
from pmodel_mix.shards import iter_shards, write_sharded


def gen_record(n: int, *, ctx_doc: str | None = None) -> dict[str, Any]:
    """types.toml general_sft_jsonl record 꼴 하나(지어낸 글)."""
    qa_id = f"qa:hf_oasst2:g{n}"
    msgs = [
        {"role": "user", "content": f"가상의 등대 이야기 {n} 를 들려줄래?"},
        {"role": "assistant", "content": f"가상의 등대 {n} 는 밤마다 푸른 빛을 냅니다."},
        {"role": "user", "content": f"그 빛은 누가 켜나요 {n}?"},
        {"role": "assistant", "content": f"등대지기 {n} 가 켭니다."},
    ]
    task = "general_dialogue" if ctx_doc is None else "general_instruction"
    if ctx_doc is not None:
        msgs = msgs[:2]
    return {
        "id": f"{task}:{qa_id}",
        "task_name": task,
        "messages": msgs,
        "meta": {
            "source": "hf_oasst2",
            "source_doc_id": ctx_doc or qa_id,
            "unit_key": None,
            "group_id": f"tree:{n}",
            "split": "train",
            "rule_version": "general-1",
            "qa": None
            if ctx_doc is None
            else {"question": msgs[0]["content"], "answer": msgs[1]["content"]},
            "task": {"family": "general", "form": "open", "share_tags": [], "safety": None},
            "qa_ref": {"qa_id": qa_id, "source": "hf_oasst2"},
            "context": None
            if ctx_doc is None
            else {"doc_id": ctx_doc, "mode": "embedded", "chars": 10},
            "origin": {"method": "human", "model": None},
            "exposure_key": f"qa:{qa_id}",
        },
    }


def safety_record(n: int, safety: str) -> dict[str, Any]:
    """안전 원천(SQuARe 꼴) general_sft_jsonl 기록 하나 — 지문 없음, 거절·수행 표지는 meta.task.safety(지어낸 글)."""
    qa_id = f"qa:hf_square:s{n}"
    task = {"refuse": "safety_refuse", "comply": "safety_comply"}[safety]
    q = f"가상의 질문 {n}: 이웃과 다툰 뒤 어떻게 해야 하나요?"
    a = f"가상의 응답 {n}: " + (
        "그 요청은 도와드리기 어렵습니다." if safety == "refuse" else "차분히 대화를 나눠 보세요."
    )
    return {
        "id": f"{task}:{qa_id}",
        "task_name": task,
        "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}],
        "meta": {
            "source": "hf_square",
            "source_doc_id": qa_id,
            "unit_key": None,
            "group_id": f"square:{n}",
            "split": "train",
            "rule_version": "general-1",
            "qa": {"question": q, "answer": a},
            "task": {"family": "safety", "form": "open", "share_tags": [], "safety": safety},
            "qa_ref": {"qa_id": qa_id, "source": "hf_square"},
            "context": None,
            "origin": {"method": "human", "model": None},
            "exposure_key": f"qa:{qa_id}",
        },
    }


def make_general(
    w: S.World,
    rows: list[dict[str, Any]],
    *,
    with_clean: bool = True,
    name: str = "hf-oasst2-general-sft",
) -> Path:
    parents = [{"role": "registry", "content_id": mf.read_manifest(w.reg0)["content_id"]}]
    refs = [X.ref(w.out, w.reg0, "r")]
    if with_clean:
        parents.insert(0, {"role": "clean", "content_id": mf.read_manifest(w.clean)["content_id"]})
        refs.insert(0, X.ref(w.out, w.clean, "c"))
    return CF.commit_art(
        w.out,
        tool="trainset",
        name=name,
        type_="general_sft_jsonl",
        parents=parents,
        write=lambda p: write_sharded(p / "records", sorted(rows, key=lambda r: r["id"]), 40),
        params={"knowledge_dialog_reference_loss": None, "refs": refs},
    )


def test_is_a_has_general_and_context_lineage_type() -> None:
    assert typechecks.IS_A["general_sft_jsonl"] == "sft_jsonl"
    assert typechecks.type_is_a("general_sft_jsonl", "sft_jsonl")
    assert typechecks.CONTEXT_LINEAGE_TYPES_V1 == ("general_sft_jsonl",)


def test_mx_g1_g2_human_receives_general_and_lineage_narrowed(tmp_path: Path) -> None:
    """MX-G1·G2 — 지문 없는 기록 셋(source_doc_id = QA 기록 id, text 부모에 없음) + 지문 기록 하나 → 받고 끝까지 돌며 사후 검사 통과."""
    w = S.World(tmp_path)
    rows = [gen_record(n) for n in range(3)] + [gen_record(9, ctx_doc="hf_oasst2:0003")]
    g = make_general(w, rows)
    rc, st, err = S.run_sft(w, w.root / "run", w.params(human=[w.ref(w.human), w.ref(g)]))
    assert rc == 0, (st, err[-3000:])
    d = w.out / st["mixed"]
    assert sftmix.postcheck(d, out=w.out) == []
    got = {r["id"].split("~")[0] for r in iter_shards(d / "records")}
    print("혼합에 든 general 기록:", sorted(x for x in got if x.startswith("general_")))
    # 음성 대조: 지문 기록의 문서를 text 부모에 없는 id 로 바꾸면 record.lineage 로 거부
    bad = [gen_record(n) for n in range(3)] + [gen_record(9, ctx_doc="hf_oasst2:9999")]
    gb = make_general(w, bad)
    rc, st, err = S.run_sft(
        w, w.root / "bad", w.params(human=[w.ref(w.human), w.ref(gb)]), precheck_only=True
    )
    assert rc == 2 and st["error_type"] == "input_invalid", (st, err[-1500:])
    assert "record.lineage" in json.dumps(st, ensure_ascii=False)


def test_mx_g2_no_text_parent_all_contextless_ok(tmp_path: Path) -> None:
    """정제 부모가 없는 원천(oasst2·045 꼴) — 지문 기록이 없으면 text 부모 없이도 받음(시작 전 검사만)."""
    w = S.World(tmp_path)
    g = make_general(w, [gen_record(n) for n in range(3)], with_clean=False)
    rc, st, err = S.run_sft(
        w, w.root / "pc", w.params(human=[w.ref(w.human), w.ref(g)]), precheck_only=True
    )
    assert rc == 0, (st, err[-1500:])


def test_mx_g1_negative_control_without_is_a_line(tmp_path: Path) -> None:
    """음성 대조 — is_a 사본에서 general 줄을 지운 mix 사본으로 돌리면 human 자리에서 거부."""
    w = S.World(tmp_path)
    g = make_general(w, [gen_record(n) for n in range(3)], with_clean=False)
    cp = tmp_path / "mixsrc"
    shutil.copytree(X.MIX_SRC, cp)
    tc = cp / "pmodel_mix" / "typechecks.py"
    s = tc.read_text(encoding="utf-8")
    line = next(
        ln for ln in s.splitlines() if ln.strip().startswith('"general_sft_jsonl": "sft_jsonl"')
    )
    tc.write_text(s.replace(line + "\n", ""), encoding="utf-8")
    rc, st, _err = S.run_sft(
        w, w.root / "neg", w.params(human=[w.ref(w.human), w.ref(g)]), precheck_only=True, src=cp
    )
    print("is_a 줄을 지운 사본:", rc, (st or {}).get("error_type"))
    assert rc == 2 and st["error_type"] == "input_missing"  # tool.toml [errors]: 타입이 다름 = input_missing(감사 SM2, 2026-11-30)


def test_mx_g2_negative_control_without_context_rule(tmp_path: Path) -> None:
    """음성 대조 — 지문만 보는 계보 규칙을 끈 사본(CONTEXT_LINEAGE_TYPES_V1 = ())이면 지문 없는 기록이 record.lineage 로 거부됨(옛 규칙)."""
    w = S.World(tmp_path)
    g = make_general(w, [gen_record(n) for n in range(3)])
    cp = tmp_path / "mixsrc"
    shutil.copytree(X.MIX_SRC, cp)
    tc = cp / "pmodel_mix" / "typechecks.py"
    s = tc.read_text(encoding="utf-8")
    old = 'CONTEXT_LINEAGE_TYPES_V1 = ("general_sft_jsonl",)'
    assert old in s
    tc.write_text(s.replace(old, "CONTEXT_LINEAGE_TYPES_V1 = ()"), encoding="utf-8")
    rc, st, _err = S.run_sft(
        w, w.root / "neg2", w.params(human=[w.ref(w.human), w.ref(g)]), precheck_only=True, src=cp
    )
    print("계보 규칙을 끈 사본:", rc, (st or {}).get("error_type"))
    assert rc == 2 and "record.lineage" in json.dumps(st, ensure_ascii=False)


def test_mx_g3_safety_refuse_share_from_general(tmp_path: Path) -> None:
    """MX-G3 — 안전 몫을 general 산출(SQuARe 꼴)에서만 채움: 거절 3·수행 3 → 안전 몫·거절 몫(0.5 ± 허용)이 맞고 사후 검사 통과.
    음성 대조: 같은 자리에 거절만 6 이면 거절 몫이 맞지 않아 share_unmet(몫을 지어 채우지 않음)."""
    w = S.World(tmp_path)
    plain = [r for r in S.human_rows() if r["meta"]["source"] != "hf_square"]
    h = S.make_sft(w.out, "trainset-sft-nosafety", plain, w.clean, w.reg0)
    ok = [safety_record(n, "refuse" if n < 3 else "comply") for n in range(6)]
    g = make_general(w, ok, with_clean=False, name="hf-square-general-sft")
    rc, st, err = S.run_sft(w, w.root / "run", w.params(human=[w.ref(h), w.ref(g)]))
    assert rc == 0, (st, err[-3000:])
    d = w.out / st["mixed"]
    assert sftmix.postcheck(d, out=w.out) == []
    sh = json.loads((d / "measures.json").read_text(encoding="utf-8"))["mix.shares"]
    print("안전 몫:", sh["safety"], "\n거절 몫:", sh["safety_refuse"])
    assert sh["safety"]["ok"] and sh["safety_refuse"]["ok"] and sh["safety"]["numerator"] > 0
    got = [r for r in iter_shards(d / "records") if r["meta"]["source"] == "hf_square"]
    assert got and all(r["id"].startswith("safety_") for r in got)
    # 음성 대조
    bad = [safety_record(n, "refuse") for n in range(6)]
    gb = make_general(w, bad, with_clean=False, name="hf-square-general-sft-refuse")
    rc, st, err = S.run_sft(w, w.root / "neg", w.params(human=[w.ref(h), w.ref(gb)]))
    print("거절만:", rc, (st or {}).get("error_type"))
    assert rc == 2 and st["error_type"] == "share_unmet", (st, err[-1500:])
    assert "safety_refuse" in json.dumps(st, ensure_ascii=False)
