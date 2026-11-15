# SPDX-License-Identifier: Apache-2.0
"""qagen 단위 시험 공용 — 시험용 조각·보존 ID·차단목록 산출물(도구 자기 vendor 로, spine 없이)과 fake 엔진 실행 도우미.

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

from pmodel_qagen import _frame as F
from pmodel_qagen._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "qagen" / "src"
RIGHTS = {k: "allow" for k in M.RIGHT_ACTIONS}

LAW_TEXT = (
    "# 경찰관 직무집행법\n\n## 제3조 (불심검문)\n\n"
    "① 경찰관은 수상한 행동이나 주위 사정을 합리적으로 판단하여 어떠한 죄를 범하였거나 범하려 하고 있다고 의심할 만한 상당한 이유가 있는 사람을 정지시켜 질문할 수 있다.\n"
    "② 경찰관은 질문을 하기 위하여 해당인을 경찰관서로 동행할 것을 요구할 수 있다. 다만, 이 경우 6시간을 초과하여 경찰관서에 머물게 하여서는 아니 된다.\n"
    "③ 3년 이상 5년 이하의 징역에 해당하는 죄를 범한 사람은 30일 이내에 신고하여야 한다. 신고하지 아니한 때에는 100만 원 이하의 과태료를 부과한다.\n"
    "④ 경찰관은 다음 각 호의 어느 하나에 해당하는 경우 신분증을 제시하여야 한다.\n"
    "1. 불심검문을 하는 경우\n"
    "2. 동행을 요구하는 경우\n"
    "3. 임의동행을 하는 경우\n\n"
    '⑤ 이 법에서 "불심검문"이란 경찰관이 거동수상자를 정지시켜 질문하는 것을 말한다.\n'
)
PREC_TEXT = (
    "# 대법원 판결\n\n피고인은 2024. 3. 1. 서울 마포구에서 피해자에게 상해를 입혔다는 공소사실로 기소되었다. "
    "법원은 형의 집행을 1년 6개월 동안 유예할 수 있다고 정한 규정이 적용된다. 그러한 방위행위는 정당하다고 평가된다. "
    "정당방위가 인정되려면 침해행위가 현재 존재하여야 하고, 방위행위가 상당한 이유가 있어야 한다. "
    "피고인이 먼저 폭행을 하지 아니하였다는 사정은 인정되지 않는다. "
    "정당방위의 법리는 위법성 조각사유를 판단하는 데 필요한 기준이라고 할 수 있어 타당하다.\n"
)
MANUAL_TEXT = (
    "# 현장 조치 매뉴얼\n\n## 기한\n\n"
    "경찰관은 신고를 접수한 날부터 30일 이내에 처리 결과를 신고인에게 통보하여야 한다. "
    "보완이 필요한 경우에는 60일 이내로 연장할 수 있다. 이의신청은 처분을 안 날부터 90일 이내에 제기하여야 한다. "
    "긴급한 경우에는 10일 이내에 조치하여야 한다.\n\n"
    "## 요건\n\n"
    "현행범 체포의 요건은 다음과 같다.\n"
    "1. 범죄를 실행하고 있거나 실행한 직후일 것\n"
    "2. 체포의 필요성이 있을 것\n"
    "3. 범인으로 명백히 인정될 것\n\n"
    "압수수색영장을 집행할 때에는 책임자는 현장에서 참여인을 입회시켜야 한다.\n"
)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def chunk_row(
    doc_id: str,
    n: int,
    text: str,
    *,
    source: str = "precedent",
    stratum: str | None = "precedent",
    kind: str = "precedent",
    src: dict[str, Any] | None = None,
    split: str = "opt",
    short: bool = False,
    origin: str | None = None,
) -> dict[str, Any]:
    text = nfc(text)
    meta: dict[str, Any] = {
        "render": {"dialect": "md-v1", "renderer": "test", "version": "1"},
        "doc_kind": kind,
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
            "short": short,
        },
    }
    if stratum is not None:
        meta["chunk"]["pilot"] = {"stratum": stratum, "split": split}
    if origin:
        meta["origin_method"] = origin
    return {"id": f"{doc_id}#kdeadbeef-{n:05d}", "text": text, "source": source, "metadata": meta}


def _write(
    out: Path, tool: str, name: str, typ: str, write, body_params: dict, parents=None, measures=None
) -> dict[str, str]:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.0.0",
        "role": "x",
        "command": "x",
        "contract_version": 1,
        "params": body_params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text(json.dumps(measures or {}), encoding="utf-8")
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
    out: Path, held_docs: list[str] = (), items: list[tuple[str, str]] = ()
) -> dict[str, str]:
    """보존 목록 — `held_docs` 는 문서째(kind = doc), `items` 는 조 단위 (문서 id, 조 열쇠)(kind = item)."""
    units = sorted(
        [
            *(
                {
                    "unit_id": f"doc:{d}",
                    "kind": "doc",
                    "source": "precedent",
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
                "version": "v0",
                "purpose": "wiring",
                "counts": {"time_split": len(units)},
                "sources": ["precedent"],
                "inputs": [],
            },
        )

    return _write(out, "pbench", "id-registry-v0", "id_registry", write, {"fixture": "registry"})


def norm1(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def blocklist_key(question: str) -> str:
    return "sha256:" + hashlib.sha256(norm1(question).encode()).hexdigest()


def make_blocklist(out: Path, questions: list[str] = ()) -> dict[str, str]:
    derived = sorted(
        (
            {"key": blocklist_key(q), "kind": "question", "item_id": f"item-{i}"}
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

    return _write(out, "pbench", "blocklist-v0", "blocklist", write, {"fixture": "blocklist"})


def model(
    name: str = "fake-a", *, license: str = "Apache-2.0", family: str = "qwen"
) -> dict[str, Any]:
    return {
        "name": name,
        "use": "generator",
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": family,
        "license": license,
        "thinking": {
            "default": "on",
            "off_method": "template_kwarg",
            "off_value": "enable_thinking",
        },
        "chat_template_kwargs": {"enable_thinking": False},
    }


def params(chunks: dict, reg: dict, blk: dict, **over: Any) -> dict[str, Any]:
    name = (over.get("model") or {}).get("name", "fake-a")
    p: dict[str, Any] = {
        "chunks": chunks,
        "registry": reg,
        "blocklist": blk,
        "model": model(),
        "agent_max_model_calls": 3,
        "judge_max_model_calls": 4,
        "self_check_tool": True,
        "sampling": {
            name: {
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 20,
                "presence_penalty": 0.0,
                "max_tokens_ratio": 2.0,
            }
        },
        "min_chars": 100,
        "judge_probes": 4,
        "seed": 7,
        "engine": "fake",
        "forms_per_span": 1,  # 옛 시험은 한 사실 한 문항(묶음 없음) 기준 — 묶음 시험은 test_cpt_criteria 가 forms_per_span 을 직접 줌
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
    env: dict | None = None,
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
        **{
            k: v
            for k, v in os.environ.items()
            if not k.startswith("PMODEL_") and not k.startswith("LANGSMITH")
        },
        "PYTHONPATH": str(SRC),
        **(env or {}),
    }
    if knobs is not None:
        e["PMODEL_FAKE_KNOBS"] = json.dumps(knobs, ensure_ascii=False)
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_qagen",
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


def standard_inputs(out: Path, n: int = 3, held: list[str] = (), questions: list[str] = ()):
    """판례 n 개 + 법령 1 + 매뉴얼 1 조각(원천 갈래 층이 서로 다름)."""
    rs = [chunk_row(f"prec-{i}", 1, PREC_TEXT.replace("2024", str(2020 + i))) for i in range(n)]
    rs.append(
        chunk_row(
            "law-1",
            1,
            LAW_TEXT,
            source="law",
            stratum="law",
            kind="law",
            src={"법령명한글": "경찰관 직무집행법", "법령약칭명": "경직법"},
        )
    )
    rs.append(
        chunk_row(
            "man-1", 1, MANUAL_TEXT, source="police_manual_md", stratum="manual", kind="manual"
        )
    )
    return (
        make_chunks(out, "pilot-chunks", rs),
        make_registry(out, held),
        make_blocklist(out, questions),
    )


def make_covered(
    out: Path, name: str, reg: dict[str, str], answers: list[tuple[str, str, str]]
) -> dict[str, str]:
    """derive 학습 산출 대역 — answers = (원천, 문서 id, 정답 글). 조상으로 같은 보존 ID 산출(reg)을 가짐."""
    recs = sorted(
        (
            {
                "id": f"derive.x:{doc}:{i}",
                "task_name": "derive.x",
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": ans},
                ],
                "meta": {
                    "source": src,
                    "source_doc_id": doc,
                    "unit_key": None,
                    "group_id": f"doc:{doc}",
                    "split": "train",
                    "rule_version": "x",
                    "qa": {"question": "q", "answer": ans},
                },
            }
            for i, (src, doc, ans) in enumerate(answers)
        ),
        key=lambda r: r["id"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "records", recs)

    return _write(
        out,
        "derive",
        name,
        "training_jsonl",
        write,
        {
            "fixture": name,
            "registry": reg,
        },  # 조상은 params 의 art 참조로 적어야 함(계보 규약 D2-0070)
        parents=[{"role": "registry", "content_id": reg["content_id"]}],
    )


# ───── 옛 판정 이유 코드(박제 — 엔진은 더 이상 갖지 않음. 기준 판은 묶음 `pack/checklists/judge.yaml`) ─────
# 단계 1(gc-3) 엔진 `cells/judge.py` 의 상수를 그대로 옮김: 지금 판(V3 — multiple_answers 를 뺌)이 옛 전체 목록과 어떻게 다른지·판정 점검기가 옛 목록을 어떻게 다루는지 시험하는 재료.
RJ_REASONS_V1 = (
    "meaning_changed",
    "fact_added",
    "fact_dropped",
    "condition_changed",
    "scope_changed",
    "law_text_altered",
    "unsupported_claim",
    "unnatural_korean",
    "other",
)
QJ_REASONS_V1 = (
    "not_answerable",
    "multiple_answers",
    "condition_changed",
    "context_dependent",
    "answer_leak",
    "wrong_answer",
    "unnatural_korean",
    "other",
)
