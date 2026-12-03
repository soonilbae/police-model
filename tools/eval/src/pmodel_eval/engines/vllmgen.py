# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — vllm·torch·transformers 는 엔진 작업 프로세스 안에서만 import(도구 본체·시험은 GPU 라이브러리 없이 import 됨) · 작업 프로세스는 표준 출력으로 답함
"""vLLM 생성 엔진 감싸개 — 생성 채점 render-7(docs/tools/eval.md §27.2). 실행 이미지 containers/infer-vllm(respgen 과 같은 이미지·같은 짜임 —
respgen engines/vllm.py 를 eval 쪽에 맞춰 옮긴 것: 도구끼리 import 하지 않음).

도구 본체는 엔진 라이브러리를 import 하지 않는다. 엔진은 **작업 프로세스**(`python -m pmodel_eval.engines.vllmgen --worker`)에서 돌고,
루프백만 있는 네트워크 이름공간에서 뜬다(지금 이름공간이 lo 뿐이면 그대로, 아니면 `unshare -rn`). 환경 HF_HUB_OFFLINE=1·TRANSFORMERS_OFFLINE=1.
주고받기 = 표준 입출력 JSON 줄 하나씩 {op, …} → {ok, result | error}.

결정 조건: 탐욕(온도 0)·고정 씨앗·텐서 병렬 1·max_num_seqs = 배치(GEN_BATCH_V1 또는 파라미터 engine_max_num_seqs — 호출마다 그 수 이하)·접두 캐시 끔·배치 불변 모드(정책 batch_invariant —
required 면 반드시 켬, best_effort 면 엔진이 이 구조는 지원하지 않는다고 할 때만 끄고 measures·bundle 에 기록: engines/bipolicy.py · eval.md §39).
렌더 = 체크포인트 토크나이저의 채팅 틀(transformers apply_chat_template, add_generation_prompt) + 등록부 선언의 생각 끄기(틀 인자·시스템 턴).
문맥 상한 = 모델 config 값, 파라미터 engine_max_model_len 이 있으면 그 값(ctx_kwargs — eval.md §46).
멈춤 = 토크나이저 eos(vLLM 기본) + 채팅 틀의 모델 턴 끝 토큰이 eos 와 다르면 그 토큰(turn_end_stop — eval.md §40).
프롬프트 토큰 = 렌더 글을 특수 토큰 추가 없이 인코딩 + 체크포인트 BOS 접두(이미 머리에 있으면 붙이지 않음 — 두 번 붙는 사고 방지).

★ V1 상태: GPU·모델 없이 작성했다(회차 지시 — GPU 사용·내려받기 금지). 실모델 1회 시험은 「GPU/모델 대기」.
"""

from __future__ import annotations

import collections
import contextlib
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ..genscore import Gen
from . import bipolicy as BI  # noqa: N812

KEEP_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "CUDA_VISIBLE_DEVICES", "PYTHONPATH", "TMPDIR")
OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "VLLM_NO_USAGE_STATS": "1",
    "DO_NOT_TRACK": "1",
}
#: 엔진 실행 설정(2026-11-23 첫 GPU 실행이 FlashInfer 표본기의 실행 중 빌드에서 막힘 — D2-0650 뒤).
#: vLLM 은 기동 예열에서 top-k/top-p 표본기를 한 번 돌리는데, 기본값이면 FlashInfer 표본기를 고르고 그 커널을 실행 중 JIT 빌드(ninja·nvcc)한다.
#: 우리 요청은 모두 탐욕(온도 0)이라 vLLM 은 실제 요청에 FlashInfer 표본기를 쓰지 않는다(탐욕 요청이 있으면 끔 — vllm/v1/worker/gpu/sample/sampler.py)
#: → 꺼도 생성 결과는 같고, 실행 중 빌드·컴파일러 판(nvcc)·빌드 캐시 자리에 기대지 않는다(pdf2md §3.3.3 「실행 중 빌드 금지」와 같은 선택).
ENGINE_ENV = {"VLLM_USE_FLASHINFER_SAMPLER": "0"}
PIN_DISTS = ("vllm", "torch", "transformers")


def worker_env(environ: Mapping[str, str], executable: str) -> dict[str, str]:
    """작업 프로세스 환경 — KEEP_ENV 만 남기고 오프라인·엔진 설정을 더함.

    PATH 맨 앞에 인터프리터의 bin 폴더(가상환경 「켜기」와 같은 효과): 엔진 이미지 인터프리터(envs/infer-vllm/bin/python)로
    띄워도 PATH 에 그 bin 이 없으면 라이브러리가 부르는 같은 환경의 실행 파일(ninja 등)을 못 찾는다(2026-11-23 사고 — flashinfer 가 ninja 를 못 찾음).
    resolve 하지 않음 — 가상환경 python 은 기반 파이썬으로의 심볼릭 링크라 풀면 가상환경 bin 이 아님.
    PATH 가 없으면 os.defpath 를 뒤에 둠(unshare·sh 를 찾게).
    """
    env = {k: v for k, v in environ.items() if k in KEEP_ENV}
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(Path(__file__).resolve().parents[2]), env.get("PYTHONPATH")])
    )
    bindir = os.path.dirname(os.path.abspath(executable))
    rest = [d for d in (env.get("PATH") or os.defpath).split(os.pathsep) if d and d != bindir]
    env["PATH"] = os.pathsep.join([bindir, *rest])
    env.update(OFFLINE_ENV)
    env.update(ENGINE_ENV)
    return env


#: 배치 불변 계산 모드 환경 변수 — 부르는 쪽이 정책(engines/bipolicy.py)대로 1·0 을 넣음
BI_ENV = "VLLM_BATCH_INVARIANT"
#: LoRA 를 실을 때만 켜는 환경 변수 — 엔진 코어 프로세스로 함수(_lora_count)를 넘기는 collective_rpc 가 pickle 직렬화를 요구(vLLM 0.28)
LORA_RPC_ENV = "VLLM_ALLOW_INSECURE_SERIALIZATION"
#: 기동 실패 까닭을 찾으려고 남기는 작업 프로세스 표준 오류의 끝 줄 수(엔진 자식 프로세스의 추적 글 포함)
STDERR_TAIL = 400


def worker_command() -> list[str]:
    """작업 프로세스 명령 — 시험은 이 함수를 바꿔 가짜 작업 프로세스를 띄운다."""
    return [sys.executable, "-m", "pmodel_eval.engines.vllmgen", "--worker"]


#: 채팅 틀의 모델 턴 끝 토큰(2026-11-24 — Gemma-4-12B-it 생성 채점 추출 실패 13%, eval.md §40).
#: vLLM 은 토크나이저의 eos 와 모델 폴더 generation_config.json 의 eos 목록(없으면 config.json 의 eos)에서만 멈춘다. 반입 체크포인트에는
#: generation_config.json 이 없어서(ckpt 반입이 옮기지 않음) 토크나이저 eos 가 턴 끝이 아닌 모델(Gemma-4: eos = <eos>, 턴 끝 = <turn|>)은
#: 답을 다 쓰고도 멈추지 않고 특수 토큰(출력 글에서 지워짐)과 「thought」 꼬리를 이어 쓴다. 그래서 채팅 틀이 assistant 턴 뒤에 붙이는 첫 특수 토큰을
#: 멈춤 토큰으로 더한다 — 그 토큰이 토크나이저 eos 와 같으면(Qwen 지시 모델 전부) 아무것도 더하지 않아 요청이 이 판 전과 같다.
TURN_PROBE = "PMODEL_TURN_END_PROBE"


def turn_end_stop(
    render_turn: Any,
    encode: Any,
    special: Mapping[int, str],
    eos_id: int | None,
) -> dict[str, Any]:
    """채팅 틀이 정한 모델 턴 끝 → {token, id, stop_ids, reason}.

    render_turn(messages) = add_generation_prompt 없이 렌더한 글(생각 끄기 틀 인자 포함), encode(글) = 특수 토큰 추가 없는 id 목록,
    special = 특수 토큰 {id: 글}, eos_id = 토크나이저 eos. [user, assistant(TURN_PROBE)] 를 렌더해 TURN_PROBE 바로 뒤 첫 토큰을 본다.
    stop_ids 는 그 토큰이 특수 토큰이고 eos 와 다를 때만 [id] — 그 밖(eos 와 같음·틀이 턴을 못 그림·뒤가 특수 토큰 아님)은 [] 와 까닭.
    """
    rec: dict[str, Any] = {"token": None, "id": None, "stop_ids": [], "reason": None}
    try:
        text = str(
            render_turn(
                [{"role": "user", "content": "x"}, {"role": "assistant", "content": TURN_PROBE}]
            )
        )
    except Exception as e:  # noqa: BLE001 — 틀 렌더 실패는 「더하지 않음」(이 판 전과 같은 요청) + 까닭
        rec["reason"] = f"render_failed: {type(e).__name__}"
        return rec
    i = text.rfind(TURN_PROBE)
    if i < 0:
        rec["reason"] = "probe_missing"
        return rec
    ids = [int(x) for x in encode(text[i + len(TURN_PROBE) :])]
    if not ids:
        rec["reason"] = "nothing_after_turn"
        return rec
    tid = ids[0]
    rec["id"] = tid
    rec["token"] = special.get(tid)
    if tid not in special:
        rec["reason"] = "not_special"
    elif eos_id is not None and tid == int(eos_id):
        rec["reason"] = "same_as_eos"
    else:
        rec["stop_ids"] = [tid]
        rec["reason"] = "added"
    return rec


class _StderrTee:
    """작업 프로세스 표준 오류를 우리 표준 오류로 그대로 흘리면서 끝 줄을 남김 — 엔진의 기동 실패 까닭(예: 배치 불변 미지원)은
    엔진 자식 프로세스의 기록에만 있고 주고받기 통로의 오류 글엔 「Engine core initialization failed」뿐이라 여기서 찾는다."""

    def __init__(self, stream: Any) -> None:
        self._stream = stream
        self._tail: collections.deque[str] = collections.deque(maxlen=STDERR_TAIL)
        self._mark: str | None = None
        self._t = threading.Thread(target=self._pump, name="vllm-stderr", daemon=True)
        self._t.start()

    def _pump(self) -> None:
        for line in self._stream:
            with contextlib.suppress(OSError, ValueError):
                sys.stderr.write(line)
                sys.stderr.flush()
            self._tail.append(line)
            if self._mark is None and BI.UNSUPPORTED_MARK.search(line):
                self._mark = line

    def join(self, timeout: float) -> None:
        self._t.join(timeout)

    def text(self) -> str:
        return (self._mark or "") + "".join(self._tail)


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


#: 체크포인트 보기 폴더(build_ckpt_view) — 반입 체크포인트는 model/(config.json·가중치)과 tokenizer/(토크나이저 파일, config.json 없음)로
#: 나뉘는데 vLLM 은 토크나이저 경로에서도 config.json 을 찾는다(vllm.tokenizers.registry.get_tokenizer → get_config). 정식 인자는
#: 모델 쪽 config 경로(hf_config_path)뿐이라 토크나이저 쪽엔 못 씀 → 둘을 심볼릭 링크로 모은 임시 폴더 하나를 model·tokenizer 로 넘긴다.
#: 원본 체크포인트는 건드리지 않는다(링크만 — 반입 산출 바이트 그대로).
#: 이름 규칙 ① 모델 몫(config.json·generation_config.json·가중치·*.index.json)은 model/ 에서만 — tokenizer/ 에 같은 이름이 있으면
#:   바이트가 같을 때만 허용(아니면 오류: 체크포인트가 서로 어긋남). ② tokenizer/ 의 나머지는 모두 tokenizer/ 에서(같은 이름이 model/
#:   에도 있으면 tokenizer/ 가 이김). ③ model/ 에만 있는 토크나이저 계열 파일(채팅 틀 chat_template.* 포함)은 넣지 않음 — 채팅 틀은
#:   tokenizer/ 의 것(tokenizer_config.json 또는 tokenizer/chat_template.jinja)만 쓴다. ④ model/ 의 그 밖의 항목은 그대로 링크.
#:   점(.)으로 시작하는 이름은 넣지 않음.
CKPT_MODEL_NAMES = frozenset({"config.json", "generation_config.json"})
CKPT_MODEL_SUFFIXES = (".safetensors", ".bin", ".pt", ".pth", ".gguf", ".index.json")
CKPT_TOKENIZER_FAMILY = re.compile(
    r"^(tokenizer.*|vocab.*|merges.*|special_tokens_map\.json|added_tokens\.json|chat_template.*"
    r"|.*\.tiktoken|spiece\.model|sentencepiece.*\.model)$"
)


def _model_owned(name: str) -> bool:
    return name in CKPT_MODEL_NAMES or name.endswith(CKPT_MODEL_SUFFIXES)


def _same_bytes(a: Path, b: Path) -> bool:
    if a.resolve() == b.resolve():
        return True
    if not (a.is_file() and b.is_file()) or a.stat().st_size != b.stat().st_size:
        return False
    return filecmp.cmp(a, b, shallow=False)


def build_ckpt_view(model_dir: Path, tokenizer_dir: Path, dest: Path) -> dict[str, Any]:
    """model/ 과 tokenizer/ 를 심볼릭 링크로 모은 폴더 dest 를 짓는다(위 이름 규칙). → {links: {이름: "model"|"tokenizer"}, skipped: {이름: 까닭}}.

    dest 는 없거나 빈 폴더여야 한다. 규칙을 못 지키면 ValueError(뜻을 적은 글).
    """
    model_dir, tokenizer_dir = Path(model_dir), Path(tokenizer_dir)
    for d, what in ((model_dir, "모델"), (tokenizer_dir, "토크나이저")):
        if not d.is_dir():
            raise ValueError(f"체크포인트 {what} 폴더가 없습니다: {d}")
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise ValueError(f"체크포인트 보기 폴더가 비어 있지 않습니다: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    links: dict[str, str] = {}
    skipped: dict[str, str] = {}
    m_names = {p.name for p in model_dir.iterdir() if not p.name.startswith(".")}
    for p in sorted(tokenizer_dir.iterdir()):
        n = p.name
        if n.startswith("."):
            continue
        if _model_owned(n):
            if n in m_names and _same_bytes(p, model_dir / n):
                skipped[n] = "tokenizer/ 사본 — model/ 과 바이트 같음(모델 몫은 model/ 에서)"
                continue
            raise ValueError(
                f"토크나이저 폴더에 모델 몫 파일 {n} 이 있고 모델 폴더의 것과 다르거나 모델 폴더에 없습니다"
                f"(체크포인트가 서로 어긋남): {p}"
            )
        os.symlink(os.path.abspath(p), dest / n)
        links[n] = "tokenizer"
    for n in sorted(m_names):
        if n in links:
            skipped[n] = "model/ 사본 — 같은 이름은 tokenizer/ 가 이김"
        elif not _model_owned(n) and CKPT_TOKENIZER_FAMILY.match(n):
            skipped[n] = "model/ 의 토크나이저 계열 파일 — 토크나이저·채팅 틀은 tokenizer/ 에서만"
        else:
            os.symlink(os.path.abspath(model_dir / n), dest / n)
            links[n] = "model"
    if links.get("config.json") != "model":
        raise ValueError(f"모델 폴더에 config.json 이 없습니다: {model_dir}")
    if not {"tokenizer.json", "tokenizer_config.json"} & {
        k for k, v in links.items() if v == "tokenizer"
    }:
        raise ValueError(
            f"토크나이저 폴더에 tokenizer.json·tokenizer_config.json 이 모두 없습니다: {tokenizer_dir}"
        )
    return {"links": links, "skipped": skipped}


def _protocol_stream() -> Any:
    """표준 출력을 주고받기 전용으로 떼어 낸다 — fd 1 의 사본을 주고받기 통로로 쓰고 fd 1 자체는 표준 오류로 돌린다.

    vLLM 기록기(VLLM_LOGGING_STREAM 기본값이 표준 출력)·엔진 자식 프로세스·C 라이브러리가 쓰는 글이 JSON 줄 통로에 섞이면
    부르는 쪽이 첫 줄을 JSON 으로 못 읽고 죽는다(2026-11-23 첫 GPU 실행 사고 — JSONDecodeError).
    """
    sys.stdout.flush()
    fd = os.dup(1)
    os.dup2(2, 1)
    return os.fdopen(fd, "w", encoding="utf-8", buffering=1)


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
        batch_invariant: str = "required",
        config_dir: Path | None = None,
        lora: Mapping[str, Any] | None = None,
        return_ids: bool = False,
        max_model_len: int | None = None,
    ) -> None:
        """config_dir·lora·return_ids 는 비병합 채점·동일성 점검(eval.md §42)에서만 — 없으면 이 판 전과 같은 요청.
        config_dir = config.json·generation_config.json 을 가져올 폴더(가중치는 model_dir), lora = {adapter_dir, scale, max_lora_rank},
        return_ids = 생성 토큰 id·끝 사유도 돌려줌(generate_detail).
        max_model_len(EV-ctx — 파라미터 engine_max_model_len, eval.md §46): 주면 vllm.LLM(max_model_len=값), None 이면 init 요청에 칸이 없어
        모델 config 값(이 판 전과 같은 요청). 동시 처리 수(파라미터 engine_max_num_seqs)는 batch 로 옴(max_num_seqs = batch)."""
        self.batch, self.seed, self.max_tokens = batch, seed, max_tokens
        self._mode = mode
        self._init_req = {
            "model_dir": str(model_dir),
            "tokenizer_dir": str(tokenizer_dir),
            "seed": seed,
            "batch": batch,
            "max_new": max_tokens,
            "template_kwargs": dict(template_kwargs),
            "bos_prefix": list(bos_prefix),
        }
        if config_dir is not None:
            self._init_req["config_dir"] = str(config_dir)
        if lora is not None:
            self._init_req["lora"] = {
                "adapter_dir": str(lora["adapter_dir"]),
                "scale": float(lora["scale"]),
                "max_lora_rank": int(lora["max_lora_rank"]),
            }
        if return_ids:
            self._init_req["return_ids"] = True
        if max_model_len is not None:
            self._init_req["max_model_len"] = int(max_model_len)
        # 배치 불변 모드 정책(engines/bipolicy.py — eval.md §39): 켜고 띄워 엔진이 「이 구조는 지원하지 않음」이라 하면 required 는 실패, best_effort 는 끄고 다시
        _, self.bi_record = BI.start(self._launch, batch_invariant)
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
        if batch_invariant != "required":  # 기본 정책(required)이면 이 판 전과 같은 칸(바이트 불변)
            self.determinism["batch_invariant_policy"] = batch_invariant
            self.determinism["batch_invariant_reason"] = self.bi_record["reason"]
        # 채팅 틀 턴 끝을 멈춤 토큰으로 더했을 때만 칸(turn_end_stop — 더한 것이 없으면 이 판 전과 같은 칸·같은 요청, eval.md §40)
        te = self._info.get("turn_end") or {}
        if te.get("stop_ids"):
            self.determinism["turn_end_stop"] = {"token": te["token"], "id": te["id"]}
        # LoRA 적재 모듈 수(eval.md §42.3 — 엔진에서 셈, 셀 길이 없으면 None 과 사유 글)
        lo = self._info.get("lora") or {}
        self.lora_modules: int | None = lo.get("modules_loaded")
        self.lora_note: str | None = lo.get("note")

    def _launch(self, on: bool) -> VllmGenerator:
        """작업 프로세스를 배치 불변 모드 켬/끔으로 띄우고 init 까지. 엔진이 배치 불변 미지원이라 하면 BI.BatchInvariantUnsupportedError."""
        cmd = worker_command()
        if self._mode == "unshare":
            cmd = ["unshare", "-rn", "sh", "-c", 'ip link set lo up && exec "$0" "$@"', *cmd]
        env = worker_env(os.environ, sys.executable)
        env[BI_ENV] = "1" if on else "0"
        if (
            "lora" in self._init_req
        ):  # LoRA 적재 모듈 수를 엔진 코어에서 세려면 함수를 넘겨야 함(collective_rpc — 같은 기계 안 통로, eval.md §42.3)
            env[LORA_RPC_ENV] = "1"
        self._p = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
            encoding="utf-8",
        )
        assert self._p.stderr is not None
        self._tee = _StderrTee(self._p.stderr)
        try:
            self._info = self._call("init", **self._init_req)
        except RuntimeError as e:
            with contextlib.suppress(subprocess.TimeoutExpired, OSError):
                self._p.wait(timeout=120)
            self._tee.join(timeout=60)
            detail = BI.find_unsupported(self._tee.text())
            if on and detail is not None:
                raise BI.BatchInvariantUnsupportedError(detail) from e
            raise
        if on and not self._info.get("batch_invariant"):
            self.close()
            raise BI.BatchInvariantUnsupportedError(
                f"엔진(vllm {self._info.get('versions', {}).get('vllm')})이 배치 불변 모드({BI_ENV})를 모릅니다"
            )
        return self

    def _call(self, op: str, **kw: Any) -> Any:
        assert self._p.stdin is not None and self._p.stdout is not None
        self._p.stdin.write(json.dumps({"op": op, **kw}, ensure_ascii=False) + "\n")
        self._p.stdin.flush()
        line = self._p.stdout.readline()
        if not line:
            raise RuntimeError(
                f"vLLM 작업 프로세스가 응답 없이 끝났습니다(op {op}, 끝 코드 {self._p.poll()})"
            )
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            raise RuntimeError(
                f"vLLM 작업 프로세스가 주고받기 통로에 JSON 이 아닌 줄을 냈습니다(op {op}): {line[:200]!r}"
            ) from e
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

    def generate_detail(self, prompts: Sequence[str]) -> list[dict[str, Any]]:
        """return_ids 로 띄운 엔진만 — {text, n_tokens, truncated, token_ids, finish_reason, stop_reason}(동일성 점검 adaptercheck)."""
        out: list[dict[str, Any]] = []
        for i in range(0, len(prompts), self.batch):
            out += list(self._call("generate", prompts=list(prompts[i : i + self.batch])))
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


def ctx_kwargs(req: Mapping[str, Any]) -> dict[str, Any]:
    """vllm.LLM 의 문맥 상한 인자(EV-ctx — eval.md §46 · respgen engines/vllm.py 의 같은 이름 함수와 같은 규칙) — init 요청에 max_model_len 이
    있을 때만 그 칸. 없으면 빈 사전(모델 config 의 문맥 상한 그대로 — 이 판 전과 같은 인자)."""
    n = req.get("max_model_len")
    return {} if n is None else {"max_model_len": int(n)}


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
        # model/·tokenizer/ 를 모은 보기 폴더 하나를 토크나이저·vLLM 의 model·tokenizer 로(build_ckpt_view 이름 규칙)
        self._view_tmp = tempfile.TemporaryDirectory(prefix="pmodel-vllm-ckpt-")
        view = Path(self._view_tmp.name) / "ckpt"
        model_dir = Path(req["model_dir"])
        lora = req.get("lora")
        if req.get("config_dir") or lora:
            from .. import adapter as AD  # noqa: N812
        if req.get(
            "config_dir"
        ):  # 비병합: 가중치 = 기반, config·생성 설정 = 어댑터 산출(eval.md §42.3)
            model_dir = AD.overlay_model_dir(
                model_dir, Path(req["config_dir"]), Path(self._view_tmp.name) / "model"
            )
        self.view = build_ckpt_view(model_dir, Path(req["tokenizer_dir"]), view)
        self.return_ids = bool(req.get("return_ids"))
        self.tok = transformers.AutoTokenizer.from_pretrained(str(view), local_files_only=True)
        self.kw = dict(req.get("template_kwargs") or {})
        self.turn_end = turn_end_stop(
            lambda msgs: self.tok.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=False, **self.kw
            ),
            lambda text: list(self.tok(text, add_special_tokens=False)["input_ids"]),
            {int(i): str(t.content) for i, t in self.tok.added_tokens_decoder.items() if t.special},
            self.tok.eos_token_id,
        )
        self.prefix = [int(x) for x in req.get("bos_prefix") or []]
        self.max_new = int(req["max_new"])
        self.seed = int(req["seed"])
        lora_kw: dict[str, Any] = {}
        self.lora_request: Any = None
        if lora:  # 비병합 LoRA(eval.md §42.3) — 배율 α 는 보기 폴더의 adapter_config.json 사본 lora_alpha 로
            lview = AD.write_lora_view(
                Path(lora["adapter_dir"]), Path(self._view_tmp.name) / "lora", float(lora["scale"])
            )
            lora_kw = {
                "enable_lora": True,
                "max_loras": 1,
                "max_cpu_loras": 1,
                "max_lora_rank": int(lora["max_lora_rank"]),
            }
        self.llm = vllm.LLM(
            model=str(view),
            tokenizer=str(view),
            dtype="bfloat16",
            seed=self.seed,
            tensor_parallel_size=1,
            max_num_seqs=int(req["batch"]),
            enable_prefix_caching=False,
            **lora_kw,
            **ctx_kwargs(req),
        )
        self.SamplingParams = vllm.SamplingParams
        self.lora_info: dict[str, Any] | None = None
        if lora:
            from vllm.lora.request import LoRARequest

            self.lora_request = LoRARequest("adapter", 1, str(lview))
            self.lora_info = self._load_and_count()

    def _load_and_count(self) -> dict[str, Any]:
        """어댑터를 실제로 싣고(한 토큰 예열 요청 — vLLM 은 첫 요청 때 싣는다) 붙은 모듈 수를 엔진 코어에서 셈."""
        warm = self.prefix or [int(self.tok.bos_token_id or 0)]
        sp = self.SamplingParams(temperature=0.0, max_tokens=1, seed=self.seed, n=1)
        self.llm.generate(
            [{"prompt_token_ids": list(warm)}], sp, use_tqdm=False, lora_request=self.lora_request
        )
        try:
            res = self.llm.collective_rpc(_lora_count)
        except Exception as e:  # noqa: BLE001 — 셀 길이가 없으면 null + 사유(판정은 adaptercheck 행동 검사가 대신)
            return {
                "modules_loaded": None,
                "note": f"엔진에서 LoRA 모듈 수를 세지 못함 — {type(e).__name__}: {e}",
            }
        r = res[0] if isinstance(res, list) and res else res
        if not isinstance(r, dict) or r.get("modules_loaded") is None:
            return {"modules_loaded": None, "note": f"엔진에서 LoRA 모듈 수를 세지 못함 — {r!r}"}
        return {"modules_loaded": int(r["modules_loaded"]), "note": None}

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

    def sampling_kwargs(self) -> dict[str, Any]:
        """탐욕 요청 인자 — 채팅 틀 턴 끝을 더할 때만 stop_token_ids(없으면 이 판 전과 같은 인자, eval.md §40)."""
        kw: dict[str, Any] = {
            "temperature": 0.0,
            "top_p": 1.0,
            "max_tokens": self.max_new,
            "seed": self.seed,
            "n": 1,
        }
        if self.turn_end["stop_ids"]:
            kw["stop_token_ids"] = list(self.turn_end["stop_ids"])
        return kw

    def generate(self, prompts: list[str]) -> list[dict[str, Any]]:
        sp = self.SamplingParams(**self.sampling_kwargs())
        lr = getattr(self, "lora_request", None)  # 비병합만(없으면 이 판 전과 같은 요청 인자)
        kw = {} if lr is None else {"lora_request": lr}
        outs = self.llm.generate(
            [{"prompt_token_ids": self.ids(p)} for p in prompts], sp, use_tqdm=False, **kw
        )
        rows = []
        for o in outs:
            c = o.outputs[0]
            row: dict[str, Any] = {
                "text": c.text,
                "n_tokens": len(c.token_ids),
                "truncated": c.finish_reason == "length",
            }
            if getattr(self, "return_ids", False):
                row.update(
                    token_ids=[int(t) for t in c.token_ids],
                    finish_reason=c.finish_reason,
                    stop_reason=c.stop_reason if isinstance(c.stop_reason, (int, str)) else None,
                )
            rows.append(row)
        return rows

    def peak(self) -> float | None:
        try:
            return float(self.torch.cuda.max_memory_allocated()) / (1 << 20)
        except Exception:  # noqa: BLE001 — 작업 프로세스가 장치를 쥐지 않은 경우
            return None


def _lora_count(worker: Any) -> dict[str, Any]:
    """엔진 코어(작업자)에서 — 실린 어댑터가 실제로 붙은 모듈 수. 묶인 모듈(gate+up 등)은 그 안의 실린 몫마다 하나로 셈
    (어댑터 파일의 모듈 수와 같은 단위). vLLM 0.28 model_runner.lora_manager 의 속 칸을 읽음 — 판이 바뀌어 칸이 없으면 None."""
    try:
        mgr = worker.model_runner.lora_manager._adapter_manager
        regs = list(mgr._registered_adapters.keys())
        if len(regs) != 1:
            return {"modules_loaded": None, "why": f"실린 어댑터 수 {len(regs)}"}
        lm = mgr._registered_adapters[regs[0]]
        n = 0
        for name in mgr.modules:
            w = mgr._get_lora_layer_weights(lm, name)
            if not w:
                continue
            la = w.lora_a
            n += sum(1 for a in la if a is not None) if isinstance(la, (list, tuple)) else 1
        return {"modules_loaded": n}
    except AttributeError as e:
        return {"modules_loaded": None, "why": f"속 칸 없음 — {e}"}


def _serve() -> int:
    out = _protocol_stream()

    def say(obj: Mapping[str, Any]) -> None:
        out.write(json.dumps(obj, ensure_ascii=False) + "\n")
        out.flush()

    w: _Worker | None = None
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        try:
            if op == "init":
                w = _Worker(req)
                res: Any = {
                    "versions": w.versions,
                    "batch_invariant": w.batch_invariant,
                    "turn_end": w.turn_end,
                }
                if w.lora_info is not None:
                    res["lora"] = w.lora_info
            elif op == "close":
                say({"ok": True, "result": None})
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
            say({"ok": True, "result": res})
        except Exception as e:  # noqa: BLE001 — 작업 프로세스는 오류를 돌려주고 끝냄
            say({"ok": False, "error": f"{type(e).__name__}: {e}"})
            if op == "init":
                return 1
    return 0


if __name__ == "__main__":
    if "--worker" in sys.argv:
        raise SystemExit(_serve())
