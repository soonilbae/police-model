# SPDX-License-Identifier: Apache-2.0
"""종료 검사의 독립 재셈(docs/tools/ckpt.md §13.2~§13.4 postcheck, 계약 시험 CK-19 · v1 L10 「자기 인증 금지」).

이 모듈은 **산출 쪽 모듈(hubfetch.py·gate.py·stfile.py·engines/hf.py)을 import 하지 않는다** — 실행이 적은 값을 읽어 확인하지 않고, 입력(영수증·체크포인트·캐시의 원 스냅숏·
safetensors 머리)에서 처음부터 다시 센다. 같은 값을 내는 코드가 둘이라 한쪽 결함이 다른 쪽을 통과시키지 못한다. torch 를 부르지 않는다
(순전파 재셈만 engines/verify_hf.py 가 함수 안에서).
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from . import adapters, probes
from .params import CkptParams
from .runtime import input_root, resolve_ref_path

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_REV40 = re.compile(r"^[0-9a-f]{40}$")
_DTYPE_BYTES = {
    "F64": 8,
    "F32": 4,
    "F16": 2,
    "BF16": 2,
    "I64": 8,
    "I32": 4,
    "I16": 2,
    "I8": 1,
    "U64": 8,
    "U32": 4,
    "U16": 2,
    "U8": 1,
    "BOOL": 1,
}
_ALLOWED_NAMES = {
    "model.safetensors.index.json", "config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json",
    "vocab.json", "merges.txt", "chat_template.jinja", "special_tokens_map.json", "README.md",
}  # fmt: skip
_ALLOWED_GLOBS = ("*.safetensors", "LICENSE*", "NOTICE*")
_FORBIDDEN_GLOBS = ("*.bin", "*.pt", "*.pth", "*.pkl", "*.pickle", "*.ckpt", "*.py")
_CARD_COPY_MAX = 4 << 20
_CELLS = ("declaration", "import", "forward", "roundtrip", "equipment", "license")
_OPTIONAL_DECL = ("arch", "chat_template", "thinking", "released", "license")


# ══════════ 작은 도우미 ══════════


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha_range(p: Path, start: int, end: int) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        f.seek(start)
        left = end - start
        while left > 0:
            buf = f.read(min(8 << 20, left))
            if not buf:
                break
            h.update(buf)
            left -= len(buf)
    return h.hexdigest()


def _read_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def mem_available_bytes() -> int | None:
    try:
        for ln in Path("/proc/meminfo").read_text().splitlines():
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) * 1024
    except (OSError, ValueError):
        return None
    return None


def has_chat_template(files: dict[str, Path]) -> bool:
    if "chat_template.jinja" in files and files["chat_template.jinja"].stat().st_size > 0:
        return True
    try:
        v = _read_json(files["tokenizer_config.json"]).get("chat_template")
    except (OSError, ValueError, KeyError):
        return False
    return bool(v)


def eos_token_string(files: dict[str, Path]) -> str | None:
    try:
        eos = _read_json(files["tokenizer_config.json"]).get("eos_token")
    except (OSError, ValueError, KeyError):
        return None
    if isinstance(eos, dict):
        eos = eos.get("content")
    return eos if isinstance(eos, str) else None


def snapshot_of(repo: str, revision: str) -> Path:
    from huggingface_hub import constants  # noqa: PLC0415 — 호출 때 읽음(시험이 캐시 위치를 바꿀 수 있게)

    return (
        Path(constants.HF_HUB_CACHE)
        / ("models--" + repo.replace("/", "--"))
        / "snapshots"
        / revision
    )


def receipt_vs_cache(rc: dict[str, Any], snap: Path) -> list[str]:
    """영수증의 파일이 그 revision 스냅숏에 모두 있고 크기·sha256 이 같은지(처음부터 다시 셈)."""
    probs = []
    for r in rc.get("files") or []:
        p = snap / r["path"]
        if not p.is_file():
            probs.append(f"{r['path']} 없음")
        elif p.stat().st_size != r["size"] or _sha_file(p) != r["sha256"]:
            probs.append(f"{r['path']} 의 크기·sha256 이 영수증과 다름")
    return probs


# ══════════ safetensors 머리(독립 구현) ══════════


def _headers(model_dir: Path) -> dict[str, tuple[str, tuple[int, ...], Path, int, int]]:
    """디렉터리 최상위 *.safetensors 의 {이름: (dtype, 모양, 파일, 절대 시작, 절대 끝)}."""
    out: dict[str, tuple[str, tuple[int, ...], Path, int, int]] = {}
    for f in sorted(model_dir.glob("*.safetensors")):
        with open(f, "rb") as fh:
            n = int.from_bytes(fh.read(8), "little")
            head = json.loads(fh.read(n))
        for name, v in head.items():
            if name != "__metadata__":
                a, b = v["data_offsets"]
                out[name] = (v["dtype"], tuple(v["shape"]), f, 8 + n + a, 8 + n + b)
    return out


def _numel(shape: tuple[int, ...]) -> int:
    return math.prod(shape)


# ══════════ 체크포인트 선택 키 모양(types checkpoint_hf checks 의 meta_shape) ══════════


def optional_key_problems(meta: dict[str, Any]) -> list[str]:
    probs: list[str] = []
    if "declaration" in meta:
        d = meta["declaration"]
        if not (isinstance(d, dict) and set(d) == set(_OPTIONAL_DECL)):
            probs.append(f"checkpoint.meta_shape: declaration 키가 {_OPTIONAL_DECL} 가 아님: {d!r}")
        else:
            if d["chat_template"] not in ("from_tokenizer", "none", None):
                probs.append(
                    f"checkpoint.meta_shape: declaration.chat_template = {d['chat_template']!r}"
                )
            th = d["thinking"]
            if th is not None and not (
                isinstance(th, dict) and set(th) == {"default", "off_method", "off_value"}
            ):
                probs.append(
                    "checkpoint.meta_shape: declaration.thinking 은 {default, off_method, off_value}"
                )
            elif isinstance(th, dict):
                if th["default"] not in ("on", "off", "none", None):
                    probs.append(
                        f"checkpoint.meta_shape: declaration.thinking.default = {th['default']!r}"
                    )
                if th["off_method"] not in ("template_kwarg", "system_prompt", "none", None):
                    probs.append(
                        f"checkpoint.meta_shape: declaration.thinking.off_method = {th['off_method']!r}"
                    )
    if "source" in meta:
        s = meta["source"]
        if not (isinstance(s, dict) and set(s) == {"repo", "revision", "receipt"}):
            probs.append(
                f"checkpoint.meta_shape: source 키가 {{repo, revision, receipt}} 가 아님: {s!r}"
            )
    if "text_body" in meta:
        t = meta["text_body"]
        keys = {
            "adapter",
            "params_total",
            "params_text",
            "params_dropped",
            "dropped_patterns",
            "renamed",
        }
        if not (isinstance(t, dict) and set(t) == keys):
            probs.append(f"checkpoint.meta_shape: text_body 키가 {sorted(keys)} 가 아님")
        elif not all(
            isinstance(t[k], int) and not isinstance(t[k], bool) and t[k] >= 0
            for k in ("params_total", "params_text", "params_dropped")
        ):
            probs.append("checkpoint.meta_shape: text_body 의 매개변수 수가 0 이상 정수가 아님")
        elif t["params_total"] != t["params_text"] + t["params_dropped"]:
            probs.append(
                "checkpoint.meta_shape: text_body.params_total ≠ params_text + params_dropped"
            )
    if "bos" in meta:
        b = meta["bos"]
        keys = {"prefix_ids", "add_bos_token", "conflict"}
        # 선택 칸 source(봉인 예외 D2-0716 ②) — 채팅 틀 머리에서 접두를 얻은 때만, 그때 접두는 비지 않음
        if not (
            isinstance(b, dict)
            and set(b) in (keys, keys | {"source"})
            and isinstance(b["prefix_ids"], list)
            and isinstance(b["conflict"], bool)
        ):
            probs.append(
                f"checkpoint.meta_shape: bos 는 {{prefix_ids(목록), add_bos_token, conflict(bool)}}: {b!r}"
            )
        elif "source" in b and not (b["source"] == probes.BOS_SOURCE_TEMPLATE and b["prefix_ids"]):
            probs.append(
                f"checkpoint.meta_shape: bos.source 는 {probes.BOS_SOURCE_TEMPLATE!r} 이고 prefix_ids 가 비지 않을 때만: {b!r}"
            )
    if "roundtrip" in meta:
        r = meta["roundtrip"]
        keys = {"probes", "tol_ref", "max_ref_diff", "reload_exact", "nll_ratio"}
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731
        # 선택 칸 probes.NLL_EXEMPT_KEY(봉인 예외 D2-0675) — 판정에서 뺀 때만 있음
        if not (isinstance(r, dict) and set(r) in (keys, keys | {probes.NLL_EXEMPT_KEY})):
            probs.append(f"checkpoint.meta_shape: roundtrip 키가 {sorted(keys)} 가 아님")
        elif not (
            isinstance(r["probes"], str)
            and isinstance(r["reload_exact"], bool)
            and num(r["nll_ratio"])
            and all(v is None or num(v) for v in (r["tol_ref"], r["max_ref_diff"]))
        ):
            probs.append(f"checkpoint.meta_shape: roundtrip 값의 모양이 맞지 않음: {r!r}")
        elif probes.NLL_EXEMPT_KEY in r and not (
            r[probes.NLL_EXEMPT_KEY] == probes.NLL_EXEMPT_REASON
            and probes.nll_exempt("instruct", r["max_ref_diff"], r["tol_ref"])
            and not r["nll_ratio"] < probes.NLL_RATIO_MAX
        ):
            probs.append(
                f"checkpoint.meta_shape: roundtrip.{probes.NLL_EXEMPT_KEY} 는 ③-a 를 통과하고 손실 비율 ≥ {probes.NLL_RATIO_MAX} 일 때만, 사유 글은 도구 상수: {r!r}"
            )
    return probs


def license_present_problems(art: Path) -> list[str]:
    lic = art / "tokenizer" / "LICENSE"
    if lic.is_file() and lic.stat().st_size > 0:
        return []
    try:
        absent = _read_json(art / "tokenizer-audit.json").get("license_file") == "absent"
    except (OSError, ValueError):
        absent = False
    if absent:  # 가중치를 들인 저장소에 LICENSE 파일이 없었음 — 반입이 그렇게 적음(라이선스는 영수증 card·gate 칸 ⑥ 이 봄)
        return []
    return [
        "ckpt.license_present: tokenizer/LICENSE 가 없거나 비었음(Apache-2.0 고지 의무 — 공통 §A9)"
    ]


# ══════════ 영수증 ══════════


def receipt_problems(art: Path) -> list[str]:
    """types model_receipt checks·requires + ckpt.receipt_files_recount·ckpt.receipt_no_pickle_no_code·ckpt.receipt_card_copied."""
    try:
        rc = _read_json(art / "receipt.json")
    except (OSError, ValueError) as e:
        return [f"receipt.shape: receipt.json 을 읽지 못함 — {e}"]
    probs: list[str] = []
    keys = ("repo", "revision", "files", "card", "license_files", "config", "dtype_bytes_total")
    if not isinstance(rc, dict) or set(rc) != set(keys):
        return [f"receipt.shape: receipt.json 의 키가 {keys} 가 아님"]
    files = rc["files"]
    if not isinstance(files, list) or not files:
        return ["receipt.shape: files 가 비었음"]
    paths = [f.get("path") if isinstance(f, dict) else None for f in files]
    if len(set(paths)) != len(paths) or None in paths:
        probs.append("receipt.shape: files 의 path 가 중복이거나 없음")
    for f in files:
        if not isinstance(f, dict) or set(f) != {"path", "size", "sha256", "lfs_sha256"}:
            probs.append(
                f"receipt.shape: files 항목의 키가 {{path,size,sha256,lfs_sha256}} 가 아님: {f!r}"
            )
            continue
        if not (isinstance(f["size"], int) and not isinstance(f["size"], bool) and f["size"] >= 0):
            probs.append(f"receipt.shape: {f['path']} 의 size 가 0 이상 정수가 아님")
        if not (isinstance(f["sha256"], str) and _HEX64.match(f["sha256"])):
            probs.append(f"receipt.shape: {f['path']} 의 sha256 이 소문자 hex 64자가 아님")
        if f["lfs_sha256"] is not None and not (
            isinstance(f["lfs_sha256"], str) and _HEX64.match(f["lfs_sha256"])
        ):
            probs.append(f"receipt.shape: {f['path']} 의 lfs_sha256 이 null 이거나 hex 64자여야 함")
    if not (isinstance(rc["revision"], str) and _REV40.match(rc["revision"])):
        probs.append(
            f"receipt.revision_pinned: revision 이 40자리 소문자 16진 커밋 해시가 아님: {rc['revision']!r}"
        )
    # requires(소비자 ckpt import·gate)
    cfg = rc["config"]
    if not any(str(p).endswith(".safetensors") for p in paths):
        probs.append("receipt.consumer_fields: files 에 safetensors 가 없음")
    if not (isinstance(cfg, dict) and isinstance(cfg.get("custom_code"), bool)):
        probs.append("receipt.consumer_fields: config.custom_code 가 bool 이 아님")
    if not isinstance(rc["license_files"], list):
        probs.append("receipt.consumer_fields: license_files 가 목록이 아님")
    v = rc["dtype_bytes_total"]
    if not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
        probs.append("receipt.consumer_fields: dtype_bytes_total 이 0 이상 정수가 아님")
    if probs:
        return probs
    # ckpt.receipt_no_pickle_no_code
    for p in paths:
        ok = p in _ALLOWED_NAMES or any(fnmatch.fnmatchcase(p, g) for g in _ALLOWED_GLOBS)
        if "/" in p or not ok or any(fnmatch.fnmatchcase(p, g) for g in _FORBIDDEN_GLOBS):
            probs.append(f"ckpt.receipt_no_pickle_no_code: 받으면 안 되는 꼴의 파일 {p}")
    # ckpt.receipt_files_recount — 캐시의 그 revision 디렉터리에서 처음부터 다시 셈(실행이 적은 값을 읽지 않음)
    snap = snapshot_of(rc["repo"], rc["revision"])
    if not snap.is_dir():
        probs.append(
            f"ckpt.receipt_files_recount: HF 캐시에 {rc['repo']}@{rc['revision'][:12]} 스냅숏이 없어 다시 셈하지 못함"
        )
    else:
        probs += [f"ckpt.receipt_files_recount: {x}" for x in receipt_vs_cache(rc, snap)]
        total = sum(f["size"] for f in files if f["path"].endswith(".safetensors"))
        if total != rc["dtype_bytes_total"]:
            probs.append(
                f"ckpt.receipt_files_recount: dtype_bytes_total {rc['dtype_bytes_total']} ≠ safetensors 크기 합 {total}"
            )
    # ckpt.receipt_card_copied
    by = {f["path"]: f for f in files}
    for p, f in sorted(by.items()):
        want = p in ("README.md", "config.json") or fnmatch.fnmatchcase(p, "LICENSE*")
        if not want or f["size"] > _CARD_COPY_MAX:
            continue
        c = art / "card" / p
        if not c.is_file():
            probs.append(f"ckpt.receipt_card_copied: card/{p} 가 없음")
        elif _sha_file(c) != f["sha256"]:
            probs.append(f"ckpt.receipt_card_copied: card/{p} 의 sha256 이 영수증과 다름")
    return probs


# ══════════ 체크포인트(독립 재셈) ══════════


def _root_path(out: Path, ref: Any) -> Path:
    return resolve_ref_path(input_root(out), ref.path)


def checkpoint_independent_problems(art: Path, params: CkptParams | None, out: Path) -> list[str]:
    """ckpt.reinit_matches(무작위 초기화) · ckpt.params_recount · ckpt.weights_bytes_equal · ckpt.forward_recomputes(가중치를 들인 kind)."""
    meta = _read_json(art / "checkpoint.json")
    probs: list[str] = []
    init = meta.get("init") or {}
    if init.get("mode") == "random":
        probs += _reinit_problems(art, params)
        probs += _forward_problems(
            art, meta, None, adapters.get(meta.get("arch")), params, pretrained=False
        )
        return probs
    tb = meta.get("text_body")
    if params is None or params.approved_receipt is None or not isinstance(tb, dict):
        return [
            "ckpt.params_recount: 가중치를 들인 체크포인트에 receipt 참조·text_body 가 없어 다시 셈하지 못함"
        ]
    adapter = adapters.get(tb.get("adapter"))
    if adapter is None:
        return [f"ckpt.params_recount: 어댑터 표에 없는 이름 {tb.get('adapter')!r}"]
    try:
        rc = _read_json(_root_path(out, params.approved_receipt) / "receipt.json")
    except (OSError, ValueError) as e:
        return [f"ckpt.params_recount: 영수증을 읽지 못함 — {e}"]
    snap = snapshot_of(rc["repo"], rc["revision"])
    if not snap.is_dir():
        return [
            f"ckpt.params_recount: HF 캐시에 {rc['repo']}@{rc['revision'][:12]} 스냅숏이 없어 다시 셈하지 못함"
        ]
    src = _headers(snap)
    dst = _headers(art / "model")
    drops = [re.compile(x) for x in tb["dropped_patterns"]]
    renames = [tuple(x) for x in tb["renamed"]]

    def new_name(n: str) -> str:
        for old, new in renames:
            if n.startswith(old):
                return new + n[len(old) :]
        return n

    kept = {new_name(n): n for n in src if not any(d.match(n) for d in drops)}
    if set(kept) != set(dst):
        probs.append(
            f"ckpt.params_recount: 스냅숏에서 다시 나눈 남김 이름과 산출물 가중치 이름이 다름 — 빠짐 {sorted(set(kept) - set(dst))[:3]}, 남음 {sorted(set(dst) - set(kept))[:3]}"
        )
        return probs
    total = sum(_numel(v[1]) for v in src.values())
    text = sum(_numel(v[1]) for v in dst.values())
    want = (tb["params_total"], tb["params_text"], tb["params_dropped"])
    got = (total, text, total - text)
    if want != got:
        probs.append(
            f"ckpt.params_recount: text_body 의 (전체·몸통·뗀 수) {want} ≠ 머리에서 다시 센 {got}"
        )
    if meta.get("params") != text:
        probs.append(
            f"ckpt.params_recount: checkpoint.json params {meta.get('params')} ≠ 머리에서 센 {text}"
        )
    # 바이트가 변환 없이 그대로인가(텐서마다 sha256)
    bad = []
    for nn, on in sorted(kept.items()):
        d, s = dst[nn], src[on]
        if (
            d[0] != s[0]
            or d[1] != s[1]
            or _sha_range(d[2], d[3], d[4]) != _sha_range(s[2], s[3], s[4])
        ):
            bad.append(nn)
    if bad:
        probs.append(
            f"ckpt.weights_bytes_equal: 스냅숏과 바이트가 다른 텐서 {len(bad)}개(앞 5: {bad[:5]})"
        )
    probs += _forward_problems(art, meta, snap, adapter, params, pretrained=True)
    return probs


def _reinit_problems(art: Path, params: CkptParams | None) -> list[str]:
    """ckpt.reinit_matches — 같은 시드로 다시 만든 bf16 가중치의 digest = 저장한 가중치의 digest(작은 모델이라 전수)."""
    from .engines import hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약) — 재현성(같은 시드 → 같은 바이트) 검사라 생산 함수를 부름

    if params is None or params.model.dims is None or params.model.init_seed is None:
        return ["ckpt.reinit_matches: 재검사에 쓸 dims·init_seed 를 읽지 못함"]
    audit = _read_json(art / "tokenizer-audit.json")
    want = hf.reinit_digest(
        params.model.arch or "",
        params.model.dims,
        vocab_size=audit["vocab_size"],
        eos_id=audit["eos_id"],
        seed=params.model.init_seed,
    )
    got = hf.tensor_digest(hf.saved_state(art / "model"))
    return (
        []
        if want == got
        else [f"ckpt.reinit_matches: 같은 시드로 다시 만든 가중치 {want[:12]} ≠ 저장본 {got[:12]}"]
    )


def _forward_problems(
    art: Path,
    meta: dict[str, Any],
    snap: Path | None,
    adapter: adapters.Adapter | None,
    params: CkptParams | None,
    *,
    pretrained: bool,
) -> list[str]:
    """ckpt.forward_recomputes — 산출물과 원 스냅숏을 다시 올려 ③-a·④·기준 손실을 셈하고 기록 값과 맞대어 봄."""
    rt = meta.get("roundtrip")
    if not isinstance(rt, dict):
        return ["ckpt.forward_recomputes: checkpoint.json 에 roundtrip 기록이 없음"]
    if adapter is None:
        return [f"ckpt.forward_recomputes: 어댑터 표에 없는 구조 {meta.get('arch')!r}"]
    from .engines import verify_hf  # noqa: PLC0415 — 엔진 모듈(함수 안 import 규약)

    # 봉인 예외(D2-0716 ②): 접두는 기록을 읽지 않고 산출 tokenizer/ 파일 + params 의 kind·chat_template 로 두 단계 규칙을 다시 풂(③-a·몸통·④ 같은 접두)
    want: tuple[list[int], str | None] | None = None
    if pretrained:
        try:
            want = probes.bos_prefix_rule(art / "tokenizer", *_kind_template(params))
        except probes.BosRenderError as e:
            return [f"ckpt.forward_recomputes: {e}"]
    drop = (
        list(adapter.drop)
        if not pretrained
        else list((meta.get("text_body") or {}).get("dropped_patterns") or [])
    )
    r = verify_hf.recompute(
        text_class=adapter.text_class,
        reference_class=adapter.reference_class if pretrained else None,
        model_dir=art / "model",
        snapshot=snap,
        tokenizer_json=art / "tokenizer" / "tokenizer.json",
        drop_patterns=drop,
        prefix=None if want is None else want[0],
    )
    probs = [f"ckpt.forward_recomputes: {x}" for x in r["load_problems"]]
    if not r["reload_exact"]:
        probs.append("ckpt.forward_recomputes: 다시 센 ④ 왕복이 비트까지 같지 않음")
    if rt["reload_exact"] is not True:
        probs.append(f"ckpt.forward_recomputes: 기록된 reload_exact = {rt['reload_exact']!r}")
    if pretrained:
        if r["max_ref_diff"] is None or not r["max_ref_diff"] <= probes.TOL_REF:
            probs.append(
                f"ckpt.forward_recomputes: 다시 센 ③-a 최대 차이 {r['max_ref_diff']} > {probes.TOL_REF}"
            )
        if (
            rt["max_ref_diff"] is None
            or abs(rt["max_ref_diff"] - (r["max_ref_diff"] or 0.0)) > probes.RECOMPUTE_ABS
        ):
            probs.append(
                f"ckpt.forward_recomputes: 기록된 max_ref_diff {rt['max_ref_diff']} ≠ 다시 센 {r['max_ref_diff']}"
            )
        # 봉인 예외(D2-0675): 지시 모델이 다시 센 ③-a 를 통과하면 기준 손실 범위는 기록만 — 그때 기록에 사유 칸이 있어야 하고, 아니면 없어야 함
        kind = params.model.kind if params is not None else None
        exempt = probes.nll_exempt(kind, r["max_ref_diff"], probes.TOL_REF) and not (
            r["nll_ratio"] < probes.NLL_RATIO_MAX
        )
        if not r["nll_ratio"] < probes.NLL_RATIO_MAX and not exempt:
            probs.append(
                f"ckpt.forward_recomputes: 다시 센 기준 손실 비율 {r['nll_ratio']:.3f} ≥ {probes.NLL_RATIO_MAX}"
            )
        if (probes.NLL_EXEMPT_KEY in rt) is not exempt:
            probs.append(
                f"ckpt.forward_recomputes: 기록의 {probes.NLL_EXEMPT_KEY} 유무({probes.NLL_EXEMPT_KEY in rt})가 다시 푼 판정 제외({exempt} — kind {kind!r})와 다름"
            )
    if abs(rt["nll_ratio"] - r["nll_ratio"]) > probes.RECOMPUTE_ABS:
        probs.append(
            f"ckpt.forward_recomputes: 기록된 nll_ratio {rt['nll_ratio']} ≠ 다시 센 {r['nll_ratio']}"
        )
    if rt.get("probes") != probes.PROBES_VERSION or (
        pretrained and rt.get("tol_ref") != probes.TOL_REF
    ):
        probs.append(
            f"ckpt.forward_recomputes: 기록된 확인 문장 판·허용 오차({rt.get('probes')}, {rt.get('tol_ref')})가 도구 상수와 다름"
        )
    bos = meta.get("bos")
    if isinstance(bos, dict):
        if want is None:
            want = probes.bos_prefix_rule(art / "tokenizer", None, None)  # ⓐ 만(빈 문자열 인코딩)
        prefix, source = want
        if bos["prefix_ids"] != prefix:
            probs.append(
                f"ckpt.forward_recomputes: 기록된 BOS 접두 {bos['prefix_ids']} ≠ 빈 문자열 인코딩 {prefix}"
                if source is None
                else f"ckpt.forward_recomputes: 기록된 BOS 접두 {bos['prefix_ids']} ≠ 채팅 틀 머리에서 다시 센 {prefix}"
            )
        if bos.get("source") != source:
            probs.append(
                f"ckpt.forward_recomputes: 기록된 bos.source {bos.get('source')!r} ≠ 두 단계 규칙으로 다시 푼 출처 {source!r}"
            )
        probs += bos_audit_problems(art, want, "ckpt.forward_recomputes")
    return probs


def _kind_template(params: CkptParams | None) -> tuple[str | None, str | None]:
    return (params.model.kind, params.model.chat_template) if params is not None else (None, None)


def bos_audit_problems(art: Path, want: tuple[list[int], str | None], check: str) -> list[str]:
    """tokenizer-audit.json 의 선택 칸 bos_prefix 유무·값 = 두 단계 규칙으로 다시 센 값(봉인 예외 D2-0716 ② — 틀 머리일 때만 칸)."""
    try:
        audit = _read_json(art / "tokenizer-audit.json")
    except (OSError, ValueError) as e:
        return [f"{check}: tokenizer-audit.json 을 읽지 못함 — {e}"]
    prefix, source = want
    expect = None if source is None else {"prefix_ids": list(prefix), "source": source}
    got = audit.get(probes.BOS_PREFIX_KEY) if isinstance(audit, dict) else None
    if got != expect:
        return [
            f"{check}: tokenizer-audit.json {probes.BOS_PREFIX_KEY} = {got!r} ≠ 두 단계 규칙으로 다시 센 {expect!r}"
        ]
    return []


def tokenizer_bos_problems(art: Path, params: CkptParams | None) -> list[str]:
    """토크나이저 산출 postcheck — audit bos_prefix 칸 유무·값을 산출 tokenizer/ 파일 + params 의 kind·chat_template 로 다시 셈.

    단독 재검사(params 없음 — 토크나이저 정체성에는 kind 가 없음)는 칸이 있을 때만, 칸을 쓸 수 있는 유일한 조건(instruct·from_tokenizer)으로 다시 셈."""
    if params is None:
        try:
            audit = _read_json(art / "tokenizer-audit.json")
        except (OSError, ValueError):
            return []  # tokenizer.audit_shape 가 따로 보고
        if not (isinstance(audit, dict) and probes.BOS_PREFIX_KEY in audit):
            return []
        kind, template = "instruct", "from_tokenizer"
    else:
        kind, template = _kind_template(params)
    try:
        want = probes.bos_prefix_rule(art / "tokenizer", kind, template)
    except probes.BosRenderError as e:
        return [f"tokenizer.audit_shape: {e}"]
    except ImportError as e:
        return [f"tokenizer.audit_shape: 라이브러리가 없어 BOS 접두를 다시 세지 못함 — {e}"]
    except Exception as e:  # noqa: BLE001 — tokenizers 는 Exception 만 던짐(파일 꼴이 깨짐)
        return [f"tokenizer.audit_shape: BOS 접두를 다시 세지 못함 — {e}"]
    return bos_audit_problems(art, want, "tokenizer.audit_shape")


# ══════════ 관문(독립 재셈) ══════════


def gate_problems(art: Path, params: CkptParams | None, out: Path) -> list[str]:
    """types model_gate checks(gate.shape·gate.pass_consistent) + ckpt.gate_recompute(⑤⑥ 을 체크포인트·영수증·파라미터에서 다른 함수로 다시 계산)."""
    try:
        g = _read_json(art / "gate.json")
    except (OSError, ValueError) as e:
        return [f"gate.shape: gate.json 을 읽지 못함 — {e}"]
    probs: list[str] = []
    if not isinstance(g, dict) or set(g) != {"name", "use", "cells", "pass"}:
        return ["gate.shape: gate.json 의 키가 {name, use, cells, pass} 가 아님"]
    cells = g["cells"]
    if not (
        isinstance(cells, list)
        and [c.get("cell") if isinstance(c, dict) else None for c in cells] == list(_CELLS)
    ):
        return [f"gate.shape: cells 가 {list(_CELLS)} 여섯 칸을 이 순서로 하나씩 가지지 않음"]
    for c in cells:
        if (
            set(c) != {"cell", "ok", "reason", "values"}
            or c["ok"] not in (True, False, None)
            or not isinstance(c["values"], dict)
        ):
            probs.append(
                f"gate.shape: 칸 {c.get('cell')} 의 꼴이 {{cell, ok(true|false|null), reason, values}} 가 아님"
            )
        elif c["ok"] is not True and not (isinstance(c["reason"], str) and c["reason"].strip()):
            probs.append(f"gate.shape: 칸 {c['cell']} 은 ok 가 true 가 아닌데 이유가 비었음")
    if probs:
        return probs
    oks = [c["ok"] for c in cells]
    want_pass = (
        False if any(o is False for o in oks) else (None if any(o is None for o in oks) else True)
    )
    if g["pass"] is not want_pass:
        probs.append(
            f"gate.pass_consistent: pass = {g['pass']!r} 인데 칸 ok {oks} 에서 나오는 값은 {want_pass!r}"
        )
    if params is None or params.imported_checkpoint is None or params.approved_receipt is None:
        return [*probs, "ckpt.gate_recompute: 재검사에 쓸 imported·receipt 참조를 읽지 못함"]
    try:
        meta = _read_json(_root_path(out, params.imported_checkpoint) / "checkpoint.json")
        rc = _read_json(_root_path(out, params.approved_receipt) / "receipt.json")
    except (OSError, ValueError) as e:
        return [*probs, f"ckpt.gate_recompute: 입력을 읽지 못함 — {e}"]
    by = {c["cell"]: c for c in cells}
    # ⑤ 장비 — 입력 체크포인트의 model/ 머리에서 저장 매개변수를 다시 세고 식을 다르게 풀어 맞대어 봄
    hdr = _headers(_root_path(out, params.imported_checkpoint) / "model")
    stored = sum(_numel(v[1]) for v in hdr.values())
    eq = by["equipment"]
    if eq["values"].get("params_text") != stored:
        probs.append(
            f"ckpt.gate_recompute: 장비 칸의 params_text {eq['values'].get('params_text')} ≠ 체크포인트 머리에서 다시 센 {stored}"
        )
    h = params.headroom_share
    if h is None:
        want_eq: bool | None = None
    else:
        want_eq = (params.gpus or 0) * (params.gpu_memory_gb or 0) * 1e9 * (1 - h) >= stored * 16
    if eq["ok"] is not want_eq:
        probs.append(
            f"ckpt.gate_recompute: 장비 칸 ok = {eq['ok']!r} 인데 식으로 다시 풀면 {want_eq!r}"
        )
    if h is not None and abs(eq["values"].get("state_gb", -1) - stored * 16 / 1e9) > 1e-6:
        probs.append(
            f"ckpt.gate_recompute: 장비 칸 state_gb {eq['values'].get('state_gb')} ≠ 다시 센 {stored * 16 / 1e9}"
        )
    # ⑥ 라이선스
    decl = meta.get("declaration") or {}
    declared = decl.get("license")
    card = (rc.get("card") or {}).get("license")
    allowed = {a.casefold() for a in params.allowed_licenses or []}
    d = (declared or "").strip().casefold()
    want_lic = (
        bool(d)
        and not re.search(r"(?i)(?:^|[\s()])(?:or|and|with)(?:$|[\s()])", declared or "")
        and d in allowed
        and (card is None or card.casefold() == d)
    )
    if by["license"]["ok"] is not want_lic:
        probs.append(
            f"ckpt.gate_recompute: 라이선스 칸 ok = {by['license']['ok']!r} 인데 다시 풀면 {want_lic!r}"
        )
    # ①~④ — 체크포인트 기록에서 다시 판정
    rt = meta.get("roundtrip") or {}
    diff, tol = rt.get("max_ref_diff"), rt.get("tol_ref")
    want_fwd = None if diff is None or tol is None else diff <= tol
    if by["forward"]["ok"] is not want_fwd:
        probs.append(
            f"ckpt.gate_recompute: 순전파 칸 ok = {by['forward']['ok']!r} 인데 기록에서 다시 풀면 {want_fwd!r}"
        )
    ratio = rt.get("nll_ratio")
    kind = params.model.kind if params is not None else None
    # 봉인 예외(D2-0675): 기록에 판정 제외 사유가 있으면 지시 모델·③-a 통과여야 하고 그때 손실 범위는 판정에 쓰지 않음
    exempt = probes.NLL_EXEMPT_KEY in rt
    if exempt and not probes.nll_exempt(kind, diff, tol):
        probs.append(
            f"ckpt.gate_recompute: 체크포인트 기록에 {probes.NLL_EXEMPT_KEY} 가 있는데 kind {kind!r}·③-a({diff}, {tol})가 판정 제외 조건이 아님"
        )
    want_rt = (
        None
        if ratio is None or rt.get("reload_exact") is None
        else (
            rt["reload_exact"] is True
            and (ratio < probes.NLL_RATIO_MAX or (exempt and probes.nll_exempt(kind, diff, tol)))
        )
    )
    if by["roundtrip"]["ok"] is not want_rt:
        probs.append(
            f"ckpt.gate_recompute: 왕복 칸 ok = {by['roundtrip']['ok']!r} 인데 기록에서 다시 풀면 {want_rt!r}"
        )
    if (by["declaration"]["ok"] is True) != isinstance(meta.get("declaration"), dict):
        probs.append("ckpt.gate_recompute: 선언 칸 ok 가 체크포인트의 declaration 유무와 다름")
    if (by["import"]["ok"] is True) != isinstance(meta.get("text_body"), dict):
        probs.append("ckpt.gate_recompute: 반입 칸 ok 가 체크포인트의 text_body 유무와 다름")
    return probs
