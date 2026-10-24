import sys
from pathlib import Path
from pmodel_testing import smoke
base = Path(sys.argv[1]); a = base / "repo"
b = smoke.make_repo(base, name="repo2")
for st in ("make", "evaluate"): print(st, smoke.pmodel(b, "run", st, "--json").rc)
print("differs", smoke.differs(smoke.artifacts(a), smoke.artifacts(b)), len(smoke.artifacts(b)))
r = smoke.pmodel(a, "run", "make", "--json"); print("rerun make rc", r.rc, "trace stub-a", smoke.trace_count(a, "stub-a"))
