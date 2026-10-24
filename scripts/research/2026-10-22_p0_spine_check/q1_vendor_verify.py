"""읽기 전용: vendored 사본 동일성 + 26개 산출물 files[] sha 실제 대조(M.verify_dir — 재사용 직전 검사와 같은 함수)."""
from pathlib import Path
from pmodel_testing.vendor import check_vendored, find_vendored
from pmodel_ingest._vendor import manifest as M
ROOT = Path("/DATA/police-model")
for c in find_vendored(ROOT):
    print("vendor", c.relative_to(ROOT), check_vendored(c, ROOT) or "OK")
bad = 0
for d in sorted((ROOT / "output/ingest").glob("*/*")):
    if (d / "manifest.json").is_file():
        p = M.verify_dir(d); bad += bool(p)
        print("verify", d.relative_to(ROOT), "OK" if not p else p[:3])
print("verify_fail", bad)
