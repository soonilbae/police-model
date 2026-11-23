# SPDX-License-Identifier: Apache-2.0
"""등록부 항목 모델(`ModelEntry`) — 등록부 공통 꼴의 칸(respgen.md §17 막힘 ① · 감사 QW2 뒤로는 재작성 모델 항목 하나 `rewriter_entry`).

생성 끝점 항목(원격 생성 모델)의 `chat_template_kwargs`·`request_fields`·`thinking.reasoning_channel` 을 받고,
모르는 칸·쓰는 칸의 잘못된 값은 여전히 거부한다(음성 대조).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import respgen_fx as X
from pmodel_respgen.params import ModelEntry, RespgenParams
from pydantic import ValidationError

#: config base_model.models 의 생성 끝점 항목 꼴(값은 배선 재료 — 이 도구는 읽지 않음)
GEN_ENTRIES = {
    "gen-qwen": {
        "repo": "fx/gen-qwen", "revision": None, "kind": "instruct", "params_b": 122, "family": "qwen",
        "license": "Apache-2.0", "thinking": {"default": "on", "off_method": "template_kwarg", "off_value": "enable_thinking"},
        "chat_template_kwargs": {"enable_thinking": False},
    },
    "gen-sep": {
        "repo": "fx/gen-sep", "revision": None, "kind": "instruct", "params_b": 117, "family": "gpt-oss",
        "license": "Apache-2.0", "thinking": {"default": "on", "off_method": "none", "reasoning_channel": "separate"},
        "chat_template_kwargs": {}, "request_fields": {"reasoning_effort": "low"},
    },
}  # fmt: skip


def _params(tmp: Path, extra_fields: dict | None = None) -> dict:
    """재작성 모델 항목에 등록부 공통 꼴의 다른 칸(생성 끝점 칸)을 더함 — 받기만 하고 읽지 않는 칸."""
    p = X.world(tmp / "out")
    p["rewriter_entry"].update(
        copy.deepcopy(extra_fields if extra_fields is not None else {"chat_template_kwargs": {}})
    )
    return p


def test_accepts_generation_endpoint_entries() -> None:
    for name, entry in GEN_ENTRIES.items():
        got = ModelEntry.model_validate(entry)
        assert got.repo == entry["repo"], name
    sep = ModelEntry.model_validate(GEN_ENTRIES["gen-sep"])
    assert sep.thinking.reasoning_channel == "separate"
    assert sep.request_fields == {"reasoning_effort": "low"}


def test_precheck_passes_with_generation_entries(tmp_path: Path) -> None:
    """CLI 전 경로: 재작성 모델 항목에 생성 끝점 칸이 있어도 시작 전 검사 통과."""
    p = _params(
        tmp_path, {"chat_template_kwargs": {"enable_thinking": False}, "request_fields": {}}
    )
    RespgenParams.model_validate(p)
    code, _st, log = X.run(p, tmp_path / "out", tmp_path / "run", extra=("--precheck-only",))
    assert code == 0, log


@pytest.mark.parametrize(
    ("case", "entry"),
    [
        ("모르는 칸(오타)", {"repo": "fx/a", "revison": "x"}),
        (
            "생각 선언 안 모르는 칸",
            {"repo": "fx/a", "thinking": {"default": "on", "reasoning_chanel": "separate"}},
        ),
        ("추론 칸 값 밖", {"repo": "fx/a", "thinking": {"reasoning_channel": "inline"}}),
        ("최상위 추론 칸 값 밖", {"repo": "fx/a", "reasoning_channel": "inline"}),
        ("쓰는 칸 꼴 틀림 repo", {"repo": ["fx/a"]}),
        ("쓰는 칸 꼴 틀림 license", {"repo": "fx/a", "license": {"spdx": "MIT"}}),
        ("요청 칸 꼴 틀림", {"repo": "fx/a", "request_fields": ["reasoning_effort"]}),
    ],
)
def test_rejects_bad_entry(case: str, entry: dict) -> None:
    with pytest.raises(ValidationError):
        ModelEntry.model_validate(entry)


def test_precheck_rejects_typo_in_registry(tmp_path: Path) -> None:
    """CLI 전 경로 음성 대조: 등록부 항목의 오타 칸은 여전히 시작 전 param_invalid."""
    p = _params(tmp_path, {"chat_template_kwarg": {}})
    code, _st, log = X.run(p, tmp_path / "out", tmp_path / "run", extra=("--precheck-only",))
    assert code != 0
    assert "param_invalid" in log
