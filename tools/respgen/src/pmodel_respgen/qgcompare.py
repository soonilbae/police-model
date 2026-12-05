# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, N806 — 개발 명령의 사람용 줄, 모듈 한 글자 별칭(F), 두 산출 A·B
"""실엔진 산출 비교 `qg-cmp-1`(respgen.md §35.21 「골든」 — 〔D2-1134 · D2-1136〕 R-qg 보강 2) — 읽기 전용.

실엔진(bf16)은 엔진 수·덩이 구성이 다르면 31B 글이 달라져 사실 수·토큰·`facts/`·`calls/` 해시·content_id 가 달라질 수 있다. 그때 계약이 요구하는 것은
**후보 id · 처분 · 좌표가 같음**뿐이다. 이 모듈은 qgen 산출 둘을 받아 그 셋을 대조하고, 달라도 되는 것(글에서 나온 칸)은 차이를 세기만 한다.

- 후보 id: `candidates/` 의 `id` 집합
- 처분: id 마다 (`status`, `reason`)
- 좌표: id 마다 (`unit.chunk_id`, `answer.start`, `answer.end`, `answer.sentence.start`, `answer.sentence.end`)
- 보고만(달라도 됨): 꼴·정답 종류·꼬리표·코드 검사 결과가 다른 id 수 · 사실 수 · 호출 수 · 31B 토큰 · content_id

글(질문·보기·정답 글)은 읽지도 내지도 않는다 — id·수·좌표만(봉인 평가 글 금지 규칙과 같은 쪽).
명령: `python -m pmodel_respgen qg-compare <산출 A> <산출 B> [--json] [--bytes]` — 같으면 끝 코드 0, 다르면 1, 산출을 못 읽으면 2.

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


def main(args: list[str]) -> int:
    """개발 명령 `qg-compare <A> <B> [--json]`."""
    paths = [x for x in args if not x.startswith("--")]
    if len(paths) != 2:
        print("사용법: python -m pmodel_respgen qg-compare <qgen 산출 A> <qgen 산출 B> [--json]")
        return 2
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
