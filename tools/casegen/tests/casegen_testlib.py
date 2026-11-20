# SPDX-License-Identifier: Apache-2.0
"""casegen 시험 공용 — 지어낸 형사 판결·현행 법령·봉인 셋(보존 ID v0.1·차단목록·근접 색인 — 한 실행의 셋) 산출물(도구 자기 vendor 로, spine 없이)과
fake 엔진 실행 도우미. 네트워크·실제 끝점 없음 — 엔진은 파라미터 engine = fake(손잡이 PMODEL_FAKE_KNOBS).

**시험 자료의 사람 이름은 모두 지어낸 것**(판결 관여자·차단 목록 대역). 실존 인물 이름을 넣지 않는다. 판결 본문도 지어낸 사건이다(실제 판결을 옮기지 않음).
설정 파일(가상 표·차단 목록·죄명 표 판정 파일)은 실행 위치 기준 상대 경로라, 도구를 시험 폴더(`root`)에서 돌린다(가상 표는 저장소 파일을 그 폴더로 복사).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from pmodel_casegen import _frame as F
from pmodel_casegen import nearhash as NH
from pmodel_casegen import offense_table as OT
from pmodel_casegen import review as RV
from pmodel_casegen._vendor import manifest as M

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools" / "casegen" / "src"
RIGHTS = {k: "allow" for k in M.RIGHT_ACTIONS}
SEALED_PARAMS = {"fixture": "sealed-v01"}
#: 지어낸 판결 관여자 이름(실존 인물 아님 — K1 「판결 관여자 이름 0」 시험용)
JUDGE = "탁무늬"
PROSECUTOR = "모새길"
#: 시험 차단 목록(지어낸 이름 — 실존 인물 대역)
BLOCKED = ("홍길순", "임꺽정")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def law_text(name: str, arts: dict[str, str]) -> str:
    out = [f"# {name}", ""]
    for art, body in arts.items():
        out += [f"## {art}(지어낸 조 제목)", "", body, ""]
    return nfc("\n".join(out))


def statute_rows() -> list[dict[str, Any]]:
    """현행 법령(지어낸 글 — 죄명 표 행의 법정형·소추조건 구절을 그대로 담음) + 형법 총칙 조·형사소송법 제200조의3."""
    by_law: dict[str, dict[str, list[str]]] = {}
    for r in OT.ROWS:
        law, art = str(r["law_doc"]), str(r["article"])
        by_law.setdefault(law, {}).setdefault(art, []).append(
            f"- ① 그 행위를 한 사람은 {r['phrase']} 또는 벌금에 처한다."
        )
        p = r.get("prosecution")
        if p:
            by_law[law].setdefault(str(p["article"]), []).append(f"- ③ 그 죄는 {p['phrase']}.")  # type: ignore[index]
    by_law.setdefault("형법", {})
    by_law["형법"].update(
        {
            "제30조": ["2명 이상이 공동하여 죄를 범한 경우에는 각자를 그 죄의 정범으로 처벌한다."],
            "제35조": [
                "- ① 금고 이상의 형을 선고받아 그 집행이 종료된 후 3년 내에 금고 이상에 해당하는 죄를 지은 사람은 누범으로 처벌한다."
            ],
            "제37조": ["판결이 확정되지 아니한 수개의 죄는 경합범으로 한다."],
            "제48조": ["- ① 범죄행위에 제공한 물건은 몰수할 수 있다."],
        }
    )
    by_law["형사소송법"] = {
        "제200조의3": [
            "- ① 사법경찰관은 장기 3년 이상의 징역이나 금고에 해당하는 죄를 범하였다고 의심할 만한 상당한 이유가 있으면 긴급체포할 수 있다."
        ]
    }
    rows = []
    for i, (law, arts) in enumerate(sorted(by_law.items()), 1):
        text = law_text(law, {a: "\n".join(dict.fromkeys(b)) for a, b in arts.items()})
        rows.append(
            {
                "id": f"law:{i:04d}",
                "text": text,
                "source": "law",
                "metadata": {"src": {"법령명_한글": law}, "doc_kind": "law", "amend_tags": []},
            }
        )
    # 부칙 문서(같은 이름) — 조 글의 정본이 아님(statute.is_addenda)
    rows.append(
        {
            "id": "law:0001:addenda",
            "text": "# 부칙\n\n## 제1조(시행일)\n\n이 법은 공포한 날부터 시행한다.\n",
            "source": "law",
            "metadata": {
                "src": {"법령명_한글": sorted(by_law)[0]},
                "doc_kind": "law_addenda",
                "amend_tags": [],
            },
        }
    )
    return rows


def judgment(
    doc_id: str,
    case_name: str,
    facts: str,
    application: str,
    *,
    kind: str = "형사",
    decided: int = 20160315,
    judge_section: str | None = None,
    not_guilty: str | None = None,
    case_no: str = "2016고단9999",
) -> dict[str, Any]:
    parts = [
        f"# {case_name} [{case_no}]",
        "",
        "## 전문",
        "",
        "### 검사",
        "",
        f"{PROSECUTOR}(기소)",
        "",
        "### 주문",
        "",
        "피고인을 징역 1년에 처한다.",
        "",
        "### 이유",
        "",
        "### 범죄사실",
        "",
        facts,
        "",
    ]
    if judge_section:
        parts += ["### 피고인의 주장에 대한 판단", "", judge_section, ""]
    parts += ["### 법령의 적용", "", application, ""]
    if not_guilty:
        parts += ["### 무죄부분", "", not_guilty, ""]
    parts += [f"판사 {JUDGE}", ""]
    return {
        "id": doc_id,
        "text": nfc("\n".join(parts)),
        "source": "precedent",
        "metadata": {
            "src": {
                "사건종류명": kind,
                "사건명": case_name,
                "사건번호": case_no,
                "선고일자": decided,
                "법원명": "지어낸지방법원",
            }
        },
    }


FRAUD_FACTS = (
    '피고인은 2015. 3. 2. 서울특별시 서초구에 있는 식당에서 피해자 공소외 1에게 "돈을 빌려주면 한 달 안에 갚겠다"고 거짓말을 하였다.\n'
    "피고인은 사실 갚을 의사나 능력이 없었음에도 이와 같이 피해자를 속여 그 자리에서 피해자로부터 1,500,000원을 받았다.\n"
    "피고인은 2015. 4. 10. 같은 방법으로 피해자로부터 2,500,000원을 더 받아 합계 4,000,000원을 편취하였다.\n"
    "피고인은 2013. 6. 1. 같은 법원에서 사기죄로 징역 6월을 선고받고 2014. 1. 20. 그 형의 집행을 종료하였다."
)
ASSAULT_FACTS = (
    "피고인은 2016. 7. 9. 23:00경 지어낸시 골목길에서 피해자 공소외 2가 길을 비켜 주지 않는다는 이유로 화가 나 피해자의 어깨를 손으로 두 차례 밀쳤다.\n"
    "이로써 피고인은 피해자의 신체에 대하여 폭행을 가하였다. 피고인은 그 뒤 현장을 떠났고 출동한 경찰관에게 인적 사항을 밝혔다.\n"
    "피고인은 이 사건 당시 피해자와 처음 만난 사이였고 술에 취해 있었다고 진술하였다."
)
THEFT_FACTS = (
    "피고인은 2014. 11. 3. 14:20경 지어낸시 상가에 있는 편의점에서 그곳 진열대 위에 놓인 피해자 공소외 3 소유의 시가 30,000원 상당의 물건을 가방에 넣어 가지고 갔다.\n"
    "피고인은 2014. 11. 5. 같은 편의점에서 같은 방법으로 시가 45,000원 상당의 물건을 가지고 갔다.\n"
    "이로써 피고인은 두 차례에 걸쳐 피해자의 재물을 절취하였다."
)
FALSE_FACTS = (
    "피고인은 2017. 2. 14. 지어낸시 경찰서 민원실에서 공소외 4가 자신의 돈을 가져갔다는 내용의 고소장을 작성하여 제출하였다.\n"
    "그러나 사실 공소외 4는 피고인의 돈을 가져간 적이 없었고, 피고인은 공소외 4로 하여금 형사처분을 받게 할 목적으로 허위의 사실을 신고하였다.\n"
    "피고인은 그 뒤 경찰 조사에서도 같은 내용을 되풀이하였다."
)


def judgment_rows(held: str = "prec:900005") -> list[dict[str, Any]]:
    """지어낸 판결 열 건 — 자리 넷(사기·폭행·절도·무고) + 건너뜀 여섯(민사·보존·짧음·인용·표에 없는 죄·구법만)."""
    return [
        judgment(
            "prec:900001",
            "사기",
            FRAUD_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n형법 제347조 제1항, 제30조\n\n1. 누범가중\n\n형법 제35조\n\n1. 경합범가중\n\n형법 제37조 전단",
            judge_section="피고인은 돈을 갚으려 했다고 주장하나, 피고인의 당시 재산 상태에 비추어 받아들이지 않는다.",
            decided=20160520,
        ),
        judgment(
            "prec:900002",
            "폭행",
            ASSAULT_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n형법 제260조 제1항",
            decided=20170105,
        ),
        judgment(
            "prec:900003",
            "절도",
            THEFT_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n각 형법 제329조\n\n1. 경합범가중\n\n형법 제37조 전단",
            decided=20150210,
        ),
        judgment(
            "prec:900004",
            "무고",
            FALSE_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n형법 제156조",
            decided=20180311,
            not_guilty="공소사실 가운데 다른 신고 부분은 무죄.",
        ),
        judgment(held, "사기", FRAUD_FACTS, "1. 범죄사실에 대한 해당법조\n\n형법 제347조 제1항"),
        judgment("prec:900006", "손해배상", FRAUD_FACTS, "민법 제750조", kind="민사"),
        judgment(
            "prec:900007",
            "폭행",
            "피고인은 피해자를 밀쳤다.",
            "1. 범죄사실에 대한 해당법조\n\n형법 제260조 제1항",
        ),
        judgment(
            "prec:900008",
            "사기",
            "당원이 인정하는 범죄사실은 원심판결 기재와 같으므로 이를 그대로 인용한다."
            + "가" * 300,
            "1. 범죄사실에 대한 해당법조\n\n형법 제347조",
        ),
        judgment(
            "prec:900009",
            "공직선거법위반",
            ASSAULT_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n공직선거법 제255조",
        ),
        judgment(
            "prec:900010",
            "폭행",
            ASSAULT_FACTS,
            "1. 범죄사실에 대한 해당법조\n\n구 형법(2016. 1. 6. 법률 제0000호로 개정되기 전의 것) 제260조 제1항",
        ),
    ]


# ───────────────────────────── 산출물 짓기(spine 없이) ─────────────────────────────


def _write(
    out: Path, tool: str, name: str, typ: str, write, body_params: dict, parents=None
) -> dict[str, str]:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    write(w.path)
    body = {
        "tool": tool,
        "tool_version": "0.0.0",
        "role": name,
        "command": "x",
        "contract_version": 1,
        "params": body_params,
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    M.write_resolved_config(w.path, body=body)
    (w.path / "measures.json").write_text("{}", encoding="utf-8")
    key = M.derivation_key(
        parents=parents or [],
        params_hash=M.params_hash(body_params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=tool,
        tool_version="0.0.0",
        engine=None,
        engine_versions=None,
        contract_version=1,
        source_digest=None,
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    final = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": key,
            "name": name,
            "type": typ,
            "provenance_class": "derived",
            "parents": parents or [],
            "producer": {
                "tool": tool,
                "tool_version": "0.0.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(body_params),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": RIGHTS,
            "measures": "measures.json",
        }
    )
    return ref_of(out, final)


def ref_of(out: Path, d: Path) -> dict[str, str]:
    m = json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))
    return {
        "ref": f"art://{m['producer']['tool']}/{m['name']}@v{m['version']}",
        "content_id": m["content_id"],
        "path": "<output>/" + Path(d).relative_to(out).as_posix(),
    }


def make_clean(out: Path, name: str, rows: list[dict[str, Any]]) -> dict[str, str]:
    return _write(
        out,
        "prep",
        name,
        "clean_text_jsonl",
        lambda d: F.write_sharded(d / "documents", sorted(rows, key=lambda r: r["id"])),
        {"fixture": name},
    )


def make_registry(
    out: Path, held_docs: list[str] = (), items: list[tuple[str, str]] = ()
) -> dict[str, str]:
    units = sorted(
        [
            *(
                {
                    "unit_id": f"doc:{d}",
                    "kind": "doc",
                    "source": "precedent",
                    "doc_id": d,
                    "item_key": None,
                    "group_id": f"g:{d}",
                    "reason": "time_split",
                    "train_policy": "exclude_doc",
                }
                for d in held_docs
            ),
            *(
                {
                    "unit_id": f"item:{d}#{k}",
                    "kind": "item",
                    "source": "law",
                    "doc_id": d,
                    "item_key": k,
                    "group_id": f"g:{d}#{k}",
                    "reason": "item_sample",
                    "train_policy": "exclude_item",
                }
                for d, k in items
            ),
        ],
        key=lambda u: u["unit_id"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "units", units)
        F.write_json(
            d / "registry.json",
            {
                "version": "v0.1",
                "purpose": "study",
                "counts": {"time_split": len(units)},
                "sources": ["precedent"],
                "inputs": [],
            },
        )

    return _write(out, "pbench", "id-registry-v01", "id_registry", write, SEALED_PARAMS)


def make_blocklist(out: Path, questions: list[str] = ()) -> dict[str, str]:
    derived = sorted(
        (
            {"key": NH.key_question(q), "kind": "question", "item_id": f"item-{i}"}
            for i, q in enumerate(questions)
        ),
        key=lambda r: r["key"],
    )

    def write(d: Path) -> None:
        F.write_sharded(d / "derived", derived)
        F.write_json(
            d / "blocklist.json",
            {
                "norm_version": "norm-1",
                "key_rule": "x",
                "layers": {"ids": 0, "derived": len(derived)},
                "inputs": [],
            },
        )

    return _write(out, "pbench", "blocklist-v01", "blocklist", write, SEALED_PARAMS)


def make_near_index(out: Path, texts: list[str] = ()) -> dict[str, str]:
    rows = []
    for i, t in enumerate(texts):
        n = NH.norm(t)
        rows.append(
            {
                "bands": NH.bands_of(n),
                "eval_ref": f"e{i}",
                "exact_key": NH.exact_key(n),
                "len_norm": len(n),
                "suite": "final_heldout",
            }
        )

    def write(d: Path) -> None:
        F.write_sharded(d / "items", rows)
        F.write_json(
            d / "index.json",
            {
                "counts": {"items": len(rows)},
                "inputs": [],
                "rules": {**NH.RULES, "stage": "s2-length-adaptive", "tmpl": {"affixes": {}}},
            },
        )

    return _write(out, "pbench", "near-index-v01", "overlap_index", write, SEALED_PARAMS)


# ───────────────────────────── 설정 파일(실행 위치 기준) ─────────────────────────────


def sha_ref(root: Path, rel: str) -> dict[str, str]:
    return {
        "path": rel,
        "sha256": "sha256:" + hashlib.sha256((root / rel).read_bytes()).hexdigest(),
    }


def make_files(
    root: Path,
    *,
    adopt: bool = True,
    judges: tuple[str, ...] = ("판정자가", "판정자나"),
    wrong: tuple[str, ...] = (),
) -> dict[str, Any]:
    """실행 위치(root)에 가상 표 사본·시험 차단 목록·죄명 표 판정 파일(adopt 면 두 판정자 모두 「맞음」, wrong 의 죄명은 한 판정자가 「틀림」)."""
    (root / "tables").mkdir(parents=True, exist_ok=True)
    for t in ("surrogate_names.tsv", "surrogate_regions.tsv"):
        shutil.copy(REPO / "recipes/police/clean_tables" / t, root / "tables" / t)
    (root / "tables" / "name_blocklist.txt").write_text(
        "# 시험 차단 목록(지어낸 이름)\n" + "\n".join(BLOCKED) + "\n", encoding="utf-8"
    )
    out: dict[str, Any] = {
        "surrogate_names": sha_ref(root, "tables/surrogate_names.tsv"),
        "surrogate_regions": sha_ref(root, "tables/surrogate_regions.tsv"),
        "name_blocklist": sha_ref(root, "tables/name_blocklist.txt"),
        "offense_table_review": {"filled_path": None, "filled_sha256": None, "judges": 2},
    }
    if adopt:
        now = _dt.datetime(2026, 11, 20, 9, 0, tzinfo=_dt.UTC).isoformat()
        lines = []
        for r in OT.ROWS:
            for j in judges:
                v = "틀림" if (str(r["offense"]) in wrong and j == judges[0]) else RV.OK
                lines.append(
                    json.dumps(
                        {
                            "row_id": OT.row_id(dict(r)),
                            "verdict": v,
                            "basis": "현행 조문 원문과 대조함",
                            "judge": j,
                            "model": "fake-judge-model",
                            "judged_at": now,
                            "prompt_sha256": "0" * 64,
                        },
                        ensure_ascii=False,
                    )
                )
        (root / "review.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        out["offense_table_review"] = {
            "filled_path": "review.jsonl",
            "filled_sha256": hashlib.sha256((root / "review.jsonl").read_bytes()).hexdigest(),
            "judges": 2,
        }
    return out


def model(name: str = "fake-a") -> dict[str, Any]:
    return {
        "name": name,
        "use": "generator",
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": "qwen",
        "license": "Apache-2.0",
        "thinking": {
            "default": "on",
            "off_method": "template_kwarg",
            "off_value": "enable_thinking",
        },
        "chat_template_kwargs": {"enable_thinking": False},
    }


def judge_spec() -> dict[str, Any]:
    return {
        "repo": None,
        "revision": None,
        "kind": "instruct",
        "params_b": 1.0,
        "family": "gpt-oss",
        "license": "Apache-2.0",
        "chat_template_kwargs": {},
    }


def standard_inputs(
    out: Path,
    *,
    held: str = "prec:900005",
    questions: list[str] = (),
    near_texts: list[str] = (),
    jrows: list[dict] | None = None,
):
    return (
        make_clean(out, "precedent-clean", jrows if jrows is not None else judgment_rows(held)),
        make_clean(out, "law-clean", statute_rows()),
        make_registry(out, [held]),
        make_blocklist(out, list(questions)),
        make_near_index(out, list(near_texts)),
    )


def params(
    prec: dict, statute: dict, reg: dict, blk: dict, near: dict, files: dict, **over: Any
) -> dict[str, Any]:
    p: dict[str, Any] = {
        "prec": prec,
        "statute": statute,
        "registry": reg,
        "blocklist": blk,
        "near_index": near,
        "model": model(),
        "paired_models": {"fake-a": "fake-judge"},
        "paired_model_specs": {"fake-judge": judge_spec()},
        "judge_max_model_calls": 4,
        "sampling": {
            "fake-a": {
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 20,
                "presence_penalty": 0.0,
                "max_tokens_ratio": 2.0,
            }
        },
        "judge_probes": 4,
        "seed": 7,
        "engine": "fake",
        "near_dup": {
            "exact_max_chars": 20,
            "jaccard_from_chars": 60,
            "jaccard": 0.8,
            "short_min_words": 3,
            "answer_token_vocab": ["O", "X"],
        },
        **files,
    }
    p.update(over)
    return p


def run(
    command: str,
    params: dict,
    out: Path,
    run_dir: Path,
    *,
    cwd: Path,
    knobs: dict | None = None,
    extra: list[str] = (),
) -> tuple[int, dict | None, str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps({"bundle_version": 1, "params": params, "outputs": {}}, ensure_ascii=False),
        encoding="utf-8",
    )
    e = {
        **{k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")},
        "PYTHONPATH": str(SRC),
    }
    if knobs is not None:
        e["PMODEL_FAKE_KNOBS"] = json.dumps(knobs, ensure_ascii=False)
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_casegen",
            command,
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
            *extra,
        ],
        capture_output=True,
        text=True,
        cwd=cwd,
        check=False,
        env=e,
    )
    sample = params.get("limit") is not None
    st = run_dir / ("status.sample.json" if sample else "status.json")
    return (
        p.returncode,
        (json.loads(st.read_text(encoding="utf-8")) if st.is_file() else None),
        p.stdout + p.stderr,
    )


def art_dir(out: Path, tool: str, name: str) -> Path:
    return sorted(p.parent for p in (Path(out) / tool / name).glob("*/manifest.json"))[-1]


def rows(d: Path, sub: str) -> list[dict[str, Any]]:
    return list(F.iter_shards(Path(d) / sub))
