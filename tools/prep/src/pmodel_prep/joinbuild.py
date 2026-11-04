# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 별칭과 본문 없는 CLI 진행 출력
"""승인된 학습 문서에서 빈도 사전을 만든다. 본문은 출력하지 않는다."""

from __future__ import annotations

import collections
import csv
import hashlib
import json
import re
import resource
from pathlib import Path

import yaml

from ._vendor import manifest as M
from .shards import iter_shards


def _root(path: Path) -> Path:
    for candidate in (*path.resolve().parents, Path.cwd()):
        if (candidate / "pmodel.toml").is_file():
            return candidate.resolve()
    raise ValueError("input_invalid: project root missing")


def _write_once(path: Path, data: bytes) -> None:
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("input_invalid: existing dictionary or provenance differs")
        return
    with path.open("xb") as stream:
        stream.write(data)


def main(args) -> int:
    try:
        return build(args)
    except (ValueError, OSError, KeyError, TypeError, MemoryError, M.ManifestError):
        print(
            "input_invalid: dictionary build rejected; check approved inputs, exclusions and destination"
        )
        return 2


def build(args) -> int:
    params_path = Path(args.params)
    root = _root(params_path)
    params = json.loads(params_path.read_text(encoding="utf-8"))
    if (
        set(params) - {"inputs", "exclude_ids", "min_frequency"}
        or not isinstance(params.get("inputs"), list)
        or not params["inputs"]
        or not isinstance(params.get("exclude_ids"), list)
        or any(not isinstance(v, str) for v in params["exclude_ids"])
    ):
        raise ValueError("invalid params")
    minimum = params.get("min_frequency")
    if minimum is None:
        config = yaml.safe_load((root / "recipes/police/config/clean.yaml").read_text())
        minimum = config["clean"]["page_join"]["min_frequency"]
    if type(minimum) is not int or minimum < 1:
        raise ValueError("invalid minimum")
    available = next(
        int(line.split()[1]) * 1024
        for line in Path("/proc/meminfo").read_text().splitlines()
        if line.startswith("MemAvailable:")
    )
    if available < 32 * 1024**3:
        raise ValueError("resource: less than 32 GiB available")
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    ceiling = min(8 * 1024**3, hard) if hard != resource.RLIM_INFINITY else 8 * 1024**3
    resource.setrlimit(
        resource.RLIMIT_AS,
        (min(soft, ceiling) if soft != resource.RLIM_INFINITY else ceiling, hard),
    )
    excluded = set(params["exclude_ids"])
    evaluation = root / "work/prep-v2/human-review/agent-labels-page-joins.csv"
    if evaluation.exists():
        with evaluation.open(encoding="utf-8", newline="") as stream:
            required = {row["doc"] for row in csv.DictReader(stream)}
        if not required <= excluded:
            raise ValueError("evaluation document exclusions missing")
    destination = Path(args.destination).resolve()
    if (
        not destination.is_relative_to(root)
        or destination.is_relative_to(root / "output")
        or any(destination.is_relative_to(root / p) for p in ("corpus", ".git"))
    ):
        raise ValueError("destination outside writable workspace")
    paths = [Path(value) for value in params["inputs"]]
    if any(not p.is_absolute() for p in paths) or len(set(paths)) != len(paths):
        raise ValueError("inputs must be unique absolute paths")
    words: collections.Counter[str] = collections.Counter()
    total = 0
    provenance = []
    validated = []
    for path in sorted(paths):
        if not path.resolve().is_relative_to(root / "output") or path.is_symlink():
            raise ValueError("not an output artifact")
        manifest_path = path / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        # Reject evaluation sources before reading any document shards.
        resolved = M.read_resolved_config(path / "resolved_config.yaml")
        metadata = (
            json.dumps({"manifest": manifest, "resolved": resolved}, ensure_ascii=False).lower()
            + str(path).lower()
        )
        if any(
            tag in metadata
            for tag in (
                "heldout",
                "holdout",
                "police_exam_2026",
                "polqa-v1",
                "exam-2026",
                "exam_2026",
                "evaluation",
                "eval-only",
                "eval_only",
            )
        ):
            raise ValueError("evaluation source forbidden")
        if (
            manifest.get("type") not in ("text_jsonl", "md_docs", "clean_text_jsonl")
            or manifest.get("rights", {}).get("train") != "allow"
        ):
            raise ValueError("input type or rights forbidden")
        aliases = json.loads((path.parent / "_aliases.json").read_text())["aliases"]
        if not any(
            row.get("alias") == "approved"
            and row.get("revoked") is False
            and row.get("content_id") == manifest["content_id"]
            for row in aliases
        ):
            raise ValueError("not actively approved")
        if M.verify_dir(path) or M.content_id(path) != manifest["content_id"]:
            raise ValueError("artifact checksum mismatch")
        validated.append((path, manifest_path, manifest))
    for path, manifest_path, manifest in validated:
        documents = removed = policy_excluded = 0
        for document in iter_shards(path / "documents"):
            if document["id"] in excluded:
                removed += 1
                continue
            labels = document.get("labels") or {}
            triage = document.get("triage") or {}
            metadata_triage = (document.get("metadata") or {}).get("triage") or {}
            if (
                any(block.get("exclude_reason") for block in (labels, triage, metadata_triage))
                or any(
                    block.get("train_policy") in ("deny", "exclude_doc")
                    for block in (document, labels, triage, metadata_triage)
                )
                or document.get("attributes", {}).get("pmodel__prep__reserved_doc")
            ):
                policy_excluded += 1
                continue
            text = document.get("text", document.get("md"))
            if not isinstance(text, str):
                raise ValueError("document text missing")
            for match in re.finditer(r"[가-힣]{2,24}", text):
                words[match[0]] += 1
                total += 1
            documents += 1
        print(
            json.dumps(
                {
                    "input_completed": len(provenance) + 1,
                    "dictionary_types": len(words),
                    "documents": documents,
                }
            ),
            flush=True,
        )
        provenance.append(
            {
                "content_id": manifest["content_id"],
                "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                "path": str(path.relative_to(root)),
                "documents": documents,
                "excluded_documents": removed,
                "policy_excluded_documents": policy_excluded,
                "rights": manifest["rights"],
            }
        )
    keep = {word for word, count in words.items() if count >= minimum}
    for word in tuple(keep):
        for cut in range(1, len(word)):
            if word[:cut] in words:
                keep.add(word[:cut])
            if word[cut:] in words:
                keep.add(word[cut:])
    data = (
        f"# total_tokens={total}\n# min_frequency={minimum}\nword\tcount\n"
        + "".join(f"{word}\t{words[word]}\n" for word in sorted(keep))
    ).encode("utf-8")
    record = {
        "rule_version": "pagejoin-frequency-1",
        "input_scope": "Explicit approved train=allow inputs only; poc_only inputs excluded; differs from H21 exploratory input scope",
        "input_count": len(validated),
        "inputs": provenance,
        "exclude_ids_sha256": hashlib.sha256(
            ("\n".join(sorted(excluded)) + "\n").encode()
        ).hexdigest(),
        "excluded_ids_count": len(excluded),
        "total_tokens": total,
        "dictionary_types": len(keep),
        "uncompressed_dictionary_types": len(words),
        "compression_guarantee": "All words meeting cutoff and every existing prefix/suffix retained; counts and original total_tokens unchanged. Decisions identical for policy min_frequency >= cutoff.",
        "min_frequency": minimum,
        "dictionary_sha256": hashlib.sha256(data).hexdigest(),
    }
    sidecar = destination.with_suffix(destination.suffix + ".provenance.json")
    encoded = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    for path, content in ((destination, data), (sidecar, encoded)):
        if path.exists() and path.read_bytes() != content:
            raise ValueError("existing output differs")
    destination.parent.mkdir(parents=True, exist_ok=True)
    _write_once(destination, data)
    _write_once(sidecar, encoded)
    print(
        json.dumps(
            {
                "dictionary_types": len(keep),
                "total_tokens": total,
                "sha256": record["dictionary_sha256"],
            }
        )
    )
    return 0
