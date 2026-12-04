# SPDX-License-Identifier: Apache-2.0
"""다섯 평가 몫 근접 지문 차단 `ndb-1` 의 공용 사본(respgen.md §35.13 ③ 「ndb-1 공용 사본(mix 와 같은 원본 — sha)」 · mix.md §54.1).

이 폴더 아래 파일은 mix `tools/mix/src/pmodel_mix/` 의 같은 상대 경로 파일과 **바이트가 같다**(`__init__.py` 둘 — 이 파일과
`nearcopy/__init__.py` — 만 respgen 것). 도구 사이 import 금지(설계 §2.3 규칙 1)라 파일을 옮겨 두고, 상대 import(`.nearcopy`·`.shards`)가
그대로 풀리도록 mix 의 짜임을 옮겼다:
- `ndb.py` — 판정기 `Judge`(pbench `gen.near_human` 그대로 + 몫·꼴 셈 `explain`) · 받는 쪽 인터페이스 `NdbRule`·`ndb_rule` · 꺼내기 `ndb-text-1`(`split_turn`).
- `shards.py` — `ndb.py` 가 import 하는 샤드 읽기(respgen 은 목록 읽기를 `qvleak.load_leak_list` 로 하므로 실행에서 쓰지 않음 — 바이트 그대로 두려고 함께 옮김).
- `nearcopy/` 여섯 — mix 가 pbench 소스에서 지은 사본(정본 = pbench · eval `nearcopy/` 를 다시 베끼지 않음).

받는 자리는 `qvleak.NDB_RULE`. 고정 지문은 `COPY_FILES`(파일별 sha256) — mix 원본이 바뀌면 `toolspec --check`·시험
(tests/test_qverify_ndb.py)이 잡고, 다시 옮기기는 `python -m pmodel_respgen toolspec --sync-copies` 뒤 이 표를 **손으로** 고침(지문을 조용히 따라가지 않음).
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: 저장소 뿌리(개발 시점 대조·옮기기에만 — 실행 중인 도구는 mix 를 읽지 않음)
REPO_ROOT = HERE.parents[4]
ORIGIN_DIR = "tools/mix/src/pmodel_mix"
#: 옮긴 파일(이 폴더 기준 = mix 원본 기준 상대 경로) → sha256(옮긴 때의 mix 원본 바이트)
COPY_FILES: dict[str, str] = {
    "ndb.py": "3f40369807cad0247e2a7aac3b344d5621282bb9d91cff5a4b57a449b84c5a75",  # 판 16 MX-qg(D2-1105·D2-1122) 재동기화 — 옛 1d0d5d2f…703e6
    "shards.py": "21424ff61215ee1cd6301590bdbded0a7f8125afc1f9878bbebc557f9684eca0",
    "nearcopy/norm.py": "209772b9b13a51b70bfcc04993a28ba9ac7753af5b6fe989a8a55ebff2e24e70",
    "nearcopy/mhash.py": "68d9a6fc5343087788c29f2def86c01e311103a41ad7de2fe9696e4ae05cc257",
    "nearcopy/qaunits.py": "f757f231e91e754bb4c7b26d39a063592cd7a50a2a7dbb3372bff6493b837f1d",
    "nearcopy/near.py": "b74501862c2dc20f86f3841dd0a4c73fff0e67ee23872e8153c22b86e6b8364d",
    "nearcopy/final.py": "2e9b9586ffbd13c1db37cee782edfceed74105480780478d22523d1ba0bdef92",
    "nearcopy/gen.py": "f3ff8296928d1b9958b268221d9ace48258b0bb71e85b786a104e41a693472d2",
}


def file_sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def copy_sha256() -> str:
    """사본 묶음 지문 — 「<상대 경로> <sha256>」 줄을 경로 순으로 이은 UTF-8 의 sha256(고정 표 기준)."""
    return hashlib.sha256(
        "\n".join(f"{k} {COPY_FILES[k]}" for k in sorted(COPY_FILES)).encode("utf-8")
    ).hexdigest()


def copies_diff(root: Path = REPO_ROOT) -> list[str]:
    """빈 목록 = 사본 바이트가 고정 표와 같고, (저장소 안이면) mix 원본과도 같음."""
    out = []
    origin = Path(root) / ORIGIN_DIR
    for rel, want in COPY_FILES.items():
        p = HERE / rel
        if not p.is_file() or file_sha256(p) != want:
            out.append(f"_ndb/{rel} 의 sha256 ≠ 고정 표 COPY_FILES — 사본을 손으로 고치지 않음")
        if origin.is_dir():
            o = origin / rel
            if not o.is_file() or file_sha256(o) != want:
                out.append(
                    f"mix 원본 {ORIGIN_DIR}/{rel} 이 고정 표와 다름 — `toolspec --sync-copies` 뒤 COPY_FILES·계약 기록을 고침"
                )
    return out


def sync_copies(root: Path = REPO_ROOT) -> None:
    """mix 원본 바이트를 옮김(고정 표는 고치지 않음 — 바뀌었으면 copies_diff 가 계속 알림)."""
    origin = Path(root) / ORIGIN_DIR
    for rel in COPY_FILES:
        (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin / rel, HERE / rel)
