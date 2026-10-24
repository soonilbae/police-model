# SPDX-License-Identifier: Apache-2.0
"""/DATA/raw-data 의 AI Hub 원천(TS/VS) zip 중 corpus 에 없는 것을 corpus/<데이터셋>/source/<zip 이름>/ 로 푼다.

raw-data 는 읽기만 한다(D2-0007, 읽기 전용 규칙). zip 은 corpus 에 복사하지 않고 멤버를 바로 풀며,
zipfile 이 읽을 때 CRC32 를 검증한다. 풀린 파일 목록은 source/MANIFEST.tsv 에 남긴다.
가져올 대상은 2026-10-14 대조 결과(라벨과 내용이 겹치지 않는 원천)만이다 — docs/data/corpus-review.md 참고.
"""

import glob
import os
import sys
import unicodedata
import zipfile

RAW = "/DATA/raw-data"
C = "/DATA/police-model/corpus"
TARGETS = [  # (raw 디렉터리 glob, corpus 데이터셋)
    ("04.*", "lawcorpus/형사법_LLM_사전학습_및_Instruction_Tuning_데이터"),
    ("03.*", "lawcorpus/행정법_LLM_사전학습_및_Instruction_Tuning_데이터"),
    ("019.*", "lawcorpus/법률_규정_텍스트_분석_데이터"),
    ("138.*", "policecorpus/초거대_언어모델_신뢰성_벤치마크_데이터"),
]


def member_name(info):
    n = info.filename
    if not (info.flag_bits & 0x800):
        try:  # noqa: SIM105 — 동작 보존(자명한 정리 회차 밖)
            n = n.encode("cp437").decode("cp949")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return unicodedata.normalize("NFC", n)


total = 0
for pat, ds in TARGETS:
    zips = sorted(
        p
        for p in glob.glob(os.path.join(RAW, pat, "**", "*.zip"), recursive=True)
        if os.path.basename(p).startswith(("TS_", "VS_"))
    )
    root = os.path.join(C, ds, "source")
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "MANIFEST.tsv"), "w", encoding="utf-8") as man:
        man.write("zip\tmember\tbytes\tcrc32\tpath\n")
        for zp in zips:
            stem = unicodedata.normalize("NFC", os.path.basename(zp)[:-4]).strip()
            with zipfile.ZipFile(zp) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    name = member_name(info)
                    rel = os.path.join(stem, os.path.basename(name))
                    dest = os.path.join(root, rel)
                    if os.path.exists(dest) and os.path.getsize(dest) == info.file_size:
                        pass  # 이어하기
                    else:
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        data = z.read(info)  # CRC 불일치면 BadZipFile 예외
                        tmp = dest + ".part"
                        with open(tmp, "wb") as f:
                            f.write(data)
                        os.replace(tmp, dest)
                    man.write(
                        f"{os.path.relpath(zp, RAW)}\t{name}\t{info.file_size}\t{info.CRC:08x}\t{rel}\n"
                    )
                    total += 1
            print(f"{ds.split('/')[-1][:20]} {stem}", file=sys.stderr, flush=True)
print(f"풀린 파일 {total}개", file=sys.stderr)
