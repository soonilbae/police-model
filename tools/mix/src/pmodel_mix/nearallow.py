# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 별칭(A·K·M·NF·NDB·SM)·명령 줄 도구(사람용 줄)
"""명령 `near-allow`(판 15 — docs/tools/mix.md §54.3): 두 교사 갈래 공통 허용 기록 집합 — 산출 `near_allow_ids`.

- 입력 `base`(두 갈래 공통 표본 혼합 — mix sft·sft-instruct-start·sft-pick 산출) · `replay`(되새김 후보 — respgen selfgen, 원천마다 하나) ·
  `leak_list`(다섯 평가 몫 지문 목록 — 제어 입력, 필수). GPU 생성 전에 한 번(CPU).
- 기록마다 사용자 턴을 `ndb-text-1` 로 꺼내 `ndb-1` 로 판정 — 적중·대조 불가 기록은 허용 밖. 응답은 보지 않음(그래서 교사 응답을 다시 만들 필요 없음).
- 산출: `allow.json` = {rule, list_content_id, inputs{base, replay[]}(content_id), counts{base_in, base_allowed, replay_in, replay_allowed,
  hits{by_part, exact, band}, unscannable}, allowed_pairs_ordered_sha256, allowed_ids_sha256} · `ids/shard_{idx:06d}.jsonl.zst` 줄 {id, from: base | replay}((from, id) 순 — 글 없음).
  allowed_pairs_ordered_sha256(근거) = 허용 (from, id) 를 학습 입력 순서(base 파일 순 → replay 입력 순·파일 순)대로 「<from>:<id>」 로 적어 「\\n」 으로 이은 UTF-8 의 sha256 ·
  allowed_ids_sha256(보조 — 순서 무관) = 같은 줄을 정렬해 이은 sha256(ndb.pairs_ordered_sha256·pairs_set_sha256 — plan-reviewer 141636Z ①).
- 같은 id 가 되새김 입력 둘 이상에 있으면 모두 통과해야 허용(보수적). 사후 검사 allow.counts_recount 는 입력을 다시 읽어 같은 함수로 전부 다시 지어 대조.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import TOOL, TOOL_VERSION, checks
from . import artifacts as A
from . import ndb as NDB
from . import ndbflow as NF
from . import sftmix as SM
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import NearAllowParams
from .shards import ROWS_PER_SHARD, iter_shards, read_jsonl_zst, write_jsonl_zst
from .typechecks import type_is_a

CMD = checks.NEAR_ALLOW
ROLE = "allow_ids"
OUT_TYPE = "near_allow_ids"
NA_CONTRACT_VERSION = NF.NDB_CONTRACT_VERSION  # 판 15 §54.3 — 이 명령이 생긴 판
CACHE_IGNORE = ("log_level",)
TYPES = {"base": "mixed_training_jsonl", "replay": "general_selfgen_jsonl"}
BASE_COMMANDS = ("sft", "sft-instruct-start", "sft-pick")
REPLAY_PRODUCER = ("respgen", "selfgen")
FROM = ("base", "replay")
MEASURES = frozenset({NDB.MEASURE, "mix.wall_seconds", "mix.peak_rss_mb", "mix.test_knobs"})
ALLOW_KEYS = (
    "rule",
    "list_content_id",
    "inputs",
    "counts",
    "allowed_pairs_ordered_sha256",
    "allowed_ids_sha256",
)
COUNT_KEYS = (
    "base_in",
    "base_allowed",
    "replay_in",
    "replay_allowed",
    "hits",
    "unscannable",
)


@dataclass
class Ctx:
    params: NearAllowParams | None = None
    inputs: list[SM.In] = field(default_factory=list)
    lst: NDB.LeakList | None = None
    tally: NDB.Tally | None = None
    allowed: list[tuple[str, str]] = field(default_factory=list)  # (from, id) 정렬
    ordered: list[tuple[str, str]] = field(default_factory=list)  # (from, id) 학습 입력 순서
    counts: dict[str, Any] = field(default_factory=dict)
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None

    def of(self, role: str) -> list[SM.In]:
        return [x for x in self.inputs if x.role == role]


def _f(item: str, error: str, msg: str) -> checks.Finding:
    return checks.Finding(item, error, msg)


def _body_of(d: Path) -> dict[str, Any]:
    try:
        return dict(M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"])
    except (M.ManifestError, OSError, ValueError, KeyError):
        return {}


def _load(
    out: Path, role: str, index: int | None, ref: Any, f: list[checks.Finding]
) -> SM.In | None:
    label = role if index is None else f"{role}[{index}]"
    try:
        d = A.art_dir(out, ref.path)
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(_f("inputs.manifest", "input_missing", f"{label}: {e}"))
        return None
    if m is None or m.get("content_id") != ref.content_id:
        f.append(
            _f(
                "inputs.manifest",
                "input_missing",
                f"{label}: 산출물이 없거나 content_id 가 파라미터와 다르다({ref.path})",
            )
        )
        return None
    if not type_is_a(m.get("type"), TYPES[role]):
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"{label}: 타입 {m.get('type')!r} ≠ {TYPES[role]!r}(mix.md §54.3 — {role} 는 {TYPES[role]} 만 받음)",
            )
        )
        return None
    return SM.In(role, index, ref, d, m)


def _validate(raw: Mapping[str, Any], f: list[checks.Finding]) -> NearAllowParams | None:
    try:
        return NearAllowParams.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] == "missing" and role in (*TYPES, "leak_list"):
                f.append(
                    _f(
                        "inputs.leak_list_parts" if role == "leak_list" else "inputs.manifest",
                        "input_invalid" if role == "leak_list" else "input_missing",
                        f"필수 입력 {role} 이 없다"
                        + (f" — {NF.NO_LIST}" if role == "leak_list" else ""),
                    )
                )
            else:
                f.append(
                    _f(
                        "params.schema",
                        "param_invalid",
                        f"{'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        return None


# ───────────────────────────── 계획(실행·사후 검사가 같은 함수) ─────────────────────────────


def compute(
    lst: NDB.LeakList, base_dir: Path, replay_dirs: list[Path]
) -> tuple[list[tuple[str, str]], dict[str, Any], NDB.Tally, list[tuple[str, str]]]:
    """허용 집합 — (정렬한 (from, id) 목록, counts, 셈, 학습 입력 순서의 (from, id) 목록). 기록 id 가 글이 아니거나 base 안 중복이면 ValueError."""
    t = NDB.Tally(NDB.Judge.of(lst), "turns")
    base_ok: list[str] = []
    seen: set[str] = set()
    n_base = 0
    for r in iter_shards(base_dir / "records"):
        rid = r.get("id")
        if not isinstance(rid, str) or not rid:
            raise ValueError("base 기록 id 가 글이 아님")
        if rid in seen:
            raise ValueError(f"base 기록 id 중복 {rid}")
        seen.add(rid)
        n_base += 1
        if t.scan(r, SM.record_source(r)) is None:
            base_ok.append(rid)
    rep_seen: Counter[str] = Counter()
    rep_order: list[str] = []  # 되새김 id 첫 등장 순(입력 순 · 파일 순)
    rep_bad: set[str] = set()
    n_rep = 0
    for d in replay_dirs:
        for r in iter_shards(d / "records"):
            rid = r.get("id")
            if not isinstance(rid, str) or not rid:
                raise ValueError("replay 기록 id 가 글이 아님")
            n_rep += 1
            if not rep_seen[rid]:
                rep_order.append(rid)
            rep_seen[rid] += 1
            if t.scan(r, SM.record_source(r)) is not None:
                rep_bad.add(rid)
    rep_ok = sorted(i for i in rep_seen if i not in rep_bad)
    allowed = sorted([("base", i) for i in base_ok] + [("replay", i) for i in rep_ok])
    m = t.measure(lst)
    counts = {
        "base_in": n_base,
        "base_allowed": len(base_ok),
        "replay_in": n_rep,
        "replay_allowed": len(rep_ok),
        "hits": m["hits"],
        "unscannable": m["unscannable"],
    }
    ordered = [("base", i) for i in base_ok] + [
        ("replay", i) for i in rep_order if i not in rep_bad
    ]
    return allowed, counts, t, ordered


def allowed_sha256(allowed: list[tuple[str, str]]) -> str:
    return hashlib.sha256(
        "\n".join(sorted(f"{fr}:{i}" for fr, i in allowed)).encode("utf-8")
    ).hexdigest()


def allow_doc(ctx: Ctx) -> dict[str, Any]:
    p = ctx.params
    assert p is not None and ctx.lst is not None
    return {
        "rule": NDB.RULE,
        "list_content_id": ctx.lst.content_id,
        "inputs": {"base": p.base.content_id, "replay": [r.content_id for r in p.replay]},
        "counts": ctx.counts,
        "allowed_pairs_ordered_sha256": NDB.pairs_ordered_sha256(ctx.ordered),
        "allowed_ids_sha256": allowed_sha256(ctx.allowed),
    }


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[checks.Finding], Ctx]:
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = Ctx()
    p = _validate(raw, f)
    if p is None:
        return f, ctx
    ctx.params = p
    if (x := _load(out, "base", None, p.base, f)) is not None:
        ctx.inputs.append(x)
    for i, ref in enumerate(p.replay):
        if (x := _load(out, "replay", i, ref, f)) is not None:
            ctx.inputs.append(x)
    ctx.lst = NF.load(out, p.leak_list, f)
    if f:
        return f, ctx
    b = ctx.of("base")[0]
    tool, cmd = (b.manifest.get("producer") or {}).get("tool"), _body_of(b.dir).get("command")
    if tool != TOOL or cmd not in BASE_COMMANDS:
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"base({b.name}) 의 생산자가 {tool} {cmd} 입니다 — near-allow 는 mix {'·'.join(BASE_COMMANDS)} 산출만 받습니다(mix.md §54.3)",
            )
        )
    for x in ctx.of("replay"):
        prod = ((x.manifest.get("producer") or {}).get("tool"), _body_of(x.dir).get("command"))
        if prod != REPLAY_PRODUCER:
            f.append(
                _f(
                    "inputs.types",
                    "input_invalid",
                    f"{x.key}({x.name}) 의 생산자가 {prod} 입니다 — 되새김 후보는 respgen selfgen 산출만 받습니다",
                )
            )
    if len({r.content_id for r in p.replay}) != len(p.replay):
        f.append(_f("inputs.types", "input_invalid", "같은 되새김 입력이 두 번 들어옴"))
    for x in ctx.inputs:
        try:
            why = checks._sample_problem(x.manifest, x.dir, consumer_is_sample=False)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(_f("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(_f("upstream.revoked", "upstream_revoked", msg))
    if f:
        return f, ctx
    try:
        ctx.allowed, ctx.counts, ctx.tally, ctx.ordered = compute(
            ctx.lst, b.dir, [x.dir for x in ctx.of("replay")]
        )
    except (OSError, ValueError) as e:
        f.append(_f("inputs.boundary_recheck", "input_invalid", f"기록을 읽지 못함 — {e}"))
        return f, ctx
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


# ───────────────────────────── 본문 · 열쇠 · 실행 ─────────────────────────────


def parents_of(p: NearAllowParams) -> list[dict[str, str]]:
    return [
        {"role": "base", "content_id": p.base.content_id},
        *({"role": "replay", "content_id": r.content_id} for r in p.replay),
    ]


def body_and_key(ctx: Ctx) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — cli 가 이 모듈을 부름(순환 방지)

    p = ctx.params
    assert p is not None
    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in CACHE_IGNORE}
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": CMD,
        "contract_version": NA_CONTRACT_VERSION,
        "params": params,
        "params_hash_excludes": list(CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=NA_CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return body, key


def meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in MEASURES},
    }


def id_rows(allowed: list[tuple[str, str]]) -> list[dict[str, str]]:
    return [{"id": i, "from": fr} for fr, i in allowed]


def run(bundle: Mapping[str, Any], out: Path, t0: float) -> dict[str, Any]:
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            f"params 꾸러미에 outputs.{ROLE}(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(c: Ctx) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(c)
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = precheck(raw, out, key_of=key_of)
    if findings:
        from .cli import _precheck_fail  # noqa: PLC0415

        raise _precheck_fail(findings)
    assert ctx.key is not None and ctx.body is not None and ctx.params is not None
    from .cli import _peak_rss_mb, engine_versions, test_knobs  # noqa: PLC0415

    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, ctx.key, ctx.hit)
        return {ROLE: ctx.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "ids").mkdir()
    rows = id_rows(ctx.allowed)
    for c in range(max(1, -(-len(rows) // ROWS_PER_SHARD))):
        write_jsonl_zst(
            w.path / "ids" / f"shard_{c:06d}.jsonl.zst",
            rows[c * ROWS_PER_SHARD : (c + 1) * ROWS_PER_SHARD],
        )
    (w.path / "allow.json").write_text(
        json.dumps(allow_doc(ctx), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    M.write_resolved_config(w.path, body=ctx.body)
    assert ctx.tally is not None and ctx.lst is not None
    meas: dict[str, Any] = {
        NDB.MEASURE: ctx.tally.measure(ctx.lst),
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
    }
    probs = postcheck(w.path, out=out, measures=meas, params_raw=ctx.body["params"])
    if probs:
        raise Fail(
            "postcheck_failed",
            "; ".join(f"[{n}] {m}" for n, m in probs[:8]),
            [
                {
                    "item": n,
                    "error": "postcheck_failed",
                    "message": m,
                    "recovery": recovery("postcheck_failed"),
                }
                for n, m in probs
            ],
        )
    meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = (
        round(time.monotonic() - t0, 3),
        _peak_rss_mb(),
    )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {CMD} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(ctx.params, k) for k in CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": NA_CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": ctx.key,
            "name": name,
            "type": OUT_TYPE,
            "provenance_class": "derived",
            "parents": parents_of(ctx.params),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": engine_versions(),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(ctx.body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            # 산출에 글이 없음(기록 id 만) — 입력 권리 가운데 가장 좁은 것(되돌려 쓸 때 권리를 넓히지 않게)
            "rights": A.rights_min([x.manifest.get("rights") or {} for x in ctx.inputs]),
            "measures": M.MEASURES_NAME,
        }
    )
    if post := postcheck(final, out=out):
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:
        K.record(out, ctx.key, final)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── 읽기(sft-overlay 가 받음) · 사후 검사 ─────────────────────────────


def read_allow(d: Path) -> tuple[dict[str, Any], dict[str, set[str]]]:
    """허용 집합 산출 → (allow.json, {from: id 집합}). 꼴이 틀리면 ValueError."""
    doc = json.loads((Path(d) / "allow.json").read_text(encoding="utf-8"))
    if not isinstance(doc, Mapping) or set(doc) != set(ALLOW_KEYS):
        raise ValueError(f"allow.json 키 {sorted(doc) if isinstance(doc, Mapping) else doc!r}")
    sets: dict[str, set[str]] = {k: set() for k in FROM}
    for r in iter_shards(Path(d) / "ids"):
        if set(r) != {"id", "from"} or r["from"] not in FROM or not isinstance(r["id"], str):
            raise ValueError(f"ids 줄 꼴 {sorted(r)}")
        sets[r["from"]].add(r["id"])
    return dict(doc), sets


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
) -> list[tuple[str, str]]:
    """types near_allow_ids checks(layout.allow_shards · allow.fields · allow.ids_unique · allow.counts_recount) + 공통 + mix.near_block_residual."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: list[tuple[str, str]] = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    probs += [("artifact.resolved_config", x) for x in M.check_resolved_body(body)]
    if body.get("tool") != TOOL or body.get("command") != CMD or body.get("role") != ROLE:
        return [
            *probs,
            (
                "artifact.resolved_config",
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{body.get('command')}",
            ),
        ]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != MEASURES:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ near-allow 가 내는 이름: 빠짐 {sorted(MEASURES - set(meas))}, 남음 {sorted(set(meas) - MEASURES)}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if not mf.get("files") or rec != now:
            probs.append(("manifest.files_sha256", "files[] 의 sha256 이 비었거나 디스크와 다름"))
    # layout.allow_shards — allow.json · ids/shard_{idx:06d}.jsonl.zst(연속) · resolved_config 만
    have = set(A.content_paths(d))
    shards = sorted(x for x in have if x.startswith("ids/"))
    want = [f"ids/shard_{i:06d}.jsonl.zst" for i in range(len(shards))]
    if shards != want or not shards:
        probs.append(("layout.allow_shards", f"ids 샤드 {shards[:3]} 가 0 부터 연속이 아님"))
    if extra := sorted(have - {"allow.json", M.RESOLVED_CONFIG_NAME, *shards}):
        probs.append(("layout.allow_shards", f"모르는 파일 {extra[:5]}"))
    # allow.fields · allow.ids_unique
    try:
        doc = json.loads((d / "allow.json").read_text(encoding="utf-8"))
        rows = [r for s in shards for r in read_jsonl_zst(d / s)]
    except (OSError, ValueError) as e:
        return [*probs, ("allow.fields", f"allow.json·ids 를 읽지 못함: {e}")]
    if not isinstance(doc, Mapping) or set(doc) != set(ALLOW_KEYS):
        probs.append(("allow.fields", f"allow.json 키 ≠ {list(ALLOW_KEYS)}"))
        return probs
    if doc.get("rule") != NDB.RULE or set(doc.get("counts") or {}) != set(COUNT_KEYS):
        probs.append(
            ("allow.fields", f"rule·counts 칸 {doc.get('rule')}·{sorted(doc.get('counts') or {})}")
        )
    if not isinstance(doc.get("inputs"), Mapping) or set(doc["inputs"]) != {"base", "replay"}:
        probs.append(("allow.fields", "inputs 칸 ≠ {base, replay}"))
    bad = sum(
        1
        for r in rows
        if not (
            isinstance(r, Mapping)
            and set(r) == {"id", "from"}
            and r["from"] in FROM
            and isinstance(r["id"], str)
            and r["id"]
        )
    )
    if bad:
        probs.append(("allow.fields", f"ids 줄 {bad} 의 꼴이 {{id, from: base|replay}} 가 아님"))
        return probs
    pairs = [(r["from"], r["id"]) for r in rows]
    if len(set(pairs)) != len(pairs):
        probs.append(("allow.ids_unique", f"(from, id) 중복 {len(pairs) - len(set(pairs))}"))
    if pairs != sorted(pairs):
        probs.append(("allow.ids_unique", "ids 줄이 (from, id) 순이 아님"))
    if doc.get("allowed_ids_sha256") != allowed_sha256(pairs):
        probs.append(("allow.counts_recount", "allowed_ids_sha256 ≠ ids 줄에서 다시 셈"))
    # allow.counts_recount — 입력을 다시 읽어 같은 함수로 전부 다시 지음(목록·base·replay content_id 대조 포함)
    try:
        p = NearAllowParams.model_validate(raw)
    except ValidationError as e:
        return [*probs, ("allow.counts_recount", f"본문 params 를 읽지 못함: {e.errors()[:2]}")]
    if doc["inputs"] != {
        "base": p.base.content_id,
        "replay": [r.content_id for r in p.replay],
    }:
        probs.append(("allow.counts_recount", "allow.json inputs ≠ 본문 params 의 base·replay"))
    lst, lp = NF.raw_list(out, {"leak_list": p.leak_list.model_dump()})
    if lst is None:
        return [*probs, ("allow.counts_recount", f"지문 목록을 다시 읽지 못함: {lp[:2]}")]
    if doc.get("list_content_id") != lst.content_id:
        probs.append(("allow.counts_recount", "list_content_id ≠ 본문 params 의 leak_list"))
    try:
        allowed, counts, tally, ordered = compute(
            lst,
            A.art_dir(out, p.base.path),
            [A.art_dir(out, r.path) for r in p.replay],
        )
    except (OSError, ValueError) as e:
        return [*probs, ("allow.counts_recount", f"입력을 다시 읽지 못함: {e}")]
    if allowed != pairs:
        probs.append(
            (
                "allow.counts_recount",
                f"허용 집합 {len(pairs)} ≠ 입력에서 다시 지은 {len(allowed)}(차이 {len(set(pairs) ^ set(allowed))})",
            )
        )
    if doc.get("allowed_pairs_ordered_sha256") != NDB.pairs_ordered_sha256(ordered):
        probs.append(("allow.counts_recount", "allowed_pairs_ordered_sha256 ≠ 입력 순서로 다시 셈"))
    if doc.get("counts") != counts:
        probs.append(("allow.counts_recount", "allow.json counts ≠ 입력에서 다시 셈"))
    if meas.get(NDB.MEASURE) != tally.measure(lst):
        probs.append(("allow.counts_recount", f"measure {NDB.MEASURE} ≠ 입력에서 다시 셈"))
    # mix.near_block_residual — 허용한 기록을 같은 함수로 다시 보면 적중 0 · 대조 불가 0
    allow_b = {i for fr, i in pairs if fr == "base"}
    allow_r = {i for fr, i in pairs if fr == "replay"}

    def _allowed_recs() -> Any:
        for r in iter_shards(A.art_dir(out, p.base.path) / "records"):
            if r.get("id") in allow_b:
                yield r
        for ref in p.replay:
            for r in iter_shards(A.art_dir(out, ref.path) / "records"):
                if r.get("id") in allow_r:
                    yield r

    n, hit, unsc = NDB.residual(NDB.Judge.of(lst), _allowed_recs(), "turns")
    if hit or unsc:
        probs.append(
            (NDB.RESIDUAL_CHECK, f"허용한 기록 {n} 가운데 근접 지문 적중 {hit} · 대조 불가 {unsc}")
        )
    probs += [(NDB.RESIDUAL_CHECK, x) for x in NDB.measure_problems(meas.get(NDB.MEASURE), lst)]
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.no_absolute_paths", x) for x in checks._abs_problems(d, roots)]
    return probs
