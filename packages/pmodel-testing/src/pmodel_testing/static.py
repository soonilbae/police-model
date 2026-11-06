# SPDX-License-Identifier: Apache-2.0
"""정적 구조 점검 — 도구 독립성(pmodel_core 를 import 하지 않음)과 spine 도메인 어휘 0."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

#: spine 은 분야 중립(설계 §3, D2-0046). 아래 어휘가 pmodel-core src 어디에든(주석·문자열·toml 포함) 나오면 실패.
#: 목록을 넓힌 까닭: 감사 M3(2026-10-16) — 「판례|죄명|polqa|치안|법령|경찰」만으로는 types.toml 의
#: 「행정규칙·별표·부칙·조문」을 잡지 못했다. 원칙:
#:   - 넣는 것: 법령·판례·행정규칙·경찰 분야에서만 쓰는 말과 원천(법제처·법원) 필드명.
#:   - 넣지 않는 것: spine 이 정당하게 쓰는 일반어(document·record·source·rights·항목·목록·호출·검사 등),
#:     분야 중립 타입 이름(qa_jsonl·text_jsonl 등). 「연혁」「공포」「고시」「검사」「조항」처럼 일반 뜻이 큰 말은
#:     통째로 넣지 않고 분야 필드명 꼴(공포일자·시행일자 등)로만 잡는다. 「별표」는 기호 * 의 뜻도 있지만
#:     spine 에서는 * 또는 「애스터리스크」로 쓰면 되므로 넣는다.
#:   - 한국어는 띄어쓰기 없이 붙으므로 부분 문자열로, 영문은 식별자를 snake/camel/점 경계로 쪼갠 **낱말 단위**로 본다
#:     (lowercase·casefold·precheck 가 law·case·prec 로 잡히지 않게).
DOMAIN_VOCAB_KO = (
    # 법령 체계
    "법령",
    "법률",
    "행정규칙",
    "자치법규",
    "조례",
    "훈령",
    "예규",
    "헌법",
    "조약",
    "시행령",
    "시행규칙",
    "별표",
    "별지",
    "부칙",
    "조문",
    "법제처",
    # 법제처 원천 필드명(OpenAPI 응답 키) — 「현행여부」 같은 이름이 spine 선언에 새면 분야 결합
    "현행여부",
    "시행일자",
    "공포일자",
    "공포번호",
    "소관부처",
    "제개정구분",
    "법령구분",
    # 판례정보일련번호·법령일련번호·행정규칙일련번호는 앞 낱말(판례·법령·행정규칙)로 잡힌다 — 「일련번호」만은 일반어
    # 판례·사법
    "판례",
    "판결",
    "판시",
    "선고일자",
    "사건번호",
    "사건명",
    "사건종류",
    "법원",
    "검찰",
    "피고인",
    "피의자",
    "형사소송",
    "민사소송",
    "형법",
    "죄명",
    "양형",
    "변호인",
    "해석례",
    "결정례",
    # 경찰
    "경찰",
    "치안",
    "수사기관",
    "범죄",
)  # 영문(polqa·law 등)은 아래 낱말 집합이 맡는다 — 같은 말을 두 번 세지 않게 여기 두지 않음
#: 영문 식별자 낱말(소문자). 어느 식별자의 한 조각으로든 나오면 잡는다.
DOMAIN_WORDS_EN = frozenset(
    {
        "law",
        "laws",
        "lawsuit",
        "precedent",
        "precedents",
        "admrul",
        "annex",
        "annexes",
        "addenda",
        "addendum",
        "article",
        "articles",
        "statute",
        "statutes",
        "ordinance",
        "ordinances",
        "decree",
        "decrees",
        "court",
        "courts",
        "verdict",
        "judgment",
        "judgement",
        "prosecutor",
        "prosecution",  # judge 는 LLM judge 라 뺌
        "crime",
        "crimes",
        "criminal",
        "offense",
        "offence",
        "defendant",
        "police",
        "polqa",
        "moleg",  # suspect 는 일반어
    }
)
#: 「case」는 일반어(use case·snake_case·lowercase)라 단독으로는 잡지 않고, 사건 식별자 꼴의 짝으로만 잡는다.
_CASE_PARTNERS = frozenset(
    {"id", "no", "num", "number", "nb", "type", "kind", "code", "name", "serial", "seq"}
)
_CASE_PREFIXES = frozenset({"court", "crime", "criminal", "police", "legal"})

DOMAIN_VOCAB = re.compile("|".join(map(re.escape, DOMAIN_VOCAB_KO)), re.IGNORECASE)
_IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
#: Apache-2.0 머리 문구(「required by applicable law」)는 분야 어휘가 아니다 — 파일 머리에 붙여도 걸리지 않게 뗀다.
_BOILERPLATE = re.compile(r"applicable\s+law", re.IGNORECASE)
#: 통계 판정 기록 타입의 이름 — 법원 판결이 아니라 통계 판정(docs/tools/verdict.md §7)이다. 이 식별자 **하나만** 예외(더 넓히지 않음 — 그 밖의 verdict 는 그대로 잡힘).
_NEUTRAL_IDENT = re.compile(r"\bverdict_record\b")
TEXT_SUFFIXES = {".py", ".toml", ".yaml", ".yml", ".json", ".md", ".txt", ".cfg", ".ini"}


def _ident_parts(ident: str) -> list[str]:
    return [p.lower() for chunk in ident.split("_") if chunk for p in _CAMEL.findall(chunk)]


def domain_terms(line: str) -> list[str]:
    """한 줄에서 분야 어휘를 찾아 돌려준다(한국어 부분 문자열 + 영문 식별자 낱말 + case 짝)."""
    line = _NEUTRAL_IDENT.sub(" ", _BOILERPLATE.sub(" ", line))
    found = [m.group(0) for m in DOMAIN_VOCAB.finditer(line)]
    for m in _IDENT.finditer(line):
        parts = _ident_parts(m.group(0))
        if any(p in DOMAIN_WORDS_EN for p in parts):
            found.append(m.group(0))
            continue
        for k, p in enumerate(parts):
            if p != "case":
                continue
            nxt = parts[k + 1] if k + 1 < len(parts) else ""
            prv = parts[k - 1] if k else ""
            if nxt in _CASE_PARTNERS or prv in _CASE_PREFIXES:
                found.append(m.group(0))
                break
    return found


#: 공용 타입 정의의 「사유 값 목록」 키 — 사람 결정(D2-0307)이 이 자리의 값(예: duty_precedent·annex_form)을 어휘 규칙
#: 예외로 두었다. 예외는 아래 좁은 자리뿐이다(그 밖의 키·spine 코드·다른 타입의 주석은 그대로 잡는다).
REASON_ENUM_KEYS = frozenset({"reason", "exclude_reason"})
_TABLE_HEADER = re.compile(r"^\[([A-Za-z0-9_.\-]+)\]")
_ENUM_TABLE = re.compile(r"^types\.([A-Za-z0-9_\-]+)\.enums$")
_KEY_LINE = re.compile(r"^([A-Za-z0-9_\-]+)\s*=\s*\[")


def _split_comment(line: str) -> tuple[str, str]:
    """TOML 한 줄을 (코드부, 주석부) 로 가른다 — 따옴표 안의 # 는 주석이 아니다."""
    quote = ""
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"':
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i], line[i:]
        i += 1
    return line, ""


def _registered_reason_values(text: str) -> dict[str, set[str]]:
    """types.toml 에서 타입별 사유 값 목록(enums.reason·enums.exclude_reason)의 값 집합. 못 읽으면 빈 dict."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}
    out: dict[str, set[str]] = {}
    for tname, spec in (data.get("types") or {}).items():
        enums = spec.get("enums") if isinstance(spec, dict) else None
        if not isinstance(enums, dict):
            continue
        for key in REASON_ENUM_KEYS:
            vals = enums.get(key)
            if isinstance(vals, list):
                out.setdefault(tname, set()).update(v for v in vals if isinstance(v, str))
    return out


def _is_spine_types_toml(f: Path) -> bool:
    return f.name == "types.toml" and f.parent.name == "spec"


def _types_toml_hits(text: str) -> list[tuple[int, str, str]]:
    """spec/types.toml 의 (줄 번호, 말, 줄) — 사유 값 목록 예외(D2-0307)를 뺀 것.

    예외 둘(그 밖은 일반 규칙):
      E1  `[types.<T>.enums]` 표 안의 `reason = [...]`·`exclude_reason = [...]` 줄 — 값 목록과 그 값을 풀어 쓴 뒤따르는 주석.
      E2  `types.<T>` 와 그 하위 표 안의 `#` 주석에서, 같은 T 의 사유 값 목록에 실린 값 이름을 그대로 가리키는 말.
    """
    registered = _registered_reason_values(text)
    table = ""
    hits: list[tuple[int, str, str]] = []
    for n, line in enumerate(text.splitlines(), 1):
        m = _TABLE_HEADER.match(line)
        if m:
            table = m.group(1)
        em = _ENUM_TABLE.match(table)
        km = _KEY_LINE.match(line)
        if em and km and km.group(1) in REASON_ENUM_KEYS:
            continue  # E1
        tname = table.split(".")[1] if table.startswith("types.") and table.count(".") >= 1 else ""
        allowed = registered.get(tname, set())
        code, comment = _split_comment(line)
        for term in domain_terms(code):
            hits.append((n, term, line))
        for term in domain_terms(comment):
            if term not in allowed:  # E2
                hits.append((n, term, line))
    return hits


def domain_vocab_hits(src_dir: Path) -> list[str]:
    hits: list[str] = []
    for f in sorted(src_dir.rglob("*")):
        if not f.is_file() or "__pycache__" in f.parts or f.suffix not in TEXT_SUFFIXES:
            continue
        text = f.read_text(encoding="utf-8")
        if _is_spine_types_toml(f):
            for n, term, line in _types_toml_hits(text):
                hits.append(f"{f}:{n}: {term!r} — {line.strip()[:90]}")
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for term in domain_terms(line):
                hits.append(f"{f}:{n}: {term!r} — {line.strip()[:90]}")
    return hits


def imports_of(py: Path) -> list[tuple[int, str]]:
    """모듈이 import 하는 최상위 이름(절대 import 만; 상대 import 는 자기 패키지)."""
    out: list[tuple[int, str]] = []
    tree = ast.parse(py.read_bytes(), filename=str(py))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.lineno, node.module))
        elif isinstance(node, ast.Call):
            # importlib.import_module("x") / __import__("x") 처럼 문자열로 부르는 것도 본다
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if (
                name in ("import_module", "__import__")
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                out.append((node.lineno, node.args[0].value))
    return out


def forbidden_imports(src_dir: Path, forbidden_top: str) -> list[str]:
    hits = []
    for py in sorted(src_dir.rglob("*.py")):
        if "__pycache__" in py.parts:
            continue
        for ln, mod in imports_of(py):
            if mod == forbidden_top or mod.startswith(forbidden_top + "."):
                hits.append(f"{py}:{ln}: import {mod}")
        # 문자열 entry 참조(예: "pmodel_core.manifest:x")도 막는다
        for n, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(rf"[\"']{forbidden_top}[.:]", line):
                hits.append(f"{py}:{n}: 문자열 참조 {line.strip()[:80]}")
    return hits


def dep_names(deps: list[str]) -> list[str]:
    """PEP 508 문자열 → 정규화한 배포 이름."""
    out = []
    for d in deps:
        m = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)", d)
        if m:
            out.append(re.sub(r"[-_.]+", "-", m.group(1)).lower())
    return out
