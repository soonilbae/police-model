# vendored from: packages/pmodel-gen/src/pmodel_gen/runenv.py
# sha256: 72fefae47812dd8e7a3e499a7c4de4af9d3bcaf18fee8d57eb278a4b71206613
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""생성 도구 실행 환경 공통 믹스인(엔진 설계 §E2.3 `RunEnv`) — 두 생성 도구(rephrase·qagen)의 `RunEnv` 가 같은 글로 갖던 몫.

도구 `RunEnv` 는 **데이터클래스로 자기 칸만 선언**한다(`p`·`ledger`·도구 고유 칸·`max_len`·`skills_dir`·`_skills`·`judge_ledger`·`judge_spec`·`judge_name`·`plugins`·`_key_base`)
— 칸 순서가 시험의 위치 인자 호출이라 데이터클래스 상속으로는 옮길 수 없어 믹스인(메서드·속성만)으로 둔다. 믹스인이 쓰는 도구 쪽 값 둘은 클래스 상수 `TOOL_NAME`·`KEY_SIDE` 와
메서드 `_pack()`(묶음)·`_registry()`(등록표 — 등록은 도구 `plugins` 모듈을 import 할 때 일어나므로 늦게 가져옴)다.

여기 있는 것: 플러그인 해석·교차 판정 속성(판정 장부·끝점 몸통·샘플링·정체)·레코드와 단위 장부에 남는 정체(하네스·묶음·엔진 사본)·열쇠 식 입력(`unit_key` 판 2 의 단위 밖 부분·`checker_version`)·엔진 흐름 입력(`PackRuntime`).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import GENCORE_VERSION, gencore_tree
from . import keys as KEYS
from . import packflow as PF
from .cells.judge import JUDGE_SAMPLING
from .cells.tool_loop import LOOP_VERSION, loop_runner_of
from .endpoint import check_role_limits
from .errors import GenError
from .ledger import CallLedger
from .pack import Skill, load_skill, resolve_refs


def harness_version(kind: str) -> str:
    """도구 반복 구현의 판 — 지금은 자체 `own` 반복(옛 값은 `deepagents-0.7.32`, 엔진 설계 §E9.5 ①②)."""
    return "single_call-1" if kind != "agent" else LOOP_VERSION


class RunEnvMixin:
    """도구 `RunEnv` 데이터클래스가 이어 받는 공통 메서드. 아래 주석의 속성은 도구 데이터클래스가 칸으로 선언한다."""

    # 도구 데이터클래스 칸(여기서는 읽기만): p · ledger · max_len · skills_dir: Path · _skills: dict · judge_ledger · judge_spec · judge_name · plugins · _key_base
    p: Any
    ledger: CallLedger
    max_len: int
    skills_dir: Path
    _skills: dict[str, Skill]
    judge_ledger: CallLedger | None
    judge_spec: Any
    judge_name: str | None
    plugins: Any
    _key_base: dict[str, Any] | None

    #: 도구가 정한다 — 열쇠 식의 `tool` 칸 · 파라미터 칸의 열쇠 쪽 표지(공통 칸은 `keys.COMMON_KEY_SIDE`)
    TOOL_NAME: str = ""
    KEY_SIDE: Mapping[str, str] = {}

    def _pack(self) -> Any:
        raise NotImplementedError

    def _registry(self) -> Any:
        raise NotImplementedError

    # ── 플러그인
    def resolved(self) -> Any:
        if self.plugins is None:
            self.plugins = self._registry().resolve(self._pack())
        return self.plugins

    def plugin(self, kind: str, name: str | None = None) -> Any:
        """묶음이 고른 플러그인의 함수 — 이름이 없으면 그 종류의 첫 번째."""
        for p_ in self.resolved().of(kind):
            if name is None or p_.name == name:
                return p_.fn
        raise GenError(
            "plugin_unknown",
            f"{kind} 플러그인 {name or ''} 가 묶음에 없습니다",
            "plugins.registered",
        )

    def verifier(self, name: str) -> Any:
        """묶음이 고른 검증기(`이름-판`)의 함수 `fn(answer, expected, args) -> VerifyResult`."""
        for v in self.resolved().verifiers:
            if v.name == name:
                return v.fn
        raise GenError("plugin_unknown", f"검증기 {name} 가 묶음에 없습니다", "plugins.registered")

    # ── 레코드·단위 장부에 남는 정체(엔진 설계 §E7.3)
    def harness_identity(self) -> dict[str, Any]:
        agent = self.p.harness == "agent"
        runner = loop_runner_of(getattr(self.p, "loop_runner", None))
        return {
            "kind": self.p.harness,
            "runner": runner.name if agent else "single_call",
            "version": runner.version if agent else harness_version(self.p.harness),
        }

    def pack_identity(self) -> dict[str, Any]:
        return self._pack().identity()

    def gencore_identity(self) -> dict[str, Any]:
        return {"version": GENCORE_VERSION, "tree": gencore_tree()}

    def skill(self, name: str) -> Skill:
        if name not in self._skills:
            self._skills[name] = load_skill(self.skills_dir, name)
        return self._skills[name]

    @property
    def model_name(self) -> str:
        assert self.p.model is not None
        return str(self.p.model.name)

    @property
    def extra_body(self) -> dict[str, Any]:
        assert self.p.model is not None
        return self.p.model.extra_body()  # type: ignore[no-any-return]

    @property
    def separate_channel(self) -> bool:
        assert self.p.model is not None
        return bool(self.p.model.separate_channel)

    # ── 교차 판정 — 판정 칸(판정·망침 표본·왕복)은 이 셋을 씀. 교차가 아니면 생성 모델 것과 같음
    @property
    def paired(self) -> bool:
        return self.judge_ledger is not None

    @property
    def jledger(self) -> CallLedger:
        return self.judge_ledger or self.ledger

    @property
    def judge_extra_body(self) -> dict[str, Any]:
        return self.judge_spec.extra_body() if self.paired else self.extra_body  # type: ignore[no-any-return]

    @property
    def judge_separate_channel(self) -> bool:
        return bool(self.judge_spec.separate_channel) if self.paired else self.separate_channel

    @property
    def judge_sampling(self) -> dict[str, Any]:
        """판정 칸(2차 판정·왕복·망침 표본) 샘플링 — `judge_max_tokens` 가 null 이면 계약 상수 그대로(옛 요청과 같은 바이트)."""
        if self.p.judge_max_tokens is None:
            return dict(JUDGE_SAMPLING)
        return dict(JUDGE_SAMPLING, max_tokens=int(self.p.judge_max_tokens))

    def judge_identity(self) -> dict[str, Any] | None:
        """교차 판정일 때만 판정 모델의 이름·서빙 id(단위 줄 c2·단위 장부 머리·열쇠에 적음). 아니면 None — 옛 기록과 같은 바이트."""
        if not self.paired:
            return None
        sp = self.judge_spec
        return {
            "name": self.judge_name,
            "repo": sp.repo,
            "revision": sp.revision,
            "served_model": self.jledger.served_model,
            "request_fields": dict(sp.request_fields or {}) or None,
        }

    # ── 열쇠 식 입력(엔진 설계 §E7.3)
    def key_base(self) -> dict[str, Any]:
        """`unit_key` 판 2 식의 단위 밖 부분 — 요청 쪽 파라미터(표지 `request` ∪ 요청 쪽 플러그인이 읽는 것)·요청 쪽 플러그인 기술자·묶음 요청 지문·엔진 사본 지문·역할 모델."""
        if self._key_base is None:
            res = self.resolved()
            p = self.p
            dump = p.model_dump(mode="json")
            params = KEYS.params_of_side(
                dump, self.KEY_SIDE, "request", extra=res.reads_params("request")
            )
            if "sampling" in params:  # 이 run 모델의 것만(다른 모델 표본 설정이 열쇠를 흔들지 않게)
                params["sampling"] = (
                    p.sampling[self.model_name].model_dump() if p.sampling else None
                )
            roles: dict[str, Any] = {
                "generator": [
                    {
                        "name": self.model_name,
                        "repo": p.model.repo if p.model else None,
                        "revision": p.model.revision if p.model else None,
                        "served_model": self.ledger.served_model,
                    }
                ]
            }
            ji = self.judge_identity()
            if ji is not None:  # 교차 판정 — 판정 모델이 열쇠에 듦(없으면 같은 모델 판정)
                roles["judge"] = [ji]
            self._key_base = KEYS.unit_key_base(
                tool=self.TOOL_NAME,
                pack=self._pack().identity(),
                plugins=res.request_descriptors(),
                gencore={"version": GENCORE_VERSION, "tree_digest": gencore_tree()},
                harness=self.harness_identity(),
                roles=roles,
                params=params,
                base_seed=p.seed,
            )
        return self._key_base

    def checker_version(self) -> str:
        """검사기 판 `ck-…` — 엔진 사본 tree_digest·묶음 검사 쪽 지문·검사 쪽 플러그인 기술자·검사 쪽 파라미터·검증기. 생성 열쇠에는 안 듦."""
        res = self.resolved()
        params = KEYS.params_of_side(
            self.p.model_dump(mode="json"),
            self.KEY_SIDE,
            "check",
            extra=res.reads_params("check"),
        )
        return KEYS.checker_version(
            gencore={"version": GENCORE_VERSION, "tree_digest": gencore_tree()},
            check_digest=self._pack().check_digest,
            plugins=res.check_descriptors(),
            params=params,
            verifiers=res.verifier_descriptors(),
        )

    def unit_key(self, unit_id: str, chunk_sha256: str, assignment: Any) -> Any:
        return KEYS.unit_key_fn(
            self.key_base(), unit_id=unit_id, chunk_sha256=chunk_sha256, assignment=assignment
        )

    # ── 엔진 흐름 입력
    def runtime(
        self, unit_key_of: Any, *, tool_version: str, engine: Any, gen_sampling: Any
    ) -> PF.PackRuntime:
        """실행 환경 → 엔진 흐름이 받는 `PackRuntime`(엔진 설계 §E3.1). 단위 흐름은 엔진 `packflow` 가 묶음 선언·플러그인 이름으로 돌리고, 도구는 그 입력만 만든다.
        `unit_key_of(unit)` 은 단위 → 열쇠 함수(단위 모양은 도구 것), `gen_sampling(prompt_chars, chunk_chars)` 은 생성 칸 샘플링(도구마다 상한식이 다름)."""
        p = self.p
        # 모델 역할 한도(엔진 설계 §E3.6) — 생성 모델 하나·판정 모델 짝 하나 안인지 시작 전에 봄(넘으면 role_model_not_allowed)
        check_role_limits(
            {
                "generator": [p.model],
                **({"judge": [self.judge_ledger]} if self.judge_ledger is not None else {}),
            }
        )
        resolved = resolve_refs(self._pack(), p)
        return PF.PackRuntime(
            tool=self.TOOL_NAME,
            pack=self._pack(),
            flow=resolved["flow"],
            loop=resolved["loop"],
            plugins=self.resolved(),
            params=p,
            ledger=self.ledger,
            sampling={},
            extra_body=self.extra_body,
            unit_key=lambda u, _a: unit_key_of(u),
            shared=self,
            role_ledgers={
                "generator": [self.ledger],
                **({"judge": [self.judge_ledger]} if self.judge_ledger is not None else {}),
            },
            role_extra_body={"generator": self.extra_body, "judge": self.judge_extra_body},
            role_separate={
                "generator": self.separate_channel,
                "judge": self.judge_separate_channel,
            },
            gen_sampling=gen_sampling,
            judge_sampling=self.judge_sampling,
            judge_identity=self.judge_identity(),
            loop_runner=loop_runner_of(getattr(p, "loop_runner", None)),
            seed=p.seed,
            tool_version=tool_version,
            engine=engine,
        )
