# SPDX-License-Identifier: Apache-2.0
"""가짜 엔진 — 시험·배선 점검용, 결정적, pypdfium2 만(docs/tools/pdf2md.md §3.3.5).

텍스트층의 보이는 글자를 줄 → 블록으로 묶고, 쪽 가로 중앙으로 단을 갈라 왼쪽 단 → 오른쪽 단 순서로 낸다. 맨 위·아래 5% 줄은
header·footer, 숫자만인 줄은 page_number. MinerU 를 흉내 내는 두 버릇:
  ① 블록 안 줄을 공백 하나로 이음(줄끝 공백 제거 시험) ② 사용자 정의 영역 글자가 이어진 조각을 「▣OCR▣」로 바꿈(걷어냄 시험).
고장 손잡이(파라미터 밖 — 그래서 판 문자열에 붙여 캐시 키·derivation_key 가 갈림):
  PMODEL_PDF2MD_FAKE_FAULT=<파일 sha256 앞 12자>:<hang|crash|range:<쪽>>[,…]
    hang = 응답하지 않음(시간 상한 → 재시도 → engine_timeout) · crash = 시도 1 에서만 프로세스가 죽음(재시도 성공 → retry_ok) ·
    range:<쪽> = 그 쪽이 든 작업은 실패(시도 2 에서 그 범위만 engine_failed)
  PMODEL_PDF2MD_FAKE_DEADLINE_S=<초> = 가짜 엔진의 시간 상한(시험이 hang 을 빨리 보게 — 실엔진에는 없음)
워커로 돌 때: `python -m pmodel_pdf2md.engine.fake --worker`(engine/__init__.Pool 규약).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from importlib import metadata
from pathlib import Path
from typing import Any

from ..model import EngineBlock, EngineEvents, EnginePage, EngineResult, PageLayer
from . import Engine, EngineContext, EngineSession, Pool, WorkerSpec

FAKE_VERSION = "fake-1"
FAULT_ENV = "PMODEL_PDF2MD_FAKE_FAULT"
DEADLINE_ENV = "PMODEL_PDF2MD_FAKE_DEADLINE_S"
EDGE = 0.05  # 맨 위·아래 5% 줄 = 머리말·꼬리말
SPLIT_GAP_EM = (
    1.0  # 한 pdfium 줄 안에서 글자 간격이 글꼴 크기의 이 배를 넘으면 다른 조각(단 사이 등)
)
PARA_GAP_LINES = 0.8  # 줄 사이 세로 간격이 줄 높이의 이 배를 넘으면 새 블록
OCR_MARK = "\u25a3OCR\u25a3"  # ▣OCR▣
_PUA_RUN = re.compile("[\ue000-\uf8ff\U000f0000-\U0010ffff]+")
_DIGITS = re.compile(r"^[\-\u2013\u2014\s]*\d{1,4}[\-\u2013\u2014\s]*$")
_SENT_END = re.compile('[.!?\u3002\u300d\u201d\u2019")]\\s*$')


def fault_value() -> str:
    return os.environ.get(FAULT_ENV, "").strip()


def versions() -> dict[str, str]:
    v = FAKE_VERSION
    if fault_value():
        v += "+fault:" + fault_value()
    if os.environ.get(DEADLINE_ENV):
        v += "+deadline:" + os.environ[DEADLINE_ENV]
    try:
        pv = metadata.version("pypdfium2")
    except metadata.PackageNotFoundError:
        pv = None
    return {"fake": v, "pypdfium2": pv}  # type: ignore[dict-item]


# ───────────────────────────── 쪽 하나 → 블록 ─────────────────────────────


def _segments(pl: PageLayer) -> list[dict[str, Any]]:
    """보이는 글자를 pdfium 줄 안에서 큰 간격·뒤로 뜀으로 다시 갈라 조각(가짜 「줄」)으로."""
    segs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    prev = None
    for i, ch in enumerate(pl.text):
        if not pl.visible[i]:
            continue
        if pl.generated[i] and ch in "\r\n":
            cur, prev = None, None
            continue
        b = pl.boxes[i] if pl.boxes else (0.0, 0.0, 0.0, 0.0)
        if pl.generated[i] and b == (0.0, 0.0, 0.0, 0.0):
            if cur is not None:
                cur["chars"].append((" ", None))
            continue
        size_n = max(pl.sizes[i], 1.0) / max(pl.width_pt, 1.0) if pl.sizes else 0.02
        split = (
            cur is None
            or prev is None
            or pl.lines[i] != cur["line"]
            or b[0] - prev[2] > SPLIT_GAP_EM * size_n
            or b[2] < prev[0] - size_n
        )
        if split:
            cur = {"line": pl.lines[i], "chars": []}
            segs.append(cur)
        cur["chars"].append((ch, b))
        if not ch.isspace():
            prev = b
    out = []
    for s in segs:
        boxes = [b for _, b in s["chars"] if b is not None and not _.isspace()]
        text = "".join(c for c, _ in s["chars"]).strip()
        if not text or not boxes:
            continue
        out.append(
            {
                "text": text,
                "bbox": (
                    min(b[0] for b in boxes),
                    min(b[1] for b in boxes),
                    max(b[2] for b in boxes),
                    max(b[3] for b in boxes),
                ),
            }
        )
    return out


def _union(bs: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    return (
        round(min(b[0] for b in bs), 4),
        round(min(b[1] for b in bs), 4),
        round(max(b[2] for b in bs), 4),
        round(max(b[3] for b in bs), 4),
    )


def _ocr_quirk(s: str) -> str:
    return _PUA_RUN.sub(OCR_MARK, s)


def page_blocks(pl: PageLayer) -> list[EngineBlock]:
    segs = _segments(pl)
    parts, body = [], []
    for s in segs:
        x0, y0, x1, y1 = s["bbox"]
        if _DIGITS.match(s["text"]):
            parts.append(("page_number", s))
        elif y1 <= EDGE:
            parts.append(("header", s))
        elif y0 >= 1 - EDGE:
            parts.append(("footer", s))
        else:
            s["col"] = (
                "full"
                if (x0 < 0.45 and x1 > 0.55)
                else ("left" if (x0 + x1) / 2 < 0.5 else "right")
            )
            body.append(s)
    two = any(s["col"] == "left" for s in body) and any(s["col"] == "right" for s in body)
    if two:
        top = min(s["bbox"][1] for s in body if s["col"] != "full")
        rank = {"left": 1, "right": 2}
        body.sort(
            key=lambda s: (
                (0 if s["bbox"][1] < top else 3) if s["col"] == "full" else rank[s["col"]],
                s["bbox"][1],
                s["bbox"][0],
            )
        )
    else:
        body.sort(key=lambda s: (s["bbox"][1], s["bbox"][0]))
    groups: list[list[dict[str, Any]]] = []
    for s in body:
        g = groups[-1] if groups else None
        if g is not None:
            last = g[-1]
            lh = max(last["bbox"][3] - last["bbox"][1], 1e-6)
            gap = s["bbox"][1] - last["bbox"][3]
            overlap = min(s["bbox"][2], last["bbox"][2]) - max(s["bbox"][0], last["bbox"][0])
            same_col = (
                s["col"] == last["col"] or not two
            )  # 1단 쪽은 줄 폭(full·left)이 달라도 같은 단
            if same_col and 0 <= gap <= PARA_GAP_LINES * lh and overlap > 0:
                g.append(s)
                continue
        groups.append([s])
    blocks: list[EngineBlock] = []
    idx = 0
    for kind, s in sorted(parts, key=lambda p: p[1]["bbox"][1]):
        if kind == "header":
            blocks.append(
                EngineBlock(
                    type="header",
                    index=idx,
                    bbox=_union([s["bbox"]]),
                    content=_ocr_quirk(s["text"]),
                )
            )
            idx += 1
    for g in groups:
        text = " ".join(s["text"] for s in g)  # 버릇 ①: 줄을 공백 하나로 이음
        blocks.append(
            EngineBlock(
                type="text",
                index=idx,
                bbox=_union([s["bbox"] for s in g]),
                content=_ocr_quirk(text),
            )
        )
        idx += 1
    for kind, s in sorted(parts, key=lambda p: p[1]["bbox"][1]):
        if kind != "header":
            blocks.append(
                EngineBlock(
                    type=kind, index=idx, bbox=_union([s["bbox"]]), content=_ocr_quirk(s["text"])
                )
            )
            idx += 1
    return blocks


def convert(pdf: str, pages: list[int], tier: str) -> EngineResult:
    from .. import textlayer  # noqa: PLC0415 — 워커 프로세스에서만 필요(pypdfium2 적재를 늦춤)

    out: list[EnginePage] = []
    prev_last: EngineBlock | None = None
    prev_page = None
    for pl in textlayer.iter_pages(pdf, pages, chars=True):
        blocks = page_blocks(pl)
        body = [b for b in blocks if b.type == "text"]
        if (
            body
            and prev_last is not None
            and prev_page == pl.page - 1
            and not _SENT_END.search(prev_last.content)
        ):
            body[0].continues_prev = True
        if body:
            prev_last, prev_page = body[-1], pl.page
        out.append(
            EnginePage(page=pl.page, width_pt=pl.width_pt, height_pt=pl.height_pt, blocks=blocks)
        )
    return EngineResult(
        engine="fake", tier=tier, pages=out, events=EngineEvents(post_ocr=0), versions=versions()
    )


# ───────────────────────────── 워커 ─────────────────────────────


def _faults(sha: str) -> list[str]:
    out = []
    for item in fault_value().split(","):
        pre, _, what = item.strip().partition(":")
        if pre and what and sha.startswith(pre):
            out.append(what)
    return out


def _emit(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def worker_main() -> int:
    tier = os.environ.get("PMODEL_PDF2MD_TIER", "flash")
    _emit({"ready": True, "versions": versions()})
    for line in sys.stdin:
        task = json.loads(line)
        f = _faults(task.get("file_sha256", ""))
        if "hang" in f:
            time.sleep(10**6)
        if "crash" in f and task.get("attempt") == 1:
            os._exit(3)
        bad = [w for w in f if w.startswith("range:") and int(w.split(":")[1]) in task["pages"]]
        if bad:
            _emit(
                {
                    "tid": task["tid"],
                    "ok": False,
                    "kind": "error:FakeFault",
                    "error": f"고장 손잡이 {bad[0]}",
                }
            )
            continue
        try:
            res = convert(task["pdf"], task["pages"], tier)
            Path(task["out"]).write_text(
                json.dumps(res.to_dict(), ensure_ascii=False), encoding="utf-8"
            )
            _emit({"tid": task["tid"], "ok": True})
        except Exception as e:  # 작업 하나의 실패 — 기록하고 다음 작업
            _emit(
                {
                    "tid": task["tid"],
                    "ok": False,
                    "kind": "error:" + type(e).__name__,
                    "error": f"{type(e).__name__}: {e}"[:500],
                }
            )
    return 0


# ───────────────────────────── 엔진·세션 ─────────────────────────────


class FakeSession(EngineSession):
    engine_name = "fake"

    def _deadline(self, n_pages: int) -> float:
        v = os.environ.get(DEADLINE_ENV)
        return float(v) if v else super()._deadline(n_pages)

    def _start(self) -> None:
        src = str(Path(__file__).resolve().parents[2])
        n = self.ctx.max_workers or max(1, min(4, os.cpu_count() or 1))
        env = {
            k: v
            for k, v in os.environ.items()
            if k in ("PATH", "HOME", "LANG", "LC_ALL", FAULT_ENV, DEADLINE_ENV)
        }
        env.update(
            PYTHONPATH=src,
            PMODEL_PDF2MD_TIER=self.ctx.tier,
            OMP_NUM_THREADS="1",
            PYTHONUNBUFFERED="1",
        )
        specs = [
            WorkerSpec(
                argv=[sys.executable, "-m", "pmodel_pdf2md.engine.fake", "--worker"],
                env=env,
                cwd=str(self.ctx.workdir),
                label="cpu",
            )
            for _ in range(n)
        ]
        self._specs = specs
        self.versions = versions()
        self.weights_lock_sha256 = None
        self.run_context = {
            "engine": "fake",
            "tier": self.ctx.tier,
            "workers": n,
            "threads_per_worker": 1,
            "network_namespace": "not_needed",
            "gpus": [],
        }

    def _launch(self) -> None:
        self.pool = Pool(self._specs, self.ctx.workdir / "logs", self.ctx.redact)


class FakeEngine(Engine):
    name = "fake"

    def open(self, ctx: EngineContext) -> FakeSession:
        return FakeSession(ctx)


if __name__ == "__main__":
    if "--worker" in sys.argv:
        sys.exit(worker_main())
