# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력, 한글 문장
"""S-zeropages·S-encrypt·S-drm 의 파일 단위 사유 — 처리 순서와 무관해야 한다(계약 §2.2.1 ※, §3.1).

pdfium 은 열기에 실패해도 오류 코드를 새로 쓰지 않는 문서가 있다(0쪽·/Count -1 — ㉠ 2026-10-23: 앞 파일이 DRM 이면 5, 암호면 4 가
남음). 그래서 같은 프로세스에서 「오염시키는 파일」(DRM·암호·잘림)을 바로 앞에 연 뒤 대상 파일을 열어, 사유가 처음 연 때와
같은지 본다. 묶음 A 의 내보낸 함수 `pdfbytes.precheck_bytes` → `textlayer.open_document`(계약 §9 표)를 직접 부른다(빠름).
"""

from __future__ import annotations

import itertools
import subprocess
import sys

import pdf2md_te_lib as L
import pytest

TARGETS = [
    "zero_pages",
    "count_negative",
    "truncated",
    "empty_file",
    "html_as_pdf",
    "drm",
    "encrypted_userpw",
    "encrypted_owneronly",
    "dead_encrypt",
    "two_column",
]
POLLUTERS = ["drm", "encrypted_userpw", "truncated", "zero_pages", "count_negative"]


def _codes(d, order):
    """한 프로세스에서 order 대로 열어 {이름: (failure_code, pages_total, encrypted_standard)}."""
    code = (
        "import json, sys\n"
        f"sys.path.insert(0, {str(L.SRC)!r})\n"
        "from pmodel_pdf2md import pdfbytes, textlayer\n"
        "out = []\n"
        "for p in sys.argv[1:]:\n"
        "    v = pdfbytes.precheck_bytes(p)\n"
        "    o = textlayer.open_document(p, v)\n"
        "    out.append([o.failure_code, o.pages_total, o.encrypted_standard])\n"
        "print(json.dumps(out))\n"
    )
    e = L.expect()
    r = subprocess.run(
        [sys.executable, "-c", code, *[str(d / e[n]["file"]) for n in order]],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    import json

    return list(zip(order, [tuple(x) for x in json.loads(r.stdout)], strict=True))


@pytest.fixture(scope="module")
def fx_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("open_order")
    L.MK.write(d)
    return d


def _want(n):
    e = L.expect()[n]
    return e["failure_code"] if e["exclude_reason"] in ("conversion_error", "encrypted") else None


def test_failure_codes_match_contract(fx_dir):
    """처음 여는 때(오염 없음): 계약 §2.2.1 표의 사유."""
    got = {}
    for n in TARGETS:  # 대상마다 새 프로세스 — 앞 파일 오염 없음
        got[n] = _codes(fx_dir, [n])[0][1]
    alt = {n: L.expect()[n].get("failure_code_alt", []) for n in TARGETS}
    bad = {n: g[0] for n, g in got.items() if g[0] != _want(n) and g[0] not in alt[n]}
    assert not bad, f"사유가 계약과 다름(기대 {[(n, _want(n)) for n in bad]}): {bad}"
    assert got["encrypted_owneronly"][2] is True, (
        "빈 사용자 암호로 열린 표준 암호 → encrypted_standard"
    )
    assert got["dead_encrypt"][2] is False, (
        "묻힌 옛 /Encrypt 는 암호가 아님(보안 처리기 판으로 판정)"
    )


def test_failure_codes_independent_of_order(fx_dir):
    """오염시키는 파일 바로 뒤에 열어도, 거꾸로 열어도 사유가 같다(S-zeropages 의 「여러 순서」). 한 프로세스에서 이어 엶."""
    alone = {n: _codes(fx_dir, [n])[0][1] for n in ("zero_pages", "count_negative")}
    seq = list(TARGETS) + TARGETS[::-1]
    for p, t in itertools.product(POLLUTERS, TARGETS):
        if p != t:
            seq += [p, t]
    diffs = []
    got = _codes(fx_dir, seq)
    for i, (n, g) in enumerate(got):
        want = alone.get(n) or (_want(n), *g[1:])
        if g[0] != want[0]:
            prev = got[i - 1][0] if i else "(처음)"
            diffs.append(f"{prev} 뒤의 {n}: {g[0]} (기대 {want[0]})")
    assert not diffs, "처리 순서에 따라 사유가 바뀜(pdfium 오류 코드 잔류):\n" + "\n".join(
        sorted(set(diffs))
    )
