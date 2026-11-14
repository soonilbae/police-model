# SPDX-License-Identifier: Apache-2.0
"""판정 갈래 aligned(문장 맞대기 — 엔진 설계 §E9.10 (나) GE68): 짝 표 결정성 · 변형 폴더가 generate 요청 지문 밖 · rp.align 이 generate 요청 쪽 플러그인에 들지 않음. 네트워크 없음."""

from __future__ import annotations

import shutil

from pmodel_rephrase import packdata as PK
from pmodel_rephrase import plugins as PL
from pmodel_rephrase import rpalign as A
from pmodel_rephrase._vendor.pmodel_gen import GENCORE_VERSION
from pmodel_rephrase._vendor.pmodel_gen import rejudge as RJ
from pmodel_rephrase._vendor.pmodel_gen.pack import load_pack
from pmodel_rephrase.params import RephraseParams

SRC = "경찰관은 즉시 보고하여야 한다. 다만 긴급한 경우에는 사후에 보고할 수 있다. 보고는 서면으로 한다."
OUT = "경찰관은 바로 보고해야 합니다. 보고는 서면으로 합니다. 새로 더한 문장입니다."


def test_pair_table_is_deterministic_and_marks_dropped_and_added():
    t1, n1 = A.pair_table(SRC, OUT)
    t2, n2 = A.pair_table(SRC, OUT)
    assert (t1, n1) == (t2, n2) == (t1, 4)
    lines = t1.splitlines()
    assert "↔ (후보에 없음)" in lines[1] and "다만 긴급한" in lines[1], "빠진 단서 문장"
    assert lines[3].startswith("짝 4: (원문에 없음)"), "덧붙인 문장"
    assert A.align([], []) == []
    # 순서를 지킴 — 앞뒤를 바꾼 두 문장은 엇갈린 짝 둘이 아니라 짝 하나 + 덧붙음 + 빠짐으로 나옴
    swapped = A.align(
        ["가나다라 마바사.", "아자차카 타파하."], ["아자차카 타파하.", "가나다라 마바사."]
    )
    assert [(s, o) for s, o, _ in swapped] == [([], [0]), ([0], [1]), ([1], [])]


def test_variant_folder_is_outside_the_generate_request_digest(tmp_path):
    pk = PK.pack()
    assert "aligned" in pk.variant_files and pk.variant_files["aligned"]
    plain = tmp_path / "pack"
    shutil.copytree(PK.PACK_DIR, plain)
    shutil.rmtree(plain / "judge_variants")
    y = (plain / "pack.yaml").read_text(encoding="utf-8")
    (plain / "pack.yaml").write_text(y[: y.index("judge_variants:")], encoding="utf-8")
    p0 = load_pack(plain, engine_version=GENCORE_VERSION, param_names=RephraseParams.model_fields)
    assert (p0.request_digest, p0.check_digest) == (pk.request_digest, pk.check_digest)


def test_align_plugin_is_registered_but_not_a_generate_request_plugin():
    reg = PL.REGISTRY
    assert reg.get("context", "rp.align").fn is A.align_context
    res = reg.resolve(PK.pack())
    assert "rp.align" not in {d["name"] for d in res.request_descriptors()}
    v = RJ.judge_variant_of(None, PK.pack(), "aligned", reg)
    assert v is not None and v.final_tool == "JudgeOut" and v.context == (A.align_context,)
    assert "{aligned_pairs}" in v.prompt and "pairs" in v.schema["required"]
    assert RJ.judge_variant_of(None, PK.pack(), "single", reg) is None
