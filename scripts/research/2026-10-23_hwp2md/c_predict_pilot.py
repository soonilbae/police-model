"""산출 전에 계약 규칙(§2.2·§11.2)으로 파일럿 135 행을 미리 고른다 — 도구 산출의 고르기 대조 정답지(엔진·도구 실행 없음).
사용: uv run --offline --frozen python -I scripts/research/2026-10-23_hwp2md/c_predict_pilot.py \
        --raw output/ingest/admrul-raw/<id12> --text output/ingest/admrul-text/<id12> \
        [--config recipes/police/config.yaml(같은 폴더의 config/*.yaml 도 합쳐 읽음)] [--input-select ingest_format] [--frame …/pilot_frame.jsonl] --out <파일.jsonl>
출력: 행마다 {id, sha256, size, format, magic, stratum, rank} + stdout 층별 수·틀과 겹침."""
import argparse, json, os, sys
from pathlib import Path
from collections import Counter
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c_check_artifact as C

def _base_config(rd) -> dict:
    """config.yaml ⊕ config/*.yaml — recipe.read_base_config 와 같은 합침(pmodel_core 가 없는 환경이면 최상위 절만 합침)."""
    try:
        from pmodel_core.recipe import read_base_config
        return read_base_config(Path(rd))
    except ImportError:
        out: dict = {}
        for p in (Path(rd) / "config.yaml", *sorted((Path(rd) / "config").glob("*.yaml"))):
            for k, v in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).items():
                out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
        return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True); ap.add_argument("--text", required=True)
    ap.add_argument("--config", default="/DATA/police-model/recipes/police/config.yaml")
    ap.add_argument("--strata-json", help="config 대신 층 목록 JSON 파일(시험용)")
    ap.add_argument("--input-select", default="ingest_format")
    ap.add_argument("--frame"); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    strata = json.load(open(a.strata_json, encoding="utf-8")) if a.strata_json else _base_config(os.path.dirname(os.path.abspath(a.config)))["convert"]["hwp_pilot"]["strata"]
    rows = C.read_shards(a.raw, "index"); docs = {d["id"]: d for d in C.read_shards(a.text, "documents")}
    picked, by = C.select_pilot(C.eligible_rows(rows, a.input_select), docs, strata)
    with open(a.out, "w", encoding="utf-8") as f:
        for r, s, k in picked:
            f.write(json.dumps({"id": r["id"], "sha256": r["sha256"], "size": r["size"], "format": r["format"], "magic": r["magic"], "stratum": s, "rank": k}, ensure_ascii=False) + "\n")
    print("고름", len(picked), "층", json.dumps(by, ensure_ascii=False))
    if a.frame and os.path.exists(a.frame):
        fr = [json.loads(l) for l in open(a.frame, encoding="utf-8")]
        fs = {f["sha256"]: f for f in fr}
        same = sum(1 for r, s, _ in picked if r["sha256"] in fs and C.FRAME_TO_CONTRACT.get(fs[r["sha256"]]["stratum"]) == s)
        print("틀", len(fr), "겹침(sha)", sum(1 for r, _, _ in picked if r["sha256"] in fs), "같은 층", same,
              "층별 틀/계약", {s: (n, Counter(x for _, x, _ in picked).get(s, 0)) for s, n in Counter(C.FRAME_TO_CONTRACT.get(f["stratum"]) for f in fr).items()})
    return picked, by

if __name__ == "__main__":
    main()
