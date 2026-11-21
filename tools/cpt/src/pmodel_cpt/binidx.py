# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(M·A·S·TL·BX·SC·TS)·계약 오류 이름(Fail)
"""binidx 읽기·경계 검사·데이터 순서(docs/tools/cpt.md §3 ①, types.toml binidx, docs/tools/mix.md §3 ⑥).

MMIDIDX 판 1(Megatron-Core 색인 데이터): 머리 `MMIDIDX\\x00\\x00` + `<Q` 판(1) + `<B` dtype 코드 + `<Q` 시퀀스 수 +
`<Q` 문서 색인 수, 그 뒤 int32 길이들 · int64 바이트 포인터들 · int64 문서 색인. 판 1 은 문서 하나 = 시퀀스 하나라
문서 색인은 [0, 1, …, n](Megatron 규약 — n + 1 개)이다. 순수 파이썬(array·struct) — torch·numpy 없이 돈다.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from array import array
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._vendor import manifest as M
from .runtime import _find_dir, iter_jsonl_zst, shard_files

MAGIC = b"MMIDIDX\x00\x00"
#: Megatron dtype 코드 → array 형 코드
DTYPES = {4: ("int32", "i"), 8: ("uint16", "H"), 5: ("int64", "q")}
BLEND_KEYS = (
    "format",
    "dtype",
    "tokenizer_line",
    "doc_sep_id",
    "seq_len_hint",
    "phase",
    "datasets",
)
#: 구간 있는 blend(mix 판 7·8 blend — mix.md §19.4.1 ⑪·§27.3): datasets·phase 대신 phases[{name, token_share, datasets[…]}]
PHASED_BLEND_KEYS = ("format", "dtype", "tokenizer_line", "doc_sep_id", "seq_len_hint", "phases")
PHASE_KEYS = ("name", "token_share", "datasets")
#: 구간 이름과 학습 순서(main 다음 anneal — cpt.md §15.3 ①)
PHASE_ORDER = ("main", "anneal")
DATASET_KEYS = ("name", "path", "weight", "docs", "tokens", "parent_role", "doc_role")
DOC_KEYS = ("dataset", "index", "doc_id", "tokens", "doc_role")
ORDER_RULE = "sha256-doc-1"
#: 구간별 순서 규칙(cpt.md §15.3 ① — 열쇠 `<구간>:<dataset>:<index>`, 구간마다 따로 섞고 main 다음 anneal)
ORDER_RULE_PHASED = "sha256-doc-phase-1"
STD_TOP = {M.MANIFEST_NAME, M.MEASURES_NAME, M.RESOLVED_CONFIG_NAME, "blend.json", "docs.jsonl.zst"}
#: 구간 있는 blend 가 더 내는 사후 재셈 재료(mix.md §19.4.1 ⑪) — 학습은 읽지 않음
PHASED_EXTRA_TOP = {"qa_items.jsonl.zst", "exposure.jsonl.zst"}


@dataclass
class Index:
    dtype_code: int
    lengths: list[int]
    pointers: list[int]
    doc_index: list[int]


def read_idx(p: Path) -> Index:
    data = p.read_bytes()
    if not data.startswith(MAGIC):
        raise ValueError(f"{p.name}: 머리가 MMIDIDX 가 아님")
    off = len(MAGIC)
    (ver,) = struct.unpack_from("<Q", data, off)
    off += 8
    (code,) = struct.unpack_from("<B", data, off)
    off += 1
    n_seq, n_doc = struct.unpack_from("<QQ", data, off)
    off += 16
    if ver != 1:
        raise ValueError(f"{p.name}: MMIDIDX 판 {ver} ≠ 1")
    if code not in DTYPES:
        raise ValueError(f"{p.name}: 모르는 dtype 코드 {code}")
    need = off + 4 * n_seq + 8 * n_seq + 8 * n_doc
    if len(data) != need:
        raise ValueError(f"{p.name}: 크기 {len(data)} ≠ 머리가 말하는 {need}")
    lengths = list(struct.unpack_from(f"<{n_seq}i", data, off))
    off += 4 * n_seq
    pointers = list(struct.unpack_from(f"<{n_seq}q", data, off))
    off += 8 * n_seq
    doc_index = list(struct.unpack_from(f"<{n_doc}q", data, off))
    return Index(code, lengths, pointers, doc_index)


def read_idx_arrays(p: Path) -> Index:
    """read_idx 와 같은 검사·같은 값이되 길이·포인터를 array(i·q)로(파이썬 int 목록을 만들지 않음 — 스트리밍 조립의 문서 수 비례 메모리, 구현 회차 C3).
    doc_index 는 비움(조립에 쓰지 않음 — 경계 검사는 read_idx)."""
    data = p.read_bytes()
    ix = read_idx_header(p, data)
    off, n_seq = ix
    lengths = array("i")
    lengths.frombytes(data[off : off + 4 * n_seq])
    pointers = array("q")
    pointers.frombytes(data[off + 4 * n_seq : off + 12 * n_seq])
    if sys.byteorder != "little":
        lengths.byteswap()
        pointers.byteswap()
    return Index(data[len(MAGIC) + 8], lengths, pointers, [])  # type: ignore[arg-type]


def read_idx_header(p: Path, data: bytes) -> tuple[int, int]:
    """MMIDIDX 머리 검사 → (길이 표 시작, 시퀀스 수)."""
    if not data.startswith(MAGIC):
        raise ValueError(f"{p.name}: 머리가 MMIDIDX 가 아님")
    off = len(MAGIC)
    (ver,) = struct.unpack_from("<Q", data, off)
    (code,) = struct.unpack_from("<B", data, off + 8)
    n_seq, n_doc = struct.unpack_from("<QQ", data, off + 9)
    off += 25
    if ver != 1 or code not in DTYPES:
        raise ValueError(f"{p.name}: MMIDIDX 판 {ver}·dtype 코드 {code} 를 모름")
    if len(data) != off + 12 * n_seq + 8 * n_doc:
        raise ValueError(f"{p.name}: 크기 {len(data)} 가 머리와 다름")
    return off, n_seq


def read_tokens(bin_path: Path, code: int) -> array:
    arr = array(DTYPES[code][1])
    arr.frombytes(bin_path.read_bytes())
    if sys.byteorder != "little":
        arr.byteswap()
    return arr


def is_phased(blend: dict[str, Any]) -> bool:
    """구간 있는 binidx(blend.json 에 phases 칸 — mix blend)인가. 판 1·2·동결 mix cpt 산출은 phases 가 없다."""
    return "phases" in blend


def all_datasets(blend: dict[str, Any]) -> list[dict[str, Any]]:
    """bin 순서의 datasets — 구간 있는 blend 는 phases 순서대로 펼침(각 항목에 `_phase`), 아니면 datasets 그대로."""
    if is_phased(blend):
        return [
            {**ds, "_phase": ph.get("name")}
            for ph in blend.get("phases") or []
            for ds in ph.get("datasets") or []
        ]
    return list(blend.get("datasets") or [])


def _datasets(d: Path) -> tuple[dict[str, Any], list[str]]:
    try:
        blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, [f"binidx.blend_json: blend.json 을 읽지 못함 — {e}"]
    probs = []
    phased = is_phased(blend)
    miss = [k for k in (PHASED_BLEND_KEYS if phased else BLEND_KEYS) if k not in blend]
    if miss:
        probs.append(f"binidx.blend_json: 키 없음 {miss}")
    if phased:
        names = [ph.get("name") for ph in blend.get("phases") or []]
        if names != list(PHASE_ORDER):
            probs.append(f"binidx.blend_json: phases 이름·순서 {names} ≠ {list(PHASE_ORDER)}")
        for i, ph in enumerate(blend.get("phases") or []):
            pm = [k for k in PHASE_KEYS if k not in ph]
            if pm:
                probs.append(f"binidx.blend_json: phases[{i}] 키 없음 {pm}")
    for i, ds in enumerate(all_datasets(blend)):
        dm = [k for k in DATASET_KEYS if k not in ds]
        if dm:
            probs.append(f"binidx.blend_json: datasets[{i}] 키 없음 {dm}")
    if not all_datasets(blend):
        probs.append("binidx.blend_json: datasets 가 비었음")
    return blend, probs


def bos_prefix(blend: dict[str, Any]) -> list[int] | None:
    """blend.json `bos_prefix_ids`(문서 머리 BOS 접두 — mix 판 5, D2-0419). 칸이 없으면 빈 접두(판 4 이전 산출물). 꼴이 틀리면 None."""
    v = blend.get("bos_prefix_ids", [])
    if not isinstance(v, list) or any(type(i) is not int or i < 0 for i in v):
        return None
    return list(v)


def _prefix(ds: dict[str, Any]) -> str:
    """datasets[].path = Megatron 접두(`data/<이름>`) — 확장자를 붙여 적었어도 접두로 읽는다."""
    p = str(ds.get("path", ""))
    for ext in (".bin", ".idx"):
        if p.endswith(ext):
            p = p[: -len(ext)]
    return p


def docs_rows(d: Path) -> list[dict[str, Any]]:
    return list(iter_jsonl_zst(d / "docs.jsonl.zst"))


def boundary_problems(
    d: Path, m: dict[str, Any], root: Path, *, producer_measures: dict[str, Any] | None = None
) -> list[str]:
    """types binidx checks ∪ requires 전수(cpt precheck inputs.boundary_recheck)."""
    probs: list[str] = []
    blend, bp = _datasets(d)
    probs += bp
    if bp and not blend:
        return probs
    # binidx.layout
    allowed = set(STD_TOP) | (PHASED_EXTRA_TOP if is_phased(blend) else set())
    for ds in all_datasets(blend):
        allowed |= {_prefix(ds) + ".bin", _prefix(ds) + ".idx"}
    for rel, _p in M.content_files(d):
        if rel not in allowed:
            probs.append(f"binidx.layout: 선언 밖 파일 {rel}")
    for ds in all_datasets(blend):
        for ext in (".bin", ".idx"):
            if not (d / (_prefix(ds) + ext)).is_file():
                probs.append(f"binidx.layout: {_prefix(ds)}{ext} 없음")
    if not (d / "docs.jsonl.zst").is_file():
        probs.append("binidx.layout: docs.jsonl.zst 없음")
    if probs:
        return probs
    # binidx.bos_prefixed — 접두 칸의 꼴(시작 체크포인트와의 대조는 precheck edges.bos_prefix)
    pfx = bos_prefix(blend)
    if pfx is None:
        probs.append(
            f"binidx.bos_prefixed: blend.bos_prefix_ids 가 음이 아닌 정수 목록이 아님: {blend.get('bos_prefix_ids')!r}"
        )
        pfx = []
    # binidx.index_consistent · eos_terminated
    eos = blend.get("doc_sep_id")  # 문서 끝 = 문서 구분 토큰(대화 끝 eos 와 따로 — D2-0189 ⑩)
    lens: dict[str, list[int]] = {}
    for ds in all_datasets(blend):
        name, pre = ds["name"], _prefix(ds)
        try:
            ix = read_idx(d / (pre + ".idx"))
        except (OSError, ValueError, struct.error) as e:
            probs.append(f"binidx.index_consistent: {e}")
            continue
        size = DTYPES[ix.dtype_code]
        if size[0] != blend.get("dtype"):
            probs.append(
                f"binidx.index_consistent: {name} idx dtype {size[0]} ≠ blend dtype {blend.get('dtype')}"
            )
        item = array(size[1]).itemsize
        want_ptr, acc = [], 0
        for n in ix.lengths:
            want_ptr.append(acc)
            acc += n * item
        if ix.pointers != want_ptr:
            probs.append(f"binidx.index_consistent: {name} 포인터가 길이 누적과 다름")
        if (d / (pre + ".bin")).stat().st_size != acc:
            probs.append(f"binidx.index_consistent: {name}.bin 크기 ≠ 길이 합 × {item}")
        if ix.doc_index != list(range(len(ix.lengths) + 1)):
            probs.append(
                f"binidx.index_consistent: {name} 문서 색인이 [0..n] 이 아님(문서 하나 = 시퀀스 하나)"
            )
        if sum(ix.lengths) != ds.get("tokens") or len(ix.lengths) != ds.get("docs"):
            probs.append(f"binidx.index_consistent: {name} 문서·토큰 수가 blend 와 다름")
        if any(n < 1 for n in ix.lengths):
            probs.append(f"binidx.index_consistent: {name} 길이 0 문서")
            continue
        lens[name] = ix.lengths
        # 문서 끝·머리 토큰만 mmap 에서 읽음(구현 회차 C3 — .bin 전체를 메모리에 올리지 않음)
        tm = TokenMap(d / (pre + ".bin"), ix.dtype_code)
        try:
            bad = [
                i
                for i, (pt, n) in enumerate(zip(ix.pointers, ix.lengths, strict=True))
                if tm.last(pt, n) != eos
            ]
            k = len(pfx)
            bad_head = [
                i
                for i, (pt, n) in enumerate(zip(ix.pointers, ix.lengths, strict=True))
                if n < k + 1 or (k and list(tm.read(pt, k)) != pfx)
            ]
        finally:
            tm.close()
        if bad:
            probs.append(
                f"binidx.eos_terminated: {name} 문서 {len(bad)}개가 EOS({eos})로 끝나지 않음(첫째 index {bad[0]})"
            )
        if bad_head:
            probs.append(
                f"binidx.bos_prefixed: {name} 문서 {len(bad_head)}개가 BOS 접두 {pfx} 로 시작하지 않음(첫째 index {bad_head[0]})"
            )
    # binidx.docs_listed · doc_role_allowed
    try:
        rows = docs_rows(d)
    except (OSError, ValueError) as e:
        return [*probs, f"binidx.docs_listed: docs.jsonl.zst 를 읽지 못함 — {e}"]
    want = [
        (ds["name"], i) for ds in all_datasets(blend) for i in range(len(lens.get(ds["name"], [])))
    ]
    got = [(r.get("dataset"), r.get("index")) for r in rows]
    if got != want:
        probs.append(
            f"binidx.docs_listed: docs.jsonl.zst 의 (dataset, index) 순서가 bin 순서와 다름(줄 {len(got)} vs 문서 {len(want)})"
        )
    if is_phased(
        blend
    ):  # 구간 있는 blend — 줄의 phase 칸이 그 dataset 의 구간과 같음(mix.md §19.4.1 ⑪)
        ph_of = {ds["name"]: ds["_phase"] for ds in all_datasets(blend)}
        bad_ph = [r for r in rows if r.get("phase") != ph_of.get(r.get("dataset"))]
        if bad_ph:
            probs.append(
                f"binidx.docs_listed: phase 칸이 dataset 의 구간과 다른 줄 {len(bad_ph)}개(첫째 {bad_ph[0].get('doc_id')})"
            )
    for r in rows:
        if not r.get("doc_id") or any(k not in r for k in DOC_KEYS):
            probs.append(f"binidx.docs_listed: 키가 빠졌거나 doc_id 가 빈 줄 {r!r:.120}")
            break
        n = lens.get(r["dataset"])
        if (
            n is not None
            and isinstance(r["index"], int)
            and r["index"] < len(n)
            and n[r["index"]] != r["tokens"]
        ):
            probs.append(
                f"binidx.docs_listed: {r['doc_id']} 의 tokens {r['tokens']} ≠ idx 길이 {n[r['index']]}"
            )
            break
    roles_allowed = ["corpus"]
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        if (body.get("params") or {}).get("context_to_cpt"):
            roles_allowed.append("qa_context")
    except M.ManifestError:
        pass
    bad_roles = sorted({str(r.get("doc_role")) for r in rows} - set(roles_allowed))
    if bad_roles:
        probs.append(f"binidx.doc_role_allowed: 허용 밖 doc_role {bad_roles}(허용 {roles_allowed})")
    # binidx.tokenizer_line · blend_json
    if not blend.get("tokenizer_line") or blend.get("tokenizer_line") != m.get("tokenizer_line"):
        probs.append(
            f"binidx.tokenizer_line: blend.json {blend.get('tokenizer_line')} ≠ manifest {m.get('tokenizer_line')}"
        )
    # manifest.files_sha256
    probs += [f"manifest.files_sha256: {p}" for p in M.verify_dir(d)]
    # binidx.exclusions_applied
    probs += exclusions_problems(d, m, root, rows, producer_measures)
    return probs


def exclusions_problems(
    d: Path,
    m: dict[str, Any],
    root: Path,
    rows: list[dict[str, Any]],
    producer_measures: dict[str, Any] | None,
) -> list[str]:
    probs: list[str] = []
    found: dict[str, list[Path]] = {"id_registry": [], "blocklist": []}
    for par in m.get("parents") or []:
        pd = _find_dir(root, par["content_id"])
        if pd is None:
            continue
        t = (M.read_manifest(pd) or {}).get("type")
        if t in found:
            found[t].append(pd)
    for t, dirs in found.items():
        if not dirs:
            probs.append(
                f"binidx.exclusions_applied: manifest parents 에 type {t} 인 parent 가 없음(차단을 적용했다는 계보가 없음)"
            )
    excl: set[str] = set()
    for rd in found["id_registry"]:
        files, sp = shard_files(rd, "units")
        probs += [f"binidx.exclusions_applied: id_registry {s}" for s in sp]
        for f in files:
            for u in iter_jsonl_zst(f):
                if u.get("train_policy") == "exclude_doc":
                    excl.add(str(u.get("doc_id")))
    hit = sorted({str(r.get("doc_id")) for r in rows} & excl)
    if hit:
        probs.append(
            f"binidx.exclusions_applied: exclude_doc 단위 문서 {len(hit)}개가 들어 있음(첫째 {hit[0]})"
        )
    meas = producer_measures
    if meas is None:
        try:
            meas = json.loads((d / M.MEASURES_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meas = {}
    producer = ((m.get("producer") or {}).get("tool")) or "mix"
    resid = meas.get(f"{producer}.blocklist_residual")
    if resid != 0:
        probs.append(
            f"binidx.exclusions_applied: 생산자 measure {producer}.blocklist_residual = {resid!r}(0 이어야 함)"
        )
    return probs


# ── 데이터 순서(cpt.md §3 ①) ──────────────────────────────────────────


def order_keys(blend: dict[str, Any], rows: list[dict[str, Any]], seed: int) -> list[str]:
    """열쇠 `<dataset>:<index>` 를 sha256("order:<seed>:<열쇠>") 오름차순으로(공통 §A6 — 용도 접두 order)."""
    keys = [f"{r['dataset']}:{r['index']}" for r in rows]
    return sorted(keys, key=lambda k: hashlib.sha256(f"order:{seed}:{k}".encode()).hexdigest())


def assemble(d: Path, seed: int, seq_len: int, prefix: list[int] | None = None) -> dict[str, Any]:
    """순서대로 이은 토큰 열과 seq_len 조각 수·꼬리·기록값. stream 은 array(같은 dtype) — 학습 시퀀스를 seq_len 마다 이어 둔 열.

    prefix(시퀀스 첫 BOS `doc_prefix` 의 접두 — cpt.md §15.5)가 비어 있지 않으면 문서 중간에서 시작하는 시퀀스 머리에 접두를 붙여 다시 짠다(`pack_layout`).
    비었거나 None 이면 판 1 그대로(stream = 이은 열, 시퀀스 = 앞에서부터 seq_len 조각).
    더하는 칸(판 3 — C2): doc_starts(학습 열 좌표의 문서 머리 위치, array q — 문서 경계 마스킹 재료) · cover_end(시퀀스 i 까지 덮은 원 열 토큰 수,
    접두를 붙일 때만 — 없으면 None 이고 i 번째까지 = (i + 1) × seq_len) · prefix_inserted(붙인 접두 토큰 수 합)."""
    blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    rows = docs_rows(d)
    data: dict[str, tuple[Index, array]] = {}
    for ds in blend["datasets"]:
        ix = read_idx(d / (_prefix(ds) + ".idx"))
        data[ds["name"]] = (ix, read_tokens(d / (_prefix(ds) + ".bin"), ix.dtype_code))
    keys = order_keys(blend, rows, seed)
    code = next(iter(data.values()))[0].dtype_code
    stream = array(DTYPES[code][1])
    lens: list[int] = []
    for k in keys:
        name, idx = k.rsplit(":", 1)
        ix, toks = data[name]
        i = int(idx)
        item = toks.itemsize
        start = ix.pointers[i] // item
        stream.extend(toks[start : start + ix.lengths[i]])
        lens.append(ix.lengths[i])
    tokens_in = len(stream)
    packed = pack_stream(stream, lens, seq_len, prefix or [])
    n_seq = packed["n_seq"]
    return {
        "stream": packed["stream"],
        "keys": keys,
        "sequences_available": n_seq,
        "tokens_in": tokens_in,
        "tail": packed["tail"],
        "order_sha256": hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest(),
        "first_sha256": chunk_sha256(packed["stream"], 0, seq_len) if n_seq else None,
        "doc_starts": packed["doc_starts"],
        "cover_end": packed["cover_end"],
        "prefix_inserted": packed["prefix_inserted"],
    }


# ── 시퀀스 짜기 · 문서 경계(cpt.md §15.5 — 구현 회차 C2) ──────────────────────


def doc_heads(lens: list[int]) -> array:
    """이은 열 좌표의 문서 머리 위치(0, len0, len0 + len1, …) — 문서 길이는 `.idx` 에서(문서 하나 = 시퀀스 하나, Megatron 색인)."""
    out, acc = array("q"), 0
    for n in lens:
        out.append(acc)
        acc += n
    return out


def pack_layout(lens: list[int], seq_len: int, k: int) -> list[tuple[int, int, int, bool]]:
    """시퀀스 첫 BOS `doc_prefix`(cpt.md §15.5)의 짜기 계획 — 문서 길이만으로 정해진다(토큰 값을 읽지 않음).

    원 열 위치 pos 에서 시퀀스 하나를 만든다: pos 가 문서 머리면 원 열 seq_len 토큰 그대로, 문서 중간이면 접두(k 토큰)를 붙이고
    원 열에서 seq_len − k 토큰을 이어 씀(그만큼 뒤를 밂). pos 가 문서 접두 안(머리 + 1 … 머리 + k − 1)이면 붙인 접두가 그 자리를 대신하므로
    원 열은 머리 + k 부터 읽음. 원 열이 한 시퀀스를 못 채우면 멈춤(남은 것 = 꼬리).
    반환: 시퀀스마다 (pos, 원 열 읽기 시작, 읽는 토큰 수, 접두 붙임). 시퀀스 i 가 덮은 원 열 = [pos_i, 읽기 시작 + 읽는 수) — 이어져 빈틈이 없다."""
    heads = doc_heads(lens)
    total = sum(lens)
    seqs: list[tuple[int, int, int, bool]] = []
    pos, d = 0, 0
    while True:
        while d + 1 < len(heads) and heads[d + 1] <= pos:
            d += 1
        h = heads[d] if heads else 0
        if pos == h:
            if total - pos < seq_len:
                break
            seqs.append((pos, pos, seq_len, False))
            pos += seq_len
        else:
            take = max(pos, h + k)
            need = seq_len - k
            if total - take < need:
                break
            seqs.append((pos, take, need, True))
            pos = take + need
    return seqs


def pack_stream(stream: array, lens: list[int], seq_len: int, prefix: list[int]) -> dict[str, Any]:
    """이은 열(stream — 문서 길이 lens 순서) → 학습 열. prefix 가 비면 앞에서부터 seq_len 조각(판 1 그대로 — 열을 복사하지 않음).
    반환: stream(학습 열 — 시퀀스 n_seq 개를 seq_len 마다 이어 둠, 꼬리 포함 여부는 접두 없을 때 판 1 그대로) · n_seq · tail(원 열에서 시퀀스가 덮지 못한 끝 토큰) ·
    doc_starts(학습 열 좌표의 문서 머리 — 시퀀스 안 위치 0 인 것도 포함) · cover_end(접두를 붙일 때만 — 시퀀스마다 덮은 원 열 끝, array q) · prefix_inserted."""
    heads = doc_heads(lens)
    if not prefix:
        n_seq = len(stream) // seq_len
        limit = n_seq * seq_len
        return {
            "stream": stream,
            "n_seq": n_seq,
            "tail": len(stream) - limit,
            "doc_starts": array("q", (h for h in heads if h < limit)),
            "cover_end": None,
            "prefix_inserted": 0,
        }
    k = len(prefix)
    seqs = pack_layout(lens, seq_len, k)
    out = array(stream.typecode)
    cover = array("q")
    pre = array(stream.typecode, prefix)
    for _pos, take, n, ins in seqs:
        if ins:
            out.extend(pre)
        out.extend(stream[take : take + n])
        cover.append(take + n)
    end = cover[-1] if cover else 0
    return {
        "stream": out,
        "n_seq": len(seqs),
        "tail": len(stream) - end,
        "doc_starts": packed_heads(heads, seqs, seq_len, k),
        "cover_end": cover,
        "prefix_inserted": k * sum(1 for x in seqs if x[3]),
    }


def packed_heads(
    heads: array, seqs: list[tuple[int, int, int, bool]], seq_len: int, k: int
) -> array:
    """원 열 좌표의 문서 머리 → 짠 학습 열 좌표. 시퀀스 j 가 덮은 원 열 [pos, 읽기 시작 + 읽는 수) 안의 머리만 — 접두를 붙인 시퀀스는
    원 열 위치가 k 만큼 밀림, 접두 자리 [pos, 읽기 시작) 의 머리는 시퀀스 머리(j × seq_len)로."""
    starts = array("q")
    hi = 0
    for j, (pos, take, n, ins) in enumerate(seqs):
        b0 = j * seq_len
        off = b0 + (k if ins else 0)
        while hi < len(heads) and heads[hi] < pos:
            hi += 1
        while hi < len(heads) and heads[hi] < take + n:
            h = heads[hi]
            starts.append(off + (h - take) if h >= take else b0)
            hi += 1
    return starts


def covered(asm_cover: array | None, n_seq: int, seq_len: int) -> int:
    """앞 시퀀스 n_seq 개가 덮은 원 열 토큰 수 — 접두를 붙이지 않았으면 n_seq × seq_len."""
    if n_seq <= 0:
        return 0
    return n_seq * seq_len if asm_cover is None else int(asm_cover[n_seq - 1])


def boundary_labels(doc_starts: array, n_tokens: int, seq_len: int) -> int:
    """학습 열 앞 n_tokens 안에서 시퀀스 안 위치 ≥ 1 인 문서 머리 수 = 문서 경계를 넘는 표지 수(앞 문서 끝 → 다음 문서 첫 토큰 — 마스킹 켬이면 손실에서 뺌)."""
    return sum(1 for h in doc_starts if h < n_tokens and h % seq_len)


def phase_tokens(d: Path, blend: dict[str, Any] | None = None) -> dict[str, int]:
    """구간별 토큰 수를 `.idx` 길이에서 다시 셈(cpt.md §15.4 edges.anneal_phase — mix 기록값 대조의 재료)."""
    blend = (
        blend if blend is not None else json.loads((d / "blend.json").read_text(encoding="utf-8"))
    )
    out: dict[str, int] = {}
    for ds in all_datasets(blend):
        out[ds["_phase"]] = out.get(ds["_phase"], 0) + sum(
            read_idx(d / (_prefix(ds) + ".idx")).lengths
        )
    return out


def phase_order_keys(phase: str, rows: list[dict[str, Any]], seed: int) -> list[str]:
    """구간 하나의 열쇠 `<구간>:<dataset>:<index>` 를 sha256("order:<seed>:<열쇠>") 오름차순으로(cpt.md §15.3 ①)."""
    keys = [f"{phase}:{r['dataset']}:{r['index']}" for r in rows]
    return sorted(keys, key=lambda k: hashlib.sha256(f"order:{seed}:{k}".encode()).hexdigest())


def assemble_phased(
    d: Path, seed: int, seq_len: int, per_step: int, prefix: list[int] | None = None
) -> dict[str, Any]:
    """구간 있는 binidx 의 학습 열(cpt.md §15.3) — 구간마다(main 다음 anneal) 섞어 잇고 구간마다 seq_len 으로 자른 뒤(구간 끝 모자란 조각 버림)
    구간마다 걸음 단위(seq_len × per_step)로 맞춰 이어 붙인다. 그래서 걸음 1…A−1 은 main, A…T 는 anneal(A = main 걸음 + 1)이고
    한 걸음이 두 구간에 걸치지 않는다. 구간 끝에 한 걸음을 못 채운 시퀀스는 학습하지 않는다(cpt.phases.tail_dropped).
    prefix(시퀀스 첫 BOS `doc_prefix` — §15.5)가 있으면 구간마다 `pack_stream` 으로 다시 짠다(구간 걸음 = 구간 시퀀스 ÷ per_step).

    반환: stream(걸음 정렬 열) · keys(main 다음 anneal) · steps_available(= 구간별 floor(구간 시퀀스 ÷ per_step) 의 합) · anneal_start ·
    phases[{name, tokens, sequences, steps, tail, first_step, first_sha256, cover_steps, cover_end}] · tokens_in · tail(구간 seq 꼬리 합) · order_sha256 · first_sha256 ·
    doc_starts(걸음 정렬 열 좌표의 문서 머리 — 판 3 C2) · prefix_inserted(걸음 정렬 열에 든 접두 토큰 수).
    cover_steps = 구간의 온전한 걸음들이 덮은 원 열 토큰 수(접두 없으면 steps × seq_len × per_step).
    """
    blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    rows = docs_rows(d)
    dsets = all_datasets(blend)
    data: dict[str, tuple[Index, array]] = {}
    phase_of: dict[str, str] = {}
    for ds in dsets:
        ix = read_idx(d / (_prefix(ds) + ".idx"))
        data[ds["name"]] = (ix, read_tokens(d / (_prefix(ds) + ".bin"), ix.dtype_code))
        phase_of[ds["name"]] = ds["_phase"]
    code = next(iter(data.values()))[0].dtype_code
    stream = array(DTYPES[code][1])
    starts_all = array("q")
    keys_all: list[str] = []
    phases: list[dict[str, Any]] = []
    tokens_in = tail_all = inserted = 0
    step_tok = seq_len * per_step
    for ph in PHASE_ORDER:
        keys = phase_order_keys(ph, [r for r in rows if phase_of.get(r["dataset"]) == ph], seed)
        keys_all += keys
        part = array(DTYPES[code][1])
        lens: list[int] = []
        for k in keys:
            _ph, name, idx = k.split(":", 2)
            ix, toks = data[name]
            i = int(idx)
            start = ix.pointers[i] // toks.itemsize
            part.extend(toks[start : start + ix.lengths[i]])
            lens.append(ix.lengths[i])
        n_tok = len(part)
        pk = pack_stream(part, lens, seq_len, prefix or [])
        n_seq = pk["n_seq"]
        steps = n_seq // per_step
        first_step = len(stream) // step_tok + 1
        keep = steps * step_tok
        base = len(stream)
        phases.append(
            {
                "name": ph,
                "tokens": n_tok,
                "sequences": n_seq,
                "steps": steps,
                "tail": pk["tail"],
                "first_step": first_step,
                "first_sha256": chunk_sha256(pk["stream"], 0, seq_len) if n_seq else None,
                "cover_steps": covered(pk["cover_end"], steps * per_step, seq_len),
                "cover_end": pk["cover_end"],
            }
        )
        tokens_in += n_tok
        tail_all += pk["tail"]
        stream.extend(pk["stream"][:keep])
        starts_all.extend(base + h for h in pk["doc_starts"] if h < keep)
        if prefix and pk["cover_end"] is not None:
            # 걸음 정렬 열에 든 시퀀스(앞 steps × per_step 개)의 접두 수 = 시퀀스 토큰 − 덮은 원 열 토큰
            inserted += keep - phases[-1]["cover_steps"]
        del part, pk
    n_steps = sum(p["steps"] for p in phases)
    return {
        "stream": stream,
        "keys": keys_all,
        "steps_available": n_steps,
        "sequences_available": sum(p["sequences"] for p in phases),
        "anneal_start": phases[0]["steps"] + 1,
        "phases": phases,
        "tokens_in": tokens_in,
        "tail": tail_all,
        "order_sha256": hashlib.sha256("\n".join(keys_all).encode("utf-8")).hexdigest(),
        "first_sha256": chunk_sha256(stream, 0, seq_len) if n_steps else None,
        "doc_starts": starts_all,
        "prefix_inserted": inserted,
    }


def phase_seq_counts(d: Path, seed: int, seq_len: int, prefix: list[int]) -> dict[str, int]:
    """접두를 붙여 짤 때 구간별 시퀀스 수 — 문서 길이(.idx)와 순서(docs 줄)만으로(토큰을 읽지 않음, 사후 검사·사전 검사의 걸음 수 재료)."""
    return {
        str(ph): len(pack_layout(lens, seq_len, len(prefix)))
        for ph, lens in _ordered_lengths(d, seed)
    }


def _ordered_lengths(d: Path, seed: int) -> list[tuple[str | None, list[int]]]:
    """학습 순서의 문서 길이 — 구간 있는 binidx 는 구간마다 [(구간, 길이들)], 아니면 [(None, 길이들)]. `.idx`·docs 줄만 읽음(토큰 안 읽음)."""
    blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    rows = docs_rows(d)
    lens_of = {
        ds["name"]: read_idx(d / (_prefix(ds) + ".idx")).lengths for ds in all_datasets(blend)
    }
    if not is_phased(blend):
        return [
            (
                None,
                [
                    lens_of[k.rsplit(":", 1)[0]][int(k.rsplit(":", 1)[1])]
                    for k in order_keys(blend, rows, seed)
                ],
            )
        ]
    phase_of = {ds["name"]: ds["_phase"] for ds in all_datasets(blend)}
    out = []
    for ph in PHASE_ORDER:
        keys = phase_order_keys(ph, [r for r in rows if phase_of.get(r["dataset"]) == ph], seed)
        out.append((ph, [lens_of[k.split(":", 2)[1]][int(k.split(":", 2)[2])] for k in keys]))
    return out


def unphased_seq_count(d: Path, seed: int, seq_len: int, prefix: list[int]) -> int:
    """구간 없는 binidx 를 접두를 붙여 짤 때 시퀀스 수(문서 길이·순서만으로)."""
    ((_ph, lens),) = _ordered_lengths(d, seed)
    return len(pack_layout(lens, seq_len, len(prefix))) if prefix else sum(lens) // seq_len


def index_doc_starts(
    d: Path, seed: int, seq_len: int, per_step: int | None, prefix: list[int]
) -> array:
    """학습 열 좌표의 문서 머리를 색인만으로 다시 셈(사후 검사 cpt.doc_mask_recount — 학습 때 assemble 이 낸 doc_starts 와 같은 값이어야 함).
    per_step 은 구간 있는 binidx 에서만(구간마다 걸음 단위로 자름)."""
    out = array("q")
    base = 0
    for ph, lens in _ordered_lengths(d, seed):
        heads = doc_heads(lens)
        if prefix:
            seqs = pack_layout(lens, seq_len, len(prefix))
            starts = packed_heads(heads, seqs, seq_len, len(prefix))
            n_seq = len(seqs)
        else:
            n_seq = sum(lens) // seq_len
            starts = array("q", (h for h in heads if h < n_seq * seq_len))
        keep = (
            (n_seq // per_step) * per_step * seq_len
            if ph is not None and per_step
            else n_seq * seq_len
        )
        out.extend(base + h for h in starts if h < keep)
        base += keep
    return out


def chunk_sha256(stream: array, i: int, seq_len: int) -> str:
    """조각 i 의 토큰 바이트(int32 little-endian)의 sha256."""
    part = array("i", stream[i * seq_len : (i + 1) * seq_len])
    if sys.byteorder != "little":
        part.byteswap()
    return hashlib.sha256(part.tobytes()).hexdigest()


def iter_chunks(stream: array, n: int, seq_len: int) -> Iterator[list[int]]:
    for i in range(n):
        yield list(stream[i * seq_len : (i + 1) * seq_len])


# ── 스트리밍 조립(cpt.md §15.3 — 구현 회차 C3: 실규모 약 32억 토큰을 메모리에 올리지 않음) ──────────────────────


class TokenMap:
    """데이터셋 `.bin` 하나를 mmap 으로 열어 문서 조각을 int32 로 읽음(파일 전체를 메모리에 올리지 않음 — 페이지는 운영체제가 필요할 때만)."""

    def __init__(self, path: Path, code: int) -> None:
        import mmap  # noqa: PLC0415

        self.tc = DTYPES[code][1]
        self.item = array(self.tc).itemsize
        self._f = open(path, "rb")  # noqa: SIM115 — close() 에서 닫음
        size = path.stat().st_size
        self._mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ) if size else None

    def read(self, ptr_bytes: int, n: int) -> array:
        """바이트 포인터에서 토큰 n 개 → array('i')(int32, 토박이 바이트 순서)."""
        out = array(self.tc)
        if n > 0 and self._mm is not None:
            out.frombytes(self._mm[ptr_bytes : ptr_bytes + n * self.item])
            if sys.byteorder != "little":
                out.byteswap()
        return out if self.tc == "i" else array("i", out)

    def last(self, ptr_bytes: int, n: int) -> int:
        """문서 마지막 토큰(경계 검사 eos_terminated — 한 토큰만 읽음)."""
        return self.read(ptr_bytes + (n - 1) * self.item, 1)[0]

    def close(self) -> None:
        if self._mm is not None:
            self._mm.close()
        self._f.close()


class _I32Writer:
    """int32 little-endian 열을 파일로(또는 path = None 이면 쓰지 않고 셈만). 첫 seq_len 토큰을 따로 모음(first_sha256)."""

    def __init__(self, path: Path | None, seq_len: int) -> None:
        self._f = open(path, "wb") if path is not None else None  # noqa: SIM115 — close() 에서 닫음
        self.n = 0
        self.seq_len = seq_len
        self.head = array("i")
        self._buf = bytearray()

    def write(self, part: array) -> None:
        if len(self.head) < self.seq_len:
            self.head.extend(part[: self.seq_len - len(self.head)])
        self.n += len(part)
        if self._f is None:
            return
        if sys.byteorder != "little":
            part = array("i", part)
            part.byteswap()
        self._buf += part.tobytes()
        if len(self._buf) >= 1 << 26:
            self._f.write(self._buf)
            self._buf.clear()

    def close(self) -> None:
        if self._f is not None:
            self._f.write(self._buf)
            self._buf.clear()
            self._f.flush()
            self._f.close()

    def first_sha256(self) -> str | None:
        return chunk_sha256(self.head, 0, self.seq_len) if len(self.head) >= self.seq_len else None


class _PhaseReader:
    """한 구간의 이은 원 열(문서 열쇠 순서)을 좌표 [a, b) 로 읽음 — 문서 머리 표로 문서를 찾아 mmap 에서 조각만 읽는다.
    문서마다 파이썬 객체를 두지 않고 배열 셋(데이터셋 번호·바이트 포인터·길이)으로 — 메모리 = 문서 수 × 약 20 바이트."""

    def __init__(self, maps: list[TokenMap], ds: array, ptrs: array, lens: array) -> None:
        self.maps, self.ds, self.ptrs, self.lens = maps, ds, ptrs, lens
        self.heads = doc_heads(lens)
        self.d = 0

    def read(self, a: int, b: int) -> array:
        import bisect  # noqa: PLC0415

        out = array("i")
        if b <= a:
            return out
        if not (self.heads[self.d] <= a < self.heads[self.d] + self.lens[self.d]):
            self.d = bisect.bisect_right(self.heads, a) - 1
        d, pos = self.d, a
        while pos < b:
            mp, n = self.maps[self.ds[d]], self.lens[d]
            off = pos - self.heads[d]
            take = min(n - off, b - pos)
            out.extend(mp.read(self.ptrs[d] + off * mp.item, take))
            pos += take
            if pos >= self.heads[d] + n:
                d += 1
        self.d = min(d, len(self.lens) - 1)
        return out


def _phase_docs(
    d: Path, phase_of: dict[str, str], ds_id: dict[str, int], seed: int
) -> dict[str, list[tuple[bytes, int, int]]]:
    """docs.jsonl.zst 를 흘려 읽어 구간마다 (순서 열쇠 digest, 데이터셋 번호, index) — 줄 dict 를 쌓지 않음.
    digest = sha256("order:<seed>:<구간>:<dataset>:<index>") 원 바이트(16진 글자의 사전순 = 바이트 사전순이라 phase_order_keys 와 같은 순서)."""
    names = {i: n for n, i in ds_id.items()}
    out: dict[str, list[tuple[bytes, int, int]]] = {ph: [] for ph in PHASE_ORDER}
    for r in iter_jsonl_zst(d / "docs.jsonl.zst"):
        ph = phase_of.get(r["dataset"])
        if ph is None:
            continue
        i = ds_id[r["dataset"]]
        idx = int(r["index"])
        out[ph].append((hashlib.sha256(f"order:{seed}:{ph}:{names[i]}:{idx}".encode()).digest(), i, idx))
    for v in out.values():
        v.sort()
    return out


def assemble_phased_file(
    d: Path,
    seed: int,
    seq_len: int,
    per_step: int,
    prefix: list[int] | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    """`assemble_phased` 와 같은 학습 열을 **파일로 흘려 씀**(int32 little-endian — 엔진이 mmap 으로 읽음, cpt.md §15.3 — 구현 회차 C3).
    `.bin` 은 mmap 으로 문서 조각만 읽어 토큰 전부를 메모리에 올리지 않는다(메모리 = 문서 색인·열쇠·문서 머리 — 토큰 수가 아니라 문서 수에 비례).
    path = None 이면 쓰지 않고 기록값만 셈(사후 검사 cpt.order_recompute). 반환은 assemble_phased 와 같은 칸에서 stream·keys 대신
    path · n_tokens(학습 열 토큰 = steps_available × 걸음 토큰). 같은 입력이면 파일 바이트 = assemble_phased 의 stream(int32 LE) — 시험이 대조."""
    blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    idx: list[Index] = []
    maps: list[TokenMap] = []
    phase_of: dict[str, str] = {}
    ds_id: dict[str, int] = {}
    w = _I32Writer(path, seq_len)
    order = hashlib.sha256()
    n_keys = 0
    starts_all = array("q")
    phases: list[dict[str, Any]] = []
    tokens_in = tail_all = inserted = 0
    step_tok = seq_len * per_step
    pre = array("i", prefix or [])
    k = len(pre)
    try:
        for ds in all_datasets(blend):
            ix = read_idx_arrays(d / (_prefix(ds) + ".idx"))
            ds_id[ds["name"]] = len(idx)
            idx.append(ix)
            maps.append(TokenMap(d / (_prefix(ds) + ".bin"), ix.dtype_code))
            phase_of[ds["name"]] = ds["_phase"]
        names = list(ds_id)
        by_phase = _phase_docs(d, phase_of, ds_id, seed)
        for ph in PHASE_ORDER:
            ent = by_phase.pop(ph)
            dsa, ptrs, lens = array("H"), array("q"), array("q")
            for _dg, i, j in ent:
                order.update((("\n" if n_keys else "") + f"{ph}:{names[i]}:{j}").encode("utf-8"))
                n_keys += 1
                dsa.append(i)
                ptrs.append(idx[i].pointers[j])
                lens.append(idx[i].lengths[j])
            del ent
            n_tok = sum(lens)
            heads = doc_heads(lens)
            rd = _PhaseReader(maps, dsa, ptrs, lens) if lens else None
            base = w.n
            first_step = base // step_tok + 1
            first: array | None = None
            if not k:
                n_seq = n_tok // seq_len
                steps = n_seq // per_step
                keep = steps * step_tok
                if rd is not None and n_seq:
                    first = rd.read(0, seq_len)
                pos = 0
                while pos < keep:  # 덩이(4M 토큰)로 흘려 씀 — 마지막은 keep 에서 자름
                    nxt = min(keep, pos + (1 << 22))
                    assert rd is not None
                    w.write(rd.read(pos, nxt))
                    pos = nxt
                cover_end = None
                cover_steps = keep
                tail = n_tok - n_seq * seq_len
                starts: Iterator[int] = (h for h in heads if h < keep)
            else:
                seqs = pack_layout(lens, seq_len, k)
                n_seq = len(seqs)
                steps = n_seq // per_step
                keep = steps * step_tok
                cover_end = array("q", (take + n for _pos, take, n, _ins in seqs))
                for j, (_pos, take, n, ins) in enumerate(seqs):
                    if j >= steps * per_step and first is not None:
                        break
                    assert rd is not None
                    piece = array("i")
                    if ins:
                        piece.extend(pre)
                    piece.extend(rd.read(take, take + n))
                    if first is None:
                        first = piece
                    if j < steps * per_step:
                        w.write(piece)
                cover_steps = covered(cover_end, steps * per_step, seq_len)
                tail = n_tok - (cover_end[-1] if cover_end else 0)
                starts = (h for h in packed_heads(heads, seqs, seq_len, k) if h < keep)
                inserted += keep - cover_steps
            starts_all.extend(base + h for h in starts)
            phases.append(
                {
                    "name": ph,
                    "tokens": n_tok,
                    "sequences": n_seq,
                    "steps": steps,
                    "tail": tail,
                    "first_step": first_step,
                    "first_sha256": chunk_sha256(first, 0, seq_len) if first is not None else None,
                    "cover_steps": cover_steps,
                    "cover_end": cover_end,
                }
            )
            tokens_in += n_tok
            tail_all += tail
            del dsa, ptrs, lens, heads, rd
    finally:
        w.close()
        for mp in maps:
            mp.close()
    n_steps = sum(p["steps"] for p in phases)
    return {
        "path": path,
        "n_tokens": w.n,
        "steps_available": n_steps,
        "sequences_available": sum(p["sequences"] for p in phases),
        "anneal_start": phases[0]["steps"] + 1,
        "phases": phases,
        "tokens_in": tokens_in,
        "tail": tail_all,
        "order_sha256": order.hexdigest(),
        "first_sha256": w.first_sha256() if n_steps else None,
        "doc_starts": starts_all,
        "prefix_inserted": inserted,
    }
