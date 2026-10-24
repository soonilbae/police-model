"""corpus 안 AI Hub 원천 파일에 쓰기 금지 권한(chmod a-w) — 사람 결정 D2-0112 ②(Q2-082).

대상: recipes/police/sources.toml 의 aihub_* 행 location 이 가리키는 데이터셋 디렉터리(첫 두 경로 성분)
아래의 모든 일반 파일. 링크 수가 1 이 아닌 파일은 다른 경로(원본 /DATA/raw-data 일 수 있음)와 inode 를
나누므로 건드리지 않고 보고만 한다. 바이트·mtime 은 바뀌지 않는다(권한만 — ctime 만 바뀜).

  python -I lock.py plan    # 대상 목록·전 상태 기록(before.tsv), 바꾸지 않음
  python -I lock.py apply   # plan 기록과 대조한 뒤 chmod a-w, after.tsv·검증
"""

import os
import stat
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CORPUS = REPO / "corpus"
OUT = REPO / "work" / "research" / "2026-10-19_aihub_lock"
WRITE_BITS = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH


def dataset_dirs():
    entries = tomllib.loads((REPO / "recipes/police/sources.toml").read_text(encoding="utf-8"))
    dirs = set()
    for key, row in entries.items():
        if not (isinstance(row, dict) and key.startswith("aihub_")):
            continue
        for loc in row.get("location", []):
            parts = Path(loc).parts
            dirs.add(CORPUS / parts[0] / parts[1])
    return sorted(dirs)


def scan():
    rows = []
    for d in dataset_dirs():
        if not d.is_dir():
            raise SystemExit(f"데이터셋 디렉터리 없음: {d}")
        for root, _, files in os.walk(d):
            for name in files:
                p = Path(root) / name
                st = p.lstat()
                if not stat.S_ISREG(st.st_mode):
                    continue
                rows.append((p.relative_to(CORPUS).as_posix(), st.st_size, st.st_mtime_ns,
                             stat.S_IMODE(st.st_mode), st.st_nlink, st.st_ino))
    return rows


def write_tsv(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write("path\tsize\tmtime_ns\tmode\tnlink\tinode\n")
        for r in rows:
            f.write(f"{r[0]}\t{r[1]}\t{r[2]}\t{r[3]:o}\t{r[4]}\t{r[5]}\n")


def read_tsv(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            p, size, mt, mode, nl, ino = line.rstrip("\n").split("\t")
            out[p] = (int(size), int(mt), int(mode, 8), int(nl), int(ino))
    return out


def summary(rows):
    multi = [r for r in rows if r[4] != 1]
    writable = [r for r in rows if r[4] == 1 and r[3] & WRITE_BITS]
    print(f"데이터셋 디렉터리 {len(dataset_dirs())} · 파일 {len(rows)} · "
          f"{sum(r[1] for r in rows) / 2**30:.2f} GiB · 쓰기 가능(링크 1) {len(writable)} · 링크 수≠1(건너뜀) {len(multi)}")
    for r in multi[:20]:
        print(f"  건너뜀 nlink={r[4]}: {r[0]}")
    return writable, multi


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    OUT.mkdir(parents=True, exist_ok=True)
    rows = scan()
    if mode == "plan":
        write_tsv(OUT / "before.tsv", rows)
        summary(rows)
        return
    if mode != "apply":
        raise SystemExit("plan | apply")
    before = read_tsv(OUT / "before.tsv")
    now = {r[0]: r[1:] for r in rows}
    if set(now) != set(before):
        raise SystemExit(f"plan 뒤 파일 목록이 바뀜: +{len(set(now) - set(before))} −{len(set(before) - set(now))}")
    for p, (size, mt, _, nl, ino) in before.items():
        if now[p][0] != size or now[p][1] != mt or now[p][4] != ino:
            raise SystemExit(f"plan 뒤 바뀜: {p}")
    writable, _ = summary(rows)
    for r in writable:
        os.chmod(CORPUS / r[0], r[3] & ~WRITE_BITS)
    after = scan()
    write_tsv(OUT / "after.tsv", after)
    bad = []
    for r in after:
        size, mt, _, nl, ino = before[r[0]]
        if (r[1], r[2], r[5]) != (size, mt, ino):
            bad.append(f"내용 표지 바뀜: {r[0]}")
        if nl == 1 and r[3] & WRITE_BITS:
            bad.append(f"쓰기 비트 남음: {r[0]}")
    if bad:
        raise SystemExit("\n".join(bad[:20]))
    print(f"완료: {len(writable)} 파일 chmod a-w, 크기·mtime·inode 전수 불변({len(after)}), 쓰기 비트 남은 링크-1 파일 0")


if __name__ == "__main__":
    main()
