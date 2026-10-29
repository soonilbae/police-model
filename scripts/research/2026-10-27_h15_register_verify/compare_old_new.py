"""H15 T8 2차 — 이전 후보 산출물과 다시 등록한 산출물 비교(같은 이름, 다른 content_id).

파일마다: 압축 푼 index 샤드 바이트(레코드 내용) 같음? · resolved_config 차이 줄 · measures.json 차이 키 · logs 차이 파일 ·
manifest 의 content_id·derivation_key. 읽기만. 쓰기: work/research/2026-10-27_h15_register_verify/compare_old_new.json
사용: python3 -I compare_old_new.py <이름>=<옛 id12>:<새 id12> ...
"""
from __future__ import annotations

import difflib
import hashlib
import json
import sys
from pathlib import Path

import zstandard

REPO = Path("/DATA/police-model")
OUT = REPO / "work/research/2026-10-27_h15_register_verify/compare_old_new.json"


def unz(p: Path) -> bytes:
    with p.open("rb") as f:
        return zstandard.ZstdDecompressor().stream_reader(f).read()


def files(d: Path) -> dict[str, Path]:
    return {str(p.relative_to(d)): p for p in d.rglob("*") if p.is_file()}


def main(argv: list[str]) -> int:
    rep, ok = {}, True
    for a in argv:
        name, ids = a.split("=")
        old_id, new_id = ids.split(":")
        do, dn = REPO / "output/ingest" / name / old_id, REPO / "output/ingest" / name / new_id
        fo, fn = files(do), files(dn)
        r: dict = {"old": old_id, "new": new_id, "only_old": sorted(set(fo) - set(fn)), "only_new": sorted(set(fn) - set(fo))}
        idx = sorted(k for k in fo if k.startswith("index/"))
        r["index_shards"] = len(idx)
        r["index_records_same"] = all(k in fn and unz(fo[k]) == unz(fn[k]) for k in idx)
        r["index_sha256_new"] = {k: hashlib.sha256(unz(fn[k])).hexdigest()[:16] for k in idx if k in fn}
        diff_files = [k for k in sorted(set(fo) & set(fn)) if fo[k].read_bytes() != fn[k].read_bytes()]
        r["differing_files"] = diff_files
        ro, rn = (do / "resolved_config.yaml").read_text().splitlines(), (dn / "resolved_config.yaml").read_text().splitlines()
        r["resolved_config_diff"] = [line for line in difflib.unified_diff(ro, rn, lineterm="", n=0)
                                     if line[:1] in "+-" and not line.startswith(("+++", "---"))]
        mo, mn = json.loads((do / "measures.json").read_text()), json.loads((dn / "measures.json").read_text())
        r["measures_diff"] = {k: [mo.get(k), mn.get(k)] for k in sorted(set(mo) | set(mn)) if mo.get(k) != mn.get(k)}
        mfo, mfn = json.loads((do / "manifest.json").read_text()), json.loads((dn / "manifest.json").read_text())
        r["manifest"] = {k: [mfo.get(k), mfn.get(k)] for k in ("content_id", "derivation_key", "params_hash", "rights")
                         if mfo.get(k) != mfn.get(k)}
        ok &= r["index_records_same"] and not r["only_old"] and not r["only_new"]
        rep[name] = r
        print(name, "레코드 같음" if r["index_records_same"] else "레코드 다름", "다른 파일", diff_files,
              "resolved_config 차이", r["resolved_config_diff"], "measure 차이", list(r["measures_diff"]))
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
