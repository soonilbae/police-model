# SPDX-License-Identifier: Apache-2.0
"""pbench 근접 판정 함수의 공용 사본 — mix `ndb-1`(다섯 평가 몫 근접 지문 차단 — docs/tools/mix.md §54.1).

판정 = 봉인 도구 pbench `final_gen` 의 근접 판정 `gen.near_human` **그대로**(§54.1 「같은 함수」). 도구 사이 import 금지(설계 §2.3 규칙 1)라
함수 소스를 옮겨 둔다. 출처는 **pbench 소스에서 직접**(eval `nearcopy/` 를 다시 베끼지 않음 — 사본의 사본은 출처 대조가 끊김, §54.1).
모듈 이름을 출처 파일과 같게 두어 함수 몸의 별칭(`N.`·`MH.`·`Q.`·`NR.`·`FN.`)이 한 글자도 바뀌지 않게 했다.

이 꾸러미의 모듈 여섯은 **생성된 파일**이다 — 손으로 고치지 않는다. 다시 만들기 `python -m pmodel_mix toolspec --sync-copies`(= `sync_copies()`),
대조 `toolspec --check`(= `copies_diff()`) · 시험 `tests/test_mix_ndb.py::test_copies_equal_pbench_source`(소스 sha256).
옮긴 이름 목록 = `COPIED`(모듈 → (출처 파일, 이름들)). 출처 순서대로 옮기고, 모듈 머리의 import 줄은 `IMPORTS`.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path

#: 사본 모듈 → (출처 파일 — tools/pbench/src/pmodel_pbench/ 기준, 옮긴 상수·함수·클래스 이름)
COPIED: dict[str, tuple[str, tuple[str, ...]]] = {
    "norm": (
        "norm.py",
        ("NORM_VERSION", "SEP", "norm", "key_question", "key_question_answer", "key_title_answer"),
    ),
    "mhash": ("mhash.py", ("_FULL", "oph_signature", "band_keys")),
    "qaunits": ("qaunits.py", ("Q_SEP", "OPT_SEP")),
    "near": (
        "near.py",
        (
            "TMPL_RULE",
            "SHINGLE_N",
            "BANDS",
            "ROWS",
            "SLOTS",
            "GEN_MIN_BAND_HITS",
            "GEN_LEN_RATIO",
            "_DIGITS",
            "sha",
            "skip_reason",
            "compose",
            "shingle_hashes",
            "bands_of",
            "exact_key",
        ),
    ),
    "final": ("final.py", ("sha", "compare_key")),
    "gen": ("gen.py", ("derived_keys", "NearIdx", "_strip_by_hash", "gen_variants", "near_human")),
}

#: 사본 모듈 머리의 import 줄(출처 파일의 import 가운데 옮긴 이름이 쓰는 것만)
IMPORTS: dict[str, tuple[str, ...]] = {
    "norm": ("import hashlib", "import unicodedata"),
    "mhash": ("import hashlib",),
    "qaunits": (),
    "near": (
        "import hashlib",
        "import re",
        "import zlib",
        "from typing import Any",
        "",
        "from . import mhash as MH",
        "from . import norm as N",
        "from . import qaunits as Q",
    ),
    "final": ("import hashlib", "", "from . import norm as N", "from . import qaunits as Q"),
    "gen": (
        "from typing import Any",
        "",
        "from . import final as FN",
        "from . import near as NR",
        "from . import norm as N",
    ),
}

HERE = Path(__file__).resolve().parent
#: 출처 자리(저장소 뿌리 기준 — 개발 시점 생성·대조에만 읽음. 실행 중인 도구는 pbench 를 읽지 않음)
REPO_ROOT = HERE.parents[4]
ORIGIN_DIR = "tools/pbench/src/pmodel_pbench"


def segments(text: str, names: tuple[str, ...]) -> dict[str, str]:
    """소스 글에서 이름별 최상위 정의(함수·클래스 — 데코레이터 포함 · 한 이름 대입) 소스 조각."""
    lines = text.splitlines()
    out: dict[str, str] = {}
    for n in ast.parse(text).body:
        name = None
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            name = n.name
        elif (
            isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
        ):
            name = n.targets[0].id
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            name = n.target.id
        if name in names and name not in out:
            start = min([n.lineno, *(d.lineno for d in getattr(n, "decorator_list", []))])
            out[name] = "\n".join(lines[start - 1 : n.end_lineno])
    return out


def ordered(text: str, names: tuple[str, ...]) -> list[str]:
    """옮긴 이름을 출처 파일 순서로."""
    seg = segments(text, names)
    pos = {k: text.index(v) for k, v in seg.items()}
    return sorted(seg, key=lambda k: pos[k])


def digest(seg: dict[str, str]) -> str:
    """조각 모음의 sha256 — 이름 정렬로 이은 소스(eval leakprint 시험과 같은 꼴)."""
    return hashlib.sha256("\n\n".join(seg[k] for k in sorted(seg)).encode("utf-8")).hexdigest()


def copy_text(mod: str, root: Path = REPO_ROOT) -> str:
    """출처에서 사본 모듈 글을 짓는다(머리·import·조각 — 조각 사이 빈 줄: 정의 둘 · 대입 하나)."""
    src, names = COPIED[mod]
    text = (root / ORIGIN_DIR / src).read_text(encoding="utf-8")
    seg = segments(text, names)
    missing = sorted(set(names) - set(seg))
    if missing:
        raise KeyError(f"{ORIGIN_DIR}/{src} 에 {missing} 가 없음")
    head = (
        "# SPDX-License-Identifier: Apache-2.0\n"
        "# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)\n"
        f'"""pbench `{src}` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.\n\n'
        f"출처 = {ORIGIN_DIR}/{src} 의 {', '.join(names)}.\n"
        "다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).\n"
        '"""\n\nfrom __future__ import annotations\n'
    )
    imp = IMPORTS[mod]
    body = head + ("\n" + "\n".join(imp) + "\n" if imp else "")
    prev_def = None
    for k in ordered(text, names):
        s = seg[k]
        is_def = s.lstrip().startswith(("def ", "class ", "@"))
        if prev_def is None:
            body += "\n\n" if is_def else "\n"
        else:
            body += "\n\n\n" if (is_def or prev_def) else "\n"
        body += s
        prev_def = is_def
    return body + "\n"


def copies_diff(root: Path = REPO_ROOT) -> list[str]:
    """사본 모듈이 출처에서 지은 글과 같은가(빈 목록 = 같음). 출처가 없으면(저장소 밖 설치) 그 사실을 적음."""
    if not (root / ORIGIN_DIR).is_dir():
        return [f"nearcopy 출처 {ORIGIN_DIR} 를 찾지 못함 — 저장소 뿌리에서 실행"]
    out = []
    for mod in COPIED:
        try:
            want = copy_text(mod, root)
        except (OSError, KeyError, SyntaxError) as e:
            out.append(f"nearcopy/{mod}.py: 출처를 읽지 못함 — {e}")
            continue
        p = HERE / f"{mod}.py"
        if not p.is_file() or p.read_text(encoding="utf-8") != want:
            out.append(
                f"nearcopy/{mod}.py ≠ pbench {COPIED[mod][0]} 사본 — `toolspec --sync-copies`"
            )
    return out


def sync_copies(root: Path = REPO_ROOT) -> None:
    for mod in COPIED:
        (HERE / f"{mod}.py").write_text(copy_text(mod, root), encoding="utf-8")


def sources_sha256(root: Path = REPO_ROOT) -> dict[str, str]:
    """모듈별 출처 조각 sha256(보고·받는 쪽 respgen 사본 대조용)."""
    out = {}
    for mod, (src, names) in COPIED.items():
        text = (root / ORIGIN_DIR / src).read_text(encoding="utf-8")
        out[mod] = digest(segments(text, names))
    return out
