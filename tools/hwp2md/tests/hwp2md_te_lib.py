# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, S603, N803, N806, SIM102, SIM115 — 한글 문자열은 의도, 무거운 모듈은 늦게 import, 하위 프로세스는 도구 실행
"""hwp2md 시험 공용(test-engineer, 계약 판 1 — 2026-10-23). 구현을 보지 않고 계약만 보고 짓는다.

층:
  ① 합성 원천: fixtures/make_fixtures.py 를 세션마다 임시 디렉터리에 만들고(ingest 관례 — 생성기만 커밋),
     corpus_dir 아래에 복사해 raw_files 행을 짓는다(`Corpus`).
  ② 입력 산출물: pmodel_core.manifest 로 진짜 규약의 raw_files(·text_jsonl) 산출물을 쓴다(`write_raw` · `write_text`).
  ③ 도구 실행: spine 실행 규약 protocol 1 의 명령 줄 그대로(`run_convert`) — `<python> -m pmodel_hwp2md convert --params
     <꾸러미> --out <output> --run-dir <run> --corpus-dir <corpus>`, env PMODEL_OUTPUT·CORPUS·WORK, 네트워크 차단 sitecustomize.
  ④ 엔진 자리: `<work_dir>/tools/bin/rhwp` 에 진짜 rhwp(심볼릭 링크) 또는 가짜(fixtures/fake_rhwp.py + rhwp.fake.json).
  ⑤ 독립 오라클: md_docs 형 검사(types.toml checks ∪ requires) + 도구 고유 검사 + 고르기·표본·층 고르기 재계산.
     pmodel_testing 에 md_docs 오라클이 아직 없어 여기 둔다(보고: 오라클 갱신 필요).
"""

from __future__ import annotations

import hashlib
import html.parser
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
ROOT = TOOL.parents[1]
FIX = HERE / "fixtures"
TYPES_TOML = ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
TOOL_TOML = TOOL / "tool.toml"
CONTRACT_MD = ROOT / "docs/tools/hwp2md.md"
CONFIG_YAML = ROOT / "recipes/police/config.yaml"
CONFIG_DIR = (
    ROOT / "recipes/police/config"
)  # 설정을 나눈 뒤(ingest.md §22.1) 단계 몫은 config/*.yaml


def config_text() -> str:
    """config.yaml ⊕ config/*.yaml 의 글(주석 포함) — 어느 파일에 있든 주석·키 위치를 글로 볼 때."""
    return "\n".join(
        p.read_text(encoding="utf-8") for p in (CONFIG_YAML, *sorted(CONFIG_DIR.glob("*.yaml")))
    )


def config_base() -> dict:
    from pmodel_core.recipe import read_base_config

    return read_base_config(ROOT / "recipes/police")


NETBLOCK = ROOT / "packages/pmodel-testing/src/pmodel_testing/netblock"
OUTPUT_TOKEN = "<output>/"

RHWP_FORMATS = ("hwp", "hwpx", "hml")
APPROVAL_NO = "D2-9999"  # 시험용 가짜 결정 번호(도구는 장부를 읽지 않음 — §0)
FAIL3 = ("conversion_error", "conversion_timeout", "encrypted")
INGEST_FORMATS = ("hwp", "hwpx", "hml", "docx", "xlsx")


def load_toml(p: Path) -> dict:
    import tomllib

    with open(p, "rb") as f:
        return tomllib.load(f)


def tool_doc() -> dict:
    return load_toml(TOOL_TOML)


def md_docs_spec() -> dict:
    return load_toml(TYPES_TOML)["types"]["md_docs"]


def real_rhwp() -> Path | None:
    """진짜 rhwp — env PMODEL_TE_RHWP 또는 저장소 work/tools/bin/rhwp. `--version` 이 돌아야 함."""
    p = Path(os.environ.get("PMODEL_TE_RHWP") or ROOT / "work/tools/bin/rhwp")
    if not (p.is_file() and os.access(p, os.X_OK)):
        return None
    try:
        r = subprocess.run(
            [str(p), "--version"], capture_output=True, text=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p if r.returncode == 0 else None


def tool_src() -> Path:
    """시험이 「제품 소스」로 쓰는 디렉터리 — 음성 대조 때만 env PMODEL_TE_SRC_BASE 로 망가뜨린 사본(…/tools/hwp2md/src 모양)."""
    return Path(os.environ.get("PMODEL_TE_SRC_BASE") or TOOL / "src")


# ── ① 합성 원천 ────────────────────────────────────────────────────────────────────────────────────────────


def fixtures_module():
    spec = importlib.util.spec_from_file_location("hwp2md_make_fixtures", FIX / "make_fixtures.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def build_synth(dest: Path, rhwp: Path | None = None) -> Path:
    fixtures_module().write_all(dest, rhwp)
    return dest


def expect(synth: Path) -> dict[str, dict]:
    return json.loads((synth / "EXPECT.json").read_text(encoding="utf-8"))["files"]


def sniff_magic(b: bytes) -> str:
    """raw_files magic 흉내(ingest 가 적는 값 — 변환기는 이 값을 읽기만)."""
    if b.startswith(b"%PDF"):
        return "pdf"
    if b.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        return "ole"
    if b.startswith(b"PK\x03\x04"):
        return "zip"
    if not b:
        return "unknown"
    try:
        b[:4096].decode("utf-8")
    except UnicodeDecodeError:
        return "unknown"
    return "text"


@dataclass
class Corpus:
    """corpus_dir 아래에 fixture 를 복사하고 raw_files 행을 모은다. path 는 언제나 NFC 상대경로."""

    corpus_dir: Path
    source: str = "synthsrc"
    rows: list[dict[str, Any]] = field(default_factory=list)

    def add(
        self,
        src: Path | bytes,
        dest: str,
        *,
        fmt: str | None = None,
        magic: str | None = None,
        attached_to: list[str] | None = None,
        flags: list[str] | None = None,
        exclude_reason: str | None = None,
        canonical: bool = True,
        canonical_of: str | None = None,
        convert: bool | None = None,
        route: str | None = None,
        disk_name: str | None = None,
    ) -> dict[str, Any]:
        data = src if isinstance(src, bytes) else Path(src).read_bytes()
        rel = unicodedata.normalize("NFC", dest)
        on_disk = disk_name or rel
        p = self.corpus_dir / on_disk
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        spec = load_toml(TYPES_TOML)["types"]["raw_files"]["enums"]
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel else ""
        fmt = fmt or spec["format_by_ext"].get(ext, "other")
        magic = magic or sniff_magic(data)
        fl = list(flags or [])
        exp = spec["expected_magic"].get(fmt)
        if exp is not None and magic not in exp and "format_mismatch" not in fl:
            fl.append("format_mismatch")
        if exclude_reason and exclude_reason not in fl:
            fl.append(exclude_reason)
        row = {
            "attached_to": attached_to or [],
            "format": fmt,
            "id": "raw:" + rel,
            "magic": magic,
            "origin": {"dataset": self.source, "path": rel, "subtype": "annex"},
            "path": rel,
            "rights_ref": self.source,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "source": self.source,
            "triage": {
                "canonical": canonical,
                "canonical_of": canonical_of,
                "convert": convert,
                "dup_group": None,
                "exclude_reason": exclude_reason,
                "flags": sorted(fl),
                "relevance_tier_meta": None,
                "route": route,
            },
        }
        if disk_name and disk_name != rel:
            row["path_on_disk"] = disk_name
        self.rows.append(row)
        return row


def standard_corpus(corpus_dir: Path, synth: Path, *, with_hwp: bool = True) -> Corpus:
    """모든 합성 fixture 를 한 원천으로 — 과도 모드(ingest_format) 기본. 파일 이름 = fixture 상대경로."""
    c = Corpus(corpus_dir)
    for rel in sorted(expect(synth)):
        if rel.startswith("engine/"):
            continue
        c.add(synth / rel, f"synthsrc/files/{rel}", attached_to=[f"synthsrc:99{len(c.rows):04d}"])
    if with_hwp and (synth / "hwp").is_dir():
        for p in sorted((synth / "hwp").glob("*.hwp")):
            c.add(p, f"synthsrc/files/hwp/{p.name}", attached_to=[f"synthsrc:99{len(c.rows):04d}"])
    return c


# ── ② 입력 산출물 ──────────────────────────────────────────────────────────────────────────────────────────

FULL_RIGHTS = {
    "download": "allow",
    "store": "allow",
    "train": "allow",
    "evaluate": "allow",
    "rag_index": "allow",
    "serve_output": "allow",
    "distribute": "allow",
    "serve_passage": "poc_only",
    "cross_border_process": "deny",
    "release_weights": "deny",
}


def _zst_jsonl(rows: list[dict]) -> bytes:
    import zstandard

    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode(
        "utf-8"
    )
    return zstandard.ZstdCompressor(level=3).compress(body)


def _commit(
    output_dir: Path,
    *,
    tool: str,
    name: str,
    type_: str,
    files: dict[str, bytes],
    body: dict,
    parents: list[dict],
    rights: dict,
    contract_version: int,
) -> tuple[Path, str]:
    from pmodel_core import manifest as M

    w = M.ArtifactWriter(output_dir, tool=tool, name=name)
    for rel, data in files.items():
        p = w.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    M.write_resolved_config(w.path, body=body)
    (w.path / M.MEASURES_NAME).write_text("{}\n", encoding="utf-8")
    ph = M.params_hash(body["params"])
    producer = {
        "tool": tool,
        "tool_version": "0.1.0",
        "engine": "builtin",
        "engine_versions": {},
        "image_digest": None,
        "git_sha": "unknown",
    }
    key = M.derivation_key(
        parents=parents,
        params_hash=ph,
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.1.0",
        engine="builtin",
        engine_versions={},
        contract_version=contract_version,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    final = w.commit(
        {
            "contract_version": contract_version,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": type_,
            "provenance_class": "human",
            "parents": parents,
            "producer": producer,
            "params_hash": ph,
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights,
            "measures": M.MEASURES_NAME,
        }
    )
    return final, M.read_manifest(final)["content_id"]


def write_raw(
    output_dir: Path,
    corpus: Corpus,
    *,
    name: str = "synth-raw",
    rights: dict | None = None,
    sample: dict | None = None,
    rows: list[dict] | None = None,
) -> tuple[Path, str]:
    """진짜 규약의 raw_files 산출물(ingest 가 쓴 것처럼 — tool = ingest). rows 를 주면 그 행 그대로(깨진 행 시험용)."""
    rows = sorted(rows if rows is not None else corpus.rows, key=lambda r: r["id"])
    body = {
        "tool": "ingest",
        "tool_version": "0.1.0",
        "role": "raw",
        "command": "register",
        "contract_version": 7,
        "params": {
            "source": corpus.source,
            "rights": rights or FULL_RIGHTS,
            "sample": sample,
            "limit": None,
        },
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    files = {"index/shard_000000.jsonl.zst": _zst_jsonl(rows)} if rows else {}
    return _commit(
        output_dir,
        tool="ingest",
        name=name,
        type_="raw_files",
        files=files,
        body=body,
        parents=[],
        rights=rights or FULL_RIGHTS,
        contract_version=7,
    )


def write_text(
    output_dir: Path,
    docs: list[dict],
    *,
    raw_cid: str,
    name: str = "synth-text",
    parent_cid: str | None = None,
    source: str = "synthsrc",
) -> tuple[Path, str]:
    """표본 층 고르기용 text_jsonl. parent_cid 를 주면 그것을 parent 로(짝 불일치 시험)."""
    pc = parent_cid or raw_cid
    docs = sorted(docs, key=lambda d: d["id"])
    for d in docs:
        d.setdefault("source", source)
        d.setdefault("text", "가상 본문")
        d.setdefault("metadata", {}).setdefault(
            "render", {"dialect": "md-v1", "renderer": "te.synth", "version": "1"}
        )
    body = {
        "tool": "ingest",
        "tool_version": "0.1.0",
        "role": "text",
        "command": "register",
        "contract_version": 7,
        "params": {"source": source, "rights": FULL_RIGHTS, "sample": None, "limit": None},
        "params_hash_excludes": [],
        "parents_in_run": {"raw": pc},
    }
    return _commit(
        output_dir,
        tool="ingest",
        name=name,
        type_="text_jsonl",
        files={"documents/shard_000000.jsonl.zst": _zst_jsonl(docs)} if docs else {},
        body=body,
        parents=[{"role": "raw", "content_id": pc}],
        rights=FULL_RIGHTS,
        contract_version=7,
    )


def art_ref(art_dir: Path, cid: str) -> dict[str, str]:
    parts = art_dir.parts
    return {
        "ref": f"art://{parts[-3]}/{parts[-2]}@v1",
        "content_id": cid,
        "path": OUTPUT_TOKEN + "/".join(parts[-3:]),
    }


# ── ③ 도구 실행 ────────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Env:
    """임시 루트 하나 = corpus·output·work·runs. 엔진은 work/tools/bin/rhwp."""

    root: Path

    @property
    def corpus(self) -> Path:
        return self.root / "corpus"

    @property
    def output(self) -> Path:
        return self.root / "output"

    @property
    def work(self) -> Path:
        return self.root / "work"

    @property
    def engine(self) -> Path:
        return self.work / "tools/bin/rhwp"

    def make(self) -> Env:
        for d in (self.corpus, self.output, self.work / "tools/bin"):
            d.mkdir(parents=True, exist_ok=True)
        return self

    def install_real(self, rhwp: Path) -> None:
        self.engine.parent.mkdir(parents=True, exist_ok=True)
        if self.engine.exists() or self.engine.is_symlink():
            self.engine.unlink()
        self.engine.symlink_to(rhwp)

    def install_fake(self, rhwp: Path | None, **conf: Any) -> Path:
        """가짜 엔진 + 설정(rhwp.fake.json). conf: mode·targets·sleep·code·log."""
        self.engine.parent.mkdir(parents=True, exist_ok=True)
        if self.engine.exists() or self.engine.is_symlink():
            self.engine.unlink()
        shutil.copyfile(FIX / "fake_rhwp.py", self.engine)
        self.engine.chmod(0o755)
        conf = {"real": str(rhwp) if rhwp else None, **conf}
        (self.engine.parent / "rhwp.fake.json").write_text(
            json.dumps(conf, ensure_ascii=False), encoding="utf-8"
        )
        return self.engine.parent / "rhwp.fake.json"


def base_params(raw_dir: Path, raw_cid: str, **over: Any) -> dict[str, Any]:
    """config convert.hwp_* 의 값과 같은 꼴(시험은 상한·문턱을 덮음)."""
    p = {
        "raw": art_ref(raw_dir, raw_cid),
        "text": None,
        "input_select": "ingest_format",
        "engine": "rhwp",
        "timeout_seconds": 20,
        "near_empty_chars": 50,
        "sample": None,
        "pilot": None,
        "full_run_approval": None,  # 전체 실행은 approve() 로 파일럿 표본을 먼저 만들어 `D2-NNNN@<id12>` 를 넣음(§0)
    }
    p.update(over)
    return p


def bundle(params: dict[str, Any], *, out_name: str = "synth-md") -> dict[str, Any]:
    return {
        "bundle_version": 1,
        "params": params,
        "origin": {},
        "recipe": {"path": "recipes/te", "sha256": "0" * 64},
        "outputs": {"md": out_name},
        "stage": "convert-hwp",
        "run_id": "synthsrc",
    }


def subprocess_env(env: Env, extra: dict[str, str | None] | None = None) -> dict[str, str]:
    e = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("PMODEL_", "PYTEST_", "FAKE_RHWP_"))
    }
    e["PYTHONPATH"] = os.pathsep.join(
        [str(NETBLOCK), str(tool_src()), *filter(None, [os.environ.get("PYTHONPATH")])]
    )
    e["PMODEL_NETBLOCK_LOG"] = str(env.root / "netblock.log")
    e["PMODEL_OUTPUT"] = str(env.output)
    e["PMODEL_CORPUS"] = str(env.corpus)
    e["PMODEL_WORK"] = str(env.work)
    for k, v in (extra or {}).items():  # 값 None = 그 변수를 지움
        if v is None:
            e.pop(k, None)
        else:
            e[k] = v
    return e


def run_tool(
    env: Env,
    command: str,
    args: list[str],
    *,
    timeout: float = 180,
    extra_env: dict[str, str | None] | None = None,
) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "pmodel_hwp2md", command, *args]
    return subprocess.run(
        cmd,
        cwd=env.root,
        env=subprocess_env(env, extra_env),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_convert(
    env: Env,
    params: dict[str, Any],
    *,
    run_name: str = "run1",
    extra: list[str] | None = None,
    timeout: float = 180,
    extra_env: dict[str, str | None] | None = None,
    out_name: str = "synth-md",
    no_corpus_arg: bool = False,
) -> subprocess.CompletedProcess:
    run_dir = env.output / "_runs/convert-hwp" / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = env.root / f"params-{run_name}.json"
    pf.write_text(
        json.dumps(bundle(params, out_name=out_name), ensure_ascii=False), encoding="utf-8"
    )
    args = ["--params", str(pf), "--out", str(env.output), "--run-dir", str(run_dir)]
    if not no_corpus_arg:
        args += ["--corpus-dir", str(env.corpus)]
    return run_tool(env, "convert", [*args, *(extra or [])], timeout=timeout, extra_env=extra_env)


def status(env: Env, run_name: str = "run1", *, sample: bool = False) -> dict[str, Any] | None:
    p = (
        env.output
        / "_runs/convert-hwp"
        / run_name
        / ("status.sample.json" if sample else "status.json")
    )
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def failure_items(st: dict[str, Any] | None) -> list[str]:
    return [f.get("item", "") for f in (st or {}).get("failures") or []]


def failure_errors(st: dict[str, Any] | None) -> list[str]:
    return [f.get("error", "") for f in (st or {}).get("failures") or []]


def md_artifacts(env: Env, name: str = "synth-md") -> list[Path]:
    d = env.output / "hwp2md" / name
    return (
        sorted(p for p in d.iterdir() if p.is_dir() and (p / "manifest.json").is_file())
        if d.is_dir()
        else []
    )


def only_md(env: Env, name: str = "synth-md") -> Path:
    a = md_artifacts(env, name)
    assert len(a) == 1, f"md_docs 산출물이 하나가 아님: {a}"
    return a[0]


def read_zst_lines(p: Path) -> list[bytes]:
    import zstandard

    data = zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()
    return [ln for ln in data.split(b"\n") if ln]


def read_records(art: Path) -> list[dict[str, Any]]:
    out = []
    for p in sorted((art / "documents").glob("shard_*.jsonl.zst")):
        out += [json.loads(x) for x in read_zst_lines(p)]
    return out


def measures(art: Path) -> dict[str, Any]:
    return json.loads((art / "measures.json").read_text(encoding="utf-8"))


def by_source(records: list[dict]) -> dict[str, dict]:
    return {r["source_id"]: r for r in records}


def live_processes_with(marker: str) -> list[str]:
    """/proc 에서 명령 줄에 marker 가 든 살아 있는 프로세스(손자 sleep 등 떠도는 것)."""
    found = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            cmd = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
            st = (d / "stat").read_text()
        except OSError:
            continue
        if marker in cmd and ") Z " not in st:
            found.append(f"{d.name}: {cmd}")
    return found


# ── ⑤ 독립 오라클: md_docs ─────────────────────────────────────────────────────────────────────────────────

_MARKER = re.compile(r'<!-- page: (\d+)(?: label=("(?:[^"\\]|\\.)*"))? -->\n')
_FIGURE = re.compile(r"<!-- figure: (\d+) -->")
# D2-0182 ⑤③: 표 범위 안에서만 빼는 태그 — table·tr·td·th·caption·br(와 닫는 태그). 이스케이프는 쓰인 대로 셈, 표 밖 <br> 은 글자
_TABLE_TAG = re.compile(r"</?(?:table|tr|td|th|caption)\b[^>]*>|<br\s*/?>", re.I)
_SHARD = re.compile(r"^shard_(\d{6})\.jsonl\.zst$")

TYPE_CHECKS = (
    "layout.documents_shards",
    "jsonl.parse_utf8",
    "record.required_fields",
    "record.id_unique",
    "record.order_by_id",
    "text.nfc",
    "page.markers_match_map",
    "page.map_offsets_in_range",
    "page.basis_present",
)
TOOL_RECORD_CHECKS = (
    "hwp2md.engine_dispatch",
    "hwp2md.exclusion_consistent",
    "hwp2md.body_chars_recount",
    "hwp2md.tables_shape",
    "hwp2md.figures_shape",
    "hwp2md.page_parts_shape",
    "hwp2md.control_chars",
)


def _strings(x: Any):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def _is_int(v: Any, lo: int = 0) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= lo


def bad_char(c: str) -> bool:
    o = ord(c)
    return (
        (o < 0x20 and c not in "\n\t")
        or 0x7F <= o <= 0x9F
        or o in (0xFFFE, 0xFFFF)
        or 0xD800 <= o <= 0xDFFF
    )


def body_chars(md: str, ranges: list[tuple[int, int]] | None = None) -> int:
    """공용 정의(types.toml md_docs 주석, D2-0187 ① H45): 쪽 표식·그림 자리 표시를 빼고, **최상위 표 범위(tables[] 의
    start_char..end_char) 안에서만** 표 태그(table·tr·td·th·caption·br 와 닫는 태그, 중첩 표 포함)를 뺀 공백 아닌 코드포인트 수.
    표 범위 밖의 `<…>` 는 글자로, 이스케이프는 쓰인 대로. ranges 를 주지 않으면 본문의 최상위 <table> 범위(손 계산 시험용)."""
    rs = sorted(ranges if ranges is not None else top_level_tables(md))
    out, i = [], 0
    for s, e in rs:
        out.append(_FIGURE.sub("", _MARKER.sub("", md[i:s])))
        out.append(_TABLE_TAG.sub("", md[s:e]))
        i = max(i, e)
    out.append(_FIGURE.sub("", _MARKER.sub("", md[i:])))
    return sum(1 for c in "".join(out) if not c.isspace())


def strip_markers(md: str) -> str:
    return _MARKER.sub("", md)


class _Grid(html.parser.HTMLParser):
    """최상위 표 하나를 읽어 rows·cols·cells·merged·nested 를 셈(중첩 표 칸은 바깥 격자에 세지 않음)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.max_depth = 0
        self.rows = 0
        self.cells = 0
        self.merged = 0
        self.occupied: dict[tuple[int, int], bool] = {}
        self.r = -1
        self.c = 0
        self.tables = 0
        self.balanced = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.depth += 1
            self.max_depth = max(self.max_depth, self.depth)
            if self.depth == 1:
                self.tables += 1
            return
        if self.depth != 1:
            return
        if tag == "tr":
            self.r += 1
            self.rows += 1
            self.c = 0
        elif tag in ("td", "th"):
            a = dict(attrs)
            rs, cs = int(a.get("rowspan") or 1), int(a.get("colspan") or 1)
            while self.occupied.get((self.r, self.c)):
                self.c += 1
            for dr in range(rs):
                for dc in range(cs):
                    self.occupied[(self.r + dr, self.c + dc)] = True
            self.cells += 1
            self.merged += 1 if rs > 1 or cs > 1 else 0
            self.c += cs

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self.depth -= 1
            if self.depth < 0:
                self.balanced = False

    @property
    def cols(self) -> int:
        return 1 + max((c for _r, c in self.occupied), default=-1)


def parse_table(fragment: str) -> dict[str, Any]:
    g = _Grid()
    g.feed(fragment)
    g.close()
    return {
        "tables": g.tables,
        "rows": g.rows,
        "cols": g.cols,
        "cells": g.cells,
        "merged_cells": g.merged,
        "nested": max(g.max_depth - 1, 0),
        "balanced": g.balanced and g.depth == 0,
    }


def top_level_tables(md: str) -> list[tuple[int, int]]:
    """본문의 최상위 <table …>…</table> 범위(코드포인트)."""
    out, depth, start = [], 0, None
    for m in re.finditer(r"<table\b[^>]*>|</table>", md, re.I):
        if m.group(0).lower().startswith("<table"):
            if depth == 0:
                start = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and start is not None:
                out.append((start, m.end()))
                start = None
    return out


def page_ranges(rec: dict) -> list[tuple[int, int, int]]:
    return [
        (p.get("page"), p.get("start_char"), p.get("end_char")) for p in rec.get("page_map") or []
    ]


def record_problems(
    rec: dict,
    *,
    enums: dict,
    formats: dict[str, str] | None = None,
    near_empty_chars: int | None = None,
    tool_version: str | None = None,
) -> dict[str, list[str]]:
    """한 레코드의 형 검사(record.required_fields·text.nfc·page.*) + 도구 고유(engine_dispatch … control_chars)."""
    P: dict[str, list[str]] = {k: [] for k in (*TYPE_CHECKS[2:], *TOOL_RECORD_CHECKS)}
    P.pop("record.id_unique")
    P.pop("record.order_by_id")
    rid = rec.get("id")
    at = f"{rid}"
    rf = P["record.required_fields"]
    for k, ok in (
        ("id", isinstance(rid, str) and rid != ""),
        (
            "source_id",
            isinstance(rec.get("source_id"), str) and rec.get("source_id", "").startswith("raw:"),
        ),
        ("md", isinstance(rec.get("md"), str)),
        ("page_basis", rec.get("page_basis") in enums["page_basis"]),
        ("pages_total", rec.get("pages_total") is None or _is_int(rec.get("pages_total"), 1)),
        ("page_map", isinstance(rec.get("page_map"), list)),
        ("pages_excluded", isinstance(rec.get("pages_excluded"), list)),
        (
            "extractor",
            isinstance(rec.get("extractor"), dict)
            and all(
                isinstance(rec["extractor"].get(k), str) and rec["extractor"][k]
                for k in ("tool", "engine", "engine_version")
            ),
        ),
        (
            "quality",
            isinstance(rec.get("quality"), dict) and _is_int(rec["quality"].get("body_chars")),
        ),
        (
            "triage",
            isinstance(rec.get("triage"), dict)
            and isinstance(rec["triage"].get("flags"), list)
            and "exclude_reason" in rec["triage"],
        ),
    ):
        if not ok:
            rf.append(f"{at}: 필수 필드 {k} 꼴이 틀림 ({rec.get(k)!r})")
    if rec.get("page_basis") not in enums["page_basis"]:
        P["page.basis_present"].append(f"{at}: page_basis {rec.get('page_basis')!r}")
    if rf:
        return P  # 꼴이 틀린 레코드는 아래 검사가 의미 없음
    if rid != "md:" + rec["source_id"][4:]:
        rf.append(f"{at}: id ≠ 'md:' + source_id[4:] ({rec['source_id']})")
    tri = rec["triage"]
    for f in tri["flags"]:
        if f not in enums["triage_flags"]:
            rf.append(f"{at}: triage.flags 닫힌 목록 밖 {f!r}")
    er = tri["exclude_reason"]
    if er is not None and er not in enums["exclude_reason"]:
        rf.append(f"{at}: exclude_reason 닫힌 목록 밖 {er!r}")
    if er is not None and er not in tri["flags"]:
        rf.append(f"{at}: exclude_reason {er!r} 이 flags 에 없음")
    if ("failure" in rec) != (er in FAIL3):
        rf.append(
            f"{at}: failure 있음({'failure' in rec}) ⇔ exclude_reason ∈ 실패 셋({er}) 이 깨짐"
        )
    if "failure" in rec:
        fl = rec["failure"]
        if not (
            isinstance(fl, dict)
            and isinstance(fl.get("code"), str)
            and fl["code"]
            and isinstance(fl.get("detail"), str)
        ):
            rf.append(f"{at}: failure 꼴 {{code, detail}} 아님 ({fl!r})")
        elif len(fl["detail"]) > 200:
            rf.append(f"{at}: failure.detail 200자 넘음({len(fl['detail'])})")
    for pp in rec.get("page_parts") or []:
        if not (
            isinstance(pp, dict)
            and pp.get("role") in enums["part_role"]
            and isinstance(pp.get("text"), str)
            and (pp.get("page") is None or _is_int(pp.get("page"), 1))
        ):
            rf.append(f"{at}: page_parts 항목 꼴 {pp!r}")
    for key, need in (
        (
            "tables",
            (
                "n",
                "page",
                "start_char",
                "end_char",
                "rows",
                "cols",
                "cells",
                "merged_cells",
                "nested",
            ),
        ),
        ("figures", ("n", "page", "start_char", "end_char")),
        ("outline", ("level", "kind", "marker", "start_char", "end_char")),
    ):
        v = rec.get(key)
        if v is None:
            continue
        if not isinstance(v, list) or not all(
            isinstance(x, dict) and all(k in x for k in need) for x in v
        ):
            rf.append(f"{at}: {key} 꼴 — 항목마다 {need}")
    md = rec["md"]
    # text.nfc
    for s in _strings(rec):
        if not unicodedata.is_normalized("NFC", s):
            P["text.nfc"].append(f"{at}: NFC 아닌 문자열 {s[:30]!r}")
            break
    # page.markers_match_map
    pm = rec["page_map"]
    ms = list(_MARKER.finditer(md))
    mm = P["page.markers_match_map"]
    total = rec["pages_total"]
    excl = [e.get("page") for e in rec["pages_excluded"] if isinstance(e, dict)]
    want = 0 if total is None else total - len(excl)
    if not (len(ms) == len(pm) == want):
        mm.append(
            f"{at}: 표식 {len(ms)} · page_map {len(pm)} · pages_total−excluded {want} 이 다름"
        )
    if rec["page_basis"] == "none" and (ms or pm or total is not None):
        mm.append(f"{at}: page_basis none 인데 표식·page_map·pages_total 이 있음")
    if total is not None:
        expect_pages = [k for k in range(1, total + 1) if k not in excl]
        if [p.get("page") for p in pm] != expect_pages:
            mm.append(f"{at}: page_map 쪽 {[p.get('page') for p in pm]} ≠ {expect_pages}")
    if ms and ms[0].start() != 0:
        mm.append(f"{at}: 첫 표식 앞에 글자가 있음({ms[0].start()}자)")
    for k, (m, p) in enumerate(zip(ms, pm, strict=False)):
        label = json.loads(m.group(2)) if m.group(2) else None
        if int(m.group(1)) != p.get("page") or label != p.get("label"):
            mm.append(
                f"{at}: {k}번째 표식 (쪽 {m.group(1)}, label {label!r}) ≠ page_map ({p.get('page')}, {p.get('label')!r})"
            )
        if m.end() != p.get("start_char"):
            mm.append(f"{at}: {k}번째 표식 끝 {m.end()} ≠ start_char {p.get('start_char')}")
        nxt = ms[k + 1].start() if k + 1 < len(ms) else len(md)
        if p.get("end_char") != nxt:
            mm.append(
                f"{at}: {k}번째 쪽 end_char {p.get('end_char')} ≠ 다음 표식 시작/본문 끝 {nxt}"
            )
    # page.map_offsets_in_range
    orr = P["page.map_offsets_in_range"]
    n = len(md)
    prev_end = 0
    for p in pm:
        s, e = p.get("start_char"), p.get("end_char")
        if not (_is_int(s) and _is_int(e) and s <= e <= n):
            orr.append(f"{at}: page_map 범위 {s}..{e} (len {n})")
        elif s < prev_end:
            orr.append(f"{at}: page_map 겹침 {s} < {prev_end}")
        else:
            prev_end = e
    for key in ("tables", "figures", "outline"):
        for x in rec.get(key) or []:
            s, e = x.get("start_char"), x.get("end_char")
            if not (_is_int(s) and _is_int(e) and s <= e <= n):
                orr.append(f"{at}: {key} 범위 {s}..{e} (len {n})")
    for pp in rec.get("page_parts") or []:
        a = pp.get("anchor_char")
        if a is not None and not (_is_int(a) and a <= n):
            orr.append(f"{at}: anchor_char {a} (len {n})")
    # ── 도구 고유 ──
    fmt = (formats or {}).get(rec["source_id"])
    ed = P["hwp2md.engine_dispatch"]
    flags = set(tri["flags"])
    if fmt is not None:
        ex = rec["extractor"]
        if fmt in RHWP_FORMATS:
            want_e = ("rhwp", "v0.8.7", "none" if "pages_unmapped" in flags else "rhwp-layout")
            if er in FAIL3:  # D2-0193 ②: 실패 레코드는 형식과 무관하게 none
                want_e = (*want_e[:2], "none")
        elif fmt == "docx":
            want_e = ("hwp2md-docx", tool_version or ex["engine_version"], "none")
        elif fmt == "xlsx":
            want_e = (
                "hwp2md-xlsx",
                tool_version or ex["engine_version"],
                "none" if er in FAIL3 else "xlsx-sheet",
            )
        else:
            want_e = None
            ed.append(f"{at}: 고르지 말았어야 할 형식 {fmt}")
        got = (ex["engine"], ex["engine_version"], rec["page_basis"])
        if want_e and got != want_e:
            ed.append(f"{at}: (engine, version, page_basis) {got} ≠ {want_e} (형식 {fmt})")
        if "pages_unmapped" in flags and fmt not in RHWP_FORMATS:
            ed.append(f"{at}: pages_unmapped 는 rhwp 문서에만 (형식 {fmt})")
    ec = P["hwp2md.exclusion_consistent"]
    bc = rec["quality"]["body_chars"]
    if er in FAIL3:
        if md != "" or pm or "failure" not in rec or total is not None:
            ec.append(f"{at}: 실패({er})인데 md·page_map·failure·pages_total 이 규칙과 다름")
    if near_empty_chars is not None:
        if er == "near_empty" and not bc < near_empty_chars:
            ec.append(f"{at}: near_empty 인데 body_chars {bc} ≥ {near_empty_chars}")
        if er is None and bc < near_empty_chars:
            ec.append(f"{at}: 표시 없음인데 body_chars {bc} < {near_empty_chars}")
    if er is not None and er not in flags:
        ec.append(f"{at}: exclude_reason {er} 이 flags 에 없음")
    rng = [
        (t["start_char"], t["end_char"])
        for t in rec.get("tables") or []
        if _is_int(t.get("start_char")) and _is_int(t.get("end_char"))
    ]
    if body_chars(md, rng) != bc:
        P["hwp2md.body_chars_recount"].append(
            f"{at}: body_chars {bc} ≠ 다시 센 {body_chars(md, rng)}"
        )
    # tables_shape
    ts = P["hwp2md.tables_shape"]
    tops = top_level_tables(md)
    tabs = rec.get("tables") or []
    if len(tops) != len(tabs):
        ts.append(f"{at}: 본문 최상위 표 {len(tops)} ≠ tables {len(tabs)}")
    etc = rec["quality"].get("engine_table_count")
    if er not in FAIL3 and fmt in RHWP_FORMATS and etc != len(tabs):
        ts.append(f"{at}: quality.engine_table_count {etc!r} ≠ tables {len(tabs)}")
    pr = page_ranges(rec)
    for t in tabs:
        s, e = t.get("start_char"), t.get("end_char")
        if not (_is_int(s) and _is_int(e)) or (s, e) not in tops:
            ts.append(f"{at}: 표 {t.get('n')} 범위 {s}..{e} 가 최상위 HTML 표 하나가 아님")
            continue
        g = parse_table(md[s:e])
        if not g["balanced"] or g["tables"] != 1:
            ts.append(f"{at}: 표 {t.get('n')} 짝이 맞지 않음")
        for k in ("rows", "cols", "cells", "nested"):
            if t.get(k) != g[k]:
                ts.append(f"{at}: 표 {t.get('n')} {k} {t.get(k)!r} ≠ 다시 읽은 {g[k]}")
        if t.get("merged_cells") is not None and t["merged_cells"] != g["merged_cells"]:
            ts.append(
                f"{at}: 표 {t.get('n')} merged_cells {t['merged_cells']!r} ≠ 다시 읽은 {g['merged_cells']}"
            )
        if pr and not any(ps <= s and e <= pe for _p, ps, pe in pr):
            ts.append(f"{at}: 표 {t.get('n')} 가 한 쪽 범위 안에 있지 않음")
        if rec["page_basis"] == "none" and t.get("page") is not None:
            ts.append(f"{at}: page_basis none 인데 표 page {t.get('page')}")
    # figures_shape
    fs = P["hwp2md.figures_shape"]
    figs = list(_FIGURE.finditer(md))
    flist = rec.get("figures") or []
    eic = rec["quality"].get("engine_image_count")
    if len(figs) != len(flist):
        fs.append(f"{at}: 자리 표시 {len(figs)} ≠ figures {len(flist)}")
    if er not in FAIL3 and fmt in RHWP_FORMATS and eic != len(flist):
        fs.append(f"{at}: quality.engine_image_count {eic!r} ≠ figures {len(flist)}")
    if [int(m.group(1)) for m in figs] != list(range(1, len(figs) + 1)):
        fs.append(f"{at}: 자리 표시 번호 {[m.group(1) for m in figs]} 가 1부터 빈틈없지 않음")
    for m, f in zip(figs, flist, strict=False):
        if (f.get("n"), f.get("start_char"), f.get("end_char")) != (
            int(m.group(1)),
            m.start(),
            m.end(),
        ):
            fs.append(f"{at}: figures {f} ≠ 자리 표시 ({m.group(1)}, {m.start()}, {m.end()})")
    # page_parts_shape
    ps = P["hwp2md.page_parts_shape"]
    pages = {p.get("page") for p in pm}
    for pp in rec.get("page_parts") or []:
        if pp.get("role") not in enums["part_role"]:
            ps.append(f"{at}: role {pp.get('role')!r}")
        if rec["page_basis"] == "none" and pp.get("page") is not None:
            ps.append(f"{at}: page_basis none 인데 page_parts.page {pp.get('page')}")
        if pp.get("page") is not None and pp.get("page") not in pages:
            ps.append(f"{at}: page_parts.page {pp.get('page')} 가 page_map 쪽이 아님")
        if "anchor_char" in pp and pp.get("role") not in ("footnote", "endnote"):
            ps.append(f"{at}: anchor_char 가 각주·미주 밖({pp.get('role')})에 있음")
    # control_chars
    for s in _strings(rec):
        bad = sorted({f"U+{ord(c):04X}" for c in s if bad_char(c)})
        if bad:
            P["hwp2md.control_chars"].append(f"{at}: 제어문자 {bad}")
            break
    return P


def artifact_problems(
    art: Path,
    *,
    formats: dict[str, str] | None = None,
    near_empty_chars: int | None = None,
    abs_paths: list[str] | None = None,
    tool_version: str | None = None,
) -> dict[str, list[str]]:
    """산출물 하나의 검사 이름 → 문제 목록. 이름 = tool.toml [[produces]].postcheck 의 것(오라클이 재는 것만)."""
    enums = md_docs_spec()["enums"]
    P: dict[str, list[str]] = {
        k: [] for k in (*TYPE_CHECKS, *TOOL_RECORD_CHECKS, "hwp2md.no_absolute_paths")
    }
    docs = art / "documents"
    shards = []
    if docs.is_dir():
        for p in sorted(docs.iterdir()):
            m = _SHARD.match(p.name)
            if not m or not p.is_file():
                P["layout.documents_shards"].append(f"documents/ 안 낯선 것 {p.name}")
            else:
                shards.append((int(m.group(1)), p))
    if [i for i, _ in shards] != list(range(len(shards))):
        P["layout.documents_shards"].append(
            f"샤드 번호가 0 부터 연속이 아님 {[i for i, _ in shards]}"
        )
    recs = []
    for _i, p in shards:
        for k, ln in enumerate(read_zst_lines(p)):
            try:
                o = json.loads(ln.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                P["jsonl.parse_utf8"].append(f"{p.name}:{k}: {e}")
                continue
            if not isinstance(o, dict):
                P["jsonl.parse_utf8"].append(f"{p.name}:{k}: 객체 아님")
                continue
            recs.append(o)
    ids = [r.get("id") for r in recs]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        P["record.id_unique"].append(f"겹친 id {dup[:5]}")
    if any(not isinstance(i, str) for i in ids) or ids != sorted(ids):
        P["record.order_by_id"].append("문서 순서 ≠ id 코드포인트 오름차순")
    for r in recs:
        for k, v in record_problems(
            r,
            enums=enums,
            formats=formats,
            near_empty_chars=near_empty_chars,
            tool_version=tool_version,
        ).items():
            P[k] += v
    P["hwp2md.no_absolute_paths"] = absolute_path_problems(art, abs_paths or [])
    return P


def abs_scan_files(art: Path) -> list[Path]:
    """§8 no_absolute_paths 의 정확한 목록(D2-0182 ①): documents 샤드·resolved_config.yaml·measures.json·logs/ 아래 도구가
    쓰는 파일. 뺌: logs/run_context.json(spine 실행 문맥 — 절대경로가 규약)·manifest.json."""
    files = (
        sorted((art / "documents").glob("shard_*.jsonl.zst"))
        if (art / "documents").is_dir()
        else []
    )
    files += [p for p in (art / "resolved_config.yaml", art / "measures.json") if p.is_file()]
    if (art / "logs").is_dir():
        files += sorted(
            p for p in (art / "logs").rglob("*") if p.is_file() and p.name != "run_context.json"
        )
    return files


def absolute_path_problems(art: Path, needles: list[str]) -> list[str]:
    """§8(D2-0187 ②): 실제 루트·임시 디렉터리 절대경로는 모든 대상 파일에서, `/DATA/` 바늘은 **본문 밖 값**에서만
    (md·page_parts 글자는 원천 사실이라 바늘을 대지 않음 — failure.detail·resolved_config·measures·logs 는 봄)."""
    roots = [n for n in set(needles) if n]
    probs = []
    for p in abs_scan_files(art):
        if p.name.endswith(".zst"):
            for ln in read_zst_lines(p):
                text = ln.decode("utf-8", "replace")
                hits = [n for n in roots if n in text]
                try:
                    r = json.loads(text)
                    outside = {k: v for k, v in r.items() if k not in ("md", "page_parts")}
                    if "/DATA/" in json.dumps(outside, ensure_ascii=False):
                        hits.append("/DATA/")
                except (json.JSONDecodeError, AttributeError):
                    pass
                if hits:
                    probs.append(f"{p.relative_to(art)}: 절대경로 {sorted(set(hits))}")
            continue
        text = p.read_bytes().decode("utf-8", "replace")
        hits = [n for n in [*roots, "/DATA/"] if n in text]
        if hits:
            probs.append(f"{p.relative_to(art)}: 절대경로 {hits}")
    return probs


PDF2MD_ONLY = {
    "triage_flags": {"ocr_only", "prior_ocr_only", "text_stripped"},
    "exclude_reason": {"ocr_only"},
    "part_role": {"figure_text", "formula_text", "unplaced"},
    "page_basis": {"pdf-physical"},
    "fields": {"blocks", "line_ends"},
}


def producer_subset_problems(recs: list[dict]) -> list[str]:
    """공용 md_docs 목록 안의 hwp2md 허용 부분집합(§16 H34 — 검사 이름은 늘리지 않음): pdf2md 전용 표시·칸을 내지 않음."""
    probs = []
    for r in recs:
        t = r.get("triage") or {}
        bad = sorted(set(t.get("flags") or []) & PDF2MD_ONLY["triage_flags"])
        if t.get("exclude_reason") in PDF2MD_ONLY["exclude_reason"]:
            bad.append(f"exclude_reason={t['exclude_reason']}")
        bad += sorted({p.get("role") for p in r.get("page_parts") or []} & PDF2MD_ONLY["part_role"])
        if r.get("page_basis") in PDF2MD_ONLY["page_basis"]:
            bad.append(f"page_basis={r['page_basis']}")
        bad += sorted(set(r) & PDF2MD_ONLY["fields"])
        if any("flags" in p for p in r.get("page_map") or []):
            bad.append("page_map[].flags")
        if bad:
            probs.append(f"{r.get('id')}: pdf2md 전용 {bad}")
    return probs


def failures(P: dict[str, list[str]]) -> dict[str, list[str]]:
    return {k: v for k, v in P.items() if v}


# ── ⑤ 독립 오라클: 고르기·표본·층(계약 §2.2·§11) ───────────────────────────────────────────────────────────


def select_rows(rows: list[dict], mode: str) -> tuple[list[dict], Counter]:
    sel, not_sel = [], Counter()
    for r in rows:
        t = r["triage"]
        if mode == "route":
            if t.get("convert") is True and t.get("route") == "hwp2md":
                sel.append(r)
            else:
                not_sel["not_routed_here"] += 1
        else:
            if r["format"] not in INGEST_FORMATS:
                not_sel["format_not_routed"] += 1
            elif t.get("exclude_reason") is not None:
                not_sel["raw_excluded"] += 1
            elif t.get("canonical") is not True:
                not_sel["noncanonical"] += 1
            else:
                sel.append(r)
    return sel, not_sel


def path_key(r: dict) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", r["path"]).encode("utf-8")).hexdigest()


def sample_rows(selected: list[dict], sample: dict | None) -> list[dict]:
    if sample is None:
        return list(selected)
    order = sorted(selected, key=path_key)
    n = (
        sample["files"]
        if "files" in sample
        else max(1, math.ceil(sample["fraction"] * len(selected)))
    )
    return order[:n]


def _dotted(obj: Any, path: str) -> Any:
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return _MISSING
        obj = obj[part]
    return obj


_MISSING = object()


def pilot_rows(
    selected: list[dict], strata: list[dict], text_docs: dict[str, dict] | None = None
) -> tuple[list[dict], dict]:
    text_docs = text_docs or {}

    def ok(r: dict, cond: dict) -> bool:
        f, vals = cond["field"], cond["values"]
        if f.startswith("raw."):
            v = _dotted(r, f[4:])
            return isinstance(v, str) and v in vals
        if f.startswith("text."):
            for did in r.get("attached_to") or []:
                d = text_docs.get(did)
                v = _dotted(d, f[5:]) if d is not None else _MISSING
                if isinstance(v, str) and v in vals:
                    return True
            return False
        if f.startswith(
            "text_rule."
        ):  # D2-0184: attached_to 문서 + 그 id 에 ':' 로 이어 붙은 하위 문서(별표·부칙)
            for did in r.get("attached_to") or []:
                for tid, d in text_docs.items():
                    if tid == did or tid.startswith(did + ":"):
                        v = _dotted(d, f[len("text_rule.") :])
                        if isinstance(v, str) and v in vals:
                            return True
            return False
        raise ValueError(f)

    picked, shas, carry, by = [], set(), 0, {}
    for st in strata:
        want = st["count"] + carry
        cands = [r for r in selected if all(ok(r, c) for c in st["where"])]
        if st.get("order", "sha256") == "size_desc":
            cands.sort(key=lambda r: (-r["size"], r["sha256"]))
        else:
            cands.sort(key=lambda r: r["sha256"])
        take = []
        for r in cands:
            if len(take) >= want:
                break
            if r["sha256"] in shas or r in picked:
                continue
            take.append(r)
            shas.add(r["sha256"])
        picked += take
        carry = want - len(take)
        by[st["name"]] = {"count": st["count"], "picked": len(take), "spilled_to_next": carry}
    return picked, by


def ledger_problems(m: dict, n_records: int) -> list[str]:
    """§9.2 보존식 ①~④ 를 measures 에서 다시 셈(hwp2md.ledger_closure 의 독립판)."""
    probs = []
    L = m.get("hwp2md.ledger")
    if not isinstance(L, dict):
        return [f"hwp2md.ledger 가 객체가 아님: {L!r}"]
    try:
        if (
            L["rows_in"]
            != sum(L["rows_not_selected"].values()) + L["rows_sampled_out"] + L["rows_selected"]
        ):
            probs.append("① rows_in ≠ Σ not_selected + sampled_out + selected")
        if L["rows_selected"] != L["documents_emitted"]:
            probs.append("② rows_selected ≠ documents_emitted")
        if L["documents_emitted"] != L["documents_ok"] + sum(L["documents_excluded"].values()):
            probs.append("③ documents_emitted ≠ ok + Σ excluded")
        if L["documents_emitted"] != n_records:
            probs.append(f"④ documents_emitted {L['documents_emitted']} ≠ 레코드 수 {n_records}")
        erc = m.get("hwp2md.exclude_reason_counts") or {}
        for k, v in L["documents_excluded"].items():
            if erc.get(k, 0) != v:
                probs.append(f"④ documents_excluded.{k} {v} ≠ exclude_reason_counts {erc.get(k)}")
        sel = m.get("hwp2md.selection") or {}
        if sel.get("rows_in") != L["rows_in"]:
            probs.append("④ selection.rows_in ≠ ledger.rows_in")
    except (KeyError, TypeError, AttributeError) as e:
        probs.append(f"장부 꼴이 계약과 다름: {e!r}")
    return probs


def tool_measure_names() -> list[str]:
    return list(tool_doc()["measures"]["names"])


def jsonable(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def zst_bytes(rows: list[dict]) -> bytes:
    return _zst_jsonl(rows)


def rewrite_records(art: Path, fn) -> None:
    """산출물 사본의 레코드를 고쳐 다시 씀(음성 대조 — 원본은 건드리지 않음). fn(records) → records."""
    recs = fn(read_records(art))
    for p in (art / "documents").glob("shard_*.jsonl.zst"):
        p.unlink()
    (art / "documents/shard_000000.jsonl.zst").write_bytes(_zst_jsonl(recs))


def copy_artifact(src: Path, dst_root: Path) -> Path:
    """산출물을 같은 모양(<root>/hwp2md/<이름>/<id>/)으로 복사."""
    dst = dst_root / "/".join(src.parts[-3:])
    shutil.copytree(src, dst)
    return dst


def refresh_manifest(art: Path) -> None:
    """음성 대조용: 고친 사본의 manifest files[]·content_id 를 다시 계산(그 검사만 걸리게 — 파일 목록 검사가 먼저 막지 않게)."""
    from pmodel_core import manifest as M

    m = json.loads((art / M.MANIFEST_NAME).read_text(encoding="utf-8"))
    m["files"] = M.file_entries(art)
    m["content_id"] = M.content_id_from_entries(m["files"])
    (art / M.MANIFEST_NAME).write_text(
        json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )


def block_import_site(d: Path, module: str) -> Path:
    """sitecustomize: module 을 못 불러오게 하고 네트워크 차단 sitecustomize 도 그대로 돌림(env.python_deps 음성 대조)."""
    d.mkdir(parents=True, exist_ok=True)
    (d / "sitecustomize.py").write_text(
        f"import sys\nsys.modules[{module!r}] = None\n"
        f"exec(compile(open({str(NETBLOCK / 'sitecustomize.py')!r}, encoding='utf-8').read(), 'netblock', 'exec'))\n",
        encoding="utf-8",
    )
    return d


def sample_artifacts(env: Env, name: str = "synth-md") -> list[Path]:
    from pmodel_core import manifest as M

    return [a for a in md_artifacts(env, name) if M.is_sample_artifact(M.read_manifest(a), a)]


DEFAULT_PILOT = {
    "strata": [
        {
            "name": "all",
            "count": 1,
            "where": [{"field": "raw.format", "values": list(INGEST_FORMATS)}],
        }
    ]
}


def with_pilot(params: dict[str, Any]) -> dict[str, Any]:
    """승인 근거 표본은 층이 있어야 함(§0 ②, D2-0187) — pilot 이 없으면 DEFAULT_PILOT 을 넣음(전체 실행도 같은 값을 씀)."""
    return {**params, "pilot": params.get("pilot") or DEFAULT_PILOT}


def approve(
    env: Env, params: dict[str, Any], *, run_name: str = "pilot", out_name: str = "synth-md"
) -> str:
    """§0 2→6: 같은 파라미터(층 포함)로 표본 실행 → 그 표본 산출물 id 12자로 승인 값 `D2-NNNN@<id12>`.
    params 의 pilot 이 None 이면 DEFAULT_PILOT 으로 표본을 만든다 — 전체 실행 쪽도 with_pilot 으로 같은 값을 넣어야 함."""
    p = with_pilot(params)
    before = set(sample_artifacts(env, out_name))
    p = {
        **p,
        "full_run_approval": None,
        "sample": {"files": sum(s["count"] for s in p["pilot"]["strata"])},
    }
    r = run_convert(env, p, run_name=run_name, out_name=out_name)
    assert r.returncode == 0, f"승인용 표본 실행 실패: {r.stderr[-800:]}"
    st = status(env, run_name, sample=True)
    if st and st.get("md"):
        return f"{APPROVAL_NO}@{Path(st['md']).name}"
    new = sorted(set(sample_artifacts(env, out_name)) - before) or sample_artifacts(env, out_name)
    return f"{APPROVAL_NO}@{new[-1].name}"


def approved(env: Env, params: dict[str, Any], **kw: Any) -> dict[str, Any]:
    """전체 실행용 파라미터 — 층(기본 DEFAULT_PILOT)과 승인 값까지 채움."""
    p = with_pilot(params)
    return {**p, "full_run_approval": approve(env, p, **kw)}


def run_context(art: Path) -> dict[str, Any]:
    return json.loads((art / "logs/run_context.json").read_text(encoding="utf-8"))


def disk_full_site(d: Path) -> Path:
    """sitecustomize: 디스크 여유를 0 으로 보이게(shutil.disk_usage·os.statvfs) + 네트워크 차단 — env.disk_free 음성 대조.
    계약(D2-0182 ⑤⑨)은 「여유 계산 함수 바꿔 끼우기」 — 함수 이름이 계약에 없어 표준 라이브러리 두 입구를 바꿈."""
    d.mkdir(parents=True, exist_ok=True)
    (d / "sitecustomize.py").write_text(
        "import os, shutil, collections\n"
        "_U = collections.namedtuple('usage', 'total used free')\n"
        "shutil.disk_usage = lambda p: _U(10**12, 10**12, 0)\n"
        "_real = os.statvfs\n"
        "class _V:\n"
        "    def __init__(self, v): self._v = v\n"
        "    def __getattr__(self, k): return 0 if k in ('f_bavail', 'f_bfree') else getattr(self._v, k)\n"
        "os.statvfs = lambda p: _V(_real(p))\n"
        f"exec(compile(open({str(NETBLOCK / 'sitecustomize.py')!r}, encoding='utf-8').read(), 'netblock', 'exec'))\n",
        encoding="utf-8",
    )
    return d


def patch_zip_member(
    data: bytes, member: str, *, encrypted: bool = False, method: int | None = None
) -> bytes:
    """zip 안 member 의 지역·중앙 머리를 고침(감사 재현 r5 와 같은 꼴): 암호화 비트(general purpose flag bit 0)·압축 방식 번호.
    원천 zip 멤버가 열리지 않는 경우를 결정적으로 만든다."""
    import struct

    raw = bytearray(data)
    name = member.encode()
    for sig, flag_off, meth_off, nlen_off, name_off in (
        (b"PK\x03\x04", 6, 8, 26, 30),
        (b"PK\x01\x02", 8, 10, 28, 46),
    ):
        i = raw.find(sig)
        while i != -1:
            nlen = struct.unpack_from("<H", raw, i + nlen_off)[0]
            if bytes(raw[i + name_off : i + name_off + nlen]) == name:
                if encrypted:
                    raw[i + flag_off] |= 1
                if method is not None:
                    struct.pack_into("<H", raw, i + meth_off, method)
            i = raw.find(sig, i + 4)
    return bytes(raw)


def sparse_xlsx(n_rows: int) -> bytes:
    """칸 두 개를 멀리 둔 성긴 시트(A1, Z<N>) — 판독은 짧고 본문 짓기(HTML 표)가 긺(감사 r8 과 같은 꼴, 합성)."""
    F = fixtures_module()
    sheet = F._sheet(
        [
            '<row r="1"><c r="A1"><v>1</v></c></row>',
            f'<row r="{n_rows}"><c r="Z{n_rows}"><v>2</v></c></row>',
        ],
        [],
    )
    od = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    wb = (
        f'{F.XML_DECL}<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{od}">'
        '<sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>'
    ).encode()
    rels = (
        f'{F.XML_DECL}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{od}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    ).encode()
    ct = (
        f'{F.XML_DECL}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/></Types>'
    ).encode()
    return F.zip_bytes(
        [
            ("[Content_Types].xml", ct),
            ("xl/workbook.xml", wb),
            ("xl/_rels/workbook.xml.rels", rels),
            ("xl/worksheets/sheet1.xml", sheet),
        ]
    )
