# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 별칭(LS·LP·LF·PF)
"""eval leakprint 보완 회차 EV-leak2(docs/tools/eval.md §50 · §50.1) 구현자 자기 시험.

① eval_ref = sha256(item_unit_id(문항)) 앞 12자 — 출력 줄과 전수 검사 기대 집합이 같은 함수(옛 sha256(id) 로 되돌리면 멈춤 — 음성 대조)
② list.json near_dup(색인 run 의 params.near_dup 그대로 — 빠지면 leak.fields)
③ 규칙 leakprint-1b — 접힌 문항은 원 반입의 접기 전 질문으로 · 계보 검사 · 못 찾은 문항 · 어긋난 질문
④ 열린 몫 밖 반입 기록의 본문은 지문 계산·산출·로그·오류 글에 닿지 않음(표지 문자열 — 음성 대조 포함)
모든 재료는 합성(leak_support — 지어낸 글). 실제 평가 묶음·반입 산출은 읽지 않는다(D2-0691·0692).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
import zstandard

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "eval" / "src"))
import leak_support as LS  # noqa: E402
from pmodel_eval import leakflow as LF  # noqa: E402
from pmodel_eval import leakprint as LP  # noqa: E402

OPEN = {"dev_299": ("t", 299), "frozen_dev_505": ("p", 505)}


def old_ref(item_id: str) -> str:
    """옛 식별식(EV-leak 판) — sha256(문항 id) 앞 12자."""
    return hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:12]


def _rows(art: Path) -> list[dict]:
    out = []
    for f in sorted((art / "items").glob("shard_*.jsonl.zst")):
        data = zstandard.ZstdDecompressor().stream_reader(f.read_bytes()).read().decode("utf-8")
        out += [json.loads(x) for x in data.splitlines() if x]
    return out


def _rewrite_rows(d: Path, rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["part"], r["eval_ref"]))
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    (d / "items" / "shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor(level=3).compress(data.encode("utf-8"))
    )


def _params_of(art: Path) -> dict:
    return LF.M.read_resolved_config(art / "resolved_config.yaml")["body"]["params"]


def _fails(st: dict) -> list[tuple[str, str, str]]:
    return [(f["item"], f["error"], f["message"]) for f in st.get("failures") or []]


def _all_bytes(d: Path) -> str:
    """산출 폴더 전부(logs 포함) — zst 는 풀어서."""
    parts = []
    for f in sorted(d.rglob("*")):
        if f.is_dir():
            continue
        raw = f.read_bytes()
        if f.name.endswith(".zst"):
            raw = zstandard.ZstdDecompressor().stream_reader(raw).read()
        parts.append(raw.decode("utf-8", errors="replace"))
    return "\n".join(parts)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("leak2")
    out = tmp / "out"
    ni, tune, pool, qa = LS.inputs(out)
    p = LS.params(out, ni, [tune, pool], [qa])
    r, art, st = LS.run(tmp, out, p, "a")
    assert r.returncode == 0 and art is not None, (r.stderr, st)
    return tmp, out, p, art


# ═══════════════ ① 식별식 ═══════════════


def test_open_ref_equals_pbench_final():
    """열린 몫 eval_ref = pbench final.eval_ref(final.item_unit_id(외부 문항)) — 봉인 쪽 near_index 와 같은 식. 옛 식과는 다름."""
    p = str(REPO / "tools" / "pbench" / "src")
    if p not in sys.path:
        sys.path.insert(0, p)
    import pmodel_pbench.final as PF  # noqa: PLC0415

    for it in LS.orig_items("t", 20):
        want = PF.eval_ref(PF.item_unit_id({**it, "_role_kind": "external"}))
        assert LP.open_ref(it["id"]) == want
        assert want == hashlib.sha256(f"record:{it['id']}".encode()).hexdigest()[:12]
        assert LP.open_ref(it["id"]) != old_ref(it["id"])


def test_part_sets_match_new_identity(built):
    """몫마다 출력 eval_ref 집합 = 기대 집합(열린 몫 = 묶음 문항 sha256(item_unit_id) · 봉인 몫 = 색인 줄) · 몫 안 유일 · 수 = 상수."""
    _tmp, _out, _p, art = built
    rows = _rows(art)
    got: dict[str, list[str]] = {}
    for r in rows:
        got.setdefault(r["part"], []).append(r["eval_ref"])
    for part, (tag, n) in OPEN.items():
        want = {LP.open_ref(it["id"]) for it in LS.open_items(tag, n)}
        assert set(got[part]) == want and len(got[part]) == n == len(want), part
        assert not set(got[part]) & {old_ref(it["id"]) for it in LS.open_items(tag, n)}
    for suite, part in (
        ("final_heldout", "sealed_418"),
        ("final_aux", "sealed_996"),
        ("scored", "aux_1000"),
    ):
        want = {r["eval_ref"] for r in LS.sealed_rows() if r["suite"] == suite}
        assert set(got[part]) == want and len(got[part]) == len(set(got[part])) == LP.EXPECTED[part]


def test_old_identity_rows_stop_precheck(tmp_path, monkeypatch):
    """음성 대조: 출력 줄만 옛 식(sha256(id))으로 되돌린 사본 → 기대 집합(새 식)과 어긋나 시작 전 input_invalid(빠짐·남음 = 몫 크기).
    기대 집합까지 같은 옛 식으로 바꾸면 통과 — 두 쪽이 같은 함수 `open_ref` 를 쓰기 때문에 한쪽만 바뀌면 멈춘다는 것을 보임."""
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out)
    raw = LS.params(out, ni, [tune, pool], [qa])
    assert LF.precheck(raw, out).failures == []

    real = LP.open_row

    def rows_old(part, it, affixes, nd):
        r = real(part, it, affixes, nd)
        return {**r, "eval_ref": old_ref(str(it["id"]))}

    monkeypatch.setattr(LP, "open_row", rows_old)
    f = [(x.item, x.message) for x in LF.precheck(raw, out).failures]
    for part, (_tag, n) in OPEN.items():
        assert any(
            i == "inputs.leak_parts" and f"몫 {part}:" in m and f"빠짐 {n}·남음 {n}" in m
            for i, m in f
        ), f
    monkeypatch.setattr(LP, "open_ref", old_ref)  # 기대 집합도 옛 식 → 둘이 같은 함수라 어긋남 없음
    assert LF.precheck(raw, out).failures == []


def test_old_identity_list_rejected_by_postcheck(built, tmp_path):
    """옛 식별식으로 지은 목록(열린 몫 줄의 eval_ref = sha256(id)) → 사후 검사 eval.leakprint_covers 거부. 음성 대조: 원본은 통과."""
    _tmp, out, _p, art = built
    assert LF.postcheck(art, _params_of(art), out) == []
    back = {
        LP.open_ref(it["id"]): it["id"] for tag, n in OPEN.values() for it in LS.open_items(tag, n)
    }
    dst = tmp_path / "art"
    shutil.copytree(art, dst)
    rows = [
        {**r, "eval_ref": old_ref(back[r["eval_ref"]])} if r["part"] in OPEN else r
        for r in _rows(dst)
    ]
    _rewrite_rows(dst, rows)
    probs = LF.postcheck(dst, _params_of(art), out)
    assert any(
        p.startswith("eval.leakprint_covers") and "몫 dev_299" in p and "빠짐 299" in p
        for p in probs
    ), probs


# ═══════════════ ② near_dup ═══════════════


def test_near_dup_missing_fails_leak_fields(built, tmp_path):
    """list.json 에 near_dup 이 없거나 값이 비면 leak.fields 실패. 음성 대조: 원본은 leak.fields 문제 없음."""
    art = built[3]
    assert not [p for p in LF.type_problems(art)[0] if p.startswith("leak.fields")]
    for k, edit in (
        ("drop", lambda h: h.pop("near_dup")),
        ("null", lambda h: h["near_dup"].update(short_min_words=None)),
        ("extra", lambda h: h["near_dup"].update(extra=1)),
    ):
        dst = tmp_path / k
        shutil.copytree(art, dst)
        head = json.loads((dst / "list.json").read_text(encoding="utf-8"))
        edit(head)
        (dst / "list.json").write_text(json.dumps(head), encoding="utf-8")
        probs = LF.type_problems(dst)[0]
        assert any(p.startswith("leak.fields") and ("near_dup" in p) for p in probs), (k, probs)


def test_old_rule_list_rejected(built, tmp_path):
    """규칙 판 값이 옛 "leakprint-1" 인 목록 → 사후 검사 거부(leak.fields · eval.leakprint_covers — D2-1063 ②).
    음성 대조: 원본(rule = "leakprint-1b")은 사후 검사 문제 0."""
    _tmp, out, _p, art = built
    head0 = json.loads((art / "list.json").read_text(encoding="utf-8"))
    assert head0["rule"] == LP.RULE == "leakprint-1b"
    meas0 = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    assert meas0["eval.leakprint"]["rule"] == "leakprint-1b"
    assert LF.postcheck(art, _params_of(art), out) == []
    dst = tmp_path / "old"
    shutil.copytree(art, dst)
    (dst / "list.json").write_text(json.dumps({**head0, "rule": "leakprint-1"}), encoding="utf-8")
    probs = LF.postcheck(dst, _params_of(art), out)
    assert any(p.startswith("leak.fields") and "leakprint-1" in p for p in probs), probs
    assert any(p.startswith("eval.leakprint_covers") and "rule" in p for p in probs), probs


def test_no_eval_text_exception_only_answer_vocab(built, tmp_path):
    """eval.no_eval_text 의 예외는 near_dup.answer_token_vocab(입력 색인과 값이 같은 것)뿐 — 답 표지 「ㄱ」 등은 짧은 보기 글과 같아도 거짓 경보 없음.
    음성 대조: rules 의 값 자리·near_dup.jaccard 자리에 합성 문항 글을 심으면 검출 · 답 표지 목록도 입력과 값이 다르면 빼지 않아 검출."""
    _tmp, out, _p, art = built
    texts = LS.fixture_texts()
    vocab = LS.NEAR_DUP["answer_token_vocab"]
    rows = _rows(art)
    assert set(vocab) & texts, "재료: 답 표지가 짧은 보기 글과 실제로 같음(거짓 경보 조건)"
    assert LF.no_text_problems(art, rows, texts, vocab) == []
    assert LF.no_text_problems(art, rows, texts, None), "입력 값을 모르면 빼지 않음 — 검출"
    planted = LS.item("t", 2)["prompt"]["options"][0]["text"]
    for k, edit in (
        ("rules_stage", lambda h: h["rules"].update(stage=planted)),
        ("rules_affix", lambda h: h["rules"]["tmpl"].update(rule=planted)),
        ("nd_jaccard", lambda h: h["near_dup"].update(jaccard=planted)),
        ("nd_vocab_changed", lambda h: h["near_dup"].update(answer_token_vocab=[*vocab, planted])),
    ):
        dst = tmp_path / k
        shutil.copytree(art, dst)
        head = json.loads((dst / "list.json").read_text(encoding="utf-8"))
        edit(head)
        (dst / "list.json").write_text(json.dumps(head, ensure_ascii=False), encoding="utf-8")
        probs = LF.no_text_problems(dst, rows, texts, vocab)
        assert probs and probs[0].startswith("eval.no_eval_text"), k
        assert any(
            p.startswith("eval.no_eval_text") for p in LF.postcheck(dst, _params_of(art), out)
        ), k


def test_near_index_without_near_dup_rejected(tmp_path):
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out, near_dup=None)
    r, _art, st = LS.run(
        tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "nd", precheck_only=True
    )
    assert r.returncode == 2
    assert any(i == "inputs.near_rules_known" and "near_dup" in m for i, _e, m in _fails(st))


# ═══════════════ ③ leakprint-1b ═══════════════


def test_folded_items_use_original_question(built):
    """접힌 문항의 줄 = 원 질문으로 지은 지문(봉인 쪽과 같은 대조 글). 음성 대조: 접힌 글 그대로 지으면 다른 열쇠."""
    _tmp, _out, _p, art = built
    by = {(r["part"], r["eval_ref"]): r for r in _rows(art)}
    affixes = LS.rules()["tmpl"]["affixes"]
    nd = LP.NearDup(LS.NEAR_DUP["short_min_words"], tuple(LS.NEAR_DUP["answer_token_vocab"]))
    seen = 0
    for part, (tag, n) in OPEN.items():
        for i in range(n):
            o, s = LS.item(tag, i), LS.suite_item(tag, i)
            row = by[(part, LP.open_ref(o["id"]))]
            want = LP.open_row(part, o, affixes, nd)
            assert row == want
            if LS.folds(i):
                seen += 1
                assert LP.open_row(part, s, affixes, nd)["exact_key"] != row["exact_key"]
    assert seen == LS.n_folded(299) + LS.n_folded(505) > 0
    meas = json.loads((art / "measures.json").read_text(encoding="utf-8"))["eval.leakprint_keys"]
    assert meas["unfolded"] == {"dev_299": LS.n_folded(299), "frozen_dev_505": LS.n_folded(505)}
    assert set(meas["cross_part"]) == {"same_eval_ref", "same_exact_key"}
    assert meas["cross_part"] == {"same_eval_ref": 0, "same_exact_key": 0}


def test_cross_part_two_counts_differ():
    """몫 사이 두 칸은 뜻이 다름: 같은 문항이 두 몫(같은 eval_ref·같은 열쇠) vs 다른 문항이 같은 글(다른 eval_ref·같은 열쇠)."""
    k = "sha256:" + "0" * 64
    rows = [
        {"part": "dev_299", "eval_ref": "a" * 12, "exact_key": k, "bands": []},
        {"part": "sealed_418", "eval_ref": "a" * 12, "exact_key": k, "bands": []},
        {
            "part": "sealed_996",
            "eval_ref": "b" * 12,
            "exact_key": "sha256:" + "1" * 64,
            "bands": [],
        },
        {"part": "aux_1000", "eval_ref": "c" * 12, "exact_key": "sha256:" + "1" * 64, "bands": []},
    ]
    m = LP.keys_measure(rows, {})
    assert m["cross_part"] == {"same_eval_ref": 1, "same_exact_key": 2}


def test_lineage_mismatch_rejected(tmp_path):
    """다른 판 반입(묶음 suite.json 의 external 과 다른 content_id) → inputs.dev_qa_lineage input_invalid."""
    out = tmp_path / "out"
    ni, tune, pool, _qa = LS.inputs(out)
    other = LS.qa_import(out, LS.base_records()[:-1], name="polqa-fx-other")
    r, _art, st = LS.run(
        tmp_path, out, LS.params(out, ni, [tune, pool], [other]), "lin", precheck_only=True
    )
    assert r.returncode == 2
    assert any(i == "inputs.dev_qa_lineage" and e == "input_invalid" for i, e, _m in _fails(st)), (
        _fails(st)
    )


def test_record_not_found_rejected(tmp_path):
    """같은 판 반입에 묶음 문항 하나의 기록이 없음 → input_invalid 「몫 dev_299 원 반입에서 못 찾은 문항 1」(수만 — id·글 없음)."""
    out = tmp_path / "out"
    recs = [r for r in LS.base_records() if r["id"] != LS.item("t", 7)["id"]]
    ni, tune, pool, qa = LS.inputs(out, records=recs)
    r, art, st = LS.run(tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "nf")
    assert r.returncode == 2 and art is None
    msgs = [m for i, _e, m in _fails(st) if i == "inputs.dev_qa_lineage"]
    assert any("몫 dev_299 원 반입에서 못 찾은 문항 1" in m for m in msgs), _fails(st)
    assert not any(LS.item("t", 7)["id"] in m or "가상" in m for _i, _e, m in _fails(st))


def test_question_mismatch_rejected(tmp_path):
    """묶음 질문이 원 질문도, 그 질문을 접은 꼴도 아님 → input_invalid(도구 결함 가능 — 멈춤)."""
    out = tmp_path / "out"
    recs = LS.base_records()
    target = LS.item("p", 4)["id"]
    for r in recs:
        if r["id"] == target:
            r["prompt"]["question"] = r["prompt"]["question"] + " 바뀐 꼬리"
    ni, tune, pool, qa = LS.inputs(out, records=recs)
    r, _art, st = LS.run(
        tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "odd", precheck_only=True
    )
    assert r.returncode == 2
    assert any(
        i == "inputs.dev_qa_lineage" and "몫 frozen_dev_505" in m and "다른 문항 1" in m
        for i, _e, m in _fails(st)
    )


def test_qa_required(tmp_path):
    out = tmp_path / "out"
    ni, tune, pool, _qa = LS.inputs(out)
    p = LS.params(out, ni, [tune, pool], [])
    r, _art, st = LS.run(tmp_path, out, p, "noqa", precheck_only=True)
    assert r.returncode == 2
    assert any(i == "leakprint.params_consistent" for i, _e, _m in _fails(st))


# ═══════════════ ④ 열린 몫 밖 본문 미처리 ═══════════════


def test_outside_records_never_reach_output(built, tmp_path):
    """같은 반입에 열린 몫 밖 기록(표지를 심은 글)을 섞음 → ⓐ 지문 줄 바이트·열쇠 measure 가 섞기 전과 같음 ⓑ 산출(logs 포함)·status·표준 출력·오류에 표지 없음.
    음성 대조: 산출에 표지를 심으면 같은 검색이 찾음."""
    _tmp, _out, _p, art0 = built
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out, records=LS.base_records() + LS.outside_records())
    r, art, st = LS.run(tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), "mix")
    assert r.returncode == 0 and art is not None, (r.stderr, st)
    sh = "items/shard_000000.jsonl.zst"
    assert (art / sh).read_bytes() == (art0 / sh).read_bytes()
    m0 = json.loads((art0 / "measures.json").read_text(encoding="utf-8"))
    m1 = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    assert m0["eval.leakprint_keys"] == m1["eval.leakprint_keys"]
    blob = _all_bytes(art) + r.stdout + r.stderr + json.dumps(st, ensure_ascii=False)
    blob += _all_bytes(tmp_path / "runs" / "mix")
    assert LS.MARKER not in blob
    assert LS.MARKER in blob + json.dumps(LS.outside_records(1), ensure_ascii=False), (
        "음성 대조: 심으면 찾음"
    )


def test_outside_records_absent_from_error_messages(tmp_path):
    """실패하는 실행(묶음 문항 하나의 기록이 빠짐)에서도 오류 글·precheck.json·status 에 몫 밖 표지가 없음."""
    out = tmp_path / "out"
    recs = [r for r in LS.base_records() if r["id"] != LS.item("p", 9)["id"]] + LS.outside_records()
    ni, tune, pool, qa = LS.inputs(out, records=recs)
    for tag, pre in (("e1", True), ("e2", False)):
        r, art, st = LS.run(
            tmp_path, out, LS.params(out, ni, [tune, pool], [qa]), tag, precheck_only=pre
        )
        assert r.returncode == 2 and art is None
        blob = (
            r.stdout
            + r.stderr
            + json.dumps(st, ensure_ascii=False)
            + _all_bytes(tmp_path / "runs" / tag)
        )
        assert "못 찾은 문항 1" in blob
        assert LS.MARKER not in blob


def test_fingerprint_calls_only_suite_items(tmp_path, monkeypatch):
    """지문 함수(open_row)에 넘어가는 것은 묶음 문항뿐 — 호출 횟수 = 묶음 문항 수(299 + 505), 몫 밖 기록의 id·글은 한 번도 오지 않음.
    원 질문 표(orig_q)에도 몫 밖 id 가 없음."""
    out = tmp_path / "out"
    ni, tune, pool, qa = LS.inputs(out, records=LS.base_records() + LS.outside_records())
    raw = LS.params(out, ni, [tune, pool], [qa])
    seen: list[dict] = []
    real = LP.open_row

    def spy(part, it, affixes, nd):
        seen.append(it)
        return real(part, it, affixes, nd)

    monkeypatch.setattr(LP, "open_row", spy)
    plan = LF.precheck(raw, out)
    assert plan.failures == []
    assert len(seen) == 299 + 505
    suite_ids = {it["id"] for tag, n in OPEN.values() for it in LS.open_items(tag, n)}
    assert {it["id"] for it in seen} == suite_ids
    assert not any(LS.MARKER in json.dumps(it, ensure_ascii=False) for it in seen)
    for o in plan.opens:
        assert o.orig_q is not None and set(o.orig_q) <= suite_ids
        assert not any(LS.MARKER in q for q in o.orig_q.values())
    assert not any(LS.MARKER in t for t in plan.open_texts)
