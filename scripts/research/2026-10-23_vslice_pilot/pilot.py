# SPDX-License-Identifier: Apache-2.0
"""세로 한 줄 실제 원천 표본 파일럿 드라이버(data-engineer, 2026-10-23) — 도구를 protocol 1 로 차례로 띄운다.

쓰는 곳: <root>/output(출력 루트 — 실제 output/ 아님), <root>/runs, <root>/hf-home, <root>/pilot_runs.jsonl.
입력: 실제 output/ingest/{law,precedent,admrul}-text/<id> 를 <root>/output/ingest/... 로 심볼릭 링크(읽기만).
값: recipes/police/config.yaml·config/*.yaml 의 세로 한 줄 키(recipe.yaml params_from_config 와 같은 대응).
사용: .venv/bin/python -I pilot.py <root> [--tag run1] [--steps a,b,...]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

REPO = Path("/DATA/police-model")
PY_WS = REPO / ".venv" / "bin" / "python"
PY_HF = REPO / "envs" / "train-hf" / "bin" / "python"
NETBLOCK = REPO / "packages" / "pmodel-testing" / "src" / "pmodel_testing" / "netblock"
HF_SNAP_SRC = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3.5-9B"
TOK_FILES = ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt",
             "chat_template.jinja", "special_tokens_map.json", "LICENSE")
LIMIT = 50

def _base_config(rd) -> dict:
    """config.yaml ⊕ config/*.yaml — recipe.read_base_config 와 같은 합침(pmodel_core 가 없는 환경이면 최상위 절만 합침)."""
    try:
        from pmodel_core.recipe import read_base_config
        return read_base_config(rd)
    except ImportError:
        out: dict = {}
        for p in (rd / "config.yaml", *sorted((rd / "config").glob("*.yaml"))):
            for k, v in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).items():
                out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
        return out


CFG = _base_config(REPO / "recipes/police")


def cfg(key: str):
    x = CFG
    for p in key.split("."):
        x = x[p]
    return json.loads(json.dumps(x))


def setup_root(root: Path) -> None:
    out = root / "output"
    for s in ("law-text", "precedent-text", "admrul-text", "law-raw", "precedent-raw", "admrul-raw"):
        real = REPO / "output" / "ingest" / s
        ids = [d for d in real.iterdir() if (d / "manifest.json").is_file()]
        assert len(ids) == 1, (s, ids)
        dst = out / "ingest" / s / ids[0].name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            dst.symlink_to(ids[0])
    rev = (HF_SNAP_SRC / "refs" / "main").read_text().strip()
    hub = root / "hf-home" / "hub" / "models--Qwen--Qwen3.5-9B"
    snap = hub / "snapshots" / rev
    if not snap.is_dir():
        snap.mkdir(parents=True)
        (hub / "refs").mkdir(exist_ok=True)
        (hub / "refs" / "main").write_text(rev)
        for f in TOK_FILES:
            src = HF_SNAP_SRC / "snapshots" / rev / f
            if src.exists():
                shutil.copyfile(src, snap / f)  # 바이트 사본(가중치는 두지 않음)


def art(root: Path, tool: str, name: str) -> dict:
    nd = root / "output" / tool / name
    ds = sorted(d for d in nd.iterdir() if (d / "manifest.json").is_file()) if nd.is_dir() else []
    # 이 실행의 status 가 가리키는 것을 쓰므로 여기서는 하나만 있어야 함
    if len(ds) != 1:
        raise SystemExit(f"art 모호/없음: {tool}/{name} → {[d.name for d in ds]}")
    m = json.loads((ds[0] / "manifest.json").read_text(encoding="utf-8"))
    return {"ref": f"art://{tool}/{name}@v{m['version']}", "content_id": m["content_id"],
            "path": f"<output>/{tool}/{name}/{ds[0].name}"}


def art_from_status(root: Path, ref: str) -> dict:
    tool, name, id12 = ref.split("/")[-3:]
    d = root / "output" / tool / name / id12
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    return {"ref": f"art://{tool}/{name}@v{m['version']}", "content_id": m["content_id"],
            "path": f"<output>/{tool}/{name}/{id12}"}


class Driver:
    def __init__(self, root: Path, tag: str):
        self.root = root
        self.tag = tag
        self.arts: dict[str, dict] = {}   # 역할키 → art param
        self.log = root / "pilot_runs.jsonl"
        self.resume = False

    def env(self, tool: str, extra: dict | None) -> dict:
        e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
        e["PYTHONPATH"] = os.pathsep.join([str(REPO / "tools" / tool / "src"), str(NETBLOCK)])
        e.update({"PMODEL_OUTPUT": str(self.root / "output"), "HF_HUB_OFFLINE": "1",
                  "TRANSFORMERS_OFFLINE": "1", "UV_OFFLINE": "1",
                  "PMODEL_NETBLOCK_LOG": str(self.root / "netblock.log"),
                  "HF_HOME": str(self.root / "hf-home")})
        e.pop("HF_HUB_CACHE", None)
        if tool in ("ckpt", "cpt", "eval"):
            e["CUDA_VISIBLE_DEVICES"] = "1"
        e.update(extra or {})
        return e

    def run(self, key: str, tool: str, command: str, params: dict, outputs: dict, *,
            py: Path | None = None, precheck_only: bool = False, extra_env: dict | None = None) -> dict:
        rd = self.root / "runs" / self.tag / key
        if self.resume and not precheck_only:
            for n in ("status.sample.json", "status.json"):
                if (rd / n).is_file():
                    st = json.loads((rd / n).read_text(encoding="utf-8"))
                    if st.get("state") == "completed":
                        for role in outputs:
                            if isinstance(st.get(role), str):
                                self.arts[f"{key}:{role}"] = art_from_status(self.root, st[role])
                        print(f"[{self.tag}] {key}: 이미 끝 — 건너뜀", flush=True)
                        return {}
        if rd.exists():
            shutil.rmtree(rd)
        rd.mkdir(parents=True)
        bundle = {"bundle_version": 1, "params": params, "outputs": outputs,
                  "stage": f"pilot_{key}", "run_id": f"{self.tag}-{key}", "origin": {}, "recipe": None}
        (rd / "params.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        py = py or (PY_HF if tool in ("ckpt", "cpt", "eval") else PY_WS)
        argv = ["/usr/bin/time", "-f", "%e %M", "-o", str(rd / "time.txt"), str(py), "-m", f"pmodel_{tool}",
                command, "--params", str(rd / "params.json"), "--out", str(self.root / "output"), "--run-dir", str(rd)]
        if precheck_only:
            argv.append("--precheck-only")
        t0 = time.time()
        p = subprocess.run(argv, cwd=REPO, env=self.env(tool, extra_env), capture_output=True, text=True)
        wall = time.time() - t0
        (rd / "stdout.txt").write_text(p.stdout, encoding="utf-8")
        (rd / "stderr.txt").write_text(p.stderr, encoding="utf-8")
        try:
            t_e, t_m = (rd / "time.txt").read_text().split()[-2:]
            rss_mb = int(t_m) / 1024
        except Exception:
            rss_mb = None
        st = None
        for n in ("status.sample.json", "status.json"):
            if (rd / n).is_file():
                st = json.loads((rd / n).read_text(encoding="utf-8"))
                break
        rec = {"tag": self.tag, "key": key, "tool": tool, "command": command, "rc": p.returncode,
               "wall": round(wall, 2), "peak_rss_mb": rss_mb, "status": st, "precheck_only": precheck_only,
               "stderr_tail": p.stderr[-1500:]}
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"[{self.tag}] {key}: rc={p.returncode} {wall:.1f}s rss={rss_mb and round(rss_mb)}MB "
              f"state={st and st.get('state')} err={st and st.get('error_type')} cached={st and st.get('cached')}", flush=True)
        if st:
            for role in outputs:
                if isinstance(st.get(role), str):
                    self.arts[f"{key}:{role}"] = art_from_status(self.root, st[role])
        return rec

    def a(self, k: str) -> dict:
        if k not in self.arts:
            raise SystemExit(f"앞 단계 산출 없음: {k}")
        return self.arts[k]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--tag", default="run1")
    ap.add_argument("--stop-after", default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int, default=LIMIT)
    a = ap.parse_args()
    root = Path(a.root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    setup_root(root)
    d = Driver(root, a.tag)
    d.resume = a.resume
    text = {s: art(root, "ingest", f"{s}-text") for s in ("law", "precedent", "admrul")}
    L = {"limit": a.limit}

    def stop(k):
        if a.stop_after == k:
            sys.exit(0)

    # 1 holdout_ids
    d.run("ids", "pbench", "ids", {
        "text": [text["law"], text["precedent"], text["admrul"]],
        "time_split_after": cfg("holdout.recent_precedent_after"),
        "item_sampling": cfg("holdout.statute_qa_sampling"),
        "regroup_keys": cfg("holdout.regroup_unit"),
        "source_doc_policy": cfg("holdout.source_doc_policy"), **L}, {"id_registry": "id-registry-v0"})
    reg = d.a("ids:id_registry")
    stop("ids")
    # 2 clean
    for s in ("law", "precedent", "admrul"):
        d.run(f"clean_{s}", "prep", "clean", {
            "text": text[s], "registry": reg, "pii_mask": cfg("clean.pii_mask"),
            "pii_keep": cfg("clean.pii_keep"), "box_tables": cfg("clean.box_tables"), **L}, {"clean": f"{s}-clean"})
    stop("clean")
    # 3 derive_bench
    for s in ("law", "precedent"):
        d.run(f"bench_{s}", "derive", "bench", {"clean": d.a(f"clean_{s}:clean"), "registry": reg, **L},
              {"candidates": f"{s}-bench-candidates"})
    # 4 holdout
    d.run("holdout", "pbench", "holdout", {
        "candidates": [d.a("bench_law:candidates"), d.a("bench_precedent:candidates")],
        "registry": reg, "position": cfg("bench.mcq_position"), **L},
        {"suite_easy": "suite-easy-v0", "suite_main": "suite-main-v0", "blocklist": "blocklist-v0"})
    stop("holdout")
    # 5 model_init (전체 — limit 없음)
    d.run("ckpt", "ckpt", "import", {"model": cfg("base_model.models.tiny-wiring")},
          {"checkpoint": "tiny-init", "tokenizer": "tiny-tokenizer"})
    stop("ckpt")
    # 6 baseline — 가짜 엔진(시험 손잡이), workspace 파이썬. 점수는 뜻 없음.
    for tier in ("main", "easy"):
        d.run(f"baseline_{tier}", "eval", "evaluate", {
            "suite": d.a(f"holdout:suite_{tier}"), "model": d.a("ckpt:checkpoint"),
            "position": cfg("bench.mcq_position"), "bootstrap_n": cfg("eval.bootstrap_n"), **L},
            {"results": f"baseline-tiny-{tier}"}, py=PY_WS, extra_env={"PMODEL_EVAL_ENGINE": "fake"})
    stop("baseline")
    # 7 derive train
    for s in ("law", "precedent"):
        d.run(f"train_{s}", "derive", "train", {"clean": d.a(f"clean_{s}:clean"), "registry": reg, **L},
              {"training": f"{s}-train"})
    # 8 mix
    d.run("mix", "mix", "cpt", {
        "corpus": [d.a(f"clean_{s}:clean") for s in ("law", "precedent", "admrul")],
        "derived": [d.a(f"train_{s}:training") for s in ("law", "precedent")],
        "registry": reg, "blocklist": d.a("holdout:blocklist"), "tokenizer": d.a("ckpt:tokenizer"),
        "context_to_cpt": cfg("qa.context_to_cpt"), **L}, {"binidx": "cpt-tiny-binidx"})
    stop("mix")
    # 9 cpt — 사전 점검만(train-hf 에 zstandard 없음)
    d.run("cpt_precheck", "cpt", "train", {
        "train": d.a("mix:binidx"), "init": d.a("ckpt:checkpoint"),
        "schedule": cfg("cpt.tiny_wiring"), "training_method": cfg("base_model.training_method"),
        "gpus": cfg("compute.gpus"), "gpu_memory_gb": cfg("compute.gpu_memory_gb"), **L},
        {"final": "cpt-tiny", "trace": "cpt-tiny-trace"}, precheck_only=True)
    (root / f"arts.{a.tag}.json").write_text(json.dumps(d.arts, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
