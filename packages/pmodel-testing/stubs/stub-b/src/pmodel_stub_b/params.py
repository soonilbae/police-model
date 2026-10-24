# SPDX-License-Identifier: Apache-2.0
"""stub-b 파라미터 모델 — `suite`(art 참조)·`limit` 만. **`sample` 은 받지 않는다**(A16 `sample_not_supported`)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

_STRICT = ConfigDict(extra="forbid", frozen=True)


class ArtRef(BaseModel):
    model_config = _STRICT
    ref: str
    content_id: str = Field(pattern=r"^merkle:sha256:[0-9a-f]{64}$")
    path: str = Field(pattern=r"^<output>/")


class EvalParams(BaseModel):
    model_config = _STRICT
    suite: ArtRef = Field(
        json_schema_extra={
            "doc": "문항 산출물 참조 {ref, content_id, path} — spine 이 recipe consumes.suite 를 해석해 넣음"
        }
    )
    limit: int | None = Field(
        default=None, ge=1, json_schema_extra={"doc": "앞 N 문항만(표본 실행)"}
    )
