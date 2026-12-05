# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, N812, N803, N806 — 개발 명령의 사람용 줄, 모듈 한 글자 별칭, 두 산출 A·B
"""qverify 산출 둘의 판정 비교 `qv-cmp-1`(respgen.md §35.34 ⑨ VX-0 — R-vx) — 읽기 전용 · 글은 읽지도 내지도 않음(id·수·처분만).

같은 후보 산출을 같은 판정 규칙·같은 요청으로 판정하고 **끝점만** 다른 두 run(기존 끝점 대 Vertex · Vertex 두 번)의 처분이 얼마나 뒤바뀌나.
- 산출 하나 = 검증 문답 산출(`qverify.json`·`calls/`) + 같은 실행의 보고 산출(`report.json`·`outcomes/`). 인자로 둘 중 어느 쪽을 줘도 출력 루트에서 짝을 찾음
  (보고 머리 `records_content_id` · 폴더 이름 = content_id 앞 12자).
- **판정 모집단** = 어느 한쪽이라도 검증 호출(장부 줄)까지 간 후보(심은 사본 `plant:` 제외 — 리뷰 083639Z ② · 083721Z ②: 한쪽만 호출에 이른 후보도 분모에).
- 처분: 채택(pass · pass_split) · 탈락(dropped) · 결측(verify_missing). **뒤바뀜** = 채택→탈락 · 탈락→채택(따로 셈) · 비율 분모 = 판정 모집단.
  결측이 낀 짝은 뒤바뀜에 넣지 않고 결측 칸에(한쪽만 결측 · 둘 다) — 전송 실패(HTTP 400 포함 — 실행 기록 비용 줄 transport.n_4xx)가 판정 차이와 섞이지 않게.
  처분은 같고 사유만 다름(탈락 사유) · 채택 꼴만 다름(pass ↔ pass_split)도 따로.
- 호출 단위(같은 호출 id 가 양쪽에 있는 것): 요청 sha 가 다른 수(0 이 아니면 「고정 실패」 — 끝 코드 2) · 맹검 답 일치율(정답 글자·글 — 앞뒤 공백 무시) ·
  유일성 판정 일치율(보기별 (option, verdict) 목록) · 장부 상태 분포.
- `focus_ids` = 뒤바뀐 후보 id 전부(정렬) — `inspect-sheet` 의 `focus_ids` 파일(§35.34 ⑨ 재판독)로 그대로 씀.
명령: `python -m pmodel_respgen qv-compare <A> <B> [--json] [--ignore-seed]` — 읽음 0 · 못 읽음·고정 실패(요청 sha 다름 · 다른 후보 산출 · qverify 아님) 2.
`--ignore-seed`: 씨앗만 다른 두 run(자기 흔들림을 씨앗을 바꿔 재는 짝 — 예 qverify_cpt_qty 대 qverify_cpt_qty_rerun)은 씨앗 칸을 뺀 요청이 같으면 고정 실패가 아님(seed_only 로 셈).
판정 기준(사람 결정 D2-1257 — 교차 뒤바뀜 ≤ 5%)과 자기 흔들림 우선 규칙(D2-1261 ①)은 조율자가 이 수로 적용한다 — 이 명령은 판정하지 않음.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from . import _frame as F
from . import qvcalls as QV
from . import qvprompt as QP
from ._vendor import manifest as M

RULE = "qv-cmp-1"
ACCEPT = ("pass", "pass_split")
FOCUS_KEY = "focus_ids"


class CompareError(Exception):
    """못 읽음·고정 실패 — 끝 코드 2."""


def _cid12(cid: str) -> str:
    return str(cid).split(":")[-1][:12]


def _find(root: Path, want: str, fname: str, match: Any) -> Path:
    for p in sorted(root.glob(f"*/*/{fname}")):
        if match(p.parent):
            return p.parent
    raise CompareError(f"짝 산출({want})을 출력 루트 {root.name}/ 에서 찾지 못함")


def resolve(d: Path) -> tuple[Path, Path]:
    """인자(검증 문답 산출 또는 보고 산출) → (검증 문답 산출, 보고 산출)."""
    d = Path(d)
    if (d / "qverify.json").is_file():
        cid = M.read_manifest(d)["content_id"]
        rep = _find(d.parent.parent, "보고", "report.json", lambda x: F.read_json(x / "report.json").get("records_content_id") == cid)
        return d, rep
    if (d / "report.json").is_file():
        rcid = F.read_json(d / "report.json").get("records_content_id")
        if not rcid:
            raise CompareError(f"{d.name}: 보고 머리에 records_content_id 가 없음")
        rec = _find(d.parent.parent, "검증 문답", "qverify.json",
                    lambda x: x.name == _cid12(rcid) and M.read_manifest(x)["content_id"] == rcid)  # fmt: skip
        return rec, d
    raise CompareError(f"{d.name}: qverify 산출(qverify.json) · 보고 산출(report.json) 어느 것도 아님")


def _side(d: Path) -> dict[str, Any]:
    rec, rep = resolve(d)
    hdr = F.read_json(rec / "qverify.json")
    rdoc = F.read_json(rep / "report.json")
    if hdr.get("command") != "qverify" or rdoc.get("command") != "qverify":
        raise CompareError(f"{rec.name}: qverify 산출이 아님")
    calls = list(F.iter_shards(rec / "calls")) if (rec / "calls").is_dir() else []
    outcomes = list(F.iter_shards(rep / "outcomes"))
    ver = hdr.get("verifier") or {}
    sv = ver.get("served") or {}
    return {
        "content_id": M.read_manifest(rec)["content_id"],
        "report_content_id": M.read_manifest(rep)["content_id"],
        "cands": (hdr.get("cands") or {}).get("content_id"),
        "structured": ver.get("structured") or "none",
        "pack": QP.PACK_V3 if hdr.get("judge_pack") else None,
        "head": {"verifier": ver.get("name"), "served_model": ver.get("served_model"), "auth": sv.get("auth"), "endpoint_fp": sv.get("endpoint_fp"),
                 "rule_versions": sorted((hdr.get("rule_versions") or {}).values()), "counts": hdr.get("counts")},  # fmt: skip
        "calls": {str(x["id"]): x for x in calls},
        "disp": {str(o["id"]): (str(o.get("status")), o.get("reason")) for o in outcomes},
    }


def _units(calls: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(x.get("unit")) for x in calls if x.get("unit") is not None and not str(x.get("unit")).startswith("plant:")}


def _blind(row: Mapping[str, Any], S: Mapping[str, Any]) -> str | None:
    v = QV.parse_payload(row, S["structured"], pack=S["pack"])
    return None if v is None else str(v.get("answer") or "").strip()


def _uniq(row: Mapping[str, Any], S: Mapping[str, Any]) -> tuple[tuple[str, str], ...] | None:
    v = QV.parse_payload(row, S["structured"], pack=S["pack"])
    if v is None:
        return None
    return tuple(sorted((str(i.get("option") or "").strip(), str(i.get("verdict") or "").strip()) for i in v.get("items") or [] if isinstance(i, Mapping)))


def _rate(a: int, b: int) -> float | None:
    return round(a / b, 6) if b else None


def _core_no_seed(row: Mapping[str, Any]) -> str | None:
    core = row.get("request")
    if not isinstance(core, Mapping):
        return None
    return QV.core_sha({k: v for k, v in core.items() if k != "seed"})


def compare(a: Path, b: Path, *, ignore_seed: bool = False) -> dict[str, Any]:
    """ignore_seed = 씨앗만 다른 run(같은 끝점 두 번의 자기 흔들림을 씨앗을 바꿔 잴 때 — qverify_cpt_qty_rerun 꼴)은 요청 sha 가 달라도
    씨앗 칸을 뺀 요청이 같으면 고정 실패로 치지 않고 seed_only 로 셈."""
    A, B = _side(a), _side(b)
    if A["cands"] != B["cands"]:
        raise CompareError("두 qverify 가 같은 후보 산출을 판정하지 않음 — 끝점 비교는 같은 후보에서만(§35.34 ⑨)")
    pop = sorted(_units(A["calls"].values()) | _units(B["calls"].values()))
    a2d, d2a, reason_diff, kind_diff = [], [], 0, 0
    miss = Counter()
    for i in pop:
        sa, ra = A["disp"].get(i, ("absent", None))
        sb, rb = B["disp"].get(i, ("absent", None))
        if "verify_missing" in (sa, sb) or "absent" in (sa, sb):
            miss["both" if sa in ("verify_missing", "absent") and sb in ("verify_missing", "absent") else "a_only" if sa in ("verify_missing", "absent") else "b_only"] += 1
            continue
        if sa in ACCEPT and sb == "dropped":
            a2d.append(i)
        elif sa == "dropped" and sb in ACCEPT:
            d2a.append(i)
        elif sa == sb == "dropped" and ra != rb:
            reason_diff += 1
        elif sa in ACCEPT and sb in ACCEPT and sa != sb:
            kind_diff += 1
    n = len(pop)
    both = sorted(set(A["calls"]) & set(B["calls"]))
    sha_diff = seed_only = 0
    agree = {"blind": [0, 0], "uniq": [0, 0]}
    for cid in both:
        x, y = A["calls"][cid], B["calls"][cid]
        if x.get("request_sha256") != y.get("request_sha256"):
            if ignore_seed and _core_no_seed(x) is not None and _core_no_seed(x) == _core_no_seed(y):
                seed_only += 1
            else:
                sha_diff += 1
        k = str(x.get("kind"))
        if k not in agree:
            continue
        f = _blind if k == "blind" else _uniq
        va, vb = f(x, A), f(y, B)
        if va is None or vb is None:
            continue
        agree[k][1] += 1
        agree[k][0] += int(va == vb)
    st = {s: dict(sorted(Counter(str(r.get("status")) for r in S["calls"].values()).items())) for s, S in (("a", A), ("b", B))}
    flips = len(a2d) + len(d2a)
    return {
        "rule": RULE,
        "a": {"content_id": A["content_id"], "report_content_id": A["report_content_id"], **A["head"]},
        "b": {"content_id": B["content_id"], "report_content_id": B["report_content_id"], **B["head"]},
        "cands_content_id": A["cands"],
        "population": n,
        "flips": {"accept_to_drop": len(a2d), "drop_to_accept": len(d2a), "total": flips, "rate": _rate(flips, n),
                  "accept_to_drop_rate": _rate(len(a2d), n), "drop_to_accept_rate": _rate(len(d2a), n)},  # fmt: skip
        "same_disposition_reason_differs": reason_diff,
        "accept_kind_differs": kind_diff,
        "missing": {"a_only": miss["a_only"], "b_only": miss["b_only"], "both": miss["both"],
                    "a_total": sum(1 for i in pop if A["disp"].get(i, ("absent",))[0] in ("verify_missing", "absent")),
                    "b_total": sum(1 for i in pop if B["disp"].get(i, ("absent",))[0] in ("verify_missing", "absent"))},  # fmt: skip
        "calls": {"both": len(both), "a_only": len(set(A["calls"]) - set(B["calls"])), "b_only": len(set(B["calls"]) - set(A["calls"])),
                  "request_sha_differs": sha_diff, "seed_only_differs": seed_only, "ignore_seed": ignore_seed,
                  "blind": {"compared": agree["blind"][1], "agree": agree["blind"][0], "rate": _rate(agree["blind"][0], agree["blind"][1])},
                  "uniq": {"compared": agree["uniq"][1], "agree": agree["uniq"][0], "rate": _rate(agree["uniq"][0], agree["uniq"][1])},
                  "status": st},  # fmt: skip
        "flipped_ids": {"accept_to_drop": a2d, "drop_to_accept": d2a},
        FOCUS_KEY: sorted(a2d + d2a),
        "fixed": sha_diff == 0,
    }


def main(args: list[str]) -> int:
    """개발 명령 `qv-compare <A> <B> [--json] [--ignore-seed]`."""
    paths = [x for x in args if not x.startswith("--")]
    if len(paths) != 2:
        print("사용법: python -m pmodel_respgen qv-compare <qverify 산출 A> <qverify 산출 B> [--json] [--ignore-seed]")
        return 2
    try:
        r = compare(Path(paths[0]), Path(paths[1]), ignore_seed="--ignore-seed" in args)
    except (CompareError, OSError, ValueError, KeyError) as e:
        print(f"qv-compare: 산출을 읽지 못함 — {type(e).__name__}: {e}")
        return 2
    if "--json" in args:
        print(json.dumps(r, ensure_ascii=False, sort_keys=True, indent=1))
    else:
        fl, m, c = r["flips"], r["missing"], r["calls"]
        pct = "—" if fl["rate"] is None else f"{fl['rate'] * 100:.2f}%"
        print(f"판정 모집단 {r['population']} · 뒤바뀜 {fl['total']}({pct}) = 채택→탈락 {fl['accept_to_drop']} + 탈락→채택 {fl['drop_to_accept']}")
        print(f"처분 같고 사유만 다름 {r['same_disposition_reason_differs']} · 채택 꼴만 다름 {r['accept_kind_differs']}")
        print(f"결측: A만 {m['a_only']} · B만 {m['b_only']} · 둘 다 {m['both']}(A 전체 {m['a_total']} · B 전체 {m['b_total']})")
        br, ur = c["blind"]["rate"], c["uniq"]["rate"]
        print(f"호출: 양쪽 {c['both']} · A만 {c['a_only']} · B만 {c['b_only']} · 맹검 답 일치 {c['blind']['agree']}/{c['blind']['compared']}"
              f"({'—' if br is None else f'{br:.3f}'}) · 유일성 일치 {c['uniq']['agree']}/{c['uniq']['compared']}({'—' if ur is None else f'{ur:.3f}'})")  # fmt: skip
        print(f"뒤바뀐 후보 id {len(r[FOCUS_KEY])}개(--json 의 {FOCUS_KEY} — inspect-sheet focus_ids 파일)")
        if not r["fixed"]:
            print(f"고정 실패: 요청 sha 가 다른 호출 {c['request_sha_differs']}개 — 같은 입력·같은 요청의 비교가 아님")
    return 0 if r["fixed"] else 2
