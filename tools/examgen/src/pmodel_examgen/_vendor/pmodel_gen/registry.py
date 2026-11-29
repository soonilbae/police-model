# vendored from: packages/pmodel-gen/src/pmodel_gen/registry.py
# sha256: 5147f0dc83379b96706ef20269a483e579889349196ed9e9e1ccd01418c32777
# SPDX-License-Identifier: Apache-2.0
"""코드 플러그인·LLM 도구·검증기 이름 등록표(엔진 설계 §E2.2 `registry`·§E5).

도구 코드가 자기 플러그인 모듈과 공용 플러그인 모듈을 **보통 import** 하면 모듈 안 `@registry.register(...)` 가 이름을 올린다 — 묶음·설정은 **이름만** 적고
문자열로 모듈을 불러오는 길(entry point·`모듈:함수`)은 두지 않는다. 같은 이름 두 번 등록·모르는 이름은 시작 전 오류(`plugin_unknown`).

플러그인 지문 = **import 닫힘**(§E5.1 〔GE5〕): 그 함수를 정의한 모듈에서 시작해 **같은 도구 패키지 안 상대 import 를 따라 닿는 모든 모듈**(도구 `src` 와 `_vendor/` 사본 포함)의
`[상대 경로, sha256]` 목록의 sha256. 계산은 정적(AST 의 `from . import …`·`from .x import …` — 함수 안 늦은 import 도 센다). 표준 라이브러리·외부 꾸러미는 세지 않는다.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .canon import canonical, sha_hex
from .errors import GenError
from .pack import PLUGIN_KINDS, PURPOSES, Pack

KINDS = PLUGIN_KINDS
#: 요청 쪽(요청 본문 바이트를 짓는 길) / 검사 쪽(마지막 요청이 나간 뒤 판정·기록만 바꿈) — §E4.4 〔GE5〕
KEY_SIDE: Mapping[str, str] = {
    "units": "request",
    "span": "request",
    "assign": "request",
    "context": "request",
    "feedback": "request",
    "llm_tool": "request",
    "check": "check",
    "select": "check",
    "verify": "check",
    "filter": "check",
    "breaker": "check",
    "record": "check",
    "judge_check": "check",
    "judge_decide": "check",
}

__all__ = ["KEY_SIDE", "KINDS", "PURPOSES", "PluginInfo", "Registry", "Resolved", "closure_sha256"]

_closure_cache: dict[str, str] = {}


def _module_file(root_pkg: str, root_dir: Path, dotted: str) -> Path | None:
    """`root_pkg` 안 점 이름 → 파일(모듈 `.py` 또는 패키지 `__init__.py`). 패키지 밖이거나 없으면 None."""
    parts = dotted.split(".")
    if parts[0] != root_pkg:
        return None
    base = root_dir.joinpath(*parts[1:])
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    return None


def _imports_of(path: Path, mod: str, root_pkg: str) -> set[str]:
    """한 모듈의 import — 같은 패키지 안 점 이름 집합(상대 import 는 풀고, 같은 최상위 패키지로 시작하는 절대 import 도 셈)."""
    is_pkg = path.name == "__init__.py"
    pkg = mod if is_pkg else mod.rpartition(".")[0]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] == root_pkg:
                    out.add(a.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = pkg.split(".")
                up = node.level - 1
                if up >= len(parts):
                    continue
                base = ".".join(parts[: len(parts) - up]) if up else pkg
                target = f"{base}.{node.module}" if node.module else base
            else:
                if not node.module or node.module.split(".")[0] != root_pkg:
                    continue
                target = node.module
            out.add(target)
            for a in node.names:  # `from . import x` 의 x 가 하위 모듈일 수 있음
                out.add(f"{target}.{a.name}")
    return out


def closure_files(module_name: str) -> list[str]:
    """모듈의 import 닫힘에 든 파일의 상대 경로 목록(경로 순) — 지문(`closure_sha256`)의 재료. 요청 쪽·검사 쪽 모듈이 갈렸는지 시험이 봄."""
    return [rel for rel, _sha in _closure(module_name)]


def _closure(module_name: str) -> list[tuple[str, str]]:
    """모듈의 import 닫힘 지문 — 위 설명. 모듈 이름은 `fn.__module__`."""
    root_pkg = module_name.split(".")[0]
    mod = sys.modules.get(module_name)
    root_mod = sys.modules.get(root_pkg)
    if mod is None or root_mod is None or not getattr(mod, "__file__", None):
        raise GenError(
            "plugin_unknown", f"모듈 {module_name} 의 파일을 찾지 못함", "plugins.registered"
        )
    root_dir = Path(root_mod.__file__).parent  # type: ignore[arg-type]
    start = Path(mod.__file__)  # type: ignore[arg-type]
    seen: dict[str, Path] = {module_name: start}
    todo = [module_name]
    while todo:
        cur = todo.pop()
        for dotted in sorted(_imports_of(seen[cur], cur, root_pkg)):
            f = _module_file(root_pkg, root_dir, dotted)
            if f is not None and dotted not in seen:
                # 파일 → 점 이름이 한 파일에 여러 이름으로 닿을 수 있음 — 파일 단위로 한 번만 센다
                if f in seen.values():
                    continue
                seen[dotted] = f
                todo.append(dotted)
    return sorted(
        (p.relative_to(root_dir).as_posix(), sha_hex(p.read_bytes())) for p in seen.values()
    )


def closure_sha256(module_name: str) -> str:
    """모듈의 import 닫힘 지문 — 위 설명. 모듈 이름은 `fn.__module__`."""
    if module_name not in _closure_cache:
        _closure_cache[module_name] = sha_hex(canonical(_closure(module_name)))
    return _closure_cache[module_name]


@dataclass(frozen=True)
class PluginInfo:
    kind: str
    name: str
    version: int
    fn: Callable[..., Any]
    module: str
    reads_params: tuple[str, ...] = ()

    @property
    def closure_sha256(self) -> str:
        return closure_sha256(self.module)

    def descriptor(self) -> dict[str, Any]:
        """기술자 `{kind, name, version, closure_sha256}` — 열쇠에 드는 꼴."""
        return {
            "kind": self.kind,
            "name": self.name,
            "version": self.version,
            "closure_sha256": self.closure_sha256,
        }


@dataclass(frozen=True)
class Resolved:
    """묶음 선언 ∪ 설정이 고른 이름 → 실체. 종류별 목록(선언 순서)."""

    plugins: Mapping[str, tuple[PluginInfo, ...]]
    verifiers: tuple[Any, ...] = ()

    def of(self, kind: str) -> tuple[PluginInfo, ...]:
        return self.plugins.get(kind, ())

    def request_side(self) -> list[PluginInfo]:
        return [p for k, ps in self.plugins.items() if KEY_SIDE[k] == "request" for p in ps]

    def check_side(self) -> list[PluginInfo]:
        return [p for k, ps in self.plugins.items() if KEY_SIDE[k] == "check" for p in ps]

    def request_descriptors(self) -> list[dict[str, Any]]:
        return sorted(
            (p.descriptor() for p in self.request_side()), key=lambda d: (d["kind"], d["name"])
        )

    def check_descriptors(self) -> list[dict[str, Any]]:
        return sorted(
            (p.descriptor() for p in self.check_side()), key=lambda d: (d["kind"], d["name"])
        )

    def verifier_descriptors(self) -> list[dict[str, str]]:
        return sorted(
            ({"name": f"{v.name}", "sha256": v.source_sha256} for v in self.verifiers),
            key=lambda d: d["name"],
        )

    def reads_params(self, side: str) -> list[str]:
        ps = self.request_side() if side == "request" else self.check_side()
        return sorted({n for p in ps for n in p.reads_params})


@dataclass
class Registry:
    _items: dict[tuple[str, str], PluginInfo] = field(default_factory=dict)
    _verifiers: dict[str, Any] = field(default_factory=dict)

    def register(
        self, kind: str, name: str, *, version: int, reads_params: Sequence[str] = ()
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """플러그인 등록 데코레이터 — `@registry.register("check", "rp.numbers", version=1, reads_params=[...])`."""
        if kind not in KINDS:
            raise GenError(
                "plugin_unknown", f"플러그인 종류 {kind!r} 는 닫힌 목록 밖", "plugins.registered"
            )

        def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
            if (kind, name) in self._items:
                raise GenError(
                    "plugin_unknown",
                    f"{kind} 플러그인 {name!r} 를 두 번 등록했습니다",
                    "plugins.registered",
                )
            self._items[(kind, name)] = PluginInfo(
                kind, name, int(version), fn, fn.__module__, tuple(reads_params)
            )
            return fn

        return deco

    def add_verifiers(self, table: Mapping[str, Any]) -> None:
        """`pmodel_verify` 사본의 표(이름-판 → VerifierInfo)를 받는다(§E6)."""
        for k, v in table.items():
            self._verifiers[k] = v

    def get(self, kind: str, name: str) -> PluginInfo:
        try:
            return self._items[(kind, name)]
        except KeyError:
            raise GenError(
                "plugin_unknown",
                f"{kind} 플러그인 {name!r} 가 등록되어 있지 않습니다(등록된 {kind}: {sorted(n for (k, n) in self._items if k == kind)})",
                "plugins.registered",
            ) from None

    def verifier(self, name: str) -> Any:
        try:
            return self._verifiers[name]
        except KeyError:
            raise GenError(
                "plugin_unknown", f"검증기 {name!r} 가 등록되어 있지 않습니다", "plugins.registered"
            ) from None

    def names(self, kind: str) -> list[str]:
        return sorted(n for (k, n) in self._items if k == kind)

    def resolve(self, pack: Pack, chosen: Mapping[str, Sequence[str]] | None = None) -> Resolved:
        """묶음 `plugins` 선언 ∪ 설정이 고른 이름 → 실체. 없는 이름은 `plugin_unknown`(precheck `plugins.registered`)."""
        want: dict[str, list[str]] = {}
        for src in (pack.decl.get("plugins") or {}, chosen or {}):
            for kind, names in src.items():
                for n in names or []:
                    if n not in want.setdefault(kind, []):
                        want[kind].append(n)
        if (pack.decl.get("flow") or {}).get(
            "check"
        ):  # 켠 검사 이름은 checks.yaml 이 정본 — 따로 plugins 에 또 적지 않는다
            for c in pack.checks().get("checks") or []:
                if c["name"] not in want.setdefault("check", []):
                    want["check"].append(c["name"])
        out: dict[str, tuple[PluginInfo, ...]] = {}
        verifiers: list[Any] = []
        for kind, names in want.items():
            if kind == "verify":
                verifiers += [self.verifier(n) for n in names]
                continue
            out[kind] = tuple(self.get(kind, n) for n in names)
        return Resolved(out, tuple(verifiers))

    def descriptors(self, kinds: Iterable[str], names: Iterable[str]) -> list[dict[str, Any]]:
        ks, ns = set(kinds), set(names)
        return [p.descriptor() for (k, n), p in sorted(self._items.items()) if k in ks and n in ns]
