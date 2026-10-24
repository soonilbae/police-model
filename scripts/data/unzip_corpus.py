# SPDX-License-Identifier: Apache-2.0
"""corpus 안에 남은 zip 을 그 자리에서 풀고 지운다 (corpus 에 zip 을 두지 않는 규칙).

zip 하나는 같은 디렉터리의 <zip 이름(확장자 제외)>/ 로 풀린다. 안에 zip 이 또 있으면 없어질 때까지 반복한다.
깨진 zip 은 지우지 않고 남겨 목록만 출력한다. 경로 탈출(../)은 막는다.
--dry-run 이면 찾기만 한다. /DATA/raw-data 는 대상이 아니다.

예: python3 -I scripts/data/unzip_corpus.py /DATA/police-model/corpus [--dry-run]
"""

import sys
import zipfile
from pathlib import Path


def member_name(info):
    n = info.filename
    if not (info.flag_bits & 0x800):  # UTF-8 플래그가 없으면 한국어 이름은 대개 cp949
        try:  # noqa: SIM105 — 동작 보존(자명한 정리 회차 밖)
            n = n.encode("cp437").decode("cp949")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return n


def safe_part(part: str, limit: int = 200) -> str:
    """파일시스템 이름 한도(255바이트)를 넘는 경로 조각은 확장자를 남기고 줄인다(원래 이름의 해시 8자를 붙임)."""
    if len(part.encode("utf-8")) <= limit:
        return part
    import hashlib  # noqa: PLC0415 — 긴 이름일 때만 필요(옮기면 import 시점이 바뀜)

    stem, dot, ext = part.rpartition(".")
    if not dot or len(ext) > 8:
        stem, ext = part, ""
    tag = hashlib.sha256(part.encode("utf-8")).hexdigest()[:8]
    keep = stem.encode("utf-8")[: limit - 20].decode("utf-8", "ignore")
    return f"{keep}~{tag}" + (f".{ext}" if ext else "")


def unzip(path: Path) -> int:
    dest = path.with_suffix("")
    if dest.exists() and not dest.is_dir():
        dest = path.with_name(path.stem + "_unzipped")
    root = dest.resolve()
    n = 0
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = "/".join(safe_part(p) for p in member_name(info).split("/"))
            target = (dest / name).resolve()
            if root not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))  # CRC 불일치면 예외
            n += 1
    path.unlink()
    return n


def main():
    root = Path(sys.argv[1])
    if str(root.resolve()).startswith("/DATA/raw-data"):
        sys.exit("raw-data 는 수정하지 않는다")
    dry = "--dry-run" in sys.argv
    broken, done, files = set(), 0, 0
    while True:
        zips = [
            p
            for p in root.rglob("*")
            if p.suffix.lower() == ".zip" and p.is_file() and p not in broken
        ]
        if not zips:
            break
        if dry:
            for p in zips:
                print(p)
            print(f"zip {len(zips)}개", file=sys.stderr)
            return
        for p in zips:
            try:
                files += unzip(p)
                done += 1
            except Exception as e:
                broken.add(p)
                print(f"깨짐: {p} ({e})", file=sys.stderr)
    print(f"푼 zip {done}개, 나온 파일 {files}개, 깨진 zip {len(broken)}개", file=sys.stderr)


if __name__ == "__main__":
    main()
