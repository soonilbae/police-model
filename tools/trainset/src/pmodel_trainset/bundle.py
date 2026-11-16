# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(V·P)
"""검증기 묶음(`verifiers` 명령 — 계약 §3.2·§4·§6) — 도구 안 사본 `_vendor/pmodel_verify`(판 고정 기계 사본)에서 `verifiers.json` 을 짓고 다시 검사한다.

verifiers.json = {verify_version, tree_digest, verifiers[{ref, family, sha256, deps[], answer_format}], aliases{<갈래>: [ref…]},
                  probes{<ref>: {n, by_kind{correct, wrong, boundary, adversarial}: {n, pass}}}}
입력 없음 — 내용은 사본 바이트에서만 정해진다(같은 사본이면 바이트가 같다).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from ._vendor import pmodel_verify as V
from ._vendor.pmodel_verify import probes as P
from ._vendor.pmodel_verify.registry import module_sha256

FILE = "verifiers.json"
VENDOR_DIR = Path(V.__file__).resolve().parent
_HEAD1 = re.compile(rb"^# vendored from: (\S+)\n")
_HEAD2 = re.compile(rb"^# sha256: ([0-9a-f]{64})\n")
_MODULE = {
    "qa-roundtrip-1": "qa_roundtrip.py",
    "qa-roundtrip-2": "qa_roundtrip2.py",
    "exact-1": "exact.py",
    "set-f1-1": "set_f1.py",
    "issue-1": "issue.py",
    "mrc-1": "mrc.py",
    "mcq-1": "mcq.py",
    "format-1": "format_check.py",
}


def vendored_meta() -> dict[str, Any]:
    return json.loads((VENDOR_DIR / "VENDORED.json").read_text(encoding="utf-8"))


def probe_results() -> dict[str, dict[str, Any]]:
    """검증기마다 사전 검증 셋을 돌린 결과 {ref: {n, by_kind, failed}}."""
    return {ref: P.run(ref, V.REGISTRY) for ref in sorted(V.REGISTRY)}


def build(results: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    res = results if results is not None else probe_results()
    return {
        "verify_version": V.VERIFY_VERSION,
        "tree_digest": vendored_meta()["tree_digest"],
        "verifiers": [
            {
                "ref": ref,
                "family": info.family,
                "sha256": info.source_sha256,
                "deps": list(info.deps),
                "answer_format": info.answer_format,
            }
            for ref, info in sorted(V.REGISTRY.items())
        ],
        "aliases": {k: list(v) for k, v in sorted(V.ALIASES.items())},
        "probes": {ref: {"n": r["n"], "by_kind": r["by_kind"]} for ref, r in sorted(res.items())},
    }


def probe_failures(results: dict[str, dict[str, Any]]) -> list[str]:
    """실패한 사전 검증 항목(사람용 — status 메시지)."""
    out = []
    for ref, r in sorted(results.items()):
        for f in r.get("failed") or []:
            out.append(
                f"{ref}#{f['index']}: {f['why']}" + (f" ({f['note']})" if f.get("note") else "")
            )
    return out


def vendored_problems() -> list[str]:
    """사본 무결성(엔진 설계 §E7.1 ① 과 같은 판정 — 머리 sha = 본문 sha, 파일 집합 = VENDORED.json, tree_digest 재계산)."""
    meta = vendored_meta()
    files: dict[str, str] = meta.get("files", {})
    have = {
        p.relative_to(VENDOR_DIR).as_posix()
        for p in VENDOR_DIR.rglob("*.py")
        if "__pycache__" not in p.parts
    }
    out: list[str] = []
    if have != set(files):
        out.append(
            f"사본 파일 집합이 VENDORED.json 과 다름 — 남는 {sorted(have - set(files))} · 빠진 {sorted(set(files) - have)}"
        )
    bodies: dict[str, str] = {}
    for rel in sorted(have & set(files)):
        data = (VENDOR_DIR / rel).read_bytes()
        m1 = _HEAD1.match(data)
        m2 = _HEAD2.match(data[m1.end() :]) if m1 else None
        if not m1 or not m2:
            out.append(f"{rel}: 사본 머리 두 줄이 없음")
            continue
        body = data[m1.end() + m2.end() :]
        bodies[rel] = hashlib.sha256(body).hexdigest()
        if bodies[rel] != m2.group(1).decode() or bodies[rel] != files[rel]:
            out.append(f"{rel}: 본문 sha256 이 머리·VENDORED.json 과 다름(사본을 손으로 고침)")
    blob = json.dumps(bodies, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if not out and hashlib.sha256(blob.encode("utf-8")).hexdigest() != meta.get("tree_digest"):
        out.append("tree_digest 가 사본 몸들로 다시 센 값과 다름")
    return out


def same_as_vendored(doc: dict[str, Any]) -> list[str]:
    """trainset.vendored_same — 묶음이 이 도구 안 사본과 같은 판·같은 지문인지(사본 무결성 포함)."""
    out = vendored_problems()
    meta = vendored_meta()
    if doc.get("verify_version") != meta.get("version") or meta.get("version") != V.VERIFY_VERSION:
        out.append(
            f"판이 갈림 — 묶음 {doc.get('verify_version')} · 사본 VENDORED.json {meta.get('version')} · 사본 상수 {V.VERIFY_VERSION}"
        )
    if doc.get("tree_digest") != meta.get("tree_digest"):
        out.append("묶음 tree_digest ≠ 사본 VENDORED.json tree_digest")
    got = {v.get("ref"): v for v in doc.get("verifiers") or []}
    if set(got) != set(V.REGISTRY):
        out.append(f"묶음 검증기 집합 {sorted(got)} ≠ 사본 등록표 {sorted(V.REGISTRY)}")
    for ref, info in sorted(V.REGISTRY.items()):
        mod = _MODULE.get(ref)
        if mod is None:
            out.append(f"{ref}: 정의 모듈을 모름(bundle._MODULE 에 행을 더함)")
            continue
        sha = module_sha256(VENDOR_DIR / mod, info.deps)  # 사본 파일에서 독립으로 다시 셈
        v = got.get(ref) or {}
        if v.get("sha256") != sha or sha != info.source_sha256:
            out.append(f"{ref}: 묶음 sha ≠ 사본 파일에서 다시 센 sha")
        if v.get("deps") != list(info.deps):
            out.append(f"{ref}: 묶음 deps {v.get('deps')} ≠ 사본 DEPS {list(info.deps)}")
    return out
