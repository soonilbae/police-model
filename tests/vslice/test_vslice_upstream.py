# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 제품 모듈은 시험 안에서 늦게 import, print 는 음성 대조 출력 증거, 원천 꼴 전각 글자
"""합성 상류 생성기(make_upstream.py) 자체 시험 — 결정성·spine 수용·타입 오라클·ingest 규칙 일치·특이점·권리.

검사 함수는 문제 목록을 돌려주고, 양성 시험(빈 목록)과 음성 대조(생성기를 일부러 깨뜨려 비지 않음)가 같은 함수를 쓴다.
"""

from __future__ import annotations

import json
import random
import re
import tomllib
from pathlib import Path
from typing import Any

import make_upstream as mu
import pytest
from pmodel_core import manifest as mf

REPO = Path(__file__).resolve().parents[2]
TYPES = REPO / "packages" / "pmodel-core" / "src" / "pmodel_core" / "spec" / "types.toml"
REAL_SOURCES = REPO / "recipes" / "police" / "sources.toml"


def _docs(up: mu.Upstream, source: str) -> dict[str, dict[str, Any]]:
    if source not in up.arts:
        return {}
    d = up.arts[source]["text"]
    return {r["id"]: r for r in mu.read_jsonl_zst(d / "documents" / "shard_000000.jsonl.zst")}


def _params(art_dir: Path) -> dict[str, Any]:
    return mf.read_resolved_config(art_dir / mf.RESOLVED_CONFIG_NAME)["body"]["params"]


# ───────────────────────────── 검사 함수 ─────────────────────────────


def spine_problems(up: mu.Upstream) -> list[str]:
    """spine 이 받아들이나: 재해시 대조(verify_dir — validate_manifest·resolved_config·계보 포함), 참조 해석, 표본 아님, 계보."""
    from pmodel_core import resolver

    out: list[str] = []
    for src, a in up.arts.items():
        for role in ("raw", "text"):
            d = a[role]
            out += [f"{src}/{role}: {p}" for p in mf.verify_dir(d)]
            m = mf.read_manifest(d) or {}
            try:
                res = resolver.resolve(
                    up.output_dir, a[f"{role}_ref"], consumer_is_sample=False, accept_risk=None
                )
                if res.content_id != a[f"{role}_cid"]:
                    out.append(
                        f"{src}/{role}: {a[f'{role}_ref']} → {res.content_id} ≠ {a[f'{role}_cid']}"
                    )
            except Exception as e:  # noqa: BLE001 — 실패 이유를 문제로 모음
                out.append(f"{src}/{role}: 참조 해석 실패 {type(e).__name__}: {e}")
            if mf.is_sample_artifact(m, d):
                out.append(f"{src}/{role}: 표본 산출물로 판정됨")
        tm = mf.read_manifest(a["text"]) or {}
        if tm.get("parents") != [{"content_id": a["raw_cid"], "role": "raw"}]:
            out.append(f"{src}/text: parents {tm.get('parents')!r} ≠ raw {a['raw_cid']}")
    return out


def oracle_problems(up: mu.Upstream) -> list[str]:
    """독립 타입 오라클(pmodel_testing.artifacts — types.toml 의 checks ∪ requires 이름 그대로)."""
    from pmodel_testing import artifacts

    out: list[str] = []
    for src, a in up.arts.items():
        rep = artifacts.check_text_jsonl(
            a["text"], TYPES, id_fields=_params(a["text"])["id_fields"]
        )
        out += [f"{src}/text {k}: {v[:3]}" for k, v in artifacts.failures(rep).items()]
        rep = artifacts.check_raw_files(a["raw"], TYPES, corpus_dir=up.corpus_dir, source_key=src)
        out += [f"{src}/raw {k}: {v[:3]}" for k, v in artifacts.failures(rep).items()]
    return out


def ingest_rule_problems(up: mu.Upstream) -> list[str]:
    """실제 ingest 의 재계산 함수(제품 postcheck 가 쓰는 것)와 같은 판정인가 — 방언·공백·dup_group·빈 판례·문서 id·raw 짝."""
    from pmodel_ingest import checks as ic

    out: list[str] = []
    for src, a in up.arts.items():
        raw = {r["id"]: r for r in mu.read_jsonl_zst(a["raw"] / "index" / "shard_000000.jsonl.zst")}
        docs = _docs(up, src)
        hashes = {i: ic.body_hash_recheck(r["text"]) for i, r in docs.items()}
        sizes: dict[str, int] = {}
        for h in hashes.values():
            sizes[h] = sizes.get(h, 0) + 1
        for i, r in docs.items():
            t, meta = r["text"], r["metadata"]
            out += [f"{i}: 방언 {p}" for p in ic.dialect_problems(t)]
            out += [f"{i}: 공백 {p}" for p in ic.whitespace_problems(t)]
            want = hashes[i] if sizes[hashes[i]] >= 2 else None
            if meta["triage"]["dup_group"] != want:
                out.append(f"{i}: dup_group {meta['triage']['dup_group']} ≠ 재계산 {want}")
            if src == "precedent" and ic.precedent_empty(t) != (
                meta["triage"]["exclude_reason"] == "empty_body"
            ):
                out.append(
                    f"{i}: 판례 empty_body 재계산 {ic.precedent_empty(t)} ≠ 표시 {meta['triage']['exclude_reason']}"
                )
            if ic.expected_doc_id(meta["doc_kind"], meta["src"], src) != i:
                out.append(
                    f"{i}: 문서 id ≠ ingest 규칙 {ic.expected_doc_id(meta['doc_kind'], meta['src'], src)}"
                )
            rr = raw.get(meta["raw_file_id"])
            if rr is None or rr["sha256"] != meta["raw_sha256"]:
                out.append(f"{i}: raw_file_id·raw_sha256 이 raw 행과 안 맞음")
            if (meta["triage"]["exclude_reason"] is None) == bool(meta["triage"]["flags"]):
                out.append(f"{i}: exclude_reason·flags 짝 {meta['triage']}")
    return out


def _art_files(d: Path) -> dict[str, str]:
    return {e["path"]: e["sha256"] for e in mf.file_entries(d)}


def determinism_problems(a: mu.Upstream, b: mu.Upstream) -> list[str]:
    """두 벌이 같은가 — content_id·내용 파일 sha256·manifest(created·host 제외)·measures·원천 파일·sources.toml."""
    out: list[str] = []
    for src in a.arts:
        for role in ("raw", "text"):
            da, db = a.arts[src][role], b.arts[src][role]
            if a.arts[src][f"{role}_cid"] != b.arts[src][f"{role}_cid"]:
                out.append(
                    f"{src}/{role}: content_id {a.arts[src][f'{role}_cid'][:26]} ≠ {b.arts[src][f'{role}_cid'][:26]}"
                )
            if _art_files(da) != _art_files(db):
                out.append(f"{src}/{role}: 내용 파일 sha256 다름")
            ma = {
                k: v
                for k, v in (mf.read_manifest(da) or {}).items()
                if k not in ("created", "host")
            }
            mb = {
                k: v
                for k, v in (mf.read_manifest(db) or {}).items()
                if k not in ("created", "host")
            }
            if ma != mb:
                out.append(
                    f"{src}/{role}: manifest 다름 — {sorted(k for k in ma if ma[k] != mb.get(k))}"
                )
            if (da / mf.MEASURES_NAME).read_bytes() != (db / mf.MEASURES_NAME).read_bytes():
                out.append(f"{src}/{role}: measures.json 다름")
    fa = {
        p.relative_to(a.corpus_dir).as_posix(): p.read_bytes()
        for p in sorted(a.corpus_dir.rglob("*"))
        if p.is_file()
    }
    fb = {
        p.relative_to(b.corpus_dir).as_posix(): p.read_bytes()
        for p in sorted(b.corpus_dir.rglob("*"))
        if p.is_file()
    }
    if fa != fb:
        out.append("가짜 corpus 파일 다름")
    if a.sources_toml.read_bytes() != b.sources_toml.read_bytes():
        out.append("sources.toml fixture 다름")
    return out


_HEAD = re.compile(r"^## (.+)$", re.M)


def _heads(t: str) -> list[str]:
    return _HEAD.findall(t)


def _section(t: str, name: str) -> str | None:
    m = re.search(rf"^#{{2,3}} {re.escape(name)}\n\n(.*?)(?=\n\n#{{2,3}} |\Z)", t, re.M | re.S)
    return m.group(1) if m else None


def quirk_problems(up: mu.Upstream) -> list[str]:
    """QUIRKS 의 특이점이 실제 산출물 글자·메타데이터에 있나(생성기와 다른 손 — 정규식·필드로 다시 봄)."""
    law, prec, adm = _docs(up, "law"), _docs(up, "precedent"), _docs(up, "admrul")
    deny = mf.read_manifest(up.arts["synth_denied"]["text"]) if "synth_denied" in up.arts else None
    # 원천 일부만 만든 벌은 만든 원천의 특이점만 봄(QUIRKS 의 원천 열)
    built = set(up.arts)
    k1, k2, k3, k4 = (
        "law:9900012025010199001",
        "law:9900022025020199002",
        "law:9900032025030199003",
        "law:9900042025040199004",
    )

    def tx(docs: dict, i: str) -> str:
        return docs[i]["text"] if i in docs else ""

    def src(docs: dict, i: str) -> dict:
        return docs[i]["metadata"]["src"] if i in docs else {}

    def tri(docs: dict, i: str) -> dict:
        return docs[i]["metadata"]["triage"] if i in docs else {}

    a1h = _heads(tx(adm, "admrul:99000000001"))
    an1, an2 = f"{k1}:annex:별표:000100E", f"{k2}:annex:별표:000100E"
    checks: dict[str, bool] = {
        "heading_space": "제3조 (순찰구역의 지정)" in _heads(tx(law, k1)),
        "heading_no_title_deleted": "\n## 제4조\n\n삭제 <" in tx(law, k1),
        "article_empty_body": "\n## 제6조\n\n## 제7조" in tx(law, k1),
        "article_ui": "제5조의2(기록의 보존)" in _heads(tx(law, k1))
        and "\n\n제5조에 따른" in tx(law, k1),
        "police_ministry": src(law, k1).get("소관부처") == "경찰청",
        "police_ministry_multi": "경찰청" in str(src(law, k4).get("소관부처", "")).split(",")
        and src(law, k4).get("소관부처") != "경찰청",
        "gfm_table_annex": "\n| --- | --- | --- |\n" in tx(law, f"{k1}:annex:별표:000200E"),
        "annex_dup_across_laws": bool(tri(law, an1).get("dup_group"))
        and tri(law, an1).get("dup_group") == tri(law, an2).get("dup_group")
        and src(law, an1).get("법령키") != src(law, an2).get("법령키")
        and tx(law, an1).split("\n", 1)[0] != tx(law, an2).split("\n", 1)[0],
        "box_table_regular": "┠──────┼──────┨" in tx(law, an1),
        "box_table_merged": "┴" in tx(law, f"{k2}:annex:별표:000200E")
        and "┬" in tx(law, f"{k2}:annex:별표:000200E"),
        "nfc_changed_meta": law.get(f"{k2}:annex:별표:000200E", {})
        .get("metadata", {})
        .get("nfc", {})
        .get("changed")
        is True,
        "no_article_headings": k3 in law and not _heads(tx(law, k3)),
        "annex_empty_body": tri(law, f"{k3}:annex:서식:000100F").get("exclude_reason")
        == "empty_body",
        "long_document": len(tx(law, k4)) >= 100_000 and len(_heads(tx(law, k4))) >= 600,
        "polarity_multi_line": bool(
            re.search(
                r"^가\. .*\(소극\) 나\. .*\(적극\)$",
                _section(tx(prec, "prec:990001"), "판시사항") or "",
            )
        ),
        "order_appeal_dismissed": _section(tx(prec, "prec:990001"), "주문") == "상고를 기각한다.",
        "refs_bracket_and_dongbeop": bool(
            re.fullmatch(
                r"\[1\] .+ / \[2\] .+, 동법 제\d+조", src(prec, "prec:990001").get("참조조문") or ""
            )
        ),
        "recent_precedent": all(
            (src(prec, i).get("선고일자") or 0) >= 20250701 for i in ("prec:990001", "prec:990012")
        ),
        "lower_court_link": (_section(tx(prec, "prec:990001"), "원심판결") or "").startswith(
            src(prec, "prec:990002").get("법원명", "?")
        )
        and src(prec, "prec:990002").get("사건번호", "?")
        in (_section(tx(prec, "prec:990001"), "원심판결") or ""),
        "same_case_other_court": src(prec, "prec:990003").get("사건번호")
        == src(prec, "prec:990002").get("사건번호")
        and src(prec, "prec:990003").get("법원명") != src(prec, "prec:990002").get("법원명"),
        "order_remand": bool(
            re.fullmatch(
                r"원심판결을 파기하고, 사건을 .+에 환송한다\.",
                _section(tx(prec, "prec:990004"), "주문") or "",
            )
        ),
        "holding_unmarked_item": bool(
            re.search(
                r"\[1\] [^(\[]+의 의미 \[2\] .+\(적극\)",
                _section(tx(prec, "prec:990004"), "판시사항") or "",
            )
        ),
        "refs_ganada": (src(prec, "prec:990004").get("참조조문") or "").startswith("가.나. "),
        "lower_court_named_wonpangyeol": _section(tx(prec, "prec:990004"), "원판결") is not None
        and _section(tx(prec, "prec:990004"), "원심판결") is None,
        "date_null": all(
            i in prec and src(prec, i).get("선고일자") is None and "선고일자" in src(prec, i)
            for i in ("prec:990005", "prec:990006")
        ),
        "pii_like": bool(re.search(r"\d{6}-[1-8]\d{6}", tx(prec, "prec:990005")))
        and bool(re.search(r"01\d-\d{4}-\d{4}", tx(prec, "prec:990005"))),
        "related_chain": _section(tx(prec, "prec:990006"), "연관판결")
        == f"{src(prec, 'prec:990005').get('법원명')},"
        f"{src(prec, 'prec:990005').get('사건번호')},1심",
        "precedent_empty_body": tri(prec, "prec:990006").get("exclude_reason") == "empty_body",
        "refs_old_version": bool(
            re.match(
                r"구 .+\(.+개정되기 전의 것\) 제\d+조\(현행 .+ 참조\) , 같은법시행령",
                src(prec, "prec:990007").get("참조조문") or "",
            )
        ),
        "order_mixed": "파기" in (_section(tx(prec, "prec:990007"), "주문") or "")
        and "나머지 상고를 기각한다." in (_section(tx(prec, "prec:990007"), "주문") or ""),
        "precedent_dup_body": bool(tri(prec, "prec:990008").get("dup_group"))
        and tri(prec, "prec:990008").get("dup_group") == tri(prec, "prec:990009").get("dup_group")
        and src(prec, "prec:990008").get("사건번호") != src(prec, "prec:990009").get("사건번호"),
        "multi_case_number": ", " in (src(prec, "prec:990010").get("사건번호") or ""),
        "polarity_mid_line": bool(
            re.search(r"\(적극\) \S", _section(tx(prec, "prec:990010"), "판시사항") or "")
        ),
        "dangi_date": 42800000 <= (src(prec, "prec:990011").get("선고일자") or 0) < 43000000,
        "adm_heading_space": "제1조 (목적)" in a1h,
        "adm_heading_double_space": "제2조  (정의)" in a1h,
        "adm_duplicate_article_no": sum(bool(re.match(r"제4조(?!의)", h)) for h in a1h) == 2,
        "adm_amend_residue": "<개정 2024. 3. 1.>" in tx(adm, "admrul:99000000001")
        and "[본조신설" in tx(adm, "admrul:99000000001"),
        "adm_heading_tail": any(re.fullmatch(r"제\d+조 \(.+\) \S.*", h) for h in a1h),
        "adm_form_y_no_articles": src(adm, "admrul:99000000002").get("조문형식여부") == "Y"
        and not _heads(tx(adm, "admrul:99000000002")),
        "adm_form_n_with_articles": src(adm, "admrul:99000000003").get("조문형식여부") == "N"
        and any(h.startswith("제1조") for h in _heads(tx(adm, "admrul:99000000003"))),
        "adm_body_in_attachment": tri(adm, "admrul:99000000003:annex:별표:000100").get(
            "exclude_reason"
        )
        == "body_in_attachment",
        "adm_annex_dup_across_rules": bool(
            tri(adm, "admrul:99000000004:annex:별표:000100").get("dup_group")
        )
        and tri(adm, "admrul:99000000004:annex:별표:000100").get("dup_group")
        == tri(adm, "admrul:99000000005:annex:별표:000100").get("dup_group"),
        "adm_boilerplate_article": len(
            {
                _section(tx(adm, i), "제2조(재검토기한)")
                for i in ("admrul:99000000004", "admrul:99000000005")
            }
            | {_section(tx(adm, "admrul:99000000003"), "제3조(재검토기한)")}
        )
        == 1
        and _section(tx(adm, "admrul:99000000004"), "제2조(재검토기한)") is not None,
        "adm_same_name_other_id": src(adm, "admrul:99000000006").get("행정규칙명")
        == src(adm, "admrul:99000000001").get("행정규칙명")
        and src(adm, "admrul:99000000006").get("행정규칙ID")
        != src(adm, "admrul:99000000001").get("행정규칙ID"),
        "eligible_articles_police": sum(
            1
            for h in _heads(tx(law, k1))
            if re.fullmatch(r"제\d+조(의\d+)? ?\((?!목적|정의|과태료|벌칙).+\)", h)
        )
        >= 4,
        "heading_double_space_law": "제3조  (점검 기록)" in _heads(tx(law, k2)),
        "deleted_with_title": "\n## 제8조(옛 표지의 철거)\n\n삭제 <" in tx(law, k2),
        "too_few_articles": 0
        < sum(
            1
            for h in _heads(tx(law, "law:9900052025050199005"))
            if "(" in h and "목적" not in h and "벌칙" not in h
        )
        < 4,
        "qa_context_doc": adm.get("admrul:99000000007", {}).get("metadata", {}).get("doc_role")
        == "qa_context",
        "box_table_single_line": "┠─────┼───────┨" in tx(law, f"{k1}:annex:별표:000300E"),
        "box_table_multiline_cell": "┃(반복)" in tx(law, an1),
        "duplicate_title": sum(h.endswith("(표지의 색상)") for h in _heads(tx(law, k2))) == 2,
        "title_contains_article_no": "제6조(제6조에 따른 비용의 부담)" in _heads(tx(law, k2)),
        "duplicate_article_key": sum(h.startswith("제300조(") for h in _heads(tx(law, k4))) == 2,
        "email_like": bool(re.search(r"[\w.]+@[\w.]+\.\w+", tx(prec, "prec:990005")))
        and "「제12조의2 제3항」" in tx(prec, "prec:990005"),
        "holding_multi_marker": bool(
            re.search(r"\(적극\).*\(소극\)$", _section(tx(prec, "prec:990007"), "판시사항") or "")
        ),
        "holding_mixed_bracket_ganada": bool(
            re.search(
                r"\[1\] .*\[2\] 가\. .* 나\. ", _section(tx(prec, "prec:990012"), "판시사항") or ""
            )
        ),
        "holding_answer_word_in_issue": bool(
            re.search(
                r"가\. [^(]*적극[^(]*\(적극\)", _section(tx(prec, "prec:990012"), "판시사항") or ""
            )
        ),
        "adm_box_table_merged": "┴" in tx(adm, "admrul:99000000006:annex:별표:000100"),
        "adm_box_table_regular": "┼" in tx(adm, "admrul:99000000001:annex:별표:000100")
        and "┴" not in tx(adm, "admrul:99000000001:annex:별표:000100"),
        "rights_denied_source": deny is not None
        and deny["rights"]["train"] == "deny"
        and deny["rights"]["evaluate"] == "deny"
        and deny["rights"]["store"] == "allow",
    }
    where = {q[0]: q[1] for q in mu.QUIRKS}
    out = [f"특이점 없음: {k}" for k, ok in checks.items() if not ok and where.get(k) in built]
    keys = [q[0] for q in mu.QUIRKS]
    if sorted(keys) != sorted(checks):
        out.append(
            f"QUIRKS 와 검사 목록이 다름: 검사 없음 {sorted(set(keys) - set(checks))}, 목록 없음 {sorted(set(checks) - set(keys))}"
        )
    docs_all = {
        "law": law,
        "precedent": prec,
        "admrul": adm,
        "synth_denied": _docs(up, "synth_denied") if "synth_denied" in up.arts else {},
    }
    out += [
        f"QUIRKS 의 문서 id 가 산출물에 없음: {k} {i}"
        for k, s, i, _ in mu.QUIRKS
        if s in built and i not in docs_all[s]
    ]
    return out


def rights_problems(up: mu.Upstream) -> list[str]:
    """sources.toml fixture 가 spine 로더를 통과하고, manifest.rights 와 실제 레지스트리 값이 맞는가."""
    from pmodel_core import config

    out: list[str] = []
    reg = config.load_sources(up.sources_toml, strict=False)
    out += [f"sources.toml fixture: {p}" for p in reg.problems]
    with open(REAL_SOURCES, "rb") as f:
        real = tomllib.load(f)
    for src, a in up.arts.items():
        params, _ = config.source_entry_params(reg, src)
        want = {act: params["rights"].get(act, "deny") for act in mf.RIGHT_ACTIONS}
        for role in ("raw", "text"):
            m = mf.read_manifest(a[role]) or {}
            if m.get("rights") != want:
                out.append(f"{src}/{role}: manifest.rights ≠ sources.toml fixture 해석")
            if _params(a[role])["rights"] != want:
                out.append(f"{src}/{role}: params.rights ≠ sources.toml fixture 해석")
        if (
            src in real
        ):  # 세 원천은 실제 레지스트리와 같은 권리·식별 필드(실제가 바뀌면 fixture 도 따라 고칠 것)
            real_r = {act: real[src].get(act, "deny") for act in mf.RIGHT_ACTIONS}
            if want != real_r:
                out.append(
                    f"{src}: 권리가 실제 recipes/police/sources.toml 과 다름 {want} ≠ {real_r}"
                )
            if params["id_fields"] != real[src].get("id_fields"):
                out.append(f"{src}: id_fields 가 실제 레지스트리와 다름")
    if "synth_denied" in up.arts:
        r = (mf.read_manifest(up.arts["synth_denied"]["text"]) or {}).get("rights", {})
        if r.get("train") != "deny":
            out.append(
                f"synth_denied: train 이 deny 가 아님 ({r.get('train')!r}) — 권리 차단 음성 대조 재료가 못 됨"
            )
    return out


def measures_problems(up: mu.Upstream) -> list[str]:
    """measures 가 실제 문서에서 센 값과 같고, 0 과 「없음」을 가름(빈 사전 ≠ 키 없음)."""
    out: list[str] = []
    for src, a in up.arts.items():
        meas = json.loads((a["text"] / mf.MEASURES_NAME).read_text(encoding="utf-8"))
        docs = _docs(up, src)
        for k in (
            "ingest.documents",
            "ingest.dup_groups",
            "ingest.dup_documents",
            "ingest.exclude_reason_counts",
        ):
            if k not in meas:
                out.append(f"{src}: measure {k} 없음(0 이면 0 으로 적어야 함)")
        if meas.get("ingest.documents") != len(docs):
            out.append(f"{src}: ingest.documents {meas.get('ingest.documents')} ≠ {len(docs)}")
        ex: dict[str, int] = {}
        for r in docs.values():
            e = r["metadata"]["triage"]["exclude_reason"]
            if e:
                ex[e] = ex.get(e, 0) + 1
        if meas.get("ingest.exclude_reason_counts") != ex:
            out.append(
                f"{src}: exclude_reason_counts {meas.get('ingest.exclude_reason_counts')} ≠ {ex}"
            )
    return out


# ───────────────────────────── 양성 시험 ─────────────────────────────


def test_build_twice_same_bytes(make_vslice_upstream) -> None:
    a, b = make_vslice_upstream(), make_vslice_upstream()
    assert determinism_problems(a, b) == []
    assert all(x[k].endswith("@v1") for x in a.arts.values() for k in ("raw_ref", "text_ref"))


def test_seed_changes_content(make_vslice_upstream) -> None:
    """씨앗이 실제로 내용을 정함(씨앗을 무시하는 생성기면 다른 씨앗도 같은 바이트) — 결정성 시험이 공허하지 않음을 보임."""
    a, b = make_vslice_upstream(), make_vslice_upstream(seed=mu.SEED + 1)
    probs = determinism_problems(a, b)
    assert any(p.startswith("law/text: content_id") for p in probs), probs


def test_spine_accepts(vslice_upstream) -> None:
    assert spine_problems(vslice_upstream) == []


def test_type_oracle_accepts(vslice_upstream) -> None:
    assert oracle_problems(vslice_upstream) == []


def test_matches_ingest_rules(vslice_upstream) -> None:
    assert ingest_rule_problems(vslice_upstream) == []


def test_quirks_present(vslice_upstream) -> None:
    assert quirk_problems(vslice_upstream) == []


def test_rights_and_sources_toml(vslice_upstream) -> None:
    assert rights_problems(vslice_upstream) == []


def test_measures_counted(vslice_upstream) -> None:
    assert measures_problems(vslice_upstream) == []


def test_fixture_marked_and_no_real_text(vslice_upstream) -> None:
    """합성 표시가 파라미터에 있고, 실제 원천 이름(법령명 등)이 아닌 「가상…」만 씀."""
    for a in vslice_upstream.arts.values():
        assert _params(a["text"])["fixture"] == mu.FIXTURE_MARK
    names = [
        r["metadata"]["src"].get("법령명_한글")
        or r["metadata"]["src"].get("행정규칙명")
        or r["metadata"]["src"].get("사건명")
        for s in vslice_upstream.arts
        for r in _docs(vslice_upstream, s).values()
    ]
    assert all(
        n.startswith("가상")
        for n in names
        if n and not any(w in n for w in ("처분취소", "손해배상", "소유권"))
    )


# ───────────────────────────── 음성 대조(생성기를 일부러 깨뜨림) ─────────────────────────────


class _UnseededRandom:
    """random 모듈 대역 — 씨앗을 무시(운영체제 난수)."""

    Random = staticmethod(lambda _seed=None: random.Random())


def test_neg_unseeded_generator_caught(make_vslice_upstream, monkeypatch) -> None:
    monkeypatch.setattr(mu, "random", _UnseededRandom)
    probs = determinism_problems(make_vslice_upstream(), make_vslice_upstream())
    print("음성 대조(씨앗 무시):", probs[:4])
    assert any("content_id" in p for p in probs)


def test_neg_corrupted_shard_caught(make_vslice_upstream) -> None:
    up = make_vslice_upstream(sources=("law",))
    sh = up.arts["law"]["text"] / "documents" / "shard_000000.jsonl.zst"
    b = bytearray(sh.read_bytes())
    b[-5] ^= 0xFF
    sh.write_bytes(bytes(b))
    probs = spine_problems(up)
    print("음성 대조(샤드 바이트 훼손):", probs[:3])
    assert any("디스크의 내용이 manifest.content_id 와 다르다" in p for p in probs)


def test_neg_unsorted_documents_caught(make_vslice_upstream, monkeypatch) -> None:
    orig = mu.documents
    monkeypatch.setattr(mu, "documents", lambda source, seed=mu.SEED: orig(source, seed)[::-1])
    up = make_vslice_upstream(sources=("law",))
    assert (
        spine_problems(up) == []
    )  # spine 규약(manifest·해시)으로는 멀쩡 — 내용 규약은 타입 오라클 몫
    probs = oracle_problems(up)
    print("음성 대조(문서 순서 뒤집음):", probs[:3])
    assert any("record.order_by_id" in p for p in probs)


def test_neg_wrong_dup_hash_caught(make_vslice_upstream, monkeypatch) -> None:
    """제목 줄까지 넣어 해시하면(정의 위반) 별표 사본 묶음이 사라짐 — ingest 재계산 대조와 특이점 검사가 함께 잡음."""
    import hashlib

    monkeypatch.setattr(
        mu,
        "body_hash",
        lambda t: "sha256:" + hashlib.sha256(" ".join(t.split()).encode()).hexdigest(),
    )
    up = make_vslice_upstream(sources=("law", "precedent", "admrul"))
    probs, quirks = ingest_rule_problems(up), quirk_problems(up)
    print("음성 대조(dup_group 정의 위반):", probs[:2], quirks[:3])
    assert any("dup_group" in p for p in probs)
    assert "특이점 없음: annex_dup_across_laws" in quirks


def test_neg_dialect_violation_caught(make_vslice_upstream, monkeypatch) -> None:
    """방언 v1 밖 구조(쪽 표식 HTML 주석)를 넣으면 독립 오라클과 ingest 판정이 둘 다 잡음."""
    orig = mu.law_docs

    def broken(rng):
        docs = orig(rng)
        docs[0].text += "\n\n<!-- page: 2 -->"
        return docs

    monkeypatch.setitem(mu.BUILDERS, "law", broken)
    up = make_vslice_upstream(sources=("law",))
    o, i = oracle_problems(up), ingest_rule_problems(up)
    print("음성 대조(HTML 주석):", o[:1], i[:1])
    assert any("dialect.md_v1_syntax" in p for p in o) and any("방언" in p for p in i)


def test_neg_rights_not_denied_caught(make_vslice_upstream) -> None:
    up = make_vslice_upstream(
        sources=("synth_denied",), denied_rights={a: "allow" for a in mf.RIGHT_ACTIONS}
    )
    probs = rights_problems(up) + quirk_problems(up)
    print("음성 대조(차단 원천의 권리를 열어 둠):", [p for p in probs if "denied" in p][:2])
    assert any("synth_denied: train 이 deny 가 아님" in p for p in probs)
    assert "특이점 없음: rights_denied_source" in probs


def test_neg_rights_drift_from_real_registry_caught(make_vslice_upstream, monkeypatch) -> None:
    monkeypatch.setattr(
        mu, "RIGHTS_ALLOWED_LAW", {**mu.RIGHTS_ALLOWED_LAW, "serve_passage": "allow"}
    )
    probs = rights_problems(make_vslice_upstream(sources=("law",)))
    print("음성 대조(실제 레지스트리와 권리 어긋남):", probs[:1])
    assert any("실제 recipes/police/sources.toml 과 다름" in p for p in probs)


def test_neg_missing_measure_vs_zero(make_vslice_upstream) -> None:
    """exclude_reason 이 0 건인 원천도 키가 있어야 함 — 키를 지우면 「없음」으로 잡힘(0 으로 세지 않음)."""
    up = make_vslice_upstream(sources=("synth_denied",))
    p = up.arts["synth_denied"]["text"] / mf.MEASURES_NAME
    meas = json.loads(p.read_text(encoding="utf-8"))
    assert meas["ingest.exclude_reason_counts"] == {} and meas["ingest.dup_groups"] == 0
    assert measures_problems(up) == []
    del meas["ingest.exclude_reason_counts"]
    p.write_text(json.dumps(meas), encoding="utf-8")
    probs = measures_problems(up)
    print("음성 대조(measure 키 지움):", probs)
    assert any("ingest.exclude_reason_counts 없음" in x for x in probs)


@pytest.mark.parametrize("source", mu.SOURCES)
def test_each_source_alone(make_vslice_upstream, source: str) -> None:
    """원천 하나만 만들어도 같은 content_id(원천마다 난수를 따로 끌어냄 — 원천 순서·부분 생성과 무관)."""
    full = make_vslice_upstream()
    one = make_vslice_upstream(sources=(source,))
    assert one.arts[source]["text_cid"] == full.arts[source]["text_cid"]


def test_neg_heading_variants_flattened_caught(make_vslice_upstream, monkeypatch) -> None:
    """헤딩 꼴 변형(공백·두 칸)을 붙여 쓰면 특이점 검사가 잡음 — 하류 파서 시험의 재료가 사라진 것을 알림."""
    orig = mu._articles
    monkeypatch.setattr(
        mu, "_articles", lambda arts: orig([(re.sub(r"조 +\(", "조(", h), b) for h, b in arts])
    )
    probs = quirk_problems(make_vslice_upstream(sources=("law", "admrul")))
    print("음성 대조(헤딩 변형 없앰):", probs)
    assert {"특이점 없음: heading_space", "특이점 없음: adm_heading_double_space"} <= set(probs)


def test_neg_missing_id_field_caught(make_vslice_upstream, monkeypatch) -> None:
    """원천 식별 필드(id_fields)가 빠지면 소비자 요구 metadata.source_identity 를 오라클이 잡음."""
    orig = mu._law_src

    def no_id(**kw):
        s = orig(**kw)
        del s["법령ID"]
        return s

    monkeypatch.setattr(mu, "_law_src", no_id)
    probs = oracle_problems(make_vslice_upstream(sources=("law",)))
    print("음성 대조(법령ID 뺌):", probs[:1])
    assert any("metadata.source_identity" in p for p in probs)


@pytest.mark.slow
def test_tokenizer_fixture_regenerates() -> None:
    """골든 fixture: 시험용 토크나이저를 생성 스크립트로 다시 만들면 커밋본과 바이트 같음(train-hf 인터프리터)."""
    import subprocess

    py = REPO / "envs" / "train-hf" / "bin" / "python"
    if not py.is_file():
        pytest.skip(f"train-hf 인터프리터 없음: {py}")
    r = subprocess.run(
        [
            str(py),
            "-I",
            str(REPO / "tests" / "vslice" / "fixtures" / "make_tokenizer.py"),
            "--check",
        ],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0 and "같음" in r.stdout, r.stdout + r.stderr
