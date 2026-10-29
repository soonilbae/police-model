# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""pdf2md 시험 도우미(test-engineer, 계약 판 1 — docs/tools/pdf2md.md §10).

- 도구는 언제나 **하위 프로세스**로 부른다(spine 실행 규약 protocol 1, spine.md §5.4):
  `python -m pmodel_pdf2md convert --params <bundle.json> --out <output_dir> --run-dir <run_dir> --corpus-dir <corpus> [--precheck-only]`
  — 네트워크는 pmodel_testing/netblock(sitecustomize)으로 막고, 엔진은 `engine = fake`(결정적 가짜 엔진, §3.3.5).
- `src` 를 주면 제품 소스 대신 그 사본을 쓴다(음성 대조 — 소스 트리는 건드리지 않음).
- 파라미터 기본값은 레시피 config(recipes/police/config.yaml convert.*)에서 읽는다(시험이 값을 지어내지 않게).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
ROOT = TOOL.parents[1]
# 음성 대조: 하위 pytest 에 env PDF2MD_TE_SRC=<깨뜨린 제품 사본의 src> 를 주면 모든 시험이 그 사본을 쓴다(소스 트리는 건드리지 않음)
SRC = Path(os.environ["PDF2MD_TE_SRC"]) if os.environ.get("PDF2MD_TE_SRC") else TOOL / "src"
TESTING_SRC = ROOT / "packages/pmodel-testing/src"
NETBLOCK = TESTING_SRC / "pmodel_testing/netblock"
TYPES_TOML = ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
OUT_NAME = "synth-md"
FAKE_FAULT_ENV = "PMODEL_PDF2MD_FAKE_FAULT"
NO_CACHE_ENV = "PMODEL_PDF2MD_NO_ENGINE_CACHE"
ENGINE_PY_ENV = "PMODEL_PDF2MD_ENGINE_PYTHON"

for _p in (HERE, TESTING_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def lock_mineru() -> str:
    """엔진 lock(containers/extract-gpu/uv.lock)의 mineru 판 — 제품 코드를 거치지 않고 잠금 파일을 직접 읽는다(시험이 판을 흉내 내지 않게)."""
    import tomllib

    d = tomllib.loads((ROOT / "containers/extract-gpu/uv.lock").read_text(encoding="utf-8"))
    return next(p["version"] for p in d["package"] if p["name"] == "mineru")


def load_fixture_module(name: str):
    spec = importlib.util.spec_from_file_location(
        f"pdf2md_{name}", HERE / "fixtures" / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MK = load_fixture_module("make_pdfs")
RAW = load_fixture_module("make_raw")


def expect() -> dict[str, dict]:
    return json.loads((HERE / "fixtures/EXPECT.json").read_text(encoding="utf-8"))["fixtures"]


def config_convert() -> dict[str, Any]:
    import yaml

    return yaml.safe_load((ROOT / "recipes/police/config.yaml").read_text(encoding="utf-8"))[
        "convert"
    ]


def base_params(**over: Any) -> dict[str, Any]:
    """레시피 config 값 + engine = fake + tier = flash(config 의 tier 는 decide_after_pilot — 파일럿은 명령 줄로 등급을 줌, §5.2)."""
    c = config_convert()
    t = c["pdf_triage"]
    p: dict[str, Any] = {
        "engine": "fake",
        "engine_version": None,
        "tier": "flash",
        "non_text_layer_chars": c["pdf_non_text_layer_chars"],
        "respace": c["respace"],
        "spacing_detect_word_len": c["spacing_word_len"]["detect"],
        "spacing_fail_word_len": c["spacing_word_len"]["fail"],
        "page_min_chars": t["page_min_chars"],
        "garbled_page_share": t["garbled_page_share"],
        "garbled_file_share": t["garbled_file_share"],
        "hangul_missing_char_ratio": t["hangul_missing_char_ratio"],
        "invisible_ocr_layer": t["invisible_ocr_layer"],
        "revive_prior_ocr_only": None,
        "seed": 0,
        "sample": None,
        "limit": None,
    }
    # 판이 오르며 config convert.pdf_triage 에 새 잎(예: 판 1.2 의 경로 조각 수 문턱)이 생기면 같은 이름 파라미터로 따라감
    # (recipe params_from_config 는 잎 하나 = 파라미터 하나 — §2.3). revive_prior_ocr_only 는 kci run 에만 배선되므로 기본 null.
    for k, v in t.items():
        if k not in p and k != "revive_prior_ocr_only" and not isinstance(v, dict):
            p[k] = v
    if "sample_cap" in (SRC / "pmodel_pdf2md/params.py").read_text(encoding="utf-8"):
        # 판 1.6(D2-0190 ②): 승인 없는 표본의 파일 수 상한(레시피는 그 원천의 파일럿 수를 배선). 시험 합성 입력은 많아야 수십 개라 넉넉히
        p["sample_cap"] = SAMPLE_CAP
    p.update(over)
    return p


@dataclass
class Run:
    proc: subprocess.CompletedProcess
    out: Path
    run_dir: Path
    status: dict | None
    params: dict

    @property
    def rc(self) -> int:
        return self.proc.returncode

    @property
    def art(self) -> Path | None:
        """status.json 의 역할 `md` 경로(출력 루트 기준 끝 세 조각)를 이 기계의 출력 루트 아래에서 찾음."""
        if not self.status or not isinstance(self.status.get("md"), str):
            return None
        parts = Path(self.status["md"]).parts[-3:]
        d = self.out.joinpath(*parts)
        return d if d.is_dir() else None

    def text(self) -> str:
        return (self.proc.stdout or "") + (self.proc.stderr or "")

    def codes(self) -> list[str]:
        """status.json 의 오류 이름(error_type + failures[].error)."""
        s = self.status or {}
        out = [s.get("error_type")] if s.get("error_type") else []
        out += [
            f.get("error")
            for f in (s.get("failures") or [])
            if isinstance(f, dict) and f.get("error")
        ]
        return out

    def __str__(self) -> str:
        return f"rc={self.rc}\nstatus={json.dumps(self.status, ensure_ascii=False)[:1500]}\n--- 출력 ---\n{self.text()[-3000:]}"


TEST_DECISION = "D2-9999"  # 시험용 결정 번호 자리표시(장부에 없음)
SAMPLE_CAP = 100  # 시험 공통 sample_cap(합성 입력 파일 수보다 큼)


def approval_supported(src: Path | None = None) -> bool:
    """제품이 판 1.4 의 전체 실행 승인(full_run_approval)을 받는가 — 구현 전후 모두 같은 시험이 돌게."""
    return "full_run_approval" in (Path(src or SRC) / "pmodel_pdf2md/params.py").read_text(
        encoding="utf-8"
    )


def run_convert(
    base: Path,
    params: dict,
    *,
    corpus: Path,
    out: Path | None = None,
    work: Path | None = None,
    src: Path | None = None,
    extra_env: dict[str, str] | None = None,
    precheck_only: bool = False,
    timeout: int = 300,
    cwd: Path | None = None,
    tag: str = "run",
    approve: bool = True,
    out_name: str = OUT_NAME,
) -> Run:
    """approve = 전체 실행(표본 아님)이면 먼저 같은 파라미터로 1파일 표본 실행(이름 `<out_name>-pilot`)을 돌려 그 산출물 id 로
    full_run_approval(판 1.4 — `D2-9999@<id 12자>`, 결정 번호는 시험용 자리표시)을 채움. 승인 자체를 시험할 때는 approve=False."""
    out = out or base / "out"
    work = work or base / "work"
    run_dir = base / f"{tag}_dir"
    for d in (out, work, run_dir):
        d.mkdir(parents=True, exist_ok=True)
    full = params.get("sample") is None and params.get("limit") is None
    if approve and full and "full_run_approval" not in params and approval_supported(src):
        pilot = run_convert(
            base,
            {**params, "sample": {"files": 1}},
            corpus=corpus,
            out=out,
            work=work.parent
            / f"{work.name}_pilot",  # 엔진 결과 캐시를 나눔 — 본 실행의 캐시 적중 수가 표본 실행에 물들지 않게
            src=src,
            # 정체 밖 손잡이(재개 시험의 죽기 손잡이)는 표본에 넘기지 않음 — 엔진 정체를 바꾸는 손잡이(고장·시간 상한)는 그대로
            extra_env={
                k: v for k, v in (extra_env or {}).items() if k != "PMODEL_PDF2MD_CRASH_AFTER"
            },
            timeout=timeout,
            cwd=cwd,
            tag=f"{tag}_pilot",
            approve=False,
            out_name=f"{out_name}-pilot",
        )
        if pilot.art is not None:
            params = {**params, "full_run_approval": f"{TEST_DECISION}@{pilot.art.name}"}
    bundle = {"params": params, "outputs": {"md": out_name}, "origin": {}, "recipe": None}
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(bundle, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env.update(
        {
            # 바깥 PYTHONPATH 는 뒤에 이어 붙임(지우면 그 경로로만 설치된 의존이 사라짐 — P0 교훈)
            "PYTHONPATH": os.pathsep.join(
                [str(NETBLOCK), str(src or SRC), *filter(None, [os.environ.get("PYTHONPATH")])]
            ),
            "PMODEL_OUTPUT": str(out),
            "PMODEL_CORPUS": str(corpus),
            "PMODEL_WORK": str(work),
            "PMODEL_NETBLOCK_LOG": str(base / f"{tag}_netblock.log"),
            "HF_HUB_OFFLINE": "1",
            "UV_OFFLINE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    env.update(extra_env or {})
    argv = [
        sys.executable,
        "-m",
        "pmodel_pdf2md",
        "convert",
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
        "--corpus-dir",
        str(corpus),
    ]
    if precheck_only:
        argv.append("--precheck-only")
    proc = subprocess.run(
        argv,
        cwd=str(cwd or ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    sample = params.get("sample") is not None or params.get("limit") is not None
    sp = run_dir / ("status.sample.json" if sample else "status.json")
    status = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return Run(proc, out, run_dir, status, params)


def make_input(
    base: Path,
    names: list[str] | None = None,
    *,
    rename: dict[str, str] | None = None,
    rows_over: dict[str, dict] | None = None,
    sample: dict | None = None,
    rights: dict | None = None,
    raw_name: str = "synth-raw",
    source: str | None = None,
) -> tuple[Path, Path, dict, dict[str, dict]]:
    """합성 corpus + raw_files. 돌려줌: (corpus, out, raw 파라미터, {이름: 기대(+rel)})."""
    corpus, out = base / "corpus", base / "out"
    ents = RAW.write_corpus(corpus, names, rename=rename)
    src_kw = {"source": source} if source else {}
    rows = [RAW.raw_row(e, **src_kw, **(rows_over or {}).get(n, {})) for n, e in ents.items()]
    ref = RAW.write_raw_files(out, rows, name=raw_name, sample=sample, rights=rights, **src_kw)
    return corpus, out, ref, ents


def records(art: Path) -> dict[str, dict]:
    from pmodel_testing.md_docs_oracle import read_md_docs

    return {r["source_id"]: r for r in read_md_docs(art)}


def measures(art: Path) -> dict:
    return json.loads((art / "measures.json").read_text(encoding="utf-8"))


def manifest(art: Path) -> dict:
    return json.loads((art / "manifest.json").read_text(encoding="utf-8"))


def page_slices(rec: dict) -> dict[int, str]:
    """쪽 → 본문 범위의 글(표식 뒤 ~ 다음 표식 앞)."""
    md = rec["md"]
    return {it["page"]: md[it["start_char"] : it["end_char"]] for it in rec["page_map"]}


def nonspace(s: str) -> str:
    return "".join(ch for ch in s if not ch.isspace())


def page_flags(rec: dict) -> dict[int, list[str]]:
    return {it["page"]: list(it.get("flags") or []) for it in rec["page_map"]}


REPO_FILES = (
    "containers/extract-gpu",
    "tools/pdf2md/tool.toml",
    "tools/pdf2md/LICENSES",
    "packages/pmodel-core/src/pmodel_core/spec/types.toml",
)


def make_repo(dst: Path) -> tuple[Path, Path]:
    """제품 사본을 둘 가짜 저장소 뿌리 — 도구가 자기 파일 위치에서 저장소 뿌리를 찾으므로(run.REPO_ROOT = src 의 네 단계 위)
    `<dst>/tools/pdf2md/src` 에 src 를 두고 도구가 읽는 저장소 파일(엔진 lock·라이선스·types.toml)을 함께 복사. 돌려줌 (뿌리, src)."""
    src = dst / "tools/pdf2md/src"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for rel in REPO_FILES:
        a = ROOT / rel
        if a.is_dir():
            shutil.copytree(a, dst / rel)
        elif a.is_file():
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, dst / rel)
    return dst, src


def copy_src(dst: Path) -> Path:
    """음성 대조용 제품 사본(가짜 저장소 안) — 돌려줌: src 경로(env PDF2MD_TE_SRC·run_convert(src=…) 에 줌)."""
    return make_repo(dst / "repo")[1]


def mutate(src_copy: Path, rel: str, old: str, new: str, *, count: int = 1) -> None:
    """제품 사본의 한 자리를 바꿈. 바꿀 글이 사본에 없으면 실패(대조가 조용히 무력화되지 않게)."""
    p = src_copy / "pmodel_pdf2md" / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n >= 1, (
        f"음성 대조 대상 글이 {rel} 에 없다 — 제품이 바뀌었으면 대조를 새 줄에 맞춰야 함: {old!r}"
    )
    assert count == 0 or n == count, (
        f"{rel}: 대상 글이 {n}번 나옴(기대 {count}) — 더 좁게 잡아야 함: {old!r}"
    )
    p.write_text(s.replace(old, new), encoding="utf-8")


def sha_path_order(rels: list[str]) -> list[str]:
    """표본 고르기 순서(§5.1): NFC 상대경로의 sha256(UTF-8) 오름차순."""
    import unicodedata

    return sorted(
        rels,
        key=lambda r: hashlib.sha256(unicodedata.normalize("NFC", r).encode("utf-8")).hexdigest(),
    )


# 빠른 묶음의 전체 합성 입력(fake 엔진) — long_40p(쪽 40, 고장 손잡이 시험 몫)·실엔진 전용 fixture 는 뺌
FULL_SET = [
    n
    for n, e in expect().items()
    if n != "long_40p" and not e.get("engine_only") and not e.get("solo")
]


def tamper_engine_cache(work: Path, fn) -> int:
    """엔진 결과 캐시(계약 §3.3.6 — `<work>/pdf2md/engine_cache/<키 앞 2자>/<키>.json.zst` + `.meta.json{key, sha256, size}`)의 결과를 fn(dict)
    으로 바꿔 다시 씀(meta 의 sha256·크기도 맞춤). 가짜 엔진이 내지 못하는 엔진 출력(표 블록·다른 쪽 크기)을 종단 실행에 넣는 자리.
    돌려줌: 바꾼 항목 수."""
    import zstandard

    n = 0
    for blob in sorted((work / "pdf2md/engine_cache").rglob("*.json.zst")):
        meta_p = blob.with_name(blob.name[: -len(".json.zst")] + ".meta.json")
        res = json.loads(zstandard.ZstdDecompressor().decompress(blob.read_bytes()))
        new = fn(res)
        if new is None:
            continue
        data = zstandard.ZstdCompressor(level=3).compress(
            json.dumps(new, ensure_ascii=False, sort_keys=True).encode("utf-8")
        )
        blob.write_bytes(data)
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        meta.update(sha256=hashlib.sha256(data).hexdigest(), size=len(data))
        meta_p.write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")
        n += 1
    return n


def norm_box(box_pt, w: float = 595.0, h: float = 842.0) -> list[float]:
    """pt(원점 왼쪽 아래) → 0~1(원점 왼쪽 위) — model.py 좌표 규약."""
    x0, y0, x1, y1 = box_pt
    return [x0 / w, (h - y1) / h, x1 / w, (h - y0) / h]
