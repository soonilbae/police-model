# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, E501 — 시험: 필요한 자리의 늦은 import·긴 줄
"""prep 판 2 수용 시험(PR-14~54, test_prep_v2_te.py)의 재료 — 시험 담당.

원칙
- 판정은 시험 안에서 독립으로 계산한다(계약 글에서 손으로 짠 기대값). 제품 함수는 「돌려보는 대상」으로만 부른다.
- 저장소 설정(recipes/police/config/clean.yaml)의 값 가운데 시험이 기댈 값(가상 값 대체 설정·대응표 내용)은 **고정 사본**(fixtures/)을 쓴다 —
  계약 담당이 설정·대응표를 고쳐도 고정 벡터가 흔들리지 않는다. 설정이 계약대로 읽히는지(PR-44 의 「설정 patterns 에서 읽음」)는 저장소 설정을 그대로 쓰는 별도 시험이 본다.
- 음성 대조 = 제품 소스 사본에 한 곳을 일부러 깬 변이를 넣고 같은 점검 함수(CHECKS)를 하위 프로세스에서 돌려 잡히는지 본다.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import prep_v2_world as W

HERE = Path(__file__).resolve().parent
REPO = W.REPO
PREP_SRC = W.PREP_SRC
FIX = HERE / "fixtures"


def load_fixture_module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"te_fix_{name}", FIX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


ORACLE = load_fixture_module("make_surrogate_vectors")


def sha(p: Path) -> str:
    return "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()


class Env:
    """대응표 자리(저장소 뿌리 모양의 임시 폴더) + 그 위의 파라미터 조립. frozen=True 면 가상 값 설정·이름/지역/호칭/표지 대응표가 고정 사본."""

    def __init__(self, tmp: Path, *, frozen: bool = True) -> None:
        self.root = Path(tmp) / "env_root"
        self.frozen = frozen
        src = REPO / "recipes/police/clean_tables"
        dst = self.root / "recipes/police/clean_tables"
        shutil.copytree(src, dst)
        if frozen:
            for f in (FIX / "frozen_tables").iterdir():
                shutil.copy2(f, dst / f.name)
        self.tdir = dst

    # ── 파라미터 ──
    def tables(self) -> dict[str, Any]:
        """설정의 tables 모양(경로는 env 루트 기준 상대) — 해시는 이 폴더 파일에서 새로 잼(설정의 해시에 기대지 않음)."""
        out: dict[str, Any] = {}
        for k, v in W.CFG["tables"].items():
            if k == "pua":
                out["pua"] = {
                    fam: {"path": ref["path"], "sha256": sha(self.root / ref["path"])}
                    for fam, ref in v.items()
                }
            else:
                out[k] = {"path": v["path"], "sha256": sha(self.root / v["path"])}
        # 계약 §17.28 ② 가 더한 표 — 설정에 아직 없어도(구현이 먼저 가면) 고정 사본으로 채움. 구현이 모르는 키면 넣지 않음
        from pmodel_prep.params import TablesParams

        if "entity_keep" in TablesParams.model_fields and "entity_keep" not in out:
            rel = "recipes/police/clean_tables/entity_keep.tsv"
            if not (self.root / rel).is_file():
                shutil.copy2(FIX / "frozen_tables/entity_keep.tsv", self.root / rel)
            out["entity_keep"] = {"path": rel, "sha256": sha(self.root / rel)}
        return out

    def hygiene(self, ms: dict[str, Any] | None = None) -> dict[str, Any]:
        """위생 설정. frozen 이면 가상 값 설정은 고정 사본. ms = mask_surrogate 에 깊게 덮어쓸 값(예 {"same_value": "kind_per_doc"})."""
        h = W.cfg("hygiene")
        if self.frozen:
            h["mask_surrogate"] = copy.deepcopy(ORACLE.FROZEN_MASK_SURROGATE)
        if ms:
            _deep_update(h["mask_surrogate"], ms)
        return h

    def raw(
        self, rule: dict[str, Any] | None = None, ms: dict[str, Any] | None = None, **over: Any
    ) -> dict[str, Any]:
        p = {k: W.cfg(k) for k in W.CLEAN_KEYS}
        p["hygiene"] = self.hygiene(ms)
        p["tables"] = self.tables()
        p["source_rule"] = rule if rule is not None else {"edition": "processed"}
        p.update(over)
        return p

    def cross_raw(self, rules: dict[str, Any], **over: Any) -> dict[str, Any]:
        p = {k: W.cfg(k) for k in W.CROSS_KEYS}
        p["hygiene"] = self.hygiene()
        p["tables"] = self.tables()
        p["source_rules"] = rules
        p["min_chars"] = 12
        p.update(over)
        return p

    def install_src(self, edits: dict[str, list[tuple[str, str]]] | None = None) -> Path:
        """제품 소스를 이 뿌리 아래(tools/prep/src)에 복사해 하위 프로세스가 **이 뿌리의 대응표**를 읽게 한다(저장소 설정·표가 바뀌는 중에도 종단 시험이 흔들리지 않음).
        edits = 음성 대조용 변이({pmodel_prep 안 파일: [(옛 글, 새 글)]}, 옛 글은 정확히 한 번)."""
        dst = self.root / "tools/prep/src"
        shutil.copytree(live_src(), dst, ignore=shutil.ignore_patterns("__pycache__"))
        if (REPO / "corpus").exists() and not (self.root / "corpus").exists():
            (self.root / "corpus").symlink_to(REPO / "corpus")
        for rel, pairs in (edits or {}).items():
            f = dst / "pmodel_prep" / rel
            text = f.read_text(encoding="utf-8")
            for old, new in pairs:
                assert text.count(old) == 1, (
                    f"{rel}: 깨뜨릴 자리가 {text.count(old)}번 — 구현이 바뀜, 시험의 변이를 고칠 것: {old!r}"
                )
                text = text.replace(old, new)
            f.write_text(text, encoding="utf-8")
        self.src = dst
        return dst

    def edit_table(self, name: str, text: str) -> None:
        (self.tdir / name).write_text(text, encoding="utf-8")

    # ── 제품 부르기(같은 프로세스) ──
    def build(
        self,
        rule: dict[str, Any] | None = None,
        *,
        source: str = "synth",
        kind: str = "text",
        digits=None,
        overlap=None,
        **over: Any,
    ):
        from pmodel_prep import checks
        from pmodel_prep import clean as CL
        from pmodel_prep import regmod as R

        raw = self.raw(rule, **over)
        p, f = checks.validate("clean", raw)
        assert p is not None and not f, [x.message for x in f]
        ctx = checks.Ctx()
        ctx.root = self.root
        ctx.params = p
        f = []
        checks._tables(p, ctx, f)
        assert not f, [x.message for x in f]
        run = CL.build_run(
            p,
            ctx.ts,
            source,
            kind,
            R.Marks(),
            md_origin="human",
            digits=digits,
            overlap=overlap or {},
        )
        return run

    def write_overlap_list(
        self,
        rows: list[tuple[str, str]],
        rel: str = "tests/overlap.tsv",
        column: str = "kci_covered_pages",
    ) -> dict[str, Any]:
        """겹침 목록 파일(name · column) 하나를 이 뿌리에 쓰고 원천 규칙의 `page_overlap_list` 값을 돌려준다."""
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            "name\t" + column + "\n" + "".join(f"{n}\t{v}\n" for n, v in rows), encoding="utf-8"
        )
        return {"path": rel, "sha256": sha(p), "column": column}

    def load_overlap(
        self, rule: dict[str, Any]
    ) -> tuple[dict[str, list[tuple[int, int]]], list[Any]]:
        from pmodel_prep import checks

        p, f = checks.validate("clean", self.raw(rule))
        assert p is not None, [x.message for x in f]
        ctx = checks.Ctx()
        ctx.root = self.root
        out: list[Any] = []
        ov = checks._load_overlap(p.source_rule, ctx, out)
        return ov, out

    def proc_md(self, run, rec: dict[str, Any]):
        from pmodel_prep import docclean as DC

        return DC.process(rec, run)

    def table_findings(self, rule: dict[str, Any] | None = None, **over: Any) -> list[Any]:
        """대응표 검사(precheck `inputs.tables_digest`·`inputs.tables_format`)만 돌려 찾은 문제(Finding) 목록."""
        from pmodel_prep import checks

        p, f = checks.validate("clean", self.raw(rule, **over))
        assert p is not None, [x.message for x in f]
        ctx = checks.Ctx()
        ctx.root = self.root
        ctx.params = p
        out: list[Any] = []
        checks._tables(p, ctx, out)
        return out

    def proc(self, run, text: str, doc_id: str = "d1", **meta: Any):
        from pmodel_prep import docclean as DC

        return DC.process(W.text_doc(doc_id, text, source=run.source, **meta), run)


def _deep_update(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            _deep_update(dst[k], v)
        else:
            dst[k] = v


def check_names(findings) -> set[str]:
    return {f.item for f in findings}


# ───────────────────────── 음성 대조: 변이 사본에서 같은 점검을 돌림 ─────────────────────────

CHECKS: dict[str, Callable[[Path], list[str]]] = {}


def check(name: str):
    def deco(fn: Callable[[Path], list[str]]):
        CHECKS[name] = fn
        return fn

    return deco


_RUNNER = r"""
import json, sys, tempfile
from pathlib import Path
import prep_v2_te_lib as L
import prep_v2_te_checks  # noqa: F401 — 점검 함수를 CHECKS 에 등록
name = sys.argv[1]
with tempfile.TemporaryDirectory() as td:
    probs = L.CHECKS[name](Path(td))
sys.stdout.write("\n@@PROBS@@" + json.dumps(probs, ensure_ascii=False))
"""


def run_check_in(src: Path | None, name: str, tmp: Path) -> list[str]:
    """점검 함수 `name` 을 (변이 사본이면 그 소스로) 하위 프로세스에서 돌려 문제 목록을 돌려준다. 제품이 import 도 못 하면 그 사실을 문제로 돌려준다."""
    e = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(src or PREP_SRC), str(HERE)]),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    r = subprocess.run(
        [sys.executable, "-c", _RUNNER, name],
        env=e,
        capture_output=True,
        text=True,
        cwd=str(tmp),
        timeout=300,
    )
    if "@@PROBS@@" not in r.stdout:
        return [
            f"점검이 끝나지 않음(rc={r.returncode}): {r.stderr.strip().splitlines()[-1][:200] if r.stderr.strip() else r.stdout[-200:]}"
        ]
    return json.loads(r.stdout.split("@@PROBS@@", 1)[1])


def mutant(tmp: Path, edits: dict[str, list[tuple[str, str]]], name: str = "mut") -> Path:
    return W.mutant_src(tmp, edits, name=name)


# ───────────────────────── 종단(하위 프로세스) 재료 ─────────────────────────


def live_src() -> Path:
    """지금 프로세스가 import 하는 pmodel_prep 의 소스 폴더(변이 사본 점검에서는 그 사본) — 하위 프로세스도 같은 소스로 돌리려고."""
    import pmodel_prep

    return Path(pmodel_prep.__file__).resolve().parents[1]


class Res:
    """도구 실행 한 번의 결과."""

    def __init__(
        self,
        rc: int,
        st: dict[str, Any] | None,
        err: str,
        out: Path,
        run_dir: Path,
        role: str,
        stdout: str = "",
    ) -> None:
        self.rc, self.st, self.err, self.out, self.run_dir, self.role, self.stdout = (
            rc,
            st,
            err,
            out,
            run_dir,
            role,
            stdout,
        )

    @property
    def dir(self) -> Path:
        assert self.st is not None and self.st.get(self.role), (self.rc, self.err[-400:], self.st)
        return self.out / self.st[self.role]

    def measures(self) -> dict[str, Any]:
        return json.loads((self.dir / "measures.json").read_text(encoding="utf-8"))

    def failures(self) -> list[dict[str, Any]]:
        return (self.st or {}).get("failures") or []

    def items(self) -> set[str]:
        return {f["item"] for f in self.failures()}


def run_tool(
    out: Path,
    run_dir: Path,
    command: str,
    params: dict[str, Any],
    *,
    name: str,
    src: Path | None = None,
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
    small_parent: bool = False,
) -> Res:
    """small_parent=True: 작은 중개 프로세스를 거쳐 띄움 — ru_maxrss 는 fork 한 부모의 RSS 를 물려받으므로(메모리 시험은 부모 크기에 물들지 않게)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    role = "clean" if command == "clean" else "marks"
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {role: name},
                "stage": command,
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {**os.environ, "PYTHONPATH": str(src or live_src()), **(env or {})}
    argv = [
        sys.executable,
        "-m",
        "pmodel_prep",
        command,
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    if small_parent:
        argv = [
            sys.executable,
            "-c",
            "import subprocess,sys;sys.exit(subprocess.run(sys.argv[1:]).returncode)",
            *argv,
        ]
    r = subprocess.run(argv, env=e, capture_output=True, text=True, cwd=REPO, timeout=600)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    pj = run_dir / "precheck.json"
    if st is None and pj.is_file():  # --precheck-only 또는 시작 전 검사 실패
        st = json.loads(pj.read_text(encoding="utf-8"))
        st.setdefault("failures", st.get("failures"))
    return Res(r.returncode, st, r.stderr, out, run_dir, role, r.stdout)


class W2:
    """합성 상류 산출물(text·md·qa·digits·registry)을 spine manifest API 로 짓고 clean·cross 를 돌린다. 설정은 저장소 config/clean.yaml 그대로(도구가 저장소 뿌리의 대응표를 읽음)."""

    def __init__(
        self,
        tmp: Path,
        edits: dict[str, list[tuple[str, str]]] | None = None,
        *,
        frozen: bool = True,
    ) -> None:
        self.tmp = Path(tmp)
        self.out = self.tmp / "output"
        self.out.mkdir(parents=True)
        self.n = 0
        self.env = Env(self.tmp / "prod", frozen=frozen)
        self.src = self.env.install_src(edits)

    @staticmethod
    def cid(art: Path) -> str:
        return W.mf.read_manifest(art)["content_id"]

    def put(self, art: Path, ref: str = "art://x/y@a") -> dict[str, str]:
        return W.put(art, ref, self.out)

    def text(
        self, source: str, docs: list[dict[str, Any]], *, shard: int = 10000, **kw: Any
    ) -> Path:
        """ingest text 산출물 하나. shard = 입력 샤드당 문서 수(스트리밍 시험은 작게 — 입력 샤드 하나가 곧 읽기 단위)."""
        if shard == 10000:
            return W.text_art(self.out, f"{source}-text", source, docs, **kw)

        def fill(p: Path) -> None:
            from pmodel_prep.shards import write_sharded

            write_sharded(
                p / "documents", sorted(docs, key=lambda r: r["id"]), shard, allow_empty=True
            )

        return W.make_art(
            self.out,
            "ingest",
            f"{source}-text",
            "text_jsonl",
            fill=fill,
            params={"source": source},
            **kw,
        )

    def md(self, source: str, docs: list[dict[str, Any]], **kw: Any) -> Path:
        return W.md_art(self.out, f"{source}-md", source, docs, **kw)

    def qa(
        self, source: str, recs: list[dict[str, Any]], name: str | None = None, **kw: Any
    ) -> Path:
        return W.qa_art(self.out, name or f"{source}-qa", source, recs, **kw)

    def digits(self, name: str, md_art: Path, rows: list[dict[str, Any]]) -> Path:
        return W.digits_art(self.out, name, self.cid(md_art), rows)

    def registry(
        self,
        arts: list[tuple[str, Path]],
        sources: list[str],
        units: list[dict[str, Any]] | None = None,
        *,
        purpose: str = "study",
        name: str = "reg",
    ) -> Path:
        return W.registry_art(
            self.out,
            name,
            units or [],
            sources,
            [{"role": r, "content_id": self.cid(a)} for r, a in arts],
            purpose=purpose,
        )

    def clean_params(
        self,
        rule: dict[str, Any],
        *,
        text: Path | None = None,
        md: Path | None = None,
        qa: Path | None = None,
        registry: Path,
        digits: Path | None = None,
        **over: Any,
    ) -> dict[str, Any]:
        p = self.env.raw(rule, registry=self.put(registry, "art://pbench/reg@a"), **over)
        if text is not None:
            p["text"] = self.put(text, "art://ingest/t@a")
        if md is not None:
            p["md"] = self.put(md, "art://pdf2md/m@a")
        if qa is not None:
            p["qa"] = [self.put(qa, "art://ingest/q@a")]
        if digits is not None:
            p["digits"] = self.put(digits, "art://pdf2md/d@a")
        return p

    def sample_then_full(
        self,
        command: str,
        params: dict[str, Any],
        name: str,
        *,
        src: Path | None = None,
        env: dict[str, str] | None = None,
        tag: str = "",
        small_parent: bool = False,
    ) -> Res:
        """표본(전부 담는 limit) → 그 id12 로 승인 값을 채워 전체 실행(표본이 실패하면 그 결과를 돌려줌)."""
        self.n += 1
        role = "clean" if command == "clean" else "marks"
        src = src or self.src
        s = run_tool(
            self.out,
            self.tmp / f"r{self.n}s{tag}",
            command,
            {**params, "limit": 100000},
            name=name,
            src=src,
        )
        if s.rc != 0 or s.st is None or not s.st.get(role):
            return s
        fp = {
            **params,
            "limit": None,
            "full_run_approval": f"D2-0001@{(self.out / s.st[role]).name}",
        }
        return run_tool(
            self.out,
            self.tmp / f"r{self.n}f{tag}",
            command,
            fp,
            name=name,
            src=src,
            env=env,
            small_parent=small_parent,
        )

    def sample(
        self,
        command: str,
        params: dict[str, Any],
        name: str,
        *,
        src: Path | None = None,
        limit: int = 100000,
        tag: str = "",
    ) -> Res:
        self.n += 1
        return run_tool(
            self.out,
            self.tmp / f"r{self.n}x{tag}",
            command,
            {**params, "limit": limit},
            name=name,
            src=src or self.src,
        )

    def cross_params(
        self,
        rules: dict[str, Any],
        *,
        cleans: list[Path],
        registry: Path,
        qa: list[Path] | None = None,
        registry_eval: Path | None = None,
        eval_qa: list[Path] | None = None,
        **over: Any,
    ) -> dict[str, Any]:
        kw: dict[str, Any] = {
            "cleans": [self.put(d, f"art://prep/{d.parent.name}@a") for d in cleans],
            "registry": self.put(registry, "art://pbench/reg@a"),
        }
        if qa:
            kw["qa"] = [self.put(q, "art://ingest/q@a") for q in qa]
        if registry_eval is not None:
            kw["registry_eval"] = self.put(registry_eval, "art://pbench/reg-eval@a")
        if eval_qa:
            kw["eval_qa"] = [self.put(q, "art://ingest/eq@a") for q in eval_qa]
        return self.env.cross_raw(rules, **kw, **over)


def read_docs(d: Path) -> dict[str, dict[str, Any]]:
    from pmodel_prep.shards import read_jsonl_zst

    return {
        r["id"]: r
        for sh in sorted((d / "documents").glob("shard_*.jsonl.zst"))
        for r in read_jsonl_zst(sh)
    }


def read_marks(d: Path) -> dict[str, dict[str, Any]]:
    from pmodel_prep.shards import read_jsonl_zst

    return (
        {
            r["id"]: r
            for sh in sorted((d / "marks").glob("shard_*.jsonl.zst"))
            for r in read_jsonl_zst(sh)
        }
        if (d / "marks").is_dir()
        else {}
    )


def read_attrs(d: Path) -> dict[str, dict[str, Any]]:
    """속성 사이드카 → {속성(짧은 이름): {문서 id: [[s, e, w], …]}}"""
    from pmodel_prep.shards import read_jsonl_zst

    out: dict[str, dict[str, Any]] = {}
    base = d / "attributes"
    if not base.is_dir():
        return out
    for sub in sorted(base.iterdir()):
        name = sub.name.replace("pmodel__prep__", "")
        out[name] = {}
        for sh in sorted(sub.glob("shard_*.jsonl.zst")):
            for r in read_jsonl_zst(sh):
                if r["attributes"]:
                    out[name][r["id"]] = r["attributes"][sub.name]
    return out
