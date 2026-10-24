"""MinerU 파싱 워커 — 표준입력으로 작업(JSON 한 줄)을 받아 파싱하고 결과 측정을 표준출력 한 줄로 낸다.

bench.py 가 띄운다(직접 실행 용도 아님). 한 프로세스 = 한 워커, 작업은 파일 하나(+쪽 범위).
환경: containers/extract-gpu/mineru.env + bench.py 가 주는 스레드 상한.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import traceback
from collections import Counter
from pathlib import Path

TAG = re.compile(r"<[^>]+>")
SKIP_KEYS = {"type", "styles", "image_path", "path", "url", "src", "image_base64", "bbox", "index", "level"}


def strings(node, key=None):
    """블록 content 트리에서 글자열만 모은다(type·경로·좌표 키는 뺌)."""
    if isinstance(node, str):
        if key not in SKIP_KEYS:
            yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in SKIP_KEYS:
                yield from strings(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v, key)


def nonspace(s: str) -> Counter:
    return Counter(c for c in s if not c.isspace())


def text_layer_counters(pdf: str, page_idxs: list[int]) -> dict[int, Counter]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(pdf)
    out = {}
    for i in page_idxs:
        page = doc[i]
        tp = page.get_textpage()
        out[i] = nonspace(tp.get_text_range())
        tp.close()
        page.close()
    doc.close()
    return out


def measure(d: dict, pdf: str, expected: list[int]) -> dict:
    pages = d.get("pages", [])
    got_idx = [p.get("page_idx") for p in pages]
    n_blocks = 0
    bbox_ok = 0
    types = Counter()
    out_chars_by_type: Counter = Counter()
    extra_by_type: Counter = Counter()
    layer = text_layer_counters(pdf, [i for i in got_idx if isinstance(i, int)])
    for p in pages:
        idx = p.get("page_idx")
        lay = layer.get(idx, Counter())
        page_out = Counter()
        per_type_counts = []
        for b in p.get("blocks", []):
            n_blocks += 1
            t = b.get("type", "?")
            types[t] += 1
            bb = b.get("bbox")
            if isinstance(bb, list) and len(bb) == 4 and all(0 <= float(x) <= 1 for x in bb):
                bbox_ok += 1
            c = nonspace(TAG.sub("", "".join(strings(b.get("content")))))
            per_type_counts.append((t, c))
            page_out.update(c)
        # 쪽 단위로 「텍스트층보다 많이 나온 글자」를 센 뒤 블록 유형에 비례 배분
        extra = page_out - lay
        for t, c in per_type_counts:
            out_chars_by_type[t] += sum(c.values())
            extra_by_type[t] += sum(min(v, extra.get(ch, 0)) for ch, v in c.items())
    total_out = sum(out_chars_by_type.values())
    total_extra = sum(extra_by_type.values())
    return {
        "pages_out": len(pages),
        "page_idx_ok": got_idx == expected,
        "page_idx_first_last": [got_idx[0], got_idx[-1]] if got_idx else None,
        "blocks": n_blocks,
        "bbox_ok_ratio": round(bbox_ok / n_blocks, 4) if n_blocks else None,
        "block_types": dict(types.most_common()),
        "out_chars": total_out,
        "layer_chars": sum(sum(c.values()) for c in layer.values()),
        "not_in_layer_ratio": round(total_extra / total_out, 5) if total_out else None,
        "not_in_layer_by_type": {t: [extra_by_type[t], out_chars_by_type[t]] for t in out_chars_by_type if extra_by_type[t]},
        "tier_used": d.get("extensions", {}).get("mineru", {}),
        "producer": d.get("metadata", {}).get("producer", {}),
    }


def main() -> int:
    import torch  # noqa: F401  스레드 상한을 import 직후 고정

    nthreads = int(os.environ.get("BENCH_TORCH_THREADS", "0"))
    if nthreads:
        torch.set_num_threads(nthreads)
        torch.set_num_interop_threads(1)
    from mineru.config import VlmConfig
    from mineru.parser import MinerUParser

    tier = os.environ["BENCH_TIER"]
    server_url = os.environ.get("BENCH_SERVER_URL", "")
    vlm = VlmConfig(engine="vllm", server_url=server_url, max_concurrency=int(os.environ.get("BENCH_MAX_CONC", "100")))
    parser = MinerUParser(tier=tier, parse_mode="txt", image_analysis=False, vlm_config=vlm)
    print(json.dumps({"ready": True, "pid": os.getpid()}), flush=True)
    for line in sys.stdin:
        task = json.loads(line)
        t0 = time.time()
        res = {"task": task["id"], "pid": os.getpid()}
        try:
            r = parser.parse(task["pdf"], page_range=task.get("page_range", ""))
            res["sec"] = round(time.time() - t0, 3)
            d = r.to_dict()
            out = Path(task["out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(d, ensure_ascii=False))
            res.update(measure(d, task["pdf"], task["expected"]))
            res["ok"] = True
        except Exception as e:  # 실패도 측정 결과(원칙 10)
            res["sec"] = round(time.time() - t0, 3)
            res["ok"] = False
            tb = traceback.format_exc().splitlines()
            res["error"] = f"{type(e).__name__}: {e}"[:2000]
            res["traceback"] = tb[:60] + (["…"] + tb[-40:] if len(tb) > 100 else [])
        print(json.dumps(res, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
