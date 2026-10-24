#!/usr/bin/env bash
# extract-gpu 가상환경을 잠금 파일 그대로 다시 만든다(2026-10-23 설치 절차의 기록).
#  - 판본: containers/extract-gpu/{pyproject.toml,uv.lock,requirements.lock.txt} (exclude-newer 2026-10-12; mineru 4.0.12 = 사람 예외 D2-0216 ①)
#  - 파이썬: uv 관리 CPython 3.12.14(빌드 20260929)를 저장소 안 envs/_python 에
#  - 가상환경: envs/extract-gpu (git 무시 자리) — 저장소 메인 환경(uv.lock)은 건드리지 않음
#  - 설치 뒤 GPU 빌드 확인(조용히 CPU 로 떨어지면 실패로 끝냄)
# 네트워크가 필요한 단계: 이 스크립트와 download_weights.py 뿐.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
export UV_PYTHON_INSTALL_DIR="$REPO/envs/_python"
export UV_PROJECT_ENVIRONMENT="$REPO/envs/extract-gpu"
uv python install --no-bin 3.12.14  # 홈(~/.local/bin)에 실행 파일 링크를 만들지 않음
uv sync --project "$REPO/containers/extract-gpu" --frozen --no-install-project
"$REPO/envs/extract-gpu/bin/python" -I - <<'PY'
import sys, torch, importlib.metadata as m
ok = torch.cuda.is_available() and torch.version.cuda is not None
print("torch", torch.__version__, "cuda", torch.version.cuda, "available", torch.cuda.is_available(),
      [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
for p in ("mineru", "docvortex", "mineru-vl-utils", "vllm", "transformers"):
    print(p, m.version(p))
want = {"mineru": "4.0.12", "docvortex": "0.5.16", "mineru-vl-utils": "2.0.5", "vllm": "0.28.0", "torch": "2.13.0+cu130"}
bad = [k for k, v in want.items() if (torch.__version__ if k == "torch" else m.version(k)) != v]
if bad or not ok:
    sys.exit(f"FAIL: version mismatch {bad} or CUDA unavailable (CPU fallback)")
print("OK")
PY
