#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# GPU 단계 환경(train-hf) 준비 — docs/design/vertical-slice.md §A2.1 ①②④(D2-0194 ①). ckpt·cpt·eval(tiny_init·tiny_baseline·tiny_cpt·tiny_track)을 돌릴 기계에서 한 번.
#  1. 파이썬 3.12.14(containers/train-hf/pyproject.toml 의 requires-python)를 저장소 안 envs/_python 에
#  2. envs/train-hf 를 containers/train-hf/uv.lock 그대로(오프라인 — uv 캐시에 있는 휠만)
#  3. 확인: torch·transformers·tokenizers·safetensors·zstandard import, 판이 lock 과 같음, GPU 가 보임
# 네트워크를 쓰지 않는다(UV_OFFLINE=1). 캐시에 없는 휠이 있으면 환경을 건드리지 않고 그 목록과 「사람 승인 필요」를 알리고 멈춘다.
# 끝 코드: 0 준비됨 · 3 파이썬 3.12 없음 · 4 캐시에 없는 휠(내려받기 승인 필요) · 5 동기화 실패 · 6 확인 실패
# 쓰는 법(저장소 루트에서): bash scripts/setup/train_hf_env.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PROJ="$REPO/containers/train-hf"
ENV="$REPO/envs/train-hf"
PYVER="$(sed -n 's/^requires-python = "==\([0-9.]*\)"/\1/p' "$PROJ/pyproject.toml")"
export UV_OFFLINE=1 UV_PYTHON_INSTALL_DIR="$REPO/envs/_python" UV_PROJECT_ENVIRONMENT="$ENV"

echo "[1/3] 파이썬 $PYVER (envs/_python)"
if ! PY="$(uv python find "$PYVER" 2>/dev/null)"; then
  if ! uv python install --no-bin "$PYVER" >/dev/null 2>&1 || ! PY="$(uv python find "$PYVER" 2>/dev/null)"; then
    echo "실패: 파이썬 $PYVER 이 이 기계(uv 관리 파이썬·캐시)에 없습니다. 네트워크를 쓰지 않으므로 받지 않았습니다." >&2
    echo "  다음: 네트워크가 되는 단계에서 'UV_PYTHON_INSTALL_DIR=envs/_python uv python install --no-bin $PYVER' 를 한 번 돌린 뒤 이 스크립트를 다시 돌립니다(사람 승인 필요)." >&2
    exit 3
  fi
fi
echo "  $PY"
export UV_PYTHON="$PY"

echo "[2/3] envs/train-hf ← containers/train-hf/uv.lock (오프라인)"
PLAN="$(uv sync --project "$PROJ" --frozen --no-install-project --dry-run 2>&1)" || { echo "$PLAN" >&2; echo "실패: 동기화 계획을 세우지 못했습니다." >&2; exit 5; }
NEED="$(printf '%s\n' "$PLAN" | sed -n 's/^Would download \([0-9]*\) package.*/\1/p')"
if [ -n "$NEED" ] && [ "$NEED" -gt 0 ]; then
  echo "멈춤: 이 기계 uv 캐시에 없는 휠이 ${NEED}개 있어 오프라인으로 환경을 만들 수 없습니다(환경은 건드리지 않았습니다)." >&2
  printf '%s\n' "$PLAN" | sed -n 's/^ + /  설치 대기: /p' >&2
  echo "  이 휠은 파이썬 $PYVER 용이어야 합니다(다른 판의 휠은 쓰지 못함). 내려받기는 사람 승인 사항입니다 — 승인 뒤 네트워크가 되는 단계에서" >&2
  echo "  'UV_PROJECT_ENVIRONMENT=envs/train-hf UV_PYTHON=$PY uv sync --project containers/train-hf --frozen --no-install-project' 를 한 번 돌리고 이 스크립트를 다시 돌립니다." >&2
  exit 4
fi
uv sync --project "$PROJ" --frozen --no-install-project || { echo "실패: 동기화(uv sync)가 끝나지 않았습니다." >&2; exit 5; }

echo "[3/3] 확인"
"$ENV/bin/python" -I - "$PROJ/uv.lock" <<'PY' || exit 6
import importlib.metadata as m, sys, tomllib
lock = {p["name"]: p["version"] for p in tomllib.loads(open(sys.argv[1], encoding="utf-8").read())["package"]}
need = ["torch", "transformers", "tokenizers", "safetensors", "accelerate", "huggingface-hub", "zstandard"]
bad = []
for d in need:
    try:
        v = m.version(d)
    except m.PackageNotFoundError:
        bad.append(f"{d} 없음")
        continue
    if v.split("+")[0] != lock.get(d):
        bad.append(f"{d} {v} ≠ lock {lock.get(d)}")
import torch, transformers, tokenizers, safetensors, zstandard  # noqa: E401,F401 — §A2.1 ④ 의 확인 명령과 같은 import
cuda = torch.cuda.is_available()
print("  torch", torch.__version__, "cuda", torch.version.cuda, "GPU 보임", cuda, [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
if bad or not cuda:
    sys.exit("실패: " + "; ".join(bad + ([] if cuda else ["GPU 가 보이지 않음(CUDA_VISIBLE_DEVICES·드라이버 확인)"])))
print("준비됨 — 다음: pmodel.toml 에 [images.\"pmodel/train-hf\"] 와 python = \"envs/train-hf/bin/python\" 두 줄을 켜고 `pmodel run tiny_init --precheck-only`")
PY
