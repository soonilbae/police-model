# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — spine 모듈은 함수 안에서(settings env 를 먼저 맞춤)
"""세로 한 줄 spine 경로 하네스 — 켜진 레시피 블록 + fixture 출력 루트 + 기계 설정 파일 하나로 `pmodel run <단계> --limit` 을 실제로 낸다.

참조 별칭은 레시피 그대로 `@approved`(감사 하네스는 @v1 로 바꿨음 — 그러면 S1 을 꺼도 @v1 이 풀려 음성 대조가 서지 않음).
사람 승인(A13 ① — ingest text 셋 승인 등)은 `approve()` 가 승격 장부에 promote 사건을 적어 흉내(결정 번호 검사는 거치지 않음 — 시험 몫).

감사 재현 work/team/vslice/audit/spine_h.py 꼴(감사 R1 I3): <root>/repo 에 pmodel.toml·tools(일곱 도구 사본 — 소스 digest 가 저장소
밖을 가리키지 않게)·recipe(실제 config.yaml·outdated.toml + fixture sources.toml + 시험용 config.local.yaml + 실제 recipe.yaml 의 세로 한 줄
단계, 참조 별칭 @approved → @v1). 시험용 변경: holdout_ids 에 권리 deny 원천 text 를 더하고, 그 원천의 clean·derive·derive_bench run
(id denied)과 mix_denied 단계를 둠(S2 원소별·S4 명령별 권리 차단 확인용). 모델은 시험용 작은 토크나이저·작은 dims(config.local.yaml).
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import make_upstream as mu
import vslice_lib as V
import yaml

VS = (  # 레시피 단계 이름(D2-0194 §A0.1 이름 표)
    "holdout_ids",
    "clean",
    "derive_bench",
    "holdout",
    "tiny_init",
    "tiny_baseline",
    "derive_train",
    "tiny_mix",
    "tiny_cpt",
    "tiny_track",
)
TOOLS = ("pbench", "prep", "derive", "mix", "ckpt", "cpt", "eval")
PMODEL = V.REPO / ".venv" / "bin" / "pmodel"


@dataclass
class SpineRepo:
    root: Path
    up: mu.Upstream

    @property
    def toml(self) -> Path:
        return self.root / "pmodel.toml"

    @property
    def recipe_dir(self) -> Path:
        return self.root / "recipe"

    @property
    def out(self) -> Path:
        return self.up.output_dir

    def env(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
        e.update(
            {
                "PMODEL_CONFIG": str(self.toml),
                "HF_HOME": str(self.up.root / "hf-home"),
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "UV_OFFLINE": "1",
                "CUDA_VISIBLE_DEVICES": V.GPU_FOR_TESTS,
                "PYTHONPATH": os.pathsep.join(
                    [str(V.NETBLOCK), *filter(None, [os.environ.get("PYTHONPATH")])]
                ),
            }
        )
        e.update(extra or {})
        return e

    def run(
        self, *argv: str, extra: dict[str, str] | None = None, timeout: float = 900
    ) -> tuple[int, Any, str]:
        """`pmodel run … --json` → (끝 코드, JSON 또는 None, 출력 전문)."""
        p = subprocess.run(
            [str(PMODEL), "run", *argv, "--json"],
            cwd=self.root,
            env=self.env(extra),
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
        try:
            doc = json.loads(p.stdout)
        except ValueError:
            doc = None
        return p.returncode, doc, p.stdout + p.stderr

    def cli(self, *argv: str, timeout: float = 300) -> tuple[int, Any, str]:
        """`pmodel <명령> … --json`(run 밖 — show·next·status)."""
        p = subprocess.run(
            [str(PMODEL), *argv, "--json"],
            cwd=self.root,
            env=self.env(),
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
        try:
            doc = json.loads(p.stdout)
        except ValueError:
            doc = None
        return p.returncode, doc, p.stdout + p.stderr

    def text(self, *argv: str) -> str:
        p = subprocess.run(
            [str(PMODEL), *argv],
            cwd=self.root,
            env=self.env(),
            capture_output=True,
            text=True,
            timeout=300,
            stdin=subprocess.DEVNULL,
        )
        return p.stdout + p.stderr

    def plans(self, stage: str) -> list[dict[str, Any]]:
        """그 단계 run 마다 마지막 attempt 의 plan.json."""
        out = []
        for rd in sorted((self.out / "_runs" / stage).glob("*")):
            ats = sorted(rd.glob("attempt_*"))
            if ats and (ats[-1] / "plan.json").is_file():
                out.append(json.loads((ats[-1] / "plan.json").read_text(encoding="utf-8")))
        return out

    def bundle(self):
        """spine 묶음(같은 프로세스 — plan_stage 를 직접 부르는 시험용). PMODEL_CONFIG 를 잠깐 맞추고 **되돌림** —
        남기면 뒤에 도는 다른 시험(pmodel 하위 프로세스를 띄우는 도구 시험)이 이 임시 저장소 설정을 물려받음(묶어 돌릴 때만 실패하던 원인)."""
        from pmodel_core import config as C
        from pmodel_core import recipe as RP

        keys = ("PMODEL_CONFIG", "PMODEL_OUTPUT", "PMODEL_CORPUS", "PMODEL_WORK")
        saved = {k: os.environ.get(k) for k in keys}
        try:
            os.environ["PMODEL_CONFIG"] = str(self.toml)
            for k in keys[1:]:
                os.environ.pop(k, None)
            return RP.load_bundle(C.load_settings(self.root))
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def _deep_merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in b.items():
        out[k] = (
            _deep_merge(out[k], v)
            if isinstance(v, dict) and isinstance(out.get(k), dict)
            else copy.deepcopy(v)
        )
    return out


def make_spine_repo(up: mu.Upstream, root: Path, *, hf_python: Path | None = None) -> SpineRepo:
    """hf_python = train-hf 이미지 인터프리터(기본 envs/train-hf — 환경 실패를 일부러 내려면 torch 없는 인터프리터)."""
    root = Path(root)
    (root / "recipe").mkdir(parents=True)
    for t in TOOLS:
        shutil.copytree(
            V.REPO / "tools" / t,
            root / "tools" / t,
            ignore=shutil.ignore_patterns("__pycache__", "tests", "*.egg-info"),
        )
    V.make_hf_cache(up.root)
    (root / "pmodel.toml").write_text(
        f'corpus_dir = "{up.corpus_dir}"\noutput_dir = "{up.output_dir}"\nwork_dir = "{root / "work"}"\nrecipe = "{root / "recipe"}"\n'
        f'[images."pmodel/train-hf"]\npython = "{hf_python or V.PY_HF}"\n',
        encoding="utf-8",
    )
    src = V.REPO / "recipes" / "police"
    for f in ("config.yaml", "outdated.toml"):
        shutil.copy(src / f, root / "recipe" / f)
    shutil.copytree(
        src / "config", root / "recipe" / "config"
    )  # 나눈 설정(config/*.yaml) — 합쳐 읽힘
    shutil.copy(up.sources_toml, root / "recipe" / "sources.toml")
    local = (
        yaml.safe_load((src / "config.local.yaml").read_text(encoding="utf-8"))
        if (src / "config.local.yaml").is_file()
        else {}
    )
    tiny = copy.deepcopy(V.TINY_MODEL)
    local = _deep_merge(
        local or {},
        {
            "base_model": {
                "models": {
                    "tiny-wiring": {
                        "dims": tiny["dims"],
                        "tokenizer": {"repo": V.TOKENIZER_REPO, "revision": V.TOKENIZER_REV},
                    }
                }
            },
            "cpt": {"tiny_wiring": dict(V.TINY_SCHEDULE)},
        },
    )
    (root / "recipe" / "config.local.yaml").write_text(
        yaml.safe_dump(local, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    full = yaml.safe_load((src / "recipe.yaml").read_text(encoding="utf-8"))
    doc = {k: v for k, v in full.items() if k != "stages"}
    st = {k: copy.deepcopy(full["stages"][k]) for k in VS}
    st["holdout_ids"]["runs"][0]["consumes"]["text"].append(
        "art://ingest/synth-denied-text@approved"
    )
    for stage, role, out_role, name in (
        ("clean", "text", "clean", "synth-denied-clean"),
        ("derive_bench", "clean", "candidates", "denied-bench-candidates"),
        ("derive_train", "clean", "training", "denied-train"),
    ):
        r = copy.deepcopy(st[stage]["runs"][0])
        r.update(id="denied", enabled_by="project.vertical_slice")
        r["consumes"][role] = (
            "art://ingest/synth-denied-text@approved"
            if stage == "clean"
            else "art://prep/synth-denied-clean@approved"
        )
        r["outputs"] = {out_role: name}
        st[stage]["runs"].append(r)
    md = copy.deepcopy(st["tiny_mix"])
    md["runs"][0]["consumes"]["corpus"].append("art://prep/synth-denied-clean@approved")
    md["runs"][0]["outputs"] = {"binidx": "denied-binidx"}
    st["mix_denied"] = md
    doc["stages"] = st
    text = json.dumps(doc, ensure_ascii=False)
    (root / "recipe" / "recipe.yaml").write_text(
        yaml.safe_dump(json.loads(text), allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return SpineRepo(root, up)


def approve(rp: SpineRepo, d: Path) -> None:
    """산출물 d 를 「승인」 별칭으로 — 승격 장부에 promote 사건(actor decide·결정 번호 시험용) + _aliases.json."""
    from pmodel_core import registry

    m = V.manifest(d)
    tool, name = m["producer"]["tool"], m["name"]
    registry.append(
        rp.out,
        "promotions",
        {
            "event": "promote",
            "tool": tool,
            "name": name,
            "content_id": m["content_id"],
            "alias": "approved",
            "scope": None,
            "outcome": None,
            "gate_eval_ids": [],
            "decision_id": "R-vslice-te",
            "actor": "decide",
        },
    )
    registry.write_aliases(rp.out, tool, name)


def json_text(doc: Any) -> str:
    return json.dumps(doc, ensure_ascii=False) if doc is not None else ""
