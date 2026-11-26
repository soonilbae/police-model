# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N818, T201 — 모듈 한 글자 별칭(F·M·K), 계약 오류 이름 Fail, 명령 줄 틀의 사람용 줄
"""실행 틀 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4)·공통 precheck(docs/design/vertical-slice.md §A5)·샤드 입출력.

이 파일은 세로 한 줄의 데이터 도구(pbench·derive)에 **바이트 그대로 같은 사본**으로 들어간다(도구끼리 import 하지 않음 —
소스 digest 가 도구마다 따로라서). 두 사본이 같은지는 각 도구 단위 시험 `test_shared_modules_identical` 이 본다.
도구 고유 값(이름·판)은 `from . import TOOL, TOOL_VERSION, CONTRACT_VERSION` 으로만 받는다.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import resource
import sys
import time
import traceback
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION
from ._vendor import keyindex as K
from ._vendor import manifest as M

OUTPUT_TOKEN = "<output>/"
ZSTD_LEVEL = 10
ROWS_PER_SHARD = 50_000  # 샤드 경계 상수(줄 순서 + 이 값만 — 기계·워커와 무관)
ROOT = Path(__file__).resolve().parents[4]
SRC_DIR = Path(__file__).resolve().parents[1]
#: status.json 최상위 예약 키(spine.md §5.4) — 산출 역할 이름과 겹치면 안 됨
RESERVED_STATUS_KEYS = frozenset(
    {
        "state",
        "error_type",
        "exit_code",
        "cached",
        "seconds",
        "failures",
        "traceback",
        "sample",
        "message",
    }
)
RIGHT_LEVELS = ("deny", "poc_only", "allow")


# ───────────────────────────── 실패 ─────────────────────────────


@dataclass
class Finding:
    """precheck·postcheck 항목 하나의 실패 — item = tool.toml [precheck].items 또는 postcheck 검사 이름."""

    item: str
    error: str
    message: str


class Fail(Exception):
    def __init__(
        self,
        error: str,
        message: str,
        item: str | None = None,
        findings: list[Finding] | None = None,
    ):
        super().__init__(message)
        self.error, self.message = error, message
        self.findings = findings or [Finding(item or error, error, message)]


# ───────────────────────────── 샤드 ─────────────────────────────


def dumps(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def write_jsonl_zst(path: Path, rows: Iterable[Any]) -> int:
    buf = io.StringIO()
    n = 0
    for r in rows:
        buf.write(dumps(r))
        buf.write("\n")
        n += 1
    data = zstandard.ZstdCompressor(
        level=ZSTD_LEVEL, threads=0, write_checksum=True, write_content_size=True
    ).compress(buf.getvalue().encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return n


def write_sharded(dir_: Path, rows: list[Any], per_shard: int = ROWS_PER_SHARD) -> list[int]:
    """`<dir>/shard_{idx:06d}.jsonl.zst`. 줄이 0 이면 샤드 0 개(디렉터리도 만들지 않음 — types 공통 「레코드 0 개면 샤드 0 개」)."""
    counts = []
    for i in range(0, len(rows), per_shard):
        counts.append(
            write_jsonl_zst(dir_ / f"shard_{len(counts):06d}.jsonl.zst", rows[i : i + per_shard])
        )
    return counts


def shard_paths(dir_: Path) -> list[Path]:
    return sorted(Path(dir_).glob("shard_*.jsonl.zst"))


def read_lines(path: Path) -> Iterator[tuple[int, str]]:
    """(줄 번호, 줄) — UTF-8 해석 실패는 UnicodeDecodeError 로 올라감(호출자가 jsonl.parse_utf8 로 셈)."""
    with open(path, "rb") as f:
        text = io.TextIOWrapper(
            zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8", newline="\n"
        )
        for i, line in enumerate(text, 1):
            if line.strip():
                yield i, line


def iter_shards(dir_: Path) -> Iterator[dict[str, Any]]:
    for p in shard_paths(dir_):
        for _, line in read_lines(p):
            yield json.loads(line)


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, doc: Any) -> None:
    Path(path).write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


# ───────────────────────────── 입력 산출물 ─────────────────────────────


@dataclass
class Input:
    role: str  # "text[0]" 꼴(목록 역할) 또는 "registry"
    ref: str
    content_id: str
    dir: Path
    manifest: dict[str, Any]

    @property
    def name(self) -> str:
        return str(self.manifest.get("name") or self.dir)

    def params(self) -> dict[str, Any]:
        try:
            return M.read_resolved_config(self.dir / M.RESOLVED_CONFIG_NAME)["body"]["params"]
        except (OSError, M.ManifestError, KeyError):
            return {}

    def measures(self) -> dict[str, Any]:
        p = self.dir / M.MEASURES_NAME
        return read_json(p) if p.is_file() else {}


def art_dir(out: Path, path: str) -> Path:
    if not path.startswith(OUTPUT_TOKEN):
        raise Fail(
            "param_invalid",
            f"산출물 경로가 `{OUTPUT_TOKEN}` 로 시작하지 않습니다: {path!r}",
            "params.schema",
        )
    rel = path[len(OUTPUT_TOKEN) :]
    if rel.startswith("/") or ".." in Path(rel).parts:
        raise Fail(
            "param_invalid", f"산출물 경로가 출력 루트 밖을 가리킵니다: {path!r}", "params.schema"
        )
    return Path(out) / rel


def load_input(
    out: Path, role: str, ref: Mapping[str, Any], *, expect_type: str, consumer_is_sample: bool
) -> Input:
    """inputs.manifest(manifest·type·content_id) + inputs.not_sample. 실패는 Fail."""
    d = art_dir(out, str(ref["path"]))
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except M.ManifestError as e:
        raise Fail(
            "input_missing",
            f"입력 {role}({ref['ref']})의 manifest 를 읽지 못합니다: {e}",
            "inputs.manifest",
        ) from e
    if m is None:
        raise Fail(
            "input_missing",
            f"입력 {role}({ref['ref']})이 없습니다 — {ref['path']} 에 완성된 산출물(manifest)이 없음. 앞 단계를 먼저 돌립니다",
            "inputs.manifest",
        )
    if m.get("content_id") != ref["content_id"]:
        raise Fail(
            "input_missing",
            f"입력 {role}({ref['ref']})의 content_id 가 파라미터와 다릅니다(산출물 {m.get('content_id')} ≠ 파라미터 {ref['content_id']})",
            "inputs.manifest",
        )
    if m.get("type") != expect_type:
        raise Fail(
            "input_missing",
            f"입력 {role}({ref['ref']})의 타입이 {m.get('type')!r} 입니다 — 이 역할은 {expect_type!r} 를 받습니다",
            "inputs.manifest",
        )
    if not consumer_is_sample and M.is_sample_artifact(m, d):
        raise Fail(
            "input_is_sample", input_is_sample_message(str(m.get("name") or d)), "inputs.not_sample"
        )
    return Input(role, str(ref["ref"]), str(ref["content_id"]), d, m)


def input_is_sample_message(name: str) -> str:
    """input_is_sample 문구 — spine manifest.py 의 공용 문안 꼴이되 표본 옵션은 이 도구가 받는 `--limit <N>`(공통 §A5, D2-0191 ①)."""
    return (
        f"입력 `{name}` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. "
        "앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. "
        "표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다"
    )


def find_artifact(out: Path, cid: str) -> Path | None:
    """출력 루트에서 content_id 가 같은 산출물 디렉터리(은퇴한 판 포함). 없으면 None."""
    id12 = cid[len(M.CONTENT_ID_PREFIX) :][: M.ID_DIR_LEN]
    cands = sorted(Path(out).glob(f"[!_]*/[!_]*/{id12}/{M.MANIFEST_NAME}"))
    cands += sorted(Path(out).glob(f"_retired/[!_]*/[!_]*/{id12}/{M.MANIFEST_NAME}"))
    for mp in cands:
        with contextlib.suppress(M.ManifestError, OSError):
            if (M.read_manifest(mp.parent) or {}).get("content_id") == cid:
                return mp.parent
    return None


def parent_dirs(
    out: Path, manifest: Mapping[str, Any], *, type_: str | None = None
) -> list[tuple[str, Path | None]]:
    """manifest.parents 의 (role, 디렉터리|None). type_ 를 주면 그 타입(manifest.type)인 parent 만."""
    res = []
    for p in manifest.get("parents") or []:
        d = find_artifact(out, p["content_id"])
        if type_ is not None:
            if d is None:
                continue
            if (M.read_manifest(d) or {}).get("type") != type_:
                continue
        res.append((p["role"], d))
    return res


def revoked_problems(out: Path, cids: Iterable[str]) -> list[str]:
    """upstream.revoked — 입력과 그 모든 조상의 철회 사건(`_registry/promotions.jsonl` 의 event = revoke)과 계보 확인 실패.

    spine registry.revoked_ancestors 와 같은 규칙(못 찾은 조상은 「철회 없음」이 아님). 장부는 읽기만 한다.
    """
    led = Path(out) / "_registry" / "promotions.jsonl"
    revs: dict[str, str] = {}
    if led.is_file():
        for i, line in enumerate(led.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                return [f"사건 장부가 깨졌습니다: {led}:{i} — 고치지 말고 관리자에게 알립니다"]
            if r.get("event") == "revoke":
                revs[str(r.get("content_id"))] = str(r.get("reason") or "")
    probs: list[str] = []
    seen: set[str] = set()
    queue = list(cids)
    while queue:
        cid = queue.pop(0)
        if cid in seen:
            continue
        seen.add(cid)
        if cid in revs:
            probs.append(f"{cid} 가 철회되었습니다(이유: {revs[cid]})")
        d = find_artifact(out, cid)
        if d is None:
            probs.append(
                f"{cid} 의 manifest 를 찾지 못해 철회 여부를 확인하지 못했습니다(모름 ≠ 철회 없음)"
            )
            continue
        queue += [p["content_id"] for p in (M.read_manifest(d) or {}).get("parents") or []]
    return probs


def rights_of(m: Mapping[str, Any]) -> dict[str, str]:
    r = m.get("rights") or {}
    return {k: r.get(k, "deny") for k in M.RIGHT_ACTIONS}


def rights_min(manifests: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """carries_rights parent 들의 행위별 최솟값(격자 deny < poc_only < allow). parent 가 없으면 모두 allow(제어 산출물)."""
    out = dict.fromkeys(M.RIGHT_ACTIONS, "allow")
    for m in manifests:
        for k, v in rights_of(m).items():
            if RIGHT_LEVELS.index(v) < RIGHT_LEVELS.index(out[k]):
                out[k] = v
    return out


def rights_action_problem(inp: Input, action: str) -> str | None:
    if rights_of(inp.manifest)[action] == "deny":
        return (
            f"입력 {inp.role}({inp.ref})의 권리에서 {action} 가 deny 입니다 — 이 단계는 그 입력을 {action} 용도로 씁니다. "
            "원천 권리(레시피 sources.toml 의 그 원천 항목)는 사람이 정하는 값입니다"
        )
    return None


# ───────────────────────────── 검사 공통 ─────────────────────────────


def output_writable_problem(out: Path) -> str | None:
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}probe-{os.getpid()}"
        probe.mkdir(exist_ok=True)
        probe.rmdir()
    except OSError as e:
        return f"출력 루트 {out} 에 쓸 수 없습니다: {e}"
    return None


def no_absolute_paths_problems(d: Path, out: Path) -> list[str]:
    """산출물 내용 파일(manifest·measures·logs 제외)에 출력 루트·저장소 루트·홈의 절대경로가 없음(공통 §A6)."""
    needles = sorted({str(Path(out).resolve()), str(ROOT), str(Path.home())}, key=len, reverse=True)
    needles = [n for n in needles if len(n) > 1]
    probs = []
    for rel, p in M.content_files(Path(d)):
        data = p.read_bytes()
        if p.name.endswith(".zst"):
            data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
        text = data.decode("utf-8", "replace")
        for n in needles:
            if n in text:
                probs.append(f"{rel}: 절대경로 {n!r} 가 들어 있습니다")
                break
    return probs


def ledger_closure_problems(ledger: Any) -> list[str]:
    """공통 §A4 — in = out + Σ dropped(전체·입력마다)."""
    if not isinstance(ledger, Mapping):
        return ["장부가 객체가 아닙니다"]
    probs = []

    def one(where: str, x: Any) -> None:
        if not isinstance(x, Mapping) or not all(isinstance(x.get(k), int) for k in ("in", "out")):
            probs.append(f"{where}: in·out 이 정수가 아닙니다")
            return
        drop = x.get("dropped") or {}
        if not all(isinstance(v, int) and v >= 0 for v in drop.values()):
            probs.append(f"{where}: dropped 값이 0 이상 정수가 아닙니다")
            return
        if x["in"] != x["out"] + sum(drop.values()):
            probs.append(f"{where}: in {x['in']} ≠ out {x['out']} + Σdropped {sum(drop.values())}")

    one("전체", ledger)
    byi = ledger.get("by_input") or {}
    for k, v in byi.items():
        one(f"by_input[{k}]", v)
    if byi:
        for k in ("in", "out"):
            if sum(v.get(k, 0) for v in byi.values() if isinstance(v, Mapping)) != ledger.get(k):
                probs.append(f"전체 {k} ≠ 입력별 {k} 의 합")
    return probs


def common_postcheck(d: Path, measure_names: Iterable[str]) -> list[Finding]:
    """artifact.measures_present · artifact.resolved_config · artifact.files_listed(manifest 가 있으면 재해시 대조)."""
    f: list[Finding] = []
    mp = Path(d) / M.MEASURES_NAME
    if not mp.is_file():
        f.append(
            Finding("artifact.measures_present", "postcheck_failed", "measures.json 이 없습니다")
        )
    else:
        got = read_json(mp)
        miss = [n for n in measure_names if n not in got]
        if miss:
            f.append(
                Finding(
                    "artifact.measures_present",
                    "postcheck_failed",
                    f"measures.json 에 없는 이름: {miss}",
                )
            )
    try:
        rc = M.read_resolved_config(Path(d) / M.RESOLVED_CONFIG_NAME)
        bad = M.check_resolved_body(rc["body"])
        if bad:
            f.append(Finding("artifact.resolved_config", "postcheck_failed", "; ".join(bad)))
    except (OSError, M.ManifestError) as e:
        f.append(
            Finding(
                "artifact.resolved_config",
                "postcheck_failed",
                f"resolved_config.yaml 을 읽지 못합니다: {e}",
            )
        )
    if (Path(d) / M.MANIFEST_NAME).is_file():
        bad = M.verify_dir(Path(d))
        if bad:
            f.append(Finding("artifact.files_listed", "postcheck_failed", "; ".join(bad[:5])))
    return f


def peak_rss_mb() -> float:
    """이 프로세스(+끝난 자식)의 최대 상주 메모리(MB). 데이터 도구는 하위 프로세스를 띄우지 않는다."""
    s = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    c = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(s, c) / 1024.0, 1)


# ───────────────────────────── 표본 외삽(공통 §A3 ③, D2-0194) ─────────────────────────────

#: 입력을 읽기 전 프로세스 메모리(MB) — run_protocol 이 precheck 전에 잰다(파이썬·의존 import 몫)
BASE_RSS_MB: float | None = None


def upstream_basis(inputs: Iterable[Input]) -> tuple[float, str] | None:
    """표본 입력들의 `<생산 도구>.extrapolated_full.basis` 중 **최대 ratio 와 그 입력의 `by`**.

    ratio 가 같으면 앞 입력. 입력의 `by` 가 문자열이 아니면 빈 글(호출 쪽이 자기 이름으로 대신함).
    표본 산출물이 없거나 ratio 가 없으면 None."""
    got: list[tuple[float, str]] = []
    for i in inputs:
        if not M.is_sample_artifact(i.manifest, i.dir):
            continue
        tool = str((i.manifest.get("producer") or {}).get("tool") or "")
        ef = i.measures().get(f"{tool}.extrapolated_full")
        if (
            isinstance(ef, Mapping)
            and isinstance(ef.get("basis"), Mapping)
            and isinstance(ef["basis"].get("ratio"), int | float)
        ):
            by = ef["basis"].get("by")
            got.append((ef["basis"]["ratio"], by if isinstance(by, str) else ""))
    if not got:
        return None
    best = got[0]
    for g in got[1:]:
        if g[0] > best[0]:
            best = g
    return best


def upstream_ratio(inputs: Iterable[Input]) -> float | None:
    """표본 입력들의 `<생산 도구>.extrapolated_full.basis.ratio` 최댓값(없으면 None)."""
    b = upstream_basis(inputs)
    return None if b is None else b[0]


def sample_measures(
    *,
    prefix: str,
    sample: dict[str, Any] | None,
    inputs: list[Input],
    by: str,
    memory_rule: str,
    t0: float,
    fixed_seconds: float | None = None,
    fixed_rss_mb: float | None = None,
    now: float | None = None,
    rss_mb: float | None = None,
    by_from_upstream: bool = False,
) -> dict[str, Any]:
    """`<도구>.sample`·`extrapolated_full`·`wall_seconds`·`peak_rss_mb` — 외삽 꼴 하나(공통 §A3 ③).

    시간만 선형. `fixed_seconds` 를 주면(D2-0231) 그 시각까지의 고정 몫은 비율을 곱하지 않고,
    그 뒤만 곱한다. 주지 않으면 판 1 셈(표본 시간 × ratio) 그대로.
    `by_from_upstream` 을 켜면 입력이 표본일 때(inherited) `basis.by` 를 최대 ratio 를 낸 상류 입력의 `by` 로
    둔다(없으면 `by` 인자 그대로). 꺼져 있으면 `by` 인자 그대로.
    메모리는 streaming = 표본 peak 그대로, holds_units 는 고정 몫이 있으면 fixed_rss 부터, 없으면 base 부터.
    입력이 표본이면(하류 단계) ratio 를 상류 표본 산출물에서 이어받고 inherited = true, 상류에 값이 없으면 null + no_extrapolation.
    `now`·`rss_mb` 는 시계·메모리 주입(시험). 없으면 지금 시각·이 프로세스의 최대 메모리."""
    wall = round((time.monotonic() if now is None else now) - t0, 3)
    rss = peak_rss_mb() if rss_mb is None else float(rss_mb)
    base = BASE_RSS_MB if BASE_RSS_MB is not None else rss
    out: dict[str, Any] = {
        f"{prefix}.wall_seconds": wall,
        f"{prefix}.peak_rss_mb": rss,
        f"{prefix}.sample": None,
        f"{prefix}.extrapolated_full": None,
    }
    if sample is None:
        return out
    sample = dict(sample)
    inherited = any(M.is_sample_artifact(i.manifest, i.dir) for i in inputs)
    ratio: float | None
    if inherited:
        basis_up = upstream_basis(inputs)
        ratio = None if basis_up is None else basis_up[0]
        if by_from_upstream and basis_up is not None and basis_up[1]:
            by = basis_up[1]
        if ratio is None:
            sample["no_extrapolation"] = (
                "입력이 표본인데 상류 표본 산출물에 외삽 비율(extrapolated_full.basis.ratio)이 없음"
            )
    else:
        ratio = sample["units_in"] / sample["units_taken"] if sample.get("units_taken") else None
        if ratio is None:
            sample["no_extrapolation"] = "표본 단위가 0 이라 비율을 낼 수 없음"
    out[f"{prefix}.sample"] = sample
    if ratio is not None:
        if fixed_seconds is None:
            wall_full = wall * ratio
            peak = rss if memory_rule == "streaming" else base + (rss - base) * ratio
            fixed: dict[str, float] = {}
        else:
            fs = float(fixed_seconds)
            fr = float(base if fixed_rss_mb is None else fixed_rss_mb)
            wall_full = max(wall, fs + max(0.0, wall - fs) * ratio)
            peak = rss if memory_rule == "streaming" else max(rss, fr + (rss - fr) * ratio)
            fixed = {"fixed_seconds": round(fs, 3), "fixed_rss_mb": round(fr, 1)}
        out[f"{prefix}.extrapolated_full"] = {
            "basis": {"by": by, "ratio": ratio, "inherited": inherited},
            "wall_seconds": round(wall_full, 3),
            "peak_rss_mb": round(peak, 1),
            "memory_rule": memory_rule,
            **fixed,
            "base_rss_mb": round(base, 1),
        }
    return out


# ───────────────────────────── 산출물 쓰기 ─────────────────────────────


def resolved_body(
    *, role: str, command: str, params: Mapping[str, Any], cache_ignore: Iterable[str]
) -> dict[str, Any]:
    ign = sorted(cache_ignore)
    return {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": command,
        "contract_version": CONTRACT_VERSION,
        "params": {k: v for k, v in params.items() if k not in ign},
        "params_hash_excludes": ign,
        "parents_in_run": {},
    }


def derivation_key(body: Mapping[str, Any], parents: list[dict[str, str]]) -> str:
    return M.derivation_key(
        parents=parents,
        params_hash=M.params_hash(body["params"]),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions={"zstandard": zstandard.__version__},
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )


def cached(out: Path, key: str, name: str) -> Path | None:
    """output.by_key — 같은 derivation_key 의 완성본(재해시 검증 뒤). 검증 실패는 artifact_check_failed."""
    hit, _how = K.lookup(out, key, tool=TOOL, name=name)
    if hit is None:
        return None
    bad = M.verify_dir(hit)
    if bad:
        raise Fail(
            "artifact_check_failed",
            f"재사용하려던 완성본 {hit} 이 manifest 와 다릅니다: {'; '.join(bad[:3])}",
            "output.by_key",
        )
    return hit


@dataclass
class Outcome:
    """한 산출 역할의 결과물 — 도구가 내용 파일을 tmp 에 쓰고, 틀이 postcheck → manifest → commit 을 한다."""

    role: str
    type_: str
    name: str
    body: dict[str, Any]
    parents: list[dict[str, str]]
    rights: dict[str, str]
    write: Callable[[Path], None]  # 내용 파일을 쓴다
    postcheck: Callable[[Path], list[Finding]]
    key: str = ""
    path: Path | None = None
    was_cached: bool = False
    extra_logs: dict[str, Any] = field(default_factory=dict)


def commit(
    out: Path,
    oc: Outcome,
    *,
    measures: Mapping[str, Any],
    meaning: Mapping[str, Any],
    argv: list[str],
    bundle: Mapping[str, Any],
    command: str,
    ignored: Mapping[str, Any],
) -> Path:
    # 실패하면 _tmp-<uuid>/ 를 남긴다(ArtifactWriter 규약 — 사람이 보고 치움). manifest 가 없어 읽는 쪽에는 없는 것.
    w = M.ArtifactWriter(out, tool=TOOL, name=oc.name)
    oc.write(w.path)
    M.write_resolved_config(w.path, body=oc.body)
    write_json(w.path / M.MEASURES_NAME, dict(measures))
    found = oc.postcheck(w.path)
    if found:
        raise Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    recipe = bundle.get("recipe")
    recipe = recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
    origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
    M.write_run_context(
        w.path,
        argv=argv,
        recipe=recipe,
        origin=origin,
        paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored=dict(ignored) or None,
    )
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(meaning))
    for fname, doc in oc.extra_logs.items():
        write_json(w.path / M.LOGS_DIR / fname, doc)
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": oc.key,
            "name": oc.name,
            "type": oc.type_,
            "provenance_class": "derived",
            "parents": oc.parents,
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": {"zstandard": zstandard.__version__},
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(oc.body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": oc.rights,
            "measures": M.MEASURES_NAME,
        }
    )
    K.record(out, oc.key, final)
    return final


# ───────────────────────────── 명령 줄 ─────────────────────────────


def write_status(run_dir: Path, sample: bool, doc: Mapping[str, Any]) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    p = run_dir / ("status.sample.json" if sample else "status.json")
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, p)


def failure_rows(
    findings: list[Finding], errors: Mapping[str, Mapping[str, Any]]
) -> list[dict[str, str]]:
    return [
        {
            "item": x.item,
            "error": x.error,
            "message": x.message,
            "recovery": str((errors.get(x.error) or errors["internal_error"])["recovery"]),
        }
        for x in findings
    ]


def run_protocol(
    argv: list[str] | None,
    *,
    commands: Mapping[str, Callable[..., dict[str, Any]]],
    precheck: Callable[[str, dict[str, Any], Path], list[Finding]],
    errors: Mapping[str, Mapping[str, Any]],
    dev: Mapping[str, Callable[[list[str]], int]],
) -> int:
    """`python -m pmodel_<도구> <명령> --params P --out O --run-dir R [--corpus-dir C] [--precheck-only]` · 개발 명령."""
    import argparse  # noqa: PLC0415 — 명령 줄에서만

    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in dev:
        return dev[args[0]](args[1:])
    t0 = time.monotonic()
    ap = argparse.ArgumentParser(prog=f"pmodel_{TOOL}")
    ap.add_argument("command", choices=sorted(commands))
    ap.add_argument("--params", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--corpus-dir")
    ap.add_argument("--precheck-only", action="store_true")
    a = ap.parse_args(args)
    out = Path(a.out).resolve()
    try:
        bundle = read_json(Path(a.params))
    except (OSError, ValueError) as e:
        print(f"{TOOL}: param_invalid: 파라미터 파일을 읽지 못합니다 — {e}", file=sys.stderr)
        return 2
    raw = bundle.get("params") if isinstance(bundle, dict) else None
    if not isinstance(raw, dict):
        print(f"{TOOL}: param_invalid: 파라미터 파일에 params 객체가 없습니다", file=sys.stderr)
        return 2
    sample = raw.get("limit") is not None or raw.get("sample") is not None
    run_dir = Path(a.run_dir)

    def fail(findings: list[Finding], tb: str | None = None) -> int:
        first = findings[0].error
        code = int((errors.get(first) or errors["internal_error"])["exit"])
        rows = failure_rows(findings, errors)
        if a.precheck_only:  # 시작 전 검사만: status.json 대신 실패 기록(공통 §A1, D2-0194 ⑦) — 완료 판정에는 쓰지 않음
            run_dir.mkdir(parents=True, exist_ok=True)
            write_json(
                run_dir / "precheck.json",
                {"error_type": first, "exit_code": code, "failures": rows},
            )
        else:
            doc: dict[str, Any] = {
                "state": "failed",
                "error_type": first,
                "exit_code": code,
                "message": findings[0].message,
                "failures": rows,
                "cached": {},
                "seconds": round(time.monotonic() - t0, 3),
            }
            if tb:
                doc["traceback"] = tb
            write_status(run_dir, sample, doc)
        for r in rows:
            print(
                f"{TOOL}: {r['error']} [{r['item']}]: {r['message']}\n  → {r['recovery']}",
                file=sys.stderr,
            )
        return code

    global BASE_RSS_MB
    BASE_RSS_MB = peak_rss_mb()
    try:
        found = precheck(a.command, raw, out)
        if found:
            return fail(found)
        if a.precheck_only:
            print(
                f"{TOOL} {a.command}: 시작 전 검사 통과 — 같은 명령을 --precheck-only 없이 돌립니다"
            )
            return 0
        res = commands[a.command](raw=raw, out=out, bundle=bundle, argv=[TOOL, *args], t0=t0)
        write_status(
            run_dir,
            sample,
            {
                "state": "completed",
                "error_type": None,
                "exit_code": 0,
                **res,
                "seconds": round(time.monotonic() - t0, 3),
            },
        )
        roles = ", ".join(f"{k}={v}" for k, v in res.items() if k != "cached")
        print(f"{TOOL} {a.command}: 끝 — {roles}")
        return 0
    except Fail as e:
        return fail(e.findings)
    except OSError as e:
        import errno  # noqa: PLC0415

        if e.errno == errno.ENOSPC:
            return fail([Finding("output", "disk_full", f"디스크가 가득 찼습니다: {e}")])
        return fail(
            [Finding("internal", "internal_error", f"{type(e).__name__}: {e}")],
            traceback.format_exc(),
        )
    except Exception as e:  # noqa: BLE001 — 분류 안 된 예외는 도구 결함으로
        return fail(
            [Finding("internal", "internal_error", f"{type(e).__name__}: {e}")],
            traceback.format_exc(),
        )
