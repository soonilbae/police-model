# SPDX-License-Identifier: Apache-2.0
"""`ckpt fetch` 의 알맹이 — 허용한 꼴의 파일만 HF 캐시로 받고 영수증을 만든다(docs/tools/ckpt.md §13.2).

네트워크를 쓰는 곳은 `HfHub`(허브 접근 어댑터) 하나뿐이다 — 시험은 같은 접점(`Hub`)의 로컬 가짜를 꽂는다(실제 접근 없음).
받는 파일은 허용 꼴만: safetensors·index·config·토크나이저 파일·채팅 틀·모델 카드·라이선스. pickle 가중치(`*.bin`·`*.pt`·`*.pth`·`*.pkl`)와
실행 코드(`*.py`)는 받지 않는다(열 때 코드가 실행될 수 있음).
"""

from __future__ import annotations

import fnmatch
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .runtime import Fail, sha256_file

REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
#: 받는 파일 이름(저장소 최상위만) — 정확한 이름
ALLOWED_EXACT = (
    "model.safetensors.index.json",
    "config.json",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json",
    "merges.txt",
    "chat_template.jinja",
    "special_tokens_map.json",
    "README.md",
)
#: 받는 파일 이름 꼴
ALLOWED_GLOBS = ("*.safetensors", "LICENSE*", "NOTICE*")
#: 받지 않는 꼴(pickle 가중치·실행 코드) — 저장소에 있어도 목록에서 뺌. safetensors 가 없고 이것만 있으면 weights_format_unsupported
PICKLE_GLOBS = ("*.bin", "*.pt", "*.pth", "*.pkl", "*.pickle", "*.ckpt")
CODE_GLOBS = ("*.py",)
#: 사람이 보는 사본의 크기 상한(바이트) — 넘으면 영수증에 목록만 남김
CARD_COPY_MAX = 4 << 20
DISK_MARGIN = 1.1


@dataclass(frozen=True)
class HubFile:
    path: str
    size: int
    lfs_sha256: str | None


class Hub(Protocol):
    """허브 접근 접점 — 실제 구현 `HfHub`, 시험은 로컬 가짜."""

    def list_files(self, repo: str, revision: str) -> list[HubFile]: ...

    def download(self, repo: str, revision: str, path: str) -> Path:
        """그 revision 의 파일 하나를 HF 캐시 스냅숏 자리에 받고 경로를 돌려줌."""
        ...


def allowed(path: str) -> bool:
    if "/" in path:  # 최상위만
        return False
    return path in ALLOWED_EXACT or any(fnmatch.fnmatchcase(path, g) for g in ALLOWED_GLOBS)


def refused(path: str) -> str | None:
    """받지 않는 이유(pickle·실행 코드) — 허용 꼴이 아닌 그 밖의 파일은 말없이 건너뜀."""
    base = path.rsplit("/", 1)[-1]
    if any(fnmatch.fnmatchcase(base, g) for g in PICKLE_GLOBS):
        return "pickle"
    if any(fnmatch.fnmatchcase(base, g) for g in CODE_GLOBS):
        return "code"
    return None


def cache_root() -> Path:
    from huggingface_hub import constants  # noqa: PLC0415 — 호출 때 읽음(시험이 캐시 위치를 바꿀 수 있게)

    return Path(constants.HF_HUB_CACHE)


def repo_cache_dir(repo: str) -> Path:
    return cache_root() / ("models--" + repo.replace("/", "--"))


def snapshot_dir(repo: str, revision: str) -> Path:
    return repo_cache_dir(repo) / "snapshots" / revision


def plan_files(files: list[HubFile]) -> tuple[list[HubFile], dict[str, list[str]]]:
    """허브 목록 → (받을 파일, {거부 이유: 파일들}). safetensors 가 없으면 weights_format_unsupported."""
    keep = sorted((f for f in files if allowed(f.path)), key=lambda f: f.path)
    skipped: dict[str, list[str]] = {}
    for f in files:
        why = refused(f.path)
        if why:
            skipped.setdefault(why, []).append(f.path)
    if not any(fnmatch.fnmatchcase(f.path, "*.safetensors") for f in keep):
        seen = sorted(skipped)
        hint = (
            "이 저장소의 가중치는 열 때 코드가 실행될 수 있는 형식(pickle)뿐이라 받지 않습니다. safetensors 판이 있는 다른 저장소·revision 을 고릅니다"
            if "pickle" in seen
            else "이 저장소·revision 에 safetensors 가중치가 없습니다. safetensors 판이 있는 다른 저장소·revision 을 고릅니다"
        )
        raise Fail("weights_format_unsupported", hint, item="fetch.weights_format")
    return keep, skipped


class HfHub:
    """실제 허브(huggingface_hub). 이 클래스만 네트워크를 쓴다."""

    def list_files(self, repo: str, revision: str) -> list[HubFile]:
        from huggingface_hub import HfApi  # noqa: PLC0415 — 네트워크 단계에서만

        info = HfApi().model_info(repo, revision=revision, files_metadata=True)
        out = []
        for s in info.siblings or []:
            lfs = getattr(s, "lfs", None)
            sha = lfs["sha256"] if isinstance(lfs, dict) else getattr(lfs, "sha256", None)
            out.append(HubFile(s.rfilename, int(s.size or 0), sha))
        return out

    def download(self, repo: str, revision: str, path: str) -> Path:
        from huggingface_hub import hf_hub_download  # noqa: PLC0415 — 네트워크 단계에서만

        return Path(hf_hub_download(repo, path, revision=revision))


def get_hub() -> Hub:
    return HfHub()


def hub_error_to_fail(e: Exception) -> Fail:
    """허브 접근 예외 → 오류 이름. 저장소·revision 을 못 찾음·권한 없음 = 레시피 값 문제, 그 밖 = 네트워크."""
    try:
        from huggingface_hub import errors as hfe  # noqa: PLC0415
    except ImportError:  # 접근하려면 이 패키지가 있어야 하므로 사실상 닿지 않음
        return Fail("network_unavailable", f"{type(e).__name__}: {e}", item="fetch.hub")
    if isinstance(e, (hfe.RepositoryNotFoundError, hfe.RevisionNotFoundError, hfe.GatedRepoError)):
        return Fail(
            "param_invalid",
            f"허브에서 저장소·revision 을 찾지 못했거나 접근 권한이 없습니다({type(e).__name__}) — config base_model.models.<이름> 의 repo·revision 을 확인합니다",
            item="fetch.hub",
        )
    return Fail(
        "network_unavailable", f"허브에 닿지 못했습니다({type(e).__name__}: {e})", item="fetch.hub"
    )


def free_bytes(path: Path) -> int:
    p = path
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free


def parse_card(text: str) -> dict[str, Any]:
    """README 머리 YAML(`---` 사이)의 license·license_name·base_model 칸 — 원천이 적은 값 그대로, 없으면 None.

    PyYAML 을 쓰지 않는 최소 해석: 최상위 `키: 값` 한 줄과 `키:` 아래 `- 항목` 목록만 읽는다(그 밖은 건너뜀).
    """
    out: dict[str, Any] = {"license": None, "license_name": None, "base_model": None}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return out
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return out
    key: str | None = None
    for ln in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$", ln)
        if m and not ln.startswith((" ", "\t")):
            key = m.group(1)
            val = m.group(2).strip("'\"")
            if key in out and val:
                out[key] = val
            continue
        item = re.match(r"^\s*-\s+(.*?)\s*$", ln)
        if item and key == "base_model":
            cur = out["base_model"]
            val = item.group(1).strip("'\"")
            out["base_model"] = ([cur] if isinstance(cur, str) else cur or []) + [val]
    return out


def config_facts(cfg_path: Path) -> dict[str, Any]:
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Fail(
            "model_files_missing", f"config.json 을 읽지 못함 — {e}", item="fetch.config"
        ) from e
    if not isinstance(cfg, dict):
        raise Fail("model_files_missing", "config.json 이 JSON 객체가 아님", item="fetch.config")
    arch = cfg.get("architectures")
    return {
        "model_type": cfg.get("model_type") if isinstance(cfg.get("model_type"), str) else None,
        "architectures": [str(a) for a in arch] if isinstance(arch, list) else None,
        "custom_code": "auto_map"
        in cfg,  # 저장소 안 코드로 모델을 짓는 표지 — import 가 거부(trust_remote_code 는 어디서도 켜지 않음)
        "text_config_present": any(
            isinstance(v, dict) and k.endswith("text_config") for k, v in cfg.items()
        ),
    }


def build_receipt(
    repo: str, revision: str, snap: Path, hub_files: dict[str, HubFile], keep: list[HubFile]
) -> dict[str, Any]:
    """받은 파일에서 sha256 을 다시 세고(허브가 알려 준 LFS sha256 과 맞댐) 영수증 본문을 만든다."""
    rows: list[dict[str, Any]] = []
    for f in keep:
        p = snap / f.path
        if not p.is_file():
            raise Fail(
                "model_files_missing",
                f"받았어야 할 파일이 캐시에 없음: {f.path}",
                item="fetch.files",
            )
        size = p.stat().st_size
        sha = sha256_file(p)
        if f.lfs_sha256 is not None and f.lfs_sha256 != sha:
            raise Fail(
                "download_corrupt",
                f"{f.path} 의 sha256 {sha[:12]} 이 허브가 알려 준 값 {f.lfs_sha256[:12]} 과 다름 — 받은 파일이 손상됨",
                item="fetch.sha256",
            )
        if f.size and f.size != size:
            raise Fail(
                "download_corrupt",
                f"{f.path} 의 크기 {size} 가 허브가 알려 준 {f.size} 와 다름",
                item="fetch.size",
            )
        rows.append({"path": f.path, "size": size, "sha256": sha, "lfs_sha256": f.lfs_sha256})
    by = {r["path"]: r for r in rows}
    card = {"license": None, "license_name": None, "base_model": None}
    if "README.md" in by:
        card = parse_card((snap / "README.md").read_text(encoding="utf-8", errors="replace"))
    if "config.json" not in by:
        raise Fail("model_files_missing", "저장소에 config.json 이 없음", item="fetch.config")
    return {
        "repo": repo,
        "revision": revision,
        "files": rows,
        "card": card,
        "license_files": [
            {"path": r["path"], "sha256": r["sha256"]}
            for r in rows
            if fnmatch.fnmatchcase(r["path"], "LICENSE*")
        ],
        "config": config_facts(snap / "config.json"),
        "dtype_bytes_total": sum(r["size"] for r in rows if r["path"].endswith(".safetensors")),
    }


def write_card_copies(art: Path, receipt: dict[str, Any], snap: Path) -> None:
    """사람이 보는 사본(card/) — README.md·LICENSE*·config.json 만, 작은 파일만."""
    for r in receipt["files"]:
        p = r["path"]
        if (p in ("README.md", "config.json") or fnmatch.fnmatchcase(p, "LICENSE*")) and r[
            "size"
        ] <= CARD_COPY_MAX:
            (art / "card").mkdir(parents=True, exist_ok=True)
            (art / "card" / p).write_bytes((snap / p).read_bytes())


def receipt_measures(receipt: dict[str, Any], downloaded_bytes: int) -> dict[str, Any]:
    return {
        "ckpt.fetch_files": len(receipt["files"]),
        "ckpt.fetch_bytes": sum(r["size"] for r in receipt["files"]),
        "ckpt.fetch_downloaded_bytes": downloaded_bytes,
        "ckpt.fetch_weight_bytes": receipt["dtype_bytes_total"],
        "ckpt.fetch_custom_code": bool(receipt["config"]["custom_code"]),
    }
