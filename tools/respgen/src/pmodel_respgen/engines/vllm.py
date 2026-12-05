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
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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


def thinking_kwargs(decl: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
    """등록부 선언 thinking → (틀 렌더 인자, 시스템 턴 글). default off·none 이면 둘 다 빔."""
    t = decl.get("thinking") or {}
    method, value = t.get("off_method"), t.get("off_value")
    if method == "template_kwarg" and value:
        return {str(value): False}, None
    if method == "system_prompt" and value:
        return {}, str(value)
    return {}, None


def think_on_kwargs(decl: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
    """판 5 qgen 생각 켬 — 선언의 끄는 틀 인자를 참으로(31B: {enable_thinking: true}). template_kwarg 가 아니면 ValueError(시작 전 검사가 먼저 막음)."""
    t = decl.get("thinking") or {}
    if t.get("off_method") != "template_kwarg" or not t.get("off_value"):
        raise ValueError(
            f"생각 켜는 법을 모르는 선언입니다(thinking {dict(t)!r}) — template_kwarg 꼴만 켤 수 있음"
        )
    return {str(t["off_value"]): True}, None


#: 채팅 틀의 모델 턴 끝 토큰(판 3 — eval vllmgen turn_end_stop 의 사본, eval.md §40: 반입 체크포인트에 generation_config.json 이 없어
#: Gemma-4 처럼 토크나이저 eos 가 턴 끝이 아닌 모델은 답 뒤에 멈추지 않음). 도구끼리 import 하지 않아 같은 함수를 둔다.
TURN_PROBE = "PMODEL_TURN_END_PROBE"


def turn_end_stop(
    render_turn: Any,
    encode: Any,
    special: Mapping[int, str],
    eos_id: int | None,
) -> dict[str, Any]:
    """채팅 틀이 정한 모델 턴 끝 → {token, id, stop_ids, reason} — [user, assistant(TURN_PROBE)] 를 렌더해 TURN_PROBE 바로 뒤 첫 토큰.
    stop_ids 는 그 토큰이 특수 토큰이고 eos 와 다를 때만 [id]."""
    rec: dict[str, Any] = {"token": None, "id": None, "stop_ids": [], "reason": None}
    try:
        text = str(
            render_turn(
                [{"role": "user", "content": "x"}, {"role": "assistant", "content": TURN_PROBE}]
            )
        )
    except Exception as e:  # noqa: BLE001 — 틀 렌더 실패는 「더하지 않음」 + 까닭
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


def channel_ids(view: Path, tok: Any) -> tuple[int, int] | None:
    """생각 칸 표지 짝(여는 특수 토큰, 닫는 특수 토큰) — tokenizer_config.json 의 soc_token·eoc_token(Gemma-4: <|channel>·<channel|>).
    없거나 특수 토큰 id 로 바뀌지 않으면 None(그 모델은 글 안 <think> 표지만 — 도구가 text 에서 셈)."""
    try:
        cfg = json.loads((Path(view) / "tokenizer_config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    a, b = cfg.get("soc_token"), cfg.get("eoc_token")
    if not (isinstance(a, str) and isinstance(b, str)):
        return None
    ia, ib = tok.convert_tokens_to_ids(a), tok.convert_tokens_to_ids(b)
    unk = getattr(tok, "unk_token_id", None)
    if not isinstance(ia, int) or not isinstance(ib, int) or unk in (ia, ib):
        return None
    return ia, ib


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
        ids_mode: Mapping[str, Any] | None = None,
        cuda_device: str | None = None,
        max_model_len: int | None = None,
        think_on: bool = False,
        serve: Mapping[str, Any] | None = None,
    ) -> None:
        """think_on(판 5 qgen — respgen.md §35.8 ②): 생각 켬 — 선언의 끄는 틀 인자(off_method = template_kwarg)를 참으로 렌더
        (31B: enable_thinking = true). 다른 명령은 주지 않음(init 요청 글 그대로). 생각 칸은 작업 프로세스의 split_channel 이 떼어 냄.
        ids_mode(판 3 — selfrw·selfgen 만): {max_new, bos_prefix} — 주면 출력 상한을 그 값으로, 토큰 id 렌더·채팅 틀 턴 끝 멈춤을 켬.
        rewrite 는 주지 않음(요청·init 글이 판 2 그대로). cuda_device = 이 엔진의 장(CUDA_VISIBLE_DEVICES 한 칸 — 장마다 엔진 하나).
        max_model_len(RG-ctx D2-0960 — selfrw·selfgen 파라미터 engine_max_model_len): 주면 vllm.LLM(max_model_len=값), None 이면 init 요청에 칸이 없어 모델 config 값.
        serve(§35.33 ② qgen 서빙 손잡이 — params.QgenParams.serve_init): 준 칸만 {fill, tp, mem_util, prefix_cache, max_batched_tokens, batch_invariant, metrics} ·
        None 이면 init 요청에 칸이 없어 지금 인자 그대로(텐서 병렬 1 · 접두 캐시 끔 · 배치 불변 켬 · 지표 끔)."""
        self.batch, self.seed = batch, seed
        self._serve = dict(serve) if serve else None
        self.prefix_resets = 0  # 덩이 시작 접두 캐시 비움 횟수(§35.33 ③ ④ — measure)
        self.max_new = int(ids_mode["max_new"]) if ids_mode else K.RW_MAX_NEW_V1
        cmd = [sys.executable, "-m", "pmodel_respgen.engines.vllm", "--worker"]
        if mode == "unshare":
            cmd = ["unshare", "-rn", "sh", "-c", 'ip link set lo up && exec "$0" "$@"', *cmd]
        env = worker_env(os.environ, sys.executable)
        if cuda_device is not None:
            env["CUDA_VISIBLE_DEVICES"] = str(cuda_device)
        self._p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True, encoding="utf-8"
        )
        kw, system = thinking_kwargs(declaration)
        #: 판 2 qg-think-2(§35.27 ③) — 생각 켬 엔진의 생각 끔 재시도 렌더 인자(요청마다 render_ids think=False 로만 씀 · init 요청은 그대로)
        self._off_kw, self._off_system = kw, system
        if think_on:
            kw, system = think_on_kwargs(declaration)
        extra: dict[str, Any] = {}
        if ids_mode:
            extra = {
                "ids_mode": True,
                "bos_prefix": [int(x) for x in ids_mode.get("bos_prefix") or []],
            }
        if max_model_len is not None:
            extra["max_model_len"] = int(max_model_len)
        if self._serve:
            extra["serve"] = dict(self._serve)
        self._info: dict[str, Any] = self._call(
            "init",
            model_dir=str(model_dir),
            tokenizer_dir=str(tokenizer_dir),
            seed=seed,
            batch=batch,
            max_new=self.max_new,
            template_kwargs=kw,
            system=system,
            **extra,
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

    def info(self) -> dict[str, Any]:
        d = {
            "name": self.name,
            "version": self._info["versions"]["vllm"],
            "batch": self.batch,
            "max_new_tokens": self.max_new,
            "batch_invariant": self._info["batch_invariant"],
        }
        if "turn_end" in self._info:  # 판 3 ids_mode 만(rewrite 의 칸은 판 2 그대로)
            d["turn_end_stop"] = self._info["turn_end"]
        return d

    def render_ids(
        self, conversations: Sequence[Sequence[Mapping[str, str]]], think: bool = True
    ) -> list[list[int]]:
        if think:
            got = self._call("render_ids", conversations=[list(c) for c in conversations])
        else:  # 판 2 qg-think-2 — 선언의 끄는 틀 인자로 렌더(같은 엔진 · 생각 칸 없이 보이는 출력)
            got = self._call(
                "render_ids",
                conversations=[list(c) for c in conversations],
                template_kwargs=dict(self._off_kw),
                system=self._off_system,
            )
        return [[int(t) for t in x] for x in got]

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        got = self._call("chat_lens", conversations=[list(c) for c in conversations])
        return [int(x) for x in got]

    def generate_ids(self, items: Sequence[tuple[str, Sequence[int]]]) -> list[Gen]:
        rows = self._call("generate_ids", prompts=[list(p) for _i, p in items])
        return [
            Gen(
                r["text"],
                int(r["n_tokens"]),
                bool(r["truncated"]),
                None if r.get("think") is None else tuple(str(x) for x in r["think"]),
                bool(r.get("think_unclosed")),
            )
            for r in rows
        ]

    def generate_ids_n(
        self, items: Sequence[tuple[str, Sequence[int]]], n: int, temperature: float
    ) -> list[list[Gen]]:
        """판 4 보강 2 srj-2 — 문항마다 n 개(온도 temperature · top_p 1 · 씨앗 seed) → 문항마다 표본 번호 순 목록."""
        rows = self._call(
            "generate_ids_n",
            prompts=[list(p) for _i, p in items],
            n=int(n),
            temperature=float(temperature),
        )
        return [
            [
                Gen(
                    r["text"],
                    int(r["n_tokens"]),
                    bool(r["truncated"]),
                    None if r.get("think") is None else tuple(str(x) for x in r["think"]),
                    bool(r.get("think_unclosed")),
                )
                for r in got
            ]
            for got in rows
        ]

    def generate_ids_seeded(
        self, items: Sequence[tuple[str, Sequence[int], int]], temperature: float
    ) -> list[Gen]:
        """판 5 qgen 재풀이(self_solve) — 문항마다 제 씨앗으로 1개(온도 temperature · top_p 1 · 출력 상한 = 띄울 때 준 max_new)."""
        rows = self._call(
            "generate_ids_seeded",
            prompts=[list(p) for _i, p, _s in items],
            seeds=[int(s) for _i, _p, s in items],
            temperature=float(temperature),
        )
        return [
            Gen(
                r["text"],
                int(r["n_tokens"]),
                bool(r["truncated"]),
                None if r.get("think") is None else tuple(str(x) for x in r["think"]),
                bool(r.get("think_unclosed")),
            )
            for r in rows
        ]

    def render(self, messages: Sequence[Mapping[str, str]]) -> str:
        return str(self._call("render", messages=list(messages)))

    def reset_prefix_cache(self) -> None:
        """덩이 시작 접두 캐시 비움(§35.33 ③ ④ — engine_prefix_cache). 엔진이 비우지 못하면 작업 프로세스가 오류 → RuntimeError(run 실패)."""
        self._call("reset_prefix_cache")
        self.prefix_resets += 1

    def preemptions(self) -> int | None:
        """선점 수 누계(vLLM 지표 vllm:num_preemptions — §35.33 ④). 서빙 손잡이를 주지 않은 엔진(지표 끔)이나 지표가 없으면 None."""
        if not self._serve:
            return None
        got = self._call("preemptions")
        return None if got is None else int(got)

    def count_tokens(self, text: str) -> int:
        return int(self._call("count", text=text))

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [int(x) for x in self._call("count_many", texts=list(texts))]

    def count_prompts(self, prompts: Sequence[str]) -> list[int]:
        return [int(x) for x in self._call("count_prompts", prompts=list(prompts))]

    def max_model_len(self) -> int:
        return int(self._info["max_model_len"])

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


class StudentTokenizer:
    """판 4 보강 2(§28.2 — 교사 모드): 학생 체크포인트의 토크나이저·채팅 틀만 띄운 작업 프로세스(vLLM·GPU 없음) — 새 기록의 학습 렌더 길이
    (seq_over)·응답 토큰 수(len_tokens)를 **학생** 규칙으로 셈. 같은 작업 프로세스 코드의 tokenizer_only 길(렌더·인코딩 규칙이 엔진과 같음)."""

    name = "student-transformers"

    def __init__(
        self,
        *,
        model_dir: Path,
        tokenizer_dir: Path,
        declaration: Mapping[str, Any],
        bos_prefix: Sequence[int],
        mode: str,
    ) -> None:
        cmd = [sys.executable, "-m", "pmodel_respgen.engines.vllm", "--worker"]
        if mode == "unshare":
            cmd = ["unshare", "-rn", "sh", "-c", 'ip link set lo up && exec "$0" "$@"', *cmd]
        env = worker_env(os.environ, sys.executable)
        env["CUDA_VISIBLE_DEVICES"] = ""  # 토크나이저만 — GPU 를 잡지 않음
        self._p = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True, encoding="utf-8"
        )
        kw, system = thinking_kwargs(declaration)
        self._info: dict[str, Any] = VllmEngine._call(  # type: ignore[arg-type] — 같은 주고받기(self._p 만 씀)
            self,
            "init",
            tokenizer_only=True,
            model_dir=str(model_dir),
            tokenizer_dir=str(tokenizer_dir),
            seed=0,
            batch=1,
            max_new=1,
            template_kwargs=kw,
            system=system,
            ids_mode=True,
            bos_prefix=[int(x) for x in bos_prefix],
        )

    _call = VllmEngine._call

    def version(self) -> str:
        return f"transformers-{self._info['versions'].get('transformers')}"

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [int(x) for x in self._call("count_many", texts=list(texts))]

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        return [
            int(x) for x in self._call("chat_lens", conversations=[list(c) for c in conversations])
        ]

    def close(self) -> None:
        VllmEngine.close(self)  # type: ignore[arg-type]


# ───────────────────────────── 작업 프로세스 ─────────────────────────────


def ctx_kwargs(req: Mapping[str, Any]) -> dict[str, Any]:
    """vllm.LLM 의 문맥 상한 인자(RG-ctx D2-0960) — init 요청에 max_model_len 이 있을 때만 그 칸. 없으면 빈 사전(모델 config 의 문맥 상한 그대로 — 지금까지의 인자와 같음)."""
    n = req.get("max_model_len")
    return {} if n is None else {"max_model_len": int(n)}


def serve_kwargs(req: Mapping[str, Any]) -> dict[str, Any]:
    """vllm.LLM 의 서빙 인자(§35.33 ② qgen 서빙 손잡이) — 텐서 병렬·접두 캐시는 늘 칸이 있고(주지 않으면 1 · 끔 — 지금 값 그대로),
    메모리 사용률·chunked prefill 예산은 init 요청 serve 에 있을 때만 · 지표(선점 수)는 serve.metrics 일 때만 켬(disable_log_stats False)."""
    s = req.get("serve") or {}
    kw: dict[str, Any] = {
        "tensor_parallel_size": int(s.get("tp", 1)),
        "enable_prefix_caching": bool(s.get("prefix_cache", False)),
    }
    if s.get("mem_util") is not None:
        kw["gpu_memory_utilization"] = float(s["mem_util"])
    if s.get("max_batched_tokens") is not None:
        kw["max_num_batched_tokens"] = int(s["max_batched_tokens"])
    if s.get("metrics"):
        kw["disable_log_stats"] = False
    return kw


def serve_llm(vllm: Any, view: Path, seed: int, req: Mapping[str, Any]) -> Any:
    """서빙 손잡이를 준 run 의 vllm.LLM(§35.33 ②) — 손잡이 없는 부름(_Worker.__init__)과 같은 인자에 텐서 병렬·접두 캐시를 serve_kwargs 로."""
    return vllm.LLM(
        model=str(view),
        tokenizer=str(view),
        dtype="bfloat16",
        seed=seed,
        max_num_seqs=int(req["batch"]),
        **serve_kwargs(req),
        **ctx_kwargs(req),
    )


def batch_invariant_env(req: Mapping[str, Any], environ: Any) -> None:
    """배치 불변 모드 환경(§35.33 ② engine_batch_invariant) — serve.batch_invariant 가 거짓이면 끔("0"), 아니면 지금처럼 setdefault 켬("1")."""
    if (req.get("serve") or {}).get("batch_invariant") is False:
        environ["VLLM_BATCH_INVARIANT"] = "0"
    else:
        environ.setdefault("VLLM_BATCH_INVARIANT", "1")


class _Worker:
    def __init__(self, req: Mapping[str, Any]) -> None:
        # 판 4 보강 2(§28 — 교사 모드의 학생 토크나이저): tokenizer_only 면 vLLM·torch 를 띄우지 않고 토크나이저·채팅 틀만(GPU 없음)
        self.tokenizer_only = bool(req.get("tokenizer_only"))
        import transformers

        if self.tokenizer_only:
            self.batch_invariant = None
            self.versions = {"transformers": transformers.__version__}
        else:
            # 배치 불변 모드 — 엔진 판이 아는 경우에만(모르는 변수는 무시되므로 envs 표로 확인) · §35.33 ② 끔 손잡이
            batch_invariant_env(req, os.environ)
            import torch
            import vllm
            from vllm import envs as venvs

            self.batch_invariant = bool(getattr(venvs, "VLLM_BATCH_INVARIANT", False))
            self.versions = {
                "vllm": vllm.__version__,
                "torch": torch.__version__,
                "transformers": transformers.__version__,
            }
        # model/·tokenizer/ 를 모은 보기 폴더 하나를 토크나이저·vLLM 의 model·tokenizer 로(build_ckpt_view 이름 규칙)
        self._view_tmp = tempfile.TemporaryDirectory(prefix="pmodel-vllm-ckpt-")
        view = Path(self._view_tmp.name) / "ckpt"
        self.view = build_ckpt_view(Path(req["model_dir"]), Path(req["tokenizer_dir"]), view)
        self.tok = transformers.AutoTokenizer.from_pretrained(str(view), local_files_only=True)
        self.kw = dict(req.get("template_kwargs") or {})
        self.system = req.get("system")
        self.max_new = int(req["max_new"])
        self.seed = int(req["seed"])
        # 판 3(ids_mode — selfrw·selfgen): BOS 접두 · 채팅 틀 턴 끝 멈춤 · 생각 칸 표지 id(rewrite 는 이 칸들을 쓰지 않음)
        self.ids_mode = bool(req.get("ids_mode"))
        self.prefix = [int(x) for x in req.get("bos_prefix") or []]
        self.turn_end: dict[str, Any] | None = None
        self.channel: tuple[int, int] | None = None
        if self.ids_mode:
            self.turn_end = turn_end_stop(
                lambda msgs: self.tok.apply_chat_template(
                    msgs, tokenize=False, add_generation_prompt=False, **self.kw
                ),
                lambda text: list(self.tok(text, add_special_tokens=False)["input_ids"]),
                {
                    int(i): str(t.content)
                    for i, t in self.tok.added_tokens_decoder.items()
                    if t.special
                },
                self.tok.eos_token_id,
            )
            self.channel = channel_ids(view, self.tok)
        if self.tokenizer_only:
            return
        import vllm

        self.metrics = bool((req.get("serve") or {}).get("metrics"))
        self.SamplingParams = vllm.SamplingParams
        # §35.33 ② 서빙 손잡이를 준 run 만 serve_llm — 아래 부름은 손잡이 없는 run 의 지금 인자 그대로
        if req.get("serve"):
            self.llm = serve_llm(vllm, view, self.seed, req)
            return
        self.llm = vllm.LLM(
            model=str(view),
            tokenizer=str(view),
            dtype="bfloat16",
            seed=self.seed,
            tensor_parallel_size=1,
            max_num_seqs=int(req["batch"]),
            enable_prefix_caching=False,
            **ctx_kwargs(req),
        )

    def render(self, messages: list[dict[str, str]]) -> str:
        msgs = ([{"role": "system", "content": self.system}] if self.system else []) + messages
        return str(
            self.tok.apply_chat_template(
                msgs, tokenize=False, add_generation_prompt=True, **self.kw
            )
        )

    def count(self, text: str) -> int:
        return len(self.tok(text, add_special_tokens=False)["input_ids"])

    def count_prompt(self, text: str) -> int:
        """글 프롬프트의 토큰 수 — vLLM 이 LLM.generate 의 글 프롬프트를 토큰으로 바꾸는 기본값(특수 토큰 붙임)과 같게."""
        return len(self.tok(text)["input_ids"])

    def max_model_len(self) -> int | None:
        if self.tokenizer_only:
            return None
        return int(self.llm.llm_engine.model_config.max_model_len)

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

    def ids(self, text: str) -> list[int]:
        """판 3 — 렌더 글을 특수 토큰 추가 없이 인코딩 + BOS 접두(이미 머리에 있으면 붙이지 않음 — eval vllmgen ids 와 같은 규칙)."""
        ids = list(self.tok(text, add_special_tokens=False)["input_ids"])
        if self.prefix and ids[: len(self.prefix)] != self.prefix:
            ids = self.prefix + ids
        return ids

    def chat_text(
        self,
        messages: list[dict[str, str]],
        *,
        gen: bool,
        kw: Mapping[str, Any] | None = None,
        system: str | None = None,
        override: bool = False,
    ) -> str:
        """override(판 2 qg-think-2 생각 끔 재시도 렌더만): 틀 인자·시스템 글을 요청이 준 값으로. 기본 길은 init 값 그대로(바이트 불변)."""
        sysm = system if override else self.system
        tkw = dict(kw or {}) if override else self.kw
        msgs = ([{"role": "system", "content": sysm}] if sysm else []) + messages
        return str(
            self.tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=gen, **tkw)
        )

    def split_channel(self, ids: list[int]) -> tuple[str, list[str] | None]:
        """출력 토큰에서 생각 칸(특수 토큰 짝) 구간을 떼어 냄 → (구간 밖 글, 구간 글 목록 | None). 짝이 없으면 None(글 그대로)."""
        text, spans, _open = self.split_channel_full(ids)
        return text, spans

    def split_channel_full(self, ids: list[int]) -> tuple[str, list[str] | None, bool]:
        """split_channel + 마지막 칸이 닫히지 않았나(판 4 보강 4 srt-1 §34.3 ③ — R-srt: 닫힘 여부를 줄에 실음)."""
        if self.channel is None or self.channel[0] not in ids:
            return "", None, False
        soc, eoc = self.channel
        outside: list[int] = []
        spans: list[str] = []
        cur: list[int] | None = None
        for t in ids:
            if t == soc and cur is None:
                cur = []
            elif t == eoc and cur is not None:
                spans.append(self.tok.decode(cur, skip_special_tokens=True))
                cur = None
            elif cur is not None:
                cur.append(t)
            else:
                outside.append(t)
        unclosed = cur is not None
        if cur is not None:  # 닫히지 않은 생각 칸 — 뒤 글 전부를 구간으로
            spans.append(self.tok.decode(cur, skip_special_tokens=True))
        return self.tok.decode(outside, skip_special_tokens=True), spans, unclosed

    def generate_ids(
        self, prompts: list[list[int]], n: int | None = None, temperature: float | None = None
    ) -> list[Any]:
        """탐욕 1회(n·temperature 없음 — 판 3 그대로) → 줄마다 {text, n_tokens, truncated, think}.
        판 4 보강 2 srj-2(n > 1): 온도 temperature·top_p 1 로 n 개 → 줄마다 그 목록(표본 번호 순 = vLLM outputs 순)."""
        kw: dict[str, Any] = {
            "temperature": 0.0 if n is None else float(temperature or 0.0),
            "top_p": 1.0,
            "max_tokens": self.max_new,
            "seed": self.seed,
            "n": 1 if n is None else int(n),
        }
        if self.turn_end and self.turn_end["stop_ids"]:
            kw["stop_token_ids"] = list(self.turn_end["stop_ids"])
        sp = self.SamplingParams(**kw)
        outs = self.llm.generate(
            [{"prompt_token_ids": [int(t) for t in p]} for p in prompts], sp, use_tqdm=False
        )
        rows: list[Any] = []
        for o in outs:
            got = []
            for c in o.outputs if n is not None else o.outputs[:1]:
                ids = [int(t) for t in c.token_ids]
                text, think, unclosed = self.split_channel_full(ids)
                got.append(
                    {
                        "text": c.text if think is None else text,
                        "n_tokens": len(ids),
                        "truncated": c.finish_reason == "length",
                        "think": think,
                        # 판 4 보강 4(R-srt) — 닫히지 않은 칸이 있을 때만 칸(다른 줄 꼴 그대로)
                        **({"think_unclosed": True} if unclosed else {}),
                    }
                )
            rows.append(got if n is not None else got[0])
        return rows

    def generate_ids_seeded(
        self, prompts: list[list[int]], seeds: list[int], temperature: float
    ) -> list[Any]:
        """판 5 qgen 재풀이 — 문항마다 제 씨앗의 SamplingParams 하나(n 1 · 온도 temperature · top_p 1) → 줄마다 {text, n_tokens, truncated, think}."""
        sps = []
        for s in seeds:
            kw: dict[str, Any] = {
                "temperature": float(temperature),
                "top_p": 1.0,
                "max_tokens": self.max_new,
                "seed": int(s),
                "n": 1,
            }
            if self.turn_end and self.turn_end["stop_ids"]:
                kw["stop_token_ids"] = list(self.turn_end["stop_ids"])
            sps.append(self.SamplingParams(**kw))
        outs = self.llm.generate(
            [{"prompt_token_ids": [int(t) for t in p]} for p in prompts], sps, use_tqdm=False
        )
        rows: list[Any] = []
        for o in outs:
            c = o.outputs[0]
            ids = [int(t) for t in c.token_ids]
            text, think, unclosed = self.split_channel_full(ids)
            rows.append({"text": c.text if think is None else text, "n_tokens": len(ids),
                         "truncated": c.finish_reason == "length", "think": think,
                         **({"think_unclosed": True} if unclosed else {})})  # fmt: skip
        return rows

    def reset_prefix_cache(self) -> None:
        """접두 캐시 비움(§35.33 ③ ④) — vLLM 이 거짓을 돌려주면(돌고 있는 요청 등) 오류(조용히 넘어가지 않음)."""
        if not self.llm.reset_prefix_cache():
            raise RuntimeError("vLLM 이 접두 캐시를 비우지 못했습니다(reset_prefix_cache 거짓)")

    def preemptions(self) -> int | None:
        """선점 수 누계 — 지표를 켠 엔진(serve.metrics)만 · 지표에 vllm:num_preemptions 가 없으면 None."""
        if not self.metrics:
            return None
        got = [m for m in self.llm.get_metrics() if str(m.name).startswith("vllm:num_preemptions")]
        if not got:
            return None
        return int(sum(int(getattr(m, "value", 0) or 0) for m in got))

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
                    "max_model_len": w.max_model_len(),
                }
                if w.ids_mode:  # 판 3 만 — rewrite 의 init 답은 판 2 그대로
                    res["turn_end"] = w.turn_end
                    res["channel"] = list(w.channel) if w.channel else None
            elif op == "close":
                say({"ok": True, "result": None})
                return 0
            elif w is None:
                raise RuntimeError("init 전에 부름")
            elif op == "render":
                res = w.render(req["messages"])
            elif op == "count":
                res = w.count(req["text"])
            elif op == "count_many":
                res = [w.count(t) for t in req["texts"]]
            elif op == "count_prompts":
                res = [w.count_prompt(t) for t in req["prompts"]]
            elif op == "generate":
                res = w.generate(req["prompts"])
            elif op == "nll":
                res = w.nll(req["pairs"])
            elif op == "render_ids":
                if "template_kwargs" in req:  # 판 2 qg-think-2 — 요청마다 틀 인자(생각 끔 재시도)
                    res = [w.ids(w.chat_text(c, gen=True, kw=req["template_kwargs"], system=req.get("system"), override=True))
                           for c in req["conversations"]]  # fmt: skip
                else:
                    res = [w.ids(w.chat_text(c, gen=True)) for c in req["conversations"]]
            elif op == "chat_lens":
                res = [len(w.ids(w.chat_text(c, gen=False))) for c in req["conversations"]]
            elif op == "generate_ids":
                res = w.generate_ids(req["prompts"])
            elif op == "generate_ids_n":  # 판 4 보강 2 srj-2 — 문항당 n 개 표집
                res = w.generate_ids(req["prompts"], int(req["n"]), float(req["temperature"]))
            elif op == "reset_prefix_cache":  # §35.33 ③ ④ — 덩이 시작 접두 캐시 비움
                w.reset_prefix_cache()
                res = True
            elif op == "preemptions":  # §35.33 ④ — 선점 수 누계(지표 끈 엔진은 None)
                res = w.preemptions()
            elif op == "generate_ids_seeded":  # 판 5 qgen 재풀이 — 문항마다 제 씨앗
                res = w.generate_ids_seeded(
                    req["prompts"], [int(x) for x in req["seeds"]], float(req["temperature"])
                )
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
