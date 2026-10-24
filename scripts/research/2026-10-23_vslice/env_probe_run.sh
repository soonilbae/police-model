#!/usr/bin/env bash
# train-hf 환경 실측 구동: 같은 시드 두 번(A·B) + 다른 시드 한 번(C, 음성 대조) → 해시 비교.
# 오프라인·GPU 0 한 장. 산출: work/research/2026-10-23_vslice_env/<tag>/
set -euo pipefail
ROOT=/DATA/police-model
PY=$ROOT/envs/train-hf/bin/python
OUT=$ROOT/work/research/2026-10-23_vslice_env/${1:-probe}
DATA=$ROOT/work/research/2026-10-23_vslice_env/sample_admrul_300.jsonl
SNAP="$HOME/.cache/huggingface/hub/models--Qwen--Qwen3.5-9B/snapshots/*"
shift || true
export CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_DATASETS_OFFLINE=1 UV_OFFLINE=1 WANDB_MODE=offline
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONHASHSEED=0
mkdir -p "$OUT"
cd /tmp
for run in A:1234 B:1234 C:999; do
  tag=${run%%:*}; seed=${run##*:}
  "$PY" -I $ROOT/scripts/research/2026-10-23_vslice/env_probe_train.py --out "$OUT/run_$tag" \
     --tok-snapshot "$SNAP" --data "$DATA" --seed "$seed" "$@" > "$OUT/run_$tag.log" 2>&1 || { echo "run $tag rc=$?"; tail -30 "$OUT/run_$tag.log"; exit 1; }
done
"$PY" -I - "$OUT" <<'PYEOF'
import json, sys, pathlib
o = pathlib.Path(sys.argv[1]); r = {t: json.loads((o / f"run_{t}" / "result.json").read_text()) for t in "ABC"}
cmp = {"A_vs_B_losses_equal": r["A"]["train"]["losses"] == r["B"]["train"]["losses"],
       "A_vs_B_ckpt_equal": r["A"]["ckpt"]["model.safetensors"] == r["B"]["ckpt"]["model.safetensors"],
       "A_vs_B_init_equal": r["A"]["model"]["init_param_sha256"] == r["B"]["model"]["init_param_sha256"],
       "A_vs_C_ckpt_differs(neg control)": r["A"]["ckpt"]["model.safetensors"] != r["C"]["ckpt"]["model.safetensors"],
       "A_vs_C_losses_differ(neg control)": r["A"]["train"]["losses"] != r["C"]["train"]["losses"],
       "A_vs_B_loglik_equal": r["A"]["loglik"] == r["B"]["loglik"],
       "model_safetensors_sha256": {t: r[t]["ckpt"]["model.safetensors"] for t in "ABC"}}
(o / "compare.json").write_text(json.dumps(cmp, ensure_ascii=False, indent=1)); print(json.dumps(cmp, ensure_ascii=False, indent=1))
PYEOF
