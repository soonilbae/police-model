# SPDX-License-Identifier: Apache-2.0
"""묶음 3.6 사후 재검사 고침 — 거짓 참거짓 진술을 참 진술로 되돌릴 때 대체 값이 진술에 두 번 있으면 되돌리기가 실패하던 결함.

실제 확인 표본(qagen_confirm2)에서 나온 꼴: 정답 구절 「경찰서장」 을 같은 조각의 이름 「지구대장 등」 으로 바꿨는데, 모델이 쓴 참 진술의
법령 이름(「지구대장 등 직인 관리규칙」)에 이미 「지구대장 등」 이 있어 거짓 진술에 두 번 나옴 → 옛 역치환(`swap_in_statement(final, to, from)`)이
None → 사후 재검사가 거짓 진술 그대로를 참 진술 자리에 넣고 검사해 「정답 구절이 없음」 으로 실패(생성 때는 모델 글로 검사해 통과).
고친 뒤: 대체 값의 각 자리를 되돌린 후보 가운데 단위 장부 시도의 생성 글 sha 와 같은 것을 고른다.
음성 대조는 「옛 역치환이 실패함」 과 「장부 sha 를 어긋나게 하면 잡힘」 을 함께 보인다."""

from __future__ import annotations

import json

import qagen_testlib as T
from pmodel_qagen import _frame as F
from pmodel_qagen import checks as CK
from pmodel_qagen import gencore as G
from pmodel_qagen import qakit as K

GEN = "지구대장 등 직인 관리규칙 제6조에 따라 경찰서장은 제2호 서식에 의한 관인대장을 비치하여 직인을 새로 새기거나 폐기할 때마다 인영을 등록하고 필요한 사항을 정리하여 두어야 한다."
SPAN, ALT = "경찰서장", "지구대장 등"


def test_unswap_recovers_the_generated_statement_when_the_new_value_already_appears():
    final = K.swap_in_statement(GEN, SPAN, ALT, fix_josa=True)
    assert final is not None and final.count(ALT) == 2 and SPAN not in final
    # 음성 대조 — 옛 역치환은 대체 값이 두 번이라 실패(None) → 옛 재검사는 거짓 진술 그대로를 검사했음
    assert K.swap_in_statement(final, ALT, SPAN, fix_josa=True) is None
    cands = K.unswap_candidates(final, SPAN, ALT, fix_josa=True)
    assert GEN in cands
    assert all(K.swap_in_statement(c, SPAN, ALT, fix_josa=True) == final for c in cands)
    assert [c for c in cands if G.sha_hex(c) == G.sha_hex(GEN)] == [GEN]
    # 한 번만 있는 보통 꼴은 옛 역치환과 같은 글이 후보에 있음
    plain = GEN.replace("지구대장 등 직인 관리규칙", "직인 관리규칙")
    pf = K.swap_in_statement(plain, SPAN, ALT, fix_josa=True)
    assert K.swap_in_statement(pf, ALT, SPAN, fix_josa=True) in K.unswap_candidates(
        pf, SPAN, ALT, fix_josa=True
    )
    assert K.unswap_candidates(pf, SPAN, "없는 값", fix_josa=True) == []


def test_postcheck_recheck_picks_the_ledger_text_and_catches_a_forged_ledger_sha(tmp_path):
    rows = [
        T.chunk_row(f"prec-{i}", 1, T.PREC_TEXT.replace("피고인", f"피고인{i}")) for i in range(6)
    ]
    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out, ()), T.make_blocklist(out, ())
    rc, _, log = T.run(
        "generate",
        T.params(c, r, b, forms={"precedent": ["truefalse"]}, max_items_per_chunk=2),
        out,
        tmp_path / "run",
        outputs={"items": "qagen-pilot", "units": "qagen-pilot-units"},
    )
    assert rc == 0, log
    items = T.art_dir(out, "qagen", "qagen-pilot")
    ud = T.art_dir(out, "qagen", "qagen-pilot-units")
    recs = T.rows(items, "records")
    false = [x for x in recs if x["meta"]["gen"].get("truth") is False]
    assert false, "fixture 에 거짓 진술이 있어야 함"

    def recheck():
        return [x.message for x in CK.postcheck(items, out=out) if x.item == "qg.recheck"]

    assert recheck() == []
    # 음성 대조 — 단위 장부의 생성 글 sha 를 어긋나게 하면 되돌린 후보 가운데 맞는 것이 없다고 잡음
    lines = T.rows(ud, "units")
    sid = false[0]["meta"]["gen"]["slot_id"]
    for ln in lines:
        if ln.get("kind") == "slot" and ln["unit_id"] == sid:
            ln["attempts"][-1]["text_sha256"] = G.sha_hex("다른 글")
    for p in (ud / "units").glob("shard_*.jsonl.zst"):
        p.unlink()
    F.write_sharded(ud / "units", lines)
    got = recheck()
    assert len(got) == 1 and false[0]["id"] in got[0] and "sha" in got[0], json.dumps(
        got, ensure_ascii=False
    )
