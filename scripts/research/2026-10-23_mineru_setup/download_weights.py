"""MinerU 가중치를 커밋 해시로 고정해 저장소 안 git 무시 자리(models/mineru/)에 받고 sha256 목록을 남긴다.

실행(네트워크 필요 — 이 단계만):
  envs/extract-gpu/bin/python -I scripts/research/2026-10-23_mineru_setup/download_weights.py
출력:
  models/mineru/<repo name>/...                       (가중치, 커밋 대상 아님)
  containers/extract-gpu/mineru-weights.lock.json     (커밋 대상: 저장소·커밋·파일 sha256·크기·라이선스 표기)
재실행하면 이미 받은 파일은 다시 받지 않고 해시만 다시 잰다. --verify 는 내려받지 않고 lock 과 대조만 한다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
MODELS_DIR = REPO_ROOT / "models" / "mineru"
LOCK = REPO_ROOT / "containers" / "extract-gpu" / "mineru-weights.lock.json"

# 판본 고정: 2026-10-09 이전(공개 2주 경과) 커밋. 이름은 MinerU 4.0.11 registry 의 local_name 과 같아야 한다.
REPOS = [
    {
        "name": "MinerU-4_models_torch",
        "repo_id": "opendatalab/MinerU-4_models_torch",
        "revision": "2b3afb86f4d23fa623f6b2f4b2279ed4ef93a89d",  # 2026-09-10
        "used_by": "basic·standard 등급 소형 모델(레이아웃·수식·OCR det/rec·직인 det·표)",
        # MinerU 의 required_paths 방식: 디렉터리 경로에는 .mineru_complete 표식이 있어야 local 로 인정된다.
        "marker_dirs": ["Layout/PP-DocLayoutV2", "OCR/paddleocr"],
    },
    {
        "name": "MinerU2.5-Pro-2605-1.2B",
        "repo_id": "opendatalab/MinerU2.5-Pro-2605-1.2B",
        "revision": "08aaea840498d49ce16247b6263196cf02814885",  # 2026-10-08
        "used_by": "standard 등급 VLM(vLLM 로 실행)",
        "marker_dirs": [""],  # full 방식: 저장소 뿌리에 표식
    },
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def file_list(root: Path) -> list[dict]:
    out = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or rel.startswith(".cache/") or p.name == ".mineru_complete":
            continue
        out.append({"path": rel, "size": p.stat().st_size, "sha256": sha256(p)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="내려받지 않고 lock 과 대조")
    a = ap.parse_args()

    if a.verify:
        lock = json.loads(LOCK.read_text())
        bad = 0
        for r in lock["repos"]:
            got = {f["path"]: f["sha256"] for f in file_list(MODELS_DIR / r["name"])}
            want = {f["path"]: f["sha256"] for f in r["files"]}
            if got != want:
                bad += 1
                print("MISMATCH", r["name"], sorted(set(got.items()) ^ set(want.items()))[:5])
            else:
                print("OK", r["name"], len(want), "files")
        return 1 if bad else 0

    from huggingface_hub import HfApi, snapshot_download

    api = HfApi()
    out = {"generated_by": "scripts/research/2026-10-23_mineru_setup/download_weights.py", "repos": []}
    for r in REPOS:
        info = api.model_info(r["repo_id"], revision=r["revision"])
        card = info.card_data.to_dict() if info.card_data else {}
        dest = MODELS_DIR / r["name"]
        snapshot_download(r["repo_id"], revision=r["revision"], local_dir=str(dest))
        for d in r["marker_dirs"]:
            (dest / d / ".mineru_complete").touch()
        files = file_list(dest)
        out["repos"].append({
            "name": r["name"],
            "repo_id": r["repo_id"],
            "revision": r["revision"],
            "resolved_sha": info.sha,
            "commit_date": info.last_modified.isoformat() if info.last_modified else None,
            "license_card": card.get("license"),
            "license_tags": [t for t in (info.tags or []) if t.startswith("license:")],
            "used_by": r["used_by"],
            "files": files,
            "total_bytes": sum(f["size"] for f in files),
        })
        print(r["name"], info.sha, len(files), "files", sum(f["size"] for f in files))
    LOCK.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
