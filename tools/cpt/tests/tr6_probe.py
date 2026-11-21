# SPDX-License-Identifier: Apache-2.0
"""공용 엔진 tr-6 시험 보조(train-hf 인터프리터로 — torch 가 필요한 대조). `python tr6_probe.py <명령> <작업 폴더> [<사본 패키지>]` → 결과 JSON 을 표준 출력에.
사본 패키지 = `pmodel_cpt`(기본) 또는 `pmodel_sft` — 그 도구의 `_vendor.pmodel_train` 을 씀.

  merged <작업 폴더>     lora.merged_problems 가 대상 층 전부를 다시 세는지(D2-0621 ①): 깨끗한 병합본 = 문제 없음 · 대상 층 하나씩 오염 → 그 층 하나만
                         이름으로 잡힘(표본 층 셋 밖 층 포함) · 여러 층 오염 → 앞 MERGED_REPORT_MAX 줄 + 「그 밖」 한 줄 · 층이 빠진 병합본.
  dcp <작업 폴더>        분할 재개 상태(FSDP2 · gloo 1 순위)를 같은 학습에서 두 뿌리에 저장 → 상태 디렉터리 전 파일 바이트 같음 · `.metadata` 에
                         뿌리 경로 글자 없음 · storage_meta 없음 · 다시 불러온 가중치·옵티마이저 상태 같음(D2-0621 ②). 음성 대조: torch 기본 쓰개로 두 번
                         저장하면 `.metadata` 가 다름(이 대조가 무엇을 재는지).
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
from pathlib import Path


def _lr(pkg: str):
    return importlib.import_module(f"{pkg}._vendor.pmodel_train.lora")


def _targets() -> list[tuple[str, int, int]]:
    """두 디코더 층 × 일곱 잎(out, in) — 대상 14."""
    leaves = {
        "q_proj": (16, 16),
        "k_proj": (8, 16),
        "v_proj": (8, 16),
        "o_proj": (16, 16),
        "gate_proj": (24, 16),
        "up_proj": (24, 16),
        "down_proj": (16, 24),
    }
    out = []
    for li in range(2):
        for leaf, (o, i) in leaves.items():
            grp = "self_attn" if leaf in ("q_proj", "k_proj", "v_proj", "o_proj") else "mlp"
            out.append((f"model.layers.{li}.{grp}.{leaf}", o, i))
    return out


def merged(work: str, pkg: str) -> dict:
    import torch  # noqa: PLC0415
    from safetensors.torch import save_file  # noqa: PLC0415

    LR = _lr(pkg)  # noqa: N806
    w = Path(work)
    spec = LR.LoraSpec(r=4, alpha=8.0, targets="all_linear", dropout=0.0)
    g = torch.Generator().manual_seed(3)
    base, ad, mg = {}, {}, {}
    for mod, o, i in _targets():
        W = torch.randn(o, i, generator=g).to(torch.bfloat16)  # noqa: N806
        A = (torch.randn(spec.r, i, generator=g) * 0.3).to(torch.bfloat16)  # noqa: N806
        B = (torch.randn(o, spec.r, generator=g) * 0.3).to(torch.bfloat16)  # noqa: N806
        base[mod + ".weight"] = W
        ad[LR.PEFT_PREFIX + mod + LR.A_SUFFIX] = A
        ad[LR.PEFT_PREFIX + mod + LR.B_SUFFIX] = B
        mg[mod + ".weight"] = LR.merge_weight(W, A, B, spec.scale)
    base["model.embed_tokens.weight"] = torch.zeros(4, 16, dtype=torch.bfloat16)
    mg["model.embed_tokens.weight"] = base["model.embed_tokens.weight"]
    for name, sd in (("base", base), ("adapter", ad)):
        (w / name).mkdir(parents=True, exist_ok=True)
        save_file(
            sd,
            str(
                w
                / name
                / ("adapter_model.safetensors" if name == "adapter" else "model.safetensors")
            ),
        )

    def write_model(name: str, sd: dict) -> Path:
        d = w / name
        d.mkdir(parents=True, exist_ok=True)
        save_file({k: v.contiguous() for k, v in sd.items()}, str(d / "model.safetensors"))
        return d

    def probs(d: Path) -> list[str]:
        return LR.merged_problems(d, w / "base", w / "adapter", spec, check="m")

    res: dict = {"targets": len(_targets()), "clean": probs(write_model("clean", mg))}
    names = sorted(m for m, _o, _i in _targets())
    old_sample = {
        names[k] for k in sorted({0, len(names) // 2, len(names) - 1})
    }  # tr-5 표본 층 셋(이름순 첫·가운데·끝)
    one = {}
    for mod in names:
        bad = dict(mg)
        bad[mod + ".weight"] = (mg[mod + ".weight"].to(torch.float32) + 0.25).to(torch.bfloat16)
        p = probs(write_model(f"bad-{mod}", bad))
        one[mod] = {
            "n": len(p),
            "named": len(p) == 1 and f"{mod}.weight " in p[0],
            "in_old_sample": mod in old_sample,
        }
    res["one"] = one
    many = dict(mg)
    for mod in names[:7]:
        many[mod + ".weight"] = (mg[mod + ".weight"].to(torch.float32) - 0.25).to(torch.bfloat16)
    res["many"] = probs(write_model("many", many))
    gone = {k: v for k, v in mg.items() if k != names[5] + ".weight"}
    res["missing"] = probs(write_model("missing", gone))
    res["report_max"] = getattr(LR, "MERGED_REPORT_MAX", None)  # tr-5 사본(음성 대조)에는 없음
    return res


def _tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def dcp(work: str, pkg: str) -> dict:
    import pickle  # noqa: PLC0415

    import torch  # noqa: PLC0415
    import torch.distributed as dist  # noqa: PLC0415
    import torch.distributed.checkpoint as tdcp  # noqa: PLC0415
    from torch.distributed.fsdp import fully_shard  # noqa: PLC0415

    ST = importlib.import_module(f"{pkg}._vendor.pmodel_train.state")  # noqa: N806
    w = Path(work)
    os.environ.setdefault("MASTER_ADDR", "127.0.0.1")
    dist.init_process_group("gloo", init_method=f"file://{w / 'pg'}", rank=0, world_size=1)

    def build():
        torch.manual_seed(0)
        m = torch.nn.Sequential(torch.nn.Linear(8, 16), torch.nn.Linear(16, 4))
        for layer in m:
            fully_shard(layer)
        fully_shard(m)
        return m, torch.optim.AdamW(m.parameters(), lr=1e-2)

    m, opt = build()
    m(torch.ones(2, 8)).sum().backward()
    opt.step()
    ck = {"sig": "s"}
    roots = [
        w / "tr6-root-alpha" / "state",
        w / "tr6-root-beta" / "state",
    ]  # 경로 조각 이름 — pickle 은 경로를 조각별 글로 담음
    dirs = [
        ST.Checkpointer(ck, sharded=True, log=lambda s: None)._save(r, 3, m, opt, {"x": 1})
        for r in roots
    ]
    ta, tb = _tree(dirs[0]), _tree(dirs[1])
    meta_bytes = (dirs[0] / ".metadata").read_bytes()
    md = pickle.loads(meta_bytes)  # noqa: S301 — 이 시험이 방금 쓴 파일
    res = {
        "files": sorted(ta),
        "same": ta == tb,
        "diff": sorted(k for k in ta if ta[k] != tb.get(k)),
        "path_in_meta": any(
            x in meta_bytes for x in (b"tr6-root-alpha", b"tr6-root-beta", w.name.encode())
        ),
        "storage_meta": repr(getattr(md, "storage_meta", "칸 없음")),
    }
    m2, opt2 = build()  # 다른 값에서 출발해 불러온 뒤 같아지는지
    with torch.no_grad():
        for p in m2.parameters():
            p.add_(1.0)
    ST.Checkpointer(ck, sharded=True, log=lambda s: None)._load(dirs[1], m2, opt2)
    from torch.distributed.checkpoint.state_dict import get_state_dict  # noqa: PLC0415

    a, oa = get_state_dict(m, opt)
    b, ob = get_state_dict(m2, opt2)
    full = lambda t: t.full_tensor() if hasattr(t, "full_tensor") else t  # noqa: E731
    res["load_model_equal"] = all(torch.equal(full(a[k]), full(b[k])) for k in a)
    res["load_optim_equal"] = all(
        torch.equal(full(oa["state"][k][s]), full(ob["state"][k][s]))
        for k in oa["state"]
        for s in oa["state"][k]
    )
    # 음성 대조 — torch 기본 쓰개(checkpoint_id 만)로 같은 상태를 두 번
    neg = []
    for tag in ("tr6-neg-alpha", "tr6-neg-beta"):
        d = w / tag
        msd, osd = get_state_dict(m, opt)
        tdcp.save({"model": msd, "optim": osd}, checkpoint_id=str(d))
        neg.append((d / ".metadata").read_bytes())
    res["neg_meta_same"] = neg[0] == neg[1]
    res["neg_path_in_meta"] = b"tr6-neg-alpha" in neg[0]
    dist.destroy_process_group()
    return res


if __name__ == "__main__":
    cmd, work = sys.argv[1], sys.argv[2]
    pkg = sys.argv[3] if len(sys.argv) > 3 else "pmodel_cpt"
    out = {"merged": merged, "dcp": dcp}[cmd](work, pkg)
    print(json.dumps(out, ensure_ascii=False))  # noqa: T201 — 결과 전달 통로
