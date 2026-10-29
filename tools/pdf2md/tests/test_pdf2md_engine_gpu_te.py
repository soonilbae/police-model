# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""S-engine(gpu·slow): 실엔진 MinerU 4.0.12 — 파라미터 engine_version 은 엔진 lock(uv.lock)에서 읽어 시험이 직접 준다
(계약 §6.2 「지금 판의 실엔진 smoke」). 등급 flash 1회·standard 1회, 합성 2단 PDF + 표·수식 든 쪽.

볼 것: 실행 성공(postcheck 통과 = 제품 text_layer_only 포함) · md_docs 오라클 · page_idx = 원본 쪽 · 블록 type 이 §3.4.1 표 안
(모르는 type 0) · 본문 블록 글자의 ≥ 99% 가 블록에 배정(chars_unplaced ≤ 1%) · engine_versions 에 mineru(lock 판) ·
엔진이 네트워크 없는 이름공간에서 돎 · 출력의 공백 아닌 글자 ⊆ 생성기가 그 쪽에 보이게 그린 글자.
엔진 환경(envs/extract-gpu)이 없으면 이유를 적고 건너뜀.
"""

from __future__ import annotations

import re
from collections import Counter

import pdf2md_te_lib as L
import pytest
from pmodel_testing import md_docs_oracle as O

pytestmark = [pytest.mark.gpu, pytest.mark.slow]

ENGINE_PY = L.ROOT / "envs/extract-gpu/bin/python"

ENGINE_VERSION = (
    "4.0.12"  # 이 시험이 보는 엔진 판 — 엔진 lock(uv.lock)과 같아야 한다(아래 시험이 대조)
)
# standard(VLM)은 그림을 보고 쪽 구성을 정하므로 한글 Type3 사각형 글리프 fixture 는 글로 보지 않는다(2026-10-23 ㉠: 블록 0) —
# 실제 글자 모양이 그려지는 라틴 fixture 를 두 등급 모두에, 한글 fixture 는 텍스트층만 쓰는 flash 에만.
SETS = {
    "flash": ["two_column", "table_formula", "latin_two_column"],
    "standard": ["latin_two_column"],
}


@pytest.mark.parametrize("tier", ["flash", "standard"])
def test_real_engine_4_0_12(tmp_path, tier):
    if not ENGINE_PY.exists():
        pytest.skip(
            "엔진 환경 envs/extract-gpu 없음 — scripts/research/2026-10-23_mineru_setup/setup_env.sh 로 설치한 기계에서만"
        )
    from pmodel_pdf2md import envcheck

    assert envcheck.lock_versions(L.ROOT)["mineru"] == ENGINE_VERSION, (
        "엔진 lock 판이 시험이 보는 판과 다름"
    )
    names = SETS[tier]
    corpus, out, ref, ents = L.make_input(
        tmp_path, names, rows_over={"latin_two_column": {"lang": "en"}}
    )
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref, engine="mineru", engine_version=ENGINE_VERSION, tier=tier),
        corpus=corpus,
        out=out,
        extra_env={L.NO_CACHE_ENV: "1"},
        timeout=3000,
    )
    assert run.rc == 0, str(run)
    rep = O.check_md_docs(run.art, L.TYPES_TOML)
    assert not O.failures(rep), O.failures(rep)
    m = L.manifest(run.art)
    assert (
        m["producer"]["engine"] == "mineru"
        and m["producer"]["engine_versions"]["mineru"] == ENGINE_VERSION
    ), m["producer"]
    meas = L.measures(run.art)
    eng = meas["pdf2md.engine"]
    assert eng["tier"] == tier and eng["ocr_mode"] == "txt", eng
    recs = L.records(run.art)
    total_body = 0
    for n in names:
        r = recs[f"raw:{ents[n]['rel']}"]
        assert r["triage"]["exclude_reason"] is None, (n, r["triage"], r.get("failure"))
        assert r["extractor"] == {
            "tool": "pdf2md",
            "engine": "mineru",
            "engine_version": ENGINE_VERSION,
        }
        assert [x["page"] for x in r["page_map"]] == list(range(1, r["pages_total"] + 1)), (
            "page_idx 가 원본 쪽 번호와 다름"
        )
        e = L.expect()[n]
        sl = L.page_slices(r)
        for page, k in e["pages"]["kept"].items():
            p = int(page)
            out_chars = Counter(L.nonspace(re.sub(r"<!--.*?-->|<[^>]+>", "", sl[p]))) + Counter(
                L.nonspace(
                    "".join(x["text"] for x in r.get("page_parts", []) if x.get("page") == p)
                )
            )
            extra = out_chars - Counter(L.nonspace("".join(k["body"])))
            assert not extra, f"{tier} {n} 쪽 {p}: 텍스트층에 없는 글자 {dict(extra)}"
        total_body += r["quality"]["body_chars"]
        if (
            n == "latin_two_column"
        ):  # 참고: 실엔진의 2단 읽기 순서(계약 S-engine 의 단정 항목은 아님 — 출력만)
            got = L.nonspace(sl[1])
            want = L.nonspace("".join(e["pages"]["kept"]["1"]["body"]))
            print(f"[S-engine {tier}] 라틴 2단 쪽 본문 순서 = 정답: {got == want}")
    unplaced = meas["pdf2md.chars_unplaced"]
    assert unplaced <= 0.01 * max(1, total_body + unplaced), (
        f"블록에 배정되지 않은 글자 {unplaced} / 본문 {total_body}"
    )
    blob = "\n".join(
        f.read_text(encoding="utf-8") for f in sorted((run.art / "logs").rglob("*.json"))
    )
    assert "network_namespace" in blob and re.search(
        r'"network_namespace":\s*"(current|unshare)"', blob
    ), "엔진 이름공간 기록 없음"
    print(
        f"[S-engine {tier}] 본문 {total_body}자, 배정 안 됨 {unplaced}, 걷어냄 {meas['pdf2md.chars_stripped']}, 쪽 부속 {meas['pdf2md.parts']}"
    )
