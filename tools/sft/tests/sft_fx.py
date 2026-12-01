# SPDX-License-Identifier: Apache-2.0
"""sft 시험 fixture — 계약 타입 꼴(mixed_training_jsonl · checkpoint_hf)의 합성 산출물을 spine API(pmodel_core.manifest)로 쓴다.

- 토크나이저·채팅 틀 = HF 캐시의 Qwen3 판 고정 사본(지시 8B@b968826d — 틀 sha a55ee1b1…, 기반 8B@49e3418f)에서 **토크나이저 파일만** 읽어 복사.
  캐시가 없으면 이 fixture 를 쓰는 시험은 건너뜀. 가중치는 읽지 않는다.
- 모델 = 작은 무작위 Qwen3(어휘는 Qwen3 그대로 151,936 · hidden 16 · 층 2) — train-hf 하위 프로세스(tiny_model.py)가 시드로 만듦.
- 기록 글은 지어낸 것(원천 발췌 없음 · 기출 내용 없음). 같은 인자 → 같은 바이트(content_id).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import zstandard
from pmodel_core import manifest as mf  # noqa: N812

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def _train_py() -> Path:
    """train-hf 인터프리터 — env PMODEL_TRAIN_HF_PYTHON, 없으면 저장소 뿌리와 그 위 폴더에서 envs/train-hf/bin/python 을 찾음
    (격리 작업 사본은 본 저장소 아래 .claude/worktrees/… 에 있어 envs/ 가 위쪽에 있음). 못 찾으면 뿌리 자리(없는 경로 — 시험이 건너뜀)."""
    if os.environ.get("PMODEL_TRAIN_HF_PYTHON"):
        return Path(os.environ["PMODEL_TRAIN_HF_PYTHON"])
    rel = Path("envs") / "train-hf" / "bin" / "python"
    return next((d / rel for d in (ROOT, *ROOT.parents) if (d / rel).is_file()), ROOT / rel)


TRAIN_PY = _train_py()
HF_HUB = Path(os.environ.get("HF_HUB_CACHE") or Path.home() / ".cache" / "huggingface" / "hub")
INSTRUCT_SNAP = (
    HF_HUB / "models--Qwen--Qwen3-8B" / "snapshots" / "b968826d9c46dd6066d109eabc6255188de91218"
)
BASE_SNAP = (
    HF_HUB
    / "models--Qwen--Qwen3-8B-Base"
    / "snapshots"
    / "49e3418fbbbca6ecbdf9608b4d22e5a407081db4"
)
TOK_FILES = ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt")
QWEN3_TEMPLATE_SHA = "a55ee1b1660128b7098723e0abcd92caa0788061051c62d51cbe87d9cf1974d8"
ALLOW = {a: "allow" for a in mf.RIGHT_ACTIONS}
INSTRUCT_DECL = {
    "arch": "qwen3",
    "chat_template": "from_tokenizer",
    "license": "Apache-2.0",
    "released": "2025-04-29",
    "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"},
}
BASE_DECL = {
    "arch": "qwen3",
    "chat_template": "none",
    "license": "Apache-2.0",
    "released": "2025-04-29",
    "thinking": {"default": "none", "off_method": "none", "off_value": None},
}


def have_assets() -> bool:
    return (
        TRAIN_PY.exists()
        and all((INSTRUCT_SNAP / f).is_file() for f in TOK_FILES)
        and all((BASE_SNAP / f).is_file() for f in TOK_FILES)
    )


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
    parents: list[dict[str, str]] | None = None,
    measures: dict[str, Any] | None = None,
    tokenizer_line: str | None = None,
    rights: dict[str, str] | None = None,
) -> Path:
    w = mf.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": "x",
        "command": "make",
        "contract_version": 1,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(
        json.dumps(measures or {}, sort_keys=True), encoding="utf-8"
    )
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": mf.KEY_PREFIX
            + hashlib.sha256((name + json.dumps(params, sort_keys=True)).encode()).hexdigest(),
            "name": name,
            "type": type_,
            "provenance_class": "derived",
            "parents": parents or [],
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


def _zst(rows: list[dict[str, Any]]) -> bytes:
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode(
        "utf-8"
    )
    return zstandard.ZstdCompressor(level=3, write_content_size=True).compress(data)


def record(
    i: int, *, turns: int = 1, system: bool = False, long: int = 0, bucket: str = "domain"
) -> dict[str, Any]:
    """지어낸 지시학습 기록 하나(마지막 줄 「답: …」 꼴 응답). turns = assistant 턴 수, long = 응답에 덧붙일 문장 반복 수."""
    msgs: list[dict[str, str]] = []
    if system:
        msgs.append({"role": "system", "content": "당신은 법령 문답 도우미입니다."})
    for t in range(turns):
        msgs.append(
            {
                "role": "user",
                "content": f"시험 질문 {i}-{t}: 가상의 규정 제{i % 7 + 1}조의 요건은 무엇인가?",
            }
        )
        body = (
            f"가상의 규정 제{i % 7 + 1}조는 요건 {t + 1}개를 둡니다." + " 덧붙임 문장입니다." * long
        )
        msgs.append({"role": "assistant", "content": f"{body}\n답: {'ABCD'[(i + t) % 4]}"})
    return {
        "id": f"rec-{i:05d}",
        "task_name": "fx",
        "messages": msgs,
        "meta": {
            "mix": {
                "bucket": bucket,
                "police": True,
                "generated": False,
                "reading": False,
                "repeat": 0,
                "input": "fx",
            }
        },
    }


def default_records(n: int = 40) -> list[dict[str, Any]]:
    out = []
    for i in range(n):
        out.append(
            record(
                i,
                turns=1 + (i % 3 == 0),
                system=i % 5 == 0,
                bucket=("domain", "general", "safety")[i % 3],
            )
        )
    return out


def make_records(
    out: Path,
    rows: list[dict[str, Any]],
    *,
    name: str = "mix-sft",
    shares_ok: bool = True,
    tool: str = "mix",
    type_: str = "mixed_training_jsonl",
) -> Path:
    rows = sorted(rows, key=lambda r: r["id"])

    def write(p: Path) -> None:
        (p / "records").mkdir()
        (p / "records" / "shard_000000.jsonl.zst").write_bytes(_zst(rows))

    return commit(
        out,
        tool=tool,
        name=name,
        type_=type_,
        params={
            "fx": name,
            "n": len(rows),
            "h": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        },
        write=write,
        measures={
            "mix.shares": {"total": {"ok": shares_ok, "nominal": len(rows), "realized": len(rows)}}
        },
    )


def make_tiny_model(
    dst: Path, *, seed: int = 0, gen_config: dict[str, Any] | None = None, vocab: int = 151936
) -> None:
    """작은 무작위 Qwen3 를 dst(model/ 자리)에 — train-hf 하위 프로세스."""
    r = subprocess.run(
        [
            str(TRAIN_PY),
            "-I",
            str(HERE / "tiny_model.py"),
            str(dst),
            str(seed),
            str(vocab),
            json.dumps(gen_config),
        ],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]


def _line(tok_dir: Path) -> str:
    return "sha256:" + hashlib.sha256((tok_dir / "tokenizer.json").read_bytes()).hexdigest()


def make_ckpt(
    out: Path,
    *,
    name: str,
    model_src: Path,
    tok_src: Path,
    declaration: dict[str, Any] | None,
    gen_config_src: Path | None = None,
    params_n: int = 0,
    family: str = "qwen",
    tok_overrides: dict[str, bytes] | None = None,
) -> Path:
    """checkpoint_hf 꼴(ckpt import 가 내는 칸) — model/ 은 model_src 복사, tokenizer/ 는 tok_src 의 네 파일 복사(덮어쓸 파일은 tok_overrides)."""

    def write(p: Path) -> None:
        shutil.copytree(model_src, p / "model")
        g = p / "model" / "generation_config.json"
        if g.exists():
            g.unlink()
        if gen_config_src is not None:
            shutil.copy2(gen_config_src, g)
        (p / "tokenizer").mkdir()
        for f in TOK_FILES:
            (p / "tokenizer" / f).write_bytes(
                (tok_overrides or {}).get(f) or (tok_src / f).read_bytes()
            )
        line = (
            "sha256:"
            + hashlib.sha256((p / "tokenizer" / "tokenizer.json").read_bytes()).hexdigest()
        )
        (p / "tokenizer-audit.json").write_text(
            json.dumps({"line": line, "probes": []}), encoding="utf-8"
        )
        meta = {
            "format": "hf",
            "arch": "qwen3",
            "model_family": family,
            "params": params_n,
            "dtype": "bf16",
            "init": {"mode": "pretrained", "repo": "fx/tiny", "revision": "0" * 40},
            "tokenizer_line": line,
            "step": 0,
            "tokens_seen": 0,
            "bos": {"add_bos_token": False, "conflict": False, "prefix_ids": []},
        }
        if declaration is not None:
            meta["declaration"] = declaration
        (p / "checkpoint.json").write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")

    tok_line = (
        "sha256:"
        + hashlib.sha256(
            (tok_overrides or {}).get("tokenizer.json") or (tok_src / "tokenizer.json").read_bytes()
        ).hexdigest()
    )
    return commit(
        out,
        tool="ckpt",
        name=name,
        type_="checkpoint_hf",
        params={
            "fx": name,
            "decl": declaration,
            "gen": gen_config_src is not None,
            "fam": family,
            "ov": sorted(tok_overrides or {}),
        },
        write=write,
        tokenizer_line=tok_line,
    )


def bundle(
    out: Path,
    records: Path,
    init: Path,
    chat_source: Path | None,
    *,
    names: dict[str, str] | None = None,
    **over: Any,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "records": ref(out, records),
        "init": ref(out, init),
        "chat_source": ref(out, chat_source) if chat_source is not None else None,
        "lr": 3e-3,
        "epochs": 2,
        "records_per_step": 4,
        "schedule": {"warmup_share": 0.1, "decay": "linear", "floor_share": 0.0},
        "seq_len": 256,
        "seed": 0,
        "gpu_memory_gb": 80,
    }
    params.update(over)
    return {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": names or {"final": "fx-sft", "trace": "fx-sft-trace"},
        "params": params,
    }


def run_cli(
    out: Path,
    run_dir: Path,
    b: dict[str, Any],
    *,
    env: dict[str, str] | None = None,
    extra: list[str] | None = None,
    timeout: int = 1800,
    cmd: str = "train",
) -> subprocess.CompletedProcess:
    """CPU 구동기(cpu_cli_driver.py)로 cli 전 경로 — GPU 없이(device cpu)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile = run_dir.parent / f"{run_dir.name}.params.json"
    pfile.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update(
        {
            "PYTHONPATH": str(ROOT / "tools" / "sft" / "src"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_PROGRESS_BARS": "1",
            "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "2",
            "TOKENIZERS_PARALLELISM": "false",
        }
    )
    e.update(env or {})
    argv = [
        str(TRAIN_PY),
        "-I",
        str(HERE / "cpu_cli_driver.py"),
        cmd,
        "--params",
        str(pfile),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
        *(extra or []),
    ]
    return subprocess.run(
        argv,
        cwd=str(out.parent),
        env=e,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def status(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "status.json").read_text(encoding="utf-8"))


# ───────────────────────── 망각 문항(forgetting_probe — 점검 ⑨, 구현 회차 S2) ─────────────────────────

#: 합성 벤치(이름은 지어낸 것 — 도구는 벤치 이름을 코드에 두지 않음): (이름, part, in_alarm_avg, 문항 수, 순환 수, 보기 수, 여러 토큰 보기)
PROBE_BENCHES = (
    ("syn_a", "forgetting_watch", True, 12, 2, 4, False),
    ("syn_b", "forgetting_watch", True, 12, 2, 4, True),
    ("syn_dev", "domain_watch", True, 12, 2, 4, False),
)
PROBE_BATCH = {
    "engine": "hf",
    "dtype": "float32",  # eval probeflow.batch_doc 이 적는 값(기준 점수 자료형) — 점검 ⑨ (ⅰ) 이 이 꼴로 init 을 따로 잼(cpt.md §15.38)
    "device": "single",
    "rows_per_batch": 8,
    "chunk_lines": 2048,
    "single_token_merge": True,
}


def probe_lines(*, seed: int = 5) -> list[dict[str, Any]]:
    """합성 망각 문항 줄(ref_logprobs 는 자리 채움 — make_probe 가 채움). 토큰 id 는 Qwen3 일반 어휘 안(1000…30000), id 순."""
    import random  # noqa: PLC0415

    rng = random.Random(seed)
    out = []
    for name, part, _avg, n_items, n_rot, k, multi in PROBE_BENCHES:
        for i in range(n_items):
            prompt = [rng.randrange(1000, 30000) for _ in range(rng.randrange(5, 18))]
            g0 = rng.randrange(k)
            for r in range(n_rot):
                opts = [[rng.randrange(1000, 30000)] for _ in range(k)]
                if multi and i % 2 == 0:
                    opts = [[rng.randrange(1000, 30000), o[0]] for o in opts]
                out.append(
                    {
                        "id": f"{name}:{i:03d}:{r}",
                        "part": part,
                        "bench": name,
                        "subset": "s",
                        "item_id": f"{i:03d}",
                        "group_id": f"g{i // 3:03d}" if part == "domain_watch" else f"{i:03d}",
                        "rotation": r,
                        "prompt_ids": [*prompt, 2000 + r],
                        "option_ids": opts,
                        "gold": (g0 + r) % k,
                        "ref_logprobs": [0.0] * k,
                    }
                )
    out.sort(key=lambda ln: ln["id"])
    return out


def model_refs(model_dir: Path, lines: list[dict[str, Any]], tmp: Path) -> list[list[float]]:
    """init 모델로 잰 보기 로그 확률(probe_ref.py — 묶음·채움 없는 독립 구현, train-hf 하위 프로세스·CPU·fp32 — eval 기준 점수와 같은 자료형:
    점검 ⑨ (ⅰ) 이 probe.json.batch.dtype(float32)으로 따로 잼 — cpt.md §15.38 · sft.md ⑨ 〔2026-11-28〕)."""
    tmp.mkdir(parents=True, exist_ok=True)
    src, dst = tmp / "probe_lines.json", tmp / "probe_refs.json"
    src.write_text(json.dumps(lines), encoding="utf-8")
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "2", "HF_HUB_OFFLINE": "1"}
    r = subprocess.run(
        [
            str(TRAIN_PY),
            "-I",
            str(HERE / "probe_ref.py"),
            str(model_dir),
            str(src),
            str(dst),
            "fp32",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(dst.read_text(encoding="utf-8"))


def make_probe(
    out: Path,
    init: Path,
    refs: list[list[float]],
    lines: list[dict[str, Any]],
    *,
    name: str = "probe",
    render: str = "render-3",
    init_cid: str | None = None,
    line: str | None = None,
) -> Path:
    """eval 망각 문항 산출 대역(types forgetting_probe 꼴). init_cid·line·render 는 음성 대조용 덮어쓰기."""
    lines = [dict(ln) for ln in lines]
    for i, ln in enumerate(lines):
        ln["ref_logprobs"] = [float(x) for x in refs[i]]
    im = mf.read_manifest(init)
    tl = line if line is not None else im["tokenizer_line"]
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
            for b in PROBE_BENCHES
        ],
        "excluded_benches": [],
        "tokenizer_line": tl,
        "render": render,
        "init": init_cid if init_cid is not None else im["content_id"],
        "batch": dict(PROBE_BATCH),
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
            "h": hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()[:16],
            "r": hashlib.sha256(
                json.dumps([ln["ref_logprobs"] for ln in lines]).encode()
            ).hexdigest()[:16],
        },
        write=write,
        tokenizer_line=tl,
    )


# ───────────────────────── 생성 채점 결과(eval_results — 정식 멈춤·파일럿 확인, 구현 회차 S4) ─────────────────────────

GEN_CONFIG = {"temperature": 0, "max_tokens": 2048, "seed": 0}


def make_results(
    out: Path,
    *,
    name: str,
    model_cid: str,
    suite: str,
    rewards: dict[str, float],
    render: str = "render-7",
    thinking: str = "off",
    dropped: list[str] | None = None,
    gen_config: dict[str, Any] | None = None,
    task: str = "syn",
) -> Path:
    """eval 생성 채점 산출 대역(types eval_results 꼴 — 이 도구가 읽는 칸: bundle 의 묶음·모델·렌더·생각·추출 규칙·생성 설정·뺀 문항,
    results 의 item_id·reward). suite = 지어낸 묶음 이름(content_id 꼴로 바꿈). 문항 글은 없음(지어낸 id)."""
    suite_cid = "merkle:sha256:" + hashlib.sha256(suite.encode()).hexdigest()
    ids = sorted(rewards)
    rows = [
        {
            "problem_idx": i,
            "repeat": 0,
            "reward": float(rewards[k]),
            "item_id": k,
            "native_id": k,
            "task": task,
        }
        for i, k in enumerate(ids)
    ]
    n = len(rows)
    acc = sum(r["reward"] for r in rows) / n if n else None
    bundle_doc = {
        "derivation_key": "sha256:"
        + hashlib.sha256((name + model_cid + suite).encode()).hexdigest(),
        "eval_suite_content_id": suite_cid,
        "model_content_id": model_cid,
        "harness_version": "eval-3",
        "render": {
            "id": render,
            "thinking": {"mode": thinking, "method": "template_kwarg", "value": "enable_thinking"},
        },
        "extract_ref": "extract-2",
        "gen_config": gen_config or dict(GEN_CONFIG),
        "seeds": [0],
        "scores": {
            task: {"n": n, "accuracy": acc, "accuracy_strict": acc, "ci_low": None, "ci_high": None}
        },
        "chance": {task: 0.25},
        "dropped_items": [{"item_id": d, "reason": "prompt_too_long"} for d in dropped or []],
    }

    def write(d: Path) -> None:
        (d / "results.jsonl").write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
        )
        (d / "bundle.json").write_text(json.dumps(bundle_doc, sort_keys=True), encoding="utf-8")
        (d / "eval_trace.jsonl").write_text(
            json.dumps({"_type": "meta", "derivation_key": bundle_doc["derivation_key"]}) + "\n",
            encoding="utf-8",
        )

    return commit(
        out,
        tool="eval",
        name=name,
        type_="eval_results",
        measures={"eval.determinism": {"batch_invariant": True}},
        params={
            "k": name,
            "m": model_cid,
            "s": suite,
            "h": hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:16],
            "r": render,
            "t": thinking,
            "g": gen_config,
            "x": dropped,
        },
        write=write,
    )


def rewards(n: int, *, right: int, prefix: str = "q") -> dict[str, float]:
    """문항 n 개 가운데 앞 right 개가 맞은 reward 표(지어낸 id)."""
    return {f"{prefix}{i:03d}": 1.0 if i < right else 0.0 for i in range(n)}
