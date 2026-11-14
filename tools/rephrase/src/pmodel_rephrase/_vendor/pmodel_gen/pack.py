# vendored from: packages/pmodel-gen/src/pmodel_gen/pack.py
# sha256: 49d7a4d9236786c4406ae9736da9cc5e2a3109ae4d8f1cfd76e6ff39edec1788
# SPDX-License-Identifier: Apache-2.0
"""skill 읽기·시스템 프롬프트 이어 붙이기(§E2.2 `pack` — 단계 1 은 skills 자리를 그대로 읽음)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .canon import sha_hex
from .errors import GenError


@dataclass(frozen=True)
class Skill:
    name: str
    version: int
    sha256: str
    description: str
    body: str

    def descriptor(self) -> dict[str, Any]:
        return {"name": self.name, "version": self.version, "sha256": self.sha256}


_FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)


def load_skill(skills_dir: Path, name: str) -> Skill:
    """`<skills_dir>/<name>/SKILL.md` — YAML 머리(name·description·metadata.version) + 본문. 꼴이 틀리면 GenError(skills.present)."""
    import yaml  # noqa: PLC0415

    p = Path(skills_dir) / name / "SKILL.md"
    if not p.is_file():
        raise GenError("param_invalid", f"skill 파일이 없습니다: {name}", "skills.present")
    data = p.read_bytes()
    m = _FRONT.match(data.decode("utf-8"))
    if not m:
        raise GenError(
            "param_invalid", f"skill {name}: YAML 머리(--- … ---)가 없습니다", "skills.present"
        )
    head = yaml.safe_load(m.group(1)) or {}
    ver = (head.get("metadata") or {}).get("version")
    if (
        head.get("name") != name
        or not isinstance(ver, int)
        or isinstance(ver, bool)
        or not str(head.get("description") or "").strip()
    ):
        raise GenError(
            "param_invalid",
            f"skill {name}: name·description·metadata.version(정수) 머리 꼴이 틀립니다",
            "skills.present",
        )
    return Skill(name, ver, sha_hex(data), str(head["description"]), m.group(2).strip())


def compose_system_prompt(skills: Sequence[Skill]) -> str:
    """정해진 순서(base → source → style/form)로 이어 시스템 프롬프트로 — 모델이 skill 을 고르지 않음(생성 공통 §G6.1)."""
    return "\n\n".join(s.body for s in skills)
