"""CG2 검증 공통 — 산출 읽기(읽기 전용)."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/tools/casegen/src")
from pmodel_casegen._frame import iter_shards  # noqa: E402

O = "/home/knpu/.claude/jobs/e23e1d7f/tmp/cg2/dry/out/casegen/"
P_REC = "casegen-pilot/12f0d672d55c"
P_UNI = "casegen-pilot-units/463a9d58244d"
P_SHT = "casegen-first-look-sheet/b203145075ff"
P_RL = "casegen-rl-tasks/a7c154c788d6"
OUT = Path("/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/work/research/2026-11-21_casegen_cg2/de")


def LD(p, sub):
    return list(iter_shards(Path(O + p + "/" + sub)))


def sk(d, depth=0, maxd=1):
    if isinstance(d, dict) and depth < maxd:
        return {k: sk(v, depth + 1, maxd) for k, v in d.items()}
    if isinstance(d, list):
        return "list[%d]" % len(d)
    if isinstance(d, str):
        return "str(%d)" % len(d)
    return d if not isinstance(d, dict) else "dict"
