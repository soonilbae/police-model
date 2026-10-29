# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장
"""H15(ingest 계약 판 8 — PDF 원천 등록) 독립 시험 공통(test-engineer, docs/tools/ingest.md §13.9).

실행 길은 운영 명령과 같게 — 저장소 레시피를 복사해(`sources.toml` 의 kci meta_index.sha256 만 합성 sqlite 의 해시로) `register
--recipe <사본> --source <키>` 를 소켓 차단 상태 하위 프로세스로 부른다(ingest_golden_lib.run_register). 기대값은 계약 문안에서 지은
fixtures/h15/expected_h15.json(생성기 make_h15.py)과 원 스크립트(h15_orig_rules) — 제품 코드에서 읽지 않는다.
실데이터 corpus.sqlite 는 쓰지 않는다.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import ingest_v3_lib as V3

H15 = G.FIXTURES / "h15"
TYPES = G.ROOT / "packages/pmodel-core/src/pmodel_core/spec/types.toml"
POLICE = ("police_manual", "police_textbook", "police_investigation_textbook")
CYBER = "사이버범죄·디지털수사"


def _load(name: str, path: Path):
    import sys

    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclass 가 모듈을 sys.modules 에서 찾음
    spec.loader.exec_module(mod)
    return mod


MK = _load("make_h15", H15 / "make_h15.py")


def expected() -> dict[str, Any]:
    return json.loads((H15 / "expected_h15.json").read_text(encoding="utf-8"))


def product_ready() -> bool:
    """tool-builder 의 판 8 코드가 들어왔나 — params 사본의 구현 어댑터에 police_pdf·kci_meta 가 있으면."""
    p = (G.TOOL / "src/pmodel_ingest/params.py").read_text(encoding="utf-8")
    m = re.search(r"IMPLEMENTED_ADAPTERS\s*=\s*\(([^)]*)\)", p, re.S)
    return bool(m and '"police_pdf"' in m.group(1) and '"kci_meta"' in m.group(1))


def kci_sha_edit(sha: str, *, path: str | None = None, source: str | None = None):
    """sources.toml [kci] meta_index 한 줄의 sha256(·path·source)을 바꾸는 편집 함수(주석·나머지 바이트 보존)."""

    def edit(text: str) -> str:
        head = re.search(r"^\[kci\][^\n]*\n", text, re.M)
        assert head, "sources.toml 에 [kci] 가 없음"
        line = re.compile(r"^meta_index = \{[^\n]*\}", re.M).search(text, head.end())
        assert line, "sources.toml [kci] meta_index 줄 모양이 바뀜"
        s = line.group(0)
        s = re.sub(r'sha256 = "[0-9a-f]{64}"', f'sha256 = "{sha}"', s)
        if path is not None:
            s = re.sub(r'path = "[^"]*"', f'path = "{path}"', s)
        if source is not None:
            s = re.sub(r'source = "[^"]*"', f'source = "{source}"', s)
        return text[: line.start()] + s + text[line.end() :]

    return edit


def recipe(
    dst: Path, *, sha: str | None = None, config_local: str | None = None, sources_edit=None
) -> Path:
    """레시피 사본. sha = 합성 sqlite 해시(kci 를 돌릴 때). sources_edit = 추가 편집(text → text)."""
    eds = [e for e in (kci_sha_edit(sha) if sha else None, sources_edit) if e is not None]

    def edit(t: str) -> str:
        for e in eds:
            t = e(t)
        return t

    return V3.copy_recipe(dst, sources_edit=edit if eds else None, config_local=config_local)


def academic_local(cpt: list[str] | None = None, domains: list[str] | None = None) -> str:
    """config.local.yaml — screening.academic 두 키만 덮음(흐름 목록 문법 — config.yaml 과 같은 꼴)."""
    lines = ["screening:", "  academic:"]
    if cpt is not None:
        lines.append(f"    cpt_tiers: [{', '.join(cpt)}]")
    if domains is not None:
        lines.append(f"    c_tier_include_domains: [{', '.join(domains)}]")
    return "\n".join(lines) + "\n"


def run(
    corpus: Path,
    base: Path,
    rec: Path,
    *sources: str,
    out: Path | None = None,
    src: Path | None = None,
    extra: tuple[str, ...] = (),
) -> subprocess.CompletedProcess:
    out = out or base / "out"
    args = tuple(x for s in sources for x in ("--source", s))
    return G.run_register(corpus, out, base / "work", recipe=rec, extra=(*args, *extra), src=src)


def ok(r: subprocess.CompletedProcess, what: str = "") -> None:
    assert r.returncode == 0, (
        f"{what} 종료코드 {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-2000:]}"
    )


def msg(r: subprocess.CompletedProcess) -> str:
    return (r.stdout or "") + (r.stderr or "")


def error_names(out: Path, source: str, r: subprocess.CompletedProcess | None = None) -> set[str]:
    """status.json 의 오류 이름(precheck 면 failures[].error) — 없으면 출력에서 tool.toml [errors] 이름을 찾음."""
    st = G.status_json(out, source) or {}
    names = set()
    if st.get("error_type") == "precheck":
        names |= {f.get("error") for f in st.get("failures", []) if isinstance(f, dict)}
    elif st.get("error_type"):
        names.add(st["error_type"])
    if r is not None:
        text = msg(r)
        names |= {
            e
            for e in G.declared_errors() | {"meta_index_changed", "meta_record_missing"}
            if e in text
        }
    return names


def arts(out: Path) -> dict[str, Path]:
    return {n: G.one(G.find_artifacts(out), n) for n in G.find_artifacts(out)}


def rows(art: Path) -> list[dict]:
    from pmodel_testing import artifacts as A

    return A.read_index(art)


def resolved(art: Path) -> dict:
    return V3.read_resolved(art)[1]


def oracle(art: Path, corpus: Path, source: str) -> dict[str, list[str]]:
    from pmodel_testing import artifacts as A

    return A.failures(A.check_raw_files(art, TYPES, corpus_dir=corpus, source_key=source))


def product_postcheck(art: Path, corpus: Path) -> list[str]:
    """제품 postcheck_raw(정식 진입이 아닌 지금 구현 함수 — 기존 *_te 하네스와 같은 길). 문제 문자열 목록."""
    from pmodel_ingest import checks
    from pmodel_ingest.params import RegisterParams

    rp = RegisterParams.model_validate(resolved(art)["params"])
    ph = G.manifest(art).get("params_hash")
    return [
        str(x) for x in checks.postcheck_raw(art, params=rp, corpus=corpus, expected_params_hash=ph)
    ]


def rewrite_rows(art: Path, fn) -> None:
    """index 샤드를 fn(rows) 결과로 다시 씀(대역 — manifest 는 그대로). 음성 대조용."""
    import zstandard

    shards = sorted((art / "index").glob("shard_*.jsonl.zst"))
    rs = rows(art)
    new = fn([json.loads(json.dumps(r)) for r in rs])
    for s in shards:
        s.unlink()
    data = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for r in new
    )
    (art / "index/shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor(level=3).compress(data.encode())
    )


def copy_art(art: Path, dst: Path) -> Path:
    shutil.copytree(art, dst)
    return dst


def kci_params(sha: str, **over: Any) -> dict[str, Any]:
    """`register --params` 꾸러미 본문 — sources.toml [kci] + config 지금 값(시험이 값을 지어내지 않게 원천 항목에서 읽음)."""
    st = G.sources_toml()["kci"]
    p: dict[str, Any] = {
        "source": "kci",
        "adapter": st["adapter"],
        "inputs": list(st["location"]),
        "rights": {a: st[a] for a in G.ACTIONS if a in st},
        "id_fields": [],
        "meta_index": {**st["meta_index"], "sha256": sha},
        "academic_cpt_tiers": ["A", "B"],
        "academic_c_tier_domains": [CYBER],
    }
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    return p


def police_params(source: str = "police_manual", **over: Any) -> dict[str, Any]:
    st = G.sources_toml()[source]
    p: dict[str, Any] = {
        "source": source,
        "adapter": st["adapter"],
        "inputs": list(st["location"]),
        "rights": {a: st[a] for a in G.ACTIONS if a in st},
        "id_fields": [],
    }
    for k, v in over.items():
        if v is None:
            p.pop(k, None)
        else:
            p[k] = v
    return p


def precheck_names(raw_params: dict, corpus: Path, out: Path) -> list[tuple[str, str]]:
    """제품 precheck(같은 프로세스) → [(오류 이름, 메시지)]."""
    from pmodel_ingest import checks

    _p, fail, _i = checks.precheck(
        raw_params,
        corpus,
        out,
        create_output=False,
        source_review={
            "source": raw_params["source"],
            "pending_human_decision": False,
            "basis": None,
        },
    )
    return [(f.error, f"{f.item}: {f.message}") for f in fail]


def stat_of(p: Path) -> tuple[int, int] | None:
    return (p.stat().st_size, p.stat().st_mtime_ns) if p.exists() else None
