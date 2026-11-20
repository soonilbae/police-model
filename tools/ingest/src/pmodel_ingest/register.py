# ruff: noqa: PLC0415, N812 — checks 와의 순환 import 회피; M = vendored manifest 관례(spine.md §3)
"""`register` — 원천 하나 → raw_files + text_jsonl (docs/tools/ingest.md §2).

흐름(한 번 실행 = 원천 하나 = 산출물 둘):
  precheck(전수) → [raw] 텍스트 원천 파일·첨부 해시(청크마다 디스크에 receipt) → triage → index 샤드 → postcheck → commit
              → [text] 레코드 청크마다 렌더(디스크에 청크·receipt) → 전역 판정(중복·연혁 판) → id 순 병합 → 문서 샤드
                → postcheck → commit.
중간 산출은 `<out>/_partial/<derivation_key>/` 에 청크 단위로 쓴다. 죽었다 다시 돌리면 completed receipt 가 있는
청크는 건너뛴다(v1 사고: 메모리에만 둔 중간 산출 16.6 GPU-h 손실). 성공하면 partial 을 지운다.
도구는 다른 단계의 상태를 바꾸지 않는다(D2-0048). 판정하지 않는다(C3) — 측정값만.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import os
import platform
import shutil
import time
import traceback
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow
import pyarrow.parquet as pq
import zstandard

from . import __version__, chunkerr, hfflow, ledger, rawfiles, source_set
from ._vendor import keyindex
from ._vendor import manifest as M
from .adapters import (
    admrul,
    benchitems,
    hfdata,
    jsonqa,
    jsonrec,
    law,
    lawqa,
    mrc016,
    p019,
    p115,
    precedent,
    trustbench,
)
from .adapters.boxtable import FALLBACK_REASONS
from .adapters.common import FOREIGN_KEYS, DocOut, deep_nfc, nfc_class, render_meta
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, PRODUCES_QA, PRODUCES_TEXT, SUBSETS, RegisterParams
from .shards import (
    DOCS_PER_SHARD,
    ROWS_PER_SHARD,
    dumps,
    read_jsonl_zst,
    write_jsonl_zst,
    write_sharded,
)

TOOL = "ingest"
CONTRACT_VERSION = 19          # tool.toml [tool].contract_version 과 같아야 함(계약 시험이 대조)
ENGINE = "builtin"
BOX_THRESHOLD = 0.9          # 괘선 표 열 일치 임계(v1 사람 결정 2026-08-30 값). config.yaml 후보로 보고
JSON_FILES_PER_CHUNK = 250
PARQUET_ROWS_PER_CHUNK = 5_000
RAW_FILES_PER_CHUNK = 5_000
ADAPTERS: dict[str, Callable[..., list[DocOut]]] = {
    "law": law.render, "precedent": precedent.render, "admrul": admrul.render,
}


class IngestError(Exception):
    def __init__(self, name: str, what: str, exit_code: int = 1, details: list[str] | None = None,
                 extra: dict[str, Any] | None = None) -> None:
        super().__init__(f"{name}: {what}")
        self.name, self.what, self.exit_code, self.details = name, what, exit_code, details or []
        self.extra = extra or {}   # 상태 파일에만 더하는 칸(계약 판 12 §17.3 ①: failed_chunk·chunks·traceback)


@dataclass
class Env:
    corpus: Path
    out: Path
    raw_name: str
    text_name: str
    qa_name: str | None = None              # 계약 판 5: produces_qa 어댑터의 qa_jsonl 이름(레시피 outputs.qa)
    log: Callable[[str], None] = print
    stop_after_chunks: int | None = None  # 시험용: 청크 N개 뒤 일부러 죽기(재개 시험)
    # ── 실행 문맥: logs/run_context.json(content_id·derivation_key 밖, D2-0059 ①) ──
    argv: list[str] = field(default_factory=lambda: ["pmodel-ingest", "register"])  # 실제 명령 줄
    recipe: dict[str, str] | None = None        # {path, sha256} — --recipe shim 이면 sources.toml, --params 면 None
    origin: dict[str, str] = field(default_factory=dict)       # 파라미터 이름 → 온 층(§6.6 ⑧)
    paths: dict[str, dict[str, str]] = field(default_factory=dict)  # corpus_dir·output_dir → {path, origin}
    # ── resolved_config 본문(content_id 안·derivation_key 안 — resolved_config_sha256) ──
    source_review: dict[str, Any] | None = None  # {source, pending_human_decision, basis} — sources.toml 원천 항목 그대로(§2.2)
    workers: int = 1
    timings: dict[str, float] = field(default_factory=dict)
    inventory: dict[str, Any] | None = None     # raw 본문 source_inventory(§12.6) — run 이 시작할 때 원천에서 잰다
    precheck_how: dict[str, tuple[bool, str]] = field(default_factory=dict)  # 역할 → (적중, 이유) — precheck 때의 조회
    run_dir: Path | None = None                 # spine 실행 규약의 run 디렉터리(없으면 <out>/_runs/register/<원천>) — status·by_key.jsonl 의 자리(판 17)


# ── 판·digest ────────────────────────────────────────────────────────────
def pkg_dir() -> Path:
    return Path(__file__).resolve().parent


def source_digest() -> str:
    """derivation_key 의 소스 digest(tool.toml [source] include = tools/ingest/src). 기준 = 저장소 루트."""
    src = pkg_dir().parent
    base = src.parent.parent.parent if src.name == "src" else src.parent
    return M.tree_digest([src], base)


def engine_versions() -> dict[str, str]:
    return {"pyarrow": pyarrow.__version__, "zstandard": zstandard.__version__,
            "libzstd": ".".join(map(str, zstandard.ZSTD_VERSION)),
            "python": ".".join(platform.python_version_tuple()[:2])}


def git_sha() -> str:
    v = os.environ.get("PMODEL_GIT_SHA")
    if v:
        return v
    return "unknown"


def parents_in_run(parents: list[dict[str, str]]) -> dict[str, str]:
    """같은 실행의 parent(역할 → content_id) — resolved_config 본문 필수 키(manifest 규칙 판 6, D2-0070).
    raw = {}, text = {raw}, qa = {raw, text}(text 를 내는 어댑터만). manifest.parents 와 같은 목록에서 만든다(계보 ⊆ 정체성)."""
    return {p["role"]: p["content_id"] for p in parents}


def resolved_body(params: RegisterParams, role: str, source_review: dict[str, Any] | None,
                  parents: list[dict[str, str]], inventory: dict[str, Any] | None = None) -> dict[str, Any]:
    """resolved_config.yaml 본문(§6.6 닫힌 키) — 해석된 값만. cache_ignore 키(log_level·num_workers)는 params 에서 빼
    run_context 의 params_ignored 로 간다. 실행 문맥(argv·레시피 경로/sha·경로 루트·재실행 명령)은 여기 두지 않는다.
    parents_in_run(규칙 판 6) = 같은 실행에서 먼저 확정한 parent — 그래서 parent 가 바뀌면 자식 content_id 도 바뀐다."""
    body: dict[str, Any] = {
        "tool": TOOL, "tool_version": __version__, "role": role, "command": "register",
        "contract_version": CONTRACT_VERSION, "params": params.hashed(),
        "params_hash_excludes": list(CACHE_IGNORE), "parents_in_run": parents_in_run(parents),
    }
    if source_review is not None:
        body["source_review"] = dict(source_review)
    if role == "raw" and inventory is not None:   # 계약 판 7(§12.6): raw 만 — text·qa 는 parent content_id 로 따라감
        body["source_inventory"] = inventory
    return body


def derivation(params: RegisterParams, parents: list[dict[str, str]], role: str,
               source_review: dict[str, Any] | None, inventory: dict[str, Any] | None = None) -> str:
    """derivation_key — 정체성 입력 ⊆ 캐시 키 입력(§6.3): 쓸 resolved_config.yaml 바이트의 sha256 을 넣는다.
    그래서 source_review(권리 확정 여부)만 바뀌어도 옛 산출을 재사용하지 않는다."""
    return M.derivation_key(
        parents=parents, params_hash=M.params_hash(params.hashed()),
        resolved_config_sha256=M.resolved_config_sha256(body=resolved_body(params, role, source_review, parents, inventory)),
        tool=TOOL, tool_version=__version__,
        engine=ENGINE, engine_versions=engine_versions(), contract_version=CONTRACT_VERSION,
        source_digest=source_digest(), image_digest=None, tokenizer_line=None, chat_line=None, seed=None,
    )


def find_by_key(out: Path, name: str, key: str) -> Path | None:
    """같은 derivation_key 의 완성본 — 키 포인터 `output/_index/by-key/<키>`(spine keyindex, vendored)를 먼저 보고,
    없으면 `<tool>/<name>/*/manifest.json` 을 훑는다(찾으면 포인터를 다시 적음). 있으면 실행하지 않고 돌려준다(§2.4 ⑧)."""
    return lookup_key(out, name, key)[0]


def lookup_key(out: Path, name: str, key: str) -> tuple[Path | None, str]:
    """(완성본 | None, 이유) — 이유는 keyindex.lookup 의 사람 말 그대로(FOUND_INDEX·FOUND_SCAN·MISS_RETIRED·MISS_NONE 또는 그 변형)."""
    return keyindex.lookup(out, key, tool=TOOL, name=name)


def remember_key(out: Path, key: str, artifact_dir: Path, env: Env | None = None) -> None:
    """commit 이 돌려준 자리(새로 만들었든, 이미 있던 같은 내용에 정착했든, 재사용이든)를 이 키로 가리킨다.
    포인터는 산출물이 아니다 — 적지 못해도(읽기 전용 등) 실행은 성공이고 알리기만 한다."""
    try:
        keyindex.record(out, key, artifact_dir)
    except (OSError, M.ManifestError) as e:
        if env is not None:
            env.log(f"  (알림) 캐시 키 포인터를 적지 못함: {e}")


# ── 입력 ─────────────────────────────────────────────────────────────────
resolve_inputs = source_set.resolve_inputs


def read_index(path: Path) -> list[dict[str, Any]]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


MRC_ADAPTERS = mrc016.SHAPES.keys()   # 016 꼴 원천(mrc016·news_mrc)
#: 빈 응답 스텁(Open API 응답)이 있을 수 없는 배포본 원천 — 문구 휴리스틱을 쓰지 않음(회차 4b: 형사 QA 본문 「일치하는 … 없습니다」 오탐 ㉠ 1건)
NO_STUB_ADAPTERS = ("aihub_criminal", "aihub_admin", "p019", "trustbench", "news_mrc", "mrc_paragraphs")
STUB_PHRASES = ("일치하는 판례가 없습니다", "일치하는 법령이 없습니다", "일치하는 행정규칙이 없습니다")


def is_stub_bytes(data: bytes) -> bool:
    """Open API 빈 응답 문구(「일치하는 … 없습니다」). 크기가 아니라 내용으로(v1 126 B · v2 data_prec 77 B)."""
    head = data[:2000].decode("utf-8", errors="replace")
    return any(p in head for p in STUB_PHRASES) or ("일치하는" in head and "없습니다" in head and len(data) < 2000)


def check_record_file(adapter: str, path: str) -> tuple[int, str, str, str | None, str | None, dict[str, Any]]:
    """텍스트 원천 파일 하나: (크기, sha256, magic, 문제 | None, 현행여부 | None, 정보). 워커에서 돈다.

    문제 = "response_stub" 또는 파싱 실패 사유. 현행여부 = 행정규칙 `행정규칙기본정보.현행여부` 원천 값(앞뒤 공백 제거,
    다른 어댑터·읽지 못한 파일은 None) — 연혁 판 판정자(§5, 휴리스틱 아님).
    정보 = {records: 이 파일의 원천 레코드 수(스텁·파싱 실패 파일은 1), record_errors: 모양이 틀린 레코드 수(016 data[] 원소),
    subset: 하위 이름(QA 어댑터, 파일 단위 §4.6), split: 원천 split(016 파일 이름 TL_/VL_)} — 계약 판 5 레코드 수지(both)."""
    p = Path(path)
    nlines = None
    if adapter in hfdata.HF_ADAPTERS and hfdata.fmt_of(p) == "jsonl":   # 판 9: jsonl 레코드 수를 해시를 재는 같은 걸음에서 셈(§14.4)
        size, sha, magic, nlines = rawfiles.hash_file_lines(p)
    else:
        size, sha, magic = rawfiles.hash_file(p)
    err = None
    current = None
    info: dict[str, Any] = {"records": 1, "record_errors": 0, "subset": None, "split": None}
    name = unicodedata.normalize("NFC", p.name)
    try:
        if adapter == benchitems.ADAPTER:
            # 계약 판 13(§18.3 ①②⑨): 문항 파일 = json·jsonl·parquet(JSON 은 삼중 따옴표만 고쳐 읽음), 그 밖(시험지·정답 PDF)은 레코드 0 인 등록 전용 파일.
            # 하위 이름은 원천 공통 접두가 필요해 호출자(build_raw_entries·raw_triage_recheck)가 붙임
            ff = benchitems.file_facts(p)
            info.update({"records": ff["records"], "split": ff["split"], "shape": ff["shape"], "non_item": ff["non_item"],
                         "repair_strings": ff["repair_strings"]})
            err = ff["err"]
            return size, sha, magic, err, None, _err_info(info, err)
        if adapter == jsonrec.ADAPTER:
            # 계약 판 14(§19.2): 파일 하나를 통째로 파싱해 모양(표 안 셋)·레코드 수·증강 유형을 정함. split·subset 은 경로 접두가 필요해 호출자가 채움
            jf = jsonrec.json_facts(p)
            info.update({"records": jf["records"], "shape": jf["shape"], "aug_type": jf["aug_type"], "shape_err": jf["shape_err"],
                         "err_records": jf["err_records"]})
            err = jf["err"]
            return size, sha, magic, err, None, _err_info(info, err)
        if adapter in jsonqa.ADAPTERS:
            # 계약 판 16(§19.2·§19.3): 파일 하나를 통째로 파싱해 모양·행 수를 정함(초안 txt 는 읽지 않음). split 은 경로 접두가 필요해 호출자가 채움
            qf = jsonqa.facts(p, adapter)
            info.update({"records": qf["records"], "shape": qf["shape"], "subset": qf["subset"], "shape_err": qf["shape_err"], "non_item": qf["non_item"]})
            return size, sha, magic, qf["err"], None, _err_info(info, qf["err"])
        if adapter == jsonrec.REGISTER_ADAPTER:   # 판 14(§19.3): 파일을 raw 행으로만 — 레코드 수는 셈만, 깨진 JSON 은 파일째 parse_error
            rf = jsonrec.register_facts(p)
            info["records"] = rf["records"]
            err = rf["err"]
            return size, sha, magic, err, None, _err_info(info, err)
        if adapter in hfdata.HF_ADAPTERS:
            # 계약 판 9(§14.2·§14.3): 레코드 수 = parquet 꼬리의 행 수·jsonl 비지 않은 줄·JSON 배열 길이(행을 읽지 않음 — 등록만 원천도 같음),
            # 하위·split = 파일 이름·열 집합. 행 단위 문제(선호 쌍 턴 모양 등)는 text·qa 단계가 records_parse_error 로 셈
            d = hfdata.describe_file(adapter, p, SUBSETS.get(adapter, ((), ()))[1])
            info["subset"], info["split"] = d["subset"], d["split"]
            n, cerr = (nlines, None) if nlines is not None else hfdata.count_records(p)
            info["records"] = n
            err = d["err"] or cerr
            return size, sha, magic, err, None, _err_info(info, err)
        if adapter == "precedent":
            pq.read_schema(p)
            info["records"] = int(pq.ParquetFile(p).metadata.num_rows)
        else:
            data = p.read_bytes()
            if adapter not in NO_STUB_ADAPTERS and is_stub_bytes(data):
                return size, sha, magic, "response_stub", None, info
            if adapter in ("police_pdf", "kci_meta"):
                # PDF 원천 — JSON 파싱 없이 해시만(§13.3·§13.4). route·convert 는 build_raw_entries 뒤에서 채움
                return size, sha, magic, None, None, info
            if adapter in MRC_ADAPTERS:
                split, subset = mrc016.parse_name(name, adapter)
                info["split"], info["subset"] = split, subset
                if subset is None:
                    raise ValueError("파일 이름이 {TL,VL}_<하위>.json(하위 = ingest.md §4.6 닫힌 목록)이 아니다")
            if adapter in lawqa.ADAPTERS and name.endswith(".csv"):
                info["subset"] = "source"
                pp = lawqa.parse_csv_path(name, unicodedata.normalize("NFC", p.parent.name), adapter)
                info["split"] = pp[2] if pp else None
                err = lawqa.check_csv(data, name, unicodedata.normalize("NFC", p.parent.name), adapter)
                return size, sha, magic, err, None, _err_info(info, err)
            if adapter == "p019" and name.endswith(".xml"):
                xd = p019.xml_dir(p.parent.name)
                info["subset"], info["split"] = xd if xd else (None, None)
                if xd is None:
                    err = "XML 디렉터리가 source/<TS|VS>_<1.판결문|2.약관> 이 아니다"
                else:
                    p019.read_xml(data)
                return size, sha, magic, err, None, _err_info(info, err)
            if adapter == "trustbench" and name.endswith(".csv"):
                info["subset"] = "source_csv"   # 등록만(register_only_subsets) — 읽지 않음
                return size, sha, magic, None, None, info
            doc = json.loads(data)
            if adapter in lawqa.ADAPTERS:
                pl = lawqa.parse_label_name(name, adapter)
                info["subset"] = pl[0] if pl else None
                err = "라벨 파일 이름이 <접두>_<B|P|K|H>_<id>_<QA|SUM>_<n>.json 이 아니다" if pl is None else lawqa.label_ok(doc)
            elif adapter == "p019":
                info["subset"] = p019.label_subset(name)
                err = p019.label_ok(doc, info["subset"])
            elif adapter == "trustbench":
                pn = trustbench.parse_name(name)
                info["subset"], info["split"] = pn if pn else (None, None)
                err = "라벨 파일 이름이 <하위>_<val|train>_<id>.json 이 아니다" if pn is None else trustbench.label_ok(doc, pn[0])
            if adapter == "law":
                lw = doc.get("법령") if isinstance(doc, dict) else None
                if not (isinstance(lw, dict) and isinstance(lw.get("기본정보"), dict) and lw.get("법령키")):
                    err = "법령.기본정보·법령키 없음"
            elif adapter == "admrul":
                sv = doc.get("AdmRulService") if isinstance(doc, dict) else None
                if not (isinstance(sv, dict) and isinstance(sv.get("행정규칙기본정보"), dict)
                        and sv["행정규칙기본정보"].get("행정규칙일련번호")):
                    err = "AdmRulService.행정규칙기본정보·행정규칙일련번호 없음"
                else:
                    v = sv["행정규칙기본정보"].get("현행여부")
                    current = str(v).strip() if v is not None else None
            elif adapter == "p115":
                subset, why = p115.subset_of(name, doc)
                info["subset"] = subset
                err = why
            elif adapter in MRC_ADAPTERS:
                recs = doc.get("data") if isinstance(doc, dict) else None
                if not isinstance(recs, list):
                    err = "최상위 data 가 목록이 아님"
                else:
                    info["records"] = len(recs)
                    bad = [i for i, e in enumerate(recs) if not mrc016.record_ok(e, mrc016.answer_key(adapter))]
                    info["record_errors"], info["record_error_pos"] = len(bad), bad   # 위치는 행 단위 표본(판 16)에서 앞 M 개 안의 것만 세려고
    except Exception as e:  # noqa: BLE001 — 깨진 레코드는 멈출 일이 아니라 표시할 일(§2.1)
        err = f"{type(e).__name__}: {str(e)[:200]}"
    return size, sha, magic, err, (current if err is None else None), _err_info(info, err)


def _err_info(info: dict[str, Any], err: str | None) -> dict[str, Any]:
    if err is not None and not info.get("err_records"):   # err_records(판 15 ㉯): 파일은 읽었고 레코드 수를 앎 — 그 수 전부가 parse_error
        info["records"], info["record_errors"] = 1, 0
    return info


def aug_excluded(params: RegisterParams, info: dict[str, Any]) -> bool:
    """판 14(§19.2 ④·§11.6 ⑨): 증강 유형이 허용 목록(augmentation_types_allowed) 밖인 info_list_contents 파일 = 등록만(raw register_only). 목록이 없으면 거르지 않음."""
    allowed = params.augmentation_types_allowed
    return allowed is not None and info.get("shape") == "info_list_contents" and info.get("aug_type") not in allowed


def jsonrec_head_scan(paths: list[Path], corpus: Path, workers: int, adapter: str = jsonrec.ADAPTER) -> list[tuple[str, str]]:
    """고르지 않은 파일의 모양 훑기(머리만) — [(경로, 사유)]: 모양이 표 밖인 파일. 읽지 못한 파일(깨짐)은 등록하지 않으므로 여기서 보지 않음."""
    from concurrent.futures import ThreadPoolExecutor

    def one(p: Path) -> tuple[str, str] | None:
        r = jsonrec.head_shape(p) if adapter == jsonrec.ADAPTER else jsonqa.head_shape(p, adapter)
        if r["shape"] is None and r["err"] is None:
            return rawfiles.rel_nfc(p, corpus), f"머리의 최상위 꼴·첫 레코드 키가 {adapter} 모양 표(ingest.md §19.2·§19.3) 밖"
        return None

    with ThreadPoolExecutor(max_workers=max(4, min(32, workers * 2))) as ex:
        return [x for x in ex.map(one, paths) if x]


def out_of_scope(params: RegisterParams, subset: str | None) -> bool:
    """범위 밖 하위의 파일인가(파일 단위 판정, §5.1) — out_of_scope_subsets 에 그 하위가 있거나 ["all"]."""
    oos = set(params.out_of_scope_subsets)
    return bool(oos) and ("all" in oos or (subset is not None and subset in oos))


def raw_record_triage(params: RegisterParams, err: str | None, current: str | None, subset: str | None = None,
                      non_item: bool = False) -> tuple[list[str], str | None]:
    """텍스트 원천 파일 행의 (flags, exclude_reason). 판정 순서 빈 응답 스텁 → 파싱 실패 → 연혁 판 → 범위 밖(앞의 것이
    붙으면 뒤는 보지 않음, §3·§5). 연혁 판 = history_versions = register_only 이고 원천 현행여부 = N. 범위 밖 =
    out_of_scope_mode = register_only 이고 그 파일의 하위가 out_of_scope_subsets 안(include 면 raw 표시 없이 문서·QA 에 flag).
    postcheck raw_triage_recheck 도 이 함수가 아니라 원천을 다시 읽어 같은 규칙으로 잰다.
    계약 판 7(§12.8 ③): register_only = true(원천 전체 등록만)면 모든 텍스트 원천 파일 행이 exclude_reason = register_only
    (스텁·파싱 실패 flag 는 사실이라 그대로 붙임). register_only_subsets 의 하위 파일은 파싱 실패 뒤·연혁 판 앞."""
    if params.register_only:
        base = ["response_stub"] if err == "response_stub" else ["parse_error"] if err else []
        return [*base, "register_only"], "register_only"
    if err == "response_stub":
        return ["response_stub"], "response_stub"
    if err:
        return ["parse_error"], None
    if non_item:   # 계약 판 13(§18.3 ⑨): 문항 파일이 아닌 파일(기출 시험지·정답 PDF) — 등록만, 문항 0
        return ["register_only"], "register_only"
    if subset is not None and subset in params.register_only_subsets:
        return ["register_only"], "register_only"
    if params.history_versions == "register_only" and current == "N":
        return ["noncurrent_version"], "noncurrent_version"
    if params.out_of_scope_mode == "register_only" and out_of_scope(params, subset):
        return ["out_of_scope"], "out_of_scope"
    return [], None


def _check_record_job(job: tuple[str, str]) -> tuple[int, str, str, str | None, str | None, dict[str, Any]]:
    t = time.monotonic()   # 판 15(§21.4): 이 파일을 처리하기 시작한 시각 — raw 단계의 첫 처리 시각(고정비)을 위해 info 에 실음(register 가 꺼냄)
    r = check_record_file(*job)
    r[5]["_t"] = t
    return r


class TimedFn:
    """워커에 넘기는 청크 함수의 래퍼(판 15 §21.4) — 청크 처리를 시작한 시각(time.monotonic, 프로세스 사이 비교 가능)을 영수증 `t_first` 에(청크 함수가 첫 레코드 시각을 적었으면 그것), 청크 처리 시간을 `chunk_s` 에 실어 돌려줌.
    단계의 고정비 fixed_seconds = (영수증 t_first 의 최솟값 − 단계 시작). 파일 통째 파싱 시간(`parse_s`)은 청크 함수가 스스로 적음."""

    def __init__(self, fn: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self.fn = fn

    def __call__(self, job: dict[str, Any]) -> dict[str, Any]:
        t = time.monotonic()
        t_cpu = time.perf_counter()
        res = self.fn(job)
        if res.get("t_first") is None:   # 청크 함수가 첫 레코드 처리 시작 시각을 적지 않았으면(법령·판례·QA 원천 등) 청크 처리 시작 시각
            res["t_first"] = t
        res["chunk_s"] = time.perf_counter() - t_cpu
        return res


def stage_fixed_seconds(t_firsts: Any, m0: float, wall: float, records: int) -> float:
    """판 15(§21.4) fixed_seconds = 단계 시작~첫 레코드 처리 시작의 가장 이른 시각(m0 보다 이른 값 = 재개로 건너뛴 옛 영수증은 무시). 레코드 0 단계·시각이 없으면 단계 시간 전체."""
    if records <= 0:
        return wall
    ts = [t for t in t_firsts if t is not None and t >= m0]
    return min(max(min(ts) - m0, 0.0), wall) if ts else wall


# ── partial(청크·receipt) ───────────────────────────────────────────────
class Partial:
    """`<out>/_partial/<key>/<stage>/` 의 청크 receipt. completed receipt 가 있는 청크는 다시 하지 않는다."""

    def __init__(self, root: Path, stage: str) -> None:
        self.dir = root / stage
        self.dir.mkdir(parents=True, exist_ok=True)
        self.resumed: list[str] = []

    def receipt_path(self, name: str) -> Path:
        return self.dir / f"{name}.receipt.json"

    def done(self, name: str, sig: str) -> dict[str, Any] | None:
        p = self.receipt_path(name)
        if not p.is_file():
            return None
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if r.get("status") != "completed" or r.get("sig") != sig:
            return None
        for f in r.get("files", []):
            if not (self.dir / f).is_file():
                return None
        self.resumed.append(name)
        return r

    def complete(self, name: str, sig: str, body: dict[str, Any], files: list[str]) -> dict[str, Any]:
        r = {"status": "completed", "sig": sig, "claim_owner": os.getpid(),
             "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "files": files, **body}
        tmp = self.receipt_path(name).with_suffix(".tmp")
        tmp.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.receipt_path(name))
        return r


def sig_of(obj: Any) -> str:
    return hashlib.sha256(dumps(obj).encode("utf-8")).hexdigest()[:32]


# ── raw 단계 ─────────────────────────────────────────────────────────────
def attachment_rows_of_sample(index_rows: list[dict[str, Any]], files: list[Path]) -> set[int]:
    """표본 실행 — 고른 레코드 파일(행정규칙 `<번호>_<ID>.json`)을 `rules` 가 가리키는 첨부 색인 행의 번호(ingest.md §12.4). 파일 이름 줄기 = 색인 rules 값(실측 ㉠ 21,911 값 모두 일치)."""
    stems = {unicodedata.normalize("NFC", p.stem) for p in files}
    return {i for i, r in enumerate(index_rows) if stems & {unicodedata.normalize("NFC", str(x)) for x in (r.get("rules") or [])}}


def build_raw_entries(params: RegisterParams, env: Env, part: Partial
                      ) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, str]]:
    """raw_files 행 전부(정렬 전) + 측정 재료 + 파싱 실패 {raw_id: 사유}."""
    corpus = env.corpus
    located, files = source_set.selected_inputs(params, corpus)
    split_map, _ = source_set.read_split_index(params, corpus)   # precheck 가 sha256·열·값을 이미 대조
    rels = [rawfiles.rel_nfc(p, corpus) for p in files]
    entries: list[dict[str, Any]] = []
    parse_err: dict[str, str] = {}
    recs: Counter = Counter()  # 레코드 수지(both): read·parse_error·history·out_of_scope·register_only
    rows_m = (params.sample or {}).get("rows_per_file") if params.sample else None   # 판 9 §14.4 — 고른 파일마다 앞 M 레코드만 읽음
    bench_prefix = (hfdata.common_prefix(params.inputs) if params.adapter in (benchitems.ADAPTER, jsonrec.ADAPTER, jsonrec.REGISTER_ADAPTER,
                                                                           *jsonqa.ADAPTERS) else "")
    t_firsts: list[float | None] = []   # 판 15(§21.4): raw 단계의 파일 처리 시작 시각(워커)
    shape_errs: list[tuple[str, str]] = []   # 판 14(§19.2 ①): 모양이 표 밖인 파일 — 원천의 문제라 input_schema_mismatch 로 멈춤(파일 단위 parse_error 아님)
    if params.adapter in (jsonrec.ADAPTER, jsonqa.ADAPTER_QA, jsonqa.ADAPTER_DIALOGUE) and len(files) < len(located):
        picked = set(files)   # 표본 실행에서도 열 판정은 location 의 모든 파일 — 고르지 않은 파일은 머리만 읽는 훑기(§19.4)
        shape_errs += jsonrec_head_scan([p for p in located if p not in picked], corpus, env.workers, params.adapter)
    repairs: Counter = Counter()   # 판 13: measure ingest.json_repairs 재료 — 삼중 따옴표를 고쳐 읽은 JSON 파일 수·바꾼 글 수
    n_chunks = (len(files) + RAW_FILES_PER_CHUNK - 1) // RAW_FILES_PER_CHUNK
    for ci in range(n_chunks):
        sl = slice(ci * RAW_FILES_PER_CHUNK, (ci + 1) * RAW_FILES_PER_CHUNK)
        name = f"records_{ci:06d}"
        sig = sig_of([params.adapter, rels[sl]])
        r = part.done(name, sig)
        if r is None:
            jobs = [(params.adapter, str(p)) for p in files[sl]]
            try:   # 계약 판 12(§17.3 ①): 묶음 실패는 이름 있는 오류 — 읽기(원천 파일 열기·해시)는 input_read_failed, 영수증 쓰기는 disk_full·output_not_writable
                try:
                    if env.workers > 1 and len(jobs) > 50:
                        with ProcessPoolExecutor(max_workers=env.workers) as ex:
                            res = list(ex.map(_check_record_job, jobs, chunksize=32))
                    else:
                        res = [_check_record_job(j) for j in jobs]
                except OSError as e:
                    raise chunkerr.InputReadError(f"{type(e).__name__}: {e}") from e
                r = part.complete(name, sig, {"rows": [[rel, *x] for rel, x in zip(rels[sl], res, strict=True)]}, [])
            except Exception as e:  # noqa: BLE001
                reused_n = len(part.resumed)
                raise chunk_failure("raw", name, {"_where": {"file": rels[sl][0] if rels[sl] else None, "start": ci * RAW_FILES_PER_CHUNK,
                                                                       "stop": min((ci + 1) * RAW_FILES_PER_CHUNK, len(files))}},
                                    e, {"total": n_chunks, "reused": reused_n, "completed": ci - reused_n, "cancelled": n_chunks - ci - 1}) from e
            env.log(f"  raw 레코드 파일 청크 {ci + 1}/{n_chunks}")
        for (rel, size, sha, magic, err, current, info), disk in zip(r["rows"], files[sl], strict=True):
            t_firsts.append(info.pop("_t", None))   # 판 15(§21.4)
            e = rawfiles.base_entry(rel, params.source, "record", size, sha, magic)
            disk_rel = disk.relative_to(corpus).as_posix()
            if disk_rel != rel:
                e["path_on_disk"] = disk_rel
            if params.adapter == benchitems.ADAPTER and not info.get("non_item"):   # 판 13 §18.3 ④: 하위 = 원천 공통 접두를 뗀 경로에서 확장자를 뗀 것
                info["subset"] = benchitems.subset_of(hfdata.rel_of(rel, bench_prefix))
                if info.get("repair_strings"):
                    repairs["files"] += 1
                    repairs["strings"] += int(info["repair_strings"])
            if params.adapter in jsonqa.ADAPTERS:   # 판 16: split = 경로 성분 접두(TS_·TL_·VS_·VL_·training(·validation()
                info["split"] = jsonqa.split_of(hfdata.rel_of(rel, bench_prefix))
                if info.get("shape_err"):
                    shape_errs.append((rel, info["shape_err"]))
            if params.adapter in (jsonrec.ADAPTER, jsonrec.REGISTER_ADAPTER):   # 판 14: split = 경로 성분의 TS_·TL_·VS_·VL_ 접두, 하위(구매도서꼴) = 첫 디렉터리
                rp = hfdata.rel_of(rel, bench_prefix)
                info["split"] = jsonrec.split_of(rp)
                if info.get("shape") == "paragraph_sentences":
                    info["subset"] = jsonrec.book_subset(rp)
                if info.get("shape_err"):
                    shape_errs.append((rel, info["shape_err"]))
            if info.get("split"):
                e["origin"]["split"] = info["split"]
            if params.split_index is not None:   # §12.6 — 반입 기록의 split 이 어댑터 규칙(파일 이름 등)보다 앞섬
                sp = source_set.split_for(rel, split_map, params)
                if sp is not None:
                    e["origin"]["split"] = sp
            fl, reason = raw_record_triage(params, err, current, info.get("subset"),
                                           non_item=bool(info.get("non_item")) or aug_excluded(params, info))
            tot_n = int(info.get("records", 1))
            rec_n = min(tot_n, rows_m) if rows_m else tot_n   # 읽은 레코드(행 단위 표본이면 앞 M 개까지)
            recs["read"] += rec_n
            recs["total"] += tot_n   # 고른 파일의 원천 레코드 수(records_in_sampled_files)
            if reason == "register_only":   # 그 파일의 레코드 수 전부(스텁·파싱 실패 파일도 지금 셈법대로 1)
                recs["register_only"] += rec_n
            elif err and err != "response_stub":
                recs["parse_error"] += rec_n if info.get("err_records") else 1
            elif not err:
                pos = info.get("record_error_pos")
                recs["parse_error"] += (sum(1 for i in pos if i < rows_m) if (pos is not None and rows_m) else int(info.get("record_errors", 0)))
            if reason == "noncurrent_version":
                recs["history"] += 1
            elif reason == "out_of_scope":
                recs["out_of_scope"] += rec_n
            e["triage"]["flags"] += fl
            if reason:
                e["triage"]["exclude_reason"] = reason
            if err:  # 빈 응답 스텁·파싱 실패 — 문서를 내지 않음(연혁 판 제외는 parse_err 가 아니라 raw 행의 exclude_reason)
                parse_err[e["id"]] = err
            entries.append(e)
    if shape_errs:
        raise IngestError("input_schema_mismatch", f"{params.adapter} 모양 표(ingest.md §19.2·§19.3) 밖의 파일 {len(shape_errs)}개 — 예 {shape_errs[0][0]}: {shape_errs[0][1]}", 2,
                          [f"{r}: {w}" for r, w in shape_errs[:20]])
    row_bytes = None   # 판 11(§12.4): 행 길이 보정의 자 — 행 단위 표본(rows_per_file)에서 parquet 행 그룹 메타데이터·jsonl 줄 바이트(JSON 배열은 못 잼)
    if rows_m and params.adapter in hfdata.HF_ADAPTERS:
        got = [x for x in (hfdata.row_bytes(pp, rows_m) for pp in files) if x is not None]
        row_bytes = (sum(a for a, _ in got), sum(b for _, b in got)) if got else None
    facts: dict[str, Any] = {"input_files": len(files), "input_bytes": sum(e["size"] for e in entries),
                                                         "attach": None, "path_nfc_collisions": 0, "files_located": len(located),
                             "sample": source_set.sample_measure(params, corpus, located, files, records_total=recs["total"],
                                                                 records_read=recs["read"], row_bytes=row_bytes),
                             "records": {k: recs.get(k, 0) for k in ("read", "parse_error", "history", "out_of_scope",
                                                                     "register_only")},
                             "route_assignment": params.route_assignment,
                             "relevance_meta": params.relevance_meta,
                             "t_firsts": t_firsts,
                             "json_repairs": ({"files": repairs["files"], "strings": repairs["strings"]}
                                              if params.adapter == benchitems.ADAPTER else None),
                             "meta_join": None}
    # ── 경로 배정(§13.2) — police_pdf·kci_meta ────────────────────────────
    if params.route_assignment == "by_canonical_format":
        if params.adapter == "kci_meta" and params.meta_index is not None:
            from pathlib import PurePosixPath as _PPP

            from .adapters import kci_meta as _kci
            _meta_parent_rel = str(_PPP(params.meta_index.path).parent)
            _data_parent = _PPP(params.meta_index.path).parent.name
            _conn = _kci.open_meta(corpus / params.meta_index.path)
            try:
                _rows = _kci.load_rows(_conn, params.meta_index.source)
            finally:
                _conn.close()
            _ft_index = _kci.build_ft_index(_rows, _data_parent)
            _finish_info = _kci.finish(entries, _ft_index, params, _meta_parent_rel)
            # deleted 는 finish() 가 이미 계산(짝 맞은 entries 중 deleted=1, §13.6)
            # rows_without_file: ft_index 키 중 고르기 전 전체 파일(located)에 없는 것(§13.6 — 표본이 아님)
            _located_keys: set[str] = set()
            for _lp in located:
                _lrel = rawfiles.nfc(_lp.relative_to(corpus).as_posix())
                _lkey = _lrel[len(_meta_parent_rel) + 1:] if _lrel.startswith(_meta_parent_rel + "/") else _lrel
                _located_keys.add(_lkey)
            _finish_info["rows_without_file"] = sum(1 for _k in _ft_index if _k not in _located_keys)
            facts["meta_join"] = _finish_info
        elif params.adapter == "police_pdf":
            from .adapters import police_pdf as _ppdf
            _ppdf.finish(entries)
    if params.attachments is not None and params.adapter == "admrul":
        a = params.attachments
        index_rows = read_index(corpus / a.index)
        only_rows = (attachment_rows_of_sample(index_rows, files) if params.sample else None)   # 표본이면 고른 레코드가 가리키는 색인 행만(§12.4, 판 17)
        plan, missing, closure = rawfiles.plan_attachments(index_rows, corpus, a.base, a.scan, only_rows)
        paths = [corpus / pl.get("disk", pl["path"]) for pl in plan]
        hashed: list[tuple[int, str, str]] = []
        n_chunks = (len(plan) + RAW_FILES_PER_CHUNK - 1) // RAW_FILES_PER_CHUNK
        for ci in range(n_chunks):
            sl = slice(ci * RAW_FILES_PER_CHUNK, (ci + 1) * RAW_FILES_PER_CHUNK)
            name = f"attach_{ci:06d}"
            sig = sig_of([pl["path"] for pl in plan[sl]])
            r = part.done(name, sig)
            if r is None:
                res = rawfiles.hash_many(paths[sl], threads=max(4, min(32, env.workers * 2)))
                r = part.complete(name, sig, {"rows": [list(x) for x in res]}, [])
                env.log(f"  첨부 해시 청크 {ci + 1}/{n_chunks}")
                if env.stop_after_chunks is not None and ci + 1 >= env.stop_after_chunks:
                    raise SystemExit(f"[시험] 첨부 청크 {ci + 1}개 뒤 일부러 멈춤")
            hashed.extend(tuple(x) for x in r["rows"])
        att_entries = [rawfiles.base_entry(pl["path"], params.source, pl["subtype"], *h)
                       for pl, h in zip(plan, hashed, strict=True)]
        for e, pl in zip(att_entries, plan, strict=True):
            if pl.get("disk") and pl["disk"] != pl["path"]:
                e["path_on_disk"] = pl["disk"]
        st = rawfiles.finish_attachment_entries(att_entries, plan, index_rows)
        entries.extend(att_entries)
        facts["attach"] = {**closure, "missing_list": missing, "sha256_mismatch": st.get("sha256_mismatch", 0),
                           "noncanonical": st.get("noncanonical", 0)}
    # 같은 NFC 경로가 둘 이상이면(§2.2): 실제 이름의 UTF-8 바이트 순으로 첫째는 그대로, 둘째부터 id·path 끝에
    # `~<실제 이름 UTF-8 바이트의 sha256 앞 8자>` — 내용이 아니라 이름의 해시라 내용이 같아도 겹치지 않는다
    groups: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        groups.setdefault(e["path"], []).append(e)
    for same in groups.values():
        if len(same) < 2:
            continue
        same.sort(key=lambda x: x.get("path_on_disk", x["path"]).encode("utf-8"))
        for e in same[1:]:
            h = hashlib.sha256(e.get("path_on_disk", e["path"]).encode("utf-8")).hexdigest()[:8]
            e["path"] = f"{e['path']}~{h}"
            e["id"] = f"raw:{e['path']}"
            e["origin"]["path"] = e["path"]
            facts["path_nfc_collisions"] += 1
    return entries, facts, parse_err


def records_measures(rc: dict[str, int], params: RegisterParams) -> dict[str, Any]:
    """레코드 수지 measure 넷(both — raw 단계가 판정). null 닫힌 목록 ⑤⑥: history_versions 없음·out_of_scope_subsets 빔."""
    return {
        "ingest.records_read": rc["read"],
        "ingest.records_parse_error": rc["parse_error"],
        "ingest.records_history_excluded": rc["history"] if params.history_versions is not None else None,
        "ingest.records_out_of_scope_excluded": rc["out_of_scope"] if params.out_of_scope_subsets else None,
        # 판 7 null 닫힌 목록 ⑧: register_only = false 이고 register_only_subsets = [] 면 재지 않음
        "ingest.records_register_only_excluded": (rc.get("register_only", 0)
                                                  if params.register_only or params.register_only_subsets
                                                  or params.augmentation_types_allowed is not None else None),   # 판 14: 증강 거름도 파일을 등록만 하게 함
        # 판 10 null 닫힌 목록 ⑨: languages_allowed = null 이면 재지 않음. raw 는 언어를 보지 않고 넘기므로 0
        "ingest.records_language_register_only": 0 if params.languages_allowed is not None else None,
    }


def record_stubs(entries: Any) -> int:
    """장부 레코드 칸 response_stub = 텍스트 원천 파일 행 중 exclude_reason = response_stub(파일 = 레코드)."""
    return sum(1 for e in entries if e["origin"]["subtype"] == "record" and e["triage"]["exclude_reason"] == "response_stub")


def record_junk(entries: Any) -> int:
    return sum(1 for e in entries if e["origin"]["subtype"] == "record" and e["triage"]["exclude_reason"] == "junk_file")


def raw_measures(entries: list[dict[str, Any]], facts: dict[str, Any], dup_groups: int,
                 params: "RegisterParams | None" = None) -> dict[str, Any]:
    """raw 쪽 measure(tool.toml raw_side). 첨부 색인이 없는 원천은 attach_* = null(재지 않음)."""
    fl: Counter = Counter()
    ex: Counter = Counter()
    for e in entries:
        fl.update(e["triage"]["flags"])
        if e["triage"]["exclude_reason"]:
            ex[e["triage"]["exclude_reason"]] += 1
    att = facts.get("attach")
    has_att = att is not None
    att = att or {}

    def a(k: str) -> Any:
        return att.get(k, 0) if has_att else None

    # 경로 배정 measure — route_assignment = none 이면 None(§13.6). 테스트 _conditional_null 이 True 로 처리
    # 닫힌 집합의 키는 0 이어도 모두 포함(§13.6 「0 인 키도 다 둠」)
    _ROUTE_KEYS = ("hwp2md", "null", "pdf2md")   # ROUTE_BY_FORMAT 비-None 값 + null(알파벳 순)
    _CONVERT_KEYS = ("false", "null", "true")    # bool + null 세 가지(알파벳 순)
    _TIER_KEYS = ("A", "B", "C", "X", "null")    # relevance_tier_meta 등급 + null(설계 §5.4)
    has_route = facts.get("route_assignment") == "by_canonical_format"
    route_counts: dict[str, int] | None = None
    convert_counts: dict[str, int] | None = None
    relevance_tier_meta_counts: dict[str, Any] | None = None
    if has_route:
        rc: Counter = Counter({k: 0 for k in _ROUTE_KEYS})   # 0 채우기
        cc: Counter = Counter({k: 0 for k in _CONVERT_KEYS})  # 0 채우기
        for e in entries:
            t = e["triage"]
            route_val = t.get("route")
            rc["null" if route_val is None else route_val] += 1  # null 키: "null"(JSON 규약, §13.6)
            # convert 값: True→"true", False→"false", None→"null" (JSON 규약에 맞춤)
            cv = t.get("convert")
            cc["null" if cv is None else ("true" if cv else "false")] += 1
        route_counts = {k: v for k, v in sorted(rc.items())}
        convert_counts = {k: v for k, v in sorted(cc.items())}
    # relevance_meta 가 rules_v3 이면 null 이 아님 — 파라미터로 정함(§13.6, 데이터가 아님)
    _relev_meta = (params.relevance_meta if params is not None else None) or facts.get("relevance_meta")
    has_relev = has_route and _relev_meta == "rules_v3"
    if has_relev:
        tc: Counter = Counter({k: 0 for k in _TIER_KEYS})  # 0 채우기
        for e in entries:
            tier_val = e["triage"].get("relevance_tier_meta")
            tc["null" if tier_val is None else tier_val] += 1  # null 키: "null"(JSON 규약, §13.6)
        # c_included_by_domain: finish() 가 정확히 계산해 meta_join 에 넣음
        _mj = facts.get("meta_join") or {}
        c_by_dom = _mj.get("c_included_by_domain", 0)
        relevance_tier_meta_counts = {k: v for k, v in sorted(tc.items())}
        relevance_tier_meta_counts["c_included_by_domain"] = c_by_dom

    return {
        "ingest.raw_entries": len(entries),
        "ingest.raw_bytes": sum(e["size"] for e in entries),
        "ingest.raw_by_format": dict(sorted(Counter(e["format"] for e in entries).items())),
        "ingest.raw_flag_counts": dict(sorted(fl.items())),
        "ingest.raw_exclude_reason_counts": dict(sorted(ex.items())),
        "ingest.raw_dup_groups": dup_groups,
        "ingest.attach_index_rows": a("index_rows"),
        "ingest.attach_rows_missing": a("missing_rows"),
        "ingest.attach_rows_missing_list": att.get("missing_list", []) if has_att else None,
        "ingest.attach_unindexed_files": a("unindexed"),
        "ingest.attach_sha256_mismatch": a("sha256_mismatch"),
        "ingest.attach_noncanonical": a("noncanonical"),
        "ingest.path_nfc_collisions": facts.get("path_nfc_collisions", 0),
        "ingest.route_counts": route_counts,
        "ingest.convert_counts": convert_counts,
        "ingest.relevance_tier_meta_counts": relevance_tier_meta_counts,
        "ingest.meta_join": facts.get("meta_join"),
    }


# ── text 단계: 청크 렌더(워커) ────────────────────────────────────────────
_JOIN_CACHE: dict[str, dict[str, dict[str, Any]]] = {}


def _join_map(corpus: str, join: dict[str, Any] | None) -> dict[str, dict[str, Any]] | None:
    if not join:
        return None
    key = f"{corpus}|{join['index']}"
    if key not in _JOIN_CACHE:
        m: dict[str, dict[str, Any]] = {}
        with open(Path(corpus) / join["index"], encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    k = join_key(r.get(join["key"]))
                    if k is not None:
                        m[k] = r
        _JOIN_CACHE[key] = m
    return _JOIN_CACHE[key]


def join_key(v: Any) -> str | None:
    """조인 키 정규화: 10진 정수 문자열(앞 0·공백 제거). 정수가 아니면 None(짝 없음)."""
    t = str(v).strip() if v is not None else ""
    return str(int(t)) if t.isdigit() else None


def doc_origin_meta(doc_role: str, origin: dict[str, Any] | None) -> dict[str, Any]:
    """§12.1 text_jsonl 선택 키 — 원천 항목에 origin_method 가 있으면 모든 문서에(qa_context 는 origin_parts.context 가 앞섬),
    origin_model 은 그 값이 llm_permitted·llm_prohibited 일 때(llm_permitted 필수 — precheck), third_party_document 는
    qa_context 이고 third_party_excerpt ∋ context 일 때만 true(그 밖에는 키를 적지 않음)."""
    if not origin:
        return {}
    om = origin.get("context") if doc_role == "qa_context" and origin.get("context") else origin.get("origin_method")
    out: dict[str, Any] = {}
    if om:
        out["origin_method"] = om
        if om in ("llm_permitted", "llm_prohibited") and origin.get("origin_model"):
            out["origin_model"] = origin["origin_model"]
    if doc_role == "qa_context" and origin.get("third_party_context"):
        out["third_party_document"] = True
    return out


def finalize_doc(d: DocOut, *, source: str, adapter: str, raw_id: str, raw_sha: str, join_vals: dict | None,
                 origin: dict[str, Any] | None = None) -> dict[str, Any]:
    flags = list(d.flags)
    if d.exclude_reason and d.exclude_reason not in flags:
        flags.append(d.exclude_reason)
    src = dict(d.src)
    if join_vals is not None:
        src.update(join_vals)
    meta: dict[str, Any] = {
        "render": d.render or render_meta(adapter),
        "doc_kind": d.doc_kind,
        "raw_file_id": raw_id,
        "raw_sha256": raw_sha,
        "src": src,
        "doc_role": d.doc_role,
        "nfc": {"changed": bool(d.ctx.nfc_classes), "class": nfc_class(d.ctx.nfc_classes)},
        "triage": {"flags": flags, "exclude_reason": d.exclude_reason, "dup_group": None},
        **doc_origin_meta(d.doc_role, origin),
    }
    if d.has_amend:
        meta["amend_tags"] = d.ctx.amend_tags
    text = unicodedata.normalize("NFC", d.text)
    if text != d.text:  # 조각 이음매에서 생긴 비-NFC(있으면 렌더 결함 신호) — 고치고 센다
        d.ctx.stats["nfc_after_render"] += 1
    return {"id": d.id, "text": text, "source": source, "metadata": deep_nfc(meta)}


def body_hash(text: str, dialect: str | None = None) -> str | None:
    """dup_group 재료(계약 판 12 §17.3 ②): 방언 md-v1 문서는 첫 `# ` 제목 줄(렌더가 붙인 제목)을 뺀 본문, 방언 raw 문서(`metadata.render.dialect` = "raw" —
    첫 `# ` 줄이 원문 본문)는 전체 text 를 공백 정규화한 것의 sha256. 본문이 비면 None(묶지 않음)."""
    first, _, rest = text.partition("\n")
    body = rest if (first.startswith("# ") and dialect != "raw") else text
    norm = " ".join(body.split())
    if not norm:
        return None
    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()


def process_chunk(job: dict[str, Any]) -> dict[str, Any]:
    """레코드 청크 하나 → 정렬된 문서 청크 파일 + 집계. 워커 프로세스에서 돈다(순수: 입력 파일 → 출력 파일)."""
    adapter, source = job["adapter"], job["source"]
    render = ADAPTERS[adapter]
    kw = {} if adapter == "precedent" else {"amend_mode": job["amend_mode"], "box_threshold": BOX_THRESHOLD}
    if adapter != "precedent" and job["amend_mode"] not in ("metadata", "inline"):
        raise ValueError(f"amend_tags 값이 없다({job['amend_mode']!r}) — precheck 가 막았어야 한다")
    join = _join_map(job["corpus"], job.get("join"))
    docs: list[dict[str, Any]] = []
    agg: Counter = Counter()
    by_kind: Counter = Counter()
    chars_kind: Counter = Counter()
    excl: Counter = Counter()
    flags: Counter = Counter()
    nfc_cls: Counter = Counter()
    parse_errors: list[list[str]] = []
    join_missing = 0
    join_empty: Counter = Counter()
    records = 0
    with_output = 0
    nfc_records = 0
    source_chars = 0
    annex_fallback = 0
    amend_moved = 0
    collisions = 0
    hashes: list[str] = []
    current_ids: list[str] = []

    def records_iter() -> Iterator[tuple[Any, str, str, str]]:
        if adapter == "precedent":
            pf = pq.ParquetFile(job["path"])
            for bi, batch in enumerate(pf.iter_batches(batch_size=PARQUET_ROWS_PER_CHUNK)):
                if bi == job["batch"]:
                    for row in batch.to_pylist():
                        yield row, f"{job['raw_id']}#{row.get('판례정보일련번호')}", job["raw_id"], job["raw_sha"]
                    break
        else:
            for path, raw_id, raw_sha in job["files"]:
                yield path, raw_id, raw_id, raw_sha

    for rec, rec_name, raw_id, raw_sha in records_iter():
        records += 1
        try:
            if adapter == "precedent":
                out = render(rec)
            else:
                out = render(json.loads(Path(rec).read_bytes()), **kw)
        except Exception as e:  # noqa: BLE001 — 레코드 하나가 깨진 것은 표시할 일
            parse_errors.append([rec_name, f"{type(e).__name__}: {str(e)[:200]}"])
            continue
        jv = None
        if join is not None:
            k = join_key((out[0].src if out else {}).get(job["join"]["source_key"]))
            j = join.get(k) if k is not None else None
            if j is None:
                join_missing += 1
            jv = {}
            for f in job["join"]["fields"]:
                v = (j or {}).get(f)
                if j is not None and (v is None or (isinstance(v, str) and not v.strip())):
                    join_empty[f] += 1
                jv[f] = v if (v is not None and not (isinstance(v, str) and not v.strip())) else None
        with_output += int(bool(out))
        seen: Counter = Counter()
        rec_nfc: set[str] = set()
        for d in out:
            seen[d.id] += 1
            if seen[d.id] > 1:
                d.id = f"{d.id}:{seen[d.id]}"
                collisions += 1
            row = finalize_doc(d, source=source, adapter=adapter, raw_id=raw_id, raw_sha=raw_sha, join_vals=jv,
                               origin=job.get("doc_origin"))
            docs.append(row)
            agg.update(d.ctx.stats)
            by_kind[d.doc_kind] += 1
            chars_kind[d.doc_kind] += len(d.text)
            source_chars += d.ctx.source_chars
            rec_nfc |= d.ctx.nfc_classes
            annex_fallback += int(d.ctx.annex_table_fallback)
            amend_moved += sum(1 for t in d.ctx.amend_tags if t.get("kind") == "inline_tag")
            if d.exclude_reason:
                excl[d.exclude_reason] += 1
            h = body_hash(d.text)
            if h:
                hashes.append(h)
            if d.merge.get("current") and d.is_main:
                current_ids.append(d.merge["admrul_id"])
        if rec_nfc:
            nfc_records += 1
            nfc_cls[nfc_class(rec_nfc)] += 1
    docs.sort(key=lambda r: r["id"])
    write_jsonl_zst(Path(job["out"]), docs)
    for r in docs:
        flags.update(r["metadata"]["triage"]["flags"])
    return {
        "records": records, "parse_errors": parse_errors, "documents": len(docs),
        "by_kind": dict(by_kind), "chars_kind": dict(chars_kind), "excl": dict(excl), "flags": dict(flags),
        "nfc_records": nfc_records, "nfc_classes": dict(nfc_cls), "source_chars": source_chars,
        "annex_fallback": annex_fallback, "amend_moved": amend_moved, "collisions": collisions,
        "stats": dict(agg), "hashes": hashes, "current_ids": sorted(set(current_ids)),
        "join_missing": join_missing, "join_empty": dict(join_empty), "join_used": join is not None,
        "with_output": with_output, "without_output": records - len(parse_errors) - with_output,
    }


def text_jobs(params: RegisterParams, env: Env, raw_entries: dict[str, dict[str, Any]], parse_err: dict[str, str],
              chunk_dir: Path) -> list[tuple[str, dict[str, Any]]]:
    """(청크 이름, job) 목록 — 입력 순서 고정. 파싱 실패 파일은 뺀다(문서를 내지 않음)."""
    from .qaflow import doc_origin

    corpus = env.corpus
    files = source_set.selected_inputs(params, corpus)[1]
    by_disk = {e.get("path_on_disk", e["path"]): e["id"] for e in raw_entries.values() if e["origin"]["subtype"] == "record"}
    jobs: list[tuple[str, dict[str, Any]]] = []
    common = {"adapter": params.adapter, "source": params.source, "amend_mode": params.amend_tags,
              "corpus": str(corpus), "join": params.join_dict(), "doc_origin": doc_origin(params)}
    if params.adapter == "precedent":
        for fi, p in enumerate(files):
            rid = by_disk[p.relative_to(corpus).as_posix()]
            if rid in parse_err:
                continue
            n = pq.ParquetFile(p).metadata.num_rows
            for bi in range((n + PARQUET_ROWS_PER_CHUNK - 1) // PARQUET_ROWS_PER_CHUNK):
                name = f"f{fi:04d}_b{bi:05d}"
                jobs.append((name, {**common, "path": str(p), "batch": bi, "raw_id": rid,
                                    "raw_sha": raw_entries[rid]["sha256"],
                                    "out": str(chunk_dir / f"{name}.jsonl.zst")}))
    else:
        ok = [(str(p), by_disk[p.relative_to(corpus).as_posix()]) for p in files]
        ok = [(p, rid) for p, rid in ok if rid not in parse_err]
        for ci in range(0, len(ok), JSON_FILES_PER_CHUNK):
            name = f"c{ci // JSON_FILES_PER_CHUNK:06d}"
            sl = ok[ci:ci + JSON_FILES_PER_CHUNK]
            jobs.append((name, {**common, "files": [[p, rid, raw_entries[rid]["sha256"]] for p, rid in sl],
                                "out": str(chunk_dir / f"{name}.jsonl.zst")}))
    return jobs


def chunk_failure(label: str, name: str, job: dict[str, Any], exc: BaseException, stats: dict[str, int]) -> IngestError:
    """묶음 하나의 실패 → 이름 있는 오류(계약 판 12 §17.3 ① 표) + 상태 파일 칸 failed_chunk·chunks(·traceback)."""
    from .errors import exit_code

    err_name = chunkerr.classify(exc)
    where = chunkerr.locator(job, label, name)
    brief = chunkerr.brief(exc)
    extra: dict[str, Any] = {"failed_chunk": {**where, "error": brief}, "chunks": dict(stats)}
    if err_name == "internal_error":
        extra["traceback"] = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    loc = f"{where['file']} [{where['start']}, {where['stop']})" if where["file"] else name
    return IngestError(err_name, f"{label} 묶음 {name}({loc}) 에서 실패 — {brief}", exit_code(err_name), extra=extra)


def run_text_chunks(jobs: list[tuple[str, dict[str, Any]]], part: Partial, env: Env,
                    fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
                    sig_src: Callable[[dict[str, Any]], Any] | None = None, label: str = "text") -> list[dict[str, Any]]:
    """묶음(청크)을 돌려 영수증을 모음. 계약 판 12(§17.3 ①): 영수증은 **끝나는 순서대로** 씀(조립은 jobs 순서 — 출력 바이트 불변),
    묶음 하나가 예외로 끝나면 아직 시작하지 않은 묶음을 모두 취소하고 돌던 묶음은 끝나기를 기다려(죽이지 않음) 영수증을 쓴 뒤 이름 있는 오류로 실패."""
    fn = TimedFn(fn or process_chunk)
    receipts: dict[str, dict[str, Any]] = {}
    todo: list[tuple[str, dict[str, Any], str]] = []
    for name, job in jobs:
        sig = sig_of(sig_src(job) if sig_src else {k: v for k, v in job.items() if k not in ("out", "corpus", "lang_map")})
        r = part.done(name, sig)
        if r is not None:
            receipts[name] = r
        else:
            todo.append((name, job, sig))
    if part.resumed:
        env.log(f"  재개: 끝난 청크 {len(part.resumed)}개를 건너뜀, 남은 청크 {len(todo)}개")
    reused = len(receipts)
    done_n = 0
    started = 0
    failure: tuple[str, dict[str, Any], BaseException] | None = None

    def stats() -> dict[str, int]:
        return {"total": len(jobs), "reused": reused, "completed": done_n, "cancelled": len(todo) - started}

    def finish(name: str, job: dict[str, Any], sig: str, res: dict[str, Any]) -> None:
        nonlocal done_n, failure
        try:
            receipts[name] = part.complete(name, sig, res, [f"{name}.jsonl.zst"])
        except OSError as e:   # 영수증을 못 씀 — 쓰기 오류
            failure = failure or (name, job, e)
            return
        done_n += 1
        if done_n % 20 == 0 or done_n == len(todo):
            env.log(f"  {label} 청크 {done_n}/{len(todo)}")
        if env.stop_after_chunks is not None and done_n >= env.stop_after_chunks:
            raise SystemExit(f"[시험] {label} 청크 {done_n}개 뒤 일부러 멈춤")

    if env.workers > 1 and len(todo) > 1:
        with ProcessPoolExecutor(max_workers=env.workers) as ex:
            pending: dict[Any, tuple[int, str, dict[str, Any], str]] = {}
            it = enumerate(todo)
            while True:
                while failure is None and len(pending) < env.workers:   # 돌고 있는 것이 워커 수를 넘지 않게만 내보냄 — 실패 때 「시작 안 한 묶음」이 분명
                    nxt = next(it, None)
                    if nxt is None:
                        break
                    pending[ex.submit(fn, nxt[1][1])] = (nxt[0], *nxt[1])
                    started += 1
                if not pending:
                    break
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for fut in sorted(done, key=lambda f: pending[f][0]):   # 같이 끝난 것은 todo 순
                    _i, name, job, sig = pending.pop(fut)
                    try:
                        res = fut.result()
                    except Exception as e:  # noqa: BLE001 — RowError 가 아닌 예외 = 묶음 실패
                        failure = failure or (name, job, e)
                        continue
                    finish(name, job, sig, res)
    else:
        for name, job, sig in todo:
            started += 1
            try:
                res = fn(job)
            except Exception as e:  # noqa: BLE001
                failure = (name, job, e)
                break
            finish(name, job, sig, res)
            if failure is not None:
                break
    if failure is not None:
        raise chunk_failure(label, failure[0], failure[1], failure[2], stats())
    return [receipts[name] for name, _ in jobs]


def merged_docs(jobs: list[tuple[str, dict[str, Any]]], receipts: list[dict[str, Any]], adapter: str,
                attached: set[str] | None = None) -> tuple[Iterator[dict[str, Any]], dict[str, Any]]:
    """청크들을 id 순으로 병합하며 전역 판정을 단다: dup_group · superseded_version · body_in_attachment.

    body_in_attachment 의 판정자는 raw_files 의 attached_to(첨부가 실제로 등록된 규칙의 main id) — 본문이 빈 문서의
    레코드 main id 가 거기 있으면 empty_body 를 body_in_attachment 로 올린다(postcheck triage_recheck 와 같은 자료).
    exclude_reason·flags 의 수는 여기서 최종값으로 다시 센다(워커의 수는 이 판정 전 값)."""
    attached = attached or set()
    hcount: Counter = Counter(h for r in receipts for h in r["hashes"])
    current = {x for r in receipts for x in r["current_ids"]}
    st: Counter = Counter()
    excl_final: Counter = Counter()
    flags_final: Counter = Counter()
    st_extra: dict[str, Counter] = {"excl": excl_final, "flags": flags_final}

    def gen() -> Iterator[dict[str, Any]]:
        its = [read_jsonl_zst(Path(job["out"])) for _, job in jobs]
        last = None
        for doc in heapq.merge(*its, key=lambda r: r["id"]):
            if doc["id"] == last:
                raise IngestError("postcheck_failed", f"문서 id 가 겹친다(서로 다른 원천 레코드): {doc['id']}")
            last = doc["id"]
            tri = doc["metadata"]["triage"]
            if tri["exclude_reason"] in ("empty_body", "body_in_attachment") and adapter == "admrul":
                main_id = ":".join(doc["id"].split(":")[:2])
                final = "body_in_attachment" if main_id in attached else "empty_body"
                if final != tri["exclude_reason"]:
                    st["exclude_resolved_by_raw"] += 1
                tri["exclude_reason"] = final
                tri["flags"] = [f for f in tri["flags"] if f not in ("empty_body", "body_in_attachment")] + [final]
            h = body_hash(doc["text"], ((doc.get("metadata") or {}).get("render") or {}).get("dialect"))
            if h and hcount[h] >= 2:
                tri["dup_group"] = h
                st["dup_documents"] += 1
            if adapter == "admrul":
                src = doc["metadata"]["src"]
                rid = str(src.get("행정규칙ID") or "").strip()
                if str(src.get("현행여부") or "").strip() != "Y" and rid in current:
                    tri["flags"].append("superseded_version")
                    st["superseded"] += 1
            if tri["exclude_reason"]:
                excl_final[tri["exclude_reason"]] += 1
            flags_final.update(tri["flags"])
            yield doc

    st["dup_groups"] = sum(1 for v in hcount.values() if v >= 2)
    st_all: dict[str, Any] = {"counts": st, **st_extra}
    return gen(), st_all


# ── 산출물 쓰기 ──────────────────────────────────────────────────────────
def write_resolved(dir_: Path, params: RegisterParams, role: str, env: Env, parents: list[dict[str, str]]) -> None:
    """resolved_config.yaml — vendored manifest 의 write_resolved_config(규칙 판 6): 고정 머리 세 줄 + 닫힌 본문 키.
    머리·본문 모두 실행 전에 정해지는 값의 함수라 derivation 의 resolved_config_sha256 과 바이트가 같다(같은 parents 로)."""
    M.write_resolved_config(dir_, body=resolved_body(params, role, env.source_review, parents, env.inventory))


def write_context(dir_: Path, params: RegisterParams, env: Env, final_dir: Path) -> None:
    """logs/run_context.json — 실행 문맥(content_id·derivation_key 밖, write-once). 단독 postcheck 가 paths 를 읽는다."""
    ignored = {k: v for k, v in params.model_dump(mode="json").items() if k in CACHE_IGNORE}
    re_run = (f"uv run --offline python -m pmodel_ingest register --params {final_dir / M.RESOLVED_CONFIG_NAME} "
              f"--corpus-dir {env.corpus} --out {env.out}")
    M.write_run_context(dir_, argv=env.argv, recipe=env.recipe, origin=env.origin,
                        # paths.*.path 는 절대경로(규칙 판 5 가 검사) — Env 를 직접 지은 호출자(시험)도 상대경로를 줄 수 있어 resolve
                        paths=env.paths or {"corpus_dir": {"path": str(Path(env.corpus).resolve()), "origin": "인자"},
                                            "output_dir": {"path": str(Path(env.out).resolve()), "origin": "인자"}},
                        re_run=re_run, params_ignored=ignored)


def final_dir_of(env: Env, name: str, content_dir: Path) -> Path:
    """commit 이 옮길 최종 자리(내용 해시로 미리 계산 — logs/·measures 는 content_id 밖이라 순서와 무관)."""
    return M.artifact_dir_for(env.out, TOOL, name, M.content_id(content_dir))


def write_meaning(dir_: Path) -> None:
    """logs/measures_meaning.json — tool.toml [measures] 줄 주석의 기계적 사본(§2.6). 산출물 쪽과 무관하게 같은 내용."""
    write_json(dir_ / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)


def manifest_fields(params: RegisterParams, *, name: str, type_: str, key: str, parents: list[dict[str, str]],
                    resumed: list[str], provenance: str = "human") -> dict[str, Any]:
    rights = params.rights.model_dump()
    return {
        "contract_version": CONTRACT_VERSION,
        "resumed_from": ("sha256:" + hashlib.sha256("\n".join(sorted(resumed)).encode()).hexdigest()) if resumed else None,
        "derivation_key": key,
        "name": name,
        "type": type_,
        "provenance_class": provenance,   # 판 7: raw = human, text·qa = record_origin 유도(§12.2)
        "parents": parents,
        "producer": {"tool": TOOL, "tool_version": __version__, "engine": ENGINE,
                     "engine_versions": engine_versions(), "image_digest": None, "git_sha": git_sha()},
        "params_hash": M.params_hash(params.hashed()),
        "resolved_config": M.RESOLVED_CONFIG_NAME,
        "tokenizer_line": None,
        "chat_line": None,
        "rights": {a: rights[a] for a in M.RIGHT_ACTIONS},
        "measures": M.MEASURES_NAME,
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@dataclass
class Result:
    raw_dir: Path | None = None
    text_dir: Path | None = None
    qa_dir: Path | None = None
    cached: dict[str, bool] = field(default_factory=dict)   # 역할 → 재사용(true)·새로 만듦(false) — 내는 역할마다 언제나
    how: dict[str, str] = field(default_factory=dict)       # 역할 → keyindex.lookup 의 이유(사람 말 그대로)
    failures: list[str] = field(default_factory=list)


QA_ADAPTERS = ("p115", "mrc016", "news_mrc", "mrc_paragraphs", "aihub_criminal", "aihub_admin", "p019", "trustbench")   # QA 어댑터(text·qa 단계는 qaflow)


def _reuse(env: Env, kind: str, role: str, name: str, key: str, res: Result) -> Path | None:
    """같은 키의 완성본 — 재사용 전 내용을 manifest 와 다시 대조(precheck 뒤 바뀌었을 수 있음, §2.4 ⑧).
    찾은·못 찾은 이유(keyindex.lookup 의 사람 말)를 res.how 에, 재사용 여부를 res.cached 에 적는다."""
    hit, how = lookup_key(env.out, name, key)
    pre = env.precheck_how.get(role)
    if pre is not None and pre[0] == (hit is not None):
        # precheck 의 조회가 「이유」의 정본 — 그 조회가 훑기로 찾으면 포인터를 다시 적으므로 지금 조회는 FOUND_INDEX 가 됨
        how = pre[1]
    res.how[role] = how
    res.cached[role] = hit is not None
    if hit is None:
        env.log(f"{kind}: {how}")
        return None
    bad = M.verify_dir(hit)
    if bad:
        raise IngestError("artifact_check_failed", f"{kind}: 재사용하려던 완성본 {hit} 이 manifest 와 다르다(실행 중 재대조)",
                          1, bad[:10])
    if role == "raw":
        changed = raw_stat_changes(hit, env.corpus)
        if changed:   # §12.6 재사용 직전 대조 — 키(경로·크기 digest)를 지난 뒤 바뀐 원천: 재사용하지 않고 다시 만듦
            res.cached[role] = False
            res.how[role] = f"원천이 바뀜(파일 {changed}개 — 크기·목록) — 새로 만듦"
            env.log(f"{kind}: {res.how[role]}")
            return None
    env.log(f"{kind}: 같은 derivation_key 의 완성본을 재사용 — {how} → {hit}")
    remember_key(env.out, key, hit, env)
    return hit


def raw_stat_changes(raw_dir: Path, corpus: Path) -> int:
    """raw 완성본의 텍스트 원천 파일 행마다 디스크 파일이 있고 크기가 같은지(stat 만 — 바이트는 postcheck 몫). 다른 행 수."""
    from .shards import iter_shards

    n = 0
    for e in iter_shards(raw_dir / "index"):
        if e["origin"]["subtype"] != "record":
            continue
        p = corpus / e.get("path_on_disk", e["path"])
        try:
            if p.stat().st_size != e["size"]:
                n += 1
        except OSError:
            n += 1
    return n


BY_KEY_NAME = "by_key.jsonl"
_ROLE_OF_TYPE = {"raw_files": "raw", "text_jsonl": "text", "qa_jsonl": "qa"}


def by_key_path(out: Path, source: str, run_dir: Path | None = None) -> Path:
    """run 디렉터리의 덧붙이기 전용 키 기록 — spine 실행이면 그 run 디렉터리, shim 이면 <out>/_runs/register/<원천>(판 17, ingest.md §22.3)."""
    return (run_dir if run_dir is not None else out / "_runs" / "register" / source) / BY_KEY_NAME


def append_by_key(path: Path, key: str, role: str, content_id: str, sample: bool) -> None:
    """한 줄 {derivation_key, role, content_id, sample, ts} 를 덧붙임. 산출물을 새로 썼든 이미 있는 것으로 수렴했든 commit 뒤에 부른다.
    manifest 는 불변이라(같은 내용이면 옛 manifest 의 키가 남음) 지금 도구가 다시 센 키가 그 content_id 를 가리키는지는 이 기록이 증거 — 승인 대조 ⓓ 가 읽음."""
    line = json.dumps({"derivation_key": key, "role": role, "content_id": content_id, "sample": sample,
                       "ts": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}, ensure_ascii=False)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass  # output 에 쓸 수 없는 경우 — 산출물 쓰기에서 이미 이름 있는 오류로 멈췄을 것


def read_by_key(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        for ln in path.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
    except OSError:
        pass
    return out


def _commit(w: Any, mf: dict[str, Any], env: Env, key: str, source: str = "", sample: bool = False) -> Path:
    d = w.commit(mf)
    remember_key(env.out, key, d, env)
    try:
        cid = str((M.read_manifest(d) or {}).get("content_id", ""))
    except M.ManifestError:
        cid = ""
    if cid and source:
        append_by_key(by_key_path(env.out, source, env.run_dir), key, _ROLE_OF_TYPE.get(str(mf.get("type")), str(mf.get("type"))), cid, sample)
    return d


def run(params: RegisterParams, env: Env) -> Result:
    """precheck 는 호출자(cli)가 먼저 돌린다. raw → (text) → (qa) 를 만들고 각각 postcheck 를 통과해야 commit.
    어느 산출물을 내는지는 어댑터가 정적으로 정한다(tool.toml [adapters].produces_text·produces_qa, 계약 판 5)."""
    from . import checks  # 순환 import 회피
    from .params import OFFLINE_ENV

    os.environ.update(OFFLINE_ENV)  # env.offline — 워커 프로세스까지 오프라인으로
    t0 = time.time()
    m0 = time.monotonic()   # 판 15(§21.4): 단계 시작(raw)
    res = Result()
    if env.inventory is None:
        env.inventory = source_set.inventory(params, env.corpus)
    raw_key = derivation(params, [], "raw", env.source_review, env.inventory)
    partial_root = env.out / "_partial"
    keys_to_clean = [raw_key]

    # ── raw_files ──
    cached_raw = _reuse(env, "raw_files", "raw", env.raw_name, raw_key, res)
    if cached_raw is not None:
        res.raw_dir = cached_raw
    else:
        part = Partial(partial_root / raw_key.split(":")[1], "raw")
        entries, facts, parse_err = build_raw_entries(params, env, part)
        for e in entries:
            e["triage"]["flags"] = sorted(dict.fromkeys(e["triage"]["flags"]))
        dup_groups = rawfiles.mark_dup_groups(entries)
        entries.sort(key=lambda e: e["id"])
        meas = raw_measures(entries, facts, dup_groups, params=params)
        meas.update(records_measures(facts["records"], params))
        meas["ingest.json_repairs"] = facts["json_repairs"]   # 판 13(both): bench_items 만 값, 그 밖은 null
        meas["ingest.records_declared_excluded"] = ledger.declared_measure(params.record_exclusions, [], params.record_filters)   # 판 15(both): raw 는 0 값 dict, 목록이 비면 null
        meas["ingest.ledger"] = ledger.build(
            ledger.file_fields(located=facts["files_located"], registered=facts["input_files"], junk=record_junk(entries)),
            meas, record_stubs(entries), emitted=None, units={})
        w = M.ArtifactWriter(env.out, tool=TOOL, name=env.raw_name)
        write_sharded(w.path / "index", entries, ROWS_PER_SHARD)
        write_resolved(w.path, params, "raw", env, [])
        write_json(w.path / "logs" / "raw_facts.json",
                   {"closure": facts.get("attach"), "parse_errors": parse_err,
                    "input_files": facts["input_files"], "records": facts["records"]})
        wall_raw = time.time() - t0   # 외삽에는 반올림 전 값(measure 에 적는 값만 0.1초 단위)
        wall = round(wall_raw, 1)
        rss = ledger.peak_rss_mb()
        raw_meas_full = {**{k: None for k in checks.MEASURE_NAMES}, **meas,
                         "ingest.input_files": facts["input_files"], "ingest.input_bytes": facts["input_bytes"],
                         "ingest.sample": facts["sample"], "ingest.peak_rss_mb": rss,
                         "ingest.extrapolated_full": ledger.extrapolate(
                             facts["sample"], wall_raw, stage="raw",
                             fixed_seconds=stage_fixed_seconds(facts["t_firsts"], m0, wall_raw, int(facts["records"]["read"]))),
                         "ingest.wall_seconds": wall}  # 그 산출물을 만든 단계(raw)의 시간
        write_json(w.path / M.MEASURES_NAME, dict(sorted(raw_meas_full.items())))
        write_meaning(w.path)
        write_context(w.path, params, env, final_dir_of(env, env.raw_name, w.path))
        mf = manifest_fields(params, name=env.raw_name, type_="raw_files", key=raw_key, parents=[], resumed=part.resumed)
        t_pc = time.time()
        problems = checks.postcheck_raw(w.path, params=params, corpus=env.corpus, expected_params_hash=mf["params_hash"],
                                        facts=facts, expected_provenance=mf["provenance_class"])
        env.timings["raw_postcheck_seconds"] = time.time() - t_pc
        if problems:
            res.failures += [f"raw_files: {p}" for p in problems]
            raise IngestError("postcheck_failed", "raw_files postcheck 실패 — manifest 를 쓰지 않았다", 1, res.failures)
        res.raw_dir = _commit(w, mf, env, raw_key, params.source, bool(params.sample))
        env.log(f"raw_files 확정 → {res.raw_dir}")
        env.timings["raw_seconds"] = time.time() - t0

    raw_manifest = M.read_manifest(res.raw_dir) or {}
    raw_cid = raw_manifest["content_id"]
    from .shards import iter_shards

    raw_entries_cache: dict[str, dict[str, Any]] | None = None

    def raw_entries() -> dict[str, dict[str, Any]]:
        nonlocal raw_entries_cache
        if raw_entries_cache is None:
            raw_entries_cache = {e["id"]: e for e in iter_shards(res.raw_dir / "index")}
        return raw_entries_cache

    raw_meas = json.loads((res.raw_dir / M.MEASURES_NAME).read_text(encoding="utf-8"))

    # ── text_jsonl(produces_text 어댑터만) ──
    text_cid = None
    if params.adapter in PRODUCES_TEXT:
        parents = [{"role": "raw", "content_id": raw_cid}]
        text_key = derivation(params, parents, "text", env.source_review, env.inventory)
        keys_to_clean.append(text_key)
        hit = _reuse(env, "text_jsonl", "text", env.text_name, text_key, res)
        if hit is not None:
            res.text_dir = hit
        else:
            res.text_dir = _text_stage(params, env, raw_entries(), raw_meas, parents, text_key, partial_root, res)
        text_cid = (M.read_manifest(res.text_dir) or {})["content_id"]

    # ── qa_jsonl(produces_qa 어댑터만) ──
    if params.adapter in PRODUCES_QA:
        if not env.qa_name:
            raise IngestError("param_invalid", "이 어댑터는 qa_jsonl 을 내는데 qa 산출물 이름이 없다 — 레시피 run 의 outputs 에 qa 를 적는다", 2)
        parents = [{"role": "raw", "content_id": raw_cid}] + ([{"role": "text", "content_id": text_cid}] if text_cid else [])
        qa_key = derivation(params, parents, "qa", env.source_review, env.inventory)
        keys_to_clean.append(qa_key)
        hit = _reuse(env, "qa_jsonl", "qa", env.qa_name, qa_key, res)
        if hit is not None:
            res.qa_dir = hit
        else:
            res.qa_dir = _qa_stage(params, env, raw_entries(), raw_meas, parents, qa_key, partial_root, res)
    for k in keys_to_clean:
        shutil.rmtree(partial_root / k.split(":")[1], ignore_errors=True)
    return res


def _excluded_record_files(raw_entries: dict[str, dict[str, Any]]) -> dict[str, str]:
    """문서를 내지 않는 레코드 파일: 빈 응답 스텁·파싱 실패·연혁 판·범위 밖 제외(raw 행에서 판정이 끝남, §3)."""
    return {e["id"]: "no_document" for e in raw_entries.values() if e["origin"]["subtype"] == "record"
            and ({"parse_error", "response_stub"} & set(e["triage"]["flags"]) or e["triage"]["exclude_reason"])}


def _text_stage(params: RegisterParams, env: Env, raw_entries: dict[str, dict[str, Any]], raw_meas: dict[str, Any],
                parents: list[dict[str, str]], text_key: str, partial_root: Path, res: Result) -> Path:
    from . import checks, qaflow

    t1 = time.time()
    m1 = time.monotonic()
    parse_err = _excluded_record_files(raw_entries)
    part = Partial(partial_root / text_key.split(":")[1], "text")
    if params.adapter in hfdata.HF_ADAPTERS:   # 계약 판 9 — (파일, 레코드 구간) 청크
        files = hfflow.plan(params, env.corpus, raw_entries)
        registry = hfflow.id_registry(params, files, workers=env.workers)
        if params.adapter == jsonrec.ADAPTER:
            env.log(f"  재배열 판 중복 {registry['stats']['duplicate_records']}건, 겹친 id {sum(len(v) for v in registry['dups'].values())}건")
        jobs = hfflow.jobs_for("text", params, files, part.dir, registry)
        receipts = run_text_chunks(jobs, part, env, fn=hfflow.process_hf_chunk)
    elif params.adapter in QA_ADAPTERS:
        plan = qaflow.plan_files(params, env.corpus, raw_entries)
        reg = (qaflow.mrc016_registry(params.source, plan, env.workers, params.adapter, (params.sample or {}).get("rows_per_file"),
                                      bool(params.drop_duplicate_records))
               if params.adapter in MRC_ADAPTERS else None)
        jobs = qaflow.jobs_for("text", params, plan, part.dir, reg)
        receipts = run_text_chunks(jobs, part, env, fn=qaflow.process_qa_chunk, sig_src=qaflow.job_sig)
    else:
        jobs = text_jobs(params, env, raw_entries, parse_err, part.dir)
        receipts = run_text_chunks(jobs, part, env)
    n_docs = sum(int(r.get("documents", 0)) for r in receipts)
    readable = int(raw_meas.get("ingest.records_read") or 0) - int(raw_meas.get("ingest.records_parse_error") or 0) \
        - sum(1 for e in raw_entries.values() if e["triage"]["exclude_reason"] == "response_stub")
    # v1 사고 「산출 0 소스」 — 빈 산출을 확정하지 않는다. QA 어댑터는 문서가 0 이어도 빈 산출물(§2.2) — 읽힌 레코드가 하나도 없을 때만 멈춤.
    # 판 7: 등록만(register_only = true 또는 모든 파일이 register_only_subsets)이면 빈 산출물이 정상(§12.8 ③ 정적 역할 집합)
    reg_only = int(raw_meas.get("ingest.records_register_only_excluded") or 0)
    all_reg_only = params.register_only or (reg_only > 0 and readable - reg_only <= 0)
    if n_docs == 0 and not all_reg_only and (params.adapter not in PRODUCES_QA or readable <= 0):
        n_rec = sum(int(r.get("records", 0)) for r in receipts)
        raise IngestError("no_documents", f"문서를 하나도 내지 못했다(읽은 레코드 {n_rec}, 파싱 실패 "
                          f"{sum(len(r['parse_errors']) for r in receipts) + len(parse_err)})", 1)
    attached = {a for e in raw_entries.values() for a in e.get("attached_to", [])}
    docs_iter, mst = merged_docs(jobs, receipts, params.adapter, attached)
    prov_units: list[dict[str, Any]] = []

    def tap(it: Iterator[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        seen: set[str] = set()   # provenance 재료(제외되지 않은 문서의 생성 출처) — 문서를 메모리에 모으지 않고 값만
        for d in it:
            if d["metadata"]["triage"]["exclude_reason"] is None:
                seen.add(d["metadata"].get("origin_method") or "human")
            yield d
        prov_units.extend({"metadata": {"origin_method": v, "triage": {"exclude_reason": None}}} for v in sorted(seen))

    w = M.ArtifactWriter(env.out, tool=TOOL, name=env.text_name)
    write_sharded(w.path / "documents", tap(docs_iter), DOCS_PER_SHARD, allow_empty=True)
    wall_text = time.time() - t1   # 외삽에는 반올림 전 값
    meas = text_measures(receipts, mst, raw_entries, raw_meas, wall_text, params)
    declared_ids = [i for r in receipts for i in r.get("declared_ids", [])]   # 판 15
    meas["ingest.records_declared_excluded"] = ledger.declared_measure(params.record_exclusions, declared_ids, params.record_filters,
                                                                       {k: v for r in receipts for k, v in (r.get("filtered") or {}).items()})
    meas["ingest.ledger"] = ledger.build(
        {k: raw_meas["ingest.ledger"][k] for k in ledger.FILE_FIELDS}, meas, record_stubs(raw_entries.values()),
        emitted=sum(int(r.get("with_output", 0)) for r in receipts), units={"documents": meas["ingest.documents"]},
        duplicates=sum(int(r.get("dup_records", 0)) for r in receipts), declared=len(declared_ids))
    rss = ledger.peak_rss_mb()
    meas.update({"ingest.sample": raw_meas.get("ingest.sample"), "ingest.peak_rss_mb": rss,
                 "ingest.extrapolated_full": ledger.extrapolate(
                     raw_meas.get("ingest.sample"), wall_text, stage="text",
                     fixed_seconds=stage_fixed_seconds([r.get("t_first") for r in receipts], m1, wall_text, int(raw_meas.get("ingest.records_read") or 0)),
                     parse_fraction=ledger.parse_fraction(receipts))})
    meas = {k: meas[k] for k in sorted(meas)}
    prov = ledger.derive_provenance(prov_units, default=params.origin_method, qa=False)
    write_resolved(w.path, params, "text", env, parents)
    write_json(w.path / M.MEASURES_NAME, meas)
    write_meaning(w.path)
    stats: Counter = Counter()
    for r in receipts:
        stats.update(r["stats"])
    write_json(w.path / "logs" / "render_stats.json",
               {"meaning": "어댑터가 센 렌더 세부(측정값 이름 목록 밖). 문서·문자열 단위 계수",
                "stats": dict(sorted(stats.items())),
                "parse_errors": [pe for r in receipts for pe in r["parse_errors"]],
                "join_missing": sum(r.get("join_missing", 0) for r in receipts),
                "superseded_version": mst["counts"].get("superseded", 0)})
    write_context(w.path, params, env, final_dir_of(env, env.text_name, w.path))
    mf = manifest_fields(params, name=env.text_name, type_="text_jsonl", key=text_key, parents=parents,
                         resumed=part.resumed, provenance=prov)
    t_pc = time.time()
    problems = checks.postcheck_text(w.path, params=params, corpus=env.corpus, raw_dir=res.raw_dir,
                                     expected_params_hash=mf["params_hash"], expected_provenance=prov)
    env.timings["text_postcheck_seconds"] = time.time() - t_pc
    if problems:
        res.failures += [f"text_jsonl: {p}" for p in problems]
        raise IngestError("postcheck_failed", "text_jsonl postcheck 실패 — manifest 를 쓰지 않았다", 1, res.failures)
    d = _commit(w, mf, env, text_key, params.source, bool(params.sample))
    env.timings["text_seconds"] = time.time() - t1
    env.log(f"text_jsonl 확정 → {d}")
    return d


def _qa_stage(params: RegisterParams, env: Env, raw_entries: dict[str, dict[str, Any]], raw_meas: dict[str, Any],
              parents: list[dict[str, str]], qa_key: str, partial_root: Path, res: Result) -> Path:
    from . import checks, qaflow

    t2 = time.time()
    m2 = time.monotonic()
    part = Partial(partial_root / qa_key.split(":")[1], "qa")
    li_idx: dict[bytes, Any] | None = None
    li_stats: dict[str, int] = {}
    if params.language_index is not None:   # 판 11(§16.4): 언어 색인은 청크 전에 지음 — 표본 크기와 무관한 고정 몫(외삽 fixed_seconds)
        li_idx, li_stats, li_probs = source_set.read_language_index(params, env.corpus)
        if li_probs:   # precheck 뒤 원천이 바뀜
            raise IngestError(li_probs[0][0], "; ".join(m for _n, m in li_probs), 2)
    if params.adapter in hfdata.HF_ADAPTERS:   # 계약 판 9
        qa_plan = hfflow.plan(params, env.corpus, raw_entries)
        qa_reg = (hfflow.id_registry(params, qa_plan, workers=env.workers)
                  if params.adapter in jsonqa.ADAPTERS else None)   # 판 16: 문서 id 의 주인·변형(text 단계와 같은 등록부)
        jobs = hfflow.jobs_for("qa", params, qa_plan, part.dir, qa_reg, li_idx)
        receipts = run_text_chunks(jobs, part, env, fn=hfflow.process_hf_chunk, label="qa")
    else:
        plan = qaflow.plan_files(params, env.corpus, raw_entries)
        reg = (qaflow.mrc016_registry(params.source, plan, env.workers, params.adapter, (params.sample or {}).get("rows_per_file"),
                                      bool(params.drop_duplicate_records))
               if params.adapter in MRC_ADAPTERS else None)
        jobs = qaflow.jobs_for("qa", params, plan, part.dir, reg)
        receipts = run_text_chunks(jobs, part, env, fn=qaflow.process_qa_chunk, sig_src=qaflow.job_sig, label="qa")
    recs, mst = qaflow.merge_qa(jobs)
    w = M.ArtifactWriter(env.out, tool=TOOL, name=env.qa_name)
    write_sharded(w.path / "records", recs, DOCS_PER_SHARD, allow_empty=True)
    meas: dict[str, Any] = {k: None for k in MEASURE_NAMES_()}
    meas.update(records_measures_from(raw_meas, sum(len(r["parse_errors"]) for r in receipts),
                                      sum(int(r.get("language_excluded", 0)) for r in receipts)
                                      if params.languages_allowed is not None else None))
    meas.update(qaflow.qa_measures(recs, receipts, mst, params.adapter))
    declared_ids = [i for r in receipts for i in r.get("declared_ids", [])]   # 판 15
    meas["ingest.records_declared_excluded"] = ledger.declared_measure(params.record_exclusions, declared_ids, params.record_filters,
                                                                       {k: v for r in receipts for k, v in (r.get("filtered") or {}).items()})
    if params.adapter == benchitems.ADAPTER:   # 판 13(qa_side): 문항을 읽은 파일의 모양별 파일 수·레코드 수
        meas["ingest.qa_file_shapes"] = benchitems.shapes_measure(qa_plan)
    if params.language_index is not None:   # 판 11: 색인 셈 + 대상 하위 레코드의 판정 합(청크 receipt 합)
        meas["ingest.qa_language_index"] = {**li_stats, **{
            k2: sum(int((r.get("lang_index") or {}).get(k1, 0)) for r in receipts)
            for k1, k2 in zip(hfflow.LANG_INDEX_COUNTS, ("records_judged", "matched_one", "matched_multi", "unmatched", "emitted"), strict=True)}}
    if params.language_script_subsets:   # 판 12(§17.5): 글자 판정 셈(청크 receipt 합) — 비면 null
        meas["ingest.qa_language_script"] = {
            k2: sum(int((r.get("lang_script") or {}).get(k1, 0)) for r in receipts)
            for k1, k2 in zip(hfflow.LANG_SCRIPT_COUNTS, ("records_judged", "no_letters", "below_ratio", "emitted"), strict=True)}
    wall_qa = time.time() - t2   # 외삽에는 반올림 전 값
    meas["ingest.wall_seconds"] = round(wall_qa, 1)
    meas["ingest.ledger"] = ledger.build(
        {k: raw_meas["ingest.ledger"][k] for k in ledger.FILE_FIELDS}, meas, record_stubs(raw_entries.values()),
        emitted=sum(int(r.get("with_output", 0)) for r in receipts), units={"qa_records": len(recs)},
        duplicates=sum(int(r.get("dup_records", 0)) for r in receipts), declared=len(declared_ids))
    rss = ledger.peak_rss_mb()
    meas.update({"ingest.sample": raw_meas.get("ingest.sample"), "ingest.peak_rss_mb": rss,
                 "ingest.extrapolated_full": ledger.extrapolate(
                     raw_meas.get("ingest.sample"), wall_qa, stage="qa",
                     fixed_seconds=stage_fixed_seconds([r.get("t_first") for r in receipts], m2, wall_qa, int(raw_meas.get("ingest.records_read") or 0)),
                     parse_fraction=ledger.parse_fraction(receipts))})
    prov = ledger.derive_provenance(recs, default=params.origin_method, qa=True)
    write_resolved(w.path, params, "qa", env, parents)
    write_json(w.path / M.MEASURES_NAME, dict(sorted(meas.items())))
    write_meaning(w.path)
    write_json(w.path / "logs" / "qa_stats.json",
               {"meaning": "QA 단계의 세부(측정값 이름 목록 밖) — 읽지 못한 레코드 목록",
                "parse_errors": [pe for r in receipts for pe in r["parse_errors"]]})
    write_context(w.path, params, env, final_dir_of(env, env.qa_name, w.path))
    mf = manifest_fields(params, name=env.qa_name, type_="qa_jsonl", key=qa_key, parents=parents, resumed=part.resumed,
                         provenance=prov)
    text_dir = res.text_dir if any(p["role"] == "text" for p in parents) else None
    t_pc = time.time()
    problems = checks.postcheck_qa(w.path, params=params, corpus=env.corpus, raw_dir=res.raw_dir, text_dir=text_dir,
                                   expected_params_hash=mf["params_hash"], expected_provenance=prov)
    env.timings["qa_postcheck_seconds"] = time.time() - t_pc
    if problems:
        res.failures += [f"qa_jsonl: {p}" for p in problems]
        raise IngestError("postcheck_failed", "qa_jsonl postcheck 실패 — manifest 를 쓰지 않았다", 1, res.failures)
    d = _commit(w, mf, env, qa_key, params.source, bool(params.sample))
    env.timings["qa_seconds"] = time.time() - t2
    env.log(f"qa_jsonl 확정 → {d}")
    return d


def MEASURE_NAMES_() -> tuple[str, ...]:  # noqa: N802 — checks 와의 순환 import 회피용 지연 조회
    from .checks import MEASURE_NAMES

    return MEASURE_NAMES


def records_measures_from(raw_meas: dict[str, Any], stage_errors: int, language: int | None = None) -> dict[str, Any]:
    """text·qa 산출물의 레코드 수지(both) — raw 단계의 판정 + 그 단계에서 렌더·파싱하다 읽지 못한 레코드.
    language = 그 단계가 언어 허용 목록 밖이라 등록만 한 레코드 수(판 10 — languages_allowed = null 이면 None)."""
    perr = raw_meas.get("ingest.records_parse_error")
    return {
        "ingest.records_read": raw_meas.get("ingest.records_read"),
        "ingest.records_parse_error": (perr or 0) + stage_errors,
        "ingest.records_history_excluded": raw_meas.get("ingest.records_history_excluded"),
        "ingest.records_out_of_scope_excluded": raw_meas.get("ingest.records_out_of_scope_excluded"),
        "ingest.records_register_only_excluded": raw_meas.get("ingest.records_register_only_excluded"),
        "ingest.records_language_register_only": language,
        "ingest.json_repairs": raw_meas.get("ingest.json_repairs"),   # 판 13(both): raw 단계 값 그대로(text·qa 가 같은 읽기를 다시 하지 않음)
    }


TEXT_MEASURES = (
    "ingest.documents", "ingest.documents_by_kind", "ingest.documents_by_role", "ingest.embedded_context_occurrences",
    "ingest.embedded_contexts_without_items",
    "ingest.source_text_chars", "ingest.text_chars", "ingest.text_chars_by_kind", "ingest.nfc_changed_records",
    "ingest.nfc_changed_by_class", "ingest.triage_flag_counts", "ingest.exclude_reason_counts", "ingest.dup_groups",
    "ingest.dup_documents", "ingest.render_heading_fallback", "ingest.render_box_table_fallback",
    "ingest.render_items_unsplit", "ingest.render_amend_tags_moved", "ingest.doc_id_collisions_resolved",
    "ingest.render_escaped_lines", "ingest.dialect_foreign_syntax", "ingest.join_unmatched",
    "ingest.join_empty_values", "ingest.cdata_markers_removed", "ingest.html_entities_unescaped",
    "ingest.unrendered_source_chars", "ingest.render_table_fallback_by_reason", "ingest.render_empty_headings_dropped",
    "ingest.render_html_table_flattened",
)


def text_measures(receipts: list[dict[str, Any]], mst: dict[str, Any], raw_entries: dict[str, dict[str, Any]],
                  raw_meas: dict[str, Any], wall: float, params: RegisterParams) -> dict[str, Any]:
    """text_jsonl 의 measures.json — tool.toml [measures].names 와 **같은** 키 집합. raw 쪽 값은 같은 실행의 raw_files 값."""
    def total(key: str) -> int:
        return sum(int(r.get(key, 0)) for r in receipts)

    def merged(key: str) -> dict[str, int]:
        c: Counter = Counter()
        for r in receipts:
            c.update(r.get(key) or {})
        return dict(sorted(c.items()))

    stats: Counter = Counter()
    for r in receipts:
        stats.update(r["stats"])
    cnt = mst["counts"]
    row_errors = sum(len(r["parse_errors"]) for r in receipts)
    from .checks import MEASURE_NAMES

    out: dict[str, Any] = {k: None for k in MEASURE_NAMES}  # raw 쪽 measure 는 null(그쪽 measures.json 에)
    has_join = any("join_missing" in r and r.get("join_used") for r in receipts)
    out.update({
        # 레코드 수지(both)는 raw 단계의 판정 + 이 단계에서 렌더하다 읽지 못한 레코드(판례 행·QA 원천 레코드)
        **records_measures_from(raw_meas, row_errors, total("language_excluded") if params.languages_allowed is not None else None),
        "ingest.documents": total("documents"),
        "ingest.documents_by_kind": merged("by_kind"),
        "ingest.documents_by_role": {"corpus": 0, "qa_context": 0, **(merged("roles") if any("roles" in r for r in receipts)
                                                                      else {"corpus": total("documents")})},
        "ingest.embedded_context_occurrences": total("embedded"),
        # 계약 판 6: 문항이 없어 지문 문서를 내지 않은 QA 레코드 안 지문 단위(출현 단위) — QA 지문이 없는 어댑터는 0
        "ingest.embedded_contexts_without_items": total("embedded_without_items"),
        "ingest.source_text_chars": total("source_chars"),
        "ingest.text_chars": sum(merged("chars_kind").values()),
        "ingest.text_chars_by_kind": merged("chars_kind"),
        "ingest.nfc_changed_records": total("nfc_records"),
        "ingest.nfc_changed_by_class": {"cjk_compat_ideograph": 0, "other": 0, **merged("nfc_classes")},
        "ingest.triage_flag_counts": dict(sorted(mst["flags"].items())),
        "ingest.exclude_reason_counts": dict(sorted(mst["excl"].items())),
        "ingest.dup_groups": cnt.get("dup_groups", 0),
        "ingest.dup_documents": cnt.get("dup_documents", 0),
        "ingest.render_heading_fallback": stats.get("heading_fallback", 0),
        "ingest.render_box_table_fallback": sum(stats.get(f"table_fallback:{k}", 0) for k in FALLBACK_REASONS),
        "ingest.render_html_table_flattened": stats.get("html_table_as_lines", 0) + stats.get("html_table_nested_as_lines", 0),
        "ingest.render_table_fallback_by_reason": {k: stats.get(f"table_fallback:{k}", 0) for k in FALLBACK_REASONS},
        "ingest.render_empty_headings_dropped": stats.get("empty_section_heading", 0),
        "ingest.unrendered_source_chars": {k.split(":", 1)[1]: v for k, v in sorted(stats.items())
                                           if k.startswith("unrendered:")},
        "ingest.render_items_unsplit": stats.get("items_unsplit", 0),
        # null 닫힌 목록 ④: amend_tags 가 없는 어댑터(판례)는 재지 않음, inline 이면 0
        "ingest.render_amend_tags_moved": total("amend_moved") if params.amend_tags is not None else None,
        "ingest.doc_id_collisions_resolved": total("collisions"),
        "ingest.render_escaped_lines": stats.get("escaped_lines", 0),
        "ingest.dialect_foreign_syntax": {k: stats.get(f"foreign:{k}", 0) for k in FOREIGN_KEYS},
        "ingest.cdata_markers_removed": stats.get("cdata_markers_removed", 0),
        "ingest.html_entities_unescaped": stats.get("html_entities_unescaped", 0),
        "ingest.join_unmatched": total("join_missing") if has_join else None,
        "ingest.join_empty_values": merged("join_empty") if has_join else None,
        "ingest.wall_seconds": round(wall, 1),  # 그 산출물을 만든 단계(text)의 시간
    })
    return {k: out[k] for k in sorted(out)}
