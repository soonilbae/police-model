# SPDX-License-Identifier: Apache-2.0
"""바이트 확인 — PDF 를 열기 전에 바이트만 본다(docs/tools/pdf2md.md §3.1, §2.2.1 ※ 순서 ①).

v1 조사 `scripts/research/2026-10-23_v1_pdf_conversion/pdf2md_postcheck_rules.py` 의 `precheck_bytes` 를 이식하되 두 곳을
고쳤다: ① /Encrypt 처리기 이름을 앞뒤 바이트의 모든 `/Filter` 이름에서 고르지 않고 **/Encrypt 가 가리키는 객체의 사전**에서
읽는다(스트림 필터 이름과 섞이지 않게) ② 쪽 트리 `/Count 0` 표지를 함께 낸다(열지 못한 0쪽 문서를 오류 코드가 아니라
바이트로 가르기 위해 — pdfium 은 0쪽 문서를 「성공」 코드로 실패시키고 앞 파일의 오류 코드를 남김).
"""

from __future__ import annotations

import mmap
import re
from pathlib import Path

from .model import ByteVerdict

HEAD_WINDOW = 1024  # `%PDF-` 를 찾는 앞머리 폭(읽기 프로그램이 앞쪽 잡바이트를 허용하는 관행 폭)
APPLEDOUBLE = b"\x00\x05\x16\x07"

_ENC_REF = re.compile(rb"/Encrypt\s*(\d+)\s+(\d+)\s+R")
_ENC_INLINE = re.compile(rb"/Encrypt\s*<<")
_FILTER = re.compile(rb"/Filter\s*/([^\s/<>\[\]()%{}]+)")
_COUNT = re.compile(rb"/Count\s+(-?\d+)(?![0-9.])")
_NAME_ESC = re.compile(rb"#([0-9A-Fa-f]{2})")


def _name(raw: bytes) -> str:
    """PDF 이름의 #xx 이스케이프를 풀어 latin-1 글자로."""
    return _NAME_ESC.sub(lambda m: bytes([int(m.group(1), 16)]), raw).decode("latin-1")


def _dict_at(buf: mmap.mmap | bytes, start: int, limit: int = 65536) -> bytes:
    """start 에서 시작하는 `<< … >>` 사전 하나(중첩 고려)를 돌려줌. 못 닫으면 limit 까지."""
    i = buf.find(b"<<", start, start + limit)
    if i < 0:
        return b""
    depth, j, end = 0, i, min(len(buf), i + limit)
    while j < end - 1:
        two = buf[j : j + 2]
        if two == b"<<":
            depth += 1
            j += 2
            continue
        if two == b">>":
            depth -= 1
            j += 2
            if depth == 0:
                return bytes(buf[i:j])
            continue
        j += 1
    return bytes(buf[i:end])


def encrypt_filter(buf: mmap.mmap | bytes) -> str | None:
    """마지막 /Encrypt 가 가리키는 사전의 /Filter 이름. /Encrypt 가 없으면 None, 사전을 못 찾으면 "?"."""
    pos = buf.rfind(b"/Encrypt")
    if pos < 0:
        return None
    window = bytes(buf[pos : pos + 64])
    m = _ENC_REF.match(window)
    if m:
        num, gen = m.group(1), m.group(2)
        obj = re.compile(rb"(?<![0-9])" + num + rb"\s+" + gen + rb"\s+obj\b")
        # 같은 객체가 증분 갱신으로 여러 번 있으면 마지막 정의가 산다
        hits = list(obj.finditer(buf))
        if not hits:
            return "?"
        d = _dict_at(buf, hits[-1].end())
    elif _ENC_INLINE.match(window):
        d = _dict_at(buf, pos)
    else:
        return "?"
    f = _FILTER.search(d)
    return _name(f.group(1)) if f else "?"


_TYPE_PAGES = re.compile(rb"/Type\s*/Pages(?![A-Za-z])")


def _pages_count_zero(buf: mmap.mmap | bytes) -> bool:
    """쪽 트리의 쪽 수가 0 이하인가(계약 판 1.3 D2-0183 ③ — `/Count 0` 또는 음수). 개요(/Outlines)의 /Count 와 가르려고
    앞뒤 512바이트에 `/Type /Pages` 가 함께 있는 /Count 만 모아, 그 최댓값(뿌리 쪽 트리)이 0 이하일 때 참."""
    counts = []
    for m in _COUNT.finditer(buf):
        win = bytes(buf[max(0, m.start() - 512) : m.end() + 512])
        if _TYPE_PAGES.search(win):
            counts.append(int(m.group(1)))
    return bool(counts) and max(counts) <= 0


def precheck_bytes(path: str | Path) -> ByteVerdict:
    """열기 전 판정. 파일을 읽지 못하면(권한·입출력 오류) 실행을 세우지 않고 그 파일의 open_failed 로(감사 PD44)."""
    try:
        return _precheck_bytes(path)
    except OSError as e:
        try:
            size = Path(path).stat().st_size
        except OSError:
            size = 0
        return ByteVerdict(
            size=size,
            failure_code="open_failed",
            detail=f"파일을 읽지 못함: {type(e).__name__}",
            encrypt_filter=None,
            count_zero=False,
        )


def _precheck_bytes(path: str | Path) -> ByteVerdict:
    """열기 전 판정(계약 §3.1). 실패 코드: empty_file · not_pdf(+ 읽기 실패 open_failed — precheck_bytes). /Encrypt 처리기 이름(encrypt_filter)은 **표지로만** 내고
    DRM·암호 판정은 열기(`textlayer.open_document`)가 한다 — 원천 기준선(2026-10-23)에서 바이트 /Encrypt 는 57편 중 38편이
    거짓이었다(열면 보안 처리기 없음). 그래서 호출자는 이 결과만으로 멈추지 말고 반드시 open_document 를 거친다."""
    p = Path(path)
    size = p.stat().st_size
    if size == 0:
        return ByteVerdict(
            size=0, failure_code="empty_file", detail=None, encrypt_filter=None, count_zero=False
        )
    with p.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as buf:
        head = bytes(buf[:HEAD_WINDOW])
        if b"%PDF-" not in head:
            if head[:4] == APPLEDOUBLE:
                kind = "appledouble"
            elif head.lstrip()[:1] == b"<":
                kind = "html"
            else:
                kind = "magic"
            return ByteVerdict(
                size=size,
                failure_code="not_pdf",
                detail=kind,
                encrypt_filter=None,
                count_zero=False,
            )
        flt = encrypt_filter(buf)
        count_zero = _pages_count_zero(buf)
    return ByteVerdict(
        size=size,
        failure_code=None,
        detail=(f"/Encrypt /Filter /{flt}" if flt else None),
        encrypt_filter=flt,
        count_zero=count_zero,
    )
