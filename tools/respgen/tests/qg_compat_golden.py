# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 명령 줄 도구의 출력
"""qgen·qverify·qanswer 바이트 골든([compat] 증거 ⑩ — R-qg-insp, docs/tools/respgen.md §40.2 ⑩).

python qg_compat_golden.py <src 뿌리(…/tools/respgen/src)> <작업 폴더> [결과 json] [--insp]

같은 합성 fixture(qgen_fx·qverify_fx·qanswer_fx — 이 시험 폴더의 것)를 짓고, 주어진 소스로
① qgen(CPT · 가짜 31B) → qverify(CPT · 가짜 gpt-oss) ② qgen(SFT) → qverify(SFT) → qanswer(SFT · 가짜 31B 생각 켬 + 가짜 주장 대조)를 돌려
산출 여섯 쌍(주 산출·보고)의 content_id 를 낸다. R-qg-insp 직전 소스(git archive 4c5a698 의 tools/respgen/src — respgen 소스의 마지막 커밋)와
R-qg-insp 소스가 같은 값을 내면 세 명령의 출력 규칙이 같다(content_id = 내용 파일 + resolved_config 본문 — 소스 지문은 들지 않음).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import qanswer_fx as W  # noqa: E402
import qgen_fx as Q  # noqa: E402
import qverify_fx as V  # noqa: E402
import self_fx as SX  # noqa: E402


def _cid(out: Path, rel: str) -> str:
    return str(json.loads((out / rel / "manifest.json").read_text())["content_id"])


def _ok(code: int, log: str) -> None:
    if code != 0:
        raise SystemExit(log[-3000:])


def _ref(out: Path, rel: str, name: str) -> dict[str, str]:
    return {"ref": f"art://respgen/{name}", "content_id": _cid(out, rel), "path": "<output>/" + rel}


def golden_insp(
    src: Path, work: Path, out: Path, vp: dict[str, Any], sv: dict[str, Any]
) -> dict[str, str]:
    """〔R-qg-crit 증거 ⑪〕 판 1 시트·반입(axes_rule 없음) — 같은 qverify 산출에서 inspect-sheet → 가짜 판정 파일(축마다 판정용 근거 원문 앞 12자 인용 · pass)
    → inspect-import 의 content_id 둘. 판정 파일은 실행 폴더 안 work/inspect/<세션>.json(경로가 본문 params 에 듦 — 같은 배치면 같은 값)."""
    import hashlib  # noqa: PLC0415

    from pmodel_respgen import _frame as F  # noqa: PLC0415

    sp = {"target": _ref(out, sv["qverify"], "qv"), "verify_report": _ref(out, sv["qv_report"], "rep"), "cands": vp["cands"], "chunks": vp["chunks"],
          "leak_list": vp["leak_list"], "insp_seed": 3, "accepted_share": 0.2, "dropped_share": 0.1, "min_per_stratum": 5, "repeat_share": 0.3,
          "strata_by": "source"}  # fmt: skip
    code, st, log = SX.run(
        "inspect-sheet", sp, out, work / "sh", env={"PMODEL_RESPGEN_FAKE_NDB": "1"}, src=src
    )
    _ok(code, log)
    sdir = out / st["insp_sheet"]
    sh = json.loads((sdir / "sheet.json").read_text())
    inputs = {r["insp_id"]: r for r in F.iter_shards(sdir / "inputs")}
    run_dir = work / "imp"
    jdir = run_dir / "work" / "inspect"
    jdir.mkdir(parents=True, exist_ok=True)
    files = []
    for s in sh["sessions"]:
        ax = sh["axes"][s["kind"]]
        items = [{"insp_id": i, "session": s["session"], "read": s["read"],
                  "axes": [{"axis": a, "label": "pass", "quote": inputs[i]["evidence"][:12], "reason": "원문 문언과 같다"} for a in ax["judged"] + ax["report_only"]]}
                 for i in s["items"]]  # fmt: skip
        fp = jdir / f"{s['session']}.json"
        fp.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
        files.append(
            {
                "path": fp.relative_to(run_dir).as_posix(),
                "sha256": hashlib.sha256(fp.read_bytes()).hexdigest(),
            }
        )
    ip = {"sheet": _ref(out, st["insp_sheet"], "sheet"), "judgements": files}
    code, si, log = SX.run("inspect-import", ip, out, run_dir, src=src)
    _ok(code, log)
    return {"insp_sheet": _cid(out, st["insp_sheet"]), "inspection": _cid(out, si["inspection"])}


def golden_qg(src: Path, work: Path, *, insp: bool = False) -> dict[str, dict[str, str]]:
    """insp = True 면(R-qg-crit 증거 ⑪) 모드마다 판 1 시트·반입 content_id(insp_sheet · inspection)도 더함 — 판 1 경로(규칙 판 파라미터 없음)."""
    res: dict[str, dict[str, str]] = {}
    for mode in ("cpt", "sft"):
        out = work / mode / "out"
        out.mkdir(parents=True)
        pr = json.loads(json.dumps(W.PROFILE_SFT if mode == "sft" else Q.PROFILES["cpt"]))
        qp = Q.world(out, mode=mode, profile=pr)
        code, st, log = SX.run("qgen", qp, out, work / mode / "qg", src=src)
        _ok(code, log)
        qg = Q.read(out, st) | {"status": st}
        vp = V.world(out, qp, qg, mode=mode)
        vp["profile"] = pr
        with V.FakeVerifier(V.info_of(qg)) as srv:
            code, sv, log = SX.run(
                "qverify", vp, out, work / mode / "qv", env=V.env(srv.port), src=src
            )
        _ok(code, log)
        res[mode] = {"qgen": _cid(out, st["qgen"]), "qg_report": _cid(out, st["qg_report"]),
                     "qverify": _cid(out, sv["qverify"]), "qv_report": _cid(out, sv["qv_report"])}  # fmt: skip
        if insp:
            res[mode] |= golden_insp(src, work / mode / "insp", out, vp, sv)
        if mode == "sft":
            w: dict[str, Any] = {
                "out": out,
                "qp": qp,
                "vp": vp,
                "qg": qg,
                "qv": V.read(out, sv),
                "qv_status": sv,
            }
            ap = W.world(w)
            with W.FakeClaims() as srv:
                code, sa, log = SX.run(
                    "qanswer", ap, out, work / mode / "qa", env=W.env(srv.port), src=src
                )
            _ok(code, log)
            res[mode] |= {
                "qanswer": _cid(out, sa["qanswer"]),
                "qa_report": _cid(out, sa["qa_report"]),
            }
    return res


def main(argv: list[str]) -> int:
    insp = "--insp" in argv
    argv = [x for x in argv if x != "--insp"]
    src, work = Path(argv[0]), Path(argv[1])
    got = golden_qg(src, work, insp=insp)
    text = json.dumps(got, ensure_ascii=False, indent=1, sort_keys=True)
    if len(argv) > 2:
        Path(argv[2]).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
