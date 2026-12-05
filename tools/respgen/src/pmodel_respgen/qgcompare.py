# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, N803, N806 — 개발 명령의 사람용 줄, 모듈 한 글자 별칭(F), 두 산출 A·B
"""실엔진 산출 비교 `qg-cmp-1`(respgen.md §35.21 「골든」 — 〔D2-1134 · D2-1136〕 R-qg 보강 2) — 읽기 전용.

실엔진(bf16)은 엔진 수·덩이 구성이 다르면 31B 글이 달라져 사실 수·토큰·`facts/`·`calls/` 해시·content_id 가 달라질 수 있다. 그때 계약이 요구하는 것은
**후보 id · 처분 · 좌표가 같음**뿐이다. 이 모듈은 qgen 산출 둘을 받아 그 셋을 대조하고, 달라도 되는 것(글에서 나온 칸)은 차이를 세기만 한다.

- 후보 id: `candidates/` 의 `id` 집합
- 처분: id 마다 (`status`, `reason`)
- 좌표: id 마다 (`unit.chunk_id`, `answer.start`, `answer.end`, `answer.sentence.start`, `answer.sentence.end`)
- 보고만(달라도 됨): 꼴·정답 종류·꼬리표·코드 검사 결과가 다른 id 수 · 사실 수 · 호출 수 · 31B 토큰 · content_id

글(질문·보기·정답 글)은 읽지도 내지도 않는다 — id·수·좌표만(봉인 평가 글 금지 규칙과 같은 쪽).
명령: `python -m pmodel_respgen qg-compare <산출 A> <산출 B> [--json] [--bytes]` — 같으면 끝 코드 0, 다르면 1, 산출을 못 읽으면 2.

집계 모드 `--agg [--tol 0.15]`(`qg-cmp-agg-1` — §35.37 ① ⓒ · R-qg-mass-b): 후보 id 가 다른 두 생성 run(S2 같은 비결정 서빙)을 통과 후보 수 · 남긴 사실 수 ·
계획 첫 호출 잘림 몫의 상대 차로 비교(A = 기준 실행 · 둘 다 0 · 한쪽만 0 처리는 AGG_RULE_TEXT) · 양쪽 고유 후보 수와 공통 후보 수를 따로.
허용 폭 기본 0.15 = 잠정 경보선(사람 결정 D2-1296) — 폭 밖이면 결과 칸 alarm 에 경보만 적고 끝 코드는 0(실패·거부 아님) · 못 읽음 2.

`bytes_equal`(§35.33 ③ ② 결정성 실측 `qg-det-1` — R-qg-serve): 내용 파일(`qgen.json` · `facts/` · `candidates/` · `calls/` 샤드)의 sha256 이 모두 같은가 ·
다른 파일 이름 · 호출 장부에서 처음 갈린 호출(id 순 — 단계는 id 머리). measures · manifest 시각 · 로그는 대조 밖. `--bytes` 를 주면 끝 코드 0 에 바이트 같음까지 요구.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import _frame as F

RULE = "qg-cmp-1"
CONTENT = ("qgen.json", "facts", "candidates", "calls")


def _content_hashes(d: Path) -> dict[str, str]:
    """내용 파일 → sha256(상대 경로 — qgen.json 과 세 샤드 폴더의 파일)."""
    import hashlib  # noqa: PLC0415

    out: dict[str, str] = {}
    for name in CONTENT:
        p = Path(d) / name
        files = (
            [p]
            if p.is_file()
            else sorted(x for x in p.rglob("*") if x.is_file())
            if p.is_dir()
            else []
        )
        for f in files:
            out[f.relative_to(d).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def bytes_equal(a: Path, b: Path) -> dict[str, Any]:
    """§35.33 ③ ② — 내용 파일 sha256 대조 + 처음 갈린 호출(장부 줄 id 순 · 글은 내지 않음)."""
    ha, hb = _content_hashes(a), _content_hashes(b)
    differ = sorted(k for k in set(ha) | set(hb) if ha.get(k) != hb.get(k))
    first: dict[str, Any] | None = None
    if any(k.startswith("calls/") for k in differ):
        ca = {str(r["id"]): r for r in F.iter_shards(Path(a) / "calls")}
        cb = {str(r["id"]): r for r in F.iter_shards(Path(b) / "calls")}
        for i in sorted(set(ca) | set(cb)):
            if ca.get(i) != cb.get(i):
                ra, rb = ca.get(i) or {}, cb.get(i) or {}
                first = {"id": i, "kind": ra.get("kind", rb.get("kind")), "unit": ra.get("unit", rb.get("unit")),
                         "fields": sorted(k for k in set(ra) | set(rb) if ra.get(k) != rb.get(k))}  # fmt: skip
                break
    return {
        "equal": not differ and bool(ha),
        "files": len(ha),
        "differ": differ,
        "first_call": first,
    }


def _coord(r: Mapping[str, Any]) -> tuple[Any, ...]:
    a = r.get("answer") or {}
    s = a.get("sentence") or {}
    return (
        (r.get("unit") or {}).get("chunk_id"),
        a.get("start"),
        a.get("end"),
        s.get("start"),
        s.get("end"),
    )


def _load(d: Path) -> dict[str, Any]:
    d = Path(d)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    head = json.loads((d / "qgen.json").read_text(encoding="utf-8"))
    cands = {str(r["id"]): r for r in F.iter_shards(d / "candidates")}
    facts = sum(1 for _ in F.iter_shards(d / "facts")) if (d / "facts").is_dir() else 0
    calls = sum(1 for _ in F.iter_shards(d / "calls")) if (d / "calls").is_dir() else 0
    return {
        "content_id": man.get("content_id"),
        "head": head,
        "cands": cands,
        "facts": facts,
        "calls": calls,
    }


def compare(a: Path, b: Path) -> dict[str, Any]:
    """qgen 산출 둘(candidates·qgen.json 이 있는 산출 폴더) → 비교 결과. `same` = 후보 id·처분·좌표가 모두 같음."""
    A, B = _load(a), _load(b)
    ia, ib = set(A["cands"]), set(B["cands"])
    both = sorted(ia & ib)

    def differ(f: Any) -> list[str]:
        return [i for i in both if f(A["cands"][i]) != f(B["cands"][i])]

    disp = differ(lambda r: (r.get("status"), r.get("reason")))
    coord = differ(_coord)
    status_a = {i: A["cands"][i].get("status") for i in ia}
    status_b = {i: B["cands"][i].get("status") for i in ib}
    ca, cb = (x["head"].get("cost", {}).get("own", {}) for x in (A, B))
    out = {
        "rule": RULE,
        "same": ia == ib and not disp and not coord,
        "bytes_equal": bytes_equal(a, b),
        "content_id": {"a": A["content_id"], "b": B["content_id"]},
        "ids": {"a": len(ia), "b": len(ib), "both": len(both), "only_a": sorted(ia - ib), "only_b": sorted(ib - ia)},
        "disposition": {
            "differ": disp,
            "candidate": {"a": sum(1 for s in status_a.values() if s == "candidate"), "b": sum(1 for s in status_b.values() if s == "candidate")},
        },
        "coords": {"differ": coord},
        "report_only": {
            "form_differ": len(differ(lambda r: r.get("form"))),
            "key_kind_differ": len(differ(lambda r: r.get("key_kind"))),
            "tags_differ": len(differ(lambda r: r.get("tags"))),
            "checks_differ": len(differ(lambda r: r.get("checks"))),
            "facts": {"a": A["facts"], "b": B["facts"]},
            "facts_kept": {"a": A["head"].get("counts", {}).get("facts_kept"), "b": B["head"].get("counts", {}).get("facts_kept")},
            "counts_differ": sorted(
                k for k in set(A["head"].get("counts", {})) | set(B["head"].get("counts", {}))
                if A["head"].get("counts", {}).get(k) != B["head"].get("counts", {}).get(k)
            ),
            "calls": {"a": A["calls"], "b": B["calls"]},
            "gen_calls": {"a": ca.get("gen_calls"), "b": cb.get("gen_calls")},
            "gen_tokens": {"a": ca.get("gen_tokens"), "b": cb.get("gen_tokens")},
        },
    }  # fmt: skip
    return out


AGG_RULE = "qg-cmp-agg-1"
#: 집계 허용 폭 기본(§35.37 ① ⓒ — 사람 결정 D2-1296: 잠정 경보선 · 넘으면 경보만 내고 실패·거부하지 않음). 명령 줄 --tol 로 바꿈
AGG_TOL_DEFAULT = 0.15
AGG_METRICS = ("kept", "facts_kept", "plan_trunc_share")
AGG_RULE_TEXT = (
    "상대 차 = |B − A| ÷ |A|(A = 첫 인자 = 기준 실행) · 둘 다 0 이면 0(폭 안) · A 만 0 이고 B ≠ 0 이면 상대 차 null · 폭 밖(기준 0 에서 생김) · "
    "B 만 0 이면 1.0(폭 밖 — 위 식 그대로) · 값을 모르면(null) 폭 밖으로 세지 않고 unknown 에 둠 · "
    "kept = 코드 검사를 지난 후보 수(qgen.json counts.kept) · facts_kept = 계획에서 남긴 사실 수(counts.facts_kept) · "
    "plan_trunc_share = 계획 첫 호출(id 끝 #1 · 건너뜀 제외) 가운데 출력 상한에서 잘린 몫(호출 장부 calls)"
)


def _plan_trunc(d: Path) -> dict[str, Any]:
    """계획 첫 호출 잘림 몫 — 호출 장부에서(글은 읽지 않음 · 칸만)."""
    n = t = 0
    for r in F.iter_shards(Path(d) / "calls") if (Path(d) / "calls").is_dir() else []:
        if r.get("kind") != "plan" or not str(r.get("id", "")).endswith("#1") or r.get("skipped"):
            continue
        n += 1
        t += int(bool(r.get("truncated")))
    return {"calls": n, "truncated": t, "share": round(t / n, 6) if n else None}


def rel_diff(a: float | None, b: float | None) -> tuple[float | None, str]:
    """(상대 차, 판정 in | out | unknown) — AGG_RULE_TEXT 의 규칙."""
    if a is None or b is None:
        return None, "unknown"
    if a == 0 and b == 0:
        return 0.0, "zero_both"
    if a == 0:
        return None, "zero_base"
    return round(abs(b - a) / abs(a), 6), "ratio"


def compare_agg(a: Path, b: Path, tol: float = AGG_TOL_DEFAULT) -> dict[str, Any]:
    """§35.37 ① ⓒ 집계 비교 — 후보 id 가 다른 두 생성 run(S2 같은 비결정 서빙)의 통과 후보 · 남긴 사실 · 계획 첫 호출 잘림 몫 상대 차와
    양쪽 고유 후보 수 · 공통 후보 수(공통 후보의 처분 차이는 같은 후보에 한정해 따로). 꼴 분포(원천 × 꼴 몫)는 보고만."""
    A, B = _load(a), _load(b)
    ia, ib = set(A["cands"]), set(B["cands"])
    both = sorted(ia & ib)
    ta, tb = _plan_trunc(a), _plan_trunc(b)
    ca, cb = A["head"].get("counts") or {}, B["head"].get("counts") or {}
    vals = {"kept": (ca.get("kept"), cb.get("kept")), "facts_kept": (ca.get("facts_kept"), cb.get("facts_kept")),
            "plan_trunc_share": (ta["share"], tb["share"])}  # fmt: skip
    metrics: dict[str, Any] = {}
    out_n = unknown_n = 0
    for k in AGG_METRICS:
        va, vb = vals[k]
        rd, how = rel_diff(va, vb)
        if how == "unknown":
            verdict = "unknown"
            unknown_n += 1
        elif how == "zero_base":
            verdict = "out"
        else:
            verdict = "in" if rd is not None and rd <= tol else "out"
        out_n += int(verdict == "out")  # 폭 밖 = 경보(alarm)일 뿐 — 실패·거부 아님(D2-1296)
        metrics[k] = {"a": va, "b": vb, "abs_diff": (round(vb - va, 6) if va is not None and vb is not None else None),
                      "rel_diff": rd, "case": how, "verdict": verdict}  # fmt: skip
    metrics["plan_trunc_share"]["calls"] = {"a": ta["calls"], "b": tb["calls"]}
    metrics["plan_trunc_share"]["truncated"] = {"a": ta["truncated"], "b": tb["truncated"]}

    def mix(X: Mapping[str, Any]) -> dict[str, float]:
        live = [r for r in X["cands"].values() if r.get("status") == "candidate"]
        cnt: dict[str, int] = {}
        for r in live:
            k = f"{(r.get('unit') or {}).get('source')}|{r.get('form')}"
            cnt[k] = cnt.get(k, 0) + 1
        return {k: round(v / len(live), 6) for k, v in sorted(cnt.items())} if live else {}

    disp_both = [
        i
        for i in both
        if (A["cands"][i].get("status"), A["cands"][i].get("reason"))
        != (B["cands"][i].get("status"), B["cands"][i].get("reason"))
    ]
    return {
        "rule": AGG_RULE, "tol": tol, "tol_status": "잠정 경보선(사람 결정 D2-1296 — 넘으면 경보만 · 실패·거부 아님)", "rule_text": AGG_RULE_TEXT,
        "within": out_n == 0 and unknown_n == 0, "out": out_n, "unknown": unknown_n,
        "alarm": [f"{k} 상대 차가 허용 폭 {tol} 밖" for k in AGG_METRICS if metrics[k]["verdict"] == "out"]
                 + [f"{k} 값을 모름" for k in AGG_METRICS if metrics[k]["verdict"] == "unknown"],
        "content_id": {"a": A["content_id"], "b": B["content_id"]},
        "metrics": metrics,
        "ids": {"a": len(ia), "b": len(ib), "only_a": len(ia - ib), "only_b": len(ib - ia), "both": len(both)},
        "common": {"n": len(both), "disposition_differ": len(disp_both),
                   "rule": "공통 후보(같은 id)만의 처분 차이 — 한쪽에만 있는 후보는 only_a · only_b 로 따로 셈(뒤바뀜 분모에 넣지 않음)"},
        "report_only": {"form_mix": {"a": mix(A), "b": mix(B)}},
    }  # fmt: skip


def _flag(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else ""
    return None


def main_agg(paths: list[str], args: list[str]) -> int:
    tv = _flag(args, "--tol")
    try:
        tol = AGG_TOL_DEFAULT if tv is None else float(tv)
        if not tol >= 0:
            raise ValueError(tv)
    except ValueError:
        print(f"qg-compare: --tol 값이 0 이상 수가 아님 — {tv!r}")
        return 2
    try:
        r = compare_agg(Path(paths[0]), Path(paths[1]), tol)
    except (OSError, ValueError, KeyError) as e:
        print(f"qg-compare: 산출을 읽지 못함 — {type(e).__name__}: {e}")
        return 2
    if "--json" in args:
        print(json.dumps(r, ensure_ascii=False, sort_keys=True, indent=1))
    else:
        name = {
            "kept": "통과 후보",
            "facts_kept": "남긴 사실",
            "plan_trunc_share": "계획 첫 호출 잘림 몫",
        }
        for k in AGG_METRICS:
            m = r["metrics"][k]
            rd = "—" if m["rel_diff"] is None else f"{m['rel_diff']:.3f}"
            print(
                f"{name[k]}: A {m['a']} · B {m['b']} · 상대 차 {rd} → {dict(zip(('in', 'out', 'unknown'), ('폭 안', '폭 밖', '모름'), strict=True))[m['verdict']]}"
            )
        i = r["ids"]
        print(
            f"후보 id: A만 {i['only_a']} · B만 {i['only_b']} · 공통 {i['both']}(공통 가운데 처분 다름 {r['common']['disposition_differ']})"
        )
        print(
            f"허용 폭 {r['tol']}(잠정 경보선) — "
            + (
                "모두 폭 안"
                if r["within"]
                else f"경보: 폭 밖 {r['out']} · 모름 {r['unknown']}(실패 아님)"
            )
        )
    return 0  # 읽었으면 늘 0 — 폭 밖은 경보 칸(alarm)만(사람 결정 D2-1296)


def main(args: list[str]) -> int:
    """개발 명령 `qg-compare <A> <B> [--json] [--bytes]` · 집계 모드 `qg-compare <A 기준> <B> --agg [--tol 0.15] [--json]`."""
    skip = {i + 1 for i, x in enumerate(args) if x == "--tol"}
    paths = [x for i, x in enumerate(args) if not x.startswith("--") and i not in skip]
    if len(paths) != 2:
        print(
            "사용법: python -m pmodel_respgen qg-compare <qgen 산출 A> <qgen 산출 B> [--json] [--bytes] | --agg [--tol 0.15] [--json]"
        )
        return 2
    if "--agg" in args:
        return main_agg(paths, args)
    try:
        r = compare(Path(paths[0]), Path(paths[1]))
    except (OSError, ValueError, KeyError) as e:
        print(f"qg-compare: 산출을 읽지 못함 — {type(e).__name__}: {e}")
        return 2
    if "--json" in args:
        print(json.dumps(r, ensure_ascii=False, sort_keys=True, indent=1))
    else:
        i, ro = r["ids"], r["report_only"]
        print(
            f"후보 id: A {i['a']} · B {i['b']} · 공통 {i['both']} · A만 {len(i['only_a'])} · B만 {len(i['only_b'])}"
        )
        print(
            f"처분 다름 {len(r['disposition']['differ'])} · 좌표 다름 {len(r['coords']['differ'])} · 채택 후보 A {r['disposition']['candidate']['a']} · B {r['disposition']['candidate']['b']}"
        )
        print(f"(보고만) 꼴 다름 {ro['form_differ']} · 꼬리표 다름 {ro['tags_differ']} · 코드 검사 다름 {ro['checks_differ']} · 사실 {ro['facts']['a']}→{ro['facts']['b']}(남긴 사실 {ro['facts_kept']['a']}→{ro['facts_kept']['b']}) · 머리 counts 다른 칸 {ro['counts_differ']} · "
              f"호출 {ro['calls']['a']}→{ro['calls']['b']} · 31B 토큰 {ro['gen_tokens']['a']}→{ro['gen_tokens']['b']}")  # fmt: skip
        be = r["bytes_equal"]
        print(f"내용 파일 바이트: {'같음' if be['equal'] else '다름'}(파일 {be['files']} · 다른 파일 {len(be['differ'])}"
              + (f" · 처음 갈린 호출 {be['first_call']['id']}({be['first_call']['kind']})" if be["first_call"] else "") + ")")  # fmt: skip
        print("같음(후보 id·처분·좌표)" if r["same"] else "다름(후보 id·처분·좌표 중 하나 이상)")
    if "--bytes" in args:
        return 0 if r["same"] and r["bytes_equal"]["equal"] else 1
    return 0 if r["same"] else 1
