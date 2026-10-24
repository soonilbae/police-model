"""data-engineer 회차 3 검증 공용(제품 코드 import 없음)."""
import io, json, glob, os
import zstandard

OUT = "/DATA/police-model/output/ingest"
CORPUS = "/DATA/police-model/corpus"
WORK = "/DATA/police-model/work/research/2026-10-16_ingest_r3"
D115 = "lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터"
D016 = "policecorpus/행정_문서_대상_기계독해_데이터"


def zst_lines(path):
    with open(path, "rb") as f:
        for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
            if ln.strip():
                yield json.loads(ln)


def iter_art(name, ident, sub):
    for p in sorted(glob.glob(os.path.join(OUT, name, ident, sub, "*.jsonl.zst"))):
        yield from zst_lines(p)


def dump(name, obj):
    with open(os.path.join(WORK, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
