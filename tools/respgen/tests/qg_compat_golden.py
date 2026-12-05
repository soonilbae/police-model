# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 명령 줄 도구의 출력
"""qgen·qverify·qanswer 바이트 골든([compat] 증거 ⑩ — R-qg-insp, docs/tools/respgen.md §40.2 ⑩).

python qg_compat_golden.py <src 뿌리(…/tools/respgen/src)> <작업 폴더> [결과 json]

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


def golden_qg(src: Path, work: Path) -> dict[str, dict[str, str]]:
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
    src, work = Path(argv[0]), Path(argv[1])
    got = golden_qg(src, work)
    text = json.dumps(got, ensure_ascii=False, indent=1, sort_keys=True)
    if len(argv) > 2:
        Path(argv[2]).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
