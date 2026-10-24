"""precheck 의 키 밖 항목(스키마·입력·split_index·권리 등)이 지금 레시피로 통과하는지 — 출력 루트는 없는 임시 경로
(create_output=False 라 아무것도 만들지 않음). 실제 output 에는 손대지 않는다."""
import sys
from pathlib import Path
from pmodel_ingest import cli as C, checks
ROOT = Path("/DATA/police-model"); REC = ROOT / "recipes/police"
OUT = Path(sys.argv[1]) / "no_such_out"
plan = C.plan_from_recipe(REC, None)
print("plan runs", len(plan), [r.get("id") for r, _ in plan])
for run, reg_only in plan:
    p, o = C.params_from_run(REC, run, register_only=reg_only)
    params, fail, info = checks.precheck(p, ROOT / "corpus", OUT, source_review=C.source_review_of(REC, p["source"]),
                                         create_output=False, how_out={})
    print(p["source"], "FAIL" if fail else "pass", [f.line() for f in fail][:3])
print("out created?", OUT.exists())
