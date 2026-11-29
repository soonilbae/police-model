#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gemma 기반 LoRA 정점 학습률 자동 선택(조율자 운영 도구 — 도구 코드 아님).

규칙 정본: docs/tools/cpt.md §15.41 (사람 결정 D2-0820 — 규칙 원문 D2-0757 ⓖ).
  ① 감시 넷(KMMLU-Redux · KMMLU-Pro 법 밖 · HAE-RAE · MMLU-Pro 법 밖)의 eval.accuracy 단순 평균이
     기준점(기반 모델 gemma-4-12b, 같은 묶음·같은 셈)의 같은 평균보다 2%p 넘게 떨어지지 않은 점만 남김(하락 ≤ 0.02).
  ② 남은 점 가운데 개발 기출 299(suite-tune-v0) eval.accuracy 최고값 B.
  ③ 남은 점 가운데 개발 기출 ≥ B − 0.02 인 점의 가장 낮은 학습률을 고름.
  ④ 남은 점이 없으면 자동 선택 중지(끝 코드 2 — 사람에게).
입력 = 출력 루트(output/)의 eval 산출(승인 여부 무관 — 끝난 산출). 읽기만 함.
--write 이면 recipes/police/config/cpt.yaml 의 cpt.gemma_lora.lr_peak 값 한 칸만 바꿈(백업 work/bl-config/).

끝 코드: 0 선택(·쓰기) 끝 · 2 중지 조건(사람에게) · 3 입력 모자람·셈 불일치(자동 선택 못 함) · 4 설정 쓰기 거부.
실행: python3 -I scripts/ops/select_lr_gemma.py [--output-root DIR] [--config FILE] [--write] [--json FILE]
자기 시험: python3 -I scripts/ops/select_lr_gemma.py --selftest
표준 라이브러리 + yaml 만 씀.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
RULE_ID = "lrsel-1"
THRESH_WATCH = 0.02   # 감시 넷 평균 하락 허용(2%p — D2-0820)
THRESH_TIE = 0.02     # 개발 기출 최고와 이 안이면 낮은 학습률(2%p — D2-0820)
EPS = 1e-12           # 부동소수 경계(2%p 정확히 = 통과 · 「안」)

POINTS = (1, 2, 3, 4)                     # 레시피 ev_gemma_lora_lr base_lr1~4
TUNE = "tune"
WATCH = ("watch-kmmlu-redux", "watch-kmmlu-pro", "watch-haerae", "watch-mmlu-pro")
SUITE_LABEL = {
    TUNE: "개발 기출 299",
    "watch-kmmlu-redux": "KMMLU-Redux",
    "watch-kmmlu-pro": "KMMLU-Pro(법 밖)",
    "watch-haerae": "HAE-RAE",
    "watch-mmlu-pro": "MMLU-Pro(법 밖)",
}
# 참고 칸(셈에 쓰지 않음 — 문항 집합이 달라서): 망각 문항 기준 점수의 벤치 이름
PROBE_BENCH = {
    TUNE: "polqa_dev",
    "watch-kmmlu-redux": "kmmlu_redux",
    "watch-kmmlu-pro": "kmmlu_pro_nonlaw",
    "watch-haerae": "haerae",
    "watch-mmlu-pro": "mmlu_pro_nonlaw",
}
PROBE_NAME = "forgetting-probe-gemma-4-12b"
BASE_MODEL_REF_PREFIX = "art://ckpt/model-ckpt.gemma-4-12b@"
SAME_PARAMS = ("position", "scoring", "engine", "condition")


def point_name(i: int, suite: str) -> str:
    return f"ev-cpt-lora-lr-base-lr{i}-{suite}-gemma-4-12b"


def baseline_names(suite: str) -> list[str]:
    names = [point_name(0, suite)]          # 배선 회차가 더할 기준점 run(base_lr0_*) — cpt.md §15.41 ②
    if suite == TUNE:
        names.append("baseline-tune-zero.gemma-4-12b")   # 기존 기반 모델 개발 기출 보기 우도(같은 묶음·같은 셈)
    return names


class InputProblem(Exception):
    """입력 모자람 · 셈 불일치 → 끝 코드 3."""


# ---------------------------------------------------------------- 산출 읽기
def _load_json(p: Path):
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def _load_resolved(p: Path) -> dict:
    """resolved_config.yaml = 머리 주석(#) + JSON 본문. YAML 로 읽으면 5e-05 같은 수가 글자로 읽혀(YAML 1.1) JSON 으로 먼저."""
    text = p.read_text(encoding="utf-8")
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    try:
        return json.loads(body) or {}
    except ValueError:
        return yaml.safe_load(text) or {}


def find_output(out_root: Path, tool: str, name: str) -> tuple[Path, str] | None:
    """이름의 끝난 산출 하나: 승인 별칭(철회 아님)이 있으면 그것, 없으면 manifest.json 이 있는 가장 늦은 것."""
    base = out_root / tool / name
    if not base.is_dir():
        return None
    al = base / "_aliases.json"
    if al.is_file():
        try:
            for a in _load_json(al).get("aliases", []):
                if a.get("alias") == "approved" and not a.get("revoked"):
                    d = base / a["content_id"].split(":")[-1][:12]
                    if (d / "manifest.json").is_file():
                        return d, "승인판"
        except (ValueError, KeyError, OSError):
            pass
    cands = []
    for d in base.iterdir():
        if d.is_dir() and not d.name.startswith("_") and (d / "manifest.json").is_file():
            try:
                created = _load_json(d / "manifest.json").get("created", "")
            except (ValueError, OSError):
                continue
            cands.append((created, d))
    if not cands:
        return None
    cands.sort()
    note = "가장 늦은 끝난 산출" + (f"(같은 이름 {len(cands)}개)" if len(cands) > 1 else "")
    return cands[-1][1], note


def read_eval(out_root: Path, name: str) -> dict:
    hit = find_output(out_root, "eval", name)
    if hit is None:
        raise InputProblem(f"산출 없음: output/eval/{name}")
    d, note = hit
    try:
        me = _load_json(d / "measures.json")
        rc = _load_resolved(d / "resolved_config.yaml")
        bu = _load_json(d / "bundle.json")
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise InputProblem(f"산출을 읽지 못함: {d} ({e})") from e
    params = rc.get("params") or {}
    acc = me.get("eval.accuracy")
    if not isinstance(acc, (int, float)) or isinstance(acc, bool) or not math.isfinite(acc):
        raise InputProblem(f"정답률 칸 eval.accuracy 가 수가 아님: {d}")
    if me.get("eval.sample") is not None or me.get("eval.test_knobs") is not None:
        raise InputProblem(f"표본·시험 손잡이 산출은 쓰지 않음: {d}")
    if rc.get("command") != "evaluate" or params.get("limit") is not None:
        raise InputProblem(f"evaluate 전체 run 이 아님(command·limit): {d}")
    return {
        "name": name, "dir": d, "id": d.name, "note": note,
        "accuracy": float(acc), "n": me.get("eval.n"),
        "params": params,
        "suite_cid": (params.get("suite") or {}).get("content_id"),
        "harness": bu.get("harness_version"),
        "render": (bu.get("render") or {}).get("id"),
        "bundle_suite_cid": bu.get("eval_suite_content_id"),
    }


def read_probe_reference(out_root: Path) -> dict:
    """참고 칸 — 망각 문항 기준 점수(문항 집합이 감시 묶음과 달라 셈에 쓰지 않음)."""
    hit = find_output(out_root, "eval", PROBE_NAME)
    if hit is None:
        return {}
    try:
        pr = _load_json(hit[0] / "measures.json").get("eval.probe", {})
        by = pr["baseline"]["by_bench"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    ref = {}
    for s, b in PROBE_BENCH.items():
        v = (by.get(b) or {}).get("accuracy")
        if isinstance(v, (int, float)):
            ref[s] = (float(v), (by.get(b) or {}).get("questions"))
    ref["_id"] = hit[0].name
    return ref


def _resolve_out(path: str, out_root: Path) -> Path:
    return Path(path.replace("<output>", str(out_root)))


def read_point_lr(out_root: Path, ev: dict, i: int) -> tuple[float, str | None]:
    mn = ev["params"].get("model_native") or {}
    ref, path = mn.get("ref", ""), mn.get("path", "")
    want = f"art://cpt/cpt-lr-probe-lora-{i}-base-gemma-4-12b@"
    if not ref.startswith(want) or not path:
        raise InputProblem(f"{ev['name']}: 모델 입력이 탐침 점 {i} 의 final 이 아님({ref or '없음'})")
    rcp = _resolve_out(path, out_root) / "resolved_config.yaml"
    try:
        rc = _load_resolved(rcp)
    except (OSError, yaml.YAMLError) as e:
        raise InputProblem(f"탐침 산출 설정을 읽지 못함: {rcp} ({e})") from e
    p = rc.get("params") or {}
    lr = p.get("lr_peak")
    if not isinstance(lr, (int, float)) or isinstance(lr, bool) or not (lr > 0):
        raise InputProblem(f"탐침 산출에 정점 학습률이 없음: {rcp}")
    init_cid = (p.get("init") or {}).get("content_id") if isinstance(p.get("init"), dict) else None
    return float(lr), init_cid


# ---------------------------------------------------------------- 같은 셈 대조
def check_same_calc(a: dict, b: dict, what: str) -> None:
    probs = []
    if a["suite_cid"] != b["suite_cid"] or a["bundle_suite_cid"] != b["bundle_suite_cid"]:
        probs.append("평가 묶음(content_id)")
    if a["harness"] != b["harness"]:
        probs.append(f"하네스 판({a['harness']} 대 {b['harness']})")
    if a["render"] != b["render"]:
        probs.append(f"렌더({a['render']} 대 {b['render']})")
    if a["n"] != b["n"]:
        probs.append(f"문항 수({a['n']} 대 {b['n']})")
    for k in SAME_PARAMS:
        if a["params"].get(k) != b["params"].get(k):
            probs.append(f"파라미터 {k}")
    if probs:
        raise InputProblem(f"{what}: 같은 셈이 아님 — " + " · ".join(probs) + f" ({a['dir']} 대 {b['dir']})")


def read_baseline(out_root: Path, suite: str, init_cid: str | None) -> dict:
    tried = []
    for nm in baseline_names(suite):
        try:
            ev = read_eval(out_root, nm)
        except InputProblem as e:
            tried.append(str(e))
            continue
        m = ev["params"].get("model") or {}
        if ev["params"].get("model_native") is not None or not str(m.get("ref", "")).startswith(BASE_MODEL_REF_PREFIX):
            raise InputProblem(f"기준점 {nm}: 모델이 기반 gemma-4-12b 가 아님({m.get('ref')})")
        if init_cid is not None and m.get("content_id") != init_cid:
            raise InputProblem(f"기준점 {nm}: 모델 content_id 가 탐침 출발점(init)과 다름")
        return ev
    raise InputProblem(f"기준점 없음({SUITE_LABEL[suite]}) — 찾은 이름: " + " · ".join(baseline_names(suite))
                       + " | " + " ; ".join(tried))


# ---------------------------------------------------------------- 선택
def select(rows: list[dict], base: dict) -> dict:
    base_watch = sum(base[s] for s in WATCH) / len(WATCH)
    for r in rows:
        r["watch_avg"] = sum(r["acc"][s] for s in WATCH) / len(WATCH)
        r["watch_drop"] = base_watch - r["watch_avg"]
        r["watch_ok"] = r["watch_drop"] <= THRESH_WATCH + EPS
        r["dev"] = r["acc"][TUNE]
        r["dev_gain"] = r["dev"] - base[TUNE]
    ok = [r for r in rows if r["watch_ok"]]
    res = {"base_watch_avg": base_watch, "base_dev": base[TUNE], "passed": [r["lr"] for r in ok]}
    if not ok:
        res["status"] = "stop"
        return res
    best = max(r["dev"] for r in ok)
    near = [r for r in ok if r["dev"] >= best - THRESH_TIE - EPS]
    chosen = min(near, key=lambda r: r["lr"])
    best_row = max(ok, key=lambda r: (r["dev"], -r["lr"]))
    res.update(status="selected", best_dev=best, best_lr=best_row["lr"], near=[r["lr"] for r in near],
               chosen=chosen["lr"], chosen_point=chosen["point"])
    return res


def fmt_lr(x: float) -> str:
    """config 와 같은 꼴: 1.0e-5 · 2.0e-5 · 5.0e-5 · 1.0e-4(소수 한 자리로 되돌아오지 않으면 더 길게)."""
    for digits in (1, 2, 3, 6):
        mant, exp = f"{x:.{digits}e}".split("e")
        s = f"{mant}e{int(exp)}"
        if float(s) == x:
            return s
    return repr(x)


def pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def pp(x: float) -> str:
    return f"{x * 100 + 0.0:+.2f}%p"


# ---------------------------------------------------------------- 설정 쓰기
def write_config(cfg: Path, value: float, backup_dir: Path) -> str:
    text = cfg.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    start = next((k for k, ln in enumerate(lines) if re.match(r"^  gemma_lora:(\s|$)", ln)), None)
    if start is None or not any(re.match(r"^cpt:(\s|$)", ln) for ln in lines[:start]):
        raise PermissionError("cpt.gemma_lora 덩이를 찾지 못함")
    end = next((k for k in range(start + 1, len(lines)) if re.match(r"^  [A-Za-z_]", lines[k])), len(lines))
    pat = re.compile(r"^(    lr_peak:)(\s*)(\S+)(.*)$", re.S)
    hits = [k for k in range(start + 1, end) if pat.match(lines[k])]
    if len(hits) != 1:
        raise PermissionError(f"cpt.gemma_lora.lr_peak 줄이 {len(hits)}개(하나여야 함)")
    k = hits[0]
    m = pat.match(lines[k])
    old = m.group(3)
    new_tok = fmt_lr(value)
    before = yaml.safe_load(text)
    cur = before["cpt"]["gemma_lora"]["lr_peak"]
    if cur is not None:
        if isinstance(cur, (int, float)) and float(cur) == value:
            return f"이미 같은 값({old}) — 바꾸지 않음"
        raise PermissionError(f"cpt.gemma_lora.lr_peak 가 이미 {old} — 덮어쓰지 않음(사람·조율자 확인)")
    gap = m.group(2)
    if len(new_tok) > len(old) and len(gap) > len(new_tok) - len(old):
        gap = gap[: len(gap) - (len(new_tok) - len(old))]   # 주석 자리 맞춤
    lines[k] = m.group(1) + gap + new_tok + m.group(4)
    new_text = "".join(lines)
    after = yaml.safe_load(new_text)
    chk = json.loads(json.dumps(before, default=str))
    chk["cpt"]["gemma_lora"]["lr_peak"] = value
    if json.loads(json.dumps(after, default=str)) != chk or after["cpt"]["gemma_lora"]["lr_peak"] != value:
        raise PermissionError("쓴 뒤 대조 실패(다른 잎이 바뀌었거나 값이 다름) — 쓰지 않음")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bak = backup_dir / f"{cfg.name}.bak-{stamp}-lrselect"
    shutil.copy2(cfg, bak)
    tmp = cfg.with_name(cfg.name + ".tmp-lrselect")
    tmp.write_text(new_text, encoding="utf-8")
    os.replace(tmp, cfg)
    return f"{cfg} 의 cpt.gemma_lora.lr_peak: {old} → {new_tok} (백업 {bak})"


# ---------------------------------------------------------------- 본체
def run(out_root: Path, cfg: Path, do_write: bool, json_out: Path | None, backup_dir: Path,
        echo=print) -> int:
    echo(f"[학습률 자동 선택 — 규칙 {RULE_ID} · docs/tools/cpt.md §15.41 · 사람 결정 D2-0820]")
    echo(f"출력 루트: {out_root}")
    rows, init_cids, used = [], set(), []
    try:
        for i in POINTS:
            acc, evs = {}, {}
            for s in (TUNE,) + WATCH:
                ev = read_eval(out_root, point_name(i, s))
                evs[s], acc[s] = ev, ev["accuracy"]
                used.append(ev)
            lr, init_cid = read_point_lr(out_root, evs[TUNE], i)
            for s in WATCH:
                lr_s, _ = read_point_lr(out_root, evs[s], i)
                if lr_s != lr:
                    raise InputProblem(f"점 {i}: 묶음마다 탐침 산출이 다름({SUITE_LABEL[s]})")
            if init_cid:
                init_cids.add(init_cid)
            rows.append({"point": i, "lr": lr, "acc": acc, "evs": evs})
        if len({r["lr"] for r in rows}) != len(rows):
            raise InputProblem("점 넷의 학습률이 서로 다르지 않음")
        if len(init_cids) > 1:
            raise InputProblem("점 넷의 출발점(init)이 서로 다름")
        init_cid = next(iter(init_cids)) if init_cids else None
        base, bevs = {}, {}
        for s in (TUNE,) + WATCH:
            b = read_baseline(out_root, s, init_cid)
            for r in rows:
                check_same_calc(r["evs"][s], b, f"점 {r['point']} · {SUITE_LABEL[s]}")
            bevs[s], base[s] = b, b["accuracy"]
            used.append(b)
    except InputProblem as e:
        echo(f"\n자동 선택 못 함(입력 모자람·셈 불일치): {e}")
        echo("→ 끝 코드 3. 설정을 바꾸지 않음. 모자란 산출을 마저 내거나(cpt.md §15.41 ②) 사람·조율자에게.")
        return 3

    rows.sort(key=lambda r: r["lr"])
    res = select(rows, base)
    ref = read_probe_reference(out_root)

    hdr = ["정점 학습률"] + [SUITE_LABEL[s] for s in (TUNE,) + WATCH] + ["감시 넷 평균", "기준 대비", "감시 조건", "개발 기출 기준 대비"]
    echo("\n" + " | ".join(hdr))
    echo(" | ".join(["기준점(기반 모델)"] + [pct(base[s]) for s in (TUNE,) + WATCH]
                    + [pct(res["base_watch_avg"]), "—", "—", "—"]))
    for r in rows:
        echo(" | ".join([fmt_lr(r["lr"])] + [pct(r["acc"][s]) for s in (TUNE,) + WATCH]
                        + [pct(r["watch_avg"]), pp(-r["watch_drop"]), "통과" if r["watch_ok"] else "탈락(2%p 넘게 하락)",
                           pp(r["dev_gain"])]))
    echo("\n기준점 산출: " + " · ".join(f"{SUITE_LABEL[s]} = eval/{bevs[s]['name']}/{bevs[s]['id']}" for s in (TUNE,) + WATCH))
    notes = sorted({ev["note"] for ev in used if ev["note"] != "승인판"})
    if notes:
        echo("읽은 산출 가운데 승인판이 아닌 것: " + " · ".join(notes))
    if ref:
        echo(f"참고(셈에 안 씀 — 문항 집합이 감시 묶음과 다름): 망각 문항 기준 점수 eval/{PROBE_NAME}/{ref['_id']} — "
             + " · ".join(f"{SUITE_LABEL[s]} {pct(ref[s][0])}({ref[s][1]}문항)" for s in (TUNE,) + WATCH if s in ref))

    out = {"rule": RULE_ID, "decision": "D2-0820", "status": res["status"],
           "baseline": {s: {"accuracy": base[s], "output": f"eval/{bevs[s]['name']}/{bevs[s]['id']}"} for s in (TUNE,) + WATCH},
           "baseline_watch_avg": res["base_watch_avg"],
           "points": [{"lr": r["lr"], "lr_text": fmt_lr(r["lr"]),
                       "accuracy": r["acc"], "watch_avg": r["watch_avg"], "watch_drop": r["watch_drop"],
                       "watch_ok": r["watch_ok"],
                       "outputs": {s: f"eval/{r['evs'][s]['name']}/{r['evs'][s]['id']}" for s in (TUNE,) + WATCH}}
                      for r in rows]}

    if res["status"] == "stop":
        echo(f"\n선택 없음: 네 점 모두 감시 넷 평균이 기준점({pct(res['base_watch_avg'])})보다 2%p 넘게 떨어짐.")
        echo("→ 자동 선택 중지(D2-0820) · 끝 코드 2. 설정을 바꾸지 않음 — 사람에게 올림(표를 그대로 붙여서).")
        if json_out:
            json_out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 2

    ch = fmt_lr(res["chosen"])
    why = (f"감시 조건 통과 {len(res['passed'])}점({', '.join(fmt_lr(x) for x in sorted(res['passed']))}) 가운데 "
           f"개발 기출 최고 {pct(res['best_dev'])}({fmt_lr(res['best_lr'])}) — 최고와 2%p 안인 점 "
           f"{', '.join(fmt_lr(x) for x in sorted(res['near']))} 가운데 가장 낮은 학습률")
    echo(f"\n선택: 정점 학습률 {ch}  ({why})")
    echo(f"config 꼴: cpt.gemma_lora.lr_peak: {ch}")
    sel = next(r for r in rows if r["lr"] == res["chosen"])
    ledger = (f"조율자 기록 — 학습률 자동 선택(D2-0820 · 규칙 {RULE_ID} cpt.md §15.41): cpt.gemma_lora.lr_peak = {ch}. "
              f"기준점 개발 기출 {pct(base[TUNE])} · 감시 넷 평균 {pct(res['base_watch_avg'])}; "
              + " / ".join(f"{fmt_lr(r['lr'])} 기출 {pct(r['dev'])}·감시 {pct(r['watch_avg'])}({pp(-r['watch_drop'])}, "
                           f"{'통과' if r['watch_ok'] else '탈락'})" for r in rows)
              + f". 고른 점 기출 {pp(sel['dev_gain'])}·감시 {pp(-sel['watch_drop'])}.")
    echo(f"장부 문안: {ledger}")
    out.update(chosen=res["chosen"], chosen_text=ch, reason=why, ledger_text=ledger)
    code = 0
    if do_write:
        try:
            echo("쓰기: " + write_config(cfg, res["chosen"], backup_dir))
        except (PermissionError, OSError, KeyError, TypeError, yaml.YAMLError) as e:
            echo(f"설정 쓰기 거부: {e} → 끝 코드 4")
            code = 4
    else:
        echo("(--write 를 주지 않아 설정을 바꾸지 않음)")
    if json_out:
        json_out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return code


# ---------------------------------------------------------------- 자기 시험
def _fake_tree(root: Path, dev: dict, watch: dict, base_dev: float, base_watch: list[float]) -> Path:
    out = root / "output"
    suite_cid = {s: f"merkle:sha256:{'%02d' % k}" + "ab" * 31 for k, s in enumerate((TUNE,) + WATCH)}
    init_cid = "merkle:sha256:" + "ac" * 32
    lrs = {1: 1e-5, 2: 2e-5, 3: 5e-5, 4: 1e-4}

    def put_eval(name: str, acc: float, suite: str, model: dict | None, model_native: dict | None, cid: str):
        d = out / "eval" / name / cid[:12]
        d.mkdir(parents=True)
        (d / "manifest.json").write_text(json.dumps({"created": "2026-11-29T00:00:00Z", "name": name}))
        (d / "measures.json").write_text(json.dumps({"eval.accuracy": acc, "eval.n": 100 + len(suite),
                                                     "eval.sample": None, "eval.test_knobs": None}))
        (d / "bundle.json").write_text(json.dumps({"harness_version": "eval-2", "render": {"id": "render-1"},
                                                   "eval_suite_content_id": suite_cid[suite]}))
        rc = {"command": "evaluate", "params": {"limit": None, "position": "balanced_cyclic", "scoring": ["letter_likelihood"],
                                                "engine": "hf", "condition": "closed", "model": model,
                                                "model_native": model_native,
                                                "suite": {"content_id": suite_cid[suite]}}}
        (d / "resolved_config.yaml").write_text("# pmodel resolved_config\n" + json.dumps(rc))

    for i, lr in lrs.items():
        cd = out / "cpt" / f"cpt-lr-probe-lora-{i}-base-gemma-4-12b" / f"{i:012d}"
        cd.mkdir(parents=True)
        (cd / "resolved_config.yaml").write_text(json.dumps({"params": {"lr_peak": lr, "init": {"content_id": init_cid}}}))
        mn = {"ref": f"art://cpt/cpt-lr-probe-lora-{i}-base-gemma-4-12b@approved",
              "path": f"<output>/cpt/cpt-lr-probe-lora-{i}-base-gemma-4-12b/{i:012d}"}
        put_eval(point_name(i, TUNE), dev[i], TUNE, None, mn, f"{i}0" + "0" * 10)
        for k, s in enumerate(WATCH):
            put_eval(point_name(i, s), watch[i][k], s, None, mn, f"{i}{k + 1}" + "0" * 10)
    bm = {"ref": "art://ckpt/model-ckpt.gemma-4-12b@gate_passed", "content_id": init_cid}
    put_eval("baseline-tune-zero.gemma-4-12b", base_dev, TUNE, bm, None, "b0" + "0" * 10)
    for k, s in enumerate(WATCH):
        put_eval(point_name(0, s), base_watch[k], s, bm, None, f"b{k + 1}" + "0" * 10)
    return out


_FAKE_CFG = """cpt:
  lora_arm:
    lr_peak: 1.0e-4            # 공유
  gemma_lora:                  # 머리 주석
    seq_start_bos: doc_prefix
    lr_peak: null              # 〔V1-fail-design〕 주석 그대로
                               #   이어지는 주석
    lr_probe:
      lr1: 1.0e-5
  gemma_full:
    lr_peak: null              # 다른 덩이 — 바뀌면 안 됨
"""


def selftest() -> int:
    base_watch = [0.50, 0.55, 0.30, 0.40]                     # 평균 0.4375
    cases = []
    # ① 정상 선택: 1e-4 는 감시 탈락(−3%p), 5e-5 가 기출 최고(0.56), 2e-5 는 0.53(최고와 3%p — 2%p 밖) → 5e-5
    cases.append(("정상 선택", 0, 5e-5,
                  {1: 0.47, 2: 0.53, 3: 0.56, 4: 0.60},
                  {1: [0.50, 0.55, 0.30, 0.40], 2: [0.50, 0.54, 0.30, 0.40], 3: [0.49, 0.54, 0.29, 0.39],
                   4: [0.47, 0.52, 0.27, 0.37]}))
    # ② 동률 → 낮은 쪽: 5e-5 최고 0.56, 2e-5 0.54(정확히 2%p 안 — 경계 포함), 1e-5 0.535(2.5%p 밖) → 2e-5
    #    감시: 5e-5 는 정확히 −2%p(경계 통과)
    cases.append(("동률 → 낮은 쪽", 0, 2e-5,
                  {1: 0.535, 2: 0.54, 3: 0.56, 4: 0.50},
                  {1: [0.50, 0.55, 0.30, 0.40], 2: [0.50, 0.55, 0.30, 0.40], 3: [0.48, 0.53, 0.28, 0.38],
                   4: [0.40, 0.45, 0.20, 0.30]}))
    # ③ 중지: 네 점 모두 감시 평균 −2.5%p 이하
    cases.append(("중지", 2, None,
                  {1: 0.50, 2: 0.52, 3: 0.55, 4: 0.58},
                  {i: [0.475, 0.525, 0.275, 0.375] for i in POINTS}))
    fails = 0
    for title, want_code, want_lr, dev, watch in cases:
        with tempfile.TemporaryDirectory(prefix="lrsel-") as td:
            root = Path(td)
            out = _fake_tree(root, dev, watch, 0.45, base_watch)
            cfg = root / "cpt.yaml"
            cfg.write_text(_FAKE_CFG, encoding="utf-8")
            jo = root / "sel.json"
            log: list[str] = []
            code = run(out, cfg, True, jo, root / "bak", echo=log.append)
            got = json.loads(jo.read_text()) if jo.is_file() else {}
            after = yaml.safe_load(cfg.read_text())
            ok = code == want_code and got.get("chosen") == want_lr
            if want_lr is None:
                ok = ok and after["cpt"]["gemma_lora"]["lr_peak"] is None and not (root / "bak").exists()
            else:
                exp = yaml.safe_load(_FAKE_CFG)
                exp["cpt"]["gemma_lora"]["lr_peak"] = want_lr
                ok = ok and after == exp and len(list((root / "bak").iterdir())) == 1
                ok = ok and f"lr_peak: {fmt_lr(want_lr)}" in cfg.read_text() and "주석 그대로" in cfg.read_text()
            print(f"[{'통과' if ok else '실패'}] {title}: 끝 코드 {code}(기대 {want_code}) · 선택 "
                  f"{fmt_lr(got['chosen']) if got.get('chosen') else '없음'}(기대 {fmt_lr(want_lr) if want_lr else '없음'})")
            if not ok:
                fails += 1
                print("\n".join(log))
    # ④ 덧: 기준점 없음 → 끝 코드 3 · 설정 그대로
    with tempfile.TemporaryDirectory(prefix="lrsel-") as td:
        root = Path(td)
        out = _fake_tree(root, cases[0][3], cases[0][4], 0.45, base_watch)
        shutil.rmtree(out / "eval" / point_name(0, "watch-haerae"))
        cfg = root / "cpt.yaml"
        cfg.write_text(_FAKE_CFG, encoding="utf-8")
        code = run(out, cfg, True, None, root / "bak", echo=lambda *_: None)
        ok = code == 3 and cfg.read_text() == _FAKE_CFG
        print(f"[{'통과' if ok else '실패'}] 기준점 없음: 끝 코드 {code}(기대 3) · 설정 그대로")
        fails += 0 if ok else 1
    print(f"자기 시험: {4 - fails}/4 통과")
    return 0 if fails == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Gemma LoRA 정점 학습률 자동 선택(D2-0820 · cpt.md §15.41)")
    ap.add_argument("--output-root", type=Path, default=REPO / "output")
    ap.add_argument("--config", type=Path, default=REPO / "recipes/police/config/cpt.yaml")
    ap.add_argument("--backup-dir", type=Path, default=REPO / "work/bl-config")
    ap.add_argument("--write", action="store_true", help="고른 값을 cpt.gemma_lora.lr_peak 에 적음(그 값 한 칸만)")
    ap.add_argument("--json", type=Path, default=None, help="표·선택·근거를 JSON 으로도 씀")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    return run(a.output_root.resolve(), a.config.resolve(), a.write, a.json, a.backup_dir)


if __name__ == "__main__":
    sys.exit(main())
