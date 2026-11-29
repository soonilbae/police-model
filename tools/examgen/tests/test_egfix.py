# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장부호
"""EG-fix 자기 시험(docs/tools/examgen.md §20.12 ④ 차례 1 — 지움 금지 `eg.no_delete`, 묶음 판 6) — 구현자 최소 시험. 지어낸 문장만.

계약 시험·음성 대조의 넓힘은 test-engineer 몫 — 여기서는 지움·끼움·바꿈 진리표 · 쓰기 단계 검사 꼴 · 사후 검사(판 6 레코드만) ·
묶음 판 6 이 요청 지문을 바꾸지 않음(checks.yaml 은 검사 쪽 — 판정·생성 호출 열쇠 불변)."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pmodel_examgen import checks as CK
from pmodel_examgen import egchk as C
from pmodel_examgen import egreq as RQ
from pmodel_examgen import egrules as R
from pmodel_examgen import packdata as PK
from pmodel_examgen._vendor.pmodel_gen import GENCORE_VERSION
from pmodel_examgen._vendor.pmodel_gen.pack import load_pack
from pmodel_examgen.params import ExamgenParams

A1 = "피의자 또는 변호인은 검사에게 증거보전을 청구할 수 있으며 검사는 지체 없이 그 결과를 통지하여야 한다."
A2 = "법원사무관등은 공판기일에 출석한 증인의 인적 사항을 조서에 적고 재판장의 확인을 받아야 한다."
A3 = "가정폭력범죄의 처벌에 관한 사건은 가정법원 단독판사가 심판하며 검사는 사건을 송치하여야 한다."
A4 = (
    "음주운전으로 적발된 사람은 1천500만원 이하의 벌금에 처하며 운전면허를 취소할 수 있다고 정한다."
)


def _d(anchor: str, st: str) -> R.Diff:
    d = R.diff(anchor, st)
    assert d.ok, d.why
    return d


@pytest.mark.parametrize(
    ("anchor", "st"),
    [
        (A1, A1.replace(" 또는 변호인", "")),  # 나열 한 몫(또는 …) — 새 쪽 빈 글
        (
            A2,
            A2.replace("법원사무관등은", "법원사무관은"),
        ),  # 「등」 지움(조사에 붙은 꼴 — 최소 구간 「등」 → 빈 글)
        (A1, A1.replace("지체 없이 ", "")),  # 꾸밈말 지움
        (
            A3,
            A3.replace("가정폭력범죄의 처벌에", "폭력의 처벌에"),
        ),  # 새 쪽이 원문 쪽 덩이 가운데의 부분(빈 글 아님)
    ],
)
def test_delete_positive(anchor: str, st: str) -> None:
    d = _d(anchor, st)
    why = R.deletion_only(d)
    assert why is not None and "사실상 참" in why


@pytest.mark.parametrize(
    ("anchor", "st"),
    [
        (A1, A1.replace("검사에게", "사법경찰관에게")),  # 바꿈(주체)
        (A1, A1.replace("청구할 수 있으며", "청구하여야 하며")),  # 바꿈(양태)
        (
            A1,
            A1.replace("피의자 또는 변호인은", "피의자 또는 변호인이나 피해자는"),
        ),  # 끼움(원문 쪽이 새 쪽의 부분) — 검사 밖
        (A2, A2.replace("재판장의", "검사의")),
    ],
)
def test_delete_negative(anchor: str, st: str) -> None:
    assert R.deletion_only(_d(anchor, st)) is None


def test_delete_numeric_span_out_of_check() -> None:
    """D2-0813 ① (b) — 원문 쪽 구간이 수치뿐이면 값 바꿈이라 검사 밖(「1천500만원 → 1천만원」의 최소 구간 「500」 → 빈 글)."""
    d = _d(A4, A4.replace("1천500만원", "1천만원"))
    assert (d.frm, d.to) == ("500", "") and R.deletion_only(d) is None
    assert (
        R.deletion_only(_d(A4, A4.replace("1천500만원 이하의 벌금에", "벌금에"))) is not None
    )  # 수치+말 지움은 걸림
    for s in ("500", "1천500만원", "30일", "2,000", " 3개월 "):
        assert R.EG_NUMERIC_SPAN_V1.match(s), s
    for s in ("등", "또는 변호인", "500명 이상의", "제3조", "부"):
        assert not R.EG_NUMERIC_SPAN_V1.match(s), s


def _ctx(anchor: str) -> SimpleNamespace:
    return SimpleNamespace(unit=SimpleNamespace(text=anchor), state=None)


def test_write_check_shape() -> None:
    chk = C.CHECKS["eg.no_delete"]
    bad = chk(_ctx(A1), SimpleNamespace(text=A1.replace(" 또는 변호인", ""), fields={}), {})
    good = chk(_ctx(A1), SimpleNamespace(text=A1.replace("검사에게", "법원에"), fields={}), {})
    two = chk(
        _ctx(A1),
        SimpleNamespace(
            text="전혀 다른 글로 통째로 바꾼 진술입니다 그러니 보고하여야 한다.", fields={}
        ),
        {},
    )
    assert (bad.passed, good.passed, two.passed) == (False, True, None)
    assert "eg.no_delete" in RQ.FIX  # 고쳐 쓰기 피드백 글이 있음


def test_checks_yaml_pack6() -> None:
    names = [
        c["name"]
        for c in yaml.safe_load((PK.PACK_DIR / "checks.yaml").read_text(encoding="utf-8"))["checks"]
    ]
    assert "eg.no_delete" in names and names.index("eg.no_delete") == names.index("eg.trivial") + 1
    pk = PK.pack()
    assert pk.version == "6" and R.EG_CHECK_RULE == "eg-check-3"


def test_pack6_request_digest_unchanged(tmp_path: Path) -> None:
    """checks.yaml 은 검사 쪽 지문(check_digest)만 바꿈 — 판 5 꼴(그 줄 없음 · version 5)로 되돌린 사본과 요청 지문이 같음 → 생성·판정 호출 열쇠 불변."""
    dst = tmp_path / "pack"
    shutil.copytree(PK.PACK_DIR, dst)
    ck = dst / "checks.yaml"
    ck.write_text(
        "".join(
            x
            for x in ck.read_text(encoding="utf-8").splitlines(keepends=True)
            if "eg.no_delete" not in x
        ),
        encoding="utf-8",
    )
    pj = dst / "pack.yaml"
    pj.write_text(
        pj.read_text(encoding="utf-8").replace('version: "6"', 'version: "5"', 1), encoding="utf-8"
    )
    old = load_pack(dst, engine_version=GENCORE_VERSION, param_names=ExamgenParams.model_fields)
    now = PK.pack()
    assert (
        old.version == "5"
        and old.request_digest == now.request_digest
        and old.check_digest != now.check_digest
    )


def _rec(anchor: str, st: str, version: str) -> dict:
    return {"anchor": {"text": anchor}, "statement": st, "gen": {"pack": {"version": version}}}


def test_postcheck_no_delete_only_pack6() -> None:
    st = A1.replace(" 또는 변호인", "")
    assert CK.no_delete_problem(_rec(A1, st, "6")) is not None
    assert CK.no_delete_problem(_rec(A1, st, "5")) is None  # 옛 판 산출 단독 재검사 — 해당 없음
    assert CK.no_delete_problem(_rec(A1, A1.replace("검사에게", "법원에"), "6")) is None
