# SPDX-License-Identifier: Apache-2.0
"""mix 판 2 시험 재료(MX-07~MX-14) — 독립 계산·음성 대조용 임시 사본·지연을 꽂는 실행기.

- 열쇠 계산은 이 파일이 **다시 쓴** norm-1 과 `title_answer` 식(계약 pbench.md §4.3·§4.3.1, mix.md §13.1)으로 하고,
  제품 `pmodel_mix.norm` 을 쓰지 않는다(독립 손). 골든 값은 같은 식을 이 파일 밖에서 한 번 돌려 고정한 것.
- 음성 대조 = `mutant_src` 가 `tools/mix/src` 를 임시 폴더에 복사해 한 곳을 일부러 깬 사본을 만들고(원본은 건드리지 않음),
  `run_mix_with(src=…)`·`py_json(src, …)` 가 그 사본으로 도구를 돌린다. 깨뜨린 자리가 이미 없어졌으면(구현이 바뀌면) 바로 실패해 알림.
- 지연 꽂기(MX-13): 도구 소스를 고치지 않고 하위 프로세스 시작 코드가 `tokenizers.Tokenizer.from_file` 둘레에 잠을 넣음
  (제품의 시험 손잡이가 아님 — 이 파일의 `_BOOT` 문자열만).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

import mix_fixture as X
from pmodel_core import manifest as mf
from pmodel_mix.shards import write_sharded

REPO = X.REPO
MIX_SRC = X.MIX_SRC
SEP = "\u241e"  # ␞
TYPES_TOML = REPO / "packages/pmodel-core/src/pmodel_core/spec/types.toml"


# ───────────────────────────── 독립 계산(제품 norm 을 쓰지 않음) ─────────────────────────────


def indie_norm(s: str) -> str:
    """norm-1(pbench.md §4.3): NFC → casefold → 공백(str.isspace) 지움 → 유니코드 범주 P* 지움."""
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in t if not c.isspace() and not unicodedata.category(c).startswith("P"))


def _h(s: str) -> str:
    return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def indie_keys(question: str, answer: str, title: str | None = None) -> dict[str, str]:
    """{kind: key} — question·question_answer, 그리고 title 이 (공백 뒤) 비지 않은 글이면 title_answer."""
    out = {
        "question": _h(indie_norm(question)),
        "question_answer": _h(indie_norm(question) + SEP + indie_norm(answer)),
    }
    if isinstance(title, str) and title.strip():
        out["title_answer"] = _h(
            "title_answer" + SEP + indie_norm(title) + SEP + indie_norm(answer)
        )
    return out


#: MX-08 골든 — (제목, 정답, 고정 열쇠). 값은 위 식을 이 파일 밖에서 한 번 돌려 적은 것(손으로 바꾸지 않음).
GOLDEN_TITLE_KEYS: tuple[tuple[str, str, str], ...] = (
    (
        "정의",
        "제2조",
        "sha256:58df2232a3c7be0af435da84ee652a64088bc7be584d1292108760f30b597cb3",
    ),
    (
        "순찰 기록",
        "제5조",
        "sha256:f603f52b27fe6c9220231b62b5e757b386c9cd4d7669ecf80551c78ca2197df4",
    ),
    (
        "「기록의 보존」",
        "제5조의2",
        "sha256:c178cb18983ee587c5534387d07acd38c219a6eb2e0437068ae394e48464e681",
    ),
    (  # 대소문자·구두점·연속 공백
        "Patrol  RECORD, Rule(1)",
        "Article 5-2",
        "sha256:136a85b49c68390e28a0864b41779ec3a3ec40b38af57b59b79c08fc33bc1ae0",
    ),
    (  # 공백 종류(탭·NBSP·전각 공백)와 전각 구두점
        "제 5\t조\u00a0의\u3000목적",
        "답 ： 적극",
        "sha256:a8d4dd4bc08bf4332790d0ebc97ca69d910a48843878c5020ef5adc19c637cbe",
    ),
)
#: NFC 두 꼴 — 같은 글의 NFD(자모 분해) 입력은 NFC 입력과 같은 열쇠여야 함
NFD_PAIR = ("순찰 기록", unicodedata.normalize("NFD", "순찰 기록"))


# ───────────────────────────── 음성 대조용 사본 ─────────────────────────────


def mutant_src(tmp: Path, edits: dict[str, list[tuple[str, str]]], *, name: str = "mutant") -> Path:
    """`tools/mix/src` 를 tmp/<name>/src 로 복사하고 `edits = {pmodel_mix 안 파일: [(옛 글, 새 글)]}` 를 적용. 옛 글은 정확히 한 번 있어야 함."""
    dst = tmp / name / "src"
    shutil.copytree(MIX_SRC, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, pairs in edits.items():
        f = dst / "pmodel_mix" / rel
        text = f.read_text(encoding="utf-8")
        for old, new in pairs:
            assert text.count(old) == 1, (
                f"{rel}: 깨뜨릴 자리가 {text.count(old)}번 — 구현이 바뀜, 시험의 사본 편집을 고칠 것: {old!r}"
            )
            text = text.replace(old, new)
        f.write_text(text, encoding="utf-8")
    return dst


def py_json(src: Path, code: str) -> Any:
    """`PYTHONPATH=<src>` 로 하위 프로세스에서 `code` 를 돌려 마지막 줄 JSON 을 읽음(사본·원본 모두 같은 길)."""
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(src), os.environ.get("PYTHONPATH", "")]),
    }
    r = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120, cwd=REPO
    )
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


# ───────────────────────────── 지연을 꽂는 실행기 ─────────────────────────────

_BOOT = r"""
import inspect, os, runpy, sys, time
import tokenizers
_real = tokenizers.Tokenizer
class _Meta(type):
    def __getattr__(cls, n):
        return getattr(_real, n)
class Tokenizer(metaclass=_Meta):
    @staticmethod
    def from_file(path, *a, **k):
        in_rt = any("retokenize" in f.function for f in inspect.stack())
        time.sleep(float(os.environ.get("TE_TOK_DELAY_RETOKENIZE" if in_rt else "TE_TOK_DELAY", "0")))
        return _real.from_file(path, *a, **k)
tokenizers.Tokenizer = Tokenizer
sys.argv = ["pmodel_mix", *sys.argv[1:]]
runpy.run_module("pmodel_mix", run_name="__main__", alter_sys=True)
"""


def run_mix_with(
    out: Path,
    run_dir: Path,
    params: dict[str, Any],
    *,
    name: str,
    src: Path = MIX_SRC,
    delay_load: float = 0.0,
    delay_retokenize: float = 0.0,
    env: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    """`X.run_mix` 와 같은 꼴 + 소스 자리(src)·토크나이저 적재 지연(제품 밖의 하위 프로세스 시작 코드)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {
                "bundle_version": 1,
                "params": params,
                "origin": {},
                "recipe": None,
                "outputs": {"binidx": name},
                "stage": "mix",
                "run_id": name,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pp = os.pathsep.join(filter(None, (str(src), os.environ.get("PYTHONPATH"))))
    e = {
        **os.environ,
        "PYTHONPATH": pp,
        "TE_TOK_DELAY": str(delay_load),
        "TE_TOK_DELAY_RETOKENIZE": str(delay_retokenize),
        **(env or {}),
    }
    argv = [
        sys.executable,
        "-c",
        _BOOT,
        "cpt",
        "--params",
        str(pf),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    r = subprocess.run(argv, env=e, capture_output=True, text=True, timeout=600, cwd=REPO)
    sp = run_dir / ("status.sample.json" if params.get("limit") is not None else "status.json")
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
    return r.returncode, st, r.stderr


# ───────────────────────────── 재료: 제목이 든 학습 기록·차단목록 ─────────────────────────────

LAW_DOC = X.LAW_DOC
OPTS = ["제2조", "제5조", "제9조", "제7조"]


def qa_record(unit_key: str, q: str, a: str, title: str | None, *, task: str = "article_number"):
    """학습 기록 한 줄(`meta.qa.title` 은 title 이 있을 때만 — derive.md §14.1 꼴)."""
    opts = list(OPTS)
    if a not in opts:
        opts[-1] = a
    r = X.training_record(task, "law", LAW_DOC, unit_key, q, a, opts)
    if title is not None:
        r["meta"]["qa"]["title"] = title
    return r


#: 평가 문항 둘(법령 이름이 든 질문 — 학습 쪽은 다른 법령이라 질문 문장이 다름)
EVAL_ITEMS = (
    (
        "bench:article_number:t1",
        "「가상치안질서법」에서 「정의」을(를) 정한 조문은 무엇입니까?",
        "제2조",
        "정의",
    ),
    (
        "bench:article_number:t2",
        "「가상치안질서법」에서 「순찰 기록」을(를) 정한 조문은 무엇입니까?",
        "제5조",
        "순찰 기록",
    ),
)
Q1, Q2 = EVAL_ITEMS[0][1], EVAL_ITEMS[1][1]
#: id → 기대 거름(MX-07). None = 남음
RECORDS: dict[str, tuple[Any, str | None]] = {
    # 질문+정답 열쇠가 먼저 걸림(제목도 같지만 셈은 question_answer 하나)
    "qa_hit": (qa_record("제2조", Q1, "제2조", "정의"), "question_answer"),
    # 질문만 같음(정답이 다름) → question
    "q_hit": (qa_record("제9조", Q1, "제9조", "정의"), "question"),
    # 질문 문장이 다름(다른 법령) — 제목+정답만 같음 → title_answer(이 판이 새로 막는 것)
    "ta_hit": (
        qa_record(
            "제5조",
            "「가상치안보조법」에서 「순찰 기록」을(를) 정한 조문은 무엇입니까?",
            "제5조",
            "순찰 기록",
        ),
        "title_answer",
    ),
    # 제목은 같으나 정답이 다름 → 남음
    "ta_miss_answer": (
        qa_record(
            "제7조",
            "「가상치안보조법」에서 「순찰 기록」을(를) 정한 조문은 무엇입니까?",
            "제7조",
            "순찰 기록",
        ),
        None,
    ),
    # 제목이 없는 기록(극성 과제) — 열쇠가 없으니 남음
    "no_title": (
        qa_record(
            "제11조", "다음 판시사항의 쟁점에 대한 판단은 무엇입니까?\n가상 쟁점 둘", "적극", None
        ),
        None,
    ),
}


def make_blocklist_v2(
    out: Path,
    reg_dir: Path,
    units: list[dict[str, Any]],
    rows: list[tuple[str, str, str]],
    *,
    name: str,
) -> Path:
    """rows = [(kind, key, item_id)] 를 그대로 파생 층에 적은 blocklist(pbench holdout 이 짓는 꼴 — 키 정렬·층 수 머리)."""
    derived = sorted(
        ({"key": k, "kind": kind, "item_id": iid} for kind, k, iid in rows), key=lambda r: r["key"]
    )
    ids = sorted(
        (
            {
                "unit_id": X.PF.unit_id(u),
                "doc_id": u["doc_id"],
                "item_key": u["item_key"],
                "train_policy": u["train_policy"],
            }
            for u in units
        ),
        key=lambda r: r["unit_id"],
    )
    reg_cid = mf.read_manifest(reg_dir)["content_id"]

    def write(p: Path) -> None:
        head = {
            "norm_version": "norm-1",
            "key_rule": "sha256(norm(question)) | sha256(norm(question) + ␞ + norm(answer.text))",
            "layers": {"ids": len(ids), "derived": len(derived)},
            "inputs": [{"role": "registry", "content_id": reg_cid}],
        }
        (p / "blocklist.json").write_text(
            json.dumps(head, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        write_sharded(p / "ids", ids, 50_000, allow_empty=True)
        write_sharded(p / "derived", derived, 50_000, allow_empty=True)

    return X._commit(
        out,
        tool="pbench",
        name=name,
        type_="blocklist",
        body_params={"registry": X.ref(out, reg_dir, "r"), "norm": "norm-1", "rows": name},
        parents=[{"role": "registry", "content_id": reg_cid}],
        rights=dict.fromkeys(mf.RIGHT_ACTIONS, "allow"),
        write=write,
    )


def eval_rows(items=EVAL_ITEMS, *, with_title: bool = True) -> list[tuple[str, str, str]]:
    rows = []
    for iid, q, a, t in items:
        for kind, key in indie_keys(q, a, t if with_title else None).items():
            rows.append((kind, key, iid))
    return rows


def set_measures(art: Path, measures: dict[str, Any]) -> None:
    """합성 상류 산출물의 measures.json 을 덮어씀(content_id 밖 — 상류 도구가 낸 measure 를 흉내)."""
    p = art / mf.MEASURES_NAME
    os.chmod(art, 0o755)
    if p.exists():
        os.chmod(p, 0o644)
    p.write_text(json.dumps(measures, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
