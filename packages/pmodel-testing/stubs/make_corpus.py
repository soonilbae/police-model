# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 명령 줄 출력
"""tiny 합성 원천 생성기 — 한글·한자·전각 구두점·이모지(아스트랄 평면) 줄. 원천 발췌 없음(지어낸 문장).

python make_corpus.py <corpus_dir>      # <corpus_dir>/tiny/{a,b,c}.txt
"""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

LINES = {
    "a": ["가나다 첫째 줄입니다", "漢字 섞인 둘째 줄", "전각，구두점。셋째", "이모지😀 넷째 줄"],
    "b": ["바다 위의 구름", "山川 草木 이야기", "물음표？ 느낌표！", "🎉축하 문장 하나"],
    "c": ["하늘 아래 들판", "日月 운행 기록", "괄호（전각） 표기", "별🌟 반짝이는 밤"],
}


def make(corpus_dir: Path) -> list[Path]:
    d = Path(corpus_dir) / "tiny"
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for stem, lines in LINES.items():
        p = d / f"{stem}.txt"
        p.write_text(
            "".join(unicodedata.normalize("NFC", x) + "\n" for x in lines), encoding="utf-8"
        )
        out.append(p)
    return out


if __name__ == "__main__":
    for p in make(Path(sys.argv[1])):
        print(p)
