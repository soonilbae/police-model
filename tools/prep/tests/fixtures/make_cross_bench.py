# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, S311, T201 — 개발 도구: 늦은 import · 결정적 가짜 글을 위한 random · 사람용 출력
"""`cross` 처리량 측정용 **합성 대용량** 세계 생성기 — 실제 데이터·원천 발췌·기출 글 없음(음절·낱말을 무작위로 지어 만든 가짜 글).

원천별 정제 산출 모양의 입력 여러 개(문서 샤드 `documents/shard_NNNNNN.jsonl.zst`) + 학습 QA + 평가 QA·목록을 `<root>/output` 에 짓는다. 문서에는
정확 중복(원천 안·사이)·근접 중복 가족(1~3 낱말만 다른 사본이 다른 원천·먼 위치에 흩어짐)·판결 서지 정체성(guard)·양식 문서 큰 묶음(>30)이 섞인다.
실측 규모(문서 9,329,189건·쌍 8,153,877개)에 맞춘 비율은 `--near-frac` 등으로 고른다.

사용:  python make_cross_bench.py <root> --docs 300000 --qa 150000 --eval 4000 [--seed 1] [--mean-chars 2700]
그 뒤 `bench_cross.py` 가 표본 한 번(--limit 1) → 전체 실행(일꾼 수별)을 돌려 단계별 시간을 읽는다.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prep_v2_world as W  # noqa: E402
from pmodel_core import manifest as mf  # noqa: E402
from pmodel_prep.shards import write_sharded  # noqa: E402

SOURCES = [  # (원천, edition, 문서 비율, 영문 여부, 판결 서지)
    ("precedent", "canonical", 0.10, False, True),
    ("law", "canonical", 0.02, False, False),
    ("aihub_019", "processed", 0.08, False, True),
    ("aihub_books", "processed", 0.40, False, False),
    ("aihub_news_mrc", "processed", 0.10, False, False),
    ("hf_fineweb_edu_10bt", "web", 0.20, True, False),
    ("hf_fineweb2_kor", "web", 0.10, False, False),
]
QA_SOURCES = ["pqa_a", "pqa_b", "pqa_c"]


class Gen:
    def __init__(self, seed: int, mean_chars: int) -> None:
        self.r = random.Random(seed)
        syl = [chr(0xAC00 + 11 * i + (i % 5)) for i in range(420)]
        self.kor = [
            "".join(self.r.choice(syl) for _ in range(self.r.randint(1, 4))) for _ in range(30000)
        ]
        let = "abcdefghijklmnopqrstuvwxyz"
        self.eng = [
            "".join(self.r.choice(let) for _ in range(self.r.randint(2, 9))) for _ in range(30000)
        ]
        self.mean = mean_chars
        self.pools: dict[bool, list[str]] = {}

    def pool(self, eng: bool) -> list[str]:
        if eng not in self.pools:
            words = self.eng if eng else self.kor
            self.pools[eng] = [
                " ".join(self.r.choices(words, k=self.r.randint(7, 13))) + "."
                for _ in range(400000)
            ]
        return self.pools[eng]

    def doc(self, eng: bool, factor: float = 1.0) -> str:
        pool = self.pool(eng)
        n_chars = max(300, int(self.r.lognormvariate(0, 0.8) * self.mean * factor / 1.38))
        out, tot = [], 0
        while tot < n_chars:
            para = self.r.choices(pool, k=self.r.randint(2, 5))
            out.append(" ".join(para))
            tot += len(out[-1]) + 2
        return "\n\n".join(out)

    def edit(self, text: str, k: int) -> str:
        toks = text.split(" ")
        for i in self.r.sample(range(len(toks)), min(k, len(toks))):
            core = toks[i].rstrip(".\n")
            toks[i] = (
                "".join(self.r.choice("가나다라마바사아자차") for _ in range(max(len(core), 1)))
                + toks[i][len(core) :]
            )
        return " ".join(toks)


def commit_art(
    out: Path,
    tool: str,
    name: str,
    type_: str,
    fill: Any,
    params: dict[str, Any],
    parents: list[dict[str, str]],
    *,
    contract: int,
    rights: dict[str, str] | None = None,
) -> Path:
    body = {
        "tool": tool, "tool_version": "0.0.1", "role": type_, "command": "fixture", "contract_version": contract,
        "params": params, "params_hash_excludes": [], "parents_in_run": {},
    }  # fmt: skip
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    fill(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    key = mf.derivation_key(
        parents=parents, params_hash=mf.params_hash(params), resolved_config_sha256=mf.resolved_config_sha256(body=body), tool=tool,
        tool_version="0.0.1", engine=None, engine_versions=None, contract_version=contract, source_digest=None, image_digest=None,
        tokenizer_line=None, chat_line=None, seed=None,
    )  # fmt: skip
    return w.commit(
        {
            "contract_version": contract, "resumed_from": None, "derivation_key": key, "name": name, "type": type_,
            "provenance_class": "derived" if parents else "human", "parents": parents,
            "producer": {"tool": tool, "tool_version": "0.0.1", "engine": None, "engine_versions": None, "image_digest": None, "git_sha": None},
            "params_hash": mf.params_hash(params), "resolved_config": mf.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None,
            "rights": rights or dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "measures": mf.MEASURES_NAME,
        }
    )  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--docs", type=int, default=300000)
    ap.add_argument("--qa", type=int, default=150000)
    ap.add_argument("--eval", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mean-chars", type=int, default=2700)
    ap.add_argument("--near-frac", type=float, default=0.30, help="근접 중복 가족에 든 문서 비율")
    ap.add_argument("--exact-frac", type=float, default=0.03)
    ap.add_argument("--shard-docs", type=int, default=10000)
    a = ap.parse_args()
    g = Gen(a.seed, a.mean_chars)
    r = g.r
    out = a.root / "output"
    out.mkdir(parents=True, exist_ok=True)

    # 1) 문서(원천마다 목록 → id 순으로 정렬해 샤드로)
    docs: dict[str, list[dict[str, Any]]] = {s[0]: [] for s in SOURCES}
    counters = dict.fromkeys(docs, 0)
    bases: list[tuple[str, dict[str, Any]]] = []

    def add(source: str, text: str, **meta: Any) -> dict[str, Any]:
        counters[source] += 1
        d = {
            "id": f"{source}:{counters[source]:09d}",
            "text": text,
            "source": source,
            "metadata": {
                "render": {"dialect": "raw", "renderer": "ingest.fixture", "version": "1"},
                **meta,
            },
        }
        docs[source].append(d)
        return d

    def case(n: int) -> dict[str, Any]:
        return {
            "src": {
                "사건번호": f"2010고단{n}",
                "법원명": "가상지방법원",
                "선고일자": f"2010{n % 12 + 1:02d}05",
            }
        }

    n_unique = int(a.docs * (1 - a.near_frac - a.exact_frac))
    weights = [s[2] for s in SOURCES]
    for _ in range(n_unique):
        s = r.choices(SOURCES, weights=weights)[0]
        d = add(s[0], g.doc(s[3]), **(case(r.randint(1, 10**6)) if s[4] else {}))
        if len(bases) < 200000:
            bases.append((s[0], d))
    n_near = int(a.docs * a.near_frac)
    made = 0
    while made < n_near:
        src, b = r.choice(bases)
        fam = r.randint(1, 3)
        for _ in range(fam):
            s = r.choices(SOURCES, weights=weights)[0]
            eng = s[3] == next(x[3] for x in SOURCES if x[0] == src)
            if not eng:
                continue
            same = r.random() < 0.8
            meta = b["metadata"].get("src")
            m2 = {"src": dict(meta if same else case(r.randint(1, 10**6)))} if meta and s[4] else {}
            add(s[0], g.edit(b["text"], r.randint(1, 3)), **m2)
            made += 1
    n_exact = int(a.docs * a.exact_frac)
    for _ in range(n_exact):
        src, b = r.choice(bases)
        s = r.choices(SOURCES, weights=weights)[0]
        if s[3] == next(x[3] for x in SOURCES if x[0] == src):
            add(
                s[0],
                b["text"],
                **({"src": b["metadata"]["src"]} if b["metadata"].get("src") and s[4] else {}),
            )
    for _ in range(max(1, a.docs // 20000)):  # 양식 문서 큰 묶음
        s = r.choices(SOURCES, weights=weights)[0]
        tmpl = g.doc(s[3], 0.5)
        for _ in range(60):
            add(s[0], g.edit(tmpl, 1))

    # 평가 문항(가짜) — 학습 글과 **다른** 낱말·문장 풀에서 줄기·답·지문을 뽑음(실제처럼 우연한 겹침은 드물고 심은 것만 겹침)
    ge = Gen(a.seed + 1000, a.mean_chars)
    pool = ge.pool(False)
    ev = []
    for i in range(a.eval):
        stem = " ".join(r.choices(pool, k=1))
        passage = " ".join(r.choices(pool, k=2)) if i % 2 == 0 else None
        ev.append({
            "id": f"qa:evalsrc:{i}", "source": "evalsrc",
            "prompt": {"question": stem, "instruction": None, "options": [{"text": " ".join(r.choices(ge.kor, k=4)), "src_pos": 0}, {"text": "오답 보기", "src_pos": 1}], "context_mode": "none"},
            "answer": {"text": None, "choice_index": 0}, "evidence": ([{"text": passage}] if passage else []), "metadata": {},
        })  # fmt: skip
    # 일부 학습 문서에 평가 지문을 심음(겹침이 실제로 생기게)
    for src in docs:
        for d in r.sample(docs[src], min(len(docs[src]) // 200, 500)):
            e = r.choice(ev)
            if e["evidence"]:
                d["text"] += "\n\n" + e["evidence"][0]["text"]

    # 2) 산출물 짓기
    units = [
        W.unit("doc", s, docs[s][i]["id"], policy="exclude_doc")
        for s in docs
        for i in (0, 1)
        if len(docs[s]) > 2
    ]
    reg_stub = W.registry_art(
        out,
        "reg-study",
        units,
        sorted(docs),
        [{"role": "text", "content_id": "merkle:sha256:" + "0" * 64}],
    )
    reg_cid = mf.read_manifest(reg_stub)["content_id"]
    cleans = []
    for src, _ed, _w, _e, _l in SOURCES:
        ds = sorted(docs[src], key=lambda d: d["id"])

        def fill(p: Path, ds: list[dict[str, Any]] = ds) -> None:
            write_sharded(p / "documents", ds, a.shard_docs, allow_empty=True)

        d = commit_art(
            out,
            "prep",
            f"{src}-clean".replace("_", "-"),
            "clean_text_jsonl",
            fill,
            {"source": src, "registry": W.put(reg_stub, "art://pbench/reg@a", out)},
            [{"role": "registry", "content_id": reg_cid}],
            contract=2,
        )
        cleans.append(d)
        print(src, len(ds), "docs", file=sys.stderr, flush=True)
    qa_arts = []
    tpool = g.pool(False)
    per = a.qa // len(QA_SOURCES)
    for qs in QA_SOURCES:
        recs = []
        for i in range(per):
            q = " ".join(r.choices(tpool, k=r.randint(1, 3)))
            ev_ = (
                [{"text": " ".join(r.choices(tpool, k=r.randint(2, 8)))}]
                if r.random() < 0.4
                else []
            )
            if r.random() < 0.01:
                q = " ".join(r.choices(ev, k=1)[0]["prompt"]["question"].split(" ")) + " " + q
            recs.append({
                "id": f"qa:{qs}:{i:08d}", "source": qs,
                "prompt": {"question": q, "instruction": None, "options": [], "context_mode": "none"},
                "answer": {"text": " ".join(r.choices(tpool, k=r.randint(1, 4)))}, "evidence": ev_, "metadata": {},
            })  # fmt: skip
        qa_arts.append(W.qa_art(out, f"{qs}-qa".replace("_", "-"), qs, recs))
    eq = W.qa_art(
        out,
        "eval-qa",
        "evalsrc",
        ev,
        rights={**dict.fromkeys(mf.RIGHT_ACTIONS, "allow"), "train": "deny"},
    )
    cid = lambda d: mf.read_manifest(d)["content_id"]  # noqa: E731
    ereg = W.registry_art(
        out,
        "reg-eval",
        [W.unit("record", "evalsrc", e["id"], reason="eval_source") for e in ev],
        ["evalsrc"],
        [{"role": "qa", "content_id": cid(eq)}],
    )
    # 연구용 목록은 clean 의 registry 부모와 같은 것이어야 하므로 다시 짓지 않고 위 reg_stub 을 그대로 씀
    rules = {s[0]: {"edition": s[1], **({"ad": True} if s[1] == "web" else {})} for s in SOURCES}
    rules.update({q: {"edition": "processed"} for q in QA_SOURCES})
    cp = W.cross_raw(
        rules,
        cleans=[W.put(d, f"art://prep/{d.parent.name}@a", out) for d in cleans],
        qa=[W.put(d, f"art://ingest/{d.parent.name}@a", out) for d in qa_arts],
        registry=W.put(reg_stub, "art://pbench/reg@a", out),
        registry_eval=W.put(ereg, "art://pbench/reg-eval@a", out),
        eval_qa=[W.put(eq, "art://ingest/eval-qa@a", out)],
    )
    (a.root / "cross_params.json").write_text(json.dumps(cp, ensure_ascii=False), encoding="utf-8")
    print("끝:", a.root, file=sys.stderr)


if __name__ == "__main__":
    main()
