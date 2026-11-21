# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N818 — 계약 오류 이름
"""학습 안 망각 문항 채점 · 경보 · 점검 ⑤b(docs/tools/cpt.md §15.8·§15.8a·§15.9 ⑤b — 구현 회차 C5). 한 장 경로(hf.train)와 분할 경로(fsdp._worker)가 같은 `Watcher` 를 쓴다.

- 채점 = eval 의 보기 문자 우도와 같은 계산: 묶음 계획(forget.build_batches — 도구 프로세스가 미리 짜서 파일로 넘김)의 순전파 줄을 오른쪽 채움으로
  돌려 프롬프트 줄은 마지막 위치 분포에서 보기 토큰 값을, 전체 줄은 이어쓰기 토큰 로그 확률 합을 읽는다(eval engines/hf.HFScorer.logprobs 와 같은 순서).
  순전파는 학습과 같은 뿌리 모듈·같은 자료형(한 장 = autocast bf16, 분할 = FSDP 혼합 정밀)으로, **캐시를 끈** 호출(lossfn._forward_kw)이다.
  분할이면 묶음을 순위마다 나눠 돌리고(모든 순위가 같은 횟수 — 모자란 순위는 버리는 순전파) 결과를 모음.
- 기준점(0 지점) = 첫 걸음 전(재개 상태를 불러오기 전 — init 가중치)에 잼 → 점검 ⑤b(probe 의 ref_logprobs 대조). 학습 run 은 어긋나면 첫 걸음 전에
  preflight_check_failed. 평가 지점마다 채점 → 판정(forget.Book) → 경보면 호출자가 그 걸음 상태를 쓰고 멈춤.
- 결과는 부분 산출 폴더 `<_partial>/<열쇠>/probe/`(baseline.json · point-<토큰 15자리>.json — 고른 보기만)에 순위 0 이 원자적으로 씀. 같은 서명이면
  다시 돌릴 때 재사용(끊긴 run·경보 뒤 인정하고 이어 가는 run). 판정은 순위 0 이 하고 결과를 모든 순위에 알림(모두 같이 멈춤).
torch 는 함수 안에서만 import 한다.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .._vendor.pmodel_train import forget as FG  # noqa: N812 — 공용 엔진 사본(C6 — cpt forget.py 를 지움)

BASELINE = "baseline.json"


def _atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True, allow_nan=False))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def point_file(d: Path, tokens: int) -> Path:
    return d / f"point-{tokens:015d}.json"


def read_results(d: Path, sig: str) -> tuple[dict[str, Any] | None, dict[int, list[int]]]:
    """부분 산출 폴더의 같은 서명 결과 — (기준점 {picks, check}, 지점 토큰 → 고른 보기). 도구 프로세스(measures)와 순위 0 이 씀."""
    base = None
    pts: dict[int, list[int]] = {}
    try:
        b = json.loads((d / BASELINE).read_text(encoding="utf-8"))
        if b.get("sig") == sig:
            base = b
    except (OSError, ValueError):
        pass
    if d.is_dir():
        for f in sorted(d.glob("point-*.json")):
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if r.get("sig") == sig:
                pts[int(r["tokens"])] = [int(x) for x in r["picks"]]
    return base, pts


def flip(meta: list[list[Any]], base: list[int], tok: int, knob: list[Any]) -> list[int]:
    """시험 손잡이 watch_flip [part, lo, hi](음성 대조 전용): 지점의 고른 보기를 기준점 그대로 두되(학습으로 흔들린 값이 시험 판정을 흔들지 않게),
    토큰 lo…hi 지점에서는 그 부분 줄을 정답이 아닌 자리로 바꿈(하락 주입). 실제 채점은 그대로 돌고 결과만 바꿔 적음."""
    part, lo, hi = str(knob[0]), int(knob[1]), int(knob[2])
    if not lo <= tok <= hi:
        return list(base)
    return [
        (int(m[4]) + 1) % int(m[5]) if m[1] == part else k for m, k in zip(meta, base, strict=True)
    ]


class Watcher:
    """w = {dir, sig, rows, tokens, meta, step_tokens, points[], forgetting, domain, domain_level, enforce_5b, flip}
    rows·tokens = 묶음 계획(forget.build_batches 의 rows·batches·req_* JSON · 이은 토큰 int32 파일) · meta = {lines(forget.line_meta), benches, ref}
    points = 평가 지점 걸음 · forgetting·domain = 경보 설정(None = 끔) · enforce_5b = ⑤b 어긋나면 멈춤(학습 run) · flip = 시험 손잡이 [part, lo, hi]."""

    def __init__(
        self,
        w: dict[str, Any] | None,
        *,
        rank: int = 0,
        world: int = 1,
        sharded: bool = False,
        dev: Any = None,
        autocast: bool = False,
        log: Callable[[str], None] = print,
    ) -> None:
        self.w = w or {}
        self.on = w is not None
        self.rank, self.world, self.sharded = rank, world, sharded
        self.dev, self.autocast, self.log = dev, autocast, log
        self.dir = Path(self.w["dir"]) if self.on else None
        self.book: FG.Book | None = None
        self.picks_cache: dict[int, list[int]] = {}
        self.base_info: dict[str, Any] | None = None
        self.base_picks: list[int] = []
        self.points_info: dict[int, dict[str, Any]] = {}
        if self.on:
            self.meta = json.loads(Path(self.w["meta"]).read_text(encoding="utf-8"))
            self.plan = json.loads(Path(self.w["rows"]).read_text(encoding="utf-8"))
            self.point_steps = set(self.w.get("points") or ())

    # ── 분할 경로 알림 ──
    def _bcast(self, obj: Any) -> Any:
        if not self.sharded:
            return obj
        import torch.distributed as dist  # noqa: PLC0415

        box = [obj]
        dist.broadcast_object_list(box, src=0)
        return box[0]

    # ── 채점 ──
    def _score(self, root: Any, model: Any) -> list[list[float]]:
        """모든 순위가 부름. 반환 = 줄마다 보기 로그 확률(모든 순위에 같은 값)."""
        import inspect  # noqa: PLC0415

        import torch  # noqa: PLC0415

        from .lossfn import _forward_kw  # noqa: PLC0415

        plan = self.plan
        rows, batches = plan["rows"], plan["batches"]
        n_tok = int(plan["n_tokens"])
        toks = torch.from_file(self.w["tokens"], shared=False, size=n_tok, dtype=torch.int32)
        wrapped = root is not model
        keep_logits = "logits_to_keep" in inspect.signature(model.forward).parameters
        mine = batches[self.rank :: self.world]
        n_iter = -(-len(batches) // self.world)
        out: dict[int, float] = {}
        was = root.training
        root.eval()
        try:
            with torch.no_grad():
                for i in range(n_iter):
                    real = i < len(mine)
                    bt = mine[i] if real else (mine[0] if mine else batches[0])
                    chunk = [rows[r] for r in bt]
                    width = max(int(r[1]) for r in chunk)
                    x = torch.zeros((len(chunk), width), dtype=torch.long)
                    for j, r in enumerate(chunk):
                        off, ln = int(r[0]), int(r[1])
                        x[j, :ln] = toks[off : off + ln].to(torch.long)
                    start = min(int(r[2]) - 1 for r in chunk) if keep_logits else 0
                    keep = torch.arange(start, width, device=self.dev) if keep_logits else None
                    with torch.autocast(self.dev.type, dtype=torch.bfloat16, enabled=self.autocast):
                        if wrapped:
                            logits = root(x.to(self.dev), keep=keep, logits=True)
                        else:
                            kw = _forward_kw(x.to(self.dev), None)
                            if keep is not None:
                                kw["logits_to_keep"] = keep
                            logits = root(**kw).logits
                    if not real:
                        continue
                    logits = logits.float()
                    pr = [(j, r) for j, r in enumerate(chunk) if r[3] is not None]
                    if pr:
                        ri = torch.tensor([j for j, _ in pr], device=self.dev)
                        last = torch.tensor([int(r[1]) - 1 - start for _, r in pr], device=self.dev)
                        lp = torch.log_softmax(logits[ri, last], dim=-1)
                        pick = [(k, t) for k, (_, r) in enumerate(pr) for t in r[3]]
                        vals = lp[
                            torch.tensor([k for k, _ in pick], device=self.dev),
                            torch.tensor([t for _, t in pick], device=self.dev),
                        ].tolist()
                        n = 0
                        for _k, (_, r) in enumerate(pr):
                            for q in r[4]:
                                out[int(q)] = float(vals[n])
                                n += 1
                    for j, r in enumerate(chunk):
                        if r[3] is not None:
                            continue
                        pl, ln = int(r[2]), int(r[1])
                        c = x[j, pl:ln].to(self.dev)
                        pos = torch.arange(pl - 1 - start, ln - 1 - start, device=self.dev)
                        rr = torch.log_softmax(logits[j, pos], dim=-1)
                        out[int(r[4][0])] = float(rr.gather(-1, c[:, None]).sum())
        finally:
            root.train(was)
        if self.sharded:
            import torch.distributed as dist  # noqa: PLC0415

            got: list[Any] = [None] * self.world
            dist.all_gather_object(got, out)
            for g in got:
                out.update(g)
        n_lines = len(self.meta["lines"])
        vals = [out[q] for q in range(len(plan["req_line"]))]
        return FG.lps_of_requests(
            n_lines,
            plan["req_line"],
            plan["req_opt"],
            vals,
            [int(m[5]) for m in self.meta["lines"]],
        )

    # ── 기준점 · ⑤b ──
    def baseline(self, root: Any, model: Any) -> dict[str, Any] | None:
        """첫 걸음 전(init 가중치 — 재개 상태를 불러오기 전)에 부름. 같은 서명의 기준점이 있으면 재사용. ⑤b 를 내고(enforce_5b 면) 어긋나면 멈춤."""
        if not self.on:
            return None
        from .hf import EngineFailure  # noqa: PLC0415

        assert self.dir is not None
        t = time.monotonic()
        cached = None
        if self.rank == 0:
            b, pts = read_results(self.dir, self.w["sig"])
            cached = b
            self.picks_cache = pts
        cached = self._bcast(cached)
        if cached is None:
            lps = self._score(root, model)
            doc = None
            if self.rank == 0:
                picks = [FG.argmax_first(v) for v in lps]
                check = FG.check_5b(self.meta["lines"], lps, self.meta["ref"], self.meta["benches"])
                doc = {"sig": self.w["sig"], "picks": picks, "check": check}
                _atomic_json(self.dir / BASELINE, doc)
            cached = self._bcast(doc)
            hit = False
        else:
            hit = True
        self.base_info = {
            "cached": hit,
            "seconds": round(time.monotonic() - t, 3),
            "check": cached["check"],
        }
        if self.rank == 0:
            self.base_picks = list(cached["picks"])
            self.book = FG.Book(
                self.meta["lines"],
                self.meta["benches"],
                cached["picks"],
                float(self.w.get("domain_level") or FG.FORGET_CI_LEVEL),
            )
        if self.w.get("enforce_5b") and not cached["check"]["pass"]:
            raise EngineFailure(
                "preflight_check_failed", "점검 ⑤b: " + FG.check_5b_message(cached["check"])
            )
        self.log(
            f"cpt: 망각 문항 기준점 {'재사용' if hit else '채점'} — ⑤b 일치 {cached['check']['agree_share']}"
            f"·경보 평균 차 {cached['check']['avg_diff_pp']}%p"
        )
        return self.base_info

    def _alarm(self, upto: int) -> dict[str, Any] | None:
        al = None
        if self.rank == 0 and self.book is not None:
            al = self.book.alarm(self.w.get("forgetting"), self.w.get("domain"), upto)
        return self._bcast(al)

    def check_restart(self, start: int, root: Any, model: Any) -> dict[str, Any] | None:
        """재개 직후(첫 걸음 start 전) — 이미 채점한 지점(걸음 < start) 가운데 인정 안 된 경보가 있으면 그 경보(호출자가 멈춤 — 상태는 그때 씀).
        불러온 상태의 걸음(start − 1)이 평가 지점인데 결과가 없으면(상태를 쓴 뒤 채점 전에 끊김) 지금 가중치가 바로 그 지점이라 여기서 채점."""
        if not self.on:
            return None
        st = self.w["step_tokens"]
        prev = start - 1
        if prev in self.point_steps:
            have = (prev * st in self.picks_cache) if self.rank == 0 else None
            if not self._bcast(have):
                self.at_point(prev, root, model)
        if self.rank == 0 and self.book is not None:
            for tok, picks in sorted(self.picks_cache.items()):
                if tok // st < start and tok // st in self.point_steps:
                    self.book.add(tok, picks)
        return self._alarm((start - 1) * st)

    def at_point(self, s: int, root: Any, model: Any) -> dict[str, Any] | None:
        """걸음 s 끝 — 평가 지점이면 채점(같은 서명 결과가 있으면 재사용)하고 판정. 경보면 {tokens, kind, message}."""
        if not self.on or s not in self.point_steps:
            return None
        assert self.dir is not None
        tok = s * self.w["step_tokens"]
        t = time.monotonic()
        picks = self.picks_cache.get(tok) if self.rank == 0 else None
        picks = self._bcast(picks)
        hit = picks is not None
        if picks is None:
            lps = self._score(root, model)
            if self.rank == 0:
                picks = [FG.argmax_first(v) for v in lps]
                fl = self.w.get("flip")
                if fl:
                    picks = flip(self.meta["lines"], self.base_picks, tok, fl)
                _atomic_json(
                    point_file(self.dir, tok), {"sig": self.w["sig"], "tokens": tok, "picks": picks}
                )
                self.picks_cache[tok] = picks
        if self.rank == 0 and self.book is not None:
            self.book.add(tok, picks)
        self.points_info[tok] = {"cached": hit, "seconds": round(time.monotonic() - t, 3)}
        return self._alarm(tok)

    def summary(self) -> dict[str, Any] | None:
        if not self.on:
            return None
        return {
            "baseline": self.base_info,
            "points": {str(k): v for k, v in sorted(self.points_info.items())},
        }
