# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 개발 명령의 사람용 출력
"""장부 재생 동등성 확인(엔진 설계 §E9.2 단계 1 ①②·§E9.5) — 기준 장부를 `replay` 엔진으로 다시 돌려 기준과 같은지 센다. 개발·시험 전용(사본에 싣지 않음).

도구 CLI(`python -m pmodel_<도구> generate --params … --out … --run-dir …`)를 **직접** 부른다(spine 의 `pmodel run` 이 아님 — 이 확인은 개발 시점 검증이고
산출은 별도 샌드박스 출력 루트에만 쓴다). 기준 장부는 읽기만 한다 — 입력 산출물은 샌드박스에 심볼릭 링크로 걸고, 새 산출은 샌드박스 안에 실제 디렉터리로 쓴다.

    python -m pmodel_gen.testing.replay_diff --tool rephrase --python envs/gen-agent/bin/python --work work/replay-rephrase \\
        --units output/rephrase/rephrase-pilot-units.<모델>/<id> --pieces output/rephrase/rephrase-pilot.<모델>/<id>

끝점 사실은 기준 장부 `units.json` 의 값이고, 보낸 호출 0·연결 0 은 (1) 엔진이 보내지 않고 (2) 하위 프로세스에 소켓 연결을 막는 `sitecustomize` 를 심어 확인한다.
허용 차이는 §E9.5 「바뀌어도 되는 것」 칸만 — 아래 `ALLOWED_*`.
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import zstandard

#: §E9.5 「바뀌어도 되는 것」 — 값이 아니라 칸 이름(키)·경로 끝으로 가른다. 단계 1(deepagents 제거)의 ①~⑥ 에 단계 2(묶음·플러그인·열쇠 식 판 2)의 ⑧~⑩ 을 미리 더했다.
IGNORE_KEYS = {
    "unit_key",  # ① 레코드 gen.unit_key · 단위 줄 · 호출 기록 줄 — 단계 2 에서 식 자체가 판 2(§E7.3)
    "checker_version",  # ⑧ `ck-…` 꼴(엔진 사본 tree_digest·묶음 검사 쪽 지문·플러그인 닫힘 지문)
    "contract_version",  # ⑩ 1 → 2
}
IGNORE_PATHS = {
    "gen.harness.version",  # ② 단계 1
    "harness.version",
    "gen.harness.runner",  # 단계 2 — gen.harness{kind, runner, version}(§E7.3 레코드 정체). 기준 장부엔 runner 칸이 없음
    "harness.runner",
    "gen.engine",  # ④
    "gen.pack",  # ⑨ 레코드 새 칸(§E11 ①)
    "gen.gencore",  # ⑨
}
#: units.json 의 새 머리 칸 — ④ replayed_from · ⑧ pack(요청·검사 지문)·plugins(기술자)·gencore(판·tree)·verifiers(검증기 이름-판·소스 sha — qagen)
EXTRA_UNITS_JSON_KEYS = {"replayed_from", "pack", "plugins", "gencore", "verifiers"}
#: measures — 시간·지연·보낸 호출 수(⑥)는 달라도 됨
IGNORE_MEASURE_SUFFIX = (
    ".wall_seconds",
    ".peak_rss_mb",
    ".throughput",
    ".extrapolated_full",
    ".sample",
    ".pack",  # 단계 2 에서 더해진 measure(rephrase.pack·qagen.pack — 묶음 id·판·지문)
)
#: 흐름 이전(단계 2 보완)에서 새로 생기는 measure 칸 — 값이 아니라 **더해진 칸 이름**만 허용한다(나머지 칸은 같아야 함).
#: 망침 표본의 갈래별 잡은 수(`caught_by_kind`)는 다르게쓰기에만 있었고, 엔진 공용 망침 칸으로 오면서 문답에도 생긴다(요청·판정에는 영향 없음).
ALLOWED_MEASURE_ADDED = {"qagen.judge_probe": {"caught_by_kind"}}
GUARD = """import socket

_orig = socket.socket.connect


def _no(self, addr):
    raise ConnectionError(f"재생 run 에서 소켓 연결 시도 {addr!r} — 연결 0 규칙 위반")


socket.socket.connect = _no
socket.socket.connect_ex = lambda self, addr: (_ for _ in ()).throw(ConnectionError(f"소켓 연결 시도 {addr!r}"))
"""


def read_shards(d: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in sorted(glob.glob(str(d / "*.jsonl.zst"))):
        with open(p, "rb") as f:
            data = zstandard.ZstdDecompressor().stream_reader(f).read().decode("utf-8")
        out += [json.loads(line) for line in data.splitlines() if line.strip()]
    return out


def strip(obj: Any, path: str = "") -> Any:
    """허용 차이 칸을 지운 사본."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k in IGNORE_KEYS or any(
                p.endswith(ip) and (p == ip or p.endswith("." + ip)) for ip in IGNORE_PATHS
            ):
                continue
            out[k] = strip(v, p)
        return out
    if isinstance(obj, list):
        return [strip(x, path) for x in obj]
    return obj


def diff_paths(a: Any, b: Any, path: str = "") -> list[str]:
    if type(a) is not type(b):
        return [path or "."]
    if isinstance(a, dict):
        out: list[str] = []
        for k in sorted({*a, *b}):
            if k not in a or k not in b:
                out.append(f"{path}.{k}" if path else k)
            else:
                out += diff_paths(a[k], b[k], f"{path}.{k}" if path else k)
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [path + "[len]"]
        out = []
        for x, y in zip(a, b, strict=True):
            out += diff_paths(x, y, path + "[]")
        return out
    return [] if a == b else [path or "."]


def compare_lines(
    base: list[dict[str, Any]], new: list[dict[str, Any]], what: str
) -> dict[str, Any]:
    res: dict[str, Any] = {
        "what": what,
        "base_lines": len(base),
        "new_lines": len(new),
        "diff_lines": 0,
        "paths": {},
    }
    if len(base) != len(new):
        res["diff_lines"] = abs(len(base) - len(new))
        res["paths"]["[line count]"] = res["diff_lines"]
        return res
    cnt: collections.Counter[str] = collections.Counter()
    first: dict[str, Any] = {}
    for i, (x, y) in enumerate(zip(base, new, strict=True)):
        ps = diff_paths(strip(x), strip(y))
        if ps:
            res["diff_lines"] += 1
            for p in set(ps):
                cnt[re.sub(r"\[\]", "[]", p)] += 1
                first.setdefault(p, i)
    res["paths"] = dict(cnt.most_common(30))
    res["first_line_of_path"] = first
    return res


def compare_measures(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    keys = sorted({*base, *new})
    diffs: dict[str, Any] = {}
    ign = 0
    for k in keys:
        if k.endswith(IGNORE_MEASURE_SUFFIX):
            ign += 1
            continue
        if k.endswith(".calls"):
            continue  # 별도 — 보낸 호출·캐시 몫
        nv = new.get(k)
        added = ALLOWED_MEASURE_ADDED.get(k)
        if added and isinstance(nv, dict):
            nv = {a: b for a, b in nv.items() if a not in added or a in (base.get(k) or {})}
        if base.get(k) != nv:
            diffs[k] = {"base": base.get(k), "new": new.get(k)}
    return {"measure_keys": len(keys), "ignored_by_rule": ign, "differing": diffs}


def sandbox(work: Path, tool: str, real_out: Path) -> Path:
    """샌드박스 출력 루트 — 기준 출력 루트의 항목을 읽기 전용으로 비추되(`upstream.revoked` 가 조상 manifest 를 찾으므로 통째로),
    이 도구의 산출 폴더(`<도구>/<이름>/`)만 실제 디렉터리로 두어 새 산출이 거기에만 쓰이게 한다. 기준 산출은 그 안에 심볼릭 링크로 보임."""
    out = work / "out"
    if out.exists():
        raise SystemExit(f"{out} 가 이미 있음 — 다른 --work 를 쓰거나 지운 뒤 다시")
    out.mkdir(parents=True)
    skip = ("_tmp-", "_partial", "_runs", "_dev_runs", "_index")
    for ent in sorted(real_out.iterdir()):
        if ent.name.startswith(skip) or ent.name == tool:
            continue
        (out / ent.name).symlink_to(ent)
    # 열쇠 색인(`_index/by-key`)은 새 산출이 **써 넣는** 폴더라 링크하면 진짜 출력 루트에 기록이 생긴다(2026-11-14 개발 묶음 반입 확인 때의 사고) — 빈 실제 폴더로
    (out / "_index" / "by-key").mkdir(parents=True)
    (out / tool).mkdir()
    for name_dir in sorted((real_out / tool).iterdir()):
        if not name_dir.is_dir():
            continue
        (out / tool / name_dir.name).mkdir()
        for art in sorted(name_dir.iterdir()):
            dst = out / tool / name_dir.name / art.name
            if art.is_dir():
                dst.symlink_to(art)
            else:  # `_versions.jsonl` 처럼 새 산출이 덧붙이는 파일은 복사본(링크하면 기준 출력 루트에 덧붙음 — 2026-11-14 사고)
                shutil.copy2(art, dst)
    return out


def run_replay(
    tool: str, python: str, repo: Path, work: Path, bundle: dict[str, Any], out: Path
) -> tuple[int, str, Path]:
    guard = work / "guard"
    guard.mkdir(parents=True, exist_ok=True)
    (guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    pf = work / "params.json"
    pf.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    run_dir = work / "run"
    env = {
        k: v for k, v in os.environ.items() if not k.startswith("PMODEL_") and k != "PYTHONPATH"
    } | {"PYTHONPATH": f"{repo / 'tools' / tool / 'src'}:{guard}"}
    r = subprocess.run(
        [
            python,
            "-m",
            f"pmodel_{tool}",
            "generate",
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(work),
        check=False,
    )
    return r.returncode, (r.stdout + r.stderr), run_dir


def newest(out: Path, tool: str, name: str, skip: str) -> Path:
    cands = sorted(
        p
        for p in (out / tool / name).iterdir()
        if p.is_dir() and p.name != skip and not p.is_symlink()
    )
    cands = [p for p in cands if (p / "manifest.json").is_file()]
    if len(cands) != 1:
        raise SystemExit(f"{tool}/{name}: 새 산출 {len(cands)}개(1개여야 함)")
    return cands[0]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pmodel_gen.testing.replay_diff")
    ap.add_argument("--tool", required=True, choices=["rephrase", "qagen", "sftgen"])
    ap.add_argument("--python", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--units", required=True, help="기준 단위 장부 폴더(output/<도구>/<이름>/<id>)")
    ap.add_argument(
        "--pieces", required=True, help="짝 산출(rephrase = documents, qagen·sftgen = records) 폴더"
    )
    ap.add_argument("--repo", default=None)
    a = ap.parse_args(argv)
    repo = Path(a.repo) if a.repo else Path(__file__).resolve().parents[5]
    units_dir, pieces_dir = Path(a.units).resolve(), Path(a.pieces).resolve()
    real_out = units_dir.parents[2]
    work = Path(a.work).resolve()
    work.mkdir(parents=True, exist_ok=True)

    t = (units_dir / "resolved_config.yaml").read_text(encoding="utf-8")
    cfg = json.loads(t[t.index("{") :])
    params = dict(cfg["params"])
    um = json.loads((units_dir / "manifest.json").read_text(encoding="utf-8"))
    params["engine"] = "replay"
    params["reuse"] = {
        "ref": f"art://{a.tool}/{units_dir.parent.name}@baseline",
        "content_id": um["content_id"],
        "path": f"<output>/{units_dir.relative_to(real_out)}",
    }
    bundle = {
        "params": params,
        "outputs": {
            "pieces" if a.tool == "rephrase" else "items": pieces_dir.parent.name,
            "units": units_dir.parent.name,
        },
    }
    out = sandbox(work, a.tool, real_out)
    print(f"샌드박스 {out}")
    rc, log, run_dir = run_replay(a.tool, a.python, repo, work, bundle, out)
    (work / "run.log").write_text(log, encoding="utf-8")
    print(f"도구 종료 코드 {rc}")
    if rc != 0:
        print(log[-3000:])
        return 1
    new_units = newest(out, a.tool, units_dir.parent.name, units_dir.name)
    new_pieces = newest(out, a.tool, pieces_dir.parent.name, pieces_dir.name)
    report: dict[str, Any] = {
        "tool": a.tool,
        "baseline_units": units_dir.name,
        "baseline_pieces": pieces_dir.name,
        "new_units": new_units.name,
        "new_pieces": new_pieces.name,
        "rc": rc,
    }
    # 호출 기록
    bc, nc = read_shards(units_dir / "calls"), read_shards(new_units / "calls")
    key = lambda r: (str(r["unit_id"] or ""), r["attempt"], r["cell"], r["turn"], r["call_key"])  # noqa: E731
    report["calls_total"] = len(bc)
    report["call_key_same"] = (
        sum(1 for x, y in zip(bc, nc, strict=False) if key(x) == key(y))
        if len(bc) == len(nc)
        else 0
    )
    report["call_key_set_same"] = sorted(map(key, bc)) == sorted(map(key, nc))
    report["calls_lines"] = compare_lines(bc, nc, "calls")
    bu, nu = read_shards(units_dir / "units"), read_shards(new_units / "units")
    report["units_lines"] = compare_lines(bu, nu, "units")
    report["unit_status_same"] = len(bu) == len(nu) and all(
        (x.get("status"), x.get("stage"), x.get("reasons"))
        == (y.get("status"), y.get("stage"), y.get("reasons"))
        for x, y in zip(bu, nu, strict=True)
    )
    pdir = "documents" if a.tool == "rephrase" else "records"
    bp, np_ = read_shards(pieces_dir / pdir), read_shards(new_pieces / pdir)
    report["pieces_lines"] = compare_lines(bp, np_, pdir)
    bj = json.loads((units_dir / "units.json").read_text(encoding="utf-8"))
    nj = json.loads((new_units / "units.json").read_text(encoding="utf-8"))
    extra = sorted(set(nj) - set(bj))
    report["units_json"] = {
        "extra_keys": extra,
        "extra_allowed": set(extra) <= EXTRA_UNITS_JSON_KEYS,
        "diff_paths": sorted(
            set(
                diff_paths(
                    strip({k: v for k, v in bj.items()}),
                    strip({k: v for k, v in nj.items() if k in bj}),
                )
            )
        ),
    }
    bm = json.loads((units_dir / "measures.json").read_text(encoding="utf-8"))
    nm = json.loads((new_units / "measures.json").read_text(encoding="utf-8"))
    report["measures"] = compare_measures(bm, nm)
    ck = f"{a.tool}.calls"
    report["calls_measure"] = {"base": bm.get(ck), "new": nm.get(ck)}
    pbm = json.loads((pieces_dir / "measures.json").read_text(encoding="utf-8"))
    pnm = json.loads((new_pieces / "measures.json").read_text(encoding="utf-8"))
    report["pieces_measures"] = compare_measures(pbm, pnm)
    report["sent_zero"] = (nm.get(ck) or {}).get("sent") == 0
    (work / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=list), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, default=list)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
