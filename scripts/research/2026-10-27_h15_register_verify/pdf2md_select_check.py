"""H15 T8 ③ — pdf2md 보통 방식 입력 고르기(pdf2md.md §1.2·§2.1)를 실제 변환 없이 확인.

pdf2md 코드의 `checks._load_normal`(보통 방식 입력 검사 + 고르기: convert = true ∧ route = pdf2md)을 그대로 부름 —
엔진·GPU·쓰기 없음(읽기만: 입력 manifest·index 샤드·원천 파일 stat). 고른 행 집합이 raw 의 convert = true 행 집합과 같고
convert = false 행이 하나도 안 들어가는지 봄. pdf2md 코드는 고치지 않음(D2-0235).
사용: python3 -I pdf2md_select_check.py <raw 산출물 디렉터리>...
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from pmodel_pdf2md import checks

REPO = Path("/DATA/police-model")


def main(argv: list[str]) -> int:
    ok = True
    for a in argv:
        d = (REPO / a).resolve() if not a.startswith("/") else Path(a)
        man = json.loads((d / "manifest.json").read_text())
        params = SimpleNamespace(raw=SimpleNamespace(path=str(d), content_id=man["content_id"]), is_sample=False)
        ctx = SimpleNamespace(output_dir=REPO / "output", corpus_dir=REPO / "corpus")
        s = checks._load_normal(params, ctx)
        rows, _ = checks.raw_consumer_problems(d, None)
        want = {r["id"] for r in rows if r["triage"].get("convert") is True}
        false_ids = {r["id"] for r in rows if r["triage"].get("convert") is False}
        got = {r["id"] for r in s.rows}
        res = {"artifact": str(d.relative_to(REPO)), "rows_in": s.rows_in, "selected": len(got),
               "rows_not_routed": s.rows_not_routed, "convert_false": len(false_ids),
               "selected_eq_convert_true": got == want, "convert_false_leaked": len(got & false_ids),
               "problems": s.problems}
        ok &= res["selected_eq_convert_true"] and not res["convert_false_leaked"] and not s.problems
        print(json.dumps(res, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
