# SPDX-License-Identifier: Apache-2.0
"""인계 준비의 기계 점검: 장부 번호·실행 설정 참조·문서 키·닫힌 결정 잔재.

문서의 미래 설정 문안은 경고로만 보고한다. --write-summaries 는 배포 기본 설정만
요약하며 기계별 config.local.yaml·승인 값은 읽거나 복사하지 않는다.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml
from pmodel_core.recipe import cfg_get, read_base_config

LEDGER_ROW = re.compile(r"^\| \*\*(D2-(\d{4}))\*\* \|([^|]*)\|([^|]*)", re.M)
OPEN_ROW = re.compile(r"^\| \*\*(Q2-\d+)\*\*", re.M)
DOC_KEY = re.compile(r"\bconfig\s+`([a-zA-Z_][\w-]*(?:\.[\w-]+)+)`")


def ledger_problems(text: str) -> list[str]:
    rows = list(LEDGER_ROW.finditer(text))
    numbers = [int(m[2]) for m in rows]
    counts = Counter(numbers)
    errors = [f"장부 번호 중복: D2-{n:04d}" for n, count in sorted(counts.items()) if count > 1]
    errors += [
        f"장부 번호 역순: D2-{a:04d} 뒤 D2-{b:04d}"
        for a, b in zip(numbers, numbers[1:], strict=False)
        if b < a
    ]
    if not rows:
        errors.append("장부 행을 찾지 못함")
    return errors


def recipe_problems(document: dict, cfg: dict) -> list[str]:
    errors = []
    for stage, spec in document.get("stages", {}).items():
        for run in spec.get("runs", []):
            keys = list((run.get("params_from_config") or {}).values())
            keys += [run[k] for k in ("enabled_by", "sample_from_config") if k in run]
            for key in keys:
                try:
                    cfg_get(cfg, key)
                except KeyError:
                    errors.append(f"없는 설정 참조: {stage}/{run['id']} → {key}")
    return errors


def closed_open_problems(text: str) -> list[str]:
    active = set(OPEN_ROW.findall(text))
    intro = "\n".join(line for line in text.splitlines() if line.startswith(">"))
    closed = set(re.findall(r"~~(Q2-\d+)~~", intro))
    closed.update(re.findall(r"(Q2-\d+)\s*(?:를|을|은|는)\s*닫(?:았|혔)", intro))
    return [f"닫힘 설명과 열린 표가 겹침: {key}" for key in sorted(active & closed)]


def document_warnings(text: str, cfg: dict) -> list[str]:
    warnings = []
    for key in sorted(set(DOC_KEY.findall(text))):
        try:
            cfg_get(cfg, key)
        except KeyError:
            warnings.append(f"현재 기본 설정에 없는 문서 키(미래 문안인지 확인): {key}")
    return warnings


def leaves(value: Any, prefix: str = ""):
    if isinstance(value, dict) and value:
        for key, item in sorted(value.items()):
            yield from leaves(item, f"{prefix}.{key}" if prefix else key)
    else:
        yield prefix, value


def write_summaries(root: Path, ledger: str, cfg: dict) -> None:
    rows = list(LEDGER_ROW.finditer(ledger))[-35:]
    lines = [
        "# 최근 결정 요약",
        "",
        "자동 생성: `uv run --offline python -I scripts/ci/check_plan_consistency.py --write-summaries`.",
        "정본은 [결정 장부](../plan/rebuild-plan.md)입니다. 마지막 35행의 요약이며 사람 결정을 새로 만들지 않습니다.",
        "",
        "| 번호 | 날짜 | 요약 |",
        "|---|---|---|",
    ]
    for row in rows:
        title = row[4].strip().split("**", 2)
        summary = next((x for x in title if x.strip()), row[4]).strip()
        lines.append(f"| {row[1]} | {row[3].strip()} | {summary[:240]} |")
    (root / "docs/overview/ledger-summary.md").write_text("\n".join(lines) + "\n")
    lines = [
        "# 배포 기본 설정 요약",
        "",
        "자동 생성: `uv run --offline python -I scripts/ci/check_plan_consistency.py --write-summaries`.",
        "정본은 `recipes/police/config.yaml`과 `config/*.yaml`입니다. 기계별 설정·승인 값은 포함하지 않습니다.",
        "",
        "| 키 | 기본값 |",
        "|---|---|",
    ]
    for key, value in leaves(cfg):
        shown = json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("|", "\\|")
        lines.append(f"| `{key}` | `{shown}` |")
    (root / "docs/overview/config-summary.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--write-summaries", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    ledger = (root / "docs/plan/rebuild-plan.md").read_text()
    cfg = read_base_config(root / "recipes/police")
    document = yaml.safe_load((root / "recipes/police/recipe.yaml").read_text())
    errors = ledger_problems(ledger) + recipe_problems(document, cfg)
    errors += closed_open_problems((root / "docs/decisions/open.md").read_text())
    warnings = {}
    for path in (root / "docs/overview/status.md", root / "docs/guides/사용자시나리오.md"):
        found = document_warnings(path.read_text(), cfg)
        if found:
            warnings[str(path.relative_to(root))] = found
    if args.write_summaries and not errors:
        write_summaries(root, ledger, cfg)
    print(
        json.dumps(
            {
                "errors": errors,
                "warnings": warnings,
                "summary_written": args.write_summaries and not errors,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
