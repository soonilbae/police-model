"""tiny 레시피 임시 저장소에서 run make·evaluate, 산출물 규약을 따로 잰다(smoke 도우미의 판정 함수를 쓰지 않고 직접)."""
import hashlib, json, os, shutil, sys
from pathlib import Path
from pmodel_testing import smoke
base = Path(sys.argv[1]); shutil.rmtree(base / "repo", ignore_errors=True)
root = smoke.make_repo(base)
for st in ("make", "evaluate"):
    r = smoke.pmodel(root, "run", st, "--json")
    print("RUN", st, "rc", r.rc, "codes", r.codes, "next", r.next, "alerts", r.alerts())
    if r.rc: print(r)
r = smoke.pmodel(root, "status", "--json"); print("STATUS rc", r.rc, [(s["stage"], s["state"]) for s in r.doc["result"]["stages"]])
print("netblock.log", (root / "netblock.log").read_text()[:300] if (root / "netblock.log").exists() else "(none)")
