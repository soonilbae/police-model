# SPDX-License-Identifier: Apache-2.0
"""mix 시험 재료 — 합성 상류 → prep clean(실물 도구) + 계약 꼴대로 손으로 짓는 training_jsonl·blocklist·tokenizer_line(spine API 로 manifest).

training_jsonl(derive)·blocklist(pbench holdout)·tokenizer_line(ckpt) 은 다른 손이 짓는 도구의 산출 꼴을 types.toml·각 계약 문서대로 따른
시험용 사본이다 — 실물 연결은 한 줄 시험(tests/vslice)에서. 토크나이저 파일은 이 기계 HF 캐시의 Qwen3.5-9B 스냅숏 **토크나이저 파일만**
(가중치를 열지 않음) — 경로는 env PMODEL_TEST_TOKENIZER_DIR 또는 HF 캐시 기본 자리에서 찾고, 없으면 시험을 건너뜀.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from pmodel_core import manifest as mf
from pmodel_mix import norm, tokline
from pmodel_mix.shards import write_sharded

REPO = Path(__file__).resolve().parents[3]
MIX_SRC = REPO / "tools/mix/src"
PREP_TESTS = REPO / "tools/prep/tests"
if str(PREP_TESTS) not in sys.path:
    sys.path.insert(0, str(PREP_TESTS))
import prep_fixture as PF  # noqa: E402, N812

HF_REPO = "Qwen/Qwen3.5-9B"
DOC_SEP_TOKEN = "<|endoftext|>"  # config 등록부 tokenizer.doc_sep_token(D2-0189 ⑩)


def tokenizer_snapshot() -> Path | None:
    env = os.environ.get("PMODEL_TEST_TOKENIZER_DIR")
    if env:
        return Path(env) if (Path(env) / "tokenizer.json").is_file() else None
    hub = (
        Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface"))
        / "hub"
        / "models--Qwen--Qwen3.5-9B"
    )
    ref = hub / "refs" / "main"
    if not ref.is_file():
        return None
    snap = hub / "snapshots" / ref.read_text().strip()
    return snap if (snap / "tokenizer.json").is_file() else None


def _commit(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    body_params: dict[str, Any],
    parents: list[dict[str, str]],
    rights: dict[str, str],
    write: Any,
    tokenizer_line: str | None = None,
    provenance: str = "derived",
    measures: dict[str, Any] | None = None,
) -> Path:
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": type_,
        "command": "fixture",
        "contract_version": 1,
        "params": {**body_params, "fixture": "tools/mix/tests"},
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(
        json.dumps(measures or {}, sort_keys=True) + "\n", encoding="utf-8"
    )
    ph = mf.params_hash(body["params"])
    key = mf.derivation_key(
        parents=parents,
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.1.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": provenance,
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
            "rights": rights,
            "measures": mf.MEASURES_NAME,
        }
    )


def ref(out: Path, d: Path, kind: str) -> dict[str, str]:
    m = mf.read_manifest(d)
    tool, name = d.parts[-3], d.parts[-2]
    return {
        "ref": f"art://{tool}/{name}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + d.relative_to(out).as_posix(),
    }


def make_denied_clean(out: Path, allowed: Path) -> Path:
    """같은 본문·형식에 train=deny만 둔 합성 입력 — 정제의 금지 원천 거부를 우회하지 않는다."""
    manifest = mf.read_manifest(allowed)

    def write(destination: Path) -> None:
        for name in ("documents", "attributes"):
            if (allowed / name).is_dir():
                shutil.copytree(allowed / name, destination / name)

    return _commit(
        out,
        tool="prep",
        name="synthetic-denied-clean",
        type_="clean_text_jsonl",
        body_params=mf.read_resolved_config(allowed / mf.RESOLVED_CONFIG_NAME)["body"]["params"],
        parents=manifest["parents"],
        rights={**manifest["rights"], "train": "deny"},
        write=write,
        measures=json.loads((allowed / mf.MEASURES_NAME).read_text()),
    )


def make_tokenizer_line(
    out: Path,
    snap: Path,
    *,
    name: str = "tiny-tokenizer",
    tamper_probe: bool = False,
    audit_extra: dict[str, Any] | None = None,
) -> Path:
    """ckpt import 의 tokenizer 산출 꼴(docs/tools/ckpt.md §3 ①②) — tokenizer/<파일> + tokenizer-audit.json(tokline-1).
    `audit_extra` = audit 에 더할 선택 칸(예: D2-0716 ② `bos_prefix`) — 없으면 판 11 시험과 바이트 같음."""
    names = [f for f in (*tokline.REQUIRED_FILES, "LICENSE") if (snap / f).is_file()]
    audit = tokline.build_audit(
        {f: snap / f for f in names}, repo=HF_REPO, revision=snap.name, doc_sep_token=DOC_SEP_TOKEN
    )
    if (
        tamper_probe
    ):  # MX-06: 다른 tokenizers 판이 낸 audit 을 흉내(probe 해시 한 개 변조 + line 다시 계산)
        audit["probes"][0]["ids_sha256"] = "0" * 64
        audit["line"] = tokline.line_of(
            audit["semantics_sha256"], audit["special_token_ids"], audit["probes"]
        )
    audit.update(audit_extra or {})

    def write(p: Path) -> None:
        (p / "tokenizer").mkdir()
        for f in names:
            shutil.copyfile(snap / f, p / "tokenizer" / f)
        (p / "tokenizer-audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    return _commit(
        out,
        tool="ckpt",
        name=name,
        type_="tokenizer_line",
        body_params={"repo": HF_REPO, "tamper": tamper_probe},
        parents=[],
        rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
        write=write,
        tokenizer_line=audit["line"],
    )


def training_record(
    task: str, source: str, doc_id: str, unit_key: str | None, q: str, a: str, opts: list[str]
) -> dict[str, Any]:
    letters = "ABCD"
    lines = "\n".join(f"{letters[i]}. {o}" for i, o in enumerate(opts))
    ai = opts.index(a)
    return {
        "id": f"{task}:{doc_id}:{unit_key}",
        "task_name": task,
        "messages": [
            {"role": "user", "content": f"{q}\n{lines}\n답:"},
            {"role": "assistant", "content": f"{letters[ai]}. {a}"},
        ],
        "meta": {
            "source": source,
            "source_doc_id": doc_id,
            "unit_key": unit_key,
            "group_id": f"doc:{doc_id}",
            "split": "train",
            "rule_version": "derive-1",
            "qa": {"question": q, "answer": a},
        },
    }


LAW_DOC = "law:9900012025010199001"
TRAIN_RECORDS = (
    training_record(
        "article_number",
        "law",
        LAW_DOC,
        "제2조",
        "「가상치안질서법」에서 「정의」을(를) 정한 조문은 무엇입니까?",
        "제2조",
        ["제2조", "제5조", "제3조", "제5조의2"],
    ),
    training_record(
        "article_number",
        "law",
        LAW_DOC,
        "제5조",
        "「가상치안질서법」에서 「순찰 기록」을(를) 정한 조문은 무엇입니까?",
        "제5조",
        ["제2조", "제5조", "제3조", "제5조의2"],
    ),
    training_record(
        "article_number",
        "law",
        LAW_DOC,
        "제5조의2",
        "「가상치안질서법」에서 「기록의 보존」을(를) 정한 조문은 무엇입니까?",
        "제5조의2",
        ["제2조", "제5조", "제5조의2", "제3조"],
    ),
)
#: 평가 문항과 같은 질문+정답(MX-02 — 차단목록에 걸려 빠져야 함). 시험이 이 레코드를 블록 대상 평가 문항으로도 씀
BLOCKED = TRAIN_RECORDS[2]


def make_training(
    out: Path,
    clean_dir: Path,
    reg_dir: Path,
    *,
    name: str = "law-train",
    records: tuple[dict[str, Any], ...] = TRAIN_RECORDS,
    rights: dict[str, str] | None = None,
) -> Path:
    parents = [
        {"role": "clean", "content_id": mf.read_manifest(clean_dir)["content_id"]},
        {"role": "registry", "content_id": mf.read_manifest(reg_dir)["content_id"]},
    ]

    def write(p: Path) -> None:
        write_sharded(
            p / "records", sorted(records, key=lambda r: r["id"]), 50_000, allow_empty=True
        )

    return _commit(
        out,
        tool="derive",
        name=name,
        type_="training_jsonl",
        body_params={"clean": ref(out, clean_dir, "c"), "registry": ref(out, reg_dir, "r")},
        parents=parents,
        rights=rights or mf.read_manifest(clean_dir)["rights"],
        write=write,
    )


def make_blocklist(
    out: Path,
    reg_dir: Path,
    units: list[dict[str, Any]],
    *,
    items: list[tuple[str, str, str]],
    name: str = "vslice-blocklist",
    norm_version: str = norm.NORM_VERSION,
) -> Path:
    """items = [(문항 id, 질문, 정답)] → 파생 층 두 열쇠씩."""
    derived = []
    for iid, q, a in items:
        for kind, key in norm.keys(q, a).items():
            derived.append({"key": key, "kind": kind, "item_id": iid})
    derived.sort(key=lambda r: r["key"])
    ids = sorted(
        (
            {
                "unit_id": PF.unit_id(u),
                "doc_id": u["doc_id"],
                "item_key": u["item_key"],
                "train_policy": u["train_policy"],
            }
            for u in units
        ),
        key=lambda r: r["unit_id"],
    )
    reg_cid = mf.read_manifest(reg_dir)["content_id"]
    # 보존 목록 v0.1 에 매단 차단목록은 pbench final 이 두 산출을 같은 입력으로 냄 — blocklist.json.inputs = registry.json.inputs
    # (mix.md §18.1 끝 D2-0528 ② 「같은 실행」 판정 재료, 회차 M5 — 실산출 pbench/blocklist-v01·id-registry-v01 과 같은 모양)
    rj = reg_dir / "registry.json"
    rhead = json.loads(rj.read_text(encoding="utf-8")) if rj.is_file() else {}
    inputs = (
        rhead["inputs"]
        if rhead.get("version") == "v0.1"
        else [{"role": "registry", "content_id": reg_cid}]
    )

    def write(p: Path) -> None:
        head = {
            "norm_version": norm_version,
            "key_rule": "sha256(norm(question)) · sha256(norm(question) + ␞ + norm(answer))",
            "layers": {"ids": len(ids), "derived": len(derived)},
            "inputs": inputs,
        }
        (p / "blocklist.json").write_text(
            json.dumps(head, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        write_sharded(p / "ids", ids, 50_000, allow_empty=True)
        write_sharded(p / "derived", derived, 50_000, allow_empty=True)

    return _commit(
        out,
        tool="pbench",
        name=name,
        type_="blocklist",
        body_params={"registry": ref(out, reg_dir, "r"), "norm": norm_version},
        parents=[{"role": "registry", "content_id": reg_cid}],
        rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
        write=write,
    )


def run_mix(
    out: Path,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> tuple[int, dict[str, Any] | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"binidx": name},
                "stage": "mix",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pp = os.pathsep.join(filter(None, (str(MIX_SRC), os.environ.get("PYTHONPATH"))))
    e = {**os.environ, "PYTHONPATH": pp, **(env or {})}
    argv = [
        sys.executable,
        "-m",
        "pmodel_mix",
        "cpt",
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=REPO)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr
