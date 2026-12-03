# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, N803 — 모듈 한 글자 별칭(F·M·R), Loaded 를 L 로
"""입력 읽기 — 기록 샤드·표본 고르기·체크포인트 선언·검증기 묶음·근거 조 글(docs/tools/respgen.md §4·§7·§8)."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import rewrite as R
from ._vendor import manifest as M
from .params import RespgenParams

ROOT = F.ROOT
LOCK = Path("containers/infer-vllm/uv.lock")
TYPES = {"records": "sft_jsonl", "model": "checkpoint_hf", "verifier": "verifier"}
EVIDENCE_TYPE = "clean_text_jsonl"


def sample_key(seed: int, rid: str) -> str:
    """표본·분포 격차 표본의 순서 열쇠 sha256(rw:<seed>:<id>)(§7)."""
    return hashlib.sha256(f"rw:{seed}:{rid}".encode()).hexdigest()


@dataclass
class Loaded:
    p: RespgenParams
    records: F.Input
    model: F.Input
    verifier: F.Input
    evidence: list[F.Input] = field(default_factory=list)
    ckpt: dict[str, Any] = field(default_factory=dict)
    bundle: dict[str, Any] = field(default_factory=dict)

    @property
    def sample(self) -> bool:
        return self.p.limit is not None

    @property
    def records_is_sample(self) -> bool:
        return M.is_sample_artifact(self.records.manifest, self.records.dir)


def _input(out: Path, role: str, ref: Mapping[str, Any], want: str, sample: bool) -> F.Input:
    d = F.art_dir(out, str(ref["path"]))
    try:
        m = M.read_manifest(d) if d.is_dir() else None
    except M.ManifestError:
        m = None
    if m is not None and m.get("type") != want:
        raise F.Fail(
            "input_invalid",
            f"입력 {role}({ref['ref']})의 타입이 {m.get('type')!r} 입니다 — 이 역할은 {want!r} 하나만 받습니다",
            "inputs.types",
        )
    return F.load_input(out, role, ref, expect_type=want, consumer_is_sample=sample)


def load(p: RespgenParams, out: Path) -> tuple[Loaded | None, list[F.Finding]]:
    """inputs.manifest · inputs.not_sample · inputs.types — 모든 입력을 한 번에 보고 실패를 모두 모음."""
    found: list[F.Finding] = []
    got: dict[str, F.Input] = {}
    s = p.limit is not None
    for role, want in TYPES.items():
        try:
            got[role] = _input(out, role, getattr(p, role).model_dump(), want, s)
        except F.Fail as e:
            found += e.findings
    ev: list[F.Input] = []
    for i, ref in enumerate(p.evidence or []):
        try:
            ev.append(_input(out, f"evidence[{i}]", ref.model_dump(), EVIDENCE_TYPE, s))
        except F.Fail as e:
            found += e.findings
    if found:
        return None, found
    L = Loaded(p, got["records"], got["model"], got["verifier"], ev)
    try:
        L.ckpt = F.read_json(L.model.dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        found.append(
            F.Finding(
                "inputs.types", "input_invalid", f"model 의 checkpoint.json 을 읽지 못합니다: {e}"
            )
        )
    try:
        L.bundle = F.read_json(L.verifier.dir / "verifiers.json")
    except (OSError, ValueError) as e:
        found.append(
            F.Finding(
                "inputs.types", "input_invalid", f"verifier 의 verifiers.json 을 읽지 못합니다: {e}"
            )
        )
    return (None if found else L), found


# ── 기록 ──────────────────────────────────────────────────────────────────────


def record_shards(records: F.Input) -> list[Path]:
    return F.shard_paths(records.dir / "records")


def iter_records(records: F.Input) -> Iterator[tuple[int, dict[str, Any]]]:
    """(입력 샤드 번호, 기록) — 샤드 순·줄 순(= id 순)."""
    for k, sh in enumerate(record_shards(records)):
        for _, line in F.read_lines(sh):
            yield k, json.loads(line)


def selected_ids(
    records: F.Input, limit: int | None, seed: int, input_is_sample: bool
) -> set[str] | None:
    """표본 실행이면 고른 id 집합(sha256(rw:<seed>:<id>) 순 앞 limit — 입력이 표본이면 그 전부), 아니면 None(전부)."""
    if limit is None or input_is_sample:
        return None
    keys = sorted((sample_key(seed, r["id"]), r["id"]) for _, r in iter_records(records))
    return {rid for _, rid in keys[:limit]}


# ── 모델 ──────────────────────────────────────────────────────────────────────


def ckpt_repo_revision(ckpt: Mapping[str, Any]) -> tuple[str | None, str | None]:
    src = ckpt.get("source") or {}
    return src.get("repo"), src.get("revision")


def rewriter_matches(p: RespgenParams, ckpt: Mapping[str, Any]) -> bool:
    """받은 체크포인트(source.repo·revision)가 재작성 모델 항목(rewriter_entry)의 repo·revision 과 같은가(감사 QW2 — 항목 하나만 받음)."""
    repo, rev = ckpt_repo_revision(ckpt)
    e = p.rewriter_entry
    return bool(repo) and e.repo == repo and e.revision == rev


def model_identity(L: Loaded) -> dict[str, Any]:
    repo, rev = ckpt_repo_revision(L.ckpt)
    return {
        "name": L.p.rewriter if rewriter_matches(L.p, L.ckpt) else None,
        "repo": repo,
        "revision": rev,
        "content_id": L.model.content_id,
    }


# ── 엔진 판 ───────────────────────────────────────────────────────────────────


def lock_versions(root: Path = ROOT) -> dict[str, str | None] | None:
    """containers/infer-vllm/uv.lock 의 vllm·torch·transformers 판. 잠금 파일이 없으면 None."""
    p = root / LOCK
    if not p.is_file():
        return None
    d = tomllib.loads(p.read_text(encoding="utf-8"))
    got = {x["name"]: x.get("version") for x in d.get("package", [])}
    return {k: got.get(k) for k in ("vllm", "torch", "transformers")}


def installed_versions() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for k in ("vllm", "torch", "transformers"):
        try:
            out[k] = importlib.metadata.version(k)
        except importlib.metadata.PackageNotFoundError:
            out[k] = None
    return out


def base_version(v: str | None) -> str | None:
    return v.split("+", 1)[0] if v else v  # torch 2.13.0+cu130 → 2.13.0(잠금은 로컬 꼬리표 없이)


def engine_versions(p: RespgenParams) -> dict[str, str]:
    """derivation_key 재료 — 실엔진은 설치된 판(시작 전 검사가 잠금과 같음을 확인), 가짜는 가짜 판(+고장 손잡이).
    판 4 보강 2(§28): 끝점 엔진(openai_http)은 전송 규칙 판을 더함 · 교사 모드의 학생 토크나이저가 가짜면(가짜 엔진·손잡이) student 칸.
    학생 없는 run 은 판 4 그대로(칸을 더하지 않음)."""
    from .engines.fake import FAKE_STUDENT_ENV, FAKE_STUDENT_VERSION, FakeEngine  # noqa: PLC0415

    if p.engine == "fake":
        v = FakeEngine(batch=p.batch, seed=p.seed).versions()
    else:
        v = {k: str(x) for k, x in installed_versions().items()}
        if p.engine == "openai_http":
            from .served import CLIENT_VERSION  # noqa: PLC0415

            v["openai_http"] = CLIENT_VERSION
    if getattr(p, "student", None) is not None and (
        p.engine == "fake" or os.environ.get(FAKE_STUDENT_ENV) == "1"
    ):
        v["student"] = FAKE_STUDENT_VERSION
    return v


# ── 근거 조 글 ────────────────────────────────────────────────────────────────


def lookup_needed(L: Loaded, ids: set[str] | None) -> dict[str, set[str]]:
    """근거 ②(정제 문서 조 글)가 필요한 대상 기록의 {source_doc_id: {unit_key}}."""
    need: dict[str, set[str]] = {}
    for _, r in iter_records(L.records):
        if ids is not None and r["id"] not in ids:
            continue
        if R.spec_of(r) is not None and R.evidence_kind(r) == "lookup":
            doc, uk = R.lookup_key(r)
            need.setdefault(doc, set()).add(uk)
    return need


def article_texts(L: Loaded, need: Mapping[str, set[str]]) -> dict[tuple[str, str], str]:
    """{(doc, unit_key): 조 글} — 근거 입력을 한 번 훑어 필요한 문서만(메모리는 필요한 조 글만)."""
    out: dict[tuple[str, str], str] = {}
    for inp in L.evidence:
        for doc in F.iter_shards(inp.dir / "documents"):
            uks = need.get(doc.get("id"))
            if not uks:
                continue
            for uk in uks:
                t = R.article_text(str(doc.get("text") or ""), uk)
                if t is not None:
                    out[(doc["id"], uk)] = t
    return out
