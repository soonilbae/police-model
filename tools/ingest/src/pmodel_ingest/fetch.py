"""내려받기(계약 판 19 — docs/tools/ingest.md §25) — `fetch` 파라미터가 있는 register 실행의 첫머리.

허브 데이터셋 저장소의 **고정 판(40자 커밋)** 에서 명세의 파일만 받아 `corpus_dir/<dest>/<path>` 에 둔다. 동봉 파일(extras — 라이선스
원문 사본 등)은 고정 https 주소에서 `corpus_dir/<dest>/_intake/` 로. 모든 파일은 크기와 내용 고정값(LFS 파일 = 허브가 알리는 내용 sha256,
그 밖 = git blob sha1, extras = sha256)이 맞아야 자리에 놓이고, 놓인 뒤에는 읽기 전용(0444)이다.

**한 번만**: 자리에 이미 있고 고정값이 맞는 파일은 받지 않는다 — 모두 있으면 네트워크를 전혀 쓰지 않는다(오프라인 단계에서도 통과).
있는데 고정값이 다르면 덮어쓰지 않고 `fetch_mismatch`. 받을 것이 남았는데 오프라인 env(HF_HUB_OFFLINE=1 — spine 이 네트워크 단계가
아닌 곳에 주입)이면 `fetch_offline`. 중간 파일은 `<dest>/.fetch_partial/` 에만 쓰고 고정값이 맞을 때 원자적으로 옮긴다(죽었다 다시
돌면 남은 중간 파일을 버리고 그 파일만 다시 받음).

받은 결과는 `<dest>/_intake/fetch_<명세 sha256 앞 12>.json`(판·파일·크기·sha256 — 시각 없음, 같은 명세면 같은 바이트)에 남는다.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .params import Fetch

HUB_URL = "https://huggingface.co/datasets/{repo}/resolve/{revision}/{path}"
PARTIAL = ".fetch_partial"
USER_AGENT = "pmodel-ingest-fetch"
TIMEOUT_S = 60
RETRIES = 3
CHUNK = 1 << 20


class FetchError(Exception):
    """name = tool.toml [errors] 이름(fetch_mismatch·fetch_offline·network_unavailable)."""

    def __init__(self, name: str, what: str, details: list[str] | None = None) -> None:
        super().__init__(what)
        self.name, self.what, self.details = name, what, list(details or [])


def spec_digest(spec: Fetch) -> str:
    return hashlib.sha256(json.dumps(spec.model_dump(mode="json"), ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def record_name(spec: Fetch) -> str:
    return f"_intake/fetch_{spec_digest(spec)[:12]}.json"


def file_url(spec: Fetch, path: str) -> str:
    return HUB_URL.format(repo=spec.repo, revision=spec.revision, path=urllib.parse.quote(path, safe="/"))


def hashes(p: Path) -> tuple[int, str, str]:
    """(크기, 내용 sha256, git blob sha1 = sha1(b"blob <크기>\\0" + 내용))."""
    size = p.stat().st_size
    h256 = hashlib.sha256()
    h1 = hashlib.sha1(f"blob {size}\0".encode())   # noqa: S324 — git 개체 이름의 정의(보안 용도 아님)
    with open(p, "rb") as fh:
        while b := fh.read(CHUNK):
            h256.update(b)
            h1.update(b)
    return size, h256.hexdigest(), h1.hexdigest()


def _targets(spec: Fetch) -> list[dict[str, Any]]:
    """받을 것 전부 — {path(dest 기준), url, size, sha256|None, git_oid|None}. 저장소 파일 순서 → extras 순서."""
    out = [{"path": f.path, "url": file_url(spec, f.path), "size": f.size, "sha256": f.sha256, "git_oid": f.git_oid} for f in spec.files]
    out += [{"path": x.path, "url": x.url, "size": x.size, "sha256": x.sha256, "git_oid": None} for x in spec.extras]
    return out


def pin_problem(t: dict[str, Any], got: tuple[int, str, str]) -> str | None:
    size, h256, h1 = got
    if size != t["size"]:
        return f"크기 {size} ≠ 고정값 {t['size']}"
    if t["sha256"] is not None and h256 != t["sha256"]:
        return f"sha256 {h256[:16]}… ≠ 고정값 {t['sha256'][:16]}…"
    if t["git_oid"] is not None and h1 != t["git_oid"]:
        return f"git blob sha1 {h1[:12]}… ≠ 고정값 {t['git_oid'][:12]}…"
    return None


def survey(spec: Fetch, corpus: Path) -> dict[str, Any]:
    """지금 자리 상태(쓰지 않음 — precheck 도 씀): {present[], missing[], mismatch[(path, 사유)], record_ok}.
    present 는 크기·고정값까지 맞는 것(내용을 다 읽어 해시)."""
    base = corpus / spec.dest
    present, missing, mismatch = [], [], []
    for t in _targets(spec):
        p = base / t["path"]
        if not p.exists():
            missing.append(t["path"])
            continue
        if not p.is_file():
            mismatch.append((t["path"], "파일이 아님"))
            continue
        why = pin_problem(t, hashes(p))
        (mismatch.append((t["path"], why)) if why else present.append(t["path"]))
    rec = base / record_name(spec)
    want = record_bytes(spec)
    record_ok = rec.exists() and rec.read_bytes() == want
    if rec.exists() and not record_ok:
        mismatch.append((record_name(spec), "내려받기 기록이 명세와 다름"))
    return {"present": present, "missing": missing, "mismatch": mismatch, "record_ok": record_ok}


def record_bytes(spec: Fetch) -> bytes:
    """내려받기 기록 — 명세 그대로(판·파일·크기·고정값)에 받은 내용의 sha256 을 더할 수 없으므로(git_oid 파일) 기록은 명세 + 「받은 뒤 잰 sha256」을
    따로 두지 않고 명세만 적는다. raw 산출물이 파일마다 sha256 을 적으므로 내용 sha256 의 정본은 raw 산출물이다."""
    doc = {"hub": spec.hub, "repo": spec.repo, "revision": spec.revision, "dest": spec.dest,
           "files": [f.model_dump(mode="json") for f in spec.files], "extras": [x.model_dump(mode="json") for x in spec.extras],
           "rule": "ingest.fetch v1 — 고정값이 맞는 파일만 자리에 둠(docs/tools/ingest.md §25)"}
    return (json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")


def _default_open(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=TIMEOUT_S)   # noqa: S310 — https 고정(명세 검사)


def _download(t: dict[str, Any], part: Path, opener: Callable[[str], Any]) -> None:
    last: Exception | None = None
    for i in range(RETRIES):
        try:
            with opener(t["url"]) as r, open(part, "wb") as fh:
                shutil.copyfileobj(r, fh, CHUNK)
            return
        except urllib.error.HTTPError as e:
            last = e
            if e.code < 500 and e.code != 429:   # 4xx = 주소·판·권한 문제 — 다시 해도 같음
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
        time.sleep(2 ** i)
    raise FetchError("network_unavailable", f"{t['url']} 을 받지 못함: {type(last).__name__}: {str(last)[:200]}")


def ensure(spec: Fetch, corpus: Path, *, offline: bool | None = None, opener: Callable[[str], Any] | None = None) -> dict[str, Any]:
    """명세의 파일을 자리에 갖춘다. 반환 {dest, repo, revision, files, bytes, downloaded, reused, record}.
    offline = None 이면 env HF_HUB_OFFLINE == "1" 로 판단. opener 는 시험용(주소 → 읽기 객체)."""
    opener = opener or _default_open
    offline = (os.environ.get("HF_HUB_OFFLINE") == "1") if offline is None else offline
    base = corpus / spec.dest
    s = survey(spec, corpus)
    if s["mismatch"]:
        raise FetchError("fetch_mismatch", f"{spec.dest} 의 파일이 고정값과 다름(덮어쓰지 않음)",
                         [f"{p}: {why}" for p, why in s["mismatch"]])
    todo = [t for t in _targets(spec) if t["path"] in set(s["missing"])]
    if todo and offline:
        raise FetchError("fetch_offline", f"{spec.dest} 에 받을 파일 {len(todo)} 개가 남았는데 오프라인 실행임",
                         [t["path"] for t in todo[:20]])
    nbytes = 0
    if todo:
        pdir = base / PARTIAL
        pdir.mkdir(parents=True, exist_ok=True)
        for t in todo:
            part = pdir / (hashlib.sha256(t["path"].encode("utf-8")).hexdigest()[:16] + ".part")
            part.unlink(missing_ok=True)   # 죽었다 다시 돈 경우의 남은 조각 — 버리고 처음부터
            _download(t, part, opener)
            why = pin_problem(t, hashes(part))
            if why:
                part.unlink(missing_ok=True)
                raise FetchError("fetch_mismatch", f"받은 파일 {t['path']} 이 고정값과 다름", [f"{t['url']}: {why}"])
            dst = base / t["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(part, 0o444)
            os.replace(part, dst)
            nbytes += t["size"]
        shutil.rmtree(pdir, ignore_errors=True)
    rec = base / record_name(spec)
    if not s["record_ok"]:
        rec.parent.mkdir(parents=True, exist_ok=True)
        tmp = rec.with_suffix(".json.tmp")
        tmp.unlink(missing_ok=True)
        tmp.write_bytes(record_bytes(spec))
        os.chmod(tmp, 0o444)
        os.replace(tmp, rec)
    return {"dest": spec.dest, "repo": spec.repo, "revision": spec.revision, "files": len(spec.files) + len(spec.extras),
            "downloaded": len(todo), "reused": len(s["present"]), "bytes": nbytes, "record": f"{spec.dest}/{record_name(spec)}"}
