# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 두 글자 별칭(AL)
"""sft-overlay 풀이 몫 규칙 `rsn-share-1`(판 15 — docs/tools/mix.md §52, 사람 결정 D2-0999).

- 대상 = sft-overlay 산출 기록 전부(덧씌움 적용 · 되돌림 · 원 응답 유지 · swap 없는 base 줄 · 되새김).
- 답 줄 기록 = respgen `srw-split-1`(respgen.md §22.4 ①)과 같은 판정 함수(`split_kind` — 아래 생성된 사본)가 answer_line 이라 한 기록.
  판정 분모는 답 줄 기록만이고 되새김은 답 줄 꼴이어도 판정 밖(§52.1 ② — 서술형·되새김은 보고만).
- 풀이 글 = respgen `rsn-1`(`rationale_text` 사본 — 마지막 assistant 글에서 마지막 답 줄을 뺀 글, NFC · 앞뒤 공백 지움).
  자유 글·다턴·되새김(보고 칸 all)은 마지막 assistant 글 전부를 같은 함수(kind = free)로.
- 풀이 있음 = 풀이 토큰(입력 tokenizer — 학습 출발 모델) ≥ RSN_SHARE_CUT_V1 = 32.
- 몫 = 풀이 있음 답 줄 기록 ÷ 답 줄 기록(분모 0 이면 null — 판정하지 않음). 하한(rationale_min_share)이 있고 몫 < 하한이면
  사후 검사 mix.rationale_share 실패 → 오류 share_unmet(산출을 내지 않음). 몫을 맞추려고 기록을 빼거나 고르지 않는다(판정만).

생성된 사본 두 가지(손으로 고치지 않는다 — `python -m pmodel_mix toolspec --sync-copies`, 대조는 `toolspec --check`):
① `_rsn_answer_line.py` = 검증기 정본 packages/pmodel-verify 의 answer_line.py(answer-line-1) 바이트 사본(머리 두 줄 = 원본 경로·sha256 —
  다른 도구의 _vendor/pmodel_verify 사본과 같은 꼴). ② 아래 「생성된 사본」 구역 = tools/respgen selfrules.py 의 함수 넷(소스 그대로).
도구끼리 import 하지 않는다(설계 §2.3 규칙 1) — 원본은 개발 시점 대조에만 읽음.
"""

from __future__ import annotations

import ast
import hashlib
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from . import _rsn_answer_line as AL

RULE = "rsn-share-1"
#: 풀이 있음 눈금(계약 상수 — respgen RSN_CUTS_V1 의 눈금 하나 · 사람 결정 D2-0999 「share_ge.32」)
RSN_SHARE_CUT_V1 = 32
#: by_origin 칸(§52.2) — 산출 기록의 출처
ORIGINS = ("swapped_new", "restored", "kept_original", "base_only", "replay")
#: by_route 칸(§52.2) — 산출에서 swap 줄인 기록(swapped_new·kept_original)의 respgen 경로(meta.selfrw.route).
#: kept_original = 적용 안 됨(selfrw.applied 거짓) · none = 적용됐는데 route 칸 없음(경로를 적지 않는 모드)
ROUTES = ("teacher_correct", "rewritten_with_answer", "facts_rewrite", "kept_original", "none")
#: 판 16 §55.2 「풀이 몫」 — swap-apply 처리군 혼합의 by_origin 칸(gen_swap = 교체로 들어간 qgen 기록 · 나머지는 기준 혼합 줄을 바이트로 가름:
#: restored 는 base 줄과 바이트가 같아 base_only 로 셈)
SWAP_ORIGINS = ("gen_swap", "swapped_new", "kept_original", "base_only", "replay")
#: gen_swap 줄의 경로(meta.qgen.answer.route — respgen qanswer) — selfrw 경로(by_route)와 섞지 않음. none = route 칸 없음
GEN_ROUTES = ("teacher_correct", "rewritten_with_answer", "none")

# 원본 자리(저장소 뿌리 기준 — 개발 시점 대조·생성에만)
REPO_ROOT = Path(__file__).resolve().parents[4]
AL_ORIGIN = "packages/pmodel-verify/src/pmodel_verify/answer_line.py"
SR_ORIGIN = "tools/respgen/src/pmodel_respgen/selfrules.py"
COPIED_FUNCS = ("last_line", "turns", "split_kind", "rationale_text")
_BEGIN = "# ── 생성된 사본 시작(손으로 고치지 않는다 — toolspec --sync-copies · 원본 tools/respgen/src/pmodel_respgen/selfrules.py) ──\n"
_END = "# ── 생성된 사본 끝 ──\n"

# ── 생성된 사본 시작(손으로 고치지 않는다 — toolspec --sync-copies · 원본 tools/respgen/src/pmodel_respgen/selfrules.py) ──


def last_line(text: str) -> tuple[int, str] | None:
    """(줄 번호, 마지막 빈 아닌 줄 — 바이트 그대로). 빈 글이면 None."""
    lines = text.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip():
            return i, lines[i]
    return None


def turns(rec: Mapping[str, Any]) -> tuple[str, str] | None:
    """[user, assistant] 두 턴이면 (사용자 글, 응답 글), 아니면 None(multi_turn — 시스템 턴·다턴)."""
    m = rec.get("messages") or []
    if (
        len(m) != 2
        or m[0].get("role") != "user"
        or m[1].get("role") != "assistant"
        or not isinstance(m[0].get("content"), str)
        or not isinstance(m[1].get("content"), str)
    ):
        return None
    return m[0]["content"], m[1]["content"]


def split_kind(rec: Mapping[str, Any]) -> str | None:
    """srw-split-1 — None(multi_turn) | answer_line | free."""
    t = turns(rec)
    if t is None:
        return None
    ll = last_line(t[1])
    return "answer_line" if ll is not None and AL.extract(ll[1]) is not None else "free"


def rationale_text(text: str, kind: str) -> str:
    """rsn-1 — 세는 글: 답 줄 기록 = 마지막 빈 아닌 줄(답 줄)을 뺀 앞 글 · 자유 글 = 글 전부. 둘 다 NFC · 앞뒤 공백 지움(토큰 수는 부르는 쪽이 학생 토크나이저로 셈)."""
    t = unicodedata.normalize("NFC", text)
    if kind == "answer_line":
        ll = last_line(t)
        if ll is not None:
            t = "\n".join(t.split("\n")[: ll[0]])
    return t.strip()


# ── 생성된 사본 끝 ──


# ───────────────────────────── 셈 ─────────────────────────────


def origin_of(how: str, rec: Mapping[str, Any], restored: bool) -> str:
    """산출 기록의 출처(ORIGINS) — how = ovmix 산출 출처(swap | base | replay)."""
    if how == "replay":
        return "replay"
    if how == "swap":
        sr = (rec.get("meta") or {}).get("selfrw") or {}
        return "swapped_new" if sr.get("applied") is True else "kept_original"
    return "restored" if restored else "base_only"


def route_of(rec: Mapping[str, Any]) -> str:
    """swap 줄 기록의 경로(ROUTES)."""
    sr = (rec.get("meta") or {}).get("selfrw") or {}
    if sr.get("applied") is not True:
        return "kept_original"
    rt = sr.get("route")
    return rt if rt in ROUTES[:3] else "none"


def gen_route_of(rec: Mapping[str, Any]) -> str:
    """gen_swap 줄(qgen_sft_jsonl)의 경로(GEN_ROUTES) — meta.qgen.answer.route."""
    rt = (((rec.get("meta") or {}).get("qgen") or {}).get("answer") or {}).get("route")
    return rt if rt in GEN_ROUTES[:2] else "none"


def _last_assistant(rec: Mapping[str, Any]) -> str:
    for m in reversed(rec.get("messages") or []):
        if m.get("role") == "assistant" and isinstance(m.get("content"), str):
            return str(m["content"])
    return ""


def _share(k: int, n: int) -> float | None:
    return k / n if n else None


def measure(
    rows: Iterable[tuple[str, Mapping[str, Any]]],
    count: Callable[[list[str]], list[int]],
    min_share: float | None,
    p5090: Callable[[list[int]], dict[str, int | None]],
    origins: tuple[str, ...] = ORIGINS,
) -> dict[str, Any]:
    """measure mix.overlay.rationale(§52.2) — rows = [(출처, 산출 기록)] 산출 순서. count = 토큰 셈(학습 출발 모델 토크나이저).
    origins = by_origin 칸(sft-overlay = ORIGINS · swap-apply = SWAP_ORIGINS — gen_swap 줄에는 qgen 경로별 칸 by_route 를 더 둠)."""
    rows = list(rows)
    kinds: list[str] = []
    texts: list[str] = []
    for origin, rec in rows:
        k = split_kind(rec)
        al = k == "answer_line" and origin != "replay"
        kinds.append("answer_line" if al else "other")
        texts.append(rationale_text(_last_assistant(rec), "answer_line" if al else "free"))
    toks = count(texts)
    al_toks = [t for t, k in zip(toks, kinds, strict=True) if k == "answer_line"]
    al_with = sum(1 for t in al_toks if t >= RSN_SHARE_CUT_V1)
    all_with = sum(1 for t in toks if t >= RSN_SHARE_CUT_V1)
    by_origin: dict[str, dict[str, Any]] = {}
    for o in origins:
        idx = [i for i, (og, _r) in enumerate(rows) if og == o]
        if o == "replay":  # 판정 밖(§52.1 ②) — 답 줄 셈 칸은 재지 않음(null)
            by_origin[o] = {
                "n": len(idx),
                "answer_line_n": None,
                "with_rationale": None,
                "share": None,
            }
            continue
        ai = [i for i in idx if kinds[i] == "answer_line"]
        w = sum(1 for i in ai if toks[i] >= RSN_SHARE_CUT_V1)
        by_origin[o] = {
            "n": len(idx),
            "answer_line_n": len(ai),
            "with_rationale": w,
            "share": _share(w, len(ai)),
        }
        if o == "gen_swap":  # 판 16 — 경로(teacher_correct·rewritten_with_answer)는 meta.qgen.answer.route 에서(selfrw by_route 와 섞지 않음)
            gr: dict[str, dict[str, Any]] = {}
            for r in GEN_ROUTES:
                ri = [i for i in ai if gen_route_of(rows[i][1]) == r]
                wr = sum(1 for i in ri if toks[i] >= RSN_SHARE_CUT_V1)
                gr[r] = {"answer_line_n": len(ri), "with_rationale": wr, "share": _share(wr, len(ri))}
            by_origin[o]["by_route"] = gr
    by_route: dict[str, dict[str, Any]] = {}
    for r in ROUTES:
        ai = [
            i
            for i, (og, rec) in enumerate(rows)
            if og in ("swapped_new", "kept_original")
            and kinds[i] == "answer_line"
            and route_of(rec) == r
        ]
        w = sum(1 for i in ai if toks[i] >= RSN_SHARE_CUT_V1)
        by_route[r] = {"answer_line_n": len(ai), "with_rationale": w, "share": _share(w, len(ai))}
    share = _share(al_with, len(al_toks))
    return {
        "rule": RULE,
        "cut": RSN_SHARE_CUT_V1,
        "min_share": min_share,
        "answer_line": {
            "n": len(al_toks),
            "with_rationale": al_with,
            "share": share,
            "tokens": p5090(al_toks),
        },
        "all": {"n": len(rows), "with_rationale": all_with, "share": _share(all_with, len(rows))},
        "by_origin": by_origin,
        "by_route": by_route,
        "ok": None if (min_share is None or share is None) else share >= min_share,
    }


def unmet_message(m: Mapping[str, Any]) -> str | None:
    """하한 미달이면 사람용 문구(오류 share_unmet — §52.1 ⑥ 회복 문구), 아니면 None."""
    if m.get("ok") is not False:
        return None
    a = m["answer_line"]
    return (
        f"풀이 있는 답 줄 응답 몫 {a['share']:.4f}({a['with_rationale']}/{a['n']} — 풀이 ≥ {m['cut']} 토큰) < 하한 {m['min_share']}"
        "(config sft.selfrw.rationale_min_share) — 풀이를 쓰는 응답 갈래(예: 교사 생각 켬 respgen.md §34)를 swap 으로 쓰거나, "
        "하한을 사람 결정으로 바꾼 뒤 같은 명령을 다시 실행합니다(혼합은 몫을 맞추려고 기록을 빼거나 고르지 않음 — mix.md §52.1 ⑥)"
    )


# ───────────────────────────── 생성된 사본 — 대조·생성(개발 시점) ─────────────────────────────


def _funcs(src: str) -> dict[str, str]:
    t = ast.parse(src)
    return {
        n.name: ast.get_source_segment(src, n) or ""
        for n in t.body
        if isinstance(n, ast.FunctionDef) and n.name in COPIED_FUNCS
    }


def _al_copy_text(root: Path) -> str:
    raw = (root / AL_ORIGIN).read_bytes()
    return (
        f"# vendored from: {AL_ORIGIN}\n# sha256: {hashlib.sha256(raw).hexdigest()}\n"
        + raw.decode("utf-8")
    )


def copies_diff(root: Path = REPO_ROOT) -> list[str]:
    """생성된 사본 두 가지가 원본과 같은가 — 원본이 없으면(저장소 밖 설치) 그 사실을 적음."""
    here = Path(__file__).resolve().parent
    out: list[str] = []
    if not (root / AL_ORIGIN).is_file() or not (root / SR_ORIGIN).is_file():
        return [f"rsnshare 사본 원본을 찾지 못함({AL_ORIGIN} · {SR_ORIGIN}) — 저장소 뿌리에서 실행"]
    if (here / "_rsn_answer_line.py").read_text(encoding="utf-8") != _al_copy_text(root):
        out.append(f"_rsn_answer_line.py ≠ {AL_ORIGIN} 사본 — `toolspec --sync-copies`")
    want = _funcs((root / SR_ORIGIN).read_text(encoding="utf-8"))
    got = _funcs(Path(__file__).read_text(encoding="utf-8"))
    for name in COPIED_FUNCS:
        if want.get(name) is None:
            out.append(f"rsnshare.{name}: 원본 {SR_ORIGIN} 에 함수가 없음")
        elif got.get(name) != want[name]:
            out.append(f"rsnshare.{name} ≠ {SR_ORIGIN} 의 {name} — `toolspec --sync-copies`")
    return out


def sync_copies(root: Path = REPO_ROOT) -> None:
    here = Path(__file__).resolve().parent
    (here / "_rsn_answer_line.py").write_text(_al_copy_text(root), encoding="utf-8")
    want = _funcs((root / SR_ORIGIN).read_text(encoding="utf-8"))
    me = Path(__file__)
    s = me.read_text(encoding="utf-8")
    a = s.index(_BEGIN) + len(_BEGIN)
    b = s.index(_END, a)
    block = "\n\n\n".join(want[n] for n in COPIED_FUNCS)
    me.write_text(s[:a] + "\n\n" + block + "\n\n\n" + s[b:], encoding="utf-8")


def sources_sha256(root: Path = REPO_ROOT) -> dict[str, str]:
    """사본 대조 시험용 — 원본 함수 소스·answer_line 원본의 sha256."""
    want = _funcs((root / SR_ORIGIN).read_text(encoding="utf-8"))
    out = {n: hashlib.sha256(want[n].encode("utf-8")).hexdigest() for n in COPIED_FUNCS}
    out["answer_line.py"] = hashlib.sha256((root / AL_ORIGIN).read_bytes()).hexdigest()
    return out
