# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 개발 도구: 사람용 출력
"""`cross` golden 생성 — **지금 판(병렬화 전, master 1721eee)의 코드**로 합성 세계를 돌려 산출을 JSON 으로 떠 둔다.
사용: PYTHONPATH=<packages/*/src:tools/*/src> python tools/prep/tests/fixtures/make_cross_golden.py <작업 디렉터리> <seed> <clean_shard_docs> <출력 json>
고친 판은 이 golden 과 일꾼 수·작업 조각 크기와 무관하게 같아야 한다(`test_cross_parallel.py`)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cross_synth as S  # noqa: E402

work, seed, shard_docs, dst = (
    Path(sys.argv[1]),
    int(sys.argv[2]),
    int(sys.argv[3]),
    Path(sys.argv[4]),
)
work.mkdir(parents=True)
w = S.build_world(work, seed=seed, clean_shard_docs=shard_docs)
got = S.run_inproc(w, "golden", workers=1)
doc = S.golden_doc(got)
doc["phases"] = {"all": S.phase_dump(w, "all"), "mod3": S.phase_dump(w, "mod3", subset_mod=3)}
dst.write_text(
    json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8"
)
print(dst, len(got["rows"]), "rows")
