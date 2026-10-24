# SPDX-License-Identifier: Apache-2.0
"""raw-data(AI Hub 원본 zip) 의 각 멤버가 corpus 에 이미 있는지 대조한다 (읽기 전용).
판정: 같은 basename + 같은 크기 → present. 결과는 zip 별 요약을 TSV 로 출력."""

import collections
import os
import sys
import zipfile

RAW = "/DATA/raw-data"
CORPUS = "/DATA/police-model/corpus"
MAP = {  # raw 디렉터리 접두 → corpus 데이터셋 디렉터리
    "016.": "policecorpus/행정_문서_대상_기계독해_데이터",
    "019.": "lawcorpus/법률_규정_텍스트_분석_데이터",
    "01.": "lawcorpus/민사법_LLM_사전학습_및_Instruction_Tuning_데이터",
    "03.": "lawcorpus/행정법_LLM_사전학습_및_Instruction_Tuning_데이터",
    "04.": "lawcorpus/형사법_LLM_사전학습_및_Instruction_Tuning_데이터",
    "114.": "lawcorpus/법률_지식기반_관계_데이터",
    "115.": "lawcorpus/법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터",
    "138.": "policecorpus/초거대_언어모델_신뢰성_벤치마크_데이터",
    "151.": "lawcorpus/금융_법률_문서_기계독해_데이터",
}


def nfc(s):
    import unicodedata  # noqa: PLC0415 — 옮기면 import 시점이 바뀜

    return unicodedata.normalize("NFC", s)


def index(d):
    idx = collections.defaultdict(set)
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f)
            idx[nfc(f)].add(os.path.getsize(p))
    return idx


def zname(info):
    n = info.filename
    if not (info.flag_bits & 0x800):
        try:  # noqa: SIM105 — 동작 보존(자명한 정리 회차 밖)
            n = n.encode("cp437").decode("cp949")
        except Exception:
            pass
    return nfc(n)


out = []
for top in sorted(os.listdir(RAW)):
    key = next((k for k in MAP if top.startswith(k)), None)
    if not key:
        continue
    cdir = os.path.join(CORPUS, MAP[key])
    idx = index(cdir)
    for root, _, files in os.walk(os.path.join(RAW, top)):
        for f in sorted(files):
            p = os.path.join(root, f)
            if not f.lower().endswith(".zip"):
                continue
            try:
                infos = [i for i in zipfile.ZipFile(p).infolist() if not i.is_dir()]
            except Exception as e:
                out.append(
                    (
                        top,
                        os.path.relpath(p, RAW),
                        "BROKEN",
                        0,
                        0,
                        0,
                        os.path.getsize(p),
                        str(e)[:60],
                    )
                )
                continue
            pres = sum(1 for i in infos if i.file_size in idx.get(os.path.basename(zname(i)), ()))
            out.append(
                (
                    top,
                    os.path.relpath(p, RAW),
                    "OK",
                    len(infos),
                    pres,
                    sum(i.file_size for i in infos),
                    os.path.getsize(p),
                    "",
                )
            )
w = sys.stdout
w.write("dataset\tzip\tstatus\tmembers\tpresent_in_corpus\tuncompressed\tzip_bytes\tnote\n")
for r in out:
    w.write("\t".join(map(str, r)) + "\n")
