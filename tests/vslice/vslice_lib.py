# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 무거운 모듈은 함수 안에서, 원천 꼴 전각 글자
"""세로 한 줄 수용 시험 공용 하네스(test-engineer) — 도구 단독 실행(protocol 1)·한 줄 사슬·독립 재계산·변조 사본.

도구는 spine 을 거치지 않고 계약의 명령 줄 그대로 띄운다(docs/design/vertical-slice.md §A1):
    <python> -m pmodel_<도구> <명령> --params <run>/params.json --out <output> --run-dir <run> [--precheck-only]
params.json = {bundle_version: 1, params, outputs{역할: 이름}, stage, run_id}. 데이터 도구는 workspace 인터프리터,
ckpt·cpt·eval 은 envs/train-hf 인터프리터(spine 요구 S3 와 같은 자리). 하위 프로세스는 netblock 으로 네트워크 차단.

검사 함수는 「제품과 다른 손」으로 계약 문안을 다시 계산한다(정규화 norm-1·조문 헤딩·적격·판시사항 분절·MMIDIDX 읽기).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from pmodel_core import manifest as mf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import make_upstream as mu  # noqa: E402

TYPES = REPO / "packages" / "pmodel-core" / "src" / "pmodel_core" / "spec" / "types.toml"
NETBLOCK = REPO / "packages" / "pmodel-testing" / "src" / "pmodel_testing" / "netblock"
PY_WS = Path(sys.executable)
PY_HF = REPO / "envs" / "train-hf" / "bin" / "python"
HF_TOOLS = ("ckpt", "cpt", "eval")
TOKENIZER_FIXTURE = HERE / "fixtures" / "tiny-tokenizer"
TOKENIZER_REPO = "vslice/tiny-tokenizer"
TOKENIZER_REV = (
    "0123456789abcdef0123456789abcdef01234567"  # fixtures/make_tokenizer.py REVISION 과 같음
)
GPU_FOR_TESTS = "1"  # 공통 규칙: GPU 0 은 구현 C, 시험은 1
OUTPUT_TOKEN = "<output>/"

# 계약 판 1 의 시험 값(config 의 값과 같은 꼴 — 배선용). 사람 값은 config 에서 읽지 않고 시험 상수로 고정(재현성).
TIME_SPLIT_AFTER = "2025-07"
ITEM_SAMPLING = {"per_statute": 1, "police_statute_max": 5, "police_ministries": ["경찰청"]}
PII_MASK = [
    "resident_id",
    "phone",
    "account",
    "passport",
    "driver_license",
    "foreigner_id",
    "email",
    "vehicle_plate",
    "street_address",
]
PII_KEEP = ["case_number", "statute_citation"]
TINY_MODEL = {
    "repo": None,
    "revision": None,
    "kind": "random_init",
    "params_b": None,
    "family": "tiny-random",
    "instruct_pair": None,
    "arch": "qwen3",
    "dims": {
        "hidden": 32,
        "layers": 1,
        "heads": 2,
        "kv_heads": 2,
        "intermediate": 64,
        "max_seq": 512,
    },
    "init_seed": 0,
    "tokenizer": {
        "repo": TOKENIZER_REPO,
        "revision": TOKENIZER_REV,
        "doc_sep_token": "<|endoftext|>",
    },
}
TINY_SCHEDULE = {
    "budget_tokens": 20_000,
    "seq_len": 32,
    "micro_batch": 4,
    "grad_accum": 1,
    "lr_peak": 1.0e-3,
    "warmup_steps": 2,
    "decay": "linear_to_zero",
    "seed": 0,
    "dtype": "bf16",
}
GENERIC_TITLES_V1 = [
    "목적",
    "정의",
    "벌칙",
    "과태료",
    "양벌규정",
    "시행일",
    "적용 범위",
    "적용범위",
    "다른 법률과의 관계",
    "권한의 위임",
    "권한의 위임·위탁",
    "규제의 재검토",
    "벌칙 적용에서 공무원 의제",
]  # derive.md §3.1 ⑤ 사본

#: 산출물 이름(recipes/police/recipe.yaml 의 「세로 한 줄」 주석 블록과 같은 이름)
NAMES = {
    "id_registry": "id-registry-v0",
    "suite_easy": "suite-easy-v0",
    "suite_main": "suite-main-v0",
    "blocklist": "blocklist-v0",
    "checkpoint": "tiny-init",
    "tokenizer": "tiny-tokenizer",
    "binidx": "cpt-tiny-binidx",
    "final": "cpt-tiny",
    "trace": "cpt-tiny-trace",
}


# ───────────────────────────── 제품 유무 ─────────────────────────────


def tool_present(tool: str) -> str | None:
    """없으면 무엇이 없는지(문자열), 있으면 None."""
    d = REPO / "tools" / tool
    miss = [p for p in ("tool.toml", f"src/pmodel_{tool}/__main__.py") if not (d / p).is_file()]
    return f"tools/{tool}: {', '.join(miss)} 없음(구현 전)" if miss else None


def require(*tools: str) -> None:
    """제품이 없으면 실패(건너뛰기가 아님 — 「구현 전이라 빨강」이 정상, 조율자 지시)."""
    why = [w for t in tools if (w := tool_present(t))]
    if why:
        pytest.fail("제품 없음 — " + " · ".join(why), pytrace=False)
    if any(t in HF_TOOLS for t in tools) and not PY_HF.is_file():
        pytest.skip(
            f"train-hf 인터프리터 없음 — {PY_HF} (외부 환경: 학습용 파이썬 환경을 만든 기계에서만 돎)"
        )  # 제품이 없는 것(위, 실패)과 달리 환경 자원이라 건너뜀


def gpu_ok() -> bool:
    if not PY_HF.is_file():
        return False
    r = subprocess.run(
        [str(PY_HF), "-c", "import torch,sys; sys.exit(0 if torch.cuda.device_count() else 1)"],
        env={**os.environ, "CUDA_VISIBLE_DEVICES": GPU_FOR_TESTS},
        capture_output=True,
    )
    return r.returncode == 0


# ───────────────────────────── 도구 띄우기 ─────────────────────────────


@dataclass
class Run:
    tool: str
    command: str
    rc: int
    status: dict[str, Any] | None
    log: str
    run_dir: Path
    out: Path
    outputs: dict[str, str]

    def art_dir(self, role: str) -> Path | None:
        v = (self.status or {}).get(role)
        if not isinstance(v, str):
            return None
        parts = Path(v).parts[-3:]  # spine 규칙: 끝 세 조각 <도구>/<이름>/<id12>
        d = self.out.joinpath(*parts)
        return d if (d / mf.MANIFEST_NAME).is_file() else None

    def need(self, role: str) -> Path:
        d = self.art_dir(role)
        if d is None:
            pytest.fail(
                f"[{self.tool} {self.command}] 산출 역할 {role!r} 없음 — rc={self.rc} status={json.dumps(self.status, ensure_ascii=False)[:600]}\n"
                f"--- 출력 끝 ---\n{self.log[-2500:]}",
                pytrace=False,
            )
        return d

    @property
    def error_type(self) -> str | None:
        return (self.status or {}).get("error_type")

    def failure_items(self) -> list[str]:
        return [
            str(f.get("item"))
            for f in (self.status or {}).get("failures") or []
            if isinstance(f, dict)
        ]

    def failure_errors(self) -> set[str]:
        """status(precheck-only 면 없음 — 그때는 says 로 출력을 봄)의 실패 항목들의 오류 이름 ∪ error_type(precheck 는 문제를 한 번에 모아 보고 — 첫 것만 보지 않음)."""
        errs = {
            str(f.get("error"))
            for f in (self.status or {}).get("failures") or []
            if isinstance(f, dict)
        }
        return errs | ({self.error_type} if self.error_type else set())

    def says(self, text: str) -> bool:
        """출력·status 어디에든 그 문자열(검사 이름·오류 이름)이 있나."""
        return text in self.log or text in json.dumps(self.status or {}, ensure_ascii=False)

    def brief(self) -> str:
        return (
            f"[{self.tool} {self.command}] rc={self.rc} error_type={self.error_type} items={self.failure_items()}\n"
            f"{self.log[-1500:]}"
        )


def _env(tool: str, out: Path, extra: dict[str, str] | None) -> dict[str, str]:
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    src = REPO / "tools" / tool / "src"
    e["PYTHONPATH"] = os.pathsep.join(
        [str(src), str(NETBLOCK), *filter(None, [os.environ.get("PYTHONPATH")])]
    )
    e.update(
        {
            "PMODEL_OUTPUT": str(out),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "UV_OFFLINE": "1",
            "PMODEL_NETBLOCK_LOG": str(out.parent / "netblock.log"),
        }
    )
    if tool in HF_TOOLS:
        e["CUDA_VISIBLE_DEVICES"] = GPU_FOR_TESTS
        e["HF_HOME"] = str(out.parent / "hf-home")
        e.pop("HF_HUB_CACHE", None)
    e.update(extra or {})
    return e


def run_tool(
    tool: str,
    command: str,
    params: dict[str, Any],
    *,
    out: Path,
    outputs: dict[str, str],
    run_id: str = "te",
    precheck_only: bool = False,
    env: dict[str, str] | None = None,
    timeout: float = 900,
    python: Path | None = None,
) -> Run:
    """도구 하나를 protocol 1 로 띄우고 status 를 읽는다. run 디렉터리 = <out>/_te_runs/<도구>.<명령>/<run_id>/."""
    out = Path(out)
    rd = out / "_te_runs" / f"{tool}.{command}" / run_id
    if rd.exists():
        shutil.rmtree(rd)
    rd.mkdir(parents=True)
    bundle = {
        "bundle_version": 1,
        "params": params,
        "outputs": outputs,
        "stage": f"te_{tool}_{command}",
        "run_id": run_id,
        "origin": {},
        "recipe": None,
    }
    (rd / "params.json").write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )
    py = python or (PY_HF if tool in HF_TOOLS else PY_WS)
    argv = [
        str(py),
        "-m",
        f"pmodel_{tool}",
        command,
        "--params",
        str(rd / "params.json"),
        "--out",
        str(out),
        "--run-dir",
        str(rd),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    try:
        p = subprocess.run(
            argv,
            cwd=REPO,
            env=_env(tool, out, env),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        rc, log = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        rc, log = -9, f"시간 초과 {timeout}s\n{e.stdout or ''}{e.stderr or ''}"
    sample = params.get("limit") is not None
    st = rd / ("status.sample.json" if sample else "status.json")
    status = json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None
    return Run(tool, command, rc, status, log, rd, out, outputs)


def run_postcheck(tool: str, art_dir: Path, *, out: Path, python: Path | None = None) -> Run:
    """개발 명령 `postcheck <산출물>`(공통 §A1 — 위치 인자). 안 받히면 `--out` 덧붙임·ingest 꼴 `--artifact` 순으로 다시."""
    py = python or (PY_HF if tool in HF_TOOLS else PY_WS)
    res = None
    for argv in ([str(art_dir)], [str(art_dir), "--out", str(out)], ["--artifact", str(art_dir)]):
        p = subprocess.run(
            [str(py), "-m", f"pmodel_{tool}", "postcheck", *argv],
            cwd=REPO,
            env=_env(tool, out, None),
            capture_output=True,
            text=True,
            timeout=600,
        )
        res = Run(tool, "postcheck", p.returncode, None, p.stdout + p.stderr, art_dir, out, {})
        if not (p.returncode == 2 and "usage:" in res.log):
            break
    return res


def art(d: Path) -> dict[str, str]:
    """산출물 → 파라미터 꼴 {ref, content_id, path}(path = <output>/<도구>/<이름>/<id12>)."""
    m = mf.read_manifest(d)
    assert m is not None, f"manifest 없음: {d}"
    tool, name, id12 = d.parts[-3:]
    return {
        "ref": f"art://{tool}/{name}@v{m['version']}",
        "content_id": m["content_id"],
        "path": f"{OUTPUT_TOKEN}{tool}/{name}/{id12}",
    }


def manifest(d: Path) -> dict[str, Any]:
    m = mf.read_manifest(d)
    assert m is not None, f"manifest 없음: {d}"
    return m


def measures(d: Path) -> dict[str, Any]:
    return json.loads((d / mf.MEASURES_NAME).read_text(encoding="utf-8"))


def name_dirs(out: Path, tool: str, name: str) -> list[Path]:
    nd = Path(out) / tool / name
    return (
        sorted(c for c in nd.iterdir() if (c / mf.MANIFEST_NAME).is_file()) if nd.is_dir() else []
    )


# ───────────────────────────── 샤드·파일 읽기 ─────────────────────────────


def rows(d: Path, sub: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in sorted((Path(d) / sub).glob("shard_*.jsonl.zst")):
        out += mu.read_jsonl_zst(p)
    return out


def read_json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def read_jsonl(p: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def write_rows(d: Path, sub: str, recs: list[dict[str, Any]]) -> None:
    for p in (Path(d) / sub).glob("shard_*.jsonl.zst"):
        p.unlink()
    if recs:
        mu.write_jsonl_zst(Path(d) / sub / "shard_000000.jsonl.zst", recs)


def recommit(
    src_dir: Path,
    mutate,
    *,
    out: Path | None = None,
    name: str | None = None,
    fields: dict[str, Any] | None = None,
) -> Path:
    """산출물의 사본을 고쳐(mutate(임시 경로)) spine 쓰기 규약으로 다시 확정 — manifest·content_id 는 맞고 내용만 틀린 음성 대조 재료.

    fields 로 manifest 필드를 바꿀 수 있음(예: parents·rights). resolved_config·measures·logs 도 함께 옮김(mutate 가 고칠 수 있음).
    """
    src_dir = Path(src_dir)
    m = manifest(src_dir)
    tool = src_dir.parts[-3]
    out = Path(out) if out else src_dir.parents[2]
    w = mf.ArtifactWriter(out, tool=tool, name=name or m["name"])
    for p in sorted(src_dir.rglob("*")):
        rel = p.relative_to(src_dir)
        if p.is_dir() or rel.as_posix() == mf.MANIFEST_NAME:
            continue
        dst = w.path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
    mutate(w.path)
    keep = {k: v for k, v in m.items() if k not in mf.COMPUTED_FIELDS}
    keep["name"] = name or m["name"]
    keep.update(fields or {})
    return w.commit(keep)


# ───────────────────────────── 독립 재계산(계약 문안 그대로, 제품과 다른 손) ─────────────────────────────


def norm1(s: str) -> str:
    """pbench.md §4.3 norm-1: NFC → casefold → 공백(str.isspace) 지움 → 유니코드 범주 P* 지움."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def block_keys(question: str, answer: str) -> tuple[str, str]:
    q = norm1(question)
    return (
        "sha256:" + hashlib.sha256(q.encode()).hexdigest(),
        "sha256:" + hashlib.sha256((q + "␞" + norm1(answer)).encode()).hexdigest(),
    )


_HEAD = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$")


def articles(text: str) -> list[dict[str, Any]]:
    """derive.md §3.1 헤딩 읽기 — [{key, title, body}] (원천 순서)."""
    lines = text.split("\n")
    out: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for ln in lines:
        m = _HEAD.match(ln)
        if m or ln.startswith("## "):
            if cur is not None:
                out.append(cur)
            cur = None
            if m:
                key = re.sub(r"\s+", "", m.group(1))
                title = unicodedata.normalize("NFC", m.group(4).strip()) if m.group(4) else None
                cur = {"key": key, "title": title, "lines": []}
            continue
        if cur is not None:
            cur["lines"].append(ln)
    if cur is not None:
        out.append(cur)
    for a in out:
        a["body"] = "\n".join(a.pop("lines")).strip()
    return out


def eligible_articles(text: str, generic: list[str] | None = None) -> list[str]:
    """article_eligible ①~⑥ 을 모두 지나는 조 열쇠(원천 순서). generic = 범용 제목 목록(기본 GENERIC_TITLES_V1)."""
    generic = GENERIC_TITLES_V1 if generic is None else generic
    arts = articles(text)
    keys = [a["key"] for a in arts]
    titles = [a["title"] for a in arts if a["title"]]
    ok = [
        a["key"]
        for a in arts
        if a["title"]
        and a["body"]
        and not a["body"].startswith("삭제")
        and keys.count(a["key"]) == 1
        and titles.count(a["title"]) == 1
        and a["title"] not in generic
    ]
    return ok if len(ok) >= 4 else []


def holding_items(text: str) -> list[str]:
    """derive.md §3.2 판시사항 분절 — `\\[\\d+\\]` 와 한글 음절 뒤가 아닌 열네 글자 `[가나다라마바사아자차카타파하]\\.` 에서 자름(D2-0189 ⑨)(표지 포함 조각, 앞뒤 공백 제거)."""
    m = re.search(r"^## 판시사항\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return []
    sec = m.group(1).strip()
    cuts = [
        x.start() for x in re.finditer(r"\[\d+\]|(?<![가-힣])[가나다라마바사아자차카타파하]\.", sec)
    ]
    if not cuts:
        return [sec] if sec else []
    pieces = [sec[a:b] for a, b in zip([0, *cuts], [*cuts, len(sec)], strict=True)]
    return [p.strip() for p in pieces if p.strip()]


def polarity_eligible(item: str) -> tuple[str, str] | None:
    """(쟁점, 표지) 또는 None — 끝이 (적극)/(소극), 표지 하나, 쟁점 10자 이상, 쟁점에 적극·소극 없음."""
    body = re.sub(r"^(\[\d+\]|[가나다라마바사아자차카타파하]\.)\s*", "", item)
    m = re.search(r"\((적극|소극)\)[.\s]*$", body)
    if not m or len(re.findall(r"\((?:적극|소극)\)", body)) != 1:
        return None
    issue = body[: m.start()].strip()
    if len(issue) < 10 or "적극" in issue or "소극" in issue:
        return None
    return issue, m.group(1)


def mmidx(idx: Path) -> dict[str, Any]:
    """MMIDIDX 판 1 읽기(mix.md §3 ⑥): 머리 + int32 길이 + int64 포인터 + int64 문서 색인."""
    b = Path(idx).read_bytes()
    if b[:9] != b"MMIDIDX\x00\x00":
        return {"error": f"머리 다름 {b[:9]!r}"}
    (ver,) = struct.unpack_from("<Q", b, 9)
    (code,) = struct.unpack_from("<B", b, 17)
    n, ndoc = struct.unpack_from("<QQ", b, 18)
    off = 34
    sizes = list(struct.unpack_from(f"<{n}i", b, off))
    off += 4 * n
    ptrs = list(struct.unpack_from(f"<{n}q", b, off))
    off += 8 * n
    docidx = list(struct.unpack_from(f"<{ndoc}q", b, off))
    return {
        "version": ver,
        "dtype_code": code,
        "n": n,
        "sizes": sizes,
        "pointers": ptrs,
        "doc_idx": docidx,
        "trailing": len(b) - off - 8 * ndoc,
    }


def ledger_problems(meas: dict[str, Any], tool: str) -> list[str]:
    """공통 §A4: in = out + Σ dropped(전체·입력마다)."""
    lg = meas.get(f"{tool}.ledger")
    if not isinstance(lg, dict):
        return [f"{tool}.ledger 없음"]
    probs = []

    def chk(where: str, x: dict[str, Any]) -> None:
        d = x.get("dropped") or {}
        if not isinstance(x.get("in"), int) or not isinstance(x.get("out"), int):
            probs.append(f"{where}: in·out 이 정수가 아님 {x}")
        elif x["in"] != x["out"] + sum(d.values()):
            probs.append(f"{where}: in {x['in']} ≠ out {x['out']} + Σdropped {sum(d.values())} {d}")

    chk("전체", lg)
    for k, v in (lg.get("by_input") or {}).items():
        chk(k, v)
    return probs


def no_abs_paths(d: Path) -> list[str]:
    """산출물 내용 파일(.json·.jsonl·.yaml·zst 샤드)에 이 기계 절대경로가 없나(공통 §A6)."""
    pats = [str(REPO), str(Path(d).parents[2]), "/home/", "/tmp/"]
    bad = []
    for p in sorted(Path(d).rglob("*")):
        if not p.is_file() or p.relative_to(d).parts[0] == "logs":
            continue
        try:
            txt = (
                "".join(json.dumps(r, ensure_ascii=False) for r in mu.read_jsonl_zst(p))
                if p.name.endswith(".jsonl.zst")
                else p.read_text(encoding="utf-8")
                if p.suffix in (".json", ".jsonl", ".yaml", ".txt")
                else ""
            )
        except (UnicodeDecodeError, OSError):
            continue
        bad += [f"{p.relative_to(d)}: {x}" for x in pats if x in txt]
    return bad


def parents_by_role(d: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for p in manifest(d).get("parents") or []:
        out.setdefault(p["role"], []).append(p["content_id"])
    return out


# ───────────────────────────── 가짜 HF 캐시 ─────────────────────────────


def make_hf_cache(root: Path, files: tuple[str, ...] | None = None) -> Path:
    """<root>/hf-home/hub/models--vslice--tiny-tokenizer/{refs/main, snapshots/<rev>/…} — huggingface_hub 캐시 꼴."""
    hub = Path(root) / "hf-home" / "hub" / "models--vslice--tiny-tokenizer"
    snap = hub / "snapshots" / TOKENIZER_REV
    snap.mkdir(parents=True, exist_ok=True)
    (hub / "refs").mkdir(exist_ok=True)
    (hub / "refs" / "main").write_text(TOKENIZER_REV, encoding="utf-8")
    for f in sorted(TOKENIZER_FIXTURE.iterdir()):
        if files is None or f.name in files:
            shutil.copyfile(f, snap / f.name)
    return snap


# ───────────────────────────── 한 줄 사슬 ─────────────────────────────


@dataclass
class Chain:
    """합성 상류 위에서 열 단계를 차례로(필요한 것만, 한 번씩). limit 이면 모든 단계가 표본 실행."""

    up: mu.Upstream
    limit: int | None = None
    runs: dict[str, Run] = field(default_factory=dict)
    fixture_registry: bool = (
        False  # True = pbench 대신 make_fixture_registry(prep·derive 를 pbench 와 떼어 시험)
    )

    @property
    def out(self) -> Path:
        return self.up.output_dir

    def fork(self, dest: Path) -> Chain:
        """이 사슬의 루트(output·corpus·recipe·hf-home) 전체를 dest 로 복사한 사슬 — 음성 대조는 별도 출력 루트에서만
        (같은 루트에 변조 산출물·캐시 포인터·판 번호를 남기지 않게, 구현 C 지적). 이미 돈 단계 기록도 새 자리로 옮김."""
        src_root = self.up.root.resolve()
        dest = Path(dest).resolve()
        shutil.copytree(src_root, dest, symlinks=True)

        def mv(p: Path) -> Path:
            p = Path(p).resolve()
            return dest / p.relative_to(src_root) if p.is_relative_to(src_root) else p

        arts = {
            k: {kk: (mv(vv) if isinstance(vv, Path) else vv) for kk, vv in v.items()}
            for k, v in self.up.arts.items()
        }
        up2 = mu.Upstream(
            dest, mv(self.up.output_dir), mv(self.up.corpus_dir), mv(self.up.sources_toml), arts
        )
        runs = {
            k: Run(r.tool, r.command, r.rc, r.status, r.log, mv(r.run_dir), mv(r.out), r.outputs)
            for k, r in self.runs.items()
        }
        return Chain(up2, limit=self.limit, runs=runs, fixture_registry=self.fixture_registry)

    def _lim(self, p: dict[str, Any]) -> dict[str, Any]:
        if self.limit is not None:
            p["limit"] = self.limit
        return p

    def _once(
        self, key: str, tool: str, command: str, params: dict[str, Any], outputs: dict[str, str]
    ) -> Run:
        if key not in self.runs:
            require(tool)
            self.runs[key] = run_tool(
                tool,
                command,
                params,
                out=self.out,
                outputs=outputs,
                run_id=key.replace("/", "_") + ("_sample" if self.limit else ""),
            )
        return self.runs[key]

    def text(self, src: str) -> dict[str, str]:
        return art(self.up.arts[src]["text"])

    # 1 holdout_ids
    def ids_params(self, **kw: Any) -> dict[str, Any]:
        p = {
            "text": [self.text(s) for s in ("law", "precedent", "admrul", "synth_denied")],
            "time_split_after": TIME_SPLIT_AFTER,
            "item_sampling": dict(ITEM_SAMPLING),
            "source_doc_policy": "keep_in_cpt",
            "regroup_keys": ["doc_id", "case_key", "context_hash"],
            "seed": 0,
        }
        p.update(kw)
        return self._lim(p)

    def ids(self) -> Path:
        if self.fixture_registry:
            if "ids" not in self.runs:
                d = make_fixture_registry(self.up)
                self.runs["ids"] = Run(
                    "pbench",
                    "fixture",
                    0,
                    {"id_registry": "/".join(d.parts[-3:])},
                    "",
                    d,
                    self.out,
                    {},
                )
            return self.runs["ids"].need("id_registry")
        return self._once(
            "ids", "pbench", "ids", self.ids_params(), {"id_registry": NAMES["id_registry"]}
        ).need("id_registry")

    def consumer_registry(self) -> Path:
        """P2 consumer control fixture; ids() still tests the real wiring producer.

        No actual pbench study execution is claimed. The fixture explicitly has
        producer=fixture and copies the actual wiring selection unchanged.
        """
        wiring = self.ids()
        if read_json(wiring / "registry.json")["purpose"] == "study":
            return wiring
        return make_consumer_study_fixture(wiring, out=self.out)

    # 2 clean
    def clean_params(self, src: str, **kw: Any) -> dict[str, Any]:
        # The shared chain uses the real prep2 producer, including its mandatory
        # config-backed parameters. Keep this fixture's explicit PII test rules.
        prep_tests = str(REPO / "tools/prep/tests")
        if prep_tests not in sys.path:
            sys.path.insert(0, prep_tests)
        import prep_fixture as pf  # noqa: PLC0415

        text = self.text(src)
        p = pf.clean_params(
            self.out,
            self.out / text["path"][len(OUTPUT_TOKEN) :],
            self.consumer_registry(),
            src,
            text=text,
            registry=art(self.consumer_registry()),
            pii_mask=list(PII_MASK),
            pii_keep=list(PII_KEEP),
        )
        p.update(kw)
        return self._lim(p)

    def clean(self, src: str) -> Path:
        name = f"{src.replace('_', '-')}-clean"
        params = self.clean_params(src)
        if self.limit is None:
            # Synthetic fixture only: obey prep2's sample -> approval -> full
            # protocol instead of disabling the producer approval gate.
            sample = self._once(
                f"clean_sample/{src}", "prep", "clean", {**params, "limit": 100000}, {"clean": name}
            ).need("clean")
            params["full_run_approval"] = f"D2-0001@{sample.name}"
        return self._once(f"clean/{src}", "prep", "clean", params, {"clean": name}).need("clean")

    # 3 derive_bench / 7 derive
    def derive_params(self, src: str, **kw: Any) -> dict[str, Any]:
        clean = self.clean(src)
        p = {"clean": art(clean), "registry": art(self.consumer_registry()), "seed": 0}
        if (mf.read_manifest(clean) or {}).get("contract_version", 1) >= 2:
            prep_tests = str(REPO / "tools/prep/tests")
            if prep_tests not in sys.path:
                sys.path.insert(0, prep_tests)
            import prep_fixture as pf  # noqa: PLC0415

            p["marks"] = art(pf.make_empty_marks(self.out, [clean]))
        p.update(kw)
        return self._lim(p)

    def bench(self, src: str) -> Path:
        return self._once(
            f"bench/{src}",
            "derive",
            "bench",
            self.derive_params(src),
            {"candidates": f"{src}-bench-candidates"},
        ).need("candidates")

    def train(self, src: str) -> Path:
        return self._once(
            f"train/{src}", "derive", "train", self.derive_params(src), {"training": f"{src}-train"}
        ).need("training")

    # 4 holdout
    def holdout_params(self, **kw: Any) -> dict[str, Any]:
        p = {
            "candidates": [art(self.bench(s)) for s in ("law", "precedent")],
            "registry": art(self.consumer_registry()),
            "position": "balanced_cyclic",
            "seed": 0,
        }
        p.update(kw)
        return self._lim(p)

    def holdout(self) -> Run:
        r = self._once(
            "holdout",
            "pbench",
            "holdout",
            self.holdout_params(),
            {k: NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")},
        )
        for role in ("suite_easy", "suite_main", "blocklist"):
            r.need(role)
        return r

    # 5 model_init
    def ckpt_run(self) -> Run:
        make_hf_cache(self.out.parent)
        return self._once(
            "ckpt",
            "ckpt",
            "import",
            {"model": json.loads(json.dumps(TINY_MODEL))},
            {"checkpoint": NAMES["checkpoint"], "tokenizer": NAMES["tokenizer"]},
        )

    def checkpoint(self) -> Path:
        return self.ckpt_run().need("checkpoint")

    def tokenizer(self) -> Path:
        return self.ckpt_run().need("tokenizer")

    # 8 mix
    def mix_params(self, **kw: Any) -> dict[str, Any]:
        h = self.holdout()
        p = {
            "corpus": [art(self.clean(s)) for s in ("law", "precedent", "admrul")],
            "derived": [art(self.train(s)) for s in ("law", "precedent")],
            "registry": art(self.consumer_registry()),
            "blocklist": art(h.need("blocklist")),
            "tokenizer": art(self.tokenizer()),
            "context_to_cpt": False,
        }
        clean_dirs = [self.clean(s) for s in ("law", "precedent", "admrul")]
        if any((mf.read_manifest(d) or {}).get("contract_version", 1) >= 2 for d in clean_dirs):
            prep_tests = str(REPO / "tools/prep/tests")
            if prep_tests not in sys.path:
                sys.path.insert(0, prep_tests)
            import prep_fixture as pf  # noqa: PLC0415

            p["marks"] = art(pf.make_empty_marks(self.out, clean_dirs))
        p.update(kw)
        return self._lim(p)

    def mix(self) -> Path:
        return self._once("mix", "mix", "cpt", self.mix_params(), {"binidx": NAMES["binidx"]}).need(
            "binidx"
        )

    # 9 cpt
    def cpt_params(self, **kw: Any) -> dict[str, Any]:
        p = {
            "train": art(self.mix()),
            "init": art(self.checkpoint()),
            "engine": "hf",
            "schedule": dict(TINY_SCHEDULE),
            "training_method": "full",
            "gpus": 1,
            "gpu_memory_gb": 80,
        }
        p.update(kw)
        return self._lim(p)

    def cpt_run(self) -> Run:
        return self._once(
            "cpt",
            "cpt",
            "train",
            self.cpt_params(),
            {"final": NAMES["final"], "trace": NAMES["trace"]},
        )

    # 6 baseline / 10 track
    def eval_params(self, tier: str, *, native: bool, **kw: Any) -> dict[str, Any]:
        suite = self.holdout().need(f"suite_{tier}")
        p: dict[str, Any] = {
            "suite": art(suite),
            "engine": "hf",
            "position": "balanced_cyclic",
            "bootstrap_n": 200,
            "ci_seed": 0,
        }
        if native:
            p["model_native"] = art(self.cpt_run().need("final"))
        else:
            p["model"] = art(self.checkpoint())
        p.update(kw)
        return self._lim(p)

    def evaluate(self, which: str, tier: str) -> Path:
        native = which == "track"
        return self._once(
            f"eval/{which}/{tier}",
            "eval",
            "evaluate",
            self.eval_params(tier, native=native),
            {"results": f"{which}-tiny-{tier}"},
        ).need("results")


# ───────────────────────────── 기대값 독립 계산(pbench 보존 규칙 — pbench.md §3) ─────────────────────────────


def docs_of(up: mu.Upstream, src: str) -> list[dict[str, Any]]:
    return rows(up.arts[src]["text"], "documents")


def to_ad(date: int) -> int:
    """단기 연호(연도 ≥ 4000) → 서기(−2333년)."""
    y = date // 10000
    return date - 23330000 if y >= 4000 else date


def _norm_case(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))


def _section(text: str, name: str) -> str | None:
    m = re.search(rf"^#{{2,3}} {re.escape(name)}\n\n(.*?)(?=\n\n#{{2,3}} |\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def precedent_links(
    docs: list[dict[str, Any]], *, court_check: bool = True
) -> list[tuple[str, str]]:
    """판례끼리 간선(문서 id 쌍): 같은 법원+사건번호, 원심판결 구간·연관판결 사슬(법원까지 같을 때만), 같은 dup_group."""
    index: dict[tuple[str, str], list[str]] = {}
    for d in docs:
        s = d["metadata"]["src"]
        for c in str(s["사건번호"]).split(","):
            index.setdefault((s["법원명"] if court_check else "", _norm_case(c)), []).append(
                d["id"]
            )
    edges: list[tuple[str, str]] = []
    for ids in index.values():
        edges += [(ids[0], x) for x in ids[1:]]
    for d in docs:
        refs: list[tuple[str, str]] = []
        low = _section(d["text"], "원심판결")
        if low and (m := re.match(r"(\S+법원)\s.*?선고\s+(\S+)\s+판결", low)):
            refs.append((m.group(1), m.group(2)))
        rel = _section(d["text"], "연관판결")
        for part in (rel or "").split("-"):
            bits = [b.strip() for b in part.split(",")]
            if len(bits) >= 3:
                refs.append((bits[0], bits[1]))
        for court, case in refs:
            for x in index.get((court if court_check else "", _norm_case(case)), []):
                if x != d["id"]:
                    edges.append((d["id"], x))
    by_hash: dict[str, list[str]] = {}
    for d in docs:
        if h := d["metadata"]["triage"].get("dup_group"):
            by_hash.setdefault(h, []).append(d["id"])
    for ids in by_hash.values():
        edges += [(ids[0], x) for x in ids[1:]]
    return edges


def components(nodes: list[str], edges: list[tuple[str, str]]) -> dict[str, str]:
    """노드 → 성분 대표(코드포인트 최솟값)."""
    parent = {n: n for n in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    return {n: find(n) for n in nodes}


def expected_registry(
    up: mu.Upstream,
    *,
    seed: int = 0,
    time_split_after: str = TIME_SPLIT_AFTER,
    sampling: dict[str, Any] | None = None,
    court_check: bool = True,
    dangi: bool = True,
    docs_override: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, dict[str, Any]]:
    """unit_id → {reason, train_policy, doc_id, item_key, kind}. 계약 문안(pbench.md §3)을 따로 계산."""
    samp = sampling or ITEM_SAMPLING
    src_docs = docs_override or {s: docs_of(up, s) for s in up.arts}
    cut = int(time_split_after.replace("-", "")) * 100 + 1
    units: dict[str, dict[str, Any]] = {}
    prec = src_docs.get("precedent", [])
    picked = []
    for d in prec:
        dt = d["metadata"]["src"].get("선고일자")
        if dt is None:
            continue
        ad = to_ad(dt) if dangi else dt
        if not (19000000 <= ad < 21000000) and dangi:
            continue
        if ad >= cut:
            picked.append(d["id"])
    comp = components([d["id"] for d in prec], precedent_links(prec, court_check=court_check))
    roots = {comp[i] for i in picked}
    for d in prec:
        if comp[d["id"]] in roots:
            units[f"doc:{d['id']}"] = {
                "kind": "doc",
                "doc_id": d["id"],
                "item_key": None,
                "train_policy": "exclude_doc",
                "reason": "time_split" if d["id"] in picked else "group_closure",
            }
    for docs in src_docs.values():
        for d in docs:
            if d["metadata"]["doc_kind"] != "law_main":
                continue
            src = d["metadata"]["src"]
            key = src["법령키"]
            police = any(
                x.strip() in samp["police_ministries"]
                for x in str(src.get("소관부처", "")).split(",")
            )
            k = samp["police_statute_max"] if police else samp["per_statute"]
            el = eligible_articles(d["text"])
            el.sort(key=lambda a: hashlib.sha256(f"holdout:{seed}:{key}#{a}".encode()).hexdigest())
            for a in el[:k]:
                units[f"item:{d['id']}#{a}"] = {
                    "kind": "item",
                    "doc_id": d["id"],
                    "item_key": a,
                    "train_policy": "exclude_item",
                    "reason": "item_sample",
                }
    return units


def registry_units(d: Path) -> dict[str, dict[str, Any]]:
    return {u["unit_id"]: u for u in rows(d, "units")}


def suite_items(d: Path) -> list[dict[str, Any]]:
    return rows(d, "items")


# ───────────────────────────── 토큰화 다시 하기(train-hf 의 tokenizers — 공통 §A8) ─────────────────────────────


def hf_encode(tokenizer_json: Path, texts: list[str]) -> list[list[int]]:
    """tokenizers.Tokenizer.from_file(...).encode(text, add_special_tokens=False).ids — mix·cpt·eval 과 같은 규칙(제품과 다른 프로세스)."""
    code = (
        "import json,sys; from tokenizers import Tokenizer; t=Tokenizer.from_file(sys.argv[1]); "
        "xs=json.load(sys.stdin); print(json.dumps([t.encode(x, add_special_tokens=False).ids for x in xs]))"
    )
    p = subprocess.run(
        [str(PY_HF), "-I", "-c", code, str(tokenizer_json)],
        input=json.dumps(texts),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(p.stdout)


def bin_docs(binidx: Path, dataset: str) -> list[list[int]]:
    """data/<dataset>.bin 을 idx 로 잘라 문서별 토큰 목록(int32 — mix.md §3 ④)."""
    ix = mmidx(binidx / "data" / f"{dataset}.idx")
    raw = (binidx / "data" / f"{dataset}.bin").read_bytes()
    return [
        list(struct.unpack_from(f"<{n}i", raw, ptr))
        for n, ptr in zip(ix["sizes"], ix["pointers"], strict=True)
    ]


def plain_render(rec: dict[str, Any]) -> str:
    """mix.md §3 ② plain-1: messages content 를 차례로 \\n 으로 이음(역할 표지·특수 토큰 없음)."""
    return "\n".join(m["content"] for m in rec["messages"])


TOKENIZER_REPO_B = "vslice/tiny-tokenizer-b"


def make_hf_cache_b(root: Path) -> Path:
    """둘째 토크나이저(같은 어휘 + NFC normalizer — 의미 해시·tokenizer_line 이 달라짐)를 같은 HF 캐시 꼴로."""
    hub = Path(root) / "hf-home" / "hub" / "models--vslice--tiny-tokenizer-b"
    snap = hub / "snapshots" / TOKENIZER_REV
    snap.mkdir(parents=True, exist_ok=True)
    (hub / "refs").mkdir(exist_ok=True)
    (hub / "refs" / "main").write_text(TOKENIZER_REV, encoding="utf-8")
    for f in sorted(TOKENIZER_FIXTURE.iterdir()):
        shutil.copyfile(f, snap / f.name)
    tj = json.loads((snap / "tokenizer.json").read_text(encoding="utf-8"))
    tj["normalizer"] = {"type": "NFC"}
    (snap / "tokenizer.json").write_text(
        json.dumps(tj, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return snap


def tokenizer_line_recompute(audit: dict[str, Any]) -> str:
    """ckpt.md §3 ② line = "sha256:" + sha256(semantics_sha256 ∥ \\n ∥ canonical_json(special_token_ids) ∥ \\n ∥ \\n.join(probe ids_sha256))."""
    body = "\n".join(
        [
            str(audit["semantics_sha256"]),
            mf.canonical_json(audit["special_token_ids"]).decode("utf-8"),
            "\n".join(p["ids_sha256"] for p in audit["probes"]),
        ]
    )
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def semantics_candidates(tokenizer_json: Path) -> set[str]:
    """tokenizer.json 을 파싱해 키 정렬·공백 없는 JSON 으로 다시 쓴 바이트의 sha256(ensure_ascii 두 꼴, 접두 유무)."""
    obj = json.loads(Path(tokenizer_json).read_text(encoding="utf-8"))
    out = set()
    for ea in (False, True):
        h = hashlib.sha256(
            json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=ea).encode("utf-8")
        ).hexdigest()
        out |= {h, "sha256:" + h}
    return out


def file_sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def weights_sha(d: Path) -> str:
    return hashlib.sha256(
        b"".join(file_sha(p).encode() for p in sorted((Path(d) / "model").glob("*.safetensors")))
    ).hexdigest()


# ───────────────────────────── 시험용 보존 ID 판(가짜 pbench 산출 — 계약 문안으로 직접 계산) ─────────────────────────────


def make_fixture_registry(
    up: mu.Upstream,
    *,
    name: str = "id-registry-fixture",
    seed: int = 0,
    drop: set[str] | None = None,
    keep: set[str] | None = None,
    limit: int | None = None,
    purpose: str = "study",
) -> Path:
    """expected_registry 를 명시적 합성 study id_registry 꼴로 spine API 로 써 둠 — prep·derive 를 pbench 와 떼어 시험(그 도구 계약만 보게).

    group_id: 판례 문서 = 성분 안 판례정보일련번호 최솟값 `group:<열쇠>`, 항목 = `group:<법령키>#<조>`(자기 하나가 묶음).
    """
    units = expected_registry(up, seed=seed)
    prec = docs_of(up, "precedent")
    comp = components([d["id"] for d in prec], precedent_links(prec))
    key = {d["id"]: str(d["metadata"]["src"]["판례정보일련번호"]) for d in prec}
    law_key = {
        d["id"]: d["metadata"]["src"]["법령키"]
        for s in up.arts
        for d in docs_of(up, s)
        if d["metadata"]["doc_kind"].startswith("law_")
    }
    recs = []
    for uid, u in sorted(units.items()):
        if (drop and uid in drop) or (keep is not None and uid not in keep):
            continue
        if u["kind"] == "doc":
            members = [k for k, v in comp.items() if v == comp[u["doc_id"]]]
            gid = "group:" + min(key[m] for m in members)
        else:
            gid = f"group:{law_key[u['doc_id']]}#{u['item_key']}"
        recs.append(
            {
                "unit_id": uid,
                "kind": u["kind"],
                "source": u["doc_id"].split(":")[0].replace("prec", "precedent"),
                "doc_id": u["doc_id"],
                "item_key": u["item_key"],
                "group_id": gid,
                "reason": u["reason"],
                "train_policy": u["train_policy"],
            }
        )
    texts = [art(up.arts[s]["text"]) for s in up.arts]
    counts: dict[str, int] = {}
    for r in recs:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    params = {
        "fixture": "tests/vslice/vslice_lib.py make_fixture_registry",
        "purpose": purpose,
        "text": texts,
        "seed": seed,
        "time_split_after": TIME_SPLIT_AFTER,
        "item_sampling": ITEM_SAMPLING,
        "source_doc_policy": "keep_in_cpt",
        "regroup_keys": ["doc_id", "case_key", "context_hash"],
        "limit": limit,  # 정수면 표본 판(manifest.is_sample_artifact)
    }
    body = {
        "tool": "pbench",
        "tool_version": "0.1.0",
        "role": "id_registry",
        "command": "ids",
        "contract_version": 1,
        "params": params,
        "params_hash_excludes": ["log_level"],
        "parents_in_run": {},
    }
    w = mf.ArtifactWriter(up.output_dir, tool="pbench", name=name)
    (w.path / "registry.json").write_text(
        json.dumps(
            {
                "version": "v0",
                "purpose": purpose,
                "rules_version": 1,
                "seed": seed,
                "regroup_keys": params["regroup_keys"],
                "sources": sorted(up.arts),
                "inputs": [{"role": "text", "content_id": t["content_id"]} for t in texts],
                "counts": counts,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    if recs:
        mu.write_jsonl_zst(w.path / "units" / "shard_000000.jsonl.zst", recs)
    mf.write_resolved_config(w.path, body=body)
    (w.path / mf.MEASURES_NAME).write_text(
        json.dumps({"vslice.fixture": "make_fixture_registry"}) + "\n", encoding="utf-8"
    )
    ph = mf.params_hash(params)
    parents = [{"content_id": t["content_id"], "role": "text"} for t in texts]
    dk = mf.derivation_key(
        parents=parents,
        params_hash=ph,
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="pbench",
        tool_version="0.1.0",
        engine="builtin",
        engine_versions={"fixture": "1"},
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return w.commit(
        {
            "chat_line": None,
            "contract_version": 1,
            "derivation_key": dk,
            "measures": mf.MEASURES_NAME,
            "name": name,
            "params_hash": ph,
            "parents": parents,
            "producer": {
                "engine": "builtin",
                "engine_versions": {"fixture": "1"},
                "git_sha": "unknown",
                "image_digest": None,
                "tool": "pbench",
                "tool_version": "0.1.0",
            },
            "provenance_class": "derived",
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "resumed_from": None,
            "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
            "tokenizer_line": None,
            "type": "id_registry",
        }
    )


# ───────────────────────────── MMIDIDX 골든 쓰기(Megatron _IndexWriter 바이트 꼴 — 손으로 짬, mix.md §3 ⑥·D2-0189 ⑯) ─────────────────────────────

_MEGATRON_DTYPE_CODES = {
    "uint8": 1,
    "int8": 2,
    "int16": 3,
    "int32": 4,
    "int64": 5,
    "float64": 6,
    "float32": 7,
    "uint16": 8,
}


def golden_idx(sizes: list[int], dtype: str = "int32") -> bytes:
    """Megatron-Core `_IndexWriter.write(sequence_lengths, sequence_modes=None, document_indices)` 와 같은 바이트:
    머리 `MMIDIDX\x00\x00` · `<Q` 판 1 · `<B` dtype 코드 · `<Q` 시퀀스 수 · `<Q` 문서 색인 수(= 문서 수 + 1, [0, 1, …, n])
    · int32 길이 · int64 바이트 포인터(누적 길이 × 원소 크기) · int64 문서 색인. 문서 하나 = 시퀀스 하나(판 1)."""
    item = {"int32": 4, "int64": 8, "uint16": 2, "uint8": 1}[dtype]
    n = len(sizes)
    ptrs, acc = [], 0
    for x in sizes:
        ptrs.append(acc)
        acc += x * item
    doc_idx = list(range(n + 1))
    return (
        b"MMIDIDX\x00\x00"
        + struct.pack("<Q", 1)
        + struct.pack("<B", _MEGATRON_DTYPE_CODES[dtype])
        + struct.pack("<Q", n)
        + struct.pack("<Q", len(doc_idx))
        + struct.pack(f"<{n}i", *sizes)
        + struct.pack(f"<{n}q", *ptrs)
        + struct.pack(f"<{len(doc_idx)}q", *doc_idx)
    )


def distractors_of_held(
    up: mu.Upstream, registry_dir: Path, *, seed: int = 0
) -> dict[tuple[str, str], set[tuple[str, str]]]:
    """보존 항목 → bench 규칙으로 고른 오답 조(derive.md §3.1·D2-0189 ⑧)."""
    docs = {d["id"]: d for s in up.arts for d in docs_of(up, s)}
    out = {}
    for u in registry_units(registry_dir).values():
        if u["kind"] != "item":
            continue
        elig = eligible_articles(docs[u["doc_id"]]["text"])
        others = sorted(
            (k for k in elig if k != u["item_key"]),
            key=lambda c, u=u: hashlib.sha256(
                f"distract:{seed}:{u['doc_id']}#{u['item_key']}#{c}".encode()
            ).hexdigest(),
        )[:3]
        out[(u["doc_id"], u["item_key"])] = {(u["doc_id"], k) for k in others}
    return out


def leak_victim(up: mu.Upstream, registry_dir: Path) -> tuple[str, str]:
    """registry 에서 지웠을 때 학습 레코드로 새어 나오는 보존 항목 — 다른 보존 항목의 오답 조가 아닌 것(그러면 ⑧ 로 여전히 빠짐)."""
    dis = distractors_of_held(up, registry_dir)
    cand = sorted(k for k in dis if not any(k in v for kk, v in dis.items() if kk != k))
    assert cand, "fixture 에 오답 조가 아닌 보존 항목이 없음 — 누출 음성 대조를 세울 수 없음"
    return cand[0]


def make_consumer_study_fixture(wiring: Path, *, out: Path) -> Path:
    """Explicit synthetic control for prep2; not a pbench study output.

    Actual pbench wiring units/inputs are retained byte for byte. The new
    artifact declares producer=fixture and its purpose in params.fixture.
    """
    body_old = mf.read_resolved_config(wiring / mf.RESOLVED_CONFIG_NAME)["body"]
    header = read_json(wiring / "registry.json")
    assert header["purpose"] == "wiring"
    header["purpose"] = "study"
    params = {
        "wiring": art(wiring),
        "limit": body_old["params"].get("limit"),
        "fixture": "synthetic study control from actual wiring; no study producer execution",
    }
    body = {
        "tool": "fixture",
        "tool_version": "0.1.0",
        "role": "registry",
        "command": "study-control",
        "contract_version": 1,
        "params": params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    parents = [{"role": "wiring", "content_id": manifest(wiring)["content_id"]}]
    name = "consumer-study-" + wiring.name
    writer = mf.ArtifactWriter(out, tool="fixture", name=name)
    if (wiring / "units").is_dir():
        shutil.copytree(wiring / "units", writer.path / "units")
    (writer.path / "registry.json").write_text(
        json.dumps(header, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )
    mf.write_resolved_config(writer.path, body=body)
    (writer.path / mf.MEASURES_NAME).write_text(
        json.dumps({"vslice.fixture": params["fixture"]}) + "\n"
    )
    key = mf.derivation_key(
        parents=parents,
        params_hash=mf.params_hash(params),
        resolved_config_sha256=mf.resolved_config_sha256(body=body),
        tool="fixture",
        tool_version="0.1.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return writer.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": "id_registry",
            "provenance_class": "derived",
            "parents": parents,
            "producer": {
                "tool": "fixture",
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": mf.params_hash(params),
            "resolved_config": mf.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
            "measures": mf.MEASURES_NAME,
        }
    )
