# SPDX-License-Identifier: Apache-2.0
"""병합(merged — cpt.md §15.7, `merge = last_k_average`) · 끝 토큰 보존 검사(§15.8b) — 구현 회차 C3.

병합 = 감쇠 구간 안 같은 간격 k 지점(`points` 산출에 든 bf16 가중치)을 **fp32 로 더해 k 로 나눈 뒤 bf16 으로**(설계 범위: 평균 재료를 학습 중 fp32 주
가중치가 아니라 내보낸 bf16 지점으로 함 — 산출만으로 다시 셀 수 있게, 사후 검사 cpt.merge_recompute 가 같은 식으로 첫 텐서를 다시 셈).
더하는 순서 = 지점 걸음 오름차순. 텐서 하나씩 읽어(safetensors safe_open) 메모리는 텐서 하나 × (k + 1) 몫.
파일 꼴은 마지막 지점의 model/ 을 그대로 따름(같은 이름의 safetensors 조각·색인·config·generation_config — 텐서 값만 평균).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any


def _tensor_files(model_dir: Path) -> dict[str, Path]:
    """텐서 이름 → 그 텐서가 든 safetensors 파일(조각이 여럿이어도)."""
    from safetensors import safe_open  # noqa: PLC0415

    out: dict[str, Path] = {}
    for f in sorted(model_dir.glob("*.safetensors")):
        with safe_open(str(f), framework="pt") as h:
            for k in h.keys():  # noqa: SIM118 — safe_open 은 keys() 만 줌
                out[k] = f
    return out


def mean_tensor(name: str, members: list[dict[str, Path]]) -> Any:
    """지점들의 같은 이름 텐서 → fp32 합 ÷ k → bf16(걸음 오름차순으로 더함)."""
    import torch  # noqa: PLC0415
    from safetensors import safe_open  # noqa: PLC0415

    acc = None
    for files in members:
        with safe_open(str(files[name]), framework="pt") as h:
            t = h.get_tensor(name).to(torch.float32)
        acc = t if acc is None else acc.add_(t)
    assert acc is not None
    return acc.div_(len(members)).to(torch.bfloat16)


def average_points(member_model_dirs: list[Path], out_model_dir: Path) -> dict[str, Any]:
    """병합본을 out_model_dir 에 씀. 반환 {tensors, files, k}."""
    from safetensors import safe_open  # noqa: PLC0415
    from safetensors.torch import save_file  # noqa: PLC0415

    members = [_tensor_files(d) for d in member_model_dirs]
    names = set(members[0])
    for i, m in enumerate(members[1:], 2):
        if set(m) != names:
            raise ValueError(f"병합 지점 {i} 의 텐서 이름이 첫 지점과 다름")
    tmpl = member_model_dirs[-1]
    out_model_dir.mkdir(parents=True, exist_ok=True)
    for f in sorted(tmpl.iterdir()):
        if f.is_file() and f.suffix != ".safetensors":
            shutil.copyfile(f, out_model_dir / f.name)
    n = 0
    files = sorted(tmpl.glob("*.safetensors"))
    for f in files:
        with safe_open(str(f), framework="pt") as h:
            keys = list(h.keys())  # noqa: SIM118
            meta = h.metadata()
        out = {k: mean_tensor(k, members) for k in keys}
        save_file(out, str(out_model_dir / f.name), metadata=meta)
        n += len(out)
        del out
    return {"tensors": n, "files": len(files), "k": len(member_model_dirs)}


def first_tensor_name(model_dir: Path) -> str:
    return sorted(_tensor_files(model_dir))[0]


def recompute_first(
    merged_model_dir: Path, member_model_dirs: list[Path], name: str | None = None
) -> str | None:
    """cpt.merge_recompute — 이름순 첫 텐서(name 을 주면 그 텐서)를 지점에서 다시 평균해 병합본과 바이트 같은지(비용 때문에 텐서 하나 — §15.13). 같으면 None.
    LoRA 산출은 호출하는 쪽이 대상 층 텐서 하나를 더 셈(지점 = 병합 가중치 — A·B 를 따로 평균한 병합본을 잡게, cpt.md §15.24 ⑤)."""
    import torch  # noqa: PLC0415
    from safetensors import safe_open  # noqa: PLC0415

    got_files = _tensor_files(merged_model_dir)
    name = name or sorted(got_files)[0]
    want = mean_tensor(name, [_tensor_files(d) for d in member_model_dirs])
    with safe_open(str(got_files[name]), framework="pt") as h:
        got = h.get_tensor(name)
    if got.dtype != want.dtype or got.shape != want.shape or not torch.equal(got, want):
        return f"첫 텐서 {name} 이 지점 {len(member_model_dirs)}개의 fp32 평균(→ bf16)과 다름"
    return None


# ── 끝 토큰 보존(§15.8b) ──


def eos_list(gen_config: Path) -> list[int] | None:
    """generation_config.json 의 eos_token_id 목록(정수 하나면 [그것], 칸 없으면 []). 파일이 없으면 None."""
    if not gen_config.is_file():
        return None
    v = json.loads(gen_config.read_text(encoding="utf-8")).get("eos_token_id")
    if v is None:
        return []
    return [v] if isinstance(v, int) else [int(x) for x in v]


def eos_problems(
    model_dir: Path, init_model_dir: Path, *, check: str = "checkpoint.eos_preserved"
) -> list[str]:
    """산출 model/generation_config.json 의 끝 토큰 목록이 init 의 목록을 모두 포함하는지(§15.8b — v1 저장이 끝 토큰을 토크나이저 값으로 덮어쓴 경고).
    init 에 생성 설정이 없으면 대조할 것 없음(통과)."""
    want = eos_list(init_model_dir / "generation_config.json")
    if want is None:
        return []
    got = eos_list(model_dir / "generation_config.json")
    if got is None:
        return [
            f"{check}: init 에는 generation_config.json 이 있는데 산출 {model_dir.parent.name}/model 에 없음(끝 토큰 {want})"
        ]
    missing = [x for x in want if x not in got]
    if missing:
        return [
            f"{check}: 산출의 끝 토큰 목록 {got} 에 init 의 {missing} 가 빠짐(init {want}) — 생성이 멈추지 않을 수 있음"
        ]
    return []
