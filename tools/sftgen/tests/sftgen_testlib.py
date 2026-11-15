# SPDX-License-Identifier: Apache-2.0
"""sftgen 단위 시험 공용 — 시험용 조각·봉인 셋(보존 ID v0.1·차단목록·근접 색인 — 한 실행의 셋) 산출물(도구 자기 vendor 로, spine 없이)과 fake 엔진 실행 도우미.

네트워크·실제 끝점 없음 — 엔진은 파라미터 engine = fake(손잡이 PMODEL_FAKE_KNOBS)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_sftgen import _frame as F
from pmodel_sftgen import nearhash as NH
from pmodel_sftgen._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "sftgen" / "src"
RIGHTS = {k: "allow" for k in M.RIGHT_ACTIONS}
SEALED_PARAMS = {
    "fixture": "sealed-v01"
}  # 봉인 셋 셋이 같은 실행(같은 params_hash·부모 — precheck inputs.sealed_same_run)

LAW_TEXT = (
    "## 제3조(불심검문)\n\n"
    "- ① 경찰관은 수상한 행동이나 주위 사정을 합리적으로 판단하여 어떠한 죄를 범하였거나 범하려 하고 있다고 의심할 만한 상당한 이유가 있는 사람을 정지시켜 질문할 수 있다.\n"
    "- ② 경찰관은 질문을 하기 위하여 해당인을 경찰관서로 동행할 것을 요구할 수 있다. 다만, 이 경우 6시간을 초과하여 경찰관서에 머물게 하여서는 아니 된다.\n"
    "- ③ 경찰관은 다음 각 호의 어느 하나에 해당하는 경우 신분증을 제시하여야 한다.\n"
    "  - 1. 불심검문을 하는 경우\n"
    "  - 2. 동행을 요구하는 경우\n"
    "  - 3. 임의동행을 하는 경우\n\n"
    "## 제4조(보호조치)\n\n"
    '- ① 이 법에서 "보호조치"란 경찰관이 응급의 구호가 필요한 사람을 보건의료기관에 인계하는 조치를 말한다.\n'
    "- ② 경찰관서에서 보호하는 기간은 24시간을 초과할 수 없다.\n"
)
MANUAL_TEXT = (
    "### 유실물 처리 절차\n\n"
    "유실물을 접수한 경찰관은 다음 순서에 따라 처리한다.\n\n"
    "1. 습득자의 인적 사항과 습득 장소를 확인한다.\n"
    "2. 유실물 관리 대장에 접수 내용을 기록한다.\n"
    "3. 유실물을 봉인하여 보관 창고에 넣는다.\n"
    "4. 소유자에게 연락하여 반환 일정을 알린다.\n\n"
    "### 반환 요건\n\n"
    "유실물은 다음 각 호의 요건을 모두 갖춘 경우에 반환한다.\n\n"
    "1. 신분증으로 본인임을 확인할 것\n"
    "2. 유실물의 특징을 정확히 진술할 것\n\n"
    '"유실물"이란 점유자의 의사에 의하지 아니하고 점유를 벗어난 물건을 말한다. 경찰관은 접수한 유실물을 7일 이내에 공고하여야 한다.\n'
)
PREC_TEXT = (
    "## 판시사항\n\n정당방위가 인정되려면 침해행위가 현재 존재하여야 하고, 방위행위가 상당한 이유가 있어야 한다. "
    "법원은 형의 집행을 1년 6개월 동안 유예할 수 있다고 정한 규정이 적용된다. 그러한 방위행위는 정당하다고 평가된다. "
    "피고인이 먼저 폭행을 하지 아니하였다는 사정은 인정되지 않는다. 정당방위의 법리는 위법성 조각사유를 판단하는 데 필요한 기준이다.\n"
)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def chunk_row(
    doc_id: str,
    n: int,
    text: str,
    *,
    source: str,
    stratum: str | None,
    src: dict[str, Any] | None = None,
    split: str = "opt",
) -> dict[str, Any]:
    text = nfc(text)
    meta: dict[str, Any] = {
        "render": {"dialect": "md-v1", "renderer": "test", "version": "1"},
        "src": src or {},
        "source_doc_id": doc_id,
        "chunk": {
            "rule": "chunk-1",
            "rule_digest": "deadbeef",
            "doc_id": doc_id,
            "n": n,
            "start": 0,
            "end": len(text),
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "chars": len(text),
            "boundary": "doc",
            "short": False,
        },
    }
    if stratum is not None:
        meta["chunk"]["pilot"] = {"stratum": stratum, "split": split}
    return {"id": f"{doc_id}#kdeadbeef-{n:05d}", "text": text, "source": source, "metadata": meta}


def _write(
    out: Path, tool: str, name: str, typ: str, write, body_params: dict, parents=None
) -> dict[str, str]:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.0.0",
        "role": name,
        "command": "x",
        "contract_version": 1,
        "params": body_params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    key = M.derivation_key(
        parents=parents or [],
        params_hash=M.params_hash(body_params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    final = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": typ,
            "provenance_class": "derived",
            "parents": parents or [],
            "producer": {
                "tool": tool,
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body_params),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": RIGHTS,
            "measures": "measures.json",
        }
    )
    return ref_of(out, final)


def ref_of(out: Path, d: Path) -> dict[str, str]:
    m = json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://{m['producer']['tool']}/{m['name']}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + Path(d).relative_to(out).as_posix(),
    }


def make_chunks(out: Path, name: str, rows: list[dict[str, Any]]) -> dict[str, str]:
    def write(d: Path) -> None:
        F.write_sharded(d / "documents", sorted(rows, key=lambda r: r["id"]))
        F.write_json(
            d / "chunks.json",
            {
                "command": "sample",
                "rule": "chunk-1",
                "rule_digest": "deadbeef",
                "settings": {},
                "inputs": [],
                "counts": {},
            },
        )

    return _write(out, "chunk", name, "source_chunks", write, {"fixture": name})


def make_registry(
    out: Path,
    held_docs: list[str] = (),
    version: str = "v0.1",
    params: dict | None = None,
    items: list[tuple[str, str]] = (),
) -> dict[str, str]:
    """보존 목록 — `held_docs` 는 문서째(kind = doc), `items` 는 조 단위 (문서 id, 조 열쇠)(kind = item)."""
    units = sorted(
        [
            *(
                {
                    "unit_id": f"doc:{d}",
                    "kind": "doc",
                    "source": "law",
                    "doc_id": d,
                    "item_key": None,
                    "group_id": f"g:{d}",
                    "reason": "time_split",
                    "train_policy": "exclude_doc",
                }
                for d in held_docs
            ),
            *(
                {
                    "unit_id": f"item:{d}#{k}",
                    "kind": "item",
                    "source": "law",
                    "doc_id": d,
                    "item_key": k,
                    "group_id": f"g:{d}#{k}",
                    "reason": "item_sample",
                    "train_policy": "exclude_item",
                }
                for d, k in items
            ),
        ],
        key=lambda u: u["unit_id"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "units", units)
        F.write_json(
            d / "registry.json",
            {
                "version": version,
                "purpose": "study",
                "counts": {"time_split": len(units)},
                "sources": ["law"],
                "inputs": [],
            },
        )

    return _write(out, "pbench", "id-registry-v01", "id_registry", write, params or SEALED_PARAMS)


def make_blocklist(out: Path, questions: list[str] = ()) -> dict[str, str]:
    derived = sorted(
        (
            {"key": NH.key_question(q), "kind": "question", "item_id": f"item-{i}"}
            for i, q in enumerate(questions)
        ),
        key=lambda r: r["key"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "derived", derived)
        F.write_json(
            d / "blocklist.json",
            {
                "norm_version": "norm-1",
                "key_rule": "x",
                "layers": {"ids": 0, "derived": len(derived)},
                "inputs": [],
            },
        )

    return _write(out, "pbench", "blocklist-v01", "blocklist", write, SEALED_PARAMS)


def near_rows(texts: list[str]) -> list[dict[str, Any]]:
    out = []
    for i, t in enumerate(texts):
        n = NH.norm(t)
        out.append(
            {
                "bands": NH.bands_of(n),
                "eval_ref": f"e{i}",
                "exact_key": NH.exact_key(n),
                "len_norm": len(n),
                "suite": "final_heldout",
            }
        )
    return out


def make_near_index(out: Path, texts: list[str] = (), rules: dict | None = None) -> dict[str, str]:
    rows = near_rows(list(texts))

    def write(d: Path) -> None:
        F.write_sharded(d / "items", rows)
        F.write_json(
            d / "index.json",
            {
                "counts": {"items": len(rows)},
                "inputs": [],
                "rules": rules
                or {**NH.RULES, "stage": "s2-length-adaptive", "tmpl": {"affixes": {}}},
            },
        )

    return _write(out, "pbench", "near-index-v01", "overlap_index", write, SEALED_PARAMS)


def model(name: str = "fake-a", *, family: str = "qwen") -> dict[str, Any]:
    return {
        "name": name,
        "use": "generator",
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": family,
        "license": "Apache-2.0",
        "thinking": {
            "default": "on",
            "off_method": "template_kwarg",
            "off_value": "enable_thinking",
        },
        "chat_template_kwargs": {"enable_thinking": False},
    }


def judge_spec() -> dict[str, Any]:
    return {
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": "gpt-oss",
        "license": "Apache-2.0",
        "chat_template_kwargs": {},
    }


def params(chunks: dict, reg: dict, blk: dict, near: dict, **over: Any) -> dict[str, Any]:
    p: dict[str, Any] = {
        "chunks": chunks,
        "registry": reg,
        "blocklist": blk,
        "near_index": near,
        "model": model(),
        "paired_models": {"fake-a": "fake-judge"},
        "paired_model_specs": {"fake-judge": judge_spec()},
        "judge_max_model_calls": 4,
        "sampling": {
            "fake-a": {
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 20,
                "presence_penalty": 0.0,
                "max_tokens_ratio": 2.0,
            }
        },
        "strata": {
            "law": ["law"],
            "admrule": ["admrul"],
            "precedent": ["precedent"],
            "manual": ["police_manual"],
            "textbook": ["police_textbook"],
            "kci": ["kci"],
        },
        "min_chars": 100,
        "judge_probes": 4,
        "seed": 7,
        "engine": "fake",
        "near_dup": {
            "exact_max_chars": 20,
            "jaccard_from_chars": 60,
            "jaccard": 0.8,
            "short_min_words": 3,
            "answer_token_vocab": ["O", "X"],
        },
        "share_tags_known": ["sftgen_law", "sftgen_admrule", "sftgen_manual", "sftgen_textbook"],
    }
    p.update(over)
    return p


def run(
    command: str,
    params: dict,
    out: Path,
    run_dir: Path,
    *,
    outputs: dict | None = None,
    knobs: dict | None = None,
    extra: list[str] = (),
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"bundle_version": 1, "params": params, "outputs": outputs or {}}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    e = {
        **{k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")},
        "PYTHONPATH": str(SRC),
    }
    if knobs is not None:
        e["PMODEL_FAKE_KNOBS"] = json.dumps(knobs, ensure_ascii=False)
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_sftgen",
            command,
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
        env=e,
    )
    sample = params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    return (
        p.returncode,
        (json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None),
        p.stdout + p.stderr,
    )


def art_dir(out: Path, tool: str, name: str) -> Path:
    return sorted(p.parent for p in (Path(out) / tool / name).glob("*/manifest.json"))[-1]


def rows(d: Path, sub: str) -> list[dict[str, Any]]:
    return list(F.iter_shards(Path(d) / sub))


def standard_inputs(
    out: Path, held: list[str] = (), questions: list[str] = (), near_texts: list[str] = ()
):
    """법령 1(경찰청 소관) · 법령 1(다른 부처 — 소관 거름) · 매뉴얼 1 · 판례 1(층 null — out_of_scope) 조각."""
    rs = [
        chunk_row(
            "law:1",
            1,
            LAW_TEXT,
            source="law",
            stratum="law",
            src={"법령명_한글": "경찰관 직무집행법", "소관부처": "경찰청"},
        ),
        chunk_row(
            "law:2",
            1,
            LAW_TEXT.replace("경찰관", "공무원"),
            source="law",
            stratum="law",
            src={"법령명_한글": "다른 법", "소관부처": "행정안전부"},
            split="confirm",
        ),
        chunk_row("md:man-1", 1, MANUAL_TEXT, source="police_manual", stratum="manual"),
        chunk_row("prec:1", 1, PREC_TEXT, source="precedent", stratum="precedent"),
    ]
    return (
        make_chunks(out, "pilot-chunks", rs),
        make_registry(out, held),
        make_blocklist(out, questions),
        make_near_index(out, near_texts),
    )
