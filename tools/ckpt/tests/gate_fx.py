# SPDX-License-Identifier: Apache-2.0
"""단계 3 반입 관문(fetch·import·gate) 단위 시험 재료 — 로컬 가짜 허브·가짜 이미지-텍스트 어댑터·하위 프로세스 실행기.

`ckpt_fx`(작은 토크나이저·HF 캐시 꼴·run_tool)와 같은 규약. 실제 허브 접근 없음. 원천 발췌·시험 문항 없음.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import ckpt_fx as FX

ROOT = FX.ROOT
TESTS_DIR = Path(__file__).resolve().parent
NETBLOCK_DIR = (
    TESTS_DIR / "netblock"
)  # sitecustomize 가 소켓 연결을 막음 — fetch 밖 명령의 「네트워크 접근 0」 확인(CK-15)
REV_QWEN, REV_VL, REV_RND = "a" * 40, "b" * 40, "c" * 40
REPO_QWEN, REPO_VL, REPO_RND = (
    "pmodel-test/tiny-qwen",
    "pmodel-test/tiny-vl",
    "pmodel-test/tiny-vl-random",
)


def model_entry(
    repo: str, revision: str, *, name: str = "tiny-test", **over: Any
) -> dict[str, Any]:
    """가중치를 들이는 등록부 항목(선언 항목을 모두 채운 꼴) + spine 이 넣는 name·use. 시험용 값 — config 값이 아님."""
    e: dict[str, Any] = {
        "repo": repo,
        "revision": revision,
        "kind": "base",
        "params_b": None,
        "family": "tiny-test",
        "instruct_pair": None,
        "arch": "qwen3",
        "chat_template": "none",
        "thinking": {"default": "none", "off_method": "none", "off_value": None},
        "released": "2026-01-01",
        "license": "Apache-2.0",
        "tokenizer": {"repo": None, "revision": None, "doc_sep_token": "<|endoftext|>"},
        "name": name,
        "use": "candidate",
    }
    e.update(over)
    return e


class FakeHub:
    """허브 접근 접점(hubfetch.Hub)의 로컬 가짜 — 실제 네트워크 접근 없음.

    remote = `<fxm>/remote/`(저장소--이름/revision/ 아래 파일들). `extra`·`hide`·`corrupt`·`fail_after` 로 비정상 저장소를 흉내.
    """

    def __init__(
        self,
        remote: Path,
        cache: Path,
        *,
        extra: dict[str, bytes] | None = None,
        hide: tuple[str, ...] = (),
        corrupt: tuple[str, ...] = (),
        fail_after: int | None = None,
    ) -> None:
        self.remote, self.cache = remote, cache
        self.extra, self.hide, self.corrupt, self.fail_after = (
            extra or {},
            set(hide),
            set(corrupt),
            fail_after,
        )
        self.downloads: list[str] = []

    def _dir(self, repo: str, revision: str) -> Path:
        return self.remote / repo.replace("/", "--") / revision

    def list_files(self, repo: str, revision: str) -> list[Any]:
        import hashlib  # noqa: PLC0415

        from pmodel_ckpt.hubfetch import HubFile  # noqa: PLC0415

        d = self._dir(repo, revision)
        if not d.is_dir():
            raise OSError(f"가짜 허브에 {repo}@{revision[:8]} 없음")
        out = []
        for p in sorted(d.iterdir()):
            if p.name in self.hide:
                continue
            sha = (
                hashlib.sha256(p.read_bytes()).hexdigest()
                if p.name.endswith(".safetensors")
                else None
            )
            if p.name in self.corrupt and sha:
                sha = "0" * 64
            out.append(HubFile(p.name, p.stat().st_size, sha))
        out += [HubFile(name, len(data), None) for name, data in sorted(self.extra.items())]
        return out

    def download(self, repo: str, revision: str, path: str) -> Path:
        from pmodel_ckpt.hubfetch import snapshot_dir  # noqa: PLC0415

        if self.fail_after is not None and len(self.downloads) >= self.fail_after:
            raise OSError("가짜 허브 — 받는 중 연결이 끊김")
        dst = snapshot_dir(repo, revision) / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        src = self._dir(repo, revision) / path
        dst.write_bytes(src.read_bytes() if src.exists() else self.extra[path])
        self.downloads.append(path)
        return dst


def run_fetch_inproc(
    monkeypatch: Any,
    hub: FakeHub,
    entry: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    name: str = "rcpt",
) -> tuple[int, dict[str, Any]]:
    """fetch 를 같은 프로세스에서(허브·HF 캐시 위치만 가짜) — torch 없이 돈다."""
    from huggingface_hub import constants  # noqa: PLC0415
    from pmodel_ckpt import cli, hubfetch  # noqa: PLC0415

    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(hub.cache))
    monkeypatch.setattr(hubfetch, "get_hub", lambda: hub)
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile = run_dir.parent / f"{run_dir.name}.params.json"
    pfile.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": {"model": entry},
                "origin": {},
                "recipe": None,
                "outputs": {"receipt": name},
            }
        ),
        encoding="utf-8",
    )
    rc = cli.main(["fetch", "--params", str(pfile), "--out", str(out), "--run-dir", str(run_dir)])
    return rc, FX.status(run_dir)


def art_ref(out: Path, art: Path, name: str) -> dict[str, str]:
    """spine 이 입력 산출물 참조를 푼 꼴 {ref, content_id, path}."""
    m = json.loads((art / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://ckpt/{name}@approved",
        "content_id": m["content_id"],
        "path": "<output>/" + art.relative_to(out).as_posix(),
    }


def run_ckpt(
    command: str,
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    cache: Path,
    *,
    outputs: dict[str, str],
    vl: bool = False,
    pre: str | None = None,
    extra: list[str] | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 900,
    popen: bool = False,
) -> Any:
    """train-hf 인터프리터로 ckpt 명령 하나(HF 캐시 위치를 cache 로, 소켓 연결은 막음). vl = 가짜 이미지-텍스트 어댑터를 꽂고 돔.
    pre = 도구를 부르기 전에 돌릴 파이썬 한 줄(예 `import fx_gemma; fx_gemma.register()` — 음성 대조 대역을 어댑터 표에 꽂음)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile = run_dir.parent / f"{run_dir.name}.params.json"
    pfile.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": outputs,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [str(ROOT / "tools" / "ckpt" / "src"), str(TESTS_DIR), str(NETBLOCK_DIR)]
            ),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_CACHE": str(cache),
            "HF_HUB_DISABLE_PROGRESS_BARS": "1",
        }
    )
    e.update(env or {})
    if vl or pre:
        reg = "import fx_vl; fx_vl.register(); " if vl else ""
        code = f"{reg}{pre + '; ' if pre else ''}from pmodel_ckpt.cli import main; raise SystemExit(main())"
        head = [str(FX.TRAIN_PY), "-c", code]
    else:
        head = [str(FX.TRAIN_PY), "-m", "pmodel_ckpt"]
    argv = [
        *head,
        command,
        "--params",
        str(pfile),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
        *(extra or []),
    ]
    kw: dict[str, Any] = {
        "cwd": str(out.parent),
        "env": e,
        "text": True,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if popen:
        return subprocess.Popen(argv, **kw)  # noqa: S603
    return subprocess.run(argv, timeout=timeout, check=False, **kw)  # noqa: S603
