# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, PLC0415, T201 — 상수 별칭 K · vllm·torch·transformers 는 엔진 작업 프로세스 안에서만 import(도구 본체·시험은 GPU 라이브러리 없이 import 됨) · 작업 프로세스는 표준 출력으로 답함
"""vLLM 엔진 감싸개 — 판 고정 모델을 로컬 GPU 에서 오프라인으로(docs/tools/respgen.md §6 ③·§7·§8).

도구 본체는 엔진 라이브러리를 import 하지 않는다. 엔진은 **작업 프로세스**(`python -m pmodel_respgen.engines.vllm --worker`)에서 돌고,
작업 프로세스는 루프백만 있는 네트워크 이름공간에서 뜬다(지금 이름공간이 이미 lo 뿐이면 그대로, 아니면 `unshare -rn` —
pdf2md `env.engine_offline` 과 같은 짜임). 환경 HF_HUB_OFFLINE=1·TRANSFORMERS_OFFLINE=1·VLLM_NO_USAGE_STATS=1.
주고받기 = 표준 입출력 JSON 줄 하나씩 {op, …} → {ok, result | error}.

결정 조건(§7): 탐욕(온도 0)·고정 씨앗·텐서 병렬 1·max_num_seqs = batch(호출마다 정확히 batch 개 이하를 넣어 배치 구성 고정)·
접두 캐시 끔. 엔진이 배치 불변 계산 모드(VLLM_BATCH_INVARIANT)를 알면 켜고 info().batch_invariant 에 적는다.

★ R1 상태: 이 파일은 GPU·모델 없이 작성했다(회차 지시 — GPU 사용·내려받기 금지). 실모델 1회 시험은 「GPU/모델 대기」(R2 의 반입 뒤).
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

from .. import consts as K
from . import Gen

#: 엔진 작업 프로세스에 넘기는 환경(나머지는 지움 — 키·토큰 변수가 엔진에 새지 않게)
KEEP_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "CUDA_VISIBLE_DEVICES", "PYTHONPATH", "TMPDIR")
OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "VLLM_NO_USAGE_STATS": "1",
    "DO_NOT_TRACK": "1",
}
PIN_DISTS = ("vllm", "torch", "transformers")


def network_mode(sys_class_net: str | Path = "/sys/class/net") -> str | None:
    """루프백만 있는 이름공간에서 작업 프로세스를 띄울 방법: "current"(지금 이미 lo 뿐) | "unshare" | None(못 띄움)."""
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


def thinking_kwargs(decl: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
    """등록부 선언 thinking → (틀 렌더 인자, 시스템 턴 글). default off·none 이면 둘 다 빔."""
    t = decl.get("thinking") or {}
    method, value = t.get("off_method"), t.get("off_value")
    if method == "template_kwarg" and value:
        return {str(value): False}, None
    if method == "system_prompt" and value:
        return {}, str(value)
    return {}, None


class VllmEngine:
    """작업 프로세스 쪽 vLLM 을 부르는 겉껍데기."""

    name = "vllm"

    def __init__(
        self,
        *,
        model_dir: Path,
        tokenizer_dir: Path,
        declaration: Mapping[str, Any],
        batch: int,
        seed: int,
        mode: str,
    ) -> None:
        self.batch, self.seed = batch, seed
        cmd = [sys.executable, "-m", "pmodel_respgen.engines.vllm", "--worker"]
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
        kw, system = thinking_kwargs(declaration)
        self._info: dict[str, Any] = self._call(
            "init",
            model_dir=str(model_dir),
            tokenizer_dir=str(tokenizer_dir),
            seed=seed,
            batch=batch,
            max_new=K.RW_MAX_NEW_V1,
            template_kwargs=kw,
            system=system,
        )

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

    def info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self._info["versions"]["vllm"],
            "batch": self.batch,
            "max_new_tokens": K.RW_MAX_NEW_V1,
            "batch_invariant": self._info["batch_invariant"],
        }

    def render(self, messages: Sequence[Mapping[str, str]]) -> str:
        return str(self._call("render", messages=list(messages)))

    def count_tokens(self, text: str) -> int:
        return int(self._call("count", text=text))

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [int(x) for x in self._call("count_many", texts=list(texts))]

    def generate(self, items: Sequence[tuple[str, str]]) -> list[Gen]:
        rows = self._call("generate", prompts=[p for _i, p in items])
        return [Gen(r["text"], int(r["n_tokens"]), bool(r["truncated"])) for r in rows]

    def nll(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        return [float(x) for x in self._call("nll", pairs=[list(p) for p in pairs])]

    def close(self) -> None:
        if self._p.poll() is None:
            with contextlib.suppress(RuntimeError, OSError, ValueError):
                self._call("close")
            self._p.wait(timeout=120)


# ───────────────────────────── 작업 프로세스 ─────────────────────────────


class _Worker:
    def __init__(self, req: Mapping[str, Any]) -> None:
        # 배치 불변 모드 — 엔진 판이 아는 경우에만(모르는 변수는 무시되므로 envs 표로 확인)
        os.environ.setdefault("VLLM_BATCH_INVARIANT", "1")
        import torch
        import transformers
        import vllm
        from vllm import envs as venvs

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
        self.system = req.get("system")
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

    def render(self, messages: list[dict[str, str]]) -> str:
        msgs = ([{"role": "system", "content": self.system}] if self.system else []) + messages
        return str(
            self.tok.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True, **self.kw
            )
        )

    def count(self, text: str) -> int:
        return len(self.tok(text, add_special_tokens=False)["input_ids"])

    def generate(self, prompts: list[str]) -> list[dict[str, Any]]:
        sp = self.SamplingParams(
            temperature=0.0, top_p=1.0, max_tokens=self.max_new, seed=self.seed, n=1
        )
        outs = self.llm.generate(prompts, sp, use_tqdm=False)
        return [
            {
                "text": o.outputs[0].text,
                "n_tokens": len(o.outputs[0].token_ids),
                "truncated": o.outputs[0].finish_reason == "length",
            }
            for o in outs
        ]

    def nll(self, pairs: list[list[str]]) -> list[float]:
        """completion 토큰의 평균 음의 로그 우도 — prompt + completion 을 프롬프트로 넣고 prompt_logprobs 로 읽음."""
        sp = self.SamplingParams(temperature=0.0, max_tokens=1, prompt_logprobs=0, seed=self.seed)
        fulls = [p + c for p, c in pairs]
        outs = self.llm.generate(fulls, sp, use_tqdm=False)
        res = []
        for (p, _c), o in zip(pairs, outs, strict=True):
            n_prefix = len(self.tok(p, add_special_tokens=False)["input_ids"])
            ids = o.prompt_token_ids
            lps = o.prompt_logprobs or []
            vals = [
                -lps[i][ids[i]].logprob
                for i in range(max(n_prefix, 1), len(ids))
                if lps[i] is not None and ids[i] in lps[i]
            ]
            res.append(sum(vals) / len(vals) if vals else float("nan"))
        return res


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
            elif op == "count":
                res = w.count(req["text"])
            elif op == "count_many":
                res = [w.count(t) for t in req["texts"]]
            elif op == "generate":
                res = w.generate(req["prompts"])
            elif op == "nll":
                res = w.nll(req["pairs"])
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
