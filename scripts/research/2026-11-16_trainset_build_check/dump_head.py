"""검증용: ts_real.py 와 같은 준비 후 후보마다 (과제·id·최종 사유·근접 how·질문·정답)을 jsonl 로. 읽기만.
인자: <src law|precedent> <out.jsonl>"""
import json, os, sys, time
from collections import Counter
from pathlib import Path

W = "/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/tools/trainset"
sys.path.insert(0, W + "/src")
sys.path.insert(0, W + "/tests")
import trainset_testlib as L
from pmodel_trainset import build as BL
from pmodel_trainset import checks as C
from pmodel_trainset import doctasks as D
from pmodel_trainset._vendor import manifest as M

REAL = Path("/DATA/police-model/output")
root = Path("/tmp/ts-real")
out = root / "output"
src = "law"
links = {
    "law-clean": "prep/law-clean/5d7fc3014a2d",
    "precedent-clean": "prep/precedent-clean/202ba460530d",
    "clean-marks": "prep/clean-marks/9cb2b5758314",
    "reg": "pbench/id-registry-study-v0/8b1408a33847",
    "regf": "pbench/id-registry-v01/a2c512702d56",
    "bl": "pbench/blocklist-v01/c071258a33a6",
    "ni": "pbench/near-index-v01/7c231ef9215f",
}
refs = {}
for k, rel in links.items():
    dst = out / rel
    m = M.read_manifest(dst)
    refs[k] = {"ref": f"art://{k}", "content_id": m["content_id"], "path": "<output>/" + rel}
vb = sorted((out / "trainset/trainset-verifiers").glob("*/manifest.json"))[0].parent
vm = M.read_manifest(vb)
vref = {"ref": "art://v", "content_id": vm["content_id"], "path": "<output>/" + vb.relative_to(out).as_posix()}
tasks = {"law": ["article_number", "article_cloze"], "precedent": ["holding_to_summary", "holding_polarity", "reference_articles"]}[src]
p = L.build_params(
    {"clean": refs[f"{src}-clean"], "marks": refs["clean-marks"], "registry": refs["reg"], "registry_final": refs["regf"],
     "blocklist": refs["bl"], "near_index": refs["ni"], "verifiers": vref},
    tasks, limit=None,
    near_dup={"exact_max_chars": 20, "jaccard_from_chars": 60, "jaccard": 0.8, "short_min_words": 3,
              "answer_token_vocab": ["O", "X", "예", "아니오", "갑", "을", "병", "정", "가", "나", "다", "라"]},
)
pp = C.BuildParams.model_validate(p)
ctx = C.build_ctx(pp, out)
