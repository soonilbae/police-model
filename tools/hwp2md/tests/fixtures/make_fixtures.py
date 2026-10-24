# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, T201 — 한글 문자열은 의도, print 는 CLI 안내
"""hwp2md 순수 합성 fixture 생성기(test-engineer, 계약 전 초안 2026-10-23).

실제 원천 문장을 한 줄도 담지 않는다 — 문장·이름·번호는 모두 지어냈다(문서 번호 99xx). 원천 파일의 **모양**(zip 멤버 이름,
OWPML·HWPML·OOXML 요소 이름)만 따랐다. 결정적이다: 같은 실행 두 번이면 바이트가 같다(zip 시각 1980-01-01 고정, 무압축
STORED — zlib 판본에 따라 deflate 바이트가 달라질 수 있어 쓰지 않는다, 권한 0644/0755 고정, 멤버 순서 고정).

    python3 -I make_fixtures.py --out <디렉터리>         # 만든다(있던 내용은 지우지 않고 덮어씀)
    python3 -I make_fixtures.py --check <디렉터리>       # 그 디렉터리가 지금 생성기 출력과 바이트까지 같은지(다르면 끝 코드 1)
    python3 -I make_fixtures.py --out <디렉터리> --rhwp <rhwp 경로>   # hwp/(엔진이 변환한 HWP 5.0)까지

산출(전부 ASCII 이름 — 저장소 구조 검사 `non-ascii-name`. 한글·NFD 파일 이름 변형은 시험이 임시 디렉터리에서 만든다):
  hwpx/   basic(문단·표 병합·각주·머리말/꼬리말·그림·미리보기 미끼) · empty · image_only · multi_section · nfd_ctrl · tag_text · two_page_table
  docx/   basic(문단·제목·표 병합·각주·머리말/꼬리말) · empty
  xlsx/   two_sheets(시트 둘·병합 칸·공유 문자열·수식 캐시 값)
  hml/    basic(문단·표 병합·각주)
  broken/ truncated.hwpx · zero.hwp · not_hwp.hwp · fake_ole.hwp · missing_section.hwpx · bad_xml.hwpx · hwpx_named.hwp
  engine/ fake-rhwp(가짜 엔진 — 시간 초과·충돌·빈 결과·제어문자 등 흉내. 원본은 fake_rhwp.py)
  EXPECT.json   손으로 적은 기대 사실(구현을 보지 않고 입력에서 도출 — 계약이 서면 검사 이름에 맞춘다)
  SHA256SUMS    위 파일들의 해시(정렬)

HWP(OLE 이진 HWP 5.0)는 손으로 짓지 않는다(압축 레코드 스트림·DocInfo 비용이 크다). 대신 `--rhwp <엔진>` 을 주면
위 합성 HWPX 를 `rhwp convert` 로 HWP 5.0 으로 바꿔 hwp/ 에 둔다(엔진 sha256 을 hwp/SOURCE.json 에 적음). 이것은 **엔진이
스스로 쓴 HWP** 라 한컴이 만든 HWP 를 읽는 능력의 증거는 아니다 — 경로(OLE 판정·HWP 경로·표 격자)만 시험한다. hwp/ 는
SHA256SUMS·EXPECT.json 밖에 따로 두어, 엔진 없는 기계(CI)에서도 나머지 --check 가 그대로 돈다.
실제 원천 첨부는 복사하지 않는다(권리 문제) — 선택지는 work/team/hwp2md/test-plan.md.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ZIP_TIME = (1980, 1, 1, 0, 0, 0)

# ── 지어낸 문장(모두 시험용) ─────────────────────────────────────────────────────────────────────────────────

TITLE = "가상 운영 지침 제9901호"
P1 = "제1조(목적) 이 지침은 시험용으로 지어낸 문장이다."
FOOTNOTE = "각주 본문 가상 출처 표기"
P1_AFTER = "각주 뒤에 이어지는 문장."
P2 = "제2조(그림) 아래는 그림 자리이다."
P3 = "제3조(끝) 마지막 문단 ABC 123."
HEADER = "머리말 가상 문구"
FOOTER = "꼬리말 가상 문구"
DECOY = "미리보기에만있는미끼문구"  # Preview/PrvText.txt 에만 있다 — 출력에 나오면 본문 대신 미리보기를 읽은 것
PIC_ALT = "그림 설명 가상 문구"

# 표 3행 3열: (행, 열, 행 병합, 열 병합, 글자). (0,0) 가로 둘 병합, (1,0) 세로 둘 병합.
TABLE = [
    (0, 0, 1, 2, "병합 머리칸"),
    (0, 2, 1, 1, "셋째 열"),
    (1, 0, 2, 1, "세로 병합"),
    (1, 1, 1, 1, "가운데 일"),
    (1, 2, 1, 1, "끝 일"),
    (2, 1, 1, 1, "가운데 이"),
    (2, 2, 1, 1, "끝 이"),
]

# 표 밖 원천 글자에 표·주석 꼴과 /DATA/ 경로(D2-0187 ②: 표 밖 `<table` → `&lt;table`, `<!--` → `&lt;!--`, 본문의 /DATA/ 는 원천 사실)
TAG_TEXT = "원천 글자 <table> 표 아님 <!-- 주석 아님 --> 경로 /DATA/원천/주소 끝 가나다라마바사아자차카타파하"

SEC0 = "첫 구역 문단 가나"
SEC1 = "둘째 구역 문단 다라"

# NFD·제어문자 입력: 「한글 정규화 시험」 을 NFD 로 풀고, C1 제어문자(U+0085·U+009F)·폭 없는 공백(U+200B)·
# 문장 안 BOM(U+FEFF)을 섞는다. (XML 1.0 은 U+0000~U+001F 중 탭·줄바꿈 말고는 담을 수 없어 C0 는 넣지 못한다 —
# C0 제어문자 출력 검사는 가짜 엔진 ctrl 모드로 한다.)
NFC_TEXT = "한글 정규화 시험"
NFD_PARA = unicodedata.normalize("NFD", NFC_TEXT) + " 끝"
CTRL_PARA = "제어\u0085문자\u009f섞임​폭없음﻿끝"

DOCX_H1 = "가상 서식 제목"
DOCX_P1 = "첫 문단은 지어낸 문장이다."
DOCX_FN = "가상 각주 하나"
DOCX_P2 = "둘째 문단 XYZ 789."
DOCX_HEADER = "가상 머리말 워드"
DOCX_FOOTER = "가상 꼬리말 워드"

XLSX_SHEETS = ["첫시트", "둘째시트"]

HML_P1 = "가상 한글 문서 문단 하나"
HML_FN = "가상 한글 문서 각주"
HML_P2 = "가상 한글 문서 문단 둘"


# ── 결정적 zip ───────────────────────────────────────────────────────────────────────────────────────────────


def zip_bytes(members: list[tuple[str, bytes]]) -> bytes:
    """멤버 순서 그대로, 시각·권한·무압축 고정. 같은 입력이면 같은 바이트."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for name, data in members:
            zi = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            zi.compress_type = zipfile.ZIP_STORED
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            zf.writestr(zi, data)
    return buf.getvalue()


def x(s: str) -> str:
    return escape(s, {'"': "&quot;"})


XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'

# ── HWPX(OWPML) ─────────────────────────────────────────────────────────────────────────────────────────────

NS = (
    'xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
    'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
    'xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" '
    'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
    'xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" '
    'xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" '
    'xmlns:hhs="http://www.hancom.co.kr/hwpml/2011/history" '
    'xmlns:hm="http://www.hancom.co.kr/hwpml/2011/master-page" '
    'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:opf="http://www.idpf.org/2007/opf/" '
    'xmlns:ooxmlchart="http://www.hancom.co.kr/hwpml/2016/ooxmlchart" '
    'xmlns:hwpunitchar="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar" '
    'xmlns:epub="http://www.idpf.org/2007/ops" '
    'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"'
)

LANGS = ["HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER"]


def _hwpx_header(sec_cnt: int) -> str:
    fonts = "".join(
        f'<hh:fontface lang="{lg}" fontCnt="1"><hh:font id="0" face="가상바탕" type="TTF" isEmbedded="0">'
        '<hh:typeInfo familyType="FCAT_MYUNGJO" weight="6" proportion="0" contrast="0" strokeVariation="1" '
        'armStyle="1" letterform="1" midline="1" xHeight="1"/></hh:font></hh:fontface>'
        for lg in LANGS
    )

    def border(i: int, kind: str) -> str:
        sides = "".join(
            f'<hh:{s}Border type="{kind}" width="0.12 mm" color="#000000"/>'
            for s in ("left", "right", "top", "bottom")
        )
        return (
            f'<hh:borderFill id="{i}" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0">'
            '<hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/>'
            f'{sides}<hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/></hh:borderFill>'
        )

    seven = (
        'hangul="{v}" latin="{v}" hanja="{v}" japanese="{v}" other="{v}" symbol="{v}" user="{v}"'
    )
    char_pr = (
        '<hh:charPr id="0" height="1000" textColor="#000000" shadeColor="none" useFontSpace="0" useKerning="0" '
        'symMark="NONE" borderFillIDRef="1">'
        f"<hh:fontRef {seven.format(v=0)}/><hh:ratio {seven.format(v=100)}/><hh:spacing {seven.format(v=0)}/>"
        f"<hh:relSz {seven.format(v=100)}/><hh:offset {seven.format(v=0)}/>"
        '<hh:underline type="NONE" shape="SOLID" color="#000000"/><hh:strikeout shape="NONE" color="#000000"/>'
        '<hh:outline type="NONE"/><hh:shadow type="NONE" color="#B2B2B2" offsetX="10" offsetY="10"/></hh:charPr>'
    )
    para_pr = (
        '<hh:paraPr id="0" tabPrIDRef="0" condense="0" fontLineHeight="0" snapToGrid="1" suppressLineNumbers="0" '
        'checked="0"><hh:align horizontal="JUSTIFY" vertical="BASELINE"/>'
        '<hh:heading type="NONE" idRef="0" level="0"/>'
        '<hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="KEEP_WORD" widowOrphan="0" keepWithNext="0" '
        'keepLines="0" pageBreakBefore="0" lineWrap="BREAK"/>'
        '<hh:autoSpacing eAsianEng="0" eAsianNum="0"/>'
        '<hh:margin><hc:intent value="0" unit="HWPUNIT"/><hc:left value="0" unit="HWPUNIT"/>'
        '<hc:right value="0" unit="HWPUNIT"/><hc:prev value="0" unit="HWPUNIT"/><hc:next value="0" unit="HWPUNIT"/>'
        '</hh:margin><hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/>'
        '<hh:border borderFillIDRef="1" offsetLeft="0" offsetRight="0" offsetTop="0" offsetBottom="0" connect="0" '
        'ignoreMargin="0"/></hh:paraPr>'
    )
    return (
        f'{XML_DECL}<hh:head {NS} version="1.4" secCnt="{sec_cnt}">'
        '<hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/>'
        f'<hh:refList><hh:fontfaces itemCnt="7">{fonts}</hh:fontfaces>'
        f'<hh:borderFills itemCnt="2">{border(1, "NONE")}{border(2, "SOLID")}</hh:borderFills>'
        f'<hh:charProperties itemCnt="1">{char_pr}</hh:charProperties>'
        '<hh:tabProperties itemCnt="1"><hh:tabPr id="0" autoTabLeft="0" autoTabRight="0"/></hh:tabProperties>'
        f'<hh:paraProperties itemCnt="1">{para_pr}</hh:paraProperties>'
        '<hh:styles itemCnt="1"><hh:style id="0" type="PARA" name="바탕글" engName="Normal" paraPrIDRef="0" '
        'charPrIDRef="0" nextStyleIDRef="0" langID="1042" lockForm="0"/></hh:styles>'
        "</hh:refList>"
        '<hh:compatibleDocument targetProgram="HWP201X"><hh:layoutCompatibility/></hh:compatibleDocument>'
        '<hh:docOption><hh:linkinfo path="" pageInherit="0" footnoteInherit="0"/></hh:docOption>'
        '<hh:trackchageConfig flags="56"/></hh:head>'
    )


SEC_PR = (
    '<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="1134" tabStop="8000" tabStopVal="4000" '
    'tabStopUnit="HWPUNIT" outlineShapeIDRef="0" memoShapeIDRef="0" textVerticalWidthHead="0" masterPageCnt="0">'
    '<hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/>'
    '<hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
    '<hp:visibility hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0" border="SHOW_ALL" '
    'fill="SHOW_ALL" hideFirstPageNum="0" hideFirstEmptyLine="0" showLineNumber="0"/>'
    '<hp:lineNumberShape restartType="0" countBy="0" distance="0" startNumber="0"/>'
    '<hp:pagePr landscape="WIDELY" width="59528" height="84189" gutterType="LEFT_ONLY">'
    '<hp:margin header="4252" footer="4252" gutter="0" left="8504" right="8504" top="5668" bottom="4252"/>'
    "</hp:pagePr>"
    '<hp:footNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
    '<hp:noteLine length="-1" type="SOLID" width="0.12 mm" color="#000000"/>'
    '<hp:noteSpacing betweenNotes="283" belowLine="567" aboveLine="850"/>'
    '<hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="EACH_COLUMN" beneathText="0"/>'
    "</hp:footNotePr>"
    '<hp:endNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
    '<hp:noteLine length="14692344" type="SOLID" width="0.12 mm" color="#000000"/>'
    '<hp:noteSpacing betweenNotes="0" belowLine="567" aboveLine="850"/>'
    '<hp:numbering type="CONTINUOUS" newNum="1"/><hp:placement place="END_OF_DOCUMENT" beneathText="0"/>'
    "</hp:endNotePr>"
    '<hp:pageBorderFill type="BOTH" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" '
    'fillArea="PAPER"><hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
    "</hp:secPr>"
    '<hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/></hp:ctrl>'
)

SUBLIST = (
    '<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="{va}" linkListIDRef="0" '
    'linkListNextIDRef="0" textWidth="{w}" textHeight="{h}" hasTextRef="0" hasNumRef="0">{body}</hp:subList>'
)


class _Ids:
    def __init__(self) -> None:
        self.n = 0

    def next(self) -> int:
        self.n += 1
        return self.n


def _p(inner: str, pid: int = 0) -> str:
    return f'<hp:p id="{pid}" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">{inner}</hp:p>'


def _run(inner: str) -> str:
    return f'<hp:run charPrIDRef="0">{inner}</hp:run>'


def _t(s: str) -> str:
    return f"<hp:t>{x(s)}</hp:t>"


def _hwpx_table(ids: _Ids) -> str:
    cw, rh = 14000, 1800
    rows: dict[int, list[tuple[int, int, int, int, str]]] = {}
    for cell in TABLE:
        rows.setdefault(cell[0], []).append(cell)
    trs = []
    for r in sorted(rows):
        tcs = []
        for _r, c, rs, cs, text in rows[r]:
            body = _p(_run(_t(text)))
            tcs.append(
                '<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="2">'
                + SUBLIST.format(va="CENTER", w=0, h=0, body=body)
                + f'<hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="{cs}" rowSpan="{rs}"/>'
                f'<hp:cellSz width="{cw * cs}" height="{rh * rs}"/>'
                '<hp:cellMargin left="510" right="510" top="141" bottom="141"/></hp:tc>'
            )
        trs.append("<hp:tr>" + "".join(tcs) + "</hp:tr>")
    return (
        f'<hp:tbl id="{ids.next()}" zOrder="0" numberingType="TABLE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
        'lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="1" rowCnt="3" colCnt="3" cellSpacing="0" '
        'borderFillIDRef="2" noAdjust="0">'
        f'<hp:sz width="{cw * 3}" widthRelTo="ABSOLUTE" height="{rh * 3}" heightRelTo="ABSOLUTE" protect="0"/>'
        '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
        'vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        '<hp:outMargin left="141" right="141" top="141" bottom="141"/>'
        '<hp:inMargin left="510" right="510" top="141" bottom="141"/>' + "".join(trs) + "</hp:tbl>"
    )


def _hwpx_pic(ids: _Ids) -> str:
    w, h = 2834, 2834
    return (
        f'<hp:pic id="{ids.next()}" zOrder="1" numberingType="PICTURE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
        'lock="0" dropcapstyle="None" href="" groupLevel="0" instid="1" reverse="0">'
        '<hp:offset x="0" y="0"/>'
        f'<hp:orgSz width="{w}" height="{h}"/><hp:curSz width="{w}" height="{h}"/>'
        '<hp:flip horizontal="0" vertical="0"/>'
        f'<hp:rotationInfo angle="0" centerX="{w // 2}" centerY="{h // 2}" rotateimage="1"/>'
        '<hp:renderingInfo><hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>'
        '<hc:scaMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>'
        '<hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/></hp:renderingInfo>'
        f'<hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="{w}" y="0"/><hc:pt2 x="{w}" y="{h}"/><hc:pt3 x="0" y="{h}"/>'
        f'</hp:imgRect><hp:imgClip left="0" right="{w}" top="0" bottom="{h}"/>'
        '<hp:inMargin left="0" right="0" top="0" bottom="0"/>'
        f'<hp:imgDim dimwidth="{w}" dimheight="{h}"/>'
        '<hc:img binaryItemIDRef="image1" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/><hp:effects/>'
        f'<hp:sz width="{w}" widthRelTo="ABSOLUTE" height="{h}" heightRelTo="ABSOLUTE" protect="0"/>'
        '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
        'vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        '<hp:outMargin left="0" right="0" top="0" bottom="0"/>'
        f"<hp:shapeComment>{x(PIC_ALT)}</hp:shapeComment></hp:pic>"
    )


def _hf(kind: str, text: str, ids: _Ids) -> str:
    va = "TOP" if kind == "header" else "BOTTOM"
    body = _p(_run(_t(text)))
    return (
        f'<hp:ctrl><hp:{kind} id="{ids.next()}" applyPageType="BOTH">'
        + SUBLIST.format(va=va, w=42520, h=4252, body=body)
        + f"</hp:{kind}></hp:ctrl>"
    )


def _footnote(text: str, num: int, ids: _Ids) -> str:
    body = _p(
        _run(
            f'<hp:ctrl><hp:autoNum num="{num}" numType="FOOTNOTE"><hp:autoNumFormat type="DIGIT" userChar="" '
            'prefixChar="" suffixChar=")" supscript="0"/></hp:autoNum></hp:ctrl>' + _t(" " + text)
        )
    )
    return (
        f'<hp:ctrl><hp:footNote number="{num}" suffixChar="41" instId="{ids.next()}">'
        + SUBLIST.format(va="TOP", w=0, h=0, body=body)
        + "</hp:footNote></hp:ctrl>"
    )


def _section(paras: list[str]) -> str:
    return f"{XML_DECL}<hs:sec {NS}>" + "".join(paras) + "</hs:sec>"


def _content_hpf(n_sections: int, title: str, with_image: bool) -> str:
    items = ['<opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>']
    if with_image:
        items.append(
            '<opf:item id="image1" href="BinData/image1.bmp" media-type="image/bmp" isEmbeded="1"/>'
        )
    items += [
        f'<opf:item id="section{i}" href="Contents/section{i}.xml" media-type="application/xml"/>'
        for i in range(n_sections)
    ]
    items.append('<opf:item id="settings" href="settings.xml" media-type="application/xml"/>')
    spine = '<opf:itemref idref="header" linear="yes"/>' + "".join(
        f'<opf:itemref idref="section{i}" linear="yes"/>' for i in range(n_sections)
    )
    return (
        f'{XML_DECL}<opf:package {NS} version="" unique-identifier="" id="">'
        f"<opf:metadata><opf:title>{x(title)}</opf:title><opf:language>ko</opf:language>"
        '<opf:meta name="creator" content="text">test-engineer synthetic</opf:meta></opf:metadata>'
        f"<opf:manifest>{''.join(items)}</opf:manifest><opf:spine>{spine}</opf:spine></opf:package>"
    )


def _bmp_1x1() -> bytes:
    """1×1 24비트 BMP(흰 점) — 58바이트, 결정적."""
    pixel = b"\xff\xff\xff\x00"  # BGR + 4바이트 줄 맞춤
    header_size = 14 + 40
    file_size = header_size + len(pixel)
    return (
        b"BM"
        + struct.pack("<IHHI", file_size, 0, 0, header_size)
        + struct.pack("<IiiHHIIiiII", 40, 1, 1, 1, 24, 0, len(pixel), 2835, 2835, 0, 0)
        + pixel
    )


def hwpx(
    sections: list[list[str]],
    title: str,
    preview: str,
    image: bool = False,
    order: list[str] | None = None,
) -> bytes:
    """sections = 구역별 문단 XML 목록. order 를 주면 zip 멤버 순서를 그 이름 순으로(구역 순서 미끼용)."""
    members: dict[str, bytes] = {
        "mimetype": b"application/hwp+zip",
        "version.xml": (
            f'{XML_DECL}<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" '
            'tagetApplication="WORDPROCESSOR" major="5" minor="1" micro="0" buildNumber="1" os="1" xmlVersion="1.4" '
            'application="Hancom Office Hangul" appVersion="11, 0, 0, 0 WIN32LEWindows_10"/>'
        ).encode(),
        "Contents/header.xml": _hwpx_header(len(sections)).encode(),
    }
    if image:
        members["BinData/image1.bmp"] = _bmp_1x1()
    for i, paras in enumerate(sections):
        members[f"Contents/section{i}.xml"] = _section(paras).encode()
    members["Preview/PrvText.txt"] = preview.encode("utf-8")
    members["settings.xml"] = (
        f'{XML_DECL}<ha:HWPApplicationSetting xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
        'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0">'
        '<ha:CaretPosition listIDRef="0" paraIDRef="0" pos="0"/></ha:HWPApplicationSetting>'
    ).encode()
    members["Contents/content.hpf"] = _content_hpf(len(sections), title, image).encode()
    members["META-INF/container.xml"] = (
        f'{XML_DECL}<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container" '
        'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf"><ocf:rootfiles>'
        '<ocf:rootfile full-path="Contents/content.hpf" media-type="application/hwpml-package+xml"/>'
        '<ocf:rootfile full-path="Preview/PrvText.txt" media-type="text/plain"/>'
        "</ocf:rootfiles></ocf:container>"
    ).encode()
    members["META-INF/manifest.xml"] = (
        f'{XML_DECL}<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>'
    ).encode()
    names = list(members)
    if order:
        names = ["mimetype"] + [n for n in order if n in members and n != "mimetype"]
        names += [n for n in members if n not in names]
    return zip_bytes([(n, members[n]) for n in names])


def hwpx_basic() -> bytes:
    ids = _Ids()
    first = _p(
        _run(SEC_PR)
        + _run(_hf("header", HEADER, ids) + _hf("footer", FOOTER, ids))
        + _run(_t(TITLE))
    )
    paras = [
        first,
        _p(_run(_t(P1) + _footnote(FOOTNOTE, 1, ids) + _t(" " + P1_AFTER))),
        _p(_run(_hwpx_table(ids))),
        _p(_run(_t(P2))),
        _p(_run(_hwpx_pic(ids))),
        _p(_run(_t(P3))),
    ]
    return hwpx([paras], TITLE, preview=f"{TITLE}\r\n{DECOY}\r\n", image=True)


def hwpx_empty() -> bytes:
    return hwpx([[_p(_run(SEC_PR))]], "", preview="")


def hwpx_image_only() -> bytes:
    """글자 없이 그림 하나 — 스캔 첨부 같은 「거의 빈 결과」 후보."""
    ids = _Ids()
    return hwpx([[_p(_run(SEC_PR)), _p(_run(_hwpx_pic(ids)))]], "", preview="", image=True)


def hwpx_multi_section() -> bytes:
    s0 = [_p(_run(SEC_PR) + _run(_t(SEC0)))]
    s1 = [_p(_run(SEC_PR) + _run(_t(SEC1)))]
    # zip 멤버 순서는 section1 이 먼저 — 순서는 content.hpf spine(section0 → section1)을 따라야 한다
    order = ["version.xml", "Contents/header.xml", "Contents/section1.xml", "Contents/section0.xml"]
    return hwpx([s0, s1], "multi", preview=f"{SEC0}\r\n", order=order)


def hwpx_tag_text() -> bytes:
    return hwpx([[_p(_run(SEC_PR) + _run(_t(TAG_TEXT)))]], "tag", preview="")


def hwpx_two_page_table() -> bytes:
    """두 구역(= 두 쪽): 첫 쪽에 문단 + 병합 표, 둘째 쪽에 문단 — 쪽 배치·표 격자를 가짜 엔진이 비틀 때 쓰는 바탕."""
    ids = _Ids()
    s0 = [_p(_run(SEC_PR) + _run(_t(SEC0))), _p(_run(_hwpx_table(ids)))]
    s1 = [_p(_run(SEC_PR) + _run(_t(SEC1)))]
    return hwpx([s0, s1], "twopage", preview="")


def hwpx_nfd_ctrl() -> bytes:
    paras = [_p(_run(SEC_PR) + _run(_t(NFD_PARA))), _p(_run(_t(CTRL_PARA)))]
    return hwpx([paras], "nfd", preview="")


# ── DOCX(OOXML WordprocessingML) ────────────────────────────────────────────────────────────────────────────

W_NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
OD_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _wp(text: str, style: str | None = None, extra_runs: str = "") -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    run = f'<w:r><w:t xml:space="preserve">{x(text)}</w:t></w:r>' if text else ""
    return f"<w:p>{ppr}{run}{extra_runs}</w:p>"


def _docx_table() -> str:
    # 같은 3×3 격자. 가로 병합 = gridSpan, 세로 병합 = vMerge restart/continue
    def tc(text: str, span: int = 1, vmerge: str | None = None) -> str:
        pr = ""
        if span > 1:
            pr += f'<w:gridSpan w:val="{span}"/>'
        if vmerge == "restart":
            pr += '<w:vMerge w:val="restart"/>'
        elif vmerge == "continue":
            pr += "<w:vMerge/>"
        tcpr = f'<w:tcPr><w:tcW w:w="{2000 * span}" w:type="dxa"/>{pr}</w:tcPr>'
        return f"<w:tc>{tcpr}{_wp(text)}</w:tc>"

    t = {(r, c): (rs, cs, s) for r, c, rs, cs, s in TABLE}
    rows = [
        tc(t[(0, 0)][2], span=2) + tc(t[(0, 2)][2]),
        tc(t[(1, 0)][2], vmerge="restart") + tc(t[(1, 1)][2]) + tc(t[(1, 2)][2]),
        tc("", vmerge="continue") + tc(t[(2, 1)][2]) + tc(t[(2, 2)][2]),
    ]
    grid = "".join('<w:gridCol w:w="2000"/>' for _ in range(3))
    return (
        '<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="6000" w:type="dxa"/></w:tblPr>'
        f"<w:tblGrid>{grid}</w:tblGrid>" + "".join(f"<w:tr>{r}</w:tr>" for r in rows) + "</w:tbl>"
    )


def _docx(body: str, footnotes: list[str], header: str | None, footer: str | None) -> bytes:
    ct = [
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>',
    ]
    rels = [f'<Relationship Id="rId1" Type="{OD_REL}/styles" Target="styles.xml"/>']
    parts: list[tuple[str, bytes]] = []
    sect_refs = ""
    if footnotes:
        ct.append(
            '<Override PartName="/word/footnotes.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
        )
        rels.append(f'<Relationship Id="rId2" Type="{OD_REL}/footnotes" Target="footnotes.xml"/>')
        fns = (
            '<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p>'
            "</w:footnote>"
        )
        for i, fn in enumerate(footnotes, start=1):
            fns += (
                f'<w:footnote w:id="{i}"><w:p><w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
                f'<w:footnoteRef/></w:r><w:r><w:t xml:space="preserve"> {x(fn)}</w:t></w:r></w:p></w:footnote>'
            )
        parts.append(
            ("word/footnotes.xml", f"{XML_DECL}<w:footnotes {W_NS}>{fns}</w:footnotes>".encode())
        )
    for rid, kind, text in (("rId3", "header", header), ("rId4", "footer", footer)):
        if text is None:
            continue
        tag = "hdr" if kind == "header" else "ftr"
        ct.append(
            f'<Override PartName="/word/{kind}1.xml" '
            f'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
        )
        rels.append(f'<Relationship Id="{rid}" Type="{OD_REL}/{kind}" Target="{kind}1.xml"/>')
        parts.append(
            (f"word/{kind}1.xml", f"{XML_DECL}<w:{tag} {W_NS}>{_wp(text)}</w:{tag}>".encode())
        )
        sect_refs += f'<w:{kind}Reference w:type="default" r:id="{rid}"/>'
    sect = f'<w:sectPr>{sect_refs}<w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
    styles = (
        f"{XML_DECL}<w:styles {W_NS}>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
        '<w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/></w:style>'
        "</w:styles>"
    )
    members = [
        (
            "[Content_Types].xml",
            (
                f'{XML_DECL}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                + "".join(ct)
                + "</Types>"
            ).encode(),
        ),
        (
            "_rels/.rels",
            (
                f'{XML_DECL}<Relationships xmlns="{REL_NS}"><Relationship Id="rId1" Type="{OD_REL}/officeDocument" '
                'Target="word/document.xml"/></Relationships>'
            ).encode(),
        ),
        (
            "word/document.xml",
            f"{XML_DECL}<w:document {W_NS}><w:body>{body}{sect}</w:body></w:document>".encode(),
        ),
        (
            "word/_rels/document.xml.rels",
            (
                f'{XML_DECL}<Relationships xmlns="{REL_NS}">' + "".join(rels) + "</Relationships>"
            ).encode(),
        ),
        ("word/styles.xml", styles.encode()),
        *parts,
    ]
    return zip_bytes(members)


def docx_basic() -> bytes:
    fn_ref = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>'
    body = (
        _wp(DOCX_H1, style="Heading1")
        + _wp(DOCX_P1, extra_runs=fn_ref)
        + _docx_table()
        + _wp(DOCX_P2)
    )
    return _docx(body, [DOCX_FN], DOCX_HEADER, DOCX_FOOTER)


def docx_empty() -> bytes:
    return _docx("<w:p/>", [], None, None)


# ── XLSX(SpreadsheetML) ─────────────────────────────────────────────────────────────────────────────────────

S_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'

# 공유 문자열 표(순서가 곧 인덱스)
XLSX_STRINGS = ["병합 머리", "항목", "수량", "가상 품목 갑", "가상 품목 을"]
# 첫시트: A1:B1 병합(값은 A1), 2행 머리, 3·4행 자료. 둘째시트: 인라인 문자열·수식(캐시 값 3)·빈 칸 건너뜀(C 열 없음)
XLSX_SHEET1 = [
    ("A1", "s", 0),
    ("C1", "n", 9901),
    ("A2", "s", 1),
    ("B2", "s", 2),
    ("A3", "s", 3),
    ("B3", "n", 12),
    ("A4", "s", 4),
    ("B4", "n", 7.5),
]
XLSX_SHEET2_INLINE = "둘째 시트 인라인 글"


def _sheet(cells_xml_rows: list[str], merges: list[str]) -> bytes:
    mc = ""
    if merges:
        mc = (
            f'<mergeCells count="{len(merges)}">'
            + "".join(f'<mergeCell ref="{m}"/>' for m in merges)
            + "</mergeCells>"
        )
    return (
        f'{XML_DECL}<worksheet {S_NS} xmlns:r="{OD_REL}"><sheetData>'
        + "".join(cells_xml_rows)
        + f"</sheetData>{mc}</worksheet>"
    ).encode()


def _num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(v)


def xlsx_two_sheets() -> bytes:
    rows: dict[int, list[str]] = {}
    for ref, typ, val in XLSX_SHEET1:
        r = int(ref[1:])
        if typ == "s":
            rows.setdefault(r, []).append(f'<c r="{ref}" t="s"><v>{val}</v></c>')
        else:
            rows.setdefault(r, []).append(f'<c r="{ref}"><v>{_num(val)}</v></c>')
    s1 = _sheet(
        [f'<row r="{r}">' + "".join(cs) + "</row>" for r, cs in sorted(rows.items())], ["A1:B1"]
    )
    s2 = _sheet(
        [
            f'<row r="1"><c r="A1" t="inlineStr"><is><t>{x(XLSX_SHEET2_INLINE)}</t></is></c></row>',
            '<row r="2"><c r="A2"><v>1</v></c><c r="B2"><v>2</v></c><c r="D2"><f>A2+B2</f><v>3</v></c></row>',
        ],
        [],
    )
    sst = (
        f'{XML_DECL}<sst {S_NS} count="{len(XLSX_STRINGS)}" uniqueCount="{len(XLSX_STRINGS)}">'
        + "".join(f"<si><t>{x(s)}</t></si>" for s in XLSX_STRINGS)
        + "</sst>"
    ).encode()
    sheets = "".join(
        f'<sheet name="{x(n)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, n in enumerate(XLSX_SHEETS, start=1)
    )
    wb = f'{XML_DECL}<workbook {S_NS} xmlns:r="{OD_REL}"><sheets>{sheets}</sheets></workbook>'.encode()
    wb_rels = (
        f'{XML_DECL}<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId1" Type="{OD_REL}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{OD_REL}/worksheet" Target="worksheets/sheet2.xml"/>'
        f'<Relationship Id="rId3" Type="{OD_REL}/sharedStrings" Target="sharedStrings.xml"/>'
        f'<Relationship Id="rId4" Type="{OD_REL}/styles" Target="styles.xml"/>'
        "</Relationships>"
    ).encode()
    styles = (
        f'{XML_DECL}<styleSheet {S_NS}><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/>'
        '</fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    ).encode()
    sml = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    ct = (
        f'{XML_DECL}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{sml}.sheet.main+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{sml}.worksheet+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet2.xml" ContentType="{sml}.worksheet+xml"/>'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{sml}.sharedStrings+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{sml}.styles+xml"/>'
        "</Types>"
    ).encode()
    root_rels = (
        f'{XML_DECL}<Relationships xmlns="{REL_NS}"><Relationship Id="rId1" Type="{OD_REL}/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    ).encode()
    return zip_bytes(
        [
            ("[Content_Types].xml", ct),
            ("_rels/.rels", root_rels),
            ("xl/workbook.xml", wb),
            ("xl/_rels/workbook.xml.rels", wb_rels),
            ("xl/worksheets/sheet1.xml", s1),
            ("xl/worksheets/sheet2.xml", s2),
            ("xl/sharedStrings.xml", sst),
            ("xl/styles.xml", styles),
        ]
    )


# ── HML(HWPML 2.91 XML) ─────────────────────────────────────────────────────────────────────────────────────


def hml_basic() -> bytes:
    seven = (
        'Hangul="{v}" Hanja="{v}" Japanese="{v}" Latin="{v}" Other="{v}" Symbol="{v}" User="{v}"'
    )
    fonts = "".join(
        f'<FONTFACE Count="1" Lang="{lg}"><FONT Id="0" Name="가상바탕" Type="ttf"/></FONTFACE>'
        for lg in ("Hangul", "Latin", "Hanja", "Japanese", "Other", "Symbol", "User")
    )

    def bf(i: int, kind: str) -> str:
        return (
            f'<BORDERFILL BackSlash="0" BreakCellSeparateLine="0" CenterLine="0" CounterBackSlash="0" '
            f'CounterSlash="0" CrookedSlash="0" Id="{i}" Shadow="false" Slash="0" ThreeD="false">'
            f'<LEFTBORDER Type="{kind}" Width="0.12mm"/><RIGHTBORDER Type="{kind}" Width="0.12mm"/>'
            f'<TOPBORDER Type="{kind}" Width="0.12mm"/><BOTTOMBORDER Type="{kind}" Width="0.12mm"/>'
            '<DIAGONAL Type="Solid" Width="0.1mm"/></BORDERFILL>'
        )

    head = (
        '<HEAD SecCnt="1"><DOCSUMMARY><TITLE>hml synthetic</TITLE></DOCSUMMARY>'
        '<DOCSETTING><BEGINNUMBER Endnote="1" Equation="1" Footnote="1" Page="1" Picture="1" Table="1"/>'
        '<CARETPOS List="0" Para="0" Pos="0"/></DOCSETTING><MAPPINGTABLE>'
        f"<FACENAMELIST>{fonts}</FACENAMELIST>"
        f'<BORDERFILLLIST Count="2">{bf(1, "None")}{bf(2, "Solid")}</BORDERFILLLIST>'
        '<CHARSHAPELIST Count="1"><CHARSHAPE BorderFillId="1" Height="1000" Id="0" ShadeColor="4294967295" '
        'SymMark="0" TextColor="0" UseFontSpace="false" UseKerning="false">'
        f"<FONTID {seven.format(v=0)}/><RATIO {seven.format(v=100)}/><CHARSPACING {seven.format(v=0)}/>"
        f"<RELSIZE {seven.format(v=100)}/><CHAROFFSET {seven.format(v=0)}/></CHARSHAPE></CHARSHAPELIST>"
        '<TABDEFLIST Count="1"><TABDEF AutoTabLeft="false" AutoTabRight="false" Id="0"/></TABDEFLIST>'
        '<PARASHAPELIST Count="1"><PARASHAPE Align="Justify" HeadingType="None" Id="0" Level="0" TabDef="0">'
        '<PARAMARGIN Indent="0" Left="0" LineSpacing="160" LineSpacingType="Percent" Next="0" Prev="0" Right="0"/>'
        '<PARABORDER BorderFill="1" Connect="false" IgnoreMargin="false"/></PARASHAPE></PARASHAPELIST>'
        '<STYLELIST Count="1"><STYLE CharShape="0" EngName="Normal" Id="0" LangId="1042" LockForm="0" '
        'Name="바탕글" NextStyle="0" ParaShape="0" Type="Para"/></STYLELIST>'
        "</MAPPINGTABLE></HEAD>"
    )
    secdef = (
        '<SECDEF CharGrid="0" FirstBorder="false" FirstFill="false" LineGrid="0" SpaceColumns="1134" TabStop="8000" '
        'TextDirection="0" TextVerticalWidthHead="0">'
        '<STARTNUMBER Equation="0" Figure="0" Page="0" PageStartsOn="Both" Table="0"/>'
        '<HIDE Border="false" EmptyLine="false" Fill="false" Footer="false" Header="false" MasterPage="false" '
        'PageNumPos="false"/>'
        '<PAGEDEF GutterType="LeftOnly" Height="84188" Landscape="0" Width="59528">'
        '<PAGEMARGIN Bottom="4252" Footer="4252" Gutter="0" Header="4252" Left="8504" Right="8504" Top="5668"/>'
        "</PAGEDEF></SECDEF>"
        '<COLDEF Count="1" Layout="Left" SameGap="0" SameSize="true" Type="Newspaper"/>'
    )

    def para(inner: str) -> str:
        return f'<P ColumnBreak="false" PageBreak="false" ParaShape="0" Style="0">{inner}</P>'

    def text(s: str) -> str:
        return f'<TEXT CharShape="0"><CHAR>{x(s)}</CHAR></TEXT>'

    def paralist(body: str, va: str = "Top") -> str:
        return (
            f'<PARALIST LineWrap="Break" LinkListID="0" LinkListIDNext="0" TextDirection="0" VertAlign="{va}">'
            f"{body}</PARALIST>"
        )

    rows: dict[int, list[str]] = {}
    for r, c, rs, cs, s in TABLE:
        rows.setdefault(r, []).append(
            f'<CELL BorderFill="2" ColAddr="{c}" ColSpan="{cs}" Dirty="false" Editable="false" HasMargin="false" '
            f'Header="false" Height="{1800 * rs}" Protect="false" RowAddr="{r}" RowSpan="{rs}" Width="{14000 * cs}">'
            '<CELLMARGIN Bottom="141" Left="510" Right="510" Top="141"/>'
            + paralist(para(text(s)), "Center")
            + "</CELL>"
        )
    table = (
        '<TABLE BorderFill="2" CellSpacing="0" ColCount="3" PageBreak="Cell" RepeatHeader="true" RowCount="3">'
        '<SHAPEOBJECT InstId="1" Lock="false" NumberingType="Table" ZOrder="0">'
        '<SIZE Height="5400" HeightRelTo="Absolute" Protect="false" Width="42000" WidthRelTo="Absolute"/>'
        '<POSITION AffectLSpacing="false" AllowOverlap="false" FlowWithText="true" HoldAnchorAndSO="false" '
        'HorzAlign="Left" HorzOffset="0" HorzRelTo="Para" TreatAsChar="true" VertAlign="Top" VertOffset="0" '
        'VertRelTo="Para"/><OUTSIDEMARGIN Bottom="141" Left="141" Right="141" Top="141"/></SHAPEOBJECT>'
        '<INSIDEMARGIN Bottom="141" Left="510" Right="510" Top="141"/>'
        + "".join(f"<ROW>{''.join(cs)}</ROW>" for _, cs in sorted(rows.items()))
        + "</TABLE>"
    )
    footnote = (
        "<FOOTNOTE>"
        + paralist(
            para(
                f'<TEXT CharShape="0"><AUTONUM Number="1" NumberType="Footnote"/>'
                f"<CHAR> {x(HML_FN)}</CHAR></TEXT>"
            )
        )
        + "</FOOTNOTE>"
    )
    body = (
        '<BODY><SECTION Id="0">'
        + para(
            f'<TEXT CharShape="0">{secdef}</TEXT>'
            + f'<TEXT CharShape="0"><CHAR>{x(HML_P1)}</CHAR>{footnote}</TEXT>'
        )
        + para(f'<TEXT CharShape="0">{table}<CHAR/></TEXT>')
        + para(text(HML_P2))
        + "</SECTION></BODY>"
    )
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="no" ?>'
        f'<HWPML Style="embed" SubVersion="10.0.0.0" Version="2.91">{head}{body}<TAIL/></HWPML>'
    )
    return b"\xef\xbb\xbf" + doc.encode()  # 실제 HML 처럼 UTF-8 BOM 으로 시작


# ── 깨진 파일 ───────────────────────────────────────────────────────────────────────────────────────────────


def broken_files(basic: bytes) -> dict[str, bytes]:
    missing = zipfile.ZipFile(io.BytesIO(basic))
    kept = [
        (i.filename, missing.read(i.filename))
        for i in missing.infolist()
        if i.filename != "Contents/section0.xml"
    ]
    bad = []
    for i in missing.infolist():
        data = missing.read(i.filename)
        if i.filename == "Contents/section0.xml":
            data = data[: len(data) - 40]  # 닫는 태그가 잘린 XML
        bad.append((i.filename, data))
    return {
        "truncated.hwpx": basic[: len(basic) // 2],
        "zero.hwp": b"",
        "not_hwp.hwp": "plain text pretending to be a hwp file — 가상 문장\n".encode(),
        # OLE 복합 문서 서명(D0 CF 11 E0 A1 B1 1A E1)만 있고 나머지는 0 — 겉모양만 HWP 5.0
        "fake_ole.hwp": bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 504,
        "missing_section.hwpx": zip_bytes(kept),
        "bad_xml.hwpx": zip_bytes(bad),
        # 내용은 멀쩡한 HWPX, 확장자만 .hwp — 형식 판정이 확장자인지 내용인지 드러남(계약 질문)
        "hwpx_named.hwp": basic,
    }


# ── 기대 사실(손으로 — 구현을 보지 않음) ─────────────────────────────────────────────────────────────────────


def _table_expect() -> dict:
    return {
        "rows": 3,
        "cols": 3,
        "cells": [
            {"row": r, "col": c, "row_span": rs, "col_span": cs, "text": s}
            for r, c, rs, cs, s in TABLE
        ],
    }


EXPECT: dict[str, dict] = {
    "hwpx/basic.hwpx": {
        "format": "hwpx",
        "outcome": "converted",
        "body_in_order": [TITLE, P1, P1_AFTER, P2, P3],
        "tables": [_table_expect()],
        "footnotes": [FOOTNOTE],
        "header": [HEADER],
        "footer": [FOOTER],
        "pictures": 1,
        "picture_alt": [PIC_ALT],
        "must_not_contain": [DECOY],
    },
    "hwpx/empty.hwpx": {"format": "hwpx", "outcome": "empty", "body_in_order": [], "tables": []},
    "hwpx/image_only.hwpx": {
        "format": "hwpx",
        "outcome": "near_empty",
        "body_in_order": [],
        "pictures": 1,
        "picture_alt": [PIC_ALT],
        "note": "본문 글자 0 — 그림 자리 표시만 남는다. 「거의 빈 결과」 기준(글자 수·비율)은 계약이 정한다",
    },
    "hwpx/multi_section.hwpx": {
        "format": "hwpx",
        "outcome": "converted",
        "body_in_order": [SEC0, SEC1],
        "note": "zip 멤버 순서는 section1 이 먼저 — 출력 순서는 content.hpf spine(section0 → section1)",
    },
    "hwpx/nfd_ctrl.hwpx": {
        "format": "hwpx",
        "outcome": "converted",
        "body_in_order": [NFC_TEXT],
        "input_is_nfd": True,
        "input_controls": ["U+0085", "U+009F", "U+200B", "U+FEFF"],
        "note": "출력은 NFC 여야 한다. 제어문자를 지울지 거부할지는 계약이 정한다(C0 는 XML 에 못 담아 가짜 엔진 ctrl 모드로)",
    },
    "hwpx/tag_text.hwpx": {
        "format": "hwpx",
        "outcome": "converted",
        "tables": [],
        "must_contain": ["&lt;table>", "&lt;!-- 주석 아님 -->", "/DATA/원천/주소"],
        "source_table_tag_escaped": 1,
        "source_comment_escaped": 1,
        "note": "표 밖 원천 글자의 <table·<!-- 는 이스케이프, 본문의 /DATA/ 는 바늘 대상 아님(D2-0187 ②)",
    },
    "hwpx/two_page_table.hwpx": {
        "format": "hwpx",
        "outcome": "converted",
        "body_in_order": [SEC0, SEC1],
        "tables": [_table_expect()],
    },
    "docx/basic.docx": {
        "format": "docx",
        "outcome": "converted",
        "body_in_order": [DOCX_H1, DOCX_P1, DOCX_P2],
        "headings": [{"level": 1, "text": DOCX_H1}],
        "tables": [_table_expect()],
        "footnotes": [DOCX_FN],
        "header": [DOCX_HEADER],
        "footer": [DOCX_FOOTER],
    },
    "docx/empty.docx": {"format": "docx", "outcome": "empty", "body_in_order": [], "tables": []},
    "xlsx/two_sheets.xlsx": {
        "format": "xlsx",
        "outcome": "converted",
        "sheets_in_order": XLSX_SHEETS,
        "sheet_cells": {
            XLSX_SHEETS[0]: {
                "A1": "병합 머리",
                "C1": 9901,
                "A2": "항목",
                "B2": "수량",
                "A3": "가상 품목 갑",
                "B3": 12,
                "A4": "가상 품목 을",
                "B4": 7.5,
            },
            XLSX_SHEETS[1]: {"A1": XLSX_SHEET2_INLINE, "A2": 1, "B2": 2, "D2": 3},
        },
        "merges": {XLSX_SHEETS[0]: ["A1:B1"], XLSX_SHEETS[1]: []},
        "formula_cached": {XLSX_SHEETS[1]: {"D2": {"formula": "A2+B2", "cached": 3}}},
    },
    "hml/basic.hml": {
        "format": "hml",
        "outcome": "converted",
        "body_in_order": [HML_P1, HML_P2],
        "tables": [_table_expect()],
        "footnotes": [HML_FN],
    },
    "broken/truncated.hwpx": {
        "format": "hwpx",
        "outcome": "failed",
        "why": "zip 이 절반에서 잘림(중앙 디렉터리 없음)",
    },
    "broken/zero.hwp": {"format": "hwp", "outcome": "failed", "why": "0 바이트"},
    "broken/not_hwp.hwp": {"format": "hwp", "outcome": "failed", "why": "평문 — 확장자만 hwp"},
    "broken/fake_ole.hwp": {
        "format": "hwp",
        "outcome": "failed",
        "why": "OLE 서명만 있고 구조 없음",
    },
    "broken/missing_section.hwpx": {
        "format": "hwpx",
        "outcome": "failed",
        "why": "Contents/section0.xml 없음(spine 은 가리킴)",
    },
    "broken/bad_xml.hwpx": {
        "format": "hwpx",
        "outcome": "contract",
        "why": "section0.xml 끝 40바이트(닫는 태그·마지막 문장 끝) 잘림 — 잘 짜인 XML 이 아니다. 실패로 볼지 부분 결과 표시로 볼지 계약이 정한다",
        "lost_text": "ABC 123.",
    },
    "broken/hwpx_named.hwp": {
        "format": "hwp",
        "outcome": "contract",
        "why": "내용은 HWPX(basic 과 같은 바이트), 확장자 hwp — 내용으로 판정해 변환할지 형식 불일치로 실패할지 계약이 정한다",
    },
}


# ── 쓰기 ─────────────────────────────────────────────────────────────────────────────────────────────────────


def build_all() -> dict[str, tuple[bytes, int]]:
    """상대 경로 → (바이트, 권한)."""
    basic = hwpx_basic()
    files: dict[str, tuple[bytes, int]] = {
        "hwpx/basic.hwpx": (basic, 0o644),
        "hwpx/empty.hwpx": (hwpx_empty(), 0o644),
        "hwpx/multi_section.hwpx": (hwpx_multi_section(), 0o644),
        "hwpx/image_only.hwpx": (hwpx_image_only(), 0o644),
        "hwpx/nfd_ctrl.hwpx": (hwpx_nfd_ctrl(), 0o644),
        "hwpx/tag_text.hwpx": (hwpx_tag_text(), 0o644),
        "hwpx/two_page_table.hwpx": (hwpx_two_page_table(), 0o644),
        "docx/basic.docx": (docx_basic(), 0o644),
        "docx/empty.docx": (docx_empty(), 0o644),
        "xlsx/two_sheets.xlsx": (xlsx_two_sheets(), 0o644),
        "hml/basic.hml": (hml_basic(), 0o644),
    }
    for name, data in broken_files(basic).items():
        files[f"broken/{name}"] = (data, 0o644)
    files["engine/fake-rhwp"] = ((HERE / "fake_rhwp.py").read_bytes(), 0o755)
    sha = {k: hashlib.sha256(v[0]).hexdigest() for k, v in files.items()}
    expect = {
        "generator": "make_fixtures.py",
        "files": {k: {**EXPECT.get(k, {}), "sha256": sha[k]} for k in sorted(files)},
    }
    files["EXPECT.json"] = (
        (json.dumps(expect, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode(),
        0o644,
    )
    sums = "".join(f"{sha[k]}  {k}\n" for k in sorted(sha))
    files["SHA256SUMS"] = (sums.encode(), 0o644)
    return files


def write_all(out: Path, rhwp: Path | None = None) -> dict[str, tuple[bytes, int]]:
    files = build_all()
    if rhwp is not None:
        files.update(build_hwp(files, rhwp))
    for rel, (data, mode) in files.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        p.chmod(mode)
    return files


HWP_FROM = {
    "hwp/basic.hwp": "hwpx/basic.hwpx",
    "hwp/empty.hwp": "hwpx/empty.hwpx",
    "hwp/multi_section.hwp": "hwpx/multi_section.hwpx",
}


def build_hwp(files: dict[str, tuple[bytes, int]], rhwp: Path) -> dict[str, tuple[bytes, int]]:
    """합성 HWPX → `rhwp convert` → HWP 5.0. 같은 엔진이면 같은 바이트(2026-10-23 v0.8.7 에서 두 번 cmp 동일 확인)."""
    out: dict[str, tuple[bytes, int]] = {}
    with tempfile.TemporaryDirectory() as td:
        for dst, src in HWP_FROM.items():
            sp, dp = Path(td) / Path(src).name, Path(td) / Path(dst).name
            sp.write_bytes(files[src][0])
            r = subprocess.run(
                [str(rhwp), "convert", str(sp), str(dp)],
                capture_output=True,
                timeout=60,
                check=False,
            )  # noqa: S603
            if r.returncode != 0 or not dp.is_file():
                raise SystemExit(f"rhwp convert 실패({dst}): rc={r.returncode} {r.stderr[:200]!r}")
            out[dst] = (dp.read_bytes(), 0o644)
    src_doc = {
        "made_by": "rhwp convert <합성 HWPX> <출력.hwp>",
        "engine_sha256": hashlib.sha256(rhwp.read_bytes()).hexdigest(),
        "files": {
            k: {"from": HWP_FROM[k], "sha256": hashlib.sha256(v[0]).hexdigest()}
            for k, v in sorted(out.items())
        },
        "caveat": "엔진이 스스로 쓴 HWP — 한컴 HWP 읽기 능력의 증거 아님. 기대 사실은 from 의 것과 같다(EXPECT.json)",
    }
    out["hwp/SOURCE.json"] = (
        (json.dumps(src_doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode(),
        0o644,
    )
    return out


def _hwp_selfcheck(target: Path) -> list[str]:
    """엔진 없이 hwp/ 를 볼 때: SOURCE.json 의 해시와 파일이 맞는지만(재생성은 못 함)."""
    src = target / "hwp/SOURCE.json"
    if not src.is_file():
        return []
    doc = json.loads(src.read_text(encoding="utf-8"))
    probs = []
    for rel, meta in doc["files"].items():
        p = target / rel
        if not p.is_file():
            probs.append(f"없음: {rel}")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != meta["sha256"]:
            probs.append(f"바이트 다름(SOURCE.json 해시): {rel}")
    return probs


def check(target: Path, rhwp: Path | None = None) -> list[str]:
    problems = []
    with tempfile.TemporaryDirectory() as td:
        files = write_all(Path(td), rhwp)
        hwp_known = rhwp is not None
        for rel, (data, mode) in sorted(files.items()):
            p = target / rel
            if not p.is_file():
                problems.append(f"없음: {rel}")
            elif p.read_bytes() != data:
                problems.append(f"바이트 다름: {rel}")
            elif (p.stat().st_mode & 0o777) != mode:
                problems.append(f"권한 다름: {rel} {oct(p.stat().st_mode & 0o777)} != {oct(mode)}")
        if not hwp_known:
            problems += _hwp_selfcheck(target)
        extra = sorted(
            str(p.relative_to(target))
            for p in target.rglob("*")
            if p.is_file()
            and str(p.relative_to(target)) not in files
            and not (not hwp_known and str(p.relative_to(target)).startswith("hwp/"))
        )
        problems += [f"생성기에 없는 파일: {e}" for e in extra]
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    ap.add_argument(
        "--rhwp", type=Path, help="주면 hwp/(rhwp convert 로 만든 HWP 5.0)까지 만든다·비교한다"
    )
    a = ap.parse_args(argv)
    if a.check:
        probs = check(a.check, a.rhwp)
        for p in probs:
            print(p)
        tail = "" if a.rhwp else " (hwp/ 는 엔진 없이 SOURCE.json 해시만 대조)"
        print(("일치" if not probs else f"불일치 {len(probs)}건") + tail)
        return 1 if probs else 0
    files = write_all(a.out, a.rhwp)
    total = sum(len(d) for d, _ in files.values())
    print(f"{len(files)}개 파일, 합 {total} 바이트 → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
