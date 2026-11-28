# SPDX-License-Identifier: Apache-2.0
"""cpt·eval 단위 시험 fixture — 계약 타입 꼴(binidx·id_registry·blocklist·eval_suite)의 합성 산출물을 spine API 로 쓴다.

원천 발췌 없음(토큰은 시드 난수, 문장은 지어낸 것). manifest·resolved_config·run_context 는 `pmodel_core.manifest`
(workspace 환경)로 쓴다 — 손으로 흉내 내지 않는다. 같은 인자 → 같은 바이트(content_id).
"""

from __future__ import annotations

import hashlib
import json
import random
import struct
from pathlib import Path
from typing import Any

import zstandard
from ckpt_fx import tokenizer_json
from pmodel_core import manifest as mf  # noqa: N812 — 시험 별칭

ALLOW = {a: "allow" for a in mf.RIGHT_ACTIONS}


def _zst(rows: list[dict[str, Any]]) -> bytes:
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode(
        "utf-8"
    )
    return zstandard.ZstdCompressor(level=3, write_content_size=True).compress(data)


def art_dir(name_dir: Path) -> Path:
    """이름 디렉터리 안의 완성본 하나(manifest.json 이 있는 <id>/). 판 번호 장부 `_versions.jsonl`·`_aliases.json` 같은 파일은 건너뜀 —
    디렉터리 나열 순서는 파일 시스템마다 달라(서버 이전 뒤 `_versions.jsonl` 이 먼저 나와 read_manifest 가 None — D2-0773) `next(iterdir())` 를 쓰지 않음."""
    got = sorted(d for d in name_dir.iterdir() if d.is_dir() and (d / "manifest.json").is_file())
    assert len(got) == 1, f"{name_dir}: 완성본이 하나가 아님 {got}"
    return got[0]


def ref(out: Path, art: Path) -> dict[str, str]:
    m = mf.read_manifest(art)
    return {
        "ref": f"art://{art.parts[-3]}/{art.parts[-2]}@test",
        "content_id": m["content_id"],
        "path": "<output>/" + art.relative_to(out).as_posix(),
    }


def commit(
    out: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    params: dict[str, Any],
    write,
    parents: list[dict[str, str]],
    rights: dict[str, str] | None = None,
    measures: dict[str, Any] | None = None,
    tokenizer_line: str | None = None,
    command: str = "make",
) -> Path:
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": name.split("-")[-1] or "x",
        "command": command,
        "contract_version": 1,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(
        json.dumps(measures or {}, sort_keys=True), encoding="utf-8"
    )
    final = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": mf.KEY_PREFIX
            + hashlib.sha256((name + json.dumps(params, sort_keys=True)).encode()).hexdigest(),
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
            "params_hash": mf.params_hash(params),
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": tokenizer_line,
            "chat_line": None,
            "rights": rights or ALLOW,
            "measures": mf.MEASURES_NAME,
        }
    )
    return final


def make_registry(out: Path, *, exclude_doc: list[str] = (), name: str = "ids") -> Path:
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
            for d in exclude_doc
        ),
        key=lambda u: u["unit_id"],
    )

    def write(p: Path) -> None:
        (p / "units").mkdir()
        if units:
            (p / "units" / "shard_000000.jsonl.zst").write_bytes(_zst(units))
        (p / "registry.json").write_text(
            json.dumps(
                {
                    "version": "v0",
                    "purpose": "wiring",
                    "rules_version": "test",
                    "seed": 0,
                    "regroup_keys": [],
                    "sources": ["precedent"],
                    "inputs": [],
                    "counts": {"time_split": len(units)},
                },
                sort_keys=True,
            )
        )

    return commit(
        out,
        tool="pbench",
        name=name,
        type_="id_registry",
        params={"limit": None, "fx": list(exclude_doc)},
        write=write,
        parents=[],
        command="ids",
    )


def make_blocklist(out: Path, *, name: str = "block") -> Path:
    def write(p: Path) -> None:
        (p / "ids").mkdir()
        (p / "derived").mkdir()
        (p / "blocklist.json").write_text(
            json.dumps(
                {
                    "norm_version": "norm-1",
                    "key_rule": "test",
                    "layers": {"ids": 0, "derived": 0},
                    "inputs": [],
                }
            )
        )

    return commit(
        out,
        tool="pbench",
        name=name,
        type_="blocklist",
        params={"limit": None},
        write=write,
        parents=[],
        command="holdout",
    )


def _idx(lengths: list[int]) -> bytes:
    n = len(lengths)
    ptr, acc = [], 0
    for x in lengths:
        ptr.append(acc)
        acc += 4 * x
    return (
        b"MMIDIDX\x00\x00"
        + struct.pack("<Q", 1)
        + struct.pack("<B", 4)
        + struct.pack("<QQ", n, n + 1)
        + struct.pack(f"<{n}i", *lengths)
        + struct.pack(f"<{n}q", *ptr)
        + struct.pack(f"<{n + 1}q", *range(n + 1))
    )


def synth_docs(
    seed: int, n_docs: int, *, vocab: int, eos: int, mean_len: int = 300
) -> list[list[int]]:
    """Zipf 꼴 난수 토큰 문서(배울 수 있는 분포 — 손실이 내려감). 원천 발췌 없음."""
    rng = random.Random(seed)
    pool = [i for i in range(min(vocab, 4000)) if i != eos]
    weights = [1.0 / (r + 1) for r in range(len(pool))]
    docs = []
    for _ in range(n_docs):
        n = max(2, int(rng.expovariate(1.0 / mean_len)))
        docs.append(rng.choices(pool, weights, k=n) + [eos])
    return docs


def make_binidx(
    out: Path,
    *,
    registry: Path | None,
    blocklist: Path | None,
    tokenizer_line: str,
    eos: int,
    vocab: int,
    datasets: dict[str, list[list[int]]],
    doc_ids: dict[str, list[str]] | None = None,
    rights: dict[str, str] | None = None,
    residual: int | None = 0,
    name: str = "binidx",
    blend_line: str | None = None,
    break_eos: bool = False,
    bos_prefix: list[int] | None = None,
    docs_without_prefix: bool = False,
) -> Path:
    """`bos_prefix`(판 5 — 문서 머리 BOS 접두) 가 주어지면 blend.json 에 칸을 적고 문서마다 앞에 붙임(`docs_without_prefix` = 칸만 적고 문서에는 안 붙임 — 음성 대조)."""
    doc_ids = doc_ids or {
        ds: [f"{ds}:{i:04d}" for i in range(len(docs))] for ds, docs in datasets.items()
    }
    total = sum(len(d) for docs in datasets.values() for d in docs)

    def write(p: Path) -> None:
        (p / "data").mkdir()
        rows, dsl = [], []
        for ds, docs in datasets.items():
            docs = [list(d) for d in docs]
            if bos_prefix and not docs_without_prefix:
                docs = [[*bos_prefix, *d] for d in docs]
            if break_eos:
                docs[0][-1] = 0
            flat = [t for d in docs for t in d]
            (p / "data" / f"{ds}.bin").write_bytes(struct.pack(f"<{len(flat)}i", *flat))
            (p / "data" / f"{ds}.idx").write_bytes(_idx([len(d) for d in docs]))
            tok = sum(len(d) for d in docs)
            dsl.append(
                {
                    "name": ds,
                    "path": f"data/{ds}",
                    "weight": tok / total,
                    "docs": len(docs),
                    "tokens": tok,
                    "parent_role": "corpus",
                    "doc_role": "corpus",
                }
            )
            rows += [
                {
                    "dataset": ds,
                    "index": i,
                    "doc_id": doc_ids[ds][i],
                    "tokens": len(d),
                    "doc_role": "corpus",
                }
                for i, d in enumerate(docs)
            ]
        (p / "blend.json").write_text(
            json.dumps(
                {
                    "format": "megatron-mmidx-1",
                    "dtype": "int32",
                    "tokenizer_line": blend_line or tokenizer_line,
                    "doc_sep_id": eos,
                    **({"bos_prefix_ids": bos_prefix} if bos_prefix is not None else {}),
                    "seq_len_hint": None,
                    "phase": "cpt",
                    "datasets": dsl,
                },
                sort_keys=True,
                indent=1,
            )
        )
        (p / "docs.jsonl.zst").write_bytes(_zst(rows))

    params: dict[str, Any] = {"context_to_cpt": False, "limit": None, "vocab": vocab}
    parents = []
    for role, art in (("registry", registry), ("blocklist", blocklist)):
        if art is not None:
            params[role] = ref(out, art)
            parents.append({"role": role, "content_id": params[role]["content_id"]})
    measures = (
        {} if residual is None else {"mix.blocklist_residual": residual, "mix.blocklist_dropped": 0}
    )
    return commit(
        out,
        tool="mix",
        name=name,
        type_="binidx",
        params=params,
        write=write,
        parents=parents,
        rights=rights,
        measures=measures,
        tokenizer_line=tokenizer_line,
        command="cpt",
    )


def make_suite(
    out: Path,
    *,
    tier: str = "main",
    items: list[dict[str, Any]] | None = None,
    name: str = "suite",
    rights: dict[str, str] | None = None,
) -> Path:
    items = sorted(items if items is not None else default_items(), key=lambda it: it["id"])
    tasks: dict[str, dict[str, Any]] = {}
    for it in items:
        tasks.setdefault(
            it["task"],
            {"n": 0, "scoring": "choice", "position_counts": [0] * len(it["prompt"]["options"])},
        )
        tasks[it["task"]]["n"] += 1
        tasks[it["task"]]["position_counts"][it["answer"]["choice_index"]] += 1

    def write(p: Path) -> None:
        (p / "items").mkdir()
        if items:
            (p / "items" / "shard_000000.jsonl.zst").write_bytes(_zst(items))
        (p / "access.json").write_text(json.dumps({"tier": tier}))
        (p / "suite.json").write_text(
            json.dumps(
                {
                    "tier": tier,
                    "suite_rules_version": "test",
                    "seed": 0,
                    "tasks": tasks,
                    "inputs": [],
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )

    return commit(
        out,
        tool="pbench",
        name=name,
        type_="eval_suite",
        params={"limit": None, "tier": tier},
        write=write,
        parents=[],
        rights=rights,
        command="holdout",
    )


def _item(
    i: int, task: str, question: str, options: list[str], c: int, exposure: str
) -> dict[str, Any]:
    return {
        "id": f"{task}:fx{i:03d}:u1",
        "task": task,
        "item_origin": "derived",
        "record_source": "synthetic",
        "reviewed_by": None,
        "source": "law",
        "source_doc_id": f"fx{i:03d}",
        "unit_key": "u1",
        "group_id": f"g{i}",
        "prompt": {
            "question": question,
            "options": [{"text": o, "key": str(j)} for j, o in enumerate(options)],
        },
        "answer": {"choice_index": c, "text": options[c]},
        "scoring": "choice",
        "exposure": {"question": "blocked", "source_text": exposure},
    }


def default_items(n_main: int = 6) -> list[dict[str, Any]]:
    """지어낸 4지 문항(조문 번호 맞히기 꼴·판시사항 극성 꼴)."""
    out = []
    for i in range(n_main):
        if i % 2 == 0:
            out.append(
                _item(
                    i,
                    "article_number",
                    f"가상법 제{i + 1}장의 「가상 의무」를 정한 조문은?",
                    [f"제{i + 2}조", f"제{i + 3}조", f"제{i + 4}조", f"제{i + 5}조"],
                    i % 4,
                    "in_training",
                )
            )
        else:
            out.append(
                _item(
                    i,
                    "holding_polarity",
                    f"가상 사건 {i} 의 판시는 청구를 어떻게 보았나?",
                    ["인용", "기각", "각하", "일부 인용"],
                    (i + 1) % 4,
                    "held_out",
                )
            )
    return out


def make_fake_checkpoint(
    out: Path,
    *,
    line: str,
    vocab: int = 258,
    eos: int = 257,
    name: str = "fake-init",
    params: int = 140_000,
    meta_extra: dict[str, Any] | None = None,
) -> Path:
    """엔진 없이 시작 전 검사만 볼 때 쓰는 체크포인트 꼴(가중치는 머리만 있는 빈 safetensors — 엔진 대조는 하지 않음)."""

    def write(p: Path) -> None:
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(
            json.dumps(
                {
                    "architectures": ["Qwen3ForCausalLM"],
                    "model_type": "qwen3",
                    "vocab_size": vocab,
                    "hidden_size": 32,
                    "num_hidden_layers": 1,
                    "max_position_embeddings": 128,
                }
            )
        )
        hdr = json.dumps({"__metadata__": {"format": "pt"}}).encode()
        (p / "model" / "model.safetensors").write_bytes(struct.pack("<Q", len(hdr)) + hdr)
        (p / "tokenizer").mkdir()
        (p / "tokenizer" / "tokenizer.json").write_text(
            json.dumps(tokenizer_json(), ensure_ascii=False)
        )
        (p / "tokenizer" / "tokenizer_config.json").write_text(
            json.dumps({"eos_token": "<|im_end|>"})
        )
        # 바이트 토크나이저라 probe id = UTF-8 바이트(tokline-1 의 ids_sha256 정의 그대로)
        ids = list("경찰 x".encode())
        h = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
        audit = {"line": line, "doc_sep_id": eos, "probes": [{"text": "경찰 x", "ids_sha256": h}]}
        (p / "tokenizer-audit.json").write_text(json.dumps(audit, ensure_ascii=False))
        (p / "checkpoint.json").write_text(
            json.dumps(
                {
                    "format": "hf",
                    "arch": "qwen3",
                    "model_family": "tiny-test",
                    "params": params,
                    "dtype": "bf16",
                    "init": {"mode": "random", "seed": 0},
                    "tokenizer_line": line,
                    "step": 0,
                    "tokens_seen": 0,
                    **(meta_extra or {}),
                }
            )
        )

    return commit(
        out,
        tool="ckpt",
        name=name,
        type_="checkpoint_hf",
        params={"fx": True},
        write=write,
        parents=[],
        tokenizer_line=line,
        command="import",
    )


def cpt_bundle(
    out: Path,
    train: Path,
    init: Path,
    *,
    budget_tokens: int = 40_000,
    seq_len: int = 64,
    micro_batch: int = 4,
    limit: int | None = None,
    gpu_memory_gb: int = 80,
    seed: int = 0,
    names: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": names or {"final": "tiny-cpt", "trace": "tiny-cpt-trace"},
        "params": {
            "train": ref(out, train),
            "init": ref(out, init),
            "engine": "hf",
            "schedule": {
                "budget_tokens": budget_tokens,
                "seq_len": seq_len,
                "micro_batch": micro_batch,
                "grad_accum": 1,
                "lr_peak": 3e-3,
                "warmup_steps": 5,
                "decay": "linear_to_zero",
                "seed": seed,
                "dtype": "bf16",
            },
            "training_method": "full",
            "gpus": 1,
            "gpu_memory_gb": gpu_memory_gb,
            "limit": limit,
        },
    }


# ───────────────────────── 망각 문항(forgetting_probe — 구현 회차 C5) ─────────────────────────

#: 합성 벤치(이름은 지어낸 것 — 도구는 벤치 이름을 코드에 두지 않음): (이름, part, in_alarm_avg, 문항 수, 순환 수, 보기 수, 여러 토큰 보기 섞기)
PROBE_BENCHES = (
    ("syn_a", "forgetting_watch", True, 24, 2, 4, False),
    ("syn_b", "forgetting_watch", True, 24, 2, 4, True),
    ("syn_law", "forgetting_watch", False, 10, 2, 4, False),
    ("syn_dev", "domain_watch", True, 24, 2, 4, False),
)
PROBE_BATCH = {
    "engine": "hf",
    "dtype": "float32",
    "device": "single",
    "rows_per_batch": 8,
    "chunk_lines": 2048,
    "order": "줄 id 순으로 chunk_lines 줄씩 한 묶음 → 묶음 안 요청(줄마다 보기 순) → 순전파 줄(한 토큰 이어쓰기는 같은 프롬프트끼리 한 줄) → (줄 길이, 첫 요청 번호) 순 → rows_per_batch 줄씩 오른쪽 채움",
    "single_token_merge": True,
}


def probe_lines(*, seed: int = 5, benches=PROBE_BENCHES, parts=None) -> list[dict[str, Any]]:
    """합성 망각 문항 줄(ref_logprobs 는 자리 채움 0 — make_probe 가 채움). 토큰은 바이트 토크나이저 안(10…250), id 순."""
    rng = random.Random(seed)
    out = []
    for name, part, _avg, n_items, n_rot, k, multi in benches:
        if parts is not None and part not in parts:
            continue
        for i in range(n_items):
            prompt = [rng.randrange(10, 250) for _ in range(rng.randrange(5, 18))]
            g0 = rng.randrange(k)
            for r in range(n_rot):
                opts = [[65 + j] for j in range(k)]
                if multi and i % 2 == 0:
                    opts = [[32, 65 + j] for j in range(k)]
                out.append(
                    {
                        "id": f"{name}:{i:03d}:{r}",
                        "part": part,
                        "bench": name,
                        "subset": "s",
                        "item_id": f"{i:03d}",
                        "group_id": f"g{i // 3:03d}" if part == "domain_watch" else f"{i:03d}",
                        "rotation": r,
                        "prompt_ids": [*prompt, 58 + r],
                        "option_ids": opts,
                        "gold": (g0 + r) % k,
                        "ref_logprobs": [0.0] * k,
                    }
                )
    out.sort(key=lambda ln: ln["id"])
    return out


def make_probe(
    out: Path,
    init: Path,
    *,
    name: str = "probe",
    lines: list[dict[str, Any]] | None = None,
    refs: list[list[float]] | None = None,
    benches=PROBE_BENCHES,
    init_cid: str | None = None,
    line: str | None = None,
    batch: dict[str, Any] | None = None,
) -> Path:
    """eval 망각 문항 산출 대역(types forgetting_probe 꼴). refs = 줄마다 init 의 보기 로그 확률(없으면 정답 자리를 앞세운 가짜 값 —
    precheck 만 보는 빠른 시험용). init_cid·line 은 음성 대조(다른 init·다른 토크나이저)용 덮어쓰기."""
    lines = [dict(ln) for ln in (lines if lines is not None else probe_lines(benches=benches))]
    for i, ln in enumerate(lines):
        k = len(ln["option_ids"])
        ln["ref_logprobs"] = (
            [float(x) for x in refs[i]]
            if refs is not None
            else [-1.0 - 0.1 * ((j - ln["gold"]) % k) for j in range(k)]
        )
    im = mf.read_manifest(init)
    tl = line if line is not None else im["tokenizer_line"]
    present = {ln["bench"] for ln in lines}
    doc = {
        "benches": [
            {
                "name": b[0],
                "part": b[1],
                "subset_rule": "synthetic",
                "items": sum(1 for ln in lines if ln["bench"] == b[0]),
                "in_alarm_avg": b[2],
                "qc_ref": None,
            }
            for b in benches
            if b[0] in present
        ],
        "excluded_benches": [],
        "tokenizer_line": tl,
        "render": "render-1",
        "init": init_cid if init_cid is not None else im["content_id"],
        "batch": batch if batch is not None else dict(PROBE_BATCH),
        "items": len(lines),
    }

    def write(d: Path) -> None:
        (d / "probe.json").write_text(
            json.dumps(doc, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
        (d / "records").mkdir()
        (d / "records" / "shard_000000.jsonl.zst").write_bytes(_zst(lines))

    return commit(
        out,
        tool="eval",
        name=name,
        type_="forgetting_probe",
        params={
            "k": name,
            "n": len(lines),
            "h": hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()[:16],
            "r": hashlib.sha256(
                json.dumps([ln["ref_logprobs"] for ln in lines]).encode()
            ).hexdigest()[:16],
        },
        write=write,
        parents=[],
        tokenizer_line=tl,
        command="probe",
    )


def model_refs(
    init: Path, lines: list[dict[str, Any]], *, dtype: str, tmp: Path
) -> list[list[float]]:
    """init 모델로 잰 보기 로그 확률(tests/probe_ref.py — 묶음·채움 없는 독립 구현, train-hf 하위 프로세스·CPU)."""
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    from ckpt_fx import TRAIN_PY  # noqa: PLC0415

    tmp.mkdir(parents=True, exist_ok=True)
    src, dst = tmp / "probe_lines.json", tmp / "probe_refs.json"
    src.write_text(json.dumps(lines), encoding="utf-8")
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "2", "HF_HUB_OFFLINE": "1"}
    r = subprocess.run(
        [
            str(TRAIN_PY),
            "-P",
            str(Path(__file__).resolve().parent / "probe_ref.py"),
            str(init / "model"),
            str(src),
            str(dst),
            dtype,
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(dst.read_text(encoding="utf-8"))
