# SPDX-License-Identifier: Apache-2.0
"""SC-00 골든 생성 스크립트 — `uv run python packages/pmodel-testing/tests/fixtures/sc00/gen_golden.py [--write]`.

임시 저장소에서 tiny 레시피를 돌려 키를 떠 stdout 에 낸다(`--write` 면 같은 폴더 expected_keys.json 에 씀).
값이 바뀌는 것이 정상인 경우는 stub 소스·레시피 fixture·키 규칙 판을 일부러 바꾼 때뿐이다 — 그 이유를 커밋 글에 적는다.
"""

import json
import sys
import tempfile
from pathlib import Path

from pmodel_testing import smoke, spine_keys

doc = spine_keys.collect_keys(smoke.make_repo(Path(tempfile.mkdtemp(prefix="sc00_gen_"))))
text = json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
if "--write" in sys.argv:
    (Path(__file__).parent / "expected_keys.json").write_text(text, encoding="utf-8")
    (Path(__file__).parent / "frozen_sources.json").write_text(
        json.dumps(spine_keys.frozen_sources(smoke.PKG.parents[1]), indent=1, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
else:
    sys.stdout.write(text)
