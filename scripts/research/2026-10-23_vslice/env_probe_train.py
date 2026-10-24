"""train-hf 환경 실현 가능성 실측(세로 한 줄, 게시판 27번) — 연구 스크립트, 제품 코드 아님.

GPU 한 장에서: CUDA 확인 → 로컬 HF 캐시의 토크나이저 파일만 복사해 로드(가중치 파일은 열지 않음)
→ 그 vocab 으로 무작위 초기화 tiny causal LM → 고정 데이터로 N step 학습 → 저장 → 다시 읽어 로그우도.
결정성 조건은 아래 상단에서 torch import 전에 건다. 결과는 <out>/result.json.
"""
from __future__ import annotations

import os

# 결정성: cuBLAS 작업 공간 고정은 torch import 전에 걸어야 한다.
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

import argparse
import glob
import hashlib
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch

TOKENIZER_FILES = ["tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt", "chat_template.jinja"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tok-snapshot", required=True, help="HF 스냅샷 디렉터리(토크나이저 파일만 복사)")
    ap.add_argument("--data", required=True, help="text 필드가 있는 jsonl")
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--steps", type=int, default=50)
    ap.add_argument("--seq", type=int, default=512)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--layers", type=int, default=4)
    ap.add_argument("--hidden", type=int, default=512)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--attn", default="sdpa", choices=["sdpa", "eager"])
    ap.add_argument("--deterministic", type=int, default=1)
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    res: dict = {"args": vars(a), "env": {k: os.environ.get(k) for k in
                 ["CUDA_VISIBLE_DEVICES", "CUBLAS_WORKSPACE_CONFIG", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "UV_OFFLINE"]}}

    import transformers
    import tokenizers
    res["versions"] = {"python": sys.version.split()[0], "torch": torch.__version__, "torch_cuda": torch.version.cuda,
                       "transformers": transformers.__version__, "tokenizers": tokenizers.__version__}

    # ① CUDA
    res["cuda_available"] = torch.cuda.is_available()
    if not res["cuda_available"]:
        (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        return 2
    dev = torch.device("cuda:0")
    res["gpu"] = torch.cuda.get_device_name(0)

    # 결정성 조건
    random.seed(a.seed); np.random.seed(a.seed); torch.manual_seed(a.seed); torch.cuda.manual_seed_all(a.seed)
    if a.deterministic:
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    res["determinism"] = {"use_deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
                          "cudnn.deterministic": torch.backends.cudnn.deterministic,
                          "cudnn.benchmark": torch.backends.cudnn.benchmark,
                          "tf32_matmul": torch.backends.cuda.matmul.allow_tf32}

    # ② 토크나이저: 스냅샷에서 토크나이저 파일만 복사(가중치·config.json 은 열지 않음)
    snaps = sorted(glob.glob(a.tok_snapshot))
    snap = Path(snaps[0])
    tokdir = out / "tokenizer"
    tokdir.mkdir()
    copied = {}
    for name in TOKENIZER_FILES:
        src = snap / name
        if src.exists():
            shutil.copyfile(src, tokdir / name)
            copied[name] = sha256(tokdir / name)
    res["tokenizer_files"] = copied
    from transformers import AutoTokenizer
    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(str(tokdir))
    res["tokenizer"] = {"class": type(tok).__name__, "len": len(tok), "vocab_size_attr": tok.vocab_size,
                        "eos": tok.eos_token, "eos_id": tok.eos_token_id, "load_s": round(time.time() - t0, 3),
                        "sample_ids": tok("경찰관 직무집행법 제3조")["input_ids"]}

    # 데이터: 고정 순서, eos 로 이어 붙여 seq 단위로 자른다
    need = a.steps * a.batch * a.seq + 1
    ids: list[int] = []
    with open(a.data, encoding="utf-8") as f:
        for line in f:
            ids.extend(tok(json.loads(line)["text"])["input_ids"]); ids.append(tok.eos_token_id)
            if len(ids) >= need:
                break
    res["data"] = {"tokens_used": need, "tokens_available": len(ids), "enough": len(ids) >= need}
    if len(ids) < need:
        (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        return 3
    data = torch.tensor(ids[: a.steps * a.batch * a.seq], dtype=torch.long).view(a.steps, a.batch, a.seq)
    res["data"]["sha256"] = hashlib.sha256(data.numpy().tobytes()).hexdigest()

    # ③ 무작위 초기화 tiny Qwen3(dense) — vocab 은 토크나이저 길이를 64 배수로 올림
    from transformers import AutoModelForCausalLM, Qwen3Config
    vocab = int(math.ceil(len(tok) / 64) * 64)
    heads = a.hidden // 64
    cfg = Qwen3Config(vocab_size=vocab, hidden_size=a.hidden, intermediate_size=a.hidden * 11 // 4,
                      num_hidden_layers=a.layers, num_attention_heads=heads, num_key_value_heads=max(1, heads // 2),
                      head_dim=64, max_position_embeddings=a.seq, tie_word_embeddings=True,
                      bos_token_id=None, eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)
    torch.manual_seed(a.seed)
    model = AutoModelForCausalLM.from_config(cfg, attn_implementation=a.attn, dtype=torch.float32).to(dev)
    nparam = sum(p.numel() for p in model.parameters())
    init_hash = hashlib.sha256(b"".join(p.detach().cpu().numpy().tobytes() for p in model.parameters())).hexdigest()
    res["model"] = {"arch": "Qwen3ForCausalLM(random init)", "vocab": vocab, "params": nparam,
                    "params_non_embedding": nparam - vocab * a.hidden, "init_param_sha256": init_hash,
                    "attn_implementation": a.attn}

    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, betas=(0.9, 0.95), weight_decay=0.1)
    warm = max(1, a.steps // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warm))
    model.train()
    torch.cuda.reset_peak_memory_stats()
    losses: list[float] = []
    torch.cuda.synchronize(); t_start = time.time(); t_after1 = None
    for step in range(a.steps):
        x = data[step].to(dev)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            loss = model(input_ids=x, labels=x).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step(); opt.zero_grad(set_to_none=True)
        losses.append(float(loss.detach()))
        if step == 0:
            torch.cuda.synchronize(); t_after1 = time.time()
    torch.cuda.synchronize(); t_end = time.time()
    res["train"] = {"steps": a.steps, "loss_first": losses[0], "loss_last": losses[-1],
                    "loss_min": min(losses), "loss_decreased": losses[-1] < losses[0],
                    "losses": losses, "losses_sha256": hashlib.sha256(json.dumps(losses).encode()).hexdigest(),
                    "wall_s": round(t_end - t_start, 3),
                    "steps_per_s_excl_first": round((a.steps - 1) / (t_end - t_after1), 3),
                    "tokens_per_s_excl_first": round((a.steps - 1) * a.batch * a.seq / (t_end - t_after1), 1),
                    "max_mem_allocated_MiB": round(torch.cuda.max_memory_allocated() / 2**20, 1),
                    "max_mem_reserved_MiB": round(torch.cuda.max_memory_reserved() / 2**20, 1)}

    # 저장
    ck = out / "ckpt"
    model.save_pretrained(str(ck), safe_serialization=True)
    tok.save_pretrained(str(ck))
    res["ckpt"] = {p.name: sha256(p) for p in sorted(ck.iterdir()) if p.is_file()}

    # ⑤ 다시 읽어 로그우도(다지선다 선택지 우도 채점 꼴)
    probe = torch.tensor([data[0, 0, :64].tolist()], device=dev)
    model.eval()
    with torch.no_grad():
        ref_logits = model(input_ids=probe).logits.float().cpu()
    del model, opt; torch.cuda.empty_cache()
    m2 = AutoModelForCausalLM.from_pretrained(str(ck), dtype=torch.float32, attn_implementation=a.attn).to(dev).eval()
    with torch.no_grad():
        re_logits = m2(input_ids=probe).logits.float().cpu()
    res["reload"] = {"logits_bitwise_equal": bool(torch.equal(ref_logits, re_logits)),
                     "logits_max_abs_diff": float((ref_logits - re_logits).abs().max())}

    def cont_logprob(prompt: str, cont: str) -> tuple[float, int]:
        p_ids = tok(prompt)["input_ids"]; c_ids = tok(cont)["input_ids"]
        x = torch.tensor([p_ids + c_ids], device=dev)
        with torch.no_grad():
            lp = torch.log_softmax(m2(input_ids=x).logits.float(), dim=-1)[0]
        tgt = x[0, len(p_ids):]
        return float(lp[len(p_ids) - 1: -1].gather(-1, tgt[:, None]).sum()), len(c_ids)

    q = "다음 중 경찰관 직무집행법의 목적에 해당하는 것은?\n정답:"
    choices = [" 국민의 자유와 권리 보호", " 세금의 징수", " 도로의 건설", " 선거의 관리"]
    scored = []
    for c in choices:
        s, n = cont_logprob(q, c)
        scored.append({"choice": c, "logprob_sum": s, "n_tokens": n, "logprob_mean": s / n})
    sent = "이 훈령은 국가공무원 파견정원의 동결과 감축관리에 관한 사항을 규정한다."
    s_lp, s_n = cont_logprob(tok.eos_token, sent)
    res["loglik"] = {"mc_choices": scored, "mc_pred_by_sum": int(np.argmax([d["logprob_sum"] for d in scored])),
                     "sentence": {"text": sent, "logprob_sum": s_lp, "n_tokens": s_n, "ppl": math.exp(-s_lp / s_n)},
                     "all_finite": all(math.isfinite(d["logprob_sum"]) for d in scored) and math.isfinite(s_lp)}
    del m2; torch.cuda.empty_cache()
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps({k: res[k] for k in ["cuda_available", "train", "reload", "loglik"]}, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
