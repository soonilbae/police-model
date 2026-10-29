# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, PLC0415 — 생성기 출력, 늦은 import
"""T6 기대 출력 생성기(test-engineer, H15 — docs/tools/ingest.md §13.9 T6·§13.7 ③).

계약 판 7 코드(커밋 REV 의 tools/ingest/src — `git archive` 로 임시 디렉터리에 꺼냄, 작업 트리는 건드리지 않음)로
옛 원천 10개(§13.7 ③ — 법령·판례·행정규칙 + QA 7: aihub_115·aihub_mrc016·aihub_criminal·aihub_admin·aihub_019·
aihub_trustbench·aihub_news_mrc)의 합성 corpus(fixtures/make_synthetic.py·make_synthetic_qa_te.py·v7_te/make_r4b_te.py —
test_recipe_all_enabled_sources_e2e 와 같은 조립)를 같은 레시피 사본(news split_index 해시만 합성 값)으로 등록해, 레코드 샤드(index/·documents/·records/)의
sha256 과 resolved_config 본문을 expected_v7_shards.json 에 적는다. 시험(test_ingest_h15_te.py T6)은 판 8 코드로 같은
corpus 를 돌려 샤드 바이트가 이 값과 같고 resolved_config 의 차이가 §13.7 ③ 이 허용한 것뿐인지 본다.

실행: uv run --offline python tools/ingest/tests/fixtures/h15/gen_v7_shards.py [--src <판 7 src 디렉터리>]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[1]
ROOT = TESTS.parents[2]
#: 계약 판 7 의 마지막 커밋(2026-10-24 첫 체크포인트 — ingest src 는 판 7). 바꾸면 기대 출력을 다시 만든다.
REV = "0789c30"
OUT = HERE / "expected_v7_shards.json"
SHARD_DIRS = ("index", "documents", "records")
SOURCES = (
    "law",
    "precedent",
    "admrul",
    "aihub_115",
    "aihub_mrc016",
    "aihub_criminal",
    "aihub_admin",
    "aihub_019",
    "aihub_trustbench",
    "aihub_news_mrc",
)

for p in (TESTS, ROOT / "packages/pmodel-testing/src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def export_src(rev: str, dst: Path) -> Path:
    """`git archive <rev> tools/ingest/src` 를 dst 아래에 풂 → <dst>/tools/ingest/src (소스 digest 의 상대경로가 저장소와 같게)."""
    data = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=tar", rev, "tools/ingest/src"],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        tf.extractall(dst, filter="data")
    return dst / "tools/ingest/src"


def shard_digests(art: Path) -> dict[str, str]:
    out = {}
    for d in SHARD_DIRS:
        for f in sorted((art / d).glob("*")) if (art / d).is_dir() else []:
            out[f"{d}/{f.name}"] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def snapshot(out_root: Path) -> dict[str, dict]:
    import ingest_golden_lib as G
    import ingest_v3_lib as V

    res = {}
    for name, arts in sorted(G.find_artifacts(out_root).items()):
        assert len(arts) == 1, (name, arts)
        art = arts[0]
        res[name] = {"shards": shard_digests(art), "resolved_config": V.read_resolved(art)[1]}
    return res


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_corpus(dst: Path) -> Path:
    """세 원천 합성 + QA 합성(115·016 — sources.toml location 자리에) + 회차 4b 합성 다섯."""
    import shutil

    import ingest_golden_lib as G

    corpus = _load("make_synthetic", TESTS / "fixtures/make_synthetic.py").build(dst)
    qa = _load("make_synthetic_qa_te", TESTS / "fixtures/make_synthetic_qa_te.py")
    qa_tmp = qa.build(dst.parent / (dst.name + "_qa_src"), "main")
    st = G.sources_toml()
    for key, sub in (("aihub_115", qa.P115_DIR), ("aihub_mrc016", qa.M016_DIR)):
        shutil.copytree(qa_tmp / sub, corpus / st[key]["location"][0].rsplit("/", 1)[0])
    _v7lib().r4b_module().build(corpus)
    return corpus


def _v7lib():
    return _load("v7lib", TESTS / "fixtures/v7_te/v7lib.py")


def recipe(dst: Path) -> Path:
    """저장소 레시피 사본 — sources.toml 의 aihub_news_mrc split_index.sha256 만 합성 members.tsv 해시로."""
    import ingest_v3_lib as V3

    return V3.copy_recipe(dst, sources_edit=_v7lib().news_sha_edit)


def register(corpus: Path, base: Path, src: Path | None = None):
    import ingest_golden_lib as G

    args = tuple(x for k in SOURCES for x in ("--source", k))
    return G.run_register(
        corpus, base / "out", base / "work", recipe=recipe(base / "recipe"), extra=args, src=src
    )


def run(src: Path, base: Path) -> dict[str, dict]:
    corpus = build_corpus(base / "corpus")
    r = register(corpus, base, src=src)
    if r.returncode != 0:
        raise SystemExit(f"판 7 등록 실패 {r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return snapshot(base / "out")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=None, help="판 7 src(없으면 git archive REV)")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        src = a.src or export_src(REV, base / "repo")
        snap = run(src, base / "run")
    doc = {"rev": REV, "sources": list(SOURCES), "artifacts": snap}
    OUT.write_text(
        json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"썼음 {OUT} — 산출물 {len(snap)}개: {sorted(snap)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
