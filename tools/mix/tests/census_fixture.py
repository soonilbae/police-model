# SPDX-License-Identifier: Apache-2.0
"""count(판 4, mix.md §14) 시험 재료 — **작은 가짜 데이터와 작은 토크나이저만**(실제 output/·실제 모델을 읽지 않음, 네트워크 없음).

- 토크나이저: 이 파일이 `tokenizers` 로 짧은 한글·영문 문장에 학습한 바이트 수준 BPE(어휘 약 400) — tokenizer_line 산출물로 감쌈(ckpt import 의 꼴).
- 정제 입력 넷(손으로 짓는 clean_text_jsonl — 샤드 여럿·속성 sidecar 포함)·보존 목록·교차 정제 표시(marks)를 정확히 어떤 문서가 빠질지 알도록 짠다:
  모든 문서 id·글·표시를 이 파일이 정하므로 시험의 **정답은 이 파일의 `oracle()`(제품 코드를 쓰지 않는 손 구현)** 이다.
- 시험 정답과 별개로 제품이 만든 census 를 `mix cpt` 의 토큰 합·`checks.dataset_items`(cpt 입력 길)와 대조한다(test_census.py).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import mix_fixture as X
from pmodel_core import manifest as mf
from pmodel_mix import textcheck
from pmodel_mix.shards import write_sharded
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, processors, trainers

REPO = X.REPO
MIX_SRC = X.MIX_SRC
EXCLUDED_SOURCES = ["web_x"]
#: 정제 산출물의 resolved_config params(표시 뷰가 읽음) — alpha 만 새 표 정책·쪽 역할 표시
CLEAN_PARAMS = {
    "alpha-clean": {"page_roles_mark": ["toc"], "table_rules": {"cpt_by_outcome": {"x": 1}}}
}
PAD_TEXT = "경찰관은 국민의 생명과 신체 및 재산을 보호하기 위하여 직무를 수행한다. "


def doc_text(src: str, n: int, role: str = "corpus") -> str:
    """결정적 합성 글 — 문서마다 길이가 다름(토큰 수가 문서마다 다르게). 문자열은 NFC 한글·영문뿐."""
    return (
        f"[{src}:{n:04d}] "
        + PAD_TEXT * (n % 3 + 1)
        + f"The patrol record {n} is kept. " * (n % 2 + 1)
    )


def make_doc(
    src: str,
    n: int,
    *,
    role: str = "corpus",
    exclude: str | None = None,
    attrs: dict[str, Any] | None = None,
    source_id: str | None = None,
) -> dict[str, Any]:
    return {
        "id": f"{source_id or src}:{n:04d}",
        "text": doc_text(src, n),
        "source": src,
        "metadata": {
            "doc_role": role,
            "render": {"dialect": "raw", "renderer": "fixture", "version": "1"},
        },
        "labels": {
            "quality_bucket": "unjudged",
            "relevance_tier": "U",
            "exclude_reason": exclude,
            "pii": {"rules": textcheck.PII_RULES, "masked": {}},
        },
        "attributes": attrs or {},
        "page_spans": [],
    }


def tiny_tokenizer_dir(dest: Path, *, bos: bool = False, chat_bos: bool = False) -> Path:
    """작은 바이트 수준 BPE 를 학습해 tokenizer.json·tokenizer_config.json 을 씀(문서 구분 토큰 <|endoftext|> 포함).

    `bos=True`(판 5 시험) = BOS 를 후처리기(TemplateProcessing)로 붙이는 토크나이저 — 특수 토큰 포함 인코딩이 `[<|bos|> id]` 를 앞에 붙임
    (Gemma 꼴, 빈 문자열의 특수 토큰 포함 인코딩 = 접두 `[bos_id]`). 기본(False)은 후처리기 없음(Qwen 꼴 — 접두 `[]`)이고 판 4 와 바이트 같은 파일.
    `chat_bos=True`(D2-0716 ② 짝 규칙 시험) = `<|bos|>` 특수 토큰·tokenizer_config `bos_token` 은 있으나 후처리기가 붙이지 않음(Gemma 지시 판 꼴 — 빈 문자열 인코딩 `[]`)."""
    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=420,
        special_tokens=["<|endoftext|>", "<|pad|>", *(["<|bos|>"] if bos or chat_bos else [])],
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=False,
    )
    corpus = [
        PAD_TEXT * 3,
        "The patrol record is kept. " * 5,
        "[alpha:0001] [beta:0002] 경찰 순찰 기록",
    ]
    tok.train_from_iterator(corpus, trainer)
    if bos:
        tok.post_processor = processors.TemplateProcessing(
            single="<|bos|> $A", special_tokens=[("<|bos|>", tok.token_to_id("<|bos|>"))]
        )
    dest.mkdir(parents=True, exist_ok=True)
    tok.save(str(dest / "tokenizer.json"))
    cfg: dict[str, Any] = {"eos_token": "<|endoftext|>"}
    if chat_bos:
        cfg["bos_token"] = "<|bos|>"
    (dest / "tokenizer_config.json").write_text(json.dumps(cfg), encoding="utf-8")
    return dest


def commit_art(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    parents: list[dict[str, str]],
    write: Any,
    params: dict[str, Any] | None = None,
    contract_version: int = 1,
    rights: dict[str, str] | None = None,
    measures: dict[str, Any] | None = None,
    tokenizer_line: str | None = None,
) -> Path:
    """spine API 로 manifest 를 짓는 시험용 산출물 하나(X._commit 과 같은 꼴 — 계약 판을 고를 수 있음)."""
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": type_,
        "command": "fixture",
        "contract_version": contract_version,
        "params": {**(params or {}), "fixture": "tools/mix/tests/census"},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(json.dumps(measures or {}, sort_keys=True) + "\n")
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=parents,
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.1.0",
        engine=None,
        engine_versions=None,
        contract_version=contract_version,
        source_digest=None,
        image_digest=None,
        tokenizer_line=tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return w.commit(
        {
            "contract_version": contract_version,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": tool,
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": ph,
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": tokenizer_line,
            "chat_line": None,
            "rights": rights or dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
            "measures": mf.MEASURES_NAME,
        }
    )


def make_registry(out: Path, exclude_docs: list[tuple[str, str]]) -> Path:
    """id_registry — `exclude_docs` = [(원천, 문서 id)] 가 시점 분리 보존 문서(exclude_doc)."""
    rows = sorted(
        (
            {
                "unit_id": f"doc:{d}",
                "kind": "doc",
                "source": s,
                "doc_id": d,
                "item_key": None,
                "group_id": f"group:{d}",
                "reason": "time_split",
                "train_policy": "exclude_doc",
            }
            for s, d in exclude_docs
        ),
        key=lambda r: r["unit_id"],
    )

    def write(p: Path) -> None:
        head = {
            "version": "v0",
            "purpose": "study",
            "rules_version": 1,
            "seed": 0,
            "regroup_keys": ["doc_id"],
            "sources": sorted({s for s, _d in exclude_docs} | {"alpha"}),
            "inputs": [],
            "counts": {"time_split": len(rows)},
        }
        (p / "registry.json").write_text(json.dumps(head, sort_keys=True) + "\n")
        write_sharded(p / "units", rows, 50_000, allow_empty=True)

    return commit_art(
        out, tool="pbench", name="census-registry", type_="id_registry", parents=[], write=write
    )


def make_clean(
    out: Path,
    name: str,
    docs: list[dict[str, Any]],
    registry: Path,
    *,
    per_shard: int,
    sidecar: dict[str, list[tuple[str, list[list[int]]]]] | None = None,
    contract_version: int = 1,
    rights: dict[str, str] | None = None,
    extra_params: dict[str, Any] | None = None,
) -> Path:
    """clean_text_jsonl 하나. sidecar = {속성 이름: [(문서 id, [[시작, 끝, 1], …])]} — 문서 전부에 한 줄씩(빈 값 포함) 짝지어 샤드마다 씀."""
    docs = sorted(docs, key=lambda r: r["id"])

    def write(p: Path) -> None:
        write_sharded(p / "documents", docs, per_shard)
        for attr, rows in (sidecar or {}).items():
            by_id = dict(rows)
            lines = [{"id": d["id"], "attributes": {attr: by_id.get(d["id"], [])}} for d in docs]
            write_sharded(p / "attributes" / attr, lines, per_shard)

    return commit_art(
        out,
        tool="prep",
        name=name,
        type_="clean_text_jsonl",
        parents=[{"role": "registry", "content_id": mf.read_manifest(registry)["content_id"]}],
        write=write,
        params={"name": name, "registry": X.ref(out, registry, "r"), **(extra_params or {})},
        contract_version=contract_version,
        rights=rights,
        measures={"prep.box_tables": {"kept": {"fixture": 0}}},
    )


def dup(rep: str, *, reserved: bool = False) -> dict[str, Any]:
    return {
        "kind": "exact",
        "cluster": "c-" + rep,
        "rep_id": rep,
        "of_reserved": reserved,
        "jaccard": None,
    }


def make_marks(
    out: Path, cleans: dict[str, Path], entries: list[dict[str, Any]], *, name: str = "census-marks"
) -> Path:
    """clean_marks — entries = 표시 줄(input 은 정제 이름으로 적고 content_id 로 바꿈), id 오름차순으로 정렬해 씀."""
    cids = {n: mf.read_manifest(d)["content_id"] for n, d in cleans.items()}
    rows = []
    for e in entries:
        rows.append(
            {
                "unit": "doc",
                "dup": None,
                "eval": None,
                "flags": [],
                "hygiene": None,
                **{k: v for k, v in e.items() if k != "input"},
                "input": cids[e["input"]],
            }
        )
    rows.sort(key=lambda r: r["id"])
    parents = [{"role": "cleans", "content_id": c} for c in cids.values()]

    def write(p: Path) -> None:
        (p / "marks.json").write_text(
            json.dumps(
                {
                    "rules": {},
                    "inputs": parents,
                    "counts": {
                        "marked_docs": sum(r["unit"] == "doc" for r in rows),
                        "marked_records": sum(r["unit"] == "record" for r in rows),
                    },
                },
                sort_keys=True,
            )
            + "\n"
        )
        write_sharded(p / "marks", rows, 50_000, allow_empty=True)

    return commit_art(
        out,
        tool="prep",
        name=name,
        type_="clean_marks",
        parents=parents,
        write=write,
        params={"cleans": [X.ref(out, d, "c") for d in cleans.values()]},
        contract_version=2,
    )


class World:
    """합성 입력 한 벌. 속성 문서·표시는 `oracle()` 의 정답표와 짝."""

    def __init__(
        self,
        root: Path,
        *,
        marks: bool = True,
        clean_version: int = 1,
        bos: bool = False,
        chat_bos: bool = False,
        audit_bos_prefix: Any = None,
    ) -> None:
        """`chat_bos` = Gemma 지시 판 꼴 토크나이저 + audit `bos_prefix` 칸(ckpt 가 틀 머리에서 얻은 기록 — D2-0716 ②).
        `audit_bos_prefix` = 칸 값을 직접(시험자의 결함 대역용) — 주면 그 값을 적음, 안 주면 chat_bos 일 때 `{prefix_ids: [bos id], source}`."""
        self.root = root
        self.out = root / "out"
        self.out.mkdir(parents=True)
        self.snap = tiny_tokenizer_dir(root / "snap", bos=bos, chat_bos=chat_bos)
        extra = None
        if audit_bos_prefix is not None:
            extra = {"bos_prefix": audit_bos_prefix}
        elif chat_bos:
            bid = Tokenizer.from_file(str(self.snap / "tokenizer.json")).token_to_id("<|bos|>")
            extra = {"bos_prefix": {"prefix_ids": [bid], "source": "chat_template_head"}}
        self.tok_art = X.make_tokenizer_line(
            self.out, self.snap, name="census-tokenizer", audit_extra=extra
        )
        self.tok_art_bad = None
        self.reg = make_registry(self.out, [("alpha", "alpha:0004")])
        alpha = [make_doc("alpha", n, exclude="empty_body" if n == 6 else None) for n in range(8)]
        # 속성 구간 제거(글이 짧아짐). alpha 정제는 새 표 정책(table_rules.cpt_by_outcome)이 있어 table_excluded 는 자르지 않고 table_cpt_excluded 만 자름
        alpha[3]["attributes"] = {
            "pmodel__prep__figure_excluded": [[5, 20, 1]],
            "pmodel__prep__table_excluded": [[30, 40, 1]],
            "pmodel__prep__table_cpt_excluded": [[50, 60, 1]],
        }
        # 쪽 역할 구간(page_roles_mark = [toc]) — 정제의 resolved_config 에서 읽는 값이라 일꾼의 임시 디렉터리가 그 파일을 이어 주는지 가림
        alpha[7]["page_spans"] = [
            {"start": 0, "end": 15, "page": 1, "page_role": "toc"},
            {"start": 15, "end": len(alpha[7]["text"]), "page": 2, "page_role": "body"},
        ]
        beta = [make_doc("beta", n) for n in range(5)] + [
            make_doc("beta_b", n, source_id="beta") for n in range(5, 7)
        ]
        gamma = [make_doc("gamma", n, role="qa_context" if n == 3 else "corpus") for n in range(5)]
        gamma[1]["attributes"] = {
            "pmodel__prep__reserved_doc": [[0, 1, 1]]
        }  # 예약 문서 속성 → 제외
        web = [make_doc("web_x", n) for n in range(4)]
        self.docs = {
            "alpha-clean": alpha,
            "beta-clean": beta,
            "gamma-clean": gamma,
            "web-clean": web,
        }
        sidecars = {
            "beta-clean": {
                "pmodel__prep__table_excluded": [
                    ("beta:0001", [[3, 40, 1]]),
                    ("beta:0006", [[0, 10, 1]]),
                ]
            },
            "gamma-clean": {"pmodel__prep__table_excluded": [("gamma:0002", [[4, 30, 1]])]},
        }
        per = {"alpha-clean": 3, "beta-clean": 4, "gamma-clean": 5, "web-clean": 10}
        self.cleans = {
            n: make_clean(
                self.out,
                n,
                d,
                self.reg,
                per_shard=per[n],
                sidecar=sidecars.get(n),
                contract_version=2 if clean_version >= 2 else 1,
                extra_params=CLEAN_PARAMS.get(n),
            )
            for n, d in self.docs.items()
        }
        self.marks_art = None
        if marks:
            self.marks_art = make_marks(
                self.out,
                self.cleans,
                [
                    {
                        "input": "alpha-clean",
                        "id": "alpha:0001",
                        "source": "alpha",
                        "dup": dup("alpha:0001"),
                    },
                    {
                        "input": "alpha-clean",
                        "id": "alpha:0002",
                        "source": "alpha",
                        "dup": dup("alpha:0001"),
                    },
                    {  # 보존 문서(exclude_doc)이면서 중복 비대표 — 원본의 사유(exclude_doc)가 뷰의 사유보다 먼저
                        "input": "alpha-clean",
                        "id": "alpha:0004",
                        "source": "alpha",
                        "dup": dup("alpha:0001"),
                    },
                    {
                        "input": "alpha-clean",
                        "id": "alpha:0005",
                        "source": "alpha",
                        "dup": dup("alpha:0001", reserved=True),
                    },
                    {
                        "input": "beta-clean",
                        "id": "beta:0003",
                        "source": "beta",
                        "eval": {
                            "kind": "item",
                            "spans": [{"start": 0, "end": 4}],
                            "eval_refs": ["x"],
                        },
                    },
                    {
                        "input": "beta-clean",
                        "id": "beta:0004",
                        "source": "beta",
                        "eval": {
                            "kind": "passage",
                            "spans": [{"start": 2, "end": 12}],
                            "eval_refs": ["y"],
                        },
                    },
                    {
                        "input": "gamma-clean",
                        "id": "gamma:0000",
                        "source": "gamma",
                        "dup": dup("gamma:0004"),
                        "eval": {
                            "kind": "item",
                            "spans": [{"start": 0, "end": 2}],
                            "eval_refs": ["z"],
                        },
                    },
                ],
            )

    def ref(self, d: Path, kind: str = "c") -> dict[str, str]:
        return X.ref(self.out, d, kind)

    def params(
        self, *, names: tuple[str, ...] | None = None, marks: bool | None = None, **over: Any
    ) -> dict[str, Any]:
        names = names or tuple(self.cleans)
        use_marks = self.marks_art is not None if marks is None else marks
        p: dict[str, Any] = {
            "corpus": [self.ref(self.cleans[n]) for n in names],
            "registry": self.ref(self.reg, "r"),
            "tokenizer": self.ref(self.tok_art, "t"),
            "context_to_cpt": False,
            "excluded_sources": list(EXCLUDED_SOURCES),
        }
        if use_marks and self.marks_art is not None:
            p["marks"] = self.ref(self.marks_art, "marks")
        p.update(over)
        return p

    def tokenizer(self):  # noqa: ANN201
        return Tokenizer.from_file(str(self.snap / "tokenizer.json"))


def oracle(
    world: World,
    *,
    names: tuple[str, ...] | None = None,
    marks: bool = True,
    excluded: list[str] | None = None,
) -> dict[str, Any]:
    """제품 코드를 쓰지 않는 손 구현 — 이 합성 입력에서 **정확히 어느 문서가 어떤 사유로 빠지고 남은 글이 무엇인지**를 손으로 적은 규칙으로 계산.

    {입력 이름: {docs_in, docs_kept, chars_in, chars_kept, tokens_text, dropped{…}, causes{…}, by_source{…}}}. 토큰은 문서마다 `encode` 로."""
    tok = world.tokenizer()
    excluded = EXCLUDED_SOURCES if excluded is None else excluded
    drop_marks = {  # 문서 id → 뷰 원인(손으로 적은 표시 표)
        "alpha:0002": "view:duplicate",
        "alpha:0005": "view:reserved_duplicate",
        "beta:0003": "view:eval_overlap",
        "gamma:0000": "view:duplicate",
    }
    cut = {  # 문서 id → 지울 [시작, 끝) 구간들(속성·평가 지문)
        "alpha:0003": [(5, 20), (50, 60)],  # 새 표 정책이라 table_excluded (30, 40) 은 안 자름
        "alpha:0007": [(0, 15)],  # 쪽 역할 toc
        "beta:0001": [(3, 40)],
        "beta:0006": [(0, 10)],
        "gamma:0002": [(4, 30)],
        "beta:0004": [(2, 12)],
    }
    res: dict[str, Any] = {}
    for name in names or tuple(world.docs):
        t = {
            "docs_in": 0,
            "docs_kept": 0,
            "chars_in": 0,
            "chars_kept": 0,
            "tokens_text": 0,
            "dropped": {"excluded_upstream": 0, "doc_role": 0, "exclude_doc": 0},
            "causes": {},
            "by_source": {},
        }
        for d in world.docs[name]:
            s = t["by_source"].setdefault(
                d["source"],
                {
                    "docs_in": 0,
                    "docs_kept": 0,
                    "chars_in": 0,
                    "chars_kept": 0,
                    "tokens_text": 0,
                    "dropped": {"excluded_upstream": 0, "doc_role": 0, "exclude_doc": 0},
                },
            )
            text, why, cause = d["text"], None, None
            if d["source"] in excluded:
                why, cause = "excluded_upstream", "excluded_source"
            elif d["labels"]["exclude_reason"] is not None:
                why, cause = "excluded_upstream", "label:" + d["labels"]["exclude_reason"]
            elif d["metadata"]["doc_role"] != "corpus":
                why = "doc_role"
            elif d["id"] == "alpha:0004":
                why = "exclude_doc"
            elif marks:  # 표시 뷰는 marks 가 있을 때만 읽음(없으면 원본 문서 그대로 — cpt 도 같음): 속성 구간·예약 문서 속성도 뷰 몫
                if d["id"] in drop_marks:
                    why, cause = "excluded_upstream", drop_marks[d["id"]]
                elif d["id"] == "gamma:0001":
                    why, cause = "excluded_upstream", "view:reserved_doc"
                else:
                    for a, b in sorted(cut.get(d["id"], []), reverse=True):
                        text = text[:a] + text[b:]
            for z in (t, s):
                z["docs_in"] += 1
                z["chars_in"] += len(d["text"])
                if why:
                    z["dropped"][why] += 1
            if why == "excluded_upstream":
                t["causes"][cause] = t["causes"].get(cause, 0) + 1
            if why is None:
                n = len(tok.encode(text, add_special_tokens=False).ids)
                for z in (t, s):
                    z["docs_kept"] += 1
                    z["chars_kept"] += len(text)
                    z["tokens_text"] += n
        res[name] = t
    return res


def sums(o: dict[str, Any], key: str) -> int:
    return sum(v[key] for v in o.values())


def run_tool(
    command: str,
    out: Path,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
    src: Path | None = None,
    timeout: int = 600,
) -> tuple[int, dict[str, Any] | None, str]:
    """`python -m pmodel_mix <command>` 를 하위 프로세스로 — (끝 코드, status, stderr). src = 다른 도구 소스(음성 대조·옛 판 대조용 사본)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    role = "census" if command == "count" else "binidx"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {role: name},
                "stage": "token_census" if command == "count" else "mix",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pp = os.pathsep.join(filter(None, (str(src or MIX_SRC), os.environ.get("PYTHONPATH"))))
    e = {**os.environ, "PYTHONPATH": pp, **(env or {})}
    argv = [
        sys.executable,
        "-m",
        "pmodel_mix",
        command,
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=timeout, cwd=REPO)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr


def run_count(
    out: Path, run_dir: Path, params: dict[str, Any], *, name: str = "census", **kw: Any
) -> tuple[int, dict[str, Any] | None, str]:
    return run_tool("count", out, run_dir, params, name=name, **kw)


def make_blocklist(world: World) -> Path:
    """cpt 가 요구하는 차단목록(질문·정답 항목 없음 — 같은 보존 판 registry 를 부모로)."""
    units = [
        {
            "doc_id": "alpha:0004",
            "item_key": None,
            "train_policy": "exclude_doc",
            "kind": "doc",
            "source": "alpha",
        }
    ]
    return X.make_blocklist(world.out, world.reg, units, items=[], name="census-blocklist")


def run_cpt(
    world: World, run_dir: Path, *, name: str = "census-cpt", src: Path | None = None, **over: Any
) -> tuple[int, dict[str, Any] | None, str]:
    """같은 입력으로 `mix cpt`(corpus 만) — count 의 토큰 합과 대조하는 기준."""
    if not hasattr(world, "blocklist"):
        world.blocklist = make_blocklist(world)  # type: ignore[attr-defined]
    p = world.params(**over)
    p["derived"] = []
    p["blocklist"] = world.ref(world.blocklist, "b")  # type: ignore[attr-defined]
    return run_tool("cpt", world.out, run_dir, p, name=name, src=src)


def load_census(out: Path, status: dict[str, Any]) -> dict[str, Any]:
    return json.loads((out / status["census"] / "census.json").read_text(encoding="utf-8"))
