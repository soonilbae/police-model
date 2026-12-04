# SPDX-License-Identifier: Apache-2.0
"""pbench 근접 함수의 공용 사본 — eval `leakprint` 가 열린 개발 묶음 문항의 지문(식별자 eval_ref·접기 전 원 질문 가르기 포함 — §50 ④·§50.1)을 pbench `final` 이 near_index 를 지을 때와 같은 규칙으로 짓는 데 씀
(docs/tools/eval.md §48.2 ①: 「함수는 pbench 함수의 공용 사본 — 봉인 도구는 고치지 않고 읽기만, 사본 sha 대조 시험」).

도구 사이 import 금지(계약 §7)라 함수 소스를 옮겨 둔다. 모듈 이름을 출처 파일과 같게 두어 함수 몸의 별칭(`N.`·`MH.`·`Q.`·`NR.`)이 한 글자도 바뀌지 않게 했다.
정본 = pbench(봉인 도구). 사본이 출처와 다르면 시험 `tests/test_leakprint.py::test_copies_equal_pbench_source` 가 실패한다 — 그때 이 파일들을 손으로 고치지 말고
출처에서 다시 옮긴다(옮긴 이름 목록 = `COPIED`).
"""

from __future__ import annotations

#: 사본 모듈 → (출처 파일 — tools/pbench/src/pmodel_pbench/ 기준, 옮긴 상수·함수 이름)
COPIED: dict[str, tuple[str, tuple[str, ...]]] = {
    "norm": ("norm.py", ("NORM_VERSION", "norm")),
    "mhash": ("mhash.py", ("_FULL", "oph_signature", "band_keys")),
    "qaunits": ("qaunits.py", ("Q_SEP", "OPT_SEP")),
    "near": (
        "near.py",
        (
            "TMPL_RULE",
            "SHINGLE_N",
            "BANDS",
            "ROWS",
            "SLOTS",
            "_DIGITS",
            "sha",
            "material",
            "skip_reason",
            "stem_norm",
            "compose",
            "shingle_hashes",
            "bands_of",
            "exact_key",
        ),
    ),
    "gen": ("gen.py", ("_strip_by_hash",)),
    "final": ("final.py", ("sha", "eval_ref", "item_unit_id", "compare_key")),
    "devsuite": ("devsuite.py", ("CONTEXT_SEP",)),
}
