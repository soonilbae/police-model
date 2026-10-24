# SPDX-License-Identifier: Apache-2.0
"""이름이 안 맞은 zip 멤버를 크기+CRC32 로 corpus 파일과 다시 대조한다 (읽기 전용)."""

import collections
import os
import zipfile
import zlib

RAW = "/DATA/raw-data"
C = "/DATA/police-model/corpus/lawcorpus"
pairs = {
    "114.": "법률_지식기반_관계_데이터",
    "115.": "법률-규정_텍스트_분석_데이터_고도화_상황에_따른_판례_데이터",
}


def crc(p):
    c = 0
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(b, c)
    return c


for top in sorted(os.listdir(RAW)):
    k = next((x for x in pairs if top.startswith(x)), None)
    if not k:
        continue
    bysize = collections.defaultdict(list)
    for r, _, fs in os.walk(os.path.join(C, pairs[k])):
        for f in fs:
            p = os.path.join(r, f)
            bysize[os.path.getsize(p)].append(p)
    crcs = {}
    for r, _, fs in os.walk(os.path.join(RAW, top)):
        for f in sorted(fs):
            if not f.lower().endswith(".zip") or any(t in f for t in ("TS_", "VS_")):
                continue
            p = os.path.join(r, f)
            try:
                infos = [i for i in zipfile.ZipFile(p).infolist() if not i.is_dir()]
            except Exception:
                print(top[:5], f, "BROKEN")
                continue
            hit = 0
            for i in infos:
                for q in bysize.get(i.file_size, ()):
                    if q not in crcs:
                        crcs[q] = crc(q)
                    if crcs[q] == i.CRC:
                        hit += 1
                        break
            print(top[:5], f, len(infos), hit)
