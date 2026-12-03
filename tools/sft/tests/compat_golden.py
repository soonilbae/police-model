# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 명령 줄 출력(시험 구동기)
# 고치기 전·뒤 소스의 같은 fixture 골든 대조(sft.md §42.28 ⑥ — [compat].commands 에 train-keep 을 더할 증거). 시험 파일이 아님(pytest 가 모으지 않음).
# 쓰는 법: workspace 파이썬으로 python compat_golden.py <저장소 뿌리(그 뿌리의 sft 소스로 돌림)> <작업 폴더> <결과 json> — 기준 사본(git archive)과 작업 사본을
#   각각 돌려 결과 json 의 content_id·파일 sha256 을 대조한다(T3-S 증거: tool.toml [compat] 주석).
# fixture = 작은 무작위 Qwen3 · 지시 출발(probe 필수) · LoRA · CPU 한 장 · train / train-keep(save_epoch 1) / preflight.
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

root, work, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
sys.path.insert(0, str(root / "tools" / "sft" / "tests"))
import sft_fx as FX  # noqa: E402

assert FX.have_assets(), "train-hf·Qwen3 캐시 없음"
work.mkdir(parents=True, exist_ok=True)
FX.make_tiny_model(work / "m0", seed=0, gen_config=None)
lines = FX.probe_lines()
refs = FX.model_refs(work / "m0", lines, work / "refs")
out = work / "out"
out.mkdir()
recs = FX.make_records(out, FX.default_records(40))
init = FX.make_ckpt(
    out,
    name="inst-init",
    model_src=work / "m0",
    tok_src=FX.INSTRUCT_SNAP,
    declaration=FX.INSTRUCT_DECL,
    gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
    params_n=2_500_000,
)
pr = FX.make_probe(out, init, refs, lines)
LORA = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}
common = {"probe": FX.ref(out, pr), "training_method": "lora", "lora": LORA, "lr": 1e-2}


def cid(d: Path) -> str:
    return json.loads((d / "manifest.json").read_text())["content_id"]


def files(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def art(name: str) -> Path:
    ds = sorted((out / "sft" / name).glob("[0-9a-f]*"))
    assert len(ds) == 1, ds
    return ds[0]


res: dict = {"inputs": {"records": cid(recs), "init": cid(init), "probe": cid(pr)}}
runs = [
    ("train", {"final": "t-final", "trace": "t-trace"}, {}),
    (
        "train-keep",
        {"final": "k-final", "trace": "k-trace", "epoch_point": "k-ep"},
        {"save_epoch": 1},
    ),
    ("preflight", {"report": "pf"}, {"gpu_peak_tflops": 100.0, "epochs": 1}),
]
for cmd, names, over in runs:
    b = FX.bundle(out, recs, init, None, names=names, **common, **over)
    r = FX.run_cli(out, work / f"run-{cmd}", b, cmd=cmd)
    assert r.returncode == 0, (cmd, r.stderr[-4000:])
    res[cmd] = {
        role: {"content_id": cid(art(n)), "files": files(art(n))} for role, n in names.items()
    }
dst.write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
print(json.dumps({c: {r: v["content_id"] for r, v in res[c].items()} for c, *_ in runs}, indent=1))
