# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N806, T201 — 모듈 한두 글자 별칭 · 계약 기호 R(걸음당 기록 수) · 명령 줄 출력
"""sft 의 학습 없는 읽기 전용 명령 셋(docs/tools/sft.md §42.31 판 1.1·1.3 · §42.32 — 구현 회차 S-full). CPU · GPU·가중치 없음.

- `split`(산출 역할 partition · 타입 sft_split): 교사 혼합 하나 → 학습·검증 공통 분할. 규칙 sft-val-1 = 몫 표집 뒤 기록을
  sha256("pmodel-sft-val-1|<id>") 오름차순으로 세워 끝 ⌈val_share × N⌉ 개가 검증(길이·토크나이저와 무관 — 방식·모델과 독립).
  files: split.json{rule, records_content_id, records_share, val_share, n{in, train, val}, train_ids_sha256, val_ids_sha256} · val_ids.json(정렬 id — 글 없음).
  records_share 는 1.0 만 구현(분할 명령에 시드가 없어 1.0 미만 몫 표집을 학습 run 의 표집 sha256("<seed>:pick:<id>")과 맞출 수 없음 — 계약 질문).
- `trained-ids`(산출 역할 ids · 타입 sft_trained_ids — 칸 정본 §42.32): 학습 run 의 trace(+ 그 run 의 records·init(·chat_source·split), 선택 checkpoint)로
  그 run 의 기록 고르기를 **같은 함수로 다시 셈**(몫 표집 → 분할의 검증 빼기 → 학습 렌더 토큰 수 → 길이 초과 빼기 = 학습 가능 집합 → sft-order-1 바퀴 순서 →
  셈한 걸음(저장점 걸음 또는 trace 마지막 걸음)까지 든 id = 실제 학습 집합). trace data_order.json·trace.jsonl 의 걸음별 토큰과 어긋나면 산출 없이 reconstruct_mismatch.
  학습 run 은 건드리지 않음(D2-0048).
- `compare-ids`(산출 역할 compare · 타입 sft_ids_compare): 두 sft_trained_ids 의 lists/* 로 양방향 집합 차 수(규칙 ids-cmp-1 — 「비교 주의」 = 실제 학습 양방향 차 합 ÷
  학습 가능 합집합 > 0.01, 표시만). measure sft.ids_compare(같은 값).

식별자 집합 해시 = 정렬(코드포인트 순) id 를 \\n 으로 이은 UTF-8 의 sha256 16진(data.ids_sha). 세 산출 모두 같은 입력 → 같은 바이트(결정적).
"""

from __future__ import annotations

import json
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from . import TOOL, checks, knobs
from . import chat as C
from . import data as D
from ._vendor import keyindex
from ._vendor import manifest as M
from .params import COMMAND_ACCEPTS, COMPARE_COMMAND, IDS_COMMAND, SPLIT_COMMAND, SftParams
from .runtime import (
    Fail,
    _find_dir,
    absolute_path_problems,
    common_artifact_problems,
    engine_status,
    input_root,
    machine_roots,
    peak_rss_mb,
    revoked_problems,
    rights_min,
    rights_of,
    sample_problem,
    write_json,
)

SPLIT_ROLE = "partition"
IDS_ROLE = "ids"
CMP_ROLE = "compare"
ROLE_OF = {SPLIT_COMMAND: SPLIT_ROLE, IDS_COMMAND: IDS_ROLE, COMPARE_COMMAND: CMP_ROLE}
SPLIT_TYPE = "sft_split"
TRACE_TYPE = "sft_trace"
IDS_TYPE = "sft_trained_ids"
#: checkpoint 입력이 받는 타입(§42.32 — final·epoch_point·point 의 checkpoint_native · train-adapter 의 lora_adapter). tool.toml 은 역할당 타입 하나라
#: checkpoint_native 로 선언(spine 경로) — lora_adapter 는 도구 단독 실행에서만 받음(계약 질문 · 구현 기록 §42.33)
CHECKPOINT_TYPES = ("checkpoint_native", "lora_adapter")
CHECKPOINT_ROLES = ("final", "epoch_point", "point", "adapter")
IDS_RULE = "ids-1"
CMP_RULE = "ids-cmp-1"
#: 「비교 주의」 문턱(설계 상수 — §42.31 판 1.3: 실제 학습 양방향 차 합 ÷ 학습 가능 합집합 > 이 값이면 flag — 표시만, 막지 않음)
CAUTION_SHARE = 0.01
SPLIT_KEYS = (
    "rule",
    "records_content_id",
    "records_share",
    "val_share",
    "n",
    "train_ids_sha256",
    "val_ids_sha256",
)
IDS_KEYS = (
    "rule",
    "run",
    "checkpoint",
    "steps",
    "records_content_id",
    "init_content_id",
    "split_content_id",
    "counts",
    "hashes",
    "by_bucket",
)
COUNT_KEYS = ("picked", "val", "eligible", "too_long", "trained", "never_trained", "val_scored")
HASH_KEYS = (
    "eligible_ids_sha256",
    "trained_ids_sha256",
    "epoch_trained_ids_sha256",
    "val_scored_ids_sha256",
)
LISTS = ("eligible", "trained", "val_scored")
ROW_KEYS = ("id", "tokens", "loss_tokens", "bucket", "trained_times", "epochs")
RECORDS_FILE = "records.jsonl.zst"
#: records.jsonl.zst 압축(같은 내용 → 같은 바이트 — 수준 고정 · 스레드 없음 · 내용 크기 적음)
ZSTD_LEVEL = 3


def _json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _list_file(d: Path, name: str) -> Path:
    return d / "lists" / f"{name}.json"


def _write_list(d: Path, name: str, ids: list[str]) -> None:
    write_json(_list_file(d, name), sorted(ids), indent=None)


def _zst_rows(rows: list[dict[str, Any]]) -> bytes:
    import zstandard  # noqa: PLC0415 — train-hf 환경(샤드 읽기와 같은 의존)

    data = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for r in rows
    ).encode("utf-8")
    return zstandard.ZstdCompressor(level=ZSTD_LEVEL, write_content_size=True).compress(data)


def read_rows(d: Path) -> list[dict[str, Any]]:
    from .runtime import iter_jsonl_zst  # noqa: PLC0415

    return list(iter_jsonl_zst(d / RECORDS_FILE))


# ─────────────────────────────── 분할 산출 읽기(소비자 sft 학습 명령 · trained-ids 공용) ───────────────────────────────


def read_split(d: Path | None) -> tuple[dict[str, Any] | None, list[str] | None, list[str]]:
    """sft_split 산출 하나 → (split.json, 검증 id 목록, 문제). 꼴: 키 · rule = sft-val-1 · val_ids.json 이 정렬·중복 없음 ·
    sha256 = val_ids_sha256 · 수 = n.val. 학습 몫 해시는 records 가 있어야 다시 셈(생산자 사후 검사 split.disjoint_cover)."""
    if d is None:
        return None, None, ["분할 산출 자리가 없음"]
    try:
        doc = _json(d / "split.json")
        val = _json(d / "val_ids.json")
    except (OSError, ValueError) as e:
        return None, None, [f"split.json·val_ids.json 을 읽지 못함 — {e}"]
    probs = []
    miss = [k for k in SPLIT_KEYS if k not in doc]
    if miss:
        probs.append(f"split.json 키 없음 {miss}")
    elif doc["rule"] != D.VAL_RULE:
        probs.append(f"split.json rule {doc['rule']!r} ≠ {D.VAL_RULE}")
    if not isinstance(val, list) or any(not isinstance(x, str) for x in val):
        return doc, None, [*probs, "val_ids.json 이 문자열 목록이 아님"]
    if val != sorted(set(val)):
        probs.append("val_ids.json 이 정렬·중복 없는 목록이 아님")
    elif not miss and D.ids_sha(val) != doc["val_ids_sha256"]:
        probs.append("val_ids.json 의 sha256 이 split.json val_ids_sha256 과 다름")
    if not miss and (doc.get("n") or {}).get("val") != len(val):
        probs.append(
            f"split.json n.val {(doc.get('n') or {}).get('val')} ≠ val_ids.json {len(val)}"
        )
    return doc, val, probs


# ─────────────────────────────── 시작 전 검사 ───────────────────────────────


def _read(
    plan: checks.Plan, root: Path, role: str, ref: Any, types: tuple[str, ...]
) -> tuple[Path, dict[str, Any]] | None:
    try:
        d, m = checks._read_any(root, role, ref)
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return None
    if m.get("type") not in types:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"{role} 의 타입이 {m.get('type')!r} 입니다 — 받는 타입: {', '.join(types)}",
        )
        return None
    return d, m


def _body(d: Path) -> dict[str, Any]:
    return M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]


def _parents_map(m: dict[str, Any]) -> dict[str, str]:
    return {str(x.get("role")): str(x.get("content_id")) for x in m.get("parents") or []}


def _parents_key(m: dict[str, Any]) -> list[tuple[str, str]]:
    return sorted((str(x.get("role")), str(x.get("content_id"))) for x in m.get("parents") or [])


def renderer_for(src_dir: Path) -> tuple[Any, list[str]]:
    """학습 run 의 렌더러를 같은 규칙으로(checks.precheck 의 렌더러 준비와 같은 함수·같은 인자): 틀 출처의 공식 틀 → 틀 표 줄 · 선언 thinking · BOS 접두.
    출발·틀 출처 병합 규칙 차이 대조(㉳-나 (ⅱ) — alt_tok)는 쓴 기록을 바꾸지 않아 다시 하지 않음."""
    probs: list[str] = []
    try:
        meta = _json(src_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        return None, [f"틀 출처 checkpoint.json 을 읽지 못함 — {e}"]
    decl = meta.get("declaration") or {}
    official = C.official_template(src_dir / "tokenizer")
    if official is None:
        return None, ["틀 출처 토크나이저에 채팅 틀이 없음"]
    entry = C.marks_table()["entries"].get(C.sha256_text(official))
    if entry is None:
        return None, [f"채팅 틀(sha256 {C.sha256_text(official)[:12]})이 틀 표(tpl-marks-2)에 없음"]
    if C.thinking_kwargs(decl.get("thinking")) is None:
        return None, [f"생각 끄는 법 {(decl.get('thinking') or {}).get('off_method')!r} 미구현"]
    bp = (meta.get("bos") or {}).get("prefix_ids")
    try:
        rnd = C.Renderer(
            src_dir / "tokenizer",
            decl.get("thinking"),
            entry,
            bos_prefix=[int(x) for x in bp] if isinstance(bp, list) else None,
            always_bos=knobs.bos_twice(),
        )
    except (OSError, ValueError) as e:
        return None, [f"표시 틀을 준비하지 못함 — {e}"]
    return rnd, probs


def precheck(
    raw_params: dict[str, Any], out: Path, *, names: dict[str, str] | None = None, command: str
) -> checks.Plan:
    """split · trained-ids · compare-ids 의 시작 전 검사(tool.toml [precheck].items 의 일부): params.schema · params.command_fit · inputs.manifest ·
    inputs.types · inputs.not_sample(split 의 records 만) · edges.trace_inputs_same · edges.checkpoint_same_run · edges.split_same(trained-ids 의 split 꼴) ·
    upstream.revoked · env.engine_present · output.dir_writable · output.by_key. 학습 항목(records.* · template.* · env.gpu …)은 해당 없음."""
    from pydantic import ValidationError  # noqa: PLC0415

    plan = checks.Plan(command=command)
    try:
        p = SftParams.model_validate(raw_params, context={"command": command})
    except ValidationError as e:
        errs = "; ".join(
            f"{'.'.join(str(x) for x in er['loc'])}: {er['msg']}"
            for er in e.errors(include_url=False)
        )
        plan.fail("params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {errs}")
        return plan
    plan.params = p
    acc = COMMAND_ACCEPTS[command]
    other = [
        k
        for k, f in SftParams.model_fields.items()
        if k not in acc and getattr(p, k) != f.get_default(call_default_factory=True)
    ]
    if other:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            f"{command} 은 파라미터 {other} 를 받지 않습니다 — 받는 것은 {list(acc)} 입니다(sft.md §42.31·§42.32)",
        )
    need = {
        SPLIT_COMMAND: ("records", "val_share"),
        IDS_COMMAND: ("trace", "records", "init"),
        COMPARE_COMMAND: ("left", "right"),
    }[command]
    miss = [k for k in need if getattr(p, k) is None]
    if miss:
        plan.fail(
            "params.command_fit",
            "param_invalid",
            f"{command} 은 {miss} 가 필요합니다(sft.md §42.31·§42.32)",
        )
    if command == SPLIT_COMMAND and p.records_share != 1.0:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            f"split 의 records_share = {p.records_share} 는 구현되지 않았습니다(구현: 1.0) — 분할 명령에 시드가 없어 1.0 미만 몫 표집을 학습 run 의 표집과 맞출 수 없습니다(sft.md §42.33 계약 질문)",
        )
    if plan.failures:
        return plan
    root = input_root(out)
    plan.root = root
    plan.extra = {}
    if command == SPLIT_COMMAND:
        _pre_split(plan, p, root)
    elif command == IDS_COMMAND:
        _pre_ids(plan, p, root)
    else:
        _pre_compare(plan, p, root)
    if plan.failures:
        return plan
    cids = [c["content_id"] for c in checks.parents_of(p)]
    if p.trace is not None:  # trace 는 parents 밖이나 철회는 봄
        cids.append(p.trace.content_id)
    rv = revoked_problems(root, cids)
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    plan.engine_versions, eprobs = engine_status(checks.ENGINE_DISTS)
    if eprobs:
        plan.fail("env.engine_present", "engine_missing", "엔진 확인 실패: " + "; ".join(eprobs))
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return plan
    role = ROLE_OF[command]
    plan.keys[role] = checks.derivation_key(
        p,
        role,
        line=plan.src_m.get("tokenizer_line"),
        engine_versions=plan.engine_versions,
        command=command,
    )
    nm = (names or {}).get(role)
    if nm:
        hit, why = keyindex.lookup(Path(out), plan.keys[role], tool=TOOL, name=nm)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 {role} 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hits[role] = hit
                plan.notes.append(f"{role}: 같은 derivation_key 의 완성본을 재사용({why})")
    return plan


def _pre_split(plan: checks.Plan, p: SftParams, root: Path) -> None:
    got = _read(plan, root, "records", p.records, (checks.RECORDS_TYPE,))
    if got is None:
        return
    plan.records_dir, plan.records_m = got
    try:
        why = sample_problem(
            plan.records_m, plan.records_dir, consumer_is_sample=p.limit is not None
        )
    except M.ManifestError as e:
        why = f"입력 `records` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
    if why:
        plan.fail("inputs.not_sample", "input_is_sample", why)
    # 기록 id 전수(유일성 — 분할은 id 로만 셈)
    seen: set[str] = set()
    dup: list[str] = []
    ids: list[str] = []
    try:
        for rec in D.iter_records(plan.records_dir):
            rid = str(rec.get("id"))
            if rid in seen:
                dup.append(rid)
            seen.add(rid)
            ids.append(rid)
    except Exception as e:  # noqa: BLE001 — 읽기 실패는 input_invalid 로
        plan.fail(
            "inputs.manifest",
            "input_invalid",
            f"records 샤드를 읽지 못함 — {type(e).__name__}: {e}",
        )
        return
    if dup:
        plan.fail(
            "inputs.types", "input_invalid", f"records 의 id 가 겹칩니다 — {dup[: D.REPORT_IDS]}"
        )
    if not ids:
        plan.fail("inputs.types", "input_invalid", "records 에 기록이 없습니다")
        return
    picked = sorted(D.pick_ids(ids, p.records_share, 0))
    assert p.val_share is not None
    train, val = D.val_split(picked, p.val_share)
    if not train:
        plan.fail(
            "params.values",
            "param_invalid",
            f"val_share {p.val_share} 로 기록 {len(picked)}건을 나누면 학습 몫이 비습니다",
        )
    plan.extra.update({"ids": ids, "train": train, "val": val})


def _pre_ids(plan: checks.Plan, p: SftParams, root: Path) -> None:
    assert p.trace is not None and p.records is not None and p.init is not None
    t = _read(plan, root, "trace", p.trace, (TRACE_TYPE,))
    r = _read(plan, root, "records", p.records, (checks.RECORDS_TYPE,))
    i = _read(plan, root, "init", p.init, checks.INIT_TYPES)
    cs = (
        _read(plan, root, "chat_source", p.chat_source, checks.INIT_TYPES)
        if p.chat_source is not None
        else None
    )
    sp = _read(plan, root, "split", p.split, (SPLIT_TYPE,)) if p.split is not None else None
    ck = (
        _read(plan, root, "checkpoint", p.checkpoint, CHECKPOINT_TYPES)
        if p.checkpoint is not None
        else None
    )
    if None in (t, r, i) or (p.chat_source is not None and cs is None):
        return
    if (p.split is not None and sp is None) or (p.checkpoint is not None and ck is None):
        return
    assert t is not None and r is not None and i is not None
    tdir, tm = t
    plan.records_dir, plan.records_m = r
    plan.init_dir, plan.init_m = i
    # 학습 run 의 파라미터(trace resolved_config 본문 + cache_ignore 값 — 단독 재검사와 같은 읽기)
    try:
        body = _body(tdir)
        tp = SftParams.model_validate(
            checks.params_of_artifact(tdir, body), context={"command": body.get("command")}
        )
        order = _json(tdir / "data_order.json")
        rows = checks.trace_rows(tdir)
    except Exception as e:  # noqa: BLE001 — 읽지 못하는 trace 는 input_invalid
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"trace 의 resolved_config·data_order·trace.jsonl 을 읽지 못함 — {type(e).__name__}: {e}",
        )
        return
    if (tm.get("producer") or {}).get("tool") != TOOL or body.get(
        "command"
    ) not in checks.TRAIN_COMMANDS:
        plan.fail(
            "inputs.types",
            "input_invalid",
            f"trace 가 sft 학습 명령의 산출이 아닙니다(producer {(tm.get('producer') or {}).get('tool')!r} · 명령 {body.get('command')!r})",
        )
        return
    tprobs = checks.trace_problems(tdir)
    if tprobs or not rows:
        plan.fail("inputs.types", "input_invalid", "trace 꼴 — " + "; ".join(tprobs or ["줄 없음"]))
        return
    # edges.trace_inputs_same — trace manifest 부모(records·init·chat_source) · trace 의 split = 받은 입력
    par = _parents_map(tm)
    diff = []
    if "init_points" in par:
        plan.fail(
            "params.implemented",
            "param_value_not_implemented",
            "학습 곡선 출발(init_points) run 의 trace 는 이 판에서 받지 않습니다(init 이 지점 묶음이라 토크나이저·틀 출처를 init 하나로 줄 수 없음 — sft.md §42.33)",
        )
        return
    for role in ("records", "init", "chat_source"):
        mine = getattr(p, role)
        want = par.get(role)
        if (mine.content_id if mine is not None else None) != want:
            diff.append(
                f"{role}(trace 부모 {want} ≠ 받은 입력 {mine.content_id if mine is not None else None})"
            )
    tsplit = tp.split.content_id if tp.split is not None else None
    if tsplit != (p.split.content_id if p.split is not None else None):
        diff.append(
            f"split(trace 의 run 이 받은 분할 {tsplit} ≠ 받은 입력 {p.split.content_id if p.split is not None else None})"
        )
    if diff:
        plan.fail(
            "edges.trace_inputs_same",
            "input_invalid",
            "받은 입력이 그 학습 run 의 입력과 다릅니다 — 다른 칸: "
            + "; ".join(diff)
            + "(sft.md §42.32)",
        )
        return
    last = int(rows[-1]["step"])
    plan.extra.update(
        {
            "trace_dir": tdir,
            "trace_m": tm,
            "tbody": body,
            "tp": tp,
            "order": order,
            "rows": rows,
            "last": last,
        }
    )
    # 틀 출처(지시 출발 = init · 기반 출발 = chat_source — 학습 run 과 같은 규칙)
    try:
        imeta = _json(plan.init_dir / "checkpoint.json")
    except (OSError, ValueError) as e:
        plan.fail("inputs.types", "input_invalid", f"init 의 checkpoint.json 을 읽지 못함 — {e}")
        return
    instruct = (imeta.get("declaration") or {}).get("chat_template") == "from_tokenizer"
    if instruct:
        plan.src_dir, plan.src_m = plan.init_dir, plan.init_m
    elif cs is not None:
        plan.src_dir, plan.src_m = cs
    else:
        plan.fail(
            "edges.trace_inputs_same",
            "chat_source_required",
            "출발 체크포인트에 채팅 틀 선언이 없습니다(기반 모델) — 그 학습 run 이 받은 chat_source 를 함께 줍니다",
        )
        return
    # split 꼴(edges.split_same — 학습 쪽과 같은 함수)
    if sp is not None:
        doc, val, sprobs = read_split(sp[0])
        for why in sprobs:
            plan.fail("edges.split_same", "input_invalid", f"받은 분할의 꼴 — {why}")
        if not sprobs:
            plan.split_doc, plan.val_ids = doc, val
            plan.control_dirs["split"] = sp[0]
    # edges.checkpoint_same_run — 저장점 manifest 의 params_hash·parents 전부·producer(tool·tool_version) = trace 의 것 · 저장점 걸음 ≤ trace 마지막 걸음
    if ck is not None:
        cdir, cm = ck
        cdiff = []
        if cm.get("params_hash") != tm.get("params_hash"):
            cdiff.append("params_hash")
        if _parents_key(cm) != _parents_key(tm):
            cdiff.append("parents")
        for k in ("tool", "tool_version"):
            if (cm.get("producer") or {}).get(k) != (tm.get("producer") or {}).get(k):
                cdiff.append(f"producer.{k}")
        try:
            crole = _body(cdir).get("role")
            cstep = int(_json(cdir / "checkpoint.json")["step"])
        except Exception as e:  # noqa: BLE001
            plan.fail(
                "edges.checkpoint_same_run",
                "input_invalid",
                f"저장점의 resolved_config·checkpoint.json step 을 읽지 못함 — {type(e).__name__}: {e}",
            )
            return
        if crole not in CHECKPOINT_ROLES:
            cdiff.append(f"역할 {crole!r}(받는 역할 {', '.join(CHECKPOINT_ROLES)})")
        if cstep > last or cstep < 1:
            cdiff.append(f"저장점 걸음 {cstep}(trace 마지막 걸음 {last} 이하 · 1 이상이어야 함)")
        if cdiff:
            plan.fail(
                "edges.checkpoint_same_run",
                "input_invalid",
                f"저장점 {cm.get('name')} 이 이 trace 의 학습 실행 산출이 아닙니다 — 다른 칸: {', '.join(cdiff)}(sft.md §42.32)",
            )
            return
        plan.extra.update(
            {"ck": {"content_id": p.checkpoint.content_id, "role": crole, "step": cstep}}
        )  # type: ignore[union-attr]
        plan.control_dirs["checkpoint"] = cdir


def _pre_compare(plan: checks.Plan, p: SftParams, root: Path) -> None:
    got = {}
    for role in ("left", "right"):
        g = _read(plan, root, role, getattr(p, role), (IDS_TYPE,))
        if g is not None:
            got[role] = g
    if len(got) != 2:
        return
    for role, (d, _m) in got.items():
        probs = hash_problems(d)
        if probs:
            plan.fail("inputs.types", "input_invalid", f"{role} 의 꼴 — " + "; ".join(probs[:3]))
        plan.control_dirs[role] = d
    plan.extra.update({"left_m": got["left"][1], "right_m": got["right"][1]})


# ─────────────────────────────── 셈 ───────────────────────────────


def compute_split(ids: list[str], train: list[str], val: list[str], p: SftParams) -> dict[str, Any]:
    assert p.records is not None and p.val_share is not None
    return {
        "rule": D.VAL_RULE,
        "records_content_id": p.records.content_id,
        "records_share": p.records_share,
        "val_share": p.val_share,
        "n": {"in": len(ids), "train": len(train), "val": len(val)},
        "train_ids_sha256": D.ids_sha(train),
        "val_ids_sha256": D.ids_sha(val),
    }


def _val_points(tdir: Path) -> list[int] | None:
    """학습 run 이 실제로 검증 손실을 잰 걸음(trace measures sft.loss.val.points — 분할을 받은 run 만). 칸이 없으면 None."""
    try:
        val = (_json(tdir / M.MEASURES_NAME).get("sft.loss") or {}).get("val")
    except (OSError, ValueError):
        return None
    if not isinstance(val, dict):
        return None
    return [int(x["step"]) for x in val.get("points") or []]


def reconstruct(plan: checks.Plan) -> tuple[dict[str, Any], dict[str, Any]]:
    """그 학습 run 의 기록 고르기를 같은 함수로 다시 셈 → (ids.json 문서와 목록·줄, 대조 기록). 어긋나면 Fail(reconstruct_mismatch)."""
    p = plan.params
    ex = plan.extra
    tp: SftParams = ex["tp"]
    order, rows, last = ex["order"], ex["rows"], ex["last"]
    assert p is not None and plan.records_dir is not None and plan.src_dir is not None
    rnd, rprobs = renderer_for(plan.src_dir)
    if rnd is None:
        raise Fail(
            "reconstruct_mismatch",
            "학습 렌더를 다시 세우지 못함 — " + "; ".join(rprobs),
            item="ids.reconstructed",
        )
    braw: dict[str, str] = {}
    assert (
        tp.seq_len is not None
        and tp.seed is not None
        and tp.epochs is not None
        and tp.records_per_step is not None
    )
    sv = D.survey(
        plan.records_dir,
        rnd,
        seq_len=tp.seq_len,
        share=tp.records_share,
        seed=tp.seed,
        exclude=set(plan.val_ids) if plan.val_ids is not None else None,
        buckets_raw=braw,
    )
    R = int(tp.records_per_step)
    sp = D.StepPlan(sv.used, tp.epochs, R, tp.seed)
    mine = {
        "seed": tp.seed,
        "order_rule": D.ORDER_RULE,
        "records_used": len(sv.used),
        "records_share": tp.records_share,
        "epochs": tp.epochs,
        "records_per_step": R,
        "steps": sp.total,
        "dropped_tail": sp.dropped_tail,
        "too_long": len(sv.too_long),
        "epoch_order_sha256": [D.order_sha(o) for o in sp.orders],
    }
    diff = [k for k, v in mine.items() if order.get(k) != v]
    if sv.unreadable or sv.duplicate_ids or sv.problems:
        diff.append(
            f"기록 전수 조사 문제(읽기 {sv.unreadable} · 겹친 id {len(sv.duplicate_ids)} · 렌더 문제 {sum(len(v) for v in sv.problems.values())})"
        )
    if plan.val_ids is not None and len(sv.val) != len(plan.val_ids):
        diff.append(f"분할의 검증 id {len(plan.val_ids)} 가운데 표집 안 {len(sv.val)}")
    # 셈할 걸음 — 저장점이 있으면 그 걸음, 없으면 trace 마지막 걸음
    ck = ex.get("ck")
    counted = int(ck["step"]) if ck is not None else last
    step_rows = {int(r["step"]): r for r in rows}
    bad_steps = []
    if not diff:
        for s in range(
            1, last + 1
        ):  # 걸음마다 다시 센 기록의 토큰·손실 토큰 = trace 줄(토크나이저·틀·가림 재현 확인)
            recs = sp.step_records(s)
            r = step_rows.get(s)
            if (
                r is None
                or r.get("tokens") != sum(sv.lengths[x] for x in recs)
                or r.get("loss_tokens") != sum(sv.n_loss[x] for x in recs)
                or r.get("records") != len(recs)
            ):
                bad_steps.append(s)
        if bad_steps:
            diff.append(
                f"걸음별 토큰·손실 토큰(trace.jsonl 과 다른 걸음 {bad_steps[:5]}{' …' if len(bad_steps) > 5 else ''})"
            )
    recon = {
        "rule": IDS_RULE,
        "compared": {k: {"trace": order.get(k), "recount": v} for k, v in mine.items()},
        "steps_checked": last,
        "steps_differ": bad_steps[: D.REPORT_IDS],
        "ok": not diff,
    }
    if diff:
        raise Fail(
            "reconstruct_mismatch",
            "다시 센 기록 고르기가 그 학습 run 의 trace 와 다릅니다 — 다른 칸: "
            + "; ".join(diff)
            + "(sft.md §42.31 — 같은 혼합·출발·틀 출처·분할을 줬는지 확인)",
            item="ids.reconstructed",
        )
    # 실제 학습 집합(걸음 1 … counted)
    times: Counter[str] = Counter()
    eps: dict[str, list[int]] = {}
    for s in range(1, counted + 1):
        e = sp.epoch_of(s)
        for x in sp.step_records(s):
            times[x] += 1
            lst = eps.setdefault(x, [])
            if not lst or lst[-1] != e:
                lst.append(e)
    trained = sorted(times)
    eligible = sorted(sv.used)
    spe = sp.spe
    epochs_counted = -(-counted // spe) if spe else 0
    epoch_hash = [D.ids_sha([x for x in trained if e in eps[x]]) for e in range(epochs_counted)]
    # 실제로 잰 검증 기록 — 분할을 받은 run 이 셈한 걸음 안에서 검증 손실을 잰 지점이 하나라도 있으면 길이 안 검증 기록 전부
    if plan.val_ids is not None:
        pts = _val_points(ex["trace_dir"])
        if pts is None:
            raise Fail(
                "reconstruct_mismatch",
                "분할을 받은 run 의 trace measures 에 sft.loss.val 이 없습니다(검증 손실 칸) — 그 run 의 trace 를 줬는지 확인",
                item="ids.reconstructed",
            )
        val_scored = sorted(sv.val_used) if any(s <= counted for s in pts) else []
    else:
        val_scored = []
    by_bucket: dict[str, dict[str, int]] = {}
    for x in trained:
        b = by_bucket.setdefault(
            braw.get(x, D.NO_SOURCE), {"records": 0, "tokens": 0, "loss_tokens": 0}
        )
        b["records"] += 1
        b["tokens"] += sv.lengths[x]
        b["loss_tokens"] += sv.n_loss[x]
    tm, tbody = ex["trace_m"], ex["tbody"]
    doc = {
        "rule": IDS_RULE,
        "run": {
            "trace_content_id": tm["content_id"],
            "params_hash": tm.get("params_hash"),
            "parents": _parents_map(tm),
            "producer": {
                "tool": (tm.get("producer") or {}).get("tool"),
                "tool_version": (tm.get("producer") or {}).get("tool_version"),
            },
            "command": tbody.get("command"),
        },
        "checkpoint": ck,
        "steps": {
            "total": order["steps"],
            "counted": counted,
            "records_per_step": R,
            "epochs_counted": epochs_counted,
        },
        "records_content_id": p.records.content_id if p.records else None,
        "init_content_id": p.init.content_id if p.init else None,
        "split_content_id": p.split.content_id if p.split is not None else None,
        "counts": {
            "picked": len(sv.picked),
            "val": len(sv.val),
            "eligible": len(eligible),
            "too_long": len(sv.too_long),
            "trained": len(trained),
            "never_trained": len(eligible) - len(trained),
            "val_scored": len(val_scored),
        },
        "hashes": {
            "eligible_ids_sha256": D.ids_sha(eligible),
            "trained_ids_sha256": D.ids_sha(trained),
            "epoch_trained_ids_sha256": epoch_hash,
            "val_scored_ids_sha256": D.ids_sha(val_scored) if plan.val_ids is not None else None,
        },
        "by_bucket": by_bucket,
    }
    rows_out = [
        {
            "id": x,
            "tokens": sv.lengths[x],
            "loss_tokens": sv.n_loss[x],
            "bucket": braw.get(x, D.NO_SOURCE),
            "trained_times": times.get(x, 0),
            "epochs": eps.get(x, []),
        }
        for x in eligible
    ]
    return {
        "doc": doc,
        "lists": {"eligible": eligible, "trained": trained, "val_scored": val_scored},
        "rows": rows_out,
    }, recon


def compute_compare(ld: Path, rd: Path, lm: dict[str, Any], rm: dict[str, Any]) -> dict[str, Any]:
    lj, rj = _json(ld / "ids.json"), _json(rd / "ids.json")
    out: dict[str, Any] = {"left": lm.get("content_id"), "right": rm.get("content_id")}
    sets = {}
    for name in LISTS:
        a, b = set(_json(_list_file(ld, name))), set(_json(_list_file(rd, name)))
        out[name] = {"left_only": len(a - b), "right_only": len(b - a), "both": len(a & b)}
        sets[name] = (a, b)
    union = len(sets["eligible"][0] | sets["eligible"][1])
    share = (out["trained"]["left_only"] + out["trained"]["right_only"]) / union if union else None
    out["same"] = {
        "records": lj.get("records_content_id") == rj.get("records_content_id"),
        "split": lj.get("split_content_id") == rj.get("split_content_id"),
        "eligible_hash": (lj.get("hashes") or {}).get("eligible_ids_sha256")
        == (rj.get("hashes") or {}).get("eligible_ids_sha256"),
        "val_hash": (lj.get("hashes") or {}).get("val_scored_ids_sha256")
        == (rj.get("hashes") or {}).get("val_scored_ids_sha256"),
    }
    out["caution"] = {
        "rule": CMP_RULE,
        "share": round(share, 6) if share is not None else None,
        "flag": bool(share is not None and share > CAUTION_SHARE),
    }
    return out


# ─────────────────────────────── 사후 검사 ───────────────────────────────


def hash_problems(art: Path) -> list[str]:
    """ids.hash_matches_lists — 목록 셋이 정렬·중복 없는 문자열 목록이고 해시 = 목록(val_scored 해시가 null 이면 목록이 비어야 함) ·
    바퀴별 실제 학습 해시 = records.jsonl.zst 의 epochs[] 로 다시 모은 목록의 해시. ids.json 키·칸 꼴도 여기서."""
    try:
        doc = _json(art / "ids.json")
        lists = {n: _json(_list_file(art, n)) for n in LISTS}
    except (OSError, ValueError) as e:
        return [f"ids.hash_matches_lists: ids.json·lists 를 읽지 못함 — {e}"]
    miss = [k for k in IDS_KEYS if k not in doc]
    if miss:
        return [f"ids.hash_matches_lists: ids.json 키 없음 {miss}"]
    probs = []
    if doc["rule"] != IDS_RULE:
        probs.append(f"ids.hash_matches_lists: rule {doc['rule']!r} ≠ {IDS_RULE}")
    for k in COUNT_KEYS:
        if not isinstance((doc["counts"] or {}).get(k), int):
            probs.append(f"ids.hash_matches_lists: counts.{k} 가 정수가 아님")
    h = doc["hashes"] or {}
    for n, lst in lists.items():
        if (
            not isinstance(lst, list)
            or any(not isinstance(x, str) for x in lst)
            or lst != sorted(set(lst))
        ):
            probs.append(
                f"ids.hash_matches_lists: lists/{n}.json 이 정렬·중복 없는 문자열 목록이 아님"
            )
            continue
        want = h.get(f"{n}_ids_sha256")
        if n == "val_scored" and want is None:
            if lst:
                probs.append("ids.hash_matches_lists: val_scored 해시가 null 인데 목록이 비지 않음")
        elif D.ids_sha(lst) != want:
            probs.append(
                f"ids.hash_matches_lists: lists/{n}.json 의 sha256 ≠ hashes.{n}_ids_sha256"
            )
        if doc["counts"].get(n) != len(lst):
            probs.append(
                f"ids.hash_matches_lists: counts.{n} {doc['counts'].get(n)} ≠ lists/{n}.json {len(lst)}"
            )
    try:
        rows = read_rows(art)
    except Exception as e:  # noqa: BLE001
        return [
            *probs,
            f"ids.hash_matches_lists: {RECORDS_FILE} 를 읽지 못함 — {type(e).__name__}: {e}",
        ]
    eh = h.get("epoch_trained_ids_sha256")
    ec = (doc["steps"] or {}).get("epochs_counted")
    if not isinstance(eh, list) or len(eh) != ec:
        probs.append(
            f"ids.hash_matches_lists: epoch_trained_ids_sha256 수 ≠ steps.epochs_counted {ec}"
        )
    else:
        for e, hv in enumerate(eh):
            if D.ids_sha([r["id"] for r in rows if e in (r.get("epochs") or [])]) != hv:
                probs.append(
                    f"ids.hash_matches_lists: 바퀴 {e} 의 실제 학습 해시 ≠ records 의 epochs 로 모은 목록"
                )
                break
    return probs


def rows_problems(art: Path) -> list[str]:
    """ids.trained_subset_eligible · ids.records_rows_match · ids.checkpoint_step_counted(파일만으로 성립하는 것)."""
    probs = []
    try:
        doc = _json(art / "ids.json")
        el, tr, vs = (_json(_list_file(art, n)) for n in LISTS)
        rows = read_rows(art)
    except Exception as e:  # noqa: BLE001
        return [f"ids.records_rows_match: 읽지 못함 — {type(e).__name__}: {e}"]
    se, st = set(el), set(tr)
    if not st <= se:
        probs.append(f"ids.trained_subset_eligible: 실제 학습 {len(st - se)}건이 학습 가능 밖")
    if set(vs) & se:
        probs.append(
            f"ids.trained_subset_eligible: 잰 검증 기록 {len(set(vs) & se)}건이 학습 가능 안"
        )
    c = doc.get("counts") or {}
    if c.get("never_trained") != len(se - st):
        probs.append(
            f"ids.trained_subset_eligible: never_trained {c.get('never_trained')} ≠ {len(se - st)}"
        )
    if any(sorted(r) != sorted(ROW_KEYS) for r in rows):
        probs.append(f"ids.records_rows_match: 줄 칸 ≠ {list(ROW_KEYS)}")
        return probs
    ids_ = [r["id"] for r in rows]
    if ids_ != el:
        probs.append(
            f"ids.records_rows_match: 줄 id(수 {len(ids_)} · id 오름차순)가 lists/eligible.json({len(el)})과 다름"
        )
    if [r["id"] for r in rows if r["trained_times"] > 0] != tr:
        probs.append("ids.records_rows_match: trained_times > 0 인 줄 ≠ lists/trained.json")
    if any((r["trained_times"] > 0) != bool(r["epochs"]) for r in rows):
        probs.append("ids.records_rows_match: trained_times 와 epochs[] 가 어긋나는 줄이 있음")
    bb = doc.get("by_bucket") or {}
    agg: dict[str, list[int]] = {}
    for r in rows:
        if r["trained_times"] > 0:
            a = agg.setdefault(str(r["bucket"]), [0, 0, 0])
            a[0] += 1
            a[1] += int(r["tokens"])
            a[2] += int(r["loss_tokens"])
    want = {b: {"records": v[0], "tokens": v[1], "loss_tokens": v[2]} for b, v in agg.items()}
    if bb != want:
        probs.append(
            "ids.records_rows_match: by_bucket ≠ 실제 학습 줄(trained_times > 0)의 갈래별 기록·토큰·손실 토큰 합"
        )
    ck = doc.get("checkpoint")
    stp = doc.get("steps") or {}
    if ck is not None and stp.get("counted") != ck.get("step"):
        probs.append(
            f"ids.checkpoint_step_counted: steps.counted {stp.get('counted')} ≠ checkpoint.step {ck.get('step')}"
        )
    if ck is not None and ck.get("role") not in CHECKPOINT_ROLES:
        probs.append(f"ids.checkpoint_step_counted: checkpoint.role {ck.get('role')!r}")
    return probs


def reconstructed_problems(art: Path, trace_dir: Path | None) -> list[str]:
    """ids.reconstructed — 학습 가능 목록에서 sft-order-1 로 다시 세운 바퀴 순서 sha·버린 나머지·걸음 수 = trace data_order.json ·
    학습 가능 수·길이 초과 수 = data_order · 실제 학습 목록 = 걸음 1 … steps.counted 의 기록 합집합(줄의 trained_times·epochs 까지) ·
    steps.counted ≤ trace 마지막 걸음(저장점이 없으면 같음). 렌더 없이 목록과 trace 만으로(단독 재검사 가능)."""
    if trace_dir is None:
        return ["ids.reconstructed: 짝 trace 를 출력 루트에서 찾지 못함(run.trace_content_id)"]
    try:
        doc = _json(art / "ids.json")
        el, tr = _json(_list_file(art, "eligible")), _json(_list_file(art, "trained"))
        rows = read_rows(art)
        order = _json(trace_dir / "data_order.json")
        last = int(checks.trace_rows(trace_dir)[-1]["step"])
    except Exception as e:  # noqa: BLE001
        return [f"ids.reconstructed: 읽지 못함 — {type(e).__name__}: {e}"]
    probs = []
    stp, c = doc.get("steps") or {}, doc.get("counts") or {}
    R = int(order["records_per_step"])
    sp = D.StepPlan(el, int(order["epochs"]), R, int(order["seed"]))
    if (
        [D.order_sha(o) for o in sp.orders] != order["epoch_order_sha256"]
        or sp.dropped_tail != order["dropped_tail"]
        or sp.total != order["steps"]
    ):
        probs.append(
            "ids.reconstructed: 학습 가능 목록으로 다시 세운 바퀴 순서 sha·버린 나머지·걸음 수 ≠ trace data_order.json"
        )
    if c.get("eligible") != order["records_used"] or c.get("too_long") != order["too_long"]:
        probs.append(
            f"ids.reconstructed: eligible·too_long {c.get('eligible')}·{c.get('too_long')} ≠ data_order {order['records_used']}·{order['too_long']}"
        )
    if stp.get("total") != order["steps"] or stp.get("records_per_step") != R:
        probs.append("ids.reconstructed: steps.total·records_per_step ≠ data_order")
    counted = stp.get("counted")
    if not isinstance(counted, int) or counted < 1 or counted > last:
        probs.append(
            f"ids.reconstructed: steps.counted {counted} 가 1 … trace 마지막 걸음 {last} 밖"
        )
        return probs
    if doc.get("checkpoint") is None and counted != last:
        probs.append(
            f"ids.reconstructed: 저장점 없이 steps.counted {counted} ≠ trace 마지막 걸음 {last}"
        )
    times: Counter[str] = Counter()
    for s in range(1, counted + 1):
        times.update(sp.step_records(s))
    if sorted(times) != tr:
        probs.append(
            "ids.reconstructed: lists/trained.json ≠ 걸음 1 … steps.counted 의 기록 합집합"
        )
    if any(times.get(r["id"], 0) != r.get("trained_times") for r in rows):
        probs.append("ids.reconstructed: 줄의 trained_times ≠ 걸음 1 … steps.counted 에 든 횟수")
    if stp.get("epochs_counted") != (-(-counted // sp.spe) if sp.spe else 0):
        probs.append("ids.reconstructed: steps.epochs_counted ≠ ⌈counted ÷ 바퀴당 걸음⌉")
    return probs


def split_problems(art: Path, records_dir: Path | None) -> list[str]:
    """split.ids_hash(val_ids.json ↔ val_ids_sha256 · 수) · split.disjoint_cover(records 를 다시 읽어: 학습 ∪ 검증 = 표집 몫 · 교집합 0 ·
    n.in = 기록 수 · 학습 몫 해시 = train_ids_sha256 · 검증 = 규칙 sft-val-1 재계산)."""
    doc, val, probs = read_split(art)
    probs = [f"split.ids_hash: {x}" for x in probs]
    if doc is None or val is None or probs:
        return probs
    if records_dir is None:
        return ["split.disjoint_cover: 입력 records 를 출력 루트에서 찾지 못함"]
    ids = [str(r.get("id")) for r in D.iter_records(records_dir)]
    picked = sorted(D.pick_ids(ids, float(doc["records_share"]), 0))
    train, want_val = D.val_split(picked, float(doc["val_share"]))
    n = doc["n"]
    if not set(val) <= set(picked):
        probs.append("split.disjoint_cover: 검증 id 가 표집 몫 밖에 있음")
    if sorted(want_val) != val:
        probs.append("split.disjoint_cover: 검증 id ≠ 규칙 sft-val-1 재계산")
    if (
        n.get("in") != len(ids)
        or n.get("train") + n.get("val") != len(picked)
        or n.get("train") != len(set(picked) - set(val))
    ):
        probs.append(f"split.disjoint_cover: n {n} ≠ 기록 {len(ids)} · 표집 {len(picked)}")
    if D.ids_sha(sorted(set(picked) - set(val))) != doc["train_ids_sha256"]:
        probs.append("split.disjoint_cover: 학습 몫(표집 − 검증) 해시 ≠ train_ids_sha256")
    return probs


def compare_problems(art: Path, ld: Path | None, rd: Path | None) -> list[str]:
    """compare.recount — 두 sft_trained_ids 의 lists 로 다시 센 compare.json(양방향 차 수 · same · caution)과 같은가 · measure sft.ids_compare = compare.json."""
    try:
        doc = _json(art / "compare.json")
        ms = _json(art / M.MEASURES_NAME).get("sft.ids_compare")
    except (OSError, ValueError) as e:
        return [f"compare.recount: compare.json·measures 를 읽지 못함 — {e}"]
    probs = []
    if ms != doc:
        probs.append("compare.recount: measure sft.ids_compare ≠ compare.json")
    if ld is None or rd is None:
        return [*probs, "compare.recount: left·right 산출을 출력 루트에서 찾지 못함"]
    want = compute_compare(ld, rd, M.read_manifest(ld) or {}, M.read_manifest(rd) or {})
    if want != doc:
        probs.append("compare.recount: 다시 센 값 ≠ compare.json")
    return probs


def postcheck(
    art: Path,
    role: str,
    params: SftParams,
    *,
    records_dir: Path | None = None,
    trace_dir: Path | None = None,
    left_dir: Path | None = None,
    right_dir: Path | None = None,
) -> list[str]:
    root = input_root(art.parents[2])
    if role == SPLIT_ROLE:
        rd = records_dir or (_find_dir(root, params.records.content_id) if params.records else None)
        probs = split_problems(art, rd)
    elif role == IDS_ROLE:
        probs = hash_problems(art)
        if not probs:
            probs += rows_problems(art)
            td = trace_dir or (_find_dir(root, params.trace.content_id) if params.trace else None)
            probs += reconstructed_problems(art, td)
    elif role == CMP_ROLE:
        ld = left_dir or (_find_dir(root, params.left.content_id) if params.left else None)
        rdd = right_dir or (_find_dir(root, params.right.content_id) if params.right else None)
        probs = compare_problems(art, ld, rdd)
    else:
        return [f"모르는 역할 {role!r}"]
    probs += absolute_path_problems(art, machine_roots(), check="sft.no_absolute_paths")
    probs += common_artifact_problems(art, checks.MEASURES)
    return probs


# ─────────────────────────────── 실행 ───────────────────────────────


def run(
    bundle: dict[str, Any], out: Path, argv: list[str], t0: float, command: str
) -> dict[str, Any]:
    """split · trained-ids · compare-ids 전 경로: 시작 전 검사 → 셈 → 파일 쓰기 → 종료 검사 → manifest."""
    from . import cli  # noqa: PLC0415 — cli 가 이 모듈을 함수 안에서 부름(순환 import 없음)

    names = {**cli.DEFAULT_OUTPUTS, **(bundle.get("outputs") or {})}
    plan = checks.precheck(bundle.get("params") or {}, out, names=names, command=command)
    if plan.failures:
        raise cli._PrecheckFailed(plan.failures)
    p = plan.params
    assert p is not None
    role = ROLE_OF[command]
    test_knobs = knobs.measure()
    if test_knobs is None and role in plan.hits:
        return {role: plan.hits[role].relative_to(out).as_posix(), "cached": {role: True}}
    w = M.ArtifactWriter(out, tool=TOOL, name=names[role])
    measures: dict[str, Any] = dict.fromkeys(
        checks.MEASURES
    )  # 학습 없음 — 다른 이름은 null(해당 없음)
    measures["sft.test_knobs"] = test_knobs
    ex = plan.extra
    ctx: dict[str, Any] = {}
    note = ""
    if command == SPLIT_COMMAND:
        doc = compute_split(ex["ids"], ex["train"], ex["val"], p)
        if knobs.ids_break() == "hash_off":  # 시험 손잡이(split.ids_hash 음성 대조)
            doc["val_ids_sha256"] = "0" * 64
        write_json(w.path / "split.json", doc)
        write_json(w.path / "val_ids.json", sorted(ex["val"]), indent=None)
        ctx["records_dir"] = plan.records_dir
        rights = rights_of(plan.records_m)
        note = f"분할 — 기록 {doc['n']['in']} · 학습 {doc['n']['train']} · 검증 {doc['n']['val']}"
    elif command == IDS_COMMAND:
        res, recon = reconstruct(plan)
        doc = res["doc"]
        lists = res["lists"]
        brk = knobs.ids_break()
        if (
            brk == "step_off" and doc["checkpoint"] is not None
        ):  # 시험 손잡이 — 저장점 걸음 변조(ids.checkpoint_step_counted 음성 대조)
            doc["checkpoint"] = {**doc["checkpoint"], "step": doc["checkpoint"]["step"] + 1}
        if (
            brk == "list_drop" and lists["trained"]
        ):  # 시험 손잡이 — 실제 학습 목록 한 줄 삭제(ids.hash_matches_lists 음성 대조)
            lists = {**lists, "trained": lists["trained"][1:]}
        write_json(w.path / "ids.json", doc)
        for n in LISTS:
            _write_list(w.path, n, lists[n])
        (w.path / RECORDS_FILE).write_bytes(_zst_rows(res["rows"]))
        write_json(w.path / M.LOGS_DIR / "reconstruct.json", recon)
        ctx["trace_dir"] = ex["trace_dir"]
        rights = rights_min(
            rights_of(ex["trace_m"]), rights_of(plan.records_m), rights_of(plan.init_m)
        )
        if p.chat_source is not None:
            rights = rights_min(rights, rights_of(plan.src_m))
        c = doc["counts"]
        note = (
            f"학습 기록 — 학습 가능 {c['eligible']} · 실제 학습 {c['trained']}(걸음 {doc['steps']['counted']}/{doc['steps']['total']}) · "
            f"한 번도 안 든 {c['never_trained']} · 잰 검증 {c['val_scored']}"
        )
    else:
        ld, rd = plan.control_dirs["left"], plan.control_dirs["right"]
        doc = compute_compare(ld, rd, ex["left_m"], ex["right_m"])
        write_json(w.path / "compare.json", doc)
        measures["sft.ids_compare"] = doc
        ctx.update({"left_dir": ld, "right_dir": rd})
        rights = rights_min(rights_of(ex["left_m"]), rights_of(ex["right_m"]))
        t = doc["trained"]
        note = (
            f"비교 — 실제 학습 왼쪽만 {t['left_only']} · 오른쪽만 {t['right_only']} · 둘 다 {t['both']}"
            + (" · 비교 주의" if doc["caution"]["flag"] else "")
        )
    measures["sft.wall_seconds"] = round(time.monotonic() - t0, 3)
    measures["sft.peak_rss_mb"] = peak_rss_mb()
    body = checks.resolved_body(p, role, command)
    ignored = {k: v for k, v in p.model_dump(mode="json").items() if k in checks.CACHE_IGNORE}
    cli._write_common(w.path, body, measures, bundle, argv, out, ignored, command)
    probs = postcheck(w.path, role, p, **ctx)
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    final = cli._commit(
        w, role=role, key=plan.keys[role], body=body, plan=plan, rights=rights, resumed_from=None
    )
    if test_knobs is None:
        keyindex.record(out, plan.keys[role], final)
    print(f"{TOOL}: {note} · {round(time.monotonic() - t0, 1)}초")
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}
