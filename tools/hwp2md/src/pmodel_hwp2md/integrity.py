# SPDX-License-Identifier: Apache-2.0
"""HWPX·HML XML 무결성 확인(docs/tools/hwp2md.md §5.2 ⑤) — 형식 판정이 아니라 원천이 잘 짜였는지. 확인 대상은 format 필드로만.

rhwp 는 구역 XML 이 깨진 HWPX 에서 끝 코드 0 으로 부분 출력을 내고 끝 문장을 버림(test-engineer 실측) → 깨진 부분 이름을 적고
flag partial_result(엔진 결과는 그대로). 그 용기로 열리지 않으면 skipped(실제 용기를 알아내지 않음), 그 밖 형식은 not_applicable.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from .ooxml import MAX_MEMBER_BYTES

#: zip 멤버를 읽을 때 원천 바이트가 만드는 예외 — 그 문서의 표시로(실행 전체를 세우지 않음)
SOURCE_READ_ERRORS = (
    zipfile.BadZipFile,
    OSError,
    EOFError,
    RuntimeError,
    NotImplementedError,
    zlib.error,
    ValueError,
)
_SECTION = re.compile(r"^Contents/section\d+\.xml$")


def _well_formed(data: bytes) -> bool:
    try:
        p = ET.XMLPullParser()
        p.feed(data)
        p.close()
        return True
    except ET.ParseError:
        return False


def check(path: str, fmt: str) -> tuple[str, list[str]]:
    """(integrity_check 값, 깨진 부분 이름 목록)."""
    if fmt == "hwpx":
        try:
            z = zipfile.ZipFile(path)
        except SOURCE_READ_ERRORS:
            return "skipped", []
        with z:
            bad = []
            names = sorted(n for n in z.namelist() if _SECTION.match(n))
            if not names:
                return "skipped", []
            for n in names:
                info = z.getinfo(n)
                if info.file_size > MAX_MEMBER_BYTES:
                    bad.append(n)
                    continue
                try:
                    data = z.read(n)
                except SOURCE_READ_ERRORS:  # 멤버 암호화(RuntimeError)·지원 안 되는 압축(NotImplementedError) 등 = 그 부분이 깨짐(H56 ①)
                    bad.append(n)
                    continue
                if not _well_formed(data):
                    bad.append(n)
            return "checked", bad
    if (
        fmt == "hml"
    ):  # format 필드가 hml 이면 문서 XML 로 읽어 봄 — 바이트를 보고 확인 여부를 정하지 않음(D2-0065, 감사 H54)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            return "skipped", []
        return "checked", [] if _well_formed(data) else ["document"]
    return "not_applicable", []
