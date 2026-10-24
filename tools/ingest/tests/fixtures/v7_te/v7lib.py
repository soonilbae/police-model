# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 제품 모듈은 늦게 import
"""ingest 계약 판 7 독립 시험(test-engineer) 공통 — 합성 016 원천(make_synthetic_qa_te)을 `register --params` 로 돌린다.

파라미터는 recipes/police/sources.toml [aihub_mrc016] 의 모양에 §12.3 의 새 키를 얹은 것(값은 가상). 기대값은 계약 문안
(docs/tools/ingest.md §12)과 pmodel_testing.origin_rules(독립 오라클)에서 만든다 — 제품 코드에서 읽지 않는다.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_qa_te_lib as L

MK = L.te_module()
SRC = MK.SOURCE_016
DIR = MK.M016_DIR
REVIEW = {"level": "sampled", "by": "crowd", "coverage": ["가상 검수 단계(표본)"]}


def recipe_use_keys(recipe: Path = G.ROOT / "recipes/police") -> list[str]:
    """recipe.yaml 의 (주석이 아닌) run 이 읽는 `enabled_by: sources.use.<키>` 전부 — 원천이 늘어도 시험을 고치지 않게."""
    import re

    y = (recipe / "recipe.yaml").read_text(encoding="utf-8")
    return re.findall(r"^\s+enabled_by: sources\.use\.(\w+)\s*$", y, re.M)


def use_only(keep: dict[str, str], recipe: Path = G.ROOT / "recipes/police") -> str:
    """config.local.yaml 본문 — keep 에 없는 run 은 모두 false(합성 corpus 에 없는 원천을 찾지 않게)."""
    keys = recipe_use_keys(recipe)
    assert set(keep) <= set(keys), (keep, keys)
    return "sources:\n  use:\n" + "".join(f"    {k}: {keep.get(k, 'false')}\n" for k in keys)


def r4b_module():
    """회차 4b 새 어댑터 다섯의 합성 원천(make_r4b_te.py)."""
    import importlib.util

    sp = importlib.util.spec_from_file_location(
        "make_r4b_te", Path(__file__).parent / "make_r4b_te.py"
    )
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def news_sha_edit(text: str) -> str:
    """sources.toml [aihub_news_mrc] split_index.sha256 을 합성 members.tsv 의 해시로(§12.6 — 해시는 원천 항목에 고정)."""
    import re

    mk = r4b_module()
    sha = hashlib.sha256(mk.news_files()[f"{mk.NEWS}/_intake/members.tsv"]).hexdigest()
    head = re.search(r"^\[aihub_news_mrc\][^\n]*\n", text, re.M)
    m = re.compile(r'(split_index = \{[^\n]*?sha256 = ")([0-9a-f]{64})(")').search(text, head.end())
    assert m, "sources.toml [aihub_news_mrc] split_index 줄 모양이 바뀜"
    return text[: m.start(2)] + sha + text[m.end(2) :]


def params(**over: Any) -> dict:
    """`register --params` 꾸러미. over 는 params 에 덮어씀(None 이면 키를 지움)."""
    p = copy.deepcopy(MK.params("mrc016"))
    p["params"]["origin_method"] = "human"  # sources.toml [aihub_mrc016] 값(D2-0077 ①)
    for k, v in over.items():
        if v is None:
            p["params"].pop(k, None)
        else:
            p["params"][k] = v
    return p


def run(corpus: Path, out: Path, **over: Any):
    return L.run_qa("mrc016", corpus, out, params=params(**over))


def ok(r, what: str = "") -> None:
    assert r.returncode == 0, (
        f"{what} 종료코드 {r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-1500:]}"
    )


def arts(out: Path) -> dict[str, Path]:
    return L.arts(out, "mrc016")


def located(corpus: Path) -> list[tuple[str, int]]:
    """params.inputs 가 찾는 텍스트 원천 파일(상대경로, 크기)."""
    rows = []
    for g in MK.params("mrc016")["params"]["inputs"]:
        for f in sorted(corpus.glob(g)):
            rows.append((f.relative_to(corpus).as_posix(), f.stat().st_size))
    return rows


def measures(art: Path) -> dict:
    return G.measures(art)


def resolved(art: Path) -> dict:
    import ingest_v3_lib as V

    return V.read_resolved(art)[1]


def raw_rows(art: Path) -> list[dict]:
    from pmodel_testing import artifacts as A

    return A.read_index(art)


def write_members(corpus: Path, split_of: dict[str, str], *, extra: str = "") -> tuple[str, str]:
    """`<원천 디렉터리>/_intake/members.tsv`(path·split·subset 열) — (corpus 기준 경로, sha256)."""
    rel = f"{DIR}/_intake/members.tsv"
    p = corpus / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    body = (
        "path\tsplit\tsubset\n"
        + "".join(f"{k}\t{v}\t-\n" for k, v in sorted(split_of.items()))
        + extra
    )
    p.write_bytes(body.encode("utf-8"))
    return rel, hashlib.sha256(p.read_bytes()).hexdigest()


def split_index(rel: str, sha: str) -> dict:
    return {
        "path": rel,
        "sha256": sha,
        "key_column": "path",
        "split_column": "split",
        "subset_column": None,
        "split_map": {"Training": "train", "Validation": "val"},
    }


def postcheck(kind: str, art: Path, corpus: Path, a: dict[str, Path]) -> list[str]:
    """제품 postcheck(정식 진입이 아닌 지금 구현 함수 — 기존 *_te 하네스와 같은 길). 문제 문자열 목록 `<검사 이름>: …`."""
    from pmodel_ingest import checks, qachecks
    from pmodel_ingest.params import RegisterParams

    rp = RegisterParams.model_validate(resolved(art)["params"])
    ph = G.manifest(art).get("params_hash")
    if kind == "qa":
        return list(
            qachecks.postcheck_qa(
                art,
                params=rp,
                corpus=corpus,
                raw_dir=a["raw"],
                text_dir=a.get("text"),
                expected_params_hash=ph,
            )
        )
    if kind == "text":
        return list(
            checks.postcheck_text(
                art, params=rp, corpus=corpus, raw_dir=a["raw"], expected_params_hash=ph
            )
        )
    return list(checks.postcheck_raw(art, params=rp, corpus=corpus, expected_params_hash=ph))


def precheck(raw_params: dict, corpus: Path, out: Path) -> list:
    from pmodel_ingest import checks

    _p, fail, _i = checks.precheck(
        raw_params,
        corpus,
        out,
        create_output=False,
        source_review={
            "source": raw_params["source"],
            "pending_human_decision": False,
            "basis": None,
        },
    )
    return list(fail)


def set_measure(art: Path, key: str, fn) -> None:
    m = G.manifest(art)
    p = art / (m.get("measures") or "measures.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    d[key] = fn(copy.deepcopy(d[key]))
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
