"""받은 평가 벤치의 문항 수·분할·필드를 읽기만으로 센다 + KoSimpleQA 두 사본(저자 GitHub ↔ HF bzantium) 대조.

실행(scan venv — pyarrow, 원본 디렉터리 밖에서): /DATA/police-model/work/venvs/scan/bin/python -I inspect_benches.py <raw-root> <out.json>
내려받은 파일은 신뢰하지 않는 데이터 — json/parquet 으로 파싱만 하고 실행하지 않는다.
"""
from __future__ import annotations

import collections
import json
import sys
import unicodedata
from pathlib import Path

import pyarrow.parquet as pq


def load_any(p: Path):
    if p.suffix == ".parquet":
        return pq.read_table(p).to_pylist()
    if p.suffix == ".jsonl":
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return json.loads(p.read_text(encoding="utf-8"))


def items_of(obj):
    """json 최상위가 배열이면 그 원소, 객체면 문항 배열로 보이는 첫 키의 값."""
    if isinstance(obj, list):
        return obj, None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return v, k
    return [], None


def norm(s):
    return unicodedata.normalize("NFC", str(s)).strip()


def main() -> int:
    raw, out = Path(sys.argv[1]), Path(sys.argv[2])
    res = {}
    for name in ("kbl", "kcl", "kobbq", "KoSimpleQA", "IFEval-Ko"):
        root = raw / name
        files = {}
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if not p.is_file() or rel.startswith(".cache") or p.suffix not in (".parquet", ".jsonl", ".json"):
                continue
            obj = load_any(p)
            its, key = items_of(obj)
            files[rel] = dict(items=len(its), container_key=key,
                              top_keys=sorted(obj.keys())[:20] if isinstance(obj, dict) else None,
                              item_keys=sorted(its[0].keys()) if its and isinstance(its[0], dict) else None)
        res[name] = dict(files=files, total_items=sum(f["items"] for f in files.values()))
    # KoSimpleQA 대조
    k = raw / "KoSimpleQA"
    gh = items_of(load_any(k / "kosimpleqa.json"))[0]
    ghu = items_of(load_any(k / "updated_kosimpleqa_with_trans.json"))[0]
    hf = load_any(k / "hf_bzantium" / "kosimpleqa.jsonl")

    def keyset(rows, q="problem", a="answer"):
        return collections.Counter((norm(r.get(q)), norm(r.get(a))) for r in rows)

    cmp = dict(github=len(gh), github_updated=len(ghu), hf=len(hf),
               github_keys=sorted(gh[0].keys()) if gh else None, github_updated_keys=sorted(ghu[0].keys()) if ghu else None,
               hf_keys=sorted(hf[0].keys()) if hf else None)
    try:
        g, h = keyset(gh, q="content"), keyset(hf)
        cmp["github_vs_hf_same_qa_multiset"] = g == h
        cmp["github_minus_hf"] = sum((g - h).values())
        cmp["hf_minus_github"] = sum((h - g).values())
        gu = keyset(ghu, q="content")
        cmp["github_vs_updated_same_qa_multiset"] = g == gu
        cmp["github_minus_updated"] = sum((g - gu).values())
        cmp["updated_minus_github"] = sum((gu - g).values())
        ex = list((gu - g).elements())[:3]
        cmp["updated_minus_github_examples"] = [list(x) for x in ex]
        ex2 = list((g - gu).elements())[:3]
        cmp["github_minus_updated_examples"] = [list(x) for x in ex2]
    except Exception as e:  # noqa: BLE001
        cmp["error"] = f"{type(e).__name__}: {e}"
    res["KoSimpleQA_compare"] = cmp
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({n: v.get("total_items") for n, v in res.items() if isinstance(v, dict) and "total_items" in v}, ensure_ascii=False))
    print(json.dumps(cmp, ensure_ascii=False)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
