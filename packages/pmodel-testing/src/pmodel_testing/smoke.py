# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·P·A·R)
"""spine 수용 시험 도우미 — 임시 저장소(tiny 레시피 + stub 도구 둘)를 만들고 `pmodel` 을 하위 프로세스로 돌린다
(docs/tools/spine.md §5.13·§5.14). 시험 프로세스는 pytest-socket, 하위 프로세스는 netblock sitecustomize 로 네트워크 차단.

판정 도우미(`differs`·`resumed`·`exposure` 등)는 양성 시험과 음성 대조가 같은 함수를 쓴다 — 깨진 쪽에서 「실패」를 내야 한다.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[2]  # packages/pmodel-testing
STUBS = PKG / "stubs"
NETBLOCK = Path(__file__).resolve().parent / "netblock"
RECIPE = "tiny"
PILOT_GATE = "pilot.accuracy_min"
SHIPPED_OUTDATED = PKG.parents[1] / "recipes" / "police" / "outdated.toml"
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def make_repo(
    tmp_path: Path, *, freeze: bool = True, name: str = "repo", outdated_rules: Path | None = None
) -> Path:
    """임시 디렉터리에 저장소 꼴을 만든다: pmodel.toml(recipe = tiny)·tools/stub-a·tools/stub-b·recipes/tiny·corpus/tiny.

    `freeze` 면 gates.toml 의 pilot.accuracy_min 자리표시를 spine 계산값(gates.preregistration_version)과
    결정 장부의 gate_change 결정 id 로 채운다(사전 등록 흉내 — §5.7 ④ 봉인 열기의 전제).
    """
    root = Path(tmp_path) / name
    root.mkdir(parents=True)
    (root / "pmodel.toml").write_text(
        f'recipe = "{RECIPE}"\noutput_dir = "output"\ncorpus_dir = "corpus"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    for t in ("stub-a", "stub-b"):
        shutil.copytree(STUBS / t, root / "tools" / t, ignore=_IGNORE)
    shutil.copytree(STUBS / "recipe-tiny", root / "recipes" / RECIPE, ignore=_IGNORE)
    # outdated 규칙 표는 레시피 자리(D2-0143) — tiny 는 shipped 레시피의 표를 그대로 써서 A07 이 실제 규칙을 시험한다
    shipped = SHIPPED_OUTDATED if outdated_rules is None else Path(outdated_rules)
    if not shipped.is_file():
        raise FileNotFoundError(
            f"outdated 규칙 표가 없다: {shipped} — A07 이 실제 규칙을 시험하지 못함(빈 표로 넘어가지 않음)"
        )
    shutil.copy(shipped, root / "recipes" / RECIPE / "outdated.toml")
    for d in ("output", "work"):
        (root / d).mkdir()
    r = subprocess.run(
        [sys.executable, "-I", str(STUBS / "make_corpus.py"), str(root / "corpus")],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    if freeze:
        freeze_gate(root)
    return root


def recipe_dir(root: Path) -> Path:
    return Path(root) / "recipes" / RECIPE


def load_yaml(p: Path) -> Any:
    import yaml  # noqa: PLC0415 — pyyaml 은 spine 의존

    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


def freeze_gate(root: Path, gate_id: str = PILOT_GATE) -> tuple[str, str]:
    """frozen 게이트의 자리표시(또는 지금 값)를 지금 config 기준 spine 값으로 다시 적는다 → (frozen_version, 결정 id)."""
    from pmodel_core import decisions, gates, spec  # noqa: PLC0415 — 구현이 들어오기 전에도 수집은 되게

    rd = recipe_dir(root)
    cfg = load_yaml(rd / "config.yaml")
    local = rd / "config.local.yaml"
    if local.is_file():
        from pmodel_core import recipe as R  # noqa: PLC0415

        cfg = R.merge_config(cfg, load_yaml(local) or {})[0]
    rec = load_yaml(rd / "recipe.yaml")
    tools = {
        t: spec.load_tool(Path(root) / "tools" / t / "tool.toml") for t in ("stub-a", "stub-b")
    }
    gp = rd / "gates.toml"
    text = gp.read_text(encoding="utf-8")
    import re  # noqa: PLC0415

    block = re.compile(
        r'(\[gates\."'
        + re.escape(gate_id)
        + r'"\][^\[]*?frozen_version = )"[^"]*"(\nfrozen_decision = )"[^"]*"'
    )
    gp.write_text(block.sub(r'\1"sha256:' + "0" * 64 + r'"\2"R-00000000"', text), encoding="utf-8")
    gs = gates.load_gates(gp, config=cfg, recipe=rec, tools=tools)
    ver = gates.preregistration_version(gs.gates[gate_id], cfg)
    d = decisions.record(
        rd,
        kind="gate_change",
        decision=f"{gate_id} 사전 등록(시험 fixture)",
        evidence="make_repo",
        approved_by="test-engineer",
        refs={"gate_id": gate_id, "gate_version": ver},
    )
    gp.write_text(block.sub(r'\1"' + ver + r'"\2"' + d.id + '"', text), encoding="utf-8")
    return ver, d.id


def frozen_decision(root: Path, gate_id: str = PILOT_GATE) -> str:
    """그 frozen 게이트의 frozen_decision(= 봉인 열기의 사전 등록 번호, spine.md §5.7 ②)."""
    import tomllib  # noqa: PLC0415

    doc = tomllib.loads((recipe_dir(root) / "gates.toml").read_text(encoding="utf-8"))
    return doc["gates"][gate_id]["frozen_decision"]


def unfreeze_gate(root: Path, gate_id: str = PILOT_GATE) -> None:
    """A28 ① 음성 쪽: 그 게이트의 frozen 을 끈 사본(frozen_version·frozen_decision 줄도 지움)."""
    import re  # noqa: PLC0415

    gp = recipe_dir(root) / "gates.toml"
    text = gp.read_text(encoding="utf-8")
    pat = re.compile(
        r'(\[gates\."'
        + re.escape(gate_id)
        + r'"\][^\[]*?)frozen = true\nfrozen_version = "[^"]*"\n'
        r'frozen_decision = "[^"]*"\n'
    )
    new, n = pat.subn(r"\1frozen = false\n", text)
    if n != 1:
        raise RuntimeError("frozen 블록을 찾지 못함")
    gp.write_text(new, encoding="utf-8")


def set_local(root: Path, doc: dict[str, Any]) -> None:
    """config.local.yaml 을 통째로 쓴다(값 변경분만)."""
    import yaml  # noqa: PLC0415

    (recipe_dir(root) / "config.local.yaml").write_text(
        yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8"
    )


def env(
    root: Path, extra: dict[str, str] | None = None, *, netblock: bool = True
) -> dict[str, str]:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("PMODEL_", "PYTEST_"))}
    if netblock:
        e["PYTHONPATH"] = os.pathsep.join(
            [str(NETBLOCK), *filter(None, [os.environ.get("PYTHONPATH")])]
        )
        e["PMODEL_NETBLOCK_LOG"] = str(Path(root) / "netblock.log")
    e["PMODEL_STUB_TRACE"] = str(Path(root) / "trace.log")
    e.update(extra or {})
    return e


@dataclass
class Result:
    rc: int
    stdout: str
    stderr: str
    doc: dict[str, Any] | None = field(default=None)

    @property
    def codes(self) -> list[str]:
        return [p.get("code") for p in (self.doc or {}).get("problems") or []]

    @property
    def next(self) -> list[str]:
        return list((self.doc or {}).get("next") or [])

    def alerts(self) -> list[str]:
        """알림 코드(최상위 alerts + run 별 alerts). 알림 꼴은 문자열 또는 {code} 둘 다 받음."""
        out = []
        doc = self.doc or {}
        items = list(doc.get("alerts") or [])
        for r in (doc.get("result") or {}).get("runs") or []:
            items += r.get("alerts") or []
        for a in items:
            out.append(a.get("code") if isinstance(a, dict) else str(a))
        return out

    def __str__(self) -> str:
        return f"rc={self.rc}\nstdout:\n{self.stdout[-3000:]}\nstderr:\n{self.stderr[-3000:]}"


def pmodel(
    root: Path,
    *args: str,
    extra_env: dict[str, str] | None = None,
    timeout: float = 120,
    netblock: bool = True,
) -> Result:
    """`python -m pmodel_core.cli <args>` 를 저장소 루트에서. `--json` 이 있으면 stdout 의 JSON 을 읽는다."""
    r = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=env(root, extra_env, netblock=netblock),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    doc = None
    if "--json" in args:
        try:
            doc = json.loads(r.stdout)
        except ValueError:
            doc = None
    return Result(r.returncode, r.stdout, r.stderr, doc)


def popen_pmodel(
    root: Path, *args: str, extra_env: dict[str, str] | None = None
) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=env(root, extra_env),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def trace_count(root: Path, tool: str | None = None) -> int:
    p = Path(root) / "trace.log"
    if not p.is_file():
        return 0
    return sum(
        1
        for ln in p.read_text(encoding="utf-8").splitlines()
        if ln and (tool is None or ln.split("\t")[0] == tool)
    )


def artifacts(root: Path) -> set[tuple[str, str, str]]:
    """(도구, 이름, content_id) — 출력 루트의 완성 산출물(manifest 있는 것만, 밑줄 자리 제외)."""
    out = set()
    o = Path(root) / "output"
    for m in o.glob("*/*/*/manifest.json"):
        if any(part.startswith("_") for part in m.relative_to(o).parts[:-1]):
            continue
        doc = json.loads(m.read_text(encoding="utf-8"))
        out.add((m.parts[-4], m.parts[-3], doc["content_id"]))
    return out


def differs(a: set, b: set) -> list[str]:
    """재현성 비교 도우미 — 다르면 차이 줄(빈 목록 = 같음)."""
    return [f"한쪽에만: {x}" for x in sorted(a ^ b)]


def artifact_dir(root: Path, tool: str, name: str) -> list[Path]:
    return sorted(p.parent for p in (Path(root) / "output" / tool / name).glob("*/manifest.json"))


def only_artifact(root: Path, tool: str, name: str) -> Path:
    ds = artifact_dir(root, tool, name)
    if len(ds) != 1:
        raise AssertionError(f"{tool}/{name} 의 산출물이 하나가 아님: {ds}")
    return ds[0]


def manifest(d: Path) -> dict[str, Any]:
    return json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))


def run_dir(root: Path, stage: str, run_id: str) -> Path:
    return Path(root) / "output" / "_runs" / stage / run_id


def attempts(root: Path, stage: str, run_id: str) -> list[Path]:
    return sorted(run_dir(root, stage, run_id).glob("attempt_*"))


def read_json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def ledger(root: Path, name: str) -> list[dict[str, Any]]:
    p = Path(root) / "output" / "_registry" / f"{name}.jsonl"
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def events(root: Path, stage: str, run_id: str) -> list[dict[str, Any]]:
    out = []
    for a in attempts(root, stage, run_id):
        p = a / "events.jsonl"
        if p.is_file():
            out += [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return out


def resumed(plan: dict[str, Any]) -> bool:
    """재개 판정 도우미 — plan.json 의 resume 이 참이고 앞 attempt 번호가 있음."""
    return plan.get("resume") is True and plan.get("resumed_attempt") is not None


def wait_for(cond, timeout: float = 30, step: float = 0.1) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return False
