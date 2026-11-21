# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""실행 공통 — 실패·status·입력 산출물·권리·철회·엔진 판 대조·경로 검사(docs/design/vertical-slice.md §A1·§A2·§A5·§A6).

ckpt·cpt·eval 이 같은 내용을 **각자 사본**으로 둔다(도구는 서로 import 하지 않음 — 소스 digest 가 도구마다 따로).
torch 를 import 하지 않는다. zstandard 는 쓰는 함수 안에서만 import 한다(train-hf 환경에 없을 때 오류 이름을 정확히 내려고).
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import resource
import uuid
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._vendor import manifest as M

OUTPUT_TOKEN = "<output>/"
#: 이미지 lock(containers/train-hf/uv.lock)의 사본 — 대조 시험(tests/test_engine_pins.py)이 같은지 본다(공통 §A2).
ENGINE_PINS = {
    "torch": "2.13.0",
    "transformers": "5.19.0",
    "tokenizers": "0.23.2",
    "safetensors": "0.8.0",
    "accelerate": "1.15.0",
    "huggingface-hub": "1.33.0",
}
#: 배포 이름 → import 이름
_MODULE = {"huggingface-hub": "huggingface_hub"}
STATUS_RESERVED = (
    "state",
    "error_type",
    "exit_code",
    "cached",
    "seconds",
    "failures",
    "traceback",
    "sample",
    "message",
)
RIGHT_ORDER = {lvl: i for i, lvl in enumerate(M.RIGHT_LEVELS)}


class Fail(Exception):
    """도구 실패 — error_type 은 tool.toml [errors] 의 이름."""

    def __init__(self, error_type: str, message: str, *, item: str | None = None) -> None:
        super().__init__(message)
        self.error_type, self.message, self.item = error_type, message, item or error_type


@dataclass(frozen=True)
class Finding:
    item: str  # precheck 항목 이름(tool.toml [precheck].items) 또는 postcheck 검사 이름
    error: str  # tool.toml [errors] 이름
    message: str


def write_json_atomic(path: Path, doc: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


def write_json(path: Path, doc: Any, *, indent: int | None = 2) -> None:
    """산출물 안 JSON — 키 정렬·NaN 금지(같은 내용 → 같은 바이트)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, ensure_ascii=False, indent=indent, sort_keys=True, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")


def canonical_json(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_root(out: Path) -> Path:
    """입력 참조 `<output>/…` 를 푸는 루트 — env PMODEL_OUTPUT(spine 주입) 또는 --out(공통 §A1, cpt.md §3 ④)."""
    env = os.environ.get("PMODEL_OUTPUT")
    return Path(env).resolve() if env else Path(out).resolve()


def resolve_ref_path(root: Path, path: str) -> Path:
    if not path.startswith(OUTPUT_TOKEN):
        raise Fail("param_invalid", f"입력 경로가 `{OUTPUT_TOKEN}` 로 시작하지 않습니다: {path}")
    rel = path[len(OUTPUT_TOKEN) :]
    if not rel or rel.startswith("/") or ".." in Path(rel).parts:
        raise Fail("param_invalid", f"입력 경로가 출력 루트 밖을 가리킵니다: {path}")
    return root / rel


def read_input(root: Path, role: str, ref: Any, want_types: Sequence[str]) -> tuple[Path, dict]:
    """입력 산출물 하나 — manifest 가 읽히고 type 이 선언과 같고 content_id 가 파라미터와 같음(precheck inputs.manifest)."""
    d = resolve_ref_path(root, ref.path)
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except (M.ManifestError, ValueError) as e:
        raise Fail(
            "input_missing", f"입력 `{role}` 의 manifest 를 읽지 못합니다: {ref.path} — {e}"
        ) from e
    if m is None:
        raise Fail(
            "input_missing",
            f"입력 `{role}` 산출물이 없습니다(manifest 없음): {ref.path} — 앞 단계를 먼저 돌립니다",
        )
    if m.get("type") not in want_types:
        raise Fail(
            "input_missing",
            f"입력 `{role}` 의 타입이 {m.get('type')!r} 입니다 — 받는 타입: {', '.join(want_types)}",
        )
    if m.get("content_id") != ref.content_id:
        raise Fail(
            "input_missing",
            f"입력 `{role}` 의 content_id 가 파라미터와 다릅니다: manifest {m.get('content_id')} ≠ 파라미터 {ref.content_id}",
        )
    return d, m


def sample_problem(m: Mapping[str, Any], d: Path, *, consumer_is_sample: bool) -> str | None:
    """전체 실행이 표본 산출물을 받으면 문구(판정은 spine 공용 규칙, 문구의 표본 옵션은 이 도구가 받는 --limit — 공통 §A5, D2-0191 ①)."""
    if M.sample_input_problem(m, d, consumer_is_sample=consumer_is_sample) is None:
        return None
    name = str(m.get("name") or d)
    return (
        f"입력 `{name}` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. "
        "앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. "
        "표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다"
    )


def rights_of(m: Mapping[str, Any]) -> dict[str, str]:
    r = m.get("rights") or {}
    return {a: r.get(a, "deny") for a in M.RIGHT_ACTIONS}


def rights_min(*rights: Mapping[str, str]) -> dict[str, str]:
    """행위마다 최솟값(격자 deny < poc_only < allow, 없는 키 = deny) — 공통 §A9."""
    out = {}
    for a in M.RIGHT_ACTIONS:
        out[a] = min((r.get(a, "deny") for r in rights), key=lambda v: RIGHT_ORDER.get(v, 0))
    return out


ALL_ALLOW = dict.fromkeys(M.RIGHT_ACTIONS, "allow")


def _find_dir(root: Path, cid: str) -> Path | None:
    id12 = cid[len(M.CONTENT_ID_PREFIX) :][: M.ID_DIR_LEN]
    for mp in sorted(root.glob(f"[!_]*/[!_]*/{id12}/{M.MANIFEST_NAME}")):
        try:
            if (M.read_manifest(mp.parent) or {}).get("content_id") == cid:
                return mp.parent
        except (M.ManifestError, ValueError):
            continue
    return None


def revoked_problems(root: Path, cids: Sequence[str]) -> list[str]:
    """입력과 그 조상에 철회 사건(`_registry/promotions.jsonl` 의 event = revoke)이 있으면 문제 — spine 해석 ④ 와 같은 규칙.

    manifest 를 찾지 못한 조상은 spine 이 `lineage_unverified` 로 따로 보이므로 여기서는 막지 않는다(철회만 본다).
    """
    p = root / "_registry" / "promotions.jsonl"
    revoked: dict[str, str] = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("event") == "revoke":
                    revoked[r["content_id"]] = r.get("reason") or ""
    if not revoked:
        return []
    probs, seen, queue = [], set(cids), [(c, 0) for c in cids]
    while queue:
        cid, depth = queue.pop(0)
        if cid in revoked:
            who = "입력 자신" if depth == 0 else f"{depth}대 위 조상"
            probs.append(f"{cid[len(M.CONTENT_ID_PREFIX) :][:12]}({who})이 철회됨: {revoked[cid]}")
        d = _find_dir(root, cid)
        if d is None:
            continue
        for par in (M.read_manifest(d) or {}).get("parents") or []:
            if par["content_id"] not in seen:
                seen.add(par["content_id"])
                queue.append((par["content_id"], depth + 1))
    return probs


def zstd_available() -> bool:
    return importlib.util.find_spec("zstandard") is not None


def iter_jsonl_zst(path: Path) -> Iterator[Any]:
    """`.jsonl.zst` 한 파일의 줄(JSON). zstandard 가 없으면 Fail(engine_missing)."""
    try:
        import zstandard  # noqa: PLC0415 — train-hf 환경에 없을 수 있어 실패를 오류 이름으로 바꿈(docs/design/vertical-slice.md §A2)
    except ImportError as e:
        raise Fail(
            "engine_missing",
            "zstandard 를 불러오지 못합니다 — 산출물 샤드(.jsonl.zst)를 읽을 수 없습니다",
        ) from e
    import io  # noqa: PLC0415

    with open(path, "rb") as f:
        reader = zstandard.ZstdDecompressor().stream_reader(f)
        for line in io.TextIOWrapper(reader, encoding="utf-8"):
            if line.strip():
                yield json.loads(line)


def shard_files(d: Path, sub: str) -> tuple[list[Path], list[str]]:
    """`<sub>/shard_{idx:06d}.jsonl.zst` 목록(idx 순) — 빈칸·딴 파일이 있으면 문제(layout.*)."""
    base = d / sub
    if not base.is_dir():
        return [], []
    files = sorted(p for p in base.iterdir())
    probs = []
    want = [f"shard_{i:06d}.jsonl.zst" for i in range(len(files))]
    if [p.name for p in files] != want:
        probs.append(
            f"{sub}/ 의 파일 이름이 shard_000000.jsonl.zst 부터 빈칸 없는 꼴이 아님: {[p.name for p in files][:5]}"
        )
    return files, probs


def engine_status(dists: Sequence[str]) -> tuple[dict[str, str], list[str]]:
    """(설치된 판, 문제) — find_spec 와 배포 판만 본다(무거운 import 없음). 판은 ENGINE_PINS(이미지 lock 사본)와 대조."""
    vers: dict[str, str] = {}
    probs = []
    for dist in dists:
        mod = _MODULE.get(dist, dist)
        if importlib.util.find_spec(mod) is None:
            probs.append(f"{dist} 없음")
            continue
        try:
            v = importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:
            probs.append(f"{dist} 배포 정보 없음")
            continue
        vers[dist] = v
        want = ENGINE_PINS.get(dist)
        if want is not None and v.split("+")[0] != want:
            probs.append(f"{dist} 판 {v} ≠ 이미지 lock {want}")
    return vers, probs


def peak_rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)


def machine_roots(*extra: Path | str | None) -> list[str]:
    """산출물 안에 있으면 안 되는 이 기계의 경로 조각(공통 §A6 「시각·호스트·절대경로 없음」)."""
    cands = [os.path.expanduser("~"), os.getcwd(), str(Path(__file__).resolve().parents[4])]
    for k in ("PMODEL_OUTPUT", "PMODEL_CORPUS", "PMODEL_WORK", "HF_HOME", "HF_HUB_CACHE", "TMPDIR"):
        if os.environ.get(k):
            cands.append(os.environ[k])
    cands += [str(x) for x in extra if x]
    # 한 조각짜리(/tmp·/home 등)는 어휘 파일 같은 정상 내용에도 흔해 빼고, 두 조각 이상만 본다(/home/<사용자>·/DATA/<저장소>)
    return sorted(
        {str(Path(c).resolve()) for c in cands if c and len(Path(c).resolve().parts) >= 3}
    )


def absolute_path_problems(art: Path, roots: Sequence[str], *, check: str) -> list[str]:
    """산출물 파일(가중치는 머리만) 안에 이 기계 경로가 있으면 문제. logs/ 는 정체성 밖이라 보지 않는다."""
    probs = []
    keys = [r.encode("utf-8") for r in roots]
    for rel, p in M.content_files(art):
        if p.suffix == ".safetensors":
            with open(p, "rb") as f:
                n = int.from_bytes(f.read(8), "little")
                data = f.read(min(n, 1 << 26))
            hits = {k for k in keys if k in data}
        else:
            hits = _scan_file(p, keys)
        for r in roots:
            if r.encode("utf-8") in hits:
                probs.append(f"{check}: {rel} 에 이 기계 경로 {r!r} 가 있음")
    return probs


def _scan_file(p: Path, keys: Sequence[bytes], chunk: int = 1 << 26) -> set[bytes]:
    """파일을 덩이로 읽으며 바이트열을 찾음(겹침 = 가장 긴 열쇠 − 1 — 재개 상태처럼 큰 파일을 통째로 메모리에 올리지 않음, 구현 회차 C3)."""
    found: set[bytes] = set()
    tail = b""
    keep = max((len(k) for k in keys), default=1) - 1
    with open(p, "rb") as f:
        while True:
            buf = f.read(chunk)
            if not buf:
                break
            data = tail + buf
            found.update(k for k in keys if k in data)
            tail = data[-keep:] if keep else b""
    return found


def safetensors_header(path: Path) -> dict[str, Any]:
    with open(path, "rb") as f:
        n = int.from_bytes(f.read(8), "little")
        return json.loads(f.read(n))


def run_context_paths(out: Path) -> dict[str, dict[str, str]]:
    origin = "env" if os.environ.get("PMODEL_OUTPUT") else "인자"
    return {"output_dir": {"path": str(Path(out).resolve()), "origin": origin}}


def common_artifact_problems(art: Path, measure_names: Sequence[str]) -> list[str]:
    """공통 postcheck 셋(공통 §A5): artifact.measures_present·artifact.resolved_config·artifact.files_listed."""
    probs = []
    mp = art / M.MEASURES_NAME
    try:
        meas = json.loads(mp.read_text(encoding="utf-8"))
        missing = [n for n in measure_names if n not in meas]
        extra = sorted(set(meas) - set(measure_names))
        if missing or extra:
            probs.append(f"artifact.measures_present: 빠진 {missing} · 선언 밖 {extra}")
    except (OSError, ValueError) as e:
        probs.append(f"artifact.measures_present: measures.json 을 읽지 못함 — {e}")
    try:
        M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)
    except M.ManifestError as e:
        probs.append(f"artifact.resolved_config: {e}")
    tmp = [p.relative_to(art).as_posix() for p in art.rglob(f"*{M.TMP_SUFFIX}")]
    if tmp:
        probs.append(f"artifact.files_listed: 임시 파일이 남음 {tmp[:3]}")
    if (art / M.MANIFEST_NAME).is_file():
        probs += [f"artifact.files_listed: {p}" for p in M.verify_dir(art)]
    return probs
