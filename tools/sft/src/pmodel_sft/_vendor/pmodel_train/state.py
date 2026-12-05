# vendored from: packages/pmodel-train/src/pmodel_train/state.py
# sha256: 58f5e15f6be3fbbed82168ddce2146e312c03ca34417a0d64ec0fa77d3444860
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N818, N812 — 계약 오류 이름 · lora 모듈 별칭(LR)
"""학습 상태 저장·불러오기 · 평가 지점 내보내기 — 공용 학습 엔진 첫 사본(tr-1, docs/tools/sft.md §17). 원본 = tools/cpt/src/pmodel_cpt/engines/state.py
(cpt.md §15.7 — 구현 회차 C3)를 읽어 복사하고 도구 모듈 import 둘만 뺐다: 시험 손잡이 skip_optim_resume 은 ck 칸으로, 진행 문구 머리는 ck["log_prefix"] 로 받음.
한 장 경로와 분할 경로가 같은 `Checkpointer` 를 쓴다.

재개 상태 = 모델·옵티마이저·난수(순위마다)·데이터 위치(걸음 번호 — 학습 열은 결정적으로 다시 짬)·그때까지의 trace 줄. 자리는 부분 산출 폴더
`<출력>/_partial/<열쇠>/state/step-<걸음 9자리>/`(spine.md §5.4 ③ 의 자리 — 산출 아님, 최근 RESUME_KEEP 개만). 쓰는 순서가 규약이다:
`_tmp-` 디렉터리에 파일을 다 쓰고 fsync → **마지막에** progress.json → 디렉터리 이름을 바꿈. progress.json 이 없는 디렉터리는 미완성이라 읽지 않는다.
tr-5(sft S4b — sft.md §19): progress.json 에 걸음 시간을 싣지 않는다 — 실행마다 달라 상태 디렉터리(학습 상태 산출로 넘어가는 바이트)가 갈리므로
부분 산출 폴더의 `logs/step_seconds/step-<걸음>.json` 에 따로 둠(같은 run 이 끊겼다 이어 갈 때만 읽음 · 이어 받는 다른 run 은 걸음 시간을 이어 받지 않음).

- 한 장: model.pt(fp32 상태) · optim.pt · rng_rank0.pt — torch.save.
- 분할(FSDP2): torch.distributed.checkpoint(DCP) 의 분할 파일(순위마다 자기 몫) + rng_rank<r>.pt. **같은 장 수로만** 이어 감(state.json num_gpus — §15.14).
  tr-6: DCP `.metadata` 에 torch 기본 storage_meta(무작위 save_id · 절대 경로)를 넣지 않음(`dcp_writer`) — 같은 학습이면 분할 상태도 같은 바이트.

내보내기(평가 지점) = 그 걸음의 bf16 HF 가중치(`final` 과 같은 꼴 — init 에서 만든 bf16 모델에 상태를 실어 save_pretrained).

LoRA(tr-4 — sft S3, 원본 = cpt C-lora 의 tools/cpt/src/pmodel_cpt/engines/state.py 의 lora 칸 · cpt.md §15.24 ⑤ · sft.md §6.2 ④, lora 칸): 재개 상태 =
**어댑터 A·B(fp32)·어댑터 옵티마이저 상태**·난수·데이터 위치만(기반 가중치는 저장하지 않음 — 입력 init 이 같다는 것은 서명이 지킴). 한 장 = model.pt 에 A·B 만,
분할 = DCP `ignore_frozen_params` + A·B 열쇠만 다시 거름(묶인 임베딩의 둘째 이름 lm_head 가 남지 않게) · 불러올 때 strict 끔. 내보내기 = 병합 가중치(W + 배율 · B · A 를
fp32 로 셈해 bf16)의 model/ + 어댑터 adapter/(PEFT 꼴 bf16) — 같은 패키지의 lora 모듈. lora = None 이면 전체 학습 경로 그대로(tr-3 와 같은 동작).
lora = {spec{r, alpha, targets, dropout}, seed, base_ref, adapter_out?, merge_probe?, break_no_scale?}(break_no_scale = 시험 손잡이 — 병합만 배율 1 로).
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

PROGRESS = "progress.json"
STEP_DIR = "step-{:09d}"
TMP_PREFIX = "_tmp-"


def fsync_tree(d: Path) -> None:
    """디렉터리 아래 파일과 디렉터리 자신을 fsync(쓰기 규약 — 이름 바꾸기 전에 내용이 디스크에)."""
    for p in sorted(d.rglob("*")):
        if p.is_file():
            with open(p, "rb") as f:
                os.fsync(f.fileno())
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_progress(d: Path, progress: dict[str, Any]) -> None:
    tmp = d / (PROGRESS + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(progress, sort_keys=True, allow_nan=False))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, d / PROGRESS)


def complete_states(root: Path) -> list[tuple[int, Path]]:
    """다 쓴(progress.json 이 있는) 상태 디렉터리 (걸음, 경로) — 걸음 오름차순."""
    out = []
    if not root.is_dir():
        return out
    for p in root.iterdir():
        if p.name.startswith("step-") and (p / PROGRESS).is_file():
            try:
                out.append((int(p.name[5:]), p))
            except ValueError:
                continue
    return sorted(out)


def read_progress(d: Path) -> dict[str, Any]:
    return json.loads((d / PROGRESS).read_text(encoding="utf-8"))


def latest_state(root: Path, sig: str) -> tuple[int, Path, dict[str, Any]] | None:
    """서명(sig — 같은 학습 계획)이 같은 가장 늦은 상태. 다른 서명·읽지 못한 것은 건너뜀."""
    for step, p in reversed(complete_states(root)):
        try:
            prog = read_progress(p)
        except (OSError, ValueError):
            continue
        if prog.get("sig") == sig and prog.get("step") == step:
            return step, p, prog
    return None


def prune(root: Path, keep: int, protect: set[int] = frozenset()) -> None:
    """최근 keep 개만 남김(protect 걸음은 지우지 않음 — 산출로 넘길 마지막 상태). 남은 _tmp- 도 지움 · 지운 상태의 걸음 시간 기록도(tr-5)."""
    states = complete_states(root)
    for step, p in states[:-keep] if keep else states:
        if step not in protect:
            shutil.rmtree(p, ignore_errors=True)
    for p in root.glob(TMP_PREFIX + "*") if root.is_dir() else ():
        shutil.rmtree(p, ignore_errors=True)
    sd = step_seconds_dir(root)
    if sd.is_dir():
        live = {p.name for _s, p in complete_states(root)}
        for f in sd.glob("step-*.json"):
            if f.stem not in live:
                f.unlink(missing_ok=True)


def step_seconds_dir(root: Path) -> Path:
    """걸음 시간 기록 자리(tr-5 — 완료 표지 progress.json 밖): 재개 상태 뿌리의 형제 `logs/step_seconds/`(부분 산출 폴더의 logs 쪽).
    걸음 시간은 실행마다 달라 완료 표지에 두면 상태 디렉터리(학습 상태 산출로 넘어가는 바이트)가 실행마다 갈림(sft.md §19 tr-5 ①)."""
    return root.parent / "logs" / "step_seconds"


def write_step_seconds(root: Path, step: int, step_seconds: list[float]) -> None:
    """그 걸음 상태까지의 걸음 시간(원자적 쓰기 — 상태보다 먼저 씀: 상태가 다 써졌으면 기록도 있음)."""
    d = step_seconds_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    f = d / (STEP_DIR.format(step) + ".json")
    tmp = d / (f.name + ".tmp")
    tmp.write_text(json.dumps({"step": step, "step_seconds": step_seconds}), encoding="utf-8")
    os.replace(tmp, f)


def read_step_seconds(root: Path, step: int) -> list[float]:
    """같은 run 이 끊겼다 이어 갈 때 그 걸음까지의 걸음 시간 — 기록이 없거나 읽지 못하면 빈 목록(처리량 보고 재료일 뿐 학습과 무관)."""
    f = step_seconds_dir(root) / (STEP_DIR.format(step) + ".json")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return list(d.get("step_seconds") or []) if d.get("step") == step else []


def dcp_writer(path: Path) -> Any:
    """분할 재개 상태의 DCP 쓰개(tr-6, D2-0621 ②) — torch 기본 FileSystemWriter 와 같은 꼴(순위마다 파일 하나 · fsync · 스레드 하나)에
    `storage_meta()` 만 None 으로. 기본 쓰개는 `.metadata`(pickle)에 StorageMeta(checkpoint_id = 부분 산출 `_tmp-` 디렉터리의 **절대 경로** ·
    save_id = 실행마다 새 **무작위 UUID**)를 넣어 같은 학습의 분할 train_state 가 실행마다 바이트·content_id 가 갈리고 산출 안에 경로가 남았다.
    불러오기는 그 칸을 쓰지 않음(FileSystemReader 가 None 이면 빈 StorageMeta 로 채움 — tr-5 까지 쓴 상태도 그대로 읽힘)."""
    from torch.distributed.checkpoint import FileSystemWriter  # noqa: PLC0415

    class _Writer(FileSystemWriter):
        def storage_meta(self) -> Any:
            return None

    return _Writer(str(path))


def rng_get(cuda: bool) -> dict[str, Any]:
    import random  # noqa: PLC0415

    import torch  # noqa: PLC0415

    d: dict[str, Any] = {"torch": torch.get_rng_state(), "python": random.getstate()}
    if cuda:
        d["cuda"] = torch.cuda.get_rng_state()
    return d


def rng_set(d: dict[str, Any], cuda: bool) -> None:
    import random  # noqa: PLC0415

    import torch  # noqa: PLC0415

    torch.set_rng_state(d["torch"])
    random.setstate(d["python"])
    if cuda and "cuda" in d:
        torch.cuda.set_rng_state(d["cuda"])


# ══════════════════ 상태 지문 state-fp-1(tr-11 — cpt.md §15.54 ① · sft.md §42.36) ══════════════════

#: 지문 규칙 식별자 — 점검 산출·지문 파일에 그대로 실림(규칙을 바꾸면 새 이름)
STATE_FP_ID = "state-fp-1"
#: 해시·순서·정규화 상수(규칙의 정본 — 바꾸면 STATE_FP_ID 를 바꿈)
STATE_FP_V1: dict[str, Any] = {
    "id": STATE_FP_ID,
    "hash": "sha256",
    "head_sep": "\x1e",  # 항목 해시 = sha256(머리 정규 JSON + 「\x1e」 + 몫 바이트)
    "chunk_bytes": 256 * 2**20,  # GPU 텐서를 CPU 로 옮겨 해시에 흘리는 조각(메모리 상한)
    "python_rng_pickle_protocol": 4,
    # 〔§15.54 ⑦-3·⑦-4〕 optim_groups = 묶음마다 {정렬한 매개변수 이름, 하이퍼}(① 의 optim_hparams 를 소속까지 — 실패 이름은 ⑦ 을 따름) ·
    # data = 계산값(보조) · data_next = 자료 선택기가 실제로 가리키는 다음 묶음의 순서 열쇠(정렬하지 않은 실제 순서)
    "categories": ("weights", "optim", "optim_groups", "rng", "data", "data_next"),
    # 항목 해시를 「열쇠 \x1e 해시 \n」 으로 열쇠 이름 순으로 이어 sha256 → 항목 지문
}
#: 지문 파일 자리 — 재개 상태 뿌리의 형제 logs/ 아래(상태 디렉터리 바이트는 다음 산출로 넘어갈 수 있어 거기 쓰지 않음)
STATE_FP_DIR = "state_fp"


def _fp_jsonable(x: Any) -> Any:
    """param_groups 하이퍼·자료 위치 값 → JSON 값(텐서는 수 또는 목록 · 튜플은 목록 · 그 밖은 repr)."""
    if hasattr(x, "tolist") and hasattr(x, "dtype"):
        return x.tolist()
    if isinstance(x, (list, tuple)):
        return [_fp_jsonable(v) for v in x]
    if isinstance(x, dict):
        return {str(k): _fp_jsonable(v) for k, v in x.items()}
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    return repr(x)


def _fp_canon(o: Any) -> bytes:
    return json.dumps(
        _fp_jsonable(o), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def _is_tensor(x: Any) -> bool:
    return hasattr(x, "dtype") and hasattr(x, "shape") and hasattr(x, "detach")


def _fp_tensor(key: str, t: Any) -> str:
    """텐서 한 항목 — 머리(열쇠·dtype·그 순위 몫 모양·전역 모양·몫의 전역 시작 좌표) + 몫 바이트. DTensor 는 자기 몫만(to_local)."""
    import hashlib  # noqa: PLC0415

    import torch  # noqa: PLC0415

    local = t.to_local() if hasattr(t, "to_local") else t
    offset = [0] * local.dim()
    if hasattr(t, "placements") and hasattr(t, "device_mesh"):
        from torch.distributed.tensor._utils import (  # noqa: PLC0415
            compute_local_shape_and_global_offset,
        )

        _shape, off = compute_local_shape_and_global_offset(t.shape, t.device_mesh, t.placements)
        offset = [int(v) for v in off]
    head = {
        "key": key,
        "dtype": str(local.dtype).removeprefix("torch."),
        "local_shape": [int(v) for v in local.shape],
        "global_shape": [int(v) for v in t.shape],
        "offset": offset,
    }
    h = hashlib.sha256(_fp_canon(head) + STATE_FP_V1["head_sep"].encode())
    flat = local.detach().contiguous().reshape(-1).view(torch.uint8)
    step = int(STATE_FP_V1["chunk_bytes"])
    for i in range(0, flat.numel(), step):
        h.update(flat[i : i + step].cpu().numpy())
    return h.hexdigest()


def _fp_value(key: str, v: Any) -> str:
    """텐서 아닌 항목(정수 step 등) — 머리에 값을 넣은 정규 JSON 의 sha256."""
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(
        _fp_canon({"key": key, "value": v}) + STATE_FP_V1["head_sep"].encode()
    ).hexdigest()


def _fp_bytes(key: str, b: bytes) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(
        _fp_canon({"key": key}) + STATE_FP_V1["head_sep"].encode() + b
    ).hexdigest()


def _fp_join(items: dict[str, str]) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(
        "".join(f"{k}\x1e{items[k]}\n" for k in sorted(items)).encode("utf-8")
    ).hexdigest()


def state_fingerprint(
    msd: dict[str, Any],
    osd: dict[str, Any],
    rng: dict[str, Any],
    data_pos: dict[str, Any],
    *,
    data_next: dict[str, Any] | None = None,
    param_names: list[str] | None = None,
) -> dict[str, Any]:
    """한 순위의 상태 지문(STATE_FP_V1 — cpt.md §15.54 ①). 받는 것 = 저장·되살린 직후 그 순위가 가진 바로 그 사전들:
    msd = 모델 사전(학습 대상 열쇠 — 저장과 같은 집합) · osd = 옵티마이저 사전({state, param_groups}) · rng = rng_get 의 셋 · data_pos = 자료 위치 계산값(보조) ·
    data_next = 다음 묶음(그 순위가 걸음 k+1 에 쓸 시퀀스·기록의 순서 열쇠 — 엔진 자료 선택기가 실제로 가리키는 것, 칸마다 한 항목).
    param_names = 옵티마이저 사전의 정수 색인 → 매개변수 이름(한 장 경로 — 분할 사전은 이미 이름). 반환 =
    {fp, categories{weights, optim, optim_groups, rng, data, data_next}, n_tensors{weights, optim}, items{항목 → {열쇠 → 해시}}, data, data_next(값)}."""

    def name_of(pid: Any) -> str:
        if param_names is not None and isinstance(pid, int) and 0 <= pid < len(param_names):
            return param_names[pid]
        return str(pid)

    items: dict[str, dict[str, str]] = {c: {} for c in STATE_FP_V1["categories"]}
    n_t = {"weights": 0, "optim": 0}
    for k in sorted(msd):
        v = msd[k]
        if _is_tensor(v):
            items["weights"][k] = _fp_tensor(k, v)
            n_t["weights"] += 1
        else:
            items["weights"][k] = _fp_value(k, v)
    for pid, st in (osd.get("state") or {}).items():
        pn = name_of(pid)
        for f in sorted(st):
            key = f"{pn}/{f}"
            v = st[f]
            if _is_tensor(v):
                items["optim"][key] = _fp_tensor(key, v)
                n_t["optim"] += 1
            else:
                items["optim"][key] = _fp_value(key, v)
    # 〔리뷰 235301Z ③〕 묶음마다 정렬한 매개변수 이름 목록 + 하이퍼(params 색인 뺌) — 소속만 바뀌어도 갈림
    for i, g in enumerate(osd.get("param_groups") or []):
        key = f"group{i:03d}"
        doc = {
            "params": sorted(name_of(p) for p in g.get("params") or []),
            "hyper": {kk: vv for kk, vv in g.items() if kk != "params"},
        }
        items["optim_groups"][key] = _fp_value(key, doc)
    import pickle  # noqa: PLC0415

    for name in sorted(rng):
        v = rng[name]
        if name == "python":
            b = pickle.dumps(v, protocol=int(STATE_FP_V1["python_rng_pickle_protocol"]))
        elif _is_tensor(v):
            b = v.detach().cpu().contiguous().numpy().tobytes()
        else:
            b = _fp_canon(v)
        items["rng"][name] = _fp_bytes(name, b)
    for k in sorted(data_pos):
        items["data"][k] = _fp_value(k, data_pos[k])
    for k in sorted(data_next or {}):
        items["data_next"][k] = _fp_value(k, (data_next or {})[k])
    return {
        "fp": STATE_FP_ID,
        "categories": {c: _fp_join(items[c]) for c in STATE_FP_V1["categories"]},
        "n_tensors": n_t,
        "items": items,
        "data": _fp_jsonable(data_pos),
        "data_next": _fp_jsonable(data_next),
    }


def read_state_fp(fp_root: Path, step: int, side: str) -> dict[int, dict[str, Any]]:
    """지문 파일 모음 — {순위: 문서}. 자리 = <fp_root>/step_<k>/<side>/rank<r>.json(없으면 빈 사전 · 읽지 못한 파일은 건너뜀)."""
    d = Path(fp_root) / f"step_{step}" / side
    out: dict[int, dict[str, Any]] = {}
    if not d.is_dir():
        return out
    for f in sorted(d.glob("rank*.json")):
        try:
            out[int(f.stem[4:])] = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return out


def state_fp_summary(doc: dict[str, Any]) -> dict[str, Any]:
    """점검 산출에 싣는 순위 지문 요약 — 항목 지문·텐서 수·규칙 이름·걸음·장 수(항목별 해시는 logs 쪽 파일)."""
    return {
        kk: doc.get(kk) for kk in ("fp", "side", "rank", "world", "step", "categories", "n_tensors")
    }


def _rank_of(r: Any) -> int:
    """순위 열쇠 — 정수 · 「3」 · 「rank3」(state_fp 내용 꼴 §15.54 ⑦-2) 모두 받음."""
    return int(str(r).removeprefix("rank"))


def compare_state_fp(
    saved: dict[Any, dict[str, Any]], restored: dict[Any, dict[str, Any]], *, max_names: int = 3
) -> list[str]:
    """저장 직후 대 되살린 직후 지문 비교(문턱 없음 — 같거나 다름). ⓐ 순위 수 같음 ⓑ 순위마다 항목 지문 같음 ⓒ 텐서 수 같음 ·
    규칙 이름 state-fp-1. 문구 = 어긋난 순위·항목 이름·텐서 열쇠 이름(최대 셋)·수만(값·바이트 없음). 요약(items 없음)끼리도 비교함."""
    probs: list[str] = []
    if not saved:
        probs.append("저장 쪽 지문 없음 — 부분 산출을 지우고 다시")
    if not restored:
        probs.append("되살린 쪽 지문 없음")
    if probs:
        return probs
    sv = {_rank_of(r): d for r, d in saved.items()}
    rv = {_rank_of(r): d for r, d in restored.items()}
    s_keys, r_keys = set(sv), set(rv)
    worlds = {d.get("world") for d in [*sv.values(), *rv.values()]}
    if s_keys != r_keys or len(worlds) != 1 or worlds != {len(s_keys)}:
        probs.append(
            f"순위 수 다름 — 저장 쪽 순위 {sorted(s_keys)} · 되살린 쪽 순위 {sorted(r_keys)} · 기록된 장 수 {sorted(map(str, worlds))}"
        )
    for r in sorted(s_keys & r_keys):
        a, b = sv[r], rv[r]
        for d, side in ((a, "저장"), (b, "되살린")):
            if d.get("fp") != STATE_FP_ID:
                probs.append(f"순위 {r} {side} 쪽 지문 규칙 {d.get('fp')!r} ≠ {STATE_FP_ID}")
        ca, cb = a.get("categories") or {}, b.get("categories") or {}
        for c in STATE_FP_V1["categories"]:
            if ca.get(c) is None or cb.get(c) is None or ca.get(c) != cb.get(c):
                ia = (a.get("items") or {}).get(c)
                ib = (b.get("items") or {}).get(c)
                if isinstance(ia, dict) and isinstance(ib, dict):
                    bad = sorted(k for k in set(ia) | set(ib) if ia.get(k) != ib.get(k))
                    names = f" — 열쇠 {bad[:max_names]}{' 외' if len(bad) > max_names else ''} (다른 것 {len(bad)}개)"
                else:
                    names = " — 항목별 해시 없음(요약 비교)"
                probs.append(f"순위 {r} 항목 {c} 다름{names}")
        if (a.get("n_tensors") or None) != (b.get("n_tensors") or None) or not a.get("n_tensors"):
            probs.append(
                f"순위 {r} 텐서 수 다름 — 저장 {a.get('n_tensors')} · 되살린 {b.get('n_tensors')}"
            )
    return probs


class Checkpointer:
    """재개 상태·내보내기·이어 학습 불러오기를 한 자리에서(spec ck — 아래 칸). ck 가 None 이면 아무것도 하지 않음(이전 판 경로 그대로).

    ck = {sig, first_step, last_step, step_tokens, resume_root, resume_every, save_last, export_root, export_steps[], init_state, kill_after_state,
          skip_optim_resume, log_prefix}
      first_step = 이번 run 첫 걸음(이어 학습이면 A) · last_step = 마지막 걸음 · resume_every = 재개 상태 간격(걸음, None = 저장 없음) ·
      save_last = 마지막 걸음 끝 상태를 남김(stable 의 state 산출) · export_steps = 평가 지점 걸음 · init_state = 이어 받을 cpt_train_state 의 상태 디렉터리 ·
      kill_after_state = 시험 손잡이(그 걸음 상태를 쓴 뒤 도구 프로세스를 SIGKILL — 끊고 재개 시험).
    〔tr-11 — cpt.md §15.54 ①〕 fingerprint = 상태 지문 손잡이(출발 전 점검 재개 대조의 두 run 만 — 학습 명령은 이 칸이 없어 상태·시간·산출 바이트 그대로):
      {dir: 지문 뿌리(없으면 재개 상태 뿌리의 형제 logs/state_fp)}. 켜지면 상태를 쓴 직후(saved)·되살린 직후(restored) 그 순위의 지문을
      <dir>/step_<k>/<saved|restored>/rank<r>.json 에 씀. 자료 위치는 엔진이 단 `data_selector`(다음 걸음 번호 → {next_batch, order_sha256, seqs_per_step})가
      실제로 가리키는 다음 묶음 — 켜졌는데 선택기가 없으면 실패. fp_break = 시험 손잡이(되살린 뒤 마지막 순위의 상태 하나를 일부러 바꿈 —
      weights | optim | rng | data | groups, 음성 대조).
    """

    def __init__(
        self,
        ck: dict[str, Any] | None,
        *,
        sharded: bool,
        rank: int = 0,
        world: int = 1,
        cuda: bool = False,
        init_model_dir: str | Path = "",
        attn: str = "sdpa",
        lora: dict[str, Any] | None = None,
        log: Callable[[str], None] = print,
    ) -> None:
        self.lora = lora
        self.ck = ck or {}
        self.on = ck is not None
        self.prefix = str(self.ck.get("log_prefix") or "학습")
        self.sharded, self.rank, self.world, self.cuda = sharded, rank, world, cuda
        self.init_model_dir = str(init_model_dir)
        self.attn = attn
        self.log = log
        self._ref: Any = None
        self.resumed_from_step: int | None = None
        self.states_saved: list[int] = []
        self.exported: list[int] = []
        #: 저장·내보내기 벽시계 초(출발 점검의 「실측 평가·저장 몫」 재료 — cpt.md §15.9 학습 계획)
        self.save_seconds: list[float] = []
        self.export_seconds: list[float] = []
        #: 〔tr-11〕 상태 지문 손잡이 · 엔진의 자료 선택기(다음 걸음 번호 → 다음 묶음) · 시험 손잡이 data 의 밀림(선택기가 읽음)
        self.fp: dict[str, Any] | None = self.ck.get("fingerprint") or None
        self.data_selector: Callable[[int], dict[str, Any]] | None = None
        self.data_shift = 0

    # ── 저장 ──
    def _save(self, root: Path, step: int, model: Any, opt: Any, progress: dict[str, Any]) -> Path:
        import torch  # noqa: PLC0415

        final = root / STEP_DIR.format(step)
        tmp = root / (TMP_PREFIX + final.name)
        if self.rank == 0:
            root.mkdir(parents=True, exist_ok=True)
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(final, ignore_errors=True)  # 같은 걸음의 옛 상태(서명이 달랐던 것)
            tmp.mkdir()
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415
            import torch.distributed.checkpoint as dcp  # noqa: PLC0415
            from torch.distributed.checkpoint.state_dict import get_state_dict  # noqa: PLC0415

            dist.barrier()
            msd, osd = get_state_dict(model, opt, options=self._sd_options())
            msd = self._trainable_only(msd)
            dcp.save(
                {"model": msd, "optim": osd},
                checkpoint_id=str(tmp),
                storage_writer=dcp_writer(tmp),
            )
            rng = rng_get(self.cuda)
            torch.save(rng, tmp / f"rng_rank{self.rank}.pt")
            if (
                self.fp
            ):  # 〔tr-11〕 저장한 바로 그 사전으로 — 상태가 다 써지기(progress.json) 전에 씀
                self._fp_write("saved", step, msd, osd, rng, progress, model, opt)
            dist.barrier()
        else:
            msd = self._model_state(model)
            torch.save(msd, tmp / "model.pt")
            osd = opt.state_dict()
            torch.save(osd, tmp / "optim.pt")
            rng = rng_get(self.cuda)
            torch.save(rng, tmp / "rng_rank0.pt")
            if self.fp:
                self._fp_write("saved", step, msd, osd, rng, progress, model, opt)
        if self.rank == 0:
            fsync_tree(tmp)
            write_progress(
                tmp, {**progress, "step": step, "sig": self.ck["sig"], "world": self.world}
            )
            os.replace(tmp, final)
            fsync_tree(root)
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415

            dist.barrier()
        return final

    def _load(self, d: Path, model: Any, opt: Any) -> None:
        import torch  # noqa: PLC0415

        skip_optim = bool(
            self.ck.get("skip_optim_resume")
        )  # 시험 손잡이(도구가 ck 칸으로 넘김 — 음성 대조)

        if self.sharded:
            import torch.distributed.checkpoint as dcp  # noqa: PLC0415
            from torch.distributed.checkpoint.state_dict import (  # noqa: PLC0415
                get_state_dict,
                set_state_dict,
            )

            msd, osd = get_state_dict(model, opt, options=self._sd_options())
            msd = self._trainable_only(msd)
            opts = self._sd_options(load=True)
            if skip_optim:  # 시험 손잡이 — 옵티마이저 상태를 불러오지 않음(음성 대조)
                from torch.distributed.checkpoint.state_dict import (  # noqa: PLC0415
                    set_model_state_dict,
                )

                st = {"model": msd}
                dcp.load(st, checkpoint_id=str(d))
                set_model_state_dict(model, st["model"], options=opts)
            else:
                st = {"model": msd, "optim": osd}
                dcp.load(st, checkpoint_id=str(d))
                set_state_dict(
                    model,
                    opt,
                    model_state_dict=st["model"],
                    optim_state_dict=st["optim"],
                    options=opts,
                )
        else:
            sd = torch.load(d / "model.pt", map_location="cpu", weights_only=True)
            if self.lora is None:
                model.load_state_dict(sd)
            else:  # 어댑터 A·B 만 — 열쇠 집합이 이 모델의 A·B 와 같아야 함(다른 대상 층·모양의 상태는 서명이 먼저 막지만 한 번 더)
                from . import lora as LR  # noqa: PLC0415

                want = set(LR.lora_names(model))
                if set(sd) != want:
                    raise RuntimeError(
                        f"재개 상태 {d.name} 의 어댑터 열쇠가 이 모델의 LoRA 와 다름(빠짐 {sorted(want - set(sd))[:2]} · 남음 {sorted(set(sd) - want)[:2]})"
                    )
                model.load_state_dict(sd, strict=False)
            if not skip_optim:
                opt.load_state_dict(
                    torch.load(d / "optim.pt", map_location="cpu", weights_only=True)
                )
        rng = d / f"rng_rank{self.rank}.pt"
        if not rng.is_file():
            raise RuntimeError(
                f"재개 상태 {d.name} 에 순위 {self.rank} 의 난수 상태가 없음(장 수가 다른 상태)"
            )
        rng_set(torch.load(rng, weights_only=False), self.cuda)

    def restore(self, model: Any, opt: Any) -> dict[str, Any]:
        """시작 자리 — ① 부분 산출 폴더의 같은 서명 마지막 상태(끊긴 run 을 이어 감) ② 이어 학습 상태(resume_from) ③ 처음(first_step).
        반환 {start, trace, step_seconds, labels_dropped}(①은 그때까지의 값, ②③은 빈 값)."""
        empty = {
            "start": self.ck.get("first_step", 1),
            "trace": [],
            "step_seconds": [],
            "labels_dropped": 0,
        }
        if not self.on:
            return empty
        root = Path(self.ck["resume_root"]) if self.ck.get("resume_root") else None
        hit = latest_state(root, self.ck["sig"]) if root is not None else None
        # 마지막 걸음의 상태는 stable(save_last) 과 경보 멈춤(save_now — 마지막 지점에서 울린 경보, 구현 회차 C5)만 씀 — 그 상태에서 이으면 학습할 걸음이 없음
        if hit is not None and hit[0] <= self.ck["last_step"]:
            step, d, prog = hit
            if prog.get("world") != self.world:
                raise RuntimeError(
                    f"부분 산출 재개 상태 {d} 의 장 수 {prog.get('world')} ≠ 이번 {self.world}"
                )
            self._load(d, model, opt)
            self.resumed_from_step = step
            self.log(f"{self.prefix}: 부분 산출 폴더의 재개 상태(걸음 {step})에서 이어 감")
            out = {
                "start": step + 1,
                "trace": prog.get("trace", []),
                "step_seconds": read_step_seconds(root, step),
                "labels_dropped": int(prog.get("labels_dropped", 0)),
            }
            self._after_load(step, out, model, opt)
            return out
        if self.ck.get("init_state"):
            d = Path(self.ck["init_state"])
            prog = read_progress(d)
            if prog.get("step") != self.ck["first_step"] - 1 or prog.get("world") != self.world:
                raise RuntimeError(
                    f"이어 받을 상태의 걸음 {prog.get('step')}·장 수 {prog.get('world')} ≠ 이번 run 의 {self.ck['first_step'] - 1}·{self.world}"
                )
            self._load(d, model, opt)
            self.log(f"{self.prefix}: 이어 학습 상태(걸음 {prog.get('step')})에서 감쇠 구간을 시작")
            # 앞 run(stable)의 trace 줄·뺀 경계 표지를 이어 받음 — 이은 산출의 trace 가 끊지 않은 pretrain 과 같은 1…T(같은 학습).
            # 걸음 시간은 이어 받지 않음(tr-5 — 완료 표지 밖 logs 라 이어 받을 상태 산출에 없음 · 이번 run 걸음 시간만)
            out = {
                "start": self.ck["first_step"],
                "trace": prog.get("trace", []),
                "step_seconds": [],
                "labels_dropped": int(prog.get("labels_dropped", 0)),
            }
            self._after_load(int(prog.get("step")), out, model, opt)
            return out
        return empty

    def after_step(
        self,
        s: int,
        model: Any,
        opt: Any,
        trace: list[dict[str, Any]],
        step_seconds: list[float],
        labels_dropped: int,
    ) -> None:
        """걸음 s 끝 — 평가 지점이면 내보내고, 재개 간격·마지막(save_last)이면 상태를 씀. 시험 손잡이면 상태를 쓴 뒤 죽음."""
        if not self.on:
            return
        ck = self.ck
        if s in set(ck.get("export_steps") or ()):
            t = time.monotonic()
            if self._export(s, model):
                self.export_seconds.append(round(time.monotonic() - t, 3))
        every = ck.get("resume_every")
        last = s == ck["last_step"]
        due = (every and s % every == 0 and not last) or (last and ck.get("save_last"))
        if due and ck.get("resume_root"):
            root = Path(ck["resume_root"])
            prog = {"trace": trace, "labels_dropped": labels_dropped}
            if self.rank == 0:
                write_step_seconds(root, s, step_seconds)
            t = time.monotonic()
            self._save(root, s, model, opt, prog)
            self.save_seconds.append(round(time.monotonic() - t, 3))
            self.states_saved.append(s)
            if self.rank == 0:
                prune(root, 2, protect={ck["last_step"]} if ck.get("save_last") else set())
            if ck.get("kill_after_state") == s:
                self._die()

    def save_now(
        self,
        s: int,
        model: Any,
        opt: Any,
        trace: list[dict[str, Any]],
        step_seconds: list[float],
        labels_dropped: int,
    ) -> None:
        """경보 멈춤(cpt.md §15.8 — 구현 회차 C5): 걸음 s 의 재개 상태를 (아직 안 썼으면) 씀 — 사람이 인정하고 같은 명령을 다시 돌리면 여기서 이어 감.
        모든 순위가 부름(분할 경로는 DCP 집합 연산). 재개 상태 자리가 없는 run(ck 없음)은 아무것도 하지 않음."""
        if not self.on or not self.ck.get("resume_root") or s in self.states_saved:
            return
        root = Path(self.ck["resume_root"])
        prog = {"trace": trace, "labels_dropped": labels_dropped}
        if self.rank == 0:
            write_step_seconds(root, s, step_seconds)
        t = time.monotonic()
        self._save(root, s, model, opt, prog)
        self.save_seconds.append(round(time.monotonic() - t, 3))
        self.states_saved.append(s)
        if self.rank == 0:
            prune(root, 2, protect={self.ck["last_step"]} if self.ck.get("save_last") else set())

    # ── 상태 지문(tr-11 — cpt.md §15.54 ①) ──
    def _fp_root(self) -> Path:
        fp = self.fp if isinstance(self.fp, dict) else {}
        if fp.get("dir"):
            return Path(fp["dir"])
        root = self.ck.get("resume_root") or (
            str(Path(self.ck["init_state"]).parent) if self.ck.get("init_state") else None
        )
        if not root:
            raise RuntimeError(
                "상태 지문 자리를 정하지 못함 — fingerprint.dir 도 재개 상태 뿌리도 없음"
            )
        return Path(root).parent / "logs" / STATE_FP_DIR

    def _param_names(self, model: Any, opt: Any) -> list[str] | None:
        """한 장 경로 옵티마이저 사전의 정수 색인 → 매개변수 이름(색인은 param_groups 의 매개변수를 차례로 센 것). 분할 사전은 이미 이름이라 None."""
        if self.sharded:
            return None
        by_id = {id(p): n for n, p in model.named_parameters()}
        return [
            by_id.get(id(p), f"#{i}")
            for i, p in enumerate(p for g in opt.param_groups for p in g["params"])
        ]

    def _data_pos(
        self, step: int, trace_len: int, labels_dropped: int
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """자료 위치 — (계산값 · 다음 묶음). 다음 묶음 = 엔진 선택기가 걸음 k+1 에 이 순위에 줄 묶음을 꺼내지 않고 들여다본 것(§15.54 ⑦-4)."""
        if self.data_selector is None:
            raise RuntimeError("상태 지문이 켜졌는데 엔진이 자료 선택기를 달지 않음(data_selector)")
        sel = self.data_selector(step + 1)
        pos = {
            "step": step,
            "sequences_consumed": step * int(sel["seqs_per_step"]),
            "order_sha256": sel["order_sha256"],
            "labels_dropped": int(labels_dropped),
            "trace_len": int(trace_len),
        }
        return pos, sel["next_batch"]

    def _fp_write(
        self,
        side: str,
        step: int,
        msd: dict[str, Any],
        osd: dict[str, Any],
        rng: dict[str, Any],
        progress: dict[str, Any],
        model: Any,
        opt: Any,
    ) -> Path:
        pos, nxt = self._data_pos(
            step, len(progress.get("trace") or []), int(progress.get("labels_dropped") or 0)
        )
        doc = state_fingerprint(
            msd, osd, rng, pos, data_next=nxt, param_names=self._param_names(model, opt)
        )
        doc.update({"side": side, "rank": self.rank, "world": self.world, "step": step})
        d = self._fp_root() / f"step_{step}" / side
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"rank{self.rank}.json"
        tmp = d / (f.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, sort_keys=True, ensure_ascii=False))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, f)
        return f

    def _after_load(self, step: int, out: dict[str, Any], model: Any, opt: Any) -> None:
        """되살린 직후(걸음 k+1 순전파 전) — 시험 손잡이 fp_break 를 적용하고(음성 대조) 지문을 씀. 지문이 꺼져 있으면 아무것도 하지 않음."""
        if not self.fp:
            return
        self._fp_break(model, opt)
        if self.sharded:
            from torch.distributed.checkpoint.state_dict import get_state_dict  # noqa: PLC0415

            msd, osd = get_state_dict(model, opt, options=self._sd_options())
            msd = self._trainable_only(msd)
        else:
            msd, osd = self._model_state(model), opt.state_dict()
        prog = {"trace": out["trace"], "labels_dropped": out["labels_dropped"]}
        self._fp_write("restored", step, msd, osd, rng_get(self.cuda), prog, model, opt)

    def _fp_break(self, model: Any, opt: Any) -> None:
        """시험 손잡이 fp_break(음성 대조 — 되살린 뒤 마지막 순위만 하나를 바꿈): weights = 학습 매개변수 한 원소 · optim = Adam exp_avg 한 원소 ·
        rng = torch CPU 난수 한 번 뽑음 · data = 자료 선택기가 다음 묶음을 한 시퀀스(기록) 밈 · groups = 매개변수 하나의 묶음 소속만 바꿈."""
        what = self.ck.get("fp_break")
        if not what or self.rank != self.world - 1:
            return
        import torch  # noqa: PLC0415

        def local(t: Any) -> Any:
            return t.to_local() if hasattr(t, "to_local") else t

        with torch.no_grad():
            if what == "weights":
                for _n, p in sorted(model.named_parameters(), key=lambda x: x[0]):
                    if p.requires_grad and local(p).numel():
                        local(p).view(-1)[0] += 1.0
                        return
            elif what == "optim":
                for g in opt.param_groups:
                    for p in g["params"]:
                        m = opt.state.get(p, {}).get("exp_avg")
                        if m is not None and local(m).numel():
                            local(m).view(-1)[0] += 1e-3
                            return
            elif what == "rng":
                torch.rand(1)
                return
            elif what == "data":
                self.data_shift = 1
                return
            elif what == "groups":
                ps = opt.param_groups[0]["params"]
                if len(opt.param_groups) >= 2 and ps:
                    opt.param_groups[1]["params"].append(ps.pop())
                    return
                if len(ps) >= 2:
                    moved = ps.pop()
                    hyper = {k: v for k, v in opt.param_groups[0].items() if k != "params"}
                    opt.add_param_group({"params": [moved], **hyper})
                    return
        raise RuntimeError(f"시험 손잡이 fp_break={what!r} 를 적용하지 못함")

    def _die(self) -> None:  # pragma: no cover — 시험 손잡이(프로세스가 죽음)
        self.log(f"{self.prefix}: 시험 손잡이 — 걸음 상태를 쓴 뒤 도구 프로세스를 죽임(SIGKILL)")
        if self.sharded:
            if self.rank == 0:
                os.kill(os.getppid(), signal.SIGKILL)
            time.sleep(60)  # 부모가 죽으면 PDEATHSIG 로 함께 죽음
        os.kill(os.getpid(), signal.SIGKILL)

    # ── 내보내기 ──
    def _export(self, s: int, model: Any) -> bool:
        """평가 지점 — export_root/<tokens_seen>/model/ 에 bf16 HF 가중치(이미 있으면 건너뜀 — 끊긴 run 이 앞서 낸 것). 반환 = 이번에 썼는지."""
        root = Path(self.ck["export_root"])
        name = str(s * self.ck["step_tokens"])
        final = root / name
        if final.is_dir() and (final / "model").is_dir():
            return False
        import torch  # noqa: PLC0415

        tmp = root / (TMP_PREFIX + name)
        if self.lora is not None:  # 병합 가중치 + adapter/(모든 순위가 모으기에 참여)
            if self.rank == 0:
                root.mkdir(parents=True, exist_ok=True)
                shutil.rmtree(tmp, ignore_errors=True)
            self.write_lora(model, tmp / "model", tmp / "adapter", barrier=False)
            if self.rank == 0:
                fsync_tree(tmp)
                os.replace(tmp, final)
        else:
            if self.sharded:
                from .fsdp import _full_bf16_state  # noqa: PLC0415

                full = _full_bf16_state(model, self.rank)  # 모든 순위가 참여
            else:
                full = {
                    k: v.detach().to(torch.bfloat16).cpu() for k, v in model.state_dict().items()
                }
            if self.rank == 0:
                ref = self.ref_model()
                ref.load_state_dict(full, strict=True)
                root.mkdir(parents=True, exist_ok=True)
                shutil.rmtree(tmp, ignore_errors=True)
                ref.save_pretrained(str(tmp / "model"), safe_serialization=True)
                fsync_tree(tmp)
                os.replace(tmp, final)
            del full
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415

            dist.barrier()
        self.exported.append(s)
        return True

    # ── LoRA(tr-4 — cpt.md §15.24 ⑤ · sft.md §6.2 ④) ──
    def _sd_options(self, *, load: bool = False) -> Any:
        """분할 상태 사전 선택 — LoRA 면 동결 매개변수(기반)를 빼고 어댑터·그 옵티마이저 상태만(None = 전체 학습 그대로).
        불러올 때는 strict 를 끔(받는 사전에 동결 기반 열쇠가 없는 것이 정상 — 어댑터 열쇠를 파일에서 모두 채우지 못하면 dcp.load 가 먼저 실패함)."""
        if self.lora is None:
            return None
        from torch.distributed.checkpoint.state_dict import StateDictOptions  # noqa: PLC0415

        return StateDictOptions(ignore_frozen_params=True, strict=not load)

    def _trainable_only(self, msd: dict[str, Any]) -> dict[str, Any]:
        """LoRA 분할 상태 사전에서 A·B 밖 열쇠를 뺌 — torch 의 ignore_frozen_params 는 named_parameters(묶인 가중치는 한 번)로 거르므로
        묶인 임베딩의 둘째 이름(lm_head.weight)이 동결인데도 남음(cpt C-lora 데이터 검증 지적). 전체 학습은 그대로."""
        if self.lora is None:
            return msd
        from . import lora as LR  # noqa: PLC0415

        return {k: v for k, v in msd.items() if LR.is_lora_key(k)}

    def _model_state(self, model: Any) -> dict[str, Any]:
        """한 장 재개 상태의 모델 몫 — 전체 학습은 state_dict 전체, LoRA 는 A·B 만."""
        if self.lora is None:
            return model.state_dict()
        from . import lora as LR  # noqa: PLC0415

        return LR.lora_state(model)

    def ref_model(self) -> Any:
        """init 에서 만든 bf16 모델(내보내기 틀 — 순위 0 이 한 번 만들어 재사용)."""
        if self._ref is None:
            import torch  # noqa: PLC0415
            import transformers  # noqa: PLC0415

            self._ref = transformers.AutoModelForCausalLM.from_pretrained(
                self.init_model_dir, dtype=torch.bfloat16, attn_implementation=self.attn
            )
            self._ref.config.dtype = "bfloat16"
        return self._ref

    def write_lora(
        self, model: Any, model_dir: Path, adapter_dir: Path, *, barrier: bool = True
    ) -> str | None:
        """LoRA 체크포인트 한 벌(final·지점): model_dir = 병합 가중치(fp32 로 셈해 bf16, init 틀에 실어 save_pretrained) · adapter_dir = 어댑터(PEFT 꼴).
        분할이면 모든 순위가 모으기에 참여하고 순위 0 만 씀. 반환 = 어댑터 파일 sha256(순위 0 — 그 밖 순위는 None)."""
        from . import lora as LR  # noqa: PLC0415
        from .determinism import share_mode  # noqa: PLC0415

        assert self.lora is not None
        spec = LR.spec_of(self.lora["spec"])
        mspec = spec
        if self.lora.get(
            "break_no_scale"
        ):  # 시험 손잡이 — 병합만 배율 1 로(어댑터 파일·설정은 그대로 — 병합 동일성·병합 검사 음성 대조)
            mspec = LR.LoraSpec(
                r=spec.r, alpha=float(spec.r), targets=spec.targets, dropout=spec.dropout
            )
        if self.sharded:
            merged = LR.gather_merged_state(model, mspec, self.rank)
            ad = LR.gather_lora_state(model, self.rank)
        else:
            merged = LR.merged_state_dict(model.state_dict(), mspec)
            ad = {k: v.detach().cpu() for k, v in LR.lora_state(model).items()}
        sha = None
        if self.rank == 0:
            ref = self.ref_model()
            ref.load_state_dict(merged, strict=True)
            ref.save_pretrained(str(model_dir), safe_serialization=True)
            share_mode(Path(model_dir))
            sha = LR.save_adapter(Path(adapter_dir), ad, spec, str(self.lora["base_ref"]))
            share_mode(Path(adapter_dir))
        del merged, ad
        if self.sharded and barrier:
            import torch.distributed as dist  # noqa: PLC0415

            dist.barrier()
        return sha

    def summary(self) -> dict[str, Any]:
        return {
            "restarted_at_step": self.resumed_from_step,
            "states_saved": self.states_saved,
            "exported_steps": self.exported,
            "save_seconds": self.save_seconds,
            "export_seconds": self.export_seconds,
        }
