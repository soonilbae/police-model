# vendored from: packages/pmodel-gen/src/pmodel_gen/audit.py
# sha256: 5b2cac6b45b455b4c90d44c0a1e5346e9c1b09c650f67ab1fc5fc8d4ffb75d17
# SPDX-License-Identifier: Apache-2.0
"""개발 묶음 반입 `audit_import`(엔진 설계 §E9.10 (가)) — 지난 감사 폴더(판 목록)를 산출 `gen_audit` 하나로 고정한다. 원격 0.

공개 자리(다른 모듈이 부름):
- `audit_precheck(tool, p, out, f) -> list[Finding]` — `devaudit.dir_readable`·`devaudit.rounds_declared`·`devaudit.files_pinned` + 공통 입력 검사
- `run_audit_import(tool, *, raw, out, bundle, argv, t0) -> dict` — 산출 역할 `dev_audit`
- `post_dev_audit(tool, d, out, p) -> list[Finding]` — 타입 checks 넷 + `gen.no_secrets` + `artifact.*`
- `read_dev_audit(d) -> (head, rows, labels)` — rejudge·judge_compare 가 읽음
- `dev_audit_boundary_problems(d) -> list[str]` — 소비자 경계 재검사(`inputs.boundary_recheck` — GE86): 타입 checks 넷을 산출만으로

도구는 `GenTool.audit_hooks` 에 `AuditHooks` 를 준다 — 도구 시트 꼴(다르게쓰기 `original/rewrite`·문답 `question/answer/chunk_text`·옛 `prompt_seen_by_judge`)을 읽어
엔진 공통 행 재료(`SheetRow` 꼴 dict)로 바꾸는 일과, 라벨 꼴 가르기·원본 통과분 레코드 읽기·재구성 칸 짓기만 도구 몫이다.

설계 범위 안의 결정(이 판):
- 판 폴더의 숨은 항목(`.` 으로 시작)·하위 폴더는 읽기·고정 대상이 아니다(예 `audit9/.claude` — 감사 작업 중 생긴 에이전트 기록).
- 행의 장부 위치는 ① 원본 단위 장부 시도 줄의 `text_sha256` = 행 글 sha(직접 — `origin.matched = true`) ② 원본 통과분 레코드(보인 글 sha) → 그 레코드의
  `unit_key` → 장부 시도(간접 — 문답 참거짓처럼 시트 글이 바뀐 글일 때, `matched = false`) 순으로 찾고, 둘 다 없으면 원본 없음(`content_id = null`).
  열쇠의 단위 id 만으로는 잇지 않는다 — 같은 조각이 여러 파일럿에 있어 감사한 글이 아닌 다른 글을 가리키게 된다(rejudge 가 장부 위치로 라벨을 붙이므로 위험).
- 재구성 칸이 시트·통과분에 없으면 도구 훅이 원본 run 의 `resolved_config` 파라미터(`_origin_params`)로 배정을 다시 계산할 수 있다(설계 출처 표 셋째).
- `self_judged` = 행의 생성 모델이 원본 단위 장부들의 판정 모델(지금 교차 판정 모델)과 같음 — 판정 모델 이름은 config 가 아니라 원본 장부 `units.json` 에서 읽는다.
- `chunk_absent` = 행 조각 id 의 조각 집합 표지(`#k<8자리>-`)가 원본 단위 장부들의 조각 집합에 없음(audit4 의 `k926570bd`).
- 표집 방식은 감사 폴더에 기록이 없어 `method = unknown`, `by = layer:stratum`, 모집단 = 판 행의 절반 이상이 이어진 원본 단위 장부의 그 층위·층 단위 수(그런 장부가 없으면 null).
- 재구성 불가 이유 순서: chunk_absent → self_judged → (재구성 칸 모자람) 원본을 못 찾았으면 no_origin, 찾았으면 no_request_fields.
- 새 통과분 추가 라벨 판(D2-0478 ② — 열쇠 줄에 `item_id`·`arms`, 층위 `new_pass`)은 행 `origin.item_id` 에 판정 항목 id 를 남긴다. 판정 비교(judge_compare)가 rejudge 를 다시 돌리지 않고
  이 값으로 라벨을 항목에 붙이고, rejudge 는 이 값이 기준 장부 항목에 있으면 장부 위치 잇기로 센다(gc-8 — D2-0486 ③).
"""

from __future__ import annotations

import ast
import os
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .bound import F, M
from .canon import canonical, sha_hex

if TYPE_CHECKING:
    from .gencli import GenTool

OUT_TYPE = "gen_audit"
OUT_ROLE = "dev_audit"
#: 라벨 꼴 → 결함 대응(산출 머리 `schemes` — 엔진 설계 §E9.10 (가) 「결함의 정의」). defect_rule 이 null 인 꼴(qa-v1)은 판정 비교에 쓰지 않음(라벨 defect = null)
SCHEMES: dict[str, dict[str, Any]] = {
    "rp-v1": {"defect_rule": "verdict == fail", "fields": ["verdict", "reasons", "note"]},
    "rp-v1b": {"defect_rule": "verdict == defective", "fields": ["verdict", "reasons", "note"]},
    "rp-v2": {"defect_rule": "verdict == fail", "fields": ["verdict", "reasons", "notes", "note"]},
    "qa-v1": {"defect_rule": None, "fields": ["verdict", "reasons", "note"]},
    "qa-v2": {
        "defect_rule": "strict == fail",
        "fields": ["strict", "strict_reasons", "soft", "note"],
    },
}
LAYERS = ("judge_pass", "judge_fail", "c1_fail", "new_pass", "pair", "unknown")
UNBUILDABLE = ("no_origin", "no_request_fields", "chunk_absent", "self_judged", "label_only")
#: 파일 이름 꼴(GE66) — sheet[<n>|_<몫>].jsonl · key[_<몫>].jsonl · labels[_<몫>]_<감사자>.jsonl
FILE_RE = re.compile(
    r"^(?:(?P<sheet>sheet)(?:(?P<sn>\d+)|_(?P<ss>[a-z]+))?|(?P<key>key)(?:_(?P<ks>[a-z]+))?"
    r"|(?P<labels>labels)(?:_(?P<ls>[a-z]+))?_(?P<rev>[A-Za-z0-9]+))\.jsonl$"
)
CHUNK_SET_RE = re.compile(r"#(k[0-9a-f]{8})-")
ROW_KEYS = {
    "row_id",
    "round",
    "sheet_id",
    "unit_id",
    "layer",
    "gen_model",
    "judge_model",
    "text",
    "text_sha256",
    "judge_input_sha256",
    "source_text",
    "source_sha256",
    "chunk_id",
    "stratum",
    "origin",
    "request",
    "buildable",
}
LABEL_KEYS = {
    "row_id",
    "round",
    "scheme",
    "reviewer",
    "defect",
    "raw_label",
    "reasons",
    "soft",
    "note",
}
HEAD_KEYS = {"tool", "purpose", "rounds", "schemes", "superseded", "counts"}
ROUND_KEYS = {
    "round",
    "scheme",
    "reviewers",
    "n_rows",
    "layers",
    "arms",
    "chunk_set",
    "sampling",
    "origin",
    "files",
}


@dataclass(frozen=True)
class AuditHooks:
    """도구가 주는 시트 꼴 훅(엔진 설계 §E9.10 (가) — 도구 훅 `audit_rows`).

    - `sheet_row(sheet, key) -> dict | None` — 시트 줄 하나(+ 같은 id 의 열쇠 줄)를 행 재료로: {sheet_id, text, source_text, chunk_id, unit_id(흐름 단위 id 후보|None),
      source(원천 이름|None), layer, gen_model|None, judge_model|None, attempt(int|None), c1_reasons[], c2_outcome|None, fields{style|audience|form|answer_span|…},
      item_id?(새 통과분 추가 라벨 판 — 열쇠의 판정 항목 id, 행 `origin.item_id` 로 감)}. None 이면 이 도구 몫이 아님(섞인 폴더).
    - `scheme_of(label) -> str` — 라벨 줄의 꼴(`SCHEMES` 의 이름).
    - `label_fields(label, scheme) -> (raw_label, reasons[], soft[], note)`.
    - `stratum(chunk_id, source) -> str | None` — 파일럿 원천 갈래(기준 장부 단위의 `stratum` 과 같은 어휘).
    - `record_text(record) -> str | None` · `record_info(record) -> dict` — 원본 통과분 레코드의 「보인 글」과 {unit_key, unit_id, fields{…}}.
    - `request(row, fields, origin_attempt) -> (request|None, 모자란 칸[])` — 재구성 칸(출처 순서는 도구가 앎).
    - `default_gen_model` — 열쇠에 생성 모델이 없고 원본도 못 찾은 행의 생성 모델(설계 표 「생성 갈래」 칸 — 이 묶음은 Qwen).
    """

    sheet_row: Callable[[Mapping[str, Any], Mapping[str, Any] | None], dict[str, Any] | None]
    scheme_of: Callable[[Mapping[str, Any]], str]
    label_fields: Callable[[Mapping[str, Any], str], tuple[Any, list[str], list[str], str]]
    stratum: Callable[[str | None, str | None], str | None]
    record_text: Callable[[Mapping[str, Any]], str | None]
    record_info: Callable[[Mapping[str, Any]], dict[str, Any]]
    request: Callable[
        [Mapping[str, Any], Mapping[str, Any], Mapping[str, Any] | None],
        tuple[dict[str, Any] | None, list[str]],
    ]
    default_gen_model: str | None = None


def measure_names(tool_name: str) -> list[str]:
    return [f"{tool_name}.dev_audit.counts", f"{tool_name}.dev_audit.rounds"]


def parse_list(v: Any) -> list[str]:
    """시트·라벨의 목록 칸 — 진짜 목록이거나 「['a', 'b']」 꼴 글(옛 시트가 repr 로 적음). 'None'·빈 값은 빈 목록."""
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v]
    s = str(v).strip()
    if s in ("", "None", "[]"):
        return []
    if s.startswith("["):
        try:
            got = ast.literal_eval(s)
        except (ValueError, SyntaxError):
            return [s]
        return [str(x) for x in got] if isinstance(got, (list, tuple)) else [str(got)]
    return [s]


# ───────────────────────────── 감사 폴더 ─────────────────────────────


def audit_root(audit_dir: str) -> Path:
    """감사 폴더 — 작업 폴더(cwd) 기준 상대 경로(Q-E19 — config 값 `work/p3-baseline`) 또는 절대 경로."""
    p = Path(audit_dir)
    return p if p.is_absolute() else Path(os.getcwd()) / p


def round_files(rdir: Path) -> list[Path]:
    """판 폴더의 읽을 파일 — 보통 파일만, 숨은 항목 제외(설계 범위)."""
    return sorted(x for x in rdir.iterdir() if x.is_file() and not x.name.startswith("."))


def file_sha(path: Path) -> str:
    return sha_hex(path.read_bytes())


def computed_pins(root: Path, rounds: Sequence[str]) -> dict[str, dict[str, str]]:
    return {
        r: {x.name: file_sha(x) for x in round_files(root / r)}
        for r in rounds
        if (root / r).is_dir()
    }


def pins_problems(
    root: Path, rounds: Sequence[str], pins: Mapping[str, Mapping[str, str]] | None
) -> list[str]:
    """`devaudit.files_pinned` — 고정 목록과 실제 파일 sha 대조(GE63). 문장 목록(비면 통과)."""
    got = computed_pins(root, rounds)
    if not pins:
        return ["고정 목록(audit_pins)이 비어 있습니다"]
    bad: list[str] = []
    for r in rounds:
        want = dict(pins.get(r) or {})
        have = got.get(r, {})
        if r not in pins:
            bad.append(f"{r}: 고정 목록에 판이 없음")
            continue
        for name in sorted(set(want) | set(have)):
            if name not in have:
                bad.append(f"{r}/{name}: 고정 목록의 파일이 없음")
            elif name not in want:
                bad.append(f"{r}: 목록 밖 파일 {name}")
            elif want[name] != have[name]:
                bad.append(f"{r}/{name}: 고정 {want[name][:12]} → 지금 {have[name][:12]}")
    return bad


def pins_message(root: Path, rounds: Sequence[str], bad: Sequence[str]) -> str:
    listing = canonical(computed_pins(root, rounds))
    return (
        f"감사 폴더의 파일이 고정 목록과 다릅니다({'; '.join(bad[:6])}). 감사를 고친 것이면 새 판 이름으로 적고 고정 목록을 새로 옮겨 적은 뒤 다시. "
        f"고정 목록이 비어 있으면 아래 목록을 그대로 옮겨 적으세요(config synth.generation.dev_bundle.pins): {listing}"
    )


def classify(rdir: Path) -> tuple[dict[str, list[tuple[str | None, Path]]], list[str]]:
    """판 폴더 파일 → {sheet|key|labels: [(몫 표지|None, 경로)]}, 꼴 밖 파일 이름 목록. labels 는 (몫, 경로) 의 경로 이름에서 감사자를 다시 읽음."""
    got: dict[str, list[tuple[str | None, Path]]] = {"sheet": [], "key": [], "labels": []}
    bad: list[str] = []
    for x in round_files(rdir):
        m = FILE_RE.match(x.name)
        if not m:
            bad.append(x.name)
        elif m.group("sheet"):
            got["sheet"].append((m.group("ss"), x))
        elif m.group("key"):
            got["key"].append((m.group("ks"), x))
        else:
            got["labels"].append((m.group("ls"), x))
    return got, bad


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    import json  # noqa: PLC0415

    out = []
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if ln.strip():
            try:
                out.append(json.loads(ln))
            except ValueError as e:
                raise F.Fail(
                    "audit_source_unreadable",
                    f"감사 폴더 {path.parent.name} 의 {path.name} 을 읽지 못했습니다: {i}행 JSON 아님({e}). "
                    "꼴이 다르면 도구 계약 문서의 「감사 시트 꼴」 절을 보고 파일을 맞춘 뒤 같은 명령을 다시",
                    "devaudit.dir_readable",
                ) from e
    return out


def _mine(files: list[tuple[str | None, Path]], marker: str) -> list[Path]:
    """몫 표지가 있는 파일이 있으면 이 도구 표지 것만, 없으면 표지 없는 것 전부."""
    if any(s is not None for s, _ in files):
        return [p for s, p in files if s == marker]
    return [p for _s, p in files]


# ───────────────────────────── precheck ─────────────────────────────


def _inputs(p: Any, out: Path) -> list[tuple[str, Any]]:
    got: list[tuple[str, Any]] = []
    for role, refs, typ in (
        ("origin_units", p.origin_units, "generation_units"),
        ("origin_texts", p.origin_texts, None),
    ):
        for i, r in enumerate(refs or []):
            if (
                typ is None
            ):  # 통과분 산출 타입은 도구마다 — manifest 의 타입을 그대로 받되 generation_units 는 아님
                d = F.art_dir(out, r.path)
                m = M.read_manifest(d) if d.is_dir() else None
                t = (m or {}).get("type") or "synthetic_text_jsonl"
            else:
                t = typ
            got.append(
                (
                    role,
                    F.load_input(
                        out, f"{role}[{i}]", r.model_dump(), expect_type=t, consumer_is_sample=True
                    ),
                )
            )
    return got


def dir_findings(p: Any) -> list[Any]:
    """`devaudit.rounds_declared`·`devaudit.dir_readable`."""
    f: list[Any] = []
    if not p.rounds:
        return [
            F.Finding(
                "devaudit.rounds_declared",
                "param_invalid",
                "감사 판 목록(rounds — config synth.generation.dev_bundle.<도구>)이 비었습니다",
            )
        ]
    root = audit_root(p.audit_dir or "")
    if not root.is_dir():
        return [
            F.Finding(
                "devaudit.dir_readable",
                "audit_source_unreadable",
                f"감사 폴더 {p.audit_dir} 를 읽지 못했습니다: 폴더가 없음(작업 폴더 기준 상대 경로). 폴더가 지워졌으면 이미 저장한 개발 묶음 산출을 쓰고, 아니면 경로를 고친 뒤 같은 명령을 다시",
            )
        ]
    for r in p.rounds:
        rd = root / r
        if not rd.is_dir():
            f.append(
                F.Finding(
                    "devaudit.rounds_declared",
                    "audit_source_unreadable",
                    f"감사 판 {r} 의 폴더가 {p.audit_dir} 아래에 없습니다 — 판 이름을 폴더와 맞춘 뒤 같은 명령을 다시",
                )
            )
            continue
        got, bad = classify(rd)
        if bad:
            f.append(
                F.Finding(
                    "devaudit.dir_readable",
                    "audit_source_unreadable",
                    f"감사 폴더 {p.audit_dir}/{r} 의 {', '.join(bad)} 을 읽지 못했습니다: 파일 이름이 감사 시트 꼴(sheet·key·labels_<감사자>)이 아님. 도구 계약 문서의 「감사 시트 꼴」 절을 보고 파일 이름을 맞춘 뒤 같은 명령을 다시",
                )
            )
        if not got["labels"]:
            f.append(
                F.Finding(
                    "devaudit.dir_readable",
                    "audit_source_unreadable",
                    f"감사 폴더 {p.audit_dir}/{r} 에 라벨 파일(labels_<감사자>.jsonl)이 없습니다",
                )
            )
    return f


def pins_findings(p: Any) -> list[Any]:
    """`devaudit.files_pinned`."""
    if not p.rounds or not p.audit_dir:
        return []
    root = audit_root(p.audit_dir)
    if not root.is_dir():
        return []
    rounds = [r for r in p.rounds if (root / r).is_dir()]
    bad = pins_problems(root, rounds, p.audit_pins)
    if not bad:
        return []
    return [
        F.Finding("devaudit.files_pinned", "audit_source_changed", pins_message(root, rounds, bad))
    ]


def audit_precheck(tool: GenTool, p: Any, out: Path, f: list[Any]) -> list[Any]:
    """audit_import 시작 전 전수 조사 — 입력(manifest·폐기) · 판 목록 · 폴더·파일 이름 꼴 · 파일 고정."""
    ins: list[tuple[str, Any]] = []
    try:
        ins = _inputs(p, out)
    except F.Fail as e:
        f = f + e.findings
    for why in F.revoked_problems(out, [i.content_id for _r, i in ins]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    f += dir_findings(p)
    f += pins_findings(p)
    return f


# ───────────────────────────── 원본 장부 ─────────────────────────────


class Origins:
    """원본 단위 장부·통과분 산출의 색인 — 글 sha·단위 열쇠·단위 id 로 장부 위치를 찾음."""

    def __init__(self, hooks: AuditHooks, units: Sequence[Any], texts: Sequence[Any]) -> None:
        self.hooks = hooks
        self.ledgers: list[dict[str, Any]] = []
        self.by_sha: dict[str, list[tuple[int, dict[str, Any], dict[str, Any]]]] = {}
        self.by_ukey: dict[str, tuple[int, dict[str, Any], dict[str, Any]]] = {}
        self.by_unit: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        self.chunk_sets: set[str] = set()
        self.judge_models: set[str] = set()
        for li, inp in enumerate(units):
            uj = F.read_json(inp.dir / "units.json")
            lines = list(F.iter_shards(inp.dir / "units"))
            leaf = "slot" if any(ln.get("kind") == "slot" for ln in lines) else "unit"
            self.ledgers.append(
                {
                    "content_id": inp.content_id,
                    "units_json": uj,
                    "lines": {ln["id"]: ln for ln in lines},
                    "leaf": leaf,
                    "params": inp.params(),
                }
            )
            jm = (uj.get("judge_model") or {}).get("name") or (uj.get("model") or {}).get("name")
            if jm:
                self.judge_models.add(str(jm))
            for ln in lines:
                for m in CHUNK_SET_RE.finditer(str(ln["id"])):
                    self.chunk_sets.add(m.group(1))
                self.by_unit.setdefault(str(ln["id"]), []).append((li, ln))
                for a in ln.get("attempts") or []:
                    if a.get("text_sha256"):
                        self.by_sha.setdefault(a["text_sha256"], []).append((li, ln, a))
                    if a.get("unit_key"):
                        self.by_ukey[a["unit_key"]] = (li, ln, a)
        self.rec_by_sha: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        for inp in texts:
            sub = next((s for s in ("documents", "records") if (inp.dir / s).is_dir()), "documents")
            for rec in F.iter_shards(inp.dir / sub):
                t = hooks.record_text(rec)
                if t:
                    self.rec_by_sha.setdefault(sha_hex(t), []).append((inp.content_id, rec))

    def _hits(
        self, row: Mapping[str, Any], text_sha: str
    ) -> tuple[list[tuple[int, Any, Any]], list[tuple[int, Any, Any, dict[str, Any]]]]:
        uid = row.get("unit_id")
        sha_hits = [
            h
            for h in self.by_sha.get(text_sha, [])
            if uid is None or str(h[1]["id"]) == uid or _same_unit(str(h[1]["id"]), uid)
        ]
        rec_hits = []
        for _cid, rec in self.rec_by_sha.get(text_sha) or []:
            info = self.hooks.record_info(rec)
            hit = self.by_ukey.get(str(info.get("unit_key") or ""))
            if hit is not None:
                rec_hits.append((*hit, info))
        return sha_hits, rec_hits

    def ledgers_of(self, row: Mapping[str, Any], text_sha: str) -> set[int]:
        """행이 이어질 수 있는 원본 장부 번호들(판의 다수 장부를 고르는 투표 재료)."""
        sh, rh = self._hits(row, text_sha)
        return {h[0] for h in sh} | {h[0] for h in rh}

    def locate(
        self, row: Mapping[str, Any], text_sha: str, prefer: int | None = None
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any], str]:
        """(장부, 시도, 레코드 정보, 방법) — 방법 = sha|record|none. 같은 글이 여러 파일럿 장부에 있으면 판의 다수 장부(`prefer`)를 먼저.
        열쇠의 단위 id 만으로는 잇지 않는다(같은 조각이 여러 파일럿에 있어 다른 글을 가리킴)."""
        sh, rh = self._hits(row, text_sha)
        if sh:
            mine = [h for h in sh if h[0] == prefer]
            li, _ln, a = _pick(mine or sh, row)
            return self.ledgers[li], a, self._record_for(text_sha), "sha"
        if rh:
            mine = [h for h in rh if h[0] == prefer]
            li, _ln, a, info = (mine or rh)[-1]
            return self.ledgers[li], a, info, "record"
        recs = self.rec_by_sha.get(text_sha) or []
        return None, None, (self.hooks.record_info(recs[0][1]) if recs else {}), "none"

    def _record_for(self, text_sha: str) -> dict[str, Any]:
        recs = self.rec_by_sha.get(text_sha) or []
        return self.hooks.record_info(recs[0][1]) if recs else {}

    def line_of(self, ledger: Mapping[str, Any], attempt: Mapping[str, Any]) -> dict[str, Any]:
        for ln in ledger["lines"].values():
            if attempt in (ln.get("attempts") or []):
                return dict(ln)
        return {}


def _same_unit(line_id: str, uid: str) -> bool:
    """문답 자리 id 는 꼴 표지(`~<꼴>`)가 붙을 수도 안 붙을 수도 있다 — 표지를 뗀 몸이 같으면 같은 자리."""
    return line_id.split("~")[0] == uid.split("~")[0]


def _pick(hits: list[tuple[int, Any, Any]], row: Mapping[str, Any]) -> tuple[int, Any, Any]:
    """같은 글이 여러 장부·시도에 있으면 — 열쇠의 시도 번호가 맞는 것 → 마지막 장부(가장 새 파일럿)."""
    if row.get("attempt") is not None:
        same = [h for h in hits if h[2].get("attempt") == row["attempt"]]
        if same:
            hits = same
    return hits[-1]


def _layer_of_line(ln: Mapping[str, Any]) -> str:
    if ln.get("status") == "generated":
        return "judge_pass"
    if ln.get("status") == "check_failed" and ln.get("stage") == "c1":
        return "c1_fail"
    if ln.get("status") == "check_failed":
        return "judge_fail"
    return "unknown"


# ───────────────────────────── 행·라벨 짓기 ─────────────────────────────


@dataclass
class Built:
    head: dict[str, Any]
    rows: list[dict[str, Any]]
    labels: list[dict[str, Any]]
    measures_rounds: dict[str, Any]


def build(tool: GenTool, p: Any, units: Sequence[Any], texts: Sequence[Any]) -> Built:
    """감사 판들 → (머리, 행, 라벨). 실패는 F.Fail(audit_source_unreadable·audit_join_failed)."""
    hooks: AuditHooks = tool.audit_hooks
    root = audit_root(p.audit_dir or "")
    org = Origins(hooks, units, texts)
    rows: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []
    rounds_doc: list[dict[str, Any]] = []
    superseded: list[dict[str, str]] = []
    by_round_ids: dict[str, dict[str, str]] = {}  # 판 → 시트 id → row_id
    other_ids: dict[str, set[str]] = {}  # 판 → 다른 도구 몫 시트 id(라벨이 있어도 잇기 실패가 아님)
    mrounds: dict[str, Any] = {}
    for rnd in p.rounds or []:
        rdir = root / rnd
        files, _bad = classify(rdir)
        sheets = _mine(files["sheet"], tool.audit_marker)
        keys = _mine(files["key"], tool.audit_marker)
        lab_files = [
            (pth, FILE_RE.match(pth.name).group("rev"))  # type: ignore[union-attr]
            for s, pth in files["labels"]
            if (s == tool.audit_marker if any(x is not None for x, _ in files["labels"]) else True)
        ]
        key_by_id: dict[str, dict[str, Any]] = {}
        for kp in keys:
            for k in read_jsonl(kp):
                key_by_id[str(k.get("id"))] = k
        rr: list[dict[str, Any]] = []
        ids: dict[str, str] = {}
        others: set[str] = set()
        gots: list[dict[str, Any]] = []
        for sp in sheets:
            for s in read_jsonl(sp):
                sid = str(s.get("id"))
                k = key_by_id.get(sid)
                if tool.audit_task and (
                    (k is not None and k.get("task") not in (None, tool.audit_task))
                    or (s.get("task") not in (None, tool.audit_task))
                ):
                    others.add(sid)
                    continue
                got = hooks.sheet_row(s, k)
                if got is None:
                    others.add(sid)
                    continue
                gots.append(got)
        votes: Counter[int] = Counter()
        for got in gots:
            votes.update(org.ledgers_of(got, sha_hex(str(got.get("text") or ""))))
        prefer = votes.most_common(1)[0][0] if votes else None
        for got in gots:
            row = _row(tool, org, rnd, got, prefer)
            ids[str(got["sheet_id"])] = row["row_id"]
            rr.append(row)
        by_round_ids[rnd] = ids
        other_ids[rnd] = others
        rows.extend(rr)
        # 라벨 — 라벨 줄의 sheet 칸이 다른 판이면 그 판 행에 붙음(라벨만 있는 판 — audit6)
        schemes: Counter[str] = Counter()
        reviewers: list[str] = []
        unjoined = 0
        attached: Counter[str] = Counter()
        nl = 0
        for lp, rev in lab_files:
            reviewers.append(rev)
            for lb in read_jsonl(lp):
                target = str(lb.get("sheet") or rnd)
                sid = str(lb.get("id"))
                rid = by_round_ids.get(target, {}).get(sid)
                if rid is None:
                    if sid in other_ids.get(target, set()):
                        continue  # 다른 도구 몫 행의 라벨
                    unjoined += 1
                    continue
                scheme = hooks.scheme_of(lb)
                raw, reasons, soft, note = hooks.label_fields(lb, scheme)
                labels.append(
                    {
                        "row_id": rid,
                        "round": rnd,
                        "scheme": scheme,
                        "reviewer": rev,
                        "defect": _defect(scheme, raw),
                        "raw_label": raw,
                        "reasons": reasons,
                        "soft": soft,
                        "note": note,
                    }
                )
                schemes[scheme] += 1
                nl += 1
                if target != rnd:
                    attached[target] += 1
        if unjoined:
            raise F.Fail(
                "audit_join_failed",
                f"{rnd} 의 라벨 {unjoined} 줄이 시트 행과 이어지지 않습니다(id 가 시트에 없음). 감사 폴더의 key·labels 짝을 확인하고, 라벨만 있는 판이면 붙을 앞 판을 config 판 목록에 함께 적은 뒤 다시",
                "devaudit.labels_join",
            )
        for tgt in sorted(attached):
            superseded.append({"round": tgt, "by": rnd})
        scheme = schemes.most_common(1)[0][0] if schemes else None
        rounds_doc.append(
            _round_doc(rnd, scheme, sorted(set(reviewers)), rr, org, rdir, attached, nl)
        )
        mrounds[rnd] = {
            "n_rows": len(rr),
            "n_labels": nl,
            "layers": dict(sorted(Counter(r["layer"] for r in rr).items())),
            "origin_matched": sum(1 for r in rr if r["origin"].get("matched")),
            "attached_to": dict(sorted(attached.items())) or None,
        }
    _finish_rows(rows, org)
    by_row: dict[str, list[dict[str, Any]]] = {}
    for lb in labels:
        by_row.setdefault(lb["row_id"], []).append(lb)
    for rd in rounds_doc:
        mrounds[rd["round"]]["agreed_defect"] = _agreed(
            [r for r in rows if r["round"] == rd["round"]], by_row
        )
    unb = Counter(r.get("unbuildable_reason") for r in rows if not r["buildable"])
    head = {
        "tool": tool.name,
        "purpose": "dev",
        "rounds": rounds_doc,
        "schemes": {k: dict(v) for k, v in SCHEMES.items()},
        "superseded": superseded,
        "counts": {
            "rows": len(rows),
            "buildable": sum(1 for r in rows if r["buildable"]),
            "unbuildable": {k: unb[k] for k in UNBUILDABLE if unb.get(k)},
        },
    }
    rows.sort(key=lambda r: r["row_id"])
    labels.sort(key=lambda x: (x["row_id"], x["round"], x["reviewer"]))
    return Built(head, rows, labels, mrounds)


def _defect(scheme: str, raw: Any) -> bool | None:
    rule = (SCHEMES.get(scheme) or {}).get("defect_rule")
    if rule is None or raw is None:
        return None
    want = rule.split("==")[1].strip()
    return str(raw) == want


def _agreed(
    rows: Sequence[Mapping[str, Any]], by_row: Mapping[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    """판의 일치 결함 — 판의 행마다 마지막 라벨 판(행 판 자신 또는 붙은 판)의 감사자 모두 결함. 층위별 {n, defect}."""
    out: dict[str, dict[str, int]] = {}
    for r in rows:
        lbs = [x for x in by_row.get(r["row_id"], []) if x["defect"] is not None]
        if not lbs:
            continue
        last = max({x["round"] for x in lbs}, key=lambda z: (z != r["round"], z))
        per = {x["reviewer"]: x["defect"] for x in lbs if x["round"] == last}
        c = out.setdefault(r["layer"], {"n": 0, "defect": 0, "split_or_single": 0})
        c["n"] += 1
        if len(per) >= 2 and all(per.values()):
            c["defect"] += 1
        elif len(per) < 2 or any(per.values()):
            c["split_or_single"] += 1
    return out


def _row(
    tool: GenTool, org: Origins, rnd: str, got: Mapping[str, Any], prefer: int | None = None
) -> dict[str, Any]:
    hooks: AuditHooks = tool.audit_hooks
    text = str(got.get("text") or "")
    src = str(got.get("source_text") or "")
    tsha = sha_hex(text)
    ledger, att, info, how = org.locate(got, tsha, prefer)
    origin: dict[str, Any] = {"content_id": None, "matched": False, "how": how}
    line: dict[str, Any] = {}
    if ledger is not None and att is not None:
        line = org.line_of(ledger, att)
        origin = {
            "content_id": ledger["content_id"],
            "unit_id": str(line.get("id")),
            "attempt": int(att.get("attempt", 0)),
            "unit_key": att.get("unit_key"),
            "c1_reasons": [x["check"] for x in att.get("c1_failed") or []],
            "c2_outcome": ((line.get("c2") or {}).get("outcome") if line.get("c2") else None),
            "matched": att.get("text_sha256") == tsha,
            "how": how,
        }
    if got.get("item_id"):
        # 새 통과분 추가 라벨 판(층위 new_pass) — 감사 열쇠가 가리키는 판정 항목 id(rejudge items 의 item_id). judge_compare 가 이 값으로 행을 항목에 붙임
        origin["item_id"] = str(got["item_id"])
    chunk_id = got.get("chunk_id") or (
        str(line.get("chunk_id") or line.get("unit_id") or "") or None
    )
    if chunk_id and "@" in chunk_id:
        chunk_id = chunk_id.split("@")[0]
    fields = {
        **dict(info.get("fields") or {}),
        **{k: v for k, v in (got.get("fields") or {}).items() if v is not None},
    }
    sources = {
        k: ("sheet" if (got.get("fields") or {}).get(k) is not None else "texts") for k in fields
    }
    if ledger is not None:
        fields["_origin_params"] = ledger.get("params") or {}
    gen_model = (
        got.get("gen_model")
        or ((ledger or {}).get("units_json", {}).get("model") or {}).get("name")
        or hooks.default_gen_model
    )
    judge_model = got.get("judge_model")
    if judge_model is None and ledger is not None:
        uj = ledger["units_json"]
        judge_model = (uj.get("judge_model") or {}).get("name") or (uj.get("model") or {}).get(
            "name"
        )
    row: dict[str, Any] = {
        "row_id": f"{rnd}:{got['sheet_id']}",
        "round": rnd,
        "sheet_id": str(got["sheet_id"]),
        "unit_id": got.get("unit_id"),
        "layer": got.get("layer") or "unknown",
        "gen_model": gen_model,
        "judge_model": judge_model,
        "text": text,
        "text_sha256": tsha,
        "judge_input_sha256": None,
        "source_text": src,
        "source_sha256": sha_hex(src),
        "chunk_id": chunk_id,
        "stratum": hooks.stratum(chunk_id, got.get("source")),
        **{k: v for k, v in fields.items() if k in ("style", "form")},
        "origin": origin,
        "_fields": fields,
        "_sources": sources,
        "_attempt": got.get("attempt"),
        "_line": line,
        "_att": att,
    }
    return row


def _finish_rows(rows: list[dict[str, Any]], org: Origins) -> None:
    """재구성 칸·buildable — 원본 판정 모델·조각 집합을 다 읽은 뒤(행마다 같은 기준)."""
    for row in rows:
        fields = row.pop("_fields")
        sources = row.pop("_sources")
        attempt = row.pop("_attempt")
        line = row.pop("_line")
        att = row.pop("_att")
        hooks: AuditHooks = org.hooks
        req, missing = hooks.request(
            {**row, "attempt": attempt, "line": line},
            {**fields, "_sources": sources},
            att,
        )
        row["request"] = req
        cs = {m.group(1) for m in CHUNK_SET_RE.finditer(str(row.get("chunk_id") or ""))}
        reason = None
        if org.chunk_sets and cs and not cs & org.chunk_sets:
            reason = "chunk_absent"
        elif row.get("gen_model") and row["gen_model"] in org.judge_models:
            reason = "self_judged"
        elif missing or req is None:
            reason = "no_origin" if row["origin"].get("content_id") is None else "no_request_fields"
        row["buildable"] = reason is None
        if reason is not None:
            row["unbuildable_reason"] = reason


def _round_doc(
    rnd: str,
    scheme: str | None,
    reviewers: list[str],
    rr: Sequence[Mapping[str, Any]],
    org: Origins,
    rdir: Path,
    attached: Mapping[str, int],
    n_labels: int,
) -> dict[str, Any]:
    arms = Counter(f"{r.get('gen_model')}→{r.get('judge_model')}" for r in rr)
    sets = sorted(
        {m.group(1) for r in rr for m in CHUNK_SET_RE.finditer(str(r.get("chunk_id") or ""))}
    )
    origin: list[dict[str, Any]] = []
    by_cid = Counter(r["origin"]["content_id"] for r in rr if r["origin"].get("content_id"))
    for cid, n in sorted(by_cid.items()):
        origin.append(
            {
                "role": "units",
                "content_id": cid,
                "matched": sum(
                    1
                    for r in rr
                    if r["origin"].get("content_id") == cid and r["origin"].get("matched")
                ),
                "rows": n,
            }
        )
    if rr and not by_cid:
        origin.append(
            {
                "role": "units",
                "content_id": None,
                "matched": 0,
                "why": "원본 단위 장부를 입력에서 찾지 못함 — 시트 글을 그대로 고정",
            }
        )
    # 표집(GE71) — 모집단 = 행이 가장 많이 이어진 원본 장부의 그 층위·층 단위 수
    strata: dict[str, dict[str, Any]] = {}
    # 판 행의 절반 이상이 한 원본 장부에 이어졌을 때만 그 장부를 모집단으로 — 아니면(옛 판) 모집단을 모름(null)
    top = by_cid.most_common(1)[0] if by_cid else None
    main = (
        next((ld for ld in org.ledgers if ld["content_id"] == top[0]), None)
        if top is not None and top[1] * 2 >= len(rr)
        else None
    )
    pop: Counter[str] = Counter()
    if main is not None:
        for ln in main["lines"].values():
            if ln.get("kind", "unit") != main["leaf"] or ln.get("status") == "skipped":
                continue
            cid = str(ln.get("chunk_id") or ln["id"]).split("@")[0]
            pop[f"{_layer_of_line(ln)}:{org.hooks.stratum(cid, None)}"] += 1
    for r in rr:
        k = f"{r['layer']}:{r.get('stratum')}"
        s = strata.setdefault(
            k, {"sampled": 0, "population": pop.get(k) if main is not None else None}
        )
        s["sampled"] += 1
    files = []
    for x in round_files(rdir):
        n = sum(1 for ln in x.read_text(encoding="utf-8").splitlines() if ln.strip())
        files.append({"name": x.name, "sha256": file_sha(x), "rows": n})
    return {
        "round": rnd,
        "scheme": scheme,
        "reviewers": reviewers,
        "n_rows": len(rr),
        "n_labels": n_labels,
        "layers": dict(sorted(Counter(r["layer"] for r in rr).items())),
        "arms": dict(sorted(arms.items())),
        "chunk_set": sets[0] if len(sets) == 1 else (sets or None),
        "sampling": {
            "method": "unknown",
            "by": "layer:stratum",
            "strata": dict(sorted(strata.items())),
        },
        "origin": origin,
        "files": files,
        **({"label_only_for": dict(sorted(attached.items()))} if attached and not rr else {}),
    }


# ───────────────────────────── 실행 ─────────────────────────────


def run_audit_import(
    tool: GenTool,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    del t0
    p = tool.params_cls.model_validate(raw)
    ins = _inputs(p, out)
    root = audit_root(p.audit_dir or "")
    rounds = list(p.rounds or [])
    bad = pins_problems(root, rounds, p.audit_pins)
    if bad:  # precheck 뒤 파일이 바뀐 경우까지(같은 run 열쇠로 다른 내용을 고정하지 않게)
        raise F.Fail(
            "audit_source_changed", pins_message(root, rounds, bad), "devaudit.files_pinned"
        )
    body = F.resolved_body(
        role=OUT_ROLE,
        command="audit_import",
        params=tool.params_for(p, "audit_import", "builtin"),
        cache_ignore=tool.cache_ignore,
    )
    parents = [{"role": r, "content_id": i.content_id} for r, i in ins]
    key = F.derivation_key(body, parents)
    name = str((bundle.get("outputs") or {}).get(OUT_ROLE) or f"{tool.name}-dev-audit")
    hit = F.cached(out, key, name)
    if hit is not None:
        return {OUT_ROLE: hit.relative_to(out).as_posix(), "cached": {OUT_ROLE: True}}
    built = build(
        tool,
        p,
        [i for r, i in ins if r == "origin_units"],
        [i for r, i in ins if r == "origin_texts"],
    )
    names = measure_names(tool.name)
    jrows = judge_compare_rows(built.rows, built.labels)
    m: dict[str, Any] = {
        names[0]: {
            **built.head["counts"],
            "labels": len(built.labels),
            "rounds": len(built.head["rounds"]),
            "judge_compare_rows": jrows,
        },
        names[1]: built.measures_rounds,
    }

    def write(d: Path) -> None:
        F.write_json(d / "audit.json", built.head)
        F.write_sharded(d / "rows", built.rows, 2000)
        F.write_sharded(d / "labels", built.labels, 5000)

    from .output import commit_outcomes  # noqa: PLC0415

    # 계보 등급 synthetic(types.toml gen_audit — 모델이 만든 글을 담음) — `F.commit` 은 derived 로 고정하므로 등급을 받는 확정 틀을 씀
    spec = {
        "role": OUT_ROLE,
        "type": OUT_TYPE,
        "name": name,
        "body": body,
        "parents": parents,
        "rights": F.rights_min([]),
        "write": write,
        "key": key,
        "measures": m,
        "postcheck": lambda d, _sib: post_dev_audit(tool, d, out, p),
        "provenance": "synthetic",
    }
    final = commit_outcomes(
        out,
        [spec],
        ledger_tool=tool.name,
        tool_version=tool.version,
        contract_version=tool.contract_version,
        engine={"name": "builtin", "versions": {"zstandard": F.zstandard.__version__}},
        argv=argv,
        bundle=bundle,
        command="audit_import",
        ignored={k: raw[k] for k in tool.cache_ignore if k in raw},
        meaning=tool.meaning,
    )[OUT_ROLE]
    return {OUT_ROLE: final.relative_to(out).as_posix(), "cached": {OUT_ROLE: False}}


def judge_compare_rows(
    rows: Sequence[Mapping[str, Any]], labels: Sequence[Mapping[str, Any]]
) -> dict[str, int]:
    """판정 비교에 들어갈 수 있는 라벨 행 수(상한 대조 — 설계 (가) 「230 이하」): 판정 층위(통과·탈락)이고 defect 가 있는 감사자 라벨이 둘 이상. buildable 여부별."""
    revs: dict[str, set[str]] = {}
    for lb in labels:
        if lb.get("defect") is not None:
            revs.setdefault(str(lb["row_id"]), set()).add(f"{lb['round']}/{lb['reviewer']}")
    out = {"labelled": 0, "buildable": 0}
    for r in rows:
        if r["layer"] not in ("judge_pass", "judge_fail"):
            continue
        rv = revs.get(r["row_id"], set())
        per_round = Counter(x.split("/")[0] for x in rv)
        if per_round and max(per_round.values()) >= 2:
            out["labelled"] += 1
            out["buildable"] += bool(r["buildable"])
    return out


# ───────────────────────────── 검사 ─────────────────────────────


def read_dev_audit(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """gen_audit 산출 읽기 — (머리, 행, 라벨)."""
    d = Path(d)
    return (
        F.read_json(d / "audit.json"),
        list(F.iter_shards(d / "rows")),
        list(F.iter_shards(d / "labels")),
    )


def fields_problems(
    head: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], labels: Sequence[Mapping[str, Any]]
) -> list[str]:
    """`devaudit.fields` — 머리·행·라벨 키 · rounds 의 n_rows 합 = 행 수 · layers 합 = n_rows · buildable 이면 request 칸이 있음."""
    bad: list[str] = []
    miss = HEAD_KEYS - set(head)
    if miss:
        bad.append(f"audit.json 머리 키가 없음: {sorted(miss)}")
        return bad
    if head.get("purpose") not in ("dev", "selection"):
        bad.append(f"purpose {head.get('purpose')!r} 는 dev|selection 이 아님")
    for rd in head["rounds"]:
        mk = ROUND_KEYS - set(rd)
        if mk:
            bad.append(f"판 {rd.get('round')}: 키가 없음 {sorted(mk)}")
        elif sum((rd.get("layers") or {}).values()) != rd["n_rows"]:
            bad.append(
                f"판 {rd['round']}: layers 합 {sum(rd['layers'].values())} ≠ n_rows {rd['n_rows']}"
            )
    if sum(int(rd.get("n_rows") or 0) for rd in head["rounds"]) != len(rows):
        bad.append(f"rounds 의 n_rows 합 ≠ 행 수 {len(rows)}")
    seen: set[str] = set()
    for r in rows:
        mk = ROW_KEYS - set(r)
        if mk:
            bad.append(f"행 {r.get('row_id')}: 키가 없음 {sorted(mk)}")
            continue
        if r["row_id"] in seen:
            bad.append(f"행 id 중복 {r['row_id']}")
        seen.add(r["row_id"])
        if r["layer"] not in LAYERS:
            bad.append(f"행 {r['row_id']}: 층위 {r['layer']!r} 가 어휘 밖")
        if r["buildable"] and not r.get("request"):
            bad.append(f"행 {r['row_id']}: buildable 인데 request 가 없음")
        if not r["buildable"] and r.get("unbuildable_reason") not in UNBUILDABLE:
            bad.append(
                f"행 {r['row_id']}: 재구성 불가 이유 {r.get('unbuildable_reason')!r} 가 어휘 밖"
            )
    if [r["row_id"] for r in rows] != sorted(r["row_id"] for r in rows):
        bad.append("행이 row_id 순이 아님")
    for lb in labels:
        mk = LABEL_KEYS - set(lb)
        if mk:
            bad.append(f"라벨 {lb.get('row_id')}: 키가 없음 {sorted(mk)}")
        elif lb["scheme"] not in head["schemes"]:
            bad.append(f"라벨 {lb['row_id']}: 꼴 {lb['scheme']!r} 가 머리 schemes 에 없음")
    return bad


def labels_join_problems(
    rows: Sequence[Mapping[str, Any]], labels: Sequence[Mapping[str, Any]]
) -> list[str]:
    """`devaudit.labels_join` — 라벨의 row_id 가 모두 rows 에 있음 · (round, reviewer) 마다 한 행에 한 라벨."""
    ids = {r["row_id"] for r in rows}
    bad = [
        f"라벨의 row_id {lb['row_id']} 가 행에 없음" for lb in labels if lb.get("row_id") not in ids
    ]
    c = Counter((lb.get("row_id"), lb.get("round"), lb.get("reviewer")) for lb in labels)
    bad += [f"행 {k[0]} 에 판 {k[1]} 감사자 {k[2]} 라벨이 {n}줄" for k, n in c.items() if n > 1]
    return bad


def text_sha_problems(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """`devaudit.text_sha` — text_sha256·source_sha256 이 글에서 다시 계산한 값과 같음(judge_input_sha256 은 비어 있을 수 있어 대조하지 않음 — GE75)."""
    bad: list[str] = []
    for r in rows:
        if sha_hex(str(r.get("text") or "")) != r.get("text_sha256"):
            bad.append(f"행 {r['row_id']}: text_sha256 이 글과 다름")
        if sha_hex(str(r.get("source_text") or "")) != r.get("source_sha256"):
            bad.append(f"행 {r['row_id']}: source_sha256 이 원문과 다름")
    return bad


def origin_problems(
    rows: Sequence[Mapping[str, Any]], ledgers: Mapping[str, Mapping[str, Any]] | None
) -> list[str]:
    """`devaudit.origin_matches` — origin.content_id 가 있으면 그 장부에서 같은 장부 위치(unit_id·attempt)의 시도를 찾고, 그 시도 text_sha256 = 행 글 sha 가 `matched` 와 일치.
    `ledgers`(content_id → {id: 단위 줄}) 가 None 이면(산출만으로 — 경계 재검사) 칸 꼴만 본다."""
    bad: list[str] = []
    for r in rows:
        o = r.get("origin") or {}
        cid = o.get("content_id")
        if not cid:
            continue
        if not isinstance(o.get("unit_id"), str) or not isinstance(o.get("attempt"), int):
            bad.append(f"행 {r['row_id']}: origin 에 장부 위치(unit_id·attempt)가 없음")
            continue
        if ledgers is None:
            continue
        lines = ledgers.get(cid)
        if lines is None:
            bad.append(f"행 {r['row_id']}: origin 장부 {cid[:24]} 가 입력에 없음")
            continue
        ln = lines.get(o["unit_id"])
        atts = (ln or {}).get("attempts") or []
        att = next((a for a in atts if a.get("attempt") == o["attempt"]), None)
        if att is None:
            bad.append(f"행 {r['row_id']}: 장부에 {o['unit_id']} 시도 {o['attempt']} 가 없음")
        elif (att.get("text_sha256") == r["text_sha256"]) != bool(o.get("matched")):
            bad.append(f"행 {r['row_id']}: 시도 글 sha 대조가 matched {o.get('matched')} 와 다름")
    return bad


def dev_audit_boundary_problems(d: Path) -> list[str]:
    """소비자 경계 재검사(GE86) — 타입 checks 넷을 산출만으로(원본 장부 대조는 칸 꼴만)."""
    try:
        head, rows, labels = read_dev_audit(d)
    except (OSError, ValueError, KeyError) as e:
        return [f"gen_audit 를 읽지 못함 — {type(e).__name__}: {e}"]
    return (
        fields_problems(head, rows, labels)
        + labels_join_problems(rows, labels)
        + text_sha_problems(rows)
        + origin_problems(rows, None)
    )


def post_dev_audit(tool: GenTool, d: Path, out: Path, p: Any) -> list[Any]:
    """postcheck — `devaudit.fields`·`devaudit.labels_join`·`devaudit.text_sha`·`devaudit.origin_matches` + `gen.no_secrets` + `artifact.*`."""
    from . import gencheck as GK  # noqa: PLC0415, N812 — gencheck 가 이 모듈 래퍼를 표에 둠

    f: list[Any] = []
    for fn in ("audit.json",):
        if not (Path(d) / fn).is_file():
            return [F.Finding("devaudit.fields", "postcheck_failed", f"{fn} 가 없습니다")]
    head, rows, labels = read_dev_audit(d)
    f += [
        F.Finding("devaudit.fields", "postcheck_failed", x)
        for x in fields_problems(head, rows, labels)
    ]
    f += [
        F.Finding("devaudit.labels_join", "postcheck_failed", x)
        for x in labels_join_problems(rows, labels)
    ]
    f += [F.Finding("devaudit.text_sha", "postcheck_failed", x) for x in text_sha_problems(rows)]
    ledgers: dict[str, dict[str, Any]] | None = {}
    try:
        for i, r in enumerate(p.origin_units or []):
            inp = F.load_input(
                out,
                f"origin_units[{i}]",
                r.model_dump(),
                expect_type="generation_units",
                consumer_is_sample=True,
            )
            ledgers[inp.content_id] = {ln["id"]: ln for ln in F.iter_shards(inp.dir / "units")}  # type: ignore[index]
    except F.Fail:
        ledgers = None
    f += [
        F.Finding("devaudit.origin_matches", "postcheck_failed", x)
        for x in origin_problems(rows, ledgers)
    ]
    f += GK.secret_scan(Path(d))
    return f + F.common_postcheck(d, measure_names(tool.name))


__all__ = [
    "SCHEMES",
    "AuditHooks",
    "audit_precheck",
    "dev_audit_boundary_problems",
    "parse_list",
    "post_dev_audit",
    "read_dev_audit",
    "run_audit_import",
]
