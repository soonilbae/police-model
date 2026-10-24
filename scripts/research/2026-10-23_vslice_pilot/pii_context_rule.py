# SPDX-License-Identifier: Apache-2.0
"""tool-builder 이식 후보(순수 함수) — prep PII 규칙 pii-1 의 차량 번호·계좌 꼴에 「문맥 낱말」 조건을 더함.
실측(2026-10-23 파일럿 limit 2000, work/research/2026-10-23_vslice_pilot/pii_l2000.json): 차량 번호 30건·계좌 397건이
표본에서 모두 거짓 양성(「소외 19가 1994.」·「내규 제129호2013.」·공보 「공519호8563」·특허 출원번호·좌표·날짜·서식 자리표시).
문맥 낱말 목록·창 길이는 값(config 후보 clean.pii_context — 사람 변수 아님, 세부 구현값).
사용(자기 시험): .venv/bin/python -I pii_context_rule.py work/research/2026-10-23_vslice_pilot/pii_l2000.json
"""
import json
import re
import sys

VEHICLE_CUES = ("차량", "자동차", "승용차", "화물차", "승합차", "버스", "택시", "오토바이", "이륜", "번호판", "차번", "운전")
ACCOUNT_CUES = ("계좌", "통장", "은행", "예금", "입금", "송금", "이체", "농협", "신협", "우체국", "금고")
WINDOW = 30


def has_cue(text: str, start: int, end: int, cues: tuple[str, ...], window: int = WINDOW) -> bool:
    """가린 후보 [start, end) 앞 window 글자·뒤 10글자 안에 문맥 낱말이 하나라도 있나."""
    ctx = text[max(0, start - window):start] + text[end:end + 10]
    return any(c in ctx for c in cues)


def vehicle_plate_ok(text: str, start: int, end: int) -> bool:
    """pii-1 의 vehicle_plate 꼴이 걸린 자리를 실제로 가릴지. 날짜 꼬리(뒤가 「.」+숫자·「년」)·「제/공」 접두는 거부."""
    after = text[end:end + 3]
    before = text[max(0, start - 1):start]
    if re.match(r"\s*[.년]", after) or before in ("제", "공"):
        return False
    return has_cue(text, start, end, VEHICLE_CUES)


def account_ok(text: str, start: int, end: int) -> bool:
    """pii-1 의 account 꼴: 자리표시(0 만)는 거부, 문맥 낱말이 있어야 가림."""
    if set(re.sub(r"\D", "", text[start:end])) <= {"0"}:
        return False
    return has_cue(text, start, end, ACCOUNT_CUES)


if __name__ == "__main__":
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    for src, cats in data.items():
        for cat, fn in (("vehicle_plate", vehicle_plate_ok), ("account", account_ok)):
            kept = tot = 0
            for s in cats.get(cat, {}).get("sample", []):
                if not s.get("old") or not s.get("ctx"):
                    continue
                i = s["ctx"].find(s["old"])
                tot += 1
                kept += fn(s["ctx"], i, i + len(s["old"]))
            if tot:
                print(f"{src} {cat}: 표본 {tot} 중 여전히 가림 {kept}")
