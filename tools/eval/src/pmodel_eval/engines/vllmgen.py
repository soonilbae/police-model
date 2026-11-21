# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — vllm·torch·transformers 는 엔진 작업 프로세스 안에서만 import(도구 본체·시험은 GPU 라이브러리 없이 import 됨) · 작업 프로세스는 표준 출력으로 답함
"""vLLM 생성 엔진 감싸개 — 생성 채점 render-7(docs/tools/eval.md §27.2). 실행 이미지 containers/infer-vllm(respgen 과 같은 이미지·같은 짜임 —
respgen engines/vllm.py 를 eval 쪽에 맞춰 옮긴 것: 도구끼리 import 하지 않음).

도구 본체는 엔진 라이브러리를 import 하지 않는다. 엔진은 **작업 프로세스**(`python -m pmodel_eval.engines.vllmgen --worker`)에서 돌고,
루프백만 있는 네트워크 이름공간에서 뜬다(지금 이름공간이 lo 뿐이면 그대로, 아니면 `unshare -rn`). 환경 HF_HUB_OFFLINE=1·TRANSFORMERS_OFFLINE=1.
주고받기 = 표준 입출력 JSON 줄 하나씩 {op, …} → {ok, result | error}.

결정 조건: 탐욕(온도 0)·고정 씨앗·텐서 병렬 1·max_num_seqs = 배치(GEN_BATCH_V1 — 호출마다 그 수 이하)·접두 캐시 끔·배치 불변 모드(엔진이 알면).
렌더 = 체크포인트 토크나이저의 채팅 틀(transformers apply_chat_template, add_generation_prompt) + 등록부 선언의 생각 끄기(틀 인자·시스템 턴).
프롬프트 토큰 = 렌더 글을 특수 토큰 추가 없이 인코딩 + 체크포인트 BOS 접두(이미 머리에 있으면 붙이지 않음 — 두 번 붙는 사고 방지).

★ V1 상태: GPU·모델 없이 작성했다(회차 지시 — GPU 사용·내려받기 금지). 실모델 1회 시험은 「GPU/모델 대기」.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ..genscore import Gen

KEEP_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "CUDA_VISIBLE_DEVICES", "PYTHONPATH", "TMPDIR")
OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "VLLM_NO_USAGE_STATS": "1",
    "DO_NOT_TRACK": "1",
}
PIN_DISTS = ("vllm", "torch", "transformers")


def network_mode(sys_class_net: str | Path = "/sys/class/net") -> str | None:
    """루프백만 있는 이름공간에서 작업 프로세스를 띄울 방법: "current" | "unshare" | None(못 띄움)."""
    try:
        devs = sorted(os.listdir(sys_class_net))
    except OSError:
        devs = []
    if devs and all(d == "lo" for d in devs):
        return "current"
    if shutil.which("unshare") and shutil.which("ip"):
        try:
            r = subprocess.run(
                ["unshare", "-rn", "sh", "-c", "ip link set lo up && true"],
                capture_output=True,
                timeout=20,
                check=False,
            )
            if r.returncode == 0:
                return "unshare"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def gpu_info() -> list[dict[str, Any]]:
    """보이는 GPU [{index, total_mb}] — nvidia-smi 조회만(GPU 를 쓰지 않음). 없으면 []."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    vis = os.environ.get("CUDA_VISIBLE_DEVICES")
    allow = None if vis is None else {x.strip() for x in vis.split(",") if x.strip()}
    out = []
    for line in r.stdout.strip().splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) == 2 and (allow is None or parts[0] in allow):
            out.append({"index": int(parts[0]), "total_mb": int(parts[1])})
    return out


class VllmGenerator:
    """작업 프로세스 쪽 vLLM 을 부르는 겉껍데기 — genscore.GenEngine 규약."""

    name = "vllm"

    def __init__(
        self,
        *,
        model_dir: Path,
        tokenizer_dir: Path,
        template_kwargs: Mapping[str, Any],
        bos_prefix: Sequence[int],
        batch: int,
        seed: int,
        max_tokens: int,
        mode: str,
    ) -> None:
        self.batch, self.seed, self.max_tokens = batch, seed, max_tokens
        cmd = [sys.executable, "-m", "pmodel_eval.engines.vllmgen", "--worker"]
        if mode == "unshare":
            cmd = ["unshare", "-rn", "sh", "-c", 'ip link set lo up && exec "$0" "$@"', *cmd]
        env = {k: v for k, v in os.environ.items() if k in KEEP_ENV}
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(Path(__file__).resolve().parents[2]), env.get("PYTHONPATH")])
        )
        env.update(OFFLINE_ENV)
        self._p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True, encoding="utf-8"
        )
        self._info: dict[str, Any] = self._call(
            "init",
            model_dir=str(model_dir),
            tokenizer_dir=str(tokenizer_dir),
            seed=seed,
            batch=batch,
            max_new=max_tokens,
            template_kwargs=dict(template_kwargs),
            bos_prefix=list(bos_prefix),
        )
        self.determinism: dict[str, Any] = {
            "engine": "vllm",
            "temperature": 0,
            "seed": seed,
            "batch": batch,
            "tensor_parallel": 1,
            "prefix_caching": False,
            "batch_invariant": self._info["batch_invariant"],
            "ok": bool(self._info["batch_invariant"]),
            "scope": "같은 기계·같은 배치 크기에서만 결정적(eval.md §14.2)",
        }

    def _call(self, op: str, **kw: Any) -> Any:
        assert self._p.stdin is not None and self._p.stdout is not None
        self._p.stdin.write(json.dumps({"op": op, **kw}, ensure_ascii=False) + "\n")
        self._p.stdin.flush()
        line = self._p.stdout.readline()
        if not line:
            raise RuntimeError(
                f"vLLM 작업 프로세스가 응답 없이 끝났습니다(op {op}, 끝 코드 {self._p.poll()})"
            )
        r = json.loads(line)
        if not r.get("ok"):
            raise RuntimeError(f"vLLM 작업 프로세스 오류(op {op}): {r.get('error')}")
        return r["result"]

    def versions(self) -> dict[str, str]:
        return dict(self._info["versions"])

    def render(self, msgs: Sequence[Mapping[str, str]]) -> str:
        return str(self._call("render", messages=[dict(m) for m in msgs]))

    def render_many(self, many: Sequence[Sequence[Mapping[str, str]]]) -> list[str]:
        return [
            str(x) for x in self._call("render_many", many=[[dict(m) for m in ms] for ms in many])
        ]

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [int(x) for x in self._call("count_many", texts=list(texts))]

    def generate(self, prompts: Sequence[str]) -> list[Gen]:
        out: list[Gen] = []
        for i in range(0, len(prompts), self.batch):
            rows = self._call("generate", prompts=list(prompts[i : i + self.batch]))
            out += [Gen(r["text"], int(r["n_tokens"]), bool(r["truncated"])) for r in rows]
        return out

    def peak_gpu_mb(self) -> float | None:
        v = self._call("peak")
        return None if v is None else float(v)

    def close(self) -> None:
        if self._p.poll() is None:
            with contextlib.suppress(RuntimeError, OSError, ValueError):
                self._call("close")
            self._p.wait(timeout=120)


# ───────────────────────────── 작업 프로세스 ─────────────────────────────


class _Worker:
    def __init__(self, req: Mapping[str, Any]) -> None:
        os.environ.setdefault("VLLM_BATCH_INVARIANT", "1")
        import torch
        import transformers
        import vllm
        from vllm import envs as venvs

        self.torch = torch
        self.batch_invariant = bool(getattr(venvs, "VLLM_BATCH_INVARIANT", False))
        self.versions = {
            "vllm": vllm.__version__,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
        }
        self.tok = transformers.AutoTokenizer.from_pretrained(
            req["tokenizer_dir"], local_files_only=True
        )
        self.kw = dict(req.get("template_kwargs") or {})
        self.prefix = [int(x) for x in req.get("bos_prefix") or []]
        self.max_new = int(req["max_new"])
        self.seed = int(req["seed"])
        self.llm = vllm.LLM(
            model=req["model_dir"],
            tokenizer=req["tokenizer_dir"],
            dtype="bfloat16",
            seed=self.seed,
            tensor_parallel_size=1,
            max_num_seqs=int(req["batch"]),
            enable_prefix_caching=False,
        )
        self.SamplingParams = vllm.SamplingParams

    def render(self, msgs: list[dict[str, str]]) -> str:
        return str(
            self.tok.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True, **self.kw
            )
        )

    def ids(self, text: str) -> list[int]:
        ids = list(self.tok(text, add_special_tokens=False)["input_ids"])
        if self.prefix and ids[: len(self.prefix)] != self.prefix:
            ids = self.prefix + ids
        return ids

    def generate(self, prompts: list[str]) -> list[dict[str, Any]]:
        sp = self.SamplingParams(
            temperature=0.0, top_p=1.0, max_tokens=self.max_new, seed=self.seed, n=1
        )
        outs = self.llm.generate(
            [{"prompt_token_ids": self.ids(p)} for p in prompts], sp, use_tqdm=False
        )
        return [
            {
                "text": o.outputs[0].text,
                "n_tokens": len(o.outputs[0].token_ids),
                "truncated": o.outputs[0].finish_reason == "length",
            }
            for o in outs
        ]

    def peak(self) -> float | None:
        try:
            return float(self.torch.cuda.max_memory_allocated()) / (1 << 20)
        except Exception:  # noqa: BLE001 — 작업 프로세스가 장치를 쥐지 않은 경우
            return None


def _serve() -> int:
    w: _Worker | None = None
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        try:
            if op == "init":
                w = _Worker(req)
                res: Any = {"versions": w.versions, "batch_invariant": w.batch_invariant}
            elif op == "close":
                print(json.dumps({"ok": True, "result": None}), flush=True)
                return 0
            elif w is None:
                raise RuntimeError("init 전에 부름")
            elif op == "render":
                res = w.render(req["messages"])
            elif op == "render_many":
                res = [w.render(ms) for ms in req["many"]]
            elif op == "count_many":
                res = [len(w.ids(t)) for t in req["texts"]]
            elif op == "generate":
                res = w.generate(req["prompts"])
            elif op == "peak":
                res = w.peak()
            else:
                raise RuntimeError(f"모르는 op {op!r}")
            print(json.dumps({"ok": True, "result": res}, ensure_ascii=False), flush=True)
        except Exception as e:  # noqa: BLE001 — 작업 프로세스는 오류를 돌려주고 끝냄
            print(
                json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False),
                flush=True,
            )
            if op == "init":
                return 1
    return 0


if __name__ == "__main__":
    if "--worker" in sys.argv:
        raise SystemExit(_serve())
