# SPDX-License-Identifier: Apache-2.0
"""examgen 시험 공용 — 지어낸 참 후보 풀(exam_pool_jsonl — trainset exam_pool 계약 §22.22.1 ⑥ 꼴, EG1 이 짓기 전 대역)·봉인 셋(보존 ID·차단목록) 산출물과
fake 엔진 실행 도우미. 네트워크·실제 끝점 없음 — 엔진은 파라미터 engine = fake(손잡이 PMODEL_FAKE_KNOBS).

**시험 문장은 모두 지어낸 법령꼴 문장이다**(실제 조문·기출 문항을 옮기지 않음 — 봉인 규칙 D2-0691).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_examgen import _frame as F
from pmodel_examgen._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "examgen" / "src"
RIGHTS = {k: "allow" for k in M.RIGHT_ACTIONS}
SEALED_PARAMS = {"fixture": "sealed-v01"}

#: (문서 id, 조 열쇠, 과목, 문장) — 지어낸 법령꼴 문장(길이 40~200)
SENTS: tuple[tuple[str, str, str, str], ...] = (
    (
        "law:9001",
        "제10조",
        "형사소송법",
        "사법경찰관은 피의자를 체포한 때에는 지체 없이 관할 지방검찰청 검사에게 그 사실을 보고하여야 한다.",
    ),
    (
        "law:9001",
        "제11조",
        "형사소송법",
        "피의자를 신문하는 때에는 지체 없이 그 결과를 조서에 적어 서명하게 하여야 한다.",
    ),
    (
        "law:9001",
        "제12조",
        "형사소송법",
        "피해자는 공소가 제기된 날부터 30일 이내에 그 처분에 대한 이의를 신청할 수 있다.",
    ),
    (
        "law:9002",
        "제3조",
        "경찰학",
        "경찰서장은 집회의 신고를 받은 때에는 48시간 이내에 그 결과를 주최자에게 통지하여야 한다.",
    ),
    (
        "law:9002",
        "제4조",
        "경찰학",
        "관할 경찰서장은 질서유지를 위하여 필요한 경우에는 그 행진의 경로를 제한할 수 있다.",
    ),
    (
        "law:9002",
        "제5조",
        "경찰학",
        "누구든지 이 법에 따른 허가를 받지 아니하고는 그 물건을 판매하거나 진열하지 못한다.",
    ),
    (
        "law:9003",
        "제7조",
        "헌법",
        "국가는 모든 국민이 인간다운 생활을 할 수 있도록 노력할 의무를 진다고 이 법은 정한다.",
    ),
)
#: 보존 목록 문서(이 문서의 문장은 held_out 으로 건너뜀)
HELD_DOC = "law:9003"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def doc_text(doc: str) -> str:
    """지어낸 문서 학습 뷰 글 — 그 문서 문장을 공백 하나로 이은 글(풀 구간 좌표와 같은 셈)."""
    return " ".join(nfc(s) for d, _a, _s, s in SENTS if d == doc)


def doc_sha(doc: str) -> str:
    return hashlib.sha256(doc_text(doc).encode("utf-8")).hexdigest()


def pool_rows(
    extra_neighbors: dict[str, list[str]] | None = None, *, source: str = "law"
) -> list[dict[str, Any]]:
    """지어낸 풀 레코드 — 문서마다 문장을 이어 붙인 글의 코드포인트 구간. 이웃 = 같은 문서의 다른 문장(+ extra_neighbors)."""
    by_doc: dict[str, list[tuple[str, str, str]]] = {}
    for d, art, subj, s in SENTS:
        by_doc.setdefault(d, []).append((art, subj, nfc(s)))
    out = []
    for d, items in sorted(by_doc.items()):
        pos = 0
        spans = []
        for art, subj, s in items:
            spans.append((art, subj, s, pos, pos + len(s)))
            pos += len(s) + 1
        for i, (art, subj, s, a, b) in enumerate(spans):
            key = f"{d}#{a}-{b}"
            nbs = [
                {"key": f"{d}#{x[3]}-{x[4]}", "text": x[2]} for j, x in enumerate(spans) if j != i
            ]
            for t in (extra_neighbors or {}).get(key, []):
                nbs.append({"key": f"{d}#x-{len(nbs)}", "text": nfc(t)})
            out.append(
                {
                    "id": key,
                    "meta": {
                        "source": source,
                        "source_doc_id": d,
                        "unit_key": f"{d}#{art}",
                        "topic_key": f"{d}#{art}",
                        "topic_label": f"지어낸 법률 {art}",
                        "subject": subj,
                        "family": "norm",
                        "split": "train",
                        "exposure_key": f"norm:{d}#{art}",
                        "doc_sha256": doc_sha(d),
                    },
                    "anchor": {"doc_id": d, "start": a, "end": b, "text": s},
                    "context": {
                        "prev": spans[i - 1][2] if i > 0 else "",
                        "next": spans[i + 1][2] if i + 1 < len(spans) else "",
                    },
                    "neighbors": nbs[:8],
                    "rules": {"true": "ex-true-3", "pool": "ex-pool-1"},
                }
            )
    return sorted(out, key=lambda r: r["id"])


def key_of(doc: str, art: str) -> str:
    return next(r["id"] for r in pool_rows() if r["meta"]["unit_key"] == f"{doc}#{art}")


# ───────────────────────────── 산출물 짓기(spine 없이) ─────────────────────────────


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


def make_registry(
    out: Path, held_docs: list[str] = (HELD_DOC,), name: str = "id-registry-v01"
) -> dict[str, str]:
    units = sorted(
        (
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
        key=lambda u: u["unit_id"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "units", units)
        F.write_json(
            d / "registry.json",
            {
                "version": "v0.1",
                "purpose": "study",
                "counts": {"time_split": len(units)},
                "sources": ["law"],
                "inputs": [],
            },
        )

    return _write(
        out, "pbench", name, "id_registry", write, {**SEALED_PARAMS, "held": list(held_docs)}
    )


def make_blocklist(out: Path) -> dict[str, str]:
    def write(d: Path) -> None:
        F.write_sharded(d / "derived", [])
        F.write_json(
            d / "blocklist.json",
            {
                "norm_version": "norm-1",
                "key_rule": "x",
                "layers": {"ids": 0, "derived": 0},
                "inputs": [],
            },
        )

    return _write(out, "pbench", "blocklist-v01", "blocklist", write, SEALED_PARAMS)


def make_pool(
    out: Path,
    reg: dict[str, str],
    rows: list[dict[str, Any]] | None = None,
    name: str = "exam-pool-law",
) -> dict[str, str]:
    rows = rows if rows is not None else pool_rows()
    return _write(
        out,
        "trainset",
        name,
        "exam_pool_jsonl",
        lambda d: F.write_sharded(d / "records", sorted(rows, key=lambda r: r["id"])),
        {"fixture": name, "n": len(rows), "registry": reg},
        parents=[{"role": "registry", "content_id": reg["content_id"]}],
    )


def model(name: str = "fake-a") -> dict[str, Any]:
    return {
        "name": name,
        "use": "generator",
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": "qwen",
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


def standard_inputs(out: Path, rows: list[dict[str, Any]] | None = None):
    reg = make_registry(out)
    blk = make_blocklist(out)
    pool = make_pool(out, reg, rows)
    return pool, reg, blk


def params(pool: dict, reg: dict, blk: dict, **over: Any) -> dict[str, Any]:
    p: dict[str, Any] = {
        "pool": pool,
        "registry": reg,
        "blocklist": blk,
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
        "judge_probes": 4,
        "seed": 7,
        "engine": "fake",
    }
    p.update(over)
    return p


def run(
    command: str,
    params: dict,
    out: Path,
    run_dir: Path,
    *,
    knobs: dict | None = None,
    extra: list[str] = (),
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps({"bundle_version": 1, "params": params, "outputs": {}}, ensure_ascii=False),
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
            "pmodel_examgen",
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
        cwd=run_dir,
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
