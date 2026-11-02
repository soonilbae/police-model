# SPDX-License-Identifier: Apache-2.0
"""가상 값 대체 고정 벡터의 생성 스크립트(독립 오라클) — docs/tools/prep.md §17.3.4 「결정성」·「번호 꼴과 검증 숫자」·「날짜·금액·주소」의 글만 보고 지었다.

★ 제품 코드(pmodel_prep)를 가져오지 않는다. 제품이 같은 값을 내면 계약의 바이트 규칙을 두 손이 같게 읽었다는 뜻이다.
쓰는 법: `python3 make_surrogate_vectors.py` → 기대 출력 JSON 을 표준출력에 / `--write` 면 같은 폴더의 `surrogate_vectors.json` 에 쓴다.
시험(test_prep_v2_te.py)은 JSON 파일(커밋된 기대 출력)과 제품 출력을 견주고, 이 스크립트를 다시 돌려 JSON 과 같은지도 본다.

고정 설정(FROZEN_*)과 고정 대응표(frozen_tables/)는 저장소의 설정·대응표와 따로 둔다 — 설정이 바뀌어도 이 벡터는 흔들리지 않는다.
"""

# ruff: noqa: N806
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 0

#: 고정 설정 — 꼴 문자열은 §17.3.4 의 닫힌 자리 표시만 쓴다. 저장소 설정 `clean.hygiene.mask_surrogate` 와 같은 모양.
FROZEN_MASK_SURROGATE = {
    "seed": SEED,
    "same_value": "title_key",
    "synthetic": {
        "NAME": {"list": "surrogate_names", "josa_match": True, "drop_hanja_paren": True},
        "PHONE": {
            "mobile": {"patterns": ["010-{n4}-{d4}"]},
            "landline": {
                "patterns": ["{area}-{n3}-{d4}", "{area}-{n4}-{d4}"],
                "area_codes": ["02", "031", "032", "033"],
            },
        },
        "DATE": {
            "mode": "doc_base_date",
            "range": ["2010-01-01", "2023-12-31"],
            "step_days": [0, 30],
            "format": "{month}월 {day}일",
            "birth_range": ["1950-01-01", "2005-12-31"],
            "birth_format": "{birth}",
        },
        "ADDRESS": {
            "region": "surrogate_regions",
            "email": "{a5}@example.com",
            "url": "https://example.com/{a5}",
        },
        "CHARGE": {"forms": ["{won}원", "{man}만 원"], "n_range": [1000, 300000], "n_step": 100},
        "PASSWORD": {"patterns": ["{d4}", "{d6}"], "context_digits": True},
        "NUMBER": {
            "plain": {"patterns": ["{d4}"]},
            "card": {"patterns": ["{n4}-{d4}-{d4}-{d3}{c}"], "check": "luhn"},
            "account": {
                "patterns": [
                    "{d6}-{d2}-{d6}",
                    "{d3}-{d3}-{d6}",
                    "{d4}-{d3}-{d6}",
                    "{d3}-{d6}-{d5}",
                    "{d3}-{d4}-{d4}-{d2}",
                    "{d3}-{d6}-{d2}-{d3}",
                ]
            },
            "resreg": {"patterns": ["{birth}-{sex}{d5}{c}"], "check": "resreg"},
        },
        "UNK": "delete",
    },
    "court": {
        "NAME": "{surname}○○",
        "PHONE": "(전화번호 생략)",
        "ADDRESS": "(주소 생략)",
        "NUMBER": {
            "plain": "(번호 생략)",
            "card": "(카드번호 생략)",
            "account": "(계좌번호 생략)",
            "resreg": "(주민등록번호 생략)",
        },
        "DATE": {"date": "synthetic", "birth": "○○년생"},
        "CHARGE": "synthetic",
        "PASSWORD": "synthetic",
        "UNK": "delete",
    },
}

SURNAMES = [("김", 3), ("이", 2), ("박", 1)]
GIVENS = ["민준", "서연", "지후", "하윤", "도현", "서아", "예린", "수빈"]
REGIONS = ["서울특별시 종로구", "부산광역시 해운대구", "대전광역시 서구"]
AREA = FROZEN_MASK_SURROGATE["synthetic"]["PHONE"]["landline"]["area_codes"]


# ───────────────────────── §17.3.4 「결정성」 ─────────────────────────


class Stream:
    """열쇠 k 의 바이트열 = sha256("surr-2" ‖ 0x00 ‖ seed ‖ 0x00 ‖ 원천 ‖ 0x00 ‖ 문서 id ‖ 0x00 ‖ k ‖ 0x00 ‖ i) 를 i = 0, 1, … 이어 붙인 것."""

    def __init__(self, source: str, doc_id: str, k: str, seed: int = SEED) -> None:
        self.parts = ["surr-2", str(seed), source, doc_id, k]
        self.buf = b""
        self.pos = 0
        self.i = 0

    def take(self, n: int) -> bytes:
        while len(self.buf) < self.pos + n:
            msg = b"\x00".join(p.encode("utf-8") for p in [*self.parts, str(self.i)])
            self.buf += hashlib.sha256(msg).digest()
            self.i += 1
        out = self.buf[self.pos : self.pos + n]
        self.pos += n
        return out

    def b(self) -> int:  # 1 바이트
        return self.take(1)[0]

    def q(self) -> int:  # 8 바이트 빅 엔디언 정수
        return int.from_bytes(self.take(8), "big")


def weighted(s: Stream, items: list[tuple[str, int]]) -> str:
    """가중 목록: 다음 8바이트 mod 가중치 합 → 누적 가중치 위에서 고름."""
    r = s.q() % sum(w for _v, w in items)
    for v, w in items:
        if r < w:
            return v
        r -= w
    raise AssertionError


# ───────────────────────── 검증 숫자(§17.3.4 「검증 숫자가 있는 번호와 그 규칙」) ─────────────────────────


def luhn_digit(payload: str) -> int:
    """ISO/IEC 7812-1 Luhn mod 10: payload 의 오른쪽 끝부터 한 자리 걸러 두 배(9 넘으면 9 빼기)해 더한 합 S 에 대해 (10 − S mod 10) mod 10."""
    s = 0
    for idx, ch in enumerate(reversed(payload)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        s += d
    return (10 - s % 10) % 10


def resreg_digit(first12: str) -> int:
    """앞 열두 자리에 가중치 2,3,4,5,6,7,8,9,2,3,4,5 를 곱해 더한 S → (11 − S mod 11) mod 10."""
    w = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
    s = sum(int(c) * k for c, k in zip(first12, w, strict=True))
    return (11 - s % 11) % 10


assert luhn_digit("7992739871") == 3  # 널리 알려진 Luhn 예(위키백과 Luhn algorithm)
assert luhn_digit("411111111111111") == 1  # 시험 카드 4111 1111 1111 1111


# ───────────────────────── 꼴 채우기 ─────────────────────────


def render(pattern: str, s: Stream, ctx: dict | None = None) -> str:
    """꼴 문자열의 자리 표시를 왼쪽부터 채운다 — 바이트는 s 에서 차례로. 검증 숫자·생년월일은 ctx 에 중간값을 남긴다."""
    ctx = ctx if ctx is not None else {}
    out = ""
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch != "{":
            out += ch
            i += 1
            continue
        j = pattern.index("}", i)
        name = pattern[i + 1 : j]
        i = j + 1
        if name[0] == "d" and name[1:].isdigit():
            out += "".join(str(s.b() % 10) for _ in range(int(name[1:])))
        elif name[0] == "n" and name[1:].isdigit():
            n = int(name[1:])
            out += str(2 + s.b() % 8) + "".join(str(s.b() % 10) for _ in range(n - 1))
        elif name[0] == "a" and name[1:].isdigit():
            out += "".join(chr(ord("a") + s.b() % 26) for _ in range(int(name[1:])))
        elif name == "area":
            out += AREA[s.q() % len(AREA)]
        elif name == "birth":
            lo = dt.date.fromisoformat(FROZEN_MASK_SURROGATE["synthetic"]["DATE"]["birth_range"][0])
            hi = dt.date.fromisoformat(FROZEN_MASK_SURROGATE["synthetic"]["DATE"]["birth_range"][1])
            d = lo + dt.timedelta(days=s.q() % ((hi - lo).days + 1))
            ctx["year"] = d.year
            out += f"{d.year % 100:02d}{d.month:02d}{d.day:02d}"
        elif name == "sex":
            bit = s.b() % 2
            out += str((1 if ctx["year"] < 2000 else 3) + bit)
        elif name == "c":
            digits = "".join(c for c in out if c.isdigit())
            k = luhn_digit(digits) if ctx.get("check") == "luhn" else resreg_digit(digits)
            out += str((k + 1 + (s.b() % 9)) % 10)  # (k + 1 + (b mod 9)) mod 10
        elif name == "surname":
            out += weighted(s, SURNAMES)
        else:
            raise AssertionError(name)
    return out


def won_text(s: Stream) -> str:
    cfg = FROZEN_MASK_SURROGATE["synthetic"]["CHARGE"]
    lo, hi = cfg["n_range"]
    k = s.q() % ((hi - lo) // cfg["n_step"] + 1)
    return f"{lo + k * cfg['n_step']:,}"


def man_text(s: Stream) -> str:
    lo, hi = FROZEN_MASK_SURROGATE["synthetic"]["CHARGE"]["n_range"]
    a = -(-lo // 10000)
    b = hi // 10000
    return str(s.q() % (b - a + 1) + a)


def charge(source: str, doc_id: str, tag: str) -> tuple[str, str]:
    """금액: 먼저 8바이트로 forms 가운데 하나(꼴 사이 균등) → {won} 이면 8바이트 → 금액, {man} 이면 8바이트 → 만 단위 수."""
    s = Stream(source, doc_id, f"CHARGE/:{tag}")
    forms = FROZEN_MASK_SURROGATE["synthetic"]["CHARGE"]["forms"]
    form = forms[s.q() % len(forms)]
    return form, form.replace("{won}", won_text(s) if "{won}" in form else "").replace(
        "{man}", man_text(s) if "{man}" in form else ""
    )


# ───────────────────────── 한 문서의 날짜(§17.3.4 「날짜 기준일」) ─────────────────────────


def doc_dates(source: str, doc_id: str, n: int) -> list[dt.date]:
    cfg = FROZEN_MASK_SURROGATE["synthetic"]["DATE"]
    lo = dt.date.fromisoformat(cfg["range"][0])
    hi = dt.date.fromisoformat(cfg["range"][1])
    base = lo + dt.timedelta(days=Stream(source, doc_id, "DATE").q() % ((hi - lo).days + 1))
    out = [base]
    smin, smax = cfg["step_days"]
    for i in range(2, n + 1):
        step = Stream(source, doc_id, f"DATE#{i}").q() % (smax - smin + 1) + smin
        out.append(out[-1] + dt.timedelta(days=step))
    return out


# ───────────────────────── 종류별 값 ─────────────────────────


def value_of(source: str, doc_id: str, tag: str, kind: str, form: str) -> str:
    """'나머지' 종류: 열쇠 = <종류>/<꼴>:<원천 표지 이름> (꼴이 없으면 비워 둔 채 `종류/:표지`)."""
    s = Stream(source, doc_id, f"{kind}/{form}:{tag}")
    syn = FROZEN_MASK_SURROGATE["synthetic"]
    if kind == "PHONE":
        pats = syn["PHONE"][form]["patterns"]
        pat = (
            pats[s.q() % len(pats)] if len(pats) > 1 else pats[0]
        )  # 꼴이 하나뿐이면 꼴 고르기에 바이트를 쓰지 않음
        return render(pat, s)
    if kind == "NUMBER":
        cfg = syn["NUMBER"][form]
        pats = cfg["patterns"]
        pat = pats[s.q() % len(pats)] if len(pats) > 1 else pats[0]
        return render(pat, s, {"check": cfg.get("check")})
    if kind == "DATE" and form == "birth":
        return render(syn["DATE"]["birth_format"], s)
    if kind == "ADDRESS":
        if form == "region":
            return REGIONS[s.q() % len(REGIONS)]
        return render(syn["ADDRESS"][form], s)
    if kind == "CHARGE":
        return charge(source, doc_id, tag)[1]
    if kind == "PASSWORD":
        pats = syn["PASSWORD"]["patterns"]
        return render(pats[s.q() % len(pats)], s)
    raise AssertionError(kind)


def name_with_josa(source: str, doc_id: str, key: str, need: str) -> str:
    """조사 맞춤: 받침이 맞는 후보(목록 순서 그대로)에서만 — 성을 먼저 고르고, 거른 이름 목록 길이로 다음 8바이트 mod."""
    s = Stream(source, doc_id, key)
    sur = weighted(s, SURNAMES)
    ok = [g for g in GIVENS if _batchim(g[-1]) == need]
    return sur + ok[s.q() % len(ok)]


def name_value(source: str, doc_id: str, key: str) -> str:
    s = Stream(source, doc_id, key)
    return weighted(s, SURNAMES) + GIVENS[s.q() % len(GIVENS)]


# ───────────────────────── 사례 ─────────────────────────


def build_cases() -> list[dict]:
    cases: list[dict] = []

    def add(name: str, doc_id: str, text: str, expected: str, **extra) -> None:
        cases.append(
            {
                "name": name,
                "source": "synth",
                "doc_id": doc_id,
                "text": text,
                "expected": expected,
                **extra,
            }
        )

    S = "synth"
    # 이름 — 호칭 열쇠(뒤쪽 호칭 > 앞쪽 호칭, 호칭이 없으면 순번)
    a = name_value(S, "d1", "NAME@고객님")
    b = name_value(S, "d1", "NAME@상담사")
    c = name_value(S, "d1", "NAME#3")
    add(
        "name_title_key",
        "d1",
        "<NAME> 고객님, 상담사 <NAME>, 그리고 <NAME>, 다시 <NAME> 고객님.",
        f"{a} 고객님, 상담사 {b}, 그리고 {c}, 다시 {a} 고객님.",
        values=[a, b, c, a],  # 바꾼 자리(속성 surrogate)가 이 글을 이 순서로 덮어야 함
    )
    add("name_other_doc", "d2", "<NAME> 고객님", f"{name_value(S, 'd2', 'NAME@고객님')} 고객님")
    # 이름 — 호칭 없는 둘은 순번 열쇠
    add(
        "name_ordinal",
        "d1",
        "<NAME>와 <NAME>는",
        None,  # josa 가 걸려 받침 조건이 있어 아래에서 채움
    )
    add(
        "josa_has",
        "d1",
        "<NAME>이요 맞습니다",
        f"{name_with_josa(S, 'd1', 'NAME#1', 'has')}이요 맞습니다",
    )
    add(
        "josa_none",
        "d1",
        "<NAME>요 맞습니다",
        f"{name_with_josa(S, 'd1', 'NAME#1', 'none')}요 맞습니다",
    )
    add("hanja_paren", "d1", "<NAME>(李舜臣)님", f"{name_value(S, 'd1', 'NAME#1')}님")
    # 전화
    add("mobile", "d1", "<MOBILE_NUMBER>", value_of(S, "d1", "MOBILE_NUMBER", "PHONE", "mobile"))
    add("landline_fax", "d1", "<FAX_NUMBER>", value_of(S, "d1", "FAX_NUMBER", "PHONE", "landline"))
    add(
        "landline_phone_same_doc_differs",
        "d1",
        "<PHONE_NUMBER> / <FAX_NUMBER> / <PHONE_NUMBER>",
        " / ".join(
            [
                value_of(S, "d1", "PHONE_NUMBER", "PHONE", "landline"),
                value_of(S, "d1", "FAX_NUMBER", "PHONE", "landline"),
                value_of(S, "d1", "PHONE_NUMBER", "PHONE", "landline"),
            ]
        ),
    )
    # 카드·주민번호류·계좌·번호
    for d in ("d1", "d2", "d3"):
        add(
            f"card_{d}",
            d,
            "<CARD_NUMBER>",
            value_of(S, d, "CARD_NUMBER", "NUMBER", "card"),
            check="luhn",
        )
        add(
            f"resreg_{d}",
            d,
            "<RESREG_NUMBER>",
            value_of(S, d, "RESREG_NUMBER", "NUMBER", "resreg"),
            check="resreg",
        )
    add("account", "d1", "<BANK_ACCOUNT>", value_of(S, "d1", "BANK_ACCOUNT", "NUMBER", "account"))
    add("plain_number", "d1", "<NUMBER>", value_of(S, "d1", "NUMBER", "NUMBER", "plain"))
    add("birth", "d1", "<BIRTH_NUMBER>", value_of(S, "d1", "BIRTH_NUMBER", "DATE", "birth"))
    # 날짜 — 기준일과 간격
    ds = doc_dates(S, "d1", 3)
    add(
        "dates_three",
        "d1",
        "<DATE> 접수, <DATE> 회신, <DATE> 완료",
        f"{ds[0].month}월 {ds[0].day}일 접수, {ds[1].month}월 {ds[1].day}일 회신, {ds[2].month}월 {ds[2].day}일 완료",
        dates=[d.isoformat() for d in ds],
    )
    ds2 = doc_dates(S, "d2", 2)
    add(
        "dates_other_doc",
        "d2",
        "<DATE> / <DATE>",
        f"{ds2[0].month}월 {ds2[0].day}일 / {ds2[1].month}월 {ds2[1].day}일",
        dates=[d.isoformat() for d in ds2],
    )
    # 금액 — {won} 꼴과 {man} 꼴이 모두 나오도록 문서 id 를 여럿
    seen_forms = set()
    for i in range(1, 13):
        d = f"c{i}"
        form, val = charge(S, d, "CHARGE")
        seen_forms.add(form)
        add(f"charge_{d}", d, "<CHARGE>", val, form=form)
    assert seen_forms == {"{won}원", "{man}만 원"}, seen_forms
    # 주소
    add("email", "d1", "<EMAIL_ADDRESS>", value_of(S, "d1", "EMAIL_ADDRESS", "ADDRESS", "email"))
    add("url", "d1", "<CONNECTION_URL>", value_of(S, "d1", "CONNECTION_URL", "ADDRESS", "url"))
    add("region", "d1", "<ADDRESS>", value_of(S, "d1", "ADDRESS", "ADDRESS", "region"))
    # 비밀번호 — 원천이 자리 수를 적어 두면 그 수(패턴 고르기에 바이트를 쓰지 않고 숫자만), 아니면 패턴 중 하나
    pw_ctx = Stream(S, "d1", "PASSWORD/:PASSWORD")
    add(
        "password_ctx4",
        "d1",
        "비밀번호 네 자리 <PASSWORD>",
        "비밀번호 네 자리 " + "".join(str(pw_ctx.b() % 10) for _ in range(4)),
    )
    add(
        "password_default",
        "d1",
        "비밀번호 <PASSWORD>",
        "비밀번호 " + value_of(S, "d1", "PASSWORD", "PASSWORD", ""),
    )
    # 지움
    add("delete_tag", "d1", "앞 <DEL_TAG> 뒤", "앞 뒤")  # 공백 두 칸 → 위생 11 이 한 칸으로
    # 법원식 — 성은 목록에서(가중), 문서 안 같은 규칙, 전화 등은 고정 글
    cs = Stream(S, "d1", "NAME#1")
    sur = weighted(cs, SURNAMES)
    add("court_name", "d1", "<NAME> 피고", f"{sur}○○ 피고", style="court")
    add("court_josa_unchanged", "d1", "<NAME>은 피고", f"{sur}○○은 피고", style="court")
    add(
        "court_phone_address",
        "d1",
        "<MOBILE_NUMBER> <ADDRESS>",
        "(전화번호 생략) (주소 생략)",
        style="court",
    )
    add("court_birth", "d1", "<BIRTH_NUMBER>", "○○년생", style="court")
    add("court_date_is_synthetic", "d1", "<DATE>", f"{ds[0].month}월 {ds[0].day}일", style="court")
    return cases


def finalize(cases: list[dict]) -> list[dict]:
    """josa 가 걸리는 사례는 받침 조건으로 후보를 거른 뒤 고름 — 계약 「조사 맞춤」: 받침이 맞는 후보에서만 고름(필요한 사례만 여기서 계산)."""
    S = "synth"
    for c in cases:
        if c["name"] == "name_ordinal":
            # 「<NAME>와」 → 받침 없는 이름, 「<NAME>는」 → 받침 없는 이름. 호칭이 없어 열쇠 NAME#1·NAME#2.
            c["expected"] = (
                f"{name_with_josa(S, 'd1', 'NAME#1', 'none')}와 {name_with_josa(S, 'd1', 'NAME#2', 'none')}는"
            )
    return cases


def _batchim(ch: str) -> str:
    return "none" if (ord(ch) - 0xAC00) % 28 == 0 else "has"


def main(argv: list[str]) -> int:
    cases = finalize(build_cases())
    # 검증 숫자가 일부러 틀렸는지 자체 점검
    for c in cases:
        digits = "".join(ch for ch in c["expected"] if ch.isdigit())
        if c.get("check") == "luhn":
            assert luhn_digit(digits[:-1]) != int(digits[-1]), c
        if c.get("check") == "resreg":
            assert resreg_digit(digits[:12]) != int(digits[12]), c
    body = json.dumps({"seed": SEED, "cases": cases}, ensure_ascii=False, indent=1, sort_keys=True)
    if "--write" in argv:
        (HERE / "surrogate_vectors.json").write_text(body + "\n", encoding="utf-8")
    else:
        sys.stdout.write(body + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
