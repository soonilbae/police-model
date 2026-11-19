# SPDX-License-Identifier: Apache-2.0
"""eval `[compat]` 조건 시험(docs/tools/eval.md §20.1 ⑧ · §21.8 H1 · EV-44) — 소스를 바꾸는 회차도 표지·시트·확인 산출이 고치기 전과 바이트 같음.

골든은 heldsuite(H1) 를 더하기 **전** 코드(커밋 dbdd4e6)에서 이 시험의 같은 재료로 잰 값이다. 이 시험이 깨지면 `[compat] commands` 에서
`forms`·`formcheck` 를 빼야 한다(두 단계를 「낡음」으로 둠 — tools/eval/tool.toml `[compat]` 주석). 재료는 모두 합성(forms_support).
evaluate 의 바이트 불변은 test_eval_forms EV-20(닫힌 책 골든 test_eval_fewshot GOLD_CLOSED)이 맡는다.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import forms_support as S
from pmodel_eval import forms as FM

#: 역할 → (content_id, 내용 파일 지문 묶음 sha256) — dbdd4e6 에서 잼
GOLD_FORMS_CHAIN = {
    "item_forms": (
        "merkle:sha256:a6c02cc3fca01636b2f423b21ff21dda5c9e637112074583af6b7f81e88ff98d",
        "5c4b492b5ecd447e5c38dd8198a7eca3bbe860e7892c4c3a4c70f55ff160ba71",
    ),
    "form_sheet": (
        "merkle:sha256:9c02b2dc6c5ca3498862088f76d89e81f2d64978b3b2f38244feda9258366afd",
        "7c26a1e6c70577581cac1a15858aa28d286de419a19eee3a378217bbfe8a545f",
    ),
    "form_check": (
        "merkle:sha256:b18592af4a3a00d16dc529a068ab5080191097af20d81fcafb5db40b987b7ab0",
        "883ce77047793c476e01f22124bf451a371f5eae9cd6bcb8306641afbeabc0f9",
    ),
}


def _tree_digest(d: Path) -> str:
    return hashlib.sha256(
        json.dumps(S.tree_bytes(d), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def forms_chain(tmp_path: Path) -> dict[str, tuple[str, str]]:
    """forms(pool 있음) → 사람 양식 채움 → formcheck 를 돌려 세 산출의 (content_id, 내용 지문)."""
    out = tmp_path / "o"
    recs = {
        "polqa_v1": S.polqa_records(),
        "polqa_v1_heldout": S.polqa_records("polqa_v1_heldout", 6, "h"),
        "bench_kbl": S.kbl_records(),
        "bench_kcl": S.kcl_records(),
    }
    qa = [S.make_qa(out, k, v) for k, v in recs.items()]
    pool = S.make_pool(out, recs["polqa_v1"] + recs["bench_kbl"] + recs["bench_kcl"])
    r, st = S.run_cmd(tmp_path, out, "forms", S.forms_params(out, qa, [pool]), "f")
    assert r.returncode == 0, r.stderr + r.stdout
    sd = S.art_of(out, st, "form_sheet")
    keys = FM.read_sharded(sd, "key")[0]
    lines = ["\t".join(FM.JUDGMENT_COLUMNS)]
    for i, k in enumerate(keys):
        cj = ("사례", "아님", "모름")[i % 3]
        ta = "맞음" if k["source"].startswith("polqa") else ""
        lines.append(f"{k['row_id']}\t{cj}\t{ta}\t검수자1\t")
    filled = tmp_path / "filled.tsv"
    filled.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cfg = json.loads(json.dumps(S.CFG))
    cfg["judgments_path"] = filled.name
    cfg["judgments_sha256"] = S.sha(filled.read_bytes())
    fc = {
        "forms": S.FX.ref(out, S.art_of(out, st, "item_forms")),
        "sheet": S.FX.ref(out, sd),
        "item_forms": cfg,
    }
    r2, st2 = S.run_cmd(tmp_path, out, "formcheck", fc, "fc")
    assert r2.returncode == 0, r2.stderr + r2.stdout
    got = {}
    for role, s in (("item_forms", st), ("form_sheet", st), ("form_check", st2)):
        d = S.art_of(out, s, role)
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        got[role] = (m["content_id"], _tree_digest(d))
    return got


def test_ev44_forms_formcheck_bytes_unchanged_since_before_heldsuite(tmp_path):
    got = forms_chain(tmp_path)
    assert got == GOLD_FORMS_CHAIN, json.dumps(got, ensure_ascii=False, indent=1)
