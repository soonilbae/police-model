# SPDX-License-Identifier: Apache-2.0
"""rephrase 단위 시험 공용 — 시험용 조각·보존 ID·차단목록 산출물(도구 자기 vendor 로, spine 없이)과 fake 엔진 실행 도우미.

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

from pmodel_rephrase import _frame as F
from pmodel_rephrase._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "rephrase" / "src"
RIGHTS = {k: "allow" for k in M.RIGHT_ACTIONS}

LAW_TEXT = (
    "# 경찰관 직무집행법\n\n## 제3조 (불심검문)\n\n"
    "① 경찰관은 수상한 행동이나 주위 사정을 합리적으로 판단하여 어떠한 죄를 범하였거나 범하려 하고 있다고 의심할 만한 상당한 이유가 있는 사람을 정지시켜 질문할 수 있다.\n"
    "② 경찰관은 질문을 하기 위하여 해당인을 경찰관서로 동행할 것을 요구할 수 있다. 다만, 이 경우 6시간을 초과하여 경찰관서에 머물게 하여서는 아니 된다.\n"
    "③ 3년 이상 5년 이하의 징역에 해당하는 죄를 범한 사람은 30일 이내에 신고하여야 한다. 신고하지 아니한 때에는 100만 원 이하의 과태료를 부과한다.\n"
)
PREC_TEXT = (
    "# 대법원 판결\n\n피고인은 2024. 3. 1. 서울 마포구에서 피해자에게 상해를 입혔다는 공소사실로 기소되었다. "
    "원심은 피고인에게 징역 1년 6개월에 집행유예 2년을 선고하였다. 대법원은 상고를 기각한다. "
    "정당방위가 인정되려면 침해행위가 현재 존재하여야 하고, 방위행위가 상당한 이유가 있어야 한다. "
    "피고인이 먼저 폭행을 하지 아니하였다는 사정은 인정되지 않는다. 따라서 상고는 이유 없다.\n"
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


def make_registry(out: Path, held_docs: list[str] = ()) -> dict[str, str]:
    units = sorted(
        (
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
            "pmodel_rephrase",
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
    rs = [chunk_row(f"prec-{i}", 1, PREC_TEXT.replace("2024", str(2020 + i))) for i in range(n)]
    return (
        make_chunks(out, "pilot-chunks", rs),
        make_registry(out, held),
        make_blocklist(out, questions),
    )


# ───── 옛 판정 점검표·이유 코드(박제 — 엔진은 더 이상 갖지 않음. 기준 판은 묶음 `pack/checklists/judge.yaml`) ─────
# 단계 1(gc-3) 엔진 `cells/judge.py` 의 상수를 그대로 옮김: 옛 판(V1·V2)이 지금 판(V3)과 어떻게 다른지·판정 점검기가 옛 목록을 어떻게 다루는지 시험하는 재료.
#: 판 2.5 판정 점검 목록(고정) — 판정이 항목마다 원문에 대 보고 {item, ok} 를 낸다(구조 출력 `checklist`, verdict 앞). 한 항목이라도 ok=false 면 fail(코드가 지킴 — check_judge).
RJ_CHECKLIST_V1 = (
    "facts_kept",  # 원문의 모든 문장·사실·항목이 후보에 있음(빠진 문장·항목 없음)
    "conditions",  # 조건·요건 구절(필요한 때·~하기 위하여·~한 경우·~에 한하여·인근 등)이 하나도 빠지거나 바뀌지 않음
    "list_items",  # 목록·표의 항목·줄 수가 같음
    "modality",  # 의무·허용·금지·간주의 세기(하여야/할 수 있다/아니 된다/본다)가 같음
    "negation",  # 부정·긍정이 같음
    "proviso",  # 다만·단서·예외가 그대로
    "numbers",  # 숫자·날짜·기간·경계어(이상·이하·초과·미만·이내)가 그대로
    "nothing_added",  # 원문에 없는 결론·제목·머리말·사실·평가가 더해지지 않음
    "natural_korean",  # 한국어가 자연스러움(비문·번역투·어체 혼용·반복 없음)
    "no_format_artifacts",  # 글자 그대로의 \n·<태그>·[라벨] 같은 형식 찌꺼기 없음
)
#: 판 2.7 판정 점검 목록(열세 항목) — V1 에 **얼버무림·법령 용어·덧붙은 구조** 셋을 더함(독립 감사 2인 일치 53/60: 교차 판정 통과분에서 정도어·완곡 표현 탈락, 개정 문언·법률 용어
#: 바꿈, 새 소제목·목록 기호가 판정을 통과). 순서 = 관련 항목 옆. 한 항목이라도 ok=false 면 fail(check_judge). qagen 은 V1 을 계속 씀(QJ_CHECKLIST_V1 은 별개).
RJ_CHECKLIST_V2 = (
    "facts_kept",  # 원문의 모든 문장·사실·항목이 후보에 있음
    "conditions",  # 조건·요건 구절이 하나도 빠지거나 바뀌지 않음
    "list_items",  # 목록·표의 항목·줄 수가 같음
    "modality",  # 의무·허용·금지·간주의 세기가 같음
    "hedges_kept",  # 정도어·완곡 표현(다소·아주·전혀·일부·대체로·~것으로 알려진다/보인다·~경우가 많다·~할 수 있다)이 빠져 단정으로 바뀌거나 새로 생기지 않음
    "negation",  # 부정·긍정이 같음
    "proviso",  # 다만·단서·예외가 그대로
    "numbers",  # 숫자·날짜·기간·경계어가 그대로
    "legal_terms_kept",  # 개정·시행 문언(…로 한다·시행한다·폐지한다)·법률 용어·정의된 용어·인용 문구가 다른 말로 바뀌지 않음
    "nothing_added",  # 원문에 없는 결론·제목·머리말·사실·평가가 더해지지 않음
    "no_added_structure",  # 원문에 없는 소제목·글머리표·목록 기호가 생기거나 가. 나. 가 a. b. 로 바뀌지 않음
    "natural_korean",  # 한국어가 자연스러움(오타·깨진 글자 포함)
    "no_format_artifacts",  # 글자 그대로의 \n·<태그>·[라벨] 같은 형식 찌꺼기 없음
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
