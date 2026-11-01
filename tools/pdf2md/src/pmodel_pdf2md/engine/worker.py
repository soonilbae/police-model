# SPDX-License-Identifier: Apache-2.0
"""MinerU 워커 — 엔진 환경 파이썬이 `-I` 로 이 파일 하나를 단독으로 돌린다(docs/tools/pdf2md.md §3.3.5).

도구 패키지에서 mineru·docvortex·torch 를 import 하는 곳은 **이 파일 하나**다(정적 시험 S-imports). 이 파일은 pmodel_pdf2md 를
import 하지 않는다(엔진 환경에는 도구 패키지가 없음 — `-I` 라 경로도 없음). 결과 꼴은 model.EngineResult.to_dict() 와 같게 손으로
맞춘다(시험 S-engine 이 실물로 대조).

규약(engine/__init__.Pool): 표준 입력 한 줄 = 작업 {tid, pdf, file_sha256, pages[1부터], attempt, out}, 표준 출력 한 줄 = 응답.
시작하면 {"ready": true, "versions": {...}} 를 한 번. 환경: containers/extract-gpu/mineru.env + 감독이 주는
PMODEL_PDF2MD_TIER·PMODEL_PDF2MD_SEED·PMODEL_PDF2MD_SERVER_URL·PMODEL_PDF2MD_THREADS·PMODEL_PDF2MD_LOCK_DIR(잠금 파일 자리)·스레드 상한 변수.
호출 규약(§3.3.1): 파이썬 파서 API(MinerUParser)만, parse_mode="txt" 명시, image_analysis=False, VLM 은 주소를 명시한 127.0.0.1 서버.
"""

from __future__ import annotations

import io
import json
import os
import random
import re
import sys
import time
import traceback
from importlib import metadata

DIST = {
    "mineru": "mineru",
    "docvortex": "docvortex",
    "mineru_vl_utils": "mineru-vl-utils",
    "vllm": "vllm",
    "torch": "torch",
    "pypdfium2": "pypdfium2",
}
# model.ENGINE_BLOCK_TYPES 와 같아야 함(이 파일은 엔진 환경에서 단독으로 돌아 import 하지 못함 — 단위 시험이 대조)
KNOWN = {
    "doc_title",
    "paragraph_title",
    "text",
    "abstract",
    "list",
    "ref_text",
    "index",
    "table",
    "image",
    "chart",
    "image_caption",
    "table_caption",
    "chart_caption",
    "image_footnote",
    "table_footnote",
    "chart_footnote",
    "equation",
    "interline_equation",
    "header",
    "footer",
    "page_number",
    "page_footnote",
    "aside_text",
}
DROPPED = re.compile(r"page_idx=(\d+), bbox_fallback=\d+, dropped=(\d+)")
OCR_REC = re.compile(r"OCR-rec[^:\n\r]*: +100%\|[^|]*\| *(\d+)/\d+")


def versions() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for k, dist in DIST.items():
        try:
            out[k] = metadata.version(dist)
        except metadata.PackageNotFoundError:
            out[k] = None
    return out


def page_range(pages: list[int]) -> str:
    """[1,2,3,5] → "1-3,5"(MinerU 쪽 범위 문법 — 1부터, 닫힌 구간)."""
    ps = sorted(set(pages))
    out, a, b = [], ps[0], ps[0]
    for p in ps[1:]:
        if p == b + 1:
            b = p
            continue
        out.append(f"{a}-{b}" if a != b else str(a))
        a = b = p
    out.append(f"{a}-{b}" if a != b else str(a))
    return ",".join(out)


def _spans(node, buf: list[str], eqs: list[list[int]]) -> None:
    """span 목록(text·equation_inline)을 이어 붙임. 목차처럼 줄 묶음이 중첩되면 줄 사이 \\n."""
    if isinstance(node, str):
        buf.append(node)
        return
    if not isinstance(node, list):
        return
    nested = any(isinstance(x, dict) and isinstance(x.get("content"), list) for x in node)
    first = True
    for x in node:
        if not isinstance(x, dict):
            continue
        c = x.get("content")
        if isinstance(c, list):
            if nested and not first:
                buf.append("\n")
            _spans(c, buf, eqs)
        elif isinstance(c, str):
            if x.get("type") == "equation_inline":
                start = sum(len(s) for s in buf)
                buf.append(c)
                eqs.append([start, start + len(c)])
            else:
                buf.append(c)
        first = False


def _strings(node, key: str | None = None):
    """사전·목록 안의 글자열을 모두(좌표·종류·경로 키 제외) — span 꼴이 아닌 본문의 마지막 수단."""
    if isinstance(node, str):
        if key not in _SKIP_KEYS:
            yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in _SKIP_KEYS:
                yield from _strings(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v, key)


_SKIP_KEYS = {
    "type",
    "styles",
    "image_path",
    "path",
    "url",
    "src",
    "image_base64",
    "bbox",
    "index",
    "level",
}


def _text(content) -> tuple[str, list[list[int]]]:
    buf: list[str] = []
    eqs: list[list[int]] = []
    if isinstance(content, dict):
        return " ".join(_strings(content)), []
    _spans(content, buf, eqs)
    return "".join(buf), eqs


def _bbox(b) -> list[float]:
    try:
        return [float(x) for x in b][:4] if b and len(b) == 4 else [0.0, 0.0, 0.0, 0.0]
    except (TypeError, ValueError):
        return [0.0, 0.0, 0.0, 0.0]


def flatten(block: dict) -> list[dict]:
    """middle JSON 블록 하나 → EngineBlock dict 목록(그림·표·차트의 하위를 펼침 — model.EngineBlock 설명)."""
    t = block.get("type", "?")
    idx = int(block.get("index", 0) or 0)
    base = {
        "level": block.get("level"),
        "continues_prev": block.get("continues_prev"),
        "html": None,
        "group": None,
        "group_index": None,
    }
    c = block.get("content")
    if (
        t in ("image", "table", "chart")
        and isinstance(c, list)
        and any(isinstance(x, dict) and "bbox" in x for x in c)
    ):
        out = []
        for x in c:
            if not isinstance(x, dict):
                continue
            ct = x.get("type", "?")
            sub = {
                **base,
                "index": int(x.get("index", idx) or idx),
                "bbox": _bbox(x.get("bbox") or block.get("bbox")),
                "group": t,
                "group_index": idx,
                "inline_equations": [],
            }
            if ct.endswith("_body"):
                sub["type"] = t
                body = x.get("content")
                if t == "table" and isinstance(body, str):
                    sub.update(content="", html=body)
                elif t == "table" and isinstance(body, dict) and isinstance(body.get("html"), str):
                    sub.update(content="", html=body["html"])
                else:
                    # 표 본문이 문자열이 아니면(판에 따라 span 목록·사전) html 없이 글만 넘김 — 병합(B)이 텍스트층
                    # 글자를 그 블록에 배정·셈(조용히 사라지지 않게 — 감사 PD43)
                    sub["content"], sub["inline_equations"] = _text(body)
            else:
                sub["type"] = ct
                sub["content"], sub["inline_equations"] = _text(x.get("content"))
            out.append(sub)
        return out
    if isinstance(c, str):
        text, eqs = c, []
    else:
        text, eqs = _text(c)
    return [
        {
            **base,
            "type": t,
            "index": idx,
            "bbox": _bbox(block.get("bbox")),
            "content": text,
            "inline_equations": eqs,
        }
    ]


def to_result(d: dict, tier: str, logs: list[str], stderr_text: str) -> dict:
    sizes = {}
    for p in (d.get("extensions") or {}).get("docvortex_layout", {}).get("pages", []) or []:
        sizes[p.get("page_idx")] = (float(p.get("width_pt") or 0), float(p.get("height_pt") or 0))
    pages, unknown = [], {}
    for p in d.get("pages", []):
        pi = int(p["page_idx"])
        blocks = []
        for b in p.get("blocks", []) or []:
            for fb in flatten(b):
                if fb["type"] not in KNOWN:
                    unknown[fb["type"]] = unknown.get(fb["type"], 0) + 1
                blocks.append(fb)
        w, h = sizes.get(pi, (0.0, 0.0))
        pages.append({"page": pi + 1, "width_pt": w, "height_pt": h, "blocks": blocks})
    dropped: dict[int, int] = {}
    for ln in logs:
        m = DROPPED.search(ln)
        if m:
            k = int(m.group(1)) + 1
            dropped[k] = dropped.get(k, 0) + int(m.group(2))
    post = sum(int(m.group(1)) for m in OCR_REC.finditer(stderr_text.replace("\r", "\n")))
    warns = [ln[:300] for ln in logs if ln.startswith(("WARNING", "ERROR"))][:50]
    return {
        "engine": "mineru",
        "tier": tier,
        "pages": pages,
        "events": {
            "dropped_blocks": dropped,
            "post_ocr": post,
            "warnings": warns,
            "unknown_types": unknown,
        },
        "versions": versions(),
    }


class _Tee(io.TextIOBase):
    def __init__(self, orig):
        self.orig, self.buf = orig, io.StringIO()

    def write(self, s):
        self.buf.write(s)
        return self.orig.write(s)

    def flush(self):
        self.orig.flush()


def _emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def probe_main(cuda: bool) -> int:
    """시작 전 검사용 탐침(envcheck.probe 가 `-I worker.py --probe [--cuda]` 로 부름 — 엔진 꾸러미 import 를 이 파일 하나에
    두려고, 감사 PD54). 판·라이선스 원문 sha256 은 표준 라이브러리만으로 읽고, --cuda 일 때만 torch 를 불러 CUDA 를 봄
    (그때 감독이 네트워크 없는 이름공간 안에서 띄움)."""
    import hashlib  # noqa: PLC0415

    out: dict = {"python": sys.version.split()[0], "versions": {}, "licenses": {}}
    for d in ("mineru", "docvortex", "mineru-vl-utils", "vllm", "torch", "pypdfium2"):
        try:
            dist = metadata.distribution(d)
        except metadata.PackageNotFoundError:
            out["versions"][d] = None
            continue
        out["versions"][d] = dist.version
        shas = []
        for f in dist.files or []:
            if ".dist-info/licenses/" in str(f):
                shas.append(hashlib.sha256(f.locate().read_bytes()).hexdigest())
        out["licenses"][d] = sorted(shas)
    if cuda:
        try:
            import torch  # noqa: PLC0415

            out["cuda"] = {
                "available": bool(torch.cuda.is_available()),
                "count": torch.cuda.device_count(),
                "torch_cuda": torch.version.cuda,
            }
        except Exception as e:  # 탐침 결과로 돌려줌(시작 전 검사가 판정)
            out["cuda"] = {"available": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
    _emit(out)
    return 0


def relocate_locks() -> None:
    """MinerU 가 가중치 폴더(`MINERU_MODEL_BASE_DIR/.locks`)에 잠금 파일을 쓰는 자리를 작업 영역으로 옮김(읽기 전용 가중치 배치에서도 돎).

    엔진의 잠금 자리는 가중치 폴더에 박혀 있어 환경 변수만으로는 못 옮김(㉡ mineru/model/download.py ModelRepo.lock_path) — 감독이
    PMODEL_PDF2MD_LOCK_DIR(= <work_dir>/locks/mineru) 을 주면 그 한 메서드만 바꿈. 가중치·출력 바이트는 그대로, 잠금 파일 자리만."""
    d = os.environ.get("PMODEL_PDF2MD_LOCK_DIR")
    if not d:
        return
    from pathlib import Path  # noqa: PLC0415

    from mineru.model import download as dl  # noqa: PLC0415 — 엔진 환경에서만

    def lock_path(self) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", self.local_name).strip("._") or "model"
        return Path(d) / f"{safe}.lock"

    dl.ModelRepo.lock_path = lock_path


def main() -> int:
    tier = os.environ.get("PMODEL_PDF2MD_TIER", "flash")
    nthreads = int(os.environ.get("PMODEL_PDF2MD_THREADS", "1") or 1)
    import torch  # noqa: PLC0415 — 엔진 환경에서만. 스레드 상한을 import 직후 고정(4.0.11 에는 MinerU 설정이 없음 — setup §6.4)

    torch.set_num_threads(nthreads)
    torch.set_num_interop_threads(1)
    from loguru import logger  # noqa: PLC0415
    from mineru.config import VlmConfig  # noqa: PLC0415
    from mineru.parser import MinerUParser  # noqa: PLC0415

    relocate_locks()
    captured: list[str] = []
    logger.add(
        lambda m: captured.append(f"{m.record['level'].name} {m.record['message']}"), level="INFO"
    )
    vlm = VlmConfig(engine="vllm", server_url=os.environ.get("PMODEL_PDF2MD_SERVER_URL", ""))
    parser = MinerUParser(tier=tier, parse_mode="txt", image_analysis=False, vlm_config=vlm)
    seed = int(os.environ.get("PMODEL_PDF2MD_SEED", "0") or 0)
    _emit({"ready": True, "versions": versions()})
    for line in sys.stdin:
        task = json.loads(line)
        captured.clear()
        random.seed(seed)
        torch.manual_seed(seed)
        try:
            import numpy as np  # noqa: PLC0415

            np.random.seed(seed % (2**32))
        except ImportError:
            pass
        tee = _Tee(sys.stderr)
        old, sys.stderr = sys.stderr, tee
        t0 = time.time()
        try:
            r = parser.parse(task["pdf"], page_range=page_range(task["pages"]))
            res = to_result(r.to_dict(), tier, list(captured), tee.buf.getvalue())
            with open(task["out"], "w", encoding="utf-8") as fh:
                json.dump(res, fh, ensure_ascii=False)
            reply = {"tid": task["tid"], "ok": True, "seconds": round(time.time() - t0, 3)}
        except BaseException as e:  # 작업 하나의 실패(메모리 부족 포함) — 기록하고 다음 작업
            if isinstance(e, KeyboardInterrupt):
                raise
            msg = f"{type(e).__name__}: {e}"
            oom = isinstance(e, MemoryError) or "out of memory" in msg.lower()
            tb = traceback.format_exc().splitlines()
            reply = {
                "tid": task["tid"],
                "ok": False,
                "kind": "oom" if oom else "error:" + type(e).__name__,
                "error": msg[:1000],
                "log": captured[:60] + tb[:60] + (["…"] + tb[-40:] if len(tb) > 100 else []),
            }
        finally:
            sys.stderr = old
        _emit(reply)
    return 0


if __name__ == "__main__":
    if "--probe" in sys.argv:
        sys.exit(probe_main("--cuda" in sys.argv))
    sys.exit(main())
